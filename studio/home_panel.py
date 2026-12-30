# -*- coding: utf-8 -*-
"""
home_panel.py — 🏠 ਮੁੱਖ ਪੰਨਾ · Home (the Studio's first screen, 2026-11-15)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Built from a screen-by-screen comparison with Moises, NaadSadhana, Gemini Notebook (NotebookLM),
ElevenLabs Studio, Gur Shabad Keertan and GSRiyaz — every one of them opens on a home/library screen;
the Studio used to open on an empty tool.

  • one big "drop anything" box (Moises / Gemini Notebook): a song, old recording, video, PDF, lyrics
    or link — the Studio lists what it can do with it, across every tab
  • tasks grouped by what you want to do (NaadSadhana): song work · save heritage · speech & text ·
    create & learn — one click opens the right tab and sub-tab
  • recent work from every tool with ▶ play right here (Gemini Notebook, ElevenLabs)
  • what is ready on this computer (ffmpeg, best separation AI, speech-to-text, a text model) with
    the fix shown when something is missing
  • 🧭 a one-minute first-run tour (idea from Audapolis' per-screen tours), runs once, replay any time

main_v5.py: HomePanel(get_tabs=lambda: self.main_tabs, get_router=lambda: self.drop_router)
"""
from __future__ import annotations

import html
import json
import os
import shutil
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QScrollArea, QSizePolicy, QTabWidget, QVBoxLayout, QWidget)

import amrit_paths
from ui_kit import DropZone, Player, btn, open_path, reveal, toggle_select_all, trash_paths

HOME_TITLE = "🏠 ਮੁੱਖ"
ROOT = Path(amrit_paths.ROOT)

# (group, [(icon, title, subtitle, tab title, sub-tab: index | text | None)])
# MVP focus (2026-11-26): 3 core tools on Home; all remaining tools live under Left Sidebar → 'ਹੋਰ ਸੰਦ · More Tools'.
GROUPS = [
    ("✨ ਮੁੱਖ ਸੰਦ · Core Tools", "#F4A848", [
        ("🎙", "ਆਵਾਜ਼ ਬਚਾਓ", "ਪੁਰਾਣੇ ਗੀਤ ਦੀ ਸਾਫ਼ ਆਵਾਜ਼ · voice rescue", "🎙 ਆਵਾਜ਼ ਬਚਾਓ", None),
        ("📝", "ਆਵਾਜ਼ → ਲਿਖਤ", "subtitles, ਸਾਰ · transcribe", "🎞 Media Lab", "ਆਵਾਜ਼→ਲਿਖਤ"),
        ("🎚", "ਅਰੇਂਜ · ਗੀਤ ਤੇ video", "tracks, mic ਰਿਕਾਰਡ, 9:16 Shorts", "🎚 ਅਰੇਂਜ", None),
    ]),
]

