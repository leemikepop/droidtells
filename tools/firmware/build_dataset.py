"""Turn fetched dump property files into one row per build, simulating init's property loading
(system/core/init/property_service.cpp: PropertyLoadBootDefaults + derived props).
Usage: python -I build_dataset.py [--work-dir DIR]
Input: DIR/data/manifest_all.json and the download cache DIR/downloads/cache.
Output: DIR/data/genuine_devices.{json,csv} (copy them to data/firmware/ to update the committed dataset)."""
import argparse, csv, fnmatch, json, os, re, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dl  # noqa: E402

PARTS = ["system", "system_ext", "product", "vendor", "odm", "vendor_dlkm", "odm_dlkm", "system_dlkm", "bootimage"]
APP_UNREADABLE = {"bootimage"}  # build_bootimage_prop: shell/update_engine only (AOSP sepolicy)


def parse(text):
    """Ordered ops: ('set', k, v) or ('import', spec)."""
    ops = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("import "):
            ops.append(("import", line[7:].strip()))
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        ops.append(("set", k.strip(), v.strip()))
    return ops


# candidate dump paths per init load step (first existing one wins within a step)
STEPS = [
    ("bootimage", ["init_boot/ramdisk/system/etc/ramdisk/build.prop", "boot/ramdisk/system/etc/ramdisk/build.prop",
                   "vendor_boot/ramdisk/system/etc/ramdisk/build.prop", "system/system/etc/ramdisk/build.prop"], False),
    ("system", ["system/system/build.prop", "system/build.prop"], False),
    ("system_ext", ["system_ext/etc/build.prop", "system/system/system_ext/etc/build.prop", "system_ext/build.prop",
                    "system/system/system_ext/build.prop"], False),
    ("system_dlkm", ["system_dlkm/etc/build.prop", "system/system/system_dlkm/etc/build.prop"], False),
    ("vendor_default", ["vendor/default.prop"], True),
    ("vendor", ["vendor/build.prop"], True),
    ("vendor_dlkm", ["vendor_dlkm/etc/build.prop", "vendor/vendor_dlkm/etc/build.prop"], True),
    ("odm_dlkm", ["odm_dlkm/etc/build.prop", "vendor/odm_dlkm/etc/build.prop"], True),
    ("odm", ["odm/etc/build.prop", "vendor/odm/etc/build.prop", "odm/build.prop", "vendor/odm/build.prop"], True),
    ("product", ["product/etc/build.prop", "system/system/product/etc/build.prop", "product/build.prop",
                 "system/system/product/build.prop"], False),
]

# keys a vendor-context prop file cannot set (build_prop / fingerprint_prop are init-only, see sepolicy
# neverallow { domain -init } build_prop:property_service set). Approximation of CheckPermissions.
SYS_ONLY = re.compile(r"^(ro\.build\.|ro\.system\.|ro\.system_ext\.|ro\.product\.build\.|"
                      r"ro\.product\.(brand|device|manufacturer|model|name)$|ro\.product\.(system|system_ext|product)\.|"
                      r"ro\.product\.cpu\.abi)")


def load_text(repo, branch, path, manifest_files):
    key = manifest_files.get(path)
    if key is None:
        return None
    p = os.path.join(dl.DL, key)
    if not os.path.exists(p):
        return None
    with open(p, "rb") as f:
        return f.read().decode("utf-8", "replace")


SKU_PREF = ("EEA", "global", "GL", "ww", "WW")


def resolve_import(imp, allfiles):
    """'/odm/etc/${ro.boot.hardware.sku}/config.prop [filter]' -> candidate dump paths (one picked)."""
    parts = imp.split()
    path = parts[0].lstrip("/")
    flt = parts[1] if len(parts) > 1 else None
    pat = re.sub(r"\$\{[^}]*\}", "*", path)
    c = sorted(f for f in allfiles if fnmatch.fnmatch(f, pat) or fnmatch.fnmatch(f, "vendor/" + pat)
               or fnmatch.fnmatch(f, "system/system/" + pat))
    pick = None
    if len(c) == 1:
        pick = c[0]
    elif c:
        pref = [f for f in c if any(x in f for x in SKU_PREF)]
        pick = (pref or c)[0]
    return pick, c, flt


def filt_ok(k, flt):
    if not flt:
        return True
    if flt.endswith("*"):
        return k.startswith(flt[:-1])
    return k == flt


