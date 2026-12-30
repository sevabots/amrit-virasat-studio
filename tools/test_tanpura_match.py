# -*- coding: utf-8 -*-
"""Riyaz tanpura "open" voice against the owner's reference tanpura (2026-12-04).

Reference: the owner's iTanpura on the phone (Sa C#3, first string Pa, one tanpura, 105 bpm, 6-beat), recorded with
the phone's own screen recording: pro_outputs/reference/itanpura_C#3_Pa_ref.wav (kept out of git: it is the app's
sound). Skips when the file is missing.

Measured before the change: our tanpura's 1/3-octave spectrum was 11.5 dB rms away (string fundamentals 27-30 dB too
strong, 300-1800 Hz 5-12 dB too weak). Second round, after the owner heard it as "dabbi" (muffled): the averages
matched but above 2 kHz the reference is mostly the thread's rattle between the harmonics (harmonic-to-noise 11 dB at
2-4 kHz, ~1 dB above), with its top lines 7 Hz wide (pitch glide); ours was clean lines (37/12/10 dB, 1 Hz wide)
with nothing above 16 kHz. run: .venv/bin/python tools/test_tanpura_match.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "pro_outputs" / "reference" / "itanpura_C#3_Pa_ref.wav"
_T = tempfile.mkdtemp()
os.environ["AMRIT_SUR_FILE"] = _T + "/s.json"
os.environ["AMRIT_RIYAZ_STATE"] = _T + "/r.json"
for sub in ("engines/music", "engines/analysis", "engines/media"):
    sys.path.insert(0, str(ROOT / sub))

if not REF.exists():
    print(f"SKIP: no reference at {REF}")
    sys.exit(0)

import librosa  # noqa: E402
import riyaz_conductor as rc  # noqa: E402

FAIL = 0


def check(ok, msg):
    global FAIL
    print(("  ✅ " if ok else "  ❌ ") + msg)
    FAIL += 0 if ok else 1


def render(voice, secs=20):
    c = rc.RiyazConductor(audio_out=False)
    c.state.update({"note": "C#", "octave": 3, "cents": 0.0, "sa_hz": 138.59, "tanpura_first": "Pa",
                    "tanpura2_on": False, "tanpura_cycle": 6 * 60 / 105, "tuning": "just", "tanpura_voice": voice})
    buf = c._render_tanpura().mean(axis=1)
    y = np.tile(buf, int(np.ceil(secs * rc.SR / len(buf))))[: int(secs * rc.SR)]
    return librosa.resample(y, orig_sr=rc.SR, target_sr=48000)


def ltas(y, sr=48000):
    n = 8192
    P = (np.abs(librosa.stft(y, n_fft=n, hop_length=2048)) ** 2).mean(axis=1)
    f = librosa.fft_frequencies(sr=sr, n_fft=n)
    e = 62.5 * 2 ** (np.arange(0, 22) / 3)
    b = np.array([P[(f >= e[i]) & (f < e[i + 1])].sum() for i in range(len(e) - 1)])
    return 10 * np.log10(b / b.sum() + 1e-12)


def mod(y, lo, hi, sr=48000):
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
    f = librosa.fft_frequencies(sr=sr, n_fft=2048)
    e = S[(f >= lo) & (f < hi)].sum(axis=0)
    return float(e.std() / e.mean())


yr, _ = librosa.load(str(REF), sr=48000, duration=20)
L_ref = ltas(yr)
err = {v: float(np.sqrt(((ltas(render(v)) - L_ref) ** 2).mean())) for v in ("classic", "open")}
print(f"spectrum rms distance to the reference: classic {err['classic']:.1f} dB, open {err['open']:.1f} dB")
check(err["open"] <= 3.0, f"open voice within 3 dB rms of the reference ({err['open']:.1f})")
check(err["open"] < err["classic"] - 5, "open voice clearly closer than classic")
m_ref, m_open, m_cl = mod(yr, 1000, 4000), mod(render("open"), 1000, 4000), mod(render("classic"), 1000, 4000)
print(f"jawari breathing 1-4 kHz: reference {m_ref:.2f}, open {m_open:.2f}, classic {m_cl:.2f}")
check(abs(m_open - m_ref) < 0.10, "jawari breathing within 0.10 of the reference")


def hnr(y, lo, hi, sr=48000):
    """Harmonic lines vs the floor between them. Every string is a harmonic of Sa/4 (kharaj 2, Pa 3, Sa 4)."""
    F = 138.59 / 4
    n = len(y)
    S = np.abs(np.fft.rfft(y * np.hanning(n))) ** 2
    f = np.fft.rfftfreq(n, 1 / sr)
    d = np.abs(f / F - np.round(f / F)) * F
    b = (f >= lo) & (f < hi)
    return 10 * np.log10(S[b & (d < 1.5)].sum() / (S[b & (d >= 4) & (d <= F - 4)].sum() * 3.0 / (F - 8) + 1e-20))


def line_width(y, f0, sr=48000):
    n = len(y)
    S = 10 * np.log10(np.abs(np.fft.rfft(y * np.hanning(n))) ** 2 + 1e-30)
    f = np.fft.rfftfreq(n, 1 / sr)
    b = (f > f0 - 10) & (f < f0 + 12)
    return float((S[b] > S[b].max() - 20).sum() * f[1])


yo = render("open")
for lo, hi in ((2000, 4000), (4000, 8000), (8000, 16000)):
    r, o = hnr(yr, lo, hi), hnr(yo, lo, hi)
    check(abs(o - r) <= 6.0, f"thread sizzle {lo // 1000}-{hi // 1000} kHz: harmonic-to-noise {o:.1f} dB vs reference {r:.1f}")
wr, wo = line_width(yr, 138.59 * 22), line_width(yo, 138.59 * 22)
check(wo >= 0.4 * wr, f"top lines alive (3 kHz, -20 dB width): {wo:.1f} Hz vs reference {wr:.1f} (clean synth ~1)")
import scipy.signal as ss  # noqa: E402
import scipy.stats as st  # noqa: E402


def kurt(y, lo, hi, sr=48000):
    b, a = ss.butter(4, [lo, hi], btype="band", fs=sr)
    return float(st.kurtosis(ss.filtfilt(b, a, y)))


# owner 2026-12-05 "awaaz fat rahi hai": the synth's partials all started in phase, so the top band was one spike per
# period with silence between (kurtosis 15 at 4-8 kHz vs 1.5): a cracking sound
for lo, hi in ((2000, 4000), (4000, 8000), (8000, 16000)):
    r, o = kurt(yr, lo, hi), kurt(yo, lo, hi)
    check(o <= max(3.0, r + 2.0), f"no crackle {lo // 1000}-{hi // 1000} kHz: kurtosis {o:.1f} (reference {r:.1f}, cracking was 15)")

print("physical voice (the default since 2026-12-05: strings simulated, any Sa)")
yp = render("physical")
e_p = float(np.sqrt(((ltas(yp) - L_ref) ** 2).mean()))
check(e_p <= 1.5, f"physical voice within 1.5 dB rms of the reference ({e_p:.1f})")
for lo, hi in ((4000, 8000),):
    o = kurt(yp, lo, hi)
    check(o <= 3.0, f"physical: no crackle {lo // 1000}-{hi // 1000} kHz: kurtosis {o:.1f}")
o = kurt(yp, 2000, 4000)
check(o <= 6.0, f"physical 2-4 kHz kurtosis {o:.1f} <= 6 (2026-12-05: 4.6, reference 0.3: known gap)")


def string_pitch_cents(sa, mask, target):
    c = rc.RiyazConductor(audio_out=False)
    c.state.update({"sa_hz": sa, "tanpura_first": "Pa", "tanpura2_on": False, "tuning": "just",
                    "tanpura_voice": "physical", "_tanpura_mask": mask})
    m = c._render_tanpura().mean(axis=1)
    n = len(m)                       # a loop has no start: median over 8 rotations of a 16x padded parabolic peak
    out = []
    for r in range(8):
        seg = np.roll(m, int(r * n / 8))
        S = np.abs(np.fft.rfft(seg * np.hanning(n), n=16 * n))
        f = np.fft.rfftfreq(16 * n, 1 / rc.SR)
        i = np.where((f > target * 0.97) & (f < target * 1.03))[0]
        k = int(i[np.argmax(S[i])])
        a, b, cc = (np.log(S[k + d] + 1e-30) for d in (-1, 0, 1))
        out.append(f[k] + 0.5 * (a - cc) / (a - 2 * b + cc) * f[1])
    return 1200 * np.log2(float(np.median(out)) / target)


for sa in (110.0, 196.0, 277.18):
    worst = max(abs(string_pitch_cents(sa, m, f)) for m, f in (((1, 0, 0, 0), sa * 0.75), ((0, 1, 0, 0), sa),
                                                              ((0, 0, 0, 1), sa / 2)))
    check(worst <= 2.5, f"physical at Sa {sa} Hz: Pa, Sa and kharaj within 2.5 cents (worst {worst:.1f})")
print("FAILED" if FAIL else "ALL PASSED")
sys.exit(1 if FAIL else 0)
