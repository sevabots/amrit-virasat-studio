#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
virasat_audio_overview.py — ਦੋ-ਹੋਸਟ ਪੰਜਾਬੀ ਗੱਲਬਾਤ (NotebookLM "Audio Overview", local)
═══════════════════════════════════════════════════════════════════════════════════
Turns a Virasat notebook's sources into a two-host conversation:

  1. FACTS   — the brain (agy/Gemini via :8082 first, local Qwythos fallback) extracts 8-12
               grounded facts (with [Sx p.N] refs) from the sources
  2. SCRIPT  — the brain writes the dialogue from those facts (few-shot, tone-tagged turns:
               serious | curious | laugh | sarcastic | warm | surprised); this two-step
               form is what made the local model produce a REAL conversation instead of
               re-reading the source (gate test 2026-09-03)
  3. VOICES  — two distinct LOCAL voices: host A = Meta MMS-pan, host B = MMS-pan pitched
               +3 semitones / slightly faster; tone → small tempo/pitch nudges; optional
               IndicF5 zero-shot voices when available (engine="indicf5")
  4. MIX     — 0.45 s gaps, intro/outro, mp3 + script.md + script.json; autoplay via `open`

Formats: deep_dive (12-16 turns) | brief (6-8) | debate (hosts disagree) | critique
"Join the conversation": ask_hosts(question) → 3-4 follow-up turns appended as a new mp3.
2026-10-28 options: --length=short|default|long · --lang=pa|en|hi · --audience="…" (beginners, students…).
No text model? brain="offline" (or none answering): the hosts read the sources' key sentences with short
fixed reactions — clearly marked, never invented.

