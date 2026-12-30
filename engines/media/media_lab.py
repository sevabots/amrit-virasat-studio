# -*- coding: utf-8 -*-
"""
media_lab.py — 🎞 Media Lab: link ਤੋਂ ਲਿਆਓ, ਆਵਾਜ਼↔ਲਿਖਤ, ਸਾਰ, ਵੀਡੀਓ ਸੰਪਾਦਨ (2026-10-27)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਸਭ ਕੁਝ open-source ਔਜ਼ਾਰਾਂ ਉੱਤੇ (2026-10 ਵਿੱਚ ਪਰਖ ਕੇ ਚੁਣੇ):

  ⬇ link ਤੋਂ   yt-dlp — YouTube, Instagram, Facebook, TikTok, X, SoundCloud ਸਮੇਤ 1800+ ਸਾਈਟਾਂ.
               yt-dlp ਨੂੰ Python 3.10+ ਚਾਹੀਦਾ ਹੈ (Studio ਦਾ .venv 3.9 ਹੈ), ਇਸ ਲਈ ਇਹ ਵੱਖਰੇ
               ਪ੍ਰੋਗਰਾਮ ਵਜੋਂ ਚੱਲਦਾ ਹੈ:  brew install yt-dlp deno   (YouTube ਲਈ deno ਜ਼ਰੂਰੀ ਹੈ)
  📝 ਆਵਾਜ਼→ਲਿਖਤ  1) AI4Bharat IndicConformer — ਪੰਜਾਬੀ ਲਈ ਸਭ ਤੋਂ ਸਹੀ (WER ≈ 15%), .venv_indicf5 ਵਿੱਚ
               2) faster-whisper — ਕਈ ਭਾਸ਼ਾਵਾਂ, ਸਮੇਂ ਸਮੇਤ; ਪੰਜਾਬੀ ਕਈ ਵਾਰ ਦੇਵਨਾਗਰੀ ਵਿੱਚ ਦਿੰਦਾ ਹੈ → ਗੁਰਮੁਖੀ ਕੀਤਾ ਜਾਂਦਾ
               ਨਤੀਜਾ: .txt + .srt (subtitles) + .json
  🗣 ਲਿਖਤ→ਆਵਾਜ਼  book pipeline ਦੇ narrators (gtts / mms_local / omnivoice / gemini / edge) —
               ਉਹੀ Python ਜਿਸ ਵਿੱਚ ਤੁਹਾਡੀਆਂ ਆਡੀਓਬੁੱਕਾਂ ਬਣਦੀਆਂ ਹਨ; ਹਰ ਵਾਕ ਦਾ ਸਮਾਂ → ਆਪੇ subtitles
  🧾 ਸਾਰ       virasat_brain (agy → Qwythos → Ollama). ਕੋਈ AI ਨਾ ਚੱਲੇ ਤਾਂ ਮੁੱਖ ਵਾਕ ਚੁਣ ਕੇ ਸਾਰ
               (ਸਾਫ਼ ਲਿਖਿਆ ਜਾਂਦਾ ਹੈ ਕਿ ਕਿਹੜਾ ਤਰੀਕਾ ਵਰਤਿਆ)
  🎬 ਵੀਡੀਓ     ffmpeg: ਕੱਟੋ, ਵਿੱਚੋਂ ਹਟਾਓ, ਜੋੜੋ, ਆਕਾਰ (YouTube/Shorts/ਚੌਰਸ), ਰਫ਼ਤਾਰ, ਘੁਮਾਓ, ਆਵਾਜ਼,
               ਸੰਗੀਤ ਮਿਲਾਓ/ਬਦਲੋ, fade, ਗੁਰਮੁਖੀ ਸਿਰਲੇਖ, subtitles, ਚੁੱਪ ਹਿੱਸੇ ਹਟਾਓ, scene ਲੱਭੋ, frames
  🎞 ਆਵਾਜ਼→ਵੀਡੀਓ  ਤਸਵੀਰ/ਰੰਗ + ਲਹਿਰਾਂ + ਸਿਰਲੇਖ + subtitles;  ਲਿਖਤ→ਵੀਡੀਓ = ਲਿਖਤ→ਆਵਾਜ਼ + ਸਲਾਈਡਾਂ

ਹਰ ਕੰਮ ਨਵੀਂ ਫਾਈਲ ਬਣਾਉਂਦਾ ਹੈ (ਅਸਲ ਕਦੇ ਨਹੀਂ ਬਦਲਦੀ). ਨਤੀਜੇ: ROOT/media_library/
ਸਿਰਫ਼ ਉਹੀ ਸਮੱਗਰੀ ਲਿਆਓ ਜਿਸ ਦੀ ਤੁਹਾਨੂੰ ਇਜਾਜ਼ਤ ਹੈ (ਆਪਣੀ, ਖੁੱਲ੍ਹੀ license, ਜਾਂ ਨਿੱਜੀ ਵਰਤੋਂ ਲਈ).

CLI:  python3 engines/media/media_lab.py status
      python3 engines/media/media_lab.py download <url> [audio|video]
      python3 engines/media/media_lab.py transcribe <file> [pa|hi|en|auto]
      python3 engines/media/media_lab.py summarize <file>
"""
# ── ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ ਲੱਭੋ ਤਾਂ ਜੋ ਇਹ ਫਾਈਲ ਕਿਤੋਂ ਵੀ ਸਿੱਧੀ ਚੱਲੇ (2026-10 ਢਾਂਚਾ, amrit_paths.py ਵੇਖੋ) ──
import os as _amrit_os, sys as _amrit_sys
_amrit_root = _amrit_os.path.dirname(_amrit_os.path.abspath(__file__))
while not _amrit_os.path.exists(_amrit_os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != _amrit_os.path.dirname(_amrit_root):
    _amrit_root = _amrit_os.path.dirname(_amrit_root)
if _amrit_root not in _amrit_sys.path:
    _amrit_sys.path.insert(0, _amrit_root)
import amrit_paths  # noqa: E402,F401
# ─────────────────────────────────────────────────────────────────────────────────────────
# ਸਿਰਫ਼ standard library ਉੱਪਰ: ਇਹ ਫਾਈਲ ਦੂਜੇ Python (TTS / IndicConformer worker) ਵਿੱਚ ਵੀ ਚੱਲਦੀ ਹੈ.
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = amrit_paths.ROOT
LIB = ROOT / "media_library"
FONTS = ROOT / "assets" / "fonts"
FONT_REG = FONTS / "MuktaMahee-Regular.ttf"
FONT_BOLD = FONTS / "MuktaMahee-Bold.ttf"

if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"

SIZES = {                                   # ਨਾਮ → (ਚੌੜਾਈ, ਉਚਾਈ)
    "youtube": (1920, 1080), "hd720": (1280, 720), "shorts": (1080, 1920),
    "square": (1080, 1080), "whatsapp": (1280, 720),
}
SIZE_LABELS = {"youtube": "YouTube 16:9 (1920×1080)", "hd720": "HD 720p (1280×720)",
               "shorts": "Shorts / Reels / TikTok 9:16", "square": "ਚੌਰਸ 1:1 (Instagram)",
               "whatsapp": "WhatsApp (ਛੋਟੀ ਫਾਈਲ)"}
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")
AUDIO_EXT = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aiff")


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _slug(s, n=60):
    s = re.sub(r"[\\/:*?\"<>|\s]+", "_", str(s).strip())
    return s.strip("._")[:n] or "media"


def _out(kind, stem, ext):
    d = LIB / kind
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{_slug(stem)}_{time.strftime('%Y%m%d-%H%M%S')}{ext}"


def _run(cmd, timeout=None):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(str(cmd[0])).name}: " + (r.stderr or r.stdout).strip()[-700:])
    return r


def fmt_time(s):
    s = max(0.0, float(s))
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h}:{m:02d}:{s % 60:05.2f}" if h else f"{m}:{s % 60:05.2f}"


def parse_time(t):
    """'1:23.5' / '83.5' / '0:01:23' → ਸਕਿੰਟ."""
    if isinstance(t, (int, float)):
        return float(t)
    t = str(t).strip()
    if not t:
        return 0.0
    parts = [float(x) for x in t.replace(",", ".").split(":")]
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


# ═════════════════════════════════════════════════════════════════════════════
#  0. ਕਿਹੜਾ ਔਜ਼ਾਰ ਤਿਆਰ ਹੈ
# ═════════════════════════════════════════════════════════════════════════════
_CACHE = {}


def _py_has(py, code, timeout=90):
    key = (py, code)
    if key not in _CACHE:
        try:
            _CACHE[key] = subprocess.run([py, "-c", code], capture_output=True, timeout=timeout).returncode == 0
        except Exception:
            _CACHE[key] = False
    return _CACHE[key]


def helper_pythons():
    """ਦੂਜੇ Python ਜੋ ਕੰਮ ਆ ਸਕਦੇ ਹਨ (ਪਹਿਲਾਂ torch ਵਾਲਾ .venv_indicf5)."""
    out = []
    for p in (ROOT / ".venv_indicf5" / "bin" / "python", Path("/opt/homebrew/bin/python3"),
              Path("/usr/local/bin/python3"), Path("/usr/bin/python3")):
        if p.exists() and os.path.realpath(str(p)) != os.path.realpath(sys.executable) and str(p) not in out:
            out.append(str(p))
    return out


def ytdlp_cmd():
    """yt-dlp ਚਲਾਉਣ ਦੀ ਕਮਾਂਡ: ਵੱਖਰਾ ਪ੍ਰੋਗਰਾਮ (brew) ਜਾਂ ਕਿਸੇ Python 3.10+ ਵਿੱਚ module."""
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    for py in [sys.executable] + helper_pythons():
        if _py_has(py, "import sys, yt_dlp; assert sys.version_info >= (3, 10)"):
            return [py, "-m", "yt_dlp"]
    return None


def stt_engines():
    """[(engine, ਕਿਹੜਾ Python)] — ਤਿਆਰ STT."""
    out = []
    code_ic = ("import onnxruntime, torch, torchaudio, transformers, os, glob; "
               "assert glob.glob(os.path.expanduser('~/.cache/huggingface/hub/models--ai4bharat--indic-conformer-600m-multilingual/snapshots/*/'))")
    for py in helper_pythons()[:1]:
        if _py_has(py, code_ic, timeout=120):
            out.append(("indicconformer", py))
    try:
        import importlib.util
        if importlib.util.find_spec("faster_whisper"):
            out.append(("whisper", sys.executable))
    except Exception:
        pass
    if not any(e == "whisper" for e, _ in out):
        for py in helper_pythons():
            if _py_has(py, "import faster_whisper"):
                out.append(("whisper", py))
                break
    return out


