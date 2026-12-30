# -*- coding: utf-8 -*-
"""
pdf_audiobook.py — PDF → ਆਡੀਓਬੁੱਕ ਪੂਰੀ Automation
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PDF ਪਾਓ → ਪੂਰੀ audiobook ਆਪੇ ਬਣੇ:
  1. PDF ਤੋਂ text ਕੱਢੋ (ਗੁਰਮੁਖੀ + English)
  2. Chapters ਵਿੱਚ ਆਪੇ ਵੰਡੋ
  3. Text ਸਾਫ਼ ਕਰੋ (page numbers, headers ਹਟਾਓ)
  4. TTS ਨਾਲ ਬੋਲੋ (ਪੰਜਾਬੀ pa-IN / English)
  5. Chapter-wise MP3 + ਪੂਰੀ audiobook

TTS Engines (ਤਰਜੀਹ ਅਨੁਸਾਰ):
  1. edge-tts   → Microsoft neural pa-IN voices (ਮੁਫ਼ਤ, ਵਧੀਆ)
                  pip install edge-tts
  2. gTTS       → Google TTS pa (ਮੁਫ਼ਤ, internet ਚਾਹੀਦਾ)
                  pip install gTTS
  3. pyttsx3    → Offline (ਪੰਜਾਬੀ ਸੀਮਿਤ)
                  pip install pyttsx3

PDF Engines:
  pip install pypdf pdfplumber
"""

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

import os, re, time, json, asyncio, subprocess
import numpy as np

# ── PDF readers ──────────────────────────────────────────────
PDF_ENGINE = None
try:
    import pdfplumber
    PDF_ENGINE = "pdfplumber"
except ImportError:
    try:
        from pypdf import PdfReader
        PDF_ENGINE = "pypdf"
    except ImportError:
        pass

# ── TTS engines ──────────────────────────────────────────────
TTS_ENGINES = []
try:
    import edge_tts
    TTS_ENGINES.append("edge")
except ImportError:
    pass
try:
    from gtts import gTTS
    TTS_ENGINES.append("gtts")
except ImportError:
    pass
try:
    import pyttsx3
    TTS_ENGINES.append("pyttsx3")
except ImportError:
    pass

# Microsoft Edge neural Punjabi voices (ਮੁਫ਼ਤ)
EDGE_VOICES = {
    "pa_male":   "pa-IN-OjasNeural",      # ਪੰਜਾਬੀ ਮਰਦ
    "pa_female": "pa-IN-VaaniNeural",     # ਪੰਜਾਬੀ ਔਰਤ
    "hi_male":   "hi-IN-MadhurNeural",
    "hi_female": "hi-IN-SwaraNeural",
    "en_male":   "en-IN-PrabhatNeural",
    "en_female": "en-IN-NeerjaNeural",
}


