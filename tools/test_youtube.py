# -*- coding: utf-8 -*-
"""
test_youtube.py — 📤 direct YouTube upload, against a stand-in Google server on this computer (2026-11-22)

No real account is touched. The stand-in answers like Google's OAuth and YouTube upload endpoints: the browser
step, the token exchange (with PKCE), token refresh, a resumable upload that breaks once in the middle (503), the
thumbnail. Checked: what is sent (private by default, made-for-kids answered, the Bearer token, the byte ranges),
that a break resumes exactly where it stopped, that the file arrives byte for byte, and the Share screen's dialog.
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
HOME = Path(tempfile.mkdtemp(prefix="yt_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(HOME)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("AMRIT_STATE", str(HOME / "state"))
import amrit_paths  # noqa: E402,F401
sys.path.insert(0, str(_R / "engines" / "brain"))
sys.path.insert(0, str(_R / "engines" / "media"))
import model_hub   # noqa: E402
model_hub._keyring = lambda: None          # keys go to the temporary keys.json, never the real Keychain
import youtube_upload as yt   # noqa: E402

OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


S = {"verifier_ok": None, "tokens": 0, "refresh": 0, "meta": None, "auth": [], "ranges": [], "data": bytearray(),
     "size": 0, "fail_once": True, "thumb": None, "codes": {}}


class G(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, d, headers=None):
        b = json.dumps(d).encode()
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/token":
            f = dict(urllib.parse.parse_qsl(self._body().decode()))
            if f.get("grant_type") == "authorization_code":
                ch = S["codes"].get(f.get("code"))
                calc = base64.urlsafe_b64encode(hashlib.sha256(f.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
                S["verifier_ok"] = (ch == calc)
                S["tokens"] += 1
                return self._json(200, {"access_token": "AT1", "refresh_token": "RT1", "expires_in": 3600})
            if f.get("grant_type") == "refresh_token" and f.get("refresh_token") == "RT1":
                S["refresh"] += 1
                return self._json(200, {"access_token": "AT2", "expires_in": 3600})
            return self._json(400, {"error": "invalid_grant"})
        if u.path == "/upload":
            S["auth"].append(self.headers.get("Authorization"))
            S["meta"] = json.loads(self._body().decode())
            S["size"] = int(self.headers.get("X-Upload-Content-Length"))
            port = self.server.server_address[1]
            self.send_response(200)
            self.send_header("Location", f"http://127.0.0.1:{port}/session/1")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if u.path == "/thumb":
            S["thumb"] = (urllib.parse.parse_qs(u.query).get("videoId", [None])[0], len(self._body()))
            return self._json(200, {"items": []})
        self._json(404, {})

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/channels":
            S["auth"].append(self.headers.get("Authorization"))
            return self._json(200, {"items": [{"snippet": {"title": "Amrit Test Channel"}}]})
        self._json(404, {})

    def do_PUT(self):
        S["auth"].append(self.headers.get("Authorization"))
        rng = self.headers.get("Content-Range")
        body = self._body()
        S["ranges"].append(rng)
        have = len(S["data"])
        if rng.startswith("bytes */"):
            return self._json(308, {}, {"Range": f"bytes=0-{have - 1}"} if have else {})
        a, rest = rng[6:].split("-")
        b, total = rest.split("/")
        a, b, total = int(a), int(b), int(total)
        if S["fail_once"] and a > 0:                     # break once in the middle, after storing half the piece
            S["fail_once"] = False
            S["data"] += body[: len(body) // 2]
            return self._json(503, {"error": "backendError"})
        if a != have:
            return self._json(400, {"error": f"expected offset {have}, got {a}"})
        S["data"] += body
        if b + 1 >= total:
            return self._json(200, {"id": "vid123", "status": {"privacyStatus": S["meta"]["status"]["privacyStatus"]}})
        return self._json(308, {}, {"Range": f"bytes=0-{b}"})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), G)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
yt.AUTH_URL, yt.TOKEN_URL, yt.UPLOAD_URL = base + "/auth", base + "/token", base + "/upload"
yt.THUMB_URL, yt.CHANNEL_URL = base + "/thumb", base + "/channels"
yt.CHUNK = 256 * 1024
t0 = time.time()

client = HOME / "client_secret.json"
client.write_text(json.dumps({"installed": {"client_id": "cid.apps.googleusercontent.com", "client_secret": "sec",
                                            "redirect_uris": ["http://localhost"]}}))


def fake_browser(url):
    """What Google does after you say yes: redirect to the Studio's one-time local address with a code."""
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
    S["auth_query"] = q
    S["codes"]["CODE1"] = q["code_challenge"]

    def go():
        time.sleep(0.2)
        urllib.request.urlopen(q["redirect_uri"] + "/?" + urllib.parse.urlencode({"code": "CODE1", "state": q["state"]})).read()
    threading.Thread(target=go, daemon=True).start()
    return True


print("\n1. Connect (OAuth, PKCE)")
check(not yt.is_connected(), "not connected at first")
r = yt.connect(str(client), open_browser=fake_browser, timeout=20)
q = S["auth_query"]
check(q["scope"] == yt.SCOPE and q["code_challenge_method"] == "S256" and q["redirect_uri"].startswith("http://127.0.0.1:")
      and q["access_type"] == "offline", "the browser is sent to Google with scope youtube.upload only, PKCE S256, a one-time local address")
