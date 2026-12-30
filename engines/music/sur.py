# -*- coding: utf-8 -*-
"""
sur.py — ਇੱਕੋ ਸੁਰ (one pitch for the whole Studio)   (2026-11-26)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Why. The voice and the notes did not sound together. Measured (docs/SUR_MATH.md):
  • the Studio had separate Sa settings — 🎤 Sing (note + octave + cents), the sequencer's Piano Roll (a semitone,
    no cents, and only the melody followed it), and every instrument sound made at C4 (261.63 Hz). Choose Sa = C#
    in the Piano Roll and the melody moved to C# while tanpura, tabla and bass stayed in C;
  • a tanpura string below 98 Hz was raised to 98 Hz: for a male Sa of C#3 the low Sa (kharaj, 69.3 Hz) sounded
    as G2 — 600 cents (a tritone) wrong; for B2 the first string Pa was 98 cents (a semitone) sharp;
  • a bass note below 82.4 Hz was raised to 82.4 Hz (E2), and every sound passed a 68 Hz high-pass that took
    4–5 dB off the low strings' fundamentals.
iTabla Pro, iTanpura and iLehra (all by Prasad Upasani) control every instrument with ONE set of pitch
controls: a Sa from A2 to E4 with fine-tuning in cents. This file is that one Sa for the Studio.

  load() / save()       the Sa every screen uses (~/.amrit_virasat/sur.json)
  from_note()           C#, octave 3, −12 cents → Hz (A4 = 440 by default; set 432/435 if your harmonium is)
  describe(hz)          138.2 → ("C#3", −5.0)
  swar_hz()             a swar in "equal" tuning (harmonium, keyboard) or "just" (tanpura, sur-peti, swar mandal:
                        the intervals a tanpura's own overtones give — Pa 3/2, Ma 4/3, Ga 5/4 …)
  tanpura_strings()     the four strings at their true pitch: first (Pa / Ma / Ni / any swar) – Sa – Sa – low Sa
  dayan_hz()            the tabla's right drum tuned to Sa, in the octave a real dayan can reach
  matra_per_minute()    the sequencer's BPM counts beats of four steps; one step is one matra, so 90 BPM is
                        360 matras a minute. iTabla and iLehra count matras: their "90 bpm" is our 22.5.
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SWAR_SEMI = {"Sa": 0, "re": 1, "Re": 2, "ga": 3, "Ga": 4, "Ma": 5, "ma": 6,
             "Pa": 7, "dha": 8, "Dha": 9, "ni": 10, "Ni": 11}
SEMI_TO_SWAR = {v: k for k, v in SWAR_SEMI.items()}
SWAR_PA = ["ਸਾ", "ਰੇ ਕੋ", "ਰੇ", "ਗ ਕੋ", "ਗ", "ਮ", "ਮ ਤੀ", "ਪ", "ਧ ਕੋ", "ਧ", "ਨੀ ਕੋ", "ਨੀ"]
# Just (pure) ratios: the 5-limit set Indian musicians tune a tanpura, sur-peti and swar mandal by ear.
JUST = {"Sa": 1.0, "re": 16 / 15, "Re": 9 / 8, "ga": 6 / 5, "Ga": 5 / 4, "Ma": 4 / 3, "ma": 45 / 32,
        "Pa": 3 / 2, "dha": 8 / 5, "Dha": 5 / 3, "ni": 9 / 5, "Ni": 15 / 8}
# 3-limit / Pythagorean cycle-of-4ths ratios (−21.51¢ syntonic comma variants used in Darbari/Todi/Carnatic).
JUST_3LIMIT = {"Sa": 1.0, "re": 256 / 243, "Re": 9 / 8, "ga": 32 / 27, "Ga": 81 / 64, "Ma": 4 / 3,
               "ma": 729 / 512, "Pa": 3 / 2, "dha": 128 / 81, "Dha": 27 / 16, "ni": 16 / 9, "Ni": 243 / 128}

# 22-Shruti classical table (swar, ratio, classical name).
SHRUTIS_22 = [
    ("Sa",  1.0,       "Shadja (Sa)"),
    ("re",  256 / 243, "Ati-Komal Re (r1)"),
    ("re",  16 / 15,   "Komal Re (r2)"),
    ("Re",  10 / 9,    "Laghu Shuddh Re (R1)"),
    ("Re",  9 / 8,     "Shuddh Re (R2)"),
    ("ga",  32 / 27,   "Ati-Komal Ga (g1)"),
    ("ga",  6 / 5,     "Komal Ga (g2)"),
    ("Ga",  5 / 4,     "Shuddh Ga (G1)"),
    ("Ga",  81 / 64,   "Tivra Ga (G2)"),
    ("Ma",  4 / 3,     "Shuddh Ma (M1)"),
    ("Ma",  27 / 20,   "Shruti Ma (M2)"),
    ("ma",  45 / 32,   "Tivra Ma (m1)"),
    ("ma",  64 / 45,   "Tivra-tar Ma (m2)"),
    ("Pa",  3 / 2,     "Pancham (Pa)"),
    ("dha", 128 / 81,  "Ati-Komal Dha (d1)"),
    ("dha", 8 / 5,     "Komal Dha (d2)"),
    ("Dha", 5 / 3,     "Shuddh Dha (D1)"),
    ("Dha", 27 / 16,   "Tivra Dha (D2)"),
    ("ni",  16 / 9,    "Ati-Komal Ni (n1)"),
    ("ni",  9 / 5,     "Komal Ni (n2)"),
    ("Ni",  15 / 8,    "Shuddh Ni (N1)"),
    ("Ni",  243 / 128, "Tivra Ni (N2)"),
]

# Raag-specific microtonal intonation (when tuning != "equal") + andolan swars (wider tolerance).
RAAG_SHRUTI = {
    "Darbari":        {"ratios": {"ga": 32 / 27, "dha": 128 / 81, "ni": 16 / 9}, "andolan": {"ga", "dha"}},
    "Darbari Kanada": {"ratios": {"ga": 32 / 27, "dha": 128 / 81, "ni": 16 / 9}, "andolan": {"ga", "dha"}},
    "Todi":           {"ratios": {"re": 256 / 243, "ga": 32 / 27, "ma": 64 / 45, "dha": 128 / 81}, "andolan": {"ga", "dha"}},
    "Bhairav":        {"ratios": {"re": 256 / 243, "dha": 128 / 81}, "andolan": {"re", "dha"}},
    "Bhairavi":       {"ratios": {"re": 16 / 15, "ga": 6 / 5, "dha": 8 / 5, "ni": 9 / 5}, "andolan": {"ga", "dha"}},
    "Marwa":          {"ratios": {"re": 16 / 15, "ma": 64 / 45, "Dha": 5 / 3, "Ni": 15 / 8}, "andolan": set()},
    "Puriya":         {"ratios": {"re": 16 / 15, "ma": 64 / 45, "Dha": 5 / 3, "Ni": 15 / 8}, "andolan": set()},
    "Yaman":          {"ratios": {"Ga": 5 / 4, "ma": 64 / 45, "Dha": 27 / 16, "Ni": 15 / 8}, "andolan": set()},
    "Bhimpalasi":     {"ratios": {"ga": 6 / 5, "ni": 16 / 9}, "andolan": set()},
    "Kafi":           {"ratios": {"ga": 6 / 5, "ni": 9 / 5}, "andolan": set()},
    "Bageshri":       {"ratios": {"ga": 6 / 5, "Dha": 5 / 3, "ni": 16 / 9}, "andolan": set()},
    "Malkauns":       {"ratios": {"ga": 6 / 5, "Ma": 4 / 3, "dha": 8 / 5, "ni": 16 / 9}, "andolan": {"ga", "dha"}},
    "Asavari":        {"ratios": {"ga": 32 / 27, "dha": 128 / 81, "ni": 16 / 9}, "andolan": set()},
    "Jaunpuri":       {"ratios": {"ga": 32 / 27, "dha": 128 / 81, "ni": 16 / 9}, "andolan": set()},
}

RANGE = (110.0, 329.63)          # A2 … E4, the Sa range of iTanpura / iTablaPro
DEFAULT = {"note": "C", "octave": 4, "cents": 0.0, "a4": 440.0, "tuning": "just", "first": "Pa"}
DAYAN_BAND = (220.0, 440.0)      # a dayan's playable pitch (A3 … A4) — Sa is moved by octaves into it


def _file() -> Path:
    p = os.environ.get("AMRIT_SUR_FILE")
    return Path(p) if p else Path.home() / ".amrit_virasat" / "sur.json"


def from_note(note: str = "C", octave: int = 4, cents: float = 0.0, a4: float = 440.0) -> float:
    pc = NOTE_NAMES.index(note) if note in NOTE_NAMES else int(note)
    midi = pc + 12 * (int(octave) + 1)
    return a4 * 2 ** ((midi - 69) / 12 + float(cents) / 1200)


def describe(hz: float, a4: float = 440.0) -> tuple:
    """Hz → (note name with octave, cents off it)."""
    m = 69 + 12 * math.log2(max(hz, 1e-6) / a4)
    r = int(round(m))
    return f"{NOTE_NAMES[r % 12]}{r // 12 - 1}", round((m - r) * 100, 1)


def cents(f: float, ref: float) -> float:
    return 1200 * math.log2(f / ref)


def load() -> dict:
    """The Studio's Sa: {note, octave, cents, a4, tuning, first, sa_hz}."""
    d = dict(DEFAULT)
    try:
        d.update(json.loads(_file().read_text(encoding="utf-8")))
    except Exception:
        pass
    d["sa_hz"] = round(from_note(d["note"], d["octave"], d["cents"], d["a4"]), 3)
    return d


