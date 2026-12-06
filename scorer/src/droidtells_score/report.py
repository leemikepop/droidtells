"""Load and validate droidtells v1 reports."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match


class ReportError(ValueError):
    """The report is not valid against the v1 schema."""


def _is_string(v: Any) -> bool:
    return isinstance(v, str) and v != ""


def _is_integer(v: Any) -> bool:
    # Same meaning as the schema's "integer": 36 and 36.0 are, True, NaN and 36.5 are not.
    if isinstance(v, bool):
        return False
    return isinstance(v, int) or (isinstance(v, float) and v.is_integer())


def _is_number(v: Any) -> bool:
    # Schema "number": int or float, never bool; NaN and infinity are not JSON numbers.
    if isinstance(v, bool):
        return False
    return isinstance(v, int) or (isinstance(v, float) and math.isfinite(v))


def _is_string_array(v: Any) -> bool:
    return isinstance(v, list) and all(_is_string(x) for x in v)


_VULKAN_FIELDS: dict[str, Any] = {
    "name": lambda v: isinstance(v, str),
    "type": lambda v: _is_integer(v),
    "vendor_id": lambda v: _is_integer(v),
    "device_id": lambda v: _is_integer(v),
    "api_version": lambda v: isinstance(v, str),
}


def _is_vulkan_devices(v: Any) -> bool:
    """A non-empty list of objects with exactly name, type, vendor_id, device_id, api_version."""
    if not isinstance(v, list) or not v:
        return False
    return all(
        isinstance(d, dict)
        and d.keys() == _VULKAN_FIELDS.keys()
        and all(check(d[k]) for k, check in _VULKAN_FIELDS.items())
        for d in v
    )


def _exact_object(v: Any, fields: dict[str, Any]) -> bool:
    return isinstance(v, dict) and v.keys() == fields.keys() and all(
        check(v[k]) for k, check in fields.items()
    )


_SENSOR_FIELDS: dict[str, Any] = {
    "type": _is_integer,
    "string_type": lambda v: isinstance(v, str),
    "name": lambda v: isinstance(v, str),
    "vendor": lambda v: isinstance(v, str),
    "version": _is_integer,
    "max_range": _is_number,
    "resolution": _is_number,
    "min_delay_us": _is_integer,
}
_ACCEL_FIELDS: dict[str, Any] = {
    "samples": _is_integer,
    "distinct_x": _is_integer, "distinct_y": _is_integer, "distinct_z": _is_integer,
    "var_x": _is_number, "var_y": _is_number, "var_z": _is_number,
    "dt_mean_ms": _is_number, "dt_sd_ms": _is_number,
}
_DISPLAY_FIELDS: dict[str, Any] = {
    "width_px": _is_integer, "height_px": _is_integer, "density_dpi": _is_integer,
}


def _is_sensor_list(v: Any) -> bool:
    """A non-empty list of objects with exactly the sensor fields."""
    return isinstance(v, list) and bool(v) and all(_exact_object(d, _SENSOR_FIELDS) for d in v)


def _is_accel_stats(v: Any) -> bool:
    return _exact_object(v, _ACCEL_FIELDS)


def _is_display(v: Any) -> bool:
    return _exact_object(v, _DISPLAY_FIELDS)


def _is_integer_array(v: Any) -> bool:
    return isinstance(v, list) and bool(v) and all(_is_integer(x) for x in v)


# Value type of a present signal, per key. Mirrors the per-key types in report-v1.schema.json, so a
# Report built without the schema (Report(...) directly) still gets them checked by the engine.
VALUE_TYPES: dict[str, str] = {
    **{k: "string" for k in (
        "build.fingerprint", "build.brand", "build.product", "build.device", "build.model",
        "build.manufacturer", "build.board", "build.id", "build.incremental", "build.release",
        "build.type", "build.tags", "build.soc_manufacturer", "build.soc_model",
        "gpu.gl.vendor", "gpu.gl.renderer", "gpu.gl.version",
        "native.compiled_abi", "native.uname.sysname", "native.uname.release", "native.uname.machine",
        "native.hwcap",
        "prop.ro.product.first_api_level", "prop.ro.product.cpu.abilist",
        "prop.ro.dalvik.vm.isa.arm", "prop.ro.dalvik.vm.isa.arm64",
        "prop.ro.enable.native.bridge.exec", "prop.ro.dalvik.vm.native.bridge",
        "prop.ro.build.fingerprint", "prop.ro.system.build.fingerprint",
        "prop.ro.vendor.build.fingerprint", "prop.ro.odm.build.fingerprint",
        "prop.ro.product.build.fingerprint",
        "prop.ro.system_ext.build.fingerprint", "prop.ro.vendor_dlkm.build.fingerprint",
        "prop.ro.odm_dlkm.build.fingerprint", "prop.ro.system_dlkm.build.fingerprint",
        "prop.ro.product.vendor.device", "prop.ro.product.odm.device",
        "prop.ro.system.build.id", "prop.ro.system_ext.build.id", "prop.ro.product.build.id",
        "prop.ro.vendor.build.version.release", "prop.ro.vendor.build.id",
        "prop.ro.board.api_level", "prop.ro.board.first_api_level", "prop.ro.vendor.api_level",
        "prop.ro.build.version.release_or_codename",
    )},
    "build.sdk_int": "integer",
    "native.device_api_level": "integer",
    "build.supported_abis": "string_array",
    "native.maps.translators": "string_array",
    "gpu.vulkan.devices": "vulkan_devices",
    "sensors.features": "string_array",
    "sensors.list": "sensor_list",
    "sensors.accel.stats": "accel_stats",
    "hw.mem_total_kb": "integer",
    "hw.display": "display",
    "hw.cpu.count": "integer",
    "hw.cpu.max_freq_khz": "integer_array",
    "hw.camera.facing": "string_array",
}
_CHECKS = {"string": _is_string, "integer": _is_integer, "string_array": _is_string_array,
           "vulkan_devices": _is_vulkan_devices, "sensor_list": _is_sensor_list,
           "accel_stats": _is_accel_stats, "display": _is_display, "integer_array": _is_integer_array}


@dataclass(frozen=True)
class Signal:
    status: str
    value: Any
    source: str
    error: str | None = None


class Report:
    def __init__(self, raw: dict):
        self.raw = raw
        self.flavor: str = raw["app"]["flavor"]
        self.signals: dict[str, Signal] = {
            key: Signal(s["status"], s.get("value"), s["source"], s.get("error"))
            for key, s in raw["signals"].items()
        }

    def signal(self, key: str) -> Signal | None:
        return self.signals.get(key)

    def present(self, key: str) -> bool:
        s = self.signals.get(key)
        return s is not None and s.status == "present"

    def malformed(self, key: str) -> bool:
        """Present, but the value is null or not of the key's type (only keys in VALUE_TYPES)."""
        if not self.present(key):
            return False
        value = self.signals[key].value
        kind = VALUE_TYPES.get(key)
        return value is None if kind is None else not _CHECKS[kind](value)

    def value(self, key: str, default: Any = None) -> Any:
        return self.signals[key].value if self.present(key) else default


def _validator() -> Draft202012Validator:
    text = (resources.files("droidtells_score") / "schema" / "report-v1.schema.json").read_text(
        encoding="utf-8"
    )
    return Draft202012Validator(json.loads(text))


def parse_report(data: dict) -> Report:
    try:
        err = best_match(_validator().iter_errors(data))
    except RecursionError:
        raise ReportError("<root>: nested too deeply to validate") from None
    if err is not None:
        path = ".".join(map(str, err.absolute_path)) or "<root>"
        message = err.message if len(err.message) <= 200 else err.message[:200] + "..."
        raise ReportError(f"{path}: {message}")
    return Report(data)


def load_report(path: Path) -> Report:
    with open(path, encoding="utf-8") as f:
        try:
            data = json.load(f)
        except RecursionError:
            raise ReportError("<root>: JSON nested too deeply") from None
    return parse_report(data)
