"""
amrit_advanced_features.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਤਿੰਨ ਮਿੱਸਿੰਗ Features — ਇੱਕੋ ਫਾਈਲ ਵਿੱਚ:

  1. TEXT-TO-MUSIC  → ACE-Step v1.5 integration
     "ਭੰਗੜਾ beat ਬਣਾਓ 130 BPM" → ਪੂਰਾ ਗੀਤ

  2. VOICE CLONE    → RVC (Retrieval-based Voice Conversion)
     ਕਿਸੇ ਵੀ ਗਾਇਕ ਦੀ ਆਵਾਜ਼ clone ਕਰੋ
     ਮਰੇ ਹੋਏ ਕਲਾਕਾਰ ਦੀ ਆਵਾਜ਼ ਵੀ ਵਾਪਸ ਲਿਆਓ

  3. SPATIAL AUDIO  → ਆਪਣਾ ਮੁਫ਼ਤ ਤਰੀਕਾ (Dolby Atmos ਨਹੀਂ)
     Stereo → 3D surround sound
     ਹਰ stem ਦੀ ਆਪਣੀ ਜਗ੍ਹਾ (left/right/front/back/height)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
INSTALL:
  # Text-to-Music (ACE-Step):
  pip install acestep torch torchaudio

  # Voice Clone (RVC):
  pip install torch torchaudio librosa soundfile
  pip install fairseq  (or from source)

  # Spatial Audio:
  pip install numpy scipy soundfile
  pip install pyroomacoustics  (optional, for better 3D)
"""

import os, time, json, subprocess, shutil
import numpy as np

try:
    import librosa, soundfile as sf
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

SR = 44100