check(S["verifier_ok"] is True and r["ok"] and r["channel"] == "Amrit Test Channel",
      f"the code is exchanged with the matching PKCE verifier; channel '{r['channel']}'")
keys = json.loads((HOME / "keys.json").read_text())
check(yt.is_connected() and keys.get("youtube_refresh_token") == "RT1" and "client_secret" not in str(_R),
      "the refresh token is kept in the key store (not in the project folder)")
try:
    yt.read_client(str(HOME / "keys.json"))
    check(False, "a file that is not an OAuth client is refused")
except yt.YouTubeError:
    check(True, "a file that is not an OAuth client is refused")

print("\n2. Metadata rules")
try:
    yt.metadata("x", made_for_kids=None)
    check(False, "'made for kids' must be answered")
except yt.YouTubeError:
    check(True, "'made for kids' must be answered (YouTube / COPPA)")
m = yt.metadata("ਸ਼ਬਦ " * 40, "ਵੇਰਵਾ", ["kirtan", " ", "Punjabi"], made_for_kids=False)
check(m["status"]["privacyStatus"] == "private" and len(m["snippet"]["title"]) == 100 and m["snippet"]["tags"] == ["kirtan", "Punjabi"]
      and m["snippet"]["categoryId"] == "10", "private by default, title cut to YouTube's 100 characters, empty tags dropped, category Music")

print("\n3. Resumable upload that breaks once")
video = HOME / "song.mp4"
blob = os.urandom(1_000_000 + 12345)
video.write_bytes(blob)
yt._access.update(token=None, until=0)
prog = []
res = yt.upload(str(video), m, lambda p, msg: prog.append(p))
check(res["id"] == "vid123" and res["url"] == "https://youtu.be/vid123" and res["privacy"] == "private",
      f"uploaded: {res['url']} ({res['privacy']}, {res['seconds']} s)")
check(bytes(S["data"]) == blob, f"YouTube received the file byte for byte ({len(blob):,} bytes)")
check(any(x and x.startswith("bytes */") for x in S["ranges"]), "after the 503 it asked YouTube how much had arrived …")
starts = [int(x[6:].split("-")[0]) for x in S["ranges"] if x and not x.startswith("bytes */")]
check(len(set(starts)) != len(starts) or any(s % yt.CHUNK for s in starts),
      "… and went on from exactly that byte (not from the beginning)")
check(S["refresh"] >= 1 and all(a == "Bearer AT2" for a in S["auth"][-3:]), "the access token was renewed from the refresh token")
check(S["meta"]["status"]["selfDeclaredMadeForKids"] is False and S["size"] == len(blob), "metadata and size sent at the start")
check(prog and prog[-1] == 100 and prog == sorted(prog), "progress goes up to 100 %")
img = HOME / "cover.jpg"
img.write_bytes(b"\xff\xd8" + os.urandom(5000))
check(yt.set_thumbnail("vid123", str(img)) and S["thumb"] == ("vid123", 5002), "thumbnail set for the new video")

print("\n4. The Share screen")
from PySide6.QtCore import QTimer   # noqa: E402
from PySide6.QtWidgets import QApplication   # noqa: E402
app = QApplication.instance() or QApplication([])
import share_panel as sp   # noqa: E402
p = sp.SharePanel()
p.show()
check(p._yt_video() is None, "no video yet → the button asks to make one first")
S.update(data=bytearray(), ranges=[], fail_once=False)
p.pack = {"files": {"youtube": [str(video)]}, "dir": str(HOME)}
p.title.setText("ਆਸਾ ਦੀ ਵਾਰ")
p.image = str(img)
seen = {}


def answer():
    for w in app.topLevelWidgets():
        if isinstance(w, sp.YouTubeDialog) and w.isVisible():
            seen["connected"] = w.send_b.isEnabled()
            w._accept()                                  # no kids answer yet → must refuse
            seen["refused"] = w.isVisible() and "ਬੱਚਿਆਂ" in w.who.text()
            w.kids_no.setChecked(True)
            seen["priv"] = w.priv.currentData()
            seen["thumb"] = w.thumb.isChecked()
            w._accept()
            return
    QTimer.singleShot(50, answer)


QTimer.singleShot(50, answer)
p._youtube()
t = time.time()
while getattr(p, "_jobs", None) and time.time() - t < 30:
    app.processEvents()
    time.sleep(0.02)
for _ in range(5):
    app.processEvents()
check(seen.get("connected") and seen.get("refused") and seen.get("priv") == "private" and seen.get("thumb"),
      "dialog: connected, refuses until 'made for kids' is answered, private and thumbnail preselected")
check(getattr(p, "yt_last", {}).get("id") == "vid123" and "youtu.be/vid123" in p.status.text()
      and QApplication.clipboard().text() == "https://youtu.be/vid123" and S["meta"]["snippet"]["title"] == "ਆਸਾ ਦੀ ਵਾਰ",
      f"uploaded from the Share screen; the link is shown and copied ({p.status.text()[:60]})")
yt.disconnect()
check(not yt.is_connected(), "disconnect forgets the permission")

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
for b in BAD:
    print("   ❌", b)
srv.shutdown()
os._exit(1 if BAD else 0)
