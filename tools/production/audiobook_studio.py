#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Amrit Virasat — Punjabi Audiobook Studio (REAL, 2026-09-03)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਇਮਾਨਦਾਰੀ ਨੋਟ: the previous version of this file did NOT narrate the 12
BOOK_PAGES below at all. It took 12 heritage reference clips of Dr. Surjit
Patar, ran an ffmpeg EQ over them, renamed them "page_01..12" and called the
result a "12-Page Studio Audiobook". Those files are kept next to a NOTE.

This version actually synthesises the text:
  • single-voice narration via the Virasat pipeline Narrator (gtts | mms_local)
  • per-page WAV → merged full audiobook WAV + MP3 with real durations
  • or convert a whole scanned PDF: build_audiobook_from_pdf("book.pdf")

Usage:
  python3 audiobook_studio.py                       # narrate BOOK_PAGES (gtts)
  python3 audiobook_studio.py --engine mms_local    # offline
  python3 audiobook_studio.py --pdf ~/Downloads/book.pdf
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
import json
import subprocess
import sys
import time
from pathlib import Path

VIRASAT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(VIRASAT_ROOT))
AUDIOBOOK_OUT = VIRASAT_ROOT / "audiobooks" / "tutan_wala_khuh_synth"
AUDIOBOOK_OUT.mkdir(parents=True, exist_ok=True)

