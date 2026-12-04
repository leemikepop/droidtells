"""droidtells-score command line."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import score_report
from .report import ReportError, load_report


def _one_line(e: BaseException) -> str:
    """A one-line message for any exception: no traceback, no embedded newlines, bounded length."""
    text = str(e) if isinstance(e, (ReportError, OSError)) else f"{type(e).__name__}: {e}"
    text = " ".join(text.split())
    return text if len(text) <= 300 else text[:300] + "..."


def _validate(paths: list[str]) -> int:
    status = 0
    for p in paths:
        try:
            load_report(Path(p))
            print(f"{p}: ok")
        except Exception as e:  # never a traceback: one line per bad report
            print(f"{p}: {_one_line(e)}", file=sys.stderr)
            status = 2
    return status


def _summary(result: dict, adt: dict | None) -> str:
    # Minimal two-axis summary; the presentation renderer (design section 8.3) replaces it.
    fams = result["families"].values()
    lines = [f"policy: {result['policy_version']}"]
    lines += [f"{name}: {a['verdict']}  score: {a['score']}  corroborated: {a['corroborated']}"
              for name, a in result["axes"].items()]
    lines += [
        "families: " + (", ".join(f"{f['family']}={f['outcome']}/{f['strength']} {f['score']}"
                                  for f in fams) or "-"),
        "signals: " + (", ".join(s["code"] for f in fams for s in f["signals"]) or "-"),
        "issues: " + (", ".join(f"{i['key']} ({i['status']})" for f in fams for i in f["issues"]) or "-"),
    ]
    if adt is not None and "error" in adt:
        lines.append(f"ADT error: {adt['error']}")
    elif adt is not None:
        raw, off = adt["raw"], adt["offline"]
        lines += [
            f"ADT raw: {raw['score']} {raw['decision']} ({', '.join(raw['reason_codes']) or '-'})",
            f"ADT offline: {off['score']} {off['decision']} (excluded: {', '.join(off['excluded_families'])})",
        ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "validate":
        p = argparse.ArgumentParser(prog="droidtells-score validate")
        p.add_argument("reports", nargs="+")
        return _validate(p.parse_args(args[1:]).reports)

    p = argparse.ArgumentParser(prog="droidtells-score")
    p.add_argument("report")
    p.add_argument("--adt", action="store_true", help="also score with the ADT reference")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    ns = p.parse_args(args)
    try:
        report = load_report(Path(ns.report))
        result = score_report(report).to_dict()
    except Exception as e:  # never a traceback: one line and exit 2
        print(f"error: {_one_line(e)}", file=sys.stderr)
        return 2
    adt = None
    if ns.adt:
        from .adt_adapter import score_with_adt

        adt = score_with_adt(report)
    if ns.json:
        out = {"droidtells": result}
        if adt is not None:
            out["adt"] = adt
        print(json.dumps(out, indent=2))
    else:
        print(_summary(result, adt))
    return 0


if __name__ == "__main__":
    sys.exit(main())
