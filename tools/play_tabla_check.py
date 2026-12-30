# -*- coding: utf-8 -*-
"""18s live Teentaal Tabla check on C#4 (277.2 Hz):
  - 9s SOLO Teentaal (140 mpm) so you hear the crisp Bayan + Dayan + Chanti clearly
  - 10s Teentaal + Precision Tanpura locked on the exact same C#4 Sa!
"""
import sys, time
from pathlib import Path
import sounddevice as sd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engines" / "music"))
import sur, lehra as leh, riyaz_conductor as rc

sa = sur.from_note("C#", 4)
print("▶ Part 1 (9s) SOLO Teentaal Tabla (Dayan tuned to C#4 = 277.2 Hz, 140 mpm)", flush=True)
y_solo = leh.render_taal("Teentaal", mpm=140, avartans=2, sa=sa, tanpura=False, loop=True)
sd.play(y_solo, 44100)
time.sleep(9)
sd.stop()

time.sleep(0.8)

cond = rc.RiyazConductor(audio_out=True)
try:
    r = cond.execute("C#4 tin taal 140 mpm")
    cond.execute("swar mandal off")
    print(f"▶ Part 2 (11s) Teentaal + Tanpura (same C#4 Sa): {r['reply_pa']}", flush=True)
    time.sleep(11)
finally:
    r = cond.stop()
    print(f"■ {r['reply_pa']}", flush=True)
