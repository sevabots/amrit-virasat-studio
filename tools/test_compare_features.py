# -*- coding: utf-8 -*-
"""
test_compare_features.py — features taken from the competitor comparison (2026-11-15), measured:
  🔍 Repair Assistant (iZotope RX / Descript idea) · ⏱ 30-second preview (UVR "Sample mode") ·
  🎧 practice: speed, key, A–B, click, song sections (Moises) · ♻️ retakes (Descript) · 🏠 home data
  🌌 optional surround / spatial versions for the final release · 🧠 measured, guarded noise decision (2026-11-16)
Made-up recordings with known problems; nothing touches your libraries.

    .venv/bin/python tools/test_compare_features.py
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import json
import os
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
sys.path.insert(0, str(_R / "tools"))
import amrit_paths  # noqa: E402,F401

import numpy as np                 # noqa: E402
import soundfile as sf             # noqa: E402

import fake_song as fs             # noqa: E402
import lyrics_sync as ls           # noqa: E402
import media_lab as ml             # noqa: E402
import practice as prc             # noqa: E402
import raag_engine as re_          # noqa: E402
import repair_assistant as ra      # noqa: E402
import text_edit as te             # noqa: E402
import voice_rescue as vr          # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="cmpfeat_"))
vr.LIB = TMP / "voice_rescue"
prc.OUT_DIR = te.OUT_DIR = TMP / "out"
ls.CACHE = TMP / "cache"
te.DOCS = TMP / "cache" / "text_edits"
OK, BAD = [], []
SR = 44100


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def voice_like(sec, sr=SR, seed=0):
    """A sung-like line: vibrato tone with harmonics, phrases and breaths."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(sec * sr)) / sr
    f0 = 220 * 2 ** (np.round(4 * np.sin(2 * np.pi * 0.15 * t)) / 12)
    ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * t))) / sr
    y = sum((0.5 / h) * np.sin(h * ph) for h in range(1, 9))
    env = (np.sin(2 * np.pi * t / 4.0) > -0.6).astype(float)
    env = np.convolve(env, np.ones(2000) / 2000, mode="same")
    air = rng.standard_normal(len(t)) * (np.sin(2 * np.pi * 3.1 * t) > 0.7)          # 'ਸ', 'ਸ਼' ਵਰਗੀ ਸ਼ੂਕ
    return (0.4 * y * env + 0.03 * air * env + 0.0005 * rng.standard_normal(len(t))).astype(np.float32)


def lowpass(y, hz, sr=SR):
    from scipy.signal import butter, sosfiltfilt
    return sosfiltfilt(butter(8, hz, fs=sr, output="sos"), y).astype(np.float32)


