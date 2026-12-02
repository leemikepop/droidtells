from droidtells_score.fingerprint import parse_fingerprint


def test_parse_full():
    assert parse_fingerprint("google/tokay/tokay:16/BP2A.250605.031/13578943:user/release-keys")["tags"] == "release-keys"


def test_parse_rejects_missing_tags():
    assert parse_fingerprint("google/tokay/tokay:16/BP2A/1357:user") is None


def test_parse_tags_with_comma():
    assert parse_fingerprint("a/b/c:16/X/1:userdebug/dev-keys,test-keys")["tags"] == "dev-keys,test-keys"
