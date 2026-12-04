import json
from datetime import UTC, datetime, timedelta, timezone

import pytest

from droidtells_lab.results import make_run_id, write_results

REPORT = {"schema_version": 1, "app": {"flavor": "universal"}, "signals": {"x": "é"}}
SCORE = {"droidtells": {"axes": {"virtual": {"verdict": "review"}}}, "adt": {"raw": {}}}
MANIFEST = {"run_id": "r1", "target": {"kind": "avd"}}


def test_run_id_format():
    assert make_run_id(datetime(2026, 12, 1, 8, 0, 0, tzinfo=UTC), "baseline-stock", "armOnly",
                       "API 36.0") == "20261201T080000Z-baseline-stock-armOnly-api36.0"


def test_run_id_converts_to_utc():
    jst = datetime(2026, 12, 1, 17, 0, 0, tzinfo=timezone(timedelta(hours=9)))
    assert make_run_id(jst, "m", "universal", "api36.0").startswith("20261201T080000Z-")


def test_run_id_rejects_naive_datetime():
    with pytest.raises(ValueError):
        make_run_id(datetime(2026, 12, 1, 8, 0, 0), "m", "universal", "api36.0")


@pytest.mark.parametrize("target,expected", [
    ("Pixel_9", "pixel-9"),
    ("API 33", "api33"),
    ("Galaxy/S24+", "galaxy-s24"),
])
def test_run_id_sanitises_target(target, expected):
    run_id = make_run_id(datetime(2026, 12, 1, tzinfo=UTC), "baseline-stock", "universal", target)
    assert run_id == f"20261201T000000Z-baseline-stock-universal-{expected}"


@pytest.mark.parametrize("method,flavor,target", [
    ("../x", "universal", "api36.0"),
    ("m", "uni/versal", "api36.0"),
    ("m", "universal", "///"),
])
def test_run_id_rejects_unusable_parts(method, flavor, target):
    with pytest.raises(ValueError):
        make_run_id(datetime(2026, 12, 1, tzinfo=UTC), method, flavor, target)


def test_write_results_files_and_format(tmp_path):
    out = write_results(tmp_path / "results", "r1", REPORT, SCORE, MANIFEST)
    assert out == tmp_path / "results" / "r1"
    for name, obj in (("report.json", REPORT), ("score.json", SCORE), ("manifest.json", MANIFEST)):
        raw = (out / name).read_bytes()
        expected = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        assert raw == expected.encode("utf-8")
        assert b"\r\n" not in raw
    assert sorted(p.name for p in out.iterdir()) == ["manifest.json", "report.json", "score.json"]


def test_write_results_refuses_overwrite(tmp_path):
    write_results(tmp_path, "r1", REPORT, SCORE, MANIFEST)
    with pytest.raises(FileExistsError):
        write_results(tmp_path, "r1", {"other": 1}, SCORE, MANIFEST)
    assert json.loads((tmp_path / "r1" / "report.json").read_text(encoding="utf-8")) == REPORT


@pytest.mark.parametrize("run_id", ["", "..", "a/b", "a\\b"])
def test_write_results_rejects_path_like_run_id(tmp_path, run_id):
    with pytest.raises(ValueError):
        write_results(tmp_path, run_id, REPORT, SCORE, MANIFEST)


def test_write_results_removes_partial_directory_on_failure(tmp_path):
    with pytest.raises(TypeError):
        write_results(tmp_path, "r2", REPORT, {"bad": object()}, MANIFEST)
    assert not (tmp_path / "r2").exists()
