# -*- coding: utf-8 -*-
"""
test_arrange_video.py — 🎬 Arrange's picture: layers, photos, titles, dissolves, captions, measured (2026-11-22)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Made-up coloured test videos and pictures; every check reads pixels of the real ffmpeg output.
Run: .venv/bin/python tools/test_arrange_video.py
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np            # noqa: E402
import arrange as ar          # noqa: E402
import arrange_video as av    # noqa: E402

T0 = time.time()
TMP = Path(tempfile.mkdtemp(prefix="arrvid_"))
FF = ar.FFMPEG
ok = bad = 0


def check(cond, msg):
    global ok, bad
    if cond:
        ok += 1
        print(f"  ✅ {msg}")
    else:
        bad += 1
        print(f"  ❌ {msg}")


def ff(*a):
    r = subprocess.run([FF, "-y", "-v", "error", *a], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])


def colour_video(path, colour, secs=5, freq=440):
    ff("-f", "lavfi", "-i", f"color=c={colour}:s=640x360:r=30:d={secs}", "-f", "lavfi", "-i",
       f"sine=frequency={freq}:duration={secs}:sample_rate=44100", "-shortest", "-c:v", "libx264", "-preset", "veryfast",
       "-pix_fmt", "yuv420p", "-c:a", "aac", str(path))
    return str(path)


def png(path, colour, size="400x400"):
    ff("-f", "lavfi", "-i", f"color=c={colour}:s={size}", "-frames:v", "1", str(path))
    return str(path)


def pixels(path):
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGB")).astype(float)


def px(img, fx, fy):
    h, w = img.shape[:2]
    return img[int(fy * (h - 1)), int(fx * (w - 1))]


def near(a, b, tol=28):
    return float(np.max(np.abs(np.asarray(a, float) - np.asarray(b, float)))) <= tol


def frame(P, t, name, width=320):
    return pixels(av.frame_at(P, t, str(TMP / f"{name}.png"), width=width))


RED, BLUE, GREEN, WHITE = (255, 0, 0), (0, 0, 255), (0, 128, 0), (255, 255, 255)

print("\n1. Two clips on one track, then a dissolve between them (Kdenlive's mix)")
red = colour_video(TMP / "red.mp4", "red", 5, 440)
blue = colour_video(TMP / "blue.mp4", "blue", 5, 660)
P = ar.new_project("ਵੀਡੀਓ ਪਰਖ", 120)
v1 = ar.new_track(P, "video", "V1")
a = ar.add_file_clip(P, v1, red, 0.0)
a["length"] = 3.0
b = ar.add_file_clip(P, v1, blue, 3.0)
b["offset"], b["length"] = 1.0, 3.0
f1, f2 = frame(P, 1.0, "a1"), frame(P, 4.5, "a2")
check(near(px(f1, .5, .5), RED) and near(px(f2, .5, .5), BLUE), f"red at 1.0 s, blue at 4.5 s: {px(f1, .5, .5)} / {px(f2, .5, .5)}")
check(near(px(f1, .02, .02), RED), "640×360 on a 16:9 canvas fills it (no bars)")
d = av.make_transition(P, b["id"], 1.0)
check(abs(d - 1.0) < 1e-6 and abs(ar.clip_end(a) - 3.5) < 1e-6 and abs(b["start"] - 2.5) < 1e-6 and abs(b["offset"] - 0.5) < 1e-6,
      f"1 s mix: half after the cut from the red file, half before from the blue file — the cut stays at 3.0 s "
      f"(red ends {ar.clip_end(a)}, blue starts {b['start']}, offset {b['offset']})")
tr_list = av.transitions(P)
check(len(tr_list) == 1 and abs(tr_list[0]["length"] - 1.0) < 1e-6, "transitions() reports one 1 s dissolve")
m = px(frame(P, 3.0, "mix"), .5, .5)
check(near(m, (128, 0, 128), 34), f"in the middle of the dissolve the picture is half red, half blue: {m}")
check(near(px(frame(P, 2.4, "pre"), .5, .5), RED) and near(px(frame(P, 3.6, "post"), .5, .5), BLUE),
      "before the dissolve red, after it blue")
mix = ar.render(P, str(TMP / "mix.wav"), 2.9, 3.1)
import soundfile as sf  # noqa: E402
y, sr = sf.read(str(TMP / "mix.wav"))
sp = np.abs(np.fft.rfft(y[:, 0] * np.hanning(len(y))))
fr = np.fft.rfftfreq(len(y), 1 / sr)
e440, e660 = sp[(fr > 430) & (fr < 450)].max(), sp[(fr > 650) & (fr < 670)].max()
check(e440 > 0.2 * e660 and e660 > 0.2 * e440, f"the sound crossfades too: both tones heard at the cut (440 Hz {e440:.0f}, 660 Hz {e660:.0f})")
try:
    av.make_transition(P, a["id"])
    check(False, "a clip with nothing before it is refused")
except ValueError:
    check(True, "a clip with nothing before it is refused")

print("\n2. Layers: an upper track is drawn over the lower one")
v2 = ar.new_track(P, "video", "V2")
P["tracks"].remove(v2)
P["tracks"].insert(0, v2)                       # higher in the list = on top
g = av.add_image_clip(P, v2, png(TMP / "green.png", "green"), 0.0, 6.0, ken_burns=False)
av.set_layout(g, "pip_tr")
f = frame(P, 1.0, "pip")
check(near(px(f, .8, .2), GREEN) and near(px(f, .5, .6), RED), f"picture-in-picture top right is green, the rest red: {px(f, .8, .2)} / {px(f, .5, .6)}")
check(av.layers(P)[0][0] is v1 and av.layers(P)[-1][0] is v2, "drawing order: bottom track first")
av.set_layout(g, "full", fit="fill", opacity=0.5)
g["file"] = png(TMP / "white.png", "white")
f = frame(P, 1.0, "op")
check(near(px(f, .5, .5), (255, 128, 128), 30), f"white at 50 % over red = pink: {px(f, .5, .5)}")
g["mute"] = True
check(near(px(frame(P, 1.0, "muted"), .5, .5), RED), "a muted picture clip is not drawn")
g["mute"] = False
v2["mute"] = True
check(near(px(frame(P, 1.0, "tmute"), .5, .5), RED), "a muted video track is not drawn")
v2["mute"] = False
av.set_layout(g, "left", fit="fit", opacity=1.0)
g["file"] = png(TMP / "tall.png", "white", "200x800")
f = frame(P, 1.0, "fit")
check(near(px(f, .25, .5), WHITE) and near(px(f, .02, .5), RED) and near(px(f, .75, .5), RED),
      "fit: a tall picture in the left half keeps its shape, with the layer below showing beside it")
g["mute"] = True

print("\n3. Fades, photos with a slow zoom, titles, captions")
a["fade_in"] = 1.0
c05 = px(frame(P, 0.5, "fade"), .5, .5)
check(near(c05, (128, 0, 0), 30), f"fade-in 1 s from black: half way the red is half bright {c05}")
a["fade_in"] = 0.0
v3 = ar.new_track(P, "video", "V3 photo")
P["tracks"].remove(v3)
P["tracks"].insert(0, v3)
ff("-f", "lavfi", "-i", "color=c=white:s=1920x1080", "-vf", "drawbox=x=860:y=440:w=200:h=200:color=black:t=fill",
   "-frames:v", "1", str(TMP / "square.png"))
kb = av.add_image_clip(P, v3, str(TMP / "square.png"), 0.0, 5.0, ken_burns=True)


def square_w(img):
    row = img[img.shape[0] // 2]
    dark = np.where(row.mean(1) < 100)[0]
    return (dark.max() - dark.min() + 1) if len(dark) else 0


w0, w1 = square_w(frame(P, 0.0, "kb0", 960)), square_w(frame(P, 4.95, "kb1", 960))
check(w0 > 0 and 1.08 < w1 / w0 < 1.16, f"slow zoom on a photo: the square grows {w0} → {w1} px (×{w1 / max(1, w0):.3f}, aim ×1.12)")
wm = square_w(frame(P, 2.5, "kbm", 960))
check(w0 < wm < w1, f"half way it is in between ({wm} px) — a preview in the middle starts the zoom at the right place")
kb["mute"] = True
t = av.add_title_clip(P, v3, "ਸ੍ਰੀ ਹਰਿਮੰਦਰ ਸਾਹਿਬ", 0.0, 4.0, valign="bottom")
t["fade_in"] = t["fade_out"] = 0.0
f = frame(P, 1.0, "title", 640)
low = f[int(f.shape[0] * .75):, :, :]
bright = (low.min(2) > 200).mean()
check(bright > 0.003 and near(px(f, .5, .3), RED), f"title: white Gurmukhi letters in the lower part ({bright * 100:.1f} % of it), the picture above untouched")
av.edit_title(t, text="ਨਵਾਂ", valign="top")
f = frame(P, 1.0, "title2", 640)
check((f[: int(f.shape[0] * .25)].min(2) > 200).mean() > 0.001 and t["name"] == "ਨਵਾਂ", "a title edited: new text, now at the top")
t["mute"] = True
srt = TMP / "cc.srt"
srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖ਼ਾਲਸਾ\n\n", encoding="utf-8")
check(av.set_captions(P, str(srt)) == 1, "captions: an .srt with one line")
on, off = frame(P, 1.5, "cc_on", 640), frame(P, 2.5, "cc_off", 640)
lo_on = (on[int(on.shape[0] * .8):].min(2) > 200).mean()
lo_off = (off[int(off.shape[0] * .8):].min(2) > 200).mean()
check(lo_on > 0.002 and lo_off < 0.0005, f"the caption shows from 1 to 2 s only ({lo_on * 100:.2f} % → {lo_off * 100:.2f} %)")
av.set_captions(P, None)
check(P["video"]["captions"] is None, "captions off")

print("\n4. Sound: photos and titles add none")
t["mute"] = False
kb["mute"] = False
y2 = ar.render(P, str(TMP / "mix2.wav"), 0.5, 1.5)
y2, _ = sf.read(str(TMP / "mix2.wav"))
sp2 = np.abs(np.fft.rfft(y2[:, 0] * np.hanning(len(y2))))
fr2 = np.fft.rfftfreq(len(y2), 1 / sr)
check(sp2[(fr2 > 430) & (fr2 < 450)].max() > 50, "the red video's own sound plays under a photo and a title on other tracks")
v1b = ar.new_track(P, "video", "same track")
vv = ar.add_file_clip(P, v1b, red, 0.0)
vv["length"] = 3.0
av.add_image_clip(P, v1b, str(TMP / "green.png"), 1.0, 1.0)
y3 = ar.render_track_clips(P, v1b, int(sr * 3), sr)
check(np.abs(y3[int(1.4 * sr):int(1.6 * sr)]).max() > 0.05, "a photo on the same track covers the picture, not the sound")
P["tracks"].remove(v1b)

print("\n5. Export = preview; Shorts canvas; save / open")
kb["mute"] = True
t["mute"] = True
g["mute"] = True
out = str(TMP / "film.mp4")
r = av.export(P, out)
pr = subprocess.run([ar.FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,width,height", "-show_entries", "format=duration",
                     "-of", "default=nw=1", out], capture_output=True, text=True).stdout
dur = float([x for x in pr.split() if x.startswith("duration=")][0].split("=")[1])
check("codec_type=video" in pr and "codec_type=audio" in pr and "width=1920" in pr and abs(dur - 6.0) < 0.15,
      f"MP4: 1920×1080 picture + sound, {dur:.2f} s ({r['layers']} picture clips)")
ff("-ss", "3.0", "-i", out, "-frames:v", "1", "-vf", "scale=320:-2", str(TMP / "exp3.png"))
e, pv = pixels(TMP / "exp3.png"), frame(P, 3.0, "prev3")
check(e.shape == pv.shape and np.abs(e - pv).mean() < 6, f"the exported frame at 3.0 s matches the preview (mean difference {np.abs(e - pv).mean():.1f} / 255)")
av.set_aspect(P, "9:16")
f = frame(P, 1.0, "short", 270)
check(f.shape[0] > f.shape[1] * 1.7, f"9:16 canvas for Shorts / Reels: preview {f.shape[1]}×{f.shape[0]}")
check(near(px(f, .5, .02), (0, 0, 0)) and near(px(f, .5, .5), RED), "a 16:9 video on a 9:16 canvas fits with black above and below")
path = ar.save(P, str(TMP / "proj" / "song.amritsong"))
Q, missing = ar.load(path)
kinds = sorted(c["type"] for tr in Q["tracks"] for c in tr["clips"])
check(Q["video"]["aspect"] == "9:16" and "title" in kinds and "image" in kinds and not missing,
      "save / open keeps the canvas, photos and titles")
os.remove(str(TMP / "tall.png"))
Q2, missing2 = ar.load(path)
gq = next(c for tr in Q2["tracks"] for c in tr["clips"] if c["type"] == "image" and c["file"].endswith("tall.png"))
gq["mute"] = False
check(len(missing2) >= 1 and av.frame_at(Q2, 1.0, str(TMP / "miss.png"), 200), "a missing photo is reported and skipped, the rest still draws")
check(ar.video_clips(Q) and ar.export_video.__doc__ and "arrange_video" in ar.export_video.__doc__, "Arrange's 🎬 export now uses this engine")

print("\n6. The screen (🎚 Arrange)")
os.environ["AMRIT_ARRANGE_HOME"] = str(TMP / "home")
os.environ.setdefault("AMRIT_STATE", str(TMP / "state"))
from PySide6.QtWidgets import QApplication, QMessageBox   # noqa: E402
app = QApplication.instance() or QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
import arrange_panel as ap   # noqa: E402


def pump(n=5):
    for _ in range(n):
        app.processEvents()


def wait_for(cond, timeout=60):
    t1 = time.time()
    while not cond() and time.time() - t1 < timeout:
        app.processEvents()
        time.sleep(0.02)
    pump()


pnl = ap.ArrangePanel()
pnl.resize(1500, 800)
pnl.show()
pump()
red2 = colour_video(TMP / "red2.mp4", "red", 5, 440)
blue2 = colour_video(TMP / "blue2.mp4", "blue", 5, 660)
made = pnl.drop_files([red2], None, 0.0)
vt = av.video_tracks(pnl.project)
check(len(vt) == 1 and made[0]["type"] == "video", "a dropped video gets a 🎬 track")
ph = [png(TMP / f"ph{i}.png", c) for i, c in enumerate(("white", "yellow"))]
made2 = pnl.drop_files(ph, vt[0]["id"], 5.0)
check([c["type"] for c in made2] == ["image", "image"] and abs(made2[1]["start"] - 10.0) < 1e-6,
      "two photos dropped on the video track: image clips, one after another (5 s each)")
pnl.playhead = 1.0
tc = pnl.add_title({"text": "ਪਰਖ ਸਿਰਲੇਖ", "valign": "middle", "length": 3.0})
check(tc is not None and tc["type"] == "title" and abs(tc["start"] - 1.0) < 1e-6, "🅣 a title at the playhead")
check(pnl.project["tracks"][0].get("titles") and tc in pnl.project["tracks"][0]["clips"],
      "titles get their own track at the top (over every picture)")
check(tc["id"] not in av.overlaps(pnl.project), "a title never dissolves (it fades by itself)")
pnl.edit_title(tc["id"], {"text": "ਬਦਲਿਆ ਸਿਰਲੇਖ", "length": 2.0})
check(tc["text"] == "ਬਦਲਿਆ ਸਿਰਲੇਖ" and abs(tc["length"] - 2.0) < 1e-6, "the title edited (text, length)")
mb = pnl.drop_files([blue2], vt[0]["id"], 15.0)[0]
mb["offset"] = 1.0
mb["length"] = 3.0
img2 = made2[1]
d = pnl.dissolve(mb["id"], 1.0)
check(abs(d - 1.0) < 1e-6 and len(av.transitions(pnl.project)) >= 1, "⟿ dissolve from the menu: 1 s between the photo and the video")
pnl.clip_layout(made2[0]["id"], layout="pip_br", opacity=0.75)
check(made2[0]["layout"] == "pip_br" and abs(made2[0]["opacity"] - 0.75) < 1e-6, "📐 place and ◐ opacity from the menu")
pnl.toggle_zoom(made2[0]["id"])
check(made2[0]["ken_burns"] is False, "↗ slow zoom switched off")
pnl.aspect.setCurrentIndex(pnl.aspect.findData("9:16"))
check(pnl.project["video"]["aspect"] == "9:16", "the canvas box sets 9:16")
pnl.undo()
check(pnl.project["video"]["aspect"] == "16:9" and pnl.aspect.currentData() == "16:9", "undo brings 16:9 back, and the box follows")
pnl.set_playhead(2.0)
wait_for(lambda: getattr(pnl, "preview_time", None) == 2.0 and not pnl._pv_busy, 60)
pm = pnl.preview.pixmap()
check(pnl.preview.isVisible() and pm is not None and not pm.isNull() and pm.width() > 100,
      f"the picture at the playhead is shown ({pm.width() if pm else 0}×{pm.height() if pm else 0})")
img = pm.toImage()
col = img.pixelColor(img.width() // 2, img.height() // 4)
check(col.red() > 200 and col.blue() < 60, f"…and it is the red video at 2.0 s ({col.red()}, {col.green()}, {col.blue()})")
check(pnl.set_captions(str(srt)) == 1 and pnl.project["video"]["captions"], "💬 captions from an .srt")
pnl.video_to(str(TMP / "home" / "film.mp4"))
wait_for(lambda: not getattr(pnl, "_jobs", None), 180)
pr = subprocess.run([ar.FFPROBE, "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(TMP / "home" / "film.mp4")],
                    capture_output=True, text=True).stdout.split()
check(sorted(pr) == ["audio", "video"], "🎬 export from the screen: MP4 with picture and sound")
try:
    ar.move_clip(pnl.project, tc["id"], 0.0, to_track=ar.new_track(pnl.project, "audio")["id"])
    check(False, "a title cannot be moved to an audio track")
except ValueError:
    check(True, "a title cannot be moved to an audio track")
pnl.shutdown() if hasattr(pnl, "shutdown") else None

print(f"\n{ok}/{ok + bad} ਠੀਕ · {time.time() - T0:.0f}s")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if bad else 0)
