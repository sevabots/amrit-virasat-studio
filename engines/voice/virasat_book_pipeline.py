#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
virasat_book_pipeline.py — ਅਸਲ ਕਿਤਾਬ → ਅਸਲ ਆਡੀਓਬੁੱਕ (Amrit Virasat)
═══════════════════════════════════════════════════════════════════════
Scanned Punjabi PDF → Gurmukhi OCR → cleaned chapters → sentence chunks →
TTS narration → chapter MP3s + full-book MP3 + honest book.json (engine,
real durations, OCR stats). Runs as a detached background job with a progress
file so the dashboard / voice / Telegram can report on it.

Engines (choose with --engine):
  gtts        Google Punjabi TTS (cloud, free, unlimited-ish)            ← default
  mms_local   Meta MMS facebook/mms-tts-pan (offline, robotic but honest)
  edge        Microsoft pa-IN neural — BROKEN for Indic voices as of 2026-09-03
  gemini      Google Gemini TTS (REST, voice Charon) — the clean voice from 2026-09-02;
              free tier 10 requests/day/model × 3 models; job PAUSES when quota ends
  omnivoice   k2-fsa/OmniVoice, offline (~/models/omnivoice). --voice pa_male | pa_female | en_male;
              every chunk clones one saved reference voice, so the speaker never drifts.
              2026-10-18: 38/43 words exact on wav2vec2 ASR; ~2.5× slower than real time
If a chunk fails on the chosen engine it falls back to mms_local for that chunk
(except gemini and omnivoice, which raise rather than mix in another voice).

CLI:
  python3 virasat_book_pipeline.py list
  python3 virasat_book_pipeline.py run  <book.pdf> [--engine gtts] [--pages 1-20] [--job ID]
  python3 virasat_book_pipeline.py start <book.pdf> [--engine gtts]      # detached
  python3 virasat_book_pipeline.py status [ID]
  python3 virasat_book_pipeline.py repair <book_dir>          # retry fallback chunks, rebuild mp3s
  python3 virasat_book_pipeline.py qcfix  <book_dir>          # ਨਿਗਰਾਨ: repair drifted cached chunks, rebuild with static gain
Every rendered chunk passes the ਨਿਗਰਾਨ monitor (virasat_audio_qc): drifted chunks are repaired
locally, broken Gemini chunks are re-rendered as two fresh calls; chapters get a measured STATIC
-16 LUFS gain (never dynamic loudnorm — it pumped the drifted tail into a 'blown speaker').
On completion the first chapter opens in the default player (autoplay).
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

import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = amrit_paths.ROOT   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (ਪਹਿਲਾਂ: Path(__file__).resolve().parent)
AGENTIC = Path.home() / "agentic_os"
sys.path.insert(0, str(AGENTIC))
OUT_BASE = ROOT / "audiobooks"
JOBS = OUT_BASE / "_jobs"
JOBS.mkdir(parents=True, exist_ok=True)
# The narrators' Python. On the developer Mac it is the system Python (gTTS + MMS live there). The Mac download
# sets VIRASAT_APP_HOME: there /usr/bin/python3 has no gTTS (or asks to install developer tools), so use the
# Studio's own Python, which gets gTTS from requirements.txt (2026-11-25).
PY = sys.executable if os.environ.get("VIRASAT_APP_HOME") else "/usr/bin/python3"

if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

_G = re.compile(r"[਀-੿]")
_LAT = re.compile(r"[A-Za-z]")
_CHAPTER = re.compile(r"^\s*(ਕਾਂਡ|ਅਧਿਆਇ|ਭਾਗ|ਪਾਠ|ਅਧਿਆਏ|Chapter|CHAPTER|Part|PART)\b")
_PAGENUM = re.compile(r"^\s*[\d੦-੯]+\s*$")
_SENT_SPLIT = re.compile(r"(?<=[।॥\.\?!])\s+")


# ── candidates ──────────────────────────────────────────────────────────────
def list_candidate_books() -> list[dict]:
    import fitz
    dirs = [Path.home() / "Downloads", Path.home() / "Desktop", Path.home() / "Documents", ROOT / "books"]
    out = []
    for d in dirs:
        if not d.exists():
            continue
        for p in d.glob("*.pdf"):
            try:
                doc = fitz.open(str(p)); n = len(doc); doc.close()
            except Exception:
                continue
            out.append({"path": str(p), "title": _title(p), "pages": n, "mtime": p.stat().st_mtime,
                        "gurmukhi_name": bool(_G.search(p.name))})
    return sorted(out, key=lambda b: b["mtime"], reverse=True)


def _title(p: Path) -> str:
    return re.sub(r"[_\-]+", " ", p.stem).strip()


def _slug(title: str) -> str:
    return re.sub(r"[^\w਀-੿]+", "_", title).strip("_")[:60] or "book"


# ── OCR + cleaning ──────────────────────────────────────────────────────────
def extract_pages(pdf: str, book_dir: Path, pages=None, progress=None) -> list[dict]:
    """OCR every page (cached per page under book_dir/ocr)."""
    from tools.punjabi_ocr import ocr_pdf
    import fitz
    cache = book_dir / "ocr"
    cache.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf); total = len(doc); doc.close()
    idxs = list(range(1, total + 1))
    if pages:
        a, b = (pages.split("-") + [None])[:2] if isinstance(pages, str) else pages
        idxs = list(range(int(a), int(b or a) + 1)) if a else idxs
    result = []
    todo = [i for i in idxs if not (cache / f"page_{i:03d}.txt").exists()]
    done = len(idxs) - len(todo)
    for i in idxs:
        f = cache / f"page_{i:03d}.txt"
        if f.exists():
            result.append({"page": i, "text": f.read_text(encoding="utf-8"), "how": "cached"})
    if todo:
        # OCR in batches so the progress file moves
        for start in range(0, len(todo), 5):
            batch = todo[start:start + 5]
            r = ocr_pdf(pdf, pages=",".join(str(x) for x in batch))
            for pg in r["pages"]:
                (cache / f"page_{pg['page']:03d}.txt").write_text(pg["text"], encoding="utf-8")
                result.append({"page": pg["page"], "text": pg["text"], "how": pg["how"]})
            done += len(batch)
            if progress:
                progress("ocr", done, len(idxs))
    result.sort(key=lambda x: x["page"])
    return result


_JUNK_LINE = re.compile(r"(www\.|\.com|\.org|@|ISBN|e-?mail|Ph\.?\s*:|Mob\.?\s*:|©|Page\s*\d+|ਤਤਕਰਾ|ਪ੍ਰਕਾਸ਼ਕ|Printed|Publish)", re.I)
_BAD_TOKEN = re.compile(r"^[\u0A3C-\u0A4D\u0A70-\u0A71\u200C\u200D\W]+$")   # lone matras / joiners / symbols


def _norm_header(line: str) -> str:
    """Header key: drop digits/punctuation so 'ਸਿੱਖ ਰਾਜ ਕਿਵੇਂ ਬਣਿਆ ? 99' == '… ? 100'."""
    return re.sub(r"[0-9੦-੯\s\?\.\-–—:|]+", "", line).strip()


