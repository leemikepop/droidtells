"""Evaluate partition-coherence rule candidates on genuine firmware rows, the committed real-device and AVD
reports, stock AVD image values, and synthetic resetprop spoof scenarios.
Usage: python -I tools/firmware/evaluate.py [--repo DIR] [--data-dir DIR] [--out-dir DIR]
  --repo      droidtells checkout whose results/*/report.json are evaluated (default: this checkout)
  --data-dir  holds genuine_devices.json and avd_vendor_props.txt (default: <repo>/data/firmware)
  --out-dir   receives eval_genuine.csv, eval_spoof.csv, eval_summary.txt (default: ./firmware-work/data)"""
import argparse, copy, csv, glob, json, os, re, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DATA_DIR = os.path.join(REPO, "data", "firmware")
OUT_DIR = os.path.join("firmware-work", "data")


def configure(repo=None, data_dir=None, out_dir=None):
    """Set the module's input and output locations (used by main() and by the other tools)."""
    global REPO, DATA_DIR, OUT_DIR
    if repo:
        REPO = os.path.abspath(repo)
        DATA_DIR = os.path.join(REPO, "data", "firmware")
    if data_dir:
        DATA_DIR = os.path.abspath(data_dir)
    if out_dir:
        OUT_DIR = os.path.abspath(out_dir)
    os.makedirs(OUT_DIR, exist_ok=True)


def add_args(parser):
    parser.add_argument("--repo", help="droidtells checkout (default: this one)")
    parser.add_argument("--data-dir", help="dataset directory (default: <repo>/data/firmware)")
    parser.add_argument("--out-dir", help="output directory (default: ./firmware-work/data)")
    return parser

_FP = re.compile(r"^([^/]+)/([^/]+)/([^:]+):([^/]+)/([^/]+)/([^:]+):([^/]+)/(.+)$")
_KEYS = ("brand", "product", "device", "release", "id", "incremental", "type", "tags")


def pfp(fp):
    m = _FP.match(fp) if isinstance(fp, str) else None
    return dict(zip(_KEYS, m.groups())) if m else None


SYSTEM_SIDE = ("system", "system_ext", "product")
VENDOR_SIDE = ("vendor", "odm", "vendor_dlkm", "odm_dlkm")
COLLECTED_NOW = ("system", "vendor", "odm", "product")
ALL_READABLE = ("system", "system_ext", "product", "system_dlkm", "vendor", "odm", "vendor_dlkm", "odm_dlkm")
CODENAMES = {"Q": 29, "R": 30, "S": 31, "Sv2": 32, "Tiramisu": 33, "UpsideDownCake": 34, "VanillaIceCream": 35,
             "Baklava": 36, "CinnamonBun": 37}


def api_of_release(rel):
    """Lowest SDK level a release string can denote ("12" -> 31; 12L also reports "12")."""
    if rel is None:
        return None
    if rel in CODENAMES:
        return CODENAMES[rel]
    m = re.match(r"^(\d+)", rel)
    if not m:
        return None
    n = int(m.group(1))
    table = {9: 28, 10: 29, 11: 30, 12: 31, 13: 33, 14: 34, 15: 35, 16: 36, 17: 37, 18: 38}
    return table.get(n)


