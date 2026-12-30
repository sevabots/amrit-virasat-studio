#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
virasat_notebook.py — ਵਿਰਾਸਤ ਨੋਟਬੁੱਕ (local, Punjabi-first NotebookLM-style workspace)
════════════════════════════════════════════════════════════════════════════════════
A notebook = a folder of SOURCES (scanned/text PDFs, txt/md, web pages, YouTube,
audio, images) turned into searchable Gurmukhi text, plus STUDIO outputs built
from those sources with citations:

  ask()            grounded Q&A with [S1 p.12] citations            (Qwythos local)
  studio(kind)     summary | faq | timeline | briefing | study_guide |
                   mind_map (mermaid) | flashcards | quiz             (Qwythos draft)
  audio_overview() two-host Punjabi conversation (script + audio)    see virasat_audio_overview.py
  video_overview() narrated Gurmukhi slides → mp4 + slide PNG/PDF    see virasat_video_overview.py

2026-10-28 (notebook_plus.py): blog · your own report · data table · infographic · slide deck;
options (language, count, difficulty, audience); a no-AI version of summary, timeline, flashcards,
quiz, mind map, data table, infographic and slides (used when no model answers, or brain="offline");
sources can be switched off / removed; .docx .epub .csv .xlsx .pptx .html and Wikipedia sources;
chat personas, saved chat and notes; study progress. Exports: notebook_export.py.

Everything is stored under ~/Amrit_Virasat/notebooks/<slug>/ :
  notebook.json · sources/S1.txt (+ S1.pages.json for page citations) · index/ · outputs/

Honesty: all generation is by the local Qwythos-9B (or `--brain hermes` when the
user explicitly wants the external agent). Outputs carry a "draft by <brain>" header.

CLI:
  python3 virasat_notebook.py create <name>
  python3 virasat_notebook.py add <name> <pdf|txt|url|youtube-url|wav|png>
  python3 virasat_notebook.py ask <name> "<question>"
  python3 virasat_notebook.py studio <name> <summary|faq|timeline|briefing|study_guide|mind_map|flashcards|quiz|
                                             blog|report|data_table|infographic|slide_deck>
                                      [--brain=offline] [--lang=en] [--count=more] [--difficulty=hard]
                                      [--variant=presenter] [--prompt="..."]
  python3 virasat_notebook.py list [name]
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
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = amrit_paths.ROOT   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (ਪਹਿਲਾਂ: Path(__file__).resolve().parent)
AGENTIC = Path.home() / "agentic_os"
for p in (str(ROOT), str(AGENTIC)):
    if p not in sys.path:
        sys.path.insert(0, p)
NOTEBOOKS = ROOT / "notebooks"
NOTEBOOKS.mkdir(parents=True, exist_ok=True)

if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")

_G = re.compile(r"[਀-੿]")
_DEV = re.compile(r"[ऀ-ॿ]")
_TOKEN = re.compile(r"[਀-੿]+|[A-Za-z]+|[0-9੦-੯]+")
_SENT = re.compile(r"(?<=[।॥\.\?!])\s+")
CHUNK_CHARS = 700
import notebook_plus as _np                       # noqa: E402  (standard library only)
_EXTRA_EXTS = _np.EXTRA_EXTS


def _slug(name: str) -> str:
    return re.sub(r"[^\w਀-੿]+", "_", name).strip("_")[:60] or "notebook"


def _dev_to_gurmukhi(text: str) -> str:
    if not _DEV.search(text):
        return text
    try:
        from indic_transliteration import sanscript
        from indic_transliteration.sanscript import transliterate
        return transliterate(text, sanscript.DEVANAGARI, sanscript.GURMUKHI)
    except Exception:
        return text


# ═══════════════════════════════════════════════════════════════════════════
#  Source ingestion
# ═══════════════════════════════════════════════════════════════════════════
def _ingest_pdf(path: Path, progress=None) -> tuple[str, list[dict]]:
    """Text layer if present, else Gurmukhi OCR (tesseract pan) page by page.
    PyMuPDF (fitz, AGPL — optional) when installed, else pdfplumber (MIT, in requirements.txt)."""
    pages = []
    native_total = 0
    try:
        import fitz
        doc = fitz.open(str(path))
        for i, pg in enumerate(doc):
            t = pg.get_text().strip()
            native_total += len(t)
            pages.append({"page": i + 1, "text": t})
        n = len(doc); doc.close()
    except ImportError:
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            for i, pg in enumerate(pdf.pages):
                t = (pg.extract_text() or "").strip()
                native_total += len(t)
                pages.append({"page": i + 1, "text": t})
        n = len(pages)
    if native_total < 40 * max(1, n):
        try:                                   # agentic_os's Punjabi OCR (Gurpreet's Mac) …
            from tools.punjabi_ocr import ocr_pdf
            r = ocr_pdf(str(path), progress_cb=(lambda d, t, pg: progress(d, t, f"OCR p.{pg}")) if progress else None)
            pages = [{"page": p["page"], "text": p["text"]} for p in r["pages"]]
        except ImportError:                    # … anywhere else: Tesseract directly
            pages = _np.ocr_pdf_tesseract(path, progress)
        # 2026-09-03: same strict cleaning as the audiobook pipeline (headers, watermarks, Latin noise)
        try:
            from virasat_book_pipeline import clean_pages
            pages = [{"page": c["page"], "text": c["clean"]} for c in clean_pages(pages)]
        except Exception:
            pass
    return "\n\n".join(p["text"] for p in pages), pages


def _ingest_url(url: str) -> tuple[str, list[dict]]:
    import notebook_plus as _np
    if _np.is_wikipedia(url):
        title, text = _np.wikipedia_text(url)
        pages = _paginate(text)
        pages[0]["title"] = title
        return text, pages
    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError:
        title, text = _np.fetch_url_text(url)
        pages = _paginate(text)
        pages[0]["title"] = title
        return text, pages
    html = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (VirasatNotebook)"}).text
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
        tag.decompose()
    title = (soup.title.string.strip() if soup.title and soup.title.string else url)
    paras = [p.get_text(" ", strip=True) for p in soup.find_all(["p", "h1", "h2", "h3", "li"])]
    text = "\n".join(x for x in paras if len(x) > 20)
    return text, [{"page": 1, "text": text, "title": title}]


def _pick_vtt(vtts: list[Path]) -> Path | None:
    """Prefer Punjabi (pa) → Hindi (hi) → English (en) subtitles instead of alphabetical order."""
    if not vtts:
        return None
    for lang in (".pa.", ".pan.", ".hi.", ".en."):
        hit = next((v for v in vtts if lang in v.name.lower()), None)
        if hit is not None:
            return hit
    return vtts[0]