# 12 short pages in the spirit of ਤੂਤਾਂ ਵਾਲਾ ਖੂਹ (illustrative text, not the copyrighted novel)
BOOK_PAGES = [
    {"page": 1, "heading": "ਕਾਂਡ ਪਹਿਲਾ: ਪਿੰਡ ਦੀ ਸਵੇਰ ਅਤੇ ਤੂਤਾਂ ਵਾਲਾ ਖੂਹ", "text": "ਪੰਜਾਬ ਦੀ ਧਰਤੀ ਉੱਤੇ ਸਵੇਰ ਦਾ ਚਾਨਣ ਫੈਲ ਰਿਹਾ ਸੀ। ਪਿੰਡ ਦੇ ਬਾਹਰਵਾਰ ਪੁਰਾਣੇ ਤੂਤਾਂ ਵਾਲੇ ਖੂਹ ਉੱਤੇ ਟੱਲੀਆਂ ਦੀ ਮਿੱਠੀ ਆਵਾਜ਼ ਗੂੰਜ ਰਹੀ ਸੀ। ਹਰ ਪਾਸੇ ਹਰਿਆਵਲ ਅਤੇ ਠੰਢੀ ਹਵਾ ਦਾ ਪਹਿਰਾ ਸੀ।"},
    {"page": 2, "heading": "ਕਾਂਡ ਦੂਜਾ: ਕਿਸਾਨਾਂ ਦੀ ਮਿਹਨਤ ਅਤੇ ਹਲ ਵਾਹੁਣਾ", "text": "ਬਲਦਾਂ ਦੀਆਂ ਜੋੜੀਆਂ ਗਲ਼ ਵਿੱਚ ਘੁੰਗਰੂ ਪਾਈ ਖੇਤਾਂ ਵੱਲ ਤੁਰ ਪਈਆਂ। ਜੱਟ ਨੇ ਹਲ਼ ਦਾ ਕੁੰਢਾ ਜ਼ਮੀਨ ਵਿੱਚ ਧਸਾਇਆ ਤੇ ਮਿੱਟੀ ਵਿੱਚੋਂ ਉੱਠਦੀ ਸੁਗੰਧ ਨੇ ਸਾਰੇ ਵਾਤਾਵਰਣ ਨੂੰ ਮਹਿਕਾ ਦਿੱਤਾ।"},
    {"page": 3, "heading": "ਕਾਂਡ ਤੀਜਾ: ਪਿੰਡ ਦੀ ਸੱਥ ਅਤੇ ਬਜ਼ੁਰਗਾਂ ਦਾ ਠਰੰਮਾ", "text": "ਵੱਡੇ ਦਰਵਾਜ਼ੇ ਅੱਗੇ ਪਿੰਡ ਦੇ ਬਜ਼ੁਰਗ ਆਪਣੀਆਂ ਡੰਗੋਰੀਆਂ ਟੇਕ ਕੇ ਬੈਠੇ ਸਨ। ਇਤਿਹਾਸ ਦੇ ਕਿੱਸੇ, ਗੁਰੂਆਂ ਦੀਆਂ ਸਾਖੀਆਂ ਅਤੇ ਪੁਰਾਣੇ ਸਮਿਆਂ ਦੀਆਂ ਸੱਚੀਆਂ ਗੱਲਾਂ ਨਵੀਂ ਪੀੜ੍ਹੀ ਨੂੰ ਸੇਧ ਦੇ ਰਹੀਆਂ ਸਨ।"},
    {"page": 4, "heading": "ਕਾਂਡ ਚੌਥਾ: ਮਮਤਾ ਅਤੇ ਘਰਾਂ ਦੀ ਸੁਹਿਰਦਤਾ", "text": "ਘਰ ਦੇ ਵਿਹੜੇ ਵਿੱਚ ਮਾਵਾਂ ਨੇ ਚਾਟੀ ਵਿੱਚ ਮਧਾਣੀ ਪਾਈ ਤੇ ਲੱਸੀ ਰਿੜਕਣ ਦੀ ਲੈਅਮਈ ਆਵਾਜ਼ ਸਾਰੇ ਘਰ ਵਿੱਚ ਗੂੰਜਣ ਲੱਗੀ। ਤਾਜ਼ੇ ਮੱਖਣ ਦੀ ਸੁਗੰਧ ਅਤੇ ਨਿੱਘ ਨੇ ਪਰਿਵਾਰ ਨੂੰ ਇੱਕ ਸੂਤਰ ਵਿੱਚ ਪਰੋਇਆ ਹੋਇਆ ਸੀ।"},
    {"page": 5, "heading": "ਕਾਂਡ ਪੰਜਵਾਂ: ਪਿੰਡ ਦੀ ਧੀ ਅਤੇ ਸਾਹਿਤਕ ਵੇਦਨਾ", "text": "ਚਰਖੇ ਦੀ ਘੂਕਰ ਨਾਲ ਮੁਟਿਆਰਾਂ ਦੇ ਦਿਲ ਦੀਆਂ ਉਮੰਗਾਂ ਬੋਲਦੀਆਂ ਸਨ। ਅੰਮ੍ਰਿਤਾ ਪ੍ਰੀਤਮ ਦੀਆਂ ਸਤਰਾਂ ਵਾਂਗ, ਹਰ ਇੱਕ ਗੀਤ ਵਿੱਚ ਪੰਜਾਬ ਦੇ ਦਰਦ ਅਤੇ ਅਪਣੱਤ ਦੀ ਗਹਿਰੀ ਛਾਪ ਦਿਖਾਈ ਦਿੰਦੀ ਸੀ।"},
    {"page": 6, "heading": "ਕਾਂਡ ਛੇਵਾਂ: ਦਰਿਆਵਾਂ ਦਾ ਵਹਾਅ ਅਤੇ ਕੁਦਰਤ ਦਾ ਸੁਨੇਹਾ", "text": "ਸਤਲੁਜ ਅਤੇ ਰਾਵੀ ਦੀਆਂ ਲਹਿਰਾਂ ਨੇ ਹਮੇਸ਼ਾ ਇਹੀ ਸਿਖਾਇਆ ਹੈ ਕਿ ਜ਼ਿੰਦਗੀ ਦਾ ਨਾਮ ਰੁਕਣਾ ਨਹੀਂ, ਸਗੋਂ ਨਿਰੰਤਰ ਵਗਦੇ ਰਹਿਣਾ ਹੈ। ਹਰ ਮੋੜ ਉੱਤੇ ਨਵੀਆਂ ਚੁਣੌਤੀਆਂ ਨੂੰ ਸਵੀਕਾਰ ਕਰਨਾ ਹੀ ਜੀਵਨ ਦਾ ਸੱਚ ਹੈ।"},
    {"page": 7, "heading": "ਕਾਂਡ ਸੱਤਵਾਂ: ਗਿਆਨ ਦਾ ਚਾਨਣ ਅਤੇ ਕਿਤਾਬਾਂ ਦੀ ਦੁਨੀਆ", "text": "ਜਦੋਂ ਕੋਈ ਲੇਖਕ ਆਪਣੀ ਕਲਮ ਉਠਾਉਂਦਾ ਹੈ ਤਾਂ ਉਹ ਸਮੇਂ ਦੀ ਹਿੱਕ ਉੱਤੇ ਅਮਿੱਟ ਪੈੜਾਂ ਛੱਡ ਜਾਂਦਾ ਹੈ। ਸ਼ਬਦ ਸਾਡੀ ਆਤਮਾ ਦੇ ਦੀਵੇ ਹਨ ਜੋ ਹਨੇਰੇ ਵਿੱਚ ਸੱਚ ਦਾ ਰਸਤਾ ਦਿਖਾਉਂਦੇ ਹਨ।"},
    {"page": 8, "heading": "ਕਾਂਡ ਅੱਠਵਾਂ: ਸਾਂਝੀਵਾਲਤਾ ਅਤੇ ਪੰਜਾਬੀ ਵਿਰਸਾ", "text": "ਪੰਜਾਬੀ ਸੱਭਿਆਚਾਰ ਦੀ ਸਭ ਤੋਂ ਵੱਡੀ ਤਾਕਤ ਸਾਂਝੀਵਾਲਤਾ ਹੈ। ਦੁੱਖ ਹੋਵੇ ਜਾਂ ਸੁੱਖ, ਸਾਰਾ ਪਿੰਡ ਇੱਕ ਪਰਿਵਾਰ ਵਾਂਗ ਇਕੱਠਾ ਹੋ ਕੇ ਹਰ ਮੁਸੀਬਤ ਦਾ ਸਾਹਮਣਾ ਕਰਦਾ ਸੀ।"},
    {"page": 9, "heading": "ਕਾਂਡ ਨੌਵਾਂ: ਸੰਘਰਸ਼ ਅਤੇ ਅਣਖ ਦਾ ਇਤਿਹਾਸ", "text": "ਸਿੱਖ ਰਾਜ ਅਤੇ ਪੰਜਾਬ ਦੇ ਇਤਿਹਾਸ ਨੇ ਦੁਨੀਆ ਨੂੰ ਸਿਖਾਇਆ ਹੈ ਕਿ ਜ਼ੁਲਮ ਅੱਗੇ ਕਦੇ ਸਿਰ ਨਹੀਂ ਝੁਕਾਉਣਾ। ਹੱਕ ਅਤੇ ਸੱਚ ਦੀ ਖ਼ਾਤਰ ਲੜਨਾ ਹੀ ਸੂਰਬੀਰਾਂ ਦਾ ਧਰਮ ਰਿਹਾ ਹੈ।"},
    {"page": 10, "heading": "ਕਾਂਡ ਦਸਵਾਂ: ਸ਼ਾਮ ਦਾ ਝੁਟਪੁਟਾ ਅਤੇ ਦੀਵੇ ਜਗਾਉਣਾ", "text": "ਸੂਰਜ ਪੱਛਮ ਵੱਲ ਢਲ ਰਿਹਾ ਸੀ ਅਤੇ ਪੰਛੀ ਆਪਣੇ ਆਲ੍ਹਣਿਆਂ ਵੱਲ ਪਰਤ ਰਹੇ ਸਨ। ਘਰਾਂ ਦੇ ਦਰਵਾਜ਼ਿਆਂ ਅੱਗੇ ਸਰ੍ਹੋਂ ਦੇ ਤੇਲ ਦੇ ਦੀਵੇ ਜਗ ਪਏ, ਜਿਸ ਨਾਲ ਚਾਰੇ ਪਾਸੇ ਸ਼ਾਂਤੀ ਦਾ ਪਾਸਾਰ ਹੋ ਗਿਆ।"},
    {"page": 11, "heading": "ਕਾਂਡ ਗਿਆਰ੍ਹਵਾਂ: ਰੂਹਾਨੀ ਸ਼ਾਂਤੀ ਅਤੇ ਸੁਪਨੇ", "text": "ਰਾਤ ਦੇ ਸ਼ਾਂਤ ਮਾਹੌਲ ਵਿੱਚ ਦਿਲ ਦੀਆਂ ਗਹਿਰਾਈਆਂ ਵਿੱਚੋਂ ਨਿਕਲੀਆਂ ਅਰਦਾਸਾਂ ਹਰ ਇੱਕ ਦੇ ਮਨ ਨੂੰ ਸਕੂਨ ਦਿੰਦੀਆਂ ਹਨ। ਸੱਚੀ ਨੀਅਤ ਅਤੇ ਪਵਿੱਤਰ ਸੋਚ ਹੀ ਮਨੁੱਖ ਨੂੰ ਉੱਚਾ ਕਰਦੀ ਹੈ।"},
    {"page": 12, "heading": "ਕਾਂਡ ਬਾਰ੍ਹਵਾਂ: ਸਮਾਪਤੀ ਅਤੇ ਸਦੀਵੀ ਸੁਨੇਹਾ", "text": "ਇਹ ਸੀ ਸਾਡੇ ਪੰਜਾਬ ਦੀ ਅਸਲ ਵਿਰਾਸਤ — ਪਿਆਰ, ਸਤਿਕਾਰ, ਮਿਹਨਤ ਅਤੇ ਆਪਸੀ ਭਾਈਚਾਰਾ। ਇਹ ਕਹਾਣੀਆਂ ਸਦਾ ਸਾਡੇ ਦਿਲਾਂ ਵਿੱਚ ਜਿਉਂਦੀਆਂ ਰਹਿਣਗੀਆਂ।"}
]


