"""Scoring engine: runs rules, applies weights, produces a verdict."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from . import rules
from .report import Report
from .weights import Weights, load_weights


@dataclass(frozen=True)
class Finding:
    family: str
    code: str
    weight: float
    consistency: bool
    evidence: dict


@dataclass
class ScoreResult:
    weights_version: str
    score: float
    verdict: str
    corroborated: bool
    families: dict[str, float]
    findings: list[Finding] = field(default_factory=list)
    absent: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "weights_version": self.weights_version,
            "score": self.score,
            "verdict": self.verdict,
            "corroborated": self.corroborated,
            "families": dict(self.families),
            "findings": [asdict(f) for f in self.findings],
            "absent": list(self.absent),
        }


def _malformed(w: Weights, family: str, evidence: dict) -> Finding:
    spec = w.malformed[family]
    return Finding(family, "malformed_signal", spec.weight, spec.consistency, evidence)


def score_report(report: Report, weights: Weights | None = None) -> ScoreResult:
    w = weights or load_weights()
    findings: list[Finding] = []

    # A present value that is null or of the wrong type fails closed: it costs `malformed_signal` in
    # the family that reads it, and below it also counts as absent. Each key is charged once.
    key_family = {key: spec.family for key, spec in w.absent.items()}
    for module in rules.MODULES:
        for key in module.KEYS:
            key_family.setdefault(key, module.FAMILY)
    malformed = sorted(k for k in key_family if report.malformed(k))
    for key in malformed:
        value = report.signal(key).value
        findings.append(_malformed(w, key_family[key], {"key": key, "type": type(value).__name__}))

    for module in rules.MODULES:
        name = module.__name__.rsplit(".", 1)[-1]
        try:
            produced = list(module.evaluate(report))
        except Exception as e:  # a crashing rule must not let the report through unscored
            findings.append(_malformed(w, module.FAMILY, {"rule": name, "exception": type(e).__name__}))
            continue
        for code, evidence in produced:
            spec = w.findings[code]
            findings.append(Finding(spec.family, code, spec.weight, spec.consistency, evidence))

    absent: list[str] = []
    for key, spec in w.absent.items():
        if not report.present(key) or key in malformed:
            sig = report.signal(key)
            status = "malformed" if key in malformed else sig.status if sig is not None else "missing"
            findings.append(Finding(spec.family, "absent:" + key, spec.weight, False, {"status": status}))
            absent.append(key)

    sums: dict[str, float] = {}
    for f in findings:
        sums[f.family] = sums.get(f.family, 0.0) + f.weight
    families = {fam: min(w.families[fam], total) for fam, total in sums.items()}
    score = round(sum(families.values()), 2)

    # Corroboration counts every family with a positive total, including one whose only contribution
    # is an absent weight (controller ruling, M8): dropping a field next to one strong family is not
    # free, it can complete corroboration. `real` (non-absent findings) matters only for the
    # one-family-plus-a-consistency-check path.
    real = [f for f in findings if not f.code.startswith("absent:")]
    corroborated = sum(1 for v in families.values() if v > 0) >= 2 or (
        any(f.consistency for f in findings) and len(real) >= 2
    )
    if score >= w.thresholds["likely_virtual"] and corroborated:
        verdict = "likely_virtual"
    elif score >= w.thresholds["review"]:
        verdict = "review"
    else:
        verdict = "likely_real"
    return ScoreResult(w.version, score, verdict, corroborated, families, findings, absent)
