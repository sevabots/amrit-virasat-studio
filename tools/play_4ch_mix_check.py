# -*- coding: utf-8 -*-
"""27s live 4-Channel Independent Stereo Mixer verification on C#4 (277.2 Hz):
  0-6s:   Ch1 Tanpura ONLY
  6-13s:  + Ch2 Tabla Teentaal (140 mpm) — Tanpura untouched!
  13-21s: + Ch3 Harmonium Lehra (Yaman, exact Sam-locked!) — Tanpura & Tabla untouched!
  21-27s: + Ch4 Swar Mandal (Yaman, clean single sweep with loop_after=15s)
"""
import sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engines" / "music"))
import riyaz_conductor as rc

cond = rc.RiyazConductor(audio_out=True)
try:
    cond.execute_structured(note="C#", octave=4, cents=0.0, raag="Yaman", taal="Teentaal",
                            mpm=140, instrument="harmonium", action="update")
    cond.set_channel_volume("tanpura", 0.78)
    cond.set_channel_volume("tabla", 0.80)
    cond.set_channel_volume("lehra", 0.58)
    cond.set_channel_volume("swar_mandal", 0.42)

    print("▶ 0-6s:   Ch1 🪕 Tanpura ONLY (C#4, 3.45s cycle)", flush=True)
    cond.set_channel_enabled("tanpura", True)
    time.sleep(6)

    print("▶ 6-13s:  + Ch2 🪘 Tabla Teentaal (140 mpm, Bayan L / Dayan R)", flush=True)
    cond.set_channel_enabled("tabla", True)
    time.sleep(7)

    print("▶ 13-21s: + Ch3 🎹 Harmonium Lehra (Yaman, exact Sam-locked!)", flush=True)
    cond.set_channel_enabled("lehra", True)
    time.sleep(8)

    print("▶ 21-27s: + Ch4 🎼 Swar Mandal (Yaman, clean sweep over mix)", flush=True)
    cond.state["swar_mandal_loop_after"] = 15.0
    cond.set_channel_enabled("swar_mandal", True)
    time.sleep(6)
finally:
    res = cond.stop()
    print(f"■ {res['reply_pa']}", flush=True)
