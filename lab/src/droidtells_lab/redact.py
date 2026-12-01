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
    re.compile(r"\b\d{15}\b"),  # IMEI-like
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


def redact(report: dict) -> tuple[dict, list[str]]:
    out = copy.deepcopy(report)
    touched: set[str] = set()
    for key, signal in (out.get("signals") or {}).items():
        if not isinstance(signal, dict) or "value" not in signal:
            continue
        if _is_id_key(key):
            if signal["value"] is not None and signal["value"] != REDACTED:
                signal["value"] = REDACTED
                touched.add(key)
            continue
        signal["value"], changed = _scrub(signal["value"])
        if changed:
            touched.add(key)
    keys = sorted(touched)
    if keys:
        out["redactions"] = sorted(set(out.get("redactions") or []) | touched)
    return out, keys


def check(report: dict) -> list[str]:
    bad = []
    for key, signal in (report.get("signals") or {}).items():
        if not isinstance(signal, dict):
            continue
        value = signal.get("value")
        if _is_id_key(key):
            if value is not None and value != REDACTED:
                bad.append(key)
        elif _has_match(value):
            bad.append(key)
    return sorted(bad)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="droidtells_lab.redact", description=__doc__)
    p.add_argument("--check", nargs="+", required=True, metavar="DIR",
                   help="scan every report.json under these directories")
    args = p.parse_args(argv)
    violations = 0
    for d in args.check:
        for path in sorted(Path(d).rglob("report.json")):
            try:
                report = json.loads(path.read_text(encoding="utf-8"))
            except ValueError as e:
                print(f"{path}: not valid JSON ({e})", file=sys.stderr)
                violations += 1
                continue
            for key in check(report):
                print(f"{path}: unredacted identifier in {key}", file=sys.stderr)
                violations += 1
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
