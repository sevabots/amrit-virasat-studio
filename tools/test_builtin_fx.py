# -*- coding: utf-8 -*-
"""
test_builtin_fx.py — the Studio's own effects (no GPL pedalboard), each one measured,
then a full Pro Mixer render with pedalboard blocked.
ਆਪਣੇ effects ਦਾ ਮਾਪ ਵਾਲਾ ਟੈਸਟ, ਫਿਰ pedalboard ਤੋਂ ਬਿਨਾਂ ਪੂਰਾ Pro Mixer.

Run:  .venv/bin/python tools/test_builtin_fx.py      (~20 s)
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
import sys
import tempfile
import time

import numpy as np

sys.modules["pedalboard"] = None            # pedalboard ਲੱਗਾ ਹੋਵੇ ਤਾਂ ਵੀ ਨਾ ਵਰਤੋ — ਆਪਣੇ effects ਪਰਖੋ
import builtin_fx as fx                      # noqa: E402
import loudness as L                         # noqa: E402

SR = 48000
OK = FAIL = 0


def check(cond, msg):
    global OK, FAIL
    print(("  ✅ " if cond else "  ❌ ") + msg)
    OK += bool(cond)
    FAIL += (not cond)


def tone(f, sec=1.0, amp=0.25, ch=2):
    t = np.arange(int(SR * sec)) / SR
    x = amp * np.sin(2 * np.pi * f * t)
    return np.tile(x, (ch, 1)).astype(np.float32)


def gain_db(effect, f):
    x = tone(f)
    y = effect(x, SR)
    m = slice(SR // 4, -SR // 4)
    return 20 * np.log10(np.std(y[0, m]) / np.std(x[0, m]))


def main():
    t0 = time.time()
    print("1. Filters (ਮਾਪ: ਆਵਿਰਤੀ ਤੇ gain)")
    g = gain_db(fx.HighpassFilter(200), 200)
    check(abs(g + 3.0) < 0.5 and gain_db(fx.HighpassFilter(200), 5000) > -0.2, f"HighpassFilter 200 Hz: {g:.2f} dB ਤੇ cutoff (−3)")
    g = gain_db(fx.LowpassFilter(2000), 2000)
    check(abs(g + 3.0) < 0.5 and gain_db(fx.LowpassFilter(2000), 100) > -0.2, f"LowpassFilter 2 kHz: {g:.2f} dB ਤੇ cutoff")
    lo, hi = gain_db(fx.LowShelfFilter(200, 6), 40), gain_db(fx.LowShelfFilter(200, 6), 5000)
    check(abs(lo - 6) < 0.6 and abs(hi) < 0.3, f"LowShelf +6 dB: 40 Hz {lo:+.2f}, 5 kHz {hi:+.2f}")
    lo, hi = gain_db(fx.HighShelfFilter(4000, -4), 100), gain_db(fx.HighShelfFilter(4000, -4), 16000)
    check(abs(lo) < 0.3 and abs(hi + 4) < 0.6, f"HighShelf −4 dB: 100 Hz {lo:+.2f}, 16 kHz {hi:+.2f}")
    c, off = gain_db(fx.PeakFilter(1000, 5, 1.0), 1000), gain_db(fx.PeakFilter(1000, 5, 1.0), 100)
    check(abs(c - 5) < 0.3 and abs(off) < 0.4, f"PeakFilter +5 dB @ 1 kHz: {c:+.2f}, 100 Hz {off:+.2f}")

    print("\n2. Dynamics")
    loud = tone(440, 2.0, 0.9)                                      # ≈ −1 dBFS ਸਿਖਰ
    y = fx.Compressor(-20, 4.0, 5, 100)(loud, SR)
    pk_in, pk_out = 20 * np.log10(0.9), 20 * np.log10(np.abs(y[0, SR:]).max())
    expect = -20 + (pk_in + 20) / 4
    check(abs(pk_out - expect) < 1.0, f"Compressor −20 dB 4:1: ਸਿਖਰ {pk_in:.1f} → {pk_out:.1f} dBFS (ਉਮੀਦ {expect:.1f})")
    soft = tone(440, 2.0, 0.01)
    check(abs(20 * np.log10(np.abs(fx.Compressor(-20, 4.0)(soft, SR)[0, SR:]).max() / 0.01)) < 0.1,
          "Compressor: ਹੱਦ ਤੋਂ ਹੇਠ ਆਵਾਜ਼ ਨਹੀਂ ਬਦਲੀ")
    quiet = tone(440, 2.0, 0.003)                                   # −50 dBFS
    gq = fx.NoiseGate(-40, 10, 1, 50)(quiet, SR)
    g_open = fx.NoiseGate(-40, 10, 1, 50)(loud, SR)
    check(20 * np.log10(np.std(gq[0, SR:]) / np.std(quiet[0, SR:])) < -40 and
          abs(20 * np.log10(np.std(g_open[0, SR:]) / np.std(loud[0, SR:]))) < 0.1,
          "NoiseGate −40 dB: −50 dBFS ਆਵਾਜ਼ ਬੰਦ, ਉੱਚੀ ਆਵਾਜ਼ ਉਵੇਂ")
    hot = tone(440, 2.0, 1.4)                                       # +3 dBFS (clip)
    y = fx.BrickwallLimiter(-1.0)(hot, SR)
    tp = L.true_peak_db(y.T, SR)
    check(tp <= -0.98, f"BrickwallLimiter −1 dBTP: +2.9 dBFS ਸਿਖਰ → true peak {tp:.2f} dBTP")

    print("\n3. Space")
    imp = np.zeros((2, SR * 4), np.float32)
    imp[:, 0] = 1.0
    for room in (0.2, 0.85):
        r = fx.Reverb(room_size=room, wet_level=1.0, dry_level=0.0)(imp, SR)
        e = np.cumsum(r[0, ::-1] ** 2)[::-1]
        edc = 10 * np.log10(e / e[0] + 1e-20)
        t20 = (np.argmax(edc < -25) - np.argmax(edc < -5)) / SR * 3       # T20 → RT60
        want = 0.3 + 3.2 * room ** 1.5
        check(abs(t20 - want) / want < 0.25, f"Reverb room {room}: RT60 {t20:.2f} s (ਟੀਚਾ {want:.2f} s)")
    r = fx.Reverb(room_size=0.5, wet_level=1.0, dry_level=0.0, width=1.0)(imp, SR)
    corr = float(np.corrcoef(r[0], r[1])[0, 1])
    check(abs(corr) < 0.2, f"Reverb ਖੱਬਾ/ਸੱਜਾ ਵੱਖਰੇ (stereo ਚੌੜਾਈ, r={corr:.2f})")
    d = fx.Delay(0.25, 0.5, 1.0)(imp, SR)
    p1, p2 = d[0, int(0.25 * SR)], d[0, int(0.5 * SR)]
    check(abs(p1 - 1.0) < 1e-4 and abs(p2 - 0.5) < 1e-4 and abs(d[0, 0]) < 1e-6,
          f"Delay 250 ms, feedback 0.5: ਗੂੰਜਾਂ {p1:.2f}, {p2:.2f}")

    print("\n4. Pro Mixer — pedalboard ਤੋਂ ਬਿਨਾਂ")
    import pro_mixer as pm
    check(not pm.PB_OK and pm.FX_ENGINE == "builtin", f"engine: {pm.FX_ENGINE}")
    sr = 44100
    t = np.arange(sr * 8) / sr
    voc = 0.2 * np.sin(2 * np.pi * 220 * t) * (1 + 0.3 * np.sin(2 * np.pi * 3 * t))
    dhol = np.zeros_like(t)
    for k in range(0, len(t) - sr // 4, int(0.5 * sr)):
        s = np.arange(sr // 5) / sr
        dhol[k:k + len(s)] += 0.7 * np.exp(-s * 20) * np.sin(2 * np.pi * 70 * s)
    mx = pm.ProMixer(sr)
    v = mx.add_channel("Vocal", np.stack([voc, voc], 1), preset="vocal_clarity")
    v.sends["reverb"] = -12
    mx.add_channel("Dhol", np.stack([dhol, dhol], 1), preset="dhol_punch").pan = -0.3
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "mix.wav")
        res = mx.render(out, target="youtube")
        m = L.measure_file(out)
        check(abs(m["lufs"] + 14) <= 0.6 and m["true_peak"] <= -0.9,
              f"render → {m['lufs']} LUFS, true peak {m['true_peak']} dBTP (YouTube −14)")
        y = res["audio"]
        check(np.mean(np.abs(y[:, 0])) > np.mean(np.abs(y[:, 1])), "pan: ਢੋਲ ਖੱਬੇ ਵੱਲ")
        mp3 = os.path.join(td, "mix.mp3")
        pm.export_audio(y, mp3, sr)
        check(os.path.getsize(mp3) > 10000, "MP3 export (ffmpeg ਰਾਹੀਂ)")
        try:
            pm.PluginHost().load("/nope.vst3")
            check(False, "plugins ਬਿਨਾਂ pedalboard → ਸਾਫ਼ ਸੁਨੇਹਾ")
        except ImportError as e:
            check("pedalboard" in str(e) and "GPL" in str(e), "VST3/AU plugins ਬਿਨਾਂ pedalboard → ਸਾਫ਼ ਸੁਨੇਹਾ")
    print(f"\n{OK}/{OK + FAIL} ਠੀਕ · {time.time() - t0:.0f}s")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