MORE_TOOLS = [
    ("🎵 ਗੀਤ ਨਾਲ ਕੰਮ · Song work", "#F4A848", [
        ("📥", "ਹਿੱਸੇ ਵੱਖ ਕਰੋ · Stems", "ਆਵਾਜ਼, ਢੋਲ, ਸਾਜ਼ · stems", "📥 Stems", None),
        ("🎸", "ਕੌਰਡ ਤੇ ਸੁਰ · Chords", "key, ਸਾ, ਸਰਗਮ · chords", "🎸 ਗੀਤ ਸੰਦ", 0),
        ("🎤", "ਨਾਲ ਚੱਲਦੇ ਬੋਲ · Lyrics", ".lrc, karaoke · lyrics", "🎸 ਗੀਤ ਸੰਦ", 1),
        ("🎧", "ਗੀਤ ਨਾਲ ਰਿਆਜ਼ · Practice", "ਹੌਲੀ, ਆਪਣਾ ਸੁਰ, loop · practice", "🎸 ਗੀਤ ਸੰਦ", 3),
        ("🪘", "ਲਹਿਰਾ · Lehra", "ਰਾਗ ਤੇ ਤਾਲ, ਮਾਤਰਾ/ਮਿੰਟ · lehra", "🪘 ਲਹਿਰਾ", None),
    ]),
    ("🏛 ਵਿਰਾਸਤ ਤੇ ਆਵਾਜ਼ · Heritage & Voice", "#00ff88", [
        ("📖", "ਆਵਾਜ਼ ਸਟੂਡੀਓ · Voice Studio", "ਕਿਤਾਬ ਪੈਰਾ-ਪੈਰਾ, MP3 · M4B", "📖 ਆਵਾਜ਼ ਸਟੂਡੀਓ", None),
        ("🎚", "ਮੁਰੰਮਤ · Restore", "ਤਵਾ, ਟੇਪ, ਸ਼ੋਰ · restore", "🎚 Restore", None),
        ("🏛", "ਵਿਰਾਸਤ · Sound Ark", "22 ਵਾਰਾਂ, ਪੱਕੀ ਸੰਭਾਲ", "🏛 Virasat", None),
        ("📤", "ਹਰ ਮੰਚ ਲਈ · Share", "YouTube, Reels, WhatsApp · share", "🎞 Media Lab", "ਮੰਚ"),
    ]),
    ("🗣 ਬੋਲੀ ਤੇ ਲਿਖਤ · Speech & text", "#7fd6ff", [
        ("✂️", "ਲਿਖਤ ਨਾਲ ਕੱਟੋ · Text Cut", "ਕਥਾ / ਗੱਲਬਾਤ · edit by text", "🎸 ਗੀਤ ਸੰਦ", 2),
        ("📖", "ਕਿਤਾਬ → ਆਡੀਓਬੁੱਕ · Audiobook", "ਪੰਜਾਬੀ ਆਵਾਜ਼ · audiobook", "🏛 Virasat", "Audiobook"),
        ("📓", "ਨੋਟਬੁੱਕ · Notebook", "ਸਰੋਤ, ਸਵਾਲ, ਕੁਇਜ਼ · notebook", "📓 Notebook", None),
    ]),
    ("🎼 ਬਣਾਓ ਤੇ ਸਿੱਖੋ · Create & learn", "#ff6b9d", [
        ("🎼", "ਸਰਗਮ Piano Roll", "ਰਾਗ ਦੀ ਧੁਨ ਬਣਾਓ", "🎼 Piano Roll", None),
        ("🪕", "ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ · Raag Library", "31 ਰਾਗ ਤੇ ਕੀਰਤਨ", "🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ", None),
        ("🧠", "Music Brain", "ਰਾਗ, ਤਾਲ, ਸਲਾਹ", "🧠 Brain", None),
        ("⬇", "link ਤੋਂ ਲਿਆਓ · Download", "YouTube ਆਦਿ · download", "🎞 Media Lab", "Link"),
        ("🎬", "ਕਹਾਣੀ → ਫਿਲਮ · Cinema", "story → film", "🎬 Cinema", None),
        ("⚡", "3D ਆਵਾਜ਼ · Advanced", "Spatial Audio (headphones / 5.1) · Text→Music, Voice Clone", "⚡ Advanced", None),
    ]),
]

AUDIO = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".opus"}
VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


