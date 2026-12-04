"""Test helper: the genuine-firmware dataset (data/firmware/) as droidtells reports."""
import json
from pathlib import Path

from droidtells_score.report import Report, parse_report

DATA = Path(__file__).resolve().parents[2] / "data" / "firmware" / "genuine_devices.json"

# prop.<name> keys: the 11 the collector reads today plus the 15 that build coherence v2 adds.
PROP_NAMES = (
    "ro.product.first_api_level", "ro.product.cpu.abilist", "ro.dalvik.vm.isa.arm", "ro.dalvik.vm.isa.arm64",
    "ro.enable.native.bridge.exec", "ro.dalvik.vm.native.bridge", "ro.build.fingerprint",
    "ro.system.build.fingerprint", "ro.vendor.build.fingerprint", "ro.odm.build.fingerprint",
    "ro.product.build.fingerprint",
    "ro.system_ext.build.fingerprint", "ro.vendor_dlkm.build.fingerprint", "ro.odm_dlkm.build.fingerprint",
    "ro.system_dlkm.build.fingerprint", "ro.product.vendor.device", "ro.product.odm.device",
    "ro.system.build.id", "ro.system_ext.build.id", "ro.product.build.id", "ro.vendor.build.version.release",
    "ro.vendor.build.id", "ro.board.api_level", "ro.board.first_api_level", "ro.vendor.api_level",
    "ro.build.version.release_or_codename",
)

# build.* signal <- dataset column
BUILD_COLUMNS = {
    "build.fingerprint": "ro.build.fingerprint",
    "build.brand": "ro.product.brand",
    "build.device": "ro.product.device",
    "build.model": "ro.product.model",
    "build.manufacturer": "ro.product.manufacturer",
    "build.product": "ro.product.name",
    "build.board": "ro.product.board",
    "build.id": "ro.build.id",
    "build.incremental": "ro.build.version.incremental",
    "build.release": "ro.build.version.release",
}


def load_rows() -> list[dict]:
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def _signal(value, source: str) -> dict:
    if value in (None, ""):
        return {"status": "absent", "source": source}
    return {"status": "present", "value": value, "source": source}


def row_to_report(row: dict) -> Report:
    """A schema-valid report as the collector would read the firmware row on a real device."""
    fp = row["ro.build.fingerprint"]
    tail = fp.rsplit(":", 1)[-1].split("/", 1)  # "user/release-keys"
    signals = {key: _signal(row.get(col), "java") for key, col in BUILD_COLUMNS.items()}
    signals["build.type"] = _signal(tail[0] if len(tail) == 2 else "", "java")
    signals["build.tags"] = _signal(tail[1] if len(tail) == 2 else "", "java")
    sdk = row.get("ro.build.version.sdk")
    signals["build.sdk_int"] = _signal(int(sdk) if sdk else None, "java")
    for name in PROP_NAMES:
        signals["prop." + name] = _signal(row.get(name), "native")
    return parse_report({
        "schema_version": 1,
        "app": {"package": "io.leemikepop.droidtells", "version_name": "0.1.0", "version_code": 1,
                "flavor": "universal", "build_type": "debug"},
        "collected_at": "2026-12-04T00:00:00Z",
        "collection_ms": 0,
        "signals": signals,
    })