def save(note: str | None = None, octave: int | None = None, cents_: float | None = None, a4: float | None = None,
         tuning: str | None = None, first: str | None = None, sa_hz: float | None = None) -> dict:
    """Change any part; give sa_hz to set note/octave/cents from a frequency (e.g. Sa found from your singing)."""
    d = load()
    if sa_hz:
        name, off = describe(sa_hz, a4 or d["a4"])
        m = re.match(r"([A-G]#?)(-?\d+)$", name)
        d["note"], d["octave"], d["cents"] = m.group(1), int(m.group(2)), off
    for k, v in (("note", note), ("octave", octave), ("cents", cents_), ("a4", a4), ("tuning", tuning), ("first", first)):
        if v is not None:
            d[k] = v
    d["cents"] = float(max(-50.0, min(50.0, float(d["cents"]))))
    d["octave"] = int(d["octave"])
    out = {k: d[k] for k in DEFAULT}
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return load()


def sa_hz() -> float:
    return load()["sa_hz"]


def ratio(swar: str, tuning: str = "equal", raag: str | None = None) -> float:
    if tuning != "equal" and raag and raag in RAAG_SHRUTI:
        rr = RAAG_SHRUTI[raag].get("ratios", {})
        if swar in rr:
            return rr[swar]
    if tuning in ("pythagorean", "3limit", "carnatic") and swar in JUST_3LIMIT:
        return JUST_3LIMIT[swar]
    if tuning == "just" and swar in JUST:
        return JUST[swar]
    return 2 ** (SWAR_SEMI.get(swar, 0) / 12)


