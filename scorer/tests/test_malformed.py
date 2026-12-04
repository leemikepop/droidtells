"""Mistyped, null and pathological values must never crash the scorer (C1) or score as nothing (I1).

A malformed value is an Issue (status `malformed`) charged the family's malformed weight, never a SIGNAL.
"""

import json

import pytest
from conftest import fixture

from droidtells_score import adt_adapter
from droidtells_score.cli import main
from droidtells_score.engine import score_report
from droidtells_score.report import Report, ReportError, load_report, parse_report
from droidtells_score.rules import build_coherence
from droidtells_score.weights import load_weights

DEEP = "__deep__"  # replaced by a list nested far beyond the recursion limit
MALFORMED = [
    ("build.sdk_int", "abc"),
    ("build.sdk_int", [36]),
    ("build.sdk_int", float("nan")),
    ("build.supported_abis", 5),
    ("build.supported_abis", ["x86_64", 3]),
    ("native.compiled_abi", ["arm64-v8a"]),
    ("native.uname.machine", {"a": 1}),
]
IDS = ["sdk-str", "sdk-list", "sdk-nan", "abis-int", "abis-mixed", "compiled-list", "machine-dict"]


def _with(key, value, base="stock-avd36-universal"):
    data = fixture(base)
    data["signals"][key] = {"status": "present", "value": value, "source": "java"}
    return data


def _text(data: dict) -> str:
    depth = 100_000
    return json.dumps(data).replace(json.dumps(DEEP), "[" * depth + "]" * depth)


def _signal_codes(result):
    return {s.code for fam in result.families.values() for s in fam.signals}


def _issues(result, status):
    return [(fam.family, i) for fam in result.families.values() for i in fam.issues if i.status == status]


@pytest.mark.parametrize("key,value", MALFORMED + [("native.uname.machine", DEEP)], ids=IDS + ["deep"])
def test_malformed_value_never_crashes(tmp_path, key, value):
    path = tmp_path / "report.json"
    path.write_text(_text(_with(key, value)), encoding="utf-8")
    try:
        report = load_report(path)
    except ReportError:
        return  # rejected by the schema with a clean error
    result = score_report(report)
    assert any(i.key == key for _, i in _issues(result, "malformed"))
    assert "malformed_signal" not in _signal_codes(result)


@pytest.mark.parametrize("key,value", MALFORMED, ids=IDS)
def test_engine_flags_malformed_value_without_schema(key, value):
    # Report() skips the schema, as a caller building reports in code would.
    result = score_report(Report(_with(key, value)))
    malformed = [(fam, i) for fam, i in _issues(result, "malformed") if i.key == key]
    assert len(malformed) == 1  # charged once per key
    fam, issue = malformed[0]
    assert issue.weight == 2.0 and issue.detail == {"type": type(value).__name__}
    assert result.families[fam].score > 0
    assert "malformed_signal" not in _signal_codes(result)


def test_rule_exception_becomes_failed_issue(monkeypatch):
    def boom(report):
        raise ZeroDivisionError("x")

    monkeypatch.setattr(build_coherence, "evaluate", boom)
    result = score_report(parse_report(fixture("real-pixel-synthetic")))
    ((fam, issue),) = _issues(result, "failed")
    assert fam == "build_coherence" and result.families[fam].outcome == "FAILED"
    assert (issue.key, issue.weight, issue.detail) == ("rule:build_coherence", 2.0, {"exception": "ZeroDivisionError"})


def test_malformed_signal_weight_per_family():
    w = load_weights()
    assert set(w.malformed) == set(w.families)
    assert all(s.weight == 2.0 and s.consistency is False for s in w.malformed.values())


# --- I1: a present null / mistyped value is not "present" and not free -----------------------------

TYPED_BAD = [
    ("build.fingerprint", None),
    ("build.fingerprint", 5),
    ("build.brand", ["google"]),
    ("build.sdk_int", "36"),
    ("build.sdk_int", True),
    ("native.device_api_level", "36"),
    ("build.supported_abis", "x86_64"),
    ("build.supported_abis", ["x86_64", ""]),
    ("native.maps.translators", [None]),
    ("native.compiled_abi", 64),
    ("prop.ro.product.first_api_level", 34),
    ("prop.ro.dalvik.vm.native.bridge", None),
    ("build.unknown_future_key", None),
]


