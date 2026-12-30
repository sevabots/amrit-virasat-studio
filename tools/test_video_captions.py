# -*- coding: utf-8 -*-
"""Video Editor captions on this Mac's ffmpeg (2026-12-04).

'Subtitles ਲਾਓ' with 'burn' failed on every video: Homebrew ffmpeg 8.1 has no libass, so no 'subtitles' filter
("No such filter: 'subtitles'"). Burned captions now fall back to images drawn per cue (same Gurmukhi path as
add_text). Also checked: Shorts captions (1-3 words per cue) and the 9:16 safe zone (TikTok/Reels cover the bottom
~20% with their own caption and buttons, so text must sit above it).
run: .venv/bin/python tools/test_video_captions.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engines" / "media"))
import media_lab as ml  # noqa: E402

FAIL = 0


def check(ok, msg):
    global FAIL
    print(("  ✅ " if ok else "  ❌ ") + msg)
    FAIL += 0 if ok else 1


def frame(video, t, W, H):
    raw = subprocess.run([ml.FFMPEG, "-v", "error", "-ss", str(t), "-i", video, "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W).astype(np.float32)


td = Path(tempfile.mkdtemp())
W, H = 540, 960
src = str(td / "v.mp4")
subprocess.run([ml.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=0x404040:s={W}x{H}:d=6:r=25",
                "-f", "lavfi", "-i", "sine=f=440:d=6", "-shortest", *ml._V, *ml._A, src], check=True)
srt = td / "s.srt"
srt.write_text("1\n00:00:00,500 --> 00:00:02,500\nਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖ਼ਾਲਸਾ ਵਾਹਿਗੁਰੂ ਜੀ ਕੀ ਫ਼ਤਿਹ\n\n"
               "2\n00:00:03,500 --> 00:00:05,000\nਦੂਜੀ ਲਾਈਨ\n", encoding="utf-8")
base = frame(src, 1.0, W, H)

print("1. burned subtitles work on this ffmpeg", "(has libass)" if ml.has_subtitles_filter() else "(no libass: image fallback)")
out = ml.subtitles(src, str(srt), burn=True)
inf = ml.probe(out)
check(abs(inf["duration"] - 6) < 0.2 and inf["has_audio"], f"output plays: {inf['duration']} s, audio {inf['has_audio']}")
diff_on = np.abs(frame(out, 1.5, W, H) - base).mean()
diff_off = np.abs(frame(out, 3.0, W, H) - base).mean()
check(diff_on > 1.0, f"caption visible during its cue (mean change {diff_on:.2f})")
check(diff_off < 0.5, f"no caption between cues (mean change {diff_off:.2f})")

print("2. 9:16: the caption sits above the area TikTok/Reels cover")
rows = np.where(np.abs(frame(out, 1.5, W, H) - base).max(axis=1) > 40)[0]
check(len(rows) > 0 and rows.max() < H * 0.80, f"lowest caption row {rows.max() if len(rows) else -1} < {int(H * 0.80)}")

print("3. Shorts captions: at most 3 words per cue, time kept")
cues = ml.shorts_cues(ml.read_srt(str(srt)))
check(all(len(c["text"].split()) <= 3 for c in cues) and len(cues) == 4, f"{len(cues)} cues: {[c['text'] for c in cues]}")
check(abs(cues[0]["start"] - 0.5) < 1e-6 and abs(cues[2]["end"] - 2.5) < 1e-6, "first line's pieces fill 0.5-2.5 s")
out2 = ml.subtitles(src, str(srt), burn=True, style="shorts")
check(np.abs(frame(out2, 1.0, W, H) - base).mean() > 1.0, "shorts captions burned")

print("4. 16:9 keeps the usual 6% margin")
check(ml.safe_margin(1920, 1080) == 0.06 and ml.safe_margin(1080, 1920) == 0.22, "safe_margin 16:9 0.06, 9:16 0.22")

print("FAILED" if FAIL else "ALL PASSED")
sys.exit(1 if FAIL else 0)