class PDFAudiobook:
    """
    ਪੂਰੀ automation: PDF → Audiobook

    Usage:
        ab = PDFAudiobook()
        result = ab.convert(
            "book.pdf",
            voice="pa_female",
            output_dir="my_audiobook",
            progress_cb=print
        )
    """

    def __init__(self, output_base="audiobooks"):
        self.output_base = output_base
        os.makedirs(output_base, exist_ok=True)
        print(f"[Audiobook] PDF engine: {PDF_ENGINE or 'MISSING — pip install pdfplumber'}")
        print(f"[Audiobook] TTS engines: {TTS_ENGINES or 'MISSING — pip install edge-tts'}")

    # ── STEP 1: PDF → TEXT ───────────────────────────────────
    def extract_text(self, pdf_path, progress_cb=None):
        """PDF ਤੋਂ ਸਾਰਾ text ਕੱਢੋ, page-wise."""
        if not PDF_ENGINE:
            return {"error":"pip install pdfplumber pypdf"}
        pages = []
        try:
            if PDF_ENGINE == "pdfplumber":
                import pdfplumber
                with pdfplumber.open(pdf_path) as pdf:
                    total = len(pdf.pages)
                    for i, page in enumerate(pdf.pages):
                        txt = page.extract_text() or ""
                        pages.append(txt)
                        if progress_cb and i % 5 == 0:
                            progress_cb(int(i/total*30),
                                        f"ਪੰਨਾ {i+1}/{total}")
            else:
                from pypdf import PdfReader
                reader = PdfReader(pdf_path)
                total = len(reader.pages)
                for i, page in enumerate(reader.pages):
                    pages.append(page.extract_text() or "")
                    if progress_cb and i % 5 == 0:
                        progress_cb(int(i/total*30), f"ਪੰਨਾ {i+1}/{total}")
        except Exception as e:
            return {"error": f"PDF read failed: {e}"}
        # 2026-09-03: scanned PDFs (all of Gurpreet's Punjabi books) have NO text layer →
        # use the Gurmukhi OCR tool (tesseract pan) page by page instead of failing.
        if sum(len(p or "") for p in pages) < 40 * max(1, len(pages)):
            try:
                import sys as _sys
                _sys.path.insert(0, os.path.expanduser("~/agentic_os"))
                from tools.punjabi_ocr import ocr_pdf
                r = ocr_pdf(pdf_path, progress_cb=(lambda d, t, pg: progress_cb(int(d / t * 30), f"OCR ਪੰਨਾ {pg}/{t}")) if progress_cb else None)
                pages = [pg["text"] for pg in r["pages"]]
            except Exception as e:
                return {"error": f"scanned PDF and OCR failed: {e}"}
        return {"pages": pages, "total_pages": len(pages)}

    # ── STEP 2: CLEAN TEXT ───────────────────────────────────
    def clean_text(self, text):
        """Headers, footers, page numbers, ਵਾਧੂ spaces ਹਟਾਓ।"""
        lines = text.split("\n")
        cleaned = []
        for line in lines:
            l = line.strip()
            if not l: continue
            # Page numbers (ਸਿਰਫ਼ ਅੰਕ)
            if re.fullmatch(r"[\d੦-੯]+", l): continue
            # ਬਹੁਤ ਛੋਟੀਆਂ ਲਾਈਨਾਂ ਜੋ header ਹੋ ਸਕਦੀਆਂ (repeat ਹੋਣ ਵਾਲੀਆਂ)
            if len(l) < 3: continue
            cleaned.append(l)
        text = " ".join(cleaned)
        # Fix hyphenation across lines
        text = re.sub(r"-\s+", "", text)
        # Multiple spaces
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    # ── STEP 3: SPLIT CHAPTERS ───────────────────────────────
    def split_chapters(self, pages):
        """
        Chapters ਲੱਭੋ: 'ਅਧਿਆਇ', 'Chapter', 'ਭਾਗ', ਅੰਕ ਵਾਲੇ headings.
        ਨਹੀਂ ਮਿਲੇ ਤਾਂ ਹਰ ~10 ਪੰਨੇ = ਇੱਕ ਹਿੱਸਾ।
        """
        chapter_patterns = [
            r"ਅਧਿਆਇ\s*[\d੦-੯]+", r"ਭਾਗ\s*[\d੦-੯]+",
            r"ਕਾਂਡ\s*[\d੦-੯]+",  r"ਪਾਠ\s*[\d੦-੯]+",
            r"Chapter\s*\d+",     r"CHAPTER\s*\d+",
            r"Part\s*\d+",        r"Section\s*\d+",
        ]
        pattern = re.compile("|".join(chapter_patterns))

        chapters = []
        current  = {"title":"ਸ਼ੁਰੂਆਤ", "text":""}
        for page in pages:
            m = pattern.search(page or "")
            if m:
                if current["text"].strip():
                    chapters.append(current)
                current = {"title": m.group(0), "text": page}
            else:
                current["text"] += "\n" + (page or "")
        if current["text"].strip():
            chapters.append(current)

        # ਜੇ ਕੋਈ chapters ਨਹੀਂ ਮਿਲੇ → ਹਰ 10 ਪੰਨੇ ਇੱਕ ਹਿੱਸਾ
        if len(chapters) <= 1 and len(pages) > 10:
            chapters = []
            for i in range(0, len(pages), 10):
                chunk = "\n".join(p or "" for p in pages[i:i+10])
                chapters.append({
                    "title": f"ਹਿੱਸਾ {i//10 + 1}",
                    "text":  chunk})
        return chapters

    # ── STEP 4: TTS ──────────────────────────────────────────
    def text_to_speech(self, text, output_path,
                       voice="pa_female", progress_cb=None):
        """
        Text → MP3. Engine ਆਪੇ ਚੁਣੇ (edge → gtts → pyttsx3).
        ਲੰਬੇ text ਨੂੰ chunks ਵਿੱਚ ਵੰਡ ਕੇ ਬੋਲੇ।
        """
        text = text.strip()
        if not text: return None

        # 2026-09-03: Microsoft edge-tts returns NO audio for pa-IN voices any more, so the
        # Virasat pipeline Narrator (Google gTTS → offline Meta MMS fallback) is used first.
        try:
            return self._tts_pipeline(text, output_path, progress_cb)
        except Exception as e:
            print(f"[TTS] pipeline narrator failed ({e}) — trying legacy engines")
        if "edge" in TTS_ENGINES:
            return self._tts_edge(text, output_path, voice, progress_cb)
        elif "gtts" in TTS_ENGINES:
            return self._tts_gtts(text, output_path, voice, progress_cb)
        elif "pyttsx3" in TTS_ENGINES:
            return self._tts_pyttsx3(text, output_path, progress_cb)
        else:
            return {"error":"pip install edge-tts  (ਜਾਂ gTTS)"}

    def _tts_pipeline(self, text, output_path, progress_cb, engine="gtts"):
        """Chunked narration via virasat_book_pipeline.Narrator → one MP3."""
        import sys as _sys
        _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from virasat_book_pipeline import Narrator, chunk_text, _concat, _silence
        from pathlib import Path
        nar = Narrator(engine)
        out = Path(output_path)
        tmp = out.parent / (out.stem + "_chunks"); tmp.mkdir(parents=True, exist_ok=True)
        chunks = chunk_text(text, Narrator.MAX_CHARS[engine])
        wavs = []
        for i, c in enumerate(chunks, 1):
            w = tmp / f"{i:03d}.wav"
            if not w.exists():
                nar.synth(c, w)
            wavs.append(w)
            if progress_cb:
                progress_cb(50 + int(i / len(chunks) * 40), f"ਬੋਲ ਰਿਹਾ {i}/{len(chunks)}")
        gap = tmp / "_gap.wav"; _silence(gap, 0.55)
        _concat(wavs, out, gap)
        return str(out)

    def _tts_edge(self, text, output_path, voice, progress_cb):
        """Microsoft Edge neural TTS — ਸਭ ਤੋਂ ਵਧੀਆ ਮੁਫ਼ਤ ਪੰਜਾਬੀ।"""
        voice_id = EDGE_VOICES.get(voice, EDGE_VOICES["pa_female"])
        try:
            async def _speak():
                communicate = edge_tts.Communicate(text, voice_id)
                await communicate.save(output_path)
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # ਨਵਾਂ loop thread ਵਿੱਚ
                    import threading
                    result = [None]
                    def _run():
                        new_loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(new_loop)
                        new_loop.run_until_complete(_speak())
                        new_loop.close()
                    th = threading.Thread(target=_run)
                    th.start(); th.join()
                else:
                    loop.run_until_complete(_speak())
            except RuntimeError:
                asyncio.run(_speak())
            return output_path
        except Exception as e:
            print(f"[TTS] edge error: {e}")
            if "gtts" in TTS_ENGINES:
                return self._tts_gtts(text, output_path, voice, progress_cb)
            return {"error": str(e)}

    def _tts_gtts(self, text, output_path, voice, progress_cb):
        """Google TTS fallback."""
        lang = "pa" if voice.startswith("pa") else \
               "hi" if voice.startswith("hi") else "en"
        try:
            # gTTS limit ~5000 chars — chunks ਵਿੱਚ ਵੰਡੋ
            chunks = [text[i:i+4500]
                      for i in range(0, len(text), 4500)]
            if len(chunks) == 1:
                gTTS(text=text, lang=lang).save(output_path)
            else:
                part_files = []
                for i, ch in enumerate(chunks):
                    pf = output_path.replace(".mp3", f"_p{i}.mp3")
                    gTTS(text=ch, lang=lang).save(pf)
                    part_files.append(pf)
                    if progress_cb:
                        progress_cb(50 + int(i/len(chunks)*40),
                                    f"ਬੋਲ ਰਿਹਾ {i+1}/{len(chunks)}")
                self._merge_mp3(part_files, output_path)
                for pf in part_files:
                    try: os.remove(pf)
                    except: pass
            return output_path
        except Exception as e:
            return {"error": str(e)}

    def _tts_pyttsx3(self, text, output_path, progress_cb):
        """Offline fallback (ਪੰਜਾਬੀ ਸੀਮਿਤ)."""
        try:
            engine = pyttsx3.init()
            engine.save_to_file(text, output_path)
            engine.runAndWait()
            return output_path
        except Exception as e:
            return {"error": str(e)}

    def _merge_mp3(self, files, output_path):
        """ਕਈ MP3 ਜੋੜੋ।"""
        try:
            from pydub import AudioSegment
            combined = AudioSegment.empty()
            for f in files:
                combined += AudioSegment.from_mp3(f)
            combined.export(output_path, format="mp3")
        except ImportError:
            # Binary concat (MP3 ਲਈ ਆਮ ਤੌਰ ਤੇ ਕੰਮ ਕਰਦਾ)
            with open(output_path, "wb") as out:
                for f in files:
                    with open(f, "rb") as part:
                        out.write(part.read())

    # ── FULL PIPELINE ────────────────────────────────────────
    def convert(self, pdf_path, voice="pa_female",
                book_title=None, progress_cb=None):
        """
        ਪੂਰੀ automation: PDF → chapter-wise audiobook.
        Returns: {book_dir, chapters:[{title, mp3, duration}], full_mp3}
        """
        if book_title is None:
            book_title = os.path.splitext(
                os.path.basename(pdf_path))[0]
        book_dir = os.path.join(self.output_base,
                                re.sub(r'[^\w\u0A00-\u0A7F-]','_',book_title))
        os.makedirs(book_dir, exist_ok=True)

        # Step 1: Extract
        if progress_cb: progress_cb(2, "📖 PDF ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ...")
        result = self.extract_text(pdf_path, progress_cb)
        if "error" in result: return result
        pages = result["pages"]

        # Step 2+3: Clean + chapters
        if progress_cb: progress_cb(32, "📑 Chapters ਵੰਡ ਰਿਹਾ ਹਾਂ...")
        chapters = self.split_chapters(pages)
        for ch in chapters:
            ch["text"] = self.clean_text(ch["text"])
        chapters = [c for c in chapters if len(c["text"]) > 50]

        if not chapters:
            return {"error":"PDF ਵਿੱਚੋਂ text ਨਹੀਂ ਮਿਲਿਆ (scanned PDF ਲਈ OCR ਚਾਹੀਦਾ)"}

        # Step 4: TTS ਹਰ chapter
        chapter_results = []
        n = len(chapters)
        for i, ch in enumerate(chapters):
            if progress_cb:
                progress_cb(35 + int(i/n*60),
                    f"🎙 ({i+1}/{n}) {ch['title'][:30]}...")
            safe_title = re.sub(r'[^\w\u0A00-\u0A7F]', '_', ch['title'])[:30]
            mp3 = os.path.join(book_dir, f"{i+1:02d}_{safe_title}.mp3")
            out = self.text_to_speech(ch["text"], mp3, voice)
            if isinstance(out, dict) and "error" in out:
                chapter_results.append(
                    {"title":ch["title"],"error":out["error"]})
            else:
                chapter_results.append(
                    {"title":ch["title"],"mp3":mp3,
                     "chars":len(ch["text"])})

        # Metadata save
        meta = {
            "title":     book_title,
            "source":    pdf_path,
            "voice":     voice,
            "chapters":  chapter_results,
            "created":   time.strftime("%Y-%m-%d %H:%M"),
            "total_chapters": len(chapter_results),
        }
        with open(os.path.join(book_dir,"book.json"),"w",
                  encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

        if progress_cb: progress_cb(100,
            f"✅ '{book_title}' — {len(chapter_results)} chapters ਤਿਆਰ!")
        return {"book_dir":book_dir, "chapters":chapter_results,
                "meta":meta}

    def list_books(self):
        books = []
        if os.path.isdir(self.output_base):
            for name in os.listdir(self.output_base):
                p = os.path.join(self.output_base, name, "book.json")
                if os.path.exists(p):
                    with open(p, encoding="utf-8") as f:
                        books.append(json.load(f))
        return books


if __name__ == "__main__":
    print("PDF AUDIOBOOK — Test")
    ab = PDFAudiobook()
    print(f"Books: {len(ab.list_books())}")
    print("\nUsage:")
    print('  ab.convert("kitab.pdf", voice="pa_female")')
    print("\nInstall: pip install pdfplumber edge-tts pydub")
