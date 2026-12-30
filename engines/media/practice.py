# -*- coding: utf-8 -*-
"""
practice.py — 🎧 Riyaz with any song: slower, another key, loop a part, click track (2026-11-15)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
The practice tools musicians use every day in Moises, built for the Studio (and for Indian music):

  render(song, speed=0.75, semitones=-2, start, end, click_beats)  → a practice file
        speed      50 % … 150 % without changing the pitch
        semitones  −12 … +12: the song in the singer's own scale (formants kept, so voices don't
                   sound like cartoons) — the chord names in 🎸 Chords follow the same transpose
        start/end  practise one part (A–B loop)
        click      metronome on the song's own beats, louder on the first beat of each bar
  sections(song)   the song split into its parts, with repeats getting the same letter
                   (A B A B C …) — like Moises' Intro/Verse/Chorus, without guessing names
  click_track(beats, …)  the click alone, as audio
  live_base(song, semitones, click_beats)  ⚡ live mode: the whole song in the new key (+ click) once,
                   cached; the player then changes the speed live while the song plays (2026-11-16)
  envelope(song)   the song's shape for the coloured parts bar

Uses ffmpeg's Rubber Band filter when ffmpeg has it (best quality), otherwise asetrate + atempo.
No AI, no internet.  CLI:  python3 engines/media/practice.py song.mp3 0.8 -2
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
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
OUT_DIR = amrit_paths.ROOT / "media_library" / "song_tools"
SR = 44100
_RB = None


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def has_rubberband():
    global _RB
    if _RB is None:
        try:
            r = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=20)
            _RB = " rubberband " in r.stdout
        except Exception:
            _RB = False
    return _RB


def _atempo(f):
    """atempo accepts 0.5–2 per stage on older ffmpeg: chain stages."""
    out = []
    while f < 0.5:
        out.append("atempo=0.5")
        f /= 0.5
    while f > 2.0:
        out.append("atempo=2.0")
        f /= 2.0
    out.append(f"atempo={f:.6f}")
    return out


def audio_filter(speed=1.0, semitones=0.0, sr=SR, engine=None):
    """ffmpeg -af chain for this speed and pitch."""
    speed = float(min(2.0, max(0.25, speed)))
    ratio = 2.0 ** (float(semitones) / 12.0)
    if abs(speed - 1) < 1e-4 and abs(semitones) < 1e-4:
        return "anull", "copy"
    engine = engine or ("rubberband" if has_rubberband() else "atempo")
    if engine == "rubberband":
        return f"rubberband=tempo={speed:.6f}:pitch={ratio:.6f}:formant=preserved:pitchq=quality", "rubberband"
    chain = []
    if abs(semitones) > 1e-4:
        chain += [f"asetrate={sr * ratio:.3f}", f"aresample={sr}"]
    chain += _atempo(speed / ratio)
    return ",".join(chain), "atempo"


def click_track(beats, duration, sr=SR, bpb=4, offset=0.0):
    """Wood-block style clicks at the beat times (seconds). First beat of every bar higher and louder."""
    n = int(duration * sr) + sr
    y = np.zeros(n, np.float32)
    L = int(0.035 * sr)
    t = np.arange(L) / sr
    env = np.exp(-t * 90)
    hi = (np.sin(2 * np.pi * 1800 * t) * env * 0.9).astype(np.float32)
    lo = (np.sin(2 * np.pi * 1200 * t) * env * 0.6).astype(np.float32)
    for i, b in enumerate(beats):
        a = int((b - offset) * sr)
        if a < 0 or a + L >= n:
            continue
        y[a:a + L] += hi if i % max(1, bpb) == 0 else lo
    return y[: int(duration * sr)]


def _decode(path, start=None, end=None, sr=SR):
    cmd = [FFMPEG, "-v", "error"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    if end:
        cmd += ["-to", f"{end:.3f}"]
    cmd += ["-i", str(path), "-vn", "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "ignore")[-300:])
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def render(src, speed=1.0, semitones=0.0, start=None, end=None, click_beats=None, bpb=4, click_db=-4.0,
           out=None, progress=None, engine=None):
    """Make the practice version. Returns {"file", "speed", "semitones", "engine", "start", "end", "duration"}."""
    src = str(src)
    af, used = audio_filter(speed, semitones, engine=engine)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag = f"{int(round(speed * 100))}pct" + (f"_{semitones:+g}st" if semitones else "")
    stem = re.sub(r"[^\w਀-੿-]+", "_", Path(src).stem)[:40]          # 3.9: f-string ਵਿੱਚ \ ਨਹੀਂ
    out = out or str(OUT_DIR / f"{stem}_riyaz_{tag}_{time.strftime('%H%M%S')}.wav")
    _say(progress, 10, f"🎧 {int(round(speed * 100))}% · {semitones:+g} ਸੁਰ ({used})…")
    cmd = [FFMPEG, "-y", "-v", "error"]
    if start:
        cmd += ["-ss", f"{float(start):.3f}"]
    if end:
        cmd += ["-to", f"{float(end):.3f}"]
    cmd += ["-i", src, "-vn", "-af", af, "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", out]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode and used == "rubberband":                   # rubberband ਨਾ ਚੱਲੇ ਤਾਂ ਸਾਦਾ ਰਾਹ
        return render(src, speed, semitones, start, end, click_beats, bpb, click_db, out, progress, "atempo")
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "ignore")[-400:])
    if click_beats is not None and len(click_beats):
        _say(progress, 70, "🥁 click track ਮਿਲਾ ਰਿਹਾ ਹਾਂ…")
        import soundfile as sf
        y, sr = sf.read(out, dtype="float32", always_2d=True)
        a = float(start or 0.0)
        beats = [(b - a) / speed for b in click_beats if b >= a and (end is None or b <= float(end))]
        c = click_track(beats, len(y) / sr, sr, bpb) * (10 ** (click_db / 20))
        y[: len(c)] += c[:, None]
        peak = float(np.abs(y).max())
        if peak > 0.99:
            y *= 0.99 / peak
        sf.write(out, y, sr, subtype="PCM_16")
    import media_lab as ml
    _say(progress, 100, "✅ ਰਿਆਜ਼ ਵਾਲੀ ਫਾਈਲ ਤਿਆਰ")
    return {"file": out, "speed": speed, "semitones": semitones, "engine": used, "start": start, "end": end,
            "duration": ml.probe(out)["duration"]}


# ═════════════════════════════════════════════════════════════════════════════
#  ⚡ ਲਾਈਵ ਰਿਆਜ਼ — ਰਫ਼ਤਾਰ ਚੱਲਦੇ ਗੀਤ ਵਿੱਚ ਹੀ (Qt ਦਾ pitch compensation), ਸੁਰ/click ਲਈ ਇੱਕ ਵਾਰ ਪੂਰਾ ਗੀਤ
# ═════════════════════════════════════════════════════════════════════════════
CACHE = amrit_paths.ROOT / "media_library" / "_cache" / "practice"


def live_base(src, semitones=0, click_beats=None, bpb=4, click_db=-4.0, progress=None):
    """
    The file the live player plays: the WHOLE song at normal speed, in the chosen key, with the click mixed in.
    Speed is then changed live by the player (Qt keeps the pitch), so moving the speed slider needs no render.
    Nothing to change (0 semitones, no click) → the original file itself. Results are cached per song+key+click,
    so going back to a key you already used is instant. Returns {"file", "semitones", "click", "engine", "cached"}.
    """
    src = str(src)
    semitones = int(round(float(semitones or 0)))
    click = bool(click_beats is not None and len(click_beats))
    if semitones == 0 and not click:
        return {"file": src, "semitones": 0, "click": False, "engine": "copy", "cached": True}
    st = os.stat(src)
    import hashlib
    key = hashlib.sha1(f"{os.path.abspath(src)}|{st.st_size}|{int(st.st_mtime)}|{bpb}|{click_db}".encode()).hexdigest()[:10]
    stem = re.sub(r"[^\w਀-੿-]+", "_", Path(src).stem)[:30]
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{stem}_{key}_{semitones:+d}st{'_click' if click else ''}.wav"
    if out.exists() and out.stat().st_size > 1000:
        return {"file": str(out), "semitones": semitones, "click": click, "engine": "cache", "cached": True}
    tmp = str(out) + ".part.wav"
    r = render(src, 1.0, semitones, None, None, click_beats=click_beats if click else None, bpb=bpb,
               click_db=click_db, out=tmp, progress=progress)
    os.replace(tmp, out)
    return {"file": str(out), "semitones": semitones, "click": click, "engine": r["engine"], "cached": False}


def envelope(path, n=1600, sr=8000):
    """The song's shape for the parts bar: n peaks between 0 and 1 (gentle curve so quiet parts still show)."""
    cmd = [FFMPEG, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError(r.stderr.decode("utf-8", "ignore")[-300:] or "ffmpeg")
    y = np.abs(np.frombuffer(r.stdout, np.float32))
    n = int(max(16, min(n, len(y))))
    edges = np.linspace(0, len(y), n + 1).astype(int)
    pk = np.maximum.reduceat(y, edges[:-1]) if len(y) else np.zeros(n)
    top = float(np.percentile(pk, 99)) or 1.0
    return np.clip(pk / top, 0, 1) ** 0.7


def _labels_from_graph(Csync, Msync, k=None, seed=0):
    """McFee & Ellis (2014) Laplacian structural segmentation (as in the librosa docs) → one cluster per beat."""
    import scipy.ndimage
    import scipy.linalg
    import scipy.sparse.csgraph
    from scipy.cluster.vq import kmeans2
    import librosa
    R = librosa.segment.recurrence_matrix(Csync, width=3, mode="affinity", sym=True)
    Rf = librosa.segment.timelag_filter(scipy.ndimage.median_filter)(R, size=(1, 7))
    pd = np.sum(np.diff(Msync, axis=1) ** 2, axis=0)
    sigma = np.median(pd) + 1e-9
    ps = np.exp(-pd / sigma)
    Rp = np.diag(ps, k=1) + np.diag(ps, k=-1)
    dp, dr = Rp.sum(axis=1), Rf.sum(axis=1)
    mu = dp.dot(dp + dr) / (np.sum((dp + dr) ** 2) + 1e-9)
    A = mu * Rf + (1 - mu) * Rp
    Lap = scipy.sparse.csgraph.laplacian(A, normed=True)
    evals, evecs = scipy.linalg.eigh(Lap)
    evecs = scipy.ndimage.median_filter(evecs, size=(9, 1))
    if k is None:                                           # ਸਭ ਤੋਂ ਵੱਡਾ eigen-gap → ਕਿੰਨੇ ਕਿਸਮ ਦੇ ਹਿੱਸੇ
        gaps = np.diff(evals[:9])
        k = int(np.clip(np.argmax(gaps[1:]) + 2, 2, 8))
    Cn = np.cumsum(evecs ** 2, axis=1) ** 0.5
    X = evecs[:, :k] / (Cn[:, k - 1:k] + 1e-9)
    rng = np.random.default_rng(seed)
    best, lab = None, None
    for _ in range(6):                                      # kmeans ਕੁਝ ਵਾਰ, ਸਭ ਤੋਂ ਘੱਟ ਖਿੰਡਾਅ ਵਾਲਾ
        cent, l_ = kmeans2(X, k, minit="++", seed=int(rng.integers(1 << 30)))
        inertia = float(np.sum((X - cent[l_]) ** 2))
        if best is None or inertia < best:
            best, lab = inertia, l_
    return lab, k


def sections(path=None, y=None, sr=22050, progress=None, min_part=8.0):
    """
    Song parts with repeats labelled alike (A B A B C …): beat-synchronous chords (CQT) give a recurrence
    graph, timbre (MFCC) links neighbouring beats, spectral clustering groups beats that repeat.
    Method: McFee & Ellis, "Analyzing song structure with spectral clustering" (ISMIR 2014).
    Returns [{"start", "end", "label", "name"}].
    """
    import librosa
    import chords as ch
    if y is None:
        _say(progress, 5, "📂 ਗੀਤ ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ…")
        y = ch.load(path, sr)
    dur = len(y) / sr
    if dur < 2 * min_part:
        return [{"start": 0.0, "end": round(dur, 2), "label": "A", "name": "ਹਿੱਸਾ A"}]
    _say(progress, 20, "🧩 ਗੀਤ ਦੇ ਹਿੱਸੇ ਲੱਭ ਰਿਹਾ ਹਾਂ…")
    hop = 512
    Cq = librosa.amplitude_to_db(np.abs(librosa.cqt(y=y, sr=sr, hop_length=hop, bins_per_octave=36, n_bins=6 * 36)),
                                 ref=np.max)
    try:
        _, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop, trim=False, units="frames")
    except Exception:
        beats = np.array([], int)
    if len(beats) < 16:
        beats = np.arange(0, Cq.shape[1], int(0.5 * sr / hop))
    beats = librosa.util.fix_frames(beats, x_min=0)
    Csync = librosa.util.sync(Cq, beats, aggregate=np.median)
    Msync = librosa.util.sync(librosa.feature.mfcc(y=y, sr=sr, hop_length=hop), beats)
    _say(progress, 60, "🔤 ਦੁਹਰਾਏ ਹਿੱਸੇ ਲੱਭ ਰਿਹਾ ਹਾਂ…")
    bt = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
    bt = np.append(bt, dur)

    def runs_of(lab):
        rr = []
        for i, l_ in enumerate(lab):                        # ਲਗਾਤਾਰ ਇੱਕੋ ਕਿਸਮ ਦੀਆਂ beats → ਇੱਕ ਹਿੱਸਾ
            a, b = float(bt[i]), float(bt[min(i + 1, len(bt) - 1)])
            if rr and rr[-1][2] == l_:
                rr[-1][1] = b
            else:
                rr.append([a, b, int(l_)])
        return rr

    # ਸਭ ਤੋਂ ਬਰੀਕ ਪੱਧਰ ਜਿਸ ਵਿੱਚ ਕੋਈ ਹਿੱਸਾ min_part ਤੋਂ ਛੋਟਾ ਨਹੀਂ (ਪਹਿਲਾ/ਆਖ਼ਰੀ ਛੱਡ ਕੇ)
    runs = runs_of(_labels_from_graph(Csync, Msync, k=2)[0])
    for k in range(3, 9):
        if Csync.shape[1] < 4 * k:
            break
        rr = runs_of(_labels_from_graph(Csync, Msync, k=k)[0])
        if any(r[1] - r[0] < min_part for r in rr[1:-1]):
            break
        runs = rr
    kept = []
    for r in runs:                                          # ਛੋਟੇ ਟੁਕੜੇ ਗੁਆਂਢੀ ਨਾਲ
        if kept and r[1] - r[0] < min_part:
            kept[-1][1] = r[1]
        else:
            kept.append(list(r))
    if len(kept) > 1 and kept[0][1] - kept[0][0] < min_part:
        kept[1][0] = kept[0][0]
        kept = kept[1:]
    out, letters = [], {}
    for a, b, l_ in kept:
        letters.setdefault(l_, chr(ord("A") + len(letters)) if len(letters) < 26 else "Z")
        L_ = letters[l_]
        if out and out[-1]["label"] == L_:
            out[-1]["end"] = round(b, 2)
        else:
            out.append({"start": round(a, 2), "end": round(b, 2), "label": L_, "name": f"ਹਿੱਸਾ {L_}"})
    out[0]["start"], out[-1]["end"] = 0.0, round(dur, 2)
    _say(progress, 100, f"✅ {len(out)} ਹਿੱਸੇ: " + " ".join(s["label"] for s in out))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(0)
    r = render(a[0], float(a[1]) if len(a) > 1 else 0.8, float(a[2]) if len(a) > 2 else 0,
               progress=lambda p, m: print(f"[{p:3d}%] {m}"))
    print(r)
    print(sections(a[0]))