def dom_freq(y, sr):
    y = y.mean(axis=1) if y.ndim > 1 else y
    seg = y[len(y) // 4: len(y) // 4 + sr]
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    return float(np.fft.rfftfreq(len(seg), 1 / sr)[np.argmax(sp)])


t0 = time.time()
print("\n🔍 1. ਜਾਂਚ (Repair Assistant)")
clean = voice_like(40)
p_clean = TMP / "clean.wav"
sf.write(str(p_clean), clean, SR)
d = ra.diagnose(str(p_clean))
check(d["preset"] == "pure" and not [f for f in d["findings"] if f["severity"] > 0 and f["key"] != "loud"],
      f"clean recording → nothing to fix, Pure Vocal ({d['summary']})")
n = len(clean)
t = np.arange(n) / SR
old = lowpass(clean, 4800)
old = old + 0.02 * np.sin(2 * np.pi * 50 * t) + 0.012 * np.sin(2 * np.pi * 150 * t)
old = old + 0.01 * np.random.default_rng(1).standard_normal(n)
for k in np.random.default_rng(2).integers(SR, n - SR, 60):
    old[k:k + 2] += 0.9 * np.sign(np.random.default_rng(int(k)).standard_normal())
p_old = TMP / "old_78rpm.wav"
sf.write(str(p_old), old.astype(np.float32), SR)
d = ra.diagnose(str(p_old))
sev = {f["key"]: f["severity"] for f in d["findings"]}
m = d["measured"]
check(m["hum_base"] == 50 and sev["hum"] >= 1, f"hum found at {m['hum_base']} Hz")
check(m["clicks_per_min"] >= 30 and sev["clicks"] == 2, f"clicks counted: {m['clicks_per_min']}/min (60 in 40 s ≈ 90/min)")
check(sev["hiss"] >= 1, f"noise floor {m['noise_floor_db']} dBFS flagged")
check(m["bandwidth_hz"] and 3500 < m["bandwidth_hz"] < 6500 and sev["band"] >= 1,
      f"bandwidth measured {m['bandwidth_hz']} Hz (low-passed at 4.8 kHz)")
check(d["preset"] == "tape" and d["opts"]["hum"] and d["opts"]["clicks"] and d["opts"]["smart_noise"]
      and d["opts"]["noise"] == 0 and d["measured"]["noise"]["strength"] > 0,
      f"suggestion: {d['preset_name']} with hum + clicks + 🧠 measured noise ({int(d['measured']['noise']['strength'] * 100)}%, "
      f"no fixed extra amount)")
clip = np.clip(clean * 4, -1, 1)
pc = TMP / "clipped.wav"
sf.write(str(pc), clip, SR)
d = ra.diagnose(str(pc))
check(next(f for f in d["findings"] if f["key"] == "clip")["severity"] == 2, "clipping found (and said it cannot be undone)")
st = np.stack([clean, -clean * 0.98], axis=1)
pp = TMP / "phase.wav"
sf.write(str(pp), st, SR)
d = ra.diagnose(str(pp))
check(d["measured"]["stereo"] == "phase", f"channels cancelling found (correlation {d['measured']['correlation']})")
tan = 0.2 * (fs._tone(fs._hz(50), n, SR) + 0.8 * fs._tone(fs._hz(57), n, SR)) / 4
pt = TMP / "tanpura.wav"
sf.write(str(pt), (clean + tan).astype(np.float32), SR)
d = ra.diagnose(str(pt))
check(not d["opts"]["hum"], "tanpura is not mistaken for hum")
check("ਤਿੜਕ" in ra.report_text(ra.diagnose(str(p_old))), "report text in Punjabi")

print("\n⏱ 2. 30 ਸਕਿੰਟ ਨਮੂਨਾ")
quiet = 0.02 * voice_like(20, seed=3)
loud = voice_like(30, seed=4)
long_y = np.concatenate([quiet, loud, quiet])
pl = TMP / "long.wav"
sf.write(str(pl), long_y, SR)
ex, a, b = ra.excerpt(str(pl), 30)
check(abs(a - 20) <= 1 and abs((b - a) - 30) < 0.1 and Path(ex).exists(), f"loudest 30 s found: {a}–{b} s (real 20–50)")
info = ra.preview(str(pl), mode="voice", engine="none", opts={"hum": True})
check(Path(info["dir"]).parent.name == "_preview" and info["preview_range"] == (a, b) and
      abs(ml.probe(info["files"][info["final"]])["duration"] - 30) < 0.5, "preview cleaned only 30 s, kept apart (_preview)")
check(not [x for x in vr.list_library() if "_preview" in x["dir"]], "previews don't fill the library list")

print("\n🎧 3. ਰਿਆਜ਼ (speed, key, A–B, click, sections)")
tone = (0.4 * np.sin(2 * np.pi * 440 * np.arange(SR * 8) / SR)).astype(np.float32)
ptone = TMP / "tone440.wav"
sf.write(str(ptone), tone, SR)
for eng in (["rubberband"] if prc.has_rubberband() else []) + ["atempo"]:
    r = prc.render(str(ptone), 0.5, 0, engine=eng)
    y, sr = sf.read(r["file"])
    check(abs(r["duration"] - 16) < 0.3 and abs(dom_freq(y, sr) - 440) < 6, f"{eng}: 50% speed → {r['duration']:.2f}s, pitch {dom_freq(y, sr):.0f} Hz")
    r = prc.render(str(ptone), 1.0, 12, engine=eng)
    y, sr = sf.read(r["file"])
    check(abs(r["duration"] - 8) < 0.3 and abs(dom_freq(y, sr) - 880) < 12, f"{eng}: +12 semitones → {dom_freq(y, sr):.0f} Hz, length {r['duration']:.2f}s")
    r = prc.render(str(ptone), 1.25, -2, start=2, end=6, engine=eng)
    y, sr = sf.read(r["file"])
    check(abs(r["duration"] - 3.2) < 0.15 and abs(dom_freq(y, sr) - 440 * 2 ** (-2 / 12)) < 8,
          f"{eng}: A–B 2–6 s at 125%, −2 → {r['duration']:.2f}s, {dom_freq(y, sr):.0f} Hz")
check(prc.audio_filter(1, 0)[1] == "copy", "no change → copied as is")
sil = TMP / "silence.wav"
sf.write(str(sil), np.zeros(SR * 4, np.float32), SR)
beats = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
r = prc.render(str(sil), 0.5, 0, click_beats=beats, bpb=4)
y, sr = sf.read(r["file"])
y = y.mean(axis=1)
env = np.array([np.abs(y[int(i * sr * 0.01):int((i + 1) * sr * 0.01)]).max() for i in range(int(len(y) / sr / 0.01))])
peaks = [i * 0.01 for i in range(1, len(env)) if env[i] > 0.1 and env[i - 1] <= 0.1]
check(len(peaks) == 6 and all(abs(p - 2 * b) < 0.03 for p, b in zip(peaks, beats)),
      f"click track lands on the (slowed) beats: {[round(p, 2) for p in peaks]}")
first = env[int(1.0 / 0.01)]
second = env[int(2.0 / 0.01)]
check(first > second, "first beat of the bar is louder")
VERSE = [("D", 4), ("A", 4), ("Bm", 4), ("G", 4)] * 2
CHORUS = [("C", 4), ("G", 4), ("Em", 4), ("C", 4)] * 2
y_s, _ = fs.song(VERSE + CHORUS + VERSE + CHORUS, bpm=120)
secs = prc.sections(y=y_s, sr=22050)
labs = [s["label"] for s in secs]
check(len(secs) >= 4 and labs[0] == labs[2] and labs[1] == labs[3] and labs[0] != labs[1] if len(labs) >= 4 else False,
      f"song sections: {labs} (verse/chorus pattern A B A B)")
check(abs(secs[1]["start"] - 16) < 2.5 and abs(secs[2]["start"] - 32) < 2.5 if len(secs) >= 3 else False,
      f"section starts near 16 s and 32 s: {[s['start'] for s in secs]}")
prc.CACHE = TMP / "cache_practice"
lb0 = prc.live_base(str(ptone))
check(lb0["file"] == str(ptone) and lb0["engine"] == "copy", "⚡ live, 0 semitones, no click → the original file itself")
t_ = time.time()
lb = prc.live_base(str(ptone), -2)
y, sr = sf.read(lb["file"])
check(not lb["cached"] and abs(len(y) / sr - 8) < 0.05 and abs(dom_freq(y, sr) - 440 * 2 ** (-2 / 12)) < 8,
      f"⚡ live base −2: whole song, same length, {dom_freq(y, sr):.0f} Hz ({time.time() - t_:.1f} s)")
t_ = time.time()
lb2 = prc.live_base(str(ptone), -2)
check(lb2["cached"] and lb2["file"] == lb["file"] and time.time() - t_ < 0.2, "same key again → from the cache, instant")
lbc = prc.live_base(str(sil), 0, click_beats=beats, bpb=4)
yc, src_ = sf.read(lbc["file"])
check(lbc["click"] and "_click" in Path(lbc["file"]).name and np.abs(yc).max() > 0.1 and abs(len(yc) / src_ - 4) < 0.05,
      "click only → mixed into the full-length song (speed is left to the player)")
env_ = prc.envelope(str(sil))
env_t = prc.envelope(str(ptone), n=400)
check(len(env_t) == 400 and float(env_t.max()) <= 1.0 and float(env_t.mean()) > 0.8 and float(np.max(env_)) == 0.0,
      "song shape for the parts bar: steady tone ≈ full, silence = 0")

print("\n♻️ 4. ਦੁਬਾਰਾ ਬੋਲਿਆ (retakes)")
TALK = ["ਅੱਜ", "ਅਸੀਂ", "ਅੱਜ", "ਅਸੀਂ", "ਗੱਲ", "ਕਰਾਂਗੇ", "ਪੰਜਾਬੀ", "ਸੰਗੀਤ", "ਬਾਰੇ", "ਧੰਨਵਾਦ", "ਜੀ", "ਸਭ", "ਦਾ", "ਧੰਨਵਾਦ",
        "ਜੀ", "ਸਭ", "ਦਾ"]
yt, tw = fs.word_track(TALK, sr=16000, gap=0.2, pauses={2: 1.0, 6: 1.0, 9: 1.2, 13: 1.0})
ptalk = TMP / "talk.wav"
sf.write(str(ptalk), yt, 16000)
ls.TRANSCRIBER = fs.FakeWords(tw)
doc = te.transcribe(str(ptalk), "pa")
nr = te.mark_retakes(doc)
dl = [w["del"] for w in doc["words"]]
check(dl[:2] == [True, True] and not any(dl[2:9]), "restart 'ਅੱਜ ਅਸੀਂ… ਅੱਜ ਅਸੀਂ ਗੱਲ ਕਰਾਂਗੇ' → first try removed")
check(dl[9:13] == [True] * 4 and not any(dl[13:]) and nr == 6, "same sentence said twice → first take removed, last kept")
check(len(te.phrases(doc)) == 5, f"{len(te.phrases(doc))} spoken phrases found")
ls.TRANSCRIBER = None

print("\n🏠 5. ਮੁੱਖ ਪੰਨਾ (ਹਾਲੀਆ ਕੰਮ, ਕੀ ਤਿਆਰ)")
sys.path.insert(0, str(_R / "studio"))
import os as _os                    # noqa: E402
_os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import home_panel as hp             # noqa: E402
root = TMP / "root"
(root / "voice_rescue" / "20261101_a").mkdir(parents=True)
fin = root / "voice_rescue" / "20261101_a" / "voice.wav"
sf.write(str(fin), clean[:SR], SR)
(root / "voice_rescue" / "20261101_a" / "info.json").write_text(json.dumps({"title": "ਪੁਰਾਣਾ ਗੀਤ", "final": "voice",
                                                                         "files": {"voice": str(fin)}}), encoding="utf-8")
(root / "stems_library" / "song_1").mkdir(parents=True)
(root / "stems_library" / "song_1" / "info.json").write_text(json.dumps({"title": "ਗੀਤ ਹਿੱਸੇ", "files": {}}), encoding="utf-8")
(root / "media_library" / "song_tools").mkdir(parents=True)
(root / "media_library" / "song_tools" / "x_chords.txt").write_text("Key: D", encoding="utf-8")
(root / "media_library" / "_cache" / "words").mkdir(parents=True)
(root / "media_library" / "_cache" / "words" / "k.json").write_text("{}", encoding="utf-8")
(root / "notebooks" / "nb1").mkdir(parents=True)
(root / "notebooks" / "nb1" / "notebook.json").write_text(json.dumps({"name": "ਵਾਰਾਂ", "sources": [1, 2]}), encoding="utf-8")
(root / "audiobooks" / "book1").mkdir(parents=True)
(root / "audiobooks" / "book1" / "ch1.mp3").write_bytes(b"ID3")
items = hp.recent_items(10, root)
kinds = [i["kind"] for i in items]
check(set(kinds) == {"🎙 ਆਵਾਜ਼ ਬਚਾਓ", "📥 Stems", "🎸 ਗੀਤ ਸੰਦ", "📓 ਨੋਟਬੁੱਕ", "📖 ਆਡੀਓਬੁੱਕ"}, f"recent work from every tool: {kinds}")
check(not any("k.json" in i["title"] for i in items), "internal caches are not listed")
vrit = next(i for i in items if i["kind"] == "🎙 ਆਵਾਜ਼ ਬਚਾਓ")
check(vrit["play"] == str(fin) and vrit["tab"] == "🎙 ਆਵਾਜ਼ ਬਚਾਓ", "a rescued song can be played right from Home")
check(all(items[k]["ts"] >= items[k + 1]["ts"] for k in range(len(items) - 1)), "newest first")
rd = hp.readiness()
check([k for k, *_ in rd] == ["ffmpeg", "sep", "stt", "brain"] and rd[0][1], f"readiness: {[(k, ok) for k, ok, *_ in rd]}")
check(all(fix for _, ok, _, fix in rd if not ok), "every missing piece says how to get it")

print("\n✏️ 6. ਲਿਖਤ ਠੀਕ ਕਰੋ + 🎬 ਪ੍ਰੋ ਐਡੀਟਰ (ideas from reading Audapolis)")
import copy                          # noqa: E402
d0 = copy.deepcopy(doc)
for w in d0["words"]:
    w["del"] = False
times_before = [(w["start"], w["end"]) for w in d0["words"]]
n_fix = te.correct_all(d0, "ਧੰਨਵਾਦ ਜੀ", "ਧੰਨਵਾਦ ਜੀਓ")
check(n_fix == 2 and [w["word"] for w in d0["words"]].count("ਜੀਓ") == 2, "same mistake fixed everywhere (2 places)")
check([(w["start"], w["end"]) for w in d0["words"]] == times_before, "same word count → every word keeps its exact time")
a, b = te.correct(d0, 6, 8, "ਪੰਜਾਬੀ ਲੋਕ-ਸੰਗੀਤ")             # 3 words → 2
check((a, b) == (6, 7) and d0["words"][6]["start"] == times_before[6][0] and d0["words"][7]["end"] == times_before[8][1]
      and [w["i"] for w in d0["words"]] == list(range(len(d0["words"]))),
      "3 words → 2: the same time span is shared, numbering stays clean")
te.correct(d0, 0, 0, "")
check(d0["words"][0]["blank"] and not te.edited_text(d0).startswith("…") and len(d0["corrections"]) == 4,
      "empty = keep the sound, hide the word (and every fix is logged)")
d0["words"][2]["del"] = d0["words"][3]["del"] = True
ex = te.export_editors(d0, str(TMP / "cut"))
kp = te.keeps(d0, te.cuts(d0))
edl = Path(ex["edl"]).read_text(encoding="utf-8")
ev = [l for l in edl.splitlines() if l[:3].isdigit()]
check(len(ev) == len(kp) and edl.startswith("TITLE:") and "FCM: NON-DROP FRAME" in edl and " AA " in ev[0],
      f"EDL: {len(ev)} events for {len(kp)} kept parts (audio track AA)")
fr = lambda tc: (lambda h, m, s, f: ((h * 60 + m) * 60 + s) * 25 + f)(*map(int, tc.split(":")))
rec_ok = all(fr(e.split()[-1]) - fr(e.split()[-2]) == fr(e.split()[-3]) - fr(e.split()[-4]) for e in ev)
rec_gap = all(fr(ev[k].split()[-2]) == fr(ev[k - 1].split()[-1]) for k in range(1, len(ev)))
check(rec_ok and rec_gap and ev[0].split()[-2] == "01:00:00:00", "EDL record side: no gaps, no drift, starts 01:00:00:00")
otio_d = json.loads(Path(ex["otio"]).read_text(encoding="utf-8"))
clips = otio_d["tracks"]["children"][0]["children"]
check(otio_d["OTIO_SCHEMA"] == "Timeline.1" and len(clips) == len(kp) and
      clips[0]["media_reference"]["target_url"].startswith("file://"), "OTIO timeline: one clip per kept part, on the original file")
try:
    import opentimelineio as otio    # noqa: E402  (only for checking — the Studio does not need it)
    tl = otio.adapters.read_from_file(ex["otio"])
    secs = sum(c.source_range.duration.to_seconds() for c in tl.tracks[0])
    check(abs(secs - sum(y - x for x, y in kp)) < 0.04 * len(kp), f"OpenTimelineIO itself reads it: {secs:.2f} s kept")
except ImportError:
    print("  ℹ️ opentimelineio not installed — structure checked above")
vtt = Path(ex["vtt"]).read_text(encoding="utf-8")
check(vtt.startswith("WEBVTT") and "-->" in vtt and "ਜੀਓ" in vtt and "…" not in vtt, "WebVTT subtitles follow the fixes")
dv = copy.deepcopy(d0)
dv["has_video"] = True
e2 = te.export_edl(dv, str(TMP / "v.edl"), fps=29.97)
check("AA/V" in Path(e2).read_text() and te.timecode(30 * 61 + 5, 29.97) == "00:01:01:05",
      "video: AA/V track, 29.97 counts with 30 labels like every editor")
r = te.render(d0)
check(all(r.get(k) and Path(r[k]).exists() for k in ("file", "srt", "vtt", "otio", "edl")),
      "💾 making the file also writes .vtt, .otio and .edl next to it")
check(abs(ml.probe(r["file"])["duration"] - r["stats"]["new_duration"]) < 0.1, "edited file has the promised length")

print("\n🧬 7. ਦੋ AI ਮਿਲਾ ਕੇ (ensemble — idea from reading UVR)")
t_ = np.arange(SR * 3) / SR
v_true = (0.4 * np.sin(2 * np.pi * 220 * t_) * (1 + 0.3 * np.sin(2 * np.pi * 3 * t_)))[:, None].repeat(2, 1)
mus = (0.3 * np.sin(2 * np.pi * 523 * t_))[:, None].repeat(2, 1)
rng = np.random.default_rng(1)
m1 = v_true + 0.25 * mus + 0.02 * rng.standard_normal(v_true.shape)        # a model that leaks music
m2 = 0.85 * v_true + 0.02 * rng.standard_normal(v_true.shape)              # a model that thins the voice
sdr = lambda est: 10 * np.log10(np.sum(v_true ** 2) / np.sum((v_true - est[:len(v_true)]) ** 2))
s1, s2, sa, smin = sdr(m1), sdr(m2), sdr(vr.ensemble([m1, m2], "avg")), sdr(vr.ensemble([m1, m2], "min"))
check(sa > max(s1, s2) + 1, f"average beats both models: {sa:.1f} dB vs {s1:.1f} / {s2:.1f} dB SDR")
check(smin > s1, f"min-spec cuts the leaked music: {smin:.1f} dB vs {s1:.1f} dB")
check(vr.ensemble([m1], "max").shape == m1.shape and "ensemble" in vr.ENGINES, "one input passes through; engine listed")
if not vr.ensemble_ready():
    check(vr.choose_engine("ensemble") != "ensemble", f"without both AIs it falls back to '{vr.choose_engine('ensemble')}'")

print("\n🎤 8. ਗਾਉਂਦੇ ਸਮੇਂ ਸੁਰ ਦੀ ਲਕੀਰ (idea from NaadSadhana)")
import pitch_live as pl              # noqa: E402
pl.CACHE = TMP / "tanpura"
srp = 22050
errs = []
for f in (75.0, 98.0, 138.6, 220.0, 330.0, 523.3, 880.0):
    tt_ = np.arange(1024) / srp
    yy = sum((0.5 / h) * np.sin(2 * np.pi * f * h * tt_ + h) for h in range(1, 9))
    errs.append(abs(pl.yin(yy, srp)[0] / f - 1) * 1200)
check(max(errs) < 5, f"YIN on voice-like tones 75–880 Hz: worst {max(errs):.1f} cents off")
check(pl.yin(np.random.default_rng(3).standard_normal(1024) * 0.2, srp)[0] is None, "noise → no pitch")
sa_ = pl.note_hz(1, 3)
check(abs(sa_ - 138.59) < 0.05 and pl.hz_note(sa_)[:2] == (1, 3), f"C#3 = {sa_:.2f} Hz")
k1 = pl.swar_of(sa_ * 2 ** (3 / 12), sa_)
k2 = pl.swar_of(sa_ * 2 ** (6 / 12), sa_)
k3 = pl.swar_of(sa_ * 2 ** ((-5 * 100 - 8) / 1200), sa_)
k4 = pl.swar_of(sa_ * 2 ** (14 / 12), sa_)
check(k1["pa"] == "ਗ ਕੋ" and k2["pa"] == "ਮ ਤੀ" and (k3["pa"], k3["octave"], k3["off"]) == ("ਪ", -1, -8.0)
      and (k4["pa"], k4["octave"]) == ("ਰੇ", 1), "komal ਗ, tivra ਮ, mandra ਪ −8¢, taar ਰੇ named right")
seg = []
for st, off in [(0, 0), (2, 0), (4, 22), (7, -4), (12, 0)]:
    tt_ = np.arange(srp) / srp
    f = sa_ * 2 ** ((st * 100 + off) / 1200) * (1 + 0.004 * np.sin(2 * np.pi * 5.5 * tt_))
    ph = 2 * np.pi * np.cumsum(f) / srp
    seg.append(sum((0.4 / h) * np.sin(h * ph) for h in range(1, 8)))
sung = np.concatenate(seg + [np.zeros(srp // 2)]) + 0.01 * np.random.default_rng(0).standard_normal(int(srp * 5.5))
t_ = time.time()
pts = pl.track(sung, srp)
spd = 5.5 / (time.time() - t_)
check(spd > 5, f"fast enough for live use: {spd:.0f}× real time")
sm = pl.summary(pts, sa_)
ga = next((r for r in sm["swars"] if r["pa"] == "ਗ"), None)
check(ga and 15 < ga["off"] < 30 and "ਗ ਥੋੜ੍ਹਾ ਉੱਚਾ" in sm["text"] and 0.65 < sm["on_share"] < 0.9,
      f"summary: {sm['on_share'] * 100:.0f}% on the swar, ਗ flagged high ({ga['off'] if ga else '-'}¢)")
check(any(r["pa"] == "ਸਾ" and r["octave"] == 1 for r in sm["swars"]) and pts[-1][1] is None,
      "taar ਸਾ found; silence at the end has no pitch")
r = pl.sa_from_singing(pl.track(seg[0] * 1.0, srp))
check(r and abs(r[0] / sa_ - 1) * 1200 < 3 and r[1] == "C#3", f"sing your Sa → {r[1] if r else '-'} {r[2] if r else ''}¢")
check(pl.sa_from_singing(pl.track(np.zeros(srp), srp)) is None, "silence → no Sa (asks again)")
tf = pl.tanpura_file(sa_, "Pa")
yt_, srt_ = sf.read(tf)
mono = yt_.mean(axis=1)
spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
fr_ = np.fft.rfftfreq(len(mono), 1 / srt_)
band = (fr_ > 60) & (fr_ < 400)
peaks_ = fr_[band][np.argsort(spec[band])[-6:]]
check(abs(len(mono) / srt_ - 12) < 0.1 and any(abs(p / sa_ - 1) < 0.01 for p in peaks_)
      and any(abs(p / (sa_ * 2 ** (-5 / 12)) - 1) < 0.01 for p in peaks_),
      f"tanpura at Sa: 12 s loop with Sa ({sa_:.0f} Hz) and mandra Pa ({sa_ * 2 ** (-5 / 12):.0f} Hz) in it")
check(pl.tanpura_file(sa_, "Pa") == tf, "same Sa again → cached")

print("\n🩹 9. ਸਪੈਕਟ੍ਰਮ ਉੱਤੇ ਹੱਥ ਨਾਲ ਮੁਰੰਮਤ (idea from iZotope RX)")
import spectral_edit as sed_       # noqa: E402
from scipy.signal import butter as _b, sosfiltfilt as _f   # noqa: E402
sed_.OUT_DIR = TMP / "spectral"
n9 = SR * 6
t9 = np.arange(n9) / SR
sing9 = 0.3 * np.sin(2 * np.pi * 220 * t9) + 0.15 * np.sin(2 * np.pi * 440 * t9) + 0.08 * np.sin(2 * np.pi * 1760 * t9)
cough = np.zeros(n9)
ca, cb = int(2.0 * SR), int(2.3 * SR)
cough[ca:cb] = _f(_b(4, [1000, 3000], btype="band", fs=SR, output="sos"),
                  np.random.default_rng(0).standard_normal(cb - ca)) * np.hanning(cb - ca) * 1.5
ring = np.zeros(n9)
ring[4 * SR:int(4.6 * SR)] = 0.2 * np.sin(2 * np.pi * 1400 * t9[4 * SR:int(4.6 * SR)])
click9 = np.zeros(n9)
click9[int(5.2 * SR):int(5.2 * SR) + 3] = 0.9
dirty = np.column_stack([sing9 + cough + ring + click9] * 2).astype(np.float32)
p9 = TMP / "katha_cough.wav"
sf.write(str(p9), dirty, SR, subtype="PCM_24")
bytes9 = p9.read_bytes()


def band9(x, lo, hi, s0, s1):
    seg = x[int(s0 * SR):int(s1 * SR), 0]
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
    fq = np.fft.rfftfreq(len(seg), 1 / SR)
    return 10 * np.log10(sp[(fq > lo) & (fq < hi)].sum() + 1e-12)


doc9 = sed_.Spectral.open(str(p9))
orig9 = doc9.y.copy()
im9 = doc9.image(0, 6, 600, 200)
col = int(2.15 / 6 * 600)
row_c = int((1 - doc9.hz_to_y(1800)) * 200)
row_q = int((1 - doc9.hz_to_y(8000)) * 200)
check(im9.shape == (200, 600, 3) and int(im9[row_c, col].sum()) > int(im9[row_q, col].sum()) + 150,
      "the picture shows the cough: bright at 2.15 s / 1.8 kHz, dark above it")
ccol = int(5.2 / 6 * 600)
check(int(im9[row_q, ccol].sum()) > int(im9[row_q, ccol - 40].sum()) + 100, "a 3-sample click still shows with the whole file on screen")
doc9.repair(1.95, 2.35, 800, 3500)
cut = band9(orig9, 1000, 1700, 2.0, 2.3) - band9(doc9.y, 1000, 1700, 2.0, 2.3)
keep220 = abs(band9(orig9, 200, 240, 2.0, 2.3) - band9(doc9.y, 200, 240, 2.0, 2.3))
keep1760 = abs(band9(sing9[:, None], 1740, 1780, 2.0, 2.3) - band9(doc9.y, 1740, 1780, 2.0, 2.3))
check(cut > 40, f"🩹 repair: the cough is {cut:.0f} dB quieter")
check(keep220 < 0.2 and keep1760 < 2.5, f"…the voice below the box is untouched ({keep220:.2f} dB) and the 1760 Hz note "
                                         f"running THROUGH the box carries on ({keep1760:.1f} dB from clean)")
out_err = 20 * np.log10(np.abs(doc9.y[:int(1.2 * SR)] - orig9[:int(1.2 * SR)]).max() + 1e-12)
check(out_err < -100, f"sound away from the box is identical ({out_err:.0f} dB difference)")
doc9.attenuate(3.98, 4.62, 1300, 1500, -40)
d_ring = band9(orig9, 1350, 1450, 4.05, 4.55) - band9(doc9.y, 1350, 1450, 4.05, 4.55)
check(38 < d_ring < 42, f"🔉 turn down: the 1400 Hz phone ring is {d_ring:.0f} dB quieter (asked 40)")
doc9.repair(5.19, 5.21, 0, SR / 2)
pk = np.abs(doc9.y[int(5.19 * SR):int(5.21 * SR), 0]).max()
check(pk < 0.6, f"full-height repair takes the click out (peak {pk:.2f}, was 1.4)")
check(len(doc9.edits) == 3 and doc9.undo() and doc9.undo() and doc9.undo() and not doc9.undo()
      and np.array_equal(doc9.y, orig9), "three undos bring back the exact original")
check(doc9.redo() and doc9.redo() and doc9.redo() and len(doc9.edits) == 3, "redo puts the three changes back")
f9 = doc9.save()
y9, sr9 = sf.read(f9)
check(Path(f9).parent == sed_.OUT_DIR and sf.info(f9).subtype == "PCM_24" and len(y9) == n9 and
      p9.read_bytes() == bytes9,
      f"💾 new 24-bit file, same length ({Path(f9).name}); the original file is not rewritten")
check(abs(sf.info(doc9.save(str(TMP / 'bit.wav'), start=1.0, end=3.3)).duration - 2.3) < 0.01, "a part can be saved for listening")
long9 = sed_.Spectral(np.zeros((SR * 60 * 20, 1), np.float32), SR)
t_ = time.time()
long9.repair(600.0, 600.4, 500, 4000)
long9.image(0, long9.duration, 1200, 300)
check(time.time() - t_ < 3.0, f"a 20-minute recording: one repair + the picture in {time.time() - t_:.1f} s (only the box is worked on)")

print("\n📚 10. ਕਈ recordings ਇੱਕੋ ਵਾਰ (batch — idea from UVR's queue)")
import batch_rescue as br          # noqa: E402
fold = TMP / "purane_geet"
(fold / "side_b").mkdir(parents=True)
(fold / ".hidden").mkdir()
sf.write(str(fold / "01_tape.wav"), old[:SR * 14].astype(np.float32), SR)
sf.write(str(fold / "side_b" / "02_clean.wav"), clean[:SR * 14], SR)
(fold / "03_broken.wav").write_bytes(b"this is not audio")
(fold / "notes.txt").write_text("x")
(fold / ".hidden" / "x.wav").write_bytes(b"0")
sf.write(str(fold / "_skip.wav"), clean[:SR], SR)
fl = br.expand([str(fold), str(fold / "01_tape.wav")])
check([Path(f).name for f in fl] == ["01_tape.wav", "03_broken.wav", "02_clean.wav"],
      f"a dropped folder → its recordings in order, no doubles, hidden/notes left out: {[Path(f).name for f in fl]}")
seen = []
res = br.run(fl, "voice", "basic", {"target": "streaming"}, auto_check=True, lib=TMP / "batch_lib",
             on_item=lambda i, st, it: seen.append((i, st)))
st = [x["state"] for x in res["items"]]
check(st == ["done", "failed", "done"] and res["done"] == 2 and res["failed"] == 1,
      f"one broken file does not stop the queue: {st}")
check(seen == [(0, "running"), (0, "done"), (1, "running"), (1, "failed"), (2, "running"), (2, "done")],
      "the screen is told about every step, in order")
pr = [x["preset"] for x in res["items"]]
check(pr[0] != pr[2] and "Pure" in (pr[2] or "") and res["items"][1]["error"],
      f"each file gets its own check: tape → '{pr[0]}', clean → '{pr[2]}', broken → reason kept")
i0 = json.loads((Path(res["items"][0]["dir"]) / "info.json").read_text(encoding="utf-8"))
i2 = json.loads((Path(res["items"][2]["dir"]) / "info.json").read_text(encoding="utf-8"))
check(i0["title"] == "01_tape" and len(vr.list_library(TMP / "batch_lib")) == 2, "results are in the library under the file names")
rep_ = Path(res["report"]).read_text(encoding="utf-8")
check("3 ਵਿੱਚੋਂ 2 ਤਿਆਰ" in rep_ and "❌ 03_broken.wav" in rep_ and "✅ 01_tape.wav" in rep_, "a report of the whole queue is written")
calls = []
res2 = br.run(fl, "voice", "basic", {}, lib=TMP / "batch_lib2", should_stop=lambda: len(calls) >= 1,
              on_item=lambda i, st, it: calls.append(st) if st == "done" else None)
check([x["state"] for x in res2["items"]] == ["done", "skipped", "skipped"] and "ਰਹਿ ਗਈ" in br.summary_line(res2),
      "⏹ stop after this one: the running file finishes, the rest are left")

print("\n🪕 11. ਰਾਗ-ਵਾਰ ਕੀਰਤਨ ਲਾਇਬ੍ਰੇਰੀ (idea from Gur Shabad Keertan / GSRiyaz)")
import raag_library as rl          # noqa: E402
rl.LIB_DIR = TMP / "raag_lib"
R_ = rl.SGGS_RAAGS
check(len(R_) == 31 and R_[0][2] == "Sri Raag" and R_[-1][2] == "Jaijavanti" and R_[0][3] == 14 and R_[-1][4] == 1353
      and all(R_[i + 1][3] == R_[i][4] + 1 for i in range(30)) and len({r[0] for r in R_}) == 31,
      "31 raags in the Granth's order; Ang sections run 14 → 1353 with no gap and no overlap")
check((rl.ang_raag(14), rl.ang_raag(93), rl.ang_raag(94), rl.ang_raag(347), rl.ang_raag(1353)) ==
      ("sri", "sri", "majh", "asa", "jaijavanti") and rl.ang_raag(8) is None and rl.ang_raag(1429) is None
      and rl.ang_raag("x") is None, "Ang → raag (Ang 1–13 and after 1353 belong to no raag section)")
kf = TMP / "keertan"
(kf / "asa").mkdir(parents=True)
sf.write(str(kf / "asa" / "har_jan.wav"), clean[:SR * 6], SR)
sf.write(str(kf / "mittar_pyare.wav"), clean[:SR * 5], SR)
new_ = rl.add([str(kf)], raag="")
check(len(new_) == 2 and all(e["raag"] == "" and e["duration"] > 4 for e in new_) and rl.add([str(kf)]) == [],
      "a dropped folder adds its recordings once (a second drop adds nothing)")
e1 = rl.update(new_[0]["id"], ang=450, singer="ਭਾਈ ਸਾਹਿਬ", title="ਹਰਿ ਜਨ")
check(e1["raag"] == "asa" and e1["ang"] == 450, "typing Ang 450 chooses ਆਸਾ by itself")
e1 = rl.update(new_[0]["id"], ang=800)
check(e1["raag"] == "asa", "…a later Ang does not silently change a raag that is already chosen")
try:
    rl.update(new_[0]["id"], ang=2000)
    bad_ang = False
except ValueError:
    bad_ang = True
check(bad_ang, "Ang 2000 is refused")
rl.update(new_[1]["id"], raag="kalyan")
c_ = rl.counts()
check(c_ == {"asa": 1, "kalyan": 1} and [e["title"] for e in rl.entries(raag="asa")] == ["ਹਰਿ ਜਨ"]
      and [e["raag"] for e in rl.entries()] == ["asa", "kalyan"] and len(rl.entries(text="ਭਾਈ")) == 1
      and len(rl.entries(text="800")) == 1 and rl.entries(text="zzz") == [],
      "counts per raag; lists in the Granth's order; search by ragi or Ang")
inf = rl.raag_info("kalyan")
inf2 = rl.raag_info("majh")
check(inf["model"] and inf["model"]["name"] == "Kalyan" and inf2["model"] is None and inf2["ang0"] == 94,
      "swar details only where the raag engine has a model (ਕਲਿਆਨ yes, ਮਾਝ left empty rather than guessed)")
rl.set_raag_notes("majh", "ਮੇਰੀ ਰੀਤ: …")
check(rl.raag_info("majh")["notes"].startswith("ਮੇਰੀ ਰੀਤ") and rl.load()["raag_notes"]["majh"], "your own notes on a raag are kept")
gone = Path(new_[1]["file"])
ok_rm = rl.remove(new_[1]["id"])
check(ok_rm and gone.exists() and len(rl.load()["entries"]) == 1, "removing an entry leaves the recording file where it is")
kept_ = Path(rl.load()["entries"][0]["file"])
os.rename(kept_, kept_.with_name("moved.wav"))
check(rl.missing(rl.load()["entries"][0]) and len(rl.load()["entries"]) == 1, "a moved file is shown as missing (not silently dropped)")
os.rename(kept_.with_name("moved.wav"), kept_)
y_r = re_.synth_phrases(re_.RAAG_MODELS["Bhairav"], sa_hz=220.0, sr=22050, seconds=24)
sf.write(str(kf / "bhairav_alap.wav"), y_r.astype(np.float32), 22050)
eb = rl.add([str(kf / "bhairav_alap.wav")])[0]
g_ = rl.guess(eb["id"])
txt_ = rl.guess_text(g_)
check(g_["top"] and g_["top"][0]["engine"] == "Bhairav" and g_["top"][0]["sggs"] == "bhairo" and "ਭੈਰਉ" in txt_
      and "ਸੰਕੇਤ" in txt_ and rl.get(rl.load(), eb["id"])["raag"] == "",
      f"🔍 guess on a Bhairav phrase: {g_['top'][0]['engine']} {g_['top'][0]['score'] * 100:.0f}% → ਭੈਰਉ, shown as a hint; the raag field is not touched")

print("\n🌌 12. ਘੇਰੇ ਵਾਲੀ ਆਵਾਜ਼ — ਵਿਕਲਪਿਕ (wide stereo · 5.1 · headphones)")
import hashlib                     # noqa: E402
import subprocess                  # noqa: E402
import spatial as spx              # noqa: E402
spx.LIB = TMP / "share_packs"
S8 = spx.SR
n8 = S8 * 12
t8 = np.arange(n8) / S8
r8 = np.random.RandomState(1)
v8 = sum(np.sin(2 * np.pi * 220 * k * t8 * (1 + 0.003 * np.sin(2 * np.pi * 5 * t8))) / k for k in range(1, 8)) \
    * 0.12 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.7 * t8))
gl = sum(np.sin(2 * np.pi * f * t8) for f in (330, 415, 494)) * 0.05
gr = sum(np.sin(2 * np.pi * f * t8) for f in (392, 523, 659)) * 0.05
b8 = np.sin(2 * np.pi * 55 * t8) * 0.2
h8 = r8.randn(n8) * 0.03 * (np.sin(2 * np.pi * 4 * t8) > 0.9)
song8 = np.stack([v8 + b8 + gl + 0.3 * gr + h8 * 0.8, v8 + b8 + gr + 0.3 * gl + h8 * 0.4], 1).astype(np.float32)
mono8 = np.repeat(song8.mean(1, keepdims=True), 2, 1)


def rms8(x):
    return float(np.sqrt(np.mean(np.square(np.asarray(x, np.float64)))))


def band8(x, lo, hi):
    from scipy.signal import butter, sosfiltfilt
    return sosfiltfilt(butter(4, [lo, hi], btype="band", fs=S8, output="sos"), np.asarray(x, np.float64))


w8 = spx.wide(song8, 0.5)
check(spx.mono_change_db(w8, song8) < -90 and spx.width(w8) > spx.width(song8) * 1.3 and spx.correlation(w8) > 0.3,
      f"wide: width {spx.width(song8):.2f} → {spx.width(w8):.2f}, correlation {spx.correlation(w8):.2f} (stays positive), "
      f"and L+R is the original to {spx.mono_change_db(w8, song8):.0f} dB — mono listeners lose nothing")
check(np.array_equal(spx.wide(song8, 0.0), song8), "amount 0 → the song comes back unchanged")
pan8 = song8.copy()
pan8[:, 1] -= b8.astype(np.float32)                                       # bass ਸਿਰਫ਼ ਖੱਬੇ ਪਾਸੇ
wp = spx.wide(pan8, 1.0)
s_lo = rms8(spx._low((pan8[:, 0] - pan8[:, 1]) * 0.5, 120.0))
w_lo = rms8(spx._low((wp[:, 0] - wp[:, 1]) * 0.5, 120.0))
check(w_lo < 0.5 * s_lo, f"bass is pulled towards the middle, not widened (side below 120 Hz: {20 * np.log10(w_lo / s_lo):.0f} dB)")
wm = spx.wide(mono8, 1.0)
check(spx.width(wm) > 0.05 and spx.correlation(wm) > 0.5 and spx.mono_change_db(wm, mono8) < -90,
      f"a mono source gets width {spx.width(wm):.2f} from a decorrelated copy, still identical in mono")
vst = np.stack([v8, v8], 1).astype(np.float32)
c6 = spx.upmix_51(song8, 0.5, vst)
k8 = np.sqrt(0.5)
check(c6.shape == (n8, 6) and np.max(np.abs(c6[:, 0] + k8 * c6[:, 2] - song8[:, 0])) < 1e-4
      and np.max(np.abs(c6[:, 1] + k8 * c6[:, 2] - song8[:, 1])) < 1e-4,
      "5.1: front L/R + centre fold back to the original left and right exactly")
cc = float(np.corrcoef(c6[:, 2], v8)[0, 1])
check(cc > 0.99, f"with a voice stem the centre speaker carries the voice (correlation {cc:.3f})")
c6n = spx.upmix_51(song8, 0.5, None)
check(rms8(c6n[:, 2]) > 0.01 and rms8(band8(c6n[:, 2], 30, 100)) < 0.2 * rms8(band8(song8.mean(1), 30, 100)),
      "without a stem the centre is the middle band only (bass stays in the front pair)")
check(rms8(band8(c6[:, 3], 400, 8000)) < 0.01 * max(rms8(c6[:, 3]), 1e-9) and rms8(c6[:, 3]) > 0,
      "LFE carries only low bass")
d8 = int(0.012 * S8)
check(not np.any(c6[:d8 - 1, 4]) and rms8(band8(c6[:, 4], 11000, 20000)) < 0.05 * max(rms8(c6[:, 4]), 1e-9)
      and rms8(c6[:, 4]) < rms8(c6[:, 0]),
      "surrounds are delayed 12 ms, softened above 7 kHz and quieter than the fronts")
dm = spx.downmix(c6)
dd = 20 * np.log10(rms8(dm - song8) / rms8(song8))
check(dd < -15 and abs(spx.lufs(dm) - spx.lufs(song8)) < 0.5,
      f"folded back to stereo (what a TV or phone does) the 5.1 is the song again: difference {dd:.0f} dB, same loudness")
b_, a_, dl = spx.head_filter(0.0, "L")
b2, a2, dr = spx.head_filter(0.0, "R")
check(abs(b_[0] - 1) < 1e-9 and abs(b_[1] - a_[1]) < 1e-9 and dl == dr, "headphones: a sound straight ahead is not coloured at all")
bn, an, dn_ = spx.head_filter(-45.0, "L")
bf, af, df_ = spx.head_filter(-45.0, "R")
hf_near, hf_far = (bn[0] - bn[1]) / (1 - an[1]), (bf[0] - bf[1]) / (1 - af[1])
check(dn_ < df_ and 0.2e-3 < (df_ - dn_) / S8 < 0.8e-3 and hf_near > 1.5 * hf_far,
      f"a sound from the left reaches the left ear {1000 * (df_ - dn_) / S8:.2f} ms earlier and brighter "
      f"({20 * np.log10(hf_near / hf_far):.0f} dB at the top) — the head model")
centre = np.stack([v8, v8], 1).astype(np.float32)
bc = spx.binaural(centre, np.zeros((n8, 6), np.float32), 0.5, room=0.0)
check(np.max(np.abs(bc - centre)) < 1e-5, "headphones: a centred voice passes through untouched (no change of tone)")
bb = spx.binaural(song8, c6, 0.5)
check(spx.width(bb) > spx.width(song8) and spx.correlation(bb) > 0.2 and spx.mono_change_db(bb, song8) < -15,
      f"headphones: width {spx.width(song8):.2f} → {spx.width(bb):.2f}, correlation {spx.correlation(bb):.2f}")

sd = TMP / "release"
sd.mkdir()
ps8 = sd / "song_clean.wav"
sf.write(str(ps8), song8, S8, subtype="PCM_24")
sf.write(str(sd / "voice_clean.wav"), vst, S8)
h_before = hashlib.md5(ps8.read_bytes()).hexdigest()
r8i = spx.make(str(ps8), title="ਮੇਰਾ ਗੀਤ")
ck = r8i["checks"]
L0 = r8i["source"]["lufs"]
check(set(r8i["files"]) == {"wide", "51", "binaural"} and all(Path(p_).exists() for ps_ in r8i["files"].values() for p_ in ps_)
      and Path(r8i["dir"]).parent == spx.LIB and hashlib.md5(ps8.read_bytes()).hexdigest() == h_before,
      "make(): the three kinds are written to their own folder; the original file is byte-for-byte unchanged")
check(abs(ck["wide"]["lufs"] - L0) < 0.3 and abs(ck["51"]["lufs_downmix"] - L0) < 0.3 and abs(ck["binaural"]["lufs"] - L0) < 0.3,
      f"every version is as loud as the original ({L0} LUFS: {ck['wide']['lufs']}, {ck['51']['lufs_downmix']}, "
      f"{ck['binaural']['lufs']}) — a fair A/B")
check(all(ck[k_]["peak_db"] <= spx.PEAK_DB + 0.05 for k_ in ck), "peaks stay at or under −1 dBTP")
fm = {f_["codec"]: f_ for f_ in ck["51"]["formats"]}
check(fm.get("pcm_s24le", {}).get("ch") == 6 and fm["pcm_s24le"]["layout"] == "5.1" and fm["pcm_s24le"]["sr"] == 48000,
      "5.1 WAV: 6 channels, 5.1 layout, 48 kHz, 24-bit")
if "ac3" in fm:
    ac3 = [p_ for p_ in r8i["files"]["51"] if p_.endswith(".ac3")][0]
    raw = subprocess.run([spx.FFMPEG, "-v", "error", "-i", ac3, "-f", "f32le", "-"], capture_output=True).stdout
    dec = np.frombuffer(raw, np.float32).reshape(-1, 6)
    wavd = sf.read([p_ for p_ in r8i["files"]["51"] if p_.endswith(".wav")][0], dtype="float32")[0]
    m_ = min(len(dec), len(wavd))
    lev = [20 * np.log10(max(rms8(dec[:m_, c_]), 1e-9) / max(rms8(wavd[:m_, c_]), 1e-9)) for c_ in (0, 1, 2, 4, 5)]
    check(fm["ac3"]["ch"] == 6 and max(abs(x_) for x_ in lev) < 1.5,
          f".ac3 (the 5.1 stream home-theatre receivers play): 6 channels in the right order (levels within "
          f"{max(abs(x_) for x_ in lev):.1f} dB of the WAV)")
else:
    check(True, ".ac3 skipped — this ffmpeg has no AC-3 encoder (the WAV is still made)")
check("aac" not in fm or fm["aac"]["ch"] == 6, ".m4a (AAC) 5.1: 6 channels" if "aac" in fm else ".m4a skipped (no AAC encoder)")
check(r8i["voice"] and any("stem" in n_ for n_ in r8i["notes"]), "the voice stem lying next to a Voice Rescue song is found and used")
rd = Path(r8i["readme"]).read_text(encoding="utf-8")
check("Dolby Atmos" in rd and "ਨਹੀਂ" in rd and "upmix" in rd and "headphones" in rd.lower(),
      "the README says plainly what this is not (Dolby Atmos / DTS:X), that it is an upmix, and where each file plays")
sf.write(str(sd / "voice_clean.wav"), np.stack([gl, gl], 1).astype(np.float32)[: S8 * 5], S8)      # ਕਿਸੇ ਹੋਰ ਗੀਤ ਦੀ stem
r8b = spx.make(str(ps8), kinds=("51",))
check(r8b["voice"] is None and any("ਮੇਲ ਨਹੀਂ" in n_ for n_ in r8b["notes"]) and set(r8b["files"]) == {"51"},
      "a stem that does not belong to the song is refused (and said); only the asked kind is made")
hot = song8 / np.max(np.abs(song8))
ph = sd / "hot.wav"
sf.write(str(ph), hot, S8, subtype="FLOAT")
r8h = spx.make(str(ph), kinds=("wide", "binaural"), amount=1.0, voice=None)
got = [sf.read(r8h["files"][k_][0], dtype="float32")[0] for k_ in ("wide", "binaural")]
check(all(np.max(np.abs(g_)) < 0.9 for g_ in got) and all(r8h["checks"][k_]["gain_db"] < 0 for k_ in ("wide", "binaural")),
      "a song already at full scale: the new versions are turned down to keep −1 dBTP (no clipping, no limiter)")
try:
    spx.make(str(ps8), kinds=())
    none_ok = False
except ValueError:
    none_ok = True
check(none_ok, "nothing chosen → nothing made (it is optional)")

print("\n🧠 13. ਸ਼ੋਰ: ਸਿਸਟਮ ਕਿਵੇਂ ਜਾਣੇ ਕੀ ਹਟਾਉਣਾ ਹੈ (ਮਾਪ → ਫ਼ੈਸਲਾ → ਪਹਿਰਾ)")
import noise_judge as nj           # noqa: E402


def sisdr(ref, est):
    ref, est = np.asarray(ref, np.float64), np.asarray(est, np.float64)
    a = np.dot(est, ref) / np.dot(ref, ref)
    return 10 * np.log10(np.sum((a * ref) ** 2) / max(np.sum((est - a * ref) ** 2), 1e-30))


def tanpura13(sec, sa=138.6):
    tt_ = np.arange(int(sec * SR)) / SR
    y_ = np.zeros(len(tt_))
    for f_, a_ in ((sa, 1.0), (sa * 1.5, 0.7), (sa * 2, 0.8), (sa / 2, 0.5)):
        for h_ in range(1, 14):
            y_ += a_ / h_ ** 0.8 * np.sin(2 * np.pi * f_ * h_ * tt_ + h_) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.21 * tt_ + f_))
    return (0.2 * y_ / np.max(np.abs(y_))).astype(np.float32)


