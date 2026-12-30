# -*- coding: utf-8 -*-
"""
test_sur_cents.py — live sur judge acceptance test (2026-12-10)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Feeds synthetic tones at known cents offsets through YIN and the live summary, and checks:
  • every swar, including tivra Ma, maps to the right name and target;
  • the per-instrument windows (voice, harmonium, dayan, bayan, dhol, bansuri registers, violin) accept
    just inside and reject just outside the research table;
  • Nagara has no Sa requirement; voice/harmonium still accept the equal-tempered position;
  • median |cents error| over all 12 swars is ≤5¢ (and no single swar bias is ≥5¢);
  • a kharaj Sa of 61.7 Hz is trackable, and Tracker.feed() actually uses SwarLock.

Run: .venv/bin/python tools/test_sur_cents.py
"""
from __future__ import annotations

import math
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for sub in ("", "engines/music", "engines/media"):
    p = str(ROOT / sub) if sub else str(ROOT)
    if p not in sys.path:
        sys.path.insert(0, p)

# Never read or write the owner's real Sa settings.
os.environ["AMRIT_SUR_FILE"] = str(Path(tempfile.mkdtemp(prefix="sur_cents_")) / "sur.json")

import sur            # noqa: E402
import pitch_live as pl  # noqa: E402

SR = 22050
SA = sur.from_note("C#", 3)          # 138.59 Hz, the male Sa used by the sur tests
FRAME = 1024
HOP = 256
T0 = time.time()
PASS = FAIL = 0


def check(ok: bool, msg: str):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  ✅ {msg}")
    else:
        FAIL += 1
        print(f"  ❌ {msg}")


def tone(hz: float, dur: float = 0.35, sr: int = SR) -> np.ndarray:
    """A small harmonic tone; enough for YIN without any library renderer."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    y = (np.sin(2 * np.pi * hz * t) + 0.35 * np.sin(4 * np.pi * hz * t)
         + 0.15 * np.sin(6 * np.pi * hz * t))
    fade = min(64, n // 4)
    y[:fade] *= np.linspace(0, 1, fade)
    y[-fade:] *= np.linspace(1, 0, fade)
    return (0.35 * y).astype(np.float32)


def yin_errors(hz: float, dur: float = 0.35) -> list[float]:
    """Every frame's cents error for a steady synthetic tone."""
    y = tone(hz, dur)
    errs = []
    for i in range(0, len(y) - FRAME, HOP):
        f, _clar = pl.yin(y[i:i + FRAME], SR)
        if f:
            errs.append(1200.0 * math.log2(f / hz))
    return errs


def on_share(instrument: str, swar: str, cents: float, tuning: str = "just") -> float:
    """Judge a steady 0.4 s note of `swar` at `cents` off its scale target."""
    hz = SA * sur.ratio(swar, tuning) * 2 ** (cents / 1200.0)
    points = [(round(i * 0.01, 3), hz, 0.6) for i in range(40)]
    return pl.summary(points, SA, tuning=tuning, instrument=instrument, min_frames=1)["on_share"]


print("\n1. Swar map (tivra Ma is the sur key 'ma', not 'Ma#')")
for pc in range(12):
    name = pl.SWAR_EN[pc]
    check(sur.SWAR_SEMI.get(name) == pc, f"pc {pc}: SWAR_EN {name!r} is a sur key")
check(pl.SWAR_EN[6] == "ma", "tivra Ma is 'ma' (was 'Ma#', which fell back to Sa)")
check(abs(1200.0 * math.log2(sur.ratio("ma", "just")) - 590.22) < 0.01,
      f"just tivra Ma = {1200.0 * math.log2(sur.ratio('ma', 'just')):.2f}¢ (45/32)")
tiv = pl.swar_of(SA * 45 / 32, SA, tuning="just")
check(tiv["name"] == "ma" and tiv["pc"] == 6 and abs(tiv["off"]) < 0.2,
      f"tivra Ma tone → {tiv['name']} pc {tiv['pc']}, {tiv['off']:+.1f}¢ off its own target (not Sa)")

print("\n2. YIN reaches the kharaj Sa (was fmin=70 Hz)")
for hz in (61.7, 65.4):
    errs = yin_errors(hz, 0.6)
    med = float(np.median(errs)) if errs else 999.0
    check(len(errs) >= 8 and abs(med) <= 5.0,
          f"{hz:.1f} Hz: {len(errs)} frames, median {med:+.2f}¢ (≤5¢)")

print("\n3. Every swar at its just target (median |error| ≤5¢)")
med_abs = []
for pc in range(12):
    sw = sur.SEMI_TO_SWAR[pc]
    target = SA * sur.ratio(sw, "just")
    errs = yin_errors(target)
    med = float(np.median(errs)) if errs else 999.0
    med_abs.append(abs(med))
    got = pl.swar_of(target, SA, tuning="just")
    check(got["name"] == sw and abs(got["off"]) < 0.2 and abs(med) <= 5.0,
          f"{sw:>2}: target {target:7.2f} Hz, YIN {med:+.2f}¢, judge {got['name']} {got['off']:+.1f}¢")