HONEST LIMITS: MMS voices carry no real emotion — tone tags only shape tempo/pitch and
insert small verbal cues ("ਹਾ ਹਾ", "ਵਾਹ!"). NotebookLM's hosts are far more natural.
Script quality: agy (Gemini 3.6 Flash) when the subscription has quota, else Qwythos-9B draft
quality. --brain=qwythos forces local-only.
"""
from __future__ import annotations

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

import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = amrit_paths.ROOT   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (ਪਹਿਲਾਂ: Path(__file__).resolve().parent)
sys.path.insert(0, str(ROOT))
from virasat_notebook import Notebook, _brain_ask_json           # noqa: E402
from virasat_book_pipeline import Narrator, _concat, _silence, _dur, FFMPEG, _open_and_play   # noqa: E402

HOSTS = {
    "A": {"name": "ਹਰਪ੍ਰੀਤ", "role": "ਗੰਭੀਰ ਇਤਿਹਾਸਕਾਰ, ਤੱਥ ਸਮਝਾਉਂਦਾ ਹੈ", "engine": "mms_local",
          "gemini_voice": "Charon", "pitch_st": 0.0, "tempo": 0.97},
    "B": {"name": "ਸਿਮਰਨ", "role": "ਹੱਸਮੁੱਖ, ਸਵਾਲ ਪੁੱਛਦੀ, ਕਦੇ-ਕਦੇ ਕਟਾਕਸ਼ ਕਰਦੀ ਹੈ", "engine": "mms_local",
          "gemini_voice": "Leda", "pitch_st": 3.0, "tempo": 1.04},
}
TONE_NUDGE = {   # (tempo multiplier, pitch semitones, verbal cue prefix)
    "serious": (0.96, -0.3, ""), "curious": (1.02, 0.4, ""), "laugh": (1.05, 0.6, "ਹਾ ਹਾ! "),
    "sarcastic": (0.94, -0.2, ""), "warm": (0.95, 0.0, ""), "surprised": (1.06, 0.8, "ਵਾਹ! "), "neutral": (1.0, 0.0, ""),
}
FORMATS = {
    "deep_dive": (14, "ਸਿਮਰਨ ਸਵਾਲ ਪੁੱਛੇ ਜਾਂ ਪ੍ਰਤੀਕਿਰਿਆ ਦੇਵੇ, ਹਰਪ੍ਰੀਤ ਤੱਥ ਸਮਝਾਵੇ; ਅੰਤ ਵਿੱਚ ਦੋਵੇਂ ਇੱਕ ਸਿੱਟਾ ਕੱਢਣ।"),
    "brief": (7, "ਛੋਟੀ, ਤੇਜ਼ ਗੱਲਬਾਤ — ਸਿਰਫ਼ 3-4 ਸਭ ਤੋਂ ਵੱਡੇ ਤੱਥ।"),
    "debate": (14, "ਦੋਵੇਂ ਹੋਸਟ ਇੱਕ ਸਵਾਲ 'ਤੇ ਵੱਖ-ਵੱਖ ਪੱਖ ਲੈਣ ਅਤੇ ਤੱਥਾਂ ਨਾਲ ਬਹਿਸ ਕਰਨ; ਸਤਿਕਾਰ ਨਾਲ।"),
    "critique": (12, "ਹੋਸਟ ਸਰੋਤ ਦੀ ਤਾਕਤ ਅਤੇ ਕਮਜ਼ੋਰੀਆਂ (ਕੀ ਸਾਬਤ ਹੈ, ਕੀ ਦਾਅਵਾ ਹੈ) ਦੀ ਸਮੀਖਿਆ ਕਰਨ।"),
}
LENGTHS = {"short": 0.55, "default": 1.0, "long": 1.6}
LANG_RULE = {"pa": "ਸਿਰਫ਼ ਗੁਰਮੁਖੀ, ਕੋਈ ਹਿੰਦੀ/ਅੰਗਰੇਜ਼ੀ ਨਹੀਂ।", "en": "Write the whole dialogue in natural spoken English.",
             "hi": "पूरी बातचीत सरल बोलचाल की हिन्दी (देवनागरी) में लिखें।"}
NAMES = {"pa": {"A": "ਹਰਪ੍ਰੀਤ", "B": "ਸਿਮਰਨ"}, "en": {"A": "Harpreet", "B": "Simran"}, "hi": {"A": "हरप्रीत", "B": "सिमरन"}}
CUES = {"pa": {"laugh": "ਹਾ ਹਾ! ", "surprised": "ਵਾਹ! "}, "en": {"laugh": "Ha ha! ", "surprised": "Wow! "},
        "hi": {"laugh": "हा हा! ", "surprised": "वाह! "}}
_SCRIPT = {"pa": re.compile(r"[਀-੿]"), "en": re.compile(r"[A-Za-z]"), "hi": re.compile(r"[ऀ-ॿ]")}
# no-AI conversation: fixed, honest reactions between the sources' own sentences
NO_AI = {
    "pa": {"hello": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ ਜੀ! ਅੱਜ ਅਸੀਂ '{name}' ਦੇ ਸਰੋਤਾਂ ਵਿੱਚੋਂ ਮੁੱਖ ਗੱਲਾਂ ਸੁਣਾਂਗੇ।",
           "react": ["ਅੱਛਾ, ਹੋਰ ਦੱਸੋ।", "ਇਹ ਗੱਲ ਧਿਆਨ ਦੇਣ ਵਾਲੀ ਹੈ।", "ਫਿਰ ਅੱਗੇ ਕੀ ਲਿਖਿਆ ਹੈ?", "ਸਮਝ ਗਈ।"],
           "bye": "ਸਰੋਤਾਂ ਦੀਆਂ ਇਹ ਮੁੱਖ ਗੱਲਾਂ ਸਨ। ਸੁਣਨ ਲਈ ਧੰਨਵਾਦ ਜੀ।"},
    "en": {"hello": "Hello and welcome! Today we read the key points from the sources about '{name}'.",
           "react": ["I see, go on.", "That is worth noting.", "What do the sources say next?", "Got it."],
           "bye": "Those were the key points from the sources. Thank you for listening."},
    "hi": {"hello": "नमस्ते! आज हम '{name}' के स्रोतों से मुख्य बातें सुनेंगे।",
           "react": ["अच्छा, आगे बताइए।", "यह बात ध्यान देने वाली है।", "आगे क्या लिखा है?", "समझ गई।"],
           "bye": "स्रोतों की ये मुख्य बातें थीं। सुनने के लिए धन्यवाद।"},
}
_EXAMPLE = ('{"turns": [{"speaker":"ਸਿਮਰਨ","tone":"curious","text":"ਹਰਪ੍ਰੀਤ ਜੀ, ਇਹ ਮੋਰਚਾ ਆਖ਼ਿਰ ਸ਼ੁਰੂ ਕਿਵੇਂ ਹੋਇਆ?"},'
            '{"speaker":"ਹਰਪ੍ਰੀਤ","tone":"serious","text":"ਦੇਖੋ, ਗੱਲ 1921 ਦੀ ਹੈ। ਮਹੰਤ ਨੇ ਕਮੇਟੀ ਦੇ ਕਾਗ਼ਜ਼ ਹੀ ਸਾੜ ਦਿੱਤੇ।"},'
            '{"speaker":"ਸਿਮਰਨ","tone":"sarcastic","text":"ਵਾਹ! ਸੇਵਾਦਾਰ ਨੇ ਸੇਵਾ ਖ਼ੂਬ ਕੀਤੀ।"}]}')
_G = re.compile(r"[਀-੿]")


# ── 1. facts ────────────────────────────────────────────────────────────────
def extract_facts(nb: Notebook, focus: str = "", n: int = 10, brain: str = "auto") -> list[dict]:
    if brain == "offline":
        return offline_facts(nb, focus, n)
    ctx = nb.overview_text(6500)
    if focus:
        ctx = "\n\n".join(f"[{nb._ref(c)}] {c['text']}" for c in nb.retrieve(focus, 8)) or ctx
    d = _brain_ask_json(f"ਹੇਠਲੇ ਹਵਾਲਿਆਂ ਵਿੱਚੋਂ {n} ਮੁੱਖ ਤੱਥ ਕੱਢੋ। ਹਰ ਤੱਥ ਇੱਕ ਸਾਦਾ, ਪੂਰਾ ਗੁਰਮੁਖੀ ਵਾਕ ਹੋਵੇ ਅਤੇ ਨਾਲ ਹਵਾਲਾ [Sx p.N]। "
                        "ਅਧੂਰੇ ਜਾਂ ਟੁੱਟੇ ਵਾਕ ਨਾ ਲਓ।\nJSON: {\"facts\": [{\"fact\": \"...\", \"ref\": \"S1 p.3\"}]}\n\n" + ctx,
                        brain=brain, max_tokens=1500)
    facts = (d or {}).get("facts", []) if isinstance(d, dict) else []
    if not facts:
        return offline_facts(nb, focus, n)
    out = []
    for f in facts:
        if isinstance(f, dict) and f.get("fact"):
            out.append({"fact": str(f["fact"]).strip(), "ref": str(f.get("ref", "")).strip()})
        elif isinstance(f, str) and f.strip():
            out.append({"fact": f.strip(), "ref": ""})
    return out[:n]


def offline_facts(nb: Notebook, focus: str = "", n: int = 10) -> list[dict]:
    """No-AI facts: the sources' most central sentences, in their own words."""
    import notebook_plus
    ks = sorted(notebook_plus.key_sentences(nb, n, focus), key=lambda s: s["i"])
    return [{"fact": s["text"], "ref": s["ref"], "offline": True} for s in ks]


