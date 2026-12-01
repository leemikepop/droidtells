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


HOSTILE_ENV = {
    "APP_ENV": "prod",  # would make ADT demand REDIS_URL, POSTGRES_DSN, ... at import
    "PORT": "not-a-port",  # int("not-a-port") at import
    "EXPECTED_PACKAGE_NAME": "com.example.other",
    "EXPECTED_TEXT_CRC32": "deadbeef",
    "APP_KEYS": ",",
}


def test_adt_import_ignores_host_environment(monkeypatch):
    import os
    import sys

    from droidtells_score import adt_adapter

    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        monkeypatch.delitem(sys.modules, name)  # force the first import again; restored afterwards
    for k, v in HOSTILE_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("REDIS_URL", raising=False)

    out = score_with_adt(load_report(FIX / "stock-avd36-universal.json"))
    assert "error" not in out and out["offline"]["score"] == 4.0
    settings = sys.modules["app.core.config"].settings
    assert settings.app_env == "dev" and settings.port == 8080
    assert settings.expected_package_name == "com.reveny.devicecheck"
    assert {k: os.environ.get(k) for k in HOSTILE_ENV} == HOSTILE_ENV  # caller's environment restored
    assert "REDIS_URL" not in os.environ
    assert adt_adapter.ADT_COMMIT
