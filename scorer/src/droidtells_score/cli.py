"""droidtells-score command line."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import score_report
from .render import RenderError, render_markdown, render_text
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


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "validate":
        p = argparse.ArgumentParser(prog="droidtells-score validate")
        p.add_argument("reports", nargs="+")
        return _validate(p.parse_args(args[1:]).reports)

    if args and args[0] == "rescore":
        from .rescore import rescore_all

        p = argparse.ArgumentParser(prog="droidtells-score rescore")
        p.add_argument("results_dir")
        p.add_argument("--check", action="store_true", help="write nothing; exit 1 if any run is stale")
        ns = p.parse_args(args[1:])
        return rescore_all(Path(ns.results_dir), ns.check, sys.stderr)

    p = argparse.ArgumentParser(prog="droidtells-score")
    p.add_argument("report")
    p.add_argument("--adt", action="store_true", help="also score with the ADT reference")
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="print machine-readable JSON")
    fmt.add_argument("--markdown", action="store_true", help="print the Markdown summary")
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
        return 0
    try:
        print(render_markdown(result, adt=adt) if ns.markdown else render_text(result, adt))
    except RenderError as e:
        print(f"error: {_one_line(e)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
