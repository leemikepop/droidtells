"""The app's families.json (the in-app evidence view) must match what the scorer reads, per family."""

import json
from pathlib import Path

from droidtells_score.rules import MODULES
from droidtells_score.weights import load_weights

ASSET = Path(__file__).resolve().parents[2] / "app" / "src" / "main" / "assets" / "families.json"


def _asset() -> dict:
    return json.loads(ASSET.read_text(encoding="utf-8"))


def test_axes_equal_policy_axes():
    weights = load_weights()
    assert _asset()["axes"] == {name: list(spec.families) for name, spec in weights.axes.items()}


def test_family_keys_equal_rule_keys_plus_absent_keys():
    weights = load_weights()
    families = _asset()["families"]
    assert set(families) == set(weights.families)
    for family in weights.families:
        expected = {key for m in MODULES if m.FAMILY == family for key in m.KEYS}
        expected |= {key for key, spec in weights.absent.items() if spec.family == family}
        assert set(families[family]["keys"]) == expected, family
        assert len(families[family]["keys"]) == len(set(families[family]["keys"])), family
        assert families[family]["title"], family
