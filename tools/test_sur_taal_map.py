# -*- coding: utf-8 -*-
"""
test_sur_taal_map.py — Tests for 22-shruti tuning, sub-semitone multipitch Sa detection,
harmonium auto-tuner, multi-band Bayan/Dayan taal & Sam detection, meend-aware intonation,
and jawari tanpura upgrades (2026-12-02).
"""
from __future__ import annotations

import math
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for sub in ("", "engines/music", "engines/analysis", "engines/media"):
    p = str(ROOT / sub) if sub else str(ROOT)
    if p not in sys.path:
        sys.path.insert(0, p)

import sur
import pitch_live as pl
import instrument_engine as ie
import sur_taal_map as stm
import lehra as leh
import raag_engine as re_eng
import amrit_analyzer as aa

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


def cents_err_mod_oct(f_est: float, f_true: float) -> float:
    c = 1200.0 * math.log2(f_est / f_true)
    return ((c + 600.0) % 1200.0) - 600.0


def cents_err_abs(f_est: float, f_true: float) -> float:
    return 1200.0 * math.log2(f_est / f_true)


def synth_vocal_phrase(sa_hz: float, swars_ratios: list[float], dur_each: float = 0.7,
                       sr: int = 22050, vibrato_cents: float = 8.0) -> np.ndarray:
    parts = []
    for r in swars_ratios:
        f = sa_hz * r
        n = int(dur_each * sr)
        t = np.arange(n) / sr
        vib = 2.0 ** ((vibrato_cents * np.sin(2 * np.pi * 5.2 * t)) / 1200.0)
        ph = 2 * np.pi * f * np.cumsum(vib) / sr
        sig = (1.0 * np.sin(ph) + 0.55 * np.sin(2 * ph) + 0.30 * np.sin(3 * ph) + 0.12 * np.sin(4 * ph))
        env = np.clip(t / 0.04, 0, 1) * np.clip((dur_each - t) / 0.05, 0, 1)
        parts.append((sig * env).astype(np.float32))
    return np.concatenate(parts)


print("\n1. 22-Shruti & Raag-Specific Microtonal Intonation (sur.py)")
check(len(sur.SHRUTIS_22) == 22, f"SHRUTIS_22 has exactly 22 shrutis")
ga_5 = 1200 * math.log2(sur.ratio("ga", "just"))
ga_darbari = 1200 * math.log2(sur.ratio("ga", "just", raag="Darbari"))
check(abs((ga_darbari - ga_5) - (-21.51)) < 0.2,
      f"Darbari ati-komal ga = {ga_darbari:.2f}¢ vs 5-limit {ga_5:.2f}¢ (Δ={ga_darbari - ga_5:+.2f}¢)")
ma_todi = 1200 * math.log2(sur.ratio("ma", "just", raag="Todi"))
check(abs(ma_todi - 609.78) < 0.2, f"Todi tivra-tar Ma = {ma_todi:.2f}¢ (64/45)")
check(sur.tolerance_cents("Sa", "tanpura") == 12.0, "Achal Sa has tight ±12¢ tolerance")
check(sur.tolerance_cents("ga", "tanpura", raag="Darbari") == 25.0,
      "Darbari andolan ga has wider ±25¢ tolerance")
ns_darbari = sur.nearest_swar(138.59 * (32 / 27), sa=138.59, tuning="just", raag="Darbari")
check(ns_darbari["name"] == "ga" and abs(ns_darbari["off"]) < 0.2,
      f"nearest_swar Darbari ga: {ns_darbari['name']} {ns_darbari['off']:+.1f}¢ ({ns_darbari['shruti']['name']})")

print("\n2. Sub-Semitone Multipitch Sa Detection & Harmonium Auto-Tuner")
pm = ie.PhysicalModels(seed=42)
SR_IE = ie.SR

# 2a. Male Sa C#3 -30¢ (136.21 Hz) — Tanpura (Pa) + Vocal singing Yaman phrases
sa_male = sur.from_note("C#", 3, -30.0)
tanp_m = np.tile(pm.tanpura(sa_male, "Pa", dur=4.0, velocity=0.7), 3)
voc_m = synth_vocal_phrase(sa_male, [1.0, 9/8, 5/4, 45/32, 3/2, 5/4, 9/8, 1.0, 15/8/2, 1.0, 3/2, 1.0],
                           dur_each=1.0, sr=SR_IE)
n_m = min(len(tanp_m), len(voc_m))
mix_m = 0.55 * tanp_m[:n_m] + 0.45 * voc_m[:n_m]
res_m = stm.detect_tonic_multipitch(mix_m, SR_IE)
err_m = cents_err_abs(res_m["sa_hz"], sa_male)
check(abs(err_m) <= 6.0,
      f"Male Sa C#3 -30¢ ({sa_male:.2f} Hz) → detected {res_m['sa_hz']:.2f} Hz ({res_m['note_full']} {res_m['cents']:+.1f}¢, err {err_m:+.1f}¢, conf {res_m['confidence']})")

