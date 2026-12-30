# -*- coding: utf-8 -*-
"""
repair_assistant.py — 🔍 Check a recording and suggest the fix (2026-11-15)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Idea learned from iZotope RX's Repair Assistant and Descript's one-click "fix it": the Studio listens
first, measures what is actually wrong, and switches on only the cleaning steps that are needed.
Plus UVR's "Sample mode": try the settings on the 30 seconds that matter before cleaning a whole song.

  diagnose(path) → {"findings": [...], "preset": "pure|tape|room", "opts": {...}, "summary": "..."}
      measured, never guessed:
        hum        mains lines at exactly 50/60 Hz and harmonics, steady over the recording
                   (voice_rescue.hum_lines — tanpura and harmonium are never mistaken for hum)
        clicks     short spikes per minute (the same detector the click remover uses)
        hiss       noise floor (quietest 10 % of the recording)
        bandwidth  highest frequency that still carries sound — 78 rpm / tape / phone recordings stop early
        clipping   share of samples stuck at full scale (the cleaner cannot undo this — it says so)
        loudness   LUFS and true peak against the -14 LUFS streaming target
        stereo     mono, real stereo, or channels cancelling each other (phase)
  excerpt(path, seconds=30) → (wav path, start, end)   the loudest 30 s (usually the singing)

No AI and no internet. CLI:  python3 engines/restore/repair_assistant.py old_song.mp3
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
import sys
import tempfile
from pathlib import Path

import numpy as np

import voice_rescue as vr

ANALYSE_S = 180                 # ਪਹਿਲੇ 3 ਮਿੰਟ ਕਾਫ਼ੀ ਹਨ (ਲੰਬੀ ਕਥਾ ਵੀ ਤੇਜ਼)
SEVERITY = {0: "✅", 1: "🟡", 2: "🔴"}


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def bandwidth_hz(y, sr=vr.SR):
    """
    Highest frequency the *music/voice* reaches. Loud moments are compared with quiet moments, so steady
    hiss (which is as loud in pauses as in singing) does not count as bandwidth. 78 rpm discs, old tapes
    and phone lines stop early; a modern recording reaches 15–20 kHz.
    """
    from scipy.signal import stft
    x = np.asarray(y, np.float64)
    mono = x.mean(1) if x.ndim > 1 else x
    mono = mono[: sr * 120]
    if len(mono) < sr * 2:
        return float("nan")
    f, _, Z = stft(mono, fs=sr, nperseg=4096, noverlap=2048, boundary=None)
    P = np.abs(Z) ** 2 + 1e-20
    e = P.sum(axis=0)
    loud = P[:, e >= np.percentile(e, 70)]
    quiet = P[:, e <= np.percentile(e, 20)]
    if loud.shape[1] < 2 or quiet.shape[1] < 2:
        return float("nan")
    Ld = 10 * np.log10(np.percentile(loud, 90, axis=1))     # 'ਸ'/ਝਾਂਜ ਵਰਗੇ ਚਮਕਦਾਰ ਪਲ ਵੀ ਗਿਣੋ
    Qd = 10 * np.log10(np.median(quiet, axis=1))
    k = max(1, int(200 / (f[1] - f[0])))                    # 200 Hz ਵਿੱਚ ਪੱਧਰਾ
    sm = lambda v: np.convolve(v, np.ones(k) / k, mode="same")
    Ld, Qd = sm(Ld), sm(Qd)
    ref = np.percentile(Ld[(f > 200) & (f < 4000)], 90)
    ok = (Ld - Qd > 8) & (Ld > ref - 65) & (f > 1000)
    idx = np.where(ok)[0]
    return float(f[idx[-1]]) if len(idx) else float("nan")


def clipping_share(y):
    """Share of samples in flat tops: ≥ 3 samples in a row at the very peak (a clean peak is a single sample)."""
    x = np.abs(np.asarray(y, np.float64))
    x = x.max(axis=1) if x.ndim > 1 else x
    pk = float(x.max()) if x.size else 0.0
    if pk < 0.05:
        return 0.0
    at = (x >= 0.999 * pk).astype(np.int8)
    edges = np.diff(np.concatenate([[0], at, [0]]))
    starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0]
    flat = sum(e - s for s, e in zip(starts, ends) if e - s >= 3)
    return float(flat / len(x))


def stereo_state(y):
    x = np.asarray(y, np.float64)
    if x.ndim < 2 or x.shape[1] < 2:
        return "mono", 1.0
    l, r = x[:, 0], x[:, 1]
    if np.allclose(l, r, atol=1e-4):
        return "mono", 1.0
    c = float(np.corrcoef(l, r)[0, 1]) if l.std() > 0 and r.std() > 0 else 1.0
    return ("phase" if c < -0.3 else "stereo"), round(c, 2)


def dc_offset_val(y):
    """Absolute mean DC bias (cassette / bad ADC transfers often sit at 0.02–0.10)."""
    x = np.asarray(y, np.float64)
    return float(np.max(np.abs(np.mean(x, axis=0)))) if x.size else 0.0


def reverb_tail_ratio(y, sr=vr.SR):
    """Estimate hall echo / reverberation from speech-peak decay tails (50–250 ms vs 0–50 ms after local peaks).
    Returns tail ratio in [0..1]: < 0.22 = dry close-mic, 0.22–0.42 = normal room, > 0.42 = reverberant hall."""
    x = np.asarray(y, np.float64)
    mono = x.mean(1) if x.ndim > 1 else x
    mono = mono[: sr * 90]
    win = max(1, int(sr * 0.025))  # 25 ms RMS frames
    k = len(mono) // win
    if k < 40:
        return float("nan")
    env = np.sqrt(np.mean(mono[: k * win].reshape(k, win) ** 2, axis=1) + 1e-12)
    hi = np.percentile(env, 85)
    # Find sharp speech drops: frame is strong (>= hi) and falls afterward
    ratios = []
    for i in range(2, k - 12):
        if env[i] >= hi and env[i] >= env[i - 1] and env[i] > env[i + 1]:
            early = float(np.mean(env[i : i + 2])) + 1e-12      # 0–50 ms
            late = float(np.mean(env[i + 3 : i + 10]))          # 75–250 ms
            # Skip if a new loud syllable started in the late window
            if float(np.max(env[i + 3 : i + 10])) < env[i] * 0.85:
                ratios.append(late / early)
    if len(ratios) < 5:
        return float("nan")
    return round(float(np.median(ratios)), 3)


def clicks_per_min(y, sr=vr.SR, return_clean=False):
    seg = np.asarray(y, np.float32)[: sr * 90]
    fixed, n = vr.declick(seg, sr)
    cpm = 60.0 * n / max(1.0, len(seg) / sr)
    return (cpm, fixed) if return_clean else cpm


def diagnose(path, progress=None):
    _say(progress, 5, "🔍 ਸੁਣ ਰਿਹਾ ਹਾਂ…")
    full = vr.load(path)
    y = full[: vr.SR * ANALYSE_S]
    if len(y) < vr.SR * 2:
        raise ValueError("recording ਬਹੁਤ ਛੋਟੀ ਹੈ (2 ਸਕਿੰਟ ਤੋਂ ਘੱਟ) · too short")
    sr = vr.SR
    _say(progress, 20, "⚡ ਬਿਜਲੀ ਦੀ ਗੂੰਜ…")
    base, lines, hum_note = vr.hum_lines(y, sr)
    _say(progress, 45, "🎞 ਤਿੜਕ…")
    cpm, declicked = clicks_per_min(y, sr, return_clean=True)
    _say(progress, 65, "🌫 ਸ਼ੋਰ ਅਤੇ ਆਵਾਜ਼ ਦੀ ਚੌੜਾਈ…")
    nf = vr.noise_floor_db(y, sr)
    import noise_judge as nj
    nz = nj.judge(full, sr)                               # ਖ਼ਾਲੀ ਥਾਵਾਂ ਕਿਤੇ ਵੀ ਹੋ ਸਕਦੀਆਂ ਹਨ: ਪਹਿਲੇ 10 ਮਿੰਟ ਤੱਕ
    del full
    bw = bandwidth_hz(declicked, sr)                       # ਤਿੜਕ ਹਟਾ ਕੇ: ਤਿੜਕ ਹਰ ਆਵਿਰਤੀ ਤੇ ਹੁੰਦੀ ਹੈ
    clip = clipping_share(y)
    st, corr = stereo_state(y)
    dc = dc_offset_val(y)
    rev_ratio = reverb_tail_ratio(declicked, sr)
    _say(progress, 80, "🧠 Human-ear DNSMOS P.835…")
    dm = vr.dnsmos_score(y, sr)
    from loudness import lufs, true_peak_db
    L, tp = lufs(y, sr), true_peak_db(y, sr)
    F = []

    def add(key, sev, pa, en, value, fix=""):
        F.append({"key": key, "severity": sev, "icon": SEVERITY[sev], "pa": pa, "en": en, "value": value, "fix": fix})

    strongest = max([p for _, p in lines], default=0.0)
    if lines:
        add("hum", 2 if strongest >= 15 else 1, f"ਬਿਜਲੀ ਦੀ ਗੂੰਜ {base} Hz ({len(lines)} ਲਕੀਰਾਂ, {strongest:.0f} dB ਉੱਭਰੀ)",
            f"Mains hum at {base} Hz ({len(lines)} lines, {strongest:.0f} dB)", f"{base} Hz", "⚡ Hum ਚਾਲੂ")
    else:
        add("hum", 0, "ਬਿਜਲੀ ਦੀ ਗੂੰਜ ਨਹੀਂ" + (f" — {hum_note}" if hum_note else ""), "No mains hum", "—")
    if cpm >= 30:
        add("clicks", 2, f"ਤਿੜਕ ਬਹੁਤ: {cpm:.0f} ਪ੍ਰਤੀ ਮਿੰਟ (ਤਵਾ / ਪੁਰਾਣੀ cassette)", f"Many clicks: {cpm:.0f}/min",
            f"{cpm:.0f}/min", "🎞 Clicks ਚਾਲੂ")
    elif cpm >= 6:
        add("clicks", 1, f"ਕੁਝ ਤਿੜਕ: {cpm:.0f} ਪ੍ਰਤੀ ਮਿੰਟ", f"Some clicks: {cpm:.0f}/min", f"{cpm:.0f}/min", "🎞 Clicks ਚਾਲੂ")
    else:
        add("clicks", 0, "ਤਿੜਕ ਨਹੀਂ", "No clicks", f"{cpm:.0f}/min")
    # ਸ਼ੋਰ: ਹੁਣ ਸਿਰਫ਼ "ਸਭ ਤੋਂ ਸ਼ਾਂਤ ਪਲ ਕਿੰਨੇ ਉੱਚੇ" ਨਹੀਂ — ਕੀ ਉਹ ਪਲ ਸੱਚੀਂ ਸ਼ੋਰ ਹਨ (ਤਾਨਪੁਰਾ ਨਹੀਂ), ਇਕਸਾਰ ਹਨ, ਅਤੇ
    # ਪ੍ਰਦਰਸ਼ਨ ਤੋਂ ਕਿੰਨੇ ਹੇਠ (noise_judge.py). ਫ਼ੈਸਲਾ ਅਤੇ ਕਾਰਨ ਦੋਵੇਂ ਦੱਸੇ ਜਾਂਦੇ ਹਨ.
    ns = float(nz.get("strength") or 0.0)
    kp, ke = nj.KIND[nz["kind"]]
    val = f"{nz['snr_db']:.0f} dB ਹੇਠ" if nz.get("snr_db") is not None else "—"
    if ns > 0:
        add("hiss", 2 if ns >= 0.6 else 1, f"{kp}: {nz['why_pa']}", f"{ke}: {nz['why_en']}", val,
            f"🧠 ਸ਼ੋਰ ਆਪੇ {int(ns * 100)}%")
    else:
        add("hiss", 0, nz.get("why_pa") or "ਸ਼ੋਰ ਨਹੀਂ", nz.get("why_en") or "No noise", val)
    if bw == bw and bw < 4500:
        add("band", 1, f"ਆਵਾਜ਼ {bw / 1000:.1f} kHz ਤੇ ਰੁਕ ਜਾਂਦੀ ਹੈ — ਫ਼ੋਨ / ਬਹੁਤ ਪੁਰਾਣਾ ਤਵਾ",
            f"Sound stops at {bw / 1000:.1f} kHz — phone or very old disc", f"{bw / 1000:.1f} kHz",
            "ਗੁਆਚੀ ਚਮਕ ਵਾਪਸ ਨਹੀਂ ਆਉਂਦੀ; ਸ਼ੋਰ-ਸਫ਼ਾਈ ਹਲਕੀ ਰੱਖੋ")
    elif bw == bw and bw < 9000:
        add("band", 1, f"ਆਵਾਜ਼ {bw / 1000:.1f} kHz ਤੱਕ — ਪੁਰਾਣੀ ਟੇਪ / 78rpm ਵਰਗੀ", f"Sound up to {bw / 1000:.1f} kHz — tape/78rpm-like",
            f"{bw / 1000:.1f} kHz")
    else:
        add("band", 0, f"ਪੂਰੀ ਚੌੜਾਈ ({bw / 1000:.0f} kHz ਤੱਕ)" if bw == bw else "ਚੌੜਾਈ ਨਹੀਂ ਮਾਪੀ", "Full bandwidth",
            f"{bw / 1000:.0f} kHz" if bw == bw else "—")
    if clip >= 0.0005:
        add("clip", 2 if clip >= 0.002 else 1,
            f"ਆਵਾਜ਼ ਫਟੀ ਹੋਈ (clipping) — {clip * 100:.2f}% samples; De-clip ਨਾਲ ਸਿਖਰ ਠੀਕ ਹੋਣਗੇ",
            f"Clipped: {clip * 100:.2f}% of samples — De-clip enabled", f"{clip * 100:.2f}%",
            "🔧 De-clip (adeclip) ਚਾਲੂ")
    else:
        add("clip", 0, "ਫਟੀ ਨਹੀਂ (clipping ਨਹੀਂ)", "No clipping", "0%")
    if st == "phase":
        add("stereo", 2, f"ਦੋਵੇਂ ਪਾਸੇ ਇੱਕ-ਦੂਜੇ ਨੂੰ ਕੱਟਦੇ ਹਨ (phase {corr}) — ਫ਼ੋਨ ਤੇ ਆਵਾਜ਼ ਗਾਇਬ ਹੋ ਸਕਦੀ ਹੈ",
            f"Channels cancel (correlation {corr}) — voice may vanish on phones", str(corr))
    else:
        add("stereo", 0, "mono" if st == "mono" else f"stereo (ਮੇਲ {corr})", st, str(corr))
    if L == L:
        sev = 0 if abs(L + 14) <= 3 else 1
        add("loud", sev, f"ਉੱਚਾਈ {L:.1f} LUFS, ਸਿਖਰ {tp:.1f} dBTP (ਮੰਚਾਂ ਲਈ -14 LUFS)", f"Loudness {L:.1f} LUFS, peak {tp:.1f} dBTP",
            f"{L:.1f} LUFS", "ਨਤੀਜਾ -14 LUFS ਤੇ ਬਣੇਗਾ" if sev else "")
    if dc >= 0.01:
        add("dc", 2 if dc >= 0.04 else 1,
            f"DC bias / ਕੈਸਟ offset: {dc:.3f} (ਅਸੰਤੁਲਿਤ ਵੇਵ)",
            f"DC offset bias: {dc:.3f}", f"{dc:.3f}", "ਆਪੇ DC offset ਹਟੇਗਾ")
    else:
        add("dc", 0, "DC offset ਠੀਕ (0)", "DC offset clean", f"{dc:.4f}")
    if rev_ratio == rev_ratio:
        if rev_ratio >= 0.44:
            add("reverb", 2, f"ਹਾਲ ਦੀ ਗੂੰਜ ਜ਼ਿਆਦਾ (echo ratio {rev_ratio:.2f}) — ਗੁਰਦੁਆਰਾ/ਵੱਡਾ ਹਾਲ",
                f"Heavy hall echo (tail {rev_ratio:.2f})", f"{rev_ratio:.2f}", "🧠 AI de-reverb ਚਾਲੂ, ਵਾਧੂ echo 0%")
        elif rev_ratio <= 0.24:
            add("reverb", 0, f"ਸੁੱਕੀ / ਨੇੜਲੀ ਆਵਾਜ਼ (dry, ratio {rev_ratio:.2f})",
                f"Dry close-mic voice (tail {rev_ratio:.2f})", f"{rev_ratio:.2f}", "ਚਾਹੋ ਤਾਂ 10–17% ਨਰਮ room/Darbar echo")
        else:
            add("reverb", 0, f"ਕਮਰੇ ਦੀ ਗੂੰਜ ਸੰਤੁਲਿਤ (ratio {rev_ratio:.2f})",
                f"Balanced room acoustics (tail {rev_ratio:.2f})", f"{rev_ratio:.2f}")
    if dm:
        ov, sg, bk = dm["ovrl"], dm["sig"], dm["bak"]
        dsev = 2 if (bk < 2.8 or ov < 2.4) else (1 if (bk < 3.4 or ov < 2.9) else 0)
        dfix = "DeepFilterNet3 AI (100%)" if bk < 3.2 else ("ਹਲਕੀ ਸਫ਼ਾਈ" if dsev else "")
        add("dnsmos", dsev,
            f"Human-ear DNSMOS: {ov:.2f}/5 (ਆਵਾਜ਼ {sg:.2f}, ਸ਼ਾਂਤੀ {bk:.2f})",
            f"DNSMOS P.835: OVRL {ov:.2f}/5 (SIG {sg:.2f}, BAK {bk:.2f})",
            f"{ov:.2f}/5", dfix)
    _say(progress, 90, "🧾 ਸੁਝਾਅ…")
    sev = {f["key"]: f["severity"] for f in F}
    needs_ai_clean = (bool(dm and dm["bak"] < 3.2) or (nf == nf and nf > -47.0)) and nz.get("kind") != "music_only"
    heavy_echo = sev.get("reverb", 0) >= 2
    old = sev.get("clicks", 0) >= 1 or (bw == bw and bw < 9000) or bool(lines) or sev.get("dc", 0) >= 1
    if heavy_echo:
        preset = "hall"
    elif needs_ai_clean:
        preset = "katha"
    elif old:
        preset = "tape"
    elif sev.get("hiss", 0) >= 1:
        preset = "room"
    else:
        preset = "pure"
    opts = {"declip": clip >= 0.0005,
            "hum": bool(lines), "clicks": sev.get("clicks", 0) >= 1,
            "smart_noise": not needs_ai_clean,
            "hybrid_denoise": needs_ai_clean,
            "ai_denoise": False,
            "noise": 0.0,
            "leveler": preset in ("katha", "hall", "room"),
            "ai_dereverb": heavy_echo,
            "reverb": 0.0,
            "reverb_rt60": 1.15,
            "gate": (sev.get("hiss", 0) >= 1) and not needs_ai_clean,
            "voice_eq": preset != "pure",
            "warmth_db": 0.4 if preset == "katha" else 0.0,
            "presence_db": 1.2 if preset == "katha" else 1.5,
            "archival_wav": True,
            "target": "preserve" if preset == "pure" else ("youtube" if preset in ("katha", "hall") else ("podcast" if preset == "room" else "streaming"))}
    names = {"pure": "🎵 Pure Vocal (ਅਸਲੀ)", "tape": "📻 78rpm / Tape", "room": "🎙 Phone / Room",
             "katha": "🏆 Hybrid Defect Master (De-clip + Spectral 80% + DF3 10 dB)",
             "hall": "🏛 Hall De-Reverb (ਗੂੰਜ ਘਟਾਓ)"}
    problems = [f for f in F if f["severity"] > 0]
    summary = (f"{len(problems)}/{len(F)} monitors ਨੇ ਖ਼ਰਾਬੀ ਫੜੀ → ਸੁਝਾਅ: {names[preset]}" if problems else
               f"ਸਾਰੇ {len(F)} monitors ਠੀਕ → 🎵 Pure Vocal: ਆਵਾਜ਼ ਬਿਨਾਂ ਛੇੜਛਾੜ ਕੱਢੋ")
    _say(progress, 100, "✅ " + summary)
    return {"findings": F, "preset": preset, "preset_name": names[preset], "opts": opts, "summary": summary,
            "measured": {"hum_base": base, "hum_lines": lines, "clicks_per_min": round(cpm, 1),
                         "noise_floor_db": round(nf, 1), "noise": nj.public(nz), "bandwidth_hz": round(bw) if bw == bw else None,
                         "clipping": round(clip, 5), "stereo": st, "correlation": corr,
                         "dc_offset": round(dc, 4), "reverb_ratio": rev_ratio if rev_ratio == rev_ratio else None,
                         "dnsmos": dm,
                         "lufs": round(L, 1) if L == L else None, "true_peak": round(tp, 1) if tp == tp else None},
            "source": str(path), "noise_judgement": nz}


def report_text(d):
    out = [f"🔍 {Path(d['source']).name}", ""]
    out += [f"{f['icon']} {f['pa']}" + (f"  → {f['fix']}" if f.get("fix") else "") for f in d["findings"]]
    return "\n".join(out + ["", "➡ " + d["summary"]])


def excerpt(path, seconds=30, out=None):
    """The loudest `seconds` of a recording (1 s steps) → 44.1 kHz wav. Returns (path, start, end)."""
    y = vr.load(path)
    sr = vr.SR
    n = int(seconds * sr)
    if len(y) <= n:
        a = 0
    else:
        mono = np.asarray(y, np.float64)
        mono = mono.mean(1) if mono.ndim > 1 else mono
        k = len(mono) // sr
        e = np.array([np.mean(mono[i * sr:(i + 1) * sr] ** 2) for i in range(k)])
        win = int(seconds)
        cs = np.concatenate([[0], np.cumsum(e)])
        sums = cs[win:] - cs[:-win]
        a = int(np.argmax(sums)) * sr if len(sums) else 0
    seg = y[a:a + n]
    out = out or str(Path(tempfile.mkdtemp(prefix="amrit_preview_")) / f"{Path(path).stem}_30s.wav")
    vr.save(out, seg, sr, bits=24)
    return out, round(a / sr, 2), round((a + len(seg)) / sr, 2)


def preview(path, mode="voice", music=None, engine="auto", opts=None, progress=None, seconds=30):
    """⏱ Clean only the loudest 30 s with these settings (results go to voice_rescue/_preview)."""
    clip, a, b = excerpt(path, seconds)
    opts = dict(opts or {})
    if opts.get("smart_noise") and not opts.get("noise_judgement"):
        import noise_judge as nj                            # ਨਮੂਨਾ ਵੀ ਪੂਰੀ recording ਵਾਲੇ ਫ਼ੈਸਲੇ ਨਾਲ ਹੀ ਸਾਫ਼ ਹੋਵੇ
        opts["noise_judgement"] = nj.judge(vr.load(path), vr.SR)
    info = vr.rescue(clip, title=f"{Path(path).stem} (ਨਮੂਨਾ {int(a // 60)}:{int(a % 60):02d})", mode=mode, music=music,
                     engine=engine, opts=opts, progress=progress, lib=vr.LIB / "_preview")
    info["preview_range"] = (a, b)
    return info


def blind_compare_3way(path, seconds=30, reverb=0.17, progress=None):
    """🎧 Blind A/B/C Restoration Protocol (2026-12-14 — Archival Voice Preservation Standard).
    Takes the loudest `seconds` of `path` and produces 3 loudness-matched (-14 LUFS) blind clips
    (Clip 1, Clip 2, Clip 3 in randomized order) + a 6-Criteria Quality Scorecard so the listener
    judges by ear without bias, never chasing -86 dB noise floor at the cost of authentic voice."""
    import random
    import soundfile as sf

    _say(progress, 5, "🎧 30s ਸਭ ਤੋਂ ਉੱਚਾ ਹਿੱਸਾ ਕੱਢ ਰਿਹਾ ਹਾਂ…")
    out_dir = Path(tempfile.mkdtemp(prefix="amrit_blind_abc_"))
    clip_wav, a, b = excerpt(path, seconds, out=str(out_dir / "source_30s.wav"))
    y_raw = vr.load(clip_wav, vr.SR)
    diag = diagnose(clip_wav)
    need_declip = diag["measured"]["clipping"] >= 0.0005

    methods = [
        ("mel_roformer", "A · Mel-Band Roformer Voice/Noise Separation + De-clip",
         {"declip": need_declip, "hum": True, "clicks": True, "smart_noise": False,
          "ai_denoise": bool(vr.ai_python()), "ai_dereverb": False, "noise": 0.0 if vr.ai_python() else 0.8,
          "voice_eq": True, "leveler": True, "gate": False, "reverb": reverb, "reverb_rt60": 1.15}),
        ("defect_only", "B · Restoration by Defect (De-clip + De-click + De-hum + Gentle Spectral, No AI)",
         {"declip": need_declip, "hum": True, "clicks": True, "smart_noise": False,
          "ai_denoise": False, "ai_dereverb": False, "noise": 0.0, "_spectral_gentle": 0.65,
          "voice_eq": True, "leveler": True, "gate": False, "reverb": reverb, "reverb_rt60": 1.15}),
        ("safe_df3", "C · Safe DeepFilterNet3 (12 dB cap) + De-clip",
         {"declip": need_declip, "hum": True, "clicks": True, "smart_noise": False,
          "ai_denoise": False, "ai_dereverb": False, "noise": 0.8,
          "voice_eq": True, "leveler": True, "gate": False, "reverb": reverb, "reverb_rt60": 1.15}),
    ]
    random.shuffle(methods)
    results = []
    for idx, (key, label, opts) in enumerate(methods, 1):
        _say(progress, 15 + idx * 25, f"🧪 Blind Clip {idx}/3 ਤਿਆਰ ਹੋ ਰਿਹਾ ਹੈ…")
        y = y_raw.copy()
        y, _ = vr.pre_clean(y, opts)
        if opts.get("_spectral_gentle"):
            try:
                import noisereduce as nr
                m = nr.reduce_noise(y=y.mean(1), sr=vr.SR, stationary=True, prop_decrease=float(opts["_spectral_gentle"]))
                y = np.stack([m, m], axis=1).astype(np.float32)
            except Exception:
                pass
            y, _ = vr.clean_track(y, "voice", {**opts, "noise": 0.0})
        else:
            y, _ = vr.clean_track(y, "voice", opts)
        tmp = str(out_dir / f"clip_{idx}_tmp.wav")
        fin = str(out_dir / f"blind_clip_{idx}.wav")
        vr.save(tmp, y, vr.SR, bits=24)
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", tmp,
                        "-af", "loudnorm=I=-14:TP=-1.0:LRA=7", "-ar", "48000", "-c:a", "pcm_s24le", fin], check=True)
        yf = vr.load(fin, vr.SR)
        m = vr.measure(yf, vr.SR)
        sg = vr.syllable_guard(y_raw, yf, vr.SR) or {"eaten_pct": 0.0, "worst_drop_db": 0.0, "ok": True}
        clip_after = round(float(np.mean(np.abs(yf) >= 0.985)) * 100.0, 3)
        dm = m.get("dnsmos") or {}
        results.append({
            "blind_id": f"Clip {idx}",
            "method_key": key,
            "method_label": label,
            "path": fin,
            "opts": {k: v for k, v in opts.items() if not k.startswith("_")},
            "scorecard": {
                "intelligibility_eaten_pct": sg["eaten_pct"],
                "worst_drop_db": sg["worst_drop_db"],
                "voice_preservation_sig": dm.get("sig"),
                "noise_floor_db": m["noise_floor_db"],
                "background_bak": dm.get("bak"),
                "clipping_after_pct": clip_after,
                "overall_ovrl": dm.get("ovrl"),
                "syllable_guard_ok": sg["ok"],
            },
        })
    _say(progress, 100, "✅ 3 Blind Clips ਤਿਆਰ — ਪਹਿਲਾਂ ਸੁਣੋ, ਫਿਰ Winner Reveal ਕਰੋ")
    return {"source": str(path), "range": (a, b), "dir": str(out_dir), "clips": results}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    d = diagnose(sys.argv[1], progress=lambda p, m: print(f"[{p:3d}%] {m}"))
    print(report_text(d))
    print(json.dumps(d["opts"], ensure_ascii=False))
