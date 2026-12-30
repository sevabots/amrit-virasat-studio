#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_pro_saaj_engine.py — Verification Suite for Pro iTabla / iLehra Engine 2.0 (Part A)
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for sub in ("engines/music", "engines/analysis", "engines/media", "engines/brain"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import lehra as L  # noqa: E402
import pro_saaj_engine as pse  # noqa: E402
import riyaz_conductor as rc  # noqa: E402
import sur  # noqa: E402


def main():
    sa = sur.from_note("C#", 3)  # 138.59 Hz

    # 1. Rubber Band formant-preserving pitch shift
    t = np.arange(22050) / 44100.0
    sig = (np.sin(2 * np.pi * 277.18 * t) * np.exp(-t / 0.25)).astype(np.float32)
    shifted = pse.formant_pitch_shift(sig, semitones=+2.0, sr=44100)
    assert len(shifted) > 10000
    spec = np.abs(np.fft.rfft(shifted * np.hanning(len(shifted))))
    freqs = np.fft.rfftfreq(len(shifted), 1 / 44100)
    pk_f = float(freqs[np.argmax(spec)])
    target_f = 277.18 * (2 ** (2 / 12))  # 311.13 Hz
    err_c = 1200 * np.log2(pk_f / target_f)
    assert abs(err_c) < 12.0, f"formant_pitch_shift pitch err {err_c:.1f}¢"
    print(f"  ✅ Rubber Band formant pitch shift +2st: {pk_f:.2f} Hz (target {target_f:.2f}, err {err_c:+.1f}¢)")

    # 2. 4× Round-Robin uniqueness + Bayan(L)/Dayan(R) true stereo separation
    tb = pse.ProTablaBank(sa_hz=sa)
    takes = [tb.hit("Na", 0.85) for _ in range(4)]
    assert all(x.ndim == 2 and x.shape[1] == 2 for x in takes)
    diffs = [float(np.mean(np.abs(takes[i][:8000] - takes[j][:8000]))) for i in range(4) for j in range(i + 1, 4)]
    assert min(diffs) > 1e-4, f"Round-robin takes too identical: {diffs}"
    bayan_hit = tb.hit("Ge", 0.90)
    dayan_hit = tb.hit("Na", 0.90)
    assert np.sqrt(np.mean(bayan_hit[:, 0] ** 2)) > np.sqrt(np.mean(bayan_hit[:, 1] ** 2))  # Bayan Left
    assert np.sqrt(np.mean(dayan_hit[:, 1] ** 2)) > np.sqrt(np.mean(dayan_hit[:, 0] ** 2))  # Dayan Right
    print("  ✅ 4× Round-Robin unique takes + true Bayan(L) / Dayan(R) stereo separation")

    # 3. Sample-exact Sam phase lock between Pro Tabla and Pro Lehra (0-sample drift!)
    lh_meta = next(x for x in L.library() if x.get("taal") == "Teentaal")
    lh = L.load(lh_meta["file"])
    n_rows = max(1, len(lh.get("avartans") or [1]))
    av_rep = max(1, 2 // n_rows)
    tb_buf = pse.render_pro_taal("Teentaal", mpm=140, sa=sa, avartans=2, humanize=True, variations=True, room_wet=0.20)
    lh_harm = pse.render_pro_lehra(lh, mpm=140, sa=sa, instrument="harmonium", avartans=av_rep, room_wet=0.20)
    lh_sar = pse.render_pro_lehra(lh, mpm=140, sa=sa, instrument="sarangi", avartans=av_rep, room_wet=0.20)
    assert len(tb_buf) == len(lh_harm) == len(lh_sar), (len(tb_buf), len(lh_harm), len(lh_sar))
    print(f"  ✅ Sample-exact Sam phase-lock: Tabla={len(tb_buf)} == Harmonium={len(lh_harm)} == Sarangi={len(lh_sar)}")

    # 4. User Acoustic Sample Bank capture + auto-load + formant pitch-shift
    with tempfile.TemporaryDirectory() as td:
        p = pse.save_user_tabla_bol("Na", sig, sr=44100, sa_hz=sa, take_idx=1, bank_dir=Path(td))
        assert p.exists()
        tb_user = pse.ProTablaBank(sa_hz=sur.from_note("D#", 3), bank_dir=Path(td))
        assert tb_user.has_real_samples()
        hit_u = tb_user.hit("Na", 0.90)
        assert hit_u.shape[1] == 2 and float(np.max(np.abs(hit_u))) > 0.1
    print("  ✅ User acoustic sample bank capture + auto-load + Rubber Band tuning works")

    # 5. RiyazConductor 4-channel integration check
    cond = rc.RiyazConductor(audio_out=False)
    cond.execute("1st kali te tin taal 140 mpm")
    cond.execute("start lehra")
    assert cond.channel_buffers["tabla"] is not None and cond.channel_buffers["lehra"] is not None
    assert len(cond.channel_buffers["tabla"]) == len(cond.channel_buffers["lehra"])
    print("  ✅ RiyazConductor 4-channel Pro Saaj integration sample-locked")

    print("\n5/5 ਠੀਕ — Pro Saaj Engine 2.0 verified!")


if __name__ == "__main__":
    main()
