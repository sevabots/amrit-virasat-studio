# -*- coding: utf-8 -*-
"""
raag_library.py — 🪕 ਰਾਗ-ਵਾਰ ਕੀਰਤਨ ਲਾਇਬ੍ਰੇਰੀ · your keertan recordings by raag (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Idea from Gur Shabad Keertan / GSRiyaz (recordings arranged by raag). What this is — and is not:

  ✔ YOUR OWN recordings, arranged under the 31 raags of Sri Guru Granth Sahib Ji (in the Granth's
    order, with each raag's Ang range), with the shabad's first line, Ang, ragi, taal and your notes
  ✔ type the Ang → the raag is chosen for you (Ang 14–1353 fall inside one raag's section)
  ✔ 🔍 a raag *guess* from the Studio's raag engine — only a hint, never filled in by itself
  ✘ no recordings, notations or Gurbani text are shipped: nothing here is copied from any app or site

The files themselves are not copied or moved — the library only remembers where they are
(a moved/deleted file shows as missing). Removing an entry never deletes the recording.

Swar details (aroh/avroh/vadi/time) are shown only where the Studio's raag engine already has a
model, and are marked as the common Hindustani form — the Gurmat form can differ; write your own
tradition's form in the raag's notes and that is what is shown first.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

import amrit_paths

LIB_DIR = amrit_paths.ROOT / "media_library" / "_raag_library"

# (key, ਗੁਰਮੁਖੀ, roman, Ang from, Ang to) — 1430-Ang saroop, in the Granth's order.
SGGS_RAAGS = [
    ("sri", "ਸਿਰੀਰਾਗੁ", "Sri Raag", 14, 93), ("majh", "ਮਾਝ", "Majh", 94, 150),
    ("gauri", "ਗਉੜੀ", "Gauri", 151, 346), ("asa", "ਆਸਾ", "Asa", 347, 488),
    ("gujri", "ਗੂਜਰੀ", "Gujri", 489, 526), ("devgandhari", "ਦੇਵਗੰਧਾਰੀ", "Devgandhari", 527, 536),
    ("bihagra", "ਬਿਹਾਗੜਾ", "Bihagra", 537, 556), ("vadhans", "ਵਡਹੰਸੁ", "Vadhans", 557, 594),
    ("sorath", "ਸੋਰਠਿ", "Sorath", 595, 659), ("dhanasri", "ਧਨਾਸਰੀ", "Dhanasri", 660, 695),
    ("jaitsri", "ਜੈਤਸਰੀ", "Jaitsri", 696, 710), ("todi", "ਟੋਡੀ", "Todi", 711, 718),
    ("bairari", "ਬੈਰਾੜੀ", "Bairari", 719, 720), ("tilang", "ਤਿਲੰਗ", "Tilang", 721, 727),
    ("suhi", "ਸੂਹੀ", "Suhi", 728, 794), ("bilawal", "ਬਿਲਾਵਲੁ", "Bilawal", 795, 858),
    ("gond", "ਗੋਂਡ", "Gond", 859, 875), ("ramkali", "ਰਾਮਕਲੀ", "Ramkali", 876, 974),
    ("nat_narayan", "ਨਟ ਨਾਰਾਇਨ", "Nat Narayan", 975, 983), ("mali_gaura", "ਮਾਲੀ ਗਉੜਾ", "Mali Gaura", 984, 988),
    ("maru", "ਮਾਰੂ", "Maru", 989, 1106), ("tukhari", "ਤੁਖਾਰੀ", "Tukhari", 1107, 1117),
    ("kedara", "ਕੇਦਾਰਾ", "Kedara", 1118, 1124), ("bhairo", "ਭੈਰਉ", "Bhairo", 1125, 1167),
    ("basant", "ਬਸੰਤੁ", "Basant", 1168, 1196), ("sarang", "ਸਾਰੰਗ", "Sarang", 1197, 1253),
    ("malar", "ਮਲਾਰ", "Malar", 1254, 1293), ("kanra", "ਕਾਨੜਾ", "Kanra", 1294, 1318),
    ("kalyan", "ਕਲਿਆਨ", "Kalyan", 1319, 1326), ("prabhati", "ਪ੍ਰਭਾਤੀ", "Prabhati", 1327, 1351),
    ("jaijavanti", "ਜੈਜਾਵੰਤੀ", "Jaijavanti", 1352, 1353),
]
RAAG = {k: {"key": k, "pa": pa, "en": en, "ang0": a, "ang1": b, "n": i + 1}
        for i, (k, pa, en, a, b) in enumerate(SGGS_RAAGS)}
# the Studio's raag engine (15 Hindustani models) ↔ SGGS raags it can speak about
ENGINE_TO_SGGS = {"Kalyan": "kalyan", "Bilawal": "bilawal", "Bhairav": "bhairo", "Todi": "todi"}
SGGS_TO_ENGINE = {v: k for k, v in ENGINE_TO_SGGS.items()}
FIELDS = ("title", "raag", "ang", "singer", "taal", "notes")


def ang_raag(ang):
    """Ang → raag key, or None (1–13 Japji / So Dar / Sohila and 1354–1430 are outside the raag sections)."""
    try:
        a = int(ang)
    except (TypeError, ValueError):
        return None
    for k, _, _, lo, hi in SGGS_RAAGS:
        if lo <= a <= hi:
            return k
    return None


def raag_label(key):
    r = RAAG.get(key)
    return f"{r['pa']} · {r['en']}" if r else "ਰਾਗ ਨਹੀਂ ਚੁਣਿਆ"


def raag_info(key, lib=None):
    """What we can honestly say about a raag: Ang range, your own notes, and the engine's model if it has one."""
    r = RAAG.get(key)
    if not r:
        return None
    out = dict(r)
    out["notes"] = (lib or load()).get("raag_notes", {}).get(key, "")
    out["model"] = None
    name = SGGS_TO_ENGINE.get(key)
    if name:
        try:
            import raag_engine as re_
            m = re_.RAAG_MODELS[name]
            sw = lambda seq: " ".join(re_.SWAR_SHORT[x % 12] for x in seq)
            out["model"] = {"name": name, "aroh": sw(m["aroh"]), "avroh": sw(m["avroh"]),
                            "vadi": re_.SWAR_SHORT[m["vadi"]], "samvadi": re_.SWAR_SHORT[m["samvadi"]],
                            "time": m.get("time", ""), "mood": m.get("mood", "")}
        except Exception:
            pass
    return out


