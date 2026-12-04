"""Parse Android build fingerprints, and map release strings and build ids."""

from __future__ import annotations

import re

_FP = re.compile(r"^([^/]+)/([^/]+)/([^:]+):([^/]+)/([^/]+)/([^:]+):([^/]+)/(.+)$")
_KEYS = ("brand", "product", "device", "release", "id", "incremental", "type", "tags")
_MAJOR = re.compile(r"^(\d+)")
# An AOSP-format build id (AQ3A.250226.002, CP3A.261005.002.A1); OEMs put their own versions there too.
_AOSP_ID = re.compile(r"^[A-Z][A-Z0-9]{3}\.\d{6}\.\d{3}(\.[A-Z0-9]+)?$")
# Platform codenames that preview builds put in place of the release (fingerprint, release_or_codename).
# Extend this table when a new Android preview ships: a genuine beta phone on a codename that is not listed
# gets `fingerprint_incoherent` 2.5 (identity `review`).
CODENAMES = {"Q": 29, "R": 30, "S": 31, "Sv2": 32, "Tiramisu": 33, "UpsideDownCake": 34, "VanillaIceCream": 35,
             "Baklava": 36, "CinnamonBun": 37}


def parse_fingerprint(fp: str) -> dict[str, str] | None:
    m = _FP.match(fp) if isinstance(fp, str) else None
    return dict(zip(_KEYS, m.groups())) if m else None


def release_api_levels(release: str) -> frozenset[int] | None:
    """SDK levels a numeric release can denote ("12" -> 31 or 32, "16.1" -> 36); None for a codename, an
    empty or unknown string, or a release below 10."""
    m = _MAJOR.match(release) if isinstance(release, str) else None
    if not m:
        return None
    major = int(m.group(1))
    if major < 10:
        return None
    if major == 12:
        return frozenset({31, 32})
    return frozenset({major + 19 if major < 12 else major + 20})


def is_aosp_build_id(build_id: str) -> bool:
    """Every `-`-separated part is an AOSP-format build id (Sony vendor ids join two of them)."""
    return isinstance(build_id, str) and bool(build_id) and all(_AOSP_ID.match(p) for p in build_id.split("-"))
