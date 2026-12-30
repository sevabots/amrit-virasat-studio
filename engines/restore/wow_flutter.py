# -*- coding: utf-8 -*-
"""
wow_flutter.py — 📼 System 3C: Archival Tape Wow & Flutter Speed-Drift Stabilizer
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Modeled after Abbey Road / Celemony Capstan archival tape workflow:
  Old cassettes & reel-to-reel tapes wobble in speed (0.3–5 Hz "wow & flutter").
  If you run de-hum or spectral denoising BEFORE fixing speed drift, steady tape hiss
  and mains hum modulate in frequency and spectral subtraction fails!

How this module works (100% offline NumPy/SciPy, zero AI artifacts):
  1. measure_wow_flutter(y, sr):
       Finds the strongest persistent tonal reference line (50/60 Hz mains hum, 100/120 Hz
       harmonic, or steady Tanpura/Harmonium drone) via STFT peak persistence, tracks its
       instantaneous parabolic-interpolated frequency trajectory f(t) at ~20 Hz rate,
       and computes drift in cents (std & peak-to-peak).
  2. stabilize_wow_flutter(y, sr):
       When measurable speed drift is detected (and safely clamped to +-2.5% so vocal
       vibrato / Gurmat meend is NEVER touched!), integrates the smooth low-pass speed
       ratio curve (0.2–4 Hz) and resamples via cubic interpolation to lock pitch & speed!
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.signal import butter, sosfiltfilt, stft


def _mono(y: np.ndarray) -> np.ndarray:
    a = np.asarray(y, dtype=np.float32)
    return a.mean(axis=1) if a.ndim > 1 else a


def _find_reference_track(m: np.ndarray, sr: int):
    """
    Search for the cleanest persistent reference tone (50/60 Hz hum or 100/120 Hz harmonic
    or steady tonal drone) and return (times, freq_track, ref_hz, confidence).
    """
    n_fft = 8192
    hop = 2048  # ~21.5 Hz tracking rate at 44.1 kHz
    if len(m) < n_fft * 4:
        return None, None, 0.0, 0.0

    freqs, times, Z = stft(m, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
    mag = np.abs(Z).astype(np.float64)
    df = freqs[1] - freqs[0]

    # Candidate reference bands: mains hum (50, 60, 100, 120 Hz) first, then steady drone (130-420 Hz)
    candidates = [(50.0, 3.0), (60.0, 3.0), (100.0, 5.0), (120.0, 5.0)]
    best = None

    for center, half_w in candidates:
        mask = (freqs >= center - half_w) & (freqs <= center + half_w)
        idx = np.where(mask)[0]
        if len(idx) < 3:
            continue
        sub = mag[idx, :]
        # Local peak-to-median contrast (persistence across time)
        bg = np.median(mag[max(1, idx[0] - 6):min(len(freqs), idx[-1] + 6), :], axis=0) + 1e-12
        peak_i = np.argmax(sub, axis=0)
        peak_v = sub[peak_i, np.arange(sub.shape[1])]
        snr = np.median(peak_v / bg)
        if snr > 3.2:
            # Parabolic interpolation around peak bin for sub-Hz precision
            f_tr = np.empty(sub.shape[1], dtype=np.float64)
            for t in range(sub.shape[1]):
                k = idx[peak_i[t]]
                if 0 < k < len(freqs) - 1:
                    a, b, c = mag[k - 1, t], mag[k, t], mag[k + 1, t]
                    denom = (a - 2.0 * b + c)
                    delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
                    delta = float(np.clip(delta, -0.5, 0.5))
                    f_tr[t] = freqs[k] + delta * df
                else:
                    f_tr[t] = freqs[k]
            conf = float(np.clip((snr - 3.0) / 10.0, 0.0, 1.0))
            if best is None or conf > best[3]:
                best = (times, f_tr, float(np.median(f_tr)), conf)

    if best is not None:
        return best

    # Fallback: check for a steady continuous tonal drone (e.g. Tanpura / Harmonium 120-400 Hz)
    d_mask = (freqs >= 120.0) & (freqs <= 400.0)
    d_idx = np.where(d_mask)[0]
    if len(d_idx) > 10:
        med_spec = np.median(mag[d_idx, :], axis=1)
        bg_med = np.median(med_spec) + 1e-12
        top_local = int(np.argmax(med_spec))
        if med_spec[top_local] / bg_med > 5.0:
            c_bin = d_idx[top_local]
            center = freqs[c_bin]
            lo_b = max(1, c_bin - 3)
            hi_b = min(len(freqs) - 1, c_bin + 4)
            sub = mag[lo_b:hi_b, :]
            peak_i = np.argmax(sub, axis=0)
            f_tr = np.empty(sub.shape[1], dtype=np.float64)
            for t in range(sub.shape[1]):
                k = lo_b + peak_i[t]
                a, b, c = mag[k - 1, t], mag[k, t], mag[k + 1, t]
                denom = (a - 2.0 * b + c)
                delta = float(np.clip(0.5 * (a - c) / denom, -0.5, 0.5)) if abs(denom) > 1e-12 else 0.0
                f_tr[t] = freqs[k] + delta * df
            conf = float(np.clip((med_spec[top_local] / bg_med - 4.5) / 12.0, 0.0, 0.85))
            return times, f_tr, float(np.median(f_tr)), conf

    return None, None, 0.0, 0.0


def measure_wow_flutter(y: np.ndarray, sr: int = 44100) -> dict:
    """Measure tape speed wobble (wow & flutter) in cents and % speed deviation."""
    m = _mono(y)
    probe = m[:min(len(m), sr * 60)]
    times, f_tr, ref_hz, conf = _find_reference_track(probe, sr)
    if f_tr is None or ref_hz <= 0 or len(f_tr) < 16 or conf < 0.15:
        return {
            "detected": False,
            "drift_cents_std": 0.0,
            "drift_cents_p95": 0.0,
            "ref_hz": 0.0,
            "confidence": 0.0,
            "note": "No tape wow/flutter detected (speed stable)",
        }

    # Filter trajectory to 0.15–4.0 Hz wow/flutter band
    fs_tr = 1.0 / max(float(times[1] - times[0]), 1e-3)
    cents = 1200.0 * np.log2(np.maximum(f_tr, 1.0) / ref_hz)
    # Remove isolated spike outliers
    cents = np.clip(cents, -50.0, 50.0)
    if fs_tr > 10.0 and len(cents) > 24:
        sos = butter(2, min(3.5 / (fs_tr * 0.5), 0.85), btype="lowpass", output="sos")
        cents_sm = sosfiltfilt(sos, cents)
    else:
        cents_sm = cents

    std_c = round(float(np.std(cents_sm)), 2)
    p95_c = round(float(np.percentile(np.abs(cents_sm), 95)), 2)
    detected = (p95_c >= 8.0 and conf >= 0.25)

    return {
        "detected": detected,
        "drift_cents_std": std_c,
        "drift_cents_p95": p95_c,
        "ref_hz": round(ref_hz, 2),
        "confidence": round(conf, 2),
        "note": (
            f"📼 Tape Wow/Flutter detected (±{p95_c:.1f} cents on {ref_hz:.1f} Hz ref)"
            if detected
            else f"Speed stable (±{p95_c:.1f} cents)"
        ),
    }


def stabilize_wow_flutter(
    y: np.ndarray,
    sr: int = 44100,
    max_shift_pct: float = 2.5,
    min_cents_trigger: float = 8.0,
) -> tuple[np.ndarray, dict]:
    """
    Correct slow tape speed drift via smooth cubic-spline resampling.
    Leaves stable recordings completely untouched (`applied: False`).
    """
    arr = np.asarray(y, dtype=np.float32)
    is_1d = arr.ndim == 1
    x2 = arr[:, None] if is_1d else arr
    n, ch = x2.shape

    m = _mono(x2)
    times, f_tr, ref_hz, conf = _find_reference_track(m, sr)
    if f_tr is None or ref_hz <= 0 or len(f_tr) < 20 or conf < 0.25:
        return arr.copy(), {"applied": False, "drift_cents_p95": 0.0, "note": "Wow/Flutter: speed already stable"}

    fs_tr = 1.0 / max(float(times[1] - times[0]), 1e-3)
    cents = np.clip(1200.0 * np.log2(np.maximum(f_tr, 1.0) / ref_hz), -45.0, 45.0)
    if fs_tr > 10.0 and len(cents) > 24:
        sos = butter(2, min(3.0 / (fs_tr * 0.5), 0.8), btype="lowpass", output="sos")
        cents_sm = sosfiltfilt(sos, cents)
    else:
        cents_sm = cents

    p95_c = float(np.percentile(np.abs(cents_sm), 95))
    if p95_c < min_cents_trigger:
        return arr.copy(), {
            "applied": False,
            "drift_cents_p95": round(p95_c, 2),
            "note": f"Wow/Flutter: stable (±{p95_c:.1f} cents — untouched)",
        }

    # Instantaneous speed ratio r(t) = f_local / ref_hz; clamp safely to +-max_shift_pct
    max_r = max_shift_pct / 100.0
    ratio_tr = np.clip(2.0 ** (cents_sm / 1200.0), 1.0 - max_r, 1.0 + max_r)
    # Normalize mean ratio so overall file duration stays identical
    ratio_tr = ratio_tr / max(float(np.mean(ratio_tr)), 1e-6)

    # Interpolate speed ratio to sample grid and integrate to get warped read positions
    sample_t = np.arange(n, dtype=np.float64) / float(sr)
    ratio_s = np.interp(sample_t, times, ratio_tr)
    # To undo a faster tape (ratio > 1), we step slower through the input (1 / ratio)
    step_in = 1.0 / ratio_s
    read_pos = np.cumsum(step_in)
    read_pos = (read_pos - read_pos[0]) * ((n - 1) / max(read_pos[-1] - read_pos[0], 1e-6))
    read_pos = np.clip(read_pos, 0.0, n - 1.0)

    idx_in = np.arange(n, dtype=np.float64)
    out = np.empty_like(x2, dtype=np.float32)
    for c in range(ch):
        cs = CubicSpline(idx_in, x2[:, c].astype(np.float64))
        out[:, c] = cs(read_pos).astype(np.float32)

    stats = {
        "applied": True,
        "ref_hz": round(ref_hz, 2),
        "drift_cents_p95": round(p95_c, 2),
        "confidence": round(conf, 2),
        "note": f"📼 Wow & Flutter stabilized (±{p95_c:.1f} cents locked to {ref_hz:.1f} Hz ref)",
    }
    return (out[:, 0] if is_1d else out), stats
