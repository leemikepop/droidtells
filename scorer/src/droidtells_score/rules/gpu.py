"""Rules reading the Vulkan device list against the device's SoC (docs/families/gpu.md)."""

from __future__ import annotations

from ..report import Report

FAMILY = "gpu"
# The GL strings are listed as observations only (design decision 3): no rule reads or interprets them.
KEYS = ("gpu.vulkan.devices", "gpu.gl.vendor", "gpu.gl.renderer", "gpu.gl.version",
        "build.soc_manufacturer")

_CPU, _INTEGRATED, _DISCRETE, _VIRTUAL = 4, 1, 2, 3
# SoC manufacturer (lower case) -> Vulkan vendor IDs of the integrated GPUs it ships.
_ARM, _PCI_ARM_ALT = 0x13B5, 0x1010
_SOC_VENDORS: dict[str, tuple[int, ...]] = {
    "qti": (0x5143,), "qualcomm": (0x5143,),
    "google": (_ARM, _PCI_ARM_ALT),
    "mediatek": (_ARM, _PCI_ARM_ALT),
    "samsung": (_ARM, 0x144D, 0x1002),  # Exynos Xclipse GPUs are AMD RDNA
    "spreadtrum": (_ARM, _PCI_ARM_ALT), "unisoc": (_ARM, _PCI_ARM_ALT),
}


def _devices(report: Report) -> list[dict]:
    """The device list, or [] when it is absent or not of the expected shape (the engine charges that)."""
    v = report.value("gpu.vulkan.devices")
    if report.malformed("gpu.vulkan.devices") or not isinstance(v, list):
        return []
    return [d for d in v if isinstance(d, dict)]


def evaluate(report: Report) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    devices = _devices(report)
    if not devices:
        return out
    brief = [{"name": d.get("name"), "type": int(d["type"]), "vendor_id": int(d["vendor_id"])}
             for d in devices]

    if all(d["type"] == _CPU for d in brief):
        out.append(("vulkan_cpu_device", {"devices": brief}))

    big = [d for d in brief if d["type"] in (_DISCRETE, _VIRTUAL)]
    if big:
        out.append(("vulkan_desktop_gpu", {"devices": big}))

    soc = report.value("build.soc_manufacturer")
    expected = _SOC_VENDORS.get(soc.strip().lower()) if isinstance(soc, str) else None
    integrated = [d for d in brief if d["type"] == _INTEGRATED]
    if expected and integrated and not any(d["vendor_id"] in expected for d in integrated):
        out.append(("gpu_vendor_soc_mismatch", {
            "soc_manufacturer": soc, "expected_vendor_ids": sorted(expected), "devices": integrated}))
    return out
