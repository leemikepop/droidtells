from conftest import FIX

from droidtells_score.adt_adapter import score_with_adt
from droidtells_score.report import load_report


def test_adt_flags_stock_avd_abi():
    out = score_with_adt(load_report(FIX / "stock-avd36-universal.json"))
    assert {"mixed_arm_x86_abis", "native_bridge_properties_present"} <= set(out["raw"]["reason_codes"])
    assert out["offline"]["score"] == 4.0 and out["offline"]["decision"] == "review"
    assert "attestation" in out["offline"]["excluded_families"]


def test_adt_real_pixel_low_risk_offline():
    assert score_with_adt(load_report(FIX / "real-pixel-synthetic.json"))["offline"]["decision"] == "low_risk"


def test_adt_sees_fingerprint_incoherence():
    assert "fingerprint_incoherent" in score_with_adt(load_report(FIX / "spoofed-brand.json"))["raw"]["reason_codes"]
