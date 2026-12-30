# -*- coding: utf-8 -*-
"""
spatial.py — 🌌 ਘੇਰੇ ਵਾਲੀ ਆਵਾਜ਼ · optional surround / spatial versions for the final release (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
An OPTIONAL last step for a finished stereo song (studio recording or AI-made music). Nothing here runs
unless it is asked for, and the normal stereo master is never touched.

  make(song, kinds=("wide", "51", "binaural"), amount=0.5, voice=None)  →  files + measurements

    "wide"      wider stereo that folds back to mono exactly as before
                (only the side signal changes: bass side kept narrow, side above 200 Hz lifted, and for
                narrow / mono sources a decorrelated copy of the music is added to the side only)
    "51"        5.1 surround: L R C LFE Ls Rs, 48 kHz — a 24-bit WAV, an .ac3 and an .m4a (AAC)
                (centre = the voice stem when there is one, else the middle band of the centre;
                surrounds = decorrelated, delayed, softened side signal; folding the six channels back
                to stereo gives the original song plus a little of the surrounds)
    "binaural"  a version for HEADPHONES: the centre (voice, bass) goes to both ears untouched; the
                left–right part comes from two virtual loudspeakers and the surrounds from behind
                (spherical-head model: Woodworth arrival-time difference + Brown–Duda head shadow)

Honest limits — ਸੱਚ:
  • This is NOT Dolby Atmos or DTS:X. Those are licensed object formats; no free tool can write them.
    The .ac3 file is the plain 5.1 AC-3 stream that home-theatre receivers, TVs and VLC play.
  • It is an UPMIX: a stereo song has no real rear information, so the surrounds carry ambience taken
    from the song itself, not new sound.
  • The headphone version uses one general head shape with no outer ear, so "behind" and "in front"
    are not clearly different; what you get is width and a sound slightly outside the head.
  • Every output is brought to the loudness of the source, so A/B listening is fair, and peaks stay
    at or under −1 dBTP by turning the whole file down (no limiter is used).

No AI, no internet. Needs numpy, scipy, soundfile and ffmpeg.
CLI:  python3 engines/media/spatial.py song.wav [wide,51,binaural] [amount 0–1]
"""
# ── ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ ਲੱਭੋ ਤਾਂ ਜੋ ਇਹ ਫਾਈਲ ਕਿਤੋਂ ਵੀ ਸਿੱਧੀ ਚੱਲੇ (2026-10 ਢਾਂਚਾ, amrit_paths.py ਵੇਖੋ) ──
import os as _amrit_os, sys as _amrit_sys
_amrit_root = _amrit_os.path.dirname(_amrit_os.path.abspath(__file__))
while not _amrit_os.path.exists(_amrit_os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != _amrit_os.path.dirname(_amrit_root):
    _amrit_root = _amrit_os.path.dirname(_amrit_root)
if _amrit_root not in _amrit_sys.path:
    _amrit_sys.path.insert(0, _amrit_root)
import amrit_paths  # noqa: E402,F401
# ─────────────────────────────────────────────────────────────────────────────────────────
import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(amrit_paths.ROOT)
LIB = ROOT / "share_packs"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
SR = 48000
PEAK_DB = -1.0                                   # ਕੋਈ ਵੀ ਫਾਈਲ ਇਸ ਤੋਂ ਉੱਪਰ ਨਹੀਂ ਜਾਂਦੀ (dBTP)
HEAD_R, SOUND_C = 0.0875, 343.0                  # ਸਿਰ ਦਾ ਅੱਧ-ਵਿਆਸ (m), ਆਵਾਜ਼ ਦੀ ਰਫ਼ਤਾਰ (m/s)
SPEAKERS = {"L": -30.0, "R": 30.0, "C": 0.0, "Ls": -110.0, "Rs": 110.0}     # ITU-R BS.775 ਕੋਣ
ORDER = ("L", "R", "C", "LFE", "Ls", "Rs")       # WAV / ffmpeg 5.1 ਦੀ ਤਰਤੀਬ

KINDS = {
    "wide": {"pa": "↔️ ਚੌੜੀ stereo", "en": "Wider stereo",
             "note_pa": "ਹਰ ਥਾਂ ਚੱਲਦੀ ਹੈ (ਫ਼ੋਨ, ਗੱਡੀ, YouTube, Spotify). Mono ਵਿੱਚ ਬਿਲਕੁਲ ਪਹਿਲਾਂ ਵਰਗੀ ਰਹਿੰਦੀ ਹੈ.",
             "note_en": "Plays everywhere. Folds back to mono exactly like the original."},
    "51": {"pa": "🔊 5.1 surround", "en": "5.1 surround",
           "note_pa": "Home theatre / soundbar ਲਈ: .ac3 (receiver, TV, VLC), .m4a (Apple, YouTube), .wav (ਸੰਪਾਦਨ ਲਈ).",
           "note_en": "For home theatre / soundbars: .ac3 (receivers, TVs, VLC), .m4a (Apple, YouTube), .wav (editing)."},
    "binaural": {"pa": "🎧 Headphones ਲਈ 3D", "en": "Headphone 3D (binaural)",
                 "note_pa": "ਸਿਰਫ਼ headphones ਉੱਤੇ ਸੁਣੋ — speakers ਉੱਤੇ ਇਹ ਅਜੀਬ ਲੱਗ ਸਕਦੀ ਹੈ.",
                 "note_en": "Headphones only — on loudspeakers it can sound odd."},
}
DEFAULT_KINDS = ("wide", "51", "binaural")


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _slug(s):
    s = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", str(s)).strip()
    return re.sub(r"\s+", "_", s)[:60] or "track"


def _run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{Path(str(cmd[0])).name}: " + (r.stderr or r.stdout).strip()[-600:])
    return r


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਪੜ੍ਹਨਾ, ਮਾਪ
# ═════════════════════════════════════════════════════════════════════════════
def load(path, sr=SR):
    """ਕੋਈ ਵੀ ਆਵਾਜ਼ / ਵੀਡੀਓ → (n, 2) float32 @ 48 kHz."""
    r = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf-8", "ignore")[-300:])
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def _rms(x):
    x = np.asarray(x)
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) if x.size else 0.0