# ═════════════════════════════════════════════════════════════════════════
#  ਸੰਭਾਲ
# ═════════════════════════════════════════════════════════════════════════
def _file():
    return LIB_DIR / "library.json"


def load():
    try:
        d = json.loads(_file().read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d.setdefault("entries", [])
    d.setdefault("raag_notes", {})
    return d


def save(lib):
    LIB_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _file().with_suffix(".tmp")
    tmp.write_text(json.dumps(lib, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, _file())
    return lib


def add(paths, raag="", lib=None, probe=True):
    """Add recordings (files or folders). Already-listed files are skipped. Returns the new entries."""
    import batch_rescue as br
    lib = lib or load()
    have = {os.path.abspath(e["file"]) for e in lib["entries"]}
    new = []
    for f in br.expand(paths):
        ab = os.path.abspath(f)
        if ab in have:
            continue
        dur = 0.0
        if probe:
            try:
                import media_lab as ml
                dur = float(ml.probe(ab).get("duration") or 0.0)
            except Exception:
                dur = 0.0
        e = {"id": uuid.uuid4().hex[:10], "file": ab, "title": Path(f).stem.replace("_", " ").strip(),
             "raag": raag if raag in RAAG else "", "ang": None, "singer": "", "taal": "", "notes": "",
             "duration": round(dur, 1), "added": time.strftime("%Y-%m-%d %H:%M"), "guess": None}
        lib["entries"].append(e)
        have.add(ab)
        new.append(e)
    save(lib)
    return new


def get(lib, eid):
    return next((e for e in lib["entries"] if e["id"] == eid), None)


def update(eid, lib=None, **fields):
    """Change title / raag / ang / singer / taal / notes. Setting an Ang inside a raag's section also sets
    the raag when none was chosen yet."""
    lib = lib or load()
    e = get(lib, eid)
    if e is None:
        raise KeyError(eid)
    for k, v in fields.items():
        if k not in FIELDS:
            continue
        if k == "ang":
            try:
                v = int(v) if v not in (None, "", 0) else None
            except (TypeError, ValueError):
                v = None
            if v is not None and not 1 <= v <= 1430:
                raise ValueError("ਅੰਗ 1 ਤੋਂ 1430 ਤੱਕ ਹੁੰਦਾ ਹੈ")
        if k == "raag" and v and v not in RAAG:
            raise ValueError(f"ਅਣਜਾਣ ਰਾਗ: {v}")
        e[k] = v
    if "ang" in fields and e["ang"] and not e.get("raag") and "raag" not in fields:
        e["raag"] = ang_raag(e["ang"]) or ""
    save(lib)
    return e


def remove(eid, lib=None):
    """Take the entry out of the list. The recording itself is NOT deleted."""
    lib = lib or load()
    n = len(lib["entries"])
    lib["entries"] = [e for e in lib["entries"] if e["id"] != eid]
    save(lib)
    return len(lib["entries"]) < n


def set_raag_notes(key, text, lib=None):
    lib = lib or load()
    if key not in RAAG:
        raise ValueError(key)
    if text.strip():
        lib["raag_notes"][key] = text.strip()
    else:
        lib["raag_notes"].pop(key, None)
    save(lib)
    return lib


def counts(lib=None):
    """{raag key or '': how many recordings}"""
    c = {}
    for e in (lib or load())["entries"]:
        c[e.get("raag") or ""] = c.get(e.get("raag") or "", 0) + 1
    return c


def entries(lib=None, raag=None, text=""):
    """Recordings of one raag (None = all, '' = no raag yet), filtered by words in title/singer/notes/Ang."""
    q = [w for w in str(text or "").lower().split() if w]
    out = []
    for e in (lib or load())["entries"]:
        if raag is not None and (e.get("raag") or "") != raag:
            continue
        hay = " ".join(str(e.get(k) or "") for k in ("title", "singer", "taal", "notes", "ang")).lower()
        hay += " " + raag_label(e.get("raag")).lower()
        if all(w in hay for w in q):
            out.append(e)
    out.sort(key=lambda e: (RAAG.get(e.get("raag"), {"n": 99})["n"], e.get("ang") or 9999, e["title"].lower()))
    return out


def missing(e):
    return not os.path.exists(e["file"])


# ═════════════════════════════════════════════════════════════════════════
#  🔍 ਰਾਗ ਦਾ ਅੰਦਾਜ਼ਾ (ਸਿਰਫ਼ ਸੰਕੇਤ)
# ═════════════════════════════════════════════════════════════════════════
def guess(eid, lib=None, seconds=90, progress=None):
    """The raag engine's guess for a recording. It knows 15 Hindustani raags, of which 4 are SGGS raags,
    so this is a hint to check by ear — the entry's raag is never changed here."""
    import numpy as np
    import subprocess
    import raag_engine as re_
    lib = lib or load()
    e = get(lib, eid)
    if e is None:
        raise KeyError(eid)
    if progress:
        progress(10, "🔍 ਸੁਣ ਰਿਹਾ ਹਾਂ…")
    sr = 22050
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", e["file"], "-vn", "-ac", "1", "-ar", str(sr), "-t",
                        str(seconds), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError("ਫਾਈਲ ਪੜ੍ਹੀ ਨਹੀਂ ਗਈ")
    y = np.frombuffer(r.stdout, np.float32)
    res = re_.identify(y, sr)
    top = [{"engine": t["raag"], "score": round(float(t["score"]), 3), "sggs": ENGINE_TO_SGGS.get(t["raag"])}
           for t in res.get("top3", [])]
    g = {"top": top, "certain": bool(res.get("certain")), "sa_hz": res.get("sa_hz"), "note": res.get("note", ""),
         "when": time.strftime("%Y-%m-%d %H:%M")}
    e["guess"] = g
    save(lib)
    if progress:
        progress(100, guess_text(g))
    return g


def guess_text(g):
    if not g or not g.get("top"):
        return "🔍 ਅੰਦਾਜ਼ਾ ਨਹੀਂ ਲੱਗਾ — ਸਾਫ਼ ਗਾਇਕੀ ਵਾਲਾ ਹਿੱਸਾ ਚਾਹੀਦਾ ਹੈ"
    parts = []
    for t in g["top"]:
        s = f"{t['engine']} {t['score'] * 100:.0f}%"
        s += f" → {RAAG[t['sggs']]['pa']}" if t.get("sggs") else " (ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਦੇ 31 ਰਾਗਾਂ ਵਿੱਚ ਨਹੀਂ)"
        parts.append(s)
    return ("🔍 ਅੰਦਾਜ਼ਾ" + ("" if g.get("certain") else " (ਪੱਕਾ ਨਹੀਂ)") + ": " + " · ".join(parts) +
            " — ਇਹ ਸਿਰਫ਼ ਸੰਕੇਤ ਹੈ, ਕੰਨ ਨਾਲ ਪਰਖੋ; engine 15 ਹਿੰਦੁਸਤਾਨੀ ਰਾਗ ਹੀ ਜਾਣਦਾ ਹੈ")