def clean_pages(pages: list[dict], punjabi_only: bool = True) -> list[dict]:
    """Drop running headers/footers (repeated across pages, page numbers ignored), page numbers,
    watermark/publisher lines, ALL tokens with Latin letters (Punjabi books: they are always OCR
    noise), lone matras/symbols, and lines that are not mostly real Gurmukhi words.
    2026-09-03: the first audiobooks read 'wwwsikhbookclub.com Page 3', every page header and
    junk like 'sel ਕੇ ਕਿ ਸੰਖ Atal' aloud — this is what made them sound like rubbish."""
    line_counts = Counter()
    raw_example = {}
    for pg in pages:
        for l in pg["text"].splitlines():
            if not l.strip():
                continue
            key = _norm_header(l)
            if 3 < len(key) < 50:
                line_counts[key] += 1
                raw_example.setdefault(key, l.strip())
    n = max(1, len(pages))
    headers = {ln for ln, c in line_counts.items() if c >= max(3, 0.2 * n)}
    # running headers often merge with the first text line ("ਸਿੱਖ ਰਾਜ ਕਿਵੇਂ ਬਣਿਆ ? 99 ਪਹਾੜੀਏ ਅੱਗੇ…") → strip the prefix
    header_prefix = []
    for key in headers:
        words = [w for w in raw_example.get(key, "").split() if _G.search(w)]
        if len(words) >= 2:
            header_prefix.append(re.compile(r"^\s*" + r"[\s\?\.\-–—:|0-9੦-੯!;]*".join(re.escape(w) for w in words) + r"[\s\?\.\-–—:|0-9੦-੯!;]*"))
    out = []
    for pg in pages:
        keep = []
        for ln in pg["text"].splitlines():
            s_ = ln.strip()
            if not s_ or _PAGENUM.match(s_) or _norm_header(s_) in headers or _JUNK_LINE.search(s_):
                continue
            for hp in header_prefix:
                s_ = hp.sub("", s_, count=1)
            if not s_.strip():
                continue
            s_ = _clean_line(s_, punjabi_only=punjabi_only)
            if s_:
                keep.append(s_)
        txt = " ".join(keep)
        txt = re.sub(r"-\s+(?=[਀-੿])", "", txt)          # hyphenated line breaks
        txt = re.sub(r"\s+([।,\.\?!])", r"\1", txt)
        txt = re.sub(r"([।\?!])\s*\1+", r"\1", txt)
        txt = re.sub(r"\s{2,}", " ", txt).strip()
        out.append({**pg, "clean": txt, "lines": keep})
    return out


def _clean_line(s: str, punjabi_only: bool = True) -> str:
    toks = []
    for t in s.split():
        if punjabi_only and _LAT.search(t):
            continue                                   # Latin letters = OCR noise in a Punjabi book
        if _BAD_TOKEN.match(t):
            continue                                   # lone matra / symbol fragments ("ਰ੍", "ਕ੍‌", "|")
        t = t.strip("_|[]{}<>~^*#=+\\`'\"“”‘’")
        if not t:
            continue
        toks.append(t)
    if not toks:
        return ""
    g_words = sum(1 for t in toks if _G.search(t) and len(_G.findall(t)) >= 2)
    if g_words < 2 or g_words / len(toks) < 0.6:
        return ""                                      # not a real text line (decorations, garbage rows)
    return " ".join(toks)


_BODY_HEAD = re.compile(r"(ਮੁੱਢਲੀ ਬੇਨਤੀ|ਭੂਮਿਕਾ|ਦੋ ਸ਼ਬਦ|ਪ੍ਰਸਤਾਵਨਾ|ਮੁਖ ਬੰਦ|ਕਾਂਡ|ਅਧਿਆਇ|ਭਾਗ ਪਹਿਲਾ|ਪਹਿਲਾ ਕਾਂਡ)")


def detect_body_start(pages: list[dict], min_chars: int = 300) -> int:
    """First page index (0-based) where real running text begins: a page with a foreword/chapter
    heading, or two consecutive pages of ≥min_chars Gurmukhi with no front-matter markers
    (publisher/contact/contents lines). Title, publisher and contents pages are skipped."""
    def is_contents(t: str) -> bool:
        toks = t.split()
        gdigits = sum(1 for x in toks if re.fullmatch(r"[੦-੯]+[\.,]?", x))     # ੧੩, ੨੯ … page refs
        numeric = sum(1 for x in toks if re.fullmatch(r"[0-9੦-੯\-–]+[\.,]?", x))
        return gdigits >= 8 or (toks and numeric / len(toks) > 0.12) or "ਤਤਕਰਾ" in t[:300]

    def good(pg):
        t = pg.get("text", "")
        return len(_G.findall(t)) >= min_chars and not _JUNK_LINE.search(t[:400]) and not is_contents(t)
    for i, pg in enumerate(pages):
        t = pg.get("text", "")
        if is_contents(t):
            continue
        if _BODY_HEAD.search(t[:200]) and len(_G.findall(t)) >= 200:
            return i
        if i + 1 < len(pages) and good(pg) and good(pages[i + 1]):
            return i
    return 0