def simulate(entry):
    repo, branch, mf = entry["repo"], entry["branch"], entry["files"]
    props, src, notes, used = {}, {}, [], {}
    allfiles = dl.fetch(f"{dl.BASE}/{repo}/plain/all_files.txt?h={urllib.parse.quote(branch, safe='')}").splitlines()
    per_part = {}

    def run(ops, step, vendor_ctx, fname, flt=None, depth=0):
        for op in ops:
            if op[0] == "set":
                _, k, v = op
                if not filt_ok(k, flt):
                    continue
                if vendor_ctx and SYS_ONLY.match(k):
                    if props.get(k) != v:
                        notes.append(f"vendor-ctx {fname} cannot set {k}")
                    continue
                props[k] = v
                src[k] = step
            elif depth < 3:
                pick, cands, f2 = resolve_import(op[1], allfiles)
                if not pick:
                    notes.append(f"import {op[1]} -> not in dump")
                    continue
                t2 = dl.fetch(f"{dl.BASE}/{repo}/plain/{urllib.parse.quote(pick)}?h={urllib.parse.quote(branch, safe='')}")
                if len(cands) > 1:
                    notes.append(f"import {op[1]} -> {len(cands)} SKU files, simulated {pick}")
                else:
                    notes.append(f"import {op[1]} -> {pick}")
                ctx2 = vendor_ctx or pick.startswith(("vendor", "odm"))
                run(parse(t2), step + "+import", ctx2, pick, f2, depth + 1)

    for step, cands, vendor_ctx in STEPS:
        for c in cands:
            t = load_text(repo, branch, c, mf)
            if t is None:
                continue
            used[step] = c
            run(parse(t), step, vendor_ctx, c)
            break
    derived = []
    # property_initialize_ro_product_props
    order = props.get("ro.product.property_source_order") or "product,odm,vendor,system_ext,system"
    for f in ("brand", "device", "manufacturer", "model", "name"):
        if not props.get(f"ro.product.{f}"):
            for s in order.split(","):
                v = props.get(f"ro.product.{s}.{f}")
                if v:
                    props[f"ro.product.{f}"] = v
                    src[f"ro.product.{f}"] = f"derived<-ro.product.{s}.{f}"
                    derived.append(f"ro.product.{f}")
                    break
    if not props.get("ro.build.id") and props.get("ro.build.legacy.id"):
        notes.append("ro.build.id derived from ro.build.legacy.id + vbmeta digest (not reproducible offline)")
        props["ro.build.id"] = props["ro.build.legacy.id"] + ".<vbmeta>"
        derived.append("ro.build.id")
    if (not props.get("ro.build.fingerprint") and not props.get("ro.build.id") and props.get("ro.vendor.build.id")
            and props.get("ro.product.system.manufacturer", "").lower() in ("motorola", "lenovo")):
        # Motorola strips ro.build.id/incremental from the images (post_process_props "disallowed key") and sets
        # them at run time. Published Motorola fingerprints (e.g. motorola/paros/paros:15/VUQ35HV-W1-ST28/9a381)
        # carry the vendor-side build id and incremental, so: ro.product.{brand,name,device} (init-derived) +
        # system release + vendor id/incremental. NOT verified on a device.
        fp = (f"{props.get('ro.product.brand')}/{props.get('ro.product.name')}/{props.get('ro.product.device')}:"
              f"{props.get('ro.system.build.version.release')}/{props.get('ro.vendor.build.id')}/"
              f"{props.get('ro.vendor.build.version.incremental')}:{props.get('ro.system.build.type')}/"
              f"{props.get('ro.system.build.tags')}")
        props["ro.build.fingerprint"] = fp
        props["ro.build.id"] = props.get("ro.vendor.build.id")
        src["ro.build.fingerprint"] = "motorola-reconstructed(unverified)"
        derived.append("ro.build.fingerprint(motorola-reconstructed)")
        notes.append("ro.build.id/fingerprint absent from all prop files (Motorola sets them at run time); "
                     "fingerprint reconstructed as brand/name/device:release/vendor.id/vendor.incremental:type/tags "
                     "(unverified)")
    if not props.get("ro.build.fingerprint"):
        rel = props.get("ro.build.version.release_or_codename") or props.get("ro.build.version.release", "unknown")
        fp = "/".join([props.get("ro.product.brand", "unknown"), props.get("ro.product.name", "unknown")])
        fp += "/" + props.get("ro.product.device", "unknown") + ":" + rel + "/" + props.get("ro.build.id", "unknown")
        fp += "/" + props.get("ro.build.version.incremental", "unknown") + ":" + props.get("ro.build.type", "unknown")
        fp += "/" + props.get("ro.build.tags", "unknown")
        props["ro.build.fingerprint"] = fp
        src["ro.build.fingerprint"] = "derived"
        derived.append("ro.build.fingerprint")
    # property_initialize_ro_vendor_api_level (main; older releases use plain min of SDK levels)
    if not props.get("ro.vendor.api_level"):
        def gi(k):
            try:
                return int(props.get(k, "").strip())
            except ValueError:
                return None
        BIG = 1 << 30
        val = gi("ro.board.first_api_level")
        if val is not None:
            val = gi("ro.board.api_level") or val
        else:
            val = BIG
        pfal = gi("ro.product.first_api_level") or gi("ro.build.version.sdk") or BIG

        def vendor_of(sdk):  # AVendorSupport_getVendorApiLevelOf
            return sdk if sdk < 35 else 202404 + (sdk - 35) * 100

        # board values may be SDK-style (<=34) or YYYYMM; compare in vendor-API space
        cand = min(vendor_of(pfal), val if val >= 10000 or val == BIG else vendor_of(val))
        props["ro.vendor.api_level"] = str(cand) if cand != BIG else ""
        src["ro.vendor.api_level"] = "derived"
        derived.append("ro.vendor.api_level")
    return props, src, used, notes, derived


