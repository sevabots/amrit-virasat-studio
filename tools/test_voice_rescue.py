# -*- coding: utf-8 -*-
"""
test_voice_rescue.py — 🎙 ਆਵਾਜ਼ ਬਚਾਓ + 🎚 ਉੱਚਾਈ: ਹਰ ਕਦਮ ਪਤਾ-ਜਵਾਬ ਵਾਲੀ "ਪੁਰਾਣੀ recording" ਉੱਤੇ ਮਾਪ ਕੇ.

ਨਕਲੀ ਪੁਰਾਣੀ recording = ਗਾਇਕ + ਹਾਰਮੋਨੀਅਮ/ਤਾਨਪੁਰਾ/ਤਬਲਾ + ਸ਼ੋਰ (hiss) + 50 Hz ਗੂੰਜ + ਰਿਕਾਰਡ ਦੀ ਤਿੜਕ.
ਅਸਲ ਸਾਫ਼ ਆਵਾਜ਼ ਪਤਾ ਹੈ, ਇਸ ਲਈ ਹਰ ਸੁਧਾਰ dB ਵਿੱਚ ਮਾਪਿਆ ਜਾਂਦਾ ਹੈ.

ਚਲਾਓ:  .venv/bin/python tools/test_voice_rescue.py          (~1-2 ਮਿੰਟ, ਬਿਨਾਂ AI)
        AMRIT_TEST_AI=1 … → BS-Roformer ਵੀ (ਜੇ ਲੱਗਾ ਹੈ; model ਡਾਊਨਲੋਡ ~600 MB)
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

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import loudness as L
import voice_rescue as vr
from audio_repair import si_sdr

SR = 44100
OK = FAIL = 0


def check(cond, msg):
    global OK, FAIL
    print(("  ✅ " if cond else "  ❌ ") + msg)
    OK += bool(cond)
    FAIL += (not cond)


def make_old_recording(seconds=20, seed=7):
    """→ (ਗੰਦੀ recording, ਸਾਫ਼ ਆਵਾਜ਼, ਸਾਫ਼ ਸੰਗੀਤ, clicks ਦੀਆਂ ਥਾਵਾਂ). ਸਭ (n, 2)."""
    sys.path.insert(0, os.path.join(amrit_paths.ROOT, "tools"))
    import test_stem_splitter as T
    song, parts, truth = T.make_song(seconds, seed=3)
    voice = parts["voice"].T.astype(np.float64)
    rng = np.random.default_rng(seed)
    n = voice.shape[0]
    t = np.arange(n) / SR
    # ਤਬਲਾ/ਢੋਲ ਮਨੁੱਖੀ ਹੱਥ ਵਾਂਗ (±15 ms) — ਮਸ਼ੀਨੀ loop ਦੀਆਂ ਪੱਕੀਆਂ ਲਕੀਰਾਂ ਗੂੰਜ ਵਰਗੀਆਂ ਲੱਗਦੀਆਂ
    drums = np.zeros(n)
    for k in range(int(seconds / 0.3)):
        a_ = int((k * 0.3 + rng.uniform(-0.015, 0.015)) * SR)
        if a_ < 0 or a_ >= n - SR // 4:
            continue
        seg = np.arange(SR // 4) / SR
        if k % 2 == 0:
            drums[a_:a_ + len(seg)] += 0.5 * np.exp(-seg * 25) * np.sin(2 * np.pi * (55 + 60 * np.exp(-seg * 40)) * seg)
        else:
            drums[a_:a_ + len(seg)] += 0.18 * np.exp(-seg * 45) * (np.sin(2 * np.pi * 520 * seg) + 0.6 * rng.standard_normal(len(seg)))
    music = parts["music"].T.astype(np.float64) + np.stack([0.9 * drums, drums], 1)
    hiss = 0.006 * rng.standard_normal((n, 2))
    hum = (0.02 * np.sin(2 * np.pi * 50 * t) + 0.01 * np.sin(2 * np.pi * 100 * t) +
           0.006 * np.sin(2 * np.pi * 150 * t))[:, None] * np.ones((1, 2))
    clicks = np.zeros((n, 2))
    pos = np.sort(rng.choice(np.arange(SR, n - SR), size=int(seconds * 8), replace=False))
    for p in pos:                                            # 1-3 sample ਦੇ ਤਿੱਖੇ ਝਟਕੇ
        w = rng.integers(1, 4)
        clicks[p:p + w] += rng.choice([-1, 1]) * rng.uniform(0.15, 0.4)
    dirty = voice + music + hiss + hum + clicks
    return dirty.astype(np.float32), voice.astype(np.float32), music.astype(np.float32), pos


VOWELS = {                                                   # ਮਰਦਾਨਾ ਆਵਾਜ਼ ਦੇ formants (Hz)
    "ਆ": (730, 1090, 2440, 3400, 4500), "ਈ": (270, 2290, 3010, 3400, 4500), "ਊ": (300, 870, 2240, 3400, 4500),
    "ਏ": (530, 1840, 2480, 3400, 4500), "ਓ": (570, 840, 2410, 3400, 4500)}


def formant_voice(seconds=10, seed=11, sa=196.0):
    """
    ਮਨੁੱਖੀ ਆਵਾਜ਼ ਵਰਗੀ ਗਾਇਕੀ (source-filter): ਗਲੇ ਦੀ ਧੜਕਣ (harmonics, -12 dB/octave) → 5 formants
    (ਆ ਈ ਊ ਏ ਓ), ਕੁਦਰਤੀ vibrato, jitter, ਸਾਹ, ਸੁਰਾਂ ਵਿਚਕਾਰ ਮੀਂਡ. AI (BS-Roformer) ਇਸਨੂੰ 'ਆਵਾਜ਼' ਪਛਾਣਦਾ ਹੈ;
    ਸਾਦੀ harmonic ਧੁਨ ਨੂੰ ਉਹ ਸਾਜ਼ ਸਮਝਦਾ ਸੀ (ਮਾਪਿਆ). ਮੋੜਦਾ (n, 2).
    """
    from scipy.signal import lfilter
    rng = np.random.default_rng(seed)
    n = int(SR * seconds)
    out = np.zeros(n)
    pos, idx, prev = 0.5, 3, None
    vk = list(VOWELS)
    while pos < seconds - 0.8:
        dur = float(rng.choice([0.5, 0.7, 0.9]))
        idx = int(np.clip(idx + rng.choice([-2, -1, 1, 1, 2]), 0, 7))
        f = sa * 2 ** ([0, 2, 4, 5, 7, 9, 11, 12][idx] / 12)
        a, b = int(pos * SR), int((pos + dur) * SR)
        tt = np.arange(b - a) / SR
        start_f = prev or f
        glide = start_f + (f - start_f) * np.minimum(1, tt / 0.06)              # ਮੀਂਡ
        jit = np.cumsum(rng.standard_normal(len(tt))) * 2e-5
        f0 = glide * (1 + 0.012 * np.sin(2 * np.pi * 5.3 * tt + rng.uniform(0, 6)) * np.minimum(1, tt / 0.25)) * (1 + jit)
        ph = 2 * np.pi * np.cumsum(f0) / SR
        src = sum((1 / h ** 1.15) * np.sin(h * ph) for h in range(1, int(4500 / f) + 1))
        src += 0.03 * rng.standard_normal(len(tt))                              # ਸਾਹ
        y = np.zeros_like(src)
        fm = VOWELS[vk[int(rng.integers(len(vk)))]]
        z = src.copy()
        for F, B in zip(fm, (80, 90, 120, 150, 200)):                           # formant resonators (parallel)
            r = np.exp(-np.pi * B / SR)
            th = 2 * np.pi * F / SR
            y += lfilter([1 - r], [1, -2 * r * np.cos(th), r * r], z) * (1.0 if F < 1200 else 0.6)
        env = np.minimum(1, tt / 0.04) * np.minimum(1, (dur - tt) / 0.06)
        if rng.random() < 0.4:                                                  # ਵਿਅੰਜਨ ਦੀ ਸ਼ੂਕ ('ਸ')
            k = int(0.05 * SR)
            y[:k] += 0.4 * rng.standard_normal(k) * np.hanning(2 * k)[:k] * np.std(y)
        out[a:b] += y * env
        prev = f
        pos += dur + (0.2 if rng.random() < 0.3 else 0.0)
    out = 0.15 * out / (np.abs(out).max() + 1e-9)
    return np.stack([out, out], 1).astype(np.float32)


def band_db(x, f, sr=SR, bw=2.0):
    """ਇੱਕ ਆਵਿਰਤੀ ਦੇ ਆਲੇ-ਦੁਆਲੇ ਦੀ ਤਾਕਤ (dB)."""
    m = x.mean(1) if x.ndim > 1 else x
    S = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2
    fr = np.fft.rfftfreq(len(m), 1 / sr)
    return 10 * np.log10(S[(fr > f - bw) & (fr < f + bw)].sum() + 1e-20)


def main():
    t0 = time.time()
    ai = os.environ.get("AMRIT_TEST_AI") == "1" and vr.ai_python()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        dirty, voice, music, click_pos = make_old_recording()
        src = td / "ਪੁਰਾਣੀ_recording.wav"
        vr.save(src, dirty, bits=0)

        # ── 1. ਉੱਚਾਈ ਦਾ ਮਾਪ ──
        print("1. ਉੱਚਾਈ ਮਾਪ (BS.1770) ਅਤੇ master")
        y = dirty.astype(np.float64)
        ours = L.lufs(y, SR)
        try:
            import pyloudnorm as pyln
            ref = pyln.Meter(SR).integrated_loudness(y)
            check(abs(ours - ref) < 0.2, f"LUFS ਸਾਡਾ {ours:.2f} = pyloudnorm {ref:.2f}")
        except ImportError:
            print("     (pyloudnorm ਨਹੀਂ — ffmpeg ਨਾਲ ਹੀ ਮਿਲਾਇਆ)")
        m, rep = L.master(y * 0.2, SR, -14, -1)
        p = td / "m.wav"
        vr.save(p, m, bits=0)
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"],
                           capture_output=True, text=True)
        ffI = next(float(ln.split()[1]) for ln in reversed(r.stderr.splitlines()) if ln.strip().startswith("I:"))
        ffP = next(float(ln.split()[1]) for ln in reversed(r.stderr.splitlines()) if ln.strip().startswith("Peak:"))
        check(abs(ffI + 14) <= 0.3 and ffP <= -0.9, f"master → ffmpeg ਮਾਪ: {ffI} LUFS, true peak {ffP} dBTP (ਟੀਚਾ -14 / ≤ -1)")

        # ── 2. ਹਰ ਕਦਮ ਵੱਖਰਾ ──
        print("\n2. ਸਫ਼ਾਈ ਦੇ ਕਦਮ (ਹਰ ਇੱਕ ਮਾਪ ਕੇ)")
        x = (voice + 0.02 * np.sin(2 * np.pi * 50 * np.arange(len(voice)) / SR)[:, None]).astype(np.float32)
        h0, v0 = band_db(x, 50), band_db(x, 196)
        xc, hrep = vr.dehum(x)
        h1, v1 = band_db(xc, 50), band_db(xc, 196)
        check(h0 - h1 > 20 and abs(v0 - v1) < 0.5, f"ਗੂੰਜ 50 Hz: {h0 - h1:.0f} dB ਘਟੀ, ਗਾਇਕੀ (196 Hz) {v1 - v0:+.2f} dB ({hrep['notched']} ਲਕੀਰਾਂ)")
        xc, hrep = vr.dehum(voice)
        check(hrep["notched"] == 0 and np.allclose(xc, voice), "ਗੂੰਜ ਨਾ ਹੋਵੇ ਤਾਂ ਕੁਝ ਨਹੀਂ ਬਦਲਿਆ")

        clicked = voice.copy()
        rng = np.random.default_rng(1)
        cp = np.sort(rng.choice(np.arange(SR, len(voice) - SR), 120, replace=False))
        for p_ in cp:
            clicked[p_:p_ + 2] += 0.3
        fixed, n = vr.declick(clicked)
        e0 = 10 * np.log10(np.sum((clicked - voice) ** 2))
        e1 = 10 * np.log10(np.sum((fixed - voice) ** 2) + 1e-20)
        check(n >= 0.8 * len(cp) and e0 - e1 > 15,
              f"ਤਿੜਕ: {len(cp)} ਪਾਈਆਂ, {n} ਲੱਭੀਆਂ; ਗ਼ਲਤੀ {e0 - e1:.0f} dB ਘਟੀ")
        clean_fix, n_false = vr.declick(voice + (music * 0.6))
        check(n_false <= 10, f"ਸਾਫ਼ ਗੀਤ ਉੱਤੇ ਗ਼ਲਤ 'ਤਿੜਕ' ਨਹੀਂ ਲੱਭੀ ({n_false} / 20 s; ਤਬਲਾ ਤੇ ਬੋਲ ਬਚੇ)")

        bleed = (voice + 0.03 * music).astype(np.float32)
        g, pct = vr.gate(bleed)
        quiet = np.abs(voice).mean(1) < 1e-4
        loud = np.abs(voice).mean(1) > 0.05
        fr = SR // 100                                                # 10 ms ਟੁਕੜੇ
        k = len(bleed) // fr
        e0 = np.mean(bleed[:k * fr].reshape(k, fr, 2) ** 2, axis=(1, 2)) + 1e-20
        e1 = np.mean(g[:k * fr].reshape(k, fr, 2) ** 2, axis=(1, 2)) + 1e-20
        qf = quiet[:k * fr].reshape(k, fr).all(1)
        lf = loud[:k * fr].reshape(k, fr).all(1)
        red_q = float(np.median(10 * np.log10(e0[qf] / e1[qf])))
        red_l = 10 * np.log10(np.mean(bleed[loud] ** 2) / np.mean(g[loud] ** 2))
        check(red_q > 6 and red_l < 1.0, f"gate: ਖ਼ਾਲੀ ਥਾਵਾਂ ਵਿੱਚ ਬਚਿਆ ਸੰਗੀਤ {red_q:.1f} dB ਨੀਵਾਂ (ਸਮੇਂ ਦਾ median), "
              f"ਬੋਲ {red_l:.2f} dB ({pct}% ਸਮਾਂ)")

        # ── 3. ਪੂਰਾ ਰਾਹ: ਸਿਰਫ਼ ਆਵਾਜ਼ ──
        # ਹੁਣ ਮੂਲ (DEFAULTS) 'ਸ਼ੁੱਧ' ਹਨ — ਕੁਝ ਨਹੀਂ ਬਦਲਦਾ (c92c214). ਇਹ ਟੈਸਟ ਪੂਰੀ ਸਫ਼ਾਈ ਮਾਪਦਾ ਹੈ, ਇਸ ਲਈ ਚੋਣਾਂ ਖੁੱਲ੍ਹ ਕੇ:
        FULL = {"hum": True, "clicks": True, "noise": 0.7, "gate": True, "voice_eq": True,
                "music_noise": 0.3, "target": "streaming"}
        engines = ["basic"]
        for eng in engines:
            print(f"\n3. ਸਿਰਫ਼ ਸਾਫ਼ ਆਵਾਜ਼ — engine {eng}")
            info = vr.rescue(str(src), "ਟੈਸਟ ਗਾਇਕ", "voice", engine=eng, lib=td / "lib", opts=FULL)
            raw = vr.load(info["files"]["voice_raw"])[:len(voice)]
            cl = vr.load(info["files"]["voice_clean"])[:len(voice)]
            s0 = si_sdr(voice.mean(1), dirty.mean(1))
            s1 = si_sdr(voice.mean(1), raw.mean(1))
            s2 = si_sdr(voice.mean(1), cl.mean(1))
            check(s1 > s0 + 3, f"ਆਵਾਜ਼ ਵੱਖ ਹੋਈ: SI-SDR {s0:.1f} → {s1:.1f} dB")
            check(s2 > s1 - 0.5, f"ਸਫ਼ਾਈ ਨੇ ਆਵਾਜ਼ ਨਹੀਂ ਵਿਗਾੜੀ: {s1:.1f} → {s2:.1f} dB ({' · '.join(info['report']['voice_steps'])})")
            rp = info["report"]
            check(rp["before"]["hum_db"] > 6 and rp["final"]["hum_db"] < 3,
                  f"ਗੂੰਜ: ਅਸਲ {rp['before']['hum_db']} dB → ਤਿਆਰ {rp['final']['hum_db']} dB ({rp['pre_steps']})")
            check(rp["voice_after"]["noise_floor_db"] < rp["voice_before"]["noise_floor_db"] - 6,
                  f"ਸ਼ੋਰ-ਫ਼ਰਸ਼: {rp['voice_before']['noise_floor_db']} → {rp['voice_after']['noise_floor_db']} dBFS")
            f = rp["final"]
            check(abs(f["lufs"] + 14) <= 0.5 and f["true_peak"] <= -0.9,
                  f"ਤਿਆਰ ਆਵਾਜ਼: {f['lufs']} LUFS, {f['true_peak']} dBTP (ਮੰਚਾਂ ਲਈ)")
            check(os.path.exists(info["files"].get("voice_master_mp3", "")), "MP3 ਵੀ ਬਣਿਆ")
            print("     " + vr.report_text(info).replace("\n", "\n     "))

        if ai:
            print("\n3b. 🧠 AI (BS-Roformer) — ਮਨੁੱਖੀ ਆਵਾਜ਼ ਵਰਗੀ ਗਾਇਕੀ (formants) + ਸੰਗੀਤ + ਸ਼ੋਰ")
            fv = formant_voice(10)
            n2 = len(fv)
            mus = music[:n2] * 0.8
            rng2 = np.random.default_rng(9)
            mixd = (fv + mus + 0.004 * rng2.standard_normal((n2, 2))).astype(np.float32)
            mp_ = td / "ai_mix.wav"
            vr.save(mp_, mixd, bits=0)
            t1 = time.time()
            info = vr.rescue(str(mp_), "AI ਟੈਸਟ", "voice", engine="roformer", lib=td / "lib_ai", opts=FULL)
            raw = vr.load(info["files"]["voice_raw"])[:n2]
            a0, a1 = si_sdr(fv.mean(1), mixd.mean(1)), si_sdr(fv.mean(1), raw.mean(1))
            basic_v, _, _ = vr.separate(mixd, "basic")
            ab = si_sdr(fv.mean(1), basic_v[:n2].mean(1))
            check(a1 > a0 + 6 and a1 > ab, f"AI ਆਵਾਜ਼ ਵੱਖ: SI-SDR {a0:.1f} → {a1:.1f} dB (ਬਿਨਾਂ-AI ਨਾਲ {ab:.1f} dB) · "
                  f"{time.time() - t1:.0f} s ਇਸ CPU ਤੇ")
            f_ = info["report"]["final"]
            check(abs(f_["lufs"] + 14) <= 0.5, f"AI: ਤਿਆਰ ਆਵਾਜ਼ {f_['lufs']} LUFS")
        silent = np.zeros((SR * 5, 2), np.float32)
        check(vr.voice_missing(silent, dirty[:SR * 5]) and not vr.voice_missing(voice[:SR * 5], dirty[:SR * 5]),
              "ਆਵਾਜ਼ ਨਾ ਮਿਲੇ ਤਾਂ ਪਛਾਣਿਆ (ਚੁੱਪ ਫਾਈਲ ਨਹੀਂ ਬਣਦੀ, ਸਾਫ਼ ਸੁਨੇਹਾ)")

        # ── 4. ਉਹੀ ਸੰਗੀਤ ਸਾਫ਼ ──
        print("\n4. ਉਹੀ ਸੰਗੀਤ ਸਾਫ਼ ਕਰਕੇ ਗੀਤ ਦੁਬਾਰਾ")
        info = vr.rescue(str(src), "ਟੈਸਟ ਗੀਤ", "clean_song", engine="basic", lib=td / "lib", opts=FULL)
        song = vr.load(info["files"]["song_clean"])[:len(voice)]
        ref = (voice + music)
        c0 = si_sdr(ref.mean(1), dirty.mean(1))
        c1 = si_sdr(ref.mean(1), song.mean(1))
        check(c1 > c0 + 1.0, f"ਸਾਫ਼ ਗੀਤ ਅਸਲ ਸਾਫ਼ ਗੀਤ ਦੇ ਨੇੜੇ: SI-SDR {c0:.1f} → {c1:.1f} dB ({info['report']['pre_steps']})")
        h0, h1 = vr.hum_db(dirty), vr.hum_db(song)
        check(h0 > 6 and h1 < 3, f"ਗੀਤ ਵਿੱਚੋਂ ਗੂੰਜ ਗਈ: ਲਕੀਰ {h0} dB → {h1} dB ਉੱਭਰੀ")
        check(os.path.exists(info["files"]["music_clean"]) and os.path.exists(info["files"]["voice_clean"]),
              "ਆਵਾਜ਼ ਅਤੇ ਸੰਗੀਤ (karaoke) ਵੱਖਰੇ ਵੀ ਮਿਲੇ")
        louder = vr.rescue(str(src), "ਆਵਾਜ਼ ਉੱਚੀ", "clean_song", engine="basic", lib=td / "lib", opts={**FULL, "voice_db": 4.0})
        sv = vr.load(louder["files"]["song_clean"])[:len(voice)]
        A = np.stack([voice.mean(1), music.mean(1)], 1)                 # ਗੀਤ = a·ਆਵਾਜ਼ + b·ਸੰਗੀਤ
        a0, b0 = np.linalg.lstsq(A, song.mean(1), rcond=None)[0]
        a1, b1 = np.linalg.lstsq(A, sv.mean(1), rcond=None)[0]
        dvm = 20 * np.log10((a1 / b1) / (a0 / b0))
        check(dvm > 2.0, f"ਆਵਾਜ਼ +4 dB: ਆਵਾਜ਼/ਸੰਗੀਤ ਅਨੁਪਾਤ {dvm:+.1f} dB (ਬਿਨਾਂ-AI ਵੰਡ ਵਿੱਚ ਕੁਝ ਰਲਾ ਰਹਿੰਦਾ)")

        # ── 5. ਨਵਾਂ ਸੰਗੀਤ ──
        print("\n5. ਸਾਫ਼ ਆਵਾਜ਼ + ਨਵਾਂ ਸੰਗੀਤ")
        tt = np.arange(SR * 7) / SR                                   # 7 s ਦਾ ਨਵਾਂ ਸੰਗੀਤ (ਦੁਹਰਾਇਆ ਜਾਵੇਗਾ)
        new = (0.1 * np.sin(2 * np.pi * 87.3 * tt) + 0.05 * np.sin(2 * np.pi * 130.8 * tt))
        newp = td / "ਨਵਾਂ_ਸੰਗੀਤ.wav"
        vr.save(newp, np.stack([new, new], 1), bits=0)
        info = vr.rescue(str(src), "ਨਵਾਂ ਗੀਤ", "new_music", music=str(newp), engine="basic", lib=td / "lib", opts=FULL)
        sn = vr.load(info["files"]["song_new"])
        check(abs(len(sn) - len(voice)) < SR * 0.05, f"ਨਵਾਂ ਗੀਤ ਆਵਾਜ਼ ਜਿੰਨਾ ਲੰਮਾ ({len(sn) / SR:.1f} s; ਸੰਗੀਤ 7 s ਦੁਹਰਾਇਆ)")
        nm = vr.fit_music(vr.load(str(newp)), len(sn))
        cm = float(np.corrcoef(sn.mean(1), nm.mean(1))[0, 1])
        cv = float(np.corrcoef(sn[:len(voice)].mean(1), voice.mean(1))[0, 1])
        check(cm > 0.3 and cv > 0.3, f"ਨਵੇਂ ਗੀਤ ਵਿੱਚ ਨਵਾਂ ਸੰਗੀਤ (r={cm:.2f}) ਅਤੇ ਆਵਾਜ਼ (r={cv:.2f}) ਦੋਵੇਂ")
        check(abs(info["report"]["final"]["lufs"] + 14) <= 0.5, f"ਉੱਚਾਈ {info['report']['final']['lufs']} LUFS")

        # ── 6. ਸਿਰਫ਼ ਆਵਾਜ਼ ਵਾਲੀ recording (ਕਥਾ) — ਵੱਖ ਨਾ ਕਰੋ ──
        print("\n6. ਕਥਾ / ਇਕੱਲੀ ਆਵਾਜ਼ (ਵੱਖ ਨਾ ਕਰੋ)")
        rng = np.random.default_rng(5)
        n = len(voice)
        katha = (voice + 0.006 * rng.standard_normal((n, 2)) +
                 0.02 * np.sin(2 * np.pi * 60 * np.arange(n) / SR)[:, None]).astype(np.float32)
        kp = td / "ਕਥਾ.wav"
        vr.save(kp, katha, bits=0)
        info = vr.rescue(str(kp), "ਕਥਾ", "voice", engine="none", lib=td / "lib", opts={**FULL, "voice_eq": False})
        cl = vr.load(info["files"]["voice_clean"])[:n]
        k0, k1 = si_sdr(voice.mean(1), katha.mean(1)), si_sdr(voice.mean(1), cl.mean(1))
        check(k1 > k0 + 1.5, f"ਕਥਾ ਸਾਫ਼: SI-SDR {k0:.1f} → {k1:.1f} dB (60 Hz ਗੂੰਜ + ਸ਼ੋਰ; EQ ਬਿਨਾਂ ਮਾਪਿਆ)")
        check(band_db(cl, 60) < band_db(katha, 60) - 20, f"ਕਥਾ: 60 Hz ਗੂੰਜ {band_db(katha, 60) - band_db(cl, 60):.0f} dB ਘਟੀ")
        eqd = vr.voice_eq(voice)
        lo, mid = band_db(eqd, 40, bw=10) - band_db(voice, 40, bw=10), band_db(eqd, 1000, bw=200) - band_db(voice, 1000, bw=200)
        check(lo < -6 and abs(mid) < 0.5, f"voice EQ: 40 Hz {lo:.0f} dB (ਗੜਗੜ ਗਈ), 1 kHz {mid:+.2f} dB (ਬੋਲ ਉਵੇਂ)")
        t2 = np.arange(SR * 12) / SR
        tan = (sum(np.sin(2 * np.pi * f * h * t2) / h for f in (98, 146.83, 196) for h in range(1, 6)) * 0.03)
        tanx, trep = vr.dehum(np.stack([tan, tan], 1).astype(np.float32))
        check(trep["notched"] == 0, f"ਤਾਨਪੁਰਾ (Sa=196, ਹੇਠਲਾ Sa 98 = 2×49 Hz) ਨੂੰ ਗੂੰਜ ਨਹੀਂ ਸਮਝਿਆ: {trep['note'][:50]}")
        lib_items = vr.list_library(td / "lib")
        check(len(lib_items) == 5 and all(it["files"] for it in lib_items),
              f"ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ {len(lib_items)} ਕੰਮ, info.json ਸਮੇਤ")
        whole = vr.rescue(str(src), "ਪੂਰਾ", "clean_song", engine="none", lib=td / "lib")
        check(set(whole["files"]) == {"original", "song_clean", "song_clean_mp3"},
              "'ਵੱਖ ਨਾ ਕਰੋ' + ਸਾਫ਼ ਗੀਤ: ਪੂਰਾ ਗੀਤ ਇਕੱਠਾ ਸਾਫ਼, stems ਨਹੀਂ")
        try:
            vr.rescue(str(kp), "x", "new_music", lib=td / "lib")
            check(False, "ਨਵਾਂ ਸੰਗੀਤ ਬਿਨਾਂ ਫਾਈਲ → ਸਾਫ਼ ਸੁਨੇਹਾ")
        except ValueError as e:
            check("ਨਵੇਂ ਸੰਗੀਤ" in str(e), f"ਗ਼ਲਤ ਚੋਣ ਤੇ ਸਾਫ਼ ਸੁਨੇਹਾ: {e}")

    ok, msg = vr.ai_status()
    print(f"\n{OK}/{OK + FAIL} ਠੀਕ · {time.time() - t0:.0f}s · {msg}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
