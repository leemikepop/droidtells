import json
import shutil
from pathlib import Path

import pytest

from droidtells_score.cli import main
from droidtells_score.rescore import rescore_run

RESULTS = Path(__file__).resolve().parents[2] / "results"
RUN = "20261201T120143Z-baseline-stock-universal-api36.0"


def _copy(tmp_path, run=RUN):
    dst = tmp_path / "results" / run
    shutil.copytree(RESULTS / run, dst)
    return dst.parent


def _files(root):
    return {p.name: p.read_bytes() for p in (root / RUN).iterdir()}


def test_rescore_is_idempotent(tmp_path, capsys):
    root = _copy(tmp_path)
    assert main(["rescore", str(root)]) == 0
    first = _files(root)
    assert main(["rescore", str(root)]) == 0
    assert _files(root) == first
    assert main(["rescore", str(root), "--check"]) == 0
    assert (root / RUN / "summary.md").exists()


def test_rescore_keeps_report_and_manifest(tmp_path):
    root = _copy(tmp_path)
    before = _files(root)
    main(["rescore", str(root)])
    after = _files(root)
    for name in ("report.json", "manifest.json"):
        assert after[name] == before[name]


def test_check_names_stale_run_and_writes_nothing(tmp_path, capsys):
    root = _copy(tmp_path)
    main(["rescore", str(root)])
    score = root / RUN / "score.json"
    d = json.loads(score.read_text(encoding="utf-8"))
    d["droidtells"]["policy_version"] = "tampered"
    score.write_text(json.dumps(d), encoding="utf-8")
    before = _files(root)
    assert main(["rescore", str(root), "--check"]) == 1
    assert RUN in capsys.readouterr().err
    assert _files(root) == before


def test_check_flags_missing_summary(tmp_path, capsys):
    root = _copy(tmp_path)
    (root / RUN / "summary.md").unlink(missing_ok=True)
    assert main(["rescore", str(root), "--check"]) == 1
    assert RUN in capsys.readouterr().err
    assert not (root / RUN / "summary.md").exists()


def test_bad_run_exits_2_and_others_still_written(tmp_path, capsys):
    root = _copy(tmp_path)
    bad = root / "20260101T000000Z-bad-run"
    bad.mkdir()
    (bad / "report.json").write_text('{"schema_version": 2}')
    (bad / "manifest.json").write_text('{"run_id": "bad"}')
    assert main(["rescore", str(root)]) == 2
    err = capsys.readouterr().err
    lines = [line for line in err.splitlines() if bad.name in line]
    assert len(lines) == 1 and "Traceback" not in err
    assert (root / RUN / "summary.md").exists()


