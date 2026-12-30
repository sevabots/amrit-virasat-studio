# -*- coding: utf-8 -*-
"""
test_song_tools.py — 🎸 Song Tools engines, measured (chords & key, synced lyrics, edit by text)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Made-up songs with a known answer (tools/fake_song.py): chord accuracy is measured every 50 ms,
cut files are checked by listening for which "word" pitches are left, LRC files are read back.
Speech-to-text is replaced by a stand-in with known word times (real models need downloads);
the real Whisper code path is driven with a fake faster_whisper module, in-process and as a worker.
Nothing is written to your media_library.

    .venv/bin/python tools/test_song_tools.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
sys.path.insert(0, str(_R / "tools"))
import amrit_paths  # noqa: E402,F401

import numpy as np                 # noqa: E402
import soundfile as sf             # noqa: E402

import chords as ch                # noqa: E402
import fake_song as fs             # noqa: E402
import lyrics_sync as ls           # noqa: E402
import media_lab as ml             # noqa: E402
import text_edit as te             # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="songtools_"))
ch.OUT_DIR = ls.OUT_DIR = te.OUT_DIR = TMP / "out"
ls.CACHE = TMP / "cache"
te.DOCS = TMP / "cache" / "text_edits"
OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def dur(path):
    return ml.probe(path)["duration"]


def tone_level(y, sr, hz, a, b):
    """Strength of one pitch between a and b seconds (0..1-ish)."""
    seg = y[int(a * sr):int(b * sr)]
    if len(seg) < 64:
        return 0.0
    t = np.arange(len(seg)) / sr
    return float(abs(np.dot(seg, np.exp(-2j * np.pi * hz * t))) * 2 / len(seg))


t0 = time.time()
# ═════════════════════════════════════════════════════════════════════════════
print("\n🎸 1. ਕੌਰਡ ਅਤੇ ਸੁਰ (chords & key)")
CASES = [
    ("D major (I-V-vi-IV)", [("D", 4), ("A", 4), ("Bm", 4), ("G", 4)] * 2 + [("D", 4)], 96, 0, (2, "major")),
    ("A minor (i-iv-V)", [("Am", 4), ("Dm", 4), ("E", 4), ("Am", 4)] * 2, 100, 0, (9, "minor")),
    ("C with G7, harmonium +35 cents", [("C", 4), ("F", 4), ("G7", 4), ("C", 4), ("Am", 4), ("F", 4), ("G", 4),
                                        ("C", 4)], 88, 35, (0, "major")),
    ("G slow, -20 cents", [("G", 8), ("C", 8), ("D", 8), ("G", 8)], 64, -20, (7, "major")),
    ("Eb (flat key)", [("Eb", 4), ("Ab", 4), ("Bb", 4), ("Eb", 4), ("Cm", 4), ("Ab", 4), ("Bb", 4), ("Eb", 4)], 110, 0,
     (3, "major")),
]
results = {}
for name, prog, bpm, cents, (tonic, mode) in CASES:
    y, truth = fs.song(prog, bpm=bpm, cents=cents)
    r = ch.analyze(y=y, title=name)
    acc = fs.accuracy(r, truth)
    results[name] = (r, truth, y)
    check(acc >= 0.85, f"{name}: chords right {acc:.0%} of the time (≥ 85%)")
    check((r["key"]["tonic"], r["key"]["mode"]) == (tonic, mode), f"{name}: key = {r['key']['name']}")
r_full = ch.analyze(y=results["C with G7, harmonium +35 cents"][2], vocab="full")
check(any(c["root"] == 7 and c["quality"] == "7" for c in r_full["chords"]), "'full' chords: G7 found as G7")
check(not any(c["quality"] == "7" for c in r_full["chords"] if c["root"] != 7), "'full' chords: no made-up 7ths")
y2, t2 = fs.song([("C", 4), ("Csus4", 2), ("C", 2), ("Fmaj7", 4), ("Bdim", 4), ("Am7", 4), ("G", 4)], bpm=90)
r2 = ch.analyze(y=y2, vocab="full")
check(fs.accuracy(r2, t2, family=False) >= 0.8, f"colour chords (sus4, maj7, dim, m7) exact {fs.accuracy(r2, t2, family=False):.0%}")

# ਤਾਨਪੁਰਾ ਵਰਗਾ ਉੱਚਾ ਡਰੋਨ (Sa + Pa ਹਰ ਵੇਲੇ)
sr = ch.SR
yd, td = fs.song([("D", 4), ("G", 4), ("A", 4), ("D", 4), ("Bm", 4), ("G", 4), ("A", 4), ("D", 4)], bpm=92)
n = len(yd)
drone = 0.5 * (fs._tone(fs._hz(50), n, sr) + 0.8 * fs._tone(fs._hz(45), n, sr)) / 4
noise = 0.03 * np.random.default_rng(0).standard_normal(n)
rd = ch.analyze(y=(yd + drone + noise).astype(np.float32))
check(fs.accuracy(rd, td) >= 0.85, f"loud tanpura drone + noise: chords right {fs.accuracy(rd, td):.0%}")
check(rd["sa"] == 2 and rd["sa_from"] == "drone", f"Sa found from the drone: {ch.note_name(rd['sa'])} ({rd['sa_from']})")
check(results["D major (I-V-vi-IV)"][0]["sa_from"] == "key" and not results["C with G7, harmonium +35 cents"][0]["drone"],
      "no drone in a song without one (Sa from the key)")
yg, _ = fs.song([("G", 4), ("C", 4), ("D", 4), ("G", 4)] * 2, bpm=92)
n = len(yg)
rg = ch.analyze(y=(yg + 0.3 * (fs._tone(fs._hz(55), n, sr) + 0.8 * fs._tone(fs._hz(48), n, sr)) / 4).astype(np.float32))
check(rg["sa"] == 7 and rg["sa_from"] == "drone", f"Sa–Ma tanpura (G + C) in G → Sa = {ch.note_name(rg['sa'])}")

# ਰਾਗ ਵਰਗਾ: ਸਿਰਫ਼ ਡਰੋਨ + ਧੁਨ (ਕੌਰਡ ਬਦਲਦੇ ਨਹੀਂ)
n = sr * 16
tt = np.arange(n) / sr
mel = np.zeros(n)
rng = np.random.default_rng(2)
for k in range(32):
    m = 62 + [0, 2, 4, 5, 7, 9, 11, 12][rng.integers(8)]
    a, mm = int(k * 0.5 * sr), int(0.45 * sr)
    mel[a:a + mm] += 0.15 * np.sin(2 * np.pi * fs._hz(m) * tt[:mm])
rr = ch.analyze(y=(0.4 * (fs._tone(fs._hz(50), n, sr) + 0.8 * fs._tone(fs._hz(45), n, sr)) / 4 + mel).astype(np.float32))
main = max(rr["chords"], key=lambda c: c["end"] - c["start"])
share = sum(c["end"] - c["start"] for c in rr["chords"] if (c["root"], c["quality"]) == (main["root"], main["quality"])) / rr["duration"]
check(rr["sa"] == 2 and main["root"] == 2 and share > 0.7, f"raag-like drone music: Sa chord {share:.0%} of the time (no fake changes)")

# ਨਾਮ, ਸਰਗਮ, Roman, transpose
rD = results["D major (I-V-vi-IV)"][0]
rows = ch.describe(rD)
names = [x["name"] for x in rows]
check(names[:4] == ["D", "A", "Bm", "G"], f"names {names[:4]}")
check([x["sargam"] for x in rows[:4]] == ["S", "P", "D", "m"], f"sargam {[x['sargam'] for x in rows[:4]]} (D=S, A=P, Bm=D, G=m)")
check([x["roman"] for x in rows[:4]] == ["I", "V", "vi", "IV"], f"roman {[x['roman'] for x in rows[:4]]}")
rEb = results["Eb (flat key)"][0]
check({x["name"] for x in ch.describe(rEb)} >= {"Eb", "Ab", "Bb", "Cm"}, "flat key spelled with flats (Eb Ab Bb Cm)")
up = ch.transpose(rD, 2)
check([x["name"] for x in ch.describe(up)][:4] == ["E", "B", "C#m", "A"] and up["key"]["name"] == "E major",
      f"transpose +2 → {[x['name'] for x in ch.describe(up)][:4]}, {up['key']['name']}")
check([x["sargam"] for x in ch.describe(up)][:4] == ["S", "P", "D", "m"], "transpose keeps sargam (Sa moves too)")
back = ch.transpose(up, -2)
check([c["root"] for c in back["chords"]] == [c["root"] for c in rD["chords"]] and back["transposed"] == 0, "transpose back = original")

# ਫਾਈਲਾਂ
chart = ch.chart_text(rD)
bar_lines = [ln for ln in chart.splitlines() if ln.startswith("[")]
sg_lines = [ln for ln in chart.splitlines() if ln.startswith(" " * 9 + "|")]
check(len(bar_lines) >= 2 and len(sg_lines) == len(bar_lines), f"chart: {len(bar_lines)} bar lines with sargam under them")
check(all([i for i, c in enumerate(a) if c == "|"] == [i for i, c in enumerate(b) if c == "|"]
          for a, b in zip(bar_lines, sg_lines)), "chart: sargam line lines up with the bars")
check("Key: D major" in chart and "Bm (D, vi)" in chart, "chart: key + chords used (Bm = D, vi)")
cells = [c.strip() for ln in bar_lines for c in ln.split("|")[1:-1]]
check(cells[:5] == ["D", "A", "Bm", "G", "D"], f"chart: one chord per bar, bars on the chord changes {cells[:5]}")
y_li, t_li = fs.song([("C", 4), ("F", 2), ("G", 2), ("Am", 4), ("F", 4)], bpm=120, lead_in=1.3)
r_li = ch.analyze(y=y_li)
cells = [c.strip() for ln in ch.chart_text(r_li).splitlines() if ln.startswith("[") for c in ln.split("|")[1:-1]]
check(cells[:5] == ["N", "C", "F G", "Am", "F"], f"chart: intro bar, two chords in one bar {cells[:5]}")
check(not any(c["root"] >= 0 and c["end"] <= 1.2 for c in r_li["chords"]), "silent intro = no chord (N)")
lab = ch.read_lab(ch.lab_text(rD))
check(len(lab) == len(rD["chords"]) and lab[2][2] == "B:min", f".lab: {len(lab)} rows, Harte labels ({lab[2][2]})")
files = ch.save_all(rD, TMP / "out" / "d_major")
check(all(Path(p).exists() for p in files.values()) and set(files) == {"txt", "json", "lab", "mid"}, "save_all: txt json lab mid")
try:
    import mido
    mf = mido.MidiFile(files["mid"])
    ons = [m for m in mf.tracks[0] if m.type == "note_on" and m.velocity > 0]
    expect = sum(1 + len(ch.QUALITIES[c["quality"]][0]) for c in rD["chords"] if c["root"] >= 0)
    check(len(ons) == expect and min(m.note for m in ons) == 36 + 2, f"MIDI chord track: {len(ons)} notes, bass D2")
except ImportError:
    check(open(files["mid"], "rb").read(4) == b"MThd", "MIDI file header")
lines = [{"start": 0.0, "end": 2.5, "text": "ਤੇਰੇ ਬਿਨਾ ਦਿਲ ਨਹੀਂ"}, {"start": 2.5, "end": 5.0, "text": "ਲੱਗਦਾ ਸੋਹਣਿਆ ਵੇ"},
         {"start": 5.0, "end": 7.5, "text": "ਚੰਨ ਵਰਗਾ ਮੁਖੜਾ"}]
cho = ch.chordpro(rD, lines, "ਟੈਸਟ")
check("{key: D major}" in cho and "[D]ਤੇਰੇ" in cho and "[A]ਲੱਗਦਾ" in cho and "[Bm]ਚੰਨ" in cho, "ChordPro: chords inside the lyric lines")

# ਫਾਈਲ ਤੋਂ (wav ਅਤੇ ਵੀਡੀਓ)
wav = TMP / "song.wav"
sf.write(str(wav), results["A minor (i-iv-V)"][2], ch.SR)
mp4 = TMP / "song.mp4"
subprocess.run([ml.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:r=10", "-i", str(wav),
                "-shortest", "-c:v", "libx264", "-c:a", "aac", str(mp4)], check=True)
rf = ch.analyze(str(mp4))
check(rf["key"]["name"] == "A minor" and fs.accuracy(rf, results["A minor (i-iv-V)"][1]) >= 0.85,
      f"from a video file: {rf['key']['name']}, {fs.accuracy(rf, results['A minor (i-iv-V)'][1]):.0%}")
check(rf["title"] == "song" and rf["duration"] > 18, "title + duration from the file")

# ═════════════════════════════════════════════════════════════════════════════
print("\n🎤 2. ਨਾਲ ਚੱਲਦੇ ਬੋਲ (synced lyrics)")
pl = ls.parse_lyrics("[Chorus]\nਤੇਰੇ ਬਿਨਾ ਦਿਲ ਨਹੀਂ (x2)\n\n(ਅੰਤਰਾ)\nਚੰਨ ਵਰਗਾ ਮੁਖੜਾ\nਸੋਹਣਿਆ ਵੇ ×3\n")
check([x["text"] for x in pl] == ["ਤੇਰੇ ਬਿਨਾ ਦਿਲ ਨਹੀਂ"] * 2 + ["ਚੰਨ ਵਰਗਾ ਮੁਖੜਾ"] + ["ਸੋਹਣਿਆ ਵੇ"] * 3,
      "lyrics: tags dropped, 'x2'/'×3' repeated, blank lines ignored")
check(ls.norm("तेरे") == ls.norm("ਤੇਰੇ"), "matching: Devanagari तेरे = Gurmukhi ਤੇਰੇ")
check(ls.norm("ਸ਼ਾਮ") == ls.norm("ਸਾਮ") and ls.norm("ਲੱਗਦਾ") == ls.norm("ਲਗਦਾ") and ls.norm("ਨਹੀਂ") == ls.norm("ਨਹੀ"),
      "matching: nukta / adhak / bindi differences ignored")
check(ls.similarity(ls.norm("ਸੋਹਣਿਆ"), ls.norm("ਸੋਹਣੀਆ")) >= 0.5 > ls.similarity(ls.norm("ਸੋਹਣਿਆ"), ls.norm("ਚੰਨ")),
      "matching: close spelling ≥ 0.5, different word < 0.5")

LYR = ["ਤੇਰੇ ਬਿਨਾ ਦਿਲ ਨਹੀਂ ਲੱਗਦਾ", "ਚੰਨ ਵਰਗਾ ਮੁਖੜਾ ਤੇਰਾ", "ਸੋਹਣਿਆ ਵੇ ਮੇਰੇ ਹਾਣੀਆ", "ਦੂਰ ਨਾ ਜਾਈਂ ਕਦੇ",
       "ਯਾਦ ਤੇਰੀ ਆਉਂਦੀ ਏ", "ਰਾਤਾਂ ਲੰਮੀਆਂ ਹੋਈਆਂ", "ਅੱਖੀਆਂ ਉਡੀਕਦੀਆਂ ਰਹਿਣ", "ਮੁੜ ਆ ਵੇ ਮਾਹੀਆ"]


def sung(lines, start=6.0, wd=0.42, gap=0.12, line_gap=1.4, solo_after=None, solo=20.0):
    """Known word timings for these lyric lines (a solo after line `solo_after`)."""
    out, starts, t = [], [], start
    for li, ln in enumerate(lines):
        starts.append(round(t, 3))
        for w in ln.split():
            out.append({"start": round(t, 3), "end": round(t + wd, 3), "word": w})
            t += wd + gap
        t += line_gap + (solo if solo_after is not None and li == solo_after else 0.0)
    return out, starts


words, starts = sung(LYR)
al, matched = ls.align([{"text": x} for x in LYR], words, 60.0)
check(matched == 1.0 and max(abs(a["start"] - s) for a, s in zip(al, starts)) < 0.01, "align: exact words → exact line times")
noisy = []
rng = np.random.default_rng(5)
for i, w in enumerate(words):
    if i % 10 == 3:
        continue                                   # ਸੁਣਿਆ ਨਹੀਂ
    w = dict(w)
    if i % 4 == 1:
        w["word"] = ["ਕਿਹਾ", "ਸੀ", "ਹੈ", "ਜੀ"][i % 4]          # ਗ਼ਲਤ ਸੁਣਿਆ
    elif i % 5 == 2:
        w["word"] = ml.dev_to_gurmukhi(w["word"]) if False else w["word"].replace("ੀ", "ਿ")   # ਲਗਾਂ ਵਿੱਚ ਫ਼ਰਕ
    w["start"] = round(w["start"] + rng.uniform(-0.08, 0.08), 3)
    noisy.append(w)
noisy = [{"start": 1.0, "end": 1.3, "word": "ਸੰਗੀਤ"}, {"start": 2.0, "end": 2.4, "word": "ਹਾਂ"}] + noisy + \
    [{"start": 58.0, "end": 58.4, "word": "ਧੰਨਵਾਦ"}]
al, matched = ls.align([{"text": x} for x in LYR], noisy, 60.0)
err = [abs(a["start"] - s) for a, s in zip(al, starts)]
check(matched >= 0.6 and float(np.median(err)) < 0.1 and max(err) < 0.3,
      f"align: noisy recogniser (wrong/missing/extra words) → {matched:.0%} matched, median error {np.median(err):.2f}s, max {max(err):.2f}s")
check(all(a["start"] <= b["start"] for a, b in zip(al[:-1], al[1:])), "align: lines stay in order")
words2, starts2 = sung(LYR, solo_after=3)
drop_line = {i for i, w in enumerate(words2) if w["start"] >= starts2[4] and w["start"] < starts2[5]}
w2 = [w for i, w in enumerate(words2) if i not in drop_line]   # ਸੋਲੋ ਤੋਂ ਬਾਅਦ ਵਾਲੀ ਲਾਈਨ ਬਿਲਕੁਲ ਨਹੀਂ ਸੁਣੀ
al2, _ = ls.align([{"text": x} for x in LYR], w2, 90.0)
check(abs(al2[4]["start"] - starts2[4]) < 2.5 and al2[4]["start"] > starts2[4] - 2.5,
      f"align: unheard line after a 20 s solo placed near its real time ({al2[4]['start']:.1f}s vs {starts2[4]:.1f}s)")
check(al2[3]["end"] < starts2[3] + 6, "align: line before the solo does not stretch over the solo")

sp = ls.spread([{"text": x} for x in LYR], 60.0, [(5.0, 25.0), (35.0, 55.0)])
check(all(5.0 <= ln["start"] < 55.0 and not (25.0 < ln["start"] < 35.0) for ln in sp) and
      all(a["start"] < b["start"] for a, b in zip(sp[:-1], sp[1:])), "no-AI spread: lines only where a voice is heard, in order")
tp = ls.apply_taps([{"text": x} for x in LYR], [4.0, 9.5, 15.25], 60.0)
check([x["start"] for x in tp[:3]] == [4.0, 9.5, 15.25] and tp[0]["end"] == 9.5 and len(tp) == len(LYR) and
      tp[3]["start"] > 15.25, "tap: tapped lines exact, the rest spread after")
ls.shift(tp, 1.0)
check(tp[0]["start"] == 5.0 and tp[1]["start"] == 10.5, "shift all lines by +1 s")
ls.shift(tp, -0.25, 1)
check(tp[1]["start"] == 10.25 and tp[0]["start"] == 5.0, "nudge one line by -0.25 s")

lrc = ls.to_lrc(al, title="ਟੈਸਟ ਗੀਤ", artist="ਗਾਇਕ", duration=60.0)
back = ls.parse_lrc(lrc)
check(back["meta"].get("ti") == "ਟੈਸਟ ਗੀਤ" and back["meta"].get("ar") == "ਗਾਇਕ" and back["meta"].get("length") == "01:00",
      "LRC tags (title, artist, length)")
check([x["text"] for x in back["lines"]] == LYR and max(abs(a["start"] - b["start"]) for a, b in zip(al, back["lines"])) <= 0.006,
      "LRC write → read: same lines, same times (10 ms)")
el = ls.parse_lrc(ls.to_lrc(al, enhanced=True))
check(len(el["lines"][0]["words"]) == len(LYR[0].split()) and
      abs(el["lines"][0]["words"][2]["start"] - al[0]["words"][2]["start"]) <= 0.006, "enhanced LRC: word times read back")
mx = ls.parse_lrc("[ti:x]\n[offset:+500]\n[00:10.00][00:30.00]ਕੋਰਸ ਦੀ ਲਾਈਨ\n[00:20.50]ਅੰਤਰਾ\n")
check([(x["start"], x["text"]) for x in mx["lines"]] == [(9.5, "ਕੋਰਸ ਦੀ ਲਾਈਨ"), (20.0, "ਅੰਤਰਾ"), (29.5, "ਕੋਰਸ ਦੀ ਲਾਈਨ")],
      "LRC: repeated stamps + [offset:+500] understood")
check(ls.parse_lyrics(lrc)[0].get("start") is not None, "pasting an .lrc keeps its times")
srt = ls.to_srt(al, str(TMP / "x.srt"))
rs = ml.read_srt(srt)
check(len(rs) == len(LYR) and abs(rs[1]["start"] - al[1]["start"]) < 0.002, "SRT written and read back")
check(ls.to_vtt(al).startswith("WEBVTT") and " --> " in ls.to_vtt(al), "VTT")

# ਪੂਰਾ ਕੰਮ: ਨਕਲੀ ਆਵਾਜ਼→ਲਿਖਤ ਨਾਲ
yw, tw = fs.word_track([w for ln in LYR for w in ln.split()], sr=16000)
song_wav = TMP / "voice.wav"
sf.write(str(song_wav), yw, 16000)
truth_words = tw
fake = fs.FakeWords(truth_words, jitter=0.03, swap={2: "ਦਿਲੋਂ", 9: "ਤੇਰੀ"}, drop=[5])
ls.TRANSCRIBER = fake
res = ls.sync(str(song_wav), "\n".join(LYR), "pa")
starts_t = []
k = 0
for ln in LYR:
    starts_t.append(truth_words[k]["start"])
    k += len(ln.split())
errs = [abs(a["start"] - s) for a, s in zip(res["lines"], starts_t)]
check(res["mode"] == "aligned" and res["matched"] >= 0.85 and float(np.median(errs)) < 0.05 and max(errs) < 0.3,
      f"sync(): aligned, {res['matched']:.0%} matched, line error median {np.median(errs):.2f}s max {max(errs):.2f}s")
check(all(ln["text"] == x for ln, x in zip(res["lines"], LYR)), "sync(): your lyrics are kept exactly as written")
fz = ls.sync(str(song_wav), "", "pa")
check(fz["mode"] == "transcribed" and len(fz["lines"]) >= 3 and abs(fz["lines"][0]["start"] - truth_words[0]["start"]) < 0.05,
      f"sync() without lyrics: recogniser writes {len(fz['lines'])} lines")
fn = ls.sync(str(song_wav), "\n".join(LYR), "pa", engine="none")
check(fn["mode"] == "spread" and fn["lines"][0]["start"] >= 0.3 and fn["lines"][-1]["start"] < truth_words[-1]["end"],
      "sync() no-AI: lines spread over the heard parts")
wrong = ls.sync(str(song_wav), "ਬਿਲਕੁਲ ਹੋਰ ਗੀਤ\nਜਿਸ ਦੇ ਸ਼ਬਦ\nਮੇਲ ਨਹੀਂ ਖਾਂਦੇ", "pa")
check(wrong["mode"] == "spread" and "ਘੱਟ ਮਿਲੇ" in wrong["note"], "sync(): lyrics of another song → says so, falls back")


def broken(*a, **k):
    raise RuntimeError("no engine")


ls.TRANSCRIBER = broken
fb = ls.sync(str(song_wav), "\n".join(LYR), "pa")
check(fb["mode"] == "spread" and "ਨਹੀਂ ਚੱਲੀ" in fb["note"], "sync(): no speech-to-text installed → rough times + clear note")
ls.TRANSCRIBER = None
calls = []
real_tw = ml.transcribe_words
ml.transcribe_words = lambda *a, **k: calls.append(1) or fake(*a, **k)
ls.word_times(str(song_wav), "pa")
ls.word_times(str(song_wav), "pa")
ml.transcribe_words = real_tw
check(len(calls) == 1, "word times are cached (the same song is only listened to once)")
files = ls.save(res, TMP / "out" / "lyr", title="ਟੈਸਟ")
check(set(files) == {"lrc", "elrc", "srt", "vtt", "json"} and all(Path(p).exists() for p in files.values()),
      "save(): .lrc + word .lrc + .srt + .vtt + .json")
t1 = time.time()
vid = ls.lyric_video(res, str(song_wav), title="ਟੈਸਟ ਗੀਤ", size="hd720")
check(Path(vid).exists() and abs(dur(vid) - dur(str(song_wav))) < 0.3 and ml.probe(vid)["has_video"],
      f"lyric video made ({time.time() - t1:.0f}s)")

# Whisper ਦਾ ਅਸਲ ਰਾਹ, ਨਕਲੀ faster_whisper ਨਾਲ (ਸ਼ਬਦਾਂ ਦਾ ਸਮਾਂ + ਦੇਵਨਾਗਰੀ→ਗੁਰਮੁਖੀ)
FAKE_FW = '''
class _W:
    def __init__(s, a, b, w, p): s.start, s.end, s.word, s.probability = a, b, w, p
class _S:
    def __init__(s, a, b, t, ws): s.start, s.end, s.text, s.words = a, b, t, ws
class _I:
    language = "pa"
class WhisperModel:
    def __init__(self, *a, **k): pass
    def transcribe(self, y, language=None, beam_size=5, vad_filter=True, word_timestamps=False):
        ws = [_W(0.5, 0.9, " तेरे", 0.9), _W(1.0, 1.4, " बिना", 0.8)] if word_timestamps else None
        open(__file__ + ".args", "w").write(f"{vad_filter},{word_timestamps}")
        return iter([_S(0.5, 1.4, " तेरे बिना", ws)]), _I()
'''
fwdir = TMP / "fakefw" / "faster_whisper"
fwdir.mkdir(parents=True)
(fwdir / "__init__.py").write_text(FAKE_FW)
sys.path.insert(0, str(fwdir.parent))
real_eng = ml.stt_engines
ml.stt_engines = lambda: [("whisper", sys.executable)]
r = ml.transcribe_words(str(song_wav), "pa", vad=False)
args = (fwdir / "__init__.py.args").read_text()
check([w["word"] for w in r["words"]] == ["ਤੇਰੇ", "ਬਿਨਾ"] and r["words"][1]["start"] == 1.0 and not r["estimated"],
      "Whisper path: word times kept, Devanagari → Gurmukhi")
check(args == "False,True", "Whisper path: word_timestamps on, speech-filter off for songs")
ml.stt_engines = lambda: [("whisper", "/usr/bin/false-python")]
env = dict(os.environ, PYTHONPATH=str(fwdir.parent) + os.pathsep + os.environ.get("PYTHONPATH", ""))
p = subprocess.run([sys.executable, str(Path(ml.__file__)), "--whisper-worker", str(song_wav), "pa", "tiny", "words", "novad"],
                   capture_output=True, text=True, env=env)
import json as _json
dw = _json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else {}
check(dw.get("segments") and dw["segments"][0]["words"][0]["word"] == "ਤੇਰੇ",
      "Whisper worker (other Python): word times come back")
ml.stt_engines = real_eng
sw = ml._spread_words("ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ", 10.0, 14.0, [(10.0, 11.0), (13.0, 14.0)])
check(len(sw) == 4 and all(10.0 <= w["start"] <= 14.0 and not (11.05 < w["start"] < 12.95) for w in sw),
      "IndicConformer word times: spread only over the voiced parts")

# ═════════════════════════════════════════════════════════════════════════════
print("\n✂️ 3. ਲਿਖਤ ਨਾਲ ਕੱਟੋ (edit by text)")
TALK = ["ਅੱਜ", "ਅਸੀਂ", "ਅ", "ਗੱਲ", "ਕਰਾਂਗੇ", "ਮੈਂ", "ਮੈਂ", "ਪੰਜਾਬੀ", "um", "ਸੰਗੀਤ", "ਬਾਰੇ", "ਅਤੇ", "ਵਿਰਾਸਤ", "ਬਾਰੇ"]
SR16 = 16000
yt, tt_ = fs.word_track(TALK, sr=SR16, pauses={9: 3.0})
talk = TMP / "talk.wav"
sf.write(str(talk), yt, SR16)
ls.TRANSCRIBER = fs.FakeWords(tt_)
doc = te.transcribe(str(talk), "pa")
check(len(doc["words"]) == len(TALK) and doc["duration"] > 10, f"transcript: {len(doc['words'])} words with times")
nf = te.mark_fillers(doc)
check(nf == 2 and doc["words"][2]["del"] and doc["words"][8]["del"], "🧹 fillers marked: 'ਅ' and 'um'")
check(not te.is_filler("ਹਾਂ") and not te.is_filler("ਆ") and te.is_filler("ummm") and te.is_filler("ਉਂ"),
      "filler list is careful (ਹਾਂ / ਆ are real words)")
nr = te.mark_repeats(doc)
check(nr == 1 and doc["words"][5]["del"] and not doc["words"][6]["del"], "🔁 repeat 'ਮੈਂ ਮੈਂ' → first one marked")
check(te.find(doc, "ਵਿਰਾਸਤ ਬਾਰੇ") == [[12, 13]], "find words")
te.set_deleted(doc, [12])
W = doc["words"]
cl = te.cuts(doc)
c_vir = next(c for c in cl if c[0] < W[12]["start"] < c[1])
check(abs(c_vir[0] - (W[11]["end"] + W[12]["start"]) / 2) < 0.002 and abs(c_vir[1] - (W[12]["end"] + W[13]["start"]) / 2) < 0.002,
      "a removed word is cut in the middle of the pauses around it")
st = te.stats(doc)
check(st["words_removed"] == 4 and abs(st["new_duration"] - (doc["duration"] - st["removed_s"])) < 1e-6, f"stats: {st}")
cl2 = te.cuts(doc, pause_max=1.0, pause_keep=0.35)
long_pause = W[9]["start"] - W[7]["end"]
left = [c for c in cl2 if c[0] >= W[7]["end"] - 0.01 and c[1] <= W[9]["start"] + 0.01]
remain = (W[9]["start"] - W[7]["end"]) - sum(b - a for a, b in left)
check(long_pause > 3.0 and abs(remain - 0.35) < 0.02, f"⏸ a {long_pause:.1f}s pause (with 'um' in it) becomes {remain:.2f}s")

res = te.render(doc, pause_max=1.0)
out = res["file"]
y_out, sr_out = sf.read(out)
y_out = y_out.mean(axis=1) if y_out.ndim > 1 else y_out
st2 = res["stats"]
check(Path(out).suffix == ".wav" and abs(len(y_out) / sr_out - st2["new_duration"]) < 0.1,
      f"audio result: {len(y_out) / sr_out:.2f}s (expected {st2['new_duration']:.2f}s), same format")
ew = te.edited_words(doc, te.cuts(doc, pause_max=1.0))
kept_hz = [next(t["hz"] for t in tt_ if t["word"] == w["word"] and abs(t["start"] - [x for x in doc["words"] if not x["del"]][j]["start"]) < 1e-6)
           for j, w in enumerate(ew)]
heard = [tone_level(y_out, sr_out, hz, w["start"] + 0.05, w["end"] - 0.05) for hz, w in zip(kept_hz, ew)]
check(min(heard) > 0.2, f"every kept word is heard at its new time (min level {min(heard):.2f})")
gone = [tt_[i]["hz"] for i in (2, 5, 8, 12)]
leak = max(tone_level(y_out, sr_out, hz, 0, len(y_out) / sr_out) * len(y_out) / sr_out / 0.4 for hz in gone)
check(leak < 0.1, f"removed words are gone (strongest leftover {leak:.3f})")
check(float(np.max(np.abs(np.diff(y_out)))) < 0.12, "no clicks at the cuts (crossfades)")
rs = ml.read_srt(res["srt"])
check(rs and abs(rs[0]["start"] - ew[0]["start"]) < 0.01 and "ਵਿਰਾਸਤ" not in " ".join(s["text"] for s in rs),
      "new subtitles follow the edit (removed words not in them)")
check("um" not in Path(res["txt"]).read_text() and "ਪੰਜਾਬੀ ਸੰਗੀਤ" in Path(res["txt"]).read_text().replace("\n", " "),
      "edited transcript (.txt)")
doc2 = te.load_doc(str(talk))
check(doc2 and [w["del"] for w in doc2["words"]] == [w["del"] for w in doc["words"]] and doc2["pause_max"] == 1.0,
      "the edit list is saved and comes back")
check(te.transcribe(str(talk), "pa")["words"][2]["del"], "opening the same file again restores your edit")
mp3 = TMP / "talk.mp3"
subprocess.run([ml.FFMPEG, "-y", "-v", "error", "-i", str(talk), str(mp3)], check=True)
d3 = te.transcribe(str(mp3), "pa")
te.set_deleted(d3, [0, 1])
r3 = te.render(d3)
check(r3["file"].endswith(".mp3") and abs(dur(r3["file"]) - r3["stats"]["new_duration"]) < 0.15, "mp3 in → mp3 out")
vid_in = TMP / "talk.mp4"
subprocess.run([ml.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:r=25", "-i", str(talk),
                "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(vid_in)], check=True)
dv = te.transcribe(str(vid_in), "pa")
te.mark_fillers(dv)
te.set_deleted(dv, [12, 13])
rv = te.render(dv)
info = ml.probe(rv["file"])
check(info["has_video"] and info["has_audio"] and abs(info["duration"] - rv["stats"]["new_duration"]) < 0.2,
      f"video cut by text: {info['duration']:.2f}s (expected {rv['stats']['new_duration']:.2f}s)")
te.set_deleted(dv, range(len(dv["words"])))
try:
    te.render(dv, pause_max=0.5)
    check(False, "removing everything is refused")
except ValueError:
    check(True, "removing everything is refused (clear message)")
ls.TRANSCRIBER = None

print(f"\n{'✅' if not BAD else '❌'} {len(OK)}/{len(OK) + len(BAD)} passed  ({time.time() - t0:.0f}s)")
for b in BAD:
    print("   ❌", b)
sys.exit(1 if BAD else 0)
