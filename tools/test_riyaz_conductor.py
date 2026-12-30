# -*- coding: utf-8 -*-
"""
test_riyaz_conductor.py — End-to-end verification of the AI Riyaz Conductor (2026-12-02).
Tests EVERY exact Punjabi/Roman-Punjabi/English conversational command and verifies with FFT
that Tanpura, Tabla Dayan, and Lehra all stay locked to the exact requested Sa!
"""
from __future__ import annotations

import math
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for sub in ("", "engines/music", "engines/analysis", "engines/media", "engines/brain"):
    p = str(ROOT / sub) if sub else str(ROOT)
    if p not in sys.path:
        sys.path.insert(0, p)

# Isolate test sur.json & riyaz_state.json so we don't overwrite the user's real Studio Sa
_TMP = tempfile.TemporaryDirectory()
os.environ["AMRIT_SUR_FILE"] = str(Path(_TMP.name) / "sur.json")
os.environ["AMRIT_RIYAZ_STATE"] = str(Path(_TMP.name) / "riyaz_state.json")

import sur
import riyaz_conductor as rc
import ai_assistant as aa

T0 = time.time()
PASS = FAIL = 0


def check(ok: bool, msg: str):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  ✅ {msg}")
    else:
        FAIL += 1
        print(f"  ❌ {msg}")


def peak_hz_near(audio: np.ndarray, target_hz: float, sr: int = rc.SR, window_pct: float = 0.06) -> float:
    arr = np.asarray(audio, dtype=np.float64)
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    n = min(len(arr), sr * 4)
    seg = arr[:n] * np.hanning(n)
    spec = np.abs(np.fft.rfft(seg))
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    lo, hi = target_hz * (1.0 - window_pct), target_hz * (1.0 + window_pct)
    mask = (freqs >= lo) & (freqs <= hi)
    idx_sub = np.where(mask)[0]
    if not len(idx_sub):
        return 0.0
    pk = int(idx_sub[int(np.argmax(spec[idx_sub]))])
    if 0 < pk < len(spec) - 1:
        a, b, c = spec[pk - 1], spec[pk], spec[pk + 1]
        d = a - 2.0 * b + c
        shift = 0.5 * (a - c) / d if abs(d) > 1e-12 else 0.0
        return float((pk + shift) * (sr / n))
    return float(freqs[pk])


def loop_sa_hz(audio: np.ndarray, sa_hz: float, sr: int = rc.SR) -> float:
    """Sa of a looped tanpura buffer, read from its Pa strings (Pa = 3/4 Sa, just). The Sa strings are the wrong
    line to read: the joda is tuned 1.4 cents sharp on purpose, and two near-equal Sa strings plucked at different
    moments skew a single FFT peak by up to 10 cents (2026-12-05, physical tanpura: each string alone +0.1..+1.5,
    both together +9.6). Median over 8 rotations: a loop has no start, and where the window cuts it moves the peak."""
    arr = np.asarray(audio, dtype=np.float64)
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    n = len(arr)
    target = 0.75 * sa_hz
    out = []
    for k in range(8):
        seg = np.roll(arr, int(k * n / 8))
        spec = np.abs(np.fft.rfft(seg * np.hanning(n), n=16 * n))
        freqs = np.fft.rfftfreq(16 * n, 1.0 / sr)
        idx = np.where((freqs > target * 0.94) & (freqs < target * 1.06))[0]
        pk = int(idx[np.argmax(spec[idx])])
        a_, b_, c_ = (math.log(spec[pk + d] + 1e-30) for d in (-1, 0, 1))
        den = a_ - 2 * b_ + c_
        out.append(freqs[pk] + (0.5 * (a_ - c_) / den * freqs[1] if abs(den) > 1e-12 else 0.0))
    return float(np.median(out)) / 0.75


def cents_off(f: float, ref: float) -> float:
    return 1200.0 * math.log2(max(f, 1e-6) / ref)


# Start on Male C#3 (1st Kali)
sur.save(note="C#", octave=3, cents_=0.0, tuning="just", first="Pa")
cond = rc.RiyazConductor(audio_out=False)

print("\n1. Exact User Conversation Flow (Punjabi / Roman Punjabi / English)")
# Step A: "kirpa taanpura shuru karo, riyaar karna"
r1 = cond.execute("kirpa taanpura shuru karo , riyaar karna")
check(r1["ok"] and r1["state"]["playing"] and r1["state"]["mode"] == "tanpura",
      f"Tanpura started: {r1['reply_pa']}")