def correct_pages(pages: list[dict], book_title: str, book_dir: Path, brain: str = "auto",
                  workers: int = 2, batch: int = 3, progress=None) -> tuple[list[dict], dict]:
    """LLM correction of cleaned OCR text in BATCHES of `batch` pages per call (cached per page as
    ocr/page_NNN.corrected.txt). Measured 2026-09-03 with agy/Gemini: garbled lines become coherent
    Punjabi; the agy proxy runs one `agy -p` subprocess at a time, so fewer, larger calls win.
    Guard per page: accept only Gurmukhi-only text within 45-160 % of the cleaned length; otherwise
    keep the cleaned OCR. Returns (pages, stats)."""
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0, str(ROOT))
    from virasat_brain import ask, LAST_BACKEND
    cache = book_dir / "ocr"
    stats = Counter()
    result = {}

    def cf(i):
        return cache / f"page_{i:03d}.corrected.txt"

    todo = []
    for pg in pages:
        i = pg["page"]; src = pg.get("clean") or ""
        if len(_G.findall(src)) < 80:
            stats["skipped_short"] += 1; result[i] = pg
        elif cf(i).exists():
            stats["cached"] += 1; result[i] = {**pg, "clean": cf(i).read_text(encoding="utf-8"), "corrected": True}
        else:
            todo.append(pg)
    groups = [todo[k:k + batch] for k in range(0, len(todo), batch)]

    def fix_group(grp):
        body = "\n\n".join(f"=== ਪੰਨਾ {pg['page']} ===\n{pg['clean']}" for pg in grp)
        prompt = (f"ਹੇਠਾਂ ਪੰਜਾਬੀ ਕਿਤਾਬ '{book_title}' ਦੇ {len(grp)} ਪੰਨਿਆਂ ਦੀ OCR ਲਿਖਤ ਹੈ, ਜਿਸ ਵਿੱਚ OCR ਦੀਆਂ ਗ਼ਲਤੀਆਂ ਹਨ (ਟੁੱਟੇ ਸ਼ਬਦ, "
                  "ਗ਼ਲਤ ਮਾਤਰਾਵਾਂ, ਬਚਿਆ ਕਚਰਾ)। ਹਰ ਪੰਨੇ ਨੂੰ ਸਾਫ਼ ਗੁਰਮੁਖੀ ਵਿੱਚ ਦੁਬਾਰਾ ਲਿਖੋ ਤਾਂ ਕਿ ਆਡੀਓਬੁੱਕ ਲਈ ਪੜ੍ਹਿਆ ਜਾ ਸਕੇ: ਗ਼ਲਤ ਸ਼ਬਦ "
                  "ਸੰਦਰਭ ਤੋਂ ਠੀਕ ਕਰੋ, ਕਚਰਾ/ਹੈਡਰ/ਪੰਨਾ ਨੰਬਰ ਹਟਾਓ, ਪਰ ਕੋਈ ਨਵੀਂ ਗੱਲ ਨਾ ਜੋੜੋ ਅਤੇ ਕੋਈ ਵਾਕ ਨਾ ਛੱਡੋ। ਵਾਕਾਂ ਦੇ ਅੰਤ ਵਿੱਚ '।' ਲਾਓ। "
                  "ਹਰ ਪੰਨੇ ਤੋਂ ਪਹਿਲਾਂ ਉਹੀ ਮਾਰਕਰ ਲਾਈਨ '=== ਪੰਨਾ N ===' ਹੂ-ਬ-ਹੂ ਰੱਖੋ। ਸਿਰਫ਼ ਸੋਧੀ ਲਿਖਤ ਦਿਓ, ਕੋਈ ਟਿੱਪਣੀ ਨਹੀਂ।\n\n" + body)
        try:
            out = ask(prompt, max_tokens=3000 * len(grp), temperature=0.2, timeout=420, local_only=(brain == "qwythos"))
        except Exception:
            out = None
        parts = {}
        if out:
            for m in re.finditer(r"===\s*ਪੰਨਾ\s*(\d+)\s*===\s*(.*?)(?=\n===\s*ਪੰਨਾ|\Z)", out, re.S):
                parts[int(m.group(1))] = m.group(2).strip()
        res = []
        for pg in grp:
            i = pg["page"]; src = pg["clean"]; fixed = parts.get(i)
            ok = bool(fixed) and not _LAT.search(fixed) and 0.45 <= len(_G.findall(fixed)) / max(1, len(_G.findall(src))) <= 1.6
            if ok:
                fixed = re.sub(r"\s{2,}", " ", fixed)
                cf(i).write_text(fixed, encoding="utf-8")
                stats[f"corrected_{LAST_BACKEND.get('name')}"] += 1
                res.append({**pg, "clean": fixed, "corrected": True})
            else:
                stats["rejected_kept_ocr"] += 1
                res.append(pg)
        return res

    done_pages = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for grp_res in ex.map(fix_group, groups):
            for pg in grp_res:
                result[pg["page"]] = pg
            done_pages += len(grp_res)
            if progress:
                progress("correct", done_pages, len(todo))
    ordered = [result[pg["page"]] for pg in pages]
    return ordered, dict(stats)


def split_chapters(pages: list[dict], pages_per_part: int = 8) -> list[dict]:
    chapters, cur = [], None
    for pg in pages:
        head = None
        for ln in pg["lines"][:4]:
            if _CHAPTER.match(ln) and len(ln) <= 70:
                head = ln; break
        if head or cur is None:
            if cur and cur["text"].strip():
                chapters.append(cur)
            cur = {"title": head or "ਸ਼ੁਰੂਆਤ", "pages": [], "text": ""}
        cur["pages"].append(pg["page"])
        cur["text"] += " " + pg["clean"]
    if cur and cur["text"].strip():
        chapters.append(cur)
    if len(chapters) <= 1 and len(pages) > pages_per_part:
        chapters = []
        for i in range(0, len(pages), pages_per_part):
            grp = pages[i:i + pages_per_part]
            chapters.append({"title": f"ਹਿੱਸਾ {i // pages_per_part + 1}", "pages": [p["page"] for p in grp],
                             "text": " ".join(p["clean"] for p in grp)})
    for c in chapters:
        c["text"] = c["text"].strip()
    return [c for c in chapters if len(c["text"]) > 40]


