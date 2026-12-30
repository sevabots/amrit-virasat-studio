# -*- coding: utf-8 -*-
"""
youtube_upload.py — 📤 ਸਿੱਧਾ YouTube ਉੱਤੇ (ਵਿਕਲਪਿਕ, ਤੁਹਾਡੇ ਆਪਣੇ ਖਾਤੇ ਦੀ ਇਜਾਜ਼ਤ ਨਾਲ)            2026-11-22
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Until now 📤 Share made correctly formatted files and opened the upload page; you uploaded by hand. This sends a
video to YouTube with the official YouTube Data API v3 (videos.insert, resumable upload), from your own
Google Cloud project — the Studio has no server and no account of its own.

One-time setup (5 minutes, free): console.cloud.google.com → a project → enable "YouTube Data API v3" →
OAuth consent screen (External, add yourself as a test user) → Credentials → OAuth client ID → "Desktop app" →
download the JSON. In the Studio: 📤 Share → ▶️ YouTube → 🔑 Connect → choose that JSON → your browser asks
Google for permission (scope youtube.upload only: it can upload, it cannot delete or read your other data).

  connect(client_json)          OAuth for installed apps: browser + a one-time local address 127.0.0.1:<port>,
                                with PKCE; the refresh token goes to the macOS Keychain (model_hub's key store)
  upload(path, meta, progress)  resumable upload in 8 MB pieces; a broken connection resumes where it stopped
  set_thumbnail(video_id, img)  optional
  disconnect()                  forgets the token

Privacy: the video goes up as **private** unless you choose otherwise (the API's own default is public).
"Made for kids" must be answered (YouTube law, COPPA). YouTube's daily quota for a new project allows about
100 uploads a day (docs checked 2026-11-22: developers.google.com/youtube/v3/docs/videos/insert).
Standard library only.
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMB_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
CHANNEL_URL = "https://www.googleapis.com/youtube/v3/channels"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"
KEY_TOKEN = "youtube_refresh_token"
KEY_CLIENT = "youtube_client"
CHUNK = 8 * 1024 * 1024
PRIVACY = {"private": "🔒 ਨਿੱਜੀ · private", "unlisted": "🔗 link ਵਾਲੇ · unlisted", "public": "🌍 ਸਭ ਲਈ · public"}
CATEGORIES = {"10": "Music", "22": "People & Blogs", "27": "Education", "24": "Entertainment", "29": "Nonprofits & Activism"}

_access = {"token": None, "until": 0.0}


class YouTubeError(RuntimeError):
    pass


# ── key store (model_hub: macOS Keychain → ~/.amrit_virasat/keys.json, never the project folder) ──
def _hub():
    import model_hub
    return model_hub


def _get(name):
    try:
        return _hub().get_key(name) or ""
    except Exception:
        return ""


def _set(name, value):
    _hub().set_key(name, value)


def is_connected() -> bool:
    return bool(_get(KEY_TOKEN) and _get(KEY_CLIENT))


def disconnect() -> None:
    _set(KEY_TOKEN, "")
    _access.update(token=None, until=0.0)


def read_client(path: str) -> dict:
    """The 'Desktop app' OAuth client JSON from Google Cloud → {client_id, client_secret}."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    d = d.get("installed") or d.get("web") or d
    if not d.get("client_id") or not d.get("client_secret"):
        raise YouTubeError("ਇਹ OAuth client ਫ਼ਾਈਲ ਨਹੀਂ · not an OAuth client JSON (client_id / client_secret missing)")
    return {"client_id": d["client_id"], "client_secret": d["client_secret"]}


def _post_form(url, fields: dict, timeout=60) -> dict:
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise YouTubeError(f"Google: {e.code} {e.read().decode(errors='replace')[:300]}")