def offline_script(nb: Notebook, facts: list[dict], fmt: str = "deep_dive", lang: str = "pa") -> dict:
    """No-AI 'conversation': host B greets and reacts with fixed lines, host A reads each source sentence."""
    t = NO_AI.get(lang, NO_AI["pa"])
    nm = NAMES.get(lang, NAMES["pa"])
    turns = [{"host": "B", "speaker": nm["B"], "tone": "warm", "text": t["hello"].format(name=nb.name)}]
    for i, f in enumerate(facts):
        turns.append({"host": "A", "speaker": nm["A"], "tone": "serious", "text": f["fact"]})
        if i < len(facts) - 1:
            turns.append({"host": "B", "speaker": nm["B"], "tone": "curious", "text": t["react"][i % len(t["react"])]})
    turns.append({"host": "B", "speaker": nm["B"], "tone": "warm", "text": t["bye"]})
    return {"title": nb.name, "format": fmt, "turns": turns, "facts": facts, "brain": "no AI", "lang": lang,
            "honest_note": "no text model: the hosts read the sources' key sentences with fixed reactions",
            "created": datetime.now().strftime("%Y-%m-%d %H:%M")}


# ── 2. script ───────────────────────────────────────────────────────────────
def write_script(nb: Notebook, facts: list[dict], fmt: str = "deep_dive", focus: str = "", brain: str = "auto",
                 length: str = "default", lang: str = "pa", audience: str = "") -> dict:
    if brain == "offline" or (facts and all(f.get("offline") for f in facts)):
        return offline_script(nb, facts, fmt, lang)
    base, style = FORMATS.get(fmt, FORMATS["deep_dive"])
    turns_n = f"{max(4, round(base * LENGTHS.get(length, 1.0)))} ਵਾਰੀਆਂ"
    nm = NAMES.get(lang, NAMES["pa"])
    fl = "\n".join(f"- {f['fact']} {f['ref']}".strip() for f in facts)
    prompt = (f"ਤੁਸੀਂ ਪੰਜਾਬੀ ਪੌਡਕਾਸਟ ਲੇਖਕ ਹੋ। ਦੋ ਹੋਸਟ: {HOSTS['A']['name']} ({HOSTS['A']['role']}) ਅਤੇ {HOSTS['B']['name']} ({HOSTS['B']['role']})। "
              f"ਵਿਸ਼ਾ: '{nb.name}'{(' — ਖ਼ਾਸ ਧਿਆਨ: ' + focus) if focus else ''}। ਹੇਠਲੇ ਤੱਥਾਂ 'ਤੇ {turns_n} ਦੀ ਅਸਲ ਗੱਲਬਾਤ ਲਿਖੋ। {style} "
              "ਹਰ ਵਾਰੀ ਪਿਛਲੀ ਵਾਰੀ ਦਾ ਜਵਾਬ ਹੋਵੇ; ਤੱਥਾਂ ਦੇ ਵਾਕ ਹੂ-ਬ-ਹੂ ਨਾ ਨਕਲ ਕਰੋ, ਬੋਲਚਾਲ ਦੀ ਪੰਜਾਬੀ ਵਰਤੋ; ਹਰ ਵਾਰੀ 1-3 ਵਾਕ। "
              "tone: serious|curious|laugh|sarcastic|warm|surprised — ਦੁਖਦਾਈ ਜਾਂ ਗੰਭੀਰ ਗੱਲ 'ਤੇ laugh ਕਦੇ ਨਹੀਂ। "
              + LANG_RULE.get(lang, LANG_RULE["pa"]) + " "
              + (f"ਹੋਸਟਾਂ ਦੇ ਨਾਂ: {nm['A']} ਅਤੇ {nm['B']}। " if lang != "pa" else "")
              + (f"ਸਰੋਤੇ: {audience} — ਉਹਨਾਂ ਦੇ ਪੱਧਰ ਮੁਤਾਬਕ ਸਮਝਾਓ। " if audience else "") +
              "ਪਹਿਲੀ ਵਾਰੀ ਵਿੱਚ ਸਰੋਤਿਆਂ ਨੂੰ ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ ਕਹਿ ਕੇ ਵਿਸ਼ਾ ਦੱਸੋ। ਉਦਾਹਰਣ ਢੰਗ (3 ਵਾਰੀਆਂ): " + _EXAMPLE +
              "\n\nਤੱਥ:\n" + fl + "\n\nJSON: {\"title\": \"...\", \"turns\": [{\"speaker\": \"...\", \"tone\": \"...\", \"text\": \"...\"}]}")
    d = _brain_ask_json(prompt, brain=brain, max_tokens=int(3000 * max(1.0, LENGTHS.get(length, 1.0))))
    turns = []
    script_re = _SCRIPT.get(lang, _G)
    for t in (d or {}).get("turns", []) if isinstance(d, dict) else []:
        sp = str(t.get("speaker", "")).strip()
        host = ("A" if (nm["A"] in sp or HOSTS["A"]["name"] in sp) else
                "B" if (nm["B"] in sp or HOSTS["B"]["name"] in sp) else ("A" if len(turns) % 2 else "B"))
        text = str(t.get("text", "")).strip()
        if text and script_re.search(text):
            turns.append({"host": host, "speaker": nm[host], "tone": str(t.get("tone", "neutral")).lower(), "text": text})
    if len(turns) < 4:
        if brain in ("auto", "qwythos"):           # no usable model answer → the honest no-AI version
            return offline_script(nb, offline_facts(nb, focus), fmt, lang)
        raise RuntimeError(f"{brain} produced only {len(turns)} usable turns")
    from virasat_brain import LAST_BACKEND
    return {"title": (d or {}).get("title") or nb.name, "format": fmt, "turns": turns, "facts": facts, "lang": lang,
            "length": length, "audience": audience,
            "brain": LAST_BACKEND.get("name") or brain, "created": datetime.now().strftime("%Y-%m-%d %H:%M")}


