# -*- coding: utf-8 -*-
"""
voice_isolation.py — 🎧 System 3B: Apple AirPods-Style Voice Isolation / ANC Specialist
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Owner Blind-Test Winner (2026-12-14 on Giani Harbhajan Singh Ji Japji Sahib Katha Part 4):
  • Strips distant background kids, Sangat chatter, coughs, and ambient background voices
    while locking onto the main foreground speaker (0.0% syllables eaten, BAK 3.70, -107 dB floor!).

Supported Isolation Modes:
  1. "lead"  (DEFAULT — Winner!) : Karaoke MelBand Roformer (mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt)
                                   Isolates foreground close-mic lead speaker from background voices/kids.
  2. "crowd"                     : Mel-Band Roformer Crowd (mel_band_roformer_crowd_aufr33_viperx_sdr_8.7144.ckpt)
                                   Targets generalized crowd/audience/applause/Sangat commotion.
  3. "lead_plus_crowd"           : Two-stage cascade (Crowd strip -> Lead foreground lock) for extreme Gurdwara noise.

Automatically uses CPU-safe audio-separator worker (or MPS when GPU RAM is free) and
returns BOTH the isolated foreground speaker AND the removed background-voice/crowd layer
for CEDAR auditioning!
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_amrit_root = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != os.path.dirname(_amrit_root):
    _amrit_root = os.path.dirname(_amrit_root)
if _amrit_root not in sys.path:
    sys.path.insert(0, _amrit_root)
try:
    import amrit_paths  # noqa: E402,F401
except Exception:
    pass

import numpy as np

ISOLATION_MODELS = {
    "lead": ("mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt", "vocals"),
    "crowd": ("mel_band_roformer_crowd_aufr33_viperx_sdr_8.7144.ckpt", "other"),
}


def _run_model(y: np.ndarray, sr: int, model: str, want_key: str,
               progress=None, pct=(55, 75), work=None, label="🎧 AirPods Voice Isolation"):
    import voice_rescue as vr
    with tempfile.TemporaryDirectory(dir=work) as td:
        src = os.path.join(td, "in.wav")
        vr.save(src, y, sr, bits=0)
        st = vr.ai_run(src, model, td, progress, pct, label)
        fg_path = st.get(want_key)
        if fg_path is None:
            for k, v in st.items():
                if want_key in k:
                    fg_path = v
                    break
        fg_path = fg_path or next(iter(st.values()))
        fg = vr._fit(vr.load(fg_path, sr=sr), len(y))
    return fg.astype(np.float32)


def isolate_voice(
    y: np.ndarray,
    sr: int = 44100,
    mode: str = "lead",
    progress=None,
    pct=(55, 75),
    work=None,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """
    Apple AirPods-style foreground voice isolation.
    Returns: (isolated_voice_float32, removed_background_voices_float32, stats_dict).
    """
    arr = np.asarray(y, dtype=np.float32)
    is_1d = arr.ndim == 1
    x2 = arr[:, None] if is_1d else arr
    if x2.shape[1] == 1:
        x2 = np.concatenate([x2, x2], axis=1)

    if mode == "lead_plus_crowd":
        mid = int((pct[0] + pct[1]) // 2)
        m1, k1 = ISOLATION_MODELS["crowd"]
        step1 = _run_model(x2, sr, m1, k1, progress, (pct[0], mid), work, "👥 Stage 1: Crowd Strip")
        m2, k2 = ISOLATION_MODELS["lead"]
        fg = _run_model(step1, sr, m2, k2, progress, (mid, pct[1]), work, "🎧 Stage 2: AirPods Lead Lock")
        desc = "🎧 AirPods Voice Isolation (Crowd + Lead-Only RoFormer)"
    else:
        mkey = "crowd" if mode == "crowd" else "lead"
        model, want_key = ISOLATION_MODELS[mkey]
        lbl = "🎧 AirPods Lead-Speaker Isolation" if mkey == "lead" else "👥 RoFormer Crowd Isolation"
        fg = _run_model(x2, sr, model, want_key, progress, pct, work, lbl)
        desc = (
            "🎧 AirPods Lead-Speaker Isolation (Karaoke MelBand Roformer · kids/bg voices removed)"
            if mkey == "lead"
            else "👥 RoFormer Crowd Isolation (Sangat/crowd removed)"
        )

    bg_removed = (x2 - fg).astype(np.float32)
    bg_rms = round(float(20.0 * np.log10(np.sqrt(np.mean(bg_removed ** 2)) + 1e-12)), 2)
    stats = {
        "mode": mode,
        "removed_bg_rms_db": bg_rms,
        "note": desc,
    }
    if is_1d:
        return fg.mean(axis=1), bg_removed.mean(axis=1), stats
    return fg, bg_removed, stats
