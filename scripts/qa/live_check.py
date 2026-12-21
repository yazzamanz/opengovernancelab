#!/usr/bin/env python3
"""Check the live site after a production deploy.

Fetches BASE/data/build.json, prints the build id, the has_* flags and the
table row counts, compares them with a local static export of the same code,
and requests a seeded random sample of the export's real file paths from
BASE. Only BASE is ever requested.

    live_check.py --base https://forvaltningstvilling.netlify.app --export DIR \
        [--expect-flag has_x ...] [--sample 60] [--seed N] \
        [--wait-for-flag has_x --wait-minutes 80]

The last line is `LIVE <build id> ok` or `LIVE <build id> FAIL <reasons>`;
the exit code is 0 or 1.
"""
import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UA = "ogl-qa-live-check"
# Content types the live site may answer with, by file extension.
TYPES = {
    ".json": ("application/json",),
    ".html": ("text/html",),
    ".js": ("application/javascript", "text/javascript"),
    ".txt": ("text/plain",),
    ".xml": ("application/atom+xml", "application/xml", "text/xml"),
}


def get(url, timeout=60):
    """Return (status, content type, body bytes); status 0 on a network error."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), b""
    except Exception as e:  # timeouts, resets, DNS
        return 0, str(e), b""


def fetch_build(base):
    status, ctype, body = get(base + "/data/build.json?t=%d" % time.time())
    if status != 200:
        raise SystemExit(f"LIVE ? FAIL build.json answered {status} {ctype}")
    return json.loads(body)


def flags(build):
    return {k: v for k, v in build.items() if k.startswith("has_")}


def tables(build):
    # build.json holds tables as a list of {"table", "rows", "sha256"}.
    return {t["table"]: t["rows"] for t in build.get("tables", [])}


def export_paths(root):
    """Every file the export would serve, as URL paths. Files whose name starts
    with "_" (such as _headers) are Netlify config, not served."""
    out = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.name.startswith("_"):
            out.append("/" + p.relative_to(root).as_posix())
    return out


def check_path(base, path):
    """Return None if the path is fine, else a short reason."""
    status, ctype, body = get(base + urllib.parse.quote(path))  # paths may hold å, ø, æ
    if status != 200:
        return f"{path} {status or ctype}"
    ext = Path(path).suffix
    want = TYPES.get(ext)
    if want and not ctype.lower().startswith(want):
        return f"{path} content-type {ctype!r}"
    if ext == ".json":
        try:
            json.loads(body)
        except ValueError:
            return f"{path} JSON does not parse"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--export", required=True, type=Path)
    ap.add_argument("--expect-flag", action="append", default=[])
    ap.add_argument("--sample", type=int, default=60)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--wait-for-flag", action="append", default=[])
    ap.add_argument("--wait-minutes", type=float, default=80)
    a = ap.parse_args()
    base = a.base.rstrip("/")
    fails = []

    # Wait for a deploy: poll build.json every 30 s until each flag is true.
    if a.wait_for_flag:
        deadline = time.time() + a.wait_minutes * 60
        while True:
            live = fetch_build(base)
            missing = [f for f in a.wait_for_flag if live.get(f) is not True]
            if not missing:
                break
            if time.time() >= deadline:
                fails.append("timed out waiting for " + ",".join(missing))
                break
            print(f"waiting: {live['build']['id']} lacks {','.join(missing)}", flush=True)
            time.sleep(30)
    live = fetch_build(base)
    bid = live["build"]["id"]

    exp = json.loads((a.export / "data" / "build.json").read_text())
    print(f"live   build {bid}  law data {live['build'].get('law_data_as_of')}")
    print(f"export build {exp['build']['id']}")

    # Flags, live against export.
    lf, ef = flags(live), flags(exp)
    print("\nflags (live / export):")
    for k in sorted(set(lf) | set(ef)):
        mark = "" if lf.get(k) == ef.get(k) else "   <- differs"
        print(f"  {k:28} {lf.get(k, '-')!s:6} {ef.get(k, '-')!s:6}{mark}")
    for f in a.expect_flag:
        if lf.get(f) is not True:
            fails.append(f"{f} not true live")

    # Tables: names in one but not the other; count differences are reported only.
    lt, et = tables(live), tables(exp)
    print(f"\ntables: {len(lt)} live, {len(et)} export")
    for name in sorted(set(lt) | set(et)):
        l, e = lt.get(name), et.get(name)
        note = ""
        if l is None:
            note = "   <- only in export"
        elif e is None:
            note = "   <- only live"
        elif l != e:
            note = f"   (count differs by {l - e:+d})"
        print(f"  {name:28} {l if l is not None else '-':>8} {e if e is not None else '-':>8}{note}")

    # Sample real paths from the export's tree, plus the feeds live build.json names.
    paths = export_paths(a.export)
    if a.seed is None:  # pick one and print it, so the run can be repeated
        a.seed = random.randrange(10**6)
    rng = random.Random(a.seed)
    sample = rng.sample(paths, min(a.sample, len(paths)))
    sample += ["/" + f.lstrip("/") for f in live.get("feeds", [])]
    print(f"\nrequesting {len(sample)} of {len(paths)} export paths (+ feeds), seed {a.seed}, 4 at a time")
    with ThreadPoolExecutor(max_workers=4) as pool:
        bad = [r for r in pool.map(lambda p: check_path(base, p), sample) if r]
    for r in bad:
        print("  bad:", r)
    print(f"  {len(sample) - len(bad)}/{len(sample)} ok")
    if bad:
        fails.append(f"{len(bad)} of {len(sample)} paths bad: " + "; ".join(bad[:5]))

    print()
    print(f"LIVE {bid} " + ("ok" if not fails else "FAIL " + " | ".join(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