# ── 3. voices (Free-First: Gemini Native 2-Host Podcast → Local IndicF5 / Warm MMS) ──
def _gemini_key_or_none() -> str | None:
    try:
        return Narrator._gemini_key()
    except Exception:
        return None


def _synth_gemini_podcast_chunk(turns: list[dict], out_wav: Path, lang: str = "pa") -> str:
    """Native Gemini 2-Speaker Podcast TTS (`multiSpeakerVoiceConfig`):
    Generates BOTH hosts (Charon male + Leda female) with natural pacing, warmth & banter
    in ONE single free-tier API call!"""
    import base64, urllib.request, urllib.error, wave
    key = _gemini_key_or_none()
    if not key:
        raise RuntimeError("no Gemini key")
    lang_label = {"pa": "Gurmukhi Punjabi", "en": "natural English", "hi": "Hindi"}.get(lang, "Gurmukhi Punjabi")
    lines = []
    for t in turns:
        sp = "Harpreet" if t.get("host") == "A" else "Simran"
        tone = t.get("tone", "neutral")
        cue = f"({tone}) " if tone and tone not in ("neutral", "serious") else ""
        lines.append(f"{sp}: {cue}{t['text']}")
    prompt = (
        f"TTS the following natural, warm, engaging two-host podcast conversation in crystal-clear {lang_label}. "
        "Harpreet speaks with calm, resonant authority and warmth; Simran speaks with lively curiosity, natural "
        "expressiveness, and conversational flow. Keep both voices full, open, and clear—never whisper. "
        "Do not read speaker names or stage directions aloud.\n\n" + "\n".join(lines)
    )
    models = ("gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts", "gemini-3.1-flash-tts-preview")
    last_err = None
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "multiSpeakerVoiceConfig": {
                        "speakerVoiceConfigs": [
                            {"speaker": "Harpreet", "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": HOSTS["A"]["gemini_voice"]}}},
                            {"speaker": "Simran", "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": HOSTS["B"]["gemini_voice"]}}},
                        ]
                    }
                },
            },
        }
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=240) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
            pcm = base64.b64decode(part["data"])
            mime = part.get("mimeType", "")
            m = re.search(r"rate=(\d+)", mime)
            rate = int(m.group(1)) if m else 24000
            raw = out_wav.with_suffix(".raw.wav")
            with wave.open(str(raw), "wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(rate); wf.writeframes(pcm)
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw), "-ar", "44100", "-ac", "1", str(out_wav)],
                           check=True, timeout=120)
            raw.unlink(missing_ok=True)
            return f"gemini_podcast:{model}"
        except urllib.error.HTTPError as e:
            last_err = f"{model}: HTTP {e.code} {e.read().decode(errors='ignore')[:200]}"
            continue
        except Exception as e:
            last_err = f"{model}: {e}"
            continue
    raise RuntimeError(f"Gemini multi-speaker failed: {last_err}")


