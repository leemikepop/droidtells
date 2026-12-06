"""Rules comparing the hw.* readings and the SoC with the device database entry of the claimed model
(docs/families/hardware_specs.md)."""

from __future__ import annotations

from .. import devices
from ..report import Report

FAMILY = "hardware_specs"
KEYS = ("build.model", "build.soc_manufacturer", "build.soc_model", "hw.mem_total_kb", "hw.display",
        "hw.cpu.count", "hw.cpu.max_freq_khz", "hw.camera.facing")


def _get(report: Report, key: str):
    """The value, or None when absent or malformed (the engine charges malformed values)."""
    if report.malformed(key):
        return None
    return report.value(key)


def _whole(value) -> int | None:
    """An integer value as int; the schema also accepts whole floats such as 2531840.0."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value)


def evaluate(report: Report) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    model = _get(report, "build.model")
    spec = devices.lookup(model) if isinstance(model, str) else None
    if spec is None:
        return out

    soc: dict = {}
    for key, expected in (("build.soc_manufacturer", spec.soc_manufacturer),
                          ("build.soc_model", spec.soc_model)):
        got = _get(report, key)
        if expected is not None and isinstance(got, str) and got.strip().lower() != expected.lower():
            soc[key] = {"reported": got, "expected": expected}
    if soc:
        out.append(("hw_soc_mismatch", {"model": model, **soc}))

    mem = _whole(_get(report, "hw.mem_total_kb"))
    if mem is not None:
        if ((spec.mem_total_kb_min is not None and mem < spec.mem_total_kb_min)
                or (spec.mem_total_kb_max is not None and mem > spec.mem_total_kb_max)):
            out.append(("hw_memory_mismatch", {
                "model": model, "mem_total_kb": mem,
                "expected_min": spec.mem_total_kb_min, "expected_max": spec.mem_total_kb_max}))

    # The int() conversions below rely on the engine's malformed check: _get returns None for a value
    # that is not of the key's type, so only well-formed displays and frequency lists get here.
    disp = _get(report, "hw.display")
    if isinstance(disp, dict):
        w, h = sorted((int(disp["width_px"]), int(disp["height_px"])))
        dpi = int(disp["density_dpi"])
        bad: dict = {}
        if spec.displays is not None and (w, h) not in spec.displays:
            bad["resolution"] = {"reported": [w, h], "expected": [list(d) for d in spec.displays]}
        if spec.density_dpi is not None and dpi not in spec.density_dpi:
            bad["density_dpi"] = {"reported": dpi, "expected": list(spec.density_dpi)}
        if bad:
            out.append(("hw_display_mismatch", {"model": model, **bad}))

    cpu: dict = {}
    count = _whole(_get(report, "hw.cpu.count"))
    if spec.cpu_count is not None and count is not None and count != spec.cpu_count:
        cpu["cpu_count"] = {"reported": count, "expected": spec.cpu_count}
    freqs = _get(report, "hw.cpu.max_freq_khz")
    if spec.cpu_max_freq_khz is not None and isinstance(freqs, list):
        unknown = sorted({int(f) for f in freqs} - set(spec.cpu_max_freq_khz))
        if unknown:
            cpu["max_freq_khz"] = {"reported": sorted({int(f) for f in freqs}),
                                   "expected": list(spec.cpu_max_freq_khz)}
    if cpu:
        out.append(("hw_cpu_mismatch", {"model": model, **cpu}))

    facing = _get(report, "hw.camera.facing")
    if isinstance(facing, list):
        back, front = facing.count("back"), facing.count("front")
        short: dict = {}
        if spec.min_back_cameras is not None and back < spec.min_back_cameras:
            short["back"] = {"reported": back, "expected_min": spec.min_back_cameras}
        if spec.min_front_cameras is not None and front < spec.min_front_cameras:
            short["front"] = {"reported": front, "expected_min": spec.min_front_cameras}
        if short:
            out.append(("hw_camera_mismatch", {"model": model, **short}))
    return out
