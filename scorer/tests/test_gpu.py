"""GPU rules (docs/families/gpu.md). The stock AVD values are those of docs/notes/avd-gpu-sensors-hardware.md,
section "What the app sees (M2b collector)"."""

from conftest import fixture

from droidtells_score.engine import score_report
from droidtells_score.render import render_markdown
from droidtells_score.report import Report, parse_report
from droidtells_score.rules import gpu

QUALCOMM, MALI, MESA = 0x5143, 0x13B5, 65541


def dev(type_: int, vendor: int, name: str = "gpu") -> dict:
    return {"name": name, "type": type_, "vendor_id": vendor, "device_id": 1, "api_version": "1.3.0"}


def make(devices=None, soc=None) -> dict:
    data = fixture("stock-avd36-universal")
    sigs = data["signals"]
    if devices is not None:
        sigs["gpu.vulkan.devices"] = {"status": "present", "value": devices, "source": "native"}
    if soc is not None:
        sigs["build.soc_manufacturer"] = {"status": "present", "value": soc, "source": "java"}
    return data


def codes_of(data: dict) -> list[str]:
    return [c for c, _ in gpu.evaluate(parse_report(data))]


def test_stock_avd_has_one_cpu_device():
    data = make([dev(4, MESA, "llvmpipe (LLVM 21.1.2, 256 bits)")], soc="AOSP")
    assert codes_of(data) == ["vulkan_cpu_device"]


def test_cpu_device_needs_every_device_cpu():
    assert codes_of(make([dev(4, MESA), dev(1, QUALCOMM)], soc="AOSP")) == []


def test_other_only_is_silent():
    assert codes_of(make([dev(0, MESA)], soc="QTI")) == []


def test_desktop_and_virtual_types_fire():
    assert codes_of(make([dev(2, 0x10DE)], soc="AOSP")) == ["vulkan_desktop_gpu"]
    assert codes_of(make([dev(1, QUALCOMM), dev(3, 1)], soc="QTI")) == ["vulkan_desktop_gpu"]


def test_integrated_qualcomm_with_qti_is_silent():
    assert codes_of(make([dev(1, QUALCOMM, "Adreno")], soc="QTI")) == []
    assert codes_of(make([dev(1, QUALCOMM, "Adreno")], soc="qualcomm")) == []


def test_mali_device_with_qti_is_a_mismatch():
    assert codes_of(make([dev(1, MALI, "Mali")], soc="QTI")) == ["gpu_vendor_soc_mismatch"]


def test_other_manufacturers_and_types():
    assert codes_of(make([dev(1, MALI)], soc="Samsung")) == []
    assert codes_of(make([dev(1, 0x144D)], soc="Samsung")) == []
    assert codes_of(make([dev(1, 0x1002)], soc="Samsung")) == []  # Xclipse (AMD RDNA)
    assert codes_of(make([dev(1, QUALCOMM)], soc="Samsung")) == ["gpu_vendor_soc_mismatch"]
    assert codes_of(make([dev(1, 0x1010)], soc="MediaTek")) == []
    assert codes_of(make([dev(1, QUALCOMM)], soc="Unisoc")) == ["gpu_vendor_soc_mismatch"]
    assert codes_of(make([dev(1, QUALCOMM)], soc="Google")) == ["gpu_vendor_soc_mismatch"]
    assert codes_of(make([dev(1, QUALCOMM)], soc="SomethingElse")) == []


def test_mismatch_ignores_non_integrated_devices():
    # No type-1 device at all: nothing to compare, the CPU device speaks for itself.
    assert codes_of(make([dev(4, MESA)], soc="QTI")) == ["vulkan_cpu_device"]
    assert codes_of(make([dev(0, MALI)], soc="QTI")) == []


def test_malformed_values_are_skipped():
    data = make([{"name": "x"}], soc="QTI")  # the schema would refuse it; the rule must still not raise
    assert gpu.evaluate(Report(data)) == []
    data["signals"]["gpu.vulkan.devices"] = {"status": "absent", "source": "native"}
    assert gpu.evaluate(Report(data)) == []


def test_keys_cover_what_the_rule_reads():
    assert set(gpu.KEYS) >= {"gpu.vulkan.devices", "build.soc_manufacturer"}
    assert gpu.FAMILY == "gpu"


def test_stock_avd_is_likely_virtual_and_corroborated():
    data = make([dev(4, MESA, "llvmpipe (LLVM 21.1.2, 256 bits)")], soc="AOSP")
    r = score_report(parse_report(data)).to_dict()
    assert r["policy_version"] == "v3"
    assert r["families"]["gpu"]["score"] == 3.0 and r["families"]["gpu"]["strength"] == "STRONG"
    assert r["axes"]["virtual"]["verdict"] == "likely_virtual" and r["axes"]["virtual"]["corroborated"] is True
    assert r["axes"]["virtual"]["score"] == 7.0


def test_real_phone_new_families_not_observed(real_pixel):
    r = score_report(real_pixel).to_dict()
    for fam in ("gpu", "sensors", "hardware_specs"):
        assert r["families"][fam]["outcome"] == "NOT_OBSERVED" and r["families"][fam]["issues"] == []
    assert r["axes"]["virtual"]["verdict"] == "likely_real" and r["axes"]["virtual"]["score"] == 0.0


def test_device_name_is_escaped_in_markdown():
    data = make([dev(4, MESA, "<b>|x")], soc="AOSP")
    md = render_markdown(score_report(parse_report(data)).to_dict())
    assert "<b>" not in md.replace("<details>", "").replace("<summary>", "")
    assert "&lt;b&gt;" in md
    assert r"\|x" in md


def test_gl_strings_are_gpu_observations_and_no_signal():
    data = make([dev(1, QUALCOMM, "Adreno")], soc="QTI")
    for key, v in (("gpu.gl.vendor", "llvmpipe-ish"), ("gpu.gl.renderer", "Mesa SwiftShader"),
                   ("gpu.gl.version", "OpenGL ES 3.0")):
        data["signals"][key] = {"status": "present", "value": v, "source": "native"}
    fam = score_report(parse_report(data)).to_dict()["families"]["gpu"]
    keys = [o["key"] for o in fam["observations"]]
    assert {"gpu.gl.vendor", "gpu.gl.renderer", "gpu.gl.version"} <= set(keys)
    assert fam["signals"] == [] and fam["issues"] == []
    assert codes_of(data) == []
