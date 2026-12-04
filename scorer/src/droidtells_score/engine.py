"""Scoring engine: runs rules, assesses each family, and scores each axis (design section 8.2, 8.3)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from . import rules
from .report import Report
from .weights import Weights, load_weights

# Family outcomes, strengths and record kinds (design section 8.3).
OBSERVED, NOT_OBSERVED, INCONCLUSIVE, FAILED = "OBSERVED", "NOT_OBSERVED", "INCONCLUSIVE", "FAILED"
NONE, WEAK, MODERATE, STRONG = "NONE", "WEAK", "MODERATE", "STRONG"
SIGNAL, OBSERVATION, RESEARCH = "SIGNAL", "OBSERVATION", "RESEARCH"


@dataclass(frozen=True)
class SignalRecord:
    """A finding of a rule: the only record kind that moves a family's assessment."""

    code: str
    weight: float
    strength: str
    consistency: bool
    evidence: dict


@dataclass(frozen=True)
class Observation:
    """A value the family's checks read (context, no weight). status: present/absent/error/missing/malformed."""

    key: str
    status: str
    value: object


@dataclass(frozen=True)
class Issue:
    """A charge that is not a finding: an absent-weighted key not present (absent, error, missing), a
    malformed value (malformed), or a rule that raised (failed, key `rule:<module>`)."""

    key: str
    status: str
    weight: float
    detail: dict


@dataclass
class FamilyAssessment:
    family: str
    axis: str
    outcome: str
    strength: str
    score: float
    cap: float
    signals: list[SignalRecord] = field(default_factory=list)
    observations: list[Observation] = field(default_factory=list)
    research: list = field(default_factory=list)  # RESEARCH records: no family produces them yet
    issues: list[Issue] = field(default_factory=list)


@dataclass
class AxisAssessment:
    axis: str
    verdict: str
    score: float
    likely: float
    review: float
    corroborated: bool
    families: list[str]


@dataclass
class ScoreResult:
    policy_version: str
    axes: dict[str, AxisAssessment]
    families: dict[str, FamilyAssessment]

    def to_dict(self) -> dict:
        """JSON-ready and deterministic: axes and families in policy order, records in production order."""
        return {
            "policy_version": self.policy_version,
            "axes": {name: asdict(a) for name, a in self.axes.items()},
            "families": {name: asdict(f) for name, f in self.families.items()},
        }


def strength(score: float, bands: dict[str, float]) -> str:
    """Strength of a SIGNAL weight or of a family's capped SIGNAL weight."""
    if score >= bands["strong"]:
        return STRONG
    if score >= bands["moderate"]:
        return MODERATE
    return WEAK if score > 0 else NONE


def _module_name(module) -> str:
    return module.__name__.rsplit(".", 1)[-1]


def _observation(report: Report, key: str) -> Observation:
    sig = report.signal(key)
    if sig is None:
        return Observation(key, "missing", None)
    if report.malformed(key):  # present, but null or of the wrong type: the raw value stays visible
        return Observation(key, "malformed", sig.value)
    return Observation(key, sig.status, sig.value if sig.status == "present" else None)


def score_report(report: Report, weights: Weights | None = None) -> ScoreResult:
    w = weights or load_weights()
    unknown = sorted({m.FAMILY for m in rules.MODULES} - set(w.families))
    if unknown:  # a rule must never go unscored because the policy lacks its family
        raise ValueError(f"policy {w.version} has no family {', '.join(unknown)}")
    modules = {fam: [m for m in rules.MODULES if m.FAMILY == fam] for fam in w.families}

    # The family a key is charged to when its value is malformed: an absent-weighted key's own family,
    # otherwise the first module that reads it. Each key is charged once.
    key_family = {key: spec.family for key, spec in w.absent.items()}
    for module in rules.MODULES:
        for key in module.KEYS:
            key_family.setdefault(key, module.FAMILY)

    families: dict[str, FamilyAssessment] = {}
    for fam, cap in w.families.items():
        signals: list[SignalRecord] = []
        failed: list[Issue] = []
        for module in modules[fam]:
            try:
                produced = list(module.evaluate(report))
            except Exception as e:  # a crashing rule must not let the report through unscored
                spec = w.malformed[fam]
                failed.append(Issue(f"rule:{_module_name(module)}", "failed", spec.weight,
                                    {"exception": type(e).__name__}))
                continue
            for code, evidence in produced:
                spec = w.findings[code]
                if spec.family != fam:
                    raise ValueError(f"finding {code!r} is in family {spec.family!r}, its rule in {fam!r}")
                signals.append(SignalRecord(code, spec.weight, strength(spec.weight, w.strength_bands),
                                            spec.consistency, evidence))

        # Every key the family's rules read, then its absent-weighted keys, each once, in that order.
        keys = list(dict.fromkeys([*(k for m in modules[fam] for k in m.KEYS),
                                   *(k for k, s in w.absent.items() if s.family == fam)]))
        observations = [_observation(report, key) for key in keys]

        # Issues arise only from (a) absent-weighted keys that are not present, (b) malformed keys,
        # (c) a raising rule. Any other key that is absent or errored is an observation, not an issue.
        issues: list[Issue] = []
        for key in keys:
            if key_family.get(key) != fam:
                continue
            if report.malformed(key):
                issues.append(Issue(key, "malformed", w.malformed[fam].weight,
                                    {"type": type(report.signal(key).value).__name__}))
            elif key in w.absent and not report.present(key):
                obs = _observation(report, key)
                issues.append(Issue(key, obs.status, w.absent[key].weight, {}))
        issues += failed

        signal_total = sum((s.weight for s in signals), 0.0)
        score = min(cap, signal_total + sum((i.weight for i in issues), 0.0))
        if failed:
            outcome = FAILED
        elif signals:
            outcome = OBSERVED
        elif issues:
            outcome = INCONCLUSIVE
        else:
            outcome = NOT_OBSERVED
        fam_strength = strength(min(cap, signal_total), w.strength_bands) if outcome == OBSERVED else NONE
        families[fam] = FamilyAssessment(fam, w.family_axis[fam], outcome, fam_strength, score, cap,
                                         signals, observations, [], issues)

    axes: dict[str, AxisAssessment] = {}
    for name, spec in w.axes.items():
        members = [families[fam] for fam in spec.families]
        score = round(sum((f.score for f in members), 0.0), 2)
        axis_signals = [s for f in members for s in f.signals]
        # Corroboration counts every family with a positive score, including one whose only
        # contribution is an issue (v1 ruling M8, now per axis): dropping a field is not free.
        corroborated = sum(1 for f in members if f.score > 0) >= 2 or (
            any(s.consistency for s in axis_signals) and len(axis_signals) >= 2
        )
        likely, review, clear = spec.verdicts
        if score >= spec.likely and corroborated:
            verdict = likely
        elif score >= spec.review:
            verdict = review
        else:
            verdict = clear
        axes[name] = AxisAssessment(name, verdict, score, spec.likely, spec.review, corroborated,
                                    list(spec.families))
    return ScoreResult(w.version, axes, families)
