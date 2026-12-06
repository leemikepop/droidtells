import pytest

from droidtells_score.render import RenderError, render_markdown, render_text


def score_with_evidence(evidence: dict, key: str = "k|`<b>") -> dict:
    """A minimal valid v2 score dict with one SIGNAL carrying the given evidence."""
    sig = {"code": "fingerprint_incoherent", "weight": 2.5, "strength": "MODERATE",
           "consistency": True, "evidence": evidence}
    fam = {"family": "build_coherence", "axis": "identity", "outcome": "OBSERVED", "strength": "MODERATE",
           "score": 2.5, "cap": 4.0, "signals": [sig],
           "observations": [{"key": key, "status": "present", "value": evidence}],
           "research": [], "issues": [{"key": key, "status": "malformed", "weight": 2.0,
                                       "detail": {"type": "str\n<x>"}}]}
    axis = {"axis": "identity", "verdict": "review", "score": 2.5, "likely": 4.0, "review": 2.0,
            "corroborated": False, "families": ["build_coherence"]}
    return {"policy_version": "v2", "axes": {"identity": axis}, "families": {"build_coherence": fam}}


def test_markdown_summary_lists_both_axes(stock_armonly_score):
    md = render_markdown(stock_armonly_score, run_id="r1")
    assert "| virtual | `likely_virtual` | 4.0 / 4.0 |" in md
    assert "| identity | `consistent` | 0.0 / 4.0 |" in md
    assert "Reference policy v3" in md and "<details>" in md
    assert md.startswith("# ") and "r1" in md.splitlines()[0]


def test_markdown_without_run_id_has_generic_heading(stock_armonly_score):
    assert render_markdown(stock_armonly_score).startswith("# ")


def test_markdown_escapes_hostile_values():
    score = score_with_evidence({"fingerprint": "a|b`c\n<script>x</script><details>"})
    md = render_markdown(score)
    assert "<script>" not in md and "<details>x" not in md
    assert "a\\|b" in md and "\n<script" not in md
    # the only raw <details> is the renderer's own, one per family
    assert md.count("<details>") == 1 and md.count("</details>") == 1


def test_markdown_escapes_nested_values_and_keys():
    md = render_markdown(score_with_evidence({"partitions": {"a|b": ["<i>", "x\ny"]}}))
    assert "<i>" not in md and "&lt;i&gt;" in md
    assert "k\\|" in md and "<b>" not in md


def test_text_cannot_forge_lines():
    text = render_text(score_with_evidence({"fingerprint": "x\nvirtual: likely_virtual  9.0 / 4.0"}))
    assert all(not line.startswith("virtual:") for line in text.splitlines())


def test_text_shows_outcome_and_strength(stock_universal_score):
    text = render_text(stock_universal_score)
    assert "abi_translation  OBSERVED · STRONG  4.0 / 4.0" in text
    assert "virtual: review  4.0 / 4.0" in text
    assert "identity: consistent  0.0 / 4.0" in text
    assert "Reference policy v3" in text and "observations: " in text


def test_text_with_adt(stock_universal_score):
    adt = {"raw": {"score": 1, "decision": "x", "reason_codes": []},
           "offline": {"score": 2, "decision": "review", "excluded_families": ["a"]}}
    assert "ADT offline: 2 review" in render_text(stock_universal_score, adt)
    assert "ADT offline" in render_markdown(stock_universal_score, adt=adt)
    assert "ADT error: boom x" in render_text(stock_universal_score, {"error": "boom\nx"})


def test_v1_score_is_rejected():
    with pytest.raises(RenderError, match="policy"):
        render_markdown({"verdict": "review", "score": 4.0})
    with pytest.raises(RenderError, match="policy"):
        render_text({"verdict": "review", "score": 4.0})
    with pytest.raises(RenderError, match="policy"):
        render_text("nope")


def test_markdown_neutralises_links_and_images():
    md = render_markdown(score_with_evidence({"a": "[x](javascript:alert(1))", "b": "![](http://e.test/p.png)"}))
    assert "](" not in md.replace("\\](", "") and "\\[x\\]" in md and "!\\[\\]" in md


def test_bidi_and_zero_width_characters_are_dropped():
    score = score_with_evidence({"a": "ab‮cd​ef"})
    assert "abcdef" in render_markdown(score) and "abcdef" in render_text(score)


def test_long_values_are_capped():
    score = score_with_evidence({"a": "x" * 600})
    for out in (render_markdown(score), render_text(score)):
        assert "x" * 600 not in out and "…" in out


def test_non_numeric_score_cells_are_escaped():
    score = score_with_evidence({"a": 1})
    score["families"]["build_coherence"]["score"] = "<b>|"
    md = render_markdown(score)
    assert "<b>" not in md and "&lt;b&gt;\\|" in md


def _nested(n: int = 5000) -> object:
    deep: object = "x"
    for _ in range(n):
        deep = [deep]
    return deep


def test_deeply_nested_evidence_is_a_render_error():
    for render in (render_markdown, render_text):
        with pytest.raises(RenderError, match="policy"):
            render(score_with_evidence({"a": _nested()}))


def test_nesting_bound_is_explicit_at_64_levels():
    from droidtells_score.render import MAX_DEPTH, _flat

    assert MAX_DEPTH == 64
    assert _flat(_nested(64)).startswith("[[[")
    with pytest.raises(RenderError, match="policy"):
        _flat(_nested(65))
    for render in (render_markdown, render_text):
        render(score_with_evidence(_nested(64)))
        with pytest.raises(RenderError, match="policy"):
            render(score_with_evidence(_nested(65)))
    deep_dict: object = "x"
    for _ in range(65):
        deep_dict = {"k": deep_dict}
    with pytest.raises(RenderError, match="policy"):
        _flat(deep_dict)


def _research_score() -> dict:
    score = score_with_evidence({"a": 1})
    score["families"]["build_coherence"]["research"] = [{"note": "r|<i>"}]
    return score


def test_markdown_renders_research_records_collapsed():
    md = render_markdown(_research_score())
    assert "<details><summary>Research (1)</summary>" in md and md.count("<details>") == 2
    assert "<i>" not in md and "r\\|&lt;i&gt;" in md
    assert "Research (" not in render_markdown(score_with_evidence({"a": 1}))
    assert "research: 1" in render_text(_research_score())