def swar_hz(swar: str, sa: float | None = None, octave: int = 0, tuning: str = "equal",
            raag: str | None = None) -> float:
    sa = sa if sa else sa_hz()
    return sa * ratio(swar, tuning, raag=raag) * 2 ** octave


def swar_cents_map(tuning: str = "just", raag: str | None = None) -> dict[int, float]:
    """{pitch_class 0..11: target cents above Sa} for the requested tuning and optional raag."""
    return {pc: round(1200.0 * math.log2(ratio(sw, tuning, raag=raag)), 2)
            for sw, pc in SWAR_SEMI.items()}


def nearest_shruti(cents_mod: float) -> dict:
    """Cents in [0, 1200) → closest of the 22 classical shrutis."""
    c = float(cents_mod) % 1200.0
    best = None
    best_err = 1e9
    for sw, r, name in SHRUTIS_22:
        sc = 1200.0 * math.log2(r)
        err = (c - sc + 600.0) % 1200.0 - 600.0
        if abs(err) < abs(best_err):
            best_err = err
            best = (sw, r, name, sc)
    return {"swar": best[0], "name": best[2], "ratio": best[1],
            "target_cents": round(best[3], 2), "off": round(best_err, 1)}


def nearest_swar(hz: float, sa: float | None = None, tuning: str = "just",
                 raag: str | None = None) -> dict:
    """Frequency Hz → nearest swar & exact cents deviation against the active tuning / raag shruti."""
    sa = sa if sa else sa_hz()
    total_cents = 1200.0 * math.log2(max(hz, 1e-6) / sa)
    cmap = swar_cents_map(tuning, raag=raag)
    best_oct, best_pc, best_off, best_target = 0, 0, 1e9, 0.0
    base_oct = int(math.floor(total_cents / 1200.0))
    for octv in (base_oct - 1, base_oct, base_oct + 1):
        for pc, tc in cmap.items():
            target = octv * 1200.0 + tc
            off = total_cents - target
            if abs(off) < abs(best_off):
                best_oct, best_pc, best_off, best_target = octv, pc, off, target
    sw = SEMI_TO_SWAR[best_pc]
    return {
        "pc": best_pc,
        "name": sw,
        "pa": SWAR_PA[best_pc],
        "octave": best_oct,
        "step": best_oct * 12 + best_pc,
        "cents": round(total_cents, 1),
        "target_cents": round(best_target, 1),
        "target_hz": round(sa * 2 ** (best_target / 1200.0), 3),
        "off": round(best_off, 1),
        "tuning": tuning,
        "raag": raag,
        "shruti": nearest_shruti(total_cents),
    }


