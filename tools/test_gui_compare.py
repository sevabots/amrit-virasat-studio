# -*- coding: utf-8 -*-
"""
test_gui_compare.py — the screens built from the competitor comparison, used like a person would
(offscreen, made-up recordings, nothing written to your libraries or your tour settings):

  🏠 Home in the real Studio window: opens first, every card opens its tab + sub-tab, the drop box
     lists what every tool can do, 🧭 tour steps light up the right parts and are remembered
  🎙 Voice Rescue: 🔍 Check → findings → ✅ Apply suggestion → ⏱ 30 s preview
  🎧 Song Tools practice: song parts → pick a part → slower + lower key → practice file plays
  ✂️ Edit by text: ♻️ retakes, ✏️ fix a word (button, F2, everywhere, undo), 🎬 .otio/.edl export

    .venv/bin/python tools/test_gui_compare.py [screenshot_dir]
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import contextlib
import io
import json
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
sys.path.insert(0, str(_R / "tools"))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
TMP = Path(tempfile.mkdtemp(prefix="cmpgui_"))
os.environ["AMRIT_STATE"] = str(TMP / "state")          # ਸੈਰ ਦੀ ਯਾਦ ਤੁਹਾਡੀ ਅਸਲ ਥਾਂ ਨਹੀਂ ਲਿਖੀ ਜਾਂਦੀ
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None

from PySide6.QtCore import QEvent, Qt                         # noqa: E402
from PySide6.QtGui import QKeyEvent                           # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox, QPushButton, QTabWidget  # noqa: E402

ERRORS = []


def _hook(t, v, tb):
    msg = "".join(traceback.format_exception(t, v, tb))[-1500:]
    ERRORS.append(msg)
    print("💥", msg, flush=True)


sys.excepthook = _hook
app = QApplication.instance() or QApplication([])
for _n in ("information", "warning", "critical"):
    setattr(QMessageBox, _n, staticmethod(lambda *a, **k: QMessageBox.Ok))
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(TMP / "saved.bin"), ""))

import numpy as np                 # noqa: E402
import soundfile as sf             # noqa: E402
import fake_song as fs             # noqa: E402
import lyrics_sync as ls           # noqa: E402
import practice as prc             # noqa: E402
import media_lab as ml             # noqa: E402
import text_edit as te             # noqa: E402
import tour                        # noqa: E402
import ui_kit                      # noqa: E402
import voice_rescue as vr          # noqa: E402

import raag_library as _rl      # noqa: E402
_rl.LIB_DIR = TMP / "raag_lib"                  # ਤੁਹਾਡੀ ਅਸਲ ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ ਨੂੰ ਹੱਥ ਨਹੀਂ ਲੱਗਦਾ
vr.LIB = TMP / "voice_rescue"
import spatial as spx           # noqa: E402
spx.LIB = TMP / "share_packs"                   # ਘੇਰੇ ਵਾਲੇ ਰੂਪ ਵੀ ਤੁਹਾਡੀ ਅਸਲ ਥਾਂ ਨਹੀਂ ਲਿਖੇ ਜਾਂਦੇ
prc.OUT_DIR = te.OUT_DIR = ls.OUT_DIR = TMP / "out"
prc.CACHE = TMP / "cache" / "practice"
ls.CACHE = TMP / "cache"
te.DOCS = TMP / "cache" / "text_edits"
ui_kit.open_path = lambda p: None
ui_kit.reveal = lambda p: None
OK, BAD = [], []
SR = 44100


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def pump(n=5):
    for _ in range(n):
        app.processEvents()


def wait(panel, timeout=240):
    t0 = time.time()
    while getattr(panel, "_jobs", None) and time.time() - t0 < timeout:
        app.processEvents()
        time.sleep(0.02)
    pump()


def playing_soon(player, secs=3.0):
    """The player needs a moment to open a new file — wait for it instead of guessing."""
    w0 = time.time()
    while not player.is_playing() and time.time() - w0 < secs:
        pump(1)
        time.sleep(0.02)
    return player.is_playing()


def shot(w, name):
    if SHOTS:
        pump(3)
        SHOTS.mkdir(parents=True, exist_ok=True)
        w.grab().save(str(SHOTS / f"{name}.png"))


def key(w, k):
    QApplication.sendEvent(w, QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier))
    pump(2)


t0 = time.time()

# ═══════════════════════════════════════════════════════════════════════════
print("\n🏠 1. ਮੁੱਖ ਪੰਨਾ — ਅਸਲ Studio ਵਿੰਡੋ ਵਿੱਚ")
with contextlib.redirect_stdout(io.StringIO()):
    import main_v5
    win = main_v5.AmritStudio()
    win.resize(1440, 900)
    win.show()
    pump(8)
tabs = win.main_tabs
home = win.home_panel
import home_panel as hp            # noqa: E402
check(tabs.tabText(tabs.currentIndex()) == hp.HOME_TITLE, f"Studio opens on Home ({tabs.tabText(tabs.currentIndex())})")
check(getattr(home, "_tour", None) is None and not tour.was_run("home"),
      "the tour does not start by itself in a test run (so it is never marked 'seen' for you)")
shot(win, "home")

bad_cards = []
for gname, color, cards in hp.GROUPS:
    for icon, title, sub, tab, subtab in cards:
        home.cards[title].click()
        pump(3)
        cur = tabs.tabText(tabs.currentIndex())
        ok = cur == tab
        if ok and subtab is not None:
            page = tabs.widget(tabs.currentIndex())
            tw = getattr(page, "tabs", None)
            tw = tw if isinstance(tw, QTabWidget) else next(iter(page.findChildren(QTabWidget)), None)
            if tw is not None:
                txt = tw.tabText(tw.currentIndex())
                ok = tw.currentIndex() == subtab if isinstance(subtab, int) else subtab.lower() in txt.lower()
        if not ok:
            bad_cards.append(f"{title}→{cur}")
        win._select_category("home")
        pump(2)
n_cards = sum(len(c) for *_, c in hp.GROUPS)
check(not bad_cards, f"all {n_cards} cards open the right tab and sub-tab" + (f" — wrong: {bad_cards}" if bad_cards else ""))
check(tabs.tabText(tabs.currentIndex()) == hp.HOME_TITLE, "🏠 pill brings you back to Home")

song = TMP / "song.wav"
VERSE = [("D", 4), ("A", 4), ("Bm", 4), ("G", 4)] * 2
CHORUS = [("C", 4), ("G", 4), ("Em", 4), ("C", 4)] * 2
y_song, _ = fs.song(VERSE + CHORUS + VERSE + CHORUS, bpm=120)
sf.write(str(song), y_song, 22050)
acts = home.drop_actions([str(song)], None, None)
labels = [a.label for a in acts]
check(len(acts) >= 4 and any("ਆਵਾਜ਼ ਬਚਾਓ" in l for l in labels) and any("ਰਿਆਜ਼" in l for l in labels),
      f"a dropped song → {len(acts)} things the tools can do (incl. voice rescue, practice)")
check(all(" → " in l for l in labels), "each choice says which tool does it")

print("\n🧭 2. ਸੈਰ (tour)")
tr = home.start_tour(force=True)
pump(3)
check(tr is not None and tr.isVisible() and tr.geometry() == win.rect(), "🧭 button starts the tour over the whole window")
check(tr.hole is None and tr.count_l.text() == f"1/{len(tr.steps)}", "step 1: welcome in the middle")
shot(win, "tour_1")
holes = []
for k in range(1, len(tr.steps)):
    tr.next()
    pump(2)
    holes.append((tr.steps[k].title, tr.hole, tr.bubble_rect()))
    if k == 1:
        shot(win, "tour_2_drop")
lit = [h for _, h, _ in holes if h is not None]
check(len(lit) == len(tr.steps) - 1, f"every later step lights a real part of the screen ({len(lit)}/{len(tr.steps) - 1})")
drop_r = holes[0][1]
dz = home.drop.mapTo(win, home.drop.rect().topLeft())
check(drop_r is not None and drop_r.contains(dz) and drop_r.width() >= home.drop.width(), "step 2 lights the drop box")
check(all(h is None or not h.intersects(b) for _, h, b in holes), "the speech bubble never covers what it talks about")
cats = [b for b in win.findChildren(QPushButton, "catBtn") if b.isVisible()]
last_hole = holes[-1][1]
check(cats and last_hole is not None and all(last_hole.contains(b.mapTo(win, b.rect().center())) for b in cats),
      f"last step lights all {len(cats)} top pills together")
check(tr.next_b.text().startswith("✓") and not tr.skip_b.isVisible(), "last step: 'Done' instead of Next/Skip")
shot(win, "tour_last")
tr.next()
pump(3)
check(not tr.isVisible() and tour.was_run("home"), "Done → closed and remembered (runs by itself only once)")
check(home.start_tour() is None, "it does not come back by itself after that")
tr2 = home.start_tour(force=True)
pump(2)
key(tr2, Qt.Key_Right)
check(tr2.i == 1, "→ key goes to the next step")
key(tr2, Qt.Key_Escape)
check(not [t for t in win.findChildren(tour.Tour) if t.isVisible()], "Esc closes the tour")
win.resize(1340, 820)
tr3 = home.start_tour(force=True)
tr3.next()
pump(2)
win.resize(1600, 1000)
pump(4)
check(tr3.geometry() == win.rect() and tr3.hole is not None, "window resized → the tour follows")
tr3.finish()
pump(2)

# ═══════════════════════════════════════════════════════════════════════════
print("\n🎙 3. ਆਵਾਜ਼ ਬਚਾਓ: 🔍 ਜਾਂਚ → ✅ ਸੁਝਾਅ → ⏱ ਨਮੂਨਾ")
from scipy.signal import butter, sosfiltfilt   # noqa: E402

rng = np.random.default_rng(0)
tt = np.arange(SR * 40) / SR
f0 = 220 * 2 ** (np.round(4 * np.sin(2 * np.pi * 0.15 * tt)) / 12)
ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * tt))) / SR
sung = sum((0.5 / h) * np.sin(h * ph) for h in range(1, 9))
env = np.convolve((np.sin(2 * np.pi * tt / 4.0) > -0.6).astype(float), np.ones(2000) / 2000, mode="same")
clean = 0.4 * sung * env + 0.03 * rng.standard_normal(len(tt)) * (np.sin(2 * np.pi * 3.1 * tt) > 0.7) * env
old = sosfiltfilt(butter(8, 4800, fs=SR, output="sos"), clean)              # ਟੇਪ ਵਾਂਗ ਪਤਲੀ
old = old + 0.02 * np.sin(2 * np.pi * 50 * tt) + 0.012 * np.sin(2 * np.pi * 150 * tt)   # ਹੰਮ
old = old + 0.01 * rng.standard_normal(len(tt))                                          # ਸ਼ੂਕ
for k in np.random.default_rng(2).integers(SR, len(tt) - SR, 60):                       # ਤਵੇ ਦੇ ਕਲਿੱਕ
    old[k:k + 2] += 0.9 * np.sign(np.random.default_rng(int(k)).standard_normal())
p_old = TMP / "old_tape.wav"
sf.write(str(p_old), old.astype(np.float32), SR)

import voice_rescue_panel as vrp   # noqa: E402
vp = vrp.VoiceRescuePanel()
vp.resize(1300, 700)
vp.show()
wait(vp)
check(not vp.check_b.isEnabled() and not vp.prev_b.isEnabled(), "Check and Preview wait for a recording")
vp._chosen(str(p_old))
check(vp.check_b.isEnabled() and vp.prev_b.isEnabled(), "recording chosen → Check and Preview ready")
check(vp.smart.isChecked() and vp._opts()["smart_noise"] and vp.noise.value() == 0 and vp.smart.toolTip(),
      "🧠 Smart noise is on from the start (measured, guarded); the manual extra amount is 0")
vp._apply_preset("tape")
tape_smart = vp.smart.isChecked()
vp._apply_preset("pure")
check(not tape_smart and vp.smart.isChecked() and vp.noise.value() == 0 and "🧠" in vp.status.text(),
      "presets: 📻 Tape keeps its own fixed amount (🧠 off, no double cleaning); 🎵 Pure = untouched voice + 🧠 only")
for k in ("hum", "clicks"):
    vp.cb[k].setChecked(False)
vp.noise.setValue(0)
vp.check_b.click()
wait(vp)
d = getattr(vp, "diag_data", None) or {}
check(vp.diag.isVisible() and vp.apply_b.isVisible() and d.get("preset") == "tape",
      f"🔍 findings shown, suggestion: {d.get('preset_name', '?')}")
sc = vp.left_scroll
vis = vp.apply_b.mapTo(sc.viewport(), vp.apply_b.rect().bottomLeft()).y() <= sc.viewport().height()
check(vis, "the findings scroll into view by themselves (not hidden below the fold)")
txt = vp.diag.text()
check("ਗੂੰਜ 50 Hz" in txt and "ਤਿੜਕ ਬਹੁਤ" in txt and "kHz" in txt,
      "findings name the 50 Hz hum, the many clicks and the cut-off highs")
vp.apply_b.click()
pump()
check(vp.cb["hum"].isChecked() and vp.cb["clicks"].isChecked() and vp.smart.isChecked() and vp.noise.value() == 0
      and vp._opts()["smart_noise"] is True,
      "✅ Apply suggestion ticks hum + clicks and leaves the noise amount to 🧠 (measured), no fixed extra")
check("ਖ਼ਾਲੀ ਥਾਵਾਂ" in txt or "ਸ਼ੋਰ" in txt, "the noise finding says in words what was measured")
shot(vp, "voice_rescue_check")
vp.engine.setCurrentIndex(vp.engine.findData("basic"))
check(vp.engine.findData("ensemble") >= 0 and vp.engine.itemData(vp.engine.findData("ensemble"), Qt.ToolTipRole),
      "🧬 ensemble is offered, with a tooltip that explains it")
vp.prev_b.click()
wait(vp, 400)
cur = getattr(vp, "cur", None) or {}
st = vp.status.text()
check("ਨਮੂਨਾ" in st and "⏱" in st, f"⏱ preview made: {st[:70]}…")
prev_dirs = list((vr.LIB / "_preview").glob("*"))
check(prev_dirs and not [x for x in vr.list_library() if "_preview" in x["dir"]],
      "the preview is kept apart from finished work")
shot(vp, "voice_rescue_preview")

print("   📚 ਕਤਾਰ (batch)")
bf = TMP / "purane_geet"
bf.mkdir()
sf.write(str(bf / "01_tape.wav"), old[:SR * 12].astype(np.float32), SR)
sf.write(str(bf / "02_clean.wav"), clean[:SR * 12].astype(np.float32), SR)
(bf / "notes.txt").write_text("x")
check(not vp.batch_box.isVisible(), "no queue box until several files arrive")
src_before = vp.src
vp.drop.files.emit([str(bf)])
pump()
check(vp.batch_box.isVisible() and vp.queue.count() == 2 and "(2)" in vp.batch_go.text() and vp.src == src_before,
      f"a dropped folder becomes a queue of {vp.queue.count()} (the single file stays as it was)")
check(vp.batch_auto.isChecked(), "'check each file by itself' is on by default")
lib_before = len(vr.list_library())
vp.batch_go.click()
pump()
check(vp.batch_stop_b.isEnabled() and not vp.batch_go.isEnabled() and not vp.go.isEnabled(), "while it runs: Stop is offered, Start is not")
wait(vp, 600)
rows = [vp.queue.item(i).text() for i in range(vp.queue.count())]
check(all(r.startswith("✅") for r in rows) and "Tape" in rows[0] and "Pure" in rows[1],
      f"both done, each with its own finding: {rows[0][:40]} | {rows[1][:40]}")
check(len(vr.list_library()) == lib_before + 2 and "2 ਵਿੱਚੋਂ 2 ਤਿਆਰ" in vp.status.text()
      and vp.batch_result and Path(vp.batch_result["report"]).exists() and vp.batch_go.isEnabled(),
      f"library grew by 2; {vp.status.text()[:60]}")
shot(vp, "voice_rescue_batch")
vp.batch_clear_b.click()
check(not vp.batch_box.isVisible() and vp.batch_files == [], "✕ clears the queue")
vp.shutdown()

# ═══════════════════════════════════════════════════════════════════════════
print("\n🎧 4. ਗੀਤ ਨਾਲ ਰਿਆਜ਼")
import song_tools_panel as stp     # noqa: E402
stp.reveal = lambda p: None
stp.open_path = lambda p: None
sp = stp.SongToolsPanel()
sp.resize(1300, 820)
sp.show()
pump()
sp.set_file(str(song))
sp.tabs.setCurrentIndex(3)
pump()
check("ਰਿਆਜ਼" in sp.tabs.tabText(3), f"4th tab: {sp.tabs.tabText(3)}")
sp.pr_sec_b.click()
wait(sp)
secs = getattr(sp, "sections", None) or []
chips = [sp.pr_chips.itemAt(i).widget() for i in range(sp.pr_chips.count()) if sp.pr_chips.itemAt(i).widget()]
labs = [s["label"] for s in secs]
check(len(chips) == len(secs) >= 4 and labs[:4] in (["A", "B", "A", "B"],), f"🧩 song parts as buttons: {labs}")
chips[1].click()
pump()
check(abs(sp.loop_a - secs[1]["start"]) < 0.01 and abs(sp.loop_b - secs[1]["end"]) < 0.01 and "ਹਿੱਸਾ" in sp.pr_ab.text(),
      f"pressing part B sets the loop {sp.pr_ab.text()}")
band = sp.pr_band
check(band.parts == secs and band.loop == (sp.loop_a, sp.loop_b), "the coloured parts bar shows the parts and the loop")
wait(sp)
check(band.env is not None and len(band.env) > 100, f"the bar shows the song's shape ({len(band.env or [])} points)")
b75 = next(b for b in sp.tabs.widget(3).findChildren(QPushButton) if b.text() == "75%")
b75.click()
pump()
check(sp.pr_speed.value() == 75, "the 75% button really sets 75% (the button passes no stray value)")

print("   ⚡ ਲਾਈਵ (Qt pitch compensation)")
check(sp.player.live_speed_ok() and "ਲਾਈਵ" in sp.pr_mode.text(), "this Qt can change speed live, and the tab says so")
sp.pr_go.click()
pump()
pr = sp.practice or {}
check(pr.get("live") and pr["file"] == str(song) and not getattr(sp, "_jobs", None),
      "▶ at 0 semitones, no click: plays the original at once — no file is made")
check(abs(sp.player.rate() - 0.75) < 1e-6 and sp._playing, f"player rate {sp.player.rate():.2f} with the pitch kept")
p0, w0 = sp._now(), time.time()
while time.time() - w0 < 1.2:
    pump(1)
    time.sleep(0.02)
adv = (sp._now() - p0) / (time.time() - w0)
check(abs(sp._now() - secs[1]["start"]) < 3 and 0.55 < adv < 0.95, f"starts at part B and moves at {adv:.2f}× real time")
sp.pr_speed.setValue(100)
pump()
check(abs(sp.player.rate() - 1.0) < 1e-6 and not getattr(sp, "_jobs", None) and "100%" in sp.pr_info.text(),
      "speed slider while playing → applied at once, no new file")
b_end = secs[1]["end"]
sp.player.seek(b_end - 0.3)
w0 = time.time()
while time.time() - w0 < 1.0:
    pump(1)
    time.sleep(0.02)
check(secs[1]["start"] - 0.1 <= sp._now() < secs[1]["start"] + 1.2, f"at the end of part B it jumps back to A ({sp._now():.1f} s)")
sp.pr_speed.setValue(75)
here = sp._now()
sp.pr_semi.setValue(-1)
sp.pr_semi.setValue(-2)                                   # ਦੋ ਤੇਜ਼ ਕਲਿੱਕ → ਇੱਕੋ ਫਾਈਲ
w0 = time.time()
while (sp.practice or {}).get("semitones") != -2 and time.time() - w0 < 120:
    pump(1)
    time.sleep(0.02)
wait(sp)
pr = sp.practice or {}
made = sorted(Path(prc.CACHE).glob("*st*.wav"))
check(pr.get("semitones") == -2 and len(made) == 1 and "-2st" in made[0].name,
      f"key −2 while playing: made once ({made[0].name if made else '-'}), two quick clicks → one file")
check(sp._playing and abs(sp.player.rate() - 0.75) < 1e-6 and secs[1]["start"] - 0.2 <= sp._now() <= secs[1]["end"] + 0.2,
      f"…and it carried on at the same spot and speed ({here:.1f} → {sp._now():.1f} s)")
sp.pr_semi.setValue(0)
w0 = time.time()
while (sp.practice or {}).get("semitones") != 0 and time.time() - w0 < 10:
    pump(1)
    time.sleep(0.02)
check((sp.practice or {}).get("file") == str(song), "back to 0 → the original again, nothing made")
sp.pr_click.setChecked(True)
w0 = time.time()
while not (sp.practice or {}).get("click") and time.time() - w0 < 120:
    pump(1)
    time.sleep(0.02)
wait(sp)
check("_click" in Path((sp.practice or {}).get("file", "")).name and "click" in sp.pr_info.text(), "🥁 click on → mixed in, still live")
check(sp.tr.value() == 0, "chords follow the key (0 again)")
shot(sp, "practice")

band.loopChosen.emit(secs[0]["start"] + 1.0, secs[0]["start"] + 5.0)
pump()
check(abs(sp.loop_a - (secs[0]["start"] + 1.0)) < 0.01 and sp.pr_ab.text().count("→") == 1,
      "dragging on the bar chooses a new loop")
band.partChosen.emit(2)
pump()
check(abs(sp.loop_a - secs[2]["start"]) < 0.01, "double-click a part on the bar → that part loops")
from PySide6.QtTest import QTest                         # noqa: E402
from PySide6.QtCore import QPoint                        # noqa: E402
y_mid = band.height() // 2
QTest.mousePress(band, Qt.LeftButton, Qt.NoModifier, QPoint(int(band._x(10.0)), y_mid))
QTest.mouseMove(band, QPoint(int(band._x(20.0)), y_mid))
QTest.mouseRelease(band, Qt.LeftButton, Qt.NoModifier, QPoint(int(band._x(20.0)), y_mid))
pump()
check(abs(sp.loop_a - 10.0) < 0.6 and abs(sp.loop_b - 20.0) < 0.6, f"a real mouse drag 10 s → 20 s sets {sp.loop_a:.1f}–{sp.loop_b:.1f}")
QTest.mouseClick(band, Qt.LeftButton, Qt.NoModifier, QPoint(int(band._x(14.0)), y_mid))
pump(3)
check(abs(sp._now() - 14.0) < 0.8, f"a click on the bar jumps there ({sp._now():.1f} s)")

saved_before = sorted((TMP / "out").glob("*riyaz*"))
sp._save_practice()
wait(sp, 300)
r_file = sp.files.get("practice")
check(r_file and Path(r_file).exists() and Path(r_file) not in saved_before and abs(
    ml.probe(r_file)["duration"] - (sp.loop_b - sp.loop_a) / 0.75) < 0.4,
      "💾 makes the file with today's part, speed, key and click")
sp._toggle_play()
check(not sp._playing, "pause")
p_at = sp._now()
sp._toggle_play()
pump(3)
check(sp._playing and abs(sp._now() - p_at) < 0.6 and abs(sp.player.rate() - 0.75) < 1e-6, "resume from the same spot, same speed")
sp._stop()
pump(3)
check(not sp._playing and not sp.player.is_playing(), "stop really stops (it used to restart a looping practice)")

print("   ⏳ ਪੁਰਾਣਾ ਰਾਹ (ਜਿੱਥੇ ਲਾਈਵ ਨਹੀਂ)")
sp.player.live_speed_ok = lambda: False
sp.practice = None                                       # ਜਿਵੇਂ ਉਸ ਕੰਪਿਊਟਰ ਤੇ ਲਾਈਵ ਕਦੇ ਚੱਲਿਆ ਹੀ ਨਹੀਂ
sp._pick_section(secs[1])
sp.pr_semi.setValue(-2)
sp.pr_go.click()
wait(sp, 400)
pr = sp.practice or {}
want = (secs[1]["end"] - secs[1]["start"]) / 0.75
check(pr and not pr.get("live") and abs(pr["speed"] - 0.75) < 1e-6 and pr["semitones"] == -2 and Path(pr["file"]).exists(),
      f"without live speed: a practice file at 75%, −2 ({Path(pr.get('file', '')).name})")
check(pr and abs(pr["dur"] - want) < 0.4 and abs(sp.player.rate() - 1.0) < 1e-6,
      f"length {pr.get('dur', 0):.1f} s (part at 75% = {want:.1f} s), played at rate 1")
sp._stop()
del sp.player.live_speed_ok
other = TMP / "other.wav"
sf.write(str(other), y_song[: 22050 * 20], 22050)
sp.set_file(str(other))
pump()
check(sp.practice is None and not sp.sections and band.parts == [] and sp.loop_a is None and sp.pr_chips.count() == 0,
      "a new song clears the old parts, loop and practice file")
sp.pr_semi.setValue(0)
sp.pr_click.setChecked(False)

# ═══════════════════════════════════════════════════════════════════════════
saves = [b for b in sp.tabs.widget(0).findChildren(QPushButton) if b.text().strip().startswith(("📄", "🎹", "🏷", "{ }"))]
called = []
sp._save_chords = lambda f: called.append(f)
for b in saves:
    b.click()
check(saves and all(isinstance(f, str) for f in called) and len(called) == len(saves),
      f"chord-file buttons pass their format ({', '.join(map(str, called))}) — this was broken before (passed False)")

print("\n✂️ 5. ਲਿਖਤ ਨਾਲ ਕੱਟੋ: ♻️ ✏️ 🎬")
TALK = ["ਅੱਜ", "ਅਸੀਂ", "ਅੱਜ", "ਅਸੀਂ", "ਗੱਲ", "ਕਰਾਂਗੇ", "ਰਾਗ", "ਆਸ਼ਾ", "ਬਾਰੇ", "ਰਾਗ", "ਆਸ਼ਾ", "ਸਵੇਰ", "ਦਾ", "ਰਾਗ",
        "ਹੈ", "ਧੰਨਵਾਦ", "ਜੀ"]
yt, tw = fs.word_track(TALK, sr=16000, gap=0.2, pauses={2: 1.0, 6: 0.8, 11: 0.8, 15: 1.0})
talk = TMP / "katha.wav"
sf.write(str(talk), yt, 16000)
ls.TRANSCRIBER = fs.FakeWords(tw)
sp.set_file(str(talk))
sp.tabs.setCurrentIndex(2)
sp.run_transcribe()
wait(sp)
check(sp.doc and len(sp.doc["words"]) == len(TALK), f"transcript: {len(sp.doc['words'])} words")
sp._retakes()
check(sp.doc["words"][0]["del"] and sp.doc["words"][1]["del"] and not sp.doc["words"][2]["del"],
      "♻️ restart 'ਅੱਜ ਅਸੀਂ… ਅੱਜ ਅਸੀਂ' → first try struck out")

sp.words.select_words([7])
n = sp._apply_correction(sp.words.selected(), "ਆਸਾ")
check(n == 1 and sp.doc["words"][7]["word"] == "ਆਸਾ" and sp.doc["words"][7]["fixed"], "✏️ one word fixed (text only)")
check("ਆਸਾ" in sp.words.toPlainText() and sp.words.selected() == [7], "the transcript shows it, still selected")
sp._undo()
check(sp.doc["words"][7]["word"] == "ਆਸ਼ਾ" and "ਆਸਾ" not in sp.words.toPlainText(), "⌘Z brings the old text back")


def fake_exec(self):
    self.edit.setText("ਰਾਗ ਆਸਾ")
    self.everywhere.setChecked(True)
    return QDialog.Accepted


stp.CorrectDialog.exec = fake_exec
sp.words.select_words([6, 7])
key(sp.words, Qt.Key_F2)
words = [w["word"] for w in sp.doc["words"]]
check(words.count("ਆਸਾ") == 2 and "ਆਸ਼ਾ" not in words, "F2 → dialog → 'fix everywhere' fixed both places")
check(sp.words.toPlainText().count("ਆਸਾ") == 2, "both show in the transcript (blue = fixed by hand)")
shot(sp, "edit_fixed")
before = len(sp.doc["words"])
sp.words.select_words([15, 16])
sp._apply_correction(sp.words.selected(), "ਧੰਨਵਾਦ ਜੀ ਸਭ ਦਾ")
check(len(sp.doc["words"]) == before + 2 and [w["i"] for w in sp.doc["words"]] == list(range(before + 2)),
      "2 words → 4: new words share the time, numbering clean")
r = sp._export_editors()
check(r and all(Path(r[k]).exists() for k in ("otio", "edl", "vtt")) and "Resolve" in sp.status.text(),
      "🎬 Resolve / Premiere button writes .otio + .edl + .vtt and says how to import")
vtt = Path(r["vtt"]).read_text(encoding="utf-8") if r else ""
check("ਆਸਾ" in vtt and "ਸਭ ਦਾ" in vtt and "ਅੱਜ ਅਸੀਂ ਅੱਜ" not in vtt, "subtitles follow the cuts and the fixes")
sp.run_render()
wait(sp, 300)
eo = sp.edit_out or {}
check(eo.get("otio") and Path(eo["otio"]).exists() and ".otio" in sp.status.text(),
      "💾 Make file also leaves the .otio/.edl next to it")
ls.TRANSCRIBER = None
sp.shutdown()

# ═══════════════════════════════════════════════════════════════════════════
print("\n🎤 6. ਸੁਰ ਲਕੀਰ — ਗਾਓ ਤੇ ਵੇਖੋ")
import pitch_live as pl            # noqa: E402
pl.CACHE = TMP / "tanpura"
sp2 = stp.SongToolsPanel()
sp2.resize(1300, 820)
sp2.show()
pump()
sing = sp2.sing
check(sp2.tabs.count() == 5 and "ਸੁਰ ਲਕੀਰ" in sp2.tabs.tabText(4), f"5th tab: {sp2.tabs.tabText(4)}")
sp2.tabs.setCurrentIndex(4)
sing.set_sa(1, 3)
check(abs(sing.sa_hz() - 138.59) < 0.05 and sing.sa_l.text().startswith("C#3"), f"Sa chosen: {sing.sa_l.text()}")
check(sing._sa_from_song() is False and "ਕੌਰਡ" in sp2.status.text(), "Sa from the song asks for chords first")
sp2.chords0 = {"sa": 2}
sing._sa_from_song()
check(sing.sa_l.text().startswith("D3"), "…then takes the song's Sa (D)")
SRm = 22050


def tone(semi, cents=0.0, secs=1.0, sa=None):
    sa = sa or sing.sa_hz()
    tt_ = np.arange(int(SRm * secs)) / SRm
    f = sa * 2 ** ((semi * 100 + cents) / 1200) * (1 + 0.004 * np.sin(2 * np.pi * 5.5 * tt_))
    ph = 2 * np.pi * np.cumsum(f) / SRm
    return (sum((0.4 / h) * np.sin(h * ph) for h in range(1, 8)) + 0.005 * np.random.default_rng(1).standard_normal(len(tt_))).astype(np.float32)


def feed_chunks(y, n=512):
    for i in range(0, len(y), n):
        sing.feed(y[i:i + n])
    pump(2)


check(sing.start("sa", sr=SRm), "🎤 'sing your Sa' listens (test feeds the voice instead of a mic)")
feed_chunks(tone(0, 12, 1.5, sa=pl.note_hz(2, 3)))
sing.use_sa_points(sing.stop(summary=False))
check(sing.sa_l.text().startswith("D3 +12¢") and abs(sing.sa_hz() / pl.note_hz(2, 3) * 2 ** (-12 / 1200) - 1) < 0.003,
      f"…sung D3 a little sharp → Sa {sing.sa_l.text()}")
sing.set_sa(1, 3)
sing.song_cb.setChecked(True)
sp2.set_file(str(song))
pump()
check(sing.start("sing", sr=SRm) and sing.go_b.text().startswith("⏹"), "start singing: button turns to Stop")
wait(sp2, 120)
pump(5)
check(playing_soon(sing.tan) and "tanpura_138.59_Pa" in str(sing.tan.source()), "🪕 tanpura plays at your Sa (ਪ–ਸਾ–ਸਾ–ਸਾ)")
check(sp2._playing, "🎵 the song plays along")
feed_chunks(tone(0))
check(sing.now_l.text() == "ਸਾ" and "ਠੀਕ" in sing.off_l.text(), f"singing Sa → big '{sing.now_l.text()}' {sing.off_l.text()}")
feed_chunks(tone(4, 25))
cents_now = float(sing.off_l.text().split("¢")[0])
check(sing.now_l.text() == "ਗ" and 15 < cents_now < 40 and "ਉੱਚਾ" in sing.off_l.text(),
      f"Ga 25¢ sharp (with vibrato) → {sing.off_l.text()}")
import sing_panel as spn           # noqa: E402
check(spn.PitchView.color(25).name() == "#f4a848" and spn.PitchView.color(5).name() == "#00ff88"
      and spn.PitchView.color(60).name() == "#ff6b6b", "line colours: green on the swar, amber close, red off")
feed_chunks(tone(7))
feed_chunks(tone(12))
check(sing.now_l.text() == "ਸਾ (ਤਾਰ)" and len(sing.view.pts) > 100, f"taar Sa → '{sing.now_l.text()}', line has {len(sing.view.pts)} points")
shot(sp2, "sing")
sing.stop()
pump(3)
check("% ਸਮਾਂ ਸੁਰ ਤੇ" in sing.sum_l.text() and "ਗ ਥੋੜ੍ਹਾ ਉੱਚਾ" in sing.sum_l.text(), "⏹ summary: time on the swar, ਗ runs high")
check(not sing.tan.is_playing() and not sp2._playing and sing.go_b.text().startswith("🎤"), "stop: tanpura and song stop too")
sing.song_cb.setChecked(False)
ok = sing.start("sing")                 # ਅਸਲ mic (ਇੱਥੇ ਸ਼ਾਇਦ ਕੋਈ ਨਹੀਂ)
pump(3)
check(ok or "Microphone" in sing.sum_l.text(), "real microphone: opens, or says how to allow it — no crash")
if ok:
    sing.stop(summary=False)
sp2.shutdown()

# ═══════════════════════════════════════════════════════════════════════════
print("\n🩹 7. ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ — ਅਸਲ Studio ਵਿੰਡੋ ਵਿੱਚ")
import spectral_edit as sed_       # noqa: E402
from scipy.signal import butter as _b, sosfiltfilt as _f   # noqa: E402
sed_.OUT_DIR = TMP / "spectral"
n9 = SR * 6
t9 = np.arange(n9) / SR
dirty = 0.3 * np.sin(2 * np.pi * 220 * t9) + 0.15 * np.sin(2 * np.pi * 440 * t9)
ca, cb = int(2.0 * SR), int(2.3 * SR)
dirty[ca:cb] += _f(_b(4, [1000, 3000], btype="band", fs=SR, output="sos"),
                   np.random.default_rng(0).standard_normal(cb - ca)) * np.hanning(cb - ca) * 0.6
p9 = TMP / "katha_cough.wav"
sf.write(str(p9), np.column_stack([dirty, dirty]).astype(np.float32), SR, subtype="PCM_24")
spp = win.spectral_panel
win._switch_to_tab_title("🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ")
pump(4)
check(tabs.tabText(tabs.currentIndex()) == "🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ" and not spp.repair_b.isEnabled() and not spp.save_b.isEnabled(),
      "the tab is in the Voice Rescue group; tools wait for a recording and a box")
spp._chosen(str(p9))
wait(spp)
pump(4)
v = spp.view
check(spp.doc is not None and abs(v.t1 - 6.0) < 0.01 and v._img is not None and not v._img.isNull(),
      f"recording opened: picture of 0–{v.t1:.0f} s drawn")
from PySide6.QtTest import QTest as _QT                  # noqa: E402
from PySide6.QtCore import QPoint as _QP                 # noqa: E402
pa, pb = _QP(int(v.x_of(1.95)), int(v.y_of(3500))), _QP(int(v.x_of(2.35)), int(v.y_of(800)))
_QT.mousePress(v, Qt.LeftButton, Qt.NoModifier, pa)
_QT.mouseMove(v, pb)
_QT.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, pb)
pump(3)
bx = v.box
check(bx and abs(bx[0] - 1.95) < 0.03 and abs(bx[1] - 2.35) < 0.03 and 700 < bx[2] < 900 and 3200 < bx[3] < 3800,
      f"a mouse drag draws the box: {spp.box_l.text()}")
check(spp.repair_b.isEnabled() and spp.att_b.isEnabled(), "box drawn → Repair and Turn down ready")
before = spp.doc.y.copy()
shot(win, "spectral_before")
spp.repair_b.click()
pump(3)


def band9(x, lo, hi, s0, s1):
    seg = x[int(s0 * SR):int(s1 * SR), 0]
    spc = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
    fq = np.fft.rfftfreq(len(seg), 1 / SR)
    return 10 * np.log10(spc[(fq > lo) & (fq < hi)].sum() + 1e-12)


cut = band9(before, 1000, 3000, 2.0, 2.3) - band9(spp.doc.y, 1000, 3000, 2.0, 2.3)
check(cut > 40 and "ਮੁਰੰਮਤ ਹੋਈ" in spp.status.text() and spp.undo_b.isEnabled() and spp.save_b.isEnabled(),
      f"🩹 Repair button: cough {cut:.0f} dB quieter; undo and save light up")
shot(win, "spectral_after")
f_box = spp.listen("box")
pump(3)
check(f_box and Path(f_box).exists() and abs(sf.info(f_box).duration - 2.4) < 0.05 and playing_soon(spp.player),
      "▶ box: plays the cleaned spot with 1 s either side")
spp.listen("orig")
pump(3)
check(spp.player.source() == str(p9) and abs(spp.player.pos_sec() - 0.95) < 0.4, "🅰 original: the same spot in the untouched file")
spp._stop()
spp.undo_b.click()
check(np.array_equal(spp.doc.y, before) and not spp.save_b.isEnabled() and spp.redo_b.isEnabled(), "↶ undo → exactly as before; nothing to save")
spp.redo_b.click()
spp.full_cb.setChecked(True)
check(v.box[2] == 0.0 and v.box[3] == SR / 2, "↕ full height stretches the box over every pitch")
spp.full_cb.setChecked(False)
spp.zoom(1 / 1.6)
check(v.t1 - v.t0 < 4.0 and v.t0 <= 2.15 <= v.t1 and spp.scroll.maximum() > 0, f"+ zooms in around the box ({v.t0:.1f}–{v.t1:.1f} s), scrollbar appears")
spp.zoom(None)
check(abs((v.t1 - v.t0) - 6.0) < 0.01, "⤢ shows the whole recording again")
spp.save_b.click()
wait(spp)
check(spp.saved and Path(spp.saved).exists() and Path(spp.saved).parent == sed_.OUT_DIR and "ਅਸਲ ਉਵੇਂ ਹੀ" in spp.status.text(),
      f"💾 new file {Path(spp.saved or '-').name}")
spp.rescue_b.click()
pump(4)
check(tabs.tabText(tabs.currentIndex()) == "🎙 ਆਵਾਜ਼ ਬਚਾਓ" and getattr(win.voice_rescue, "src", None) == spp.saved,
      "🎙 sends the repaired file on to Voice Rescue")
acts = home.drop_actions([str(p9)], None, None)
check(any("ਸਪੈਕਟ੍ਰਮ" in a.label for a in acts), "Home drop box now also offers Spectral Repair")

# ═══════════════════════════════════════════════════════════════════════════
print("\n🧭 8. ਹਰ ਵੱਡੀ ਟੈਬ ਦੀ ਆਪਣੀ ਸੈਰ")
win.resize(1440, 900)
for title, attr, page_name, n_steps in (("🎙 ਆਵਾਜ਼ ਬਚਾਓ", "voice_rescue", "voice_rescue", 5),
                                         ("🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ", "spectral_panel", "spectral", 4),
                                         ("🎸 ਗੀਤ ਸੰਦ", "song_tools", "song_tools", 6),
                                         ("📓 Notebook", "notebook_panel", "notebook", 4)):
    panel = getattr(win, attr, None)
    if panel is None:
        check(False, f"{title}: panel missing")
        continue
    win._switch_to_tab_title(title)
    pump(4)
    auto = getattr(panel, "_tour", None)
    tr_ = panel.tour_b
    tr_.click()
    pump(3)
    t_ = panel._tour
    ok_start = t_ is not None and t_.isVisible() and len(t_.steps) == n_steps and auto is None and not tour.was_run(page_name)
    lit, clear, subtabs = 0, 0, []
    for k in range(len(t_.steps)):
        if k:
            t_.next()
            pump(3)
        h, b = t_.hole, t_.bubble_rect()
        lit += h is not None and h.width() > 20 and win.rect().contains(h.center())
        clear += h is not None and not h.intersects(b)
        if attr == "song_tools":
            subtabs.append(panel.tabs.currentIndex())
        if k == 2:
            shot(win, f"tour_{page_name}")
    t_.next()
    pump(3)
    check(ok_start and lit == n_steps and clear == n_steps and tour.was_run(page_name),
          f"{title}: 🧭 {n_steps} steps, each lights a visible part ({lit}), bubble beside it ({clear}), remembered")
    if attr == "song_tools":
        check(subtabs == [0, 0, 1, 2, 3, 4], f"…the Song Tools tour walks through the five inner tabs {subtabs}")
    if attr == "voice_rescue":
        go = panel.go
        vis = not go.visibleRegion().isEmpty()
        check(vis, "…a step that was scrolled out of sight (Clean button) is brought into view")

# ═══════════════════════════════════════════════════════════════════════════
print("\n🪕 9. ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ — ਅਸਲ Studio ਵਿੰਡੋ ਵਿੱਚ")
import raag_library as rl          # noqa: E402
rlp = win.raag_library
check(rlp is not None and rl.LIB_DIR == TMP / "raag_lib", "the tab exists and this test uses its own empty library")
win._switch_to_tab_title("🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ")
pump(4)
check(rlp.raags.count() == 33 and "ਸਿਰੀਰਾਗੁ" in rlp.raags.item(1).text() and "ਅੰਗ 14–93" in rlp.raags.item(1).text()
      and "ਜੈਜਾਵੰਤੀ" in rlp.raags.item(31).text(), "left: all recordings + 31 raags with their Ang + 'no raag yet'")
kf = TMP / "keertan"
kf.mkdir()
sf.write(str(kf / "har_jan.wav"), clean[:SR * 6].astype(np.float32), SR)
sf.write(str(kf / "mittar_pyare.wav"), clean[:SR * 5].astype(np.float32), SR)
rlp.raags.setCurrentRow(4)                               # ਆਸਾ
pump()
check("ਆਸਾ" in rlp.info.text() and "347–488" in rlp.info.text() and "ਖ਼ਾਲੀ ਚੰਗਾ" in rlp.info.text(),
      "raag card: ਆਸਾ, Ang 347–488, swar form left empty rather than guessed")
rlp.drop.files.emit([str(kf / "har_jan.wav")])
pump()
check(rlp.list.count() == 1 and rlp.cur and rlp.cur["raag"] == "asa" and "● 1" in rlp.raags.item(4).text(),
      "a recording dropped while ਆਸਾ is chosen goes under ਆਸਾ (count shown)")
rlp.raags.setCurrentRow(32)                              # ਰਾਗ ਨਹੀਂ ਚੁਣਿਆ
rlp.drop.files.emit([str(kf)])
pump()
check(rlp.list.count() == 1 and rlp.cur["raag"] == "" and "1 recording" in rlp.status.text(),
      "a dropped folder adds only what is new; without a raag chosen it waits under 'no raag yet'")
rlp.e_title.setText("ਮਿਤ੍ਰ ਪਿਆਰੇ ਨੂੰ")
rlp.e_title.editingFinished.emit()
rlp.e_ang.setValue(1361)
rlp.e_ang.editingFinished.emit()
pump()
ent = rl.get(rlp.lib, rlp.cur["id"]) if rlp.cur else next(e for e in rlp.lib["entries"] if e["title"] == "ਮਿਤ੍ਰ ਪਿਆਰੇ ਨੂੰ")
check(ent["ang"] == 1361 and ent["raag"] == "" and rlp.list.count() == 1,
      "Ang 1361 (outside the raag sections) is saved and no raag is forced")
rlp.e_ang.setValue(720)
rlp.e_ang.editingFinished.emit()
pump()
check(ent["raag"] == "bairari" and rlp.list.count() == 0 and "ਬੈਰਾੜੀ" in rlp.status.text(),
      f"Ang 720 → ਬੈਰਾੜੀ by itself; it moves out of 'no raag yet' ({rlp.status.text()[:50]}…)")
rlp.raags.setCurrentRow(0)
pump()
check(rlp.list.count() == 2 and "ਆਸਾ" in rlp.list.item(0).text() and "ਬੈਰਾੜੀ" in rlp.list.item(1).text(),
      "'all recordings' lists them in the Granth's raag order")
rlp.search.setText("ਮਿਤ੍ਰ")
check(rlp.list.count() == 1, "search finds the shabad")
rlp.search.setText("")
rlp.list.setCurrentRow(1)
rlp.e_notes.setPlainText("ਪੁਰਾਣੀ ਟੇਪ ਤੋਂ")
rlp.list.setCurrentRow(0)
check(ent["notes"] == "ਪੁਰਾਣੀ ਟੇਪ ਤੋਂ", "notes are saved when you move to another recording")
rlp.play_b.click()
check(playing_soon(rlp.player), "▶ plays the recording from where it lives")
rlp.player.stop()
rlp.st_b.click()
pump(4)
check(tabs.tabText(tabs.currentIndex()) == "🎸 ਗੀਤ ਸੰਦ" and win.song_tools.path == rlp.cur["file"],
      "🎧 opens the same recording in Song Tools for practice")
win._switch_to_tab_title("🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ")
rlp.raags.setCurrentRow(13)                              # ਬੈਰਾੜੀ
rlp.raag_notes.setPlainText("ਮੇਰੀ ਰੀਤ ਦਾ ਰੂਪ ਇੱਥੇ")
rlp.notes_b.click()
check("ਮੇਰੀ ਰੀਤ ਦਾ ਰੂਪ ਇੱਥੇ" in rlp.info.text() and "ਤੁਹਾਡੇ ਨੋਟ" in rlp.info.text(), "your own notes on a raag show first on its card")
shot(win, "raag_library")
f_keep = rlp.cur["file"]
rlp.rm_b.click()
check(rlp.list.count() == 0 and Path(f_keep).exists() and "ਆਪਣੀ ਥਾਂ ਤੇ ਹੈ" in rlp.status.text(),
      "✕ removes it from the list only — the file is still on disk")
acts = home.drop_actions([str(kf / "har_jan.wav")], None, None)
check(any("ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ" in a.label for a in acts), "Home drop box now also offers the Raag Library")
rlp.tour_b.click()
pump(3)
t_ = rlp._tour
ok_t = t_ is not None and len(t_.steps) == 4
for k in range(4):
    ok_t = ok_t and t_.hole is not None
    t_.next()
    pump(2)
check(ok_t and tour.was_run("raag_library"), "🧭 its own 4-step tour")

print("\n🌌 10. ਘੇਰੇ ਵਾਲੀ ਆਵਾਜ਼ — 📤 ਹਰ ਮੰਚ ਲਈ ਵਿੱਚ, ਵਿਕਲਪਿਕ")
win._switch_to_tab_title("🩹 ਆਵਾਜ਼ ਬਚਾਓ")
pump()
sh = vp.share
vp.rtabs.setCurrentWidget(sh)
pump()
check(sh.sp_box.isVisible() and "ਵਿਕਲਪਿਕ" in sh.sp_box.title() and not any(c.isChecked() for c in sh.sp.values())
      and not sh.sp_go.isEnabled() and "Dolby Atmos" in sh.sp_note.text() and "ਨਹੀਂ" in sh.sp_note.text(),
      "the Surround box is there, marked optional, nothing ticked, and says it is not Dolby Atmos / DTS:X")
sr8 = 48000
t8 = np.arange(sr8 * 8) / sr8
st8 = np.stack([0.25 * np.sin(2 * np.pi * 220 * t8) + 0.1 * np.sin(2 * np.pi * 330 * t8),
                0.25 * np.sin(2 * np.pi * 220 * t8) + 0.1 * np.sin(2 * np.pi * 392 * t8)], 1).astype(np.float32)
p8 = TMP / "final_song.wav"
sf.write(str(p8), st8, sr8)
sh.set_source(str(p8), "ਤਿਆਰ ਗੀਤ")
check(sh.go.isEnabled() and not sh.sp_go.isEnabled() and sh.sp_ab["src"].isEnabled() and not sh.sp_ab["wide"].isEnabled(),
      "a song is loaded: the normal 'Make the files' is ready; Surround stays off until you tick something")
n_before = sh.out.count()
sh.sp["wide"].setChecked(True)
sh.sp["binaural"].setChecked(True)
sh.sp_amount.setValue(70)
check(sh.sp_go.isEnabled() and "70" in sh.sp_amount_lbl.text(), "tick two kinds → the button wakes up; the amount slider shows 70%")
sh.sp_go.click()
wait(sh, 300)
inf8 = sh.sp_info or {}
rows8 = [sh.out.item(i).text() for i in range(sh.out.count())]
check(set(inf8.get("files", {})) == {"wide", "binaural"} and abs(inf8.get("amount", 0) - 0.7) < 1e-6
      and sum(r.startswith("🌌") for r in rows8) == 3 and sh.out.count() == n_before + 3 and "LUFS" in sh.status.text(),
      f"only the ticked kinds are made ({sorted(inf8.get('files', {}))}) and listed with their measurements + a README")
check(sh.sp_ab["wide"].isEnabled() and sh.sp_ab["binaural"].isEnabled() and not sh.sp_ab["51"].isEnabled(),
      "▶ buttons for A/B listening: original, wide and headphones are ready (5.1 was not made)")
sh.sp_ab["src"].click()
ok_a = playing_soon(sh.sp_player)
sh.sp_player.seek(3.0)
pump(10)
sh.sp_ab["wide"].click()
ok_b = playing_soon(sh.sp_player)
pump(20)
check(ok_a and ok_b and sh.sp_playing == "wide" and sh.sp_player.source() == inf8["files"]["wide"][0]
      and sh.sp_player.pos_sec() >= 2.5,
      f"▶ Original → ▶ Wide switches the file and keeps the place in the song ({sh.sp_player.pos_sec():.1f} s)")
sh.sp_stop_b.click()
pump()
check(not sh.sp_player.is_playing() and sh.sp_playing is None, "⏹ stops")
shot(vp, "share_surround")
sh.sp["wide"].setChecked(False)
sh.sp["binaural"].setChecked(False)
sh.sp["51"].setChecked(True)
sh.sp_go.click()
wait(sh, 300)
rows8 = [sh.out.item(i).text() for i in range(sh.out.count())]
check(set((sh.sp_info or {}).get("files", {})) == {"51"} and any(".ac3" in r or ".wav" in r for r in rows8)
      and not any("_wide" in r for r in rows8) and sh.sp_ab["51"].isEnabled() and not sh.sp_ab["wide"].isEnabled(),
      "making 5.1 next replaces the earlier 🌌 rows (the list does not pile up)")
sh.set_source(str(p_old), "ਹੋਰ ਗੀਤ")
check(sh.sp_info is None and not sh.sp_ab["51"].isEnabled() and sh.sp_ab["src"].isEnabled(),
      "another song → the old surround versions are no longer offered for it")

win.close()
pump()
print(f"\n{'✅' if not BAD and not ERRORS else '❌'} {len(OK)}/{len(OK) + len(BAD)} passed  ({time.time() - t0:.0f}s)")
for b in BAD:
    print("   ❌", b)
for e in ERRORS:
    print("   💥", e)
sys.exit(1 if BAD or ERRORS else 0)
