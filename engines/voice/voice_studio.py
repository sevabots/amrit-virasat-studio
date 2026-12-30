# -*- coding: utf-8 -*-
"""
voice_studio.py — 📖 ਆਵਾਜ਼ ਸਟੂਡੀਓ: ਕਿਤਾਬ ਪੈਰੇ-ਪੈਰੇ, ਹਰ ਪੈਰੇ ਦਾ ਆਪਣਾ ਸੰਪਾਦਨ (long-form narration editor)   2026-11-22
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Why. The comparison with ElevenLabs (docs/VOICE_COMPARISON.md) found that the Studio already had good Punjabi
voices (IndicF5 cloning, Google, Meta MMS, Gemini, OmniVoice), a cast director, a pronunciation lexicon and an
audio-quality judge — but a book could only be made in one go. ElevenLabs Studio's strength is the editor: fix
one paragraph, regenerate one paragraph, keep earlier takes, your own pronunciation rules, pauses, automatic
re-takes when a paragraph comes out broken, chapter export. That is this file:

  Project        title, author, narrator (engine + voice), cast (speaker → engine + voice), lexicon, chapters
  Chapter        title, blocks
  Block          one paragraph: text, speaker, locked, pause after, takes (every generation kept), current take
                 status: ✅ made · ✏️ changed since it was made · ⬜ not made · 🔒 locked
  lexicon        your rules, top to bottom, first match wins (ElevenLabs' order): word → how to say it;
                 then the Studio's own Gurmukhi lexicon (numbers, nuqta words) if switched on
  [ਰੁਕੋ 2] / [pause 1.5]   a pause inside a paragraph (max 5 s)
  make_block()   text → lexicon → pieces between pauses → the speaker's voice → joined → quality check
                 (virasat_audio_qc: empty, fading, rushing, broken) → a broken take is made again, up to 2 times
  export()       every chapter as MP3 (paragraph and chapter gaps), the whole book as MP3 and as M4B with chapter
                 marks, all at one loudness (−18 LUFS, peaks under −3 dBTP: audiobook-shop levels)

Voices are made by media_lab.text_to_audio (the audiobook Python with the narrators). A different synth function
can be passed in (tests, or your own engine).
Ideas from ElevenLabs Studio's documented features (the editor above). What the open voice programs' code showed
is in docs/VOICE_COMPARISON.md: F5-TTS's piece sizing and cross-fade already run inside IndicF5 (indicf5_bridge
calls F5's own infer_process), and XTTS's "compute a voice once, reuse it for the whole book" is the bridge's
reference cache. Kokoro's mixed voices are not here. No code was copied.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
EXT = ".amritbook"
MAX_RETAKES = 2
PAUSE_MAX = 5.0
PARA_GAP = 0.7
CHAPTER_GAP = 2.0
TARGET_LUFS = -18.0
PEAK_DBTP = -3.0
_PAUSE = re.compile(r"\[\s*(?:ਰੁਕੋ|ਰੁਕ|pause|break)\s*([0-9]+(?:\.[0-9]+)?)?\s*s?\s*\]", re.I)
_SPEAKER = re.compile(r"^\s*\[([^\]\d][^\]]{0,40})\]\s*")
_HEADING = re.compile(r"^\s*(?:#{1,3}\s+.+|(?:ਅਧਿਆਇ|ਅਧਿਆਏ|ਕਾਂਡ|ਭਾਗ|Chapter|CHAPTER)\s*[\w੦-੯]*.*)$")


def _id():
    return uuid.uuid4().hex[:8]


def _hash(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


# ═════════════════════════════════════════════════════════════════════════════
#  ਪ੍ਰੋਜੈਕਟ
# ═════════════════════════════════════════════════════════════════════════════
def new_project(title="ਨਵੀਂ ਕਿਤਾਬ", author="", engine="gtts", voice=None) -> dict:
    return {"format": "amrit-voice-studio", "version": 1, "title": title, "author": author,
            "narrator": {"engine": engine, "voice": voice}, "cast": {}, "lexicon": [], "builtin_lexicon": True,
            "chapters": []}


def block(text, speaker="") -> dict:
    return {"id": _id(), "text": text.strip(), "speaker": speaker, "locked": False, "pause_after": PARA_GAP,
            "takes": [], "current": None}


def from_text(text: str, title="ਨਵੀਂ ਕਿਤਾਬ", author="", engine="gtts", voice=None) -> dict:
    """Plain text → chapters (a heading line: '# …', 'ਅਧਿਆਇ …', 'Chapter …') → paragraphs (blank lines).
    A paragraph that starts with [Name] is spoken by that cast member."""
    p = new_project(title, author, engine, voice)
    ch = None
    para = []

    def flush():
        nonlocal para
        t = " ".join(x.strip() for x in para).strip()
        para = []
        if not t:
            return
        m = _SPEAKER.match(t)
        sp = ""
        if m and not _PAUSE.match(t):
            sp = m.group(1).strip()
            t = t[m.end():]
            p["cast"].setdefault(sp, {"engine": engine, "voice": voice})
        ch["blocks"].append(block(t, sp))

    for line in (text or "").replace("\r", "").split("\n"):
        if _HEADING.match(line) and len(line.strip()) < 80:
            if ch is not None:
                flush()
            ch = {"id": _id(), "title": line.strip().lstrip("#").strip(), "blocks": []}
            p["chapters"].append(ch)
            continue
        if ch is None:
            ch = {"id": _id(), "title": "ਸ਼ੁਰੂ" if p["chapters"] == [] else "…", "blocks": []}
            p["chapters"].append(ch)
        if not line.strip():
            flush()
        else:
            para.append(line)
    if ch is not None:
        flush()
    p["chapters"] = [c for c in p["chapters"] if c["blocks"]]
    return p


def find(project, bid):
    for ci, c in enumerate(project["chapters"]):
        for bi, b in enumerate(c["blocks"]):
            if b["id"] == bid:
                return ci, bi, b
    raise KeyError(bid)


def voice_of(project, b) -> dict:
    v = project["cast"].get(b.get("speaker") or "") if b.get("speaker") else None
    return dict(v or project["narrator"])


# ═════════════════════════════════════════════════════════════════════════════
#  ਉਚਾਰਨ ਨਿਯਮ (lexicon)
# ═════════════════════════════════════════════════════════════════════════════
_WORD_EDGE = r"(?<![\w਀-੿])"
_WORD_END = r"(?![\w਀-੿])"


def apply_lexicon(text: str, rules: list, builtin: bool = True) -> tuple:
    """Your rules top to bottom, whole words only, first match wins for each place in the text; then the Studio's
    own Gurmukhi lexicon. → (text to speak, [(word, say, count)])"""
    used = []
    taken = []                                   # spans already replaced: a later rule cannot change them
    out = text
    for r in rules or []:
        w, say = (r.get("word") or "").strip(), (r.get("say") or "").strip()
        if not w or not say:
            continue
        rx = re.compile(_WORD_EDGE + re.escape(w) + _WORD_END, 0 if r.get("case") else re.I)
        pieces, n, pos = [], 0, 0
        for m in rx.finditer(out):
            if any(a <= m.start() < b for a, b in taken):
                continue
            pieces.append(out[pos:m.start()])
            pieces.append("\x00" + str(len(used)) + "\x01")   # placeholder, replaced at the end
            pos = m.end()
            n += 1
        if n:
            pieces.append(out[pos:])
            out = "".join(pieces)
            taken = [(m.start(), m.end()) for m in re.finditer(r"\x00\d+\x01", out)]
            used.append((w, say, n))
    for i, (w, say, n) in enumerate(used):
        out = out.replace("\x00" + str(i) + "\x01", say)
    if builtin:
        try:
            import gurmukhi_phonetic_lexicon as gl
            out = gl.prepare_for_synthesis(out)
        except Exception:
            pass
    return out, used


def pieces(text: str) -> list:
    """Text with [ਰੁਕੋ 2] marks → [("say", text) | ("pause", seconds)]"""
    out, pos = [], 0
    for m in _PAUSE.finditer(text):
        t = text[pos:m.start()].strip()
        if t:
            out.append(("say", t))
        out.append(("pause", min(PAUSE_MAX, float(m.group(1) or 1.0))))
        pos = m.end()
    t = text[pos:].strip()
    if t:
        out.append(("say", t))
    return out


def status(project, b) -> str:
    if b.get("locked"):
        return "locked"
    if b.get("current") is None or not b.get("takes"):
        return "new"
    tk = b["takes"][b["current"]]
    return "made" if tk.get("key") in (block_key(project, b), _legacy_key(project, b)) else "changed"


STATUS_ICON = {"made": "✅", "changed": "✏️", "new": "⬜", "locked": "🔒"}


def block_key(project, b) -> str:
    """What decides whether a take is still right: the words as they will be SPOKEN (after your rules) and the
    voice. So a new rule marks ✏️ only the paragraphs it really changes (ElevenLabs Studio does the same:
    "clear affected audio"); before 2026-11-25 any rule change marked every paragraph."""
    spoken, _ = apply_lexicon(b["text"], project.get("lexicon"), builtin=False)
    return _hash("v2", spoken, voice_of(project, b), project.get("builtin_lexicon", True))


def _legacy_key(project, b) -> str:          # takes made before 2026-11-25 keep their ✅
    return _hash(b["text"], voice_of(project, b), project.get("lexicon"), project.get("builtin_lexicon", True))


def rule_hits(project, word: str) -> list:
    """The ids of the paragraphs a rule's word occurs in (whole words) — shown beside each rule."""
    if not (word or "").strip():
        return []
    rx = re.compile(_WORD_EDGE + re.escape(word.strip()) + _WORD_END, re.I)
    return [b["id"] for c in project["chapters"] for b in c["blocks"] if rx.search(b["text"])]