OEM_MAP = {"redmi": "Xiaomi", "poco": "Xiaomi", "xiaomi": "Xiaomi", "oneplus": "OnePlus", "oppo": "OPPO/realme",
           "realme": "OPPO/realme", "google": "Google", "samsung": "Samsung", "vivo": "vivo", "motorola": "Motorola",
           "sony": "Sony", "nothing": "Nothing", "asus": "ASUS", "nokia": "Nokia (HMD, Android One)",
           "fairphone": "Fairphone", "lenovo": "Lenovo", "tecno": "Tecno"}

COLS = ["ro.build.fingerprint"] + [f"ro.{p}.build.fingerprint" for p in PARTS] + \
       [f"ro.product.{f}" for f in ("brand", "device", "name", "model", "manufacturer")] + \
       [f"ro.product.{p}.{f}" for p in ("system", "system_ext", "product", "vendor", "odm", "vendor_dlkm", "odm_dlkm",
                                        "system_dlkm", "bootimage") for f in ("brand", "device", "name", "model", "manufacturer")] + \
       ["ro.board.api_level", "ro.board.first_api_level", "ro.vendor.api_level", "ro.product.first_api_level",
        "ro.llndk.api_level", "ro.build.version.release", "ro.build.version.sdk", "ro.build.id",
        "ro.build.version.incremental", "ro.build.flavor", "ro.build.product", "ro.build.description",
        "ro.product.property_source_order", "ro.board.platform", "ro.product.board", "ro.hardware",
        "ro.boot.hardware"] + \
       [f"ro.{p}.build.{f}" for p in ("system", "system_ext", "product", "vendor", "odm", "vendor_dlkm")
        for f in ("id", "version.release", "version.sdk", "version.incremental", "date.utc")]


def main():
    ap = dl.work_dir_arg(argparse.ArgumentParser())
    dl.set_work_dir(ap.parse_args().work_dir)
    ROOT = dl.WORK
    man = json.load(open(os.path.join(ROOT, "data", "manifest_all.json"), encoding="utf-8"))
    rows = []
    for e in man:
        props, src, used, notes, derived = simulate(e)
        oem = OEM_MAP.get(e["repo"].split("/")[1], e["repo"].split("/")[1])
        row = {"id": f"{e['repo'].split('/',1)[1]}@{e['branch']}", "oem_group": oem, "repo": e["repo"],
               "branch": e["branch"],
               "source_url": f"{dl.BASE}/{e['repo']}/tree/?h={e['branch']}",
               "source": "AndroidDumps (dumps.tadiphone.dev), dumpyara extraction of OEM firmware",
               "prop_files": ";".join(f"{k}={v}" for k, v in used.items()),
               "derived_by_init": ";".join(derived),
               "notes": " | ".join(notes[:12])}
        for c in COLS:
            row[c] = props.get(c, "")
        row["_src"] = {c: src.get(c, "") for c in COLS if props.get(c)}
        rows.append(row)
    with open(os.path.join(dl.data_dir(), "genuine_devices.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1, ensure_ascii=False)
    keys = [k for k in rows[0].keys() if k != "_src"]
    with open(os.path.join(dl.data_dir(), "genuine_devices.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(len(rows), "rows")


if __name__ == "__main__":
    main()