def _master_podcast_with_sting(voice_wav: Path, out_mp3: Path, add_sting: bool = True) -> None:
    """Add subtle clean-room Virasat intro/outro Swar Mandal+Tanpura sting & broadcast -16 LUFS master."""
    if not add_sting:
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(voice_wav),
                        "-af", "highpass=f=65,loudnorm=I=-16:TP=-1.5:LRA=10",
                        "-codec:a", "libmp3lame", "-b:a", "192k", str(out_mp3)], check=True, timeout=180)
        return
    try:
        import numpy as np, soundfile as sf
        import instrument_engine as ie, sur
        sr = 44100
        v, vsr = sf.read(str(voice_wav), dtype="float32")
        if v.ndim > 1:
            v = v.mean(axis=1)
        if vsr != sr:
            tmp44 = voice_wav.with_suffix(".44k.wav")
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(voice_wav), "-ar", str(sr), "-ac", "1", str(tmp44)],
                           check=True, timeout=120)
            v, _ = sf.read(str(tmp44), dtype="float32")
            tmp44.unlink(missing_ok=True)
        vp = float(np.max(np.abs(v))) or 1.0
        v = (v / vp) * 0.86
        intro_s, outro_s = 1.6, 2.2
        total_n = int((intro_s + outro_s) * sr) + len(v)
        mix = np.zeros((total_n, 2), dtype=np.float64)
        i0 = int(intro_s * sr)
        mix[i0:i0 + len(v), 0] += v
        mix[i0:i0 + len(v), 1] += v
        # Gentle clean-room Raag Yaman Swar Mandal intro & closing chime (zero intrusion during speech!)
        pm = ie.PhysicalModels()
        sa = sur.from_note("C#", 3)
        sm_in = pm.swarmandal(sa=sa, raag="Yaman", direction="up", step_ms=145.0, loop_after=3.0, velocity=0.42)
        n_in = min(len(sm_in), int(3.2 * sr), total_n)
        fade_in_out = np.ones(n_in)
        fade_in_out[-int(min(n_in, 1.4 * sr)):] = np.linspace(1.0, 0.0, int(min(n_in, 1.4 * sr)))
        mix[:n_in, :] += sm_in[:n_in, :] * 0.24 * fade_in_out[:, None]
        sm_out = pm.swarmandal(sa=sa, raag="Yaman", direction="down", step_ms=160.0, loop_after=3.0, velocity=0.40)
        o_start = max(0, i0 + len(v) - int(0.4 * sr))
        n_out = min(len(sm_out), total_n - o_start)
        if n_out > 0:
            fo = np.linspace(1.0, 0.0, n_out)
            mix[o_start:o_start + n_out, :] += sm_out[:n_out, :] * 0.24 * fo[:, None]
        pre = voice_wav.with_suffix(".mix.wav")
        sf.write(str(pre), np.clip(mix, -0.98, 0.98).astype(np.float32), sr, subtype="PCM_16")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(pre),
                        "-af", "highpass=f=55,loudnorm=I=-16:TP=-1.5:LRA=10",
                        "-codec:a", "libmp3lame", "-b:a", "192k", str(out_mp3)], check=True, timeout=180)
        pre.unlink(missing_ok=True)
    except Exception:
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(voice_wav),
                        "-af", "highpass=f=65,loudnorm=I=-16:TP=-1.5:LRA=10",
                        "-codec:a", "libmp3lame", "-b:a", "192k", str(out_mp3)], check=True, timeout=180)


def record_mic_question(seconds: float = 5.5, lang: str = "pa") -> str:
    """Live Mic 'Join the Conversation' (100% free local mic + local STT):
    Records a short listener question from Mac microphone and transcribes it."""
    import tempfile
    import numpy as np, soundfile as sf, sounddevice as sd
    sr = 16000
    rec = sd.rec(int(seconds * sr), samplerate=sr, channels=1, dtype="float32")
    sd.wait()
    with tempfile.NamedTemporaryFile(prefix="amrit_join_", suffix=".wav", delete=False) as tf:
        wav_path = Path(tf.name)
    try:
        sf.write(str(wav_path), rec, sr, subtype="PCM_16")
        import media_lab as ml
        res = ml.transcribe(str(wav_path), lang=lang)
        return (res.get("text") or "").strip()
    finally:
        wav_path.unlink(missing_ok=True)


class HostVoices:
    def __init__(self, engine: str = "mms_local", indicf5_refs: dict | None = None, lang: str = "pa"):
        self.lang = lang
        if engine == "auto":
            engine = "gemini" if _gemini_key_or_none() else "mms_local"
        if lang == "hi" and engine == "mms_local":
            engine = "gtts"                         # MMS Hindi needs extra romanisation; gTTS (online) → MMS fallback
        self.engine = engine
        self.nar_a = Narrator(engine if engine in ("mms_local", "gtts", "edge", "gemini", "omnivoice") else "mms_local",
                              probe=False, lang=lang, voice=HOSTS["A"]["gemini_voice"] if engine == "gemini" else None)
        self.nar_b = Narrator(engine if engine in ("mms_local", "gtts", "edge", "gemini", "omnivoice") else "mms_local",
                              probe=False, lang=lang, voice=HOSTS["B"]["gemini_voice"] if engine == "gemini" else None)
        self.nar = self.nar_a
        self.indicf5 = None
        if engine == "indicf5" and lang == "pa":
            try:
                from indicf5_engine import IndicF5Engine     # optional, see indicf5_test.py
                self.indicf5 = IndicF5Engine(refs=indicf5_refs or {})
            except Exception as e:
                print(f"[voices] IndicF5 unavailable ({e}) — using MMS for both hosts")
                self.engine = "mms_local"

    def render_turn(self, turn: dict, out_wav: Path) -> str:
        host = HOSTS[turn["host"]]
        tempo_m, pitch_add, cue = TONE_NUDGE.get(turn.get("tone", "neutral"), TONE_NUDGE["neutral"])
        cue = CUES.get(self.lang, CUES["pa"]).get(turn.get("tone", ""), "") if cue else ""
        text = (cue + turn["text"]) if cue and not turn["text"].startswith(cue.strip()) else turn["text"]
        raw = out_wav.with_suffix(".raw.wav")
        if self.indicf5:
            used = self.indicf5.synth(text, host=turn["host"], tone=turn.get("tone", "neutral"), out_wav=raw)
        elif self.engine == "gemini":
            nar = self.nar_a if turn["host"] == "A" else self.nar_b
            used = nar.synth(text, raw)
            # Native Gemini voices (Charon & Leda) are already distinct & expressive — NO robotic pitch shift!
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw),
                            "-af", "highpass=f=70,dynaudnorm=f=200:g=7", "-ac", "1", "-ar", "24000", str(out_wav)],
                           check=True, timeout=120)
            raw.unlink(missing_ok=True)
            return used
        else:
            used = self.nar.synth(text, raw)
        pitch = host["pitch_st"] + pitch_add
        tempo = max(0.6, min(1.6, host["tempo"] * tempo_m))
        ratio = 2 ** (pitch / 12)
        # Warm vocal EQ polish on local MMS/gTTS so even 100% offline voices sound much richer
        af = (f"asetrate=24000*{ratio:.5f},atempo={max(0.5, min(2.0, tempo / ratio)):.4f},aresample=24000,"
              "highpass=f=85,equalizer=f=260:t=q:w=1.2:g=2.5,equalizer=f=3200:t=q:w=1.5:g=-2.0,dynaudnorm=f=200:g=7")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw), "-af", af, "-ac", "1", "-ar", "24000", str(out_wav)],
                       check=True, timeout=120)
        raw.unlink(missing_ok=True)
        return used


