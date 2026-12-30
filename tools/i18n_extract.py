# -*- coding: utf-8 -*-
"""
i18n_extract.py — collect every Punjabi screen text into i18n/en.json (2026-11-22)

    python3 tools/i18n_extract.py            # add new texts, keep every translation already there
    python3 tools/i18n_extract.py --report   # only count

Reads studio/*.py and main_v5.py (not the engines: their Punjabi is mostly prompts to AI models, which must
stay as they are). Docstrings are skipped. An f-string becomes a pattern ('✅ {} ਫ਼ਾਈਲਾਂ'). A text that already
carries its English ('ਸੰਭਾਲੋ · Save') gets that English at once; the rest is left empty for
tools/i18n_fill.py (your own model) or for a person to fill.
"""
from __future__ import annotations

import ast
import glob
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "studio"))
import i18n  # noqa: E402

G = re.compile(r"[਀-੿]")
REGEX = re.compile(r"\\[bsdw]|\|[^ ].*\||^[^ |]+\|[^ |]+$")   # command-matching patterns, not screen text
MAX_LEN = 400            # longer texts are AI prompts or help pages, not screen labels


def sources():
    return sorted(glob.glob(str(ROOT / "studio" / "*.py"))) + [str(ROOT / "main_v5.py")]


def _docstring_ids(tree):
    out = set()
    for x in ast.walk(tree):
        if isinstance(x, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and x.body:
            b = x.body[0]
            if isinstance(b, ast.Expr) and isinstance(getattr(b, "value", None), ast.Constant) and isinstance(b.value.value, str):
                out.add(id(b.value))
    return out


def _template(js: ast.JoinedStr):
    parts = []
    for v in js.values:
        if isinstance(v, ast.Constant) and isinstance(v.value, str):
            parts.append(v.value.replace("{", "{{").replace("}", "}}") if False else v.value)
        else:
            parts.append("{}")
    tpl = "".join(parts)
    tpl = re.sub(r"(\{\}){2,}", "{}", tpl)          # two values side by side → one gap
    return tpl


def collect():
    strings, patterns, where = {}, {}, {}
    for f in sources():
        rel = str(Path(f).relative_to(ROOT))
        try:
            tree = ast.parse(Path(f).read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        docs = _docstring_ids(tree)
        fparts = set()
        for x in ast.walk(tree):
            if isinstance(x, ast.JoinedStr):
                for v in x.values:
                    fparts.add(id(v))
                tpl = _template(x)
                if G.search(tpl) and len(tpl) <= MAX_LEN and tpl.strip("{} \n"):
                    patterns[tpl] = None
                    where.setdefault(tpl, rel)
        for x in ast.walk(tree):
            if isinstance(x, ast.Constant) and isinstance(x.value, str) and id(x) not in docs and id(x) not in fparts:
                s = x.value
                if G.search(s) and len(s) <= MAX_LEN and not REGEX.search(s):
                    strings[s] = None
                    where.setdefault(s, rel)
    return strings, patterns, where


def main():
    report = "--report" in sys.argv
    strings, patterns, where = collect()
    try:
        old = json.loads(i18n.EN_FILE.read_text(encoding="utf-8"))
    except Exception:
        old = {}
    os_, op = old.get("strings") or {}, old.get("patterns") or {}
    auto = 0
    for d, o in ((strings, os_), (patterns, op)):
        for k in d:
            if o.get(k):
                d[k] = o[k]
            else:
                e = i18n.english_part(k) if "{}" not in k else None
                if e is None and "{}" in k:
                    e2 = i18n.english_part(k.replace("{}", "⁣"))
                    e = e2.replace("⁣", "{}") if e2 and e2.count("⁣") == k.count("{}") else None
                if e:
                    d[k] = e
                    auto += 1
        for k, v in o.items():                     # keep translations of texts that moved or came from the app
            if k not in d and v:
                d[k] = v
    done = sum(1 for v in strings.values() if v) + sum(1 for v in patterns.values() if v)
    total = len(strings) + len(patterns)
    print(f"texts {len(strings)} · patterns {len(patterns)} · translated {done}/{total} (of these, automatic now: {auto})")
    if report:
        return
    i18n.EN_FILE.parent.mkdir(parents=True, exist_ok=True)
    out = {"_about": "Punjabi screen text → English. Empty = not translated yet (tools/i18n_fill.py, or by hand). "
                     "{} = a value filled in by the program; {#} = a number.",
           "strings": dict(sorted(strings.items())), "patterns": dict(sorted(patterns.items()))}
    i18n.EN_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {i18n.EN_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
