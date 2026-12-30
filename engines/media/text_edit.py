# -*- coding: utf-8 -*-
"""
text_edit.py — ✂️ Edit by text: cut audio or video by deleting words from its transcript (2026-10-28)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
For katha, interviews, podcasts, video talks: the recording is written out word by word with
times. Strike words out → those parts are removed from the audio/video. Like editing a document.

  🧹 fillers      "ਅ…", "ਉਂ…", "um", "uh" marked in one click (you still see and can undo each)
  🔁 repeats      "ਮੈਂ ਮੈਂ ਮੈਂ ਕਹਿ…" stutters marked
  ⏸ long pauses   pauses longer than N seconds shortened (not removed — speech keeps breathing)
  ▶ preview       listen with the cuts skipped before making a file
  ♻️ retakes      a sentence said again → the earlier take is marked, the last one kept
  ✏️ correct      fix a word the machine heard wrong — text only, the audio is not touched;
                  "fix everywhere" for a name it always mishears
  💾 result       a new file (the original is never changed): audio keeps its format with a
                  12 ms crossfade on every cut (no clicks); video is cut with a soft audio fade.
                  New subtitles (.srt + .vtt) that follow the edit, and the edited transcript (.txt).
  🎬 pro editors  the cut list on the ORIGINAL file as OpenTimelineIO (.otio — DaVinci Resolve,
                  Kdenlive) and CMX3600 EDL (.edl — Premiere, Resolve, Avid), so every cut can still
                  be trimmed there. Ideas for ✏️ and 🎬 came from reading Audapolis (open source).

Cuts happen in the middle of the pause before and after a removed word, so the rhythm of speech
stays natural. The edit list is saved (.json) so you can come back to it.

CLI:  python3 engines/media/text_edit.py talk.mp4 [pa|hi|en|auto]   (marks fillers + long pauses, renders)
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
import re
import subprocess
import sys
import time
from pathlib import Path

import media_lab as ml
import lyrics_sync as ls

OUT_DIR = amrit_paths.ROOT / "media_library" / "song_tools"
DOCS = amrit_paths.ROOT / "media_library" / "_cache" / "text_edits"
AUDIO_KEEP = {".wav", ".mp3", ".m4a", ".flac"}
SR = 44100

# ਭਰਤੀ ਦੀਆਂ ਆਵਾਜ਼ਾਂ — ਸਿਰਫ਼ ਪੱਕੀਆਂ (ਅਸਲ ਸ਼ਬਦ ਜਿਵੇਂ "ਹਾਂ", "ਆ" ਨਹੀਂ). ਹਰ ਨਿਸ਼ਾਨ ਵੇਖ ਕੇ ਮੋੜਿਆ ਜਾ ਸਕਦਾ ਹੈ.
FILLERS = {
    "pa": {"ਅ", "ਅਅ", "ਅੱ", "ਅੰ", "ਉਂ", "ਊਂ", "ਉੰ", "ਹਮ", "ਹੰ", "ਹੂੰ", "ਮਮ", "ਐਂ", "ਏਂ", "ਅਮ", "ਉਮ"},
    "hi": {"अ", "अं", "उम", "उम्म", "हम्म", "हं", "हूं", "ऍ", "एं", "अम"},
    "en": {"um", "umm", "uh", "uhh", "uhm", "erm", "er", "ah", "ahh", "hmm", "hm", "mm", "mhm", "eh"},
}


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਲਿਖਤ (ਸ਼ਬਦ + ਸਮਾਂ)
# ═════════════════════════════════════════════════════════════════════════════
def doc_path(src):
    return DOCS / f"{ls._file_key(src, 'edit')}.json"


def transcribe(src, lang="pa", engine="auto", model="small", progress=None):
    """Recording → edit document {"source", "duration", "words": [{i, start, end, word, del}], …}.
    If you edited this file before, that edit list comes back."""
    src = str(src)
    old = load_doc(src)
    if old and old.get("lang") == lang and old.get("engine_asked", engine) == engine:
        _say(progress, 100, "✅ ਪਿਛਲਾ ਸੰਪਾਦਨ ਖੋਲ੍ਹਿਆ")
        return old
    info = ml.probe(src)
    r = ls.word_times(src, lang=lang, engine=engine, model=model, vad=True, progress=progress)
    raw = [w for w in sorted(r.get("words") or [], key=lambda w: w["start"]) if str(w.get("word", "")).strip()]
    words = [{"i": i, "start": float(w["start"]), "end": float(w["end"]), "word": w["word"].strip(), "del": False}
             for i, w in enumerate(raw)]
    for a, b in zip(words[:-1], words[1:]):                   # ਸਮੇਂ ਇੱਕ-ਦੂਜੇ ਉੱਤੇ ਨਾ ਚੜ੍ਹਨ
        if a["end"] > b["start"]:
            a["end"] = max(a["start"] + 0.02, b["start"])
    doc = {"source": src, "duration": info["duration"], "has_video": info["has_video"], "lang": lang,
           "engine_asked": engine,
           "engine": r.get("engine", ""), "estimated": bool(r.get("estimated")), "words": words,
           "pause_max": None, "pause_keep": 0.35, "created": time.strftime("%Y-%m-%d %H:%M")}
    save_doc(doc)
    return doc


def save_doc(doc):
    try:
        DOCS.mkdir(parents=True, exist_ok=True)
        doc_path(doc["source"]).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def load_doc(src):
    try:
        f = doc_path(src)
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def forget_doc(src):
    """Start over (the recording will be listened to again only if its word cache is also gone)."""
    try:
        f = doc_path(src)
        if f.exists():
            f.rename(f.with_suffix(f".old-{time.strftime('%Y%m%d-%H%M%S')}.json"))
    except Exception:
        pass


# ═════════════════════════════════════════════════════════════════════════════
#  2. ਨਿਸ਼ਾਨ ਲਾਉਣੇ
# ═════════════════════════════════════════════════════════════════════════════
def _plain(w):
    return re.sub(r"[^\w਀-੿ऀ-ॿ]+", "", w.lower())


def is_filler(word, lang="pa"):
    w = _plain(word)
    if not w:
        return False
    pool = FILLERS.get(lang, set()) | FILLERS["en"]
    if lang == "pa":
        pool |= FILLERS["hi"]
    if w in pool:
        return True
    return bool(re.fullmatch(r"(u+h+m*|u+m+|e+r+m*|a+h+|h+m+|m{2,})", w))      # ummm, uhhh, hmmm


def mark_fillers(doc, on=True):
    n = 0
    for w in doc["words"]:
        if is_filler(w["word"], doc.get("lang", "pa")):
            w["del"] = bool(on)
            w["filler"] = True
            n += 1
    return n


def mark_repeats(doc, window=1.5):
    """'ਮੈਂ ਮੈਂ ਮੈਂ' → keep the last one. Two-word repeats ('ਮੈਂ ਕਹਿ ਮੈਂ ਕਹਿ') too."""
    W = doc["words"]
    n = 0
    for size in (1, 2):
        i = 0
        while i + 2 * size <= len(W):
            a = [_plain(w["word"]) for w in W[i:i + size]]
            b = [_plain(w["word"]) for w in W[i + size:i + 2 * size]]
            if a == b and all(a) and W[i + size]["start"] - W[i + size - 1]["end"] < window:
                for w in W[i:i + size]:
                    if not w["del"]:
                        w["del"] = True
                        w["repeat"] = True
                        n += 1
                i += size
            else:
                i += 1
    return n


def phrases(doc, gap=0.6):
    """Word indexes grouped into spoken phrases (split at pauses ≥ gap seconds)."""
    W = doc["words"]
    out, cur = [], []
    for i, w in enumerate(W):
        if cur and w["start"] - W[cur[-1]]["end"] >= gap:
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    return out


def mark_retakes(doc, gap=0.6, window=12.0, min_words=2, similar=0.75):
    """
    ♻️ Said again: when a phrase is repeated or restarted soon after ("ਅੱਜ ਅਸੀਂ… ਅੱਜ ਅਸੀਂ ਗੱਲ ਕਰਾਂਗੇ…"),
    the earlier take is marked and the last (usually complete) take kept — like Descript's retake removal.
    """
    from difflib import SequenceMatcher
    W = doc["words"]
    P = phrases(doc, gap)
    n = 0
    for p, q in zip(P[:-1], P[1:]):
        if len(p) < min_words or W[q[0]]["start"] - W[p[-1]]["end"] > window:
            continue
        a = [_plain(W[i]["word"]) for i in p]
        b = [_plain(W[i]["word"]) for i in q]
        whole = SequenceMatcher(None, a, b).ratio()
        head = SequenceMatcher(None, a, b[:len(a)]).ratio()      # ਮੁੜ-ਸ਼ੁਰੂ: ਅਗਲਾ ਹਿੱਸਾ ਇਸੇ ਨਾਲ ਸ਼ੁਰੂ
        if whole >= similar or (head >= similar and len(b) >= len(a)):
            for i in p:
                if not W[i]["del"]:
                    W[i]["del"] = True
                    W[i]["retake"] = True
                    n += 1
    return n


def set_deleted(doc, idxs, deleted=True):
    for i in idxs:
        if 0 <= i < len(doc["words"]):
            doc["words"][i]["del"] = bool(deleted)


# ═════════════════════════════════════════════════════════════════════════════
#  2b. ✏️ ਲਿਖਤ ਠੀਕ ਕਰੋ — ਆਵਾਜ਼ ਨੂੰ ਹੱਥ ਨਹੀਂ ਲੱਗਦਾ
#      (ਵਿਚਾਰ: Audapolis ਦਾ transcript correction — ਉੱਥੇ ਪੂਰਾ ਟੁਕੜਾ ਇੱਕ ਸ਼ਬਦ ਬਣ ਜਾਂਦਾ ਹੈ;
#       ਇੱਥੇ ਹਰ ਨਵੇਂ ਸ਼ਬਦ ਨੂੰ ਆਪਣਾ ਸਮਾਂ ਮਿਲਦਾ ਹੈ ਤਾਂ ਜੋ subtitles ਤੇ ਅਗਲੇ ਕੱਟ ਸਹੀ ਰਹਿਣ)
# ═════════════════════════════════════════════════════════════════════════════
def _renumber(doc):
    for k, w in enumerate(doc["words"]):
        w["i"] = k


def correct(doc, i, j, text):
    """
    ✏️ Fix what the machine heard wrong: words i..j (inclusive) become `text`. The audio is not touched.
      • same number of words → each new word keeps the old word's exact time
      • different number     → the old time span is shared by letter count
      • empty text           → the span stays as sound with no words ("…", left out of subtitles/transcript)
    A struck-out span stays struck out. Returns (first, last) index of the new words.
    """
    W = doc["words"]
    if not W:
        raise ValueError("ਕੋਈ ਸ਼ਬਦ ਨਹੀਂ · no words")
    i, j = sorted((int(i), int(j)))
    i, j = max(0, i), min(len(W) - 1, j)
    old = W[i:j + 1]
    a, b = float(old[0]["start"]), float(old[-1]["end"])
    gone = all(w.get("del") for w in old)
    toks = str(text).split()
    before = " ".join(w["word"] for w in old if not w.get("blank"))
    if not toks:
        new = [{"start": a, "end": b, "word": "…", "del": gone, "blank": True}]
    elif len(toks) == len(old):
        new = [{"start": w["start"], "end": w["end"], "word": t, "del": gone, "fixed": True}
               for w, t in zip(old, toks)]
    else:
        weight = [max(1, len(_plain(t)) or len(t)) for t in toks]
        total, t0, new = sum(weight), a, []
        for tok, k in zip(toks, weight):
            t1 = t0 + (b - a) * k / total
            new.append({"start": round(t0, 3), "end": round(t1, 3), "word": tok, "del": gone, "fixed": True})
            t0 = t1
        new[-1]["end"] = b
    W[i:j + 1] = new
    _renumber(doc)
    doc.setdefault("corrections", []).append({"at": round(a, 3), "from": before, "to": " ".join(toks)})
    return i, i + len(new) - 1


def correct_all(doc, wrong, right):
    """Same mistake everywhere ('ਰਾਗ ਆਸਾ' heard as 'ਰਾਗ ਆਸ਼ਾ'): every match of `wrong` becomes `right`.
    Returns how many places were fixed."""
    hits = find(doc, wrong)
    for h in reversed(hits):                                    # ਪਿੱਛੋਂ ਅੱਗੇ — ਪਹਿਲੇ ਨੰਬਰ ਨਾ ਹਿੱਲਣ
        correct(doc, h[0], h[-1], right)
    return len(hits)


# ═════════════════════════════════════════════════════════════════════════════
#  2c. 🎬 ਪ੍ਰੋ ਐਡੀਟਰ ਲਈ — ਕੱਟਾਂ ਦੀ ਸੂਚੀ ਅਸਲ ਫਾਈਲ ਉੱਤੇ (Resolve / Premiere / Final Cut / Audacity)
#      (ਵਿਚਾਰ: Audapolis ਦਾ OTIO export. ਇੱਥੇ ਬਿਨਾਂ ਕਿਸੇ ਨਵੀਂ library ਦੇ: OTIO JSON + CMX3600 EDL + WebVTT)
# ═════════════════════════════════════════════════════════════════════════════
def _fps(doc, fps=None):
    if fps:
        return float(fps)
    if doc.get("has_video"):
        try:
            f = float(ml.probe(doc["source"]).get("fps") or 0)
            if 10 <= f <= 120:
                return f
        except Exception:
            pass
    return 25.0


def _frames(keep, fps):
    """Keep ranges → whole frames (no drift: every edge is rounded once, from the original time)."""
    out = []
    for a, b in keep:
        fa, fb = int(round(a * fps)), int(round(b * fps))
        if fb > fa:
            out.append((fa, fb))
    return out


def timecode(frames, fps):
    """Frame count → HH:MM:SS:FF (non-drop; 29.97 counts with 30 labels like every NLE does)."""
    base = int(round(fps))
    f = int(frames)
    h, f = divmod(f, 3600 * base)
    m, f = divmod(f, 60 * base)
    s, f = divmod(f, base)
    return f"{h:02d}:{m:02d}:{s:02d}:{f:02d}"


def export_edl(doc, out, fps=None, pause_max=None, pause_keep=0.35, title=None, record_start="01:00:00:00"):
    """CMX3600 EDL — Premiere, Resolve, Avid, Final Cut (via import) all read it. Source = the ORIGINAL file,
    so the editor can still trim every cut."""
    fps = _fps(doc, fps)
    src = Path(doc["source"])
    kp = _frames(keeps(doc, cuts(doc, pause_max=pause_max, pause_keep=pause_keep)), fps)
    base = int(round(fps))
    hh, mm, ss, ff = (int(x) for x in record_start.split(":"))
    rec = ((hh * 60 + mm) * 60 + ss) * base + ff
    track = "AA/V" if doc.get("has_video") else "AA"
    name = re.sub(r"[^\w\- ]+", "_", title or src.stem)[:60]
    lines = [f"TITLE: {name}", "FCM: NON-DROP FRAME", ""]
    for n, (fa, fb) in enumerate(kp, 1):
        ln = fb - fa
        lines.append(f"{n:03d}  AX       {track:<5} C        {timecode(fa, fps)} {timecode(fb, fps)} "
                     f"{timecode(rec, fps)} {timecode(rec + ln, fps)}")
        lines.append(f"* FROM CLIP NAME: {src.name}")
        lines.append(f"* SOURCE FILE: {src}")
        lines.append("")
        rec += ln
    Path(out).write_text("\n".join(lines), encoding="utf-8")
    return str(out)


def _rt(value, rate):
    return {"OTIO_SCHEMA": "RationalTime.1", "rate": float(rate), "value": float(value)}


def _tr(start, dur, rate):
    return {"OTIO_SCHEMA": "TimeRange.1", "start_time": _rt(start, rate), "duration": _rt(dur, rate)}


def export_otio(doc, out, fps=None, pause_max=None, pause_keep=0.35, title=None):
    """OpenTimelineIO (.otio JSON) — DaVinci Resolve (File → Import → Timeline), Premiere/Final Cut via the
    OTIO adapters, Kdenlive, Nuke Studio. One clip per kept part, all pointing at the original file."""
    fps = _fps(doc, fps)
    src = Path(doc["source"]).resolve()
    kp = _frames(keeps(doc, cuts(doc, pause_max=pause_max, pause_keep=pause_keep)), fps)
    total = int(round(float(doc["duration"]) * fps))

    def clip(k, fa, fb):
        return {"OTIO_SCHEMA": "Clip.1", "name": f"{src.stem} {k:03d}", "metadata": {},
                "source_range": _tr(fa, fb - fa, fps), "effects": [], "markers": [], "enabled": True,
                "media_reference": {"OTIO_SCHEMA": "ExternalReference.1", "name": src.name, "metadata": {},
                                    "target_url": src.as_uri(), "available_range": _tr(0, total, fps)}}

    def track(kind, nm):
        return {"OTIO_SCHEMA": "Track.1", "name": nm, "kind": kind, "metadata": {}, "source_range": None,
                "effects": [], "markers": [], "enabled": True,
                "children": [clip(k, fa, fb) for k, (fa, fb) in enumerate(kp, 1)]}

    tracks = ([track("Video", "V1")] if doc.get("has_video") else []) + [track("Audio", "A1")]
    removed = [w["word"] for w in doc["words"] if w.get("del") and not w.get("blank")]
    tl = {"OTIO_SCHEMA": "Timeline.1", "name": title or f"{src.stem} (text edit)", "global_start_time": None,
          "metadata": {"amrit_virasat": {"source": str(src), "fps": fps, "removed_words": len(removed),
                                         "made": time.strftime("%Y-%m-%d %H:%M")}},
          "tracks": {"OTIO_SCHEMA": "Stack.1", "name": "tracks", "metadata": {}, "source_range": None,
                     "effects": [], "markers": [], "enabled": True, "children": tracks}}
    Path(out).write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
    return str(out)


def _vtt_time(t):
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def export_vtt(doc, out, pause_max=None, pause_keep=0.35):
    """WebVTT subtitles for the edited file (web players, YouTube, Resolve)."""
    ew = edited_words(doc, pause_max=pause_max, pause_keep=pause_keep)
    rows = ["WEBVTT", ""]
    for n, l in enumerate(ls.lines_from_words(ew, max_chars=60, max_gap=0.9), 1):
        rows += [str(n), f"{_vtt_time(l['start'])} --> {_vtt_time(l['end'])}", l["text"], ""]
    Path(out).write_text("\n".join(rows), encoding="utf-8")
    return str(out)


def export_editors(doc, base=None, fps=None, pause_max=None, pause_keep=0.35):
    """🎬 All pro-editor files at once (no audio is rendered) → {"otio", "edl", "vtt", "folder"}."""
    if doc["words"] and all(w.get("del") for w in doc["words"]):
        raise ValueError("ਸਾਰੇ ਸ਼ਬਦ ਹਟਾਏ ਹੋਏ ਹਨ — ਕੁਝ ਰੱਖੋ · every word is removed, keep some")
    if base is None:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        base = str(OUT_DIR / f"{ls._slug(Path(doc['source']).stem)}_cutlist_{time.strftime('%Y%m%d-%H%M%S')}")
    kw = dict(pause_max=pause_max, pause_keep=pause_keep)
    return {"otio": export_otio(doc, base + ".otio", fps=fps, **kw),
            "edl": export_edl(doc, base + ".edl", fps=fps, **kw),
            "vtt": export_vtt(doc, base + ".vtt", **kw),
            "folder": str(Path(base).parent), "fps": _fps(doc, fps)}


def find(doc, text):
    """Word indexes where `text` (one or more words) occurs."""
    q = [_plain(t) for t in text.split() if _plain(t)]
    W = [_plain(w["word"]) for w in doc["words"]]
    out = []
    for i in range(len(W) - len(q) + 1):
        if q and W[i:i + len(q)] == q:
            out.append(list(range(i, i + len(q))))
    return out


# ═════════════════════════════════════════════════════════════════════════════
#  3. ਕੀ ਰੱਖਣਾ ਹੈ (ਕੱਟਾਂ ਦਾ ਹਿਸਾਬ)
# ═════════════════════════════════════════════════════════════════════════════
def cuts(doc, pause_max=None, pause_keep=0.35, edge=0.05):
    """
    → list of (a, b) to remove, merged and sorted.
    A removed word is cut from the middle of the pause before it to the middle of the pause after it.
    pause_max: pauses longer than this between kept words become pause_keep long (cut in their middle).
    """
    W = doc["words"]
    D = float(doc["duration"])
    out = []
    n = len(W)
    i = 0
    while i < n:
        if not W[i]["del"]:
            i += 1
            continue
        j = i
        while j + 1 < n and W[j + 1]["del"]:
            j += 1
        prev_end = W[i - 1]["end"] if i > 0 else None
        next_start = W[j + 1]["start"] if j + 1 < n else None
        a = (prev_end + W[i]["start"]) / 2 if prev_end is not None else max(0.0, W[i]["start"] - edge)
        b = (W[j]["end"] + next_start) / 2 if next_start is not None else min(D, W[j]["end"] + edge)
        if pause_max and prev_end is not None and next_start is not None:
            left_gap = next_start - prev_end - (b - a)                  # ਕੱਟ ਤੋਂ ਬਾਅਦ ਬਚੀ ਚੁੱਪ
            if left_gap > pause_max:
                a, b = prev_end + pause_keep / 2, next_start - pause_keep / 2
        out.append((a, b))
        i = j + 1
    if pause_max:
        kept = [w for w in W if not w["del"]]
        for p, q in zip(kept[:-1], kept[1:]):
            if q["i"] == p["i"] + 1 and q["start"] - p["end"] > pause_max:
                out.append((p["end"] + pause_keep / 2, q["start"] - pause_keep / 2))
        if kept and kept[0]["start"] > pause_max:
            out.append((0.0, kept[0]["start"] - pause_keep / 2))
        if kept and D - kept[-1]["end"] > pause_max:
            out.append((kept[-1]["end"] + pause_keep / 2, D))
    out = sorted((max(0.0, a), min(D, b)) for a, b in out if b - a > 0.01)
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1] + 0.01:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return [(round(a, 3), round(b, 3)) for a, b in merged]


def keeps(doc, cut_list=None, **kw):
    D = float(doc["duration"])
    cl = cut_list if cut_list is not None else cuts(doc, **kw)
    out, t = [], 0.0
    for a, b in cl:
        if a - t > 0.02:
            out.append((round(t, 3), round(a, 3)))
        t = max(t, b)
    if D - t > 0.02:
        out.append((round(t, 3), round(D, 3)))
    return out


def stats(doc, **kw):
    cl = cuts(doc, **kw)
    removed = sum(b - a for a, b in cl)
    return {"cuts": len(cl), "removed_s": round(removed, 2), "words_removed": sum(w["del"] for w in doc["words"]),
            "words": len(doc["words"]), "new_duration": round(float(doc["duration"]) - removed, 2),
            "duration": float(doc["duration"])}


def new_time(t, cut_list):
    """Original time → time in the edited file (None if t falls inside a cut)."""
    sh = 0.0
    for a, b in cut_list:
        if t >= b:
            sh += b - a
        elif t > a:
            return None
        else:
            break
    return t - sh


def edited_words(doc, cut_list=None, **kw):
    cl = cut_list if cut_list is not None else cuts(doc, **kw)
    out = []
    for w in doc["words"]:
        if w["del"] or w.get("blank"):
            continue
        s, e = new_time(w["start"], cl), new_time(w["end"], cl)
        if s is None or e is None:
            continue
        out.append({"start": round(s, 3), "end": round(e, 3), "word": w["word"]})
    return out


def edited_text(doc):
    lines, cur, last = [], [], None
    for w in doc["words"]:
        if w["del"] or w.get("blank"):
            continue
        if cur and last is not None and w["start"] - last > 1.2:
            lines.append(" ".join(cur))
            cur = []
        cur.append(w["word"])
        last = w["end"]
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines) + "\n"


# ═════════════════════════════════════════════════════════════════════════════
#  4. ਨਵੀਂ ਫਾਈਲ
# ═════════════════════════════════════════════════════════════════════════════
def _decode(src, sr=SR):
    import numpy as np
    r = subprocess.run([ml.FFMPEG, "-v", "error", "-i", str(src), "-vn", "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "ignore")[-300:])
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).copy()


def _encode(y, out, sr=SR):
    ext = Path(out).suffix.lower()
    codec = {".mp3": ["-c:a", "libmp3lame", "-q:a", "2"], ".m4a": ["-c:a", "aac", "-b:a", "192k"],
             ".flac": ["-c:a", "flac"]}.get(ext, ["-c:a", "pcm_s16le"])
    p = subprocess.run([ml.FFMPEG, "-y", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
                        *codec, str(out)], input=y.astype("float32").tobytes(), capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.decode("utf-8", "ignore")[-300:])
    return str(out)


def splice(y, keep, sr=SR, fade=0.012):
    """Keep parts of y (n, ch) joined with equal-power crossfades of `fade` seconds."""
    import numpy as np
    F = int(fade * sr)
    out = None
    for a, b in keep:
        piece = y[int(a * sr):int(b * sr)]
        if out is None or len(out) < F or len(piece) < F or F < 2:
            out = piece.copy() if out is None else np.concatenate([out, piece])
            continue
        t = np.linspace(0, np.pi / 2, F)[:, None]
        mix = out[-F:] * np.cos(t) + piece[:F] * np.sin(t)
        out = np.concatenate([out[:-F], mix, piece[F:]])
    return out if out is not None else y[:0]


def render(doc, out=None, pause_max=None, pause_keep=0.35, fade=0.012, progress=None):
    """
    Make the edited file + its new subtitles and transcript.
    Returns {"file", "srt", "txt", "json", "stats"}.
    """
    src = doc["source"]
    if doc["words"] and all(w["del"] for w in doc["words"]):
        raise ValueError("ਸਾਰੇ ਸ਼ਬਦ ਹਟਾਏ ਹੋਏ ਹਨ — ਕੁਝ ਰੱਖੋ · every word is removed, keep some")
    cl = cuts(doc, pause_max=pause_max, pause_keep=pause_keep)
    kp = keeps(doc, cl)
    if not kp:
        raise ValueError("ਸਭ ਕੁਝ ਹਟ ਜਾਵੇਗਾ — ਕੁਝ ਸ਼ਬਦ ਰੱਖੋ · everything would be removed")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(src).suffix.lower()
    stem = f"{ls._slug(Path(src).stem)}_textedit_{time.strftime('%Y%m%d-%H%M%S')}"
    _say(progress, 10, f"✂️ {len(cl)} ਕੱਟ ਲਗਾ ਰਿਹਾ ਹਾਂ…")
    if doc.get("has_video"):
        out = out or str(OUT_DIR / (stem + (ext if ext in ml.VIDEO_EXT else ".mp4")))
        ml.keep_segments(src, kp, out, tag="textedit", fade=fade)
    else:
        out = out or str(OUT_DIR / (stem + (ext if ext in AUDIO_KEEP else ".wav")))
        y = _decode(src)
        _say(progress, 50, "🎚 ਜੋੜਾਂ ਤੇ crossfade…")
        _encode(splice(y, kp, SR, fade), out)
    _say(progress, 85, "📝 ਨਵੇਂ subtitles ਅਤੇ ਲਿਖਤ…")
    base = str(Path(out).with_suffix(""))
    ew = edited_words(doc, cl)
    srt = ml.write_srt([{"start": l["start"], "end": l["end"], "text": l["text"]}
                        for l in ls.lines_from_words(ew, max_chars=60, max_gap=0.9)], base + ".srt")
    txt = base + ".txt"
    Path(txt).write_text(edited_text(doc), encoding="utf-8")
    st = stats(doc, pause_max=pause_max, pause_keep=pause_keep)
    js = base + ".edl.json"
    Path(js).write_text(json.dumps({"source": src, "cuts": cl, "keeps": kp, "stats": st,
                                    "removed_words": [w["word"] for w in doc["words"] if w["del"]]},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
    pro = {}
    kw = dict(pause_max=pause_max, pause_keep=pause_keep)
    for key, fn, ext in (("vtt", export_vtt, ".vtt"), ("otio", export_otio, "_cutlist.otio"),
                         ("edl", export_edl, "_cutlist.edl")):
        try:                                                    # ਪ੍ਰੋ ਐਡੀਟਰ ਲਈ ਕੱਟ-ਸੂਚੀ (ਅਸਲ ਫਾਈਲ ਉੱਤੇ)
            pro[key] = fn(doc, base + ext, **kw)
        except Exception:
            pass
    doc["pause_max"], doc["pause_keep"] = pause_max, pause_keep
    save_doc(doc)
    _say(progress, 100, f"✅ {st['removed_s']:.1f} s ਹਟੇ · ਨਵੀਂ ਲੰਬਾਈ {ml.fmt_time(st['new_duration'])}")
    return {"file": out, "srt": srt, "txt": txt, "json": js, "stats": st,
            "otio": pro.get("otio"), "edl": pro.get("edl"), "vtt": pro.get("vtt")}


# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    d = transcribe(a[0], a[1] if len(a) > 1 else "pa", progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True))
    print("fillers:", mark_fillers(d), " repeats:", mark_repeats(d))
    print(render(d, pause_max=1.0, progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True)))
