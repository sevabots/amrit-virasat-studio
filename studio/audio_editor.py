"""
audio_editor.py — Amrit Studio Audio Editor engine (v2, 2026-10-27: ਪੂਰਾ ਕੰਟਰੋਲ)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਹੁਣ stereo ਵੀ (ਪਹਿਲਾਂ ਸਿਰਫ਼ mono ਸੀ). ਹਰ ਬਦਲਾਅ undo ਹੋ ਸਕਦਾ ਹੈ (50 ਕਦਮ).
ਜਿੱਥੇ ਲਿਖਿਆ ਹੈ "(ਹਿੱਸਾ)", ਉੱਥੇ start/end ਦਿਓ ਤਾਂ ਸਿਰਫ਼ ਚੁਣੇ ਹਿੱਸੇ ਉੱਤੇ ਲੱਗਦਾ ਹੈ.

  ਕੱਟਣਾ       trim · cut/delete · copy → paste · insert · insert_silence · crop_silence ·
              remove_silence (ਵਿਚਕਾਰਲੀਆਂ ਲੰਬੀਆਂ ਚੁੱਪਾਂ) · split_export (ਹਿੱਸਾ ਵੱਖਰੀ ਫਾਈਲ)
  ਆਵਾਜ਼       gain_db (ਹਿੱਸਾ) · normalize (peak) · loudness (LUFS: YouTube −14, ਆਡੀਓਬੁੱਕ −18 …) ·
              fade_in / fade_out · compressor (ਹਿੱਸਾ) · limiter
  ਸੁਰ/ਰੰਗ     eq (low-cut, high-cut, bass, presence, treble) (ਹਿੱਸਾ) · change_speed · change_pitch
  ਸਫ਼ਾਈ       denoise (DeepFilterNet → noisereduce → built-in) (ਹਿੱਸਾ) · remove_hum (ਸਿਰਫ਼ ਜਿੱਥੇ ਗੂੰਜ ਹੈ)
  ਪ੍ਰਭਾਵ      add_reverb · reverse (ਹਿੱਸਾ) · loop · loop_section
  ਚੈਨਲ       to_mono · to_stereo · pan · swap_channels
  ਮਿਲਾਉਣਾ     mix_in (ਦੂਜੀ ਫਾਈਲ ਕਿਸੇ ਥਾਂ, ਆਪਣੀ ਉੱਚਾਈ ਨਾਲ) · splice (crossfade ਨਾਲ ਜੋੜੋ)
  ਸੇਵ        WAV / MP3 / OGG / FLAC / M4A (ffmpeg), ਕੋਈ ਵੀ sample-rate, ਪੂਰਾ ਜਾਂ ਸਿਰਫ਼ ਹਿੱਸਾ

USAGE:
  from audio_editor import AudioEditor
  ed = AudioEditor().load("recording.wav")
  ed.denoise().eq(low_cut=80).loudness("youtube").fade(0.5, 1.5).export("out.mp3")
"""

import os
import shutil
import subprocess
import tempfile

import numpy as np

try:
    import soundfile as sf
    SF_OK = True
except ImportError:
    SF_OK = False

try:
    import librosa
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

try:
    from pydub import AudioSegment            # noqa: F401  (ਪੁਰਾਣੀ ਅਨੁਕੂਲਤਾ; ਹੁਣ ffmpeg ਸਿੱਧਾ)
    PYDUB_OK = True
except ImportError:
    PYDUB_OK = False

if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
FFMPEG = shutil.which("ffmpeg")

SR = 44100
LOUDNESS_TARGETS = {                           # ਨਾਮ → (LUFS, true-peak ਹੱਦ dBTP)
    "youtube": (-14.0, -1.0), "spotify": (-14.0, -1.0), "instagram": (-14.0, -1.0),
    "podcast": (-16.0, -1.0), "audiobook": (-18.0, -3.0), "broadcast": (-23.0, -1.0),
}


def _db(x):
    return 20 * np.log10(np.maximum(x, 1e-12))


