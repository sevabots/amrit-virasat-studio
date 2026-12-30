# -*- coding: utf-8 -*-
"""
noise_judge.py — 🧠 ਸ਼ੋਰ ਕੀ ਹੈ ਅਤੇ ਕੀ ਨਹੀਂ: ਮਾਪ ਕੇ ਫ਼ੈਸਲਾ, ਫਿਰ ਪਹਿਰੇ ਹੇਠ ਸਫ਼ਾਈ (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
The question: how can a program know what to remove and what to leave?  It cannot know what you WANT.
It can only measure three things, and this module uses exactly those:

  1. ਸ਼ੋਰ ਉਹ ਹੈ ਜੋ ਗਾਇਕ / ਸਾਜ਼ ਦੇ ਰੁਕਣ ਉੱਤੇ ਵੀ ਚੱਲਦਾ ਰਹਿੰਦਾ ਹੈ  — noise is what is still there in the pauses.
     The quietest moments of the recording are found; a moment counts as "only noise" when it is quiet
     AND has no musical lines in it (a tanpura or harmonium that keeps sounding is music, not noise).
     From those moments the noise's own spectrum is learned — the "Learn" step of iZotope RX, done
     automatically.
  2. ਸ਼ੋਰ ਇਕਸਾਰ ਹੁੰਦਾ ਹੈ — noise that can be removed safely is steady. The first and second half of
     the pauses are compared. Steady hiss / fan / tape noise → removable. Changing sound (traffic,
     people, wind) → this method must not try; it says so.
  3. ਜਿੰਨਾ ਚਾਹੀਦਾ ਹੈ ਓਨਾ ਹੀ — only as much as needed. The amount comes from how far the noise sits under
     the performance (signal-to-noise ratio). Noise that is already inaudible is left alone.

Then the guard — ਪਹਿਰਾ: after choosing an amount, the cleaner measures what it would take away from the
quiet details of the performance (the parts 6–20 dB above the noise: reverb tails, breath, soft
overtones). If that loss is more than 3 dB, or the strong parts lose more than 0.3 dB, the amount is
reduced and measured again. What was removed is returned too, so it can be saved and LISTENED to:
if you can hear the singer or the instruments in it, the cleaning was too strong.

  judge(y, sr)                 → what was found, and the suggested amount (0 = leave it alone)
  clean(y, sr, judgement)      → (cleaned, report, removed)
  smart_clean(y, sr)           → both steps

Sources of the ideas (methods only, no code): iZotope RX Spectral De-noise manual (Learn, "apply only as
much reduction as needed"), minimum-statistics / speech-presence noise estimation (Martin 2001;
Cohen 2002), Auphonic's static denoiser notes (stationary noise vs music and ambience).

Honest limits — ਸੱਚ:
  • It cannot tell wanted room sound from unwanted room sound: a steady hall ambience is "noise" to it.
  • When the music never stops there are no pauses to learn from; the noise is then estimated from under
    the music, which is less sure, so the amount is kept low and the report says so.
  • The thresholds (50 / 40 / 30 / 22 dB) are engineering choices, not laws.
  • The guard measures energy, not how it sounds. Your ears decide — that is why the removed part is saved.

No AI, no internet. Needs numpy and scipy.  CLI: python3 engines/restore/noise_judge.py recording.wav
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
import math
import sys

import numpy as np

N_FFT, HOP = 2048, 512
FRAME_S = 0.05                  # ਉੱਚਾਈ ਮਾਪਣ ਵਾਲੀ ਖਿੜਕੀ
SILENCE_DB = -85.0              # ਇਸ ਤੋਂ ਹੇਠ = digital ਚੁੱਪ (ਕੱਟੀ ਹੋਈ ਥਾਂ), ਸ਼ੋਰ ਨਹੀਂ
QUIET_ABOVE_FLOOR_DB = 6.0      # ਫ਼ਰਸ਼ ਤੋਂ ਇੰਨੇ dB ਤੱਕ = "ਸ਼ਾਂਤ ਪਲ"
MIN_RUN_S = 0.2                 # ਇੰਨਾ ਲੰਬਾ ਸ਼ਾਂਤ ਟੁਕੜਾ ਹੀ ਗਿਣੋ
MIN_PAUSE_S = 1.0               # ਕੁੱਲ ਇੰਨੇ ਸਕਿੰਟ ਸ਼ੋਰ ਮਿਲੇ ਤਾਂ ਹੀ "ਸਿੱਖਿਆ" ਮੰਨੋ
TONAL_MAX = 0.15                # ਸ਼ਾਂਤ ਪਲ ਵਿੱਚ ਇਸ ਤੋਂ ਵੱਧ ਹਿੱਸਾ ਸੁਰੀਲੀਆਂ ਲਕੀਰਾਂ ਦਾ → ਉਹ ਸੰਗੀਤ ਹੈ
STEADY_BAND_DB = 4.0            # ਪਹਿਲੇ / ਦੂਜੇ ਅੱਧ ਦੇ ਸ਼ੋਰ ਵਿੱਚ ਇਸ ਤੋਂ ਵੱਧ ਫ਼ਰਕ → ਬਦਲਦਾ ਸ਼ੋਰ
STEADY_LEVEL_DB = 3.5
SNR_STEPS = ((50.0, 0.0), (40.0, 0.25), (30.0, 0.45), (22.0, 0.6), (-999.0, 0.75))    # (SNR ≥, ਮਾਤਰਾ)
DETAIL_LOSS_MAX_DB = 3.0        # ਪਹਿਰਾ: ਹਲਕੇ ਵੇਰਵੇ (ਸ਼ੋਰ ਤੋਂ 6–20 dB ਉੱਪਰ) ਇਸ ਤੋਂ ਵੱਧ ਨਾ ਘਟਣ
STRONG_LOSS_MAX_DB = 0.3        # ਪਹਿਰਾ: ਉੱਚੇ ਹਿੱਸੇ (ਸ਼ੋਰ ਤੋਂ 20 dB+ ਉੱਪਰ) ਇਸ ਤੋਂ ਵੱਧ ਨਾ ਘਟਣ
MIN_STRENGTH = 0.15
NOISE_TAIL = (1.9, 4.0)         # ਸੰਗੀਤ ਹੇਠ ਸ਼ੋਰ ਦੀ ਪਛਾਣ: ਹਰ ਆਵਿਰਤੀ ਦੇ ਸ਼ਾਂਤ ਪਲਾਂ ਦਾ q25/q10 ਇਸ ਵਿਚਕਾਰ
MIN_FLOOR_SHARE = 0.5           # 300 Hz–10 kHz ਦੀਆਂ ਇੰਨੀਆਂ ਆਵਿਰਤੀਆਂ ਉੱਤੇ ਅਜਿਹਾ ਫ਼ਰਸ਼ ਦਿਸੇ ਤਾਂ ਹੀ ਮੰਨੋ
SHARE_MAX = 0.15                # ਪਹਿਰਾ (ਸੰਗੀਤ ਹੇਠੋਂ ਅੰਦਾਜ਼ੇ ਵੇਲੇ): ਹਟਾਏ ਹਿੱਸੇ ਵਿੱਚ ਪ੍ਰਦਰਸ਼ਨ ਇਸ ਤੋਂ ਵੱਧ ਨਹੀਂ
CHUNK_S = 20.0

KIND = {
    "none": ("ਸ਼ੋਰ ਨਹੀਂ / ਸੁਣਨ ਜੋਗਾ ਨਹੀਂ", "no audible noise"),
    "steady": ("ਇਕਸਾਰ ਸ਼ੋਰ (ਸ਼ੂਕ / ਪੱਖਾ / ਟੇਪ)", "steady noise (hiss / fan / tape)"),
    "changing": ("ਬਦਲਦਾ ਸ਼ੋਰ (ਆਵਾਜਾਈ / ਲੋਕ / ਹਵਾ)", "changing noise (traffic / people / wind)"),
    "under_music": ("ਸੰਗੀਤ ਰੁਕਦਾ ਨਹੀਂ — ਸ਼ੋਰ ਦਾ ਅੰਦਾਜ਼ਾ ਸੰਗੀਤ ਹੇਠੋਂ", "music never stops — noise estimated under it"),
}


def _db(p):
    return 10.0 * math.log10(p) if p > 0 else float("-inf")


def _mono(y):
    x = np.asarray(y)
    return x.mean(1) if x.ndim > 1 else x


def _stft_power(x, sr):
    """(bins, frames) power, channels ਦਾ ਔਸਤ. scipy.signal.stft ਦੀ scaling (clean ਵਿੱਚ ਵੀ ਇਹੀ)."""
    from scipy.signal import stft
    X = np.asarray(x, np.float64)
    X = X if X.ndim > 1 else X[:, None]
    P = None
    for c in range(X.shape[1]):
        z = stft(X[:, c], fs=sr, nperseg=N_FFT, noverlap=N_FFT - HOP, boundary="even")[2]
        p = (z.real ** 2 + z.imag ** 2).astype(np.float32)
        P = p if P is None else P + p
    return P / X.shape[1]


def _frame_db(mono, sr):
    """ਹਰ 50 ms ਦੀ ਉੱਚਾਈ (dBFS), 80 Hz ਤੋਂ ਹੇਠਲੀ ਗੜਗੜ ਕੱਢ ਕੇ."""
    from scipy.signal import butter, sosfilt
    n = int(sr * FRAME_S)
    k = len(mono) // n
    if k < 1:
        return np.zeros(0), n
    x = sosfilt(butter(2, 80.0, btype="highpass", fs=sr, output="sos"), np.asarray(mono[:k * n], np.float64))
    p = np.mean(x.reshape(k, n) ** 2, axis=1)
    return 10.0 * np.log10(np.maximum(p, 1e-20)), n


def tonal_share(P, sr, lo=300.0, hi=10000.0):
    """ਹਰ frame ਲਈ: energy ਦਾ ਕਿੰਨਾ ਹਿੱਸਾ ਪਤਲੀਆਂ ਉੱਭਰੀਆਂ ਲਕੀਰਾਂ (ਸੁਰ) ਵਿੱਚ ਹੈ. ਸ਼ੋਰ ≈ 0.03, ਸੁਰ / ਬੋਲ ≈ 0.5+."""
    from scipy.ndimage import median_filter
    f = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    band = (f >= lo) & (f <= min(hi, sr / 2 - 1))
    B = P[band]
    if B.shape[0] < 40 or B.shape[1] == 0:
        return np.zeros(P.shape[1])
    med = median_filter(B, size=(33, 1), mode="nearest")
    peaks = B > 8.0 * np.maximum(med, 1e-20)
    tot = B.sum(0)
    return np.where(tot > 0, (B * peaks).sum(0) / np.maximum(tot, 1e-30), 0.0)


def _runs(mask, min_len):
    """True ਦੇ ਲਗਾਤਾਰ ਟੁਕੜੇ [(ਸ਼ੁਰੂ, ਅੰਤ)], ਘੱਟੋ-ਘੱਟ min_len ਲੰਬੇ."""
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if j - i >= min_len:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def _bands(N, sr, n=24):
    """Profile ਨੂੰ 24 ਚੌੜੇ (log) ਪੱਟਿਆਂ ਵਿੱਚ — ਦੋ profiles ਦੀ ਤੁਲਨਾ ਲਈ."""
    f = np.fft.rfftfreq(N_FFT, 1.0 / sr)
    edges = np.geomspace(100.0, min(12000.0, sr / 2 - 1), n + 1)
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (f >= a) & (f < b)
        out.append(float(N[m].mean()) if m.any() else 0.0)
    return np.array(out)


def _power_of_profile(N):
    """Profile ਦੀ ਕੁੱਲ ਤਾਕਤ, time-domain mean-square ਵਜੋਂ (Hann ਖਿੜਕੀ: ENBW = 1.5 bins)."""
    return float(2.0 * np.sum(N) / 1.5)


def _suggest(snr):
    for lim, s in SNR_STEPS:
        if snr >= lim:
            return s
    return SNR_STEPS[-1][1]


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਫ਼ੈਸਲਾ
# ═════════════════════════════════════════════════════════════════════════════
def judge(y, sr, max_s=600.0):
    """ਮਾਪ ਕੇ ਦੱਸੋ: ਸ਼ੋਰ ਹੈ? ਕਿਹੋ ਜਿਹਾ? ਕਿੰਨਾ ਹੇਠ? ਕਿੰਨਾ ਹਟਾਉਣਾ ਠੀਕ ਹੈ?
    → {"kind", "strength", "snr_db", "noise_db", "signal_db", "pause_s", "steady_db", "sure", "profile",
       "why_pa", "why_en"}   (profile = ਸ਼ੋਰ ਦਾ spectrum, N_FFT//2+1 ਅੰਕ; ਸ਼ੋਰ ਨਾ ਹੋਵੇ ਤਾਂ None)"""
    Y = np.asarray(y, np.float32)[: int(max_s * sr)]
    mono = _mono(Y)
    lev, fn = _frame_db(mono, sr)
    out = {"kind": "none", "strength": 0.0, "snr_db": None, "noise_db": None, "signal_db": None, "pause_s": 0.0,
           "steady_db": None, "sure": True, "profile": None, "sr": sr}
    live = lev[lev > SILENCE_DB]
    if len(live) < 20:
        out.update(why_pa="recording ਬਹੁਤ ਛੋਟੀ ਜਾਂ ਚੁੱਪ ਹੈ — ਕੁਝ ਨਹੀਂ ਛੇੜਿਆ", why_en="too short or silent — nothing touched")
        return out
    floor = float(np.percentile(live, 5))
    active = live[live >= np.median(live)]
    sig_p = float(np.mean(10 ** (active / 10.0)))
    out["signal_db"] = round(_db(sig_p), 1)

    # ── ਸ਼ਾਂਤ ਪਲ ਲੱਭੋ, ਫਿਰ ਵੇਖੋ ਉਹਨਾਂ ਵਿੱਚ ਸੁਰ ਤਾਂ ਨਹੀਂ ──
    quiet = (lev > SILENCE_DB) & (lev <= floor + QUIET_ABOVE_FLOOR_DB)
    runs = _runs(quiet, max(1, int(round(MIN_RUN_S / FRAME_S))))
    cols, times, lvls = [], [], []
    budget = int(60.0 * sr / HOP)                        # ਵੱਧ ਤੋਂ ਵੱਧ ~60 s ਦੇ ਸ਼ਾਂਤ frames ਕਾਫ਼ੀ ਹਨ
    step = max(1, int(math.ceil(sum(b - a for a, b in runs) * fn / HOP / max(budget, 1))))
    for ri, (a, b) in enumerate(runs):
        if ri % step:
            continue
        seg = Y[a * fn: b * fn]
        if len(seg) < N_FFT * 2:
            continue
        P = _stft_power(seg, sr)[:, 2:-2]                # ਕਿਨਾਰਿਆਂ ਦੇ frames ਛੱਡੋ
        if P.shape[1] < 2:
            continue
        ts = tonal_share(P, sr)
        ok = ts < TONAL_MAX
        if ok.any():
            cols.append(P[:, ok])
            times += [(a * fn + (2 + i) * HOP) / float(sr) for i in np.nonzero(ok)[0]]
            lvls += list(10.0 * np.log10(np.maximum(P[:, ok].sum(0), 1e-30)))
    pause_s = sum(c.shape[1] for c in cols) * HOP / float(sr) * step
    out["pause_s"] = round(pause_s, 1)

    if pause_s >= MIN_PAUSE_S:
        C = np.concatenate(cols, axis=1)
        N = np.percentile(C, 25, axis=1) / 0.2877          # ਹੇਠਲਾ ਚੌਥਾਈ → ਔਸਤ (ਸਾਹ / ਖੜਕਾ ਗਿਣਤੀ ਵਿੱਚ ਨਹੀਂ ਆਉਂਦੇ)
        N = np.minimum(N, C.mean(1) * 1.5)
        t = np.array(times)
        half = np.median(t)
        first, second = C[:, t <= half], C[:, t > half]
        drift = 0.0
        if min(first.shape[1], second.shape[1]) * HOP / float(sr) >= 0.4:
            b1, b2 = _bands(first.mean(1), sr), _bands(second.mean(1), sr)
            ok = (b1 > 0) & (b2 > 0)
            drift = float(np.mean(np.abs(10 * np.log10(b1[ok] / b2[ok])))) if ok.any() else 0.0
        wobble = float(np.std(lvls)) if len(lvls) > 4 else 0.0
        out["steady_db"] = round(max(drift, wobble), 1)
        kind = "changing" if (drift > STEADY_BAND_DB or wobble > STEADY_LEVEL_DB) else "steady"
        learned = True
    else:
        # ── ਸੰਗੀਤ ਰੁਕਦਾ ਨਹੀਂ: ਹਰ ਆਵਿਰਤੀ ਦੇ ਸਭ ਤੋਂ ਸ਼ਾਂਤ 10% ਪਲ, ਲਕੀਰਾਂ ਕੱਢ ਕੇ (median) ──
        from scipy.ndimage import percentile_filter
        blocks, nblk = [], 6
        blk = int(CHUNK_S * sr)
        starts = np.linspace(0, max(0, len(Y) - blk), nblk).astype(int) if len(Y) > blk else [0]
        for s0 in sorted(set(int(v) for v in starts)):
            seg = Y[s0:s0 + blk]
            if len(seg) >= N_FFT * 4:
                blocks.append(_stft_power(seg, sr))
        if not blocks:
            out.update(why_pa="recording ਬਹੁਤ ਛੋਟੀ ਹੈ — ਕੁਝ ਨਹੀਂ ਛੇੜਿਆ", why_en="too short — nothing touched")
            return out
        C = np.concatenate(blocks, axis=1)
        q10, q25 = np.percentile(C, 10, axis=1), np.percentile(C, 25, axis=1)
        # ਅਸਲ ਸ਼ੋਰ ਦਾ ਫ਼ਰਸ਼ ਹਰ ਆਵਿਰਤੀ ਉੱਤੇ "ਕੰਬਦਾ" ਹੈ (exponential ਵੰਡ: q25/q10 ≈ 2.7). ਤਾਨਪੁਰੇ / ਹਾਰਮੋਨੀਅਮ ਦੀ
        # ਟਿਕੀ ਹੋਈ ਸੁਰ (ਅਤੇ ਉਸ ਦੀਆਂ ਲਕੀਰਾਂ ਵਿਚਲੀ ਥਾਂ) ਨਹੀਂ ਕੰਬਦੀ (≈ 1), ਅਤੇ ਚੁੱਪ ਵਾਲਾ ਸੰਗੀਤ ਬਹੁਤ ਵੱਧ (≫ 4).
        ratio = q25 / np.maximum(q10, 1e-30)
        like = (ratio > NOISE_TAIL[0]) & (ratio < NOISE_TAIL[1]) & (q10 > 1e-18)
        f = np.fft.rfftfreq(N_FFT, 1.0 / sr)
        band = (f >= 300.0) & (f <= min(10000.0, sr / 2 - 1))
        share = float(np.mean(like[band])) if band.any() else 0.0
        out["floor_share"] = round(share, 2)
        if share < MIN_FLOOR_SHARE:
            out.update(sure=False,
                       why_pa="ਸੰਗੀਤ ਕਿਤੇ ਰੁਕਦਾ ਨਹੀਂ ਅਤੇ ਉਸ ਦੇ ਹੇਠ ਕੋਈ ਇਕਸਾਰ ਸ਼ੋਰ ਨਹੀਂ ਦਿਸਿਆ (ਜੋ ਚੱਲਦਾ ਹੈ ਉਹ ਸੁਰ ਹੈ) — ਕੁਝ ਨਹੀਂ ਛੇੜਿਆ",
                       why_en="the music never stops and no steady noise floor shows under it (what keeps sounding "
                              "is musical) — nothing touched")
            return out
        est = q10 / 0.105
        idx = np.nonzero(like)[0]
        # ਸ਼ੋਰ ਦਾ spectrum ਪੱਧਰਾ ਹੁੰਦਾ ਹੈ, ਉਸ ਵਿੱਚ ਪਤਲੀਆਂ ਚੋਟੀਆਂ ਨਹੀਂ ਹੁੰਦੀਆਂ: ਆਸ-ਪਾਸ ਦੀਆਂ "ਵਾਦੀਆਂ" ਲਓ (ਹੇਠਲਾ 20%),
        # ਅਤੇ ਜਿੱਥੇ ਸੁਰਾਂ ਸੰਘਣੀਆਂ ਹਨ ਉੱਥੇ ਸਾਫ਼ ਹਿੱਸੇ ਦੇ ਪੱਧਰ ਤੋਂ 6 dB ਤੋਂ ਵੱਧ ਉੱਪਰ ਨਾ ਮੰਨੋ (ਘੱਟ ਮੰਨਣਾ ਸੁਰੱਖਿਅਤ ਹੈ).
        valley = percentile_filter(est[idx], 20, size=97, mode="nearest")
        N = np.interp(np.arange(len(est)), idx, valley)
        trusted = like & band & (ratio > 2.3) & (ratio < 3.2)
        if trusted.sum() >= 40:
            N = np.minimum(N, 4.0 * float(np.median(est[trusted])))
        N = np.minimum(N, est)                              # ਕਿਸੇ ਵੀ ਆਵਿਰਤੀ ਉੱਤੇ ਉੱਥੇ ਮਾਪੇ ਤੋਂ ਵੱਧ ਨਹੀਂ
        kind, learned = "under_music", False

    noise_p = _power_of_profile(N)
    snr = _db(sig_p) - _db(noise_p) if noise_p > 0 else 200.0
    out["noise_db"] = round(_db(noise_p), 1) if noise_p > 0 else None
    out["snr_db"] = round(snr, 1)
    s = _suggest(snr)
    if noise_p <= 0 or _db(noise_p) < -80.0 or s <= 0:
        out.update(kind="none", strength=0.0, profile=None,
                   why_pa=f"ਸ਼ੋਰ ਪ੍ਰਦਰਸ਼ਨ ਤੋਂ {snr:.0f} dB ਹੇਠ ਹੈ — ਸੁਣਦਾ ਨਹੀਂ, ਇਸ ਲਈ ਕੁਝ ਨਹੀਂ ਛੇੜਿਆ",
                   why_en=f"noise sits {snr:.0f} dB under the performance — inaudible, nothing touched")
        return out
    out["profile"] = N.astype(np.float32)
    if kind == "steady":
        out.update(kind=kind, strength=s,
                   why_pa=f"ਖ਼ਾਲੀ ਥਾਵਾਂ ({pause_s:.1f} s) ਵਿੱਚ ਇਕਸਾਰ ਸ਼ੋਰ ਮਿਲਿਆ, ਪ੍ਰਦਰਸ਼ਨ ਤੋਂ {snr:.0f} dB ਹੇਠ → {int(s * 100)}% ਸਫ਼ਾਈ",
                   why_en=f"steady noise found in the pauses ({pause_s:.1f} s), {snr:.0f} dB under the performance "
                          f"→ {int(s * 100)}% cleaning")
    elif kind == "changing":
        s = min(s, 0.3)
        out.update(kind=kind, strength=s, sure=False,
                   why_pa=f"ਖ਼ਾਲੀ ਥਾਵਾਂ ਦਾ ਸ਼ੋਰ ਬਦਲਦਾ ਰਹਿੰਦਾ ਹੈ ({out['steady_db']} dB) — ਇਹ ਤਰੀਕਾ ਸਿਰਫ਼ ਇਕਸਾਰ ਸ਼ੋਰ ਲਈ ਸੁਰੱਖਿਅਤ ਹੈ; "
                          f"ਸਿਰਫ਼ ਹਲਕੀ {int(s * 100)}% ਸਫ਼ਾਈ. ਬੋਲਾਂ ਲਈ '🧠 AI ਸ਼ੋਰ' ਵਰਤ ਕੇ ਵੇਖੋ.",
                   why_en=f"the noise in the pauses keeps changing ({out['steady_db']} dB) — this method is only safe for "
                          f"steady noise; light {int(s * 100)}% only. For speech try 'AI denoise'.")
    else:
        s = min(s, 0.4)
        out.update(kind=kind, strength=s, sure=False,
                   why_pa=f"ਸੰਗੀਤ ਕਿਤੇ ਰੁਕਦਾ ਨਹੀਂ, ਇਸ ਲਈ ਸ਼ੋਰ ਦਾ ਅੰਦਾਜ਼ਾ ਸੰਗੀਤ ਦੇ ਹੇਠੋਂ ਲਾਇਆ (ਘੱਟ ਪੱਕਾ), ਲਗਭਗ {snr:.0f} dB ਹੇਠ "
                          f"→ ਸਾਵਧਾਨੀ ਨਾਲ {int(s * 100)}%",
                   why_en=f"the music never stops, so the noise was estimated from under it (less sure), about {snr:.0f} dB "
                          f"down → a careful {int(s * 100)}%")
    out["learned"] = learned
    return out


# ═════════════════════════════════════════════════════════════════════════════
#  2. ਸਫ਼ਾਈ, ਪਹਿਰੇ ਹੇਠ
# ═════════════════════════════════════════════════════════════════════════════
def _gain(Ps, N, strength):
    alpha = 1.0 + strength
    gmin = 10 ** (-(6.0 + 14.0 * strength) / 20.0)
    return np.clip(1.0 - alpha * N[:, None] / np.maximum(Ps, 1e-20), gmin, 1.0)


def _smooth_power(P):
    from scipy.ndimage import uniform_filter
    return uniform_filter(P, size=(3, 5), mode="nearest")


def _losses(P, Ps, N, strength):
    """ਇਸ ਮਾਤਰਾ ਨਾਲ ਕੀ ਘਟੇਗਾ: (ਹਲਕੇ ਵੇਰਵੇ dB, ਉੱਚੇ ਹਿੱਸੇ dB, ਸ਼ੋਰ dB, ਹਟਾਏ ਹਿੱਸੇ ਵਿੱਚ ਪ੍ਰਦਰਸ਼ਨ ਦਾ ਹਿੱਸਾ)."""
    from scipy.ndimage import uniform_filter
    G = uniform_filter(_gain(Ps, N, strength), size=(3, 3), mode="nearest")
    r = Ps / np.maximum(N[:, None], 1e-20)
    detail, strong, noise = (r > 4.0) & (r <= 100.0), r > 100.0, r <= 2.0
    G2 = G * G

    def loss(m):
        den = float(P[m].sum())
        return 10.0 * math.log10(max(float((G2 * P)[m].sum()) / den, 1e-12)) if den > 0 else 0.0
    removed = (1.0 - G) ** 2 * P
    tot = float(removed.sum())
    share = float(removed[r > 4.0].sum()) / tot if tot > 0 else 0.0
    return loss(detail), loss(strong), loss(noise), share


def choose_strength(y, sr, judgement, strength=None):
    """ਪਹਿਰਾ: ਸੁਝਾਈ ਮਾਤਰਾ ਤੋਂ ਸ਼ੁਰੂ ਕਰ ਕੇ, ਜਦ ਤੱਕ ਪ੍ਰਦਰਸ਼ਨ ਦਾ ਨੁਕਸਾਨ ਹੱਦ ਵਿੱਚ ਨਾ ਆ ਜਾਵੇ, ਮਾਤਰਾ ਘਟਾਓ.
    ਮਾਪ ਗੀਤ ਦੇ ਤਿੰਨ ਹਿੱਸਿਆਂ (15%, 50%, 85%) ਉੱਤੇ. → (ਮਾਤਰਾ, ਮਾਪ dict, ਕੋਸ਼ਿਸ਼ਾਂ)"""
    N = np.asarray(judgement["profile"], np.float64)
    Y = np.asarray(y, np.float32)
    blk = int(CHUNK_S * sr)
    if len(Y) <= blk * 3:
        parts = [Y]
    else:
        parts = [Y[int(f * len(Y)) - blk // 2: int(f * len(Y)) + blk // 2] for f in (0.15, 0.5, 0.85)]
    P = np.concatenate([_stft_power(p, sr) for p in parts if len(p) >= N_FFT * 4], axis=1)
    Ps = _smooth_power(P)
    s = float(judgement["strength"] if strength is None else strength)
    learned = bool(judgement.get("learned", True))
    tries = []
    while True:
        d, st, nz, share = _losses(P, Ps, N, s)
        tries.append({"strength": round(s, 2), "detail_db": round(d, 2), "strong_db": round(st, 2),
                      "noise_db": round(nz, 1), "performance_share": round(share, 3)})
        good = d >= -DETAIL_LOSS_MAX_DB and st >= -STRONG_LOSS_MAX_DB and (learned or share <= SHARE_MAX)
        if good or s <= MIN_STRENGTH + 1e-9:
            break
        s = max(MIN_STRENGTH, s - 0.15)
    ok = good
    return (s if ok else 0.0), tries[-1], tries


def clean(y, sr, judgement, strength=None, guard=True, progress=None):
    """ਸਿੱਖੇ ਹੋਏ ਸ਼ੋਰ ਨੂੰ ਘਟਾਓ (Wiener gain, ਨਰਮ; ਕਦੇ ਵੀ ਪੂਰਾ ਨਹੀਂ ਕੱਟਦਾ). ਲੰਬੀ recording ਟੁਕੜਿਆਂ ਵਿੱਚ.
    → (ਸਾਫ਼, report, ਹਟਾਇਆ ਹੋਇਆ ਹਿੱਸਾ = ਅਸਲ − ਸਾਫ਼)"""
    from scipy.ndimage import uniform_filter
    from scipy.signal import istft, stft
    Y = np.asarray(y, np.float32)
    rep = {"kind": judgement.get("kind"), "asked": float(judgement.get("strength") or 0.0) if strength is None
           else float(strength), "strength": 0.0, "tries": [], "why_pa": judgement.get("why_pa", ""),
           "why_en": judgement.get("why_en", ""), "snr_db": judgement.get("snr_db"), "pause_s": judgement.get("pause_s")}
    if judgement.get("profile") is None or rep["asked"] <= 0 or len(Y) < N_FFT * 4:
        return Y.copy(), rep, None
    N = np.asarray(judgement["profile"], np.float64)
    if guard:
        s, last, tries = choose_strength(Y, sr, judgement, rep["asked"])
        rep.update(tries=tries, **{k: last[k] for k in ("detail_db", "strong_db", "noise_db", "performance_share")})
        if s <= 0:
            rep["note_pa"] = "ਸਭ ਤੋਂ ਹਲਕੀ ਸਫ਼ਾਈ ਵੀ ਪ੍ਰਦਰਸ਼ਨ ਨੂੰ ਹੱਦ ਤੋਂ ਵੱਧ ਛੇੜਦੀ ਸੀ — ਕੁਝ ਨਹੀਂ ਹਟਾਇਆ"
            rep["note_en"] = "even the lightest cleaning touched the performance too much — nothing removed"
            return Y.copy(), rep, None
        if s < rep["asked"] - 1e-9:
            rep["note_pa"] = f"ਪਹਿਰੇ ਨੇ ਮਾਤਰਾ {int(rep['asked'] * 100)}% ਤੋਂ {int(round(s * 100))}% ਕੀਤੀ (ਹਲਕੇ ਵੇਰਵੇ ਬਚਾਉਣ ਲਈ)"
            rep["note_en"] = f"the guard lowered the amount from {int(rep['asked'] * 100)}% to {int(round(s * 100))}%"
    else:
        s = rep["asked"]
    rep["strength"] = round(s, 2)

    X = Y if Y.ndim > 1 else Y[:, None]
    out = np.zeros_like(X)
    blk, ov = int(CHUNK_S * sr), int(0.5 * sr)
    pos, n = 0, len(X)
    fade = np.linspace(0.0, 1.0, ov, dtype=np.float32)
    while pos < n:
        seg = X[pos:pos + blk + ov]
        if len(seg) < N_FFT * 2:                               # ਬਹੁਤ ਛੋਟੀ ਪੂਛ: ਜਿਉਂ ਦੀ ਤਿਉਂ
            res = seg.copy()
        else:
            Z = [stft(seg[:, c].astype(np.float64), fs=sr, nperseg=N_FFT, noverlap=N_FFT - HOP, boundary="even")[2]
                 for c in range(seg.shape[1])]
            P = np.mean([z.real ** 2 + z.imag ** 2 for z in Z], axis=0)
            G = uniform_filter(_gain(_smooth_power(P), N, s), size=(3, 3), mode="nearest")
            res = np.zeros_like(seg)
            for c, z in enumerate(Z):
                r = istft(z * G, fs=sr, nperseg=N_FFT, noverlap=N_FFT - HOP, boundary=True)[1]
                m = min(len(r), len(seg))
                res[:m, c] = r[:m]
        if pos == 0:
            out[:len(res)] = res
        else:
            k = min(ov, len(res))
            out[pos:pos + k] = out[pos:pos + k] * (1 - fade[:k, None]) + res[:k] * fade[:k, None]
            out[pos + k:pos + len(res)] = res[k:]
        pos += blk
        if progress:
            try:
                progress(min(100, int(100.0 * pos / n)), "🧹")
            except Exception:
                pass
    out = out if Y.ndim > 1 else out[:, 0]
    removed = (Y - out).astype(np.float32)
    return out.astype(np.float32), rep, removed


def smart_clean(y, sr, judgement=None, progress=None):
    """ਮਾਪ → ਫ਼ੈਸਲਾ → ਪਹਿਰੇ ਹੇਠ ਸਫ਼ਾਈ. → (y, report, removed ਜਾਂ None)"""
    j = judgement if judgement is not None else judge(y, sr)
    return clean(y, sr, j, progress=progress)


def step_text(rep):
    """ਇੱਕ ਸਤਰ ਰਿਪੋਰਟ ਲਈ."""
    if not rep.get("strength"):
        return "🧠 ਸ਼ੋਰ: " + (rep.get("note_pa") or rep.get("why_pa") or "ਕੁਝ ਨਹੀਂ ਛੇੜਿਆ")
    t = (f"🧠 ਸ਼ੋਰ: {rep.get('why_pa', '')} · ਲੱਗੀ {int(round(rep['strength'] * 100))}% — ਸ਼ੋਰ {rep.get('noise_db', 0):+.0f} dB, "
         f"ਹਲਕੇ ਵੇਰਵੇ {rep.get('detail_db', 0):+.1f} dB, ਉੱਚੇ ਹਿੱਸੇ {rep.get('strong_db', 0):+.2f} dB")
    if rep.get("note_pa"):
        t += f" · {rep['note_pa']}"
    return t


def public(j):
    """ਫ਼ੈਸਲਾ, ਵੱਡੀ profile ਤੋਂ ਬਿਨਾਂ (JSON / ਰਿਪੋਰਟ ਲਈ)."""
    return {k: v for k, v in j.items() if k != "profile"}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    import voice_rescue as vr
    y_ = vr.load(sys.argv[1])
    j_ = judge(y_, vr.SR)
    print({k: v for k, v in public(j_).items()})
    out_, rep_, rem_ = clean(y_, vr.SR, j_)
    print(step_text(rep_))
    if rem_ is not None and len(sys.argv) > 2:
        vr.save(sys.argv[2], out_)
        vr.save(sys.argv[2].rsplit(".", 1)[0] + "_removed.wav", rem_)
