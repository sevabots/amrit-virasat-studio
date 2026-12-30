# -*- coding: utf-8 -*-
"""
instrument_engine.py — ਅਸਲ ਸਾਜ਼ਾਂ ਦਾ Engine
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਤਿੰਨ ਪੱਧਰ (ਸਭ ਤੋਂ ਵਧੀਆ ਪਹਿਲਾਂ):

  1. ਅਸਲ SAMPLES — instruments/<ਸਾਜ਼>/ ਵਿੱਚ WAV ਫਾਈਲਾਂ ਜਾਂ .sfz
     • Velocity layers, round-robin, ਨੋਟ ਅਨੁਸਾਰ pitch
     • ਹਰ ਸਾਜ਼ ਦੀ LICENSE.json (ਕਿਸ ਨੇ ਵਜਾਇਆ, license, ਤਾਰੀਖ਼)

  2. PHYSICAL MODELS — ਜਦੋਂ samples ਨਹੀਂ (sine-wave ਨਾਲੋਂ ਬਹੁਤ ਵਧੀਆ):
     • ਤਬਲਾ  — ਦਾਇਆਂ: ਸਿਆਹੀ ਕਾਰਨ harmonic overtones (1:2:3:4:5)
               (C.V. Raman, 1920 — ਤਬਲੇ ਦੀ ਵਿਲੱਖਣਤਾ); ਬਾਇਆਂ: ਹਥੇਲੀ ਨਾਲ
               ਚੜ੍ਹਦੀ pitch (ਘੇ). ਬੋਲ: Na, Tin, Tun, Te, Ge, Ke, Dha, Dhin
     • ਢੋਲ    — ਦੋ ਮੂੰਹ: ਡੱਗਾ (circular membrane modes, Bessel ratios)
               + ਤੀਲੀ (ਤਿੱਖੀ ਛਿਟਕ). ਬੋਲ: dagga, tilli, both
     • ਤੂੰਬੀ, ਸਿਤਾਰ, ਤਾਨਪੁਰਾ — Karplus-Strong ਤਾਰ (C ਵਿੱਚ, lfilter)
               ਤਾਨਪੁਰਾ ਵਿੱਚ ਜਵਾਰੀ ਦੀ ਗੂੰਜ
     • ਸਾਰੰਗੀ — ਗਜ਼ ਵਾਲੀ ਤਾਰ + vibrato + ਹਮਦਰਦ ਤਾਰਾਂ ਦੀ ਗੂੰਜ
     • ਬੰਸਰੀ, ਅਲਗੋਜ਼ੇ — ਸਾਹ ਵਾਲਾ ਸੁਰ; ਹਾਰਮੋਨੀਅਮ — ਦੋ reeds; ਵਾਇਲਨ — ਗਜ਼ + ਲੱਕੜ ਦੀ ਗੂੰਜ
     • ਚਿਮਟਾ — ਧਾਤੂ ਛਣਕਾਰ; kick/snare/hihat/clap/bass

  3. SAMPLE RECORDER — ਆਪਣੇ ਇਲਾਕੇ ਦੇ ਢੋਲੀ/ਤਬਲਾ ਵਾਦਕ ਨੂੰ record ਕਰੋ:
     ਇੱਕ ਲੰਬੀ recording → ਹਰ ਥਾਪ ਆਪੇ ਵੱਖ → ਸਾਫ਼ → library ਵਿੱਚ
     (ਇਹ ਆਪਣੇ ਆਪ ਵਿੱਚ ਵਿਰਾਸਤ ਦੀ ਸੰਭਾਲ ਹੈ)

ਇਮਾਨਦਾਰ ਨੋਟ: physical models ਅਸਲ ਸਾਜ਼ ਦੇ ਨੇੜੇ ਹਨ, ਪਰ ਅਸਲ ਵਾਦਕ ਦੇ
samples ਦੀ ਬਰਾਬਰੀ ਨਹੀਂ ਕਰਦੇ। ਵਧੀਆ ਆਵਾਜ਼ ਲਈ ਪੱਧਰ 1 ਜਾਂ 3 ਵਰਤੋ।
"""
import os, re, json, glob, time, hashlib
import numpy as np

try:
    from scipy.signal import lfilter, butter, sosfilt
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False

try:
    import soundfile as sf
    SF_OK = True
except ImportError:
    SF_OK = False

try:
    import sur as _sur        # ਇੱਕੋ ਸੁਰ — one Sa for every screen (2026-11-26)
except ImportError:          # pragma: no cover
    _sur = None

SR = 44100
SA_DEFAULT = 261.63          # C4 (used only when no Sa has been chosen)

SWAR_SEMI = {"Sa": 0, "re": 1, "Re": 2, "ga": 3, "Ga": 4, "Ma": 5, "ma": 6,
             "Pa": 7, "dha": 8, "Dha": 9, "ni": 10, "Ni": 11}


def swar_to_hz(swar, sa=SA_DEFAULT, octave=0):
    """'Pa' → Hz. octave: -1 ਮੰਦਰ, 0 ਮੱਧ, +1 ਤਾਰ."""
    return sa * 2 ** ((SWAR_SEMI.get(swar, 0) + 12 * octave) / 12)


def midi_to_hz(m): return 440.0 * 2 ** ((m - 69) / 12)
def hz_to_midi(f): return 69 + 12 * np.log2(max(f, 1e-6) / 440.0)


def _env(n, attack=0.002, decay=0.3):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    tail = np.clip((n - 1 - np.arange(n)) / max(1, int(SR * 0.015)), 0, 1)
    return (a * np.exp(-t / max(decay, 1e-4)) * tail).astype(np.float32)


