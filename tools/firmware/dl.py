"""Cached, polite fetcher for dumps.tadiphone.dev (cgit). Usage:
  python -I dl.py search <query>            -> list repos
  python -I dl.py refs <repo>               -> list branches (repo like dumps/google/panther)
  python -I dl.py props <repo> <branch>     -> fetch all_files.txt + build.prop files
Common option: --work-dir DIR (default ./firmware-work). Downloads land in DIR/downloads/cache
(untrusted data, never executed or imported; not committed)."""
import argparse, hashlib, html, os, re, sys, time, urllib.parse, urllib.request

BASE = "https://dumps.tadiphone.dev"
DEFAULT_WORK_DIR = "firmware-work"
WORK = os.path.abspath(DEFAULT_WORK_DIR)
DL = os.path.join(WORK, "downloads", "cache")


def set_work_dir(path):
    """Point the cache (DIR/downloads/cache) and the outputs (DIR/data) at a work directory."""
    global WORK, DL
    WORK = os.path.abspath(path)
    DL = os.path.join(WORK, "downloads", "cache")


def work_dir_arg(parser):
    parser.add_argument("--work-dir", default=DEFAULT_WORK_DIR,
                        help="scratch directory for downloads/ and data/ (default: %(default)s)")
    return parser


def data_dir():
    d = os.path.join(WORK, "data")
    os.makedirs(d, exist_ok=True)
    return d
UA = "Mozilla/5.0 (compatible; research-script; build.prop survey)"


def fetch(url, binary=False, tries=3):
    key = hashlib.sha1(url.encode()).hexdigest()
    path = os.path.join(DL, key)
    os.makedirs(DL, exist_ok=True)
    if os.path.exists(path):
        with open(path, "rb") as f:
            data = f.read()
    else:
        data = None
        for i in range(tries):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=90) as r:
                    data = r.read()
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    data = b""
                    break
                time.sleep(3 * (i + 1))
            except Exception:
                time.sleep(3 * (i + 1))
        if data is None:
            raise RuntimeError("fetch failed: " + url)
        with open(path, "wb") as f:
            f.write(data)
        with open(path + ".url", "w", encoding="utf-8") as f:
            f.write(url)
        time.sleep(0.4)
    return data if binary else data.decode("utf-8", "replace")


def search(q):
    out = []
    page = 0
    while True:
        url = f"{BASE}/?q={urllib.parse.quote(q)}" + (f"&ofs={page*50}" if page else "")
        t = fetch(url)
        repos = sorted(set(re.findall(r"href='/(dumps/[^/']+/[^/']+)/'", t)))
        new = [r for r in repos if r not in out]
        out += new
        if not new or "ofs=" not in t or page > 10:
            break
        page += 1
    return out


def refs(repo):
    t = fetch(f"{BASE}/{repo}/refs/")
    return sorted(set(html.unescape(b) for b in re.findall(r"/" + re.escape(repo) + r"/(?:log|tree)/\?h=([^'&\"]+)", t)))


PROP_RE = re.compile(r"(^|/)(build\.prop|default\.prop|prop\.default)$")


def props(repo, branch):
    hq = urllib.parse.quote(branch, safe="")
    allf = fetch(f"{BASE}/{repo}/plain/all_files.txt?h={hq}")
    files = [l.strip() for l in allf.splitlines() if PROP_RE.search(l.strip())]
    # skip app/apex payloads and recovery copies that are not loaded by init
    files = [f for f in files if not re.search(r"(^|/)(apex|app|priv-app|recovery|tests?|framework)/", f)]
    got = {}
    for f in files:
        got[f] = fetch(f"{BASE}/{repo}/plain/{urllib.parse.quote(f)}?h={hq}")
    return allf, got


if __name__ == "__main__":
    ap = work_dir_arg(argparse.ArgumentParser(description=__doc__.split("\n")[0]))
    ap.add_argument("cmd", choices=["search", "refs", "props"])
    ap.add_argument("args", nargs="+", help="search: <query>; refs: <repo>; props: <repo> <branch>")
    a = ap.parse_args()
    set_work_dir(a.work_dir)
    cmd = a.cmd
    if cmd == "search":
        for r in search(a.args[0]):
            print(r)
    elif cmd == "refs":
        for b in refs(a.args[0]):
            print(b)
    elif cmd == "props":
        allf, got = props(a.args[0], a.args[1])
        print(len(allf.splitlines()), "files in dump")
        for f, t in got.items():
            print(f, len(t))
