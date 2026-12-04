"""Build coherence v2 (design section 8.5, docs/notes/partition-rule-firmware-study.md)."""
import copy
import json
from pathlib import Path

import pytest
from conftest import fixture
from firmware import BUILD_COLUMNS, load_rows, row_to_report

from droidtells_score.engine import NOT_OBSERVED, score_report
from droidtells_score.report import parse_report
from droidtells_score.rules.build_coherence import KEYS, evaluate

RESULTS = Path(__file__).resolve().parents[2] / "results"
NEW_PROPS = (
    "prop.ro.system_ext.build.fingerprint", "prop.ro.vendor_dlkm.build.fingerprint",
    "prop.ro.odm_dlkm.build.fingerprint", "prop.ro.system_dlkm.build.fingerprint",
    "prop.ro.product.vendor.device", "prop.ro.product.odm.device", "prop.ro.system.build.id",
    "prop.ro.system_ext.build.id", "prop.ro.product.build.id", "prop.ro.vendor.build.version.release",
    "prop.ro.build.version.release_or_codename",
)


def _row(prefix: str) -> dict:
    (row,) = [r for r in load_rows() if r["id"].startswith(prefix)]
    return copy.deepcopy(row)


XIAOMI12 = "xiaomi/cupid@missi-user-15-AQ3A.241006.001"
SONY = "sony/pdx267@"
PREVIEW = "oneplus/op5d55l1@qssi_64-user-Baklava-"


def _present(value) -> dict:
    return {"status": "present", "value": value, "source": "native"}


# Committed runs that must stay free of build_coherence findings: stock AVDs and real phones.
CLEAN_METHODS = {"baseline-stock", "baseline-real", "real-rooted"}


@pytest.fixture
def committed_reports() -> dict:
    out = {}
    for path in sorted(RESULTS.glob("*/report.json")):
        with open(path.parent / "manifest.json", encoding="utf-8") as f:
            if json.load(f)["method"]["id"] not in CLEAN_METHODS:
                continue
        with open(path, encoding="utf-8") as f:
            out[path.parent.name] = parse_report(json.load(f))
    assert out
    return out


def test_no_genuine_firmware_build_produces_a_signal():
    hits = {r["id"]: evaluate(row_to_report(r)) for r in load_rows()}
    assert {k: v for k, v in hits.items() if v} == {}


def test_committed_reports_produce_no_build_coherence_signal(committed_reports):
    hits = {name: evaluate(rep) for name, rep in committed_reports.items()}
    assert {k: v for k, v in hits.items() if v} == {}


def test_xiaomi_identity_over_stock_avd_is_likely_spoofed(stock_universal):
    # S1: build.* and prop.ro.build.fingerprint rewritten to the Xiaomi 12 row, partitions left as the AVD's
    row = _row(XIAOMI12)
    data = copy.deepcopy(stock_universal.raw)
    for key, col in BUILD_COLUMNS.items():
        data["signals"][key] = {"status": "present", "value": row[col], "source": "java"}
    data["signals"]["prop.ro.build.fingerprint"] = _present(row["ro.build.fingerprint"])
    spoofed = parse_report(data)
    codes = {c for c, _ in evaluate(spoofed)}
    assert {"release_sdk_mismatch", "partition_identity_mismatch", "partition_build_mismatch"} <= codes
    assert "fingerprint_incoherent" not in codes
    assert score_report(spoofed).to_dict()["axes"]["identity"]["verdict"] == "likely_spoofed"


def test_xiaomi_spoof_evidence(stock_universal):
    row = _row(XIAOMI12)
    data = copy.deepcopy(stock_universal.raw)
    for key, col in BUILD_COLUMNS.items():
        data["signals"][key] = {"status": "present", "value": row[col], "source": "java"}
    found = dict(evaluate(parse_report(data)))
    avd = stock_universal.value("prop.ro.vendor.build.fingerprint")
    fp = row["ro.build.fingerprint"]
    assert found["release_sdk_mismatch"] == {"release": "15", "sdk_int": 36}
    assert found["partition_identity_mismatch"] == {"build.fingerprint": fp,
                                                    "partitions": {"vendor": avd, "odm": avd}}
    assert found["partition_build_mismatch"] == {"build.fingerprint": fp,
                                                 "partitions": {"system": avd, "product": avd}}
    assert found["vendor_build_newer_than_system"] == {"claimed_release": "15",
                                                       "vendor_releases": {"vendor": "16", "odm": "16"}}