def test_serialisation_matches_lab_dump(tmp_path):
    root = _copy(tmp_path)
    score, summary = rescore_run(root / RUN)
    main(["rescore", str(root)])
    raw = (root / RUN / "score.json").read_bytes()
    assert raw == (json.dumps(score, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    assert b"\r" not in raw and b"\r" not in (root / RUN / "summary.md").read_bytes()
    assert (root / RUN / "summary.md").read_bytes() == summary.encode("utf-8")
    assert set(score) == {"droidtells", "adt"}


# --- symlink refusal -------------------------------------------------------------------------------

OTHER = "20261201T120147Z-baseline-stock-armOnly-api36.0"


def _symlink(link, target, is_dir=False):
    try:
        link.symlink_to(target, target_is_directory=is_dir)
    except (OSError, NotImplementedError):
        pytest.skip("cannot create symlinks here")


def _two_runs(base):
    root = _copy(base)
    shutil.copytree(RESULTS / OTHER, root / OTHER)
    return root


@pytest.mark.parametrize("check", [False, True])
@pytest.mark.parametrize("name", ["score.json", "summary.md", "report.json"])
def test_symlinked_file_is_refused(tmp_path, capsys, name, check):
    root = _two_runs(tmp_path)
    victim = tmp_path / "victim.txt"
    victim.write_text("keep", encoding="utf-8")
    link = root / RUN / name
    link.unlink(missing_ok=True)
    _symlink(link, victim)
    args = ["rescore", str(root)] + (["--check"] if check else [])
    assert main(args) == 2
    err = capsys.readouterr().err
    assert f"{RUN}: " in err and "symlink" in err and "Traceback" not in err
    assert victim.read_text(encoding="utf-8") == "keep"
    if not check:
        assert (root / OTHER / "summary.md").exists()


def test_symlinked_run_dir_is_refused(tmp_path, capsys):
    root = _two_runs(tmp_path)
    outside = tmp_path / "outside"
    shutil.copytree(RESULTS / RUN, outside)
    shutil.rmtree(root / RUN)
    _symlink(root / RUN, outside, is_dir=True)
    before = {p.name: p.read_bytes() for p in outside.iterdir()}
    assert main(["rescore", str(root)]) == 2
    assert f"{RUN}: " in capsys.readouterr().err
    assert {p.name: p.read_bytes() for p in outside.iterdir()} == before
    assert (root / OTHER / "summary.md").exists()


def _pair(tmp_path):
    other = "20261201T155518Z-real-rooted-universal-pixel-7"
    root = _copy(tmp_path)
    shutil.copytree(RESULTS / other, root / other)
    return root, other


def test_adt_error_is_refused_per_run(tmp_path, capsys, monkeypatch):
    import droidtells_score.rescore as rs

    root, other = _pair(tmp_path)
    real = rs.score_with_adt
    calls = {"n": 0}

    def flaky(report):
        calls["n"] += 1
        return {"error": "boom C:/secret/path"} if calls["n"] == 1 else real(report)

    monkeypatch.setattr(rs, "score_with_adt", flaky)
    before = _files(root)
    assert main(["rescore", str(root)]) == 2
    err = capsys.readouterr().err
    lines = [l for l in err.splitlines() if l]
    assert len(lines) == 1 and "secret" not in err
    first = sorted(p.name for p in root.iterdir())[0]
    assert lines[0].startswith(first + ":")
    assert _files(root) == before or first != RUN
    monkeypatch.setattr(rs, "score_with_adt", lambda r: {"error": "x"})
    assert main(["rescore", str(root), "--check"]) == 2
    assert _files(root) == before or first != RUN


def test_unwritable_summary_is_one_line_and_others_continue(tmp_path, capsys):
    root, other = _pair(tmp_path)
    (root / RUN / "summary.md").unlink(missing_ok=True)
    (root / RUN / "summary.md").mkdir()
    score_before = (root / RUN / "score.json").read_bytes()
    (root / other / "summary.md").unlink(missing_ok=True)
    assert main(["rescore", str(root)]) == 2
    lines = [l for l in capsys.readouterr().err.splitlines() if l]
    assert len(lines) == 1 and lines[0].startswith(RUN + ":")
    assert (root / RUN / "score.json").read_bytes() == score_before
    assert (root / other / "summary.md").is_file()
    assert not [p for p in (root / RUN).iterdir() if p.name.endswith(".tmp")]


def test_missing_results_dir(tmp_path, capsys):
    assert main(["rescore", str(tmp_path / "does-not-exist")]) == 2
    err = capsys.readouterr().err
    assert "not a directory" in err and len(err.strip().splitlines()) == 1


def test_failed_replace_keeps_old_bytes_and_leaves_no_temp(tmp_path, capsys, monkeypatch):
    import droidtells_score.rescore as rs

    root, other = _pair(tmp_path)
    (root / RUN / "score.json").write_bytes(b"old\n")
    (root / other / "score.json").write_bytes(b"old\n")
    real = rs.os.replace

    def failing(src, dst):
        if Path(dst).parent.name == RUN:
            raise PermissionError("denied")
        return real(src, dst)

    monkeypatch.setattr(rs.os, "replace", failing)
    assert main(["rescore", str(root)]) == 2
    lines = [l for l in capsys.readouterr().err.splitlines() if l]
    assert len(lines) == 1 and lines[0].startswith(RUN + ":")
    assert (root / RUN / "score.json").read_bytes() == b"old\n"
    assert not [p for d in root.iterdir() for p in d.iterdir() if p.name.endswith(".tmp")]
    assert (root / other / "score.json").read_bytes() != b"old\n"
    assert (root / other / "summary.md").is_file()