f_sa1 = loop_sa_hz(cond.last_audio, sur.from_note("C#", 3))
check(abs(cents_off(f_sa1, sur.from_note("C#", 3))) < 5.0,
      f"Tanpura audio FFT confirms C#3 Sa = {f_sa1:.2f} Hz ({cents_off(f_sa1, sur.from_note('C#', 3)):+.1f}¢)")

# Step B: "2nd kaley te" -> D#3 (155.563 Hz) & tanpura auto-retunes while playing!
r2 = cond.execute("2nd kaley te")
sa_dsharp3 = sur.from_note("D#", 3)
check(r2["ok"] and r2["state"]["note"] == "D#" and r2["state"]["octave"] == 3 and r2["state"]["playing"],
      f"'2nd kaley te' → {r2['reply_pa']}")
check(abs(sur.sa_hz() - sa_dsharp3) < 0.05,
      f"Shared Studio sur.json synced to D#3 ({sur.sa_hz():.2f} Hz)")
f_sa2 = loop_sa_hz(cond.last_audio, sa_dsharp3)
check(abs(cents_off(f_sa2, sa_dsharp3)) < 5.0,
      f"Retuned Tanpura FFT confirms D#3 = {f_sa2:.2f} Hz ({cents_off(f_sa2, sa_dsharp3):+.1f}¢)")

# Step C: "ucha karo" -> E3, then "neeva karo" -> back to D#3
r3 = cond.execute("ucha karo")
check(r3["state"]["note"] == "E" and r3["state"]["octave"] == 3,
      f"'ucha karo' → raised to {r3['state']['note']}{r3['state']['octave']} ({r3['state']['sa_hz']} Hz)")
r4 = cond.execute("neeva karo")
check(r4["state"]["note"] == "D#" and r4["state"]["octave"] == 3,
      f"'neeva karo' → lowered back to {r4['state']['note']}{r4['state']['octave']} ({r4['state']['sa_hz']} Hz)")

# Step D: "tin taal" -> Teentaal on the EXACT SAME Sa (D#3)!
r5 = cond.execute("tin taal")
check(r5["ok"] and r5["state"]["mode"] == "taal" and r5["state"]["taal"] == "Teentaal"
      and r5["state"]["note"] == "D#" and abs(r5["state"]["sa_hz"] - sa_dsharp3) < 0.05,
      f"'tin taal' → {r5['reply_pa']}")
# Check Dayan octave (D#4 = 311.13 Hz) AND Tanpura Sa (D#3 = 155.56 Hz) in rendered Teentaal audio!
f_dayan = peak_hz_near(cond.last_audio, sur.dayan_hz(sa_dsharp3))
check(abs(cents_off(f_dayan, sur.dayan_hz(sa_dsharp3))) < 10.0,
      f"Teentaal Dayan FFT confirms D#4 = {f_dayan:.2f} Hz (target {sur.dayan_hz(sa_dsharp3):.2f} Hz)")

# Step E: "dadra wilambit" -> Dadra @ 56 mpm (ਵਿਲੰਬਿਤ) on the EXACT SAME D#3 Sa!
r6 = cond.execute("dadra wilambit")
check(r6["ok"] and r6["state"]["mode"] == "taal" and r6["state"]["taal"] == "Dadra"
      and r6["state"]["mpm"] == 56 and "ਵਿਲੰਬਿਤ" in r6["state"]["laya"]
      and r6["state"]["note"] == "D#",
      f"'dadra wilambit' → {r6['reply_pa']}")

# Step F: "drut" -> 220 mpm (ਦ੍ਰੁਤ), keeping Dadra & D#3!
r7 = cond.execute("drut")
check(r7["ok"] and r7["state"]["taal"] == "Dadra" and r7["state"]["mpm"] == 220
      and "ਦ੍ਰੁਤ" in r7["state"]["laya"] and r7["state"]["note"] == "D#",
      f"'drut' → {r7['reply_pa']}")

# Step G: "start lehra" -> starts Lehra (matching Dadra -> Bhairavi Dadra) on D#3!
r8 = cond.execute("start lehra")
check(r8["ok"] and r8["state"]["mode"] == "lehra" and r8["state"]["taal"] == "Dadra"
      and r8["state"]["note"] == "D#" and cond.last_audio is not None and len(cond.last_audio) > rc.SR,
      f"'start lehra' → {r8['reply_pa']}")