def preview_rule(project, rule: dict, folder: str, synth=None) -> str:
    """Hear one rule before making the book: the "say as" words in the narrator's voice → a short file."""
    synth = synth or default_synth
    say = (rule.get("say") or rule.get("word") or "").strip()
    if not say:
        raise ValueError("ਖ਼ਾਲੀ ਨਿਯਮ · empty rule")
    Path(folder).mkdir(parents=True, exist_ok=True)
    out = str(Path(folder) / f"preview_{_hash(say, project['narrator'])}.wav")
    r = synth(say, project["narrator"].get("engine"), project["narrator"].get("voice"), out)
    return r["path"]


# ═════════════════════════════════════════════════════════════════════════════
#  ਆਵਾਜ਼ ਬਣਾਉਣਾ
# ═════════════════════════════════════════════════════════════════════════════
def default_synth(text, engine, voice, out_path, progress=None) -> dict:
    import media_lab
    r = media_lab.text_to_audio(text, engine=engine, voice=voice, out=out_path, progress=progress)
    return {"path": r["path"], "engine": r.get("engine", engine)}


def _run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])
    return r


def _to_wav(src, dst, sr=24000):
    _run([FFMPEG, "-y", "-v", "error", "-i", src, "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", dst])


def _silence(dst, secs, sr=24000):
    _run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r={sr}:cl=mono", "-t", f"{max(0.01, secs):.3f}",
          "-c:a", "pcm_s16le", dst])


