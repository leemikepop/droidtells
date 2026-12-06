import pytest
from conftest import FIX, fixture

from droidtells_score.report import ReportError, load_report, parse_report


def test_loads_valid_fixture():
    r = load_report(FIX / "stock-avd36-universal.json")
    assert r.flavor == "universal"
    assert r.value("build.supported_abis") == ["x86_64", "arm64-v8a"]
    assert r.present("prop.ro.dalvik.vm.native.bridge")


def test_absent_signal_has_no_value():
    data = fixture("stock-avd36-universal")
    data["signals"]["prop.ro.odm.build.fingerprint"] = {"status": "absent", "source": "native"}
    assert not parse_report(data).present("prop.ro.odm.build.fingerprint")


def test_present_signal_without_value_is_rejected():
    data = fixture("stock-avd36-universal")
    data["signals"]["build.brand"] = {"status": "present", "source": "java"}
    with pytest.raises(ReportError, match="signals.build.brand"):
        parse_report(data)


def test_unknown_schema_version_is_rejected():
    data = fixture("stock-avd36-universal")
    data["schema_version"] = 2
    with pytest.raises(ReportError, match="schema_version"):
        parse_report(data)


def test_missing_signal_key_is_none():
    assert load_report(FIX / "real-pixel-synthetic.json").signal("build.nonexistent") is None


@pytest.mark.parametrize(
    "name", ["stock-avd36-universal", "stock-avd36-armonly", "real-pixel-synthetic", "spoofed-brand"]
)
def test_all_fixtures_load_with_every_m1_key(name):
    r = load_report(FIX / f"{name}.json")
    for key in M1_KEYS:
        assert r.signal(key) is not None, key


def test_error_status_requires_error_message():
    data = fixture("stock-avd36-universal")
    data["signals"]["build.brand"] = {"status": "error", "source": "java"}
    with pytest.raises(ReportError, match="signals.build.brand"):
        parse_report(data)


def test_spoofed_brand_differs_only_in_brand():
    base, spoof = fixture("stock-avd36-universal"), fixture("spoofed-brand")
    assert spoof["signals"]["build.brand"]["value"] == "samsung"
    assert spoof["signals"]["build.fingerprint"] == base["signals"]["build.fingerprint"]


M1_KEYS = [
    "build.fingerprint", "build.brand", "build.product", "build.device", "build.model",
    "build.manufacturer", "build.board", "build.id", "build.incremental", "build.release",
    "build.sdk_int", "build.type", "build.tags", "build.supported_abis",
    "native.compiled_abi", "native.uname.sysname", "native.uname.release", "native.uname.machine",
    "native.hwcap", "native.maps.translators", "native.device_api_level",
    "prop.ro.product.first_api_level", "prop.ro.product.cpu.abilist",
    "prop.ro.dalvik.vm.isa.arm", "prop.ro.dalvik.vm.isa.arm64",
    "prop.ro.enable.native.bridge.exec", "prop.ro.dalvik.vm.native.bridge",
    "prop.ro.build.fingerprint", "prop.ro.system.build.fingerprint",
    "prop.ro.vendor.build.fingerprint", "prop.ro.odm.build.fingerprint",
    "prop.ro.product.build.fingerprint",
]


def test_unknown_source_is_rejected():
    data = fixture("stock-avd36-universal")
    data["signals"]["build.brand"] = {"status": "present", "value": "google", "source": "bogus"}
    with pytest.raises(ReportError, match="signals.build.brand"):
        parse_report(data)


NEW_BUILD_PROPS = [
    "ro.system_ext.build.fingerprint", "ro.vendor_dlkm.build.fingerprint",
    "ro.odm_dlkm.build.fingerprint", "ro.system_dlkm.build.fingerprint",
    "ro.product.vendor.device", "ro.product.odm.device",
    "ro.system.build.id", "ro.system_ext.build.id", "ro.product.build.id",
    "ro.vendor.build.version.release", "ro.vendor.build.id",
    "ro.board.api_level", "ro.board.first_api_level", "ro.vendor.api_level",
    "ro.build.version.release_or_codename",
]


@pytest.mark.parametrize("name", NEW_BUILD_PROPS)
def test_new_build_props_are_typed_strings(name):
    from droidtells_score.report import VALUE_TYPES

    key = f"prop.{name}"
    assert VALUE_TYPES[key] == "string"
    data = fixture("stock-avd36-universal")
    data["signals"][key] = {"status": "present", "value": 34, "source": "native"}
    with pytest.raises(ReportError, match=key):
        parse_report(data)
    data["signals"][key] = {"status": "present", "value": "34", "source": "native"}
    assert parse_report(data).value(key) == "34"


def test_present_empty_string_is_rejected():
    data = fixture("stock-avd36-universal")
    data["signals"]["build.brand"] = {"status": "present", "value": "", "source": "java"}
    with pytest.raises(ReportError, match="signals.build.brand"):
        parse_report(data)


def _vulkan_device(**over):
    d = {"name": "llvmpipe (LLVM 21.1.2, 256 bits)", "type": 4, "vendor_id": 65541, "device_id": 0,
         "api_version": "1.3.255"}
    d.update(over)
    return d


