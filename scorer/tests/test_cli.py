import json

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
