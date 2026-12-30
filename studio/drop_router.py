# -*- coding: utf-8 -*-
"""
ਖਿੱਚੋ-ਛੱਡੋ, ⌘V paste ਅਤੇ ਫਾਈਲ ਬਾਹਰ ਖਿੱਚਣਾ — ਪੂਰੇ Studio ਵਿੱਚ ਇੱਕੋ ਢੰਗ (2026-10-27).

ਕੰਮ ਕਰਨ ਵਾਲੇ ਲਈ:
  • ਕਿਸੇ ਵੀ ਟੈਬ ਉੱਤੇ ਫਾਈਲ, ਫੋਲਡਰ ਜਾਂ link ਖਿੱਚ ਕੇ ਛੱਡੋ — ਜਾਂ Finder ਵਿੱਚ ⌘C ਕਰਕੇ ਇੱਥੇ ⌘V.
  • ਉਸ ਟੈਬ ਦਾ ਇੱਕੋ ਰਾਹ ਹੋਵੇ ਤਾਂ ਸਿੱਧਾ ਚੱਲਦਾ; ਕਈ ਹੋਣ ਤਾਂ ਛੋਟਾ menu ਪੁੱਛਦਾ ਹੈ.
  • ਕਿਸੇ ਖ਼ਾਸ ਬਟਨ ਉੱਤੇ ਛੱਡੋ ਤਾਂ ਉਹੀ ਬਟਨ ਚੱਲਦਾ.
  • ਇਸ ਟੈਬ ਵਿੱਚ ਉਸ ਫਾਈਲ ਦਾ ਕੋਈ ਰਾਹ ਨਾ ਹੋਵੇ ਤਾਂ ਬਾਕੀ ਟੈਬਾਂ ਦੇ ਰਾਹ ਵਿਖਾਉਂਦਾ ਹੈ.
  • ਤਿਆਰ ਫਾਈਲਾਂ (stems, ਸਾਫ਼ ਆਵਾਜ਼, ਵੀਡੀਓ …) ਬਟਨ ਤੋਂ ਬਾਹਰ ਖਿੱਚ ਕੇ Finder / WhatsApp /
    YouTube ਦੇ upload ਸਫ਼ੇ ਉੱਤੇ ਛੱਡੀਆਂ ਜਾ ਸਕਦੀਆਂ ਹਨ.

ਕਿਵੇਂ ਬਣਿਆ (ਪੁਰਾਣੇ panels ਬਦਲੇ ਬਿਨਾਂ):
  ਹਰ ਟੈਬ ਦੇ "ਫਾਈਲ ਚੁਣੋ" ਬਟਨ TARGETS ਵਿੱਚ ਉਹਨਾਂ ਦੇ ਲਿਖੇ ਨਾਂ ਨਾਲ ਦਰਜ ਹਨ. ਛੱਡਣ ਤੇ ਉਹ ਬਟਨ
  ਦਬਾਇਆ ਜਾਂਦਾ ਹੈ, ਪਰ ਉਸ ਪਲ QFileDialog ਦੀ ਥਾਂ ਛੱਡੀ ਹੋਈ ਫਾਈਲ ਮੋੜ ਦਿੱਤੀ ਜਾਂਦੀ ਹੈ (inject).
  ਇਸ ਲਈ ਹਰ panel ਦਾ ਆਪਣਾ ਪੁਰਾਣਾ ਕੋਡ ਉਵੇਂ ਹੀ ਚੱਲਦਾ ਹੈ. ਨਵੇਂ panels ਆਪਣੇ ਰਾਹ
  drop_actions(paths, url, text) ਰਾਹੀਂ ਵੀ ਦੇ ਸਕਦੇ ਹਨ, ਅਤੇ ਹਰ DropZone ਆਪੇ ਗਿਣੀ ਜਾਂਦੀ ਹੈ.
"""
from __future__ import annotations

import os
import re
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Callable, Optional

from PySide6.QtCore import QEvent, QMimeData, QObject, QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QCursor, QDrag, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QApplication, QFileDialog, QLabel, QMenu,
                               QStackedWidget, QTabWidget, QWidget)
from PySide6.QtGui import QShortcut

# ─────────────────────────────────────────────────────────────────────────────
#  ਫਾਈਲ ਕਿਸਮਾਂ
# ─────────────────────────────────────────────────────────────────────────────
AUDIO = {"wav", "mp3", "m4a", "flac", "ogg", "aiff", "aif", "opus", "aac"}
VIDEO = {"mp4", "mov", "mkv", "webm", "avi", "m4v"}
MEDIA = AUDIO | VIDEO
IMAGE = {"png", "jpg", "jpeg", "webp"}
TEXT = {"txt", "md"}
PDF = {"pdf"}
SRT = {"srt"}
MIDI = {"mid", "midi"}
DOCS = {"docx", "epub", "csv", "html", "htm"}
DIR = "<dir>"                                   # ਫੋਲਡਰ ਲਈ ਖ਼ਾਸ ਨਿਸ਼ਾਨ

KIND_NAMES = [(AUDIO, "ਆਵਾਜ਼"), (VIDEO, "ਵੀਡੀਓ"), (IMAGE, "ਤਸਵੀਰ"), (PDF, "PDF"), (TEXT, "ਲਿਖਤ"),
              (SRT, "subtitles"), (MIDI, "MIDI"), (DOCS, "ਦਸਤਾਵੇਜ਼")]


