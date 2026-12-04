"""Versioned reference policies (weights, caps, thresholds, axes)."""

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
class AxisSpec:
    families: tuple[str, ...]
    likely: float
    review: float
    verdicts: tuple[str, str, str]  # (likely, review, clear)


@dataclass(frozen=True)
class Weights:
    version: str
    axes: dict[str, AxisSpec]
    family_axis: dict[str, str]
    strength_bands: dict[str, float]  # moderate, strong
    families: dict[str, float]  # cap per family
    findings: dict[str, FindingSpec]
    absent: dict[str, AbsentSpec]
    malformed: dict[str, FindingSpec]  # family -> spec of its malformed / failed charge


def parse_weights(d: dict) -> Weights:
    """Build a policy from its parsed YAML. Every family belongs to exactly one axis."""
    axes: dict[str, AxisSpec] = {}
    family_axis: dict[str, str] = {}
    families = {k: float(v) for k, v in d["families"].items()}
    for name, a in d["axes"].items():
        verdicts = tuple(a["verdicts"])
        if len(verdicts) != 3:
            raise ValueError(f"axis {name!r}: verdicts must be (likely, review, clear)")
        spec = AxisSpec(tuple(a["families"]), float(a["thresholds"]["likely"]),
                        float(a["thresholds"]["review"]), verdicts)
        for fam in spec.families:
            if fam not in families:
                raise ValueError(f"axis {name!r}: family {fam!r} has no cap in families")
            if fam in family_axis:
                raise ValueError(f"family {fam!r} is in axes {family_axis[fam]!r} and {name!r}")
            family_axis[fam] = name
        axes[name] = spec
    orphans = [fam for fam in families if fam not in family_axis]
    if orphans:
        raise ValueError(f"families in no axis: {', '.join(orphans)}")
    bands = {k: float(v) for k, v in d["strength_bands"].items()}
    if set(bands) != {"moderate", "strong"}:
        raise ValueError("strength_bands must give moderate and strong")
    return Weights(
        version=d["version"],
        axes=axes,
        family_axis=family_axis,
        strength_bands=bands,
        families=families,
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


def load_weights(name: str = "v2") -> Weights:
    text = (resources.files("droidtells_score") / "weights" / f"{name}.yaml").read_text(encoding="utf-8")
    return parse_weights(yaml.safe_load(text))