def _ago(ts):
    d = max(0, time.time() - ts)
    if d < 3600:
        return f"{int(d // 60)} ਮਿੰਟ ਪਹਿਲਾਂ"
    if d < 86400:
        return f"{int(d // 3600)} ਘੰਟੇ ਪਹਿਲਾਂ"
    if d < 86400 * 30:
        return f"{int(d // 86400)} ਦਿਨ ਪਹਿਲਾਂ"
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def recent_items(limit=10, root=None):
    """Newest work from every tool: [{kind, title, when, ts, play, open, tab, sub}] (files only, fast)."""
    root = Path(root or ROOT)
    out = []

    def add(ts, kind, title, play=None, opn=None, tab=None, sub=None):
        out.append({"ts": ts, "when": _ago(ts), "kind": kind, "title": title, "play": play, "open": opn,
                    "tab": tab, "sub": sub})

    for d in _dirs(root / "voice_rescue"):
        try:
            it = json.loads((d / "info.json").read_text(encoding="utf-8"))
            fin = (it.get("files") or {}).get(it.get("final") or "")
            add(d.stat().st_mtime, "🎙 ਆਵਾਜ਼ ਬਚਾਓ", it.get("title") or d.name, fin if fin and os.path.exists(fin) else None,
                str(d), "🎙 ਆਵਾਜ਼ ਬਚਾਓ")
        except Exception:
            continue
    for d in _dirs(root / "stems_library"):
        try:
            it = json.loads((d / "info.json").read_text(encoding="utf-8"))
            files = it.get("files") or {}
            pl = files.get("vocals") or next((v for v in files.values() if str(v).endswith((".wav", ".mp3"))), None)
            pl = str(d / pl) if pl and not os.path.isabs(str(pl)) else pl
            add(d.stat().st_mtime, "📥 Stems", it.get("title") or d.name, pl if pl and os.path.exists(pl) else None,
                str(d), "📥 Stems")
        except Exception:
            continue
    lib = root / "media_library"
    if lib.exists():
        for kd in lib.iterdir():
            if not kd.is_dir() or kd.name.startswith((".", "_")):
                continue
            tab, sub, kind = ("🎸 ਗੀਤ ਸੰਦ", None, "🎸 ਗੀਤ ਸੰਦ") if kd.name == "song_tools" else ("🎞 Media Lab", None, "🎞 Media Lab")
            for f in kd.iterdir():
                if f.is_file() and not f.name.startswith("."):
                    ext = f.suffix.lower()
                    add(f.stat().st_mtime, kind, f.name, str(f) if ext in AUDIO | VIDEO else None, str(f), tab, sub)
    for d in _dirs(root / "notebooks"):
        if (d / "notebook.json").exists():
            try:
                m = json.loads((d / "notebook.json").read_text(encoding="utf-8"))
                ov = sorted((d / "outputs").glob("*.mp3"), key=lambda p: p.stat().st_mtime) if (d / "outputs").exists() else []
                add(max(d.stat().st_mtime, (d / "notebook.json").stat().st_mtime), "📓 ਨੋਟਬੁੱਕ",
                    f"{m.get('name', d.name)} · {len(m.get('sources', []))} ਸਰੋਤ", str(ov[-1]) if ov else None, str(d),
                    "📓 Notebook")
            except Exception:
                continue
    for d in _dirs(root / "audiobooks"):
        if d.name.startswith("_"):
            continue
        aud = sorted([p for p in d.rglob("*") if p.suffix.lower() in {".mp3", ".m4b", ".m4a", ".wav"}],
                     key=lambda p: p.stat().st_mtime)
        if aud:
            add(aud[-1].stat().st_mtime, "📖 ਆਡੀਓਬੁੱਕ", d.name, str(aud[-1]), str(d), "🏛 Virasat", "Audiobook")
    po = root / "pro_outputs"
    if po.is_dir():
        for f in po.iterdir():
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in AUDIO | VIDEO:
                add(f.stat().st_mtime, "🎬 Studio Output", f.name, str(f), str(f), "🎞 Media Lab", "ਲਾਇਬ੍ਰੇਰੀ")
    out.sort(key=lambda r: -r["ts"])
    return out[:limit]


def _dirs(p):
    try:
        return [d for d in Path(p).iterdir() if d.is_dir() and not d.name.startswith((".", "_"))]
    except Exception:
        return []


def readiness():
    """What is ready on this computer → [(key, ok, label, fix)]. Slow parts (subprocess checks) — run in a thread."""
    out = [("ffmpeg", bool(shutil.which("ffmpeg")), "ffmpeg", "./setup.sh (brew install ffmpeg)")]
    try:
        import voice_rescue as vr
        ok, _ = vr.ai_status()
        out.append(("sep", bool(ok), "ਸਭ ਤੋਂ ਸਾਫ਼ ਵੰਡ (BS-Roformer)", "🎙 ਆਵਾਜ਼ ਬਚਾਓ → 📦 Install best AI"))
    except Exception:
        out.append(("sep", False, "ਸਭ ਤੋਂ ਸਾਫ਼ ਵੰਡ (BS-Roformer)", "🎙 ਆਵਾਜ਼ ਬਚਾਓ → 📦 Install best AI"))
    try:
        import media_lab as ml
        stt = [e for e, _ in ml.stt_engines()]
        out.append(("stt", bool(stt), "ਆਵਾਜ਼→ਲਿਖਤ" + (f" ({', '.join(stt)})" if stt else ""),
                    ".venv/bin/python -m pip install faster-whisper"))
    except Exception:
        out.append(("stt", False, "ਆਵਾਜ਼→ਲਿਖਤ", ".venv/bin/python -m pip install faster-whisper"))
    try:
        import model_hub as mh
        name = mh.available(local_only=True) or mh.available()
        # No model = not ready (Notebook answers, summaries and AI chat need one); the tools without AI still work,
        # and the box below says so. Never show it green when nothing answers (2026-11-27).
        out.append(("brain", bool(name), "AI ਦਿਮਾਗ" + (f" ({name})" if name else ""), "⚙️ Models → ਆਪਣਾ model ਜੋੜੋ (Ollama…)"))
    except Exception:
        out.append(("brain", False, "AI ਦਿਮਾਗ", "⚙️ Models → ਆਪਣਾ model ਜੋੜੋ (Ollama…)"))
    return out


