# -*- coding: utf-8 -*-
"""
fake_notebook.py — test helpers for the Notebook: a sample Punjabi text, a fake text model that answers by the JSON
shape each prompt asks for (and records the prompts), and fake voices that write short tones.
Used by tools/test_notebook_plus.py and tools/test_gui_notebook.py.
"""
from __future__ import annotations

import re

import numpy as np
import soundfile as sf
import virasat_brain

SAMPLE = """ਹਾਰਮੋਨੀਅਮ ਦਾ ਇਤਿਹਾਸ

ਹਾਰਮੋਨੀਅਮ 1840 ਵਿੱਚ ਪੈਰਿਸ ਵਿੱਚ ਅਲੈਗਜ਼ੈਂਡਰ ਡੇਬੇਨ ਨੇ ਪੇਟੈਂਟ ਕਰਵਾਇਆ ਸੀ। ਉਸ ਹਾਰਮੋਨੀਅਮ ਨੂੰ ਪੈਰਾਂ ਨਾਲ ਹਵਾ ਦਿੱਤੀ ਜਾਂਦੀ ਸੀ। ਭਾਰਤ ਵਿੱਚ ਹੱਥ ਨਾਲ ਹਵਾ ਦੇਣ ਵਾਲਾ ਹਾਰਮੋਨੀਅਮ 1875 ਵਿੱਚ ਕਲਕੱਤੇ ਵਿੱਚ ਦੁਆਰਕਾਨਾਥ ਘੋਸ਼ ਨੇ ਬਣਾਇਆ। ਇਸ ਨਾਲ ਗਾਇਕ ਜ਼ਮੀਨ ਉੱਤੇ ਬੈਠ ਕੇ ਵਜਾ ਸਕਦੇ ਸਨ।

ਕੀਰਤਨ ਵਿੱਚ ਹਾਰਮੋਨੀਅਮ ਛੇਤੀ ਹੀ ਆਮ ਹੋ ਗਿਆ। ਪਹਿਲਾਂ ਕੀਰਤਨ ਰਬਾਬ, ਸਾਰੰਦਾ ਅਤੇ ਤਾਊਸ ਵਰਗੇ ਤੰਤੀ ਸਾਜ਼ਾਂ ਨਾਲ ਹੁੰਦਾ ਸੀ। ਤੰਤੀ ਸਾਜ਼ ਮੀਂਡ ਅਤੇ ਸੁਰਾਂ ਦੇ ਬਾਰੀਕ ਫ਼ਰਕ ਦਿਖਾ ਸਕਦੇ ਹਨ।

ਗ੍ਰਾਮੋਫ਼ੋਨ 1887 ਵਿੱਚ ਐਮਿਲ ਬਰਲਿਨਰ ਨੇ ਬਣਾਇਆ। ਭਾਰਤ ਵਿੱਚ ਪਹਿਲੀਆਂ ਰਿਕਾਰਡਿੰਗਾਂ 1902 ਵਿੱਚ ਕਲਕੱਤੇ ਵਿੱਚ ਹੋਈਆਂ। ਉਹ ਰਿਕਾਰਡ 78 ਚੱਕਰ ਪ੍ਰਤੀ ਮਿੰਟ ਤੇ ਘੁੰਮਦੇ ਸਨ ਅਤੇ ਸ਼ੈਲਕ ਦੇ ਬਣੇ ਹੁੰਦੇ ਸਨ।

ਸ਼ੈਲਕ ਦੇ ਰਿਕਾਰਡ ਛੇਤੀ ਟੁੱਟ ਜਾਂਦੇ ਸਨ ਅਤੇ ਉਹਨਾਂ ਉੱਤੇ ਤਿੜਕ ਅਤੇ ਸ਼ੋਰ ਆ ਜਾਂਦਾ ਸੀ। ਅੱਜ ਪੁਰਾਣੀਆਂ ਰਿਕਾਰਡਿੰਗਾਂ ਨੂੰ ਸਾਫ਼ ਕਰਕੇ ਨਵੀਂ ਪੀੜ੍ਹੀ ਤੱਕ ਪਹੁੰਚਾਇਆ ਜਾ ਸਕਦਾ ਹੈ। ਵਿਰਾਸਤ ਦੀ ਸੰਭਾਲ ਲਈ ਹਰ ਰਿਕਾਰਡਿੰਗ ਦੀ ਅਸਲ ਕਾਪੀ ਵੀ ਸੰਭਾਲ ਕੇ ਰੱਖਣੀ ਚਾਹੀਦੀ ਹੈ।

ਤਬਲਾ ਅਤੇ ਪਖਾਵਜ ਕੀਰਤਨ ਵਿੱਚ ਤਾਲ ਦਿੰਦੇ ਹਨ। ਪਖਾਵਜ ਪੁਰਾਣਾ ਸਾਜ਼ ਹੈ ਅਤੇ ਧਰੁਪਦ ਗਾਇਕੀ ਨਾਲ ਵਜਦਾ ਹੈ। ਤਬਲਾ ਹਲਕਾ ਹੈ ਅਤੇ ਤੇਜ਼ ਲੈਅ ਵਿੱਚ ਵੀ ਸਾਫ਼ ਬੋਲਦਾ ਹੈ।
"""