def _concat(files, dst):
    lst = Path(dst).with_suffix(".txt")
    lst.write_text("".join(f"file '{Path(f).resolve().as_posix()}'\n" for f in files), encoding="utf-8")
    _run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", dst])
    lst.unlink()


def duration(path) -> float:
    try:
        import soundfile as sf
        return float(sf.info(path).duration)
    except Exception:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True)
        return float(r.stdout.strip() or 0)


def check_take(path, chars) -> dict:
    try:
        import virasat_audio_qc as qc
        v = qc.qc(path, chars=chars)
        return {"ok": bool(v.get("ok")) or v.get("grade") in ("A", "B"), "grade": v.get("grade"), "problems": v.get("problems", [])}
    except Exception as e:
        return {"ok": True, "grade": "?", "problems": [f"qc unavailable: {type(e).__name__}"]}


def make_block(project, bid, folder, synth=None, progress=None, check=check_take) -> dict:
    """Make (or remake) one paragraph. Every take is kept; the new one becomes current."""
    synth = synth or default_synth
    ci, bi, b = find(project, bid)
    if b.get("locked"):
        raise ValueError("🔒 ਇਹ ਪੈਰਾ ਬੰਦ ਹੈ · this paragraph is locked")
    v = voice_of(project, b)
    say, used = apply_lexicon(b["text"], project.get("lexicon"), project.get("builtin_lexicon", True))
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    tries = []
    for attempt in range(MAX_RETAKES + 1):
        with tempfile.TemporaryDirectory() as td:
            parts = []
            for k, (kind, val) in enumerate(pieces(say)):
                w = os.path.join(td, f"p{k:03d}.wav")
                if kind == "pause":
                    _silence(w, val)
                else:
                    r = synth(val, v.get("engine"), v.get("voice"), os.path.join(td, f"s{k:03d}.mp3"))
                    _to_wav(r["path"], w)
                parts.append(w)
            if not parts:
                raise ValueError("ਪੈਰਾ ਖ਼ਾਲੀ ਹੈ · empty paragraph")
            n = len(b["takes"]) + 1
            out = folder / f"{b['id']}_take{n:02d}.wav"
            _concat(parts, str(out)) if len(parts) > 1 else shutil.copy(parts[0], out)
        q = check(str(out), len(say))
        tries.append(q)
        take = {"file": str(out), "made": time.strftime("%Y-%m-%d %H:%M:%S"), "engine": v.get("engine"),
                "voice": v.get("voice"), "key": block_key(project, b), "qc": q, "seconds": round(duration(out), 2),
                "said": say if say != b["text"] else None, "attempt": attempt + 1}
        b["takes"].append(take)
        b["current"] = len(b["takes"]) - 1
        if q.get("ok"):
            break
        if progress:
            progress(0, f"↻ ਪੈਰਾ ਦੁਬਾਰਾ — ਜਾਂਚ: {', '.join(q.get('problems', [])[:2])}")
    b["current"] = next((i for i in range(len(b["takes"]) - 1, -1, -1) if b["takes"][i].get("qc", {}).get("ok")
                         and b["takes"][i]["key"] == block_key(project, b)), len(b["takes"]) - 1)
    return {"block": b, "tries": len(tries), "ok": tries[-1].get("ok"), "used_rules": used}