def _ingest_youtube(url: str, workdir: Path, progress=None) -> tuple[str, list[dict]]:
    """Subtitles (pa/hi/en, manual or auto) via yt_dlp; else audio → whisper.
    Without the yt_dlp Python module the yt-dlp program (Homebrew) is used."""
    try:
        import yt_dlp
    except ImportError:
        title, vtt = _np.youtube_cli(url, workdir)
        if vtt is None:
            wav = _np.youtube_audio_cli(url, workdir)
            text, pages = _ingest_audio(wav, progress)
            pages[0]["title"] = title
            return text, pages
        return _vtt_source(vtt, title)
    workdir.mkdir(parents=True, exist_ok=True)
    opts = {"skip_download": True, "writesubtitles": True, "writeautomaticsub": True,
            "subtitleslangs": ["pa", "hi", "en"], "subtitlesformat": "vtt",
            "outtmpl": str(workdir / "yt.%(ext)s"), "quiet": True, "no_warnings": True}
    title = url
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title") or url
    vtt = _pick_vtt(sorted(workdir.glob("yt*.vtt")))
    if vtt is not None:
        return _vtt_source(vtt, title)
    # no subtitles → audio + whisper
    opts = {"format": "bestaudio/best", "outtmpl": str(workdir / "yt_audio.%(ext)s"), "quiet": True, "no_warnings": True,
            "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}]}
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    wav = next(workdir.glob("yt_audio.*"))
    text, pages = _ingest_audio(wav, progress)
    pages[0]["title"] = title
    return text, pages


VTT_PAGE_SEC = 45          # one cited "page" per ~45 s of a video, so a reference points at a time


def _vtt_time(t: str) -> float:
    parts = t.strip().replace(",", ".").split(":")
    try:
        sec = float(parts[-1]) + (int(parts[-2]) * 60 if len(parts) > 1 else 0) + (int(parts[-3]) * 3600 if len(parts) > 2 else 0)
    except (ValueError, IndexError):
        return 0.0
    return sec


def _vtt_source(vtt: Path, title: str) -> tuple[str, list[dict]]:
    """Subtitles → pages of ~45 s, each with its start time (t_start), so every citation is [S1 12:30], not the
    whole video. YouTube's automatic captions show each line again while it scrolls; a line that repeats one of
    the last three is dropped (a line sung again later is kept).
    (2026-11-25: before this the whole video was one page — found by asking the same questions in Gemini
    Notebook, which also highlights the whole transcript when captions have no punctuation.)"""
    raw = vtt.read_text(encoding="utf-8", errors="ignore")
    recent, cues, t = [], [], 0.0             # only the last few lines: kirtan repeats lines on purpose
    for ln in raw.splitlines():
        ln = ln.strip()
        if "-->" in ln:
            t = _vtt_time(ln.split("-->")[0])
            continue
        if not ln or ln.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or ln.isdigit():
            continue
        ln = re.sub(r"<[^>]+>", "", ln).strip()
        if ln and ln not in recent:
            recent = (recent + [ln])[-3:]
            cues.append((t, _dev_to_gurmukhi(ln)))
    text = " ".join(c[1] for c in cues)
    pages, cur, start = [], [], None
    for tt, line in cues:
        if start is None:
            start = tt
        if cur and tt - start >= VTT_PAGE_SEC:
            pages.append({"page": len(pages) + 1, "text": " ".join(cur), "t_start": round(start, 1)})
            cur, start = [], tt
        cur.append(line)
    if cur:
        pages.append({"page": len(pages) + 1, "text": " ".join(cur), "t_start": round(start or 0.0, 1)})
    if not pages:
        pages = [{"page": 1, "text": text}]
    pages[0]["title"] = title
    pages[0]["how"] = f"subtitles {vtt.name}"
    return text, pages


def _ingest_audio(path: Path, progress=None) -> tuple[str, list[dict]]:
    """Audio/video → timestamped pages (~45 s each). Uses faster-whisper first, with automatic fallback to
    openai-whisper / media_lab so offline or alternate Python environments always work."""
    parts = []
    err = None
    try:
        from faster_whisper import WhisperModel
        import numpy as np
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ar", "16000", "-ac", "1", "-f", "f32le", "-"],
                             capture_output=True, timeout=1800).stdout
        audio = np.frombuffer(raw, dtype=np.float32)
        model = WhisperModel("small", device="cpu", compute_type="int8")
        segs, _info = model.transcribe(audio, beam_size=2, vad_filter=True)
        for s in segs:
            txt = _dev_to_gurmukhi(s.text.strip())
            if txt:
                parts.append({"t": round(float(s.start), 1), "text": txt})
    except Exception as e:
        err = e
        parts = []
    if not parts:
        try:
            import media_lab as ml
            res = ml.transcribe(str(path), lang="auto", engine="whisper", model="small")
            for s in res.get("segments") or []:
                txt = _dev_to_gurmukhi(str(s.get("text", "")).strip())
                if txt:
                    parts.append({"t": round(float(s.get("start", 0.0)), 1), "text": txt})
            if not parts and (res.get("text") or "").strip():
                parts.append({"t": 0.0, "text": _dev_to_gurmukhi(res["text"].strip())})
        except Exception as e2:
            if err is not None:
                raise RuntimeError(f"speech-to-text failed ({err}; fallback: {e2})") from None
            raise
    text = " ".join(p["text"] for p in parts)
    # one "page" per ~45 s (same granularity as YouTube captions) so citations point to exact moments
    pages, cur, start = [], [], None
    for p in parts:
        if start is None:
            start = p["t"]
        if cur and p["t"] - start >= VTT_PAGE_SEC:
            pages.append({"page": len(pages) + 1, "text": " ".join(cur), "t_start": round(start, 1)})
            cur, start = [], p["t"]
        cur.append(p["text"])
    if cur:
        pages.append({"page": len(pages) + 1, "text": " ".join(cur), "t_start": round(start or 0.0, 1)})
    if not pages:
        pages = [{"page": 1, "text": text, "t_start": 0.0}]
    return text, pages


def _ingest_image(path: Path) -> tuple[str, list[dict]]:
    try:
        from tools.punjabi_ocr import ocr_image
        r = ocr_image(str(path), psm=3)
        text = r.get("text", "") if r.get("ok") else ""
    except ImportError:
        text = _np.ocr_image_tesseract(path)
    return text, [{"page": 1, "text": text}]


# ═══════════════════════════════════════════════════════════════════════════
#  Retrieval: BM25 over tokens + character 3-grams (robust to OCR errors)
# ═══════════════════════════════════════════════════════════════════════════
def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text)]


def _trigrams(text: str) -> set[str]:
    t = re.sub(r"\s+", " ", text)
    return {t[i:i + 3] for i in range(len(t) - 2)} if len(t) >= 3 else set()


