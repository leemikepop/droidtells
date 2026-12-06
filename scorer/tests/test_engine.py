import json

import pytest
from conftest import fixture

from droidtells_score.engine import score_report, strength
from droidtells_score.report import Report, parse_report
from droidtells_score.rules import build_coherence
from droidtells_score.weights import load_weights, parse_weights


def _score(data: dict) -> dict:
    return score_report(parse_report(data)).to_dict()


def test_stock_universal_is_review_on_virtual_and_consistent_on_identity(stock_universal):
    r = score_report(stock_universal).to_dict()
    assert r["policy_version"] == "v3"
    assert r["axes"]["virtual"]["verdict"] == "review" and r["axes"]["virtual"]["score"] == 4.0
    assert r["axes"]["virtual"]["corroborated"] is False
    assert r["axes"]["identity"]["verdict"] == "consistent" and r["axes"]["identity"]["score"] == 0.0
    fam = r["families"]["abi_translation"]
    assert (fam["outcome"], fam["strength"]) == ("OBSERVED", "STRONG")
    assert [s["code"] for s in fam["signals"]] == ["mixed_arm_x86_abis", "native_bridge_props", "translator_mapped"]
    assert fam["score"] == 4.0 and fam["cap"] == 4.0 and fam["axis"] == "virtual"
    assert r["families"]["build_coherence"]["outcome"] == "NOT_OBSERVED"
    assert r["families"]["build_coherence"]["strength"] == "NONE"


def test_stock_armonly_is_likely_virtual(stock_armonly):
    r = score_report(stock_armonly).to_dict()
    assert r["axes"]["virtual"]["verdict"] == "likely_virtual"
    assert r["axes"]["virtual"]["corroborated"] is True  # isa_kernel_mismatch is a consistency SIGNAL
    assert r["families"]["abi_translation"]["score"] == 4.0  # capped


def test_real_pixel_is_likely_real_and_consistent(real_pixel):
    r = score_report(real_pixel).to_dict()
    assert r["axes"]["virtual"]["verdict"] == "likely_real" and r["axes"]["virtual"]["score"] == 0.0
    assert r["axes"]["identity"]["verdict"] == "consistent"
    assert {f["outcome"] for f in r["families"].values()} == {"NOT_OBSERVED"}


def test_identity_findings_never_reach_the_virtual_axis(spoofed_brand):
    r = score_report(spoofed_brand).to_dict()
    assert r["families"]["build_coherence"]["outcome"] == "OBSERVED"
    assert r["families"]["build_coherence"]["strength"] == "MODERATE"  # fingerprint_incoherent 2.5
    assert "build_coherence" not in r["axes"]["virtual"]["families"]
    assert r["axes"]["virtual"]["score"] == 4.0
    assert r["axes"]["identity"] == {
        "axis": "identity", "verdict": "review", "score": 2.5, "likely": 4.0, "review": 2.0,
        "corroborated": False, "families": ["build_coherence"],
    }


def test_missing_required_key_is_inconclusive_and_still_charged():
    data = fixture("stock-avd36-universal")
    del data["signals"]["build.fingerprint"]
    r = _score(data)
    fam = r["families"]["build_coherence"]
    assert fam["outcome"] == "INCONCLUSIVE" and fam["issues"][0] == {"key": "build.fingerprint", "status": "missing", "weight": 1.0, "detail": {}}
    assert fam["strength"] == "NONE" and fam["signals"] == []
    assert r["axes"]["identity"]["score"] == 1.0
    assert r["axes"]["identity"]["verdict"] == "consistent"


def test_absent_and_error_keep_their_status_as_issue():
    data = fixture("real-pixel-synthetic")
    data["signals"]["build.fingerprint"] = {"status": "absent", "source": "java"}
    data["signals"]["native.compiled_abi"] = {"status": "error", "source": "native", "error": "UnsatisfiedLinkError"}
    r = _score(data)
    assert r["families"]["build_coherence"]["issues"] == [
        {"key": "build.fingerprint", "status": "absent", "weight": 1.0, "detail": {}}]
    assert r["families"]["abi_translation"]["issues"] == [
        {"key": "native.compiled_abi", "status": "error", "weight": 0.5, "detail": {}}]
    assert r["families"]["build_coherence"]["score"] == 1.0
    assert r["families"]["abi_translation"]["score"] == 0.5