def make_all(project, folder, synth=None, progress=None, should_stop=None, force=False) -> dict:
    """Every paragraph that is new or changed (locked and up-to-date ones are left alone)."""
    todo = [b for c in project["chapters"] for b in c["blocks"]
            if not b.get("locked") and (force or status(project, b) in ("new", "changed"))]
    done, bad = 0, []
    for i, b in enumerate(todo):
        if should_stop and should_stop():
            break
        if progress:
            progress(int(100 * i / max(1, len(todo))), f"🗣 {i + 1}/{len(todo)}: {b['text'][:40]}…")
        r = make_block(project, b["id"], folder, synth)
        done += 1
        if not r["ok"]:
            bad.append(b["id"])
    return {"made": done, "todo": len(todo), "still_bad": bad}


def restore_take(project, bid, i) -> dict:
    _, _, b = find(project, bid)
    if not (0 <= i < len(b["takes"])):
        raise IndexError(i)
    b["current"] = i
    return b


def delete_take(project, bid, i, remove_file=False) -> dict:
    _, _, b = find(project, bid)
    tk = b["takes"].pop(i)
    if remove_file:
        try:
            os.remove(tk["file"])
        except OSError:
            pass
    if b["current"] is not None:
        b["current"] = None if not b["takes"] else min(b["current"] if b["current"] < i else b["current"] - 1, len(b["takes"]) - 1)
    return b


# ═════════════════════════════════════════════════════════════════════════════
#  ਬਾਹਰ ਕੱਢਣਾ
# ═════════════════════════════════════════════════════════════════════════════
def _loudness_filter(path) -> str:
    try:
        import virasat_audio_qc as qc
        fx, _m = qc.static_gain_fx(path, target_i=TARGET_LUFS, tp=PEAK_DBTP)
        return fx
    except Exception:
        return f"loudnorm=I={TARGET_LUFS}:TP={PEAK_DBTP}:LRA=11"


