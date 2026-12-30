# -*- coding: utf-8 -*-
"""
notebook_plus.py — more of NotebookLM for the Virasat notebook (standard library only, Python 3.9+)
═══════════════════════════════════════════════════════════════════════════════════════════════════
virasat_notebook.Notebook uses this module; agentic_os imports the notebook with the system Python,
so nothing here needs an extra package.

  No-AI versions     summary · timeline · flashcards (fill-in-the-blank) · quiz · mind map ·
                     data table · infographic · slide deck — built only from sentences in the sources,
                     clearly marked "no AI". Used when no text model answers, or when chosen.
  New outputs        blog post · your own report (your prompt) · data table · infographic · slide deck
                     (detailed or presenter) — plus options for every output: language, count,
                     difficulty, length.
  Study progress     flashcards with a 5-box Leitner schedule · quiz attempts and scores
  Chat               personas (guide, analyst, storyteller, kids, custom) · saved history · notes
  Discover sources   Wikipedia search in Punjabi and English (public API, no key)
  More source files  .docx · .epub · .csv/.tsv · .xlsx · .pptx · .html
"""
from __future__ import annotations

import csv
import hashlib
import os
import shutil
import subprocess
import html
import io
import json
import math
import re
import time
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

_TOKEN = re.compile(r"[਀-੿]+|[A-Za-z]+|[0-9੦-੯]+")
_SENT = re.compile(r"(?<=[।॥\.\?!])\s+")
_G = re.compile(r"[਀-੿]")
_GDIGITS = str.maketrans("੦੧੨੩੪੫੬੭੮੯", "0123456789")
USER_AGENT = "AmritVirasatStudio/1.0 (https://github.com/gurpreetsingh5523-source/Amrit_Virasat)"

STOP = set("""
ਦੇ ਦਾ ਦੀ ਦੀਆਂ ਨੂੰ ਨੇ ਵਿੱਚ ਵਿਚ ਅਤੇ ਤੇ ਹੈ ਹਨ ਸੀ ਸਨ ਇਹ ਉਹ ਇਸ ਉਸ ਤੋਂ ਨਾਲ ਕਿ ਜੋ ਵੀ ਲਈ ਇੱਕ ਇਕ ਕੇ ਗਿਆ ਗਈ ਗਏ ਕੀਤਾ ਕੀਤੀ
ਕੀਤੇ ਕਰ ਕਰਕੇ ਕਰਨ ਹੋ ਹੋਇਆ ਹੋਈ ਹੋਏ ਤਾਂ ਨਹੀਂ ਨਾ ਹੀ ਜੀ ਜਿਸ ਜਿਨ੍ਹਾਂ ਉਨ੍ਹਾਂ ਇਨ੍ਹਾਂ ਆਪਣੇ ਆਪਣੀ ਆਪਣਾ ਸਭ ਕੋਈ ਕੁਝ ਬਹੁਤ ਹੁਣ ਫਿਰ ਜਦੋਂ
ਤਦ ਵਾਲੇ ਵਾਲਾ ਵਾਲੀ ਪਰ ਜਾਂ ਕਿਉਂਕਿ ਤਕ ਤੱਕ ਉੱਤੇ ਉਤੇ ਹੇਠ ਬਾਅਦ ਪਹਿਲਾਂ ਰਿਹਾ ਰਹੀ ਰਹੇ ਸਕਦਾ ਸਕਦੀ ਦਿੱਤਾ ਦਿੱਤੀ ਲਿਆ ਕਿਹਾ ਆਦਿ
ਸਕਦੇ ਜਾਂਦਾ ਜਾਂਦੀ ਜਾਂਦੇ ਹੁੰਦਾ ਹੁੰਦੀ ਹੁੰਦੇ ਦੇਣ ਕਰਨ ਲੈਣ ਜਾਣ ਆਉਣ ਰੱਖਣ ਰੱਖਣੀ ਰੱਖਣਾ ਚਾਹੀਦਾ ਚਾਹੀਦੀ ਚਾਹੀਦੇ ਵਰਗੇ ਵਰਗਾ ਵਰਗੀ ਵਾਂਗ
ਛੇਤੀ ਅੱਜ ਕੱਲ੍ਹ ਹਰ ਆਮ ਪਹਿਲੀ ਪਹਿਲਾ ਪਹਿਲੀਆਂ ਪਹਿਲੇ ਨਵਾਂ ਨਵੀਂ ਨਵੇਂ ਪੁਰਾਣਾ ਪੁਰਾਣੀ ਪੁਰਾਣੇ ਪੁਰਾਣੀਆਂ ਵੱਡਾ ਵੱਡੀ ਵੱਡੇ ਛੋਟਾ ਛੋਟੀ ਛੋਟੇ
ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਕਈ ਕੁਝ ਹੋਰ ਬਹੁਤੇ ਸਾਰੇ ਸਾਰਾ ਸਾਰੀ ਸਿਰਫ਼ ਸਿਰਫ ਵੱਲ ਵੱਲੋਂ ਰਾਹੀਂ ਬਾਰੇ ਅੰਦਰ ਬਾਹਰ ਕੋਲ ਨੇੜੇ ਦੌਰਾਨ ਸਮੇਂ ਵੇਲੇ
ਕਰਦਾ ਕਰਦੀ ਕਰਦੇ ਦਿੰਦਾ ਦਿੰਦੀ ਦਿੰਦੇ ਲੈਂਦਾ ਲੈਂਦੀ ਲੈਂਦੇ ਗਈਆਂ ਹੋਈਆਂ ਕੀਤੀਆਂ ਸਕੀਆਂ ਜਿਵੇਂ ਜਿੱਥੇ ਉੱਥੇ ਇੱਥੇ ਕਦੇ ਹਮੇਸ਼ਾ ਬਿਲਕੁਲ
the a an and or of to in on at for with by from is are was were be been this that these those it its as
not no but if then than so such which who whom what when where how all any each other into about over
""".split())


# ══ text helpers ══════════════════════════════════════════════════════════════════════════════
def tokens(text: str) -> list:
    return [t.lower() for t in _TOKEN.findall(text or "")]


def content(toks) -> list:
    return [t for t in toks if len(t) >= 2 and t not in STOP and not t.translate(_GDIGITS).isdigit()]


