# -*- coding: utf-8 -*-
"""
test_notebook_deep.py — 📚 does the Notebook really read the whole source? (2026-11-16)

Measured on a made-up 30-chapter book in which every chapter has its own instrument, maker and year, so it is
easy to count how many chapters the model was shown:
  • what the model used to be given (a few evenly spaced pieces) vs what it is given now
  • 📚 Read everything: every part read, invented facts thrown out, wrong references corrected, work kept
  • source guide, coverage report on every output, every output kept
  • citations in chat answers checked against the passage they name
  • a question in English finds a Punjabi passage (the model rewrites the question; without a model it says so)
  • the search index gives the same ranking as before, faster
A fake model is used (tools/fake_notebook.py + a stricter one here), so this runs anywhere.
"""
from __future__ import annotations

import os
import re
import sys
import json
import math
import time
import shutil
import tempfile
from collections import Counter
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
sys.path.insert(0, str(_R / "tools"))
import amrit_paths  # noqa: E402,F401

TMP = Path(tempfile.mkdtemp(prefix="nbdeep_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(TMP / "cfg")

import virasat_notebook as vn          # noqa: E402
import notebook_plus as nplus          # noqa: E402
import notebook_deep as nd             # noqa: E402
import virasat_brain                   # noqa: E402
from fake_notebook import SAMPLE, install   # noqa: E402

vn.NOTEBOOKS = TMP / "notebooks"
vn.NOTEBOOKS.mkdir()
OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


FB = install()

# ── a 30-chapter book: every chapter has its own instrument, maker, town and year ──
SAZ = ["ਰਬਾਬ", "ਸਾਰੰਦਾ", "ਤਾਊਸ", "ਦਿਲਰੁਬਾ", "ਇਸਰਾਜ", "ਪਖਾਵਜ", "ਜੋੜੀ", "ਤਬਲਾ", "ਸਾਰੰਗੀ", "ਤਾਨਪੁਰਾ",
       "ਸਿਤਾਰ", "ਸਰੋਦ", "ਬੰਸਰੀ", "ਸ਼ਹਿਨਾਈ", "ਅਲਗੋਜ਼ਾ", "ਤੂੰਬੀ", "ਢੋਲ", "ਢੋਲਕੀ", "ਚਿਮਟਾ", "ਖੜਤਾਲ",
       "ਹਾਰਮੋਨੀਅਮ", "ਸੰਤੂਰ", "ਵੀਣਾ", "ਮ੍ਰਿਦੰਗ", "ਨਗਾਰਾ", "ਬੁਗਚੂ", "ਘੜਾ", "ਕਾਟੋ", "ਸੱਪ", "ਇਕਤਾਰਾ"]
MAKER = ["ਭਾਈ ਫ਼ਿਰੰਦਾ", "ਭਾਈ ਸੱਤਾ", "ਭਾਈ ਬਲਵੰਡ", "ਉਸਤਾਦ ਕਰੀਮ", "ਬਾਬਾ ਮੰਗਲ", "ਭਾਈ ਜੱਸਾ", "ਮਿਸਤਰੀ ਰੁਲਦੂ", "ਉਸਤਾਦ ਨੱਥੂ",
         "ਭਾਈ ਸੰਤੂ", "ਮਿਸਤਰੀ ਬੂਟਾ"]
TOWN = ["ਅੰਮ੍ਰਿਤਸਰ", "ਲਾਹੌਰ", "ਪਟਿਆਲਾ", "ਕਪੂਰਥਲਾ", "ਮੁਲਤਾਨ", "ਜਲੰਧਰ", "ਨਾਭਾ", "ਤਰਨ ਤਾਰਨ", "ਗੋਇੰਦਵਾਲ", "ਕਰਤਾਰਪੁਰ"]


def chapter(i):
    s, m, t, y = SAZ[i], MAKER[i % 10], TOWN[(i * 3) % 10], 1600 + i * 11
    L = [f"ਅਧਿਆਇ {i + 1}: {s}",
         f"{s} ਦਾ ਜ਼ਿਕਰ ਸਭ ਤੋਂ ਪਹਿਲਾਂ {y} ਵਿੱਚ {t} ਦੇ ਇੱਕ ਹੱਥ-ਲਿਖਤ ਖਰੜੇ ਵਿੱਚ ਮਿਲਦਾ ਹੈ।",
         f"{t} ਵਿੱਚ {m} ਨੇ {s} ਬਣਾਉਣ ਦੀ ਆਪਣੀ ਵੱਖਰੀ ਵਿਧੀ ਚਲਾਈ, ਜੋ ਉਸ ਦੇ ਘਰਾਣੇ ਵਿੱਚ ਪੀੜ੍ਹੀ ਦਰ ਪੀੜ੍ਹੀ ਚੱਲਦੀ ਰਹੀ।"]
    for k in range(9):
        L.append(f"{s} ਬਾਰੇ ਗੱਲ ਨੰਬਰ {k + 1}: ਇਸ ਦੀ ਲੱਕੜ, ਇਸ ਦੀ ਖੱਲ ਅਤੇ ਇਸ ਦੀਆਂ ਤਾਰਾਂ ਦੀ ਚੋਣ {t} ਦੇ ਕਾਰੀਗਰ ਮੌਸਮ ਵੇਖ ਕੇ ਕਰਦੇ ਸਨ, "
                 f"ਅਤੇ {m} ਦੇ ਸ਼ਾਗਿਰਦ ਹਰ ਸਾਜ਼ ਨੂੰ ਵਜਾ ਕੇ ਪਰਖਣ ਮਗਰੋਂ ਹੀ ਕੀਰਤਨੀਆਂ ਦੇ ਹੱਥ ਦਿੰਦੇ ਸਨ।")
    L.append(f"ਇਸ ਅਧਿਆਇ ਦਾ ਨਿਚੋੜ: {s} ਦੀ ਪਰੰਪਰਾ {t} ਤੋਂ ਤੁਰੀ ਅਤੇ {y} ਤੋਂ ਲਿਖਤ ਵਿੱਚ ਦਰਜ ਹੈ।")
    return "\n\n".join(L)


BOOK = "\n\n".join(chapter(i) for i in range(30))
(TMP / "book.txt").write_text(BOOK, encoding="utf-8")
(TMP / "small.txt").write_text(SAMPLE, encoding="utf-8")


def chapters_seen(text):
    """How many of the 30 chapters does this text show the model? (a chapter counts when its instrument is named
    together with its year)"""
    return sum(1 for i in range(30) if SAZ[i] in text and str(1600 + i * 11) in text)


def chapters_named(text):
    return sum(1 for i in range(30) if SAZ[i] in text)


FITS = 80000            # a window that holds this whole book


t0 = time.time()
print(f"\n📚 1. ਕਿੰਨੀ ਕਿਤਾਬ model ਨੂੰ ਦਿਸਦੀ ਹੈ ({len(BOOK):,} ਅੱਖਰ, 30 ਅਧਿਆਇ)")
big = vn.Notebook("ਸਾਜ਼ਾਂ ਦੀ ਕਿਤਾਬ", create=True)
big.add_source(str(TMP / "book.txt"))
old = big._overview_sampled(7000)
new, inf = nd.context_for(big, 7000)
check(chapters_seen(old) < 15,
      f"BEFORE: the model was given {len(old):,} characters that name {chapters_seen(old)} of 30 chapters (evenly spaced pieces)")
check(chapters_named(new) == 30 and chapters_seen(new) >= 24 and len(new) <= 7000 * 1.15 and inf["mode"] == "digest",
      f"NOW, same budget: {len(new):,} characters name all {chapters_named(new)} chapters, {chapters_seen(new)} of them with their year "
      f"(one sentence from every part, the one that adds the most new facts)")
check(big.overview_text(7000) == new and "ਲਿਖਤ ਦਾ" in inf["label_pa"] and 0 < inf["share"] < 0.5,
      f"…and it says honestly what that is: {inf['label_en']}")
newL, infL = nd.context_for(big, FITS)
check(infL["mode"] == "whole" and infL["share"] == 1.0 and chapters_seen(newL) == 30 and "100%" in infL["label_en"],
      f"a model whose window holds the book ({FITS:,} chars) gets all of it: {infL['label_en']}")
newM, infM = nd.context_for(big, "medium")
check(infM["mode"] == "digest" and chapters_seen(newM) >= 28 and infM["share"] > 2 * inf["share"],
      f"model size 'medium': {chapters_seen(newM)}/30 chapters with their year — {infM['label_en']}")
small = vn.Notebook("ਛੋਟੀ", create=True)
small.add_source(str(TMP / "small.txt"))
ts, infs = nd.context_for(small, 7000)
check(infs["mode"] == "whole" and all(c["text"] in ts for c in small.chunks()),
      "a small source is given whole, every piece with its reference")
tf, inff = nd.context_for(big, 7000, focus="ਦਿਲਰੁਬਾ ਕਿਸ ਨੇ ਬਣਾਇਆ")
check(inff["mode"] == "focus" and "ਦਿਲਰੁਬਾ" in tf and inff["passages"] >= 4, f"a focus topic gets its matching passages: {inff['label_en']}")

print("\n📚 2. ਪੂਰੀ ਪੜ੍ਹਤ (map): ਹਰ ਹਿੱਸਾ ਪੜ੍ਹਿਆ, ਹਰ ਤੱਥ ਪਰਖਿਆ")
secs = nd.sections(big, "S1")
check(len(secs) >= 8 and sum(s["chars"] for s in secs) == sum(len(c["text"]) for c in big.chunks())
      and all(s["chars"] <= nd.SECTION_CHARS + 800 for s in secs),
      f"the book is cut into {len(secs)} parts in order, nothing left out, each about {nd.SECTION_CHARS:,} characters")

CALLS = {"map": 0, "other": 0}
_reply0 = FB.reply


def strict_reply(prompt):
    """A model that behaves like a real one on a bad day: one true fact, one true fact with a WRONG reference,
    and one invented fact."""
    if "ਇਸ ਹਿੱਸੇ ਦੇ" in prompt and '"facts"' in prompt:
        CALLS["map"] += 1
        body = prompt.split("\n\n", 1)[1]
        pieces = re.findall(r"\[(S\d+ p\.\d+)\] (.+)", body)
        sents = [(r, s.strip()) for r, t in pieces for s in nplus._SENT.split(t) if len(s.strip()) > 40]
        a, b = sents[0], sents[-1]
        wrong = "S1 p.999"
        return {"facts": [{"fact": a[1], "ref": a[0]}, {"fact": b[1], "ref": wrong},
                          {"fact": "ਇਹ ਸਾਜ਼ ਚੰਦਰਮਾ ਉੱਤੇ ਜਪਾਨੀ ਵਿਗਿਆਨੀਆਂ ਨੇ ਪਲਾਸਟਿਕ ਤੋਂ ਤਿਆਰ ਕੀਤਾ ਸੀ।", "ref": a[0]}]}
    CALLS["other"] += 1
    if '"topics"' in prompt and STATE["guide"] == "good":                 # a guide written from the facts it was given
        facts = [re.sub(r" \[S\d+ p\.\d+\]$", "", ln[2:]) for ln in prompt.split("\n") if ln.startswith("- ")]
        return {"summary": " ".join(facts[:3]), "topics": [SAZ[0], SAZ[1], "ਕੀਰਤਨੀਏ"], "questions": [f"{SAZ[0]} ਕਿੱਥੋਂ ਤੁਰੀ?"]}
    return _reply0(prompt)


STATE = {"guide": "good"}


FB.reply = strict_reply
FB.mode = "ok"
notes = nd.section_notes(big, "S1", brain="auto")
allf = [f for s in notes["sections"] for f in s["facts"]]
check(notes["complete"] and notes["total"] == len(secs) and notes["ai"] == len(secs) and CALLS["map"] == len(secs),
      f"every one of the {len(secs)} parts was read by the model (one call each)")
check(not any("ਚੰਦਰਮਾ" in f["fact"] for f in allf) and sum(s["dropped"] for s in notes["sections"]) == len(secs),
      f"the invented fact was thrown out in every part ({sum(s['dropped'] for s in notes['sections'])} dropped) — its words are not in the text")
refs_ok = all(any(nd.check_fact(big, f["fact"], f["ref"], sec)[1] == f["ref"] for sec in secs) for f in allf)
check(not any(f["ref"] == "S1 p.999" for f in allf) and refs_ok and len(allf) == 2 * len(secs),
      "the true fact with a wrong reference was kept and its reference corrected to the piece that holds it")
n_before = CALLS["map"]
notes2 = nd.section_notes(big, "S1", brain="auto")
check(CALLS["map"] == n_before and notes2["facts"] == notes["facts"], "a second time: nothing is read again (kept on disk per part)")
st = nd.notes_state(big, "S1")
check(st == {"total": len(secs), "read": len(secs), "ai": len(secs)}, f"state without any model call: {st}")

big2 = vn.Notebook("ਰੁਕ ਕੇ", create=True)
big2.add_source(str(TMP / "book.txt"))
count = {"n": 0}


def stop_after_3():
    count["n"] += 1
    return count["n"] > 3


part = nd.section_notes(big2, "S1", brain="auto", should_stop=stop_after_3)
c0 = CALLS["map"]
rest = nd.section_notes(big2, "S1", brain="auto")
check(not part["complete"] and len(part["sections"]) == 3 and rest["complete"] and CALLS["map"] - c0 == len(secs) - 3,
      f"stopped after 3 parts → later it carries on from part 4 ({CALLS['map'] - c0} more calls, not {len(secs)})")

off = vn.Notebook("ਬਿਨਾਂ AI", create=True)
off.add_source(str(TMP / "book.txt"))
c0 = CALLS["map"]
on = nd.section_notes(off, "S1", brain="offline")
src_text = off.source_text("S1")
check(CALLS["map"] == c0 and on["ai"] == 0 and on["facts"] >= len(secs) * 2
      and all(f["fact"] in re.sub(r"\s+", " ", src_text) for s in on["sections"] for f in s["facts"]),
      f"without a model: {on['facts']} facts, every one a sentence of the source itself, no model call")
up = nd.section_notes(off, "S1", brain="auto")
check(up["ai"] == len(secs), "…and when a model is there later, the same parts are read by it (no-AI notes are not kept for ever)")
FB.mode = "none"
dead = vn.Notebook("ਬੰਦ model", create=True)
dead.add_source(str(TMP / "small.txt"))
dn = nd.section_notes(dead, "S1", brain="auto")
check(dn["complete"] and dn["ai"] == 0 and dn["facts"] > 0, "a model that does not answer → the source's own key sentences, marked no-AI")
FB.mode = "ok"

print("\n📘 3. ਸਰੋਤ ਗਾਈਡ")
STATE["guide"] = "about something else"            # the stock fake model writes about the harmonium, not this book
gbad = nd.source_guide(big, "S1", brain="auto")
check(gbad["mode"] == "offline" and "[S1 p." in gbad["summary"] and "ਪੈਰਿਸ" not in gbad["summary"],
      "a summary that talks about something else is refused (its words are not in the facts) → the source's own sentences")
STATE["guide"] = "good"
g = nd.source_guide(big, "S1", brain="auto")
check(g["mode"].startswith("ai") and len(g["summary"]) > 30 and len(g["topics"]) >= 2 and g["questions"]
      and g["sections"] == len(secs) and g["ai_sections"] == len(secs),
      f"guide from the facts of all {g['sections']} parts: summary, {len(g['topics'])} topics, {len(g['questions'])} questions ({g['mode']})")
c0 = CALLS["other"]
g2 = nd.source_guide(big, "S1", brain="auto")
check(g2 == g and CALLS["other"] == c0 and nd.cached_guide(big, "S1") == g, "the guide is kept: opening the source again costs nothing")
go = nd.source_guide(off, "S1", brain="offline", force=True)
check(go["mode"] == "offline" and go["topics"] and "[S1 p." in go["summary"] and len(go["questions"]) == 3,
      f"without a model: key sentences with references, topics {go['topics'][:3]}")
md = nd.guide_markdown(g, "ਲਿਖਤ…")
check("ਸਰੋਤ ਗਾਈਡ" in md and "ਮੁੱਖ ਵਿਸ਼ੇ" in md and "ਸਾਰਾ ਸਰੋਤ" in md and "ਲਿਖਤ…" in md, "the guide page shows summary, topics, questions and how much was read")
big.set_source_enabled("S1", True)
(big.dir / "index" / "chunks.json").unlink()
src_file = big.dir / "sources" / "S1.pages.json"
pages = json.loads(src_file.read_text(encoding="utf-8"))
pages[0]["text"] = "ਨਵੀਂ ਭੂਮਿਕਾ: ਇਹ ਕਿਤਾਬ ਦੁਬਾਰਾ ਛਾਪੀ ਗਈ ਹੈ ਅਤੇ ਇਸ ਵਿੱਚ ਨਵਾਂ ਵੇਰਵਾ ਜੋੜਿਆ ਗਿਆ ਹੈ। " + pages[0]["text"]
src_file.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
big._index = None
check(nd.cached_guide(big, "S1") is None, "the source changed → its old guide is no longer offered")

print("\n✨ 4. Studio: ਕਿੰਨਾ ਪੜ੍ਹ ਕੇ ਬਣਿਆ, ਅਤੇ ਹਰ ਚੀਜ਼ ਰੱਖੀ ਜਾਂਦੀ ਹੈ")
book = vn.Notebook("Studio ਕਿਤਾਬ", create=True)
book.add_source(str(TMP / "book.txt"))
FB.prompts.clear()
r1 = book.studio("summary", brain="auto")
p1 = FB.prompts[-1]
cv1 = r1["data"]["_coverage"]
check(cv1["mode"] == "digest" and chapters_named(p1) == 30,
      f"summary, standard: the model's prompt names {chapters_named(p1)}/30 chapters — {cv1['label_en']}")
seen = []
r2 = book.studio("summary", brain="auto", depth="deep", progress=lambda p, m: seen.append((p, m)))
p2 = FB.prompts[-1]
cv2 = r2["data"]["_coverage"]
check(cv2["mode"] == "notes" and cv2["sections"] == len(secs) and cv2["ai_sections"] == len(secs) and "- " in p2
      and SAZ[0] in p2 and SAZ[29] in p2 and "ਚੰਦਰਮਾ" not in p2,
      f"summary, 📚 read everything: {cv2['label_en']}")
check(len(seen) >= len(secs) and any("ਹਿੱਸਾ" in m for _, m in seen) and all(0 <= p <= 100 for p, _ in seen),
      "…with progress shown part by part")
r3 = book.studio("summary", brain="auto", context=FITS)
check(r3["data"]["_coverage"]["mode"] == "whole" and len(FB.prompts[-1]) > 60000, "a window that holds the book: the whole book goes into the prompt")
r4 = book.studio("quiz", brain="offline")
check(r4["data"]["_coverage"]["mode"] == "offline" and "ਬਿਨਾਂ AI" in r4["data"]["_coverage"]["label_pa"], "no-AI outputs say so in the same place")
mdtxt = Path(r2["history"]).with_suffix(".md").read_text(encoding="utf-8")
check("📚" in mdtxt and "every part read" in mdtxt, "the saved Markdown carries the 'how much was read' line")
hist = book.output_history("summary")
check(len(hist) == 3 and len(book.output_history()) == 4 and len({h["file"] for h in hist}) == 3
      and book.last_output("summary")["_coverage"]["mode"] == "whole"
      and json.loads(Path(hist[-1]["file"]).read_text(encoding="utf-8"))["_coverage"]["mode"] == "digest",
      "three summaries made → all three kept (before: each new one replaced the last); the newest is still 'the' summary")

print("\n🔎 5. ਹਵਾਲਿਆਂ ਦੀ ਪਰਖ (chat)")
nb = vn.Notebook("ਗੱਲਬਾਤ", create=True)
nb.add_source(str(TMP / "book.txt"))
hits = nb.retrieve("ਦਿਲਰੁਬਾ ਕਿਸ ਨੇ ਬਣਾਇਆ", 6)
h0 = hits[0]
ref0 = nb._ref(h0)
sent0 = next(s for s in nplus._SENT.split(h0["text"]) if "ਦਿਲਰੁਬਾ" in s and len(s) > 40)
other = next(nb._ref(h) for h in hits if nb._ref(h) != ref0)
ans, rep = nd.verify_citations(f"{sent0} [{ref0}]", hits, nb._ref)
check(rep["ok"] == 1 and rep["fixed"] == 0 and rep["dropped"] == 0 and f"[{ref0}]" in ans, "a correct citation is kept")
ans, rep = nd.verify_citations(f"{sent0} [{other}]", hits, nb._ref)
check(rep["fixed"] == 1 and f"[{ref0}]" in ans and f"[{other}]" not in ans, f"a citation to the wrong page ({other}) is moved to the page that says it ({ref0})")
ans, rep = nd.verify_citations(f"ਦਿਲਰੁਬਾ ਜਰਮਨੀ ਦੀ ਫ਼ੈਕਟਰੀ ਵਿੱਚ ਮਸ਼ੀਨਾਂ ਨਾਲ ਬਣਦਾ ਸੀ [{ref0}]", hits, nb._ref)
check(rep["dropped"] == 1 and "[" not in ans, "a claim no passage supports loses its citation (it must not look sourced)")
ans, rep = nd.verify_citations(f"{sent0} [{ref0}]\nਇਹ ਸਿੱਧੀ ਗੱਲ ਹੈ।", hits, nb._ref)
check(ans.endswith("ਇਹ ਸਿੱਧੀ ਗੱਲ ਹੈ।") and rep["refs"] == [ref0], "text without citations is left as it is")
virasat_brain.ask = lambda prompt, **k: (virasat_brain.LAST_BACKEND.__setitem__("name", "fake"), f"{sent0} [{other}]\nਦਿਲਰੁਬਾ ਇਸ ਤਰ੍ਹਾਂ ਬਣਿਆ।")[1]
a = nb.ask("ਦਿਲਰੁਬਾ ਕਿਸ ਨੇ ਬਣਾਇਆ?", brain="auto")
check(a["mode"].startswith("llm") and a["citation_check"] == {"ok": 0, "fixed": 1, "dropped": 0}
      and [c["ref"] for c in a["citations"]] == [ref0] and f"[{ref0}]" in a["answer"],
      f"in a real answer: the model cited {other}, the answer shown cites {ref0} — and reports the fix")
virasat_brain.ask = lambda prompt, **k: f"ਦਿਲਰੁਬਾ ਜਰਮਨੀ ਦੀ ਫ਼ੈਕਟਰੀ ਵਿੱਚ ਮਸ਼ੀਨਾਂ ਨਾਲ ਬਣਦਾ ਸੀ [{ref0}]"
a = nb.ask("ਦਿਲਰੁਬਾ ਕਿਸ ਨੇ ਬਣਾਇਆ?", brain="auto")
check(a["mode"] == "extractive" and "ਜਰਮਨੀ" not in a["answer"] and a["citations"],
      "an invented answer is not shown at all: the source's own sentences are given instead")
seen_prompts = []
virasat_brain.ask = lambda prompt, **k: (seen_prompts.append(prompt), f"{sent0} [{ref0}]")[1]
nplus.chat(nb, "ਦਿਲਰੁਬਾ ਕਿਸ ਨੇ ਬਣਾਇਆ?", brain="auto", save=False)
n_small = len(re.findall(r"^\[S1 p\.\d+\] ", seen_prompts[-1], flags=re.M))
nplus.chat(nb, "ਦਿਲਰੁਬਾ ਕਿਸ ਨੇ ਬਣਾਇਆ?", brain="auto", save=False, length="long", context="large")
n_large = len(re.findall(r"^\[S1 p\.\d+\] ", seen_prompts[-1], flags=re.M))
check(n_small == 4 and n_large == 18 and "4-6 sentences" in seen_prompts[-1] and "4-6 sentences" not in seen_prompts[-2],
      f"answer length and model size reach the model: {n_small} passages → {n_large} passages, 'longer' asks for 4–6 sentences")
virasat_brain.ask = FB.ask

print("\n🌐 6. ਅੰਗਰੇਜ਼ੀ ਸਵਾਲ, ਪੰਜਾਬੀ ਸਰੋਤ")
sm = vn.Notebook("ਭਾਸ਼ਾ", create=True)
sm.add_source(str(TMP / "small.txt"))
check(nd.script_of("Who made the gramophone?") == "en" and nd.sources_script(sm) == "pa" and nd.script_of("१८८७ में") == "hi",
      "the scripts of the question and of the sources are recognised")
q = "Who made the gramophone?"
plain = sm.retrieve(q, 6)
hits0, how0 = nd.smart_retrieve(sm, q, 6, brain="offline")
check(not any("ਬਰਲਿਨਰ" in h["text"] and h["score"] > 0.3 for h in plain) and how0["expanded"] == [] and "no model" in how0["why"],
      "without a model an English question cannot be matched to Punjabi words — and the result says why")
FB.reply = _reply0
hits1, how1 = nd.smart_retrieve(sm, q, 6, brain="auto")
check(how1["why"] == "cross-language" and how1["expanded"] and hits1 and "ਬਰਲਿਨਰ" in hits1[0]["text"],
      f"with a model the question is rewritten in Punjabi ({how1['expanded'][0]}) and the right passage comes first")
a = sm.ask(q, brain="auto", lang="en")
check(a["mode"].startswith("llm") and a["search"]["expanded"] and any("ਬਰਲਿਨਰ" in c["text"] for c in a["citations"]),
      "…so the English question is answered from the Punjabi source, with its citation")
n_prompts = len(FB.prompts)
nd.smart_retrieve(sm, q, 6, brain="auto")
hp, howp = nd.smart_retrieve(sm, "ਗ੍ਰਾਮੋਫ਼ੋਨ ਕਿਸ ਨੇ ਬਣਾਇਆ?", 6, brain="auto")
check(len(FB.prompts) == n_prompts and howp["expanded"] == [],
      "the rewrite is asked for once per question, and never for a question already in the sources' language")

print("\n⚡ 7. ਖੋਜ ਦਾ index: ਉਹੀ ਨਤੀਜੇ, ਘੱਟ ਕੰਮ")


class OldIndex:
    """The index as it was before 2026-11-16 (every piece scored in a loop for every question)."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.tok = [vn._tokens(c["text"]) for c in chunks]
        self.tri = [vn._trigrams(c["text"]) for c in chunks]
        self.df = Counter()
        for toks in self.tok:
            for t in set(toks):
                self.df[t] += 1
        self.N = max(1, len(chunks))
        self.avgdl = sum(len(t) for t in self.tok) / self.N if self.N else 1.0

    def _bm25(self, q, i, k1=1.5, b=0.75):
        toks = self.tok[i]
        if not toks:
            return 0.0
        tf = Counter(toks)
        dl = len(toks)
        score = 0.0
        for term in q:
            if term not in tf:
                continue
            idf = math.log(1 + (self.N - self.df[term] + 0.5) / (self.df[term] + 0.5))
            f = tf[term]
            score += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / self.avgdl))
        return score

    def search(self, query, k=6):
        q = vn._tokens(query)
        qt = vn._trigrams(query)
        scored = []
        for i, c in enumerate(self.chunks):
            s1 = self._bm25(q, i)
            s2 = len(qt & self.tri[i]) / max(1, len(qt)) if qt else 0.0
            scored.append((s1, s2, i))
        max1 = max((s[0] for s in scored), default=0) or 1.0
        ranked = sorted(((0.7 * s1 / max1 + 0.3 * s2, i) for s1, s2, i in scored), key=lambda x: (-x[0], x[1]))
        return [(round(sc, 3), self.chunks[i]) for sc, i in ranked[:k] if sc > 0]


cs = book.chunks()
QS = ["ਦਿਲਰੁਬਾ ਕਿਸ ਨੇ ਬਣਾਇਆ", "1699 ਵਿੱਚ ਕੀ ਹੋਇਆ", "ਪਟਿਆਲਾ ਦੇ ਕਾਰੀਗਰ", "ਤਾਨਪੁਰਾ ਦੀ ਪਰੰਪਰਾ ਕਿੱਥੋਂ ਤੁਰੀ", "ਭਾਈ ਫ਼ਿਰੰਦਾ ਰਬਾਬ",
      "ਖੱਲ ਅਤੇ ਤਾਰਾਂ ਦੀ ਚੋਣ", "ਅਧਿਆਇ 17", "ਹਾਰਮੋਨੀਅਮਾਂ", "ਕੀਰਤਨੀਆਂ ਦੇ ਹੱਥ", "xyz ਕੁਝ ਨਹੀਂ", "ਸੰਤੂਰ 1831", "ਮੁਲਤਾਨ ਲਾਹੌਰ"]
oi, ni = OldIndex(cs), vn._Index(cs)
same = all([(s, c["idx"], c["page"]) for s, c in oi.search(q_, 8)] == [(s, c["idx"], c["page"]) for s, c in ni.search(q_, 8)] for q_ in QS)
check(same, f"the new index returns exactly the same passages, scores and order as the old one ({len(QS)} questions, {len(cs)} pieces)")
many = [dict(c, idx=j * 1000 + c["idx"]) for j in range(40) for c in cs]                # ~40 books
oi2, ni2 = OldIndex(many), vn._Index(many)
t = time.time()
for q_ in QS:
    oi2.search(q_, 8)
t_old = (time.time() - t) / len(QS)
t = time.time()
for q_ in QS:
    ni2.search(q_, 8)
t_new = (time.time() - t) / len(QS)
check(t_new < t_old / 2, f"on {len(many):,} pieces (about 40 such books) one search takes {t_new * 1000:.0f} ms instead of {t_old * 1000:.0f} ms")

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
for b in BAD:
    print("   ❌", b)
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if BAD else 0)
