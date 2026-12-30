# -*- coding: utf-8 -*-
"""
virasat_engine.py — ਵਿਰਾਸਤ ਇੰਜੀਨੀਅਰਿੰਗ ਇੰਜਣ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਦੁਨੀਆ ਤੋਂ ਗਏ ਕਲਾਕਾਰਾਂ ਦੀ ਯਾਦ — ਆਵਾਜ਼ਾਂ ਸਦਾ ਜਿਉਂਦੀਆਂ

  1. VOICE RESTORATION — ਪੁਰਾਣੀ recording ਸਾਫ਼ ਕਰੋ
     • Noise removal (spectral gating)
     • Hum removal (50/60 Hz)
     • Click/crackle removal (ਪੁਰਾਣੇ ਤਵੇ/cassette)
     • Clarity enhancement (presence EQ)
     • ਸਾਹ ਅਤੇ ਸੁਭਾਵਿਕਤਾ ਬਰਕਰਾਰ

  2. LAYER LIBRARY — ਹਰ ਗੀਤ ਦੀ ਹਰ layer ਵੱਖ ਕਰਕੇ ਸੰਭਾਲੋ
     • Tabla, Sitar, Sarangi, Vocals, Bass... ਸਭ ਵੱਖ-ਵੱਖ
     • ਹਰ layer library ਵਿੱਚ tagged + searchable
     • ਕਿਸੇ ਵੀ layer ਨੂੰ ਨਵੇਂ ਗੀਤ ਵਿੱਚ ਵਰਤੋ

  3. REMIX ENGINE — ਪੁਰਾਤਨ + ਨਵਾਂ
     • Library ਦੀਆਂ layers ਜੋੜੋ, BPM/pitch ਮਿਲਾਓ
     • ਪੁਰਾਣੀ ਆਵਾਜ਼ + ਨਵਾਂ ਸੰਗੀਤ = ਨਵੀਂ ਪੀੜ੍ਹੀ ਲਈ

  4. LEGACY ARTIST — ਕਲਾਕਾਰ ਪ੍ਰੋਫ਼ਾਈਲ
     • ਹਰ ਕਲਾਕਾਰ ਦੀ voice fingerprint + ਸਾਰੀਆਂ recordings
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

import os, json, time, hashlib, shutil
import numpy as np

try:
    import librosa, soundfile as sf
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

try:
    from scipy.signal import butter, filtfilt, iirnotch, medfilt
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False

try:
    import instrument_tagger as itag
    TAGGER_OK = True
except ImportError:
    TAGGER_OK = False

SR = 44100


# ═══════════════════════════════════════════════════════════════
#  1. VOICE RESTORATION — ਪੁਰਾਣੀਆਂ ਆਵਾਜ਼ਾਂ ਸਾਫ਼ ਤੇ ਜਿਉਂਦੀਆਂ
# ═══════════════════════════════════════════════════════════════
class VoiceRestoration:
    """
    ਪੁਰਾਣੇ ਤਵੇ, cassette, ਖ਼ਰਾਬ recording → ਸਾਫ਼ ਸੁਥਰੀ ਆਵਾਜ਼।
    ਹਰ step ਵੱਖ ਵੀ ਵਰਤ ਸਕਦੇ ਹੋ, restore_full() ਸਭ ਇਕੱਠਾ।
    """

    def __init__(self, sr=SR):
        self.sr = sr

    # ── Noise Reduction (smooth Wiener spectral gating) ──────
    def reduce_noise(self, y, strength=0.8, noise_sample_sec=0.5):
        """
        Smooth Wiener spectral gating: ਸ਼ੁਰੂ/ਸ਼ਾਂਤ ਹਿੱਸੇ ਤੋਂ noise profile ਲੈ ਕੇ
        binaural/phase ਨੂੰ ਬਿਨਾਂ ਤੋੜੇ (no medfilt smearing) ਨਰਮੀ ਨਾਲ ਸ਼ੋਰ ਘਟਾਓ।
        Supports both mono (N,) and stereo (2, N) / (N, 2).
        """
        if not LIBROSA_OK or strength <= 0:
            return y
        arr = np.asarray(y, dtype=np.float32)
        if arr.ndim == 2:
            if arr.shape[0] <= 2 and arr.shape[0] < arr.shape[1]:
                return np.vstack([self.reduce_noise(ch, strength, noise_sample_sec) for ch in arr]).astype(np.float32)
            else:
                return np.column_stack([self.reduce_noise(arr[:, c], strength, noise_sample_sec) for c in range(arr.shape[1])]).astype(np.float32)

        n_fft = 2048; hop = 512
        S = librosa.stft(arr, n_fft=n_fft, hop_length=hop)
        mag, phase = np.abs(S), np.angle(S)

        # Noise profile: ਸਭ ਤੋਂ ਸ਼ਾਂਤ frames ਤੋਂ
        frame_energy = mag.sum(axis=0)
        quiet_idx = np.argsort(frame_energy)[:max(3, len(frame_energy)//10)]
        noise_profile = np.median(mag[:, quiet_idx], axis=1, keepdims=True)

        # Smooth Wiener soft-mask (no hard subtraction or 3-frame medfilt phase smearing)
        alpha = 1.0 + float(np.clip(strength, 0.0, 1.0)) * 1.8
        noise_pow = (noise_profile * alpha) ** 2
        sig_pow = mag ** 2
        floor = max(0.05, 0.18 * (1.0 - 0.7 * float(np.clip(strength, 0.0, 1.0))))
        gain = np.clip(sig_pow / (sig_pow + noise_pow + 1e-12), floor, 1.0)

        if SCIPY_OK:
            from scipy.ndimage import uniform_filter
            gain = uniform_filter(gain, size=(3, 3), mode="nearest")

        S_clean = (mag * gain) * np.exp(1j * phase)
        out = librosa.istft(S_clean, hop_length=hop, length=len(arr))
        return out.astype(np.float32)

    # ── Hum Removal (50/60 Hz + harmonics) ────────────────────
    def remove_hum(self, y, base_freq=50):
        """ਬਿਜਲੀ ਦੀ ਗੂੰਜ (50Hz India / 60Hz US) + harmonics ਹਟਾਓ।

        2026-09-30: ਹੁਣ adaptive (audio_repair.py) — notch ਸਿਰਫ਼ ਉੱਥੇ ਜਿੱਥੇ ਗੂੰਜ
        ਮਾਪੀ ਗਈ. ਪੁਰਾਣਾ ਢੰਗ ਹਮੇਸ਼ਾ 50-250 Hz ਕੱਟਦਾ ਸੀ ਅਤੇ ਸਾਫ਼ ਆਵਾਜ਼ ਨੂੰ ਵੀ
        ਵਿਗਾੜਦਾ ਸੀ (ਤੁਹਾਡੀਆਂ recordings ਤੇ ਮਾਪ: SI-SDR 11-12 dB). ਨਤੀਜਾ
        self.last_hum_report ਵਿੱਚ.
        """
        if not SCIPY_OK: return y
        try:
            from audio_repair import remove_hum_adaptive
            out, self.last_hum_report = remove_hum_adaptive(y, self.sr, base_freq)
            return out
        except ImportError:
            pass
        out = y.copy()
        for harmonic in range(1, 6):   # 50,100,150,200,250 Hz
            freq = base_freq * harmonic
            if freq >= self.sr/2: break
            b, a = iirnotch(freq, Q=30, fs=self.sr)
            out = filtfilt(b, a, out)
        return out.astype(np.float32)

    # ── Click/Crackle Removal (ਪੁਰਾਣੇ ਤਵੇ) ─────────────────
    def remove_clicks(self, y, threshold=4.0):
        """
        ਤਵੇ ਦੀ ਖੜ-ਖੜ, cassette ਦੇ clicks ਹਟਾਓ।
        Sudden spikes ਲੱਭੋ → ਆਲੇ-ਦੁਆਲੇ ਤੋਂ interpolate ਕਰੋ।
        """
        out = y.copy()
        diff = np.abs(np.diff(out, prepend=out[0]))
        mad = np.median(np.abs(diff - np.median(diff))) + 1e-9
        spikes = np.where(diff > threshold * mad * 8)[0]
        for idx in spikes:
            s = max(0, idx-3); e = min(len(out), idx+4)
            if s > 0 and e < len(out):
                out[s:e] = np.linspace(out[s-1], out[e], e-s)
        return out.astype(np.float32)

    # ── Clarity / Presence EQ ─────────────────────────────────
    def enhance_clarity(self, y, amount=0.5):
        """
        ਆਵਾਜ਼ ਦੀ ਸਫ਼ਾਈ ਵਧਾਓ:
        • 2–5 kHz presence boost (ਸ਼ਬਦ ਸਾਫ਼)
        • 100–300 Hz mud ਘਟਾਓ
        • 8+ kHz air ਥੋੜ੍ਹਾ
        """
        if not SCIPY_OK: return y
        out = y.copy()
        # Presence band boost
        b, a = butter(2, [2000/(self.sr/2), 5000/(self.sr/2)],
                      btype="band")
        presence = filtfilt(b, a, out)
        out = out + presence * (0.6 * amount)
        # Mud cut
        b, a = butter(2, [150/(self.sr/2), 350/(self.sr/2)],
                      btype="band")
        mud = filtfilt(b, a, out)
        out = out - mud * (0.3 * amount)
        # Air
        b, a = butter(2, 8000/(self.sr/2), btype="high")
        air = filtfilt(b, a, out)
        out = out + air * (0.2 * amount)
        mx = np.max(np.abs(out))
        if mx > 0: out = out / mx * min(mx, 0.95)
        return out.astype(np.float32)

    # ── De-esser (ਤਿੱਖੇ 'ਸ' ਨਰਮ) ─────────────────────────────
    def de_ess(self, y, amount=0.5):
        if not SCIPY_OK: return y
        b, a = butter(2, [5000/(self.sr/2), 9000/(self.sr/2)],
                      btype="band")
        sib = filtfilt(b, a, y)
        # ਸਿਰਫ਼ ਉੱਚੀ sibilance ਘਟਾਓ
        env = np.abs(sib)
        th = np.percentile(env, 92)
        mask = np.clip((env - th) / (th + 1e-9), 0, 1)
        return (y - sib * mask * amount).astype(np.float32)

    # ── Wow/Flutter fix (cassette speed drift) ───────────────
    def normalize_level(self, y, target_db=-3.0):
        peak = np.max(np.abs(y)) + 1e-9
        target = 10 ** (target_db/20)
        return (y * target / peak).astype(np.float32)

    # ── FULL RESTORATION PIPELINE ────────────────────────────
    def restore_full(self, input_path, output_path=None,
                     noise_strength=0.8, clarity=0.5,
                     hum_freq=50, progress_cb=None):
        """
        ਪੂਰੀ ਸਫ਼ਾਈ ਇੱਕੋ ਵਾਰ:
        clicks → hum → noise → de-ess → clarity → normalize
        """
        if not LIBROSA_OK:
            return {"error":"pip install librosa soundfile scipy"}
        if output_path is None:
            base = os.path.splitext(input_path)[0]
            output_path = base + "_restored.wav"

        if progress_cb: progress_cb(5, "ਲੋਡ ਕਰ ਰਿਹਾ ਹਾਂ...")
        y, _ = librosa.load(input_path, sr=self.sr, mono=True)
        original_len = len(y)

        if progress_cb: progress_cb(15, "🔧 Clicks/ਖੜ-ਖੜ ਹਟਾ ਰਿਹਾ ਹਾਂ...")
        y = self.remove_clicks(y)

        if progress_cb: progress_cb(30, "⚡ ਬਿਜਲੀ ਦੀ ਗੂੰਜ (hum) ਹਟਾ ਰਿਹਾ ਹਾਂ...")
        y = self.remove_hum(y, hum_freq)

        if progress_cb: progress_cb(50, "🌫 Noise ਸਾਫ਼ ਕਰ ਰਿਹਾ ਹਾਂ...")
        y = self.reduce_noise(y, noise_strength)

        if progress_cb: progress_cb(70, "🎤 De-ess...")
        y = self.de_ess(y, 0.4)

        if progress_cb: progress_cb(82, "✨ Clarity ਵਧਾ ਰਿਹਾ ਹਾਂ...")
        y = self.enhance_clarity(y, clarity)

        if progress_cb: progress_cb(92, "📊 Level ਠੀਕ ਕਰ ਰਿਹਾ ਹਾਂ...")
        y = self.normalize_level(y)

        sf.write(output_path, y[:original_len], self.sr,
                 subtype="PCM_24")
        if progress_cb: progress_cb(100,
            f"✅ Restored: {os.path.basename(output_path)}")
        return {"output": output_path,
                "duration": round(original_len/self.sr,1)}


# ═══════════════════════════════════════════════════════════════
#  2. LAYER LIBRARY — ਹਰ ਗੀਤ ਦੀ ਹਰ layer ਵੱਖ, ਸਦਾ ਲਈ ਸੰਭਾਲੀ
# ═══════════════════════════════════════════════════════════════
class LayerLibrary:
    """
    ਗੀਤ → layers (vocals, tabla, sitar, bass...) → library
    ਹਰ layer: tagged, searchable, ਕਿਸੇ ਵੀ ਨਵੇਂ ਪ੍ਰੋਜੈਕਟ ਵਿੱਚ ਵਰਤੋ।
    """
    LAYER_TYPES = ["vocals","tabla","dhol","sitar","sarangi","santoor",
                   "harmonium","tanpura","bass","drums","melody",
                   "rabab","dilruba","taus","tumbi","algoze",
                   "other","percussive","harmonic"]

    def __init__(self, lib_dir="amrit_layer_library"):
        self.lib_dir = lib_dir
        self.index_path = os.path.join(lib_dir, "layers_index.json")
        os.makedirs(lib_dir, exist_ok=True)
        for lt in self.LAYER_TYPES:
            os.makedirs(os.path.join(lib_dir, lt), exist_ok=True)
        self._index = self._load()

    def _load(self):
        if os.path.exists(self.index_path):
            with open(self.index_path, encoding="utf-8") as f:
                return json.load(f)
        return {"layers":[]}

    def _save(self):
        with open(self.index_path,"w",encoding="utf-8") as f:
            json.dump(self._index, f, indent=2, ensure_ascii=False)

    # ── Separate + Save all layers of a song ─────────────────
    def extract_and_store(self, song_path, song_title=None,
                          artist="", era="", clean_first=False,
                          progress_cb=None):
        """
        ਗੀਤ → ਸਾਰੀਆਂ layers ਵੱਖ → ਹਰ ਇੱਕ library ਵਿੱਚ ਸੇਵ।
        Demucs (ਜੇ ਹੈ) ਵਰਤੇ, ਨਹੀਂ ਤਾਂ HPSS + band-split.
        clean_first=False by default so separated vocals retain 100% original timbre & stereo image.
        """
        if not LIBROSA_OK:
            return {"error":"pip install librosa"}
        if song_title is None:
            song_title = os.path.splitext(
                os.path.basename(song_path))[0]

        if progress_cb: progress_cb(5, "🎵 ਗੀਤ ਲੋਡ...")
        result = self._separate(song_path, progress_cb)
        if isinstance(result, dict) and "error" in result: return result
        stems, source = result

        # Optional restoration on vocals (only when explicitly requested for damaged tape)
        if clean_first and source == "demucs" and "vocals" in stems:
            if progress_cb: progress_cb(70, "🧹 Vocals ਸਾਫ਼...")
            vr = VoiceRestoration()
            v = stems["vocals"]
            v = vr.reduce_noise(v, 0.35)
            stems["vocals"] = vr.normalize_level(v)

        if progress_cb: progress_cb(72, "🔎 ਸਾਜ਼ pahchaan (instrument tagging)...")
        saved = []
        n = len(stems)
        for i, (raw_name, audio) in enumerate(stems.items()):
            if progress_cb:
                progress_cb(75 + int(i/n*20),
                    f"💾 {raw_name} ਸੇਵ...")
            layer_type, tag_info = self._classify_stem(audio, raw_name, source)
            uid = self._store_layer(
                audio, layer_type, song_title, artist, era,
                tag_info=tag_info, source=source, raw_stem_name=raw_name)
            saved.append({"layer": layer_type, "uid": uid, "raw_stem": raw_name,
                          "identified": bool(tag_info and tag_info.get("identified")),
                          "family_candidates": (tag_info or {}).get("family_candidates", [])})

        if progress_cb: progress_cb(100,
            f"✅ {len(saved)} layers ਸੰਭਾਲੀਆਂ!")
        return {"song":song_title, "layers":saved, "separation_source": source}

    def _separate(self, song_path, progress_cb=None):
        # Try Demucs first — real 4-class AI separation (vocals/drums/bass/other).
        # Preserves full 44.1 kHz stereo image and uses proper zero-mean/unit-std normalization.
        try:
            import torch
            from demucs.apply import apply_model
            from demucs.pretrained import get_model
            if progress_cb: progress_cb(15, "🤖 Demucs AI separation (Stereo High-Fidelity)...")
            audio, _ = librosa.load(song_path, sr=44100, mono=False)
            if audio.ndim == 1:
                audio = np.stack([audio, audio])
            wav = torch.tensor(audio, dtype=torch.float32)
            ref = wav.mean(0)
            mu, sd = ref.mean(), ref.std() + 1e-8
            model = get_model("htdemucs")
            model.eval()
            with torch.no_grad():
                sources = apply_model(
                    model, ((wav - mu) / sd)[None],
                    device="cpu", split=True, overlap=0.25, progress=False
                )[0]
            sources = sources * sd + mu
            stems = {}
            for idx, name in enumerate(model.sources):
                stems[name] = np.clip(sources[idx].numpy(), -0.999, 0.999).astype(np.float32)
            if progress_cb: progress_cb(60, "✅ 4 stereo stems (Demucs)")
            return stems, "demucs"
        except Exception:
            pass

        # HPSS + band split fallback. IMPORTANT: this is a blind frequency
        # split, not instrument recognition — a tabla stroke and a dholki
        # stroke can land in the exact same 100-800Hz band. So the keys
        # here name the *process* (which band, harmonic or percussive),
        # never a specific instrument. Any real instrument name only gets
        # attached later, by instrument_tagger, with actual evidence.
        if progress_cb: progress_cb(20, "🔬 HPSS separation (Demucs ਨਹੀਂ ਮਿਲਿਆ — ਸਿਰਫ਼ frequency band split, instrument pahchaan ਵੱਖਰੀ)...")
        y, _ = librosa.load(song_path, sr=SR, mono=True)
        harmonic, percussive = librosa.effects.hpss(y, margin=3.0)

        def band(src, lo, hi):
            S = np.fft.rfft(src)
            f = np.fft.rfftfreq(len(src), 1/SR)
            S[(f<lo)|(f>=hi)] = 0
            return np.fft.irfft(S, n=len(src)).astype(np.float32)

        if progress_cb: progress_cb(50, "📊 Band split...")
        return {
            "harmonic_mid":  band(harmonic, 200, 4000),   # was fake-labeled "vocals"
            "harmonic_low":  band(harmonic, 30, 250),      # was fake-labeled "bass"
            "harmonic_high": band(harmonic, 400, 6000),    # was fake-labeled "melody"
            "percussive_low":  band(percussive, 100, 800), # was fake-labeled "tabla"
            "percussive_full": band(percussive, 30, 12000),# was fake-labeled "drums"
        }, "hpss_fallback"

    def _store_layer(self, audio, layer_type, song, artist, era, tag_info=None,
                      source="demucs", raw_stem_name=None):
        if layer_type not in self.LAYER_TYPES:
            layer_type = "other"
        uid = hashlib.md5(
            f"{song}{layer_type}{time.time()}".encode()
        ).hexdigest()[:10]
        path = os.path.join(self.lib_dir, layer_type,
                            f"{uid}.wav")
        arr = np.asarray(audio, dtype=np.float32)
        write_data = arr.T if (arr.ndim == 2 and arr.shape[0] <= 2 and arr.shape[0] < arr.shape[1]) else arr
        sf.write(path, write_data, SR, subtype="PCM_24")

        mono_arr = arr.mean(axis=0) if (arr.ndim == 2 and arr.shape[0] <= 2 and arr.shape[0] < arr.shape[1]) else (
            arr.mean(axis=1) if arr.ndim == 2 else arr)
        # Analysis
        analysis = {}
        try:
            tempo,_ = librosa.beat.beat_track(y=mono_arr, sr=SR)
            analysis = {
                "duration": round(len(mono_arr)/SR,1),
                "bpm": round(float(np.atleast_1d(tempo)[0]),1),
                "rms_db": round(20*np.log10(
                    np.sqrt(np.mean(mono_arr**2))+1e-9),1)}
        except Exception: pass
        analysis["separation_source"] = source        # "demucs" | "hpss_fallback"
        if raw_stem_name and raw_stem_name != layer_type:
            analysis["raw_stem"] = raw_stem_name       # what it was called before tagging
        if tag_info is not None:
            analysis["instrument_tag"] = tag_info      # full honest tag record

        self._index["layers"].append({
            "uid": uid, "layer": layer_type, "song": song,
            "artist": artist, "era": era, "path": path,
            "analysis": analysis,
            "added": time.strftime("%Y-%m-%d %H:%M")})
        self._save()
        return uid

    def _classify_stem(self, audio, raw_name, source):
        mono_audio = audio.mean(axis=0) if (np.ndim(audio) == 2 and audio.shape[0] <= 2 and audio.shape[0] < audio.shape[1]) else audio
        if source == "demucs" and raw_name in ("vocals", "drums", "bass"):
            tag_info = None
            if raw_name == "drums" and TAGGER_OK and itag.is_available():
                try:
                    tag_info = itag.tag_stem(mono_audio, SR)
                except Exception as e:
                    tag_info = {"error": str(e)}
            return raw_name, tag_info

        tag_info = None
        if TAGGER_OK and itag.is_available():
            try:
                tag_info = itag.tag_stem(mono_audio, SR)
            except Exception as e:
                tag_info = {"error": str(e)}

        layer_type = "other" if source == "demucs" else \
                     ("harmonic" if raw_name.startswith("harmonic") else "percussive")

        if tag_info:
            if tag_info.get("identified") and tag_info["identified"] in self.LAYER_TYPES:
                layer_type = tag_info["identified"]
            # few_shot_match and family_candidates are NOT used to choose
            # the folder — informational only, shown in the GUI/analysis,
            # never auto-filed. Measured on 2026-09-06: even with real
            # 30-60s reference clips, a held-out dhol clip cosine-matched
            # "algoze" at 0.92 and a held-out santoor clip matched "tumbi"
            # at 0.89 — both above the 0.85 threshold this code used to
            # promote on. AST's generic pooled embedding does not reliably
            # separate these closely-related percussion/string timbres, so
            # only Tier 1 (an exact AudioSet class match) is trusted enough
            # to decide storage. Do not re-enable few-shot auto-filing
            # without a real precision/recall measurement across held-out
            # clips for every instrument pair, not just a self-match check.

        return layer_type, tag_info

    def search(self, layer_type=None, query="", artist=""):
        items = self._index["layers"]
        if layer_type:
            items = [i for i in items if i["layer"]==layer_type]
        if artist:
            items = [i for i in items
                     if artist.lower() in i.get("artist","").lower()]
        if query:
            q = query.lower()
            items = [i for i in items if
                     q in i["song"].lower() or
                     q in i.get("artist","").lower()]
        return items

    def get_layer_audio(self, uid):
        for i in self._index["layers"]:
            if i["uid"] == uid and os.path.exists(i["path"]):
                y,_ = librosa.load(i["path"], sr=SR, mono=True)
                return y
        return None

    def stats(self):
        by_type = {}
        for i in self._index["layers"]:
            by_type[i["layer"]] = by_type.get(i["layer"],0)+1
        return {"total": len(self._index["layers"]),
                "by_type": by_type}

    def list_all(self):
        return self._index["layers"]

    # ── Singing-voice-clone data gate ─────────────────────────
    def vocal_minutes_by_artist(self):
        """
        Real clean vocal minutes actually stored per artist, counting
        ONLY Demucs-separated 'vocals' stems (a real AI voice isolation —
        the hpss fallback never produces a trustworthy vocal isolate,
        so it is excluded here on purpose).
        """
        totals = {}
        for item in self._index["layers"]:
            if item["layer"] != "vocals":
                continue
            if item.get("analysis", {}).get("separation_source") != "demucs":
                continue
            artist = item.get("artist") or "unknown"
            dur = item.get("analysis", {}).get("duration", 0) or 0
            totals[artist] = totals.get(artist, 0) + dur / 60.0
        return {a: round(m, 1) for a, m in totals.items()}

    def clone_readiness(self, artist, min_minutes=3.0):
        """
        Honest gate for singing-voice cloning (RVC / so-vits-svc style).
        These models need real clean solo-vocal training audio for the
        target artist — a pitch-matched borrowed voice (the old
        VoiceCloneEngine.voice_conversion_basic) is NOT a substitute and
        must never be reported as 'cloned'.

        This checks TWO separate things and never conflates them:
        (a) data_sufficient — enough clean vocal minutes exist for this
            artist name in the library.
        (b) svc_tooling_installed — an actual singing-voice-conversion
            trainer (so-vits-svc-fork / RVC) is installed in this venv.
        "ready" requires BOTH. Having (a) without (b) must not be reported
        as ready to train.
        """
        minutes = self.vocal_minutes_by_artist().get(artist, 0.0)
        data_ok = minutes >= min_minutes
        try:
            import importlib.util
            svc_installed = bool(
                importlib.util.find_spec("so_vits_svc_fork") or
                importlib.util.find_spec("rvc"))
        except Exception:
            svc_installed = False
        ready = data_ok and svc_installed

        if ready:
            msg = f"{artist}: {minutes:.1f} min ਪਿਆ, SVC installed — real train ਸ਼ੁਰੂ ਹੋ ਸਕਦੀ"
        elif data_ok:
            msg = (f"{artist}: {minutes:.1f} min ਪਿਆ (ਕਾਫ਼ੀ), ਪਰ SVC trainer "
                   f"(so-vits-svc-fork ਜਾਂ RVC) ਹਾਲੇ install ਨਹੀਂ — "
                   f"`pip install so-vits-svc-fork` ਵੱਖਰੇ venv ਵਿੱਚ ਕਰੋ")
        else:
            msg = (f"{artist}: ਸਿਰਫ਼ {minutes:.1f} min clean vocal ਪਿਆ, "
                   f"{min_minutes} min ਚਾਹੀਦਾ — Layers tab ਰਾਹੀਂ ਇਸ ਕਲਾਕਾਰ ਦੀਆਂ "
                   f"ਹੋਰ recordings extract ਕਰੋ (ਸਹੀ artist ਨਾਮ ਨਾਲ)")

        return {
            "artist": artist,
            "clean_vocal_minutes": round(minutes, 1),
            "minimum_required": min_minutes,
            "data_sufficient": data_ok,
            "svc_tooling_installed": svc_installed,
            "ready": ready,
            "message": msg,
        }


# ═══════════════════════════════════════════════════════════════
#  3. REMIX ENGINE — ਪੁਰਾਤਨ ਆਵਾਜ਼ + ਨਵਾਂ ਸੰਗੀਤ
# ═══════════════════════════════════════════════════════════════
class RemixEngine:
    """
    Library ਦੀਆਂ layers ਜੋੜ ਕੇ ਨਵਾਂ ਗੀਤ:
    • BPM ਆਪੇ ਮਿਲਾਓ (time-stretch)
    • Pitch/key ਮਿਲਾਓ
    • ਹਰ layer ਦਾ volume/pan
    • ਪੁਰਾਣੀ ਆਵਾਜ਼ + ਨਵੀਂ beat = ਨਵੀਂ ਪੀੜ੍ਹੀ ਦਾ ਗੀਤ
    """

    def __init__(self, library: LayerLibrary = None):
        self.lib = library or LayerLibrary()

    def remix(self, layer_uids, target_bpm=None,
              target_key_shift=0, volumes=None,
              output_path="amrit_remix.wav", progress_cb=None):
        """
        layer_uids: library ਦੀਆਂ layers ਦੇ uids
        target_bpm: ਸਭ ਨੂੰ ਇਸ BPM ਤੇ ਲਿਆਓ (None = ਪਹਿਲੀ layer ਦਾ)
        volumes:    {uid: 0.0-2.0}
        """
        if not LIBROSA_OK:
            return {"error":"pip install librosa"}
        volumes = volumes or {}
        layers = []
        for uid in layer_uids:
            meta = next((i for i in self.lib.list_all()
                         if i["uid"]==uid), None)
            if not meta: continue
            audio = self.lib.get_layer_audio(uid)
            if audio is None: continue
            layers.append({"meta":meta, "audio":audio})

        if not layers:
            return {"error":"ਕੋਈ layer ਨਹੀਂ ਮਿਲੀ"}

        if target_bpm is None:
            target_bpm = layers[0]["meta"].get(
                "analysis",{}).get("bpm", 90) or 90

        if progress_cb: progress_cb(10,
            f"🎛 {len(layers)} layers @ {target_bpm} BPM...")

        processed = []
        for i, L in enumerate(layers):
            y = L["audio"]
            src_bpm = L["meta"].get("analysis",{}).get("bpm")
            # BPM match
            if src_bpm and src_bpm > 40 and \
               abs(src_bpm-target_bpm) > 2:
                rate = target_bpm / src_bpm
                if 0.5 <= rate <= 2.0:
                    y = librosa.effects.time_stretch(y, rate=rate)
            # Key shift
            if target_key_shift != 0:
                y = librosa.effects.pitch_shift(
                    y, sr=SR, n_steps=target_key_shift)
            # Volume
            vol = volumes.get(L["meta"]["uid"], 1.0)
            y = y * vol
            processed.append(y)
            if progress_cb:
                progress_cb(20+int(i/len(layers)*60),
                    f"Layer {i+1}/{len(layers)}")

        # Mix (pad to longest)
        max_n = max(len(y) for y in processed)
        mix = np.zeros(max_n, dtype=np.float32)
        for y in processed:
            mix[:len(y)] += y

        mx = np.max(np.abs(mix))
        if mx > 0: mix = mix/mx*0.9
        # Fade
        fade = int(SR*0.8)
        mix[:fade]  *= np.linspace(0,1,fade)
        mix[-fade:] *= np.linspace(1,0,fade)

        sf.write(output_path, mix, SR, subtype="PCM_24")
        if progress_cb: progress_cb(100,
            f"✅ Remix: {os.path.basename(output_path)}")
        return {"output": output_path, "bpm": target_bpm,
                "layers_used": len(processed)}

    def rebuild_with_new_beat(self, vocal_uid, beat_patterns,
                              bpm=90, output_path="amrit_rebuild.wav",
                              audio_engine=None, progress_cb=None):
        """
        ਪੁਰਾਣੀ vocal layer + ਨਵੇਂ studio beat patterns
        = ਨਵਾਂ ਗੀਤ (ਪੁਰਾਤਨ ਆਵਾਜ਼, ਨਵਾਂ ਸੰਗੀਤ)
        """
        if not LIBROSA_OK: return {"error":"pip install librosa"}
        vocal = self.lib.get_layer_audio(vocal_uid)
        if vocal is None: return {"error":"Vocal layer ਨਹੀਂ ਮਿਲੀ"}

        if progress_cb: progress_cb(20, "🥁 ਨਵੀਂ beat ਬਣਾ ਰਿਹਾ ਹਾਂ...")
        dur = len(vocal)/SR
        beat = self._synth_beat(beat_patterns, bpm, dur)

        if progress_cb: progress_cb(70, "🎚 Mix...")
        n = max(len(vocal), len(beat))
        mix = np.zeros(n, dtype=np.float32)
        mix[:len(vocal)] += vocal * 0.9
        mix[:len(beat)]  += beat * 0.55

        mx = np.max(np.abs(mix))
        if mx > 0: mix = mix/mx*0.9
        sf.write(output_path, mix, SR, subtype="PCM_24")
        if progress_cb: progress_cb(100, "✅ Rebuild ਮੁਕੰਮਲ!")
        return {"output": output_path}

    def _synth_beat(self, patterns, bpm, duration):
        """32-step patterns → audio beat."""
        step_dur = 60.0/bpm/8
        n = int(SR*duration)
        beat = np.zeros(n, dtype=np.float32)
        total_steps = int(duration/step_dur)

        SYNTH = {
            "kick":   (80, 0.35, 1.0),
            "dhol":   (95, 0.40, 0.9),
            "tabla":  (240,0.30, 0.7),
            "snare":  (200,0.15, 0.6),
            "hihat":  (6000,0.05,0.35),
            "bass":   (55, 0.5,  0.8),
        }
        for inst, pat in patterns.items():
            freq, decay, amp = SYNTH.get(inst, (220,0.3,0.5))
            for step in range(total_steps):
                if not pat[step % len(pat)]: continue
                s = int(step*step_dur*SR)
                ln = int(SR*decay)
                e = min(s+ln, n)
                if s >= n: break
                t = np.linspace(0, (e-s)/SR, e-s)
                env = np.exp(-t*(5/decay))
                if inst == "hihat":
                    sig = np.random.uniform(-1,1,e-s)*env*amp*0.5
                else:
                    pitch_env = np.exp(-t*25) if inst in \
                        ("kick","dhol") else 1.0
                    sig = np.sin(2*np.pi*freq*pitch_env*t)*env*amp
                beat[s:e] += sig.astype(np.float32)
        return beat


# ═══════════════════════════════════════════════════════════════
#  4. LEGACY ARTIST — ਕਲਾਕਾਰ ਪ੍ਰੋਫ਼ਾਈਲ (ਦੁਨੀਆ ਤੋਂ ਗਏ ਲੋਕਾਂ ਦੀ ਯਾਦ)
# ═══════════════════════════════════════════════════════════════
class LegacyArtists:
    """
    ਹਰ ਕਲਾਕਾਰ ਦਾ ਪੂਰਾ ਪ੍ਰੋਫ਼ਾਈਲ:
    • ਜੀਵਨ ਜਾਣਕਾਰੀ + ਇਤਿਹਾਸ
    • ਸਾਰੀਆਂ preserved recordings (link to Ark + Library)
    • Voice fingerprint (RVC train ਲਈ ਤਿਆਰ)
    • ਯਾਦਗਾਰ — ਰਹਿੰਦੀ ਦੁਨੀਆ ਤੱਕ
    """
    def __init__(self, dir="amrit_legacy"):
        self.dir = dir
        self.index_path = os.path.join(dir, "artists.json")
        os.makedirs(dir, exist_ok=True)
        self._data = self._load()

    def _load(self):
        if os.path.exists(self.index_path):
            with open(self.index_path, encoding="utf-8") as f:
                return json.load(f)
        return {"artists":{}}

    def _save(self):
        with open(self.index_path,"w",encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def add_artist(self, name, info="", born="", died="",
                   region="", genre="", tags=None):
        key = name.strip()
        self._data["artists"][key] = {
            "name": key, "info": info,
            "born": born, "died": died,
            "region": region, "genre": genre,
            "tags": tags or [],
            "recordings": [],
            "voice_fingerprint": None,
            "added": time.strftime("%Y-%m-%d"),
        }
        self._save()
        return key

    def link_recording(self, artist_name, ark_uid_or_path,
                       title=""):
        a = self._data["artists"].get(artist_name)
        if not a: return False
        a["recordings"].append({
            "ref": ark_uid_or_path, "title": title,
            "linked": time.strftime("%Y-%m-%d")})
        self._save()
        return True

    def set_voice_fingerprint(self, artist_name, fingerprint):
        a = self._data["artists"].get(artist_name)
        if not a: return False
        a["voice_fingerprint"] = fingerprint
        self._save()
        return True

    def get(self, name):
        return self._data["artists"].get(name)

    def list_all(self):
        return list(self._data["artists"].values())

    def format_memorial(self, name):
        a = self.get(name)
        if not a: return "ਕਲਾਕਾਰ ਨਹੀਂ ਮਿਲਿਆ"
        lines = ["═"*50,
                 f"  🌹 {a['name']}",
                 "═"*50]
        if a["born"] or a["died"]:
            lines.append(f"  ({a['born']} — {a['died']})")
        if a["region"]: lines.append(f"  ਇਲਾਕਾ: {a['region']}")
        if a["genre"]:  lines.append(f"  ਵਿਧਾ: {a['genre']}")
        if a["info"]:   lines.append(f"\n  {a['info']}")
        lines.append(f"\n  ਸੰਭਾਲੀਆਂ recordings: {len(a['recordings'])}")
        for r in a["recordings"][:8]:
            lines.append(f"    • {r.get('title','recording')}")
        vf = "✅ ਤਿਆਰ" if a["voice_fingerprint"] else "ਅਜੇ ਨਹੀਂ"
        lines.append(f"  Voice fingerprint: {vf}")
        lines.append("═"*50)
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════
#  5. WIDE STEREO MASTER — 48kHz Stereo Studio Cinema Sound
#     (2026-11-16: ਪਹਿਲਾਂ ਇਸ ਦਾ ਨਾਂ "DolbySpatialMaster" ਸੀ. ਇਹ Dolby ਦਾ ਕੋਈ format ਨਹੀਂ — ਚੌੜੀ stereo + EQ +
#      ਹਲਕੀ ਗੂੰਜ ਹੈ — ਅਤੇ "Dolby" ਕਿਸੇ ਹੋਰ ਦਾ trademark ਹੈ, ਇਸ ਲਈ ਨਾਂ ਸੱਚਾ ਕੀਤਾ. ਪੁਰਾਣਾ ਨਾਂ ਹੇਠਾਂ alias ਵਜੋਂ
#      ਚੱਲਦਾ ਰਹਿੰਦਾ ਹੈ. ਅਸਲ 5.1 / headphones ਵਾਲੇ ਰੂਪ: engines/media/spatial.py)
# ═══════════════════════════════════════════════════════════════
class WideStereoMaster:
    """
    ਸਟੂਡੀਓ ਚੌੜੀ-stereo ਸਾਊਂਡ ਇੰਜਣ (ON / OFF Toggle):
    - enable_wide=True: 48,000 Hz, 32-bit Wide Stereo Field + Warm EQ
    - enable_wide=False: 24,000 Hz HD Clean Mono Standard
    (enable_dolby / set_dolby_mode: ਪੁਰਾਣੇ ਨਾਂ, ਹਾਲੇ ਵੀ ਚੱਲਦੇ ਹਨ.)
    """
    def __init__(self, enable_wide=True, enable_dolby=None):
        self.enable_wide = bool(enable_wide if enable_dolby is None else enable_dolby)

    @property
    def enable_dolby(self):                 # ਪੁਰਾਣਾ ਨਾਂ
        return self.enable_wide

    @enable_dolby.setter
    def enable_dolby(self, v):
        self.enable_wide = bool(v)

    def set_wide_mode(self, enabled: bool):
        self.enable_wide = bool(enabled)
        mode_str = "ON (48kHz Wide Stereo)" if enabled else "OFF (24kHz HD Clean Mono)"
        print(f"🎛️ Wide Stereo Master mode set to: {mode_str}")

    set_dolby_mode = set_wide_mode          # ਪੁਰਾਣਾ ਨਾਂ

    def master(self, input_wav: str, output_wav: str) -> str:
        if self.enable_wide:
            # 48kHz 24-bit Spatial Reverb, Haas 15ms stereo widening, warmth EQ
            filter_chain = (
                "aresample=48000,"
                "aformat=sample_fmts=s32:sample_rates=48000:channel_layouts=stereo,"
                "equalizer=f=180:width_type=o:w=1.2:g=2.8,"
                "equalizer=f=3200:width_type=o:w=1.0:g=2.5,"
                "equalizer=f=7500:width_type=o:w=1.5:g=1.8,"
                "aecho=0.8:0.88:28|42:0.18|0.12,"
                "extrastereo=m=1.35,"
                "dynaudnorm=f=150:g=15:p=0.92"
            )
            import subprocess
            subprocess.run([
                "ffmpeg", "-y", "-i", input_wav,
                "-filter_complex", filter_chain,
                "-ar", "48000", output_wav
            ], capture_output=True, check=True)
        else:
            # Standard 24kHz HD Clean Mono
            import subprocess
            subprocess.run([
                "ffmpeg", "-y", "-i", input_wav,
                "-ar", "24000", "-ac", "1",
                "-filter:a", "highpass=f=65,lowpass=f=9500,dynaudnorm=f=120:g=12",
                output_wav
            ], capture_output=True, check=True)
        return output_wav


DolbySpatialMaster = WideStereoMaster       # ਪੁਰਾਣਾ ਨਾਂ — ਪੁਰਾਣਾ code ਨਾ ਟੁੱਟੇ


# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("ਵਿਰਾਸਤ ਇੰਜਣ — Test")
    print("="*50)
    # Restoration test
    vr = VoiceRestoration()
    t = np.linspace(0,2,SR*2)
    dirty = (0.4*np.sin(2*np.pi*300*t) +
             0.15*np.sin(2*np.pi*50*t) +          # hum
             0.1*np.random.randn(len(t))).astype(np.float32)
    dirty[SR//2] = 0.9                              # click
    clean = vr.remove_clicks(dirty)
    clean = vr.remove_hum(clean)
    clean = vr.reduce_noise(clean, 0.7)
    print(f"1. Restoration: {np.std(dirty):.4f} → {np.std(clean):.4f} ✅")
    lib = LayerLibrary()
    print(f"2. Layer Library: {lib.stats()} ✅")
    la = LegacyArtists()
    print(f"3. Legacy Artists: {len(la.list_all())} ✅")
    rx = RemixEngine(lib)
    print(f"4. Remix Engine ready ✅")
    wide_master = WideStereoMaster(enable_wide=True)
    wide_master.set_wide_mode(True)
    print(f"5. Wide Stereo Master ready (ON/OFF Toggle) ✅")
    print("\n✅ virasat_engine.py ਤਿਆਰ!")