# Punjabi verb forms (past -ਇਆ/-ਈਆਂ, present participle consonant+ਦਾ/ਦੀ/ਦੇ, nasal+ਦਾ): kept for search and
# summaries, but not used as mind-map topics. Nouns like ਬਾਣੀ, ਮਰਿਆਦਾ, ਗੁਣ are not matched.
_VERBISH = re.compile(r"(ਇਆ|ਈਆਂ|ਈਏ|[ਂੰ]ਦ[ਾੀੇ]|[ਕ-ਹ]ਦ[ਾੀੇ]|ਵਾਇ[ਆਾ])$")


def topic_word(t: str) -> bool:
    return len(t) >= 3 and not _VERBISH.search(t) and not t.translate(_GDIGITS).isdigit()


def _script(term: str) -> str:
    return "g" if _G.search(term) else ("d" if term.translate(_GDIGITS).isdigit() else "l")


def _clip(text: str, n: int = 110) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0]
    return cut + "…"


def active_chunks(nb) -> list:
    on = {s["id"] for s in nb.meta.get("sources", []) if s.get("enabled", True)}
    return [c for c in nb.chunks() if c["source"] in on]


def sentences(nb, focus: str = "") -> list:
    """Every usable sentence (with its citation) from the enabled sources, in document order."""
    chunks = nb.retrieve(focus, 12) if focus else active_chunks(nb)
    if focus:
        chunks = sorted(chunks, key=lambda c: (c["source"], c.get("page", 1), c.get("idx", 0)))
    out, seen = [], set()
    for c in chunks:
        for s in (x for line in re.split(r"\n+", c["text"]) for x in _SENT.split(line)):
            s = re.sub(r"\s+", " ", s).strip()
            if not (25 <= len(s) <= 420) or s in seen:
                continue
            seen.add(s)
            toks = tokens(s)
            out.append({"text": s, "ref": nb._ref(c), "toks": toks, "content": set(content(toks)), "i": len(out)})
    return out


def term_weights(sents: list) -> dict:
    """tf × idf over sentences, content words only."""
    df, tf = Counter(), Counter()
    for s in sents:
        tf.update(content(s["toks"]))
        df.update(s["content"])
    n = max(1, len(sents))
    return {t: tf[t] * math.log(1 + n / (1 + df[t])) for t in tf}


def key_sentences(nb, n: int = 10, focus: str = "", sents: list | None = None) -> list:
    """The most central sentences, without near-duplicates (MMR-style), each with its citation."""
    sents = sents if sents is not None else sentences(nb, focus)
    if not sents:
        return []
    w = term_weights(sents)
    for s in sents:
        cw = [w.get(t, 0) for t in s["content"]]
        s["score"] = sum(cw) / (math.sqrt(len(cw)) + 1) if cw else 0
    picked = []
    for s in sorted(sents, key=lambda x: -x["score"]):
        if any(len(s["content"] & p["content"]) / max(1, len(s["content"] | p["content"])) > 0.45 for p in picked):
            continue
        picked.append(s)
        if len(picked) >= n:
            break
    return picked


# ══ no-AI generators ═══════════════════════════════════════════════════════════════════════════
class NeedsAI(RuntimeError):
    """This output can only be written by a text model."""


_YEAR = re.compile(r"(?<![0-9੦-੯])((?:1[0-9]|20)[0-9]{2}|[੧][੦-੯]{3}|੨੦[੦-੯]{2})(?![0-9੦-੯])")
_SAMVAT = re.compile(r"(ਸੰਮਤ|ਸੰਵਤ|ਬਿਕਰਮੀ)\s*$")


def _years(text: str) -> list:
    out = []
    for m in _YEAR.finditer(text):
        y = int(m.group(1).translate(_GDIGITS))
        samvat = bool(_SAMVAT.search(text[max(0, m.start() - 12):m.start()])) or "ਬਿਕਰਮੀ" in text[m.end():m.end() + 10]
        out.append((y - 57 if samvat else y, m.group(1), samvat))
    return out


def offline_summary(nb, focus: str = "", **_) -> dict:
    ks = key_sentences(nb, 13, focus)
    if not ks:
        raise RuntimeError("no sentences in the enabled sources")
    top = sorted(ks[:5], key=lambda s: s["i"])
    return {"summary": " ".join(s["text"] for s in top),
            "key_points": [f"{s['text']} [{s['ref']}]" for s in sorted(ks[5:], key=lambda s: s["i"])]}


def offline_timeline(nb, focus: str = "", **_) -> dict:
    ev, seen = [], set()
    for s in sentences(nb, focus):
        ys = _years(s["text"])
        if not ys or s["text"] in seen:
            continue
        seen.add(s["text"])
        y, raw, samvat = ys[0]
        ev.append((y, {"when": ("ਸੰਮਤ " if samvat else "") + raw, "what": s["text"], "ref": s["ref"]}))
    ev.sort(key=lambda x: x[0])
    if not ev:
        raise RuntimeError("no years or dates found in the sources")
    return {"events": [e for _, e in ev[:20]]}


