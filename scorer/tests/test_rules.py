from conftest import fixture, codes


def test_empty_bridge_value_zero_is_not_a_finding():
    data = fixture("real-pixel-synthetic"); data["signals"]["prop.ro.dalvik.vm.native.bridge"] = {"status": "present", "value": "0", "source": "native"}
    assert "native_bridge_props" not in codes(data)


def test_first_api_after_sdk():
    data = fixture("real-pixel-synthetic"); data["signals"]["prop.ro.product.first_api_level"]["value"] = "37"
    assert "first_api_after_sdk" in codes(data)


def test_vendor_fingerprint_of_another_device_is_an_identity_mismatch():
    data = fixture("real-pixel-synthetic")
    for part in ("vendor", "odm"):
        data["signals"][f"prop.ro.{part}.build.fingerprint"] = {"status": "present", "value": "google/sdk_gphone64_x86_64/emu64xa:16/X/1:user/release-keys", "source": "native"}
    found = codes(data)
    assert "partition_identity_mismatch" in found
    assert "partition_fingerprint_mismatch" not in found
