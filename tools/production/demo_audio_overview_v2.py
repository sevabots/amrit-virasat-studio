#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
demo_audio_overview_v2.py — Live Proof Demo of Upgraded Amrit Notebook Audio Overview 2.0
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Renders a real 2-host Punjabi Deep Dive podcast (Harpreet = Charon male + Simran = Leda female)
using FREE Gemini Multi-Speaker TTS (1 single API call!) + subtle Raag Yaman Swar Mandal sting!
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for sub in ("engines/virasat", "engines/voice", "engines/music", "engines/brain"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import virasat_audio_overview as vao  # noqa: E402

SCRIPT = {
    "title": "ਸਿੱਖ ਰਾਜ ਕਿਵੇਂ ਗਿਆ — ਦੋ-ਹੋਸਟ ਪੌਡਕਾਸਟ (Audio Overview 2.0)",
    "format": "deep_dive",
    "lang": "pa",
    "brain": "gemini",
    "turns": [
        {"host": "B", "speaker": "ਸਿਮਰਨ", "tone": "warm",
         "text": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ ਜੀ! ਅੰਮ੍ਰਿਤ ਵਿਰਾਸਤ ਨੋਟਬੁੱਕ ਪੌਡਕਾਸਟ ਵਿੱਚ ਤੁਹਾਡਾ ਸਵਾਗਤ ਹੈ। ਹਰਪ੍ਰੀਤ ਜੀ, ਅੱਜ ਅਸੀਂ ਪੰਜਾਬ ਦੇ ਇਤਿਹਾਸ ਦੇ ਸਭ ਤੋਂ ਡੂੰਘੇ ਸਵਾਲ ’ਤੇ ਗੱਲ ਕਰਨ ਜਾ ਰਹੇ ਹਾਂ — ਆਖ਼ਿਰ ਏਡਾ ਵੱਡਾ ਖ਼ਾਲਸਾ ਰਾਜ ਗਿਆ ਕਿਵੇਂ?"},
        {"host": "A", "speaker": "ਹਰਪ੍ਰੀਤ", "tone": "serious",
         "text": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ ਸਿਮਰਨ ਜੀ। ਦੇਖੋ, ਸਭ ਤੋਂ ਪਹਿਲਾਂ ਇਹ ਸਮਝਣਾ ਜ਼ਰੂਰੀ ਹੈ ਕਿ ਮਹਾਰਾਜਾ ਰਣਜੀਤ ਸਿੰਘ ਜੀ ਨੇ ਚਾਲੀ ਸਾਲ ਇੱਕ ਅਜਿਹਾ ਖ਼ਾਲਸਾ ਰਾਜ ਚਲਾਇਆ ਸੀ ਜਿਸ ਦੀਆਂ ਹੱਦਾਂ ਕਾਬੁਲ ਤੇ ਲੱਦਾਖ਼ ਤੱਕ ਫੈਲੀਆਂ ਹੋਈਆਂ ਸਨ।"},
        {"host": "B", "speaker": "ਸਿਮਰਨ", "tone": "curious",
         "text": "ਹਾਂ, ਤੇ ਅਸੀਂ ਪੜ੍ਹਿਆ ਕਿ ਉਹਨਾਂ ਦੇ ਰਾਜ ਵਿੱਚ ਕਿਸੇ ਨੂੰ ਫਾਂਸੀ ਦੀ ਸਜ਼ਾ ਤੱਕ ਨਹੀਂ ਸੀ ਦਿੱਤੀ ਗਈ! ਫਿਰ ਅਠਾਰਾਂ ਸੌ ਉਨਤਾਲੀ ਤੋਂ ਬਾਅਦ ਅਚਾਨਕ ਕੀ ਬਦਲ ਗਿਆ?"},
        {"host": "A", "speaker": "ਹਰਪ੍ਰੀਤ", "tone": "serious",
         "text": "ਬਦਲਾਅ ਬਾਹਰੋਂ ਨਹੀਂ, ਅੰਦਰੋਂ ਆਇਆ। ਸਤਾਈ ਜੂਨ ਅਠਾਰਾਂ ਸੌ ਉਨਤਾਲੀ ਨੂੰ ਮਹਾਰਾਜੇ ਦੇ ਅਕਾਲ ਚਲਾਣੇ ਤੋਂ ਤੁਰੰਤ ਬਾਅਦ ਲਾਹੌਰ ਦਰਬਾਰ ਵਿੱਚ ਕੁਰਸੀ ਦੀ ਦੌੜ ਤੇ ਸਾਜ਼ਿਸ਼ਾਂ ਸ਼ੁਰੂ ਹੋ ਗਈਆਂ। ਇੱਕੋ ਦਿਨ ਮਹਾਰਾਜਾ ਖੜਕ ਸਿੰਘ ਤੇ ਕੰਵਰ ਨੌਨਿਹਾਲ ਸਿੰਘ ਚਲੇ ਗਏ।"},
        {"host": "B", "speaker": "ਸਿਮਰਨ", "tone": "surprised",
         "text": "ਤੇ ਫ਼ੇਰੂਸ਼ਹਿਰ ਤੇ ਸਭਰਾਵਾਂ ਦੀ ਜੰਗ ਵਿੱਚ ਤਾਂ ਅੰਗਰੇਜ਼ ਖ਼ੁਦ ਮੰਨਦੇ ਸਨ ਕਿ ਖ਼ਾਲਸਾ ਫ਼ੌਜ ਨੇ ਉਹਨਾਂ ਦੇ ਪੈਰ ਉਖਾੜ ਦਿੱਤੇ ਸਨ! ਫਿਰ ਹਾਰ ਕਿਵੇਂ ਹੋਈ?"},
        {"host": "A", "speaker": "ਹਰਪ੍ਰੀਤ", "tone": "serious",
         "text": "ਬਿਲਕੁਲ! ਲਾਰਡ ਹਾਰਡਿੰਗ ਨੇ ਖ਼ੁਦ ਮੰਨਿਆ ਕਿ ਫ਼ੇਰੂਸ਼ਹਿਰ ਦੀ ਰਾਤ ਅੰਗਰੇਜ਼ੀ ਰਾਜ ਖ਼ਤਮ ਹੋਣ ਦੇ ਕੰਢੇ ਸੀ। ਪਰ ਆਪਣੇ ਹੀ ਜਰਨੈਲ, ਲਾਲ ਸਿੰਘ ਤੇ ਤੇਜਾ ਸਿੰਘ, ਅੰਗਰੇਜ਼ਾਂ ਨਾਲ ਮਿਲੇ ਹੋਏ ਸਨ। ਸਭਰਾਵਾਂ ਵਿੱਚ ਤੇਜਾ ਸਿੰਘ ਨੇ ਸਤਲੁਜ ਦਾ ਪੁਲ ਹੀ ਤੁੜਵਾ ਦਿੱਤਾ।"},
        {"host": "B", "speaker": "ਸਿਮਰਨ", "tone": "warm",
         "text": "ਪਰ ਉਸ ਹਨੇਰੇ ਵਿੱਚ ਵੀ ਸਰਦਾਰ ਸ਼ਾਮ ਸਿੰਘ ਅਟਾਰੀਵਾਲਾ ਵਰਗੇ ਸੂਰਮੇ ਚਿੱਟੇ ਬਸਤਰ ਪਾ ਕੇ ਲੜੇ ਤੇ ਅਮਰ ਸ਼ਹਾਦਤ ਦੇ ਗਏ। ਸੱਚਮੁੱਚ — ਖ਼ਾਲਸਾ ਫ਼ੌਜ ਤਲਵਾਰ ਨਾਲ ਨਹੀਂ, ਸਗੋਂ ਗ਼ੱਦਾਰੀ ਕਾਰਨ ਹਾਰੀ!"},
        {"host": "A", "speaker": "ਹਰਪ੍ਰੀਤ", "tone": "warm",
         "text": "ਇਹੀ ਇਤਿਹਾਸ ਦਾ ਸਭ ਤੋਂ ਵੱਡਾ ਸਬਕ ਹੈ, ਸਿਮਰਨ ਜੀ — ਏਕਤਾ ਅਤੇ ਵਫ਼ਾਦਾਰੀ ਤੋਂ ਬਿਨਾਂ ਵੱਡੇ ਤੋਂ ਵੱਡਾ ਤਖ਼ਤ ਵੀ ਡੋਲ ਜਾਂਦਾ ਹੈ। ਸੁਣਨ ਲਈ ਬਹੁਤ-ਬਹੁਤ ਧੰਨਵਾਦ ਜੀ!"},
    ],
}

def main():
    out_mp3 = ROOT / "pro_outputs" / "amrit_notebook_audio_overview_v2_demo.mp3"
    mp3, secs, info = vao.render(SCRIPT, out_mp3, engine="auto", lang="pa")
    print(f"AUDIO_OVERVIEW_V2_READY: {mp3} ({secs}s) voices={info}")

if __name__ == "__main__":
    main()