def to_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def sdk_of_vendor_api(v):
    """Board / vendor API levels: SDK-style (<=34) or YYYYMM (202404 = 35, 202504 = 36 ...)."""
    if v is None:
        return None
    if v < 1000:
        return v
    return 35 + (v // 100 - 2024)


def fps(P, parts):
    out = {}
    for p in parts:
        v = P.get(f"ro.{p}.build.fingerprint")
        if v:
            out[p] = pfp(v)
    return out


def norm(s):
    return (s or "").lower()


# ---------------- rule candidates ----------------

def rule_v1(P):
    """Current rule: brand+device of system/vendor/odm/product vs build fingerprint."""
    A = pfp(P.get("fp"))
    if not A:
        return []
    bad = [p for p, f in fps(P, COLLECTED_NOW).items() if f and (f["brand"] != A["brand"] or f["device"] != A["device"])]
    return ["partition_fingerprint_mismatch"] if bad else []


def check_vendor_identity(P, parts=VENDOR_SIDE, mode="any"):
    A = pfp(P.get("fp"))
    if not A:
        return None
    present = {p: f for p, f in fps(P, parts).items() if f}
    if not present:
        return None
    mism = [p for p, f in present.items() if norm(f["device"]) != norm(A["device"])]
    if mode == "any":
        return mism or None
    return mism if len(mism) == len(present) else None


def check_system_build(P, parts=SYSTEM_SIDE, with_incremental=False):
    A = pfp(P.get("fp"))
    if not A:
        return None
    bad = []
    for p, f in fps(P, parts).items():
        if not f:
            continue
        if f["release"] != A["release"] or f["id"] != A["id"] or (with_incremental and f["incremental"] != A["incremental"]):
            bad.append(p)
    return bad or None


def vendor_floor(P):
    """Lowest SDK level a genuine vendor build may carry: the board (SoC freeze) level when declared,
    else the device's launch level. None when nothing is known."""
    cands = []
    for k in ("ro.board.first_api_level", "ro.board.api_level"):
        v = sdk_of_vendor_api(to_int(P.get(k)))
        if v:
            cands.append(v)
    fal = to_int(P.get("ro.product.first_api_level"))
    if fal:
        cands.append(fal)
    return min(cands) if cands else None


def check_vendor_release(P, parts=VENDOR_SIDE):
    """vendor-side release newer than the running SDK, or older than the floor above."""
    sdk = to_int(P.get("sdk"))
    floor = vendor_floor(P)
    newer, older = [], []
    for p, f in fps(P, parts).items():
        if not f:
            continue
        r = api_of_release(f["release"])
        if r is None:
            continue
        if sdk is not None and r > sdk:
            newer.append(p)
        if floor is not None and r < floor - 1:  # 1 level of slack: "12" may be 31 or 32
            older.append(p)
    return newer or None, older or None


def check_release_sdk(P):
    A = pfp(P.get("fp"))
    sdk = to_int(P.get("sdk"))
    if not A or sdk is None:
        return None
    r = api_of_release(A["release"])
    if r is None:
        return None
    # "12" covers 31 and 32; a codename (preview/beta) build still reports the previous SDK_INT
    preview = not A["release"][:1].isdigit()
    ok = (r == sdk) or (A["release"].startswith("12") and sdk in (31, 32)) or (preview and sdk == r - 1)
    return None if ok else {"release": A["release"], "sdk": sdk}


def check_intra_partition(P, parts=ALL_READABLE):
    """A partition fingerprint must agree with the same partition's own split props."""
    bad = {}
    for p, f in fps(P, parts).items():
        if not f:
            continue
        diffs = []
        for fld, key in (("id", f"ro.{p}.build.id"), ("release", f"ro.{p}.build.version.release"),
                         ("incremental", f"ro.{p}.build.version.incremental")):
            v = P.get(key)
            if v and v != f[fld]:
                diffs.append(fld)
        dv = P.get(f"ro.product.{p}.device")
        if p in VENDOR_SIDE and dv and norm(dv) != norm(f["device"]):
            diffs.append("device")
        if diffs:
            bad[p] = diffs
    return bad or None


def check_vendor_api_derivation(P):
    """ro.vendor.api_level is computed by init as min(board level, vendor-API of first_api_level)."""
    va = to_int(P.get("ro.vendor.api_level"))
    fal = to_int(P.get("ro.product.first_api_level"))
    if va is None or fal is None:
        return None
    if sdk_of_vendor_api(va) > fal:
        return {"ro.vendor.api_level": va, "ro.product.first_api_level": fal}
    return None


AOSP_ID = re.compile(r"^[A-Z][A-Z0-9]{3}\.\d{6}\.\d{3}(\.[A-Z0-9]+)?$")


def aosp_id(x):
    return bool(x) and all(AOSP_ID.match(part) for part in x.split("-"))


def check_identity_anchor(P):
    """fp.device must appear among the vendor-side device tokens (fingerprints of vendor, odm, vendor_dlkm and
    ro.product.{vendor,odm}.device). odm_dlkm / system_dlkm are excluded: shared images on genuine devices."""
    A = pfp(P.get("fp"))
    if not A:
        return None
    toks = {}
    for p in ("vendor", "odm", "vendor_dlkm"):
        f = pfp(P.get(f"ro.{p}.build.fingerprint"))
        if f:
            toks[f"fp:{p}"] = f["device"]
    for p in ("vendor", "odm"):
        v = P.get(f"ro.product.{p}.device")
        if v:
            toks[f"prop:{p}"] = v
    if not toks:
        return None
    if norm(A["device"]) in {norm(v) for v in toks.values()}:
        return None
    return toks


def check_identity_anchor3(P):
    """A3: the claimed device must be carried by the vendor side: either some vendor-side fingerprint
    (vendor, odm, vendor_dlkm) has fp.device, or ro.product.{vendor,odm}.device equals fp.device AND every
    vendor-side fingerprint has the claimed brand (Sony: model-code device, codename fingerprints)."""
    A = pfp(P.get("fp"))
    if not A:
        return None
    vf = {p: pfp(P.get(f"ro.{p}.build.fingerprint")) for p in ("vendor", "odm", "vendor_dlkm")}
    vf = {p: f for p, f in vf.items() if f}
    props = {p: P.get(f"ro.product.{p}.device") for p in ("vendor", "odm") if P.get(f"ro.product.{p}.device")}
    if not vf and not props:
        return None
    d = norm(A["device"])
    if any(norm(f["device"]) == d for f in vf.values()):
        return None
    if any(norm(v) == d for v in props.values()) and all(norm(f["brand"]) == norm(A["brand"]) for f in vf.values()):
        return None
    if not vf:  # only props present and none matches
        return props
    return {p: f["brand"] + "/" + f["device"] for p, f in vf.items()}


def check_identity_anchor4(P):
    """A4: every vendor-side fingerprint (vendor, odm, vendor_dlkm) must either carry fp.device, or carry the
    claimed brand while ro.product.{vendor,odm}.device equals fp.device (Sony)."""
    A = pfp(P.get("fp"))
    if not A:
        return None
    d, b = norm(A["device"]), norm(A["brand"])
    props_ok = any(norm(P.get(f"ro.product.{p}.device")) == d for p in ("vendor", "odm"))
    bad = {}
    for p in ("vendor", "odm", "vendor_dlkm"):
        f = pfp(P.get(f"ro.{p}.build.fingerprint"))
        if not f:
            continue
        if norm(f["device"]) == d:
            continue
        if props_ok and norm(f["brand"]) == b:
            continue
        bad[p] = f["brand"] + "/" + f["device"]
    return bad or None


def check_system_build2(P, parts=SYSTEM_SIDE):
    """system-side partitions are built with the framework: same release, and same build id when the
    fingerprint's id is an AOSP-format build id (Sony puts its own software version there)."""
    A = pfp(P.get("fp"))
    if not A:
        return None
    bad = {}
    for p, f in fps(P, parts).items():
        if not f:
            continue
        if f["release"] != A["release"]:
            bad[p] = "release"
        elif aosp_id(A["id"]) and f["id"] != A["id"]:
            bad[p] = "id"
    return bad or None


def check_system_build3(P, parts=SYSTEM_SIDE):
    """B3: same release; and the build id must agree with the fingerprint either in the partition fingerprint
    or in the partition's own ro.<p>.build.id (Sony keeps AOSP ids in partition fingerprints but rewrites every
    ro.*.build.id to its software version)."""
    A = pfp(P.get("fp"))
    if not A:
        return None
    bad = {}
    for p, f in fps(P, parts).items():
        if not f:
            continue
        if f["release"] != A["release"]:
            bad[p] = "release"
        elif f["id"] != A["id"] and P.get(f"ro.{p}.build.id") != A["id"]:
            bad[p] = "id"
    return bad or None


def check_split_ids(P, parts=SYSTEM_SIDE):
    """D2: a system-side partition's own ro.<p>.build.id / version.release must match the build fingerprint."""
    A = pfp(P.get("fp"))
    if not A:
        return None
    bad = {}
    for p in parts:
        i = P.get(f"ro.{p}.build.id")
        r = P.get(f"ro.{p}.build.version.release")
        if i and i != A["id"]:
            bad[p] = f"id {i}"
        if r and r != A["release"]:
            bad[p] = f"release {r}"
    return bad or None


def check_split_ids3(P, parts=SYSTEM_SIDE):
    """D3: when the fingerprint carries an AOSP-format build id, every system-side ro.<p>.build.id must equal it."""
    A = pfp(P.get("fp"))
    if not A or not aosp_id(A["id"]):
        return None
    bad = {p: P.get(f"ro.{p}.build.id") for p in parts if P.get(f"ro.{p}.build.id") and P.get(f"ro.{p}.build.id") != A["id"]}
    return bad or None


def check_vendor_newer_than_claim(P):
    """No vendor-side build may be newer than the release the fingerprint claims."""
    A = pfp(P.get("fp"))
    if not A:
        return None
    claim = api_of_release(A["release"])
    if claim is None:
        return None
    bad = {}
    for p in ("vendor", "odm", "vendor_dlkm", "odm_dlkm", "system_dlkm"):
        f = pfp(P.get(f"ro.{p}.build.fingerprint"))
        r = api_of_release(f["release"]) if f else None
        if r is not None and r > claim:
            bad[p] = f["release"]
    r = api_of_release(P.get("ro.vendor.build.version.release"))
    if r is not None and r > claim:
        bad["ro.vendor.build.version.release"] = P.get("ro.vendor.build.version.release")
    return bad or None


def check_uniform_foreign(P):
    vals = [P.get(f"ro.{p}.build.fingerprint") for p in ALL_READABLE if P.get(f"ro.{p}.build.fingerprint")]
    if len(vals) >= 3 and len(set(vals)) == 1 and vals[0] != P.get("fp"):
        return True
    return None


CANDIDATES = {
    "A_vendor_odm_device_any": lambda P: ["x"] if check_vendor_identity(P, ("vendor", "odm")) else [],
    "A2_identity_anchor": lambda P: ["x"] if check_identity_anchor(P) else [],
    "A3_identity_anchor": lambda P: ["partition_identity_mismatch"] if check_identity_anchor3(P) else [],
    "A4_identity_anchor_all": lambda P: ["x"] if check_identity_anchor4(P) else [],
    "B_strict_release_and_id": lambda P: ["x"] if check_system_build(P, SYSTEM_SIDE) else [],
    "B2_system_build": lambda P: ["partition_build_mismatch"] if check_system_build2(P) else [],
    "B2_collected_now_only": lambda P: ["x"] if check_system_build2(P, ("system", "product")) else [],
    "B3_system_build": lambda P: ["partition_build_mismatch"] if check_system_build3(P) else [],
    "D2_system_split_ids": lambda P: ["x"] if check_split_ids(P) else [],
    "D3_system_split_ids_aosp": lambda P: ["partition_props_incoherent"] if check_split_ids3(P) else [],
    "C2_vendor_newer_than_claim": lambda P: ["vendor_build_newer_than_system"] if check_vendor_newer_than_claim(P) else [],
    "C_vendor_below_floor": lambda P: ["x"] if check_vendor_release(P)[1] else [],
    "D_intra_partition": lambda P: ["x"] if check_intra_partition(P) else [],
    "E_release_vs_sdk": lambda P: ["release_sdk_mismatch"] if check_release_sdk(P) else [],
    "F_vendor_api_derivation": lambda P: ["x"] if check_vendor_api_derivation(P) else [],
    "G_uniform_foreign": lambda P: ["x"] if check_uniform_foreign(P) else [],
}

PROPOSED = ["A3_identity_anchor", "B2_system_build", "C2_vendor_newer_than_claim", "D3_system_split_ids_aosp", "E_release_vs_sdk"]
WEIGHTS = {"partition_props_incoherent": 1.5, "partition_identity_mismatch": 1.5, "partition_build_mismatch": 2.0, "vendor_build_newer_than_system": 1.5,
           "release_sdk_mismatch": 2.5}


# ---------------- inputs ----------------

def genuine_rows():
    rows = json.load(open(os.path.join(DATA_DIR, "genuine_devices.json"), encoding="utf-8"))
    out = []
    for r in rows:
        P = {k: v for k, v in r.items() if k.startswith("ro.") and v and not k.startswith("ro.bootimage")
             and not k.startswith("ro.product.bootimage")}
        # app-unreadable odm split props (vendor_default_prop) are dropped
        for k in list(P):
            if re.match(r"^ro\.odm\.build\.(id|version\.release|version\.sdk|tags|type)$", k):
                del P[k]
        P["fp"] = r["ro.build.fingerprint"]
        P["sdk"] = r["ro.build.version.sdk"]
        out.append((r["id"], r["oem_group"], P))
    return out


def report_rows():
    out = []
    if not REPO:
        return out
    for f in sorted(glob.glob(os.path.join(REPO, "results", "*", "report.json"))):
        rep = json.load(open(f, encoding="utf-8"))
        s = rep["signals"]
        P = {}
        for k, v in s.items():
            if k.startswith("prop.") and v.get("status") == "present":
                P[k[5:]] = v["value"]
        P["fp"] = s["build.fingerprint"]["value"]
        P["sdk"] = s["build.sdk_int"]["value"]
        out.append((os.path.basename(os.path.dirname(f)), P))
    return out


def observed_real():
    """Values read over adb on the maintainer's phones (docs/notes/real-device-observations.md + task brief)."""
    x = {"fp": "Xiaomi/cupid_global/cupid:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys", "sdk": 35,
         "ro.system.build.fingerprint": "qti/missi/missi:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys",
         "ro.system_ext.build.fingerprint": "qti/missi/missi:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys",
         "ro.product.build.fingerprint": "Xiaomi/cupid/missi:15/AQ3A.250226.002/OS3.0.3.0.VLCTWXM:user/release-keys",
         "ro.vendor.build.fingerprint": "Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/OS3.0.3.0.VLCTWXM:user/release-keys",
         "ro.odm.build.fingerprint": "Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/OS3.0.3.0.VLCTWXM:user/release-keys",
         "ro.vendor_dlkm.build.fingerprint": "Xiaomi/cupid_global/cupid:12/SKQ1.230401.001/OS3.0.3.0.VLCTWXM:user/release-keys",
         "ro.board.api_level": "31", "ro.board.first_api_level": "31", "ro.vendor.api_level": "31",
         "ro.product.first_api_level": "31"}
    p = {"fp": "google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys", "sdk": 37,
         "ro.system.build.fingerprint": "google/generic_system_google/generic:17/CP3A.261005.002.A1/16269273:user/release-keys",
         "ro.system_ext.build.fingerprint": "google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys",
         "ro.product.build.fingerprint": "google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys",
         "ro.vendor.build.fingerprint": "google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys",
         "ro.odm.build.fingerprint": "google/panther/panther:17/CP3A.261005.002.A1/16269273:user/release-keys",
         "ro.product.first_api_level": "32", "ro.vendor.api_level": "33"}
    return [("observed:xiaomi12-hyperos-a15 (adb, baseline-real)", x),
            ("observed:pixel7-a17 (adb, real-rooted; first_api_level lowered by a module)", p)]


def avd_images():
    """Stock AVD values: vendor-side props grepped from the SDK vendor.img; system side assumed equal (one build)."""
    out = []
    path = os.path.join(DATA_DIR, "avd_vendor_props.txt")
    cur, P = None, None
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith("==="):
            if cur:
                out.append((cur, P))
            cur, P = "stock-image:" + line[4:], {}
            continue
        k, v = line.split("=", 1)
        P[k] = v
    if cur:
        out.append((cur, P))
    res = []
    for name, P in out:
        fp = P["ro.vendor.build.fingerprint"]
        A = pfp(fp)
        Q = dict(P)
        Q.update({"fp": fp, "sdk": str(api_of_release(A["release"])),
                  "ro.system.build.fingerprint": fp, "ro.system_ext.build.fingerprint": fp,
                  "ro.product.build.fingerprint": fp,
                  "ro.product.brand": A["brand"], "ro.product.device": A["device"], "ro.product.name": A["product"],
                  "ro.build.id": A["id"], "ro.build.version.incremental": A["incremental"],
                  "ro.build.version.release": A["release"]})
        res.append((name, Q))
    return res


def avd_base():
    """API 36.0 google_apis_playstore x86_64 (the lab's canonical image)."""
    fp = "google/sdk_gphone64_x86_64/emu64xa:16/BE2A.250530.026.D1/13818094:user/release-keys"
    P = {"fp": fp, "sdk": "36", "ro.build.fingerprint": fp}
    for p in ("system", "system_ext", "product", "vendor", "odm", "vendor_dlkm"):
        P[f"ro.{p}.build.fingerprint"] = fp
        P[f"ro.{p}.build.id"] = "BE2A.250530.026.D1"
        P[f"ro.{p}.build.version.release"] = "16"
        P[f"ro.{p}.build.version.incremental"] = "13818094"
    del P["ro.odm.build.id"], P["ro.odm.build.version.release"]  # app-unreadable on odm
    for p, dev in (("system", "generic"), ("system_ext", "emu64xa"), ("product", "emu64xa"), ("vendor", "emu64xa"),
                   ("odm", "emu64xa")):
        P[f"ro.product.{p}.device"] = dev
        P[f"ro.product.{p}.brand"] = "google"
    P.update({"ro.product.brand": "google", "ro.product.device": "emu64xa", "ro.product.name": "sdk_gphone64_x86_64",
              "ro.product.model": "sdk_gphone64_x86_64", "ro.product.manufacturer": "Google",
              "ro.build.id": "BE2A.250530.026.D1", "ro.build.version.incremental": "13818094",
              "ro.build.version.release": "16", "ro.board.api_level": "202504", "ro.product.first_api_level": "36",
              "ro.vendor.api_level": "202504"})
    return P


# ---------------- spoof scenarios ----------------

ID_KEYS = ["ro.product.brand", "ro.product.device", "ro.product.name", "ro.product.model", "ro.product.manufacturer"]
BUILD_KEYS = ["ro.build.id", "ro.build.version.incremental", "ro.build.version.release", "ro.build.type", "ro.build.tags"]


def apply(base, T, keys):
    P = copy.deepcopy(base)
    for k in keys:
        if k == "fp":
            P["fp"] = T["fp"]
            P["ro.build.fingerprint"] = T["fp"]
        elif T.get(k):
            P[k] = T[k]
    return P


def scenario_keys(T):
    part_prod = [k for k in T if re.match(r"^ro\.product\.(system|system_ext|product|vendor|odm|vendor_dlkm|odm_dlkm)\.", k)]
    fp4 = [f"ro.{p}.build.fingerprint" for p in COLLECTED_NOW]
    fpall = [f"ro.{p}.build.fingerprint" for p in ALL_READABLE]
    split = [k for k in T if re.match(r"^ro\.(system|system_ext|product|vendor|odm|vendor_dlkm|odm_dlkm|system_dlkm)\.build\.", k)]
    api = ["ro.board.api_level", "ro.board.first_api_level", "ro.product.first_api_level", "ro.vendor.api_level"]
    s1 = ["fp"] + ID_KEYS
    s2 = s1 + BUILD_KEYS
    s3 = s2 + part_prod
    s4 = s3 + fp4
    s5 = s3 + fpall
    s6 = s5 + split + api
    return {
        "S1 fp+ro.product.*": s1,
        "S2 S1+ro.build.{id,incremental,release}": s2,
        "S3 S2+ro.product.<part>.*": s3,
        "S4 S3+4 collected partition fps": s4,
        "S4v S3+vendor fp only (odm/others left)": s3 + ["ro.vendor.build.fingerprint"],
        "S5 S3+all partition fps": s5,
        "S5a S5+first_api_level only": s5 + ["ro.product.first_api_level"],
        "S6 full readable set": s6,
    }


def run_rules(P):
    res = {}
    for name, fn in CANDIDATES.items():
        res[name] = fn(P)
    res["v1_current"] = rule_v1(P)
    return res


def main():
    out_lines = []
    gen = genuine_rows()
    # ---- genuine ----
    fp_counts = Counter()
    fp_rows = defaultdict(list)
    with open(os.path.join(OUT_DIR, "eval_genuine.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        names = ["v1_current"] + list(CANDIDATES)
        w.writerow(["id", "oem_group"] + names)
        for gid, oem, P in gen:
            r = run_rules(P)
            w.writerow([gid, oem] + ["1" if r[n] else "" for n in names])
            for n in names:
                if r[n]:
                    fp_counts[n] += 1
                    fp_rows[n].append(gid)
    out_lines.append(f"GENUINE FIRMWARE ROWS: {len(gen)}")
    union = [gid for gid, _, P in gen if any(run_rules(P)[n] for n in PROPOSED)]
    out_lines.append(f"  PROPOSED SET {PROPOSED} fires on {len(union)} genuine rows {union}")
    for n in ["v1_current"] + list(CANDIDATES):
        out_lines.append(f"  {n:40s} fires on {fp_counts[n]:3d}  {', '.join(x.split('@')[0] for x in fp_rows[n][:12])}")
    # ---- real reports + observed ----
    out_lines.append("\nCOMMITTED REPORTS AND OBSERVED VALUES")
    for name, P in report_rows() + observed_real() + [(n, P) for n, P in avd_images()] + [("synthetic AVD API36 base", avd_base())]:
        r = run_rules(P)
        fired = [n for n, v in r.items() if v]
        out_lines.append(f"  {name[:75]:75s} -> {fired}")
    # ---- spoofs ----
    targets = [(gid, P) for gid, _, P in gen] + [(n, P) for n, P in observed_real()]
    bases = [("api36.0-canonical", avd_base())]
    for n, Q in avd_images():
        if "android-36/" in n:
            continue
        B = dict(Q)
        A = pfp(B["fp"])
        for p in ("system", "system_ext", "product", "vendor", "vendor_dlkm"):
            B.setdefault(f"ro.{p}.build.id", A["id"])
            B.setdefault(f"ro.{p}.build.version.release", A["release"])
        B["ro.system_ext.build.fingerprint"] = B["fp"]
        B["ro.vendor.api_level"] = str(min(int(B.get("ro.board.api_level", "99999999")),
                                           int(B["ro.product.first_api_level"]) if int(B["ro.product.first_api_level"]) < 35
                                           else 202404 + (int(B["ro.product.first_api_level"]) - 35) * 100))
        bases.append((n.replace("stock-image:", ""), B))
    names = ["v1_current"] + list(CANDIDATES)
    det = defaultdict(Counter)
    det_combo = defaultdict(Counter)
    tot = defaultdict(Counter)
    bc_score = defaultdict(list)
    misses = defaultdict(list)
    det_now = defaultdict(Counter)
    det_v1 = defaultdict(Counter)
    maint = []
    CURRENT = {"fp", "sdk", "ro.build.fingerprint", "ro.system.build.fingerprint", "ro.vendor.build.fingerprint",
               "ro.odm.build.fingerprint", "ro.product.build.fingerprint", "ro.product.first_api_level"}
    with open(os.path.join(OUT_DIR, "eval_spoof.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["avd_base", "target", "scenario"] + names + ["proposed_codes", "proposed_build_coherence_subtotal"])
        for bname, base in bases:
            canon = bname.startswith("api36.0")
            for tid, T in targets:
                for sname, keys in scenario_keys(T).items():
                    P = apply(base, T, keys)
                    r = run_rules(P)
                    tot[sname][bname] += 1
                    codes = set()
                    for n in names:
                        if r[n] and canon:
                            det[sname][n] += 1
                    for n in PROPOSED:
                        codes.update(r[n])
                    rn = run_rules({k: v for k, v in P.items() if k in CURRENT})
                    if any(rn[n] for n in PROPOSED):
                        det_now[sname][bname] += 1
                    if r["v1_current"]:
                        det_v1[sname][bname] += 1
                    if canon and tid.startswith("observed:"):
                        maint.append(f"  {tid.split(' (')[0]:32s} {sname:42s} -> {sorted(codes)} "
                                     f"(current props only: {sorted(set(c for n in PROPOSED for c in rn[n]))})")
                    if codes:
                        det_combo[sname][bname] += 1
                    elif canon:
                        misses[sname].append(tid.split("@")[0])
                    sub = min(4.0, sum(WEIGHTS[c] for c in codes))
                    if canon:
                        bc_score[sname].append(sub)
                    w.writerow([bname, tid, sname] + ["1" if r[n] else "" for n in names] + [";".join(sorted(codes)), sub])
    out_lines.append(f"\nSPOOF SCENARIOS: {len(targets)} targets (every genuine row + 2 observed phones) x {len(bases)} AVD bases "
                     f"({', '.join(b for b, _ in bases)})")
    for s_ in tot:
        allb = sum(det_combo[s_].values()), sum(tot[s_].values())
        c36 = det_combo[s_]["api36.0-canonical"], tot[s_]["api36.0-canonical"]
        sc = sorted(bc_score[s_])
        out_lines.append(f"  {s_}: proposed set detects API36 {c36[0]}/{c36[1]}, all bases {allb[0]}/{allb[1]}; "
                         f"API36 build_coherence subtotal min/median {sc[0]}/{sc[len(sc)//2]}")
        out_lines.append(f"     with currently collected props only: API36 {det_now[s_]['api36.0-canonical']}/{c36[1]}, "
                         f"all bases {sum(det_now[s_].values())}/{allb[1]}; v1 rule: all bases {sum(det_v1[s_].values())}/{allb[1]}")
        out_lines.append("     API36 per rule: " + ", ".join(f"{n}={det[s_][n]}" for n in names))
        if misses[s_]:
            out_lines.append("     API36 misses: " + ", ".join(misses[s_][:40]))
    out_lines.append("\nMAINTAINER PHONES AS SPOOF TARGETS (API 36.0 AVD)")
    out_lines += maint
    txt = "\n".join(out_lines)
    with open(os.path.join(OUT_DIR, "eval_summary.txt"), "w", encoding="utf-8") as f:
        f.write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    configure(**{k: v for k, v in vars(add_args(argparse.ArgumentParser()).parse_args()).items()})
    main()
