# -*- coding: utf-8 -*-
"""
quality_gate.py — 🛡️ System 5: Independent Quality Gate & CEDAR-Style Removed-Noise Audition
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
World's #1 archival restoration rule (CEDAR Audio / Abbey Road / iZotope RX):
  Always save and audit `removed_noise = before - after`.
  If human speech or musical harmonics appear inside `removed_noise`, cleaning was too strong!

Functions (all pure numpy/scipy, standalone):
  compute_removed_noise(before, after, sr)  -> (removed_audio, audit_dict)
  save_removed_noise(before, after, sr, path) -> (path, audit_dict)
  score_stem_bleed(stem_a, stem_b, sr)      -> bleed_dict
  evaluate_restoration(before, after, sr)   -> verdict_dict
"""
from __future__ import annotations

import os
import sys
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
from scipy.signal import butter, istft, sosfiltfilt, stft


def _to_2d(x: np.ndarray) -> np.ndarray:
    a = np.asarray(x, dtype=np.float32)
    return a[:, None] if a.ndim == 1 else a


def _mono(x: np.ndarray) -> np.ndarray:
    a = np.asarray(x, dtype=np.float32)
    return a.mean(axis=1) if a.ndim > 1 else a


def _rms_db(x: np.ndarray) -> float:
    p = float(np.mean(np.asarray(x, np.float64) ** 2))
    return round(10.0 * np.log10(max(p, 1e-12)), 2)


def _speech_band(x: np.ndarray, sr: int) -> np.ndarray:
    """300 Hz – 3400 Hz speech formants bandpass."""
    nyq = sr * 0.5
    lo = min(300.0 / nyq, 0.45)
    hi = min(3400.0 / nyq, 0.95)
    if lo >= hi:
        return x
    sos = butter(3, [lo, hi], btype="bandpass", output="sos")
    return sosfiltfilt(sos, np.asarray(x, np.float64)).astype(np.float32)


def _align_signals(b2: np.ndarray, a2: np.ndarray, max_lag: int = 2400):
    """
    Align `after` to `before` via FFT cross-correlation (up to +-max_lag samples)
    so neural denoisers with STFT/lookahead/resample delay (e.g. DeepFilterNet3, RoFormer)
    produce a true phase-aligned residual `before - after` instead of comb-filtered voice!
    """
    n = min(len(b2), len(a2))
    if n < max_lag * 3:
        return b2[:n], a2[:n], 0
    # Use first 10 seconds for fast, accurate lag estimation
    probe = min(n, 44100 * 10)
    bm = b2[:probe].mean(axis=1).astype(np.float64)
    am = a2[:probe].mean(axis=1).astype(np.float64)
    bm -= np.mean(bm)
    am -= np.mean(am)
    nfft = 1 << int(np.ceil(np.log2(probe * 2)))
    cc = np.fft.irfft(np.fft.rfft(bm, nfft) * np.conj(np.fft.rfft(am, nfft)), nfft)
    # Check lags in [-max_lag, +max_lag]
    pos = cc[:max_lag + 1]
    neg = cc[-max_lag:]
    best_pos = int(np.argmax(pos))
    best_neg = int(np.argmax(neg))
    if pos[best_pos] >= neg[best_neg]:
        lag = best_pos           # after is earlier -> shift after right (or cut start of before)
    else:
        lag = best_neg - max_lag  # after is delayed -> cut start of after
    if lag == 0:
        return b2[:n], a2[:n], 0
    if lag > 0:
        m = n - lag
        return b2[lag:lag + m], a2[:m], lag
    else:
        d = -lag
        m = n - d
        return b2[:m], a2[d:d + m], lag


