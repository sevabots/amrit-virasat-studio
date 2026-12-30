# -*- coding: utf-8 -*-
"""
builtin_fx.py — Studio's own audio effects (numpy + scipy only, no GPL code).          (2026-10-27)
ਆਪਣੇ audio effects — ਸਿਰਫ਼ numpy + scipy (ਕੋਈ GPL library ਨਹੀਂ).

Why: Spotify's `pedalboard` is GPL-3.0. The Studio is licensed under Apache-2.0,
so pedalboard is now an *optional* extra (needed only for hosting VST3/AU plugins). Without it, pro_mixer
uses these effects. They follow pedalboard's call style so the mixer code is the same either way:

    board = Pedalboard([HighpassFilter(80), Compressor(-18, 3.0), Reverb(room_size=0.5)])
    out = board(audio, sample_rate)          # audio: (channels, samples) float32

Effects: Gain, HighpassFilter, LowpassFilter (1st-order, 6 dB/oct like pedalboard), LowShelfFilter,
HighShelfFilter, PeakFilter (RBJ biquads), Compressor, NoiseGate (block envelope), Reverb (generated
room impulse response, FFT convolution), Delay (finite echo series), BrickwallLimiter / Limiter.
Measured in tools/test_builtin_fx.py.
"""
from __future__ import annotations

import math

import numpy as np


def _db(x):
    return 10 ** (x / 20.0)


def _as_cn(a):
    x = np.asarray(a, dtype=np.float64)
    return x[None, :] if x.ndim == 1 else x


class _FX:
    def process(self, x, sr):                  # x: (ch, n) float64
        raise NotImplementedError

    def __call__(self, audio, sample_rate, *a, **k):
        x = _as_cn(audio)
        y = self.process(x, float(sample_rate))
        return y.astype(np.float32)


class Pedalboard(_FX):
    def __init__(self, plugins=None):
        self.plugins = list(plugins or [])

    def append(self, p):
        self.plugins.append(p)

    def process(self, x, sr):
        for p in self.plugins:
            x = p.process(x, sr) if isinstance(p, _FX) else _as_cn(p(x.astype(np.float32), sr))
        return x


class Gain(_FX):
    def __init__(self, gain_db=0.0):
        self.gain_db = float(gain_db)

    def process(self, x, sr):
        return x * _db(self.gain_db)


# ── filters ──────────────────────────────────────────────────────────────────
def _sosfilt(b, a, x):
    from scipy.signal import lfilter
    b = np.asarray(b, float) / a[0]
    a = np.asarray(a, float) / a[0]
    return lfilter(b, a, x, axis=-1)


class HighpassFilter(_FX):
    """1st-order (6 dB/octave), -3 dB at cutoff — like pedalboard.HighpassFilter."""
    def __init__(self, cutoff_frequency_hz=50.0):
        self.fc = float(cutoff_frequency_hz)

    def process(self, x, sr):
        k = math.tan(math.pi * min(self.fc, sr * 0.45) / sr)
        b = [1 / (1 + k), -1 / (1 + k)]
        a = [1.0, (k - 1) / (k + 1)]
        return _sosfilt(b, a, x)


class LowpassFilter(_FX):
    """1st-order (6 dB/octave), -3 dB at cutoff."""
    def __init__(self, cutoff_frequency_hz=50.0):
        self.fc = float(cutoff_frequency_hz)

    def process(self, x, sr):
        k = math.tan(math.pi * min(self.fc, sr * 0.45) / sr)
        b = [k / (1 + k), k / (1 + k)]
        a = [1.0, (k - 1) / (k + 1)]
        return _sosfilt(b, a, x)


