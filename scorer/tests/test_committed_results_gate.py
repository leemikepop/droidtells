"""Hard gate: every committed run keeps the verdict its method requires under the default policy
(AGENTS.md: an unmodified or rooted real phone is likely_real and consistent; a stock AVD with the M2b
collector is likely_virtual). Older stock runs (M2a collector, no gpu.* keys) keep their committed verdicts."""

import json
from pathlib import Path

import pytest

from droidtells_score.engine import score_report
from droidtells_score.report import load_report

RESULTS = Path(__file__).resolve().parents[2] / "results"
RUNS = sorted(p.parent for p in RESULTS.glob("*/report.json"))


def _method(run: Path) -> str:
    return json.loads((run / "manifest.json").read_text(encoding="utf-8"))["method"]["id"]


@pytest.mark.parametrize("run", RUNS, ids=[r.name for r in RUNS])
def test_committed_run_keeps_the_verdict_of_its_method(run):
    report = load_report(run / "report.json")
    result = score_report(report).to_dict()
    virtual, identity = result["axes"]["virtual"]["verdict"], result["axes"]["identity"]["verdict"]
    method = _method(run)
    if method in ("baseline-real", "real-rooted"):
        assert (virtual, identity) == ("likely_real", "consistent")
    elif method == "baseline-stock" and "gpu.vulkan.devices" in report.signals:
        assert virtual == "likely_virtual"
    else:
        committed = json.loads((run / "score.json").read_text(encoding="utf-8"))
        axes = committed["droidtells"]["axes"]
        assert (virtual, identity) == (axes["virtual"]["verdict"], axes["identity"]["verdict"])


def test_the_gate_sees_every_kind_of_run():
    assert {_method(r) for r in RUNS} >= {"baseline-real", "real-rooted", "baseline-stock"}
