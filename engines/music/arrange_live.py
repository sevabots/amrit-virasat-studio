# -*- coding: utf-8 -*-
"""
arrange_live.py — 🎚 ਅਰੇਂਜ ਦਾ live ਇੰਜਣ: ਵਜਾਉਂਦਿਆਂ ਤਬਦੀਲੀ ਸੁਣੋ, meters, mic ਤੋਂ recording      2026-11-22
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
The first Arrange rendered the whole mix on ▶, so a change was heard only on the next ▶. Here the mix is made
block by block (~23 ms) while it plays, the way a DAW's audio engine does:

  prepared once per track, in the background (re-made only for the track whose clips or EQ changed):
      pre   — clips + low/high cut + compressor            (arrange._track_pre, cached)
      wet   — the reverb of that track at send 1.0          (reverb is linear: wet(x·s) = s·wet(x))
      duck  — the ducking gain curve under its key track    (depends only on the key's sound and the amount)
  applied live, every block (heard at once):
      volume, pan, mute, solo, volume automation, reverb send amount, master gain, a safety limiter
  per track and master: peak meters

  Recorder: microphone input collected while the song plays (overdub), written as a 24-bit WAV and put on the
  armed track where recording started; an optional count-in bar; a latency offset (ms) to line it up.

Honest limits — ਸੱਚ:
  • A clip move / trim / new file re-makes that track in the background (usually < 1 s); until then the old
    version plays.
  • The live limiter is a fast safety limiter for listening; the final render uses the brick-wall limiter and the
    loudness target, so the export can sound slightly different in level from live playback.
  • Qt does not report the sound card's input latency; set the offset once by ear (a clap test).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import threading
import time
from pathlib import Path

import numpy as np

import arrange as ar

SR = ar.SR


def _sig(obj) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


class LiveMixer:
    """Real-time mix of an Arrange project. Thread-safe: the audio thread calls block(); the UI calls
    update(project) after any change."""

    def __init__(self, project: dict, sr: int = SR):
        self.sr = sr
        self.lock = threading.RLock()
        self.project = copy.deepcopy(project)
        self.length = 0
        self.pre: dict = {}          # tid → (n, 2)
        self.wet: dict = {}          # tid → (n, 2) reverb at send 1
        self.duck: dict = {}         # tid → (n,) gain
        self._sig_pre: dict = {}
        self._sig_wet: dict = {}
        self._sig_duck: dict = {}
        self.peaks: dict = {}        # tid → (L, R) since last read
        self.master_peak = (0.0, 0.0)
        self._lim = 1.0              # live limiter gain
        self.preparing = False
        self._thread = None
        self._again = False
        self.on_ready = None         # called (from the worker thread) when a background prepare finished

    # ── preparing ──
    def _length(self, p):
        return int(round((ar.project_length(p) + 4.0) * self.sr))     # 4 s more for reverb tails

    def prepare_now(self, project: dict | None = None):
        """Make every buffer that is out of date (blocking)."""
        p = copy.deepcopy(project) if project is not None else copy.deepcopy(self.project)
        n = self._length(p)
        new_pre, new_wet, new_duck = {}, {}, {}
        sp, sw, sd = {}, {}, {}
        for tr in p["tracks"]:
            tid = tr["id"]
            if not tr["clips"]:
                continue
            k = _sig([{x: tr[x] for x in ("kind", "clips", "low_cut", "high_cut", "comp", "instrument")}, p["bpm"], n])
            if self._sig_pre.get(tid) == k and tid in self.pre:
                new_pre[tid] = self.pre[tid]
            else:
                new_pre[tid] = ar._track_pre(p, tr, n, self.sr, 0.0)
            sp[tid] = k
        for tr in p["tracks"]:
            tid = tr["id"]
            if tid not in new_pre:
                continue
            if tr.get("reverb", 0) > 0:
                k = _sig([sp[tid], p["master"].get("reverb_room", 0.55)])
                if self._sig_wet.get(tid) == k and tid in self.wet:
                    new_wet[tid] = self.wet[tid]
                else:
                    import builtin_fx as fx
                    w = fx.Reverb(room_size=float(p["master"].get("reverb_room", 0.55)), damping=0.5, wet_level=1.0,
                                  dry_level=0.0)(new_pre[tid].T, self.sr).T
                    new_wet[tid] = np.asarray(w, np.float32)[:n] * 0.5
                sw[tid] = k
            key = tr["duck"].get("under")
            if key and key in new_pre and key != tid:
                k = _sig([sp[key], tr["duck"].get("amount_db", 10)])
                if self._sig_duck.get(tid) == k and tid in self.duck:
                    new_duck[tid] = self.duck[tid]
                else:
                    e = ar._env_follow(new_pre[key], self.sr)
                    depth = np.clip((20 * np.log10(np.maximum(e, 1e-9)) + 40) / 10, 0, 1)
                    new_duck[tid] = ar._smooth_gain((10 ** (-float(tr["duck"].get("amount_db", 10)) * depth / 20)).astype(np.float32),
                                                    5.0, self.sr)
                sd[tid] = k
        with self.lock:
            self.project = p
            self.length = n
            self.pre, self.wet, self.duck = new_pre, new_wet, new_duck
            self._sig_pre, self._sig_wet, self._sig_duck = sp, sw, sd

    def update(self, project: dict, background: bool = True):
        """After any edit. Volume / pan / mute / solo / automation / sends take effect at once; changed clips are
        re-made (in the background by default)."""
        with self.lock:
            live = self.project
            for tr in project["tracks"]:                  # live parameters straight away
                old = next((t for t in live["tracks"] if t["id"] == tr["id"]), None)
                if old is not None:
                    for k in ("volume_db", "pan", "mute", "solo", "reverb", "automation", "name", "duck"):
                        old[k] = copy.deepcopy(tr[k])
            live["master"] = copy.deepcopy(project["master"])
        if not background:
            self.prepare_now(project)
            return
        self._pending = copy.deepcopy(project)
        if self.preparing:
            self._again = True
            return
        self.preparing = True

        def work():
            while True:
                self._again = False
                try:
                    self.prepare_now(self._pending)
                except Exception as e:                  # never break playback
                    print(f"[arrange_live] prepare: {e}")
                if not self._again:
                    break
            self.preparing = False
            if self.on_ready:
                try:
                    self.on_ready()
                except Exception:
                    pass
        self._thread = threading.Thread(target=work, daemon=True)
        self._thread.start()

    def wait(self, timeout: float = 30.0):
        t0 = time.time()
        while self.preparing and time.time() - t0 < timeout:
            time.sleep(0.01)

    # ── the audio block ──
    def block(self, start: int, n: int) -> np.ndarray:
        """Frames [start, start+n) of the live mix, float32 (n, 2). Also updates the meters."""
        out = np.zeros((n, 2), np.float32)
        with self.lock:
            p = self.project
            heard = ar.audible(p)
            rev = np.zeros((n, 2), np.float32)
            any_rev = False
            for tr in p["tracks"]:
                tid = tr["id"]
                buf = self.pre.get(tid)
                if buf is None or tid not in heard or start >= len(buf):
                    self.peaks[tid] = (0.0, 0.0)
                    continue
                e = min(len(buf), start + n)
                y = buf[start:e]
                m = len(y)
                pts = tr["automation"].get("volume") or []
                if pts:
                    g = ar.automation_curve(pts, m, self.sr, default=tr["volume_db"], offset=start / self.sr,
                                            mode=tr["automation"].get("mode", "linear"))
                    gain = np.where(g <= -96, 0.0, 10 ** (g / 20.0)).astype(np.float32)
                else:
                    gain = np.full(m, ar.db_to_lin(tr["volume_db"]), np.float32)
                d = self.duck.get(tid)
                if d is not None and start < len(d):
                    dd = d[start:start + m]
                    gain[:len(dd)] *= dd
                gl, gr = ar.pan_gains(tr["pan"])
                s2 = math.sqrt(2)
                yl = y[:, 0] * gain * (gl * s2)
                yr = y[:, 1] * gain * (gr * s2)
                out[:m, 0] += yl
                out[:m, 1] += yr
                self.peaks[tid] = (float(np.max(np.abs(yl))) if m else 0.0, float(np.max(np.abs(yr))) if m else 0.0)
                w = self.wet.get(tid)
                if w is not None and tr.get("reverb", 0) > 0 and start < len(w):
                    ww = w[start:start + n]
                    k = len(ww)
                    gk = gain[:k] if k <= m else np.concatenate([gain, np.full(k - m, gain[-1] if m else 0.0, np.float32)])
                    send = float(tr["reverb"])
                    rev[:k, 0] += ww[:, 0] * gk * send * gl * s2       # reverb is linear: wet(x·g·s) = g·s·wet(x)
                    rev[:k, 1] += ww[:, 1] * gk * send * gr * s2
                    any_rev = True
            if any_rev:
                out += rev
            out *= ar.db_to_lin(p["master"].get("gain_db", 0.0))
            ceil = ar.db_to_lin(p["master"].get("ceiling_db", -1.0)) if p["master"].get("limiter", True) else 10.0
        pk = float(np.max(np.abs(out))) if n else 0.0
        target = min(1.0, ceil / pk) if pk > 0 else 1.0
        if target < self._lim:                      # fast attack: this block already safe
            ramp = np.linspace(self._lim, target, n, dtype=np.float32)[:, None]
            self._lim = target
        else:                                       # slow release (~0.5 s)
            nxt = self._lim + (target - self._lim) * min(1.0, n / (0.5 * self.sr))
            ramp = np.linspace(self._lim, nxt, n, dtype=np.float32)[:, None]
            self._lim = nxt
        out *= ramp
        np.clip(out, -ceil, ceil, out=out)
        self.master_peak = (float(np.max(np.abs(out[:, 0]))) if n else 0.0, float(np.max(np.abs(out[:, 1]))) if n else 0.0)
        return out


def to_int16(y: np.ndarray) -> bytes:
    return (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes()


def from_int16(b: bytes, channels: int = 1) -> np.ndarray:
    a = np.frombuffer(b, "<i2").astype(np.float32) / 32768.0
    return a.reshape(-1, channels) if channels > 1 else a


# ═════════════════════════════════════════════════════════════════════════════
#  ⏺ Recording
# ═════════════════════════════════════════════════════════════════════════════
class Recorder:
    """Collects microphone frames (float, mono or stereo) and turns them into a clip."""

    def __init__(self, sr: int = SR, channels: int = 1):
        self.sr, self.channels = sr, channels
        self.parts = []
        self.frames = 0
        self.peak = 0.0
        self.start_time = 0.0       # timeline seconds where frame 0 belongs

    def feed(self, y: np.ndarray):
        y = np.asarray(y, np.float32)
        if y.ndim == 1:
            y = y[:, None]
        self.parts.append(y)
        self.frames += len(y)
        self.peak = float(np.max(np.abs(y))) if len(y) else self.peak

    def seconds(self) -> float:
        return self.frames / self.sr

    def audio(self) -> np.ndarray:
        if not self.parts:
            return np.zeros((0, self.channels), np.float32)
        return np.concatenate(self.parts, axis=0)

    def save(self, path: str) -> str:
        import soundfile as sf
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        sf.write(path, self.audio(), self.sr, subtype="PCM_24")
        return path

    def to_clip(self, project: dict, tr: dict, path: str, latency_ms: float = 0.0, skip_sec: float = 0.0) -> dict:
        """Save and place on the track. skip_sec = count-in to drop from the front; latency moves the clip earlier."""
        y = self.audio()
        cut = int(round(skip_sec * self.sr))
        if cut:
            self.parts, self.frames = [y[cut:]], max(0, len(y) - cut)
        self.save(path)
        start = max(0.0, self.start_time + skip_sec - latency_ms / 1000.0)
        c = ar.add_file_clip(project, tr, path, start)
        c["name"] = "⏺ " + Path(path).stem[-20:]
        return c


def click_bar(bpm: float, beats: int, sr: int = SR) -> np.ndarray:
    """Count-in clicks (stereo): a high click on beat 1, lower ones after."""
    spb = 60.0 / bpm
    n = int(beats * spb * sr)
    out = np.zeros(n, np.float32)
    t = np.arange(int(0.03 * sr)) / sr
    for b in range(beats):
        f = 1500 if b == 0 else 1000
        c = (0.5 * np.sin(2 * np.pi * f * t) * np.exp(-t * 120)).astype(np.float32)
        a = int(b * spb * sr)
        out[a:a + len(c)] += c[: max(0, n - a)]
    return np.stack([out, out], 1)
