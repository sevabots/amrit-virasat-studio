"""
audio_engine_v2.py — Amrit Studio Phase 1 Audio Engine
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Features:
  • Real .wav/.mp3 sample loading (drop files in /sounds/)
  • High-quality synthesis fallback (no samples needed)
  • 32-step pattern support
  • 16-second clone analysis
  • 3 auto-variations from cloned pattern
  • Per-instrument reverb/delay/pitch
  • WAV recording
"""

import os, time, wave, struct, threading
import numpy as np

try:
    import pygame, pygame.mixer
    pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=1024)
    pygame.mixer.init()
    pygame.mixer.set_num_channels(64)
    PYGAME_OK = True
except Exception as e:
    print(f"[Audio] pygame missing: {e}"); PYGAME_OK = False

# Mic input: sounddevice ਪਹਿਲਾਂ (Mac ਤੇ PortAudio ਨਾਲ ਆਉਂਦਾ), pyaudio fallback
try:
    import sounddevice as sd; SD_OK = True
except Exception:
    SD_OK = False
try:
    import pyaudio; PYAUDIO_OK = True
except ImportError:
    PYAUDIO_OK = False
MIC_OK = SD_OK or PYAUDIO_OK
if not MIC_OK:
    print("[Audio] pip install sounddevice  (needed for clone + recording)")

SR = 44100   # sample rate

# ── High-quality synthesis config ───────────────────────────────
# Each instrument has layered oscillators for richer sound
SYNTH = {
    "kick": {
        "layers": [
            {"freq":60,  "type":"sine",  "amp":1.0, "decay":0.40, "pitch_drop":55},
            {"freq":120, "type":"sine",  "amp":0.3, "decay":0.20, "pitch_drop":0},
        ],
        "noise": {"amp":0.15, "decay":0.02},
        "click": True,
    },
    "snare": {
        "layers": [
            {"freq":185, "type":"triangle","amp":0.7,"decay":0.18,"pitch_drop":0},
            {"freq":290, "type":"sine",    "amp":0.3,"decay":0.12,"pitch_drop":0},
        ],
        "noise": {"amp":0.9, "decay":0.20},
        "click": False,
    },
    "hihat_closed": {
        "layers": [
            {"freq":8000,"type":"square","amp":0.5,"decay":0.04,"pitch_drop":0},
        ],
        "noise": {"amp":0.8, "decay":0.035},
        "click": False,
    },
    "hihat": {
        "layers": [
            {"freq":6000,"type":"square","amp":0.4,"decay":0.06,"pitch_drop":0},
        ],
        "noise": {"amp":0.7, "decay":0.055},
        "click": False,
    },
    "dhol_bass": {
        "layers": [
            {"freq":80,  "type":"sine","amp":1.0,"decay":0.55,"pitch_drop":45},
            {"freq":160, "type":"sine","amp":0.2,"decay":0.30,"pitch_drop":20},
        ],
        "noise": {"amp":0.1, "decay":0.04},
        "click": True,
    },
    "dhol": {
        "layers": [
            {"freq":90,  "type":"sine","amp":1.0,"decay":0.50,"pitch_drop":40},
            {"freq":180, "type":"sine","amp":0.25,"decay":0.25,"pitch_drop":15},
        ],
        "noise": {"amp":0.12, "decay":0.04},
        "click": True,
    },
    "tabla_bayan": {
        "layers": [
            {"freq":100,"type":"sine","amp":1.0,"decay":0.45,"pitch_drop":30},
            {"freq":200,"type":"sine","amp":0.2,"decay":0.30,"pitch_drop":10},
        ],
        "noise": {"amp":0.05, "decay":0.02},
        "click": False,
    },
    "tabla": {
        "layers": [
            {"freq":240,"type":"sine","amp":1.0,"decay":0.35,"pitch_drop":35},
            {"freq":480,"type":"sine","amp":0.3,"decay":0.20,"pitch_drop":15},
            {"freq":720,"type":"sine","amp":0.1,"decay":0.10,"pitch_drop":0},
        ],
        "noise": {"amp":0.04, "decay":0.02},
        "click": False,
    },
    "clap": {
        "layers": [
            {"freq":900,"type":"sine","amp":0.4,"decay":0.12,"pitch_drop":0},
        ],
        "noise": {"amp":1.0, "decay":0.14},
        "click": False,
    },
    "bass": {
        "layers": [
            {"freq":55,  "type":"sawtooth","amp":0.8,"decay":0.60,"pitch_drop":0},
            {"freq":110, "type":"sine",    "amp":0.4,"decay":0.55,"pitch_drop":0},
            {"freq":165, "type":"sine",    "amp":0.15,"decay":0.40,"pitch_drop":0},
        ],
        "noise": {"amp":0.0, "decay":0.0},
        "click": False,
    },
    "chords": {
        "layers": [
            {"freq":261,"type":"sine","amp":0.6,"decay":0.90,"pitch_drop":0},  # C4
            {"freq":329,"type":"sine","amp":0.5,"decay":0.90,"pitch_drop":0},  # E4
            {"freq":392,"type":"sine","amp":0.4,"decay":0.90,"pitch_drop":0},  # G4
        ],
        "noise": {"amp":0.0, "decay":0.0},
        "click": False,
    },
    "melody": {
        "layers": [
            {"freq":440,"type":"sine","amp":0.8,"decay":0.70,"pitch_drop":0},
            {"freq":880,"type":"sine","amp":0.2,"decay":0.50,"pitch_drop":0},
        ],
        "noise": {"amp":0.0, "decay":0.0},
        "click": False,
    },
    "tanpura": {
        "layers": [
            {"freq":65,  "type":"sine","amp":0.7,"decay":2.00,"pitch_drop":0},
            {"freq":130, "type":"sine","amp":0.5,"decay":1.80,"pitch_drop":0},
            {"freq":195, "type":"sine","amp":0.3,"decay":1.50,"pitch_drop":0},
            {"freq":260, "type":"sine","amp":0.15,"decay":1.20,"pitch_drop":0},
        ],
        "noise": {"amp":0.0,"decay":0.0},
        "click": False,
    },
    "sitar": {
        "layers": [
            {"freq":294,"type":"sawtooth","amp":0.6,"decay":1.20,"pitch_drop":0},
            {"freq":588,"type":"sawtooth","amp":0.3,"decay":0.90,"pitch_drop":0},
            {"freq":882,"type":"sine",    "amp":0.1,"decay":0.60,"pitch_drop":0},
        ],
        "noise":{"amp":0.05,"decay":0.05},
        "click":False,
    },
    "dholki": {
        "layers": [
            {"freq":130,"type":"sine","amp":1.0,"decay":0.30,"pitch_drop":25},
            {"freq":260,"type":"sine","amp":0.2,"decay":0.15,"pitch_drop":10},
        ],
        "noise":{"amp":0.08,"decay":0.03},
        "click":True,
    },
}

