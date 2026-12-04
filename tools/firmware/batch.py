"""Resolve a branch for each selection line and fetch its property files.
Usage: python -I batch.py [--work-dir DIR] [selection.txt] [manifest-name] [rev]
Writes DIR/data/<manifest-name> (default manifest.json): [{repo, branch, files: {path: cache_key}}]."""
import argparse, hashlib, json, os, re, sys, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dl  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

VER_ORDER = {"Baklava": 16, "VanillaIceCream": 15, "UpsideDownCake": 14}


def ver_of(branch):
    m = re.search(r"(?:^|-)user-([^-]+)-", branch)
    if not m:
        return None
    v = m.group(1)
    if v.isdigit():
        return int(v)
    return VER_ORDER.get(v)


def pick(repo, want):
    if isinstance(want, str):
        return want if want in dl.refs(repo) else None
    bs =[b for b in dl.refs(repo) if re.search(r"(?:^|-)user-", b) and "userdebug" not in b and "_beta" not in b
          and "test-keys" not in b and "dev-keys" not in b]
    if not bs:
        return None
    cands = [b for b in bs if ver_of(b) is not None]
    if want:
        cands = [b for b in cands if ver_of(b) == want]
    if not cands:
        return None
    # newest android version, then lexicographically last (usually newest build id)
    cands.sort(key=lambda b: (ver_of(b), b))
    return cands[-1]


def main():
    ap = dl.work_dir_arg(argparse.ArgumentParser())
    ap.add_argument("rest", nargs="*", help="[selection.txt] [manifest-name] [rev]")
    a = ap.parse_args()
    dl.set_work_dir(a.work_dir)
    argv = [None] + a.rest
    sel = []
    selpath = argv[1] if len(argv) > 1 else os.path.join(HERE, "selection.txt")
    for line in open(selpath, encoding="utf-8"):
        line = line.split("#")[0].strip()
        if not line:
            continue
        parts = line.split()
        w = None
        if len(parts) > 1:
            w = int(parts[1]) if parts[1].isdigit() else parts[1]
        sel.append((parts[0], w))
    if len(argv) > 3 and argv[3] == "rev":
        sel = sel[::-1]
    out = []
    for repo, want in sel:
        try:
            br = pick(repo, want)
        except Exception as e:  # noqa: BLE001
            print("ERR refs", repo, e, flush=True)
            continue
        if not br:
            print("NOBRANCH", repo, want, flush=True)
            continue
        try:
            allf, got = dl.props(repo, br)
        except Exception as e:  # noqa: BLE001
            print("ERR props", repo, br, e, flush=True)
            continue
        hq = urllib.parse.quote(br, safe="")
        files = {}
        for f in got:
            url = f"{dl.BASE}/{repo}/plain/{urllib.parse.quote(f)}?h={hq}"
            files[f] = hashlib.sha1(url.encode()).hexdigest()
        out.append({"repo": repo, "branch": br, "n_files_in_dump": len(allf.splitlines()), "files": files})
        print("OK", repo, br, len(files), flush=True)
    outname = argv[2] if len(argv) > 2 else "manifest.json"
    with open(os.path.join(dl.data_dir(), outname), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
