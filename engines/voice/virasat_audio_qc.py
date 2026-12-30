#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
virasat_audio_qc.py — ਨਿਗਰਾਨ (audio quality monitor + repair) for Virasat narration.

Root cause measured 2026-09-03 on "Morcha Guru Ka Bagh" (Gemini TTS, voice Charon), per Gurpreet:
"ਪਹਿਲਾਂ ਸਹੀ ਸ਼ੁਰੂ ਹੁੰਦਾ ਹੈ, ਬਾਅਦ ਵਿੱਚ speed ਤੇਜ਼ ਤੇ ਆਵਾਜ਼ ਘਟ ਜਾਂਦੀ ਹੈ, 3-4 ਮਿੰਟ ਬਾਅਦ ਫਟੇ ਸਪੀਕਰ ਵਰਗੀ":
  inside ONE Gemini call the voice drifts with time —
    speech level   −20 dB → −46 dB over 4.5 min  (steady ≈ −2.5 dB per 30 s)
    syllable rate   7.0 → 8.2 /s  (+15 %)
    spectral centroid 2100 → 1350 Hz (duller), spectral flatness up (hissier)
  and a FRESH call resets to full level (seen at the split boundary inside chunk c02_001).
  The old chapter-level dynamic loudnorm then lifted the dull, hissy tail by 20+ dB = "blown speaker".

So the studio now has a monitor (ਨਿਗਰਾਨ) that runs after EVERY rendered chunk:
  analyze()  → per-window speech level / syllable rate / centroid / flatness / clipping / silence
  judge()    → grade A/B/C/F + named problems (fade, speedup, dull, hiss, clip, noisy, rate, dropout)
  repair()   → de-fade gain envelope + piecewise tempo correction (level + pace restored; the tail's
               timbre stays a little duller — a re-render with short calls is the real fix)
  normalize_static() → one static gain per chunk so every chunk sits at the same speech level
  measure_loudness() / static_gain_fx() → chapter-level STATIC gain to −16 LUFS (never dynamic)

All thresholds are RELATIVE to each window (a decayed tail must not be mistaken for silence).
CLI:  python3 virasat_audio_qc.py <wav|mp3> [--chars N] [--win 15] [--repair out.wav] [--json]
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
SR = 24000
NFFT, HOP = 2048, 512

# thresholds (measured on Gemini/MMS output; see module doc)
FADE_DB = 4.0          # speech level drop from the opening window → "fade"
SPEEDUP_PCT = 10.0     # syllable-rate rise → "speedup"
DULL_PCT = 25.0        # spectral-centroid drop → "dull"
HISS_RATIO = 1.6       # flatness rise → "hiss"
CLIP_PCT = 0.05        # samples ≥ 0.985 FS
SNR_MIN_DB = 20.0      # speech − noise floor
CHARS_PER_S = (9.0, 24.0)   # plausible Punjabi narration band (Morcha: 17)
DROPOUT_SIL_PCT = 75.0      # near-silent frames in one window (relative)