r13 = np.random.default_rng(5)
t13 = np.arange(40 * SR) / SR
f13 = 220 * 2 ** (np.round(4 * np.sin(2 * np.pi * 0.15 * t13)) / 12)
ph13 = 2 * np.pi * np.cumsum(f13 * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * t13))) / SR
e13 = np.convolve((np.sin(2 * np.pi * t13 / 4.0) > -0.6).astype(float), np.ones(2000) / 2000, mode="same")
v13 = (0.4 * sum((0.5 / h_) * np.sin(h_ * ph13) for h_ in range(1, 9)) * e13).astype(np.float32)     # ਗਾਇਕ, ਵਿਚ-ਵਿਚ ਰੁਕਦਾ
hs13 = r13.standard_normal(len(v13)).astype(np.float32)
tp13 = tanpura13(40)

yA = v13 + 0.003 * hs13
jA = nj.judge(yA, SR)
oA, rA, remA = nj.clean(yA, SR, jA)
check(jA["kind"] == "steady" and jA["pause_s"] > 3 and jA["sure"] and abs(jA["noise_db"] - 20 * np.log10(0.003)) < 2,
      f"hiss under a singer who pauses: found in the pauses ({jA['pause_s']} s), level measured {jA['noise_db']} dBFS "
      f"(real {20 * np.log10(0.003):.1f}), {jA['snr_db']} dB under the voice → {int(jA['strength'] * 100)}%")
