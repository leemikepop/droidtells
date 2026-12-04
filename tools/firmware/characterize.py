"""Descriptive statistics of the genuine dataset -> <out-dir>/characterization.txt
Usage: python -I tools/firmware/characterize.py [--repo DIR] [--data-dir DIR] [--out-dir DIR]  (see evaluate.py)"""
import argparse, json, os, sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evaluate as ev  # noqa: E402

ev.configure(**vars(ev.add_args(argparse.ArgumentParser()).parse_args()))
rows = json.load(open(os.path.join(ev.DATA_DIR, "genuine_devices.json"), encoding="utf-8"))
out = []
P = lambda s: out.append(s)  # noqa: E731

devices = {r["repo"] for r in rows}
P(f"rows (builds): {len(rows)}; distinct device repos: {len(devices)}")
by_oem = Counter(r["oem_group"] for r in rows)
dev_by_oem = Counter()
for d in devices:
    dev_by_oem[next(r["oem_group"] for r in rows if r["repo"] == d)] += 1
P("by OEM group (builds / devices): " + ", ".join(f"{k} {v}/{dev_by_oem[k]}" for k, v in sorted(by_oem.items())))
rel = Counter((ev.pfp(r["ro.build.fingerprint"]) or {}).get("release", "?") for r in rows)
P("by Android release in ro.build.fingerprint: " + ", ".join(f"{k}: {v}" for k, v in sorted(rel.items())))
grid = defaultdict(Counter)
for r in rows:
    grid[r["oem_group"]][(ev.pfp(r["ro.build.fingerprint"]) or {}).get("release", "?")] += 1
P("OEM x release:")
for k in sorted(grid):
    P(f"  {k:28s} " + ", ".join(f"{a}:{b}" for a, b in sorted(grid[k].items())))

P("\nWhere ro.build.fingerprint comes from: " + str(Counter(r["_src"].get("ro.build.fingerprint", "") for r in rows)))
P("Where ro.vendor.build.fingerprint comes from (effective value): " +
  str(Counter(r["_src"].get("ro.vendor.build.fingerprint", "") for r in rows)))

parts = ["system", "system_ext", "product", "vendor", "odm", "vendor_dlkm", "odm_dlkm", "system_dlkm", "bootimage"]
P("\nPer partition, vs ro.build.fingerprint: present / same device / same brand (case-insens.) / same release / same id / identical")
shared = defaultdict(Counter)
for p in parts:
    n = dev = br = rl = idd = same = 0
    for r in rows:
        A = ev.pfp(r["ro.build.fingerprint"])
        f = ev.pfp(r.get(f"ro.{p}.build.fingerprint", ""))
        if not A or not f:
            continue
        n += 1
        dev += f["device"].lower() == A["device"].lower()
        br += f["brand"].lower() == A["brand"].lower()
        rl += f["release"] == A["release"]
        idd += f["id"] == A["id"]
        same += r[f"ro.{p}.build.fingerprint"] == r["ro.build.fingerprint"]
        if f["device"].lower() != A["device"].lower():
            shared[p][f"{f['brand']}/{f['product']}/{f['device']}".split("/")[2]] += 1
    P(f"  {p:12s} {n:3d} / {dev:3d} / {br:3d} / {rl:3d} / {idd:3d} / {same:3d}")
P("Device tokens of partitions whose device differs from the build fingerprint (shared images):")
for p in parts:
    if shared[p]:
        P(f"  {p:12s} " + ", ".join(f"{k}x{v}" for k, v in shared[p].most_common()))

P("\nVendor freeze / GRF")
n_older_fp = n_older_split = n_board_first = n_board = 0
rel_vs_board = Counter()
lines = []
for r in rows:
    A = ev.pfp(r["ro.build.fingerprint"])
    sdk = ev.to_int(r["ro.build.version.sdk"])
    vf = ev.pfp(r.get("ro.vendor.build.fingerprint", ""))
    vrel = r.get("ro.vendor.build.version.release", "")
    va = ev.api_of_release(vrel) if vrel else None
    fa = ev.api_of_release(vf["release"]) if vf else None
    bf = ev.to_int(r["ro.board.first_api_level"])
    ba = ev.to_int(r["ro.board.api_level"])
    n_board_first += bf is not None
    n_board += ba is not None
    older_fp = fa is not None and sdk is not None and fa < sdk
    older_split = va is not None and sdk is not None and va < sdk
    n_older_fp += older_fp
    n_older_split += older_split
    if older_split or older_fp:
        floor = ev.vendor_floor({k: r[k] for k in ("ro.board.first_api_level", "ro.board.api_level", "ro.product.first_api_level")})
        lines.append(f"  {r['id'].split('@')[0]:24s} sdk={sdk} vendor_fp_rel={vf['release'] if vf else '-'} "
                     f"ro.vendor.build.version.release={vrel or '-'} board_first={bf} board={ba} "
                     f"first_api={r['ro.product.first_api_level']} vendor_api={r['ro.vendor.api_level']}")
        if va is not None:
            b = ev.sdk_of_vendor_api(ba) if ba else (ev.sdk_of_vendor_api(bf) if bf else None)
            rel_vs_board["no board level" if b is None else ("vendor release >= board level" if va >= b else "vendor release < board level")] += 1
P(f"  rows with ro.board.first_api_level: {n_board_first}; with ro.board.api_level: {n_board}")
P(f"  vendor older than the running SDK: by ro.vendor.build.fingerprint {n_older_fp}, by ro.vendor.build.version.release {n_older_split}")
P(f"  among those, ro.vendor.build.version.release vs board level: {dict(rel_vs_board)}")
P("\n".join(lines))
src = Counter(r["_src"].get("ro.vendor.api_level", "") for r in rows)
P(f"\nro.vendor.api_level: set in a prop file vs derived by init: {dict(src)}")
fal = Counter(r["_src"].get("ro.product.first_api_level", "") for r in rows)
P(f"ro.product.first_api_level source partition: {dict(fal)}")

txt = "\n".join(out)
open(os.path.join(ev.OUT_DIR, "characterization.txt"), "w", encoding="utf-8").write(txt + "\n")
print(txt)
