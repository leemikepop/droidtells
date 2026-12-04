"""Rules checking that build identity values agree with each other (design section 8.5).

The partition rules compare the build fingerprint (the claimed identity and build) with what the
partitions carry. Their rationale and their evaluation on 96 genuine firmware builds are in
docs/notes/partition-rule-firmware-study.md; tools/firmware/evaluate.py is the reference implementation.
"""

from __future__ import annotations

from ..fingerprint import CODENAMES, is_aosp_build_id, parse_fingerprint, release_api_levels
from ..report import Report

# parsed fingerprint field -> build.* signal
_FIELDS = {
    "brand": "build.brand",
    "product": "build.product",
    "device": "build.device",
    "release": "build.release",
    "id": "build.id",
    "incremental": "build.incremental",
    "type": "build.type",
    "tags": "build.tags",
}
_RELEASE_OR_CODENAME = "prop.ro.build.version.release_or_codename"
# System side: built with the framework, so it carries the claimed build (release, id) but often a shared
# device name (missi, qssi, generic_system_google ...).
_SYSTEM_SIDE = ("system", "system_ext", "product")
# Vendor side: carries the device identity; its build is often older than the system (GRF), never newer.
_IDENTITY_PARTS = ("vendor", "odm", "vendor_dlkm")  # odm_dlkm and system_dlkm are shared images on genuine devices
_IDENTITY_PROPS = ("ro.product.vendor.device", "ro.product.odm.device")
_VENDOR_RELEASE_PARTS = ("vendor", "odm", "vendor_dlkm", "odm_dlkm", "system_dlkm")
_VENDOR_RELEASE_PROP = "ro.vendor.build.version.release"
_SPLIT_IDS = tuple(f"ro.{p}.build.id" for p in _SYSTEM_SIDE)
_PARTITIONS = ("system", "system_ext", "product", "vendor", "odm", "vendor_dlkm", "odm_dlkm", "system_dlkm")

FAMILY = "build_coherence"
# Every signal this rule reads. A present value that is null or of the wrong type becomes a `malformed`
# Issue charged the family's malformed weight by the engine; the rule itself skips such values.
KEYS = (
    "build.fingerprint", *_FIELDS.values(), "build.sdk_int", "prop.ro.product.first_api_level",
    _RELEASE_OR_CODENAME,
    *(f"prop.ro.{part}.build.fingerprint" for part in _PARTITIONS),
    *(f"prop.{key}" for key in _IDENTITY_PROPS),
    *(f"prop.{key}" for key in _SPLIT_IDS),
    f"prop.{_VENDOR_RELEASE_PROP}",
)


def _str(report: Report, key: str) -> str | None:
    v = report.value(key)
    return v if isinstance(v, str) and v else None


def _int(report: Report, key: str) -> int | None:
    v = report.value(key)
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return None


def _is_codename(release: str) -> bool:
    """A known platform codename (exact, case-sensitive); any other non-numeric release is not one."""
    return release in CODENAMES


def _levels(release: str) -> frozenset[int] | None:
    """SDK levels a release denotes: numeric releases, and platform codenames (preview builds)."""
    if release in CODENAMES:
        return frozenset({CODENAMES[release]})
    return release_api_levels(release)


def _partition_fps(report: Report, parts: tuple[str, ...]) -> dict[str, tuple[str, dict[str, str]]]:
    """Present, parseable partition fingerprints: part -> (value, parsed)."""
    out = {}
    for part in parts:
        v = _str(report, f"prop.ro.{part}.build.fingerprint")
        p = parse_fingerprint(v) if v is not None else None
        if p is not None:
            out[part] = (v, p)
    return out


def _fingerprint_incoherent(report: Report, parsed: dict[str, str]) -> dict:
    diff = {}
    for field, key in _FIELDS.items():
        b = _str(report, key)
        if field == "release":
            release = parsed["release"]
            # A preview build puts a known codename in the fingerprint and the last stable release in
            # Build.VERSION.RELEASE; release_or_codename carries the codename then.
            if _is_codename(release):
                continue
            # Any other release must be one that maps to an SDK level; arbitrary text would otherwise
            # silence the release and SDK checks.
            if release_api_levels(release) is None:
                diff[field] = {"fingerprint": release, "build": b, "reason": "unrecognised release"}
                continue
        if b is not None and b != parsed[field]:
            diff[field] = {"fingerprint": parsed[field], "build": b}
    roc = _str(report, _RELEASE_OR_CODENAME)
    if roc is not None and roc != parsed["release"]:
        diff["release_or_codename"] = {"fingerprint": parsed["release"], "prop": roc}
    elif _is_codename(parsed["release"]) and _codename_unconfirmed(report):
        diff["release_or_codename"] = {"fingerprint": parsed["release"], "prop": None,
                                       "reason": "codename without release_or_codename"}
    return diff