def test_vendor_newer_than_system_fires():
    row = _row(XIAOMI12)
    row["ro.vendor.build.fingerprint"] = "Xiaomi/cupid_eea/cupid:17/CP1A.260405.005/OS2.0.2.0.VLCEUXM:user/release-keys"
    found = evaluate(row_to_report(row))
    assert found == [("vendor_build_newer_than_system",
                      {"claimed_release": "15", "vendor_releases": {"vendor": "17"}})]


def test_vendor_release_prop_newer_than_system_fires():
    row = _row(XIAOMI12)
    row["ro.vendor.build.version.release"] = "16"
    found = evaluate(row_to_report(row))
    assert found == [("vendor_build_newer_than_system",
                      {"claimed_release": "15", "vendor_releases": {"ro.vendor.build.version.release": "16"}})]


def test_sony_model_code_device_is_not_a_mismatch():
    row = _row(SONY)
    rep = row_to_report(row)
    assert rep.value("build.fingerprint").split("/")[2].startswith("XQ-GE:")
    assert rep.value("prop.ro.vendor.build.fingerprint").startswith("Sony/pdx267/pdx267:")
    assert rep.value("prop.ro.product.vendor.device") == "XQ-GE"
    assert evaluate(rep) == []


def test_sony_vendor_device_prop_changed_is_a_mismatch():
    row = _row(SONY)
    row["ro.product.vendor.device"] = "XQ-DQ"
    row["ro.product.odm.device"] = "XQ-DQ"
    assert [c for c, _ in evaluate(row_to_report(row))] == ["partition_identity_mismatch"]


def test_device_comparison_is_case_insensitive():
    row = _row(XIAOMI12)
    row["ro.build.fingerprint"] = row["ro.build.fingerprint"].replace("/cupid:", "/CUPID:")
    row["ro.product.device"] = "CUPID"
    assert evaluate(row_to_report(row)) == []


def test_codename_release_and_non_aosp_ids_are_silent():
    preview = row_to_report(_row(PREVIEW))
    assert preview.value("build.fingerprint").split(":")[1].startswith("Baklava/")
    assert preview.value("build.release") == "15"
    assert evaluate(preview) == []
    sony = row_to_report(_row(SONY))
    assert sony.value("build.id") == "73.0.A.2.53"
    assert evaluate(sony) == []


def test_codename_release_sdk_follows_the_preview_convention():
    # a preview build reports the codename's level or the previous one (evaluate.py check_release_sdk)
    row = _row(PREVIEW)
    row["ro.build.version.sdk"] = "36"
    assert evaluate(row_to_report(row)) == []
    row["ro.build.version.sdk"] = "34"
    found = dict(evaluate(row_to_report(row)))
    assert found["release_sdk_mismatch"] == {"release": "Baklava", "sdk_int": 34}


def test_release_or_codename_must_match_the_fingerprint_release():
    row = _row(PREVIEW)
    row["ro.build.version.release_or_codename"] = "Baklava"
    assert evaluate(row_to_report(row)) == []
    row["ro.build.version.release_or_codename"] = "16"
    found = evaluate(row_to_report(row))
    assert found == [("fingerprint_incoherent",
                      {"release_or_codename": {"fingerprint": "Baklava", "prop": "16"}})]


def _with_release(fp_release: str, build_release: str) -> list:
    row = _row(XIAOMI12)
    row["ro.build.fingerprint"] = row["ro.build.fingerprint"].replace(":15/", f":{fp_release}/")
    row["ro.build.version.release"] = build_release
    return evaluate(row_to_report(row))


@pytest.mark.parametrize("build_release", ["foo", "15"])
def test_unrecognised_fingerprint_release_is_incoherent(build_release):
    found = dict(_with_release("foo", build_release))
    assert found["fingerprint_incoherent"] == {
        "release": {"fingerprint": "foo", "build": build_release, "reason": "unrecognised release"}}


def test_unrecognised_release_without_build_release_is_incoherent():
    row = _row(XIAOMI12)
    row["ro.build.fingerprint"] = row["ro.build.fingerprint"].replace(":15/", ":foo/")
    row["ro.build.version.release"] = ""
    found = dict(evaluate(row_to_report(row)))
    assert found["fingerprint_incoherent"] == {
        "release": {"fingerprint": "foo", "build": None, "reason": "unrecognised release"}}


def test_only_known_codenames_skip_the_release_comparison():
    row = _row(PREVIEW)
    assert row["ro.build.version.release"] == "15"
    assert evaluate(row_to_report(row)) == []
    row["ro.build.fingerprint"] = row["ro.build.fingerprint"].replace(":Baklava/", ":baklava/")
    found = dict(evaluate(row_to_report(row)))
    assert found["fingerprint_incoherent"] == {
        "release": {"fingerprint": "baklava", "build": "15", "reason": "unrecognised release"}}