def normalize_for_tts(text: str) -> str:
    """Last line of defence before the voice: no Latin letters, no symbol runs, tidy punctuation."""
    text = re.sub(r"[A-Za-z]+", " ", text)
    text = re.sub(r"[_|\[\]{}<>~^*#=+\\`]+", " ", text)
    text = re.sub(r"\s+([।,\.\?!])", r"\1", text)
    text = re.sub(r"([।\?!,\.])\s*\1+", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def chunk_text(text: str, max_chars: int) -> list[str]:
    text = normalize_for_tts(text)
    sents = [s.strip() for s in _SENT_SPLIT.split(text) if s.strip()]
    chunks, cur = [], ""
    for s in sents:
        if len(s) > max_chars:                      # very long "sentence": hard split on commas/space
            parts = re.split(r"(?<=[,;])\s+", s)
            for p in parts:
                while len(p) > max_chars:
                    cut = p.rfind(" ", 0, max_chars) or max_chars
                    chunks.append(p[:cut].strip()); p = p[cut:].strip()
                if p:
                    if len(cur) + len(p) + 1 <= max_chars:
                        cur = (cur + " " + p).strip()
                    else:
                        if cur: chunks.append(cur)
                        cur = p
            continue
        if len(cur) + len(s) + 1 <= max_chars:
            cur = (cur + " " + s).strip()
        else:
            if cur: chunks.append(cur)
            cur = s
    if cur:
        chunks.append(cur)
    return chunks


# ── TTS engines ─────────────────────────────────────────────────────────────
class QuotaExhausted(RuntimeError):
    """Cloud voice out of quota — the job pauses rather than mixing in another voice."""


class Narrator:
    # 2026-09-03 measured: inside ONE Gemini call the voice drifts (level −20→−46 dB, pace +12-38 %
    # over 4-7 min); a fresh call resets it. 2500 chars ≈ 2.5-3 min keeps drift small enough that the
    # QC repair cleans it fully. Bigger chunks save quota but rot — quality first (Gurpreet's rule).
    MAX_CHARS = {"gtts": 1200, "mms_local": 350, "edge": 1500, "gemini": 2500, "omnivoice": 600}

    # 2026-10-28: other languages for the notebook's audio overview (default stays Punjabi).
    LANGS = {"pa": ("pa", "facebook/mms-tts-pan", "pa-IN-OjasNeural"),
             "hi": ("hi", "facebook/mms-tts-hin", "hi-IN-MadhurNeural"),
             "en": ("en", "facebook/mms-tts-eng", "en-IN-PrabhatNeural")}

    def __init__(self, engine: str = "gtts", voice: str | None = None, probe: bool = True, lang: str = "pa"):
        self.engine_requested = engine
        self.engine = engine
        self.voice = voice
        self.lang = lang if lang in self.LANGS else "pa"
        self._mms = None
        self._omni = None
        self.stats = Counter()
        # 2026-09-03: gTTS returns HTTP 429 for long stretches; probing once here and
        # switching the whole session to mms_local avoids 3 retries × backoff per chunk.
        if probe and engine == "gtts" and not self._gtts_alive():
            print("[Narrator] gTTS rate-limited (429) — this session uses mms_local")
            self.engine = "mms_local"
            self.stats["gtts_unavailable_at_start"] += 1

    @staticmethod
    def _gtts_alive() -> bool:
        try:
            from gtts import gTTS
            import io
            buf = io.BytesIO()
            gTTS("ਜੀ", lang="pa").write_to_fp(buf)     # (a probe; any language shows the rate limit)
            return buf.tell() > 100
        except Exception:
            return False

    # each returns a WAV path (24 kHz mono) or raises
    def synth(self, text: str, out_wav: Path, _depth: int = 0) -> str:
        fn = {"gtts": self._gtts, "mms_local": self._mms_local, "edge": self._edge, "gemini": self._gemini,
              "omnivoice": self._omnivoice}[self.engine]
        try:
            fn(text, out_wav)
            self.stats[self.engine] += 1
            return self.engine
        except QuotaExhausted:
            raise                                   # gemini: pause the job, never silently switch voice
        except Exception as e:
            if self.engine == "gemini":
                # never mix in another voice: retry the text in two halves (transient/size errors),
                # and only give up by raising — the job then pauses with a clear message
                if len(text) > 1500 and _depth < 3:
                    parts = chunk_text(text, max(800, len(text) // 2 + 50))
                    if len(parts) >= 2:
                        return self.synth_split(text, out_wav, _depth=_depth)
                raise RuntimeError(f"gemini failed and no fallback allowed for this engine: {e}")
            if self.engine == "omnivoice":
                raise RuntimeError(f"omnivoice failed and no fallback allowed for this engine: {e}")
            if self.engine != "mms_local":
                self._mms_local(text, out_wav)
                self.stats["mms_local(fallback)"] += 1
                self.stats[f"{self.engine}_failed"] += 1
                return "mms_local(fallback)"
            raise

    def synth_split(self, text: str, out_wav: Path, _depth: int = 0) -> str:
        """Render `text` as two fresh calls and join. A FRESH Gemini call resets the voice drift
        (measured 2026-09-03: level −20→−46 dB inside one long call, full level again on the next),
        so the QC monitor uses this to re-render chunks that drifted too far to repair locally."""
        parts = chunk_text(text, max(800, len(text) // 2 + 50))
        if len(parts) < 2:
            return self.synth(text, out_wav, _depth=_depth)
        wavs = []
        for k, part in enumerate(parts):
            pw = out_wav.with_name(out_wav.stem + f"_s{k}.wav")
            self.synth(part, pw, _depth=_depth + 1)
            wavs.append(pw)
        _concat(wavs, out_wav.with_suffix(".mp3"), _gap_for(out_wav.parent))
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(out_wav.with_suffix(".mp3")),
                        "-ar", "24000", "-ac", "1", str(out_wav)], check=True, timeout=120)
        out_wav.with_suffix(".mp3").unlink(missing_ok=True)
        for pw in wavs:
            pw.unlink(missing_ok=True)
        self.stats["gemini_split_retry"] += 1
        return "gemini"

    def _to_wav(self, src: Path, out_wav: Path):
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(src), "-ar", "24000", "-ac", "1", str(out_wav)],
                       check=True, timeout=120)
        src.unlink(missing_ok=True)

    def _gtts(self, text: str, out_wav: Path):
        from gtts import gTTS
        mp3 = out_wav.with_suffix(".tmp.mp3")
        last = None
        for attempt in range(3):
            try:
                gTTS(text=text, lang=self.LANGS[self.lang][0], slow=False).save(str(mp3))
                self._to_wav(mp3, out_wav)
                return
            except Exception as e:
                last = e; time.sleep(2 + 3 * attempt)
        raise RuntimeError(f"gtts failed: {last}")

    def _omnivoice(self, text: str, out_wav: Path):
        if self._omni is None:
            import atexit
            sys.path.insert(0, str(Path.home() / "models" / "omnivoice"))
            from omnivoice_client import OmniVoiceTTS
            self._omni = OmniVoiceTTS()
            atexit.register(self._omni.close)
        voice = self.voice or "pa_male"
        tmp = out_wav.with_suffix(".omni.wav")
        self._omni.synth(text, tmp, voice=voice)
        self._to_wav(tmp, out_wav)

    def _mms_local(self, text: str, out_wav: Path):
        import numpy as np, soundfile as sf, torch
        from transformers import VitsModel, AutoTokenizer
        if self._mms is None:
            mid = self.LANGS[self.lang][1]
            m = VitsModel.from_pretrained(mid); m.eval()
            self._mms = (m, AutoTokenizer.from_pretrained(mid))
        m, tok = self._mms
        sr = int(m.config.sampling_rate)
        pieces = []
        for s in chunk_text(text, 220):
            ip = tok(s, return_tensors="pt")
            with torch.no_grad():
                w = m(**ip).waveform.squeeze().numpy()
            pause = 0.28 if s.endswith(("।", "?", "!")) else 0.12   # sentence vs clause pause
            pieces.append(w); pieces.append(np.zeros(int(sr * pause), dtype=np.float32))
        wav = np.concatenate(pieces) if pieces else np.zeros(sr // 2, dtype=np.float32)
        peak = float(np.max(np.abs(wav))) if wav.size else 0.0
        if peak > 0:
            wav = wav / peak * 0.9
        tmp = out_wav.with_suffix(".tmp.wav"); sf.write(str(tmp), wav, sr)
        self._to_wav(tmp, out_wav)

    def _edge(self, text: str, out_wav: Path):
        import asyncio, edge_tts
        mp3 = out_wav.with_suffix(".tmp.mp3")
        asyncio.run(edge_tts.Communicate(text, self.voice or self.LANGS[self.lang][2]).save(str(mp3)))
        if not mp3.exists() or mp3.stat().st_size < 1000:
            raise RuntimeError("edge-tts returned no audio (Indic voices blocked)")
        self._to_wav(mp3, out_wav)

    GEMINI_MODELS = ("gemini-3.1-flash-tts-preview", "gemini-2.5-pro-preview-tts", "gemini-2.5-flash-preview-tts")
    GEMINI_VOICE = "Charon"          # the voice used for the Jassa Singh Ramgarhia book (2026-09-02)
    # Style instruction (Gemini TTS is prompt-controllable). OFF by default: could not be verified
    # today (quota) that the instruction is not read aloud. Enable after one whisper-checked test.
    GEMINI_STYLE = ""
    GEMINI_STYLE_CANDIDATE = ("Read the following Punjabi text slowly, calmly and clearly, like a warm storyteller "
                              "narrating an audiobook. Do not read this instruction aloud.\n\n")

    @staticmethod
    def _gemini_key() -> str:
        import re as _re
        try:                                    # a key saved in ⚙️ Brains & Models (Keychain) or GEMINI_API_KEY
            import model_hub
            k = model_hub.get_key("gemini")
            if k:
                return k
        except Exception:
            pass
        for f in (Path.home() / ".hermes" / ".env", AGENTIC / ".env"):
            if f.exists():
                for line in f.read_text(errors="ignore").splitlines():
                    m = _re.match(r"\s*(?:export\s+)?(?:GEMINI_API_KEY|GOOGLE_API_KEY)\s*=\s*['\"]?([^'\"\s]+)", line)
                    if m:
                        return m.group(1)
        raise RuntimeError("no Gemini key — add one in ⚙️ Brains & Models (key name 'gemini') or set GEMINI_API_KEY")

    def _gemini(self, text: str, out_wav: Path):
        """Google Gemini TTS (REST, no SDK). Free tier = 10 requests/day/model (measured 2026-09-03);
        three models tried in turn. Chunks stay small (MAX_CHARS 2500 ≈ 2.5-3 min) because the voice
        drifts inside one long call (level −20→−46 dB, pace +38 % over 7 min — measured 2026-09-03).
        Raises QuotaExhausted when every model is out of quota — the job then PAUSES instead of
        silently switching voices (resume tomorrow, or enable billing on the Google AI Studio project)."""
        import base64, urllib.request, urllib.error, wave, re as _re
        key = self._gemini_key()
        last = None
        for model in self.GEMINI_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            styled = (self.GEMINI_STYLE + text) if self.GEMINI_STYLE else text
            body = {"contents": [{"parts": [{"text": styled}]}],
                    "generationConfig": {"responseModalities": ["AUDIO"],
                                         "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voice or self.GEMINI_VOICE}}}}}
            try:
                req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    d = json.loads(r.read())
                part = d["candidates"][0]["content"]["parts"][0]["inlineData"]
                pcm = base64.b64decode(part["data"]); mime = part.get("mimeType", "")
                rate = int(_re.search(r"rate=(\d+)", mime).group(1)) if "rate=" in mime else 24000
                tmp = out_wav.with_suffix(".tmp.wav")
                with wave.open(str(tmp), "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
                self._to_wav(tmp, out_wav)
                self.stats[f"gemini:{model}"] += 1
                return
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="ignore")[:300]
                last = f"{model}: HTTP {e.code} {msg}"
                if e.code == 429:
                    self.stats[f"gemini_quota:{model}"] += 1
                    continue                      # next model's daily bucket
                if e.code in (400, 413) and len(text) > 2500:
                    raise RuntimeError(f"gemini rejected a {len(text)}-char chunk ({e.code}) — lower MAX_CHARS['gemini']")
                raise RuntimeError(last)
            except Exception as e:
                last = f"{model}: {e}"
                raise RuntimeError(last)
        raise QuotaExhausted(f"all Gemini TTS models out of free quota today — {last}")


# ── assembly ────────────────────────────────────────────────────────────────
def _gap_for(d: Path) -> Path:
    g = d / "_gap_short.wav"
    _silence(g, 0.25)
    return g


def _silence(path: Path, seconds: float):
    if not path.exists():
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                        "-t", str(seconds), str(path)], check=True)


def _concat(wavs: list[Path], out: Path, gap: Path, fx: str | None = None):
    """Join wavs with short gaps → `out` (mp3 96k, or wav when the suffix is .wav). `fx` is an
    optional STATIC filter chain (atempo / volume). Never dynamic loudnorm here: single-pass
    loudnorm pumps, and lifting a drifted Gemini tail by 20+ dB was the 'blown speaker' of
    2026-09-03. Chapter loudness is handled by _build_chapter (measured static gain to −16 LUFS)."""
    lst = out.with_suffix(".txt")
    with open(lst, "w") as f:
        for i, w in enumerate(wavs):
            f.write(f"file '{Path(w).resolve()}'\n")   # absolute: ffmpeg resolves entries against the LIST file's dir
            if i < len(wavs) - 1:
                f.write(f"file '{Path(gap).resolve()}'\n")
    af = ["-af", fx] if fx else []
    codec = (["-c:a", "pcm_s16le", "-ar", "24000", "-ac", "1"] if out.suffix.lower() == ".wav"
             else ["-c:a", "libmp3lame", "-b:a", "96k", "-ar", "24000", "-ac", "1"])
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), *af,
                    *codec, str(out)], check=True, timeout=900)
    lst.unlink(missing_ok=True)


