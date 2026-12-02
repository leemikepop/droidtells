"""Rules checking that build identity values agree with each other."""

from __future__ import annotations

from ..fingerprint import parse_fingerprint
from ..report import Report

# parsed fingerprint field -> build.* signal
_FIELDS = {
    "brand": "build.brand",
    "product": "build.product",
    "device": "build.device",
    "release": "build.release",
    "id": "build.id",
    "incremental": "build.incremental",
    "type": "build.type",
    "tags": "build.tags",
}
_PARTITIONS = ("system", "vendor", "odm", "product")

FAMILY = "build_coherence"
# Every signal this rule reads; the engine records `malformed_signal` for any of them that is present
# with a null or mistyped value, and the rule itself skips such values.
KEYS = (
    "build.fingerprint", *_FIELDS.values(), "build.sdk_int", "prop.ro.product.first_api_level",
    *(f"prop.ro.{part}.build.fingerprint" for part in _PARTITIONS),
)


def _str(report: Report, key: str) -> str | None:
    v = report.value(key)
    return v if isinstance(v, str) and v else None


def _int(report: Report, key: str) -> int | None:
    v = report.value(key)
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return None


def evaluate(report: Report) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    fp = _str(report, "build.fingerprint")
    parsed = None
    if fp is not None:
        parsed = parse_fingerprint(fp)
        if parsed is None:
            out.append(("fingerprint_unparseable", {"fingerprint": fp}))
        else:
            diff = {}
            for field, key in _FIELDS.items():
                b = _str(report, key)
                if b is not None and b != parsed[field]:
                    diff[field] = {"fingerprint": parsed[field], "build": b}
            if diff:
                out.append(("fingerprint_incoherent", diff))

    first = _str(report, "prop.ro.product.first_api_level")
    sdk = _int(report, "build.sdk_int")
    if first is not None and sdk is not None:
        try:
            first_i = int(first.strip())
        except ValueError:
            first_i = None
        if first_i is not None and first_i > sdk:
            out.append(("first_api_after_sdk", {"first_api_level": first_i, "sdk_int": sdk}))

    if parsed is not None:
        bad = {}
        for part in _PARTITIONS:
            v = _str(report, f"prop.ro.{part}.build.fingerprint")
            if v is None:
                continue
            p = parse_fingerprint(v)
            if p is not None and (p["brand"] != parsed["brand"] or p["device"] != parsed["device"]):
                bad[part] = v
        if bad:
            out.append(("partition_fingerprint_mismatch", {"build.fingerprint": fp, "partitions": bad}))
    return out
