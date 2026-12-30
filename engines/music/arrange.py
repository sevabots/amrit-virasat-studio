# -*- coding: utf-8 -*-
"""
arrange.py — 🎚 ਅਰੇਂਜ: ਕਈ ਟ੍ਰੈਕਾਂ ਵਾਲਾ ਗੀਤ ਬਣਾਉਣ ਦਾ ਇੰਜਣ (multitrack arrangement engine)      2026-11-18
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Why this file exists. The comparison with FL Studio and Logic Pro (docs/AUDIO_COMPARISON.md) showed that the
Studio had good separate tools but no place where a whole song is laid out: voice, instruments, background
music and video sound on tracks along one timeline, mixed and exported together. The old timeline_engine.py
had the bones but no screen and no project file. This is that core:

  Project      bpm, beats per bar, tracks, markers, loop range, master (gain, limiter, loudness target)
  Track        audio | notes | video.  volume, pan, mute, solo, colour, EQ (low/high cut), compressor,
               reverb send, ducking ("under this track"), volume automation
  Clip         audio / video: a file NOT changed (non-destructive) — start on the timeline, offset into the
               file (trim), length, gain, fade-in / fade-out with a shape.
               notes: notes (pitch, start beat, length, velocity) played by a built-in instrument
  render()     the mix as one file; stems() one file per track; export_video() the mix under the video

Ideas taken (no code copied — Ardour and LMMS are GPL, Audacity GPL):
  • Ardour  — regions point into unchanged files; a later region on the same track covers the earlier one
              ("later is higher"); fade shapes linear / fast / slow / constant-power (sin/cos) / symmetric;
              gain changes are ramped, never stepped (no clicks)
  • LMMS    — notes with key, position, length, volume, panning on a beat grid; mixer channels with sends,
              processed in dependency order; automation with discrete / linear / smooth (cubic) curves
  • Audacity — every edit is one undo step (PushState); clips keep trim left / right instead of cutting data
  • FL Studio / Logic (screens and manuals only) — "split mixer tracks" export = stems; ducking background
              music under a voice (sidechain); mastering target on the master

Everything is numpy/scipy; files are read with soundfile, other formats through ffmpeg.
Honest limits — ਸੱਚ:
  • Playback is a render (fast, cached per track), not a live audio graph: a change is heard on the next ▶.
  • No third-party instrument plugins (VST/AU) in note tracks. Besides the simple synths, note tracks can use
    the Studio's own instrument models (sarangi, violin, sitar, …) — models, not recordings.
  • No time-stretch of clips to the project tempo (use 🎸 Song Tools / Rubber Band first).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import numpy as np

SR = 44100
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
PROJECT_EXT = ".amritsong"
FADE_SHAPES = ("linear", "fast", "slow", "constant_power", "symmetric")
FADE_LABEL = {"linear": "ਸਿੱਧੀ · linear", "fast": "ਤੇਜ਼ · fast", "slow": "ਹੌਲੀ · slow",
              "constant_power": "ਬਰਾਬਰ ਤਾਕਤ · constant power", "symmetric": "ਸਮਮਿਤ · symmetric"}
TRACK_KINDS = ("audio", "notes", "video")
COLORS = ["#F4A848", "#00aaff", "#00e676", "#ff5c8a", "#b388ff", "#ffd54f", "#4dd0e1", "#ff8a65"]
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
AUDIO_EXT = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".aif", ".aiff", ".opus", ".wma"}
INSTRUMENTS = {   # built-in note instruments: (ਨਾਂ, harmonic amplitudes, attack, decay, sustain, release, vibrato)
    "harmonium": ("ਹਾਰਮੋਨੀਅਮ · harmonium", [1, .7, .55, .4, .3, .22, .15, .1], .03, .1, .9, .12, 0.0),
    "bansuri": ("ਬੰਸਰੀ · flute", [1, .25, .08, .03], .06, .1, .85, .15, .006),
    "pad": ("ਪੈਡ · pad", [1, .5, .33, .25, .2], .6, .5, .8, .8, .003),
    "bass": ("ਬੇਸ · bass", [1, .45, .2, .1], .005, .25, .6, .08, 0.0),
    "pluck": ("ਪਲੱਕ · pluck (ਰਬਾਬ-ਵਰਗਾ)", [1, .6, .45, .3, .2, .12], .002, .5, .0, .2, 0.0),
    "sine": ("ਸਾਈਨ · sine", [1], .01, .05, 1.0, .05, 0.0),
    # 2026-11-26: the Studio's own instruments (instrument_engine models), each note made at its own pitch
    "sarangi": ("🎻 ਸਾਰੰਗੀ · sarangi", None, 0, 0, 0, 0, 0),
    "violin": ("🎻 ਵਾਇਲਨ · violin", None, 0, 0, 0, 0, 0),
    "harmonium_studio": ("🪗 ਹਾਰਮੋਨੀਅਮ, ਦੋ ਰੀਡਾਂ · harmonium (Studio)", None, 0, 0, 0, 0, 0),
    "bansuri_studio": ("🪈 ਬੰਸਰੀ, ਸਾਹ ਨਾਲ · bansuri (Studio)", None, 0, 0, 0, 0, 0),
    "algoze": ("🪈 ਅਲਗੋਜ਼ੇ · algoze", None, 0, 0, 0, 0, 0),
    "sitar": ("🪕 ਸਿਤਾਰ · sitar", None, 0, 0, 0, 0, 0),
    "tumbi": ("🪕 ਤੂੰਬੀ · tumbi", None, 0, 0, 0, 0, 0),
    "guitar": ("🎸 ਗਿਟਾਰ · guitar", None, 0, 0, 0, 0, 0),
    "mandolin": ("🎻 ਮੈਂਡੋਲਿਨ · mandolin", None, 0, 0, 0, 0, 0),
    "casio": ("🎹 ਕੈਸੀਓ · casio", None, 0, 0, 0, 0, 0),
    "bass_studio": ("🎸 ਬੇਸ (Studio) · bass", None, 0, 0, 0, 0, 0),
}
MODEL_NOTE = {"harmonium_studio": "harmonium", "bansuri_studio": "bansuri", "bass_studio": "bass"}
_SUSTAIN = {"sarangi", "violin", "harmonium", "bansuri", "algoze"}
_BANK = None
_NOTE_CACHE: dict = {}


def note_hz(midi: float, tune_cents: float = 0.0) -> float:
    """A note's pitch: equal temperament from A4 = 440, moved by the project's fine tuning (the Studio Sa's cents)."""
    return 440.0 * 2 ** ((float(midi) - 69) / 12) * 2 ** (float(tune_cents) / 1200.0)


def studio_sa():
    """(sa_midi, tune_cents) of the Studio's one Sa (sur.py), so ਸ on the note grid is the Sa every other screen uses."""
    try:
        import sur
        hz = sur.sa_hz()
    except Exception:
        return 60, 0.0
    m = 69 + 12 * math.log2(hz / 440.0)
    return int(round(m)), round((m - round(m)) * 100.0, 2)


def use_studio_sa(project: dict) -> tuple:
    """Put the project on the Studio's Sa: its ਸ row and fine tuning follow 🎤 Sing / Piano Roll."""
    project["sa_midi"], project["tune_cents"] = studio_sa()
    return project["sa_midi"], project["tune_cents"]


def _model_note(inst: str, midi: int, dur: float, vel: float, tune: float, sa_hz: float) -> np.ndarray:
    global _BANK
    key = (inst, int(midi), round(dur, 3), round(vel, 2), round(tune, 2), round(sa_hz, 2))
    y = _NOTE_CACHE.get(key)
    if y is not None:
        return y
    if _BANK is None:
        from instrument_engine import InstrumentBank
        _BANK = InstrumentBank(seed=5)
    _BANK.sa = sa_hz
    name = MODEL_NOTE.get(inst, inst)
    f = note_hz(midi, tune)
    if name in _SUSTAIN:                     # bowed / blown / reeds: as long as the note, then a short release
        y = _BANK.play(name, freq=f, dur=dur + 0.12, velocity=vel)
    else:                                    # plucked: rings, damped when the note ends
        y = _BANK.play(name, freq=f, dur=max(0.35, dur + 0.3), velocity=vel)
    y = np.asarray(y, np.float32)
    if len(_NOTE_CACHE) > 600:
        for k in list(_NOTE_CACHE)[:150]:
            _NOTE_CACHE.pop(k, None)
    _NOTE_CACHE[key] = y
    return y
SWAR = ["ਸ", "ਰੇ॒", "ਰੇ", "ਗ॒", "ਗ", "ਮ", "ਮ॑", "ਪ", "ਧ॒", "ਧ", "ਨੀ॒", "ਨੀ"]
WEST = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def _id() -> str:
    return uuid.uuid4().hex[:8]


def db_to_lin(db: float) -> float:
    return 0.0 if db <= -96 else 10 ** (db / 20.0)


def note_name(midi: int, sa_midi: int = 60) -> str:
    """'ਸ (C4)' — swar relative to Sa, with the western name."""
    k = (midi - sa_midi) % 12
    octv = (midi - sa_midi) // 12
    mark = "" if octv == 0 else ("·" * abs(octv) if octv < 0 else "'" * octv)
    return f"{SWAR[k]}{mark} ({WEST[midi % 12]}{midi // 12 - 1})"


# ═════════════════════════════════════════════════════════════════════════════
#  ਫ਼ਾਈਲਾਂ ਪੜ੍ਹਨਾ (cache)
# ═════════════════════════════════════════════════════════════════════════════
_AUDIO_CACHE: dict = {}
_CACHE_MAX = 24


def _resample(y: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out or len(y) == 0:
        return y
    try:
        from scipy.signal import resample_poly
        g = math.gcd(int(sr_in), int(sr_out))
        return resample_poly(y, sr_out // g, sr_in // g, axis=0).astype(np.float32)
    except Exception:
        n = int(round(len(y) * sr_out / sr_in))
        x = np.linspace(0, len(y) - 1, n)
        return np.stack([np.interp(x, np.arange(len(y)), y[:, c]) for c in range(y.shape[1])], 1).astype(np.float32)


def load_audio(path: str, sr: int = SR) -> np.ndarray:
    """(n, 2) float32 at sr. Kept in a small cache (by path + modification time)."""
    p = str(path)
    try:
        key = (p, os.path.getmtime(p), sr)
    except OSError:
        raise FileNotFoundError(p)
    if key in _AUDIO_CACHE:
        return _AUDIO_CACHE[key]
    y = None
    if Path(p).suffix.lower() not in VIDEO_EXT:
        try:
            import soundfile as sf
            d, s = sf.read(p, dtype="float32", always_2d=True)
            y = _resample(d, s, sr)
        except Exception:
            y = None
    if y is None:
        r = subprocess.run([FFMPEG, "-v", "error", "-i", p, "-vn", "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                           capture_output=True)
        if r.returncode != 0 or not r.stdout:
            raise ValueError(f"ਆਵਾਜ਼ ਨਹੀਂ ਪੜ੍ਹੀ ਜਾ ਸਕੀ · cannot read audio: {os.path.basename(p)}")
        y = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()
    if y.ndim == 1:
        y = y[:, None]
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    y = np.ascontiguousarray(y, dtype=np.float32)
    if len(_AUDIO_CACHE) >= _CACHE_MAX:
        _AUDIO_CACHE.pop(next(iter(_AUDIO_CACHE)))
    _AUDIO_CACHE[key] = y
    return y


def file_duration(path: str) -> float:
    try:
        import soundfile as sf
        if Path(path).suffix.lower() not in VIDEO_EXT:
            return float(sf.info(path).duration)
    except Exception:
        pass
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                           capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip())
    except Exception:
        return len(load_audio(path)) / SR


def has_video(path: str) -> bool:
    if Path(path).suffix.lower() not in VIDEO_EXT:
        return False
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v", "-show_entries", "stream=codec_type",
                            "-of", "csv=p=0", path], capture_output=True, text=True, timeout=30)
        return "video" in r.stdout
    except Exception:
        return True


def peaks(path: str, per_sec: int = 200) -> np.ndarray:
    """Min/max pairs for drawing: (n, 2) with n = duration × per_sec."""
    y = load_audio(path).mean(axis=1)
    hop = max(1, SR // per_sec)
    n = len(y) // hop
    if n == 0:
        return np.zeros((1, 2), np.float32)
    b = y[: n * hop].reshape(n, hop)
    return np.stack([b.min(1), b.max(1)], 1).astype(np.float32)


# ═════════════════════════════════════════════════════════════════════════════
#  ਫੇਡ, ਆਟੋਮੇਸ਼ਨ, ਪੈਨ
# ═════════════════════════════════════════════════════════════════════════════
def fade_curve(n: int, shape: str = "linear", out: bool = False) -> np.ndarray:
    """Gain curve 0→1 (fade-in) or 1→0 (fade-out) over n samples. Shapes as in Ardour: linear; fast (rises
    quickly, exponential-like); slow (rises late); constant_power (sin/cos: equal loudness in a crossfade);
    symmetric (S-curve)."""
    if n <= 0:
        return np.ones(0, np.float32)
    x = (np.arange(n, dtype=np.float64) + 0.5) / n
    if shape == "fast":
        g = 1 - (1 - x) ** 3
    elif shape == "slow":
        g = x ** 3
    elif shape == "constant_power":
        g = np.sin(x * np.pi / 2)
    elif shape == "symmetric":
        g = 0.5 - 0.5 * np.cos(np.pi * x)
    else:
        g = x
    if out:
        g = g[::-1]
    return g.astype(np.float32)


def automation_curve(points: list, n: int, sr: int = SR, default: float = 0.0, offset: float = 0.0,
                     mode: str = "linear") -> np.ndarray:
    """Values per sample from [(time_sec, value)] points (time from the timeline start; `offset` = time of
    sample 0). Before the first / after the last point the value stays flat. mode: linear | discrete | smooth."""
    if not points:
        return np.full(n, default, np.float32)
    pts = sorted((float(t), float(v)) for t, v in points)
    t = offset + np.arange(n, dtype=np.float64) / sr
    ts = np.array([p[0] for p in pts])
    vs = np.array([p[1] for p in pts])
    if mode == "discrete":
        idx = np.clip(np.searchsorted(ts, t, side="right") - 1, 0, len(vs) - 1)
        out = np.where(t < ts[0], vs[0], vs[idx])
    elif mode == "smooth" and len(pts) > 1:
        idx = np.clip(np.searchsorted(ts, t, side="right") - 1, 0, len(ts) - 2)
        t0, t1 = ts[idx], ts[idx + 1]
        u = np.clip((t - t0) / np.maximum(t1 - t0, 1e-9), 0, 1)
        u = u * u * (3 - 2 * u)                                   # ਨਰਮ ਮੋੜ (smoothstep)
        out = vs[idx] + (vs[idx + 1] - vs[idx]) * u
    else:
        out = np.interp(t, ts, vs)
    return out.astype(np.float32)


def pan_gains(pan: float) -> tuple:
    """Constant-power pan law (−3 dB in the middle): pan −1 (left) … +1 (right)."""
    a = (float(np.clip(pan, -1, 1)) + 1) * np.pi / 4
    return math.cos(a), math.sin(a)


def _smooth_gain(g: np.ndarray, ms: float = 5.0, sr: int = SR) -> np.ndarray:
    """Ramp any jump in a gain curve over a few ms (as Ardour's amp does) — no clicks."""
    k = max(1, int(sr * ms / 1000))
    if len(g) < 2 or not np.any(np.abs(np.diff(g)) > 1e-3):
        return g
    from scipy.signal import lfilter
    a = 1.0 / k
    return lfilter([a], [1, -(1 - a)], g, zi=[g[0] * (1 - a)])[0].astype(np.float32)


# ═════════════════════════════════════════════════════════════════════════════
#  ਨੋਟਸ ਵਜਾਉਣ ਵਾਲੇ ਸਾਜ਼
# ═════════════════════════════════════════════════════════════════════════════
def synth_note(midi: int, dur: float, vel: float = 0.8, inst: str = "harmonium", sr: int = SR,
               tune_cents: float = 0.0, sa_hz: float | None = None) -> np.ndarray:
    """One note (mono) with ADSR; length = dur + release. A Studio instrument (harm None) is played by its model."""
    _, harm, a, d, s, r, vib = INSTRUMENTS.get(inst, INSTRUMENTS["harmonium"])
    if harm is None:
        y = _model_note(inst, midi, dur, vel, tune_cents, sa_hz or note_hz(60, tune_cents))
        return y if sr == SR else _resample(y, SR, sr)
    f0 = note_hz(midi, tune_cents)
    n_on = max(1, int(dur * sr))
    n = n_on + int(r * sr)
    t = np.arange(n) / sr
    ph = 2 * np.pi * f0 * t
    if vib:
        ph = 2 * np.pi * np.cumsum(f0 * (1 + vib * np.sin(2 * np.pi * 5.2 * t) * np.clip(t / 0.4, 0, 1))) / sr
    y = np.zeros(n)
    nyq = sr / 2
    for k, amp in enumerate(harm, start=1):
        if f0 * k >= nyq * 0.95:
            break
        y += amp * np.sin(k * ph + 0.3 * k)
    y /= max(1e-9, sum(harm))
    env = np.full(n, s, dtype=np.float64)
    na, nd = max(1, int(a * sr)), max(1, int(d * sr))
    env[:na] = np.linspace(0, 1, na)
    seg = env[na:na + nd]
    env[na:na + nd] = np.linspace(1, s, nd)[: len(seg)]
    if inst == "pluck":                                     # ਤਾਰ ਵਾਂਗ ਹੌਲੀ-ਹੌਲੀ ਮੁੱਕੇ
        env[na:] = np.exp(-(t[na:] - t[na]) / max(0.05, d))
    level = env[min(n_on, n) - 1]
    env[n_on:] = level * np.linspace(1, 0, n - n_on)
    return (y * env * vel).astype(np.float32)


def render_notes(notes: list, bpm: float, inst: str, length_sec: float, sr: int = SR,
                 tune_cents: float = 0.0, sa_midi: int = 60) -> np.ndarray:
    """Notes [{pitch, start (beats), length (beats), vel}] → (n, 2). tune_cents / sa_midi: the project's Sa."""
    spb = 60.0 / max(1e-6, bpm)
    n = max(1, int(length_sec * sr))
    out = np.zeros(n, np.float32)
    for nt in notes:
        st = int(float(nt["start"]) * spb * sr)
        if st >= n:
            continue
        y = synth_note(int(nt["pitch"]), float(nt["length"]) * spb, float(nt.get("vel", 0.8)), inst, sr,
                       tune_cents, note_hz(sa_midi, tune_cents))
        e = min(n, st + len(y))
        out[st:e] += y[: e - st]
    return np.stack([out, out], 1)


# ═════════════════════════════════════════════════════════════════════════════
#  ਪ੍ਰੋਜੈਕਟ ਦਾ ਢਾਂਚਾ
# ═════════════════════════════════════════════════════════════════════════════
def new_project(name: str = "ਨਵਾਂ ਗੀਤ", bpm: float = 96, beats_per_bar: int = 4) -> dict:
    sa_midi, tune = studio_sa()                 # 2026-11-26: a new song starts on the Studio's one Sa
    return {"format": "amrit-arrange", "version": 1, "name": name, "bpm": float(bpm), "beats_per_bar": int(beats_per_bar),
            "sa_midi": sa_midi, "tune_cents": tune, "tracks": [], "markers": [], "loop": None,
            "master": {"gain_db": 0.0, "limiter": True, "ceiling_db": -1.0, "target_lufs": None, "reverb_room": 0.55}}


def new_track(project: dict, kind: str = "audio", name: str = "") -> dict:
    assert kind in TRACK_KINDS
    i = len(project["tracks"])
    t = {"id": _id(), "kind": kind, "name": name or {"audio": "ਆਵਾਜ਼", "notes": "ਧੁਨ", "video": "ਵੀਡੀਓ"}[kind] + f" {i + 1}",
         "color": COLORS[i % len(COLORS)], "volume_db": 0.0, "pan": 0.0, "mute": False, "solo": False,
         "low_cut": 0.0, "high_cut": 0.0, "comp": 0.0, "reverb": 0.0,
         "duck": {"under": None, "amount_db": 10.0},
         "automation": {"volume": [], "mode": "linear"},
         "instrument": "harmonium" if kind == "notes" else None, "clips": []}
    project["tracks"].append(t)
    return t


def track(project: dict, tid: str) -> dict:
    return next(t for t in project["tracks"] if t["id"] == tid)


def find_clip(project: dict, cid: str):
    for t in project["tracks"]:
        for c in t["clips"]:
            if c["id"] == cid:
                return t, c
    raise KeyError(cid)


def add_file_clip(project: dict, tr: dict, path: str, start: float = 0.0) -> dict:
    """An audio (or video) file as a clip. The file itself is never changed."""
    dur = file_duration(path)
    c = {"id": _id(), "type": "audio", "file": str(Path(path).resolve()), "name": Path(path).stem[:40], "start": float(start),
         "offset": 0.0, "length": float(dur), "file_length": float(dur), "gain_db": 0.0,
         "fade_in": 0.0, "fade_out": 0.0, "fade_in_shape": "constant_power", "fade_out_shape": "constant_power",
         "mute": False}
    if tr["kind"] == "video" and has_video(path):
        c["type"] = "video"
    tr["clips"].append(c)
    return c


def add_notes_clip(project: dict, tr: dict, start_beat: float = 0.0, bars: int = 4, notes=None, name="ਧੁਨ") -> dict:
    spb = 60.0 / project["bpm"]
    c = {"id": _id(), "type": "notes", "name": name, "start": float(start_beat) * spb,
         "length": bars * project["beats_per_bar"] * spb, "offset": 0.0, "gain_db": 0.0,
         "fade_in": 0.0, "fade_out": 0.0, "fade_in_shape": "linear", "fade_out_shape": "linear", "mute": False,
         "notes": list(notes or [])}
    tr["clips"].append(c)
    return c


def import_midi(project: dict, path: str, sa_midi: int | None = None) -> list:
    """A .mid file → one notes track per MIDI track that has notes (drums on channel 10 are skipped)."""
    import midi_io
    d = midi_io.import_midi(path, sa_midi or project.get("sa_midi", 60))
    by = {}
    for n in d["notes"]:
        if n["channel"] == 9:
            continue
        by.setdefault(n["track"], []).append({"pitch": int(n["midi"]), "start": float(n["start_beat"]),
                                              "length": max(0.05, float(n["dur_beats"])), "vel": round(n["vel"] / 127, 3)})
    made = []
    for name, ns in by.items():
        tr = new_track(project, "notes", str(name)[:30] or "MIDI")
        beats = max(n["start"] + n["length"] for n in ns)
        bars = int(math.ceil(beats / project["beats_per_bar"])) or 1
        add_notes_clip(project, tr, 0, bars, ns, name=str(name)[:30] or "MIDI")
        made.append(tr)
    return made


def clip_end(c: dict) -> float:
    return c["start"] + c["length"]


def project_length(project: dict) -> float:
    ends = [clip_end(c) for t in project["tracks"] for c in t["clips"]]
    return max(ends) if ends else 0.0


# ═════════════════════════════════════════════════════════════════════════════
#  ਸੰਪਾਦਨ
# ═════════════════════════════════════════════════════════════════════════════
def snap(t: float, project: dict, grid: str = "beat") -> float:
    """Snap a time to the grid: off | bar | beat | half (½ beat) | quarter (¼ beat)."""
    spb = 60.0 / project["bpm"]
    step = {"bar": spb * project["beats_per_bar"], "beat": spb, "half": spb / 2, "quarter": spb / 4}.get(grid)
    if not step:
        return max(0.0, t)
    return max(0.0, round(t / step) * step)


def move_clip(project: dict, cid: str, start: float, to_track: str | None = None) -> dict:
    tr, c = find_clip(project, cid)
    c["start"] = max(0.0, float(start))
    if to_track and to_track != tr["id"]:
        dst = track(project, to_track)
        if (c["type"] == "notes") != (dst["kind"] == "notes"):
            raise ValueError("ਨੋਟਸ ਵਾਲਾ clip ਸਿਰਫ਼ ਨੋਟਸ ਟ੍ਰੈਕ ਉੱਤੇ · notes clips go on notes tracks")
        if c["type"] in ("image", "title") and dst["kind"] != "video":
            raise ValueError("ਤਸਵੀਰ / ਸਿਰਲੇਖ ਸਿਰਫ਼ ਵੀਡੀਓ ਟ੍ਰੈਕ ਉੱਤੇ · pictures and titles go on video tracks")
        tr["clips"].remove(c)
        dst["clips"].append(c)
    return c


def _max_len(c: dict) -> float:
    return c["file_length"] - c["offset"] if c["type"] in ("audio", "video") else 1e9


def trim_clip(project: dict, cid: str, left: float | None = None, right: float | None = None) -> dict:
    """Move the left edge to `left` or the right edge to `right` (timeline seconds). The file is not cut:
    only offset/length change (Audacity's trim left / right)."""
    _, c = find_clip(project, cid)
    if left is not None:
        left = max(0.0, float(left))
        d = left - c["start"]
        if c["type"] in ("audio", "video"):
            d = max(d, -c["offset"])
        d = min(d, c["length"] - 0.01)
        c["start"] += d
        c["offset"] += d
        c["length"] -= d
    if right is not None:
        c["length"] = float(np.clip(float(right) - c["start"], 0.01, _max_len(c)))
    c["fade_in"] = min(c["fade_in"], c["length"])
    c["fade_out"] = min(c["fade_out"], c["length"] - c["fade_in"])
    return c


def split_clip(project: dict, cid: str, at: float) -> tuple:
    """Split at timeline time `at` → (left, right). Notes after the cut move to the right clip."""
    tr, c = find_clip(project, cid)
    if not (c["start"] + 0.005 < at < clip_end(c) - 0.005):
        raise ValueError("ਕੱਟ clip ਦੇ ਅੰਦਰ ਹੋਣਾ ਚਾਹੀਦਾ ਹੈ · the split point must be inside the clip")
    r = copy.deepcopy(c)
    r["id"] = _id()
    cut = at - c["start"]
    c["length"] = cut
    c["fade_out"] = 0.0
    r["start"] = at
    r["offset"] = c["offset"] + cut
    r["length"] -= cut
    r["fade_in"] = 0.0
    if c["type"] == "notes":
        spb = 60.0 / project["bpm"]
        cb = (cut + c["offset"]) / spb
        c["notes"] = [n for n in c["notes"] if n["start"] < cb]
        r["notes"] = [n for n in r["notes"] if n["start"] >= cb]
    tr["clips"].append(r)
    return c, r


def duplicate_clip(project: dict, cid: str, at: float | None = None) -> dict:
    tr, c = find_clip(project, cid)
    d = copy.deepcopy(c)
    d["id"] = _id()
    d["start"] = clip_end(c) if at is None else float(at)
    tr["clips"].append(d)
    return d


def delete_clip(project: dict, cid: str) -> None:
    tr, c = find_clip(project, cid)
    tr["clips"].remove(c)


def remove_track(project: dict, tid: str) -> None:
    project["tracks"] = [t for t in project["tracks"] if t["id"] != tid]
    for t in project["tracks"]:
        if t["duck"].get("under") == tid:
            t["duck"]["under"] = None


# ═════════════════════════════════════════════════════════════════════════════
#  ਵਜਾਉਣਾ (render)
# ═════════════════════════════════════════════════════════════════════════════
def _clip_audio(project: dict, c: dict, sr: int = SR) -> np.ndarray:
    """The clip's sound with gain (fades are applied by the track, because they also cross-fade)."""
    n = max(1, int(round(c["length"] * sr)))
    if c["type"] == "notes":
        spb = 60.0 / project["bpm"]
        off_b = c["offset"] / spb
        ns = [dict(x, start=x["start"] - off_b) for x in c["notes"] if x["start"] + x["length"] > off_b]
        ns = [dict(x, length=x["length"] + x["start"], start=0.0) if x["start"] < 0 else x for x in ns]
        tr_inst = c.get("_inst", "harmonium")
        y = render_notes(ns, project["bpm"], tr_inst, c["length"], sr,
                         project.get("tune_cents", 0.0), project.get("sa_midi", 60))
    else:
        src = load_audio(c["file"], sr)
        a = int(round(c["offset"] * sr))
        y = src[a:a + n]
        if len(y) < n:
            y = np.vstack([y, np.zeros((n - len(y), 2), np.float32)])
    return (y[:n] * db_to_lin(c.get("gain_db", 0.0))).astype(np.float32)


def _clip_env(c: dict, n: int, sr: int = SR) -> np.ndarray:
    env = np.ones(n, np.float32)
    fi = min(n, int(round(c.get("fade_in", 0) * sr)))
    fo = min(n - fi, int(round(c.get("fade_out", 0) * sr)))
    if fi:
        env[:fi] = fade_curve(fi, c.get("fade_in_shape", "linear"))
    if fo:
        env[n - fo:] *= fade_curve(fo, c.get("fade_out_shape", "linear"), out=True)
    return env


def render_track_clips(project: dict, tr: dict, n: int, sr: int = SR, t0: float = 0.0) -> np.ndarray:
    """All clips of one track on [t0, t0 + n/sr). A later clip covers an earlier one where they overlap
    (Ardour: "later is higher"); its fade-in becomes a crossfade into what lies under it."""
    out = np.zeros((n, 2), np.float32)
    order = sorted(enumerate(tr["clips"]), key=lambda ic: (ic[1]["start"], ic[0]))
    for _, c in order:
        if c.get("mute") or c["type"] in ("image", "title"):      # picture only: no sound, covers no sound
            continue
        a = int(round((c["start"] - t0) * sr))
        cn = max(1, int(round(c["length"] * sr)))
        if a >= n or a + cn <= 0:
            continue
        c2 = dict(c, _inst=tr.get("instrument") or "harmonium")
        y = _clip_audio(project, c2, sr)
        env = _clip_env(c, len(y), sr)
        s0, s1 = max(0, a), min(n, a + len(y))
        ys, es = y[s0 - a:s1 - a], env[s0 - a:s1 - a, None]
        if c["type"] == "notes":
            out[s0:s1] += ys * es                                   # ਨੋਟਸ ਵਾਲੇ clips ਜੁੜਦੇ ਹਨ (LMMS ਵਾਂਗ)
        else:
            out[s0:s1] = out[s0:s1] * (1 - es) + ys * es           # ਬਾਅਦ ਵਾਲਾ ਉੱਪਰ; fade = crossfade
    return out


def _filters(y: np.ndarray, tr: dict, sr: int) -> np.ndarray:
    from scipy.signal import butter, sosfilt
    if tr.get("low_cut", 0) > 20:
        y = sosfilt(butter(2, tr["low_cut"], "highpass", fs=sr, output="sos"), y, axis=0)
    if 0 < tr.get("high_cut", 0) < sr / 2 - 100:
        y = sosfilt(butter(2, tr["high_cut"], "lowpass", fs=sr, output="sos"), y, axis=0)
    if tr.get("comp", 0) > 0:
        import builtin_fx as fx
        amt = float(tr["comp"])
        y = fx.Compressor(threshold_db=-10 - 20 * amt, ratio=1.5 + 4.5 * amt, attack_ms=10, release_ms=120)(y.T, sr).T
        y = y * db_to_lin(6 * amt)                          # makeup
    return np.asarray(y, np.float32)


def _env_follow(y: np.ndarray, sr: int, attack=0.01, release=0.25, hold=0.3) -> np.ndarray:
    """Level of the key track: peak, held for `hold` s (so the gaps between words do not make the music pump),
    then released over `release` s."""
    x = np.abs(y).max(axis=1)
    hop = 64
    m = x[: len(x) // hop * hop].reshape(-1, hop).max(1) if len(x) >= hop else x[:1]
    if len(m) > 2:
        from scipy.ndimage import maximum_filter1d
        w = max(1, int(hold * sr / hop))
        m = maximum_filter1d(m, size=w, origin=-(w // 2) if w > 1 else 0)
    e = np.zeros_like(m)
    aa, ar = math.exp(-hop / (attack * sr)), math.exp(-hop / (release * sr))
    v = 0.0
    for i, s in enumerate(m):
        v = aa * v + (1 - aa) * s if s > v else ar * v + (1 - ar) * s
        e[i] = v
    return np.interp(np.arange(len(x)), np.arange(len(e)) * hop, e).astype(np.float32)


def _track_hash(project: dict, tr: dict, n: int, t0: float, sr: int) -> str:
    keep = {k: tr[k] for k in ("kind", "clips", "low_cut", "high_cut", "comp", "instrument")}
    mt = [os.path.getmtime(c["file"]) if c.get("file") and os.path.exists(c["file"]) else 0 for c in tr["clips"]]
    return hashlib.sha1(json.dumps([keep, mt, project["bpm"], n, round(t0, 6), sr], sort_keys=True, default=str).encode()).hexdigest()


_TRACK_CACHE: dict = {}


def _track_pre(project: dict, tr: dict, n: int, sr: int, t0: float) -> np.ndarray:
    """Clips + filters + compressor (before volume / pan), cached while the track's content is unchanged."""
    h = _track_hash(project, tr, n, t0, sr)
    if h not in _TRACK_CACHE:
        if len(_TRACK_CACHE) > 64:
            _TRACK_CACHE.pop(next(iter(_TRACK_CACHE)))
        _TRACK_CACHE[h] = _filters(render_track_clips(project, tr, n, sr, t0), tr, sr)
    return _TRACK_CACHE[h]


def audible(project: dict) -> set:
    """Track ids that are heard: solo wins over everything (LMMS / Ardour); muted tracks are silent."""
    ts = project["tracks"]
    if any(t["solo"] for t in ts):
        return {t["id"] for t in ts if t["solo"]}
    return {t["id"] for t in ts if not t["mute"]}


def mix(project: dict, start: float = 0.0, end: float | None = None, sr: int = SR, only: str | None = None,
        master: bool = True, progress=None) -> np.ndarray:
    """The mix on [start, end) as (n, 2). only = one track id (a stem, through its own volume/pan/reverb)."""
    end = project_length(project) if end is None else end
    n = max(1, int(round((end - start) * sr)))
    out = np.zeros((n, 2), np.float32)
    rev_bus = np.zeros((n, 2), np.float32)
    heard = audible(project) if only is None else {only}
    pre = {}
    tracks = [t for t in project["tracks"] if t["kind"] in TRACK_KINDS]
    for i, tr in enumerate(tracks):
        if progress:
            progress(int(80 * i / max(1, len(tracks))), f"🎚 {tr['name']}")
        need = tr["id"] in heard or any(t["duck"].get("under") == tr["id"] and t["id"] in heard for t in tracks)
        if need and tr["clips"]:
            pre[tr["id"]] = _track_pre(project, tr, n, sr, start)
    for tr in tracks:
        if tr["id"] not in heard or tr["id"] not in pre:
            continue
        y = pre[tr["id"]].copy()
        g = automation_curve(tr["automation"].get("volume") or [], n, sr, default=tr["volume_db"], offset=start,
                             mode=tr["automation"].get("mode", "linear"))
        gain = np.where(g <= -96, 0.0, 10 ** (g / 20.0)).astype(np.float32)
        key = tr["duck"].get("under")
        if key and key in pre and key != tr["id"]:
            e = _env_follow(pre[key], sr)
            depth = np.clip((20 * np.log10(np.maximum(e, 1e-9)) + 40) / 10, 0, 1)   # −40 dBFS ਤੋਂ ਸ਼ੁਰੂ, −30 ਉੱਤੇ ਪੂਰਾ
            gain = gain * (10 ** (-float(tr["duck"].get("amount_db", 10)) * depth / 20)).astype(np.float32)
        gain = _smooth_gain(gain, 5.0, sr)
        gl, gr = pan_gains(tr["pan"])
        y[:, 0] *= gain * gl * math.sqrt(2)                       # ਵਿਚਕਾਰ 0 dB (pan law ਦਾ −3 dB ਵਾਪਸ)
        y[:, 1] *= gain * gr * math.sqrt(2)
        out += y
        if tr.get("reverb", 0) > 0:
            rev_bus += y * float(tr["reverb"])
    if np.any(rev_bus):
        import builtin_fx as fx
        m = project["master"]
        wet = fx.Reverb(room_size=float(m.get("reverb_room", 0.55)), damping=0.5, wet_level=1.0, dry_level=0.0)(rev_bus.T, sr).T
        out += np.asarray(wet, np.float32)[:n] * 0.5
    if progress:
        progress(90, "🎛 master")
    if master and only is None:
        out = master_chain(out, project["master"], sr)
    return out


def master_chain(y: np.ndarray, m: dict, sr: int = SR) -> np.ndarray:
    y = y * db_to_lin(m.get("gain_db", 0.0))
    if m.get("target_lufs") is not None:
        try:
            import pyloudnorm as pyln
            L = pyln.Meter(sr).integrated_loudness(y.astype(np.float64))
            if np.isfinite(L):
                y = y * db_to_lin(float(m["target_lufs"]) - L)
        except Exception:
            pass
    if m.get("limiter", True):
        try:
            import builtin_fx as fx
            y = fx.BrickwallLimiter(ceiling_db=float(m.get("ceiling_db", -1.0)))(y.T, sr).T
        except Exception:
            c = db_to_lin(m.get("ceiling_db", -1.0))
            y = np.clip(y, -c, c)
    return np.asarray(y, np.float32)


def _write(path: str, y: np.ndarray, sr: int = SR, bits: int = 24) -> str:
    import soundfile as sf
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    ext = Path(path).suffix.lower()
    if ext in (".wav", ".flac"):
        sf.write(path, y, sr, subtype="PCM_24" if bits == 24 else "PCM_16")
    else:
        tmp = str(Path(path).with_suffix(".tmp.wav"))
        sf.write(tmp, y, sr, subtype="PCM_24")
        args = {".mp3": ["-c:a", "libmp3lame", "-q:a", "0"], ".m4a": ["-c:a", "aac", "-b:a", "256k"]}.get(ext, [])
        subprocess.run([FFMPEG, "-y", "-v", "error", "-i", tmp] + args + [path], check=True)
        os.remove(tmp)
    return path


def render(project: dict, out_path: str, start: float = 0.0, end: float | None = None, progress=None) -> dict:
    y = mix(project, start, end, progress=progress)
    _write(out_path, y)
    return {"file": out_path, "seconds": len(y) / SR, "peak_db": round(20 * math.log10(max(1e-9, float(np.abs(y).max()))), 2)}


def stems(project: dict, out_dir: str, progress=None) -> list:
    """One file per track that has clips (FL Studio's "split mixer tracks"): each through its own volume, pan
    and reverb, without the master limiter, so the stems add up to the mix."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    res = []
    ts = [t for t in project["tracks"] if t["clips"]]
    for i, tr in enumerate(ts):
        if progress:
            progress(int(100 * i / max(1, len(ts))), f"stem: {tr['name']}")
        y = mix(project, 0.0, project_length(project), only=tr["id"])
        safe = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in tr["name"]).strip() or tr["id"]
        res.append(_write(str(Path(out_dir) / f"{i + 1:02d}_{safe}.wav"), y))
    return res


def video_clips(project: dict) -> list:
    """Every picture clip (video, photo, title) on a video track."""
    return [c for t in project["tracks"] if t["kind"] == "video" for c in t["clips"]
            if c["type"] in ("video", "image", "title") and not c.get("mute")]


def export_video(project: dict, out_path: str, progress=None) -> dict:
    """The whole picture (every video track a layer, photos, titles, dissolves, captions) with the full mix as
    MP4 — arrange_video.py (2026-11-22). Before that this joined the video clips end to end."""
    import arrange_video
    return arrange_video.export(project, out_path, progress)


# ═════════════════════════════════════════════════════════════════════════════
#  ਸੰਭਾਲਣਾ / ਖੋਲ੍ਹਣਾ
# ═════════════════════════════════════════════════════════════════════════════
def save(project: dict, path: str) -> str:
    """JSON. File paths are stored relative to the project file when they are below its folder, so a folder
    can be moved or copied as a whole."""
    p = Path(path)
    if p.suffix != PROJECT_EXT:
        p = p.with_suffix(PROJECT_EXT)
    d = copy.deepcopy(project)
    base = p.parent.resolve()
    for t in d["tracks"]:
        for c in t["clips"]:
            if c.get("file"):
                f = Path(c["file"]).resolve()
                try:
                    c["file"] = str(f.relative_to(base))
                except ValueError:
                    c["file"] = str(f)
    d["saved"] = time.strftime("%Y-%m-%d %H:%M:%S")
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return str(p)


def load(path: str) -> tuple:
    """→ (project, missing files). A clip whose file is missing is kept (and marked) so nothing is lost."""
    p = Path(path)
    d = json.loads(p.read_text(encoding="utf-8"))
    if d.get("format") != "amrit-arrange":
        raise ValueError("ਇਹ ਅਰੇਂਜ ਪ੍ਰੋਜੈਕਟ ਨਹੀਂ · not an Arrange project")
    base = p.parent.resolve()
    missing = []
    fresh = new_project()
    for k, v in fresh.items():
        d.setdefault(k, v)
    for k, v in fresh["master"].items():
        d["master"].setdefault(k, v)
    for t in d["tracks"]:
        for k, v in {"low_cut": 0.0, "high_cut": 0.0, "comp": 0.0, "reverb": 0.0, "duck": {"under": None, "amount_db": 10.0},
                     "automation": {"volume": [], "mode": "linear"}, "instrument": None}.items():
            t.setdefault(k, copy.deepcopy(v))
        for c in t["clips"]:
            if c.get("file"):
                f = Path(c["file"])
                f = f if f.is_absolute() else (base / f)
                c["file"] = str(f)
                c["missing"] = not f.exists()
                if c["missing"]:
                    missing.append(str(f))
    return d, missing


# ═════════════════════════════════════════════════════════════════════════════
#  ਵਾਪਸ / ਮੁੜ (undo / redo)
# ═════════════════════════════════════════════════════════════════════════════
class History:
    """Every edit is one step (Audacity's PushState): push(label) after changing the project."""

    def __init__(self, project: dict, limit: int = 200):
        self.limit = limit
        self.states = [("ਸ਼ੁਰੂ", copy.deepcopy(project))]
        self.i = 0

    def push(self, project: dict, label: str) -> None:
        self.states = self.states[: self.i + 1]
        self.states.append((label, copy.deepcopy(project)))
        if len(self.states) > self.limit:
            self.states.pop(0)
        self.i = len(self.states) - 1

    def can_undo(self) -> bool:
        return self.i > 0

    def can_redo(self) -> bool:
        return self.i < len(self.states) - 1

    def undo(self):
        if not self.can_undo():
            return None
        label = self.states[self.i][0]
        self.i -= 1
        return copy.deepcopy(self.states[self.i][1]), label

    def redo(self):
        if not self.can_redo():
            return None
        self.i += 1
        return copy.deepcopy(self.states[self.i][1]), self.states[self.i][0]
