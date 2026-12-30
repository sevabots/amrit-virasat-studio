#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audiobook_cast_director.py — Multi-Speaker Audiobook Cast Director & Emotion Prosody
════════════════════════════════════════════════════════════════════════════════════
Assigns unique voice actors to distinct characters in an audiobook script:
- Parses Speaker Dialogue Tags ([Narrator], [Ranjit Singh], [Jind Kaur], [Sham Singh])
- Applies Emotion Prosody ([veer_ras], [vairag], [whisper], [katha])
- Synthesizes each segment with dedicated Voice Character
- Seamlessly blends segments into a unified 48kHz wide-stereo Studio Master Audiobook track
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
import re
import json
import time
import shutil
import subprocess
from typing import Dict, Any, List
from pathlib import Path

ROOT = amrit_paths.ROOT   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (ਪਹਿਲਾਂ: Path(__file__).resolve().parent)
sys.path.insert(0, str(ROOT))

if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")

FFMPEG_BIN = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"

from amrit_voice_design_studio import AmritVoiceDesignStudio, VOICE_CHARACTERS

SPEAKER_MAPPINGS = {
    "narrator": "patar",
    "ਬਿਆਨਕਰਤਾ": "patar",
    "ranjit_singh": "ranjit_singh",
    "ਮਹਾਰਾਜਾ": "ranjit_singh",
    "ਮਹਾਰਾਜਾ ਰਣਜੀਤ ਸਿੰਘ": "ranjit_singh",
    "sham_singh": "sham_singh",
    "ਸਰਦਾਰ ਸ਼ਾਮ ਸਿੰਘ": "sham_singh",
    "jind_kaur": "jind_kaur",
    "ਮਹਾਰਾਣੀ": "jind_kaur",
    "ਮਹਾਰਾਣੀ ਜਿੰਦ ਕੌਰ": "jind_kaur",
    "ਜਿੰਦਾਂ": "jind_kaur",
    "sital": "sital",
    "ਸੀਤਲ": "sital",
    "dadi_ma": "dadi_ma",
    "ਦਾਦੀ": "dadi_ma",
    "child": "child",
    "ਬਾਲਕ": "child"
}


