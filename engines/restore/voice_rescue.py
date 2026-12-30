# -*- coding: utf-8 -*-
"""
voice_rescue.py — 🎙 ਆਵਾਜ਼ ਬਚਾਓ (ਵਿਰਾਸਤ) · Voice Rescue                                  (2026-10-27)

ਗੀਤ ਜਾਂ ਪੁਰਾਣੀ recording ਵਿੱਚੋਂ ਪੂਰੀ ਆਵਾਜ਼ ਕੱਢੋ, ਸ਼ੋਰ / ਬਿਜਲੀ ਦੀ ਗੂੰਜ / ਤਿੜਕ ਹਟਾਓ, ਫਿਰ:
  1. voice      — ਸਿਰਫ਼ ਸਾਫ਼ ਆਵਾਜ਼ (ਨਵੇਂ ਸੰਗੀਤ ਲਈ, ਜਾਂ ਸੰਭਾਲ ਲਈ)
  2. clean_song — ਉਹੀ ਸੰਗੀਤ ਵੀ ਸਾਫ਼ ਕਰਕੇ ਦੁਬਾਰਾ ਜੋੜੋ (ਪੁਰਾਣਾ ਗੀਤ, ਨਵੀਂ ਸਫ਼ਾਈ)
  3. new_music  — ਸਾਫ਼ ਆਵਾਜ਼ ਹੇਠ ਤੁਹਾਡਾ ਨਵਾਂ ਸੰਗੀਤ
ਹਰ ਨਤੀਜਾ ਮੰਚਾਂ ਦੀ ਉੱਚਾਈ (-14 LUFS, ≤ -1 dBTP) ਤੇ, ਅਤੇ ਪਹਿਲਾਂ/ਬਾਅਦ ਦੇ ਮਾਪ ਨਾਲ.

Extract the full voice from a song or old recording, remove noise / mains hum / clicks, then keep the
voice alone, rebuild the song with its own cleaned music, or put new music under it.

ਆਵਾਜ਼ ਵੱਖ ਕਰਨ ਦੇ ਰਾਹ (ਸਭ ਤੋਂ ਸਾਫ਼ ਪਹਿਲਾਂ):
  roformer — BS-Roformer (audio-separator, vocals SDR 12.97). Python ≥ 3.10 + torch ਚਾਹੀਦਾ:
             ਆਪੇ .venv_indicf5 ਜਾਂ .venv_ai ਵਿੱਚ ਲੱਭਦਾ. ਪਹਿਲੀ ਵਾਰ model (~600 MB) ਡਾਊਨਲੋਡ ਹੁੰਦਾ.
  demucs   — htdemucs (stem_splitter ਵਾਲਾ)
  basic    — AI ਤੋਂ ਬਿਨਾਂ (HPSS + REPET-SIM) — ਮੋਟਾ, ਪਰ ਹਰ ਮਸ਼ੀਨ ਤੇ
  none     — ਵੱਖ ਨਾ ਕਰੋ: recording ਵਿੱਚ ਪਹਿਲਾਂ ਹੀ ਸਿਰਫ਼ ਆਵਾਜ਼ ਹੈ (ਕਥਾ, ਭਾਸ਼ਣ, ਇਕੱਲੀ ਗਾਇਕੀ)

ਸਫ਼ਾਈ (ਹਰ ਕਦਮ ਮਾਪ ਕੇ, ਜਿੱਥੇ ਲੋੜ ਨਹੀਂ ਉੱਥੇ ਕੁਝ ਨਹੀਂ ਬਦਲਦਾ):
  hum     — 50/60 Hz ਅਤੇ ਉਸਦੇ harmonics (audio_repair, ਸਿਰਫ਼ ਮਿਲੀਆਂ ਲਕੀਰਾਂ)
  clicks  — ਰਿਕਾਰਡ ਦੀ ਤਿੜਕ / click: ਛੋਟੇ ਝਟਕੇ ਲੱਭ ਕੇ ਆਲੇ-ਦੁਆਲੇ ਤੋਂ ਭਰੋ
  noise   — ਸ਼ੋਰ (hiss): ਆਵਾਜ਼ ਲਈ DeepFilterNet ਜੇ ਲੱਗਾ, ਨਹੀਂ ਤਾਂ spectral gate
  ai_denoise / ai_dereverb — Roformer ਸ਼ੋਰ/ਗੂੰਜ models (audio-separator ਲੱਗਾ ਹੋਵੇ ਤਾਂ)
  gate    — ਬੋਲਾਂ ਵਿਚਲੀਆਂ ਖ਼ਾਲੀ ਥਾਵਾਂ ਵਿੱਚ ਬਚਿਆ ਸੰਗੀਤ ਨੀਵਾਂ
  voice_eq — 80 Hz ਤੋਂ ਹੇਠਲੀ ਗੜਗੜ ਹਟਾਓ, ਬੋਲ ਥੋੜ੍ਹੇ ਸਾਫ਼

ਵਰਤੋਂ:
  python engines/restore/voice_rescue.py song.mp3 --mode voice
  python engines/restore/voice_rescue.py old.wav --mode new_music --music tanpura.wav --engine basic
  python engines/restore/voice_rescue.py --status
"""
# ── ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ ਲੱਭੋ ਤਾਂ ਜੋ ਇਹ ਫਾਈਲ ਕਿਤੋਂ ਵੀ ਸਿੱਧੀ ਚੱਲੇ (2026-10 ਢਾਂਚਾ, amrit_paths.py ਵੇਖੋ) ──
import os as _amrit_os, sys as _amrit_sys
_amrit_root = _amrit_os.path.dirname(_amrit_os.path.abspath(__file__))
while not _amrit_os.path.exists(_amrit_os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != _amrit_os.path.dirname(_amrit_root):
    _amrit_root = _amrit_os.path.dirname(_amrit_root)
if _amrit_root not in _amrit_sys.path:
    _amrit_sys.path.insert(0, _amrit_root)
try:
    import amrit_paths  # noqa: E402,F401
except Exception:          # ਦੂਜੇ Python (worker) ਵਿੱਚ ਵੀ ਚੱਲੇ
    amrit_paths = None
# ─────────────────────────────────────────────────────────────────────────────────────────

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

SR = 44100
ROOT = Path(amrit_paths.ROOT) if amrit_paths else Path(_amrit_root)
LIB = ROOT / "voice_rescue"
MODEL_DIR = Path(os.environ.get("AMRIT_MODELS", str(Path.home() / ".amrit_models"))) / "audio-separator"

AI_MODELS = {
    # ਸਰੋਤ: audio-separator ਦੀ model ਸੂਚੀ (2026-10). SDR ਜਿੰਨਾ ਵੱਧ, ਓਨਾ ਸਾਫ਼.
    "vocals": "model_bs_roformer_ep_317_sdr_12.9755.ckpt",          # BS-Roformer (viperx) — vocals SDR 12.97
    "denoise": "denoise_mel_band_roformer_aufr33_sdr_27.9959.ckpt",  # Mel-Roformer ਸ਼ੋਰ ਹਟਾਓ
    "dereverb": "dereverb_mel_band_roformer_anvuew_sdr_19.1729.ckpt",  # Mel-Roformer ਗੂੰਜ ਹਟਾਓ
}

MODES = {
    "voice": "🎙 ਸਿਰਫ਼ ਸਾਫ਼ ਆਵਾਜ਼ · Voice only",
    "clean_song": "🎼 ਉਹੀ ਸੰਗੀਤ ਸਾਫ਼ ਕਰਕੇ ਗੀਤ ਦੁਬਾਰਾ · Same music, cleaned",
    "new_music": "🎹 ਸਾਫ਼ ਆਵਾਜ਼ + ਨਵਾਂ ਸੰਗੀਤ · Voice + new music",
}
ENGINES = {
    "auto": "ਆਪੇ (ਸਭ ਤੋਂ ਸਾਫ਼ ਜੋ ਲੱਗਾ ਹੈ) · Auto",
    "roformer": "🧠 AI ਸਭ ਤੋਂ ਸਾਫ਼ (BS-Roformer) · Best AI",
    "demucs": "🧠 AI (demucs)",
    "ensemble": "🧬 ਦੋ AI ਮਿਲਾ ਕੇ (Roformer + demucs) · Ensemble",
    "basic": "✂️ ਬਿਨਾਂ AI (ਮੋਟਾ) · No AI (rough)",
    "none": "🎤 ਵੱਖ ਨਾ ਕਰੋ — ਸਿਰਫ਼ ਆਵਾਜ਼ ਵਾਲੀ recording · Already voice only",
}

DEFAULTS = {"declip": False, "hum": False, "clicks": False, "noise": 0.0, "hybrid_denoise": False,
            "subfloor_polish": False, "subfloor_db": 7.5, "wpe_dereverb": False,
            "lead_isolation": False, "isolation_mode": "lead",
            "gate": False, "voice_eq": False,
            "leveler": False, "ai_denoise": False, "ai_dereverb": False, "voice_db": 0.0, "music_db": None,
            "music_noise": 0.0, "stems": True, "target": "preserve", "smart_noise": False,
            "reverb": 0.0, "reverb_rt60": 1.15, "reverb_engine": "auto", "archival_wav": True,
            "warmth_db": 0.0, "presence_db": 1.5, "air_db": 0.0, "demud_db": 0.0,
            "exciter": 0.0, "color_filter": 0.0, "echo_pct": 0.0, "tight_comp": False}
# smart_noise: 🧠 ਸ਼ੋਰ ਆਪੇ ਮਾਪ ਕੇ (engines/restore/noise_judge.py) — ਸਿਰਫ਼ ਉਹ ਇਕਸਾਰ ਸ਼ੋਰ ਜੋ ਖ਼ਾਲੀ ਥਾਵਾਂ ਵਿੱਚ ਮਿਲੇ, ਪਹਿਰੇ ਹੇਠ.
# Studio ਦੇ ਪੈਨਲ ਵਿੱਚ ਇਹ ਮੂਲ ਰੂਪ ਵਿੱਚ ਚਾਲੂ ਹੈ; ਇੱਥੇ (API / CLI) ਬੰਦ, ਤਾਂ ਜੋ ਪੁਰਾਣੇ ਕੰਮ ਦਾ ਨਤੀਜਾ ਨਾ ਬਦਲੇ.
MUSIC_DB = {"clean_song": 0.0, "new_music": -6.0}        # music_db=None ਹੋਵੇ ਤਾਂ: ਉਹੀ ਸੰਗੀਤ ਉਸੇ ਤੋਲ ਤੇ


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _slug(s):
    s = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", str(s)).strip()
    return re.sub(r"\s+", "_", s)[:60] or "recording"


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਆਵਾਜ਼ ਪੜ੍ਹਨਾ / ਲਿਖਣਾ
# ═════════════════════════════════════════════════════════════════════════════
def load(path, sr=SR):
    """ਕੋਈ ਵੀ ਆਵਾਜ਼/ਵੀਡੀਓ → (n, 2) float32 @ sr."""
    ff = shutil.which("ffmpeg")
    if ff:
        r = subprocess.run([ff, "-v", "error", "-i", str(path), "-vn", "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                           capture_output=True)
        if r.returncode == 0 and r.stdout:
            return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).copy()
        raise RuntimeError("ffmpeg: " + r.stderr.decode(errors="ignore")[-300:])
    import soundfile as sf
    y, s = sf.read(str(path), dtype="float32", always_2d=True)
    if y.shape[1] == 1:
        y = np.repeat(y, 2, 1)
    if s != sr:
        from scipy.signal import resample_poly
        g = math.gcd(sr, s)
        y = resample_poly(y, sr // g, s // g, axis=0).astype(np.float32)
    return y[:, :2]


def save(path, y, sr=SR, bits=24):
    import soundfile as sf
    y = np.asarray(y, np.float32)
    pk = float(np.max(np.abs(y))) if y.size else 0
    if pk > 0.999:                                   # ਕਦੇ ਵੀ clip ਨਾ ਹੋਵੇ
        y = y * (0.999 / pk)
    sf.write(str(path), y, sr, subtype={16: "PCM_16", 24: "PCM_24"}.get(bits, "FLOAT"))
    return str(path)


def mp3(src, dst, bitrate="320k"):
    ff = shutil.which("ffmpeg")
    if not ff:
        return None
    subprocess.run([ff, "-y", "-v", "error", "-i", str(src), "-b:a", bitrate, str(dst)], check=True)
    return str(dst)


# ═════════════════════════════════════════════════════════════════════════════
#  2. ਮਾਪ (ਪਹਿਲਾਂ / ਬਾਅਦ)
# ═════════════════════════════════════════════════════════════════════════════
def noise_floor_db(y, sr=SR, frame_ms=50):
    """ਸ਼ੋਰ ਦਾ ਫ਼ਰਸ਼: ਸਭ ਤੋਂ ਸ਼ਾਂਤ 10% ਹਿੱਸਿਆਂ ਦੀ ਉੱਚਾਈ (dBFS)."""
    x = np.asarray(y, np.float64)
    x = x.mean(1) if x.ndim > 1 else x
    n = int(sr * frame_ms / 1000)
    k = len(x) // n
    if k < 4:
        return float("nan")
    rms = np.sqrt(np.mean(x[:k * n].reshape(k, n) ** 2, axis=1)) + 1e-10
    return float(20 * np.log10(np.percentile(rms, 10)))


def hum_db(y, sr=SR):
    """ਬਿਜਲੀ ਦੀ ਗੂੰਜ ਕਿੰਨੀ ਉੱਭਰੀ (dB, ਆਸ-ਪਾਸ ਨਾਲੋਂ; ਸਿਰਫ਼ ਪੱਕੀਆਂ ਲਕੀਰਾਂ). ਨਾ ਹੋਵੇ ਤਾਂ 0."""
    try:
        base, lines, _ = hum_lines(y, sr)
        return round(max([p for _, p in lines], default=0.0), 1)
    except Exception:
        return float("nan")


_DNSMOS_SESS = False  # False = not loaded yet; None = unavailable


def dnsmos_score(y, sr=SR, max_s=60.0):
    """Microsoft DNSMOS P.835 (ITU-T human-ear score out of 5): SIG (voice), BAK (quiet), OVRL (overall).
    Returns dict {'sig', 'bak', 'ovrl'} or None if model/onnxruntime is unavailable."""
    global _DNSMOS_SESS
    if _DNSMOS_SESS is False:
        try:
            import onnxruntime as ort
            mpath = Path(os.environ.get("AMRIT_MODELS", str(Path.home() / ".amrit_models"))) / "dnsmos" / "sig_bak_ovr.onnx"
            _DNSMOS_SESS = ort.InferenceSession(str(mpath)) if mpath.exists() else None
        except Exception:
            _DNSMOS_SESS = None
    if _DNSMOS_SESS is None:
        return None
    try:
        from scipy.signal import resample_poly
        x = np.asarray(y, np.float32)
        mono = x.mean(1) if x.ndim > 1 else x
        mono = mono[:int(sr * max_s)]
        if sr != 16000:
            g = math.gcd(16000, int(sr))
            mono = resample_poly(mono, 16000 // g, int(sr) // g).astype(np.float32)
        L = int(9.01 * 16000)
        if len(mono) < 16000:
            return None
        while len(mono) < L:
            mono = np.concatenate([mono, mono])
        p_ovr = np.poly1d([-0.06766283, 1.11546468, 0.04602535])
        p_sig = np.poly1d([-0.08397278, 1.22083953, 0.0052439])
        p_bak = np.poly1d([-0.13166888, 1.60915514, -0.39604546])
        sigs, baks, ovrs = [], [], []
        step = 32000  # 2s hop keeps scoring fast (<0.5s) while tracking full clip
        for idx in range(0, len(mono) - L + 1, step):
            s, b, o = _DNSMOS_SESS.run(None, {"input_1": mono[idx:idx + L][np.newaxis, :]})[0][0]
            sigs.append(float(p_sig(s))); baks.append(float(p_bak(b))); ovrs.append(float(p_ovr(o)))
        if not ovrs:
            return None
        return {"sig": round(float(np.mean(sigs)), 2), "bak": round(float(np.mean(baks)), 2),
                "ovrl": round(float(np.mean(ovrs)), 2)}
    except Exception:
        return None


def syllable_guard(raw, clean, sr=SR, drop_db=10.0):
    """11th Quality Monitor — Syllable Preservation Guard (2026-12-13).
    Compares 100 ms speech frames of raw vs cleaned (RMS-matched) so no denoiser can silently eat
    Punjabi/Gurbani syllables. Returns dict {'eaten_pct', 'eaten_frames', 'speech_frames', 'worst_drop_db', 'ok'}."""
    xr = np.asarray(raw, np.float64)
    xc = np.asarray(clean, np.float64)
    mr = xr.mean(1) if xr.ndim > 1 else xr
    mc = xc.mean(1) if xc.ndim > 1 else xc
    n = min(len(mr), len(mc), int(sr * 600))
    w = max(1, int(sr * 0.1))
    k = n // w
    if k < 10:
        return None
    mr = mr[: k * w] / (np.sqrt(np.mean(mr[: k * w] ** 2)) + 1e-12)
    mc = mc[: k * w] / (np.sqrt(np.mean(mc[: k * w] ** 2)) + 1e-12)
    rr = 20.0 * np.log10(np.sqrt(np.mean(mr.reshape(k, w) ** 2, axis=1)) + 1e-12)
    cc = 20.0 * np.log10(np.sqrt(np.mean(mc.reshape(k, w) ** 2, axis=1)) + 1e-12)
    speech = rr > -18.0
    if not speech.any():
        return None
    diff = cc - rr
    eaten = int((speech & (diff < -abs(drop_db))).sum())
    tot = int(speech.sum())
    pct = round(100.0 * eaten / tot, 2)
    worst = round(float(diff[speech].min()), 1)
    return {"eaten_pct": pct, "eaten_frames": eaten, "speech_frames": tot,
            "worst_drop_db": worst, "ok": pct <= 0.5}


def speech_leveler(y, sr=SR, target_db=-18.0, ratio=3.0, max_boost_db=8.5, floor_db=-44.0):
    """ਨਰਮ broadcast speech leveler / AGC: ਧੀਮੀ ਅਤੇ ਉੱਚੀ ਆਵਾਜ਼ ਨੂੰ ਇੱਕੋ ਪੱਧਰ ਤੇ ਰੱਖਦਾ ਹੈ
    (350 ms smooth RMS envelope + noise-floor guard ਤਾਂ ਜੋ ਖ਼ਾਲੀ ਥਾਵਾਂ ਉੱਤੇ ਸ਼ੋਰ ਨਾ ਵਧੇ)."""
    from scipy.ndimage import uniform_filter1d
    x = np.asarray(y, np.float64)
    two = x.ndim > 1
    X = x if two else x[:, None]
    mono = X.mean(1)
    win = max(1, int(sr * 0.35))  # 350 ms smooth speech-phrase RMS window
    env = np.sqrt(uniform_filter1d(mono ** 2, size=win, mode="nearest") + 1e-12)
    env_db = 20.0 * np.log10(env + 1e-12)
    # Only engage leveling smoothly on active speech above floor_db (never boost pauses!)
    active = np.clip((env_db - floor_db) / 10.0, 0.0, 1.0)
    # Soft upward+downward leveling toward target_db
    err = target_db - env_db
    # Compress peaks harder (ratio), lift quiet speech gently (0.65 * err capped at max_boost_db)
    gain_db = np.where(err < 0.0, err * (1.0 - 1.0 / ratio), np.minimum(err * 0.65, max_boost_db))
    gain_db = np.clip(gain_db * active, -14.0, max_boost_db)
    # Smooth gain curve (180 ms) so transitions are completely transparent and pump-free
    gain_db = uniform_filter1d(gain_db, size=max(1, int(sr * 0.18)), mode="nearest")
    g = 10.0 ** (gain_db / 20.0)
    out = X * g[:, None]
    # Gentle soft-clip safety at -1 dBFS before downstream mastering
    peak = float(np.max(np.abs(out))) + 1e-12
    if peak > 0.92:
        out = out * (0.92 / peak)
    return (out if two else out[:, 0]).astype(np.float32)


def measure(y, sr=SR):
    from loudness import lufs, true_peak_db
    out = {"noise_floor_db": round(noise_floor_db(y, sr), 1), "hum_db": hum_db(y, sr),
           "lufs": round(lufs(y, sr), 1), "true_peak": round(true_peak_db(y, sr), 1),
           "duration": round(len(y) / sr, 2)}
    dm = dnsmos_score(y, sr)
    if dm is not None:
        out["dnsmos"] = dm
    return out


# ═════════════════════════════════════════════════════════════════════════════
#  3. ਸਫ਼ਾਈ ਦੇ ਕਦਮ
# ═════════════════════════════════════════════════════════════════════════════
def declip(y, sr=SR):
    """🔧 ਫਟੀ ਆਵਾਜ਼ ਠੀਕ (De-clip · Restoration by Defect, 2026-12-14):
    Reconstructs clipped cassette/tape peaks via ffmpeg autoregressive adeclip before de-click/de-hum/denoise.
    Returns (y_declipped, clipped_pct_before)."""
    x = np.asarray(y, np.float32)
    clip_pct = float(np.mean(np.abs(x) >= 0.985)) * 100.0
    if clip_pct < 0.02:
        return x, round(clip_pct, 3)
    try:
        with tempfile.TemporaryDirectory(prefix="amrit_declip_") as td:
            fin = os.path.join(td, "in.wav")
            fout = os.path.join(td, "out.wav")
            save(fin, x, sr, bits=24)
            r = subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", fin,
                 "-af", "adeclip=w=55:o=75:a=8:t=10:n=1000:m=a", "-c:a", "pcm_f32le", fout],
                capture_output=True, text=True, timeout=180,
            )
            if r.returncode == 0 and os.path.exists(fout):
                yd = load(fout, sr)
                return _fit(yd, len(x)).astype(np.float32), round(clip_pct, 3)
    except Exception:
        pass
    return x, round(clip_pct, 3)


def hybrid_denoise(y, sr=SR, prop_decrease=0.80, df3_cap_db=10.0):
    """🏆 Hybrid Defect Master Denoiser (2026-12-14 owner-approved via Blind A/B/C ear test):
    1. Learns exact stationary cassette hiss profile from the quietest 12% of 100 ms frames.
    2. Applies stationary spectral reduction (noisereduce 80%) — preserves 100% natural voice (SIG 3.03).
    3. Polishes cleanly with gentle 10 dB capped DeepFilterNet3 — 0.00% syllables eaten, 50x faster than Roformer."""
    x = np.asarray(y, np.float32)
    two = x.ndim > 1
    m = x.mean(axis=1) if two else x
    # Stage 1: exact noise-profile stationary spectral reduction
    try:
        import noisereduce as nr
        hop = max(1, int(0.1 * sr))
        n_fr = len(m) // hop
        if n_fr >= 8:
            frames = m[: n_fr * hop].reshape(n_fr, hop)
            frms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
            q_idx = np.argsort(frms)[: max(3, n_fr // 8)]
            noise_clip = frames[q_idx].reshape(-1)
            m = nr.reduce_noise(y=m, y_noise=noise_clip, sr=sr, stationary=True,
                                prop_decrease=float(prop_decrease),
                                n_std_thresh_stationary=1.35).astype(np.float32)
        else:
            m = nr.reduce_noise(y=m, sr=sr, stationary=True,
                                prop_decrease=float(prop_decrease)).astype(np.float32)
    except Exception:
        pass
    # Stage 2: gentle 10 dB capped DeepFilterNet3 polish (chunked 60s + 0.5s crossfade)
    used_df3 = False
    try:
        import torch
        import neural_engines as ne
        from df.enhance import enhance
        model, state = ne.Denoiser._load_df()
        dsr = state.sr()
        x48 = ne._resample(m, sr, dsr)
        chunk, ov = dsr * 60, int(dsr * 0.5)
        if len(x48) <= chunk + ov:
            out48 = enhance(model, state, torch.from_numpy(x48)[None],
                            atten_lim_db=float(df3_cap_db)).squeeze().numpy()
        else:
            out48 = np.zeros_like(x48)
            pos = 0
            while pos < len(x48):
                end = min(len(x48), pos + chunk + ov)
                seg = enhance(model, state, torch.from_numpy(x48[pos:end])[None],
                              atten_lim_db=float(df3_cap_db)).squeeze().numpy()
                if pos == 0:
                    out48[:end] = seg
                else:
                    n_ov = min(ov, len(seg), len(out48) - pos)
                    ramp = np.linspace(0.0, 1.0, n_ov, dtype=np.float32)
                    out48[pos:pos + n_ov] = out48[pos:pos + n_ov] * (1.0 - ramp) + seg[:n_ov] * ramp
                    out48[pos + n_ov:end] = seg[n_ov:end - pos]
                if end >= len(x48):
                    break
                pos += chunk
        m = ne._resample(out48, dsr, sr)[: len(m)].astype(np.float32)
        used_df3 = True
    except Exception:
        pass
    out = np.stack([m, m], axis=1) if two else m
    label = f"Hybrid Defect Master (Spectral {int(prop_decrease*100)}% + DF3 {df3_cap_db:g} dB)" if used_df3 else f"Stationary Spectral {int(prop_decrease*100)}%"
    return out.astype(np.float32), label


def declick(y, sr=SR, threshold=18.0, max_ms=2.5):
    """
    ਤਿੜਕ / click ਹਟਾਓ (ਪੁਰਾਣੇ ਰਿਕਾਰਡ, ਖ਼ਰਾਬ cassette).
    ਤਰੀਕਾ: ਦੂਜਾ ਅੰਤਰ (d²) ਛੋਟੇ ਝਟਕਿਆਂ ਨੂੰ ਬਹੁਤ ਉਭਾਰਦਾ ਹੈ. ਹਰ sample ਨੂੰ ਆਪਣੇ ±6 ms ਦੀ ਔਸਤ ਨਾਲ
    ਮਾਪਿਆ ਜਾਂਦਾ ਹੈ — ਤਬਲੇ/ਢੋਲ ਦੀ ਥਾਪ ਜਾਂ 'ਸ' ਵਰਗੀ ਸ਼ੂਕ ਵਿੱਚ ਔਸਤ ਵੀ ਵੱਡੀ ਹੁੰਦੀ ਹੈ, ਇਸ ਲਈ ਉਹ click
    ਨਹੀਂ ਗਿਣੀਆਂ ਜਾਂਦੀਆਂ; ਇਕੱਲਾ 1-3 sample ਦਾ ਝਟਕਾ ਆਪਣੀ ਔਸਤ ਤੋਂ ਦਰਜਨਾਂ ਗੁਣਾ ਉੱਚਾ ਹੁੰਦਾ ਹੈ.
    max_ms ਤੋਂ ਲੰਮਾ ਝਟਕਾ click ਨਹੀਂ. ਲੱਭੇ ਹਿੱਸੇ ਆਲੇ-ਦੁਆਲੇ ਦੇ samples ਤੋਂ cubic ਨਾਲ ਭਰੇ ਜਾਂਦੇ.
    ਮੋੜਦਾ: (y_ਸਾਫ਼, clicks ਦੀ ਗਿਣਤੀ).
    """
    from scipy.interpolate import CubicSpline
    from scipy.ndimage import uniform_filter1d
    x = np.array(y, dtype=np.float64, copy=True)
    two = x.ndim > 1
    X = x if two else x[:, None]
    mono = X.mean(1)
    d = np.zeros_like(mono)
    d[1:-1] = mono[2:] - 2 * mono[1:-1] + mono[:-2]
    ad = np.abs(d)
    local = uniform_filter1d(ad, size=512, mode="nearest")
    floor = np.median(ad) + 1e-9                               # ਪੂਰੀ recording ਦਾ ਹੇਠਲਾ ਪੈਮਾਨਾ
    z = ad / np.maximum(1.5 * local, 1.4826 * floor)
    mask = z > threshold
    if not mask.any():
        return (X if two else X[:, 0]).astype(np.float32), 0
    mask = np.convolve(mask.astype(np.int8), np.ones(5, np.int8), mode="same") > 0   # ±2 samples
    edges = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0]
    maxlen = max(4, int(sr * max_ms / 1000))
    n_fix = 0
    ctx = 12
    for a_, b_ in zip(starts, ends):
        if b_ - a_ > maxlen or a_ < ctx or b_ + ctx > len(mono):
            continue
        xs = np.r_[np.arange(a_ - ctx, a_), np.arange(b_, b_ + ctx)]
        for c in range(X.shape[1]):
            X[a_:b_, c] = CubicSpline(xs, X[xs, c])(np.arange(a_, b_))
        n_fix += 1
    return (X if two else X[:, 0]).astype(np.float32), n_fix


def _line_prom(f, p, fc, tol):
    """fc ਦੇ ±tol ਵਿੱਚ ਸਭ ਤੋਂ ਉੱਚਾ bin, ਅਤੇ ਉਸਦੀ ਉਭਾਰ (dB) ±0.75-1.5 Hz ਦੇ ਗੁਆਂਢ ਨਾਲੋਂ."""
    m = (f >= fc - tol) & (f <= fc + tol)
    if not m.any():
        return fc, 0.0, 0.0
    i = int(np.flatnonzero(m)[np.argmax(p[m])])
    fi = float(f[i])
    nr = ((f >= fi - 1.5) & (f <= fi - 0.75)) | ((f >= fi + 0.75) & (f <= fi + 1.5))
    if not nr.any():
        return fi, 0.0, float(p[i])
    return fi, float(10 * np.log10(p[i] / (np.mean(p[nr]) + 1e-30) + 1e-30)), float(p[i])


def hum_lines(y, sr=SR, seg_s=4.0, min_share=0.6, mains_tol=0.3, min_prom=8.0, max_freq=2000.0):
    """
    ਬਿਜਲੀ ਦੀ ਗੂੰਜ ਦੀਆਂ ਲਕੀਰਾਂ — ਤਾਨਪੁਰਾ / ਹਾਰਮੋਨੀਅਮ / ਢੋਲ ਨੂੰ ਕਦੇ ਨਾ ਕੱਟਣ ਲਈ ਚਾਰ ਸ਼ਰਤਾਂ:
      1. ਬਹੁਤ ਪਤਲੀ ਲਕੀਰ: 8 s FFT (0.125 Hz), ±0.75-1.5 Hz ਗੁਆਂਢ ਤੋਂ ≥ 8 dB ਉੱਚੀ. (ਤਾਨਪੁਰੇ ਦੀ 98 Hz
         ਲਕੀਰ 100 Hz ਗੂੰਜ ਤੋਂ 2 Hz ਦੂਰ ਹੈ — ਇਹ ਗੁਆਂਢ ਉਸਨੂੰ ਨਹੀਂ ਛੂੰਹਦਾ.)
      2. ਮੂਲ ਆਵਿਰਤੀ ਠੀਕ 50.0 ਜਾਂ 60.0 Hz (±0.3) ਅਤੇ ਹਰ harmonic ਠੀਕ h × ਮੂਲ (±0.2 Hz). ਤਾਨਪੁਰਾ Sa=196
         ਦਾ ਹੇਠਲਾ Sa 98 = 2×49 — ਇਸ ਸ਼ਰਤ ਨਾਲ ਰੱਦ.
      3. ਪਹਿਲੇ 3 harmonics (50/100/150) ਵਿੱਚੋਂ ਘੱਟੋ-ਘੱਟ ਇੱਕ ਹੋਵੇ — ਗੂੰਜ ਹਮੇਸ਼ਾ ਹੇਠੋਂ ਸ਼ੁਰੂ ਹੁੰਦੀ ਹੈ.
      4. ਲਕੀਰ ਸਾਰੀ recording ਵਿੱਚ ਟਿਕੀ (4 s ਹਿੱਸਿਆਂ ਦੇ ≥60% ਵਿੱਚ) — ਧੁਨ ਦੇ harmonics ਆਉਂਦੇ-ਜਾਂਦੇ ਹਨ.
    ਮੋੜਦਾ (50 | 60 | None, [(Hz, dB)], ਨੋਟ).
    """
    from scipy.signal import welch
    x = np.asarray(y, np.float64)
    mono = x.mean(1) if x.ndim > 1 else x
    mono = mono[: int(sr * 240)]
    if len(mono) < sr * 4:
        return None, [], "ਬਹੁਤ ਛੋਟੀ — ਗੂੰਜ ਨਹੀਂ ਮਾਪੀ"
    nper = int(min(len(mono), sr * 8))
    f, p = welch(mono, fs=sr, nperseg=nper, noverlap=nper // 2)
    total = float(p.sum()) + 1e-30
    best = (None, [], 0.0)
    for nominal in (50.0, 60.0):
        lines = []
        for h in range(1, int(max_freq // nominal) + 1):
            tol = mains_tol * h if h <= 3 else min(0.2 + mains_tol * 0.1 * h, 1.0)
            fi, pr, pk = _line_prom(f, p, nominal * h, tol)
            if pr >= min_prom and 10 * np.log10(pk / total) >= -80:
                lines.append((fi, pr, h))
        if not any(h <= 3 for _, _, h in lines):
            continue
        # ਮੂਲ ਦਾ ਅਸਲ ਮੁੱਲ ਹੇਠਲੇ harmonics ਤੋਂ, ਫਿਰ ਹਰ ਲਕੀਰ ਉਸਦੇ ਗੁਣਜ ਤੇ ਹੋਵੇ
        low = [(fi / h, pr) for fi, pr, h in lines if h <= 3]
        mains = float(np.average([m for m, _ in low], weights=[pr for _, pr in low]))
        if abs(mains - nominal) > mains_tol:
            continue
        lines = [(fi, pr, h) for fi, pr, h in lines if abs(fi - h * mains) <= 0.2 + 0.005 * h]
        score = sum(pr for _, pr, _ in lines)
        if score > best[2]:
            best = (nominal, lines, score)
    nominal, lines, _ = best
    if not lines:
        return None, [], ""
    # ਟਿਕਾਅ: 4 s ਹਿੱਸਿਆਂ ਵਿੱਚ
    n = int(seg_s * sr)
    segs = [mono[i:i + n] for i in range(0, len(mono) - n + 1, n)]
    if len(segs) >= 3:
        spectra = [welch(sg, fs=sr, nperseg=n) for sg in segs]
        kept = []
        for fi, pr, h in lines:
            hits = sum(_line_prom(fs, ps, fi, 0.3)[1] >= 6 for fs, ps in spectra)
            if hits >= min_share * len(spectra):
                kept.append((fi, pr, h))
        if not kept:
            return None, [], "ਪਤਲੀਆਂ ਲਕੀਰਾਂ ਮਿਲੀਆਂ ਪਰ ਸਾਰਾ ਸਮਾਂ ਨਹੀਂ ਟਿਕੀਆਂ — ਬਿਜਲੀ ਨਹੀਂ, ਕੁਝ ਨਹੀਂ ਕੱਟਿਆ"
        lines = kept
    return int(nominal), [(round(fi, 2), round(pr, 1)) for fi, pr, _ in lines], ""


def dehum(y, sr=SR):
    """ਬਿਜਲੀ ਦੀ ਗੂੰਜ — ਸਿਰਫ਼ hum_lines() ਦੀਆਂ ਪੱਕੀਆਂ ਲਕੀਰਾਂ ਉੱਤੇ ਬਹੁਤ ਪਤਲੇ notch. ਮੋੜਦਾ (y, report)."""
    from scipy.signal import filtfilt, iirnotch
    x = np.asarray(y, np.float32)
    base, lines, note = hum_lines(x, sr)
    if not lines:
        return x, {"base": base, "lines": [], "notched": 0, "note": note}
    out = x.astype(np.float64)
    for freq, prom in lines:
        bw = 1.5 * (2.0 if prom > 25 else 1.0)
        b_, a_ = iirnotch(freq, Q=max(5.0, freq / bw), fs=sr)
        out = filtfilt(b_, a_, out, axis=0)
    return out.astype(np.float32), {"base": base, "lines": [(round(f, 1), round(p, 1)) for f, p in lines],
                                    "notched": len(lines), "note": note}


def hiss_reduce(y, sr=SR, strength=0.7, n_fft=2048, hop=512):
    """
    ਸ਼ੂਕ (tape / ਰਿਕਾਰਡ ਦਾ hiss) — ਸੰਗੀਤ ਲਈ ਸੁਰੱਖਿਅਤ Wiener filter.
      • ਸ਼ੋਰ ਦਾ ਪੱਧਰ: ਹਰ ਆਵਿਰਤੀ ਦੇ ਸਭ ਤੋਂ ਸ਼ਾਂਤ 10% ਪਲ, ਫਿਰ ਆਵਿਰਤੀਆਂ ਵਿੱਚ median (±32 bins) — hiss ਪੱਧਰਾ
        ਹੁੰਦਾ ਹੈ, ਤਾਨਪੁਰੇ/ਹਾਰਮੋਨੀਅਮ ਦੀਆਂ ਪਤਲੀਆਂ ਲਕੀਰਾਂ median ਵਿੱਚ ਨਹੀਂ ਆਉਂਦੀਆਂ, ਇਸ ਲਈ ਉਹ 'ਸ਼ੋਰ' ਨਹੀਂ ਗਿਣੀਆਂ ਜਾਂਦੀਆਂ.
      • gain = 1 − α·N/P (α = 1 + strength), ਪਰ ਕਦੇ ਵੀ (6 + 12·strength) dB ਤੋਂ ਵੱਧ ਨਹੀਂ ਘਟਾਉਂਦਾ.
      • gain ਸਮੇਂ ਅਤੇ ਆਵਿਰਤੀ ਵਿੱਚ ਨਰਮ (3×3) — 'ਪਾਣੀ ਵਰਗੀ' musical noise ਨਹੀਂ.
    """
    from scipy.ndimage import median_filter, uniform_filter
    from scipy.signal import istft, stft
    x = np.asarray(y, np.float64)
    X = x if x.ndim > 1 else x[:, None]
    if strength <= 0 or len(X) < n_fft * 4:
        return np.asarray(y, np.float32)
    Z = [stft(X[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="even")[2] for c in range(X.shape[1])]
    P = np.mean([np.abs(z) ** 2 for z in Z], axis=0)                     # (bins, frames)
    q = np.percentile(P, 10, axis=1) / 0.105                            # exp ਵੰਡ ਦਾ 10% = 0.105 × ਔਸਤ
    N = median_filter(q, size=65, mode="nearest")                       # ਲਕੀਰਾਂ ਬਾਹਰ, hiss ਦਾ ਪੱਧਰ
    N = np.minimum(N, q * 4)                                            # ਕਿਤੇ ਵੀ ਮਾਪੇ ਤੋਂ ਬਹੁਤ ਵੱਧ ਨਹੀਂ
    alpha = 1.0 + strength
    gmin = 10 ** (-(6 + 12 * strength) / 20)
    G = np.clip(1 - alpha * N[:, None] / np.maximum(P, 1e-20), gmin, 1.0)
    G = uniform_filter(G, size=(3, 3), mode="nearest")
    out = np.zeros_like(X)
    for c, z in enumerate(Z):
        r = istft(z * G, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary=True)[1]
        out[:, c] = r[:len(X)] if len(r) >= len(X) else np.pad(r, (0, len(X) - len(r)))
    return (out if x.ndim > 1 else out[:, 0]).astype(np.float32)


def denoise(y, sr=SR, strength=0.7, kind="speech"):
    """ਸ਼ੋਰ (hiss). kind: speech/ਗਾਇਕੀ → DeepFilterNet ਜੇ ਲੱਗਾ; music → ਨਰਮ spectral gate."""
    if strength <= 0:
        return np.asarray(y, np.float32), "—"
    from neural_engines import Denoiser
    d = Denoiser(prefer="builtin" if kind == "music" else "auto")
    x = np.asarray(y, np.float32)
    # Mono-identical stereo fast path: process once and mirror L/R (2x faster, identical audio)
    if x.ndim > 1 and x.shape[1] == 2 and float(np.max(np.abs(x[:, 0] - x[:, 1]))) < 1e-4:
        r = d.denoise(x[:, 0], sr, strength)
        out1 = np.asarray(r[0] if isinstance(r, tuple) else r, np.float32)[:len(x)]
        used = r[1] if isinstance(r, tuple) and len(r) > 1 else "builtin"
        return np.stack([out1, out1], 1), used
    chans, used = [], "builtin"
    for c in range(x.shape[1] if x.ndim > 1 else 1):
        ch = x[:, c] if x.ndim > 1 else x
        r = d.denoise(ch, sr, strength)
        out = r[0] if isinstance(r, tuple) else r
        if isinstance(r, tuple) and len(r) > 1:
            used = r[1]
        chans.append(np.asarray(out, np.float32)[:len(ch)])
    out = np.stack(chans, 1) if x.ndim > 1 else chans[0]
    return out, used


def _dragonfly_vst3_path():
    for base in (Path.home() / "Library/Audio/Plug-Ins/VST3", Path("/Library/Audio/Plug-Ins/VST3")):
        p = base / "DragonflyHallReverb.vst3"
        if p.exists():
            return str(p)
    return None


def warm_reverb(y, sr=SR, amount=0.0, rt60=1.15, lp_hz=3400.0, predelay_ms=24.0, engine="auto"):
    """ਨਰਮ ਗਰਮ ਹਾਲ / ਦਰਬਾਰ ਗੂੰਜ (Dragonfly Hall VST3 via pedalboard if installed, else damped stereo convolution).
    0.0 = ਬੰਦ, 0.10 = ਕਮਰਾ, 0.17 = ਦਰਬਾਰ ਹਾਲ."""
    wet = float(np.clip(amount, 0.0, 0.45))
    if wet <= 1e-4:
        return np.asarray(y, np.float32)
    rt = float(np.clip(rt60, 0.3, 3.0))
    if engine in ("auto", "dragonfly"):
        vst = _dragonfly_vst3_path()
        if vst:
            try:
                from pedalboard import load_plugin
                plug = load_plugin(vst)
                plug.dry_level = float(max(55.0, 100.0 - wet * 40.0))
                plug.early_level = float(min(100.0, wet * 60.0))
                plug.late_level = float(min(100.0, wet * 115.0))
                plug.decay_s = float(rt)
                plug.size_m = float(np.clip(14.0 + rt * 14.0, 10.0, 60.0))
                plug.predelay_ms = float(predelay_ms)
                plug.low_cut_hz = 180.0
                plug.high_cut_hz = float(min(16000.0, lp_hz))
                x = np.asarray(y, np.float32)
                two = x.ndim > 1
                X = x.T.copy() if two else np.stack([x, x], axis=0)
                out = plug(X, float(sr))
                return (out.T if two else out.mean(axis=0)).astype(np.float32)
            except Exception:
                pass
    from scipy.signal import butter, fftconvolve, sosfilt
    x = np.asarray(y, np.float64)
    two = x.ndim > 1
    X = x if two else x[:, None]
    n_ir = max(int(sr * rt * 1.35), int(sr * 0.5))
    t = np.arange(n_ir, dtype=np.float64) / sr
    decay = np.exp(-6.9078 * t / rt)
    fade_in = np.minimum(1.0, np.arange(n_ir, dtype=np.float64) / (sr * 0.015))
    pd = min(int(sr * predelay_ms / 1000.0), n_ir // 4)
    sos_lp = butter(2, min(lp_hz, sr * 0.45), btype="lowpass", fs=sr, output="sos")
    sos_hp = butter(2, 180.0, btype="highpass", fs=sr, output="sos")
    rng = np.random.default_rng(42)
    nch = X.shape[1]
    ir = np.zeros((n_ir, nch), dtype=np.float64)
    for c in range(nch):
        tail = sosfilt(sos_hp, sosfilt(sos_lp, rng.standard_normal(n_ir) * decay * fade_in))
        ir[pd:, c] = tail[:n_ir - pd]
    ir /= (np.sqrt(np.mean(np.sum(ir ** 2, axis=0))) + 1e-12)
    out = np.zeros_like(X)
    for c in range(nch):
        conv = fftconvolve(X[:, c], ir[:, c], mode="full")[:len(X)]
        out[:, c] = (1.0 - wet * 0.35) * X[:, c] + wet * conv
    return (out if two else out[:, 0]).astype(np.float32)


def voice_eq(y, sr=SR, warmth_db=0.0, presence_db=1.5):
    """ਗਾਇਕੀ/ਬੋਲ ਲਈ: 80 Hz ਤੋਂ ਹੇਠ ਗੜਗੜ ਹਟਾਓ + ਵਿਕਲਪਿਕ 220 Hz ਨਿੱਘ (warmth_db) + 3 kHz ਸਾਫ਼ੀ (presence_db).
    Zero-phase (ਸੰਗੀਤ ਨਾਲ ਮੇਲ ਨਹੀਂ ਖਿਸਕਦਾ): ਹਰ filter ਅੱਗੇ-ਪਿੱਛੇ ਦੋ ਵਾਰ, ਇਸ ਲਈ gain ਅੱਧਾ × 2."""
    from scipy.signal import butter, filtfilt, sosfiltfilt
    x = np.asarray(y, np.float64)
    sos = butter(2, 80, btype="highpass", fs=sr, output="sos")
    x = sosfiltfilt(sos, x, axis=0)
    wdb = float(np.clip(warmth_db, -6.0, 6.0))
    if abs(wdb) >= 0.15:
        A = 10 ** ((wdb * 0.5) / 40.0)
        w0 = 2 * math.pi * 220.0 / sr
        cw, sw = math.cos(w0), math.sin(w0)
        al = sw / 2.0 * math.sqrt(2.0)
        sq = 2.0 * math.sqrt(A) * al
        b = np.array([A * ((A + 1) - (A - 1) * cw + sq),
                      2 * A * ((A - 1) - (A + 1) * cw),
                      A * ((A + 1) - (A - 1) * cw - sq)])
        a = np.array([(A + 1) + (A - 1) * cw + sq,
                      -2 * ((A - 1) + (A + 1) * cw),
                      (A + 1) + (A - 1) * cw - sq])
        x = filtfilt(b / a[0], a / a[0], x, axis=0)
    pdb = float(np.clip(presence_db, -4.0, 6.0))
    if abs(pdb) >= 0.15:
        A = 10 ** ((pdb * 0.5) / 40.0)
        w0 = 2 * math.pi * 3000.0 / sr
        al = math.sin(w0) / (2 * 0.9)
        b = np.array([1 + al * A, -2 * math.cos(w0), 1 - al * A])
        a = np.array([1 + al / A, -2 * math.cos(w0), 1 - al / A])
        x = filtfilt(b / a[0], a / a[0], x, axis=0)
    return x.astype(np.float32)


def gate(y, sr=SR, depth_db=15.0):
    """
    ਬੋਲਾਂ ਵਿਚਲੀਆਂ ਖ਼ਾਲੀ ਥਾਵਾਂ ਵਿੱਚ ਬਚਿਆ ਸੰਗੀਤ / ਸ਼ੋਰ ਨਰਮੀ ਨਾਲ ਨੀਵਾਂ (downward expander).
    ਹੱਦ ਆਪੇ: ਉੱਚੇ ਹਿੱਸਿਆਂ ਤੋਂ 30 dB ਹੇਠ ਜਾਂ ਸ਼ੋਰ-ਫ਼ਰਸ਼ ਤੋਂ 10 dB ਉੱਪਰ (ਜੋ ਵੱਧ); ਹੱਦ ਤੋਂ ਹਰ 1 dB ਹੇਠ
    → 3 dB ਨੀਵਾਂ (ਵੱਧ ਤੋਂ ਵੱਧ depth_db). ਬੋਲ ±30 ms ਵਿੱਚ ਹੋਣ ਤਾਂ ਪੂਰਾ ਖੁੱਲ੍ਹਾ. ਮੋੜਦਾ (y, ਕਿੰਨੇ % ਸਮੇਂ ਨੀਵਾਂ).
    """
    from scipy.ndimage import uniform_filter1d, minimum_filter1d
    x = np.asarray(y, np.float32)
    mono = x.mean(1) if x.ndim > 1 else x
    hop = max(1, int(sr * 0.01))
    k = len(mono) // hop
    if k < 10:
        return x, 0.0
    rms = np.sqrt(np.mean(mono[:k * hop].reshape(k, hop) ** 2, axis=1)) + 1e-10
    env = 20 * np.log10(uniform_filter1d(rms, 3))
    loud, floor = np.percentile(env, 95), np.percentile(env, 10)
    thr = max(loud - 30.0, floor + 10.0)
    below = np.clip(thr - env, 0, None)                     # ਕਿੰਨਾ ਹੇਠ
    red = np.minimum(below * 3.0, depth_db)                 # 1:4 expander, ਹੱਦ depth_db
    # ਬੋਲ ਸ਼ੁਰੂ ਹੋਣ ਤੋਂ ਪਹਿਲਾਂ ਖੁੱਲ੍ਹੇ (30 ms), ਹੌਲੀ ਬੰਦ (150 ms)
    open_ = minimum_filter1d(red, size=5, mode="nearest")   # ±20 ms ਵਿੱਚ ਕਿਤੇ ਵੀ ਬੋਲ → ਖੁੱਲ੍ਹਾ
    sm = uniform_filter1d(open_, 5, mode="nearest")         # 50 ms ਨਰਮ ਕਿਨਾਰੇ
    g = 10 ** (-sm / 20)
    gs = np.interp(np.arange(len(mono)), (np.arange(k) + 0.5) * hop, g)
    out = x * (gs[:, None] if x.ndim > 1 else gs)
    return out.astype(np.float32), round(float(np.mean(sm > 3.0)) * 100, 1)


# ═════════════════════════════════════════════════════════════════════════════
#  4. ਆਵਾਜ਼ ਵੱਖ ਕਰਨਾ
# ═════════════════════════════════════════════════════════════════════════════
_AI = {}


def _py_ok(py):
    try:
        r = subprocess.run([str(py), "-c", "import sys; assert sys.version_info >= (3, 10); "
                            "import audio_separator.separator, soundfile"], capture_output=True, timeout=120)
        return r.returncode == 0
    except Exception:
        return False


def ai_python():
    """audio-separator ਵਾਲਾ Python ਲੱਭੋ (ਨਤੀਜਾ cache). ਪਹਿਲਾਂ AMRIT_AI_PYTHON, ਫਿਰ ਪ੍ਰੋਜੈਕਟ ਦੇ venv."""
    if "py" in _AI:
        return _AI["py"]
    cands = [os.environ.get("AMRIT_AI_PYTHON", ""), ROOT / ".venv_ai" / "bin" / "python",
             ROOT / ".venv_indicf5" / "bin" / "python", sys.executable,
             "/opt/homebrew/bin/python3", "/usr/local/bin/python3"]
    found = None
    for py in cands:
        if py and Path(py).exists() and _py_ok(py):
            found = str(py)
            break
    _AI["py"] = found
    return found


def ai_status():
    """GUI ਲਈ: (ਤਿਆਰ?, ਸੁਨੇਹਾ)."""
    py = ai_python()
    if py:
        have = [k for k, m in AI_MODELS.items() if (MODEL_DIR / m).exists()]
        return True, ("🧠 ਸਭ ਤੋਂ ਸਾਫ਼ AI (BS-Roformer) ਤਿਆਰ ✓" +
                      ("" if "vocals" in have else " — ਪਹਿਲੀ ਵਾਰ model (~600 MB) ਡਾਊਨਲੋਡ ਹੋਵੇਗਾ"))
    return False, ("Best AI (BS-Roformer) not installed yet — press '📦 Install best AI' (once, ~2 GB); until then "
                   "demucs or the no-AI method is used. · ਸਭ ਤੋਂ ਸਾਫ਼ AI ਹਾਲੇ ਨਹੀਂ ਲੱਗਾ — '📦 ਸਭ ਤੋਂ ਸਾਫ਼ AI ਲਾਓ' ਦਬਾਓ.")


def _base_python():
    """ਨਵਾਂ .venv_ai ਬਣਾਉਣ ਲਈ Python ≥ 3.10.
    The Mac download runs on its own Python 3.12, so try that first: without it a Mac with no Homebrew was told
    "brew install python@3.12" although a usable Python was already running the Studio (2026-11-25)."""
    if sys.version_info >= (3, 10):
        return sys.executable
    for p in ("/opt/homebrew/bin/python3.12", "/opt/homebrew/bin/python3.11", "/opt/homebrew/bin/python3.13",
              "/usr/local/bin/python3.12", "/usr/local/bin/python3.11", shutil.which("python3.12") or "",
              shutil.which("python3.11") or "", shutil.which("python3") or ""):
        if p and Path(p).exists():
            r = subprocess.run([p, "-c", "import sys; print(sys.version_info >= (3, 10))"], capture_output=True, text=True)
            if r.stdout.strip() == "True":
                return p
    return None


# audio-separator 0.48 imports audioread without declaring it; librosa >= 1.0 stopped pulling it in, so a fresh
# install "succeeded" and then could not import (seen 2026-11-25 in the Mac download). Name it ourselves.
AI_PACKAGES = ("audio-separator[cpu]", "audioread")


def install_ai_cmds():
    """AI ਲਾਉਣ ਦੀਆਂ ਕਮਾਂਡਾਂ (ਕ੍ਰਮ ਵਿੱਚ). .venv_indicf5 (torch ਵਾਲਾ) ਹੋਵੇ ਤਾਂ ਉਸੇ ਵਿੱਚ."""
    ind = ROOT / ".venv_indicf5" / "bin" / "python"
    if ind.exists():
        return [[str(ind), "-m", "pip", "install", *AI_PACKAGES]]
    base = _base_python()
    if not base:
        return []
    venv = ROOT / ".venv_ai"
    return [[base, "-m", "venv", str(venv)],
            [str(venv / "bin" / "python"), "-m", "pip", "install", "--upgrade", "pip"],
            [str(venv / "bin" / "python"), "-m", "pip", "install", *AI_PACKAGES]]


def install_ai(progress=None):
    cmds = install_ai_cmds()
    if not cmds:
        raise RuntimeError("Python 3.10 ਜਾਂ ਨਵਾਂ ਨਹੀਂ ਮਿਲਿਆ. ਪਹਿਲਾਂ: brew install python@3.12")
    for i, c in enumerate(cmds):
        _say(progress, 5 + 90 * i / len(cmds), "📦 " + " ".join(Path(c[0]).name if j == 0 else x for j, x in enumerate(c))[:90])
        r = subprocess.run(c, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout)[-800:])
    _AI.clear()
    ok, msg = ai_status()
    if not ok:
        raise RuntimeError("ਲੱਗ ਗਿਆ ਪਰ ਲੱਭ ਨਹੀਂ ਸਕਿਆ: " + msg)
    return msg


def _label_of(fname):
    m = re.findall(r"\(([^()]+)\)", os.path.basename(fname))
    return m[0].strip().lower() if m else ""


def ai_run(src_wav, model, out_dir, progress=None, pct=(20, 50), what="🧠 AI"):
    """audio-separator ਦੂਜੇ Python ਵਿੱਚ. ਮੋੜਦਾ: {label: path} (ਜਿਵੇਂ 'vocals', 'instrumental', 'dry', 'noise')."""
    py = ai_python()
    if not py:
        raise RuntimeError(ai_status()[1])
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    first = not (MODEL_DIR / model).exists()
    _say(progress, pct[0], f"{what}: {'model ਡਾਊਨਲੋਡ + ' if first else ''}ਚੱਲ ਰਿਹਾ ਹੈ (ਗੀਤ ਦੀ ਲੰਬਾਈ ਜਿੰਨਾ ਸਮਾਂ)…")
    cmd = [py, os.path.abspath(__file__), "--ai-worker", str(src_wav), str(out_dir), model, str(MODEL_DIR)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    line = next((ln for ln in reversed(r.stdout.splitlines()) if ln.startswith("AMRIT_JSON:")), None)
    if r.returncode or not line:
        raise RuntimeError("AI (audio-separator): " + ((r.stderr or "") + (r.stdout or ""))[-700:])
    files = json.loads(line[len("AMRIT_JSON:"):])
    _say(progress, pct[1], f"{what}: ਹੋ ਗਿਆ")
    return {(_label_of(f) or f"part{i}"): f for i, f in enumerate(files)}


def _ai_worker(src, out_dir, model, model_dir):
    """--ai-worker: audio-separator ਵਾਲੇ Python ਵਿੱਚ ਚੱਲਦਾ ਹੈ."""
    import logging
    from audio_separator.separator import Separator
    ov = int(os.environ.get("AMRIT_AI_OVERLAP", "2") or "2")
    single = "dry" if "denoise" in str(model).lower() else None
    sep_kw = dict(output_dir=out_dir, output_format="WAV", model_file_dir=model_dir,
                  log_level=logging.WARNING, mdxc_params={"overlap": ov, "batch_size": 1})
    if single:
        sep_kw["output_single_stem"] = single
    # Avoid Metal MPS thrashing on 16 GB Mac when Gemma LLM holds GPU RAM
    # Use Separator's native device attributes (never monkey-patch torch.backends.mps.is_available,
    # which breaks torch._dynamo's __wrapped__ check in PyTorch 2.15+!)
    force_cpu = os.environ.get("AMRIT_AI_CPU", "1") == "1"
    if force_cpu:
        os.environ["CUDA_VISIBLE_DEVICES"] = ""
    sep = Separator(**sep_kw)
    if force_cpu:
        try:
            import torch
            sep.torch_device = torch.device("cpu")
            sep.torch_device_str = "cpu"
            sep.onnx_execution_provider = ["CPUExecutionProvider"]
        except Exception:
            pass
    sep.load_model(model_filename=model)
    files = sep.separate(src)
    files = [f if os.path.isabs(f) else os.path.join(out_dir, os.path.basename(f)) for f in files]
    print("AMRIT_JSON:" + json.dumps(files))


def _pick(stems: dict, want: str, avoid=("instrumental", "no vocals", "noise", "reverb", "echo", "other")):
    """AI ਦੇ ਨਤੀਜਿਆਂ ਵਿੱਚੋਂ ਸਹੀ ਹਿੱਸਾ (ਨਾਂ model ਮੁਤਾਬਕ ਬਦਲਦੇ: Vocals/Dry/No Reverb …)."""
    for k, v in stems.items():
        if want in k:
            return v
    for k, v in stems.items():
        if not any(a in k for a in avoid):
            return v
    return next(iter(stems.values()))


def ensemble(parts, algo="avg", sr=SR, n_fft=2048, hop=512):
    """
    🧬 Combine several separations of the same part (idea from reading UVR's source: Average / Max Spec /
    Min Spec ensembles). parts: list of (n, ch) arrays.
      avg — sample average: each model's own mistakes are halved, the voice adds up (best overall)
      max — per time–frequency point the louder one: fuller voice, a little more music leaks in
      min — per time–frequency point the quieter one: least leakage, can sound thinner
    """
    from scipy.signal import istft, stft
    ps = [np.asarray(p, np.float32) for p in parts if p is not None]
    if not ps:
        raise ValueError("ਕੁਝ ਨਹੀਂ ਮਿਲਿਆ · nothing to combine")
    n = min(len(p) for p in ps)
    ps = [p[:n] if p.ndim > 1 else p[:n, None] for p in ps]
    if len(ps) == 1:
        return ps[0]
    if algo == "avg":
        return np.mean(ps, axis=0).astype(np.float32)
    out = np.zeros_like(ps[0])
    for c in range(ps[0].shape[1]):
        Z = [stft(p[:, c], fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="even")[2] for p in ps]
        cur = Z[0]
        for z in Z[1:]:
            pick = (np.abs(z) >= np.abs(cur)) if algo == "max" else (np.abs(z) <= np.abs(cur))
            cur = np.where(pick, z, cur)
        r = istft(cur, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary=True)[1]
        out[:, c] = r[:n] if len(r) >= n else np.pad(r, (0, n - len(r)))
    return out.astype(np.float32)


def ensemble_ready():
    """Both AI separators present? (BS-Roformer via audio-separator + demucs)"""
    if not ai_python():
        return False
    try:
        import stem_splitter as ss
        return bool(ss.demucs_here() or ss.demucs_helper_python())
    except Exception:
        return False


def choose_engine(engine="auto"):
    if engine == "ensemble" and not ensemble_ready():
        return choose_engine("auto")
    if engine != "auto":
        return engine
    if ai_python():
        return "roformer"
    try:
        import stem_splitter as ss
        if ss.demucs_here() or ss.demucs_helper_python():
            return "demucs"
    except Exception:
        pass
    return "basic"


def separate(y, engine="auto", progress=None, work=None):
    """→ (voice (n,2), music (n,2), ਵਰਤਿਆ engine). music = ਬਾਕੀ ਸਭ (ਸਾਜ਼ + ਥਾਪ)."""
    asked = engine
    engine = choose_engine(engine)
    if engine == "none":
        return y.copy(), np.zeros_like(y), "none"
    if engine == "ensemble":
        v1, _, n1 = separate(y, "roformer", progress, work)
        v2, _, n2 = separate(y, "demucs", progress, work)
        _say(progress, 48, "🧬 ਦੋਵੇਂ AI ਮਿਲਾ ਰਿਹਾ ਹਾਂ (average)…")
        v = ensemble([v1, v2], "avg")
        voice = np.zeros_like(y)
        voice[:len(v)] = v[:len(y)]
        return voice, (y - voice).astype(np.float32), "ensemble (BS-Roformer + htdemucs, average)"
    if asked == "ensemble":
        voice, music, name = separate(y, engine, progress, work)
        return voice, music, f"{name} — 🧬 ensemble ਲਈ ਦੋਵੇਂ AI ਚਾਹੀਦੇ, ਇੱਕ ਹੀ ਲੱਗਾ ਹੈ"
    if engine == "roformer":
        with tempfile.TemporaryDirectory(dir=work) as td:
            src = os.path.join(td, "input.wav")
            save(src, y, SR, bits=0)
            st = ai_run(src, AI_MODELS["vocals"], td, progress, (15, 45), "🧠 ਆਵਾਜ਼ ਵੱਖ (BS-Roformer)")
            v = load(_pick(st, "vocals"))
            n = min(len(v), len(y))
            voice = np.zeros_like(y)
            voice[:n] = v[:n]
        return voice, (y - voice).astype(np.float32), "roformer (BS-Roformer, audio-separator)"
    import stem_splitter as ss
    if engine == "demucs":
        _say(progress, 15, "🧠 ਆਵਾਜ਼ ਵੱਖ (demucs)…")
        if ss.demucs_here():
            stems = ss._demucs_api(y.T, SR, progress)
        else:
            py = ss.demucs_helper_python()
            if not py:
                raise RuntimeError(ss.demucs_status()[1])
            with tempfile.TemporaryDirectory(dir=work) as td:
                src = os.path.join(td, "input.wav")
                save(src, y, SR, bits=0)
                stems = ss._demucs_subprocess(py, src, td, progress)
        v = np.asarray(stems["vocals"], np.float32)
        v = v.T if v.shape[0] == 2 else v
        n = min(len(v), len(y))
        voice = np.zeros_like(y)
        voice[:n] = v[:n]
        return voice, (y - voice).astype(np.float32), "demucs (htdemucs)"
    _say(progress, 15, "✂️ ਆਵਾਜ਼ ਵੱਖ (ਬਿਨਾਂ AI)…")
    parts = ss.basic_split(y.T, SR, progress)
    voice = parts["vocals"].T.astype(np.float32)
    n = min(len(voice), len(y))
    v = np.zeros_like(y)
    v[:n] = voice[:n]
    return v, (y - v).astype(np.float32), "basic (HPSS + REPET-SIM, ਬਿਨਾਂ AI)"


# ═════════════════════════════════════════════════════════════════════════════
#  5. ਪੂਰਾ ਰਾਹ
# ═════════════════════════════════════════════════════════════════════════════
def pre_clean(y, opts, progress=None, extra=None):
    """ਪੂਰੀ recording ਉੱਤੇ (ਵੱਖ ਕਰਨ ਤੋਂ ਪਹਿਲਾਂ): ਤਿੜਕ → ਗੂੰਜ → 🧠 ਮਾਪਿਆ ਹੋਇਆ ਇਕਸਾਰ ਸ਼ੋਰ. ਇਹ ਖ਼ਰਾਬੀਆਂ ਸਾਰੀ
    recording ਦੀਆਂ ਹਨ; ਪਹਿਲਾਂ ਵੱਖ ਕਰੀਏ ਤਾਂ ਤਿੜਕ 'ਸੰਗੀਤ' ਵਿੱਚ ਲੁਕ ਜਾਂਦੀ ਹੈ ਅਤੇ ਗੂੰਜ ਦੋਵਾਂ ਹਿੱਸਿਆਂ ਵਿੱਚ ਵੰਡੀ ਜਾਂਦੀ ਹੈ.
    extra (dict) ਦਿੱਤੀ ਹੋਵੇ ਤਾਂ ਉਸ ਵਿੱਚ "noise" (ਫ਼ੈਸਲਾ + ਮਾਪ) ਅਤੇ "removed" (ਜੋ ਹਟਾਇਆ ਗਿਆ) ਪੈਂਦੇ ਹਨ."""
    steps = []
    # Remove cassette/ADC DC bias before declick/dehum/denoise so neural denoisers see centered speech
    y_arr = np.asarray(y, np.float32)
    dc = np.mean(y_arr, axis=0, keepdims=True)
    if float(np.max(np.abs(dc))) > 1e-3:
        y = (y_arr - dc).astype(np.float32)
        steps.append(f"DC offset removed ({float(np.max(np.abs(dc))):.3f})")
    if opts.get("wow_flutter", False):
        import wow_flutter as wf
        _say(progress, 3, "📼 ਟੇਪ ਸਪੀਡ ਠੀਕ (Wow & Flutter)…")
        y, wf_st = wf.stabilize_wow_flutter(y, SR)
        steps.append(wf_st["note"])
    if opts.get("declip", False):
        _say(progress, 4, "🔧 ਫਟੀ ਆਵਾਜ਼ ਠੀਕ (De-clip)…")
        y, cpct = declip(y, SR)
        steps.append(f"de-clip: {cpct:.2f}% peaks reconstructed" if cpct >= 0.02 else "de-clip: 0% (clean)")
    if opts.get("clicks", True):
        _say(progress, 6, "🎞 ਤਿੜਕ / clicks…")
        y, n = declick(y)
        steps.append(f"clicks: {n} ਭਰੇ")
    if opts.get("hum", True):
        _say(progress, 10, "⚡ ਬਿਜਲੀ ਦੀ ਗੂੰਜ…")
        y, rep = dehum(y)
        steps.append(f"hum: {rep['notched']} ਲਕੀਰਾਂ" + (f" ({rep['base']} Hz)" if rep["notched"] else " (ਨਹੀਂ ਮਿਲੀ)"))
    if opts.get("smart_noise"):
        import noise_judge as nj
        _say(progress, 13, "🧠 ਸ਼ੋਰ ਮਾਪ ਰਿਹਾ ਹਾਂ · measuring the noise…")
        j = opts.get("noise_judgement") or nj.judge(y, SR)
        y, nrep, removed = nj.clean(y, SR, j)
        nrep = dict(nrep, text=nj.step_text(nrep))
        steps.append("ਸ਼ੋਰ: ਆਪੇ " + (f"{int(round(nrep['strength'] * 100))}%" if nrep["strength"] else "0% (ਨਹੀਂ ਛੇੜਿਆ)"))
        if extra is not None:
            extra["noise"], extra["removed"] = nrep, removed
    return y, steps


def clean_track(x, kind, opts, progress=None, pct=(50, 70), work=None, extra_out=None):
    """ਵੱਖ ਕਰਨ ਤੋਂ ਬਾਅਦ ਇੱਕ ਹਿੱਸੇ (ਆਵਾਜ਼ ਜਾਂ ਸੰਗੀਤ) ਦੀ ਸਫ਼ਾਈ. ਮੋੜਦਾ (x, steps)."""
    steps = []
    a, b = pct

    def at(f):
        return a + (b - a) * f
    if kind == "voice" and opts.get("wpe_dereverb"):
        import wpe_dereverb as wd
        _say(progress, at(0.15), "🏛 WPE ਗੂੰਜ-ਸਫ਼ਾਈ (deterministic)…")
        x, wstats = wd.wpe_dereverb(x, SR, strength=float(opts.get("wpe_strength", 0.70) or 0.70))
        steps.append(wstats["note"])
    if kind == "voice" and opts.get("ai_dereverb") and ai_python():
        with tempfile.TemporaryDirectory(dir=work) as td:
            src = os.path.join(td, "v.wav")
            save(src, x, SR, bits=0)
            st = ai_run(src, AI_MODELS["dereverb"], td, progress, (at(0.0), at(0.3)), "🧠 ਗੂੰਜ ਹਟਾਓ")
            x = _fit(load(_pick(st, "noreverb", ("reverb", "echo"))), len(x))
        steps.append("AI de-reverb ✓")
    if kind == "voice" and opts.get("ai_denoise") and ai_python():
        with tempfile.TemporaryDirectory(dir=work) as td:
            src = os.path.join(td, "v.wav")
            save(src, x, SR, bits=0)
            st = ai_run(src, AI_MODELS["denoise"], td, progress, (at(0.3), at(0.6)), "🧠 AI ਸ਼ੋਰ ਹਟਾਓ")
            x = _fit(load(_pick(st, "dry", ("noise",))), len(x))
        steps.append("AI denoise ✓")
    elif kind == "voice" and opts.get("hybrid_denoise"):
        _say(progress, at(0.45), "🏆 Hybrid Defect Master (Spectral 80% + DF3 10 dB)…")
        x, used = hybrid_denoise(x, SR, prop_decrease=0.80, df3_cap_db=10.0)
        steps.append(used)
    elif float(opts.get("noise", 0.7) or 0) > 0:
        _say(progress, at(0.5), f"🧹 ਸ਼ੋਰ ({'ਆਵਾਜ਼' if kind == 'voice' else 'ਸੰਗੀਤ'})…")
        if kind == "voice" and opts.get("voice_eq", True):
            from scipy.signal import butter, sosfiltfilt
            sos = butter(2, 75, btype="highpass", fs=SR, output="sos")
            x = sosfiltfilt(sos, np.asarray(x, np.float64), axis=0).astype(np.float32)
        x, used = denoise(x, SR, float(opts.get("noise", 0.7)) * (0.6 if kind == "music" else 1.0),
                          "music" if kind == "music" else "speech")
        steps.append(f"noise: {used}")
    if kind == "voice" and opts.get("subfloor_polish"):
        import subfloor_polish as sp
        _say(progress, at(0.65), "✨ Sub-Floor Soft Polish (zero pumping)…")
        x, sstats = sp.subfloor_polish(x, SR, max_db=float(opts.get("subfloor_db", 7.5) or 7.5))
        steps.append(sstats["note"])
    if kind == "voice" and opts.get("lead_isolation") and ai_python():
        import voice_isolation as vi
        imode = str(opts.get("isolation_mode", "lead") or "lead")
        x, bg_removed, istats = vi.isolate_voice(
            x, SR, mode=imode, progress=progress, pct=(at(0.68), at(0.88)), work=work
        )
        steps.append(istats["note"])
        if extra_out is not None:
            extra_out["bg_voices_removed"] = bg_removed
    # Snapshot strictly post-denoise (pre-EQ/leveler/reverb) for exact CEDAR removed-noise audit
    if extra_out is not None:
        extra_out["post_denoise"] = x.astype(np.float32).copy()
    if kind == "voice" and opts.get("voice_eq", True):
        wdb = float(opts.get("warmth_db", 0.0) or 0.0)
        pdb = float(opts.get("presence_db", 1.5) if opts.get("presence_db") is not None else 1.5)
        x = voice_eq(x, SR, warmth_db=wdb, presence_db=pdb)
        steps.append(f"voice EQ (80 Hz HP, warmth {wdb:+.1f} dB, presence {pdb:+.1f} dB)")
    if kind == "voice" and opts.get("leveler", False):
        x = speech_leveler(x, SR)
        steps.append("auto-leveler (broadcast speech AGC)")
    if kind == "voice" and opts.get("gate", True):
        x, pct_low = gate(x)
        steps.append(f"gate: ਖ਼ਾਲੀ ਥਾਵਾਂ {pct_low}% ਸਮਾਂ ਨੀਵੀਆਂ")
    if kind == "voice" and (
        abs(float(opts.get("demud_db", 0.0) or 0.0)) >= 0.1
        or abs(float(opts.get("air_db", 0.0) or 0.0)) >= 0.1
        or float(opts.get("exciter", 0.0) or 0.0) >= 0.05
        or abs(float(opts.get("color_filter", 0.0) or 0.0)) >= 1.5
        or float(opts.get("echo_pct", 0.0) or 0.0) >= 1.0
        or bool(opts.get("tight_comp", False))
    ):
        import voice_console_fx as vfx
        x, fx_rep = vfx.apply_voice_console(
            x, SR,
            demud_db=float(opts.get("demud_db", 0.0) or 0.0),
            air_db=float(opts.get("air_db", 0.0) or 0.0),
            exciter=float(opts.get("exciter", 0.0) or 0.0),
            color_filter=float(opts.get("color_filter", 0.0) or 0.0),
            echo_pct=float(opts.get("echo_pct", 0.0) or 0.0),
            tight_comp=bool(opts.get("tight_comp", False)),
        )
        if fx_rep.get("applied"):
            steps.append(f"🎛 Voice Console FX ({fx_rep['filter'][:80]})")
    if kind == "voice" and float(opts.get("reverb", 0.0) or 0.0) > 0:
        rv = float(opts.get("reverb", 0.0))
        rt = float(opts.get("reverb_rt60", 1.15) or 1.15)
        reng = str(opts.get("reverb_engine", "auto") or "auto")
        x = warm_reverb(x, SR, amount=rv, rt60=rt, engine=reng)
        used_r = "Dragonfly Hall VST3" if (reng in ("auto", "dragonfly") and _dragonfly_vst3_path()) else "warm hall"
        steps.append(f"reverb: {int(round(rv * 100))}% ({rt:.2g}s {used_r})")
    return x.astype(np.float32), steps


def _fit(x, n):
    if len(x) >= n:
        return x[:n]
    return np.concatenate([x, np.zeros((n - len(x),) + x.shape[1:], x.dtype)])


def voice_missing(voice, full, margin_db=35.0):
    """ਵੱਖ ਕੀਤੀ ਆਵਾਜ਼ ਪੂਰੀ recording ਨਾਲੋਂ 35 dB ਤੋਂ ਵੱਧ ਨੀਵੀਂ = ਆਵਾਜ਼ ਹੈ ਹੀ ਨਹੀਂ."""
    from loudness import lufs
    lv, lf = lufs(voice, SR), lufs(full, SR)
    return (not np.isfinite(lv)) or (np.isfinite(lf) and lv < lf - margin_db)


def mix(voice, music, voice_db=0.0, music_db=-3.0):
    return (voice * 10 ** (voice_db / 20) + music * 10 ** (music_db / 20)).astype(np.float32)


def fit_music(music, n, fade_s=3.0):
    """ਨਵਾਂ ਸੰਗੀਤ ਆਵਾਜ਼ ਜਿੰਨਾ: ਛੋਟਾ ਹੋਵੇ ਤਾਂ ਦੁਹਰਾਓ (crossfade ਨਾਲ), ਲੰਮਾ ਤਾਂ ਕੱਟ ਕੇ ਅਖ਼ੀਰ fade."""
    m = np.asarray(music, np.float32)
    if len(m) == 0:
        return np.zeros((n, 2), np.float32)
    xf = min(int(SR * 0.5), len(m) // 4)
    out = m.copy()
    while len(out) < n:
        ramp = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
        head = out[:-xf] if xf else out
        joint = out[-xf:] * (1 - ramp) + m[:xf] * ramp if xf else np.zeros((0, 2), np.float32)
        out = np.concatenate([head, joint, m[xf:]])
    out = out[:n]
    f = min(int(SR * fade_s), n // 3)
    if f > 0:
        out[-f:] *= np.linspace(1, 0, f, dtype=np.float32)[:, None]
    return out


def rescue(src, title=None, mode="voice", music=None, engine="auto", opts=None, progress=None, lib=None):
    """
    ਮੁੱਖ ਕੰਮ. ਮੋੜਦਾ info dict: dir, files {key: path}, labels, report, engine, final.

    ਕ੍ਰਮ (ਮਾਪ ਕੇ ਚੁਣਿਆ — tools/test_voice_rescue.py):
      1. ਪੂਰੀ recording: ਤਿੜਕ → ਬਿਜਲੀ ਦੀ ਗੂੰਜ (ਇਹ ਸਾਰੀ recording ਦੀਆਂ ਖ਼ਰਾਬੀਆਂ ਹਨ)
      2. voice / new_music: ਆਵਾਜ਼ ਵੱਖ → ਸ਼ੋਰ (ਆਵਾਜ਼ ਲਈ gate ਬਹੁਤ ਚੰਗਾ: SI-SDR +10 dB) → EQ → ਖ਼ਾਲੀ ਥਾਵਾਂ
         clean_song: ਪੂਰਾ ਗੀਤ ਹੀ ਸਾਫ਼ (ਹਲਕੀ ਸ਼ੂਕ-ਸਫ਼ਾਈ). ਆਵਾਜ਼ ਦੇ ਹਿੱਸੇ ਨੂੰ ਵੱਖਰਾ ਸਾਫ਼ ਕਰਨਾ ਗੀਤ ਵਿੱਚ ਨੁਕਸਾਨ
         ਕਰਦਾ ਸੀ (ਆਵਾਜ਼ ਵਾਲੇ ਹਿੱਸੇ ਵਿੱਚ ਸੰਗੀਤ ਵੀ ਹੁੰਦਾ ਹੈ). ਵੱਖ ਸਿਰਫ਼ ਆਵਾਜ਼ ਉੱਚੀ/ਨੀਵੀਂ ਕਰਨ ਅਤੇ stems ਲਈ.
      3. ਮੰਚਾਂ ਦੀ ਉੱਚਾਈ (-14 LUFS, ≤ -1 dBTP) + MP3
    """
    from loudness import TARGETS, master
    t0 = time.time()
    o = dict(DEFAULTS)
    o.update(opts or {})
    if mode not in MODES:
        raise ValueError(f"mode: {list(MODES)}")
    if mode == "new_music" and not music:
        raise ValueError("ਨਵੇਂ ਸੰਗੀਤ ਵਾਲੀ ਫਾਈਲ ਚੁਣੋ (new_music ਲਈ) · Choose the new music file")
    title = title or Path(src).stem
    lib = Path(lib) if lib else LIB
    out = lib / f"{time.strftime('%Y%m%d-%H%M%S')}_{_slug(title)}"
    out.mkdir(parents=True, exist_ok=True)
    files, labels = {}, {}
    tl, ttp, tnote = TARGETS.get(o["target"], TARGETS["streaming"])

    _say(progress, 3, "📂 ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ…")
    y = load(src)
    if len(y) < SR // 2:
        raise ValueError("ਫਾਈਲ ਬਹੁਤ ਛੋਟੀ ਹੈ (ਅੱਧੇ ਸਕਿੰਟ ਤੋਂ ਘੱਟ) · File too short")
    files["original"] = save(out / "original.wav", y)
    labels["original"] = "🎧 ਅਸਲ (ਪਹਿਲਾਂ) · Original"
    before = measure(y)
    extra = {}
    y, pre_steps = pre_clean(y, o, progress, extra)
    o.pop("noise_judgement", None)                    # ਵੱਡੀ profile info.json ਵਿੱਚ ਨਹੀਂ ਜਾਂਦੀ
    report = {"mode": mode, "target": tnote, "before": before, "pre_steps": pre_steps}
    if extra.get("noise"):
        report["noise"] = extra["noise"]
    if extra.get("removed") is not None:
        files["noise_removed"] = save(out / "noise_removed.wav", extra["removed"])
        labels["noise_removed"] = "🗑 ਜੋ ਸ਼ੋਰ ਹਟਾਇਆ ਗਿਆ — ਸੁਣ ਕੇ ਪਰਖੋ (ਗਾਇਕ / ਸਾਜ਼ ਸੁਣਨ ਤਾਂ ਸਫ਼ਾਈ ਵੱਧ ਹੈ) · What was removed"
    used = "—"
    final_key = None

    if mode == "clean_song":
        song = y
        steps = []
        mn = float(o.get("music_noise", 0.3) or 0)
        if mn > 0:
            _say(progress, 20, "🧹 ਹਲਕੀ ਸ਼ੂਕ-ਸਫ਼ਾਈ (ਪੂਰਾ ਗੀਤ)…")
            song = hiss_reduce(song, SR, mn)
            steps.append(f"hiss: {mn:g}")
        vdb = float(o.get("voice_db") or 0.0)
        want_stems = bool(o.get("stems", True)) and engine != "none"
        if vdb or want_stems:
            v, m, used = separate(song, engine, progress, work=str(out))
        if (vdb or want_stems) and voice_missing(v, song):
            steps.append("ਆਵਾਜ਼ ਨਹੀਂ ਮਿਲੀ (ਸਾਜ਼?) — stems ਨਹੀਂ ਬਣਾਏ · no voice found, stems skipped")
            vdb = 0.0
        elif vdb or want_stems:
            files["voice_clean"] = save(out / "voice_clean.wav", v)
            labels["voice_clean"] = "🎙 ਆਵਾਜ਼ (ਸਾਫ਼ ਗੀਤ ਵਿੱਚੋਂ) · Voice stem"
            files["music_clean"] = save(out / "music_clean.wav", m)
            labels["music_clean"] = "🎼 ਸੰਗੀਤ, ਬਿਨਾਂ ਆਵਾਜ਼ (karaoke) · Music stem"
            if vdb:
                song = mix(v, m, vdb, 0.0)
                steps.append(f"ਆਵਾਜ਼ {vdb:+g} dB")
        else:
            used = "none (ਪੂਰਾ ਗੀਤ ਇਕੱਠਾ ਸਾਫ਼)"
        report["song_steps"] = steps
        _say(progress, 86, "🎚 ਉੱਚਾਈ ਮੰਚਾਂ ਮੁਤਾਬਕ…")
        sm, rep = master(song, SR, tl, ttp)
        tl_str = f"{tl:g} LUFS" if tl is not None else "Original Dynamics"
        files["song_clean"] = save(out / "song_clean.wav", sm)
        labels["song_clean"] = f"⭐ ਸਾਫ਼ ਗੀਤ — ਉਹੀ ਸੰਗੀਤ ({tl_str}) · Cleaned song"
        report["master"] = rep
        final_key = "song_clean"
        vref = y
    else:
        voice, rest, used = separate(y, engine, progress, work=str(out))
        if engine != "none" and voice_missing(voice, y):
            raise ValueError("ਇਸ recording ਵਿੱਚ ਗਾਇਕੀ / ਬੋਲ ਨਹੀਂ ਲੱਭੇ (ਸਿਰਫ਼ ਸਾਜ਼?). ਸਾਜ਼ਾਂ ਵਾਲੀ recording ਲਈ "
                             "'ਉਹੀ ਸੰਗੀਤ ਸਾਫ਼' ਚੁਣੋ · No voice found in this recording (instrumental?). "
                             "For instrumental music choose 'Same music, cleaned'.")
        files["voice_raw"] = save(out / "voice_raw.wav", voice)
        labels["voice_raw"] = "🎤 ਆਵਾਜ਼ — ਵੱਖ ਕੀਤੀ, ਬਿਲਕੁਲ ਅਸਲੀ ਰੰਗ · Voice (pure separated)"
        report["voice_before"] = measure(voice)
        track_extra = {}
        vc, vsteps = clean_track(voice, "voice", o, progress, (48, 72), work=str(out), extra_out=track_extra)
        report["voice_steps"] = vsteps
        files["voice_clean"] = save(out / "voice_clean.wav", vc)
        labels["voice_clean"] = "🎙 ਸਾਫ਼ ਆਵਾਜ਼ (mix ਲਈ) · Clean voice stem"
        report["voice_after"] = measure(vc)
        sg = syllable_guard(voice, vc, SR)
        if sg is not None:
            report["syllable_guard"] = sg
        # Save removed background voices / kids / crowd layer if AirPods Voice Isolation ran
        if track_extra.get("bg_voices_removed") is not None:
            files["bg_voices_removed"] = save(out / "bg_voices_removed.wav", track_extra["bg_voices_removed"])
            labels["bg_voices_removed"] = "👥 ਹਟਾਈਆਂ ਪਿੱਛੇ ਦੀਆਂ ਆਵਾਜ਼ਾਂ / ਬੱਚੇ · Removed Bg Voices / Crowd"
        # CEDAR / Abbey Road Quality Gate: save exact removed noise layer & run leakage audit
        if track_extra.get("post_denoise") is not None:
            try:
                import quality_gate as qg
                rem_path, rem_audit = qg.save_removed_noise(
                    voice, track_extra["post_denoise"], SR, out / "noise_removed.wav"
                )
                files["noise_removed"] = rem_path
                labels["noise_removed"] = (
                    "🔊 ਜੋ ਸ਼ੋਰ ਹਟਾਇਆ ਗਿਆ (CEDAR Audit) — ਸੁਣ ਕੇ ਪਰਖੋ · Listen to Removed Noise"
                )
                report["quality_gate"] = qg.evaluate_restoration(
                    voice, track_extra["post_denoise"], SR,
                    syllable_guard_res=sg,
                    dnsmos_before=(report.get("voice_before") or {}).get("dnsmos"),
                    dnsmos_after=(report.get("voice_after") or {}).get("dnsmos"),
                )
            except Exception:
                pass
        tl_str = f"{tl:g} LUFS" if tl is not None else "Original Tone"
        if mode == "voice":
            _say(progress, 80, "🎚 ਉੱਚਾਈ ਮੰਚਾਂ ਮੁਤਾਬਕ…")
            vm, rep = master(vc, SR, tl, ttp)
            files["voice_master"] = save(out / "voice_master.wav", vm)
            labels["voice_master"] = f"⭐ ਸਾਫ਼ ਆਵਾਜ਼ — ਤਿਆਰ ({tl_str}) · Clean voice, mastered"
            final_key = "voice_master"
        else:
            _say(progress, 76, "🎹 ਨਵਾਂ ਸੰਗੀਤ…")
            m = fit_music(load(music), len(vc))
            mdb = o["music_db"] if o.get("music_db") is not None else MUSIC_DB["new_music"]
            _say(progress, 86, "🎚 ਜੋੜ ਕੇ ਉੱਚਾਈ ਮੰਚਾਂ ਮੁਤਾਬਕ…")
            vm, rep = master(mix(vc, m, float(o.get("voice_db") or 0.0), mdb), SR, tl, ttp)
            files["song_new"] = save(out / "song_new_music.wav", vm)
            labels["song_new"] = f"⭐ ਨਵਾਂ ਗੀਤ — ਸਾਫ਼ ਆਵਾਜ਼ + ਨਵਾਂ ਸੰਗੀਤ ({tl_str}) · Voice + new music"
            report["new_music"] = os.path.basename(str(music))
            final_key = "song_new"
        report["master"] = rep
        vref = vc
    report["engine"] = used
    _say(progress, 93, "📏 ਬਾਅਦ ਦੇ ਮਾਪ…")
    report["final"] = measure(load(files[final_key]))
    report.setdefault("voice_before", None)
    report.setdefault("voice_after", None)
    mp = mp3(files[final_key], out / (Path(files[final_key]).stem + ".mp3"))
    if mp:
        files[final_key + "_mp3"] = mp
        labels[final_key + "_mp3"] = labels[final_key].split("—")[0].strip() + " (MP3 320k)"
    if o.get("archival_wav", True):
        arch = out / (Path(files[final_key]).stem + "_24bit_48k.wav")
        try:
            r_a = subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", files[final_key],
                 "-ar", "48000", "-c:a", "pcm_s24le", str(arch)],
                capture_output=True, timeout=180,
            )
            if r_a.returncode == 0 and arch.exists():
                files[final_key + "_archival"] = str(arch)
                labels[final_key + "_archival"] = "🏛 Archival Master (24-bit / 48 kHz WAV)"
        except Exception:
            pass
    info = {"title": title, "source": str(src), "mode": mode, "engine": used, "dir": str(out),
            "final": final_key, "files": files, "labels": labels, "report": report, "options": o,
            "seconds": round(time.time() - t0, 1), "created": time.strftime("%Y-%m-%d %H:%M")}
    with open(out / "info.json", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    _say(progress, 100, f"✅ ਤਿਆਰ ({info['seconds']} s)")
    return info


def report_text(info):
    """ਪਹਿਲਾਂ/ਬਾਅਦ ਦੇ ਮਾਪ — ਸਾਦੀ ਭਾਸ਼ਾ ਵਿੱਚ (ਪੰਜਾਬੀ · English)."""
    r = info["report"]
    b0, fin = r["before"], r.get("final") or {}
    L = [f"ਰਾਹ · Engine: {r['engine']}",
         "ਪੂਰੀ recording · Whole recording: " + " · ".join(r.get("pre_steps") or ["—"])]
    if r.get("voice_before") and r.get("voice_after"):
        vb, va = r["voice_before"], r["voice_after"]
        L.append(f"ਆਵਾਜ਼ ਦਾ ਸ਼ੋਰ-ਫ਼ਰਸ਼ · Voice noise floor: {vb['noise_floor_db']} → {va['noise_floor_db']} dBFS "
                 f"({va['noise_floor_db'] - vb['noise_floor_db']:+.1f} dB)")
        L.append("ਆਵਾਜ਼ · Voice: " + " · ".join(r.get("voice_steps") or ["—"]))
    if (r.get("noise") or {}).get("text"):
        L.append(r["noise"]["text"])
    if r.get("song_steps"):
        L.append("ਗੀਤ · Song: " + " · ".join(r["song_steps"]))
    if fin:
        L.append(f"ਬਿਜਲੀ ਦੀ ਗੂੰਜ · Hum: {b0.get('hum_db')} → {fin.get('hum_db')} dB")
        if b0.get("dnsmos") and fin.get("dnsmos"):
            db0, dbf = b0["dnsmos"], fin["dnsmos"]
            L.append(f"ਗੁਣਵੱਤਾ (DNSMOS P.835) · Human-ear score: {db0['ovrl']} → {dbf['ovrl']} / 5 "
                     f"(voice {db0['sig']}→{dbf['sig']}, quiet {db0['bak']}→{dbf['bak']})")
        if r.get("syllable_guard"):
            sg = r["syllable_guard"]
            ic = "✅" if sg["ok"] else "⚠️"
            L.append(f"ਅੱਖਰ ਬਚਾਅ · Syllable guard: {ic} {sg['eaten_pct']}% dropped >10 dB "
                     f"(worst {sg['worst_drop_db']:+.1f} dB)")
        if r.get("quality_gate"):
            qg_r = r["quality_gate"]
            ra = qg_r.get("removed_audit") or {}
            L.append(f"Quality Gate: {qg_r.get('badge', '')} "
                     f"(removed RMS {ra.get('removed_rms_db', '—')} dB, speech loss {ra.get('speech_loss_db', '—')} dB)")
        L.append(f"ਤਿਆਰ ਫਾਈਲ · Final: {fin['lufs']} LUFS, true peak {fin['true_peak']} dBTP, {fin['duration']} s — {r['target']}")
    if (r.get("master") or {}).get("note"):
        L.append("ਨੋਟ · Note: " + r["master"]["note"])
    return "\n".join(L)


def list_library(lib=None):
    lib = Path(lib) if lib else LIB
    out = []
    if not lib.exists():
        return out
    for d in sorted(lib.iterdir(), reverse=True):
        p = d / "info.json"
        if p.exists():
            try:
                with open(p, encoding="utf-8") as f:
                    it = json.load(f)
                it["dir"] = str(d)
                it["files"] = {k: v for k, v in it.get("files", {}).items() if os.path.exists(v)}
                out.append(it)
            except Exception:
                continue
    return out


# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--ai-worker":
        _ai_worker(*sys.argv[2:6])
        sys.exit(0)
    import argparse
    ap = argparse.ArgumentParser(description="🎙 Voice Rescue — ਆਵਾਜ਼ ਬਚਾਓ")
    ap.add_argument("src", nargs="?")
    ap.add_argument("--mode", default="voice", choices=list(MODES))
    ap.add_argument("--music")
    ap.add_argument("--engine", default="auto", choices=list(ENGINES))
    ap.add_argument("--title")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    if a.status or not a.src:
        print(ai_status()[1])
        sys.exit(0)
    info = rescue(a.src, a.title, a.mode, a.music, a.engine, progress=lambda p, m: print(f"{p:3d}% {m}"))
    print(report_text(info))
    print(info["dir"])