# ── 4. produce ──────────────────────────────────────────────────────────────
def produce(nb: Notebook, fmt: str = "deep_dive", focus: str = "", brain: str = "auto", engine: str = "auto",
            autoplay: bool = True, progress=None, length: str = "default", lang: str = "pa", audience: str = "") -> dict:
    out_dir = nb.dir / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if engine == "auto" and brain == "offline":
        engine = "mms_local"
    if progress: progress(5, "ਤੱਥ ਕੱਢ ਰਿਹਾ ਹਾਂ…")
    facts = extract_facts(nb, focus=focus, brain=brain)
    if not facts:
        raise RuntimeError("no facts extracted — is the notebook empty or the brain down?")
    if progress: progress(25, "ਗੱਲਬਾਤ ਲਿਖ ਰਿਹਾ ਹਾਂ…")
    script = write_script(nb, facts, fmt=fmt, focus=focus, brain=brain, length=length, lang=lang, audience=audience)
    stem = f"audio_overview_{fmt}" + (f"_{length}" if length != "default" else "") + (f"_{lang}" if lang != "pa" else "")
    (out_dir / f"{stem}.json").write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / f"{stem}.md").write_text(_script_md(nb, script), encoding="utf-8")
    if progress: progress(40, "ਆਵਾਜ਼ਾਂ ਬਣਾ ਰਿਹਾ ਹਾਂ…")
    mp3, seconds, engines = render(script, out_dir / f"{stem}.mp3", engine=engine, progress=progress, lang=lang)
    script.update({"mp3": str(mp3), "seconds": seconds, "voices": engines, "build_seconds": round(time.time() - t0, 1)})
    (out_dir / f"{stem}.json").write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
    if autoplay:
        _open_and_play(mp3)
    return script


def render(script: dict, out_mp3: Path, engine: str = "auto", progress=None, lang: str = "pa") -> tuple[Path, float, dict]:
    work = out_mp3.parent / f"_{out_mp3.stem}_turns"
    work.mkdir(exist_ok=True)
    eff_engine = engine
    if eff_engine == "auto":
        eff_engine = "gemini_podcast" if (_gemini_key_or_none() and script.get("brain") != "no AI") else "mms_local"

    # FAST FREE-TIER PATH: Native Gemini Multi-Speaker Podcast (1 API call per 10 turns — real Charon + Leda!)
    if eff_engine == "gemini_podcast":
        try:
            turns = script["turns"]
            chunk_sz = 10
            chunks = [turns[i:i + chunk_sz] for i in range(0, len(turns), chunk_sz)]
            part_wavs = []
            used_model = "gemini_podcast"
            for ci, ch in enumerate(chunks, 1):
                ckey = hashlib.sha1(json.dumps(ch, ensure_ascii=False).encode("utf-8")).hexdigest()[:10]
                cw = work / f"pod_{ci:02d}_{ckey}.wav"
                if not cw.exists():
                    if progress: progress(42 + int(42 * (ci - 1) / len(chunks)), f"🎙 ਅਸਲੀ 2-ਹੋਸਟ ਪੌਡਕਾਸਟ ਭਾਗ {ci}/{len(chunks)}…")
                    used_model = _synth_gemini_podcast_chunk(ch, cw, lang=lang)
                part_wavs.append(cw)
            if progress: progress(88, "🎛 ਸਟੂਡੀਓ ਮਾਸਟਰਿੰਗ (Virasat intro/outro)…")
            joined = work / "_pod_joined.wav"
            if len(part_wavs) == 1:
                joined = part_wavs[0]
            else:
                gap = work / "_pod_gap.wav"; _silence(gap, 0.35)
                lst = work / "_pod_concat.txt"
                lines = []
                for idx, pw in enumerate(part_wavs):
                    lines.append(f"file '{pw}'\n")
                    if idx < len(part_wavs) - 1:
                        lines.append(f"file '{gap}'\n")
                lst.write_text("".join(lines), encoding="utf-8")
                subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                                "-ar", "44100", "-ac", "1", str(joined)], check=True, timeout=180)
            _master_podcast_with_sting(joined, out_mp3, add_sting=True)
            if progress: progress(100, "✅ ਪੌਡਕਾਸਟ ਤਿਆਰ")
            return out_mp3, round(_dur(out_mp3), 1), {
                "engine": used_model, "lang": lang,
                "hostA": f"Gemini {HOSTS['A']['gemini_voice']}", "hostB": f"Gemini {HOSTS['B']['gemini_voice']}",
            }
        except Exception as e:
            print(f"[audio_overview] Gemini podcast unavailable ({e}) — falling back to local free voices")
            eff_engine = "mms_local"

    voices = HostVoices(eff_engine, lang=lang)
    gap = work / "_gap.wav"; _silence(gap, 0.36)
    wavs, used = [], {}
    n = len(script["turns"])
    for i, t in enumerate(script["turns"], 1):
        key = hashlib.sha1(f"{t['host']}|{t.get('tone')}|{t['text']}|{voices.engine}|{lang}".encode("utf-8")).hexdigest()[:10]
        w = work / f"t{i:02d}_{t['host']}_{key}.wav"     # same text → resume; new text → new audio
        if not w.exists():
            used[w.name] = voices.render_turn(t, w)
        wavs.append(w)
        if progress: progress(40 + int(55 * i / n), f"ਵਾਰੀ {i}/{n} ({t['speaker']})")
    _concat(wavs, out_mp3, gap)
    b_desc = f"Gemini {HOSTS['B']['gemini_voice']}" if voices.engine == "gemini" else f"{voices.engine} +3st"
    return out_mp3, round(_dur(out_mp3), 1), {"engine": voices.engine, "lang": lang, "hostA": voices.engine, "hostB": b_desc}


