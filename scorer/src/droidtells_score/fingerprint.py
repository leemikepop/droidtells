"""Parse Android build fingerprints."""

from __future__ import annotations

import re

_FP = re.compile(r"^([^/]+)/([^/]+)/([^:]+):([^/]+)/([^/]+)/([^:]+):([^/]+)/(.+)$")
_KEYS = ("brand", "product", "device", "release", "id", "incremental", "type", "tags")


def parse_fingerprint(fp: str) -> dict[str, str] | None:
    m = _FP.match(fp) if isinstance(fp, str) else None
    return dict(zip(_KEYS, m.groups())) if m else None
