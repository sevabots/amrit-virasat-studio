# -*- coding: utf-8 -*-
"""
fake_model_servers.py — tiny local HTTP servers that answer like the model APIs the Studio talks to
(OpenAI-compatible, Ollama, Gemini Interactions, Anthropic). Used by test_model_hub.py and
test_gui_models.py so no real model, key or network is needed.
"""
import base64
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def png_bytes(w=8, h=8, color=(200, 120, 40)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "PNG")
    return b.getvalue()


PNG = png_bytes()
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200


class Fake:
    def __init__(self, name, port=0):
        self.name, self.log, self.mode = name, [], "ok"
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, obj=None, raw=None, ctype="application/json"):
                data = raw if raw is not None else json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                hd = {k.lower(): v for k, v in self.headers.items()}
                outer.log.append(("GET", self.path, hd, None))
                code, obj, raw = outer.handle("GET", self.path, hd, None)
                self._send(code, obj, raw, "application/octet-stream" if raw is not None else "application/json")

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
                hd = {k.lower(): v for k, v in self.headers.items()}
                outer.log.append(("POST", self.path, hd, body))
                code, obj, raw = outer.handle("POST", self.path, hd, body)
                self._send(code, obj, raw)

        self.srv = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def url(self, suffix=""):
        return f"http://127.0.0.1:{self.port}{suffix}"

    def posts(self, frag=""):
        return [b for (m, p, h, b) in self.log if m == "POST" and frag in p]

    def handle(self, method, path, headers, body):
        raise NotImplementedError


class OpenAIFake(Fake):
    models = ["small-model", "big-model"]

    def handle(self, method, path, headers, body):
        if self.mode == "down":
            return 503, {"error": {"message": "down"}}, None
        if path.endswith("/models"):
            return 200, {"data": [{"id": m} for m in self.models]}, None
        if path.endswith("/chat/completions"):
            if self.mode == "fail":
                return 500, {"error": {"message": "busy"}}, None
            last = body["messages"][-1]["content"]
            if self.mode == "loop" and body.get("repetition_penalty", 0) < 1.3:
                txt = "ਸੰਗੀਤ " * 12
            elif "JSON" in json.dumps(body["messages"]):
                txt = 'Here: {"raag": "Bhairavi", "ok": true}'
            else:
                txt = f"<think>hmm</think>{self.name} says: {last[:30]}"
            return 200, {"choices": [{"message": {"content": txt}}]}, None
        if path.endswith("/images/generations"):
            return 200, {"data": [{"b64_json": base64.b64encode(PNG).decode()}]}, None
        return 404, {"error": "no"}, None


class OllamaFake(Fake):
    def handle(self, method, path, headers, body):
        if path == "/api/tags":
            return 200, {"models": [{"name": "llama3:8b"}, {"name": "qwen3.5:9b"}]}, None
        if path == "/api/chat":
            return 200, {"message": {"content": f"ollama[{body['model']}] ok"}}, None
        return 404, {}, None


class GeminiFake(Fake):
    def handle(self, method, path, headers, body):
        if headers.get("x-goog-api-key") != "G-KEY":
            return 403, {"error": {"message": "API key not valid"}}, None
        if method == "GET" and path.startswith("/v1beta/models"):
            return 200, {"models": [{"name": "models/gemini-3.8-flash"}, {"name": "models/gemini-nano-banana-2.1"},
                                    {"name": "models/gemini-omni-1.1-flash"}]}, None
        if method == "GET" and path.startswith("/v1beta/files/vid123:download"):
            return 200, None, MP4
        if method == "GET" and path.startswith("/v1beta/files/vid123"):
            self.polls = getattr(self, "polls", 0) + 1
            return 200, {"name": "files/vid123", "state": "ACTIVE" if self.polls > 1 else "PROCESSING"}, None
        if path == "/v1beta/interactions":
            fmt = (body.get("response_format") or {}).get("type")
            if fmt == "image":
                c = [{"type": "text", "text": "here"},
                     {"type": "image", "mime_type": "image/png", "data": base64.b64encode(PNG).decode()}]
            elif fmt == "video":
                if self.mode == "uri":
                    c = [{"type": "video", "mime_type": "video/mp4",
                          "uri": "https://generativelanguage.googleapis.com/v1beta/files/vid123"}]
                else:
                    c = [{"type": "video", "mime_type": "video/mp4", "data": base64.b64encode(MP4).decode()}]
            else:
                c = [{"type": "thought", "text": "(hidden)"}, {"type": "text", "text": "Gemini: " + str(body["input"])[:40]}]
            return 200, {"id": "int_1", "steps": [{"type": "user_input"}, {"type": "model_output", "content": c}]}, None
        return 404, {}, None


class ClaudeFake(Fake):
    def handle(self, method, path, headers, body):
        if headers.get("x-api-key") != "A-KEY" or not headers.get("anthropic-version"):
            return 401, {"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}}, None
        if path == "/v1/models?limit=100":
            return 200, {"data": [{"id": "claude-sonnet-5-5"}]}, None
        if path == "/v1/messages":
            return 200, {"content": [{"type": "text", "text": f"Claude: {body['messages'][-1]['content'][:20]}"}]}, None
        return 404, {}, None
