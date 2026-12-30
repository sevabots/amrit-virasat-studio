# -*- coding: utf-8 -*-
"""Each bol must cut through when all four Riyaz channels play together (owner 2026-12-04: "taal de ik ik bol te sur
da ik ik sur clear"). Measured on the mixer's real output (tools/mix_clarity.py), at Sa C#4 = the owner's riyaz Sa.

Before the bol lane (2026-12-04): at every stroke the tanpura carried 65% of the 1.5-4 kHz energy and the tabla 26%,
bol_sir -3.1 dB, while tools/miyaar_gate.py still passed 38/38 (it measures instruments one at a time).
run: .venv/bin/python tools/test_mix_clarity.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_TMP = tempfile.TemporaryDirectory()
os.environ["AMRIT_SUR_FILE"] = str(Path(_TMP.name) / "sur.json")
os.environ["AMRIT_RIYAZ_STATE"] = str(Path(_TMP.name) / "riyaz_state.json")
sys.path.insert(0, str(ROOT / "tools"))

import mix_clarity as mc  # noqa: E402

FAIL = 0


def check(ok: bool, msg: str):
    global FAIL
    print(("  ✅ " if ok else "  ❌ ") + msg)
    FAIL += 0 if ok else 1


def owner_riyaz(tabla_on: bool = True):
    cond = mc.conductor_for("C#", 4)
    cond.state.update({"tanpura_on": True, "tabla_on": tabla_on, "lehra_on": True, "swar_mandal": True,
                       "tanpura_vol": 0.78, "tabla_vol": 0.80, "lehra_vol": 0.58, "swar_mandal_vol": 0.42,
                       "taal": "Teentaal", "raag": "Yaman", "mpm": 140, "instrument": "harmonium"})
    return cond


print("1. all four channels at the owner's levels (tanpura 0.78, tabla 0.80, lehra 0.58, swar mandal 0.42)")
r = mc.measure(owner_riyaz(), mc.ALL, 14.0)
print("    ", r["audible"], "bol_sir", r["bol_sir_db"])
check(r["bol_sir_db"] >= 0.0, f"every bol is louder than the others in its own band: bol_sir {r['bol_sir_db']:+.1f} dB >= 0")
check(r["audible"]["tanpura"] >= 0.85, f"tanpura stays clear: audible {r['audible']['tanpura']:.2f} >= 0.85")
check(min(r["audible"].values()) >= 0.6, f"no instrument buried: lowest audible {min(r['audible'].values()):.2f} >= 0.6")
check(r["peak"] < 0.95, f"no clipping: peak {r['peak']:.2f}")

print("2. tanpura alone keeps its full sound (the lane is only for when the tabla plays)")
cond = owner_riyaz(tabla_on=False)
raw = cond._render_tanpura()
check(cond._tanpura_for_mix(raw) is raw, "tabla off: tanpura buffer untouched")
cond.state["tabla_on"] = True
laned = cond._tanpura_for_mix(raw)
check(laned.shape == raw.shape and laned is not raw, "tabla on: same length (loops seamlessly), carved copy")

print("FAILED" if FAIL else "ALL PASSED")
sys.exit(1 if FAIL else 0)
