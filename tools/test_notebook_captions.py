# -*- coding: utf-8 -*-
"""
test_notebook_captions.py — a long video's captions as a Notebook source (2026-11-25)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Found by asking the same questions in Google's Gemini Notebook (NotebookLM) and in ours, on the user's own source:
a 90-minute katha video whose YouTube captions have no punctuation. Gemini answered right, but its citation
highlighted the whole transcript. Ours was worse: the whole video was ONE page and ONE passage (68,000
characters), so search and citations could not point anywhere. Now: pages of ~45 s with their start time,
passages of ≤ 700 characters, citations like [S1 20:15], and a YouTube citation opens the video at that moment.

The text below is short real excerpts of that video's captions (the same words, same lack of punctuation),
with kirtan repetition between them, in YouTube's rolling-caption VTT shape.
Run: .venv/bin/python tools/test_notebook_captions.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_R))
TMP = Path(tempfile.mkdtemp(prefix="nbcap_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(TMP / "cfg")
import amrit_paths  # noqa: E402,F401
import virasat_notebook as vn   # noqa: E402
import notebook_deep as nd      # noqa: E402

vn.NOTEBOOKS = TMP / "notebooks"     # never in the real notebooks folder
vn.NOTEBOOKS.mkdir()

T0 = time.time()
ok = bad = 0


def check(cond, msg):
    global ok, bad
    if cond:
        ok += 1
        print(f"  ✅ {msg}")
    else:
        bad += 1
        print(f"  ❌ {msg}")


KIRTAN = ["ਸੇਖ ਫਰੀਦੈ ਖੈਰ ਦੀਜੈ ਬੰਦਗੀ ਤੇਰੀ ਬਨਹਿ ਖੁਦਾਏ ਤੂੰ ਬਖਸੰਦਗੀ", "ਸਾਈ ਦੈ ਦਰਬਾਰ ਮਤਿ ਸਰਮਿੰਦਾ ਥੀਵਹੀ",
          "ਫਰੀਦਾ ਕਾਲੇ ਮੈਡੇ ਕਪੜੇ ਕਾਲਾ ਮੈਡਾ ਵੇਸ ਗੁਨਹੀ ਭਰਿਆ ਮੈ ਫਿਰਾ ਲੋਕ ਕਹੈ ਦਰਵੇਸ", "ਵਾਹਿਗੁਰੂ ਵਾਹਿਗੁਰੂ ਵਾਹਿਗੁਰੂ ਵਾਹਿਗੁਰੂ ਜੀ",
          "ਮਉਲੀ ਧਰਤੀ ਮਉਲਿਆ ਆਕਾਸ ਘਟਿ ਘਟਿ ਮਉਲਿਆ ਆਤਮ ਪਰਗਾਸ", "ਸਚੇ ਪਾਤਿਸ਼ਾਹ ਗਰੀਬ ਤੇਰੀ ਸਿਫਤ ਸਚੇ ਪਾਤਿਸ਼ਾਹ ਅਚਰਜ ਤੇਰੀ ਕੁਦਰਤ"]
NAAD = ("ਭਗਤ ਫਰੀਦ ਜੀ ਦੇ ਪਾਵਨ ਸਲੋਕਾਂ ਦੀ ਵਿਚਾਰ ਅੱਜ ਸਾਂਝੀ ਕਰਨਗੇ ਸਨਮਾਨ ਮਾਨਯੋਗ ਡਾਇਰੈਕਟਰ ਨਾਦ ਪ੍ਰਗਾਸ ਸੰਸਥਾ ਪ੍ਰੋਫੈਸਰ "
        "ਜਗਦੀਸ਼ ਸਿੰਘ ਜੀ ਜਿਨਾਂ ਦੀ ਸਾਨੂੰ ਕਈ ਦਿਨਾਂ ਤੋਂ ਉਡੀਕ ਸੀ ਅੱਜ ਦੇ ਪ੍ਰਸੰਗ ਲਈ ਬਹੁਤ ਸਾਰੇ ਸਰੋਤੇ ਪੁੱਛਦੇ ਨੇ")
SLOK = ("ਉਸ ਦੇ ਉੱਤੇ ਹੀ ਧਿਆਨ ਦੇ ਦਿੱਤਾ ਜਾਂਦਾ ਕਿ ਬਾਬਾ ਫਰੀਦ ਸਾਹਿਬ ਦੀ ਬਾਣੀ ਨੂੰ ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਦੇ ਵਿੱਚੋਂ ਦੀ ਦੇਖੋ ਕਿ "
        "112 ਸਲੋਕ ਹਨ ਚਾਰ ਸ਼ਬਦ ਹਨ ਉਹਨਾਂ ਦਾ ਥੋੜਾ ਰਾਗ ਦੱਸ ਕੇ ਉਹਦੇ ਵਿੱਚ ਕੀ ਅਰਥ ਦਿੱਤੇ ਗਏ ਹਨ")
SAMA = ("ਉਹ ਦਰਵੇਸ਼ ਉਸ ਪਰੰਪਰਾ ਚ ਪੈਦਾ ਹੋ ਰਹੇ ਹਨ ਉਹਨਾਂ ਦਾ ਸਮਾਂ ਬਾਬਾ ਜੀ ਕਹਿੰਦੇ ਸੀ ਦੱਸੋ ਸੋ ਉਹਨਾਂ ਦਾ ਸਮਾਂ 1173 ਈਸਵੀ ਦਾ "
        "ਹੈ ਜਦੋਂ ਮੰਗੋਲਾਂ ਨੇ ਹਮਲੇ ਕੀਤੇ ਉਹ ਇੱਥੇ ਆਏ")
SIDDHARTH = ("ਇੱਕ ਨੋਵਲ ਜਰਮਨ ਰਾਈਟਰ ਦਾ ਹਰਮਨ ਹੈਸ ਦਾ ਸਿਧਾਰਥ ਨਾਵਲ ਹ ਸਿਧਾਰਥ ਨਾਵਲ ਦੇ ਵਿੱਚ ਦੋ ਬੱਚੇ ਘਰੋਂ ਨਿਕਲਦੇ ਆ "
             "ਕਿ ਅਸੀਂ ਗਿਆਨ ਪ੍ਰਾਪਤ ਕਰਨਾ")


def stamp(sec):
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"


def words_cues(text, t, per=4, dt=2.0):
    """YouTube auto-caption style: each cue shows the previous line again, then a new one."""
    w = text.split()
    lines = [" ".join(w[i:i + per]) for i in range(0, len(w), per)]
    cues, prev = [], ""
    for ln in lines:
        cues.append((t, t + dt, (prev + "\n" + ln).strip()))
        prev, t = ln, t + dt
    return cues, t


cues, t = [], 0.0
plan = [(KIRTAN, 840), (NAAD, None), (KIRTAN, 300), (SLOK, None), (SIDDHARTH, None), (KIRTAN, 1800), (SAMA, None),
        (KIRTAN, 1500)]
marks = {}
for item, secs in plan:
    if secs:                                      # kirtan between the talk's parts
        end = t + secs
        k = 0
        while t < end:
            c, t = words_cues(item[k % len(item)], t)
            cues += c
            k += 1
    else:
        marks[item[:20]] = t
        c, t = words_cues(item, t)
        cues += c
vtt = TMP / "katha.vtt"
vtt.write_text("WEBVTT\nKind: captions\nLanguage: pa\n\n" + "\n\n".join(f"{stamp(a)} --> {stamp(b)}\n{x}" for a, b, x in cues),
               encoding="utf-8")
T_NAAD, T_SLOK, T_SAMA = marks[NAAD[:20]], marks[SLOK[:20]], marks[SAMA[:20]]
print(f"\n1. Captions → pages with times  (video {t / 60:.0f} min, {len(cues)} cues)")
text, pages = vn._vtt_source(vtt, "Gur Bhagati Shabad Jaap 2026")
check(len(pages) > 80 and all("t_start" in p for p in pages), f"{len(pages)} pages, each with its start time (not one page for the whole video)")
check(text.count("112 ਸਲੋਕ") == 1 and text.count("ਸਾਈ ਦੈ ਦਰਬਾਰ") > 20,
      "rolling captions: a scrolled line is kept once, a kirtan line sung again later is kept")
gaps = [b["t_start"] - a["t_start"] for a, b in zip(pages, pages[1:])]
check(max(gaps) <= vn.VTT_PAGE_SEC + 4, f"pages are about {vn.VTT_PAGE_SEC} s long (longest {max(gaps):.0f} s)")

print("\n2. The source in a notebook: passages, search, citations")
nb = vn.Notebook("ਕਥਾ ਪਰਖ", create=True)
src = nb.add_source(str(vtt), title="Gur Bhagati Shabad Jaap 2026")
check(src["kind"] == "subtitles" and src["pages"] == len(pages), "a .vtt file is a source of its own kind")
ch = nb.chunks()
check(max(len(c["text"]) for c in ch) <= vn.CHUNK_CHARS, f"{len(ch)} passages, the longest {max(len(c['text']) for c in ch)} characters (limit {vn.CHUNK_CHARS})")


def top_ref(q, needle):
    hits = nb.retrieve(q, k=4)
    first = hits[0] if hits else {}
    return needle in first.get("text", ""), nb._ref(first) if first else "", first


def mmss(sec):
    m, s = divmod(int(sec), 60)
    return f"{m:02d}:{s:02d}"


for q, needle, at in (("ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਵਿੱਚ ਬਾਬਾ ਫਰੀਦ ਜੀ ਦੇ ਕਿੰਨੇ ਸਲੋਕ ਅਤੇ ਸ਼ਬਦ ਹਨ?", "112 ਸਲੋਕ", T_SLOK),
                      ("ਪ੍ਰੋਫੈਸਰ ਜਗਦੀਸ਼ ਸਿੰਘ ਕਿਹੜੀ ਸੰਸਥਾ ਦੇ ਡਾਇਰੈਕਟਰ ਹਨ?", "ਨਾਦ ਪ੍ਰਗਾਸ", T_NAAD),
                      ("ਬਾਬਾ ਫਰੀਦ ਜੀ ਦਾ ਸਮਾਂ ਕਿਹੜਾ ਸੀ?", "1173", T_SAMA)):
    found, ref, first = top_ref(q, needle)
    sec = first.get("t_start") or 0
    check(found and abs(sec - at) <= vn.VTT_PAGE_SEC + 4,
          f"“{q[:34]}…” → the first passage holds “{needle}”, cited [{ref}] (said at {mmss(at)})")

print("\n3. Answers without AI, and a wrong citation from a model")
r = nb.ask("ਬਾਬਾ ਫਰੀਦ ਜੀ ਦੇ ਕਿੰਨੇ ਸਲੋਕ ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਵਿੱਚ ਹਨ?", brain="none")
refs = [c["ref"] if isinstance(c, dict) else c for c in r.get("citations", [])]
def secs(ref):
    m, s_ = ref.split()[1].split(":")
    return int(m) * 60 + int(s_)


check("112" in r["answer"] and refs and 0 <= T_SLOK - secs(refs[0]) <= vn.VTT_PAGE_SEC + 2,
      f"no-AI answer quotes the passage, first citation [{refs[0] if refs else ''}] — the page in which {mmss(T_SLOK)} falls")
hits = nb.retrieve("112 ਸਲੋਕ ਚਾਰ ਸ਼ਬਦ", k=4) + nb.retrieve("ਵਾਹਿਗੁਰੂ ਸਾਈ ਦੈ ਦਰਬਾਰ", k=2)
wrong = nb._ref(hits[-1])
fixed, rep = nd.verify_citations(f"ਬਾਬਾ ਫਰੀਦ ਸਾਹਿਬ ਦੀ ਬਾਣੀ ਵਿੱਚ 112 ਸਲੋਕ ਹਨ ਚਾਰ ਸ਼ਬਦ ਹਨ [{wrong}]", hits, nb._ref)
check(rep["fixed"] == 1 and f"[{nb._ref(hits[0])}]" in fixed, f"a model's wrong time [{wrong}] is moved to the passage that says it [{nb._ref(hits[0])}]")
long_ref = nd._REF.search("ਦੇਖੋ [S1 102:05]")
check(long_ref is not None, "times past 99 minutes are references too ([S1 102:05])")

print("\n4. YouTube: a citation opens the video at that moment; old notebooks are re-cut")
nb.meta["sources"][0].update(kind="youtube", origin="https://www.youtube.com/watch?v=nZeYs15kKx4")
link = nb.ref_link(f"S1 {mmss(T_SLOK)}")
check(link == f"https://www.youtube.com/watch?v=nZeYs15kKx4&t={int(T_SLOK) // 60 * 60 + int(T_SLOK) % 60}",
      f"[S1 {mmss(T_SLOK)}] → {link}")
check(nb.ref_link("S1 p.3") is None, "a page reference has no video link")
cache = nb.dir / "index" / "chunks.json"
cache.write_text(json.dumps([{"source": "S1", "title": "x", "page": 1, "t_start": None, "idx": 0, "text": text}],
                            ensure_ascii=False), encoding="utf-8")
nb._index = None
check(max(len(c["text"]) for c in nb.chunks()) <= vn.CHUNK_CHARS, "an old notebook's giant passage is re-cut when it is opened")
check(len(vn._chunk_page("ਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖਾਲਸਾ " * 2000)) > 50, "any text without ।, . or ? is cut on word boundaries")

print(f"\n{ok}/{ok + bad} ਠੀਕ · {time.time() - T0:.0f}s")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if bad else 0)