def ask_hosts(nb: Notebook, question: str, brain: str = "auto", engine: str = "auto", autoplay: bool = True,
              lang: str = "pa") -> dict:
    """'Join the conversation': the hosts answer a listener's question in 3-4 turns.
    Falls back cleanly to an honest no-AI extractive exchange when no model answers or brain == 'offline'."""
    if engine == "auto" and brain == "offline":
        engine = "mms_local"
    out_dir = nb.dir / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    prev = out_dir / "audio_overview_deep_dive.json"
    facts = json.loads(prev.read_text(encoding="utf-8")).get("facts", []) if prev.exists() else extract_facts(nb, focus=question, brain=brain)
    hits = nb.retrieve(question, 4)
    ctx = "\n".join(f"- [{nb._ref(c)}] {c['text'][:300]}" for c in hits)
    nm = NAMES.get(lang, NAMES["pa"])
    turns = []
    used_brain = brain
    if brain != "offline":
        d = _brain_ask_json(f"ਪੌਡਕਾਸਟ ਦੇ ਦੋ ਹੋਸਟ {nm['A']} ਅਤੇ {nm['B']} ਨੂੰ ਇੱਕ ਸਰੋਤੇ ਨੇ ਸਵਾਲ ਪੁੱਛਿਆ: '{question}'। "
                            f"ਹੇਠਲੇ ਹਵਾਲਿਆਂ ਦੇ ਆਧਾਰ 'ਤੇ 4 ਵਾਰੀਆਂ ਲਿਖੋ: {nm['B']} ਸਰੋਤੇ ਦਾ ਧੰਨਵਾਦ ਕਰਕੇ ਸਵਾਲ ਦੁਹਰਾਵੇ, "
                            f"{nm['A']} ਜਵਾਬ ਦੇਵੇ, {nm['B']} ਪ੍ਰਤੀਕਿਰਿਆ, {nm['A']} ਸਿੱਟਾ। "
                            f"ਜੇ ਹਵਾਲਿਆਂ ਵਿੱਚ ਜਵਾਬ ਨਹੀਂ ਤਾਂ ਇਮਾਨਦਾਰੀ ਨਾਲ ਕਹੋ। {LANG_RULE.get(lang, LANG_RULE['pa'])} tone ਦਿਓ।\n"
                            "JSON: {\"turns\": [{\"speaker\": \"...\", \"tone\": \"...\", \"text\": \"...\"}]}\n\nਹਵਾਲੇ:\n" + ctx,
                            brain=brain, max_tokens=1200)
        for t in (d or {}).get("turns", []) if isinstance(d, dict) else []:
            sp = str(t.get("speaker", ""))
            host = "A" if (nm["A"] in sp or HOSTS["A"]["name"] in sp) else "B"
            if str(t.get("text", "")).strip():
                turns.append({"host": host, "speaker": nm[host], "tone": str(t.get("tone", "neutral")).lower(),
                              "text": str(t["text"]).strip()})
        if turns:
            from virasat_brain import LAST_BACKEND
            used_brain = LAST_BACKEND.get("name") or brain
    if not turns:
        # Honest no-AI fallback: hosts read the matching source sentences directly
        used_brain = "no AI"
        ext = nb.extractive_answer(question, hits, max_sents=2)
        if lang == "en":
            turns.append({"host": "B", "speaker": nm["B"], "tone": "curious",
                          "text": f"A listener asks: {question}. What do our sources say?"})
            if ext:
                for e in ext:
                    turns.append({"host": "A", "speaker": nm["A"], "tone": "serious", "text": e["text"]})
                turns.append({"host": "B", "speaker": nm["B"], "tone": "warm",
                              "text": f"That comes directly from {ext[0]['ref']}. Thank you for asking!"})
            else:
                turns.append({"host": "A", "speaker": nm["A"], "tone": "serious",
                              "text": "Our current sources do not directly mention an answer to that question."})
        elif lang == "hi":
            turns.append({"host": "B", "speaker": nm["B"], "tone": "curious",
                          "text": f"श्रोता का सवाल है: {question}। हमारे स्रोत क्या कहते हैं?"})
            if ext:
                for e in ext:
                    turns.append({"host": "A", "speaker": nm["A"], "tone": "serious", "text": e["text"]})
                turns.append({"host": "B", "speaker": nm["B"], "tone": "warm",
                              "text": f"यह सीधे {ext[0]['ref']} से लिया गया है। सवाल पूछने के लिए धन्यवाद!"})
            else:
                turns.append({"host": "A", "speaker": nm["A"], "tone": "serious",
                              "text": "हमारे वर्तमान स्रोतों में इस सवाल का सीधा उत्तर नहीं मिला।"})
        else:
            turns.append({"host": "B", "speaker": nm["B"], "tone": "curious",
                          "text": f"ਸਰੋਤੇ ਦਾ ਸਵਾਲ ਹੈ: {question}। ਸਾਡੇ ਸਰੋਤ ਇਸ ਬਾਰੇ ਕੀ ਦੱਸਦੇ ਹਨ?"})
            if ext:
                for e in ext:
                    turns.append({"host": "A", "speaker": nm["A"], "tone": "serious", "text": e["text"]})
                turns.append({"host": "B", "speaker": nm["B"], "tone": "warm",
                              "text": f"ਇਹ ਸਿੱਧਾ {ext[0]['ref']} ਵਿੱਚੋਂ ਹੈ। ਸਵਾਲ ਪੁੱਛਣ ਲਈ ਧੰਨਵਾਦ ਜੀ!"})
            else:
                turns.append({"host": "A", "speaker": nm["A"], "tone": "serious",
                              "text": "ਸਾਡੇ ਮੌਜੂਦਾ ਸਰੋਤਾਂ ਵਿੱਚ ਇਸ ਸਵਾਲ ਦਾ ਸਿੱਧਾ ਜਵਾਬ ਨਹੀਂ ਮਿਲਿਆ।"})
    script = {"title": f"ਸਰੋਤੇ ਦਾ ਸਵਾਲ: {question}", "format": "follow_up", "turns": turns, "facts": facts,
              "brain": used_brain, "lang": lang, "created": datetime.now().strftime("%Y-%m-%d %H:%M")}
    stem = f"audio_followup_{int(time.time())}"
    mp3, seconds, engines = render(script, out_dir / f"{stem}.mp3", engine=engine, lang=lang)
    script.update({"mp3": str(mp3), "seconds": seconds, "voices": engines})
    (out_dir / f"{stem}.json").write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / f"{stem}.md").write_text(_script_md(nb, script), encoding="utf-8")
    if autoplay:
        _open_and_play(mp3)
    return script