class _Bridge(QObject):
    ready = Signal(object)


class Card(QPushButton):
    """A prominent MVP task tile: big icon, clear title, one line under it."""

    def __init__(self, icon, title, sub, color, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(108)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip(f"{title} — {sub}")
        self.setStyleSheet(
            "QPushButton{background:#12152a;border:1px solid #262b45;border-radius:12px;text-align:left;padding:12px 14px;"
            "min-height:92px;}"
            f"QPushButton:hover{{border:1.5px solid {color};background:#181d3a;}}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(12)
        ic = QLabel(icon)
        ic.setStyleSheet("font-size:30px;background:transparent;border:none;")
        ic.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(ic)
        tx = QLabel(f"<div style='font-size:15px;font-weight:bold;color:#e8e8f4'>{html.escape(title)}</div>"
                    f"<div style='font-size:12px;color:#9aa1c2;margin-top:3px'>{html.escape(sub)}</div>")
        tx.setStyleSheet("background:transparent;border:none;")
        tx.setAttribute(Qt.WA_TransparentForMouseEvents)
        tx.setWordWrap(True)
        lay.addWidget(tx, 1)


class HomePanel(QWidget):
    ready_changed = Signal(object)

    def __init__(self, get_tabs=None, get_router=None, parent=None):
        super().__init__(parent)
        self.get_tabs = get_tabs or (lambda: None)
        self.get_router = get_router or (lambda: None)
        self.player = Player(self)
        self.items = []
        self.cards = {}
        self._bridge = _Bridge()
        self._bridge.ready.connect(self._show_ready)
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 8)
        root.setSpacing(12)

        top = QHBoxLayout()
        hello = QLabel("<span style='font-size:20px;font-weight:bold;color:#F4A848'>ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ 🙏</span>"
                       "<span style='font-size:15px;color:#c8cbe0'>&nbsp;&nbsp;ਅੱਜ ਕੀ ਕਰੀਏ? · What shall we do today?</span>")
        top.addWidget(hello)
        top.addStretch()
        self.tour_b = btn("🧭 ਸੈਰ · Tour", None, tip="ਇੱਕ ਮਿੰਟ ਦੀ ਸੈਰ — ਮੁੱਖ ਪੰਨਾ ਕਿਵੇਂ ਵਰਤਣਾ ਹੈ",
                          slot=lambda: self.start_tour(force=True))
        top.addWidget(self.tour_b)
        try:                                     # 🌐 ਪੰਜਾਬੀ / English
            import i18n
            self.lang_box = i18n.language_box(self)
            top.addWidget(self.lang_box)
        except Exception:
            self.lang_box = None
        self.ready_l = QLabel("⏳ ਜਾਂਚ ਰਿਹਾ ਹਾਂ ਕੀ ਤਿਆਰ ਹੈ…")
        self.ready_l.setStyleSheet("color:#9aa1c2;font-size:11px;")
        self.ready_l.setTextFormat(Qt.RichText)
        top.addWidget(self.ready_l)
        root.addLayout(top)

        self.drop = DropZone("⬆ ਕੋਈ ਵੀ ਗੀਤ, ਪੁਰਾਣੀ recording, ਵੀਡੀਓ, PDF, ਬੋਲ — ਇੱਥੇ ਛੱਡੋ ਜਾਂ ⌘V\n"
                             "Drop any song, old recording, video, PDF or lyrics — the Studio shows what it can do with it",
                             kind="any", multi=True)
        self.drop.router_skip = True                      # drop_router: ਇਹ ਡੱਬਾ ਆਪ ਰਾਹ ਨਹੀਂ, ਰਾਹ ਪੁੱਛਦਾ ਹੈ
        self.drop.setMinimumHeight(96)
        self.drop.setMaximumHeight(118)
        self.drop.files.connect(self._dropped)
        root.addWidget(self.drop)

        body = QHBoxLayout()
        body.setSpacing(12)
        left = QWidget()
        grid = QGridLayout(left)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        r = 0
        max_cols = max((len(cards) for *_, cards in GROUPS), default=3)
        for gname, color, cards in GROUPS:
            g = QLabel(f"<span style='color:{color};font-weight:bold;font-size:13px'>{html.escape(gname)}</span>")
            grid.addWidget(g, r, 0, 1, max_cols)
            r += 1
            for c, (icon, title, sub, tab, subtab) in enumerate(cards):
                card = Card(icon, title, sub, color)
                card.clicked.connect(lambda _=False, t=tab, s=subtab: self.go(t, s))
                self.cards[title] = card
                grid.addWidget(card, r, c)
            r += 1
        for c in range(max_cols):
            grid.setColumnStretch(c, 1)
        self.ready_box = QLabel("")
        self.ready_box.setWordWrap(True)
        self.ready_box.setTextFormat(Qt.RichText)
        self.ready_box.setStyleSheet("background:#0d1022;border:1px solid #22263a;border-radius:10px;padding:10px;"
                                     "color:#c8cbe0;")
        grid.addWidget(self.ready_box, r, 0, 1, max_cols)
        r += 1
        grid.setRowStretch(r, 1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setWidget(left)
        body.addWidget(sc, 3)
        self.grid_area = sc

        right = QFrame()
        right.setObjectName("recentCard")
        right.setStyleSheet("QFrame#recentCard{background:#0d1022;border:1px solid #22263a;border-radius:10px;}")
        R = QVBoxLayout(right)
        R.setContentsMargins(8, 8, 8, 8)
        hr = QHBoxLayout()
        hr.addWidget(QLabel("<b style='color:#e8e8f4'>🕘 ਹਾਲੀਆ ਕੰਮ · Recent</b>"))
        hr.addStretch()
        rb = btn("🔄", None, tip="ਦੁਬਾਰਾ ਵੇਖੋ · refresh", slot=self.refresh)
        rb.setFixedWidth(34)
        hr.addWidget(rb)
        R.addLayout(hr)
        self.recent = QListWidget()
        self.recent.setSelectionMode(QListWidget.ExtendedSelection)
        self.recent.setToolTip("⌘-click / Shift-click ਨਾਲ ਕਈ ਫਾਈਲਾਂ ਚੁਣੋ, ਫਿਰ 🗑 ਮਿਟਾਓ ਦਬਾਓ")
        self.recent.setStyleSheet("QListWidget{background:transparent;border:none;color:#d8dcf0;}"
                                  "QListWidget::item{padding:6px;border-bottom:1px solid #1c2038;}"
                                  "QListWidget::item:selected{background:#2a3560;color:#ffffff;}")
        self.recent.itemDoubleClicked.connect(lambda it: self._open(self.recent.row(it)))
        R.addWidget(self.recent, 1)
        ar = QHBoxLayout()
        self.play_b = btn("▶ ਸੁਣੋ", "#00aaff", tip="ਚੁਣਿਆ ਕੰਮ ਇੱਥੇ ਹੀ ਸੁਣੋ", slot=self._play)
        ar.addWidget(self.play_b)
        ar.addWidget(btn("→ ਖੋਲ੍ਹੋ", None, tip="ਉਸ ਸੰਦ ਵਿੱਚ ਖੋਲ੍ਹੋ ਜਿੱਥੇ ਇਹ ਬਣਿਆ", slot=lambda: self._open(self.recent.currentRow())))
        ar.addWidget(btn("📂", None, tip="Finder ਵਿੱਚ", slot=self._reveal))
        R.addLayout(ar)
        ar2 = QHBoxLayout()
        ar2.addWidget(btn("☑ ਸਭ ਚੁਣੋ", None, tip="ਸਾਰੀਆਂ ਫਾਈਲਾਂ ਚੁਣੋ / ਹਟਾਓ · Select / Clear all",
                          slot=lambda: toggle_select_all(self.recent)))
        ar2.addWidget(btn("🗑 ਮਿਟਾਓ", "#c83748", fg="#fff",
                          tip="ਚੁਣੀਆਂ ਫਾਈਲਾਂ/ਫੋਲਡਰ Trash ਵਿੱਚ ਭੇਜੋ · Move selected to Trash",
                          slot=self._delete_selected))
        R.addLayout(ar2)
        self.empty_l = QLabel("ਹਾਲੇ ਕੁਝ ਨਹੀਂ ਬਣਿਆ — ਉੱਪਰ ਕੋਈ ਫਾਈਲ ਛੱਡ ਕੇ ਸ਼ੁਰੂ ਕਰੋ\nNothing yet — drop a file above to start")
        self.empty_l.setStyleSheet("color:#6b7090;border:none;")
        self.empty_l.setWordWrap(True)
        R.addWidget(self.empty_l)
        right.setMinimumWidth(280)
        right.setMaximumWidth(360)
        body.addWidget(right, 1)
        self.recent_box = right
        root.addLayout(body, 1)

        self.status = QLabel("")
        self.status.setStyleSheet("color:#9aa1c2;font-size:11px;")
        root.addWidget(self.status)
        self.refresh()
        self.check_ready()

    # ── ਰਾਹ ──
    def go(self, title, sub=None):
        """Open a tab by its title, then a sub-tab by index or by part of its text."""
        tabs = self.get_tabs()
        if tabs is None:
            return False
        i = next((k for k in range(tabs.count()) if tabs.tabText(k) == title), -1)
        if i < 0:
            self.status.setText(f"⚠️ '{title}' ਟੈਬ ਨਹੀਂ ਮਿਲੀ")
            return False
        tabs.setCurrentIndex(i)
        if sub is not None:
            page = tabs.widget(i)
            tw = getattr(page, "tabs", None)
            if not isinstance(tw, QTabWidget):
                tw = next(iter(page.findChildren(QTabWidget)), None)
            if tw is not None:
                if isinstance(sub, int):
                    if 0 <= sub < tw.count():
                        tw.setCurrentIndex(sub)
                else:
                    k = next((k for k in range(tw.count()) if sub.lower() in tw.tabText(k).lower()), -1)
                    if k >= 0:
                        tw.setCurrentIndex(k)
        return True

    def _dropped(self, paths):
        r = self.get_router()
        if r is None:
            self.status.setText("⚠️ ਖਿੱਚੋ-ਛੱਡੋ ਤਿਆਰ ਨਹੀਂ")
            return
        self.status.setText(r.handle(paths, page=self) or "")

    def drop_actions(self, paths, url, text):
        """Everything every other tab can do with this — MVP tools first, then all others."""
        r = self.get_router()
        if r is None:
            return []
        mvp_tabs = {"🎙 ਆਵਾਜ਼ ਬਚਾਓ", "🎞 Media Lab", "🎚 ਅਰੇਂਜ"}
        mvp_acts, other_acts = [], []
        for title, page in r.pages():
            if page is self:
                continue
            try:
                import drop_router as dr
                target = mvp_acts if title in mvp_tabs else other_acts
                for a in dr.panel_actions(page, title, paths, url, text):
                    a.label = f"{title} → {a.label}"
                    a.visible = True
                    target.append(a)
            except Exception as e:
                print(f"[home] {title}: {e}")
        return mvp_acts + other_acts

    def showEvent(self, e):
        super().showEvent(e)
        if getattr(self, "_shown_once", False):
            self.refresh()                       # ਵਾਪਸ ਆਉਣ ਤੇ ਨਵਾਂ ਬਣਿਆ ਕੰਮ ਵੀ ਦਿਸੇ
        else:
            QTimer.singleShot(700, self.start_tour)      # ਪਹਿਲੀ ਵਾਰ: ਸੈਰ (ਇੱਕ ਵਾਰ ਹੀ)
        self._shown_once = True

    # ── 🧭 ਸੈਰ ──
    def tour_steps(self):
        from tour import Step
        win = self.window()
        cats = lambda: [b for b in win.findChildren(QPushButton, "catBtn") if b.isVisible()]
        rescue = self.cards.get("ਆਵਾਜ਼ ਬਚਾਓ")
        steps = [
            Step(None, "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ 🙏 ਜੀ ਆਇਆਂ ਨੂੰ",
                 "ਇੱਕ ਮਿੰਟ ਦੀ ਸੈਰ — ਕਦੇ ਵੀ <b>Esc</b> ਨਾਲ ਬੰਦ ਕਰੋ, <b>🧭 ਸੈਰ</b> ਬਟਨ ਨਾਲ ਦੁਬਾਰਾ ਵੇਖੋ."
                 "<br><span style='color:#8a8fb0'>A quick tour of the Home screen. Esc closes it; "
                 "the 🧭 Tour button replays it.</span>"),
            Step(self.drop, "⬆ ਕੁਝ ਵੀ ਇੱਥੇ ਛੱਡੋ",
                 "ਗੀਤ, ਤਵੇ/ਟੇਪ ਵਾਲੀ ਪੁਰਾਣੀ recording, ਵੀਡੀਓ, PDF ਜਾਂ ਬੋਲ — Studio ਦੱਸਦਾ ਹੈ ਕਿ ਇਸ ਨਾਲ "
                 "ਕੀ-ਕੀ ਹੋ ਸਕਦਾ ਹੈ. ⌘V ਨਾਲ link ਜਾਂ ਲਿਖਤ ਵੀ.<br><span style='color:#8a8fb0'>Drop anything; "
                 "the Studio lists what every tool can do with it.</span>"),
            Step(self.grid_area, "✨ 3 ਮੁੱਖ ਸੰਦ",
                 "ਸਭ ਤੋਂ ਜ਼ਰੂਰੀ 3 ਸੰਦ ਸਾਹਮਣੇ ਹਨ: <b>🎙 ਆਵਾਜ਼ ਬਚਾਓ</b>, <b>📝 ਆਵਾਜ਼ → ਲਿਖਤ</b>, ਅਤੇ "
                 "<b>🎚 ਅਰੇਂਜ · ਵੀਡੀਓ</b>. ਇੱਕ ਕਲਿੱਕ ਸਿੱਧਾ ਸਹੀ ਸੰਦ ਖੋਲ੍ਹਦਾ ਹੈ."),
            Step(rescue, "🎙 ਪੁਰਾਣੀ ਆਵਾਜ਼ ਲਈ",
                 "ਪਹਿਲਾਂ <b>🔍 ਜਾਂਚ ਕਰੋ</b> — Studio ਸੁਣ ਕੇ ਦੱਸਦਾ ਹੈ ਕਿ ਹੰਮ, ਤਵੇ ਦੇ ਕਲਿੱਕ, ਸ਼ੋਰ ਜਾਂ clipping ਹੈ, "
                 "ਅਤੇ ਸੁਝਾਅ ਆਪ ਲਾ ਦਿੰਦਾ ਹੈ. ਫਿਰ <b>⏱ 30 s ਨਮੂਨਾ</b> — ਪੂਰੇ ਗੀਤ ਤੋਂ ਪਹਿਲਾਂ ਸੁਣੋ."),
        ]
        if self.recent_box.isVisible():
            steps.append(Step(self.recent_box, "🕘 ਹਾਲੀਆ ਕੰਮ",
                              "ਹਰ ਸੰਦ ਵਿੱਚ ਬਣਿਆ ਕੰਮ ਇੱਥੇ ਆਉਂਦਾ ਹੈ — <b>▶</b> ਇੱਥੇ ਹੀ ਸੁਣੋ, <b>→</b> ਉਸੇ ਸੰਦ ਵਿੱਚ ਖੋਲ੍ਹੋ, "
                              "<b>📂</b> Finder ਵਿੱਚ."))
        steps.extend([
            Step(lambda: [self.ready_l, self.ready_box], "✅ ਇਸ ਕੰਪਿਊਟਰ ਤੇ ਕੀ ਤਿਆਰ ਹੈ",
                 "ffmpeg, ਸਭ ਤੋਂ ਸਾਫ਼ ਵੰਡ ਵਾਲਾ AI, ਆਵਾਜ਼→ਲਿਖਤ ਅਤੇ Offline ਇੰਜਣ — ਸਭ ਇੱਥੇ ਦਿਸਦੇ ਹਨ."),
            Step(cats, "🗂 ਖੱਬਾ Sidebar",
                 "ਖੱਬੇ ਪਾਸੇ ਮੁੱਖ ਸੰਦ ਅਤੇ <b>ਹੋਰ ਸੰਦ</b> ਹਨ. <b>🏠</b> ਨਾਲ ਹਮੇਸ਼ਾ ਇੱਥੇ ਵਾਪਸ. "
                 "ਬੱਸ — ਸ਼ੁਰੂ ਕਰੋ! 🙏"),
        ])
        return steps

    def start_tour(self, force=False):
        try:
            import tour
            self._tour = tour.maybe_start(self.window(), "home", self.tour_steps(), force=force)
        except Exception as e:
            print(f"[home] tour: {e}")
            self._tour = None
        return self._tour

    # ── ਹਾਲੀਆ ──
    def refresh(self):
        try:
            self.items = recent_items(24)
        except Exception as e:
            self.items = []
            self.status.setText(f"⚠️ {e}")
        self.recent.clear()
        for it in self.items:
            QListWidgetItem(f"{it['kind']}  ·  {it['when']}\n{it['title'][:60]}" + ("   ▶" if it.get("play") else ""),
                            self.recent)
        has_items = bool(self.items)
        self.empty_l.setVisible(not has_items)
        self.recent_box.setVisible(has_items)        # ਸਿਰਫ਼ ਉਦੋਂ ਦਿਖਾਓ ਜਦੋਂ ਕੋਈ ਫਾਈਲ ਪ੍ਰੋਸੈੱਸ ਹੋਵੇ
        if has_items:
            self.recent.setCurrentRow(0)

    def _play(self):
        i = self.recent.currentRow()
        if 0 <= i < len(self.items) and self.items[i].get("play"):
            self.player.play(self.items[i]["play"])
            self.status.setText(f"▶ {os.path.basename(self.items[i]['play'])}")
        else:
            self.status.setText("ਇਸ ਕੰਮ ਵਿੱਚ ਸੁਣਨ ਵਾਲੀ ਫਾਈਲ ਨਹੀਂ — '→ ਖੋਲ੍ਹੋ' ਦਬਾਓ")

    def _open(self, i):
        if 0 <= i < len(self.items):
            it = self.items[i]
            if it.get("tab"):
                self.go(it["tab"], it.get("sub"))
            elif it.get("open"):
                open_path(it["open"])

    def _reveal(self):
        i = self.recent.currentRow()
        if 0 <= i < len(self.items) and self.items[i].get("open"):
            reveal(self.items[i]["open"])

    def _delete_selected(self):
        rows = sorted({self.recent.row(it) for it in self.recent.selectedItems()})
        paths = [self.items[r].get("open") for r in rows if 0 <= r < len(self.items) and self.items[r].get("open")]
        if not paths:
            self.status.setText("ਪਹਿਲਾਂ ਸੂਚੀ ਵਿੱਚੋਂ ਫਾਈਲ ਚੁਣੋ")
            return
        self.player.stop()
        deleted = trash_paths(self, paths)
        if deleted:
            self.status.setText(f"🗑 {len(deleted)} ਫਾਈਲ/ਫੋਲਡਰ Trash ਵਿੱਚ ਭੇਜ ਦਿੱਤੇ")
            self.refresh()

    # ── ਕੀ ਤਿਆਰ ਹੈ ──
    def check_ready(self):
        def work():
            try:
                res = readiness()
            except Exception as e:
                res = [("err", False, str(e)[:80], "")]
            self._bridge.ready.emit(res)
        threading.Thread(target=work, daemon=True).start()

    def _show_ready(self, res):
        self.ready = res
        parts = []
        for key, ok, label, fix in res:
            col = "#00e676" if ok else "#F4A848"
            parts.append(f"<span style='color:{col}' title='{html.escape(fix)}'>{'✅' if ok else '⚠️'} {html.escape(label)}</span>")
        self.ready_l.setText(" &nbsp; ".join(parts))
        miss = [f"{label}: {fix}" for _, ok, label, fix in res if not ok]
        self.ready_l.setToolTip("ਸਭ ਤਿਆਰ ✅" if not miss else "ਜੋ ਬਾਕੀ ਹੈ:\n" + "\n".join(miss))
        rows = "".join(
            f"<div>{'✅' if ok else '⚠️'} <b>{html.escape(label)}</b>"
            + ("" if ok else f" <span style='color:#8a8fb0'>— ਲਾਓ: {html.escape(fix)}</span>") + "</div>"
            for _, ok, label, fix in res)
        self.ready_box.setText("<b style='color:#e8e8f4'>🧰 ਇਸ ਕੰਪਿਊਟਰ ਤੇ ਕੀ ਤਿਆਰ ਹੈ · Ready on this computer</b>" + rows
                               + ("<div style='color:#00e676;margin-top:4px'>ਸਭ ਕੁਝ ਤਿਆਰ ਹੈ 🙏 · All active engines ready</div>" if not miss else
                                  "<div style='color:#8a8fb0;margin-top:4px'>ਬਾਕੀ ਸਭ ਕੁਝ ਇਹਨਾਂ ਤੋਂ ਬਿਨਾਂ ਵੀ ਚੱਲਦਾ ਹੈ "
                                  "(ਸਾਦੇ ਰਾਹ ਨਾਲ). · Everything else works without them.</div>"))
        self.ready_changed.emit(res)

    def shutdown(self):
        try:
            self.player.stop()
        except Exception:
            pass
