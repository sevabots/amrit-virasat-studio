# -*- coding: utf-8 -*-
"""
test_sur_math.py — ਇੱਕੋ ਸੁਰ: tanpura, tabla, bass, melody and voice on one Sa, measured   (2026-11-26)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Every check measures the sound itself (FFT), not the settings. See docs/SUR_MATH.md.
Run: .venv/bin/python tools/test_sur_math.py
"""
from __future__ import annotations

import contextlib
import io
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="sur_"))
os.environ["AMRIT_SUR_FILE"] = str(TMP / "sur.json")          # never your own Sa
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
_R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401
import numpy as np  # noqa: E402
import sur          # noqa: E402
import instrument_engine as ie  # noqa: E402

SR = ie.SR
T0 = time.time()
ok = bad = 0


def check(cond, msg):
    global ok, bad
    if cond:
        ok += 1
        print(f"  ✅ {msg}")
    else:
        bad += 1
        print(f"  ❌ {msg}")


def f0(y, lo=25, hi=1500, rel=0.2):
    """The lowest strong partial (FFT, zero-padded, parabolic peak)."""
    y = np.asarray(y, float)[: SR * 2]
    n = 1 << 19
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y)), n=n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    m = (fr > lo) & (fr < hi)
    top = np.max(Y[m])
    j = np.where(m & (Y > rel * top))[0][0]
    while Y[j + 1] > Y[j]:
        j += 1
    a, b, c = Y[j - 1], Y[j], Y[j + 1]
    return (j + 0.5 * (a - c) / (a - 2 * b + c)) * fr[1]


def c(f, ref):
    return sur.cents(f, ref)


print("\n1. One Sa, saved for every screen")
check(abs(sur.from_note("C#", 3) - 138.59) < 0.01 and abs(sur.from_note("A", 4) - 440) < 1e-9, "C#3 = 138.59 Hz, A4 = 440 Hz")
d = sur.save(sa_hz=138.2)
check(d["note"] == "C#" and d["octave"] == 3 and abs(d["cents"] + 4.9) < 0.2 and abs(d["sa_hz"] - 138.2) < 0.05,
      f"a Sa sung at 138.2 Hz is saved as C#3 {d['cents']:+.1f}¢")
check(abs(sur.load()["sa_hz"] - 138.2) < 0.05, "read back by any screen")
check(abs(ie.InstrumentBank(seed=1).sa - 138.2) < 0.05, "a new instrument bank starts on that Sa (was always C4)")
sur.save(note="C", octave=4, cents_=0)

print("\n2. Tanpura strings at their true pitch (was: anything under 98 Hz raised to 98 Hz)")
M = ie.PhysicalModels(seed=2)
for note, octv in (("C#", 3), ("B", 2), ("G", 3), ("C", 4)):
    sa = sur.from_note(note, octv)
    pa, lo = f0(M.tanpura(sa, "Pa", dur=2.0)), f0(M.tanpura(sa, "Sa_low", dur=2.0))
    check(abs(c(pa, sa * 3 / 4)) < 3 and abs(c(lo, sa / 2)) < 3,
          f"Sa {note}{octv}: Pa {pa:.2f} Hz (just {sa * 3 / 4:.2f}, {c(pa, sa * 3 / 4):+.1f}¢), low Sa {lo:.2f} Hz ({c(lo, sa / 2):+.1f}¢)")
sa = sur.from_note("C#", 3)
for first, r in (("Ma", 2 / 3), ("Ni", 15 / 16)):
    got = f0(M.tanpura(sa, first, dur=2.0))
    check(abs(c(got, sa * r)) < 3, f"first string {first}: {got:.2f} Hz = Sa × {r:.4f} ({c(got, sa * r):+.1f}¢)")
sur.save(tuning="equal")
pe = f0(M.tanpura(sa, "Pa", dur=2.0))
check(abs(c(pe, sa * 2 ** (-5 / 12)) ) < 3, f"tuning 'equal' gives the harmonium's Pa ({c(pe, sa * 3 / 4):+.1f}¢ from just)")
sur.save(tuning="just")
full = M.tanpura(sa, "Pa", dur=4.0)
Y = np.abs(np.fft.rfft(full * np.hanning(len(full))))
fr = np.fft.rfftfreq(len(full), 1 / SR)
lvl = lambda f: Y[np.argmin(np.abs(fr - f))] / Y.max()  # noqa: E731
check(lvl(sa / 2) > 0.05 and lvl(98.0) < 0.02, f"the full 4-string cycle has a real low Sa at {sa / 2:.1f} Hz and nothing at 98 Hz")

print("\n3. Low notes are not filtered or raised")
for f in (41.2, 55.0, 69.3):
    got = f0(M.bass(f, dur=1.0), 20, 400)
    check(abs(c(got, f)) < 3, f"bass {f} Hz plays at {got:.2f} Hz (was raised to 82.4 Hz)")
t = np.arange(SR) / SR
for f in (55.0, 69.3):
    x = np.sin(2 * np.pi * f * t) + np.sin(2 * np.pi * 440 * t)
    yo = ie._norm(x, hpf_hz=68.0)
    yn = ie._norm(x, hpf_hz=sur.hpf_for(f))
    def db(y, f=f):                            # exact amplitude at f and at 440 Hz (least squares)
        amp = lambda q: np.hypot(2 * np.mean(y * np.sin(2 * np.pi * q * t)), 2 * np.mean(y * np.cos(2 * np.pi * q * t)))  # noqa: E731
        return 20 * np.log10(amp(f) / amp(440.0))
    check(db(yn) > -0.6, f"{f} Hz keeps its level: {db(yo):+.1f} dB before, {db(yn):+.1f} dB now")

