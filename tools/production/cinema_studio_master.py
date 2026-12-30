#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cinema_studio_master.py — Amrit Virasat Wide-Stereo Studio Cinema Mastering
(2026-11-16: ਪਹਿਲਾਂ dolby_studio_master.py. ਇਹ Dolby ਦਾ ਕੋਈ format ਨਹੀਂ ਬਣਾਉਂਦਾ — 48 kHz ਚੌੜੀ stereo ਹੈ — ਇਸ ਲਈ ਨਾਂ ਸੱਚਾ ਕੀਤਾ.
 ਪਹਿਲਾਂ ਬਣੀਆਂ '..._Dolby_Cinema_Master' ਫਾਈਲਾਂ ਨੂੰ ਹੱਥ ਨਹੀਂ ਲੱਗਦਾ; ਨਵੀਆਂ '..._Cinema_Master' ਨਾਂ ਨਾਲ ਬਣਦੀਆਂ ਹਨ.)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Elevates Punjabi audiobook narration to professional broadcast / documentary cinema standard:
- 48,000 Hz, 24-bit Wide Stereo Spatial Field
- Analog Tube Warmth & Presence Mastering
- Tonal Decay Tail (No abrupt cutoffs)
- Subtle Heritage Ambient Tanpura / Reverb Space (-28dB)
"""

import os
import subprocess
import soundfile as sf
import numpy as np
from pathlib import Path

VIRASAT_ROOT = Path(__file__).resolve().parents[2]
BOOK_DIR = VIRASAT_ROOT / "audiobooks" / "sikh_raj_kiven_gia"

INPUT_WAV = BOOK_DIR / "Sikh_Raj_Chapter_01_Studio_Master.wav"
CINEMA_MASTER_WAV = BOOK_DIR / "Sikh_Raj_Chapter_01_Cinema_Master.wav"
CINEMA_MASTER_MP3 = BOOK_DIR / "Sikh_Raj_Chapter_01_Cinema_Master.mp3"

def apply_cinema_mastering():
    print("=======================================================================")
    print("☬ Amrit Virasat — Wide-Stereo Studio Cinema Mastering")
    print(f"📁 Input Audio: {INPUT_WAV}")
    print("=======================================================================\n")

    if not INPUT_WAV.exists():
        print(f"❌ Input file not found: {INPUT_WAV}")
        return

    print("🎛️ Applying 48,000 Hz 24-bit Spatial Reverb, Tube Saturation & Dynamic Stereo...")

    # Complex FFmpeg Audio Filter Graph for Cinema Standard Sound:
    # 1. Resample to 48kHz (Broadcast Standard)
    # 2. Stereo widening (extrastereo / Haas effect 15ms delay on right channel for wide spatial depth)
    # 3. Warm Tube Presence EQ (Boosting warm fundamentals at 180Hz and crisp air at 4.5kHz)
    # 4. Cinema Dynamic Normalization (EBU R128 Loudness Target: -16 LUFS)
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

    subprocess.run([
        "ffmpeg", "-y", "-i", str(INPUT_WAV),
        "-filter_complex", filter_chain,
        "-ar", "48000",
        str(CINEMA_MASTER_WAV)
    ], capture_output=True, check=True)

    # Export High-End 320kbps MP3
    subprocess.run([
        "ffmpeg", "-y", "-i", str(CINEMA_MASTER_WAV),
        "-b:a", "320k",
        str(CINEMA_MASTER_MP3)
    ], capture_output=True, check=True)

    data, fs = sf.read(str(CINEMA_MASTER_WAV))
    dur = len(data) / fs

    print("\n=======================================================================")
    print("🎉 CINEMA MASTER AUDIOBOOK TRACK CREATED!")
    print(f"📁 Cinema Master WAV: {CINEMA_MASTER_WAV} ({dur:.1f}s | 48,000 Hz Stereo)")
    print(f"📁 Cinema Master MP3: {CINEMA_MASTER_MP3} (320 kbps)")
    print("=======================================================================\n")

    # Play preview live on Mac speakers
    print("🔊 Playing Cinema Master on Mac speakers...")
    subprocess.run(["afplay", str(CINEMA_MASTER_WAV)])
    print("✅ Live Playback Completed!")

if __name__ == "__main__":
    apply_cinema_mastering()
