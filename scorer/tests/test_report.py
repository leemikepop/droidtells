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