check(sisdr(v13, oA) > sisdr(v13, yA) + 5 and rA["noise_db"] < -6 and rA["strong_db"] > -0.3 and rA["detail_db"] > -3,
      f"cleaned: closer to the true voice by {sisdr(v13, oA) - sisdr(v13, yA):.1f} dB; noise {rA['noise_db']} dB, "
      f"quiet details {rA['detail_db']} dB, loud parts {rA['strong_db']} dB")
check(remA is not None and abs(float(np.corrcoef(remA, v13)[0, 1])) < 0.1 and rA["performance_share"] < 0.05,
      f"what was removed is noise, not the singer (correlation with the voice {abs(float(np.corrcoef(remA, v13)[0, 1])):.3f}, "
      f"{rA['performance_share'] * 100:.1f}% performance)")
yB = v13 + 0.00002 * hs13
jB = nj.judge(yB, SR)
oB, rB, remB = nj.clean(yB, SR, jB)
check(jB["kind"] == "none" and jB["strength"] == 0 and remB is None and np.array_equal(oB, yB),
      "a clean recording is left exactly as it is (bit for bit)")
yC = v13 + tp13
jC = nj.judge(yC, SR)
oC, rC, remC = nj.clean(yC, SR, jC)
check(jC["strength"] == 0 and np.array_equal(oC, yC) and "ਸੁਰ" in jC["why_pa"],
      "voice + tanpura that never stops, no hiss: the drone is NOT taken for noise — nothing touched, and it says why")
