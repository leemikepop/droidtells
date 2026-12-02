from conftest import FIX, fixture
from droidtells_score.engine import score_report
from droidtells_score.report import load_report, parse_report


def test_stock_universal_is_review_single_family():
    r = score_report(load_report(FIX / "stock-avd36-universal.json"))
    assert r.families == {"abi_translation": 4.0}
    assert {f.code for f in r.findings} == {"mixed_arm_x86_abis", "native_bridge_props", "translator_mapped"}
    assert r.corroborated is False and r.verdict == "review"


def test_stock_armonly_is_likely_virtual():
    r = score_report(load_report(FIX / "stock-avd36-armonly.json"))
    assert {"translator_mapped", "isa_kernel_mismatch"} <= {f.code for f in r.findings}
    assert r.families["abi_translation"] == 4.0  # capped
    assert r.verdict == "likely_virtual"


def test_real_pixel_is_likely_real():
    r = score_report(load_report(FIX / "real-pixel-synthetic.json"))
    assert r.score == 0 and r.verdict == "likely_real"


def test_spoofed_brand_two_families():
    r = score_report(load_report(FIX / "spoofed-brand.json"))
    assert r.families["build_coherence"] == 2.5 and r.score == 6.5 and r.verdict == "likely_virtual"


def test_dropping_fingerprint_costs_absent_weight():
    data = fixture("real-pixel-synthetic"); data["signals"]["build.fingerprint"] = {"status": "absent", "source": "java"}
    r = score_report(parse_report(data))
    assert "build.fingerprint" in r.absent and r.families["build_coherence"] == 1.0


def test_absent_only_family_still_corroborates():
    # Controller ruling (M8): a family whose only contribution is an absent weight still counts as a
    # second family, so dropping a field next to one strong family is not free.
    data = fixture("stock-avd36-universal"); data["signals"]["build.fingerprint"] = {"status": "absent", "source": "java"}
    r = score_report(parse_report(data))
    assert r.families == {"abi_translation": 4.0, "build_coherence": 1.0}
    assert r.score == 5.0 and r.corroborated is True and r.verdict == "likely_virtual"


def test_error_counts_as_absent():
    data = fixture("real-pixel-synthetic"); data["signals"]["native.compiled_abi"] = {"status": "error", "source": "native", "error": "UnsatisfiedLinkError"}
    assert "native.compiled_abi" in score_report(parse_report(data)).absent