def status():
    """ਹਰ ਹਿੱਸੇ ਦਾ ਹਾਲ + ਕਿਵੇਂ ਲਾਉਣਾ."""
    st = {}
    st["ffmpeg"] = (bool(shutil.which("ffmpeg")), "ਵੀਡੀਓ/ਆਵਾਜ਼ ਦੇ ਸਾਰੇ ਕੰਮ", "brew install ffmpeg")
    y = ytdlp_cmd()
    st["yt-dlp"] = (bool(y), "link ਤੋਂ ਲਿਆਉਣਾ", "brew install yt-dlp")
    st["deno"] = (bool(shutil.which("deno")), "YouTube ਲਈ yt-dlp ਨੂੰ ਚਾਹੀਦਾ (2025-11 ਤੋਂ)", "brew install deno")
    eng = dict(stt_engines())
    st["IndicConformer"] = ("indicconformer" in eng, "ਪੰਜਾਬੀ ਆਵਾਜ਼→ਲਿਖਤ (ਸਭ ਤੋਂ ਸਹੀ)",
                            ".venv_indicf5/bin/python -m pip install onnxruntime  +  huggingface.co ਤੇ "
                            "ai4bharat/indic-conformer-600m-multilingual ਦੀ access ਮੰਗੋ, ਫਿਰ: "
                            ".venv_indicf5/bin/huggingface-cli login")
    st["faster-whisper"] = ("whisper" in eng, "ਆਵਾਜ਼→ਲਿਖਤ (ਕਈ ਭਾਸ਼ਾਵਾਂ, ਸਮੇਂ ਸਮੇਤ)",
                            ".venv/bin/python -m pip install faster-whisper")
    try:
        from virasat_brain import available
        b = available()
    except Exception:
        b = None
    st["AI ਦਿਮਾਗ਼"] = (bool(b), f"ਸਾਰ ਲਈ ({b})" if b else "ਸਾਰ ਲਈ (ਨਹੀਂ ਚੱਲ ਰਿਹਾ → ਮੁੱਖ-ਵਾਕ ਸਾਰ)",
                        "Qwythos (:8092) ਜਾਂ ollama serve")
    return st


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਜਾਣਕਾਰੀ
# ═════════════════════════════════════════════════════════════════════════════
def probe(path):
    """ffprobe → {duration, width, height, fps, has_video, has_audio, size_mb}."""
    r = _run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)], 60)
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"
              and s.get("disposition", {}).get("attached_pic", 0) == 0), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    fps = 0.0
    if v and v.get("avg_frame_rate", "0/0") != "0/0":
        n, m = v["avg_frame_rate"].split("/")
        fps = float(n) / float(m) if float(m) else 0.0
    return {"duration": float(d.get("format", {}).get("duration", 0) or 0),
            "width": int(v["width"]) if v else 0, "height": int(v["height"]) if v else 0,
            "fps": round(fps, 2), "has_video": bool(v), "has_audio": bool(a),
            "size_mb": round(os.path.getsize(path) / 1e6, 2)}


def load_mono16k(path, max_seconds=None):
    """ਕੋਈ ਵੀ ਫਾਈਲ → 16 kHz mono float32 (numpy)."""
    import numpy as np
    cmd = [FFMPEG, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    if max_seconds:
        cmd[3:3] = ["-t", str(max_seconds)]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "ignore")[-400:])
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


# ═════════════════════════════════════════════════════════════════════════════
#  2. ⬇ Link ਤੋਂ ਲਿਆਓ (yt-dlp)
# ═════════════════════════════════════════════════════════════════════════════
def download(url, kind="video", quality="1080", subtitles=True, playlist=False, progress=None, out_dir=None):
    """
    kind: "video" (mp4) | "audio" (mp3). Returns {"files": [...], "subs": [...], "title"}.
    YouTube ਲਈ deno ਚਾਹੀਦਾ ਹੈ; ਬਾਕੀ ਸਾਈਟਾਂ ਲਈ ਨਹੀਂ.
    """
    y = ytdlp_cmd()
    if not y:
        raise RuntimeError("yt-dlp ਨਹੀਂ ਮਿਲਿਆ. Terminal ਵਿੱਚ ਇੱਕ ਵਾਰ: brew install yt-dlp deno")
    out_dir = Path(out_dir or (LIB / "downloads"))
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = y + ["--newline", "--progress", "--no-colors", "--no-mtime",
               "-o", str(out_dir / "%(title).80s [%(id)s].%(ext)s"),
               "--print", "after_move:FILE:%(filepath)s", "--print", "TITLE:%(title)s",
               "--ffmpeg-location", os.path.dirname(shutil.which("ffmpeg") or "/usr/bin/ffmpeg")]
    cmd += ["--yes-playlist"] if playlist else ["--no-playlist"]
    if kind == "audio":
        cmd += ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0", "--embed-metadata"]
    else:
        q = int(quality) if str(quality).isdigit() else 1080
        cmd += ["-f", f"bv*[height<={q}][ext=mp4]+ba[ext=m4a]/bv*[height<={q}]+ba/b[height<={q}]/b",
                "--merge-output-format", "mp4", "--embed-metadata"]
    if subtitles:
        cmd += ["--write-subs", "--write-auto-subs", "--sub-langs", "pa.*,hi.*,en.*",
                "--convert-subs", "srt", "--ignore-errors"]
    cmd.append(url)
    _say(progress, 1, "⬇ ਸ਼ੁਰੂ…")
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    files, title, tail = [], "", []
    pct_re = re.compile(r"\[download\]\s+([\d.]+)%")
    for line in p.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-25:]
        if line.startswith("FILE:"):
            files.append(line[5:])
        elif line.startswith("TITLE:"):
            title = line[6:]
        else:
            m = pct_re.search(line)
            if m:
                _say(progress, min(97, float(m.group(1))), "⬇ " + line.replace("[download]", "").strip()[:90])
    rc = p.wait()
    files = [f for f in files if os.path.exists(f)]
    subs = sorted(str(s) for f in files for s in Path(f).parent.glob(Path(f).stem + "*.srt"))
    if rc != 0 and not files:
        msg = "\n".join(tail[-6:])
        if "youtube" in url.lower() and not shutil.which("deno"):
            msg += "\n→ YouTube ਲਈ deno ਚਾਹੀਦਾ ਹੈ: brew install deno"
        raise RuntimeError(msg)
    _say(progress, 100, f"✅ {len(files)} ਫਾਈਲ(ਾਂ) ਆ ਗਈਆਂ")
    return {"files": files, "subs": subs, "title": title, "warnings": "\n".join(tail[-4:]) if rc else ""}


def update_ytdlp():
    """ਸਾਈਟਾਂ ਬਦਲਦੀਆਂ ਰਹਿੰਦੀਆਂ ਹਨ — ਕਦੇ ਕਦੇ yt-dlp ਨਵਾਂ ਕਰੋ."""
    exe = shutil.which("yt-dlp")
    if exe and "homebrew" in os.path.realpath(exe):
        return _run(["brew", "upgrade", "yt-dlp"], 600).stdout[-500:]
    y = ytdlp_cmd()
    if y and len(y) == 3:
        return _run([y[0], "-m", "pip", "install", "-U", "yt-dlp"], 600).stdout[-500:]
    if y:
        return _run(y + ["-U"], 600).stdout[-500:]
    raise RuntimeError("yt-dlp ਨਹੀਂ ਮਿਲਿਆ")


# ═════════════════════════════════════════════════════════════════════════════
#  3. 📝 ਆਵਾਜ਼ → ਲਿਖਤ
# ═════════════════════════════════════════════════════════════════════════════
_DEV = re.compile(r"[ऀ-ॿ]")
_DEV_FIX = {"ष": "ਸ਼", "ऋ": "ਰਿ", "ृ": "੍ਰਿ", "ऍ": "ਏ", "ॅ": "ੇ", "ऑ": "ਔ", "ॉ": "ੌ", "ॐ": "ੴ", "ऽ": ""}


def _gurmukhi_rules(t):
    """ਗੁਰਮੁਖੀ ਦੇ ਨਿਯਮ: ਬਿੰਦੀ/ਟਿੱਪੀ, ਅੱਧਕ, ਪੈਰੀਂ ਅੱਖਰ (ਸਿਰਫ਼ ਰ ਵ ਹ)."""
    cons = lambda c: "\u0a15" <= c <= "\u0a39" or "\u0a59" <= c <= "\u0a5e"
    tippi_after = set("\u0a3f\u0a41\u0a42\u0a05\u0a07\u0a09\u0a0a")
    out = []
    i = 0
    while i < len(t):
        c = t[i]
        nxt = t[i + 1] if i + 1 < len(t) else ""
        if c == "\u0a4d":                                     # ੍ (ਹਲੰਤ)
            prev = out[-1] if out else ""
            if nxt and nxt == prev and cons(nxt):              # ਕ੍ਕ → ੱਕ (ਅੱਧਕ)
                out[-1:] = ["\u0a71", prev]
                i += 2
                continue
            if nxt in ("\u0a30", "\u0a35", "\u0a39"):        # ਪੈਰੀਂ ਰ / ਵ / ਹ ਰਹਿਣ ਦਿਓ
                out.append(c)
            i += 1
            continue
        if c in ("\u0a02", "\u0a01"):                        # ਂ / ਁ → ਟਿੱਪੀ ਜਾਂ ਬਿੰਦੀ
            prev = out[-1] if out else ""
            c = "\u0a70" if (prev in tippi_after or (prev and cons(prev))) else "\u0a02"
        out.append(c)
        i += 1
    return "".join(out)


def dev_to_gurmukhi(text):
    """Whisper ਪੰਜਾਬੀ ਨੂੰ ਕਈ ਵਾਰ ਦੇਵਨਾਗਰੀ ਵਿੱਚ ਲਿਖਦਾ ਹੈ → ਗੁਰਮੁਖੀ (ਦੋਵੇਂ ਲਿਪੀਆਂ ਦੇ Unicode ਖ਼ਾਨੇ ਸਮਾਂਤਰ ਹਨ)."""
    if not _DEV.search(text or ""):
        return text
    try:
        from indic_transliteration import sanscript
        from indic_transliteration.sanscript import transliterate
        return _gurmukhi_rules(transliterate(text, sanscript.DEVANAGARI, sanscript.GURMUKHI))
    except Exception:
        pass
    out = []
    for ch in text:
        if ch in _DEV_FIX:
            out.append(_DEV_FIX[ch])
        elif 0x0900 <= ord(ch) <= 0x097F and ch not in "।॥":
            g = chr(ord(ch) + 0x100)
            out.append(g if g.isprintable() else ch)
        else:
            out.append(ch)
    return _gurmukhi_rules("".join(out))