yD = v13 + tp13 + 0.004 * hs13
jD = nj.judge(yD, SR)
oD, rD, remD = nj.clean(yD, SR, jD)
check(jD["kind"] == "under_music" and not jD["sure"] and jD["strength"] <= 0.4 and abs(jD["noise_db"] - 20 * np.log10(0.004)) < 3,
      f"tanpura + hiss, no pauses: hiss estimated under the music at {jD['noise_db']} dBFS (real {20 * np.log10(0.004):.1f}), "
      f"marked 'less sure', amount held to {int(jD['strength'] * 100)}%")
check(sisdr(v13 + tp13, oD) > sisdr(v13 + tp13, yD) + 3 and rD["strong_db"] > -0.3 and rD["performance_share"] <= nj.SHARE_MAX,
      f"…and cleaning helps without hurting the music: +{sisdr(v13 + tp13, oD) - sisdr(v13 + tp13, yD):.1f} dB, "
      f"loud parts {rD['strong_db']} dB")
yE = v13 + hs13 * np.linspace(0.001, 0.012, len(v13)).astype(np.float32)
jE = nj.judge(yE, SR)
check(jE["kind"] == "changing" and jE["strength"] <= 0.3 and not jE["sure"] and "AI" in jE["why_pa"],
      f"noise that keeps changing ({jE['steady_db']} dB): said so, only a light {int(jE['strength'] * 100)}%, AI denoise suggested")
