"""droidtells-score command line."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import score_report
from .report import ReportError, load_report


def _validate(paths: list[str]) -> int:
    status = 0
    for p in paths:
        try:
            load_report(Path(p))
            print(f"{p}: ok")
        except (ReportError, OSError, ValueError) as e:
            print(f"{p}: {e}", file=sys.stderr)
            status = 2
    return status


def _summary(result: dict, adt: dict | None) -> str:
    lines = [
        f"verdict: {result['verdict']}  score: {result['score']}  corroborated: {result['corroborated']}",
        "families: " + (", ".join(f"{k}={v}" for k, v in result["families"].items()) or "-"),
        "findings: " + (", ".join(f["code"] for f in result["findings"]) or "-"),
    ]
    if adt is not None:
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
    except (ReportError, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    result = score_report(report).to_dict()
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
