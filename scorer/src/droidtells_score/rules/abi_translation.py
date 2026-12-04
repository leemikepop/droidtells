"""Rules detecting ARM/x86 mixing and binary translation."""

from __future__ import annotations

from ..report import Report

_BRIDGE_PROPS = (
    "prop.ro.dalvik.vm.isa.arm",
    "prop.ro.dalvik.vm.isa.arm64",
    "prop.ro.enable.native.bridge.exec",
    "prop.ro.dalvik.vm.native.bridge",
)
_COMPILED = {"arm64-v8a": "arm", "armeabi-v7a": "arm", "x86_64": "x86", "x86": "x86"}
_MACHINE = {"aarch64": "arm", "armv8l": "arm", "armv7l": "arm", "x86_64": "x86", "i686": "x86"}

FAMILY = "abi_translation"
# Every signal this rule reads. A present value that is null or of the wrong type becomes a `malformed`
# Issue charged the family's malformed weight by the engine; the rule itself skips such values.
KEYS = (
    "build.supported_abis", "prop.ro.product.cpu.abilist", *_BRIDGE_PROPS,
    "native.maps.translators", "native.compiled_abi", "native.uname.machine",
)


def _str(report: Report, key: str) -> str | None:
    v = report.value(key)
    return v if isinstance(v, str) and v else None


def _str_list(report: Report, key: str) -> list[str]:
    v = report.value(key)
    return list(v) if isinstance(v, list) and all(isinstance(x, str) and x for x in v) else []


def evaluate(report: Report) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []

    abis = _str_list(report, "build.supported_abis")
    abilist = _str(report, "prop.ro.product.cpu.abilist")
    if abilist is not None:
        abis += [a.strip() for a in abilist.split(",") if a.strip()]
    union = sorted(set(abis))
    if any(a.startswith("arm") for a in union) and any(a.startswith("x86") for a in union):
        out.append(("mixed_arm_x86_abis", {"abis": union}))

    props = {}
    for key in _BRIDGE_PROPS:
        v = _str(report, key)
        if v is not None and v not in ("0", "false"):
            props[key] = v
    if props:
        out.append(("native_bridge_props", props))

    translators = _str_list(report, "native.maps.translators")
    if translators:
        out.append(("translator_mapped", {"translators": translators}))

    compiled = _str(report, "native.compiled_abi")
    machine = _str(report, "native.uname.machine")
    c, m = _COMPILED.get(compiled), _MACHINE.get(machine)
    if c and m and c != m:
        out.append(("isa_kernel_mismatch", {"compiled_abi": compiled, "uname_machine": machine}))
    return out
