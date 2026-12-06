"""Strip device identifiers from a report before it is written, and check committed reports."""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

ID_KEY = re.compile(r"(serial|imei|meid|android_id|mac|bssid|iccid|imsi|phone|account|email)", re.I)
VALUE_PATTERNS = (
    re.compile(r"(?<!\d)(?<!\d\.)\d{15}(?!\d)"),  # IMEI-like; skips only the fractional digits of a decimal number
    re.compile(r"\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b", re.I),  # MAC address
    re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", re.I),  # e-mail
)
# Keys that match ID_KEY by accident: "machine" contains "mac" but is the CPU architecture.
NOT_IDENTIFIERS = frozenset({"native.uname.machine"})
REDACTED = "<redacted>"


def _is_id_key(key: str) -> bool:
    return key not in NOT_IDENTIFIERS and bool(ID_KEY.search(key))


def _scrub(value):
    """Return (value with every matching string replaced, whether anything changed)."""
    if isinstance(value, str):
        out = value
        for pat in VALUE_PATTERNS:
            out = pat.sub(REDACTED, out)
        # A string that is only an identifier becomes exactly "<redacted>".
        return (REDACTED, True) if out != value and out.strip() == REDACTED else (out, out != value)
    if isinstance(value, list):
        pairs = [_scrub(v) for v in value]
        return [p[0] for p in pairs], any(p[1] for p in pairs)
    if isinstance(value, dict):
        pairs = {k: _scrub(v) for k, v in value.items()}
        return {k: p[0] for k, p in pairs.items()}, any(p[1] for p in pairs.values())
    return value, False


def _has_match(value) -> bool:
    if isinstance(value, str):
        return any(p.search(value) for p in VALUE_PATTERNS)
    if isinstance(value, list):
        return any(_has_match(v) for v in value)
    if isinstance(value, dict):
        return any(_has_match(v) for v in value.values())
    return False


def _redact_field(key: str, signal: dict, field: str) -> bool:
    """Redact `signal[field]` in place; return whether it changed."""
    if field not in signal:
        return False
    if _is_id_key(key):
        # The value or error of an identifier signal is dropped whole, whatever its format.
        if signal[field] is not None and signal[field] != REDACTED:
            signal[field] = REDACTED
            return True
        return False
    signal[field], changed = _scrub(signal[field])
    return changed


def redact(report: dict) -> tuple[dict, list[str]]:
    """Redact every signal's `value` and `error`; return (redacted copy, touched keys)."""
    out = copy.deepcopy(report)
    touched: set[str] = set()
    for key, signal in (out.get("signals") or {}).items():
        if not isinstance(signal, dict):
            continue
        for field in ("value", "error"):
            if _redact_field(key, signal, field):
                touched.add(key)
    keys = sorted(touched)
    if keys:
        out["redactions"] = sorted(set(out.get("redactions") or []) | touched)
    return out, keys


def check(report: dict) -> list[str]:
    """Signal keys whose `value` or `error` still holds an identifier."""
    bad = []
    for key, signal in (report.get("signals") or {}).items():
        if not isinstance(signal, dict):
            continue
        for field in ("value", "error"):
            value = signal.get(field)
            if _is_id_key(key):
                if value is not None and value != REDACTED:
                    bad.append(key)
                    break
            elif _has_match(value):
                bad.append(key)
                break
    return sorted(bad)


def _string_paths(value, path: str):
    """JSON paths of every string under `value` that looks like an IMEI, MAC address or e-mail."""
    if isinstance(value, str):
        if _has_match(value):
            yield path or "<root>"
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _string_paths(v, f"{path}[{i}]")
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _string_paths(v, f"{path}.{k}" if path else str(k))


def check_file(path: Path, data) -> list[str]:
    """Where an identifier remains in one result file (report.json, score.json, manifest.json, ...).

    A report gets the per-signal check (identifier keys must be `<redacted>`) plus a scan of every other
    string in it; any other file has every string scanned.
    """
    if path.name == "report.json" and isinstance(data, dict):
        rest = {k: v for k, v in data.items() if k != "signals"}
        return [f"signal {k}" for k in check(data)] + list(_string_paths(rest, ""))
    return list(_string_paths(data, ""))


def check_text(text: str) -> list[str]:
    """Lines of a text file (summary.md) that hold an IMEI-like number, MAC address or e-mail."""
    return [f"line {n}" for n, line in enumerate(text.splitlines(), 1) if _has_match(line)]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="droidtells_lab.redact", description=__doc__)
    p.add_argument("--check", nargs="+", required=True, metavar="DIR",
                   help="scan every *.json (report, score, manifest) and summary.md under these directories")
    args = p.parse_args(argv)
    for d in args.check:
        if not Path(d).is_dir():
            print(f"error: {d}: no such directory", file=sys.stderr)
            return 2
        if not any(Path(d).rglob("report.json")):
            print(f"error: {d}: no report.json under it; nothing to check", file=sys.stderr)
            return 2
    violations = 0
    for d in args.check:
        for path in sorted(p for p in Path(d).rglob("*") if p.suffix == ".json" or p.name == "summary.md"):
            try:
                text = path.read_text(encoding="utf-8")
                found = check_text(text) if path.suffix == ".md" else check_file(path, json.loads(text))
            except (ValueError, RecursionError) as e:
                print(f"{path}: not checkable JSON ({type(e).__name__})", file=sys.stderr)
                violations += 1
                continue
            for where in found:
                print(f"{path}: unredacted identifier in {where}", file=sys.stderr)
                violations += 1
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