def ext(path: str) -> str:
    if os.path.isdir(path):
        return DIR
    return os.path.splitext(str(path))[1].lower().lstrip(".")


def kind_name(path: str) -> str:
    e = ext(path)
    if e == DIR:
        return "ਫੋਲਡਰ"
    for s, n in KIND_NAMES:
        if e in s:
            return n
    return e or "ਫਾਈਲ"


def filter_exts(flt: str) -> Optional[set]:
    """'Audio (*.wav *.mp3);;All (*)' → {'wav','mp3'} (ਸਿਰਫ਼ ਪਹਿਲਾ ਹਿੱਸਾ). None = ਸਭ ਚੱਲਦੀਆਂ."""
    first = (flt or "").split(";;")[0]
    pats = re.findall(r"\*(?:\.([\w]+))?", first)
    if not pats or any(p == "" for p in pats):
        return None
    return {p.lower() for p in pats}


# ─────────────────────────────────────────────────────────────────────────────
#  file-dialog ਦੀ ਥਾਂ ਫਾਈਲ ਮੋੜਨਾ (inject)
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class Injection:
    paths: list
    probe: bool = False                         # ਟੈਸਟ: ਸਿਰਫ਼ ਵੇਖੋ ਕਿ dialog ਖੁੱਲ੍ਹਿਆ, ਫਾਈਲ ਨਾ ਦਿਓ
    used: bool = False
    given: list = field(default_factory=list)
    calls: list = field(default_factory=list)   # (ਕਿਸਮ, filter)
    miss: bool = False                          # dialog ਖੁੱਲ੍ਹਿਆ ਪਰ ਫਾਈਲ ਉਸਦੇ filter ਵਿੱਚ ਨਹੀਂ


_STACK: list = []
_ORIG = {}


def _arg(a, k, i, name, default=""):
    if name in k:
        return k[name]
    return a[i] if len(a) > i else default


def _take():
    if _STACK and not _STACK[-1].used:
        inj = _STACK[-1]
        inj.used = True
        return inj
    return None


def _install_dialog_patch():
    if _ORIG:
        return
    _ORIG["open"] = QFileDialog.getOpenFileName
    _ORIG["opens"] = QFileDialog.getOpenFileNames
    _ORIG["dir"] = QFileDialog.getExistingDirectory

    def files_for(inj, flt):
        allow = filter_exts(flt)
        return [p for p in inj.paths if os.path.isfile(p) and (allow is None or ext(p) in allow)]

    def get_open(*a, **k):
        inj = _take()
        if inj is None:
            return _ORIG["open"](*a, **k)
        flt = _arg(a, k, 3, "filter")
        inj.calls.append(("file", flt))
        ok = files_for(inj, flt)
        inj.miss = not ok
        if inj.probe or not ok:
            return ("", "")
        inj.given = ok[:1]
        return (ok[0], "")

    def get_opens(*a, **k):
        inj = _take()
        if inj is None:
            return _ORIG["opens"](*a, **k)
        flt = _arg(a, k, 3, "filter")
        inj.calls.append(("files", flt))
        ok = files_for(inj, flt)
        inj.miss = not ok
        if inj.probe or not ok:
            return ([], "")
        inj.given = ok
        return (ok, "")

    def get_dir(*a, **k):
        inj = _take()
        if inj is None:
            return _ORIG["dir"](*a, **k)
        inj.calls.append(("dir", ""))
        ok = [p for p in inj.paths if os.path.isdir(p)]
        inj.miss = not ok
        if inj.probe or not ok:
            return ""
        inj.given = ok[:1]
        return ok[0]

    QFileDialog.getOpenFileName = staticmethod(get_open)
    QFileDialog.getOpenFileNames = staticmethod(get_opens)
    QFileDialog.getExistingDirectory = staticmethod(get_dir)


@contextmanager
def inject(paths, probe=False):
    """ਇਸ ਦੇ ਅੰਦਰ ਅਗਲਾ 'ਫਾਈਲ ਖੋਲ੍ਹੋ' dialog ਨਹੀਂ ਖੁੱਲ੍ਹਦਾ — ਇਹ ਫਾਈਲਾਂ ਮਿਲ ਜਾਂਦੀਆਂ ਹਨ."""
    _install_dialog_patch()
    inj = Injection([str(p) for p in paths], probe=probe)
    _STACK.append(inj)
    try:
        yield inj
    finally:
        _STACK.remove(inj)