# ═════════════════════════════════════════════════════════════════════════════
#  🔑 Connect (OAuth 2.0 for installed apps, PKCE, loopback redirect)
# ═════════════════════════════════════════════════════════════════════════════
def connect(client_json: str, open_browser=webbrowser.open, timeout: float = 300) -> dict:
    """Ask Google for permission in the browser; keep the refresh token. → {"ok", "channel"}"""
    cl = read_client(client_json)
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            ok = "code" in got and got.get("state") == state
            body = ("<h2>✅ Amrit Virasat Studio ਜੁੜ ਗਿਆ · connected. ਇਹ ਸਫ਼ਾ ਬੰਦ ਕਰ ਦਿਓ · you can close this tab.</h2>" if ok
                    else "<h2>❌ ਇਜਾਜ਼ਤ ਨਹੀਂ ਮਿਲੀ · permission not given.</h2>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    redirect = f"http://127.0.0.1:{port}"
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": cl["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
        "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
        "access_type": "offline", "prompt": "consent"})
    th = threading.Thread(target=lambda: srv.handle_request(), daemon=True)
    srv.timeout = timeout
    th.start()
    open_browser(url)
    th.join(timeout)
    srv.server_close()
    if got.get("state") != state or "code" not in got:
        raise YouTubeError("ਇਜਾਜ਼ਤ ਨਹੀਂ ਮਿਲੀ ਜਾਂ ਸਮਾਂ ਮੁੱਕ ਗਿਆ · permission not given or timed out"
                           + (f" ({got.get('error')})" if got.get("error") else ""))
    tok = _post_form(TOKEN_URL, {"code": got["code"], "client_id": cl["client_id"], "client_secret": cl["client_secret"],
                                 "redirect_uri": redirect, "grant_type": "authorization_code", "code_verifier": verifier})
    if not tok.get("refresh_token"):
        raise YouTubeError("Google ਨੇ refresh token ਨਹੀਂ ਦਿੱਤਾ · no refresh token returned")
    _set(KEY_CLIENT, json.dumps(cl))
    _set(KEY_TOKEN, tok["refresh_token"])
    _access.update(token=tok.get("access_token"), until=time.time() + float(tok.get("expires_in", 3000)) - 60)
    ch = None
    try:
        ch = channel_name()
    except Exception:
        pass
    return {"ok": True, "channel": ch}


def access_token() -> str:
    if _access["token"] and time.time() < _access["until"]:
        return _access["token"]
    rt, cl = _get(KEY_TOKEN), _get(KEY_CLIENT)
    if not rt or not cl:
        raise YouTubeError("ਪਹਿਲਾਂ YouTube ਜੋੜੋ (🔑 Connect) · connect YouTube first")
    cl = json.loads(cl)
    tok = _post_form(TOKEN_URL, {"refresh_token": rt, "client_id": cl["client_id"], "client_secret": cl["client_secret"],
                                 "grant_type": "refresh_token"})
    if not tok.get("access_token"):
        raise YouTubeError("ਇਜਾਜ਼ਤ ਮੁੱਕ ਗਈ — ਦੁਬਾਰਾ ਜੋੜੋ · permission expired, connect again")
    _access.update(token=tok["access_token"], until=time.time() + float(tok.get("expires_in", 3000)) - 60)
    return tok["access_token"]


