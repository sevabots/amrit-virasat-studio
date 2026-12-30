# -*- coding: utf-8 -*-
"""
riyaz_conductor.py — AI ਰਿਆਜ਼ ਕੰਡਕਟਰ · Natural-Language Live Riyaz & Studio Conductor (2026-12-02)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Lets ANY AI (Gemini, Hermes, Claude, local LLM, Studio Brain) or user control live Indian classical
accompaniment in natural Punjabi (Gurmukhi or Romanized), Hindi, or English — all locked to the
Studio's single shared Sa (`sur.py`):

  • "kirpa taanpura shuru karo, riyaaz karna"  → starts seamless 4-string Jawari tanpura on current Sa
  • "2nd kaley te" / "ਦੂਜੇ ਕਾਲੇ ਤੇ" / "D#"     → shifts Sa to D#3 (Kali 2) & retunes active instruments
  • "ucha karo" / "ਉੱਚਾ" / "neeva" / "ਨੀਵਾਂ"   → shifts Sa ±1 semitone (or ±10¢ if "thora / fine")
  • "tin taal" / "ਤਿੰਨ ਤਾਲ"                    → starts Teentaal tabla + tanpura on the EXACT SAME Sa
  • "dadra wilambit" / "ਦਾਦਰਾ ਵਿਲੰਬਿਤ"         → switches to Dadra at Vilambit laya (56 mpm), same Sa
  • "drut" / "ਦ੍ਰੁਤ" / "tez" / "2x"            → switches tempo to Drut (~220 mpm) / speeds up
  • "start lehra" / "ਲਹਿਰਾ ਸ਼ੁਰੂ ਕਰੋ"          → starts matching Lehra (raag + taal + instrument), same Sa
  • "band karo" / "stop" / "ਰੁਕੋ"              → cleanly stops live playback

Interfaces:
  1. Python API:  RiyazConductor().execute("2nd kaley te tin taal shuru karo")
  2. AI Tool API: TOOL_SCHEMA + execute_structured(**kwargs) for Gemini / Claude / Hermes
  3. CLI / REPL:  python riyaz_conductor.py --interactive
  4. Local HTTP:  python riyaz_conductor.py --daemon  (127.0.0.1:8765 POST /command)
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import threading
import time
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
for _p in (str(_ROOT), str(_HERE), str(_HERE.parent / "media"), str(_HERE.parent / "analysis")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sur as _sur  # noqa: E402
import lehra as _lehra  # noqa: E402
import instrument_engine as _ie  # noqa: E402

try:
    import sounddevice as _sd
    SD_OK = True
except Exception:
    _sd = None
    SD_OK = False

SR = _ie.SR  # 44100 Hz

# ═════════════════════════════════════════════════════════════════════════
#  INDIAN HARMONIUM KEY (KALI / SAFED) & NOTE MAPS
# ═════════════════════════════════════════════════════════════════════════
# Standard North Indian harmonium naming:
#   Safed 1..7 = C, D, E, F, G, A, B
#   Kali  1..5 = C#, D#, F#, G#, A#
KALI_TO_NOTE = {1: "C#", 2: "D#", 3: "F#", 4: "G#", 5: "A#"}
SAFED_TO_NOTE = {1: "C", 2: "D", 3: "E", 4: "F", 5: "G", 6: "A", 7: "B"}
NOTE_TO_INDIAN = {
    "C":  "ਪਹਿਲਾ ਸਫ਼ੇਦ (Safed 1)",
    "C#": "ਪਹਿਲਾ ਕਾਲਾ (Kali 1)",
    "D":  "ਦੂਜਾ ਸਫ਼ੇਦ (Safed 2)",
    "D#": "ਦੂਜਾ ਕਾਲਾ (Kali 2)",
    "E":  "ਤੀਜਾ ਸਫ਼ੇਦ (Safed 3)",
    "F":  "ਚੌਥਾ ਸਫ਼ੇਦ (Safed 4)",
    "F#": "ਤੀਜਾ ਕਾਲਾ (Kali 3)",
    "G":  "ਪੰਜਵਾਂ ਸਫ਼ੇਦ (Safed 5)",
    "G#": "ਚੌਥਾ ਕਾਲਾ (Kali 4)",
    "A":  "ਛੇਵਾਂ ਸਫ਼ੇਦ (Safed 6)",
    "A#": "ਪੰਜਵਾਂ ਕਾਲਾ (Kali 5)",
    "B":  "ਸੱਤਵਾਂ ਸਫ਼ੇਦ (Safed 7)",
}

# Ordinal words in English, Roman Punjabi/Hindi, and Gurmukhi
_NUM_WORDS = {
    "1": 1, "1st": 1, "first": 1, "ek": 1, "ik": 1, "ikk": 1, "pehla": 1, "pehle": 1, "pehley": 1,
    "ਇੱਕ": 1, "ਪਹਿਲਾ": 1, "ਪਹਿਲੇ": 1, "੧": 1,
    "2": 2, "2nd": 2, "second": 2, "do": 2, "dooja": 2, "duja": 2, "duje": 2, "dujey": 2,
    "doosra": 2, "doosre": 2, "dusra": 2, "dusre": 2,
    "ਦੋ": 2, "ਦੂਜਾ": 2, "ਦੂਜੇ": 2, "੨": 2,
    "3": 3, "3rd": 3, "third": 3, "teen": 3, "tin": 3, "teeja": 3, "tija": 3, "teeje": 3,
    "teesra": 3, "teesre": 3,
    "ਤਿੰਨ": 3, "ਤੀਜਾ": 3, "ਤੀਜੇ": 3, "੩": 3,
    "4": 4, "4th": 4, "fourth": 4, "char": 4, "chaar": 4, "chautha": 4, "chauthe": 4, "chauthey": 4,
    "ਚਾਰ": 4, "ਚੌਥਾ": 4, "ਚੌਥੇ": 4, "੪": 4,
    "5": 5, "5th": 5, "fifth": 5, "panj": 5, "paanch": 5, "panch": 5, "panjva": 5, "panjve": 5,
    "panjwa": 5, "panjwe": 5, "panchva": 5,
    "ਪੰਜ": 5, "ਪੰਜਵਾਂ": 5, "ਪੰਜਵੇਂ": 5, "੫": 5,
    "6": 6, "6th": 6, "sixth": 6, "che": 6, "chhe": 6, "cheva": 6, "chheva": 6, "chheve": 6,
    "ਛੇ": 6, "ਛੇਵਾਂ": 6, "ਛੇਵੇਂ": 6, "੬": 6,
    "7": 7, "7th": 7, "seventh": 7, "sat": 7, "satt": 7, "saat": 7, "satva": 7, "satve": 7,
    "ਸੱਤ": 7, "ਸੱਤਵਾਂ": 7, "ਸੱਤਵੇਂ": 7, "੭": 7,
}

# Taal aliases (English, Roman Punjabi/Hindi, Gurmukhi) → canonical lehra.TAALS key
TAAL_ALIASES = {
    "teentaal": "Teentaal", "teen taal": "Teentaal", "tin taal": "Teentaal", "tintaal": "Teentaal",
    "tritaal": "Teentaal", "ਤਿੰਨ ਤਾਲ": "Teentaal", "ਤੀਨਤਾਲ": "Teentaal", "ਤੀਨ ਤਾਲ": "Teentaal",
    "dadra": "Dadra", "daadra": "Dadra", "ਦਾਦਰਾ": "Dadra",
    "keharwa": "Keharwa", "kaharwa": "Keharwa", "kaherva": "Keharwa", "ਕਹਿਰਵਾ": "Keharwa", "ਕਹਰਵਾ": "Keharwa",
    "rupak": "Rupak", "roopak": "Rupak", "ਰੂਪਕ": "Rupak",
    "jhaptaal": "Jhaptaal", "jhap taal": "Jhaptaal", "ਝਪਤਾਲ": "Jhaptaal", "ਝਪ ਤਾਲ": "Jhaptaal",
    "ektaal": "Ektaal", "ek taal": "Ektaal", "iktaal": "Ektaal", "ਏਕਤਾਲ": "Ektaal", "ਏਕ ਤਾਲ": "Ektaal",
    "deepchandi": "Deepchandi", "dipchandi": "Deepchandi", "ਦੀਪਚੰਦੀ": "Deepchandi",
    "chautaal": "Chautaal", "chau taal": "Chautaal", "chartaal": "Chautaal", "ਚੌਤਾਲ": "Chautaal",
    "dhamar": "Dhamar", "dhamaar": "Dhamar", "ਧਮਾਰ": "Dhamar",
    "punjabi": "Punjabi", "addha": "Punjabi", "ਅੱਧਾ": "Punjabi", "ਪੰਜਾਬੀ ਤਾਲ": "Punjabi",
    "tilwada": "Tilwada", "ਤਿਲਵਾੜਾ": "Tilwada",
    "bhajani": "Bhajani", "ਭਜਨੀ": "Bhajani",
    "sultaal": "Sultaal", "sooltaal": "Sultaal", "ਸੂਲਤਾਲ": "Sultaal",
    "tivra": "Tivra", "ਤੇਵੜਾ": "Tivra", "ਤੀਵ੍ਰਾ": "Tivra",
    "matta": "Matta", "mattaal": "Matta", "ਮੱਤਤਾਲ": "Matta",
    "tisra": "Tisra", "ਤਿਸਰਾ": "Tisra",
    "ardhajhaptaal": "ArdhaJhaptaal", "ardha jhaptaal": "ArdhaJhaptaal",
}

RAAG_ALIASES = {
    "yaman": "Yaman", "kalyan": "Yaman", "ਯਮਨ": "Yaman", "ਕਲਿਆਣ": "Yaman",
    "bhairav": "Bhairav", "ਭੈਰਵ": "Bhairav",
    "bhairavi": "Bhairavi", "ਭੈਰਵੀ": "Bhairavi",
    "bhimpalasi": "Bhimpalasi", "bhimplasi": "Bhimpalasi", "ਭੀਮਪਲਾਸੀ": "Bhimpalasi",
    "malkauns": "Malkauns", "malkosh": "Malkauns", "ਮਾਲਕੌਂਸ": "Malkauns",
    "kirwani": "Kirwani", "kirvani": "Kirwani", "ਕਿਰਵਾਨੀ": "Kirwani",
    "bageshri": "Bageshri", "bageshree": "Bageshri", "ਬਾਗੇਸ਼੍ਰੀ": "Bageshri",
    "bhupali": "Bhupali", "bhoopali": "Bhupali", "ਭੂਪਾਲੀ": "Bhupali",
    "kafi": "Kafi", "kaafi": "Kafi", "ਕਾਫ਼ੀ": "Kafi",
    "des": "Des", "desh": "Des", "ਦੇਸ": "Des", "ਦੇਸ਼": "Des",
    "pahadi": "Pahadi", "ਪਹਾੜੀ": "Pahadi",
    "hamsadhwani": "Hamsadhwani", "hansdhwani": "Hamsadhwani", "ਹੰਸਧ੍ਵਨੀ": "Hamsadhwani",
    "darbari": "Darbari", "ਦਰਬਾਰੀ": "Darbari",
    "todi": "Todi", "ਟੋਡੀ": "Todi",
    "marwa": "Marwa", "ਮਾਰਵਾ": "Marwa",
}

INST_ALIASES = {
    "harmonium": "harmonium", "harmoniam": "harmonium", "baja": "harmonium", "vaja": "harmonium",
    "ਹਾਰਮੋਨੀਅਮ": "harmonium", "ਵਾਜਾ": "harmonium",
    "sarangi": "sarangi", "ਸਾਰੰਗੀ": "sarangi",
    "violin": "violin", "ਵਾਇਲਿਨ": "violin", "ਵਾਇਲਨ": "violin",
    "bansuri": "bansuri", "flute": "bansuri", "ਬਾਂਸੁਰੀ": "bansuri", "ਬੰਸਰੀ": "bansuri",
    "sitar": "sitar", "ਸਿਤਾਰ": "sitar",
}

LAYA_MPM = {
    "ati_vilambit": 34,
    "vilambit": 56,
    "madhya": 120,
    "drut": 220,
    "ati_drut": 320,
}

# OpenAI / Gemini / Hermes compatible function-calling tool schema
TOOL_SCHEMA = {
    "name": "riyaz_control",
    "description": (
        "Control Amrit Virasat's live Indian classical Riyaz studio (Tanpura, Tabla Taal, Lehra, "
        "Sa/scale in Kali/Safed or note+cents, Laya Vilambit/Madhya/Drut, Raag, Instrument). "
        "Pass either a natural Punjabi/Hindi/English `command` string OR structured fields."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Natural language command, e.g. '2nd kaley te dadra wilambit shuru karo'"},
            "action": {"type": "string", "enum": ["play", "stop", "status", "update"]},
            "mode": {"type": "string", "enum": ["tanpura", "taal", "lehra"]},
            "note": {"type": "string", "description": "Western note C..B (e.g. C#, D#)"},
            "octave": {"type": "integer", "description": "Octave 2..4 (3=male, 4=female)"},
            "cents": {"type": "number", "description": "Fine tuning cents -50..+50"},
            "shift_semitones": {"type": "integer", "description": "Relative pitch shift (+1 ucha, -1 neeva)"},
            "taal": {"type": "string", "description": "Taal name (Teentaal, Dadra, Keharwa, Rupak, Jhaptaal, Ektaal, Deepchandi, ...)"},
            "laya": {"type": "string", "enum": ["ati_vilambit", "vilambit", "madhya", "drut", "ati_drut"]},
            "mpm": {"type": "number", "description": "Explicit tempo in matras per minute (15..500)"},
            "raag": {"type": "string", "description": "Raag name (Yaman, Bhairav, Bhairavi, Malkauns, Kirwani, ...)"},
            "instrument": {"type": "string", "enum": ["harmonium", "sarangi", "violin", "bansuri", "sitar"]},
            "tanpura_first": {"type": "string", "enum": ["Pa", "Ma", "Ni"]},
        },
    },
}


def _state_file() -> Path:
    p = os.environ.get("AMRIT_RIYAZ_STATE")
    return Path(p) if p else Path.home() / ".amrit_virasat" / "riyaz_state.json"


def _shift_note_octave(note: str, octave: int, semitones: int) -> tuple[str, int]:
    idx = _sur.NOTE_NAMES.index(note) + 12 * octave + int(semitones)
    # Clamp safely to A2..E4 (Studio Sa range)
    lo_idx = _sur.NOTE_NAMES.index("A") + 12 * 2   # A2
    hi_idx = _sur.NOTE_NAMES.index("E") + 12 * 4   # E4
    idx = max(lo_idx, min(hi_idx, idx))
    return _sur.NOTE_NAMES[idx % 12], idx // 12


# ═════════════════════════════════════════════════════════════════════════
#  NATURAL-LANGUAGE PARSER (Punjabi / Gurmukhi / Roman / Hindi / English)
# ═════════════════════════════════════════════════════════════════════════
def parse_command(text: str, current_state: dict | None = None) -> dict:
    """
    Parse natural Punjabi/Hindi/English Riyaz instructions into a structured intent dict.
    Handles compound sentences like:
      - "kirpa taanpura shuru karo, riyaaz karna"
      - "2nd kaley te"
      - "thora ucha karo"
      - "tin taal"
      - "dadra wilambit"
      - "drut"
      - "yaman vich sarangi te lehra start karo"
    """
    raw = (text or "").strip()
    low = raw.lower()
    # Normalize punctuation to spaces while keeping # and + - for notes/cents
    clean = re.sub(r"[,?!।;]+", " ", low)
    tokens = clean.split()

    intent: dict = {"raw": raw}

    # 1. Stop / Pause / Status / Live Numeric Auto-Tuner
    if re.search(r"\b(tuner|auto\s*tune|autotune|sa\s*napo|sur\s*napo|listen\s*sa|measure\s*sa)\b|ਟਿਊਨਰ|ਸੁਰ\s*ਨਾਪੋ|ਸਾ\s*ਨਾਪੋ", clean):
        intent["action"] = "tuner"
        intent["auto_lock"] = not bool(re.search(r"\b(check\s*only|sirf\s*vekh|no\s*lock)\b|ਸਿਰਫ਼\s*ਵੇਖੋ", clean))
        return intent

    # Swar Mandal ON/OFF, direction, and `loop_after` interval (10 s .. 3600 s / 1 hour, like iTanpura!)
    has_sm = bool(re.search(r"\b(swar\s*mandal|swarmandal|svar\s*mandal|harp)\b|ਸਵਰ\s*ਮੰਡਲ|ਸ੍ਵਰ\s*ਮੰਡਲ", clean))
    m_loop = re.search(
        r"(?:loop\s*after|har|every)\s*(\d+(?:\.\d+)?)\s*(s|sec|seconds?|m|min|minutes?|h|hr|hour|hours?|ਸਕਿੰਟ|ਮਿੰਟ|ਘੰਟਾ)?"
        r"|(\d+(?:\.\d+)?)\s*(s|sec|seconds?|m|min|minutes?|h|hr|hour|hours?|ਸਕਿੰਟ|ਮਿੰਟ|ਘੰਟਾ)\s*(?:baad|after|ਬਾਅਦ)",
        clean,
    )
    if m_loop:
        val = float(m_loop.group(1) or m_loop.group(3))
        unit = (m_loop.group(2) or m_loop.group(4) or "s").lower()
        if unit.startswith(("h", "ਘ")):
            val *= 3600.0
        elif unit.startswith(("m", "ਮ")):
            val *= 60.0
        val = max(10.0, min(3600.0, val))
        intent["swar_mandal_loop_after"] = val
        intent["swar_mandal"] = True
    if has_sm:
        if re.search(r"\b(off|band|stop|hatao|remove)\b|ਬੰਦ|ਹਟਾਓ", clean):
            intent["swar_mandal"] = False
            intent["action"] = "update"
            return intent
        intent["swar_mandal"] = True
        if re.search(r"\b(up\s*down|aroh\s*avroh|dono|both)\b|ਦੋਵੇਂ", clean):
            intent["swar_mandal_dir"] = "up_down"
        elif re.search(r"\b(up|aroh|ascending)\b|ਆਰੋਹ|ਉੱਪਰ", clean):
            intent["swar_mandal_dir"] = "up"
        elif re.search(r"\b(down|avroh|descending)\b|ਅਵਰੋਹ|ਥੱਲੇ", clean):
            intent["swar_mandal_dir"] = "down"

    if re.search(r"\b(stop|band|ruk|ruko|chup|off|pause|khatam|quit)\b|ਬੰਦ|ਰੁਕੋ|ਚੁੱਪ", clean):
        intent["action"] = "stop"
        return intent
    if re.search(r"\b(status|haal|state|ki chal|which scale|kehra sur)\b|ਸਥਿਤੀ|ਹਾਲ|ਕਿਹੜਾ ਸੁਰ", clean):
        intent["action"] = "status"
        return intent

    # 2. Scale / Key detection: Kali (black) & Safed (white)
    # Match "<num> kali/kala/kaley/black" OR "kali/kala <num>"
    kali_pat = r"(?:kali|kaali|kala|kaala|kale|kaley|kaaley|black|ਕਾਲੀ|ਕਾਲਾ|ਕਾਲੇ)"
    safed_pat = r"(?:safed|safaid|chitta|chitte|chittey|white|ਸਫ਼ੇਦ|ਸਫੇਦ|ਚਿੱਟਾ|ਚਿੱਟੇ)"
    num_pat = "(" + "|".join(sorted((re.escape(k) for k in _NUM_WORDS), key=len, reverse=True)) + ")"

    m_k1 = re.search(rf"(?:^|\s){num_pat}\s+{kali_pat}(?:\s|$)", clean)
    m_k2 = re.search(rf"(?:^|\s){kali_pat}\s+{num_pat}(?:\s|$)", clean)
    m_s1 = re.search(rf"(?:^|\s){num_pat}\s+{safed_pat}(?:\s|$)", clean)
    m_s2 = re.search(rf"(?:^|\s){safed_pat}\s+{num_pat}(?:\s|$)", clean)

    if m_k1 or m_k2:
        n = _NUM_WORDS.get((m_k1 or m_k2).group(1), 1)
        if n in KALI_TO_NOTE:
            intent["note"] = KALI_TO_NOTE[n]
            intent["cents"] = 0.0
            # Keep current octave if in 3..4, else default to male vocal octave 3
            cur_oct = (current_state or {}).get("octave", 3)
            intent["octave"] = cur_oct if cur_oct in (2, 3, 4) else 3
    elif m_s1 or m_s2:
        n = _NUM_WORDS.get((m_s1 or m_s2).group(1), 1)
        if n in SAFED_TO_NOTE:
            intent["note"] = SAFED_TO_NOTE[n]
            intent["cents"] = 0.0
            cur_oct = (current_state or {}).get("octave", 3)
            intent["octave"] = cur_oct if cur_oct in (2, 3, 4) else 3

    # Explicit Western note like "C#3", "D#", "G#3 -12 cents", "scale F#"
    if "note" not in intent:
        m_w = re.search(r"(?:^|\s)([a-g])(#|b|sharp|flat)?([234])?(?:\s|$)", raw, re.IGNORECASE)
        # Avoid matching English article "a" or single letters inside unrelated words unless accompanied by scale/sa/octave/#
        if m_w:
            ltr = m_w.group(1).upper()
            acc = (m_w.group(2) or "").lower()
            oct_s = m_w.group(3)
            has_ctx = bool(acc or oct_s or re.search(r"\b(sa|scale|sur|key|note|pitch)\b|ਸਾ|ਸਕੇਲ", clean))
            if has_ctx:
                pc = _sur.NOTE_NAMES.index(ltr)
                if acc in ("#", "sharp"):
                    pc = (pc + 1) % 12
                elif acc in ("b", "flat"):
                    pc = (pc - 1) % 12
                intent["note"] = _sur.NOTE_NAMES[pc]
                if oct_s:
                    intent["octave"] = int(oct_s)
                intent["cents"] = 0.0

    # Explicit Hz (e.g. "138.5 hz") or cents (e.g. "-15 cents" / "+20 cent")
    m_hz = re.search(r"(\d+(?:\.\d+)?)\s*hz\b", clean)
    if m_hz:
        val = float(m_hz.group(1))
        if 410.0 <= val <= 460.0 and re.search(r"\ba4\b|tuning|ref", clean):
            intent["a4"] = val
        elif 90.0 <= val <= 450.0:
            intent["sa_hz"] = val

    m_cents = re.search(r"([+-]?\d+(?:\.\d+)?)\s*(?:cents?|¢|ਸੈਂਟ)", clean)
    if m_cents:
        intent["cents"] = float(m_cents.group(1))

    # Octave / Gender register hints
    if re.search(r"\b(female|lady|ladies|taar|high octave)\b|ਤਾਰ|ਔਰਤ", clean):
        intent["octave"] = 4
    elif re.search(r"\b(male|mandra|low octave)\b|ਮੰਦਰ|ਮਰਦ", clean):
        intent["octave"] = 3

    # 3. Relative Pitch Shift (Ucha / Neeva / Higher / Lower) — only if no absolute note was specified
    if "note" not in intent and "sa_hz" not in intent:
        is_fine = bool(re.search(r"\b(thora|thoda|barik|bareek|fine|slight|little|halka)\b|ਥੋੜ੍ਹਾ|ਬਾਰੀਕ", clean))
        if re.search(r"\b(ucha|uchha|uncha|up|higher|raise|vadha|vadhao|vadhayo|upper)\b|ਉੱਚਾ|ਵਧਾ", clean):
            if is_fine and re.search(r"\b(barik|bareek|fine|cents?)\b|ਬਾਰੀਕ", clean):
                intent["shift_cents"] = +10.0
            else:
                intent["shift_semitones"] = +1
        elif re.search(r"\b(neeva|niva|neecha|nicha|down|lower|ghata|ghatao|thalle|thalley)\b|ਨੀਵਾਂ|ਨੀਚਾ|ਥੱਲੇ|ਘਟਾ", clean):
            if is_fine and re.search(r"\b(barik|bareek|fine|cents?)\b|ਬਾਰੀਕ", clean):
                intent["shift_cents"] = -10.0
            else:
                intent["shift_semitones"] = -1

    # 4. Tanpura first string (Pa / Ma / Ni)
    if re.search(r"\b(madhyam|ma\s+te|ma\s+string|first\s+ma)\b|ਮੱਧਮ|ਮ\s+ਤੇ", clean):
        intent["tanpura_first"] = "Ma"
    elif re.search(r"\b(nishad|ni\s+te|ni\s+string|first\s+ni)\b|ਨਿਸ਼ਾਦ|ਨੀ\s+ਤੇ", clean):
        intent["tanpura_first"] = "Ni"
    elif re.search(r"\b(pancham|pa\s+te|pa\s+string|first\s+pa)\b|ਪੰਚਮ|ਪ\s+ਤੇ", clean):
        intent["tanpura_first"] = "Pa"

    # 5. Taal detection (longest alias match first)
    for alias in sorted(TAAL_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"(?:^|\s){re.escape(alias)}(?:\s|$)", clean):
            intent["taal"] = TAAL_ALIASES[alias]
            break

    # 6. Raag detection
    for alias in sorted(RAAG_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"(?:^|\s){re.escape(alias)}(?:\s|$)", clean):
            intent["raag"] = RAAG_ALIASES[alias]
            break

    # 7. Instrument detection (for Lehra)
    for alias in sorted(INST_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"(?:^|\s){re.escape(alias)}(?:\s|$)", clean):
            intent["instrument"] = INST_ALIASES[alias]
            break

    # 8. Laya & Tempo (Vilambit / Madhya / Drut / explicit mpm / 2x / half / faster / slower)
    if re.search(r"\b(ati\s*vilambit|ati\s*wilambit|very\s*slow)\b|ਅਤਿ\s*ਵਿਲੰਬਿਤ", clean):
        intent["laya"] = "ati_vilambit"
        intent["mpm"] = LAYA_MPM["ati_vilambit"]
    elif re.search(r"\b(vilambit|wilambit|slow|dhima|dheema)\b|ਵਿਲੰਬਿਤ|ਧੀਮਾ", clean):
        intent["laya"] = "vilambit"
        intent["mpm"] = LAYA_MPM["vilambit"]
    elif re.search(r"\b(ati\s*drut|very\s*fast)\b|ਅਤਿ\s*ਦ੍ਰੁਤ", clean):
        intent["laya"] = "ati_drut"
        intent["mpm"] = LAYA_MPM["ati_drut"]
    elif re.search(r"\b(drut|fast)\b|ਦ੍ਰੁਤ", clean):
        intent["laya"] = "drut"
        intent["mpm"] = LAYA_MPM["drut"]
    elif re.search(r"\b(madhya|madh|medium)\b|ਮੱਧ", clean):
        intent["laya"] = "madhya"
        intent["mpm"] = LAYA_MPM["madhya"]

    # Relative tempo: iTablaPro style ±5, ±10, ±25 (x5 step!), 2x, half, faster/slower
    m_delta = re.search(r"(?:^|\s)([+-]\d{1,2})(?:\s|$)", clean)
    if m_delta and "cents" not in intent:
        intent["mpm_delta"] = int(m_delta.group(1))
    elif re.search(r"\b(x5|5x)\b", clean):
        step = -25 if re.search(r"\b(down|slow|ghat|kam|hauli|minus)\b|ਘਟਾ|ਹੌਲੀ", clean) else +25
        intent["mpm_delta"] = step
    elif re.search(r"\b(dugun|dugan|double|2x)\b|ਦੁੱਗਣ|ਦੁੱਗਣੀ", clean):
        intent["tempo_mult"] = 2.0
    elif re.search(r"\b(half|adhi|addhi|0\.5x|1/2x)\b|ਅੱਧੀ", clean):
        intent["tempo_mult"] = 0.5
    elif re.search(r"\b(tez|tej|faster|speed\s*up)\b|ਤੇਜ਼", clean) and "mpm" not in intent:
        intent["mpm_delta"] = +15
    elif re.search(r"\b(hauli|holi|slower|slow\s*down)\b|ਹੌਲੀ", clean) and "mpm" not in intent:
        intent["mpm_delta"] = -15

    # Explicit numeric tempo (e.g. "140 mpm", "160 bpm", "tempo 120", "laya 90")
    m_mpm = re.search(r"(?:tempo|laya|speed|bpm|mpm|ਲੈਅ)\s*(\d{2,3})\b|\b(\d{2,3})\s*(?:mpm|bpm|matra|ਮਾਤਰਾ)", clean)
    if m_mpm:
        val = int(m_mpm.group(1) or m_mpm.group(2))
        if 15 <= val <= 500:
            intent["mpm"] = val

    # 9. Mode detection (Lehra > Taal > Tanpura)
    has_lehra = bool(re.search(r"\b(lehra|lahra|nagma|naghma)\b|ਲਹਿਰਾ|ਨਗਮਾ", clean))
    has_tanpura = bool(re.search(r"\b(tanpura|taanpura|tambura|drone|riyaz|riyaaz|riyaar|sur\s*peti)\b|ਤਾਨਪੁਰਾ|ਰਿਆਜ਼", clean))
    has_tabla = bool(re.search(r"\b(tabla|taal|theka|beat)\b|ਤਬਲਾ|ਤਾਲ|ਠੇਕਾ", clean)) or ("taal" in intent)
    has_start = bool(re.search(r"\b(start|shuru|play|chala|chalao|on|karo|kar\s*do|kar\s*deo)\b|ਸ਼ੁਰੂ|ਚਲਾਓ", clean))

    if has_lehra:
        intent["mode"] = "lehra"
        intent["action"] = "play"
    elif has_tabla or ("taal" in intent):
        intent["mode"] = "taal"
        intent["action"] = "play"
    elif has_tanpura or intent.get("swar_mandal") is True:
        intent["mode"] = "tanpura"
        intent["action"] = "play"
    elif any(k in intent for k in ("note", "sa_hz", "cents", "octave", "shift_semitones", "shift_cents",
                                   "mpm", "laya", "mpm_delta", "tempo_mult", "raag", "instrument",
                                   "tanpura_first", "swar_mandal", "swar_mandal_loop_after", "swar_mandal_dir")):
        # Pitch/tempo/raag adjustment keeps whatever mode is already active (or starts tanpura if requested)
        intent["action"] = "play" if has_start else "update"
    elif has_start:
        intent["action"] = "play"
    else:
        intent["action"] = "unknown"

    return intent


# ═════════════════════════════════════════════════════════════════════════
#  4-CHANNEL INDEPENDENT LIVE STEREO MIXER (Tanpura · Tabla · Lehra · Swar Mandal)
# ═════════════════════════════════════════════════════════════════════════
# Bol lane: while the tabla plays, the tanpura steps back 6 dB in 1.2-5 kHz, where the kinar/chanti of Na, Tin, Ta
# and the Dayan's ring live. Measured 2026-12-04 at Sa C#4 with all four channels (tools/mix_clarity.py): at every
# stroke the tanpura held 65% of the 1.5-4 kHz energy and the tabla 26% (bol_sir -3.1 dB); with the lane +0.9 dB and the
# tanpura still 91% audible. Circular FFT filtering keeps a looped buffer seamless at its seam.
# ── Tanpura voice "open" (2026-12-04), measured against iTanpura (C#3, Pa, 105 bpm, 6-beat) recorded on the owner's
# phone: pro_outputs/reference/itanpura_C#3_Pa_ref.wav. Three differences against our "classic" string:
#   1. spectrum: our string fundamentals were 27-30 dB too strong and 300-1800 Hz 5-12 dB too weak (TANPURA_EQ,
#      in harmonics of Sa so it holds at any Sa);
#   2. jawari bloom: the upper partials peak about 1 s after the pluck (ours ~0.5 s);
#   3. each string is quiet (about -18 dB) by the time it is plucked again; ours rang 5.35 s into a 3.43 s cycle,
#      so two copies of every string overlapped and blurred the drone.
TANPURA_EQ_RATIO = [0.506, 0.638, 0.804, 1.012, 1.276, 1.607, 2.025, 2.551, 3.214, 4.05, 5.102, 6.428, 8.099, 10.204, 12.857, 16.198, 20.409, 25.713, 32.397, 40.817, 51.426, 72, 102, 144]
TANPURA_EQ_DB = [-12.5, -16.9, -21.5, -20.4, -13.1, -4, 3.6, 8.2, 9.4, 10.8, 9.1, 12.4, 11.1, 8.9, 7.2, -0.7, -2.2, -3.8, -1.1, 0.2, -0.6, 4.1, -9.2, -31.3]
TANPURA_BLOOM_S = 1.0       # when the upper partials peak after a pluck
TANPURA_BLOOM_FLOOR = 0.30  # level of those partials right at the pluck
TANPURA_END_DB = -18.0      # level of a string when it is plucked again
# iTanpura 6-beat: Pa on beat 0, Sa on 2, Sa on 3, kharaj (low Sa) on 4, then two beats of rest (cycle = 6 beats).
TANPURA_OPEN_BEATS = (0.0, 2.0 / 6.0, 3.0 / 6.0, 4.0 / 6.0)
# measured level just before the same string is plucked again: Pa about -20 dB, the two Sa about -10 dB (they
# carry the drone through the rest beats), kharaj about -25 dB; used at half depth:
TANPURA_OPEN_END_DB = (-7.5, -3.8, -3.8, -9.0)   # gentle like the reference; softer still buries the swar mandal (mix_clarity)
# (on in the reference) keeps its low band steady; without it the full drop breathed too much (grid 12-04)


# Below the 3rd harmonic of Sa the curve follows the strings (in harmonics of Sa) and is flat across each string's
# own note (kharaj 0.5, Pa 0.75, Sa 1.0): a steep slope there tilts a string's spectral line and moved the measured
# Sa by +3 cents. Above that it is the tumba/bridge response, fixed in Hz as measured at Sa C#3 = 138.59 Hz, so a
# higher Sa does not push the boost into the tabla's 1.2-5 kHz bol band.
TANPURA_EQ_LOW = [(0.4, -7.6), (0.56, -7.6), (0.68, -25.7), (0.82, -25.7), (0.92, -27.7), (1.1, -27.7),
                  (1.3, -7.4), (1.61, 0.7), (2.02, 0.2), (2.55, 21.9), (3.2, 8.5)]
TANPURA_EQ_REF_SA = 138.59
TANPURA_ATTACK_S = 0.012
TANPURA_GLIDE = 0.002
TANPURA_GLIDE_TAU = 0.8
TANPURA_GLIDE_HZ = 2200.0
TANPURA_DAMP_S = 0.12
TANPURA_PHASE_KNOT_HZ = 60.0


def _tanpura_eq_gain(f: np.ndarray, sa: float) -> np.ndarray:
    lr = np.log2(np.maximum(f, 1.0) / sa)
    lo_r = np.log2([r for r, _ in TANPURA_EQ_LOW])
    g_rel = np.interp(lr, lo_r, [g for _, g in TANPURA_EQ_LOW])
    g_abs = np.interp(np.log2(np.maximum(f, 1.0) / TANPURA_EQ_REF_SA), np.log2(TANPURA_EQ_RATIO), TANPURA_EQ_DB,
                      left=TANPURA_EQ_DB[0], right=TANPURA_EQ_DB[-1])
    x = np.clip((f / sa - 2.8) / 1.0, 0.0, 1.0)
    w = x * x * (3.0 - 2.0 * x)                      # 0 below 2.8x Sa, 1 above 3.8x Sa
    return (1.0 - w) * g_rel + w * g_abs


def _tanpura_eq(buf: np.ndarray, sa: float) -> np.ndarray:
    """Circular (loop-seamless) EQ: string part relative to Sa, body part fixed in Hz."""
    n = buf.shape[0]
    f = np.fft.rfftfreq(n, 1.0 / SR)
    G = 10.0 ** (_tanpura_eq_gain(f, sa) / 20.0)
    X = np.fft.rfft(buf.astype(np.float64), axis=0)
    X *= G[:, None] if buf.ndim == 2 else G
    return np.fft.irfft(X, n=n, axis=0).astype(np.float32)


def _cubic_read(x: np.ndarray, pos: np.ndarray) -> np.ndarray:
    """x read at fractional sample positions (Catmull-Rom; linear interpolation sprays noise over the top octaves)."""
    i = np.floor(pos).astype(np.int64)
    u = pos - i
    xp = np.concatenate([[0.0], x, [0.0, 0.0, 0.0]])
    i = np.clip(i, 0, len(x)) + 1
    a, b, c, d = xp[i - 1], xp[i], xp[i + 1], xp[i + 2]
    return b + 0.5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))


def _disperse(x: np.ndarray, f0: float) -> np.ndarray:
    """Give every partial above ~1.5 kHz its own phase. The synth starts all partials in phase, so each period of the
    top band was one sharp spike with silence between (kurtosis 15 at 4-8 kHz, a single raw string 66; reference
    1.5): heard as a cracking sound. Random phase knots every TANPURA_PHASE_KNOT_HZ, interpolated: magnitudes are
    untouched and no part of the sound moves by more than ~1/knot seconds."""
    n = len(x)
    fr = np.fft.rfftfreq(n, 1.0 / SR)
    rng = np.random.default_rng(int(f0 * 1000) % 2**31)
    knots = np.arange(0.0, fr[-1] + 2 * TANPURA_PHASE_KNOT_HZ, TANPURA_PHASE_KNOT_HZ)
    ph = np.interp(fr, knots, rng.uniform(0.0, 2.0 * np.pi, len(knots)))
    ramp = np.clip((fr - 1000.0) / 1000.0, 0.0, 1.0)              # in from 1 kHz to 2 kHz
    return np.fft.irfft(np.fft.rfft(x) * np.exp(1j * ph * ramp), n=n)


def _open_string(s: np.ndarray, f: float, length: int, bloom_s: float = None, end_db: float = None) -> np.ndarray:
    """Reshape one plucked string: the partials above the 2nd swell to a peak bloom_s after the pluck (jawari),
    and the whole string fades to end_db at `length` samples (when the same string is plucked again)."""
    bloom_s = TANPURA_BLOOM_S if bloom_s is None else bloom_s
    end_db = TANPURA_END_DB if end_db is None else end_db
    s = np.asarray(s[:length], dtype=np.float64)
    if len(s) < length:
        s = np.pad(s, (0, length - len(s)))
    t = np.arange(length) / SR
    X = np.fft.rfft(s)
    fr = np.fft.rfftfreq(length, 1.0 / SR)
    split = f * 2.5
    lo = np.fft.irfft(X * (fr < split), n=length)
    hi = s - lo
    x = np.clip(t / bloom_s, 0.0, 1.0)
    bloom = TANPURA_BLOOM_FLOOR + (1.0 - TANPURA_BLOOM_FLOOR) * x * x * (3.0 - 2.0 * x)  # smoothstep to 1.0 at bloom_s
    if TANPURA_GLIDE > 0.0:
        # jawari pitch glide: while the string wraps the bridge its top partials sit a little sharp, then slide
        # down as it calms (reference: lines at 3 kHz 5-7 Hz wide, mostly above nominal; at 1.4 kHz ~1 Hz)
        top = np.fft.irfft(X * (fr >= TANPURA_GLIDE_HZ), n=length)
        hi = hi - top
        d = TANPURA_GLIDE * np.exp(-t / TANPURA_GLIDE_TAU)
        tau = t + np.cumsum(d) / SR                             # read time runs fast = pitch up by d
        hi = hi + _cubic_read(top, tau * SR)
    if TANPURA_PHASE_KNOT_HZ > 0.0:
        hi = _disperse(hi, f)
    y = lo + hi * bloom
    # extra decay so the string reaches end_db at the end, plus a short damp (the finger) in the last 40 ms
    total = t[-1] if length > 1 else 1.0
    y *= 10.0 ** ((end_db + 6.0) / 20.0 * (t / total))       # the string's own decay supplies the other ~6 dB
    d = min(length // 4, int(TANPURA_DAMP_S * SR))
    if d > 8:
        y[-d:] *= 0.5 + 0.5 * np.cos(np.linspace(0.0, np.pi, d))
    a = min(length // 8, int(TANPURA_ATTACK_S * SR))     # a finger, not a pick: no click at the pluck
    if a > 8:
        y[:a] *= 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, a))
    return y.astype(np.float32)


# Jiva (thread) sizzle, 2026-12-04. On the owner's reference tanpura most of the sound above 2 kHz is not harmonic
# lines but a dense rattle between them (harmonic-to-noise 11 dB at 2-4 kHz, ~1 dB at 4-16 kHz; ours was 37/12/10):
# the string slaps the thread and the bridge once every period. Modelled as noise (optionally gated at the string's
# period, SIZZLE_GATE_POW) following the string's upper-partial envelope (blooms and fades with the jawari), shaped in Hz.
SIZZLE_F = [125, 354, 707, 1414, 2449, 3674, 5408, 7649, 10607, 14577, 19118, 24000]
SIZZLE_DB = [-60, -40, -1, -1.9, -5.3, -8.9, -4.2, -7.8, -11.2, -12.7, -38.5, -60]
SIZZLE_GATE_POW = 0.0   # 6 (a short burst every period) sounded like a cracked speaker; the reference rattle is continuous
SIZZLE_LEVEL = 1.0
SIZZLE_ENV_POW = 0.35


def _jiva_sizzle(y: np.ndarray, f: float, seed: int, level: float = None) -> np.ndarray:
    level = SIZZLE_LEVEL if level is None else level
    n = len(y)
    if n < 64 or level <= 0.0:
        return np.zeros(n, dtype=np.float32)
    fr = np.fft.rfftfreq(n, 1.0 / SR)
    Y = np.fft.rfft(y)
    hi = np.fft.irfft(Y * (fr >= 1500.0), n=n)
    w = max(8, int(0.015 * SR))
    env = np.sqrt(np.convolve(hi * hi, np.ones(w) / w, mode="same"))
    m = float(env.mean()) + 1e-12
    env = m * (env / m) ** SIZZLE_ENV_POW                  # the rattle is steadier than the partials
    rng = np.random.default_rng(seed)
    N = np.fft.rfft(rng.standard_normal(n))
    g = 10.0 ** (np.interp(fr, SIZZLE_F, SIZZLE_DB, left=-60.0, right=-60.0) / 20.0)
    noise = np.fft.irfft(N * g, n=n)                      # unit white noise shaped: SIZZLE_DB is level vs the string's >1.5 kHz rms
    t = np.arange(n) / SR
    gate = (0.5 + 0.5 * np.cos(2.0 * np.pi * f * t + rng.uniform(0, 2 * np.pi))) ** SIZZLE_GATE_POW
    gate /= (np.sqrt(np.mean(gate * gate)) + 1e-12)
    return (level * env * gate * noise).astype(np.float32)


BOL_LANE = (1200.0, 5000.0, -6.0)


def _band_gain(buf: np.ndarray, lo: float, hi: float, db: float, skirt_oct: float = 1.0 / 3.0) -> np.ndarray:
    a = np.asarray(buf, dtype=np.float32)
    mono = a.ndim == 1
    if mono:
        a = a[:, None]
    n = len(a)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    lf = np.log2(np.maximum(f, 1.0))
    rise = np.clip((lf - (math.log2(lo) - skirt_oct)) / skirt_oct, 0.0, 1.0)
    fall = np.clip(((math.log2(hi) + skirt_oct) - lf) / skirt_oct, 0.0, 1.0)
    g = (10.0 ** (db * np.minimum(rise, fall) / 20.0)).astype(np.float64)
    out = np.stack([np.fft.irfft(np.fft.rfft(a[:, c]) * g, n) for c in range(a.shape[1])], axis=1).astype(np.float32)
    return out[:, 0] if mono else out


class _Channel:
    __slots__ = ("buf", "pos", "period", "old_buf", "old_pos", "fade_rem",
                 "enabled", "gain", "cur_gain")

    def __init__(self, gain: float = 0.7):
        self.buf: np.ndarray | None = None
        self.pos = 0
        self.period = 0
        self.old_buf: np.ndarray | None = None
        self.old_pos = 0
        self.fade_rem = 0
        self.enabled = False
        self.gain = float(gain)
        self.cur_gain = 0.0


class _MultiTrackMixer:
    """True 4-channel independent real-time stereo mixer:
    - Each instrument (tanpura, tabla, lehra, swar_mandal) has its OWN buffer, clock, ON/OFF,
      smooth live volume fader, and 30 ms click-free crossfade on hot-swap.
    - Tabla & Lehra share sample-accurate Sam phase-lock when both are ON.
    - Clean master soft-knee headroom bus prevents clipping when all 4 instruments play together."""

    NAMES = ("tanpura", "tabla", "lehra", "swar_mandal")

    def __init__(self, sr: int = SR):
        self.sr = sr
        self._lock = threading.Lock()
        self._fade_len = int(0.030 * sr)
        self.channels = {
            "tanpura":     _Channel(0.75),
            "tabla":       _Channel(0.80),
            "lehra":       _Channel(0.60),
            "swar_mandal": _Channel(0.45),
        }
        self._stream = None
        self.running = False

    def _read_buf(self, buf: np.ndarray, pos: int, period: int, frames: int) -> tuple[np.ndarray, int]:
        n = len(buf)
        per = max(n, period)
        out = np.zeros((frames, 2), dtype=np.float32)
        w = 0
        p = pos % per
        while w < frames:
            if p < n:
                take = min(frames - w, n - p)
                out[w:w + take] = buf[p:p + take]
            else:
                take = min(frames - w, per - p)
            p = (p + take) % per
            w += take
        return out, p

    def _callback(self, outdata, frames, _time_info, _status):
        with self._lock:
            mix = np.zeros((frames, 2), dtype=np.float32)
            active_count = 0
            for name in self.NAMES:
                ch = self.channels[name]
                target_g = ch.gain if (ch.enabled and ch.buf is not None and len(ch.buf) > 0) else 0.0
                if target_g <= 1e-5 and ch.cur_gain <= 1e-5:
                    ch.cur_gain = 0.0
                    continue
                if ch.buf is None or len(ch.buf) == 0:
                    ch.cur_gain = 0.0
                    continue
                chunk, ch.pos = self._read_buf(ch.buf, ch.pos, ch.period, frames)
                if ch.fade_rem > 0 and ch.old_buf is not None and len(ch.old_buf) > 0:
                    cf = min(frames, ch.fade_rem)
                    old_chunk, ch.old_pos = self._read_buf(ch.old_buf, ch.old_pos, len(ch.old_buf), cf)
                    done = self._fade_len - ch.fade_rem
                    alpha = np.linspace(done / self._fade_len, (done + cf) / self._fade_len,
                                        cf, dtype=np.float32)[:, None]
                    chunk[:cf] = chunk[:cf] * alpha + old_chunk * (1.0 - alpha)
                    ch.fade_rem -= cf
                    if ch.fade_rem <= 0:
                        ch.old_buf = None
                # Smooth per-block gain ramp (zero slider/toggle clicks!)
                if abs(target_g - ch.cur_gain) > 1e-4:
                    g_ramp = np.linspace(ch.cur_gain, target_g, frames, dtype=np.float32)[:, None]
                    mix += chunk * g_ramp
                    ch.cur_gain = target_g
                else:
                    mix += chunk * target_g
                if target_g > 0:
                    active_count += 1

            # Clean gain staging + gentle soft-knee ceiling ONLY above 0.86 (zero pumping, zero clipping!)
            if active_count >= 2:
                mix *= 0.84 if active_count == 2 else (0.76 if active_count == 3 else 0.70)
            a = np.abs(mix)
            over = a > 0.86
            if np.any(over):
                mix[over] = np.sign(mix[over]) * (0.86 + 0.12 * np.tanh((a[over] - 0.86) / 0.12))
            outdata[:] = mix

    def _ensure_stream(self):
        if not self.running and SD_OK:
            self._stream = _sd.OutputStream(
                samplerate=self.sr, channels=2, dtype="float32",
                blocksize=1024, callback=self._callback,
            )
            self._stream.start()
            self.running = True

    def set_channel(self, name: str, audio: np.ndarray | None, enabled: bool | None = None,
                    gain: float | None = None, period_s: float | None = None,
                    sync_to: str | None = None, keep_pos: bool = False):
        with self._lock:
            ch = self.channels[name]
            if gain is not None:
                ch.gain = float(max(0.0, min(1.0, gain)))
            if enabled is not None:
                ch.enabled = bool(enabled)
            if audio is not None:
                arr = np.asarray(audio, dtype=np.float32)
                if arr.ndim == 1:
                    arr = np.column_stack([arr, arr])
                arr = np.ascontiguousarray(arr, dtype=np.float32)
                if ch.buf is not None and self.running and ch.enabled:
                    ch.old_buf = ch.buf
                    ch.old_pos = ch.pos
                    ch.fade_rem = self._fade_len
                ch.buf = arr
                ch.period = max(len(arr), int(float(period_s) * self.sr)) if period_s else len(arr)
                # Phase-lock Sam (e.g. Lehra synced to Tabla's exact sample pointer!)
                if keep_pos and ch.old_buf is not None and len(ch.old_buf) == len(arr):
                    ch.pos = ch.old_pos  # same buffer, new colour: carry on from the same place
                elif sync_to and sync_to in self.channels and self.channels[sync_to].enabled and self.channels[sync_to].buf is not None:
                    ch.pos = self.channels[sync_to].pos % ch.period
                else:
                    ch.pos = 0
            any_on = any(c.enabled and c.buf is not None for c in self.channels.values())
        if any_on:
            self._ensure_stream()

    def set_gain(self, name: str, gain: float):
        with self._lock:
            if name in self.channels:
                self.channels[name].gain = float(max(0.0, min(1.0, gain)))

    def set_enabled(self, name: str, enabled: bool):
        with self._lock:
            if name in self.channels:
                self.channels[name].enabled = bool(enabled)
                any_on = any(c.enabled and c.buf is not None for c in self.channels.values())
            else:
                any_on = False
        if any_on:
            self._ensure_stream()

    def stop(self):
        self.running = False
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        with self._lock:
            for ch in self.channels.values():
                ch.enabled = False
                ch.cur_gain = 0.0
                ch.buf = None
                ch.old_buf = None
                ch.pos = 0


# ═════════════════════════════════════════════════════════════════════════
#  MAIN CONDUCTOR ENGINE (4 Independent Channels on One Shared Sa)
# ═════════════════════════════════════════════════════════════════════════
class RiyazConductor:
    """
    Stateful 4-Channel AI Riyaz Conductor — one shared Sa (`sur.py`) drives 4 independent stereo
    channels (Tanpura, Tabla, Lehra, Swar Mandal), each with its own ON/OFF, Volume, and Speed.
    Set `audio_out=False` for deterministic headless testing / WAV generation without speakers.
    """

    def __init__(self, audio_out: bool = True):
        self.audio_out = bool(audio_out and SD_OK)
        self._player = _MultiTrackMixer(SR) if self.audio_out else None
        self._pm = _ie.PhysicalModels(seed=7)
        self.last_audio: np.ndarray | None = None
        self.last_swarmandal_audio: np.ndarray | None = None
        self.channel_buffers: dict[str, np.ndarray | None] = {
            "tanpura": None, "tabla": None, "lehra": None, "swar_mandal": None,
        }
        self.state = self._load_state()

    def _load_state(self) -> dict:
        s = _sur.load()
        st = {
            "playing": False,
            "mode": "tanpura",           # active headline mode: tanpura | taal | lehra
            "note": s["note"],
            "octave": s["octave"],
            "cents": s["cents"],
            "a4": s["a4"],
            "sa_hz": s["sa_hz"],
            "tuning": s["tuning"],
            "tanpura_first": s["first"],
            "tanpura2_first": "Ni",      # 2nd right-panned Tanpura (+0.70) like pro Dual-Tanpura setup!
            "tanpura2_on": True,
            "tanpura_cycle": 3.45,       # independent Tanpura cycle speed (2.2 .. 6.0 s)
            "taal": "Teentaal",
            "mpm": 140,
            "laya": _sur.laya(140),
            "raag": "Yaman",
            "instrument": "harmonium",
            "lehra_name": "",
            "preset_name": "",
            # Per-instrument independent ON/OFF switches
            "tanpura_on": True,
            "tabla_on": False,
            "lehra_on": False,
            "swar_mandal": False,
            "swar_mandal_loop_after": 15.0,
            "swar_mandal_dir": "down",
            "swar_mandal_custom_notes": [],
            # Per-instrument independent Volumes (0.0 .. 1.0) — pro balanced staging!
            "tanpura_vol": 0.68,
            "tabla_vol": 0.86,
            "lehra_vol": 0.44,
            "swar_mandal_vol": 0.36,
            # Pro Studio Acoustic Engine controls (DRY studio clarity by default — zero reverb mud!)
            "humanize": True,
            "variations": True,
            "room_wet": 0.0,
        }
        try:
            saved = json.loads(_state_file().read_text(encoding="utf-8"))
            for k in ("mode", "taal", "mpm", "raag", "instrument", "lehra_name",
                      "tanpura_cycle", "tanpura_vol", "tabla_vol", "lehra_vol", "swar_mandal_vol",
                      "swar_mandal", "swar_mandal_loop_after", "swar_mandal_dir"):
                if k in saved:
                    st[k] = saved[k]
            st["laya"] = _sur.laya(st["mpm"])
        except Exception:
            pass
        return st

    def _sync_sa_from_sur(self):
        s = _sur.load()
        self.state["note"] = s["note"]
        self.state["octave"] = s["octave"]
        self.state["cents"] = s["cents"]
        self.state["a4"] = s["a4"]
        self.state["sa_hz"] = s["sa_hz"]
        self.state["tuning"] = s["tuning"]
        self.state["tanpura_first"] = s["first"]

    def _save_state(self):
        try:
            f = _state_file()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _pick_lehra(self, raag: str | None, taal: str | None, prefer_raag: bool = False) -> dict:
        lib = _lehra.library()
        # 1. Exact raag + taal match
        for item in lib:
            if raag and taal and item.get("raag", "").lower() == raag.lower() and item.get("taal", "").lower() == taal.lower():
                return item
        # 2. If user explicitly named a Raag (without naming a Taal), honor their Raag first!
        order = (("raag", raag), ("taal", taal)) if prefer_raag else (("taal", taal), ("raag", raag))
        for field, want in order:
            if want:
                for item in lib:
                    if item.get(field, "").lower() == want.lower():
                        return item
        return lib[0]

    def _pan_stereo(self, mono: np.ndarray, pan: float) -> np.ndarray:
        g_l = float(math.cos((pan + 1.0) * math.pi / 4.0))
        g_r = float(math.sin((pan + 1.0) * math.pi / 4.0))
        m = np.asarray(mono, dtype=np.float32).ravel()
        return np.column_stack([m * g_l, m * g_r]).astype(np.float32)

    def _render_tanpura(self) -> np.ndarray:
        """Channel 1: Dual-Tanpura Wide Stereo (-0.70 Left + +0.70 Right) — leaves the exact center
        wide open for Tabla & Singer (just like pro iTablaPro presets!)."""
        sa = float(self.state["sa_hz"])
        first1 = self.state.get("tanpura_first", "Pa")
        dur = max(2.2, min(6.0, float(self.state.get("tanpura_cycle", 3.45))))
        tuning = self.state.get("tuning", "just")
        n = int(dur * SR)
        stereo = np.zeros((n, 2), dtype=np.float32)
        sizzle = np.zeros((n, 2), dtype=np.float32)
        voice = self.state.get("tanpura_voice", "physical")
        if voice == "physical":
            try:
                import tanpura_physical as _tp
            except Exception:
                voice = "open"
        ring_dur = dur if voice == "open" else max(dur * 1.55, 5.2)

        def _add_tanpura(first_sw: str, base_pan: float, phase_shift: float, amp_scale: float):
            base_strings = _sur.tanpura_strings(sa, first_sw, tuning)
            strings = [base_strings[0], base_strings[1], base_strings[2] * 1.0008, base_strings[3]]
            offsets = [0.00, 0.29, 0.52, 0.75]
            vols = [0.72, 1.00, 0.96, 0.52]
            if voice == "open":
                offsets = list(TANPURA_OPEN_BEATS)
            mask = self.state.get("_tanpura_mask")          # tests: sound only some strings, e.g. (0, 1, 0, 0)
            if mask:
                vols = [v * float(m) for v, m in zip(vols, mask)]
            for idx_s, (f, off, vol) in enumerate(zip(strings, offsets, vols)):
                if vol <= 0.0:
                    continue
                s = self._pm.tanpura_string(f, dur=ring_dur + 0.5, velocity=0.72 * vol * amp_scale)
                z = None
                if voice == "open":
                    s = _open_string(s, f, n, end_db=TANPURA_OPEN_END_DB[idx_s])
                    z = _jiva_sizzle(s, f, seed=idx_s * 7 + int(phase_shift * 100) + 11)
                else:
                    s = s[:int(ring_dur * SR)]
                pan = max(-0.85, min(0.85, base_pan + (idx_s - 1.5) * 0.06))
                g_l = math.cos((pan + 1.0) * math.pi / 4.0)
                g_r = math.sin((pan + 1.0) * math.pi / 4.0)
                pos = int(((off + phase_shift) % 1.0) * n)
                rem, src = len(s), 0
                while rem > 0:
                    dst = (pos + src) % n
                    chunk = min(rem, n - dst)
                    seg = s[src:src + chunk]
                    stereo[dst:dst + chunk, 0] += seg * g_l
                    stereo[dst:dst + chunk, 1] += seg * g_r
                    if z is not None:
                        sizzle[dst:dst + chunk, 0] += z[src:src + chunk] * g_l
                        sizzle[dst:dst + chunk, 1] += z[src:src + chunk] * g_r
                    src += chunk
                    rem -= chunk

        def _physical_specs(first_sw: str, base_pan: float, phase_shift: float, amp_scale: float) -> list:
            base_strings = _sur.tanpura_strings(sa, first_sw, tuning)
            strings = [base_strings[0], base_strings[1], base_strings[2] * 1.0008, base_strings[3]]
            vols = [0.72, 1.00, 0.96, 0.52]
            mask = self.state.get("_tanpura_mask")
            if mask:
                vols = [v * float(m) for v, m in zip(vols, mask)]
            return [dict(f=f, off=(TANPURA_OPEN_BEATS[i] + phase_shift) % 1.0, gain=vols[i] * amp_scale,
                         pan=max(-0.85, min(0.85, base_pan + (i - 1.5) * 0.06)), heavy=(i == 3))
                    for i, f in enumerate(strings)]

        if voice == "physical":
            specs = []
            if self.state.get("tanpura2_on", True):
                first2 = self.state.get("tanpura2_first") or first1
                specs += _physical_specs(first1, -0.68, 0.00, 0.85) + _physical_specs(first2, +0.68, 0.48, 0.85)
            else:
                specs += _physical_specs(first1, 0.0, 0.00, 1.00)
            raw = _tp.render_loop(specs, n / SR, SR, sa=sa)
            stereo = _tp.body(raw, SR, sa).astype(np.float32)
        elif self.state.get("tanpura2_on", True):
            first2 = self.state.get("tanpura2_first") or first1
            # Tanpura 1 wide Left (-0.68), Tanpura 2 wide Right (+0.68) gently staggered in phase!
            _add_tanpura(first1, -0.68, 0.00, 0.85)
            _add_tanpura(first2, +0.68, 0.48, 0.85)
        else:
            _add_tanpura(first1, 0.0, 0.00, 1.00)

        if voice == "open":
            stereo = _tanpura_eq(stereo, sa) + sizzle
        # EXACT user-approved clean Tanpura air (ZERO heavy convolution mud!)
        room = stereo.copy()
        for delay_ms, g_same, g_cross in ((19, 0.09, 0.05), (37, 0.06, 0.07)):
            d = int(delay_ms * SR / 1000)
            shifted = np.roll(stereo, d, axis=0)
            room[:, 0] += shifted[:, 0] * g_same + shifted[:, 1] * g_cross
            room[:, 1] += shifted[:, 1] * g_same + shifted[:, 0] * g_cross
        room_wet = float(self.state.get("room_wet", 0.0))
        if room_wet > 0.001:
            try:
                import pro_saaj_engine as _pse
                room = _pse.studio_room_convolve(room, wet=min(0.06, room_wet), rt60=0.20, loop=True)
            except Exception:
                pass
        peak = float(np.abs(room).max()) + 1e-9
        return (room / peak * 0.82).astype(np.float32)

    def _render_tabla(self) -> np.ndarray:
        """Channel 2: Pro Studio Tabla (4× Round-Robin, Multi-Velocity, Stereo Bayan(L)/Dayan(R),
        Sam/Tali/Khali classical dynamics, Human Groove + Laggi variations, Wood-Room Convolution)."""
        sa = float(self.state["sa_hz"])
        taal = self.state.get("taal", "Teentaal")
        if taal not in _lehra.TAALS:
            taal = "Teentaal"
        mpm = float(self.state.get("mpm", 140))
        try:
            import pro_saaj_engine as _pse
            return _pse.render_pro_taal(
                taal=taal, mpm=mpm, sa=sa, avartans=2,
                humanize=bool(self.state.get("humanize", True)),
                variations=bool(self.state.get("variations", True)),
                room_wet=float(self.state.get("room_wet", 0.20)),
                loop=True,
            )
        except Exception:
            mono = _lehra.render_taal(taal, mpm=mpm, avartans=2, sa=sa, tanpura=False,
                                      raag=self.state.get("raag", "Yaman"), loop=True)
            return self._pan_stereo(mono, 0.0)

    def _render_lehra(self, prefer_raag: bool = False) -> np.ndarray:
        """Channel 3: Pro Studio Lehra (Harmonium hand-bellows breathing + dual-reed teakwood body,
        or continuous-meend Sarangi/Bansuri), exact sample-length locked to Tabla Sam!"""
        sa = float(self.state["sa_hz"])
        lh_meta = self._pick_lehra(self.state.get("raag"), self.state.get("taal"), prefer_raag=prefer_raag)
        lh_file = lh_meta.get("file") or lh_meta.get("path")
        lh = _lehra.load(lh_file) if lh_file and "avartans" not in lh_meta else lh_meta
        self.state["lehra_name"] = lh.get("name", lh_meta.get("name", ""))
        self.state["raag"] = lh.get("raag", self.state["raag"])
        self.state["taal"] = lh.get("taal", self.state["taal"])
        mpm = float(self.state.get("mpm", 140))
        inst = self.state.get("instrument", "harmonium")
        n_rows = max(1, len(lh.get("avartans") or [1]))
        av_rep = max(1, 2 // n_rows)
        try:
            import pro_saaj_engine as _pse
            return _pse.render_pro_lehra(
                lh, mpm=mpm, sa=sa, instrument=inst, avartans=av_rep,
                room_wet=float(self.state.get("room_wet", 0.20)), loop=True,
            )
        except Exception:
            mono = _lehra.render(lh, mpm=mpm, avartans=av_rep, instrument=inst, sa=sa,
                                 tabla=False, tanpura=False, loop=True, melody=True)
            st = self._pan_stereo(mono, +0.15)
            pk = float(np.abs(st).max()) + 1e-9
            return (st / pk * 0.78).astype(np.float32)

    def _render_swarmandal(self) -> tuple[np.ndarray, float]:
        """Channel 4: Independent Raag-tuned Swar Mandal on its OWN `loop_after` clock (10s..1hr)."""
        sa = float(self.state["sa_hz"])
        raag = self.state.get("raag", "Yaman")
        tuning = self.state.get("tuning", "just")
        direction = self.state.get("swar_mandal_dir", "down")
        loop_after = max(10.0, min(3600.0, float(self.state.get("swar_mandal_loop_after", 15.0))))
        custom = self.state.get("swar_mandal_custom_notes") or None
        sweep = self._pm.swarmandal(sa=sa, raag=raag, tuning=tuning, direction=direction,
                                    step_ms=185.0, loop_after=0.0, velocity=0.58,
                                    custom_notes=custom)
        period_s = (len(sweep) / SR) + loop_after
        return sweep, period_s

    def apply_preset(self, preset: dict, auto_play: bool = True) -> dict:
        """Apply a user-imported `.itp` preset (Sa, Cents, Dual-Tanpura strings, Taal, Tempo,
        exact Raag SwarMandal notes, and pro gain balance) cleanly across all 4 channels."""
        _sur.save(note=preset.get("note", "C#"), octave=int(preset.get("octave", 3)),
                  cents_=float(preset.get("cents", 0.0)), first=preset.get("tanpura_first", "Pa"))
        self._sync_sa_from_sur()
        st = self.state
        st["preset_name"] = preset.get("name", "")
        # Best-effort map preset name to a known Raag (for Lehra/Shruti lookup)
        pname_low = st["preset_name"].lower()
        for rname in _ie.PhysicalModels.SWARMANDAL_RAAGS:
            if rname.lower() in pname_low:
                st["raag"] = rname
                break
        taal = preset.get("taal", "Teentaal")
        st["taal"] = taal if taal in _lehra.TAALS else "Teentaal"
        st["mpm"] = int(max(_lehra.MPM_RANGE[0], min(_lehra.MPM_RANGE[1], int(preset.get("mpm", 125)))))
        st["laya"] = _sur.laya(st["mpm"])
        st["tanpura_first"] = preset.get("tanpura_first", "Pa")
        st["tanpura2_first"] = preset.get("tanpura2_first", st["tanpura_first"])
        st["tanpura2_on"] = bool(preset.get("tanpura2_on", True))
        st["tanpura_on"] = bool(preset.get("tanpura_on", True))
        st["tabla_on"] = bool(preset.get("tabla_on", False))
        st["swar_mandal"] = bool(preset.get("swar_mandal", False))
        st["swar_mandal_loop_after"] = float(preset.get("swar_mandal_loop_after", 60.0))
        st["swar_mandal_custom_notes"] = list(preset.get("swar_mandal_notes") or [])
        # Map iTablaPro gains cleanly into our mixer scale
        st["tabla_vol"] = round(min(1.0, float(preset.get("tabla_vol", 1.0)) * 0.88), 2)
        st["tanpura_vol"] = round(min(1.0, max(0.35, float(preset.get("tanpura_vol", 0.30)) * 2.0)), 2)
        st["swar_mandal_vol"] = round(min(1.0, max(0.25, float(preset.get("swar_mandal_vol", 0.25)) * 1.45)), 2)
        if auto_play:
            self._sync_channels(dirty={"tanpura", "tabla", "lehra", "swar_mandal"})
        else:
            self._save_state()
        return {"ok": True, "state": dict(st),
                "reply_pa": f"⭐ Preset ਲੋਡ: {st['preset_name']} · Sa {st['note']}{st['octave']} ({st['sa_hz']:.1f} Hz) · "
                            f"Tanpura {st['tanpura_first']} (L) + {st['tanpura2_first']} (R) · {st['taal']} @ {st['mpm']} mpm"}

    def _tanpura_for_mix(self, raw: np.ndarray) -> np.ndarray:
        """The tanpura as the mixer gets it: untouched alone, with the bol lane (BOL_LANE) while the tabla plays."""
        if not self.state.get("tabla_on"):
            return raw
        cache = getattr(self, "_lane_cache", None)
        if cache is not None and cache[0] is raw:
            return cache[1]
        laned = _band_gain(raw, *BOL_LANE)
        self._lane_cache = (raw, laned)
        return laned

    def _sync_channels(self, dirty: set[str] | None = None, prefer_raag: bool = False):
        """Re-render ONLY the dirty active channels and push cleanly to the 4-channel mixer."""
        want = dirty if dirty is not None else {"tanpura", "tabla", "lehra", "swar_mandal"}
        st = self.state

        # If Lehra is active & dirty, resolve its raag/taal first so Tabla stays on the same taal!
        if "lehra" in want and st.get("lehra_on"):
            lh_buf = self._render_lehra(prefer_raag=prefer_raag)
            self.channel_buffers["lehra"] = lh_buf
            if self._player is not None:
                self._player.set_channel("lehra", lh_buf, enabled=True,
                                         gain=st.get("lehra_vol", 0.62), sync_to="tabla")
        elif "lehra" in want and not st.get("lehra_on"):
            if self._player is not None:
                self._player.set_enabled("lehra", False)

        if "tanpura" in want and st.get("tanpura_on"):
            self._tanpura_raw = self._render_tanpura()
            tp_buf = self._tanpura_for_mix(self._tanpura_raw)
            self.channel_buffers["tanpura"] = tp_buf
            if self._player is not None:
                self._player.set_channel("tanpura", tp_buf, enabled=True,
                                         gain=st.get("tanpura_vol", 0.78))
        elif "tanpura" in want and not st.get("tanpura_on"):
            if self._player is not None:
                self._player.set_enabled("tanpura", False)

        if "tabla" in want and st.get("tabla_on"):
            tb_buf = self._render_tabla()
            self.channel_buffers["tabla"] = tb_buf
            if self._player is not None:
                self._player.set_channel("tabla", tb_buf, enabled=True,
                                         gain=st.get("tabla_vol", 0.82),
                                         sync_to="lehra" if st.get("lehra_on") else None)
        elif "tabla" in want and not st.get("tabla_on"):
            if self._player is not None:
                self._player.set_enabled("tabla", False)

        if "swar_mandal" in want and st.get("swar_mandal"):
            sm_buf, period_s = self._render_swarmandal()
            self.channel_buffers["swar_mandal"] = sm_buf
            self.last_swarmandal_audio = sm_buf
            if self._player is not None:
                self._player.set_channel("swar_mandal", sm_buf, enabled=True,
                                         gain=st.get("swar_mandal_vol", 0.45), period_s=period_s)
        elif "swar_mandal" in want and not st.get("swar_mandal"):
            self.last_swarmandal_audio = None
            if self._player is not None:
                self._player.set_enabled("swar_mandal", False)

        # The tabla came or went but the tanpura was not re-rendered: give it (or take away) the bol lane in place.
        raw = getattr(self, "_tanpura_raw", None)
        if "tabla" in want and "tanpura" not in want and st.get("tanpura_on") and raw is not None:
            tp_buf = self._tanpura_for_mix(raw)
            if tp_buf is not self.channel_buffers.get("tanpura"):
                self.channel_buffers["tanpura"] = tp_buf
                if self._player is not None:
                    self._player.set_channel("tanpura", tp_buf, enabled=True,
                                             gain=st.get("tanpura_vol", 0.78), keep_pos=True)

        # Keep `self.last_audio` populated for headless tests & single-channel inspection
        mode = st.get("mode", "tanpura")
        if mode == "lehra" and self.channel_buffers.get("lehra") is not None:
            self.last_audio = self.channel_buffers["lehra"]
        elif mode == "taal" and self.channel_buffers.get("tabla") is not None:
            self.last_audio = self.channel_buffers["tabla"]
        elif self.channel_buffers.get("tanpura") is not None:
            self.last_audio = self.channel_buffers["tanpura"]

        st["playing"] = any(bool(st.get(k)) for k in ("tanpura_on", "tabla_on", "lehra_on", "swar_mandal"))
        self._save_state()

    # ── Direct Per-Instrument GUI / Programmatic Controls ──
    def set_channel_enabled(self, name: str, enabled: bool) -> dict:
        """Toggle a single instrument channel ON/OFF without interrupting any other instrument!"""
        key = "swar_mandal" if name == "swar_mandal" else f"{name}_on"
        self.state[key] = bool(enabled)
        if enabled:
            if name == "tabla":
                self.state["mode"] = "taal"
            elif name == "lehra":
                self.state["mode"] = "lehra"
            elif name == "tanpura" and not self.state.get("tabla_on") and not self.state.get("lehra_on"):
                self.state["mode"] = "tanpura"
        self._sync_channels(dirty={name})
        return {"ok": True, "state": dict(self.state), "reply_pa": self._format_reply("status")}

    def set_channel_volume(self, name: str, vol: float) -> dict:
        """Adjust a single channel's live volume (0.0..1.0) immediately with zero re-render!"""
        v = float(max(0.0, min(1.0, vol)))
        self.state[f"{name}_vol"] = round(v, 3)
        if self._player is not None:
            self._player.set_gain(name, v)
        self._save_state()
        return {"ok": True, "state": dict(self.state)}

    def set_tanpura_speed(self, cycle_s: float) -> dict:
        """Adjust ONLY Tanpura cycle duration (2.2..6.0s) without touching Tabla or Lehra!"""
        self.state["tanpura_cycle"] = round(max(2.2, min(6.0, float(cycle_s))), 2)
        if self.state.get("tanpura_on"):
            self._sync_channels(dirty={"tanpura"})
        else:
            self._save_state()
        return {"ok": True, "state": dict(self.state)}

    def tuner_measure(self, seconds: float = 3.5, auto_lock: bool = True,
                      audio_in: np.ndarray | None = None, sr_in: int = SR) -> dict:
        """Numeric Auto-Tuner (like iTanpura / iTablaPro Tuner):
        Measures incoming pitch (from Mac mic or provided numpy array) to 0.1¢ + Hz + Kali/Safed,
        and optionally locks the whole Studio's Sa (`sur.json`) & all active channels to that pitch."""
        import sur_taal_map as _stm
        if audio_in is None:
            if not SD_OK:
                return {"ok": False, "action": "tuner",
                        "reply_pa": "⚠️ ਮਾਈਕ੍ਰੋਫ਼ੋਨ ਉਪਲਬਧ ਨਹੀਂ (sounddevice missing).", "state": dict(self.state)}
            rec = _sd.rec(int(seconds * SR), samplerate=SR, channels=1, dtype="float32")
            _sd.wait()
            y = rec[:, 0]
            sr_use = SR
        else:
            y = np.asarray(audio_in, dtype=np.float32)
            sr_use = int(sr_in)

        res = _stm.detect_harmonium_sa(y, sr_use)
        sa_hz = float(res["sa_hz"])
        note = res["note"]
        octv = int(res["octave"])
        cents = float(res["cents"])
        ind = NOTE_TO_INDIAN.get(note, note)
        locked_txt = ""
        if auto_lock and res.get("confidence", 0.0) >= 0.08:
            _sur.save(sa_hz=sa_hz)
            self._sync_sa_from_sur()
            if self.state["playing"]:
                self._sync_channels(dirty={"tanpura", "tabla", "lehra", "swar_mandal"})
            self._save_state()
            locked_txt = " · ✅ ਸਟੂਡੀਓ ਇਸੇ ਸੁਰ ਤੇ lock ਕਰ ਦਿੱਤਾ!"

        reply = (f"🎛️ ਟਿਊਨਰ ਮਾਪ: {note}{octv} {cents:+.1f}¢ · {ind} · {sa_hz:.2f} Hz "
                 f"(conf {res['confidence']:.2f}, {res['tuning_fit']}){locked_txt}")
        return {"ok": True, "action": "tuner", "measurement": res, "reply_pa": reply,
                "state": dict(self.state)}

    def _format_reply(self, action: str) -> str:
        st = self.state
        ind = NOTE_TO_INDIAN.get(st["note"], st["note"])
        fine = f" {st['cents']:+.0f}¢" if abs(st["cents"]) >= 0.5 else ""
        sa_str = f"{st['note']}{st['octave']}{fine} · {ind} ({st['sa_hz']:.1f} Hz)"
        sm_str = (f" + 🎼 ਸਵਰ ਮੰਡਲ ({st['raag']}, loop {st['swar_mandal_loop_after']:.1f}s)"
                  if st.get("swar_mandal") else "")
        if action == "stop":
            return f"⏹️ ਰਿਆਜ਼ ਬੰਦ ਕਰ ਦਿੱਤਾ · Sa ਅਜੇ {sa_str} ਤੇ ਸੇਵ ਹੈ।"
        if action == "status":
            playing_s = "▶️ ਚੱਲ ਰਿਹਾ" if st["playing"] else "⏸️ ਰੁਕਿਆ"
            return (f"{playing_s} · Mode: {st['mode']}{sm_str} · Sa: {sa_str} · "
                    f"ਤਾਲ: {st['taal']} @ {st['mpm']:.0f} ਮਾਤਰਾ/ਮਿੰਟ ({st['laya']}) · "
                    f"ਰਾਗ: {st['raag']} ({st['instrument']})")
        if st["mode"] == "tanpura":
            return f"🪕 ਤਾਨਪੁਰਾ ਚਾਲੂ ({st['tanpura_first']}–ਸਾ–ਸਾ–ਸਾ){sm_str} · Sa: {sa_str}"
        if st["mode"] == "taal":
            tl_info = _lehra.TAALS.get(st["taal"], {})
            pa_name = tl_info.get("pa", st["taal"])
            return (f"🪘 {pa_name} ({st['taal']}) ਚਾਲੂ · {st['mpm']:.0f} ਮਾਤਰਾ/ਮਿੰਟ ({st['laya']}){sm_str} · "
                    f"ਉਸੇ ਸੁਰ ਤੇ (Sa: {sa_str})")
        return (f"🎹 ਲਹਿਰਾ ਚਾਲੂ: {st['raag']} · {st['taal']} ({st['instrument']}) · "
                f"{st['mpm']:.0f} ਮਾਤਰਾ/ਮਿੰਟ ({st['laya']}){sm_str} · Sa: {sa_str}")

    def execute_structured(self, **kwargs) -> dict:
        """Execute structured tool call (ideal for Gemini / Hermes / Claude function calling)."""
        if kwargs.get("command"):
            return self.execute(str(kwargs["command"]))

        self._sync_sa_from_sur()
        action = kwargs.get("action", "update")
        if action == "stop":
            return self.stop()
        if action == "tuner":
            return self.tuner_measure(auto_lock=bool(intent.get("auto_lock", True)))
        if action == "status":
            return {"ok": True, "action": "status", "reply_pa": self._format_reply("status"),
                    "state": dict(self.state)}

        return self._apply_intent(kwargs)

    def _apply_intent(self, intent: dict) -> dict:
        self._sync_sa_from_sur()
        action = intent.get("action", "update")

        if action == "stop":
            return self.stop()
        if action == "tuner":
            return self.tuner_measure(auto_lock=bool(intent.get("auto_lock", True)))
        if action == "status":
            return {"ok": True, "action": "status", "reply_pa": self._format_reply("status"),
                    "state": dict(self.state)}
        if action == "unknown":
            return {"ok": False, "action": "unknown",
                    "reply_pa": "ਸਮਝ ਨਹੀਂ ਆਇਆ — ਜਿਵੇਂ ਕਹੋ: 'ਤਾਨਪੁਰਾ ਸ਼ੁਰੂ ਕਰੋ', '2nd ਕਾਲੇ ਤੇ', 'ਤਿੰਨ ਤਾਲ', 'ਦਾਦਰਾ ਵਿਲੰਬਿਤ', 'ਦ੍ਰੁਤ', 'ਲਹਿਰਾ ਸ਼ੁਰੂ ਕਰੋ' ਜਾਂ 'ਬੰਦ ਕਰੋ'।",
                    "state": dict(self.state)}

        # 1. Update Studio's single shared Sa (`sur.py`)
        sa_changed = False
        if "sa_hz" in intent:
            _sur.save(sa_hz=float(intent["sa_hz"]), a4=intent.get("a4"))
            sa_changed = True
        elif "note" in intent:
            octv = int(intent.get("octave", self.state["octave"]))
            cents = float(intent.get("cents", 0.0))
            _sur.save(note=intent["note"], octave=octv, cents_=cents, a4=intent.get("a4"))
            sa_changed = True
        elif "shift_semitones" in intent:
            n_new, o_new = _shift_note_octave(self.state["note"], self.state["octave"], int(intent["shift_semitones"]))
            _sur.save(note=n_new, octave=o_new, cents_=self.state["cents"])
            sa_changed = True
        elif "shift_cents" in intent:
            new_c = float(self.state["cents"]) + float(intent["shift_cents"])
            n_cur, o_cur = self.state["note"], self.state["octave"]
            while new_c > 50.0:
                n_cur, o_cur = _shift_note_octave(n_cur, o_cur, +1)
                new_c -= 100.0
            while new_c < -50.0:
                n_cur, o_cur = _shift_note_octave(n_cur, o_cur, -1)
                new_c += 100.0
            _sur.save(note=n_cur, octave=o_cur, cents_=round(new_c, 1))
            sa_changed = True
        elif "octave" in intent or "cents" in intent or "a4" in intent:
            _sur.save(octave=intent.get("octave"), cents_=intent.get("cents"), a4=intent.get("a4"))
            sa_changed = True

        if "tanpura_first" in intent:
            _sur.save(first=intent["tanpura_first"])
            sa_changed = True

        self._sync_sa_from_sur()

        # 2. Update Mode, Taal, Laya/MPM, Raag, Instrument
        if "mode" in intent:
            self.state["mode"] = intent["mode"]
        if "taal" in intent:
            self.state["taal"] = intent["taal"]
            # If user didn't explicitly set tempo, use the taal's natural madhya mpm unless they set laya
            if "mpm" not in intent and "laya" not in intent and "mpm_delta" not in intent and "tempo_mult" not in intent:
                tl_def = _lehra.TAALS.get(intent["taal"], {})
                if "mpm" in tl_def:
                    self.state["mpm"] = int(tl_def["mpm"])
        if "raag" in intent:
            self.state["raag"] = intent["raag"]
            # Auto-set tanpura first string for Pa-varjit / Marwa raags (like iLehra!)
            if "tanpura_first" not in intent:
                r_low = intent["raag"].lower()
                if r_low in ("malkauns", "bageshri"):
                    _sur.save(first="Ma")
                elif r_low in ("marwa", "puriya"):
                    _sur.save(first="Ni")
                else:
                    _sur.save(first="Pa")
                self._sync_sa_from_sur()
        if "instrument" in intent:
            self.state["instrument"] = intent["instrument"]
        if "swar_mandal" in intent:
            self.state["swar_mandal"] = bool(intent["swar_mandal"])
        if "swar_mandal_loop_after" in intent:
            self.state["swar_mandal_loop_after"] = float(intent["swar_mandal_loop_after"])
        if "swar_mandal_dir" in intent:
            self.state["swar_mandal_dir"] = str(intent["swar_mandal_dir"])

        # Tempo / Laya updates
        if "mpm" in intent:
            self.state["mpm"] = int(max(_lehra.MPM_RANGE[0], min(_lehra.MPM_RANGE[1], float(intent["mpm"]))))
        elif "laya" in intent and intent["laya"] in LAYA_MPM:
            self.state["mpm"] = LAYA_MPM[intent["laya"]]
        if "tempo_mult" in intent:
            self.state["mpm"] = int(max(_lehra.MPM_RANGE[0], min(_lehra.MPM_RANGE[1],
                                                                 round(self.state["mpm"] * float(intent["tempo_mult"])))))
        if "mpm_delta" in intent:
            self.state["mpm"] = int(max(_lehra.MPM_RANGE[0], min(_lehra.MPM_RANGE[1],
                                                                 self.state["mpm"] + int(intent["mpm_delta"]))))
        self.state["laya"] = _sur.laya(self.state["mpm"])

        # 3. Map mode & updates onto independent 4-channel switches and sync ONLY dirty channels!
        should_play = (action == "play") or self.state["playing"]
        if should_play:
            dirty: set[str] = set()
            if sa_changed:
                dirty.update({"tanpura", "tabla", "lehra", "swar_mandal"})
            if "mode" in intent:
                m = intent["mode"]
                if m == "tanpura":
                    self.state["tanpura_on"] = True
                    dirty.add("tanpura")
                elif m == "taal":
                    self.state["tanpura_on"] = True
                    self.state["tabla_on"] = True
                    dirty.update({"tanpura", "tabla"})
                elif m == "lehra":
                    self.state["tanpura_on"] = True
                    self.state["tabla_on"] = True
                    self.state["lehra_on"] = True
                    dirty.update({"tanpura", "tabla", "lehra"})
            if any(k in intent for k in ("taal", "mpm", "laya", "tempo_mult", "mpm_delta")):
                dirty.update({"tabla", "lehra"})
            if "raag" in intent:
                dirty.update({"tanpura", "lehra", "swar_mandal"})
            if "instrument" in intent:
                dirty.add("lehra")
            if any(k in intent for k in ("swar_mandal", "swar_mandal_loop_after", "swar_mandal_dir")):
                dirty.add("swar_mandal")
            if not dirty:
                dirty = {"tanpura", "tabla", "lehra", "swar_mandal"}
            self._sync_channels(dirty=dirty, prefer_raag=("raag" in intent and "taal" not in intent))

        self._save_state()
        return {
            "ok": True,
            "action": "play" if should_play else "update",
            "sa_changed": sa_changed,
            "intent": intent,
            "reply_pa": self._format_reply("play" if should_play else "update"),
            "state": dict(self.state),
        }

    def execute(self, text: str) -> dict:
        """Parse and execute a natural-language Punjabi/Hindi/English Riyaz command."""
        intent = parse_command(text, self.state)
        return self._apply_intent(intent)

    def stop(self) -> dict:
        if self._player is not None:
            self._player.stop()
        self.state["playing"] = False
        self.state["tanpura_on"] = False
        self.state["tabla_on"] = False
        self.state["lehra_on"] = False
        self.state["swar_mandal"] = False
        self._save_state()
        return {"ok": True, "action": "stop", "reply_pa": self._format_reply("stop"),
                "state": dict(self.state)}


