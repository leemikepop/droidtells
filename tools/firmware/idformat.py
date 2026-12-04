"""Which genuine fingerprints carry a non-AOSP build id (B2/D3 then compare release only).
Usage: python -I tools/firmware/idformat.py [--repo DIR] [--data-dir DIR]"""
import argparse, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evaluate as ev  # noqa: E402

ev.configure(**vars(ev.add_args(argparse.ArgumentParser()).parse_args()))
non = []
n = 0
for gid, oem, P in ev.genuine_rows():
    A = ev.pfp(P["fp"])
    n += 1
    if not ev.aosp_id(A["id"]):
        non.append(f"{gid.split('@')[0]}={A['id']}")
print(f"{n - len(non)}/{n} genuine fingerprints have an AOSP-format build id; non-AOSP: {', '.join(non)}")
