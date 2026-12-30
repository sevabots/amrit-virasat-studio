# -*- coding: utf-8 -*-
"""
test_arrange.py — 🎚 the Arrange engine, measured (2026-11-18)

Every check computes what the answer must be and compares the mix with it, sample by sample where possible:
clip placement and trim, fade shapes (Ardour's formulas), "later covers earlier" with a crossfade, mute / solo,
the pan law, volume automation without clicks, reverb send, ducking under a voice, stems that add up to the mix,
notes at the right pitch and time, MIDI import, video export, save / load with moved folders, undo / redo.
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401

import numpy as np          # noqa: E402
import soundfile as sf      # noqa: E402
import arrange as ar        # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="arrange_"))
SR = ar.SR
OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def db(x):
    return 20 * math.log10(max(1e-12, float(x)))


def rms(y):
    return float(np.sqrt(np.mean(np.square(y)))) if len(y) else 0.0


def tone(name, f, secs, amp=0.5, stereo=False, sr=SR):
    t = np.arange(int(secs * sr)) / sr
    y = (amp * np.sin(2 * np.pi * f * t)).astype(np.float32)
    if stereo:
        y = np.stack([y, y * 0.5], 1)
    p = TMP / name
    sf.write(str(p), y, sr, subtype="FLOAT")
    return str(p)


def dry(proj):
    """A project with no master processing, so the mix can be compared exactly."""
    proj["master"].update(limiter=False, target_lufs=None, gain_db=0.0)
    return proj


def freq(y, sr=SR):
    y = y.mean(axis=1) if y.ndim == 2 else y
    w = np.hanning(len(y))
    sp = np.abs(np.fft.rfft(y * w, n=1 << 17))
    return float(np.argmax(sp) * sr / (1 << 17))


t0 = time.time()
A = tone("a440.wav", 440, 4.0)
B = tone("b660.wav", 660, 4.0)
C48 = tone("c48k.wav", 330, 2.0, sr=48000)
ST = tone("stereo.wav", 550, 2.0, stereo=True)

print("\n1. Clips: place, trim, split — the file is never changed")
P = dry(ar.new_project(bpm=120))
T1 = ar.new_track(P, "audio")
c = ar.add_file_clip(P, T1, A, start=1.0)
src = sf.read(A, dtype="float32")[0]
y = ar.mix(P, 0, 5.0)
check(np.max(np.abs(y[:SR - 2])) < 1e-6 and np.allclose(y[SR:SR + 1000, 0], src[:1000], atol=1e-5),
      "a clip placed at 1.0 s: silence before it, the file sample-exact from 1.0 s (centre pan = 0 dB)")
ar.trim_clip(P, c["id"], left=2.0)
y = ar.mix(P, 0, 5.0)
check(abs(c["offset"] - 1.0) < 1e-9 and abs(c["length"] - 3.0) < 1e-9 and np.allclose(y[2 * SR:2 * SR + 500, 0], src[SR:SR + 500], atol=1e-5),
      "trim left to 2.0 s: offset 1.0 s into the file, length 3.0 s, sound continues exactly")
ar.trim_clip(P, c["id"], right=10.0)
check(abs(ar.clip_end(c) - 5.0) < 1e-9, "trim right cannot pass the end of the file (clip ends at 5.0 s)")
before = sf.read(A, dtype="float32")[0]
l, r = ar.split_clip(P, c["id"], 3.5)
y2 = ar.mix(P, 0, 5.0)
check(np.allclose(y, y2, atol=1e-6) and abs(r["offset"] - 2.5) < 1e-9 and np.array_equal(before, sf.read(A, dtype="float32")[0]),
      "split at 3.5 s: two clips that sound exactly like the one before; the file on disk is untouched")
try:
    ar.split_clip(P, l["id"], 0.2)
    check(False, "a split outside the clip is refused")
except ValueError:
    check(True, "a split outside the clip is refused")
d = ar.duplicate_clip(P, r["id"])
check(abs(d["start"] - ar.clip_end(r)) < 1e-9 and ar.project_length(P) > 6.4, "duplicate goes right after the original")
y48 = ar.load_audio(C48)
check(abs(len(y48) - 2.0 * SR) <= 2 and abs(freq(y48) - 330) < 1.0, "a 48 kHz file is resampled to 44.1 kHz (length and pitch right)")
check(ar.snap(1.13, P, "beat") == 1.0 and abs(ar.snap(1.13, P, "quarter") - 1.125) < 1e-9 and ar.snap(1.13, P, "off") == 1.13
      and ar.snap(2.9, P, "bar") == 2.0, "snap: beat / ¼ beat / off / bar at 120 BPM")

print("\n2. Fades — Ardour's shapes, and a later clip covers an earlier one")
n = 1000
lin, cp, fast, slow = (ar.fade_curve(n, k) for k in ("linear", "constant_power", "fast", "slow"))
x = (np.arange(n) + 0.5) / n
check(np.allclose(cp, np.sin(x * np.pi / 2), atol=1e-6) and np.allclose(ar.fade_curve(n, "constant_power", out=True), cp[::-1]),
      "constant power = sin(x·π/2) in, mirrored out")
mid = n // 2
check(abs(cp[mid] ** 2 + cp[::-1][mid] ** 2 - 1) < 0.01 and abs(lin[mid] + lin[::-1][mid] - 1) < 0.01,
      "a constant-power crossfade keeps the power (sin²+cos² = 1); a linear one keeps the amplitude")
check(fast[mid] > lin[mid] > slow[mid] and lin[0] < 0.01 and lin[-1] > 0.99, "fast rises early, slow rises late")
P2 = dry(ar.new_project())
T = ar.new_track(P2, "audio")
c1 = ar.add_file_clip(P2, T, A, 0.0)
c1["fade_in"], c1["fade_in_shape"] = 1.0, "linear"
y = ar.mix(P2, 0, 2.0)
env = np.abs(y[:SR, 0]) / 0.5
peaks_t = [np.max(env[i:i + 200]) for i in range(0, SR - 200, SR // 10)]
check(all(abs(p - (i * 0.1 + 0.005)) < 0.03 for i, p in enumerate(peaks_t)), "a 1 s linear fade-in rises 0 → 1 in a straight line")
c2 = ar.add_file_clip(P2, T, B, 2.0)
y = ar.mix(P2, 0, 4.5)
seg = y[int(2.5 * SR):int(3.5 * SR), 0]
check(abs(freq(seg) - 660) < 2 and rms(seg) > 0.3, "a later clip on the same track covers the earlier one (only 660 Hz under it)")
c2["fade_in"], c2["fade_in_shape"] = 1.0, "constant_power"
y = ar.mix(P2, 0, 4.5)
a440 = sf.read(A, dtype="float32")[0]
b660 = sf.read(B, dtype="float32")[0]
k = int(2.5 * SR)
g = np.sin(((k - 2 * SR) + 0.5) / SR * np.pi / 2)
expect = a440[k] * (1 - g) + b660[k - 2 * SR] * g
check(abs(y[k, 0] - expect) < 1e-4, "…its fade-in becomes a crossfade into the clip under it (sample-exact at 2.5 s)")

print("\n3. Mixer: mute, solo, pan law, volume, automation, reverb")
P3 = dry(ar.new_project())
ta, tb = ar.new_track(P3, "audio"), ar.new_track(P3, "audio")
ar.add_file_clip(P3, ta, A, 0)
ar.add_file_clip(P3, tb, B, 0)
both = ar.mix(P3, 0, 2)
ta["mute"] = True
y = ar.mix(P3, 0, 2)
check(abs(freq(y) - 660) < 2 and ar.audible(P3) == {tb["id"]}, "mute: the muted track is silent")
ta["mute"], ta["solo"] = False, True
y = ar.mix(P3, 0, 2)
check(abs(freq(y) - 440) < 2 and ar.audible(P3) == {ta["id"]}, "solo: only the soloed track is heard")
ta["solo"] = False
ta["pan"] = -1.0
y = ar.mix(P3, 0, 1, only=ta["id"])
check(rms(y[:, 1]) < 1e-6 and abs(db(rms(y[:, 0])) - db(rms(a440[:SR]) * math.sqrt(2))) < 0.05,
      "pan hard left: nothing on the right, the left +3 dB (constant-power law, 0 dB in the middle)")
ta["pan"] = 0.0
ta["volume_db"] = -6.0
y = ar.mix(P3, 0, 1, only=ta["id"])
check(abs(db(rms(y[:, 0])) - db(rms(a440[:SR])) + 6.0) < 0.02, "volume −6 dB measured −6.0 dB")
ta["volume_db"] = 0.0
ta["automation"]["volume"] = [[0.0, 0.0], [1.0, -20.0]]
y = ar.mix(P3, 0, 2, only=ta["id"])
end_db = db(rms(y[int(1.2 * SR):int(1.8 * SR), 0])) - db(rms(a440[:SR]))
mid_db = db(rms(y[int(0.45 * SR):int(0.55 * SR), 0])) - db(rms(a440[:SR]))
check(abs(end_db + 20) < 0.1 and abs(mid_db + 10) < 0.6, f"automation 0 → −20 dB over 1 s: −{-mid_db:.1f} dB half way, −{-end_db:.1f} dB after")
ta["automation"] = {"volume": [[0.0, 0.0], [1.0, -40.0]], "mode": "discrete"}
y = ar.mix(P3, 0, 2, only=ta["id"])
jump = np.max(np.abs(np.diff(y[SR - 300:SR + 600, 0])))
step = np.max(np.abs(np.diff(a440[SR - 300:SR + 600])))
check(jump <= step * 1.05, "a sudden step in automation is ramped over 5 ms — no click (largest sample jump ≤ the tone's own)")
ta["automation"] = {"volume": [], "mode": "linear"}
ta["reverb"] = 0.6
yr = ar.mix(P3, 0, 6, only=ta["id"])
check(rms(yr[int(4.3 * SR):int(5.5 * SR)]) > 1e-3 and rms(both[:0]) == 0.0,
      f"reverb send: a tail goes on after the clip ends ({db(rms(yr[int(4.3 * SR):int(5.5 * SR)])):.0f} dBFS at 4.3–5.5 s)")
ta["reverb"] = 0.0
ta["low_cut"] = 1000.0
y = ar.mix(P3, 0, 1, only=ta["id"])
check(db(rms(y[2000:, 0])) - db(rms(a440[2000:SR])) < -14, "low cut at 1 kHz takes the 440 Hz tone down by more than 14 dB")
ta["low_cut"] = 0.0

print("\n4. 🦆 Ducking: background music goes down under a voice")
P4 = dry(ar.new_project())
voice_y = np.zeros(int(6 * SR), np.float32)
tt = np.arange(int(2 * SR)) / SR
voice_y[2 * SR:4 * SR] = 0.4 * np.sin(2 * np.pi * 220 * tt)
sf.write(str(TMP / "voice.wav"), voice_y, SR)
music = tone("music.wav", 880, 6.0, amp=0.3)
tv, tm = ar.new_track(P4, "audio", "ਬੋਲ"), ar.new_track(P4, "audio", "ਸੰਗੀਤ")
ar.add_file_clip(P4, tv, str(TMP / "voice.wav"), 0)
ar.add_file_clip(P4, tm, music, 0)
tm["duck"] = {"under": tv["id"], "amount_db": 12.0}
y = ar.mix(P4, 0, 6, only=tm["id"])
free = db(rms(y[int(0.5 * SR):int(1.5 * SR), 0]))
under = db(rms(y[int(2.6 * SR):int(3.6 * SR), 0]))
after = db(rms(y[int(5.0 * SR):int(5.8 * SR), 0]))
check(abs((free - under) - 12) < 0.6 and abs(after - free) < 0.3,
      f"music {free - under:.1f} dB lower while the voice speaks, back to full after it ({after - free:+.1f} dB)")
ar.remove_track(P4, tv["id"])
check(tm["duck"]["under"] is None, "removing the voice track also clears the ducking that pointed to it")

print("\n5. Stems add up to the mix; master")
P5 = dry(ar.new_project())
for f, pan in ((A, -0.4), (B, 0.3), (ST, 0.0)):
    tr = ar.new_track(P5, "audio")
    ar.add_file_clip(P5, tr, f, 0.5)
    tr["pan"] = pan
full = ar.mix(P5)
fs = ar.stems(P5, str(TMP / "stems"))
summed = sum(sf.read(f, dtype="float32")[0] for f in fs)
check(len(fs) == 3 and np.max(np.abs(summed - full)) < 2e-4, f"{len(fs)} stems summed = the mix (largest difference {np.max(np.abs(summed - full)):.1e}, 24-bit)")
P5["master"].update(limiter=True, ceiling_db=-1.0)
for tr in P5["tracks"]:
    tr["volume_db"] = 12.0
y = ar.mix(P5)
check(np.max(np.abs(y)) <= ar.db_to_lin(-1.0) * 1.02, f"master limiter: peaks held at −1 dBFS (got {db(np.max(np.abs(y))):.2f})")
P5["master"].update(limiter=False, target_lufs=-16.0)
try:
    import pyloudnorm as pyln
    L = pyln.Meter(SR).integrated_loudness(ar.mix(P5).astype(np.float64))
    check(abs(L + 16) < 0.3, f"master loudness target −16 LUFS measured {L:.1f}")
except ImportError:
    print("  ⚠️ pyloudnorm not installed — loudness target not measured")
r = ar.render(P5, str(TMP / "mix.mp3"))
check(Path(r["file"]).exists() and Path(r["file"]).stat().st_size > 10000, "render to MP3 (through ffmpeg)")

print("\n6. 🎹 Notes")
P6 = dry(ar.new_project(bpm=120))
tn = ar.new_track(P6, "notes")
check(tn["instrument"] == "harmonium" and ar.note_name(60, 60).startswith("ਸ") and ar.note_name(67, 60).startswith("ਪ")
      and "(G4)" in ar.note_name(67, 60), "note names in swar relative to Sa, with the western name")
cl = ar.add_notes_clip(P6, tn, 2, 2, [{"pitch": 69, "start": 2.0, "length": 2.0, "vel": 0.8}])
y = ar.mix(P6, 0, 4.0)
on = np.argmax(np.abs(y[:, 0]) > 0.01) / SR
check(abs(on - 2.0) < 0.02 and abs(freq(y[int(2.3 * SR):int(2.9 * SR)]) - 440) < 2,
      f"A4 written at beat 2 of a clip that starts at beat 2 (120 BPM) sounds at {on:.2f} s, measured {freq(y[int(2.3 * SR):int(2.9 * SR)]):.1f} Hz")
for inst in ar.INSTRUMENTS:
    tn["instrument"] = inst
    yy = ar.mix(P6, 0, 4.0)
    if not (np.isfinite(yy).all() and np.max(np.abs(yy)) > 0.05):
        check(False, f"instrument {inst} makes sound")
        break
else:
    check(True, f"all {len(ar.INSTRUMENTS)} built-in instruments make sound (harmonium, bansuri, pad, bass, pluck, sine)")
tn["instrument"] = "harmonium"
before_split = ar.mix(P6, 0, 4.0)
l2, r2 = ar.split_clip(P6, cl["id"], 1.5)
after_split = ar.mix(P6, 0, 4.0)
check(not l2["notes"] and len(r2["notes"]) == 1 and np.max(np.abs(after_split - before_split)) < 1e-4,
      "split before a note: the note moves to the right-hand clip and still sounds at the same moment")
try:
    import mido
    mf = mido.MidiFile()
    trk = mido.MidiTrack()
    mf.tracks.append(trk)
    trk.append(mido.MetaMessage("track_name", name="melody"))
    for nn in (60, 62, 64):
        trk.append(mido.Message("note_on", note=nn, velocity=100, time=0))
        trk.append(mido.Message("note_off", note=nn, velocity=0, time=mf.ticks_per_beat))
    mf.save(str(TMP / "m.mid"))
    P7 = ar.new_project()
    made = ar.import_midi(P7, str(TMP / "m.mid"))
    ns = made[0]["clips"][0]["notes"]
    check(len(made) == 1 and [x["pitch"] for x in ns] == [60, 62, 64] and [x["start"] for x in ns] == [0.0, 1.0, 2.0],
          "MIDI import: one notes track, 3 notes at beats 0 / 1 / 2")
except ImportError:
    print("  ⚠️ mido not installed — MIDI import not tested")

print("\n7. 🎬 Video under the mix")
vid = TMP / "clip.mp4"
rr = subprocess.run([ar.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=3",
                     "-f", "lavfi", "-i", "sine=frequency=300:duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-shortest", str(vid)], capture_output=True)
if rr.returncode == 0:
    P8 = dry(ar.new_project())
    tvd = ar.new_track(P8, "video")
    vc = ar.add_file_clip(P8, tvd, str(vid), 1.0)
    tbg = ar.new_track(P8, "audio", "bg")
    ar.add_file_clip(P8, tbg, B, 0.0)
    check(vc["type"] == "video" and abs(vc["file_length"] - 3.0) < 0.1, "a video file on a video track: its sound is a clip, its picture is kept")
    out = ar.export_video(P8, str(TMP / "out.mp4"))
    pr = subprocess.run([ar.FFPROBE, "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json", out["file"]],
                        capture_output=True, text=True)
    info = json.loads(pr.stdout)
    kinds = sorted(s["codec_type"] for s in info["streams"])
    dur = float(info["format"]["duration"])
    check(kinds == ["audio", "video"] and abs(dur - 4.0) < 0.15,
          f"export: MP4 with picture + the mix, {dur:.2f} s (black for 1 s before the video starts, as on the timeline)")
else:
    print("  ⚠️ ffmpeg could not make a test video — skipped")

print("\n8. Project file and undo")
proj_dir = TMP / "song"
proj_dir.mkdir()
shutil.copy(A, proj_dir / "a.wav")
P9 = ar.new_project("ਪਰਖ")
t9 = ar.new_track(P9, "audio")
ar.add_file_clip(P9, t9, str(proj_dir / "a.wav"), 0.5)
ar.add_file_clip(P9, t9, B, 3.0)                      # outside the folder → absolute path
pth = ar.save(P9, str(proj_dir / "ਪਰਖ"))
raw = json.loads(Path(pth).read_text(encoding="utf-8"))
check(pth.endswith(ar.PROJECT_EXT) and raw["tracks"][0]["clips"][0]["file"] == "a.wav" and os.path.isabs(raw["tracks"][0]["clips"][1]["file"]),
      "saved: a file inside the project folder is stored by its relative name, one outside by full path")
moved = TMP / "moved_song"
shutil.move(str(proj_dir), str(moved))
P10, missing = ar.load(str(moved / Path(pth).name))
check(not missing and P10["tracks"][0]["clips"][0]["file"] == str((moved / "a.wav").resolve()),
      "the whole folder moved elsewhere: the project still finds its file")
os.remove(B)
P11, missing = ar.load(str(moved / Path(pth).name))
y = ar.mix(dry(P11), 0, 1.0) if False else None
check(len(missing) == 1 and P11["tracks"][0]["clips"][1]["missing"] and len(P11["tracks"][0]["clips"]) == 2,
      "a missing file is reported and its clip kept (marked), nothing lost")
tone("b660.wav", 660, 4.0)
H = ar.History(P9)
t2 = ar.new_track(P9, "notes")
H.push(P9, "ਨਵਾਂ ਟ੍ਰੈਕ")
ar.add_notes_clip(P9, t2, 0, 1, [{"pitch": 60, "start": 0, "length": 1, "vel": .8}])
H.push(P9, "ਧੁਨ")
s1, lab1 = H.undo()
s0, lab0 = H.undo()
check(len(s1["tracks"]) == 2 and not s1["tracks"][1]["clips"] and len(s0["tracks"]) == 1 and (lab1, lab0) == ("ਧੁਨ", "ਨਵਾਂ ਟ੍ਰੈਕ"),
      "undo twice: back through 'notes' and 'new track'")
s2, _ = H.redo()
check(len(s2["tracks"]) == 2 and H.can_redo() and not (s2 is P9), "redo brings the step back (a copy, not the live project)")
H.push(s2, "ਹੋਰ")
check(not H.can_redo(), "a new edit after undo drops the redo branch (as in every editor)")

print("\n9. Speed")
P12 = dry(ar.new_project())
long = tone("long.wav", 220, 180.0, amp=0.2)
for i in range(8):
    tr = ar.new_track(P12, "audio")
    ar.add_file_clip(P12, tr, long, i * 0.5)
    tr["low_cut"] = 80.0
ts = time.time()
ar.mix(P12)
first = time.time() - ts
P12["tracks"][0]["volume_db"] = -3.0
ts = time.time()
ar.mix(P12)
again = time.time() - ts
check(again < first * 0.6, f"8 tracks × 3 min: first mix {first:.1f} s; after a volume change {again:.1f} s (each track's sound is kept)")

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
for b in BAD:
    print("   ❌", b)
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if BAD else 0)
