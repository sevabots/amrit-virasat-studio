# -*- coding: utf-8 -*-
"""
wpe_dereverb.py — 🏛 System 3 Specialist: Deterministic WPE (Weighted Prediction Error) De-Reverb
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Unlike neural dereverbers that can dull or alter authentic voice timbre, WPE (Nakatani et al.,
NTT Labs) is pure mathematical Linear Prediction in STFT space:
  • Predicts ONLY the late reverberation tail (delayed by `delay` frames) from past frames
    and subtracts it, leaving the direct dry voice and early warmth completely intact.
  • Zero neural hallucinations, zero voice coloration, deterministic & CPU-fast.
  • Uses `nara_wpe` if installed, otherwise our clean vectorized NumPy/SciPy iterative WPE.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import istft, stft


def _wpe_stft_core(Y: np.ndarray, taps: int = 8, delay: int = 3,
                   iterations: int = 2, eps: float = 1e-6) -> np.ndarray:
    """
    Vectorized iterative WPE on a single-channel complex STFT matrix Y: (F, T).
    Returns dereverberated complex STFT X: (F, T).
    """
    F, T = Y.shape
    if T <= taps + delay + 2:
        return Y.copy()

    # Build delayed regressor tensor Y_tilde: (F, T, taps)
    Y_tilde = np.zeros((F, T, taps), dtype=np.complex128)
    for k in range(taps):
        shift = delay + k
        if shift < T:
            Y_tilde[:, shift:, k] = Y[:, :T - shift]

    X = Y.astype(np.complex128).copy()
    eye = np.eye(taps, dtype=np.complex128)[None, :, :]

    for _ in range(max(1, int(iterations))):
        # Time-varying variance lambda (F, T) — smoothed across +-1 frame
        power = np.abs(X) ** 2
        if T >= 3:
            lam = (power + np.roll(power, 1, axis=1) + np.roll(power, -1, axis=1)) / 3.0
        else:
            lam = power
        floor = np.maximum(np.mean(lam, axis=1, keepdims=True) * 1e-4, 1e-10)
        inv_lam = 1.0 / np.maximum(lam, floor)  # (F, T)

        # Weighted covariance R (F, taps, taps) and correlation P (F, taps)
        # Y_w = Y_tilde * inv_lam[:, :, None]
        Yw = Y_tilde * inv_lam[:, :, None]
        R = np.einsum("fti,ftj->fij", Y_tilde.conj(), Yw, optimize=True)
        P = np.einsum("fti,ft->fi", Yw.conj(), Y, optimize=True)

        # Diagonal loading for numerical stability
        reg = np.maximum(np.real(np.trace(R, axis1=1, axis2=2)) / taps * eps, 1e-10)[:, None, None]
        R_reg = R + reg * eye

        # Solve R_reg @ G = P for each frequency bin
        try:
            G = np.linalg.solve(R_reg, P[:, :, None])[..., 0]  # (F, taps)
        except np.linalg.LinAlgError:
            G = np.zeros((F, taps), dtype=np.complex128)

        # Subtract predicted late reverberation tail
        reverb_est = np.einsum("fti,fi->ft", Y_tilde, G, optimize=True)
        X = Y - reverb_est

    return X.astype(np.complex64)


def wpe_dereverb(
    y: np.ndarray,
    sr: int = 44100,
    taps: int = 8,
    delay: int = 3,
    iterations: int = 2,
    strength: float = 0.75,
    chunk_s: float = 30.0,
) -> tuple[np.ndarray, dict]:
    """
    Deterministic WPE Dereverberation.
    Input: (n,) or (n, ch) float32 array.
    `strength` (0..1): dry/wet blend between original and WPE output (default 0.75 preserves warmth).
    Returns: (dereverbed_float32, stats_dict).
    """
    arr = np.asarray(y, dtype=np.float32)
    is_1d = arr.ndim == 1
    x2 = arr[:, None] if is_1d else arr
    n, ch = x2.shape
    strength = float(np.clip(strength, 0.0, 1.0))
    if strength <= 0.01 or n < 4096:
        return arr.copy(), {"engine": "wpe", "applied": False, "strength": 0.0}

    n_fft = 512 if sr <= 24000 else 1024
    hop = n_fft // 4
    out = np.zeros_like(x2, dtype=np.float32)

    # Check if nara_wpe is available for multi-channel optimization
    use_nara = False
    try:
        from nara_wpe.wpe import wpe_v8 as _nara_wpe  # type: ignore
        use_nara = True
    except Exception:
        _nara_wpe = None

    chunk_n = max(int(chunk_s * sr), n_fft * 32)
    ov = n_fft * 8

    def _run_seg(seg_2d: np.ndarray) -> np.ndarray:
        seg_out = np.empty_like(seg_2d, dtype=np.float32)
        if use_nara and _nara_wpe is not None:
            Zs = np.stack([
                stft(seg_2d[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")[2]
                for c in range(ch)
            ], axis=1)  # (F, ch, T)
            Xw = _nara_wpe(Zs, taps=taps, delay=delay, iterations=iterations)
            for c in range(ch):
                _, yr = istft(Xw[:, c, :], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
                seg_out[:, c] = yr[:len(seg_2d)].astype(np.float32)
        else:
            for c in range(ch):
                _, _, Z = stft(seg_2d[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
                Xw = _wpe_stft_core(Z, taps=taps, delay=delay, iterations=iterations)
                _, yr = istft(Xw, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
                seg_out[:, c] = yr[:len(seg_2d)].astype(np.float32)
        return (seg_2d * (1.0 - strength) + seg_out * strength).astype(np.float32)

    if n <= chunk_n + ov:
        out = _run_seg(x2)
    else:
        pos = 0
        while pos < n:
            a = max(0, pos - ov)
            b = min(n, pos + chunk_n + ov)
            seg = _run_seg(x2[a:b])
            keep_a = pos - a
            keep_b = min(n, pos + chunk_n) - a
            out[pos:pos + (keep_b - keep_a)] = seg[keep_a:keep_b]
            pos += chunk_n

    # Safety peak guard (prevent WPE filter transient overshoot)
    peak_in = float(np.max(np.abs(x2)) + 1e-8)
    peak_out = float(np.max(np.abs(out)) + 1e-8)
    if peak_out > max(0.99, peak_in * 1.15):
        out = (out * (min(0.99, peak_in * 1.05) / peak_out)).astype(np.float32)

    stats = {
        "engine": "nara_wpe" if use_nara else "wpe_numpy",
        "applied": True,
        "taps": taps,
        "delay": delay,
        "iterations": iterations,
        "strength": round(strength, 2),
        "note": f"WPE Deterministic De-Reverb ({int(strength * 100)}%, taps={taps}, zero AI coloration)",
    }
    return (out[:, 0] if is_1d else out), stats