# ─────────────────────────────────────────────────────────────────────────────
#  ਹਰ ਟੈਬ ਦੇ ਫਾਈਲ-ਬਟਨ (ਬਟਨ ਉੱਤੇ ਲਿਖਿਆ ਨਾਂ → ਕਿਹੜੀਆਂ ਫਾਈਲਾਂ)
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class T:
    label: str                                  # ਬਟਨ ਦਾ ਪੂਰਾ ਲਿਖਿਆ ਨਾਂ
    exts: set                                   # ਕਿਹੜੀਆਂ ਫਾਈਲਾਂ (DIR = ਫੋਲਡਰ)
    desc: str = ""                              # menu ਵਿੱਚ ਕੀ ਲਿਖਿਆ ਜਾਵੇ
    multi: bool = False
    prefix: bool = False                        # ਨਾਂ ਨਾਲ ਸ਼ੁਰੂ ਹੋਵੇ (ਬਦਲਦੇ ਨਾਂ ਲਈ)
    when: Optional[Callable] = None             # when(panel) → ਕੀ ਹੁਣ ਚੱਲ ਸਕਦਾ (ਜਿਵੇਂ ਵੀਡੀਓ ਖੁੱਲ੍ਹੀ ਹੋਵੇ)
    offer: bool = False                         # ਲੁਕੀ sub-tab ਵਿੱਚ ਹੋਵੇ ਤਾਂ ਵੀ ਹਮੇਸ਼ਾ ਪੁੱਛੋ
    anywhere: bool = False                      # ਬਟਨ ਟੈਬ ਤੋਂ ਬਾਹਰ (ਜਿਵੇਂ ਖੱਬੀ ਪੱਟੀ) ਵਿੱਚ ਹੈ