gap = np.concatenate([np.zeros(SR * 3, np.float32), yA])
jG = nj.judge(gap, SR)
check(jG["kind"] == "steady" and abs(jG["noise_db"] - jA["noise_db"]) < 1.5,
      "digital silence (a cut-in gap) is not mistaken for 'no noise'")
keep_ = nj.DETAIL_LOSS_MAX_DB
nj.DETAIL_LOSS_MAX_DB = 1.0
oS, rS, _ = nj.clean(yA, SR, jA, strength=0.9)
nj.DETAIL_LOSS_MAX_DB = 0.2
oN, rN, remN = nj.clean(yA, SR, jA, strength=0.9)
nj.DETAIL_LOSS_MAX_DB = keep_
check(len(rS["tries"]) > 1 and 0 < rS["strength"] < 0.9 and "ਪਹਿਰੇ" in rS.get("note_pa", "") and rS["detail_db"] >= -1.0
      and [t_["strength"] for t_ in rS["tries"]] == sorted([t_["strength"] for t_ in rS["tries"]], reverse=True),
      f"the guard: when quiet details would lose too much it steps the amount down ({[t_['strength'] for t_ in rS['tries']]}) and says so")
check(rN["strength"] == 0 and remN is None and np.array_equal(oN, yA) and "ਕੁਝ ਨਹੀਂ ਹਟਾਇਆ" in rN["note_pa"],
      "…and if even the lightest cleaning would cost too much, it removes nothing rather than harm the recording")