def compute_removed_noise(before: np.ndarray, after: np.ndarray, sr: int = 44100):
    """
    Compute phase-invariant STFT magnitude-removed residual (iZotope RX / CEDAR
    "Output Noise Only" standard) so neural/IIR phase shifts (DeepFilterNet3, RoFormer,
    Butterworth HPF) never create false comb-filtered ghost voice!

      |Z_rem| = max(|Z_before| - |Z_after|, 0)
      Z_rem   = |Z_rem| * exp(j * angle(Z_before))

    Audits whether human speech formants (300–3400 Hz) lost significant magnitude during
    active speech frames (`speech_loss_db` and `rem_vs_speech_db`).
    """
    b2 = _to_2d(before)
    a2 = _to_2d(after)
    n = min(len(b2), len(a2))
    ch = min(b2.shape[1], a2.shape[1])
    b2, a2, lag = _align_signals(b2[:n, :ch], a2[:n, :ch], max_lag=int(sr * 0.06))
    n = len(b2)

    # Uniform gain-match `after` to `before` on active loud voice frames (top 15%) so
    # harmless headroom scaling (e.g. DF3's -1.9 dB peak margin) is never misread as voice bleed!
    bm_g = _mono(b2).astype(np.float64)
    am_g = _mono(a2).astype(np.float64)
    blk = max(1, int(sr * 0.05))
    nb = n // blk
    gain_match = 1.0
    if nb >= 8:
        bp = np.mean(bm_g[:nb * blk].reshape(nb, blk) ** 2, axis=1)
        ap = np.mean(am_g[:nb * blk].reshape(nb, blk) ** 2, axis=1)
        top = bp >= np.percentile(bp, 85)
        if np.any(top) and np.median(ap[top]) > 1e-10:
            gain_match = float(np.clip(np.sqrt(np.median(bp[top]) / np.median(ap[top])), 0.5, 2.0))
    a2_matched = (a2 * gain_match).astype(np.float32)

    n_fft, hop = 2048, 512
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    sb_mask = (freqs >= 300.0) & (freqs <= 3400.0)

    removed = np.zeros_like(b2, dtype=np.float32)
    b_mag_sb_list = []
    a_mag_sb_list = []
    r_mag_sb_list = []

    for c in range(ch):
        _, _, Zb = stft(b2[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
        _, _, Za = stft(a2_matched[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
        mb = np.abs(Zb)
        ma = np.abs(Za)
        mr = np.maximum(mb - ma, 0.0)
        Zr = mr * np.exp(1j * np.angle(Zb))
        _, r_sig = istft(Zr, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
        removed[:, c] = r_sig[:n].astype(np.float32)
        b_mag_sb_list.append(mb[sb_mask, :])
        a_mag_sb_list.append(ma[sb_mask, :])
        r_mag_sb_list.append(mr[sb_mask, :])

    mb_sb = np.mean(b_mag_sb_list, axis=0)
    ma_sb = np.mean(a_mag_sb_list, axis=0)
    mr_sb = np.mean(r_mag_sb_list, axis=0)

    b_pow = np.mean(mb_sb.astype(np.float64) ** 2, axis=0)
    a_pow = np.mean(ma_sb.astype(np.float64) ** 2, axis=0)
    r_pow = np.mean(mr_sb.astype(np.float64) ** 2, axis=0)
    b_db = 10.0 * np.log10(np.maximum(b_pow, 1e-12))

    valid = b_db > -82.0
    if np.sum(valid) < 10:
        audit = {
            "removed_rms_db": _rms_db(removed),
            "speech_loss_db": 0.0,
            "rem_vs_speech_db": -60.0,
            "lag_samples": lag,
            "verdict": "PASS",
            "note": "Near-silent clip",
        }
        return removed, audit

    q_speech = np.percentile(b_db[valid], 70)
    speech_mask = valid & (b_db >= q_speech)

    s_before = float(np.median(b_pow[speech_mask])) if np.any(speech_mask) else 1e-12
    s_after = float(np.median(a_pow[speech_mask])) if np.any(speech_mask) else 1e-12
    s_rem = float(np.median(r_pow[speech_mask])) if np.any(speech_mask) else 1e-12

    # Net speech formant energy lost during active speech (positive = attenuation of voice)
    speech_loss_db = round(10.0 * np.log10(max(s_before, 1e-12) / max(s_after, 1e-12)), 2)
    # Removed magnitude energy relative to active speech energy (lower/more negative = cleaner!)
    rem_vs_sig_db = round(10.0 * np.log10(max(s_rem, 1e-12) / max(s_before, 1e-12)), 2)

    if speech_loss_db > 2.5 or rem_vs_sig_db > -8.5:
        verdict = "FAIL"
        note = "⚠️ ਹਟਾਏ ਸ਼ੋਰ ਵਿੱਚ ਆਵਾਜ਼ ਦਾ ਅਸਰ ਹੈ — ਸਫ਼ਾਈ ਥੋੜ੍ਹੀ ਘੱਟ ਕਰੋ · Voice bleed in removed noise"
    elif speech_loss_db > 1.3 or rem_vs_sig_db > -12.0:
        verdict = "CAUTION"
        note = "⚡ ਹਲਕਾ ਅਸਰ — removed_noise.wav ਸੁਣ ਕੇ ਪੱਕਾ ਕਰੋ · Mild speech bleed; audition removed noise"
    else:
        verdict = "PASS"
        note = "✅ ਸ਼ੁੱਧ ਸ਼ੋਰ-ਸਫ਼ਾਈ — ਆਵਾਜ਼ ਸੁਰੱਖਿਅਤ · Pure noise removed, voice untouched"

    audit = {
        "removed_rms_db": _rms_db(removed),
        "speech_loss_db": speech_loss_db,
        "rem_vs_speech_db": rem_vs_sig_db,
        "lag_samples": lag,
        "verdict": verdict,
        "note": note,
    }
    return removed, audit


def save_removed_noise(before: np.ndarray, after: np.ndarray, sr: int, out_path: str | Path):
    """Save 24-bit WAV of removed noise layer + return (path_str, audit_dict)."""
    import soundfile as sf
    removed, audit = compute_removed_noise(before, after, sr)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), np.clip(removed, -1.0, 1.0), int(sr), subtype="PCM_24")
    return str(out_path), audit


def score_stem_bleed(stem_a: np.ndarray, stem_b: np.ndarray, sr: int = 44100) -> dict:
    """Measure separation cleanliness (cross-correlation & energy ratio) between two stems."""
    a = _mono(stem_a).astype(np.float64)
    b = _mono(stem_b).astype(np.float64)
    n = min(len(a), len(b))
    if n < sr // 10:
        return {"corr": 0.0, "energy_diff_db": 0.0, "clean": True}
    a, b = a[:n], b[:n]
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    corr = abs(float(np.dot(a, b)) / denom) if denom > 1e-9 else 0.0
    pa = float(np.mean(a ** 2))
    pb = float(np.mean(b ** 2))
    ediff = 10.0 * np.log10(max(pa, 1e-12) / max(pb, 1e-12))
    return {
        "corr": round(corr, 4),
        "energy_diff_db": round(ediff, 2),
        "clean": corr < 0.12,
    }


def evaluate_restoration(before: np.ndarray, after: np.ndarray, sr: int = 44100,
                         syllable_guard_res: dict | None = None,
                         dnsmos_before: dict | None = None,
                         dnsmos_after: dict | None = None) -> dict:
    """Unified Quality Gate verdict combining Removed-Noise audit + Syllable Guard + DNSMOS."""
    _, rem_audit = compute_removed_noise(before, after, sr)
    reasons = []
    status = "PASS"

    if rem_audit["verdict"] == "FAIL":
        status = "FAIL"
        reasons.append(rem_audit["note"])
    elif rem_audit["verdict"] == "CAUTION":
        status = "CAUTION"
        reasons.append(rem_audit["note"])

    if syllable_guard_res:
        eaten = float(syllable_guard_res.get("eaten_pct", 0.0))
        if eaten > 1.5:
            status = "FAIL"
            reasons.append(f"⚠️ {eaten:.2f}% syllables dropped >10 dB")
        elif eaten > 0.5:
            if status == "PASS":
                status = "CAUTION"
            reasons.append(f"⚡ {eaten:.2f}% syllables dipped >10 dB")

    if dnsmos_before and dnsmos_after:
        sig_delta = float(dnsmos_after.get("sig", 0)) - float(dnsmos_before.get("sig", 0))
        if sig_delta < -0.25:
            status = "FAIL"
            reasons.append(f"⚠️ DNSMOS voice SIG dropped {sig_delta:+.2f}")
        elif sig_delta < -0.12 and status == "PASS":
            status = "CAUTION"
            reasons.append(f"⚡ DNSMOS voice SIG dipped {sig_delta:+.2f}")

    badge = {
        "PASS": "🏆 STUDIO PASS · ਆਵਾਜ਼ ਪੂਰੀ ਸੁਰੱਖਿਅਤ",
        "CAUTION": "⚡ CAUTION · removed_noise.wav ਸੁਣ ਕੇ ਪਰਖੋ",
        "FAIL": "❌ SAFETY ALERT · ਸਫ਼ਾਈ ਘਟਾਓ (voice bleed / syllable dip)",
    }[status]

    return {
        "status": status,
        "badge": badge,
        "removed_audit": rem_audit,
        "reasons": reasons or [rem_audit["note"]],
    }
