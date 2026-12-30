# -*- coding: utf-8 -*-
"""
indian_instrument_isolator.py — 🪕 System 2F: Sikh / Indian Classical Instrument Layer Isolator
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Western stem splitters (Demucs, SCNet) only know Vocals / Drums / Bass / Guitar / Piano / Other.
They lump Harmonium, Tanpura, Rabab, Dilruba, Taus, Sarangi, and Sitar together into "other"!

This specialist module provides 3 real, modular methods built specifically for Gurmat Kirtan &
Indian classical music:

  1. split_kirtan_acoustics(instrumental, sr):
       Splits a non-vocal Kirtan instrumental track into 4 acoustic-physics layers:
         • tanpura_drone.wav  — steady long-persistence tonal drone (>1.8s horizontal spectral lines)
         • tabla_bayan.wav    — low percussive thump (<180 Hz vertical transients)
         • tabla_dayan.wav    — crisp treble Tabla bols (>180 Hz vertical transients)
         • harmonium_saaj.wav — time-varying melodic instruments (Harmonium, Rabab, Dilruba, Sarangi)
       Uses soft Wiener-ratio STFT masking so sum(layers) == instrumental cleanly with zero phase holes!

  2. extract_by_reference(mix, ref_audio_or_name, sr):
       Query-by-Example Spectral Dictionary (NMF) Isolation!
       Provide ANY 2–10s solo reference clip (or an instrument name inside `~/Amrit_Virasat/instrument_refs/`
       like "harmonium", "tanpura", "tabla", "rabab", "sarangi", "dilruba", "taus", "sitar").
       Learns a multi-component spectral template dictionary `W_ref` from the reference clip, then
       projects the target mix onto `[W_ref | W_other]` (multiplicative-update semi-supervised NMF)
       and applies a soft Wiener mask to isolate that exact instrument + its residual!

  3. list_available_references():
       Lists all trained/seeded instruments available in `~/Amrit_Virasat/instrument_refs/`.
"""
from __future__ import annotations

import glob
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
    amrit_paths = None

import numpy as np
import soundfile as sf
from scipy.ndimage import median_filter
from scipy.signal import istft, stft

SR = 44100
ROOT = Path(amrit_paths.ROOT) if amrit_paths else Path(_amrit_root)
REFS_DIR = ROOT / "instrument_refs"


def _to_2d(y: np.ndarray) -> np.ndarray:
    a = np.asarray(y, dtype=np.float32)
    return a[:, None] if a.ndim == 1 else a


def _load_audio(path: str | Path, sr: int = SR) -> np.ndarray:
    import voice_rescue as vr
    return vr.load(str(path), sr=sr)


def list_available_references() -> dict[str, list[str]]:
    """Return {instrument_name: [ref_audio_files]} from ~/Amrit_Virasat/instrument_refs/."""
    out: dict[str, list[str]] = {}
    if not REFS_DIR.exists():
        return out
    for d in sorted(REFS_DIR.iterdir()):
        if d.is_dir():
            files = []
            for ext in ("*.wav", "*.mp3", "*.flac", "*.m4a", "*.ogg"):
                files.extend(sorted(glob.glob(str(d / ext))))
            if files:
                out[d.name.lower()] = files
    return out


