# -*- coding: utf-8 -*-
"""
test_gui_song_tools.py — the 🎸 Song Tools screen, used like a person would (offscreen, stand-in recogniser)
    .venv/bin/python tools/test_gui_song_tools.py [screenshot_dir]
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import os
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
sys.path.insert(0, str(_R / "tools"))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="songgui_"))
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None

from PySide6.QtCore import QEvent, Qt                         # noqa: E402
from PySide6.QtGui import QKeyEvent                           # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox   # noqa: E402

app = QApplication.instance() or QApplication([])
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
SAVED = []


def fake_save(parent, title, suggested, flt=""):
    p = str(TMP / "saved" / os.path.basename(str(suggested)))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    SAVED.append(p)
    return p, flt


QFileDialog.getSaveFileName = staticmethod(fake_save)

import numpy as np                 # noqa: E402
import soundfile as sf             # noqa: E402
import chords as ch                # noqa: E402
import fake_song as fs             # noqa: E402
import lyrics_sync as ls           # noqa: E402
import media_lab as ml             # noqa: E402
import text_edit as te             # noqa: E402
import song_tools_panel as stp     # noqa: E402
import ui_kit                      # noqa: E402

ch.OUT_DIR = ls.OUT_DIR = te.OUT_DIR = TMP / "out"
ls.CACHE = TMP / "cache"
te.DOCS = TMP / "cache" / "text_edits"
stp.open_path = lambda p: None
ui_kit.open_path = lambda p: None
OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def wait(panel, timeout=180):
    t0 = time.time()
    while getattr(panel, "_jobs", None) and time.time() - t0 < timeout:
        app.processEvents()
        time.sleep(0.02)
    for _ in range(5):
        app.processEvents()


def shot(w, name):
    if SHOTS:
        for _ in range(3):
            app.processEvents()
        SHOTS.mkdir(parents=True, exist_ok=True)
        w.grab().save(str(SHOTS / f"{name}.png"))


t0 = time.time()
# ── ਟੈਸਟ ਫਾਈਲਾਂ ──
song_y, song_truth = fs.song([("D", 4), ("A", 4), ("Bm", 4), ("G", 4)] * 2 + [("D", 4)], bpm=96)
song = TMP / "ਮੇਰਾ_ਗੀਤ.wav"
sf.write(str(song), song_y, ch.SR)
LYR = ["ਤੇਰੇ ਬਿਨਾ ਦਿਲ ਨਹੀਂ ਲੱਗਦਾ", "ਚੰਨ ਵਰਗਾ ਮੁਖੜਾ ਤੇਰਾ", "ਸੋਹਣਿਆ ਵੇ ਮੇਰੇ ਹਾਣੀਆ", "ਦੂਰ ਨਾ ਜਾਈਂ ਕਦੇ"]
vy, vt = fs.word_track([w for ln in LYR for w in ln.split()], sr=16000)
voice = TMP / "voice.wav"
sf.write(str(voice), vy, 16000)
TALK = ["ਅੱਜ", "ਅਸੀਂ", "ਅ", "ਗੱਲ", "ਕਰਾਂਗੇ", "ਮੈਂ", "ਮੈਂ", "ਪੰਜਾਬੀ", "um", "ਸੰਗੀਤ", "ਬਾਰੇ", "ਅਤੇ", "ਵਿਰਾਸਤ", "ਬਾਰੇ"]
ty, tt_ = fs.word_track(TALK, sr=16000, pauses={9: 3.0})
talk = TMP / "talk.wav"
sf.write(str(talk), ty, 16000)

panel = stp.SongToolsPanel()
try:                                         # the Studio's own dark theme, so screenshots look like the app
    import re as _re
    panel.setStyleSheet(_re.search(r'STYLE = """(.*?)"""', (_R / "main_v5.py").read_text(encoding="utf-8"), _re.S).group(1))
except Exception:
    pass
panel.resize(1000, 760)
panel.show()
app.processEvents()
played = []
panel._play_from = lambda t: played.append(round(float(t), 2))        # ਟੈਸਟ ਵਿੱਚ ਆਵਾਜ਼ ਨਹੀਂ ਚਲਾਉਣੀ
check(panel.tabs.count() == 5, "five tools: chords · lyrics · edit by text · practice · sing")
widest = max(panel.minimumSizeHint().width(), *(panel.tabs.widget(i).minimumSizeHint().width() for i in range(5)))
check(widest <= 990, f"fits the Studio's tab area (needs {widest} px ≤ 990)")
shot(panel, "song_tools_empty")

print("\n🎸 ਕੌਰਡ")
panel.set_file(str(song))
check("ਮੇਰਾ_ਗੀਤ.wav" in panel.drop.lbl.text() and panel.duration > 20, f"file opened ({panel.duration:.1f}s)")
panel.find_b.click()
wait(panel)
check(panel.chords is not None and "D major" in panel.key_l.text(), "🎸 Find chords → key D major shown")
check([r["name"] for r in panel.rows][:4] == ["D", "A", "Bm", "G"], f"chords {[r['name'] for r in panel.rows][:5]}")
check(fs.accuracy(panel.chords, song_truth) >= 0.85, f"chords right {fs.accuracy(panel.chords, song_truth):.0%} of the time")
check("Key: D major" in panel.chart.toPlainText() and "Bm" in panel.chart.toPlainText(), "chart text shown")
panel._now = lambda: 3.0
panel._show_chord(3.0)
check(">A<" in panel.now_l.text() and "ਅਗਲਾ" in panel.now_l.text() and "Bm" in panel.now_l.text(),
      "now playing A → next Bm (play-along display)")
check(panel.strip.rows and panel.strip.pos == 3.0, "chord strip follows the playhead")
shot(panel, "song_tools_chords")
from PySide6.QtCore import QPointF                                          # noqa: E402
from PySide6.QtGui import QMouseEvent                                       # noqa: E402
ev = QMouseEvent(QEvent.MouseButtonPress, QPointF(panel.strip.width() / 2, 20), QPointF(0, 0), Qt.LeftButton,
                 Qt.LeftButton, Qt.NoModifier)
panel.strip.seek.disconnect()
panel.strip.seek.connect(panel._play_from)
QApplication.sendEvent(panel.strip, ev)
check(played and 0 < played[-1] <= panel.strip.WINDOW, f"click on the chord strip → plays from {played[-1] if played else '—'}s")
panel.tr.setValue(2)
check("Key: E major" in panel.chart.toPlainText() and [r["name"] for r in panel.rows][:2] == ["E", "B"],
      "transpose +2 → E major, E B …")
panel.tr.setValue(0)
panel.sa_c.setCurrentIndex(1 + 9)                       # Sa = A
check("Sa = A" in panel.chart.toPlainText() and panel.rows[1]["sargam"] == "S", "choose Sa = A → A chord becomes S")
panel.sa_c.setCurrentIndex(0)
check("Sa = D" in panel.chart.toPlainText(), "Sa back to auto (D)")
panel.bpb.setValue(3)
check("3 beats/bar" in panel.chart.toPlainText(), "beats per bar changes the chart")
panel.bpb.setValue(4)
SAVED.clear()
panel._save_chords("mid")
check(SAVED and Path(SAVED[-1]).exists() and Path(SAVED[-1]).read_bytes()[:4] == b"MThd", "🎹 MIDI saved where you chose")
panel._save_chords("txt")
check(SAVED and "Key: D major" in Path(SAVED[-1]).read_text(encoding="utf-8"), "📄 chart saved")
panel._save_chordpro()
check(panel.tabs.currentIndex() == 1 and "ਪਹਿਲਾਂ" in panel.status.text(), "ChordPro without lyrics → asks to sync lyrics first")

print("\n🎤 ਬੋਲ")
panel.set_file(str(voice))
check(panel.chords is None and not panel.rows, "a new file clears the old chords")
ls.TRANSCRIBER = fs.FakeWords(vt, jitter=0.02)
panel.ly_text.setPlainText("[Chorus]\n" + "\n".join(LYR))
panel.sync_b.click()
wait(panel)
check(panel.table.rowCount() == 4 and panel.ly["mode"] == "aligned", f"🤖 Sync → {panel.table.rowCount()} lines timed")
k, starts = 0, []
for ln in LYR:
    starts.append(vt[k]["start"])
    k += len(ln.split())
check(max(abs(ln["start"] - s) for ln, s in zip(panel.ly["lines"], starts)) < 0.1, "line times match the singing")
check(panel.table.item(1, 0).text() == stp.mmss(panel.ly["lines"][1]["start"], cs=True), "times shown as m:ss.cc")
panel.table.item(2, 0).setText("0:09.00")
check(abs(panel.ly["lines"][2]["start"] - 9.0) < 1e-6 and panel.ly["lines"][2]["conf"] == 1.0, "type a new time → line moves")
panel.table.selectRow(2)
panel._nudge(0.1)
check(abs(panel.ly["lines"][2]["start"] - 9.1) < 1e-6, "+0.1 s on the chosen line")
panel._nudge(-0.1, True)
check(abs(panel.ly["lines"][2]["start"] - 9.0) < 1e-6, "−0.1 s on all lines")
panel.tabs.setCurrentIndex(1)
panel._show_lyric(panel.ly["lines"][1]["start"] + 0.2)
check(LYR[1] in panel.karaoke.text() and LYR[2] in panel.karaoke.text(), "karaoke view: current line + next line")
shot(panel, "song_tools_lyrics")
SAVED.clear()
panel._save_lyrics("lrc")
lrc = Path(SAVED[-1]).read_text(encoding="utf-8") if SAVED else ""
check(SAVED and SAVED[-1].endswith(".lrc") and "[00:09.00]" + LYR[2] in lrc, "💾 .lrc saved with your fixed time")
panel._save_lyrics("elrc")
check(SAVED[-1].endswith(".words.lrc") and "<00:" in Path(SAVED[-1]).read_text(encoding="utf-8"), "✨ word-by-word .lrc")
panel._save_lyrics("srt")
check(len(ml.read_srt(SAVED[-1])) == 4, "📄 .srt")
panel.find_b.click()
wait(panel)
panel._save_chordpro()
cho = Path(SAVED[-1]).read_text(encoding="utf-8") if SAVED else ""
check(SAVED[-1].endswith(".cho") and "{key:" in cho and all(x.split()[-1] in cho for x in LYR), "🎤 ChordPro: chords inside the lyrics")
# 👆 ਟੈਪ
panel.ly_text.setPlainText("\n".join(LYR))
clock = iter([1.5, 4.25, 7.75])
panel._now = lambda: next(clock)
panel.start_tap()
check(panel.tap_next.isVisible() and played[-1] == 0.0, "👆 tap mode: song starts, big 'next line' button")
for _ in range(3):
    panel._space()
check(panel.taps == [1.5, 4.25, 7.75], "Space ×3 records the line starts")
panel.finish_tap()
check([ln["start"] for ln in panel.ly["lines"][:3]] == [1.5, 4.25, 7.75] and len(panel.ly["lines"]) == 4 and
      not panel.tap_next.isVisible(), "tap finished: tapped times kept, last line estimated")
panel._now = lambda: 0.0
# ਬਿਨਾਂ ਬੋਲਾਂ
panel.ly_text.setPlainText("")
panel.run_sync(transcribe=True)
wait(panel)
check(panel.ly["mode"] == "transcribed" and panel.ly_text.toPlainText().strip(), "📝 no lyrics → the recogniser writes them")
ls.TRANSCRIBER = None

print("\n✂️ ਲਿਖਤ ਨਾਲ ਕੱਟੋ")
panel.set_file(str(talk))
ls.TRANSCRIBER = fs.FakeWords(tt_)
panel.tabs.setCurrentIndex(2)
panel.tx_b.click()
wait(panel)
txt = panel.words.toPlainText()
check(panel.doc and all(w in txt for w in ("ਅੱਜ", "ਵਿਰਾਸਤ")) and "⏸" in txt, "📝 transcript shown word by word (with ⏸ pause marks)")
panel._fillers()
check(panel.doc["words"][2]["del"] and panel.doc["words"][8]["del"] and "<b>2</b>" in panel.ed_stats.text(),
      "🧹 fillers struck out, count shown")
fmt = panel.words.document().findBlock(panel.words.spans[2][0]).begin()
cur = panel.words.textCursor()
cur.setPosition(panel.words.spans[2][0] + 1)
check(cur.charFormat().fontStrikeOut(), "struck-out words look struck out")
panel.words.select_words([12])
QApplication.sendEvent(panel.words, QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier))
check(panel.doc["words"][12]["del"], "select a word + Delete → removed")
panel._undo()
check(not panel.doc["words"][12]["del"], "⎌ undo brings it back")
panel.find_e.setText("ਵਿਰਾਸਤ ਬਾਰੇ")
panel._find()
check(panel.words.selected() == [12, 13], "🔍 find selects the words")
panel._mark(True)
panel._repeats()
check(panel.doc["words"][5]["del"], "🔁 repeated 'ਮੈਂ' removed")
panel.pause_cb.setChecked(True)
st = te.stats(panel.doc, pause_max=1.0)
check(f"{st['removed_s']:.1f} s" in panel.ed_stats.text(), f"⏸ long pauses counted in the preview ({st['removed_s']:.1f} s less)")
played.clear()
panel.words.wordClicked.emit(3)
check(played and abs(played[-1] - (tt_[3]["start"] - 0.2)) < 0.01, "click a word → listen from there")
shot(panel, "song_tools_edit")
# ਸੁਣਨ ਵੇਲੇ ਕੱਟ ਛੱਡੇ ਜਾਂਦੇ ਹਨ
panel.preview, panel._playing = True, True
a, b = panel._cuts[0]
panel._now = lambda: a + 0.01
played.clear()
seeks = []
panel.player.seek = lambda t: seeks.append(t)
panel._tick()
check((played and abs(played[-1] - b) < 0.01) or (seeks and abs(seeks[-1] - b) < 0.01), "▶ preview jumps over the removed parts")
panel.preview, panel._playing = False, False
panel._now = lambda: 0.0
panel.render_b.click()
wait(panel)
out = panel.edit_out
check(out and Path(out["file"]).exists() and abs(ml.probe(out["file"])["duration"] - out["stats"]["new_duration"]) < 0.1,
      f"💾 new file {out['stats']['new_duration'] if out else '—'}s (original untouched: {ml.probe(str(talk))['duration']:.1f}s)")
SAVED.clear()
panel.out_dl.click()
check(SAVED and Path(SAVED[-1]).exists(), "⬇ download the edited file")
panel2 = stp.SongToolsPanel()
panel2.set_file(str(talk))
panel2.tx_b.click()
wait(panel2)
check(panel2.doc["words"][12]["del"] and panel2.pause_cb.isChecked(), "opening the file again brings back your edit")
ls.TRANSCRIBER = None

print("\n🖱 ਖਿੱਚੋ-ਛੱਡੋ")
acts = panel.drop_actions([str(song)], "", "")
check(len(acts) == 4 and acts[0].widget is panel.drop, f"drop a song → 4 choices ({[a.label[:14] for a in acts]})")
acts[0].run()
wait(panel)
check(panel.path == str(song) and panel.tabs.currentIndex() == 0 and panel.chords is not None, "choice 1 → chords found")
lrcf = TMP / "x.lrc"
lrcf.write_text("[00:01.00]ਪਹਿਲੀ ਲਾਈਨ\n[00:04.50]ਦੂਜੀ ਲਾਈਨ\n", encoding="utf-8")
acts = panel.drop_actions([str(lrcf)], "", "")
check(len(acts) == 1, "drop an .lrc → use these lyrics")
acts[0].run()
check(panel.tabs.currentIndex() == 1 and panel.table.rowCount() == 2 and panel.ly["lines"][1]["start"] == 4.5,
      ".lrc opened with its times")
acts = panel.drop_actions([], "", "ਪਹਿਲੀ ਲਾਈਨ\nਦੂਜੀ ਲਾਈਨ")
check(len(acts) == 1 and (acts[0].run() or True) and "ਦੂਜੀ" in panel.ly_text.toPlainText(), "paste lyrics text (⌘V)")
shot(panel, "song_tools_lrc")

print(f"\n{'✅' if not BAD else '❌'} {len(OK)}/{len(OK) + len(BAD)} passed  ({time.time() - t0:.0f}s)")
for b in BAD:
    print("   ❌", b)
sys.exit(1 if BAD else 0)