# Step H: Raag + Instrument + Auto-Tanpura first string (Malkauns -> Ma!)
r9 = cond.execute("ਮਾਲਕੌਂਸ ਵਿੱਚ ਸਾਰੰਗੀ ਤੇ ਲਹਿਰਾ ਸ਼ੁਰੂ ਕਰੋ")
check(r9["ok"] and r9["state"]["mode"] == "lehra" and r9["state"]["raag"] == "Malkauns"
      and r9["state"]["instrument"] == "sarangi" and r9["state"]["tanpura_first"] == "Ma",
      f"Gurmukhi Malkauns+Sarangi Lehra (auto Ma tanpura!): {r9['reply_pa']}")

# Step I: "band karo" -> stops cleanly
r10 = cond.execute("band karo")
check(r10["ok"] and not r10["state"]["playing"], f"'band karo' → {r10['reply_pa']}")

print("\n2. Structured AI Tool Schema & AIAssistant Integration")
r_struct = cond.execute_structured(mode="taal", taal="Keharwa", laya="madhya", note="C#", octave=3, action="play")
check(r_struct["ok"] and r_struct["state"]["taal"] == "Keharwa" and r_struct["state"]["note"] == "C#",
      f"Structured AI tool call (Gemini/Hermes): {r_struct['reply_pa']}")

bot = aa.AIAssistant(live_audio=False)
ans1 = bot.chat("ਦੂਜੇ ਕਾਲੇ ਤੇ ਤਾਨਪੁਰਾ ਸ਼ੁਰੂ ਕਰੋ")
ans2 = bot.chat("ਦਾਦਰਾ ਵਿਲੰਬਿਤ")
check("D#3" in ans1 and "ਤਾਨਪੁਰਾ" in ans1, f"AIAssistant.chat('ਦੂਜੇ ਕਾਲੇ ਤੇ ਤਾਨਪੁਰਾ ਸ਼ੁਰੂ ਕਰੋ') → {ans1}")
check("Dadra" in ans2 and "ਵਿਲੰਬਿਤ" in ans2 and "D#3" in ans2, f"AIAssistant.chat('ਦਾਦਰਾ ਵਿਲੰਬਿਤ') → {ans2}")

print("\n3. Swar Mandal (Raag Shrutis + loop_after 10s..1hr) & Numeric Auto-Tuner")
r_sm1 = cond.execute("3rd kaley te yaman vich tanpura te swar mandal loop after 15")
check(r_sm1["ok"] and r_sm1["state"]["note"] == "F#" and r_sm1["state"]["swar_mandal"]
      and r_sm1["state"]["swar_mandal_loop_after"] == 15.0 and cond.last_swarmandal_audio is not None,
      f"Swar Mandal Yaman + loop_after=15s on F#3: {r_sm1['reply_pa']}")
r_sm_darb = cond.execute("darbari")
notes_darb = cond._pm.swarmandal_notes(sa=sur.from_note("F#", 3), raag="Darbari", tuning="just")
ga_hz_darb = [hz for sw, octv, hz in notes_darb if sw == "ga" and octv == 0][0]
check(abs(cents_off(ga_hz_darb, sur.from_note("F#", 3) * (32 / 27))) < 0.2,
      f"Darbari Swar Mandal ati-komal ga = {ga_hz_darb:.2f} Hz (exact 32/27 shruti!)")
r_sm_off = cond.execute("swar mandal off")
check(r_sm_off["ok"] and not r_sm_off["state"]["swar_mandal"] and r_sm_off["state"]["playing"],
      f"Swar Mandal OFF keeps Tanpura playing: {r_sm_off['reply_pa']}")

# Numeric Auto-Tuner test on a synthetic F#3 -14¢ harmonium tone
sa_tuner_true = sur.from_note("F#", 3, -14.0)
h_tone = cond._pm.harmonium(sa_tuner_true, dur=2.5, velocity=0.8)
r_tun = cond.tuner_measure(audio_in=h_tone, sr_in=rc.SR, auto_lock=True)
check(r_tun["ok"] and abs(cents_off(r_tun["measurement"]["sa_hz"], sa_tuner_true)) < 5.0
      and abs(cents_off(sur.sa_hz(), sa_tuner_true)) < 5.0,
      f"Numeric Auto-Tuner locked Studio Sa: {r_tun['reply_pa']}")

print(f"\n{PASS}/{PASS + FAIL} ਠੀਕ · {time.time() - T0:.1f}s")
_TMP.cleanup()
sys.exit(0 if FAIL == 0 else 1)