def _cloze_items(nb, n: int, focus: str = "") -> list:
    sents = sentences(nb, focus)
    w = term_weights(sents)
    df = Counter()
    for s in sents:
        df.update(s["content"])
    nsent = max(1, len(sents))
    items, used = [], set()
    for s in key_sentences(nb, n * 3, focus, sents=sents):
        cands = [t for t in s["content"] if topic_word(t) and t not in used and 1 <= df[t] <= max(2, nsent // 3)]
        if not cands:
            continue
        term = max(cands, key=lambda t: w.get(t, 0))
        m = re.search(r"(?<![\w਀-੿])" + re.escape(term) + r"(?![\w਀-੿])", s["text"], re.I)
        if not m:
            continue
        used.add(term)
        items.append({"sentence": s["text"], "answer": m.group(0), "blank": s["text"][:m.start()] + "_____" +
                      s["text"][m.end():], "ref": s["ref"], "term": term})
        if len(items) >= n:
            break
    return items


def offline_flashcards(nb, focus: str = "", count: int = 12, **_) -> dict:
    items = _cloze_items(nb, count, focus)
    if not items:
        raise RuntimeError("not enough text for flashcards")
    return {"cards": [{"front": "ਖ਼ਾਲੀ ਥਾਂ ਭਰੋ · Fill the blank: " + it["blank"], "back": f"{it['answer']} — {it['sentence']}",
                       "ref": it["ref"]} for it in items]}


def offline_quiz(nb, focus: str = "", count: int = 8, **_) -> dict:
    items = _cloze_items(nb, count + 6, focus)
    if len(items) < 2:
        raise RuntimeError("not enough text for a quiz")
    w = term_weights(sentences(nb, focus))
    pool = [it["answer"] for it in items] + [t for t, _ in sorted(w.items(), key=lambda x: -x[1]) if topic_word(t)][:60]
    qs = []
    for it in items[:count]:
        ans = it["answer"]
        same = [p for p in dict.fromkeys(pool) if p.lower() != ans.lower() and _script(p) == _script(ans)
                and not re.search(re.escape(p), it["sentence"], re.I)]
        same.sort(key=lambda p: abs(len(p) - len(ans)))
        distract = same[:3]
        if len(distract) < 3:
            continue
        pos = int(hashlib.sha1(it["sentence"].encode("utf-8")).hexdigest(), 16) % 4
        opts = distract[:pos] + [ans] + distract[pos:]
        qs.append({"q": "ਖ਼ਾਲੀ ਥਾਂ ਵਿੱਚ ਕੀ ਆਵੇਗਾ? · What fills the blank? " + it["blank"], "options": opts[:4], "answer": pos,
                   "why": it["sentence"], "ref": it["ref"]})
    if not qs:
        raise RuntimeError("not enough different words for answer choices")
    return {"questions": qs}


def offline_mind_map(nb, focus: str = "", **_) -> dict:
    sents = sentences(nb, focus)
    w = term_weights(sents)
    terms = [t for t, _ in sorted(w.items(), key=lambda x: -x[1]) if topic_word(t)]
    if not terms:
        raise RuntimeError("not enough text for a mind map")
    branches, used = [], set()
    for t in terms:
        if len(branches) >= 6:
            break
        if t in used:
            continue
        co = Counter()
        for s in sents:
            if t in s["content"]:
                co.update(x for x in s["content"] if x != t and topic_word(x))
        leaves = [x for x, _ in sorted(co.items(), key=lambda kv: -(kv[1] * w.get(kv[0], 0))) if x not in used][:4]
        if not leaves:
            continue
        used.add(t)
        used.update(leaves)
        branches.append({"name": t, "leaves": leaves})
    return {"center": focus or nb.name, "branches": branches}


def offline_data_table(nb, focus: str = "", **_) -> dict:
    rows = []
    for s in sentences(nb, focus):
        nums = re.findall(r"[0-9੦-੯][0-9੦-੯,\.]*", s["text"])
        if not nums:
            continue
        ys = _years(s["text"])
        key = ys[0][0] if ys else 99999
        rows.append((key, [("ਸੰਮਤ " if ys and ys[0][2] else "") + (ys[0][1] if ys else nums[0]), s["text"], s["ref"]]))
    rows.sort(key=lambda r: r[0])
    if not rows:
        raise RuntimeError("no numbers or years found in the sources")
    return {"title": f"{nb.name} — ਤੱਥ ਅਤੇ ਅੰਕੜੇ", "columns": ["ਸਮਾਂ / ਅੰਕ · When / number", "ਤੱਥ · Fact", "ਹਵਾਲਾ · Ref"],
            "rows": [r for _, r in rows[:30]]}


def offline_infographic(nb, focus: str = "", **_) -> dict:
    ks = key_sentences(nb, 6, focus)
    if not ks:
        raise RuntimeError("no sentences in the enabled sources")
    years = sorted({y for s in sentences(nb, focus) for y, _, _ in _years(s["text"])})
    srcs = [s for s in nb.meta.get("sources", []) if s.get("enabled", True)]
    stats = [{"value": str(len(srcs)), "label": "ਸਰੋਤ · sources"},
             {"value": str(sum(int(s.get("pages", 1)) for s in srcs)), "label": "ਪੰਨੇ · pages"}]
    if years:
        stats.insert(0, {"value": f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0]), "label": "ਸਮਾਂ · period"})
    pts = []
    for s in sorted(ks, key=lambda x: x["i"]):
        tw = [t for t in s["content"] if topic_word(t)] or list(s["content"])
        head = max(tw, key=len) if tw else ""
        pts.append({"heading": head, "text": _clip(s["text"], 130), "ref": s["ref"]})
    return {"title": focus or nb.name, "subtitle": "ਸਰੋਤਾਂ ਦੇ ਮੁੱਖ ਵਾਕ · key sentences from the sources",
            "stats": stats[:3], "points": pts[:6], "footer": "ਬਿਨਾਂ AI — ਸਰੋਤਾਂ ਦੇ ਆਪਣੇ ਵਾਕ · no AI, the sources' own sentences"}


def offline_slide_deck(nb, focus: str = "", variant: str = "detailed", **_) -> dict:
    mm = offline_mind_map(nb, focus)
    sents = sentences(nb, focus)
    ks = key_sentences(nb, 40, focus, sents=sents)
    slides = [{"title": mm["center"], "bullets": [b["name"] for b in mm["branches"][:4]], "notes": "", "ref": ""}]
    taken = set()
    for b in mm["branches"][:6]:
        hits = [s for s in ks if b["name"] in s["content"] and s["text"] not in taken][:3 if variant == "detailed" else 2]
        if not hits:
            continue
        taken.update(s["text"] for s in hits)
        n = 150 if variant == "detailed" else 70
        slides.append({"title": b["name"], "bullets": [_clip(s["text"], n) for s in hits],
                       "notes": " ".join(s["text"] for s in hits), "ref": hits[0]["ref"]})
    if len(slides) < 3:
        raise RuntimeError("not enough text for slides")
    return {"title": mm["center"], "slides": slides}


OFFLINE = {"summary": offline_summary, "timeline": offline_timeline, "flashcards": offline_flashcards,
           "quiz": offline_quiz, "mind_map": offline_mind_map, "data_table": offline_data_table,
           "infographic": offline_infographic, "slide_deck": offline_slide_deck}


