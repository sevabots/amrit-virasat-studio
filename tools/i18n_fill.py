# -*- coding: utf-8 -*-
"""
i18n_fill.py — translate the Studio's remaining Punjabi screen texts into English with YOUR model (2026-11-22)

    python3 tools/i18n_fill.py              # translate everything still empty in i18n/en.json
    python3 tools/i18n_fill.py --limit 50   # only 50 (to see the quality first)
    python3 tools/i18n_fill.py --dry-run    # show what would be sent, send nothing
    python3 tools/i18n_fill.py --redo "ਕੁਝ ਲਿਖਤ"   # translate one text again

It uses the models you set in ⚙️ Brains & Models (model_hub): Gemini, Claude, OpenAI, Ollama … in your order.
A cheap fast model (Gemini Flash, or a local one) is enough: about 1,200 short texts, ~40 per request.
Texts the Studio showed untranslated while you used it in English (~/.amrit_virasat/i18n_missing.json) are
added too.

Every answer is checked before it is kept: the same {} and {#} gaps, the same HTML tags, no Gurmukhi left,
the emoji at the start kept. A text that fails stays empty (and is tried again next time).
The file is saved after every batch, so stopping loses nothing.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for sub in ("", "studio", "engines/brain"):
    sys.path.insert(0, str(ROOT / sub))
try:
    import amrit_paths  # noqa: F401
except Exception:
    pass
import i18n  # noqa: E402

G = re.compile(r"[਀-੿]")
TAG = re.compile(r"<[^>]+>")
BATCH = 40

SYSTEM = ("You translate the screen texts of a desktop music and heritage studio (Punjabi music, Sikh kirtan, "
          "raag, tabla, audio repair, audiobooks) from Punjabi (Gurmukhi) to clear, short UI English.\n"
          "Rules: keep emoji, symbols, numbers, keyboard keys, file names and English words exactly; keep every "
          "{} and {#} gap exactly as many times; keep every HTML tag exactly; keep line breaks; translate meaning, "
          "not word by word; buttons stay short; music terms stay in their usual English spelling (raag, taal, "
          "swar, Sa Re Ga, tabla, kirtan, shabad, Gurbani, Ang). Do not add anything. If a text is already "
          "partly English, give the whole text in English.")


def ok(src: str, en) -> bool:
    if not isinstance(en, str) or not en.strip() or G.search(en):
        return False
    if src.count("{}") != en.count("{}") or src.count("{#}") != en.count("{#}"):
        return False
    if i18n._tags(src) != i18n._tags(en):
        return False
    lead = re.match(r"^[^\w਀-੿{<]*", src).group(0).strip()
    if lead and not en.lstrip().startswith(lead):
        return False
    return True


def todo(data: dict, redo=None) -> list:
    out = []
    for sect in ("strings", "patterns"):
        for k, v in data[sect].items():
            if (not v and k not in i18n.KEEP) or (redo and k == redo):
                out.append((sect, k))
    try:
        seen = json.loads(i18n.missing_file().read_text(encoding="utf-8"))
    except Exception:
        seen = {}
    for k in seen:
        sect = "patterns" if "{#}" in k else "strings"
        if k not in data["strings"] and k not in data["patterns"]:
            data[sect][k] = None
            out.append((sect, k))
    return out


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
    redo = args[args.index("--redo") + 1] if "--redo" in args else None
    data = json.loads(i18n.EN_FILE.read_text(encoding="utf-8"))
    data.setdefault("strings", {})
    data.setdefault("patterns", {})
    items = todo(data, redo)
    if limit:
        items = items[:limit]
    print(f"{len(items)} texts to translate")
    if not items:
        return 0
    if dry:
        for s, k in items[:20]:
            print(" ·", k[:90].replace("\n", " ⏎ "))
        return 0
    import model_hub as mh
    good = bad = 0
    t0 = time.time()
    for b in range(0, len(items), BATCH):
        chunk = items[b:b + BATCH]
        req = {str(i): k for i, (_, k) in enumerate(chunk)}
        prompt = ("Translate each value to English. Return only JSON with the same keys: {\"0\": \"...\", ...}\n\n"
                  + json.dumps(req, ensure_ascii=False, indent=0))
        try:
            ans = mh.ask_json(prompt, system=SYSTEM, max_tokens=6000, timeout=300)
        except Exception as e:
            print(f"  ⚠️ model error: {str(e)[:200]}")
            ans = None
        if not isinstance(ans, dict):
            bad += len(chunk)
            print(f"  ⚠️ batch {b // BATCH + 1}: no usable answer")
            continue
        for i, (sect, k) in enumerate(chunk):
            en = ans.get(str(i))
            if ok(k, en):
                data[sect][k] = en.strip("\n") if not k.endswith("\n") else en
                good += 1
            else:
                bad += 1
        i18n.EN_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  batch {b // BATCH + 1}/{(len(items) + BATCH - 1) // BATCH}: kept {good}, refused {bad} · {time.time() - t0:.0f}s")
    left = sum(1 for s in ("strings", "patterns") for k, v in data[s].items() if not v and k not in i18n.KEEP)
    print(f"\n✅ translated {good} · refused {bad} (they stay empty and are tried next time) · still empty: {left}")
    print("Restart the Studio in English to see them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