def test_numeric_release_is_still_compared():
    row = _row(XIAOMI12)
    row["ro.build.version.release"] = "14"
    assert evaluate(row_to_report(row)) == [("fingerprint_incoherent",
                                             {"release": {"fingerprint": "15", "build": "14"}})]


def test_system_side_split_ids_must_equal_an_aosp_claimed_id():
    row = _row(XIAOMI12)
    row["ro.system.build.id"] = "AQ3A.240912.001"
    found = evaluate(row_to_report(row))
    assert found == [("partition_props_incoherent",
                      {"claimed_id": "AQ3A.241006.001", "split_ids": {"ro.system.build.id": "AQ3A.240912.001"}})]


def test_reports_without_new_props_are_silent_and_not_observed(stock_universal):
    assert evaluate(stock_universal) == []
    fam = score_report(stock_universal).to_dict()["families"]["build_coherence"]
    assert fam["outcome"] == NOT_OBSERVED and fam["signals"] == [] and fam["issues"] == []
    obs = {o["key"]: o["status"] for o in fam["observations"]}
    assert {k: obs[k] for k in NEW_PROPS} == {k: "missing" for k in NEW_PROPS}


def test_keys_list_every_property_the_rules_read():
    assert set(NEW_PROPS) <= set(KEYS)


# --- ruling D3: a codename fingerprint must be confirmed by release_or_codename when it was read -----------

def _s1(stock_universal, fp_release: str, roc=None):
    """S1 Xiaomi 12 identity over the stock AVD, fingerprint release replaced; roc: None leaves the key out
    (an older collector), "absent" makes it an empty read, any other string a present value."""
    row = _row(XIAOMI12)
    data = copy.deepcopy(stock_universal.raw)
    for key, col in BUILD_COLUMNS.items():
        data["signals"][key] = {"status": "present", "value": row[col], "source": "java"}
    fp = row["ro.build.fingerprint"].replace(":15/", f":{fp_release}/")
    data["signals"]["build.fingerprint"]["value"] = fp
    data["signals"]["prop.ro.build.fingerprint"] = _present(fp)
    key = "prop.ro.build.version.release_or_codename"
    data["signals"].pop(key, None)
    if roc == "absent":
        data["signals"][key] = {"status": "absent", "source": "native"}
    elif roc is not None:
        data["signals"][key] = _present(roc)
    return parse_report(data)


def test_codename_spoof_without_release_or_codename_still_reaches_review(stock_universal):
    rep = _s1(stock_universal, "Baklava")
    codes = {c for c, _ in evaluate(rep)}
    assert {"partition_build_mismatch", "partition_identity_mismatch"} <= codes
    assert score_report(rep).to_dict()["axes"]["identity"]["verdict"] in {"review", "likely_spoofed"}


def test_codename_spoof_with_the_avd_release_or_codename_is_likely_spoofed(stock_universal):
    rep = _s1(stock_universal, "Baklava", roc="16")
    found = dict(evaluate(rep))
    assert found["fingerprint_incoherent"] == {"release_or_codename": {"fingerprint": "Baklava", "prop": "16"}}
    assert score_report(rep).to_dict()["axes"]["identity"]["verdict"] == "likely_spoofed"


def test_codename_spoof_with_release_or_codename_emptied_fires(stock_universal):
    found = dict(evaluate(_s1(stock_universal, "Baklava", roc="absent")))
    assert found["fingerprint_incoherent"] == {"release_or_codename": {
        "fingerprint": "Baklava", "prop": None, "reason": "codename without release_or_codename"}}


def test_genuine_shaped_preview_report_is_silent():
    row = _row(PREVIEW)
    row["ro.build.version.release_or_codename"] = "Baklava"
    rep = row_to_report(row)
    assert (rep.value("build.release"), rep.value("build.sdk_int")) == ("15", 35)
    assert rep.value("prop.ro.build.version.release_or_codename") == "Baklava"
    assert evaluate(rep) == []


def test_empty_release_or_codename_is_tolerated_below_sdk_30():
    row = _row(PREVIEW)
    row["ro.build.fingerprint"] = row["ro.build.fingerprint"].replace(":Baklava/", ":Q/")
    row["ro.build.version.sdk"] = "28"
    row["ro.build.version.release_or_codename"] = ""
    rep = row_to_report(row)
    assert rep.signal("prop.ro.build.version.release_or_codename").status == "absent"
    assert "fingerprint_incoherent" not in dict(evaluate(rep))


