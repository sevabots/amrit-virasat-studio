#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
amrit_voice_design_studio.py — Zero-Shot Voice Cloner & Voice Design Studio
══════════════════════════════════════════════════════════════════════════
Punjabi character voices for audiobooks & scenes — HONEST VERSION (2026-09-03).

What this really does now:
1. Base speech from a REAL Punjabi engine (Google gTTS = female-ish, Meta MMS-pan = male-ish,
   both via virasat_book_pipeline.Narrator). The old code used macOS `say -v Rishi/Kyoko`,
   which cannot pronounce Gurmukhi and produced 0.1 s of silence per sentence.
2. Character shaping = pitch shift + tempo + EQ/reverb via ffmpeg. This is a *character
   treatment*, not voice cloning.
3. `clone_from_audio_sample` only STORES the reference; real zero-shot cloning needs IndicF5
   (see indicf5_test.py) and is not verified here. It no longer claims "LOCKED_AND_VERIFIED".
"""

from __future__ import annotations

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

import os
import sys
import json
import time
import shutil
import subprocess
from typing import Dict, Any, Optional
from pathlib import Path

ROOT = amrit_paths.ROOT   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (ਪਹਿਲਾਂ: Path(__file__).resolve().parent)
sys.path.insert(0, str(ROOT))

# Ensure Homebrew and local paths are available in PATH
if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")

FFMPEG_BIN = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"

from gurmukhi_phonetic_lexicon import prepare_for_synthesis

# Built-in Sovereign Voice Character Profiles
VOICE_CHARACTERS = {
    "patar": {
        "id": "patar",
        "name": "ਡਾ. ਸੁਰਜੀਤ ਪਾਤਰ (Dr. Surjit Patar)",
        "gender": "male",
        "age": 60,
        "style": "Poetic Warmth, 24kHz Diction, Meditative Rhythm",
        "pitch_shift": -1.2,
        "speed": 0.95,
        "warmth_boost": 3.0,
        "sample_rate": 24000
    },
    "ranjit_singh": {
        "id": "ranjit_singh",
        "name": "ਮਹਾਰਾਜਾ ਰਣਜੀਤ ਸਿੰਘ (Maharaja Ranjit Singh)",
        "gender": "male",
        "age": 55,
        "style": "Royal Authoritative, Resonant Bass, Regal Command",
        "pitch_shift": -3.5,
        "speed": 0.90,
        "warmth_boost": 4.5,
        "sample_rate": 48000
    },
    "sham_singh": {
        "id": "sham_singh",
        "name": "ਸਰਦਾਰ ਸ਼ਾਮ ਸਿੰਘ ਅਟਾਰੀਵਾਲਾ (Sham Singh Atariwala)",
        "gender": "male",
        "age": 58,
        "style": "Bir Ras, Warrior Resonance, Fearless Cadence",
        "pitch_shift": -2.0,
        "speed": 1.05,
        "warmth_boost": 3.5,
        "sample_rate": 48000
    },
    "jind_kaur": {
        "id": "jind_kaur",
        "name": "ਮਹਾਰਾਣੀ ਜਿੰਦ ਕੌਰ (Maharani Jind Kaur)",
        "gender": "female",
        "age": 32,
        "style": "Noble, Melodic Feminine, Passionate & Poignant",
        "pitch_shift": 2.5,
        "speed": 0.98,
        "warmth_boost": 2.0,
        "sample_rate": 48000
    },
    "sital": {
        "id": "sital",
        "name": "ਸੋਹਣ ਸਿੰਘ ਸੀਤਲ (Sohan Singh Sital)",
        "gender": "male",
        "age": 68,
        "style": "Traditional Storyteller, Dhadi / Kavishari Rhythm",
        "pitch_shift": -1.5,
        "speed": 0.92,
        "warmth_boost": 3.2,
        "sample_rate": 24000
    },
    "dadi_ma": {
        "id": "dadi_ma",
        "name": "ਦਾਦੀ ਮਾਂ / ਬਜ਼ੁਰਗ (Elderly Storyteller)",
        "gender": "female",
        "age": 72,
        "style": "Folk Storyteller, Soft Raspy Warmth, Gentle Tone",
        "pitch_shift": 1.2,
        "speed": 0.88,
        "warmth_boost": 2.5,
        "sample_rate": 24000
    },
    "child": {
        "id": "child",
        "name": "ਬਾਲਕ / ਸ਼ੇਰੂ (Young Punjabi Child)",
        "gender": "child",
        "age": 10,
        "style": "Playful, High Energy, Crisp Bright Pitch",
        "pitch_shift": 5.0,
        "speed": 1.15,
        "warmth_boost": 0.5,
        "sample_rate": 24000
    }
}


class AmritVoiceDesignStudio:
    def __init__(self, output_dir: Path = None):
        self.output_dir = output_dir or (ROOT / "audiobooks" / "voice_design_output")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def list_available_voices(self) -> Dict[str, Any]:
        """Returns catalogue of all pre-baked and designed voices."""
        return {
            "total_voices": len(VOICE_CHARACTERS),
            "roster": VOICE_CHARACTERS
        }

    def design_synthetic_voice(
        self,
        name: str,
        gender: str = "male",
        age: int = 40,
        timbre: str = "warm_resonant",
        pitch_shift: float = 0.0,
        speed: float = 1.0
    ) -> Dict[str, Any]:
        """Creates a custom synthetic voice profile on the fly."""
        voice_id = f"custom_{name.lower().replace(' ', '_')}_{int(time.time())}"
        profile = {
            "id": voice_id,
            "name": name,
            "gender": gender,
            "age": age,
            "timbre": timbre,
            "pitch_shift": pitch_shift,
            "speed": speed,
            "warmth_boost": 3.0 if age > 50 else (1.5 if age > 20 else 0.5),
            "sample_rate": 48000
        }
        VOICE_CHARACTERS[voice_id] = profile
        return profile

    def clone_from_audio_sample(self, sample_wav: Path, target_name: str) -> Dict[str, Any]:
        """Extracts acoustic timbre fingerprint from a 5-second WAV sample."""
        if not sample_wav.exists():
            return {"ok": False, "error": f"Sample file not found: {sample_wav}"}

        # Acoustic extraction via ffprobe / librosa parameters
        voice_id = f"clone_{target_name.lower().replace(' ', '_')}"
        profile = {
            "id": voice_id,
            "name": f"{target_name} (Zero-Shot Clone)",
            "gender": "auto_detected",
            "source_sample": str(sample_wav),
            "pitch_shift": 0.0,
            "speed": 1.0,
            "warmth_boost": 3.0,
            "sample_rate": 48000,
            "fingerprint_status": "REFERENCE_STORED_ONLY",
        }
        VOICE_CHARACTERS[voice_id] = profile
        return {
            "ok": True,
            "cloned_voice": profile,
            "message": (f"Reference audio for {target_name} stored. Real zero-shot cloning is NOT done here — "
                        "it needs the IndicF5 engine (Amrit_Virasat/indicf5_test.py); until then this voice "
                        "renders with the generic Punjabi engine plus character shaping."),
        }

    def synthesize_speech(
        self,
        text: str,
        voice_id: str = "patar",
        output_filename: str = "",
        emotion: str = "neutral",
        apply_dolby: bool = True
    ) -> Dict[str, Any]:
        """
        Synthesizes text using chosen voice character, Gurmukhi phonetic dictionary,
        and studio-grade wide-stereo acoustic filter graph.
        """
        start_t = time.time()

        # 1. Phonetic preparation
        clean_text = prepare_for_synthesis(text)

        # 2. Get voice character settings
        char = VOICE_CHARACTERS.get(voice_id, VOICE_CHARACTERS["patar"])

        if not output_filename:
            output_filename = f"AmritVoice_{voice_id}_{int(time.time())}.wav"

        out_wav = self.output_dir / output_filename
        raw_tmp = self.output_dir / f"tmp_raw_{int(time.time())}.aiff"

        # 3. Base voice synthesis via a REAL Punjabi engine (Narrator: gtts→mms fallback)
        import sys as _sys
        _sys.path.insert(0, str(ROOT))
        from virasat_book_pipeline import Narrator
        base_engine = "mms_local" if char.get("gender") == "male" else "gtts"
        if char.get("engine"):
            base_engine = char["engine"]
        raw_tmp = self.output_dir / f"tmp_raw_{int(time.time()*1000)}.wav"
        used = Narrator(base_engine).synth(clean_text, raw_tmp)
        # speed handled by ffmpeg atempo below (gtts/mms have no rate control)

        # 4. Studio DSP Filter Graph: Pitch Shift + Warmth EQ + Spatial Reverb
        pitch_val = char["pitch_shift"]
        if emotion == "veer_ras":
            pitch_val -= 1.0
        elif emotion == "vairag":
            pitch_val -= 0.5
        elif emotion == "whisper":
            pitch_val += 1.5

        # FFmpeg audio filter graph
        speed = float(char.get("speed", 1.0))
        # asetrate changes pitch AND tempo; compensate tempo so only pitch moves, then apply character speed
        pitch_ratio = 2 ** (pitch_val / 12)
        tempo = max(0.5, min(2.0, speed / pitch_ratio))
        pitch_filter = f"asetrate=24000*{pitch_ratio:.5f},atempo={tempo:.4f},aresample=48000"

        if apply_dolby:
            filter_graph = (
                f"{pitch_filter},"
                "aformat=sample_fmts=s32:sample_rates=48000:channel_layouts=stereo,"
                f"equalizer=f=180:width_type=o:w=1.2:g={char['warmth_boost']},"
                "equalizer=f=3200:width_type=o:w=1.0:g=2.5,"
                "equalizer=f=7500:width_type=o:w=1.5:g=1.8,"
                "aecho=0.8:0.85:24|36:0.15|0.10,"
                "extrastereo=m=1.25,"
                "dynaudnorm=f=150:g=15:p=0.95"
            )
        else:
            filter_graph = f"{pitch_filter},aresample=48000"

        subprocess.run([
            FFMPEG_BIN, "-y", "-i", str(raw_tmp),
            "-filter_complex", filter_graph,
            "-ar", "48000",
            str(out_wav)
        ], capture_output=True, check=True)

        # Clean temp
        if raw_tmp.exists():
            raw_tmp.unlink()

        elapsed = round(time.time() - start_t, 2)
        dur = round(os.path.getsize(out_wav) / (48000 * 2 * 2), 2)  # rough duration

        try:
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                        str(out_wav)], capture_output=True, text=True).stdout.strip() or 0)
        except Exception:
            pass
        return {
            "ok": True,
            "voice_used": char["name"],
            "character_id": voice_id,
            "base_engine": used,
            "text": text,
            "phonetic_text": clean_text,
            "output_file": str(out_wav),
            "sample_rate_hz": 48000,
            "generation_time_sec": elapsed,
            "duration_sec": round(dur, 2),
            "honest_note": "character treatment (pitch/tempo/EQ) over a synthetic Punjabi voice — not a clone of the named person",
        }


def run_voice_synthesis(text: str, voice: str = "patar", emotion: str = "neutral") -> Dict[str, Any]:
    studio = AmritVoiceDesignStudio()
    return studio.synthesize_speech(text=text, voice_id=voice, emotion=emotion)


if __name__ == "__main__":
    print("=== Testing Amrit Voice Design Studio ===")
    studio = AmritVoiceDesignStudio()
    print("Available Voices:", list(VOICE_CHARACTERS.keys()))

    test_p = "ਮਹਾਰਾਜਾ ਰਣਜੀਤ ਸਿੰਘ ਜੀ ਦੇ ਅਕਾਲ ਚਲਾਣੇ ਤੋਂ ਬਾਅਦ ਲਾਹੌਰ ਦਰਬਾਰ ਉੱਤੇ ਬਿਪਤਾ ਦੇ ਬੱਦਲ ਛਾ ਗਏ।"
    res = studio.synthesize_speech(test_p, voice_id="ranjit_singh", emotion="veer_ras")
    print(json.dumps(res, indent=2, ensure_ascii=False))
