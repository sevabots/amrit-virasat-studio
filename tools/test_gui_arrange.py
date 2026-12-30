# -*- coding: utf-8 -*-
"""
test_gui_arrange.py — the 🎚 Arrange screen used like a person would (2026-11-18)

Files dropped on the timeline, clips dragged with the mouse (move, trim, fade, to another track), the ruler's
loop range, automation points, the note editor (notes drawn with the mouse), mute/solo/volume in the track
header, play, render, stems, video, save / open, undo / redo, the drop router, and the tab in the real window.
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import os
import sys
import json
import time
import shutil
import tempfile
import subprocess
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="gui_arrange_"))
os.environ["AMRIT_ARRANGE_HOME"] = str(TMP / "home")
os.environ.setdefault("AMRIT_STATE", str(TMP / "state"))
SHOTS = Path(os.environ["AMRIT_SHOTS"]) if os.environ.get("AMRIT_SHOTS") else None

import numpy as np                      # noqa: E402
import soundfile as sf                  # noqa: E402
from PySide6.QtCore import Qt, QPointF, QEvent, QTimer   # noqa: E402
from PySide6.QtGui import QMouseEvent   # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QDialog   # noqa: E402

app = QApplication.instance() or QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Discard)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

import arrange as ar                    # noqa: E402
import arrange_panel as ap              # noqa: E402

OK, BAD = [], []
SR = ar.SR


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def pump(n=5):
    for _ in range(n):
        app.processEvents()


def wait(panel, timeout=60):
    t0 = time.time()
    while getattr(panel, "_jobs", None) and time.time() - t0 < timeout:
        app.processEvents()
        time.sleep(0.02)
    pump()


def mouse(w, kind, pos, button=Qt.LeftButton, mods=Qt.NoModifier):
    t = {"press": QEvent.MouseButtonPress, "move": QEvent.MouseMove, "release": QEvent.MouseButtonRelease,
         "double": QEvent.MouseButtonDblClick}[kind]
    btns = Qt.NoButton if kind == "release" else button
    ev = QMouseEvent(t, QPointF(pos), QPointF(w.mapToGlobal(QPointF(pos).toPoint())), button, btns, mods)
    QApplication.sendEvent(w, ev)
    pump(1)


def drag(w, a, b, steps=6, mods=Qt.NoModifier, button=Qt.LeftButton):
    mouse(w, "press", a, button, mods)
    for i in range(1, steps + 1):
        mouse(w, "move", QPointF(a.x() + (b.x() - a.x()) * i / steps, a.y() + (b.y() - a.y()) * i / steps), button, mods)
    mouse(w, "release", b, button, mods)


def shot(w, name):
    if SHOTS:
        pump(3)
        SHOTS.mkdir(parents=True, exist_ok=True)
        w.grab().save(str(SHOTS / f"{name}.png"))


def tone(name, f, secs, amp=0.4):
    t = np.arange(int(secs * SR)) / SR
    p = TMP / name
    sf.write(str(p), (amp * np.sin(2 * np.pi * f * t)).astype(np.float32), SR)
    return str(p)


t0 = time.time()
voice = tone("ਬੋਲ.wav", 220, 4.0)
music = tone("ਸੰਗੀਤ.wav", 440, 6.0, 0.25)
p = ap.ArrangePanel()
p.resize(1200, 640)
p.show()
pump()
tl = p.tl

print("\n1. Empty screen and dropping files")
check(p.empty.isVisible() and not p.project["tracks"] and "ਖਿੱਚ ਕੇ ਛੱਡੋ" in p.empty.text(), "an empty song says what to do")
made = p.drop_files([voice, music], None, 0.0)
check(len(made) == 2 and [t["name"] for t in p.project["tracks"]] == ["ਬੋਲ", "ਸੰਗੀਤ"] and len(p.headers) == 2 and not p.empty.isVisible(),
      "two files dropped on empty space → two tracks named after the files")
check(p.history.can_undo() and "●" in p.info.text(), "the drop is one undo step and the song is marked unsaved")
tv, tm = p.project["tracks"]
cv, cm = tv["clips"][0], tm["clips"][0]

print("\n2. Clips with the mouse")
p.grid_c.setCurrentIndex(p.grid_c.findData("beat"))
spb = 60 / p.project["bpm"]
r = tl.clip_rect(0, cv)
drag(tl, QPointF(r.center().x(), r.center().y()), QPointF(r.center().x() + 2.0 * tl.pps, r.center().y()))
check(abs(cv["start"] - round(2.0 / spb) * spb) < 1e-6, f"drag the voice clip right ~2 s → it snaps to a beat at {cv['start']:.3f} s")
r = tl.clip_rect(0, cv)
drag(tl, QPointF(r.left() + 2, r.center().y()), QPointF(r.left() + 2 + 1.0 * tl.pps, r.center().y()))
check(cv["offset"] > 0.5 and abs(ar.clip_end(cv) - (cv["start"] + cv["length"])) < 1e-9 and cv["length"] < 4.0,
      f"drag the left edge → trimmed: starts {cv['offset']:.2f} s into the file")
r = tl.clip_rect(0, cv)
drag(tl, QPointF(r.left() + 3, r.top() + 4), QPointF(r.left() + 3 + 0.5 * tl.pps, r.top() + 4))
check(0.3 < cv["fade_in"] < 0.7, f"drag the top-left corner → fade-in {cv['fade_in']:.2f} s")
r = tl.clip_rect(1, cm)
drag(tl, QPointF(r.right() - 3, r.top() + 4), QPointF(r.right() - 3 - 1.0 * tl.pps, r.top() + 4))
check(0.7 < cm["fade_out"] < 1.3, f"drag the top-right corner → fade-out {cm['fade_out']:.2f} s")
n_undo = p.history.i
r = tl.clip_rect(1, cm)
drag(tl, QPointF(r.center().x(), r.center().y()), QPointF(r.center().x(), r.center().y() - ap.LANE_H))
check(cm in tv["clips"] and cm not in tm["clips"] and p.history.i == n_undo + 1, "drag a clip up onto the other track → it moves there (one undo step)")
p.undo()
tv, tm = p.project["tracks"]
check(len(tv["clips"]) == 1 and len(tm["clips"]) == 1, "↶ undo puts it back on its own track")
cv, cm = tv["clips"][0], tm["clips"][0]

print("\n3. Split, duplicate, delete, playhead, loop")
tl.sel = cm["id"]
p.set_playhead(2.0)
p.split_selected()
check(len(tm["clips"]) == 2 and abs(sorted(c["start"] for c in tm["clips"])[1] - 2.0) < 1e-6, "S at the playhead splits the selected clip")
p.duplicate_selected()
check(len(tm["clips"]) == 3, "Ctrl+D duplicates it")
p.delete_selected()
check(len(tm["clips"]) == 2, "Delete removes it")
mouse(tl, "press", QPointF(tl.t_to_x(3.0), 10))
mouse(tl, "release", QPointF(tl.t_to_x(3.0), 10))
check(abs(p.playhead - 3.0) < 0.05 and p.time_l.text().startswith("0:03"), "click on the ruler moves the playhead")
drag(tl, QPointF(tl.t_to_x(1.0), 10), QPointF(tl.t_to_x(3.0), 10), mods=Qt.ShiftModifier)
lp = p.project["loop"]
check(lp and abs(lp[0] - 1.0) < 0.3 and abs(lp[1] - 3.0) < 0.3, f"Shift+drag on the ruler sets the loop range {lp}")

print("\n4. Track header: mute, solo, volume, settings")
h = p.headers[tm["id"]]
h.m.click()
check(tm["mute"] and ar.audible(p.project) == {tv["id"]}, "M mutes the music track")
h.m.click()
p.headers[tv["id"]].s.click()
check(tv["solo"] and ar.audible(p.project) == {tv["id"]}, "S solos the voice track")
p.headers[tv["id"]].s.click()
h.vol.setValue(-120)
h.vol.sliderReleased.emit()
check(abs(tm["volume_db"] + 12.0) < 1e-6 and h.vlab.text() == "-12.0", "volume slider → −12 dB")
h.name.setText("ਪਿੱਛੇ ਸੰਗੀਤ")
h.name.editingFinished.emit()
check(tm["name"] == "ਪਿੱਛੇ ਸੰਗੀਤ", "rename the track in its header")


def accept_settings():
    for w in app.topLevelWidgets():
        if isinstance(w, ap.TrackSettings) and w.isVisible():
            w.duck.setCurrentIndex(w.duck.findData(tv["id"]))
            w.rev.setValue(30)
            w.low.setValue(100)
            w.accept()
            return
    QTimer.singleShot(50, accept_settings)


QTimer.singleShot(50, accept_settings)
p.track_settings(tm["id"])
check(tm["duck"]["under"] == tv["id"] and abs(tm["reverb"] - 0.3) < 1e-6 and tm["low_cut"] == 100.0,
      "⚙ settings: 🦆 duck under the voice, reverb 30 %, low cut 100 Hz")

print("\n5. Automation with the mouse")
p.select_track(tv["id"])
p.auto_b.setChecked(True)
y0 = ap.RULER_H
for t_, dbv in ((0.5, 0.0), (2.5, -20.0)):
    pos = QPointF(tl.t_to_x(t_), tl._db_y(y0, dbv))
    mouse(tl, "press", pos)
    mouse(tl, "release", pos)
pts = sorted(tv["automation"]["volume"])
check(len(pts) == 2 and abs(pts[0][1]) < 1.5 and abs(pts[1][1] + 20) < 1.5, f"two clicks → two automation points {pts}")
pos = QPointF(tl.t_to_x(pts[1][0]), tl._db_y(y0, pts[1][1]))
mouse(tl, "press", pos, Qt.RightButton)
mouse(tl, "release", pos, Qt.RightButton)
check(len(tv["automation"]["volume"]) == 1, "right-click on a point removes it")
p.auto_b.setChecked(False)

print("\n6. 🎹 Notes")
p.add_track("notes")
tn = p.project["tracks"][-1]
lane_y = ap.RULER_H + 2 * ap.LANE_H + ap.LANE_H / 2
seen = {}


def draw_notes():
    for w in app.topLevelWidgets():
        if isinstance(w, ap.NoteEditor) and w.isVisible():
            g = w.view
            for k, pitch in enumerate((60, 62, 64, 67)):
                pos = QPointF(g.b_to_x(k) + 4, g.p_to_y(pitch) + g.ROW / 2)
                mouse(g, "press", pos)
                mouse(g, "release", pos)
            pos = QPointF(g.b_to_x(3) + 4, g.p_to_y(67) + g.ROW / 2)
            mouse(g, "press", pos, Qt.RightButton)
            w.inst.setCurrentIndex(w.inst.findData("bansuri"))
            seen["n"] = len(g.notes)
            seen["label"] = ar.note_name(60, 60)
            w.accept()
            return
    QTimer.singleShot(50, draw_notes)


QTimer.singleShot(80, draw_notes)
mouse(tl, "double", QPointF(tl.t_to_x(0.2), lane_y))
nc = tn["clips"][0] if tn["clips"] else None
check(nc is not None and nc["type"] == "notes" and abs(nc["start"]) < 1e-6, "double-click on an empty notes lane makes a 4-bar notes clip and opens the editor")
check(nc is not None and [n["pitch"] for n in nc["notes"]] == [60, 62, 64] and tn["instrument"] == "bansuri" and seen.get("n") == 3,
      "in the editor: 4 clicks = 4 notes, right-click removed one → ਸ ਰੇ ਗ, instrument bansuri")
yN = ar.mix(dict(p.project, tracks=[tn]), 0, 3.0)
check(np.max(np.abs(yN)) > 0.05, "the notes sound in the mix")

print("\n7. Play, render, stems, video")
p.loop_b.setChecked(False)
p.set_playhead(0.0)
p.play()
wait(p)
check(p._playing and p.play_b.text() == "⏸" and p._play_file and Path(p._play_file).exists(), "▶ mixes from the playhead and plays")
p.toggle_play()
check(not p._playing and p.play_b.text() == "▶", "Space / ⏸ pauses")
out = str(TMP / "home" / "mix.wav")
p.render_to(out)
wait(p)
y, sr = sf.read(out)
check(Path(out).exists() and sr == SR and abs(len(y) / SR - ar.project_length(p.project)) < 0.05 and "✅" in p.status.text(),
      f"🎚 render: {len(y) / SR:.2f} s WAV — {p.status.text()[:60]}")
p.stems_to(str(TMP / "home" / "stems"))
wait(p)
check(len(list((TMP / "home" / "stems").glob("*.wav"))) == 3, "🎛 stems: one file per track (3)")
vid = TMP / "v.mp4"
rr = subprocess.run([ar.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=2",
                     "-f", "lavfi", "-i", "sine=frequency=300:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                     "-shortest", str(vid)], capture_output=True)
if rr.returncode == 0:
    made = p.drop_files([str(vid)], None, 0.0)
    vt = p.project["tracks"][-1]
    check(vt["kind"] == "video" and made and made[0]["type"] == "video", "a dropped video file gets its own 🎬 video track")
    p.video_to(str(TMP / "home" / "film.mp4"))
    wait(p, 120)
    pr = subprocess.run([ar.FFPROBE, "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(TMP / "home" / "film.mp4")],
                        capture_output=True, text=True)
    check(sorted(pr.stdout.split()) == ["audio", "video"], "🎬 export: an MP4 with the picture and the whole mix")
shot(p, "arrange_main")

print("\n8. Save, open, undo across files")
saved = p.save_project(str(TMP / "home" / "ਮੇਰਾ ਗੀਤ"))
check(saved.endswith(".amritsong") and "●" not in p.info.text() and "ਮੇਰਾ ਗੀਤ" in p.info.text(), "💾 saved; the unsaved mark is gone")
before = json.dumps([[c["start"], c["length"]] for t in p.project["tracks"] for c in t["clips"]])
p.new_project()
check(not p.project["tracks"] and p.empty.isVisible(), "🆕 a new empty song")
missing = p.open_project(saved)
after = json.dumps([[c["start"], c["length"]] for t in p.project["tracks"] for c in t["clips"]])
check(missing == [] and before == after and len(p.headers) == len(p.project["tracks"]), "📂 opened again: every clip in its place")
os.rename(music, music + ".gone")
missing = p.open_project(saved)
check(missing and all(m == str(Path(music).resolve()) for m in missing) and "⚠️" in p.status.text()
      and sum(len(t["clips"]) for t in p.project["tracks"]) == len(json.loads(after)),
      f"a missing file is reported on opening ({len(missing)} clips use it); every clip is kept, drawn red")
os.rename(music + ".gone", music)
p.open_project(saved)
n = len(p.project["tracks"])
p.add_track("audio")
p.undo()
check(len(p.project["tracks"]) == n and len(p.headers) == n, "undo of 'new track' removes its header too")
p.redo()
check(len(p.project["tracks"]) == n + 1, "redo")

print("\n9. Drop router and the real window")
acts = p.drop_actions([voice], "", "")
check(len(acts) == 1 and "ਅਰੇਂਜ" in acts[0].label, "the drop router offers '🎚 put on the Arrange timeline'")
nt = len(p.project["tracks"])
msg = acts[0].run()
check(len(p.project["tracks"]) == nt + 1 and "clip" in msg, "…and running it adds the file as a track")
check(p.drop_actions([str(TMP / "x.pdf")], "", "") == [], "a PDF is not offered to Arrange")
p.shutdown()
p.deleteLater()
pump()
try:
    import main_v5
    w = main_v5.AmritStudio()
    w.resize(1400, 900)
    w.show()
    pump(10)
    tabs = w.main_tabs
    titles = [tabs.tabText(i) for i in range(tabs.count())]
    check(main_v5.ARRANGE_TITLE in titles and w.arrange_panel is not None, f"the real Studio window has the tab '{main_v5.ARRANGE_TITLE}'")
    cats = dict((k, v) for k, _, v in main_v5.WORKSPACE_CATEGORIES)
    check(main_v5.ARRANGE_TITLE in (cats.get("beat") or []), "…in the 🎚 / Piano Roll workspace group")
    w.close()
    pump(5)
except Exception as e:
    import traceback
    traceback.print_exc()
    check(False, f"the real Studio window opens with the Arrange tab ({e})")

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
for b in BAD:
    print("   ❌", b)
shutil.rmtree(TMP, ignore_errors=True)
os._exit(1 if BAD else 0)