def speech_chunks(y, sr=16000, max_len=25.0, top_db=35):
    """ਚੁੱਪ ਤੇ ਵੰਡੋ, ਫਿਰ ≤ max_len ਸਕਿੰਟ ਦੇ ਟੁਕੜਿਆਂ ਵਿੱਚ ਜੋੜੋ → [(start_s, end_s)]."""
    import numpy as np
    import librosa
    iv = librosa.effects.split(y, top_db=top_db, frame_length=1024, hop_length=256)
    out, cur = [], None
    for a, b in iv:
        a, b = a / sr, b / sr
        while b - a > max_len:                      # ਬਹੁਤ ਲੰਬਾ ਬਿਨਾਂ-ਚੁੱਪ ਹਿੱਸਾ
            if cur:
                out.append(cur)
                cur = None
            out.append((a, a + max_len))
            a += max_len
        if cur and b - cur[0] <= max_len and a - cur[1] < 1.0:
            cur = (cur[0], b)
        else:
            if cur:
                out.append(cur)
            cur = (a, b)
    if cur:
        out.append(cur)
    return [(max(0.0, a - 0.15), min(len(y) / sr, b + 0.15)) for a, b in out if b - a > 0.3]


def _whisper(path, lang, model_name, progress, words=False, vad=True):
    """words=True: every segment also gets "words": [{start, end, word, prob}] (Whisper's own word timing).
    vad=False keeps sung parts that a speech detector might drop (songs)."""
    from faster_whisper import WhisperModel
    y = load_mono16k(path)
    dur = len(y) / 16000
    _say(progress, 8, f"📥 Whisper model ({model_name}) — ਪਹਿਲੀ ਵਾਰ download ਹੁੰਦਾ ਹੈ…")
    m = WhisperModel(model_name, device="cpu", compute_type="int8")
    segs, info = m.transcribe(y, language=None if lang == "auto" else lang, beam_size=5, vad_filter=vad,
                              word_timestamps=bool(words))
    conv = lang in ("pa", "auto") and (lang == "pa" or info.language == "pa")
    out = []
    for s in segs:
        txt = s.text.strip()
        if conv:
            txt = dev_to_gurmukhi(txt)
        seg = {"start": round(s.start, 2), "end": round(s.end, 2), "text": txt}
        if words:
            seg["words"] = []
            for w in (s.words or []):
                wt = w.word.strip()
                if not wt:
                    continue
                seg["words"].append({"start": round(w.start, 3), "end": round(w.end, 3),
                                     "word": dev_to_gurmukhi(wt) if conv else wt,
                                     "prob": round(float(getattr(w, "probability", 0.0) or 0.0), 3)})
        out.append(seg)
        _say(progress, 10 + 85 * min(1.0, s.end / max(dur, 1)), f"📝 {fmt_time(s.end)} / {fmt_time(dur)}")
    return out, f"faster-whisper {model_name}"


