"""hardware_specs rules and the device database (docs/families/hardware_specs.md). The stock AVD values are those
of docs/notes/avd-gpu-sensors-hardware.md, section "What the app sees (M2b collector)"."""

import glob
import json
from pathlib import Path

import pytest
from conftest import fixture

from droidtells_score import devices
from droidtells_score.devices import DeviceSpec, parse_spec
from droidtells_score.engine import score_report
from droidtells_score.report import Report, load_report, parse_report
from droidtells_score.rules import hardware_specs

ROOT = Path(__file__).resolve().parents[2]
AVD = {"hw.mem_total_kb": 2531840, "hw.display": {"width_px": 320, "height_px": 640, "density_dpi": 160},
       "hw.cpu.count": 4, "hw.cpu.max_freq_khz": [2700000] * 4, "hw.camera.facing": ["back"],
       "build.soc_manufacturer": "AOSP", "build.soc_model": "ranchu"}
# Measured on verified-clean phones, 2026-12-06 (docs/notes/real-device-observations.md).
PIXEL_OK = {"hw.mem_total_kb": 7647536, "hw.display": {"width_px": 1080, "height_px": 2400, "density_dpi": 420},
            "hw.cpu.count": 8, "hw.cpu.max_freq_khz": [1803000] * 4 + [2348000] * 2 + [2850000] * 2,
            "hw.camera.facing": ["back", "front"], "build.soc_manufacturer": "Google", "build.soc_model": "GS201"}


XIAOMI_OK = {"hw.mem_total_kb": 11427552, "hw.display": {"width_px": 1080, "height_px": 2400, "density_dpi": 440},
             "hw.cpu.count": 8, "hw.cpu.max_freq_khz": [1785600] * 4 + [2496000] * 3 + [2995200],
             "hw.camera.facing": ["back", "front"], "build.soc_manufacturer": "QTI", "build.soc_model": "SM8450"}


def make(model: str, values: dict) -> dict:
    data = fixture("stock-avd36-universal")
    s = data["signals"]
    s["build.model"] = {"status": "present", "value": model, "source": "java"}
    for k, v in values.items():
        s[k] = {"status": "present", "value": v, "source": "java"}
    return data


def codes_of(data: dict) -> list[str]:
    return [c for c, _ in hardware_specs.evaluate(parse_report(data))]


def test_pixel_7_with_stock_avd_values_fires_every_finding():
    # the AVD's single "back" camera is also short of the Pixel 7's front camera
    assert codes_of(make("Pixel 7", AVD)) == ["hw_soc_mismatch", "hw_memory_mismatch", "hw_display_mismatch",
                                              "hw_cpu_mismatch", "hw_camera_mismatch"]


def test_missing_front_camera_fires_camera_finding():
    out = codes_of(make("Pixel 7", {**PIXEL_OK, "hw.camera.facing": ["back"]}))
    assert out == ["hw_camera_mismatch"]


def test_genuine_pixel_7_values_are_silent():
    assert codes_of(make("Pixel 7", PIXEL_OK)) == []


def test_measured_xiaomi_12_values_are_silent():
    assert codes_of(make("2201123G", XIAOMI_OK)) == []


def test_xiaomi_12_claim_with_pixel_or_avd_values_fires():
    assert "hw_soc_mismatch" in codes_of(make("2201123G", {**XIAOMI_OK, **PIXEL_OK}))
    assert codes_of(make("2201123G", AVD)) == ["hw_soc_mismatch", "hw_memory_mismatch", "hw_display_mismatch",
                                               "hw_cpu_mismatch", "hw_camera_mismatch"]


def test_unmeasured_frequency_or_density_fires_on_the_measured_entries():
    assert codes_of(make("Pixel 7", {**PIXEL_OK, "hw.cpu.max_freq_khz": [2700000] * 8})) == ["hw_cpu_mismatch"]
    d = {"width_px": 1080, "height_px": 2400, "density_dpi": 320}
    assert codes_of(make("Pixel 7", {**PIXEL_OK, "hw.display": d})) == ["hw_display_mismatch"]


def test_xiaomi_12_both_model_codes_and_both_ram_variants_are_silent():
    ok = {"hw.mem_total_kb": 7400000, "hw.display": {"width_px": 1080, "height_px": 2400, "density_dpi": 440},
          "hw.cpu.count": 8, "hw.camera.facing": ["back", "back", "back", "front"]}
    for model in ("2201123G", "2201123C"):
        assert codes_of(make(model, ok)) == []
    assert codes_of(make("2201123C", {**ok, "hw.mem_total_kb": 11500000})) == []


def test_unknown_models_do_nothing():
    for model in ("Pixel 7a", "sdk_gphone64_x86_64", "pixel 7"):
        assert codes_of(make(model, AVD)) == []


def test_lower_mode_in_use_matches_largest_mode_and_swapped_axes():
    assert codes_of(make("Pixel 7", {**PIXEL_OK, "hw.display": {"width_px": 2400, "height_px": 1080,
                                                                  "density_dpi": 420}})) == []


def test_five_camera_ids_including_logical_ones_are_silent():
    facing = ["back", "front", "back", "back", "front"]
    assert codes_of(make("Pixel 7", {**PIXEL_OK, "hw.camera.facing": facing})) == []


def test_absent_keys_are_not_checked_and_not_an_issue():
    data = make("Pixel 7", {})
    for k in AVD:
        data["signals"].pop(k, None)
    assert codes_of(data) == []
    fam = score_report(parse_report(data)).families["hardware_specs"]
    assert fam.issues == [] and fam.signals == []