def _rbj(kind, f0, sr, gain_db, q):
    A = 10 ** (gain_db / 40.0)
    w0 = 2 * math.pi * min(f0, sr * 0.45) / sr
    cw, sw = math.cos(w0), math.sin(w0)
    al = sw / (2 * q)
    if kind == "peak":
        b = [1 + al * A, -2 * cw, 1 - al * A]
        a = [1 + al / A, -2 * cw, 1 - al / A]
    elif kind == "lowshelf":
        sa = 2 * math.sqrt(A) * al
        b = [A * ((A + 1) - (A - 1) * cw + sa), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - sa)]
        a = [(A + 1) + (A - 1) * cw + sa, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - sa]
    else:                                        # highshelf
        sa = 2 * math.sqrt(A) * al
        b = [A * ((A + 1) + (A - 1) * cw + sa), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sa)]
        a = [(A + 1) - (A - 1) * cw + sa, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sa]
    return b, a


class LowShelfFilter(_FX):
    def __init__(self, cutoff_frequency_hz=440.0, gain_db=0.0, q=0.7071):
        self.fc, self.g, self.q = float(cutoff_frequency_hz), float(gain_db), float(q)

    def process(self, x, sr):
        return x if not self.g else _sosfilt(*_rbj("lowshelf", self.fc, sr, self.g, self.q), x)


class HighShelfFilter(LowShelfFilter):
    def process(self, x, sr):
        return x if not self.g else _sosfilt(*_rbj("highshelf", self.fc, sr, self.g, self.q), x)


class PeakFilter(LowShelfFilter):
    def process(self, x, sr):
        return x if not self.g else _sosfilt(*_rbj("peak", self.fc, sr, self.g, self.q), x)


# ── dynamics ─────────────────────────────────────────────────────────────────
def _envelope_db(x, sr, attack_ms, release_ms, block=64):
    """Peak envelope (dB) per sample: block peaks, one-pole attack/release between blocks, interpolated."""
    lvl = np.max(np.abs(x), axis=0)
    nb = max(1, math.ceil(len(lvl) / block))
    pk = np.pad(lvl, (0, nb * block - len(lvl))).reshape(nb, block).max(1)
    a_att = math.exp(-block / max(1.0, sr * attack_ms / 1000))
    a_rel = math.exp(-block / max(1.0, sr * release_ms / 1000))
    env = np.empty(nb)
    e = 0.0
    for i, v in enumerate(pk):                   # nb = n/64 → ਤੇਜ਼
        e = a_att * e + (1 - a_att) * v if v > e else a_rel * e + (1 - a_rel) * v
        env[i] = e
    centers = (np.arange(nb) + 0.5) * block
    env_s = np.interp(np.arange(len(lvl)), centers, env)
    return 20 * np.log10(np.maximum(env_s, 1e-9))


class Compressor(_FX):
    def __init__(self, threshold_db=0.0, ratio=1.0, attack_ms=1.0, release_ms=100.0):
        self.th, self.r = float(threshold_db), max(1.0, float(ratio))
        self.att, self.rel = float(attack_ms), float(release_ms)

    def process(self, x, sr):
        if self.r <= 1.0:
            return x
        env = _envelope_db(x, sr, self.att, self.rel)
        over = np.maximum(env - self.th, 0.0)
        gain_db = -over * (1 - 1 / self.r)
        return x * _db(gain_db)[None, :]


class NoiseGate(_FX):
    def __init__(self, threshold_db=-100.0, ratio=10.0, attack_ms=1.0, release_ms=100.0):
        self.th, self.r = float(threshold_db), max(1.0, float(ratio))
        self.att, self.rel = float(attack_ms), float(release_ms)

    def process(self, x, sr):
        env = _envelope_db(x, sr, self.att, self.rel)
        under = np.maximum(self.th - env, 0.0)
        gain_db = -np.minimum(under * (self.r - 1), 80.0)
        return x * _db(gain_db)[None, :]


class Limiter(_FX):
    """Peak limiter at threshold_db (uses the Studio's tested loudness limiter)."""
    def __init__(self, threshold_db=-1.0, release_ms=100.0):
        self.th = float(threshold_db)

    def process(self, x, sr):
        from loudness import _limiter
        return _limiter(x.T, sr, _db(self.th)).T


