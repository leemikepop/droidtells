import json

import pytest

from conftest import FIX

from droidtells_score.adt_adapter import ADT_COMMIT
from droidtells_score.cli import main


def test_cli_invalid_report_exit_2(tmp_path, capsys):
    p = tmp_path / "bad.json"
    p.write_text('{"schema_version": 2}')
    assert main([str(p)]) == 2 and "Traceback" not in capsys.readouterr().err


def test_cli_json_has_adt(capsys):
    assert main([str(FIX / "stock-avd36-universal.json"), "--adt", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["adt"]["commit"] == ADT_COMMIT


def test_cli_json_without_adt(capsys):
    assert main([str(FIX / "stock-avd36-universal.json"), "--json"]) == 0
    assert "adt" not in json.loads(capsys.readouterr().out)


def test_cli_validate(tmp_path, capsys):
    assert main(["validate", str(FIX / "stock-avd36-universal.json")]) == 0
    p = tmp_path / "bad.json"
    p.write_text("{}")
    assert main(["validate", str(FIX / "stock-avd36-universal.json"), str(p)]) == 2


def test_cli_human_summary(capsys):
    assert main([str(FIX / "stock-avd36-universal.json"), "--adt"]) == 0
    assert "ADT" in capsys.readouterr().out


def test_cli_json_has_both_axes(capsys):
    assert main([str(FIX / "stock-avd36-armonly.json"), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)["droidtells"]
    assert out["policy_version"] == "v2"
    assert out["axes"]["virtual"]["verdict"] == "likely_virtual"
    assert out["axes"]["identity"]["verdict"] == "consistent"
    assert out["families"]["abi_translation"]["outcome"] == "OBSERVED"


def test_cli_human_summary_shows_both_axes(capsys):
    assert main([str(FIX / "spoofed-brand.json")]) == 0
    text = capsys.readouterr().out
    assert "virtual: review  4.0 / 4.0" in text and "identity: review  2.5 / 4.0" in text
    assert "Reference policy v2" in text
    assert "build_coherence  OBSERVED · MODERATE  2.5 / 4.0" in text and "fingerprint_incoherent" in text


def test_cli_markdown(capsys):
    assert main([str(FIX / "stock-avd36-armonly.json"), "--markdown"]) == 0
    md = capsys.readouterr().out
    assert "| virtual | `likely_virtual` | 4.0 / 4.0 |" in md and "<details>" in md


def test_cli_json_and_markdown_are_exclusive(capsys):
    with pytest.raises(SystemExit) as e:
        main([str(FIX / "stock-avd36-armonly.json"), "--json", "--markdown"])
    assert e.value.code == 2


def test_cli_render_error_is_one_line_exit_2(capsys, monkeypatch):
    import droidtells_score.cli as cli

    monkeypatch.setattr(cli, "score_report", lambda r: type("R", (), {"to_dict": lambda self: {"verdict": "x"}})())
    assert main([str(FIX / "stock-avd36-armonly.json")]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error:") and "policy" in err and "Traceback" not in err


def test_cli_deeply_nested_evidence_is_one_line_exit_2(capsys, monkeypatch):
    import droidtells_score.cli as cli
    from test_render import _nested, score_with_evidence

    score = score_with_evidence({"a": _nested()})
    monkeypatch.setattr(cli, "score_report", lambda r: type("R", (), {"to_dict": lambda self: score})())
    for flag in ([], ["--markdown"]):
        assert main([str(FIX / "stock-avd36-armonly.json"), *flag]) == 2
        err = capsys.readouterr().err
        assert err.startswith("error:") and err.count("\n") == 1 and "Traceback" not in err
