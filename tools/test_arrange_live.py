# -*- coding: utf-8 -*-
"""
test_arrange_live.py — ⚡ the live engine and ⏺ recording in Arrange, measured (2026-11-22)

The test machine has no sound card, so the sound card's pull is called by hand (LiveFeed.readData) and the
microphone is a stand-in that feeds bytes — the same code paths the real devices use.
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import os
import sys
import time
import shutil
import tempfile
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="arr_live_"))
os.environ["AMRIT_ARRANGE_HOME"] = str(TMP / "home")
os.environ.setdefault("AMRIT_STATE", str(TMP / "state"))

import numpy as np                  # noqa: E402
import soundfile as sf              # noqa: E402
import arrange as ar                # noqa: E402
import arrange_live as al           # noqa: E402

SR = ar.SR
OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def tone(name, f, secs, amp=0.3):
    t = np.arange(int(secs * SR)) / SR
    p = TMP / name
    sf.write(str(p), (amp * np.sin(2 * np.pi * f * t)).astype(np.float32), SR, subtype="FLOAT")
    return str(p)


def db(x):
    return 20 * np.log10(max(1e-12, float(x)))


t0 = time.time()
A, B, V = tone("a.wav", 440, 4.0), tone("b.wav", 660, 4.0), tone("v.wav", 220, 4.0, 0.4)

print("\n1. The live mix equals the final mix")
P = ar.new_project()
P["master"].update(limiter=False)
ta, tb = ar.new_track(P), ar.new_track(P)
ar.add_file_clip(P, ta, A, 0.5)
ar.add_file_clip(P, tb, B, 1.0)
ta["pan"], ta["volume_db"] = -0.5, -3.0
tb["automation"]["volume"] = [[1.0, 0.0], [3.0, -12.0]]
L = al.LiveMixer(P)
L.prepare_now()
off = ar.mix(P, 0, 5.0, master=False)
live = np.concatenate([L.block(i, 1024) for i in range(0, len(off), 1024)])[:len(off)]
check(np.max(np.abs(off - live)) < 1e-5, f"block by block (1024 frames) = the offline mix, largest difference {np.max(np.abs(off - live)):.1e}")
tb["reverb"] = 0.5
L.prepare_now(P)
off = ar.mix(P, 0, 6.0, master=False)
live = np.concatenate([L.block(i, 1024) for i in range(0, len(off), 1024)])[:len(off)]
e_off, e_live = db(np.sqrt(np.mean(off ** 2))), db(np.sqrt(np.mean(live ** 2)))
tail = slice(int(5.1 * SR), int(5.9 * SR))
check(abs(e_off - e_live) < 0.5 and db(np.sqrt(np.mean(live[tail] ** 2))) > -60,
      f"with a reverb send: same loudness live and offline ({e_live:.1f} / {e_off:.1f} dB), the tail rings on after the clip")
ts = time.time()
for i in range(300):
    L.block(i * 1024, 1024)
per = (time.time() - ts) / 300 * 1000
check(per < 5.0, f"one block takes {per:.2f} ms (the sound card needs one every 23 ms)")

print("\n2. Changes are heard at once")
tb["reverb"] = 0.0
L.prepare_now(P)
with L.lock:
    L.project["tracks"][0]["volume_db"] = -15.0
y = L.block(int(2.0 * SR), 2048)
P2 = ar.copy.deepcopy(P)
P2["tracks"][0]["volume_db"] = -15.0
ref = ar.mix(P2, 2.0, 2.0 + 2048 / SR, master=False)
check(np.max(np.abs(y - ref[:2048])) < 1e-4, "volume changed while playing → the very next block is at the new volume")
q = ar.copy.deepcopy(L.project)
q["tracks"][1]["mute"] = True
L.update(q, background=True)
y = L.block(int(2.0 * SR), 2048)
check(L.peaks[q["tracks"][1]["id"]] == (0.0, 0.0), "mute takes effect immediately, before any re-render")
q2 = ar.copy.deepcopy(q)
q2["tracks"][1]["mute"] = False
q2["tracks"][1]["clips"][0]["start"] = 2.0
before = L.pre[q2["tracks"][1]["id"]]
L.update(q2, background=True)
L.wait()
moved = L.pre[q2["tracks"][1]["id"]]
first = np.argmax(np.abs(moved[:, 0]) > 1e-4) / SR
check(moved is not before and abs(first - 2.0) < 0.01 and L.pre[q2["tracks"][0]["id"]] is not None,
      f"a moved clip is re-made in the background (now starts at {first:.2f} s); the other track is not re-made")
P3 = ar.new_project()
P3["master"].update(limiter=True, ceiling_db=-1.0)
for f in (A, B, V):
    t = ar.new_track(P3)
    ar.add_file_clip(P3, t, f, 0)
    t["volume_db"] = 12.0
L3 = al.LiveMixer(P3)
L3.prepare_now()
y = np.concatenate([L3.block(i, 1024) for i in range(0, 3 * SR, 1024)])
check(np.max(np.abs(y)) <= ar.db_to_lin(-1.0) + 1e-6, f"live safety limiter: never above −1 dBFS (peak {db(np.max(np.abs(y))):.2f})")
check(all(v > 0.1 for v in L3.master_peak) and len(L3.peaks) == 3, "meters: a peak per track and for the master")

print("\n3. ⏺ Recorder")
R = al.Recorder(SR, 1)
R.start_time = 1.0
for _ in range(10):
    R.feed(al.from_int16(al.to_int16(np.stack([0.5 * np.sin(np.linspace(0, 200, 4410))] * 2, 1))[::2], 1))
check(abs(R.seconds() - 1.0) < 0.01, "10 pieces of 0.1 s collected = 1.0 s")
P4 = ar.new_project()
t4 = ar.new_track(P4)
c = R.to_clip(P4, t4, str(TMP / "rec" / "take_01.wav"), latency_ms=50, skip_sec=0.25)
y, sr = sf.read(c["file"])
check(sr == SR and abs(len(y) / SR - 0.75) < 0.01 and abs(c["start"] - 1.2) < 1e-6 and sf.info(c["file"]).subtype == "PCM_24",
      f"saved as 24-bit WAV, count-in (0.25 s) cut off, placed at 1.0 + 0.25 − 0.05 latency = {c['start']:.2f} s")
cb = al.click_bar(120, 4)
peaks_at = [np.argmax(np.abs(cb[int(i * 0.5 * SR):int(i * 0.5 * SR) + 1000, 0])) / SR for i in range(4)]
check(len(cb) == 2 * SR and all(p < 0.01 for p in peaks_at), "count-in: 4 clicks, one on every beat at 120 BPM")

print("\n4. The Arrange screen: live feed, live sliders, recording")
from PySide6.QtWidgets import QApplication, QMessageBox   # noqa: E402
app = QApplication.instance() or QApplication([])
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
import arrange_panel as ap   # noqa: E402
p = ap.ArrangePanel()
p.resize(1200, 600)
p.show()
p.drop_files([A, B], None, 0.0)
p.live.wait()
p.live.prepare_now(p.project)
feed = ap.LiveFeed(p, 0.0)
feed.open(ap.QIODevice.ReadOnly)
data = feed.readData(4096 * 4)
y = al.from_int16(data, 2)
ref = ar.mix(p.project, 0, 4096 / SR)
check(len(y) == 4096 and np.max(np.abs(y - np.clip(ref[:4096], -1, 1))) < 2e-3, "the sound card's pull gets the live mix (16-bit)")
tid = p.project["tracks"][0]["id"]
p.headers[tid].vol.setValue(-200)
check(abs(next(t for t in p.live.project["tracks"] if t["id"] == tid)["volume_db"] + 20.0) < 1e-6
      and p.project["tracks"][0]["volume_db"] == 0.0,
      "moving a volume slider changes the live mix at once; the project (and undo) only when it is released")
p.headers[tid].vol.sliderReleased.emit()
check(p.project["tracks"][0]["volume_db"] == -20.0, "…released → one undo step")
p.loop_b.setChecked(True)
p.project["loop"] = [1.0, 1.5]
f2 = ap.LiveFeed(p, 1.4)
f2.open(ap.QIODevice.ReadOnly)
f2.readData(int(0.2 * SR) * 4)
check(abs(f2.pos / SR - 1.1) < 0.01, f"🔁 loop: playing past the loop end jumps back to its start (now {f2.pos / SR:.2f} s)")
p.loop_b.setChecked(False)
f3 = ap.LiveFeed(p, ar.project_length(p.project) + 3.9)
f3.open(ap.QIODevice.ReadOnly)
f3.readData(SR * 4)
check(f3.finished, "at the end of the song the feed says it is finished")
p.count_in.setChecked(True)
p.set_playhead(2.0)
f4 = ap.LiveFeed(p, 2.0 - 60.0 / p.project["bpm"] * p.project["beats_per_bar"])
f4.open(ap.QIODevice.ReadOnly)
y = al.from_int16(f4.readData(2048 * 4), 2)
check(f4.start < 0 and np.max(np.abs(y)) > 0.2, "count-in: the bar before the playhead plays clicks")
p.count_in.setChecked(False)

check(p.armed_track() is None, "no track armed at first")
p.headers[tid].arm.click()
check(p.armed_track() is not None and p.armed_track()["id"] == tid, "⏺ on a track header arms it")
p.set_playhead(1.0)
ok = p.start_record(source="test")
for _ in range(20):
    p._rec_bytes(al.to_int16(0.3 * np.sin(np.linspace(0, 300, 2205)))[::1][:2205 * 2])
n_clips = len(p.project["tracks"][0]["clips"])
c = p.stop_record()
check(ok and c is not None and len(p.project["tracks"][0]["clips"]) == n_clips + 1 and abs(c["start"] - 1.0) < 1e-6
      and Path(c["file"]).exists() and "take_01" in c["file"],
      f"⏺ record from 1.0 s with a stand-in mic → take_01.wav on the armed track at 1.00 s ({p.status.text()[:50]})")
check(p.history.states[-1][0].startswith("⏺ recording"), "the recording is one undo step")
p.undo()
check(len(p.project["tracks"][0]["clips"]) == n_clips, "↶ undo removes the recorded clip (the WAV file is kept)")
p.start_record(source="test")
c = p.stop_record()
check(c is None and "ਕੁਝ record ਨਹੀਂ" in p.status.text(), "stopping at once records nothing and says so")
ok = p.start_record(source=None)
check(ok is False and p.recorder is None, "no microphone (this machine) → a clear message, nothing breaks")
p.shutdown()
p.live.wait()

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
for b in BAD:
    print("   ❌", b)
shutil.rmtree(TMP, ignore_errors=True)
os._exit(1 if BAD else 0)