def _with_vulkan(devices):
    data = fixture("stock-avd36-universal")
    data["signals"]["gpu.vulkan.devices"] = {"status": "present", "value": devices, "source": "native"}
    return data


def test_valid_vulkan_devices_validate():
    r = parse_report(_with_vulkan([_vulkan_device()]))
    assert r.present("gpu.vulkan.devices")
    assert not r.malformed("gpu.vulkan.devices")


def test_vulkan_device_missing_vendor_id_is_rejected_and_malformed():
    device = _vulkan_device()
    del device["vendor_id"]
    with pytest.raises(ReportError, match="gpu.vulkan.devices"):
        parse_report(_with_vulkan([device]))
    from droidtells_score.report import Report
    assert Report(_with_vulkan([device])).malformed("gpu.vulkan.devices")


def test_vulkan_device_with_string_type_is_rejected_and_malformed():
    bad = _vulkan_device(type="4")
    with pytest.raises(ReportError, match="gpu.vulkan.devices"):
        parse_report(_with_vulkan([bad]))
    from droidtells_score.report import Report
    assert Report(_with_vulkan([bad])).malformed("gpu.vulkan.devices")


def test_vulkan_devices_extra_field_or_empty_list_is_malformed():
    from droidtells_score.report import Report
    assert Report(_with_vulkan([_vulkan_device(extra=1)])).malformed("gpu.vulkan.devices")
    assert Report(_with_vulkan([])).malformed("gpu.vulkan.devices")


# --- Milestone 2b task 2: sensors and hardware -------------------------------------------------

def _sensor(**over):
    s = {"type": 1, "string_type": "android.sensor.accelerometer", "name": "Goldfish 3-axis Accelerometer",
         "vendor": "The Android Open Source Project", "version": 1, "max_range": 39.3,
         "resolution": 0.0, "min_delay_us": 10000}
    s.update(over)
    return s


def _accel(**over):
    s = {"samples": 200, "distinct_x": 3, "distinct_y": 4, "distinct_z": 5, "var_x": 0.01, "var_y": 0.0,
         "var_z": 1, "dt_mean_ms": 10.0, "dt_sd_ms": 0.5}
    s.update(over)
    return s


def _display(**over):
    d = {"width_px": 1080, "height_px": 2400, "density_dpi": 420}
    d.update(over)
    return d


def _with(key, value, source="java"):
    data = fixture("stock-avd36-universal")
    data["signals"][key] = {"status": "present", "value": value, "source": source}
    return data


def _assert_valid(key, value):
    r = parse_report(_with(key, value))
    assert r.present(key)
    assert not r.malformed(key)


def _assert_invalid(key, value):
    from droidtells_score.report import Report
    with pytest.raises(ReportError, match=key.replace(".", r"\.")):
        parse_report(_with(key, value))
    assert Report(_with(key, value)).malformed(key)


def test_valid_sensor_hardware_values_validate():
    _assert_valid("sensors.features", ["android.hardware.sensor.accelerometer"])
    _assert_valid("sensors.list", [_sensor()])
    _assert_valid("sensors.accel.stats", _accel())
    _assert_valid("hw.mem_total_kb", 2531840)
    _assert_valid("hw.display", _display())
    _assert_valid("hw.cpu.count", 8)
    _assert_valid("hw.cpu.max_freq_khz", [1800000, 2400000])
    _assert_valid("hw.camera.facing", ["back", "front"])


def test_sensor_name_and_vendor_may_be_empty_strings():
    _assert_valid("sensors.list", [_sensor(name="", vendor="")])


def test_sensor_list_field_errors_are_rejected_and_malformed():
    bad_missing = _sensor()
    del bad_missing["min_delay_us"]
    for bad in (bad_missing, _sensor(type="1"), _sensor(max_range="39"), _sensor(version=True),
                _sensor(extra=1), _sensor(name=None), _sensor(resolution=True)):
        _assert_invalid("sensors.list", [bad])
    _assert_invalid("sensors.list", "x")


def test_accel_stats_field_errors_are_rejected_and_malformed():
    bad_missing = _accel()
    del bad_missing["dt_sd_ms"]
    for bad in (bad_missing, _accel(samples=1.5), _accel(distinct_x="3"), _accel(var_x="0.1"),
                _accel(var_y=True), _accel(dt_mean_ms=None), _accel(extra=0)):
        _assert_invalid("sensors.accel.stats", bad)
    _assert_invalid("sensors.accel.stats", [_accel()])


def test_display_field_errors_are_rejected_and_malformed():
    bad_missing = _display()
    del bad_missing["density_dpi"]
    for bad in (bad_missing, _display(width_px="1080"), _display(height_px=2400.5), _display(extra=1)):
        _assert_invalid("hw.display", bad)


def test_integer_array_and_scalar_hardware_errors():
    _assert_invalid("hw.cpu.max_freq_khz", [1800000, "2400000"])
    _assert_invalid("hw.cpu.max_freq_khz", [1800000, 2.5])
    _assert_invalid("hw.cpu.max_freq_khz", 1800000)
    _assert_invalid("hw.mem_total_kb", "2531840")
    _assert_invalid("hw.cpu.count", 8.5)
    _assert_invalid("hw.camera.facing", ["back", 1])
    _assert_invalid("sensors.features", [1])