# Global singleton for in-process Studio / AIAssistant usage
_GLOBAL_CONDUCTOR: RiyazConductor | None = None


def get_conductor(audio_out: bool = True) -> RiyazConductor:
    global _GLOBAL_CONDUCTOR
    if _GLOBAL_CONDUCTOR is None:
        _GLOBAL_CONDUCTOR = RiyazConductor(audio_out=audio_out)
    return _GLOBAL_CONDUCTOR


# ═════════════════════════════════════════════════════════════════════════
#  CLI / INTERACTIVE REPL / LOCAL HTTP BRIDGE (127.0.0.1:8765)
# ═════════════════════════════════════════════════════════════════════════
def _run_daemon(port: int = 8765):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    cond = get_conductor(audio_out=True)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, obj: dict):
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/status":
                self._send(200, cond.execute("status"))
            elif self.path == "/schema":
                self._send(200, TOOL_SCHEMA)
            else:
                self._send(404, {"error": "use GET /status, GET /schema, or POST /command"})

        def do_POST(self):
            if self.path != "/command":
                self._send(404, {"error": "use POST /command"})
                return
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            if "text" in body:
                res = cond.execute(body["text"])
            else:
                res = cond.execute_structured(**body)
            self._send(200, res)

        def log_message(self, fmt, *args):
            pass

    srv = HTTPServer(("127.0.0.1", port), Handler)
    print(f"🎶 Amrit Riyaz Conductor listening on http://127.0.0.1:{port} (POST /command)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        cond.stop()


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--daemon" in args:
        p_idx = args.index("--port") + 1 if "--port" in args else -1
        port = int(args[p_idx]) if p_idx > 0 and p_idx < len(args) else 8765
        _run_daemon(port)
    elif "--interactive" in args or not args:
        cond = get_conductor(audio_out=("--dry-run" not in args))
        print("🎶 Amrit AI Riyaz Conductor — ਪੰਜਾਬੀ/English ਵਿੱਚ ਕਮਾਂਡ ਲਿਖੋ (ਜਿਵੇਂ 'ਤਾਨਪੁਰਾ ਸ਼ੁਰੂ ਕਰੋ', '2nd kaley te', 'dadra wilambit', 'drut', 'start lehra', 'band karo'):")
        try:
            while True:
                line = input("🎤 > ").strip()
                if not line:
                    continue
                if line.lower() in ("exit", "quit", "q"):
                    cond.stop()
                    break
                r = cond.execute(line)
                print(" ", r["reply_pa"])
        except (KeyboardInterrupt, EOFError):
            cond.stop()
    else:
        cmd_text = " ".join(a for a in args if not a.startswith("--"))
        dry = "--dry-run" in args
        cond = get_conductor(audio_out=not dry)
        res = cond.execute(cmd_text)
        print(json.dumps({k: v for k, v in res.items() if k != "intent"}, ensure_ascii=False, indent=2))
        if not dry and res.get("state", {}).get("playing"):
            print("Press Ctrl+C to stop...")
            try:
                while True:
                    time.sleep(0.5)
            except KeyboardInterrupt:
                cond.stop()