def _chapter_tempo(engine: str, tempo: float | None = None) -> float:
    return tempo if tempo is not None else {"gemini": 0.92}.get(engine, 1.0)   # Gemini reads ~17 chars/s — too brisk


def _build_chapter(wavs: list[Path], out_mp3: Path, gap: Path, engine: str, tempo: float | None = None) -> dict:
    """Join chunks → chapter mp3 at a STATIC −16 LUFS: concat (+ optional atempo) to a build wav,
    MEASURE its loudness, then apply one fixed volume gain (capped at −1.5 dBTP). The measured
    loudness dict is returned for book.json."""
    t = _chapter_tempo(engine, tempo)
    build = out_mp3.with_suffix(".build.wav")
    _concat(wavs, build, gap, fx=(f"atempo={t:.3f}" if abs(t - 1.0) > 0.01 else None))
    loud, af = {}, []
    try:
        import virasat_audio_qc as audio_qc
        gain_fx, loud = audio_qc.static_gain_fx(build)
        af = ["-af", gain_fx]
    except Exception as e:
        print(f"[qc] loudness measure failed for {out_mp3.name} — encoding without gain: {e}")
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(build), *af,
                    "-c:a", "libmp3lame", "-b:a", "96k", "-ar", "24000", "-ac", "1", str(out_mp3)],
                   check=True, timeout=900)
    build.unlink(missing_ok=True)
    return loud


def _dur(p: Path) -> float:
    try:
        return float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                    capture_output=True, text=True, timeout=30).stdout.strip() or 0)
    except Exception:
        return 0.0


def _whisper_smoke(mp3: Path, seconds: int = 25) -> str:
    """Round-trip the first N seconds through faster-whisper (pa). Smoke test only —
    whisper often emits Devanagari for Punjabi audio; not an accuracy gate."""
    try:
        from faster_whisper import WhisperModel
        import numpy as np
        raw = subprocess.run([FFMPEG, "-loglevel", "error", "-i", str(mp3), "-t", str(seconds), "-ar", "16000", "-ac", "1",
                              "-f", "f32le", "-"], capture_output=True, timeout=60).stdout
        audio = np.frombuffer(raw, dtype=np.float32)
        model = WhisperModel("small", device="cpu", compute_type="int8")
        segs, _ = model.transcribe(audio, language="hi", beam_size=2, vad_filter=True)   # "hi" gives a readable Devanagari rendering of Punjabi; "pa" is garbage in whisper-small
        return " ".join(s.text.strip() for s in segs)[:300]
    except Exception as e:
        return f"(smoke test failed: {e})"


