from __future__ import annotations

import re

_SHA256 = re.compile(r"[0-9a-f]{64}")
_KINDS = {
    "avd": {"image_package", "image_revision", "build_id", "kernel_release"},
    "device": {"model", "manufacturer", "build_id", "kernel_release"},
}


def build_manifest(*, run_id: str, method: dict, flavor: str, target: dict, app_commit: str,
                   app_dirty: bool, weights_version: str, emulator_version: str | None,
                   apk: dict) -> dict:
    """`apk` is {"file": <APK file name>, "sha256": <hex digest>} of the APK this run installed."""
    kind = target.get("kind")
    if kind not in _KINDS:
        raise ValueError(f"unknown target kind {kind!r}")
    extra = set(target) - _KINDS[kind] - {"kind"}
    if extra:  # also keeps device serials out of the manifest
        raise ValueError(f"unexpected target fields: {sorted(extra)}")
    if set(apk) != {"file", "sha256"} or not _SHA256.fullmatch(str(apk.get("sha256"))):
        raise ValueError(f"apk must be {{file, sha256}} with a hex SHA-256, got {sorted(apk)}")
    return {
        "run_id": run_id,
        "method": method,
        "flavor": flavor,
        "target": dict(target),
        "app": {"commit": app_commit, "dirty": app_dirty},
        "apk": dict(apk),
        "weights_version": weights_version,
        "emulator_version": emulator_version,
    }
