# -*- coding: utf-8 -*-
"""
sur_taal_map.py — ਇੱਕੋ ਸੁਰ-ਤਾਲ ਨਕਸ਼ਾ (Unified Sur-Taal Map for Amrit Virasat)  (2026-12-02)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
One clean-room analysis foundation shared by Editor, Sur Sadhna, Lehra, Raag Engine, Mixer & Notebook:

  1. detect_tonic_multipitch(y, sr)   — 5-cent resolution, 16-harmonic spectral salience across
                                        drone (tanpura/sur-peti/harmonium) + vocal, with temporal
                                        steadiness weighting & 2-stage octave disambiguation.
                                        Never rounds Sa to integer semitones!
  2. detect_harmonium_sa(y, sr)       — Fast 1–4 s auto-tuner mode for live harmonium / drone.
  3. detect_taal_multiband(y, sr)     — 3-band Indian percussion flux (Bayan 35–145 Hz, Dayan
                                        150–650 Hz, Chanti 1.8–7.5 kHz), 40–480 matras/min tempo,
                                        and Bayan Tali-vs-Khali Sam alignment.
  4. analyze_intonation(f0, voiced, dt, sa_hz, tuning, raag)
                                      — Separates steady-state swars from meend/gamak glides
                                        (|df/dt| > 180 ¢/s) so ornaments are not penalized as besura.
  5. analyze_recording(...)           — Builds the complete Sur-Taal Map once per recording and
                                        caches/loads it as JSON.

Clean-room implementation in NumPy / SciPy / Librosa (zero AGPL dependencies).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

# Ensure sibling engines/music & engines/analysis are importable regardless of cwd
_HERE = Path(__file__).resolve().parent
_MUSIC = _HERE.parent / "music"
for _p in (str(_HERE), str(_MUSIC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sur as _sur  # noqa: E402

try:
    import librosa
    LIBROSA_OK = True
except Exception:
    LIBROSA_OK = False

try:
    import soundfile as sf
    SF_OK = True
except Exception:
    SF_OK = False

SR_ANALYSIS = 22050

# ═════════════════════════════════════════════════════════════════════════
#  TAAL PROFILES — Tali (Bayan-heavy) vs Khali (Bayan-silent) signatures
# ═════════════════════════════════════════════════════════════════════════
TAAL_PROFILES = {
    "Keharwa": {
        "matras": 8,
        "tali": [0],             # Sam = matra 1 (Dha Ge Na Ti)
        "khali": [4],            # Khali = matra 5 (Na Ka Dhi Na)
        "bayan_heavy": [0, 1, 6],
        "bayan_silent": [2, 3, 4, 5],
        "pattern": [1, 0, 1, 0, 1, 0, 1, 0],
    },
    "Dadra": {
        "matras": 6,
        "tali": [0],             # Sam = 1 (Dha Dhi Na)
        "khali": [3],            # Khali = 4 (Dha Ti Na)
        "bayan_heavy": [0, 1],
        "bayan_silent": [3, 4, 5],
        "pattern": [1, 0, 1, 1, 0, 1],
    },
    "Rupak": {
        "matras": 7,
        "tali": [3, 5],          # Unique: Sam (0) is KHALI (Tin Tin Na | Dhin Na | Dhin Na)
        "khali": [0],
        "bayan_heavy": [3, 5],
        "bayan_silent": [0, 1, 2],
        "pattern": [1, 1, 0, 1, 0, 1, 0],
    },
    "Jhaptaal": {
        "matras": 10,
        "tali": [0, 2, 7],       # Dhi Na | Dhi Dhi Na | Ti Na | Dhi Dhi Na
        "khali": [5],
        "bayan_heavy": [0, 2, 3, 7, 8],
        "bayan_silent": [5, 6],
        "pattern": [1, 0, 1, 1, 0, 1, 0, 1, 1, 0],
    },
    "Ektaal": {
        "matras": 12,
        "tali": [0, 4, 8, 10],   # Dhin Dhin | DhaGe TirKit | Tu Na | Kat Ta | DhaGe TirKit | Dhi Na
        "khali": [2, 6],
        "bayan_heavy": [0, 1, 2, 8, 10],
        "bayan_silent": [4, 5, 6, 7],
        "pattern": [1, 1, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
    },
    "Deepchandi": {
        "matras": 14,
        "tali": [0, 3, 10],      # Dha Dhin - | Dha Dha Tin - | Ta Tin - | Dha Dha Dhin -
        "khali": [7],
        "bayan_heavy": [0, 1, 3, 4, 10, 11, 12],
        "bayan_silent": [5, 7, 8],
        "pattern": [1, 1, 0, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 0],
    },
    "Teentaal": {
        "matras": 16,
        "tali": [0, 4, 12],      # Dha Dhin Dhin Dha | Dha Dhin Dhin Dha | Dha Tin Tin Ta | Ta Dhin Dhin Dha
        "khali": [8],
        "bayan_heavy": [0, 1, 2, 3, 4, 5, 6, 7, 13, 14, 15],
        "bayan_silent": [8, 9, 10, 11, 12],
        "pattern": [1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 1, 1, 1, 1],
    },
}


# ═════════════════════════════════════════════════════════════════════════
#  AUDIO HELPERS
# ═════════════════════════════════════════════════════════════════════════
def _prep_mono(y: np.ndarray, sr: int, max_seconds: float | None = 60.0,
               target_sr: int = SR_ANALYSIS) -> tuple[np.ndarray, int]:
    arr = np.asarray(y, dtype=np.float32)
    if arr.ndim > 1:
        arr = arr.mean(axis=1 if arr.shape[1] <= 8 else 0).astype(np.float32)
    if max_seconds and len(arr) > int(max_seconds * sr):
        mid = len(arr) // 2
        half = int(max_seconds * sr / 2)
        arr = arr[mid - half: mid + half]
    if sr != target_sr and LIBROSA_OK:
        arr = librosa.resample(arr, orig_sr=sr, target_sr=target_sr).astype(np.float32)
        sr = target_sr
    return arr, int(sr)


def load_audio(path: str | Path, sr: int = SR_ANALYSIS,
               max_seconds: float | None = 60.0, offset: float = 0.0) -> tuple[np.ndarray, int]:
    p = str(path)
    if LIBROSA_OK:
        # For long m4a/mp3 kirtan files, decode only the requested window instead of the whole file!
        dur = float(max_seconds) if max_seconds else None
        y, s = librosa.load(p, sr=sr, mono=True, offset=float(offset), duration=dur)
        return _prep_mono(y, s, max_seconds=max_seconds, target_sr=sr)
    if SF_OK:
        y, s = sf.read(p, dtype="float32")
        return _prep_mono(y, s, max_seconds=max_seconds, target_sr=s)
    raise RuntimeError("Neither librosa nor soundfile is installed.")


def _gaussian_smooth_circular(arr: np.ndarray, sigma: float = 1.2) -> np.ndarray:
    if sigma <= 0:
        return arr.copy()
    rad = max(1, int(math.ceil(3.0 * sigma)))
    x = np.arange(-rad, rad + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= k.sum()
    padded = np.concatenate([arr[-rad:], arr, arr[:rad]])
    return np.convolve(padded, k, mode="valid")


def _parabolic_peak(y: np.ndarray, idx: int, circular: bool = False) -> float:
    n = len(y)
    if circular:
        ym, y0, yp = y[(idx - 1) % n], y[idx], y[(idx + 1) % n]
    else:
        if idx <= 0 or idx >= n - 1:
            return float(idx)
        ym, y0, yp = y[idx - 1], y[idx], y[idx + 1]
    denom = ym - 2.0 * y0 + yp
    if abs(denom) < 1e-12:
        return float(idx)
    delta = 0.5 * (ym - yp) / denom
    delta = float(np.clip(delta, -0.5, 0.5))
    return float(idx) + delta


# ═════════════════════════════════════════════════════════════════════════
#  1. MULTIPITCH HARMONIC-SALIENCE TONIC (Sa) DETECTOR
# ═════════════════════════════════════════════════════════════════════════
def detect_tonic_multipitch(
    y: np.ndarray,
    sr: int,
    min_hz: float = 100.0,
    max_hz: float = 375.0,
    bin_cents: float = 5.0,
    n_harmonics: int = 16,
    harmonic_weight: float = 0.80,
    max_seconds: float = 60.0,
    a4: float = 440.0,
) -> dict:
    """
    Clean-room multipitch harmonic-salience tonic (Sa) identifier for Indian music.
    - Combines temporally steady drone/harmonium spectrum + sustained vocal spectrum
    - Accumulates weighted harmonic salience at 5-cent resolution (240 bins/octave)
    - Scores Sa + 0.60*Pa (702¢) + 0.25*Ma (498¢) without ever rounding to semitones
    - Disambiguates Madhya Sa octave within [min_hz, max_hz]
    - Estimates whether accompaniment/melody sits closer to Just Intonation or Equal Temperament
    """
    arr, sr = _prep_mono(y, sr, max_seconds=max_seconds, target_sr=SR_ANALYSIS)
    if len(arr) < 2048 or float(np.max(np.abs(arr))) < 1e-5:
        return {
            "sa_hz": _sur.sa_hz(), "note": "C", "octave": 4, "cents": 0.0,
            "confidence": 0.0, "method": "multipitch_salience",
            "tuning_fit": "just", "candidates": [],
        }

    # High-resolution STFT (8192 @ 22050 Hz → 2.69 Hz bin spacing)
    n_fft = 8192 if len(arr) >= 8192 else 4096
    hop = max(512, n_fft // 8)
    win = np.hanning(n_fft).astype(np.float32)

    n_frames = max(1, 1 + (len(arr) - n_fft) // hop)
    if len(arr) < n_fft:
        padded = np.zeros(n_fft, dtype=np.float32)
        padded[:len(arr)] = arr
        mag = np.abs(np.fft.rfft(padded * win))[:, None]
    else:
        idx = np.arange(n_fft)[None, :] + (np.arange(n_frames) * hop)[:, None]
        frames = arr[idx] * win[None, :]
        mag = np.abs(np.fft.rfft(frames, axis=1)).T  # (n_bins, n_frames)

    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    # Remove silent frames so silence does not collapse the median drone spectrum
    frame_rms = np.sqrt(np.mean(mag * mag, axis=0))
    active = frame_rms > (0.08 * np.percentile(frame_rms, 90) + 1e-9)
    mag_act = mag[:, active] if np.sum(active) >= 3 else mag

    # Steady drone spectrum (median across active frames weighted by temporal steadiness)
    med_spec = np.median(mag_act, axis=1)
    p75_spec = np.percentile(mag_act, 75, axis=1)
    mean_spec = np.mean(mag_act, axis=1) + 1e-12
    steadiness = np.clip(med_spec / mean_spec, 0.15, 1.0)
    drone_spec = med_spec * steadiness
    drone_norm = drone_spec / (float(np.max(drone_spec)) + 1e-12)
    p75_norm = p75_spec / (float(np.max(p75_spec)) + 1e-12)
    spec = 0.65 * drone_norm + 0.35 * p75_norm

    # Find local spectral peaks in [55 Hz, 4200 Hz] with parabolic frequency refinement
    lo_bin = int(np.searchsorted(freqs, 55.0))
    hi_bin = min(len(freqs) - 2, int(np.searchsorted(freqs, 4200.0)))
    sub = spec[lo_bin:hi_bin]
    if len(sub) < 5:
        return {
            "sa_hz": _sur.sa_hz(), "note": "C", "octave": 4, "cents": 0.0,
            "confidence": 0.0, "method": "multipitch_salience",
            "tuning_fit": "just", "candidates": [],
        }

    # Local maxima above noise floor (3% of global peak)
    peak_thresh = max(0.025 * float(np.max(sub)), float(np.percentile(sub, 65)))
    is_peak = (sub[1:-1] > sub[:-2]) & (sub[1:-1] >= sub[2:]) & (sub[1:-1] > peak_thresh)
    peak_indices = np.where(is_peak)[0] + 1 + lo_bin

    # Keep strongest 180 peaks to stay fast & clean
    if len(peak_indices) > 180:
        top_order = np.argsort(spec[peak_indices])[-180:]
        peak_indices = peak_indices[top_order]

    df = sr / n_fft
    peak_freqs = []
    peak_amps = []
    for bi in peak_indices:
        refined_bin = _parabolic_peak(spec, int(bi), circular=False)
        f_hz = refined_bin * df
        if f_hz >= 50.0:
            peak_freqs.append(f_hz)
            # Log-compressed amplitude (prevents one loud shrill overtone from dominating)
            peak_amps.append(math.log1p(12.0 * float(spec[bi])))

    peak_freqs = np.asarray(peak_freqs, dtype=np.float64)
    peak_amps = np.asarray(peak_amps, dtype=np.float64)

    # Pitch-class circular salience (240 bins @ 5¢) + linear log-frequency salience (55 Hz .. 1100 Hz)
    ref_hz = 55.0
    bins_per_oct = int(round(1200.0 / bin_cents))
    n_oct_bins = int(round(1200.0 * math.log2(1200.0 / ref_hz) / bin_cents)) + 1
    pc_sal = np.zeros(bins_per_oct, dtype=np.float64)
    oct_sal = np.zeros(n_oct_bins, dtype=np.float64)

    for h in range(1, n_harmonics + 1):
        w = harmonic_weight ** (h - 1)
        f0s = peak_freqs / h
        valid = (f0s >= ref_hz) & (f0s < 1100.0)
        if not np.any(valid):
            continue
        c_abs = 1200.0 * np.log2(f0s[valid] / ref_hz)
        b_abs = np.round(c_abs / bin_cents).astype(int)
        b_pc = np.mod(b_abs, bins_per_oct)
        weights = peak_amps[valid] * w
        np.add.at(pc_sal, b_pc, weights)
        in_range = (b_abs >= 0) & (b_abs < n_oct_bins)
        np.add.at(oct_sal, b_abs[in_range], weights[in_range])

    pc_smooth = _gaussian_smooth_circular(pc_sal, sigma=max(1.0, 6.0 / bin_cents))

    # Indian tonic structural score: Sa + 0.60 * Pa (701.96¢) + 0.25 * Ma (498.04¢)
    # Subtract a gentle Pa-as-Sa trap penalty only slightly via fifth/fourth balance
    pa_shift = int(round(701.955 / bin_cents))
    ma_shift = int(round(498.045 / bin_cents))
    tonic_score = (
        pc_smooth
        + 0.60 * np.roll(pc_smooth, -pa_shift)
        + 0.25 * np.roll(pc_smooth, -ma_shift)
    )

    best_bin = int(np.argmax(tonic_score))
    refined_pc_bin = _parabolic_peak(tonic_score, best_bin, circular=True) % bins_per_oct
    best_cents_from_ref = refined_pc_bin * bin_cents

    # Confidence: separation from strongest competing peak at least ±45¢ away
    excl = int(round(45.0 / bin_cents))
    mask = np.ones(bins_per_oct, dtype=bool)
    for d in range(-excl, excl + 1):
        mask[(best_bin + d) % bins_per_oct] = False
    second_val = float(np.max(tonic_score[mask])) if np.any(mask) else 0.0
    best_val = float(tonic_score[best_bin])
    conf = float(np.clip((best_val - second_val) / (best_val + 1e-9) * 2.5, 0.0, 1.0))

    # Collect top 3 distinct pitch-class candidates
    candidates = []
    tmp = tonic_score.copy()
    for _ in range(3):
        bi = int(np.argmax(tmp))
        val = float(tmp[bi])
        if val <= 0:
            break
        rb = _parabolic_peak(tonic_score, bi, circular=True) % bins_per_oct
        f_rep = ref_hz * 2.0 ** ((rb * bin_cents) / 1200.0)
        while f_rep < min_hz:
            f_rep *= 2.0
        while f_rep > max_hz:
            f_rep /= 2.0
        n_str, c_off = _sur.describe(f_rep, a4=a4)
        candidates.append({"note": n_str, "cents": c_off, "hz": round(f_rep, 2),
                           "score": round(val / (best_val + 1e-9), 3)})
        for d in range(-excl, excl + 1):
            tmp[(bi + d) % bins_per_oct] = -1.0

    # Stage 2: Octave disambiguation within [min_hz, max_hz]
    oct_smooth = np.convolve(oct_sal, np.hanning(5) / np.hanning(5).sum(), mode="same")
    base_hz = ref_hz * 2.0 ** (best_cents_from_ref / 1200.0)
    oct_cands = []
    f_try = base_hz
    while f_try < min_hz:
        f_try *= 2.0
    while f_try <= max_hz:
        oct_cands.append(f_try)
        f_try *= 2.0
    if not oct_cands:
        # Closest octave to midpoint of [min_hz, max_hz]
        mid_f = math.sqrt(min_hz * max_hz)
        k = round(math.log2(mid_f / base_hz))
        oct_cands = [base_hz * (2.0 ** k)]

    best_sa = oct_cands[0]
    best_oct_score = -1.0
    tot_oct_energy = float(np.sum(oct_smooth)) + 1e-9
    for fc in oct_cands:
        b0 = int(round(1200.0 * math.log2(fc / ref_hz) / bin_cents))
        b_low = int(round(1200.0 * math.log2(max(ref_hz, fc / 2.0) / ref_hz) / bin_cents))
        b_hi = int(round(1200.0 * math.log2(fc * 2.0 / ref_hz) / bin_cents))
        e_fund = float(np.max(oct_smooth[max(0, b0 - 3):min(n_oct_bins, b0 + 4)])) if 0 <= b0 < n_oct_bins else 0.0
        e_kharaj = float(np.max(oct_smooth[max(0, b_low - 3):min(n_oct_bins, b_low + 4)])) if 0 <= b_low < n_oct_bins else 0.0
        # Melodic register fit: Indian vocal/harmonium spends most energy in [0.72*Sa, 2.15*Sa]
        r_lo = max(0, int(round(1200.0 * math.log2(max(ref_hz, fc * 0.72) / ref_hz) / bin_cents)))
        r_hi = min(n_oct_bins, int(round(1200.0 * math.log2(min(1150.0, fc * 2.15) / ref_hz) / bin_cents)))
        reg_share = float(np.sum(oct_smooth[r_lo:r_hi])) / tot_oct_energy
        # Slight natural vocal prior centered around 175 Hz (spans C3=131 male to G#3=208 female)
        prior = math.exp(-0.5 * (math.log2(fc / 175.0) / 0.85) ** 2)
        sc = (e_fund / (float(np.max(oct_smooth)) + 1e-9)) * 0.55 + (e_kharaj / (float(np.max(oct_smooth)) + 1e-9)) * 0.15 + reg_share * 0.45 + 0.15 * prior
        if sc > best_oct_score:
            best_oct_score = sc
            best_sa = fc

    # Estimate whether spectral swars sit closer to 5-limit Just Intonation or 12-TET Equal Temperament
    ji_score = 0.0
    et_score = 0.0
    for sw_name, ji_r in (("Ga", 5 / 4), ("Dha", 5 / 3), ("Ni", 15 / 8), ("ga", 6 / 5), ("dha", 8 / 5)):
        ji_c = 1200.0 * math.log2(ji_r)
        et_c = _sur.SWAR_SEMI[sw_name] * 100.0
        b_ji = int(round((best_cents_from_ref + ji_c) / bin_cents)) % bins_per_oct
        b_et = int(round((best_cents_from_ref + et_c) / bin_cents)) % bins_per_oct
        ji_score += float(pc_smooth[b_ji])
        et_score += float(pc_smooth[b_et])
    tuning_fit = "just" if ji_score >= et_score else "equal"

    note_oct, cents_off = _sur.describe(best_sa, a4=a4)
    note_only = note_oct.rstrip("0123456789-")
    oct_num = int(note_oct[len(note_only):])

    return {
        "sa_hz": round(float(best_sa), 3),
        "note": note_only,
        "octave": oct_num,
        "note_full": note_oct,
        "cents": round(float(cents_off), 1),
        "confidence": round(conf, 3),
        "tuning_fit": tuning_fit,
        "method": "multipitch_salience",
        "candidates": candidates,
    }


def detect_harmonium_sa(y: np.ndarray, sr: int, a4: float = 440.0) -> dict:
    """
    Fast auto-tuner mode (like iTablaPro's Auto-Tuner):
    Listen to 1–4 seconds of a held harmonium note or drone and return exact Sa Hz + cents.
    """
    res = detect_tonic_multipitch(y, sr, min_hz=100.0, max_hz=440.0,
                                  bin_cents=2.5, n_harmonics=12, max_seconds=8.0, a4=a4)
    res["method"] = "harmonium_autotuner"
    return res


# ═════════════════════════════════════════════════════════════════════════
#  2. MULTI-BAND INDIAN PERCUSSION TAAL & SAM DETECTOR
# ═════════════════════════════════════════════════════════════════════════
def _band_flux(S_perc: np.ndarray, freqs: np.ndarray, f_lo: float, f_hi: float) -> np.ndarray:
    mask = (freqs >= f_lo) & (freqs <= f_hi)
    if not np.any(mask):
        return np.zeros(S_perc.shape[1], dtype=np.float64)
    sub = np.log1p(10.0 * S_perc[mask, :])
    diff = np.maximum(0.0, np.diff(sub, axis=1, prepend=sub[:, :1]))
    flux = np.mean(diff, axis=0)
    # Subtract local moving average to sharpen attacks
    win = min(15, max(3, len(flux) // 20))
    if win >= 3:
        ker = np.ones(win) / win
        bg = np.convolve(flux, ker, mode="same")
        flux = np.maximum(0.0, flux - 0.75 * bg)
    mx = float(np.percentile(flux, 98)) + 1e-9
    return np.clip(flux / mx, 0.0, 2.5)


def detect_taal_multiband(y: np.ndarray, sr: int, max_seconds: float = 60.0) -> dict:
    """
    Multi-band Indian percussion Taal, Matra Tempo (mpm) & Sam detector.
    - Separates percussive layer via HPSS
    - Computes 3 Indian drum bands: Bayan/Daga (35–145 Hz), Dayan (150–650 Hz), Chanti (1.8–7.5 kHz)
    - Estimates matras/min (40–480 mpm) via autocorrelation tempogram with octave disambiguation
    - Scores known taals (Keharwa, Dadra, Rupak, Jhaptaal, Ektaal, Deepchandi, Teentaal) by
      aligning Bayan Tali-vs-Khali contrast + cycle periodicity
    """
    arr, sr = _prep_mono(y, sr, max_seconds=max_seconds, target_sr=SR_ANALYSIS)
    if not LIBROSA_OK or len(arr) < sr * 2:
        return {
            "taal": "Unknown", "matras": 0, "mpm": 0.0, "bpm": 0.0, "laya": "",
            "sam_times": [], "confidence": 0.0, "percussive_ratio": 0.0,
            "bayan_ratio": 0.0, "top3": [], "pattern": [],
        }

    n_fft, hop = 2048, 256
    S = np.abs(librosa.stft(arr, n_fft=n_fft, hop_length=hop))
    # Soft HPSS (margin=1.0): Indian tabla (dayan + bayan) is pitched/tonal, so harsh HPSS erases it!
    H, P = librosa.decompose.hpss(S, margin=1.0)
    rms_h = float(np.sqrt(np.mean(H * H)))
    rms_p = float(np.sqrt(np.mean(P * P)))
    perc_ratio = rms_p / (rms_h + rms_p + 1e-12)

    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    frame_dt = hop / sr

    # Blend raw STFT + percussive STFT so pitched Bayan/Dayan attacks are preserved while drone stays flat
    S_atk = 0.55 * P + 0.45 * S
    flux_bayan = _band_flux(S_atk, freqs, 35.0, 145.0)
    flux_dayan = _band_flux(S_atk, freqs, 150.0, 650.0)
    flux_chanti = _band_flux(P, freqs, 1800.0, 7500.0)

    bayan_rms = float(np.sqrt(np.mean(S_atk[(freqs >= 35.0) & (freqs <= 145.0), :] ** 2)))
    bayan_ratio = bayan_rms / (float(np.sqrt(np.mean(S_atk * S_atk))) + 1e-12)

    # Honesty gate: very little percussive amplitude or no rhythmic attack spikes (e.g. a-capella alaap)
    flux_all_raw = 0.45 * flux_bayan + 0.35 * flux_dayan + 0.20 * flux_chanti
    crest = float(np.percentile(flux_all_raw, 98) / (np.mean(flux_all_raw) + 1e-9))
    if perc_ratio < 0.08 or crest < 2.2 or float(np.max(flux_dayan + flux_bayan)) < 1e-4:
        return {
            "taal": "No rhythm / Alaap", "matras": 0, "mpm": 0.0, "bpm": 0.0,
            "laya": "", "sam_times": [], "confidence": 0.0,
            "percussive_ratio": round(perc_ratio, 3),
            "bayan_ratio": round(bayan_ratio, 3), "top3": [], "pattern": [],
        }

    flux_all = flux_all_raw
    n_f = len(flux_all)

    # Autocorrelation of combined novelty to find matra period (40 .. 480 matras/min)
    fa = flux_all - np.mean(flux_all)
    fft_n = 1 << int(math.ceil(math.log2(2 * n_f)))
    ac = np.fft.irfft(np.abs(np.fft.rfft(fa, fft_n)) ** 2, fft_n)[:n_f]
    ac = ac / (ac[0] + 1e-12)

    fb = flux_bayan - np.mean(flux_bayan)
    ac_bayan = np.fft.irfft(np.abs(np.fft.rfft(fb, fft_n)) ** 2, fft_n)[:n_f]
    ac_bayan = ac_bayan / (ac_bayan[0] + 1e-12)

    lag_min = max(4, int(round((60.0 / 480.0) / frame_dt)))
    lag_max = min(n_f // 3, int(round((60.0 / 40.0) / frame_dt)))
    if lag_max <= lag_min + 2:
        return {
            "taal": "Unknown", "matras": 0, "mpm": 0.0, "bpm": 0.0,
            "laya": "", "sam_times": [], "confidence": 0.0,
            "percussive_ratio": round(perc_ratio, 3),
            "bayan_ratio": round(bayan_ratio, 3), "top3": [], "pattern": [],
        }

    # Combine lag strength + harmonic reinforcement (lag, 2*lag) + gentle madhya-laya prior (110 mpm)
    lags = np.arange(lag_min, lag_max + 1)
    mpms = 60.0 / (lags * frame_dt)
    lag_scores = np.zeros(len(lags), dtype=np.float64)
    for idx_l, lag in enumerate(lags):
        s = max(0.0, ac[lag])
        if 2 * lag < n_f:
            s += 0.50 * max(0.0, ac[2 * lag])
        if 3 * lag < n_f:
            s += 0.25 * max(0.0, ac[3 * lag])
        # Mild log-Gaussian prior centered at 120 matras/min (avoids 2x/0.5x octave confusion)
        prior = math.exp(-0.5 * (math.log2(mpms[idx_l] / 120.0) / 1.15) ** 2)
        lag_scores[idx_l] = s * (0.65 + 0.35 * prior)

    best_lag_idx = int(np.argmax(lag_scores))
    matra_lag = _parabolic_peak(lag_scores, best_lag_idx, circular=False) + lag_min
    matra_period = float(matra_lag) * frame_dt
    mpm = 60.0 / matra_period

    # Lock matra grid phase (0 .. matra_lag-1) maximizing combined onset energy
    step_int = max(1, int(round(matra_lag)))
    best_phase = 0
    best_phase_e = -1.0
    for ph in range(step_int):
        grid = np.round(ph + np.arange(0, int((n_f - ph) / matra_lag)) * matra_lag).astype(int)
        grid = grid[grid < n_f]
        if len(grid) == 0:
            continue
        e = float(np.mean(flux_all[grid]))
        if e > best_phase_e:
            best_phase_e = e
            best_phase = ph

    # Sample Bayan & total attack strength around each matra (±2 frames window)
    n_matras_total = int((n_f - best_phase) / matra_lag)
    grid_frames = np.round(best_phase + np.arange(n_matras_total) * matra_lag).astype(int)
    grid_frames = grid_frames[grid_frames < n_f]
    n_matras_total = len(grid_frames)
    if n_matras_total < 8:
        return {
            "taal": "Unknown", "matras": 0, "mpm": round(mpm, 1),
            "bpm": round(mpm, 1), "laya": _sur.laya(mpm),
            "sam_times": [], "confidence": 0.0,
            "percussive_ratio": round(perc_ratio, 3),
            "bayan_ratio": round(bayan_ratio, 3), "top3": [], "pattern": [],
        }

    bayan_seq = np.array([
        float(np.max(flux_bayan[max(0, g - 2):min(n_f, g + 3)])) for g in grid_frames
    ])
    all_seq = np.array([
        float(np.max(flux_all[max(0, g - 2):min(n_f, g + 3)])) for g in grid_frames
    ])

    # Normalize matra-level sequences
    b_norm = bayan_seq / (float(np.mean(bayan_seq)) + 1e-9)
    a_norm = all_seq / (float(np.mean(all_seq)) + 1e-9)

    # Score every taal profile across every cyclic phase shift
    scored = []
    for name, prof in TAAL_PROFILES.items():
        nm = prof["matras"]
        if n_matras_total < nm:
            continue
        # Fold matra sequences modulo nm
        b_fold = np.zeros(nm, dtype=np.float64)
        a_fold = np.zeros(nm, dtype=np.float64)
        counts = np.zeros(nm, dtype=np.float64)
        for i in range(n_matras_total):
            r = i % nm
            b_fold[r] += b_norm[i]
            a_fold[r] += a_norm[i]
            counts[r] += 1.0
        b_fold /= np.maximum(counts, 1.0)
        a_fold /= np.maximum(counts, 1.0)

        # Cycle autocorrelation at lag = nm * matra_lag (both bayan and all)
        cyc_lag = int(round(nm * matra_lag))
        cyc_ac = 0.0
        if cyc_lag < n_f:
            lo_w, hi_w = max(1, cyc_lag - 3), min(n_f, cyc_lag + 4)
            cyc_ac = 0.6 * float(np.max(ac_bayan[lo_w:hi_w])) + 0.4 * float(np.max(ac[lo_w:hi_w]))
            cyc_ac = max(0.0, cyc_ac)

        # Find best phase shift (where Sam lands)
        best_shift = 0
        best_sc = -1e9
        tali_idx = prof["bayan_heavy"]
        khali_idx = prof["bayan_silent"]
        for sh in range(nm):
            bf = np.roll(b_fold, -sh)
            af = np.roll(a_fold, -sh)
            b_tali = float(np.mean(bf[tali_idx]))
            b_khali = float(np.mean(bf[khali_idx]))
            contrast = (b_tali - b_khali) / (b_tali + b_khali + 1e-9)
            # Sam accent: for Rupak, Sam is khali (high Dayan/all, low Bayan); others high Bayan+all
            if name == "Rupak":
                sam_bonus = 0.25 * (af[0] - bf[0])
            else:
                sam_bonus = 0.25 * (0.6 * bf[0] + 0.4 * af[0] - float(np.mean(bf)))
            sc = 0.55 * cyc_ac + 0.35 * max(-0.5, contrast) + sam_bonus
            if sc > best_sc:
                best_sc = sc
                best_shift = sh

        scored.append({
            "taal": name,
            "matras": nm,
            "score": round(float(best_sc), 3),
            "shift": int(best_shift),
            "cycle_ac": round(float(cyc_ac), 3),
            "pattern": prof["pattern"],
        })

    scored.sort(key=lambda x: -x["score"])
    if not scored:
        return {
            "taal": "Unknown", "matras": 0, "mpm": round(mpm, 1),
            "bpm": round(mpm, 1), "laya": _sur.laya(mpm),
            "sam_times": [], "confidence": 0.0,
            "percussive_ratio": round(perc_ratio, 3),
            "bayan_ratio": round(bayan_ratio, 3), "top3": [], "pattern": [],
        }

    top = scored[0]
    margin = (top["score"] - scored[1]["score"]) if len(scored) > 1 else top["score"]
    conf = float(np.clip(0.5 * top["cycle_ac"] + 0.5 * max(0.0, margin * 3.0), 0.0, 1.0))

    # Compute exact Sam timestamps in seconds
    nm = top["matras"]
    sh = top["shift"]
    sam_indices = list(range(sh, n_matras_total, nm))
    sam_times = [round(float(grid_frames[i] * frame_dt), 3) for i in sam_indices]

    return {
        "taal": top["taal"],
        "matras": nm,
        "mpm": round(float(mpm), 1),
        "bpm": round(float(mpm), 1),
        "beats": nm,
        "laya": _sur.laya(mpm),
        "sam_times": sam_times,
        "confidence": round(conf, 3),
        "percussive_ratio": round(perc_ratio, 3),
        "bayan_ratio": round(bayan_ratio, 3),
        "pattern": top["pattern"],
        "top3": [{"taal": s["taal"], "matras": s["matras"], "score": s["score"]} for s in scored[:3]],
    }


# ═════════════════════════════════════════════════════════════════════════
#  3. INTONATION & MEEND / GAMAK ANALYZER
# ═════════════════════════════════════════════════════════════════════════
def analyze_intonation(
    f0: np.ndarray,
    voiced: np.ndarray,
    dt: float,
    sa_hz: float,
    tuning: str = "just",
    raag: str | None = None,
    instrument: str = "tanpura",
    meend_vel_cents_s: float = 180.0,
    min_frames: int = 6,
) -> dict:
    """
    Analyze continuous vocal pitch contour against Sa + tuning/raag shrutis:
    - Separates steady-state swar frames from rapid meend/gamak glides (|dC/dt| > meend_vel_cents_s)
    - Computes steady-state accuracy %, stability (MAD in cents), per-swar bias, and meend stats
    """
    f0 = np.asarray(f0, dtype=np.float64)
    voiced = np.asarray(voiced, dtype=bool)
    good = voiced & np.isfinite(f0) & (f0 > 30.0)
    n_good = int(np.sum(good))
    if n_good < min_frames:
        return {
            "voiced_s": round(n_good * dt, 2),
            "on_share": 0.0,
            "stability_cents": 0.0,
            "meend_share": 0.0,
            "meend_count": 0,
            "tuning": tuning,
            "raag": raag,
            "swars": [],
        }

    cents_all = np.full(len(f0), np.nan, dtype=np.float64)
    cents_all[good] = 1200.0 * np.log2(f0[good] / sa_hz)

    # Pitch velocity in cents/sec (central difference where neighbors are voiced)
    vel = np.zeros(len(f0), dtype=np.float64)
    if dt > 0 and len(f0) >= 3:
        for i in range(1, len(f0) - 1):
            if good[i] and good[i - 1] and good[i + 1]:
                vel[i] = abs(cents_all[i + 1] - cents_all[i - 1]) / (2.0 * dt)
            elif good[i] and good[i - 1]:
                vel[i] = abs(cents_all[i] - cents_all[i - 1]) / dt
            elif good[i] and good[i + 1]:
                vel[i] = abs(cents_all[i + 1] - cents_all[i]) / dt

    is_meend = good & (vel > meend_vel_cents_s)
    is_steady = good & (~is_meend)

    # Count distinct meend/gamak glide runs (≥ 3 consecutive glide frames)
    meend_count = 0
    run = 0
    for flag in is_meend:
        if flag:
            run += 1
        else:
            if run >= 3:
                meend_count += 1
            run = 0
    if run >= 3:
        meend_count += 1

    # Evaluate steady-state frames against true tuning/raag targets
    steady_idx = np.where(is_steady)[0]
    if len(steady_idx) == 0:
        steady_idx = np.where(good)[0]

    on_count = 0
    all_offs = []
    groups: dict[tuple[int, int], list[float]] = {}
    for i in steady_idx:
        info = _sur.nearest_swar(float(f0[i]), sa=sa_hz, tuning=tuning, raag=raag)
        tol = _sur.tolerance_cents(info["name"], instrument=instrument, raag=raag)
        off = float(info["off"])
        all_offs.append(off)
        if abs(off) <= tol:
            on_count += 1
        groups.setdefault((info["octave"], info["pc"]), []).append(off)

    on_share = on_count / max(len(steady_idx), 1)
    # Stability = median absolute deviation from per-swar median (lower = steadier voice)
    mads = []
    rows = []
    for (octv, pc), offs in groups.items():
        if len(offs) < min_frames:
            continue
        arr_o = np.asarray(offs, dtype=np.float64)
        med = float(np.median(arr_o))
        mad = float(np.median(np.abs(arr_o - med)))
        mads.append(mad)
        sw_name = _sur.SEMI_TO_SWAR[pc]
        tol = _sur.tolerance_cents(sw_name, instrument=instrument, raag=raag)
        rows.append({
            "pa": _sur.SWAR_PA[pc],
            "name": sw_name,
            "pc": pc,
            "octave": octv,
            "off": round(med, 1),
            "jitter_cents": round(mad, 1),
            "tol_cents": tol,
            "frames": len(offs),
            "share": round(len(offs) / len(steady_idx), 3),
            "status": "ਠੀਕ" if abs(med) <= tol else ("ਉੱਚਾ" if med > tol else "ਨੀਵਾਂ"),
        })
    rows.sort(key=lambda r: -r["frames"])

    return {
        "voiced_s": round(n_good * dt, 2),
        "steady_s": round(len(steady_idx) * dt, 2),
        "on_share": round(float(on_share), 3),
        "stability_cents": round(float(np.median(mads)) if mads else 0.0, 1),
        "meend_share": round(float(np.sum(is_meend) / max(n_good, 1)), 3),
        "meend_count": int(meend_count),
        "tuning": tuning,
        "raag": raag,
        "swars": rows,
    }


# ═════════════════════════════════════════════════════════════════════════
#  4. UNIFIED SUR-TAAL MAP (ONE CALL FOR THE WHOLE STUDIO)
# ═════════════════════════════════════════════════════════════════════════
def analyze_recording(
    audio_or_path,
    sr: int | None = None,
    sa_hz: float | None = None,
    raag_hint: str | None = None,
    tuning: str = "auto",
    max_seconds: float = 60.0,
) -> dict:
    """
    Build the unified Sur-Taal Map for a recording (file path or numpy array).
    Returns a JSON-serializable dict used by Editor, Sur Sadhna, Lehra, Raag Engine, Mixer & Notebook.
    """
    source = None
    if isinstance(audio_or_path, (str, Path)):
        source = str(Path(audio_or_path).expanduser())
        # Skip intro announcement (if long file) by trying offset=45s first, falling back to 0s
        y, sr = load_audio(source, sr=SR_ANALYSIS, max_seconds=max_seconds, offset=45.0)
        if len(y) < sr * 4:
            y, sr = load_audio(source, sr=SR_ANALYSIS, max_seconds=max_seconds, offset=0.0)
    else:
        sr = int(sr or SR_ANALYSIS)
        y, sr = _prep_mono(audio_or_path, sr, max_seconds=max_seconds, target_sr=SR_ANALYSIS)

    duration_s = round(len(y) / sr, 2)

    # 1. Exact sub-semitone Sa via multipitch harmonic salience
    if sa_hz is None:
        sa_info = detect_tonic_multipitch(y, sr, max_seconds=max_seconds)
        sa_info["estimated"] = True
    else:
        n_str, c_off = _sur.describe(float(sa_hz))
        note_only = n_str.rstrip("0123456789-")
        oct_num = int(n_str[len(note_only):])
        sa_info = {
            "sa_hz": round(float(sa_hz), 3),
            "note": note_only,
            "octave": oct_num,
            "note_full": n_str,
            "cents": round(float(c_off), 1),
            "confidence": 1.0,
            "tuning_fit": _sur.load().get("tuning", "just"),
            "method": "user_fixed",
            "estimated": False,
            "candidates": [],
        }

    eff_sa = float(sa_info["sa_hz"])
    eff_tuning = sa_info.get("tuning_fit", "just") if tuning == "auto" else tuning

    # 2. Raag identification anchored on exact sub-semitone Sa
    raag_res = {"top": raag_hint or "Unknown", "confidence": "0%", "certain": False, "top3": []}
    f0 = voiced = None
    dt = 0.01
    try:
        import raag_engine as _re
        f0, voiced, _prob, dt = _re.pitch_track(y, sr, max_seconds=max_seconds)
        raag_res = _re.identify(y, sr, sa_hz=eff_sa)
    except Exception as e:
        raag_res["error"] = str(e)

    active_raag = raag_hint or (raag_res.get("top") if raag_res.get("certain") else None)

    # 3. Intonation & Meend/Gamak analysis on the vocal pitch track
    if f0 is not None and voiced is not None:
        inst = "harmonium" if eff_tuning == "equal" else "tanpura"
        intonation = analyze_intonation(f0, voiced, dt, eff_sa, tuning=eff_tuning,
                                        raag=active_raag, instrument=inst)
    else:
        intonation = {"voiced_s": 0.0, "on_share": 0.0, "stability_cents": 0.0,
                      "meend_share": 0.0, "meend_count": 0, "tuning": eff_tuning, "swars": []}

    # 4. Multi-band Taal, Laya & Sam detection
    taal_res = detect_taal_multiband(y, sr, max_seconds=max_seconds)

    return {
        "schema": "sur_taal_map_v1",
        "source": source,
        "duration_s": duration_s,
        "sa": sa_info,
        "tuning": eff_tuning,
        "raag": raag_res,
        "intonation": intonation,
        "taal": taal_res,
    }


def save_map(sur_taal_map: dict, path: str | Path) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(sur_taal_map, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(p)


def load_map(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
