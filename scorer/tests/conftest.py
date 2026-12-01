import copy
import json
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def fixture(name: str) -> dict:
    """Return a fresh deep copy of the named fixture report."""
    with open(FIX / f"{name}.json", encoding="utf-8") as f:
        return copy.deepcopy(json.load(f))


def codes(data: dict) -> set[str]:
    """Finding codes produced by scoring the given report dict."""
    from droidtells_score.engine import score_report
    from droidtells_score.report import parse_report

    return {f.code for f in score_report(parse_report(data)).findings}