def test_absent_key_without_absent_weight_is_an_observation_not_an_issue(real_pixel):
    # Genuine phones lack optional properties: an empty read is `absent`, never a finding or an issue.
    r = score_report(real_pixel).to_dict()
    fam = r["families"]["abi_translation"]
    assert fam["outcome"] == "NOT_OBSERVED" and fam["issues"] == [] and fam["score"] == 0.0
    assert {"key": "prop.ro.dalvik.vm.isa.arm", "status": "absent", "value": None} in fam["observations"]


def test_absent_only_family_still_corroborates_within_its_axis():
    # v1 ruling (M8), kept per axis: a family whose only contribution is an absent weight still counts.
    # With one family per axis in M2a, an absent weight on the identity axis cannot corroborate the
    # virtual axis, and the stock AVD stays `review` there.
    data = fixture("stock-avd36-universal")
    data["signals"]["build.fingerprint"] = {"status": "absent", "source": "java"}
    r = _score(data)
    assert r["axes"]["virtual"]["verdict"] == "review" and r["axes"]["virtual"]["corroborated"] is False
    assert r["axes"]["identity"]["score"] == 1.0


def test_raising_rule_is_failed(monkeypatch, real_pixel):
    def boom(report):
        raise ZeroDivisionError("x")

    monkeypatch.setattr(build_coherence, "evaluate", boom)
    r = score_report(real_pixel).to_dict()
    fam = r["families"]["build_coherence"]
    assert fam["outcome"] == "FAILED" and fam["strength"] == "NONE" and fam["signals"] == []
    assert fam["issues"] == [{"key": "rule:build_coherence", "status": "failed", "weight": 2.0,
                              "detail": {"exception": "ZeroDivisionError"}}]
    assert fam["score"] == 2.0
    assert r["axes"]["identity"]["verdict"] == "review"
    assert r["families"]["abi_translation"]["outcome"] == "NOT_OBSERVED"


def test_raising_rule_keeps_failed_even_with_other_issues(monkeypatch):
    def boom(report):
        raise ValueError("x")

    monkeypatch.setattr(build_coherence, "evaluate", boom)
    data = fixture("real-pixel-synthetic")
    data["signals"]["build.fingerprint"] = {"status": "absent", "source": "java"}
    fam = _score(data)["families"]["build_coherence"]
    assert fam["outcome"] == "FAILED" and fam["score"] == 3.0
    assert [i["status"] for i in fam["issues"]] == ["absent", "failed"]


@pytest.mark.parametrize("score,expected", [
    (0.0, "NONE"), (0.5, "WEAK"), (1.5, "WEAK"), (1.99, "WEAK"), (2.0, "MODERATE"), (2.5, "MODERATE"),
    (3.0, "STRONG"), (4.0, "STRONG"),
])
def test_signal_strength_bands(score, expected):
    assert strength(score, load_weights().strength_bands) == expected


def test_strength_comes_from_signals_only_not_issues():
    # fingerprint_unparseable (1.5) plus a malformed build.sdk_int (2.0): the family score is 3.5, but
    # the strength counts SIGNAL weights only.
    data = fixture("real-pixel-synthetic")
    data["signals"]["build.fingerprint"]["value"] = "not a fingerprint"
    data["signals"]["build.sdk_int"]["value"] = "abc"
    fam = score_report(Report(data)).to_dict()["families"]["build_coherence"]
    assert [s["code"] for s in fam["signals"]] == ["fingerprint_unparseable"]
    assert fam["score"] == 3.5 and (fam["outcome"], fam["strength"]) == ("OBSERVED", "WEAK")


def test_each_signal_carries_its_own_strength():
    data = fixture("real-pixel-synthetic")
    data["signals"]["build.fingerprint"]["value"] = "not a fingerprint"  # fingerprint_unparseable 1.5
    data["signals"]["prop.ro.product.first_api_level"]["value"] = "37"  # first_api_after_sdk 3.0
    fam = _score(data)["families"]["build_coherence"]
    assert [(s["code"], s["strength"]) for s in fam["signals"]] == [
        ("fingerprint_unparseable", "WEAK"), ("first_api_after_sdk", "STRONG")]
    assert fam["score"] == 4.0 and fam["strength"] == "STRONG"


