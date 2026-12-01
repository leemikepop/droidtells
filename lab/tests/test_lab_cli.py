"""Tests for lab/run.py (droidtells_lab.cli). Named test_lab_cli.py: scorer/tests has a test_cli.py."""

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml

from droidtells_lab.cli import IMAGES, main
from droidtells_lab.sdk import Sdk

FIX = Path(__file__).parents[2] / "scorer" / "tests" / "fixtures"
REPORTS = {
    "io.leemikepop.droidtells": "stock-avd36-universal.json",
    "io.leemikepop.droidtells.armonly": "stock-avd36-armonly.json",
}
EMU_VERSION = "Android emulator version 37.2.13.0 (build_id 16740729) (CL:N/A)"


def test_images():
    assert IMAGES == {"36.0": "system-images;android-36;google_apis_playstore;x86_64",
                      "33": "system-images;android-33;google_apis_playstore;x86_64"}


def test_cli_rejects_unknown_method(capsys):
    assert main(["--image", "36.0", "--method", "nope"]) == 2
    assert "unknown method 'nope'" in capsys.readouterr().err


def test_cli_rejects_methods_other_than_baseline_stock(tmp_path, capsys):
    (tmp_path / "baseline-ksu").mkdir()
    (tmp_path / "baseline-ksu" / "method.yaml").write_text(
        "id: baseline-ksu\nprerequisites: [root]\n", encoding="utf-8")
    assert main(["--image", "36.0", "--method", "baseline-ksu"], methods_dir=tmp_path) == 2
    assert "not supported" in capsys.readouterr().err


def test_cli_rejects_unknown_image():
    assert main(["--image", "99", "--method", "baseline-stock"]) == 2


class Recorder:
    def __init__(self):
        self.events = []


class FakeAvd:
    def __init__(self, rec, sdk, runner, image_package, name, port=5600, **kw):
        self.rec, self.image_package, self.name, self.port = rec, image_package, name, port
        self.serial = f"emulator-{port}"

    def __enter__(self):
        self.rec.events.append(("boot", self.name, self.image_package))
        return self

    def __exit__(self, *exc):
        self.rec.events.append(("teardown", self.name))


class FakeDevice:
    def __init__(self, rec, reports, sdk, runner, serial):
        self.rec, self.reports, self.serial = rec, reports, serial

    def install(self, apk):
        self.rec.events.append(("install", Path(apk).name))

    def run_headless(self, app_id, timeout=120):
        self.rec.events.append(("run", app_id))
        return self.reports[app_id]

    def getprop(self, name):
        return {"ro.build.id": "BP22.250325.012"}[name]

    def shell(self, *args):
        assert args == ("uname", "-r")
        return "6.12.23-android16-5-g0000000-ab13000000"


def fake_runner(dirty=""):
    calls = []

    def run(args, *, timeout=None, check=True, input=None):
        calls.append(list(args))
        joined = " ".join(map(str, args))
        out = ""
        if "rev-parse HEAD" in joined:
            out = "0123456789abcdef0123456789abcdef01234567\n"
        elif "status --porcelain" in joined:
            out = dirty
        elif "-version" in joined:
            out = EMU_VERSION + "\nCopyright (C) 2006-2024 The Android Open Source Project\n"
        return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")

    run.calls = calls
    return run


@pytest.fixture
def env(tmp_path):
    root = tmp_path / "sdk"
    img = root.joinpath(*IMAGES["36.0"].split(";"))
    img.mkdir(parents=True)
    (img / "source.properties").write_text("Pkg.Desc=System Image\nPkg.Revision=7\n", encoding="utf-8")
    sdk = Sdk(root=root, adb=root / "adb", emulator=root / "emulator", avdmanager=root / "avdmanager")
    apk_dir = tmp_path / "apk"
    for flavor in ("universal", "armOnly"):
        (apk_dir / flavor / "debug").mkdir(parents=True)
        (apk_dir / flavor / "debug" / f"app-{flavor}-debug.apk").write_bytes(b"PK")
    reports = {app: json.loads((FIX / name).read_text(encoding="utf-8")) for app, name in REPORTS.items()}
    ticks = iter(datetime(2026, 12, 1, 8, 0, 0, tzinfo=UTC) + timedelta(seconds=i) for i in range(100))
    rec = Recorder()

    def run(argv, runner=None, **kw):
        return main(
            argv + ["--apk-dir", str(apk_dir), "--results-dir", str(tmp_path / "results")],
            runner=runner or fake_runner(), sdk=sdk,
            avd_factory=lambda *a, **k: FakeAvd(rec, *a, **k),
            device_factory=lambda *a, **k: FakeDevice(rec, reports, *a, **k),
            clock=lambda: next(ticks), **kw)

    return {"run": run, "rec": rec, "results": tmp_path / "results", "apk_dir": apk_dir,
            "reports": reports}


