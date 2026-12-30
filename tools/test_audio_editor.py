# -*- coding: utf-8 -*-
"""
test_audio_editor.py — ✂️ Audio Editor (v2) ਦਾ ਅਸਲ ਟੈਸਟ: ਹਰ ਕੰਮ ਮਾਪ ਕੇ (ਲੰਬਾਈ, dB, ਸੁਰ, ਚੈਨਲ)
ਚਲਾਓ:  .venv/bin/python tools/test_audio_editor.py      (ਲਗਭਗ 30 ਸਕਿੰਟ)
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

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from audio_editor import AudioEditor, FFMPEG

SR = 44100
OK = FAIL = 0


def check(cond, msg):
    global OK, FAIL
    print(("  ✅ " if cond else "  ❌ ") + msg)
    OK += bool(cond)
    FAIL += (not cond)


def tone(f, sec, amp=0.3):
    t = np.arange(int(SR * sec)) / SR
    return (amp * np.sin(2 * np.pi * f * t)).astype(np.float32)


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.asarray(x, np.float64) ** 2)) + 1e-12)


def band_db(x, f, sr=SR):
    x = x if x.ndim == 1 else x.mean(axis=1)
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    fr = np.fft.rfftfreq(len(x), 1 / sr)
    return 20 * np.log10(X[(fr > f * 0.97) & (fr < f * 1.03)].max() + 1e-12)


def peak_hz(x, sr=SR):
    x = x if x.ndim == 1 else x.mean(axis=1)
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return np.fft.rfftfreq(len(x), 1 / sr)[np.argmax(X)]


def dur(path):
    return float(subprocess.run([FFMPEG.replace("ffmpeg", "ffprobe"), "-v", "error", "-show_entries",
                                 "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout)


def main():
    t0 = time.time()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        st = np.stack([tone(440, 6), tone(660, 6, 0.2)], axis=1)
        src = td / "stereo.wav"
        sf.write(src, st, SR)

        print("1. ਲੋਡ, ਕੱਟ, ਕਲਿੱਪਬੋਰਡ")
        ed = AudioEditor().load(str(src))
        check(ed.channels == 2 and abs(ed.duration - 6) < 0.01, f"stereo ਲੋਡ: {ed.channels} ਚੈਨਲ, {ed.duration:.2f}s")
        check(abs(peak_hz(ed.audio[:, 0]) - 440) < 3 and abs(peak_hz(ed.audio[:, 1]) - 660) < 3,
              "ਖੱਬਾ 440 Hz, ਸੱਜਾ 660 Hz (ਚੈਨਲ ਵੱਖਰੇ ਰਹੇ)")
        ed.trim(1, 5)
        check(abs(ed.duration - 4) < 0.01, f"trim 1-5 → {ed.duration:.2f}s")
        ed.cut(1, 2)
        check(abs(ed.duration - 3) < 0.01 and AudioEditor.clipboard is not None, "cut 1-2 → 3s, ਕਲਿੱਪਬੋਰਡ ਵਿੱਚ")
        ed.paste(0)
        check(abs(ed.duration - 4) < 0.01, "paste ਸ਼ੁਰੂ ਵਿੱਚ → 4s")
        ed.insert_silence(2, 1.5)
        check(abs(ed.duration - 5.5) < 0.01 and db(ed.audio[int(2.1 * SR):int(3.4 * SR)]) < -100,
              "1.5s ਚੁੱਪ ਪਾਈ")
        ed.delete(2, 3.5)
        check(abs(ed.duration - 4) < 0.01, "delete → 4s")
        ed.undo()
        check(abs(ed.duration - 5.5) < 0.01, "undo → 5.5s ਵਾਪਸ")
        ed.redo()
        check(abs(ed.duration - 4) < 0.01, "redo → 4s")

        print("\n2. ਆਵਾਜ਼ ਦੀ ਉੱਚਾਈ")
        ed = AudioEditor().load_array(tone(440, 6), SR)
        before_in, before_out = db(ed.audio[SR:2 * SR]), db(ed.audio[4 * SR:5 * SR])
        ed.gain_db(6, start=1, end=3)
        check(abs(db(ed.audio[int(1.1 * SR):int(2.9 * SR)]) - before_in - 6) < 0.3 and
              abs(db(ed.audio[4 * SR:5 * SR]) - before_out) < 0.05, "+6 dB ਸਿਰਫ਼ ਚੁਣੇ ਹਿੱਸੇ (1-3s) ਉੱਤੇ")
        ed.normalize(-1)
        check(abs(20 * np.log10(np.max(np.abs(ed.audio))) + 1) < 0.05, "peak → -1 dBFS")
        ed = AudioEditor().load_array(tone(440, 6, 0.05), SR)
        ed.loudness("youtube")
        lufs = ed.measure_lufs()
        check(lufs is not None and abs(lufs + 14) < 1.0 and np.max(np.abs(ed.audio)) <= 10 ** (-1 / 20) + 1e-4,
              f"YouTube ਉੱਚਾਈ: {lufs} LUFS, peak {20 * np.log10(np.max(np.abs(ed.audio))):.2f} dB")
        dyn = np.concatenate([tone(440, 1, 0.9), tone(440, 1, 0.05), tone(440, 1, 0.9)])
        ed = AudioEditor().load_array(dyn, SR)
        spread0 = db(dyn[:SR]) - db(dyn[SR:2 * SR])
        ed.compressor(-24, 4, makeup_db=0)
        spread1 = db(ed.audio[:SR]) - db(ed.audio[SR:2 * SR])
        check(spread1 < spread0 - 8, f"compressor: ਉੱਚੇ-ਨੀਵੇਂ ਦਾ ਫ਼ਰਕ {spread0:.0f} → {spread1:.0f} dB")
        ed = AudioEditor().load_array(tone(440, 3) * 3, SR)
        ed.limiter(-1)
        check(np.max(np.abs(ed.audio)) <= 10 ** (-1 / 20) + 1e-4, "limiter: ਕੋਈ ਨਮੂਨਾ -1 dB ਤੋਂ ਉੱਪਰ ਨਹੀਂ")
        ed = AudioEditor().load_array(tone(440, 4), SR)
        ed.fade(1, 1)
        check(db(ed.audio[:int(0.1 * SR)]) < db(ed.audio[2 * SR:3 * SR]) - 15, "fade in/out")

        print("\n3. EQ, ਸਫ਼ਾਈ, ਸੁਰ")
        mix = tone(60, 4) + tone(1000, 4) + tone(3000, 4, 0.1)
        ed = AudioEditor().load_array(mix, SR)
        b60, b1k, b3k = band_db(mix, 60), band_db(mix, 1000), band_db(mix, 3000)
        ed.eq(low_cut=200, presence_db=6)
        a = ed.audio
        check(band_db(a, 60) < b60 - 12 and abs(band_db(a, 1000) - b1k) < 1.5 and band_db(a, 3000) - b3k > 4,
              f"EQ: 60 Hz {band_db(a, 60) - b60:+.0f} dB, 1 kHz {band_db(a, 1000) - b1k:+.1f}, "
              f"3 kHz {band_db(a, 3000) - b3k:+.1f} dB")
        rng = np.random.default_rng(1)
        clean = np.concatenate([np.zeros(SR), tone(440, 3), np.zeros(SR)])
        noisy = (clean + 0.03 * rng.standard_normal(len(clean))).astype(np.float32)
        ed = AudioEditor().load_array(noisy, SR)
        ed.denoise(0.9)
        n0, n1 = db(noisy[:int(0.9 * SR)]), db(ed.audio[:int(0.9 * SR)])
        check(n1 < n0 - 6 and abs(band_db(ed.audio, 440) - band_db(clean, 440)) < 3,
              f"ਸ਼ੋਰ ਸਫ਼ਾਈ ({getattr(ed, 'last_engine', '')}): ਚੁੱਪ ਵਿੱਚ ਸ਼ੋਰ {n0:.0f} → {n1:.0f} dB, ਟੋਨ ਸਲਾਮਤ")
        hum = sum(0.05 / h * np.sin(2 * np.pi * 50 * h * np.arange(4 * SR) / SR + h) for h in range(1, 6))
        voice = tone(220, 4, 0.2) * (np.sin(2 * np.pi * 1.3 * np.arange(4 * SR) / SR) > 0)
        ed = AudioEditor().load_array((voice + hum).astype(np.float32), SR)
        ed.remove_hum()
        check(band_db(ed.audio, 50) < band_db(voice + hum, 50) - 15 and
              abs(band_db(ed.audio, 220) - band_db(voice, 220)) < 2,
              f"ਗੂੰਜ ਹਟਾਈ: {ed.last_hum_report.get('notched', 0)} notches, 220 Hz ਆਵਾਜ਼ ਸਲਾਮਤ")
        ed = AudioEditor().load_array(tone(440, 4), SR)
        ed.change_speed(2.0)
        check(abs(ed.duration - 2) < 0.05 and abs(peak_hz(ed.audio) - 440) < 6,
              f"ਰਫ਼ਤਾਰ 2×: {ed.duration:.2f}s, ਸੁਰ {peak_hz(ed.audio):.0f} Hz (ਉਹੀ)")
        ed = AudioEditor().load_array(tone(440, 3), SR)
        ed.change_pitch(12)
        check(abs(peak_hz(ed.audio) - 880) < 10 and abs(ed.duration - 3) < 0.01,
              f"ਸੁਰ +12: {peak_hz(ed.audio):.0f} Hz, ਲੰਬਾਈ ਉਹੀ")

        print("\n4. ਪ੍ਰਭਾਵ, ਚੈਨਲ, ਮਿਲਾਉਣਾ")
        click = np.zeros(2 * SR, np.float32)
        click[:200] = 0.8
        ed = AudioEditor().load_array(click, SR)
        ed.add_reverb(0.5, 1.0)
        check(db(ed.audio[int(0.3 * SR):int(0.6 * SR)]) > -70, "reverb: ਆਵਾਜ਼ ਤੋਂ ਬਾਅਦ ਗੂੰਜ ਦੀ ਪੂਛ")
        ramp = np.linspace(0, 1, SR, dtype=np.float32)
        ed = AudioEditor().load_array(ramp, SR)
        ed.reverse()
        check(ed.audio[0] > 0.99 and ed.audio[-1] < 0.01, "reverse")
        ed = AudioEditor().load_array(tone(440, 2), SR)
        ed.pan(-1.0)
        check(ed.channels == 2 and db(ed.audio[:, 1]) < -60 and db(ed.audio[:, 0]) > -20, "pan ਪੂਰਾ ਖੱਬੇ")
        ed.to_mono()
        check(ed.channels == 1, "mono ਬਣਾਇਆ")
        bg = td / "tanpura.wav"
        sf.write(bg, tone(147, 1, 0.1), SR)
        ed = AudioEditor().load_array(tone(440, 6, 0.2), SR)
        ed.mix_in(str(bg), 2.0, gain_db=-6, loop=True)
        check(band_db(ed.audio[int(2.2 * SR):], 147) > band_db(ed.audio[:int(1.8 * SR)], 147) + 30 and
              abs(ed.duration - 6) < 0.01, "ਪਿਛੋਕੜ (ਤਾਨਪੁਰਾ) 2s ਤੋਂ ਦੁਹਰਾ ਕੇ ਮਿਲਾਇਆ")
        talk = np.concatenate([tone(300, 1), np.zeros(2 * SR), tone(300, 1), np.zeros(int(0.2 * SR)), tone(300, 1)])
        ed = AudioEditor().load_array(talk.astype(np.float32), SR)
        regions = ed.silent_regions(-40, 0.5)
        ed.remove_silence(-40, 0.5, keep_sec=0.2)
        check(len(regions) == 1 and abs(ed.duration - (len(talk) / SR - 1.8)) < 0.1,
              f"ਲੰਬੀ ਚੁੱਪ ਛੋਟੀ ਕੀਤੀ (ਛੋਟੀ ਰਹਿਣ ਦਿੱਤੀ): {len(talk) / SR:.1f} → {ed.duration:.1f}s")

        print("\n5. ਸੇਵ")
        ed = AudioEditor().load(str(src))
        for ext in (".wav", ".mp3", ".flac", ".m4a", ".ogg"):
            out = ed.export(str(td / f"o{ext}"))
            check(abs(dur(out) - 6) < 0.1, f"{ext} → {dur(out):.2f}s")
        out = ed.export(str(td / "part.mp3"), start=1, end=3)
        check(abs(dur(out) - 2) < 0.1, "ਸਿਰਫ਼ ਹਿੱਸਾ (1-3s) ਸੇਵ")
        out = ed.export(str(td / "low.wav"), sr=22050)
        info = sf.info(out)
        check(info.samplerate == 22050 and info.channels == 2, "ਨਵਾਂ sample-rate 22050, stereo ਸਲਾਮਤ")
        print("  ", json.dumps(ed.info(), ensure_ascii=False))

    print(f"\n{OK}/{OK + FAIL} ਠੀਕ · {time.time() - t0:.0f}s")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
