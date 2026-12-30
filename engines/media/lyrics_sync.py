# -*- coding: utf-8 -*-
"""
lyrics_sync.py — 🎤 Synced lyrics: lyrics that move with the song (2026-10-28)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Paste the lyrics of a song, drop the song → every line gets its time:
  .lrc            for music players, Spotify-style lyrics, karaoke apps
  enhanced .lrc   word-by-word timing (when word times are known)
  .srt / .vtt     subtitles for YouTube / any video player
  lyric video     the song + its lyrics on screen (through 🎞 Media Lab)

Four ways to get the times:
  🤖 auto      speech-to-text with word times (faster-whisper; IndicConformer = estimated times),
               then the pasted lyrics are matched to what was heard (fuzzy, Gurmukhi-aware —
               Devanagari output is converted, nukta/adhak/tippi differences ignored).
               Lyrics stay exactly as you wrote them; only the times come from the recogniser.
  🎤 vocals first  separate the voice from the music before listening (Demucs if installed) —
               much better on loud songs.
  🧮 no AI     lines spread over the parts where a voice is heard (rough, then fix by hand).
  👆 tap       play the song and press Space when each line starts.
  📝 no lyrics? the recogniser writes the lines itself.

Every line can be nudged by hand afterwards; the whole file can be shifted (offset).

CLI:  python3 engines/media/lyrics_sync.py song.mp3 lyrics.txt [pa|hi|en|auto]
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
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
from collections import Counter
from pathlib import Path

import media_lab as ml

OUT_DIR = amrit_paths.ROOT / "media_library" / "song_tools"
CACHE = amrit_paths.ROOT / "media_library" / "_cache"
TRANSCRIBER = None          # tests / other front-ends can plug in their own: fn(path, lang, engine, model, vad, progress)
MIN_MATCH = 0.15            # less than this share of words matched → lyrics probably don't belong to this audio
ENGINES = {"auto": "🤖 ਆਪੇ (Whisper → IndicConformer)", "whisper": "Whisper (ਸ਼ਬਦਾਂ ਦਾ ਅਸਲ ਸਮਾਂ)",
           "indicconformer": "IndicConformer (ਪੰਜਾਬੀ ਲਿਖਤ ਵਧੀਆ, ਸਮਾਂ ਅੰਦਾਜ਼ਨ)", "none": "🧮 AI ਤੋਂ ਬਿਨਾਂ (ਮੋਟਾ)"}


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _slug(s, n=50):
    s = re.sub(r"[^\w\-਀-੿ऀ-ॿ]+", "_", str(s), flags=re.UNICODE).strip("_")
    return (s or "song")[:n]


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਸ਼ਬਦਾਂ ਦਾ ਸਮਾਂ (cache ਸਮੇਤ) ਅਤੇ ਆਵਾਜ਼ ਵੱਖ ਕਰਨਾ
# ═════════════════════════════════════════════════════════════════════════════
def _file_key(path, *extra):
    p = Path(path).expanduser().resolve()
    st = p.stat()
    return hashlib.sha1("|".join([str(p), str(st.st_size), str(int(st.st_mtime))] + [str(e) for e in extra])
                        .encode("utf-8")).hexdigest()[:20]


def word_times(path, lang="pa", engine="auto", model="small", vad=True, progress=None, cache=True):
    """Speech-to-text with word times; the same file + settings is only listened to once (cached)."""
    fn = TRANSCRIBER
    key = None
    if fn is None and cache:
        key = _file_key(path, lang, engine, model, vad)
        f = CACHE / "words" / f"{key}.json"
        if f.exists():
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                _say(progress, 100, f"✅ ਪਹਿਲਾਂ ਸੁਣਿਆ ਹੋਇਆ ({d.get('engine', '')})")
                return d
            except Exception:
                pass
    r = (fn or ml.transcribe_words)(path, lang=lang, engine=engine, model=model, vad=vad, progress=progress)
    if key:
        try:
            (CACHE / "words").mkdir(parents=True, exist_ok=True)
            (CACHE / "words" / f"{key}.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return r


def vocals(path, progress=None):
    """Voice only (Demucs if installed, else the rough HPSS/REPET split) → 16 kHz wav path (cached)."""
    key = _file_key(path, "vocals")
    out = CACHE / "vocals" / f"{key}.wav"
    if out.exists():
        return str(out), "cache"
    import numpy as np
    import soundfile as sf
    import stem_splitter as ss
    _say(progress, 5, "🎤 ਆਵਾਜ਼ ਸੰਗੀਤ ਤੋਂ ਵੱਖ ਕਰ ਰਿਹਾ ਹਾਂ…")
    y = ss.load_audio(path)
    used = "basic"
    stems = None
    try:
        if ss.demucs_here():
            stems, used = ss._demucs_api(y), "demucs"
        else:
            py = ss.demucs_helper_python()
            if py:
                with tempfile.TemporaryDirectory() as td:
                    src = Path(td) / "in.wav"
                    sf.write(str(src), y.T, ss.SR, subtype="FLOAT")
                    stems, used = ss._demucs_subprocess(py, src, Path(td), progress), "demucs"
    except Exception:
        stems = None
    if stems is None:
        stems, used = ss.basic_split(y, ss.SR, progress), "basic"
    import librosa
    v = librosa.resample(np.asarray(stems["vocals"]).mean(0).astype(np.float32), orig_sr=ss.SR, target_sr=16000)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), v, 16000, subtype="PCM_16")
    return str(out), used


def voice_regions(path, top_db=28.0):
    """[(a, b)] where something is heard (on a vocals file this is where the singer sings)."""
    import librosa
    y = ml.load_mono16k(path)
    iv = librosa.effects.split(y, top_db=top_db, frame_length=2048, hop_length=512)
    out = []
    for a, b in iv:
        a, b = a / 16000, b / 16000
        if out and a - out[-1][1] < 0.35:
            out[-1] = (out[-1][0], b)
        elif b - a > 0.2:
            out.append((a, b))
    return out


# ═════════════════════════════════════════════════════════════════════════════
#  2. ਬੋਲ: ਪੜ੍ਹਨਾ ਅਤੇ ਸ਼ਬਦਾਂ ਦਾ ਮੇਲ
# ═════════════════════════════════════════════════════════════════════════════
_TAG = re.compile(r"^\s*[\[\(\{][^\]\)\}]{0,40}[\]\)\}]\s*$")              # [Chorus] / (ਮੁਖੜਾ) ਵਰਗੀਆਂ ਲਾਈਨਾਂ
_REPEAT = re.compile(r"\s*[\(\[]?\s*(?:[xX×]\s*([2-9])|([2-9])\s*[xX×])\s*[\)\]]?\s*$")
_LRC_STAMP = re.compile(r"\[(\d{1,3}):(\d{1,2}(?:[.:]\d{1,3})?)\]")


def parse_lyrics(text):
    """Pasted lyrics → [{"text"}] (empty lines, [Chorus]-style tags dropped; 'line x2' repeated).
    If the text is already an .lrc, its times are kept."""
    if _LRC_STAMP.search(text or ""):
        return parse_lrc(text)["lines"]
    out = []
    for raw in (text or "").replace("\r", "").split("\n"):
        ln = raw.strip()
        if not ln or _TAG.match(ln):
            continue
        n = 1
        m = _REPEAT.search(ln)
        if m:
            n = int(m.group(1) or m.group(2))
            ln = ln[:m.start()].strip()
        for _ in range(n):
            out.append({"text": ln})
    return out


_DROP = dict.fromkeys(map(ord, "਼ੱੰਂ੍ਃ੍ੑ"), None)
_FOLD = str.maketrans({"ੀ": "ਿ", "ੂ": "ੁ", "ੈ": "ੇ", "ੌ": "ੋ", "ਈ": "ਇ", "ਊ": "ਉ", "ਐ": "ਏ", "ਔ": "ਓ",
                       "ਣ": "ਨ", "ਙ": "ਨ", "ਞ": "ਨ", "ਯ": "ਜ"})
_PUNCT = re.compile(r"[^\w਀-੿]+", re.UNICODE)


def norm(word):
    """For matching only: Devanagari→Gurmukhi, nukta/adhak/tippi/bindi dropped, long/short vowels folded."""
    w = unicodedata.normalize("NFD", str(word))
    if re.search(r"[ऀ-ॿ]", w):
        w = unicodedata.normalize("NFD", ml.dev_to_gurmukhi(w))
    w = _PUNCT.sub("", w.lower()).translate(_DROP).translate(_FOLD)
    return w


def _bigrams(w):
    w = f"^{w}$"
    return Counter(w[i:i + 2] for i in range(len(w) - 1))


def similarity(a, b, _cache={}):
    """0..1 letter-pair overlap of two normalised words."""
    if a == b:
        return 1.0 if a else 0.0
    if not a or not b:
        return 0.0
    k = (a, b)
    if k not in _cache:
        A, B = _bigrams(a), _bigrams(b)
        _cache[k] = 2.0 * sum((A & B).values()) / (sum(A.values()) + sum(B.values()))
        if len(_cache) > 200000:
            _cache.clear()
    return _cache[k]


def align_tokens(lyr, rec, gap_lyric=0.25, gap_rec=0.12, good=0.5):
    """
    Needleman–Wunsch with free extra words at both ends of the recognised list.
    lyr, rec: normalised words. Returns [(i_lyric, j_rec, similarity)] for every diagonal pair:
    similarity ≥ good = a real match; lower = "heard something else here" (still a good time hint).
    """
    n, m = len(lyr), len(rec)
    if not n or not m:
        return []
    M = [[0.0] * (m + 1) for _ in range(n + 1)]
    P = [[0] * (m + 1) for _ in range(n + 1)]       # 1 diag, 2 up (skip lyric), 3 left (skip rec)
    for i in range(1, n + 1):
        M[i][0] = M[i - 1][0] - gap_lyric
        P[i][0] = 2
    for j in range(1, m + 1):
        M[0][j] = 0.0                                # ASR ਦੇ ਸ਼ੁਰੂ ਵਾਲੇ ਵਾਧੂ ਸ਼ਬਦ ਮੁਫ਼ਤ
        P[0][j] = 3
    for i in range(1, n + 1):
        a = lyr[i - 1]
        Mi, Mp, Pi = M[i], M[i - 1], P[i]
        for j in range(1, m + 1):
            s = similarity(a, rec[j - 1])
            d = Mp[j - 1] + ((s - 0.45) * 2.0 if s >= 0.3 else -0.3)     # ਵੱਖਰਾ ਸ਼ਬਦ ਸੁਣਿਆ (substitution)
            u = Mp[j] - gap_lyric
            l = Mi[j - 1] - (gap_rec if i < n else 0.0)    # ਅਖ਼ੀਰਲੇ ਵਾਧੂ ASR ਸ਼ਬਦ ਵੀ ਮੁਫ਼ਤ
            if d >= u and d >= l:
                Mi[j], Pi[j] = d, 1
            elif u >= l:
                Mi[j], Pi[j] = u, 2
            else:
                Mi[j], Pi[j] = l, 3
    i, j = n, max(range(m + 1), key=lambda k: M[n][k])
    out = []
    while i > 0 and j > 0:
        p = P[i][j]
        if p == 1:
            out.append((i - 1, j - 1, similarity(lyr[i - 1], rec[j - 1])))
            i, j = i - 1, j - 1
        elif p == 2:
            i -= 1
        else:
            j -= 1
    return out[::-1]


def align(lines, words, duration=None):
    """
    lines: [{"text"}], words: recogniser words [{start, end, word}].
    Every lyric word gets a time: matched words take the recogniser's time, the rest are placed between
    their matched neighbours by letter count. Returns (lines with start/end/words/conf, share matched).
    """
    toks = []                                         # (line_no, word)
    for li, ln in enumerate(lines):
        for w in ln["text"].split():
            toks.append((li, w))
    if not toks:
        return [], 0.0
    words = sorted([w for w in words if w.get("word", "").strip()], key=lambda w: w["start"])
    allp = align_tokens([norm(w) for _, w in toks], [norm(w["word"]) for w in words])
    pairs = [p for p in allp if p[2] >= 0.5]
    duration = duration or (words[-1]["end"] + 2.0 if words else 0.0)
    T = [None] * len(toks)                            # (start, end, anchored)
    for i, j, s in allp:                              # ਗ਼ਲਤ ਸੁਣਿਆ ਸ਼ਬਦ ਵੀ ਸਮਾਂ ਦੱਸਦਾ ਹੈ (anchored=False)
        T[i] = (words[j]["start"], words[j]["end"], s >= 0.5)
    # ਸ਼ਬਦ ਪ੍ਰਤੀ ਅੱਖਰ ਸਮਾਂ (ਮਿਲੇ ਸ਼ਬਦਾਂ ਤੋਂ)
    rates = [(T[i][1] - T[i][0]) / max(1, len(toks[i][1])) for i in range(len(toks)) if T[i] and T[i][2]]
    spc = sorted(rates)[len(rates) // 2] if rates else 0.08
    spc = min(max(spc, 0.04), 0.25)
    gap_w = spc * 1.5                                 # ਸ਼ਬਦਾਂ ਵਿਚਕਾਰ ਆਮ ਵਿੱਥ

    def natural(run):
        return sum(len(toks[k][1]) * spc + gap_w for k in run)

    i = 0
    n = len(toks)
    while i < n:
        if T[i]:
            i += 1
            continue
        j = i
        while j < n and not T[j]:
            j += 1
        run = list(range(i, j))
        left = T[i - 1][1] + gap_w if i > 0 else None
        right = T[j][0] - gap_w if j < n else None
        if left is None and right is None:
            left, right = 0.0, duration
        elif left is None:
            left = max(0.0, right - natural(run))
        elif right is None:
            right = min(duration, left + natural(run))
        if right - left <= natural(run) * 1.6:      # ਥਾਂ ਠੀਕ ਹੈ: ਅੱਖਰਾਂ ਦੇ ਹਿਸਾਬ ਵੰਡੋ
            spans = [(run, left, right)]
        else:                                        # ਲੰਬੀ ਵਿੱਥ (ਸੰਗੀਤ): ਪਿਛਲੀ ਲਾਈਨ ਵਾਲੇ ਖੱਬੇ, ਅਗਲੀ ਵਾਲੇ ਸੱਜੇ
            ln_left = toks[i - 1][0] if i > 0 else -1
            ln_right = toks[j][0] if j < n else 10 ** 9
            A = [k for k in run if toks[k][0] == ln_left]
            C = [k for k in run if toks[k][0] == ln_right and toks[k][0] != ln_left]
            B = [k for k in run if k not in A and k not in C]
            spans = []
            a_end = left + natural(A) if A else left
            c_start = right - natural(C) if C else right
            if A:
                spans.append((A, left, a_end))
            if C:
                spans.append((C, c_start, right))
            if B:
                room = c_start - a_end
                need = natural(B)
                if room > need * 1.6:                 # ਪੂਰੀਆਂ ਲਾਈਨਾਂ: ਅਗਲੀ ਗਾਈ ਲਾਈਨ ਦੇ ਨੇੜੇ ਰੱਖੋ
                    spans.append((B, c_start - need * 1.3, c_start - 0.05))
                else:
                    spans.append((B, a_end, c_start))
        for ks, a, b in spans:
            tot = sum(len(toks[k][1]) + 1 for k in ks) or 1
            acc = 0
            for k in ks:
                s0 = a + (b - a) * acc / tot
                acc += len(toks[k][1]) + 1
                e0 = a + (b - a) * (acc - 0.6) / tot
                T[k] = (round(s0, 3), round(max(s0 + 0.05, e0), 3), False)
        i = j
    out = []
    last = 0.0
    for li, ln in enumerate(lines):
        ks = [k for k in range(n) if toks[k][0] == li]
        if not ks:
            continue
        ws = [{"start": round(max(T[k][0], last), 3), "end": round(T[k][1], 3), "word": toks[k][1],
               "anchor": T[k][2]} for k in ks]
        for w in ws:
            w["end"] = max(w["end"], w["start"] + 0.05)
        last = ws[0]["start"]
        out.append({"text": ln["text"], "start": ws[0]["start"], "end": ws[-1]["end"], "words": ws,
                    "conf": round(sum(w["anchor"] for w in ws) / len(ws), 2)})
    for a, b in zip(out[:-1], out[1:]):              # ਲਾਈਨਾਂ ਇੱਕ-ਦੂਜੇ ਉੱਤੇ ਨਾ ਚੜ੍ਹਨ
        if a["end"] > b["start"]:
            a["end"] = max(a["start"] + 0.1, b["start"])
    return out, round(len(pairs) / len(toks), 3)


def spread(lines, duration, regions=None):
    """No AI: lines spread over the heard parts by their length (estimate — fix by hand / tap)."""
    regions = [r for r in (regions or []) if r[1] > r[0]] or [(0.0, duration)]
    total = sum(b - a for a, b in regions)
    wts = [len(ln["text"]) + 4 for ln in lines]
    per = total / max(1, sum(wts))

    def at(off):
        for a, b in regions:
            if off <= b - a + 1e-9:
                return a + off
            off -= b - a
        return regions[-1][1]

    out, acc = [], 0.0
    for ln, w in zip(lines, wts):
        s = at(acc)
        acc += w * per
        out.append({"text": ln["text"], "start": round(s, 3), "end": round(at(acc - per * 1.5), 3), "conf": 0.0})
    return out


def apply_taps(lines, taps, duration):
    """👆 Tap mode: taps[i] = when line i starts. Lines without a tap are spread after the last tap."""
    out = []
    for i, ln in enumerate(lines):
        if i < len(taps):
            out.append({"text": ln["text"], "start": round(float(taps[i]), 3), "conf": 1.0})
    rest = lines[len(out):]
    if rest:
        a = (out[-1]["start"] + 3.0) if out else 0.0
        out += spread(rest, duration, [(min(a, duration), duration)])
    for a, b in zip(out[:-1], out[1:]):
        a["end"] = round(max(a["start"] + 0.1, min(b["start"], a["start"] + 12.0)), 3)
    if out:
        out[-1]["end"] = round(max(out[-1]["start"] + 0.1, min(duration, out[-1]["start"] + 8.0)), 3)
    return out


def shift(lines, delta, i=None):
    """Move one line (i) or all lines by delta seconds (word times move too)."""
    idx = range(len(lines)) if i is None else [i]
    for k in idx:
        ln = lines[k]
        ln["start"] = round(max(0.0, ln["start"] + delta), 3)
        ln["end"] = round(max(ln["start"] + 0.05, ln.get("end", ln["start"] + 3) + delta), 3)
        for w in ln.get("words") or []:
            w["start"] = round(max(0.0, w["start"] + delta), 3)
            w["end"] = round(max(w["start"] + 0.05, w["end"] + delta), 3)
    return lines


def lines_from_words(words, max_chars=42, max_gap=0.8):
    """📝 No lyrics: group recognised words into lines at pauses / length."""
    out, cur = [], []
    for w in sorted(words, key=lambda w: w["start"]):
        if cur and (w["start"] - cur[-1]["end"] > max_gap or
                    len(" ".join(x["word"] for x in cur + [w])) > max_chars):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return [{"text": " ".join(w["word"] for w in ws), "start": round(ws[0]["start"], 3), "end": round(ws[-1]["end"], 3),
             "words": [{"start": w["start"], "end": w["end"], "word": w["word"], "anchor": True} for w in ws],
             "conf": 1.0} for ws in out]


# ═════════════════════════════════════════════════════════════════════════════
#  3. ਪੂਰਾ ਕੰਮ
# ═════════════════════════════════════════════════════════════════════════════
def sync(path, lyrics="", lang="pa", engine="auto", model="small", vocals_first=False, progress=None):
    """
    Song + lyrics text → {"lines", "mode", "engine", "matched", "note", "duration", "source"}.
    mode: aligned | spread | transcribed (no lyrics given). engine "none" = no AI.
    """
    path = str(path)
    duration = ml.probe(path)["duration"]
    lines = parse_lyrics(lyrics)
    if lines and all("start" in ln for ln in lines):            # .lrc ਖੋਲ੍ਹੀ: ਸਮੇਂ ਪਹਿਲਾਂ ਹੀ ਹਨ
        return {"lines": lines, "mode": "lrc", "engine": "", "matched": 1.0, "note": "ਸਮੇਂ .lrc ਵਿੱਚੋਂ",
                "duration": duration, "source": path}
    lines = [{"text": ln["text"]} for ln in lines]
    listen, note, used_v = path, "", ""
    if vocals_first and engine != "none":
        try:
            listen, used_v = vocals(path, progress)
            note = f"ਪਹਿਲਾਂ ਆਵਾਜ਼ ਵੱਖ ਕੀਤੀ ({'AI Demucs' if used_v == 'demucs' else used_v}). "
        except Exception as e:
            note = f"ਆਵਾਜ਼ ਵੱਖ ਨਹੀਂ ਹੋਈ ({str(e)[:120]}) — ਪੂਰਾ ਗੀਤ ਸੁਣਿਆ. "
    if engine == "none":
        if not lines:
            raise ValueError("ਬੋਲ ਪਾਓ (ਜਾਂ AI ਵਾਲਾ ਤਰੀਕਾ ਚੁਣੋ ਤਾਂ ਜੋ ਬੋਲ ਆਪੇ ਲਿਖੇ ਜਾਣ) · paste the lyrics first")
        _say(progress, 30, "🧮 ਆਵਾਜ਼ ਵਾਲੇ ਹਿੱਸੇ ਲੱਭ ਰਿਹਾ ਹਾਂ…")
        try:
            regs = voice_regions(listen)
        except Exception:
            regs = None
        _say(progress, 100, "✅ ਮੋਟਾ ਅੰਦਾਜ਼ਾ — 👆 ਨਾਲ ਠੀਕ ਕਰੋ")
        return {"lines": spread(lines, duration, regs), "mode": "spread", "engine": "no AI", "matched": 0.0,
                "note": note + "AI ਤੋਂ ਬਿਨਾਂ: ਲਾਈਨਾਂ ਆਵਾਜ਼ ਵਾਲੇ ਹਿੱਸਿਆਂ ਵਿੱਚ ਲੰਬਾਈ ਦੇ ਹਿਸਾਬ ਵੰਡੀਆਂ. "
                                "ਹਰ ਲਾਈਨ ਸੁਣ ਕੇ ਠੀਕ ਕਰੋ ਜਾਂ 👆 ਟੈਪ ਵਰਤੋ.",
                "duration": duration, "source": path}
    try:
        r = word_times(listen, lang=lang, engine=engine, model=model, vad=False, progress=progress)
    except Exception as e:
        if not lines:
            raise
        regs = None
        try:
            regs = voice_regions(listen)
        except Exception:
            pass
        return {"lines": spread(lines, duration, regs), "mode": "spread", "engine": "no AI", "matched": 0.0,
                "note": note + f"ਆਵਾਜ਼→ਲਿਖਤ ਨਹੀਂ ਚੱਲੀ ({str(e).splitlines()[0][:160]}) — ਮੋਟਾ ਅੰਦਾਜ਼ਾ ਵਰਤਿਆ.",
                "duration": duration, "source": path}
    words = r.get("words") or []
    est = bool(r.get("estimated"))
    if not lines:
        if not words:
            raise RuntimeError("ਕੋਈ ਬੋਲ ਨਹੀਂ ਸੁਣੇ · nothing recognised")
        return {"lines": lines_from_words(words), "mode": "transcribed", "engine": r.get("engine", ""), "matched": 1.0,
                "note": note + "ਬੋਲ AI ਨੇ ਲਿਖੇ — ਗ਼ਲਤੀਆਂ ਠੀਕ ਕਰ ਲਓ." + (" ਸਮਾਂ ਅੰਦਾਜ਼ਨ." if est else ""),
                "duration": duration, "source": path, "estimated": est}
    _say(progress, 96, "🔗 ਬੋਲ ਅਤੇ ਸੁਣੇ ਸ਼ਬਦ ਮਿਲਾ ਰਿਹਾ ਹਾਂ…")
    out, matched = align(lines, words, duration)
    if matched < MIN_MATCH:
        regs = None
        try:
            regs = voice_regions(listen)
        except Exception:
            pass
        return {"lines": spread(lines, duration, regs), "mode": "spread", "engine": r.get("engine", ""),
                "matched": matched,
                "note": note + f"ਸੁਣੇ ਸ਼ਬਦ ਬੋਲਾਂ ਨਾਲ ਬਹੁਤ ਘੱਟ ਮਿਲੇ ({matched:.0%}) — ਭਾਸ਼ਾ ਠੀਕ ਹੈ? "
                               "'🎤 ਪਹਿਲਾਂ ਆਵਾਜ਼ ਵੱਖ ਕਰੋ' ਜਾਂ 👆 ਟੈਪ ਵਰਤੋ.",
                "duration": duration, "source": path}
    _say(progress, 100, f"✅ {len(out)} ਲਾਈਨਾਂ · {matched:.0%} ਸ਼ਬਦ ਮਿਲੇ")
    return {"lines": out, "mode": "aligned", "engine": r.get("engine", ""), "matched": matched,
            "note": note + (f"{matched:.0%} ਸ਼ਬਦ ਸੁਣ ਕੇ ਮਿਲੇ; ਬਾਕੀ ਵਿਚਕਾਰ ਰੱਖੇ." +
                            (" (ਸਮਾਂ ਅੰਦਾਜ਼ਨ — IndicConformer)" if est else "")),
            "duration": duration, "source": path, "estimated": est}


# ═════════════════════════════════════════════════════════════════════════════
#  4. LRC / SRT / VTT
# ═════════════════════════════════════════════════════════════════════════════
def lrc_time(t):
    cs = int(round(max(0.0, float(t)) * 100))
    return f"{cs // 6000:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def to_lrc(lines, title="", artist="", album="", duration=None, enhanced=False, offset_ms=0):
    head = []
    for tag, v in (("ti", title), ("ar", artist), ("al", album)):
        if v:
            head.append(f"[{tag}:{v}]")
    if duration:
        head.append(f"[length:{int(duration // 60):02d}:{int(duration % 60):02d}]")
    head += ["[by:Amrit Virasat Studio]", "[re:Amrit Virasat Studio — 🎤 Synced lyrics]"]
    if offset_ms:
        head.append(f"[offset:{int(offset_ms):+d}]")
    body = []
    for ln in lines:
        ws = ln.get("words") or []
        if enhanced and ws and len(ws) == len(ln["text"].split()):
            parts = [f"<{lrc_time(w['start'])}>{w['word']}" for w in ws]
            body.append(f"[{lrc_time(ln['start'])}]" + " ".join(parts) + f" <{lrc_time(ws[-1]['end'])}>")
        else:
            body.append(f"[{lrc_time(ln['start'])}]{ln['text']}")
    return "\n".join(head + body) + "\n"


def parse_lrc(text):
    """LRC → {"meta": {...}, "lines": [{start, end, text, words?}]}. Repeated stamps and [offset] understood."""
    meta, items = {}, []
    for raw in (text or "").replace("\r", "").split("\n"):
        s = raw.strip()
        m = re.match(r"^\[([a-zA-Z]+):(.*)\]$", s)
        if m and not _LRC_STAMP.match(s):
            meta[m.group(1).lower()] = m.group(2).strip()
            continue
        stamps = []
        while True:
            m = _LRC_STAMP.match(s)
            if not m:
                break
            sec = m.group(2).replace(":", ".")
            stamps.append(int(m.group(1)) * 60 + float(sec))
            s = s[m.end():]
        if not stamps:
            continue
        words = []
        wt = re.findall(r"<(\d{1,3}):(\d{1,2}(?:\.\d{1,3})?)>\s*([^<]*)", s)
        if wt:
            for mm, ss_, w in wt:
                words.append({"start": int(mm) * 60 + float(ss_), "word": w.strip()})
            s = " ".join(w["word"] for w in words if w["word"])
            for a, b in zip(words[:-1], words[1:]):
                a["end"] = b["start"]
            words = [w for w in words if w["word"]]
        for t in stamps:
            items.append({"start": round(t, 3), "text": s.strip(),
                          "words": [dict(w) for w in words] if words else []})
    off = 0.0
    try:
        off = float(meta.get("offset", 0)) / 1000.0
    except ValueError:
        pass
    items.sort(key=lambda d: d["start"])
    for d in items:
        d["start"] = round(max(0.0, d["start"] - off), 3)
        for w in d["words"]:
            w["start"] = round(max(0.0, w["start"] - off), 3)
            if "end" in w:
                w["end"] = round(max(w["start"], w["end"] - off), 3)
    for a, b in zip(items[:-1], items[1:]):
        a["end"] = b["start"]
        if a["words"] and "end" not in a["words"][-1]:
            a["words"][-1]["end"] = b["start"]
    if items:
        items[-1]["end"] = round(items[-1]["start"] + 5.0, 3)
    for d in items:
        if not d["words"]:
            d.pop("words")
        else:
            for w in d["words"]:
                w.setdefault("end", d["end"])
    return {"meta": meta, "lines": [d for d in items if d["text"]]}


def to_srt(lines, path):
    segs = [{"start": ln["start"], "end": max(ln.get("end") or ln["start"] + 3, ln["start"] + 0.5), "text": ln["text"]}
            for ln in lines if ln["text"].strip()]
    return ml.write_srt(segs, path)


def to_vtt(lines):
    def t(s):
        ms = int(round(max(0.0, s) * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"
    out = ["WEBVTT", ""]
    for ln in lines:
        if ln["text"].strip():
            out += [f"{t(ln['start'])} --> {t(max(ln.get('end') or ln['start'] + 3, ln['start'] + 0.5))}", ln["text"], ""]
    return "\n".join(out)


def save(result, out_base=None, title="", artist="", formats=("lrc", "elrc", "srt", "vtt", "json")):
    """Write the files. Returns {fmt: path}."""
    title = title or Path(result.get("source", "song")).stem
    if out_base is None:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out_base = OUT_DIR / f"{_slug(title)}_lyrics_{time.strftime('%Y%m%d-%H%M%S')}"
    out_base = str(out_base)
    Path(out_base).parent.mkdir(parents=True, exist_ok=True)
    lines = result["lines"]
    files = {}
    if "lrc" in formats:
        files["lrc"] = out_base + ".lrc"
        Path(files["lrc"]).write_text(to_lrc(lines, title, artist, duration=result.get("duration")), encoding="utf-8")
    if "elrc" in formats and any(ln.get("words") for ln in lines):
        files["elrc"] = out_base + ".words.lrc"
        Path(files["elrc"]).write_text(to_lrc(lines, title, artist, duration=result.get("duration"), enhanced=True),
                                       encoding="utf-8")
    if "srt" in formats:
        files["srt"] = to_srt(lines, out_base + ".srt")
    if "vtt" in formats:
        files["vtt"] = out_base + ".vtt"
        Path(files["vtt"]).write_text(to_vtt(lines), encoding="utf-8")
    if "json" in formats:
        files["json"] = out_base + ".json"
        Path(files["json"]).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return files


def lyric_video(result, audio, image=None, title="", size="youtube", progress=None):
    """The song + its lyrics on screen (🎞 Media Lab's audio→video with these lines as subtitles)."""
    with tempfile.TemporaryDirectory() as td:
        srt = to_srt(result["lines"], os.path.join(td, "lyrics.srt"))
        return ml.audio_to_video(audio, image=image, title=title, size=size, waves=True, srt=srt, progress=progress)


# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 1 or a[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    lyr = Path(a[1]).read_text(encoding="utf-8") if len(a) > 1 else ""
    res = sync(a[0], lyr, a[2] if len(a) > 2 else "pa", progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True))
    print(res["note"])
    print(to_lrc(res["lines"]))
    print(save(res))