class _Index:
    """BM25 + character-trigram overlap. 2026-11-16: inverted lists (term → pieces, trigram → pieces) instead of
    scoring every piece in a Python loop for every question — the same ranking, far less work on big notebooks."""

    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.post: dict = {}          # term → [(piece, count)]
        self.tpost: dict = {}         # trigram → [piece]
        self.dl = []
        for i, c in enumerate(chunks):
            tf = Counter(_tokens(c["text"]))
            self.dl.append(sum(tf.values()))
            for t, f in tf.items():
                self.post.setdefault(t, []).append((i, f))
            for g in _trigrams(c["text"]):
                self.tpost.setdefault(g, []).append(i)
        self.N = max(1, len(chunks))
        self.avgdl = (sum(self.dl) / self.N if self.N else 1.0) or 1.0

    def search(self, query: str, k: int = 6, k1=1.5, b=0.75) -> list[tuple[float, dict]]:
        s1: dict = {}
        for term in _tokens(query):
            pl = self.post.get(term)
            if not pl:
                continue
            idf = math.log(1 + (self.N - len(pl) + 0.5) / (len(pl) + 0.5))
            for i, f in pl:
                s1[i] = s1.get(i, 0.0) + idf * f * (k1 + 1) / (f + k1 * (1 - b + b * self.dl[i] / self.avgdl))
        qt = _trigrams(query)
        s2: dict = {}
        for g in qt:
            for i in self.tpost.get(g, ()):
                s2[i] = s2.get(i, 0) + 1
        max1 = max(s1.values(), default=0) or 1.0
        nq = max(1, len(qt))
        ranked = sorted(((0.7 * s1.get(i, 0.0) / max1 + 0.3 * s2.get(i, 0) / nq, i) for i in set(s1) | set(s2)),
                        key=lambda x: (-x[0], x[1]))
        return [(round(sc, 3), self.chunks[i]) for sc, i in ranked[:k] if sc > 0]