def test_identity_axis_corroborates_with_two_signals_and_a_consistency_check():
    data = fixture("real-pixel-synthetic")
    data["signals"]["build.brand"]["value"] = "samsung"  # fingerprint_incoherent 2.5
    data["signals"]["prop.ro.product.first_api_level"]["value"] = "37"  # first_api_after_sdk 3.0
    r = _score(data)
    assert r["axes"]["identity"] == {
        "axis": "identity", "verdict": "likely_spoofed", "score": 4.0, "likely": 4.0, "review": 2.0,
        "corroborated": True, "families": ["build_coherence"],
    }
    assert r["axes"]["virtual"]["verdict"] == "likely_real"


def test_observations_list_every_key_the_family_reads():
    data = fixture("stock-avd36-universal")
    del data["signals"]["prop.ro.odm.build.fingerprint"]
    r = _score(data)
    obs = {o["key"]: o for o in r["families"]["build_coherence"]["observations"]}
    assert set(obs) == set(build_coherence.KEYS)
    assert obs["build.sdk_int"] == {"key": "build.sdk_int", "status": "present", "value": 36}
    assert obs["prop.ro.odm.build.fingerprint"] == {"key": "prop.ro.odm.build.fingerprint", "status": "missing", "value": None}
    abi = [o["key"] for o in r["families"]["abi_translation"]["observations"]]
    assert abi[:2] == ["build.supported_abis", "prop.ro.product.cpu.abilist"]
    assert len(abi) == len(set(abi))
    assert r["families"]["build_coherence"]["research"] == []


def test_signal_record_fields(spoofed_brand):
    (sig,) = score_report(spoofed_brand).families["build_coherence"].signals
    assert (sig.code, sig.weight, sig.strength, sig.consistency) == ("fingerprint_incoherent", 2.5, "MODERATE", True)
    assert sig.evidence == {"brand": {"fingerprint": "google", "build": "samsung"}}


def test_to_dict_is_json_and_ordered_by_policy(stock_armonly_score, spoofed_brand_score):
    w = load_weights()
    for r in (stock_armonly_score, spoofed_brand_score):
        assert list(r) == ["policy_version", "axes", "families"]
        assert list(r["axes"]) == list(w.axes) == ["virtual", "identity"]
        assert list(r["families"]) == list(w.families)
        assert json.loads(json.dumps(r)) == r
    assert list(stock_armonly_score["families"]["abi_translation"]) == [
        "family", "axis", "outcome", "strength", "score", "cap", "signals", "observations", "research", "issues"]


def test_score_is_deterministic(stock_universal):
    assert json.dumps(score_report(stock_universal).to_dict()) == json.dumps(score_report(stock_universal).to_dict())


# --- the reference policy ---------------------------------------------------------------------------


def test_policy_v2_values():
    w = load_weights("v2")
    assert w.version == "v2"
    assert w.families == {"abi_translation": 4.0, "build_coherence": 4.0}
    assert w.family_axis == {"abi_translation": "virtual", "build_coherence": "identity"}
    assert w.axes["virtual"].families == ("abi_translation",)
    assert (w.axes["virtual"].likely, w.axes["virtual"].review) == (4.0, 2.0)
    assert w.axes["virtual"].verdicts == ("likely_virtual", "review", "likely_real")
    assert w.axes["identity"].families == ("build_coherence",)
    assert (w.axes["identity"].likely, w.axes["identity"].review) == (4.0, 2.0)
    assert w.axes["identity"].verdicts == ("likely_spoofed", "review", "consistent")
    assert w.strength_bands == {"moderate": 2.0, "strong": 3.0}
    new = {"partition_identity_mismatch": 1.5, "partition_build_mismatch": 2.0,
           "vendor_build_newer_than_system": 1.5, "partition_props_incoherent": 1.5, "release_sdk_mismatch": 2.5}
    for code, weight in new.items():
        spec = w.findings[code]
        assert (spec.family, spec.weight, spec.consistency) == ("build_coherence", weight, True)
    assert w.findings["fingerprint_incoherent"].weight == 2.5
    assert "partition_fingerprint_mismatch" not in w.findings  # replaced by build coherence v2
    assert w.absent["build.fingerprint"].weight == 1.0 and w.absent["native.compiled_abi"].weight == 0.5
    assert all(s.weight == 2.0 for s in w.malformed.values())


