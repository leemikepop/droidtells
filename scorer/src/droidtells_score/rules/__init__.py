"""Scoring rules. Each rule returns a list of (finding_code, evidence).

Each rule module declares FAMILY (the family its findings and failures count toward) and KEYS (the
signals it reads); the engine calls `module.evaluate` for every module in MODULES.
"""

from . import abi_translation, build_coherence, gpu, hardware_specs, sensors

MODULES = [build_coherence, abi_translation, gpu, sensors, hardware_specs]
ALL = [m.evaluate for m in MODULES]