class AudioEditor:
    """
    Non-destructive audio editor with undo/redo. ਹਰ op self ਮੋੜਦਾ ਹੈ (chaining).
    ਅੰਦਰ: float32, shape (n,) mono ਜਾਂ (n, 2) stereo.
    """

    clipboard = None                           # ਸਾਰੇ editors ਵਿੱਚ ਸਾਂਝਾ (copy → ਦੂਜੀ ਫਾਈਲ ਵਿੱਚ paste)

    def __init__(self):
        self._audio = None
        self._sr = SR
        self._filepath = None
        self._undo_stack = []
        self._redo_stack = []
        self._max_undo = 50

    # ─────────────────────────────────────────────────────────
    #  LOAD
    # ─────────────────────────────────────────────────────────
    @staticmethod
    def read_file(filepath, sr=SR, mono=False):
        """ਕੋਈ ਵੀ ਫਾਈਲ (wav/mp3/m4a/flac/ogg, ਜਾਂ video ਦੀ ਆਵਾਜ਼) → (array, sr)."""
        if FFMPEG:
            ch = 1 if mono else 2
            r = subprocess.run([FFMPEG, "-v", "error", "-i", str(filepath), "-vn", "-f", "f32le", "-ac", str(ch),
                                "-ar", str(sr), "-"], capture_output=True)
            if r.returncode == 0 and r.stdout:
                y = np.frombuffer(r.stdout, dtype=np.float32).copy()
                if ch == 2:
                    y = y.reshape(-1, 2)
                    if np.allclose(y[:, 0], y[:, 1], atol=1e-6):     # ਅਸਲ ਵਿੱਚ mono ਫਾਈਲ
                        y = y[:, 0].copy()
                return y, sr
        if not LIBROSA_OK:
            raise ImportError("pip install librosa soundfile  (ਜਾਂ brew install ffmpeg)")
        y, _ = librosa.load(filepath, sr=sr, mono=mono)
        if y.ndim == 2:
            y = y.T.copy()
        return y.astype(np.float32), sr

    def load(self, filepath, mono=False):
        """ਕੋਈ ਵੀ ਆਵਾਜ਼ ਫਾਈਲ ਲੋਡ ਕਰੋ (stereo ਰਹਿੰਦੀ ਹੈ)."""
        self._audio, self._sr = self.read_file(filepath, SR, mono)
        self._filepath = filepath
        self._undo_stack.clear()
        self._redo_stack.clear()
        return self

    def load_array(self, audio_array, sr=SR):
        """numpy array ਤੋਂ ਲੋਡ ((n,), (n,2) ਜਾਂ (2,n))."""
        a = np.asarray(audio_array, dtype=np.float32)
        if a.ndim == 2 and a.shape[0] in (1, 2) and a.shape[1] > a.shape[0]:
            a = a.T
        if a.ndim == 2 and a.shape[1] == 1:
            a = a[:, 0]
        self._audio = a.copy()
        self._sr = sr
        self._undo_stack.clear()
        self._redo_stack.clear()
        return self

    # ─────────────────────────────────────────────────────────
    #  UNDO / REDO
    # ─────────────────────────────────────────────────────────
    def _push_undo(self):
        if self._audio is not None:
            self._undo_stack.append(self._audio.copy())
            if len(self._undo_stack) > self._max_undo:
                self._undo_stack.pop(0)
            self._redo_stack.clear()

    def undo(self):
        if self._undo_stack:
            self._redo_stack.append(self._audio.copy())
            self._audio = self._undo_stack.pop()
        return self

    def redo(self):
        if self._redo_stack:
            self._undo_stack.append(self._audio.copy())
            self._audio = self._redo_stack.pop()
        return self

    # ─────────────────────────────────────────────────────────
    #  PROPERTIES
    # ─────────────────────────────────────────────────────────
    @property
    def duration(self):
        return 0.0 if self._audio is None else len(self._audio) / self._sr

    @property
    def samples(self):
        return 0 if self._audio is None else len(self._audio)

    @property
    def channels(self):
        return 0 if self._audio is None else (1 if self._audio.ndim == 1 else self._audio.shape[1])

    @property
    def sr(self):
        return self._sr

    @property
    def audio(self):
        return self._audio

    def mono_view(self):
        if self._audio is None:
            return None
        return self._audio if self._audio.ndim == 1 else self._audio.mean(axis=1)

    def info(self):
        if self._audio is None:
            return {"loaded": False}
        m = self.mono_view()
        return {
            "loaded": True, "file": self._filepath or "array", "duration": round(self.duration, 3),
            "samples": self.samples, "sr": self._sr, "channels": self.channels,
            "rms_db": round(float(_db(np.sqrt(np.mean(m ** 2)))), 1),
            "peak": round(float(np.max(np.abs(self._audio))), 4),
            "lufs": self.measure_lufs(), "undo_steps": len(self._undo_stack),
        }

    # ─────────────────────────────────────────────────────────
    #  INTERNAL HELPERS
    # ─────────────────────────────────────────────────────────
    def _check(self):
        if self._audio is None:
            raise ValueError("ਪਹਿਲਾਂ ਕੋਈ ਆਵਾਜ਼ ਲੋਡ ਕਰੋ (No audio loaded)")

    def _idx(self, sec):
        return int(max(0, min(round(float(sec) * self._sr), len(self._audio))))

    def _span(self, start, end):
        """(s, e) samples; None → ਪੂਰੀ ਫਾਈਲ."""
        s = 0 if start is None else self._idx(start)
        e = len(self._audio) if end is None else self._idx(end)
        return (s, e) if e > s else (0, len(self._audio))

    def _like(self, x):
        """x ਨੂੰ ਮੌਜੂਦਾ ਚੈਨਲਾਂ ਵਰਗਾ ਬਣਾਓ."""
        x = np.asarray(x, dtype=np.float32)
        if x.ndim == 2 and x.shape[0] in (1, 2) and x.shape[1] > 2:
            x = x.T
        if self._audio.ndim == 1 and x.ndim == 2:
            return x.mean(axis=1)
        if self._audio.ndim == 2 and x.ndim == 1:
            return np.stack([x, x], axis=1)
        return x

    def _region(self, fn, start=None, end=None, edge_ms=8):
        """fn(segment) → ਨਵਾਂ segment (ਉਹੀ ਲੰਬਾਈ), ਸਿਰਫ਼ [start, end] ਉੱਤੇ; ਕਿਨਾਰੇ ਨਰਮ (ਕਲਿੱਕ ਨਹੀਂ)."""
        self._check()
        self._push_undo()
        s, e = self._span(start, end)
        seg = self._audio[s:e]
        new = np.asarray(fn(seg.copy()), dtype=np.float32)
        new = new[:len(seg)] if len(new) >= len(seg) else np.concatenate(
            [new, np.zeros((len(seg) - len(new),) + seg.shape[1:], np.float32)])
        if (start is not None or end is not None) and len(seg) > 4:
            k = min(len(seg) // 2, int(self._sr * edge_ms / 1000))
            if k > 0:
                up = np.linspace(0, 1, k, dtype=np.float32)
                if seg.ndim == 2:
                    up = up[:, None]
                down = up[::-1]
                new[:k] = seg[:k] * (1 - up) + new[:k] * up          # ਅਸਲ → ਨਵਾਂ
                new[-k:] = new[-k:] * down + seg[-k:] * (1 - down)   # ਨਵਾਂ → ਅਸਲ
        out = self._audio.copy()
        out[s:e] = new
        self._audio = out
        return self

    def _per_channel(self, x, fn):
        if x.ndim == 1:
            return fn(x)
        return np.stack([fn(x[:, c]) for c in range(x.shape[1])], axis=1)

    # ─────────────────────────────────────────────────────────
    #  CUT / TRIM / CLIPBOARD
    # ─────────────────────────────────────────────────────────
    def trim(self, start_sec=0.0, end_sec=None):
        """ਸਿਰਫ਼ start → end ਰੱਖੋ."""
        self._check()
        self._push_undo()
        s, e = self._span(start_sec, end_sec)
        self._audio = self._audio[s:e].copy()
        return self

    def cut(self, start_sec, end_sec):
        """start → end ਹਟਾਓ (ਕਲਿੱਪਬੋਰਡ ਵਿੱਚ ਵੀ ਜਾਂਦਾ ਹੈ)."""
        self._check()
        s, e = self._span(start_sec, end_sec)
        AudioEditor.clipboard = (self._audio[s:e].copy(), self._sr)
        self._push_undo()
        self._audio = np.concatenate([self._audio[:s], self._audio[e:]])
        return self

    def delete(self, start_sec, end_sec):
        """ਹਟਾਓ (ਕਲਿੱਪਬੋਰਡ ਨੂੰ ਛੇੜੇ ਬਿਨਾਂ)."""
        self._check()
        self._push_undo()
        s, e = self._span(start_sec, end_sec)
        self._audio = np.concatenate([self._audio[:s], self._audio[e:]])
        return self

    def copy_region(self, start_sec, end_sec):
        self._check()
        s, e = self._span(start_sec, end_sec)
        AudioEditor.clipboard = (self._audio[s:e].copy(), self._sr)
        return self

    def paste(self, position_sec, replace_end=None):
        """ਕਲਿੱਪਬੋਰਡ ਇੱਥੇ ਪਾਓ (replace_end ਦਿਓ ਤਾਂ position→replace_end ਦੀ ਥਾਂ)."""
        self._check()
        if AudioEditor.clipboard is None:
            raise ValueError("ਕਲਿੱਪਬੋਰਡ ਖ਼ਾਲੀ ਹੈ — ਪਹਿਲਾਂ Copy/Cut ਕਰੋ")
        clip, csr = AudioEditor.clipboard
        if csr != self._sr and LIBROSA_OK:
            clip = self._per_channel(clip, lambda c: librosa.resample(c, orig_sr=csr, target_sr=self._sr))
        clip = self._like(clip)
        self._push_undo()
        p = self._idx(position_sec)
        q = self._idx(replace_end) if replace_end is not None else p
        self._audio = np.concatenate([self._audio[:p], clip, self._audio[max(p, q):]])
        return self

    def insert(self, other_audio, position_sec):
        """ਹੋਰ ਆਵਾਜ਼ ਕਿਸੇ ਥਾਂ ਪਾਓ."""
        self._check()
        self._push_undo()
        p = self._idx(position_sec)
        self._audio = np.concatenate([self._audio[:p], self._like(other_audio), self._audio[p:]])
        return self

    def insert_silence(self, position_sec, seconds=1.0):
        self._check()
        shape = (int(seconds * self._sr),) + self._audio.shape[1:]
        return self.insert(np.zeros(shape, np.float32), position_sec)

    def crop_silence(self, threshold_db=-50.0, padding_sec=0.05):
        """ਸ਼ੁਰੂ ਅਤੇ ਅੰਤ ਦੀ ਚੁੱਪ ਕੱਟੋ."""
        self._check()
        m = np.abs(self.mono_view())
        th = 10 ** (threshold_db / 20)
        idx = np.where(m > th)[0]
        if not len(idx):
            return self
        pad = int(padding_sec * self._sr)
        return self.trim(max(0, idx[0] - pad) / self._sr, min(len(m), idx[-1] + pad) / self._sr)

    def silent_regions(self, threshold_db=-40.0, min_silence_sec=0.5):
        """[(start, end)] ਸਕਿੰਟਾਂ ਵਿੱਚ."""
        self._check()
        hop = 512
        m = self.mono_view()
        n = len(m) // hop
        if n == 0:
            return []
        rms = np.sqrt(np.mean(m[:n * hop].reshape(n, hop) ** 2, axis=1))
        quiet = _db(rms) < threshold_db
        out, start = [], None
        for i, q in enumerate(list(quiet) + [False]):
            if q and start is None:
                start = i
            elif not q and start is not None:
                if (i - start) * hop / self._sr >= min_silence_sec:
                    out.append((start * hop / self._sr, i * hop / self._sr))
                start = None
        return out

    def remove_silence(self, threshold_db=-40.0, min_silence_sec=0.5, keep_sec=0.15):
        """ਵਿਚਕਾਰਲੀਆਂ ਲੰਬੀਆਂ ਚੁੱਪਾਂ ਛੋਟੀਆਂ ਕਰੋ (keep_sec ਚੁੱਪ ਰਹਿੰਦੀ ਹੈ ਤਾਂ ਜੋ ਸਾਹ ਕੁਦਰਤੀ ਰਹੇ)."""
        regions = self.silent_regions(threshold_db, min_silence_sec)
        if not regions:
            return self
        self._push_undo()
        parts, t = [], 0
        k = int(keep_sec * self._sr)
        for a, b in regions:
            a, b = int(a * self._sr), int(b * self._sr)
            parts.append(self._audio[t:a + k // 2])
            t = max(a + k // 2, b - k // 2)
        parts.append(self._audio[t:])
        self._audio = np.concatenate(parts)
        return self

    # ─────────────────────────────────────────────────────────
    #  FADE / VOLUME / LOUDNESS
    # ─────────────────────────────────────────────────────────
    def _env(self, n, rising, curve):
        x = np.linspace(0.0, 1.0, n, dtype=np.float32)
        env = x ** 2 if curve == "log" else (np.sin(x * np.pi / 2) if curve == "smooth" else x)
        env = env if rising else env[::-1]
        return env if self._audio.ndim == 1 else env[:, None]

    def fade_in(self, duration_sec=1.0, curve="linear"):
        self._check()
        n = min(int(duration_sec * self._sr), len(self._audio))
        if n > 0:
            self._push_undo()
            self._audio = self._audio.copy()
            self._audio[:n] *= self._env(n, True, curve)
        return self

    def fade_out(self, duration_sec=1.0, curve="linear"):
        self._check()
        n = min(int(duration_sec * self._sr), len(self._audio))
        if n > 0:
            self._push_undo()
            self._audio = self._audio.copy()
            self._audio[-n:] *= self._env(n, False, curve)
        return self

    def fade(self, in_sec=0.5, out_sec=0.5):
        return self.fade_in(in_sec).fade_out(out_sec)

    def set_volume(self, factor, start=None, end=None):
        return self._region(lambda x: np.clip(x * float(factor), -1.0, 1.0), start, end)

    def gain_db(self, db, start=None, end=None):
        return self.set_volume(10 ** (float(db) / 20), start, end)

    def normalize(self, target_db=-1.0, start=None, end=None):
        """Peak ਨੂੰ target_db ਤੱਕ."""
        def f(x):
            p = np.max(np.abs(x))
            return x if p < 1e-9 else x * (10 ** (target_db / 20) / p)
        return self._region(f, start, end)

    def measure_lufs(self):
        """Integrated loudness (LUFS) — pyloudnorm ਹੋਵੇ ਤਾਂ ਮਿਆਰੀ, ਨਹੀਂ ਤਾਂ K-weighting ਤੋਂ ਬਿਨਾਂ ਅੰਦਾਜ਼ਾ."""
        if self._audio is None or len(self._audio) < self._sr * 0.5:
            return None
        try:
            import pyloudnorm as pyln
            v = pyln.Meter(self._sr).integrated_loudness(self._audio)
            return round(float(v), 1) if np.isfinite(v) else None
        except Exception:
            m = self.mono_view()
            return round(float(_db(np.sqrt(np.mean(m ** 2)))) - 0.7, 1)

    def loudness(self, target="youtube", ceiling_db=None):
        """ਪਲੇਟਫਾਰਮ ਦੀ ਉੱਚਾਈ ਤੱਕ (LUFS) + ਹੱਦ ਤੋਂ ਉੱਪਰ ਨਾ ਜਾਵੇ (limiter)."""
        self._check()
        if isinstance(target, str):
            lufs, ceil = LOUDNESS_TARGETS[target]
        else:
            lufs, ceil = float(target), -1.0
        ceil = ceiling_db if ceiling_db is not None else ceil
        now = self.measure_lufs()
        if now is None:
            return self
        self._push_undo()
        self._audio = (self._audio * 10 ** ((lufs - now) / 20)).astype(np.float32)
        self._limit(ceil)
        return self

    def _limit(self, ceiling_db=-1.0, release_ms=60):
        """ਸਧਾਰਨ look-ahead peak limiter: ਸਿਰਫ਼ ਜਿੱਥੇ ਹੱਦ ਪਾਰ ਹੋਵੇ ਉੱਥੇ ਨੀਵਾਂ, ਫਿਰ ਨਰਮ ਵਾਪਸੀ."""
        c = 10 ** (ceiling_db / 20)
        peak = np.abs(self._audio) if self._audio.ndim == 1 else np.max(np.abs(self._audio), axis=1)
        if peak.max() <= c:
            return
        hop = 32
        n = int(np.ceil(len(peak) / hop))
        bp = np.pad(peak, (0, n * hop - len(peak))).reshape(n, hop).max(axis=1)
        g = np.minimum(1.0, c / np.maximum(bp, 1e-9))
        g = np.minimum(g, np.concatenate([g[1:], [1.0]]))          # ਇੱਕ block ਅੱਗੇ ਵੇਖੋ
        a = np.exp(-hop / (release_ms / 1000 * self._sr))
        sm = np.empty_like(g)
        cur = 1.0
        for i in range(n):
            cur = g[i] if g[i] < cur else a * cur + (1 - a) * g[i]
            sm[i] = cur
        gs = np.interp(np.arange(len(peak)), np.arange(n) * hop + hop / 2, sm).astype(np.float32)
        gs = np.minimum(gs, np.repeat(sm, hop)[:len(peak)])
        self._audio = (self._audio * (gs if self._audio.ndim == 1 else gs[:, None])).astype(np.float32)
        self._audio = np.clip(self._audio, -c, c)

    @staticmethod
    def _min_filter(g, w):
        try:
            from scipy.ndimage import minimum_filter1d
            return minimum_filter1d(g, size=2 * w + 1, mode="nearest")
        except Exception:
            return g

    def limiter(self, ceiling_db=-1.0):
        self._check()
        self._push_undo()
        self._limit(ceiling_db)
        return self

    def compressor(self, threshold_db=-18.0, ratio=3.0, attack_ms=10, release_ms=120, makeup_db=None,
                   start=None, end=None):
        """ਉੱਚੀਆਂ ਥਾਵਾਂ ਨੀਵੀਆਂ, ਬਰਾਬਰ ਆਵਾਜ਼ (ਬੋਲ/ਕਥਾ/ਗਾਇਕੀ ਲਈ). makeup None → ਆਪੇ."""
        sr = self._sr

        def f(x):
            m = np.abs(x) if x.ndim == 1 else np.max(np.abs(x), axis=1)
            hop = 64
            n = int(np.ceil(len(m) / hop))
            env = np.array([m[i * hop:(i + 1) * hop].max() for i in range(n)]) if n else np.zeros(1)
            lvl = _db(env)
            over = np.maximum(0.0, lvl - threshold_db)
            gr = -over * (1 - 1 / float(ratio))
            aa = np.exp(-hop / (attack_ms / 1000 * sr))
            ar = np.exp(-hop / (release_ms / 1000 * sr))
            sm = np.empty_like(gr)
            cur = 0.0
            for i, v in enumerate(gr):
                cur = aa * cur + (1 - aa) * v if v < cur else ar * cur + (1 - ar) * v
                sm[i] = cur
            g = 10 ** (np.interp(np.arange(len(m)), np.arange(n) * hop + hop / 2, sm) / 20)
            mk = (-np.median(sm[sm < 0]) * 0.5) if makeup_db is None and np.any(sm < 0) else (makeup_db or 0.0)
            g = g * 10 ** (mk / 20)
            y = x * (g if x.ndim == 1 else g[:, None])
            return np.clip(y, -1, 1)
        return self._region(f, start, end)

    # ─────────────────────────────────────────────────────────
    #  EQ (ਸੁਰ ਦਾ ਰੰਗ)
    # ─────────────────────────────────────────────────────────
    def eq(self, low_cut=None, high_cut=None, bass_db=0.0, presence_db=0.0, treble_db=0.0,
           start=None, end=None):
        """low_cut Hz (ਹੇਠਲੀ ਗੂੰਜ/ਹਵਾ ਹਟਾਓ, ਜਿਵੇਂ 80) · high_cut Hz (ਸਿਸਕਾਰ ਹਟਾਓ, ਜਿਵੇਂ 12000) ·
        bass 100 Hz shelf · presence 3 kHz (ਬੋਲ ਸਾਫ਼) · treble 10 kHz shelf (dB)."""
        from scipy.signal import butter, sosfiltfilt, lfilter
        sr = self._sr

        def biquad(kind, f0, gain_db, q=0.707):
            A = 10 ** (gain_db / 40)
            w = 2 * np.pi * f0 / sr
            cw, sw = np.cos(w), np.sin(w)
            if kind == "peak":
                al = sw / (2 * q)
                b = [1 + al * A, -2 * cw, 1 - al * A]
                a = [1 + al / A, -2 * cw, 1 - al / A]
            else:
                al = sw / 2 * np.sqrt(2)
                s = 1 if kind == "low" else -1
                b = [A * ((A + 1) - s * (A - 1) * cw + 2 * np.sqrt(A) * al),
                     s * 2 * A * ((A - 1) - s * (A + 1) * cw),
                     A * ((A + 1) - s * (A - 1) * cw - 2 * np.sqrt(A) * al)]
                a = [(A + 1) + s * (A - 1) * cw + 2 * np.sqrt(A) * al,
                     -s * 2 * ((A - 1) + s * (A + 1) * cw),
                     (A + 1) + s * (A - 1) * cw - 2 * np.sqrt(A) * al]
            return np.array(b) / a[0], np.array(a) / a[0]

        def f(x):
            def one(c):
                y = c.astype(np.float64)
                if low_cut:
                    y = sosfiltfilt(butter(2, float(low_cut), "highpass", fs=sr, output="sos"), y)
                if high_cut and high_cut < sr / 2 - 100:
                    y = sosfiltfilt(butter(4, float(high_cut), "lowpass", fs=sr, output="sos"), y)
                if bass_db:
                    y = lfilter(*biquad("low", 100.0, bass_db), y)
                if presence_db:
                    y = lfilter(*biquad("peak", 3000.0, presence_db, 0.9), y)
                if treble_db:
                    y = lfilter(*biquad("high", 10000.0, treble_db), y)
                return np.clip(y, -1, 1).astype(np.float32)
            return self._per_channel(x, one)
        return self._region(f, start, end)

    # ─────────────────────────────────────────────────────────
    #  ਸਫ਼ਾਈ
    # ─────────────────────────────────────────────────────────
    def denoise(self, strength=0.9, start=None, end=None, kind="auto"):
        """ਸ਼ੋਰ ਸਫ਼ਾਈ. kind: "speech" (ਬੋਲ/ਕਥਾ: DeepFilterNet ਜੇ ਲੱਗਾ) | "music" (ਸੰਗੀਤ: ਨਰਮ spectral gate)
        | "auto" (= speech ਵਾਲਾ ਕ੍ਰਮ). ਜੋ ਵਰਤਿਆ ਉਹ self.last_engine ਵਿੱਚ."""
        sr = self._sr
        used = {}

        def f(x):
            try:
                from neural_engines import Denoiser
                d = Denoiser(prefer="builtin" if kind == "music" else "auto")

                def one(c):
                    r = d.denoise(c, sr, strength)
                    y = r[0] if isinstance(r, tuple) else r
                    if isinstance(r, tuple) and len(r) > 1:
                        used["engine"] = r[1]
                    return np.asarray(y, np.float32)[:len(c)]
            except Exception:
                def one(c):                             # spectral gating (ਕੋਈ library ਨਹੀਂ)
                    used["engine"] = "built-in"
                    return _spectral_gate(c, sr, strength)
            return self._per_channel(x, one)
        self._region(f, start, end)
        self.last_engine = used.get("engine", "")
        return self

    def remove_hum(self, start=None, end=None):
        """ਬਿਜਲੀ ਦੀ ਗੂੰਜ (50/60 Hz) — ਸਿਰਫ਼ ਜਿੱਥੇ ਸੱਚਮੁੱਚ ਹੈ (audio_repair, ਮਾਪ ਕੇ)."""
        sr = self._sr
        rep = {}

        def f(x):
            from audio_repair import remove_hum_adaptive

            def one(c):
                y, r = remove_hum_adaptive(c, sr)
                rep.update(r)
                return y
            return self._per_channel(x, one)
        self._region(f, start, end)
        self.last_hum_report = rep
        return self

    # ─────────────────────────────────────────────────────────
    #  SPEED / PITCH / EFFECTS
    # ─────────────────────────────────────────────────────────
    def change_speed(self, factor):
        """ਰਫ਼ਤਾਰ ਬਦਲੋ, ਸੁਰ ਉਹੀ."""
        if not LIBROSA_OK:
            return self
        self._check()
        self._push_undo()
        self._audio = self._per_channel(self._audio, lambda c: librosa.effects.time_stretch(c, rate=float(factor)))
        return self

    def change_pitch(self, semitones):
        """ਸੁਰ ਬਦਲੋ (semitones; ਅੱਧਾ ਸੁਰ = 1), ਰਫ਼ਤਾਰ ਉਹੀ."""
        if not LIBROSA_OK:
            return self
        self._check()
        self._push_undo()
        self._audio = self._per_channel(self._audio, lambda c: librosa.effects.pitch_shift(
            c, sr=self._sr, n_steps=float(semitones)))
        return self

    def reverse(self, start=None, end=None):
        return self._region(lambda x: x[::-1].copy(), start, end, edge_ms=0)

    def loop(self, times=2):
        self._check()
        self._push_undo()
        reps = (int(times),) + (1,) * (self._audio.ndim - 1)
        self._audio = np.tile(self._audio, reps)
        return self

    def loop_section(self, start_sec, end_sec, times=2):
        self._check()
        self._push_undo()
        s, e = self._span(start_sec, end_sec)
        reps = (int(times),) + (1,) * (self._audio.ndim - 1)
        self._audio = np.concatenate([self._audio[:s], np.tile(self._audio[s:e], reps), self._audio[e:]])
        return self

    def add_reverb(self, amount=0.3, decay_sec=0.8, start=None, end=None):
        """ਕਮਰੇ ਦੀ ਗੂੰਜ (FFT convolution, ਪੂਰੀ decay)."""
        sr = self._sr
        rng = np.random.default_rng(7)
        ir_n = max(256, int(sr * decay_sec))
        ir = rng.standard_normal(ir_n) * np.exp(-6.9 * np.arange(ir_n) / ir_n)
        ir[: int(0.01 * sr)] *= np.linspace(0, 1, int(0.01 * sr))
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9

        def f(x):
            from scipy.signal import fftconvolve

            def one(c):
                wet = fftconvolve(c, ir)[:len(c)]
                wet *= (np.sqrt(np.mean(c ** 2)) + 1e-9) / (np.sqrt(np.mean(wet ** 2)) + 1e-9)
                return np.clip(c * (1 - amount * 0.5) + wet * amount, -1, 1).astype(np.float32)
            return self._per_channel(x, one)
        return self._region(f, start, end)

    # ─────────────────────────────────────────────────────────
    #  ਚੈਨਲ
    # ─────────────────────────────────────────────────────────
    def to_mono(self):
        self._check()
        if self._audio.ndim == 2:
            self._push_undo()
            self._audio = self._audio.mean(axis=1).astype(np.float32)
        return self

    def to_stereo(self):
        self._check()
        if self._audio.ndim == 1:
            self._push_undo()
            self._audio = np.stack([self._audio, self._audio], axis=1)
        return self

    def pan(self, position=0.0):
        """-1 = ਪੂਰਾ ਖੱਬੇ, 0 = ਵਿਚਕਾਰ, +1 = ਪੂਰਾ ਸੱਜੇ (constant-power)."""
        self.to_stereo()
        self._push_undo()
        th = (float(position) + 1) * np.pi / 4
        m = self._audio.mean(axis=1)
        self._audio = np.stack([m * np.cos(th), m * np.sin(th)], axis=1).astype(np.float32) * np.sqrt(2)
        self._audio = np.clip(self._audio, -1, 1)
        return self

    def swap_channels(self):
        self._check()
        if self._audio.ndim == 2:
            self._push_undo()
            self._audio = self._audio[:, ::-1].copy()
        return self

    # ─────────────────────────────────────────────────────────
    #  ਮਿਲਾਉਣਾ / ਜੋੜਨਾ
    # ─────────────────────────────────────────────────────────
    def mix_in(self, other, position_sec=0.0, gain_db=0.0, loop=False):
        """ਦੂਜੀ ਆਵਾਜ਼ (ਫਾਈਲ ਜਾਂ array) ਉੱਤੇ ਮਿਲਾਓ — ਪਿਛੋਕੜ ਸੰਗੀਤ, ਤਾਨਪੁਰਾ, ਦੂਜੀ layer."""
        self._check()
        if isinstance(other, (str, os.PathLike)):
            other, _ = self.read_file(other, self._sr, mono=self._audio.ndim == 1)
        other = self._like(other) * 10 ** (float(gain_db) / 20)
        p = self._idx(position_sec)
        need = len(self._audio) - p
        if loop and len(other) and len(other) < need:
            reps = (int(np.ceil(need / len(other))),) + (1,) * (other.ndim - 1)
            other = np.tile(other, reps)[:need]
        self._push_undo()
        end = p + len(other)
        if end > len(self._audio):
            pad = np.zeros((end - len(self._audio),) + self._audio.shape[1:], np.float32)
            self._audio = np.concatenate([self._audio, pad])
        out = self._audio.copy()
        out[p:end] += other
        self._audio = np.clip(out, -1, 1)
        return self

    def splice(self, other_editor, crossfade_sec=0.05):
        """ਦੂਜੇ AudioEditor ਦੀ ਆਵਾਜ਼ ਅਖ਼ੀਰ ਵਿੱਚ, crossfade ਨਾਲ."""
        if not isinstance(other_editor, AudioEditor) or other_editor.audio is None:
            return self
        self._check()
        self._push_undo()
        a1, a2 = self._audio, self._like(other_editor.audio)
        cf = int(crossfade_sec * self._sr)
        if cf <= 0 or cf >= len(a1) or cf >= len(a2):
            self._audio = np.concatenate([a1, a2])
            return self
        fo = np.linspace(1.0, 0.0, cf, dtype=np.float32)
        fi = 1.0 - fo
        if a1.ndim == 2:
            fo, fi = fo[:, None], fi[:, None]
        self._audio = np.concatenate([a1[:-cf], a1[-cf:] * fo + a2[:cf] * fi, a2[cf:]])
        return self

    # ─────────────────────────────────────────────────────────
    #  WAVEFORM DATA (GUI)
    # ─────────────────────────────────────────────────────────
    def get_waveform_peaks(self, num_points=800, start=None, end=None):
        """(peaks_pos, peaks_neg) — [start, end] ਸਕਿੰਟਾਂ ਦੇ ਹਿੱਸੇ ਲਈ (zoom)."""
        if self._audio is None:
            return np.zeros(num_points), np.zeros(num_points)
        m = self.mono_view()
        s = 0 if start is None else self._idx(start)
        e = len(m) if end is None else max(s + 1, self._idx(end))
        seg = m[s:e]
        n = len(seg)
        if n < num_points:
            x = np.interp(np.linspace(0, n - 1, num_points), np.arange(n), seg) if n > 1 else np.zeros(num_points)
            return np.maximum(x, 0).astype(np.float32), np.minimum(x, 0).astype(np.float32)
        cut = (n // num_points) * num_points
        blk = seg[:cut].reshape(num_points, -1)
        return blk.max(axis=1).astype(np.float32), blk.min(axis=1).astype(np.float32)

    def get_rms_envelope(self, num_points=400):
        if self._audio is None:
            return np.zeros(num_points)
        m = self.mono_view()
        cut = (len(m) // num_points) * num_points
        if cut == 0:
            return np.zeros(num_points)
        return np.sqrt(np.mean(m[:cut].reshape(num_points, -1) ** 2, axis=1)).astype(np.float32)

    # ─────────────────────────────────────────────────────────
    #  EXPORT
    # ─────────────────────────────────────────────────────────
    def region_array(self, start=None, end=None):
        self._check()
        s, e = self._span(start, end)
        return self._audio[s:e]

    def export(self, filepath, bitrate="192k", start=None, end=None, sr=None):
        """ਫਾਈਲ ਦੇ ਨਾਮ ਤੋਂ ਕਿਸਮ: .wav .mp3 .ogg .flac .m4a. start/end → ਸਿਰਫ਼ ਉਹ ਹਿੱਸਾ. sr → ਨਵਾਂ sample-rate."""
        self._check()
        if not SF_OK:
            raise ImportError("pip install soundfile")
        filepath = str(filepath)
        os.makedirs(os.path.dirname(os.path.abspath(filepath)) or ".", exist_ok=True)
        y = self.region_array(start, end)
        ext = os.path.splitext(filepath)[1].lower()
        if ext in (".wav", "") and not sr:
            sf.write(filepath if ext else filepath + ".wav", y, self._sr, subtype="PCM_16")
            return filepath
        if not FFMPEG:
            wav = os.path.splitext(filepath)[0] + ".wav"
            sf.write(wav, y, self._sr, subtype="PCM_16")
            print("[AudioEditor] ffmpeg ਨਹੀਂ — WAV ਸੇਵ ਕੀਤੀ (brew install ffmpeg)")
            return wav
        codec = {".mp3": ["-c:a", "libmp3lame", "-b:a", bitrate], ".ogg": ["-c:a", "libvorbis", "-q:a", "6"],
                 ".flac": ["-c:a", "flac"], ".m4a": ["-c:a", "aac", "-b:a", bitrate],
                 ".wav": ["-c:a", "pcm_s16le"]}.get(ext, ["-c:a", "pcm_s16le"])
        with tempfile.TemporaryDirectory() as td:
            tmp = os.path.join(td, "x.wav")
            sf.write(tmp, y, self._sr, subtype="FLOAT")
            cmd = [FFMPEG, "-y", "-v", "error", "-i", tmp, *codec] + (["-ar", str(int(sr))] if sr else []) + [filepath]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(r.stderr[-300:])
        return filepath

    def export_wav(self, filepath):
        return self.export(filepath if filepath.lower().endswith(".wav") else filepath + ".wav")

    def export_mp3(self, filepath, bitrate="192k"):
        return self.export(filepath, bitrate)

    def export_ogg(self, filepath, quality=5):
        return self.export(filepath)

    def split_export(self, start, end, filepath):
        """ਸਿਰਫ਼ ਚੁਣਿਆ ਹਿੱਸਾ ਵੱਖਰੀ ਫਾਈਲ ਵਜੋਂ (ਮੂਲ ਨਹੀਂ ਬਦਲਦਾ)."""
        return self.export(filepath, start=start, end=end)

    # ─────────────────────────────────────────────────────────
    def reset(self):
        self._undo_stack.clear()
        self._redo_stack.clear()
        return self

    def copy(self):
        new = AudioEditor()
        if self._audio is not None:
            new._audio = self._audio.copy()
        new._sr = self._sr
        new._filepath = self._filepath
        return new

    def __repr__(self):
        if self._audio is None:
            return "AudioEditor(empty)"
        return (f"AudioEditor({self.duration:.2f}s | {self._sr}Hz | {self.channels}ch | "
                f"peak:{np.max(np.abs(self._audio)):.3f} | undo:{len(self._undo_stack)})")


def _spectral_gate(y, sr, strength=0.9):
    """ਸਾਦੀ spectral gating: ਸਭ ਤੋਂ ਸ਼ਾਂਤ 10% frames ਤੋਂ ਸ਼ੋਰ ਦਾ ਨਕਸ਼ਾ, ਫਿਰ ਹੇਠਾਂ ਵਾਲਾ ਹਿੱਸਾ ਨੀਵਾਂ."""
    from scipy.signal import stft, istft
    f, t, Z = stft(y, sr, nperseg=2048, noverlap=1536)
    mag = np.abs(Z)
    energy = mag.mean(axis=0)
    quiet = mag[:, energy <= np.percentile(energy, 10)]
    noise = (quiet.mean(axis=1) + 2 * quiet.std(axis=1))[:, None] if quiet.size else mag.min(axis=1, keepdims=True)
    mask = np.clip((mag - noise * 1.5) / (mag + 1e-9), 0, 1)
    mask = (1 - strength) + strength * mask
    _, out = istft(Z * mask, sr, nperseg=2048, noverlap=1536)
    out = out[:len(y)]
    return np.pad(out, (0, len(y) - len(out))).astype(np.float32)
