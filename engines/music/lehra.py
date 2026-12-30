# -*- coding: utf-8 -*-
"""
lehra.py — 🪘 ਲਹਿਰਾ (nagma): a melody that holds the taal, on the Studio's one Sa   (2026-11-26)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Why. The sequencer's "Pahadi Lehra 16M" was a made-up note pattern. A lehra is written for a raag and a taal:
one avartan (or more), each vibhag in its place, landing on Sa at sam. iLehra keeps 109 such lehras and tunes its
tanpura to the lehra's pitch and raag; its tempo is matras per minute. This is that, for the Studio:

  notation       one line per avartan, "|" between vibhags, one token per matra:
                    S  R  g  M  P  d  N   (komal = small letter, tivra Ma = m)
                    .N  = mandra (lower octave)      S'  = taar (upper octave)
                    R,g = two notes in one matra (any number, equal parts)      -  = hold the last note
                    ~  = silence
  check()        every avartan has the taal's matras and vibhags; every note belongs to the raag;
                 the lehra lands on a note at sam (S by default)
  render()       the lehra on harmonium / sarangi / bansuri / sitar at the one Sa (sur.py), at any matras a
                 minute; the tabla's theka on the matras; a tanpura on its own clock (its first string from the
                 raag: Pa, or Ma when the raag has no Pa — as iLehra tunes its tanpura); a loop that joins
                 without a gap (the last notes ring over into the start)
  library()      the lehras in the Studio folder lehras/ and in ~/.amrit_virasat/lehras/ (your own)

Honest note: the lehras shipped here were composed for the Studio inside each raag's notes and the taal's
structure. They are not traditional nagmas handed down by ustads. Add your own: the same small text format.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import numpy as np

import sur

SR = 44100
HERE = Path(__file__).resolve().parents[2] / "lehras"
USER_DIR = Path(os.environ.get("AMRIT_LEHRA_DIR", str(Path.home() / ".amrit_virasat" / "lehras")))
MPM_RANGE = (15, 500)          # matras a minute, iLehra's range

TOKEN = {"S": "Sa", "r": "re", "R": "Re", "g": "ga", "G": "Ga", "M": "Ma", "m": "ma", "P": "Pa",
         "d": "dha", "D": "Dha", "n": "ni", "N": "Ni"}

RAAGS = {   # notes, tanpura first string, Punjabi name
    "Kirwani":     {"notes": "S R g M P d N", "first": "Pa", "pa": "ਕਿਰਵਾਨੀ"},
    "Yaman":       {"notes": "S R G m P D N", "first": "Pa", "pa": "ਯਮਨ"},
    "Bhimpalasi":  {"notes": "S R g M P D n", "first": "Pa", "pa": "ਭੀਮਪਲਾਸੀ"},
    "Malkauns":    {"notes": "S g M d n", "first": "Ma", "pa": "ਮਾਲਕੌਂਸ"},
    "Hamsadhwani": {"notes": "S R G P N", "first": "Pa", "pa": "ਹੰਸਧ੍ਵਨੀ"},
    "Bageshri":    {"notes": "S R g M P D n", "first": "Ma", "pa": "ਬਾਗੇਸ਼੍ਰੀ"},
    "Bhupali":     {"notes": "S R G P D", "first": "Pa", "pa": "ਭੂਪਾਲੀ"},
    "Kafi":        {"notes": "S R g M P D n", "first": "Pa", "pa": "ਕਾਫ਼ੀ"},
    "Des":         {"notes": "S R G M P D n N", "first": "Pa", "pa": "ਦੇਸ"},
    "Pahadi":      {"notes": "S R G M P D n", "first": "Pa", "pa": "ਪਹਾੜੀ"},
    "Bhairavi":    {"notes": "S r R g M P d n", "first": "Pa", "pa": "ਭੈਰਵੀ"},
    "Bhairav":     {"notes": "S r G M P d N", "first": "Pa", "pa": "ਭੈਰਵ"},
    "Marwa":       {"notes": "S r G m D N", "first": "Ni", "pa": "ਮਾਰਵਾ"},
}

# theka tokens: one per matra; "Dha,Ge" = two strokes in a matra; "-" = open hold (lets previous bol ring).
# Every taal carries authentic matras, vibhag, khali (1-based), typical chaal mpm, and classical/Gurmat theka.
TAALS = {
    "Tisra":         {"matras": 3,  "vibhag": [3],                   "khali": [],     "mpm": 140, "pa": "ਤਿਸਰਾ (3 ਮਾਤਰਾ)",
                      "theka": "Dha Dhin Na"},
    "Kaharwa4":      {"matras": 4,  "vibhag": [2, 2],                "khali": [3],    "mpm": 120, "pa": "ਚਾਰ-ਮਾਤਰਾ (ਅਰਧ ਕਹਿਰਵਾ)",
                      "theka": "Dha Dhin Na Tin"},
    "ArdhaJhaptaal": {"matras": 5,  "vibhag": [2, 3],                "khali": [3],    "mpm": 130, "pa": "ਅਰਧ-ਝਪਤਾਲ / ਝੰਪਾ (5 ਮਾਤਰਾ)",
                      "theka": "Dhin Na Dhin Dhin Na"},
    "Dadra":         {"matras": 6,  "vibhag": [3, 3],                "khali": [4],    "mpm": 140, "pa": "ਦਾਦਰਾ",
                      "theka": "Dha Dhin Na Dha Tin Na"},
    "Rupak":         {"matras": 7,  "vibhag": [3, 2, 2],             "khali": [1],    "mpm": 130, "pa": "ਰੂਪਕ",
                      "theka": "Tin Tin Na Dhin Na Dhin Na"},
    "Tivra":         {"matras": 7,  "vibhag": [3, 2, 2],             "khali": [],     "mpm": 150, "pa": "ਤੀਵ੍ਰਾ (ਗੁਰਮਤਿ/ਧਰੁਪਦ)",
                      "theka": "Dha Dhin Ta Te Ke Ge Na"},
    "Keharwa":       {"matras": 8,  "vibhag": [4, 4],                "khali": [5],    "mpm": 140, "pa": "ਕਹਿਰਵਾ",
                      "theka": "Dha Ge Na Ti Na Ke Dhin Na"},
    "Bhajani":       {"matras": 8,  "vibhag": [4, 4],                "khali": [5],    "mpm": 135, "pa": "ਭਜਨੀ (ਕੀਰਤਨ/ਭਜਨ)",
                      "theka": "Dhin Na Dhin,Dhin Na Tin Na Tin,Tin Na"},
    "Matta":         {"matras": 9,  "vibhag": [2, 2, 2, 3],          "khali": [3, 7], "mpm": 120, "pa": "ਮੱਤ ਤਾਲ (9 ਮਾਤਰਾ)",
                      "theka": "Dha Ge Dhin Na Te Te Dhin Na Na"},
    "Jhaptaal":      {"matras": 10, "vibhag": [2, 3, 2, 3],          "khali": [6],    "mpm": 130, "pa": "ਝਪਤਾਲ",
                      "theka": "Dhin Na Dhin Dhin Na Tin Na Dhin Dhin Na"},
    "Sultaal":       {"matras": 10, "vibhag": [2, 2, 2, 2, 2],       "khali": [3, 9], "mpm": 140, "pa": "ਸੂਲਤਾਲ (ਗੁਰਮਤਿ/ਧਰੁਪਦ)",
                      "theka": "Dha Dha Dhin Ta Ke Dha Te Ke Ge Na"},
    "Ektaal":        {"matras": 12, "vibhag": [2, 2, 2, 2, 2, 2],    "khali": [3, 7], "mpm": 120, "pa": "ਏਕਤਾਲ",
                      "theka": "Dhin Dhin Dha,Ge Te,Te,Ke,Te Tun Na Ke Ta Dha,Ge Te,Te,Ke,Te Dhin Na"},
    "Chautaal":      {"matras": 12, "vibhag": [2, 2, 2, 2, 2, 2],    "khali": [3, 7], "mpm": 130, "pa": "ਚੌਤਾਲ (ਗੁਰਮਤਿ/ਧਰੁਪਦ)",
                      "theka": "Dha Dha Dhin Ta Ke Dha Dhin Ta Te Ke Ge Na"},
    "Deepchandi":    {"matras": 14, "vibhag": [3, 4, 3, 4],          "khali": [8],    "mpm": 110, "pa": "ਦੀਪਚੰਦੀ (ਠੁਮਰੀ/ਕੀਰਤਨ)",
                      "theka": "Dha Dhin - Dha Dha Tin - Ta Tin - Dha Dha Dhin -"},
    "Dhamar":        {"matras": 14, "vibhag": [5, 2, 3, 4],          "khali": [8],    "mpm": 115, "pa": "ਧਮਾਰ (ਧਰੁਪਦ/ਹੋਲੀ)",
                      "theka": "Ke Dhin Te Dhin Te Dha - Ge Ti Te Ti Te Ta -"},
    "Teentaal":      {"matras": 16, "vibhag": [4, 4, 4, 4],          "khali": [9],    "mpm": 140, "pa": "ਤੀਨਤਾਲ",
                      "theka": "Dha Dhin Dhin Dha Dha Dhin Dhin Dha Dha Tin Tin Ta Ta Dhin Dhin Dha"},
    "Punjabi":       {"matras": 16, "vibhag": [4, 4, 4, 4],          "khali": [9],    "mpm": 135, "pa": "ਪੰਜਾਬੀ / ਅੱਧਾ (ਸਿਤਾਰਖ਼ਾਨੀ)",
                      "theka": "Dha Dhin - Dha Dha Dhin - Dha Dha Tin - Ta Ta Dhin - Dha"},
    "Tilwada":       {"matras": 16, "vibhag": [4, 4, 4, 4],          "khali": [9],    "mpm": 80,  "pa": "ਤਿਲਵਾੜਾ (ਵਿਲੰਬਿਤ)",
                      "theka": "Dha Te,Te Dhin Dhin Dha Dha Tin Tin Ta Te,Te Dhin Dhin Dha Dha Dhin Dhin"},
}
INSTRUMENTS = {"harmonium": "ਹਾਰਮੋਨੀਅਮ", "sarangi": "ਸਾਰੰਗੀ", "violin": "ਵਾਇਲਨ", "bansuri": "ਬੰਸਰੀ", "sitar": "ਸਿਤਾਰ"}
_EQUAL = {"harmonium"}         # a harmonium's reeds are equal-tempered; bowed and blown notes follow sur.py


# ── notation ──
def _note(tok: str):
    """'.N' → ('Ni', -1); "S'" → ('Sa', 1); '-' hold; '~' rest."""
    tok = tok.strip()
    if tok in ("-", "~"):
        return tok
    octv = 0
    while tok.startswith("."):
        octv -= 1
        tok = tok[1:]
    while tok.endswith("'"):
        octv += 1
        tok = tok[:-1]
    if tok not in TOKEN:
        raise ValueError(f"ਅਣਜਾਣ ਸੁਰ · unknown note “{tok}”")
    return TOKEN[tok], octv


def parse(text: str) -> dict:
    """The .lehra text → {name, raag, taal, by, avartans: [[vibhag: [matra: [token]]]]}."""
    meta, rows = {}, []
    for ln in text.splitlines():
        ln = ln.split("#", 1)[0].rstrip() if not ln.lstrip().startswith("#") else ""
        if not ln.strip():
            continue
        m = re.match(r"\s*([A-Za-z_]+)\s*:\s*(.+)$", ln)
        if m and "|" not in ln:
            meta[m.group(1).lower()] = m.group(2).strip()
            continue
        if "|" in ln:
            parts = [p.strip() for p in ln.strip().strip("|").split("|")]
            rows.append([[t.split(",") for t in p.split()] for p in parts])
    return {"name": meta.get("name", "ਲਹਿਰਾ"), "raag": meta.get("raag", ""), "taal": meta.get("taal", "Teentaal"),
            "by": meta.get("by", ""), "sam": meta.get("sam", "S"), "note": meta.get("note", ""), "avartans": rows}


def to_text(lehra: dict) -> str:
    out = [f"name: {lehra['name']}", f"raag: {lehra['raag']}", f"taal: {lehra['taal']}"]
    if lehra.get("by"):
        out.append(f"by: {lehra['by']}")
    for row in lehra["avartans"]:
        out.append("| " + " | ".join(" ".join(",".join(m) for m in v) for v in row) + " |")
    return "\n".join(out) + "\n"


def check(lehra: dict) -> list:
    """Problems as sentences (empty = good): matras and vibhags against the taal, notes against the raag,
    sam on a note."""
    errs = []
    taal = TAALS.get(lehra["taal"])
    if not taal:
        return [f"ਤਾਲ ਨਹੀਂ ਮਿਲਿਆ · unknown taal “{lehra['taal']}”"]
    raag = RAAGS.get(lehra["raag"])
    allowed = {TOKEN[t] for t in raag["notes"].split()} if raag else None
    if not lehra["avartans"]:
        return ["ਕੋਈ ਆਵਰਤਨ ਨਹੀਂ · no avartan"]
    for i, row in enumerate(lehra["avartans"], 1):
        sizes = [len(v) for v in row]
        if sum(sizes) != taal["matras"]:
            errs.append(f"ਆਵਰਤਨ {i}: {sum(sizes)} ਮਾਤਰਾਵਾਂ, {lehra['taal']} ਵਿੱਚ {taal['matras']} · avartan {i} has {sum(sizes)} matras")
        elif sizes != taal["vibhag"]:
            errs.append(f"ਆਵਰਤਨ {i}: ਵਿਭਾਗ {sizes}, ਚਾਹੀਦੇ {taal['vibhag']} · vibhags")
        for v in row:
            for m in v:
                for t in m:
                    try:
                        n = _note(t)
                    except ValueError as e:
                        errs.append(f"ਆਵਰਤਨ {i}: {e}")
                        continue
                    if allowed is not None and isinstance(n, tuple) and n[0] not in allowed:
                        errs.append(f"ਆਵਰਤਨ {i}: “{t}” {lehra['raag']} ਵਿੱਚ ਨਹੀਂ · not in the raag")
    first = lehra["avartans"][0][0][0][0] if lehra["avartans"][0] and lehra["avartans"][0][0] else "~"
    want = lehra.get("sam") or "S"
    try:
        if _note(first)[0] != _note(want)[0]:
            errs.append(f"ਸਮ ਉੱਤੇ {first}, ਚਾਹੀਦਾ {want} · sam lands on {first}")
    except (ValueError, TypeError):
        errs.append("ਸਮ ਉੱਤੇ ਸੁਰ ਨਹੀਂ · no note on sam")
    return errs


def events(lehra: dict, mpm: float, avartans: int = 1) -> list:
    """[(start s, length s, swar, octave)] — holds joined, rests left out."""
    matra = 60.0 / float(mpm)
    out, t = [], 0.0
    rows = [r for _ in range(max(1, avartans)) for r in lehra["avartans"]]
    for row in rows:
        for v in row:
            for m in v:
                step = matra / len(m)
                for tok in m:
                    n = _note(tok)
                    if n == "-":
                        if out:
                            s, ln, sw, o = out[-1]
                            out[-1] = (s, ln + step, sw, o)
                    elif n != "~":
                        out.append((t, step, n[0], n[1]))
                    t += step
    return out


def _vibhag_starts(taal: str) -> set:
    """1-based matra numbers where each vibhag starts."""
    starts, pos = set(), 1
    for sz in TAALS[taal]["vibhag"]:
        starts.add(pos)
        pos += sz
    return starts


def theka_events(taal: str, mpm: float, avartans: int = 1) -> list:
    """[(start s, stroke, strong)] — strong on sam; skips '-'/'~' open holds."""
    tl = TAALS[taal]
    matra = 60.0 / float(mpm)
    toks = tl["theka"].split()
    out = []
    for a in range(max(1, avartans)):
        for i, tok in enumerate(toks):
            parts = tok.split(",")
            for j, st in enumerate(parts):
                if st in ("-", "~", ""):
                    continue
                out.append(((a * tl["matras"] + i + j / len(parts)) * matra, st, i == 0 and j == 0))
    return out


def theka_events_rich(taal: str, mpm: float, avartans: int = 1) -> list:
    """[(start s, stroke, velocity)] — authentic Sam / Taali / Khali / sub-bol chaal dynamics."""
    tl = TAALS[taal]
    matra = 60.0 / float(mpm)
    toks = tl["theka"].split()
    vstarts = _vibhag_starts(taal)
    khalis = set(tl.get("khali") or [])
    out = []
    for a in range(max(1, avartans)):
        for i, tok in enumerate(toks):
            m1 = i + 1
            parts = tok.split(",")
            for j, st in enumerate(parts):
                if st in ("-", "~", ""):
                    continue
                if i == 0 and j == 0:
                    vel = 0.98                       # Sam: clearest anchor
                elif j > 0:
                    vel = 0.66                       # Sub-bol inside a matra (e.g., Dha,Ge / Te,Te,Ke,Te)
                elif m1 in khalis:
                    vel = 0.78                       # Khali: crisp, airy lift
                elif m1 in vstarts:
                    vel = 0.86                       # Taali vibhag start: warm rhythmic gravity
                else:
                    vel = 0.76                       # Regular matra
                out.append(((a * tl["matras"] + i + j / len(parts)) * matra, st, vel))
    return out


def length_s(lehra: dict, mpm: float, avartans: int = 1) -> float:
    return TAALS[lehra["taal"]]["matras"] * len(lehra["avartans"]) * max(1, avartans) * 60.0 / float(mpm)


# ── sound ──
def _models():
    import instrument_engine as ie
    return ie.PhysicalModels(seed=7), ie


def note_hz(swar: str, octv: int, sa: float, instrument: str) -> float:
    tuning = "equal" if instrument in _EQUAL else sur.load().get("tuning", "just")
    return sur.swar_hz(swar, sa, octv, tuning)


def render(lehra: dict, mpm: float = 120, avartans: int = 2, instrument: str = "harmonium", sa: float | None = None,
           tabla: bool = True, tanpura: bool = True, levels: tuple = (0.55, 0.92, 0.28), loop: bool = True,
           tanpura_cycle: float = 4.4, melody: bool = True) -> np.ndarray:
    """The lehra as mono float32 at 44.1 kHz. With loop=True the sound that rings past the end is laid over the
    start, so the file loops without a gap or click. Set melody=False for pure iTabla-style Tabla + Tanpura."""
    M, ie = _models()
    sa = sa or sur.sa_hz()
    total = length_s(lehra, mpm, avartans)
    n = int(round(total * SR))
    tail = int(SR * 3.0)
    mel, tab, tan = (np.zeros(n + tail, np.float32) for _ in range(3))
    if melody:
        for start, ln, sw, o in events(lehra, mpm, avartans):
            f = note_hz(sw, o, sa, instrument)
            dur = max(0.08, ln * 1.02)
            if instrument == "sarangi":
                y = M.sarangi(f, dur=dur + 0.15, velocity=0.8)
            elif instrument == "violin":                  # below G3 (196 Hz) a violin has no string: an octave up
                y = M.violin(f * (2 if f < 190 else 1), dur=dur + 0.15, velocity=0.8)
            elif instrument == "bansuri":
                y = M.bansuri(f * (2 if f < 220 else 1), dur=dur + 0.12, velocity=0.8)
            elif instrument == "sitar":
                y = M.sitar(f, dur=max(0.6, dur + 0.4), velocity=0.8)
            else:
                y = M.harmonium(f, dur=dur + 0.05, velocity=0.75)
            p = int(round(start * SR))
            e = min(len(mel), p + len(y))
            mel[p:e] += y[: e - p]
    if tabla:
        dayan = sur.dayan_hz(sa)
        choke = int(SR * 0.014)                      # real tabla: new stroke damps previous skin/bayan ring (clean khali)
        total_avartans = max(1, avartans) * max(1, len(lehra.get("avartans") or [1]))
        for start, st, vel in theka_events_rich(lehra["taal"], mpm, total_avartans):
            y = M.tabla(st, dayan, vel)
            p = int(round(start * SR))
            if 0 < p < len(tab):
                c_end = min(len(tab), p + choke)
                tab[p:c_end] *= np.linspace(1.0, 0.0, c_end - p, dtype=np.float32)
                tab[c_end:] = 0.0
            e = min(len(tab), p + len(y))
            tab[p:e] += y[: e - p]
    if tanpura:
        first = RAAGS.get(lehra["raag"], {}).get("first", "Pa")
        strings = sur.tanpura_strings(sa, first, sur.load().get("tuning", "just"))
        gap = tanpura_cycle / 4.0                    # its own clock, not the matras (as iTabla's tanpura)
        t, k = 0.0, 0
        while t < total:
            y = M.tanpura_string(strings[k % 4], dur=min(2.4, tanpura_cycle * 0.75), velocity=0.7)
            p = int(round(t * SR))
            e = min(len(tan), p + len(y))
            tan[p:e] += y[: e - p]
            t += gap
            k += 1
    out = np.zeros(n + tail, np.float32)
    for buf, lv in zip((mel, tab, tan), levels):
        pk = float(np.max(np.abs(buf))) or 1.0
        out += buf / pk * lv
    if loop:
        body = out[:n].copy()
        body[: tail] += out[n:n + tail][: min(tail, n)]
        out = body
    else:
        out = out[: n + int(SR * 1.5)]
    pk = float(np.max(np.abs(out))) or 1.0
    return (out / pk * 0.89).astype(np.float32)


def render_taal(taal: str, mpm: float | None = None, avartans: int = 2, sa: float | None = None,
                tanpura: bool = True, raag: str = "Yaman", loop: bool = True) -> np.ndarray:
    """Render any taal's authentic theka (+ optional tanpura) standalone — ready out of the box."""
    tl = TAALS[taal]
    bpm = float(mpm if mpm is not None else tl.get("mpm", 120))
    row = [[["~"] for _ in range(sz)] for sz in tl["vibhag"]]
    dummy = {"name": tl["pa"], "raag": raag, "taal": taal, "avartans": [row]}
    return render(dummy, mpm=bpm, avartans=avartans, sa=sa, tabla=True, tanpura=tanpura,
                  levels=(0.0, 0.94, 0.26 if tanpura else 0.0), loop=loop, melody=False)


def save_wav(y: np.ndarray, path: str) -> str:
    import soundfile as sf
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, y, SR, subtype="PCM_16")
    return path


# ── library ──
def library() -> list:
    """[{file, name, raag, taal, by, mine}] — the Studio's lehras, then yours."""
    out = []
    for d, mine in ((HERE, False), (USER_DIR, True)):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.lehra")):
            try:
                lh = parse(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            out.append({"file": str(p), "name": lh["name"], "raag": lh["raag"], "taal": lh["taal"], "by": lh["by"],
                        "mine": mine})
    return out


def load(path: str) -> dict:
    return parse(Path(path).read_text(encoding="utf-8"))


def save_mine(lehra: dict, name: str | None = None) -> str:
    """Your own lehra in ~/.amrit_virasat/lehras/ (never inside the Studio folder)."""
    errs = check(lehra)
    if errs:
        raise ValueError("\n".join(errs))
    USER_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w\-]+", "_", (name or lehra["name"]))[:60] or "lehra"
    p = USER_DIR / f"{safe}.lehra"
    p.write_text(to_text(lehra), encoding="utf-8")
    return str(p)
