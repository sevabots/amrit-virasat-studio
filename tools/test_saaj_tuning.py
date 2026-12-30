# -*- coding: utf-8 -*-
"""
test_saaj_tuning.py — every pitched instrument measured over three octaves, at a male and a female Sa (2026-11-26)

What it checks, by measuring the sound (FFT of each note), not by reading the code:
  1. harmonium, casio, guitar, mandolin, sitar, tumbi, sarangi, violin, bansuri, algoze, bass: 37 notes each,
     mandra Sa … two octaves above Sa, at Sa = C#3 −12¢ and Sa = G#3: every note within 3¢ (harmonium 6¢:
     its two reeds sit ±2.4¢ either side of the note by design; mandolin 5¢, its two strings a course likewise)
  2. the algoza's second flute on Sa (it was stuck at C5)
  3. the tanpura strings and the tabla's dayan on Sa
  4. the Sequencer / Piano Roll: a note moved an octave keeps its length (the model makes it again, no stretching);
     a drum is still stretched
  5. the Piano Roll's Pa is Pa (it was played twice over: 1400 cents instead of 700)
  6. sarangi, violin and algoza are in the Sequencer kit and the instrument list
  7. a MIDI keyboard: each key its own pitch, a held harmonium note holds, a let-go note stops
  8. Arrange note tracks: Studio instruments on the project's Sa
Run: .venv/bin/python tools/test_saaj_tuning.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="saaj_"))
os.environ["AMRIT_SUR_FILE"] = str(TMP / "sur.json")
_R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401
import numpy as np  # noqa: E402
import sur  # noqa: E402
import instrument_engine as IE  # noqa: E402

SR = IE.SR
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


def peak_near(y, f, a=0.06, b=0.6, win=100):
    """The strongest partial within ±win cents of f (the note's fundamental), with parabolic interpolation."""
    y = np.asarray(y[int(a * SR):int(b * SR)], float)
    n = 1 << 19
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y)), n=n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    m = np.where((fr > f * 2 ** (-win / 1200)) & (fr < f * 2 ** (win / 1200)))[0]
    j = m[np.argmax(Y[m])]
    al, be, ga = Y[j - 1], Y[j], Y[j + 1]
    return (j + 0.5 * (al - ga) / (al - 2 * be + ga)) * fr[1]


def cents(a, b):
    return 1200 * np.log2(a / b)


MELODIC = ["harmonium", "casio", "guitar", "mandolin", "sitar", "tumbi", "sarangi", "violin", "bansuri", "algoze", "bass"]
LIMIT = {"harmonium": 6.0, "mandolin": 5.0}   # two reeds / two strings a course, ±2.2–2.4¢ around the note by design

print("\n1–3. Every note of every pitched instrument, at two Sa")
for note, octv, c in (("C#", 3, -12), ("G#", 3, 0)):
    sur.save(note=note, octave=octv, cents_=c)
    sa = sur.sa_hz()
    bank = IE.InstrumentBank(seed=1)
    for inst in MELODIC:
        worst = (0.0, 0)
        for st in range(-12, 25):
            f = sa * 2 ** (st / 12) / (2 if inst == "bass" else 1)
            e = cents(peak_near(bank.play(inst, freq=f, dur=1.0), f), f)
            if abs(e) > abs(worst[0]):
                worst = (float(e), st)
        lim = LIMIT.get(inst, 3.0)
        check(abs(worst[0]) <= lim, f"Sa {note}{octv}: {inst:9s} 37 notes, worst {worst[0]:+.1f}¢ (at {worst[1]:+d}) ≤ {lim:.0f}¢")
    y = bank.play("algoze", freq=sa * 2 * 2 ** (7 / 12), dur=1.0)
    d = peak_near(y, sa * 2, win=60)
    check(abs(cents(d, sa * 2)) <= 3, f"Sa {note}{octv}: algoza's second flute on Sa: {d:.1f} Hz ({cents(d, sa * 2):+.1f}¢)")
    tan = [cents(peak_near(bank.play("tanpura", stroke=s, dur=2.0), w, 0.1, 1.5), w)
           for s, w in (("Pa", sa * 3 / 4), ("Sa1", sa), ("Sa_low", sa / 2))]
    dh = sur.dayan_hz(sa)
    na = cents(peak_near(bank.play("tabla", stroke="Na"), dh, 0.01, 0.4), dh)
    check(max(map(abs, tan)) < 1 and abs(na) < 1, f"Sa {note}{octv}: tanpura Pa / Sa / low Sa and the dayan on Sa (worst {max(map(abs, tan + [na])):.1f}¢)")

print("\n4–5. Sequencer and Piano Roll")
sur.save(note="C#", octave=3, cents_=-12)
sa = sur.sa_hz()
import realtime_engine as RE  # noqa: E402
eng = RE.RealtimeEngine()
eng.load_kit()
for inst in ("harmonium", "sitar", "violin"):
    base = eng.samples[inst]
    up, down = eng._get_pitched_buf(inst, 12), eng._get_pitched_buf(inst, -12)
    fu = peak_near(up, sa * 2 * (2 if inst == "violin" else 1), 0.06, 0.6)
    check(len(up) == len(base) == len(down) and abs(cents(fu, sa * 2 * (2 if inst == "violin" else 1))) < 3,
          f"{inst}: an octave up / down keeps its length ({len(base)} samples) and is in tune ({cents(fu, sa * 2 * (2 if inst == 'violin' else 1)):+.1f}¢)")