# 2b. Female Sa G#3 +18¢ (209.82 Hz) — Tanpura (Pa) + Vocal
sa_fem = sur.from_note("G#", 3, +18.0)
tanp_f = np.tile(pm.tanpura(sa_fem, "Pa", dur=4.0, velocity=0.7), 3)
voc_f = synth_vocal_phrase(sa_fem, [1.0, 5/4, 3/2, 5/3, 3/2, 5/4, 9/8, 1.0, 4/3, 1.0], dur_each=1.0, sr=SR_IE)
n_f = min(len(tanp_f), len(voc_f))
mix_f = 0.55 * tanp_f[:n_f] + 0.45 * voc_f[:n_f]
res_f = stm.detect_tonic_multipitch(mix_f, SR_IE)
err_f = cents_err_abs(res_f["sa_hz"], sa_fem)
check(abs(err_f) <= 6.0,
      f"Female Sa G#3 +18¢ ({sa_fem:.2f} Hz) → detected {res_f['sa_hz']:.2f} Hz ({res_f['note_full']} {res_f['cents']:+.1f}¢, err {err_f:+.1f}¢)")

# 2c. Malkauns (Pa-varjit, Tanpura first string = Ma) at D3 -15¢
sa_mk = sur.from_note("D", 3, -15.0)
tanp_mk = np.tile(pm.tanpura(sa_mk, "Ma", dur=4.0, velocity=0.75), 3)
voc_mk = synth_vocal_phrase(sa_mk, [1.0, 6/5, 4/3, 8/5, 16/9, 2.0, 16/9, 8/5, 4/3, 6/5, 1.0],
                            dur_each=1.0, sr=SR_IE)
n_mk = min(len(tanp_mk), len(voc_mk))
mix_mk = 0.60 * tanp_mk[:n_mk] + 0.40 * voc_mk[:n_mk]
res_mk = stm.detect_tonic_multipitch(mix_mk, SR_IE)
err_mk = cents_err_mod_oct(res_mk["sa_hz"], sa_mk)
check(abs(err_mk) <= 8.0,
      f"Malkauns (no Pa, Ma tanpura) D3 -15¢ ({sa_mk:.2f} Hz) → detected {res_mk['sa_hz']:.2f} Hz (mod-oct err {err_mk:+.1f}¢)")

# 2d. Harmonium Auto-Tuner on a 2.5s held Sa + Pa chord at D#3 -22¢
sa_harm = sur.from_note("D#", 3, -22.0)
h_sa = pm.harmonium(sa_harm, dur=2.5, velocity=0.8)
h_pa = pm.harmonium(sa_harm * (2 ** (7 / 12)), dur=2.5, velocity=0.45)
h_mix = 0.7 * h_sa + 0.3 * h_pa
res_h = stm.detect_harmonium_sa(h_mix, SR_IE)
err_h = cents_err_abs(res_h["sa_hz"], sa_harm)
check(abs(err_h) <= 7.0,
      f"Harmonium Auto-Tuner D#3 -22¢ ({sa_harm:.2f} Hz) → {res_h['sa_hz']:.2f} Hz (err {err_h:+.1f}¢)")

print("\n3. Live Pitch Tracker: JI Fix, SwarLock Hysteresis, and Meend Separation")
sa_test = 138.59
# Pure Just Intonation Ga (5/4 = 386.31¢) and Dha (5/3 = 884.36¢)
ga_res = pl.swar_of(sa_test * (5 / 4), sa_test, tuning="just")
dha_res = pl.swar_of(sa_test * (5 / 3), sa_test, tuning="just")
check(ga_res["name"] == "Ga" and abs(ga_res["off"]) < 0.2,
      f"Pure JI Ga judged against 'just': {ga_res['off']:+.1f}¢ (was -13.7¢ flat before fix!)")
check(dha_res["name"] == "Dha" and abs(dha_res["off"]) < 0.2,
      f"Pure JI Dha judged against 'just': {dha_res['off']:+.1f}¢ (was -15.6¢ flat before fix!)")

# SwarLock spatial hysteresis (oscillating ±8¢ around the 50¢ midpoint between Sa and re)
lock = pl.SwarLock(hysteresis_cents=25.0)
s1 = lock.update(sa_test * 2 ** (42 / 1200), sa_test, tuning="equal")
s2 = lock.update(sa_test * 2 ** (56 / 1200), sa_test, tuning="equal")  # only 12¢ closer to re (<25¢ hyst)
s3 = lock.update(sa_test * 2 ** (70 / 1200), sa_test, tuning="equal")  # 40¢ closer to re (>25¢ hyst)
check(s1["name"] == "Sa" and s2["name"] == "Sa" and s3["name"] == "re",
      f"SwarLock 25¢ spatial hysteresis: 42¢→{s1['name']}, 56¢→{s2['name']} (no flicker!), 70¢→{s3['name']}")

