# -*- coding: utf-8 -*-
"""
test_all_taals_accuracy.py — Full musicological & technical audit of all 18 Studio Taals
(3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16 matras) across lehra.py, lehras/*.lehra, main_v5.py,
amrit_analyzer.py, ai_composer.py, and amrit_music_brain.py.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("AMRIT_UI_LANG", "pa")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import amrit_paths  # noqa: E402,F401
import numpy as np  # noqa: E402
import lehra as L  # noqa: E402
import amrit_analyzer as AA  # noqa: E402
import ai_composer as AC  # noqa: E402
import amrit_music_brain as AMB  # noqa: E402
import main_v5 as MV  # noqa: E402

ok = bad = 0


def check(cond, msg):
    global ok, bad
    if cond:
        ok += 1
        print(f"  ✅ {msg}")
    else:
        bad += 1
        print(f"  ❌ {msg}")


print("\n1. Every Taal in lehra.TAALS (3–16 matras): matras == sum(vibhag) == len(theka), valid khali, renders cleanly")
expected_matras = {3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16}
got_matras = {t["matras"] for t in L.TAALS.values()}
check(expected_matras.issubset(got_matras), f"covers all matra cycles {sorted(expected_matras)} (18 taals total: {len(L.TAALS)})")

for name, info in L.TAALS.items():
    toks = info["theka"].split()
    vsum = sum(info["vibhag"])
    khalis_ok = all(1 <= k <= info["matras"] for k in info["khali"])
    y = L.render_taal(name, avartans=1, tanpura=False, loop=True)
    rms = float(np.sqrt(np.mean(y ** 2)))
    check(
        info["matras"] == vsum == len(toks) and khalis_ok and np.isfinite(y).all() and rms > 0.03,
        f"{name:14s} {info['matras']:2d}M {str(info['vibhag']):18s} khali={str(info['khali']):6s} mpm={info['mpm']:3d} rms={rms:.3f}"
    )

print("\n2. Every shipped .lehra file passes L.check() and all 18 taals have a ready-made .lehra")
lib = L.library()
shipped = [i for i in lib if not i["mine"]]
shipped_taals = {i["taal"] for i in shipped}
check(set(L.TAALS.keys()).issubset(shipped_taals),
      f"{len(shipped)} shipped lehras cover all {len(L.TAALS)} taals (missing: {set(L.TAALS.keys()) - shipped_taals})")
bad_lehras = [(i["name"], L.check(L.load(i["file"]))) for i in shipped if L.check(L.load(i["file"]))]
check(not bad_lehras, f"all {len(shipped)} shipped lehras pass strict raag/taal/sam checks" + (f": {bad_lehras}" if bad_lehras else ""))

print("\n3. Multi-avartan lehra tabla length bug fix check (Yaman 2-avartan)")
yaman = L.load(str(L.HERE / "yaman_teentaal.lehra"))
ytab = L.render(yaman, mpm=120, avartans=1, tabla=True, tanpura=False, melody=False, levels=(0.0, 1.0, 0.0), loop=False)
second_half_rms = float(np.sqrt(np.mean(ytab[int(8.5 * L.SR):int(15.5 * L.SR)] ** 2)))
check(second_half_rms > 0.05, f"2-avartan Yaman tabla plays through BOTH avartans (2nd-half RMS={second_half_rms:.3f})")

print("\n4. main_v5.py INST_PATTERNS['tabla'], TAAL_TO_TABLA_PRESET & GENRE_PRESETS consistency")
tabla_pats = MV.INST_PATTERNS["tabla"]
check(tabla_pats["Chautaal 12M (2+2+2+2+2+2 Gurmat/Dhrupad)"]["matra"] == 12,
      "Chautaal fixed to 12 matras (was wrongly 4M)")
check(tabla_pats["Teentaal 16M (4+4+4+4 Khali on 9)"]["bols"][12] == "Ta",
      "Teentaal matra 13 fixed to 'Ta' (was wrongly 'Tirkit')")
check(tabla_pats["Jhaptaal 10M (2+3+2+3 Matra)"]["bols"][7] == "Dhin",
      "Jhaptaal matra 8 fixed to 'Dhin' (was wrongly 'Tirkit')")
check(all(len(v["bols"]) == v["matra"] for v in tabla_pats.values()),
      f"all {len(tabla_pats)} main_v5 tabla presets have exact len(bols) == matra")
bad_map = [k for k, v in MV.TAAL_TO_TABLA_PRESET.items() if v not in tabla_pats]
check(not bad_map, f"all {len(MV.TAAL_TO_TABLA_PRESET)} TAAL_TO_TABLA_PRESET keys resolve cleanly")
bad_genres = []
for gname, gcfg in MV.GENRE_PRESETS.items():
    for iid, pname in (gcfg.get("track_presets") or {}).items():
        if pname not in MV.INST_PATTERNS.get(iid, {}):
            bad_genres.append((gname, iid, pname))
check(not bad_genres, f"all {len(MV.GENRE_PRESETS)} GENRE_PRESETS point to valid instrument patterns" + (f": {bad_genres}" if bad_genres else ""))

print("\n5. Cross-engine consistency (amrit_analyzer, ai_composer, amrit_music_brain)")
missing_aa = [k for k in L.TAALS if k not in AA.TAALS or AA.TAALS[k]["beats"] != L.TAALS[k]["matras"]]
missing_ac = [k for k in L.TAALS if AC.TAAL_BEATS.get(k) != L.TAALS[k]["matras"]]
missing_mb = [k for k in L.TAALS if AMB.TAAL_BEATS.get(k) != L.TAALS[k]["matras"]]
check(not missing_aa, f"amrit_analyzer.TAALS synced for all 18 taals" + (f" (bad: {missing_aa})" if missing_aa else ""))
check(not missing_ac, f"ai_composer.TAAL_BEATS synced for all 18 taals" + (f" (bad: {missing_ac})" if missing_ac else ""))
check(not missing_mb, f"amrit_music_brain.TAAL_BEATS synced for all 18 taals" + (f" (bad: {missing_mb})" if missing_mb else ""))
check(1 not in AC.RAAG_SWARS["Maru"] and 2 in AC.RAAG_SWARS["Maru"], "ai_composer Raag Maru fixed (shuddh Re, not komal re)")

print(f"\nTOTAL: {ok}/{ok + bad} passed")
sys.exit(1 if bad else 0)