# ── ਨਿਗਰਾਨ (per-chunk quality monitor) ──────────────────────────────────────
def _qc_chunk(wav: Path, chars: int, nar: "Narrator | None" = None, text: str | None = None,
              name: str = "") -> dict:
    """Judge a freshly rendered chunk with virasat_audio_qc. Grade C (drifted) → local repair
    (de-fade + pace restore — no cloud call); still not OK on gemini → re-render as two fresh
    calls via synth_split (a fresh call resets the drift). Only a broken chunk costs quota."""
    try:
        import virasat_audio_qc as audio_qc
    except Exception as e:
        print(f"[qc] monitor unavailable ({e}) — {name} accepted unchecked")
        return {"grade": "?", "problems": ["qc_unavailable"], "ok": True}
    v = audio_qc.qc(wav, chars=chars)
    if v.get("repairable"):
        tmp = wav.with_suffix(".qc.tmp.wav")
        try:
            r = audio_qc.repair(wav, tmp)
            tmp.replace(wav)
            v2 = audio_qc.qc(wav, chars=chars)
            v2["repaired"] = {"was": v["problems"], "gain_db_max": r.get("gain_db_max"),
                              "tempo_min": r.get("tempo_min")}
            v = v2
        except Exception as e:
            tmp.unlink(missing_ok=True)
            print(f"[qc] repair failed for {name}: {e}")
    if not v.get("ok") and nar is not None and nar.engine == "gemini" and text and len(text) > 1500:
        try:
            print(f"[qc] {name} still grade {v['grade']} {v['problems']} — re-rendering as two fresh calls")
            nar.synth_split(text, wav)
            v3 = audio_qc.qc(wav, chars=chars)
            v3["rerendered_split"] = True
            v3["was"] = v.get("repaired", {}).get("was") or v["problems"]
            v = v3
        except QuotaExhausted:
            raise
        except Exception as e:
            print(f"[qc] re-render failed for {name}: {e}")
    return v


def _qc_log_entry(v: dict) -> dict:
    e = {"grade": v.get("grade"), "problems": v.get("problems")}
    for k in ("repaired", "rerendered_split", "was"):
        if k in v:
            e[k] = v[k]
    return e