@pytest.mark.parametrize("key,value", TYPED_BAD, ids=[f"{k}={v!r}" for k, v in TYPED_BAD])
def test_schema_rejects_mistyped_or_null_present_value(key, value):
    with pytest.raises(ReportError, match=key.replace(".", r"\.")):
        parse_report(_with(key, value, "real-pixel-synthetic"))


def test_schema_accepts_empty_translator_list_and_absent_null():
    data = fixture("real-pixel-synthetic")
    assert data["signals"]["native.maps.translators"]["value"] == []
    data["signals"]["build.fingerprint"] = {"status": "absent", "value": None, "source": "java"}
    parse_report(data)


def test_engine_charges_null_fingerprint_as_malformed():
    result = score_report(Report(_with("build.fingerprint", None, "real-pixel-synthetic")))
    fam = result.families["build_coherence"]
    assert [(i.key, i.status, i.weight) for i in fam.issues] == [("build.fingerprint", "malformed", 2.0)]
    assert fam.outcome == "INCONCLUSIVE" and fam.score == 2.0  # one charge per key: malformed, not also absent
    assert result.axes["identity"].verdict == "review"


def test_engine_charges_mistyped_abis_as_malformed():
    result = score_report(Report(_with("build.supported_abis", 5, "real-pixel-synthetic")))
    fam = result.families["abi_translation"]
    assert [(i.key, i.status) for i in fam.issues] == [("build.supported_abis", "malformed")]
    assert fam.score == 2.0


# --- C1(c): the CLI never prints a traceback ------------------------------------------------------


def test_cli_deep_json_exit_2(tmp_path, capsys):
    path = tmp_path / "deep.json"
    path.write_text(_text(_with("native.uname.machine", DEEP)), encoding="utf-8")
    assert main([str(path)]) == 2
    assert main(["validate", str(path)]) == 2
    err = capsys.readouterr().err
    assert "Traceback" not in err and len(err.strip().splitlines()) == 2


def test_cli_score_unexpected_exception_exit_2(monkeypatch, capsys, tmp_path):
    import droidtells_score.cli as cli

    def boom(*a, **k):
        raise KeyError("unexpected\nsecond line")

    monkeypatch.setattr(cli, "score_report", boom)
    path = tmp_path / "r.json"
    path.write_text(json.dumps(fixture("stock-avd36-universal")), encoding="utf-8")
    assert main([str(path)]) == 2
    err = capsys.readouterr().err
    assert "Traceback" not in err and len(err.strip().splitlines()) == 1 and "KeyError" in err


def test_cli_validate_unexpected_exception_exit_2(monkeypatch, capsys, tmp_path):
    import droidtells_score.cli as cli

    def boom(*a, **k):
        raise TypeError("odd")

    monkeypatch.setattr(cli, "load_report", boom)
    assert main(["validate", str(tmp_path / "x.json")]) == 2
    err = capsys.readouterr().err
    assert "Traceback" not in err and "TypeError: odd" in err


# --- C1(d): an ADT failure is reported, not raised --------------------------------------------------


def _adt_breaks(monkeypatch):
    def boom():
        raise ImportError("no ADT here")

    monkeypatch.setattr(adt_adapter, "_adt", boom)


def test_score_with_adt_returns_error(monkeypatch):
    _adt_breaks(monkeypatch)
    out = adt_adapter.score_with_adt(parse_report(fixture("stock-avd36-universal")))
    assert out == {"error": "ImportError: no ADT here"}


def test_cli_keeps_droidtells_result_when_adt_fails(monkeypatch, capsys, tmp_path):
    _adt_breaks(monkeypatch)
    path = tmp_path / "r.json"
    path.write_text(json.dumps(fixture("stock-avd36-universal")), encoding="utf-8")
    assert main([str(path), "--adt", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["droidtells"]["axes"]["virtual"]["verdict"] == "review"
    assert out["adt"] == {"error": "ImportError: no ADT here"}
    assert main([str(path), "--adt"]) == 0
    text = capsys.readouterr().out
    assert "virtual: review" in text and "ADT error: ImportError: no ADT here" in text


def test_value_types_mirror_the_schema():
    from importlib import resources

    from droidtells_score.report import VALUE_TYPES

    schema = json.loads((resources.files("droidtells_score") / "schema" / "report-v1.schema.json")
                        .read_text(encoding="utf-8"))
    typed = {k: v["$ref"].rsplit("/", 1)[-1].removesuffix("_signal")
             for k, v in schema["properties"]["signals"]["properties"].items()}
    assert typed == VALUE_TYPES