def _db(v):
    return 20 * math.log10(v) if v > 0 else float("-inf")


def correlation(y):
    """L ਅਤੇ R ਦਾ ਮੇਲ: +1 = mono, 0 = ਬਹੁਤ ਚੌੜੀ, ਮਨਫ਼ੀ = mono ਵਿੱਚ ਆਵਾਜ਼ ਕੱਟੇਗੀ."""
    l, r = np.asarray(y[:, 0], np.float64), np.asarray(y[:, 1], np.float64)
    d = math.sqrt(float(np.dot(l, l)) * float(np.dot(r, r)))
    return float(np.dot(l, r) / d) if d > 0 else 1.0


def width(y):
    """side / mid (rms). 0 = mono; ਆਮ ਗੀਤ 0.2–0.5."""
    m, s = _rms(y[:, 0] + y[:, 1]), _rms(y[:, 0] - y[:, 1])
    return s / m if m > 0 else 0.0


def mono_change_db(out, src):
    """mono ਵਿੱਚ (L+R) ਕਿੰਨਾ ਬਦਲਿਆ: ਬਚੇ ਫ਼ਰਕ ਦਾ ਪੱਧਰ, ਅਸਲ mono ਦੇ ਮੁਕਾਬਲੇ (dB). −inf = ਬਿਲਕੁਲ ਉਹੀ."""
    n = min(len(out), len(src))
    a = (out[:n, 0] + out[:n, 1]).astype(np.float64)
    b = (src[:n, 0] + src[:n, 1]).astype(np.float64)
    den = float(np.dot(b, b))
    if den <= 0:
        return float("-inf")
    g = float(np.dot(a, b)) / den                 # loudness ਮਿਲਾਉਣ ਵਾਲੀ gain ਕੱਢ ਕੇ ਫ਼ਰਕ ਮਾਪੋ
    return _db(_rms(a - g * b) / max(_rms(g * b), 1e-12))


def true_peak_db(x, sr=SR, block=1 << 18):
    """True peak (4× oversampling), ਟੁਕੜਿਆਂ ਵਿੱਚ — ਲੰਬੇ 6-channel ਗੀਤ ਲਈ ਵੀ ਥੋੜ੍ਹੀ memory."""
    from scipy.signal import resample_poly
    x = np.asarray(x)
    if x.ndim == 1:
        x = x[:, None]
    pk = 0.0
    for c in range(x.shape[1]):
        col = x[:, c]
        if not col.size or float(np.max(np.abs(col))) <= pk * 0.5:
            continue                              # ਇਹ channel ਬਹੁਤ ਨੀਵਾਂ ਹੈ, ਇਸ ਦੀ peak ਵੱਡੀ ਨਹੀਂ ਹੋ ਸਕਦੀ
        for i in range(0, len(col), block):
            seg = col[max(0, i - 64):i + block + 64]
            pk = max(pk, float(np.max(np.abs(resample_poly(seg, 4, 1)))))
    return _db(pk)


def lufs(y, sr=SR):
    import loudness
    return loudness.lufs(y, sr)


# ═════════════════════════════════════════════════════════════════════════════
#  2. ਔਜ਼ਾਰ: crossover, decorrelator, ਦੇਰੀ
# ═════════════════════════════════════════════════════════════════════════════
def _low(x, fc, sr=SR, order=2):
    """Zero-phase low-pass. x − _low(x) ਉਸੇ ਥਾਂ ਦਾ high-pass ਹੈ, ਅਤੇ ਦੋਵੇਂ ਜੋੜ ਕੇ ਬਿਲਕੁਲ x ਬਣਦੇ ਹਨ."""
    from scipy.signal import butter, sosfiltfilt
    sos = butter(order, fc / (sr / 2), btype="low", output="sos")
    return sosfiltfilt(sos, np.asarray(x, np.float64), axis=0)


