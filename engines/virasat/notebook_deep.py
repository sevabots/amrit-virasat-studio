# -*- coding: utf-8 -*-
"""
notebook_deep.py — 📚 ਪੂਰੀ ਪੜ੍ਹਤ: the Notebook reads the WHOLE of every source                    (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Why this file exists. Google's NotebookLM puts whole sources in front of its model (a very large context
window), so a summary of a book has seen the book. Our Studio outputs used to see about 7,000 characters:
a few evenly spaced pieces — roughly 1 % of a 300-page book. A local model cannot hold a book at once, so
the same result is reached in steps (map → reduce), and every step is checked against the text:

  sections(nb, sid)             the source cut into parts of about 5,000 characters, in order
  section_notes(nb, sid)        MAP: the key facts of every part, each with its reference. A fact is kept
                                only if its words are in that part; its reference is corrected to the
                                piece that really holds it. Cached per part (a part is read once).
  source_guide(nb, sid)         REDUCE: summary + key topics + questions for one source ("source guide")
  context_for(nb, budget, …)    what a Studio output gets to read:
                                  whole   everything, when the sources fit in the model's budget
                                  digest  from every part of every source, the sentences that add the most new facts
                                  notes   depth="deep": the checked facts of every part (📚 Read everything)
                                  focus   the passages that match a focus topic
                                and an honest report of how much was read
  verify_citations(answer, …)   every [S1 p.3] in a chat answer is checked against that passage: kept,
                                moved to the passage that says it (when another matches far better), or removed
  expand_queries / smart_retrieve   a question in another language or other words than the source is
                                rewritten into the source's language (by the model) and the results merged

Without a model everything still works: facts are the sources' own key sentences, marked "no AI".
Ideas from: NotebookLM's public description ("source grounding": whole sources in context, citations to
passages) and Open Notebook's README (per-source insights, context levels). No code was copied; NotebookLM's
code is closed and was not opened.

Honest limits — ਸੱਚ:
  • The checks compare words, not meaning: a fact that uses the right words wrongly can pass.
  • Notes are written in the source's own language so they can be checked; the final output may be in another.
  • 📚 Read everything costs one model call per ~5,000 characters (a 300-page book ≈ 120 calls, once; cached).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter

import notebook_plus as nplus

SECTION_CHARS = 5000
BUDGETS = {"small": 7000, "medium": 20000, "large": 60000}      # characters the model is given to read
BUDGET_NOTE = {"small": "ਛੋਟਾ · small (local models, ~7k chars)", "medium": "ਦਰਮਿਆਨਾ · medium (~20k)",
               "large": "ਵੱਡਾ · large (cloud models, ~60k)"}
FACTS_PER_SECTION = 6
MIN_FACT_GROUND = 0.6           # a fact is kept when this share of its content words is in its section
MIN_CITE_GROUND = 0.5           # a citation is kept when this share of the claim's words is in the cited passage
_REF = re.compile(r"\[(S\d+ (?:p\.\d+|\d{2,3}:\d\d))\]")
_SENT = nplus._SENT


def budget(name) -> int:
    if isinstance(name, (int, float)) and name > 0:
        return int(name)
    return BUDGETS.get(name or "small", BUDGETS["small"])


def _hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _words(text: str) -> list:
    return [w for w in nplus.content(nplus.tokens(text)) if len(w) > 2]


def _title(nb, sid: str) -> str:
    return next((s["title"] for s in nb.meta.get("sources", []) if s["id"] == sid), sid)


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਹਿੱਸੇ
# ═════════════════════════════════════════════════════════════════════════════
def source_chunks(nb, sid: str) -> list:
    return [c for c in nb.chunks() if c["source"] == sid]


def sections(nb, sid: str, size: int = SECTION_CHARS) -> list:
    """The source in order, in parts of about `size` characters. Each: i, hash, chunks, refs, text ([ref] before
    every piece), chars."""
    out, cur, n = [], [], 0
    for c in source_chunks(nb, sid):
        if cur and n + len(c["text"]) > size:
            out.append(cur)
            cur, n = [], 0
        cur.append(c)
        n += len(c["text"])
    if cur:
        out.append(cur)
    res = []
    for i, cs in enumerate(out):
        text = "\n".join(f"[{nb._ref(c)}] {c['text']}" for c in cs)
        refs = []
        for c in cs:
            r = nb._ref(c)
            if r not in refs:
                refs.append(r)
        res.append({"i": i, "hash": _hash(text), "chunks": cs, "refs": refs, "text": text,
                    "chars": sum(len(c["text"]) for c in cs)})
    return res


def _sents_of(nb, chunks: list) -> list:
    """Usable sentences of these pieces, in order (the same rules as notebook_plus.sentences)."""
    out, seen = [], set()
    for c in chunks:
        for s in (x for line in re.split(r"\n+", c["text"]) for x in _SENT.split(line)):
            s = re.sub(r"\s+", " ", s).strip()
            if not (25 <= len(s) <= 420) or s in seen:
                continue
            seen.add(s)
            toks = nplus.tokens(s)
            out.append({"text": s, "ref": nb._ref(c), "toks": toks, "content": set(nplus.content(toks)), "i": len(out)})
    return out


def _score(sents: list) -> None:
    w = nplus.term_weights(sents)
    for s in sents:
        cw = [w.get(t, 0) for t in s["content"]]
        s["score"] = sum(cw) / (math.sqrt(len(cw)) + 1) if cw else 0.0


# ═════════════════════════════════════════════════════════════════════════════
#  2. MAP — ਹਰ ਹਿੱਸੇ ਦੇ ਤੱਥ, ਪਰਖ ਕੇ
# ═════════════════════════════════════════════════════════════════════════════
def check_fact(nb, fact: str, ref: str, sec: dict):
    """Is this fact in this section, and which piece holds it? → (ok, reference to use, share of words found)."""
    words = _words(fact)
    if len(words) < 2:
        return False, ref, 0.0
    pool = set()
    per = {}
    for c in sec["chunks"]:
        t = set(nplus.tokens(c["text"]))
        pool |= t
        per.setdefault(nb._ref(c), set()).update(t)
    share = sum(1 for w in words if w in pool) / len(words)
    if share < MIN_FACT_GROUND:
        return False, ref, round(share, 2)
    best = max(per, key=lambda r: sum(1 for w in words if w in per[r]))
    best_n = sum(1 for w in words if w in per[best])
    ref = (ref or "").strip("[] ")
    if ref in per and sum(1 for w in words if w in per[ref]) >= 0.8 * best_n:
        return True, ref, round(share, 2)
    return True, best, round(share, 2)


def offline_facts(nb, sec: dict, n: int = 4) -> list:
    sents = _sents_of(nb, sec["chunks"])
    if not sents:
        return []
    picked = nplus.key_sentences(nb, n, sents=sents)
    return [{"fact": s["text"], "ref": s["ref"]} for s in sorted(picked, key=lambda s: s["i"])]


def _notes_path(nb, sid: str):
    return nb.dir / "sources" / f"{sid}.notes.json"


def _load(path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(path, d: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


MAP_PROMPT = ("ਹੇਠਾਂ ਇੱਕ ਸਰੋਤ ਦਾ ਇੱਕ ਹਿੱਸਾ ਹੈ. ਹਰ ਟੁਕੜੇ ਦੇ ਅੱਗੇ ਉਸ ਦਾ ਹਵਾਲਾ ਬਰੈਕਟ ਵਿੱਚ ਹੈ, ਜਿਵੇਂ [S1 p.3].\n"
              "ਇਸ ਹਿੱਸੇ ਦੇ {n} ਸਭ ਤੋਂ ਜ਼ਰੂਰੀ ਤੱਥ ਕੱਢੋ: ਨਾਮ, ਸਾਲ, ਥਾਵਾਂ, ਘਟਨਾਵਾਂ, ਮੁੱਖ ਗੱਲਾਂ.\n"
              "ਹਰ ਤੱਥ ਇੱਕ ਪੂਰਾ ਵਾਕ ਹੋਵੇ, ਸਰੋਤ ਦੇ ਆਪਣੇ ਸ਼ਬਦਾਂ ਅਤੇ ਆਪਣੀ ਭਾਸ਼ਾ ਵਿੱਚ (ਅਨੁਵਾਦ ਨਾ ਕਰੋ), ਅਤੇ ਨਾਲ ਉਸੇ ਟੁਕੜੇ ਦਾ ਹਵਾਲਾ.\n"
              "ਜੋ ਇਸ ਲਿਖਤ ਵਿੱਚ ਨਹੀਂ, ਉਹ ਨਾ ਲਿਖੋ. Use only this text; keep the source's own language and wording.\n"
              "ਸਿਰਫ਼ ਇਹ JSON ਵਾਪਸ ਕਰੋ: {schema}\n\n{text}")


def section_notes(nb, sid: str, brain: str = "auto", progress=None, should_stop=None, force: bool = False) -> dict:
    """MAP over the whole source. → {"sid", "sections": [{"i", "hash", "from", "to", "facts", "mode", "dropped"}],
    "total", "ai", "facts", "complete"}.   A section already read (same text) is not read again; a section that
    only has no-AI facts is read by the model when one is available now."""
    import virasat_notebook as vn
    path = _notes_path(nb, sid)
    cache = {} if force else (_load(path).get("sections") or {})
    secs = sections(nb, sid)
    out, complete = [], True
    for sec in secs:
        if should_stop and should_stop():
            complete = False
            break
        had = cache.get(sec["hash"])
        if had and (str(had.get("mode", "")).startswith("ai") or brain == "offline"):
            rec = had
        else:
            facts, mode, dropped = None, "offline", 0
            if brain != "offline":
                _say(progress, 100.0 * sec["i"] / max(1, len(secs)),
                     f"📚 {sid}: ਹਿੱਸਾ {sec['i'] + 1}/{len(secs)} ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ · reading part {sec['i'] + 1}/{len(secs)}")
                d = vn._brain_ask_json(MAP_PROMPT.format(n=FACTS_PER_SECTION, text=sec["text"],
                                                         schema='{"facts": [{"fact": "str", "ref": "str"}]}'),
                                       brain=brain, max_tokens=1200)
                good = []
                for f in (d.get("facts") if isinstance(d, dict) else None) or []:
                    if not isinstance(f, dict) or not isinstance(f.get("fact"), str):
                        continue
                    ok, ref, share = check_fact(nb, f["fact"], str(f.get("ref") or ""), sec)
                    if ok:
                        good.append({"fact": re.sub(r"\s+", " ", f["fact"]).strip(), "ref": ref})
                    else:
                        dropped += 1
                if good:
                    from virasat_brain import LAST_BACKEND
                    facts, mode = good[:FACTS_PER_SECTION + 2], f"ai:{LAST_BACKEND.get('name') or brain}"
            if not facts:
                facts, mode = offline_facts(nb, sec), "offline"
            rec = {"facts": facts, "mode": mode, "dropped": dropped}
            cache[sec["hash"]] = rec
            _save(path, {"sid": sid, "sections": cache})          # ਹਰ ਹਿੱਸੇ ਮਗਰੋਂ ਸੰਭਾਲੋ: ਰੁਕੇ ਤਾਂ ਕੰਮ ਨਾ ਜਾਵੇ
        out.append({"i": sec["i"], "hash": sec["hash"], "from": sec["refs"][0] if sec["refs"] else "",
                    "to": sec["refs"][-1] if sec["refs"] else "", "facts": rec.get("facts") or [],
                    "mode": rec.get("mode", "offline"), "dropped": rec.get("dropped", 0)})
    live = {s["hash"] for s in secs}
    if complete and set(cache) - live:                             # ਸਰੋਤ ਬਦਲਿਆ: ਪੁਰਾਣੇ ਹਿੱਸਿਆਂ ਦੇ ਨੋਟ ਹਟਾਓ
        _save(path, {"sid": sid, "sections": {h: v for h, v in cache.items() if h in live}})
    return {"sid": sid, "sections": out, "total": len(secs), "ai": sum(1 for s in out if s["mode"].startswith("ai")),
            "facts": sum(len(s["facts"]) for s in out), "complete": complete and len(out) == len(secs)}


def notes_state(nb, sid: str) -> dict:
    """How much of this source has been read already (no model call)."""
    cache = _load(_notes_path(nb, sid)).get("sections") or {}
    secs = sections(nb, sid)
    done = [cache[s["hash"]] for s in secs if s["hash"] in cache]
    return {"total": len(secs), "read": len(done), "ai": sum(1 for d in done if str(d.get("mode", "")).startswith("ai"))}


# ═════════════════════════════════════════════════════════════════════════════
#  3. REDUCE — ਸਰੋਤ ਗਾਈਡ
# ═════════════════════════════════════════════════════════════════════════════
def _spread(items: list, max_chars: int, size=len) -> list:
    """Keep evenly spaced items so their total size fits."""
    total = sum(size(x) for x in items)
    if total <= max_chars or not items:
        return list(items)
    keep = max(1, int(len(items) * max_chars / total))
    idx = sorted({int(round(i * (len(items) - 1) / max(1, keep - 1))) for i in range(keep)}) if keep > 1 else [0]
    return [items[i] for i in idx]


def offline_topics(nb, sid: str, n: int = 8) -> list:
    sents = _sents_of(nb, source_chunks(nb, sid))
    w = nplus.term_weights(sents)
    out = []
    for t, _ in sorted(w.items(), key=lambda kv: -kv[1]):
        if nplus.topic_word(t) and t not in out:
            out.append(t)
        if len(out) >= n:
            break
    return out


def _guide_path(nb, sid: str):
    return nb.dir / "sources" / f"{sid}.guide.json"


def cached_guide(nb, sid: str):
    g = _load(_guide_path(nb, sid))
    if not g:
        return None
    key = _hash("|".join(s["hash"] for s in sections(nb, sid)))
    return g if g.get("key", "").startswith(key) else None


def source_guide(nb, sid: str, brain: str = "auto", lang: str = "pa", progress=None, force: bool = False) -> dict:
    """Summary + key topics + questions for ONE source, made from the facts of every part of it."""
    import virasat_notebook as vn
    secs = sections(nb, sid)
    key = _hash("|".join(s["hash"] for s in secs)) + ":" + lang
    path = _guide_path(nb, sid)
    old = _load(path)
    if (not force and old.get("key") == key
            and (str(old.get("mode", "")).startswith("ai") or brain == "offline")):
        return old
    notes = section_notes(nb, sid, brain=brain, progress=progress)
    facts = [f for s in notes["sections"] for f in s["facts"]]
    sents = _sents_of(nb, source_chunks(nb, sid))
    top = sorted(nplus.key_sentences(nb, 5, sents=sents), key=lambda s: s["i"]) if sents else []
    topics = offline_topics(nb, sid)
    g = {"sid": sid, "title": _title(nb, sid), "key": key, "lang": lang, "mode": "offline",
         "summary": " ".join(f"{s['text']} [{s['ref']}]" for s in top),
         "topics": topics,
         "questions": [f"{t} ਬਾਰੇ ਇਹ ਸਰੋਤ ਕੀ ਦੱਸਦਾ ਹੈ?" for t in topics[:3]],
         "sections": notes["total"], "ai_sections": notes["ai"], "facts": len(facts),
         "chars": sum(s["chars"] for s in secs)}
    if brain != "offline" and facts:
        _say(progress, 96, f"📚 {sid}: ਗਾਈਡ ਲਿਖ ਰਿਹਾ ਹਾਂ · writing the guide")
        lines = _spread([f"- {f['fact']} [{f['ref']}]" for f in facts], 6000)
        lang_line = nplus.LANGS.get(lang, nplus.LANGS["pa"])[1]
        d = vn._brain_ask_json(
            "ਹੇਠਾਂ ਇੱਕ ਸਰੋਤ ਦੇ ਹਰ ਹਿੱਸੇ ਵਿੱਚੋਂ ਕੱਢੇ ਤੱਥ ਹਨ (ਕ੍ਰਮ ਵਿੱਚ, ਹਵਾਲਿਆਂ ਸਮੇਤ). ਇਨ੍ਹਾਂ ਤੋਂ ਇਸ ਸਰੋਤ ਦੀ ਗਾਈਡ ਬਣਾਓ:\n"
            "summary = 4-6 ਵਾਕਾਂ ਦਾ ਸਾਰ (ਸਰੋਤ ਕਿਸ ਬਾਰੇ ਹੈ, ਮੁੱਖ ਗੱਲਾਂ), topics = 5-8 ਮੁੱਖ ਵਿਸ਼ੇ (ਹਰੇਕ 1-3 ਸ਼ਬਦ), "
            "questions = 3 ਸਵਾਲ ਜੋ ਪਾਠਕ ਇਸ ਸਰੋਤ ਤੋਂ ਪੁੱਛ ਸਕਦਾ ਹੈ. ਸਿਰਫ਼ ਇਨ੍ਹਾਂ ਤੱਥਾਂ ਤੋਂ; ਆਪਣੇ ਕੋਲੋਂ ਕੁਝ ਨਾ ਜੋੜੋ.\n"
            f"{lang_line}\n"
            'ਸਿਰਫ਼ ਇਹ JSON ਵਾਪਸ ਕਰੋ: {"summary": "str", "topics": ["str"], "questions": ["str"]}\n\n' + "\n".join(lines),
            brain=brain, max_tokens=1200)
        if isinstance(d, dict) and isinstance(d.get("summary"), str) and len(d["summary"].strip()) >= 30:
            summ = d["summary"].strip()
            ground = None
            if lang == "pa" or not nplus._G.search(" ".join(f["fact"] for f in facts[:20])):
                pool = set()                                       # ਸਾਰ ਦੇ ਸ਼ਬਦ ਸਰੋਤ ਵਿੱਚ ਹੋਣੇ ਚਾਹੀਦੇ ਹਨ
                for c in source_chunks(nb, sid):
                    pool |= set(nplus.tokens(c["text"]))
                w = _words(summ)
                ground = round(sum(1 for x in w if x in pool) / max(1, len(w)), 2)
            if ground is None or ground >= 0.5:
                from virasat_brain import LAST_BACKEND
                g["summary"], g["mode"], g["grounding"] = summ, f"ai:{LAST_BACKEND.get('name') or brain}", ground
                ts = [str(t).strip() for t in (d.get("topics") or []) if isinstance(t, (str, int)) and str(t).strip()]
                qs = [str(q).strip() for q in (d.get("questions") or []) if isinstance(q, str) and q.strip()]
                if len(ts) >= 2:
                    g["topics"] = [t[:40] for t in ts[:8]]
                if qs:
                    g["questions"] = qs[:4]
    _save(path, g)
    return g


def guide_markdown(g: dict, text_preview: str = "") -> str:
    off = "  ·  ਬਿਨਾਂ AI (ਸਰੋਤ ਦੇ ਆਪਣੇ ਵਾਕ) · no AI" if g.get("mode") == "offline" else f"  ·  {g.get('mode')}"
    L = [f"## 📘 ਸਰੋਤ ਗਾਈਡ · Source guide{off}", "", g.get("summary") or "—", ""]
    if g.get("topics"):
        L += ["**ਮੁੱਖ ਵਿਸ਼ੇ · Key topics:** " + " · ".join(g["topics"]), ""]
    if g.get("questions"):
        L += ["**ਪੁੱਛ ਕੇ ਵੇਖੋ · Try asking:**"] + [f"- {q}" for q in g["questions"]] + [""]
    L.append(f"_ਪੜ੍ਹਿਆ · read: {g.get('sections', 0)} ਹਿੱਸੇ (ਸਾਰਾ ਸਰੋਤ, {g.get('chars', 0):,} ਅੱਖਰ) · "
             f"{g.get('facts', 0)} ਤੱਥ · model ਨੇ ਪੜ੍ਹੇ {g.get('ai_sections', 0)}/{g.get('sections', 0)} ਹਿੱਸੇ_")
    if text_preview:
        L += ["", "---", "", "```", text_preview, "```"]
    return "\n".join(L)


# ═════════════════════════════════════════════════════════════════════════════
#  4. Studio ਨੂੰ ਪੜ੍ਹਨ ਲਈ ਕੀ ਮਿਲੇ
# ═════════════════════════════════════════════════════════════════════════════
def _digest_source(nb, cs: list, max_chars: int) -> tuple:
    """One sentence from each of n equal parts of the source, in order: the sentence that adds the most NEW
    information (names, years, terms not yet covered by the sentences already chosen), so repeated wording does
    not crowd out the facts; ties go to the more central sentence. → (lines, parts)
    Terms that occur only once in a long source are not counted (in scanned books those are mostly OCR errors)."""
    sents = _sents_of(nb, cs)
    if not sents:
        return [f"[{nb._ref(c)}] {c['text']}" for c in _spread(cs, max_chars, lambda c: len(c["text"]) + 14)], len(cs)
    _score(sents)
    df = Counter()
    for s in sents:
        s["info"] = {t for t in s["toks"] if len(t) >= 2 and t not in nplus.STOP}        # ਸਾਲ / ਅੰਕ ਵੀ ਗਿਣੇ ਜਾਂਦੇ ਹਨ
        df.update(s["info"])
    ns = len(sents)
    min_df = 2 if ns >= 50 else 1
    idf = {t: math.log(1 + ns / (1 + d)) for t, d in df.items() if d >= min_df}
    top = max((s["score"] for s in sents), default=0) or 1.0
    avg = sum(len(s["text"]) + 14 for s in sents) / len(sents)
    n = int(max(1, min(len(sents), max_chars // max(1.0, avg))))
    lines, used, covered = [], 0, set()
    for k in range(n):
        a, b = k * len(sents) // n, (k + 1) * len(sents) // n
        if b <= a:
            continue
        s = max(sents[a:b], key=lambda x: (sum(idf.get(t, 0.0) for t in x["info"] - covered) / math.sqrt(len(x["info"]) + 1)
                                           + 0.3 * x["score"] / top))
        covered |= s["info"]
        line = f"[{s['ref']}] {s['text']}"
        if used + len(line) > max_chars and lines:
            break
        s["picked"] = True
        lines.append((s["i"], line))
        used += len(line) + 1
    # ਜੇ ਥਾਂ ਬਚੀ ਹੈ (ਛੋਟੇ ਵਾਕ ਚੁਣੇ ਗਏ): ਹਰ ਹਿੱਸੇ ਵਿੱਚੋਂ ਅਗਲਾ ਸਭ ਤੋਂ ਨਵੀਂ ਗੱਲ ਵਾਲਾ ਵਾਕ, ਜਦ ਤੱਕ ਥਾਂ ਭਰ ਨਾ ਜਾਵੇ
    for _ in range(4):
        added = False
        for k in range(n):
            a, b = k * len(sents) // n, (k + 1) * len(sents) // n
            rest = [x for x in sents[a:b] if not x.get("picked")]
            if not rest:
                continue
            s = max(rest, key=lambda x: (sum(idf.get(t, 0.0) for t in x["info"] - covered) / math.sqrt(len(x["info"]) + 1)
                                         + 0.3 * x["score"] / top))
            line = f"[{s['ref']}] {s['text']}"
            if used + len(line) + 1 > max_chars:
                continue
            s["picked"] = True
            covered |= s["info"]
            lines.append((s["i"], line))
            used += len(line) + 1
            added = True
        if not added:
            break
    return [ln for _, ln in sorted(lines)], n


def context_for(nb, budget_chars=7000, focus: str = "", depth: str = "standard", brain: str = "auto",
                progress=None) -> tuple:
    """The text a Studio output reads, and an honest account of it.
    → (text, {"mode", "chars", "total_chars", "share", "sources", "label_pa", "label_en", …})"""
    budget_chars = budget(budget_chars)
    srcs = nb.enabled_sources()
    chunks = nplus.active_chunks(nb)
    total = sum(len(c["text"]) for c in chunks)
    info = {"mode": "none", "chars": 0, "total_chars": total, "share": 0.0, "sources": len(srcs), "budget": budget_chars}
    if not chunks:
        return "", info
    by = {}
    for c in chunks:
        by.setdefault(c["source"], []).append(c)

    def done(text, **kw):
        text = text[: int(budget_chars * 1.15)]
        info.update(kw, chars=len(text))
        info["share"] = round(min(1.0, sum(len(x) for x in re.sub(r"\[[^\]]{1,14}\] ?|^## .*$", "", text, flags=re.M)) / max(1, total)), 3) \
            if kw.get("mode") not in ("whole", "notes") else (1.0 if kw.get("mode") == "whole" else info.get("share", 0.0))
        info["label_pa"], info["label_en"] = coverage_label(info)
        return text, info

    if focus:
        hits = nb.retrieve(focus, max(8, budget_chars // 900))
        if hits:
            return done("\n\n".join(f"[{nb._ref(c)}] {c['text']}" for c in hits), mode="focus", passages=len(hits))

    if depth == "deep":
        parts, n_facts, kept, n_sec, n_ai = [], 0, 0, 0, 0
        per_src = {}
        for i, s in enumerate(srcs):
            if s["id"] not in by:
                continue
            notes = section_notes(nb, s["id"], brain=brain,
                                  progress=(lambda p, m, i=i: _say(progress, (i * 100 + p) / max(1, len(srcs)), m)))
            per_src[s["id"]] = [f for sec in notes["sections"] for f in sec["facts"]]
            n_sec += notes["total"]
            n_ai += notes["ai"]
            n_facts += notes["facts"]
        all_len = sum(len(f["fact"]) + 16 for fs in per_src.values() for f in fs) or 1
        for s in srcs:
            fs = per_src.get(s["id"]) or []
            if not fs:
                continue
            share = max(400, int((budget_chars - 40 * len(per_src)) * sum(len(f["fact"]) + 16 for f in fs) / all_len))
            keep = _spread(fs, share, lambda f: len(f["fact"]) + 16)
            kept += len(keep)
            parts.append(f"## {s['id']} {s['title']}\n" + "\n".join(f"- {f['fact']} [{f['ref']}]" for f in keep))
        if parts:
            info["share"] = 1.0
            return done("\n\n".join(parts), mode="notes", facts=n_facts, facts_used=kept, sections=n_sec, ai_sections=n_ai)

    overhead = sum(len(s["title"]) + 12 for s in srcs) + 14 * len(chunks)
    if total + overhead <= budget_chars:
        parts = [f"## {s['id']} {s['title']}\n" + "\n".join(f"[{nb._ref(c)}] {c['text']}" for c in by[s["id"]])
                 for s in srcs if s["id"] in by]
        return done("\n\n".join(parts), mode="whole")

    parts, n_parts = [], 0
    for s in srcs:
        cs = by.get(s["id"])
        if not cs:
            continue
        mine = max(500, int((budget_chars - 30 * len(by)) * sum(len(c["text"]) for c in cs) / max(1, total)))
        lines, n = _digest_source(nb, cs, mine)
        n_parts += n
        parts.append(f"## {s['id']} {s['title']}\n" + "\n".join(lines))
    return done("\n\n".join(parts), mode="digest", parts=n_parts)


def coverage_label(info: dict) -> tuple:
    m, pct = info.get("mode"), int(round(100 * info.get("share", 0)))
    if m == "whole":
        return ("📖 ਸਾਰੀ ਲਿਖਤ ਪੜ੍ਹੀ ਗਈ (100%)", "📖 read the whole text (100%)")
    if m == "notes":
        return (f"📚 ਪੂਰੀ ਪੜ੍ਹਤ: ਹਰ ਹਿੱਸਾ ਪੜ੍ਹਿਆ — {info.get('sections', 0)} ਹਿੱਸੇ, {info.get('facts', 0)} ਪਰਖੇ ਹੋਏ ਤੱਥ "
                f"({info.get('ai_sections', 0)}/{info.get('sections', 0)} ਹਿੱਸੇ model ਨੇ ਪੜ੍ਹੇ; ਵਰਤੇ {info.get('facts_used', 0)})",
                f"📚 every part read — {info.get('sections', 0)} parts, {info.get('facts', 0)} checked facts "
                f"({info.get('ai_sections', 0)}/{info.get('sections', 0)} parts by the model; {info.get('facts_used', 0)} used)")
    if m == "digest":
        return (f"🧭 ਹਰ ਹਿੱਸੇ ਦੇ ਮੁੱਖ ਵਾਕ ({info.get('parts', 0)} ਹਿੱਸੇ, ਲਿਖਤ ਦਾ {pct}%) — ਸਭ ਕੁਝ ਪੜ੍ਹਾਉਣ ਲਈ '📚 ਪੂਰੀ ਪੜ੍ਹਤ' ਚੁਣੋ",
                f"🧭 key sentences from every part ({info.get('parts', 0)} parts, {pct}% of the text) — choose "
                f"'📚 Read everything' for all of it")
    if m == "focus":
        return (f"🎯 ਖ਼ਾਸ ਵਿਸ਼ੇ ਨਾਲ ਮਿਲਦੇ {info.get('passages', 0)} ਟੁਕੜੇ (ਲਿਖਤ ਦਾ {pct}%)",
                f"🎯 {info.get('passages', 0)} passages matching the focus ({pct}% of the text)")
    return ("—", "—")


# ═════════════════════════════════════════════════════════════════════════════
#  5. ਹਵਾਲਿਆਂ ਦੀ ਪਰਖ (chat)
# ═════════════════════════════════════════════════════════════════════════════
def verify_citations(answer: str, hits: list, ref_of) -> tuple:
    """Check every [ref] in the answer against the passage it points to.
    → (answer with wrong refs moved or removed, {"ok", "fixed", "dropped", "refs": [kept refs]})"""
    pools = {}
    for c in hits:
        pools.setdefault(ref_of(c), set()).update(nplus.tokens(c["text"]))
    rep = {"ok": 0, "fixed": 0, "dropped": 0, "refs": []}
    if not answer:
        return answer, rep
    out_lines = []
    for line in answer.split("\n"):
        res, pos, claim_start = [], 0, 0
        for m in _REF.finditer(line):
            claim = _REF.sub("", line[claim_start:m.start()])
            words = _words(claim)
            ref = m.group(1)
            res.append(line[pos:m.start()])
            verdict = ref
            if len(words) >= 2:
                def share(r):
                    return sum(1 for w in words if w in pools.get(r, ())) / len(words)
                best = max(pools, key=share) if pools else None
                if ref in pools and share(ref) >= MIN_CITE_GROUND and not (best != ref and share(best) - share(ref) >= 0.25):
                    rep["ok"] += 1                                  # ਇਹੀ ਟੁਕੜਾ ਇਹ ਗੱਲ ਕਹਿੰਦਾ ਹੈ
                else:                                               # ਕੋਈ ਹੋਰ ਟੁਕੜਾ ਕਿਤੇ ਵੱਧ ਮੇਲ ਖਾਂਦਾ ਹੈ, ਜਾਂ ਇਹ ਮੇਲ ਹੀ ਨਹੀਂ ਖਾਂਦਾ
                    if best is not None and share(best) >= MIN_CITE_GROUND:
                        verdict = best
                        rep["fixed"] += 1
                    else:
                        verdict = None
                        rep["dropped"] += 1
            elif ref in pools:
                rep["ok"] += 1
            else:
                verdict = None
                rep["dropped"] += 1
            if verdict:
                res.append(f"[{verdict}]")
                if verdict not in rep["refs"]:
                    rep["refs"].append(verdict)
                claim_start = m.end()                               # ਅਗਲਾ ਦਾਅਵਾ ਇੱਥੋਂ ਸ਼ੁਰੂ
            pos = m.end()
        res.append(line[pos:])
        out_lines.append(re.sub(r"[ \t]{2,}", " ", "".join(res)).rstrip())
    return "\n".join(out_lines), rep


# ═════════════════════════════════════════════════════════════════════════════
#  6. ਸਵਾਲ ਨੂੰ ਸਰੋਤ ਦੀ ਭਾਸ਼ਾ ਵਿੱਚ (ਖੋਜ ਲਈ)
# ═════════════════════════════════════════════════════════════════════════════
_SCRIPTS = (("pa", re.compile(r"[਀-੿]"), "Punjabi (Gurmukhi script)"), ("hi", re.compile(r"[ऀ-ॿ]"), "Hindi (Devanagari script)"),
            ("ur", re.compile(r"[؀-ۿ]"), "Urdu / Shahmukhi script"), ("en", re.compile(r"[A-Za-z]"), "English"))


def script_of(text: str) -> str:
    counts = Counter()
    for name, rx, _ in _SCRIPTS:
        counts[name] = len(rx.findall(text or ""))
    name, n = counts.most_common(1)[0]
    return name if n else "?"


def sources_script(nb) -> str:
    cs = nplus.active_chunks(nb)
    step = max(1, len(cs) // 40)
    return script_of(" ".join(c["text"][:300] for c in cs[::step]))


def expand_queries(nb, question: str, brain: str = "auto") -> list:
    """The question rewritten as search queries in the sources' language (model needed; [] without one)."""
    if brain == "offline":
        return []
    import virasat_notebook as vn
    cache = nb.__dict__.setdefault("_q_expand", {})
    if question in cache:
        return cache[question]
    lang = dict((n, d) for n, _, d in _SCRIPTS).get(sources_script(nb), "the language of the sources")
    d = vn._brain_ask_json(
        f"A reader asks a question about texts written in {lang}. Rewrite the question as 2 short search queries in "
        f"{lang}, using the words such a text would itself use (names, nouns, years). Do not answer the question.\n"
        'Return only this JSON: {"queries": ["str"]}\n\nQuestion: ' + question, brain=brain, max_tokens=300)
    qs = [q.strip() for q in ((d.get("queries") if isinstance(d, dict) else None) or []) if isinstance(q, str) and q.strip()]
    cache[question] = qs[:3]
    return cache[question]


def smart_retrieve(nb, question: str, k: int = 6, brain: str = "auto") -> tuple:
    """nb.retrieve, plus — when the question is in another script than the sources, or matches weakly — the same
    search with the question rewritten in the sources' language; results merged by rank (reciprocal rank fusion).
    → (hits, {"expanded": [queries], "why": str})"""
    hits = nb.retrieve(question, k)
    qs, ss = script_of(question), sources_script(nb)
    cross = qs != "?" and ss != "?" and qs != ss
    weak = not hits or hits[0]["score"] < 0.25
    if not (cross or weak):
        return hits, {"expanded": [], "why": ""}
    extra = expand_queries(nb, question, brain)
    if not extra:
        return hits, {"expanded": [], "why": "cross-language, no model" if cross else ""}
    rank, seen = Counter(), {}
    for lst in [hits] + [nb.retrieve(q, k) for q in extra]:
        for r, h in enumerate(lst):
            key = (h["source"], h.get("page"), h.get("idx"))
            rank[key] += 1.0 / (60 + r)
            if key not in seen or h["score"] > seen[key]["score"]:
                seen[key] = h
    merged = [seen[key] for key, _ in rank.most_common(k)]
    return merged, {"expanded": extra, "why": "cross-language" if cross else "weak match"}
