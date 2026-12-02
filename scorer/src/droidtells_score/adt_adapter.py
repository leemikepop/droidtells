"""Score a droidtells report with the vendored ADT `evaluate_risk` as a reference."""

from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .report import Report

ADT_COMMIT = "32fa5a4e176b15e644285e999efd799cad66ad06"
NOT_EVALUABLE_OFFLINE = {
    "attestation",
    "app_integrity",
    "history_velocity",
    "device_graph",
    "network_request",
    "cloud_phone_pattern",
}

_ADT_DIR = Path(__file__).resolve().parents[3] / "third_party" / "adt"

MAPPING = {
    "build.fingerprint": "BUILD_FINGERPRINT",
    "build.brand": "BUILD_BRAND",
    "build.product": "BUILD_PRODUCT",
    "build.device": "BUILD_DEVICE",
    "build.model": "BUILD_MODEL",
    "build.manufacturer": "BUILD_MANUFACTURER",
    "build.board": "BUILD_BOARD",
    "build.id": "BUILD_ID",
    "build.incremental": "BUILD_INCREMENTAL",
    "build.release": "BUILD_RELEASE",
    "build.sdk_int": "BUILD_SDK",
    "build.type": "BUILD_TYPE",
    "build.tags": "BUILD_TAGS",
    "prop.ro.product.first_api_level": "PROP_FIRST_API_LEVEL",
    "prop.ro.product.cpu.abilist": "PROP_CPU_ABILIST",
    "prop.ro.dalvik.vm.isa.arm": "PROP_ISA_ARM",
    "prop.ro.dalvik.vm.isa.arm64": "PROP_ISA_ARM64",
    "prop.ro.enable.native.bridge.exec": "PROP_NATIVE_BRIDGE_EXEC",
    "prop.ro.dalvik.vm.native.bridge": "PROP_NATIVE_BRIDGE",
    "native.uname.sysname": "UNAME_SYSNAME",
    "native.uname.release": "UNAME_RELEASE",
    "native.uname.machine": "UNAME_MACHINE",
    "native.device_api_level": "PROCESS_API_LEVEL",
}


# Environment variables ADT's app/core/config.py reads when it is first imported. The adapter imports
# it with APP_ENV=dev and all the others unset, so ADT always uses its built-in defaults (the expected
# package, signer digests, ...) whatever the host environment holds; e.g. PORT=abc or APP_ENV=prod
# would otherwise fail the import, and EXPECTED_* would change the scores.
_ADT_ENV_FIXED = {"APP_ENV": "dev"}
_ADT_ENV_UNSET = (
    "HOST", "PORT", "APP_KEYS", "REDIS_URL", "POSTGRES_DSN", "CHALLENGE_TTL_SECONDS",
    "CHALLENGE_RATE_LIMIT_PER_MINUTE", "CHECK_RATE_LIMIT_PER_MINUTE", "MAX_ATTESTATION_BYTES",
    "DATASTORE_HASH_KEY", "DATASTORE_RETENTION_DAYS", "RETENTION_CLEANUP_INTERVAL_SECONDS",
    "EXPECTED_PACKAGE_NAME", "EXPECTED_APP_SIGNERS_DIGEST64", "EXPECTED_APP_CERTIFICATE_SHA256",
    "EXPECTED_TEXT_CRC32",
)


@contextmanager
def _adt_environment():
    """Run the block with ADT's fixed environment; restore the caller's environment afterwards."""
    names = (*_ADT_ENV_FIXED, *_ADT_ENV_UNSET)
    saved = {k: os.environ.get(k) for k in names}
    try:
        for k in _ADT_ENV_UNSET:
            os.environ.pop(k, None)
        os.environ.update(_ADT_ENV_FIXED)
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _adt() -> dict[str, Any]:
    """Import the vendored ADT modules (puts third_party/adt on sys.path once)."""
    path = str(_ADT_DIR)
    if path not in sys.path:
        sys.path.insert(0, path)
    with _adt_environment():  # only the first import reads the environment; later ones are cached
        from app.protocol.attestation import AttestationDetails
        from app.protocol.codec import Record
        from app.protocol.device_identity import DeviceIdentity
        from app.protocol.features import extract_feature_snapshot
        from app.protocol.risk import evaluate_risk

    return {
        "AttestationDetails": AttestationDetails,
        "Record": Record,
        "DeviceIdentity": DeviceIdentity,
        "extract_feature_snapshot": extract_feature_snapshot,
        "evaluate_risk": evaluate_risk,
    }


def _record(record_cls, name: str, value: Any):
    return record_cls(name=name, key=b"", type=0, flags=0, payload=b"", value=value)


def to_adt_records(report: Report) -> list:
    record_cls = _adt()["Record"]
    records = [
        _record(record_cls, adt_name, report.value(ours))
        for ours, adt_name in MAPPING.items()
        if report.present(ours)
    ]
    if report.present("build.supported_abis"):
        items = [
            _record(record_cls, f"ARRAY_ITEM_{i}", abi)
            for i, abi in enumerate(report.value("build.supported_abis"))
        ]
        records.append(_record(record_cls, "BUILD_SUPPORTED_ABIS", items))
    return records


def _decision(score: float) -> str:
    if score >= 7:
        return "high_risk"
    if score >= 3:
        return "review"
    return "low_risk"


def score_with_adt(report: Report) -> dict:
    """ADT's view of the report, or {"error": "<type>: <message>"} if ADT fails on it.

    ADT is only a reference: its failure must never cost the caller the droidtells result.
    """
    try:
        return _score_with_adt(report)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def _score_with_adt(report: Report) -> dict:
    adt = _adt()
    records = to_adt_records(report)
    result = adt["evaluate_risk"](
        records,
        adt["DeviceIdentity"](device_instance_id=None, status="absent"),
        adt["extract_feature_snapshot"](records),
        adt["AttestationDetails"](status="absent"),
    )
    families = {k: float(v) for k, v in result.family_scores.items()}
    offline = {k: v for k, v in families.items() if k not in NOT_EVALUABLE_OFFLINE}
    offline_score = round(sum(offline.values()), 2)
    return {
        "commit": ADT_COMMIT,
        "raw": {
            "score": result.score,
            "decision": result.decision,
            "family_scores": families,
            "reason_codes": list(result.reason_codes),
            "missing_signals": list(result.missing_signals),
        },
        "offline": {
            "score": offline_score,
            "decision": _decision(offline_score),
            "family_scores": offline,
            "excluded_families": sorted(NOT_EVALUABLE_OFFLINE),
        },
    }