def velvet(seed, length_ms=30.0, pulses=30, decay_db=24.0, sr=SR):
    """Velvet-noise decorrelator: ਥੋੜ੍ਹੇ ਜਿਹੇ ±1 pulses, ਅੱਗੇ ਵੱਲ ਨੀਵੇਂ ਹੁੰਦੇ — ਆਵਾਜ਼ ਦਾ ਰੰਗ ਲਗਭਗ ਨਹੀਂ ਬਦਲਦਾ,
    ਪਰ ਨਤੀਜਾ ਅਸਲ ਨਾਲ ਮੇਲ ਨਹੀਂ ਖਾਂਦਾ (ਕੰਨ ਨੂੰ ਵੱਖਰੀ ਥਾਂ ਤੋਂ ਆਉਂਦਾ ਲੱਗਦਾ ਹੈ). → (ਦੇਰੀਆਂ, gains), energy = 1."""
    rng = np.random.RandomState(seed)
    n = int(length_ms * sr / 1000.0)
    grid = n / float(pulses)
    d = np.array([int(k * grid + rng.rand() * (grid - 1)) for k in range(pulses)])
    g = rng.choice([-1.0, 1.0], pulses) * 10 ** (-decay_db * d / float(n) / 20.0)
    d[0], g[0] = 0, abs(g[0])
    return d, g / math.sqrt(float(np.sum(g * g)))


def _sparse(x, taps):
    d, g = taps
    out = np.zeros(len(x), np.float64)
    for k, gk in zip(d, g):
        k = int(k)
        if k == 0:
            out += gk * x
        elif k < len(x):
            out[k:] += gk * x[:-k]
    return out


def _delay(x, n):
    if n <= 0:
        return x
    out = np.zeros_like(x)
    out[n:] = x[:-n]
    return out


def _fit(x, n):
    x = np.asarray(x)
    if len(x) >= n:
        return x[:n]
    pad = [(0, n - len(x))] + [(0, 0)] * (x.ndim - 1)
    return np.pad(x, pad)


def _voice_mid(voice, y):
    """Voice stem ਦਾ mid, ਜੇ ਉਹ ਸੱਚੀਂ ਇਸੇ ਗੀਤ ਦਾ ਹੈ (ਲੰਬਾਈ ਅਤੇ ਮੇਲ ਪਰਖ ਕੇ). ਨਹੀਂ ਤਾਂ None."""
    if voice is None:
        return None
    v = np.asarray(voice)
    if v.ndim == 2:
        v = v.mean(1)
    if abs(len(v) - len(y)) > 0.5 * SR or not len(v):
        return None
    v = _fit(v, len(y)).astype(np.float64)
    m = (y[:, 0] + y[:, 1]).astype(np.float64) * 0.5
    den = math.sqrt(float(np.dot(v, v)) * float(np.dot(m, m)))
    if den <= 0 or float(np.dot(v, m)) / den < 0.3:
        return None
    # ਗੀਤ ਵਿੱਚ ਆਵਾਜ਼ ਜਿਸ ਪੱਧਰ ਉੱਤੇ ਹੈ ਉਸੇ ਉੱਤੇ ਲਿਆਓ (stem ਵੱਖਰੀ gain ਨਾਲ ਸਾਂਭਿਆ ਹੋ ਸਕਦਾ ਹੈ)
    g = float(np.dot(v, m)) / float(np.dot(v, v))
    return v * min(max(g, 0.0), 2.0)


# ═════════════════════════════════════════════════════════════════════════════
#  3. ਚੌੜੀ stereo
# ═════════════════════════════════════════════════════════════════════════════
def wide(y, amount=0.5, voice=None, sr=SR):
    """ਚੌੜੀ stereo. ਸਿਰਫ਼ side (L−R) ਬਦਲਦਾ ਹੈ, ਇਸ ਲਈ L+R (mono) ਬਿਲਕੁਲ ਉਹੀ ਰਹਿੰਦਾ ਹੈ.
    amount 0 = ਕੋਈ ਬਦਲਾਅ ਨਹੀਂ, 1 = ਸਭ ਤੋਂ ਚੌੜੀ. voice ਦਿੱਤੀ ਹੋਵੇ ਤਾਂ ਆਵਾਜ਼ ਵਿਚਕਾਰ ਹੀ ਟਿਕੀ ਰਹਿੰਦੀ ਹੈ."""
    a = float(min(max(amount, 0.0), 1.0))
    y = np.asarray(y, np.float32)
    m = (y[:, 0] + y[:, 1]).astype(np.float64) * 0.5
    s = (y[:, 0] - y[:, 1]).astype(np.float64) * 0.5
    if a <= 0 or _rms(m) <= 0:
        return y.copy()
    s_lo = _low(s, 200.0, sr)
    s_hi = s - s_lo
    out_s = (1.0 - 0.7 * a) * s_lo + (1.0 + a) * s_hi          # bass ਵਿਚਕਾਰ, ਉੱਪਰਲਾ side +6 dB ਤੱਕ
    narrow = min(max(1.0 - (_rms(s_hi) / _rms(m)) / 0.35, 0.0), 1.0)
    if narrow > 0.02:                                           # ਤੰਗ / mono ਸਰੋਤ: ਸੰਗੀਤ ਦੀ decorrelated ਨਕਲ side ਵਿੱਚ
        amb = m - _low(m, 300.0, sr)
        vm = _voice_mid(voice, y)
        if vm is not None:
            amb = amb - (vm - _low(vm, 300.0, sr))
        out_s += a * 0.9 * narrow * _sparse(amb, velvet(11, sr=sr))
    cap = 0.6 * _rms(m)                                         # side ਕਦੇ mid ਤੋਂ ਉੱਪਰ ਨਹੀਂ → ਮੇਲ ਮਨਫ਼ੀ ਨਹੀਂ ਹੁੰਦਾ
    if _rms(out_s) > cap:
        out_s *= cap / _rms(out_s)
    return np.stack([m + out_s, m - out_s], 1).astype(np.float32)