def export(project, out_dir, progress=None) -> dict:
    """Every chapter as MP3, the whole book as MP3 and as M4B with chapter marks. Paragraphs without a usable
    current take are listed (nothing is silently skipped)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    missing = [b["id"] for c in project["chapters"] for b in c["blocks"] if status(project, b) in ("new",)
               or (b.get("current") is None)]
    if missing:
        raise ValueError(f"{len(missing)} ਪੈਰੇ ਹਾਲੇ ਨਹੀਂ ਬਣੇ · paragraphs not made yet")
    safe = re.sub(r"[^\w਀-੿ -]+", "_", project.get("title") or "book").strip() or "book"
    meta = ["-metadata", f"title={project.get('title', '')}", "-metadata", f"artist={project.get('author', '')}",
            "-metadata", f"album={project.get('title', '')}", "-metadata", "genre=Audiobook"]
    chapters, marks, t = [], [], 0.0
    with tempfile.TemporaryDirectory() as td:
        all_parts = []
        for ci, c in enumerate(project["chapters"]):
            if progress:
                progress(int(80 * ci / max(1, len(project["chapters"]))), f"📖 {c['title']}")
            parts = []
            for bi, b in enumerate(c["blocks"]):
                tk = b["takes"][b["current"]]
                w = os.path.join(td, f"c{ci:03d}_b{bi:04d}.wav")
                _to_wav(tk["file"], w)
                parts.append(w)
                gap = os.path.join(td, f"c{ci:03d}_b{bi:04d}_gap.wav")
                _silence(gap, float(b.get("pause_after", PARA_GAP)))
                parts.append(gap)
            cw = os.path.join(td, f"chapter{ci:03d}.wav")
            _concat(parts, cw)
            d = duration(cw)
            marks.append((t, t + d, c["title"]))
            t += d
            all_parts.append(cw)
            if ci < len(project["chapters"]) - 1:
                g = os.path.join(td, f"chapter{ci:03d}_gap.wav")
                _silence(g, CHAPTER_GAP)
                all_parts.append(g)
                t += CHAPTER_GAP
            chapters.append(cw)
        book = os.path.join(td, "book.wav")
        _concat(all_parts, book)
        fx = _loudness_filter(book)                 # one gain for the whole book: chapters stay level with each other
        files = []
        for ci, cw in enumerate(chapters):
            name = re.sub(r"[^\w਀-੿ -]+", "_", project["chapters"][ci]["title"]).strip() or f"chapter {ci + 1}"
            dst = out_dir / f"{ci + 1:02d} {name}.mp3"
            _run([FFMPEG, "-y", "-v", "error", "-i", cw, "-af", fx, "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100"] + meta
                 + ["-metadata", f"track={ci + 1}", str(dst)])
            files.append(str(dst))
        full = out_dir / f"{safe}.mp3"
        _run([FFMPEG, "-y", "-v", "error", "-i", book, "-af", fx, "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100"] + meta + [str(full)])
        ffm = os.path.join(td, "chapters.txt")
        with open(ffm, "w", encoding="utf-8") as f:
            f.write(";FFMETADATA1\n")
            f.write(f"title={project.get('title', '')}\nartist={project.get('author', '')}\n")
            for a, b, title in marks:
                f.write(f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={int(a * 1000)}\nEND={int(b * 1000)}\ntitle={title}\n")
        m4b = out_dir / f"{safe}.m4b"
        _run([FFMPEG, "-y", "-v", "error", "-i", book, "-i", ffm, "-map_metadata", "1", "-map_chapters", "1", "-af", fx,
              "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-f", "mp4", str(m4b)])
    if progress:
        progress(100, "✅")
    return {"chapters": files, "mp3": str(full), "m4b": str(m4b), "seconds": round(t, 1), "marks": marks}


# ═════════════════════════════════════════════════════════════════════════════
#  ਸੰਭਾਲਣਾ
# ═════════════════════════════════════════════════════════════════════════════
def save(project, path) -> str:
    p = Path(path)
    if p.suffix != EXT:
        p = p.with_suffix(EXT)
    p.parent.mkdir(parents=True, exist_ok=True)
    d = copy.deepcopy(project)
    d["saved"] = time.strftime("%Y-%m-%d %H:%M:%S")
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return str(p)


def load(path) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("format") != "amrit-voice-studio":
        raise ValueError("ਇਹ ਆਵਾਜ਼ ਸਟੂਡੀਓ ਪ੍ਰੋਜੈਕਟ ਨਹੀਂ · not a Voice Studio project")
    for c in d["chapters"]:
        for b in c["blocks"]:
            b.setdefault("takes", [])
            b.setdefault("current", None)
            for tk in b["takes"]:
                tk["missing"] = not os.path.exists(tk["file"])
    return d


def lexicon_export(project, path) -> str:
    Path(path).write_text(json.dumps(project.get("lexicon", []), ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def lexicon_import(project, path, replace=False) -> int:
    rules = json.loads(Path(path).read_text(encoding="utf-8"))
    rules = [r for r in rules if isinstance(r, dict) and r.get("word") and r.get("say")]
    if replace:
        project["lexicon"] = rules
    else:
        have = {r["word"] for r in project.get("lexicon", [])}
        project.setdefault("lexicon", []).extend(r for r in rules if r["word"] not in have)
    return len(rules)