def test_preview_row_without_the_column_is_tolerated():
    rep = row_to_report(_row(PREVIEW))
    assert rep.signal("prop.ro.build.version.release_or_codename") is None
    assert evaluate(rep) == []


# --- ruling J: a read release_or_codename that yields no usable string fires; a missing key is tolerated -----

ROC = "prop.ro.build.version.release_or_codename"


def _codename_report(stock_universal, signal):
    rep = _s1(stock_universal, "Baklava")
    data = copy.deepcopy(rep.raw)
    data["signals"].pop(ROC, None)
    if signal is not None:
        data["signals"][ROC] = signal
    return parse_report(data)


@pytest.mark.parametrize("signal", [
    {"status": "error", "error": "read failed", "source": "native"},
    {"status": "absent", "source": "native"},
])
def test_codename_with_unusable_release_or_codename_fires(stock_universal, signal):
    found = dict(evaluate(_codename_report(stock_universal, signal)))
    assert found["fingerprint_incoherent"] == {"release_or_codename": {
        "fingerprint": "Baklava", "prop": None, "reason": "codename without release_or_codename"}}


def test_codename_with_missing_release_or_codename_key_is_tolerated(stock_universal):
    assert "fingerprint_incoherent" not in dict(evaluate(_codename_report(stock_universal, None)))


def test_codename_with_matching_release_or_codename_has_no_roc_finding(stock_universal):
    found = dict(evaluate(_codename_report(stock_universal, _present("Baklava"))))
    assert "fingerprint_incoherent" not in found


# --- ruling K: the device-prop exemption needs both props equal to the claimed device ----------------------

def _pixel_over_stock_avd(stock_universal, *props):
    """S1-style spoof: a Pixel identity (brand google, as the AVD) over the stock AVD, device props set to the
    claimed device for the named props only."""
    data = copy.deepcopy(stock_universal.raw)
    avd_fp = stock_universal.value("prop.ro.vendor.build.fingerprint")
    brand, rest = avd_fp.split("/", 1)
    fp = f"{brand}/tokay/tokay:{avd_fp.split(':', 1)[1]}"
    for key in ("build.fingerprint", "prop.ro.build.fingerprint"):
        data["signals"][key] = _present(fp)
    data["signals"]["build.device"] = _present("tokay")
    for prop in props:
        data["signals"][f"prop.ro.product.{prop}.device"] = _present("tokay")
    return parse_report(data)


def test_one_rewritten_device_prop_does_not_silence_identity_mismatch(stock_universal):
    for prop in ("vendor", "odm"):
        codes = {c for c, _ in evaluate(_pixel_over_stock_avd(stock_universal, prop))}
        assert "partition_identity_mismatch" in codes, prop


def test_both_rewritten_device_props_are_a_known_gap(stock_universal):
    # Known gap (docs/notes/partition-rule-firmware-study.md): the vendor fingerprints still name the AVD, but
    # the brand matches and both props carry the claimed device, so the exemption applies.
    codes = {c for c, _ in evaluate(_pixel_over_stock_avd(stock_universal, "vendor", "odm"))}
    assert "partition_identity_mismatch" not in codes


def test_lenovo_row_without_vendor_fingerprints_is_silent():
    rows = [r for r in load_rows() if r["ro.product.brand"].lower() in ("motorola", "lenovo")
            and not any(r.get(f"ro.{p}.build.fingerprint") for p in ("vendor", "odm", "vendor_dlkm"))]
    assert rows
    for row in rows:
        rep = row_to_report(row)
        assert rep.value("prop.ro.product.vendor.device") and rep.value("prop.ro.product.odm.device")
        assert evaluate(rep) == []


def test_vendor_older_than_system_is_normal():
    # GRF: the vendor image is frozen at an older release; same device
    data = fixture("real-pixel-synthetic")
    data["signals"]["prop.ro.vendor.build.fingerprint"] = _present(
        "google/tokay/tokay:14/AP1A.240305.019/11463000:user/release-keys")
    assert evaluate(parse_report(data)) == []


def test_sony_brand_comparison_is_case_insensitive():
    row = _row(SONY)
    for part in ("vendor", "odm", "vendor_dlkm"):
        key = f"ro.{part}.build.fingerprint"
        if row.get(key):
            row[key] = row[key].replace("Sony/", "sony/", 1)
    rep = row_to_report(row)
    assert rep.value("prop.ro.vendor.build.fingerprint").startswith("sony/pdx267/")
    assert evaluate(rep) == []
