# -*- coding: utf-8 -*-
"""
pitch_live.py — 🎤 ਗਾਉਂਦੇ ਸਮੇਂ ਸੁਰ ਦੀ ਲਕੀਰ · live pitch line while singing (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Idea from NaadSadhana (sing with a tanpura and see your pitch on the swar lines). Everything here is
plain numpy so it runs live on the microphone without librosa:

  yin(frame, sr)            → (Hz or None, clarity)   YIN pitch (de Cheveigné & Kawahara 2002)
  swar_of(hz, sa_hz)        → {"pc", "pa", "name", "octave", "off", "cents"}  nearest swar + cents off
  Tracker(sr)               feed() microphone samples → [(t, hz|None, level)], light median smoothing
  summary(points, sa_hz)    after singing: share of time on the swar, each swar's average offset
  sa_from_singing(points)   "sing your Sa": the steady note → Sa (Hz, nearest semitone name, cents)
  tanpura_file(sa_hz, first) a looping 4-string tanpura (Pa/Ma/Ni–Sa–Sa–Sa) at your Sa, cached

Swar names: shuddh = plain, komal = "ਕੋ", tivra Ma = "ਤੀ". Octaves: -1 mandra (ਹੇਠਲਾ), 0 madhya, 1 taar (ਉੱਪਰਲਾ).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

import amrit_paths

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SWAR_PA = ["ਸਾ", "ਰੇ ਕੋ", "ਰੇ", "ਗ ਕੋ", "ਗ", "ਮ", "ਮ ਤੀ", "ਪ", "ਧ ਕੋ", "ਧ", "ਨੀ ਕੋ", "ਨੀ"]
SWAR_EN = ["Sa", "re", "Re", "ga", "Ga", "Ma", "ma", "Pa", "dha", "Dha", "ni", "Ni"]
SHUDDH = {0, 2, 4, 5, 7, 9, 11}
CACHE = amrit_paths.ROOT / "media_library" / "_cache" / "tanpura"
IN_TUNE = 15.0          # cents: fallback only; the live judge uses sur.tolerance_cents per instrument
YIN_FMIN = 55.0         # Hz: reaches the kharaj Sa range (B2 ≈ 61.7 Hz), not just 70 Hz


def note_hz(pc, octave=3):
    """Pitch class (C=0) + octave → Hz (A4 = 440)."""
    return 440.0 * 2 ** ((int(pc) + 12 * (int(octave) + 1) - 69) / 12)


def hz_note(hz):
    """Hz → (pitch class, octave, cents off the nearest note)."""
    m = 69 + 12 * math.log2(hz / 440.0)
    n = int(round(m))
    return n % 12, n // 12 - 1, round((m - n) * 100, 1)


# ═════════════════════════════════════════════════════════════════════════
#  YIN
# ═════════════════════════════════════════════════════════════════════════
def yin(frame, sr, fmin=YIN_FMIN, fmax=1000.0, thresh=0.15):
    """One frame → (f0 Hz or None, clarity 0..1). Difference function by FFT, cumulative-mean
    normalisation, first dip under `thresh`, parabolic interpolation."""
    x = np.asarray(frame, np.float64)
    x = x - x.mean()
    n = len(x)
    tmax = min(int(sr / fmin), n // 2)
    tmin = max(2, int(sr / fmax))
    if tmax <= tmin + 2 or not np.any(x):
        return None, 0.0
    w = n - tmax
    size = 1 << int(np.ceil(np.log2(n + w)))
    X = np.fft.rfft(x, size)
    acf = np.fft.irfft(X * np.conj(np.fft.rfft(x[:w], size)), size)[:tmax]   # Σ x[j] x[j+τ], j < w
    e = np.cumsum(x * x)
    e0 = e[w - 1]
    et = e[np.arange(tmax) + w - 1] - np.concatenate(([0.0], e[:tmax - 1]))  # Σ x[j+τ]², j < w
    d = e0 + et - 2 * acf
    d[0] = 0.0
    cm = np.cumsum(d[1:])
    dn = np.ones(tmax)
    dn[1:] = d[1:] * np.arange(1, tmax) / np.where(cm > 0, cm, 1)
    tau = None
    for t in range(tmin, tmax - 1):
        if dn[t] < thresh:
            while t + 1 < tmax - 1 and dn[t + 1] < dn[t]:
                t += 1
            tau = t
            break
    if tau is None:
        return None, 0.0
    a, b, c = dn[tau - 1], dn[tau], dn[tau + 1]
    den = a - 2 * b + c
    shift = 0.5 * (a - c) / den if abs(den) > 1e-12 else 0.0
    return sr / (tau + shift), float(max(0.0, 1.0 - b))


# ═════════════════════════════════════════════════════════════════════════
#  ਸਵਰ (tuning-aware: Just / 3-Limit / Raag Shruti / Equal)
# ═════════════════════════════════════════════════════════════════════════
def _active_tuning(tuning=None):
    if tuning:
        return tuning
    try:
        import sur
        return sur.load().get("tuning", "just")
    except Exception:
        return "equal"


def swar_of(hz, sa_hz, tuning=None, raag=None):
    """Nearest swar to `hz` with Sa at `sa_hz`, measured against active tuning (just/equal/pythagorean)
    and optional raag-specific shrutis — never mis-judging pure JI singing as flat!"""
    t = _active_tuning(tuning)
    try:
        import sur
        info = sur.nearest_swar(hz, sa=sa_hz, tuning=t, raag=raag)
        return {
            "pc": info["pc"],
            "pa": SWAR_PA[info["pc"]],
            "name": SWAR_EN[info["pc"]],
            "octave": info["octave"],
            "off": info["off"],
            "cents": info["cents"],
            "step": info["step"],
            "target_cents": info["target_cents"],
            "tuning": t,
            "shruti": info.get("shruti", {}).get("name", ""),
        }
    except Exception:
        cents = 1200.0 * math.log2(hz / sa_hz)
        n = int(round(cents / 100.0))
        pc = n % 12
        return {"pc": pc, "pa": SWAR_PA[pc], "name": SWAR_EN[pc], "octave": n // 12,
                "off": round(cents - 100 * n, 1), "cents": round(cents, 1), "step": n,
                "target_cents": round(100.0 * n, 1), "tuning": "equal", "shruti": ""}


class SwarLock:
    """25-cent spatial hysteresis lock: tracks fast gamakas with zero lag while eliminating
    boundary flicker between two adjacent swars."""

    def __init__(self, hysteresis_cents: float = 25.0):
        self.hyst = float(hysteresis_cents)
        self.locked = None

    def reset(self):
        self.locked = None

    def update(self, hz, sa_hz, tuning=None, raag=None):
        if not hz or hz <= 0:
            self.locked = None
            return None
        cand = swar_of(hz, sa_hz, tuning=tuning, raag=raag)
        if self.locked is None:
            self.locked = cand
            return cand
        cur_off = cand["cents"] - self.locked["target_cents"]
        if (cand["octave"], cand["pc"]) != (self.locked["octave"], self.locked["pc"]):
            if abs(cur_off) > abs(cand["off"]) + self.hyst:
                self.locked = cand
                return cand
        # Stay locked on previous swar, updating live deviation against its target
        out = dict(self.locked)
        out["cents"] = cand["cents"]
        out["off"] = round(cur_off, 1)
        return out


def octave_word(o):
    return {-1: "ਮੰਦਰ", 0: "ਮੱਧ", 1: "ਤਾਰ"}.get(o, f"{o:+d}")


class Tracker:
    """Microphone samples in → pitch points out (one every `hop` samples).
    Uses Schmitt-trigger dual-threshold voicing hysteresis (clean attack, drop-free sustain),
    light 3-frame median smoothing, and (when `sa_hz` is given) the 25¢ SwarLock so the live
    swar label does not flicker at a boundary. The points stay (t, hz, level)."""

    def __init__(self, sr=22050, frame=1024, hop=256, gate_db=-48.0, fmin=YIN_FMIN, fmax=1000.0,
                 attack_clar=0.68, sustain_clar=0.52, sa_hz=None, tuning=None, raag=None):
        self.sr, self.frame, self.hop = int(sr), int(frame), int(hop)
        self.attack_gate = 10 ** (gate_db / 20)
        self.sustain_gate = self.attack_gate * 0.55
        self.gate = self.attack_gate
        self.attack_clar = float(attack_clar)
        self.sustain_clar = float(sustain_clar)
        self.fmin, self.fmax = fmin, fmax
        self.sa_hz, self.tuning, self.raag = sa_hz, tuning, raag
        self.swar_lock = SwarLock()
        self.last_swar = None
        self.buf = np.zeros(0, np.float32)
        self.n_done = 0                       # ਕਿੰਨੇ samples ਲੰਘ ਚੁੱਕੇ (ਸਮੇਂ ਲਈ)
        self._last = []
        self._voiced = False

    def reset(self):
        self.buf = np.zeros(0, np.float32)
        self.n_done = 0
        self._last = []
        self._voiced = False
        self.swar_lock.reset()
        self.last_swar = None

    def feed(self, samples):
        """→ list of (t seconds, hz or None, level 0..1)."""
        self.buf = np.concatenate([self.buf, np.asarray(samples, np.float32).ravel()])
        out = []
        while len(self.buf) >= self.frame:
            fr = self.buf[:self.frame]
            t = (self.n_done + self.frame / 2) / self.sr
            lvl = float(np.sqrt(np.mean(fr * fr)))
            min_gate = self.sustain_gate if self._voiced else self.attack_gate
            min_clar = self.sustain_clar if self._voiced else self.attack_clar
            f = None
            if lvl >= min_gate:
                f, clar = yin(fr, self.sr, self.fmin, self.fmax)
                if f is not None and clar < min_clar:
                    f = None
            self._voiced = f is not None
            # ਹਲਕਾ median: ਇਕੱਲੀ ਛਾਲ (octave error) ਨਾ ਦਿਸੇ
            self._last = (self._last + [f])[-3:]
            vals = [v for v in self._last if v is not None]
            if f is not None and len(vals) == 3:
                f = float(np.median(vals))
            # Keep the live swar label on the 25¢ lock when we know Sa (the summary uses the same lock).
            if f is None:
                self.swar_lock.reset()
                self.last_swar = None
            elif self.sa_hz:
                self.last_swar = self.swar_lock.update(f, self.sa_hz, tuning=self.tuning, raag=self.raag)
            out.append((round(t, 3), f, min(1.0, lvl * 4)))
            self.buf = self.buf[self.hop:]
            self.n_done += self.hop
        return out


def track(y, sr, **kw):
    """Whole recording → points (same code as live)."""
    return Tracker(sr, **kw).feed(y)


# ═════════════════════════════════════════════════════════════════════════
#  ਸਾਰ — ਗਾਉਣ ਤੋਂ ਬਾਅਦ (ਮੀਂਡ/ਗਮਕ ਨੂੰ ਗ਼ਲਤੀ ਨਾ ਗਿਣੋ)
# ═════════════════════════════════════════════════════════════════════════
def _inst_key(instrument):
    """'Bansuri, overblown' / 'violin-stopped' → the sur per-instrument key."""
    s = str(instrument or "voice").strip().lower()
    return "_".join(s.replace("-", " ").replace(",", " ").replace("/", " ").split())


def _instrument_dual(instrument):
    """Only voice / harmonium tracks accept the equal-tempered position as well as the active scale."""
    return _inst_key(instrument) in ("voice", "tanpura", "harmonium")


def _tol_cents(name, tol, instrument, raag):
    """The window for this swar: an explicit `tol` wins, else sur's per-instrument table."""
    if tol is not None:
        return float(tol)
    try:
        import sur
        return float(sur.tolerance_cents(name, instrument=instrument, raag=raag))
    except Exception:
        return float(IN_TUNE)