HARMONIUM_TOLERANCE_CENTS = 18.0   # owner 2026-12-05: a harmonium/keyboard track is equal-tempered

# Per-instrument acceptance windows (research 2026-12-11, "Per-instrument sur reference and tolerance").
# Each profile maps a swar name to a ±cent window; "default" covers every other swar.  These are judging
# windows, not a correction target: the 5¢ measurement target for voice is checked by tools/test_sur_cents.py.
INSTRUMENT_TOLERANCE = {
    "voice":             {"Sa": 12.0, "Pa": 12.0, "default": 15.0},
    "tanpura":           {"Sa": 12.0, "Pa": 12.0, "default": 15.0},   # historical default
    "harmonium":         {"Sa": 18.0, "Pa": 18.0, "default": 18.0},
    "dayan":             {"default": 10.0},   # performance tuning; ±5¢ is the lab window below
    "dayan_lab":         {"default": 5.0},
    "bayan":             {"default": 15.0},   # glide endpoints
    "dhol":              {"default": 15.0},   # dagga
    "bansuri":           {"default": 10.0},   # first register
    "bansuri_first":     {"default": 10.0},
    "bansuri_overblown": {"default": 15.0},
    "bansuri_half_hole": {"default": 10.0, "komal": 25.0},
    "violin":            {"Sa": 5.0, "Pa": 5.0, "default": 10.0},   # open Sa/Pa, stopped others
    "violin_open":       {"Sa": 5.0, "Pa": 5.0, "default": 5.0},
    "violin_stopped":    {"default": 10.0},
    "nagara":            None,                # untuned drum: no Sa requirement
}
KOMAL_SWARS = {"re", "ga", "dha", "ni"}


def _instrument_key(instrument: str | None) -> str:
    """Normalise 'Bansuri, overblown' / 'violin-stopped' to the table's key."""
    s = str(instrument or "voice").strip().lower()
    return "_".join(s.replace("-", " ").replace(",", " ").replace("/", " ").split())


def tolerance_cents(swar: str | None = None, instrument: str = "tanpura",
                    raag: str | None = None, tolerance: float | None = None) -> float:
    """Adaptive 'in-tune' window (±cents) by swar, instrument, and raag andolan.

    Owner 2026-12-05: Just Intonation stays the official default scale (it matches the tanpura and the acoustic
    Gurmat Sangeet instruments), but a harmonium-led track must not be punished for being equal-tempered — its
    Ga sits ~14 cents above the JI Ga. So harmonium gets an explicit ±18 cent window, and accept_dual() below
    also accepts the equal-tempered position of the same swar.

    The per-instrument table follows the 2026-12-11 research: dayan ±10 (lab ±5), bayan/dhol ±15,
    bansuri ±10 first register / ±15 overblown / ±25 half-holed komal, violin ±5 open / ±10 stopped.
    Nagara is untuned and returns infinity (accept_dual reports which="none").
    """
    if tolerance is not None:
        return float(tolerance)
    key = _instrument_key(instrument)
    if key == "nagara":
        return float("inf")
    profile = INSTRUMENT_TOLERANCE.get(key) or INSTRUMENT_TOLERANCE["tanpura"]
    if swar in ("Sa", "Pa"):
        tol = profile.get("Sa", profile.get("default", 15.0))
    elif swar in KOMAL_SWARS and "komal" in profile:
        tol = profile["komal"]
    else:
        tol = profile.get("default", 15.0)
    if raag and raag in RAAG_SHRUTI and swar in RAAG_SHRUTI[raag].get("andolan", set()):
        tol += 10.0
    return float(tol)


