import json
from pathlib import Path

import pytest
import yaml

from droidtells_lab.manifest import build_manifest

DEVICE = {"kind": "device", "model": "Pixel 9", "manufacturer": "Google",
          "build_id": "X", "kernel_release": "6.1"}


APK = {"file": "app-universal-debug.apk", "sha256": "ab" * 32}


def make(target, apk=APK):
    return build_manifest(run_id="r", method={"id": "baseline-real"}, flavor="universal",
                          target=target, app_commit="abc", app_dirty=False,
                          weights_version="v1", emulator_version=None, apk=apk)


def test_manifest_records_the_apk():
    assert make(DEVICE)["apk"] == APK


@pytest.mark.parametrize("apk", [{"file": "a.apk"}, {"file": "a.apk", "sha256": "xyz"},
                                 {**APK, "serial": "R5CT"}])
def test_rejects_incomplete_or_extra_apk_fields(apk):
    with pytest.raises(ValueError):
        make(DEVICE, apk)


def test_device_manifest_has_no_serial():
    assert "serial" not in json.dumps(make(DEVICE))


def test_rejects_serial_in_target():
    with pytest.raises(ValueError):
        make({**DEVICE, "serial": "R5CT"})


def test_avd_manifest_fields():
    m = make({"kind": "avd", "image_package": "p", "image_revision": "7",
              "build_id": "B", "kernel_release": "6.6"})
    assert m["target"]["image_revision"] == "7"
    assert m["app"] == {"commit": "abc", "dirty": False}


def test_baseline_stock_method_file():
    path = Path(__file__).parents[1] / "methods" / "baseline-stock" / "method.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["id"] == "baseline-stock" and data["category"] == "control"
    assert data["upstream"] is None and data["apply"] == []
