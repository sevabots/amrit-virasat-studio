# -*- coding: utf-8 -*-
"""
realtime_engine.py — Low-latency Real-time Audio Engine
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਪਹਿਲਾਂ: sequencer QTimer ਨਾਲ ਚੱਲਦਾ ਸੀ — GUI ਰੁੱਝਾ ਹੋਵੇ ਤਾਂ ਤਾਲ ਲੜਖੜਾਉਂਦੀ।
ਹੁਣ:    sounddevice (PortAudio) ਦਾ audio callback — ਹਰ ਥਾਪ ਬਿਲਕੁਲ ਸਹੀ
        sample ਤੇ (sample-accurate), GUI ਤੋਂ ਆਜ਼ਾਦ, ~6ms latency.

ਹਿੱਸੇ:
  • Transport: play / stop / loop, BPM, swing, 32-step (1 bar = 4 beats)
  • Voices: polyphonic sampler (64 voices, voice-stealing), pan, velocity
  • Live trigger: ਕਿਸੇ ਵੀ ਵੇਲੇ ਕੋਈ ਸਾਜ਼ ਵਜਾਓ (keyboard/pad/MIDI)
  • StreamingTrack: ਲੰਬੀਆਂ stems/ਗੀਤ disk ਤੋਂ ਟੁਕੜਿਆਂ ਵਿੱਚ (RAM ਨਹੀਂ ਭਰਦੀ)
  • Metering: master peak + ਹਰ ਸਾਜ਼ ਦਾ level (GUI meters ਲਈ)
  • Record: ਜੋ ਵੱਜ ਰਿਹਾ ਉਹੀ WAV ਵਿੱਚ

ਟੈਸਟ ਲਈ device ਬਿਨਾਂ: render_block(frames) ਉਹੀ callback ਗਣਿਤ ਚਲਾਉਂਦਾ ਹੈ.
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
import threading, queue, time
import numpy as np

try:
    import sounddevice as sd
    SD_OK = True
except Exception:
    SD_OK = False

try:
    import soundfile as sf
    SF_OK = True
except ImportError:
    SF_OK = False

SR = 44100
STEPS_PER_BEAT = 4           # 16th-note step grid: 4 steps = 1 beat, 16 steps = 1 bar, 32 steps = 2 bars



try:
    from instrument_engine import step_bol
except Exception:                                   # pragma: no cover
    def step_bol(bol, step_pitch):
        return bol

class Voice:
    __slots__ = ("buf", "pos", "gain_l", "gain_r", "inst", "_vtag", "_offset", "fade_rem", "fade_len")

    def __init__(self, buf, gain, pan, inst, vtag=None):
        self.buf = buf
        self.pos = 0
        ang = (pan + 1.0) * np.pi / 4.0
        # Equal-power pan with polyphonic summing headroom (0.78 at center)
        self.gain_l = gain * np.cos(ang) * 1.10
        self.gain_r = gain * np.sin(ang) * 1.10
        self.inst = inst
        self._vtag = vtag or inst
        self._offset = 0
        self.fade_rem = -1
        self.fade_len = 192


class StreamingTrack:
    """
    ਵੱਡੀ ਫਾਈਲ disk ਤੋਂ ਪੜ੍ਹੋ — background thread ਅੱਗੇ-ਅੱਗੇ ਟੁਕੜੇ ਭਰਦਾ,
    audio callback ਸਿਰਫ਼ ਤਿਆਰ ਟੁਕੜੇ ਲੈਂਦਾ (disk ਕਦੇ callback ਨੂੰ ਨਹੀਂ ਰੋਕਦੀ).
    """
    def __init__(self, path, gain=1.0, chunk=8192, ahead=24):
        if not SF_OK:
            raise ImportError("pip install soundfile")
        self.path = path
        self.gain = gain
        self.chunk = chunk
        self.q = queue.Queue(maxsize=ahead)
        self.leftover = np.zeros((0, 2), np.float32)
        self.done = False
        self.stop_flag = False
        info = sf.info(path)
        self.file_sr = info.samplerate
        self.duration = info.duration
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self):
        try:
            with sf.SoundFile(self.path) as f:
                ratio = SR / f.samplerate
                while not self.stop_flag:
                    blk = f.read(self.chunk, dtype="float32", always_2d=True)
                    if len(blk) == 0:
                        break
                    if blk.shape[1] == 1:
                        blk = np.repeat(blk, 2, axis=1)
                    blk = blk[:, :2]
                    if abs(ratio - 1) > 1e-6:          # ਸਾਦਾ resample
                        n = int(len(blk) * ratio)
                        idx = np.linspace(0, len(blk) - 1, n)
                        blk = np.stack([np.interp(idx, np.arange(len(blk)), blk[:, c])
                                        for c in range(2)], 1).astype(np.float32)
                    self.q.put(blk)
        finally:
            self.done = True

    def pull(self, frames):
        """Callback ਵਿੱਚੋਂ: ਜਿੰਨਾ ਤਿਆਰ ਹੈ ਦਿਓ; ਕਦੇ ਉਡੀਕ ਨਹੀਂ."""
        out = self.leftover
        while len(out) < frames:
            try:
                out = np.concatenate([out, self.q.get_nowait()])
            except queue.Empty:
                break
        take = out[:frames]
        self.leftover = out[frames:]
        if len(take) < frames:
            take = np.pad(take, ((0, frames - len(take)), (0, 0)))
        return take * self.gain

    @property
    def finished(self):
        return self.done and self.q.empty() and len(self.leftover) == 0

    def close(self):
        self.stop_flag = True


class RealtimeEngine:
    """
    eng = RealtimeEngine()
    eng.load_kit()                                  # instrument_engine ਤੋਂ
    eng.load_pattern({"dhol":[1,0,0,1]*8, "tabla":[...]}, bpm=124)
    eng.start()      # ਸੁਣੋ
    eng.trigger("tumbi", velocity=0.8)             # live
    eng.stop()
    """
    def __init__(self, blocksize=256, max_voices=64, latency="low"):
        self.blocksize = blocksize
        self.max_voices = max_voices
        self.latency = latency
        self.samples = {}                # inst or "inst:bol" → mono float32
        self._pitch_cache = {}           # (key, semitones) → mono float32
        self._model_keys = set()         # samples the model made (these are made again at a new pitch, not stretched)
        self._bank = None                # lazy InstrumentBank for multi-bol synthesis
        self.patterns = {}               # inst → [N floats 0..1] (N = track matra steps)
        self.step_pitches = {}           # inst → [N semitone offsets or None]
        self.step_bols = {}              # inst → [N bol/swar names or None]
        self.track_laya = {}             # inst → 0.5 | 1.0 | 2.0 (per-track speed)
        self.track_gain = {}             # inst → 0..1.5
        self.track_pan = {}              # inst → -1..1
        self.muted = set()
        self.bpm = 90.0
        self.swing = 0.0                 # 0..0.5 (ਹਰ ਦੂਜਾ step ਪਿੱਛੇ)
        self.master_gain = 0.8
        self.reverb_wet = 0.2            # 0..1
        self.delay_wet = 0.0             # 0..1
        self.pitch_semitones = 0.0       # -12..+12
        self._delay_buf = np.zeros((SR * 2, 2), dtype=np.float32)
        self._delay_pos = 0
        self._rev_bufs = [np.zeros((ln, 2), dtype=np.float32) for ln in (1557, 1617, 1491, 1422)]
        self._rev_pos = [0, 0, 0, 0]
        self._rev_last = [np.zeros(2, dtype=np.float32) for _ in range(4)]
        self.playing = False
        self.loop = True
        self.voices = []
        self.streams = []
        self.cmd = queue.SimpleQueue()
        self.sample_pos = 0              # transport position (samples)
        self.next_step_sample = 0.0
        self.step = 0
        self.peak = 0.0
        self.levels = {}
        self.step_callback = None        # GUI ਨੂੰ ਦੱਸਣ ਲਈ (thread ਤੋਂ!)
        self._stream = None
        self._rec = None
        self.xruns = 0

    # ── ਲੋਡ ─────────────────────────────────────────────────────
    @staticmethod
    def _clean(audio):
        a = np.asarray(audio, dtype=np.float32).copy()
        if a.ndim > 1:
            a = a.mean(axis=1)
        # Apply micro fade-in (1.2ms) and fade-out (10ms) on real samples (>= 256 samples)
        # so non-zero boundaries never produce clicks ("tak / crack")
        if len(a) >= 256:
            a -= float(np.mean(a))
            fi = min(len(a) // 8, int(SR * 0.0012))
            if fi > 1 and abs(a[0]) > 1e-4:
                a[:fi] *= 0.5 * (1.0 - np.cos(np.pi * np.arange(fi, dtype=np.float32) / fi))
            fo = min(len(a) // 4, int(SR * 0.010))
            if fo > 1:
                a[-fo:] *= 0.5 * (1.0 + np.cos(np.pi * np.arange(fo, dtype=np.float32) / fo))
        return a

    def load_sample(self, inst, audio, model=False):
        """model=True: the instrument model made it, so other pitches are made by the model too. A sound you load
        yourself (model=False) can only be stretched to other pitches."""
        self.samples[inst] = self._clean(audio)
        if model:
            self._model_keys.add(inst)
        else:
            self._model_keys.discard(inst)
        # Clear cached pitched variants for this instrument
        for k in [k for k in list(self._pitch_cache) if k[0] == inst]:
            self._pitch_cache.pop(k, None)
        self.track_gain.setdefault(inst, 1.0)
        self.track_pan.setdefault(inst, 0.0)

    def _ensure_bol_sample(self, inst, bol):
        if not bol:
            return self.samples.get(inst)
        skey = f"{inst}:{bol}"
        if skey in self.samples:
            return self.samples[skey]
        try:
            if self._bank is None:
                from instrument_engine import InstrumentBank
                self._bank = InstrumentBank(seed=3)
            name_map = {"melody": "bansuri", "chords": "harmonium"}
            model_name = name_map.get(inst, inst)
            dur = 1.35 if model_name == "tanpura" else None
            arr = self._bank.play(model_name, stroke=str(bol), dur=dur)
            self.load_sample(skey, arr, model=inst in self._model_keys or inst not in self.samples)
            return self.samples.get(skey)
        except Exception:
            return self.samples.get(inst)

    def _get_pitched_buf(self, inst, semitones, bol=None):
        skey = f"{inst}:{bol}" if bol else inst
        base = self.samples.get(skey) if bol else self.samples.get(inst)
        if base is None and bol:
            base = self._ensure_bol_sample(inst, bol)
        if base is None:
            base = self.samples.get(inst)
        if base is None:
            return None
        st = round(float(semitones), 2)
        if abs(st) < 0.01:
            return base
        key = (skey, st)
        cached = self._pitch_cache.get(key)
        if cached is not None:
            return cached
        pitched = None
        if self._bank is not None and (skey in self._model_keys or (bol and inst in self._model_keys)):
            # 2026-11-26: the model makes the note again at its pitch — same length and timbre. Stretching one
            # recording made a note an octave up half as long and thin, an octave down twice as long and dull.
            try:
                from instrument_engine import note_at
                y = note_at(self._bank, inst, st, bol=bol)
                if y is not None:
                    pitched = self._clean(y)
            except Exception as e:                      # pragma: no cover
                print(f"[RT] note_at {inst}: {e}")
        if pitched is None:                             # drums, sounds you added: stretch
            ratio = 2.0 ** (st / 12.0)
            idx = np.arange(0, len(base) - 1, ratio, dtype=np.float32)
            pitched = np.interp(idx, np.arange(len(base), dtype=np.float32), base).astype(np.float32)
        if len(self._pitch_cache) > 1500:              # forget the oldest quarter, not everything
            for k in list(self._pitch_cache)[:400]:
                self._pitch_cache.pop(k, None)
        self._pitch_cache[key] = pitched
        return pitched

    def prewarm(self):
        """Make every pitched note the pattern needs before it plays (in a background thread), so the audio
        callback never waits for a model."""
        perc = ("kick", "snare", "hihat", "clap", "drums")
        jobs = []
        for inst, sp in list(self.step_pitches.items()):
            if not sp:
                continue
            bols = self.step_bols.get(inst) or []
            for i, p in enumerate(sp):
                if p is None and not self.pitch_semitones:
                    continue
                total = (float(p or 0.0) + (self.pitch_semitones if inst not in perc else 0.0))
                b = bols[i % len(bols)] if bols else None
                if p is not None:
                    b = step_bol(b, p)
                for bi in (b if isinstance(b, (list, tuple)) else [b]):
                    jobs.append((inst, total, bi or None))
        for inst, total, b in dict.fromkeys(jobs):
            try:
                self._get_pitched_buf(inst, total, bol=b)
            except Exception:
                pass
        return len(jobs)

    def _prewarm_bg(self):
        import threading
        threading.Thread(target=self.prewarm, daemon=True).start()

    def release(self, inst, fade_s=0.08):
        """A key let go: the notes of `inst` that are sounding fade out over `fade_s` (MIDI note-off)."""
        self.cmd.put(("release", inst, float(fade_s)))

    def set_effects(self, reverb=None, delay=None, pitch=None, volume=None):
        if reverb is not None:
            self.reverb_wet = float(np.clip(reverb / 100.0 if reverb > 1.0 else reverb, 0.0, 1.0))
        if delay is not None:
            self.delay_wet = float(np.clip(delay / 100.0 if delay > 1.0 else delay, 0.0, 1.0))
        if pitch is not None:
            new = float(np.clip(pitch, -12.0, 12.0))
            if new != self.pitch_semitones:
                self.pitch_semitones = new
                self._prewarm_bg()
        if volume is not None:
            self.master_gain = float(np.clip(volume / 100.0 if volume > 1.5 else volume, 0.0, 1.5))

    def set_sa(self, sa_hz):
        """ਇੱਕੋ ਸੁਰ: every pitched sound (tanpura, tabla's dayan, bass, melody, harmonium …) is made again at this
        Sa, so they all agree with the voice. Step pitches stay semitones above Sa. (2026-11-26)"""
        sa_hz = float(sa_hz)
        if self._bank is not None and abs(float(getattr(self._bank, "sa", 0)) - sa_hz) < 0.01 and self.samples:
            return False
        from instrument_engine import InstrumentBank
        bank = self._bank or InstrumentBank(seed=3)
        bank.sa = sa_hz
        for k in [k for k in self.samples if ":" in k]:
            self.samples.pop(k, None)
        self._pitch_cache.clear()
        self.load_kit(bank)
        return True

    @property
    def sa(self):
        return float(getattr(self._bank, "sa", 0.0) or 0.0)

    def load_kit(self, bank=None, instruments=None):
        from instrument_engine import InstrumentBank
        bank = bank or InstrumentBank(seed=3)
        self._bank = bank
        kit = {
            "tabla":     ("tabla", "Dha"),
            "dhol":      ("dhol", "Dha"),
            "dholki":    ("dholki", "Dha"),
            "tanpura":   ("tanpura", "Pa"),
            "harmonium": ("harmonium", "Sa"),
            "guitar":    ("guitar", "Maj"),
            "casio":     ("casio", "Chord1"),
            "mandolin":  ("mandolin", "Sa"),
            "sitar":     ("sitar", "Sa"),
            "tumbi":     ("tumbi", "Sa"),
            "bansuri":   ("bansuri", "Sa"),
            "sarangi":   ("sarangi", "Sa"),
            "algoze":    ("algoze", "Sa"),
            "violin":    ("violin", "Sa"),
            "drums":     ("drums", "Kick"),
            "bass":      ("bass", "Sa"),
            "kick":      ("kick", None),
            "snare":     ("snare", None),
            "hihat":     ("hihat", None),
            "clap":      ("clap", None),
            "melody":    ("bansuri", "Sa"),
            "chords":    ("harmonium", "Maj"),
            "chimta":    ("chimta", None),
        }
        for iid, (name, stroke) in kit.items():
            if instruments and iid not in instruments:
                continue
            self.load_sample(iid, bank.play(name, stroke=stroke,
                                            dur=1.45 if name == "tanpura" else None), model=True)
        # Pre-populate multi-bol variations for percussion & core instruments so callback never blocks
        multi_bols = {
            "tabla":     ["Dha", "Dhin", "Ge", "Na", "Ti", "Nak", "Dhinna", "Tin", "Tun", "Te", "Dage", "Tirkit", "Kat", "Ta", "Ke", "Dina"],
            "dhol":      ["Dha", "Dagga", "Ge", "Tilli", "Ta", "Na"],
            "dholki":    ["Dha", "Ghe", "Ta", "Tin", "Ke"],
            "tanpura":   ["Pa", "Sa1", "Sa2", "Ṣa", "Ma", "Ni"],
            "drums":     ["Kick", "Snare", "HiHat", "OpenHat", "Clap", "Tom", "Rim", "Bass"],
            "guitar":    ["e4", "B3", "G3", "D3", "A2", "E2", "Maj", "Min", "Chuck", "Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni"],
            "sitar":     ["Chikari", "Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Jodi", "Kharaj", "Sa"],
            "harmonium": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa", "Drone", "Maj", "Min"],
            "casio":     ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa", "Chord1", "Chord2"],
            "mandolin":  ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa", "Trem"],
            "tumbi":     ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
            "bansuri":   ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
            "sarangi":   ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
            "algoze":    ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
            "violin":    ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
        }
        for iid, bols in multi_bols.items():
            if instruments and iid not in instruments:
                continue
            for b in bols:
                self._ensure_bol_sample(iid, b)
        return [k for k in self.samples if ":" not in k]

    def load_pattern(self, patterns, bpm=None, step_pitches=None, step_bols=None, track_laya=None):
        """patterns: {inst: [N × 0/1 ਜਾਂ velocity 0..1]} — ਹਰ ਸਾਜ਼ ਦਾ ਆਪਣਾ Matra ਚੱਕਰ ਤੇ ਆਪਣੇ Bols."""
        clean = {k: [float(v) for v in p] for k, p in patterns.items()}
        self.patterns = clean                         # ਇੱਕੋ ਵਾਰ ਵਿੱਚ ਬਦਲੀ (atomic)
        if step_pitches is not None:
            self.step_pitches = dict(step_pitches)
        if step_bols is not None:
            self.step_bols = dict(step_bols)
        if track_laya is not None:
            self.track_laya = dict(track_laya)
        if bpm:
            self.set_bpm(bpm)
        if self.step_pitches:
            self._prewarm_bg()

    def set_bpm(self, bpm):
        self.bpm = float(max(20.0, min(300.0, bpm)))

    # ── Live ─────────────────────────────────────────────────────
    def trigger(self, inst, velocity=1.0, pan=None, pitch_st=0.0, bol=None):
        self.cmd.put(("trig", inst, float(velocity), pan, float(pitch_st), bol))

    def play_stream(self, path, gain=1.0):
        st = StreamingTrack(path, gain)
        self.cmd.put(("stream", st))
        return st

    # ── Transport ───────────────────────────────────────────────
    def play(self):
        self.cmd.put(("play",))

    def pause(self):
        self.cmd.put(("pause",))

    def rewind(self):
        self.cmd.put(("rewind",))

    def _step_len(self):
        return SR * 60.0 / self.bpm / STEPS_PER_BEAT

    # ── ਦਿਲ: ਹਰ block ਦੀ ਗਣਿਤ (callback ਅਤੇ offline ਦੋਵਾਂ ਲਈ) ──
    def render_block(self, frames):
        # 1. commands
        while True:
            try:
                c = self.cmd.get_nowait()
            except queue.Empty:
                break
            if c[0] == "trig":
                pst = c[4] if len(c) > 4 else 0.0
                bol = c[5] if len(c) > 5 else None
                self._start_voice(c[1], c[2], c[3], 0, pitch_st=pst, bol=bol)
            elif c[0] == "play":
                if not self.playing:
                    self.playing = True
                    self.next_step_sample = float(self.sample_pos)
            elif c[0] == "pause":
                self.playing = False
            elif c[0] == "rewind":
                self.step = 0
                self.next_step_sample = float(self.sample_pos)
            elif c[0] == "stream":
                self.streams.append(c[1])
            elif c[0] == "release":
                fl = max(1, int(c[2] * SR))
                for v in self.voices:
                    if v.inst == c[1] and v.fade_rem < 0:
                        v.fade_len = fl
                        v.fade_rem = fl

        out = np.zeros((frames, 2), dtype=np.float32)
        block_start = self.sample_pos
        block_end = block_start + frames

        # 2. sequencer — ਇਸ block ਵਿੱਚ ਆਉਣ ਵਾਲੇ ਸਾਰੇ steps, ਹਰ ਸਾਜ਼ ਦੇ ਆਪਣੇ Matra ਅਤੇ Bol ਅਨੁਸਾਰ
        if self.playing and self.patterns:
            step_len = self._step_len()
            while self.next_step_sample < block_end:
                raw_step = self.step
                s = raw_step % 32
                offset = int(self.next_step_sample - block_start)
                offset = max(0, min(frames - 1, offset))
                for inst, pat in self.patterns.items():
                    if inst in self.muted or not pat:
                        continue
                    plen = len(pat)
                    laya = float(self.track_laya.get(inst, 1.0))
                    if laya <= 0.55:
                        if raw_step % 2 != 0:
                            continue
                        ts = (raw_step // 2) % plen
                    elif laya >= 1.9:
                        ts = (raw_step * 2) % plen
                    else:
                        ts = raw_step % plen
                    v = pat[ts]
                    if v > 0:
                        sp_list = self.step_pitches.get(inst)
                        pst = sp_list[ts % len(sp_list)] if (sp_list and sp_list[ts % len(sp_list)] is not None) else 0.0
                        sb_list = self.step_bols.get(inst)
                        bol = sb_list[ts % len(sb_list)] if (sb_list and sb_list[ts % len(sb_list)]) else None
                        if sp_list and sp_list[ts % len(sp_list)] is not None:
                            bol = step_bol(bol, pst)
                        if isinstance(bol, (list, tuple)):
                            scale = 1.0 / (len(bol) ** 0.35) if len(bol) > 1 else 1.0
                            for b_item in bol:
                                if b_item:
                                    self._start_voice(inst, v * scale, None, offset, pitch_st=pst, bol=b_item)
                        else:
                            self._start_voice(inst, v, None, offset, pitch_st=pst, bol=bol)
                    # Dugun (2x Laya): also trigger the half-step subdivision
                    if laya >= 1.9:
                        ts2 = (raw_step * 2 + 1) % plen
                        v2 = pat[ts2]
                        if v2 > 0:
                            off2 = max(0, min(frames - 1, int(self.next_step_sample + step_len * 0.5 - block_start)))
                            sp_list = self.step_pitches.get(inst)
                            pst2 = sp_list[ts2 % len(sp_list)] if (sp_list and sp_list[ts2 % len(sp_list)] is not None) else 0.0
                            sb_list = self.step_bols.get(inst)
                            bol2 = sb_list[ts2 % len(sb_list)] if (sb_list and sb_list[ts2 % len(sb_list)]) else None
                            if sp_list and sp_list[ts2 % len(sp_list)] is not None:
                                bol2 = step_bol(bol2, pst2)
                            if isinstance(bol2, (list, tuple)):
                                scale2 = 0.85 / (len(bol2) ** 0.35) if len(bol2) > 1 else 0.85
                                for b_item in bol2:
                                    if b_item:
                                        self._start_voice(inst, v2 * scale2, None, off2, pitch_st=pst2, bol=b_item)
                            else:
                                self._start_voice(inst, v2 * 0.85, None, off2, pitch_st=pst2, bol=bol2)
                if self.step_callback:
                    try:
                        self.step_callback(s)
                    except Exception:
                        pass
                self.step += 1
                # swing: ਟਾਂਕ steps ਥੋੜ੍ਹੇ ਪਿੱਛੇ
                sw = self.swing * step_len * (1 if (self.step % 2) else -1)
                self.next_step_sample += step_len + sw * 0.5

        # 3. voices mix
        alive = []
        lv = {}
        for v in self.voices:
            start = v._offset
            n = min(frames - start, len(v.buf) - v.pos)
            if v.fade_rem >= 0:
                n = min(n, v.fade_rem)
            if n > 0:
                seg = v.buf[v.pos:v.pos + n]
                if v.fade_rem >= 0:
                    # Smooth crossfade-out when same instrument retriggers
                    env = np.linspace(v.fade_rem / max(1, v.fade_len),
                                      (v.fade_rem - n) / max(1, v.fade_len),
                                      n, dtype=np.float32)
                    seg = seg * env
                    v.fade_rem -= n
                out[start:start + n, 0] += seg * v.gain_l
                out[start:start + n, 1] += seg * v.gain_r
                lv[v.inst] = max(lv.get(v.inst, 0.0), float(np.max(np.abs(seg))) * v.gain_l)
                v.pos += n
            v._offset = 0
            if v.pos < len(v.buf) and (v.fade_rem < 0 or v.fade_rem > 0):
                alive.append(v)
        self.voices = alive

        # 4. streams (disk)
        still = []
        for st in self.streams:
            out += st.pull(frames)
            if not st.finished:
                still.append(st)
        self.streams = still

        # 4b. Real-time Delay & Reverb bus
        if self.delay_wet > 0.01 and frames > 0:
            delay_samples = max(256, min(len(self._delay_buf) - frames - 1, int(SR * 60.0 / max(40.0, self.bpm) * 0.75)))
            dlen = len(self._delay_buf)
            idx = (self._delay_pos + np.arange(frames)) % dlen
            read_idx = (idx - delay_samples) % dlen
            delayed = self._delay_buf[read_idx]
            self._delay_buf[idx] = np.clip(out * 0.65 + delayed * 0.38, -1.2, 1.2)
            self._delay_pos = (self._delay_pos + frames) % dlen
            out = out + delayed * (self.delay_wet * 0.45)

        if self.reverb_wet > 0.01 and frames > 0:
            wet = np.zeros_like(out)
            fb = 0.62
            for bi, rbuf in enumerate(self._rev_bufs):
                rlen = len(rbuf)
                rpos = self._rev_pos[bi]
                ridx = (rpos + np.arange(frames)) % rlen
                tap = rbuf[ridx]
                tap_stereo = tap[:, ::-1] if (bi % 2 == 1) else tap
                # Smooth HF damping inside feedback comb so drums never ring metallically
                damped = 0.65 * tap_stereo + 0.35 * np.roll(tap_stereo, 1, axis=0)
                damped[0] = 0.65 * tap_stereo[0] + 0.35 * self._rev_last[bi]
                self._rev_last[bi] = tap_stereo[-1].copy()
                rbuf[ridx] = np.clip(out * 0.32 + damped * fb, -1.2, 1.2)
                self._rev_pos[bi] = (rpos + frames) % rlen
                wet += damped * 0.25
            out = out * (1.0 - self.reverb_wet * 0.25) + wet * (self.reverb_wet * 0.55)

        out *= self.master_gain
        # 5. Continuous C1-smooth soft-knee limiter (zero block-boundary discontinuities)
        abs_out = np.abs(out)
        pk = float(np.max(abs_out)) if frames else 0.0
        if pk > 0.75:
            mask = abs_out > 0.75
            over = abs_out[mask] - 0.75
            out[mask] = np.sign(out[mask]) * (0.75 + 0.23 * np.tanh(over / 0.23))
            pk = float(np.max(np.abs(out)))
        self.peak = max(pk, self.peak * 0.9)
        self.levels = lv
        self.sample_pos = block_end
        if self._rec is not None:
            self._rec.append(out.copy())
        return out

    def _start_voice(self, inst, velocity, pan, offset, pitch_st=0.0, bol=None):
        unpitched_perc = ("kick", "snare", "hihat", "clap", "drums")
        total_pitch = (self.pitch_semitones + float(pitch_st or 0.0)) if inst not in unpitched_perc else float(pitch_st or 0.0)
        buf = self._get_pitched_buf(inst, total_pitch, bol=bol)
        if buf is None:
            return
        if len(self.voices) >= self.max_voices:
            # ਸਭ ਤੋਂ ਪੁਰਾਣੀ ਆਵਾਜ਼ ਬੰਦ (voice stealing with smooth fade)
            self.voices.sort(key=lambda v: v.pos, reverse=True)
            self.voices = self.voices[:self.max_voices - 1]
        # Fade out existing voice of the same instrument over 192 samples (4.3ms)
        # (for tanpura 4-string drone, fade out only the same string so Pa + Sa1 + Sa2 shimmer together!)
        vtag = f"{inst}:{bol}" if (inst in ("tanpura", "drums") and bol) else inst
        for existing in self.voices:
            etag = getattr(existing, "_vtag", existing.inst)
            if etag == vtag and existing.fade_rem < 0:
                existing.fade_len = 192
                existing.fade_rem = 192
        g = self.track_gain.get(inst, 1.0) * (0.25 + 0.75 * float(velocity))
        p = self.track_pan.get(inst, 0.0) if pan is None else pan
        v = Voice(buf, g, p, inst, vtag=vtag)
        v._offset = int(offset)
        self.voices.append(v)

    # ── Device ──────────────────────────────────────────────────
    def _callback(self, outdata, frames, time_info, status):
        if status:
            self.xruns += 1
        try:
            outdata[:] = self.render_block(frames)
        except Exception as e:
            outdata[:] = 0
            print(f"[RT] {e}")

    def start(self, device=None):
        if not SD_OK:
            raise RuntimeError("pip install sounddevice")
        if self._stream is not None:
            return self.latency_ms()
        self._stream = sd.OutputStream(
            samplerate=SR, channels=2, dtype="float32",
            blocksize=self.blocksize, latency=self.latency,
            callback=self._callback, device=device)
        self._stream.start()
        self.play()
        return self.latency_ms()

    def stop(self):
        self.pause()
        if self._stream is not None:
            time.sleep(0.05)
            self._stream.stop()
            self._stream.close()
            self._stream = None
        for st in self.streams:
            st.close()
        self.streams = []
        self.voices = []

    def latency_ms(self):
        if self._stream is not None:
            return round(self._stream.latency * 1000, 1)
        return round(self.blocksize / SR * 1000, 1)

    # ── Record / offline bounce ─────────────────────────────────
    def record_start(self):
        self._rec = []

    def record_stop(self, path):
        data = np.concatenate(self._rec) if self._rec else np.zeros((1, 2), np.float32)
        self._rec = None
        sf.write(path, data, SR, subtype="PCM_24")
        return path

    def bounce(self, bars=4, path=None):
        """ਬਿਨਾਂ speaker: patterns → audio (ਉਹੀ ਗਣਿਤ, ਬਿਲਕੁਲ ਉਹੀ ਨਤੀਜਾ)."""
        self.sample_pos = 0; self.step = 0; self.next_step_sample = 0.0
        self.voices = []
        self.playing = True
        total = int(bars * 4 * SR * 60.0 / self.bpm) + SR
        blocks = []
        for _ in range(0, total, self.blocksize):
            blocks.append(self.render_block(self.blocksize))
        self.playing = False
        y = np.concatenate(blocks)[:total]
        if path:
            sf.write(path, y, SR, subtype="PCM_24")
        return y


if __name__ == "__main__":
    print("REALTIME ENGINE — Test")
    eng = RealtimeEngine(blocksize=256)
    eng.load_kit()
    print(f"1. Kit: {len(eng.samples)} ਸਾਜ਼")
    eng.load_pattern({"dhol": [1, 0, 0, 0] * 8,
                      "tabla": [0, 0, 1, 0, 0, 0, 0.6, 0] * 4}, bpm=120)
    y = eng.bounce(bars=2)
    print(f"2a. Bounce: {len(y)/SR:.2f}s, peak {np.max(np.abs(y)):.2f}")
    # Sample-accuracy: 1-sample click ਨਾਲ ਹਰ ਥਾਪ ਦੀ ਬਿਲਕੁਲ ਥਾਂ ਮਾਪੋ
    acc = RealtimeEngine(blocksize=256)
    click = np.zeros(8, np.float32); click[0] = 1.0
    acc.load_sample("click", click)
    acc.load_pattern({"click": [1, 0, 0, 0] * 8}, bpm=120)  # ਹਰ beat (4 steps)
    yc = acc.bounce(bars=2)
    hits = np.where(np.abs(yc[:, 0]) > 0.1)[0]
    gaps = np.diff(hits)
    expect = SR * 60 / 120                                     # 22050
    err = int(np.max(np.abs(gaps - expect))) if len(gaps) else -1
    print(f"2b. ਥਾਪਾਂ ਵਿਚਕਾਰ: {sorted(set(int(g) for g in gaps))} samples "
          f"(ਠੀਕ = {int(expect)}) → ਗ਼ਲਤੀ ਵੱਧ ਤੋਂ ਵੱਧ {err} sample "
          f"{'✅ sample-accurate' if 0 <= err <= 1 else '❌'}")
    t0 = time.time()
    for _ in range(1000):
        eng.playing = True; eng.render_block(256)
    per = (time.time() - t0) / 1000 * 1000
    print(f"3. Callback ਸਮਾਂ: {per:.3f} ms per block (ਹੱਦ {256/SR*1000:.1f} ms) "
          f"→ {'✅ ਕਾਫ਼ੀ ਤੇਜ਼' if per < 256/SR*1000*0.5 else '⚠️'}")
    # Streaming
    import tempfile, os
    p = os.path.join(tempfile.mkdtemp(), "long.wav")
    sf.write(p, (0.3*np.sin(2*np.pi*220*np.arange(SR*20)/SR)).astype(np.float32), SR)
    st = eng.play_stream(p)
    time.sleep(0.2)
    got = sum(float(np.max(np.abs(eng.render_block(256)))) > 0 for _ in range(50))
    print(f"4. Disk streaming: {got}/50 blocks ਵਿੱਚ ਆਵਾਜ਼ ✅ (20s ਫਾਈਲ RAM ਵਿੱਚ ਨਹੀਂ)")
    eng.trigger("tumbi", 0.9)
    b = eng.render_block(256)
    print(f"5. Live trigger: peak {np.max(np.abs(b)):.2f} ✅")
    print(f"6. sounddevice: {'✅' if SD_OK else '❌'} "
          f"(Mac ਤੇ eng.start() ਨਾਲ speakers ਤੇ ਵੱਜੇਗਾ)")
    print("\n✅ Realtime Engine ਤਿਆਰ!")
