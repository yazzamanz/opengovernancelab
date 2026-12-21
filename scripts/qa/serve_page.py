"""serve_page.py PORT SITE_DIR : serve the page files from SITE_DIR (a checkout's site/portal), pass every other path
through to the live site (read-only GET). For a page-only PR. /api/feedback is refused here; scripts stub it."""
import sys, re, urllib.request, http.server, pathlib
PORT, SITE = int(sys.argv[1]), pathlib.Path(sys.argv[2])
LIVE = "https://forvaltningstvilling.netlify.app"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".txt": "text/plain; charset=utf-8"}
INCLUDE = re.compile(r"^<!-- include: ([A-Za-z0-9_-]+\.(?:css|js)) -->\n", re.M)
def joined_page():
    """Since issue #179 the page is kept as parts in SITE/src; join them as ogl_publish.portal does."""
    src = SITE / "src"
    def part(m):
        t = (src / m.group(1)).read_text("utf-8")
        return t if t.endswith("\n") else t + "\n"
    return INCLUDE.sub(part, (src / "page.html").read_text("utf-8")).encode("utf-8")
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0].split("#")[0]
        local = SITE / ("index.html" if path == "/" else path.lstrip("/"))
        if path.startswith("/api/"):
            return self.send_error(404)
        if path in ("/", "/index.html") and (SITE / "src" / "page.html").is_file():
            body, ctype = joined_page(), TYPES[".html"]
        elif local.is_file() and SITE in local.resolve().parents:
            body, ctype = local.read_bytes(), TYPES.get(local.suffix, "application/octet-stream")
        else:
            try:
                with urllib.request.urlopen(LIVE + path, timeout=30) as r:
                    body, ctype = r.read(), r.headers.get("content-type", "application/octet-stream")
            except urllib.error.HTTPError as e:
                return self.send_error(e.code)
        self.send_response(200); self.send_header("content-type", ctype); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_HEAD(self):
        self.do_GET()
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
