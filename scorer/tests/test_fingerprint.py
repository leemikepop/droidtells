import pytest

from droidtells_score.fingerprint import is_aosp_build_id, parse_fingerprint, release_api_levels


def test_parse_full():
    assert parse_fingerprint("google/tokay/tokay:16/BP2A.250605.031/13578943:user/release-keys")["tags"] == "release-keys"


def test_parse_rejects_missing_tags():
    assert parse_fingerprint("google/tokay/tokay:16/BP2A/1357:user") is None


def test_parse_tags_with_comma():
    assert parse_fingerprint("a/b/c:16/X/1:userdebug/dev-keys,test-keys")["tags"] == "dev-keys,test-keys"


@pytest.mark.parametrize("rel,api", [("12", {31, 32}), ("13", {33}), ("15", {35}), ("16", {36}), ("17", {37}),
                                     ("11", {30}), ("10", {29}), ("16.1", {36})])
def test_release_api_levels(rel, api):
    assert release_api_levels(rel) == frozenset(api)


@pytest.mark.parametrize("rel", ["Baklava", "", "8.1", "abc.1"])
def test_release_api_levels_unknown(rel):
    assert release_api_levels(rel) is None


@pytest.mark.parametrize("bid,ok", [("CP3A.261005.002.A1", True), ("AQ3A.250226.002", True), ("SKQ1.230401.001", True),
                                    ("73.0.A.2.53", False), ("FP6.QREL.16.95.0", False), ("V1UGS35H.38-11-5-2", False),
                                    ("U1TDS34-94-12-7", False)])
def test_is_aosp_build_id(bid, ok):
    assert is_aosp_build_id(bid) is ok


def test_aosp_build_id_with_two_parts():
    # Sony vendor ids join two AOSP ids; every part must be AOSP-format (tools/firmware/evaluate.py)
    assert is_aosp_build_id("BQ2A.251110.001-BP2A.250605.031.A3") is True
    assert is_aosp_build_id("AQ3A.250226.002-OS3") is False
