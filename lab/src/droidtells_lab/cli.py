"""`lab/run.py`: one lab run on a throwaway AVD, written to `results/<run-id>/`."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import yaml

from droidtells_score.adt_adapter import score_with_adt
from droidtells_score.engine import score_report
from droidtells_score.report import ReportError, parse_report

from .avd import BootTimeoutError, PortBusyError, ThrowawayAvd
from .device import Device
from .manifest import build_manifest
from .proc import real_runner
from .results import make_run_id, write_results
from .sdk import Sdk

IMAGES = {
    "36.0": "system-images;android-36;google_apis_playstore;x86_64",
    "33": "system-images;android-33;google_apis_playstore;x86_64",
}
APP_IDS = {
    "universal": "io.leemikepop.droidtells",
    "armOnly": "io.leemikepop.droidtells.armonly",
}
SUPPORTED_METHODS = {"baseline-stock"}  # milestone 1; root methods arrive in milestone 3

REPO_ROOT = Path(__file__).resolve().parents[3]
METHODS_DIR = REPO_ROOT / "lab" / "methods"


class UsageError(Exception):
    """Bad input caught before anything is booted (exit 2)."""


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lab/run.py", description=__doc__)
    p.add_argument("--image", required=True, choices=sorted(IMAGES))
    p.add_argument("--method", required=True)
    p.add_argument("--flavor", default="both", choices=["universal", "armOnly", "both"])
    p.add_argument("--apk-dir", type=Path, default=REPO_ROOT / "app" / "build" / "outputs" / "apk")
    p.add_argument("--results-dir", type=Path, default=REPO_ROOT / "results")
    p.add_argument("--port", type=int, default=5600)
    return p


def _load_method(methods_dir: Path, method_id: str) -> dict:
    known = sorted(d.name for d in Path(methods_dir).iterdir() if (d / "method.yaml").is_file())
    if method_id not in known:
        raise UsageError(f"unknown method {method_id!r} (known: {', '.join(known) or 'none'})")
    if method_id not in SUPPORTED_METHODS:
        raise UsageError(
            f"method {method_id!r} is not supported by lab/run.py yet: milestone 1 runs only "
            f"{', '.join(sorted(SUPPORTED_METHODS))} (root methods arrive in milestone 3)")
    method = yaml.safe_load((Path(methods_dir) / method_id / "method.yaml").read_text(encoding="utf-8"))
    if not isinstance(method, dict) or method.get("id") != method_id:
        raise UsageError(f"{method_id}/method.yaml does not declare id {method_id!r}")
    return method


def _find_apk(apk_dir: Path, flavor: str) -> Path:
    apks = sorted((Path(apk_dir) / flavor / "debug").glob("*.apk"))
    if len(apks) != 1:
        raise UsageError(
            f"expected one {flavor} debug APK under {Path(apk_dir) / flavor / 'debug'}, found "
            f"{len(apks)}; build with ./gradlew :app:assembleUniversalDebug :app:assembleArmOnlyDebug")
    return apks[0]


def _image_revision(sdk: Sdk, image_package: str) -> str:
    props = sdk.root.joinpath(*image_package.split(";")) / "source.properties"
    if not props.is_file():
        raise UsageError(f"system image {image_package!r} is not installed ({props} missing)")
    for line in props.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() == "Pkg.Revision":
            return value.strip()
    raise UsageError(f"no Pkg.Revision in {props}")


def _first_line(text: str | None) -> str | None:
    for line in (text or "").splitlines():
        if line.strip():
            return line.strip()
    return None


def main(argv: list[str] | None = None, *, runner=real_runner, sdk: Sdk | None = None,
         avd_factory=ThrowawayAvd, device_factory=Device,
         clock=lambda: datetime.now(UTC), methods_dir: Path = METHODS_DIR) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as e:  # argparse already printed the message
        return int(e.code or 0)

    try:
        method = _load_method(methods_dir, args.method)
        flavors = ["universal", "armOnly"] if args.flavor == "both" else [args.flavor]
        apks = {f: _find_apk(args.apk_dir, f) for f in flavors}
        sdk = sdk or Sdk.locate()
        image_package = IMAGES[args.image]
        image_revision = _image_revision(sdk, image_package)
    except UsageError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    # Provenance is taken once, before anything is written to results/.
    app_commit = runner(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"]).stdout.strip()
    app_dirty = bool(runner(["git", "-C", str(REPO_ROOT), "status", "--porcelain"]).stdout.strip())
    emulator_version = _first_line(runner([str(sdk.emulator), "-version"], timeout=60, check=False).stdout)

    target_label = f"API {args.image}"
    avd_name = f"droidtells-{clock().astimezone(UTC):%Y%m%dt%H%M%Sz}"
    started = time.monotonic()
    written: list[Path] = []
    try:
        with avd_factory(sdk, runner, image_package, avd_name, port=args.port) as avd:
            device = device_factory(sdk, runner, avd.serial)
            target = {
                "kind": "avd",
                "image_package": image_package,
                "image_revision": image_revision,
                "build_id": device.getprop("ro.build.id"),
                "kernel_release": device.shell("uname", "-r"),
            }
            for flavor in flavors:
                device.install(apks[flavor])
            for flavor in flavors:
                report = device.run_headless(APP_IDS[flavor])
                parsed = parse_report(report)
                if parsed.flavor != flavor:
                    raise ReportError(f"report says flavor {parsed.flavor!r}, expected {flavor!r}")
                result = score_report(parsed)
                adt = score_with_adt(parsed)
                run_id = make_run_id(clock(), args.method, flavor, target_label)
                manifest = build_manifest(
                    run_id=run_id, method=method, flavor=flavor, target=target,
                    app_commit=app_commit, app_dirty=app_dirty,
                    weights_version=result.weights_version, emulator_version=emulator_version)
                out = write_results(args.results_dir, run_id,
                                    report, {"droidtells": result.to_dict(), "adt": adt}, manifest)
                written.append(out)
                off = adt["offline"]
                print(f"{run_id}: droidtells {result.verdict} {result.score} | "
                      f"ADT offline {off['decision']} {off['score']}")
    except (PortBusyError, BootTimeoutError, TimeoutError, ReportError, RuntimeError,
            FileExistsError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"done in {time.monotonic() - started:.0f}s: {', '.join(str(p) for p in written)}")
    return 0
