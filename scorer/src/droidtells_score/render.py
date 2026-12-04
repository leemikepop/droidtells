"""Presentation of a v2 score: text and Markdown (design section 8.3).

Both renderers lay out a summary (one line per axis, the policy version, the ADT reference when given), then
one card per family grouped by axis. Evidence, observation values and keys come from the scanned device or
from a report an attacker may have shaped, so every such string passes through one escaping helper per
format (`_flat` plus `_cell` for Markdown); the text renderer collapses control characters so a value cannot
forge extra lines.
"""

from __future__ import annotations

import html
import json
import unicodedata


MAX_VALUE = 500  # characters of one rendered value
MAX_DEPTH = 64  # levels of list/dict nesting one rendered value may have


class RenderError(ValueError):
    """The input is not a v2 score dict (no policy version, axes and families)."""


def _check_depth(value: object) -> None:
    """Refuse a value nested deeper than MAX_DEPTH. Iterative, so the bound does not depend on the platform's
    recursion limit (json.dumps survives 5000 levels on some Python builds and not on others)."""
    stack = [(value, 0)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, dict):
            children = item.values()
        elif isinstance(item, (list, tuple)):
            children = item
        else:
            continue
        if depth + 1 > MAX_DEPTH:
            raise RenderError(f"malformed policy v2 score: nesting deeper than {MAX_DEPTH}")
        stack.extend((child, depth + 1) for child in children)


def _flat(value: object) -> str:
    """One line of text for any value: strings as they are, nested values as compact JSON-ish text."""
    if isinstance(value, str):
        text = value
    else:
        _check_depth(value)
        text = json.dumps(value, ensure_ascii=False, default=str)  # a RecursionError is caught by the renderers
    text = "".join(" " if unicodedata.category(c) in ("Cc", "Zl", "Zp") else c
                   for c in text if unicodedata.category(c) != "Cf")  # Cf: bidi overrides, zero-width
    text = " ".join(text.split())
    return text if len(text) <= MAX_VALUE else text[:MAX_VALUE] + "…"


def _cell(value: object) -> str:
    """Escape any value for a Markdown table cell or a heading: no raw HTML, no cell break, one line."""
    text = html.escape(_flat(value), quote=False)  # & < >
    for ch in ("\\", "|", "`", "[", "]"):
        text = text.replace(ch, "\\" + ch)
    return text


def _code(value: object) -> str:
    """An inline code span holding the value (a backtick cannot be escaped inside one, so it becomes ')."""
    return "`" + _cell(_flat(value).replace("`", "'")) + "`"


def _num(value: object) -> str:
    return str(round(value, 2)) if isinstance(value, (int, float)) and not isinstance(value, bool) else _flat(value)


def _check(score: object) -> dict:
    """The score dict if it has the v2 structure, else RenderError."""
    if not (isinstance(score, dict) and "policy_version" in score
            and isinstance(score.get("axes"), dict) and isinstance(score.get("families"), dict)):
        raise RenderError("not a v2 score: it has no policy_version, axes and families (re-score the report)")
    return score


def _versus(axis: dict) -> str:
    return f"{_num(axis['score'])} / {_num(axis['likely'])}"


def _adt_lines(adt: dict | None) -> list[str]:
    if adt is None:
        return []
    if "error" in adt:
        return [f"ADT error: {adt['error']}"]
    raw, off = adt.get("raw", {}), adt.get("offline", {})
    excluded = off.get("excluded_families") or []
    return [
        f"ADT raw: {raw.get('score')} {raw.get('decision')} ({', '.join(map(str, raw.get('reason_codes') or [])) or '-'})",
        f"ADT offline: {off.get('score')} {off.get('decision')} (excluded: {', '.join(map(str, excluded))})",
    ]


def _families(score: dict, axis: dict) -> list[dict]:
    try:
        return [score["families"][name] for name in axis["families"]]
    except (KeyError, TypeError) as e:
        raise RenderError(f"malformed policy v2 score: axis lists an unknown family ({_flat(e)})") from None