PRO_AUDIO = {"wav", "mp3", "flac", "ogg", "m4a", "aiff"}
TARGETS = {
    "🎹 Sequencer": [T("📁 .wav/.mp3 Load", {"wav", "mp3", "ogg"}, "ਸਾਊਂਡ ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਜੋੜੋ", multi=True,
                       anywhere=True)],
    "🧬 Clone v2": [T("📂 File Clone", {"wav", "mp3", "ogg", "flac", "m4a"}, "ਇਸ ਆਵਾਜ਼ ਤੋਂ Clone")],
    "🧠 Brain": [T("📂 ਇੱਕ ਗੀਤ", {"wav", "mp3", "ogg", "flac", "m4a"}, "Brain ਨੂੰ ਗੀਤ ਸਿਖਾਓ"),
                T("📁 ਕਈ ਗੀਤ (Batch)", {"wav", "mp3", "ogg", "flac", "m4a"}, "Brain ਨੂੰ ਕਈ ਗੀਤ ਸਿਖਾਓ", multi=True)],
    "✂️ Editor": [T("📂 ਖੋਲ੍ਹੋ", MEDIA, "Editor ਵਿੱਚ ਖੋਲ੍ਹੋ"),
                 T("🎵 ਦੂਜੀ ਫਾਈਲ ਮਿਲਾਓ…", MEDIA, "ਮੌਜੂਦਾ ਆਵਾਜ਼ ਵਿੱਚ ਮਿਲਾਓ (mix)", offer=True,
                   when=lambda p: getattr(getattr(p, "_editor", None), "audio", None) is not None),
                 T("➕ ਫਾਈਲ ਇੱਥੇ ਪਾਓ…", MEDIA, "playhead ਤੇ ਵਿੱਚ ਪਾਓ (insert)", offer=True,
                   when=lambda p: getattr(getattr(p, "_editor", None), "audio", None) is not None)],
    "⚡ Advanced": [T("📂 Audio ਫਾਈਲਾਂ ਚੁਣੋ (5-10 min)", {"wav", "mp3", "ogg", "flac"}, "Voice clone ਲਈ ਆਵਾਜ਼ਾਂ", multi=True),
                   T("📂", {"wav", "mp3", "ogg"}, "Voice conversion ਲਈ input"),
                   T("📂 ਚੁਣੋ", {"wav", "mp3", "ogg", "flac"}, "ਆਵਾਜ਼ ਦਾ ਵਿਸ਼ਲੇਸ਼ਣ")],
    "🎚 Restore": [T("📂 ਪੁਰਾਣੀ ਰਿਕਾਰਡਿੰਗ ਲੋਡ ਕਰੋ", {"wav", "mp3", "ogg", "flac", "m4a"}, "ਪੁਰਾਣੀ ਰਿਕਾਰਡਿੰਗ ਸਾਫ਼ ਕਰੋ")],
    "🏛 Virasat": [T("📂 ਫਾਈਲ ਚੁਣੋ", {"wav", "mp3", "ogg", "flac", "m4a"}, "ਵਿਰਾਸਤ: ਪੁਰਾਣੀ recording ਬਚਾਓ"),
                  T("📂 ਗੀਤ ਚੁਣੋ + Layers ਕੱਢੋ", {"wav", "mp3", "ogg", "flac"}, "ਵਿਰਾਸਤ: ਗੀਤ ਦੀਆਂ layers ਕੱਢੋ"),
                  T("📖 PDF ਚੁਣੋ → Audiobook ਬਣਾਓ", PDF, "📖 PDF → ਆਡੀਓਬੁੱਕ", prefix=True),
                  T("👁️ ਸਿਰਫ਼ OCR ਲਿਖਤ ਕੱਢੋ", PDF, "PDF ਵਿੱਚੋਂ ਸਿਰਫ਼ ਲਿਖਤ (OCR)"),
                  T("🔧 fallback ਚੰਕ ਦੁਬਾਰਾ (repair)", {DIR}, "ਆਡੀਓਬੁੱਕ ਫੋਲਡਰ ਦੀ ਮੁਰੰਮਤ"),
                  T("🕰 ਪੁਰਾਣਾ ਇੰਜਣ (pdf_audiobook)", PDF, "PDF → ਆਡੀਓਬੁੱਕ (ਪੁਰਾਣਾ ਇੰਜਣ)")],
    "🎛 Pro Suite": [T("📂 Loop/Track ਜੋੜੋ (auto-warp)", {"wav", "mp3", "ogg", "flac"}, "Timeline ਵਿੱਚ loop ਜੋੜੋ"),
                    T("📂 Deck A", {"wav", "mp3", "ogg"}, "DJ Deck A"),
                    T("📂 Deck B", {"wav", "mp3", "ogg"}, "DJ Deck B"),
                    T("🎵 Audio ਚੁਣੋ", {"wav", "mp3"}, "Visualizer ਦੀ ਆਵਾਜ਼"),
                    T("🖼 Image (reactive)", {"png", "jpg", "jpeg"}, "Visualizer ਦੀ ਤਸਵੀਰ"),
                    T("🎬 Clips (auto-cut)", {"mp4", "mov"}, "Visualizer clips", multi=True)],
    # 📓 Notebook: ਆਪਣਾ drop_actions (ਨੋਟਬੁੱਕ ਨਾ ਚੁਣੀ ਹੋਵੇ ਤਾਂ ਫਾਈਲ ਦੇ ਨਾਂ ਤੇ ਆਪੇ ਬਣਦੀ)
    # 🎸 ਗੀਤ ਸੰਦ: ਆਪਣਾ drop_actions (ਗੀਤ → ਕੌਰਡ / ਬੋਲ / ਲਿਖਤ-ਕੱਟ; .lrc/.txt/.srt → ਬੋਲ)
    "⚙️ Pro Engine": [T("✂️ ਰਿਕਾਰਡਿੰਗ ਫਾਈਲ ਤੋਂ ਥਾਪਾਂ ਕੱਟੋ", PRO_AUDIO, "ਰਿਕਾਰਡਿੰਗ ਤੋਂ ਸਾਜ਼ ਦੀਆਂ ਥਾਪਾਂ"),
                     T("📏 ਫਾਈਲ ਮਾਪੋ", PRO_AUDIO, "ਉੱਚਾਈ ਮਾਪੋ (LUFS)"),
                     T("🎚 Master ਕਰੋ", PRO_AUDIO, "Master ਕਰੋ"),
                     T("🧹 ਫਾਈਲ ਸਾਫ਼ ਕਰੋ", PRO_AUDIO, "AI ਸਫ਼ਾਈ"),
                     T("📂 .mid → Sequencer", MIDI, "MIDI → Sequencer"),
                     T("🎼 ਰਾਗ ਪਛਾਣੋ", PRO_AUDIO, "ਰਾਗ ਪਛਾਣੋ"),
                     T("📊 ਫੋਲਡਰ ਤੇ ਸ਼ੁੱਧਤਾ ਮਾਪੋ", {DIR}, "ਰਾਗ: ਫੋਲਡਰ ਤੇ ਸ਼ੁੱਧਤਾ"),
                     T("📂", PRO_AUDIO, "IndicF5: ਹਵਾਲਾ ਆਵਾਜ਼"),
                     T("➕ Backup ਫੋਲਡਰ ਜੋੜੋ", {DIR}, "Backup ਫੋਲਡਰ ਜੋੜੋ")],
    "🎬 Cinema": [T("📂 File/PDF", {"txt", "pdf", "md"}, "ਕਹਾਣੀ ਤੋਂ ਸਿਨੇਮਾ")],
    "🎞 Media Lab": [T("📂 ਵੀਡੀਓ ਖੋਲ੍ਹੋ", MEDIA, "🎬 ਵੀਡੀਓ Editor ਵਿੱਚ ਖੋਲ੍ਹੋ"),
                    T("📄 ਫਾਈਲ ਤੋਂ ਲਿਖਤ", TEXT, "🗣 ਇਹ ਲਿਖਤ ਬੋਲ ਕੇ ਸੁਣਾਓ"),
                    T("🖼 ਪਿਛੋਕੜ ਤਸਵੀਰ", IMAGE, "🗣 ਲਿਖਤ→ਵੀਡੀਓ ਦੀ ਪਿਛੋਕੜ ਤਸਵੀਰ"),
                    T("➕ ਹੋਰ clips ਅਖ਼ੀਰ ਜੋੜੋ…", MEDIA, "🎬 ਵੀਡੀਓ ਦੇ ਅਖ਼ੀਰ ਜੋੜੋ", multi=True,
                      when=lambda p: bool(getattr(p, "v_hist", None))),
                    T("🎵 ਪਿਛੋਕੜ ਸੰਗੀਤ ਮਿਲਾਓ…", AUDIO, "🎬 ਵੀਡੀਓ ਹੇਠ ਸੰਗੀਤ ਮਿਲਾਓ",
                      when=lambda p: bool(getattr(p, "v_hist", None))),
                    T("🔁 ਆਵਾਜ਼ ਬਦਲੋ…", AUDIO, "🎬 ਵੀਡੀਓ ਦੀ ਆਵਾਜ਼ ਬਦਲੋ",
                      when=lambda p: bool(getattr(p, "v_hist", None))),
                    T("📄 .srt ਚੁਣੋ", SRT, "subtitles (.srt) ਵਰਤੋ"),
                    T("🖼 ਤਸਵੀਰ", IMAGE, "🎞 ਆਵਾਜ਼→ਵੀਡੀਓ ਦੀ ਤਸਵੀਰ")],
}


