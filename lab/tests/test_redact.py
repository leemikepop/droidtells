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


# --- C2: `error` strings and every result file are covered --------------------------------------

def error_signal(error: str) -> dict:
    return {"source": "native", "status": "error", "error": error}


def test_redacts_identifier_inside_error_string():
    rep = {"schema_version": 1, "signals": {"native.hwcap": error_signal("read failed 356938035643809 x")}}
    out, keys = redact(rep)
    assert out["signals"]["native.hwcap"]["error"] == "read failed <redacted> x"
    assert keys == ["native.hwcap"] and out["redactions"] == ["native.hwcap"]
    assert check(out) == []


def test_identifier_key_error_is_redacted_whole():
    # The error of an identifier signal can quote the identifier in any format, so none of it is kept.
    rep = {"schema_version": 1, "signals": {"prop.ro.serialno": error_signal("bad serial R5CT1234ABC")}}
    out, keys = redact(rep)
    assert out["signals"]["prop.ro.serialno"]["error"] == "<redacted>" and keys == ["prop.ro.serialno"]
    assert check(out) == []


def test_check_flags_unredacted_error():
    rep = {"schema_version": 1, "signals": {"native.hwcap": error_signal("mail me at a@b.com"),
                                            "prop.ro.serialno": error_signal("R5CT1234ABC")}}
    assert check(rep) == ["native.hwcap", "prop.ro.serialno"]


def _run_dir(tmp_path, report=None, **files):
    d = tmp_path / "r"
    d.mkdir()
    (d / "report.json").write_text(json.dumps(report or report_with({"build.model": "Pixel 9"})))
    for name, obj in files.items():
        (d / f"{name}.json").write_text(json.dumps(obj))
    return d


def test_check_cli_scans_score_and_manifest(tmp_path, capsys):
    _run_dir(tmp_path, score={"droidtells": {"families": {"f": {"signals": [{"evidence": {"x": "356938035643809"}}]}}}},
             manifest={"target": {"model": "x@example.com"}})
    assert redact_main(["--check", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "score.json" in err and "manifest.json" in err


def test_check_cli_scans_report_outside_signals(tmp_path, capsys):
    rep = report_with({"build.model": "Pixel 9"})
    rep["app"] = {"package": "aa:bb:cc:dd:ee:ff"}
    _run_dir(tmp_path, rep)
    assert redact_main(["--check", str(tmp_path)]) == 1
    assert "report.json" in capsys.readouterr().err


def test_check_cli_clean_run_dir_with_all_files(tmp_path):
    _run_dir(tmp_path, score={"droidtells": {"axes": {"virtual": {"verdict": "review"}}}}, manifest={"run_id": "r"})
    assert redact_main(["--check", str(tmp_path)]) == 0


def test_check_cli_missing_dir_exit_2(tmp_path, capsys):
    assert redact_main(["--check", str(tmp_path / "nope")]) == 2
    assert "nope" in capsys.readouterr().err


def test_check_cli_dir_without_report_exit_2(tmp_path, capsys):
    (tmp_path / "empty").mkdir()
    (tmp_path / "empty" / "notes.json").write_text("{}")
    assert redact_main(["--check", str(tmp_path / "empty")]) == 2
    assert "no report.json" in capsys.readouterr().err


def test_check_cli_scans_summary_md(tmp_path, capsys):
    d = _run_dir(tmp_path)
    (d / "summary.md").write_text("# run\n\n| key | value |\n| a | aa:bb:cc:dd:ee:ff |\n", encoding="utf-8")
    assert redact_main(["--check", str(tmp_path)]) == 1
    assert "summary.md" in capsys.readouterr().err


def test_check_cli_clean_summary_md(tmp_path):
    d = _run_dir(tmp_path)
    (d / "summary.md").write_text("# run\n\nvirtual review 4.0\n", encoding="utf-8")
    assert redact_main(["--check", str(tmp_path)]) == 0


def test_fifteen_fractional_digits_are_not_an_imei(tmp_path):
    d = _run_dir(tmp_path)
    (d / "summary.md").write_text("| max_range | 0.459999084472656 |\n", encoding="utf-8")
    assert redact_main(["--check", str(tmp_path)]) == 0
    assert check({"signals": {"x": {"value": "490154203237518"}}}) == ["x"]


def test_imei_after_a_dot_or_a_label_is_still_found():
    for text in ("imei.356938035643809", "x 356938035643809.", "see.356938035643809"):
        assert check({"signals": {"x": {"value": text}}}) == ["x"], text
    # a 16-digit run is not an IMEI-like number, and no other pattern matches it
    assert check({"signals": {"x": {"value": "3569380356438091"}}}) == []
