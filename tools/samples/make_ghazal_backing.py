"""Sample "Ghalib with a Studio tanpura": a tanpura-style pattern (Pa Sa' Sa' Sa, pluck) and a quiet harmonium
drone (Sa + Pa) in the reciter's key (A, from the Studio's pitch tools), made in the Arrange engine. Voice Rescue
then puts it under the public-domain LibriVox recitation of Ghalib's "Dard minnat-kash-e-dawa na hua" (mode
new_music, engine none: the recording is already voice only).
Run with the Studio's Python, from the Studio folder:  python make_ghazal_backing.py SECONDS OUT.wav
"""
import sys

import amrit_paths
amrit_paths.setup()
import arrange as A  # noqa: E402

secs, out = float(sys.argv[1]), sys.argv[2]
BPM = 60                                   # one tanpura pluck per second
SA = 45                                    # A2 = 110 Hz, the recitation's centre (median f0 107 Hz)
p = A.new_project("Ghalib · tanpura", bpm=BPM, beats_per_bar=4)
bars = int(secs // 4) + 1

tan = A.new_track(p, "notes", "ਤਾਨਪੁਰਾ · tanpura (pluck)")
tan["instrument"], tan["reverb"], tan["volume_db"] = "pluck", 0.6, -10.0
cycle = [SA + 7, SA + 12, SA + 12, SA]    # Pa  Sa'  Sa'  Sa
notes = [{"pitch": cycle[i % 4], "start": i, "length": 1.9, "vel": 0.55} for i in range(bars * 4)]
A.add_notes_clip(p, tan, 0, bars, notes, "ਤਾਨਪੁਰਾ")

drone = A.new_track(p, "notes", "ਹਾਰਮੋਨੀਅਮ · drone")
drone["instrument"], drone["reverb"], drone["volume_db"] = "harmonium", 0.5, -20.0
held = [{"pitch": n, "start": b * 8, "length": 8.0, "vel": 0.35} for b in range(bars // 2 + 1) for n in (SA, SA + 7)]
A.add_notes_clip(p, drone, 0, bars, held, "ਸ + ਪ")

A.render(p, out, end=secs)
print("backing:", out)
