#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
miyaar_gate.py — 🔒 Permanent Golden Quality Gate ("ਮਿਆਰ ਗੇਟ") for Amrit Virasat Audio
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Enforces strict quantitative clarity standards on EVERY instrument, EVERY Tabla bol,
EVERY Lehra swar, and the COMBINED mix — so NO future edit can ever re-introduce mud,
drowned Dayan, buried Tanpura, or out-of-tune swars!

Run before & after ANY audio change:
  cd ~/Amrit_Virasat && .venv/bin/python tools/miyaar_gate.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parents[1]
for sub in ("engines/music", "engines/analysis", "engines/media"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import instrument_engine as ie  # noqa: E402
import lehra as L  # noqa: E402
import pro_saaj_engine as pse  # noqa: E402
import riyaz_conductor as rc  # noqa: E402
import sur  # noqa: E402

SR = 44100


def _band_db(y: np.ndarray, lo: float, hi: float) -> float:
    m = y.mean(axis=1) if y.ndim > 1 else y
    spec = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1.0 / SR)
    tot = float(spec.sum()) + 1e-12
    e = float(spec[(f >= lo) & (f < hi)].sum())
    return 10.0 * math.log10(e / tot + 1e-12)


def _peak_hz_near(y: np.ndarray, target_hz: float, tol_cents: float = 80.0) -> tuple[float, float]:
    m = y.mean(axis=1) if y.ndim > 1 else y
    n = max(len(m) * 2, 131072)
    win = np.hanning(len(m))
    spec = np.abs(np.fft.rfft(m * win, n=n))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    lo = target_hz * (2.0 ** (-tol_cents / 1200.0))
    hi = target_hz * (2.0 ** (+tol_cents / 1200.0))
    idxs = np.where((f >= lo) & (f <= hi))[0]
    k = int(idxs[int(np.argmax(spec[idxs]))])
    # Parabolic sub-bin interpolation for < 0.1¢ accuracy
    if 0 < k < len(spec) - 1:
        a, b, c = math.log(spec[k - 1] + 1e-12), math.log(spec[k] + 1e-12), math.log(spec[k + 1] + 1e-12)
        denom = a - 2.0 * b + c
        delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
        k_interp = k + float(np.clip(delta, -0.5, 0.5))
    else:
        k_interp = float(k)
    pk_f = k_interp * SR / n
    cents = 1200.0 * math.log2(pk_f / target_hz)
    return pk_f, cents


