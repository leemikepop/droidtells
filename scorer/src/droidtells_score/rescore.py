"""Regenerate `score.json` and `summary.md` of committed runs from their `report.json`."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .adt_adapter import score_with_adt
from .engine import score_report
from .render import render_markdown
from .report import load_report


def dump_json_text(obj: dict) -> str:
    """The one JSON serialisation used for every file in `results/` (the lab uses it too)."""
    return json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write_text(path: Path, text: str) -> None:
    """Write LF text through a temp file in the same directory, then `os.replace` (never half-written)."""
    path = Path(path)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent,
                                         delete=False, suffix=".tmp") as f:
            tmp = f.name
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        raise


def rescore_run(run_dir: Path) -> tuple[dict, str]:
    """Return the new `score.json` dict and `summary.md` text for one run directory."""
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    run_id = manifest["run_id"]
    report = load_report(run_dir / "report.json")
    result = score_report(report).to_dict()
    adt = score_with_adt(report)
    if "error" in adt:
        raise RuntimeError("ADT error: the reference scorer failed on this report")
    return {"droidtells": result, "adt": adt}, render_markdown(result, run_id=run_id, adt=adt)


class SymlinkRefused(Exception):
    pass


def _refuse_symlinks(run_dir: Path, root: Path) -> None:
    """Never read or write through a symlink: a contributed results/ must not redirect a write."""
    if run_dir.is_symlink() or not run_dir.resolve().is_relative_to(root):
        raise SymlinkRefused(f"refusing symlink or path outside the results directory: {run_dir.name}")
    for name in ("report.json", "manifest.json", "score.json", "summary.md"):
        if (run_dir / name).is_symlink():
            raise SymlinkRefused(f"refusing symlink {name}")


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def rescore_all(results_dir: Path, check: bool, err) -> int:
    """Rescore every run under `results_dir`. Exit code: 0 ok, 1 stale (check), 2 unreadable run."""
    status = 0
    stale: list[str] = []
    results_dir = Path(results_dir)
    root = results_dir.resolve()
    if not results_dir.is_dir():
        print(f"error: {results_dir.name or results_dir} is not a directory", file=err)
        return 2
    for run_dir in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        try:
            _refuse_symlinks(run_dir, root)
            score, summary = rescore_run(run_dir)
            files = {"score.json": dump_json_text(score), "summary.md": summary}
            if check:
                if any(_read(run_dir / n) != t.encode("utf-8") for n, t in files.items()):
                    stale.append(run_dir.name)
            else:
                for n, t in files.items():
                    if (run_dir / n).is_dir():
                        raise IsADirectoryError(f"{n} is a directory")
                for n, t in files.items():
                    write_text(run_dir / n, t)
        except Exception as e:  # one line per bad run, keep going
            text = " ".join((str(e) if isinstance(e, (OSError, SymlinkRefused)) else f"{type(e).__name__}: {e}").split())
            print(f"{run_dir.name}: {text[:300]}", file=err)
            status = 2
    for name in stale:
        print(f"{name}: score.json or summary.md is out of date (run `droidtells-score rescore`)", file=err)
    return status or (1 if stale else 0)