# ══ new AI outputs (merged into Notebook.STUDIO) ═════════════════════════════════════════════════
EXTRA_STUDIO = {
    "blog": ("ਬਲੌਗ ਲੇਖ", "ਇਨ੍ਹਾਂ ਸਰੋਤਾਂ ਤੋਂ ਆਮ ਪਾਠਕ ਲਈ ਇੱਕ ਦਿਲਚਸਪ ਬਲੌਗ ਲੇਖ ਲਿਖੋ: ਸਿਰਲੇਖ, ਸ਼ੁਰੂਆਤ, 3-5 ਹਿੱਸੇ (ਸਿਰਲੇਖ + 1-2 ਪੈਰੇ), "
             "ਅੰਤ। ਤੱਥਾਂ ਨਾਲ ਹਵਾਲੇ [S1 p.3]।",
             {"title": "str", "intro": "str", "sections": [{"heading": "str", "body": "str"}], "closing": "str"}),
    "report": ("ਆਪਣੀ ਰਿਪੋਰਟ", "ਇਨ੍ਹਾਂ ਸਰੋਤਾਂ ਤੋਂ ਇਹ ਰਿਪੋਰਟ ਲਿਖੋ: {prompt}\nਸਿਰਲੇਖ ਅਤੇ 3-7 ਹਿੱਸੇ, ਤੱਥਾਂ ਨਾਲ ਹਵਾਲੇ [S1 p.3]।",
               {"title": "str", "sections": [{"heading": "str", "body": "str"}]}),
    "data_table": ("ਡਾਟਾ ਸਾਰਣੀ", "ਸਰੋਤਾਂ ਵਿੱਚੋਂ ਇੱਕ ਸਾਰਣੀ ਬਣਾਓ (ਲੋਕ, ਥਾਵਾਂ, ਘਟਨਾਵਾਂ, ਤਾਰੀਖ਼ਾਂ, ਅੰਕੜੇ — ਜੋ ਸਰੋਤਾਂ ਵਿੱਚ ਹੈ)। 3-6 ਕਾਲਮ, "
                   "8-25 ਕਤਾਰਾਂ, ਆਖ਼ਰੀ ਕਾਲਮ ਹਵਾਲਾ। ਜੋ ਸਰੋਤ ਵਿੱਚ ਨਹੀਂ, ਖ਼ਾਲੀ ਛੱਡੋ।",
                   {"title": "str", "columns": ["str"], "rows": [["str"]]}),
    "infographic": ("ਇਨਫੋਗ੍ਰਾਫਿਕ", "ਇੱਕ ਇਨਫੋਗ੍ਰਾਫਿਕ ਦੀ ਸਮੱਗਰੀ: ਸਿਰਲੇਖ, ਉਪ-ਸਿਰਲੇਖ, 2-4 ਵੱਡੇ ਅੰਕੜੇ (value ਛੋਟਾ, label), "
                    "4-6 ਮੁੱਖ ਨੁਕਤੇ (heading 1-3 ਸ਼ਬਦ, text ਵੱਧ ਤੋਂ ਵੱਧ 20 ਸ਼ਬਦ, ref), ਅੰਤਲੀ ਲਾਈਨ। ਸਿਰਫ਼ ਸਰੋਤਾਂ ਦੇ ਤੱਥ।",
                    {"title": "str", "subtitle": "str", "stats": [{"value": "str", "label": "str"}],
                     "points": [{"heading": "str", "text": "str", "ref": "str"}], "footer": "str"}),
    "slide_deck": ("ਸਲਾਈਡ ਡੈੱਕ", "ਇੱਕ ਸਲਾਈਡ ਡੈੱਕ ਬਣਾਓ ({variant}): ਪਹਿਲੀ ਸਲਾਈਡ ਸਿਰਲੇਖ, ਆਖ਼ਰੀ ਸਿੱਟਾ, ਕੁੱਲ {slides} ਸਲਾਈਡਾਂ। "
                   "ਹਰ ਸਲਾਈਡ: title, bullets, notes (ਬੋਲਣ ਵਾਲੇ ਲਈ), ref।",
                   {"title": "str", "slides": [{"title": "str", "bullets": ["str"], "notes": "str", "ref": "str"}]}),
}
VARIANTS = {"detailed": "ਪੜ੍ਹਨ ਲਈ ਵਿਸਥਾਰ ਵਾਲਾ: ਹਰ ਸਲਾਈਡ 3-5 ਪੂਰੇ ਵਾਕ",
            "presenter": "ਬੋਲਣ ਵਾਲੇ ਲਈ: ਹਰ ਸਲਾਈਡ 2-3 ਛੋਟੇ ਨੁਕਤੇ (4-8 ਸ਼ਬਦ), ਬਾਕੀ ਗੱਲ notes ਵਿੱਚ"}
LANGS = {"pa": ("ਪੰਜਾਬੀ", "ਸਿਰਫ਼ ਗੁਰਮੁਖੀ ਪੰਜਾਬੀ ਵਿੱਚ ਲਿਖੋ।"), "en": ("English", "Write everything in English."),
         "hi": ("हिन्दी", "सब कुछ हिन्दी (देवनागरी) में लिखें।")}
COUNTS = {"fewer": 0.6, "standard": 1.0, "more": 1.6}
DIFFICULTY = {"easy": "ਆਸਾਨ (ਸਿੱਧੇ ਤੱਥ)", "medium": "ਦਰਮਿਆਨਾ", "hard": "ਔਖਾ (ਕਾਰਨ, ਤੁਲਨਾ, ਸਿੱਟੇ)"}
BASE_COUNT = {"flashcards": 10, "quiz": 8, "faq": 8, "timeline": 12, "slide_deck": 8}


def options_text(kind: str, opts: dict) -> str:
    """Extra instruction lines for the user's options (count, difficulty, language, length)."""
    L = []
    c = opts.get("count")
    if c in COUNTS and kind in BASE_COUNT:
        L.append(f"ਗਿਣਤੀ: ਲਗਭਗ {max(3, round(BASE_COUNT[kind] * COUNTS[c]))}।")
    if opts.get("difficulty") in DIFFICULTY and kind in ("flashcards", "quiz"):
        L.append(f"ਮੁਸ਼ਕਲ ਪੱਧਰ: {DIFFICULTY[opts['difficulty']]}।")
    if opts.get("audience"):
        L.append(f"ਪਾਠਕ / ਸਰੋਤੇ: {opts['audience']}।")
    if opts.get("lang") in LANGS:
        L.append(LANGS[opts["lang"]][1])
    return "\n".join(L)