overall = float(np.median(med_abs))
check(overall <= 5.0, f"median |error| over all 12 swars = {overall:.2f}¢ (≤5¢)")
check(max(med_abs) < 5.0, f"worst single-swar |bias| = {max(med_abs):.2f}¢ (<5¢)")

print("\n4. Per-instrument windows: just inside accepted, just outside rejected")
cases = [
    # instrument,        swar, cents, accepted
    ("voice",             "Sa",  11, True),
    ("voice",             "Sa",  13, False),
    ("voice",             "Sa", -11, True),
    ("voice",             "Sa", -13, False),
    ("voice",             "ma",  14, True),
    ("voice",             "ma",  26, False),
    ("harmonium",         "Sa",  17, True),
    ("harmonium",         "Sa",  19, False),
    ("dayan",             "Sa",   9, True),
    ("dayan",             "Sa",  11, False),
    ("dayan_lab",         "Sa",   4, True),
    ("dayan_lab",         "Sa",   6, False),
    ("bayan",             "Sa",  14, True),
    ("bayan",             "Sa",  16, False),
    ("dhol",              "Sa",  14, True),
    ("dhol",              "Sa",  16, False),
    ("bansuri",           "Ga",   9, True),
    ("bansuri",           "Ga",  11, False),
    ("bansuri_overblown", "Ga",  14, True),
    ("bansuri_overblown", "Ga",  16, False),
    ("Bansuri, overblown", "Ga", 14, True),   # alias normalisation + same window
    ("bansuri_half_hole", "ga",  24, True),
    ("bansuri_half_hole", "ga",  26, False),
    ("violin",            "Sa",   4, True),
    ("violin",            "Sa",   6, False),
    ("violin_stopped",    "Ga",   9, True),
    ("violin_stopped",    "Ga",  11, False),
    ("nagara",            "Sa", 200, True),
]
for instrument, swar, cents, want in cases:
    got = on_share(instrument, swar, cents)
    win = sur.tolerance_cents(swar, instrument=instrument)
    win_txt = f"±{win:.0f}¢" if math.isfinite(win) else "no Sa"
    check((got == 1.0) if want else (got == 0.0),
          f"{instrument:<18} {swar:<2} {cents:+4.0f}¢ → {'accept' if got else 'reject'} "
          f"(wanted {'accept' if want else 'reject'}, window {win_txt})")

print("\n5. Harmonium dual-scale; tivra Ma in the live summary")
h = sur.accept_dual("Ga", SA * 2 ** (400 / 1200.0), SA, tuning="just", instrument="harmonium")
check(h["ok"], f"harmonium accepts equal Ga (off {h['off']:+.1f}¢, which={h['which']})")
d = sur.accept_dual("ga", SA * 2 ** (300 / 1200.0), SA, tuning="just", instrument="voice")
check(d["ok"] and d["which"] == "equal",
      f"voice accepts the equal-tempered komal ga via dual mode (off {d['off']:+.1f}¢, which={d['which']})")
b = sur.accept_dual("Ga", SA * 2 ** (400 / 1200.0), SA, tuning="just", instrument="bansuri")
check(not b["ok"], f"bansuri does not accept equal Ga (off {b['off']:+.1f}¢)")
n = sur.accept_dual("Sa", SA * 2, SA, tuning="just", instrument="nagara")
check(n["ok"] and n["which"] == "none", "nagara has no Sa check")
# A real tivra Ma must be on tune; the old 'Ma#' key judged it 590¢ off Sa and rejected it.
tiv_hz = SA * 45 / 32
pts = [(round(i * 0.01, 3), tiv_hz, 0.6) for i in range(40)]
r = pl.summary(pts, SA, tuning="just", instrument="voice")
check(r["on_share"] == 1.0 and r["swars"] and r["swars"][0]["name"] == "ma",
      f"live summary: tivra Ma on-share {r['on_share'] * 100:.0f}%, row {r['swars'][0]['name']} {r['swars'][0]['off']:+.1f}¢")

print("\n6. Tracker.feed() uses the SwarLock (25¢) and keeps the live label")
n1, n2 = int(0.25 * SR), int(0.35 * SR)
freq = np.r_[np.full(n1, SA), np.full(n2, SA * 2 ** (56 / 1200.0))]
y = (0.35 * np.sin(2 * np.pi * np.cumsum(freq) / SR)).astype(np.float32)  # phase-continuous, no gap
tr = pl.Tracker(SR, sa_hz=SA)
tr.feed(y)
last = tr.last_swar["name"] if tr.last_swar else None
check(tr.swar_lock.locked is not None and last == "Sa",
      f"Tracker lock: Sa → 56¢ stays {last} (no flicker to re); lock object live")

print(f"\n{PASS}/{PASS + FAIL} ਠੀਕ · {time.time() - T0:.1f}s")
sys.exit(1 if FAIL else 0)
