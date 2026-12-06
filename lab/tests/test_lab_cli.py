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
            "reports": reports, "sdk": sdk}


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


def test_results_content(env, capsys):
    assert env["run"](["--image", "36.0", "--method", "baseline-stock", "--flavor", "armOnly"]) == 0
    (out,) = list(env["results"].iterdir())
    assert out.name.endswith("-baseline-stock-armOnly-api36.0")
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report == env["reports"]["io.leemikepop.droidtells.armonly"]
    score = json.loads((out / "score.json").read_text(encoding="utf-8"))
    assert set(score) == {"droidtells", "adt"}
    assert score["droidtells"]["axes"]["virtual"]["verdict"] == "likely_virtual"
    assert score["droidtells"]["axes"]["identity"]["verdict"] == "consistent"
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
    assert m["weights_version"] == score["droidtells"]["policy_version"] == "v3"
    assert m["emulator_version"] == EMU_VERSION
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith(f"{out.name}: virtual likely_virtual 4.0 | identity consistent 0.0 | ADT offline review ")
               for line in lines)
    summary = (out / "summary.md").read_bytes()
    assert b"\r\n" not in summary
    first = summary.decode("utf-8").splitlines()[0]
    assert first.startswith("# ") and out.name in first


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


@pytest.mark.parametrize("target", [["--image", "36.0", "--method", "baseline-stock"],
                                    ["--device", "R5CT1234ABCD", "--method", "baseline-real"]])
def test_adt_failure_keeps_droidtells_result(env, monkeypatch, capsys, target):
    import droidtells_lab.cli as cli

    monkeypatch.setattr(cli, "score_with_adt", lambda parsed: {"error": "ImportError: no ADT"})
    if "--device" in target:
        _device_env(env)
    assert env["run"](target + ["--flavor", "universal"]) == 0
    (out,) = list(env["results"].iterdir())
    score = json.loads((out / "score.json").read_text(encoding="utf-8"))
    assert score["adt"] == {"error": "ImportError: no ADT"}
    assert score["droidtells"]["axes"]["virtual"]["verdict"] in ("review", "likely_virtual", "likely_real")
    assert score["droidtells"]["axes"]["identity"]["verdict"] in ("likely_spoofed", "review", "consistent")
    line = f"{out.name}: virtual review 4.0 | identity consistent 0.0 | ADT error: ImportError: no ADT"
    assert line in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("target", [["--image", "36.0", "--method", "baseline-stock"],
                                    ["--device", "R5CT1234ABCD", "--method", "baseline-real"]])
@pytest.mark.parametrize("name", ["score_report", "render_markdown"])
def test_policy_or_render_error_is_one_error_line(env, monkeypatch, capsys, target, name):
    import droidtells_lab.cli as cli

    def boom(*a, **k):
        raise ValueError("policy mismatch")

    monkeypatch.setattr(cli, name, boom)
    if "--device" in target:
        _device_env(env)
    assert env["run"](target + ["--flavor", "universal"]) == 1
    assert capsys.readouterr().err.strip() == "error: policy mismatch"
    assert not env["results"].exists() or not any(env["results"].iterdir())


# --- real-device path (--device) -------------------------------------------------------------

SERIAL = "R5CT1234ABCD"


def _device_env(env):
    """Reports as a real phone would send them, with the serial leaking into two signals."""
    for report in env["reports"].values():
        sig = report["signals"]
        sig["build.model"] = {"source": "java", "status": "present", "value": "Pixel 9"}
        sig["build.manufacturer"] = {"source": "java", "status": "present", "value": "Google"}
        sig["prop.ro.serialno"] = {"source": "raw", "status": "present", "value": SERIAL}
        sig["native.uname.version"] = {"source": "native", "status": "present",
                                       "value": "#1 SMP 356938035643809"}
    return env


def _all_written_text(results):
    return "\n".join(p.read_text(encoding="utf-8") for p in results.rglob("*") if p.is_file())


def test_device_rejects_image_and_device_together(env, capsys):
    assert env["run"](["--device", SERIAL, "--image", "36.0", "--method", "baseline-real"]) == 2
    assert "mutually exclusive" in capsys.readouterr().err
    assert env["rec"].events == []


def test_device_requires_device_or_image(env):
    assert env["run"](["--method", "baseline-real"]) == 2


def test_baseline_real_requires_device(env, capsys):
    assert env["run"](["--image", "36.0", "--method", "baseline-real"]) == 2
    assert "requires --device" in capsys.readouterr().err


def test_baseline_stock_requires_image(env, capsys):
    assert env["run"](["--device", SERIAL, "--method", "baseline-stock"]) == 2
    assert "requires --image" in capsys.readouterr().err
    assert env["rec"].events == []


def test_real_rooted_requires_device(env, capsys):
    assert env["run"](["--image", "36.0", "--method", "real-rooted"]) == 2
    assert "requires --device" in capsys.readouterr().err
    assert env["rec"].events == []


def test_real_rooted_runs_on_device_with_its_own_label(env):
    _device_env(env)
    assert env["run"](["--device", SERIAL, "--method", "real-rooted", "--flavor", "universal"]) == 0
    (out,) = list(env["results"].iterdir())
    assert out.name.endswith("-real-rooted-universal-pixel-9")
    m = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert m["method"]["id"] == "real-rooted" and m["method"]["category"] == "observed"
    assert m["emulator_version"] is None