# ── chunk log / repair / autoplay ───────────────────────────────────────────
def _load_chunk_log(book_dir: Path, engine: str = "gtts") -> dict:
    try:
        return json.loads((book_dir / f"_chunks_{engine}" / "chunks.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_chunk_log(book_dir: Path, log: dict, engine: str = "gtts") -> None:
    (book_dir / f"_chunks_{engine}").mkdir(exist_ok=True)
    (book_dir / f"_chunks_{engine}" / "chunks.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")


def _open_and_play(path: Path) -> None:
    """Open the finished audio in the default player (Music/QuickTime) so it starts playing."""
    try:
        subprocess.Popen(["open", str(path)], start_new_session=True)
    except Exception as e:
        print("[autoplay] failed:", e)


def repair_audiobook(book_dir: str, engine: str | None = None, pause_s: float = 4.0) -> dict:
    """Re-synthesise chunks that fell back to the offline voice (e.g. gTTS rate-limited),
    then rebuild chapter MP3s + FULL mp3. Uses the kept _chunks/ (or _chunks_keep/)."""
    book_dir = Path(book_dir).resolve()
    meta = json.loads((book_dir / "book.json").read_text(encoding="utf-8"))
    engine = engine or meta.get("engine", "gtts")
    chunk_dir = book_dir / "_chunks"
    keep = book_dir / "_chunks_keep"
    if keep.exists():
        chunk_dir.mkdir(exist_ok=True)
        for w in keep.glob("*.wav"):
            if not (chunk_dir / w.name).exists():
                shutil.copy2(w, chunk_dir / w.name)
    log = _load_chunk_log(book_dir)
    if not log:
        # older job without a chunk log: rebuild the text→chunk map from book_text + chapters
        raise RuntimeError("no _chunks/chunks.json for this book — repair needs the per-chunk log (jobs started after 2026-09-03 10:30 have it)")
    nar = Narrator(engine)
    fixed, still = [], []
    for name, info in log.items():
        if "fallback" not in info.get("engine", ""):
            continue
        w = chunk_dir / name
        try:
            used = nar.synth(info["text"], w)
            verdict = _qc_chunk(w, info.get("chars") or len(info["text"]), nar=nar, text=info["text"], name=name)
            info["qc"] = _qc_log_entry(verdict)
            if "fallback" in used:
                still.append(name)
            else:
                info["engine"] = used; fixed.append(name)
            time.sleep(pause_s)   # be gentle with the cloud engine
        except Exception as e:
            still.append(name)
    _save_chunk_log(book_dir, log)
    gap = book_dir / "_gap.wav"; _silence(gap, 0.55)
    for ci, ch in enumerate(meta["chapters"], 1):
        wavs = sorted(chunk_dir.glob(f"c{ci:02d}_*.wav"))
        if wavs:
            _build_chapter(wavs, Path(ch["mp3"]), gap, nar.engine)
            ch["seconds"] = round(_dur(Path(ch["mp3"])), 1)
    full = Path(meta["full_mp3"])
    _concat([Path(c["mp3"]) for c in meta["chapters"]], full, gap)
    meta["total_minutes"] = round(sum(c["seconds"] for c in meta["chapters"]) / 60, 1)
    meta["fallback_chunks"] = still
    meta["repaired"] = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M"), "fixed": len(fixed), "still_fallback": len(still)}
    (book_dir / "book.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta["repaired"]


def qcfix_audiobook(book_dir: str, engine: str | None = None) -> dict:
    """ਨਿਗਰਾਨ pass over a finished book's CACHED chunks: repair drifted chunks locally (no cloud
    calls), then rebuild every chapter + the FULL mp3 with static −16 LUFS gain. This is the fix
    for books built before the monitor existed (e.g. Morcha Guru Ka Bagh, 2026-09-03)."""
    book_dir = Path(book_dir).resolve()
    meta = json.loads((book_dir / "book.json").read_text(encoding="utf-8"))
    engine = engine or meta.get("engine_actual") or meta.get("engine", "gtts")
    chunk_dir = book_dir / f"_chunks_{engine}"
    if not chunk_dir.exists():
        chunk_dir = book_dir / "_chunks"
    log = _load_chunk_log(book_dir, engine) or _load_chunk_log(book_dir)
    import virasat_audio_qc as audio_qc
    report = []
    for w in sorted(chunk_dir.glob("c??_???.wav")):
        chars = log.get(w.name, {}).get("chars")
        v = audio_qc.qc(w, chars=chars)
        entry = {"chunk": w.name, "grade": v["grade"], "problems": v["problems"]}
        if v.get("repairable"):
            tmp = w.with_suffix(".qc.tmp.wav")
            r = audio_qc.repair(w, tmp)
            tmp.replace(w)
            v2 = audio_qc.qc(w, chars=chars)
            entry.update(after_grade=v2["grade"], after_problems=v2["problems"],
                         gain_db_max=r.get("gain_db_max"), tempo_min=r.get("tempo_min"))
            if w.name in log:
                log[w.name]["qc"] = {"grade": v2["grade"], "problems": v2["problems"],
                                     "repaired": {"was": v["problems"], "gain_db_max": r.get("gain_db_max"),
                                                  "tempo_min": r.get("tempo_min")}}
        report.append(entry)
    if log:
        _save_chunk_log(book_dir, log, engine)
    gap = book_dir / "_gap.wav"; _silence(gap, 0.55)
    for ci, ch in enumerate(meta["chapters"], 1):
        wavs = sorted(chunk_dir.glob(f"c{ci:02d}_*.wav"))
        if wavs:
            _build_chapter(wavs, Path(ch["mp3"]), gap, engine)
            ch["seconds"] = round(_dur(Path(ch["mp3"])), 1)
    _concat([Path(c["mp3"]) for c in meta["chapters"]], Path(meta["full_mp3"]), gap)
    meta["total_minutes"] = round(sum(c["seconds"] for c in meta["chapters"]) / 60, 1)
    meta["audio_fx"] = f"static -16 LUFS (measured gain) + atempo {_chapter_tempo(engine):.2f}"
    meta["qcfix"] = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M"), "chunks": report}
    (book_dir / "book.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"chunks": report, "total_minutes": meta["total_minutes"]}


# ── job bookkeeping ─────────────────────────────────────────────────────────
def _job_path(job_id: str) -> Path:
    return JOBS / f"{job_id}.json"


def _update(job_id: str | None, **kw):
    if not job_id:
        return
    p = _job_path(job_id)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {"job_id": job_id}
    d.update(kw); d["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def job_status(job_id: str) -> dict:
    try:
        return json.loads(_job_path(job_id).read_text(encoding="utf-8"))
    except Exception:
        return {"job_id": job_id, "status": "unknown"}


def list_jobs(limit: int = 10) -> list[dict]:
    out = []
    for p in sorted(JOBS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]:
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    return out


def _notify(title: str, minutes: float, book_dir: Path, engine: str, error: str | None = None):
    try:
        from memory import MemoryManager
        MemoryManager(agent="virasat").record_episode(
            task=f"audiobook: {title}", skill="virasat_book_pipeline",
            status="error" if error else "done",
            result=error or f"{minutes:.1f} min via {engine} → {book_dir}")
    except Exception as e:
        print("[notify] memory failed:", e)
    try:
        from dotenv import load_dotenv; load_dotenv(AGENTIC / ".env")
        tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
        if tok and chat:
            import urllib.request
            msg = (f"❌ ਆਡੀਓਬੁੱਕ '{title}' ਫੇਲ੍ਹ: {error}" if error else
                   f"🎧 ਆਡੀਓਬੁੱਕ ਤਿਆਰ: '{title}' — {minutes:.1f} ਮਿੰਟ (engine: {engine})\n{book_dir}")
            urllib.request.urlopen(urllib.request.Request(
                f"https://api.telegram.org/bot{tok}/sendMessage",
                data=json.dumps({"chat_id": chat, "text": msg}).encode(),
                headers={"Content-Type": "application/json"}), timeout=10)
    except Exception as e:
        print("[notify] telegram failed:", e)


# ── the pipeline ────────────────────────────────────────────────────────────
def build_audiobook(pdf: str, engine: str = "gtts", pages=None, job_id: str | None = None,
                    voice: str | None = None, autoplay: bool = True, correct: str = "auto", tempo: float | None = None) -> dict:
    """correct: 'auto' (agy → local) | 'qwythos' (local only) | 'none' (raw cleaned OCR)."""
    pdf = str(Path(pdf).expanduser())
    title = _title(Path(pdf))
    book_dir = OUT_BASE / _slug(title)
    book_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    _update(job_id, status="running", stage="ocr", title=title, pdf=pdf, engine=engine, progress=0, book_dir=str(book_dir))

    def prog(stage, done, total):
        base, span = {"ocr": (0, 36), "correct": (36, 4), "tts": (40, 55), "assemble": (95, 5)}[stage]
        _update(job_id, stage=stage, progress=int(base + span * done / max(1, total)),
                **({"pages_done": done, "pages_total": total} if stage == "ocr" else {}),
                **({"chapters_done": done, "chapters_total": total} if stage == "tts" else {}))

    try:
        raw = extract_pages(pdf, book_dir, pages=pages, progress=prog)
        _update(job_id, pages_done=len(raw), pages_total=len(raw))
        skipped_front = 0
        if not pages:                      # whole book: skip title/publisher/contents pages automatically
            start = detect_body_start(raw)
            skipped_front = start
            raw = raw[start:]
        pages_c = clean_pages(raw)
        correction_stats = {}
        if correct != "none":
            _update(job_id, stage="correct")
            pages_c, correction_stats = correct_pages(pages_c, title, book_dir, brain=correct,
                                                      progress=lambda st, d, t: _update(job_id, stage="correct", progress=int(38 + 2 * d / max(1, t)), corrected=f"{d}/{t}"))
        chapters = split_chapters(pages_c)
        total_chars = sum(len(c["text"]) for c in chapters)
        g_ratio = round(len(_G.findall(" ".join(c["text"] for c in chapters))) / max(1, total_chars), 3)
        (book_dir / "book_text.txt").write_text(
            "\n\n".join(f"### {c['title']} (pages {c['pages'][0]}-{c['pages'][-1]})\n{c['text']}" for c in chapters), encoding="utf-8")
        if not chapters or total_chars < 200:
            raise RuntimeError("OCR produced no usable text")
        _update(job_id, stage="tts", chapters_total=len(chapters), chars=total_chars, gurmukhi_ratio=g_ratio)

        nar = Narrator(engine, voice)
        gap = book_dir / "_gap.wav"; _silence(gap, 0.55)
        chunk_dir = book_dir / f"_chunks_{nar.engine}"; chunk_dir.mkdir(exist_ok=True)   # per-engine: never reuse another voice's chunks
        chunk_log = _load_chunk_log(book_dir, nar.engine)
        results = []
        for ci, ch in enumerate(chapters, 1):
            chunks = chunk_text(ch["text"], Narrator.MAX_CHARS[engine])
            wavs = []
            for k, txt in enumerate(chunks, 1):
                w = chunk_dir / f"c{ci:02d}_{k:03d}.wav"
                if not w.exists():
                    used = nar.synth(txt, w)
                    verdict = _qc_chunk(w, len(txt), nar=nar, text=txt, name=w.name)
                    chunk_log[w.name] = {"engine": used, "chars": len(txt), "chapter": ci, "text": txt,
                                         "qc": _qc_log_entry(verdict)}
                    _save_chunk_log(book_dir, chunk_log, nar.engine)
                wavs.append(w)
                qc_grade = chunk_log.get(w.name, {}).get("qc", {}).get("grade")
                _update(job_id, chunk=f"{ci}/{len(chapters)}:{k}/{len(chunks)}", engine_stats=dict(nar.stats),
                        **({"qc": qc_grade} if qc_grade else {}))
            safe = re.sub(r"[^\w਀-੿]+", "_", ch["title"])[:30]
            mp3 = book_dir / f"{ci:02d}_{safe}.mp3"
            loud = _build_chapter(wavs, mp3, gap, nar.engine, tempo)
            d = _dur(mp3)
            results.append({"title": ch["title"], "pages": [ch["pages"][0], ch["pages"][-1]], "mp3": str(mp3),
                            "chars": len(ch["text"]), "chunks": len(chunks), "seconds": round(d, 1),
                            "lufs_before_gain": loud.get("input_i"), "gain_db": loud.get("gain_db")})
            prog("tts", ci, len(chapters))
            if ci == 1:
                results[0]["whisper_smoke_first25s"] = _whisper_smoke(mp3)

        _update(job_id, stage="assemble")
        full = book_dir / f"{_slug(title)}_FULL.mp3"
        _concat([Path(r["mp3"]) for r in results], full, book_dir / "_gap.wav")
        total_min = round(sum(r["seconds"] for r in results) / 60, 1)
        # chunks are KEPT (disk is cheap) so `repair` can re-synthesise fallback chunks later
        fallback_chunks = [k for k, v in chunk_log.items() if "fallback" in v.get("engine", "")]
        qc_grades = Counter(v.get("qc", {}).get("grade", "pre-qc") for v in chunk_log.values())

        meta = {"title": title, "source": pdf, "engine": engine, "engine_actual": nar.engine,
                "voice": voice or {"gtts": "Google pa", "mms_local": "MMS pan", "omnivoice": "OmniVoice pa_male"}.get(nar.engine, nar.engine),
                "engine_stats": dict(nar.stats), "chapters": results, "total_minutes": total_min,
                "pages": len(raw), "chars": total_chars, "gurmukhi_ratio": g_ratio,
                "ocr": "tesseract 5 (tessdata_best pan-only) @400dpi + crop/autocontrast, psm 4",
                "text_correction": correct, "correction_stats": correction_stats, "front_matter_pages_skipped": skipped_front,
                "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "build_minutes": round((time.time() - t0) / 60, 1), "full_mp3": str(full),
                "fallback_chunks": fallback_chunks, "qc_grades": dict(qc_grades),
                "audio_fx": f"static -16 LUFS (measured gain) + atempo {_chapter_tempo(nar.engine, tempo):.2f}",
                "repair_hint": (f"{len(fallback_chunks)} chunks used the offline fallback voice — run "
                                f"`virasat_book_pipeline.py repair '{book_dir}'` to retry them with {engine}") if fallback_chunks else None,
                "honest_note": "Synthetic narration of OCR text. Not a human recording; not a 'studio master'."}
        (book_dir / "book.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        _update(job_id, status="done", stage="done", progress=100, total_minutes=total_min, full_mp3=str(full),
                engine_stats=dict(nar.stats), fallback_chunks=len(fallback_chunks))
        _notify(title, total_min, book_dir, engine)
        if autoplay:
            _open_and_play(Path(results[0]["mp3"]) if results else full)
        return meta
    except RuntimeError as e:
        if engine == "gemini" and "gemini" in str(e).lower() and not isinstance(e, QuotaExhausted):
            _update(job_id, status="paused", stage="tts", error=f"Gemini failed on a chunk (rerun the same command; finished chunks are cached): {str(e)[:160]}")
            _notify(title, 0, book_dir, engine, error=str(e)[:160])
            raise
        if isinstance(e, QuotaExhausted):
            raise
        _update(job_id, status="error", error=str(e)[:300])
        _notify(title, 0, book_dir, engine, error=str(e)[:200])
        raise
    except QuotaExhausted as e:
        _update(job_id, status="paused", stage="tts", error=f"Gemini quota exhausted — rerun the same command tomorrow (chunks are cached) or enable billing: {str(e)[:160]}")
        _notify(title, 0, book_dir, engine, error="Gemini quota ਖ਼ਤਮ — ਕੱਲ੍ਹ ਉਹੀ command ਦੁਬਾਰਾ ਚਲਾਓ ਜਾਂ billing ਚਾਲੂ ਕਰੋ")
        raise
    except Exception as e:
        _update(job_id, status="error", error=str(e)[:300])
        _notify(title, 0, book_dir, engine, error=str(e)[:200])
        raise


def start_audiobook_job(pdf: str, engine: str = "gtts", pages=None, voice: str | None = None, correct: str = "auto", tempo: float | None = None) -> dict:
    pdf = str(Path(pdf).expanduser())
    job_id = f"{_slug(_title(Path(pdf)))[:30]}_{int(time.time())}"
    _update(job_id, status="queued", title=_title(Path(pdf)), pdf=pdf, engine=engine, progress=0,
            started=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    cmd = [PY, "-u", str(Path(__file__).resolve()), "run", pdf, "--engine", engine, "--job", job_id, "--correct", correct]
    if tempo:
        cmd += ["--tempo", str(tempo)]
    if pages:
        cmd += ["--pages", str(pages)]
    if voice:
        cmd += ["--voice", voice]
    log = open(JOBS / f"{job_id}.log", "ab")
    subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, cwd=str(ROOT))
    return job_status(job_id)


def _arg(args, flag, default=None):
    return args[args.index(flag) + 1] if flag in args and args.index(flag) + 1 < len(args) else default


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "list":
        for b in list_candidate_books():
            print(f"{b['pages']:4d} pages  {b['path']}")
    elif a[0] == "status":
        print(json.dumps(job_status(a[1]) if len(a) > 1 else list_jobs(), ensure_ascii=False, indent=1))
    elif a[0] == "start":
        print(json.dumps(start_audiobook_job(a[1], engine=_arg(a, "--engine", "gtts"), pages=_arg(a, "--pages"),
                                             voice=_arg(a, "--voice"), correct=_arg(a, "--correct", "auto")), ensure_ascii=False, indent=1))
    elif a[0] == "repair":
        print(json.dumps(repair_audiobook(a[1], engine=_arg(a, "--engine")), ensure_ascii=False))
    elif a[0] == "qcfix":
        print(json.dumps(qcfix_audiobook(a[1], engine=_arg(a, "--engine")), ensure_ascii=False, indent=1))
    elif a[0] == "run":
        meta = build_audiobook(a[1], engine=_arg(a, "--engine", "gtts"), pages=_arg(a, "--pages"),
                               job_id=_arg(a, "--job"), voice=_arg(a, "--voice"), correct=_arg(a, "--correct", "auto"),
                               tempo=float(_arg(a, "--tempo")) if _arg(a, "--tempo") else None)
        print(json.dumps({k: v for k, v in meta.items() if k != "chapters"}, ensure_ascii=False, indent=1))
        for c in meta["chapters"]:
            print(f"  {c['seconds']:7.1f}s  {c['title']}  pages {c['pages']}  chunks {c['chunks']}")
    else:
        print(__doc__)
