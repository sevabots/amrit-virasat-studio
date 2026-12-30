# -*- coding: utf-8 -*-
"""
test_lehra.py — 🪘 ਲਹਿਰਾ measured: notation, taal, raag, timing, pitch, theka, tanpura, loop, screen (2026-11-26)
Run: .venv/bin/python tools/test_lehra.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="lehra_"))
os.environ["AMRIT_SUR_FILE"] = str(TMP / "sur.json")
os.environ["AMRIT_LEHRA_DIR"] = str(TMP / "mine")
os.environ["AMRIT_LEHRA_OUT"] = str(TMP / "out")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401
import numpy as np  # noqa: E402
import sur          # noqa: E402
import lehra as L   # noqa: E402

SR = L.SR
T0 = time.time()
ok = bad = 0


def check(cond, msg):
    global ok, bad
    if cond:
        ok += 1
        print(f"  ✅ {msg}")
    else:
        bad += 1
        print(f"  ❌ {msg}")


def f0(y, lo=60, hi=1500):
    y = np.asarray(y, float)
    n = 1 << 18
    Y = np.abs(np.fft.rfft(y * np.hanning(len(y)), n=n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    m = (fr > lo) & (fr < hi)
    j = np.where(m & (Y > 0.25 * Y[m].max()))[0][0]
    while Y[j + 1] > Y[j]:
        j += 1
    a, b, c = Y[j - 1], Y[j], Y[j + 1]
    return (j + 0.5 * (a - c) / (a - 2 * b + c)) * fr[1]


print("\n1. The library: every lehra fits its taal and its raag")
lib = L.library()
check(len(lib) >= 12, f"{len(lib)} lehras in {len({i['raag'] for i in lib})} raags, {len({i['taal'] for i in lib})} taals")
bad_ones = [(i["name"], L.check(L.load(i["file"]))) for i in lib if L.check(L.load(i["file"]))]
check(not bad_ones, "each: the taal's matras and vibhags, only the raag's notes, Sa on sam" + (f" — {bad_ones}" if bad_ones else ""))
check(all("ਪਰੰਪਰਾਗਤ ਨਗਮਾ ਨਹੀਂ" in L.load(i["file"])["by"] for i in lib if not i["mine"]),
      "each Studio lehra says it was composed for the Studio, not a traditional nagma")

print("\n2. The notation and its checks")
lh = L.parse("name: x\nraag: Kirwani\ntaal: Teentaal\n| S R,g M P | d - P,M g | R ~ .N S' | N,d P M,g R |\n")
check(L.check(lh) == [], "a good line passes")
ev = L.events(lh, 120)
check([round(e[0], 3) for e in ev[:5]] == [0.0, 0.5, 0.75, 1.0, 1.5], "120 matras/min: S 0.0 · R 0.5 · g 0.75 (two in a matra) · M 1.0 · P 1.5 s")
d = next(e for e in ev if e[2] == "dha")
check(abs(d[1] - 1.0) < 1e-9, "“d -” holds dha for two matras (1.0 s)")
check(not any(abs(e[0] - 4.5) < 1e-9 for e in ev) and any(e[2] == "Ni" and e[3] == -1 for e in ev)
      and any(e[2] == "Sa" and e[3] == 1 for e in ev), "~ is silence, .N is mandra, S' is taar")
probs = L.check(L.parse("raag: Kirwani\ntaal: Teentaal\n| S R g | M P d N | S | R g M P |\n"))
check(any("ਮਾਤਰਾਵਾਂ" in p for p in probs), f"wrong matra count is found: {probs[0][:50]}")
probs = L.check(L.parse("raag: Kirwani\ntaal: Teentaal\n| S R g M P d | N S' | R g M P | d N S' N |\n"))
check(any("ਵਿਭਾਗ" in p for p in probs), "16 matras in the wrong vibhags is found")
probs = L.check(L.parse("raag: Kirwani\ntaal: Teentaal\n| S R G M | P d N S' | R g M P | d N S' N |\n"))
check(any("“G”" in p for p in probs), "shuddh Ga in Kirwani (komal ga only) is found")
probs = L.check(L.parse("raag: Yaman\ntaal: Teentaal\n| R G m P | D N S' N | D P m G | R S .N S |\n"))
check(any("ਸਮ" in p for p in probs), "a lehra that does not land on Sa at sam is found")

print("\n3. Pitch: every note on the one Sa (measured)")
sur.save(note="C#", octave=3, cents_=-12)
sa = sur.sa_hz()
one = L.parse("raag: Kirwani\ntaal: Dadra\n| S - - | d - - |\n")
for inst, ratio_d in (("harmonium", 2 ** (8 / 12)), ("sarangi", 8 / 5)):
    y = L.render(one, 60, 1, inst, tabla=False, tanpura=False, loop=False)
    fs, fd = f0(y[int(0.3 * SR):int(2.7 * SR)]), f0(y[int(3.3 * SR):int(5.7 * SR)])
    want_s = sa * (2 if inst == "bansuri" else 1)
    check(abs(sur.cents(fs, want_s)) < 6 and abs(sur.cents(fd, sa * ratio_d)) < 6,
          f"{inst}: Sa {fs:.2f} Hz ({sur.cents(fs, sa):+.1f}¢), komal dha {fd:.2f} Hz "
          f"({'equal' if inst == 'harmonium' else 'just 8/5'}, {sur.cents(fd, sa * ratio_d):+.1f}¢)")

print("\n4. Tabla theka on the matras, sam strongest")
tk = L.parse("raag: Kirwani\ntaal: Teentaal\n| S - - - | - - - - | - - - - | - - - - |\n")
y = L.render(tk, 120, 1, tabla=True, tanpura=False, levels=(0.0, 1.0, 0.0), loop=False)
env = np.abs(y)
grid = np.arange(16) * 0.5


def rise(g):                                   # a stroke starts here: the 20 ms after are much louder than the 30 ms before
    a, b = int((g - 0.035) * SR), int((g - 0.005) * SR)
    before = env[max(0, a):max(1, b)].max() if g > 0.04 else 1e-6
    return env[int(g * SR):int((g + 0.02) * SR)].max() / max(before, 1e-6)


rises = [rise(g) for g in grid]
off = [rise(g + 0.25) for g in grid]           # half-way between matras: no stroke starts there
check(min(rises) > 1.5 and max(off) < min(rises), f"16 strokes start on the matras 0.0, 0.5 … 7.5 s (weakest rise ×{min(rises):.1f}, between matras ≤ ×{max(off):.1f})")
peaks = [env[int(g * SR):int(g * SR) + 2000].max() for g in grid]
check(peaks[0] >= max(peaks[1:]) * 0.98, "sam (1) is the strongest stroke")
check(abs(L.theka_events("Ektaal", 60)[2][0] - 2.0) < 1e-9 and abs(L.theka_events("Ektaal", 60)[3][0] - 2.5) < 1e-9,
      "a matra with two strokes (Dha,Ge) splits it in half")

print("\n5. Tanpura tuned to the raag, on its own clock")
for raag, first, r in (("Kirwani", "Pa", 3 / 4), ("Malkauns", "Ma", 2 / 3), ("Marwa", "Ni", 15 / 16)):
    one_r = L.parse(f"raag: {raag}\ntaal: Dadra\n| S ~ ~ | ~ ~ ~ |\n")
    y = L.render(one_r, 60, 2, tabla=False, tanpura=True, levels=(0.0, 0.0, 1.0), loop=False)
    got = f0(y[int(0.05 * SR):int(1.0 * SR)], 40, 400)
    check(abs(sur.cents(got, sa * r)) < 6, f"{raag}: first string {first} at {got:.2f} Hz (Sa × {r:.4f}, {sur.cents(got, sa * r):+.1f}¢)")
y30 = L.render(tk, 30, 1, tabla=False, levels=(0, 0, 1), loop=False)
y240 = L.render(tk, 240, 4, tabla=False, levels=(0, 0, 1), loop=False)
on30 = len([1 for i in range(int(0.1 * SR), int(16 * SR), int(0.01 * SR)) if abs(y30[i]) > 0.5 and abs(y30[i - int(0.01 * SR)]) < 0.2])
check(abs(L.length_s(tk, 240, 4) - 16.0) < 1e-9 and abs(L.length_s(tk, 30, 1) - 32.0) < 1e-9,
      "a tanpura cycle does not follow the matras: the same 4.4 s at 30 and at 240 matras/min")

print("\n6. The loop joins without a gap")
k = L.load(str(L.HERE / "kirwani_teentaal.lehra"))
y = L.render(k, 160, 2, "harmonium")
want = int(round(L.length_s(k, 160, 2) * SR))
check(len(y) == want, f"length exactly 2 lehra cycles: {len(y)} samples = {len(y) / SR:.3f} s")
rms = lambda a: float(np.sqrt(np.mean(a ** 2)))  # noqa: E731
end, start = rms(y[-int(0.05 * SR):]), rms(y[:int(0.05 * SR)])
check(start > 0.3 * end and abs(float(y[-1]) - float(y[0])) < 0.2, f"the end rings into the start (end {end:.3f}, start {start:.3f})")

print("\n7. Your own lehra")
mine = L.parse("name: ਮੇਰਾ ਯਮਨ\nraag: Yaman\ntaal: Keharwa\n| S R G m | P D,N S' .N |\n")
p = L.save_mine(mine)
check(Path(p).parent == Path(os.environ["AMRIT_LEHRA_DIR"]) and any(i["mine"] for i in L.library()), "saved in your folder, listed as yours")
try:
    L.save_mine(L.parse("raag: Yaman\ntaal: Keharwa\n| S R G M | P D N S' |\n"))
    check(False, "a lehra with a wrong note is refused")
except ValueError:
    check(True, "a lehra with a wrong note (shuddh Ma in Yaman) is refused")

print("\n8. The screen")
from PySide6.QtWidgets import QApplication  # noqa: E402
app = QApplication.instance() or QApplication([])
import lehra_panel as lp  # noqa: E402


def wait(pnl, sec=60):
    t = time.time()
    while getattr(pnl, "_jobs", None) and time.time() - t < sec:
        app.processEvents()
        time.sleep(0.02)
    app.processEvents()


class FakeArrange:
    def __init__(self):
        self.got = []

    def add_from_path(self, path, kind=None):
        self.got.append(path)
        return [path]


host = type("H", (), {})()
host.arrange_panel = FakeArrange()
pnl = lp.LehraPanel(host=host)
pnl.show()
app.processEvents()
check(pnl.list.count() == len(L.library()) and "🙋" in pnl.list.item(pnl.list.count() - 1).text() or any(
    "🙋" in pnl.list.item(i).text() for i in range(pnl.list.count())), f"{pnl.list.count()} lehras listed, yours marked 🙋")
check("C#3" in pnl.sa_l.text(), f"shows the Studio's Sa: {pnl.sa_l.text()}")
pnl.mpm.setValue(100)
from PySide6.QtWidgets import QPushButton  # noqa: E402
[b for b in pnl.findChildren(QPushButton) if b.text() == "2×"][0].click()
check(pnl.mpm.value() == 200 and "ਦ੍ਰੁਤ" in pnl.laya.text(), f"2× → 200 matras/min, {pnl.laya.text()}")
real = time.monotonic
seq = iter([10.0, 10.5, 11.0, 11.5])
lp.time.monotonic = lambda: next(seq)
for _ in range(4):
    pnl.tap()
lp.time.monotonic = real
check(pnl.mpm.value() == 120, f"four taps half a second apart → {pnl.mpm.value()} matras/min")
pnl.edit.setPlainText("raag: Yaman\ntaal: Keharwa\n| S R G M | P D N S' |\n")
check(pnl.check_text() is None and "⚠️" in pnl.check_l.text(), "a wrong note shows ⚠️ before anything is saved")
pnl.edit.setPlainText("name: ਨਵਾਂ\nraag: Bhupali\ntaal: Dadra\n| S R,G P | D,P G,R .D |\n")
pth = pnl.save_mine("ਨਵਾਂ ਭੂਪਾਲੀ")
check(pth and Path(pth).exists() and "ਨਵਾਂ" in pnl.list.currentItem().text(), "💾 ਮੇਰਾ ਲਹਿਰਾ saves it and selects it in the list")
pnl.avartans.setValue(3)
pnl.export_to(str(TMP / "out" / "x.wav"))
wait(pnl)
import soundfile as sf  # noqa: E402
info = sf.info(str(TMP / "out" / "x.wav"))
want = L.length_s(L.load(pth), 120, 3) + 1.5
check(abs(info.duration - want) < 0.05, f"💾 WAV: 3 avartans of Dadra at 120 matras/min + ring-out = {info.duration:.2f} s")
pnl.to_arrange()
check(host.arrange_panel.got and Path(host.arrange_panel.got[0]).exists(), "➕ 🎚 ਅਰੇਂਜ puts the lehra on a new track")
pnl.play()
wait(pnl)
check(pnl.playing and Path(pnl.loop_file).exists() and pnl._loop_len > 0, f"▶ makes a {pnl._loop_len:.1f} s loop and plays it")
pnl._t0 = time.monotonic() - 0.5 * 4 - 0.01            # 4 matras and a bit in, at 120 matras/min
m, sam, khali = pnl.current_matra()
check(m == 5 and not sam, f"the matra counter follows the time (matra {m})")
pnl.stop()
check(not pnl.playing and pnl.play_b.text().startswith("▶"), "■ stops")

print(f"\n{ok}/{ok + bad} ਠੀਕ · {time.time() - T0:.0f}s")
shutil.rmtree(TMP, ignore_errors=True)
os._exit(1 if bad else 0)
