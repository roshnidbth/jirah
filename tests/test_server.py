"""Patram behind an OpenAI-compatible address, tried with a small stand-in server."""

import base64, json, math, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import cv2, numpy as np
from jirah.check import as_field, suggest
from jirah.patram import Ask, Patram, Reply, point_in

SEEN = []


class StandIn(BaseHTTPRequestHandler):
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(q)
        piece = lambda t, p, other: dict(
            token=t,
            logprob=math.log(p),
            top_logprobs=[dict(token=t, logprob=math.log(p)), dict(token=other, logprob=math.log(1 - p))],
        )
        body = json.dumps(
            dict(
                choices=[
                    dict(
                        message=dict(content="4842.00<|im_end|>"),
                        logprobs=dict(
                            content=[
                                piece("48", 0.9, "49"),
                                piece("42.00", 0.6, "47.00"),
                                piece("<|im_end|>", 0.8, "."),
                            ]
                        ),
                    )
                ]
            )
        ).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def test_text_and_probabilities_arrive():
    server = HTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    im = np.full((60, 90, 3), 200, np.uint8)
    r = Patram(f"http://127.0.0.1:{server.server_port}/v1").many(
        im, [Ask("What is the total?", 32), Ask("Point to the total.", 48, stop='">')]
    )
    server.shutdown()
    assert [x.text for x in r] == ["4842.00"] * 2
    assert abs(r[0].low - 0.6) < 1e-9 and abs(r[0].end - 0.8) < 1e-9
    assert r[0].shaky() == [["42.00", 0.6, "47.00", 0.4]]
    ask = next(q for q in SEEN if q["max_tokens"] == 32)
    assert ask["temperature"] == 0 and ask["messages"][0]["content"][0]["type"] == "image_url"
    sent = cv2.imdecode(
        np.frombuffer(base64.b64decode(ask["messages"][0]["content"][0]["image_url"]["url"].split(",")[1]), np.uint8), 1
    )
    assert (sent == im).all()
    assert any(q.get("stop") == ['">'] for q in SEEN)


def test_points_are_scaled_to_the_page():
    assert point_in('<points coords="1 1 367 623">total</points>', 1000, 2000) == (367, 1246)
    assert point_in("NOT ON PAGE", 1000, 2000) is None


def test_questions_and_field_names():
    assert as_field("What is the due date?") == dict(ask="due date")
    assert as_field("IFSC code") == dict(ask="IFSC code")
    assert as_field("How many units were used?") == dict(question="How many units were used?")


def test_proposed_fields():
    class Names:
        def __init__(self, text):
            self.text = text

        def many(self, image, asks):
            return [Reply(self.text)]

    page = cv2.imencode(".png", np.full((60, 90, 3), 200, np.uint8))[1].tobytes()
    assert suggest(Names('```json\n["Account No.", "IFSC", "account no.", "Name  of holder:"]\n```'), page) == [
        "Account No",
        "IFSC",
        "Name of holder",
    ]
    assert suggest(Names('["Date", "Tot'), page) == ["Date"]
    assert suggest(Names("none"), page) == []
