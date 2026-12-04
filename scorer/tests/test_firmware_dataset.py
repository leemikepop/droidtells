from firmware import load_rows, row_to_report


def test_dataset_shape():
    rows = load_rows()
    assert len(rows) == 96
    for r in rows:
        assert r["source_url"].startswith("https://")
        assert r["ro.build.fingerprint"]


def test_dataset_has_no_identifiers():
    banned = ("serial", "imei", "meid", "iccid", "imsi", "mac", "android_id")
    for r in load_rows():
        assert not [k for k in r if any(b in k.lower() for b in banned)]


def test_row_to_report_maps_identity():
    r = load_rows()[0]
    rep = row_to_report(r)
    assert rep.value("build.fingerprint") == r["ro.build.fingerprint"]
    assert rep.value("build.sdk_int") == int(r["ro.build.version.sdk"])
    vendor = r.get("ro.vendor.build.fingerprint")
    if vendor:
        assert rep.value("prop.ro.vendor.build.fingerprint") == vendor
    else:
        assert not rep.present("prop.ro.vendor.build.fingerprint")


def test_every_row_becomes_a_valid_report():
    for r in load_rows():
        rep = row_to_report(r)
        assert rep.value("build.release")
        assert rep.value("build.type") == "user"
        assert rep.value("build.tags") == "release-keys"
        assert not rep.present("prop.ro.build.version.release_or_codename")
        for name in ("ro.system.build.id", "ro.vendor.api_level"):
            assert rep.present("prop." + name) == bool(r.get(name))