# ═════════════════════════════════════════════════════════════════════════════
#  4. 5.1 upmix
# ═════════════════════════════════════════════════════════════════════════════
def upmix_51(y, amount=0.5, voice=None, sr=SR):
    """Stereo → (n, 6): L R C LFE Ls Rs.

    L' = L − α·Mc,  R' = R − α·Mc,  C = √2·α·Mc      → L' + 0.707·C = L ਬਿਲਕੁਲ (stereo ਵਿੱਚ ਵਾਪਸ ਉਹੀ)
    Ls = β·D1(side),  Rs = −β·D2(side)                → mono ਵਿੱਚ ਲਗਭਗ ਕੱਟ ਜਾਂਦੇ ਹਨ; 12 ms ਦੇਰੀ, 100 Hz–7 kHz
    LFE = 0.1·low-pass(mid, 120 Hz)                   → ਹਲਕਾ; ਗੀਤ ਦੀ ਅਸਲ bass L/R ਵਿੱਚ ਹੀ ਰਹਿੰਦੀ ਹੈ
    Mc = voice stem (ਹੋਵੇ ਤਾਂ), ਨਹੀਂ ਤਾਂ mid ਦਾ 150 Hz–6 kHz ਹਿੱਸਾ."""
    a = float(min(max(amount, 0.0), 1.0))
    y = np.asarray(y, np.float32)
    n = len(y)
    m = (y[:, 0] + y[:, 1]).astype(np.float64) * 0.5
    s = (y[:, 0] - y[:, 1]).astype(np.float64) * 0.5
    vm = _voice_mid(voice, y)
    if vm is not None:
        mc, alpha = vm, 0.7
    else:
        mc, alpha = _low(m, 6000.0, sr) - _low(m, 150.0, sr), 0.5
    out = np.zeros((n, 6), np.float32)
    out[:, 0] = y[:, 0] - alpha * mc
    out[:, 1] = y[:, 1] - alpha * mc
    out[:, 2] = math.sqrt(2.0) * alpha * mc
    out[:, 3] = 0.1 * _low(m, 120.0, sr, order=4)
    # surrounds
    sx = _low(s, 7000.0, sr) - _low(s, 100.0, sr)
    beta = 0.35 + 0.5 * a
    ls = _sparse(sx, velvet(21, sr=sr))
    rs = -_sparse(sx, velvet(22, sr=sr))
    narrow = min(max(1.0 - (_rms(sx) / max(_rms(m), 1e-12)) / 0.3, 0.0), 1.0)
    if narrow > 0.02:                                           # ਤੰਗ / mono ਸਰੋਤ: ਸੰਗੀਤ ਦਾ ਮਾਹੌਲ ਪਿੱਛੇ
        amb = _low(m, 7000.0, sr) - _low(m, 200.0, sr) - (0.0 if vm is None else
                                                          _low(vm, 7000.0, sr) - _low(vm, 200.0, sr))
        ls += 0.5 * narrow * _sparse(amb, velvet(23, 40.0, sr=sr))
        rs += 0.5 * narrow * _sparse(amb, velvet(24, 40.0, sr=sr))
    d = int(0.012 * sr)
    out[:, 4] = _delay(beta * ls, d)
    out[:, 5] = _delay(beta * rs, d)
    return out


def downmix(ch6):
    """5.1 → stereo (ITU-R BS.775: C ਅਤੇ surrounds −3 dB, LFE ਨਹੀਂ). TV / ਫ਼ੋਨ ਇਹੀ ਕਰਦੇ ਹਨ."""
    k = math.sqrt(0.5)
    lo = ch6[:, 0] + k * ch6[:, 2] + k * ch6[:, 4]
    ro = ch6[:, 1] + k * ch6[:, 2] + k * ch6[:, 5]
    return np.stack([lo, ro], 1).astype(np.float32)


# ═════════════════════════════════════════════════════════════════════════════
#  5. Headphones ਲਈ binaural (ਗੋਲ ਸਿਰ ਦਾ model)
# ═════════════════════════════════════════════════════════════════════════════
def _shadow_alpha(theta_deg):
    """Brown–Duda (1998): ਕੰਨ ਦੀ ਸੇਧ ਤੋਂ θ ਕੋਣ ਉੱਤੇ ਉੱਚੀਆਂ ਸੁਰਾਂ ਦੀ gain (ਨੇੜਲਾ ਕੰਨ 2.0, ਓਹਲੇ ਵਾਲਾ 0.1)."""
    return 1.05 + 0.95 * math.cos(math.radians(theta_deg) * 180.0 / 150.0)


def _arrival_s(theta_deg):
    """ਆਵਾਜ਼ ਕੰਨ ਤੱਕ ਕਿੰਨੀ ਦੇਰ ਬਾਅਦ ਪਹੁੰਚਦੀ ਹੈ (ਸਿਰ ਦੇ ਕੇਂਦਰ ਦੇ ਮੁਕਾਬਲੇ) — Woodworth."""
    t = math.radians(abs(theta_deg))
    return (-math.cos(t) if t < math.pi / 2 else t - math.pi / 2) * HEAD_R / SOUND_C


