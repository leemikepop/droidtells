import json

from droidtells_lab.redact import check, main as redact_main, redact


def report_with(signals: dict) -> dict:
    return {"schema_version": 1,
            "signals": {k: {"source": "java", "status": "present", "value": v}
                        for k, v in signals.items()}}


def test_redacts_identifier_keys():
    out, keys = redact(report_with({"prop.ro.serialno": "R5CT1234ABC"}))
    assert out["signals"]["prop.ro.serialno"]["value"] == "<redacted>" and keys == ["prop.ro.serialno"]


def test_redacts_imei_like_value_in_unexpected_key():
    out, keys = redact(report_with({"native.uname.version": "build 356938035643809 smp"}))
    assert "356938035643809" not in json.dumps(out) and "native.uname.version" in keys


def test_redacts_mac_and_email_in_lists():
    out, _ = redact(report_with({"native.maps.translators": ["aa:bb:cc:dd:ee:ff", "x@example.com"]}))
    assert out["signals"]["native.maps.translators"]["value"] == ["<redacted>", "<redacted>"]


def test_fingerprint_is_not_redacted():
    fp = "google/tokay/tokay:16/BP2A.250605.031/13578943:user/release-keys"
    out, keys = redact(report_with({"build.fingerprint": fp}))
    assert out["signals"]["build.fingerprint"]["value"] == fp and keys == []


def test_uname_machine_is_not_an_identifier():
    # "machine" contains "mac" but is the CPU architecture the scorer needs.
    out, keys = redact(report_with({"native.uname.machine": "aarch64"}))
    assert out["signals"]["native.uname.machine"]["value"] == "aarch64" and keys == []
    assert check(out) == []


def test_redactions_recorded_sorted_unique_and_input_untouched():
    rep = report_with({"prop.ro.serialno": "S1", "x.imei": "356938035643809", "a.b": "u@e.com"})
    snapshot = json.dumps(rep)
    out, keys = redact(rep)
    assert json.dumps(rep) == snapshot
    assert keys == sorted(set(keys)) == ["a.b", "prop.ro.serialno", "x.imei"]
    assert out["redactions"] == keys
    assert check(out) == []


def test_check_lists_unredacted_keys():
    assert check(report_with({"x.imei": "356938035643809", "ok": "fine"})) == ["x.imei"]


def test_check_cli_exit_1_on_violation(tmp_path):
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "report.json").write_text(json.dumps(report_with({"x.imei": "356938035643809"})))
    assert redact_main(["--check", str(tmp_path)]) == 1


def test_check_cli_exit_0_on_clean(tmp_path):
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "report.json").write_text(json.dumps(report_with({"build.model": "Pixel 9"})))
    assert redact_main(["--check", str(tmp_path)]) == 0
