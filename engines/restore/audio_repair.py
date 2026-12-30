# -*- coding: utf-8 -*-
"""
audio_repair.py — ਮਾਪ ਕੇ ਮੁਰੰਮਤ (ਜਿੱਥੇ ਖ਼ਰਾਬੀ ਹੈ ਸਿਰਫ਼ ਉੱਥੇ)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਪੁਰਾਣਾ remove_hum: ਹਮੇਸ਼ਾ 50,100,150,200,250 Hz ਤੇ notch (Q=30) — ਚਾਹੇ ਗੂੰਜ
ਹੋਵੇ ਜਾਂ ਨਾ. ਇਹੀ ਮਰਦਾਨਾ ਆਵਾਜ਼ ਦੀ ਬੁਨਿਆਦ (100-250 Hz) ਹੈ. 2026-09-30 ਨੂੰ
ਤੁਹਾਡੀਆਂ ਆਪਣੀਆਂ ਸਾਫ਼ recordings (narrator_mms, voice_studio_ranjit) ਤੇ ਮਾਪਿਆ:
ਬਿਨਾਂ ਕਿਸੇ ਗੂੰਜ ਦੇ ਵੀ SI-SDR ਸਿਰਫ਼ 11-12 dB — ਮਤਲਬ ਸੁਣਨਯੋਗ ਵਿਗਾੜ.

ਨਵਾਂ (adaptive): ਪਹਿਲਾਂ ਲੰਬੇ ਸਮੇਂ ਦਾ spectrum (0.25 Hz ਬਾਰੀਕੀ). ਬਿਜਲੀ ਦੀ
ਗੂੰਜ ਇੱਕ ਸਥਿਰ ਪਤਲੀ ਲਕੀਰ ਹੁੰਦੀ ਹੈ; ਆਵਾਜ਼ ਦੇ harmonics ਹਿੱਲਦੇ ਰਹਿੰਦੇ ਹਨ ਇਸ ਲਈ
ਲਕੀਰ ਨਹੀਂ ਬਣਾਉਂਦੇ. ਸਿਰਫ਼ ਜਿਹੜੀ ਲਕੀਰ ਆਲੇ-ਦੁਆਲੇ ਤੋਂ ≥8 dB ਉੱਚੀ ਹੋਵੇ, ਉਸੇ ਤੇ
ਬਹੁਤ ਪਤਲਾ notch (≈1.5 Hz). ਗੂੰਜ ਨਹੀਂ → ਆਵਾਜ਼ ਨੂੰ ਹੱਥ ਨਹੀਂ ਲਾਇਆ ਜਾਂਦਾ.
"""
import numpy as np

try:
    from scipy.signal import welch, iirnotch, filtfilt
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False


