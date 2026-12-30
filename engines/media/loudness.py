# -*- coding: utf-8 -*-
"""
loudness.py — ਉੱਚਾਈ ਮਾਪਣਾ ਅਤੇ ਠੀਕ ਕਰਨਾ (ITU-R BS.1770-4 / EBU R128), ਬਿਨਾਂ ਕਿਸੇ ਵਾਧੂ library ਦੇ.
Loudness measurement and mastering to platform targets, numpy + scipy only.

    lufs(y, sr)                → integrated loudness (LUFS), gated (-70 LUFS ਅਤੇ -10 LU)
    true_peak_db(y, sr)        → true peak (dBTP), 4× oversampling
    master(y, sr, target, tp)  → ਉੱਚਾਈ target LUFS ਤੇ, true peak ≤ tp (ਨਰਮ look-ahead limiter)
    measure_file(path)         → {"lufs", "true_peak", "peak", "duration", "sr", "channels"}

ਮਾਪ pyloudnorm ਅਤੇ ffmpeg (ebur128) ਨਾਲ ਮਿਲਾ ਕੇ ਪਰਖੇ ਹਨ: tools/test_voice_rescue.py.
y: (n,) mono ਜਾਂ (n, ch) / (ch, n) — ਦੋਵੇਂ ਚੱਲਦੇ (ਛੋਟਾ ਪਾਸਾ = ਚੈਨਲ).
"""
from __future__ import annotations

import math

import numpy as np

# ਮੰਚਾਂ ਦੀਆਂ ਉੱਚਾਈਆਂ (2026-10 ਨੂੰ ਪਰਖੀਆਂ — ਬਦਲ ਸਕਦੀਆਂ ਹਨ; ਸਰੋਤ docs/USER_GUIDE ਵਿੱਚ)
TARGETS = {
    "preserve": (None, -0.5, "🎵 ਅਸਲੀ ਉੱਚਾਈ (Original Dynamics — ਬਿਨਾਂ ਦਬਾਏ / no limiting)"),
    "streaming": (-14.0, -1.0, "Spotify / YouTube Music / Amazon (distributor ਰਾਹੀਂ): -14 LUFS, ≤ -1 dBTP"),
    "youtube": (-14.0, -1.0, "YouTube: -14 LUFS"),
    "apple": (-16.0, -1.0, "Apple Music (Sound Check): -16 LUFS"),
    "social": (-14.0, -1.0, "Instagram / Facebook / TikTok / WhatsApp: -14 LUFS"),
    "podcast": (-16.0, -1.0, "Podcast / ਕਥਾ: -16 LUFS"),
    "archive": (-23.0, -2.0, "ਸੰਭਾਲ (EBU R128 ਪ੍ਰਸਾਰਣ): -23 LUFS"),
}


def _as_nc(y):
    """→ (n, ch) float64."""
    x = np.asarray(y, dtype=np.float64)
    if x.ndim == 1:
        return x[:, None]
    if x.shape[0] < x.shape[1] and x.shape[0] <= 8:
        x = x.T
    return x


def _like(x_nc, ref):
    """(n, ch) → ref ਵਾਲਾ ਆਕਾਰ."""
    r = np.asarray(ref)
    if r.ndim == 1:
        return x_nc[:, 0]
    if r.shape[0] < r.shape[1] and r.shape[0] <= 8:
        return x_nc.T
    return x_nc


