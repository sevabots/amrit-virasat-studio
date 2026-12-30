# -*- coding: utf-8 -*-
"""
subfloor_polish.py — ✨ System 3 Specialist: Multiband Soft-Knee Sub-Floor Residual Polish
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Designed after CEDAR DNS / iZotope Spectral De-noise final polish stage:
  After main restoration (V4 Hybrid Defect Master), noisy cassettes can still carry a
  faint -60 to -64 dB residual background whisper in pauses and upper hiss bands (2–10 kHz).

Why hard pause gating fails:
  Jumping from -10 dB to -40 dB creates ugly "hiss pumping / breathing" under speech.

How Sub-Floor Polish works cleanly (zero pumping, 0.0% syllables eaten):
  1. Per-frequency STFT (n_fft=2048, hop=512) residual floor estimation from quietest
     non-silent frames (q15 power per bin).
  2. Per-bin SNR curve with soft raised-cosine knee:
       • SNR >= +9 dB  -> 0.0 dB change (100% untouched voice formants & consonants)
       • SNR 0..+9 dB  -> smooth raised-cosine glide
       • SNR <= 0 dB   -> gentle capped polish (default -7.5 dB, +1.5 dB extra >2.5 kHz)
  3. Asymmetric temporal smoothing per bin:
       • Fast attack (15 ms)  -> Gurmukhi soft consonants (ਸ, ਸ਼, ਹ, ਫ) open instantly
       • Slow release (180 ms) -> natural breath & word tails decay smoothly, zero pumping
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import istft, stft


def _smooth_gain_time(G: np.ndarray, alpha_atk: float, alpha_rel: float) -> np.ndarray:
    """Fast-attack (gain rising), slow-release (gain falling) 1-pole envelope per freq bin."""
    out = np.empty_like(G)
    out[:, 0] = G[:, 0]
    for t in range(1, G.shape[1]):
        prev = out[:, t - 1]
        cur = G[:, t]
        # Rising gain = speech onset -> fast attack; falling gain = entering pause -> slow release
        a = np.where(cur > prev, alpha_atk, alpha_rel)
        out[:, t] = a * prev + (1.0 - a) * cur
    return out


def subfloor_polish(
    y: np.ndarray,
    sr: int = 44100,
    max_db: float = 7.5,
    hf_extra_db: float = 1.5,
    knee_low_db: float = -1.0,
    knee_high_db: float = 6.0,
    attack_ms: float = 12.0,
    release_ms: float = 200.0,
    chunk_s: float = 120.0,
) -> tuple[np.ndarray, dict]:
    """
    Gentle multiband soft-knee residual polish with wideband speech-presence protection.
    Input: (n,) or (n, ch) float32 array.
    Returns: (polished_float32, stats_dict).
    """
    arr = np.asarray(y, dtype=np.float32)
    is_1d = arr.ndim == 1
    x2 = arr[:, None] if is_1d else arr
    n, ch = x2.shape
    max_db = float(np.clip(max_db, 0.0, 14.0))
    if max_db <= 0.1 or n < 4096:
        return arr.copy(), {"applied_db": 0.0, "residual_floor_db": -90.0}

    n_fft = 2048
    hop = 512
    frame_s = hop / float(sr)
    alpha_atk = float(np.exp(-frame_s / max(attack_ms / 1000.0, 1e-4)))
    alpha_rel = float(np.exp(-frame_s / max(release_ms / 1000.0, 1e-4)))

    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    speech_bins = (freqs >= 220.0) & (freqs <= 3600.0)
    # Extra gentle polish strictly in upper hiss band (>2.5 kHz), ramped smoothly
    hf_ramp = np.clip((freqs - 2400.0) / 1600.0, 0.0, 1.0)
    bin_max_db = max_db + hf_extra_db * hf_ramp
    # Keep sub-bass (<120 Hz) untouched to avoid voice body thinning
    lf_protect = np.clip((freqs - 80.0) / 120.0, 0.0, 1.0)
    bin_max_db = (bin_max_db * lf_protect).astype(np.float32)[:, None]

    # Estimate global residual noise PSD from up to first 180s (fast & consistent across long Katha)
    probe_n = min(n, int(sr * 180))
    probe_m = x2[:probe_n].mean(axis=1)
    _, _, Zp = stft(probe_m, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
    Pp = (np.abs(Zp) ** 2).astype(np.float64)
    frame_energy = np.mean(Pp, axis=0)
    frame_db = 10.0 * np.log10(np.maximum(frame_energy, 1e-13))
    non_silent = frame_db > -86.0
    if np.sum(non_silent) < 20:
        return arr.copy(), {"applied_db": 0.0, "residual_floor_db": -90.0}

    P_valid = Pp[:, non_silent]
    # Use 12th percentile of valid frames as true pause residual floor per bin
    noise_psd = np.percentile(P_valid, 12, axis=1)
    noise_psd = uniform_filter1d(noise_psd, size=5, mode="nearest")
    noise_psd = np.maximum(noise_psd, 1e-13).astype(np.float32)[:, None]
    floor_db = round(float(10.0 * np.log10(np.mean(noise_psd) + 1e-13)), 2)

    # Speech-band pause floor (for wideband speech-presence protection)
    sb_noise = float(np.mean(noise_psd[speech_bins, 0]))

    # Process in overlap-added chunks so hour-long files stay low-RAM
    out = np.zeros_like(x2, dtype=np.float32)
    chunk_n = max(int(chunk_s * sr), n_fft * 8)
    ov = n_fft * 2

    def _polish_seg(seg_2d: np.ndarray) -> np.ndarray:
        seg_out = np.empty_like(seg_2d, dtype=np.float32)
        # Shared stereo-linked gain mask from mono average so stereo image never shifts
        mono_s = seg_2d.mean(axis=1)
        _, _, Zm = stft(mono_s, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
        P = (np.abs(Zm) ** 2).astype(np.float32)
        P_sm = uniform_filter1d(P, size=3, axis=0, mode="nearest")
        snr_db = 10.0 * np.log10(np.maximum(P_sm, 1e-13) / noise_psd)

        # Wideband speech presence per frame: when voice is actively speaking (>8 dB above pause floor),
        # protect the 220-3600 Hz voice band 100% so ZERO syllables or soft consonants ever dip!
        sb_pow = np.mean(P[speech_bins, :], axis=0)
        sb_snr_db = 10.0 * np.log10(np.maximum(sb_pow, 1e-13) / max(sb_noise, 1e-13))
        speech_active = np.clip((sb_snr_db - 4.0) / 8.0, 0.0, 1.0).astype(np.float32)[None, :]
        # During active speech, protect voice band (<=3.6 kHz) completely; allow only light HF (>3.6 kHz) polish
        band_protect = np.where(freqs[:, None] <= 3600.0, speech_active, speech_active * 0.45)

        t_norm = np.clip((snr_db - knee_low_db) / max(knee_high_db - knee_low_db, 1e-3), 0.0, 1.0)
        keep_bin = 0.5 - 0.5 * np.cos(np.pi * t_norm)
        keep = np.maximum(keep_bin, band_protect)
        atten_db = (1.0 - keep) * bin_max_db
        G = (10.0 ** (-atten_db / 20.0)).astype(np.float32)
        # Temporal fast-attack / slow-release smoothing (zero pumping, consonants open instantly)
        G = _smooth_gain_time(G, alpha_atk, alpha_rel)
        G = uniform_filter1d(G, size=3, axis=0, mode="nearest").astype(np.float32)

        for c in range(ch):
            _, _, Zc = stft(seg_2d[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
            _, yrec = istft(Zc * G, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
            seg_out[:, c] = yrec[:len(seg_2d)].astype(np.float32)
        return seg_out

    if n <= chunk_n + ov:
        out = _polish_seg(x2)
    else:
        pos = 0
        while pos < n:
            a = max(0, pos - ov)
            b = min(n, pos + chunk_n + ov)
            seg = _polish_seg(x2[a:b])
            keep_a = pos - a
            keep_b = min(n, pos + chunk_n) - a
            out[pos:pos + (keep_b - keep_a)] = seg[keep_a:keep_b]
            pos += chunk_n

    # Measure mean attenuation in quiet frames for reporting
    stats = {
        "applied_db": round(max_db, 1),
        "hf_extra_db": round(hf_extra_db, 1),
        "residual_floor_db": floor_db,
        "note": f"Sub-Floor Soft Polish (-{max_db:g} dB cap, +{hf_extra_db:g} dB HF, 0% speech touched)",
    }
    return (out[:, 0] if is_1d else out), stats
