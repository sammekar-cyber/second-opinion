"""Second Opinion, on your computer: python app.py [save.fm ...]"""
import json
import sys
import threading
import webbrowser
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT, PORT, LOCK = Path(__file__).parent, 8765, threading.Lock()
HOMES = [Path.home() / "Documents", Path.home() / "OneDrive" / "Documents", Path.home() / "Library" / "Application Support"]


def saves():
    found = [Path(p) for p in sys.argv[1:]]
    if not found:
        for h in HOMES:
            found += (h / "Sports Interactive" / "Football Manager 26" / "games").glob("*.fm")
    return sorted((p for p in found if p.is_file()), key=lambda p: -p.stat().st_mtime)


class Page(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def say(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
            return self.say({"error": "Open this page on the computer that runs it."}, 403)
        u = urlparse(self.path)
        if u.path == "/api/saves":
            return self.say([{"name": p.stem, "date": datetime.fromtimestamp(p.stat().st_mtime).strftime("%d %b %Y")} for p in saves()])
        if u.path == "/api/load":
            from recruit.core import load
            try:
                with LOCK:                              # one save in memory at a time
                    return self.say(load(str(saves()[int(parse_qs(u.query)["i"][0])])))
            except Exception as e:
                return self.say({"error": f"This save could not be read: {e}"}, 422)
        return super().do_GET()


if __name__ == "__main__":
    s = ThreadingHTTPServer(("127.0.0.1", PORT), partial(Page, directory=ROOT / "docs"))
    print(f"Second Opinion is running at http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    threading.Timer(0.5, webbrowser.open, (f"http://127.0.0.1:{PORT}",)).start()
    s.serve_forever()
