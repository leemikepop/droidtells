"""List dump repos matching a query with their 'latest build' description.
Usage: python -I catalog.py [--work-dir DIR] <query> <outfile>"""
import argparse, html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dl  # noqa: E402

ap = dl.work_dir_arg(argparse.ArgumentParser())
ap.add_argument("query")
ap.add_argument("outfile")
a = ap.parse_args()
dl.set_work_dir(a.work_dir)
q, outp = a.query, a.outfile
seen = []
for page in range(0, 12):
    url = f"{dl.BASE}/?q={q}" + (f"&ofs={page*50}" if page else "")
    t = dl.fetch(url)
    rows = re.findall(r"<td class='sublevel-repo'><a href='/(dumps/[^']+)/'>[^<]*</a></td><td><a[^>]*>([^<]*)</a>", t)
    new = [r for r in rows if r[0] not in [s[0] for s in seen]]
    seen += new
    if not new:
        break
with open(outp, "w", encoding="utf-8") as f:
    for r, d in seen:
        f.write(f"{r} | {html.unescape(d)}\n")
print(q, len(seen))