class AudiobookCastDirector:
    def __init__(self):
        self.studio = AmritVoiceDesignStudio()
        self.output_dir = ROOT / "audiobooks" / "cast_director_output"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def parse_script(self, script_text: str) -> List[Dict[str, Any]]:
        """Parses script lines for speaker tags and emotion annotations."""
        lines = script_text.strip().split("\n")
        parsed_segments = []
        current_speaker = "narrator"
        current_emotion = "neutral"

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Check speaker tag [Speaker Name]
            speaker_match = re.match(r"^\[(.*?)\]\s*(.*)$", line)
            if speaker_match:
                tag = speaker_match.group(1).lower().strip()
                content = speaker_match.group(2).strip()

                # Check if tag is an emotion or speaker
                if tag in ("veer_ras", "vairag", "whisper", "katha", "joy", "anger"):
                    current_emotion = tag
                else:
                    current_speaker = SPEAKER_MAPPINGS.get(tag, "narrator")

                if content:
                    parsed_segments.append({
                        "speaker": current_speaker,
                        "emotion": current_emotion,
                        "text": content
                    })
            else:
                parsed_segments.append({
                    "speaker": current_speaker,
                    "emotion": current_emotion,
                    "text": line
                })

        return parsed_segments

    def render_multi_speaker_scene(self, script_text: str, scene_title: str = "Master_Scene") -> Dict[str, Any]:
        """Renders multi-character scene with assigned voice actors."""
        segments = self.parse_script(script_text)
        if not segments:
            return {"ok": False, "error": "No valid dialogue segments parsed from script."}

        segment_wavs = []
        start_t = time.time()

        for idx, seg in enumerate(segments):
            seg_file = f"seg_{idx}_{seg['speaker']}.wav"
            res = self.studio.synthesize_speech(
                text=seg["text"],
                voice_id=seg["speaker"],
                output_filename=seg_file,
                emotion=seg["emotion"],
                apply_dolby=False
            )
            if res.get("ok"):
                segment_wavs.append(res["output_file"])

        # Concatenate and master with the 48kHz wide-stereo chain
        concat_list_file = self.output_dir / f"concat_{int(time.time())}.txt"
        with open(concat_list_file, "w", encoding="utf-8") as f:
            for w in segment_wavs:
                f.write(f"file '{w}'\n")

        master_wav = self.output_dir / f"{scene_title}_{int(time.time())}_Studio48k.wav"   # 2026-11-16: ਪਹਿਲਾਂ "_Dolby48k" (Dolby ਦਾ format ਨਹੀਂ ਸੀ)

        # FFmpeg concat + wide-stereo mastering
        subprocess.run([
            FFMPEG_BIN, "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list_file),
            "-filter_complex", (
                "aformat=sample_fmts=s32:sample_rates=48000:channel_layouts=stereo,"
                "equalizer=f=180:width_type=o:w=1.2:g=2.5,"
                "equalizer=f=3200:width_type=o:w=1.0:g=2.0,"
                "aecho=0.8:0.85:24|36:0.12|0.08,"
                "extrastereo=m=1.25,"
                "dynaudnorm=f=150:g=15:p=0.95"
            ),
            "-ar", "48000",
            str(master_wav)
        ], capture_output=True, check=True)

        if concat_list_file.exists():
            concat_list_file.unlink()

        elapsed = round(time.time() - start_t, 2)

        return {
            "ok": True,
            "scene_title": scene_title,
            "segments_rendered": len(segments),
            "cast_members_used": list(set(s["speaker"] for s in segments)),
            "master_audio_wav": str(master_wav),
            "sample_rate": "48,000 Hz 24-bit Wide Stereo Studio Master",
            "execution_time_sec": elapsed
        }


def run_cast_director(script: str, title: str = "Scene_01") -> Dict[str, Any]:
    director = AudiobookCastDirector()
    return director.render_multi_speaker_scene(script, scene_title=title)


if __name__ == "__main__":
    test_scene = (
        "[ਬਿਆਨਕਰਤਾ] ਸ਼ੇਰੇ-ਪੰਜਾਬ ਮਹਾਰਾਜਾ ਰਣਜੀਤ ਸਿੰਘ ਜੀ ਨੇ ਦਰਬਾਰ ਵਿੱਚ ਫ਼ਰਮਾਇਆ।\n"
        "[ਮਹਾਰਾਜਾ] ਸਾਡਾ ਖ਼ਾਲਸਾ ਰਾਜ ਸਭ ਧਰਮਾਂ ਲਈ ਬਰਾਬਰ ਇਨਸਾਫ਼ ਦਾ ਪ੍ਰਤੀਕ ਹੈ।\n"
        "[ਸਰਦਾਰ ਸ਼ਾਮ ਸਿੰਘ] [veer_ras] ਅਸੀਂ ਜਾਨ ਦੇ ਦਿਆਂਗੇ ਪਰ ਲਾਹੌਰ ਦਰਬਾਰ ਦੀ ਸ਼ਾਨ 'ਤੇ ਆਂਚ ਨਹੀਂ ਆਉਣ ਦਿਆਂਗੇ!\n"
        "[ਮਹਾਰਾਣੀ] [vairag] ਪਰ ਦਰਬਾਰ ਅੰਦਰ ਡੋਗਰਿਆਂ ਦੀਆਂ ਸਾਜ਼ਿਸ਼ਾਂ ਵਧਦੀਆਂ ਜਾ ਰਹੀਆਂ ਹਨ।"
    )
    print("=== Testing Audiobook Cast Director ===")
    res = run_cast_director(test_scene, "Sikh_Raj_Dramatic_Scene")
    print(json.dumps(res, indent=2, ensure_ascii=False))