def head_filter(az_deg, ear, sr=SR):
    """ਇੱਕ speaker (az: ਖੱਬੇ ਮਨਫ਼ੀ, ਸੱਜੇ ਜਮ੍ਹਾਂ) → ਇੱਕ ਕੰਨ: (b, a, ਦੇਰੀ samples).
    ਸਾਹਮਣੇ ਵਾਲੀ ਆਵਾਜ਼ (0°) ਲਈ filter ਬਿਲਕੁਲ ਸਪਾਟ ਰੱਖਿਆ ਹੈ ਤਾਂ ਜੋ ਆਵਾਜ਼ ਦਾ ਰੰਗ ਨਾ ਬਦਲੇ."""
    ear_az = -90.0 if ear == "L" else 90.0
    th = abs((az_deg - ear_az + 180.0) % 360.0 - 180.0)
    al, front = _shadow_alpha(th), _shadow_alpha(90.0)
    beta, k = 2.0 * SOUND_C / HEAD_R, 2.0 * sr
    # H(s) = (β + α·s) / (β + α_front·s)   — bilinear transform
    a0 = beta + front * k
    b = [(beta + al * k) / a0, (beta - al * k) / a0]
    a = [1.0, (beta - front * k) / a0]
    delay = int(round((_arrival_s(th) + HEAD_R / SOUND_C) * sr))
    return b, a, delay


def binaural(y, ch6=None, amount=0.5, room=0.1, sr=SR):
    """Stereo (+ 5.1 ਦੇ surrounds) → headphones stereo.

    mid (ਜੋ ਵਿਚਕਾਰ ਹੈ: ਆਵਾਜ਼, bass) ਸਿੱਧਾ ਦੋਵੇਂ ਕੰਨਾਂ ਵਿੱਚ ਜਾਂਦਾ ਹੈ — ਉਸ ਦਾ ਰੰਗ ਬਿਲਕੁਲ ਨਹੀਂ ਬਦਲਦਾ.
    side (ਜੋ ਖੱਬੇ-ਸੱਜੇ ਹੈ) ਦੋ ਖ਼ਿਆਲੀ speakers (±30°…±60°, amount ਮੁਤਾਬਕ) ਤੋਂ ਆਉਂਦਾ ਹੈ: ਨੇੜਲੇ ਕੰਨ ਤੱਕ ਪਹਿਲਾਂ ਅਤੇ
    ਤਿੱਖਾ, ਦੂਜੇ ਕੰਨ ਤੱਕ ਦੇਰ ਨਾਲ ਅਤੇ ਸਿਰ ਦੇ ਓਹਲੇ ਕਰਕੇ ਮੱਧਮ. surrounds ±110° ਤੋਂ, ਅਤੇ ਥੋੜ੍ਹੀ ਜਿਹੀ ਕਮਰੇ ਦੀ ਗੂੰਜ
    (room; 0 = ਨਹੀਂ) ਤਾਂ ਜੋ ਆਵਾਜ਼ ਸਿਰ ਦੇ ਅੰਦਰ ਨਾ ਅਟਕੇ.
    (ਇਹ ਉਹੀ ਹੈ ਜੋ ਦੋ speakers ਸਾਹਮਣੇ ਰੱਖ ਕੇ ਸੁਣਨ ਉੱਤੇ ਹੁੰਦਾ ਹੈ, ਪਰ ਵਿਚਕਾਰਲੀ ਆਵਾਜ਼ ਦੀ comb-filter ਖ਼ਰਾਬੀ ਤੋਂ ਬਿਨਾਂ.)"""
    from scipy.signal import lfilter
    a = float(min(max(amount, 0.0), 1.0))
    y = np.asarray(y, np.float32)
    n = len(y)
    m = (y[:, 0] + y[:, 1]).astype(np.float64) * 0.5
    s = (y[:, 0] - y[:, 1]).astype(np.float64) * 0.5
    if ch6 is None:
        ch6 = upmix_51(y, amount, None, sr)
    az = 30.0 + 30.0 * a
    bn, an, dn = head_filter(-az, "L", sr)                      # ਖੱਬਾ speaker → ਖੱਬਾ ਕੰਨ (ਨੇੜਲਾ)
    bf, af, df = head_filter(az, "L", sr)                       # ਸੱਜਾ speaker → ਖੱਬਾ ਕੰਨ (ਓਹਲੇ ਵਾਲਾ)
    lead = min(dn, df)
    side = _delay(lfilter(bn, an, s), dn - lead) - _delay(lfilter(bf, af, s), df - lead)
    ears = {"L": m + side, "R": m - side}                       # side ਉਲਟਾ-ਸਿੱਧਾ ਹੈ → L+R ਵਿੱਚ mid ਜਿਉਂ ਦਾ ਤਿਉਂ
    for name in ("Ls", "Rs"):
        x = ch6[:, ORDER.index(name)].astype(np.float64) * 1.4
        if not np.any(x):
            continue
        for ear in ("L", "R"):
            b, c, d = head_filter(SPEAKERS[name], ear, sr)
            ears[ear] += _delay(lfilter(b, c, x), d)
    if room > 0:
        bed = m - (ch6[:, 2].astype(np.float64) * math.sqrt(0.5))   # ਵਿਚਕਾਰਲੀ ਆਵਾਜ਼ ਕੱਢ ਕੇ ਬਾਕੀ ਸੰਗੀਤ
        bed = _low(bed, 6000.0, sr) - _low(bed, 250.0, sr)
        for i, ear in enumerate(("L", "R")):
            ears[ear] += room * _delay(_sparse(bed, velvet(31 + i, 60.0, 40, 30.0, sr)), int(0.008 * sr))
    return np.stack([ears["L"], ears["R"]], 1).astype(np.float32)


