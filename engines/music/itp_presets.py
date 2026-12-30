# -*- coding: utf-8 -*-
"""
itp_presets.py — Clean-room reader for user-exported iTablaPro `.itp` preset files (2026-12-02).
Reads Apple NSKeyedArchiver binary plists (settings ONLY — zero audio) so the user can load
their own personal Raag/Taal/Dual-Tanpura/SwarMandal presets directly into Amrit Virasat.
"""
from __future__ import annotations

import plistlib
import re
from pathlib import Path

# Map iTablaPro note token strings → (sur.py swar name, octave offset)
_TOKEN_MAP = {
    "kharaj":     ("Sa", -1),
    "sa":         ("Sa", 0),
    "re-komal":   ("re", 0),
    "re komal":   ("re", 0),
    "re":         ("Re", 0),
    "ga-komal":   ("ga", 0),
    "ga komal":   ("ga", 0),
    "ga":         ("Ga", 0),
    "ma":         ("Ma", 0),
    "ma-teevra":  ("ma", 0),
    "ma teevra":  ("ma", 0),
    "ma-tivra":   ("ma", 0),
    "pa":         ("Pa", 0),
    "dha-komal":  ("dha", 0),
    "dha komal":  ("dha", 0),
    "dha":        ("Dha", 0),
    "ni-komal":   ("ni", 0),
    "ni komal":   ("ni", 0),
    "ni":         ("Ni", 0),
}


def parse_itp_note(token: str) -> tuple[str, int] | None:
    """Convert an iTablaPro note label (e.g. 'Re Higher', 'Ma-Teevra', 'Ni Lower', 'Kharaj')
    into (sur.py swar name, octave offset)."""
    s = (token or "").strip().lower()
    if not s or s == "$null":
        return None
    oct_delta = 0
    if "higher" in s or "taar" in s or "upper" in s:
        oct_delta = +1
        s = re.sub(r"\b(higher|taar|upper)\b", "", s).strip()
    elif "lower" in s or "mandra" in s:
        oct_delta = -1
        s = re.sub(r"\b(lower|mandra)\b", "", s).strip()
    s = re.sub(r"\s+", " ", s).strip()
    if s in _TOKEN_MAP:
        sw, base_oct = _TOKEN_MAP[s]
        return sw, base_oct + oct_delta
    return None


def parse_pitch_name(pitch_name: str) -> tuple[str, int]:
    """'C#3' → ('C#', 3), 'G#3' → ('G#', 3)."""
    m = re.match(r"^([A-G])(#|b)?(\d)$", (pitch_name or "").strip())
    if not m:
        return "C#", 3
    note = m.group(1) + (m.group(2) or "")
    # Convert flat to sharp if needed
    flats = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#"}
    note = flats.get(note, note)
    return note, int(m.group(3))


def _resolve(objs: list, x, depth: int = 0):
    if depth > 14:
        return None
    if isinstance(x, plistlib.UID):
        return _resolve(objs, objs[x.data], depth + 1)
    if isinstance(x, dict):
        if "NS.keys" in x and "NS.objects" in x:
            return {_resolve(objs, k, depth + 1): _resolve(objs, v, depth + 1)
                    for k, v in zip(x["NS.keys"], x["NS.objects"])}
        if "NS.objects" in x:
            return [_resolve(objs, v, depth + 1) for v in x["NS.objects"]]
        if "NS.string" in x:
            return x["NS.string"]
        return {k: _resolve(objs, v, depth + 1) for k, v in x.items() if k != "$class"}
    if isinstance(x, list):
        return [_resolve(objs, v, depth + 1) for v in x]
    return x


def load_itp(path: str | Path) -> list[dict]:
    """Parse a `.itp` preset archive into a clean sorted list (Favorites first, then A–Z)."""
    p = Path(path).expanduser()
    with open(p, "rb") as f:
        raw = plistlib.load(f)
    objs = raw.get("$objects", [])
    top = _resolve(objs, raw.get("$top", {}))
    plist_dict = (top or {}).get("PresetList", {})
    if not isinstance(plist_dict, dict):
        return []

    out = []
    for name, d in plist_dict.items():
        if not isinstance(d, dict):
            continue
        note, octv = parse_pitch_name(str(d.get("PitchName", "C#3")))
        sm_raw = d.get("SwarMandalNotes") or []
        sm_notes = []
        for tok in sm_raw:
            parsed = parse_itp_note(str(tok))
            if parsed:
                sm_notes.append(parsed)
        t1_first = str(d.get("Tanpura1FirstString") or "Pa")
        t2_first = str(d.get("Tanpura2FirstString") or "Pa")
        if t1_first == "$null":
            t1_first = "Pa"
        if t2_first == "$null":
            t2_first = "Pa"
        out.append({
            "name": str(d.get("PresetName") or name),
            "favorite": bool(d.get("IsFavorite", False)),
            "note": note,
            "octave": octv,
            "cents": float(d.get("FineTuneCents", 0) or 0),
            "taal": str(d.get("TaalName") or "Teentaal"),
            "mpm": int(round(float(d.get("Tempo", 125) or 125))),
            "tabla_on": bool(d.get("TablaOn", False)),
            "tabla_vol": float(d.get("TablaGain", 1.0) or 0.8),
            "tanpura_on": bool(d.get("Tanpura1On", True) or d.get("Tanpura2On", False)),
            "tanpura_first": t1_first,
            "tanpura_pan": float(d.get("Tanpura1Pan", -0.70)),
            "tanpura_vol": float(d.get("Tanpura1Gain", 0.30)),
            "tanpura2_on": bool(d.get("Tanpura2On", True)),
            "tanpura2_first": t2_first,
            "tanpura2_pan": float(d.get("Tanpura2Pan", 0.70)),
            "tanpura2_vol": float(d.get("Tanpura2Gain", 0.30)),
            "swar_mandal": bool(d.get("SwarMandalOn", False)),
            "swar_mandal_vol": float(d.get("SwarMandalGain", 0.25)),
            "swar_mandal_loop_after": max(10.0, min(3600.0, float(d.get("SwarMandalLoopDuration", 60) or 60))),
            "swar_mandal_notes": sm_notes,
        })

    out.sort(key=lambda x: (not x["favorite"], x["name"].lower()))
    return out