# ─────────────────────────────────────────────────────────────────────────────
#  ਇੱਕ ਰਾਹ (action)
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class Action:
    label: str
    run: Callable                               # run() → None/str (ਸੁਨੇਹਾ)
    widget: Optional[QWidget] = None            # ਬਟਨ/DropZone (ਬਟਨ-ਉੱਤੇ-ਛੱਡਣ ਲਈ)
    tab: str = ""
    visible: bool = True


def _pt(e) -> QPoint:
    """Qt6: event ਦੀ ਥਾਂ (position() QPointF → QPoint)."""
    return e.position().toPoint() if hasattr(e, "position") else e.pos()


def _norm(s: str) -> str:
    return " ".join(str(s).replace("&", "").split())


def find_buttons(panel: QWidget, t: T):
    out = []
    lab = _norm(t.label)
    scope = panel.window() if t.anywhere and panel.window() is not None else panel
    for b in scope.findChildren(QAbstractButton):
        tx = _norm(b.text())
        if tx == lab or (t.prefix and tx.startswith(lab)):
            out.append(b)
    return out


def show_widget(w: QWidget):
    """ਲੁਕੀ ਹੋਈ sub-tab ਵਾਲਾ ਬਟਨ ਹੋਵੇ ਤਾਂ ਉਹ sub-tab ਖੋਲ੍ਹੋ (ਅੰਦਰੋਂ ਬਾਹਰ ਤੱਕ)."""
    child = w
    p = w.parentWidget()
    while p is not None:
        if isinstance(p, QStackedWidget) and isinstance(p.parentWidget(), QTabWidget):
            tw = p.parentWidget()
            i = tw.indexOf(child)
            if i >= 0:
                tw.setCurrentIndex(i)
        child, p = p, p.parentWidget()


def click_with(button: QAbstractButton, paths, probe=False) -> Injection:
    show_widget(button)
    with inject(paths, probe=probe) as inj:
        button.click()
    return inj


def _accepts(exts: set, paths: list, multi: bool) -> list:
    sel = [p for p in paths if ext(p) in exts]
    return sel if multi else sel[:1]


def _result_msg(inj: Injection, label: str) -> str:
    if not inj.calls:
        return f"⚠️ '{label}' ਨੇ ਫਾਈਲ ਨਹੀਂ ਮੰਗੀ — ਸ਼ਾਇਦ ਪਹਿਲਾਂ ਕੋਈ ਹੋਰ ਕਦਮ ਚਾਹੀਦਾ ਹੈ."
    if inj.miss:
        return f"⚠️ '{label}' ਇਹ ਫਾਈਲ ਕਿਸਮ ਨਹੀਂ ਲੈਂਦਾ."
    names = ", ".join(os.path.basename(p) for p in inj.given[:3]) + (" …" if len(inj.given) > 3 else "")
    return f"✅ {label}: {names}"


def panel_actions(panel: QWidget, tab: str, paths: list, url: str = "", text: str = "") -> list:
    """ਇੱਕ ਟੈਬ ਦੇ ਸਾਰੇ ਰਾਹ ਜੋ ਇਹ ਫਾਈਲਾਂ/link/ਲਿਖਤ ਲੈ ਸਕਦੇ ਹਨ."""
    acts = []
    # 1) panel ਦੇ ਆਪਣੇ ਰਾਹ (ਨਵੇਂ panels)
    fn = getattr(panel, "drop_actions", None)
    if callable(fn):
        try:
            for a in fn(paths, url, text) or []:
                a.tab = a.tab or tab
                if a.widget is not None:
                    a.visible = a.widget.isVisible()
                acts.append(a)
        except Exception as e:
            print(f"[drop] {tab}.drop_actions: {e}")
    # 2) ਦਰਜ ਬਟਨ
    if paths:
        for t in TARGETS.get(tab, []):
            if t.when is not None:
                try:
                    if not t.when(panel):
                        continue
                except Exception:
                    continue
            sel = _accepts(t.exts, paths, t.multi)
            if not sel:
                continue
            for b in find_buttons(panel, t):
                if not b.isEnabled():
                    continue
                label = t.desc or _norm(b.text())

                def run(b=b, sel=sel, label=label):
                    return _result_msg(click_with(b, sel), label)
                acts.append(Action(label, run, b, tab, b.isVisible() or t.offer or (t.anywhere and panel.isVisible())))
        # 3) DropZone (ਨਵੇਂ panels ਦੇ ਖਿੱਚ-ਛੱਡ ਡੱਬੇ)
        try:
            from ui_kit import FILTERS, DropZone
        except Exception:
            DropZone = None
        if DropZone is not None:
            seen = {id(a.widget) for a in acts}
            for dz in panel.findChildren(DropZone):
                if id(dz) in seen or not dz.isEnabled() or getattr(dz, "router_skip", False):
                    continue
                allow = filter_exts(FILTERS.get(dz.kind, FILTERS["any"]))
                sel = [p for p in paths if os.path.isfile(p) and (allow is None or ext(p) in allow)]
                if not sel:
                    continue
                sel = sel if dz.multi else sel[:1]
                label = getattr(dz, "drop_label", None) or (
                    _norm(dz.lbl.text()).lstrip("⬆ ").split(" ਇੱਥੇ")[0][:60] or "ਇੱਥੇ ਪਾਓ")

                def run(dz=dz, sel=sel, label=label):
                    show_widget(dz)
                    dz.files.emit(sel)
                    return f"✅ {label}: " + ", ".join(os.path.basename(p) for p in sel[:3])
                acts.append(Action(label, run, dz, tab, dz.isVisible()))
    # 4) ਪੁਰਾਣੇ panels ਲਈ ਵਾਧੂ ਰਾਹ (link ਆਦਿ)
    for extra in EXTRA.get(tab, []):
        try:
            acts += extra(panel, paths, url, text) or []
        except Exception as e:
            print(f"[drop] {tab} extra: {e}")
    for a in acts:
        a.tab = a.tab or tab
    acts.sort(key=lambda a: not a.visible)          # ਹੁਣੇ ਦਿਸਦੇ ਰਾਹ ਪਹਿਲਾਂ
    return acts


