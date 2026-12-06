"""Device spec database (devices/*.json, package data): what a model code is expected to report."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
import json


@dataclass(frozen=True)
class DeviceSpec:
    models: tuple[str, ...]
    sources: tuple[str, ...]
    soc_manufacturer: str | None = None
    soc_model: str | None = None
    mem_total_kb_min: int | None = None
    mem_total_kb_max: int | None = None
    displays: tuple[tuple[int, int], ...] | None = None
    density_dpi: tuple[int, ...] | None = None
    cpu_count: int | None = None
    cpu_max_freq_khz: tuple[int, ...] | None = None
    min_back_cameras: int | None = None
    min_front_cameras: int | None = None


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _ints(v) -> bool:
    return isinstance(v, list) and bool(v) and all(_int(x) for x in v)


def _strs(v) -> bool:
    return isinstance(v, list) and bool(v) and all(isinstance(x, str) and x for x in v)


def _pairs(v) -> bool:
    return isinstance(v, list) and bool(v) and all(_ints(p) and len(p) == 2 for p in v)


def _str(v) -> bool:
    return isinstance(v, str) and bool(v)


_CHECKS = {
    "models": _strs, "sources": _strs, "soc_manufacturer": _str, "soc_model": _str,
    "mem_total_kb_min": _int, "mem_total_kb_max": _int, "displays": _pairs, "density_dpi": _ints,
    "cpu_count": _int, "cpu_max_freq_khz": _ints, "min_back_cameras": _int, "min_front_cameras": _int,
}


def parse_spec(data, name: str) -> DeviceSpec:
    """Validate one entry; `name` is the file name, used in the ValueError message."""
    if not isinstance(data, dict):
        raise ValueError(f"{name}: an entry must be an object")
    for k, v in data.items():
        if k not in _CHECKS:
            raise ValueError(f"{name}: unknown field {k!r}")
        if not _CHECKS[k](v):
            raise ValueError(f"{name}: field {k!r} has the wrong type or is empty")
    for k in ("models", "sources"):
        if k not in data:
            raise ValueError(f"{name}: missing field {k!r}")
    lo, hi = data.get("mem_total_kb_min"), data.get("mem_total_kb_max")
    if lo is not None and hi is not None and lo > hi:
        raise ValueError(f"{name}: mem_total_kb_min is above mem_total_kb_max")
    for w, h in data.get("displays", []):
        if w > h:
            raise ValueError(f"{name}: displays must be [width, height] with width <= height")
    kw = {k: (tuple(tuple(p) for p in v) if k == "displays" else tuple(v) if isinstance(v, list) else v)
          for k, v in data.items()}
    if "cpu_max_freq_khz" in kw:
        kw["cpu_max_freq_khz"] = tuple(sorted(set(kw["cpu_max_freq_khz"])))
    return DeviceSpec(**kw)


@lru_cache(maxsize=1)
def load_all() -> tuple[DeviceSpec, ...]:
    out: list[DeviceSpec] = []
    seen: dict[str, str] = {}
    root = resources.files("droidtells_score") / "devices"
    for entry in sorted(root.iterdir(), key=lambda p: p.name):
        if not entry.name.endswith(".json"):
            continue
        try:
            data = json.loads(entry.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ValueError(f"{entry.name}: not valid JSON ({e})") from None
        spec = parse_spec(data, entry.name)
        for m in spec.models:
            if m in seen:
                raise ValueError(f"{entry.name}: model {m!r} is also in {seen[m]}")
            seen[m] = entry.name
        out.append(spec)
    return tuple(out)


def lookup(model: str) -> DeviceSpec | None:
    """The entry listing `model` (exact, case-sensitive Build.MODEL), or None."""
    for spec in load_all():
        if model in spec.models:
            return spec
    return None