def equal_cents(swar: str) -> float:
    """Cents above Sa of the equal-tempered (harmonium) position of a swar."""
    return 100.0 * SWAR_SEMI.get(swar, 0)


def accept_dual(swar: str, hz: float, sa: float, tuning: str = "just", instrument: str = "tanpura",
                raag: str | None = None, tolerance: float | None = None,
                allow_equal: bool | None = None) -> dict:
    """Is hz in tune for this swar — accepting EITHER the active scale or the equal-tempered one?

    Returns {"ok": bool, "which": "scale" | "equal" | "none" | "", "off": cents-off-the-active-scale}.
    With tuning="equal" this collapses to the plain check, so nothing changes for harmonium-only sessions.
    Nagara has no Sa at all, so every pitch is accepted with which="none".  The equal-tempered position is
    accepted for voice/tanpura and harmonium by default; a flute, violin or drum is judged on its own scale.
    """
    want = 1200.0 * math.log2(max(ratio(swar, tuning, raag=raag), 1e-9))
    have = 1200.0 * math.log2(max(hz, 1e-9) / max(sa, 1e-9))
    off = have - want
    if _instrument_key(instrument) == "nagara":
        return {"ok": True, "which": "none", "off": round(off, 1)}
    tol = tolerance_cents(swar, instrument=instrument, raag=raag, tolerance=tolerance)
    if abs(off) <= tol:
        return {"ok": True, "which": "scale", "off": round(off, 1)}
    if allow_equal is None:
        allow_equal = _instrument_key(instrument) in ("voice", "tanpura", "harmonium")
    if allow_equal and tuning != "equal":
        off_eq = have - equal_cents(swar)
        if abs(off_eq) <= tol:
            return {"ok": True, "which": "equal", "off": round(off, 1)}
    return {"ok": False, "which": "", "off": round(off, 1)}


def tanpura_strings(sa: float, first: str = "Pa", tuning: str = "just") -> list:
    """[first string, Sa, Sa, low Sa] in Hz. The first string sits below Sa (mandra), as on a real tanpura."""
    first = first if first in SWAR_SEMI else "Pa"
    f1 = swar_hz(first, sa, -1, tuning) if first != "Sa" else sa / 2
    return [f1, sa, sa, sa / 2]


def dayan_hz(sa: float) -> float:
    """The dayan tuned to Sa: Sa moved by whole octaves into the drum's range (A3–A4)."""
    f = sa
    while f < DAYAN_BAND[0]:
        f *= 2
    while f >= DAYAN_BAND[1]:
        f /= 2
    return f


def matra_per_minute(bpm: float, steps_per_beat: int = 4) -> float:
    return float(bpm) * steps_per_beat


def bpm_for_matras(mpm: float, steps_per_beat: int = 4) -> float:
    return float(mpm) / steps_per_beat


def laya(mpm: float) -> str:
    """A rough guide, by matras a minute: ਵਿਲੰਬਿਤ (slow) · ਮੱਧ (medium) · ਦ੍ਰੁਤ (fast)."""
    return "ਵਿਲੰਬਿਤ · vilambit" if mpm < 70 else ("ਮੱਧ · madhya" if mpm <= 160 else "ਦ੍ਰੁਤ · drut")


def hpf_for(f0: float, default: float = 68.0) -> float:
    """Speaker-protection high-pass that never touches the note itself: at most half the lowest pitch
    (a 2nd-order filter an octave below a note takes 0.3 dB from it)."""
    return float(min(default, 0.5 * f0)) if f0 and f0 > 0 else default