# ── Reverb impulse cache ─────────────────────────────────────────
_reverb_cache = {}

def _make_reverb_ir(decay_sec=1.5):
    key = round(decay_sec, 1)
    if key in _reverb_cache:
        return _reverb_cache[key]
    n = int(SR * decay_sec)
    ir = np.random.randn(n) * np.exp(-3 * np.arange(n) / n)
    ir /= (np.max(np.abs(ir)) + 1e-9)
    _reverb_cache[key] = ir
    return ir

def _waveform(type_, freq, t):
    if type_ == "sine":
        return np.sin(2 * np.pi * freq * t)
    elif type_ == "triangle":
        return 2 * np.abs(2 * (t * freq - np.floor(t * freq + 0.5))) - 1
    elif type_ == "sawtooth":
        return 2 * (t * freq - np.floor(t * freq + 0.5))
    elif type_ == "square":
        return np.sign(np.sin(2 * np.pi * freq * t))
    return np.sin(2 * np.pi * freq * t)


class AudioEngine:
    def __init__(self, sounds_dir="sounds"):
        self.sounds_dir  = sounds_dir
        self.samples     = {}   # inst_id → pygame.Sound (loaded from file)
        self.synth_cache = {}   # inst_id → pygame.Sound (synthesized)
        self.effects = {"reverb":0.15, "delay":0.0, "pitch":0}

        self._recording   = False
        self._rec_frames  = []
        self._rec_path    = None

        os.makedirs(sounds_dir, exist_ok=True)
        self._pitch_cache = {}
        self._bank = None

        # ਨਵੇਂ physical-model ਸਾਜ਼ (instrument_engine) — ਜਿਹੜੀਆਂ ਫਾਈਲਾਂ
        # ਤੁਸੀਂ ਆਪ ਪਾਈਆਂ ਹਨ ਉਹ ਨਹੀਂ ਬਦਲਦੇ
        try:
            from instrument_engine import InstrumentBank
            self._bank = InstrumentBank(seed=7)
            self._bank.export_sequencer_kit(sounds_dir)
        except Exception as e:
            print(f"[Audio] instrument_engine: {e}")

        if PYGAME_OK:
            self._auto_load_sounds()
            self._presynthesize_all()

    def set_sa(self, sa_hz):
        """ਇੱਕੋ ਸੁਰ: make the model instruments again at this Sa (sounds you added yourself keep their pitch)."""
        if self._bank is None:
            return False
        if abs(float(self._bank.sa) - float(sa_hz)) < 0.01:
            return False
        self._bank.sa = float(sa_hz)
        self._bank.export_sequencer_kit(self.sounds_dir if hasattr(self, "sounds_dir") else "sounds")
        for k in [k for k in list(self.samples) if ":" in k]:
            self.samples.pop(k, None)
        self._pitch_cache.clear()
        if PYGAME_OK:
            self._auto_load_sounds()
        return True

    # ── AUTO-LOAD from /sounds/ folder ──────────────────────────
    def _auto_load_sounds(self):
        """
        Looks for files like kick.wav, tabla.wav, dhol.mp3 etc.
        in the sounds/ folder and loads them automatically.
        """
        if not os.path.isdir(self.sounds_dir):
            return
        for fname in os.listdir(self.sounds_dir):
            base = os.path.splitext(fname)[0].lower()
            ext  = os.path.splitext(fname)[1].lower()
            if ext not in (".wav", ".mp3", ".ogg", ".flac"):
                continue
            # Match filename to instrument id — ਪਹਿਲਾਂ ਪੂਰਾ ਮੇਲ
            # (ਪਹਿਲਾਂ 'dholki.wav' ਗ਼ਲਤੀ ਨਾਲ 'dhol' ਬਣ ਜਾਂਦਾ ਸੀ)
            if base in SYNTH:
                matched = base
            else:
                matched = base
                for iid in sorted(SYNTH, key=len, reverse=True):
                    if base.startswith(iid):
                        matched = iid
                        break
            path = os.path.join(self.sounds_dir, fname)
            try:
                snd = pygame.mixer.Sound(path)
                self.samples[matched] = snd
                print(f"[Audio] Loaded sample: {matched} ← {fname}")
            except Exception as e:
                print(f"[Audio] Could not load {fname}: {e}")

    def _presynthesize_all(self):
        for iid in SYNTH:
            if iid not in self.samples:
                s = self._synthesize(iid)
                if s:
                    self.synth_cache[iid] = s

    # ── SYNTHESIS ENGINE ─────────────────────────────────────────
    def _synthesize(self, inst_id, pitch_st=0, reverb=None, vol=1.0):
        cfg = SYNTH.get(inst_id)
        if not cfg:
            # generic sine
            cfg = {"layers":[{"freq":220,"type":"sine","amp":1.0,"decay":0.3,"pitch_drop":0}],
                   "noise":{"amp":0,"decay":0},"click":False}

        max_decay = max(l["decay"] for l in cfg["layers"])
        n = int(SR * (max_decay + 0.05))
        t = np.linspace(0, max_decay + 0.05, n, endpoint=False)
        out = np.zeros(n)

        pf = 2 ** (pitch_st / 12)

        for layer in cfg["layers"]:
            freq  = layer["freq"] * pf
            decay = layer["decay"]
            amp   = layer["amp"]
            ln    = int(SR * decay)
            lt    = t[:ln]

            wave = _waveform(layer["type"], freq, lt)

            if layer.get("pitch_drop", 0) > 0:
                drop = layer["pitch_drop"]
                env_pitch = np.exp(-lt * drop / decay)
                wave += np.sin(2 * np.pi * freq * env_pitch * lt) * 0.4

            amp_env = np.exp(-lt * 5 / decay)
            out[:ln] += wave * amp_env * amp

        # Noise layer
        nc = cfg.get("noise", {})
        if nc.get("amp", 0) > 0:
            nd = nc["decay"]
            nn = int(SR * nd)
            noise = np.random.uniform(-1, 1, nn)
            noise_env = np.exp(-np.arange(nn) / (nn * 0.3))
            out[:nn] += noise * noise_env * nc["amp"]

        # Click transient
        if cfg.get("click"):
            ck = int(SR * 0.003)
            click = np.random.uniform(-1, 1, ck) * np.linspace(1, 0, ck)
            out[:ck] += click * 0.5

        # Normalize
        mx = np.max(np.abs(out))
        if mx > 0: out /= mx

        # Reverb
        rv = reverb if reverb is not None else self.effects["reverb"]
        if rv > 0.05:
            ir = _make_reverb_ir(0.8)
            wet = np.convolve(out, ir[:1024], mode="full")[:n]
            wet /= (np.max(np.abs(wet)) + 1e-9)
            out = out * (1 - rv * 0.6) + wet * rv * 0.6

        out *= vol * 0.8
        out = np.clip(out, -1, 1)
        i16 = (out * 32767).astype(np.int16)
        stereo = np.column_stack([i16, i16])

        if PYGAME_OK:
            return pygame.sndarray.make_sound(stereo)
        return None

    def _get_bol_sound(self, inst_id, bol=None):
        skey = f"{inst_id}:{bol}" if bol else inst_id
        if skey in self.samples:
            return self.samples[skey], skey
        if self._bank is not None and PYGAME_OK:
            try:
                name_map = {"melody": "bansuri", "chords": "harmonium"}
                mname = name_map.get(inst_id, inst_id)
                dur = 1.45 if mname == "tanpura" else None
                arr = self._bank.play(mname, stroke=bol, dur=dur)
                i16 = np.clip(arr * 32767.0, -32767, 32767).astype(np.int16)
                stereo = np.ascontiguousarray(np.column_stack([i16, i16]))
                snd = pygame.sndarray.make_sound(stereo)
                self.samples[skey] = snd
                return snd, skey
            except Exception:
                pass
        return self.samples.get(inst_id), inst_id

    # ── PLAY ─────────────────────────────────────────────────────
    def play_sound(self, inst_id, vol=70, reverb_pct=20, pitch_st=0, delay_pct=None, bol=None):
        if not PYGAME_OK: return
        if isinstance(bol, (list, tuple)):
            scale = 1.0 / (len(bol) ** 0.35) if len(bol) > 1 else 1.0
            for b_item in bol:
                if b_item:
                    self.play_sound(inst_id, vol=int(vol * scale), reverb_pct=reverb_pct,
                                    pitch_st=pitch_st, delay_pct=delay_pct, bol=b_item)
            return
        rv = reverb_pct / 100.0
        dl = (delay_pct / 100.0) if delay_pct is not None else self.effects.get("delay", 0.0)
        self.effects["reverb"] = rv

        snd, skey = self._get_bol_sound(inst_id, bol=bol)
        if snd is not None and (abs(pitch_st) > 0.05 or rv > 0.05 or dl > 0.05):
            snd = self._processed_sample(skey, snd, pitch_st, rv, dl)
        if snd is None:
            if abs(pitch_st) > 0 or rv > 0.3:
                key = ("synth", inst_id, round(float(pitch_st), 1), round(rv, 1))
                snd = self._pitch_cache.get(key)
                if snd is None:
                    snd = self._synthesize(inst_id, pitch_st=pitch_st,
                                           reverb=rv, vol=1.0)
                    self._pitch_cache[key] = snd
            else:
                snd = self.synth_cache.get(inst_id)

        if snd:
            snd.set_volume(min(1.0, vol / 100))
            snd.play()

    def _processed_sample(self, inst_id, snd, pitch_st, rv=0.0, dl=0.0):
        """Sample ਦੀ pitch + reverb + delay — cache ਨਾਲ, ਹਰ step ਤੇ ਦੁਬਾਰਾ ਨਹੀਂ."""
        key = ("proc", inst_id, round(float(pitch_st), 1), round(float(rv), 1), round(float(dl), 1))
        if key in self._pitch_cache:
            return self._pitch_cache[key]
        try:
            arr = pygame.sndarray.array(snd).astype(np.float32) / 32768.0
            if arr.ndim > 1:
                mono = arr.mean(axis=1)
            else:
                mono = arr
            fresh = self._model_note(inst_id, pitch_st) if abs(pitch_st) > 0.05 else None
            if fresh is not None:
                mono = fresh
            elif abs(pitch_st) > 0.05 and inst_id not in ("kick", "snare", "hihat", "clap"):
                ratio = 2.0 ** (float(pitch_st) / 12.0)
                idx = np.arange(0, len(mono) - 1, ratio, dtype=np.float32)
                mono = np.interp(idx, np.arange(len(mono), dtype=np.float32), mono).astype(np.float32)
            out_l = mono.copy()
            out_r = mono.copy()
            if dl > 0.05:
                d_samp = int(SR * 0.18)
                pad_l = np.zeros(len(out_l) + d_samp, dtype=np.float32)
                pad_r = np.zeros(len(out_r) + d_samp, dtype=np.float32)
                pad_l[:len(out_l)] += out_l
                pad_r[:len(out_r)] += out_r
                pad_l[d_samp:] += out_l * (dl * 0.45)
                pad_r[d_samp:] += out_r * (dl * 0.35)
                out_l, out_r = pad_l, pad_r
            if rv > 0.05:
                ir = _make_reverb_ir(0.6).astype(np.float32)
                wet = np.convolve(out_l, ir[:1024], mode="full")[:len(out_l)]
                mx_w = float(np.max(np.abs(wet))) + 1e-9
                wet = wet / mx_w * float(np.max(np.abs(out_l)) + 1e-9)
                out_l = out_l * (1.0 - rv * 0.4) + wet * (rv * 0.45)
                out_r = out_r * (1.0 - rv * 0.4) + np.roll(wet, 130) * (rv * 0.45)
            stereo = np.column_stack([
                np.clip(out_l * 32767.0, -32767, 32767).astype(np.int16),
                np.clip(out_r * 32767.0, -32767, 32767).astype(np.int16)
            ])
            new = pygame.sndarray.make_sound(np.ascontiguousarray(stereo))
            if len(self._pitch_cache) > 600:
                for k in list(self._pitch_cache)[:150]:
                    self._pitch_cache.pop(k, None)
            self._pitch_cache[key] = new
            return new
        except Exception as e:
            print(f"[Audio] fx: {e}")
            return snd

    def _model_note(self, skey, pitch_st):
        """2026-11-26: a model instrument's note made again at its pitch (same length and timbre) instead of
        stretching the Sa recording. Sounds you put in sounds/ yourself are still stretched."""
        if self._bank is None:
            return None
        inst, _, bol = skey.partition(":")
        made_by_model = bool(bol) or os.path.exists(os.path.join(self.sounds_dir, f".{inst}.amrit_model"))
        if not made_by_model:
            return None
        try:
            from instrument_engine import note_at
            y = note_at(self._bank, inst, float(pitch_st), bol=bol or None)
            return None if y is None else np.asarray(y, np.float32)
        except Exception as e:
            print(f"[Audio] note_at {skey}: {e}")
            return None

    def _pitched_sample(self, inst_id, snd, pitch_st):
        return self._processed_sample(inst_id, snd, pitch_st, 0.0, 0.0)

    # ── LOAD SAMPLE ──────────────────────────────────────────────
    def load_sample(self, inst_id, filepath):
        if not PYGAME_OK: return False
        try:
            snd = pygame.mixer.Sound(filepath)
            self.samples[inst_id] = snd
            print(f"[Audio] Loaded: {inst_id} ← {os.path.basename(filepath)}")
            return True
        except Exception as e:
            print(f"[Audio] Load failed: {e}")
            return False

    def set_effect(self, name, value):
        if name == "pitch":
            self.effects["pitch"] = int(value)
        else:
            self.effects[name] = value / 100.0

    # ── RECORDING ────────────────────────────────────────────────
    def start_recording(self, filepath):
        if not MIC_OK: return False
        self._rec_path = filepath
        self._rec_frames = []
        self._recording = True
        threading.Thread(target=self._rec_thread, daemon=True).start()
        return True

    def _rec_thread(self):
        if SD_OK:
            try:
                with sd.InputStream(samplerate=SR, channels=1,
                                    dtype="int16", blocksize=1024) as st:
                    while self._recording:
                        data, _ = st.read(1024)
                        self._rec_frames.append(data.tobytes())
                self._save_wav()
                return
            except Exception as e:
                print(f"[Audio] sounddevice recording error: {e}")
                if not PYAUDIO_OK: return
        try:
            pa = pyaudio.PyAudio()
            st = pa.open(format=pyaudio.paInt16, channels=1,
                         rate=SR, input=True, frames_per_buffer=1024)
            while self._recording:
                self._rec_frames.append(st.read(1024, exception_on_overflow=False))
            st.stop_stream(); st.close(); pa.terminate()
            self._save_wav()
        except Exception as e:
            print(f"[Audio] Recording error: {e}")

    def stop_recording(self):
        self._recording = False

    def _save_wav(self):
        if not self._rec_frames or not self._rec_path: return
        with wave.open(self._rec_path, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
            wf.writeframes(b"".join(self._rec_frames))
        print(f"[Audio] Saved: {self._rec_path}")

    def export(self, filepath):
        if self._rec_frames:
            self._rec_path = filepath
            self._save_wav()

    # ── CLONE — 16-SEC ANALYSIS + 3 VARIATIONS ──────────────────
    def analyze_and_clone(self, duration=16, progress_cb=None):
        """
        Listen for `duration` seconds (default 16).
        Returns: { bpm, active_instruments, patterns, variations:[pat1,pat2,pat3] }
        """
        if not MIC_OK:
            return None
        if SD_OK:
            try:
                chunk = 2048
                total = int(SR / chunk * duration)
                frames = []
                with sd.InputStream(samplerate=SR, channels=1,
                                    dtype="float32", blocksize=chunk) as st:
                    for i in range(total):
                        data, _ = st.read(chunk)
                        frames.append(data[:, 0].copy())
                        if progress_cb:
                            progress_cb(int(i / total * 90))
                if progress_cb: progress_cb(95)
                result = self._deep_analyze(np.concatenate(frames), duration)
                if progress_cb: progress_cb(100)
                return result
            except Exception as e:
                print(f"[Audio] sounddevice clone error: {e}")
                if not PYAUDIO_OK: return None
        try:
            pa = pyaudio.PyAudio()
            chunk = 2048
            total = int(SR / chunk * duration)
            frames = []
            st = pa.open(format=pyaudio.paFloat32, channels=1,
                         rate=SR, input=True, frames_per_buffer=chunk)
            for i in range(total):
                data = st.read(chunk, exception_on_overflow=False)
                frames.append(np.frombuffer(data, dtype=np.float32))
                if progress_cb:
                    progress_cb(int(i / total * 90))
            st.stop_stream(); st.close(); pa.terminate()
            if progress_cb: progress_cb(95)

            audio = np.concatenate(frames)
            result = self._deep_analyze(audio, duration)
            if progress_cb: progress_cb(100)
            return result
        except Exception as e:
            print(f"[Audio] Clone error: {e}")
            return None

    def _deep_analyze(self, audio, duration):
        import numpy as np
        n = len(audio)

        # ── BPM via autocorrelation ──────────────────────────────
        frame = 512; hop = 256
        energies = np.array([
            np.sum(audio[i:i+frame]**2)
            for i in range(0, n-frame, hop)
        ])
        # Autocorrelation of energy envelope
        e_norm = energies - energies.mean()
        ac = np.correlate(e_norm, e_norm, mode="full")
        ac = ac[len(ac)//2:]
        # Search BPM range 60–200 → lag range
        min_lag = int(60 / 200 * SR / hop)
        max_lag = int(60 / 60  * SR / hop)
        min_lag = max(1, min_lag)
        max_lag = min(len(ac)-1, max_lag)
        best_lag = np.argmax(ac[min_lag:max_lag]) + min_lag
        est_bpm = int(60 / (best_lag * hop / SR))
        est_bpm = max(60, min(200, est_bpm))

        # ── Onset detection for 32-step pattern ─────────────────
        step_samples = int(SR * 60 / est_bpm / 4)  # 16th-note step (4 steps per beat)
        num_steps = 32
        onset_energy = []
        for s in range(num_steps):
            start = s * step_samples
            end   = start + step_samples
            if end > n:
                onset_energy.append(0.0)
            else:
                chunk = audio[start:end]
                # High-frequency energy = transient = onset
                diff = np.diff(chunk)
                onset_energy.append(float(np.sum(diff**2)))

        onset_arr = np.array(onset_energy)
        thresh = np.mean(onset_arr) + 0.4 * np.std(onset_arr)

        # ── Frequency bands ──────────────────────────────────────
        seg = min(n, SR * 4)
        fft = np.abs(np.fft.rfft(audio[:seg]))
        freqs = np.fft.rfftfreq(seg, 1/SR)

        def band(lo, hi):
            m = (freqs >= lo) & (freqs < hi)
            return float(np.mean(fft[m])) if m.any() else 0.0

        sub  = band(20, 80)
        bass = band(80, 250)
        lmid = band(250, 600)
        mid  = band(600, 2000)
        himid= band(2000, 6000)
        hi   = band(6000, 16000)
        total = sub+bass+lmid+mid+himid+hi + 1e-9

        # ── Activate instruments ─────────────────────────────────
        active = []
        if (sub+bass)/total > 0.10:  active.append("kick")
        if (sub+bass)/total > 0.15:  active.append("bass")
        if lmid/total > 0.08:        active.append("dhol")
        if mid/total > 0.08:         active.append("snare")
        if (lmid+mid)/total > 0.10:  active.append("tabla")
        if (himid+hi)/total > 0.08:  active.append("hihat")
        if mid/total > 0.14:         active.append("clap")
        if (lmid+mid)/total > 0.12:  active.append("chords")
        if himid/total > 0.05:       active.append("melody")
        if sub/total > 0.05:         active.append("tanpura")
        if not active:               active = ["kick","snare","hihat"]

        # ── Build 32-step patterns per instrument ────────────────
        patterns = {}
        for iid in active:
            pat = []
            for s in range(32):
                e = onset_energy[s] if s < len(onset_energy) else 0
                if iid in ("kick","bass","dhol_bass"):
                    hit = 1 if (s % 8 == 0) or e > thresh * 1.2 else 0
                elif iid in ("snare","clap"):
                    hit = 1 if (s % 8 == 4) or e > thresh * 1.3 else 0
                elif iid in ("hihat",):
                    hit = 1 if (s % 2 == 0) or e > thresh * 0.9 else 0
                else:
                    hit = 1 if e > thresh else 0
                pat.append(int(hit))
            pat[0] = 1
            patterns[iid] = pat

        # ── 3 Variations ─────────────────────────────────────────
        variations = []
        for v in range(3):
            var = {}
            for iid, pat in patterns.items():
                if v == 0:
                    # Variation A: shift everything right by 2 steps
                    var[iid] = pat[-2:] + pat[:-2]
                elif v == 1:
                    # Variation B: double-time hi elements
                    vp = pat[:]
                    if iid in ("hihat","melody"):
                        vp = [1 if (i%2==0 and pat[i//2 if i<32 else 31]) else 0 for i in range(32)]
                    var[iid] = vp
                else:
                    # Variation C: sparse — keep only strong beats
                    import random
                    var[iid] = [1 if (b and random.random()>0.4) else 0 for b in pat]
                    var[iid][0] = 1
            variations.append(var)

        return {
            "bpm":               est_bpm,
            "active_instruments":active,
            "patterns":          patterns,
            "variations":        variations,
            "bands": {
                "sub":round(sub/total,3), "bass":round(bass/total,3),
                "lmid":round(lmid/total,3),"mid":round(mid/total,3),
                "himid":round(himid/total,3),"hi":round(hi/total,3)
            }
        }