def _judge(s, sa_hz, tol, t_mode, raag, instrument="voice"):
    """One frame's verdict. Falls back to the plain cents check if sur is unavailable."""
    inst = instrument or "voice"
    if t_mode == "equal" and _inst_key(inst) in ("voice", "tanpura"):
        inst = "harmonium"          # an equal-tuned track is harmonium-led, even if the caller said voice
    try:
        import sur
        return sur.accept_dual(s["name"], sa_hz * 2 ** (s["cents"] / 1200.0), sa_hz,
                               tuning=t_mode, instrument=inst, raag=raag, tolerance=tol,
                               allow_equal=_instrument_dual(inst))
    except Exception:
        lim = _tol_cents(s["name"], tol, inst, raag)
        return {"ok": abs(s["off"]) <= lim, "which": "scale" if abs(s["off"]) <= lim else "", "off": s["off"]}


def summary(points, sa_hz, tol=None, min_frames=8, tuning=None, raag=None,
            meend_vel_cents_s=180.0, instrument="voice"):
    """How it went: steady-state accuracy (excluding meend/gamak glides), pitch stability (cents MAD),
    meend count/share, and each swar's average offset against active tuning/raag.

    `instrument` selects the research's per-instrument window (voice, harmonium, dayan, dayan_lab,
    bayan, dhol, bansuri, bansuri_overblown, bansuri_half_hole, violin, violin_stopped; nagara has no
    Sa check). `tol=None` means use that table; an explicit number still overrides every swar."""
    t_mode = _active_tuning(tuning)
    if len(points) > 1:
        dt = points[1][0] - points[0][0]
    else:
        dt = 0.0
    voiced_pts = [(i, p[0], p[1]) for i, p in enumerate(points) if p[1]]
    if not voiced_pts:
        return {"voiced_s": 0.0, "on_share": 0.0, "stability_cents": 0.0,
                "meend_share": 0.0, "meend_count": 0, "tuning": t_mode, "swars": [],
                "text": "ਕੋਈ ਸੁਰ ਨਹੀਂ ਸੁਣਿਆ — mic ਨੇੜੇ ਕਰਕੇ ਗਾਓ"}

    # Classify meend/gamak glide frames vs steady swar frames
    n_pts = len(points)
    cents_seq = [None if not p[1] else 1200.0 * math.log2(p[1] / sa_hz) for p in points]
    steady_hz = []
    meend_flags = [False] * n_pts
    for i, t_i, f_i in voiced_pts:
        vel = 0.0
        if dt > 0:
            prev_c = cents_seq[i - 1] if i > 0 else None
            next_c = cents_seq[i + 1] if i + 1 < n_pts else None
            if prev_c is not None and next_c is not None:
                vel = abs(next_c - prev_c) / (2.0 * dt)
            elif prev_c is not None:
                vel = abs(cents_seq[i] - prev_c) / dt
            elif next_c is not None:
                vel = abs(next_c - cents_seq[i]) / dt
        if vel > meend_vel_cents_s:
            meend_flags[i] = True
        else:
            steady_hz.append(f_i)

    meend_frames = sum(1 for m in meend_flags if m)
    meend_count, run = 0, 0
    for m in meend_flags:
        if m:
            run += 1
        else:
            if run >= 3:
                meend_count += 1
            run = 0
    if run >= 3:
        meend_count += 1

    eval_hz = steady_hz if len(steady_hz) >= max(3, min_frames // 2) else [f for _, _, f in voiced_pts]
    inst = instrument or "voice"
    if t_mode == "equal" and _instrument_dual(inst):
        inst = "harmonium"          # an equal-tuned voice/tanpura track is harmonium-led
    # 25¢ spatial hysteresis: the same SwarLock the Tracker feeds, applied to the frames we judge.
    lock = SwarLock()
    sw = [lock.update(f, sa_hz, tuning=t_mode, raag=raag) for f in eval_hz]
    # owner 2026-12-05: accept the equal-tempered position too (harmonium-led tracks), Just still the default
    judged = [_judge(s, sa_hz, tol, t_mode, raag, instrument=inst) for s in sw]
    on = sum(1 for j in judged if j["ok"]) / len(sw)
    equal_only = sum(1 for j in judged if j["which"] == "equal")
    frame_tols = [_tol_cents(s["name"], tol, inst, raag) for s in sw]
    groups = {}
    for s in sw:
        groups.setdefault((s["octave"], s["pc"]), []).append(s["off"])
    rows = []
    mads = []
    for (o, pc), offs in groups.items():
        if len(offs) < min_frames:
            continue
        arr_o = np.asarray(offs, dtype=np.float64)
        med = float(np.median(arr_o))
        mad = float(np.median(np.abs(arr_o - med)))
        mads.append(mad)
        row_tol = _tol_cents(SWAR_EN[pc], tol, inst, raag)
        rows.append({"pa": SWAR_PA[pc], "name": SWAR_EN[pc], "octave": o, "pc": pc,
                     "off": round(med, 1), "jitter": round(mad, 1), "frames": len(offs),
                     "share": round(len(offs) / len(sw), 3),
                     "tol_cents": round(row_tol, 1) if math.isfinite(row_tol) else None,
                     "equal_ok": _judge(swar_of(sa_hz * 2 ** (med / 1200.0), sa_hz, tuning=t_mode, raag=raag),
                                        sa_hz, tol, t_mode, raag, instrument=inst)["which"] == "equal"})
    rows.sort(key=lambda r: -r["frames"])
    stab = round(float(np.median(mads)), 1) if mads else 0.0
    finite_tols = [x for x in frame_tols if math.isfinite(x)]
    if not finite_tols:
        tol_txt = "no Sa check"
    else:
        lo_t, hi_t = min(finite_tols), max(finite_tols)
        tol_txt = f"±{lo_t:.0f}¢" if abs(hi_t - lo_t) < 0.5 else f"±{lo_t:.0f}–{hi_t:.0f}¢"
    notes = [f"{r['pa']}{'' if r['octave'] == 0 else ' (' + octave_word(r['octave']) + ')'} "
             f"{'ਥੋੜ੍ਹਾ ਉੱਚਾ' if r['off'] > (r['tol_cents'] if r['tol_cents'] is not None else float('inf')) else 'ਥੋੜ੍ਹਾ ਨੀਵਾਂ' if r['off'] < -(r['tol_cents'] if r['tol_cents'] is not None else float('inf')) else 'ਠੀਕ'} {r['off']:+.0f}¢"
             for r in rows[:6]]
    meend_txt = f" · ਮੀਂਡ {meend_count}" if meend_count else ""
    text = (f"🎯 {on * 100:.0f}% ਸਮਾਂ ਸੁਰ ਤੇ ({tol_txt}, {t_mode}) · ਟਿਕਾਅ ±{stab:.0f}¢{meend_txt}"
            f" · {len(voiced_pts) * dt:.0f} s ਗਾਇਆ" + ("\n" + " · ".join(notes) if notes else ""))
    return {"voiced_s": round(len(voiced_pts) * dt, 2), "on_share": round(on, 3),
            "stability_cents": stab, "meend_share": round(meend_frames / len(voiced_pts), 3),
            "meend_count": meend_count, "tuning": t_mode, "instrument": inst, "swars": rows, "text": text,
            "equal_accepted": equal_only, "on_share_scale_only": round(
                sum(1 for j in judged if j["which"] == "scale") / len(sw), 3)}


def sa_from_singing(points, min_frames=10):
    """'Sing your Sa' for a few seconds → (sa_hz, note name like 'C#3', cents off that note) or None."""
    hz = np.array([p[1] for p in points if p[1]])
    if len(hz) < min_frames:
        return None
    c = 1200 * np.log2(hz / 440.0)
    med = np.median(c)
    keep = hz[np.abs(c - med) < 60]                     # ਸਿਰਫ਼ ਟਿਕਿਆ ਹੋਇਆ ਹਿੱਸਾ
    if len(keep) < min_frames:
        return None
    sa = float(np.exp(np.median(np.log(keep))))
    pc, octv, off = hz_note(sa)
    return sa, f"{NOTE_NAMES[pc]}{octv}", off


# ═════════════════════════════════════════════════════════════════════════
#  ਤਾਨਪੁਰਾ
# ═════════════════════════════════════════════════════════════════════════
def tanpura_file(sa_hz, first="Pa", cycles=3, tempo=4.0):
    """A seamless-ish looping tanpura at your Sa (first string Pa / Ma / Ni). Cached wav → path."""
    import soundfile as sf
    first = first if first in ("Pa", "Ma", "Ni") else "Pa"
    CACHE.mkdir(parents=True, exist_ok=True)
    try:
        import sur
        tuning = sur.load().get("tuning", "just")
    except Exception:
        tuning = "equal"
    # "v2": files made before 2026-11-26 had low strings raised to 98 Hz — they are not used again
    out = CACHE / f"tanpura_v2_{sa_hz:.2f}_{first}_{tuning}.wav"
    if out.exists() and out.stat().st_size > 1000:
        return str(out)
    import instrument_engine as ie
    pm = ie.PhysicalModels(seed=7)
    sr = ie.SR
    one = pm.tanpura(sa_hz, first, dur=tempo)
    tail = int(1.6 * sr)
    n = int(tempo * sr)
    y = np.zeros(n * cycles + tail, np.float32)
    for k in range(cycles):
        y[k * n:k * n + len(one)] += one[:len(y) - k * n]
    body = y[:n * cycles].copy()
    body[:tail] += y[n * cycles:n * cycles + tail]       # ਆਖ਼ਰੀ ਗੂੰਜ ਸ਼ੁਰੂ ਵਿੱਚ → loop ਬਿਨਾਂ ਝਟਕੇ
    body = body / (np.abs(body).max() + 1e-9) * 0.6
    sf.write(str(out), np.column_stack([body, body]), sr, subtype="PCM_16")
    return str(out)