def _indicconformer(path, lang, py, progress):
    import numpy as np
    import soundfile as sf
    y = load_mono16k(path)
    chunks = speech_chunks(y)
    with tempfile.TemporaryDirectory() as td:
        files = []
        for i, (a, b) in enumerate(chunks):
            f = os.path.join(td, f"c{i:05d}.wav")
            sf.write(f, y[int(a * 16000):int(b * 16000)], 16000, subtype="PCM_16")
            files.append(f)
        job = os.path.join(td, "job.json")
        Path(job).write_text(json.dumps({"files": files, "lang": lang if lang != "auto" else "pa"}), encoding="utf-8")
        _say(progress, 8, f"🧠 IndicConformer: {len(files)} ਟੁਕੜੇ…")
        p = subprocess.Popen([py, os.path.abspath(__file__), "--ic-worker", job], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        texts = {}
        for line in p.stdout:
            if line.startswith("OUT\t"):
                _, i, t = line.rstrip("\n").split("\t", 2)
                texts[int(i)] = t
                _say(progress, 10 + 85 * len(texts) / max(1, len(files)), f"📝 {len(texts)}/{len(files)}")
        err = p.stderr.read()
        if p.wait() != 0 and not texts:
            raise RuntimeError("IndicConformer: " + err[-600:])
    segs = [{"start": round(a, 2), "end": round(b, 2), "text": texts.get(i, "").strip()}
            for i, (a, b) in enumerate(chunks)]
    return [s for s in segs if s["text"]], "IndicConformer 600M (AI4Bharat)"


def _ic_worker(job):
    """--ic-worker: torch ਵਾਲੇ Python ਵਿੱਚ. ਹਰ ਟੁਕੜੇ ਦੀ ਲਿਖਤ stdout ਤੇ."""
    import torch
    import torchaudio
    from transformers import AutoModel
    j = json.loads(Path(job).read_text(encoding="utf-8"))
    model = AutoModel.from_pretrained("ai4bharat/indic-conformer-600m-multilingual", trust_remote_code=True)
    for i, f in enumerate(j["files"]):
        wav, sr = torchaudio.load(f)
        wav = torch.mean(wav, dim=0, keepdim=True)
        if sr != 16000:
            wav = torchaudio.functional.resample(wav, sr, 16000)
        txt = model(wav, j["lang"], "rnnt")
        if isinstance(txt, (list, tuple)):
            txt = txt[0] if txt else ""
        print(f"OUT\t{i}\t{str(txt).strip()}", flush=True)


def transcribe(path, lang="pa", engine="auto", model="small", progress=None, out_dir=None):
    """
    Returns {"text", "segments":[{start,end,text}], "engine", "files": {txt, srt, json}}.
    engine: auto | indicconformer | whisper.  ਪੰਜਾਬੀ/ਹਿੰਦੀ ਲਈ auto = IndicConformer ਜੇ ਤਿਆਰ.
    """
    path = Path(path)
    avail = dict(stt_engines())
    order = {"auto": (["indicconformer", "whisper"] if lang in ("pa", "hi") else ["whisper", "indicconformer"]),
             "indicconformer": ["indicconformer"], "whisper": ["whisper"]}[engine]
    errors = []
    for e in order:
        if e not in avail:
            continue
        try:
            if e == "indicconformer":
                segs, used = _indicconformer(path, lang, avail[e], progress)
            elif avail[e] == sys.executable:
                segs, used = _whisper(path, lang, model, progress)
            else:
                segs, used = _whisper_subprocess(path, lang, model, avail[e], progress)
            break
        except Exception as ex:
            errors.append(f"{e}: {str(ex)[:300]}")
    else:
        hint = "ਕੋਈ ਆਵਾਜ਼→ਲਿਖਤ engine ਤਿਆਰ ਨਹੀਂ.\n" + "\n".join(errors) + \
            "\nਲਾਓ:  .venv/bin/python -m pip install faster-whisper   (ਜਾਂ IndicConformer, Media Lab → ਹਾਲ ਵੇਖੋ)"
        raise RuntimeError(hint)
    text = "\n".join(s["text"] for s in segs)
    out_dir = Path(out_dir or (LIB / "transcripts"))
    out_dir.mkdir(parents=True, exist_ok=True)
    base = out_dir / f"{_slug(path.stem)}_{time.strftime('%Y%m%d-%H%M%S')}"
    files = {"txt": str(base) + ".txt", "srt": str(base) + ".srt", "json": str(base) + ".json"}
    Path(files["txt"]).write_text(text + "\n", encoding="utf-8")
    write_srt(segs, files["srt"])
    Path(files["json"]).write_text(json.dumps({"source": str(path), "lang": lang, "engine": used,
                                               "segments": segs}, ensure_ascii=False, indent=1), encoding="utf-8")
    _say(progress, 100, f"✅ ਲਿਖਤ ਤਿਆਰ ({used})")
    return {"text": text, "segments": segs, "engine": used, "files": files}


def _whisper_subprocess(path, lang, model, py, progress, words=False, vad=True):
    _say(progress, 8, "📝 Whisper (ਦੂਜੇ Python ਵਿੱਚ)…")
    flags = (["words"] if words else []) + ([] if vad else ["novad"])
    r = _run([py, os.path.abspath(__file__), "--whisper-worker", str(path), lang, model, *flags], 7200)
    d = json.loads(r.stdout.strip().splitlines()[-1])
    return d["segments"], d["engine"]


def _spread_words(text, a, b, voiced=None):
    """Sentence [a, b] → word times spread by letters over the voiced parts (estimated, not measured)."""
    toks = text.split()
    if not toks:
        return []
    spans = [(max(a, x), min(b, y)) for x, y in (voiced or [(a, b)]) if min(b, y) - max(a, x) > 0.05] or [(a, b)]
    total = sum(y - x for x, y in spans)
    weights = [len(t) + 1 for t in toks]
    per = total / sum(weights)

    def at(offset):                                  # ਬੋਲਣ-ਸਮੇਂ ਦੀ ਦੂਰੀ → ਅਸਲ ਸਮਾਂ
        for x, y in spans:
            if offset <= y - x:
                return x + offset
            offset -= y - x
        return spans[-1][1]

    out, acc = [], 0.0
    for t, w in zip(toks, weights):
        s0 = at(acc)
        acc += w * per
        out.append({"start": round(s0, 3), "end": round(max(s0 + 0.05, at(acc - per * 0.6)), 3), "word": t,
                    "prob": 0.0})
    return out


def transcribe_words(path, lang="pa", engine="auto", model="small", vad=True, progress=None):
    """
    Word-level timing for 🎸 Song Tools (synced lyrics, edit by text).
    Returns {"words": [{start, end, word, prob}], "segments", "engine", "estimated"}.
    engine auto = Whisper first (real word times). IndicConformer gives better Punjabi text but only
    sentence times, so its word times are spread by letters over the voiced parts (estimated=True).
    """
    path = Path(path)
    avail = dict(stt_engines())
    order = {"auto": ["whisper", "indicconformer"], "whisper": ["whisper"],
             "indicconformer": ["indicconformer"]}.get(engine, ["whisper", "indicconformer"])
    errors = []
    for e in order:
        if e not in avail:
            continue
        try:
            if e == "indicconformer":
                segs, used = _indicconformer(path, lang, avail[e], progress)
                y = load_mono16k(path)
                words = []
                try:
                    import librosa
                    iv = [(a / 16000, b / 16000) for a, b in
                          librosa.effects.split(y, top_db=30, frame_length=1024, hop_length=256)]
                except Exception:
                    iv = None
                for sg in segs:
                    words += _spread_words(sg["text"], sg["start"], sg["end"], iv)
                return {"words": words, "segments": segs, "engine": used, "estimated": True}
            if avail[e] == sys.executable:
                segs, used = _whisper(path, lang, model, progress, words=True, vad=vad)
            else:
                segs, used = _whisper_subprocess(path, lang, model, avail[e], progress, words=True, vad=vad)
            words = [w for sg in segs for w in sg.get("words", [])]
            if not words and any(sg["text"] for sg in segs):            # ਪੁਰਾਣਾ worker: ਸ਼ਬਦ ਨਹੀਂ ਆਏ
                words = [w for sg in segs for w in _spread_words(sg["text"], sg["start"], sg["end"])]
                return {"words": words, "segments": segs, "engine": used, "estimated": True}
            return {"words": words, "segments": segs, "engine": used, "estimated": False}
        except Exception as ex:
            errors.append(f"{e}: {str(ex)[:300]}")
    raise RuntimeError("ਕੋਈ ਆਵਾਜ਼→ਲਿਖਤ engine ਤਿਆਰ ਨਹੀਂ · no speech-to-text engine ready.\n" + "\n".join(errors) +
                       "\nਲਾਓ / install:  .venv/bin/python -m pip install faster-whisper")


def write_srt(segs, path, max_chars=84):
    lines = []
    n = 0
    for s in segs:
        txt = s["text"].strip()
        if not txt:
            continue
        # ਲੰਬੀ ਲਾਈਨ ਨੂੰ ਦੋ ਵਿੱਚ (ਸਕਰੀਨ ਤੇ ਪੜ੍ਹਨਯੋਗ)
        if len(txt) > max_chars // 2:
            words, a, b = txt.split(), [], []
            for w in words:
                (a if len(" ".join(a + [w])) <= len(txt) / 2 + 4 else b).append(w)
            txt = " ".join(a) + ("\n" + " ".join(b) if b else "")
        n += 1
        lines += [str(n), f"{_srt_t(s['start'])} --> {_srt_t(s['end'])}", txt, ""]
    Path(path).write_text("\n".join(lines), encoding="utf-8")
    return str(path)


def _srt_t(s):
    s = max(0.0, float(s))
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def read_srt(path):
    txt = Path(path).read_text(encoding="utf-8", errors="ignore").replace("\r", "")
    segs = []
    for block in re.split(r"\n\s*\n", txt):
        m = re.search(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", block)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        body = block[m.end():].strip()
        body = re.sub(r"<[^>]+>", "", body)
        if body:
            segs.append({"start": a, "end": b, "text": body.replace("\n", " ")})
    return segs


# ═════════════════════════════════════════════════════════════════════════════
#  4. 🧾 ਸਾਰ
# ═════════════════════════════════════════════════════════════════════════════
_SENT = re.compile(r"(?<=[।॥\.\?!])\s+|\n+")
_WORD = re.compile(r"[਀-੿]+|[ऀ-ॿ]+|[A-Za-z]+")
_STOP = set("ਦੇ ਦੀ ਦਾ ਨੂੰ ਨੇ ਤੇ ਅਤੇ ਹੈ ਹਨ ਸੀ ਸਨ ਇਹ ਉਹ ਕਿ ਤਾਂ ਵਿੱਚ ਤੋਂ ਲਈ ਨਾਲ ਵੀ ਹੀ ਕੇ ਜੋ ਇੱਕ ਕਰ ਗਿਆ "
            "the a an of to and is are was in on for it that this with as be by".split())


def extractive_summary(text, segments=None, n_points=7):
    """AI ਤੋਂ ਬਿਨਾਂ: ਸ਼ਬਦਾਂ ਦੀ ਗਿਣਤੀ ਨਾਲ ਸਭ ਤੋਂ ਭਾਰੀ ਵਾਕ, ਅਸਲ ਤਰਤੀਬ ਵਿੱਚ."""
    sents = [s.strip() for s in _SENT.split(text) if len(s.strip()) > 12]
    words = [w.lower() for w in _WORD.findall(text) if w.lower() not in _STOP and len(w) > 1]
    freq = Counter(words)
    if not sents or not freq:
        return {"points": sents[:n_points], "timeline": []}
    top = max(freq.values())
    scored = []
    for i, s in enumerate(sents):
        ws = [w.lower() for w in _WORD.findall(s) if w.lower() not in _STOP]
        if ws:
            scored.append((sum(freq[w] / top for w in ws) / math.sqrt(len(ws)), i, s))
    best = sorted(sorted(scored, reverse=True)[:n_points], key=lambda x: x[1])
    timeline = []
    if segments:
        span = max(60.0, (segments[-1]["end"] if segments else 0) / 8)
        nxt = 0.0
        for s in segments:
            if s["start"] >= nxt and len(s["text"]) > 12:
                timeline.append((s["start"], s["text"][:110]))
                nxt = s["start"] + span
    return {"points": [s for _, _, s in best], "timeline": timeline,
            "keywords": [w for w, _ in freq.most_common(12)]}


def summarize(text, segments=None, lang="pa", detail="short", title="", progress=None):
    """Returns {"markdown", "engine"}. AI ਪਹਿਲਾਂ; ਨਾ ਚੱਲੇ ਤਾਂ ਮੁੱਖ-ਵਾਕ ਸਾਰ."""
    text = (text or "").strip()
    if not text:
        raise ValueError("ਲਿਖਤ ਖ਼ਾਲੀ ਹੈ")
    lang_name = {"pa": "ਪੰਜਾਬੀ (ਗੁਰਮੁਖੀ)", "hi": "ਹਿੰਦੀ", "en": "English"}.get(lang, "ਪੰਜਾਬੀ (ਗੁਰਮੁਖੀ)")
    want = "5-7 ਮੁੱਖ ਗੱਲਾਂ" if detail == "short" else "10-15 ਮੁੱਖ ਗੱਲਾਂ ਅਤੇ ਹਰ ਹਿੱਸੇ ਦਾ ਵੇਰਵਾ"
    sysmsg = (f"ਤੁਸੀਂ ਇੱਕ ਸਾਵਧਾਨ ਸੰਪਾਦਕ ਹੋ. ਜੋ ਲਿਖਤ ਵਿੱਚ ਹੈ ਸਿਰਫ਼ ਉਹੀ ਲਿਖੋ, ਆਪਣੇ ਵੱਲੋਂ ਕੁਝ ਨਾ ਜੋੜੋ. "
              f"ਜਵਾਬ {lang_name} ਵਿੱਚ, markdown ਵਿੱਚ.")
    md, used = None, ""
    try:
        from virasat_brain import ask, available
        if available():
            chunks, cur = [], ""
            for s in _SENT.split(text):
                if len(cur) + len(s) > 6000 and cur:
                    chunks.append(cur)
                    cur = ""
                cur += s + " "
            if cur.strip():
                chunks.append(cur)
            partial = []
            for i, c in enumerate(chunks):
                _say(progress, 10 + 70 * i / max(1, len(chunks)), f"🧠 ਸਾਰ: ਹਿੱਸਾ {i + 1}/{len(chunks)}")
                r = ask(f"ਇਸ ਹਿੱਸੇ ਦੀਆਂ ਮੁੱਖ ਗੱਲਾਂ ਛੋਟੀਆਂ ਲਾਈਨਾਂ ਵਿੱਚ:\n\n{c}", system=sysmsg, max_tokens=700)
                if r:
                    partial.append(r.strip())
            if partial:
                _say(progress, 85, "🧠 ਆਖ਼ਰੀ ਸਾਰ…")
                joined = "\n\n".join(partial)
                md = ask(f"ਇਹਨਾਂ ਨੋਟਸ ਤੋਂ ਇੱਕ ਸਾਰ ਬਣਾਓ: ਪਹਿਲਾਂ 2-3 ਵਾਕਾਂ ਦਾ ਸਾਰ, ਫਿਰ '## ਮੁੱਖ ਗੱਲਾਂ' ਹੇਠ {want}."
                         f"\n\n{joined}", system=sysmsg, max_tokens=1400)
                try:
                    from virasat_brain import LAST_BACKEND
                    used = f"AI ({LAST_BACKEND or 'local'})"
                except Exception:
                    used = "AI"
    except Exception:
        md = None
    ext = extractive_summary(text, segments, n_points=7 if detail == "short" else 14)
    if not md:
        used = "ਮੁੱਖ-ਵਾਕ ਸਾਰ (AI ਨਹੀਂ ਚੱਲ ਰਿਹਾ — ਲਿਖਤ ਦੇ ਸਭ ਤੋਂ ਭਾਰੀ ਵਾਕ, ਅਸਲ ਤਰਤੀਬ ਵਿੱਚ)"
        md = "## ਮੁੱਖ ਗੱਲਾਂ\n" + "\n".join(f"- {p}" for p in ext["points"])
        if ext.get("keywords"):
            md += "\n\n**ਮੁੱਖ ਸ਼ਬਦ:** " + ", ".join(ext["keywords"])
    head = f"# ਸਾਰ{': ' + title if title else ''}\n\n_ਤਰੀਕਾ: {used}_\n\n"
    if ext["timeline"]:
        md += "\n\n## ਸਮਾਂ-ਰੇਖਾ\n" + "\n".join(f"- **{fmt_time(t)}** — {s}" for t, s in ext["timeline"])
    _say(progress, 100, "✅ ਸਾਰ ਤਿਆਰ")
    return {"markdown": head + md.strip() + "\n", "engine": used}


def summarize_media(path, lang="pa", detail="short", engine="auto", progress=None):
    """ਆਵਾਜ਼/ਵੀਡੀਓ → ਲਿਖਤ → ਸਾਰ. ਨਾਲ ਪਈ .srt ਹੋਵੇ (yt-dlp ਨੇ ਲਿਆਂਦੀ) ਤਾਂ ਉਹੀ ਵਰਤੀ ਜਾਂਦੀ ਹੈ."""
    path = Path(path)
    srts = sorted(path.parent.glob(path.stem + "*.srt"))
    if path.suffix.lower() == ".srt" or srts:
        segs = read_srt(path if path.suffix.lower() == ".srt" else srts[0])
        tr = {"text": "\n".join(dev_to_gurmukhi(s["text"]) for s in segs), "segments": segs,
              "engine": f"subtitles ({(srts[0] if srts else path).name})", "files": {}}
    else:
        tr = transcribe(path, lang, engine, progress=lambda p, m: _say(progress, p * 0.6, m))
    s = summarize(tr["text"], tr["segments"], lang, detail, title=path.stem,
                  progress=lambda p, m: _say(progress, 60 + p * 0.4, m))
    out = _out("summaries", path.stem, ".md")
    out.write_text(s["markdown"] + f"\n\n---\n_ਲਿਖਤ: {tr['engine']}_\n", encoding="utf-8")
    return {"summary": s["markdown"], "file": str(out), "transcript": tr}


# ═════════════════════════════════════════════════════════════════════════════
#  5. 🗣 ਲਿਖਤ → ਆਵਾਜ਼ (book pipeline ਦੇ narrators)
# ═════════════════════════════════════════════════════════════════════════════
TTS_ENGINES = {"gtts": "Google (ਔਨਲਾਈਨ, ਮੁਫ਼ਤ)", "mms_local": "Meta MMS (ਔਫ਼ਲਾਈਨ)",
               "omnivoice": "OmniVoice (ਔਫ਼ਲਾਈਨ, ਤੁਹਾਡੀ narrator ਆਵਾਜ਼)", "gemini": "Gemini (ਸਾਫ਼, ਹਰ ਦਿਨ ਸੀਮਾ)",
               "edge": "Microsoft Edge (ਪੰਜਾਬੀ ਲਈ ਕਮਜ਼ੋਰ)"}


def tts_python():
    """ਆਡੀਓਬੁੱਕਾਂ ਵਾਲਾ Python (book pipeline ਦਾ PY) — ਉੱਥੇ narrators ਦੀਆਂ libraries ਹਨ."""
    try:
        from virasat_book_pipeline import PY
        if os.path.exists(PY):
            return PY
    except Exception:
        pass
    return sys.executable


def text_to_audio(text, engine="gtts", voice=None, out=None, progress=None, py=None):
    """
    Returns {"path", "sentences":[{text,start,end}], "engine", "srt"}. ਹਰ ਵਾਕ ਵੱਖਰਾ ਬਣਦਾ ਹੈ,
    ਇਸ ਲਈ subtitles ਦਾ ਸਮਾਂ ਬਿਲਕੁਲ ਸਹੀ ਹੁੰਦਾ ਹੈ.
    """
    text = (text or "").strip()
    if not text:
        raise ValueError("ਲਿਖਤ ਖ਼ਾਲੀ ਹੈ")
    out = Path(out or _out("tts", text[:30], ".mp3"))
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        job = Path(td) / "job.json"
        job.write_text(json.dumps({"text": text, "engine": engine, "voice": voice, "out": str(out), "dir": td},
                                  ensure_ascii=False), encoding="utf-8")
        p = subprocess.Popen([py or tts_python(), "-u", os.path.abspath(__file__), "--tts-worker", str(job)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(ROOT))
        result = None
        for line in p.stdout:
            if line.startswith("PROG\t"):
                _, a, msg = line.rstrip("\n").split("\t", 2)
                _say(progress, int(a), msg)
            elif line.startswith("RESULT\t"):
                result = json.loads(line[7:])
        err = p.stderr.read()
        if p.wait() != 0 or not result:
            raise RuntimeError("ਲਿਖਤ→ਆਵਾਜ਼: " + err.strip()[-700:])
    srt = out.with_suffix(".srt")
    write_srt(result["sentences"], srt)
    result["srt"] = str(srt)
    _say(progress, 100, f"✅ ਆਵਾਜ਼ ਤਿਆਰ ({result['engine']})")
    return result


def _tts_worker(job):
    """--tts-worker: ਆਡੀਓਬੁੱਕਾਂ ਵਾਲੇ Python ਵਿੱਚ. ਸਿਰਫ਼ standard library + book pipeline."""
    j = json.loads(Path(job).read_text(encoding="utf-8"))
    from virasat_book_pipeline import Narrator, chunk_text, _concat, _silence, _dur
    if os.environ.get("AMRIT_TEST_FAKE_TTS"):           # ਸਿਰਫ਼ tools/test_media_lab.py ਲਈ: ਲਿਖਤ ਦੀ ਲੰਬਾਈ ਜਿੰਨੀ ਟੋਨ
        class Narrator(object):                          # noqa: F811
            MAX_CHARS = {"fake": 120}

            def __init__(self, engine, voice=None, probe=False):
                self.engine = "fake"

            def synth(self, text, out_wav):
                _run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
                      f"sine=frequency=330:duration={0.4 + 0.06 * len(text):.2f}", "-ar", "24000", "-ac", "1",
                      str(out_wav)])
                return "fake"
    eng = j["engine"]
    nar = Narrator(eng, voice=j.get("voice"), probe=(eng == "gtts"))
    # engine ਦੇ ਹਿਸਾਬ ਟੁਕੜੇ (gemini ਦੀ ਹਰ-ਦਿਨ ਸੀਮਾ ਲਈ ਵੱਡੇ), subtitles ਫਿਰ ਹਰ ਵਾਕ ਦੇ
    max_chars = Narrator.MAX_CHARS.get(nar.engine, 300)
    parts = chunk_text(j["text"], max_chars)
    split_re = re.compile(r"(?<=[।॥\.\?!])\s+")
    d = Path(j["dir"])
    wavs, sents, t, used = [], [], 0.0, Counter()
    gap = d / "gap.wav"
    _silence(gap, 0.35)
    gdur = _dur(gap) or 0.35
    for i, s in enumerate(parts):
        print(f"PROG\t{int(5 + 90 * i / max(1, len(parts)))}\t🗣 {i + 1}/{len(parts)}: {s[:40]}", flush=True)
        w = d / f"s{i:04d}.wav"
        used[nar.synth(s, w)] += 1
        du = _dur(w)
        wavs.append(w)
        ss = [x.strip() for x in split_re.split(s) if x.strip()] or [s]
        total = sum(len(x) for x in ss)
        a = t
        for x in ss:                                     # ਟੁਕੜੇ ਦਾ ਸਮਾਂ ਵਾਕਾਂ ਵਿੱਚ ਅੱਖਰਾਂ ਦੇ ਅਨੁਪਾਤ ਨਾਲ
            b = a + du * len(x) / total
            sents.append({"text": x, "start": round(a, 2), "end": round(b, 2)})
            a = b
        t += du + gdur
    out = Path(j["out"])
    _concat(wavs, out if out.suffix.lower() in (".wav", ".mp3") else out.with_suffix(".mp3"), gap)
    print("RESULT\t" + json.dumps({"path": str(out), "sentences": sents,
                                   "engine": ", ".join(f"{k}×{v}" for k, v in used.items())},
                                  ensure_ascii=False), flush=True)


# ═════════════════════════════════════════════════════════════════════════════
#  6. ਗੁਰਮੁਖੀ ਲਿਖਤ → ਤਸਵੀਰ (ਸਿਰਲੇਖ, ਸਲਾਈਡਾਂ) — Pillow (raqm) ਜਾਂ Qt, ਦੋਵੇਂ ਗੁਰਮੁਖੀ ਠੀਕ ਜੋੜਦੇ ਹਨ
# ═════════════════════════════════════════════════════════════════════════════
def _wrap(text, measure, max_w):
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for w in para.split():
            nxt = (cur + " " + w).strip()
            if measure(nxt) <= max_w or not cur:
                cur = nxt
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def render_text_png(text, path, size=(1920, 1080), font_px=72, color="#FFFFFF", bg=None,
                    box=True, valign="bottom", bold=True, margin=0.06):
    """ਲਿਖਤ → PNG. bg=None → ਪਾਰਦਰਸ਼ੀ (ਵੀਡੀਓ ਉੱਤੇ ਰੱਖਣ ਲਈ). Returns path."""
    W, H = size
    try:
        from PIL import Image, ImageDraw, ImageFont, features
        if not features.check("raqm"):
            raise ImportError("raqm ਨਹੀਂ")
        font = ImageFont.truetype(str(FONT_BOLD if bold else FONT_REG), font_px, layout_engine=ImageFont.Layout.RAQM)
        img = Image.new("RGBA", (W, H), bg or (0, 0, 0, 0))
        dr = ImageDraw.Draw(img)
        lines = _wrap(text, lambda s: dr.textlength(s, font=font), W * (1 - 2 * margin))
        lh = int(font_px * 1.45)
        th = lh * len(lines)
        y0 = {"top": int(H * margin), "middle": (H - th) // 2, "bottom": H - th - int(H * margin)}[valign]
        if box and not bg:
            wmax = max(dr.textlength(s, font=font) for s in lines)
            pad = font_px * 0.45
            dr.rounded_rectangle([(W - wmax) / 2 - pad, y0 - pad * 0.6, (W + wmax) / 2 + pad, y0 + th + pad * 0.2],
                                 radius=int(pad), fill=(0, 0, 0, 150))
        for i, s in enumerate(lines):
            dr.text(((W - dr.textlength(s, font=font)) / 2, y0 + i * lh), s, font=font, fill=color)
        img.save(path)
        return str(path)
    except ImportError:
        return _render_text_qt(text, path, size, font_px, color, bg, box, valign, bold, margin)


def _render_text_qt(text, path, size, font_px, color, bg, box, valign, bold, margin):
    from PySide6.QtGui import QImage, QPainter, QFont, QColor, QFontDatabase, QFontMetrics, QGuiApplication
    from PySide6.QtCore import Qt, QRectF
    if QGuiApplication.instance() is None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:  # a QApplication (not only QGuiApplication), so screens made later in the same process still work
            from PySide6.QtWidgets import QApplication as _App
        except ImportError:
            _App = QGuiApplication
        _render_text_qt.app = _App([])
    fid = QFontDatabase.addApplicationFont(str(FONT_BOLD if bold else FONT_REG))
    fam = (QFontDatabase.applicationFontFamilies(fid) or ["Mukta Mahee"])[0]
    W, H = size
    img = QImage(W, H, QImage.Format_ARGB32)
    img.fill(QColor(bg) if bg else QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    f = QFont(fam)
    f.setPixelSize(font_px)
    f.setBold(bold)
    p.setFont(f)
    fm = QFontMetrics(f)
    lines = _wrap(text, lambda s: fm.horizontalAdvance(s), W * (1 - 2 * margin))
    lh = int(font_px * 1.45)
    th = lh * len(lines)
    y0 = {"top": int(H * margin), "middle": (H - th) // 2, "bottom": H - th - int(H * margin)}[valign]
    if box and not bg:
        wmax = max(fm.horizontalAdvance(s) for s in lines)
        pad = font_px * 0.45
        p.setBrush(QColor(0, 0, 0, 150))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF((W - wmax) / 2 - pad, y0 - pad * 0.6, wmax + 2 * pad, th + pad * 0.8), pad, pad)
    p.setPen(QColor(color))
    for i, s in enumerate(lines):
        p.drawText(QRectF(0, y0 + i * lh, W, lh), Qt.AlignHCenter | Qt.AlignVCenter, s)
    p.end()
    img.save(str(path))
    return str(path)


# ═════════════════════════════════════════════════════════════════════════════
#  7. 🎬 ਵੀਡੀਓ ਸੰਪਾਦਨ (ffmpeg) — ਹਰ function ਨਵੀਂ ਫਾਈਲ ਦਾ ਰਸਤਾ ਮੋੜਦਾ ਹੈ
# ═════════════════════════════════════════════════════════════════════════════
_V = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
_A = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000"]


def _vout(src, tag, ext=None):
    src = Path(src)
    return _out("edits", f"{src.stem}_{tag}", ext or (src.suffix if src.suffix.lower() in VIDEO_EXT else ".mp4"))


def _enc(info):
    return (_V if info["has_video"] else []) + (_A if info["has_audio"] else [])


def trim(src, start, end, out=None):
    """[start, end] ਰੱਖੋ (ਸਹੀ ਕੱਟ, re-encode)."""
    info = probe(src)
    a = parse_time(start) if start not in (None, "") else 0.0
    b = parse_time(end) if end not in (None, "") else info["duration"]
    b = min(b, info["duration"])
    if b <= a:
        raise ValueError("ਅੰਤ ਸ਼ੁਰੂ ਤੋਂ ਬਾਅਦ ਹੋਣਾ ਚਾਹੀਦਾ ਹੈ")
    out = out or _vout(src, "trim")
    _run([FFMPEG, "-y", "-v", "error", "-ss", f"{a:.3f}", "-i", src, "-t", f"{b - a:.3f}", *_enc(info),
          "-movflags", "+faststart", out])
    return str(out)


def keep_segments(src, segs, out=None, tag="edit", fade=0.0):
    """ਕਈ [a,b] ਹਿੱਸੇ ਰੱਖ ਕੇ ਜੋੜੋ (ਵਿੱਚੋਂ ਹਟਾਉਣਾ, ਚੁੱਪ ਹਟਾਉਣਾ ਦੋਵੇਂ ਇਸੇ ਨਾਲ).
    fade (ਸਕਿੰਟ): ਹਰ ਜੋੜ ਤੇ ਆਵਾਜ਼ ਦਾ ਛੋਟਾ fade — ਕੱਟ ਤੇ 'ਟਿੱਕ' ਨਹੀਂ ਸੁਣਦੀ."""
    info = probe(src)
    segs = [(max(0.0, a), min(b, info["duration"])) for a, b in segs if b - a > 0.05]
    if not segs:
        raise ValueError("ਰੱਖਣ ਲਈ ਕੁਝ ਨਹੀਂ ਬਚਿਆ")
    out = out or _vout(src, tag)
    fc, labels = [], ""
    for i, (a, b) in enumerate(segs):
        if info["has_video"]:
            fc.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[v{i}]")
        if info["has_audio"]:
            fd = min(fade, (b - a) / 4) if fade else 0.0
            fx = f",afade=t=in:st=0:d={fd:.3f},afade=t=out:st={b - a - fd:.3f}:d={fd:.3f}" if fd > 0.001 else ""
            fc.append(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS{fx}[a{i}]")
        labels += (f"[v{i}]" if info["has_video"] else "") + (f"[a{i}]" if info["has_audio"] else "")
    nv, na = int(info["has_video"]), int(info["has_audio"])
    fc.append(f"{labels}concat=n={len(segs)}:v={nv}:a={na}" + ("[v]" if nv else "") + ("[a]" if na else ""))
    _run([FFMPEG, "-y", "-v", "error", "-i", src, "-filter_complex", ";".join(fc),
          *(["-map", "[v]"] if nv else []), *(["-map", "[a]"] if na else []), *_enc(info),
          "-movflags", "+faststart", out])
    return str(out)


def cut_out(src, start, end, out=None):
    """[start, end] ਵਿੱਚੋਂ ਹਟਾਓ, ਬਾਕੀ ਜੋੜੋ."""
    d = probe(src)["duration"]
    a = parse_time(start) if start not in (None, "") else 0.0
    b = parse_time(end) if end not in (None, "") else d
    return keep_segments(src, [(0, a), (b, d)], out, "cut")


def concat(files, out=None, size="auto"):
    """ਕਈ clips ਜੋੜੋ (ਵੱਖ-ਵੱਖ ਆਕਾਰ/fps ਹੋਣ ਤਾਂ ਵੀ). size: auto (ਪਹਿਲੀ clip ਵਾਲਾ) ਜਾਂ SIZES ਦਾ ਨਾਮ."""
    files = [str(f) for f in files]
    if len(files) < 2:
        raise ValueError("ਜੋੜਨ ਲਈ ਘੱਟੋ-ਘੱਟ 2 ਫਾਈਲਾਂ")
    infos = [probe(f) for f in files]
    first = next((i for i in infos if i["has_video"]), None)
    W, H = SIZES.get(size, (first["width"], first["height"]) if first else (1280, 720))
    W, H = W // 2 * 2, H // 2 * 2
    fc, labels = [], ""
    inputs = []
    for i, (f, inf) in enumerate(zip(files, infos)):
        inputs += ["-i", f]
        if first:
            if inf["has_video"]:
                fc.append(f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,"
                          f"setsar=1,fps=30,format=yuv420p[v{i}]")
            else:
                fc.append(f"color=c=black:s={W}x{H}:r=30:d={inf['duration']:.3f},format=yuv420p[v{i}]")
        if inf["has_audio"]:
            fc.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        else:
            fc.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={inf['duration']:.3f}[a{i}]")
        labels += (f"[v{i}]" if first else "") + f"[a{i}]"
    fc.append(f"{labels}concat=n={len(files)}:v={1 if first else 0}:a=1" + ("[v]" if first else "") + "[a]")
    out = out or _out("edits", Path(files[0]).stem + "_joined", ".mp4" if first else ".m4a")
    _run([FFMPEG, "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc),
          *(["-map", "[v]"] if first else []), "-map", "[a]", *(_V if first else []), *_A, "-movflags", "+faststart", out])
    return str(out)


def resize(src, preset="youtube", mode="fit", out=None):
    """mode: fit (ਪੂਰੀ ਤਸਵੀਰ, ਪਿੱਛੇ ਧੁੰਦਲਾ ਭਰਾਵ) | crop (ਸਕਰੀਨ ਭਰੋ, ਕਿਨਾਰੇ ਕੱਟੋ) | pad (ਕਾਲੀਆਂ ਪੱਟੀਆਂ)."""
    W, H = SIZES[preset]
    info = probe(src)
    if mode == "crop":
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
        fc = None
    elif mode == "pad":
        vf = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1"
        fc = None
    else:
        fc = (f"[0:v]split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:5,"
              f"eq=brightness=-0.08[bg];[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
              f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]")
    out = out or _vout(src, preset)
    crf = ["-crf", "26"] if preset == "whatsapp" else []
    if fc:
        cmd = [FFMPEG, "-y", "-v", "error", "-i", src, "-filter_complex", fc, "-map", "[v]",
               *(["-map", "0:a"] if info["has_audio"] else []), *_V, *crf, *(_A if info["has_audio"] else []), out]
    else:
        cmd = [FFMPEG, "-y", "-v", "error", "-i", src, "-vf", vf, *_V, *crf, *(_A if info["has_audio"] else []), out]
    _run(cmd)
    return str(out)


def _atempo_chain(f):
    parts = []
    while f > 2.0:
        parts.append(2.0)
        f /= 2.0
    while f < 0.5:
        parts.append(0.5)
        f /= 0.5
    parts.append(f)
    return ",".join(f"atempo={p:.5f}" for p in parts)


def speed(src, factor, out=None):
    """ਰਫ਼ਤਾਰ (0.25×–4×). ਆਵਾਜ਼ ਦੀ ਸੁਰ ਨਹੀਂ ਬਦਲਦੀ."""
    factor = float(factor)
    if not 0.25 <= factor <= 4:
        raise ValueError("ਰਫ਼ਤਾਰ 0.25 ਤੋਂ 4 ਦੇ ਵਿੱਚ")
    info = probe(src)
    out = out or _vout(src, f"x{factor:g}")
    args = []
    if info["has_video"]:
        args += ["-filter:v", f"setpts=PTS/{factor}"]
    if info["has_audio"]:
        args += ["-filter:a", _atempo_chain(factor)]
    _run([FFMPEG, "-y", "-v", "error", "-i", src, *args, *_enc(info), out])
    return str(out)


def rotate(src, how="90", out=None):
    """how: 90 | 180 | 270 | hflip | vflip."""
    vf = {"90": "transpose=1", "270": "transpose=2", "180": "transpose=1,transpose=1",
          "hflip": "hflip", "vflip": "vflip"}[str(how)]
    out = out or _vout(src, f"rot{how}")
    info = probe(src)
    _run([FFMPEG, "-y", "-v", "error", "-i", src, "-vf", vf, *_V, *(_A if info["has_audio"] else []), out])
    return str(out)


def volume(src, gain_db=0.0, mute=False, normalize=False, out=None):
    """ਆਵਾਜ਼: dB ਵਧਾਓ/ਘਟਾਓ, ਚੁੱਪ, ਜਾਂ ਮਿਆਰੀ ਉੱਚਾਈ (-14 LUFS, YouTube)."""
    info = probe(src)
    out = out or _vout(src, "mute" if mute else ("loud" if normalize else f"{gain_db:+g}dB"))
    if mute:
        _run([FFMPEG, "-y", "-v", "error", "-i", src, "-c:v", "copy", "-an", out])
        return str(out)
    af = "loudnorm=I=-14:TP=-1.5:LRA=11" if normalize else f"volume={float(gain_db)}dB"
    _run([FFMPEG, "-y", "-v", "error", "-i", src, *(["-c:v", "copy"] if info["has_video"] else []), "-af", af, *_A, out])
    return str(out)


def set_audio(src, audio, mode="replace", music_db=-14.0, out=None):
    """mode: replace (ਨਵੀਂ ਆਵਾਜ਼) | mix (ਪਿੱਛੇ ਸੰਗੀਤ, ਬੋਲਾਂ ਹੇਠ ਆਪੇ ਨੀਵਾਂ — ducking)."""
    info = probe(src)
    out = out or _vout(src, "music" if mode == "mix" else "newaudio")
    if mode == "replace" or not info["has_audio"]:
        _run([FFMPEG, "-y", "-v", "error", "-i", src, "-stream_loop", "-1", "-i", audio, "-map", "0:v", "-map", "1:a",
              "-c:v", "copy", *_A, "-shortest", out])
    else:
        # ਦੋਵੇਂ ਆਵਾਜ਼ਾਂ ਇੱਕੋ ਰੂਪ (48 kHz, stereo, float) — ਪੁਰਾਣਾ ffmpeg (4.x) ਨਹੀਂ ਤਾਂ
        # sidechaincompress ਲਈ format ਨਹੀਂ ਚੁਣ ਸਕਦਾ.
        same = "aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
        fc = (f"[1:a]volume={music_db}dB,{same}[m];[0:a]{same},asplit[s][sc];"
              f"[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck];"
              f"[s][duck]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a]")
        _run([FFMPEG, "-y", "-v", "error", "-i", src, "-stream_loop", "-1", "-i", audio, "-filter_complex", fc,
              "-map", "0:v", "-map", "[a]", "-c:v", "copy", *_A, out])
    return str(out)


def fade(src, fade_in=1.0, fade_out=1.0, out=None):
    info = probe(src)
    d = info["duration"]
    out = out or _vout(src, "fade")
    vf, af = [], []
    if fade_in > 0:
        vf.append(f"fade=t=in:st=0:d={fade_in}")
        af.append(f"afade=t=in:st=0:d={fade_in}")
    if fade_out > 0:
        vf.append(f"fade=t=out:st={max(0, d - fade_out):.3f}:d={fade_out}")
        af.append(f"afade=t=out:st={max(0, d - fade_out):.3f}:d={fade_out}")
    args = []
    if info["has_video"] and vf:
        args += ["-vf", ",".join(vf)]
    if info["has_audio"] and af:
        args += ["-af", ",".join(af)]
    _run([FFMPEG, "-y", "-v", "error", "-i", src, *args, *_enc(info), out])
    return str(out)


def add_text(src, text, start=0.0, end=None, position="bottom", font_px=None, color="#FFFFFF", out=None):
    """ਗੁਰਮੁਖੀ ਸਿਰਲੇਖ/ਲਿਖਤ ਵੀਡੀਓ ਉੱਤੇ (start-end ਸਕਿੰਟ ਵਿੱਚ)."""
    info = probe(src)
    W, H = info["width"], info["height"]
    a = parse_time(start)
    b = parse_time(end) if end not in (None, "") else info["duration"]
    font_px = font_px or max(28, int(min(W, H) * 0.065))
    with tempfile.TemporaryDirectory() as td:
        png = render_text_png(text, os.path.join(td, "t.png"), (W, H), font_px, color, None, True,
                              {"top": "top", "middle": "middle", "bottom": "bottom"}[position],
                              margin=safe_margin(W, H, position))
        out = out or _vout(src, "text")
        _run([FFMPEG, "-y", "-v", "error", "-i", src, "-i", png, "-filter_complex",
              f"[0:v][1:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[v]", "-map", "[v]",
              *(["-map", "0:a", "-c:a", "copy"] if info["has_audio"] else []), *_V, out])
    return str(out)


def safe_margin(W, H, position="bottom"):
    """Space kept free at the edge. On a 9:16 video TikTok, Reels and Shorts lay the caption, account name and
    buttons over the bottom ~20% and the top ~10%, so text placed at the usual 6% margin is hidden there."""
    if H > W * 1.3:
        return {"bottom": 0.22, "top": 0.11}.get(position, 0.06)
    return 0.06


def has_subtitles_filter():
    """ffmpeg built without libass (Homebrew ffmpeg 8.x) has no 'subtitles' filter."""
    if not hasattr(has_subtitles_filter, "v"):
        try:
            r = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=30)
            has_subtitles_filter.v = bool(re.search(r"\ssubtitles\s", r.stdout))
        except Exception:
            has_subtitles_filter.v = False
    return has_subtitles_filter.v


def shorts_cues(segs, max_words=3):
    """Short-video captions: each cue split into pieces of at most max_words words, time shared by length."""
    out = []
    for s in segs:
        words = s["text"].split()
        if not words:
            continue
        groups = [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]
        total = sum(len(g) for g in groups) or 1
        t = float(s["start"])
        span = max(0.0, float(s["end"]) - t)
        for g in groups:
            d = span * len(g) / total
            out.append({"start": t, "end": t + d, "text": g})
            t += d
    return out


def burn_cues(src, cues, font_px=None, position="bottom", color="#FFFFFF", out=None, batch=48, margin=None):
    """Burn caption cues into the picture without libass: each cue is drawn as an image (Gurmukhi shaped by
    raqm/Qt, like add_text) and overlaid only during its own time. Long files go in passes of `batch` cues."""
    info = probe(src)
    W, H = info["width"], info["height"]
    font_px = font_px or max(26, int(min(W, H) * 0.05))
    out = str(out or _vout(src, "subs", ".mp4"))
    cues = [c for c in cues if c["text"].strip() and c["end"] > c["start"]]
    if not cues:
        raise ValueError("ਕੋਈ subtitle ਲਾਈਨ ਨਹੀਂ")
    with tempfile.TemporaryDirectory() as td:
        cur = src
        for k in range(0, len(cues), batch):
            part = cues[k:k + batch]
            pngs = [render_text_png(c["text"], os.path.join(td, f"c{k + i}.png"), (W, H), font_px, color, None, True,
                                    position, margin=margin or safe_margin(W, H, position))
                    for i, c in enumerate(part)]
            chain, last = [], "0:v"
            for i, c in enumerate(part):
                tag = f"v{i}"
                chain.append(f"[{last}][{i + 1}:v]overlay=0:0:enable='between(t,{c['start']:.3f},{c['end']:.3f})'[{tag}]")
                last = tag
            final = k + batch >= len(cues)
            dst = out if final else os.path.join(td, f"pass{k}.mp4")
            ins = []
            for png in pngs:
                ins += ["-i", png]
            venc = _V if final else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p"]
            _run([FFMPEG, "-y", "-v", "error", "-i", cur, *ins, "-filter_complex", ";".join(chain),
                  "-map", f"[{last}]", *(["-map", "0:a", "-c:a", "copy"] if info["has_audio"] else []), *venc, dst])
            cur = dst
    return out


def subtitles(src, srt, burn=True, font_px=None, out=None, style="lines"):
    """burn=True: ਲਿਖਤ ਤਸਵੀਰ ਵਿੱਚ ਪੱਕੀ (ਹਰ ਥਾਂ ਦਿਸੇ) | False: ਵੱਖਰੀ track (ਚਾਲੂ/ਬੰਦ ਹੋ ਸਕੇ).
    style="shorts": 1-3 big words at a time, as TikTok/Reels captions (always burned)."""
    info = probe(src)
    out = out or _vout(src, "subs", ".mp4")
    if style == "shorts":
        W, H = info["width"], info["height"]
        return burn_cues(src, shorts_cues(read_srt(srt)), font_px or max(30, int(min(W, H) * 0.075)), "bottom", out=out)
    if burn and not has_subtitles_filter():
        return burn_cues(src, read_srt(srt), font_px, "bottom", out=out)
    if not burn:
        _run([FFMPEG, "-y", "-v", "error", "-i", src, "-i", srt, "-map", "0", "-map", "1", "-c", "copy",
              "-c:s", "mov_text", "-metadata:s:s:0", "language=pan", out])
        return str(out)
    size = font_px or max(14, int(info["height"] / 1080 * 22))
    with tempfile.TemporaryDirectory() as td:
        s2 = os.path.join(td, "s.srt")
        shutil.copy(srt, s2)
        style = (f"FontName=Mukta Mahee,FontSize={size},PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,"
                 f"BorderStyle=3,Outline=2,Shadow=0,MarginV={int(size * 1.2)},Bold=1")
        vf = f"subtitles=filename='{s2}':fontsdir='{FONTS}':force_style='{style}'"
        _run([FFMPEG, "-y", "-v", "error", "-i", src, "-vf", vf, *_V, *(_A if info["has_audio"] else []), out])
    return str(out)


def silent_parts(src, threshold_db=-35.0, min_silence=0.6):
    """[(a,b)] ਚੁੱਪ ਹਿੱਸੇ (ffmpeg silencedetect)."""
    r = subprocess.run([FFMPEG, "-v", "info", "-nostats", "-i", str(src), "-vn", "-af",
                        f"silencedetect=noise={threshold_db}dB:d={min_silence}", "-f", "null", "-"],
                       capture_output=True, text=True)
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    d = probe(src)["duration"]
    return [(a, en[i] if i < len(en) else d) for i, a in enumerate(st)]


def remove_silence(src, threshold_db=-35.0, min_silence=0.6, keep_pad=0.15, out=None):
    """ਗੱਲਬਾਤ/ਕਥਾ ਵਿੱਚੋਂ ਲੰਬੀਆਂ ਚੁੱਪਾਂ ਹਟਾਓ (jump-cut). Returns (path, ਕਿੰਨੇ ਸਕਿੰਟ ਹਟੇ)."""
    d = probe(src)["duration"]
    sil = silent_parts(src, threshold_db, min_silence)
    keep, t = [], 0.0
    for a, b in sil:
        if a + keep_pad > t:
            keep.append((t, a + keep_pad))
        t = max(t, b - keep_pad)
    if t < d:
        keep.append((t, d))
    removed = d - sum(b - a for a, b in keep)
    return keep_segments(src, keep, out, "nosilence"), round(removed, 1)


def scenes(src, threshold=0.35):
    """ਦ੍ਰਿਸ਼ ਬਦਲਣ ਦੇ ਸਮੇਂ (ਸਕਿੰਟ)."""
    r = subprocess.run([FFMPEG, "-v", "info", "-nostats", "-i", str(src), "-an", "-vf",
                        f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def extract_audio(src, fmt="mp3", out=None):
    out = out or _out("audio", Path(src).stem, "." + fmt)
    codec = {"mp3": ["-c:a", "libmp3lame", "-b:a", "320k"], "wav": ["-c:a", "pcm_s16le"],
             "m4a": ["-c:a", "aac", "-b:a", "256k"], "flac": ["-c:a", "flac"]}[fmt]
    _run([FFMPEG, "-y", "-v", "error", "-i", src, "-vn", *codec, out])
    return str(out)


def frames(src, every_sec=10.0, out_dir=None):
    out_dir = Path(out_dir or _out("frames", Path(src).stem, ""))
    out_dir.mkdir(parents=True, exist_ok=True)
    _run([FFMPEG, "-y", "-v", "error", "-i", src, "-vf", f"fps=1/{float(every_sec)},scale=640:-2",
          str(out_dir / "frame_%04d.jpg")])
    return sorted(str(p) for p in out_dir.glob("frame_*.jpg"))


def thumbnail(src, at=None, out=None):
    d = probe(src)["duration"]
    t = parse_time(at) if at not in (None, "") else d * 0.1
    out = out or _out("frames", Path(src).stem + "_thumb", ".jpg")
    _run([FFMPEG, "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-q:v", "2", out])
    return str(out)


# ═════════════════════════════════════════════════════════════════════════════
#  8. 🎞 ਆਵਾਜ਼ → ਵੀਡੀਓ, ਲਿਖਤ → ਵੀਡੀਓ
# ═════════════════════════════════════════════════════════════════════════════
def audio_to_video(audio, image=None, title="", size="youtube", waves=True, srt=None, color="#101826", out=None,
                   progress=None):
    """ਕੀਰਤਨ/ਕਥਾ/ਗੀਤ ਦੀ ਆਵਾਜ਼ → YouTube ਲਈ ਵੀਡੀਓ: ਤਸਵੀਰ (ਜਾਂ ਰੰਗ), ਲਹਿਰਾਂ, ਸਿਰਲੇਖ, subtitles."""
    W, H = SIZES[size]
    d = probe(audio)["duration"]
    out = out or _out("videos", Path(audio).stem, ".mp4")
    _say(progress, 5, "🎞 ਵੀਡੀਓ ਬਣ ਰਹੀ ਹੈ…")
    with tempfile.TemporaryDirectory() as td:
        inputs, fc = [], []
        if image:
            inputs += ["-loop", "1", "-i", image]
            fc.append(f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps=30[bg]")
        else:
            inputs += ["-f", "lavfi", "-i", f"color=c={color}:s={W}x{H}:r=30"]
            fc.append("[0:v]setsar=1[bg]")
        inputs += ["-i", audio]
        cur = "bg"
        if waves:
            wh = H // 5
            fc.append(f"[1:a]aformat=channel_layouts=mono,showwaves=s={W}x{wh}:mode=cline:rate=30:colors=0xF4A848@0.9,"
                      f"format=rgba[w]")
            fc.append(f"[{cur}][w]overlay=0:{H - wh - H // 12}[bw]")
            cur = "bw"
        if title:
            png = render_text_png(title, os.path.join(td, "title.png"), (W, H), int(min(W, H) * 0.07),
                                  "#FFFFFF", None, True, "top")
            inputs += ["-i", png]
            fc.append(f"[{cur}][2:v]overlay=0:0[bt]")
            cur = "bt"
        late_srt = bool(srt) and not has_subtitles_filter()
        if srt and not late_srt:
            s2 = os.path.join(td, "s.srt")
            shutil.copy(srt, s2)
            size_px = max(14, int(H / 1080 * 22))
            style = (f"FontName=Mukta Mahee,FontSize={size_px},PrimaryColour=&H00FFFFFF,BorderStyle=3,Outline=2,"
                     f"Shadow=0,MarginV={int(size_px * (5 if waves else 1.2))},Bold=1")
            fc.append(f"[{cur}]subtitles=filename='{s2}':fontsdir='{FONTS}':force_style='{style}'[bs]")
            cur = "bs"
        fc.append(f"[{cur}]format=yuv420p[v]")
        _run([FFMPEG, "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "1:a",
              "-t", f"{d:.3f}", *_V, "-tune", "stillimage", *_A, "-movflags", "+faststart",
              os.path.join(td, "base.mp4") if late_srt else out])
        if late_srt:  # this ffmpeg has no libass: draw the subtitles as images, above the waves
            _say(progress, 70, "🔤 subtitles…")
            burn_cues(os.path.join(td, "base.mp4"), read_srt(srt), None, "bottom", out=out,
                      margin=((H // 5 + H // 12) / H + 0.03) if waves else None)
    _say(progress, 100, "✅ ਵੀਡੀਓ ਤਿਆਰ")
    return str(out)


def text_to_video(text, engine="gtts", voice=None, title="", size="youtube", image=None, progress=None):
    """ਲਿਖਤ → ਆਵਾਜ਼ (ਹਰ ਵਾਕ) → ਸਲਾਈਡਾਂ (ਹਰ ਵਾਕ ਆਪਣੇ ਸਮੇਂ) → ਵੀਡੀਓ."""
    tts = text_to_audio(text, engine, voice, progress=lambda p, m: _say(progress, p * 0.6, m))
    W, H = SIZES[size]
    out = _out("videos", title or text[:30], ".mp4")
    with tempfile.TemporaryDirectory() as td:
        lst = []
        bg = None
        if image:
            from PIL import Image, ImageFilter, ImageEnhance
            im = Image.open(image).convert("RGB")
            sc = max(W / im.width, H / im.height)
            im = im.resize((int(im.width * sc) + 1, int(im.height * sc) + 1))
            im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
            im = ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(3))).enhance(0.55)
            bg = os.path.join(td, "bg.png")
            im.save(bg)
        from PIL import Image
        if not bg:
            bg = os.path.join(td, "bg.png")
            Image.new("RGB", (W, H), "#141A33").save(bg)
        ttl = None
        if title:
            ttl = render_text_png(title, os.path.join(td, "title.png"), (W, H), int(min(W, H) * 0.05),
                                  "#F4A848", None, False, "top")
        prev_end = 0.0
        for i, s in enumerate(tts["sentences"]):
            _say(progress, 60 + 30 * i / max(1, len(tts["sentences"])), f"🖼 ਸਲਾਈਡ {i + 1}")
            png = os.path.join(td, f"s{i:04d}.png")
            txt = render_text_png(s["text"], os.path.join(td, f"t{i}.png"), (W, H), int(min(W, H) * 0.06),
                                  "#FFFFFF", None, False, "middle")
            base = Image.open(bg).convert("RGBA")
            if ttl:
                base.alpha_composite(Image.open(ttl).convert("RGBA"))
            base.alpha_composite(Image.open(txt).convert("RGBA"))
            base.convert("RGB").save(png)
            end = tts["sentences"][i + 1]["start"] if i + 1 < len(tts["sentences"]) else s["end"] + 0.5
            lst.append((png, max(0.5, end - prev_end)))
            prev_end = end
        cl = os.path.join(td, "list.txt")
        with open(cl, "w", encoding="utf-8") as f:
            for png, du in lst:
                f.write(f"file '{png}'\nduration {du:.3f}\n")
            f.write(f"file '{lst[-1][0]}'\n")
        _say(progress, 92, "🎞 ਜੋੜ ਰਿਹਾ ਹਾਂ…")
        _run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", cl, "-i", tts["path"],
              "-vf", f"scale={W}:{H},fps=30,format=yuv420p", "-map", "0:v", "-map", "1:a", *_V, *_A,
              "-shortest", "-movflags", "+faststart", out])
    _say(progress, 100, "✅ ਵੀਡੀਓ ਤਿਆਰ")
    return {"video": str(out), "audio": tts["path"], "srt": tts["srt"]}


# ═════════════════════════════════════════════════════════════════════════════
#  9. ਲਾਇਬ੍ਰੇਰੀ
# ═════════════════════════════════════════════════════════════════════════════
KIND_LABELS = {"downloads": "⬇ ਲਿਆਂਦੀਆਂ", "transcripts": "📝 ਲਿਖਤਾਂ", "summaries": "🧾 ਸਾਰ", "tts": "🗣 ਬਣੀ ਆਵਾਜ਼",
               "edits": "🎬 ਸੰਪਾਦਿਤ", "videos": "🎞 ਬਣੀਆਂ ਵੀਡੀਓ", "audio": "🎵 ਕੱਢੀ ਆਵਾਜ਼", "frames": "🖼 ਤਸਵੀਰਾਂ",
               "song_tools": "🎸 ਗੀਤ ਸੰਦ (ਕੌਰਡ, ਬੋਲ, ਲਿਖਤ-ਕੱਟ)",
               "pro_outputs": "🎬 Studio Outputs (pro_outputs)",
               "audiobooks": "📖 ਆਡੀਓਬੁੱਕਸ (audiobooks)"}


def list_library(kind=None):
    out = []
    if LIB.exists():
        for d in sorted(LIB.iterdir()):
            if not d.is_dir() or d.name.startswith((".", "_")) or (kind and d.name != kind):
                continue                                # _cache ਵਰਗੇ ਅੰਦਰੂਨੀ ਫੋਲਡਰ ਨਹੀਂ ਵਿਖਾਉਣੇ
            for f in d.iterdir():
                if f.is_file() and not f.name.startswith("."):
                    out.append({"kind": d.name, "label": KIND_LABELS.get(d.name, d.name), "path": str(f),
                                "name": f.name, "mtime": f.stat().st_mtime, "mb": round(f.stat().st_size / 1e6, 2)})
    if kind in (None, "pro_outputs"):
        po = ROOT / "pro_outputs"
        if po.is_dir():
            for f in po.iterdir():
                if f.is_file() and not f.name.startswith("."):
                    out.append({"kind": "pro_outputs", "label": KIND_LABELS["pro_outputs"], "path": str(f),
                                "name": f.name, "mtime": f.stat().st_mtime, "mb": round(f.stat().st_size / 1e6, 2)})
    if kind in (None, "audiobooks"):
        ab = ROOT / "audiobooks"
        if ab.is_dir():
            for d in sorted(ab.iterdir()):
                if not d.is_dir() or d.name.startswith((".", "_")):
                    continue
                for f in d.rglob("*"):
                    if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in AUDIO_EXT + VIDEO_EXT:
                        out.append({"kind": "audiobooks", "label": f"📖 {d.name}", "path": str(f),
                                    "name": f.name, "mtime": f.stat().st_mtime, "mb": round(f.stat().st_size / 1e6, 2)})
    return sorted(out, key=lambda x: x["mtime"], reverse=True)


# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "--tts-worker":
        _tts_worker(a[1])
    elif len(a) == 2 and a[0] == "--ic-worker":
        _ic_worker(a[1])
    elif len(a) >= 4 and a[0] == "--whisper-worker":
        segs, used = _whisper(a[1], a[2], a[3], None, words="words" in a[4:], vad="novad" not in a[4:])
        print(json.dumps({"segments": segs, "engine": used}, ensure_ascii=False))
    elif not a or a[0] in ("-h", "--help"):
        print(__doc__)
    elif a[0] == "status":
        for k, (ok, what, how) in status().items():
            print(f"{'✅' if ok else '❌'} {k:16s} {what}" + ("" if ok else f"\n      ਲਾਓ: {how}"))
    elif a[0] == "download":
        print(json.dumps(download(a[1], a[2] if len(a) > 2 else "video",
                                  progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True)), ensure_ascii=False, indent=1))
    elif a[0] == "transcribe":
        r = transcribe(a[1], a[2] if len(a) > 2 else "pa", progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True))
        print(r["text"][:2000], "\n", r["files"])
    elif a[0] == "summarize":
        r = summarize_media(a[1], progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True))
        print(r["summary"], "\n", r["file"])
    else:
        print(__doc__)
