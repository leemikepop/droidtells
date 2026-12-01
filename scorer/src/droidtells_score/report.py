"""Load and validate droidtells v1 reports."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match


class ReportError(ValueError):
    """The report is not valid against the v1 schema."""


@dataclass(frozen=True)
class Signal:
    status: str
    value: Any
    source: str
    error: str | None = None


class Report:
    def __init__(self, raw: dict):
        self.raw = raw
        self.flavor: str = raw["app"]["flavor"]
        self.signals: dict[str, Signal] = {
            key: Signal(s["status"], s.get("value"), s["source"], s.get("error"))
            for key, s in raw["signals"].items()
        }

    def signal(self, key: str) -> Signal | None:
        return self.signals.get(key)

    def present(self, key: str) -> bool:
        s = self.signals.get(key)
        return s is not None and s.status == "present"

    def value(self, key: str, default: Any = None) -> Any:
        return self.signals[key].value if self.present(key) else default


def _validator() -> Draft202012Validator:
    text = (resources.files("droidtells_score") / "schema" / "report-v1.schema.json").read_text(
        encoding="utf-8"
    )
    return Draft202012Validator(json.loads(text))


def parse_report(data: dict) -> Report:
    err = best_match(_validator().iter_errors(data))
    if err is not None:
        path = ".".join(map(str, err.absolute_path)) or "<root>"
        raise ReportError(f"{path}: {err.message}")
    return Report(data)


def load_report(path: Path) -> Report:
    with open(path, encoding="utf-8") as f:
        return parse_report(json.load(f))