def fill_instruction(kind: str, instr: str, opts: dict) -> str:
    variant = opts.get("variant") if opts.get("variant") in VARIANTS else "detailed"
    n = BASE_COUNT["slide_deck"]
    if opts.get("count") in COUNTS:
        n = max(4, round(n * COUNTS[opts["count"]]))
    return (instr.replace("{prompt}", opts.get("prompt") or "ਇਨ੍ਹਾਂ ਸਰੋਤਾਂ ਦੀ ਪੂਰੀ ਰਿਪੋਰਟ")
            .replace("{variant}", VARIANTS[variant]).replace("{slides}", str(n)))


def normalise(kind: str, d: dict) -> dict:
    """Make model JSON safe for the viewers (types and shapes the GUI and exports rely on)."""
    if kind == "data_table":
        cols = [str(c) for c in d.get("columns") or []]
        rows = [[str(x) for x in r] if isinstance(r, list) else [str(r)] for r in d.get("rows") or []]
        width = max([len(cols)] + [len(r) for r in rows]) if (cols or rows) else 0
        d["columns"] = (cols + [""] * width)[:width]
        d["rows"] = [(r + [""] * width)[:width] for r in rows]
    elif kind == "quiz":
        good = []
        for q in d.get("questions") or []:
            if not isinstance(q, dict):
                continue
            opts = [str(o) for o in q.get("options") or []][:6]
            a = q.get("answer", 0)
            if isinstance(a, str):
                a = ord(a.strip().upper()[:1] or "A") - 65 if a.strip()[:1].isalpha() else int(a) if a.strip().isdigit() else 0
            if len(opts) >= 2 and 0 <= int(a) < len(opts):
                good.append({**q, "options": opts, "answer": int(a)})
        d["questions"] = good
    elif kind == "flashcards":
        d["cards"] = [c for c in d.get("cards") or [] if isinstance(c, dict) and c.get("front") and c.get("back")]
    elif kind == "slide_deck":
        sl = []
        for s in d.get("slides") or []:
            if isinstance(s, dict) and s.get("title"):
                sl.append({"title": str(s["title"]), "bullets": [str(b) for b in s.get("bullets") or []][:7],
                           "notes": str(s.get("notes") or s.get("narration") or ""), "ref": str(s.get("ref") or "")})
        d["slides"] = sl
    elif kind == "mind_map":
        d["branches"] = [{"name": str(b.get("name", "")), "leaves": [str(x) for x in b.get("leaves") or []]}
                         for b in d.get("branches") or [] if isinstance(b, dict) and b.get("name")]
    elif kind == "infographic":
        d["stats"] = [s for s in d.get("stats") or [] if isinstance(s, dict) and s.get("value")][:4]
        d["points"] = [p for p in d.get("points") or [] if isinstance(p, dict) and p.get("text")][:6]
    return d


def ok_for(kind: str, d: dict) -> bool:
    """Did the model give enough to be useful? Otherwise the no-AI version is used (if any)."""
    need = {"flashcards": ("cards", 2), "quiz": ("questions", 2), "slide_deck": ("slides", 3), "mind_map": ("branches", 2),
            "data_table": ("rows", 1), "infographic": ("points", 2), "timeline": ("events", 2)}
    if kind in need:
        key, n = need[kind]
        return isinstance(d.get(key), list) and len(d[key]) >= n
    return True


def markdown(kind: str, d: dict) -> list:
    """Markdown lines for the kinds virasat_notebook does not render itself."""
    L = []
    if kind == "blog":
        L += [f"## {d.get('title', '')}", "", str(d.get("intro", "")), ""]
        for s in d.get("sections") or []:
            L += [f"### {s.get('heading', '')}", str(s.get("body", "")), ""]
        L.append(str(d.get("closing", "")))
    elif kind == "report":
        L += [f"## {d.get('title', '')}", ""]
        for s in d.get("sections") or []:
            L += [f"### {s.get('heading', '')}", str(s.get("body", "")), ""]
    elif kind == "data_table":
        cols = d.get("columns") or []
        if cols:
            L.append("| " + " | ".join(c.replace("|", "/") for c in cols) + " |")
            L.append("|" + "---|" * len(cols))
            L += ["| " + " | ".join(str(x).replace("|", "/") for x in r) + " |" for r in d.get("rows") or []]
    elif kind == "infographic":
        L += [f"## {d.get('title', '')}", f"*{d.get('subtitle', '')}*", ""]
        L += [f"- **{s.get('value', '')}** — {s.get('label', '')}" for s in d.get("stats") or []]
        L.append("")
        L += [f"- **{p.get('heading', '')}**: {p.get('text', '')} {('[' + p['ref'] + ']') if p.get('ref') else ''}"
              for p in d.get("points") or []]
        L += ["", f"_{d.get('footer', '')}_"]
    elif kind == "slide_deck":
        for i, s in enumerate(d.get("slides") or [], 1):
            L.append(f"### {i}. {s.get('title', '')}")
            L += [f"- {b}" for b in s.get("bullets") or []]
            if s.get("notes"):
                L.append(f"> 🗣 {s['notes']}")
            if s.get("ref"):
                L.append(f"<sub>{s['ref']}</sub>")
            L.append("")
    return L


# ══ study progress (flashcards: Leitner boxes · quiz: attempts) ═══════════════════════════════
BOX_DAYS = [0, 0, 1, 3, 7, 16]          # box 1..5 → review again after N days


def _study_path(nb) -> Path:
    return nb.dir / "outputs" / "study.json"


