"""Run ids and the `results/<run-id>/` writer."""

from __future__ import annotations

import json
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

_PART = re.compile(r"[A-Za-z0-9.-]+")


def _sanitise_target(target: str) -> str:
    s = re.sub(r"\s+", "", target.lower())  # "API 36.0" -> "api36.0"
    s = re.sub(r"[^a-z0-9.-]+", "-", s)  # "pixel_9" -> "pixel-9"
    return re.sub(r"-{2,}", "-", s).strip("-")


def make_run_id(now: datetime, method: str, flavor: str, target: str) -> str:
    """`%Y%m%dT%H%M%SZ-<method>-<flavor>-<target>`; only the target is sanitised to [a-z0-9.-]."""
    if now.tzinfo is None:
        raise ValueError("make_run_id needs a timezone-aware datetime")
    for name, part in (("method", method), ("flavor", flavor)):
        if not _PART.fullmatch(part) or part.strip(".") == "":
            raise ValueError(f"{name} {part!r} cannot be used in a run id")
    tgt = _sanitise_target(target)
    if not tgt or tgt.strip(".") == "":
        raise ValueError(f"target {target!r} is empty after sanitising")
    return f"{now.astimezone(UTC):%Y%m%dT%H%M%SZ}-{method}-{flavor}-{tgt}"


def _dump(path: Path, obj: dict) -> None:
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_results(root: Path, run_id: str, report: dict, score: dict, manifest: dict,
                  summary: str) -> Path:
    """Write report.json, score.json, manifest.json and summary.md into a new `root/run_id` directory.

    Refuses to overwrite an existing run directory (FileExistsError). If writing fails half way, the
    partial directory is removed so no incomplete run is left behind.
    """
    if not run_id or run_id in (".", "..") or any(c in run_id for c in "/\\:"):
        raise ValueError(f"run id {run_id!r} is not a plain directory name")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    out = root / run_id
    out.mkdir()  # FileExistsError if the run directory already exists
    try:
        _dump(out / "report.json", report)
        _dump(out / "score.json", score)
        _dump(out / "manifest.json", manifest)
        with open(out / "summary.md", "w", encoding="utf-8", newline="\n") as f:
            f.write(summary)
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise
    return out
