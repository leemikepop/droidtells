"""`lab/run.py`: one lab run on a throwaway AVD, written to `results/<run-id>/`."""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import yaml

from droidtells_score.adt_adapter import score_with_adt
from droidtells_score.engine import score_report
from droidtells_score.render import render_markdown
from droidtells_score.report import ReportError, parse_report

from .avd import BootTimeoutError, PortBusyError, ThrowawayAvd
from .device import Device
from .manifest import build_manifest
from .proc import real_runner
from .redact import redact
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
# milestone 1; root methods arrive in milestone 3. `real-rooted` only labels a real device its owner rooted.
SUPPORTED_METHODS = {"baseline-stock", "baseline-real", "real-rooted"}
METHOD_TARGET = {"baseline-stock": "image", "baseline-real": "device", "real-rooted": "device"}
NO_ARM64_IMAGES = {"33"}  # no native bridge: arm64-only code (the armOnly flavor) cannot run

REPO_ROOT = Path(__file__).resolve().parents[3]
METHODS_DIR = REPO_ROOT / "lab" / "methods"


class UsageError(Exception):
    """Bad input caught before anything is booted (exit 2)."""


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lab/run.py", description=__doc__)
    p.add_argument("--image", choices=sorted(IMAGES), help="throwaway AVD image (baseline-stock)")
    p.add_argument("--device", metavar="SERIAL",
                   help="adb serial of a real device (baseline-real); never written to results")
    p.add_argument("--method", required=True)
    p.add_argument("--flavor", choices=["universal", "armOnly", "both"],
                   help="default: both (universal only on --image 33, which has no arm64 support)")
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


def _apk_info(apk: Path) -> dict:
    """File name and SHA-256 of an APK, recorded in the manifest of every run that installed it."""
    digest = hashlib.sha256()
    with open(apk, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return {"file": Path(apk).name, "sha256": digest.hexdigest()}


def _flavors(args) -> list[str]:
    if args.image in NO_ARM64_IMAGES:
        flavor = args.flavor or "universal"
        if flavor != "universal":
            raise UsageError(
                f"the API {args.image} image has no arm64 support, so the armOnly flavor cannot run "
                f"there; use --flavor universal (the default for --image {args.image})")
        return ["universal"]
    flavor = args.flavor or "both"
    return ["universal", "armOnly"] if flavor == "both" else [flavor]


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


def _signal_value(report: dict, key: str) -> str:
    sig = report["signals"].get(key)
    value = sig.get("value") if isinstance(sig, dict) else None
    if sig is None or sig.get("status") != "present" or not isinstance(value, str) or not value.strip():
        raise ReportError(f"report has no usable {key}")
    return value


def _run_line(run_id: str, result, adt: dict) -> str:
    """One summary line per run, one part per axis; an ADT failure is shown, the droidtells result is kept."""
    axes = " | ".join(f"{name} {a.verdict} {a.score}" for name, a in result.axes.items())
    if "error" in adt:
        return f"{run_id}: {axes} | ADT error: {adt['error']}"
    off = adt["offline"]
    return f"{run_id}: {axes} | ADT offline {off['decision']} {off['score']}"


def _run_device(args, method, flavors, apks, sdk, runner, device_factory, clock) -> int:
    """Real device: no AVD and no emulator. The serial is used only for adb, never recorded."""
    app_commit = runner(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"]).stdout.strip()
    app_dirty = bool(runner(["git", "-C", str(REPO_ROOT), "status", "--porcelain"]).stdout.strip())
    started = time.monotonic()
    written: list[Path] = []
    try:
        device = device_factory(sdk, runner, args.device)
        build_id = device.getprop("ro.build.id")
        kernel_release = device.shell("uname", "-r")
        apk_info = {}
        for flavor in flavors:
            apk_info[flavor] = _apk_info(apks[flavor])
            device.install(apks[flavor])
        for flavor in flavors:
            # Redact before the report is parsed, scored or written: nothing downstream sees identifiers.
            report, _ = redact(device.run_headless(APP_IDS[flavor]))
            parsed = parse_report(report)
            if parsed.flavor != flavor:
                raise ReportError(f"report says flavor {parsed.flavor!r}, expected {flavor!r}")
            model = _signal_value(report, "build.model")
            target = {
                "kind": "device",
                "model": model,
                "manufacturer": _signal_value(report, "build.manufacturer"),
                "build_id": build_id,
                "kernel_release": kernel_release,
            }
            result = score_report(parsed)
            adt = score_with_adt(parsed)
            try:
                run_id = make_run_id(clock(), args.method, flavor, "-".join(model.split()))  # "Pixel 9" -> pixel-9
            except ValueError:
                raise ReportError(f"build.model {model!r} cannot be used in a run id") from None
            manifest = build_manifest(
                run_id=run_id, method=method, flavor=flavor, target=target,
                app_commit=app_commit, app_dirty=app_dirty,
                weights_version=result.policy_version, emulator_version=None,
                apk=apk_info[flavor])
            score = {"droidtells": result.to_dict(), "adt": adt}
            out = write_results(args.results_dir, run_id, report, score, manifest,
                                render_markdown(score["droidtells"], run_id=run_id, adt=adt))
            written.append(out)
            print(_run_line(run_id, result, adt))
    except (TimeoutError, ReportError, RuntimeError, FileExistsError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"done in {time.monotonic() - started:.0f}s: {', '.join(str(p) for p in written)}")
    return 0


def main(argv: list[str] | None = None, *, runner=real_runner, sdk: Sdk | None = None,
         avd_factory=ThrowawayAvd, device_factory=Device,
         clock=lambda: datetime.now(UTC), methods_dir: Path = METHODS_DIR) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as e:  # argparse already printed the message
        return int(e.code or 0)

    try:
        if args.image and args.device:
            raise UsageError("--image and --device are mutually exclusive")
        if not args.image and not args.device:
            raise UsageError("give --image (AVD) or --device (real device)")
        method = _load_method(methods_dir, args.method)
        if METHOD_TARGET[args.method] == "device" and not args.device:
            raise UsageError(f"method {args.method!r} requires --device")
        if METHOD_TARGET[args.method] == "image" and not args.image:
            raise UsageError(f"method {args.method!r} requires --image")
        if args.device and args.device.startswith("emulator-"):
            raise UsageError(f"method {args.method!r} is for real devices and refuses emulator serials; "
                             "run emulators with --image")
        flavors = _flavors(args)
        apks = {f: _find_apk(args.apk_dir, f) for f in flavors}
        sdk = sdk or Sdk.locate()
        if args.image:
            image_package = IMAGES[args.image]
            image_revision = _image_revision(sdk, image_package)
    except UsageError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if args.device:
        return _run_device(args, method, flavors, apks, sdk, runner, device_factory, clock)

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
            apk_info = {}
            for flavor in flavors:
                apk_info[flavor] = _apk_info(apks[flavor])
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
                    weights_version=result.policy_version, emulator_version=emulator_version,
                    apk=apk_info[flavor])
                score = {"droidtells": result.to_dict(), "adt": adt}
                out = write_results(args.results_dir, run_id, report, score, manifest,
                                    render_markdown(score["droidtells"], run_id=run_id, adt=adt))
                written.append(out)
                print(_run_line(run_id, result, adt))
    except (PortBusyError, BootTimeoutError, TimeoutError, ReportError, RuntimeError,
            FileExistsError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"done in {time.monotonic() - started:.0f}s: {', '.join(str(p) for p in written)}")
    return 0