# ═══════════════════════════════════════════════════════════════════════════
#  Notebook
# ═══════════════════════════════════════════════════════════════════════════
class Notebook:
    def __init__(self, name: str, create: bool = False):
        self.name = name
        self.dir = NOTEBOOKS / _slug(name)
        self.meta_path = self.dir / "notebook.json"
        if self.meta_path.exists():
            self.meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
        elif create:
            self.dir.mkdir(parents=True, exist_ok=True)
            for d in ("sources", "index", "outputs"):
                (self.dir / d).mkdir(exist_ok=True)
            self.meta = {"name": name, "created": datetime.now().strftime("%Y-%m-%d %H:%M"), "sources": []}
            self._save()
        else:
            raise FileNotFoundError(f"notebook '{name}' not found — create it first")
        self._index = None

    # ── persistence ─────────────────────────────────────────────────────────
    def _save(self):
        self.meta_path.write_text(json.dumps(self.meta, ensure_ascii=False, indent=1), encoding="utf-8")

    @staticmethod
    def list_all() -> list[dict]:
        out = []
        for p in sorted(NOTEBOOKS.glob("*/notebook.json")):
            try:
                m = json.loads(p.read_text(encoding="utf-8"))
                out.append({"name": m["name"], "sources": len(m.get("sources", [])), "created": m.get("created"),
                            "outputs": sorted(x.name for x in (p.parent / "outputs").glob("*") if x.is_file())})
            except Exception:
                continue
        return out

    # ── sources ─────────────────────────────────────────────────────────────
    def add_source(self, src: str, title: str | None = None, kind: str | None = None, progress=None) -> dict:
        nums = [int(x["id"][1:]) for x in self.meta["sources"] if str(x.get("id", "")).startswith("S")
                and x["id"][1:].isdigit()]
        nums += [int(m.group(1)) for m in (re.match(r"S(\d+)\.txt$", f.name) for f in (self.dir / "sources").glob("**/S*.txt")) if m]
        sid = f"S{max(nums + [0]) + 1}"            # never reuse an id (a removed source keeps its files)
        src_s = str(src)
        if kind is None:
            low = src_s.lower()
            if re.match(r"https?://(www\.)?(youtube\.com|youtu\.be)/", low):
                kind = "youtube"
            elif low.startswith("http"):
                kind = "url"
            elif low.endswith(".pdf"):
                kind = "pdf"
            elif low.endswith((".vtt", ".srt")):
                kind = "subtitles"
            elif low.endswith((".txt", ".md", ".markdown")):
                kind = "text"
            elif low.endswith((".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".mp4", ".mov", ".mkv", ".webm")):
                kind = "audio"
            elif low.endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp")):
                kind = "image"
            elif low.endswith(_EXTRA_EXTS):
                kind = "doc"
            else:
                kind = "raw"
        t0 = time.time()
        if kind == "pdf":
            text, pages = _ingest_pdf(Path(src_s).expanduser(), progress)
            title = title or re.sub(r"[_\-]+", " ", Path(src_s).stem)
        elif kind == "text":
            text = Path(src_s).expanduser().read_text(encoding="utf-8", errors="ignore")
            pages = _paginate(text); title = title or Path(src_s).stem
        elif kind == "subtitles":                     # a .vtt / .srt file: pages of ~45 s with their times
            text, pages = _vtt_source(Path(src_s).expanduser(), title or Path(src_s).stem)
            title = title or Path(src_s).stem
        elif kind == "url":
            text, pages = _ingest_url(src_s); title = title or pages[0].get("title", src_s)
        elif kind == "youtube":
            text, pages = _ingest_youtube(src_s, self.dir / "sources" / f"{sid}_yt", progress)
            title = title or pages[0].get("title", src_s)
        elif kind == "audio":
            text, pages = _ingest_audio(Path(src_s).expanduser(), progress); title = title or Path(src_s).stem
        elif kind == "image":
            text, pages = _ingest_image(Path(src_s).expanduser()); title = title or Path(src_s).stem
        elif kind == "doc":
            import notebook_plus as _np
            text, pages = _np.ingest_file(src_s); title = title or pages[0].get("title") or Path(src_s).stem
        else:   # raw text passed directly
            text = src_s; pages = _paginate(text); title = title or text[:40]
        if len(text.strip()) < 20:
            raise RuntimeError(f"no usable text extracted from {src_s} ({kind})")
        (self.dir / "sources" / f"{sid}.txt").write_text(text, encoding="utf-8")
        (self.dir / "sources" / f"{sid}.pages.json").write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
        entry = {"id": sid, "kind": kind, "title": title, "origin": src_s, "pages": len(pages), "chars": len(text),
                 "gurmukhi_ratio": round(len(_G.findall(text)) / max(1, len(re.findall(r"[਀-੿A-Za-z]", text))), 3),
                 "added": datetime.now().strftime("%Y-%m-%d %H:%M"), "seconds": round(time.time() - t0, 1),
                 "enabled": True}
        self.meta["sources"].append(entry)
        self._save()
        self._index = None
        (self.dir / "index" / "chunks.json").unlink(missing_ok=True)
        return entry

    def set_source_enabled(self, sid: str, enabled: bool) -> None:
        """Switch a source off/on for questions and Studio outputs (NotebookLM's source checkboxes)."""
        for s in self.meta["sources"]:
            if s["id"] == sid:
                s["enabled"] = bool(enabled)
        self._save()
        self._index = None

    def remove_source(self, sid: str) -> dict:
        """Take a source out of the notebook. Its files move to sources/_removed/ (nothing is deleted)."""
        entry = next((s for s in self.meta["sources"] if s["id"] == sid), None)
        if entry is None:
            raise KeyError(sid)
        dst = self.dir / "sources" / "_removed"
        dst.mkdir(parents=True, exist_ok=True)
        for f in (self.dir / "sources").glob(f"{sid}.*"):
            f.rename(dst / f.name)
        self.meta["sources"] = [s for s in self.meta["sources"] if s["id"] != sid]
        self._save()
        self._index = None
        (self.dir / "index" / "chunks.json").unlink(missing_ok=True)
        return entry

    def enabled_sources(self) -> list:
        return [s for s in self.meta["sources"] if s.get("enabled", True)]

    def source_text(self, sid: str) -> str:
        return (self.dir / "sources" / f"{sid}.txt").read_text(encoding="utf-8")

    # ── chunks / index ──────────────────────────────────────────────────────
    def chunks(self) -> list[dict]:
        cache = self.dir / "index" / "chunks.json"
        if cache.exists():
            try:
                got = json.loads(cache.read_text(encoding="utf-8"))
                if not any(len(c.get("text", "")) > 3 * CHUNK_CHARS for c in got):   # old giant passages → re-cut
                    return got
            except Exception:
                pass
        out = []
        for s in self.meta["sources"]:
            pages = json.loads((self.dir / "sources" / f"{s['id']}.pages.json").read_text(encoding="utf-8"))
            for pg in pages:
                for j, ch in enumerate(_chunk_page(pg["text"])):
                    out.append({"source": s["id"], "title": s["title"], "page": pg.get("page", 1),
                                "t_start": pg.get("t_start"), "idx": j, "text": ch})
        cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        return out

    def index(self) -> _Index:
        if self._index is None:
            on = {s["id"] for s in self.enabled_sources()}
            self._index = _Index([c for c in self.chunks() if c["source"] in on])
        return self._index

    def retrieve(self, query: str, k: int = 6) -> list[dict]:
        return [{"score": sc, **c} for sc, c in self.index().search(query, k)]

    def _embed_texts(self, texts: list[str]) -> list[list[float]] | None:
        """Free Gemini `text-embedding-004` batch embeddings (cached on disk; None when offline)."""
        if not texts:
            return []
        try:
            import urllib.request
            from virasat_book_pipeline import Narrator
            key = Narrator._gemini_key()
        except Exception:
            return None
        cache_f = self.dir / "_embed_cache.json"
        cache = {}
        if cache_f.exists():
            try:
                cache = json.loads(cache_f.read_text(encoding="utf-8"))
            except Exception:
                cache = {}
        keys = [hashlib.sha1(t[:1200].encode("utf-8")).hexdigest()[:16] for t in texts]
        missing_idx = [i for i, k_ in enumerate(keys) if k_ not in cache]
        if missing_idx:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:batchEmbedContents?key={key}"
            # Batch up to 64 texts per call (free tier)
            for b0 in range(0, len(missing_idx), 64):
                batch_i = missing_idx[b0:b0 + 64]
                reqs = [{"model": "models/text-embedding-004",
                         "content": {"parts": [{"text": texts[i][:1200]}]}} for i in batch_i]
                try:
                    req = urllib.request.Request(
                        url, data=json.dumps({"requests": reqs}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(req, timeout=20) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    embs = data.get("embeddings") or []
                    for i, em in zip(batch_i, embs):
                        vals = em.get("values")
                        if vals:
                            cache[keys[i]] = vals
                except Exception:
                    return None
            try:
                cache_f.write_text(json.dumps(cache), encoding="utf-8")
            except Exception:
                pass
        if not all(k_ in cache for k_ in keys):
            return None
        return [cache[k_] for k_ in keys]

    def retrieve_hybrid(self, query: str, k: int = 6) -> list[dict]:
        """Hybrid Retrieval: fuses fast BM25 (55%) + dense semantic cosine similarity (45%).
        Seamlessly falls back to pure BM25 whenever offline or for very large uncached books."""
        bm_hits = self.retrieve(query, k=max(k * 3, 18))
        on = {s["id"] for s in self.enabled_sources()}
        chunks = [c for c in self.chunks() if c["source"] in on]
        if not chunks or len(chunks) > 250:
            return bm_hits[:k]
        embs = self._embed_texts([query] + [c["text"] for c in chunks])
        if not embs or len(embs) != len(chunks) + 1:
            return bm_hits[:k]
        qv = embs[0]
        qn = math.sqrt(sum(x * x for x in qv)) + 1e-9
        bm_map = {(h["source"], h.get("page"), h.get("idx")): h["score"] for h in bm_hits}
        max_bm = max((h["score"] for h in bm_hits), default=1.0) or 1.0
        scored = []
        for c, cv in zip(chunks, embs[1:]):
            cn = math.sqrt(sum(x * x for x in cv)) + 1e-9
            cos = max(0.0, sum(a * b for a, b in zip(qv, cv)) / (qn * cn))
            bm_norm = bm_map.get((c["source"], c.get("page"), c.get("idx")), 0.0) / max_bm
            fused = 0.55 * bm_norm + 0.45 * cos
            if fused > 0.12:
                scored.append((round(fused, 4), c))
        scored.sort(key=lambda x: -x[0])
        return [{"score": sc, **c} for sc, c in scored[:k]] or bm_hits[:k]

    # ── grounded Q&A ────────────────────────────────────────────────────────
    @staticmethod
    def _ref(c: dict) -> str:
        if c.get("t_start") is not None:
            m, s = divmod(int(c["t_start"]), 60)
            return f"{c['source']} {m:02d}:{s:02d}"
        return f"{c['source']} p.{c['page']}"

    def ref_link(self, ref: str) -> str | None:
        """A time reference of a YouTube source → the video opened at that moment (…&t=750). Else None."""
        m = re.match(r"(S\d+) (\d{2,3}):(\d\d)$", ref.strip())
        if not m:
            return None
        src = next((x for x in self.meta["sources"] if x["id"] == m.group(1)), None)
        if not src or src.get("kind") != "youtube":
            return None
        sec = int(m.group(2)) * 60 + int(m.group(3))
        o = src["origin"]
        return f"{o}{'&' if '?' in o else '?'}t={sec}"

    def extractive_answer(self, question: str, hits: list[dict], max_sents: int = 4) -> list[dict]:
        """No-LLM answer: the source sentences that best match the question, with refs.
        Always grounded — this is the floor the LLM answer must beat."""
        qt = set(_tokens(question)); qg = _trigrams(question)
        cands = []
        for c in hits:
            for sent in _SENT.split(c["text"]):
                sent = sent.strip()
                if len(sent) < 15:
                    continue
                st = set(_tokens(sent))
                score = len(qt & st) / max(1, len(qt)) + 0.5 * len(qg & _trigrams(sent)) / max(1, len(qg))
                if score > 0.08:
                    cands.append((score, sent, self._ref(c)))
        cands.sort(key=lambda x: -x[0])
        return [{"text": s, "ref": r, "score": round(sc, 3)} for sc, s, r in cands[:max_sents]]

    @staticmethod
    def _grounded(answer: str, hits: list[dict], min_ratio: float = 0.6) -> float:
        """Share of the answer's content words that occur in the retrieved chunks."""
        pool = set()
        for c in hits:
            pool |= set(_tokens(c["text"]))
        words = [w for w in _tokens(answer) if len(w) > 2]
        if not words:
            return 0.0
        return sum(1 for w in words if w in pool) / len(words)

    def ask(self, question: str, k: int = 6, brain: str = "auto", style: str = "", lang: str = "pa",
            context: list | None = None, top_n: int = 4) -> dict:
        """Grounded Q&A. 2026-09-03: Qwythos hallucinated word-salad over noisy OCR context,
        so the prompt is now EXTRACTIVE-first (quote the source sentences verbatim, then one
        line of explanation), the reply must pass a grounding check (≥60% of its content
        words present in the retrieved chunks), and otherwise the pure-retrieval extractive
        answer is returned — always honest, never invented."""
        query = question
        if context and len(_tokens(question)) < 5:          # short follow-up ("ਕਿਉਂ?") → use the last question too
            query = context[-1] + " " + question
        import notebook_deep as nd
        # 2026-11-16: a question in another language / other words than the sources is also searched in the
        # sources' own language (the model rewrites it); top_n passages instead of a fixed 4 (bigger models read more).
        hits, how = nd.smart_retrieve(self, query, max(k, top_n), brain=brain)
        if brain != "offline" and not hits:
            hy = self.retrieve_hybrid(query, k=max(k, top_n))
            if hy:
                hits, how = hy, "hybrid_semantic"
        if not hits:
            return {"answer": "ਸਰੋਤਾਂ ਵਿੱਚ ਇਸ ਸਵਾਲ ਨਾਲ ਮੇਲ ਖਾਂਦਾ ਕੁਝ ਨਹੀਂ ਮਿਲਿਆ।", "citations": [], "chunks": [], "mode": "none",
                    "search": how}
        top = hits[:max(1, top_n)]
        extract = self.extractive_answer(query, top)
        ctx = "\n\n".join(f"[{self._ref(c)}] {c['text']}" for c in top)
        explain = {"en": "add 2-4 clear, well-structured sentences in plain English explaining the answer and key context from the passages.",
                   "hi": "add 2-4 clear, well-structured sentences in plain Hindi explaining the answer and key context from the passages."}.get(
            lang, "add 2-4 clear, well-structured sentences in natural Gurmukhi Punjabi explaining the answer and key context from the passages.")
        if style:
            explain = explain + " " + style
        prompt = ("Below are source passages (OCR text, may contain errors) and a question. Answer ONLY from the passages.\n"
                  "Step 1: quote VERBATIM the 1-3 key sentences from the passages that directly answer the question, each followed by its "
                  "reference in brackets exactly as given, e.g. [S1 p.3].\nStep 2: " + explain + "\n"
                  "Keep every claim strictly grounded in the passages above with inline [Sx p.N] citations.\n"
                  "If the passages do not contain the answer, reply exactly: "
                  "ਸਰੋਤਾਂ ਵਿੱਚ ਨਹੀਂ ਮਿਲਿਆ। Do not add anything that is not in the passages.\n\n"
                  f"{ctx}\n\nQuestion: {question}")
        answer = None if brain == "offline" else _brain_ask(prompt, brain=brain, max_tokens=1100 if style else 900)
        from virasat_brain import LAST_BACKEND
        mode = f"llm:{LAST_BACKEND.get('name') or brain}"
        ground = self._grounded(answer, top) if answer else 0.0
        # every [S1 p.3] is checked against the passage it names: kept, moved to the passage that says it, or removed
        answer, cite_check = nd.verify_citations(answer, top, self._ref) if answer else (answer, None)
        cited = list(cite_check["refs"]) if cite_check else []
        if not answer or ground < 0.5 or not cited:
            # LLM answer not trustworthy → extractive floor
            mode = "extractive" if extract else "none"
            answer = ("\n".join(f"{e['text']} [{e['ref']}]" for e in extract) if extract else "ਸਰੋਤਾਂ ਵਿੱਚ ਨਹੀਂ ਮਿਲਿਆ।")
            cited = [e["ref"] for e in extract]
            cite_check = None
        cites, aw = [], set(_tokens(answer))
        for ref in dict.fromkeys(cited):                  # one entry per reference: the piece on that page that the answer uses
            cands = [c for c in top if self._ref(c) == ref]
            if cands:
                c = max(cands, key=lambda c: len(aw & set(_tokens(c["text"]))))
                best = max((s_ for s_ in _SENT.split(c["text"]) if s_.strip()), key=lambda s_: len(aw & set(_tokens(s_))),
                           default="")
                at = max(0, c["text"].find(best) - 40) if best else 0      # the excerpt starts just before the sentence used
                cites.append({"ref": ref, "title": c["title"], "text": ("…" if at else "") + c["text"][at:at + 300]})
        return {"question": question, "answer": answer, "citations": cites, "mode": mode, "grounding": round(ground, 2),
                "extractive": extract, "chunks": [{"ref": self._ref(c), "score": c["score"]} for c in hits], "brain": brain,
                "search": how, "citation_check": ({k_: v for k_, v in cite_check.items() if k_ != "refs"} if cite_check else None)}

    # ── representative text for studio outputs ──────────────────────────────
    def overview_text(self, max_chars: int = 7000) -> str:
        """What the model reads about the sources. 2026-11-16: the whole text when it fits in max_chars, otherwise
        the most central sentence from every part of every source (notebook_deep.context_for) — before, it was a
        few evenly spaced pieces, so most of a long source was never seen."""
        try:
            import notebook_deep as nd
            text = nd.context_for(self, max_chars)[0]
            if text:
                return text
        except Exception:
            pass
        return self._overview_sampled(max_chars)

    def _overview_sampled(self, max_chars: int = 7000) -> str:
        chunks = self.chunks()
        if not chunks:
            return ""
        per = max(1, max_chars // max(1, len(self.enabled_sources())))
        parts = []
        for s in self.enabled_sources():
            cs = [c for c in chunks if c["source"] == s["id"]]
            if not cs:
                continue
            # spread samples across the source: start, then evenly spaced
            n = max(1, per // CHUNK_CHARS)
            step = max(1, len(cs) // n)
            picked = cs[::step][:n]
            parts.append(f"## {s['id']} {s['title']}\n" + "\n".join(f"[{self._ref(c)}] {c['text']}" for c in picked))
        return "\n\n".join(parts)[:max_chars]

    # ── studio outputs ──────────────────────────────────────────────────────
    STUDIO = {
        "summary": ("ਸਾਰ", "ਇਨ੍ਹਾਂ ਸਰੋਤਾਂ ਦਾ 8-12 ਵਾਕਾਂ ਦਾ ਸਾਰ ਗੁਰਮੁਖੀ ਵਿੱਚ ਲਿਖੋ; ਮੁੱਖ ਤੱਥਾਂ ਨਾਲ ਹਵਾਲੇ [S1 p.3] ਲਾਓ।",
                    {"summary": "str", "key_points": ["str"]}),
        "faq": ("ਅਕਸਰ ਪੁੱਛੇ ਸਵਾਲ", "ਇਨ੍ਹਾਂ ਸਰੋਤਾਂ ਤੋਂ 8 ਸਵਾਲ-ਜਵਾਬ ਬਣਾਓ (ਗੁਰਮੁਖੀ), ਹਰ ਜਵਾਬ 1-3 ਵਾਕ, ਹਵਾਲੇ ਨਾਲ।",
                {"items": [{"q": "str", "a": "str", "ref": "str"}]}),
        "timeline": ("ਸਮਾਂ-ਰੇਖਾ", "ਸਰੋਤਾਂ ਵਿੱਚ ਆਈਆਂ ਘਟਨਾਵਾਂ ਦੀ ਸਮਾਂ-ਰੇਖਾ ਬਣਾਓ (ਸਾਲ/ਤਾਰੀਖ਼ ਜੇ ਦਿੱਤੀ ਹੈ, ਨਹੀਂ ਤਾਂ ਕ੍ਰਮ), 6-15 ਘਟਨਾਵਾਂ, ਹਵਾਲੇ ਨਾਲ।",
                     {"events": [{"when": "str", "what": "str", "ref": "str"}]}),
        "briefing": ("ਬ੍ਰੀਫਿੰਗ ਦਸਤਾਵੇਜ਼", "ਇੱਕ ਬ੍ਰੀਫਿੰਗ ਦਸਤਾਵੇਜ਼ ਲਿਖੋ: ਵਿਸ਼ਾ, ਪਿਛੋਕੜ, ਮੁੱਖ ਤੱਥ (5-8), ਮਹੱਤਵ, ਖੁੱਲ੍ਹੇ ਸਵਾਲ — ਗੁਰਮੁਖੀ, ਹਵਾਲੇ ਨਾਲ।",
                     {"topic": "str", "background": "str", "key_facts": ["str"], "significance": "str", "open_questions": ["str"]}),
        "study_guide": ("ਅਧਿਐਨ ਗਾਈਡ", "ਵਿਦਿਆਰਥੀ ਲਈ ਅਧਿਐਨ ਗਾਈਡ: ਮੁੱਖ ਵਿਸ਼ੇ (5), ਮਹੱਤਵਪੂਰਨ ਨਾਮ/ਥਾਵਾਂ (ਹਰੇਕ 1 ਵਾਕ), 6 ਅਭਿਆਸ ਸਵਾਲ, ਸ਼ਬਦਾਵਲੀ (6) — ਗੁਰਮੁਖੀ।",
                        {"themes": ["str"], "people_places": [{"name": "str", "note": "str"}], "practice_questions": ["str"], "glossary": [{"term": "str", "meaning": "str"}]}),
        "mind_map": ("ਮਨ-ਨਕਸ਼ਾ", "ਇੱਕ ਮਨ-ਨਕਸ਼ਾ ਬਣਾਓ: ਕੇਂਦਰੀ ਵਿਸ਼ਾ, 4-6 ਸ਼ਾਖਾਵਾਂ, ਹਰ ਸ਼ਾਖਾ ਦੇ 2-4 ਪੱਤੇ (ਛੋਟੇ ਵਾਕੰਸ਼, ਗੁਰਮੁਖੀ)।",
                     {"center": "str", "branches": [{"name": "str", "leaves": ["str"]}]}),
        "flashcards": ("ਫਲੈਸ਼ਕਾਰਡ", "10 ਫਲੈਸ਼ਕਾਰਡ ਬਣਾਓ: ਅੱਗੇ ਸਵਾਲ/ਸ਼ਬਦ, ਪਿੱਛੇ ਜਵਾਬ (1-2 ਵਾਕ), ਗੁਰਮੁਖੀ, ਹਵਾਲੇ ਨਾਲ।",
                       {"cards": [{"front": "str", "back": "str", "ref": "str"}]}),
        "quiz": ("ਕੁਇਜ਼", "8 ਬਹੁ-ਚੋਣ ਸਵਾਲ ਬਣਾਓ (4 ਵਿਕਲਪ, ਇੱਕ ਸਹੀ, ਸਹੀ ਦਾ index 0-3, ਛੋਟੀ ਵਿਆਖਿਆ), ਗੁਰਮੁਖੀ, ਹਵਾਲੇ ਨਾਲ।",
                 {"questions": [{"q": "str", "options": ["str"], "answer": 0, "why": "str", "ref": "str"}]}),
    }

    def studio(self, kind: str, brain: str = "auto", focus: str = "", progress=None, **opts) -> dict:
        """One Studio output. brain: auto | qwythos (local only) | hermes | offline (no AI).
        opts: lang (pa/en/hi) · count (fewer/standard/more) · difficulty (easy/medium/hard) · audience ·
              variant (slide_deck: detailed/presenter) · prompt (report: what to write) ·
              depth (standard | deep = 📚 every part of every source is read first, see notebook_deep.py) ·
              context (small | medium | large = how much text the model is given).
        When the model gives nothing usable, kinds that have a no-AI version use it (marked so)."""
        if kind not in self.STUDIO:
            raise ValueError(f"unknown studio kind {kind}; choose from {list(self.STUDIO)}")
        if not self.enabled_sources():
            raise RuntimeError("no sources are switched on in this notebook")
        label, instr, schema = self.STUDIO[kind]
        data, why_offline, cover = None, "", None
        if brain != "offline":
            import notebook_deep as nd
            ctx, cover = nd.context_for(self, nd.budget(opts.get("context")), focus=focus,
                                        depth=opts.get("depth") or "standard", brain=brain, progress=progress)
            extra = _np.options_text(kind, opts)
            prompt = (f"{_np.fill_instruction(kind, instr, opts)}\n{extra}\n"
                      f"ਸਿਰਫ਼ ਇਹ JSON ਢਾਂਚਾ ਵਾਪਸ ਕਰੋ: {json.dumps(schema, ensure_ascii=False)}\n\nਸਰੋਤ:\n{ctx}")
            data = _brain_ask_json(prompt, brain=brain, max_tokens=3000 if kind in ("slide_deck", "blog", "report") else 2500)
            if isinstance(data, dict):
                data = _np.normalise(kind, data)
                if not _np.ok_for(kind, data):
                    data, why_offline = None, "the model's answer was incomplete"
            else:
                data, why_offline = None, "no text model answered"
        if data is None:
            if kind not in _np.OFFLINE:
                raise RuntimeError(f"'{label}' needs a text model ({why_offline or 'no-AI mode'}). Start your brain / "
                                   "Ollama / LM Studio or add one in ⚙️ Models. · ਇਸ ਲਈ AI model ਚਾਹੀਦਾ ਹੈ।")
            data = _np.normalise(kind, _np.OFFLINE[kind](self, focus=focus, count=_offline_count(kind, opts),
                                                         variant=opts.get("variant", "detailed")))
            data["_mode"] = "offline"
            data["_offline_reason"] = why_offline or "chosen"
            used = "no AI"
        else:
            from virasat_brain import LAST_BACKEND as _LB
            used = _LB.get("name") or brain
            data["_mode"] = f"ai:{used}"
        # grounding score: share of the output's content words that occur in the sources (same language only)
        pool = set()
        for c in self.index().chunks:
            pool |= set(_tokens(c["text"]))
        words = [w for w in _tokens(json.dumps({k: v for k, v in data.items() if not k.startswith("_")},
                                               ensure_ascii=False)) if len(w) > 2]
        same_lang = opts.get("lang", "pa") == "pa" or data["_mode"] == "offline"
        data["_grounding"] = round(sum(1 for w in words if w in pool) / max(1, len(words)), 2) if same_lang else None
        data["_options"] = {k: v for k, v in opts.items() if v not in (None, "")}
        if focus:
            data["_focus"] = focus
        if data["_mode"] == "offline":
            cover = {"mode": "offline", "share": 1.0,
                     "label_pa": "📖 ਬਿਨਾਂ AI: ਸਰੋਤਾਂ ਦੇ ਸਾਰੇ ਵਾਕਾਂ ਵਿੱਚੋਂ ਚੋਣ" + (" (ਖ਼ਾਸ ਵਿਸ਼ੇ ਦੇ ਟੁਕੜੇ)" if focus else ""),
                     "label_en": "📖 no AI: chosen from all the sentences of the sources"}
        if cover:
            data["_coverage"] = cover                      # ਕਿੰਨਾ ਪੜ੍ਹ ਕੇ ਬਣਿਆ — ਸੱਚ ਸੱਚ
        data["_made"] = time.strftime("%Y-%m-%d %H:%M:%S")
        md = _studio_markdown(kind, label, data, self, used)
        out = self.dir / "outputs" / f"{kind}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        js = json.dumps(data, ensure_ascii=False, indent=1)
        (self.dir / "outputs" / f"{kind}.json").write_text(js, encoding="utf-8")
        # 2026-11-16: every output is kept (NotebookLM keeps each one in its Studio list); before, a new summary
        # replaced the old one.
        hist = self.dir / "outputs" / "history"
        hist.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        n = 1
        while (hist / f"{kind}_{stamp}-{n:02d}.json").exists():
            n += 1
        base = hist / f"{kind}_{stamp}-{n:02d}"
        base.with_suffix(".json").write_text(js, encoding="utf-8")
        base.with_suffix(".md").write_text(md, encoding="utf-8")
        return {"kind": kind, "label": label, "file": str(out), "data": data, "brain": used, "mode": data["_mode"],
                "history": str(base.with_suffix(".json"))}

    def output_history(self, kind: str | None = None) -> list:
        """Every saved output, newest first: [{"kind", "file", "md", "made", "mode"}]."""
        res = []
        for f in sorted((self.dir / "outputs" / "history").glob("*.json"), key=lambda x: x.name, reverse=True):
            k = f.stem.rsplit("_", 1)[0]
            if k in self.STUDIO and (kind is None or k == kind):
                res.append({"kind": k, "file": str(f), "md": str(f.with_suffix(".md")), "stamp": f.stem.rsplit("_", 1)[1]})
        return res

    def last_output(self, kind: str) -> dict | None:
        """The saved JSON of the last Studio output of this kind, or None."""
        p = self.dir / "outputs" / f"{kind}.json"
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None

    # ── convenience for the API / voice ─────────────────────────────────────
    def info(self) -> dict:
        outs = sorted(x.name for x in (self.dir / "outputs").glob("*") if x.is_file())
        return {**self.meta, "dir": str(self.dir), "chunks": len(self.chunks()) if self.meta["sources"] else 0, "outputs": outs}


# ═══════════════════════════════════════════════════════════════════════════
#  helpers
# ═══════════════════════════════════════════════════════════════════════════
def _paginate(text: str, chars: int = 3000) -> list[dict]:
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    pages, cur = [], ""
    for p in paras:
        if len(cur) + len(p) > chars and cur:
            pages.append({"page": len(pages) + 1, "text": cur}); cur = ""
        cur += ("\n\n" if cur else "") + p
    if cur:
        pages.append({"page": len(pages) + 1, "text": cur})
    return pages or [{"page": 1, "text": text}]


def _split_long(sent: str, max_chars: int) -> list[str]:
    """A "sentence" longer than a chunk (captions and speech-to-text often have no ।, . or ?) is cut on word
    boundaries; before 2026-11-25 such a text stayed one chunk — a whole 68,000-character video was one passage."""
    if len(sent) <= max_chars:
        return [sent]
    words, out, cur = sent.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > max_chars and cur:
            out.append(cur)
            cur = ""
        cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out


def _chunk_page(text: str, max_chars: int = CHUNK_CHARS) -> list[str]:
    sents = [p for s in _SENT.split(text) if s.strip() for p in _split_long(s.strip(), max_chars)]
    out, cur = [], ""
    for s in sents:
        if len(cur) + len(s) + 1 > max_chars and cur:
            out.append(cur); cur = ""
        cur = (cur + " " + s).strip()
    if cur:
        out.append(cur)
    return [c for c in out if len(c) > 30]


def _brain_ask(prompt: str, brain: str = "auto", max_tokens: int = 900) -> str | None:
    """brain: auto (agy subscription → local Qwythos fallback) | qwythos (local only) | hermes (agent CLI)"""
    if brain == "hermes":
        try:
            out = subprocess.run(["hermes", "chat", "-q", prompt, "--max-turns", "2"], capture_output=True, text=True, timeout=600)
            return (out.stdout or "").strip() or None
        except Exception:
            return None
    from virasat_brain import ask
    return ask(prompt, max_tokens=max_tokens, local_only=(brain == "qwythos"))


def _brain_ask_json(prompt: str, brain: str = "auto", max_tokens: int = 2000):
    if brain == "hermes":
        txt = _brain_ask(prompt + "\nReturn ONLY JSON.", brain="hermes")
        if not txt:
            return None
        txt = re.sub(r"```(?:json)?", "", txt)
        m = re.search(r"\{.*\}", txt, re.S)
        try:
            return json.loads(m.group(0) if m else txt)
        except Exception:
            return None
    from virasat_brain import ask_json
    return ask_json(prompt, max_tokens=max_tokens, timeout=600, local_only=(brain == "qwythos"))


def _offline_count(kind: str, opts: dict) -> int:
    base = {"flashcards": 12, "quiz": 8}.get(kind, 10)
    return max(3, round(base * _np.COUNTS.get(opts.get("count"), 1.0)))


def _studio_markdown(kind: str, label: str, d: dict, nb: "Notebook", brain: str) -> str:
    g = d.get("_grounding")
    warn = " ⚠️ LOW GROUNDING — treat as unreliable" if isinstance(g, (int, float)) and g < 0.6 else ""
    when = datetime.now().strftime('%Y-%m-%d %H:%M')
    n_src = len(nb.enabled_sources())
    if d.get("_mode") == "offline":
        head = (f"# {label} — {nb.name}\n\n> No AI: built only from the sources' own sentences on {when} "
                f"({n_src} source(s); reason: {d.get('_offline_reason', 'chosen')}). Citations are [Sx p.N].\n\n")
    else:
        gtxt = f"Grounding score {g}{warn}." if g is not None else "Grounding not measured (different language)."
        head = (f"# {label} — {nb.name}\n\n> Draft by {brain} on {when} from {n_src} source(s). Citations are [Sx p.N]. "
                f"{gtxt} Check against the source before relying on it.\n\n")
    cov = d.get("_coverage") or {}
    if cov.get("label_pa"):
        head = head.rstrip("\n") + f"\n> {cov['label_pa']} · {cov['label_en']}\n\n"
    L = []
    if kind == "summary":
        L.append(d.get("summary", "")); L.append("")
        L += [f"- {p}" for p in d.get("key_points", [])]
    elif kind == "faq":
        for it in d.get("items", []):
            L += [f"**ਸ: {it.get('q','')}**", f"ਜ: {it.get('a','')} {it.get('ref','')}", ""]
    elif kind == "timeline":
        L += [f"- **{e.get('when','')}** — {e.get('what','')} {e.get('ref','')}" for e in d.get("events", [])]
    elif kind == "briefing":
        L += [f"## ਵਿਸ਼ਾ\n{d.get('topic','')}", f"\n## ਪਿਛੋਕੜ\n{d.get('background','')}", "\n## ਮੁੱਖ ਤੱਥ"]
        L += [f"- {f}" for f in d.get("key_facts", [])]
        L += [f"\n## ਮਹੱਤਵ\n{d.get('significance','')}", "\n## ਖੁੱਲ੍ਹੇ ਸਵਾਲ"] + [f"- {q}" for q in d.get("open_questions", [])]
    elif kind == "study_guide":
        L += ["## ਮੁੱਖ ਵਿਸ਼ੇ"] + [f"- {t}" for t in d.get("themes", [])]
        L += ["\n## ਨਾਮ / ਥਾਵਾਂ"] + [f"- **{x.get('name','')}** — {x.get('note','')}" for x in d.get("people_places", [])]
        L += ["\n## ਅਭਿਆਸ ਸਵਾਲ"] + [f"{i+1}. {q}" for i, q in enumerate(d.get("practice_questions", []))]
        L += ["\n## ਸ਼ਬਦਾਵਲੀ"] + [f"- **{g.get('term','')}**: {g.get('meaning','')}" for g in d.get("glossary", [])]
    elif kind == "mind_map":
        L.append("```mermaid\nmindmap\n  root((" + str(d.get("center", nb.name)).replace("(", "").replace(")", "") + "))")
        for b in d.get("branches", []):
            L.append(f"    {str(b.get('name','')).replace('(', '').replace(')', '')}")
            L += [f"      {str(x).replace('(', '').replace(')', '')}" for x in b.get("leaves", [])]
        L.append("```")
    elif kind == "flashcards":
        for i, c in enumerate(d.get("cards", []), 1):
            L += [f"### {i}. {c.get('front','')}", f"{c.get('back','')} {c.get('ref','')}", ""]
    elif kind == "quiz":
        for i, q in enumerate(d.get("questions", []), 1):
            L.append(f"**{i}. {q.get('q','')}**")
            for j, o in enumerate(q.get("options", [])):
                L.append(f"- {'ABCD'[j] if j < 4 else j}. {o}")
            L += [f"<details><summary>ਜਵਾਬ</summary>{'ABCD'[q.get('answer',0)] if isinstance(q.get('answer'),int) and q.get('answer',0)<4 else q.get('answer')} — {q.get('why','')} {q.get('ref','')}</details>", ""]
    else:
        L += _np.markdown(kind, d)
    return head + "\n".join(L) + "\n"


Notebook.STUDIO.update(_np.EXTRA_STUDIO)


# ═══════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "list":
        if len(a) > 1:
            print(json.dumps(Notebook(a[1]).info(), ensure_ascii=False, indent=1))
        else:
            for nb in Notebook.list_all():
                print(f"{nb['name']:30s} sources={nb['sources']} outputs={nb['outputs']}")
    elif a[0] == "create":
        nb = Notebook(a[1], create=True); print("created", nb.dir)
    elif a[0] == "add":
        nb = Notebook(a[1]); e = nb.add_source(a[2], progress=lambda d, t, s: print(f"  {s} ({d}/{t})", flush=True))
        print(json.dumps(e, ensure_ascii=False, indent=1))
    elif a[0] == "ask":
        nb = Notebook(a[1]); r = nb.ask(" ".join(x for x in a[2:] if not x.startswith("--")), brain=next((x.split("=",1)[1] for x in a if x.startswith("--brain=")), "auto"))
        print(r["answer"]); print("citations:", [c["ref"] for c in r["citations"]])
    elif a[0] == "studio":
        opts = dict(x[2:].split("=", 1) for x in a[3:] if x.startswith("--") and "=" in x)
        brain = opts.pop("brain", "auto")
        nb = Notebook(a[1]); r = nb.studio(a[2], brain=brain, **opts); print(r["file"])
        print(open(r["file"], encoding="utf-8").read()[:1500])
    else:
        print(__doc__)