tones = [(s_, nj._losses(*(lambda P_: (P_, nj._smooth_power(P_)))(nj._stft_power(yA[: SR * 10], SR)), jA["profile"].astype(np.float64), s_))
         for s_ in (0.2, 0.5, 0.9)]
check(tones[0][1][2] > tones[1][1][2] > tones[2][1][2] and tones[0][1][0] >= tones[2][1][0],
      "more amount → more noise removed and never less detail lost (the trade the guard watches)")
long13 = np.tile(yA, 3)                                                   # 2 ਮਿੰਟ: ਟੁਕੜਿਆਂ ਵਿੱਚ ਸਫ਼ਾਈ
oL, rL, _ = nj.clean(long13, SR, jA, guard=False)
one = nj.clean(yA, SR, jA, guard=False)[0]
edge = int(nj.CHUNK_S * SR)
check(len(oL) == len(long13) and np.max(np.abs(oL[edge - 2000: edge + 30000] - np.tile(one, 3)[edge - 2000: edge + 30000])) < 0.01,
      "long recordings are cleaned in 20 s pieces with no seam at the joins")
st13 = np.stack([yA, yA[::-1].copy()], 1)
oSt = nj.clean(st13, SR, nj.judge(st13, SR))[0]
check(oSt.shape == st13.shape, "stereo in → stereo out")

