"""Scoring rules. Each rule returns a list of (finding_code, evidence)."""

from . import abi_translation, build_coherence

ALL = [build_coherence.evaluate, abi_translation.evaluate]