def _k_filter(sr):
    """BS.1770 K-weighting: high-shelf (+4 dB ~1.5 kHz) + RLB high-pass (~38 Hz). ਕਿਸੇ ਵੀ sr ਲਈ."""
    # Pre-filter (shelf)
    f0, G, Q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K = math.tan(math.pi * f0 / sr)
    Vh = 10 ** (G / 20)
    Vb = Vh ** 0.4996667741545416
    a0 = 1 + K / Q + K * K
    b1 = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a1 = [1.0, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    # RLB high-pass
    f0, Q = 38.13547087602444, 0.5003270373238773
    K = math.tan(math.pi * f0 / sr)
    a0 = 1 + K / Q + K * K
    b2 = [1.0, -2.0, 1.0]
    a2 = [1.0, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    return (b1, a1), (b2, a2)


def lufs(y, sr) -> float:
    """Integrated loudness (LUFS). ਚੁੱਪ / ਬਹੁਤ ਛੋਟੀ ਆਵਾਜ਼ → -inf."""
    from scipy.signal import lfilter
    x = _as_nc(y)
    if len(x) < int(0.4 * sr):
        return float("-inf")
    (b1, a1), (b2, a2) = _k_filter(sr)
    z = lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)
    blk, hop = int(round(0.4 * sr)), int(round(0.1 * sr))
    n = 1 + (len(z) - blk) // hop
    # ਹਰ 400 ms ਖਿੜਕੀ ਦੀ mean-square (cumsum ਨਾਲ ਤੇਜ਼)
    c = np.cumsum(np.concatenate([np.zeros((1, z.shape[1])), z * z]), axis=0)
    starts = np.arange(n) * hop
    ms = (c[starts + blk] - c[starts]) / blk                       # (n, ch)
    w = np.ones(z.shape[1])                                        # L/R/C = 1 (surround ਨਹੀਂ ਵਰਤਦੇ)
    power = (ms * w).sum(1)
    with np.errstate(divide="ignore"):
        lk = -0.691 + 10 * np.log10(np.maximum(power, 1e-20))
    g = power[lk > -70.0]
    if not len(g):
        return float("-inf")
    rel = -0.691 + 10 * math.log10(g.mean()) - 10.0
    g2 = power[(lk > -70.0) & (lk > rel)]
    if not len(g2):
        return float("-inf")
    return float(-0.691 + 10 * math.log10(g2.mean()))


def true_peak_db(y, sr, oversample=4) -> float:
    """True peak (dBTP): 4× oversampling (BS.1770 Annex 2 ਵਾਂਗ)."""
    from scipy.signal import resample_poly
    x = _as_nc(y)
    if not len(x):
        return float("-inf")
    up = resample_poly(x, oversample, 1, axis=0) if sr < 176400 else x
    pk = float(np.max(np.abs(up))) if up.size else 0.0
    return 20 * math.log10(pk) if pk > 0 else float("-inf")


def peak_db(y) -> float:
    pk = float(np.max(np.abs(np.asarray(y)))) if np.size(y) else 0.0
    return 20 * math.log10(pk) if pk > 0 else float("-inf")


def _limiter(x, sr, ceiling, hold_ms=40.0, smooth_ms=15.0):
    """
    ਨਰਮ peak limiter (x: (n, ch), ceiling ਰੇਖਿਕ). ਸਭ ਚੈਨਲ ਇਕੱਠੇ — stereo ਤਸਵੀਰ ਨਹੀਂ ਹਿੱਲਦੀ.
    gain = ਹਰ sample ਦੀ ਲੋੜ ਦਾ min (±hold/2), ਫਿਰ smooth_ms ਦੀ ਔਸਤ. smooth ≤ hold/2 ਹੋਣ ਕਰਕੇ
    ਔਸਤ ਕਦੇ ਲੋੜ ਤੋਂ ਉੱਪਰ ਨਹੀਂ ਜਾਂਦੀ, ਇਸ ਲਈ ਕੋਈ sample ceiling ਤੋਂ ਉੱਪਰ ਨਹੀਂ ਜਾਂਦਾ.
    """
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    pk = np.max(np.abs(x), axis=1)
    need = np.minimum(1.0, ceiling / np.maximum(pk, 1e-12))
    if need.min() >= 1.0:
        return x
    h = max(3, int(sr * hold_ms / 1000) | 1)
    s = max(1, min(int(sr * smooth_ms / 1000), h // 2))
    g = minimum_filter1d(need, size=h, mode="nearest")
    g = uniform_filter1d(g, size=s, mode="nearest")
    return x * np.minimum(g, need)[:, None]


def master(y, sr, target_lufs=-14.0, tp_db=-1.0, max_gain_db=30.0):
    """
    ਉੱਚਾਈ target ਤੇ ਅਤੇ true peak ≤ tp_db. ਮੋੜਦਾ: (y_out, report).
    ਤਰੀਕਾ: gain → limiter (sample peak ceiling ਥੋੜ੍ਹਾ ਹੇਠ) → true peak ਮਾਪੋ → ਲੋੜ ਹੋਵੇ ਤਾਂ ceiling ਹੋਰ ਹੇਠ.
    """
    x = _as_nc(y)
    before = lufs(x, sr)
    rep = {"lufs_before": round(before, 2) if np.isfinite(before) else before, "target": target_lufs, "tp_target": tp_db}
    if not np.isfinite(before):
        rep.update(lufs_after=before, true_peak=true_peak_db(x, sr), gain_db=0.0, note="ਚੁੱਪ / ਬਹੁਤ ਛੋਟੀ")
        return _like(x, y).astype(np.float32), rep
    if target_lufs is None:
        # Preserve original vocal dynamics & tone — only guard against true-peak clipping
        tp_now = true_peak_db(x, sr)
        gain_db = min(0.0, tp_db - tp_now) if np.isfinite(tp_now) else 0.0
        out = x * (10 ** (gain_db / 20)) if gain_db < 0 else x
        rep.update(lufs_after=round(lufs(out, sr), 2), true_peak=round(true_peak_db(out, sr), 2),
                   gain_db=round(gain_db, 2), note="ਅਸਲੀ ਉੱਚਾਈ ਅਤੇ ਰੰਗ ਬਰਕਰਾਰ (Original dynamics preserved)")
        return _like(out, y).astype(np.float32), rep
    out = x
    gain_total = 0.0
    ceiling_db = tp_db - 0.3
    for _ in range(6):
        cur = lufs(out, sr)
        gain = float(np.clip(target_lufs - cur, -60.0, max_gain_db - gain_total))
        out = out * 10 ** (gain / 20)
        gain_total += gain
        out = _limiter(out, sr, 10 ** (ceiling_db / 20))
        tp = true_peak_db(out, sr)
        cur = lufs(out, sr)
        if tp <= tp_db + 0.05 and abs(cur - target_lufs) <= 0.3:
            break
        if tp > tp_db + 0.05:
            ceiling_db -= (tp - tp_db) + 0.1
    rep.update(lufs_after=round(lufs(out, sr), 2), true_peak=round(true_peak_db(out, sr), 2),
               gain_db=round(gain_total, 2))
    if rep["lufs_after"] < target_lufs - 0.5:
        rep["note"] = "ਇੰਨੀ ਉੱਚੀ ਕਰਨ ਲਈ ਬਹੁਤ ਦਬਾਉਣਾ ਪੈਂਦਾ — ਆਵਾਜ਼ ਸਾਫ਼ ਰੱਖਣ ਲਈ ਥੋੜ੍ਹੀ ਨੀਵੀਂ ਛੱਡੀ"
    return _like(out, y).astype(np.float32), rep


def read(path, sr=None):
    """ਕੋਈ ਵੀ ਆਵਾਜ਼/ਵੀਡੀਓ → (y (n, ch) float32, sr). ffmpeg ਪਹਿਲਾਂ."""
    import shutil
    import subprocess
    ff = shutil.which("ffmpeg")
    if ff:
        sr_ = sr or _probe_sr(path) or 44100
        r = subprocess.run([ff, "-v", "error", "-i", str(path), "-vn", "-f", "f32le", "-ac", "2", "-ar", str(sr_), "-"],
                           capture_output=True)
        if r.returncode == 0 and r.stdout:
            return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).copy(), sr_
    import soundfile as sf
    y, s = sf.read(str(path), dtype="float32", always_2d=True)
    return y, s


def _probe_sr(path):
    import shutil
    import subprocess
    fp = shutil.which("ffprobe")
    if not fp:
        return None
    r = subprocess.run([fp, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return int(r.stdout.strip().split()[0])
    except Exception:
        return None


def measure_file(path):
    y, sr = read(path)
    return {"lufs": round(lufs(y, sr), 2), "true_peak": round(true_peak_db(y, sr), 2),
            "peak": round(peak_db(y), 2), "duration": round(len(y) / sr, 3), "sr": sr, "channels": y.shape[1]}