def load_study(nb) -> dict:
    try:
        d = json.loads(_study_path(nb).read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d.setdefault("cards", {})
    d.setdefault("quiz", [])
    return d


def _save_study(nb, d: dict):
    p = _study_path(nb)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def card_key(card: dict) -> str:
    return hashlib.sha1(str(card.get("front", "")).encode("utf-8")).hexdigest()[:12]


def grade_card(nb, card: dict, knew: bool, today: date | None = None) -> dict:
    today = today or date.today()
    d = load_study(nb)
    st = d["cards"].get(card_key(card), {"box": 1, "seen": 0, "right": 0})
    st["seen"] += 1
    if knew:
        st["right"] += 1
        st["box"] = min(5, st["box"] + 1)
    else:
        st["box"] = 1
    st["due"] = (today + timedelta(days=BOX_DAYS[st["box"]])).isoformat()
    st["last"] = today.isoformat()
    d["cards"][card_key(card)] = st
    _save_study(nb, d)
    return st


def due_cards(nb, cards: list, today: date | None = None) -> list:
    """Cards to review now: never seen or due, lowest box first (new cards keep their order)."""
    today = (today or date.today()).isoformat()
    st = load_study(nb)["cards"]
    due = [(st.get(card_key(c), {}).get("box", 0), i, c) for i, c in enumerate(cards)
           if st.get(card_key(c), {}).get("due", "") <= today]
    return [c for _, _, c in sorted(due, key=lambda x: (x[0], x[1]))]


def card_stats(nb, cards: list) -> dict:
    st = load_study(nb)["cards"]
    boxes = Counter(st.get(card_key(c), {}).get("box", 0) for c in cards)
    return {"total": len(cards), "new": boxes.get(0, 0), "learning": boxes.get(1, 0) + boxes.get(2, 0),
            "known": sum(boxes.get(b, 0) for b in (3, 4, 5)), "due": len(due_cards(nb, cards))}


def record_quiz(nb, score: int, total: int, wrong: list, title: str = "") -> dict:
    d = load_study(nb)
    att = {"when": datetime.now().strftime("%Y-%m-%d %H:%M"), "score": int(score), "total": int(total),
           "wrong": list(wrong), "title": title}
    d["quiz"].append(att)
    d["quiz"] = d["quiz"][-200:]
    _save_study(nb, d)
    return att


def quiz_history(nb) -> list:
    return load_study(nb)["quiz"]


# ══ chat: personas, saved history, notes ═════════════════════════════════════════════════════
PERSONAS = {
    "default": ("ਆਮ · Default", ""),
    "guide": ("ਅਧਿਆਪਕ · Learning guide",
              "Then explain it like a patient teacher in 2-3 short sentences and end with one short question that checks "
              "understanding."),
    "analyst": ("ਵਿਸ਼ਲੇਸ਼ਕ · Analyst",
                "Then say in 2-3 sentences what the sources prove, what they only claim, and what is missing."),
    "storyteller": ("ਕਹਾਣੀਕਾਰ · Storyteller", "Then retell it in 2-3 vivid sentences, as a story, without adding facts."),
    "kids": ("ਬੱਚਿਆਂ ਲਈ · For children", "Then explain it in 2 very simple sentences a 10-year-old understands."),
    "custom": ("ਆਪਣਾ · Custom", ""),
}


def persona_text(persona: str, custom: str = "") -> str:
    if persona == "custom":
        return ("Then answer in this style: " + custom.strip()) if custom.strip() else ""
    return PERSONAS.get(persona, PERSONAS["default"])[1]


def _chat_path(nb) -> Path:
    return nb.dir / "outputs" / "chat.jsonl"


LENGTHS = {"default": ("ਲੰਬਾਈ: ਆਮ · default", ""),
           "short": ("ਛੋਟਾ · shorter", "Keep the explanation to one short sentence."),
           "long": ("ਲੰਬਾ · longer", "Explain fully in 4-6 sentences, using every passage that bears on the question.")}
TOP_N = {"small": 4, "medium": 8, "large": 16}       # passages the model reads for one answer


def chat(nb, question: str, persona: str = "default", custom: str = "", brain: str = "auto", lang: str = "pa",
         save: bool = True, length: str = "default", context: str = "small") -> dict:
    """Notebook.ask with a persona, follow-up context from the saved history, and the answer saved.
    length: default | short | long.  context: small | medium | large (how many passages the model reads)."""
    hist = load_chat(nb, 3)
    style = " ".join(x for x in (persona_text(persona, custom), LENGTHS.get(length, LENGTHS["default"])[1]) if x)
    r = nb.ask(question, brain=brain, style=style, lang=lang,
               context=[h["q"] for h in hist[-2:]], top_n=TOP_N.get(context, 4) + (2 if length == "long" else 0))
    r["persona"], r["length"] = persona, length
    if save:
        rec = {"when": datetime.now().strftime("%Y-%m-%d %H:%M"), "q": question, "a": r.get("answer", ""),
               "refs": [c["ref"] for c in r.get("citations", [])], "mode": r.get("mode"), "persona": persona,
               "grounding": r.get("grounding"), "citation_check": r.get("citation_check"),
               "search": (r.get("search") or {}).get("expanded") or None}
        p = _chat_path(nb)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return r


def load_chat(nb, n: int = 100) -> list:
    try:
        lines = _chat_path(nb).read_text(encoding="utf-8").splitlines()
    except Exception:
        return []
    out = []
    for ln in lines[-n:]:
        try:
            out.append(json.loads(ln))
        except Exception:
            continue
    return out


def clear_chat(nb) -> Path | None:
    """Keeps a copy (chat.<time>.jsonl) instead of deleting."""
    p = _chat_path(nb)
    if not p.exists():
        return None
    dst = p.with_name(f"chat.{time.strftime('%Y%m%d-%H%M%S')}.jsonl")
    p.rename(dst)
    return dst


def _notes_path(nb) -> Path:
    return nb.dir / "outputs" / "notes.json"


def list_notes(nb) -> list:
    try:
        return json.loads(_notes_path(nb).read_text(encoding="utf-8"))
    except Exception:
        return []


def add_note(nb, text: str, title: str = "", origin: str = "manual") -> dict:
    notes = list_notes(nb)
    nid = max([int(n["id"][1:]) for n in notes if str(n.get("id", "")).startswith("N")] + [0]) + 1
    note = {"id": f"N{nid}", "title": title or _clip(text, 50), "text": text, "origin": origin,
            "when": datetime.now().strftime("%Y-%m-%d %H:%M")}
    notes.append(note)
    _notes_path(nb).parent.mkdir(parents=True, exist_ok=True)
    _notes_path(nb).write_text(json.dumps(notes, ensure_ascii=False, indent=1), encoding="utf-8")
    return note


def remove_note(nb, nid: str) -> bool:
    notes = list_notes(nb)
    keep = [n for n in notes if n.get("id") != nid]
    _notes_path(nb).write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(keep) != len(notes)


def notes_to_source(nb, ids: list | None = None) -> dict:
    notes = [n for n in list_notes(nb) if ids is None or n["id"] in ids]
    if not notes:
        raise RuntimeError("no notes to turn into a source")
    text = "\n\n".join(f"{n['title']}\n{n['text']}" for n in notes)
    return nb.add_source(text, title=f"ਨੋਟ · Notes ({len(notes)})", kind="raw")


# ══ discover sources: Wikipedia (Punjabi + English) ═════════════════════════════════════════
def _get_json(url: str, timeout: int = 20) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def search_wikipedia(query: str, langs=("pa", "en"), limit: int = 6, getter=None) -> list:
    """Search results [{lang, title, snippet, url}] from the public Wikipedia API (no key)."""
    getter = getter or _get_json
    out = []
    for lang in langs:
        q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": query, "srlimit": limit,
                                    "format": "json", "utf8": 1})
        try:
            d = getter(f"https://{lang}.wikipedia.org/w/api.php?{q}")
        except Exception as e:
            out.append({"lang": lang, "title": "", "snippet": f"(search failed: {e})", "url": "", "error": True})
            continue
        for h in (d.get("query") or {}).get("search", []):
            title = h.get("title", "")
            out.append({"lang": lang, "title": title, "words": h.get("wordcount"),
                        "snippet": html.unescape(re.sub(r"<[^>]+>", "", h.get("snippet", ""))),
                        "url": f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))})
    return out


