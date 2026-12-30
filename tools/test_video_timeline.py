# -*- coding: utf-8 -*-
"""Video Editor timeline (2026-12-04): split at the playhead, remove parts, apply in one render; In/Out markers;
9:16 safe zone. Owner: compare with TikTok's editor (split + delete is its basic cut).
run: .venv/bin/python tools/test_video_timeline.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
for sub in ("studio", "engines/media"):
    sys.path.insert(0, str(ROOT / sub))

from PySide6.QtCore import QSizeF  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
import media_lab as ml  # noqa: E402
import video_timeline as vt  # noqa: E402

FAIL = 0


def check(ok, msg):
    global FAIL
    print(("  ✅ " if ok else "  ❌ ") + msg)
    FAIL += 0 if ok else 1


td = Path(tempfile.mkdtemp())
src = str(td / "v.mp4")
subprocess.run([ml.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=360x640:d=10:r=25",
                "-f", "lavfi", "-i", "sine=f=330:d=10", "-shortest", *ml._V, *ml._A, src], check=True)

print("1. split and remove")
tl = vt.Timeline(ffmpeg=ml.FFMPEG)
tl.resize(800, 92)
tl.set_video(src, 10.0)
check(tl.segments() == [(0.0, 10.0)], "one segment before any split")
tl.set_playhead(3.0)
check(tl.split_at(), "split at 3.0")
check(tl.split_at(6.0), "split at 6.0")
check(not tl.split_at(6.02) and not tl.split_at(0.01), "no split on top of another or at the very start")
check(tl.segments() == [(0.0, 3.0), (3.0, 6.0), (6.0, 10.0)], f"three segments {tl.segments()}")
tl.toggle_remove(1)
check(tl.kept_segments() == [(0.0, 3.0), (6.0, 10.0)], "middle part removed")
tl.split_at(1.5)
check(tl.removed == {2} and tl.kept_segments() == [(0.0, 1.5), (1.5, 3.0), (6.0, 10.0)],
      "a later split keeps the removed part removed (indices shift)")
tl.split_at(4.5)
check(tl.removed == {2, 3}, "splitting inside a removed part removes both halves")
for i in range(len(tl.segments())):
    tl.toggle_remove(i)
check(len(tl.kept_segments()) >= 1, "can never remove every part")
tl.clear_edits()
check(tl.segments() == [(0.0, 10.0)] and not tl.has_edits(), "clear forgets every split")

print("2. apply = one render of the kept parts")
tl.split_at(3.0)
tl.split_at(6.0)
tl.toggle_remove(1)
out = ml.keep_segments(src, tl.kept_segments(), tag="cuts", fade=0.01)
d = ml.probe(out)["duration"]
check(abs(d - 7.0) < 0.15, f"10 s minus the 3 s part = {d:.2f} s")

print("3. thumbnails strip")
paths = vt.strip_thumbs(src, 10.0, n=12, ffmpeg=ml.FFMPEG)
check(10 <= len(paths) <= 12, f"{len(paths)} frames for the strip")

print("4. In/Out markers")
tl.set_inout(2.0, 8.0)
check((tl.t_in, tl.t_out) == (2.0, 8.0), "set_inout")
tl.set_inout(9.0, 20.0)
check(tl.t_out == 10.0, "Out is kept inside the video")

print("5. safe zone only on 9:16")
vv = vt.VideoView()
vv._native = QSizeF(1080, 1920)
vv.set_safe_zone(True)
check(all(z.isVisible() for z in vv._zones), "9:16: zones shown")
bottom = vv._zones[1].rect()
check(abs(bottom.top() - 1920 * (1 - vt.SAFE_BOTTOM)) < 1, "bottom zone = the 22% used for captions (media_lab.safe_margin)")
check(vt.SAFE_BOTTOM == ml.safe_margin(1080, 1920, "bottom"), "same number in editor and captions")
vv._native = QSizeF(1920, 1080)
vv.set_safe_zone(True)
check(not any(z.isVisible() for z in vv._zones), "16:9: no zones")

print("FAILED" if FAIL else "ALL PASSED")
sys.exit(1 if FAIL else 0)