# Meend/Gamak glide separation: hold Sa (1.5s) → smooth glide Sa→Pa (0.8s) → hold Pa (1.5s)
sr_v = 22050
t_s1 = np.arange(int(1.5 * sr_v)) / sr_v
t_g = np.arange(int(0.8 * sr_v)) / sr_v
t_s2 = np.arange(int(1.5 * sr_v)) / sr_v
f_s1 = np.full_like(t_s1, sa_test)
f_g = sa_test * (1.5 ** (t_g / 0.8))  # 702¢ in 0.8s ≈ 877¢/s meend!
f_s2 = np.full_like(t_s2, sa_test * 1.5)
f_all = np.concatenate([f_s1, f_g, f_s2])
y_meend = np.sin(2 * np.pi * np.cumsum(f_all) / sr_v).astype(np.float32) * 0.5
pts = pl.track(y_meend, sr_v)
summ = pl.summary(pts, sa_test, tuning="just")
check(summ["meend_count"] >= 1 and summ["on_share"] >= 0.90,
      f"Meend excluded from errors: on_share={summ['on_share']*100:.0f}%, meend_count={summ['meend_count']}, stability=±{summ['stability_cents']}¢")

print("\n4. Multi-Band Indian Percussion Taal & Sam Detection")
# Render real Virasat tabla thekas via lehra.render_taal
y_keh = leh.render_taal("Keharwa", mpm=140, avartans=6, sa=sa_male, tanpura=True)
t_keh = stm.detect_taal_multiband(y_keh, SR_IE)
check(abs(t_keh["mpm"] - 140.0) <= 6.0 or abs(t_keh["mpm"] - 70.0) <= 4.0,
      f"Keharwa @ 140 mpm → tempo {t_keh['mpm']} mpm, taal={t_keh['taal']}, sam_count={len(t_keh['sam_times'])}, conf={t_keh['confidence']}")
check(t_keh["taal"] in ("Keharwa", "Teentaal") and len(t_keh["sam_times"]) >= 2,
      f"Keharwa 8/16-cycle & Sam timestamps found: {t_keh['sam_times'][:4]}")

y_dad = leh.render_taal("Dadra", mpm=120, avartans=8, sa=sa_male, tanpura=True)
t_dad = stm.detect_taal_multiband(y_dad, SR_IE)
check(abs(t_dad["mpm"] - 120.0) <= 6.0,
      f"Dadra @ 120 mpm → tempo {t_dad['mpm']} mpm, taal={t_dad['taal']}, top3={[x['taal'] for x in t_dad['top3']]}")

# Honesty gate on pure vocal (no tabla)
t_alaap = stm.detect_taal_multiband(voc_m, SR_IE)
check(t_alaap["taal"] == "No rhythm / Alaap" and t_alaap["confidence"] == 0.0,
      f"Alaap (no percussion) honesty gate → {t_alaap['taal']} (perc_ratio={t_alaap['percussive_ratio']})")

print("\n5. Unified Sur-Taal Map + Raag Engine + AmritAnalyzer Integration")
full_map = stm.analyze_recording(mix_m, sr=SR_IE)
check(full_map["schema"] == "sur_taal_map_v1" and abs(cents_err_abs(full_map["sa"]["sa_hz"], sa_male)) <= 6.0,
      f"Unified SurTaalMap: Sa={full_map['sa']['sa_hz']} Hz ({full_map['sa']['note_full']} {full_map['sa']['cents']:+.1f}¢), tuning={full_map['tuning']}, raag={full_map['raag']['top']}")

with tempfile.TemporaryDirectory() as td:
    mp_path = Path(td) / "map.json"
    stm.save_map(full_map, mp_path)
    loaded = stm.load_map(mp_path)
    check(loaded["sa"]["sa_hz"] == full_map["sa"]["sa_hz"], "SurTaalMap JSON save/load round-trip exact")

r3 = re_eng.identify(mix_m, SR_IE)
check(abs(cents_err_abs(r3["sa_hz"], sa_male)) <= 8.0,
      f"raag_engine.identify() preserves sub-semitone Sa: {r3['sa_hz']} Hz (err {cents_err_abs(r3['sa_hz'], sa_male):+.1f}¢)")

an = aa.AmritAnalyzer(sa_note="auto")
an_res = an.analyze(mix_m, sr=SR_IE)
check(abs(cents_err_abs(an_res["sa_freq_hz"], sa_male)) <= 8.0,
      f"AmritAnalyzer(sa_note='auto') auto-detected Sa: {an_res['sa_freq_hz']:.2f} Hz ({an_res['sa_note']})")

print(f"\n{PASS}/{PASS + FAIL} ਠੀਕ · {time.time() - T0:.1f}s")
sys.exit(0 if FAIL == 0 else 1)