def test_device_path_runs_without_avd(env):
    _device_env(env)
    runner = fake_runner()
    assert env["run"](["--device", SERIAL, "--method", "baseline-real", "--flavor", "both"],
                      runner=runner) == 0
    assert [e[0] for e in env["rec"].events] == ["install", "install", "run", "run"]  # no boot/teardown
    assert not any("-version" in " ".join(map(str, c)) or "emulator" in " ".join(map(str, c))
                   for c in runner.calls)
    dirs = sorted(p.name for p in env["results"].iterdir())
    assert len(dirs) == 2
    assert any(d.endswith("-baseline-real-universal-pixel-9") for d in dirs)
    assert any(d.endswith("-baseline-real-armOnly-pixel-9") for d in dirs)


def test_device_manifest_target_and_redacted_report(env):
    _device_env(env)
    assert env["run"](["--device", SERIAL, "--method", "baseline-real", "--flavor", "universal"]) == 0
    (out,) = list(env["results"].iterdir())
    m = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert m["target"] == {"kind": "device", "model": "Pixel 9", "manufacturer": "Google",
                           "build_id": "BP22.250325.012",
                           "kernel_release": "6.12.23-android16-5-g0000000-ab13000000"}
    assert m["method"]["id"] == "baseline-real" and m["emulator_version"] is None
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["signals"]["prop.ro.serialno"]["value"] == "<redacted>"
    assert "356938035643809" not in json.dumps(report)
    assert report["redactions"] == ["native.uname.version", "prop.ro.serialno"]


def test_device_serial_not_in_any_written_file_or_run_id(env, capsys):
    _device_env(env)
    assert env["run"](["--device", SERIAL, "--method", "baseline-real", "--flavor", "both"]) == 0
    assert SERIAL not in _all_written_text(env["results"])
    assert not any(SERIAL.lower() in p.name.lower() for p in env["results"].rglob("*"))
    out = capsys.readouterr()
    assert SERIAL not in out.out + out.err


def test_device_redaction_happens_before_write(env, monkeypatch):
    _device_env(env)
    seen = []
    import droidtells_lab.cli as cli
    real = cli.write_results

    def spy(root, run_id, report, score, manifest, summary):
        seen.append(json.dumps([report, score, manifest, summary]))
        return real(root, run_id, report, score, manifest, summary)

    monkeypatch.setattr(cli, "write_results", spy)
    assert env["run"](["--device", SERIAL, "--method", "baseline-real", "--flavor", "both"]) == 0
    assert len(seen) == 2
    assert all(SERIAL not in s and "356938035643809" not in s for s in seen)


def test_device_missing_model_writes_nothing(env, capsys):
    _device_env(env)
    for report in env["reports"].values():
        del report["signals"]["build.model"]
    assert env["run"](["--device", SERIAL, "--method", "baseline-real", "--flavor", "universal"]) == 1
    assert not env["results"].exists() or not any(env["results"].iterdir())
    assert "build.model" in capsys.readouterr().err


# --- I3: the manifest identifies the APK that ran ----------------------------------------------------

@pytest.mark.parametrize("target", [["--image", "36.0", "--method", "baseline-stock"],
                                    ["--device", SERIAL, "--method", "baseline-real"]])
def test_manifest_records_apk_of_each_flavor(env, target):
    import hashlib

    if "--device" in target:
        _device_env(env)
    blobs = {"universal": b"PK universal build", "armOnly": b"PK armOnly build"}
    for flavor, blob in blobs.items():
        (env["apk_dir"] / flavor / "debug" / f"app-{flavor}-debug.apk").write_bytes(blob)
    assert env["run"](target + ["--flavor", "both"]) == 0
    seen = {}
    for out in env["results"].iterdir():
        m = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        seen[m["flavor"]] = m["apk"]
    assert seen == {f: {"file": f"app-{f}-debug.apk", "sha256": hashlib.sha256(b).hexdigest()}
                    for f, b in blobs.items()}


# --- M2: API 33 has no arm64 support ----------------------------------------------------------------

def _install_image_33(env):
    root = env["sdk"].root
    img = root.joinpath(*IMAGES["33"].split(";"))
    img.mkdir(parents=True)
    (img / "source.properties").write_text("Pkg.Revision=17\n", encoding="utf-8")


@pytest.mark.parametrize("flavor", ["armOnly", "both"])
def test_image_33_rejects_armonly(env, capsys, flavor):
    _install_image_33(env)
    assert env["run"](["--image", "33", "--method", "baseline-stock", "--flavor", flavor]) == 2
    err = capsys.readouterr().err
    assert "armOnly" in err and "33" in err
    assert env["rec"].events == []


def test_image_33_defaults_to_universal(env):
    _install_image_33(env)
    assert env["run"](["--image", "33", "--method", "baseline-stock"]) == 0
    assert [e[1] for e in env["rec"].events if e[0] == "run"] == ["io.leemikepop.droidtells"]


def test_image_36_still_defaults_to_both(env):
    assert env["run"](["--image", "36.0", "--method", "baseline-stock"]) == 0
    assert len([e for e in env["rec"].events if e[0] == "run"]) == 2


# --- M5: baseline-real refuses emulator serials -------------------------------------------------------

def test_device_refuses_emulator_serial(env, capsys):
    assert env["run"](["--device", "emulator-5554", "--method", "baseline-real"]) == 2
    err = capsys.readouterr().err
    assert "emulator" in err and "--image" in err
    assert env["rec"].events == []


# --- M6: a model string that cannot form a run id is a clean error -----------------------------------

@pytest.mark.parametrize("model", ["///", "...", "_ _"])
def test_device_degenerate_model_exit_1(env, capsys, model):
    _device_env(env)
    for report in env["reports"].values():
        report["signals"]["build.model"]["value"] = model
    assert env["run"](["--device", SERIAL, "--method", "baseline-real", "--flavor", "universal"]) == 1
    assert not env["results"].exists() or not any(env["results"].iterdir())
    err = capsys.readouterr().err
    assert "build.model" in err and "Traceback" not in err