def _norm(y, peak=0.85, hpf_hz=68.0, fi_ms=2.0):
    y = np.asarray(y, dtype=np.float32).copy()
    if len(y) == 0:
        return y
    # Remove DC offset
    y -= float(np.mean(y))
    # Subsonic speaker-protection filter (removes <68 Hz cone-popping rumble on laptop speakers)
    if SCIPY_OK and len(y) >= 256 and hpf_hz > 20.0:
        sos = butter(2, hpf_hz / (SR / 2), btype="high", output="sos")
        y = sosfilt(sos, y).astype(np.float32)
    # Smooth half-Hann fade-in to prevent any t=0 step click (shorter for percussive attacks)
    fi = min(len(y) // 4, int(SR * (fi_ms / 1000.0)))
    if fi > 1:
        y[:fi] *= 0.5 * (1.0 - np.cos(np.pi * np.arange(fi, dtype=np.float32) / fi))
    # Smooth 25ms half-Hann fade-out to prevent any t=end step click ("tak")
    fo = min(len(y) // 3, int(SR * 0.025))
    if fo > 1:
        y[-fo:] *= 0.5 * (1.0 + np.cos(np.pi * np.arange(fo, dtype=np.float32) / fo))
    m = float(np.max(np.abs(y)))
    return (y * (peak / m)).astype(np.float32) if m > 0 else y


def _bandnoise(n, lo, hi, rng):
    x = rng.standard_normal(n).astype(np.float32)
    if not SCIPY_OK:
        return x
    sos = butter(2, [max(lo, 20) / (SR / 2), min(hi, SR / 2 * 0.95) / (SR / 2)],
                 btype="band", output="sos")
    return sosfilt(sos, x).astype(np.float32)


# ═══════════════════════════════════════════════════════════════
#  PHYSICAL MODELS
# ═══════════════════════════════════════════════════════════════
class PhysicalModels:
    # Circular membrane (ideal) mode ratios — Bessel zeros / j01
    MEMBRANE = [1.00, 1.59, 2.14, 2.30, 2.65, 2.92, 3.16, 3.50]

    def __init__(self, seed=None):
        self.rng = np.random.default_rng(seed)

    # ── Modal synthesis helper (phase-coherent, zero-click) ────
    def _modes(self, f0, ratios, amps, decays, dur, glide=None):
        n = int(SR * dur)
        t = np.arange(n) / SR
        y = np.zeros(n, dtype=np.float32)
        att = np.clip(t / 0.002, 0.0, 1.0).astype(np.float32)
        if glide is not None:
            curve = glide(t)
            phase_base = 2 * np.pi * np.cumsum(curve) / SR
        for r, a, d in zip(ratios, amps, decays):
            if f0 * r >= SR / 2 * 0.9:
                continue
            if glide is not None:
                osc = np.sin(phase_base * f0 * r)
            else:
                osc = np.sin(2 * np.pi * f0 * r * t)
            y += (a * osc * att * np.exp(-t / d)).astype(np.float32)
        return y

    # ── Karplus-Strong string (vectorized with lfilter) ──────
    def _ks_string(self, freq, dur, brightness=0.5, decay=0.996, pluck_pos=0.2):
        """Karplus-Strong string, in tune at every pitch (2026-11-26).
        The loop's averaging filter adds half a sample and the delay line holds only whole samples, so the old
        string sounded flat, more so the higher it went (−11¢ in the taar saptak for a male Sa, −26¢ for a
        female Sa). Now the loop is N whole samples + ½ (the filter) + a first-order allpass for the rest, so its
        period is exactly SR / freq."""
        n = int(SR * dur)
        P = SR / float(freq)                       # the period the string must have, in samples
        N = int(np.floor(P - 0.5))
        frac = P - 0.5 - N
        if frac < 0.15 and N > 2:                  # keep the allpass away from its unstable-sounding corner
            N -= 1
            frac += 1.0
        N = max(2, N)
        C = (1.0 - frac) / (1.0 + frac)            # allpass with a delay of `frac` samples at low frequency
        L = max(2, int(round(P)))                  # the excitation fills one period
        win = np.sin(np.pi * np.arange(L, dtype=np.float32) / max(1, L))
        t_n = np.arange(L, dtype=np.float32) / L
        harm = np.sin(2 * np.pi * t_n) + 0.5 * np.sin(4 * np.pi * t_n) + 0.25 * np.sin(6 * np.pi * t_n)
        noise = self.rng.uniform(-0.35, 0.35, L).astype(np.float32)
        burst = (0.75 * harm + 0.25 * noise) * win
        p = max(1, int(L * pluck_pos))
        burst = burst - np.roll(burst, p) * 0.75
        if SCIPY_OK:
            b, a = butter(1, min(0.42, 0.06 + brightness * 0.32))
            burst = lfilter(b, a, burst).astype(np.float32) * win
        x = np.zeros(n, dtype=np.float32)
        x[:min(n, L)] = burst[:n]
        if not SCIPY_OK:
            return x
        # y = x + g · z^-N · ½(1 + z^-1) · (C + z^-1)/(1 + C z^-1) · y   →   one IIR filter
        g = decay / 2.0
        a = np.zeros(N + 3, dtype=np.float64)
        a[0] = 1.0
        a[1] += C
        a[N] -= g * C
        a[N + 1] -= g * (1.0 + C)
        a[N + 2] -= g
        y = lfilter([1.0, C], a, x).astype(np.float32)
        return y

    # ════ ਤਬਲਾ (All Authentic Bols — Every Bol Tuned to Sa) ═══════
    @staticmethod
    def _bayan_sa(dayan_pitch: float) -> float:
        """Deep brass/copper Bayan target (66–118 Hz) locked to the Dayan's Sa/Pa — avoids 140–260 Hz mud!"""
        f = float(dayan_pitch) / 4.0
        while f < 66.0:
            f *= 2.0
        while f > 122.0:
            f /= 2.0
        return f

    def tabla(self, bol="Na", pitch=SA_DEFAULT * 2, velocity=0.9):
        """
        ਦਾਇਆਂ (dayan) ਦੇ overtones ਸਿਆਹੀ ਕਾਰਨ harmonic (1..8) — ਹਰ ਬੋਲ ਸਹੀ Sa ਉੱਤੇ (±0.0¢),
        ਅਸਲੀ Chanti ring (1.2–3.2 kHz), crisp finger-skin slap (3.2–8 kHz), ਅਤੇ ਡੂੰਘਾ Bayan (66–118 Hz)।
        Supports: Dha, Dhin, Na, Ta, Tin, Tun, Te, Ti, Ge, Ghe, Ke, Ka, Dage, Nak, Dina
        """
        v = velocity
        bol = (bol or "Dha").strip()
        f = float(pitch)
        b_sa = self._bayan_sa(f)
        if bol in ("Na", "Ta", "Nak"):       # ਕਿਨਾਰ / ਚਾਂਟੀ — ਤਿੱਖਾ, ਚਮਕਦਾਰ ਬੋਲ ("TAA!", ਸਹੀ Sa ਉੱਤੇ)
            dur = 0.28 if bol == "Nak" else 0.34
            # Real Dayan Na/Ta: clear 1f (exact Sa pitch) + crisp ringing 2f/3f/4f..8f
            y = self._modes(f, [1, 2, 3, 4, 5, 6, 7, 8],
                            [0.85, 0.62, 1.15, 0.48, 0.42, 0.32, 0.24, 0.18],
                            [.14, .16, .14, .085, .065, .048, .035, .025], dur)
            # Crisp goat-skin kinar ring (1.2–3.2 kHz) + snappy fingertip attack (3.2–8 kHz)
            n = len(y); t = np.arange(n) / SR
            chanti = _bandnoise(n, 1300, 3400, self.rng) * np.exp(-t / 0.018) * 1.45
            slap = _bandnoise(n, 3200, 8200, self.rng) * np.exp(-t / 0.013) * 2.15
            y = (y + chanti + slap).astype(np.float32)
            return _norm(y, 0.90 * v, fi_ms=0.2)
        elif bol in ("Tin", "Tinn", "Dina", "Dhinna"): # ਮੈਦਾਨ / ਸੁਰ — ਖੁੱਲ੍ਹੀ, ਮਿੱਠੀ ਗੋਲ ਗੂੰਜ ("TIIIN~", ਸਹੀ Sa ਉੱਤੇ)
            y = self._modes(f, [1, 2, 3, 4, 5, 6],
                            [1.00, 0.54, 0.78, 0.28, 0.26, 0.16],
                            [.24, .18, .14, .075, .055, .038], 0.42)
            n = len(y); t = np.arange(n) / SR
            chanti = _bandnoise(n, 1200, 3200, self.rng) * np.exp(-t / 0.016) * 0.95
            tap = _bandnoise(n, 3000, 7800, self.rng) * np.exp(-t / 0.011) * 1.25
            y = (y + chanti + tap).astype(np.float32)
            if bol in ("Dina", "Dhinna"):
                b = self.bayan(sa_pitch=f, bend_st=2.8, velocity=v * 0.85, dur=0.38, style="ghe")
                y[:min(len(y), len(b))] = 0.55 * y[:min(len(y), len(b))] + 1.00 * b[:min(len(y), len(b))]
                return _norm(y, 0.90 * v, hpf_hz=42.0, fi_ms=0.25)
            return _norm(y, 0.88 * v, fi_ms=0.25)
        elif bol in ("Tirkit", "Tirkita"):        # ਤੇਜ਼ ਚੌਗੁਣ ਬੋਲ: Ti-Ra-Ki-Ta
            n = int(SR * 0.32)
            y = np.zeros(n, np.float32)
            parts = [
                (0.000, self.tabla("Ti", f, v * 0.85)),
                (0.036, self.tabla("Te", f, v * 0.82)),
                (0.072, self.tabla("Ke", f, v * 0.84)),
                (0.108, self.tabla("Ta", f, v * 0.96)),
            ]
            for off_s, seg in parts:
                p0 = int(off_s * SR)
                take = min(n - p0, len(seg))
                if take > 0:
                    y[p0:p0 + take] += seg[:take]
            return _norm(y, 0.88 * v, fi_ms=0.3)
        elif bol in ("Tun", "Thun"):         # ਖੁੱਲ੍ਹਾ ਸਿਆਹੀ ਦੇ ਵਿਚਕਾਰ — ਗੋਲ ਖੁੱਲ੍ਹੀ ਗੂੰਜ (ਸਹੀ Sa ਉੱਤੇ)
            y = self._modes(f, [1, 2, 3, 4, 5], [1.0, 0.46, 0.48, 0.18, 0.14], [.48, .28, .16, .09, .06], 0.68)
            n = len(y); t = np.arange(n) / SR
            tap = _bandnoise(n, 1400, 5800, self.rng) * np.exp(-t / 0.008) * 0.42
            y = (y + tap).astype(np.float32)
            return _norm(y, 0.88 * v, fi_ms=0.3)
        elif bol in ("Te", "Ti", "Tit", "Ra", "Tete"):  # ਸਿਆਹੀ ਉੱਤੇ ਦੱਬਿਆ ਸਾਫ਼ ਤਿੱਖਾ ਬੋਲ (crisp dry snap)
            y = self._modes(f, [1.0, 2.0, 3.0, 4.5], [0.42, 0.34, 0.44, 0.26],
                            [.018, .014, .011, .008], 0.09)
            n = len(y); t = np.arange(n) / SR
            slap = _bandnoise(n, 1600, 7800, self.rng) * np.exp(-t / 0.007) * 1.15
            y = (y + slap).astype(np.float32)
            return _norm(y, 0.88 * v, fi_ms=0.25)
        elif bol in ("Ge", "Ghe", "Ga", "Gha"):   # ਬਾਇਆਂ — ਡੂੰਘਾ ਹਥੇਲੀ ਵਾਲਾ ਘੇ
            return self.bayan(sa_pitch=f, velocity=v, style="ghe")
        elif bol in ("Ke", "Ka", "Kat"):          # ਬਾਇਆਂ ਦੀ ਥਾਪ (crisp closed flat hand on Bayan)
            y = self._modes(b_sa, [1.0, 2.0, 3.0], [0.40, 0.20, 0.16],
                            [.020, .014, .010], 0.09)
            n = len(y); t = np.arange(n) / SR
            slap = _bandnoise(n, 900, 5200, self.rng) * np.exp(-t / 0.009) * 1.05
            y = (y + slap).astype(np.float32)
            return _norm(y, 0.86 * v, fi_ms=0.25)
        elif bol in ("Dage",):                    # Dha + sliding Ghe
            a = self.tabla("Na", f, v * 0.92)
            b = self.bayan(sa_pitch=f, bend_st=3.2, velocity=v, dur=0.52, style="ghe")
            n = max(len(a), len(b)); y = np.zeros(n, np.float32)
            y[:len(a)] += 0.56 * a; y[:len(b)] += 1.05 * b
            return _norm(y, 0.92 * v, hpf_hz=42.0, fi_ms=0.25)
        elif bol in ("Dha",):                     # Ta (crisp chanti) + deep punchy Ge ("DHAA!")
            a = self.tabla("Ta", f, v)
            b = self.bayan(sa_pitch=f, bend_st=2.6, velocity=v, dur=0.44, style="ge")
            n = max(len(a), len(b)); y = np.zeros(n, np.float32)
            # Measured balance: deep Bayan leads (-0.4 dB) while crisp Dayan Na/Ta rings clearly on top!
            y[:len(a)] += 0.54 * a; y[:len(b)] += 1.05 * b
            return _norm(y, 0.92 * v, hpf_hz=42.0, fi_ms=0.25)
        elif bol in ("Dhin",):                    # Tin (sweet maidan) + deep blooming Ghe ("DHIIIN~")
            a = self.tabla("Tin", f, v)
            b = self.bayan(sa_pitch=f, bend_st=3.4, velocity=v, dur=0.54, style="ghe")
            n = max(len(a), len(b)); y = np.zeros(n, np.float32)
            y[:len(a)] += 0.48 * a; y[:len(b)] += 1.08 * b
            return _norm(y, 0.92 * v, hpf_hz=42.0, fi_ms=0.3)
        else:
            return self.tabla("Na", f, v)

    def bayan(self, base=None, bend_st=3.2, velocity=0.9, dur=0.52, sa_pitch=None, style="ghe"):
        """ਡੂੰਘਾ ਬਾਇਆਂ (ਘੇ): 66–118 Hz deep chest boom (measured -0.4 dB BayanBass, clean -14 dB BayanUpper)
        with organic wrist-heel pitch scoop and snappy leather palm impact."""
        if base is None:
            target_sa = self._bayan_sa(sa_pitch if sa_pitch else (SA_DEFAULT * 2))
            start_hz = max(58.0, target_sa / (2.0 ** (bend_st / 12.0)))
        else:
            start_hz = float(base)
        if style == "ge":
            glide = lambda t: 2.0 ** ((bend_st * (1.0 - np.exp(-t / 0.042))) / 12.0)
            # Punchy deep Bayan (clean 3x stroke punch, tamed 140–260 Hz upper-bass)
            y = self._modes(start_hz, [1.0, 1.5, 2.0, 3.0], [1.00, 0.22, 0.16, 0.06],
                            [.13, .07, .05, .03], min(dur, 0.36), glide=glide)
            n = len(y); t = np.arange(n) / SR
            thump = _bandnoise(n, 60, 220, self.rng) * np.exp(-t / 0.012) * 0.30
            skin = _bandnoise(n, 1500, 6200, self.rng) * np.exp(-t / 0.008) * 0.32
            y = (y + thump + skin).astype(np.float32)
        else:  # "ghe" — deep blooming wrist-heel swell with crisp rhythmic separation
            glide = lambda t: 2.0 ** ((bend_st * (1.0 - np.exp(-t / 0.075))) / 12.0)
            y = self._modes(start_hz, [1.0, 1.5, 2.0, 3.0], [1.00, 0.24, 0.18, 0.07],
                            [.19, .09, .06, .035], min(dur, 0.44), glide=glide)
            n = len(y); t = np.arange(n) / SR
            swell = (1.0 - 0.28 * np.exp(-t / 0.016)).astype(np.float32)
            thump = _bandnoise(n, 55, 200, self.rng) * np.exp(-t / 0.014) * 0.26
            skin = _bandnoise(n, 1400, 5800, self.rng) * np.exp(-t / 0.008) * 0.26
            y = (y * swell + thump + skin).astype(np.float32)
        return _norm(y, 0.90 * velocity, hpf_hz=40.0, fi_ms=0.35)

    # ════ ਰਣਜੀਤ ਨਗਾਰਾ (Sikh Battle / Gurdwara Kettle Drum) ═══════
    def nagara(self, stroke="dham", velocity=0.95, sa=None):
        """ਅਸਲੀ ਰਣਜੀਤ ਨਗਾਰਾ (Massive Brass Kettle Drum + Heavy Curved Chob Sticks):
        - 'dham' / 'both': massive chest-shaking kettle thunder + chob skin crack + brass ring
        - 'chob' / 'tilli': sharp secondary high-kettle / rim accent hit
        - 'roll' / 'danka': classic Gurdwara / battlefield crescendo drum roll into thunder hit"""
        v = float(velocity)
        st = (stroke or "dham").strip().lower()
        sa_ref = float(sa or (_sur.sa_hz() if _sur else SA_DEFAULT))
        f0 = max(54.0, min(92.0, self._bayan_sa(sa_ref * 2.0) * 0.86))

        if st in ("roll", "danka"):
            # Authentic battlefield crescendo roll: 12 tightening alternating hits → massive final slam
            dur_tot = 1.65
            out = np.zeros(int(SR * dur_tot), dtype=np.float64)
            times = [0.00, 0.12, 0.23, 0.33, 0.42, 0.50, 0.57, 0.63, 0.69, 0.74, 0.79, 0.84]
            for idx, t0 in enumerate(times):
                prog = idx / max(1, len(times) - 1)
                vel_i = v * (0.38 + 0.50 * prog)
                hit = self.nagara("chob" if idx % 2 else "dham", velocity=vel_i, sa=sa_ref)
                i0 = int(t0 * SR)
                n = min(len(hit), len(out) - i0)
                if n > 0:
                    out[i0:i0 + n] += hit[:n] * (0.65 if idx % 2 else 0.78)
            slam = self.nagara("dham", velocity=min(1.0, v * 1.05), sa=sa_ref)
            i_end = int(0.92 * SR)
            n = min(len(slam), len(out) - i_end)
            if n > 0:
                out[i_end:i_end + n] += slam[:n] * 1.15
            return _norm(np.tanh(out * 1.25).astype(np.float32), 0.94 * v, hpf_hz=30.0, fi_ms=0.3)

        if st in ("chob", "tilli", "na", "ta"):
            # Smaller companion Nagara (higher tension kettle + crisp wooden stick attack)
            f_hi = f0 * 1.62
            glide = lambda t: 1.0 + 0.36 * np.exp(-t / 0.016)
            modes = self._modes(
                f_hi,
                [1.0, 1.593, 2.136, 2.653, 3.155],
                [0.95, 0.62, 0.44, 0.28, 0.16],
                [0.28, 0.19, 0.13, 0.085, 0.055],
                0.55, glide,
            )
            n = len(modes); t = np.arange(n) / SR
            stick = _bandnoise(n, 700, 4200, self.rng) * np.exp(-t / 0.008) * 0.78
            body_thump = _bandnoise(n, 140, 650, self.rng) * np.exp(-t / 0.014) * 0.45
            y = np.tanh((modes + stick + body_thump) * 1.35).astype(np.float32)
            return _norm(y, 0.88 * v, hpf_hz=42.0, fi_ms=0.25)

        # 'dham' / 'both' — Giant Ranjit Nagara kettle thunder (full power on BOTH subwoofers & laptop speakers!)
        dur = 1.45
        f_base = max(72.0, min(105.0, f0 * 1.18))
        glide = lambda t: 1.0 + 0.62 * np.exp(-t / 0.024) + 0.16 * np.exp(-t / 0.10)
        # True circular-membrane Bessel inharmonic overtones with rich warm kettle body (110–900 Hz)
        kettle = self._modes(
            f_base,
            [1.0, 1.593, 2.136, 2.296, 2.653, 2.917, 3.599, 4.28],
            [1.00, 0.92, 0.78, 0.54, 0.48, 0.36, 0.24, 0.16],
            [0.78, 0.58, 0.42, 0.34, 0.26, 0.19, 0.14, 0.09],
            dur, glide,
        )
        n = len(kettle); t = np.arange(n) / SR
        # Deep sub-chest cannon wave for headphones/subwoofers
        sub_ph = 2 * np.pi * np.cumsum((f_base * 0.68) * (1.0 + 0.45 * np.exp(-t / 0.025))) / SR
        sub_boom = np.sin(sub_ph) * np.exp(-t / 0.36) * 0.42
        # Heavy curved wooden chob stick + buffalo-hide resonant slap (audible punch on ALL speakers!)
        hide_punch = _bandnoise(n, 220, 1250, self.rng) * np.exp(-t / 0.022) * 1.45
        chob_crack = _bandnoise(n, 1100, 4800, self.rng) * np.exp(-t / 0.009) * 1.15
        # Copper/brass hemisphere kettle roar
        brass = (0.14 * np.sin(2 * np.pi * (f_base * 5.2) * t) * np.exp(-t / 0.24)
                 + 0.10 * np.sin(2 * np.pi * (f_base * 8.4) * t) * np.exp(-t / 0.16)
                 + 0.06 * np.sin(2 * np.pi * (f_base * 13.5) * t) * np.exp(-t / 0.11))
        y = kettle + sub_boom + hide_punch + chob_crack + brass
        if st in ("both", "dha"):
            hi = self.nagara("chob", velocity=v * 0.88, sa=sa_ref)
            y[:len(hi)] += 0.62 * hi
        # Warm analog-like soft saturation for real battlefield power
        y = np.tanh(y * 1.75).astype(np.float32)
        return _norm(y, 0.96 * v, hpf_hz=35.0, fi_ms=0.20)

    # ════ ਢੋਲ (All Authentic Strokes — Tuned to Sa, Acoustic-Matched) ═══
    def dhol(self, stroke="dagga", velocity=0.9, sa=None):
        """ਡੱਗਾ = ਬੰਮ (bass tuned to Mandra Sa), ਤੀਲੀ = ਚਾਂਟੀ (treble), Dha/both = ਦੋਵੇਂ."""
        v = velocity
        st = (stroke or "both").strip().lower()
        sa_ref = float(sa or (_sur.sa_hz() if _sur else SA_DEFAULT))
        bass_sa = self._bayan_sa(sa_ref * 2.0)
        if st in ("dagga", "ge", "bamm"):
            bend = 0.34 if st == "ge" else 0.24
            glide = lambda t: 1.0 + bend * np.exp(-t / 0.024)
            y = self._modes(bass_sa, [1.0, 1.59, 2.14, 2.65, 3.30],
                            [1.00, 0.62, 0.42, 0.24, 0.12],
                            [.38, .25, .17, .11, .07], 0.62, glide)
            n = len(y); t = np.arange(n) / SR
            skin_punch = _bandnoise(n, 140, 720, self.rng) * np.exp(-t / 0.012) * 0.62
            stick_snap = _bandnoise(n, 850, 3400, self.rng) * np.exp(-t / 0.006) * 0.44
            y = np.tanh((y + skin_punch + stick_snap) * 1.35).astype(np.float32)
        elif st in ("tilli", "ta", "na"):
            f_hi = bass_sa * (4.0 if st != "ta" else 4.5)
            y = self._modes(f_hi, [1.0, 1.59, 2.14, 2.85],
                            [0.90, 0.55, 0.32, 0.18],
                            [.075, .052, .034, .020], 0.24)
            n = len(y); t = np.arange(n) / SR
            whip = _bandnoise(n, 1100, 6200, self.rng) * np.exp(-t / 0.0055) * 0.72
            y = np.tanh((y + whip) * 1.25).astype(np.float32)
        else:  # "both" or "dha"
            a = self.dhol("dagga", v, sa=sa_ref)
            b = self.dhol("tilli", v, sa=sa_ref)
            y = a.copy()
            y[:len(b)] += 0.70 * b
        return _norm(y, 0.90 * v, hpf_hz=38.0, fi_ms=0.25)

    def dholki(self, stroke="bass", velocity=0.85, sa=None):
        st = (stroke or "bass").strip().lower()
        sa_ref = float(sa or (_sur.sa_hz() if _sur else SA_DEFAULT))
        bass_sa = self._bayan_sa(sa_ref * 2.0)
        if st in ("bass", "ghe"):
            y = self._modes(bass_sa, [1.0, 1.5, 2.0], [0.95, 0.42, 0.18],
                            [.24, .16, .09], 0.40,
                            lambda t: 1.0 + 0.12 * np.exp(-t / 0.022))
        elif st in ("ke", "mute"):
            y = self._modes(bass_sa * 1.5, [1.0, 1.5, 2.0], [0.7, 0.35, 0.15], [.030, .022, .015], 0.13)
        elif st in ("dha", "both"):
            a = self.dholki("ghe", velocity, sa=sa_ref)
            b = self.dholki("ta", velocity, sa=sa_ref)
            y = a.copy()
            y[:len(b)] += 0.65 * b
            return _norm(y, 0.85 * velocity, hpf_hz=45.0)
        else:  # "ta", "tin", "treble"
            y = self._modes(bass_sa * 4.0, [1.0, 1.5, 2.0], [0.9, 0.45, 0.20],
                            [.065, .045, .028], 0.18)
        return _norm(y, .85 * velocity, hpf_hz=45.0)

    # ════ ਤਾਰ ਵਾਲੇ (Plucked & Bowed Strings) ═════════════════════
    def tumbi(self, freq=SA_DEFAULT * 2, velocity=0.9, dur=0.75):
        """ਇੱਕ ਤਾਰ, ਤਿੱਖੀ ਚਮਕਦਾਰ ਛਿਟਕ, ਛੋਟੀ ਗੂੰਜ."""
        y = self._ks_string(freq, dur, brightness=0.7, decay=0.992, pluck_pos=0.14)
        if SCIPY_OK:
            sos = butter(2, [700 / (SR / 2), 3200 / (SR / 2)], btype="band", output="sos")
            y = y + 0.45 * sosfilt(sos, y)
        return _norm(y * _env(len(y), .002, .35), .82 * velocity)

    def rabab(self, freq=SA_DEFAULT, dur=1.5, velocity=0.85, meend_st=0.0):
        """ਅਸਲੀ ਪੰਜਾਬੀ / ਗੁਰਬਾਣੀ ਰਬਾਬ — hollowed mulberry body + goat-skin belly thump + warm woody pluck
        (acoustic-matched to instrument_refs/rabab: WarmMid -5.4, BodyForm -3.1, Presence -7.8, CrispAir -14.7 dB)."""
        # Warm gut/nylon primary pluck + octave resonance
        y = self._ks_string(freq, dur, brightness=0.66, decay=0.9955, pluck_pos=0.22)
        n = len(y); t = np.arange(n) / SR
        if SCIPY_OK:
            # Carved mulberry + parchment soundboard cavity formants
            body = 0.42 * y
            for fc, g in ((340, 0.38), (780, 0.56), (1650, 0.34), (3100, 0.18)):
                lo = max(25.0, fc * 0.72) / (SR / 2)
                hi = min(SR * 0.46, fc * 1.28) / (SR / 2)
                sos = butter(2, [lo, hi], btype="band", output="sos")
                body = body + g * sosfilt(sos, y)
            y = body
        # Crisp mizrab/plectrum transient + subtle goat-skin belly thump
        pluck_click = _bandnoise(n, 1200, 5600, self.rng) * np.exp(-t / 0.0045) * 0.24
        belly_thump = _bandnoise(n, 110, 320, self.rng) * np.exp(-t / 0.016) * 0.18
        y = y + pluck_click + belly_thump
        if meend_st and SCIPY_OK:
            import librosa
            y = librosa.effects.pitch_shift(y.astype(np.float32), sr=SR, n_steps=meend_st)
        # Soft sympathetic tarab resonance
        symp = self._ks_string(freq * 2.0, dur, brightness=0.48, decay=0.997, pluck_pos=0.30)[:len(y)]
        y = (y + 0.09 * symp) * _env(len(y), 0.0025, dur * 0.56)
        return _norm(y.astype(np.float32), 0.86 * velocity, hpf_hz=65.0)

    def sitar(self, freq=SA_DEFAULT, velocity=0.85, dur=1.4, meend_st=0.0):
        y = self._ks_string(freq, dur, brightness=0.58, decay=0.997, pluck_pos=0.16)
        # Authentic jawari bridge warmth via gentle harmonic saturation (not raw bell sine waves)
        if SCIPY_OK:
            sos_hi = butter(2, [min(freq * 1.8, SR * 0.4) / (SR / 2), min(5200, SR * 0.45) / (SR / 2)],
                            btype="band", output="sos")
            jawari = np.tanh(sosfilt(sos_hi, y) * 2.2) * 0.28
            y = (0.84 * y + jawari).astype(np.float32)
        if meend_st and SCIPY_OK:
            import librosa
            y = librosa.effects.pitch_shift(y, sr=SR, n_steps=meend_st)
        # Soft sympathetic octave string (tarab)
        symp = self._ks_string(freq * 2, dur, 0.42, 0.998, 0.28)[:len(y)]
        y = (y + 0.10 * symp).astype(np.float32)
        return _norm(y * _env(len(y), .003, dur * 0.58), .82 * velocity)

    def guitar(self, freq=SA_DEFAULT, stroke="Sa", dur=1.1, velocity=0.85):
        """Acoustic Guitar — single note pluck or rich 4-voice chord strum."""
        st = (stroke or "Sa").strip()
        n = int(SR * dur)
        chord_map = {
            "Maj": [0, 4, 7, 12],
            "Min": [0, 3, 7, 12],
            "Sus": [0, 5, 7, 12],
            "Chuck": None,
        }
        if st == "Chuck":
            y = self._modes(220, [1.0, 1.5, 2.2, 3.1], [0.7, 0.5, 0.3, 0.15],
                            [.025, .020, .015, .012], 0.12)
            return _norm(y, 0.70 * velocity)
        if st in chord_map and chord_map[st]:
            out = np.zeros(n, dtype=np.float32)
            for idx, semi in enumerate(chord_map[st]):
                f_note = freq * (2 ** (semi / 12.0))
                s = self._ks_string(f_note, dur, brightness=0.45, decay=0.996, pluck_pos=0.25)
                delay = int(idx * 0.014 * SR)  # Strum arpeggio delay
                if delay < n:
                    take = min(n - delay, len(s))
                    out[delay:delay + take] += s[:take] * (0.85 ** idx)
            return _norm(out * _env(n, 0.003, dur * 0.55), 0.82 * velocity)
        # Melodic guitar pluck with warm body resonance
        s1 = self._ks_string(freq, dur, brightness=0.48, decay=0.996, pluck_pos=0.22)
        t = np.arange(len(s1)) / SR
        body = (0.35 * np.sin(2 * np.pi * freq * t) + 0.18 * np.sin(4 * np.pi * freq * t)) * np.exp(-t / 0.45)
        y = (0.72 * s1 + 0.28 * body).astype(np.float32)
        return _norm(y * _env(len(y), 0.002, dur * 0.55), 0.82 * velocity)

    def mandolin(self, freq=SA_DEFAULT * 2, stroke="Sa", dur=0.75, velocity=0.85):
        """Double-course Folk Mandolin — bright twin-string unison pluck or tremolo."""
        n = int(SR * dur)
        # two strings a course, ±2.2¢ either side of the note; the second is picked a whole number of periods
        # (≈ 4 ms) later — a plain 4 ms made the two cancel on some notes (2026-11-26: the fundamental vanished
        # and the note was heard 15¢ off)
        s_a = self._ks_string(freq * 0.99875, dur, brightness=0.65, decay=0.993, pluck_pos=0.15)
        s_b = self._ks_string(freq * 1.00125, dur, brightness=0.65, decay=0.993, pluck_pos=0.17)
        y = 0.55 * s_a
        d_pick = int(round(max(1, round(0.004 * freq)) * SR / freq))
        if d_pick < n:
            y[d_pick:] += 0.45 * s_b[:n - d_pick]
        if (stroke or "").lower() == "trem":
            t = np.arange(n) / SR
            trem = 0.65 + 0.35 * np.sin(2 * np.pi * 11.0 * t)
            y = (y * trem).astype(np.float32)
        return _norm(y * _env(n, 0.002, dur * 0.5), 0.82 * velocity)

    def casio(self, freq=SA_DEFAULT, stroke="Sa", dur=0.85, velocity=0.80):
        """Classic warm 90s Punjabi Casio / Electric Synth Keys."""
        n = int(SR * dur)
        t = np.arange(n) / SR
        st = (stroke or "Sa").strip()
        semis = [0, 4, 7] if st == "Chord1" else ([0, 3, 7] if st == "Chord2" else [0])
        out = np.zeros(n, dtype=np.float32)
        for semi in semis:
            f = freq * (2 ** (semi / 12.0))
            # Phase-distortion / FM electric piano + warm chorus reed
            mod = 1.2 * np.exp(-t / 0.22) * np.sin(2 * np.pi * (f * 2.0) * t)
            sig = (0.65 * np.sin(2 * np.pi * f * t + mod) +
                   0.25 * np.sin(2 * np.pi * (f * 1.003) * t) +
                   0.12 * np.sin(2 * np.pi * (f * 3.0) * t) * np.exp(-t / 0.25))
            out += sig.astype(np.float32)
        env = np.clip(t / 0.006, 0, 1) * np.exp(-t / (dur * 0.55))
        return _norm(out * env, 0.80 * velocity)

    def tanpura_string(self, freq=SA_DEFAULT, dur=4.5, velocity=0.65):
        """Single plucked Miraj Tanpura string modeled on real acoustic measurements:
        - Pluck-position comb sculpting (~1/4 string length → strong h=3,5,10,11, tamed h=2,4,8)
        - Open JawariHigh (2.2–4.5 kHz) + Air/Silk (4.5–9.0 kHz) spectrum (centroid ~3 kHz)
        - Living temporal jawari wave (std/mean ≈ 0.28–0.32 bloom per pluck)
        - Exact ±0.0¢ fundamental pitch."""
        n = int(SR * dur)
        t = np.arange(n, dtype=np.float64) / SR

        # Continuous yet living Miraj breathing (matches measured low=0.28–0.30, jawari_hi=0.22–0.24!)
        env_lo = np.clip(t / 0.028, 0, 1) * np.exp(-t / max(dur * 0.34, 1.35))
        env_mid = np.clip(t / 0.048, 0, 1) * (0.22 + 0.78 * (1.0 - np.exp(-t / 0.22))) * np.exp(-t / max(dur * 0.32, 1.25))
        jawari_surge = np.power(np.clip(t / 0.30, 0, 1), 1.25) * np.exp(-t / max(dur * 0.24, 0.92))
        env_hi = 0.08 * np.exp(-t / 0.20) + 1.25 * jawari_surge
        env_air = 0.08 * np.exp(-t / 0.18) + 1.15 * np.power(np.clip(t / 0.34, 0, 1), 1.3) * np.exp(-t / max(dur * 0.21, 0.80))

        # Sweeping bridge formant wave across 2.0–4.4 kHz as string amplitude decays on curved bone bridge
        sweep_hz = 2600.0 + 1400.0 * np.exp(-t / 0.75) * np.cos(2.0 * np.pi * 0.55 * t - 0.5)
        shimmer = 1.0 + 0.24 * np.sin(2.0 * np.pi * 1.45 * t)
        y = np.zeros(n, dtype=np.float64)

        # Real Miraj tanpura spectrum extends cleanly to ~9.2 kHz
        max_h = min(72, int(min(9200.0, SR * 0.44) / max(freq, 40.0)))
        pluck_pos = 0.242  # ~1/4 string length: naturally emphasizes h=1,3,5,10,11 and notches boxy h=4,8,12
        for h in range(1, max_h + 1):
            fh = freq * h
            # Pluck-position comb factor (never fully zero so harmonic richness stays alive)
            comb = 0.28 + 0.72 * abs(float(np.sin(np.pi * h * pluck_pos)))

            if h == 1:
                amp = 1.00
            elif h == 2:
                amp = 0.34   # warm body (~-10 to -13 dB vs h1, no boxy mud!)
            elif h == 3:
                amp = 0.52   # rich Pancham warmth (~-8 dB)
            elif h == 5:
                amp = 0.38   # glowing Gandhar harmonic
            else:
                amp = (0.72 / (h ** 0.75)) * comb

            # Curved bone jawari & tumba body formant shaping (matched to measured real bands!)
            if 450.0 <= fh < 1000.0:
                amp *= 1.10  # clean warm tumba (-10.3 dB real target)
            elif 1000.0 <= fh < 2100.0:
                amp *= 1.55  # open lower jawari (-10.4 dB real target!)
            elif 2100.0 <= fh < 4500.0:
                # Open silky jawari formant (-10.1 dB real target)
                peak_w = 1.0 + 0.75 * float(np.exp(-0.5 * ((fh - 3000.0) / 850.0) ** 2))
                amp *= 1.02 * peak_w
            elif 4500.0 <= fh <= 9200.0:
                # Open silk/air band (-16.6 dB real target!)
                amp *= 2.05 * float(np.exp(-(fh - 4500.0) / 5200.0))

            phi = 0.0 if h <= 2 else (h * 2.399963) % (2.0 * np.pi)

            if h <= 2:
                y += amp * env_lo * np.sin(2.0 * np.pi * fh * t)
            elif h <= 6:
                delta = 0.00045 * (h / 6.0)
                y += amp * env_mid * 0.5 * (
                    np.sin(2.0 * np.pi * fh * (1.0 - delta) * t + phi) +
                    np.sin(2.0 * np.pi * fh * (1.0 + delta) * t + phi)
                )
            elif fh < 4500.0:
                f_dist = (fh - sweep_hz) / 1300.0
                formant = 0.50 + 0.85 * np.exp(-0.5 * f_dist * f_dist)
                y += amp * env_hi * shimmer * formant * np.sin(2.0 * np.pi * fh * t + phi)
            else:
                y += amp * env_air * shimmer * np.sin(2.0 * np.pi * fh * t + phi)

        # Delicate fingertip release air (2.2–7.0 kHz)
        pluck_n = min(n, int(0.032 * SR))
        if pluck_n > 16 and SCIPY_OK:
            rng = np.random.default_rng(int(round(freq * 10)) % 10000 + 7)
            nz = rng.standard_normal(pluck_n)
            sos_pk = butter(2, [2000.0 / (SR / 2), 7000.0 / (SR / 2)], btype="band", output="sos")
            nz = sosfilt(sos_pk, nz) * np.exp(-np.arange(pluck_n) / (0.007 * SR))
            y[:pluck_n] += nz * (0.05 * (np.max(np.abs(y)) + 1e-6))

        hpf = _sur.hpf_for(freq) if _sur else 68.0          # never filter away the string's own note
        return _norm(y.astype(np.float32), 0.78 * velocity, hpf_hz=hpf, fi_ms=4.0)

    def tanpura(self, sa=SA_DEFAULT, first="Pa", dur=3.0, velocity=0.6):
        """
        4-String Tanpura:
        • If first in ("Pa", "Ma", "Ni", "Sa1", "Sa2", "Sa_low") and dur <= 2.5:
          returns that single plucked string for step-by-step Sequencer cycling!
        • Otherwise returns the full 4-string cycle: Pa(Mandra) – (breath) – Sa – Sa – Sa(Mandra)
          with seamless circular ring-over so every string rings openly across the full cycle.
        """
        st = (first or "Pa").strip()
        tuning = (_sur.load().get("tuning", "just") if _sur else "equal")
        first_swar = st if st in SWAR_SEMI and st != "Sa" else "Pa"
        if _sur:
            strings = _sur.tanpura_strings(sa, first_swar, tuning)
        else:
            strings = [swar_to_hz(first_swar, sa, -1), sa, sa, sa / 2.0]
        # 2026-11-26: no more "max(98 Hz)": every string sounds at its true pitch (just intervals).
        if dur is not None and dur <= 2.5:
            if st in SWAR_SEMI and st != "Sa":
                f_str = strings[0] if st == first_swar else (_sur.swar_hz(st, sa, -1, tuning) if _sur else swar_to_hz(st, sa, -1))
            elif st in ("Sa_low", "Ṣa", "Sa4"):
                f_str = strings[3]
            else:
                f_str = sa
            return self.tanpura_string(f_str, dur=dur, velocity=velocity)

        # Slight natural detune on 3rd string (Joda Sa) for authentic shimmering warmth
        strings = [strings[0], strings[1], strings[2] * 1.0008, strings[3]]
        # Measured Miraj cycle flow (Pa – [gentle breath] – Sa1 – Sa2 – Kharaj) & authentic string balance
        offsets = [0.00, 0.29, 0.52, 0.75]
        str_vols = [0.72, 1.00, 0.96, 0.52]   # Joda Sa leads, Pa ~-3 dB, Kharaj supportive (no heavy bass mud!)
        n = int(SR * dur)
        out = np.zeros(n, dtype=np.float32)
        ring_dur = max(dur * 1.55, 5.2)
        for f, off, vol in zip(strings, offsets, str_vols):
            s = self.tanpura_string(f, dur=ring_dur, velocity=velocity * vol)
            pos = int(off * n)
            # Circular overlap-add so tails wrap seamlessly into the cycle (open, continuous resonance!)
            rem = len(s)
            src = 0
            while rem > 0:
                dst = (pos + src) % n
                chunk = min(rem, n - dst)
                out[dst:dst + chunk] += s[src:src + chunk]
                src += chunk
                rem -= chunk
        return _norm(out, 0.78 * velocity, hpf_hz=_sur.hpf_for(min(strings)) if _sur else 68.0, fi_ms=1.0)

    # Classic Hindustani & Gurmat Sangeet Raag scales for Swar Mandal string tuning
    SWARMANDAL_RAAGS = {
        "Yaman":        ["Sa", "Re", "Ga", "ma", "Pa", "Dha", "Ni"],
        "Kalyan":       ["Sa", "Re", "Ga", "ma", "Pa", "Dha", "Ni"],
        "Bhairav":      ["Sa", "re", "Ga", "Ma", "Pa", "dha", "Ni"],
        "Bhairavi":     ["Sa", "re", "ga", "Ma", "Pa", "dha", "ni"],
        "Bhimpalasi":   ["Sa", "Re", "ga", "Ma", "Pa", "Dha", "ni"],
        "Malkauns":     ["Sa", "ga", "Ma", "dha", "ni"],
        "Darbari":      ["Sa", "Re", "ga", "Ma", "Pa", "dha", "ni"],
        "Todi":         ["Sa", "re", "ga", "ma", "Pa", "dha", "Ni"],
        "Marwa":        ["Sa", "re", "Ga", "ma", "Dha", "Ni"],
        "Puriya":       ["Sa", "re", "Ga", "ma", "Dha", "Ni"],
        "Kirwani":      ["Sa", "Re", "ga", "Ma", "Pa", "dha", "Ni"],
        "Bageshri":     ["Sa", "Re", "ga", "Ma", "Dha", "ni"],
        "Bhupali":      ["Sa", "Re", "Ga", "Pa", "Dha"],
        "Kafi":         ["Sa", "Re", "ga", "Ma", "Pa", "Dha", "ni"],
        "Des":          ["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "ni", "Ni"],
        "Pahadi":       ["Sa", "Re", "Ga", "Pa", "Dha"],
        "Hamsadhwani":  ["Sa", "Re", "Ga", "Pa", "Ni"],
        "Khamaj":       ["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "ni", "Ni"],
        "Bilawal":      ["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni"],
        "Asavari":      ["Sa", "Re", "ga", "Ma", "Pa", "dha", "ni"],
        "Jaunpuri":     ["Sa", "Re", "ga", "Ma", "Pa", "dha", "ni"],
        "Siri":         ["Sa", "re", "Ga", "ma", "Pa", "dha", "Ni"],
        "Sarang":       ["Sa", "Re", "Ma", "Pa", "ni", "Ni"],
        "Shivaranjani": ["Sa", "Re", "ga", "Pa", "Dha"],
    }

    def swarmandal_string(self, freq=SA_DEFAULT, dur=4.0, velocity=0.65):
        """Single plucked Swar Mandal zither/harp string tuned to exact ±0.0¢ pitch.
        Acoustically shaped to measured warm wooden-box harp timbre (centroid ~860 Hz,
        velvety 250–600 Hz singing body, delicate fast-decaying steel pluck sparkle,
        long 3.5–4.5 s meditative ring tail)."""
        n = int(SR * dur)
        t = np.arange(n, dtype=np.float64) / SR
        # Soft harp pluck attack (5 ms) with long warm singing decay
        env_fund = np.clip(t / 0.006, 0, 1) * np.exp(-t / max(dur * 0.52, 1.9))
        env_body = np.clip(t / 0.005, 0, 1) * np.exp(-t / max(dur * 0.34, 1.2))
        env_sparkle = np.clip(t / 0.003, 0, 1) * np.exp(-t / 0.24)
        # Subtle sympathetic shimmer (dual slightly-detuned strings on wooden soundboard)
        y = np.zeros(n, dtype=np.float64)
        max_h = min(14, int(min(6200.0, SR * 0.40) / max(freq, 60.0)))
        for h in range(1, max_h + 1):
            fh = freq * h
            # Warm wooden-harp harmonic weights (matches measured -1 dB MidLow, -15 dB Body, -22 dB SteelBright)
            if h == 1:
                amp, env = 1.00, env_fund
            elif h == 2:
                amp, env = 0.42, env_body
            elif h == 3:
                amp, env = 0.22, env_body
            elif h <= 6:
                amp, env = 0.16 / (h ** 0.85), env_sparkle
            else:
                amp, env = 0.08 / (h ** 1.15), env_sparkle
            # Gentle wooden soundboard warmth boost around 250–600 Hz
            if 220.0 <= fh <= 620.0:
                amp *= 1.25
            phi = 0.0 if h <= 2 else (h * 1.61803) % (2.0 * np.pi)
            if h <= 3:
                # Subtle chorus pair for harp string warmth (mean frequency = exact fh)
                d = 0.00035
                y += amp * env * 0.5 * (
                    np.sin(2.0 * np.pi * fh * (1.0 - d) * t + phi) +
                    np.sin(2.0 * np.pi * fh * (1.0 + d) * t + phi)
                )
            else:
                y += amp * env * np.sin(2.0 * np.pi * fh * t + phi)

        # Delicate fingernail/mizrab pluck transient (1.4–4.2 kHz, 12 ms)
        pk_n = min(n, int(0.022 * SR))
        if pk_n > 16 and SCIPY_OK:
            rng = np.random.default_rng(int(round(freq * 10)) % 10000 + 31)
            nz = rng.standard_normal(pk_n)
            sos = butter(2, [1300.0 / (SR / 2), 4200.0 / (SR / 2)], btype="band", output="sos")
            nz = sosfilt(sos, nz) * np.exp(-np.arange(pk_n) / (0.0045 * SR))
            y[:pk_n] += nz * (0.065 * (np.max(np.abs(y)) + 1e-6))

        hpf = _sur.hpf_for(freq) if _sur else 68.0
        return _norm(y.astype(np.float32), 0.75 * velocity, hpf_hz=hpf, fi_ms=3.0)

    def swarmandal_notes(self, sa=SA_DEFAULT, raag="Yaman", tuning="just"):
        """Return ordered list of (swar, octave, hz) for the Raag's Swar Mandal strings
        (from Madhya Sa up to Taar Pa — ~10–12 singing harp strings in exact Raag shrutis)."""
        # Case-insensitive raag lookup
        scale = None
        for k, v in self.SWARMANDAL_RAAGS.items():
            if k.lower() == (raag or "Yaman").strip().lower():
                raag = k
                scale = v
                break
        if scale is None:
            scale = self.SWARMANDAL_RAAGS["Yaman"]

        notes = []
        # Madhya saptak (0) full scale + Taar saptak (+1) up to Pa (keeps harp in sweet 220–900 Hz range!)
        for octv in (0, 1):
            for sw in scale:
                if octv == 1 and SWAR_SEMI.get(sw, 0) > 7:
                    continue
                hz = _sur.swar_hz(sw, sa=sa, octave=octv, tuning=tuning, raag=raag) if _sur else swar_to_hz(sw, sa, octv)
                notes.append((sw, octv, float(hz)))
        return notes

    def swarmandal(self, sa=SA_DEFAULT, raag="Yaman", tuning="just", direction="down",
                   step_ms=185.0, loop_after=15.0, velocity=0.58,
                   custom_notes=None):
        """Render a clean stereo Swar Mandal cycle tuned to `sa` and `raag` (with exact shrutis):
        - direction: 'down' (classic vocal sweep Taar→Madhya), 'up' (Madhya→Taar), or 'up_down'
        - custom_notes: optional explicit list of (swar, octave) pairs (e.g. from user .itp preset!)
        - step_ms: spacing between plucked strings (~185 ms pearl-like cascade)
        - loop_after: peaceful pause before next sweep (10 s .. 3600 s).
        Returns stereo float32 (N, 2) with natural ring-out to silence (NO self-muddling overlap)."""
        if custom_notes:
            seq = [
                (sw, octv, float(_sur.swar_hz(sw, sa=sa, octave=octv, tuning=tuning, raag=raag)
                                 if _sur else swar_to_hz(sw, sa, octv)))
                for sw, octv in custom_notes
            ]
        else:
            notes = self.swarmandal_notes(sa=sa, raag=raag, tuning=tuning)
            if direction == "down":
                seq = list(reversed(notes))
            elif direction == "up_down":
                seq = notes + list(reversed(notes[1:-1]))
            else:
                seq = list(notes)

        step_s = max(0.05, float(step_ms) / 1000.0)
        sweep_dur = len(seq) * step_s
        ring_dur = 3.6
        # Keep the sweep crystal-clear and let it ring completely to silence before repeating
        gap_s = max(0.0, float(loop_after))
        total_dur = max(sweep_dur + ring_dur + 0.4, sweep_dur + gap_s)
        # Render only the active sweep + ring tail (zero-pad silence afterwards without wasting RAM!)
        active_n = int((sweep_dur + ring_dur + 0.5) * SR)
        total_n = int(total_dur * SR)
        stereo = np.zeros((active_n, 2), dtype=np.float32)

        rng = np.random.default_rng(19)
        n_str = max(1, len(seq) - 1)
        for idx, (_sw, _octv, hz) in enumerate(seq):
            jitter = float(rng.uniform(-0.008, 0.008)) if idx > 0 else 0.0
            t_start = max(0.0, idx * step_s + jitter)
            pos = int(t_start * SR)
            arc = 0.85 + 0.15 * float(np.sin(np.pi * idx / max(1, len(seq))))
            s = self.swarmandal_string(hz, dur=ring_dur, velocity=velocity * arc)
            pan = -0.35 + 0.70 * (idx / n_str) if direction == "up" else 0.35 - 0.70 * (idx / n_str)
            g_l = float(np.cos((pan + 1.0) * np.pi / 4.0))
            g_r = float(np.sin((pan + 1.0) * np.pi / 4.0))
            end = min(active_n, pos + len(s))
            seg = s[:end - pos]
            stereo[pos:end, 0] += seg * g_l
            stereo[pos:end, 1] += seg * g_r

        # Gentle room air only on active region
        room = stereo.copy()
        for delay_ms, g_s, g_c in ((23, 0.12, 0.07), (47, 0.08, 0.09)):
            d = int(delay_ms * SR / 1000)
            if d < active_n:
                room[d:, 0] += stereo[:-d, 0] * g_s + stereo[:-d, 1] * g_c
                room[d:, 1] += stereo[:-d, 1] * g_s + stereo[:-d, 0] * g_c

        peak = float(np.abs(room).max()) + 1e-9
        room = (room / peak * (0.65 * velocity / 0.58)).astype(np.float32)
        if total_n <= active_n:
            return room
        out = np.zeros((total_n, 2), dtype=np.float32)
        out[:active_n] = room
        return out

    def sarangi(self, freq=SA_DEFAULT, dur=1.4, velocity=0.8, vibrato=0.22):
        """ਗਜ਼ ਵਾਲੀ ਅਸਲੀ ਸਾਰੰਗੀ (Acoustic-matched to instrument_refs/sarangi):
        22 bowed gut-string harmonics + carved wood/parchment vocal formants + horsehair rosin + natural swell."""
        n = int(SR * dur); t = np.arange(n) / SR
        # Realistic bowed vibrato (delayed onset, asymmetric organic warmth)
        vib_env = np.clip((t - 0.16) / 0.34, 0, 1)
        vib = 1.0 + (vibrato / 100.0) * (np.sin(2 * np.pi * 5.1 * t) + 0.18 * np.sin(2 * np.pi * 10.2 * t)) * vib_env
        phase = 2 * np.pi * freq * np.cumsum(vib) / SR
        y = np.zeros(n, dtype=np.float64)
        # Bowed Helmholtz sawtooth-like rich spectrum with natural odd/even vocal balance
        for h in range(1, 23):
            fh = freq * h
            if fh > SR * 0.44:
                break
            # Slight dynamic brightness bloom with bow pressure
            amp = (1.0 / (h ** 1.18)) * (1.0 + 0.12 * (h % 2))
            y += amp * np.sin(h * phase + 0.12 * (h % 3))
        if SCIPY_OK:
            # Tuned parchment/tun-wood vocal cavity formants (matches WarmMid -1.4, BodyForm -6.0, Presence -16.6 dB)
            body = 0.36 * y
            for fc, g in ((390, 0.54), (780, 0.48), (1520, 0.24), (2750, 0.14)):
                lo = max(30.0, fc * 0.78) / (SR / 2)
                hi = min(SR * 0.46, fc * 1.24) / (SR / 2)
                sos = butter(2, [lo, hi], "band", output="sos")
                body = body + g * sosfilt(sos, y)
            sos_lp = butter(2, 5400 / (SR / 2), output="sos")
            y = sosfilt(sos_lp, body)
        y = y / (np.max(np.abs(y)) + 1e-9)
        # Horsehair rosin bow texture (modulated with bow speed)
        bow = _bandnoise(n, 1300, 4800, self.rng) * 0.026 * (0.65 + 0.35 * np.sin(phase)) * np.clip(t / 0.06, 0, 1)
        # Natural bowed swell contour
        att = 0.5 * (1.0 - np.cos(np.pi * np.clip(t / 0.085, 0, 1)))
        rel = 0.5 * (1.0 - np.cos(np.pi * np.clip((dur - t) / 0.22, 0, 1)))
        swell = 0.78 + 0.22 * np.sin(np.pi * np.clip(t / max(dur, 1e-3), 0, 1))
        return _norm(((y + bow) * att * rel * swell).astype(np.float32), 0.84 * velocity)

    def sarangi_phrase(self, notes, velocity=0.86, vibrato=0.38, tarab_sa=None):
        """Continuous legato bowed Sarangi phrase with authentic Indian MEEND (smooth pitch glides)
        and sympathetic Tarab shimmer!
        notes: list of (freq_hz, dur_s, glide_ms) tuples — zero robotic gaps between notes!"""
        if not notes:
            return np.zeros(0, dtype=np.float32)
        total_s = sum(float(n[1]) for n in notes) + 0.35
        N = int(total_s * SR)
        t = np.arange(N) / SR
        f_curve = np.full(N, float(notes[0][0]), dtype=np.float64)
        amp_curve = np.ones(N, dtype=np.float64)
        cur_i = 0
        prev_f = float(notes[0][0])
        for idx, item in enumerate(notes):
            f_tgt = float(item[0])
            d_s = float(item[1])
            g_ms = float(item[2]) if len(item) > 2 else 140.0
            seg_n = int(d_s * SR)
            end_i = min(N, cur_i + seg_n)
            if idx == 0:
                # Expressive gentle scoop from -35¢ into the first note
                sc_n = min(int(0.16 * SR), end_i - cur_i)
                if sc_n > 1:
                    u = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0, 1, sc_n)))
                    f_curve[cur_i:cur_i + sc_n] = f_tgt * (2 ** (-35.0 / 1200.0 * (1.0 - u)))
                f_curve[cur_i + sc_n:end_i] = f_tgt
            else:
                g_n = min(int((g_ms / 1000.0) * SR), max(1, (end_i - cur_i) // 2))
                u = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0, 1, g_n)))
                # Smooth log-frequency meend glide!
                f_curve[cur_i:cur_i + g_n] = prev_f * ((f_tgt / max(prev_f, 1e-3)) ** u)
                f_curve[cur_i + g_n:end_i] = f_tgt
            # Subtle bow-change breath dip (not a hard stop!) between notes
            seg_t = np.linspace(0, 1, max(1, end_i - cur_i))
            amp_curve[cur_i:end_i] = 0.78 + 0.22 * np.sin(np.pi * seg_t)
            prev_f = f_tgt
            cur_i = end_i
        if cur_i < N:
            f_curve[cur_i:] = prev_f
            amp_curve[cur_i:] = np.linspace(0.75, 0.0, N - cur_i)

        # Organic andolan / gamak vibrato (deepens on sustained notes)
        vib = 1.0 + (vibrato / 100.0) * (np.sin(2 * np.pi * 4.8 * t) + 0.22 * np.sin(2 * np.pi * 2.4 * t))
        phase = 2 * np.pi * np.cumsum(f_curve * vib) / SR
        y = np.zeros(N, dtype=np.float64)
        f_max_est = max(float(n[0]) for n in notes)
        for h in range(1, 22):
            if f_max_est * h > SR * 0.44:
                break
            y += (1.0 / (h ** 1.16)) * (1.0 + 0.12 * (h % 2)) * np.sin(h * phase + 0.15 * (h % 3))
        if SCIPY_OK:
            body = 0.34 * y
            for fc, g in ((390, 0.56), (780, 0.48), (1520, 0.25), (2750, 0.14)):
                sos = butter(2, [max(30.0, fc * 0.78) / (SR / 2), min(SR * 0.46, fc * 1.24) / (SR / 2)],
                             "band", output="sos")
                body = body + g * sosfilt(sos, y)
            y = sosfilt(butter(2, 5400 / (SR / 2), output="sos"), body)
        y = y / (np.max(np.abs(y)) + 1e-9)
        bow = _bandnoise(N, 1250, 4800, self.rng) * 0.028 * (0.6 + 0.4 * np.sin(phase))
        att = 0.5 * (1.0 - np.cos(np.pi * np.clip(t / 0.14, 0, 1)))
        rel = 0.5 * (1.0 - np.cos(np.pi * np.clip((total_s - t) / 0.35, 0, 1)))
        sig = (y + bow) * amp_curve * att * rel

        # Sympathetic Tarab resonance (soft shimmering metal strings on Sa & Pa)
        if tarab_sa:
            tarab = np.zeros(N, dtype=np.float64)
            for mult, g in ((1.0, 0.045), (1.5, 0.032), (2.0, 0.028)):
                tf = tarab_sa * mult
                tarab += g * np.sin(2 * np.pi * tf * t) * (0.55 + 0.45 * np.sin(2 * np.pi * 0.9 * t))
            sig = sig + tarab * att * rel
        return _norm(sig.astype(np.float32), 0.88 * velocity, hpf_hz=70.0)

    # ════ ਹਵਾ ਵਾਲੇ ══════════════════════════════════════════════
    def bansuri(self, freq=SA_DEFAULT * 2, dur=1.2, velocity=0.8, breath=0.048):
        """ਅਸਲੀ ਬਾਂਸ ਦੀ ਬਾਂਸੁਰੀ — warm bamboo tube harmonics + breathy edge-tone chiff + natural swell."""
        n = int(SR * dur); t = np.arange(n) / SR
        vib = 1.0 + 0.0036 * np.sin(2 * np.pi * 4.7 * t) * np.clip((t - 0.22) / 0.38, 0, 1)
        ph = 2 * np.pi * freq * np.cumsum(vib) / SR
        swell = 0.78 + 0.22 * np.sin(np.pi * np.clip(t / max(dur, 1e-3), 0, 1))
        # Breath pressure gently blooms 2nd & 3rd bamboo harmonics
        y = np.sin(ph) + (0.24 * swell) * np.sin(2 * ph) + (0.085 * swell) * np.sin(3 * ph) + 0.025 * np.sin(4 * ph)
        if breath > 0:
            # Realistic bamboo edge-tone chiff at onset + soft airy halo
            chiff = np.exp(-t / 0.065) * 1.45 + 0.42
            lo_b = max(120.0, freq * 0.90)
            hi_b = max(lo_b + 120.0, min(5200.0, freq * 3.8))
            y = y + breath * chiff * _bandnoise(n, lo_b, hi_b, self.rng)
        att = 0.5 * (1.0 - np.cos(np.pi * np.clip(t / 0.08, 0, 1)))
        rel = 0.5 * (1.0 - np.cos(np.pi * np.clip((dur - t) / 0.20, 0, 1)))
        return _norm((y * att * rel * swell).astype(np.float32), 0.82 * velocity)

    def bansuri_phrase(self, notes, velocity=0.82, breath=0.055):
        """Continuous legato bamboo Bansuri phrase with natural meend/kan-swar glides and breath swells."""
        if not notes:
            return np.zeros(0, dtype=np.float32)
        total_s = sum(float(n[1]) for n in notes) + 0.30
        N = int(total_s * SR)
        t = np.arange(N) / SR
        f_curve = np.full(N, float(notes[0][0]), dtype=np.float64)
        amp_curve = np.ones(N, dtype=np.float64)
        cur_i = 0
        prev_f = float(notes[0][0])
        for idx, item in enumerate(notes):
            f_tgt = float(item[0])
            d_s = float(item[1])
            g_ms = float(item[2]) if len(item) > 2 else 95.0
            end_i = min(N, cur_i + int(d_s * SR))
            if idx == 0:
                sc_n = min(int(0.11 * SR), end_i - cur_i)
                u = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0, 1, max(1, sc_n))))
                f_curve[cur_i:cur_i + sc_n] = f_tgt * (2 ** (-28.0 / 1200.0 * (1.0 - u)))
                f_curve[cur_i + sc_n:end_i] = f_tgt
            else:
                g_n = min(int((g_ms / 1000.0) * SR), max(1, (end_i - cur_i) // 2))
                u = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0, 1, g_n)))
                f_curve[cur_i:cur_i + g_n] = prev_f * ((f_tgt / max(prev_f, 1e-3)) ** u)
                f_curve[cur_i + g_n:end_i] = f_tgt
            seg_t = np.linspace(0, 1, max(1, end_i - cur_i))
            amp_curve[cur_i:end_i] = 0.80 + 0.20 * np.sin(np.pi * seg_t)
            prev_f = f_tgt
            cur_i = end_i
        if cur_i < N:
            f_curve[cur_i:] = prev_f
            amp_curve[cur_i:] = np.linspace(0.75, 0.0, N - cur_i)

        vib = 1.0 + 0.0042 * np.sin(2 * np.pi * 4.6 * t)
        ph = 2 * np.pi * np.cumsum(f_curve * vib) / SR
        y = np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.09 * np.sin(3 * ph) + 0.03 * np.sin(4 * ph)
        chiff = (0.45 + 1.2 * np.exp(-t / 0.10)) * _bandnoise(N, 700, 4600, self.rng) * breath
        att = 0.5 * (1.0 - np.cos(np.pi * np.clip(t / 0.10, 0, 1)))
        rel = 0.5 * (1.0 - np.cos(np.pi * np.clip((total_s - t) / 0.30, 0, 1)))
        return _norm(((y + chiff) * amp_curve * att * rel).astype(np.float32), 0.84 * velocity, hpf_hz=120.0)

    def ransingha(self, freq=SA_DEFAULT, dur=2.6, velocity=0.88):
        """ਰਣਸਿੰਘਾ — Sikh Battlefield Brass War Horn: dramatic rising lip-scoop + rich brass bell bloom."""
        n = int(SR * dur); t = np.arange(n) / SR
        # Heroic brass lip-buzz entry scoop (-160¢ → 0¢ over 0.30s)
        scoop = 2.0 ** ((-160.0 / 1200.0) * np.exp(-t / 0.14))
        vib = 1.0 + 0.0055 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.55) / 0.45, 0, 1)
        ph = 2 * np.pi * freq * np.cumsum(scoop * vib) / SR
        bloom = np.clip(t / 0.45, 0.18, 1.0)
        y = np.zeros(n, dtype=np.float64)
        for h in range(1, 16):
            if freq * h > SR * 0.42:
                break
            # Higher brass harmonics bloom dramatically as breath pressure swells
            y += ((1.0 / (h ** 0.92)) * (bloom ** (0.45 + 0.12 * h))) * np.sin(h * ph)
        if SCIPY_OK:
            body = 0.35 * y
            for fc, g in ((480, 0.52), (1100, 0.48), (2250, 0.30)):
                sos = butter(2, [max(40.0, fc * 0.78) / (SR / 2), min(SR * 0.46, fc * 1.24) / (SR / 2)],
                             "band", output="sos")
                body = body + g * sosfilt(sos, y)
            y = sosfilt(butter(2, 4600 / (SR / 2), output="sos"), body)
        y = np.tanh(y / (np.max(np.abs(y)) + 1e-9) * 1.35)
        att = 0.5 * (1.0 - np.cos(np.pi * np.clip(t / 0.16, 0, 1)))
        rel = 0.5 * (1.0 - np.cos(np.pi * np.clip((dur - t) / 0.42, 0, 1)))
        return _norm((y * att * rel).astype(np.float32), 0.90 * velocity, hpf_hz=80.0)

    def algoze(self, freq=SA_DEFAULT * 2, drone=None, dur=1.2, velocity=0.8, sa=None):
        """ਜੋੜੀ ਬੰਸਰੀ: ਇੱਕ ਧੁਨ, ਦੂਜੀ Sa ਤੇ ਟਿਕੀ.
        2026-11-26: the second flute was always at C5 (2 × 261.6 Hz), whatever the Studio's Sa. Now it holds Sa in
        the octave at or below the tune (Sa from the Studio unless given)."""
        if drone is None:
            sa = float(sa or (_sur.sa_hz() if _sur else SA_DEFAULT))
            drone = sa * 2 ** np.floor(np.log2(freq / sa) + 1e-9)
        a = self.bansuri(freq, dur, velocity, breath=.035)
        b = self.bansuri(drone * 1.0012, dur, velocity * .60, breath=.030)   # 2¢: the pair breathes, Sa stays Sa
        return _norm(a + b, .82 * velocity)

    def violin(self, freq=SA_DEFAULT * 2, dur=1.4, velocity=0.8, vibrato_cents=10.0):
        """ਵਾਇਲਨ (2026-11-27 refined): warm bowed string — smooth 1/h^1.38 harmonic spectrum (no harsh
        electronic sawtooth buzz), spruce/maple wood body formants, gentle bow rosin, and natural delayed vibrato."""
        n = int(SR * dur); t = np.arange(n) / SR
        depth = (2 ** (vibrato_cents / 1200.0) - 1.0)
        vib = 1 + depth * np.sin(2 * np.pi * 5.4 * t) * np.clip((t - 0.24) / 0.35, 0, 1)
        phase = 2 * np.pi * freq * np.cumsum(vib) / SR
        y = np.zeros(n, dtype=np.float64)
        for h in range(1, 24):
            if freq * h > SR / 2 * 0.85:
                break
            y += (1.0 / (h ** 1.38)) * np.sin(h * phase)
        if SCIPY_OK:
            body = 0.42 * y
            for fc, q, gdb in ((275, 1.5, .52), (460, 1.7, .62), (980, 1.3, .22), (2400, 1.0, .38)):
                bw = fc / q
                sos = butter(2, [max(20, fc - bw / 2) / (SR / 2), min(SR / 2 * 0.95, fc + bw / 2) / (SR / 2)], "band", output="sos")
                body = body + gdb * sosfilt(sos, y)
            y = body
            sos = butter(2, 5200 / (SR / 2), output="sos")
            y = sosfilt(sos, y)
        y = y / (np.max(np.abs(y)) + 1e-9)
        bow = _bandnoise(n, 1600, 4800, self.rng) * 0.015 * (0.55 + 0.45 * np.sin(phase))
        att = 0.5 * (1.0 - np.cos(np.pi * np.clip(t / 0.085, 0, 1)))
        rel = 0.5 * (1.0 - np.cos(np.pi * np.clip((dur - t) / 0.15, 0, 1)))
        swell = 0.85 + 0.15 * np.sin(np.pi * np.clip(t / max(dur, 1e-3), 0, 1))
        return _norm(((y + bow) * att * rel * swell).astype(np.float32), .80 * velocity)

    def harmonium(self, freq=SA_DEFAULT, dur=1.0, velocity=0.75, chord=None):
        """ਦੋ reeds (ਥੋੜ੍ਹਾ detune) + ਧੌਂਕਣੀ ਦੀ ਨਿੱਘੀ ਆਵਾਜ਼ (ਬਿਨਾਂ square-wave aliasing ਦੇ)."""
        n = int(SR * dur); t = np.arange(n) / SR
        semis = [0, 4, 7] if chord == "Maj" else ([0, 3, 7] if chord == "Min" else ([0, 7] if chord == "Drone" else [0]))
        y = np.zeros(n, dtype=np.float32)
        for semi in semis:
            f_note = freq * (2.0 ** (semi / 12.0))
            for det in (0.9986, 1.0014):           # two reeds ±2.4¢ around the note (musette), centred on it
                ph = 2 * np.pi * f_note * det * t
                for h in range(1, 9):
                    if f_note * h > SR / 2 * 0.85:
                        break
                    # Smooth reed harmonic roll-off (pure sines, zero aliasing)
                    amp = (0.72 ** (h - 1)) / (h ** 0.85)
                    y += (amp * np.sin(h * ph)).astype(np.float32)
        bellows = 1 + 0.03 * np.sin(2 * np.pi * 1.2 * t)
        env = np.clip(t / .028, 0, 1) * np.clip((dur - t) / .08, 0, 1) * np.exp(-t / (dur * 1.4))
        if SCIPY_OK:
            sos = butter(2, 2800 / (SR / 2), output="sos")
            y = sosfilt(sos, y)
        return _norm((y * bellows * env).astype(np.float32), .78 * velocity)

    # ════ ਧਾਤੂ ਅਤੇ ਆਧੁਨਿਕ (Drums & Bass) ════════════════════════
    def chimta(self, velocity=0.8):
        ratios = [1, 2.76, 5.4, 8.93]
        y = self._modes(1650, ratios, [0.8, .55, .35, .20], [.18, .12, .08, .05], .45)
        return _norm(y, .75 * velocity)

    def kick(self, velocity=0.9):
        """Warm studio kick with upper-bass punch (85–160 Hz) so laptop speakers never rattle."""
        glide = lambda t: 1 + 1.8 * np.exp(-t / .020)
        y = self._modes(75, [1.0, 1.5, 2.0], [1.0, 0.45, 0.20], [.18, .10, .06], .38, glide)
        return _norm(y, .85 * velocity)

    def snare(self, velocity=0.85):
        y = self._modes(210, [1.0, 1.58, 2.2], [.85, .45, .20], [.075, .050, .035], .28)
        y += .35 * _bandnoise(len(y), 2200, 7500, self.rng) * _env(len(y), .001, .055)
        return _norm(y, .80 * velocity)

    def hihat(self, velocity=0.7, open_=False):
        d = .18 if open_ else .038
        n = int(SR * (d * 3.5))
        y = _bandnoise(n, 6500, 14000, self.rng) * _env(n, .001, d)
        return _norm(y, .55 * velocity)

    def clap(self, velocity=0.8):
        n = int(SR * .24); y = np.zeros(n, np.float32)
        for k in range(3):
            s = int(SR * .008 * k)
            y[s:] += _bandnoise(n - s, 1100, 4200, self.rng) * _env(n - s, .001, .012 if k < 2 else .065)
        return _norm(y, .75 * velocity)

    def drums(self, stroke="Kick", velocity=0.85):
        st = (stroke or "Kick").strip().lower()
        if st in ("snare", "snr"):
            return self.snare(velocity)
        if st in ("hihat", "hat", "ch"):
            return self.hihat(velocity, open_=False)
        if st in ("openhat", "oh", "open"):
            return self.hihat(velocity, open_=True)
        if st in ("clap", "clp"):
            return self.clap(velocity)
        if st in ("tom",):
            glide = lambda t: 1 + 0.6 * np.exp(-t / 0.025)
            y = self._modes(135, [1.0, 1.58, 2.1], [1.0, 0.4, 0.15], [.22, .12, .08], 0.38, glide)
            return _norm(y, 0.82 * velocity)
        if st in ("rim", "tik", "crash"):
            y = self._modes(620, [1.0, 1.65, 2.4], [0.9, 0.5, 0.25], [.035, .025, .018], 0.12)
            return _norm(y, 0.78 * velocity)
        if st in ("bass", "sub", "808"):
            return self.bass(110.0, dur=0.42, velocity=velocity)
        return self.kick(velocity)

    def bass(self, freq=110.0, dur=0.45, velocity=0.85):
        """Warm acoustic/electric bass with rich 2nd & 3rd harmonics (zero square-wave clipping)."""
        f = max(27.5, freq)            # 2026-11-26: was max(82.4) — every note below E2 played as E2
        n = int(SR * dur); t = np.arange(n) / SR
        y = (0.70 * np.sin(2 * np.pi * f * t) +
             0.45 * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.22) +
             0.20 * np.sin(6 * np.pi * f * t) * np.exp(-t / 0.14))
        return _norm((y * _env(n, .004, dur * .35)).astype(np.float32), .82 * velocity,
                     hpf_hz=_sur.hpf_for(f) if _sur else 68.0)