class BrickwallLimiter(Limiter):
    """True-peak safe: sample-peak limit 0.3 dB under the ceiling, then lower further if the 4× oversampled
    peak is still above (BS.1770 true peak)."""
    def __init__(self, ceiling_db=-1.0, release_ms=100.0, lookahead_ms=5.0, true_peak=True):
        self.th, self.tp = float(ceiling_db), bool(true_peak)

    def process(self, x, sr):
        from loudness import _limiter, true_peak_db
        c = self.th - (0.3 if self.tp else 0.0)
        y = _limiter(x.T, sr, _db(c))
        for _ in range(4):
            if not self.tp:
                break
            tp = true_peak_db(y, int(sr))
            if tp <= self.th + 0.02:
                break
            c -= (tp - self.th) + 0.05
            y = _limiter(x.T, sr, _db(c))
        return y.T


# ── space ────────────────────────────────────────────────────────────────────
class Reverb(_FX):
    """
    Generated room: decorrelated noise per channel, exponential decay (RT60 0.3–3.5 s from room_size),
    high frequencies decay faster (damping), 8–40 ms pre-delay. FFT convolution (fast for whole songs).
    """
    def __init__(self, room_size=0.5, damping=0.5, wet_level=0.33, dry_level=0.4, width=1.0, freeze_mode=0.0):
        self.room, self.damp = float(room_size), float(damping)
        self.wet, self.dry, self.width = float(wet_level), float(dry_level), float(width)

    def impulse(self, sr, channels=2, seed=7):
        rt60 = 0.3 + 3.2 * self.room ** 1.5
        n = int(sr * min(6.0, rt60 * 1.1)) + 1
        t = np.arange(n) / sr
        rng = np.random.default_rng(seed)
        pre = int(sr * (0.008 + 0.032 * self.room))
        irs = []
        for c in range(max(1, channels)):
            noise = rng.standard_normal(n)
            lo = _sosfilt(*_lp1(2500.0, sr), noise[None, :])[0]
            hi = noise - lo
            k = 6.91 / rt60                                        # -60 dB at rt60
            k_hi = k * (1 + 2.5 * self.damp)                       # ਉੱਚੀਆਂ ਆਵਿਰਤੀਆਂ ਜਲਦੀ ਮੁੱਕਦੀਆਂ
            ir = lo * np.exp(-k * t) + hi * np.exp(-k_hi * t)
            ir = np.concatenate([np.zeros(pre), ir])
            irs.append(ir / (np.sqrt(np.sum(ir ** 2)) + 1e-12))
        irs = np.array(irs)
        if channels == 2 and self.width < 1.0:                     # ਘੱਟ ਚੌੜਾਈ: L/R ਰਲਾਓ
            m = irs.mean(0)
            irs = m + self.width * (irs - m)
        return irs

    def process(self, x, sr):
        from scipy.signal import fftconvolve
        ch = x.shape[0]
        irs = self.impulse(sr, 2 if ch == 2 else ch)
        wet = np.stack([fftconvolve(x[c], irs[c % len(irs)])[:x.shape[1]] for c in range(ch)])
        return self.dry * x + self.wet * wet


def _lp1(fc, sr):
    k = math.tan(math.pi * fc / sr)
    return [k / (1 + k), k / (1 + k)], [1.0, (k - 1) / (k + 1)]


class Delay(_FX):
    """Echoes every delay_seconds, each `feedback` × the previous, until -60 dB. mix = wet share."""
    def __init__(self, delay_seconds=0.5, feedback=0.0, mix=0.5):
        self.d, self.fb, self.mix = float(delay_seconds), float(np.clip(feedback, 0, 0.95)), float(mix)

    def process(self, x, sr):
        D = max(1, int(round(self.d * sr)))
        n = x.shape[1]
        wet = np.zeros_like(x)
        amp, k = 1.0, 1
        while amp > 1e-3 and k * D < n:
            wet[:, k * D:] += amp * x[:, :n - k * D]
            amp *= self.fb if self.fb > 0 else 0.0
            k += 1
            if self.fb == 0:
                break
        return (1 - self.mix) * x + self.mix * wet
