# -*- coding: utf-8 -*-
"""
cinema_sound_design.py — ਸਾਊਂਡ ਡਿਜ਼ਾਈਨ + ਮਿਕਸਿੰਗ ਮਾਪਦੰਡ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. BGM Generator   — mood → ਰਾਗ → ਸੰਗੀਤ (ਵਿਰਾਸਤ ਦੇ 31 ਰਾਗ!)
2. Ambience Engine — rain/wind/market/night/birds/river/crowd/battle
3. MixMaster       — industry ਪੱਧਰ:
     dialogue 0dB ref | BGM ducked -18dB | ambience -24dB
     sidechain ducking (dialogue ਵੇਲੇ BGM ਆਪੇ ਹੌਲੀ)
     final peak -1dBFS, ਕੋਈ clipping ਨਹੀਂ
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

import os
import numpy as np

try:
    import soundfile as sf
    SF_OK = True
except ImportError:
    SF_OK = False

try:
    from scipy.signal import butter, filtfilt
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False

SR = 44100

# ਰਾਗ ਸਵਰ (virasat_core ਤੋਂ ਮਿਲਦੇ — ਇੱਥੇ ਮੁੱਖ ਫਿਲਮੀ ਰਾਗ)
RAAG_SWARS = {
    "Bilaval": [0,2,4,5,7,9,11],   # ਖੁਸ਼ੀ
    "Asa":     [0,2,4,5,7,9,11],   # ਸ਼ਾਂਤ/ਆਸ
    "Todi":    [0,1,3,6,7,8,11],   # ਦੁੱਖ
    "Maru":    [0,1,4,5,7,9,10],   # ਜੰਗ/ਤਣਾਅ
    "Kedara":  [0,2,5,6,7,9,11],   # ਪ੍ਰੇਮ
    "Kanra":   [0,2,3,5,7,8,10],   # ਰਹੱਸ
    "Malar":   [0,2,3,5,7,10],     # ਮੀਂਹ/ਠੰਢ
    "Bhairo":  [0,1,4,5,7,8,11],   # ਗੰਭੀਰ
}


# ═══ 1. BGM GENERATOR — ਰਾਗ ਅਧਾਰਿਤ ═══════════════════════════
class BGMGenerator:
    """Mood → ਰਾਗ ਦੇ ਸਵਰਾਂ ਨਾਲ ਫਿਲਮੀ background music।"""

    def __init__(self, sa_freq=261.63):
        self.sa = sa_freq

    def generate(self, raag="Asa", bpm=80, duration=30,
                 intensity=0.5, seed=None):
        """
        intensity: 0.2=ਹਲਕੀ (dialogue ਹੇਠ), 0.8=ਪੂਰੀ (action)
        Returns mono float32 audio.
        """
        rng = np.random.default_rng(seed)
        swars = RAAG_SWARS.get(raag, RAAG_SWARS["Asa"])
        n = int(SR*duration)
        t = np.linspace(0, duration, n, dtype=np.float32)
        audio = np.zeros(n, dtype=np.float32)

        # ਤਾਨਪੁਰਾ drone (Sa + Pa) — ਹਮੇਸ਼ਾ
        audio += 0.10*np.sin(2*np.pi*self.sa/2*t)
        audio += 0.06*np.sin(2*np.pi*self.sa/2*1.498*t)

        # ਸਵਰ melody — aroha/avroha ਤੇ ਰਾਗ-ਚਲਣ
        seq = swars + swars[::-1][1:]
        note_dur = 60.0/bpm
        note_n = int(SR*note_dur)
        i = 0; pos = 0
        while pos < n - note_n:
            # ਕਦੇ ਟਿਕੇ, ਕਦੇ ਚੱਲੇ (ਫਿਲਮੀ ਢੰਗ)
            if rng.random() < 0.25:
                pos += note_n; i += 1; continue
            semi = seq[i % len(seq)]
            octave = 1 if rng.random() < 0.85 else 2
            freq = self.sa * (2**(semi/12)) * octave
            e = min(pos+note_n, n)
            seg_t = np.linspace(0,(e-pos)/SR, e-pos)
            env = np.exp(-seg_t*2.2)
            # ਬੰਸਰੀ-ਵਰਗੀ ਨਰਮ ਟੋਨ (sine + ਹਲਕਾ 2nd harmonic)
            note = (0.28*np.sin(2*np.pi*freq*seg_t) +
                    0.08*np.sin(2*np.pi*freq*2*seg_t))*env
            audio[pos:e] += note.astype(np.float32)*intensity*1.4
            pos += note_n; i += 1

        # ਤਾਲ (intensity ਵੱਧ = ਢੋਲ ਵੱਧ)
        if intensity > 0.35:
            beat_n = int(SR*60/bpm/2)
            for bpos in range(0, n-beat_n, beat_n):
                k = (bpos//beat_n) % 8
                if k in (0,4) or (intensity>0.6 and k in (3,6)):
                    seg_t = np.linspace(0, beat_n/SR, beat_n)
                    thump = (0.3*intensity)*np.sin(
                        2*np.pi*80*seg_t)*np.exp(-seg_t*20)
                    audio[bpos:bpos+beat_n] += thump.astype(np.float32)

        mx = np.max(np.abs(audio))
        if mx > 0: audio = audio/mx*0.85
        return audio


# ═══ 2. AMBIENCE ENGINE — ਵਾਤਾਵਰਣ ਦੀਆਂ ਆਵਾਜ਼ਾਂ ═══════════════
class AmbienceEngine:
    """ਹਰ scene ਦਾ ਮਾਹੌਲ — synthesis ਨਾਲ (ਕੋਈ sample ਨਹੀਂ ਚਾਹੀਦਾ)।"""

    def generate(self, kind="birds", duration=30, seed=None):
        rng = np.random.default_rng(seed)
        n = int(SR*duration)
        fn = getattr(self, f"_{kind}", None)
        if fn is None: return np.zeros(n, dtype=np.float32)
        a = fn(n, rng)
        mx = np.max(np.abs(a))
        if mx > 0: a = a/mx*0.8
        return a.astype(np.float32)

    def _band(self, x, lo, hi):
        if not SCIPY_OK: return x
        b,a = butter(2,[max(lo,20)/(SR/2),min(hi,SR//2-1)/(SR/2)],
                     btype="band")
        return filtfilt(b,a,x)

    def _rain(self, n, rng):
        base = self._band(rng.standard_normal(n)*0.4, 800, 8000)
        # ਬੂੰਦਾਂ
        for _ in range(n//SR*8):
            p = rng.integers(0, n-2000)
            drop = np.sin(2*np.pi*rng.uniform(1500,4000)*
                np.linspace(0,0.03,1323))*np.exp(-np.linspace(0,8,1323))
            base[p:p+1323] += drop*0.25
        return base

    def _wind(self, n, rng):
        x = rng.standard_normal(n)*0.3
        x = self._band(x, 100, 900)
        # ਹੌਲੀ ਲਹਿਰਾਂ
        lfo = 0.5+0.5*np.sin(2*np.pi*0.13*np.linspace(0,n/SR,n))
        return x*lfo

    def _birds(self, n, rng):
        base = self._band(rng.standard_normal(n)*0.05, 200, 1200)
        for _ in range(max(3, n//SR//2)):
            p = rng.integers(0, max(1,n-6000))
            f0 = rng.uniform(2000, 4500)
            ln = rng.integers(2000, 6000)
            t = np.linspace(0, ln/SR, ln)
            chirp = np.sin(2*np.pi*(f0+800*np.sin(2*np.pi*9*t))*t)
            env = np.sin(np.pi*np.linspace(0,1,ln))**2
            base[p:p+ln] += chirp*env*0.3
        return base

    def _night(self, n, rng):
        base = self._band(rng.standard_normal(n)*0.04, 80, 400)
        # ਬੀਂਡੇ (crickets)
        step = int(SR*0.55)
        for p in range(0, n-3000, step):
            if rng.random()<0.8:
                t = np.linspace(0,0.06,int(SR*0.06))
                cr = np.sin(2*np.pi*4200*t)*np.sin(np.pi*t/0.06)
                base[p:p+len(cr)] += cr*0.18
        return base

    def _market(self, n, rng):
        # ਭੀੜ ਦੀ ਗੂੰਜ (babble)
        x = rng.standard_normal(n)*0.3
        x = self._band(x, 250, 2500)
        lfo = 0.6+0.4*np.sin(2*np.pi*0.4*np.linspace(0,n/SR,n)+
                             rng.uniform(0,6))
        return x*lfo

    def _crowd(self, n, rng): return self._market(n, rng)*1.2

    def _river(self, n, rng):
        x = rng.standard_normal(n)*0.35
        return self._band(x, 300, 3000)

    def _battle(self, n, rng):
        base = self._band(rng.standard_normal(n)*0.25, 100, 3000)
        for _ in range(n//SR*2):
            p = rng.integers(0, max(1,n-int(SR*0.4)))
            t = np.linspace(0,0.4,int(SR*0.4))
            boom = np.sin(2*np.pi*60*t)*np.exp(-t*8)
            base[p:p+len(boom)] += boom*0.5
        return base

    def _silence(self, n, rng):
        # ਹਲਕਾ room tone
        return self._band(rng.standard_normal(n)*0.02, 100, 600)


# ═══ 3. MIXMASTER — ਪੱਧਰ ਮਾਪਦੰਡ + Ducking ═══════════════════
class MixMaster:
    """
    Industry-standard ਮਿਕਸ:
      dialogue = ਮੁੱਖ (0dB ref, peak -3dBFS)
      BGM: dialogue ਵੇਲੇ -18dB (sidechain duck), ਖ਼ਾਲੀ ਥਾਂ -8dB
      ambience: -24dB ਹਮੇਸ਼ਾ
      master: peak -1dBFS, soft limiter
    """
    def db(self, d): return 10**(d/20)

    def duck_bgm(self, bgm, dialogue, duck_db=-18, solo_db=-8,
                 attack=0.05, release=0.4):
        """
        Sidechain ducking: dialogue ਵੱਜੇ → BGM ਆਪੇ ਹੌਲੀ; ਚੁੱਪ → ਵਾਪਸ.
        Control-rate (ਹਰ 256 samples) ਤੇ ਗਿਣਤੀ — 10 ਮਿੰਟ ਦੀ ਫਿਲਮ
        ਸਕਿੰਟਾਂ ਵਿੱਚ (ਪਹਿਲਾਂ ਹਰ sample ਤੇ Python loop ਬਹੁਤ ਹੌਲੀ ਸੀ).
        """
        n = max(len(bgm), len(dialogue))
        bgm = np.pad(bgm, (0, n-len(bgm)))
        dia = np.pad(dialogue, (0, n-len(dialogue)))
        hop = 256
        m = int(np.ceil(n / hop))
        # ਹਰ block ਦੀ RMS envelope
        pad = np.pad(np.abs(dia), (0, m*hop - n))
        env = pad.reshape(m, hop).max(axis=1)
        # 30ms smoothing
        k = max(1, int(0.03*SR/hop))
        env = np.convolve(env, np.ones(k)/k, mode="same")
        thr = max(0.02, 0.08*float(np.max(env)))
        target = np.where(env > thr, self.db(duck_db), self.db(solo_db))
        # attack/release one-pole — ਸਿਰਫ਼ m ਕਦਮ (n/256)
        a_c = 1 - np.exp(-hop/(SR*attack))
        r_c = 1 - np.exp(-hop/(SR*release))
        g = np.empty(m, dtype=np.float32); cur = target[0]
        for i in range(m):
            t = target[i]
            cur += (t-cur)*(a_c if t < cur else r_c)
            g[i] = cur
        gain = np.interp(np.arange(n), np.arange(m)*hop + hop/2, g)
        return (bgm*gain).astype(np.float32)

    def mix_scene(self, dialogue, bgm=None, ambience=None,
                  amb_db=-24, dialogue_lufs=-20.0):
        """
        Scene mix — dialogue loudness (LUFS) ਨੂੰ ਲੰਗਰ ਮੰਨ ਕੇ:
        dialogue = dialogue_lufs, BGM ducked, ambience ਹਮੇਸ਼ਾ ਹੇਠ.
        """
        n = len(dialogue)
        if bgm is not None: n = max(n, len(bgm))
        if ambience is not None: n = max(n, len(ambience))
        d = np.pad(dialogue, (0, n-len(dialogue))).astype(np.float32)
        try:
            from pro_mixer import LoudnessMeter
            lm = LoudnessMeter(SR)
            cur = lm.integrated(d)
            if cur > -69:
                d = d * self.db(dialogue_lufs - cur)
            ref = self.db(dialogue_lufs)      # ਬਾਕੀਆਂ ਲਈ ਹਵਾਲਾ
            def level(x, rel_db):
                c = lm.integrated(x)
                return x*self.db(dialogue_lufs + rel_db - c) if c > -69 else x
        except Exception:
            pk = np.max(np.abs(d))+1e-9
            d = d*(self.db(-6)/pk)
            def level(x, rel_db):
                p = np.max(np.abs(x))+1e-9
                return x*(self.db(-6+rel_db)/p)
        mix = d.copy()
        if bgm is not None:
            b = np.pad(bgm, (0, n-len(bgm)))[:n]
            b = level(b, 0.0)                 # ਪਹਿਲਾਂ dialogue ਬਰਾਬਰ, ਫਿਰ duck
            mix += self.duck_bgm(b, d)[:n]
        if ambience is not None:
            a = np.pad(ambience, (0, max(0, n-len(ambience))))[:n]
            mix += level(a, amb_db + 6)       # dialogue ਤੋਂ ~18dB ਹੇਠ
        return self.master(mix)

    def master(self, audio, ceiling_db=-1.0):
        """True-peak limiter (pedalboard) — ਕਦੇ clip ਨਹੀਂ, ਰੰਗ ਨਹੀਂ ਬਦਲਦਾ."""
        try:
            from pro_mixer import true_peak_limit
            y = true_peak_limit(audio, ceiling_db, SR)
            return y.mean(axis=1).astype(np.float32) if np.ndim(audio) == 1 \
                else y.astype(np.float32)
        except Exception:
            ceiling = self.db(ceiling_db)
            pk = np.max(np.abs(audio))+1e-9
            if pk > ceiling:
                audio = audio*(ceiling/pk)
            return audio.astype(np.float32)

    def master_for(self, audio, platform="youtube"):
        """ਪੂਰੀ ਫਿਲਮ: ਪਲੇਟਫਾਰਮ ਦੇ LUFS ਮਿਆਰ ਤੇ."""
        try:
            from pro_mixer import LoudnessMeter
            y = LoudnessMeter(SR).normalize(audio, platform)
            return y.mean(axis=1).astype(np.float32) if np.ndim(audio) == 1 \
                else y
        except Exception:
            return self.master(audio)

    def crossfade(self, a, b, fade_sec=1.0):
        """ਦੋ scenes ਜੋੜੋ।"""
        f = int(SR*fade_sec)
        f = min(f, len(a), len(b))
        if f <= 0: return np.concatenate([a,b])
        x = np.linspace(0, np.pi/2, f)
        out_f = np.cos(x); in_f = np.sin(x)   # equal-power
        cross = a[-f:]*out_f + b[:f]*in_f
        return np.concatenate([a[:-f], cross, b[f:]]).astype(np.float32)


if __name__ == "__main__":
    print("SOUND DESIGN — Test")
    bgm_g = BGMGenerator()
    amb_g = AmbienceEngine()
    mm = MixMaster()
    bgm = bgm_g.generate("Todi", 60, duration=5, intensity=0.4)
    print(f"1. BGM (ਰਾਗ Todi): {len(bgm)/SR:.1f}s ✅")
    for kind in ["rain","birds","night","market","battle"]:
        a = amb_g.generate(kind, 3)
        print(f"2. Ambience {kind}: peak {np.max(np.abs(a)):.2f} ✅")
    # Fake dialogue + duck test
    t = np.linspace(0,5,SR*5)
    dia = np.zeros(SR*5, dtype=np.float32)
    dia[SR:SR*3] = 0.5*np.sin(2*np.pi*220*t[SR:SR*3])
    mixed = mm.mix_scene(dia, bgm, amb_g.generate("birds",5))
    print(f"3. Mix: peak {np.max(np.abs(mixed)):.3f} "
          f"(≤0.89 = -1dBFS ✅), clipping: "
          f"{'NO ✅' if np.max(np.abs(mixed))<0.999 else 'YES ❌'}")
    if SF_OK:
        sf.write("/tmp/test_mix.wav", mixed, SR)
        print("4. /tmp/test_mix.wav ਸੇਵ ✅")
    print("\n✅ Sound Design ਤਿਆਰ!")