def _codename_unconfirmed(report: Report) -> bool:
    """A preview build sets release_or_codename to its codename (SDK 30 and later). A collector that read the
    property (the key is in the report) and got no usable string (absent, error, or a value that is not a
    non-empty string) contradicts a codename fingerprint; a report without the key at all (an older
    collector) is tolerated."""
    if report.signal(_RELEASE_OR_CODENAME) is None:
        return False
    sdk = _int(report, "build.sdk_int")
    return sdk is not None and sdk >= 30 and _str(report, _RELEASE_OR_CODENAME) is None


def _identity_mismatch(report: Report, claimed: dict[str, str]) -> dict | None:
    """The claimed device must be carried by the vendor side: some vendor/odm/vendor_dlkm fingerprint has it,
    or BOTH ro.product.vendor.device and ro.product.odm.device are present and equal it and every such
    fingerprint has the claimed brand (Sony puts the model code in the device props and the codename in the
    fingerprints; some Motorola/Lenovo builds have no vendor-side fingerprint). One prop alone is not enough:
    rewriting a single prop would silence the rule."""
    vf = _partition_fps(report, _IDENTITY_PARTS)
    props = {key: v for key in _IDENTITY_PROPS if (v := _str(report, f"prop.{key}")) is not None}
    if not vf and not props:
        return None
    device, brand = claimed["device"].lower(), claimed["brand"].lower()
    if any(p["device"].lower() == device for _, p in vf.values()):
        return None
    if (len(props) == len(_IDENTITY_PROPS) and all(v.lower() == device for v in props.values())
            and all(p["brand"].lower() == brand for _, p in vf.values())):
        return None
    return {**{part: v for part, (v, _) in vf.items()}, **props}


def _build_mismatch(report: Report, claimed: dict[str, str]) -> dict | None:
    """System-side fingerprints carry the claimed release, and the claimed id when it is AOSP-format."""
    aosp = is_aosp_build_id(claimed["id"])
    bad = {part: v for part, (v, p) in _partition_fps(report, _SYSTEM_SIDE).items()
           if p["release"] != claimed["release"] or (aosp and p["id"] != claimed["id"])}
    return bad or None


def _vendor_newer(report: Report, claimed: dict[str, str]) -> dict | None:
    """No vendor-side build may be newer than the claimed release (older is normal)."""
    claim = _levels(claimed["release"])
    if claim is None:
        return None
    releases = {part: p["release"] for part, (_, p) in _partition_fps(report, _VENDOR_RELEASE_PARTS).items()}
    v = _str(report, f"prop.{_VENDOR_RELEASE_PROP}")
    if v is not None:
        releases[_VENDOR_RELEASE_PROP] = v
    bad = {src: r for src, r in releases.items() if (lv := _levels(r)) is not None and min(lv) > max(claim)}
    return bad or None


def _split_ids_incoherent(report: Report, claimed: dict[str, str]) -> dict | None:
    """With an AOSP-format claimed id, every present ro.{system,system_ext,product}.build.id equals it."""
    if not is_aosp_build_id(claimed["id"]):
        return None
    bad = {key: v for key in _SPLIT_IDS if (v := _str(report, f"prop.{key}")) is not None and v != claimed["id"]}
    return bad or None


def _release_sdk_mismatch(claimed: dict[str, str], sdk: int) -> bool:
    """The fingerprint's release must denote SDK_INT; a preview (codename) build reports the codename's level
    or, before the SDK is finalised, the previous one."""
    release = claimed["release"]
    levels = _levels(release)
    if levels is None:
        return False
    if _is_codename(release):
        levels = levels | {lv - 1 for lv in levels}
    return sdk not in levels


def evaluate(report: Report) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    fp = _str(report, "build.fingerprint")
    parsed = None
    if fp is not None:
        parsed = parse_fingerprint(fp)
        if parsed is None:
            out.append(("fingerprint_unparseable", {"fingerprint": fp}))
        else:
            diff = _fingerprint_incoherent(report, parsed)
            if diff:
                out.append(("fingerprint_incoherent", diff))

    first = _str(report, "prop.ro.product.first_api_level")
    sdk = _int(report, "build.sdk_int")
    if first is not None and sdk is not None:
        try:
            first_i = int(first.strip())
        except ValueError:
            first_i = None
        if first_i is not None and first_i > sdk:
            out.append(("first_api_after_sdk", {"first_api_level": first_i, "sdk_int": sdk}))

    if parsed is None:
        return out
    if (bad := _identity_mismatch(report, parsed)) is not None:
        out.append(("partition_identity_mismatch", {"build.fingerprint": fp, "partitions": bad}))
    if (bad := _build_mismatch(report, parsed)) is not None:
        out.append(("partition_build_mismatch", {"build.fingerprint": fp, "partitions": bad}))
    if (bad := _vendor_newer(report, parsed)) is not None:
        out.append(("vendor_build_newer_than_system",
                    {"claimed_release": parsed["release"], "vendor_releases": bad}))
    if (bad := _split_ids_incoherent(report, parsed)) is not None:
        out.append(("partition_props_incoherent", {"claimed_id": parsed["id"], "split_ids": bad}))
    if sdk is not None and _release_sdk_mismatch(parsed, sdk):
        out.append(("release_sdk_mismatch", {"release": parsed["release"], "sdk_int": sdk}))
    return out
