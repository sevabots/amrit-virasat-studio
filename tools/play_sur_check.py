# -*- coding: utf-8 -*-
"""
play_sur_check.py — Live 3-stage sur check through RiyazConductor:
  1. Tanpura (C#3 · 1st Kali) — 12s
  2. Tabla Teentaal (same C#3 Sa) — 14s
  3. Lehra Yaman · Teentaal on Sarangi (same C#3 Sa) — 16s
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engines" / "music"))
import riyaz_conductor as rc

cond = rc.RiyazConductor(audio_out=True)

stages = [
    ("1st kaley te male tanpura shuru karo", 12),
    ("tin taal", 14),
    ("yaman vich sarangi te lehra start karo", 16),
]

try:
    for cmd, secs in stages:
        res = cond.execute(cmd)
        print(f"▶ ({secs}s) {res['reply_pa']}", flush=True)
        time.sleep(secs)
finally:
    res = cond.stop()
    print(f"■ {res['reply_pa']}", flush=True)
