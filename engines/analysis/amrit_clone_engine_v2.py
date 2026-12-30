"""
amrit_clone_engine_v2.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਅਮ੍ਰਿਤ ਸਟੂਡੀਓ — ਪੂਰਾ Clone + Stem System

ਕੀ ਕਰਦਾ ਹੈ:
1. ਗਾਣੇ ਵਿੱਚੋਂ ਹਰ layer ਵੱਖ  (Demucs v4 + Spleeter)
2. ਹਰ stem: ਤੇਜ਼/ਹੌਲੀ, pitch, reverb, solo, mute, save
3. ਆਵਾਜ਼ clone  (vocal timbre fingerprint)
4. Instrument + voice database  (ਸਾਡਾ ਆਪਣਾ)
5. ਹਰ stem ਤੋਂ 32-step pattern
6. VoiceLab-style vocal processing

INSTALL:
    pip install demucs librosa soundfile numpy scipy
    pip install spleeter          (optional fallback)
    pip install resemblyzer       (voice clone)
    pip install pyworld           (voice timbre)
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

import os, json, time, shutil, threading, hashlib
import numpy as np

# ── Optional imports with graceful fallback ──────────────────

try:
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    DEMUCS_OK = True
except ImportError:
    DEMUCS_OK = False

try:
    import librosa
    import soundfile as sf
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

try:
    from resemblyzer import VoiceEncoder, preprocess_wav
    RESEMBLYZER_OK = True
except ImportError:
    RESEMBLYZER_OK = False

try:
    import pyworld as pw
    PYWORLD_OK = True
except ImportError:
    PYWORLD_OK = False

try:
    import instrument_tagger as itag
    TAGGER_OK = True
except ImportError:
    TAGGER_OK = False

SR = 44100


# ═══════════════════════════════════════════════════════════════
# STEM — ਇੱਕ ਵੱਖ ਕੀਤੀ layer
# ═══════════════════════════════════════════════════════════════

class Stem:
    """
    ਇੱਕ audio stem (vocals / drums / bass / other / etc.)
    ਸਭ technical operations ਇੱਥੇ ਹਨ।
    """

    def __init__(self, name, audio, sr=SR, source_file=None):
        self.name        = name
        self.audio       = audio.copy()
        self._working    = audio.copy()
        self.sr          = sr
        self.source_file = source_file

        self.volume      = 1.0
        self.pitch_st    = 0
        self.speed_mult  = 1.0
        self.reverb      = 0.0
        self.solo        = False
        self.muted       = False

        self._analysis   = None
        self.tag_info    = None   # filled by identify() — real evidence, never a guess

    def identify(self, force=False):
        """
        Run instrument_tagger on this stem's audio. vocals/bass keep their
        trusted Demucs label with no extra tagging needed. "drums" is also
        a trusted Demucs label, but on Punjabi/kirtan material it's where
        tabla/dhol/dholki actually live and Demucs has no idea which — so
        it still gets tagged for evidence (surfaced in the UI), without
        the stem's name itself changing (a "drums" stem is usually more
        than one instrument mixed; re-labeling the whole thing from one
        confident hit would repeat the mislabeling this exists to avoid).
        Returns the honest tag record — never invents a name with no
        evidence behind it.
        """
        if self.name in ("vocals", "bass"):
            self.tag_info = {"identified": self.name, "identified_confidence": None,
                              "family_candidates": [], "method": "demucs_class"}
            return self.tag_info
        if self.name == "drums" and TAGGER_OK and itag.is_available():
            try:
                evidence = itag.tag_stem(self.audio, self.sr)
            except Exception as e:
                evidence = {"method": "error", "error": str(e)}
            evidence["demucs_class"] = "drums"
            self.tag_info = evidence
            return self.tag_info
        if self.tag_info is not None and not force:
            return self.tag_info
        if not TAGGER_OK or not itag.is_available():
            self.tag_info = {"identified": None, "family_candidates": [],
                              "method": "unavailable"}
            return self.tag_info
        try:
            self.tag_info = itag.tag_stem(self.audio, self.sr)
        except Exception as e:
            self.tag_info = {"identified": None, "family_candidates": [],
                              "method": "error", "error": str(e)}
        return self.tag_info

    @property
    def processed(self):
        """Return audio with all current settings applied."""
        y = self._working.copy()
        if self.muted:
            return np.zeros_like(y)

        if self.pitch_st != 0 and LIBROSA_OK:
            try:
                y = librosa.effects.pitch_shift(y, sr=self.sr, n_steps=self.pitch_st)
            except Exception:
                pass

        if abs(self.speed_mult - 1.0) > 0.01 and LIBROSA_OK:
            try:
                y = librosa.effects.time_stretch(y, rate=self.speed_mult)
            except Exception:
                pass

        y = y * self.volume

        if self.reverb > 0.05 and LIBROSA_OK:
            try:
                ir_len = int(self.sr * 0.8)
                ir = np.random.randn(ir_len) * np.exp(-3 * np.arange(ir_len) / ir_len)
                ir /= (np.max(np.abs(ir)) + 1e-9)
                wet = np.convolve(y, ir[:800], mode="full")[:len(y)]
                wet /= (np.max(np.abs(wet)) + 1e-9)
                y = y * (1 - self.reverb * 0.7) + wet * self.reverb * 0.7
            except Exception:
                pass

        return np.clip(y, -1.0, 1.0).astype(np.float32)

    def set_volume(self, v):    self.volume     = float(np.clip(v, 0.0, 2.0))
    def set_pitch(self, st):    self.pitch_st   = int(np.clip(st, -12, 12))
    def set_speed(self, mult):  self.speed_mult = float(np.clip(mult, 0.25, 3.0))
    def set_reverb(self, v):    self.reverb     = float(np.clip(v, 0.0, 1.0))
    def toggle_mute(self):      self.muted      = not self.muted
    def toggle_solo(self):      self.solo       = not self.solo

    def reset(self):
        self._working   = self.audio.copy()
        self.volume     = 1.0
        self.pitch_st   = 0
        self.speed_mult = 1.0
        self.reverb     = 0.0
        self.solo       = False
        self.muted      = False

    def save(self, output_path):
        if not LIBROSA_OK:
            return False
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        sf.write(output_path, self.processed, self.sr)
        return output_path

    def save_original(self, output_path):
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        sf.write(output_path, self.audio, self.sr)
        return output_path

    def analyze(self, force=False):
        if self._analysis and not force:
            return self._analysis
        if not LIBROSA_OK:
            return {}

        y = self.audio
        result = {"name": self.name, "duration": len(y) / self.sr}

        try:
            rms = float(np.sqrt(np.mean(y ** 2)))
            result["rms_db"] = round(20 * np.log10(rms + 1e-9), 1)

            tempo, _ = librosa.beat.beat_track(y=y, sr=self.sr)
            result["bpm"] = round(float(np.atleast_1d(tempo)[0]), 1)

            result["centroid_hz"] = round(
                float(np.mean(librosa.feature.spectral_centroid(y=y, sr=self.sr))), 1)

            if self.name in ("vocals", "bass", "melody", "other", "sitar", "tanpura"):
                f0, vf, _ = librosa.pyin(y,
                    fmin=librosa.note_to_hz("C2"),
                    fmax=librosa.note_to_hz("C7"), sr=self.sr)
                voiced = f0[vf] if vf is not None else np.array([])
                if len(voiced) > 0:
                    med = float(np.nanmedian(voiced))
                    result["median_pitch_hz"] = round(med, 2)
                    result["median_note"] = librosa.midi_to_note(
                        int(round(librosa.hz_to_midi(med))))

            chroma = librosa.feature.chroma_cqt(y=y, sr=self.sr)
            chroma_mean = np.mean(chroma, axis=1)
            top3 = np.argsort(chroma_mean)[-3:][::-1]
            note_names = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
            result["dominant_notes"] = [note_names[i] for i in top3]

        except Exception as e:
            result["error"] = str(e)

        self._analysis = result
        return result

    def get_pattern_32(self, bpm=None):
        if not LIBROSA_OK:
            return [0] * 32
        y = self.audio
        if bpm is None:
            tempo, _ = librosa.beat.beat_track(y=y, sr=self.sr)
            bpm = float(np.atleast_1d(tempo)[0])
        step = int(self.sr * 60 / bpm / 8)
        energies = []
        for i in range(32):
            s, e = i * step, (i + 1) * step
            chunk = y[s:e] if e <= len(y) else np.zeros(step)
            energies.append(float(np.sum(chunk ** 2)))
        arr = np.array(energies)
        th  = np.mean(arr) + 0.4 * np.std(arr)
        pat = [1 if e > th else 0 for e in arr]
        if pat:
            pat[0] = 1
        return pat

    def __repr__(self):
        return (f"Stem({self.name} | {len(self.audio)/self.sr:.1f}s | "
                f"vol:{self.volume:.1f} pitch:{self.pitch_st:+d} "
                f"speed:{self.speed_mult:.2f}x {'MUTED' if self.muted else ''})")


# ═══════════════════════════════════════════════════════════════
# SEPARATION ENGINE — Demucs v4 + Spleeter fallback
# ═══════════════════════════════════════════════════════════════

class SeparationEngine:
    """
    Demucs v4 → best quality.
    Spleeter  → faster fallback.
    HPSS      → offline fallback (no AI needed).
    """

    @staticmethod
    def separate_demucs(audio_path, model_name="htdemucs", progress_cb=None):
        if not DEMUCS_OK:
            print("[Sep] pip install demucs torch")
            return SeparationEngine.separate_hpss(audio_path)
        if not LIBROSA_OK:
            return {"error": "pip install librosa soundfile"}

        if progress_cb: progress_cb(5)
        audio, sr = librosa.load(audio_path, sr=44100, mono=False)
        if audio.ndim == 1:
            audio = np.stack([audio, audio])

        wav = torch.tensor(audio, dtype=torch.float32)
        ref = wav.mean(0)
        mu, sd = ref.mean(), ref.std() + 1e-8
        if progress_cb: progress_cb(15)

        model = get_model(model_name)
        model.eval()
        if progress_cb: progress_cb(25)

        with torch.no_grad():
            sources = apply_model(model, ((wav - mu) / sd)[None],
                                  device="cpu", split=True, overlap=0.25,
                                  progress=False, num_workers=0)[0]
        sources = sources * sd + mu
        if progress_cb: progress_cb(85)

        stems = {}
        for idx, name in enumerate(model.sources):
            stem_wav = sources[idx].mean(dim=0).numpy()
            stems[name] = stem_wav.astype(np.float32)

        if progress_cb: progress_cb(100)
        return stems

    @staticmethod
    def separate_spleeter(audio_path, stems_n=4, progress_cb=None):
        try:
            from spleeter.separator import Separator
            if progress_cb: progress_cb(10)
            sep = Separator(f"spleeter:{stems_n}stems")
            out_dir = "/tmp/amrit_spleeter"
            sep.separate_to_file(audio_path, out_dir)
            if progress_cb: progress_cb(80)

            base = os.path.splitext(os.path.basename(audio_path))[0]
            result = {}
            stem_names = {
                2: ["vocals", "accompaniment"],
                4: ["vocals", "drums", "bass", "other"],
                5: ["vocals", "drums", "bass", "piano", "other"],
            }
            for sn in stem_names.get(stems_n, []):
                p = os.path.join(out_dir, base, f"{sn}.wav")
                if os.path.exists(p) and LIBROSA_OK:
                    y, _ = librosa.load(p, sr=SR, mono=True)
                    result[sn] = y
            if progress_cb: progress_cb(100)
            return result
        except ImportError:
            return SeparationEngine.separate_hpss(audio_path, progress_cb)
        except Exception as e:
            print(f"[Spleeter] {e}")
            return SeparationEngine.separate_hpss(audio_path, progress_cb)

    @staticmethod
    def separate_hpss(audio_path, progress_cb=None):
        if not LIBROSA_OK:
            return {"error": "pip install librosa"}
        if progress_cb: progress_cb(10)
        y, _ = librosa.load(audio_path, sr=SR, mono=True)
        harmonic, percussive = librosa.effects.hpss(y, margin=3.0)
        if progress_cb: progress_cb(60)

        def band(src, lo, hi):
            S = np.fft.rfft(src)
            f = np.fft.rfftfreq(len(src), 1 / SR)
            S[(f < lo) | (f >= hi)] = 0
            return np.fft.irfft(S, n=len(src)).astype(np.float32)

        kick_bass = band(percussive, 20, 300)
        snare_hh  = band(percussive, 300, 20000)
        bass      = band(harmonic, 20, 250)
        melody    = band(harmonic, 250, 5000)
        highs     = band(harmonic, 5000, 22000)

        if progress_cb: progress_cb(100)
        return {
            "vocals/melody": melody + highs,
            "drums/kick":    kick_bass,
            "drums/snare":   snare_hh,
            "bass":          bass,
            "harmonic":      harmonic,
            "percussive":    percussive,
            "full":          y,
        }

    @staticmethod
    def separate_auto(audio_path, prefer="demucs", progress_cb=None):
        if prefer == "demucs" and DEMUCS_OK:
            return SeparationEngine.separate_demucs(audio_path, progress_cb=progress_cb)
        try:
            from spleeter.separator import Separator
            return SeparationEngine.separate_spleeter(audio_path, progress_cb=progress_cb)
        except ImportError:
            pass
        return SeparationEngine.separate_hpss(audio_path, progress_cb)


# ═══════════════════════════════════════════════════════════════
# VOICE CLONE ENGINE
# ═══════════════════════════════════════════════════════════════

class VoiceCloneEngine:

    def __init__(self):
        self.encoder = None
        self._load_encoder()

    def _load_encoder(self):
        if RESEMBLYZER_OK:
            try:
                self.encoder = VoiceEncoder()
            except Exception as e:
                print(f"[VoiceClone] encoder error: {e}")

    def extract_fingerprint(self, vocal_audio, sr=SR):
        if not RESEMBLYZER_OK:
            return self._basic_fingerprint(vocal_audio, sr)
        try:
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                sf.write(f.name, vocal_audio, sr)
                tmp = f.name
            wav = preprocess_wav(tmp)
            embed = self.encoder.embed_utterance(wav)
            os.unlink(tmp)
            return {
                "embedding":   embed.tolist(),
                "method":      "resemblyzer",
                "dim":         len(embed),
                "fingerprint": hashlib.md5(embed.tobytes()).hexdigest()[:12],
            }
        except Exception:
            return self._basic_fingerprint(vocal_audio, sr)

    def _basic_fingerprint(self, audio, sr):
        if not LIBROSA_OK:
            return {"error": "pip install librosa"}
        mfcc = librosa.feature.mfcc(y=audio, sr=sr, n_mfcc=40)
        mean = np.mean(mfcc, axis=1)
        return {
            "embedding":   mean.tolist(),
            "method":      "mfcc",
            "dim":         40,
            "fingerprint": hashlib.md5(mean.tobytes()).hexdigest()[:12],
        }

    def analyze_voice(self, vocal_audio, sr=SR):
        result = {}

        if LIBROSA_OK:
            try:
                f0, voiced, _ = librosa.pyin(vocal_audio, fmin=65, fmax=1000, sr=sr)
                voiced_f0 = f0[voiced] if voiced is not None else np.array([])
                if len(voiced_f0) > 0:
                    result["f0_median"]   = round(float(np.nanmedian(voiced_f0)), 2)
                    result["f0_min"]      = round(float(np.nanmin(voiced_f0)), 2)
                    result["f0_max"]      = round(float(np.nanmax(voiced_f0)), 2)
                    result["f0_range_st"] = round(
                        12 * np.log2(result["f0_max"] / result["f0_min"] + 1e-9), 1)
                    result["vibrato"]     = round(float(np.std(voiced_f0)), 2)
                    note = librosa.midi_to_note(
                        int(round(librosa.hz_to_midi(result["f0_median"]))))
                    result["median_note"] = note
            except Exception:
                pass

            try:
                centroid = float(np.mean(librosa.feature.spectral_centroid(
                    y=vocal_audio, sr=sr)))
                result["brightness_hz"] = round(centroid, 1)
                if centroid < 1500:   result["voice_type"] = "Bass/Baritone"
                elif centroid < 2500: result["voice_type"] = "Tenor/Alto"
                else:                 result["voice_type"] = "Soprano/High"
            except Exception:
                pass

        if PYWORLD_OK:
            try:
                audio_64 = vocal_audio.astype(np.float64)
                f0, sp, ap = pw.wav2world(audio_64, sr)
                result["pyworld_f0_mean"] = round(
                    float(np.mean(f0[f0 > 0])), 2) if np.any(f0 > 0) else 0
                result["spectral_envelope_dim"] = sp.shape[1]
            except Exception:
                pass

        result["fingerprint"] = self.extract_fingerprint(vocal_audio, sr)
        return result

    def change_pitch(self, vocal_audio, semitones, sr=SR):
        if PYWORLD_OK:
            try:
                y64 = vocal_audio.astype(np.float64)
                f0, sp, ap = pw.wav2world(y64, sr)
                f0_shifted = f0 * (2 ** (semitones / 12))
                out = pw.synthesize(f0_shifted, sp, ap, sr)
                return out.astype(np.float32)
            except Exception:
                pass
        if LIBROSA_OK:
            return librosa.effects.pitch_shift(vocal_audio, sr=sr, n_steps=semitones)
        return vocal_audio

    def change_speed(self, vocal_audio, factor, sr=SR):
        if PYWORLD_OK:
            try:
                y64 = vocal_audio.astype(np.float64)
                f0, sp, ap = pw.wav2world(y64, sr)
                n_frames = int(len(f0) / factor)
                idxs = np.linspace(0, len(f0) - 1, n_frames).astype(int)
                f0_s = f0[idxs]; sp_s = sp[idxs]; ap_s = ap[idxs]
                out = pw.synthesize(f0_s, sp_s, ap_s, sr)
                return out.astype(np.float32)
            except Exception:
                pass
        if LIBROSA_OK:
            return librosa.effects.time_stretch(vocal_audio, rate=factor)
        return vocal_audio

    def voice_conversion_basic(self, source_vocal, target_fingerprint, sr=SR):
        """
        NOT real voice cloning. This only pitch-shifts `source_vocal` so its
        median F0 matches the target's — a different voice singing in the
        same register, nothing more. It does not touch timbre, so it will
        not sound like the target artist. Real "make an old singer sing
        this again" needs a trained singing-voice-conversion model (RVC /
        so-vits-svc-fork — both installable, see instrument_tagger.py's
        neighbor LayerLibrary.clone_readiness() for the data-sufficiency
        gate) fed several real clean minutes of that artist's isolated
        vocals. Kept here only as a cheap register-matching preview, never
        to be reported to a user as "cloned".
        """
        if not LIBROSA_OK:
            return source_vocal
        src_f0 = None
        try:
            f0, vf, _ = librosa.pyin(source_vocal, fmin=65, fmax=1000, sr=sr)
            vf_arr = vf if vf is not None else np.zeros(len(f0), dtype=bool)
            voiced = f0[vf_arr]
            if len(voiced) > 0:
                src_f0 = float(np.nanmedian(voiced))
        except Exception:
            pass

        tgt_f0 = target_fingerprint.get("f0_median") if isinstance(
            target_fingerprint, dict) else None

        if src_f0 and tgt_f0 and src_f0 > 0:
            semitones = 12 * np.log2(tgt_f0 / src_f0)
            return self.change_pitch(source_vocal, round(semitones), sr)
        return source_vocal


# ═══════════════════════════════════════════════════════════════
# INSTRUMENT + VOICE DATABASE
# ═══════════════════════════════════════════════════════════════

class AmritDatabase:

    def __init__(self, db_dir="amrit_database"):
        self.db_dir       = db_dir
        self.stems_dir    = os.path.join(db_dir, "stems")
        self.voices_dir   = os.path.join(db_dir, "voices")
        self.patterns_dir = os.path.join(db_dir, "patterns")
        self.index_path   = os.path.join(db_dir, "index.json")

        for d in [self.stems_dir, self.voices_dir, self.patterns_dir]:
            os.makedirs(d, exist_ok=True)

        self._index = self._load_index()

    def _load_index(self):
        if os.path.exists(self.index_path):
            with open(self.index_path) as f:
                return json.load(f)
        return {"stems": [], "voices": [], "patterns": [],
                "stats": {"total_stems": 0, "total_voices": 0, "total_patterns": 0}}

    def _save_index(self):
        with open(self.index_path, "w") as f:
            json.dump(self._index, f, indent=2, ensure_ascii=False)

    def save_stem(self, stem: Stem, tags=None, source_song=None):
        uid  = f"{stem.name}_{int(time.time()*1000)}"
        wav  = os.path.join(self.stems_dir, f"{uid}.wav")
        meta = os.path.join(self.stems_dir, f"{uid}.json")

        sf.write(wav, stem.audio, stem.sr)
        analysis = stem.analyze()
        record = {
            "uid":         uid,
            "name":        stem.name,
            "source_song": source_song or stem.source_file or "",
            "wav_path":    wav,
            "duration":    len(stem.audio) / stem.sr,
            "tags":        tags or [],
            "analysis":    analysis,
            "saved_at":    time.strftime("%Y-%m-%d %H:%M"),
        }
        with open(meta, "w") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        self._index["stems"].append(record)
        self._index["stats"]["total_stems"] += 1
        self._save_index()
        return uid

    def save_voice(self, voice_data: dict, name, tags=None):
        uid  = f"voice_{name}_{int(time.time()*1000)}"
        meta = os.path.join(self.voices_dir, f"{uid}.json")
        record = {
            "uid":      uid,
            "name":     name,
            "tags":     tags or [],
            "voice":    voice_data,
            "saved_at": time.strftime("%Y-%m-%d %H:%M"),
        }
        if "audio" in voice_data:
            wav = os.path.join(self.voices_dir, f"{uid}.wav")
            sf.write(wav, voice_data["audio"], voice_data.get("sr", SR))
            record["wav_path"] = wav
            del record["voice"]["audio"]

        with open(meta, "w") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        self._index["voices"].append(record)
        self._index["stats"]["total_voices"] += 1
        self._save_index()
        return uid

    def save_pattern(self, pattern: list, name, bpm, taal="", raag="", tags=None):
        uid  = f"pat_{name}_{int(time.time()*1000)}"
        meta = os.path.join(self.patterns_dir, f"{uid}.json")
        record = {
            "uid":      uid,
            "name":     name,
            "pattern":  pattern,
            "bpm":      bpm,
            "taal":     taal,
            "raag":     raag,
            "tags":     tags or [],
            "saved_at": time.strftime("%Y-%m-%d %H:%M"),
        }
        with open(meta, "w") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        self._index["patterns"].append(record)
        self._index["stats"]["total_patterns"] += 1
        self._save_index()
        return uid

    def search(self, query="", category="stems"):
        q = query.lower()
        items = self._index.get(category, [])
        if not q:
            return items
        return [i for i in items if
                q in i.get("name", "").lower() or
                q in " ".join(i.get("tags", [])).lower() or
                q in i.get("taal", "").lower() or
                q in i.get("raag", "").lower()]

    def stats(self):      return self._index["stats"]
    def list_stems(self): return self._index["stems"]
    def list_voices(self):return self._index["voices"]


# ═══════════════════════════════════════════════════════════════
# MAIN CLONE SESSION
# ═══════════════════════════════════════════════════════════════

class CloneSession:
    """
    ਇੱਕ clone session — file ਜਾਂ mic ਤੋਂ ਸ਼ੁਰੂ ਕਰੋ।

    Usage:
        sess = CloneSession("bhangra.mp3")
        sess.separate(engine="demucs", progress_cb=print)
        vocals = sess.stems["vocals"]
        vocals.set_pitch(+2)
        sess.export_mix("output.wav")
    """

    def __init__(self, source=None, sa_note="C"):
        self.source          = source
        self.sa_note         = sa_note
        self.stems           = {}
        self.voice_engine    = VoiceCloneEngine()
        self.db              = AmritDatabase()
        self._analysis       = {}
        self._voice_analysis = None
        self.engine_used     = "none"

    def separate(self, engine="auto", progress_cb=None):
        if not self.source:
            return {"error": "No source file"}

        self.engine_used = engine
        if engine == "demucs":
            raw = SeparationEngine.separate_demucs(self.source, progress_cb=progress_cb)
        elif engine == "spleeter":
            raw = SeparationEngine.separate_spleeter(self.source, progress_cb=progress_cb)
        elif engine == "hpss":
            raw = SeparationEngine.separate_hpss(self.source, progress_cb=progress_cb)
        else:
            raw = SeparationEngine.separate_auto(self.source, progress_cb=progress_cb)

        if "error" in raw:
            return raw

        self.stems = {
            name: Stem(name, audio, SR, self.source)
            for name, audio in raw.items()
        }
        tags = {name: stem.identify() for name, stem in self.stems.items()}
        return {"ok": True, "stems": list(self.stems.keys()), "instrument_tags": tags}

    def from_mic(self, duration=16, progress_cb=None):
        try:
            import sounddevice as sd
            if progress_cb: progress_cb(5)
            audio = sd.rec(int(duration * SR), samplerate=SR,
                           channels=1, dtype="float32")
            for i in range(duration):
                time.sleep(1)
                if progress_cb: progress_cb(int((i + 1) / duration * 60))
            sd.wait()
            audio = audio.flatten()

            tmp = f"/tmp/amrit_mic_{int(time.time())}.wav"
            sf.write(tmp, audio, SR)
            self.source = tmp
            self.engine_used = "hpss(mic)"
            if progress_cb: progress_cb(65)
            return self.separate(engine="hpss", progress_cb=progress_cb)
        except Exception as e:
            return {"error": str(e)}

    def analyze_voice(self):
        stem = (self.stems.get("vocals") or
                self.stems.get("vocals/melody") or
                self.stems.get("melody"))
        if not stem:
            return {"error": "No vocal stem found"}
        self._voice_analysis = self.voice_engine.analyze_voice(stem.audio)
        return self._voice_analysis

    def get_studio_patterns(self):
        patterns = {}
        bpm = 90
        drum_stem = self.stems.get("drums") or self.stems.get("drums/kick")
        if drum_stem and LIBROSA_OK:
            try:
                tempo, _ = librosa.beat.beat_track(y=drum_stem.audio, sr=SR)
                bpm = float(np.atleast_1d(tempo)[0])
            except Exception:
                pass

        for name, stem in self.stems.items():
            patterns[name] = stem.get_pattern_32(bpm)

        return {"bpm": round(bpm, 1), "patterns": patterns}

    def save_all_to_db(self, tags=None, source_name=None):
        saved = {"stems": [], "voice": None}
        src = source_name or (os.path.basename(self.source)
                              if self.source else "mic")
        for name, stem in self.stems.items():
            uid = self.db.save_stem(stem, tags=(tags or []) + [name],
                                    source_song=src)
            saved["stems"].append(uid)

        if self._voice_analysis:
            uid = self.db.save_voice(self._voice_analysis,
                                     name=src, tags=tags or [])
            saved["voice"] = uid

        return saved

    def export_mix(self, output_path, solo_stem=None):
        if not self.stems:
            return False

        if solo_stem and solo_stem in self.stems:
            mix = self.stems[solo_stem].processed
        else:
            solo_stems = [s for s in self.stems.values() if s.solo]
            if solo_stems:
                mix = sum(s.processed for s in solo_stems)
            else:
                mix = sum(s.processed for s in self.stems.values()
                          if not s.muted)

        mix = np.clip(mix / (np.max(np.abs(mix)) + 1e-9) * 0.9,
                      -1.0, 1.0).astype(np.float32)
        sf.write(output_path, mix, SR)
        return output_path

    def summary(self):
        lines = ["═" * 50, "  CLONE SESSION SUMMARY", "═" * 50]
        lines.append(f"  Source : {self.source or 'mic'}")
        lines.append(f"  Engine : {self.engine_used}")
        lines.append(f"  Stems  : {len(self.stems)}")
        for name, stem in self.stems.items():
            analysis = stem.analyze()
            dur  = analysis.get("duration", "?")
            bpm  = analysis.get("bpm", "?")
            db_v = analysis.get("rms_db", "?")
            lines.append(f"  • {name:20s} {dur:.1f}s  BPM:{bpm}  {db_v}dB")
        if self._voice_analysis:
            v = self._voice_analysis
            lines.append(f"\n  Voice: {v.get('voice_type','?')} "
                         f"F0:{v.get('f0_median','?')}Hz "
                         f"({v.get('median_note','?')})")
        db_stats = self.db.stats()
        lines.append(f"\n  Database: {db_stats['total_stems']} stems, "
                     f"{db_stats['total_voices']} voices")
        lines += ["═" * 50]
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════
# QUICK TEST
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("AMRIT CLONE ENGINE v2 — Test")
    print("=" * 40)

    if not LIBROSA_OK:
        print("pip install librosa soundfile")
    else:
        sr = 44100; dur = 3
        t  = np.linspace(0, dur, sr * dur)
        vocals = 0.4 * np.sin(2 * np.pi * 440 * t) * np.exp(-t * 0.3)
        drums  = 0.5 * np.abs(np.sin(2 * np.pi * 2 * t)) * (
            np.random.rand(len(t)) > 0.7).astype(float)
        mixed  = (vocals + drums).astype(np.float32)

        sf.write("/tmp/test_mix.wav", mixed, sr)

        print("\n1. Testing HPSS separation...")
        sess = CloneSession("/tmp/test_mix.wav")
        result = sess.separate(engine="hpss")
        print(f"   Stems: {result}")

        print("\n2. Stem controls:")
        for name, stem in sess.stems.items():
            print(f"   {stem}")

        print("\n3. Voice analysis:")
        v = sess.analyze_voice()
        if "error" not in v:
            print(f"   F0:{v.get('f0_median')} Hz | Type:{v.get('voice_type')}")
        else:
            print(f"   {v}")

        print("\n4. 32-step patterns:")
        pats = sess.get_studio_patterns()
        print(f"   BPM: {pats['bpm']}")
        for nm, pat in pats["patterns"].items():
            bar = "".join("█" if b else "·" for b in pat)
            print(f"   {nm:20s}: {bar}")

        print("\n" + sess.summary())
        print("\n✅ Clone Engine v2 ready!")