def find_hum_lines(y, sr, base_freq="auto", max_freq=2000.0, min_prom_db=8.0,
                   max_seconds=180):
    """
    Returns (base, [(freq_hz, prominence_db), ...]) — ਸਿਰਫ਼ ਮਾਪ, ਕੋਈ ਬਦਲਾਅ ਨਹੀਂ.
    ਗੂੰਜ ਦੀਆਂ ਨਿਸ਼ਾਨੀਆਂ (ਤਿੰਨੇ ਚਾਹੀਦੀਆਂ):
      1. ਮੂਲ ਲਕੀਰ (49-51 ਜਾਂ 59-61 Hz, ਜਾਂ ਉਸ ਦਾ 2nd harmonic) ਸਾਫ਼ ਉੱਚੀ
      2. ਹਰ harmonic ਬਿਲਕੁਲ h × ਮੂਲ ਤੇ (±0.5 Hz) — ਆਵਾਜ਼ ਇਉਂ ਨਹੀਂ ਟਿਕਦੀ
      3. ਪਤਲੀ: ±1-2.5 Hz ਤੇ ਹੀ ≥6 dB ਡਿੱਗੇ (ਆਵਾਜ਼ ਦੇ ਉਭਾਰ ਚੌੜੇ ਹੁੰਦੇ ਹਨ)
    """
    y = np.asarray(y, dtype=np.float64)
    if y.ndim > 1:
        y = y.mean(axis=1)
    y = y[: int(sr * max_seconds)]
    nper = int(min(len(y), sr * 4))
    if nper < sr:                                # 1s ਤੋਂ ਛੋਟੀ — ਭਰੋਸੇਯੋਗ ਨਹੀਂ
        return base_freq if base_freq != "auto" else 50, []
    f, p = welch(y, fs=sr, nperseg=nper, noverlap=nper // 2)

    def band(lo, hi):
        return (f >= lo) & (f <= hi)

    def peak_at(c, tol):
        m = band(c - tol, c + tol)
        if not m.any():
            return None, 0.0
        i = int(np.argmax(np.where(m, p, -1)))
        return float(f[i]), float(p[i])

    total = float(np.sum(p)) + 1e-30

    def audible(pk):
        # ਊਰਜਾ ਦੀ ਅਸਲ ਹੱਦ: ਕੁੱਲ ਤਾਕਤ ਦੇ -75 dB ਤੋਂ ਘੱਟ ਲਕੀਰ ਸੁਣਦੀ ਹੀ ਨਹੀਂ
        # (ਬਿਲਕੁਲ ਸਾਫ਼ digital audio ਵਿੱਚ leakage ਦੀਆਂ ਨਕਲੀ "ਲਕੀਰਾਂ" ਰੱਦ)
        return 10 * np.log10(pk / total + 1e-30) >= -75.0

    def prom(fc, pk, near=(1.0, 2.5), far=(3.0, 12.0)):
        nr = band(fc - near[1], fc - near[0]) | band(fc + near[0], fc + near[1])
        fr = band(fc - far[1], fc - far[0]) | band(fc + far[0], fc + far[1])
        narrow = 10 * np.log10(pk / (np.mean(p[nr]) + 1e-30) + 1e-30) if nr.any() else 0
        wide = 10 * np.log10(pk / (np.median(p[fr]) + 1e-30) + 1e-30) if fr.any() else 0
        return narrow, wide

    def detect(base):
        # ਮੂਲ ਆਵਿਰਤੀ ਦਾ ਸਹੀ ਮੁੱਲ (mains ±1%) — ਪਹਿਲਾ ਜਾਂ ਦੂਜਾ harmonic
        mains = None
        for h in (1, 2):
            fc, pk = peak_at(base * h, 1.0 * h)
            if fc is None:
                continue
            nar, wid = prom(fc, pk)
            if nar >= 6 and wid >= min_prom_db and audible(pk):
                mains = fc / h
                break
        if mains is None:
            return []
        out = []
        h = 1
        while h * mains <= min(max_freq, sr / 2 - 20):
            fc, pk = peak_at(h * mains, 0.5)
            if fc is not None:
                nar, wid = prom(fc, pk)
                if nar >= 6 and wid >= 4 and audible(pk):
                    out.append((round(fc, 2), round(float(wid), 1)))
            h += 1
        return out

    if base_freq == "auto":
        l50, l60 = detect(50.0), detect(60.0)
        s50 = sum(x[1] for x in l50)
        s60 = sum(x[1] for x in l60)
        return (50, l50) if s50 >= s60 else (60, l60)
    return base_freq, detect(float(base_freq))


def remove_hum_adaptive(y, sr, base_freq="auto", bw_hz=1.5, min_prom_db=8.0):
    """
    Returns (clean, report). report = {"base":50|60, "lines":[(Hz, dB)], "notched":n}
    ਜੇ ਕੋਈ ਲਕੀਰ ਨਹੀਂ ਮਿਲੀ → audio ਬਿਲਕੁਲ ਉਵੇਂ ਹੀ ਵਾਪਸ.
    """
    x = np.asarray(y, dtype=np.float32)
    if not SCIPY_OK:
        return x, {"base": None, "lines": [], "notched": 0, "note": "scipy ਨਹੀਂ"}
    base, found = find_hum_lines(x, sr, base_freq, min_prom_db=min_prom_db)
    out = x.astype(np.float64)
    for freq, prom in found:
        bw = bw_hz * (2.0 if prom > 25 else 1.0)          # ਬਹੁਤ ਤਕੜੀ ਗੂੰਜ → ਥੋੜ੍ਹਾ ਚੌੜਾ
        b, a = iirnotch(freq, Q=max(5.0, freq / bw), fs=sr)
        out = filtfilt(b, a, out, axis=0)
    return out.astype(np.float32), {"base": base, "lines": found, "notched": len(found)}


def si_sdr(ref, est):
    """Scale-invariant SDR (dB) — ਅਸਲ ਸਾਫ਼ ਆਵਾਜ਼ ਨਾਲ ਕਿੰਨਾ ਮੇਲ (ਟੈਸਟਾਂ ਲਈ)."""
    n = min(len(ref), len(est))
    r = ref[:n] - np.mean(ref[:n]); e = est[:n] - np.mean(est[:n])
    a = np.dot(e, r) / (np.dot(r, r) + 1e-12)
    t = a * r; d = e - t
    return float(10 * np.log10(np.dot(t, t) / (np.dot(d, d) + 1e-12)))


if __name__ == "__main__":
    import sys
    from scipy.signal import iirnotch as _n, filtfilt as _f
    print("Adaptive hum removal — ਟੈਸਟ")
    sr = 44100
    if len(sys.argv) > 1:
        import librosa
        clean, _ = librosa.load(sys.argv[1], sr=sr, mono=True)
    else:                                      # ਆਵਾਜ਼ ਵਰਗਾ: F0 ਹਿੱਲਦਾ, 120 Hz ਆਲੇ-ਦੁਆਲੇ
        t = np.arange(sr * 8) / sr
        f0 = 120 + 25 * np.sin(2 * np.pi * 0.7 * t)
        ph = 2 * np.pi * np.cumsum(f0) / sr
        clean = sum(np.sin(k * ph) / k for k in range(1, 12)) * (np.sin(2 * np.pi * 1.5 * t) > -.3)
    clean = (0.3 * clean / np.max(np.abs(clean))).astype(np.float32)

    def old(y):
        out = y.copy()
        for h in range(1, 6):
            b, a = _n(50 * h, Q=30, fs=sr); out = _f(b, a, out)
        return out

    t = np.arange(len(clean)) / sr
    hum = sum(0.02 / h * np.sin(2 * np.pi * 50 * h * t + h) for h in range(1, 8))
    for label, x in [("ਬਿਨਾਂ ਗੂੰਜ", clean), ("ਗੂੰਜ ਵਾਲੀ", clean + hum.astype(np.float32))]:
        new, rep = remove_hum_adaptive(x, sr)
        print(f"  {label}: ਅੱਗੇ {si_sdr(clean, x):5.1f} dB | ਪੁਰਾਣਾ {si_sdr(clean, old(x)):5.1f} dB "
              f"| ਨਵਾਂ {si_sdr(clean, new):5.1f} dB  (notches: {rep['notched']}, base {rep['base']})")
