"""The demo page with a live Patram behind it: python -m jirah.app --local --int8, then open http://localhost:7860"""

import argparse
import base64
import functools
import json
import pathlib
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from .check import check, connect, options, suggest

DEMO = pathlib.Path(__file__).resolve().parent.parent / "demo"


class Desk(SimpleHTTPRequestHandler):
    patram, busy, now, most = None, threading.Lock(), "Waiting", 24

    def say(self, body, code=200):
        b = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/ready":
            self.say(dict(ready=True))
        elif self.path == "/api/step":
            self.say(dict(step=Desk.now))
        else:
            super().do_GET()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        if self.path not in ("/api/examine", "/api/fields") or n > 30_000_000:
            self.say(dict(error="not found or too large"), 404)
            return
        try:
            q = json.loads(self.rfile.read(n))
            data = base64.b64decode(q["image"].split(",", 1)[-1])
            if self.path == "/api/fields":
                with Desk.busy:
                    names = suggest(Desk.patram, data)
                self.say(dict(fields=names))
                return
            fields = [str(f)[:120] for f in q["fields"]][: Desk.most]
            with Desk.busy:
                case, page, clean = check(
                    Desk.patram, data, fields, step=lambda t: setattr(Desk, "now", t)
                )  # one page at a time
            url = lambda b: "data:image/jpeg;base64," + base64.b64encode(b).decode()
            self.say(dict(case, id="own", image=url(page), clean=dict(case["clean"], image=url(clean))))
        except (ValueError, KeyError, TypeError) as e:
            self.say(dict(error=str(e)), 400)
        finally:
            Desk.now = "Waiting"

    def log_message(self, *a):
        pass


def serve(patram, host="127.0.0.1", port=7860):
    Desk.patram = patram
    ThreadingHTTPServer((host, port), functools.partial(Desk, directory=str(DEMO))).serve_forever()


if __name__ == "__main__":
    p = options(argparse.ArgumentParser(description=__doc__))
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=7860)
    a = p.parse_args()
    model = connect(a.url, a.model, a.local, a.int8)
    print(f"Open http://{a.host}:{a.port}", flush=True)
    serve(model, a.host, a.port)