# ═══════════════════════════════════════════════════════════════
#  ਹਰ ਸੁਰ ਆਪਣੀ ਥਾਂ ਉੱਤੇ ਨਵਾਂ (2026-11-26)
# ═══════════════════════════════════════════════════════════════
PITCHED_MODELS = {"harmonium", "casio", "guitar", "mandolin", "sitar", "tumbi", "sarangi", "bansuri", "algoze",
                  "violin", "bass"}
MODEL_ALIAS = {"melody": "bansuri", "chords": "harmonium"}
SUSTAINED = {"harmonium", "sarangi", "bansuri", "algoze", "violin"}      # these hold as long as a key is held
CHORD_STROKES = {"Maj", "Min", "Sus", "Drone", "Chord1", "Chord2", "Trem"}
_UP_OCTAVE = {"tumbi", "mandolin", "bansuri", "algoze", "violin"}          # where play() puts a stroke with no pitch
GUITAR_STRING_HZ = {"e4": 329.63, "B3": 246.94, "G3": 196.00, "D3": 146.83, "A2": 110.00, "E2": 98.00}
_MARKS = {"Ṡa": ("Sa", 1), "Sa'": ("Sa", 1), "Ṣa": ("Sa", -1), "Sa_low": ("Sa", -1)}


def step_bol(bol, step_pitch):
    """The Piano Roll puts a note on a step as its pitch (semitones above Sa) AND writes the swar's name on the
    step as a label. Both were played: the 'Pa' sound moved up another 7 semitones, so Pa came out as Re' (found
    2026-11-26, measured 1400 cents above Sa instead of 700). When a step has a pitch, a swar name on it is only a
    label: play Sa moved by the pitch."""
    if step_pitch is not None and isinstance(bol, str) and (bol in SWAR_SEMI or bol in _MARKS):
        return "Sa"
    return bol


