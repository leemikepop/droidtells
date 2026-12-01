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


def evaluate(report: Report) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []

    abis = list(report.value("build.supported_abis") or [])
    abilist = report.value("prop.ro.product.cpu.abilist")
    if isinstance(abilist, str):
        abis += [a.strip() for a in abilist.split(",") if a.strip()]
    union = sorted(set(abis))
    if any(a.startswith("arm") for a in union) and any(a.startswith("x86") for a in union):
        out.append(("mixed_arm_x86_abis", {"abis": union}))

    props = {}
    for key in _BRIDGE_PROPS:
        v = report.value(key)
        if v is not None and str(v) not in ("0", "false"):
            props[key] = v
    if props:
        out.append(("native_bridge_props", props))

    translators = report.value("native.maps.translators")
    if translators:
        out.append(("translator_mapped", {"translators": translators}))

    compiled = report.value("native.compiled_abi")
    machine = report.value("native.uname.machine")
    c, m = _COMPILED.get(compiled), _MACHINE.get(machine)
    if c and m and c != m:
        out.append(("isa_kernel_mismatch", {"compiled_abi": compiled, "uname_machine": machine}))
    return out