def _req(method, url, data=None, headers=None, timeout=120):
    h = {"Authorization": f"Bearer {access_token()}"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    return urllib.request.urlopen(req, timeout=timeout)


def channel_name() -> str | None:
    with _req("GET", CHANNEL_URL + "?part=snippet&mine=true") as r:
        d = json.loads(r.read().decode())
    items = d.get("items") or []
    return items[0]["snippet"]["title"] if items else None


# ═════════════════════════════════════════════════════════════════════════════
#  ⬆ Upload (resumable)
# ═════════════════════════════════════════════════════════════════════════════
def metadata(title, description="", tags=None, privacy="private", made_for_kids=None, category="10",
             language="pa") -> dict:
    if made_for_kids is None:
        raise YouTubeError("'ਬੱਚਿਆਂ ਲਈ ਬਣਾਈ?' ਦਾ ਜਵਾਬ ਜ਼ਰੂਰੀ ਹੈ · 'made for kids' must be answered")
    if privacy not in PRIVACY:
        raise YouTubeError(f"privacy: {privacy}")
    title = (title or "").strip()[:100] or "Amrit Virasat"
    return {"snippet": {"title": title, "description": (description or "")[:5000], "tags": [t.strip() for t in (tags or []) if t.strip()][:30],
                        "categoryId": str(category), "defaultLanguage": language, "defaultAudioLanguage": language},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": bool(made_for_kids), "embeddable": True}}


def _start_session(path: str, meta: dict) -> str:
    size = os.path.getsize(path)
    body = json.dumps(meta).encode()
    url = UPLOAD_URL + "?uploadType=resumable&part=snippet,status"
    try:
        with _req("POST", url, body, {"Content-Type": "application/json; charset=UTF-8",
                                      "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/*"}) as r:
            loc = r.headers.get("Location")
    except urllib.error.HTTPError as e:
        raise YouTubeError(f"YouTube: {e.code} {e.read().decode(errors='replace')[:400]}")
    if not loc:
        raise YouTubeError("YouTube ਨੇ upload ਪਤਾ ਨਹੀਂ ਦਿੱਤਾ · no upload address")
    return loc


def _ask_offset(loc: str, size: int) -> int:
    """After a break: how much YouTube already has."""
    try:
        with _req("PUT", loc, b"", {"Content-Range": f"bytes */{size}", "Content-Length": "0"}) as r:
            return size                                   # 200/201: already complete
    except urllib.error.HTTPError as e:
        if e.code == 308:
            rng = e.headers.get("Range")
            return int(rng.split("-")[1]) + 1 if rng else 0
        raise


def upload(path: str, meta: dict, progress=None, should_stop=None, retries: int = 6) -> dict:
    """→ {"id", "url", "privacy", "seconds"}. Resumes after a broken connection (up to `retries` times)."""
    size = os.path.getsize(path)
    if size == 0:
        raise YouTubeError("ਖ਼ਾਲੀ ਫ਼ਾਈਲ · empty file")
    t0 = time.time()
    loc = _start_session(path, meta)
    offset, fails = 0, 0
    with open(path, "rb") as f:
        while offset < size:
            if should_stop and should_stop():
                raise YouTubeError("ਰੋਕਿਆ · stopped (ਬਾਅਦ ਵਿੱਚ ਨਵੇਂ ਸਿਰਿਓਂ ਭੇਜਣਾ ਪਵੇਗਾ)")
            f.seek(offset)
            chunk = f.read(CHUNK)
            end = offset + len(chunk) - 1
            try:
                with _req("PUT", loc, chunk, {"Content-Range": f"bytes {offset}-{end}/{size}",
                                              "Content-Length": str(len(chunk))}, timeout=300) as r:
                    d = json.loads(r.read().decode() or "{}")
                    offset = size
                    vid = d.get("id")
                    if progress:
                        progress(100, "✅ YouTube")
                    return {"id": vid, "url": f"https://youtu.be/{vid}" if vid else None,
                            "privacy": (d.get("status") or {}).get("privacyStatus"), "seconds": round(time.time() - t0, 1)}
            except urllib.error.HTTPError as e:
                if e.code == 308:                              # piece accepted, more to come
                    rng = e.headers.get("Range")
                    offset = int(rng.split("-")[1]) + 1 if rng else offset + len(chunk)
                    fails = 0
                elif e.code in (500, 502, 503, 504):
                    fails += 1
                    if fails > retries:
                        raise YouTubeError(f"YouTube {e.code} — ਕਈ ਵਾਰ ਕੋਸ਼ਿਸ਼ ਕੀਤੀ · gave up after {retries} tries")
                    time.sleep(min(30, 2 ** fails * 0.1))
                    offset = _ask_offset(loc, size)
                else:
                    raise YouTubeError(f"YouTube {e.code}: {e.read().decode(errors='replace')[:400]}")
            except (urllib.error.URLError, socket.timeout, ConnectionError) as e:
                fails += 1
                if fails > retries:
                    raise YouTubeError(f"ਨੈੱਟ ਟੁੱਟਿਆ · connection lost: {e}")
                time.sleep(min(30, 2 ** fails * 0.1))
                offset = _ask_offset(loc, size)
            if progress:
                progress(int(100 * offset / size), f"⬆ YouTube {offset * 100 // size}% · {offset / 1e6:.0f}/{size / 1e6:.0f} MB")
    raise YouTubeError("upload ended without a video id")


def set_thumbnail(video_id: str, image: str) -> bool:
    data = Path(image).read_bytes()
    ctype = "image/png" if image.lower().endswith(".png") else "image/jpeg"
    try:
        with _req("POST", THUMB_URL + "?videoId=" + urllib.parse.quote(video_id), data, {"Content-Type": ctype}) as r:
            return r.status in (200, 201)
    except urllib.error.HTTPError as e:
        raise YouTubeError(f"thumbnail: {e.code} {e.read().decode(errors='replace')[:200]}")
