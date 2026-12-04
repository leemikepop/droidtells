"""Rebuild DIR/data/manifest_all.json from the 'OK <repo> <branch> n' lines of batch logs (uses the cache).
Usage: python -I remanifest.py [--work-dir DIR] <batch.log> [...]"""
import argparse, hashlib, json, os, sys, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dl  # noqa: E402

ap = dl.work_dir_arg(argparse.ArgumentParser())
ap.add_argument("logs", nargs="+")
a = ap.parse_args()
dl.set_work_dir(a.work_dir)
seen, out = set(), []
for log in a.logs:
    with open(log, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            p = line.replace("\x00", "").split()
            if len(p) >= 3 and p[0] == "OK":
                repo, br = p[1], p[2]
                if (repo, br) in seen:
                    continue
                seen.add((repo, br))
                allf, got = dl.props(repo, br)
                hq = urllib.parse.quote(br, safe="")
                files = {f: hashlib.sha1(f"{dl.BASE}/{repo}/plain/{urllib.parse.quote(f)}?h={hq}".encode()).hexdigest()
                         for f in got}
                out.append({"repo": repo, "branch": br, "n_files_in_dump": len(allf.splitlines()), "files": files})
with open(os.path.join(dl.data_dir(), "manifest_all.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)
print(len(out), "entries")
