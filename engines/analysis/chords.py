# -*- coding: utf-8 -*-
"""
chords.py — 🎸 Chords & key: which chord plays when, the song's key and Sa (2026-10-28)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
For singers and players: drop a song → a chord chart (D, Bm, G, A7 …), the key (D major),
Sa, the sargam name of every chord root, Roman numerals (I–IV–V), transpose, and files for
other apps.

How it works (no AI, no internet — numpy + librosa only):
  1. keep only the harmonic part (drums removed with HPSS)
  2. chroma = how strong each of the 12 notes is, tuned to the song's own tuning
     (a harmonium that is not at A440 still gives the right names)
  3. beat tracking → one chroma per beat (half-beats when the song is slow)
  4. every beat is scored against chord templates that include overtones
     ("triads" = major/minor; "full" adds 7, maj7, m7, sus4, dim)
  5. Viterbi smoothing: a chord only changes when the music really changes; chords that
     belong to the key get a small bonus
  6. key = Krumhansl–Kessler key profiles + how long the tonic chord is heard

Outputs: chart .txt (bars + sargam), ChordPro .cho (chords inside synced lyrics),
         .lab (Harte labels, used by research tools), .json, .mid (chord track for any DAW).

Honest limits: best on songs with harmonium / guitar / keyboard chords. Raag and drone music
has no chord changes — you will mostly see the Sa chord, which is the right answer there.

CLI:  python3 engines/analysis/chords.py song.mp3 [triads|full]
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
import copy
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SR = 22050
HOP = 512
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
OUT_DIR = amrit_paths.ROOT / "media_library" / "song_tools"

NOTES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTES_FLAT = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
FLAT_MAJOR = {5, 10, 3, 8, 1}                 # F Bb Eb Ab Db
FLAT_MINOR = {2, 7, 0, 5, 10, 3}              # Dm Gm Cm Fm Bbm Ebm

# quality → (intervals, display suffix, Harte name, roman suffix, is_minor)
QUALITIES = {
    "maj":  ((0, 4, 7), "", "maj", "", False),
    "min":  ((0, 3, 7), "m", "min", "", True),
    "7":    ((0, 4, 7, 10), "7", "7", "7", False),
    "maj7": ((0, 4, 7, 11), "maj7", "maj7", "maj7", False),
    "min7": ((0, 3, 7, 10), "m7", "min7", "7", True),
    "sus4": ((0, 5, 7), "sus4", "sus4", "sus4", False),
    "dim":  ((0, 3, 6), "dim", "dim", "°", True),
}
VOCABS = {"triads": ["maj", "min"], "full": ["maj", "min", "7", "maj7", "min7", "sus4", "dim"]}
VOCAB_LABELS = {"triads": "ਸਾਦੇ — major / minor", "full": "ਪੂਰੇ — 7, maj7, m7, sus4, dim ਵੀ"}
EXTENDED_PRIOR = 0.035                        # 4-note / colour chords must beat triads by this much

# ਸਰਗਮ (Sa ਤੋਂ ਦੂਰੀ). lowercase = ਕੋਮਲ, M = ਤੀਵਰ ਮਾ (stems ਟੈਬ ਵਾਲਾ ਹੀ ਨਿਸ਼ਾਨ)
SARGAM = ["S", "r", "R", "g", "G", "m", "M", "P", "d", "D", "n", "N"]
SARGAM_PA = ["ਸਾ", "ਰੇ (ਕੋਮਲ)", "ਰੇ", "ਗਾ (ਕੋਮਲ)", "ਗਾ", "ਮਾ", "ਮਾ (ਤੀਵਰ)", "ਪਾ", "ਧਾ (ਕੋਮਲ)", "ਧਾ",
             "ਨੀ (ਕੋਮਲ)", "ਨੀ"]
SARGAM_HELP = "S=ਸਾ R=ਰੇ G=ਗਾ m=ਮਾ P=ਪਾ D=ਧਾ N=ਨੀ  |  r g d n = ਕੋਮਲ,  M = ਤੀਵਰ ਮਾ"
ROMAN = ["I", "bII", "II", "bIII", "III", "IV", "#IV", "V", "bVI", "VI", "bVII", "VII"]

# Krumhansl–Kessler key profiles
KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
DIATONIC = {
    "major": [(0, "maj"), (2, "min"), (4, "min"), (5, "maj"), (7, "maj"), (9, "min"), (11, "dim"),
              (7, "7"), (2, "min7"), (9, "min7"), (0, "maj7"), (5, "maj7"), (4, "min7"), (10, "maj")],
    "minor": [(0, "min"), (2, "dim"), (3, "maj"), (5, "min"), (7, "min"), (7, "maj"), (8, "maj"),
              (10, "maj"), (7, "7"), (0, "min7"), (5, "min7"), (3, "maj7"), (8, "maj7")],
}


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _slug(s, n=50):
    s = re.sub(r"[^\w\-਀-੿ऀ-ॿ]+", "_", str(s), flags=re.UNICODE).strip("_")
    return (s or "song")[:n]


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਆਵਾਜ਼ ਪੜ੍ਹੋ
# ═════════════════════════════════════════════════════════════════════════════
def load(path, sr=SR, max_seconds=900):
    """Any audio/video file → mono float32 at `sr` (ffmpeg; librosa if ffmpeg is missing)."""
    cmd = [FFMPEG, "-v", "error", "-i", str(path), "-t", str(max_seconds), "-vn", "-ac", "1", "-ar", str(sr),
           "-f", "f32le", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode == 0 and r.stdout:
            return np.frombuffer(r.stdout, dtype=np.float32).copy()
    except FileNotFoundError:
        pass
    import librosa
    y, _ = librosa.load(str(path), sr=sr, mono=True, duration=max_seconds)
    return y.astype(np.float32)


# ═════════════════════════════════════════════════════════════════════════════
#  2. ਨਾਮ: C / Db, ਸਰਗਮ, Roman
# ═════════════════════════════════════════════════════════════════════════════
def use_flats(key):
    if not key:
        return False
    return key["tonic"] in (FLAT_MINOR if key["mode"] == "minor" else FLAT_MAJOR)


def note_name(pc, flats=False):
    return (NOTES_FLAT if flats else NOTES_SHARP)[int(pc) % 12]


def chord_name(c, flats=False):
    if c.get("root", -1) < 0:
        return "N"
    return note_name(c["root"], flats) + QUALITIES[c["quality"]][1]


def harte(c):
    if c.get("root", -1) < 0:
        return "N"
    return f"{NOTES_SHARP[c['root']]}:{QUALITIES[c['quality']][2]}"


def sargam_of(pc, sa):
    return SARGAM[(int(pc) - int(sa)) % 12]


def roman_of(c, key):
    if c.get("root", -1) < 0 or not key:
        return ""
    r = ROMAN[(c["root"] - key["tonic"]) % 12]
    _, _, _, suf, minor = QUALITIES[c["quality"]]
    base = re.sub(r"[IV]+", lambda m: m.group(0).lower(), r) if minor else r
    return base + suf


def key_name(key, flats=None):
    if not key:
        return "?"
    flats = use_flats(key) if flats is None else flats
    return f"{note_name(key['tonic'], flats)} {key['mode']}"


def describe(result):
    """Rows for screens: [{start, end, name, sargam, roman, conf}]."""
    key, sa = result.get("key"), result.get("sa", 0)
    fl = use_flats(key)
    rows = []
    for c in result.get("chords", []):
        rows.append({"start": c["start"], "end": c["end"], "name": chord_name(c, fl),
                     "sargam": sargam_of(c["root"], sa) if c["root"] >= 0 else "",
                     "roman": roman_of(c, key), "root": c["root"], "quality": c["quality"],
                     "conf": c.get("conf", 0.0)})
    return rows


# ═════════════════════════════════════════════════════════════════════════════
#  3. Templates, ਅੰਕ, Viterbi
# ═════════════════════════════════════════════════════════════════════════════
_HARM = [(0, 1.0), (0, 0.6), (7, 0.36), (0, 0.216), (4, 0.13), (7, 0.078)]   # overtone k → (pc shift, weight)


def template(root, quality, drone=None):
    """Chord template with overtones. drone (12,): a tanpura/drone heard all the time is added to every
    template, so a loud Sa–Pa drone does not pull every chord towards the Sa chord."""
    v = np.zeros(12)
    for iv in QUALITIES[quality][0]:
        for sh, w in _HARM:
            v[(root + iv + sh) % 12] += w
    v /= np.linalg.norm(v)
    if drone is not None and np.any(drone > 0):
        v = v * np.sqrt(max(0.2, 1.0 - float(drone @ drone))) + drone
        v /= np.linalg.norm(v)
    return v


def find_drone(seg, energy):
    """Notes that never stop (tanpura, shruti box, held Sa–Pa) → (12,) vector, zeros when none."""
    on = energy > 0.25 * (np.median(energy) + 1e-9)
    if on.sum() < 8:
        return np.zeros(12)
    Cn = _norm_cols(seg[:, on])
    floor = np.percentile(Cn, 10, axis=1)               # ਸਭ ਤੋਂ ਹਲਕੇ 10% ਵੇਲੇ ਵੀ ਕਿੰਨਾ ਸੁਣਦਾ ਹੈ
    steady = floor / (np.median(Cn, axis=1) + 1e-9)     # ਡਰੋਨ: ਹਮੇਸ਼ਾ ਲਗਭਗ ਇੱਕੋ ਜਿੰਨਾ (≥ 0.6)
    d = np.clip(floor - np.median(floor), 0, None)
    d[(d < 0.12) | (steady < 0.6)] = 0.0
    if drone_sa(d) is None:                             # ਇਕੱਲਾ ਲੰਬਾ ਸੁਰ ਡਰੋਨ ਨਹੀਂ: ਸਾ ਨਾਲ ਪਾ/ਮਾ ਚਾਹੀਦਾ
        return np.zeros(12)
    return d


def drone_sa(drone):
    """A real tanpura / shruti box plays Sa with Pa (most often) or Ma: both must be steady → Sa, else None."""
    if drone is None or not np.any(drone > 0):
        return None
    for iv in (7, 5):                                    # ਪਹਿਲਾਂ ਸਾ–ਪਾ, ਫਿਰ ਸਾ–ਮਾ
        pairs = [(drone[k] + drone[(k + iv) % 12], k) for k in range(12) if drone[k] > 0 and drone[(k + iv) % 12] > 0]
        if pairs:
            return max(pairs)[1]
    return None


def states(vocab="triads"):
    """[(root, quality)] + (-1, 'N')."""
    out = [(r, q) for q in VOCABS[vocab] for r in range(12)]
    return out + [(-1, "N")]


def _norm_cols(C):
    return C / (np.linalg.norm(C, axis=0, keepdims=True) + 1e-9)


def scores(C, vocab="triads", energy=None, drone=None):
    """C (12, T) → cosine score (T, S) per state. Quiet beats favour 'N'."""
    st = states(vocab)
    Cn = _norm_cols(C)
    T = Cn.shape[1]
    S = np.zeros((T, len(st)))
    for j, (r, q) in enumerate(st[:-1]):
        S[:, j] = template(r, q, drone) @ Cn
        if q not in ("maj", "min"):
            S[:, j] -= EXTENDED_PRIOR
    quiet = np.zeros(T, bool) if energy is None else energy < 0.06 * (np.median(energy[energy > 0]) if
                                                                      np.any(energy > 0) else 1.0)
    S[:, -1] = np.where(quiet, 1.0, 0.25)
    return S, st


def key_bonus(st, key, bonus=0.03):
    b = np.zeros(len(st))
    if not key:
        return b
    dia = {((key["tonic"] + iv) % 12, q) for iv, q in DIATONIC[key["mode"]]}
    for j, (r, q) in enumerate(st):
        if (r, q) in dia:
            b[j] = bonus
    return b


def viterbi(E, switch_cost):
    """E (T, S) log-scores; uniform switching cost → best path (O(T·S))."""
    T, S = E.shape
    D = E[0].copy()
    B = np.zeros((T, S), dtype=np.int32)
    idx = np.arange(S)
    for t in range(1, T):
        j = int(np.argmax(D))
        sw = D[j] - switch_cost
        stay = D >= sw
        B[t] = np.where(stay, idx, j)
        D = np.where(stay, D, sw) + E[t]
    path = np.zeros(T, dtype=np.int32)
    path[-1] = int(np.argmax(D))
    for t in range(T - 1, 0, -1):
        path[t - 1] = B[t, path[t]]
    return path


# ═════════════════════════════════════════════════════════════════════════════
#  4. ਸੁਰ (key)
# ═════════════════════════════════════════════════════════════════════════════
def key_candidates(chroma_mean, chords=None):
    """All 24 keys scored. chroma_mean: (12,). chords: decoded [{start,end,root,quality}] (optional)."""
    x = np.asarray(chroma_mean, float)
    x = x - x.mean()
    out = []
    voiced = [c for c in (chords or []) if c["root"] >= 0]
    total = sum(c["end"] - c["start"] for c in voiced) or 1.0
    for mode, prof in (("major", KK_MAJOR), ("minor", KK_MINOR)):
        for k in range(12):
            p = np.roll(prof, k)
            p = p - p.mean()
            r = float(x @ p / (np.linalg.norm(x) * np.linalg.norm(p) + 1e-9))
            fam = ("min", "min7") if mode == "minor" else ("maj", "7", "maj7")
            tonic = sum(c["end"] - c["start"] for c in voiced if c["root"] == k and c["quality"] in fam) / total
            dia = {((k + iv) % 12, q) for iv, q in DIATONIC[mode]}
            fit = sum(c["end"] - c["start"] for c in voiced if (c["root"], c["quality"]) in dia) / total
            edge = 0.0
            if voiced:
                edge = 0.5 * ((voiced[0]["root"], voiced[0]["quality"] in fam) == (k, True)) + \
                    0.5 * ((voiced[-1]["root"], voiced[-1]["quality"] in fam) == (k, True))
            score = r + (0.6 * tonic + 0.3 * fit + 0.25 * edge if voiced else 0.0)
            out.append({"tonic": k, "mode": mode, "score": round(score, 4), "kk": round(r, 4)})
    out.sort(key=lambda d: -d["score"])
    e = np.exp(12 * (np.array([d["score"] for d in out]) - out[0]["score"]))
    for d, p in zip(out, e / e.sum()):
        d["p"] = round(float(p), 3)
    return out


def detect_key(chroma_mean, chords=None):
    cands = key_candidates(chroma_mean, chords)
    best = dict(cands[0])
    best["confidence"] = best["p"]
    best["name"] = key_name(best)
    best["alternatives"] = [{"name": key_name(c), "p": c["p"]} for c in cands[1:4]]
    return best


# ═════════════════════════════════════════════════════════════════════════════
#  5. ਪੂਰਾ ਵਿਸ਼ਲੇਸ਼ਣ
# ═════════════════════════════════════════════════════════════════════════════
def features(y, sr=SR, progress=None):
    """→ dict(chroma (12,T) per beat, bounds (sec), energy, tempo, beats, tuning, chroma_mean)."""
    import librosa
    _say(progress, 10, "🎚 ਢੋਲ/ਤਾਲ ਵੱਖ ਕਰ ਰਿਹਾ ਹਾਂ (ਸਿਰਫ਼ ਸੁਰੀਲਾ ਹਿੱਸਾ)…")
    y_h = librosa.effects.harmonic(y, margin=2.0)
    _say(progress, 30, "🎼 ਟਿਊਨਿੰਗ ਅਤੇ chroma…")
    tuning = float(librosa.estimate_tuning(y=y_h, sr=sr))
    C = librosa.feature.chroma_cqt(y=y_h, sr=sr, hop_length=HOP, tuning=tuning, bins_per_octave=36, norm=None)
    C = np.log1p(30.0 * C / (C.max() + 1e-9))
    nfr = C.shape[1]
    _say(progress, 50, "🥁 ਤਾਲ (beats)…")
    try:
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=HOP, units="frames")
        tempo = float(np.atleast_1d(tempo)[0])
    except Exception:
        tempo, beats = 0.0, np.array([], int)
    beats = np.asarray(beats, int)
    beats = beats[(beats > 0) & (beats < nfr)]
    step = int(round(0.5 * sr / HOP))
    if len(beats) < 8 or not (40 <= tempo <= 240):
        grid, tempo_ok = np.arange(step, nfr, step), False      # ਤਾਲ ਨਹੀਂ ਮਿਲੀ: ਹਰ ਅੱਧਾ ਸਕਿੰਟ
    else:
        grid, tempo_ok = beats, True
        if np.median(np.diff(beats)) * HOP / sr > 0.75:          # ਹੌਲੀ ਗੀਤ: ਅੱਧੀ-ਬੀਟ
            mids = (beats[:-1] + beats[1:]) // 2
            grid = np.sort(np.concatenate([beats, mids]))
    bounds = np.unique(np.concatenate([[0], grid, [nfr]]))
    seg = np.stack([np.median(C[:, a:b], axis=1) if b > a else np.zeros(12)
                    for a, b in zip(bounds[:-1], bounds[1:])], axis=1)
    energy = seg.sum(axis=0)
    tsec = librosa.frames_to_time(bounds, sr=sr, hop_length=HOP)
    tsec[-1] = len(y) / sr
    w = energy / (energy.max() + 1e-9)
    chroma_mean = (_norm_cols(seg) * w).sum(axis=1)
    drone = find_drone(seg, energy)
    return {"chroma": seg, "bounds": tsec, "energy": energy, "tempo": round(tempo, 1) if tempo_ok else 0.0,
            "drone": drone, "frames": C, "frame_times": librosa.frames_to_time(np.arange(nfr), sr=sr, hop_length=HOP),
            "beats": [round(float(t), 3) for t in librosa.frames_to_time(beats, sr=sr, hop_length=HOP)],
            "tuning": tuning, "chroma_mean": chroma_mean}


def decode(feat, vocab="triads", key=None, switch_cost=1.6, beta=18.0):
    S, st = scores(feat["chroma"], vocab, feat["energy"], feat.get("drone"))
    S = S + key_bonus(st, key)
    dur = np.diff(feat["bounds"])
    wdur = np.clip(dur / (np.median(dur) + 1e-9), 0.5, 4.0)
    path = viterbi(beta * S * wdur[:, None], switch_cost * beta * 0.1)
    out = []
    for i, j in enumerate(path):
        r, q = st[j]
        a, b = float(feat["bounds"][i]), float(feat["bounds"][i + 1])
        conf = float(S[i, j])
        if out and out[-1]["root"] == r and out[-1]["quality"] == q:
            out[-1]["end"] = b
            out[-1]["_c"].append(conf)
        else:
            out.append({"start": a, "end": b, "root": int(r), "quality": q, "_c": [conf]})
    for c in out:
        c["conf"] = round(float(np.clip(np.mean(c.pop("_c")), 0, 1)), 2)
    refine(feat, out)
    for c in out:
        c["start"], c["end"] = round(c["start"], 3), round(c["end"], 3)
    return out


def refine(feat, chords):
    """Beats can be half a beat off the real change: move each change to the best frame (±0.6 segment)."""
    C, ft = feat.get("frames"), feat.get("frame_times")
    if C is None or len(chords) < 2:
        return chords
    Cn = _norm_cols(C)
    seg = float(np.median(np.diff(feat["bounds"])))
    hop = float(ft[1] - ft[0]) if len(ft) > 1 else 0.023

    def sim(c, a, b):
        if c["root"] < 0:
            return np.full(b - a, 0.25)
        return template(c["root"], c["quality"], feat.get("drone")) @ Cn[:, a:b]

    for c1, c2 in zip(chords[:-1], chords[1:]):
        tb = c2["start"]
        lo = max(c1["start"] + 2 * hop, tb - 0.6 * seg)
        hi = min(c2["end"] - 2 * hop, tb + 0.6 * seg)
        i0, i1 = int(np.searchsorted(ft, lo)), int(np.searchsorted(ft, hi))
        if i1 - i0 < 3:
            continue
        s1, s2 = sim(c1, i0, i1), sim(c2, i0, i1)
        # k = ਪਹਿਲਾ frame ਜੋ c2 ਦਾ ਹੈ: ਅੰਕ = sum(s1[:k]) + sum(s2[k:])
        score = np.concatenate([[0], np.cumsum(s1)]) + (s2.sum() - np.concatenate([[0], np.cumsum(s2)]))
        k = int(np.argmax(score))
        t = float(ft[i0 + k]) if i0 + k < len(ft) else tb
        c1["end"] = c2["start"] = t
    return chords


def sa_from_stems(path):
    """The 📥 Stems tab may already know Sa for this song (vocals + drone) — reuse it."""
    try:
        lib = amrit_paths.ROOT / "stems_library"
        want = str(Path(path).expanduser().resolve())
        for info in sorted(lib.glob("*/info.json"), reverse=True):
            d = json.loads(info.read_text(encoding="utf-8"))
            if str(Path(d.get("source_file", "")).expanduser().resolve()) == want and d.get("sa_hz") and \
                    (d.get("sa_confidence") or 0) >= 0.3:
                return int(round(69 + 12 * np.log2(float(d["sa_hz"]) / 440.0))) % 12
    except Exception:
        pass
    return None


def analyze(path=None, vocab="triads", sa=None, beats_per_bar=4, y=None, sr=SR, title=None, progress=None):
    """
    Song → {"key", "sa", "chords", "tempo", "beats", "duration", …}.
    sa: None = auto (Stems tab's Sa if known, else the key's tonic) or a pitch class 0-11.
    """
    t0 = time.time()
    if y is None:
        _say(progress, 3, "📂 ਗੀਤ ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ…")
        y = load(path, sr)
    if len(y) < sr * 2:
        raise ValueError("ਗੀਤ ਬਹੁਤ ਛੋਟਾ ਹੈ (2 ਸਕਿੰਟ ਤੋਂ ਘੱਟ) · too short")
    feat = features(y, sr, progress)
    _say(progress, 70, "🎸 ਕੌਰਡ ਪਛਾਣ ਰਿਹਾ ਹਾਂ…")
    key0 = detect_key(feat["chroma_mean"])
    chords = decode(feat, vocab, key0)
    key = detect_key(feat["chroma_mean"], chords)
    if (key["tonic"], key["mode"]) != (key0["tonic"], key0["mode"]):
        chords = decode(feat, vocab, key)
        key = detect_key(feat["chroma_mean"], chords)
    sa_from = "user"
    dsa = drone_sa(feat.get("drone"))
    dr = feat.get("drone")
    if dsa is not None and dr[key["tonic"]] > 0 and (dr[(key["tonic"] + 7) % 12] > 0 or dr[(key["tonic"] + 5) % 12] > 0):
        dsa = key["tonic"]                               # ਸਾ–ਪਾ ਜਾਂ ਸਾ–ਮਾ: key ਦੀ tonic ਵਾਲਾ ਪੜ੍ਹਨਾ ਚੁਣੋ
    if sa is None:
        sa = sa_from_stems(path) if path else None
        sa_from = "stems"
        if sa is None and dsa is not None:
            sa, sa_from = dsa, "drone"
        if sa is None:
            sa, sa_from = key["tonic"], "key"
    _say(progress, 100, f"✅ {len(chords)} ਕੌਰਡ · key {key['name']}")
    return {"source": str(path) if path else "", "title": title or (Path(path).stem if path else "song"),
            "duration": round(len(y) / sr, 2), "tempo": feat["tempo"], "beats": feat["beats"],
            "beats_per_bar": int(beats_per_bar), "vocab": vocab, "tuning_cents": round(feat["tuning"] * 100, 1),
            "key": key, "sa": int(sa) % 12, "sa_from": sa_from, "chords": chords, "transposed": 0,
            "drone": [int(k) for k in np.nonzero(feat.get("drone", np.zeros(12)) > 0)[0]],
            "engine": "librosa chroma + HMM (no AI)", "seconds": round(time.time() - t0, 1)}


def transpose(result, n):
    """Move every chord, the key and Sa by n semitones (for another singer's scale)."""
    r = copy.deepcopy(result)
    n = int(n)
    for c in r["chords"]:
        if c["root"] >= 0:
            c["root"] = (c["root"] + n) % 12
    r["key"]["tonic"] = (r["key"]["tonic"] + n) % 12
    r["key"]["name"] = key_name(r["key"])
    r["sa"] = (r["sa"] + n) % 12
    r["transposed"] = r.get("transposed", 0) + n
    return r


def chord_at(result, t):
    for c in result.get("chords", []):
        if c["start"] <= t < c["end"]:
            return c
    return None


# ═════════════════════════════════════════════════════════════════════════════
#  6. ਫਾਈਲਾਂ
# ═════════════════════════════════════════════════════════════════════════════
def _mmss(t):
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{int(t % 60):02d}"


def bar_grid(result):
    """Bar start times. The beat grid is moved onto the (precise) chord-change times, and the downbeat is the
    beat where most chords change. No beat found → bars from the tempo (or 2 s)."""
    bpb = max(1, int(result.get("beats_per_bar", 4)))
    beats = np.array(result.get("beats") or [], float)
    d = result["duration"]
    changes = np.array([c["start"] for c in result.get("chords", [])[1:]], float)
    if len(beats) >= bpb * 2:
        bi = float(np.median(np.diff(beats)))
        if len(changes):
            off = changes[:, None] - beats[None, :]
            near = off[np.arange(len(changes)), np.abs(off).argmin(axis=1)]
            near = near[np.abs(near) < 0.5 * bi]
            if len(near) >= 2:
                beats = beats + float(np.median(near))          # ਬੀਟਾਂ ਕੌਰਡ-ਬਦਲਾਅ ਉੱਤੇ
        best, best_k = -1.0, 0
        for k in range(bpb):
            bars = beats[k::bpb]
            if not len(changes) or not len(bars):
                break
            hit = float(np.sum(np.min(np.abs(changes[:, None] - bars[None, :]), axis=1) < 0.3 * bi))
            if hit > best:
                best, best_k = hit, k
        bars = list(beats[best_k::bpb])
        step = bi * bpb
        while bars and bars[0] - step > -0.05:
            bars.insert(0, bars[0] - step)
        bars = [max(0.0, b) for b in bars]
        if bars and bars[0] > 0.05:
            bars.insert(0, 0.0)
        while bars and bars[-1] + step < d:
            bars.append(bars[-1] + step)
    else:
        step = 60.0 / result["tempo"] * bpb if result.get("tempo") else 2.0
        bars = list(np.arange(0, d, step))
    out = []
    for b in bars:
        if not out or b - out[-1] > 0.1:
            out.append(round(float(b), 3))
    return out + [d]


def chart_text(result, bars_per_line=4, sargam=True):
    rows = describe(result)
    key = result["key"]
    fl = use_flats(key)
    head = [f"🎸 Chords — {result.get('title', '')}".rstrip(" —"),
            f"Key: {key_name(key)}  ·  Sa = {note_name(result['sa'], fl)}  ·  "
            + (f"≈ {result['tempo']:.0f} BPM  ·  " if result.get("tempo") else "")
            + f"{result.get('beats_per_bar', 4)} beats/bar"
            + (f"  ·  transposed {result['transposed']:+d}" if result.get("transposed") else ""),
            SARGAM_HELP if sargam else "", ""]
    bars = bar_grid(result)
    cells, scells = [], []
    for a, b in zip(bars[:-1], bars[1:]):
        need = min(0.3 * (b - a), 0.6)                  # ਪਿਛਲੇ/ਅਗਲੇ ਖੰਡ ਤੋਂ ਛੋਟਾ ਟੁਕੜਾ ਨਹੀਂ ਗਿਣਨਾ
        inside = [r for r in rows if min(r["end"], b) - max(r["start"], a) >= need]
        names = [r["name"] for r in inside]
        sg = [r["sargam"] or "-" for r in inside]
        dd = [names[0]] if names else ["N"]
        ds = [sg[0]] if sg else ["-"]
        for nm, s in zip(names[1:], sg[1:]):
            if nm != dd[-1]:
                dd.append(nm)
                ds.append(s)
        cells.append((a, " ".join(dd)))
        scells.append(" ".join(ds))
    width = max([len(c) for _, c in cells] + [6]) + 2
    lines = head
    for i in range(0, len(cells), bars_per_line):
        part = cells[i:i + bars_per_line]
        lines.append(f"[{_mmss(part[0][0])}]".ljust(9) + "|" + "|".join(f" {c:<{width - 1}}" for _, c in part) + "|")
        if sargam:
            sp = scells[i:i + bars_per_line]
            lines.append(" " * 9 + "|" + "|".join(f" {s:<{width - 1}}" for s in sp) + "|")
    used = []
    for r in rows:
        if r["name"] != "N" and r["name"] not in [u[0] for u in used]:
            used.append((r["name"], r["sargam"], r["roman"]))
    lines += ["", "Chords used / ਵਰਤੇ ਕੌਰਡ:  " + "   ".join(f"{n} ({s}, {ro})" for n, s, ro in used)]
    alts = ", ".join(f"{a['name']} {a['p']:.0%}" for a in key.get("alternatives", [])[:2])
    lines += [f"Key confidence {key.get('confidence', 0):.0%}" + (f" (other: {alts})" if alts else ""),
              "Made with Amrit Virasat Studio — automatic chords; check by ear before performing."]
    return "\n".join(lines) + "\n"


def lab_text(result):
    return "".join(f"{c['start']:.3f}\t{c['end']:.3f}\t{harte(c)}\n" for c in result["chords"])


def read_lab(text):
    out = []
    for ln in text.splitlines():
        p = ln.split()
        if len(p) >= 3:
            out.append((float(p[0]), float(p[1]), p[2]))
    return out


def midi_notes(result):
    """Chord track: bass note (octave 2) + close voicing around middle C."""
    notes = []
    for c in result["chords"]:
        if c["root"] < 0:
            continue
        d = c["end"] - c["start"]
        notes.append((c["start"], d, 36 + c["root"]))
        for iv in QUALITIES[c["quality"]][0]:
            notes.append((c["start"], d, 55 + (c["root"] + iv - 7) % 12))
    return notes


def save_midi(result, path):
    from stem_splitter import write_midi
    bpm = result["tempo"] if 40 <= (result.get("tempo") or 0) <= 240 else 120.0
    write_midi(midi_notes(result), path, bpm=bpm, program=20, name=f"Chords {key_name(result['key'])}")
    return str(path)


def chordpro(result, lines, title=None):
    """ChordPro (.cho): chords inside synced lyric lines. lines: [{start,end,text,words?}]."""
    key = result["key"]
    fl = use_flats(key)
    rows = [r for r in describe(result) if r["name"] != "N"]
    out = ["{title: %s}" % (title or result.get("title", "")), "{key: %s}" % key_name(key)]
    if result.get("tempo"):
        out.append("{tempo: %d}" % round(result["tempo"]))
    out.append("{comment: Sa = %s · %s}" % (note_name(result["sa"], fl), SARGAM_HELP))
    out.append("")
    for ln in lines:
        a, b = ln["start"], ln.get("end") or (ln["start"] + 4)
        words = ln.get("words") or []
        toks = ln["text"].split()
        if not toks:
            continue
        if not words or len(words) != len(toks):        # ਸ਼ਬਦਾਂ ਦਾ ਸਮਾਂ ਨਹੀਂ: ਅੱਖਰਾਂ ਦੇ ਹਿਸਾਬ ਵੰਡੋ
            tot = sum(len(t) + 1 for t in toks)
            acc, words = 0, []
            for t in toks:
                words.append({"start": a + (b - a) * acc / tot})
                acc += len(t) + 1
        marks = {}                                   # ਸ਼ਬਦ → ਉਸ ਤੋਂ ਪਹਿਲਾਂ ਲਿਖਿਆ ਕੌਰਡ (ਲਾਈਨ ਦੇ ਸ਼ੁਰੂ ਵਾਲਾ ਹਮੇਸ਼ਾ)
        for r in (r for r in rows if r["end"] > a + 0.05 and r["start"] < b - 0.05):
            t = max(r["start"], a)
            i = min(range(len(words)), key=lambda k: abs(words[k]["start"] - t))
            marks.setdefault(i, r["name"])
        out.append(" ".join((f"[{marks[i]}]" if i in marks else "") + tok for i, tok in enumerate(toks)))
    out += ["", "{comment: Made with Amrit Virasat Studio — automatic chords}"]
    return "\n".join(out) + "\n"


def save_all(result, out_base=None, formats=("txt", "json", "lab", "mid")):
    """Write the chosen files next to each other. Returns {fmt: path}."""
    if out_base is None:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out_base = OUT_DIR / f"{_slug(result.get('title', 'song'))}_chords_{time.strftime('%Y%m%d-%H%M%S')}"
    out_base = str(out_base)
    Path(out_base).parent.mkdir(parents=True, exist_ok=True)
    files = {}
    if "txt" in formats:
        files["txt"] = out_base + ".txt"
        Path(files["txt"]).write_text(chart_text(result), encoding="utf-8")
    if "json" in formats:
        files["json"] = out_base + ".json"
        d = dict(result)
        d["rows"] = describe(result)
        Path(files["json"]).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    if "lab" in formats:
        files["lab"] = out_base + ".lab"
        Path(files["lab"]).write_text(lab_text(result), encoding="utf-8")
    if "mid" in formats:
        files["mid"] = save_midi(result, out_base + ".mid")
    return files


# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    res = analyze(a[0], a[1] if len(a) > 1 else "triads",
                  progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True))
    print(chart_text(res))
    print(save_all(res))