# ── decoding ────────────────────────────────────────────────────────────────
def load_audio(path, sr: int = SR):
    """Any audio file → float32 mono at `sr` (ffmpeg pipe; wav via soundfile)."""
    p = Path(path)
    if p.suffix.lower() == ".wav":
        import soundfile as sf
        y, s = sf.read(str(p), dtype="float32")
        if y.ndim > 1:
            y = y.mean(1)
        if s != sr:
            import librosa
            y = librosa.resample(y, orig_sr=s, target_sr=sr)
        return np.ascontiguousarray(y, dtype=np.float32), sr
    out = subprocess.run([FFMPEG, "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).copy(), sr


def save_wav(path, y, sr: int = SR):
    import soundfile as sf
    sf.write(str(path), np.clip(y, -1.0, 1.0).astype(np.float32), sr)


# ── features ────────────────────────────────────────────────────────────────
def _frame_db(y: np.ndarray) -> np.ndarray:
    import librosa
    rms = librosa.feature.rms(y=y, frame_length=NFFT, hop_length=HOP)[0]
    return 20.0 * np.log10(rms + 1e-9)


def _window_features(seg: np.ndarray, sr: int) -> dict:
    """Relative-threshold features for one window of audio."""
    import librosa
    db = _frame_db(seg)
    if db.size < 4:
        return None
    wmax = float(np.percentile(db, 95))
    voiced = db > (wmax - 20.0)
    quiet = db < (wmax - 35.0)
    if voiced.sum() < 3:
        return None
    lin = 10 ** (db[voiced] / 10.0)
    speech_db = float(10.0 * np.log10(np.mean(lin) + 1e-12))
    voiced_s = float(voiced.sum() * HOP / sr)
    env = librosa.onset.onset_strength(y=seg, sr=sr, hop_length=256)
    peaks = librosa.util.peak_pick(env, pre_max=3, post_max=3, pre_avg=6, post_avg=6, delta=0.35, wait=4)
    rate = float(len(peaks) / voiced_s) if voiced_s > 0.8 else float("nan")
    S = np.abs(librosa.stft(seg, n_fft=NFFT, hop_length=HOP))
    n = min(S.shape[1], voiced.size)
    vm = voiced[:n]
    cent = librosa.feature.spectral_centroid(S=S[:, :n], sr=sr)[0]
    flat = librosa.feature.spectral_flatness(S=S[:, :n])[0]
    roll = librosa.feature.spectral_rolloff(S=S[:, :n], sr=sr, roll_percent=0.99)[0]
    return {"speech_db": round(speech_db, 2), "rate": round(rate, 2) if rate == rate else None,
            "centroid": round(float(np.mean(cent[vm])), 0), "flatness": round(float(np.mean(flat[vm])), 4),
            "bandwidth": round(float(np.percentile(roll[vm], 90)), 0),
            "sil_pct": round(float(100.0 * np.mean(quiet)), 1),
            "clip_pct": round(float(100.0 * np.mean(np.abs(seg) >= 0.985)), 3),
            "wmax_db": round(wmax, 1)}


def analyze(path_or_array, sr: int = SR, win: float = 15.0, chars: int | None = None) -> dict:
    """Timeline of the voice: one row per `win` seconds + a summary of the drift."""
    if isinstance(path_or_array, (str, Path)):
        y, sr = load_audio(path_or_array, sr)
        name = str(path_or_array)
    else:
        y, name = np.asarray(path_or_array, dtype=np.float32), "<array>"
    dur = len(y) / sr
    rows = []
    t = 0.0
    while t < dur:
        seg = y[int(t * sr): int(min(dur, t + win) * sr)]
        if len(seg) < sr * 3 and rows:
            break
        f = _window_features(seg, sr)
        if f:
            f["t"] = round(t, 1)
            rows.append(f)
        t += win
    db_all = _frame_db(y) if len(y) > NFFT else np.array([-90.0])
    noise_floor = float(np.percentile(db_all, 5))
    voiced_all = db_all > (float(np.percentile(db_all, 95)) - 20.0)
    speech_med = float(np.median(db_all[voiced_all])) if voiced_all.any() else -90.0
    s = {"file": name, "seconds": round(dur, 1), "sample_rate": sr, "windows": len(rows), "win_s": win,
         "peak_db": round(float(20 * np.log10(np.max(np.abs(y)) + 1e-9)), 1) if len(y) else -90.0,
         "noise_floor_db": round(noise_floor, 1), "speech_db_median": round(speech_med, 1),
         "snr_db": round(speech_med - noise_floor, 1), "clip_pct": round(float(100 * np.mean(np.abs(y) >= 0.985)), 3),
         "chars": chars, "chars_per_s": round(chars / dur, 2) if chars and dur > 0 else None}
    if rows:
        lv = np.array([r["speech_db"] for r in rows])
        rt = np.array([r["rate"] if r["rate"] is not None else np.nan for r in rows])
        ce = np.array([r["centroid"] for r in rows]); fl = np.array([r["flatness"] for r in rows])
        head = slice(0, max(1, min(2, len(rows))))
        s["level_first_db"] = round(float(lv[head].max()), 1)
        s["level_min_db"] = round(float(lv[1:].min() if len(lv) > 1 else lv[0]), 1)
        s["level_drop_db"] = round(float(s["level_first_db"] - s["level_min_db"]), 1)
        s["level_last_db"] = round(float(lv[-1]), 1)
        if np.isfinite(rt).sum() >= 2:
            r0 = float(np.nanmean(rt[head])); rmax = float(np.nanmax(rt[1:])) if len(rt) > 1 else r0
            s["rate_first"] = round(r0, 2); s["rate_max"] = round(rmax, 2)
            s["rate_rise_pct"] = round(100.0 * (rmax - r0) / r0, 1) if r0 > 0 else 0.0
        else:
            s["rate_first"] = s["rate_max"] = None; s["rate_rise_pct"] = 0.0
        s["centroid_first"] = round(float(ce[head].mean()), 0); s["centroid_last"] = round(float(ce[-1]), 0)
        s["centroid_drop_pct"] = round(100.0 * (s["centroid_first"] - s["centroid_last"]) / max(1.0, s["centroid_first"]), 1)
        s["flatness_ratio"] = round(float(fl[-1] / max(1e-6, fl[head].mean())), 2)
        s["bandwidth_hz"] = rows[0]["bandwidth"]
        s["max_sil_pct"] = max(r["sil_pct"] for r in rows)
    s["timeline"] = rows
    return s


def judge(a: dict, chars: int | None = None, engine: str | None = None) -> dict:
    """Grade the analysis. A = clean, B = minor, C = drifted but repairable, F = broken."""
    problems = []
    if a.get("windows", 0) == 0 or a.get("seconds", 0) < 0.4:
        return {"ok": False, "grade": "F", "problems": ["empty"], "summary": _summary(a)}
    if a.get("level_drop_db", 0) > FADE_DB:
        problems.append(f"fade:{a['level_drop_db']}dB")
    if a.get("rate_rise_pct", 0) > SPEEDUP_PCT:
        problems.append(f"speedup:+{a['rate_rise_pct']}%")
    if a.get("centroid_drop_pct", 0) > DULL_PCT:
        problems.append(f"dull:-{a['centroid_drop_pct']}%")
    if a.get("flatness_ratio", 1) > HISS_RATIO and a.get("snr_db", 99) < 35:
        problems.append(f"hiss:x{a['flatness_ratio']}")
    if a.get("clip_pct", 0) > CLIP_PCT:
        problems.append(f"clip:{a['clip_pct']}%")
    if a.get("snr_db", 99) < SNR_MIN_DB:
        problems.append(f"noisy:snr{a['snr_db']}dB")
    if a.get("max_sil_pct", 0) > DROPOUT_SIL_PCT and a["windows"] > 1:
        problems.append(f"dropout:{a['max_sil_pct']}%silent")
    cps = a.get("chars_per_s") if chars is None else (chars / a["seconds"] if a["seconds"] else None)
    if cps is not None:
        if cps > CHARS_PER_S[1]:
            problems.append(f"rate:fast {cps:.1f}c/s")
        elif cps < CHARS_PER_S[0]:
            problems.append(f"rate:slow {cps:.1f}c/s")
    hard = [p for p in problems if p.split(":")[0] in ("clip", "noisy", "dropout", "rate", "empty")]
    if hard:
        grade = "F"
    elif problems:
        grade = "C"
    elif a.get("level_drop_db", 0) > 2.0 or a.get("rate_rise_pct", 0) > 5.0:
        grade = "B"
    else:
        grade = "A"
    return {"ok": grade in ("A", "B"), "grade": grade, "problems": problems, "repairable": grade == "C",
            "summary": _summary(a)}


def _summary(a: dict) -> dict:
    keys = ("seconds", "level_first_db", "level_min_db", "level_drop_db", "rate_first", "rate_max", "rate_rise_pct",
            "centroid_first", "centroid_last", "snr_db", "peak_db", "clip_pct", "chars_per_s", "bandwidth_hz", "sample_rate")
    return {k: a.get(k) for k in keys if k in a}


def qc(path, chars: int | None = None, win: float = 15.0) -> dict:
    """analyze + judge in one call (what the pipeline runs after every chunk)."""
    a = analyze(path, win=win, chars=chars)
    v = judge(a, chars=chars)
    v["timeline"] = [{k: r[k] for k in ("t", "speech_db", "rate", "centroid", "sil_pct")} for r in a["timeline"]]
    return v


# ── repair ──────────────────────────────────────────────────────────────────
def _low_energy_cut(db: np.ndarray, frame: int, span: int) -> int:
    lo, hi = max(1, frame - span), min(len(db) - 2, frame + span)
    if hi <= lo:
        return frame
    return int(lo + np.argmin(db[lo:hi]))


def repair(src, dst, max_gain_db: float = 36.0, win: float = 6.0, hop: float = 3.0, fix_tempo: bool = True,
           min_factor: float = 0.70, seg_s: float = 10.0, target_db: float | None = None) -> dict:
    """De-fade (time-varying gain, lift only) + piecewise tempo so the pace of the opening is kept.
    Writes `dst` (wav). Returns before/after summaries. Level and pace are restored; timbre of a
    heavily decayed tail stays duller — a fresh short render is the real fix.
    min_factor 0.70: Gemini tails ran up to +38 % fast (needs 1/1.38 ≈ 0.72) — 0.85 left them fast."""
    import librosa
    y, sr = load_audio(src)
    dur = len(y) / sr
    centers, levels, rates = [], [], []
    t = 0.0
    while t + win * 0.5 < dur:
        seg = y[int(t * sr): int(min(dur, t + win) * sr)]
        f = _window_features(seg, sr) if len(seg) > sr else None
        if f:
            centers.append(t + min(win, dur - t) / 2); levels.append(f["speech_db"]); rates.append(f["rate"] or np.nan)
        t += hop
    before = _summary(analyze(y, sr, chars=None))
    if len(centers) < 2:
        save_wav(dst, y, sr)
        return {"before": before, "after": before, "gain_db_max": 0.0, "tempo_min": 1.0, "note": "too short to repair"}
    levels = np.array(levels); rates = np.array(rates, dtype=float)
    base_level = float(target_db) if target_db is not None else float(np.max(levels[:2]))
    gain = np.clip(base_level - levels, 0.0, max_gain_db)
    k = np.ones(3) / 3.0
    gain_s = np.convolve(np.pad(gain, 1, mode="edge"), k, mode="valid")
    g_samp = np.interp(np.arange(len(y)) / sr, centers, gain_s)
    y = y * (10.0 ** (g_samp / 20.0))
    pk = float(np.max(np.abs(y))) if len(y) else 0.0
    if pk > 0.97:
        y *= 0.97 / pk
    tempo_min = 1.0
    if fix_tempo and np.isfinite(rates).sum() >= 3:
        r0 = float(np.nanmedian(rates[:2]))
        factors = np.clip(r0 / np.where(np.isfinite(rates), rates, r0), min_factor, 1.0)
        factors = np.convolve(np.pad(factors, 1, mode="edge"), k, mode="valid")
        db = _frame_db(y)
        n_seg = max(1, int(round(dur / seg_s)))
        bounds = [0]
        for i in range(1, n_seg):
            fr = int(i * seg_s * sr / HOP)
            bounds.append(_low_energy_cut(db, fr, int(2.0 * sr / HOP)) * HOP)
        bounds.append(len(y))
        pieces = []
        with tempfile.TemporaryDirectory() as td:
            for i in range(len(bounds) - 1):
                a, b = bounds[i], bounds[i + 1]
                if b - a < sr // 4:
                    continue
                mid = (a + b) / 2 / sr
                f = float(np.interp(mid, centers, factors))
                part = y[a:b]
                if abs(1.0 - f) >= 0.02:
                    tempo_min = min(tempo_min, f)
                    pin, pout = Path(td) / f"p{i}.wav", Path(td) / f"p{i}_t.wav"
                    save_wav(pin, part, sr)
                    subprocess.run([FFMPEG, "-y", "-v", "error", "-i", str(pin), "-af", f"atempo={f:.4f}", str(pout)],
                                   check=True, timeout=300)
                    part, _ = load_audio(pout, sr)
                pieces.append(part)
        y = np.concatenate(pieces) if pieces else y
    save_wav(dst, y, sr)
    after = _summary(analyze(dst, sr))
    return {"before": before, "after": after, "gain_db_max": round(float(gain.max()), 1), "tempo_min": round(tempo_min, 3)}


def normalize_static(path, target_speech_db: float = -20.0, tp_db: float = -1.0) -> float:
    """One static gain so this chunk's speech sits at target (peak-safe). In place. Returns gain dB."""
    y, sr = load_audio(path)
    if len(y) < NFFT * 2:
        return 0.0
    db = _frame_db(y)
    voiced = db > (float(np.percentile(db, 95)) - 20.0)
    level = float(10 * np.log10(np.mean(10 ** (db[voiced] / 10.0)) + 1e-12)) if voiced.any() else -90.0
    gain = target_speech_db - level
    peak = float(20 * np.log10(np.max(np.abs(y)) + 1e-9))
    gain = min(gain, tp_db - peak)
    if abs(gain) < 0.3:
        return 0.0
    y = y * (10.0 ** (gain / 20.0))
    tmp = Path(path).with_suffix(".norm.tmp.wav")
    save_wav(tmp, y, sr)
    tmp.replace(path)
    return round(gain, 2)


# ── chapter-level STATIC loudness ───────────────────────────────────────────
def measure_loudness(path) -> dict:
    """ffmpeg loudnorm first pass → integrated LUFS, true peak, LRA (no audio written)."""
    r = subprocess.run([FFMPEG, "-v", "info", "-nostats", "-i", str(path), "-af",
                        "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=1800)
    txt = r.stderr
    i = txt.rfind("{"); j = txt.rfind("}")
    if i < 0 or j < 0:
        raise RuntimeError("loudnorm measurement failed: " + txt[-300:])
    m = json.loads(txt[i:j + 1])
    return {"input_i": float(m["input_i"]), "input_tp": float(m["input_tp"]), "input_lra": float(m["input_lra"]),
            "input_thresh": float(m["input_thresh"])}


def static_gain_fx(path, target_i: float = -16.0, tp: float = -1.5) -> tuple[str, dict]:
    """Return an ffmpeg `volume=` filter that brings the file to target LUFS with a STATIC gain,
    capped so the true peak stays under `tp`. Never dynamic, never pumps."""
    m = measure_loudness(path)
    gain = min(target_i - m["input_i"], tp - m["input_tp"])
    m["gain_db"] = round(gain, 2)
    return f"volume={gain:.2f}dB", m


# ── CLI ─────────────────────────────────────────────────────────────────────
def _print_report(a: dict, v: dict):
    print(f"{a['file']}: {a['seconds']}s, peak {a['peak_db']} dBFS, noise floor {a['noise_floor_db']} dB, SNR {a['snr_db']} dB,"
          f" {a['sample_rate']} Hz, band ≤{a.get('bandwidth_hz')} Hz")
    print(f"{'t':>6} {'speech dB':>9} {'syl/s':>6} {'cent Hz':>8} {'flat':>7} {'sil%':>5} {'clip%':>6}")
    for r in a["timeline"]:
        print(f"{r['t']:6.0f} {r['speech_db']:9.1f} {str(r['rate']):>6} {r['centroid']:8.0f} {r['flatness']:7.4f} {r['sil_pct']:5.0f} {r['clip_pct']:6.2f}")
    print(f"drift: level {a.get('level_first_db')} → min {a.get('level_min_db')} dB (drop {a.get('level_drop_db')} dB) | "
          f"rate {a.get('rate_first')} → max {a.get('rate_max')} (+{a.get('rate_rise_pct')} %) | "
          f"centroid {a.get('centroid_first')} → {a.get('centroid_last')} Hz | chars/s {a.get('chars_per_s')}")
    print(f"ਨਿਗਰਾਨ grade {v['grade']} {'OK' if v['ok'] else 'NOT OK'} problems={v['problems']}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__); sys.exit(0)
    files = [a for a in args if not a.startswith("--") and (args.index(a) == 0 or args[args.index(a) - 1] not in ("--chars", "--win", "--repair"))]
    chars = int(args[args.index("--chars") + 1]) if "--chars" in args else None
    win = float(args[args.index("--win") + 1]) if "--win" in args else 15.0
    out = args[args.index("--repair") + 1] if "--repair" in args else None
    for f in files:
        a = analyze(f, win=win, chars=chars); v = judge(a, chars=chars)
        if "--json" in args:
            print(json.dumps({**v, "timeline": a["timeline"]}, ensure_ascii=False, indent=1))
        else:
            _print_report(a, v)
        if out:
            r = repair(f, out)
            print("repair:", json.dumps(r, ensure_ascii=False))
