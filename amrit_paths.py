# -*- coding: utf-8 -*-
"""
amrit_paths.py — ਵਿਰਾਸਤ Studio ਦਾ ਨਕਸ਼ਾ (2026-10 ਫੋਲਡਰ-ਢਾਂਚਾ)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਕੋਡ ਹੁਣ ਫੋਲਡਰਾਂ ਵਿੱਚ ਹੈ (studio/, engines/…, tools/), ਪਰ ਹਰ ਫਾਈਲ ਪਹਿਲਾਂ ਵਾਂਗ
`import raag_engine` ਨਾਲ ਹੀ ਮਿਲਦੀ ਹੈ: ਇਹ ਫਾਈਲ ਉਹਨਾਂ ਫੋਲਡਰਾਂ ਨੂੰ Python ਦੇ ਰਸਤੇ
(sys.path) ਵਿੱਚ ਜੋੜ ਦਿੰਦੀ ਹੈ। ਨਵੀਂ .py ਫਾਈਲ? ਸਹੀ ਫੋਲਡਰ ਵਿੱਚ ਰੱਖੋ, ਬੱਸ।

    python3 amrit_paths.py              → ਪੂਰਾ ਨਕਸ਼ਾ: ਹਰ ਫੋਲਡਰ, ਹਰ ਫਾਈਲ, ਇੱਕ-ਲਾਈਨ ਕੰਮ
    python3 amrit_paths.py raag_engine  → ਇਹ ਫਾਈਲ ਕਿੱਥੇ ਹੈ

ROOT        ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (~/Amrit_Virasat). ਸਾਰੇ data ਫੋਲਡਰ (audiobooks/, amrit_ark/, …) ਇੱਥੇ।
CODE_DIRS   ਕੋਡ ਵਾਲੇ ਫੋਲਡਰ
bridge()    ਜੜ੍ਹ ਵਿਚਲੀਆਂ 7 ਪੁਲ-ਫਾਈਲਾਂ (agentic_os ਲਈ) ਇਸ ਨਾਲ ਅਸਲ ਫਾਈਲ ਖੋਲ੍ਹਦੀਆਂ ਹਨ
code_files() ਸਾਰੀਆਂ ਕੋਡ ਫਾਈਲਾਂ (doctor ਦੀ compile ਜਾਂਚ ਲਈ)
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_ROOT_S = str(ROOT)

CODE_DIRS = (
    ("studio",           "🖥  GUI ਟੈਬਾਂ — ਜੋ ਸਕਰੀਨ ਤੇ ਦਿਸਦਾ ਹੈ"),
    ("engines/music",    "🎹 ਸੰਗੀਤ ਬਣਾਉਣਾ — ਸਾਜ਼, sequencer, mixer, MIDI, composer"),
    ("engines/analysis", "🔍 ਸੁਣ ਕੇ ਪਛਾਣ — ਰਾਗ, ਸਾਜ਼, ਸਵਰ/ਤਾਲ, stems, ਕੌਰਡ ਤੇ ਸੁਰ"),
    ("engines/restore",  "🎚 ਪੁਰਾਣੀਆਂ recordings ਦੀ ਬਹਾਲੀ ਅਤੇ ਸਫ਼ਾਈ"),
    ("engines/voice",    "🗣 ਆਵਾਜ਼ + ਆਡੀਓਬੁੱਕ — ਕਿਤਾਬ→ਆਡੀਓ, TTS, voice design"),
    ("engines/cinema",   "🎬 ਸਿਨੇਮਾ — ਕਹਾਣੀ → ਪਟਕਥਾ → ਫਿਲਮ"),
    ("engines/virasat",  "🏛 ਵਿਰਾਸਤ — Sound Ark, ਵਾਰਾਂ, ਨੋਟਬੁੱਕ, audio/video overview"),
    ("engines/brain",    "🧠 AI ਦਿਮਾਗ਼ — local LLM, Claude, ਗੀਤ-ਲਿਖਾਈ"),
    ("engines/media",    "🎞 Media Lab — link ਤੋਂ ਲਿਆਓ, ਆਵਾਜ਼↔ਲਿਖਤ, ਸਾਰ, ਵੀਡੀਓ ਸੰਪਾਦਨ, ਬੋਲ (LRC), ਲਿਖਤ-ਕੱਟ"),
    ("tools",            "🩺 ਜਾਂਚ ਅਤੇ ਟੈਸਟ (tools/production/ = ਖ਼ਾਸ ਕਿਤਾਬਾਂ ਦੀਆਂ scripts)"),
)
_SKIP = {".git", ".venv", ".venv_indicf5", "__pycache__", "_archive", "node_modules"}


def _same(a, b):
    try:
        return os.path.realpath(a or ".") == os.path.realpath(b)
    except Exception:
        return False


def setup():
    """ਕੋਡ-ਫੋਲਡਰ sys.path ਵਿੱਚ, ਜੜ੍ਹ ਤੋਂ ਠੀਕ ਪਹਿਲਾਂ — ਤਾਂ ਜੋ ਅਸਲ ਫਾਈਲ ਪਹਿਲਾਂ ਮਿਲੇ,
    ਜੜ੍ਹ ਵਿਚਲੀ ਪੁਲ-ਫਾਈਲ ਨਹੀਂ. ਦੁਬਾਰਾ ਬੁਲਾਉਣਾ ਸੁਰੱਖਿਅਤ ਹੈ."""
    if not any(_same(p, _ROOT_S) for p in sys.path):
        sys.path.insert(0, _ROOT_S)
    at = next(i for i, p in enumerate(sys.path) if _same(p, _ROOT_S))
    for rel, _ in reversed(CODE_DIRS):
        d = os.path.join(_ROOT_S, *rel.split("/"))
        if os.path.isdir(d) and not any(_same(p, d) for p in sys.path):
            sys.path.insert(at, d)


def bridge(name, rel):
    """ਪੁਲ-ਫਾਈਲ ਲਈ: ਅਸਲ ਫਾਈਲ (rel, ਜੜ੍ਹ ਤੋਂ) ਨੂੰ ਉਸੇ ਨਾਮ ਹੇਠ ਖੋਲ੍ਹੋ.
    import ਹੋਵੇ → sys.modules[name] ਅਸਲ module ਬਣ ਜਾਂਦਾ ਹੈ (ਸਭ functions/classes ਉਹੀ).
    ਸਿੱਧੀ ਚੱਲੇ (python3 ~/Amrit_Virasat/x.py …) → ਅਸਲ ਫਾਈਲ __main__ ਵਜੋਂ ਚੱਲਦੀ ਹੈ."""
    real = os.path.join(_ROOT_S, *rel.split("/"))
    if name == "__main__":
        import runpy
        sys.argv[0] = real
        runpy.run_path(real, run_name="__main__")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, real)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)


def code_files():
    """ਜੜ੍ਹ ਤੋਂ ਸਾਰੀਆਂ ਕੋਡ ਫਾਈਲਾਂ ਦੇ ਰਸਤੇ (ਜੜ੍ਹ + CODE_DIRS; _archive ਨਹੀਂ)."""
    out = [f for f in sorted(os.listdir(_ROOT_S)) if f.endswith(".py")]
    for rel, _ in CODE_DIRS:
        base = os.path.join(_ROOT_S, *rel.split("/"))
        for dp, dns, fns in os.walk(base):
            dns[:] = sorted(d for d in dns if d not in _SKIP)
            out += [os.path.relpath(os.path.join(dp, f), _ROOT_S)
                    for f in sorted(fns) if f.endswith(".py")]
    return out


def where(name):
    """'raag_engine' → ਪੂਰਾ ਰਸਤਾ (ਨਾ ਮਿਲੇ ਤਾਂ None)."""
    name = name[:-3] if name.endswith(".py") else name
    for rel in code_files():
        if os.path.basename(rel)[:-3] == name:
            p = os.path.join(_ROOT_S, rel)
            if rel == os.path.basename(rel) and _is_bridge(p):
                continue
            return p
    return None


def _is_bridge(path):
    try:
        with open(path, encoding="utf-8") as f:
            return "_ap.bridge(" in f.read(2000)
    except Exception:
        return False


def _summary(path):
    import ast
    try:
        with open(path, encoding="utf-8") as f:
            doc = ast.get_docstring(ast.parse(f.read())) or ""
    except Exception:
        return ""
    stem = os.path.basename(path)
    for line in doc.splitlines():
        s = line.strip()
        if s == stem:                          # ਪਹਿਲੀ ਲਾਈਨ ਸਿਰਫ਼ ਫਾਈਲ ਦਾ ਨਾਮ → ਅਗਲੀ ਲਾਈਨ
            continue
        if s and not set(s) <= set("━═─-=* "):
            if " — " in s:
                s = s.split(" — ", 1)[1]
            return s[:90]
    return ""


def print_map():
    print(f"ਵਿਰਾਸਤ Studio — {ROOT}\n")
    top = sorted((f for f in code_files() if os.sep not in f),
                 key=lambda f: (f != "main_v5.py", f != "amrit_paths.py", f))
    print("📁 (ਜੜ੍ਹ)")
    for f in top:
        tag = "   ↪ ਪੁਲ-ਫਾਈਲ (agentic_os ਲਈ)" if _is_bridge(os.path.join(_ROOT_S, f)) else \
              "   " + _summary(os.path.join(_ROOT_S, f))
        print(f"   {f:38s}{tag}")
    for rel, what in CODE_DIRS:
        files = [f for f in code_files() if f.startswith(rel.replace("/", os.sep) + os.sep)]
        print(f"\n📁 {rel}/   {what}")
        for f in files:
            print(f"   {os.path.relpath(f, rel):38s}   {_summary(os.path.join(_ROOT_S, f))}")


setup()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        for n in sys.argv[1:]:
            print(f"{n}: {where(n) or 'ਨਹੀਂ ਮਿਲੀ'}")
    else:
        print_map()
