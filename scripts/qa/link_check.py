#!/usr/bin/env python3
"""QA's link checker: does every outside link in a build open the page it points to?

Input: a JSON file {url: [where it was found, ...]} (made from a build's tables).
Output: one JSON line per link with the status, the address it ended at, the page title,
and a verdict:
  ok          answered 2xx, and the page does not say it is missing
  dead        answered 404/410, or a 2xx page that says it does not exist (a "soft 404")
  moved_home  redirected to a site's front page (the page itself is gone)
  error       no answer, a timeout, or 5xx
  refused     401/403/429: the site would not let a program look; a person must check
  skipped     lovdata.no: AGENTS.md rule 2 forbids automated requests there
  skipped     regjeringen.no: it blocks programs, and rule 2 does not allow getting around that (#731)
One request at a time per host, with a pause between, so no site is loaded hard.
Standard library only.
"""
import argparse, concurrent.futures as cf, collections, html, json, re, sys, time, urllib.error, urllib.parse, urllib.request

SKIP_HOSTS = {"lovdata.no", "www.lovdata.no", "regjeringen.no", "www.regjeringen.no"}   # regjeringen.no: builder/PM reading of rule 2 on #731, 25 Dec 2026
MISSING = re.compile(r"(page (you are looking for )?(does not|doesn.t) ex[i]?sist|page not found|siden (finnes|eksisterer) ikke|"
                     r"fant ikke siden|finner ikke siden|beklager,? (vi )?fant ikke|404 ?[-–|:] |\b404\b.{0,40}(ikke funnet|not found)|"
                     r"siden du (leter etter|ser etter|prøvde å nå) (finnes|eksisterer) ikke)", re.I)
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
UA = "OpenGovernanceLab-linkcheck/1.0 (+https://github.com/yazzamanz/opengovernancelab)"


def fetch(url, timeout, accept="text/html,application/xhtml+xml,application/json,*/*;q=0.5"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "nb,no;q=0.9,en;q=0.5"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(300_000)
            return r.status, r.geturl(), r.headers.get("content-type", ""), body, time.time() - t0, None
    except urllib.error.HTTPError as e:
        try:
            body = e.read(100_000)
        except Exception:
            body = b""
        return e.code, e.geturl() if hasattr(e, "geturl") else url, e.headers.get("content-type", "") if e.headers else "", body, time.time() - t0, None
    except Exception as e:
        return None, url, "", b"", time.time() - t0, f"{type(e).__name__}: {e}"[:200]


SCRIPT = re.compile(r"<(script|style|noscript|template)\b.*?</\1\s*>", re.I | re.S)
TAG = re.compile(r"<[^>]+>")


def visible(text):
    """The words a reader sees: scripts and styles left out (error-page strings live in sites' script bundles)."""
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", SCRIPT.sub(" ", text))))[:60_000]


def verdict(url, status, final, ctype, body, err):
    text = body.decode("utf-8", "replace") if body else ""
    m = TITLE.search(text)
    title = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()[:200] if m else ""
    if err or status is None:
        return "error", title, err
    if status in (404, 410):
        return "dead", title, None
    if status in (401, 403, 429):
        return "refused", title, None
    if status >= 500:
        return "error", title, f"HTTP {status}"
    if status >= 400:
        return "dead", title, f"HTTP {status}"
    if "html" in ctype and MISSING.search(title + " " + visible(text)):
        return "dead", title, "the page says it does not exist"
    a, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(final)
    if b.path in ("", "/") and a.path not in ("", "/") and not b.query:
        return "moved_home", title, "redirected to the front page"
    return "ok", title, None


def run_host(host, urls, pause, timeout, out, lock):
    for i, u in enumerate(urls):
        if host in SKIP_HOSTS:
            rec = {"url": u, "verdict": "skipped", "why": "AGENTS.md rule 2"}
        else:
            status, final, ctype, body, secs, err = fetch(u, timeout)
            if status in (405, 406):  # some servers refuse the Accept list (data.norge.no); a browser's plain */* gets the page
                status, final, ctype, body, secs, err = fetch(u, timeout, accept="*/*")
            v, title, why = verdict(u, status, final, ctype, body, err)
            rec = {"url": u, "status": status, "final": final if final != u else None, "verdict": v, "title": title,
                   "why": why, "secs": round(secs, 2)}
            time.sleep(pause)
        with lock:
            out.write(json.dumps(rec, ensure_ascii=False) + "\n"); out.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls"); ap.add_argument("out")
    ap.add_argument("--pause", type=float, default=0.5); ap.add_argument("--timeout", type=float, default=25)
    ap.add_argument("--hosts", type=int, default=24, help="how many hosts are asked at the same time")
    ap.add_argument("--only", help="only URLs containing this text")
    a = ap.parse_args()
    urls = json.load(open(a.urls))
    by_host = collections.defaultdict(list)
    for u in sorted(urls):
        if a.only and a.only not in u: continue
        by_host[urllib.parse.urlsplit(u).hostname or "?"].append(u)
    import threading
    lock = threading.Lock()
    with open(a.out, "w") as out, cf.ThreadPoolExecutor(a.hosts) as ex:
        for f in cf.as_completed([ex.submit(run_host, h, us, a.pause, a.timeout, out, lock)
                                  for h, us in sorted(by_host.items(), key=lambda kv: -len(kv[1]))]):
            f.result()


if __name__ == "__main__":
    main()