def main():
    sa = sur.from_note("C#", 3)  # 138.591 Hz (Kali 1)
    dayan_sa = sur.dayan_hz(sa)  # 277.183 Hz (C#4)
    passed = 0
    total = 0

    def check(cond: bool, msg: str):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
            print(f"  ✅ {msg}")
        else:
            print(f"  ❌ FAIL: {msg}")
            raise AssertionError(msg)

    print("1. GATE 1 — Solo Tanpura Miyaar (Exact User-Approved 'Asli Sur')")
    cond = rc.RiyazConductor(audio_out=False)
    cond.state.update({"note": "C#", "octave": 3, "cents": 0.0, "sa_hz": sa, "tanpura_first": "Pa",
                       "tanpura2_on": True, "tanpura2_first": "Pa", "room_wet": 0.0})
    tp = cond._render_tanpura()

    def _string_alone(mask, target):
        # Each string measured on its own (2026-12-04). Two Sa strings at the same pitch plucked at different
        # moments tilt the spectral line of one 3.43 s loop: the mix read +2.4 cents (classic) and +3.4 (open)
        # while every single string reads 0.00 cents. The strings' tuning is what this gate is about.
        keep = cond.state.get("tanpura2_on", True)
        cond.state.update({"_tanpura_mask": mask, "tanpura2_on": False})   # one pluck of one string per loop
        try:
            return _peak_hz_near(cond._render_tanpura(), target)
        finally:
            cond.state.pop("_tanpura_mask", None)
            cond.state["tanpura2_on"] = keep
    f_sa, c_sa = _string_alone((0, 1, 0, 0), sa)
    f_pa, c_pa = _string_alone((1, 0, 0, 0), sa * 0.75)
    f_kh, c_kh = _string_alone((0, 0, 0, 1), sa * 0.50)
    check(abs(c_sa) <= 2.5, f"Tanpura Sa = {f_sa:.2f} Hz ({c_sa:+.1f}¢ ≤ ±2.5¢)")
    check(abs(c_pa) <= 2.5, f"Tanpura Pa = {f_pa:.2f} Hz ({c_pa:+.1f}¢ ≤ ±2.5¢)")
    check(abs(c_kh) <= 2.5, f"Tanpura Kharaj = {f_kh:.2f} Hz ({c_kh:+.1f}¢ ≤ ±2.5¢)")
    jawari = _band_db(tp, 500, 4000)
    check(jawari >= -9.0, f"Tanpura Jawari/Silk clarity (500–4kHz) = {jawari:+.1f} dB (≥ -9.0 dB)")
    stereo_diff = float(np.mean(np.abs(tp[:, 0] - tp[:, 1])))
    check(stereo_diff > 0.02, f"Tanpura Wide Stereo active (L-R diff = {stereo_diff:.3f})")

    print("\n2. GATE 2 — Every Single Tabla Bol Miyaar (Bol-by-Bol Clarity & Tuning)")
    tb_bank = pse.ProTablaBank(sa_hz=sa)
    for bol in ("Dha", "Dhin"):
        s = tb_bank.hit(bol, 0.90)
        b_lo = _band_db(s, 60, 180)
        b_day = _band_db(s, 180, 2500)
        f_d, c_d = _peak_hz_near(s, dayan_sa)
        check(b_day >= -7.5, f"Bol {bol:4s}: Dayan rings clearly ({b_day:+.1f} dB vs Bayan {b_lo:+.1f} dB — NOT drowned!)")
        check(abs(c_d) <= 6.0, f"Bol {bol:4s}: Dayan pitch = {f_d:.2f} Hz ({c_d:+.1f}¢ ≤ ±6¢)")
    b_tin_hi = _band_db(tb_bank.hit("Tin", 0.90), 1200, 6000)
    b_na_hi = _band_db(tb_bank.hit("Na", 0.90), 1200, 6000)
    for bol in ("Tin", "Ta", "Na"):
        s = tb_bank.hit(bol, 0.90)
        b_lo = _band_db(s, 60, 180)
        f_d, c_d = _peak_hz_near(s, dayan_sa)
        check(b_lo <= -24.0, f"Bol {bol:4s}: ZERO Bayan bleed (60–180 Hz = {b_lo:+.1f} dB ≤ -24 dB)")
        check(abs(c_d) <= 6.0, f"Bol {bol:4s}: Dayan pitch = {f_d:.2f} Hz ({c_d:+.1f}¢ ≤ ±6¢)")
    check(b_na_hi > b_tin_hi, f"Timbre distinction: Na kinar ({b_na_hi:+.1f} dB) brighter than open Tin ({b_tin_hi:+.1f} dB)")
    ge = tb_bank.hit("Ge", 0.90)
    check(_band_db(ge, 60, 180) >= -3.0, f"Bol Ge  : Deep warm Bayan ({_band_db(ge, 60, 180):+.1f} dB ≥ -3.0 dB)")

    # Full Teentaal cycle clarity check
    taal_buf = pse.render_pro_taal("Teentaal", mpm=140, sa=sa, avartans=1, humanize=True, variations=False, room_wet=0.0)
    m_tb = taal_buf.mean(axis=1)
    crest = float(np.max(np.abs(m_tb))) / (float(np.sqrt(np.mean(m_tb ** 2))) + 1e-9)
    win = 441
    env = np.sqrt(np.convolve(m_tb ** 2, np.ones(win) / win, mode="same"))
    contrast_db = 20.0 * math.log10((float(np.percentile(env, 95)) + 1e-9) / (float(np.percentile(env, 20)) + 1e-9))
    lo = sosfilt(butter(4, 140.0 / (SR / 2), btype="low", output="sos"), m_tb)
    blen = len(m_tb) // 16
    khali_sep = 20.0 * math.log10(
        (float(np.sqrt(np.mean(lo[0:2 * blen] ** 2))) + 1e-9) /
        (float(np.sqrt(np.mean(lo[9 * blen:11 * blen] ** 2))) + 1e-9)
    )
    check(crest >= 5.5, f"Teentaal transient punch crest factor = {crest:.2f} (≥ 5.5)")
    check(contrast_db >= 14.0, f"Teentaal inter-bol clarity contrast = {contrast_db:+.1f} dB (≥ +14 dB)")
    check(khali_sep >= 15.0, f"Teentaal Sam vs Khali Bayan separation = {khali_sep:+.1f} dB (≥ +15 dB)")

    print("\n3. GATE 3 — Every Single Swar Miyaar (Swar-by-Swar Pitch & Clean Articulation)")
    pm = ie.PhysicalModels()
    mel_sa = sa * 2.0  # C#4 = 277.18 Hz
    for sw in ("Sa", "Re", "Ga", "ma", "Pa", "Dha", "Ni"):
        f_eq = sur.swar_hz(sw, sa=mel_sa, octave=0, tuning="equal", raag="Yaman")
        h_note = pse._harmonium_bellows_note(f_eq, 0.65, 0.85)
        fh, ch = _peak_hz_near(h_note, f_eq)
        check(abs(ch) <= 6.0, f"Harmonium {sw:3s} = {fh:6.2f} Hz ({ch:+.1f}¢ ≤ ±6¢)")
        f_ji = sur.swar_hz(sw, sa=mel_sa, octave=0, tuning="just", raag="Yaman")
        s_note = pm.sarangi(freq=f_ji, dur=0.75, velocity=0.85, vibrato=0.12)
        fs, cs = _peak_hz_near(s_note, f_ji)
        check(abs(cs) <= 4.0, f"Sarangi   {sw:3s} = {fs:6.2f} Hz ({cs:+.1f}¢ ≤ ±4¢)")

    lh_meta = next(x for x in L.library() if x.get("taal") == "Teentaal" and x.get("raag") == "Yaman")
    lh = L.load(lh_meta["file"])
    lh_buf = pse.render_pro_lehra(lh, mpm=140, sa=sa, instrument="harmonium", avartans=1, room_wet=0.0)
    lh_lo = _band_db(lh_buf, 60, 180)
    check(lh_lo <= -26.0, f"Lehra ZERO bass mud (60–180 Hz = {lh_lo:+.1f} dB ≤ -26 dB)")

    print("\n4. GATE 4 — Combined 3-Channel Mix Separation Miyaar (Tanpura + Tabla + Lehra)")
    taal_2 = pse.render_pro_taal("Teentaal", mpm=140, sa=sa, avartans=2, humanize=True, variations=True, room_wet=0.0)
    check(len(taal_2) == len(lh_buf), f"0-sample Sam Lock: Tabla {len(taal_2)} == Lehra {len(lh_buf)}")
    N = len(taal_2)
    tp_tile = np.tile(tp, (int(math.ceil(N / len(tp))) + 1, 1))[:N]
    # Exact studio default mixer gains
    tp_ch = tp_tile * float(cond.state["tanpura_vol"])
    tb_ch = taal_2 * float(cond.state["tabla_vol"])
    lh_ch = lh_buf * float(cond.state["lehra_vol"])
    tp_rms = float(np.sqrt(np.mean(tp_ch ** 2)))
    tb_rms = float(np.sqrt(np.mean(tb_ch ** 2)))
    lh_rms = float(np.sqrt(np.mean(lh_ch ** 2)))
    tp_vs_lh = 20.0 * math.log10((tp_rms + 1e-9) / (lh_rms + 1e-9))
    check(tp_vs_lh >= -3.0, f"Tanpura clearly audible vs Lehra ({tp_vs_lh:+.1f} dB ≥ -3.0 dB; RMS tp={tp_rms:.3f} lh={lh_rms:.3f} tb={tb_rms:.3f})")
    mix = (tp_ch + tb_ch + lh_ch) * 0.76
    mix_m = mix.mean(axis=1)
    mix_crest = float(np.max(np.abs(mix_m))) / (float(np.sqrt(np.mean(mix_m ** 2))) + 1e-9)
    check(mix_crest >= 3.8, f"Combined mix preserves crisp Tabla punch (crest = {mix_crest:.2f} ≥ 3.8)")

    print(f"\n🏆 MIYAAR GATE PASSED: {passed}/{total} ਠੀਕ — Every bol, every swar, and full mix verified!")


if __name__ == "__main__":
    main()