def _policy() -> dict:
    return {
        "version": "vt",
        "axes": {"virtual": {"families": ["a"], "thresholds": {"likely": 4.0, "review": 2.0},
                             "verdicts": ["likely_virtual", "review", "likely_real"]}},
        "strength_bands": {"moderate": 2.0, "strong": 3.0},
        "families": {"a": 4.0},
        "findings": {"f": {"family": "a", "weight": 1.0, "consistency": False}},
        "absent": {},
        "malformed_signal": {"a": {"weight": 2.0, "consistency": False}},
    }


def test_parse_weights_accepts_a_minimal_policy():
    assert parse_weights(_policy()).family_axis == {"a": "virtual"}


def test_engine_refuses_a_policy_without_a_rule_family(real_pixel):
    with pytest.raises(ValueError, match="abi_translation"):
        score_report(real_pixel, parse_weights(_policy()))


def test_policy_rejects_a_family_in_no_axis():
    d = _policy()
    d["families"]["b"] = 4.0
    with pytest.raises(ValueError, match="b"):
        parse_weights(d)


def test_policy_rejects_a_family_in_two_axes():
    d = _policy()
    d["axes"]["identity"] = {"families": ["a"], "thresholds": {"likely": 4.0, "review": 2.0},
                             "verdicts": ["likely_spoofed", "review", "consistent"]}
    with pytest.raises(ValueError, match="a"):
        parse_weights(d)


def test_policy_rejects_an_axis_family_without_a_cap():
    d = _policy()
    d["axes"]["virtual"]["families"].append("c")
    with pytest.raises(ValueError, match="c"):
        parse_weights(d)


def test_malformed_value_is_a_malformed_observation_with_its_raw_value():
    data = fixture("real-pixel-synthetic")
    data["signals"]["build.sdk_int"]["value"] = "abc"
    fam = score_report(Report(data)).to_dict()["families"]["build_coherence"]
    obs = {o["key"]: o for o in fam["observations"]}
    assert obs["build.sdk_int"] == {"key": "build.sdk_int", "status": "malformed", "value": "abc"}
    assert [i["key"] for i in fam["issues"] if i["status"] == "malformed"] == ["build.sdk_int"]


def test_policy_v3_values():
    w = load_weights()
    assert w.version == "v3" and load_weights("v3").version == "v3"
    assert w.axes["virtual"].families == ("abi_translation", "gpu", "sensors", "hardware_specs")
    assert w.axes["identity"].families == ("build_coherence",)
    assert w.families == {"abi_translation": 4.0, "build_coherence": 4.0, "gpu": 4.0, "sensors": 3.0,
                          "hardware_specs": 4.0}
    assert (w.axes["virtual"].likely, w.axes["virtual"].review) == (4.0, 2.0)
    assert w.strength_bands == {"moderate": 2.0, "strong": 3.0}
    new = {"vulkan_cpu_device": ("gpu", 3.0, False), "vulkan_desktop_gpu": ("gpu", 3.0, False),
           "gpu_vendor_soc_mismatch": ("gpu", 2.0, True),
           "sensor_feature_without_sensor": ("sensors", 1.5, True), "accel_constant": ("sensors", 2.5, False)}
    for code, (fam, weight, consistency) in new.items():
        spec = w.findings[code]
        assert (spec.family, spec.weight, spec.consistency) == (fam, weight, consistency)
    assert set(w.absent) == set(load_weights("v2").absent)  # no absent weights for the new keys
    assert all(w.malformed[f].weight == 2.0 for f in ("gpu", "sensors", "hardware_specs"))
    v2 = load_weights("v2")
    assert all(w.findings[k] == v for k, v in v2.findings.items())


def test_malformed_new_key_is_charged_to_its_family():
    data = fixture("stock-avd36-universal")
    data["signals"]["sensors.accel.stats"] = {"status": "present", "value": {"samples": 1}, "source": "java"}
    result = score_report(Report(data)).to_dict()
    fam = result["families"]["sensors"]
    assert fam["outcome"] == "INCONCLUSIVE" and fam["score"] == 2.0
    assert [(i["key"], i["status"]) for i in fam["issues"]] == [("sensors.accel.stats", "malformed")]
