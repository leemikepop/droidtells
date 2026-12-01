from __future__ import annotations

_KINDS = {
    "avd": {"image_package", "image_revision", "build_id", "kernel_release"},
    "device": {"model", "manufacturer", "build_id", "kernel_release"},
}


def build_manifest(*, run_id: str, method: dict, flavor: str, target: dict, app_commit: str,
                   app_dirty: bool, weights_version: str, emulator_version: str | None) -> dict:
    kind = target.get("kind")
    if kind not in _KINDS:
        raise ValueError(f"unknown target kind {kind!r}")
    extra = set(target) - _KINDS[kind] - {"kind"}
    if extra:  # also keeps device serials out of the manifest
        raise ValueError(f"unexpected target fields: {sorted(extra)}")
    return {
        "run_id": run_id,
        "method": method,
        "flavor": flavor,
        "target": dict(target),
        "app": {"commit": app_commit, "dirty": app_dirty},
        "weights_version": weights_version,
        "emulator_version": emulator_version,
    }
