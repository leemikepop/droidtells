import copy
import json
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def fixture(name: str) -> dict:
    """Return a fresh deep copy of the named fixture report."""
    with open(FIX / f"{name}.json", encoding="utf-8") as f:
        return copy.deepcopy(json.load(f))