def build_complete_audiobook(engine: str = "gtts") -> str:
    from virasat_book_pipeline import Narrator, _concat, _silence, _dur
    print(f"☬ Amrit Virasat — narrating {len(BOOK_PAGES)} pages with engine={engine}")
    nar = Narrator(engine)
    gap = AUDIOBOOK_OUT / "_gap.wav"; _silence(gap, 0.8)
    wavs, meta = [], []
    for p in BOOK_PAGES:
        out = AUDIOBOOK_OUT / f"page_{p['page']:02d}.wav"
        used = nar.synth(f"{p['heading']}। {p['text']}", out)
        d = _dur(out); wavs.append(out)
        meta.append({"page": p["page"], "heading": p["heading"], "wav": str(out), "seconds": round(d, 1), "engine": used})
        print(f"   ✅ page {p['page']:2d}  {d:5.1f}s  via {used}")
    full_mp3 = AUDIOBOOK_OUT / "Tutan_Wala_Khuh_Synth_Audiobook.mp3"
    _concat(wavs, full_mp3, gap)
    total = _dur(full_mp3)
    (AUDIOBOOK_OUT / "book.json").write_text(json.dumps({
        "title": "ਤੂਤਾਂ ਵਾਲਾ ਖੂਹ (12 illustrative pages)", "engine": engine, "engine_stats": dict(nar.stats),
        "chapters": [{"title": m["heading"], "mp3": m["wav"], "seconds": m["seconds"]} for m in meta],
        "total_minutes": round(total / 60, 1), "created": time.strftime("%Y-%m-%d %H:%M"), "full_mp3": str(full_mp3),
        "honest_note": "Synthetic narration of the BOOK_PAGES text. Not a human recording."}, ensure_ascii=False, indent=1), encoding="utf-8")
    gap.unlink(missing_ok=True)
    print(f"\n🎉 {full_mp3}  ({total/60:.1f} min, engine {engine})")
    return str(full_mp3)


def build_audiobook_from_pdf(pdf: str, engine: str = "gtts") -> dict:
    from virasat_book_pipeline import build_audiobook
    return build_audiobook(pdf, engine=engine)


if __name__ == "__main__":
    a = sys.argv[1:]
    eng = a[a.index("--engine") + 1] if "--engine" in a else "gtts"
    if "--pdf" in a:
        print(json.dumps({k: v for k, v in build_audiobook_from_pdf(a[a.index("--pdf") + 1], eng).items() if k != "chapters"}, ensure_ascii=False, indent=1))
    else:
        build_complete_audiobook(eng)