def wikipedia_text(url: str, getter=None) -> tuple:
    """(title, plain text) of a Wikipedia article URL, through the API (clean text, no page clutter)."""
    getter = getter or _get_json
    m = re.match(r"https?://([a-z\-]+)\.(?:m\.)?wikipedia\.org/wiki/([^?#]+)", url)
    if not m:
        raise ValueError("not a Wikipedia article link")
    lang, title = m.group(1), urllib.parse.unquote(m.group(2)).replace("_", " ")
    q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "titles": title,
                                "format": "json", "redirects": 1, "utf8": 1})
    d = getter(f"https://{lang}.wikipedia.org/w/api.php?{q}")
    pages = (d.get("query") or {}).get("pages") or {}
    page = next(iter(pages.values()), {})
    text = page.get("extract") or ""
    if not text.strip():
        raise RuntimeError("the article has no text")
    text = re.sub(r"\n=+\s*([^=\n]+?)\s*=+\n", r"\n\n\1\n", text)
    return page.get("title") or title, text


def is_wikipedia(url: str) -> bool:
    return bool(re.match(r"https?://[a-z\-]+\.(?:m\.)?wikipedia\.org/wiki/", url or ""))


# ══ more source files (standard library) ═══════════════════════════════════════════════════
EXTRA_EXTS = (".docx", ".epub", ".csv", ".tsv", ".xlsx", ".pptx", ".html", ".htm")
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class _Text(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "blockquote"}
    SKIP = {"script", "style", "nav", "footer", "header", "aside", "noscript", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.title, self._in_title = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag == "title":
            self._in_title = True
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.out.append(data)

    def text(self) -> str:
        t = re.sub(r"[ \t\r\f\v]+", " ", "".join(self.out))
        return re.sub(r"\n\s*\n\s*(\n\s*)+", "\n\n", re.sub(r" *\n *", "\n", t)).strip()


def html_to_text(data: str) -> tuple:
    p = _Text()
    p.feed(data)
    return p.title.strip(), p.text()


def _pages_of(text: str, chars: int = 3000) -> list:
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    pages, cur = [], ""
    for p in paras:
        if len(cur) + len(p) > chars and cur:
            pages.append({"page": len(pages) + 1, "text": cur})
            cur = ""
        cur += ("\n\n" if cur else "") + p
    if cur:
        pages.append({"page": len(pages) + 1, "text": cur})
    return pages or [{"page": 1, "text": text}]


def _docx(path: Path) -> tuple:
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    paras = []
    for p in root.iter(_W + "p"):
        t = "".join(x.text or "" for x in p.iter(_W + "t"))
        if t.strip():
            paras.append(t.strip())
    text = "\n\n".join(paras)
    return text, _pages_of(text)


def _epub(path: Path) -> tuple:
    with zipfile.ZipFile(path) as z:
        cont = ET.fromstring(z.read("META-INF/container.xml"))
        opf_path = next(e.get("full-path") for e in cont.iter() if e.tag.endswith("rootfile"))
        opf = ET.fromstring(z.read(opf_path))
        base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
        items = {e.get("id"): e.get("href") for e in opf.iter() if e.tag.endswith("item")}
        spine = [e.get("idref") for e in opf.iter() if e.tag.endswith("itemref")]
        pages = []
        for idref in spine:
            href = items.get(idref)
            if not href:
                continue
            try:
                raw = z.read(base + urllib.parse.unquote(href)).decode("utf-8", "ignore")
            except KeyError:
                continue
            _, t = html_to_text(raw)
            if len(t.strip()) > 20:
                pages.append({"page": len(pages) + 1, "text": t})
    return "\n\n".join(p["text"] for p in pages), pages


def _rows_text(rows: list, header: list) -> list:
    out = []
    for r in rows:
        cells = [f"{h}: {v}" if h else str(v) for h, v in zip(header + [""] * len(r), r) if str(v).strip()]
        if cells:
            out.append(" · ".join(cells) + "।")
    return out


def _table_pages(rows: list, per: int = 40) -> tuple:
    rows = [[str(c).strip() for c in r] for r in rows if any(str(c).strip() for c in r)]
    if not rows:
        return "", []
    header, body = rows[0], rows[1:] or rows
    lines = _rows_text(body, header)
    pages = [{"page": i // per + 1, "text": "\n".join(lines[i:i + per])} for i in range(0, len(lines), per)]
    return "\n".join(lines), pages


def _csv(path: Path) -> tuple:
    raw = path.read_text(encoding="utf-8-sig", errors="ignore")
    try:
        dialect = csv.Sniffer().sniff(raw[:4000], delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
    return _table_pages(list(csv.reader(io.StringIO(raw), dialect)))


def _xlsx(path: Path) -> tuple:
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si"):
                shared.append("".join(t.text or "" for t in si.iter(ns + "t")))
        sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        all_rows = []
        for sh in sheets:
            for row in ET.fromstring(z.read(sh)).iter(ns + "row"):
                cells = {}
                for c in row.iter(ns + "c"):
                    ref = re.match(r"([A-Z]+)", c.get("r", "A"))
                    col = 0
                    for ch in ref.group(1):
                        col = col * 26 + ord(ch) - 64
                    v = c.find(ns + "v")
                    if c.get("t") == "s" and v is not None:
                        val = shared[int(v.text)]
                    elif c.get("t") == "inlineStr":
                        val = "".join(t.text or "" for t in c.iter(ns + "t"))
                    else:
                        val = v.text if v is not None else ""
                    cells[col] = val
                if cells:
                    all_rows.append([cells.get(i, "") for i in range(1, max(cells) + 1)])
    return _table_pages(all_rows)


def _pptx(path: Path) -> tuple:
    a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    with zipfile.ZipFile(path) as z:
        names = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                       key=lambda n: int(re.search(r"(\d+)", n.rsplit("/", 1)[1]).group(1)))
        pages = []
        for i, n in enumerate(names, 1):
            root = ET.fromstring(z.read(n))
            paras = ["".join(t.text or "" for t in p.iter(a + "t")) for p in root.iter(a + "p")]
            t = "\n".join(x for x in paras if x.strip())
            if t.strip():
                pages.append({"page": i, "text": t})
    return "\n\n".join(p["text"] for p in pages), pages


def _html_file(path: Path) -> tuple:
    title, text = html_to_text(path.read_text(encoding="utf-8", errors="ignore"))
    pages = _pages_of(text)
    if title:
        pages[0]["title"] = title
    return text, pages


def ingest_file(path) -> tuple:
    """(text, pages) for the extra file types."""
    p = Path(path).expanduser()
    ext = p.suffix.lower()
    fn = {".docx": _docx, ".epub": _epub, ".csv": _csv, ".tsv": _csv, ".xlsx": _xlsx, ".pptx": _pptx,
          ".html": _html_file, ".htm": _html_file}.get(ext)
    if fn is None:
        raise ValueError(f"unsupported file type {ext}")
    return fn(p)


def fetch_url_text(url: str, timeout: int = 30) -> tuple:
    """(title, text) of a web page with the standard library (used when requests/bs4 are missing)."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 " + USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        cs = r.headers.get_content_charset() or "utf-8"
    title, text = html_to_text(raw.decode(cs, "ignore"))
    return title or url, text


# ══ fallbacks that need no agentic_os: Tesseract OCR and the yt-dlp program ══════════════════════
OCR_HELP = ("Scanned pages need Tesseract with Punjabi: brew install tesseract tesseract-lang "
            "· ਸਕੈਨ ਕੀਤੇ ਪੰਨਿਆਂ ਲਈ Tesseract (ਪੰਜਾਬੀ) ਚਾਹੀਦਾ ਹੈ")


def tesseract() -> str | None:
    for t in (shutil.which("tesseract"), "/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract"):
        if t and os.path.exists(t):
            return t
    return None


def _ocr_langs(exe: str) -> str:
    try:
        have = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=30).stdout.split()
    except Exception:
        have = []
    langs = [x for x in ("pan", "hin", "eng") if x in have]
    return "+".join(langs) or "eng"


def ocr_image_tesseract(path) -> str:
    exe = tesseract()
    if not exe:
        raise RuntimeError(OCR_HELP)
    langs = _ocr_langs(exe)
    if "pan" not in langs:
        print("[notebook] Tesseract has no Punjabi data (pan) — " + OCR_HELP)
    r = subprocess.run([exe, str(path), "stdout", "-l", langs, "--psm", "3"], capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise RuntimeError(f"tesseract: {(r.stderr or '').strip()[-200:]}")
    return r.stdout.strip()


def ocr_pdf_tesseract(path, progress=None, dpi: int = 300) -> list:
    """Pages [{page, text}] of a scanned PDF: pdfplumber renders each page, Tesseract reads it."""
    import tempfile
    import pdfplumber
    if not tesseract():
        raise RuntimeError(OCR_HELP)
    pages = []
    with pdfplumber.open(str(path)) as pdf, tempfile.TemporaryDirectory() as td:
        n = len(pdf.pages)
        for i, pg in enumerate(pdf.pages):
            if progress:
                progress(i, n, f"OCR p.{i + 1}")
            img = os.path.join(td, f"p{i + 1}.png")
            pg.to_image(resolution=dpi).original.save(img)
            pages.append({"page": i + 1, "text": ocr_image_tesseract(img)})
    return pages


def _ytdlp() -> str:
    for t in (shutil.which("yt-dlp"), "/opt/homebrew/bin/yt-dlp", "/usr/local/bin/yt-dlp"):
        if t and os.path.exists(t):
            return t
    raise RuntimeError("yt-dlp is not installed — brew install yt-dlp deno (or run ./setup.sh)")


def youtube_cli(url: str, workdir) -> tuple:
    """(title, subtitle .vtt path or None) with the yt-dlp program (used when the Python module is missing)."""
    exe = _ytdlp()
    wd = Path(workdir)
    wd.mkdir(parents=True, exist_ok=True)
    title = subprocess.run([exe, "--skip-download", "--print", "title", url], capture_output=True, text=True,
                           timeout=180).stdout.strip() or url
    subprocess.run([exe, "--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", "pa,hi,en",
                    "--sub-format", "vtt", "-o", str(wd / "yt.%(ext)s"), url], capture_output=True, timeout=300)
    vtts = sorted(wd.glob("yt*.vtt"))
    return title, (vtts[0] if vtts else None)


def youtube_audio_cli(url: str, workdir) -> Path:
    exe = _ytdlp()
    wd = Path(workdir)
    r = subprocess.run([exe, "-x", "--audio-format", "wav", "-o", str(wd / "yt_audio.%(ext)s"), url],
                       capture_output=True, text=True, timeout=1800)
    got = sorted(wd.glob("yt_audio.*"))
    if not got:
        raise RuntimeError(f"yt-dlp could not get the audio: {(r.stderr or '').strip()[-200:]}")
    return got[0]