# ═════════════════════════════════════════════════════════════════════════════
#  6. loudness / peak, ਫਾਈਲਾਂ
# ═════════════════════════════════════════════════════════════════════════════
def finish(x, target_lufs, ref=None, sr=SR):
    """ਸਰੋਤ ਦੀ loudness ਉੱਤੇ ਲਿਆਓ (ref = ਜਿਸ stereo ਰੂਪ ਦੀ loudness ਮਾਪਣੀ ਹੈ; ਮੂਲ ਰੂਪ ਵਿੱਚ x ਆਪ),
    ਫਿਰ ਜੇ peak −1 dBTP ਤੋਂ ਉੱਪਰ ਹੋਵੇ ਤਾਂ ਸਾਰੀ ਫਾਈਲ ਨੀਵੀਂ ਕਰੋ. → (x, gain dB, peak dBTP)."""
    now = lufs(x if ref is None else ref, sr)
    g = 10 ** ((target_lufs - now) / 20.0) if math.isfinite(now) and math.isfinite(target_lufs) else 1.0
    g = min(max(g, 0.25), 4.0)
    x = x * np.float32(g)
    pk = true_peak_db(x, sr)
    if pk > PEAK_DB:
        cut = 10 ** ((PEAK_DB - pk) / 20.0)
        x, g, pk = x * np.float32(cut), g * cut, PEAK_DB
    return x.astype(np.float32), round(_db(g), 2), round(pk, 2)


def _save_wav(path, x, sr=SR):
    import soundfile as sf
    sf.write(str(path), np.asarray(x, np.float32), sr, subtype="PCM_24")
    return str(path)


def _save_51(base, ch6, sr=SR):
    """6 channels → base.wav (24-bit), base.ac3 (448 kb/s), base.m4a (AAC 384 kb/s). ffmpeg ਨਾਲ, layout ਸਮੇਤ."""
    raw = Path(str(base) + ".f32")
    np.asarray(ch6, "<f4").tofile(str(raw))
    files = []
    try:
        src = ["-f", "f32le", "-ar", sr, "-ac", 6, "-i", raw]
        wav = str(base) + ".wav"
        _run([FFMPEG, "-y", "-v", "error"] + src + ["-af", "channelmap=channel_layout=5.1", "-c:a", "pcm_s24le", wav])
        files.append(wav)
        for ext, args in ((".ac3", ["-af", "channelmap=channel_layout=5.1(side)", "-c:a", "ac3", "-b:a", "448k"]),
                          (".m4a", ["-af", "channelmap=channel_layout=5.1", "-c:a", "aac", "-b:a", "384k"])):
            try:
                _run([FFMPEG, "-y", "-v", "error"] + src + args + [str(base) + ext])
                files.append(str(base) + ext)
            except Exception:
                pass                                            # ਇਹ ffmpeg ਉਹ encoder ਨਹੀਂ ਰੱਖਦਾ — WAV ਤਾਂ ਬਣ ਹੀ ਗਈ
    finally:
        try:
            raw.unlink()
        except OSError:
            pass
    return files


def probe_channels(path):
    r = _run([FFPROBE, "-v", "error", "-select_streams", "a:0", "-show_entries",
              "stream=codec_name,channels,channel_layout,sample_rate", "-of", "json", path])
    s = (json.loads(r.stdout).get("streams") or [{}])[0]
    return {"codec": s.get("codec_name"), "ch": s.get("channels"), "layout": s.get("channel_layout"),
            "sr": int(s.get("sample_rate", 0) or 0)}


def find_voice(src):
    """🩹 Voice Rescue ਦੇ ਫੋਲਡਰ ਵਿੱਚ ਪਏ ਗੀਤ ਲਈ ਨਾਲ ਪਈ ਆਵਾਜ਼ ਦੀ stem ਆਪੇ ਲੱਭੋ."""
    d = Path(src).parent
    for name in ("voice_master.wav", "voice_clean.wav", "voice_raw.wav", "vocals.wav"):
        p = d / name
        if p.exists() and p.resolve() != Path(src).resolve():
            return str(p)
    return None


