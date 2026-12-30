# -*- coding: utf-8 -*-
"""
test_platform_export.py — 📤 ਹਰ ਮੰਚ ਦੀ ਫਾਈਲ ਨੂੰ ਉਸ ਮੰਚ ਦੇ ਨਿਯਮਾਂ ਨਾਲ ਮਾਪ ਕੇ ਪਰਖੋ.
ਚਲਾਓ:  .venv/bin/python tools/test_platform_export.py      (~1-2 ਮਿੰਟ)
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
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import loudness as L
import platform_export as pe

OK = FAIL = 0


def check(cond, msg):
    global OK, FAIL
    print(("  ✅ " if cond else "  ❌ ") + msg)
    OK += bool(cond)
    FAIL += (not cond)


def song(seconds=100, sr=44100):
    """ਨੀਵਾਂ ਅੰਤਰਾ, 40-60 s ਉੱਚਾ ਮੁਖੜਾ (ਛੋਟੀ ਵੀਡੀਓ ਲਈ ਆਪੇ ਚੁਣਿਆ ਜਾਣਾ ਚਾਹੀਦਾ)."""
    t = np.arange(sr * seconds) / sr
    env = np.where((t >= 40) & (t < 60), 0.35, 0.08)
    x = env * (np.sin(2 * np.pi * 196 * t) + 0.5 * np.sin(2 * np.pi * 294 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * 2 * t))
    rng = np.random.default_rng(0)
    return np.stack([x, x * 0.95 + 0.002 * rng.standard_normal(len(t))], 1).astype(np.float32), sr


def moov_first(path):
    with open(path, "rb") as f:
        head = f.read(4096)
    return head.find(b"moov") != -1 and (head.find(b"mdat") == -1 or head.find(b"moov") < head.find(b"mdat"))


def color_space(path):
    r = subprocess.run([pe.FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=color_space,color_primaries,color_transfer", "-of", "json", path], capture_output=True, text=True)
    s = json.loads(r.stdout)["streams"][0]
    return s.get("color_space"), s.get("color_primaries"), s.get("color_transfer")


def main():
    t0 = time.time()
    import soundfile as sf
    from PIL import Image
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        y, sr = song()
        src = td / "ਮੇਰਾ_ਗੀਤ.wav"
        sf.write(src, y, sr)
        img = td / "ਤਸਵੀਰ.jpg"
        g = np.linspace(0, 255, 1600)
        Image.fromarray(np.stack([np.tile(g, (900, 1)), np.tile(g[::-1], (900, 1)), np.full((900, 1600), 90)], 2)
                        .astype(np.uint8)).save(img)
        srt = td / "ਬੋਲ.srt"
        srt.write_text("1\n00:00:01,000 --> 00:00:04,000\nਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖ਼ਾਲਸਾ\n", encoding="utf-8")

        print("1. ਪੂਰਾ pack (6 ਮੰਚ)")
        info = pe.make_pack(str(src), "ਮੇਰਾ ਗੀਤ", "ਗਾਇਕ ਜੀ", str(img), list(pe.PLATFORMS), str(srt),
                            description="ਪੁਰਾਣੀ recording, ਸਾਫ਼ ਕਰਕੇ.", credits="ਮੂਲ: 1965", lib=td / "packs")
        F = info["files"]
        check(set(F) == set(pe.PLATFORMS) and all(os.path.exists(p) for v in F.values() for p in v),
              f"ਹਰ ਮੰਚ ਦੀਆਂ ਫਾਈਲਾਂ ਬਣੀਆਂ ({sum(len(v) for v in F.values())}) · {info['seconds']} s")

        print("\n2. Distributor (Spotify / Apple Music / YouTube Music / Amazon)")
        wav = next(p for p in F["distributor"] if p.endswith(".wav"))
        c = pe.probe(wav)
        check(c["audio"]["codec"] == "pcm_s16le" and c["audio"]["sr"] == 44100 and c["audio"]["ch"] == 2,
              f"WAV 16-bit 44.1 kHz stereo ({c['audio']})")
        m = L.measure_file(wav)
        check(abs(m["lufs"] + 14) <= 0.5 and m["true_peak"] <= -1.0,
              f"ਉੱਚਾਈ {m['lufs']} LUFS, true peak {m['true_peak']} dBTP (Spotify: -14, ≤ -1)")
        cov = Image.open(next(p for p in F["distributor"] if p.endswith(".jpg")))
        check(cov.size == (3000, 3000) and cov.mode == "RGB" and cov.format == "JPEG", f"cover {cov.size} {cov.mode} {cov.format}")

        print("\n3. ਵੀਡੀਓ ਮੰਚ")
        exp = {"youtube": ((1920, 1080), 100), "shorts": ((1080, 1920), 60), "post": ((1080, 1350), 90),
               "whatsapp": ((720, 1280), 60)}
        for key, ((W, H), length) in exp.items():
            vid = next(p for p in F[key] if p.endswith(".mp4"))
            c = info["checks"][vid]
            ok = (c["video"]["codec"] == "h264" and (c["video"]["w"], c["video"]["h"]) == (W, H)
                  and c["audio"]["codec"] == "aac" and c["audio"]["sr"] == 48000 and abs(c["duration"] - length) < 0.6)
            check(ok, f"{key}: {c['video']['w']}×{c['video']['h']} h264 + aac 48 kHz, {c['duration']:.1f} s (ਚਾਹੀਦਾ {length})")
            mv = L.measure_file(vid)
            if key in ("youtube",):
                check(abs(mv["lufs"] + 14) <= 0.6 and mv["true_peak"] <= -0.5,
                      f"{key}: ਉੱਚਾਈ {mv['lufs']} LUFS, true peak {mv['true_peak']} dBTP (AAC ਤੋਂ ਬਾਅਦ)")
            check(moov_first(vid), f"{key}: faststart (ਵੈੱਬ ਤੇ ਤੁਰੰਤ ਚੱਲੇ)")
        cs = color_space(next(p for p in F["youtube"] if p.endswith(".mp4")))
        check(cs == ("bt709", "bt709", "bt709"), f"YouTube: ਰੰਗ BT.709 {cs}")
        st = info["short_start"]
        check(st <= 40 and st + 60 >= 60, f"ਛੋਟੀ ਵੀਡੀਓ ਵਿੱਚ ਮੁਖੜਾ (40-60 s) ਪੂਰਾ: ਸ਼ੁਰੂ {st:.0f} s")
        check(info["seconds"] < 400, f"ਸਮਾਂ: {info['seconds']} s ਸਾਰੇ ਮੰਚ (100 s ਗੀਤ; encoder {pe.h264_encoder()})")
        wa = next(p for p in F["whatsapp"] if p.endswith(".mp4"))
        check(info["checks"][wa]["mb"] <= 16, f"WhatsApp ਵੀਡੀਓ {info['checks'][wa]['mb']:.1f} MB (≤ 16)")
        mp3 = next(p for p in F["whatsapp"] if p.endswith(".mp3"))
        check(info["checks"][mp3]["audio"]["codec"] == "mp3" and abs(info["checks"][mp3]["duration"] - 100) < 0.5,
              "WhatsApp: ਪੂਰਾ ਗੀਤ mp3")
        fl = F["soundcloud"][0]
        check(info["checks"][fl]["audio"]["codec"] == "flac", "SoundCloud: FLAC (ਬਿਨਾਂ ਘਾਟੇ)")
        # ਗੁਰਮੁਖੀ ਸਿਰਲੇਖ ਵੀਡੀਓ ਵਿੱਚ ਦਿਸਦਾ: ਉੱਪਰਲਾ ਹਿੱਸਾ ਪਿਛੋਕੜ ਨਾਲੋਂ ਵੱਖਰਾ
        fr = td / "f.png"
        subprocess.run([pe.FFMPEG, "-y", "-v", "error", "-ss", "2", "-i", next(p for p in F["youtube"] if p.endswith(".mp4")),
                        "-frames:v", "1", fr], check=True)
        a = np.asarray(Image.open(fr).convert("L"), np.float32)
        top = a[40:220, 300:1620]
        check(top.std() > 25 and (top > 230).mean() > 0.01, f"YouTube ਵੀਡੀਓ ਵਿੱਚ ਸਿਰਲੇਖ ਦਿਸਦਾ (ਚਿੱਟੇ ਅੱਖਰ {100 * (top > 230).mean():.1f}%)")

        print("\n4. ਹਦਾਇਤਾਂ ਅਤੇ ਹੋਰ")
        rd = Path(info["readme"]).read_text(encoding="utf-8")
        check(all(pe.PLATFORMS[k]["label"] in rd for k in F) and "Rights" in rd and "youtube.com/upload" in rd
              and "ਮੂਲ: 1965" in rd, "UPLOAD_ਹਦਾਇਤਾਂ.txt: ਹਰ ਮੰਚ, ਪੰਜਾਬੀ + English, upload links, ਹੱਕਾਂ ਦੀ ਚੇਤਾਵਨੀ")
        c2 = pe.cover_art(None, "ਪੁਰਾਤਨ ਬਾਣੀ", "ਭਾਈ ਸਾਹਿਬ", td / "c2.jpg")
        a2 = np.asarray(Image.open(c2).convert("L"), np.float32)
        check(Image.open(c2).size == (3000, 3000) and (a2 > 230).mean() > 0.005,
              f"ਤਸਵੀਰ ਨਾ ਹੋਵੇ ਤਾਂ ਗੁਰਮੁਖੀ ਸਿਰਲੇਖ ਵਾਲਾ cover ਆਪੇ ({100 * (a2 > 230).mean():.1f}% ਅੱਖਰ)")
        short = pe.make_pack(str(src), "ਛੋਟਾ", platforms=["shorts"], short_start=10, lib=td / "packs")
        v = short["files"]["shorts"][0]
        check(abs(short["checks"][v]["duration"] - 60) < 0.6 and short["short_start"] == 10, "ਛੋਟੀ ਵੀਡੀਓ ਆਪਣੇ ਚੁਣੇ ਸਮੇਂ (10 s) ਤੋਂ")
        check(len(pe.list_library(td / "packs")) == 2, "ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਦੋਵੇਂ packs")
        try:
            pe.make_pack(str(src), "x", platforms=["nope"], lib=td / "packs")
            check(False, "ਗ਼ਲਤ ਮੰਚ → ਸਾਫ਼ ਸੁਨੇਹਾ")
        except ValueError as e:
            check("ਮੰਚ" in str(e), f"ਗ਼ਲਤ ਮੰਚ → ਸਾਫ਼ ਸੁਨੇਹਾ ({e})")
    print(f"\n{OK}/{OK + FAIL} ਠੀਕ · {time.time() - t0:.0f}s")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