def test_malformed_value_is_left_to_the_engine():
    data = make("Pixel 7", {**PIXEL_OK, "hw.display": {"width_px": 1}})
    assert hardware_specs.evaluate(Report(data)) == []


def test_entry_without_soc_model_does_no_soc_check(monkeypatch):
    spec = DeviceSpec(models=("Fake 1",), sources=("test",), soc_manufacturer="Google")
    monkeypatch.setattr(devices, "lookup", lambda m: spec if m == "Fake 1" else None)
    assert codes_of(make("Fake 1", {"build.soc_manufacturer": "google", "build.soc_model": "whatever"})) == []
    assert codes_of(make("Fake 1", {"build.soc_manufacturer": "QTI"})) == ["hw_soc_mismatch"]


def test_cpu_frequency_check_when_an_entry_has_it(monkeypatch):
    spec = DeviceSpec(models=("Fake 1",), sources=("test",), cpu_max_freq_khz=(1803000, 2348000, 2850000),
                      density_dpi=(420,))
    monkeypatch.setattr(devices, "lookup", lambda m: spec)
    assert codes_of(make("Fake 1", PIXEL_OK)) == []
    assert codes_of(make("Fake 1", {**PIXEL_OK, "hw.cpu.max_freq_khz": [2700000]})) == ["hw_cpu_mismatch"]
    d = {"width_px": 1080, "height_px": 2400, "density_dpi": 320}
    assert codes_of(make("Fake 1", {**PIXEL_OK, "hw.display": d})) == ["hw_display_mismatch"]


def test_findings_are_scored_in_the_virtual_axis():
    result = score_report(parse_report(make("Pixel 7", AVD)))
    sigs = {s.code for s in result.families["hardware_specs"].signals}
    assert sigs == {"hw_soc_mismatch", "hw_memory_mismatch", "hw_display_mismatch", "hw_cpu_mismatch",
                    "hw_camera_mismatch"}


def test_whole_floats_are_checked_like_integers():
    avd = {**AVD, "hw.mem_total_kb": 2531840.0, "hw.cpu.count": 4.0}
    assert codes_of(make("Pixel 7", avd)) == codes_of(make("Pixel 7", AVD))
    assert "hw_memory_mismatch" in codes_of(make("Pixel 7", avd))
    assert "hw_cpu_mismatch" in codes_of(make("Pixel 7", avd))
    assert codes_of(make("Pixel 7", {**PIXEL_OK, "hw.mem_total_kb": 7647536.0, "hw.cpu.count": 8.0})) == []


def _real_phone_reports():
    for path in sorted(glob.glob(str(ROOT / "results" / "*" / "report.json"))):
        report = load_report(Path(path))
        if report.value("build.model") in ("Pixel 7", "2201123G"):
            yield pytest.param(report, id=Path(path).parent.name)


@pytest.mark.parametrize("report", list(_real_phone_reports()))
def test_committed_real_phone_reports_raise_no_hardware_finding(report):
    # older runs lack the hw.* keys (nothing to compare); the M2b runs carry them and match the entries
    assert hardware_specs.evaluate(report) == []


def test_shipped_entries_load_and_have_sources():
    specs = devices.load_all()
    assert devices.lookup("Pixel 7") is not None and devices.lookup("2201123C") is devices.lookup("2201123G")
    assert all(s.sources for s in specs)


@pytest.mark.parametrize("data,msg", [
    ({"models": ["a"], "sources": ["s"], "bogus": 1}, "unknown field"),
    ({"models": ["a"], "sources": ["s"], "cpu_count": "8"}, "wrong type"),
    ({"models": ["a"]}, "missing field"),
    ({"models": ["a"], "sources": ["s"], "displays": [[2400, 1080]]}, "width <= height"),
    ({"models": ["a"], "sources": ["s"], "mem_total_kb_min": 5, "mem_total_kb_max": 1}, "above"),
])
def test_invalid_entry_is_a_value_error_naming_the_file(data, msg):
    with pytest.raises(ValueError, match=r"bad\.json.*" + msg):
        parse_spec(data, "bad.json")


class _Root:
    """Stands in for resources.files(...) / "devices": a directory of entries."""

    def __init__(self, path):
        self.path = path

    def __truediv__(self, name):
        return self

    def iterdir(self):
        return self.path.iterdir()


def _load_from(monkeypatch, tmp_path, files: dict):
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(devices.resources, "files", lambda pkg: _Root(tmp_path))
    devices.load_all.cache_clear()
    try:
        return devices.load_all()
    finally:
        devices.load_all.cache_clear()


ENTRY = '{"models": ["M1"], "sources": ["s"]}'


def test_duplicate_model_code_across_files_is_a_value_error(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match=r"b\.json.*'M1'.*a\.json"):
        _load_from(monkeypatch, tmp_path, {"a.json": ENTRY, "b.json": ENTRY})


def test_invalid_json_entry_is_a_value_error_naming_the_file(monkeypatch, tmp_path):
    with pytest.raises(ValueError, match=r"broken\.json.*not valid JSON"):
        _load_from(monkeypatch, tmp_path, {"broken.json": "{"})


def test_json_files_are_package_data_listed_in_pyproject():
    assert "devices/*.json" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert json.loads((ROOT / "scorer/src/droidtells_score/devices/pixel-7.json").read_text("utf-8"))["models"]
