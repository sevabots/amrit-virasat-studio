# -*- coding: utf-8 -*-
"""16s live tuned Miraj Tanpura check on C#4 (277.2 Hz — exact same Sa as live reference)."""
import sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engines" / "music"))
import riyaz_conductor as rc

cond = rc.RiyazConductor(audio_out=True)
try:
    r = cond.execute("C#4 tanpura shuru karo")
    print(f"▶ (16s) {r['reply_pa']}", flush=True)
    time.sleep(16)
finally:
    r = cond.stop()
    print(f"■ {r['reply_pa']}", flush=True)