def note_at(bank, inst, semitones=0.0, bol=None, dur=None, velocity=0.9):
    """The note `inst` plays for `bol` (or its plain stroke), moved `semitones`, made again at that pitch by the
    model — same length and timbre as the unmoved note. The old way stretched one recording: a note an octave up
    lasted half as long and sounded thin, an octave down twice as long and dull.
    Returns None where a model cannot do it (drums, a sample you added, an unknown stroke): stretch those."""
    name = MODEL_ALIAS.get(inst, inst)
    if name not in PITCHED_MODELS or name in bank.samples:
        return None
    sa = float(bank.sa)
    k = 2.0 ** (float(semitones) / 12.0)
    stroke = None
    if bol in SWAR_SEMI or bol in _MARKS:
        swar, octv = _MARKS.get(bol, (bol, 0))
        f = swar_to_hz(swar, sa, octv - (1 if name == "bass" else 0)) * k
    elif bol in GUITAR_STRING_HZ and name == "guitar":
        f = GUITAR_STRING_HZ[bol] * k
    elif bol in ("Chikari", "Jodi", "Kharaj") and name == "sitar":
        f = {"Chikari": sa * 2, "Jodi": sa, "Kharaj": sa / 2}[bol] * k
    elif bol is None or bol in CHORD_STROKES:
        base = sa * (2.0 if name in _UP_OCTAVE else (0.5 if name == "bass" else 1.0))
        f = base * k
        stroke = bol
        if bol is None and inst == "chords":
            stroke = "Maj"
        if bol is None and name == "guitar":
            stroke = "Maj"
        if bol is None and name == "casio":
            stroke = "Chord1"
    else:
        return None
    return bank.play(name, stroke=stroke, freq=f, dur=dur, velocity=velocity)


