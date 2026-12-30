#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sikh_raj_kiven_gia_producer.py — Producing Chapter 1 of 'ਸਿੱਖ ਰਾਜ ਕਿਵੇਂ ਗਿਆ' (ਗਿਆਨੀ ਸੋਹਣ ਸਿੰਘ ਸੀਤਲ)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Historic Punjabi Studio Master Narration & Voice Testing Engine.
"""

import os
import sys
import json
import torch
import subprocess
import soundfile as sf
import numpy as np
from pathlib import Path
from transformers import VitsModel, AutoTokenizer

VIRASAT_ROOT = Path(__file__).resolve().parents[2]
BOOK_DIR = VIRASAT_ROOT / "audiobooks" / "sikh_raj_kiven_gia"
BOOK_DIR.mkdir(parents=True, exist_ok=True)

CHAPTER_1_DATA = {
    "book_title": "ਸਿੱਖ ਰਾਜ ਕਿਵੇਂ ਗਿਆ",
    "author": "ਗਿਆਨੀ ਸੋਹਣ ਸਿੰਘ ਸੀਤਲ",
    "chapter_num": 1,
    "chapter_title": "ਕਾਂਡ ਪਹਿਲਾ: ਸ਼ੇਰੇ-ਪੰਜਾਬ ਦਾ ਅਕਾਲ ਚਲਾਣਾ ਅਤੇ ਲਾਹੌਰ ਦਰਬਾਰ ਉੱਤੇ ਬਿਪਤਾ",
    "sentences": [
        "ਪੁਸਤਕ: ਸਿੱਖ ਰਾਜ ਕਿਵੇਂ ਗਿਆ। ਲੇਖਕ: ਗਿਆਨੀ ਸੋਹਣ ਸਿੰਘ ਸੀਤਲ।",
        "ਕਾਂਡ ਪਹਿਲਾ: ਸ਼ੇਰੇ-ਪੰਜਾਬ ਦਾ ਅਕਾਲ ਚਲਾਣਾ ਅਤੇ ਲਾਹੌਰ ਦਰਬਾਰ ਉੱਤੇ ਬਿਪਤਾ।",
        "ਸਤਾਈ ਜੂਨ ਅਠਾਰਾਂ ਸੌ ਉਨਤਾਲੀ ਈਸਵੀ ਦਾ ਉਹ ਮਨਹੂਸ ਦਿਨ ਸੀ, ਜਦੋਂ ਪੰਜਾਬ ਦੀ ਕਿਸਮਤ ਦਾ ਸੂਰਜ ਅਸਤ ਹੋ ਗਿਆ।",
        "ਸ਼ੇਰੇ-ਪੰਜਾਬ ਮਹਾਰਾਜਾ ਰਣਜੀਤ ਸਿੰਘ ਜੀ ਨੇ ਲਾਹੌਰ ਦੇ ਕਿਲ੍ਹੇ ਵਿੱਚ ਆਖ਼ਰੀ ਸੁਆਸ ਲਏ।",
        "ਇਸ ਖ਼ਬਰ ਨਾਲ ਸਾਰੇ ਪੰਜਾਬ ਵਿੱਚ ਕਹਿਰਾਮ ਮੱਚ ਗਿਆ ਅਤੇ ਹਰ ਇੱਕ ਅੱਖ ਵਿੱਚੋਂ ਹੰਝੂ ਵਹਿ ਤੁਰੇ।",
        "ਮਹਾਰਾਜਾ ਰਣਜੀਤ ਸਿੰਘ ਜੀ ਨੇ ਚਾਲੀ ਸਾਲ ਪੰਜਾਬ ਉੱਤੇ ਅਜਿਹਾ ਇਨਸਾਫ਼-ਪਸੰਦ ਅਤੇ ਧਰਮ-ਨਿਰਪੱਖ ਰਾਜ ਕੀਤਾ ਸੀ, ਜਿਸ ਵਿੱਚ ਕਿਸੇ ਨੂੰ ਮੌਤ ਦੀ ਸਜ਼ਾ ਨਹੀਂ ਸੀ ਦਿੱਤੀ ਗਈ।",
        "ਪਰ ਮਹਾਰਾਜੇ ਦੇ ਅੱਖਾਂ ਮੀਟਣ ਦੀ ਦੇਰ ਸੀ ਕਿ ਲਾਹੌਰ ਦਰਬਾਰ ਵਿੱਚ ਗ਼ੱਦਾਰਾਂ ਅਤੇ ਸਾਜ਼ਿਸ਼ੀਆਂ ਦੇ ਜਾਲ ਵਿਛਣੇ ਸ਼ੁਰੂ ਹੋ ਗਏ।",
        "ਡੋਗਰਾ ਭਰਾਵਾਂ ਅਤੇ ਅੰਗਰੇਜ਼ੀ ਹਕੂਮਤ ਦੀਆਂ ਨਜ਼ਰਾਂ ਪੰਜਾਬ ਦੀ ਸੁਤੰਤਰਤਾ ਅਤੇ ਖ਼ਾਲਸਾ ਰਾਜ ਦੇ ਖ਼ਜ਼ਾਨਿਆਂ ਉੱਤੇ ਟਿਕੀਆਂ ਹੋਈਆਂ ਸਨ।",
        "ਗਿਆਨੀ ਸੋਹਣ ਸਿੰਘ ਸੀਤਲ ਜੀ ਲਿਖਦੇ ਹਨ ਕਿ ਪੰਜਾਬੀਆਂ ਨੇ ਦੁਸ਼ਮਣਾਂ ਦੀਆਂ ਤਲਵਾਰਾਂ ਅੱਗੇ ਕਦੇ ਹਾਰ ਨਹੀਂ ਸੀ ਮੰਨੀ, ਪਰ ਅੰਦਰੂਨੀ ਸਾਜ਼ਿਸ਼ਾਂ ਅਤੇ ਗ਼ੱਦਾਰੀ ਨੇ ਸਿੱਖ ਰਾਜ ਦੀਆਂ ਜੜ੍ਹਾਂ ਹਿਲਾ ਦਿੱਤੀਆਂ।",
        "ਇਹ ਉਸ ਦਰਦਨਾਕ ਇਤਿਹਾਸ ਦੀ ਸ਼ੁਰੂਆਤ ਹੈ, ਜਿਸ ਨੇ ਅਣਖੀ ਖ਼ਾਲਸਾ ਫ਼ੌਜਾਂ ਅਤੇ ਪੰਜਾਬ ਦੀ ਪ੍ਰਭੂਸੱਤਾ ਨੂੰ ਦਾਅ ਉੱਤੇ ਲਾ ਦਿੱਤਾ ਸੀ।"
    ]
}

def produce_and_play():
    print("=======================================================================")
    print("☬ Amrit Virasat — Producing 'ਸਿੱਖ ਰਾਜ ਕਿਵੇਂ ਗਿਆ' (ਕਾਂਡ ੧)")
    print(f"📖 ਲੇਖਕ: {CHAPTER_1_DATA['author']}")
    print("=======================================================================\n")

    model_id = "facebook/mms-tts-pan"
    print("🧠 Loading Neural Acoustic Voice Engine...")
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = VitsModel.from_pretrained(model_id)
    sr = model.config.sampling_rate

    raw_wav_path = BOOK_DIR / "chapter_01_raw.wav"
    master_wav_path = BOOK_DIR / "Sikh_Raj_Kiven_Gia_Chapter_01_Studio_Master.wav"
    master_mp3_path = BOOK_DIR / "Sikh_Raj_Kiven_Gia_Chapter_01_Studio_Master.mp3"

    print(f"🎙️ Synthesizing Chapter 1 ({len(CHAPTER_1_DATA['sentences'])} historical sentences)...")
    audio_chunks = []

    for idx, sent in enumerate(CHAPTER_1_DATA["sentences"]):
        print(f"   [{idx+1}/{len(CHAPTER_1_DATA['sentences'])}] {sent}")
        inputs = tokenizer(sent, return_tensors="pt")
        with torch.no_grad():
            waveform = model(**inputs).waveform.squeeze().cpu().numpy()

        # Subtle pause between historical sentences (0.45s)
        pause = np.zeros(int(sr * 0.45), dtype=np.float32)
        audio_chunks.append(waveform)
        audio_chunks.append(pause)

    full_raw = np.concatenate(audio_chunks)
    sf.write(str(raw_wav_path), full_raw, sr)

    # Apply Virasat Historic Warmth EQ & 24kHz HD Dynamics
    print("\n🎛️ Applying Amrit Virasat Studio Mastering (Presence EQ & 24kHz HD Dynamics)...")
    subprocess.run([
        "ffmpeg", "-y", "-i", str(raw_wav_path),
        "-ar", "24000",
        "-filter:a", "highpass=f=60,lowpass=f=9200,equalizer=f=2800:width_type=o:w=1:g=2.5,dynaudnorm=f=130:g=13",
        str(master_wav_path)
    ], capture_output=True, check=True)

    # Export MP3
    subprocess.run([
        "ffmpeg", "-y", "-i", str(master_wav_path),
        "-b:a", "192k",
        str(master_mp3_path)
    ], capture_output=True, check=True)

    if raw_wav_path.exists():
        raw_wav_path.unlink()

    data, fs = sf.read(str(master_wav_path))
    dur_sec = len(data) / fs

    print("\n=======================================================================")
    print("🎉 'ਸਿੱਖ ਰਾਜ ਕਿਵੇਂ ਗਿਆ' (ਕਾਂਡ ੧) ਸਫਲਤਾਪੂਰਵਕ ਮਾਸਟਰ ਹੋ ਗਿਆ ਹੈ!")
    print(f"📁 Master WAV: {master_wav_path} ({dur_sec:.1f}s | 24,000 Hz HD)")
    print(f"📁 Master MP3: {master_mp3_path}")
    print("=======================================================================\n")

    # Play out loud on Mac speakers
    print("🔊 Playing Chapter 1 Live on Mac speakers...")
    subprocess.run(["afplay", str(master_wav_path)])
    print("✅ Live Playback Completed!")

if __name__ == "__main__":
    produce_and_play()