EXTRA = {}                                      # ਪੁਰਾਣੇ panels ਲਈ ਵਾਧੂ ਰਾਹ: {ਟੈਬ: [fn(panel, paths, url, text)]}


def text_to_file(text: str) -> str:
    """paste ਕੀਤੀ ਲਿਖਤ → ਆਰਜ਼ੀ .txt (ਤਾਂ ਜੋ ਹਰ 'ਲਿਖਤ ਫਾਈਲ' ਵਾਲਾ ਬਟਨ ਇਸ ਨੂੰ ਲੈ ਸਕੇ)."""
    d = os.path.join(tempfile.gettempdir(), "amrit_clipboard")
    os.makedirs(d, exist_ok=True)
    words = re.sub(r"[^\w\u0A00-\u0A7F]+", "_", " ".join(text.split()[:5]))[:40].strip("_") or "ਲਿਖਤ"
    p = os.path.join(d, f"{words}_{time.strftime('%H%M%S')}.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


# ─────────────────────────────────────────────────────────────────────────────
#  clipboard ਤੋਂ ਕੀ ਆਇਆ
# ─────────────────────────────────────────────────────────────────────────────
URL_RE = re.compile(r"^(https?://\S+)$", re.I)


def from_mime(md: QMimeData, save_dir: Optional[str] = None):
    """→ (paths, url, text). Finder ਕਾਪੀ = urls; ਤਸਵੀਰ = png ਬਣਾ ਕੇ; ਲਿਖਤ = path / link / ਲਿਖਤ."""
    paths, url, text = [], "", ""
    if md is None:
        return paths, url, text
    if md.hasUrls():
        for u in md.urls():
            if u.isLocalFile():
                paths.append(u.toLocalFile())
            elif u.scheme() in ("http", "https") and not url:
                url = u.toString()
    if not paths and md.hasImage():
        img = md.imageData()
        try:
            d = save_dir or os.path.join(tempfile.gettempdir(), "amrit_clipboard")
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, time.strftime("clipboard_%Y%m%d-%H%M%S.png"))
            if img is not None and not img.isNull() and img.save(p, "PNG"):
                paths.append(p)
        except Exception as e:
            print(f"[drop] clipboard ਤਸਵੀਰ: {e}")
    if not paths and not url and md.hasText():
        raw = md.text().strip()
        lines = [ln.strip().strip("'\"") for ln in raw.splitlines() if ln.strip()]
        local = [os.path.expanduser(ln[7:] if ln.startswith("file://") else ln) for ln in lines]
        if lines and all(os.path.exists(p) for p in local):
            paths = local
        elif len(lines) == 1 and URL_RE.match(lines[0]):
            url = lines[0]
        else:
            text = raw
    return paths, url, text


def copy_files(paths):
    """ਫਾਈਲ(ਆਂ) clipboard ਤੇ — Finder / WhatsApp ਵਿੱਚ ⌘V ਨਾਲ ਪਾਓ."""
    md = QMimeData()
    paths = [str(p) for p in paths if p and os.path.exists(str(p))]
    md.setUrls([QUrl.fromLocalFile(os.path.abspath(p)) for p in paths])
    md.setText("\n".join(paths))
    QGuiApplication.clipboard().setMimeData(md)
    return len(paths)


# ─────────────────────────────────────────────────────────────────────────────
#  ਤਿਆਰ ਫਾਈਲ ਬਾਹਰ ਖਿੱਚਣੀ (drag-out)
# ─────────────────────────────────────────────────────────────────────────────
class _DragOut(QObject):
    def __init__(self, widget, paths_fn):
        super().__init__(widget)
        self.w, self.paths_fn, self.start = widget, paths_fn, None

    def eventFilter(self, obj, e):
        t = e.type()
        if t == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
            self.start = _pt(e)
        elif t == QEvent.MouseMove and self.start is not None and (e.buttons() & Qt.LeftButton):
            if (_pt(e) - self.start).manhattanLength() >= QApplication.startDragDistance():
                pos, self.start = self.start, None
                try:
                    paths = self.paths_fn(pos)
                except TypeError:
                    paths = self.paths_fn()
                paths = [p for p in ([paths] if isinstance(paths, str) else (paths or [])) if p and os.path.exists(p)]
                if paths:
                    if isinstance(self.w, QAbstractButton):
                        self.w.setDown(False)
                    drag = QDrag(self.w)
                    md = QMimeData()
                    md.setUrls([QUrl.fromLocalFile(os.path.abspath(p)) for p in paths])
                    md.setText("\n".join(paths))
                    drag.setMimeData(md)
                    drag.exec(Qt.CopyAction)
                    return True
        elif t == QEvent.MouseButtonRelease:
            self.start = None
        return False