def test_both_flavors_in_one_boot(env):
    assert env["run"](["--image", "36.0", "--method", "baseline-stock", "--flavor", "both"]) == 0
    events = env["rec"].events
    assert [e[0] for e in events] == ["boot", "install", "install", "run", "run", "teardown"]
    assert events[0][1].startswith("droidtells-")
    assert events[0][2] == IMAGES["36.0"]
    assert [e[1] for e in events if e[0] == "run"] == list(REPORTS)
    dirs = sorted(p.name for p in env["results"].iterdir())
    assert len(dirs) == 2
    assert any(d.endswith("-baseline-stock-universal-api36.0") for d in dirs)
    assert any(d.endswith("-baseline-stock-armOnly-api36.0") for d in dirs)


def test_results_content(env):
    assert env["run"](["--image", "36.0", "--method", "baseline-stock", "--flavor", "armOnly"]) == 0
    (out,) = list(env["results"].iterdir())
    assert out.name.endswith("-baseline-stock-armOnly-api36.0")
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report == env["reports"]["io.leemikepop.droidtells.armonly"]
    score = json.loads((out / "score.json").read_text(encoding="utf-8"))
    assert set(score) == {"droidtells", "adt"}
    assert score["droidtells"]["verdict"] == "likely_virtual"
    assert score["adt"]["offline"]["decision"] == "review"
    m = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    method = yaml.safe_load((Path(__file__).parents[1] / "methods" / "baseline-stock" / "method.yaml")
                            .read_text(encoding="utf-8"))
    assert m["run_id"] == out.name
    assert m["method"] == method
    assert m["flavor"] == "armOnly"
    assert m["target"] == {"kind": "avd", "image_package": IMAGES["36.0"], "image_revision": "7",
                           "build_id": "BP22.250325.012",
                           "kernel_release": "6.12.23-android16-5-g0000000-ab13000000"}
    assert m["app"] == {"commit": "0123456789abcdef0123456789abcdef01234567", "dirty": False}
    assert m["weights_version"] == score["droidtells"]["weights_version"]
    assert m["emulator_version"] == EMU_VERSION


def test_dirty_tree_is_recorded(env):
    runner = fake_runner(dirty=" M lab/run.py\n")
    assert env["run"](["--image", "36.0", "--method", "baseline-stock", "--flavor", "universal"],
                      runner=runner) == 0
    (out,) = list(env["results"].iterdir())
    assert json.loads((out / "manifest.json").read_text(encoding="utf-8"))["app"]["dirty"] is True


def test_missing_apk_fails_before_boot(env, capsys):
    for apk in (env["apk_dir"] / "armOnly" / "debug").glob("*.apk"):
        apk.unlink()
    assert env["run"](["--image", "36.0", "--method", "baseline-stock", "--flavor", "both"]) == 2
    assert env["rec"].events == []
    assert "armOnly" in capsys.readouterr().err


def test_flavor_mismatch_writes_nothing(env, capsys):
    env["reports"]["io.leemikepop.droidtells"]["app"]["flavor"] = "armOnly"
    assert env["run"](["--image", "36.0", "--method", "baseline-stock", "--flavor", "universal"]) == 1
    assert not env["results"].exists() or not any(env["results"].iterdir())
    assert env["rec"].events[-1][0] == "teardown"
    assert "flavor" in capsys.readouterr().err


def test_invalid_report_writes_nothing(env):
    del env["reports"]["io.leemikepop.droidtells"]["signals"]
    assert env["run"](["--image", "36.0", "--method", "baseline-stock", "--flavor", "universal"]) == 1
    assert not env["results"].exists() or not any(env["results"].iterdir())
    assert env["rec"].events[-1][0] == "teardown"