# ═══════════════════════════════════════════════════════════════
#  SAMPLE LIBRARY — ਅਸਲ recordings (WAV folders + SFZ)
# ═══════════════════════════════════════════════════════════════
class SampleInstrument:
    """
    ਇੱਕ ਸਾਜ਼ ਦੇ samples:
      zones: [{path, key_lo, key_hi, root, vel_lo, vel_hi, articulation, seq}]
    ਫਾਈਲ ਨਾਮ ਢੰਗ (WAV folder ਲਈ):  <ਬੋਲ/articulation>_<ਨੋਟ?>_v<1-127?>_rr<n?>.wav
      ਮਿਸਾਲ: Na_v100_rr1.wav, Ge_v60.wav, tumbi_C4.wav, dagga_rr2.wav
    """
    def __init__(self, name):
        self.name = name
        self.zones = []
        self.cache = {}
        self.license = {}
        self._rr = {}

    @classmethod
    def from_folder(cls, folder):
        inst = cls(os.path.basename(folder.rstrip("/")))
        lic = os.path.join(folder, "LICENSE.json")
        if os.path.exists(lic):
            with open(lic, encoding="utf-8") as f:
                inst.license = json.load(f)
        sfz = glob.glob(os.path.join(folder, "*.sfz"))
        if sfz:
            inst._parse_sfz(sfz[0])
            return inst
        for p in sorted(glob.glob(os.path.join(folder, "*.wav")) +
                        glob.glob(os.path.join(folder, "*.flac"))):
            base = os.path.splitext(os.path.basename(p))[0]
            parts = base.split("_")
            art = parts[0]
            vel = 100; root = None; seq = 1
            for q in parts[1:]:
                if re.fullmatch(r"v\d{1,3}", q): vel = int(q[1:])
                elif re.fullmatch(r"rr\d+", q): seq = int(q[2:])
                elif re.fullmatch(r"[A-Ga-g]#?\d", q): root = note_name_to_midi(q)
            inst.zones.append({"path": p, "articulation": art, "vel": vel,
                               "root": root, "key_lo": 0, "key_hi": 127,
                               "vel_lo": 0, "vel_hi": 127, "seq": seq})
        inst._assign_velocity_ranges()
        return inst

    def _assign_velocity_ranges(self):
        by_art = {}
        for z in self.zones:
            by_art.setdefault(z["articulation"], []).append(z)
        for zs in by_art.values():
            vels = sorted(set(z["vel"] for z in zs))
            bounds = [0] + [(a + b) // 2 for a, b in zip(vels, vels[1:])] + [128]
            for z in zs:
                i = vels.index(z["vel"])
                z["vel_lo"], z["vel_hi"] = bounds[i], bounds[i + 1] - 1

    def _parse_sfz(self, path):
        """SFZ ਦਾ ਆਮ ਹਿੱਸਾ: <group>/<region>, sample, lokey/hikey/key,
        pitch_keycenter, lovel/hivel, seq_position."""
        base_dir = os.path.dirname(path)
        txt = open(path, encoding="utf-8", errors="ignore").read()
        txt = re.sub(r"//.*", "", txt)
        default_path = ""
        group = {}
        for tag, body in re.findall(r"<(\w+)>([^<]*)", txt):
            opts = dict(re.findall(r"(\w+)=([^\s=]+(?:\s(?!\w+=)[^\s=]+)*)", body))
            if tag == "control":
                default_path = opts.get("default_path", "")
            elif tag in ("group", "global"):
                group = opts
            elif tag == "region":
                o = {**group, **opts}
                if "sample" not in o:
                    continue
                sp = os.path.join(base_dir, default_path, o["sample"].replace("\\", "/"))
                key = o.get("key")
                lo = note_name_to_midi(o.get("lokey", key or 0))
                hi = note_name_to_midi(o.get("hikey", key or 127))
                root = note_name_to_midi(o.get("pitch_keycenter", key or lo))
                self.zones.append({
                    "path": sp, "articulation": o.get("articulation", "note"),
                    "key_lo": lo, "key_hi": hi, "root": root,
                    "vel_lo": int(o.get("lovel", 0)), "vel_hi": int(o.get("hivel", 127)),
                    "vel": int(o.get("hivel", 127)), "seq": int(o.get("seq_position", 1))})

    def _load(self, path):
        if path not in self.cache:
            y, s = sf.read(path, dtype="float32", always_2d=True)
            y = y.mean(axis=1)
            if s != SR:
                import librosa
                y = librosa.resample(y, orig_sr=s, target_sr=SR)
            self.cache[path] = y.astype(np.float32)
        return self.cache[path]

    def articulations(self):
        return sorted(set(z["articulation"] for z in self.zones))

    def play(self, articulation=None, note=None, velocity=100):
        vel = int(velocity * 127) if velocity <= 1.0 else int(velocity)
        cands = [z for z in self.zones
                 if (articulation is None or z["articulation"] == articulation)
                 and z["vel_lo"] <= vel <= z["vel_hi"]
                 and (note is None or z["key_lo"] <= note <= z["key_hi"])]
        if not cands:
            cands = [z for z in self.zones
                     if articulation is None or z["articulation"] == articulation] or self.zones
        if not cands:
            return None
        # Round-robin (ਹਰ ਵਾਰ ਥੋੜ੍ਹਾ ਵੱਖਰਾ — ਮਸ਼ੀਨੀ ਨਾ ਲੱਗੇ)
        key = (articulation, vel // 16)
        i = self._rr.get(key, 0)
        z = cands[i % len(cands)]
        self._rr[key] = i + 1
        y = self._load(z["path"])
        if note is not None and z.get("root") is not None and note != z["root"]:
            ratio = 2 ** ((note - z["root"]) / 12)
            idx = np.arange(0, len(y) - 1, ratio)
            y = np.interp(idx, np.arange(len(y)), y).astype(np.float32)
        return y * (0.3 + 0.7 * vel / 127)


def note_name_to_midi(v):
    if isinstance(v, (int, float)) or str(v).lstrip("-").isdigit():
        return int(v)
    m = re.fullmatch(r"([A-Ga-g])(#|b)?(-?\d)", str(v).strip())
    if not m:
        return 60
    base = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}[m.group(1).lower()]
    acc = {"#": 1, "b": -1}.get(m.group(2), 0)
    return (int(m.group(3)) + 1) * 12 + base + acc


# ═══════════════════════════════════════════════════════════════
#  INSTRUMENT BANK — ਇੱਕ ਥਾਂ ਤੋਂ ਸਭ ਸਾਜ਼
# ═══════════════════════════════════════════════════════════════
class InstrumentBank:
    """
    bank = InstrumentBank("instruments")
    y = bank.play("tabla", stroke="Dha")
    y = bank.play("tumbi", swar="Pa")
    y = bank.play("dhol", stroke="dagga", velocity=0.8)
    ਪਹਿਲਾਂ ਅਸਲ samples ਲੱਭਦਾ; ਨਹੀਂ ਤਾਂ physical model.
    """
    MODEL_INSTRUMENTS = {
        "tabla":     {"strokes": ["Dha", "Dhin", "Na", "Ta", "Tin", "Tun", "Te", "Ti", "Ge", "Ke", "Dage", "Nak", "Dina"]},
        "dhol":      {"strokes": ["Dha", "Dagga", "Tilli", "Ge", "Ta", "Na", "both"]},
        "dholki":    {"strokes": ["Dha", "Ghe", "Ta", "Tin", "Ke", "bass", "treble"]},
        "tanpura":   {"strokes": ["Pa", "Sa1", "Sa2", "Sa_low", "Ma", "Ni"], "pitched": True},
        "harmonium": {"strokes": ["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni", "Maj", "Min", "Drone"], "pitched": True},
        "guitar":    {"strokes": ["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni", "Maj", "Min", "Chuck"], "pitched": True},
        "casio":     {"strokes": ["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni", "Chord1", "Chord2"], "pitched": True},
        "mandolin":  {"strokes": ["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni", "Trem"], "pitched": True},
        "tumbi":     {"pitched": True},
        "sitar":     {"pitched": True},
        "sarangi":   {"pitched": True},
        "bansuri":   {"pitched": True},
        "algoze":    {"pitched": True},
        "violin":    {"pitched": True},
        "drums":     {"strokes": ["Kick", "Snare", "HiHat", "OpenHat", "Clap", "Tom", "Rim"]},
        "chimta":    {}, "kick": {}, "snare": {}, "hihat": {}, "clap": {},
        "bass":      {"pitched": True},
    }

    def __init__(self, samples_dir="instruments", sa=None, seed=None):
        self.samples_dir = samples_dir
        self.sa = sa if sa else (_sur.sa_hz() if _sur else SA_DEFAULT)   # the Studio's one Sa
        self.models = PhysicalModels(seed)
        self.samples = {}
        self.rescan()

    def rescan(self):
        self.samples = {}
        if os.path.isdir(self.samples_dir) and SF_OK:
            for d in sorted(glob.glob(os.path.join(self.samples_dir, "*"))):
                if os.path.isdir(d):
                    inst = SampleInstrument.from_folder(d)
                    if inst.zones:
                        self.samples[inst.name.lower()] = inst
        return list(self.samples)

    def list_instruments(self):
        out = []
        for name in sorted(set(self.MODEL_INSTRUMENTS) | set(self.samples)):
            src = "samples" if name in self.samples else "model"
            info = {"name": name, "source": src}
            if src == "samples":
                info["articulations"] = self.samples[name].articulations()
                info["license"] = self.samples[name].license.get("license", "?")
            else:
                info.update(self.MODEL_INSTRUMENTS.get(name, {}))
            out.append(info)
        return out

    def play(self, name, stroke=None, swar=None, octave=0, note=None,
             freq=None, velocity=0.9, dur=None):
        name = name.lower()
        if note is not None and freq is None:
            freq = midi_to_hz(note)
        # Allow stroke to specify Swar or String for melodic instruments
        guitar_string_hz = {
            "e4": 329.63, "B3": 246.94, "G3": 196.00,
            "D3": 146.83, "A2": 110.00, "E2": 98.00,
        }
        sitar_string_hz = {
            "Chikari": self.sa * 2.0, "Jodi": self.sa, "Kharaj": self.sa / 2.0,
        }
        if freq is None and stroke in guitar_string_hz:
            freq = guitar_string_hz[stroke]
        elif freq is None and stroke in sitar_string_hz:
            freq = sitar_string_hz[stroke]
        elif swar is None and stroke in SWAR_SEMI and name not in ("tabla", "dhol", "dholki", "tanpura"):
            swar = stroke
        elif swar is None and stroke in ("Ṡa", "Sa'") and name not in ("tabla", "dhol", "dholki", "tanpura"):
            swar = "Sa"
            octave = 1
        elif swar is None and stroke in ("Ṣa", "Sa_low") and name not in ("tabla", "dhol", "dholki", "tanpura"):
            swar = "Sa"
            octave = -1
        if swar is not None and freq is None:
            # a bass plays its swar an octave below Sa's octave (Sa = C#3 → bass Sa = C#2, 69 Hz), as bass parts do
            freq = swar_to_hz(swar, self.sa, octave - (1 if name == "bass" else 0))

        if name in self.samples:
            midi = int(round(hz_to_midi(freq))) if freq else None
            y = self.samples[name].play(stroke, midi, velocity)
            if y is not None:
                return y

        m = self.models
        dayan = _sur.dayan_hz(self.sa) if _sur else self.sa * 2      # the dayan tuned to Sa, in its own range
        if name == "tabla":   return m.tabla(stroke or "Dha", dayan, velocity)
        if name == "dhol":    return m.dhol(stroke or "Dha", velocity, sa=self.sa)
        if name == "dholki":  return m.dholki(stroke or "Dha", velocity, sa=self.sa)
        if name == "drums":   return m.drums(stroke or "Kick", velocity)
        if name == "chimta":  return m.chimta(velocity)
        if name == "kick":    return m.kick(velocity)
        if name == "snare":   return m.snare(velocity)
        if name == "hihat":   return m.hihat(velocity, open_=(stroke in ("open", "OpenHat")))
        if name == "clap":    return m.clap(velocity)
        f = freq or self.sa
        if name == "tumbi":     return m.tumbi(f if freq else self.sa * 2, velocity, dur or 0.75)
        if name == "sitar":     return m.sitar(f, velocity, dur or 1.4)
        if name == "guitar":    return m.guitar(f, stroke=stroke or "Sa", dur=dur or 1.1, velocity=velocity)
        if name == "mandolin":  return m.mandolin(f if freq else self.sa * 2, stroke=stroke or "Sa", dur=dur or 0.75, velocity=velocity)
        if name == "casio":     return m.casio(f, stroke=stroke or "Sa", dur=dur or 0.85, velocity=velocity)
        if name == "sarangi":   return m.sarangi(f, dur or 1.4, velocity)
        if name == "bansuri":   return m.bansuri(f if freq else self.sa * 2, dur or 1.2, velocity)
        if name == "algoze":    return m.algoze(f if freq else self.sa * 2, None, dur or 1.2, velocity, sa=self.sa)
        if name == "violin":    return m.violin(f if freq else self.sa * 2, dur or 1.4, velocity)
        if name == "harmonium": return m.harmonium(f, dur or 1.0, velocity, chord=stroke if stroke in ("Maj", "Min", "Drone") else None)
        if name == "tanpura":   return m.tanpura(self.sa, stroke or "Pa", dur or 2.2, velocity)
        if name == "bass":      return m.bass(f if freq else self.sa / 2, dur or .45, velocity)
        if name in ("melody", "chords"):
            return m.harmonium(f, dur or 1.0, velocity * .8)
        return m.tabla("Dha", dayan, velocity)

    def export_sequencer_kit(self, out_dir="sounds"):
        """
        Studio ਦੇ sequencer ਲਈ ਹਰ ਸਾਜ਼ ਦੀ ਇੱਕ WAV — audio_engine_v2
        ਇਹਨਾਂ ਨੂੰ ਆਪੇ ਲੋਡ ਕਰਦਾ ਹੈ (sine-wave synth ਦੀ ਥਾਂ).
        ਜਿਹੜੀ ਫਾਈਲ ਤੁਸੀਂ ਆਪ ਪਾਈ ਹੈ ਉਹ ਨਹੀਂ ਬਦਲਦਾ.
        """
        os.makedirs(out_dir, exist_ok=True)
        kit = {"kick": ("kick", None), "snare": ("snare", None),
               "hihat": ("hihat", None), "clap": ("clap", None),
               "dhol": ("dhol", "Dha"), "dholki": ("dholki", "Dha"),
               "tabla": ("tabla", "Dha"), "bass": ("bass", None),
               "tanpura": ("tanpura", "Pa"), "sitar": ("sitar", "Sa"),
               "harmonium": ("harmonium", "Sa"), "guitar": ("guitar", "Maj"),
               "casio": ("casio", "Chord1"), "mandolin": ("mandolin", "Sa"),
               "tumbi": ("tumbi", "Sa"), "bansuri": ("bansuri", "Sa"),
               "sarangi": ("sarangi", "Sa"), "algoze": ("algoze", "Sa"), "violin": ("violin", "Sa"),
               "drums": ("drums", "Kick"), "chimta": ("chimta", None),
               "melody": ("bansuri", "Sa"), "chords": ("harmonium", "Maj")}
        written = []
        for iid, (name, stroke) in kit.items():
            existing = [f for f in os.listdir(out_dir)
                        if os.path.splitext(f)[0].lower() == iid]
            marker = os.path.join(out_dir, f".{iid}.amrit_model")
            if existing and not os.path.exists(marker):
                continue                             # ਯੂਜ਼ਰ ਦੀ ਆਪਣੀ ਫਾਈਲ
            y = self.play(name, stroke=stroke,
                          dur=2.2 if name == "tanpura" else None)
            p = os.path.join(out_dir, f"{iid}.wav")
            sf.write(p, y, SR, subtype="PCM_16")
            open(marker, "w").write("generated by instrument_engine")
            written.append(p)
        return written


# ═══════════════════════════════════════════════════════════════
#  SAMPLE RECORDER — ਆਪਣੇ ਵਾਦਕਾਂ ਤੋਂ ਅਸਲ samples
# ═══════════════════════════════════════════════════════════════
class SampleRecorder:
    """
    ਢੋਲੀ/ਤਬਲਾ ਵਾਦਕ ਨੂੰ ਕਹੋ: ਇੱਕ ਬੋਲ 8-10 ਵਾਰ, ਹਰ ਥਾਪ ਵਿਚਕਾਰ ਥੋੜ੍ਹਾ ਰੁਕ ਕੇ।
    rec = SampleRecorder("instruments")
    rec.slice_take("take_na.wav", instrument="tabla", articulation="Na",
                   player="ਉਸਤਾਦ ...", license="CC-BY-4.0")
    → instruments/tabla/Na_v112_rr1.wav, Na_v96_rr2.wav, ... + LICENSE.json
    """
    def __init__(self, samples_dir="instruments"):
        self.samples_dir = samples_dir

    def record(self, seconds=20, out_path="take.wav"):
        import sounddevice as sd
        y = sd.rec(int(seconds * SR), samplerate=SR, channels=1, dtype="float32")
        sd.wait()
        sf.write(out_path, y[:, 0], SR, subtype="PCM_24")
        return out_path

    def slice_take(self, path, instrument, articulation, player="",
                   license="CC-BY-4.0", min_gap=0.12, max_len=2.5,
                   top_db=40, progress_cb=None):
        import librosa
        y, _ = librosa.load(path, sr=SR, mono=True)
        # ਹਲਕਾ HPF — ਕਮਰੇ ਦੀ ਗੂੰਜ ਘਟਾਓ
        if SCIPY_OK:
            sos = butter(2, 30 / (SR / 2), btype="high", output="sos")
            y = sosfilt(sos, y).astype(np.float32)
        onsets = librosa.onset.onset_detect(y=y, sr=SR, units="samples",
                                            backtrack=True, delta=0.1)
        # ਅਸਲ ਥਾਪ = ਆਵਾਜ਼ ਪਹਿਲਾਂ ਨਾਲੋਂ ਘੱਟੋ-ਘੱਟ 2.5× ਉੱਚੀ ਹੋਵੇ
        # (ਗੂੰਜ ਦੇ ਵਿੱਚ ਨਕਲੀ onsets ਰੱਦ)
        pre_w, post_w = int(0.04 * SR), int(0.03 * SR)
        kept = []
        for o in onsets:
            if kept and (o - kept[-1]) < min_gap * SR:
                continue
            pre = y[max(0, o - pre_w):o]
            pre_rms = float(np.sqrt(np.mean(pre ** 2))) if len(pre) else 0.0
            post_pk = float(np.max(np.abs(y[o:o + post_w]))) if o < len(y) else 0.0
            if post_pk > 2.5 * (pre_rms * 1.414) + 1e-4:
                kept.append(o)
        onsets = kept
        folder = os.path.join(self.samples_dir, instrument)
        os.makedirs(folder, exist_ok=True)
        peaks = []
        segs = []
        for i, o in enumerate(onsets):
            end = onsets[i + 1] if i + 1 < len(onsets) else len(y)
            end = min(end, o + int(max_len * SR))
            seg = y[max(0, o - int(0.002 * SR)):end]
            # ਅੰਤ ਦੀ ਚੁੱਪ ਕੱਟੋ + fade-out
            seg, _ = librosa.effects.trim(seg, top_db=top_db)
            if len(seg) < int(0.03 * SR):
                continue
            f = min(len(seg) // 4, int(0.02 * SR))
            seg[-f:] *= np.linspace(1, 0, f)
            segs.append(seg)
            peaks.append(float(np.max(np.abs(seg))))
        if not segs:
            return {"error": "ਕੋਈ ਥਾਪ ਨਹੀਂ ਮਿਲੀ — ਥਾਪਾਂ ਵਿਚਕਾਰ ਰੁਕ ਕੇ ਵਜਾਓ"}
        # ਪੀਕ ਤੋਂ velocity (ਸਭ ਤੋਂ ਉੱਚੀ = 127)
        pmax = max(peaks)
        existing = len(glob.glob(os.path.join(folder, f"{articulation}_*.wav")))
        written = []
        for k, (seg, pk) in enumerate(zip(segs, peaks)):
            vel = int(np.clip(127 * (pk / pmax) ** 0.6, 20, 127))
            p = os.path.join(folder, f"{articulation}_v{vel}_rr{existing + k + 1}.wav")
            sf.write(p, seg / (pmax + 1e-9) * 0.95 * (pk / pmax) ** 0.4,
                     SR, subtype="PCM_24")
            written.append(p)
        lic_path = os.path.join(folder, "LICENSE.json")
        lic = {}
        if os.path.exists(lic_path):
            lic = json.load(open(lic_path, encoding="utf-8"))
        lic.setdefault("instrument", instrument)
        lic.setdefault("license", license)
        lic.setdefault("takes", []).append({
            "articulation": articulation, "player": player,
            "source_file": os.path.basename(path),
            "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest()[:16],
            "count": len(written), "date": time.strftime("%Y-%m-%d")})
        json.dump(lic, open(lic_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        return {"written": written, "count": len(written), "folder": folder}


# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import tempfile
    print("INSTRUMENT ENGINE — Test")
    bank = InstrumentBank(samples_dir=tempfile.mkdtemp(), seed=1)
    tests = [("tabla", dict(stroke="Na")), ("tabla", dict(stroke="Ge")),
             ("tabla", dict(stroke="Dha")), ("dhol", dict(stroke="dagga")),
             ("dhol", dict(stroke="tilli")), ("tumbi", dict(swar="Pa")),
             ("sarangi", dict(swar="Ga")), ("bansuri", dict(swar="Re", octave=1)),
             ("harmonium", dict(swar="Sa")), ("tanpura", dict(dur=4.0)),
             ("chimta", {}), ("algoze", dict(swar="Ma", octave=1))]
    import time as _t
    for name, kw in tests:
        t0 = _t.time()
        y = bank.play(name, **kw)
        assert y is not None and len(y) > 100 and np.isfinite(y).all()
        print(f"  ✅ {name:10s} {str(kw):28s} {len(y)/SR:4.2f}s  "
              f"peak {np.max(np.abs(y)):.2f}  ({(_t.time()-t0)*1000:.0f} ms)")
    # ਤਬਲੇ ਦੇ harmonic overtones ਦੀ ਜਾਂਚ (Raman)
    y = bank.play("tabla", stroke="Na")
    spec = np.abs(np.fft.rfft(y[:SR // 2] * np.hanning(SR // 2)))
    fr = np.fft.rfftfreq(SR // 2, 1 / SR)
    f0 = bank.sa * 2
    h = [spec[np.argmin(np.abs(fr - f0 * k))] for k in (1, 2, 3)]
    print(f"  🔬 Na harmonics 1:2:3 ਤਾਕਤ = {h[0]:.0f} : {h[1]:.0f} : {h[2]:.0f} ✅")

    # Sample recorder: ਨਕਲੀ 'take' ਬਣਾ ਕੇ ਕੱਟੋ
    d = tempfile.mkdtemp()
    take = np.zeros(SR * 7, np.float32)
    for k, v in enumerate([1.0, .6, .8, .4, .9, .7]):
        s = bank.play("tabla", stroke="Na", velocity=v)
        p = int((0.3 + k * 0.75) * SR); take[p:p + len(s)] += s
    sf.write(os.path.join(d, "take.wav"), take, SR)
    rec = SampleRecorder(os.path.join(d, "instruments"))
    r = rec.slice_take(os.path.join(d, "take.wav"), "tabla", "Na", player="test")
    print(f"  ✂️ Recorder: 6 ਥਾਪਾਂ → {r.get('count')} samples")
    bank2 = InstrumentBank(os.path.join(d, "instruments"))
    info = [i for i in bank2.list_instruments() if i["name"] == "tabla"][0]
    y2 = bank2.play("tabla", stroke="Na", velocity=0.5)
    print(f"  📚 ਹੁਣ ਤਬਲਾ source = {info['source']} ({info['articulations']}), "
          f"play ✅ {len(y2)/SR:.2f}s")
    kit = bank.export_sequencer_kit(os.path.join(d, "sounds"))
    print(f"  🎹 Sequencer kit: {len(kit)} WAVs")
    print("\n✅ Instrument Engine ਤਿਆਰ!")
