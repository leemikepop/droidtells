import copy
import json
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"


def fixture(name: str) -> dict:
    """Return a fresh deep copy of the named fixture report."""
    with open(FIX / f"{name}.json", encoding="utf-8") as f:
        return copy.deepcopy(json.load(f))


def codes(data: dict) -> set[str]:
    """SIGNAL codes, across all families, produced by scoring the given report dict."""
    from droidtells_score.engine import score_report
    from droidtells_score.report import parse_report

    result = score_report(parse_report(data))
    return {s.code for fam in result.families.values() for s in fam.signals}


def _parsed(name: str):
    from droidtells_score.report import parse_report

    return parse_report(fixture(name))


def _scored(name: str) -> dict:
    from droidtells_score.engine import score_report

    return score_report(_parsed(name)).to_dict()


@pytest.fixture
def stock_universal():
    return _parsed("stock-avd36-universal")


@pytest.fixture
def stock_armonly():
    return _parsed("stock-avd36-armonly")


@pytest.fixture
def spoofed_brand():
    return _parsed("spoofed-brand")


@pytest.fixture
def real_pixel():
    return _parsed("real-pixel-synthetic")


@pytest.fixture
def stock_universal_score():
    return _scored("stock-avd36-universal")


@pytest.fixture
def stock_armonly_score():
    return _scored("stock-avd36-armonly")


@pytest.fixture
def spoofed_brand_score():
    return _scored("spoofed-brand")


@pytest.fixture
def real_pixel_score():
    return _scored("real-pixel-synthetic")
