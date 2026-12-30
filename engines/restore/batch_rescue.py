# -*- coding: utf-8 -*-
"""
batch_rescue.py — 📚 ਕਈ recordings ਇੱਕੋ ਵਾਰ · batch queue for Voice Rescue (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Idea from UVR's batch queue: drop a whole folder of old recordings and walk away.
Different from UVR: with `auto_check` every file is first measured by the Repair Assistant
(hum, clicks, noise, bandwidth) and gets ITS OWN cleaning options — a clean studio take is not
de-hissed just because the tape next to it needed it.

  expand(paths)                     files and folders → the audio/video files inside, in order
  run(files, mode, engine, opts,    one after another; a file that fails is noted and the queue goes on;
      auto_check, …)                should_stop() is asked between files; on_item(i, state, item) for the UI
  report_text(result)               what happened to each file (also written next to the results)
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import voice_rescue as vr

EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aiff", ".aif", ".opus", ".aac",
        ".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


def expand(paths):
    """Files and folders → every audio/video file (folders are walked, names sorted, no doubles, no hidden)."""
    out, seen = [], set()

    def add(p):
        p = Path(p)
        if p.name.startswith((".", "_")) or p.suffix.lower() not in EXTS:
            return
        k = str(p.resolve())
        if k not in seen:
            seen.add(k)
            out.append(str(p))
    for p in paths or []:
        p = Path(p)
        if p.is_dir():
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs if not d.startswith((".", "_")))
                for f in sorted(files):
                    add(Path(root) / f)
        elif p.is_file():
            add(p)
    return out


def run(files, mode="voice", engine="auto", opts=None, auto_check=False, music=None, progress=None,
        should_stop=None, on_item=None, lib=None):
    """
    Clean every file with vr.rescue(). Returns
      {"items": [{"file", "state": done|failed|skipped, "dir", "seconds", "error", "preset", "summary"}],
       "done", "failed", "skipped", "seconds", "report"}
    """
    files = list(files)
    n = len(files)
    items = [{"file": f, "state": "waiting", "dir": None, "seconds": 0.0, "error": None, "preset": None,
              "summary": None} for f in files]
    t_all = time.time()

    def tell(i, state):
        items[i]["state"] = state
        if on_item:
            try:
                on_item(i, state, dict(items[i]))
            except Exception:
                pass

    for i, f in enumerate(files):
        if should_stop and should_stop():
            for j in range(i, n):
                tell(j, "skipped")
            break
        name = os.path.basename(f)
        tell(i, "running")
        t0 = time.time()

        def prog(p, m, i=i, name=name):
            if progress:
                progress(int((i + max(0, min(100, p)) / 100) / n * 100), f"📚 {i + 1}/{n} · {name} — {m}")
        try:
            o = dict(opts or {})
            if auto_check:
                import repair_assistant as ra
                prog(2, "🔍 ਜਾਂਚ…")
                d = ra.diagnose(f)
                keep = {k: o[k] for k in ("target", "voice_db", "music_db") if k in o}
                o.update(d["opts"])
                o.update(keep)                               # ਮੰਚ ਤੇ ਉੱਚਾਈ ਦੀ ਚੋਣ ਤੁਹਾਡੀ ਹੀ ਰਹੇ
                items[i]["preset"], items[i]["summary"] = d["preset_name"], d["summary"]
            info = vr.rescue(f, Path(f).stem, mode, music, engine, o, progress=prog, lib=lib)
            items[i]["dir"] = info["dir"]
            items[i]["seconds"] = round(time.time() - t0, 1)
            tell(i, "done")
        except Exception as e:
            items[i]["error"] = (str(e) or type(e).__name__)[:300]
            items[i]["seconds"] = round(time.time() - t0, 1)
            tell(i, "failed")
    res = {"items": items, "done": sum(1 for x in items if x["state"] == "done"),
           "failed": sum(1 for x in items if x["state"] == "failed"),
           "skipped": sum(1 for x in items if x["state"] == "skipped"),
           "seconds": round(time.time() - t_all, 1), "report": None}
    try:
        base = Path(lib) if lib else vr.LIB
        base.mkdir(parents=True, exist_ok=True)
        rp = base / f"_batch_{time.strftime('%Y%m%d-%H%M%S')}.txt"
        rp.write_text(report_text(res), encoding="utf-8")
        res["report"] = str(rp)
    except Exception:
        pass
    if progress:
        progress(100, summary_line(res))
    return res


def summary_line(res):
    n = len(res["items"])
    s = f"📚 {n} ਵਿੱਚੋਂ {res['done']} ਤਿਆਰ"
    if res["failed"]:
        s += f" · {res['failed']} ਨਹੀਂ ਹੋਈ"
    if res["skipped"]:
        s += f" · {res['skipped']} ਰੋਕਣ ਕਰਕੇ ਰਹਿ ਗਈ"
    return s + f" · {res['seconds']:.0f} s"


def report_text(res):
    mark = {"done": "✅", "failed": "❌", "skipped": "⏭", "waiting": "⏳", "running": "▶"}
    rows = [summary_line(res), ""]
    for x in res["items"]:
        line = f"{mark.get(x['state'], '?')} {os.path.basename(x['file'])}"
        if x["preset"]:
            line += f"  · 🔍 {x['preset']}"
        if x["state"] == "done":
            line += f"  · {x['seconds']:.0f} s  → {x['dir']}"
        if x["error"]:
            line += f"  · {x['error']}"
        rows.append(line)
        if x["summary"]:
            rows.append(f"      {x['summary']}")
    return "\n".join(rows) + "\n"
