# -*- coding: utf-8 -*-
"""Clean separated listening check on F#3 (3rd Kali = 185.0 Hz):
  1. 10s SOLO Tanpura (zero Swar Mandal)
  2. 1.5s silence
  3. SOLO Swar Mandal — Raag Yaman (1 clean sweep + full ring-out)
  4. 1.5s silence
  5. SOLO Swar Mandal — Raag Darbari (ati-komal ga/dha, 1 clean sweep + full ring-out)
"""
import sys, time
from pathlib import Path
import sounddevice as sd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engines" / "music"))
import sur
import instrument_engine as ie
import riyaz_conductor as rc

SR = ie.SR
sa = sur.from_note("F#", 3)
pm = ie.PhysicalModels(seed=7)

# Part 1: SOLO Tanpura
cond = rc.RiyazConductor(audio_out=True)
try:
    r = cond.execute("3rd kaley te male tanpura shuru karo")
    cond.execute("swar mandal off")
    print(f"▶ Part 1 (10s) SOLO Tanpura: {r['reply_pa']}", flush=True)
    time.sleep(10)
finally:
    cond.stop()

time.sleep(1.5)

# Part 2: SOLO Swar Mandal — Raag Yaman
print("▶ Part 2: SOLO Swar Mandal — Raag Yaman (F#3, no Tanpura)", flush=True)
y_yaman = pm.swarmandal(sa=sa, raag="Yaman", tuning="just", direction="down",
                        step_ms=185.0, loop_after=0.0, velocity=0.62)
sd.play(y_yaman, SR)
sd.wait()

time.sleep(1.5)

# Part 3: SOLO Swar Mandal — Raag Darbari
print("▶ Part 3: SOLO Swar Mandal — Raag Darbari (F#3, ati-komal ga/dha, no Tanpura)", flush=True)
y_darb = pm.swarmandal(sa=sa, raag="Darbari", tuning="just", direction="down",
                       step_ms=185.0, loop_after=0.0, velocity=0.62)
sd.play(y_darb, SR)
sd.wait()

print("■ Done — all 3 solo checks finished cleanly.", flush=True)