# ═════════════════════════════════════════════════════════════════════════════
#  1. GURBANI KIRTAN 4-LAYER ACOUSTIC PHYSICS SPLITTER
#     (Tanpura Drone · Tabla Bayan · Tabla Dayan · Harmonium / String Melody)
# ═════════════════════════════════════════════════════════════════════════════
def split_kirtan_acoustics(
    y: np.ndarray,
    sr: int = SR,
    power: float = 2.0,
) -> dict[str, np.ndarray]:
    """
    Split an instrumental (or Kirtan music) track into 4 Gurmat-native acoustic layers
    using multi-scale 2D median spectral masking (soft Wiener masks so energy sums cleanly):
      - `tanpura_drone`  : ultra-persistent steady tonal lines (~2.0s+ horizontal median)
      - `harmonium_saaj` : melodic time-varying harmonic instruments (~0.35s horizontal - drone)
      - `tabla_bayan`    : low percussive drum thump (<180 Hz vertical median)
      - `tabla_dayan`    : crisp mid/high Tabla bols (>=180 Hz vertical median)
    """
    x2 = _to_2d(y)
    n, ch = x2.shape
    n_fft, hop = 2048, 512
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    bayan_mask = (freqs < 185.0).astype(np.float32)[:, None]
    # Smooth 40 Hz crossover between Bayan (<180 Hz) and Dayan (>220 Hz)
    xover = np.clip((freqs - 165.0) / 55.0, 0.0, 1.0).astype(np.float32)[:, None]
    bayan_w = 1.0 - xover
    dayan_w = xover

    # Compute stereo-linked masks from mono magnitude for solid stereo imaging
    mono = x2.mean(axis=1)
    _, _, Zm = stft(mono, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
    M = np.abs(Zm).astype(np.float32)

    # Multi-scale 2D median decomposition:
    # 1. Percussive vertical ridge (~17 freq bins = ~365 Hz vertical spike = Tabla/Dholki transient)
    P_est = median_filter(M, size=(17, 1))
    # 2. Ultra-steady drone horizontal ridge (~155 frames ≈ 1.8s continuous steady Tanpura line)
    t_drone = min(155, max(15, (M.shape[1] // 3) | 1))
    D_est = median_filter(M, size=(1, t_drone))
    # 3. Medium-scale melodic harmonic ridge (~25 frames ≈ 0.29s Harmonium / Rabab / Dilruba phrase)
    H_full = median_filter(M, size=(1, 25))
    H_mel = np.maximum(H_full - D_est, 0.0)

    # Soft Wiener masks (exact partition of unity!)
    eps = 1e-10
    Dp = D_est ** power
    Hp = H_mel ** power
    Pp = P_est ** power
    denom = Dp + Hp + Pp + eps

    m_drone = Dp / denom
    m_melody = Hp / denom
    m_perc = Pp / denom
    m_bayan = m_perc * bayan_w
    m_dayan = m_perc * dayan_w

    masks = {
        "tanpura_drone": m_drone,
        "harmonium_saaj": m_melody,
        "tabla_bayan": m_bayan,
        "tabla_dayan": m_dayan,
    }
    out = {k: np.zeros_like(x2, dtype=np.float32) for k in masks}

    for c in range(ch):
        _, _, Zc = stft(x2[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
        for k, mk in masks.items():
            _, yr = istft(Zc * mk, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
            out[k][:, c] = yr[:n].astype(np.float32)

    return out


# ═════════════════════════════════════════════════════════════════════════════
#  2. QUERY-BY-EXAMPLE SPECTRAL NMF INSTRUMENT ISOLATOR
#     (Feed a 3s solo clip of Harmonium / Rabab / Tanpura / Tabla -> pull it out!)
# ═════════════════════════════════════════════════════════════════════════════
def _nmf_learn_basis(V: np.ndarray, n_comp: int = 12, iters: int = 35, seed: int = 42) -> np.ndarray:
    """Learn non-negative spectral basis W (F, n_comp) from reference magnitude spectrogram V (F, T)."""
    rng = np.random.default_rng(seed)
    F, T = V.shape
    V = np.maximum(V.astype(np.float64), 1e-8)
    W = rng.uniform(0.1, 1.0, size=(F, n_comp))
    H = rng.uniform(0.1, 1.0, size=(n_comp, T))
    eps = 1e-10
    for _ in range(iters):
        WH = W @ H + eps
        H *= (W.T @ (V / WH)) / (W.sum(axis=0, keepdims=True).T + eps)
        WH = W @ H + eps
        W *= ((V / WH) @ H.T) / (H.sum(axis=1, keepdims=True).T + eps)
        # Normalize basis columns to unit L2 norm
        norms = np.linalg.norm(W, axis=0, keepdims=True) + eps
        W /= norms
        H *= norms.T
    return W


def _nmf_semi_supervised(V: np.ndarray, W_fixed: np.ndarray, n_bg: int = 18,
                         iters: int = 40, seed: int = 7) -> tuple[np.ndarray, np.ndarray]:
    """
    Semi-supervised NMF: hold `W_fixed` (target instrument dictionary) fixed while learning
    `W_bg` (everything else in the mix) and activations `[H_target; H_bg]`.
    Returns reconstructed target magnitude V_target and background magnitude V_bg.
    """
    rng = np.random.default_rng(seed)
    F, T = V.shape
    k_fix = W_fixed.shape[1]
    V = np.maximum(V.astype(np.float64), 1e-8)
    W_bg = rng.uniform(0.1, 1.0, size=(F, n_bg))
    W_bg /= (np.linalg.norm(W_bg, axis=0, keepdims=True) + 1e-10)
    H_fix = rng.uniform(0.05, 1.0, size=(k_fix, T))
    H_bg = rng.uniform(0.05, 1.0, size=(n_bg, T))
    eps = 1e-10

    for _ in range(iters):
        W = np.concatenate([W_fixed, W_bg], axis=1)
        H = np.concatenate([H_fix, H_bg], axis=0)
        WH = W @ H + eps
        ratio = V / WH
        # Update activations H_fix and H_bg
        H_new = H * (W.T @ ratio) / (W.sum(axis=0, keepdims=True).T + eps)
        H_fix = H_new[:k_fix, :]
        H_bg = H_new[k_fix:, :]
        # Update ONLY W_bg (keep target instrument dictionary W_fixed locked!)
        WH = W_fixed @ H_fix + W_bg @ H_bg + eps
        W_bg *= ((V / WH) @ H_bg.T) / (H_bg.sum(axis=1, keepdims=True).T + eps)
        norms = np.linalg.norm(W_bg, axis=0, keepdims=True) + eps
        W_bg /= norms
        H_bg *= norms.T

    V_target = W_fixed @ H_fix
    V_bg = W_bg @ H_bg
    return V_target.astype(np.float32), V_bg.astype(np.float32)


def extract_by_reference(
    mix_audio: np.ndarray,
    ref_source: str | Path | np.ndarray,
    sr: int = SR,
    n_basis: int = 12,
    wiener_power: float = 1.6,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """
    Query-by-Example Instrument Extractor (inspired by Banquet / NMF spectral matching):
      `ref_source` can be:
        - An instrument name from `instrument_refs/` (e.g. "harmonium", "tanpura", "tabla", "rabab", "sarangi")
        - A path to any solo reference audio file (2–15s)
        - A numpy array of the reference instrument audio
    Returns: (isolated_instrument_2d, residual_other_2d, stats_dict).
    """
    ref_label = "custom_ref"
    if isinstance(ref_source, np.ndarray):
        ref_y = _to_2d(ref_source)
    else:
        s = str(ref_source)
        p = Path(s)
        if p.exists() and p.is_file():
            ref_y = _load_audio(p, sr=sr)
            ref_label = p.stem
        else:
            refs = list_available_references()
            key = s.lower().strip()
            if key not in refs:
                raise FileNotFoundError(
                    f"No reference audio for '{s}'. Available in instrument_refs/: {list(refs.keys())}"
                )
            ref_y = _load_audio(refs[key][0], sr=sr)
            ref_label = key

    # Cap reference probe to 12s (fast basis learning)
    ref_m = ref_y[:min(len(ref_y), sr * 12)].mean(axis=1)
    mix_2d = _to_2d(mix_audio)
    n, ch = mix_2d.shape
    mix_m = mix_2d.mean(axis=1)

    n_fft, hop = 2048, 512
    _, _, Z_ref = stft(ref_m, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
    W_ref = _nmf_learn_basis(np.abs(Z_ref), n_comp=n_basis, iters=30)

    _, _, Z_mix = stft(mix_m, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
    V_t, V_b = _nmf_semi_supervised(np.abs(Z_mix), W_ref, n_bg=18, iters=35)

    Vt_p = V_t ** wiener_power
    Vb_p = V_b ** wiener_power
    mask = (Vt_p / (Vt_p + Vb_p + 1e-10)).astype(np.float32)

    iso = np.zeros_like(mix_2d, dtype=np.float32)
    res = np.zeros_like(mix_2d, dtype=np.float32)
    for c in range(ch):
        _, _, Zc = stft(mix_2d[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
        _, y_iso = istft(Zc * mask, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
        _, y_res = istft(Zc * (1.0 - mask), fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
        iso[:, c] = y_iso[:n].astype(np.float32)
        res[:, c] = y_res[:n].astype(np.float32)

    share_pct = round(float(np.mean(iso ** 2) / (np.mean(mix_2d ** 2) + 1e-12) * 100.0), 1)
    stats = {
        "instrument": ref_label,
        "method": "query_by_example_nmf",
        "energy_share_pct": share_pct,
        "note": f"🪕 Isolated '{ref_label}' via Query-by-Example Spectral NMF ({share_pct}% energy share)",
    }
    return iso, res, stats


def split_kirtan_file(src: str | Path, out_dir: str | Path) -> dict[str, str]:
    """Convenience file wrapper: splits an instrumental/Kirtan file into 4 Gurmat WAV layers."""
    y = _load_audio(src, sr=SR)
    layers = split_kirtan_acoustics(y, sr=SR)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    for k, arr in layers.items():
        p = out / f"{k}.wav"
        sf.write(str(p), np.clip(arr, -1.0, 1.0), SR, subtype="PCM_24")
        paths[k] = str(p)
    return paths