check(len(eng._get_pitched_buf("tabla", 12)) < len(eng.samples["tabla"]) * 0.6, "a drum (tabla) is still stretched, as before")
eng.load_pattern({"harmonium": [1, 0, 0, 0]}, bpm=60, step_pitches={"harmonium": [7, None, None, None]},
                 step_bols={"harmonium": ["Pa", None, None, None]})
time.sleep(0.5)
y = eng.bounce(bars=0.25)[:, 0]
seg = y[int(0.1 * SR):int(0.6 * SR)]
n = 1 << 19
Y = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n=n))
fr = np.fft.rfftfreq(n, 1 / SR)
m = (fr > 80) & (fr < 1000)
heard = fr[np.argmax(Y * m)]
check(abs(cents(heard, sa) - 700) < 5, f"Piano Roll Pa (pitch 7 + label 'Pa') is heard {cents(heard, sa):.0f}¢ above Sa (was 1400)")
check(IE.step_bol("Pa", 7) == "Sa" and IE.step_bol("Pa", None) == "Pa" and IE.step_bol("Maj", 4) == "Maj",
      "a swar name next to a pitch is a label; a bol with no pitch still sets the pitch")
eng.load_pattern({"violin": [1, 0, 1, 0]}, step_pitches={"violin": [0, None, 5, None]}, step_bols={})
time.sleep(1.0)
check(("violin", 5.0) in eng._pitch_cache, "the notes a pattern needs are made before it plays (in the background)")

print("\n6. Sarangi, violin and algoza in the Sequencer")
kit = IE.InstrumentBank(seed=2).export_sequencer_kit(str(TMP / "sounds"))
names = {Path(p).stem for p in kit}
check({"sarangi", "violin", "algoze"} <= names, f"the kit has sarangi, violin, algoze ({len(kit)} sounds)")
src = (_R / "main_v5.py").read_text(encoding="utf-8")
check(all(f'"id": "{k}"' in src for k in ("sarangi", "violin", "algoze")) and '"violin", "sitar"' in src,
      "they are in the instrument list and the Piano Roll's instruments")
import lehra as LH  # noqa: E402
lh = LH.parse("raag: Yaman\ntaal: Dadra\n| S - - | P - - |\n")
yv = LH.render(lh, 60, 1, "violin", tabla=False, tanpura=False, loop=False)
fv = peak_near(yv, sa * 2, 0.3, 2.7)                     # below G3 the violin plays an octave up
check(abs(cents(fv, sa * 2)) < 3, f"🪘 ਲਹਿਰਾ with violin: Sa {fv:.1f} Hz (an octave up, under the violin's G3)")

print("\n7. A MIDI keyboard")
import midi_io  # noqa: E402


class Msg:
    def __init__(self, type_, note, velocity=100, channel=0):
        self.type, self.note, self.velocity, self.channel = type_, note, velocity, channel


bank = IE.InstrumentBank(seed=3)
live = midi_io.MidiLive(eng, "harmonium", bank=bank)
check(abs(cents(live.note_hz(49), sa)) < 0.01 and abs(cents(live.note_hz(55), sa * 2 ** (6 / 12))) < 0.01,
      f"the C#3 key is Sa ({live.note_hz(49):.2f} Hz) and G3 is tivra Ma (it played Sa before)")
eng.voices = []
live.handle(Msg("note_on", 56))
eng.render_block(256)
v = [x for x in eng.voices if x.inst == "harmonium@56"]
check(v and len(v[0].buf) >= int(7.5 * SR), f"a held harmonium key holds ({len(v[0].buf) / SR:.1f} s available)")
live.handle(Msg("note_off", 56))
for _ in range(20):
    eng.render_block(256)
check(not [x for x in eng.voices if x.inst == "harmonium@56"], "let go: it stops within 0.12 s")
live2 = midi_io.MidiLive(eng, "harmonium", bank=bank, sa_midi=60)
check(abs(cents(live2.note_hz(60), sa)) < 0.01, "sa_midi=60 still makes C4 the Sa (a movable Sa) when asked")

print("\n8. Arrange note tracks")
import arrange as ar  # noqa: E402
p = ar.new_project("t")
check(p["sa_midi"] == 49 and abs(p["tune_cents"] + 12) < 0.5, f"a new song starts on the Studio's Sa (sa_midi {p['sa_midi']}, {p['tune_cents']:+.1f}¢)")
for inst in ("sarangi", "violin", "sitar", "harmonium_studio"):
    y = ar.render_notes([{"pitch": 49 + 7, "start": 0, "length": 2, "vel": 0.8}], 120, inst, 2.0, ar.SR,
                        p["tune_cents"], p["sa_midi"])[:, 0]
    f = peak_near(y, sa * 2 ** (7 / 12), 0.1, 0.9)
    check(abs(cents(f, sa * 2 ** (7 / 12))) < 3, f"Arrange {inst}: ਪ = {f:.2f} Hz ({cents(f, sa * 2 ** (7 / 12)):+.1f}¢ from equal-tempered Pa on the Studio Sa)")
old = ar.render_notes([{"pitch": 60, "start": 0, "length": 1, "vel": 0.8}], 120, "harmonium", 1.0)[:, 0]
check(abs(cents(peak_near(old, 261.63, 0.05, 0.45), 261.63)) < 1, "an old project (no tune_cents) still plays C4 at 261.6 Hz")

print(f"\n{ok}/{ok + bad} ਠੀਕ · {time.time() - T0:.0f}s")
os._exit(1 if bad else 0)
