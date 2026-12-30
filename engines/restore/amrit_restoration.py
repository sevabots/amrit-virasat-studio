"""
amrit_restoration.py — ਪੁਰਾਣੀਆਂ ਰਿਕਾਰਡਿੰਗਾਂ ਦੀ ਬਹਾਲੀ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਮਕਸਦ: ਬੜੇ ਗ਼ੁਲਾਮ ਅਲੀ ਖਾਂ ਸਾਹਿਬ, ਉਸਤਾਦ ਅੱਲਾ ਰੱਖਾ ਖਾਂ ਸਾਹਿਬ
ਵਰਗੇ ਮਹਾਨ ਕਲਾਕਾਰਾਂ ਦੀਆਂ ਤਵੇ ਵਾਲੀਆਂ (78rpm) ਰਿਕਾਰਡਿੰਗਾਂ
ਨੂੰ ਜ਼ਿੰਦਾ ਰੱਖਣਾ ਅਤੇ ਬਿਹਤਰ ਬਣਾਉਣਾ।

ਕੀ ਕਰਦਾ ਹੈ:
  1. DE-NOISE     → ਪਿੱਛੇ ਦਾ ਸ਼ੋਰ ਹਟਾਓ (spectral gating)
  2. DE-CLICK     → ਤਵੇ ਦੇ ਕਲਿੱਕ/ਖੜਾਕ ਹਟਾਓ (78rpm crackle)
  3. DE-HUM       → ਬਿਜਲੀ ਦੀ ਗੂੰਜ ਹਟਾਓ (50/60 Hz)
  4. DE-HISS      → ਟੇਪ ਦੀ ਫੁਸਫੁਸਾਹਟ ਹਟਾਓ
  5. BANDWIDTH    → ਗੁਆਚੀਆਂ frequencies ਵਾਪਸ (spectral extension)
  6. NORMALIZE    → ਆਵਾਜ਼ ਦਾ ਪੱਧਰ ਠੀਕ ਕਰੋ
  7. FULL PIPELINE→ ਸਭ ਇੱਕੋ ਵਾਰ (ਹੌਲੀ ਬਹਾਲੀ — authenticity ਰੱਖ ਕੇ)

ਧਿਆਨ: Internet Archive ਦੇ ਮਾਹਰਾਂ ਅਨੁਸਾਰ "ਹੌਲੀ ਬਹਾਲੀ" ਸਭ ਤੋਂ ਵਧੀਆ —
over-processing ਨਾਲ ਆਵਾਜ਼ ਨਕਲੀ ਹੋ ਜਾਂਦੀ ਹੈ। ਇਸ ਲਈ ਹਰ ਕਦਮ ਵਿੱਚ
"strength" ਕੰਟਰੋਲ ਹੈ — ਤੁਸੀਂ ਫੈਸਲਾ ਕਰੋ ਕਿੰਨੀ ਸਫ਼ਾਈ ਕਰਨੀ ਹੈ।

INSTALL:
  pip install librosa soundfile numpy scipy
  pip install noisereduce        (best de-noise)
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

import os, time
import numpy as np

try:
    import librosa
    import soundfile as sf
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

try:
    from scipy import signal as sp_signal
    from scipy.ndimage import median_filter
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False

try:
    import noisereduce as nr
    NOISEREDUCE_OK = True
except ImportError:
    NOISEREDUCE_OK = False

SR = 44100


class RestorationEngine:
    """
    ਪੁਰਾਣੀ ਰਿਕਾਰਡਿੰਗ ਬਹਾਲੀ ਇੰਜਣ।

    Usage:
        re = RestorationEngine()
        re.load("bade_ghulam_ali_1955.mp3")
        re.full_restore(strength=0.5)     # ਹੌਲੀ ਬਹਾਲੀ
        re.export("restored.wav")

    ਜਾਂ ਇੱਕ-ਇੱਕ ਕਦਮ:
        re.denoise(strength=0.6)
        re.declick(sensitivity=0.7)
        re.dehum(freq=50)
        re.dehiss(strength=0.4)
        re.extend_bandwidth()
        re.normalize()
    """

    def __init__(self):
        self._audio = None
        self._sr    = SR
        self._original = None      # ਅਸਲੀ ਕਾਪੀ — ਕਦੇ ਨਾ ਬਦਲੋ
        self._history  = []        # undo stack
        self._filepath = None

    # ─────────────────────────────────────────────────────────
    #  LOAD / SAVE
    # ─────────────────────────────────────────────────────────
    def load(self, filepath):
        if not LIBROSA_OK:
            raise ImportError("pip install librosa soundfile")
        audio, sr = librosa.load(filepath, sr=SR, mono=True)
        self._audio    = audio.astype(np.float32)
        self._original = self._audio.copy()
        self._sr       = SR
        self._filepath = filepath
        self._history.clear()
        return self

    def load_array(self, audio, sr=SR):
        self._audio    = audio.astype(np.float32)
        self._original = self._audio.copy()
        self._sr       = sr
        self._history.clear()
        return self

    def export(self, filepath):
        if self._audio is None: return None
        sf.write(filepath, self._audio, self._sr)
        return filepath

    def undo(self):
        if self._history:
            self._audio = self._history.pop()
        return self

    def reset(self):
        """ਅਸਲੀ ਰਿਕਾਰਡਿੰਗ ਤੇ ਵਾਪਸ ਜਾਓ।"""
        if self._original is not None:
            self._audio = self._original.copy()
            self._history.clear()
        return self

    def _push(self):
        if self._audio is not None:
            self._history.append(self._audio.copy())
            if len(self._history) > 15:
                self._history.pop(0)

    @property
    def audio(self): return self._audio

    @property
    def duration(self):
        return len(self._audio)/self._sr if self._audio is not None else 0

    # ─────────────────────────────────────────────────────────
    #  1. DE-NOISE — ਪਿੱਛੇ ਦਾ ਸ਼ੋਰ
    # ─────────────────────────────────────────────────────────
    def denoise(self, strength=0.5, noise_sample_sec=None):
        """
        Spectral noise reduction.
        strength:  0.0 (ਕੁਝ ਨਹੀਂ) → 1.0 (ਪੂਰੀ ਸਫ਼ਾਈ, ਖ਼ਤਰਨਾਕ)
        noise_sample_sec: (start, end) — ਜਿੱਥੇ ਸਿਰਫ਼ ਸ਼ੋਰ ਹੈ
        """
        self._check(); self._push()

        if NOISEREDUCE_OK:
            try:
                kwargs = {
                    "y": self._audio, "sr": self._sr,
                    "prop_decrease": float(np.clip(strength, 0, 1)),
                    "stationary": True,
                }
                if noise_sample_sec:
                    s, e = noise_sample_sec
                    noise_clip = self._audio[int(s*self._sr):int(e*self._sr)]
                    kwargs["y_noise"] = noise_clip
                self._audio = nr.reduce_noise(**kwargs).astype(np.float32)
                return self
            except Exception as ex:
                print(f"[Restore] noisereduce error: {ex}")

        # Fallback: spectral gating with librosa/numpy
        self._audio = self._spectral_gate(self._audio, strength)
        return self

    def _spectral_gate(self, audio, strength):
        """Manual spectral gating — noisereduce fallback."""
        n_fft = 2048; hop = 512
        S = librosa.stft(audio, n_fft=n_fft, hop_length=hop)
        mag, phase = np.abs(S), np.angle(S)

        # Noise floor estimate: quietest 10% frames per bin
        sorted_mag = np.sort(mag, axis=1)
        n_quiet    = max(1, mag.shape[1]//10)
        noise_prof = np.mean(sorted_mag[:, :n_quiet], axis=1, keepdims=True)

        # Gate: reduce bins near noise floor
        thresh = noise_prof * (1.5 + strength * 2.0)
        mask   = mag > thresh
        # Soft mask
        soft = np.clip((mag - noise_prof) / (thresh - noise_prof + 1e-9), 0, 1)
        soft = soft ** (1 + strength)
        mag_clean = mag * (mask + (1-mask) * soft * (1-strength))

        S_clean = mag_clean * np.exp(1j * phase)
        return librosa.istft(S_clean, hop_length=hop,
                             length=len(audio)).astype(np.float32)

    # ─────────────────────────────────────────────────────────
    #  2. DE-CLICK — ਤਵੇ ਦੇ ਕਲਿੱਕ (78rpm crackle)
    # ─────────────────────────────────────────────────────────
    def declick(self, sensitivity=0.6):
        """
        Click/pop removal for 78rpm records.
        Detects sudden amplitude spikes → replaces with interpolation.
        sensitivity: 0.3 (ਸਿਰਫ਼ ਵੱਡੇ ਕਲਿੱਕ) → 0.9 (ਸਭ ਛੋਟੇ ਵੀ)
        """
        self._check(); self._push()
        audio = self._audio.copy()
        n = len(audio)

        # Derivative — clicks are sudden jumps
        diff = np.abs(np.diff(audio, prepend=audio[0]))
        med  = np.median(diff)
        mad  = np.median(np.abs(diff - med)) + 1e-9

        # Threshold based on sensitivity
        k = 25 - sensitivity * 18   # 0.3→19.6, 0.9→8.8
        thresh = med + k * mad
        click_mask = diff > thresh

        # Expand mask ±2 samples around each click
        if SCIPY_OK:
            from scipy.ndimage import binary_dilation
            click_mask = binary_dilation(click_mask, iterations=3)

        # Interpolate clicked samples
        idx = np.arange(n)
        good = ~click_mask
        if good.sum() > 10 and click_mask.sum() > 0:
            audio[click_mask] = np.interp(
                idx[click_mask], idx[good], audio[good])

        n_clicks = int(click_mask.sum())
        print(f"[Restore] De-click: {n_clicks} samples fixed")
        self._audio = audio
        return self

    # ─────────────────────────────────────────────────────────
    #  3. DE-HUM — ਬਿਜਲੀ ਦੀ ਗੂੰਜ (50/60 Hz + harmonics)
    # ─────────────────────────────────────────────────────────
    def dehum(self, freq=50, harmonics=4):
        """
        Remove electrical hum.
        freq: 50 (India/Europe) ਜਾਂ 60 (America)
        harmonics: ਕਿੰਨੇ harmonics ਹਟਾਉਣੇ (50,100,150,200 Hz...)
        """
        if not SCIPY_OK: return self
        self._check(); self._push()
        audio = self._audio
        # 2026-09-30: adaptive — ਸਿਰਫ਼ ਮਾਪੀ ਗਈ ਗੂੰਜ ਤੇ notch (ਸਾਫ਼ ਆਵਾਜ਼ ਨੂੰ ਹੱਥ ਨਹੀਂ)
        try:
            from audio_repair import remove_hum_adaptive
            self._audio, self.last_hum_report = remove_hum_adaptive(audio, self._sr, freq)
            return self
        except ImportError:
            pass

        for h in range(1, harmonics+1):
            f0 = freq * h
            if f0 >= self._sr/2: break
            # Narrow notch filter
            Q  = 30.0
            b, a = sp_signal.iirnotch(f0, Q, self._sr)
            audio = sp_signal.filtfilt(b, a, audio)

        self._audio = audio.astype(np.float32)
        return self

    # ─────────────────────────────────────────────────────────
    #  4. DE-HISS — ਟੇਪ ਦੀ ਫੁਸਫੁਸਾਹਟ
    # ─────────────────────────────────────────────────────────
    def dehiss(self, strength=0.4, cutoff_hz=8000):
        """
        Reduce high-frequency hiss (tape/78rpm).
        strength: 0.2 (ਹਲਕੀ) → 0.8 (ਭਾਰੀ — ਆਵਾਜ਼ dull ਹੋ ਸਕਦੀ)
        ਧਿਆਨ: ਜ਼ਿਆਦਾ ਨਾ ਵਰਤੋ — ਸੰਗੀਤ ਦੀ ਚਮਕ ਚਲੀ ਜਾਂਦੀ ਹੈ
        """
        self._check(); self._push()

        n_fft = 2048; hop = 512
        S = librosa.stft(self._audio, n_fft=n_fft, hop_length=hop)
        mag, phase = np.abs(S), np.angle(S)
        freqs = librosa.fft_frequencies(sr=self._sr, n_fft=n_fft)

        # Progressive high-freq reduction above cutoff
        hf_mask = freqs > cutoff_hz
        if hf_mask.any():
            # Smooth rolloff — not brick wall
            rolloff = np.ones(len(freqs))
            hf_idx  = np.where(hf_mask)[0]
            for i, fi in enumerate(hf_idx):
                fraction = (freqs[fi]-cutoff_hz)/(self._sr/2-cutoff_hz)
                rolloff[fi] = 1.0 - strength * fraction
            mag = mag * rolloff[:, np.newaxis]

        S_out = mag * np.exp(1j*phase)
        self._audio = librosa.istft(
            S_out, hop_length=hop,
            length=len(self._audio)).astype(np.float32)
        return self

    # ─────────────────────────────────────────────────────────
    #  5. BANDWIDTH EXTENSION — ਗੁਆਚੀਆਂ frequencies
    # ─────────────────────────────────────────────────────────
    def extend_bandwidth(self, strength=0.3):
        """
        ਪੁਰਾਣੀਆਂ ਰਿਕਾਰਡਿੰਗਾਂ 3-8 kHz ਤੇ ਕੱਟੀਆਂ ਹੁੰਦੀਆਂ ਹਨ।
        ਇਹ harmonic excitation ਨਾਲ ਉੱਪਰਲੀਆਂ frequencies
        ਵਾਪਸ ਬਣਾਉਂਦਾ ਹੈ (analog exciter ਵਾਂਗ)।
        strength: 0.2 (ਹਲਕਾ) → 0.5 (ਸਾਫ਼ ਸੁਣੇ)
        """
        self._check(); self._push()
        audio = self._audio

        # Find current bandwidth (where energy drops off)
        S = np.abs(librosa.stft(audio, n_fft=2048))
        freqs = librosa.fft_frequencies(sr=self._sr, n_fft=2048)
        energy_per_freq = np.mean(S, axis=1)
        total_e = np.sum(energy_per_freq)
        cum_e   = np.cumsum(energy_per_freq)
        # Frequency below which 95% energy lives
        cutoff_idx = np.searchsorted(cum_e, 0.95 * total_e)
        cutoff_hz  = freqs[min(cutoff_idx, len(freqs)-1)]
        print(f"[Restore] Detected bandwidth: {cutoff_hz:.0f} Hz")

        if cutoff_hz > 12000:
            print("[Restore] Bandwidth already good — skipping")
            return self

        # Harmonic exciter: distort mid band, extract new highs
        if SCIPY_OK:
            # Take 2–6 kHz band
            sos = sp_signal.butter(4, [2000, min(6000, self._sr/2-100)],
                                   btype="band", fs=self._sr, output="sos")
            mid = sp_signal.sosfilt(sos, audio)
            # Soft distortion creates harmonics
            excited = np.tanh(mid * 3.0)
            # Keep only new highs above cutoff
            sos_hp = sp_signal.butter(4, max(cutoff_hz, 4000),
                                      btype="high", fs=self._sr,
                                      output="sos")
            new_highs = sp_signal.sosfilt(sos_hp, excited)
            # Blend gently
            self._audio = np.clip(
                audio + new_highs * strength * 0.4,
                -1.0, 1.0).astype(np.float32)
        return self

    # ─────────────────────────────────────────────────────────
    #  6. WOW/FLUTTER FIX — ਤਵੇ ਦੀ ਘੁੰਮਣ ਦੀ ਗੜਬੜ
    # ─────────────────────────────────────────────────────────
    def fix_wow_flutter(self, strength=0.5):
        """
        78rpm ਤਵੇ ਕਦੇ-ਕਦੇ ਥੋੜ੍ਹਾ ਹੌਲੀ-ਤੇਜ਼ ਘੁੰਮਦੇ ਸਨ →
        pitch ਹਿੱਲਦਾ ਸੀ (wow/flutter)। ਇਹ pitch ਟਰੈਕ ਕਰਕੇ
        ਸਥਿਰ ਕਰਦਾ ਹੈ। ਹੌਲੀ ਵਰਤੋ — ਗਾਇਕੀ ਦੀ ਹਰਕਤ ਨਾ ਵਿਗੜੇ।
        """
        self._check(); self._push()
        try:
            # Track fine pitch drift with pyin over long windows
            f0, vf, _ = librosa.pyin(
                self._audio, fmin=60, fmax=2000,
                sr=self._sr, frame_length=8192)
            if vf is None or vf.sum() < 10:
                return self
            # Smooth the drift
            valid = np.where(vf)[0]
            drift = np.ones(len(f0))
            med_f0 = np.nanmedian(f0[vf])
            for i in valid:
                if f0[i] > 0:
                    drift[i] = med_f0 / f0[i]
            # Only correct slow drift (wow), not vibrato
            if SCIPY_OK:
                drift = median_filter(drift, size=31)
            drift = np.clip(drift, 0.97, 1.03)   # max ±3%
            # Apply gentle correction
            correction = 1.0 + (drift - 1.0) * strength
            # (Full resampling per-frame is complex; do global average)
            avg_corr = float(np.mean(correction[valid]))
            if abs(avg_corr - 1.0) > 0.002:
                self._audio = librosa.effects.pitch_shift(
                    self._audio, sr=self._sr,
                    n_steps=12*np.log2(avg_corr))
                print(f"[Restore] Wow correction: {avg_corr:.4f}x")
        except Exception as ex:
            print(f"[Restore] Wow/flutter skip: {ex}")
        return self

    # ─────────────────────────────────────────────────────────
    #  7. NORMALIZE + WARMTH
    # ─────────────────────────────────────────────────────────
    def normalize(self, target_db=-1.0):
        self._check(); self._push()
        peak = np.max(np.abs(self._audio))
        if peak > 1e-9:
            target = 10 ** (target_db/20)
            self._audio = (self._audio * target/peak).astype(np.float32)
        return self

    def add_warmth(self, amount=0.2):
        """
        ਹਲਕੀ analog ਗਰਮਾਹਟ — ਪੁਰਾਣੀ ਰਿਕਾਰਡਿੰਗ ਦੀ ਰੂਹ ਰੱਖਣ ਲਈ।
        Soft saturation + ਹਲਕਾ low-mid boost.
        """
        self._check(); self._push()
        audio = self._audio
        # Soft tube-like saturation
        saturated = np.tanh(audio * (1 + amount))
        self._audio = (audio * (1-amount*0.5) +
                       saturated * amount*0.5).astype(np.float32)
        # Gentle low-mid boost (200-500 Hz)
        if SCIPY_OK:
            sos = sp_signal.butter(2, [200, 500], btype="band",
                                   fs=self._sr, output="sos")
            lowmid = sp_signal.sosfilt(sos, self._audio)
            self._audio = np.clip(
                self._audio + lowmid * amount * 0.3,
                -1, 1).astype(np.float32)
        return self

    # ─────────────────────────────────────────────────────────
    #  FULL PIPELINE — ਸਭ ਇੱਕੋ ਵਾਰ
    # ─────────────────────────────────────────────────────────
    def full_restore(self, strength=0.5, progress_cb=None,
                     is_78rpm=True, hum_freq=50):
        """
        ਪੂਰੀ ਬਹਾਲੀ — Internet Archive ਦੇ "light restoration"
        ਸਿਧਾਂਤ ਅਨੁਸਾਰ: ਸ਼ੋਰ ਹਟਾਓ ਪਰ ਸੰਗੀਤ ਨਾ ਵਿਗਾੜੋ।

        strength: 0.3 = ਬਹੁਤ ਹੌਲੀ (ਸਭ ਤੋਂ ਸੁਰੱਖਿਅਤ)
                  0.5 = ਸੰਤੁਲਿਤ (ਸੁਝਾਇਆ)
                  0.8 = ਭਾਰੀ (ਸਿਰਫ਼ ਬਹੁਤ ਖ਼ਰਾਬ ਰਿਕਾਰਡਿੰਗ ਲਈ)
        """
        self._check()
        s = float(np.clip(strength, 0.1, 1.0))

        if progress_cb: progress_cb(5, "1/7 ਕਲਿੱਕ ਹਟਾ ਰਿਹਾ ਹਾਂ...")
        if is_78rpm:
            self.declick(sensitivity=0.4 + s*0.3)

        if progress_cb: progress_cb(20, "2/7 ਬਿਜਲੀ ਦੀ ਗੂੰਜ...")
        self.dehum(freq=hum_freq, harmonics=4)

        if progress_cb: progress_cb(35, "3/7 ਸ਼ੋਰ ਹਟਾ ਰਿਹਾ ਹਾਂ...")
        self.denoise(strength=s*0.7)   # ਕਦੇ ਵੀ ਪੂਰੀ ਤਾਕਤ ਨਹੀਂ

        if progress_cb: progress_cb(55, "4/7 ਫੁਸਫੁਸਾਹਟ...")
        self.dehiss(strength=s*0.5)

        if progress_cb: progress_cb(70, "5/7 ਗੁਆਚੀਆਂ frequencies...")
        self.extend_bandwidth(strength=s*0.5)

        if progress_cb: progress_cb(82, "6/7 ਗਰਮਾਹਟ...")
        self.add_warmth(amount=0.15)

        if progress_cb: progress_cb(92, "7/7 ਪੱਧਰ ਠੀਕ ਕਰ ਰਿਹਾ ਹਾਂ...")
        self.normalize(target_db=-1.0)

        if progress_cb: progress_cb(100, "✅ ਬਹਾਲੀ ਮੁਕੰਮਲ!")
        return self

    # ─────────────────────────────────────────────────────────
    #  ANALYSIS — ਪਹਿਲਾਂ/ਬਾਅਦ ਤੁਲਨਾ
    # ─────────────────────────────────────────────────────────
    def compare_report(self):
        """ਅਸਲੀ vs ਬਹਾਲ ਕੀਤੀ — ਰਿਪੋਰਟ।"""
        if self._audio is None or self._original is None:
            return "No audio loaded"

        def stats(a):
            rms  = float(np.sqrt(np.mean(a**2)))
            db   = 20*np.log10(rms+1e-9)
            S    = np.abs(librosa.stft(a[:self._sr*10], n_fft=2048))
            freqs= librosa.fft_frequencies(sr=self._sr, n_fft=2048)
            e    = np.mean(S, axis=1)
            cum  = np.cumsum(e)/np.sum(e)
            bw   = freqs[np.searchsorted(cum, 0.95)]
            # Noise floor: quietest 5%
            frame_rms = librosa.feature.rms(y=a)[0]
            noise_floor = 20*np.log10(
                np.percentile(frame_rms, 5)+1e-9)
            return db, bw, noise_floor

        db0, bw0, nf0 = stats(self._original)
        db1, bw1, nf1 = stats(self._audio)

        return (
            "═══ ਬਹਾਲੀ ਰਿਪੋਰਟ ═══\n"
            f"                ਪਹਿਲਾਂ    ਬਾਅਦ\n"
            f"Loudness:      {db0:6.1f}dB {db1:6.1f}dB\n"
            f"Bandwidth:     {bw0:6.0f}Hz {bw1:6.0f}Hz\n"
            f"Noise floor:   {nf0:6.1f}dB {nf1:6.1f}dB\n"
            f"Noise ਘਟਿਆ:    {nf0-nf1:+.1f} dB\n"
            f"Bandwidth ਵਧੀ: {bw1-bw0:+.0f} Hz"
        )

    def get_waveform_comparison(self, num_points=400):
        """(original_env, restored_env) for GUI display."""
        def env(a):
            n = len(a); chunk = max(1, n//num_points)
            return np.array([
                float(np.max(np.abs(a[i*chunk:(i+1)*chunk])))
                if (i+1)*chunk <= n else 0.0
                for i in range(num_points)], dtype=np.float32)
        if self._original is None: return None, None
        return env(self._original), env(self._audio)

    def _check(self):
        if self._audio is None:
            raise ValueError("Load audio first: .load(filepath)")


# ═══════════════════════════════════════════════════════════════
#  LEGACY VOICE ARCHIVE — ਕਲਾਕਾਰਾਂ ਦੀ ਵਿਰਾਸਤ ਸੰਭਾਲੋ
# ═══════════════════════════════════════════════════════════════
class LegacyArchive:
    """
    ਮਹਾਨ ਕਲਾਕਾਰਾਂ ਦੀ ਵਿਰਾਸਤ ਦਾ ਡਿਜੀਟਲ ਅਜਾਇਬਘਰ।
    ਹਰ ਕਲਾਕਾਰ ਲਈ: ਬਹਾਲ ਰਿਕਾਰਡਿੰਗਾਂ + ਆਵਾਜ਼ fingerprint +
    ਰਾਗ/ਤਾਲ ਵਿਸ਼ਲੇਸ਼ਣ + RVC voice model (ਜੇ trained ਹੋਵੇ)

    Usage:
        archive = LegacyArchive()
        archive.add_artist("ਬੜੇ ਗ਼ੁਲਾਮ ਅਲੀ ਖਾਂ",
                          era="1902-1968",
                          specialty="ਪਟਿਆਲਾ ਘਰਾਣਾ, ਖ਼ਿਆਲ, ਠੁਮਰੀ")
        archive.add_recording("ਬੜੇ ਗ਼ੁਲਾਮ ਅਲੀ ਖਾਂ",
                             "yaad_piya_ki_restored.wav",
                             raag="ਭੈਰਵੀ", taal="ਦਾਦਰਾ")
    """

    def __init__(self, archive_dir="amrit_legacy_archive"):
        import json
        self.dir = archive_dir
        os.makedirs(archive_dir, exist_ok=True)
        self.index_path = os.path.join(archive_dir, "artists.json")
        self._artists = {}
        if os.path.exists(self.index_path):
            with open(self.index_path, encoding="utf-8") as f:
                self._artists = __import__("json").load(f)

    def _save(self):
        import json
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump(self._artists, f, indent=2, ensure_ascii=False)

    def add_artist(self, name, era="", specialty="", gharana=""):
        if name not in self._artists:
            artist_dir = os.path.join(self.dir, name.replace(" ","_"))
            os.makedirs(artist_dir, exist_ok=True)
            self._artists[name] = {
                "name": name, "era": era,
                "specialty": specialty, "gharana": gharana,
                "recordings": [],
                "added": time.strftime("%Y-%m-%d"),
            }
            self._save()
        return self._artists[name]

    def add_recording(self, artist_name, filepath,
                      raag="", taal="", title="", year=""):
        if artist_name not in self._artists:
            self.add_artist(artist_name)
        artist_dir = os.path.join(
            self.dir, artist_name.replace(" ","_"))
        # Copy file to archive
        import shutil
        dest = os.path.join(artist_dir, os.path.basename(filepath))
        if os.path.abspath(filepath) != os.path.abspath(dest):
            shutil.copy2(filepath, dest)
        rec = {
            "file":  dest,
            "title": title or os.path.basename(filepath),
            "raag":  raag, "taal": taal, "year": year,
            "added": time.strftime("%Y-%m-%d %H:%M"),
        }
        self._artists[artist_name]["recordings"].append(rec)
        self._save()
        return rec

    def list_artists(self):
        return list(self._artists.values())

    def get_artist(self, name):
        return self._artists.get(name)

    def format_archive(self):
        lines = ["═══ ਅਮ੍ਰਿਤ ਵਿਰਾਸਤ ਅਜਾਇਬਘਰ ═══", ""]
        for a in self._artists.values():
            lines.append(f"🎙 {a['name']} ({a.get('era','')})")
            if a.get("gharana"):
                lines.append(f"   ਘਰਾਣਾ: {a['gharana']}")
            if a.get("specialty"):
                lines.append(f"   {a['specialty']}")
            lines.append(f"   ਰਿਕਾਰਡਿੰਗਾਂ: {len(a['recordings'])}")
            for r in a["recordings"][:5]:
                info = r['title']
                if r.get("raag"): info += f" | ਰਾਗ {r['raag']}"
                if r.get("taal"): info += f" | {r['taal']}"
                lines.append(f"     • {info}")
            lines.append("")
        if not self._artists:
            lines.append("(ਅਜੇ ਖਾਲੀ — ਪਹਿਲਾ ਕਲਾਕਾਰ ਜੋੜੋ)")
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("AMRIT RESTORATION — Test")
    print("="*45)

    # ਟੈਸਟ: ਪੁਰਾਣੀ ਰਿਕਾਰਡਿੰਗ ਵਰਗਾ ਸ਼ੋਰ ਵਾਲਾ audio ਬਣਾਓ
    t = np.linspace(0, 5, SR*5, dtype=np.float32)
    # ਸੰਗੀਤ: ਸਧਾਰਨ ਧੁਨ
    music = (0.4*np.sin(2*np.pi*261.63*t) +
             0.3*np.sin(2*np.pi*392*t) +
             0.2*np.sin(2*np.pi*523.25*t))
    # 78rpm ਵਰਗੀਆਂ ਖ਼ਰਾਬੀਆਂ
    noise  = 0.08 * np.random.randn(len(t))              # hiss
    hum    = 0.05 * np.sin(2*np.pi*50*t)                 # 50Hz hum
    clicks = np.zeros(len(t))
    click_pos = np.random.choice(len(t), 60, replace=False)
    clicks[click_pos] = np.random.uniform(-0.7, 0.7, 60) # ਤਵੇ ਦੇ ਕਲਿੱਕ
    old_recording = (music + noise + hum + clicks).astype(np.float32)
    old_recording = np.clip(old_recording, -1, 1)

    sf.write("/tmp/old_78rpm_test.wav", old_recording, SR)
    print("Created noisy test recording: /tmp/old_78rpm_test.wav")

    # ਬਹਾਲੀ
    eng = RestorationEngine()
    eng.load("/tmp/old_78rpm_test.wav")
    eng.full_restore(strength=0.5,
        progress_cb=lambda p,s: print(f"  {p:3d}% {s}"))
    eng.export("/tmp/restored_test.wav")

    print()
    print(eng.compare_report())

    # Archive test
    print()
    arch = LegacyArchive("/tmp/test_archive")
    arch.add_artist("ਬੜੇ ਗ਼ੁਲਾਮ ਅਲੀ ਖਾਂ", era="1902-1968",
                    gharana="ਪਟਿਆਲਾ",
                    specialty="ਖ਼ਿਆਲ, ਠੁਮਰੀ")
    arch.add_recording("ਬੜੇ ਗ਼ੁਲਾਮ ਅਲੀ ਖਾਂ",
                       "/tmp/restored_test.wav",
                       raag="ਭੈਰਵੀ", taal="ਦਾਦਰਾ",
                       title="ਟੈਸਟ ਬਹਾਲੀ")
    print(arch.format_archive())

    print("\n✅ Restoration engine ready!")