# ═════════════════════════════════════════════════════════════════════════════
#  7. ਸਭ ਕੁਝ ਇਕੱਠਾ
# ═════════════════════════════════════════════════════════════════════════════
def make(src, kinds=DEFAULT_KINDS, amount=0.5, voice="auto", title=None, out_dir=None, progress=None, lib=None):
    """ਇੱਕ ਤਿਆਰ ਗੀਤ ਤੋਂ ਚੁਣੇ ਹੋਏ ਘੇਰੇ ਵਾਲੇ ਰੂਪ ਬਣਾਓ. ਅਸਲ ਫਾਈਲ ਨੂੰ ਹੱਥ ਨਹੀਂ ਲੱਗਦਾ.
    → {"dir", "files": {kind: [paths]}, "checks": {kind: ਮਾਪ}, "source": ਮਾਪ, "notes", "readme", "seconds"}"""
    t0 = time.time()
    kinds = [k for k in kinds if k in KINDS]
    if not kinds:
        raise ValueError("ਕੋਈ ਰੂਪ ਨਹੀਂ ਚੁਣਿਆ · choose at least one kind")
    src = str(src)
    title = title or Path(src).stem
    lib = Path(lib) if lib else LIB
    out = Path(out_dir) if out_dir else lib / f"{time.strftime('%Y%m%d-%H%M%S')}_{_slug(title)}_surround"
    out.mkdir(parents=True, exist_ok=True)
    base = out / _slug(title)

    _say(progress, 3, "🎵 ਗੀਤ ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ · reading the song")
    y = load(src)
    if len(y) < SR:
        raise ValueError("ਆਵਾਜ਼ ਬਹੁਤ ਛੋਟੀ ਹੈ (1 ਸਕਿੰਟ ਤੋਂ ਘੱਟ) · the audio is too short")
    target = lufs(y)
    notes = []
    v = None
    vpath = find_voice(src) if voice == "auto" else voice
    if vpath:
        try:
            v = load(vpath)
            if _voice_mid(v, y) is None:
                v = None
                notes.append("voice stem ਇਸ ਗੀਤ ਨਾਲ ਮੇਲ ਨਹੀਂ ਖਾਂਦੀ — ਨਹੀਂ ਵਰਤੀ · the voice stem did not match, not used")
            else:
                notes.append(f"ਆਵਾਜ਼ ਦੀ stem ਵਰਤੀ: {Path(vpath).name} · centre taken from the voice stem")
        except Exception:
            v = None
    info = {"dir": str(out), "title": title, "src": src, "amount": float(amount), "files": {}, "checks": {},
            "source": {"lufs": round(target, 2), "peak_db": round(true_peak_db(y), 2),
                       "correlation": round(correlation(y), 3), "width": round(width(y), 3),
                       "seconds": round(len(y) / SR, 1)},
            "notes": notes, "voice": vpath if v is not None else None}
    if info["source"]["width"] < 0.03:
        notes.append("ਸਰੋਤ ਲਗਭਗ mono ਹੈ: ਚੌੜਾਈ ਸੰਗੀਤ ਦੀ decorrelated ਨਕਲ ਤੋਂ ਬਣੀ ਹੈ · the source is almost mono: "
                     "the width is made from a decorrelated copy of the music")

    ch6 = None
    step = 80.0 / len(kinds)
    for i, k in enumerate(kinds):
        _say(progress, 8 + i * step, f"{KINDS[k]['pa']} · {KINDS[k]['en']}")
        if k == "wide":
            w, g, pk = finish(wide(y, amount, v), target)
            info["files"][k] = [_save_wav(str(base) + "_wide.wav", w)]
            info["checks"][k] = {"lufs": round(lufs(w), 2), "peak_db": pk, "gain_db": g,
                                 "correlation": round(correlation(w), 3), "width": round(width(w), 3),
                                 "mono_change_db": round(max(mono_change_db(w, y), -120.0), 1)}
            continue
        if ch6 is None:
            ch6 = upmix_51(y, amount, v)
        if k == "51":
            x, g, pk = finish(ch6, target, ref=downmix(ch6))
            fold = downmix(x)
            info["files"][k] = _save_51(str(base) + "_5.1", x)
            lv = [round(_db(_rms(x[:, c])), 1) for c in range(6)]
            info["checks"][k] = {"lufs_downmix": round(lufs(fold), 2), "peak_db": pk, "gain_db": g,
                                 "downmix_change_db": round(max(_db(_rms(fold[:len(y)] - y * 10 ** (g / 20.0)) /
                                                                    max(_rms(y) * 10 ** (g / 20.0), 1e-12)), -120.0), 1),
                                 "channel_db": dict(zip(ORDER, lv)),
                                 "formats": [probe_channels(p) for p in info["files"][k]]}
        elif k == "binaural":
            b, g, pk = finish(binaural(y, ch6, amount), target)
            info["files"][k] = [_save_wav(str(base) + "_headphones.wav", b)]
            info["checks"][k] = {"lufs": round(lufs(b), 2), "peak_db": pk, "gain_db": g,
                                 "correlation": round(correlation(b), 3), "width": round(width(b), 3),
                                 "mono_change_db": round(max(mono_change_db(b, y), -120.0), 1)}
    info["seconds"] = round(time.time() - t0, 1)
    info["readme"] = _write_readme(out / "ਪੜ੍ਹੋ_README.txt", info)
    (out / "surround.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    _say(progress, 100, "✅ ਤਿਆਰ · done")
    return info


def report_lines(info):
    s, out = info["source"], []
    out.append(f"ਅਸਲ · source: {s['lufs']} LUFS · peak {s['peak_db']} dBTP · ਮੇਲ/correlation {s['correlation']} · "
               f"ਚੌੜਾਈ/width {s['width']}")
    c = info["checks"].get("wide")
    if c:
        mono = "ਬਿਲਕੁਲ ਉਹੀ · identical" if c["mono_change_db"] <= -60 else f"{c['mono_change_db']} dB"
        out.append(f"↔️ wide: {c['lufs']} LUFS · peak {c['peak_db']} · ਮੇਲ {c['correlation']} · ਚੌੜਾਈ {c['width']} · "
                   f"mono ਵਿੱਚ ਫ਼ਰਕ: {mono}")
    c = info["checks"].get("51")
    if c:
        ch = " ".join(f"{k} {v}" for k, v in c["channel_db"].items())
        out.append(f"🔊 5.1: stereo ਵਿੱਚ ਮੋੜ ਕੇ {c['lufs_downmix']} LUFS · peak {c['peak_db']} · "
                   f"ਅਸਲ ਤੋਂ ਫ਼ਰਕ {c['downmix_change_db']} dB · channels (dB rms): {ch}")
    c = info["checks"].get("binaural")
    if c:
        out.append(f"🎧 headphones: {c['lufs']} LUFS · peak {c['peak_db']} · ਮੇਲ {c['correlation']} · ਚੌੜਾਈ {c['width']}")
    return out


def _write_readme(path, info):
    L = [f"🌌 ਘੇਰੇ ਵਾਲੀ ਆਵਾਜ਼ · Surround / spatial versions — {info['title']}", "=" * 72, "",
         "ਇਹ ਵਿਕਲਪਿਕ ਰੂਪ ਹਨ. ਤੁਹਾਡੀ ਅਸਲ stereo master ਨਹੀਂ ਬਦਲੀ. ਸੁਣ ਕੇ ਵੇਖੋ — ਚੰਗਾ ਲੱਗੇ ਤਾਂ ਹੀ ਵਰਤੋ.",
         "These are optional versions. Your stereo master was not changed. Listen first; use them only if you like them.",
         "", "ਫਾਈਲਾਂ · Files", "-" * 72]
    for k, ps in info["files"].items():
        L.append(f"{KINDS[k]['pa']} · {KINDS[k]['en']}")
        for p in ps:
            L.append(f"    {Path(p).name}")
        L += [f"    {KINDS[k]['note_pa']}", f"    {KINDS[k]['note_en']}", ""]
    L += ["ਮਾਪ · Measured", "-" * 72] + report_lines(info) + [""]
    if info["notes"]:
        L += ["ਨੋਟ · Notes", "-" * 72] + [f"• {n}" for n in info["notes"]] + [""]
    L += ["ਸੱਚ · What this is and is not", "-" * 72,
          "• ਇਹ Dolby Atmos ਜਾਂ DTS:X ਨਹੀਂ ਹੈ — ਉਹ licence ਵਾਲੇ format ਹਨ. .ac3 ਸਾਦੀ 5.1 AC-3 ਫਾਈਲ ਹੈ ਜੋ home-theatre",
          "  receiver, TV ਅਤੇ VLC ਚਲਾ ਲੈਂਦੇ ਹਨ.",
          "  This is not Dolby Atmos or DTS:X (licensed formats). The .ac3 file is a plain 5.1 AC-3 stream that",
          "  home-theatre receivers, TVs and VLC play.",
          "• ਇਹ upmix ਹੈ: stereo ਗੀਤ ਵਿੱਚ ਪਿੱਛੇ ਦੀ ਅਸਲ ਆਵਾਜ਼ ਨਹੀਂ ਹੁੰਦੀ; ਪਿਛਲੇ speakers ਵਿੱਚ ਗੀਤ ਦਾ ਆਪਣਾ ਮਾਹੌਲ ਹੈ.",
          "  It is an upmix: the surrounds carry ambience taken from the song itself.",
          "• Headphones ਵਾਲਾ ਰੂਪ ਇੱਕ ਆਮ ਸਿਰ ਦੇ model ਨਾਲ ਬਣਿਆ ਹੈ; ਅੱਗੇ-ਪਿੱਛੇ ਦਾ ਫ਼ਰਕ ਸਾਫ਼ ਨਹੀਂ ਹੁੰਦਾ.",
          "  The headphone version uses one general head model; front and back are not clearly different.",
          "• Spotify / Apple Music ਉੱਤੇ 'Spatial / Atmos' ਨਿਸ਼ਾਨ ਲਈ ਅਸਲ Atmos master ਚਾਹੀਦਾ ਹੈ (distributor ਰਾਹੀਂ) —",
          "  ਇਹ ਫਾਈਲਾਂ ਉਹ ਨਹੀਂ ਹਨ. ਚੌੜੀ stereo ਅਤੇ headphones ਵਾਲੀ ਫਾਈਲ ਆਮ stereo ਵਜੋਂ ਹਰ ਥਾਂ ਚੜ੍ਹ ਜਾਂਦੀ ਹੈ.",
          "  The 'Spatial / Atmos' badge on streaming services needs a real Atmos master; these files are not that.",
          "  The wide and headphone files upload anywhere as normal stereo.", ""]
    Path(path).write_text("\n".join(L), encoding="utf-8")
    return str(path)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    kinds_ = sys.argv[2].split(",") if len(sys.argv) > 2 else DEFAULT_KINDS
    amt = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
    res = make(sys.argv[1], kinds_, amt, progress=lambda p, m: print(f"{p:3d}% {m}"))
    print("\n".join(report_lines(res)))
    for ps_ in res["files"].values():
        for p_ in ps_:
            print("  ", p_)