print("\n4. Tabla's dayan tuned to Sa")
B = ie.InstrumentBank(seed=3)
for note, octv in (("C#", 3), ("C", 4), ("G", 3), ("A", 2)):
    B.sa = sur.from_note(note, octv)
    want = sur.dayan_hz(B.sa)
    got = f0(B.play("tabla", "Na"), 150, 1200)
    k = round(np.log2(want / B.sa))
    check(220 <= want < 440 and abs(c(got, want)) < 5, f"Sa {note}{octv}: dayan Na {got:.1f} Hz = Sa × 2^{k} ({c(got, want):+.1f}¢)")

print("\n5. The live sequencer: one Sa for every sound")
import realtime_engine as rte  # noqa: E402
eng = rte.RealtimeEngine(blocksize=256)
eng.load_kit(ie.InstrumentBank(seed=3, sa=261.63))
new = sur.from_note("C#", 3, -12)
check(eng.set_sa(new) is True and abs(eng.sa - new) < 0.01, f"set_sa({new:.2f})")
for key, want, lo, hi in (("tanpura:Sa1", new, 60, 600), ("tanpura:Pa", new * 3 / 4, 50, 300),
                          ("melody:Sa", new, 60, 1200), ("bass", new / 2, 30, 300), ("tabla:Na", sur.dayan_hz(new), 150, 1200)):
    buf = eng._ensure_bol_sample(*key.split(":")) if ":" in key else eng.samples.get(key)
    got = f0(buf, lo, hi)
    check(abs(c(got, want)) < 5, f"{key}: {got:.2f} Hz, wanted {want:.2f} ({c(got, want):+.1f}¢)")
pa = eng._get_pitched_buf("melody", 7, bol="Sa")
check(abs(c(f0(pa, 60, 1200), new * 2 ** (7 / 12))) < 5, "a melody step of +7 is Pa above this Sa")
check(eng.set_sa(new) is False, "the same Sa again does no work")

print("\n6. Tempo: the sequencer's BPM against matras")
check(sur.matra_per_minute(90) == 360 and sur.bpm_for_matras(120) == 30, "90 BPM = 360 matras/min; iTabla's 120 = our 30")
check([sur.laya(m) .split()[0] for m in (40, 120, 400)] == ["ਵਿਲੰਬਿਤ", "ਮੱਧ", "ਦ੍ਰੁਤ"], "laya named from matras a minute")
step = rte.SR * 60.0 / 90 / rte.STEPS_PER_BEAT
check(abs(step / rte.SR - 60 / 360) < 1e-9, f"one step = one matra = {step / rte.SR:.4f} s at 90 BPM")
try:
    import mido
    import midi_io
    pth = str(TMP / "p.mid")
    midi_io.export_patterns({"tabla": [1] + [0] * 3 + [1] + [0] * 27}, 90, pth, bars=1)
    ticks, t_ = [], 0
    for msg in mido.MidiFile(pth).tracks[-1]:
        t_ += msg.time
        if msg.type == "note_on" and msg.velocity:
            ticks.append(t_)
    check(midi_io.STEPS_PER_BEAT == rte.STEPS_PER_BEAT and ticks[:2] == [0, midi_io.PPQ],
          f"MIDI export: step 5 lands on beat 2 (tick {ticks[1] if len(ticks) > 1 else '?'}), as the sequencer plays it (was twice as fast)")
except ImportError:
    print("  (mido not installed — MIDI check skipped)")

print("\n7. The screen")
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402
app = QApplication.instance() or QApplication([])
for name in ("information", "warning", "critical"):
    setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.Ok))
with contextlib.redirect_stdout(io.StringIO()):
    import main_v5
    w = main_v5.AmritStudio()
app.processEvents()
w.pr_sa.setCurrentIndex(1)
w.pr_oct.setValue(3)
w.pr_cents.setValue(-12)
app.processEvents()
d = sur.load()
check(d["note"] == "C#" and d["octave"] == 3 and d["cents"] == -12, f"Piano Roll Sa → the Studio's Sa: {d['note']}{d['octave']} {d['cents']:+.0f}¢ = {d['sa_hz']:.1f} Hz")
check(w._pr_calc_semitone(7) == 7, "a Piano Roll note is semitones above Sa (Sa is no longer added twice)")
w._set_bpm(100)
check("400" in w.mpm_lbl.text(), f"BPM 100 shows {w.mpm_lbl.text()}")
try:
    import sing_panel
    sp = sing_panel.SingTab(w)
    check(sp.sa_note.currentText() == "C#" and sp.sa_oct.value() == 3 and abs(sp.sa_fine + 12) < 0.01,
          f"🎤 Sing opens on the same Sa ({sp.sa_l.text()})")
    sp.set_sa(2, 3, 5)
    check(sur.load()["note"] == "D" and sur.load()["cents"] == 5, "a Sa chosen in 🎤 Sing is the sequencer's Sa too")
except Exception as e:
    check(False, f"Sing screen: {e}")

print(f"\n{ok}/{ok + bad} ਠੀਕ · {time.time() - T0:.0f}s")
shutil.rmtree(TMP, ignore_errors=True)
os._exit(1 if bad else 0)
