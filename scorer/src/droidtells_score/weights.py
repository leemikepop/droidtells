"""Versioned scoring weights."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources

import yaml


@dataclass(frozen=True)
class FindingSpec:
    family: str
    weight: float
    consistency: bool


@dataclass(frozen=True)
class AbsentSpec:
    family: str
    weight: float


@dataclass(frozen=True)
class Weights:
    version: str
    thresholds: dict[str, float]
    families: dict[str, float]  # cap per family
    findings: dict[str, FindingSpec]
    absent: dict[str, AbsentSpec]
    malformed: dict[str, FindingSpec]  # family -> spec of its `malformed_signal` finding


def load_weights(name: str = "v1") -> Weights:
    text = (resources.files("droidtells_score") / "weights" / f"{name}.yaml").read_text(encoding="utf-8")
    d = yaml.safe_load(text)
    return Weights(
        version=d["version"],
        thresholds={k: float(v) for k, v in d["thresholds"].items()},
        families={k: float(v) for k, v in d["families"].items()},
        findings={
            k: FindingSpec(v["family"], float(v["weight"]), bool(v["consistency"]))
            for k, v in d["findings"].items()
        },
        absent={k: AbsentSpec(v["family"], float(v["weight"])) for k, v in d["absent"].items()},
        malformed={
            fam: FindingSpec(fam, float(v["weight"]), bool(v["consistency"]))
            for fam, v in d["malformed_signal"].items()
        },
    )