# ── fake text model ────────────────────────────────────────────────────────────────────────────
class FakeBrain:
    def __init__(self):
        self.prompts, self.mode = [], "ok"

    def reply(self, prompt):
        P = "ਹਾਰਮੋਨੀਅਮ 1840 ਵਿੱਚ ਪੈਰਿਸ ਵਿੱਚ ਪੇਟੈਂਟ ਹੋਇਆ"
        en = "Write everything in English" in prompt or "spoken English" in prompt
        if '"queries"' in prompt:                       # the question rewritten in the sources' language
            return {"queries": ["ਗ੍ਰਾਮੋਫ਼ੋਨ ਕਿਸ ਨੇ ਬਣਾਇਆ", "ਗ੍ਰਾਮੋਫ਼ੋਨ ਬਰਲਿਨਰ"]}
        if '"topics"' in prompt:                        # source guide
            return {"summary": "ਹਾਰਮੋਨੀਅਮ 1840 ਵਿੱਚ ਪੈਰਿਸ ਵਿੱਚ ਪੇਟੈਂਟ ਹੋਇਆ ਅਤੇ ਕੀਰਤਨ ਵਿੱਚ ਆਮ ਹੋ ਗਿਆ। ਗ੍ਰਾਮੋਫ਼ੋਨ 1887 ਵਿੱਚ ਬਣਿਆ।",
                    "topics": ["ਹਾਰਮੋਨੀਅਮ", "ਗ੍ਰਾਮੋਫ਼ੋਨ", "ਕੀਰਤਨ"], "questions": ["ਹਾਰਮੋਨੀਅਮ ਕਦੋਂ ਪੇਟੈਂਟ ਹੋਇਆ?"]}
        if '"turns"' in prompt:
            n = 6
            if "ਵਾਰੀਆਂ" in prompt:
                m = re.search(r"(\d+) ਵਾਰੀਆਂ", prompt)
                n = int(m.group(1)) if m else 6
            if en:
                return {"title": "Harmonium", "turns": [{"speaker": "Simran" if i % 2 == 0 else "Harpreet",
                                                         "tone": "curious", "text": f"Turn {i}: the harmonium came in 1840."}
                                                        for i in range(n)]}
            return {"title": "ਹਾਰਮੋਨੀਅਮ", "turns": [{"speaker": "ਸਿਮਰਨ" if i % 2 == 0 else "ਹਰਪ੍ਰੀਤ", "tone": "curious",
                                                     "text": f"{P} — ਵਾਰੀ {i}"} for i in range(n)]}
        if '"facts"' in prompt:
            return {"facts": [{"fact": "ਹਾਰਮੋਨੀਅਮ 1840 ਵਿੱਚ ਪੇਟੈਂਟ ਹੋਇਆ।", "ref": "S1 p.1"},
                              {"fact": "ਗ੍ਰਾਮੋਫ਼ੋਨ 1887 ਵਿੱਚ ਬਣਿਆ।", "ref": "S1 p.1"}]}
        if '"slides"' in prompt:
            return {"title": "ਸਾਜ਼", "slides": [{"title": f"ਸਲਾਈਡ {i}", "bullets": ["ਹਾਰਮੋਨੀਅਮ 1840", "ਕੀਰਤਨ ਤੇ ਤਬਲਾ"],
                                                "narration": "ਹਾਰਮੋਨੀਅਮ ਕੀਰਤਨ ਵਿੱਚ ਆਮ ਹੋ ਗਿਆ।", "notes": "ਨੋਟ",
                                                "ref": "S1 p.1"} for i in range(6)]}
        if '"cards"' in prompt:
            return {"cards": [{"front": f"ਹਾਰਮੋਨੀਅਮ ਕਦੋਂ? {i}", "back": "1840 ਵਿੱਚ", "ref": "S1 p.1"} for i in range(5)]}
        if '"questions"' in prompt:
            if self.mode == "half":
                return {"questions": [{"q": "x", "options": ["a"], "answer": 3}]}
            return {"questions": [{"q": "ਹਾਰਮੋਨੀਅਮ ਕਦੋਂ ਪੇਟੈਂਟ ਹੋਇਆ?", "options": ["1840", "1875", "1902", "1887"],
                                   "answer": "A", "why": P, "ref": "S1 p.1"} for _ in range(4)]}
        if '"columns"' in prompt:
            return {"title": "ਸਾਰਣੀ", "columns": ["ਸਾਲ", "ਘਟਨਾ", "ਹਵਾਲਾ"],
                    "rows": [["1840", "ਹਾਰਮੋਨੀਅਮ ਪੇਟੈਂਟ"], ["1887", "ਗ੍ਰਾਮੋਫ਼ੋਨ", "S1 p.1", "extra"]]}
        if '"stats"' in prompt:
            return {"title": "ਸਾਜ਼", "subtitle": "ਇਤਿਹਾਸ", "stats": [{"value": "1840", "label": "ਹਾਰਮੋਨੀਅਮ"}],
                    "points": [{"heading": "ਕੀਰਤਨ", "text": P, "ref": "S1 p.1"}] * 3, "footer": "ਸਰੋਤ"}
        if '"sections"' in prompt:
            return {"title": "ਲੇਖ", "intro": P, "sections": [{"heading": "ਹਾਰਮੋਨੀਅਮ", "body": P}], "closing": "ਅੰਤ"}
        if '"branches"' in prompt:
            return {"center": "ਸਾਜ਼", "branches": [{"name": "ਹਾਰਮੋਨੀਅਮ", "leaves": ["ਕੀਰਤਨ"]},
                                                   {"name": "ਰਿਕਾਰਡ", "leaves": ["ਸ਼ੈਲਕ"]}]}
        if '"events"' in prompt:
            return {"events": [{"when": "1840", "what": P, "ref": "S1 p.1"}, {"when": "1887", "what": "ਗ੍ਰਾਮੋਫ਼ੋਨ", "ref": "S1 p.1"}]}
        if '"topic"' in prompt:
            return {"topic": "ਸਾਜ਼", "background": P, "key_facts": [P], "significance": P, "open_questions": ["ਕਦੋਂ?"]}
        if '"themes"' in prompt:
            return {"themes": ["ਹਾਰਮੋਨੀਅਮ"], "people_places": [{"name": "ਪੈਰਿਸ", "note": P}], "practice_questions": ["ਕਦੋਂ?"],
                    "glossary": [{"term": "ਸ਼ੈਲਕ", "meaning": "ਰਿਕਾਰਡ ਦਾ ਮਾਲ"}]}
        if '"items"' in prompt:
            return {"items": [{"q": "ਹਾਰਮੋਨੀਅਮ?", "a": P, "ref": "S1 p.1"}]}
        if '"summary"' in prompt:
            return {"summary": P, "key_points": [P]}
        return None

    def ask_json(self, prompt, system="", max_tokens=2000, timeout=300, local_only=False):
        self.prompts.append(prompt)
        if self.mode == "none":
            return None
        virasat_brain.LAST_BACKEND["name"] = "fake"
        return self.reply(prompt)

    def ask(self, prompt, system="", max_tokens=1200, temperature=0.5, timeout=240, history=None, local_only=False):
        self.prompts.append(prompt)
        if self.mode == "none":
            return None
        virasat_brain.LAST_BACKEND["name"] = "fake"
        return "ਗ੍ਰਾਮੋਫ਼ੋਨ 1887 ਵਿੱਚ ਐਮਿਲ ਬਰਲਿਨਰ ਨੇ ਬਣਾਇਆ। [S1 p.1]\nਗ੍ਰਾਮੋਫ਼ੋਨ ਬਰਲਿਨਰ ਨੇ ਬਣਾਇਆ।"


FB = FakeBrain()


def install():
    """Route virasat_brain through the fake model (returns it)."""
    virasat_brain.ask_json = FB.ask_json
    virasat_brain.ask = FB.ask
    return FB




class FakeNarrator:
    LANGS = {"pa": 0, "en": 0, "hi": 0}

    def __init__(self, engine="gtts", voice=None, probe=True, lang="pa"):
        self.engine, self.lang = engine, lang

    def synth(self, text, out_wav):
        sr = 24000
        t = np.arange(int(sr * max(0.4, min(3.0, len(text) * 0.02)))) / sr
        sf.write(str(out_wav), (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), sr)
        return self.engine
