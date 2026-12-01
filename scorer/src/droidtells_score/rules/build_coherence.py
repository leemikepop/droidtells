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


def evaluate(report: Report) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    fp = report.value("build.fingerprint")
    parsed = None
    if fp is not None:
        parsed = parse_fingerprint(fp)
        if parsed is None:
            out.append(("fingerprint_unparseable", {"fingerprint": fp}))
        else:
            diff = {}
            for field, key in _FIELDS.items():
                b = report.value(key)
                if b is not None and str(b) != parsed[field]:
                    diff[field] = {"fingerprint": parsed[field], "build": b}
            if diff:
                out.append(("fingerprint_incoherent", diff))

    first = report.value("prop.ro.product.first_api_level")
    sdk = report.value("build.sdk_int")
    if first is not None and sdk is not None:
        try:
            first_i = int(str(first).strip())
        except ValueError:
            first_i = None
        if first_i is not None and first_i > int(sdk):
            out.append(("first_api_after_sdk", {"first_api_level": first_i, "sdk_int": int(sdk)}))

    if parsed is not None:
        bad = {}
        for part in _PARTITIONS:
            v = report.value(f"prop.ro.{part}.build.fingerprint")
            if v is None:
                continue
            p = parse_fingerprint(v)
            if p is not None and (p["brand"] != parsed["brand"] or p["device"] != parsed["device"]):
                bad[part] = v
        if bad:
            out.append(("partition_fingerprint_mismatch", {"build.fingerprint": fp, "partitions": bad}))
    return out