def _script_md(nb: Notebook, script: dict) -> str:
    v = script.get("voices") or {}
    note = (" · NO AI: the hosts read the sources' key sentences with fixed reactions" if script.get("brain") == "no AI" else "")
    L = [f"# 🎙️ {script.get('title', nb.name)}", "",
         f"> {script.get('format')} · {script.get('length', 'default')} · {script.get('lang', 'pa')} · draft by "
         f"{script.get('brain')} on {script.get('created')} · voices: {v.get('engine', 'MMS')} ×2{note}. "
         "Tone tags drive tempo/pitch only — no real emotional prosody.", "", "## ਤੱਥ (grounding)"]
    L += [f"- {f.get('fact','')} {f.get('ref','')}".rstrip() for f in script.get("facts", [])]
    L += ["", "## ਗੱਲਬਾਤ"]
    L += [f"**{t['speaker']}** *({t['tone']})*: {t['text']}" for t in script["turns"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("produce", "ask"):
        print(__doc__); sys.exit(0)
    nb = Notebook(a[1])
    brain = next((x.split("=", 1)[1] for x in a if x.startswith("--brain=")), "auto")
    engine = "indicf5" if "--engine=indicf5" in a else "mms_local"
    if a[0] == "produce":
        opt = lambda k, d: next((x.split("=", 1)[1] for x in a if x.startswith(f"--{k}=")), d)   # noqa: E731
        s = produce(nb, fmt=opt("format", "deep_dive"), focus=opt("focus", ""), brain=brain, engine=engine,
                    autoplay="--no-play" not in a, progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True),
                    length=opt("length", "default"), lang=opt("lang", "pa"), audience=opt("audience", ""))
        print(json.dumps({k: s[k] for k in ("title", "format", "mp3", "seconds", "voices", "build_seconds")}, ensure_ascii=False, indent=1))
        for t in s["turns"]:
            print(f"  {t['speaker']} ({t['tone']}): {t['text']}")
    else:
        s = ask_hosts(nb, " ".join(x for x in a[2:] if not x.startswith("--")), brain=brain, engine=engine, autoplay="--no-play" not in a)
        print(s["mp3"], s["seconds"], "s")
        for t in s["turns"]:
            print(f"  {t['speaker']} ({t['tone']}): {t['text']}")