def render_text(score: dict, adt: dict | None = None) -> str:
    score = _check(score)
    try:
        lines = [f"{_flat(name)}: {_flat(a['verdict'])}  {_versus(a)}" for name, a in score["axes"].items()]
        lines.append(f"Reference policy {_flat(score['policy_version'])}")
        lines += [_flat(line) for line in _adt_lines(adt)]
        for name, axis in score["axes"].items():
            lines += ["", f"== {_flat(name)} =="]
            for fam in _families(score, axis):
                lines.append(f"{_flat(fam['family'])}  {_flat(fam['outcome'])} · {_flat(fam['strength'])}  "
                             f"{_num(fam['score'])} / {_num(fam['cap'])}")
                for s in fam["signals"]:
                    lines.append(f"  SIGNAL {_flat(s['code'])}  {_flat(s['strength'])}  weight {_num(s['weight'])}  "
                                 f"evidence: {_flat(s['evidence'])}")
                for i in fam["issues"]:
                    lines.append(f"  issue {_flat(i['key'])}  {_flat(i['status'])}  weight {_num(i['weight'])}  "
                                 f"{_flat(i['detail'])}")
                lines.append(f"  observations: {len(fam['observations'])}")
                if fam.get("research"):
                    lines.append(f"  research: {len(fam['research'])}")
    except RenderError:
        raise
    except (KeyError, TypeError, AttributeError, ValueError, RecursionError) as e:
        raise RenderError(f"malformed policy v2 score: {type(e).__name__}") from None
    return "\n".join(lines)


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header),
            *("| " + " | ".join(r) + " |" for r in rows), ""]


def render_markdown(score: dict, *, run_id: str | None = None, adt: dict | None = None) -> str:
    score = _check(score)
    try:
        out = [f"# droidtells: {_cell(run_id)}" if run_id is not None else "# droidtells score", ""]
        out += _table(["axis", "verdict", "score / likely"],
                      [[_cell(n), _code(a["verdict"]), _cell(_versus(a))] for n, a in score["axes"].items()])
        out += [f"Reference policy {_cell(score['policy_version'])}", ""]
        for line in _adt_lines(adt):
            out += [_cell(line), ""]
        for name, axis in score["axes"].items():
            out += [f"## {_cell(name)}", ""]
            for fam in _families(score, axis):
                out += [f"### {_cell(fam['family'])}  {_cell(fam['outcome'])} · {_cell(fam['strength'])}  "
                        f"{_cell(_num(fam['score']))} / {_cell(_num(fam['cap']))}", ""]
                if fam["signals"]:
                    out += _table(["signal", "strength", "weight", "evidence"],
                                  [[_cell(s["code"]), _cell(s["strength"]), _cell(_num(s["weight"])), _cell(s["evidence"])]
                                   for s in fam["signals"]])
                if fam["issues"]:
                    out += _table(["issue", "status", "weight", "detail"],
                                  [[_cell(i["key"]), _cell(i["status"]), _cell(_num(i["weight"])), _cell(i["detail"])]
                                   for i in fam["issues"]])
                if not fam["signals"] and not fam["issues"]:
                    out += ["No signals or issues.", ""]
                obs = fam["observations"]
                out += [f"<details><summary>Observations ({len(obs)})</summary>", ""]
                out += _table(["key", "status", "value"],
                              [[_cell(o["key"]), _cell(o["status"]), _cell(o["value"])] for o in obs])
                out += ["</details>", ""]
                research = fam.get("research") or []
                if research:
                    out += [f"<details><summary>Research ({len(research)})</summary>", ""]
                    out += _table(["record"], [[_cell(r)] for r in research])
                    out += ["</details>", ""]
    except RenderError:
        raise
    except (KeyError, TypeError, AttributeError, ValueError, RecursionError) as e:
        raise RenderError(f"malformed policy v2 score: {type(e).__name__}") from None
    return "\n".join(out)