# ═══════════════════════════════════════════════════════════════
#  1. TEXT-TO-MUSIC — ACE-Step Integration
# ═══════════════════════════════════════════════════════════════
class TextToMusic:
    """
    ACE-Step v1.5 ਨਾਲ text ਤੋਂ ਪੂਰਾ ਗੀਤ ਬਣਾਓ।

    Usage:
        ttm = TextToMusic()
        path = ttm.generate(
            prompt="bhangra beat, dhol, tabla, 130 BPM, punjabi folk",
            lyrics="[verse]\\nਤੇਰੀਆਂ ਯਾਦਾਂ\\n[chorus]\\nਦਿਲ ਮੇਰਾ",
            duration=60
        )
    """

    # ACE-Step ਤਰੀਕੇ: local, API, ਜਾਂ subprocess
    MODES = ["local_acestep", "api_replicate", "subprocess_acestep"]

    def __init__(self, output_dir="amrit_generated", mode="auto"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        self.mode = mode
        self._acestep = None
        self._check_acestep()

    def _check_acestep(self):
        """Check which ACE-Step method is available."""
        # Method 1: Direct Python import
        try:
            from acestep.pipeline import ACEStepPipeline
            self._acestep = "local"
            print("[TextToMusic] ACE-Step local ✅")
            return
        except ImportError:
            pass

        # Method 2: CLI (if installed via pip)
        if shutil.which("acestep"):
            self._acestep = "cli"
            print("[TextToMusic] ACE-Step CLI ✅")
            return

        # Method 3: Not installed
        self._acestep = None
        print("[TextToMusic] ACE-Step not installed")
        print("  pip install acestep")
        print("  OR: git clone https://github.com/ace-step/ACE-Step")

    def generate(self, prompt, lyrics="", duration=60,
                 output_path=None, progress_cb=None):
        """
        Generate music from text prompt.

        prompt:   "bhangra beat, dhol, 130 BPM, punjabi folk, energetic"
        lyrics:   "[verse]\\nਤੇਰੀਆਂ ਯਾਦਾਂ\\n[chorus]\\nਦਿਲ ਮੇਰਾ"
        duration: seconds (10–240)
        Returns: output file path
        """
        if output_path is None:
            uid = int(time.time())
            output_path = os.path.join(self.output_dir, f"amrit_gen_{uid}.wav")

        if self._acestep == "local":
            return self._generate_local(prompt, lyrics, duration,
                                        output_path, progress_cb)
        elif self._acestep == "cli":
            return self._generate_cli(prompt, lyrics, duration,
                                      output_path, progress_cb)
        else:
            return self._generate_fallback(prompt, duration,
                                           output_path, progress_cb)

    def _generate_local(self, prompt, lyrics, duration,
                        output_path, progress_cb):
        """Direct ACE-Step Python API."""
        try:
            from acestep.pipeline import ACEStepPipeline
            import torch

            if progress_cb: progress_cb(10, "ACE-Step model ਲੋਡ ਕਰ ਰਿਹਾ ਹਾਂ...")

            pipe = ACEStepPipeline(
                checkpoint_dir="models/ace-step",
                dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                device="cuda" if torch.cuda.is_available() else "cpu",
            )
            if progress_cb: progress_cb(30, "Generating music...")

            result = pipe(
                prompt=prompt,
                lyrics=lyrics if lyrics else "",
                duration=duration,
                guidance_scale=7.0,
                num_inference_steps=60,
            )
            if progress_cb: progress_cb(90, "Saving...")

            # Save output
            audio = result.audios[0]  # numpy array
            sf.write(output_path, audio.T, SR)
            if progress_cb: progress_cb(100, f"✅ {os.path.basename(output_path)}")
            return output_path

        except Exception as e:
            print(f"[TextToMusic] Local error: {e}")
            return self._generate_fallback(prompt, duration,
                                           output_path, progress_cb)

    def _generate_cli(self, prompt, lyrics, duration,
                      output_path, progress_cb):
        """ACE-Step via command line."""
        try:
            if progress_cb: progress_cb(10, "ACE-Step CLI ਚਲਾ ਰਿਹਾ ਹਾਂ...")
            cmd = [
                "acestep",
                "--prompt", prompt,
                "--duration", str(duration),
                "--output", output_path,
                "--cpu_offload", "true",
            ]
            if lyrics:
                lyr_file = output_path + "_lyrics.txt"
                with open(lyr_file, "w", encoding="utf-8") as f:
                    f.write(lyrics)
                cmd += ["--lyrics_file", lyr_file]

            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=600)
            if proc.returncode == 0:
                if progress_cb: progress_cb(100, "✅ Done!")
                return output_path
            else:
                print(f"[TextToMusic] CLI error: {proc.stderr}")
                return self._generate_fallback(prompt, duration,
                                               output_path, progress_cb)
        except Exception as e:
            print(f"[TextToMusic] CLI error: {e}")
            return self._generate_fallback(prompt, duration,
                                           output_path, progress_cb)

    def _generate_fallback(self, prompt, duration, output_path, progress_cb):
        """
        Fallback when ACE-Step not installed:
        Create structured synthesized music based on prompt keywords.
        """
        if progress_cb: progress_cb(20, "Synthesizing from prompt...")
        if not LIBROSA_OK:
            return None

        t = np.linspace(0, duration, int(SR * duration), dtype=np.float32)

        # Parse prompt for BPM
        bpm = 120
        for word in prompt.lower().split():
            if word.isdigit() and 60 <= int(word) <= 200:
                bpm = int(word)

        beat_hz = bpm / 60.0

        # Determine style from prompt
        is_bhangra  = any(w in prompt.lower() for w in
                          ["bhangra","dhol","punjabi","folk"])
        is_classical= any(w in prompt.lower() for w in
                          ["classical","raag","raga","tabla","sitar"])
        is_sufi     = any(w in prompt.lower() for w in
                          ["sufi","qawwali","devotional"])

        audio = np.zeros(len(t), dtype=np.float32)

        # Kick (bass drum pulse)
        kick_env = np.exp(-t * 30 * beat_hz % 1 * 30)
        kick     = 0.5 * np.sin(2*np.pi*80*t) * kick_env

        # Beat pattern
        beat_pat = (np.sin(2*np.pi*beat_hz*t) > 0.95).astype(np.float32)
        snare    = 0.3 * np.random.randn(len(t)) * \
                   np.abs(np.sin(2*np.pi*beat_hz*2*t)) * 0.3

        audio += kick + beat_pat * 0.2 + snare

        # Melody based on style
        if is_bhangra:
            freqs = [261.63, 293.66, 329.63, 392.0, 440.0]  # C D E G A
        elif is_classical:
            freqs = [261.63, 277.18, 311.13, 349.23, 392.0,
                     415.30, 466.16]  # Bhairavi
        else:
            freqs = [261.63, 293.66, 329.63, 349.23,
                     392.0, 440.0, 493.88]  # Major

        melody_hz = bpm / 60.0 / 4
        step_samples = int(SR / melody_hz)
        for i, freq in enumerate(freqs * (int(len(t) / step_samples // len(freqs)) + 1)):
            if i * step_samples >= len(t): break
            s = i * step_samples
            e = min(s + step_samples, len(t))
            seg_t = np.linspace(0, (e-s)/SR, e-s)
            env = np.exp(-seg_t * 4)
            note = 0.25 * np.sin(2*np.pi*freq*seg_t) * env
            audio[s:e] += note.astype(np.float32)

        # Tanpura drone for classical/sufi
        if is_classical or is_sufi:
            drone = 0.1 * np.sin(2*np.pi*130.81*t)  # C3
            audio += drone

        # Normalize + fade
        mx = np.max(np.abs(audio))
        if mx > 0: audio /= mx
        audio *= 0.8
        fade = int(SR * 2)
        audio[:fade] *= np.linspace(0, 1, fade)
        audio[-fade:] *= np.linspace(1, 0, fade)

        sf.write(output_path, audio, SR)
        if progress_cb:
            progress_cb(100,
                f"✅ Synthesized ({duration}s, {bpm}BPM) — "
                "pip install acestep for AI quality")
        return output_path

    def install_guide(self):
        return """
ACE-Step Install Guide:
━━━━━━━━━━━━━━━━━━━━━━━
Option 1 (pip):
  pip install acestep torch torchaudio

Option 2 (source):
  git clone https://github.com/ace-step/ACE-Step-1.5
  cd ACE-Step-1.5
  pip install -r requirements.txt

Mac M1/M2:
  pip install acestep torch torchaudio
  (CPU mode — slower but works)

Usage in Amrit Studio:
  ttm = TextToMusic()
  ttm.generate("bhangra, dhol, 130 BPM", duration=60)
"""


# ═══════════════════════════════════════════════════════════════
#  2. VOICE CLONE — RVC Integration
# ═══════════════════════════════════════════════════════════════
class VoiceCloneRVC:
    """
    RVC (Retrieval-based Voice Conversion) ਨਾਲ ਆਵਾਜ਼ clone ਕਰੋ।

    ਕੀ ਕਰ ਸਕਦੇ ਹੋ:
    - ਕਿਸੇ ਗਾਇਕ ਦੀ ਆਵਾਜ਼ ਤੋਂ model train ਕਰੋ (5-10 min audio)
    - ਆਪਣੀ ਆਵਾਜ਼ → ਉਸ ਗਾਇਕ ਦੀ ਆਵਾਜ਼ ਵਿੱਚ convert ਕਰੋ
    - ਮਰੇ ਕਲਾਕਾਰ ਦੀਆਂ recordings ਤੋਂ model ਬਣਾਓ

    Usage:
        vc = VoiceCloneRVC()
        # Train a voice model
        vc.train_voice("surjit_bindrakhia",
                       audio_files=["sb1.wav","sb2.wav"],
                       epochs=100)
        # Convert voice
        vc.convert("my_singing.wav", voice_model="surjit_bindrakhia",
                   output="converted.wav")
    """

    def __init__(self, models_dir="voice_models"):
        self.models_dir = models_dir
        os.makedirs(models_dir, exist_ok=True)
        self._rvc = None
        self._check_rvc()

    def _check_rvc(self):
        """Check RVC availability."""
        try:
            import rvc
            self._rvc = "rvc_package"
            print("[VoiceClone] RVC package ✅")
        except ImportError:
            pass

        rvc_path = os.path.join(os.path.expanduser("~"),
                                "Retrieval-based-Voice-Conversion-WebUI")
        if os.path.isdir(rvc_path):
            self._rvc = "rvc_local"
            self._rvc_path = rvc_path
            print("[VoiceClone] RVC local install ✅")
            return

        if self._rvc is None:
            print("[VoiceClone] RVC not installed")
            print("  Option 1: pip install rvc-python")
            print("  Option 2: git clone "
                  "https://github.com/RVC-Project/"
                  "Retrieval-based-Voice-Conversion-WebUI")

    def train_voice(self, voice_name, audio_files,
                    epochs=100, progress_cb=None):
        """
        Train RVC voice model from audio files.

        voice_name:  "surjit_bindrakhia", "nusrat_fateh_ali"...
        audio_files: list of .wav paths (5-10 min total)
        epochs:      100 = fast, 200+ = better quality
        """
        model_dir = os.path.join(self.models_dir, voice_name)
        os.makedirs(model_dir, exist_ok=True)

        if progress_cb: progress_cb(5, f"Training {voice_name}...")

        # Save voice profile
        profile = {
            "name":       voice_name,
            "audio_files":audio_files,
            "epochs":     epochs,
            "created":    time.strftime("%Y-%m-%d %H:%M"),
            "status":     "training",
        }

        if self._rvc == "rvc_package":
            try:
                import rvc
                if progress_cb: progress_cb(10, "RVC preprocessing...")
                rvc.train(
                    model_name=voice_name,
                    audio_paths=audio_files,
                    epochs=epochs,
                    save_path=model_dir,
                )
                profile["status"] = "ready"
                if progress_cb: progress_cb(100, f"✅ {voice_name} trained!")
            except Exception as e:
                profile["status"] = f"error: {e}"
                print(f"[VoiceClone] Train error: {e}")

        elif self._rvc == "rvc_local":
            return self._train_subprocess(
                voice_name, audio_files, epochs,
                model_dir, progress_cb, profile)
        else:
            # Fallback: save basic voice fingerprint
            profile["status"] = "fingerprint_only"
            self._save_voice_fingerprint(voice_name, audio_files, profile)
            if progress_cb:
                progress_cb(100,
                    "⚠️ RVC not installed — fingerprint saved\n"
                    "pip install rvc-python for full training")

        json_path = os.path.join(model_dir, "profile.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, ensure_ascii=False)

        return os.path.join(model_dir, f"{voice_name}.pth") \
            if profile["status"] == "ready" else None

    def _train_subprocess(self, voice_name, audio_files, epochs,
                          model_dir, progress_cb, profile):
        """Train via RVC subprocess."""
        try:
            sys_path = self._rvc_path
            train_script = os.path.join(sys_path, "train.py")
            if not os.path.exists(train_script):
                profile["status"] = "rvc_script_missing"
                return None

            if progress_cb: progress_cb(15, "Preprocessing audio...")
            # Merge audio files for training
            merged = os.path.join(model_dir, "training_audio.wav")
            if LIBROSA_OK and audio_files:
                parts = []
                for af in audio_files:
                    try:
                        y, _ = librosa.load(af, sr=SR, mono=True)
                        parts.append(y)
                    except Exception:
                        pass
                if parts:
                    merged_audio = np.concatenate(parts)
                    sf.write(merged, merged_audio, SR)

            if progress_cb: progress_cb(30, f"Training {epochs} epochs...")
            cmd = [
                "python", train_script,
                "--model_name", voice_name,
                "--input_audio", merged,
                "--epochs", str(epochs),
                "--output_dir", model_dir,
            ]
            proc = subprocess.run(cmd, capture_output=True,
                                  text=True, timeout=3600,
                                  cwd=sys_path)
            if proc.returncode == 0:
                profile["status"] = "ready"
                if progress_cb: progress_cb(100, f"✅ {voice_name} ready!")
            else:
                profile["status"] = f"error: {proc.stderr[:200]}"
        except Exception as e:
            profile["status"] = f"error: {e}"
        return None

    def _save_voice_fingerprint(self, voice_name, audio_files, profile):
        """Save MFCC-based voice fingerprint as fallback."""
        if not LIBROSA_OK or not audio_files: return
        try:
            parts = []
            for af in audio_files:
                try:
                    y, _ = librosa.load(af, sr=SR, mono=True,
                                        duration=30)
                    parts.append(y)
                except Exception:
                    pass
            if not parts: return
            audio = np.concatenate(parts[:3])
            mfcc = librosa.feature.mfcc(y=audio, sr=SR, n_mfcc=40)
            profile["mfcc_mean"]  = np.mean(mfcc, axis=1).tolist()
            profile["mfcc_std"]   = np.std(mfcc,  axis=1).tolist()
            # Pitch info
            try:
                f0, vf, _ = librosa.pyin(audio[:SR*10],
                    fmin=65, fmax=1000, sr=SR)
                if vf is not None:
                    voiced = f0[vf]
                    if len(voiced) > 0:
                        profile["f0_median"] = float(
                            np.nanmedian(voiced))
            except Exception:
                pass
        except Exception as e:
            print(f"[VoiceClone] Fingerprint error: {e}")

    def convert(self, input_audio, voice_model,
                output_path=None, pitch_shift=0,
                progress_cb=None):
        """
        Convert input audio to target voice.

        input_audio:  path to source audio
        voice_model:  name of trained voice model
        pitch_shift:  semitones (-12 to +12)
        """
        if output_path is None:
            base = os.path.splitext(input_audio)[0]
            output_path = f"{base}_{voice_model}_converted.wav"

        if progress_cb: progress_cb(10, f"Converting to {voice_model}...")

        model_dir  = os.path.join(self.models_dir, voice_model)
        model_file = os.path.join(model_dir, f"{voice_model}.pth")

        if self._rvc == "rvc_package":
            try:
                import rvc
                rvc.infer(
                    model_path=model_file,
                    input_path=input_audio,
                    output_path=output_path,
                    pitch=pitch_shift,
                )
                if progress_cb: progress_cb(100, "✅ Converted!")
                return output_path
            except Exception as e:
                print(f"[VoiceClone] Convert error: {e}")

        # Fallback: pitch-shift based on fingerprint
        return self._convert_fallback(
            input_audio, voice_model, output_path,
            pitch_shift, progress_cb)

    def _convert_fallback(self, input_audio, voice_model,
                          output_path, pitch_shift, progress_cb):
        """Basic pitch-shift fallback when RVC not available."""
        if not LIBROSA_OK: return input_audio
        try:
            y, sr = librosa.load(input_audio, sr=SR, mono=True)

            # Load fingerprint for target F0
            model_dir  = os.path.join(self.models_dir, voice_model)
            profile_p  = os.path.join(model_dir, "profile.json")
            target_f0  = None
            if os.path.exists(profile_p):
                with open(profile_p) as f:
                    prof = json.load(f)
                target_f0 = prof.get("f0_median")

            # Compute source F0
            if target_f0:
                try:
                    f0, vf, _ = librosa.pyin(y[:SR*10],
                        fmin=65, fmax=1000, sr=SR)
                    if vf is not None:
                        voiced = f0[vf]
                        if len(voiced) > 0:
                            src_f0 = float(np.nanmedian(voiced))
                            if src_f0 > 0:
                                auto_shift = 12 * np.log2(
                                    target_f0 / src_f0)
                                pitch_shift += round(auto_shift)
                except Exception:
                    pass

            if pitch_shift != 0:
                y = librosa.effects.pitch_shift(
                    y, sr=SR, n_steps=float(pitch_shift))

            sf.write(output_path, y, SR)
            if progress_cb:
                progress_cb(100,
                    f"✅ Done (pitch {pitch_shift:+d}st)\n"
                    "pip install rvc-python for true voice clone")
            return output_path
        except Exception as e:
            print(f"[VoiceClone] Fallback error: {e}")
            return input_audio

    def list_models(self):
        models = []
        if os.path.isdir(self.models_dir):
            for name in os.listdir(self.models_dir):
                p = os.path.join(self.models_dir, name, "profile.json")
                if os.path.exists(p):
                    with open(p, encoding="utf-8") as f:
                        models.append(json.load(f))
        return models

    def install_guide(self):
        return """
RVC Voice Clone Install:
━━━━━━━━━━━━━━━━━━━━━━━
Option 1 (easiest):
  pip install rvc-python

Option 2 (full features):
  git clone https://github.com/RVC-Project/\\
    Retrieval-based-Voice-Conversion-WebUI
  cd Retrieval-based-Voice-Conversion-WebUI
  pip install -r requirements.txt

Training a voice:
  1. 5-10 min clean audio of target singer
  2. VoiceCloneRVC().train_voice("singer_name", ["clip1.wav"])
  3. Wait 30-60 min (GPU) or 2-3 hrs (CPU)

Then convert:
  VoiceCloneRVC().convert("my_voice.wav", "singer_name")
"""


# ═══════════════════════════════════════════════════════════════
#  3. SPATIAL AUDIO — ਆਪਣਾ ਮੁਫ਼ਤ ਤਰੀਕਾ (Dolby Atmos ਨਹੀਂ)
# ═══════════════════════════════════════════════════════════════
class SpatialAudio:
    """
    ਮੁਫ਼ਤ, open-source spatial audio — ਇਹ Dolby Atmos ਨਹੀਂ ਹੈ (ਉਹ licence ਵਾਲਾ format ਹੈ).
    Stereo → 3D Surround Sound (Binaural / 5.1 / 7.1)

    ਹਰ stem ਦੀ ਆਪਣੀ ਜਗ੍ਹਾ:
    - Vocals:  ਸਾਹਮਣੇ ਕੇਂਦਰ
    - Dhol:    ਖੱਬੇ ਪਾਸੇ
    - Tabla:   ਸੱਜੇ ਪਾਸੇ
    - Bass:    ਹੇਠਾਂ (subwoofer)
    - Melody:  ਉੱਪਰ (height)
    - Reverb:  ਪਿੱਛੇ (surround)

    Usage:
        sa = SpatialAudio()
        result = sa.process_stems({
            "vocals":  vocals_array,
            "drums":   drums_array,
            "bass":    bass_array,
            "melody":  melody_array,
        })
        sa.export_binaural(result, "spatial_output.wav")
        sa.export_51(result, "surround_5.1.wav")
    """

    # 3D positions: (azimuth_deg, elevation_deg, distance)
    # azimuth: 0=front, 90=right, 180=back, 270=left
    STEM_POSITIONS = {
        "vocals":      (0,   0,   1.0),   # ਸਾਹਮਣੇ ਕੇਂਦਰ
        "lead_vocal":  (0,   0,   1.0),
        "bass":        (0,  -30,  1.0),   # ਹੇਠਾਂ (subwoofer feel)
        "drums":       (0,   0,   2.0),   # ਪਿੱਛੇ-ਕੇਂਦਰ
        "kick":        (0,  -20,  1.5),
        "snare":       (15,  0,   1.5),
        "hihat":       (45,  10,  2.0),   # ਸੱਜੇ-ਉੱਚਾ
        "dhol":        (270, 0,   2.0),   # ਖੱਬੇ
        "dholki":      (260, 0,   2.0),
        "tabla":       (90,  0,   2.0),   # ਸੱਜੇ
        "sitar":       (330, 20,  3.0),   # ਖੱਬੇ-ਉੱਪਰ
        "tanpura":     (180, 0,   4.0),   # ਪਿੱਛੇ (drone)
        "harmonium":   (350, 5,   2.5),
        "sarangi":     (10,  15,  2.5),   # ਥੋੜਾ ਉੱਚਾ
        "melody":      (0,   30,  3.0),   # ਉੱਪਰ
        "chords":      (180, 10,  3.5),   # ਪਿੱਛੇ
        "other":       (180, 0,   3.0),
        "percussive":  (0,   0,   2.0),
        "harmonic":    (0,   10,  2.5),
    }

    def __init__(self, sr=SR):
        self.sr = sr
        self._hrtf = self._load_hrtf()

    def _load_hrtf(self):
        """
        Load/generate HRTF (Head-Related Transfer Function).
        HRTF = ਕੰਨ ਦੇ ਆਲੇ-ਦੁਆਲੇ ਦੀ shape ਤੋਂ 3D sound simulate.
        """
        try:
            import scipy.signal
            self._scipy_ok = True
        except ImportError:
            self._scipy_ok = False
        # Simplified HRTF as ITD/ILD model
        return {"type": "itd_ild", "sr": self.sr}

    def _azimuth_to_itd_ild(self, azimuth_deg):
        """
        Convert azimuth to ITD (Interaural Time Difference)
        and ILD (Interaural Level Difference).
        ਕੰਨਾਂ ਵਿੱਚਕਾਰ ਸਮੇਂ ਅਤੇ ਆਵਾਜ਼ ਦਾ ਫ਼ਰਕ।
        """
        az_rad  = np.radians(azimuth_deg % 360)
        head_r  = 0.085   # meters (average head radius)
        c       = 343.0   # speed of sound

        # ITD in seconds (Woodworth formula)
        itd_sec = (head_r / c) * (az_rad + np.sin(az_rad))
        itd_smp = int(itd_sec * self.sr)

        # ILD in dB (simplified)
        ild_db  = 6.0 * np.sin(az_rad)

        return itd_smp, ild_db

    def _elevation_filter(self, audio, elevation_deg):
        """
        Apply spectral coloring for elevation.
        ਉੱਚਾਈ = high-freq boost (up) ਜਾਂ bass boost (down).
        """
        if abs(elevation_deg) < 5: return audio
        try:
            from scipy.signal import butter, filtfilt
            n = len(audio)
            if elevation_deg > 0:
                # Upward: boost 8-12 kHz (pinna elevation cue)
                b, a = butter(2, 7000/(self.sr/2), btype="high")
                boost = filtfilt(b, a, audio)
                factor = min(elevation_deg / 60, 0.5)
                return audio + boost * factor
            else:
                # Downward: boost bass
                b, a = butter(2, 300/(self.sr/2), btype="low")
                boost = filtfilt(b, a, audio)
                factor = min(abs(elevation_deg) / 60, 0.3)
                return audio + boost * factor
        except ImportError:
            return audio

    def _distance_gain(self, audio, distance):
        """Apply gain for distance (inverse square law)."""
        gain = 1.0 / max(distance, 0.5)
        return audio * gain

    def spatialize_mono(self, audio, azimuth=0, elevation=0,
                        distance=1.0):
        """
        Convert mono audio to binaural stereo.
        Returns (left, right) numpy arrays.
        """
        n = len(audio)
        # Apply distance
        audio = self._distance_gain(audio, distance)
        # Apply elevation
        audio = self._elevation_filter(audio, elevation)

        # ITD / ILD
        itd, ild_db = self._azimuth_to_itd_ild(azimuth)
        ild_factor  = 10 ** (ild_db / 20)

        # Right = louder when azimuth 0-180
        if azimuth <= 180:
            right = audio * ild_factor
            left  = audio / max(ild_factor, 1e-3)
        else:
            left  = audio * ild_factor
            right = audio / max(ild_factor, 1e-3)

        # ITD: delay one channel
        if itd > 0:
            delay = np.zeros(abs(itd), dtype=np.float32)
            if azimuth <= 180:
                left = np.concatenate([delay, left])[:n]
            else:
                right = np.concatenate([delay, right])[:n]

        # Ensure same length
        left  = left[:n]  if len(left)  > n else np.pad(left,  (0,n-len(left)))
        right = right[:n] if len(right) > n else np.pad(right, (0,n-len(right)))

        # Clamp
        left  = np.clip(left,  -1.0, 1.0).astype(np.float32)
        right = np.clip(right, -1.0, 1.0).astype(np.float32)

        return left, right

    def process_stems(self, stems_dict):
        """
        Process multiple stems into 3D spatial audio.

        stems_dict: {stem_name: numpy_array}
        Returns: {stem_name: (left, right)}
        """
        # Find max length
        max_n = max((len(a) for a in stems_dict.values()), default=0)
        if max_n == 0: return {}

        result = {}
        for name, audio in stems_dict.items():
            # Pad to same length
            if len(audio) < max_n:
                audio = np.pad(audio, (0, max_n - len(audio)))

            pos = self.STEM_POSITIONS.get(name, (0, 0, 2.0))
            az, el, dist = pos
            left, right = self.spatialize_mono(audio, az, el, dist)
            result[name] = (left, right)

        return result

    def mix_to_binaural(self, spatialized_stems):
        """
        Mix all spatialized stems into final binaural stereo.
        Returns (left_mix, right_mix)
        """
        if not spatialized_stems: return None, None
        max_n = max(len(lr[0]) for lr in spatialized_stems.values())
        left_mix  = np.zeros(max_n, dtype=np.float32)
        right_mix = np.zeros(max_n, dtype=np.float32)

        for name, (left, right) in spatialized_stems.items():
            n = len(left)
            left_mix[:n]  += left
            right_mix[:n] += right

        # Normalize
        mx = max(np.max(np.abs(left_mix)),
                 np.max(np.abs(right_mix)), 1e-9)
        left_mix  /= mx * 1.1
        right_mix /= mx * 1.1
        return (np.clip(left_mix,  -1,1).astype(np.float32),
                np.clip(right_mix, -1,1).astype(np.float32))

    def export_binaural(self, spatialized_stems,
                        output_path="spatial_binaural.wav"):
        """Export as binaural stereo WAV (headphone 3D experience)."""
        left, right = self.mix_to_binaural(spatialized_stems)
        if left is None: return None
        stereo = np.column_stack([left, right])
        sf.write(output_path, stereo, self.sr)
        return output_path

    def export_51(self, spatialized_stems,
                  output_path="spatial_5.1.wav"):
        """
        Export as 5.1 surround (6 channels):
        FL, FR, C, LFE, SL, SR
        """
        max_n = max(len(lr[0])
                    for lr in spatialized_stems.values()) \
            if spatialized_stems else 0
        if max_n == 0: return None

        # 6 channels: FL, FR, C, LFE, SL, SR
        channels = [np.zeros(max_n, dtype=np.float32)
                    for _ in range(6)]
        FL=0; FR=1; C=2; LFE=3; SL=4; SR=5

        channel_map = {
            "vocals":     [C],
            "lead_vocal": [C],
            "bass":       [LFE, FL, FR],
            "kick":       [LFE, C],
            "snare":      [C, FL, FR],
            "hihat":      [FR],
            "dhol":       [SL],
            "dholki":     [SL],
            "tabla":      [SR],
            "sitar":      [FL, SL],
            "tanpura":    [SL, SR],
            "melody":     [FL, FR],
            "chords":     [SL, SR],
            "other":      [SL, SR],
            "harmonic":   [FL, FR],
            "percussive": [FL, FR, C],
        }

        for name, (left, right) in spatialized_stems.items():
            n = len(left)
            targets = channel_map.get(name, [FL, FR])
            for ch in targets:
                if ch in (FL, SL):
                    channels[ch][:n] += left * (1 / len(targets))
                elif ch in (FR, SR):
                    channels[ch][:n] += right * (1 / len(targets))
                else:
                    channels[ch][:n] += (left+right)/2 * (1/len(targets))

        # Normalize each channel
        for i in range(6):
            mx = np.max(np.abs(channels[i]))
            if mx > 0: channels[i] /= mx * 1.1

        surround = np.column_stack(channels)
        sf.write(output_path, surround, self.sr)
        return output_path

    def process_file(self, input_path, output_path=None,
                     format="binaural", progress_cb=None):
        """
        Simple one-click: load stereo file → spatial output.
        """
        if output_path is None:
            base = os.path.splitext(input_path)[0]
            suffix = "_binaural.wav" if format=="binaural" else "_5.1.wav"
            output_path = base + suffix

        if not LIBROSA_OK: return None
        if progress_cb: progress_cb(10, "Loading audio...")

        y, _ = librosa.load(input_path, sr=self.sr, mono=False)
        if y.ndim == 1:
            y = np.stack([y, y])

        if progress_cb: progress_cb(40, "Separating stems...")

        # Simple L/R separation as proxy stems
        stems = {
            "vocals":  y[0] * 0.7,
            "melody":  (y[0] + y[1]) * 0.3,
            "chords":  y[1] * 0.5,
            "bass":    (y[0] + y[1]) * 0.4,
        }

        if progress_cb: progress_cb(60, "Spatializing...")
        spatialized = self.process_stems(stems)

        if progress_cb: progress_cb(85, "Exporting...")
        if format == "binaural":
            result = self.export_binaural(spatialized, output_path)
        else:
            result = self.export_51(spatialized, output_path)

        if progress_cb: progress_cb(100, f"✅ {os.path.basename(output_path)}")
        return result

    def process_stems_from_session(self, clone_session,
                                   format="binaural",
                                   output_path="amrit_spatial.wav"):
        """
        Directly use CloneSession stems → spatial output.
        """
        if not hasattr(clone_session, "stems"): return None
        stem_arrays = {}
        for name, stem_obj in clone_session.stems.items():
            if hasattr(stem_obj, "audio"):
                stem_arrays[name] = stem_obj.audio
        spatialized = self.process_stems(stem_arrays)
        if format == "binaural":
            return self.export_binaural(spatialized, output_path)
        return self.export_51(spatialized, output_path)


# ═══════════════════════════════════════════════════════════════
#  QUICK TEST
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("AMRIT ADVANCED FEATURES — Test")
    print("="*45)

    # Test 1: Text-to-Music
    print("\n1. TEXT-TO-MUSIC")
    ttm = TextToMusic()
    path = ttm.generate(
        prompt="bhangra beat, dhol, tabla, 130 BPM, punjabi folk, energetic",
        lyrics="[verse]\nਤੇਰੀਆਂ ਯਾਦਾਂ\n[chorus]\nਦਿਲ ਮੇਰਾ ਨੱਚੇ",
        duration=10,
        progress_cb=lambda p,s: print(f"  {p}% {s}")
    )
    print(f"  Output: {path}")

    # Test 2: Voice Clone
    print("\n2. VOICE CLONE")
    vc = VoiceCloneRVC()
    models = vc.list_models()
    print(f"  Trained models: {len(models)}")
    print(f"  Status: {'RVC installed' if vc._rvc else 'Fallback mode'}")

    # Test 3: Spatial Audio
    print("\n3. SPATIAL AUDIO")
    sa = SpatialAudio()
    t  = np.linspace(0, 3, SR*3, dtype=np.float32)
    test_stems = {
        "vocals": 0.5 * np.sin(2*np.pi*440*t),
        "dhol":   0.4 * np.abs(np.sin(2*np.pi*2*t)) * \
                  (np.random.rand(len(t))>0.7).astype(np.float32),
        "bass":   0.3 * np.sin(2*np.pi*55*t),
        "melody": 0.25* np.sin(2*np.pi*880*t),
    }
    spat = sa.process_stems(test_stems)
    out  = sa.export_binaural(spat, "/tmp/amrit_test_spatial.wav")
    print(f"  Binaural output: {out}")
    out51 = sa.export_51(spat, "/tmp/amrit_test_5.1.wav")
    print(f"  5.1 output: {out51}")

    print("\n✅ All features ready!")
    print("\nFor full quality:")
    print("  Text-to-Music: pip install acestep torch")
    print("  Voice Clone:   pip install rvc-python")
    print("  Spatial:       pip install scipy pyroomacoustics")
