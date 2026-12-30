# -*- coding: utf-8 -*-
"""
platform_export.py — 📤 ਹਰ ਮੰਚ ਲਈ ਤਿਆਰ ਫਾਈਲਾਂ · Platform pack                            (2026-10-27)

ਇੱਕ ਆਵਾਜ਼ (ਗੀਤ / ਕਥਾ / ਸਾਫ਼ ਕੀਤੀ ਪੁਰਾਣੀ recording) + ਇੱਕ ਤਸਵੀਰ → ਹਰ ਮੰਚ ਦੇ ਨਿਯਮਾਂ ਮੁਤਾਬਕ ਫਾਈਲਾਂ,
ਇੱਕੋ ਫੋਲਡਰ ਵਿੱਚ, ਅਤੇ ਹਰ ਮੰਚ ਲਈ upload ਦੀਆਂ ਹਦਾਇਤਾਂ (ਪੰਜਾਬੀ + English).
One audio + one picture → correctly formatted files for every platform, plus upload notes.

ਮੰਚਾਂ ਦੇ ਨਿਯਮ 2026-10 ਨੂੰ ਪਰਖੇ (ਬਦਲ ਸਕਦੇ ਹਨ — ਹਰ ਇੱਕ ਨਾਲ ਸਰੋਤ ਲਿਖਿਆ ਹੈ, ਲੋੜ ਪਵੇ ਤਾਂ ਇੱਥੇ ਬਦਲੋ):
  • Spotify: master -14 LUFS, true peak ≤ -1 dBTP (support.spotify.com/artists/article/loudness-normalization)
  • YouTube: MP4, AAC-LC 48 kHz, stereo 384 kbps, H.264, BT.709 (support.google.com/youtube/answer/1722171)
  • YouTube Shorts: 9:16, 1080×1920, ≤ 3 ਮਿੰਟ
  • Instagram Reels / TikTok / Facebook Reels: 9:16 1080×1920 (ਲੰਬਾਈ ਦੀਆਂ ਹੱਦਾਂ ਵੱਖ — ਇੱਥੇ 60 s ਟੁਕੜਾ ਸਭ ਲਈ ਚੱਲਦਾ)
  • Instagram/Facebook post: 4:5, 1080×1350
  • WhatsApp status: ≤ 60 s ਵੀਡੀਓ; ਛੋਟੀ ਫਾਈਲ (ਇੱਥੇ ≤ 16 MB ਰੱਖੀ)
  • Distributors (Spotify / Apple Music / YouTube Music / Amazon ਲਈ): WAV 16-bit 44.1 kHz + cover 3000×3000 JPG

ਕੋਈ ਖਾਤਾ ਜਾਂ password ਨਹੀਂ ਵਰਤਦਾ: ਫਾਈਲਾਂ ਤਿਆਰ ਕਰਦਾ ਹੈ ਅਤੇ upload ਸਫ਼ੇ ਦਾ link ਦਿੰਦਾ ਹੈ; upload ਤੁਸੀਂ ਆਪ ਕਰਦੇ ਹੋ
(ਫਾਈਲ ਨੂੰ Studio ਤੋਂ ਸਿੱਧਾ browser ਦੇ upload ਸਫ਼ੇ ਉੱਤੇ ਖਿੱਚ ਕੇ ਛੱਡ ਸਕਦੇ ਹੋ).

ਵਰਤੋਂ:
  python engines/media/platform_export.py song.wav --title "ਮੇਰਾ ਗੀਤ" --artist "ਗਾਇਕ" --image cover.jpg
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

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser
from pathlib import Path

import numpy as np

import loudness as L

ROOT = Path(amrit_paths.ROOT)
LIB = ROOT / "share_packs"
FONTS = ROOT / "assets" / "fonts"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
SR = 48000                                      # ਵੀਡੀਓ ਮੰਚ 48 kHz; distributor WAV 44.1 kHz ਵੱਖਰਾ ਬਣਦਾ

# key → ਵੇਰਵਾ. kind: audio | video. max_s: ਵੱਧ ਤੋਂ ਵੱਧ ਲੰਬਾਈ (None = ਪੂਰਾ). size: (W, H).
PLATFORMS = {
    "distributor": {"label": "🎵 Spotify · Apple Music · YouTube Music · Amazon (distributor ਰਾਹੀਂ)",
                    "kind": "audio", "upload": "", "note_pa": "ਆਪਣੇ distributor (ਜਿਵੇਂ DistroKid, CD Baby, TuneCore, Amuse) "
                    "ਉੱਤੇ WAV ਅਤੇ cover.jpg ਪਾਓ — ਉਹ ਸਾਰੇ streaming ਮੰਚਾਂ ਤੇ ਭੇਜਦੇ ਹਨ.",
                    "note_en": "Upload the WAV and cover.jpg to your distributor (e.g. DistroKid, CD Baby, TuneCore, Amuse); "
                    "they deliver to all streaming services."},
    "youtube": {"label": "▶️ YouTube (16:9 ਵੀਡੀਓ)", "kind": "video", "size": (1920, 1080), "max_s": None,
                "upload": "https://www.youtube.com/upload",
                "note_pa": "YouTube Studio ਵਿੱਚ 'Create → Upload' ਅਤੇ ਇਹ mp4 ਖਿੱਚ ਕੇ ਛੱਡੋ.",
                "note_en": "In YouTube Studio choose Create → Upload and drop this mp4."},
    "shorts": {"label": "📱 Shorts · Reels · TikTok · Facebook Reels (9:16)", "kind": "video", "size": (1080, 1920),
               "max_s": 60, "upload": "https://www.tiktok.com/upload",
               "note_pa": "ਇੱਕੋ ਫਾਈਲ YouTube Shorts, Instagram Reels, TikTok ਅਤੇ Facebook Reels ਸਭ ਤੇ ਚੱਲਦੀ ਹੈ (60 s).",
               "note_en": "One file works for YouTube Shorts, Instagram Reels, TikTok and Facebook Reels (60 s)."},
    "post": {"label": "🟧 Instagram / Facebook post (4:5)", "kind": "video", "size": (1080, 1350), "max_s": 90,
             "upload": "https://www.instagram.com/",
             "note_pa": "Instagram / Facebook ਉੱਤੇ ਆਮ post ਲਈ (ਸਭ ਤੋਂ ਵੱਧ ਥਾਂ ਮੱਲਦਾ 4:5 ਆਕਾਰ).",
             "note_en": "For a regular Instagram / Facebook post (4:5 takes the most screen space)."},
    "whatsapp": {"label": "💬 WhatsApp (status ਵੀਡੀਓ + mp3)", "kind": "video", "size": (720, 1280), "max_s": 60,
                 "max_mb": 16, "upload": "https://web.whatsapp.com/",
                 "note_pa": "Status ਲਈ 60 s ਵੀਡੀਓ; ਪੂਰਾ ਗੀਤ mp3 ਵਜੋਂ ਭੇਜੋ.",
                 "note_en": "60 s video for Status; send the full song as the mp3."},
    "soundcloud": {"label": "☁️ SoundCloud (ਬਿਨਾਂ ਘਾਟੇ FLAC)", "kind": "audio", "upload": "https://soundcloud.com/upload",
                   "note_pa": "SoundCloud ਉੱਤੇ FLAC ਪਾਓ (ਉਹ ਆਪ MP3/AAC ਬਣਾਉਂਦੇ ਹਨ).",
                   "note_en": "Upload the FLAC (SoundCloud makes its own MP3/AAC)."},
}
DEFAULT_SET = ["distributor", "youtube", "shorts", "whatsapp"]


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _slug(s):
    s = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", str(s)).strip()
    return re.sub(r"\s+", "_", s)[:60] or "track"


def _run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{Path(str(cmd[0])).name}: " + (r.stderr or r.stdout).strip()[-600:])
    return r


def probe(path):
    r = _run([FFPROBE, "-v", "error", "-show_entries",
              "format=duration,size:stream=codec_type,codec_name,width,height,sample_rate,channels,bit_rate,bits_per_sample,pix_fmt",
              "-of", "json", path])
    d = json.loads(r.stdout)
    out = {"duration": float(d["format"].get("duration", 0) or 0), "mb": int(d["format"].get("size", 0)) / 1e6}
    for s in d.get("streams", []):
        if s["codec_type"] == "video" and "video" not in out:
            out["video"] = {"codec": s.get("codec_name"), "w": s.get("width"), "h": s.get("height"),
                            "pix_fmt": s.get("pix_fmt")}
        if s["codec_type"] == "audio" and "audio" not in out:
            out["audio"] = {"codec": s.get("codec_name"), "sr": int(s.get("sample_rate", 0) or 0),
                            "ch": s.get("channels"), "bits": s.get("bits_per_sample")}
    return out


def best_segment(y, sr, length_s):
    """ਗੀਤ ਦਾ ਸਭ ਤੋਂ ਭਰਿਆ ਹਿੱਸਾ (ਅਕਸਰ ਮੁਖੜਾ/chorus): length_s ਦੀ ਖਿੜਕੀ ਜਿਸਦੀ ਔਸਤ ਉੱਚਾਈ ਸਭ ਤੋਂ ਵੱਧ.
    ਸ਼ੁਰੂ ਨੂੰ 1 s ਦੇ ਕਦਮਾਂ ਤੇ ਰੱਖਦਾ. ਮੋੜਦਾ start (s)."""
    x = np.asarray(y, np.float64)
    x = x.mean(1) if x.ndim > 1 else x
    dur = len(x) / sr
    if dur <= length_s + 1:
        return 0.0
    sec = np.array([np.sqrt(np.mean(x[i * sr:(i + 1) * sr] ** 2)) for i in range(int(dur))])
    w = int(length_s)
    scores = np.convolve(sec, np.ones(w), mode="valid")
    return float(np.argmax(scores))


def cover_art(image, title, artist, out, size=3000):
    """ਤਸਵੀਰ → 3000×3000 JPG (ਵਿਚਕਾਰੋਂ ਚੌਰਸ). ਤਸਵੀਰ ਨਾ ਹੋਵੇ ਤਾਂ ਸਾਦਾ ਸਿਰਲੇਖ-ਕਾਰਡ (ਗੁਰਮੁਖੀ)."""
    from PIL import Image, ImageDraw
    if image and os.path.exists(image):
        im = Image.open(image).convert("RGB")
        s = min(im.size)
        l, t = (im.width - s) // 2, (im.height - s) // 2
        im = im.crop((l, t, l + s, t + s)).resize((size, size), Image.LANCZOS)
    else:
        im = Image.new("RGB", (size, size), (16, 24, 38))
        d = ImageDraw.Draw(im)
        for i in range(0, size, 6):                      # ਹਲਕੀ ਕੇਸਰੀ ਲਹਿਰ
            yy = int(size * 0.72 + size * 0.04 * np.sin(i / size * 12))
            d.line([(i, yy), (i, yy + 4)], fill=(244, 168, 72))
        with tempfile.TemporaryDirectory() as td:
            from media_lab import render_text_png
            for txt, px, pos in ((title, 210, "middle"), (artist, 120, "bottom")):
                if not txt:
                    continue
                png = render_text_png(txt, os.path.join(td, "t.png"), (size, size), px, "#FFFFFF", None, False,
                                      pos, True, 0.12)
                layer = Image.open(png).convert("RGBA")
                im = Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")
    im.save(out, "JPEG", quality=92)
    return str(out)


_ENC = {}


def h264_encoder():
    """Mac ਤੇ Apple ਦਾ hardware encoder (h264_videotoolbox) ਕਈ ਗੁਣਾ ਤੇਜ਼; ਨਹੀਂ ਤਾਂ libx264."""
    if "name" not in _ENC:
        try:
            r = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=30)
            ok = "h264_videotoolbox" in r.stdout and sys.platform == "darwin"
        except Exception:
            ok = False
        _ENC["name"] = "h264_videotoolbox" if ok and os.environ.get("AMRIT_X264") != "1" else "libx264"
    return _ENC["name"]


def _vargs(W, H, small):
    """H.264 ਸੈਟਿੰਗਾਂ. YouTube 1080p30 ਲਈ 8 Mbps ਸਿਫ਼ਾਰਸ਼ (still ਤਸਵੀਰ ਲਈ ਘੱਟ ਵੀ ਕਾਫ਼ੀ)."""
    color = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p"]
    rate = "1200k" if small else ("8M" if W * H >= 1920 * 1080 else "6M")
    if h264_encoder() == "h264_videotoolbox":
        return ["-c:v", "h264_videotoolbox", "-profile:v", "high", "-b:v", rate, *color]
    crf = "27" if small else "21"
    return ["-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-tune", "stillimage", "-crf", crf,
            "-maxrate", rate, "-bufsize", rate, *color]


def _video(audio, image, title, artist, W, H, out, start=0.0, length=None, srt=None, abr="384k", small=False):
    """ਤਸਵੀਰ + ਲਹਿਰਾਂ + ਸਿਰਲੇਖ (+ subtitles) → H.264 / AAC mp4, faststart, BT.709."""
    from media_lab import render_text_png
    with tempfile.TemporaryDirectory() as td:
        inputs, fc = [], []
        if image and os.path.exists(image):
            inputs += ["-loop", "1", "-framerate", "25", "-i", image]
            fc.append(f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps=25[bg]")
        else:
            inputs += ["-f", "lavfi", "-i", f"color=c=#101826:s={W}x{H}:r=25"]
            fc.append("[0:v]setsar=1[bg]")
        inputs += ["-ss", f"{start:.3f}"] + (["-t", f"{length:.3f}"] if length else []) + ["-i", audio]
        wh = H // 6
        fc.append(f"[1:a]aformat=channel_layouts=mono,showwaves=s={W}x{wh}:mode=cline:rate=25:colors=0xF4A848@0.9,format=rgba[w]")
        fc.append(f"[bg][w]overlay=0:{H - wh - H // 10}[bw]")
        cur, idx = "bw", 2
        caption = title + (f"\n{artist}" if artist else "")
        if caption.strip():
            png = render_text_png(caption, os.path.join(td, "t.png"), (W, H), int(min(W, H) * 0.065), "#FFFFFF",
                                  None, True, "top")
            inputs += ["-i", png]
            fc.append(f"[{cur}][{idx}:v]overlay=0:0[bt]")
            cur, idx = "bt", idx + 1
        if srt and os.path.exists(srt):
            s2 = os.path.join(td, "s.srt")
            shutil.copy(srt, s2)
            px = max(14, int(H / 1080 * 22))
            style = (f"FontName=Mukta Mahee,FontSize={px},PrimaryColour=&H00FFFFFF,BorderStyle=3,Outline=2,Shadow=0,"
                     f"MarginV={int(px * 5)},Bold=1")
            fc.append(f"[{cur}]subtitles=filename='{s2}':fontsdir='{FONTS}':force_style='{style}'[bs]")
            cur = "bs"
        fc.append(f"[{cur}]format=yuv420p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709[v]")
        v = _vargs(W, H, small)
        # Exact length: with a filter graph, '-shortest' alone over-runs by ~1 s on ffmpeg 5+ (Homebrew ships 7/8).
        total = probe(audio)["duration"]
        dur = max(0.04, min(length, total - start) if length else total - start)
        _run([FFMPEG, "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "1:a",
              "-shortest", "-t", f"{dur:.3f}", *v, "-c:a", "aac", "-b:a", abr, "-ar", "48000", "-ac", "2",
              "-movflags", "+faststart", out])
    return str(out)


def make_pack(audio, title, artist="", image=None, platforms=None, srt=None, short_start="auto", short_len=60,
              out_dir=None, description="", credits="", progress=None, lib=None):
    """
    ਮੁੱਖ ਕੰਮ. ਮੋੜਦਾ dict: dir, files {platform: [paths]}, checks {path: probe}, readme, master report.
    short_start: "auto" (ਸਭ ਤੋਂ ਭਰਿਆ ਹਿੱਸਾ) ਜਾਂ ਸਕਿੰਟ.
    """
    t0 = time.time()
    platforms = [p for p in (platforms or DEFAULT_SET) if p in PLATFORMS]
    if not platforms:
        raise ValueError("ਘੱਟੋ-ਘੱਟ ਇੱਕ ਮੰਚ ਚੁਣੋ · Choose at least one platform")
    title = (title or Path(audio).stem).strip()
    lib = Path(lib) if lib else LIB
    out = Path(out_dir) if out_dir else lib / f"{time.strftime('%Y%m%d-%H%M%S')}_{_slug(title)}"
    out.mkdir(parents=True, exist_ok=True)
    stem = _slug(title)
    files = {}

    _say(progress, 3, "🎚 ਉੱਚਾਈ: -14 LUFS, true peak ≤ -1.5 dBTP (lossy encoding ਲਈ ਥਾਂ ਛੱਡ ਕੇ)…")
    y, sr = L.read(audio, SR)
    if len(y) < sr:
        raise ValueError("ਆਵਾਜ਼ ਬਹੁਤ ਛੋਟੀ ਹੈ · Audio too short")
    ym, rep = L.master(y, sr, -14.0, -1.5)
    import soundfile as sf
    master48 = out / "_master_48k.wav"
    sf.write(master48, ym, sr, subtype="FLOAT")
    dur = len(ym) / sr
    start = best_segment(ym, sr, short_len) if short_start == "auto" else max(0.0, min(float(short_start), dur - 1))
    n = len(platforms)
    for i, key in enumerate(platforms):
        P = PLATFORMS[key]
        _say(progress, 8 + 85 * i / n, f"{P['label'].split('(')[0].strip()}…")
        d = out / key
        d.mkdir(exist_ok=True)
        got = []
        if key == "distributor":
            wav = d / f"{stem}_44k1_16bit.wav"
            _run([FFMPEG, "-y", "-v", "error", "-i", master48, "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
                  "-af", "aresample=resampler=soxr:dither_method=triangular", wav])
            got += [str(wav), cover_art(image, title, artist, d / "cover_3000.jpg")]
        elif key == "soundcloud":
            fl = d / f"{stem}.flac"
            _run([FFMPEG, "-y", "-v", "error", "-i", master48, "-ar", "48000", "-c:a", "flac",
                  "-sample_fmt", "s32", fl])
            got.append(str(fl))
        else:
            W, H = P["size"]
            mx = P.get("max_s")
            if mx and dur > mx:                      # ਇਸ ਮੰਚ ਦੀ ਲੰਬਾਈ ਮੁਤਾਬਕ ਸ਼ੁਰੂ (ਅਖ਼ੀਰ ਤੋਂ ਬਾਹਰ ਨਾ ਜਾਵੇ)
                st0 = best_segment(ym, sr, mx) if short_start == "auto" else start
                st, ln = min(max(0.0, st0), dur - mx), float(mx)
            else:
                st, ln = 0.0, None
            vid = d / f"{stem}_{W}x{H}.mp4"
            small = key == "whatsapp"
            _video(str(master48), image, title, artist, W, H, str(vid), st, ln, srt if not ln or st == 0 else None,
                   abr="128k" if small else ("384k" if key == "youtube" else "256k"), small=small)
            got.append(str(vid))
            if small:
                mp3 = d / f"{stem}.mp3"
                _run([FFMPEG, "-y", "-v", "error", "-i", master48, "-c:a", "libmp3lame", "-b:a", "128k", mp3])
                got.append(str(mp3))
        files[key] = got

    _say(progress, 95, "📝 upload ਦੀਆਂ ਹਦਾਇਤਾਂ…")
    checks = {p: probe(p) for v in files.values() for p in v if not p.endswith(".jpg")}
    readme = out / "UPLOAD_ਹਦਾਇਤਾਂ.txt"
    _write_readme(readme, title, artist, description, credits, files, checks, rep, start if dur > short_len else 0)
    master48.unlink(missing_ok=True)
    info = {"title": title, "artist": artist, "source": str(audio), "dir": str(out), "files": files,
            "checks": checks, "master": rep, "short_start": start, "readme": str(readme),
            "seconds": round(time.time() - t0, 1), "created": time.strftime("%Y-%m-%d %H:%M")}
    with open(out / "pack.json", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    _say(progress, 100, f"✅ ਤਿਆਰ — {sum(len(v) for v in files.values())} ਫਾਈਲਾਂ ({info['seconds']} s)")
    return info


def _write_readme(path, title, artist, description, credits, files, checks, rep, short_start):
    L_ = [f"{title}" + (f" — {artist}" if artist else ""), "=" * 60, "",
          "ਹਰ ਮੰਚ ਲਈ ਫਾਈਲਾਂ · Files for each platform", ""]
    for key, ps in files.items():
        P = PLATFORMS[key]
        L_.append(f"■ {P['label']}")
        for p in ps:
            c = checks.get(p, {})
            bits = []
            if c.get("video"):
                bits.append(f"{c['video']['w']}×{c['video']['h']}")
            if c.get("audio"):
                bits.append(f"{c['audio']['codec']} {c['audio']['sr'] // 1000 if c['audio']['sr'] else ''} kHz")
            if c:
                bits.append(f"{c['duration']:.0f} s, {c['mb']:.1f} MB")
            L_.append(f"   {os.path.relpath(p, path.parent)}" + (f"  ({', '.join(bits)})" if bits else ""))
        L_.append(f"   ਪੰਜਾਬੀ: {P['note_pa']}")
        L_.append(f"   English: {P['note_en']}")
        if P.get("upload"):
            L_.append(f"   Upload: {P['upload']}")
        L_.append("")
    L_ += [f"ਉੱਚਾਈ · Loudness: {rep.get('lufs_after')} LUFS, true peak {rep.get('true_peak')} dBTP "
           f"(Spotify/YouTube -14 LUFS, ≤ -1 dBTP)",
           f"ਛੋਟੀ ਵੀਡੀਓ ਦਾ ਟੁਕੜਾ · Short clip starts at: {int(short_start // 60)}:{int(short_start % 60):02d}", "",
           "ਵੇਰਵਾ · Description (copy):", description or title, ""]
    if credits:
        L_ += ["ਸਿਹਰਾ · Credits:", credits, ""]
    L_ += ["#ਵਿਰਾਸਤ #ਪੰਜਾਬੀ #Punjabi #Virasat #AmritVirasatStudio", "",
           "⚠️ ਹੱਕ · Rights: ਪੁਰਾਣੀਆਂ recordings ਦੇ ਹੱਕ (copyright) ਪਹਿਲਾਂ ਪਰਖੋ — ਸਿਰਫ਼ ਆਪਣੀ, ਜਾਂ ਇਜਾਜ਼ਤ ਵਾਲੀ, ਜਾਂ ਹੱਕ-ਮੁਕਤ "
           "recording ਹੀ upload ਕਰੋ. Check the rights of old recordings first; upload only what you own, have "
           "permission for, or is in the public domain.",
           "", "Amrit Virasat Studio"]
    path.write_text("\n".join(L_), encoding="utf-8")


def open_upload(key):
    url = PLATFORMS.get(key, {}).get("upload")
    if url:
        webbrowser.open(url)
    return url


def list_library(lib=None):
    lib = Path(lib) if lib else LIB
    out = []
    if lib.exists():
        for d in sorted(lib.iterdir(), reverse=True):
            p = d / "pack.json"
            if p.exists():
                try:
                    out.append(json.loads(p.read_text(encoding="utf-8")))
                except Exception:
                    continue
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="📤 Platform pack — ਹਰ ਮੰਚ ਲਈ ਤਿਆਰ ਫਾਈਲਾਂ")
    ap.add_argument("audio")
    ap.add_argument("--title", default="")
    ap.add_argument("--artist", default="")
    ap.add_argument("--image")
    ap.add_argument("--srt")
    ap.add_argument("--platforms", default=",".join(DEFAULT_SET), help=",".join(PLATFORMS))
    a = ap.parse_args()
    info = make_pack(a.audio, a.title, a.artist, a.image, a.platforms.split(","), a.srt,
                     progress=lambda p, m: print(f"{p:3d}% {m}"))
    print(Path(info["readme"]).read_text(encoding="utf-8"))
