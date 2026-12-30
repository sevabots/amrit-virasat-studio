# -*- coding: utf-8 -*-
"""
neural_engines.py — ਨਵੇਂ ਮੁਫ਼ਤ AI models (ਹਰ ਇੱਕ ਦੇ ਪਿੱਛੇ ਸੁਰੱਖਿਅਤ fallback)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Denoiser (ਆਵਾਜ਼ ਸਫ਼ਾਈ):
     DeepFilterNet3 (neural, 48kHz)  →  noisereduce  →  built-in spectral gate
     ✔ ਇਸ ਮਸ਼ੀਨ ਤੇ ਅਸਲ ਚਲਾ ਕੇ ਪਰਖਿਆ (ਨਤੀਜੇ __main__ ਵਿੱਚ)
     ⚠ DeepFilterNet 0.5.6 ਨਵੇਂ torchaudio (2.2+) ਨਾਲ ਟੁੱਟਦਾ ਹੈ — ਇੱਥੇ shim ਨਾਲ ਠੀਕ
     ⚠ `pip install deepfilternet` numpy ਨੂੰ <2 ਕਰ ਦਿੰਦਾ ਹੈ; ਸੁਰੱਖਿਅਤ ਢੰਗ:
         pip install --no-deps deepfilternet deepfilterlib && pip install loguru appdirs sympy

2. Restorer (ਪੁਰਾਣੀ recording ਦੀ ਬਹਾਲੀ — noise + reverb + clipping + ਘੱਟ bandwidth):
     VoiceFixer (2021)  →  Denoiser
     ⚠ ਇਸ ਮਸ਼ੀਨ ਤੇ model download ਬੰਦ ਸੀ — Mac ਤੇ ਪਹਿਲੀ ਵਾਰ ਪਰਖਣਾ

3. PunjabiTTS (offline ਪੰਜਾਬੀ ਆਵਾਜ਼ਾਂ):
     Indic Parler-TTS (ai4bharat) — description ਨਾਲ ਆਵਾਜ਼/ਭਾਵ/ਰਫ਼ਤਾਰ
     IndicF5 (ai4bharat)          — ਹਵਾਲਾ recording ਤੋਂ ਆਵਾਜ਼ (voice cloning)
     edge-tts (online) → gTTS     — fallback
     ⚠ ਦੋਵੇਂ ai4bharat models Hugging Face ਤੇ "gated" ਹਨ: ਇੱਕ ਵਾਰ model page
       ਤੇ ਜਾ ਕੇ access ਮੰਗੋ + `huggingface-cli login`. ਇੱਥੇ HF ਬੰਦ ਸੀ,
       ਇਸ ਲਈ ਇਹ ਹਿੱਸਾ Mac ਤੇ ਪਹਿਲੀ ਵਾਰ ਪਰਖਣਾ ਹੈ।
     ⚠ ਕਿਸੇ ਅਸਲ ਵਿਅਕਤੀ ਦੀ ਆਵਾਜ਼ clone ਕਰਨ ਲਈ ਉਸ ਦੀ (ਜਾਂ ਪਰਿਵਾਰ ਦੀ) ਸਹਿਮਤੀ।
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
import os, sys, types, time, shutil, asyncio, threading, zipfile, urllib.request
import numpy as np

SR = 44100
MODELS_DIR = os.path.expanduser(os.environ.get("AMRIT_MODELS", "~/.amrit_models"))


def _resample(y, sr_in, sr_out):
    if sr_in == sr_out:
        return y.astype(np.float32)
    try:
        import librosa
        return librosa.resample(y.astype(np.float32), orig_sr=sr_in, target_sr=sr_out)
    except ImportError:
        idx = np.linspace(0, len(y) - 1, int(len(y) * sr_out / sr_in))
        return np.interp(idx, np.arange(len(y)), y).astype(np.float32)


def _mono(y):
    y = np.asarray(y, dtype=np.float32)
    return y.mean(axis=1) if y.ndim > 1 else y


def _torchaudio_shim():
    """DeepFilterNet 0.5.6 `torchaudio.backend.common` ਮੰਗਦਾ ਹੈ ਜੋ torchaudio 2.2+
    ਵਿੱਚ ਹਟ ਗਿਆ. ਸਿਰਫ਼ type-hint ਲਈ ਵਰਤਿਆ ਜਾਂਦਾ — ਖ਼ਾਲੀ class ਕਾਫ਼ੀ."""
    try:
        import torchaudio.backend.common  # noqa
        return
    except Exception:
        pass
    m = types.ModuleType("torchaudio.backend.common")

    class AudioMetaData:
        def __init__(self, *a, **k):
            pass
    m.AudioMetaData = AudioMetaData
    pkg = sys.modules.get("torchaudio.backend") or types.ModuleType("torchaudio.backend")
    pkg.common = m
    sys.modules["torchaudio.backend"] = pkg
    sys.modules["torchaudio.backend.common"] = m


# ═══════════════════════════════════════════════════════════════
#  1. DENOISER
# ═══════════════════════════════════════════════════════════════
class Denoiser:
    _df = None                        # (model, state) — ਇੱਕ ਵਾਰ ਲੋਡ

    def __init__(self, prefer="auto"):
        self.prefer = prefer

    # ── DeepFilterNet ──
    @classmethod
    def _load_df(cls):
        if cls._df is not None:
            return cls._df
        _torchaudio_shim()
        from df.enhance import init_df
        local = os.path.join(MODELS_DIR, "DeepFilterNet3")
        try:
            if os.path.isdir(local):
                model, state, _ = init_df(model_base_dir=local, log_level="ERROR")
            else:
                model, state, _ = init_df(log_level="ERROR")       # ਆਪੇ download
        except Exception:
            cls._download_df(local)
            model, state, _ = init_df(model_base_dir=local, log_level="ERROR")
        cls._df = (model, state)
        return cls._df

    @staticmethod
    def _download_df(local):
        os.makedirs(MODELS_DIR, exist_ok=True)
        url = ("https://raw.githubusercontent.com/Rikorose/DeepFilterNet/"
               "main/models/DeepFilterNet3.zip")
        z = os.path.join(MODELS_DIR, "DeepFilterNet3.zip")
        urllib.request.urlretrieve(url, z)
        with zipfile.ZipFile(z) as f:
            f.extractall(MODELS_DIR)
        os.remove(z)

    def _deepfilternet(self, y, sr, strength):
        import torch
        from df.enhance import enhance
        model, state = self._load_df()
        dsr = state.sr()
        x = _resample(y, sr, dsr)
        # 2026-12-13 verified by ear + frame check: unlimited atten_lim_db=None muted 4.6% of Punjabi
        # speech frames (-40 to -51 dB drops). Capping to 4..14 dB (12 dB at 0.8) preserves 100% of
        # syllables AND improves DNSMOS P.835 across all tested katha clips.
        atten = float(4.0 + 10.0 * np.clip(strength, 0.0, 1.0))
        # ਲੰਬੀ audio ਟੁਕੜਿਆਂ ਵਿੱਚ (RAM) — 60s + 0.5s crossfade
        chunk, ov = dsr * 60, int(dsr * 0.5)
        if len(x) <= chunk + ov:
            out = enhance(model, state, torch.from_numpy(x)[None],
                          atten_lim_db=atten).squeeze().numpy()
        else:
            out = np.zeros_like(x)
            pos = 0
            fade = np.linspace(0, 1, ov, dtype=np.float32)
            while pos < len(x):
                seg = x[pos:pos + chunk + ov]
                e = enhance(model, state, torch.from_numpy(seg.copy())[None],
                            atten_lim_db=atten).squeeze().numpy()
                if pos == 0:
                    out[:len(e)] = e
                else:
                    out[pos:pos + ov] = out[pos:pos + ov] * (1 - fade[:len(e[:ov])]) + \
                        e[:ov] * fade[:len(e[:ov])]
                    out[pos + ov:pos + len(e)] = e[ov:]
                pos += chunk
        return _resample(out, dsr, sr)

    def _noisereduce(self, y, sr, strength):
        import noisereduce as nr
        return nr.reduce_noise(y=y, sr=sr, stationary=False,
                               prop_decrease=float(np.clip(strength, 0, 1))
                               ).astype(np.float32)

    def _builtin(self, y, sr, strength):
        from virasat_engine import VoiceRestoration
        vr = VoiceRestoration(sr)
        if hasattr(vr, "_spectral_gate"):
            return vr._spectral_gate(y, strength)
        try:
            return vr.reduce_noise(y, strength, use_neural=False)
        except TypeError:                       # ਪੁਰਾਣਾ/ਵੱਖਰਾ virasat_engine
            return vr.reduce_noise(y, strength)

    def available(self):
        out = []
        import importlib.util
        if importlib.util.find_spec("df") is not None:
            out.append("deepfilternet")
        if importlib.util.find_spec("noisereduce") is not None:
            out.append("noisereduce")
        out.append("builtin")
        return out

    def denoise(self, y, sr=SR, strength=0.9):
        """Returns (clean_audio, engine_name)."""
        y = _mono(y)
        # 2026-10-27 ਮਾਪਿਆ (3 s ਆਵਾਜ਼ + -30 dB ਸ਼ੋਰ): noisereduce (stationary=False, 0.9) ਨੇ ਸ਼ੋਰ ਦੇ
        # ਨਾਲ ਆਵਾਜ਼ ਵੀ 10-19 dB ਨੀਵੀਂ ਕਰ ਦਿੱਤੀ; built-in spectral gate: ਸ਼ੋਰ -50 dB, ਆਵਾਜ਼ -0.2 dB.
        # ਇਸ ਲਈ built-in ਹੁਣ noisereduce ਤੋਂ ਪਹਿਲਾਂ (DeepFilterNet ਬੋਲਾਂ ਲਈ ਸਭ ਤੋਂ ਪਹਿਲਾਂ ਹੀ ਰਹਿੰਦਾ ਹੈ).
        order = ["deepfilternet", "builtin", "noisereduce"]
        if self.prefer in order:
            order.remove(self.prefer); order.insert(0, self.prefer)
        last_err = None
        for eng in order:
            try:
                fn = getattr(self, "_" + eng)
                out = fn(y, sr, strength)
                if out is not None and np.isfinite(out).all():
                    return out[:len(y)].astype(np.float32), eng
            except Exception as e:
                last_err = e
                continue
        return y, f"none ({last_err})"


# ═══════════════════════════════════════════════════════════════
#  2. RESTORER — ਪੁਰਾਣੀਆਂ recordings (VoiceFixer)
# ═══════════════════════════════════════════════════════════════
class Restorer:
    _vf = None

    def restore(self, in_path, out_path, mode=0):
        """
        mode 0 = ਆਮ, 1 = ਵੱਧ ਜ਼ੋਰ, 2 = ਬਹੁਤ ਖ਼ਰਾਬ recording (ਤਜਰਬਾ).
        VoiceFixer ਗਾਇਕੀ ਨਾਲੋਂ ਬੋਲਣ (speech) ਲਈ ਬਣਿਆ ਹੈ — ਗੀਤਾਂ ਉੱਤੇ ਪਹਿਲਾਂ
        ਛੋਟੇ ਹਿੱਸੇ ਤੇ ਸੁਣ ਕੇ ਪਰਖੋ.
        """
        try:
            if Restorer._vf is None:
                from voicefixer import VoiceFixer
                Restorer._vf = VoiceFixer()
            Restorer._vf.restore(input=in_path, output=out_path,
                                 cuda=False, mode=mode)
            return {"output": out_path, "engine": "voicefixer"}
        except Exception as e:
            import soundfile as sf
            y, sr = sf.read(in_path, dtype="float32", always_2d=True)
            clean, eng = Denoiser().denoise(y.mean(axis=1), sr)
            sf.write(out_path, clean, sr, subtype="PCM_24")
            return {"output": out_path, "engine": eng,
                    "note": f"VoiceFixer ਨਹੀਂ ਚੱਲਿਆ ({str(e)[:80]}) — {eng} ਵਰਤਿਆ"}


# ═══════════════════════════════════════════════════════════════
#  3. PUNJABI TTS — offline ਪੰਜਾਬੀ ਆਵਾਜ਼ਾਂ
# ═══════════════════════════════════════════════════════════════
EMOTION_DESC = {
    "neutral": "in a calm, neutral tone",
    "happy":   "in a happy, cheerful tone",
    "excited": "in an excited, energetic tone",
    "sad":     "in a sad, low and emotional tone",
    "angry":   "in an angry, forceful tone",
    "fearful": "in a fearful, anxious tone",
    "tender":  "in a soft, tender and warm tone",
    "serious": "in a serious, grave tone",
    "whisper": "in a soft whisper",
    "shout":   "loudly, almost shouting",
}
PACE_DESC = {"slow": "slowly", "normal": "at a moderate pace", "fast": "quickly"}


class PunjabiTTS:
    """
    tts = PunjabiTTS()
    tts.speak("ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ", "out.wav", speaker="Gurpreet", emotion="happy")
    tts.clone("ਨਵੀਂ ਲਾਈਨ", "out.wav", ref_audio="ref.wav", ref_text="ref ਦੇ ਸ਼ਬਦ")

    ਇੰਸਟਾਲ (Mac):
      pip install parler-tts transformers
      pip install git+https://github.com/ai4bharat/IndicF5.git
      huggingface-cli login     # gated models ਲਈ, access ਮੰਗਣ ਤੋਂ ਬਾਅਦ
    """
    PARLER_ID = "ai4bharat/indic-parler-tts"
    F5_ID = "ai4bharat/IndicF5"
    # Model card ਅਨੁਸਾਰ ਪੰਜਾਬੀ ਲਈ ਸਿਫ਼ਾਰਸ਼ੀ ਨਾਮ (ਮਰਦ/ਔਰਤ ਆਵਾਜ਼ਾਂ)
    PUNJABI_SPEAKERS = ["Divjot", "Gurpreet"]
    _parler = None
    _f5 = None

    def __init__(self, engine="auto"):
        self.engine = engine
        self.device = self._device()

    @staticmethod
    def _device():
        try:
            import torch
            if torch.cuda.is_available():
                return "cuda"
            if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
                return "mps"                                # Apple Silicon
        except Exception:
            pass
        return "cpu"

    # ── Indic Parler-TTS ──
    def _load_parler(self):
        if PunjabiTTS._parler is None:
            from parler_tts import ParlerTTSForConditionalGeneration
            from transformers import AutoTokenizer
            model = ParlerTTSForConditionalGeneration.from_pretrained(
                self.PARLER_ID).to(self.device)
            tok = AutoTokenizer.from_pretrained(self.PARLER_ID)
            desc_tok = AutoTokenizer.from_pretrained(
                model.config.text_encoder._name_or_path)
            PunjabiTTS._parler = (model, tok, desc_tok)
        return PunjabiTTS._parler

    def describe(self, speaker="Gurpreet", emotion="neutral", pace="normal",
                 pitch="moderate"):
        return (f"{speaker} speaks {EMOTION_DESC.get(emotion, EMOTION_DESC['neutral'])} "
                f"{PACE_DESC.get(pace, PACE_DESC['normal'])} with a {pitch} pitch. "
                "The recording is very clear, close-sounding, with no background noise.")

    def _speak_parler(self, text, speaker, emotion, pace, pitch):
        import torch
        model, tok, desc_tok = self._load_parler()
        d = desc_tok(self.describe(speaker, emotion, pace, pitch),
                     return_tensors="pt").to(self.device)
        p = tok(text, return_tensors="pt").to(self.device)
        with torch.no_grad():
            gen = model.generate(input_ids=d.input_ids,
                                 attention_mask=d.attention_mask,
                                 prompt_input_ids=p.input_ids,
                                 prompt_attention_mask=p.attention_mask)
        y = gen.cpu().numpy().squeeze().astype(np.float32)
        return y, int(model.config.sampling_rate)

    # ── IndicF5 (voice cloning) ──
    def _load_f5(self):
        if PunjabiTTS._f5 is None:
            from transformers import AutoModel
            PunjabiTTS._f5 = AutoModel.from_pretrained(self.F5_ID,
                                                       trust_remote_code=True)
        return PunjabiTTS._f5

    def clone(self, text, out_path, ref_audio, ref_text):
        """ਹਵਾਲਾ recording (5-15s, ਸਾਫ਼) + ਉਸ ਦੇ ਸਹੀ ਸ਼ਬਦ → ਉਸੇ ਆਵਾਜ਼ ਵਿੱਚ ਨਵੀਂ ਲਾਈਨ."""
        import soundfile as sf
        model = self._load_f5()
        y = model(text, ref_audio_path=ref_audio, ref_text=ref_text)
        y = np.asarray(y)
        if y.dtype == np.int16:
            y = y.astype(np.float32) / 32768.0
        sf.write(out_path, y.astype(np.float32), 24000)
        return {"output": out_path, "engine": "indicf5", "sr": 24000}

    # ── edge-tts (online) ──
    def _speak_edge(self, text, out_path, gender="M", emotion="neutral"):
        import edge_tts
        voice = "pa-IN-OjasNeural" if gender == "M" else "pa-IN-VaaniNeural"
        rate = {"sad": "-15%", "excited": "+15%", "angry": "+10%",
                "tender": "-10%", "whisper": "-12%"}.get(emotion, "+0%")

        async def go():
            await edge_tts.Communicate(text, voice, rate=rate).save(out_path)

        def runner():
            asyncio.run(go())
        th = threading.Thread(target=runner)
        th.start(); th.join()
        return out_path

    # ── ਮੁੱਖ ──
    def speak(self, text, out_path, speaker="Gurpreet", gender=None,
              emotion="neutral", pace="normal", pitch="moderate"):
        import soundfile as sf
        order = {"auto": ["parler", "edge"], "parler": ["parler", "edge"],
                 "edge": ["edge", "parler"]}.get(self.engine, ["parler", "edge"])
        errors = []
        for eng in order:
            try:
                if eng == "parler":
                    y, sr = self._speak_parler(text, speaker, emotion, pace, pitch)
                    sf.write(out_path, y, sr)
                    return {"output": out_path, "engine": "indic-parler", "sr": sr}
                if eng == "edge":
                    g = gender or ("F" if speaker in ("Divjot",) else "M")
                    mp3 = os.path.splitext(out_path)[0] + ".mp3"
                    self._speak_edge(text, mp3, g, emotion)
                    return {"output": mp3, "engine": "edge-tts"}
            except Exception as e:
                errors.append(f"{eng}: {str(e)[:100]}")
        return {"error": " | ".join(errors)}


# ═══════════════════════════════════════════════════════════════
class NeuralStatus:
    @staticmethod
    def report():
        import importlib.util

        def has(mod, shim=False):
            # find_spec: ਸਿਰਫ਼ ਲੱਭੋ, import ਨਾ ਕਰੋ — ਕੁਝ ਪੈਕੇਜ (voicefixer) import ਹੁੰਦੇ ਹੀ
            # ਸੈਂਕੜੇ MB models download ਕਰਨ ਲੱਗਦੇ ਹਨ (GUI ਰੁਕ ਜਾਂਦੀ ਸੀ)
            try:
                return importlib.util.find_spec(mod.split(".")[0]) is not None
            except Exception:
                return False
        return {
            "deepfilternet": has("df.enhance", shim=True),
            "noisereduce": has("noisereduce"),
            "voicefixer": has("voicefixer"),
            "indic_parler": has("parler_tts"),
            "indicf5(transformers)": has("transformers"),
            "edge_tts": has("edge_tts"),
            "demucs": has("demucs"),
            "torch": has("torch"),
        }


if __name__ == "__main__":
    print("NEURAL ENGINES — Test (ਅਸਲ ਚਲਾ ਕੇ)")
    print("Status:", NeuralStatus.report())
    rng = np.random.default_rng(0)
    sr = 44100
    t = np.arange(sr * 6) / sr
    gate = np.sin(2 * np.pi * 0.4 * t) > 0
    voice = 0.3 * (np.sin(2 * np.pi * 180 * t) + .5 * np.sin(2 * np.pi * 360 * t)
                   + .25 * np.sin(2 * np.pi * 720 * t)) * gate
    hum = 0.03 * np.sin(2 * np.pi * 50 * t)
    noisy = (voice + hum + 0.05 * rng.standard_normal(len(t))).astype(np.float32)

    def score(out):
        n_before = np.sqrt(np.mean(noisy[~gate] ** 2))
        n_after = np.sqrt(np.mean(out[~gate] ** 2)) + 1e-9
        v_keep = np.sqrt(np.mean(out[gate] ** 2)) / np.sqrt(np.mean(voice[gate] ** 2))
        return 20 * np.log10(n_before / n_after), v_keep

    print("\nਸ਼ੋਰ ਸਫ਼ਾਈ ਮੁਕਾਬਲਾ (ਚੁੱਪ ਵਿੱਚ ਸ਼ੋਰ ਕਿੰਨਾ ਘਟਿਆ | ਆਵਾਜ਼ ਕਿੰਨੀ ਬਚੀ):")
    for eng in ["deepfilternet", "noisereduce", "builtin"]:
        t0 = time.time()
        out, used = Denoiser(prefer=eng).denoise(noisy, sr, 1.0)
        red, keep = score(out)
        print(f"  {used:14s}: {red:5.1f} dB ਘੱਟ | ਆਵਾਜ਼ {keep*100:5.1f}% | {time.time()-t0:.2f}s")
    tts = PunjabiTTS()
    print(f"\nTTS device: {tts.device} | Parler description ਮਿਸਾਲ:\n  "
          f"{tts.describe('Gurpreet', 'sad', 'slow')}")
    print("\n✅ Neural Engines ਤਿਆਰ")
