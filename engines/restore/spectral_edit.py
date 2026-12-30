# -*- coding: utf-8 -*-
"""
spectral_edit.py — 🩹 ਸਪੈਕਟ੍ਰਮ ਉੱਤੇ ਹੱਥ ਨਾਲ ਮੁਰੰਮਤ · spectral repair by hand (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Idea from iZotope RX's spectral editor: see the recording as a picture (time → right, pitch → up,
loudness → brightness), draw a box around one unwanted sound — a cough, a phone ring, a chair creak,
a click the automatic tools missed — and remove only that, leaving the singing around it.

  doc = Spectral.open(path)            whole file, every channel (only the audio is kept in memory, so an
                                        hour-long katha is fine; the STFT 2048 / hop 512 is made just around a box)
  doc.repair(t0, t1, f0, f1)           🩹 fill the box from the sound just before and after it
                                        (per frequency, log-magnitude interpolation between before
                                        and after, original phase kept, silence stays silent)
  doc.attenuate(t0, t1, f0, f1, db)    🔉 turn the box down by `db` (soft edges)
  doc.undo() / doc.redo()
  doc.image(t0, t1, w, h)              RGB picture for the screen (log frequency axis)
  doc.render() → (n, ch) audio          doc.save() → new 24-bit wav (the original is never changed)

Each change is made on the STFT of the box and its surroundings and written straight back into the
audio (overlap-add), so sound outside the box stays as it was (to within rounding, about −130 dB).
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import istft, stft

import amrit_paths

OUT_DIR = amrit_paths.ROOT / "media_library" / "spectral"
N_FFT, HOP = 2048, 512
FMIN = 30.0


def load(path, sr_fallback=44100):
    """Any audio/video file → (float32 array (n, ch), sr)."""
    try:
        y, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return y, sr
    except Exception:
        pass
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(sr_fallback), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError("ਫਾਈਲ ਪੜ੍ਹੀ ਨਹੀਂ ਗਈ: " + r.stderr.decode("utf-8", "ignore")[-200:])
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy(), sr_fallback


def _palette():
    """Black → purple → orange → pale yellow (like RX / 'inferno'), 256 steps."""
    stops = np.array([[0, 0, 4], [40, 11, 84], [101, 21, 110], [159, 42, 99], [212, 72, 66],
                      [245, 125, 21], [250, 193, 39], [252, 255, 164]], float)
    x = np.linspace(0, len(stops) - 1, 256)
    i = np.minimum(x.astype(int), len(stops) - 2)
    f = (x - i)[:, None]
    return (stops[i] * (1 - f) + stops[i + 1] * f).astype(np.uint8)


PALETTE = _palette()


class Spectral:
    def __init__(self, y, sr, source=None):
        self.y = np.array(y, np.float32)
        if self.y.ndim == 1:
            self.y = self.y[:, None]
        self.sr = int(sr)
        self.source = source
        self.n = len(self.y)
        self.freqs = np.fft.rfftfreq(N_FFT, 1 / self.sr)
        self._undo, self._redo = [], []
        self.edits = []
        self.version = 0
        self._top = None

    @classmethod
    def open(cls, path):
        y, sr = load(path)
        return cls(y, sr, source=str(path))

    @property
    def duration(self):
        return self.n / self.sr

    # ── ਥਾਂ ──
    def _rows(self, f0, f1):
        lo, hi = sorted((max(0.0, f0), max(0.0, f1)))
        a = int(np.searchsorted(self.freqs, lo, "left"))
        b = int(np.searchsorted(self.freqs, hi, "right"))
        return max(0, a), min(len(self.freqs), max(b, a + 1))

    @staticmethod
    def _taper(n, edge):
        w = np.ones(n)
        e = min(edge, n // 2)
        if e > 0:
            r = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, e + 2)[1:-1])
            w[:e], w[n - e:] = r, r[::-1]
        return w

    def _edit(self, t0, t1, what, fn, context=0.3):
        """STFT of the box and its surroundings → fn(Z, c0, c1) changes it → back into the audio."""
        t0, t1 = sorted((float(t0), float(t1)))
        s0 = int(np.clip(t0 * self.sr, 0, self.n - 1))
        s1 = int(np.clip(t1 * self.sr, s0 + 1, self.n))
        pad = int(context * self.sr) + 2 * N_FFT
        a, b = max(0, s0 - pad), min(self.n, s1 + pad)
        seg = self.y[a:b]
        Z = np.stack([stft(seg[:, c], fs=self.sr, nperseg=N_FFT, noverlap=N_FFT - HOP, boundary="even",
                           padded=True)[2] for c in range(seg.shape[1])])
        c0 = int(np.clip((s0 - a) // HOP, 0, Z.shape[2] - 1))
        c1 = int(np.clip(-(-(s1 - a) // HOP) + 1, c0 + 1, Z.shape[2]))
        fn(Z, c0, c1)
        new = np.zeros_like(seg)
        for c in range(seg.shape[1]):
            r = istft(Z[c], fs=self.sr, nperseg=N_FFT, noverlap=N_FFT - HOP, boundary=True)[1]
            m = min(len(r), len(seg))
            new[:m, c] = r[:m]
        self._undo.append((a, seg.copy(), what))
        self._redo.clear()
        self.edits.append(what)
        self.y[a:b] = new
        self.version += 1

    # ── ਸੰਦ ──
    def attenuate(self, t0, t1, f0, f1, db=-24.0):
        """🔉 Turn the box down by `db` dB with soft edges in time and frequency."""
        r0, r1 = self._rows(f0, f1)
        g = 10 ** (float(db) / 20)

        def fn(Z, c0, c1):
            wf = self._taper(r1 - r0, 2)[:, None]
            wt = self._taper(c1 - c0, 2)[None, :]
            Z[:, r0:r1, c0:c1] *= (1 - (1 - g) * (wf * wt))[None]
        self._edit(t0, t1, {"tool": "attenuate", "t0": t0, "t1": t1, "f0": f0, "f1": f1, "db": db}, fn)

    def repair(self, t0, t1, f0, f1, context=0.25):
        """🩹 Fill the box from the sound just before and after it (RX-style spectral repair).
        Per frequency the level moves smoothly from 'before' to 'after' and the phase is kept, so steady notes
        running through the box carry on; true silence inside the box stays silent."""
        r0, r1 = self._rows(f0, f1)
        k = max(2, int(context * self.sr / HOP))
        eps = 1e-9

        def fn(Z, c0, c1):
            T = Z.shape[2]
            box = Z[:, r0:r1, c0:c1]
            mag = np.abs(box)
            bef = np.abs(Z[:, r0:r1, max(0, c0 - k):c0])
            aft = np.abs(Z[:, r0:r1, c1:min(T, c1 + k)])
            lb = np.log(np.median(bef, axis=2) + eps) if bef.shape[2] else None
            la = np.log(np.median(aft, axis=2) + eps) if aft.shape[2] else None
            if lb is None and la is None:
                return
            lb = la if lb is None else lb
            la = lb if la is None else la
            n = c1 - c0
            w = (np.arange(n) + 0.5) / n
            target = np.exp(lb[..., None] * (1 - w) + la[..., None] * w)
            new = np.where(mag > 0.25 * target, target, mag)     # ਉੱਚਾ → ਹੇਠਾਂ; ਥੋੜ੍ਹਾ ਡੁੱਬਿਆ (ਟਕਰਾਅ) → ਵਾਪਸ; ਚੁੱਪ = ਚੁੱਪ
            wf = self._taper(r1 - r0, 1)[None, :, None]           # ਕਿਨਾਰੇ ਨਰਮ
            new = mag * (1 - wf) + new * wf
            Z[:, r0:r1, c0:c1] = box / np.maximum(mag, eps) * new
        self._edit(t0, t1, {"tool": "repair", "t0": t0, "t1": t1, "f0": f0, "f1": f1}, fn, context=context + 0.05)

    def undo(self):
        if not self._undo:
            return False
        a, old, what = self._undo.pop()
        self._redo.append((a, self.y[a:a + len(old)].copy(), what))
        self.y[a:a + len(old)] = old
        if self.edits:
            self.edits.pop()
        self.version += 1
        return True

    def redo(self):
        if not self._redo:
            return False
        a, new, what = self._redo.pop()
        self._undo.append((a, self.y[a:a + len(new)].copy(), what))
        self.y[a:a + len(new)] = new
        self.edits.append(what)
        self.version += 1
        return True

    # ── ਤਸਵੀਰ ──
    def y_to_hz(self, frac):
        """0 (bottom) … 1 (top) on the picture → Hz (log axis from 30 Hz to Nyquist)."""
        hi = self.sr / 2
        return float(FMIN * (hi / FMIN) ** np.clip(frac, 0, 1))

    def hz_to_y(self, hz):
        hi = self.sr / 2
        return float(np.log(min(max(hz, FMIN), hi) / FMIN) / np.log(hi / FMIN))

    def _columns(self, t0, t1, w, per=3):
        """dB of w columns between t0 and t1 (each column = the loudest of `per` frames in its span,
        so a short click still shows when the whole recording is on screen)."""
        mono = self.y.mean(axis=1)
        span = (t1 - t0) * self.sr / max(1, w)
        per = per if span > HOP * 1.5 else 1
        win = np.hanning(N_FFT).astype(np.float32)
        centers = (t0 * self.sr + (np.arange(w)[:, None] + (np.arange(per)[None, :] + 0.5) / per) * span).astype(int)
        idx = np.clip(centers.reshape(-1, 1) + np.arange(-N_FFT // 2, N_FFT // 2)[None, :], 0, self.n - 1)
        M = np.abs(np.fft.rfft(mono[idx] * win, axis=1)).reshape(w, per, -1).max(axis=1)
        return 20 * np.log10(M.T / (N_FFT / 4) + 1e-7)

    def image(self, t0, t1, w, h, floor_db=-95.0):
        """RGB uint8 (h, w, 3) of the time range t0..t1."""
        w, h = max(1, int(w)), max(1, int(h))
        D = self._columns(t0, t1, w)
        if self._top is None:
            self._top = float(np.percentile(self._columns(0, self.duration, 400), 99.7))
        hz = np.array([self.y_to_hz(1 - (i + 0.5) / h) for i in range(h)])
        rows = np.clip(np.round(hz / (self.sr / N_FFT)).astype(int), 0, D.shape[0] - 1)
        v = D[rows]
        idx = np.clip((v - floor_db) / max(1.0, self._top - floor_db) * 255, 0, 255).astype(np.uint8)
        return np.ascontiguousarray(PALETTE[idx])

    # ── ਆਵਾਜ਼ ──
    def render(self):
        return self.y

    def save(self, out=None, start=None, end=None):
        """New 24-bit wav (whole file, or start..end seconds for listening). Returns the path."""
        y = self.y
        if start is not None or end is not None:
            a = int(max(0.0, start or 0.0) * self.sr)
            b = int(min(self.duration, end if end is not None else self.duration) * self.sr)
            y = y[a:b]
        if out is None:
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            stem = re.sub(r"[^\w\u0A00-\u0A7F-]+", "_", Path(self.source or "audio").stem)[:40]
            out = OUT_DIR / f"{stem}_ਮੁਰੰਮਤ_{time.strftime('%Y%m%d-%H%M%S')}.wav"
        peak = float(np.abs(y).max()) if len(y) else 0.0
        if peak > 0.999:
            y = y * (0.999 / peak)
        sf.write(str(out), y, self.sr, subtype="PCM_24")
        return str(out)
