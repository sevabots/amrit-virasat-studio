# -*- coding: utf-8 -*-
"""
virasat_core.py — ਅਮ੍ਰਿਤ ਵਿਰਾਸਤ (Amrit Virasat)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਧੁਨੀਆਂ, ਆਵਾਜ਼ਾਂ, ਸਾਜ਼ਾਂ ਨੂੰ ਰਹਿੰਦੀ ਦੁਨੀਆ ਤੱਕ ਜਿਉਂਦੇ ਰੱਖਣ ਵਾਲਾ AI

ਕੀ ਹੈ ਇਸ ਵਿੱਚ:
  1. ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਦੀਆਂ 22 ਵਾਰਾਂ + 9 ਨਿਰਧਾਰਿਤ ਧੁਨੀਆਂ ਦਾ ਪੂਰਾ ਗਿਆਨ
  2. 31 ਰਾਗਾਂ ਦੀ ਲਾਇਬ੍ਰੇਰੀ (ਸਵਰ, ਸਮਾਂ, ਰਸ)
  3. Sound Ark — ਹਰ ਆਵਾਜ਼/ਸਾਜ਼/ਧੁਨੀ ਦੀ ਸਦੀਵੀ ਕਾਪੀ
  4. ਧੁਨੀ reconstruction — ਵਾਰ ਦੀ ਬਣਤਰ ਤੋਂ ਸੰਗੀਤ
  5. Heritage metadata — ਹਰ recording ਦਾ ਇਤਿਹਾਸ ਸੰਭਾਲ

ਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖਾਲਸਾ, ਵਾਹਿਗੁਰੂ ਜੀ ਕੀ ਫ਼ਤਿਹ 🙏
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

import os, json, time, hashlib, shutil
import numpy as np

try:
    import librosa, soundfile as sf
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

SR = 44100

# ═══════════════════════════════════════════════════════════════
#  ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਦੀਆਂ 22 ਵਾਰਾਂ — ਪੂਰੀ ਜਾਣਕਾਰੀ
#  9 ਵਾਰਾਂ ਨਾਲ ਧੁਨੀ ਦਾ ਨਿਰਦੇਸ਼ ਦਰਜ ਹੈ।
#  ਕਿਸ ਨੇ ਦਰਜ ਕੀਤੀਆਂ — ਵਿਦਵਾਨਾਂ ਵਿੱਚ ਮਤਭੇਦ: ਆਮ ਮਾਨਤਾ ਗੁਰੂ ਅਰਜਨ ਦੇਵ ਜੀ;
#  ਕੁਝ ਵਿਦਵਾਨ ਗੁਰੂ ਹਰਿਗੋਬਿੰਦ ਸਾਹਿਬ; ਭਾਈ ਜੋਧ ਸਿੰਘ ਅਨੁਸਾਰ ਭਾਈ ਗੁਰਦਾਸ ਜੀ ਨੇ
#  ਲਿਖਾਈ ਵੇਲੇ ਦਰਜ ਕੀਤੀਆਂ। (ਸਰੋਤ: Encyclopaedia of Sikhism, Punjabi University)
#
#  ਪੜਤਾਲ ਦਾ ਪੱਧਰ (FIELD_PROVENANCE ਵੇਖੋ):
#    ✔ ਨਾਮ, ਰਾਗ, ਮਹਲਾ, ਅੰਗ, ਧੁਨੀ ਦਾ ਸਿਰਲੇਖ — ਛਪੇ ਸਰੋਤਾਂ ਨਾਲ ਮਿਲਾਏ
#    ⚠ ਕਥਾ — ਲੋਕ-ਪਰੰਪਰਾ; Encyclopaedia ਕਥਾ ਦਾ ਵੇਰਵਾ ਨਹੀਂ ਦਿੰਦਾ
#    ⚠ ਲੈਅ/BPM/ਤਾਲ/ਰਸ — Claude ਦਾ ਅੰਦਾਜ਼ਾ, ਕਿਸੇ ਢਾਡੀ ਉਸਤਾਦ ਜਾਂ ਗੁਰਮਤਿ
#      ਸੰਗੀਤ ਵਿਦਵਾਨ ਤੋਂ ਪੜਤਾਲ ਜ਼ਰੂਰੀ। VaarVerification ਨਾਲ ਦਰਜ ਕਰੋ।
# ═══════════════════════════════════════════════════════════════
VAARS_22 = [
    {"num":1,  "name":"ਸਿਰੀਰਾਗੁ ਕੀ ਵਾਰ",   "raag":"Sri",      "mahala":"M4", "ang":83,
     "dhuni":None},
    {"num":2,  "name":"ਮਾਝ ਕੀ ਵਾਰ",        "raag":"Majh",     "mahala":"M1", "ang":137,
     "dhuni":{"title":"ਮਲਕ ਮੁਰੀਦ ਤਥਾ ਚੰਦ੍ਰਹੜਾ ਸੋਹੀਆ ਕੀ ਧੁਨੀ",
              "story":"ਮਲਕ ਮੁਰੀਦ ਅਤੇ ਚੰਦ੍ਰਹੜਾ ਸੋਹੀਆ — ਦੋ ਯੋਧਿਆਂ ਦੀ ਵਾਰ ਦੀ ਧੁਨੀ। "
                      "ਇਹ ਬੀਰ-ਰਸ ਵਾਲੀ ਲੋਕ ਧੁਨੀ ਸੀ ਜੋ ਢਾਡੀ ਗਾਉਂਦੇ ਸਨ।",
              "rasa":"ਬੀਰ ਰਸ", "tempo":"ਮੱਧ (Madhya Laya)", "bpm_est":95,
              "taal":"Dhamar/Keharwa ਢੰਗ", "mood":"ਜੋਸ਼, ਵੀਰਤਾ"}},
    {"num":3,  "name":"ਗਉੜੀ ਕੀ ਵਾਰ (ਮ:੪)", "raag":"Gauri",    "mahala":"M4", "ang":300,
     "dhuni":None},
    {"num":4,  "name":"ਗਉੜੀ ਕੀ ਵਾਰ (ਮ:੫)", "raag":"Gauri",    "mahala":"M5", "ang":318,
     "dhuni":{"title":"ਰਾਇ ਕਮਾਲਦੀ ਮੋਜਦੀ ਕੀ ਵਾਰ ਕੀ ਧੁਨੀ",
              "story":"ਰਾਇ ਕਮਾਲਦੀਨ ਅਤੇ ਮੋਜਦੀਨ ਦੀ ਲੜਾਈ ਦੀ ਵਾਰ। ਧੋਖੇ ਵਿਰੁੱਧ ਸੱਚ ਦੀ ਜਿੱਤ ਦੀ ਧੁਨੀ।",
              "rasa":"ਬੀਰ ਰਸ", "tempo":"ਮੱਧ", "bpm_est":90,
              "taal":"Keharwa ਢੰਗ", "mood":"ਗੰਭੀਰ ਜੋਸ਼"}},
    {"num":5,  "name":"ਆਸਾ ਕੀ ਵਾਰ",        "raag":"Asa",      "mahala":"M1", "ang":462,
     "dhuni":{"title":"ਟੁੰਡੇ ਅਸਰਾਜੈ ਕੀ ਧੁਨੀ",
              "story":"ਟੁੰਡਾ (ਇੱਕ ਬਾਂਹ ਵਾਲਾ) ਅਸਰਾਜ ਰਾਜੇ ਦੀ ਵਾਰ — ਸਭ ਤੋਂ ਮਸ਼ਹੂਰ ਧੁਨੀ। "
                      "ਅੰਮ੍ਰਿਤ ਵੇਲੇ ਗੁਰਦੁਆਰਿਆਂ ਵਿੱਚ ਗਾਈ ਜਾਂਦੀ ਹੈ। ਸਵੇਰ ਦੀ ਪਵਿੱਤਰ ਧੁਨੀ।",
              "rasa":"ਸ਼ਾਂਤ + ਬੀਰ", "tempo":"ਧੀਮੀ ਤੋਂ ਮੱਧ", "bpm_est":75,
              "taal":"Teentaal/Deepchandi ਢੰਗ", "mood":"ਭਗਤੀ, ਅੰਮ੍ਰਿਤ ਵੇਲਾ"}},
    {"num":6,  "name":"ਗੂਜਰੀ ਕੀ ਵਾਰ (ਮ:੩)","raag":"Gujri",    "mahala":"M3", "ang":508,
     "dhuni":{"title":"ਸਿਕੰਦਰ ਬਿਰਾਹਿਮ ਕੀ ਵਾਰ ਕੀ ਧੁਨੀ",
              "story":"ਸਿਕੰਦਰ ਅਤੇ ਬਿਰਾਹਿਮ (ਇਬਰਾਹਿਮ) ਦੀ ਵਾਰ ਦੀ ਧੁਨੀ — ਹੱਕ ਲਈ ਲੜਨ ਦੀ ਕਥਾ।",
              "rasa":"ਬੀਰ ਰਸ", "tempo":"ਮੱਧ", "bpm_est":92,
              "taal":"Keharwa ਢੰਗ", "mood":"ਦ੍ਰਿੜਤਾ"}},
    {"num":7,  "name":"ਗੂਜਰੀ ਕੀ ਵਾਰ (ਮ:੫)","raag":"Gujri",    "mahala":"M5", "ang":517,
     "dhuni":None},
    {"num":8,  "name":"ਬਿਹਾਗੜੇ ਕੀ ਵਾਰ",    "raag":"Bihagra",  "mahala":"M4", "ang":548,
     "dhuni":None},
    {"num":9,  "name":"ਵਡਹੰਸ ਕੀ ਵਾਰ",      "raag":"Vadhans",  "mahala":"M4", "ang":585,
     "dhuni":{"title":"ਲਲਾਂ ਬਹਲੀਮਾ ਕੀ ਧੁਨੀ",
              "story":"ਲਲਾ ਅਤੇ ਬਹਲੀਮ ਦੋ ਰਾਜਿਆਂ ਦੀ ਪਾਣੀ ਦੇ ਹੱਕ ਦੀ ਲੜਾਈ ਦੀ ਵਾਰ। "
                      "ਵਚਨ ਪਾਲਣ ਦੀ ਸਿੱਖਿਆ।",
              "rasa":"ਬੀਰ ਰਸ", "tempo":"ਮੱਧ", "bpm_est":88,
              "taal":"Keharwa ਢੰਗ", "mood":"ਨਿਆਂ"}},
    {"num":10, "name":"ਸੋਰਠਿ ਕੀ ਵਾਰ",      "raag":"Sorath",   "mahala":"M4", "ang":642,
     "dhuni":None},
    {"num":11, "name":"ਜੈਤਸਰੀ ਕੀ ਵਾਰ",     "raag":"Jaitsri",  "mahala":"M5", "ang":705,
     "dhuni":None},
    {"num":12, "name":"ਸੂਹੀ ਕੀ ਵਾਰ",       "raag":"Suhi",     "mahala":"M3", "ang":785,
     "dhuni":None},
    {"num":13, "name":"ਬਿਲਾਵਲ ਕੀ ਵਾਰ",     "raag":"Bilaval",  "mahala":"M4", "ang":849,
     "dhuni":None},
    {"num":14, "name":"ਰਾਮਕਲੀ ਕੀ ਵਾਰ (ਮ:੩)","raag":"Ramkali", "mahala":"M3", "ang":947,
     "dhuni":{"title":"ਜੋਧੈ ਵੀਰੈ ਪੂਰਬਾਣੀ ਕੀ ਧੁਨੀ",
              "story":"ਜੋਧਾ ਅਤੇ ਵੀਰਾ ਪੂਰਬਾਣੀ ਯੋਧਿਆਂ ਦੀ ਵਾਰ ਦੀ ਧੁਨੀ — ਹਿੰਮਤ ਦੀ ਕਥਾ।",
              "rasa":"ਬੀਰ ਰਸ", "tempo":"ਤੇਜ਼-ਮੱਧ", "bpm_est":100,
              "taal":"Keharwa/Jhaptal ਢੰਗ", "mood":"ਸੂਰਬੀਰਤਾ"}},
    {"num":15, "name":"ਰਾਮਕਲੀ ਕੀ ਵਾਰ (ਮ:੫)","raag":"Ramkali", "mahala":"M5", "ang":957,
     "dhuni":None},
    {"num":16, "name":"ਰਾਮਕਲੀ ਕੀ ਵਾਰ (ਸੱਤਾ ਬਲਵੰਡ)","raag":"Ramkali","mahala":"Bhatt","ang":966,
     "dhuni":None},
    {"num":17, "name":"ਮਾਰੂ ਕੀ ਵਾਰ (ਮ:੩)", "raag":"Maru",     "mahala":"M3", "ang":1086,
     "dhuni":None},
    {"num":18, "name":"ਮਾਰੂ ਕੀ ਵਾਰ (ਮ:੫) ਡਖਣੇ","raag":"Maru", "mahala":"M5", "ang":1094,
     "dhuni":None},
    {"num":19, "name":"ਬਸੰਤ ਕੀ ਵਾਰ",       "raag":"Basant",   "mahala":"M5", "ang":1193,
     "dhuni":None},
    {"num":20, "name":"ਸਾਰੰਗ ਕੀ ਵਾਰ",      "raag":"Sarang",   "mahala":"M4", "ang":1237,
     "dhuni":{"title":"ਰਾਇ ਮਹਮੇ ਹਸਨੇ ਕੀ ਧੁਨੀ",
              "story":"ਰਾਇ ਮਹਿਮਾ ਅਤੇ ਹਸਨਾ ਦੀ ਵਾਰ — ਵਫ਼ਾਦਾਰੀ ਅਤੇ ਗ਼ੱਦਾਰੀ ਦੀ ਕਥਾ ਦੀ ਧੁਨੀ।",
              "rasa":"ਬੀਰ ਰਸ", "tempo":"ਮੱਧ", "bpm_est":90,
              "taal":"Keharwa ਢੰਗ", "mood":"ਵਫ਼ਾਦਾਰੀ"}},
    {"num":21, "name":"ਮਲਾਰ ਕੀ ਵਾਰ",       "raag":"Malar",    "mahala":"M1", "ang":1278,
     "dhuni":{"title":"ਰਾਣੇ ਕੈਲਾਸ ਤਥਾ ਮਾਲਦੇ ਕੀ ਧੁਨੀ",
              "story":"ਰਾਣਾ ਕੈਲਾਸ਼ ਅਤੇ ਮਾਲਦੇਵ ਦੋ ਪਹਾੜੀ ਰਾਜਿਆਂ ਦੀ ਵਾਰ ਦੀ ਧੁਨੀ। "
                      "ਮੀਂਹ ਦੇ ਰਾਗ ਮਲਾਰ ਨਾਲ ਬੀਰ ਰਸ ਦਾ ਸੰਗਮ।",
              "rasa":"ਬੀਰ + ਕਰੁਣਾ", "tempo":"ਮੱਧ", "bpm_est":85,
              "taal":"Deepchandi ਢੰਗ", "mood":"ਗੰਭੀਰਤਾ"}},
    {"num":22, "name":"ਕਾਨੜੇ ਕੀ ਵਾਰ",      "raag":"Kanra",    "mahala":"M4", "ang":1312,
     "dhuni":{"title":"ਮੂਸੇ ਕੀ ਵਾਰ ਕੀ ਧੁਨੀ",
              "story":"ਮੂਸਾ ਯੋਧੇ ਦੀ ਵਾਰ ਦੀ ਧੁਨੀ — ਪ੍ਰੇਮ ਅਤੇ ਬਹਾਦਰੀ ਦੀ ਕਥਾ।",
              "rasa":"ਬੀਰ ਰਸ", "tempo":"ਮੱਧ-ਤੇਜ਼", "bpm_est":95,
              "taal":"Keharwa ਢੰਗ", "mood":"ਜੋਸ਼"}},
]

# ═══════════════════════════════════════════════════════════════
#  ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਦੇ 31 ਰਾਗ — ਸਵਰ + ਸਮਾਂ + ਰਸ
#  semitones from Sa: 0=Sa 1=re 2=Re 3=ga 4=Ga 5=Ma 6=ma 7=Pa 8=dha 9=Dha 10=ni 11=Ni
# ═══════════════════════════════════════════════════════════════
RAAGS_31 = {
    "Sri":         {"swars":[0,1,4,6,7,8,11], "time":"ਸ਼ਾਮ (ਸੰਧਿਆ)",  "rasa":"ਗੰਭੀਰ ਭਗਤੀ",   "ang":14},
    "Majh":        {"swars":[0,2,5,7,9,10],   "time":"ਦੁਪਹਿਰ ਬਾਅਦ",   "rasa":"ਵਿਛੋੜਾ/ਤਾਂਘ",   "ang":94},
    "Gauri":       {"swars":[0,1,4,5,7,8,11], "time":"ਸ਼ਾਮ",           "rasa":"ਗੰਭੀਰ ਵਿਚਾਰ",   "ang":151},
    "Asa":         {"swars":[0,2,4,5,7,9,11], "time":"ਅੰਮ੍ਰਿਤ ਵੇਲਾ",   "rasa":"ਆਸ/ਉਤਸ਼ਾਹ",     "ang":347},
    "Gujri":       {"swars":[0,2,3,5,7,8,10], "time":"ਸਵੇਰ",           "rasa":"ਭਗਤੀ/ਪ੍ਰਾਰਥਨਾ", "ang":489},
    "Devgandhari": {"swars":[0,2,4,5,7,9,10], "time":"ਸਵੇਰ",           "rasa":"ਸਮਰਪਣ",         "ang":527},
    "Bihagra":     {"swars":[0,2,4,5,7,9,11], "time":"ਰਾਤ",            "rasa":"ਵੈਰਾਗ/ਪਿਆਰ",    "ang":537},
    "Vadhans":     {"swars":[0,2,3,5,7,9,10], "time":"ਦੁਪਹਿਰ",        "rasa":"ਵਿਆਹ/ਸੋਗ ਦੋਵੇਂ","ang":557},
    "Sorath":      {"swars":[0,2,5,7,10],     "time":"ਰਾਤ ਦਾ ਦੂਜਾ ਪਹਿਰ","rasa":"ਦ੍ਰਿੜ ਵਿਸ਼ਵਾਸ","ang":595},
    "Dhanasari":   {"swars":[0,3,5,7,10],     "time":"ਦੁਪਹਿਰ",        "rasa":"ਸੰਤੋਖ",         "ang":660},
    "Jaitsri":     {"swars":[0,1,4,6,7,8,11], "time":"ਸ਼ਾਮ",           "rasa":"ਮਿੰਨਤ/ਤਰਲਾ",    "ang":696},
    "Todi":        {"swars":[0,1,3,6,7,8,11], "time":"ਸਵੇਰ",           "rasa":"ਕਰੁਣਾ",          "ang":711},
    "Bairari":     {"swars":[0,2,4,6,7,9,11], "time":"ਸਵੇਰ",           "rasa":"ਭਗਤੀ",           "ang":719},
    "Tilang":      {"swars":[0,4,5,7,10],     "time":"ਸ਼ਾਮ",           "rasa":"ਪ੍ਰੇਮ/ਸੂਫ਼ੀ",    "ang":721},
    "Suhi":        {"swars":[0,2,4,5,7,9,11], "time":"ਸਵੇਰ (ਦਿਨ ਚੜ੍ਹੇ)","rasa":"ਪ੍ਰੇਮ/ਮਿਲਾਪ",  "ang":728},
    "Bilaval":     {"swars":[0,2,4,5,7,9,11], "time":"ਸਵੇਰ",           "rasa":"ਖੁਸ਼ੀ/ਅਨੰਦ",    "ang":795},
    "Gond":        {"swars":[0,2,4,5,7,9,10], "time":"ਦੁਪਹਿਰ",        "rasa":"ਸ਼ਰਧਾ",          "ang":859},
    "Ramkali":     {"swars":[0,1,4,5,6,7,8,10,11],"time":"ਸਵੇਰ",       "rasa":"ਜੋਗ/ਤਿਆਗ",      "ang":876},
    "Nat Narayan": {"swars":[0,2,4,5,7,9,11], "time":"ਰਾਤ",            "rasa":"ਖੁਸ਼ੀ/ਚੰਚਲਤਾ",  "ang":975},
    "Mali Gaura":  {"swars":[0,2,4,6,7,9,11], "time":"ਸ਼ਾਮ",           "rasa":"ਭਗਤੀ",           "ang":984},
    "Maru":        {"swars":[0,1,4,5,7,9,10], "time":"ਦੁਪਹਿਰ",        "rasa":"ਬੀਰ/ਜੰਗ",       "ang":989},
    "Tukhari":     {"swars":[0,2,5,6,7,9,11], "time":"ਰਾਤ",            "rasa":"ਵਿਛੋੜਾ/ਬਾਰਹਮਾਹ","ang":1107},
    "Kedara":      {"swars":[0,2,5,6,7,9,11], "time":"ਰਾਤ",            "rasa":"ਸ਼ਾਂਤ ਪ੍ਰੇਮ",   "ang":1118},
    "Bhairo":      {"swars":[0,1,4,5,7,8,11], "time":"ਅੰਮ੍ਰਿਤ ਵੇਲਾ",   "rasa":"ਗੰਭੀਰ ਸ਼ਾਂਤੀ",  "ang":1125},
    "Basant":      {"swars":[0,2,4,6,7,9,11], "time":"ਬਸੰਤ ਰੁੱਤ",      "rasa":"ਖੇੜਾ/ਨਵ-ਜੀਵਨ", "ang":1168},
    "Sarang":      {"swars":[0,2,5,7,10],     "time":"ਦੁਪਹਿਰ",        "rasa":"ਪਿਆਸ/ਤਾਂਘ",     "ang":1197},
    "Malar":       {"swars":[0,2,3,5,7,10],   "time":"ਬਰਸਾਤ/ਮੀਂਹ",    "rasa":"ਠੰਢਕ/ਮਿਲਾਪ",   "ang":1254},
    "Kanra":       {"swars":[0,2,3,5,7,8,10], "time":"ਰਾਤ",            "rasa":"ਗੰਭੀਰ ਪ੍ਰੇਮ",   "ang":1294},
    "Kalyan":      {"swars":[0,2,4,6,7,9,11], "time":"ਰਾਤ ਦਾ ਪਹਿਲਾ ਪਹਿਰ","rasa":"ਸ਼ੁਭ/ਮੰਗਲ",  "ang":1319},
    "Prabhati":    {"swars":[0,1,4,5,7,8,11], "time":"ਅੰਮ੍ਰਿਤ ਵੇਲਾ",   "rasa":"ਜਾਗ੍ਰਿਤੀ",      "ang":1327},
    "Jaijaiwanti": {"swars":[0,2,3,4,5,7,9,10,11],"time":"ਰਾਤ",        "rasa":"ਸੰਪੂਰਨਤਾ",      "ang":1352},
}

SWAR_NAMES = ["Sa","re","Re","ga","Ga","Ma","ma","Pa","dha","Dha","ni","Ni"]


# ═══════════════════════════════════════════════════════════════
#  DHUNI RECONSTRUCTOR — ਵਾਰ ਦੀ ਧੁਨੀ ਦਾ ਸੰਗੀਤਕ ਢਾਂਚਾ ਬਣਾਓ
# ═══════════════════════════════════════════════════════════════
class DhuniReconstructor:
    """
    ਹਰ ਵਾਰ ਦੀ ਧੁਨੀ ਦਾ traditional ਢਾਂਚਾ (raag + taal + tempo)
    ਤੋਂ studio-ready pattern ਅਤੇ reference audio ਬਣਾਓ।

    ਨੋਟ: ਅਸਲ ਧੁਨੀਆਂ ਢਾਡੀ ਪਰੰਪਰਾ ਵਿੱਚ ਸੁਰੱਖਿਅਤ ਹਨ। ਇਹ system
    ਉਸ ਢਾਂਚੇ (ਰਾਗ, ਤਾਲ, ਲੈਅ, ਰਸ) ਨੂੰ ਸੰਭਾਲਦਾ ਹੈ ਅਤੇ ਨਵੀਂ ਪੀੜ੍ਹੀ
    ਲਈ ਸੁਣਨਯੋਗ reference ਬਣਾਉਂਦਾ ਹੈ। ਅਸਲ ਢਾਡੀ recordings ਨੂੰ
    Sound Ark ਵਿੱਚ ਸੰਭਾਲਿਆ ਜਾ ਸਕਦਾ ਹੈ।
    """

    def __init__(self, sa_freq=261.63):
        self.sa_freq = sa_freq

    def get_vaar(self, num_or_name):
        for v in VAARS_22:
            if v["num"] == num_or_name or \
               (isinstance(num_or_name,str) and num_or_name in v["name"]):
                return v
        return None

    def list_dhuni_vaars(self):
        """9 ਵਾਰਾਂ ਜਿਨ੍ਹਾਂ ਨਾਲ ਧੁਨੀ ਨਿਰਧਾਰਿਤ ਹੈ।"""
        return [v for v in VAARS_22 if v["dhuni"]]

    def build_studio_pattern(self, vaar_num):
        """
        ਵਾਰ ਦੀ ਧੁਨੀ ਦੇ ਢਾਂਚੇ ਤੋਂ studio pattern ਬਣਾਓ।
        Returns: studio-ready dict (bpm, patterns, raag swars).
        """
        vaar = self.get_vaar(vaar_num)
        if not vaar: return None
        raag = RAAGS_31.get(vaar["raag"], RAAGS_31["Asa"])
        dhuni = vaar.get("dhuni") or {}
        bpm  = dhuni.get("bpm_est", 85)

        # ਬੀਰ-ਰਸ ਢਾਡੀ ਢੰਗ: ਢੱਡ (dhad) + ਸਾਰੰਗੀ ਦਾ ਢਾਂਚਾ
        # ਢੱਡ = ਛੋਟਾ ਦੋ-ਮੂੰਹਾ ਢੋਲ; pattern ਬੀਰ ਰਸ ਵਾਲਾ
        dhad_pattern = [1,0,1,1, 0,1,0,0, 1,0,1,1, 0,1,0,0,
                        1,0,1,1, 0,1,0,0, 1,1,0,1, 1,0,1,0]
        tabla_pattern= [1,0,0,0, 1,0,0,0, 1,0,0,0, 1,0,1,0,
                        1,0,0,0, 1,0,0,0, 1,0,0,0, 1,0,1,1]
        tanpura      = [1,0,0,0, 0,0,0,0, 1,0,0,0, 0,0,0,0,
                        1,0,0,0, 0,0,0,0, 1,0,0,0, 0,0,0,0]
        # ਸਾਰੰਗੀ ਦੀ ਥਾਂ melody — ਰਾਗ ਦੇ ਸਵਰਾਂ ਨਾਲ
        melody       = [1,0,1,0, 1,0,0,1, 0,1,0,1, 0,0,1,0,
                        1,0,1,0, 0,1,0,1, 1,0,0,1, 0,1,0,0]

        return {
            "bpm":  bpm,
            "taal": dhuni.get("taal","Keharwa"),
            "raag": vaar["raag"],
            "raag_swars": [SWAR_NAMES[s] for s in raag["swars"]],
            "raag_time":  raag["time"],
            "rasa": dhuni.get("rasa", raag["rasa"]),
            "patterns": {
                "dhol":    dhad_pattern,   # ਢੱਡ ਦੀ ਥਾਂ
                "tabla":   tabla_pattern,
                "tanpura": tanpura,
                "melody":  melody,
            },
            "active_instruments":["dhol","tabla","tanpura","melody"],
            "title": vaar["name"],
            "dhuni_title": dhuni.get("title",""),
            "story": dhuni.get("story",""),
            "source":"virasat_dhuni",
        }

    def synthesize_reference(self, vaar_num, duration=30,
                             output_path=None):
        """
        ਧੁਨੀ ਦੇ ਢਾਂਚੇ ਤੋਂ reference audio ਬਣਾਓ (ਰਾਗ ਦੇ ਸਵਰ + ਤਾਲ)।
        """
        vaar = self.get_vaar(vaar_num)
        if not vaar or not LIBROSA_OK: return None
        raag  = RAAGS_31.get(vaar["raag"], RAAGS_31["Asa"])
        dhuni = vaar.get("dhuni") or {}
        bpm   = dhuni.get("bpm_est", 85)

        if output_path is None:
            output_path = f"dhuni_vaar_{vaar['num']}.wav"

        n = int(SR * duration)
        t = np.linspace(0, duration, n, dtype=np.float32)
        audio = np.zeros(n, dtype=np.float32)

        # ਤਾਨਪੁਰਾ drone — Sa + Pa
        audio += 0.12*np.sin(2*np.pi*self.sa_freq/2*t)
        audio += 0.08*np.sin(2*np.pi*self.sa_freq/2*1.5*t)

        # ਰਾਗ ਦੇ ਸਵਰਾਂ ਦੀ melody (aroha-avroha ਢੰਗ)
        swars = raag["swars"]
        seq = swars + swars[::-1][1:]   # ਚੜ੍ਹਾਈ + ਉਤਰਾਈ
        note_dur = 60.0 / bpm           # ਇੱਕ ਸਵਰ = ਇੱਕ beat
        note_n   = int(SR * note_dur)
        for i in range(int(duration / note_dur)):
            semi = seq[i % len(seq)]
            freq = self.sa_freq * (2 ** (semi / 12))
            s = i * note_n; e = min(s + note_n, n)
            if s >= n: break
            seg_t = np.linspace(0, (e-s)/SR, e-s)
            env = np.exp(-seg_t * 2.5)
            audio[s:e] += 0.3*np.sin(2*np.pi*freq*seg_t)*env

        # ਢੱਡ ਦੀ ਥਾਪ (ਬੀਰ ਰਸ ਲਈ)
        beat_n = int(SR * 60/bpm / 2)
        for i in range(0, n - beat_n, beat_n):
            if (i // beat_n) % 4 in (0, 3):
                seg_t = np.linspace(0, beat_n/SR, beat_n)
                thump = 0.35*np.sin(2*np.pi*85*seg_t)*np.exp(-seg_t*22)
                audio[i:i+beat_n] += thump.astype(np.float32)

        mx = np.max(np.abs(audio))
        if mx > 0: audio /= mx * 1.15
        fade = int(SR*1.5)
        audio[:fade]  *= np.linspace(0,1,fade)
        audio[-fade:] *= np.linspace(1,0,fade)

        sf.write(output_path, audio, SR)
        return output_path

    def format_vaar_info(self, vaar_num):
        vaar = self.get_vaar(vaar_num)
        if not vaar: return "ਵਾਰ ਨਹੀਂ ਮਿਲੀ"
        raag = RAAGS_31.get(vaar["raag"], {})
        lines = ["═"*52,
                 f"  {vaar['name']}",
                 "═"*52,
                 f"  ਰਾਗ: {vaar['raag']}  |  ਮਹਲਾ: {vaar['mahala']}  |  ਅੰਗ: {vaar['ang']}",
                 f"  ਰਾਗ ਸਮਾਂ: {raag.get('time','')}  |  ਰਸ: {raag.get('rasa','')}",
                 f"  ਸਵਰ: {' '.join(SWAR_NAMES[s] for s in raag.get('swars',[]))}"]
        ver = VaarVerification()
        def mark(field):
            return ver.marker(vaar["num"], field)
        lines[3] = (f"  {mark('raag')} ਰਾਗ: {vaar['raag']}  |  {mark('mahala')} ਮਹਲਾ: "
                    f"{vaar['mahala']}  |  {mark('ang')} ਅੰਗ: {vaar['ang']}")
        if vaar["dhuni"]:
            d = vaar["dhuni"]
            lines += ["",
                      f"  🎵 ਧੁਨੀ ਦਾ ਨਿਰਦੇਸ਼ {mark('dhuni_title')}:",
                      f"  {d['title']}",
                      "",
                      f"  {mark('story')} ਕਥਾ: {d['story']}",
                      f"  {mark('rasa')} ਰਸ: {d['rasa']}  |  {mark('tempo')} ਲੈਅ: "
                      f"{d['tempo']} (~{d['bpm_est']} BPM)",
                      f"  {mark('taal')} ਤਾਲ ਢੰਗ: {d['taal']}"]
        else:
            lines += ["", "  (ਇਸ ਵਾਰ ਨਾਲ ਕੋਈ ਧੁਨੀ ਨਿਰਧਾਰਿਤ ਨਹੀਂ)"]
        notes = ver.notes(vaar["num"])
        if notes:
            lines += ["", "  📜 ਵਿਦਵਾਨਾਂ ਦੀ ਪੜਤਾਲ:"]
            for n in notes[-5:]:
                lines.append(f"    • {n['field']}: {n['value']} — {n['scholar']}"
                             f" ({n['date']}) {n.get('source','')}")
        lines += ["", "  ✔ = ਛਪੇ ਸਰੋਤ ਨਾਲ ਮਿਲਿਆ   🧑‍🏫 = ਵਿਦਵਾਨ ਨੇ ਪੱਕਾ ਕੀਤਾ",
                  "  ⚠ = ਲੋਕ-ਪਰੰਪਰਾ / ਅੰਦਾਜ਼ਾ — ਪੜਤਾਲ ਲੋੜੀਂਦੀ"]
        if vaar["dhuni"]:
            lines.append("  🔊 'Reference audio' ਸਿਰਫ਼ ਰਾਗ ਦੀ ਆਰੋਹ-ਅਵਰੋਹ ਝਲਕ ਹੈ, "
                         "ਅਸਲ ਧੁਨੀ ਨਹੀਂ।")
        lines.append("═"*52)
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════
#  ਪੜਤਾਲ (VERIFICATION) — ਹਰ ਜਾਣਕਾਰੀ ਕਿੰਨੀ ਪੱਕੀ ਹੈ
# ═══════════════════════════════════════════════════════════════
FIELD_PROVENANCE = {
    # ਛਪੇ ਸਰੋਤਾਂ ਨਾਲ ਮਿਲਾਏ (Encyclopaedia of Sikhism "Dhuni"; SikhiWiki "Vaar")
    "name": "source", "raag": "source", "mahala": "source", "ang": "source",
    "dhuni_title": "source",
    # ਲੋਕ-ਪਰੰਪਰਾ — ਛਪਿਆ ਸਰੋਤ ਨਹੀਂ ਮਿਲਿਆ
    "story": "tradition",
    # Claude ਦੇ ਅੰਦਾਜ਼ੇ
    "rasa": "estimate", "tempo": "estimate", "bpm_est": "estimate",
    "taal": "estimate", "mood": "estimate",
}
PROVENANCE_SOURCES = [
    "Encyclopaedia of Sikhism (Punjabi University), 'Dhuni' — "
    "https://eos.learnpunjabi.org/DHUNI.html",
    "SikhiWiki, 'Vaar' — https://www.sikhiwiki.org/index.php/Vaar",
]


class VaarVerification:
    """
    ਵਿਦਵਾਨਾਂ ਦੀ ਪੜਤਾਲ ਦਾ ਰਿਕਾਰਡ (vaar_verification.json).
    ਮਿਸਾਲ:
        VaarVerification().record(5, "taal", "ਦੀਪਚੰਦੀ",
            scholar="ਭਾਈ ... (ਢਾਡੀ ਜਥਾ)", source="ਨਿੱਜੀ ਗੱਲਬਾਤ 2026")
    ਜਦੋਂ ਕੋਈ ਵਿਦਵਾਨ ਪੱਕਾ ਕਰੇ, ਉਹ ਖੇਤਰ ⚠ ਤੋਂ 🧑‍🏫 ਹੋ ਜਾਂਦਾ ਹੈ।
    """
    def __init__(self, path=None):
        self.path = path or os.path.join(
            str(amrit_paths.ROOT), "vaar_verification.json")
        self.data = {}
        if os.path.exists(self.path):
            try:
                with open(self.path, encoding="utf-8") as f:
                    self.data = json.load(f)
            except Exception:
                self.data = {}

    def record(self, vaar_num, field, value, scholar, source="", note=""):
        if not scholar:
            raise ValueError("ਵਿਦਵਾਨ ਦਾ ਨਾਮ ਜ਼ਰੂਰੀ ਹੈ")
        self.data.setdefault(str(vaar_num), []).append({
            "field": field, "value": value, "scholar": scholar,
            "source": source, "note": note,
            "date": time.strftime("%Y-%m-%d")})
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def notes(self, vaar_num):
        return self.data.get(str(vaar_num), [])

    def level(self, vaar_num, field):
        if any(n["field"] == field for n in self.notes(vaar_num)):
            return "scholar"
        return FIELD_PROVENANCE.get(field, "estimate")

    def marker(self, vaar_num, field):
        return {"scholar": "🧑‍🏫", "source": "✔"}.get(
            self.level(vaar_num, field), "⚠")

    def report(self):
        """ਕਿਹੜੀ ਵਾਰ ਦੇ ਕਿਹੜੇ ਖੇਤਰ ਅਜੇ ਪੜਤਾਲ ਮੰਗਦੇ ਹਨ।"""
        out = []
        for v in VAARS_22:
            if not v["dhuni"]:
                continue
            pending = [f for f in ("story", "tempo", "taal", "rasa")
                       if self.level(v["num"], f) not in ("scholar", "source")]
            out.append({"num": v["num"], "name": v["name"], "pending": pending})
        return out


# ═══════════════════════════════════════════════════════════════
#  SOUND ARK — ਸਦੀਵੀ ਆਵਾਜ਼ ਸੰਦੂਕ
#  ਹਰ ਆਵਾਜ਼/ਸਾਜ਼/ਧੁਨੀ ਦੀ ਕਾਪੀ ਰਹਿੰਦੀ ਦੁਨੀਆ ਤੱਕ
# ═══════════════════════════════════════════════════════════════
class SoundArk:
    """
    ਨੂਹ ਦੀ ਕਿਸ਼ਤੀ ਵਾਂਗ — ਪਰ ਆਵਾਜ਼ਾਂ ਲਈ।
    ਹਰ recording ਦੀਆਂ 3 ਕਾਪੀਆਂ + checksums + ਪੂਰੀ ਜਾਣਕਾਰੀ।

    Categories:
      dhadi      — ਢਾਡੀ ਵਾਰਾਂ
      kirtan     — ਕੀਰਤਨ/ਸ਼ਬਦ
      saaj       — ਸਾਜ਼ (ਤਾਊਸ, ਦਿਲਰੁਬਾ, ਸਰੰਦਾ, ਰਬਾਬ...)
      lok_dhuni  — ਲੋਕ ਧੁਨੀਆਂ
      awaaz      — ਬਜ਼ੁਰਗਾਂ/ਕਲਾਕਾਰਾਂ ਦੀਆਂ ਆਵਾਜ਼ਾਂ
      qissa      — ਕਿੱਸੇ/ਕਥਾਵਾਂ
    """
    CATEGORIES = ["dhadi","kirtan","saaj","lok_dhuni","awaaz","qissa","other"]

    # ਲੁਪਤ ਹੋ ਰਹੇ ਸਾਜ਼ — ਪਹਿਲ ਦੇ ਆਧਾਰ ਤੇ ਸੰਭਾਲੋ
    ENDANGERED_INSTRUMENTS = [
        {"name":"ਤਾਊਸ (Taus)",      "status":"ਬਹੁਤ ਦੁਰਲੱਭ",
         "info":"ਮੋਰ ਦੀ ਸ਼ਕਲ ਵਾਲਾ ਤੰਤੀ ਸਾਜ਼ — ਗੁਰੂ ਹਰਗੋਬਿੰਦ ਸਾਹਿਬ ਨਾਲ ਜੁੜਿਆ"},
        {"name":"ਦਿਲਰੁਬਾ (Dilruba)","status":"ਦੁਰਲੱਭ",
         "info":"ਤਾਊਸ ਦਾ ਛੋਟਾ ਰੂਪ — ਗੁਰੂ ਗੋਬਿੰਦ ਸਿੰਘ ਜੀ ਦੇ ਸਮੇਂ ਬਣਿਆ"},
        {"name":"ਸਰੰਦਾ (Saranda)",  "status":"ਲਗਭਗ ਲੁਪਤ",
         "info":"ਗੁਰੂ ਅਮਰਦਾਸ/ਅਰਜਨ ਦੇਵ ਜੀ ਦੇ ਸਮੇਂ ਦਾ ਤੰਤੀ ਸਾਜ਼"},
        {"name":"ਰਬਾਬ (Rabab)",     "status":"ਦੁਰਲੱਭ",
         "info":"ਭਾਈ ਮਰਦਾਨਾ ਜੀ ਦਾ ਸਾਜ਼ — ਗੁਰੂ ਨਾਨਕ ਸਾਹਿਬ ਦੀ ਬਾਣੀ ਦਾ ਪਹਿਲਾ ਸਾਥੀ"},
        {"name":"ਢੱਡ (Dhad)",       "status":"ਘਟ ਰਿਹਾ",
         "info":"ਢਾਡੀ ਵਾਰਾਂ ਦਾ ਮੁੱਖ ਸਾਜ਼ — ਛੋਟਾ ਦੋ-ਮੂੰਹਾ ਡਮਰੂ-ਨੁਮਾ ਢੋਲ"},
        {"name":"ਸਾਰੰਗੀ (Sarangi)", "status":"ਘਟ ਰਿਹਾ",
         "info":"ਢਾਡੀ ਜੱਥੇ ਦਾ ਦੂਜਾ ਸਾਜ਼ — ਮਨੁੱਖੀ ਆਵਾਜ਼ ਦੇ ਸਭ ਤੋਂ ਨੇੜੇ"},
        {"name":"ਤੂੰਬੀ (Tumbi)",    "status":"ਸੁਰੱਖਿਅਤ ਪਰ ਬਦਲ ਰਿਹਾ",
         "info":"ਇੱਕ ਤਾਰ ਵਾਲਾ ਲੋਕ ਸਾਜ਼"},
        {"name":"ਅਲਗੋਜ਼ੇ (Algoze)",  "status":"ਘਟ ਰਿਹਾ",
         "info":"ਜੋੜੀ ਬੰਸਰੀ — ਸਾਹ ਦੀ ਵਿਸ਼ੇਸ਼ ਤਕਨੀਕ ਲੁਪਤ ਹੋ ਰਹੀ ਹੈ"},
    ]

    def __init__(self, ark_dir="amrit_ark"):
        self.ark_dir = ark_dir
        self.audio_dir  = os.path.join(ark_dir, "audio")
        self.mirror_dir = os.path.join(ark_dir, "mirror")   # ਦੂਜੀ ਕਾਪੀ
        self.index_path = os.path.join(ark_dir, "ark_index.json")
        for d in [self.ark_dir, self.audio_dir, self.mirror_dir]:
            os.makedirs(d, exist_ok=True)
        for cat in self.CATEGORIES:
            os.makedirs(os.path.join(self.audio_dir, cat), exist_ok=True)
        self._index = self._load()

    def _load(self):
        if os.path.exists(self.index_path):
            with open(self.index_path, encoding="utf-8") as f:
                return json.load(f)
        return {"items":[], "total":0,
                "created": time.strftime("%Y-%m-%d")}

    def _save(self):
        self._index["total"] = len(self._index["items"])
        self._index["updated"] = time.strftime("%Y-%m-%d %H:%M")
        with open(self.index_path,"w",encoding="utf-8") as f:
            json.dump(self._index, f, indent=2, ensure_ascii=False)

    @staticmethod
    def _sha256(path):
        sha = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                sha.update(chunk)
        return sha.hexdigest()

    def preserve(self, filepath, title, category="other",
                 artist="", era="", region="", story="",
                 tags=None, progress_cb=None, rights="", consent=""):
        """
        ਆਵਾਜ਼ ਨੂੰ ਸਦਾ ਲਈ ਸੰਭਾਲੋ:
        1. ਅਸਲ ਫਾਈਲ ਬਿਲਕੁਲ ਉਵੇਂ ਹੀ (bit-exact) — ਕੋਈ ਬਦਲਾਅ ਨਹੀਂ.
           (ਪਹਿਲਾਂ mono 44.1kHz ਵਿੱਚ ਬਦਲੀ ਜਾਂਦੀ ਸੀ — stereo ਅਤੇ ਅਸਲ
            sample-rate ਗੁਆਚ ਜਾਂਦੇ ਸਨ. ਸੰਭਾਲ ਲਈ ਇਹ ਗ਼ਲਤ ਸੀ.)
        2. ਸੁਣਨ/ਵਰਤਣ ਲਈ WAV access-copy (ਅਸਲ channels + sample-rate, 24-bit)
        3. SHA-256 checksum ਦੋਵਾਂ ਦਾ
        4. Mirror + ਬਾਹਰੀ backup targets (3-2-1 ਨਿਯਮ, add_backup_target)
        5. metadata: ਕਲਾਕਾਰ, ਯੁੱਗ, ਇਲਾਕਾ, ਕਥਾ, ਹੱਕ (rights), ਸਹਿਮਤੀ (consent)
        """
        if not os.path.exists(filepath):
            return {"error":"File not found"}
        if category not in self.CATEGORIES: category = "other"
        if progress_cb: progress_cb(10, "ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ...")

        uid = hashlib.md5(
            f"{title}{time.time()}".encode()).hexdigest()[:12]
        ext = os.path.splitext(filepath)[1].lower() or ".bin"

        # 1. ਅਸਲ ਫਾਈਲ — bit-exact
        orig_dest = os.path.join(self.audio_dir, category, f"{uid}_original{ext}")
        shutil.copy2(filepath, orig_dest)

        # 2. Access copy — ਅਸਲ sample-rate ਅਤੇ channels ਬਰਕਰਾਰ
        dest = os.path.join(self.audio_dir, category, f"{uid}.wav")
        analysis, fmt = {}, "original only"
        try:
            data, file_sr = sf.read(filepath, dtype="float32", always_2d=True)
        except Exception:
            data, file_sr = None, None
            if LIBROSA_OK:
                try:
                    y, file_sr = librosa.load(filepath, sr=None, mono=False)
                    data = y.T if y.ndim > 1 else y[:, None]
                except Exception:
                    data = None
        if data is not None:
            sf.write(dest, data, file_sr, subtype="PCM_24")
            fmt = f"WAV PCM 24-bit {file_sr} Hz, {data.shape[1]} ch"
            if progress_cb: progress_cb(40, "ਵਿਸ਼ਲੇਸ਼ਣ...")
            if LIBROSA_OK:
                mono = data.mean(axis=1)
                if file_sr != SR:
                    mono = librosa.resample(mono, orig_sr=file_sr, target_sr=SR)
                analysis = self._analyze(mono)
        else:
            dest = orig_dest

        # 3. Checksums
        checksum = self._sha256(dest)
        orig_checksum = self._sha256(orig_dest)
        if progress_cb: progress_cb(70, "Mirror ਕਾਪੀ...")

        # 4. Mirror copy
        mirror = os.path.join(self.mirror_dir, os.path.basename(dest))
        shutil.copy2(dest, mirror)
        orig_mirror = os.path.join(self.mirror_dir, os.path.basename(orig_dest))
        if orig_dest != dest:
            shutil.copy2(orig_dest, orig_mirror)

        record = {
            "uid":       uid,
            "title":     title,
            "category":  category,
            "artist":    artist,
            "era":       era,
            "region":    region,
            "story":     story,
            "tags":      tags or [],
            "rights":    rights,     # ਮਿਸਾਲ: "ਪਰਿਵਾਰ ਦੀ ਇਜਾਜ਼ਤ", "public domain", "ਅਣਜਾਣ"
            "consent":   consent,    # ਮਿਸਾਲ: "ਪੁੱਤਰ ... ਨੇ 2026-09 ਵਿੱਚ ਲਿਖਤੀ ਸਹਿਮਤੀ ਦਿੱਤੀ"
            "source":    os.path.basename(filepath),
            "original_path": orig_dest,
            "original_checksum": orig_checksum,
            "original_mirror": orig_mirror if orig_dest != dest else mirror,
            "ark_path":  dest,
            "mirror_path": mirror,
            "checksum":  checksum,
            "format":    fmt,
            "analysis":  analysis,
            "preserved_at": time.strftime("%Y-%m-%d %H:%M"),
        }
        self._index["items"].append(record)
        self._save()
        if self._index.get("backup_targets"):
            if progress_cb: progress_cb(85, "ਬਾਹਰੀ backup...")
            self.sync_backups(only_uid=uid)
        if progress_cb: progress_cb(100, f"✅ '{title}' ਸਦਾ ਲਈ ਸੰਭਾਲਿਆ")
        return record

    # ── 3-2-1 BACKUP ─────────────────────────────────────────────
    #  3 ਕਾਪੀਆਂ, 2 ਵੱਖਰੇ ਮਾਧਿਅਮ (disk), 1 ਕਿਸੇ ਹੋਰ ਥਾਂ (cloud/ਦੂਜਾ ਘਰ)
    #  ਇੱਕੋ disk ਤੇ ark + mirror = ਸਿਰਫ਼ 1 ਮਾਧਿਅਮ. Disk ਖ਼ਰਾਬ = ਦੋਵੇਂ ਗਈਆਂ.
    def add_backup_target(self, path, label="", offsite=False):
        """
        path: ਬਾਹਰੀ disk (/Volumes/MyDrive/AmritArk) ਜਾਂ cloud-sync ਫੋਲਡਰ
              (~/Library/Mobile Documents/com~apple~CloudDocs/AmritArk — iCloud,
               ~/Google Drive/AmritArk ਆਦਿ).
        offsite=True: ਜੇ ਇਹ ਘਰੋਂ ਬਾਹਰ ਰਹਿੰਦੀ ਹੈ (cloud ਜਾਂ ਕਿਸੇ ਰਿਸ਼ਤੇਦਾਰ ਕੋਲ disk).
        """
        path = os.path.abspath(os.path.expanduser(path))
        os.makedirs(path, exist_ok=True)
        targets = self._index.setdefault("backup_targets", [])
        if not any(t["path"] == path for t in targets):
            cloud_hint = any(k in path for k in (
                "Mobile Documents", "CloudDocs", "Google Drive", "GoogleDrive",
                "Dropbox", "OneDrive", "CloudStorage"))
            targets.append({"path": path, "label": label or os.path.basename(path),
                            "offsite": bool(offsite or cloud_hint),
                            "added": time.strftime("%Y-%m-%d")})
            self._save()
        return targets

    def remove_backup_target(self, path):
        path = os.path.abspath(os.path.expanduser(path))
        self._index["backup_targets"] = [
            t for t in self._index.get("backup_targets", []) if t["path"] != path]
        self._save()

    def sync_backups(self, only_uid=None, progress_cb=None):
        """ਹਰ target ਤੇ ਹਰ ਫਾਈਲ + index ਕਾਪੀ; checksum ਨਾਲ ਪਰਖ."""
        report = {"copied": 0, "ok": 0, "failed": [], "targets": 0}
        targets = self._index.get("backup_targets", [])
        items = [i for i in self._index["items"]
                 if only_uid is None or i["uid"] == only_uid]
        for t in targets:
            if not os.path.isdir(t["path"]):
                report["failed"].append(f"target ਨਹੀਂ ਮਿਲਿਆ: {t['path']} "
                                        "(disk ਲੱਗੀ ਹੋਈ ਹੈ?)")
                continue
            report["targets"] += 1
            for n, it in enumerate(items):
                for key, ck in (("ark_path", "checksum"),
                                ("original_path", "original_checksum")):
                    src = it.get(key)
                    if not src or not it.get(ck):
                        continue
                    rel = os.path.relpath(src, self.ark_dir)
                    dst = os.path.join(t["path"], rel)
                    if os.path.exists(dst) and self._sha256(dst) == it[ck]:
                        report["ok"] += 1
                        continue
                    good = self._good_copy(it, key, ck)
                    if not good:
                        report["failed"].append(f"{it['title']}: ਕੋਈ ਠੀਕ ਕਾਪੀ ਨਹੀਂ")
                        continue
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(good, dst)
                    if self._sha256(dst) == it[ck]:
                        report["copied"] += 1
                    else:
                        report["failed"].append(f"{it['title']}: ਕਾਪੀ checksum ਨਹੀਂ ਮਿਲਿਆ")
                if progress_cb and items:
                    progress_cb(int((n + 1) / len(items) * 100), it["title"])
            shutil.copy2(self.index_path, os.path.join(t["path"], "ark_index.json"))
            t["last_sync"] = time.strftime("%Y-%m-%d %H:%M")
        self._save()
        return report

    def _copies(self, item, key="ark_path"):
        """ਇੱਕ ਫਾਈਲ ਦੀਆਂ ਸਾਰੀਆਂ ਥਾਵਾਂ (ark, mirror, ਹਰ backup target)."""
        src = item.get(key)
        if not src:
            return []
        mirror_key = {"ark_path": "mirror_path",
                      "original_path": "original_mirror"}[key]
        out = [src, item.get(mirror_key)]
        rel = os.path.relpath(src, self.ark_dir)
        for t in self._index.get("backup_targets", []):
            out.append(os.path.join(t["path"], rel))
        return [p for p in out if p]

    def _good_copy(self, item, key, ck):
        for p in self._copies(item, key):
            if os.path.exists(p) and self._sha256(p) == item.get(ck):
                return p
        return None

    def status_321(self):
        """ਇਮਾਨਦਾਰ ਹਿਸਾਬ: ਕਿੰਨੀਆਂ ਕਾਪੀਆਂ, ਕਿੰਨੇ ਵੱਖਰੇ disk, ਕੋਈ ਬਾਹਰ?"""
        locs = [self.ark_dir] + [t["path"] for t in
                                 self._index.get("backup_targets", [])
                                 if os.path.isdir(t["path"])]
        devices = set()
        for p in locs:
            try:
                devices.add(os.stat(p).st_dev)
            except OSError:
                pass
        copies = 2 + len(locs) - 1          # ark + mirror + targets
        offsite = any(t.get("offsite") for t in self._index.get("backup_targets", [])
                      if os.path.isdir(t["path"]))
        ok = copies >= 3 and len(devices) >= 2 and offsite
        tips = []
        if len(devices) < 2:
            tips.append("ਇੱਕ ਬਾਹਰੀ disk ਜੋੜੋ (ark + mirror ਇੱਕੋ disk ਤੇ ਹਨ)")
        if not offsite:
            tips.append("ਇੱਕ cloud ਫੋਲਡਰ (iCloud/Google Drive) ਜਾਂ ਘਰੋਂ ਬਾਹਰ "
                        "ਰੱਖੀ disk ਜੋੜੋ, offsite=True")
        return {"copies": copies, "media": len(devices), "offsite": offsite,
                "rule_321": ok, "tips": tips,
                "targets": self._index.get("backup_targets", [])}

    def _analyze(self, y):
        try:
            tempo, _ = librosa.beat.beat_track(y=y, sr=SR)
            chroma = librosa.feature.chroma_cqt(y=y, sr=SR)
            cm = np.mean(chroma, axis=1)
            keys = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
            return {
                "duration": round(len(y)/SR, 2),
                "bpm":      round(float(np.atleast_1d(tempo)[0]),1),
                "key":      keys[int(np.argmax(cm))],
                # float() ਜ਼ਰੂਰੀ: numpy float32 JSON ਵਿੱਚ ਸੇਵ ਨਹੀਂ ਹੁੰਦਾ
                # (ਪਹਿਲਾਂ ਇਸੇ ਕਾਰਨ ਹਰ preserve() crash ਹੁੰਦਾ ਸੀ)
                "rms_db":   round(float(20*np.log10(
                                np.sqrt(np.mean(y**2))+1e-9)),1),
            }
        except Exception:
            return {}

    def verify_integrity(self):
        """ਸਾਰੀਆਂ ਫਾਈਲਾਂ ਦੇ checksums ਚੈੱਕ ਕਰੋ — ਕੁਝ ਖ਼ਰਾਬ ਤਾਂ ਨਹੀਂ?"""
        """
        ਹਰ ਕਾਪੀ (ark, mirror, ਹਰ backup target) ਦਾ checksum ਪਰਖੋ.
        ਖ਼ਰਾਬ/ਗੁੰਮ ਕਾਪੀ → ਕਿਸੇ ਵੀ *ਠੀਕ ਪਰਖੀ* ਕਾਪੀ ਤੋਂ ਮੁਰੰਮਤ.
        (ਪਹਿਲਾਂ mirror ਨੂੰ ਬਿਨਾਂ ਪਰਖੇ ਕਾਪੀ ਕਰ ਦਿੰਦਾ ਸੀ — ਖ਼ਰਾਬ mirror
         ਚੰਗੀ ਫਾਈਲ ਉੱਤੇ ਚੜ੍ਹ ਸਕਦਾ ਸੀ.)
        """
        report = {"ok": 0, "corrupted": [], "missing": [], "repaired": 0,
                  "copies_checked": 0}
        for item in self._index["items"]:
            for key, ck in (("ark_path", "checksum"),
                            ("original_path", "original_checksum")):
                if not item.get(key) or not item.get(ck):
                    continue
                good = self._good_copy(item, key, ck)
                bad_any = False
                for p in self._copies(item, key):
                    # ਬਾਹਰੀ disk ਲੱਗੀ ਨਹੀਂ → ਉਸ ਨੂੰ ਛੱਡੋ
                    root_ok = any(p.startswith(t["path"]) and os.path.isdir(t["path"])
                                  for t in self._index.get("backup_targets", []))
                    if not (p.startswith(self.ark_dir) or root_ok):
                        continue
                    report["copies_checked"] += 1
                    if os.path.exists(p) and self._sha256(p) == item[ck]:
                        continue
                    bad_any = True
                    if good:
                        os.makedirs(os.path.dirname(p), exist_ok=True)
                        shutil.copy2(good, p)
                        report["repaired"] += 1
                if good is None:
                    (report["missing"] if not any(os.path.exists(p) for p in
                     self._copies(item, key)) else report["corrupted"]).append(
                        f"{item['title']} ({key})")
                elif not bad_any:
                    report["ok"] += 1
        return report

    def search(self, query="", category=None):
        items = self._index["items"]
        if category:
            items = [i for i in items if i["category"]==category]
        if query:
            q = query.lower()
            items = [i for i in items if
                     q in i["title"].lower() or
                     q in i.get("artist","").lower() or
                     q in i.get("story","").lower() or
                     q in " ".join(i.get("tags",[])).lower()]
        return items

    def stats(self):
        cats = {}
        total_dur = 0
        for i in self._index["items"]:
            cats[i["category"]] = cats.get(i["category"],0)+1
            total_dur += i.get("analysis",{}).get("duration",0)
        return {"total": len(self._index["items"]),
                "categories": cats,
                "total_hours": round(total_dur/3600, 2)}

    def list_all(self):
        return self._index["items"]


# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("ਅਮ੍ਰਿਤ ਵਿਰਾਸਤ — Test")
    print("="*50)
    dr = DhuniReconstructor()
    print(f"\n22 ਵਾਰਾਂ ਵਿੱਚੋਂ {len(dr.list_dhuni_vaars())} ਨਾਲ ਧੁਨੀ ਨਿਰਧਾਰਿਤ:")
    for v in dr.list_dhuni_vaars():
        print(f"  {v['num']:2d}. {v['name']} — {v['dhuni']['title'][:35]}...")
    print()
    print(dr.format_vaar_info(5))   # ਆਸਾ ਕੀ ਵਾਰ
    ark = SoundArk()
    print(f"\nSound Ark: {ark.stats()}")
    print(f"ਲੁਪਤ ਹੋ ਰਹੇ ਸਾਜ਼: {len(SoundArk.ENDANGERED_INSTRUMENTS)}")
    print("\n✅ virasat_core.py ਤਿਆਰ!")