pA = TMP / "hissy_voice.wav"
sf.write(str(pA), yA, SR)
iA = vr.rescue(str(pA), mode="voice", engine="none", opts={"smart_noise": True})
txtA = vr.report_text(iA)
jsA = json.loads((Path(iA["dir"]) / "info.json").read_text(encoding="utf-8"))
check("noise_removed" in iA["files"] and Path(iA["files"]["noise_removed"]).exists() and iA["report"]["noise"]["strength"] > 0
      and "🧠 ਸ਼ੋਰ" in txtA and "ਸੁਣ ਕੇ ਪਰਖੋ" in iA["labels"]["noise_removed"] and "noise_judgement" not in jsA["options"],
      "Voice Rescue with 🧠: cleans, reports the decision in words, and saves 'what was removed' to listen to")
check(iA["report"]["final"]["noise_floor_db"] < iA["report"]["before"]["noise_floor_db"] - 6,
      f"noise floor {iA['report']['before']['noise_floor_db']} → {iA['report']['final']['noise_floor_db']} dBFS")
pB = TMP / "clean_voice.wav"
sf.write(str(pB), yB, SR)
iB = vr.rescue(str(pB), mode="voice", engine="none", opts={"smart_noise": True})
check("noise_removed" not in iB["files"] and iB["report"]["noise"]["strength"] == 0 and "ਕੁਝ ਨਹੀਂ ਛੇੜਿਆ" in vr.report_text(iB),
      "…and on a clean recording 🧠 does nothing and says so (Pure stays pure)")
iOff = vr.rescue(str(pA), mode="voice", engine="none")
check("noise" not in iOff["report"] and "noise_removed" not in iOff["files"] and vr.DEFAULTS["smart_noise"] is False,
      "the engine's own defaults are unchanged (🧠 is switched on by the Studio's panel, not silently for old scripts)")
dA = ra.diagnose(str(pA))
fA = next(f_ for f_ in dA["findings"] if f_["key"] == "hiss")
check(fA["severity"] >= 1 and "ਖ਼ਾਲੀ ਥਾਵਾਂ" in fA["pa"] and "🧠" in fA["fix"] and dA["opts"]["smart_noise"],
      f"🔍 Check explains the noise finding: {fA['pa'][:80]}…")
quietA = np.concatenate([yA[: SR * 20] * 0.05, v13[: SR * 30] + 0.003 * hs13[: SR * 30]])
pQ = TMP / "loud_part_has_no_pause.wav"
sf.write(str(pQ), quietA, SR)
iP = ra.preview(str(pQ), mode="voice", engine="none", opts={"smart_noise": True})
jQ = nj.judge(vr.load(str(pQ)), SR)
check(iP["report"]["noise"]["pause_s"] == jQ["pause_s"] and iP["report"]["noise"]["asked"] == jQ["strength"],
      "⏱ the 30 s preview is cleaned with the decision made on the WHOLE recording (so the preview is honest)")

print(f"\n{'✅' if not BAD else '❌'} {len(OK)}/{len(OK) + len(BAD)} passed  ({time.time() - t0:.0f}s)")
for b in BAD:
    print("   ❌", b)
sys.exit(1 if BAD else 0)