def drag_out(widget: QWidget, paths_fn: Callable):
    """widget ਤੋਂ ਫਾਈਲ ਬਾਹਰ ਖਿੱਚੀ ਜਾ ਸਕੇ. paths_fn(pos) ਜਾਂ paths_fn() → path / [paths]."""
    target = widget.viewport() if isinstance(widget, QAbstractItemView) else widget
    f = _DragOut(widget, paths_fn)
    target.installEventFilter(f)
    widget._amrit_drag_out = f
    tip = widget.toolTip()
    extra = "↗ ਖਿੱਚ ਕੇ Finder / WhatsApp / YouTube upload ਸਫ਼ੇ ਉੱਤੇ ਛੱਡੋ"
    if extra not in tip:
        widget.setToolTip((tip + "\n" if tip else "") + extra)
    return f


# ─────────────────────────────────────────────────────────────────────────────
#  ਪੂਰੀ window ਦਾ router
# ─────────────────────────────────────────────────────────────────────────────
CHOOSER: Optional[Callable] = None              # ਟੈਸਟਾਂ ਲਈ: (actions, title) → index | None


class DropRouter(QObject):
    """main_v5 ਦੀਆਂ ਸਾਰੀਆਂ ਟੈਬਾਂ ਨੂੰ ਖਿੱਚ-ਛੱਡ ਅਤੇ ⌘V ਦਿੰਦਾ ਹੈ."""

    def __init__(self, window: QWidget, tabs: QTabWidget, say: Optional[Callable] = None):
        super().__init__(window)
        self.window, self.tabs = window, tabs
        self.say = say or (lambda msg: print(msg))
        self.last = ""
        self._banners = {}
        _install_dialog_patch()
        for i in range(tabs.count()):
            self._watch(tabs.widget(i))
        sc = QShortcut(QKeySequence.Paste, window)
        sc.setContext(Qt.WindowShortcut)
        sc.activated.connect(self.paste)
        self._shortcut = sc

    # ── ਟੈਬਾਂ ──
    def _watch(self, page: QWidget):
        page.setAcceptDrops(True)
        page.installEventFilter(self)

    def tab_title(self, page) -> str:
        i = self.tabs.indexOf(page)
        return self.tabs.tabText(i) if i >= 0 else ""

    def pages(self):
        return [(self.tabs.tabText(i), self.tabs.widget(i)) for i in range(self.tabs.count())]

    def all_actions(self, paths, url="", text="", only=None):
        out = []
        for title, page in self.pages():
            if only is not None and page is not only:
                continue
            out += panel_actions(page, title, paths, url, text)
        return out

    # ── banner (ਛੱਡਣ ਵੇਲੇ ਉੱਪਰ ਪੱਟੀ) ──
    def _banner(self, page, text):
        b = self._banners.get(id(page))
        if b is None:
            b = QLabel(page)
            b.setAttribute(Qt.WA_TransparentForMouseEvents)
            b.setStyleSheet("background:rgba(244,168,72,235);color:#111;font-weight:bold;"
                            "padding:8px 14px;border-radius:8px;font-size:13px;")
            self._banners[id(page)] = b
        b.setText(text)
        b.adjustSize()
        b.setMaximumWidth(max(200, page.width() - 40))
        b.move(max(10, (page.width() - b.width()) // 2), 8)
        b.show()
        b.raise_()

    def _hide_banner(self, page):
        b = self._banners.get(id(page))
        if b is not None:
            b.hide()

    def _button_at(self, page, pos, acts):
        w = page.childAt(pos)
        ids = {id(a.widget): a for a in acts if a.widget is not None}
        while w is not None and w is not page:
            if id(w) in ids:
                return ids[id(w)]
            w = w.parentWidget()
        return None

    # ── event filter ──
    def eventFilter(self, obj, e):
        t = e.type()
        if t in (QEvent.DragEnter, QEvent.DragMove):
            md = e.mimeData()
            if not (md.hasUrls() or md.hasText() or md.hasImage()):
                return False
            paths, url, text = from_mime(md) if t == QEvent.DragEnter or not hasattr(self, "_drag") else self._drag
            self._drag = (paths, url, text)
            if not (paths or url):
                return False                    # ਸਾਦੀ ਲਿਖਤ text-ਡੱਬੇ ਆਪ ਲੈਂਦੇ ਹਨ
            acts = panel_actions(obj, self.tab_title(obj), paths, url, text)
            hit = self._button_at(obj, _pt(e), acts)
            if hit is not None:
                self._banner(obj, f"⬇ ਛੱਡੋ → {hit.label}")
            elif acts:
                names = " · ".join(dict.fromkeys(a.label for a in acts))[:160]
                self._banner(obj, f"⬇ ਛੱਡੋ ({len(acts)} ਰਾਹ): {names}")
            else:
                self._banner(obj, "⬇ ਇਸ ਟੈਬ ਵਿੱਚ ਇਹ ਨਹੀਂ ਚੱਲਦਾ — ਛੱਡੋ ਤਾਂ ਹੋਰ ਟੈਬਾਂ ਦੇ ਰਾਹ ਵਿਖਾਵਾਂਗਾ")
            e.acceptProposedAction()
            return True
        if t == QEvent.DragLeave:
            self._hide_banner(obj)
            return False
        if t == QEvent.Drop:
            self._hide_banner(obj)
            paths, url, text = from_mime(e.mimeData())
            if not (paths or url):
                return False
            acts = panel_actions(obj, self.tab_title(obj), paths, url, text)
            hit = self._button_at(obj, _pt(e), acts)
            e.acceptProposedAction()
            # menu drop event ਦੇ ਅੰਦਰ ਨਾ ਖੋਲ੍ਹੋ (macOS ਤੇ drag ਅਟਕ ਜਾਂਦਾ) — ਅਗਲੇ ਪਲ
            QTimer.singleShot(0, lambda: self.handle(paths, url, text, page=obj, direct=hit))
            return True
        return False

    # ── ਮੁੱਖ ਰਾਹ ──
    def handle(self, paths, url="", text="", page=None, direct=None):
        """ਫਾਈਲਾਂ/link/ਲਿਖਤ → ਸਹੀ ਰਾਹ. ਮੋੜਦਾ: ਸੁਨੇਹਾ."""
        page = page or self.tabs.currentWidget()
        if direct is not None:
            return self._run(direct)
        if text and not paths and not url:
            paths = [text_to_file(text)]          # ਲਿਖਤ → .txt; panel ਦੇ ਆਪਣੇ ਰਾਹ ਨੂੰ ਲਿਖਤ ਵੀ ਮਿਲਦੀ
        acts = panel_actions(page, self.tab_title(page), paths, url, text)
        title = self._what(paths, url, text)
        if not acts:                             # ਹੋਰ ਟੈਬਾਂ
            acts = [a for a in self.all_actions(paths, url, text) if a.tab != self.tab_title(page)]
            for a in acts:
                a.label = f"{a.tab} → {a.label}"
            title += " — ਇਸ ਟੈਬ ਵਿੱਚ ਰਾਹ ਨਹੀਂ, ਹੋਰ ਟੈਬਾਂ:"
        if not acts:
            return self._say(f"⚠️ {title}: ਕਿਸੇ ਟੈਬ ਵਿੱਚ ਇਸ ਦਾ ਰਾਹ ਨਹੀਂ ਮਿਲਿਆ.")
        vis = [a for a in acts if a.visible]
        if len(vis) == 1:                        # ਹੁਣੇ ਦਿਸਦਾ ਇੱਕੋ ਰਾਹ → ਸਿੱਧਾ
            return self._run(vis[0])
        if len(acts) == 1:
            return self._run(acts[0])
        i = self.choose(acts, title)
        if i is None:
            return self._say("↩ ਰਹਿਣ ਦਿੱਤਾ.")
        return self._run(acts[i])

    def _what(self, paths, url, text):
        if paths:
            kinds = list(dict.fromkeys(kind_name(p) for p in paths))
            nm = os.path.basename(paths[0].rstrip("/")) + (f" (+{len(paths) - 1})" if len(paths) > 1 else "")
            return f"{nm} [{', '.join(kinds)}]"
        if url:
            return f"🔗 {url[:60]}"
        return f"📝 ਲਿਖਤ ({len(text)} ਅੱਖਰ)"

    def choose(self, acts, title):
        if CHOOSER is not None:
            return CHOOSER(acts, title)
        m = QMenu(self.window)
        m.setToolTipsVisible(True)
        hdr = m.addAction(title)
        hdr.setEnabled(False)
        m.addSeparator()
        chosen = {}
        for i, a in enumerate(acts):
            act = m.addAction(("" if a.visible else "↪ ") + a.label)
            chosen[act] = i
        r = m.exec(QCursor.pos())
        return chosen.get(r)

    def _run(self, a: Action):
        i = self.tabs.indexOf(self._page_of(a.widget)) if a.widget is not None else -1
        if i < 0 and a.tab:
            i = next((k for k in range(self.tabs.count()) if self.tabs.tabText(k) == a.tab), -1)
        if i >= 0:
            self.tabs.setCurrentIndex(i)
        try:
            msg = a.run() or f"✅ {a.label}"
        except Exception as ex:
            msg = f"❌ {a.label}: {ex}"
        return self._say(msg)

    def _page_of(self, w):
        while w is not None:
            if self.tabs.indexOf(w) >= 0:
                return w
            w = w.parentWidget()
        return None

    def _say(self, msg):
        self.last = msg
        try:
            self.say(msg)
        except Exception:
            print(msg)
        return msg

    def paste(self):
        """⌘V (ਜਦੋਂ ਲਿਖਣ ਵਾਲੇ ਡੱਬੇ ਵਿੱਚ ਨਾ ਹੋਵੋ) ਜਾਂ 📋 ਬਟਨ."""
        paths, url, text = from_mime(QGuiApplication.clipboard().mimeData())
        if not (paths or url or text):
            return self._say("📋 clipboard ਖ਼ਾਲੀ ਹੈ — Finder ਵਿੱਚ ਫਾਈਲ ਉੱਤੇ ⌘C ਕਰੋ ਜਾਂ link ਕਾਪੀ ਕਰੋ.")
        return self.handle(paths, url, text)
