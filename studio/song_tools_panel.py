# -*- coding: utf-8 -*-
"""
song_tools_panel.py — 🎸 ਗੀਤ ਸੰਦ · Song Tools (a tab for main_v5.py, 2026-10-28)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
One song / recording / video at the top, three tools under it:

  🎸 Chords & key      chord chart that follows the music (now → next chord), key, Sa, sargam names,
                       Roman numerals, transpose, files: chart .txt · MIDI · .lab · JSON · ChordPro with lyrics
  🎤 Synced lyrics     paste lyrics → times for every line (auto / no-AI / tap with Space), fix any line,
                       karaoke preview, files: .lrc · word .lrc · .srt · lyric video
  ✂️ Edit by text      the recording written out word by word — select words and press Delete;
                       fillers / repeats / retakes / long pauses in one click; ✏️ fix a mis-heard word (F2,
                       text only, "everywhere" too); listen with cuts skipped; new file; 🎬 cut list for
                       Resolve / Premiere (.otio / .edl) on the original file
  🎧 Practice          slower / faster without changing pitch, key change, A–B loop, song parts, click
  🎤 Sing              sing into the mic: your pitch as a line on your Sa's swar lines, tanpura, summary

Engines: engines/analysis/chords.py · engines/media/lyrics_sync.py · engines/media/text_edit.py

main_v5.py:
    from song_tools_panel import SongToolsPanel
    tabs.addTab(SongToolsPanel(), "🎸 ਗੀਤ ਸੰਦ")
"""
import html
import os
import time

from PySide6.QtCore import Qt, QTimer, Signal, QRectF
from PySide6.QtGui import (QColor, QFont, QKeySequence, QPainter, QPen, QPixmap, QShortcut, QTextCharFormat,
                           QTextCursor)
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QSizePolicy, QSlider, QSpinBox, QSplitter,
                               QTableWidget, QTableWidgetItem, QTabWidget, QTextEdit, QVBoxLayout, QWidget)

from tour import Step, TourHost
from ui_kit import DropZone, JobHost, Player, btn, heading, open_path, pick_open, reveal, save_copy

LANGS = [("ਪੰਜਾਬੀ", "pa"), ("हिन्दी", "hi"), ("English", "en"), ("ਆਪੇ · auto", "auto")]
MODELS = [("small (ਤੇਜ਼)", "small"), ("medium", "medium"), ("large-v3 (ਸਭ ਤੋਂ ਸਹੀ, ਹੌਲੀ)", "large-v3")]
MEDIA_EXTS = {"wav", "mp3", "m4a", "flac", "ogg", "aiff", "aif", "opus", "aac", "mp4", "mov", "mkv", "webm", "avi", "m4v"}
LYRIC_EXTS = {"txt", "lrc", "srt", "md"}


def _compact(combo, n=10):
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(n)
    return combo


def _combo(items, n=10, tip=None):
    c = QComboBox()
    for label, data in items:
        c.addItem(label, data)
    if tip:
        c.setToolTip(tip)
    return _compact(c, n)


def ibtn(text, tip=None, slot=None, w=34):
    b = btn(text, tip=tip, slot=slot)
    b.setFixedWidth(w)
    return b


def mmss(t, cs=False):
    t = max(0.0, float(t or 0))
    if cs:
        return f"{int(t // 60)}:{t % 60:05.2f}"
    return f"{int(t // 60)}:{int(t % 60):02d}"


def parse_mmss(s):
    s = str(s).strip().replace(",", ".")
    if ":" in s:
        m, x = s.split(":", 1)
        return int(m or 0) * 60 + float(x or 0)
    return float(s)


def _mods():
    import chords as ch
    import lyrics_sync as ls
    import text_edit as te
    return ch, ls, te


# ══ chord timeline ═══════════════════════════════════════════════════════════════════════════
class ChordStrip(QWidget):
    """Chord blocks on a moving time window. Click = jump there. Wheel = look around."""
    seek = Signal(float)
    WINDOW = 16.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows, self.duration, self.pos, self.view = [], 0.0, 0.0, 0.0
        self.follow = True
        self.setMinimumHeight(74)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip("ਦਬਾਓ: ਉੱਥੋਂ ਚਲਾਓ · click: play from there · ਪਹੀਆ: ਅੱਗੇ/ਪਿੱਛੇ ਵੇਖੋ · wheel: scroll")

    def set_rows(self, rows, duration):
        self.rows, self.duration, self.view, self.follow = rows, duration, 0.0, True
        self.update()

    def set_pos(self, t):
        self.pos = t
        if self.follow and (t < self.view + 1.0 or t > self.view + self.WINDOW - 4.0):
            self.view = max(0.0, min(t - 2.0, max(0.0, self.duration - self.WINDOW)))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0d1124"))
        if not self.rows:
            p.setPen(QColor("#8a8fb0"))
            p.drawText(self.rect(), Qt.AlignCenter, "ਕੌਰਡ ਇੱਥੇ ਦਿਸਣਗੇ · chords appear here")
            return
        sx = W / self.WINDOW
        f = QFont(self.font())
        for r in self.rows:
            if r["end"] < self.view or r["start"] > self.view + self.WINDOW:
                continue
            x0, x1 = (r["start"] - self.view) * sx, (r["end"] - self.view) * sx
            rect = QRectF(x0 + 1, 6, max(2.0, x1 - x0 - 2), H - 26)
            if r["root"] < 0:
                col = QColor("#1a1f38")
            else:
                col = QColor.fromHsv(int(r["root"]) * 30 % 360, 120 if r["quality"] in ("min", "min7", "dim") else 170,
                                     150 if r["quality"] in ("min", "min7", "dim") else 205)
            on = r["start"] <= self.pos < r["end"]
            p.setPen(QPen(QColor("#F4A848") if on else QColor("#000000"), 2 if on else 1))
            p.setBrush(col)
            p.drawRoundedRect(rect, 6, 6)
            p.setPen(QColor("#0b0b14") if r["root"] >= 0 else QColor("#8a8fb0"))
            f.setPointSize(13)
            f.setBold(True)
            p.setFont(f)
            p.drawText(rect.adjusted(6, 2, -2, -18), Qt.AlignLeft | Qt.AlignTop, r["name"])
            if r["sargam"]:
                f.setPointSize(9)
                f.setBold(False)
                p.setFont(f)
                p.drawText(rect.adjusted(6, 0, -2, -4), Qt.AlignLeft | Qt.AlignBottom, f"{r['sargam']}  {r['roman']}")
        f.setPointSize(8)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor("#6b7090"))
        t = int(self.view // 2) * 2
        while t <= self.view + self.WINDOW:
            x = (t - self.view) * sx
            p.drawLine(int(x), H - 18, int(x), H - 14)
            p.drawText(int(x) + 2, H - 4, mmss(t))
            t += 2
        x = (self.pos - self.view) * sx
        p.setPen(QPen(QColor("#ff4d6d"), 2))
        p.drawLine(int(x), 0, int(x), H - 16)

    def mousePressEvent(self, e):
        if self.rows:
            x = e.position().x() if hasattr(e, "position") else e.x()
            self.follow = True
            self.seek.emit(max(0.0, self.view + x / max(1, self.width()) * self.WINDOW))

    def wheelEvent(self, e):
        if self.rows:
            d = e.angleDelta().y() or e.angleDelta().x()
            self.follow = False
            self.view = max(0.0, min(self.view - d / 120.0 * 2.0, max(0.0, self.duration - self.WINDOW)))
            self.update()


# ══ words you can strike out ═════════════════════════════════════════════════════════════════
class WordView(QTextEdit):
    """Transcript words. Select + Delete = remove; click a word = listen from there."""
    wordClicked = Signal(int)
    deleteRequested = Signal(bool)          # True = remove, False = bring back
    correctRequested = Signal()             # F2 / Enter = ✏️ fix the text of the selected words

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.setStyleSheet("QTextEdit{background:#0b0e1c;color:#e8e8f4;font-size:15px;border:1px solid #1e1e2e;}")
        self.spans, self.words = [], []
        self.setPlaceholderText("ਲਿਖਤ ਇੱਥੇ ਆਵੇਗੀ · the words appear here — select words, press Delete")

    def set_words(self, words, pause_mark=1.2):
        self.words = words
        self.clear()
        cur = self.textCursor()
        cur.movePosition(QTextCursor.Start)
        self.spans = []
        plain = QTextCharFormat()
        small = QTextCharFormat()
        small.setForeground(QColor("#6b7090"))
        small.setFontPointSize(9)
        last = None
        for w in words:
            if last is not None:
                gap = w["start"] - last
                if gap >= pause_mark:
                    cur.insertText(f"  ⏸{gap:.1f}s\n", small)
                else:
                    cur.insertText(" ", plain)
            a = cur.position()
            cur.insertText(w["word"], plain)
            self.spans.append((a, cur.position()))
            last = w["end"]
        self.refresh()
        self.moveCursor(QTextCursor.Start)

    def _fmt(self, w):
        f = QTextCharFormat()
        if w.get("del"):
            f.setFontStrikeOut(True)
            f.setForeground(QColor("#ff6b6b"))
            f.setBackground(QColor("#2a1218"))
        elif w.get("filler") or w.get("repeat") or w.get("retake"):
            f.setForeground(QColor("#F4A848"))
            f.setFontUnderline(True)
        elif w.get("blank"):
            f.setForeground(QColor("#6b7090"))
        elif w.get("fixed"):
            f.setForeground(QColor("#7fd8ff"))              # ✏️ ਹੱਥ ਨਾਲ ਠੀਕ ਕੀਤਾ
        else:
            f.setForeground(QColor("#e8e8f4"))
        return f

    def refresh(self, idxs=None):
        cur = QTextCursor(self.document())
        for i in (range(len(self.words)) if idxs is None else idxs):
            if 0 <= i < len(self.spans):
                a, b = self.spans[i]
                cur.setPosition(a)
                cur.setPosition(b, QTextCursor.KeepAnchor)
                cur.setCharFormat(self._fmt(self.words[i]))

    def selected(self):
        c = self.textCursor()
        a, b = c.selectionStart(), c.selectionEnd()
        if a == b:
            i = self.word_at(a)
            return [i] if i is not None else []
        return [i for i, (x, y) in enumerate(self.spans) if y > a and x < b]

    def word_at(self, pos):
        for i, (x, y) in enumerate(self.spans):
            if x <= pos <= y:
                return i
        return None

    def highlight(self, i):
        sel = []
        if i is not None and 0 <= i < len(self.spans):
            s = QTextEdit.ExtraSelection()
            s.format.setBackground(QColor("#3a4170"))
            c = QTextCursor(self.document())
            c.setPosition(self.spans[i][0])
            c.setPosition(self.spans[i][1], QTextCursor.KeepAnchor)
            s.cursor = c
            sel.append(s)
        self.setExtraSelections(sel)

    def select_words(self, idxs):
        if not idxs:
            return
        c = QTextCursor(self.document())
        c.setPosition(self.spans[idxs[0]][0])
        c.setPosition(self.spans[idxs[-1]][1], QTextCursor.KeepAnchor)
        self.setTextCursor(c)
        self.ensureCursorVisible()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.deleteRequested.emit(not (e.modifiers() & Qt.ShiftModifier))
            return
        if e.key() in (Qt.Key_F2, Qt.Key_Return, Qt.Key_Enter):
            self.correctRequested.emit()
            return
        super().keyPressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        c = self.textCursor()
        if not c.hasSelection():
            i = self.word_at(c.position())
            if i is not None:
                self.wordClicked.emit(i)


class PartsBar(QWidget):
    """
    🧩 The song as one coloured bar (like Moises' sections lane): its shape, its parts (A B A B …),
    the A–B loop and the playhead. Click = play from there · drag = choose the loop · double-click a
    part = loop that part.
    """
    seek = Signal(float)
    loopChosen = Signal(float, float)
    partChosen = Signal(int)
    COLORS = ["#F4A848", "#7fd6ff", "#00ff88", "#ff6b9d", "#b388ff", "#ffd54f"]
    PAD = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(92)
        self.setMaximumHeight(130)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("ਦਬਾਓ: ਉੱਥੋਂ ਚਲਾਓ · ਖਿੱਚੋ: ਹਿੱਸਾ (A–B) ਚੁਣੋ · ਦੋ ਵਾਰ ਦਬਾਓ: ਉਹ ਹਿੱਸਾ ਵਾਰ-ਵਾਰ\n"
                        "click: play from there · drag: choose the loop · double-click: loop that part")
        self.dur, self.parts, self.env = 0.0, [], None
        self.loop = (None, None)
        self.pos = None
        self._press = self._drag = None
        self._bg = None

    # ── ਡਾਟਾ ──
    def set_song(self, dur, env=None):
        self.dur = float(dur or 0.0)
        self.env = None if env is None else [float(v) for v in env]
        self._bg = None
        self.update()

    def set_parts(self, parts):
        self.parts = list(parts or [])
        self._bg = None
        self.update()

    def set_loop(self, a, b):
        self.loop = (a, b)
        self.update()

    def set_pos(self, t):
        old = None if self.pos is None else int(self._x(self.pos))
        self.pos = t
        if t is None or old != int(self._x(t)):
            self.update()

    def color(self, label):
        return self.COLORS[(ord(str(label or "A")[0]) - 65) % len(self.COLORS)]

    # ── ਥਾਂ ↔ ਸਮਾਂ ──
    def _x(self, t):
        w = max(1, self.width() - 2 * self.PAD)
        return self.PAD + w * (min(max(t, 0.0), self.dur) / self.dur if self.dur > 0 else 0.0)

    def time_at(self, x):
        w = max(1, self.width() - 2 * self.PAD)
        return round(min(max((x - self.PAD) / w, 0.0), 1.0) * self.dur, 2)

    def part_at(self, t):
        for i, p in enumerate(self.parts):
            if p["start"] <= t < p["end"]:
                return i
        return None

    # ── ਰੰਗ ──
    def _background(self):
        W, H = self.width(), self.height()
        pm = QPixmap(max(1, W), max(1, H))
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#11152a"))
        p.drawRoundedRect(QRectF(0, 0, W, H), 8, 8)
        top, mid, half = 18, (H + 18) / 2, (H - 18) / 2 - 6
        for pt in self.parts:
            c = QColor(self.color(pt.get("label")))
            x0, x1 = self._x(pt["start"]), self._x(pt["end"])
            c.setAlpha(46)
            p.setBrush(c)
            p.drawRect(QRectF(x0, top, max(1.0, x1 - x0), H - top - 4))
            c.setAlpha(255)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x0 + 1, 3, max(1.0, x1 - x0 - 2), 12), 3, 3)
            if x1 - x0 > 16:
                p.setPen(QColor("#111"))
                f = p.font()
                f.setBold(True)
                f.setPointSize(8)
                p.setFont(f)
                p.drawText(QRectF(x0 + 4, 2, x1 - x0 - 6, 14), Qt.AlignVCenter | Qt.AlignLeft,
                           f"{pt.get('label', '')}  {mmss(pt['start'])}" if x1 - x0 > 60 else str(pt.get("label", "")))
                p.setPen(Qt.NoPen)
        if self.env and self.dur > 0:
            pen = QPen(QColor("#8a90b8"))
            pen.setWidthF(1.0)
            p.setPen(pen)
            n = len(self.env)
            for x in range(self.PAD, W - self.PAD):
                k = int((x - self.PAD) / max(1, W - 2 * self.PAD) * (n - 1))
                h = self.env[k] * half
                p.drawLine(QRectF(x, mid - h, 0, 2 * h).topLeft(), QRectF(x, mid - h, 0, 2 * h).bottomLeft())
        p.end()
        return pm

    def resizeEvent(self, e):
        self._bg = None
        super().resizeEvent(e)

    def paintEvent(self, e):
        if self._bg is None or self._bg.width() != self.width():
            self._bg = self._background()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 0, self._bg)
        H = self.height()
        if self.dur <= 0:
            p.setPen(QColor("#6b7090"))
            p.drawText(self.rect(), Qt.AlignCenter, "ਗੀਤ ਛੱਡੋ — ਇੱਥੇ ਉਸਦੀ ਸ਼ਕਲ ਤੇ ਹਿੱਸੇ ਦਿਸਣਗੇ")
            return
        a, b = self._drag if self._drag else self.loop
        if a is not None or b is not None:
            x0, x1 = self._x(a or 0.0), self._x(b if b is not None else self.dur)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 38))
            p.drawRect(QRectF(x0, 16, max(1.0, x1 - x0), H - 18))
            pen = QPen(QColor("#F4A848"))
            pen.setWidthF(2.0)
            p.setPen(pen)
            p.drawLine(int(x0), 16, int(x0), H - 2)
            p.drawLine(int(x1), 16, int(x1), H - 2)
        if self.pos is not None:
            pen = QPen(QColor("#ffffff"))
            pen.setWidthF(2.0)
            p.setPen(pen)
            x = int(self._x(self.pos))
            p.drawLine(x, 2, x, H - 2)
        p.setPen(QColor("#6b7090"))
        f = p.font()
        f.setPointSize(8)
        p.setFont(f)
        p.drawText(QRectF(self.PAD, H - 14, 60, 12), Qt.AlignLeft, "0:00")
        p.drawText(QRectF(self.width() - self.PAD - 60, H - 14, 60, 12), Qt.AlignRight, mmss(self.dur))

    # ── ਮਾਊਸ ──
    def mousePressEvent(self, e):
        if self.dur > 0 and e.button() == Qt.LeftButton:
            self._press = e.position().x()

    def mouseMoveEvent(self, e):
        if self._press is not None and abs(e.position().x() - self._press) >= 5:
            t0, t1 = sorted((self.time_at(self._press), self.time_at(e.position().x())))
            self._drag = (t0, t1)
            self.update()

    def mouseReleaseEvent(self, e):
        if self._press is None:
            return
        x0, x1 = self._press, e.position().x()
        self._press = None
        if self._drag and abs(x1 - x0) >= 5:
            a, b = self._drag
            self._drag = None
            self.loopChosen.emit(a, b)
        else:
            self._drag = None
            self.seek.emit(self.time_at(x1))
        self.update()

    def mouseDoubleClickEvent(self, e):
        i = self.part_at(self.time_at(e.position().x()))
        if i is not None:
            self.partChosen.emit(i)


class CorrectDialog(QDialog):
    """✏️ Fix what the machine heard — text only; the sound stays exactly as it is."""

    def __init__(self, parent, text, matches=1):
        super().__init__(parent)
        self.setWindowTitle("✏️ ਸ਼ਬਦ ਠੀਕ ਕਰੋ · Fix words")
        L = QVBoxLayout(self)
        note = QLabel("ਸਿਰਫ਼ ਲਿਖਤ ਬਦਲੇਗੀ — ਆਵਾਜ਼ ਉਵੇਂ ਹੀ ਰਹੇਗੀ. ਖ਼ਾਲੀ ਛੱਡੋ = ਆਵਾਜ਼ ਰਹੇ, ਸ਼ਬਦ ਨਾ ਦਿਸਣ.\n"
                      "Only the text changes — the sound stays. Leave empty = keep the sound, show no words.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#9aa1c2;font-size:11px;")
        L.addWidget(note)
        self.edit = QLineEdit(text)
        self.edit.selectAll()
        self.edit.setMinimumWidth(380)
        self.edit.setStyleSheet("font-size:16px;padding:6px;")
        L.addWidget(self.edit)
        self.everywhere = QCheckBox(f"🔁 ਹਰ ਥਾਂ ਠੀਕ ਕਰੋ — ਇਹ {matches} ਵਾਰ ਆਇਆ · fix everywhere ({matches})")
        self.everywhere.setEnabled(matches > 1)
        L.addWidget(self.everywhere)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        L.addWidget(bb)


# ══ the tab ══════════════════════════════════════════════════════════════════════════════════
class SongToolsPanel(QWidget, JobHost, TourHost):
    TOUR_PAGE = "song_tools"
    def __init__(self, parent=None):
        super().__init__(parent)
        self.path = None
        self.chords = None              # chords.analyze(...) result (possibly transposed)
        self.chords0 = None             # un-transposed
        self.rows = []
        self.ly = None                  # lyrics_sync result
        self.doc = None                 # text_edit document
        self.edit_out = None
        self.files = {}
        self.taps = None
        self.undo = []
        self.preview = False
        self.duration = 0.0
        self.practice = None            # {"file", "a", "b", "speed", "semitones"} ਜਦੋਂ ਰਿਆਜ਼ ਵਾਲੀ ਫਾਈਲ ਚੱਲਦੀ ਹੈ
                                        # ⚡ ਲਾਈਵ: {"file", "live": True, "semitones", "click"} — ਸਮਾਂ = ਗੀਤ ਦਾ ਸਮਾਂ
        self._env_for = None
        self.sections = []
        self.loop_a = self.loop_b = None
        self._play_t0, self._play_off, self._playing = 0.0, 0.0, False
        self.player = Player(self)
        self.player.stopped.connect(self._stopped)
        self.timer = QTimer(self)
        self.timer.setInterval(80)
        self.timer.timeout.connect(self._tick)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addLayout(self.tour_header(heading(
            "🎸 ਗੀਤ ਸੰਦ · Song Tools",
            "ਕੌਰਡ ਤੇ ਸੁਰ · ਨਾਲ ਚੱਲਦੇ ਬੋਲ (LRC) · ਲਿਖਤ ਨਾਲ ਕੱਟੋ · ਰਿਆਜ਼ · ਸੁਰ ਲਕੀਰ — chords · synced lyrics · "
            "edit by text · practice · sing")))
        top = QHBoxLayout()
        self.drop = DropZone("⬆ ਗੀਤ / ਰਿਕਾਰਡਿੰਗ / ਵੀਡੀਓ ਇੱਥੇ ਛੱਡੋ ਜਾਂ ਦਬਾ ਕੇ ਚੁਣੋ · drop a song, recording or video",
                             kind="media")
        self.drop.setMinimumHeight(48)
        self.drop.setMaximumHeight(56)
        self.drop.drop_label = "🎸 ਗੀਤ ਸੰਦ ਵਿੱਚ ਖੋਲ੍ਹੋ"
        self.drop.files.connect(lambda ps: self.set_file(ps[0]))
        top.addWidget(self.drop, 1)
        self.play_b = ibtn("▶", "ਚਲਾਓ / ਰੋਕੋ · play / pause", self._toggle_play, 38)
        top.addWidget(self.play_b)
        top.addWidget(ibtn("⏮", "ਸ਼ੁਰੂ ਤੋਂ · from the start", lambda: self._play_from(0.0), 38))
        self.time_l = QLabel("0:00 / 0:00")
        self.time_l.setStyleSheet("color:#9aa1c2;font-family:Menlo,monospace;")
        top.addWidget(self.time_l)
        lay.addLayout(top)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._tab_chords(), "🎸 ਕੌਰਡ ਤੇ ਸੁਰ · Chords")
        self.tabs.addTab(self._tab_lyrics(), "🎤 ਨਾਲ ਚੱਲਦੇ ਬੋਲ · Lyrics")
        self.tabs.addTab(self._tab_edit(), "✂️ ਲਿਖਤ ਨਾਲ ਕੱਟੋ · Edit by text")
        self.tabs.addTab(self._tab_practice(), "🎧 ਰਿਆਜ਼ · Practice")
        from sing_panel import SingTab
        self.sing = SingTab(self)
        self.tabs.addTab(self.sing, "🎤 ਸੁਰ ਲਕੀਰ · Sing")
        self.tabs.currentChanged.connect(self._tab_changed)
        lay.addWidget(self.tabs, 1)
        bar, status = self.busy_widgets()
        lay.addWidget(bar)
        lay.addWidget(status)
        bar.hide()
        sp = QShortcut(QKeySequence(Qt.Key_Space), self)
        sp.setContext(Qt.WidgetWithChildrenShortcut)
        sp.activated.connect(self._space)

    def _space(self):
        """Space: ਟੈਪ ਵੇਲੇ ਅਗਲੀ ਲਾਈਨ, ਨਹੀਂ ਤਾਂ ਚਲਾਓ/ਰੋਕੋ (ਲਿਖਣ ਵਾਲੇ ਡੱਬਿਆਂ ਵਿੱਚ Space ਆਮ ਵਾਂਗ)."""
        if self.taps is not None:
            self.tap()
        elif self.path:
            self._toggle_play()

    # ═════════════ ਫਾਈਲ ਅਤੇ ਚਲਾਉਣਾ ═════════════
    def set_file(self, path):
        if not path or not os.path.isfile(path):
            return
        self._stop()
        self.path = path
        self.chords = self.chords0 = None
        self.rows = []
        self.strip.set_rows([], 0)
        self.chart.setPlainText("")
        self.key_l.setText("ਕੌਰਡ ਲੱਭਣ ਲਈ '🎸 ਕੌਰਡ ਲੱਭੋ' ਦਬਾਓ · press 'Find chords'")
        self.now_l.setText("")
        self.ly = None
        self._fill_table()
        self.doc = None
        self.words.set_words([])
        self.edit_out = None
        self._edit_stats()
        self.practice = None                               # ਪਿਛਲੇ ਗੀਤ ਦੀ ਰਿਆਜ਼-ਫਾਈਲ ਨਾ ਚੱਲੇ
        self.player.set_rate(1.0)
        self.loop_a = self.loop_b = None
        self.pr_ab.setText("ਸਾਰਾ ਗੀਤ")
        self._clear_chips()
        self.sections = []
        self._env_for = None
        try:
            import media_lab as ml
            self.duration = ml.probe(path)["duration"]
        except Exception:
            self.duration = 0.0
        self.drop.lbl.setText(f"🎵 {os.path.basename(path)}  ·  {mmss(self.duration)}   (ਬਦਲਣ ਲਈ ਨਵੀਂ ਫਾਈਲ ਛੱਡੋ)")
        self.player.load(path)
        self.time_l.setText(f"0:00 / {mmss(self.duration)}")
        self.status.setText(f"📂 {os.path.basename(path)}")
        self.pr_band.set_song(self.duration)
        self.pr_band.set_parts([])
        self.pr_band.set_loop(None, None)
        self.pr_band.set_pos(None)
        if self.tabs.currentIndex() == 3:
            self._ensure_envelope()

    # ── 🧭 ਸੈਰ ──
    def showEvent(self, e):
        super().showEvent(e)
        self.tour_on_show()

    def tour_steps(self):
        def tab(i, w):
            def get():
                self.tabs.setCurrentIndex(i)
                return w() if callable(w) else w
            return get
        return [
            Step(tab(0, self.drop), "⬆ ਇੱਕ ਗੀਤ, ਪੰਜ ਸੰਦ",
                 "ਗੀਤ, ਰਿਕਾਰਡਿੰਗ ਜਾਂ ਵੀਡੀਓ ਇੱਥੇ ਛੱਡੋ — ਹੇਠਲੀਆਂ ਪੰਜੇ ਟੈਬਾਂ ਉਸੇ ਫਾਈਲ ਤੇ ਕੰਮ ਕਰਦੀਆਂ ਹਨ. ▶ ਨਾਲ ਸੁਣੋ."),
            Step(tab(0, lambda: self.find_b), "🎸 ਕੌਰਡ ਤੇ ਸੁਰ",
                 "ਗੀਤ ਦੇ ਕੌਰਡ, ਸੁਰ (key) ਅਤੇ ਸਰਗਮ ਲੱਭੋ; ਆਪਣੇ ਸੁਰ ਵਿੱਚ ਬਦਲੋ; MIDI / ChordPro ਸੰਭਾਲੋ."),
            Step(tab(1, lambda: self.sync_b), "🎤 ਨਾਲ ਚੱਲਦੇ ਬੋਲ",
                 "ਬੋਲ ਚਿਪਕਾਓ ਅਤੇ ਸਮੇਂ ਨਾਲ ਮਿਲਾਓ — .lrc, subtitles, karaoke ਵੀਡੀਓ."),
            Step(tab(2, lambda: self.tx_b), "✂️ ਲਿਖਤ ਨਾਲ ਕੱਟੋ",
                 "ਰਿਕਾਰਡਿੰਗ ਸ਼ਬਦ-ਸ਼ਬਦ ਲਿਖੀ ਜਾਂਦੀ ਹੈ: ਸ਼ਬਦ ਮਿਟਾਓ ਤਾਂ ਆਵਾਜ਼ ਕੱਟੀ ਜਾਂਦੀ ਹੈ. ਭਰਤੀ ਸ਼ਬਦ, ਦੁਬਾਰਾ ਬੋਲੇ ਵਾਕ, "
                 "✏️ ਗ਼ਲਤ ਸ਼ਬਦ ਠੀਕ, 🎬 Resolve / Premiere ਲਈ ਸੂਚੀ."),
            Step(tab(3, lambda: self.pr_band), "🎧 ਰਿਆਜ਼",
                 "ਚੱਲਦੇ ਗੀਤ ਵਿੱਚ ਰਫ਼ਤਾਰ ਬਦਲੋ (ਸੁਰ ਉਹੀ), ਆਪਣਾ ਸੁਰ, ਹਿੱਸਾ ਵਾਰ-ਵਾਰ. ਇਹ ਪੱਟੀ ਗੀਤ ਦੇ ਹਿੱਸੇ ਦਿਖਾਉਂਦੀ ਹੈ: "
                 "ਦਬਾਓ = ਉੱਥੋਂ, ਖਿੱਚੋ = loop."),
            Step(tab(4, lambda: self.sing.go_b), "🎤 ਸੁਰ ਲਕੀਰ",
                 "ਤਾਨਪੁਰੇ ਨਾਲ ਗਾਓ ਅਤੇ ਆਪਣੀ ਆਵਾਜ਼ ਸਾ-ਰੇ-ਗ ਦੀਆਂ ਲਕੀਰਾਂ ਤੇ ਵੇਖੋ — ਹਰਾ = ਸੁਰ ਤੇ. ਰੋਕਣ ਤੇ ਸਾਰ ਮਿਲਦਾ ਹੈ."),
        ]

    def _need_file(self):
        if not self.path:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਉੱਪਰ ਗੀਤ/ਰਿਕਾਰਡਿੰਗ ਛੱਡੋ · drop a file at the top first")
            return False
        return True

    def _now(self):
        if self.player.native:
            return self.player.pos_sec()
        if self._playing:
            return self._play_off + (time.time() - self._play_t0)
        return self._play_off

    def _play_from(self, t):
        if not self._need_file():
            return
        t = max(0.0, float(t))
        self.practice = None
        self.player.play(self.path, start=t)
        self.player.set_rate(1.0)
        self._play_off, self._play_t0, self._playing = t, time.time(), True
        self.play_b.setText("⏸")
        self.timer.start()

    def _toggle_play(self):
        if not self._need_file():
            return
        if self._playing:
            self._play_off = self._now()
            self.player.pause() if self.player.native else self.player.stop()
            self._playing = False
            self.play_b.setText("▶")
            self.timer.stop()
        elif self.practice:
            self._play_practice(resume=True)
        else:
            self._play_from(self._play_off)

    def _stop(self):
        self._playing, self._play_off = False, 0.0          # ਪਹਿਲਾਂ: ਨਹੀਂ ਤਾਂ stopped-signal ਰਿਆਜ਼ ਮੁੜ ਚਲਾ ਦਿੰਦਾ ਸੀ
        self.player.stop()
        self.play_b.setText("▶")
        self.timer.stop()

    def _stopped(self):
        if self.player.native and not self.player.at_end():
            return                                         # ਫਾਈਲ ਬਦਲੀ / ਰੋਕਿਆ — ਗੀਤ ਮੁੱਕਿਆ ਨਹੀਂ
        if self.practice and self._playing and self.practice.get("live"):
            if self.pr_loop.isChecked():                   # ⚡ ਗੀਤ ਮੁੱਕਿਆ → A ਤੋਂ ਮੁੜ
                self.player.play(None, start=self.loop_a or 0.0)
                self.player.set_rate(self.pr_speed.value() / 100.0)
            else:
                self._playing = False
                self.play_b.setText("▶")
                self.timer.stop()
            return
        if self.practice and self._playing and self.pr_loop.isChecked():
            self._play_practice()                          # 🔁 ਮੁੜ ਸ਼ੁਰੂ
            return
        if self._playing:                                  # ਗੀਤ ਮੁੱਕ ਗਿਆ
            self._playing = False
            self.play_b.setText("▶")
            self.timer.stop()

    def _tick(self):
        t = self._now()
        if self.preview and self.doc:
            for a, b in self._cuts:
                if a <= t < b - 0.02:
                    if self.player.native:
                        self.player.seek(b)
                        self._play_off, self._play_t0 = b, time.time()
                    else:
                        self._play_from(b)
                    t = b
                    break
        if self.practice and self.practice.get("live"):    # ⚡ ਲਾਈਵ: ਸਮਾਂ ਗੀਤ ਦਾ ਹੀ ਹੈ
            if self._playing and self.pr_loop.isChecked() and self.loop_b is not None and t >= self.loop_b:
                self.player.seek(self.loop_a or 0.0)
                t = self.loop_a or 0.0
        elif self.practice:                                # ਹੌਲੀ ਫਾਈਲ ਦਾ ਸਮਾਂ → ਅਸਲ ਗੀਤ ਦਾ ਸਮਾਂ
            pr = self.practice
            if pr.get("dur") and t >= pr["dur"] - 0.05 and self.pr_loop.isChecked():
                self._play_practice()
                return
            t = (pr["a"] or 0.0) + t * pr["speed"]
        self.pr_band.set_pos(t)
        self.time_l.setText(f"{mmss(t)} / {mmss(self.duration)}")
        self._show_chord(t)
        self._show_lyric(t)
        self._show_word(t)

    # ═════════════ 🎸 ਕੌਰਡ ═════════════
    def _tab_chords(self):
        ch, _, _ = _mods()
        w = QWidget()
        L = QVBoxLayout(w)
        r1 = QHBoxLayout()
        self.vocab = _combo([(ch.VOCAB_LABELS["triads"], "triads"), (ch.VOCAB_LABELS["full"], "full")], 12,
                            "ਕਿਹੜੇ ਕੌਰਡ ਲੱਭਣੇ · which chords to look for")
        r1.addWidget(self.vocab)
        self.sa_c = QComboBox()
        self.sa_c.addItem("Sa: ਆਪੇ · auto", None)
        for i, n in enumerate(ch.NOTES_SHARP):
            self.sa_c.addItem(f"Sa = {n}", i)
        self.sa_c.setToolTip("ਸਾ ਕਿਹੜਾ ਸੁਰ ਹੈ (ਹਾਰਮੋਨੀਅਮ ਦਾ ਕਾਲਾ/ਚਿੱਟਾ) — ਆਪੇ: ਤਾਨਪੁਰਾ / Stems ਟੈਬ / key ਤੋਂ")
        _compact(self.sa_c, 8)
        self.sa_c.currentIndexChanged.connect(self._sa_changed)
        r1.addWidget(self.sa_c)
        r1.addWidget(QLabel("ਤਾਲ:"))
        self.bpb = QSpinBox()
        self.bpb.setRange(2, 16)
        self.bpb.setValue(4)
        self.bpb.setToolTip("ਇੱਕ ਤਾਲ-ਖੰਡ (bar) ਵਿੱਚ beats — ਕਹਿਰਵਾ/4-4 = 4, ਦਾਦਰਾ = 3 (ਜਾਂ 6)")
        self.bpb.valueChanged.connect(self._redraw_chords)
        r1.addWidget(self.bpb)
        r1.addWidget(QLabel("ਸੁਰ ਬਦਲੋ:"))
        self.tr = QSpinBox()
        self.tr.setRange(-11, 11)
        self.tr.setPrefix("+")
        self.tr.setToolTip("transpose — ਹੋਰ ਗਾਇਕ ਦੇ ਸੁਰ ਲਈ ਸਾਰੇ ਕੌਰਡ ਉੱਪਰ/ਹੇਠਾਂ")
        self.tr.valueChanged.connect(self._transpose)
        r1.addWidget(self.tr)
        self.find_b = btn("🎸 ਕੌਰਡ ਲੱਭੋ · Find chords", "#F4A848", slot=self.run_chords)
        r1.addWidget(self.find_b)
        r1.addStretch()
        L.addLayout(r1)
        self.key_l = QLabel("ਗੀਤ ਛੱਡੋ, ਫਿਰ '🎸 ਕੌਰਡ ਲੱਭੋ' · drop a song, then press 'Find chords'")
        self.key_l.setWordWrap(True)
        self.key_l.setStyleSheet("color:#e8e8f4;font-size:14px;")
        L.addWidget(self.key_l)
        self.strip = ChordStrip()
        self.strip.seek.connect(self._play_from)
        L.addWidget(self.strip)
        self.now_l = QLabel("")
        self.now_l.setStyleSheet("color:#F4A848;")
        self.now_l.setMinimumHeight(40)
        L.addWidget(self.now_l)
        self.chart = QPlainTextEdit()
        self.chart.setReadOnly(True)
        self.chart.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.chart.setStyleSheet("QPlainTextEdit{background:#080810;color:#d8dcf0;font-family:Menlo,'Courier New',monospace;"
                                 "font-size:13px;border:1px solid #1e1e2e;}")
        self.chart.setPlaceholderText("ਕੌਰਡ chart ਇੱਥੇ — ਹਰ ਤਾਲ-ਖੰਡ ਦੇ ਕੌਰਡ ਅਤੇ ਹੇਠਾਂ ਸਰਗਮ")
        L.addWidget(self.chart, 1)
        r3 = QHBoxLayout()
        for label, fmt, tip in (("📄 Chart", "txt", "ਕੌਰਡ chart (.txt) — ਛਾਪੋ / WhatsApp"),
                                ("🎹 MIDI", "mid", "ਕੌਰਡ track (.mid) — GarageBand / Logic / ਕੋਈ DAW"),
                                ("🏷 .lab", "lab", "ਸਮੇਂ + ਕੌਰਡ (research / ਹੋਰ ਸੰਦ)"),
                                ("{ } JSON", "json", "ਸਾਰਾ ਨਤੀਜਾ")):
            r3.addWidget(btn(label, None, tip=tip, slot=lambda _=False, f=fmt: self._save_chords(f)))
        r3.addWidget(btn("🎤 ਬੋਲਾਂ ਨਾਲ · ChordPro", None, tip="ਕੌਰਡ ਬੋਲਾਂ ਦੇ ਅੰਦਰ (.cho) — ਪਹਿਲਾਂ 🎤 ਟੈਬ ਵਿੱਚ ਬੋਲ ਮਿਲਾਓ",
                         slot=self._save_chordpro))
        r3.addWidget(ibtn("📂", "Finder ਵਿੱਚ", lambda: self._reveal(self.files.get("chords"))))
        r3.addStretch()
        L.addLayout(r3)
        return w

    def run_chords(self):
        if not self._need_file():
            return
        ch, _, _ = _mods()
        self.find_b.setEnabled(False)
        self.run_job(ch.analyze, self.path, vocab=self.vocab.currentData(), sa=self.sa_c.currentData(),
                     beats_per_bar=self.bpb.value(), on_done=self._chords_done,
                     on_fail=lambda m: (self.find_b.setEnabled(True), self.key_l.setText("❌ " + m[:300])),
                     busy="🎸 ਕੌਰਡ ਲੱਭ ਰਿਹਾ ਹਾਂ…")

    def _chords_done(self, r):
        self.find_b.setEnabled(True)
        r["sa_auto"] = [r["sa"], r["sa_from"]]
        self.chords0 = r
        self.tr.blockSignals(True)
        self.tr.setValue(0)
        self.tr.blockSignals(False)
        self.chords = r
        self._redraw_chords()
        self.status.setText(f"✅ {len(r['chords'])} ਕੌਰਡ · {r['key']['name']} · {r['seconds']}s")

    def _sa_changed(self):
        if self.chords0 is None:
            return
        sa = self.sa_c.currentData()
        if sa is not None:
            self.chords0["sa"], self.chords0["sa_from"] = int(sa), "user"
        elif self.chords0.get("sa_auto"):
            self.chords0["sa"], self.chords0["sa_from"] = self.chords0["sa_auto"]
        self._transpose()

    def _transpose(self):
        if self.chords0 is None:
            return
        ch, _, _ = _mods()
        n = self.tr.value()
        self.tr.setPrefix("+" if n >= 0 else "")
        self.chords = ch.transpose(self.chords0, n) if n else self.chords0
        self._redraw_chords()

    def _redraw_chords(self):
        if self.chords is None:
            return
        ch, _, _ = _mods()
        r = self.chords
        r["beats_per_bar"] = self.bpb.value()
        self.rows = ch.describe(r)
        k = r["key"]
        fl = ch.use_flats(k)
        src = {"drone": "ਤਾਨਪੁਰੇ/ਡਰੋਨ ਤੋਂ", "stems": "📥 Stems ਤੋਂ", "key": "key ਤੋਂ", "user": "ਤੁਸੀਂ ਚੁਣਿਆ"}.get(r["sa_from"], "")
        alts = ", ".join(a["name"] for a in k.get("alternatives", [])[:2])
        self.key_l.setText(
            f"<b style='font-size:17px;color:#F4A848'>Key: {ch.key_name(k)}</b> &nbsp;·&nbsp; "
            f"<b>Sa = {ch.note_name(r['sa'], fl)}</b> <span style='color:#8a8fb0'>({src})</span> &nbsp;·&nbsp; "
            + (f"≈ {r['tempo']:.0f} BPM &nbsp;·&nbsp; " if r.get("tempo") else "")
            + f"ਭਰੋਸਾ {k.get('confidence', 0):.0%}"
            + (f" <span style='color:#8a8fb0'>(ਜਾਂ {alts})</span>" if alts else "")
            + (f" &nbsp;·&nbsp; <span style='color:#7fd6ff'>transpose {r['transposed']:+d}</span>" if r.get("transposed") else ""))
        self.strip.set_rows(self.rows, r["duration"])
        self.chart.setPlainText(ch.chart_text(r))
        self._show_chord(self._now())

    def _show_chord(self, t):
        if not self.rows:
            return
        self.strip.set_pos(t)
        cur = next((r for r in self.rows if r["start"] <= t < r["end"]), None)
        nxt = next((r for r in self.rows if r["start"] > t and r["name"] != "N"), None)
        if cur is None and nxt is None:
            self.now_l.setText("")
            return
        s = ""
        if cur is not None:
            s += (f"<span style='font-size:28px;font-weight:bold'>{html.escape(cur['name'])}</span>"
                  f"<span style='color:#c8cbe0'>  {cur['sargam']} · {cur['roman']}</span>")
        if nxt is not None:
            s += (f"<span style='color:#8a8fb0'>   →  ਅਗਲਾ <b>{html.escape(nxt['name'])}</b>"
                  f" {max(0.0, nxt['start'] - t):.1f}s</span>")
        self.now_l.setText(s)

    def _save_chords(self, fmt):
        if self.chords is None:
            self.status.setText("⚠️ ਪਹਿਲਾਂ '🎸 ਕੌਰਡ ਲੱਭੋ'")
            return
        ch, _, _ = _mods()
        files = ch.save_all(self.chords, formats=(fmt,))
        self.files["chords"] = files[fmt]
        dest = save_copy(self, files[fmt])
        self.status.setText(f"✅ {os.path.basename(dest or files[fmt])}")

    def _save_chordpro(self):
        if self.chords is None:
            self.status.setText("⚠️ ਪਹਿਲਾਂ '🎸 ਕੌਰਡ ਲੱਭੋ'")
            return
        if not self.ly or not self.ly.get("lines"):
            self.status.setText("⚠️ ਪਹਿਲਾਂ 🎤 ਟੈਬ ਵਿੱਚ ਬੋਲ ਮਿਲਾਓ — ਫਿਰ ਕੌਰਡ ਬੋਲਾਂ ਦੇ ਅੰਦਰ ਲਿਖੇ ਜਾਣਗੇ")
            self.tabs.setCurrentIndex(1)
            return
        ch, ls, _ = _mods()
        text = ch.chordpro(self.chords, self.ly["lines"], os.path.splitext(os.path.basename(self.path))[0])
        ls.OUT_DIR.mkdir(parents=True, exist_ok=True)
        p = ls.OUT_DIR / f"{ls._slug(os.path.basename(self.path))}_{time.strftime('%Y%m%d-%H%M%S')}.cho"
        p.write_text(text, encoding="utf-8")
        self.files["chords"] = str(p)
        self.chart.setPlainText(text)
        dest = save_copy(self, str(p))
        self.status.setText(f"✅ ChordPro: {os.path.basename(dest or str(p))}")

    # ═════════════ 🎤 ਬੋਲ ═════════════
    def _tab_lyrics(self):
        _, ls, _ = _mods()
        w = QWidget()
        L = QVBoxLayout(w)
        r1 = QHBoxLayout()
        self.ly_lang = _combo(LANGS, 7, "ਗੀਤ ਦੀ ਭਾਸ਼ਾ · language")
        r1.addWidget(self.ly_lang)
        self.ly_eng = _combo(list((v, k) for k, v in ls.ENGINES.items()), 12, "ਸਮਾਂ ਕਿਵੇਂ ਲੱਭਣਾ · how to find the times")
        r1.addWidget(self.ly_eng)
        self.ly_model = _combo(MODELS, 8, "Whisper ਦਾ ਆਕਾਰ — ਵੱਡਾ = ਸਹੀ ਪਰ ਹੌਲੀ (ਪਹਿਲੀ ਵਾਰ download)")
        r1.addWidget(self.ly_model)
        self.ly_voc = QCheckBox("🎤 ਪਹਿਲਾਂ ਆਵਾਜ਼ ਵੱਖ")
        self.ly_voc.setToolTip("ਸੰਗੀਤ ਤੋਂ ਗਾਇਕ ਦੀ ਆਵਾਜ਼ ਵੱਖ ਕਰਕੇ ਸੁਣੋ (Demucs ਹੋਵੇ ਤਾਂ AI) — ਉੱਚੇ ਸੰਗੀਤ ਵਾਲੇ ਗੀਤਾਂ ਲਈ ਵਧੀਆ")
        r1.addWidget(self.ly_voc)
        r1.addStretch()
        L.addLayout(r1)
        r2 = QHBoxLayout()
        self.sync_b = btn("🤖 ਬੋਲ ਮਿਲਾਓ · Sync", "#F4A848", tip="ਬੋਲਾਂ ਦਾ ਸਮਾਂ ਆਪੇ ਲੱਭੋ", slot=self.run_sync)
        r2.addWidget(self.sync_b)
        self.tap_b = btn("👆 ਟੈਪ ਨਾਲ · Tap", None, tip="ਗੀਤ ਚੱਲੇਗਾ: ਹਰ ਲਾਈਨ ਸ਼ੁਰੂ ਹੋਣ ਤੇ Space / ⏎ ਦਬਾਓ", slot=self.start_tap)
        r2.addWidget(self.tap_b)
        r2.addWidget(btn("📝 ਬੋਲ ਨਹੀਂ? ਆਵਾਜ਼ ਤੋਂ", None, tip="ਬੋਲ ਨਹੀਂ ਹਨ: AI ਸੁਣ ਕੇ ਲਿਖੇਗਾ (ਫਿਰ ਠੀਕ ਕਰ ਲਓ)",
                         slot=lambda: self.run_sync(transcribe=True)))
        r2.addWidget(btn("📄 ਖੋਲ੍ਹੋ", None, tip="ਬੋਲ .txt / .lrc / .srt ਤੋਂ", slot=self._open_lyrics))
        r2.addStretch()
        L.addLayout(r2)
        split = QSplitter(Qt.Horizontal)
        self.ly_text = QPlainTextEdit()
        self.ly_text.setPlaceholderText("ਬੋਲ ਇੱਥੇ paste ਕਰੋ — ਹਰ ਲਾਈਨ ਵੱਖਰੀ\npaste the lyrics here, one line per line\n\n"
                                        "[Chorus] ਵਰਗੇ ਨਿਸ਼ਾਨ ਛੱਡ ਦਿੱਤੇ ਜਾਂਦੇ ਹਨ; 'x2' ਲਿਖੋ ਤਾਂ ਲਾਈਨ ਦੋ ਵਾਰ")
        self.ly_text.setStyleSheet("QPlainTextEdit{background:#0b0e1c;color:#e8e8f4;font-size:14px;}")
        split.addWidget(self.ly_text)
        right = QWidget()
        R = QVBoxLayout(right)
        R.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["ਸਮਾਂ", "ਲਾਈਨ · line", "✓"])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setToolTip("ਦੋ ਵਾਰ ਦਬਾਓ: ਸਮਾਂ/ਲਾਈਨ ਬਦਲੋ · ਇੱਕ ਵਾਰ: ਉੱਥੋਂ ਸੁਣੋ")
        self.table.itemChanged.connect(self._table_edited)
        self.table.cellClicked.connect(lambda r, c: c == 2 and self._play_line(r))
        self.table.cellDoubleClicked.connect(lambda r, c: c == 2 and self._play_line(r))
        R.addWidget(self.table, 1)
        rn = QHBoxLayout()
        rn.addWidget(QLabel("ਚੁਣੀ ਲਾਈਨ:"))
        rn.addWidget(ibtn("▶", "ਇਹ ਲਾਈਨ ਸੁਣੋ", lambda: self._play_line(self.table.currentRow())))
        rn.addWidget(ibtn("−", "0.1 s ਪਹਿਲਾਂ", lambda: self._nudge(-0.1)))
        rn.addWidget(ibtn("+", "0.1 s ਬਾਅਦ", lambda: self._nudge(0.1)))
        rn.addWidget(QLabel(" ਸਾਰੀਆਂ:"))
        rn.addWidget(ibtn("−", "ਸਾਰੀਆਂ ਲਾਈਨਾਂ 0.1 s ਪਹਿਲਾਂ", lambda: self._nudge(-0.1, True)))
        rn.addWidget(ibtn("+", "ਸਾਰੀਆਂ ਲਾਈਨਾਂ 0.1 s ਬਾਅਦ", lambda: self._nudge(0.1, True)))
        rn.addStretch()
        R.addLayout(rn)
        split.addWidget(right)
        split.setSizes([330, 600])
        L.addWidget(split, 1)
        self.tap_next = btn("⏎ ਅਗਲੀ ਲਾਈਨ ਸ਼ੁਰੂ · Space", "#00ff88", slot=self.tap)
        self.tap_done = btn("✓ ਬੱਸ", None, slot=self.finish_tap)
        tr = QHBoxLayout()
        tr.addWidget(self.tap_next, 1)
        tr.addWidget(self.tap_done)
        L.addLayout(tr)
        self.tap_next.hide()
        self.tap_done.hide()
        self.karaoke = QLabel("")
        self.karaoke.setAlignment(Qt.AlignCenter)
        self.karaoke.setWordWrap(True)
        self.karaoke.setMinimumHeight(52)
        self.karaoke.setStyleSheet("background:#080810;border-radius:6px;padding:4px;")
        L.addWidget(self.karaoke)
        self.ly_note = QLabel("")
        self.ly_note.setWordWrap(True)
        self.ly_note.setStyleSheet("color:#9aa1c2;font-size:11px;")
        L.addWidget(self.ly_note)
        r3 = QHBoxLayout()
        for label, fmt, tip in (("💾 .lrc", "lrc", "Music players, Spotify-style lyrics, karaoke"),
                                ("✨ ਸ਼ਬਦ .lrc", "elrc", "ਸ਼ਬਦ-ਸ਼ਬਦ ਸਮਾਂ (enhanced LRC)"),
                                ("📄 .srt", "srt", "YouTube / ਵੀਡੀਓ subtitles"), ("🌐 .vtt", "vtt", "ਵੈੱਬ subtitles")):
            r3.addWidget(btn(label, None, tip=tip, slot=lambda _=False, f=fmt: self._save_lyrics(f)))
        r3.addWidget(btn("🎞 ਬੋਲਾਂ ਵਾਲੀ ਵੀਡੀਓ", None, tip="ਗੀਤ + ਸਕਰੀਨ ਤੇ ਬੋਲ (YouTube 1920×1080)", slot=self._lyric_video))
        r3.addWidget(ibtn("📂", "Finder ਵਿੱਚ", lambda: self._reveal(self.files.get("lyrics"))))
        r3.addStretch()
        L.addLayout(r3)
        return w

    def _open_lyrics(self):
        p = pick_open(self, "ਬੋਲ ਦੀ ਫਾਈਲ · lyrics file", "any")
        if p:
            self.load_lyrics_file(p)

    def load_lyrics_file(self, p):
        import media_lab as ml
        _, ls, _ = _mods()
        ext = os.path.splitext(p)[1].lower()
        self.ly = None
        try:
            if ext == ".srt":
                segs = ml.read_srt(p)
                self.ly = {"lines": [{"text": s["text"], "start": s["start"], "end": s["end"]} for s in segs],
                           "mode": "lrc", "note": "ਸਮੇਂ .srt ਵਿੱਚੋਂ", "duration": getattr(self, "duration", 0.0)}
                text = "\n".join(s["text"] for s in segs)
            else:
                text = open(p, encoding="utf-8", errors="ignore").read()
                if ext == ".lrc":
                    d = ls.parse_lrc(text)
                    self.ly = {"lines": d["lines"], "mode": "lrc", "note": "ਸਮੇਂ .lrc ਵਿੱਚੋਂ",
                               "duration": getattr(self, "duration", 0.0)}
                    text = "\n".join(x["text"] for x in d["lines"])
        except Exception as e:
            self.status.setText(f"⚠️ {e}")
            return
        self.ly_text.setPlainText(text)
        self._fill_table()
        self.tabs.setCurrentIndex(1)
        self.status.setText(f"📄 ਬੋਲ: {os.path.basename(p)}")

    def run_sync(self, transcribe=False):
        if not self._need_file():
            return
        _, ls, _ = _mods()
        text = "" if transcribe else self.ly_text.toPlainText()
        if not transcribe and not text.strip():
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਖੱਬੇ ਬੋਲ paste ਕਰੋ (ਜਾਂ '📝 ਬੋਲ ਨਹੀਂ? ਆਵਾਜ਼ ਤੋਂ')")
            return
        eng = self.ly_eng.currentData()
        if transcribe and eng == "none":
            eng = "auto"
        self.sync_b.setEnabled(False)
        self.run_job(ls.sync, self.path, text, lang=self.ly_lang.currentData(), engine=eng,
                     model=self.ly_model.currentData(), vocals_first=self.ly_voc.isChecked(),
                     on_done=self._sync_done, on_fail=lambda m: (self.sync_b.setEnabled(True),
                                                                 self.ly_note.setText("❌ " + m[:400])),
                     busy="🎤 ਬੋਲਾਂ ਦਾ ਸਮਾਂ ਲੱਭ ਰਿਹਾ ਹਾਂ…")

    def _sync_done(self, r):
        self.sync_b.setEnabled(True)
        self.ly = r
        if r.get("mode") == "transcribed":
            self.ly_text.setPlainText("\n".join(x["text"] for x in r["lines"]))
        self._fill_table()
        self.status.setText(f"✅ {len(r['lines'])} ਲਾਈਨਾਂ ({r.get('mode')})")

    def _fill_table(self):
        self.table.blockSignals(True)
        lines = (self.ly or {}).get("lines") or []
        self.table.setRowCount(len(lines))
        for i, ln in enumerate(lines):
            it = QTableWidgetItem(mmss(ln.get("start", 0), cs=True))
            it.setForeground(QColor("#7fd6ff"))
            self.table.setItem(i, 0, it)
            self.table.setItem(i, 1, QTableWidgetItem(ln["text"]))
            c = ln.get("conf")
            ok = QTableWidgetItem("▶ " + ("✓" if (c or 0) >= 0.6 else ("~" if (c or 0) > 0 else "?")))
            ok.setFlags(ok.flags() & ~Qt.ItemIsEditable)
            ok.setToolTip(f"ਸੁਣ ਕੇ ਮਿਲੇ ਸ਼ਬਦ: {c:.0%}" if c is not None else "")
            self.table.setItem(i, 2, ok)
        self.table.blockSignals(False)
        r = self.ly or {}
        self.ly_note.setText(("ℹ️ " + r.get("note", "")) if r.get("note") else "")

    def _table_edited(self, it):
        if not self.ly:
            return
        i = it.row()
        ln = self.ly["lines"][i]
        if it.column() == 0:
            try:
                t = parse_mmss(it.text())
            except ValueError:
                self._fill_table()
                return
            _, ls, _ = _mods()
            ls.shift(self.ly["lines"], t - ln["start"], i)
            ln["conf"] = 1.0
        elif it.column() == 1:
            ln["text"] = it.text()
            ln.pop("words", None)
        self._fill_table()

    def _play_line(self, i):
        if self.ly and 0 <= i < len(self.ly["lines"]):
            self._play_from(max(0.0, self.ly["lines"][i]["start"] - 0.3))

    def _nudge(self, d, all_lines=False):
        if not self.ly:
            return
        _, ls, _ = _mods()
        i = self.table.currentRow()
        if all_lines:
            ls.shift(self.ly["lines"], d)
        elif 0 <= i < len(self.ly["lines"]):
            ls.shift(self.ly["lines"], d, i)
        self._fill_table()
        if i >= 0:
            self.table.selectRow(i)

    def start_tap(self):
        if not self._need_file():
            return
        _, ls, _ = _mods()
        lines = ls.parse_lyrics(self.ly_text.toPlainText())
        if not lines:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਖੱਬੇ ਬੋਲ paste ਕਰੋ")
            return
        self.ly = {"lines": [{"text": x["text"], "start": 0.0, "end": 0.0, "conf": 0.0} for x in lines], "mode": "tap",
                   "note": "👆 ਹਰ ਲਾਈਨ ਸ਼ੁਰੂ ਹੋਣ ਤੇ Space / ⏎ — ਗ਼ਲਤੀ ਹੋਵੇ ਤਾਂ ਬਾਅਦ ਵਿੱਚ ਸਮਾਂ ਬਦਲ ਲਓ",
                   "duration": self.duration, "source": self.path}
        self.taps = []
        self._fill_table()
        self.tap_next.show()
        self.tap_done.show()
        self.tap_next.setFocus()
        self._play_from(0.0)
        self._tap_label()

    def tap(self):
        if self.taps is None or not self.ly:
            return
        if len(self.taps) < len(self.ly["lines"]):
            t = round(self._now(), 2)
            self.taps.append(t)
            i = len(self.taps) - 1
            self.ly["lines"][i]["start"] = t
            self.table.blockSignals(True)
            self.table.item(i, 0).setText(mmss(t, cs=True))
            self.table.blockSignals(False)
            self.table.selectRow(min(i + 1, len(self.ly["lines"]) - 1))
        self._tap_label()
        if len(self.taps) >= len(self.ly["lines"]):
            self.finish_tap()

    def _tap_label(self):
        n = len(self.taps or [])
        lines = self.ly["lines"] if self.ly else []
        nxt = lines[n]["text"] if n < len(lines) else ""
        self.tap_next.setText(f"⏎ ({n + 1}/{len(lines)}) ਸ਼ੁਰੂ: {nxt[:40]} · Space" if nxt else "✓")

    def finish_tap(self):
        _, ls, _ = _mods()
        if self.taps is not None and self.ly:
            self.ly["lines"] = ls.apply_taps(self.ly["lines"], self.taps, self.duration or (self._now() + 5))
            self.ly["note"] = f"👆 {len(self.taps)} ਲਾਈਨਾਂ ਟੈਪ ਨਾਲ" + \
                ("" if len(self.taps) >= len(self.ly["lines"]) else " · ਬਾਕੀ ਅੰਦਾਜ਼ਨ")
        self.taps = None
        self.tap_next.hide()
        self.tap_done.hide()
        self._fill_table()

    def _show_lyric(self, t):
        lines = (self.ly or {}).get("lines") or []
        if not lines or self.taps is not None:
            return
        i = max((k for k, ln in enumerate(lines) if ln.get("start", 0) <= t), default=-1)
        prev = html.escape(lines[i - 1]["text"]) if i >= 1 else ""
        cur = html.escape(lines[i]["text"]) if i >= 0 else ""
        nxt = html.escape(lines[i + 1]["text"]) if i + 1 < len(lines) else ""
        self.karaoke.setText(f"<div style='color:#5a5f80;font-size:11px'>{prev}</div>"
                             f"<div style='color:#F4A848;font-size:19px;font-weight:bold'>{cur}</div>"
                             f"<div style='color:#8a8fb0;font-size:12px'>{nxt}</div>")
        if i >= 0 and self.table.currentRow() != i and self.tabs.currentIndex() == 1:
            self.table.blockSignals(True)
            self.table.selectRow(i)
            self.table.blockSignals(False)

    def _lyrics_ready(self):
        if not self.ly or not self.ly.get("lines"):
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਬੋਲ ਮਿਲਾਓ (🤖 / 👆)")
            return False
        return True

    def _save_lyrics(self, fmt):
        if not self._lyrics_ready():
            return
        _, ls, _ = _mods()
        title = os.path.splitext(os.path.basename(self.path or "song"))[0]
        self.ly.setdefault("source", self.path or "")
        self.ly.setdefault("duration", self.duration)
        files = ls.save(self.ly, title=title, formats=(fmt,))
        if fmt not in files:
            self.status.setText("⚠️ ਸ਼ਬਦ-ਸ਼ਬਦ ਸਮਾਂ ਨਹੀਂ (ਟੈਪ / .lrc) — ਸਾਦੀ .lrc ਵਰਤੋ")
            return
        self.files["lyrics"] = files[fmt]
        dest = save_copy(self, files[fmt])
        self.status.setText(f"✅ {os.path.basename(dest or files[fmt])}")

    def _lyric_video(self):
        if not self._need_file() or not self._lyrics_ready():
            return
        _, ls, _ = _mods()
        title = os.path.splitext(os.path.basename(self.path))[0]
        self.run_job(ls.lyric_video, self.ly, self.path, title=title,
                     on_done=lambda p: (self.files.__setitem__("lyrics", p),
                                        self.status.setText(f"✅ ਵੀਡੀਓ: {os.path.basename(p)}"), open_path(p)),
                     busy="🎞 ਬੋਲਾਂ ਵਾਲੀ ਵੀਡੀਓ ਬਣ ਰਹੀ ਹੈ…")

    # ═════════════ ✂️ ਲਿਖਤ ਨਾਲ ਕੱਟੋ ═════════════
    def _tab_edit(self):
        _, ls, _ = _mods()
        w = QWidget()
        L = QVBoxLayout(w)
        r1 = QHBoxLayout()
        self.ed_lang = _combo(LANGS, 7, "ਬੋਲੀ ਦੀ ਭਾਸ਼ਾ")
        r1.addWidget(self.ed_lang)
        self.ed_eng = _combo([(v, k) for k, v in ls.ENGINES.items() if k != "none"], 12,
                             "Whisper = ਹਰ ਸ਼ਬਦ ਦਾ ਅਸਲ ਸਮਾਂ (ਕੱਟਣ ਲਈ ਵਧੀਆ)")
        r1.addWidget(self.ed_eng)
        self.ed_model = _combo(MODELS, 8)
        r1.addWidget(self.ed_model)
        self.tx_b = btn("📝 ਲਿਖਤ ਬਣਾਓ · Transcribe", "#F4A848", slot=self.run_transcribe)
        r1.addWidget(self.tx_b)
        r1.addWidget(ibtn("🔄", "ਦੁਬਾਰਾ ਸੁਣੋ (ਪਿਛਲਾ ਸੰਪਾਦਨ ਛੱਡੋ) · start over", self._edit_restart))
        r1.addStretch()
        L.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(btn("✂ ਹਟਾਓ · Del", "#ff6b6b", tip="ਚੁਣੇ ਸ਼ਬਦ ਹਟਾਓ (Delete)", slot=lambda: self._mark(True)))
        r2.addWidget(btn("↩ ਰੱਖੋ", None, tip="ਚੁਣੇ ਸ਼ਬਦ ਵਾਪਸ (Shift+Delete)", slot=lambda: self._mark(False)))
        r2.addWidget(ibtn("⎌", "ਪਿੱਛੇ · undo (⌘Z)", self._undo))
        r2.addWidget(btn("🧹 ਅ/ਉਂ/um", None, tip="ਭਰਤੀ ਦੀਆਂ ਆਵਾਜ਼ਾਂ ਹਟਾਓ (ਹਰ ਇੱਕ ਵੇਖ ਕੇ ਮੋੜ ਸਕਦੇ ਹੋ)",
                         slot=self._fillers))
        r2.addWidget(btn("🔁 ਦੁਹਰਾਅ", None, tip="'ਮੈਂ ਮੈਂ ਮੈਂ' ਵਰਗਾ ਦੁਹਰਾਅ ਹਟਾਓ", slot=self._repeats))
        r2.addWidget(btn("♻️ ਦੁਬਾਰਾ ਬੋਲਿਆ", None, tip="ਜੋ ਵਾਕ ਦੁਬਾਰਾ ਬੋਲਿਆ ਗਿਆ, ਉਸਦਾ ਪਹਿਲਾ ਰੂਪ ਹਟਾਓ — ਆਖ਼ਰੀ (ਪੂਰਾ) ਰਹਿੰਦਾ ਹੈ",
                         slot=self._retakes))
        r2.addWidget(btn("✏️ ਠੀਕ ਕਰੋ", None, tip="ਗ਼ਲਤ ਸੁਣਿਆ ਸ਼ਬਦ ਠੀਕ ਕਰੋ — ਸਿਰਫ਼ ਲਿਖਤ, ਆਵਾਜ਼ ਨਹੀਂ ਬਦਲਦੀ (F2 / Enter)",
                         slot=self._correct))
        self.pause_cb = QCheckBox("⏸ ਚੁੱਪ >")
        self.pause_cb.setToolTip("ਇਸ ਤੋਂ ਲੰਬੀਆਂ ਚੁੱਪਾਂ ਛੋਟੀਆਂ ਕਰੋ (0.35 s ਰਹਿੰਦੀ ਹੈ)")
        self.pause_cb.toggled.connect(self._edit_stats)
        r2.addWidget(self.pause_cb)
        self.pause_s = QDoubleSpinBox()
        self.pause_s.setRange(0.4, 10.0)
        self.pause_s.setSingleStep(0.1)
        self.pause_s.setValue(1.0)
        self.pause_s.setSuffix(" s")
        self.pause_s.valueChanged.connect(self._edit_stats)
        r2.addWidget(self.pause_s)
        self.find_e = QLineEdit()
        self.find_e.setPlaceholderText("🔍 ਲੱਭੋ · find")
        self.find_e.setMaximumWidth(130)
        self.find_e.returnPressed.connect(self._find)
        r2.addWidget(self.find_e)
        r2.addStretch()
        L.addLayout(r2)
        self.words = WordView()
        self.words.deleteRequested.connect(self._mark)
        self.words.wordClicked.connect(self._word_clicked)
        self.words.correctRequested.connect(self._correct)
        L.addWidget(self.words, 1)
        und = QShortcut(QKeySequence.Undo, self.words)
        und.setContext(Qt.WidgetWithChildrenShortcut)
        und.activated.connect(self._undo)
        self.ed_stats = QLabel("")
        self.ed_stats.setWordWrap(True)
        self.ed_stats.setStyleSheet("color:#c8cbe0;")
        L.addWidget(self.ed_stats)
        r3 = QHBoxLayout()
        self.prev_b = btn("▶ ਕੱਟਾਂ ਸਮੇਤ ਸੁਣੋ · Preview", None, tip="ਹਟਾਏ ਹਿੱਸੇ ਛੱਡ ਕੇ ਸੁਣੋ (ਫਾਈਲ ਨਹੀਂ ਬਣਦੀ)",
                          slot=self._preview)
        r3.addWidget(self.prev_b)
        self.render_b = btn("💾 ਨਵੀਂ ਫਾਈਲ ਬਣਾਓ · Make file", "#00ff88", slot=self.run_render)
        r3.addWidget(self.render_b)
        self.out_play = ibtn("▶", "ਨਵੀਂ ਫਾਈਲ ਚਲਾਓ", lambda: self.edit_out and open_path(self.edit_out["file"]))
        r3.addWidget(self.out_play)
        self.out_dl = btn("⬇ ਡਾਊਨਲੋਡ", None, slot=lambda: self.edit_out and save_copy(self, self.edit_out["file"]))
        try:
            from drop_router import drag_out
            drag_out(self.out_dl, lambda: self.edit_out and self.edit_out["file"])
        except Exception:
            pass
        r3.addWidget(self.out_dl)
        r3.addWidget(btn("📄 .srt", None, tip="ਨਵੇਂ subtitles (ਕੱਟਾਂ ਮੁਤਾਬਕ)",
                         slot=lambda: self.edit_out and save_copy(self, self.edit_out["srt"])))
        r3.addWidget(btn("📝 .txt", None, tip="ਸੰਪਾਦਿਤ ਲਿਖਤ", slot=lambda: self.edit_out and save_copy(self, self.edit_out["txt"])))
        r3.addWidget(ibtn("📂", "Finder ਵਿੱਚ", lambda: self.edit_out and reveal(self.edit_out["file"])))
        self.pro_b = btn("🎬 Resolve / Premiere", None,
                         tip="ਕੱਟਾਂ ਦੀ ਸੂਚੀ ਅਸਲ ਫਾਈਲ ਉੱਤੇ — .otio (DaVinci Resolve: File → Import → Timeline) ਅਤੇ "
                             ".edl (Premiere / Resolve / Avid) + .vtt subtitles. ਉੱਥੇ ਹਰ ਕੱਟ ਅਜੇ ਵੀ ਛੋਟਾ-ਵੱਡਾ ਹੋ ਸਕਦਾ ਹੈ. "
                             "ਆਵਾਜ਼ ਨਹੀਂ ਬਣਦੀ — ਸਕਿੰਟਾਂ ਵਿੱਚ.", slot=self._export_editors)
        r3.addWidget(self.pro_b)
        r3.addStretch()
        L.addLayout(r3)
        self._cuts = []
        self.pro_out = None
        return w

    def run_transcribe(self):
        if not self._need_file():
            return
        _, _, te = _mods()
        self.tx_b.setEnabled(False)
        self.run_job(te.transcribe, self.path, lang=self.ed_lang.currentData(), engine=self.ed_eng.currentData(),
                     model=self.ed_model.currentData(), on_done=self._edit_loaded,
                     on_fail=lambda m: (self.tx_b.setEnabled(True), self.ed_stats.setText("❌ " + m[:400])),
                     busy="📝 ਸ਼ਬਦ-ਸ਼ਬਦ ਲਿਖਤ ਬਣ ਰਹੀ ਹੈ…")

    def _edit_loaded(self, doc):
        self.tx_b.setEnabled(True)
        self.doc = doc
        self.undo = []
        if doc.get("pause_max"):
            self.pause_cb.setChecked(True)
            self.pause_s.setValue(float(doc["pause_max"]))
        self.words.set_words(doc["words"])
        self._edit_stats()
        est = " · ⚠️ ਸ਼ਬਦਾਂ ਦਾ ਸਮਾਂ ਅੰਦਾਜ਼ਨ (IndicConformer) — ਕੱਟ ਥੋੜ੍ਹੇ ਖਿਸਕ ਸਕਦੇ ਹਨ" if doc.get("estimated") else ""
        self.status.setText(f"✅ {len(doc['words'])} ਸ਼ਬਦ ({doc.get('engine', '')}){est}")

    def _edit_restart(self):
        if not self.path:
            return
        _, _, te = _mods()
        te.forget_doc(self.path)
        self.run_transcribe()

    def _pause_max(self):
        return self.pause_s.value() if self.pause_cb.isChecked() else None

    def _edit_stats(self, *_):
        if not getattr(self, "doc", None):
            self.ed_stats.setText("ਫਾਈਲ ਛੱਡੋ → '📝 ਲਿਖਤ ਬਣਾਓ' → ਸ਼ਬਦ ਚੁਣ ਕੇ Delete · drop a file → Transcribe → "
                                  "select words, press Delete")
            self._cuts = []
            return
        _, _, te = _mods()
        st = te.stats(self.doc, pause_max=self._pause_max())
        self._cuts = te.cuts(self.doc, pause_max=self._pause_max())
        self.ed_stats.setText(
            f"✂️ <b>{st['words_removed']}</b> ਸ਼ਬਦ ਹਟਣਗੇ · {st['cuts']} ਕੱਟ · <b>{st['removed_s']:.1f} s</b> ਘੱਟ → "
            f"ਨਵੀਂ ਲੰਬਾਈ <b>{mmss(st['new_duration'])}</b> (ਪਹਿਲਾਂ {mmss(st['duration'])})")

    def _mark(self, deleted=True):
        if not self.doc:
            return
        _, _, te = _mods()
        idx = self.words.selected()
        if not idx:
            return
        self.undo.append([(i, self.doc["words"][i]["del"]) for i in idx])
        te.set_deleted(self.doc, idx, deleted)
        self.words.refresh(idx)
        te.save_doc(self.doc)
        self._edit_stats()

    def _bulk(self, fn):
        if not self.doc:
            self.status.setText("⚠️ ਪਹਿਲਾਂ '📝 ਲਿਖਤ ਬਣਾਓ'")
            return 0
        _, _, te = _mods()
        before = [w["del"] for w in self.doc["words"]]
        n = fn(self.doc)
        changed = [i for i, (b, w) in enumerate(zip(before, self.doc["words"])) if b != w["del"]]
        if changed:
            self.undo.append([(i, before[i]) for i in changed])
        self.words.refresh()
        te.save_doc(self.doc)
        self._edit_stats()
        return n

    def _fillers(self):
        _, _, te = _mods()
        n = self._bulk(te.mark_fillers)
        self.status.setText(f"🧹 {n} ਭਰਤੀ ਸ਼ਬਦ ਹਟਾਏ (ਸੰਤਰੀ ਨਿਸ਼ਾਨ — ↩ ਨਾਲ ਮੋੜੋ)")

    def _repeats(self):
        _, _, te = _mods()
        n = self._bulk(te.mark_repeats)
        self.status.setText(f"🔁 {n} ਦੁਹਰਾਏ ਸ਼ਬਦ ਹਟਾਏ")

    def _retakes(self):
        _, _, te = _mods()
        n = self._bulk(te.mark_retakes)
        self.status.setText(f"♻️ {n} ਸ਼ਬਦ ਹਟਾਏ — ਦੁਬਾਰਾ ਬੋਲੇ ਵਾਕਾਂ ਦਾ ਪਹਿਲਾ ਰੂਪ (ਆਖ਼ਰੀ ਰੱਖਿਆ)")

    def _undo(self):
        if not self.doc or not self.undo:
            return
        _, _, te = _mods()
        last = self.undo.pop()
        if isinstance(last, dict):                                  # ✏️ ਠੀਕ ਕਰਨ ਤੋਂ ਪਹਿਲਾਂ ਦੀ ਪੂਰੀ ਲਿਖਤ
            self.doc["words"] = last["words"]
            self.doc["corrections"] = last["corrections"]
            self.words.set_words(self.doc["words"])
        else:
            for i, was in last:
                self.doc["words"][i]["del"] = was
            self.words.refresh([i for i, _ in last])
        te.save_doc(self.doc)
        self._edit_stats()

    def _correct(self):
        """✏️ Fix the text of the selected words (F2 / Enter) — the audio is not touched."""
        if not getattr(self, "doc", None):
            self.status.setText("⚠️ ਪਹਿਲਾਂ '📝 ਲਿਖਤ ਬਣਾਓ'")
            return
        _, _, te = _mods()
        idx = self.words.selected()
        if not idx:
            self.status.setText("✏️ ਪਹਿਲਾਂ ਸ਼ਬਦ ਚੁਣੋ · select the words to fix")
            return
        W = self.doc["words"]
        old = " ".join(W[i]["word"] for i in idx if not W[i].get("blank"))
        dlg = CorrectDialog(self, old, max(1, len(te.find(self.doc, old))) if old else 1)
        if dlg.exec() != QDialog.Accepted:
            return
        self._apply_correction(idx, dlg.edit.text(), dlg.everywhere.isChecked())

    def _apply_correction(self, idx, text, everywhere=False):
        import copy
        _, _, te = _mods()
        W = self.doc["words"]
        old = " ".join(W[i]["word"] for i in idx if not W[i].get("blank"))
        if text.split() == old.split():
            return 0
        self.undo.append({"words": copy.deepcopy(W), "corrections": copy.deepcopy(self.doc.get("corrections", []))})
        if everywhere and old:
            n = te.correct_all(self.doc, old, text)
            sel = None
        else:
            a, b = te.correct(self.doc, idx[0], idx[-1], text)
            n, sel = 1, list(range(a, b + 1))
        bar = self.words.verticalScrollBar().value()
        self.words.set_words(self.doc["words"])
        self.words.verticalScrollBar().setValue(bar)
        if sel:
            self.words.select_words(sel)
        te.save_doc(self.doc)
        self._edit_stats()
        self.status.setText(f"✏️ '{old}' → '{text.strip() or '…'}'" + (f" · {n} ਥਾਂ" if n > 1 else "") +
                            " — ਸਿਰਫ਼ ਲਿਖਤ ਬਦਲੀ, ਆਵਾਜ਼ ਉਹੀ (⌘Z ਨਾਲ ਮੋੜੋ)")
        return n

    def _find(self):
        if not self.doc:
            return
        _, _, te = _mods()
        hits = te.find(self.doc, self.find_e.text())
        if not hits:
            self.status.setText("🔍 ਨਹੀਂ ਮਿਲਿਆ")
            return
        cur = self.words.textCursor().selectionEnd()
        nxt = next((h for h in hits if self.words.spans[h[0]][0] >= cur), hits[0])
        self.words.select_words(nxt)
        self.status.setText(f"🔍 {len(hits)} ਵਾਰ ਮਿਲਿਆ — Delete ਨਾਲ ਹਟਾਓ, ⏎ ਅਗਲਾ")

    def _word_clicked(self, i):
        if self.doc:
            self._play_from(max(0.0, self.doc["words"][i]["start"] - 0.2))

    def _show_word(self, t):
        if not self.doc or self.tabs.currentIndex() != 2:
            return
        W = self.doc["words"]
        i = next((k for k, w in enumerate(W) if w["start"] <= t < w["end"] + 0.05), None)
        self.words.highlight(i)

    def _preview(self):
        if not self.doc:
            self.status.setText("⚠️ ਪਹਿਲਾਂ '📝 ਲਿਖਤ ਬਣਾਓ'")
            return
        self._edit_stats()
        self.preview = not (self.preview and self._playing)
        if self.preview:
            self.prev_b.setText("⏸ ਰੋਕੋ · Stop preview")
            self._play_from(0.0)
        else:
            self.prev_b.setText("▶ ਕੱਟਾਂ ਸਮੇਤ ਸੁਣੋ · Preview")
            self._toggle_play() if self._playing else None

    def run_render(self):
        if not self.doc:
            self.status.setText("⚠️ ਪਹਿਲਾਂ '📝 ਲਿਖਤ ਬਣਾਓ'")
            return
        _, _, te = _mods()
        self.render_b.setEnabled(False)
        self.run_job(te.render, self.doc, pause_max=self._pause_max(), on_done=self._rendered,
                     on_fail=lambda m: (self.render_b.setEnabled(True), self.ed_stats.setText("❌ " + m[:400])),
                     busy="✂️ ਨਵੀਂ ਫਾਈਲ ਬਣ ਰਹੀ ਹੈ…")

    def _rendered(self, r):
        self.render_b.setEnabled(True)
        self.edit_out = r
        self.files["edit"] = r["file"]
        st = r["stats"]
        pro = " · 🎬 .otio/.edl ਵੀ ਨਾਲ" if r.get("otio") else ""
        self.status.setText(f"✅ {os.path.basename(r['file'])} · {st['removed_s']:.1f} s ਹਟੇ · "
                            f"ਨਵੀਂ ਲੰਬਾਈ {mmss(st['new_duration'])} (ਅਸਲ ਫਾਈਲ ਉਵੇਂ ਹੀ ਹੈ){pro}")

    def _export_editors(self):
        """🎬 Cut list for DaVinci Resolve / Premiere / Avid — on the original file, nothing rendered."""
        if not getattr(self, "doc", None):
            self.status.setText("⚠️ ਪਹਿਲਾਂ '📝 ਲਿਖਤ ਬਣਾਓ'")
            return None
        _, _, te = _mods()
        try:
            r = te.export_editors(self.doc, pause_max=self._pause_max())
        except Exception as e:
            self.status.setText(f"❌ {e}")
            return None
        self.pro_out = r
        self.status.setText(f"🎬 {os.path.basename(r['otio'])} + .edl + .vtt ({r['fps']:g} fps) — Resolve: File → "
                            "Import → Timeline → .otio · Premiere: File → Import → .edl")
        reveal(r["otio"])
        return r

    # ═════════════ 🎧 ਰਿਆਜ਼ ═════════════
    def _tab_practice(self):
        w = QWidget()
        L = QVBoxLayout(w)
        intro = QLabel("ਗੀਤ ਨਾਲ ਰਿਆਜ਼: ਹੌਲੀ ਕਰੋ (ਸੁਰ ਉਹੀ ਰਹਿੰਦਾ ਹੈ), ਆਪਣੇ ਸੁਰ ਵਿੱਚ ਲਿਆਓ, ਇੱਕ ਹਿੱਸਾ ਵਾਰ-ਵਾਰ ਚਲਾਓ, ਨਾਲ ਤਾਲ ਦੀ "
                       "click · practise with any song: slower, your key, loop a part, click track")
        intro.setWordWrap(True)
        intro.setStyleSheet("color:#9aa1c2;")
        L.addWidget(intro)
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("🐢 ਰਫ਼ਤਾਰ:"))
        self.pr_speed = QSlider(Qt.Horizontal)
        self.pr_speed.setRange(50, 150)
        self.pr_speed.setSingleStep(5)
        self.pr_speed.setPageStep(10)
        self.pr_speed.setValue(100)
        self.pr_speed.setMinimumWidth(200)
        self.pr_speed_l = QLabel("100%")
        self.pr_speed_l.setMinimumWidth(44)
        self.pr_speed.valueChanged.connect(lambda v: self.pr_speed_l.setText(f"{v}%"))
        self.pr_speed.valueChanged.connect(self._speed_live)
        r1.addWidget(self.pr_speed, 1)
        r1.addWidget(self.pr_speed_l)
        for v in (50, 75, 100):
            r1.addWidget(btn(f"{v}%", None, slot=lambda _=False, v=v: self.pr_speed.setValue(v)))
        r1.addSpacing(12)
        r1.addWidget(QLabel("🎵 ਸੁਰ:"))
        self.pr_semi = QSpinBox()
        self.pr_semi.setRange(-12, 12)
        self.pr_semi.setSuffix(" ਸੁਰ")
        self.pr_semi.setToolTip("ਅੱਧੇ ਸੁਰ (semitones) ਉੱਪਰ/ਹੇਠਾਂ — ਗਾਇਕ ਦੀ ਆਪਣੀ ਸਾ")
        self.pr_semi.valueChanged.connect(self._pr_semi_changed)
        r1.addWidget(self.pr_semi)
        self.pr_follow = QCheckBox("🎸 ਕੌਰਡ ਵੀ")
        self.pr_follow.setChecked(True)
        self.pr_follow.setToolTip("ਕੌਰਡ ਟੈਬ ਦੇ ਨਾਮ ਵੀ ਉਸੇ ਸੁਰ ਵਿੱਚ (transpose)")
        r1.addWidget(self.pr_follow)
        L.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("🔁 ਹਿੱਸਾ:"))
        r2.addWidget(btn("A ⇤ ਹੁਣ", None, tip="ਚੱਲਦੇ ਗੀਤ ਦਾ ਹੁਣ ਵਾਲਾ ਸਮਾਂ = ਸ਼ੁਰੂ", slot=lambda: self._set_ab("a")))
        r2.addWidget(btn("B ⇥ ਹੁਣ", None, tip="ਹੁਣ ਵਾਲਾ ਸਮਾਂ = ਅੰਤ", slot=lambda: self._set_ab("b")))
        r2.addWidget(ibtn("✕", "ਸਾਰਾ ਗੀਤ · whole song", lambda: self._set_ab(None)))
        self.pr_ab = QLabel("ਸਾਰਾ ਗੀਤ")
        self.pr_ab.setStyleSheet("color:#7fd6ff;")
        r2.addWidget(self.pr_ab)
        self.pr_loop = QCheckBox("ਵਾਰ-ਵਾਰ · loop")
        self.pr_loop.setChecked(True)
        r2.addWidget(self.pr_loop)
        r2.addSpacing(12)
        self.pr_click = QCheckBox("🥁 click (ਤਾਲ)")
        self.pr_click.setToolTip("ਗੀਤ ਦੀਆਂ ਆਪਣੀਆਂ beats ਤੇ metronome — ਪਹਿਲੀ beat ਉੱਚੀ")
        self.pr_click.toggled.connect(lambda _=False: self._rebase_soon())
        r2.addWidget(self.pr_click)
        r2.addStretch()
        L.addLayout(r2)
        r3 = QHBoxLayout()
        self.pr_sec_b = btn("🧩 ਗੀਤ ਦੇ ਹਿੱਸੇ ਲੱਭੋ", None, tip="ਮਿਲਦੇ-ਜੁਲਦੇ ਹਿੱਸਿਆਂ ਨੂੰ ਇੱਕੋ ਅੱਖਰ (A B A B …) — ਦਬਾ ਕੇ loop ਕਰੋ",
                            slot=self.run_sections)
        r3.addWidget(self.pr_sec_b)
        self.pr_chips = QHBoxLayout()
        self.pr_chips.setSpacing(4)
        r3.addLayout(self.pr_chips, 1)
        L.addLayout(r3)
        self.pr_band = PartsBar()
        self.pr_band.seek.connect(self._band_seek)
        self.pr_band.loopChosen.connect(self._band_loop)
        self.pr_band.partChosen.connect(lambda i: 0 <= i < len(self.sections) and self._pick_section(self.sections[i]))
        L.addWidget(self.pr_band)
        r4 = QHBoxLayout()
        self.pr_go = btn("▶ ਇਸ ਤਰ੍ਹਾਂ ਚਲਾਓ · Play practice", "#00ff88", slot=self.run_practice)
        r4.addWidget(self.pr_go)
        r4.addWidget(btn("💾 ਸੰਭਾਲੋ", None, tip="ਰਿਆਜ਼ ਵਾਲੀ ਫਾਈਲ (wav) — ਹੁਣ ਵਾਲੀ ਰਫ਼ਤਾਰ, ਸੁਰ, ਹਿੱਸਾ ਤੇ click ਨਾਲ",
                         slot=self._save_practice))
        r4.addWidget(ibtn("📂", "Finder ਵਿੱਚ", lambda: self._reveal(self.files.get("practice"))))
        self.pr_mode = QLabel()
        self.pr_mode.setStyleSheet("color:#9aa1c2;font-size:11px;")
        r4.addWidget(self.pr_mode)
        r4.addStretch()
        L.addLayout(r4)
        self._rebase_t = QTimer(self)
        self._rebase_t.setSingleShot(True)
        self._rebase_t.setInterval(500)
        self._rebase_t.timeout.connect(self._rebase_live)
        self.pr_info = QLabel("")
        self.pr_info.setWordWrap(True)
        self.pr_info.setStyleSheet("color:#c8cbe0;")
        L.addWidget(self.pr_info)
        L.addStretch(1)
        return w

    def _pr_semi_changed(self, n):
        if self.pr_follow.isChecked() and self.chords0 is not None:
            self.tr.setValue(int(n))
        self._rebase_soon()

    def _tab_changed(self, i):
        if i == 3:
            self.pr_mode.setText("⚡ ਲਾਈਵ: ਰਫ਼ਤਾਰ ਚੱਲਦੇ ਗੀਤ ਵਿੱਚ ਹੀ ਬਦਲਦੀ ਹੈ (ਸੁਰ ਉਹੀ ਰਹਿੰਦਾ ਹੈ)"
                                 if self.player.live_speed_ok() else
                                 "ਇਸ ਕੰਪਿਊਟਰ ਤੇ ਲਾਈਵ ਰਫ਼ਤਾਰ ਨਹੀਂ — ਪਹਿਲਾਂ ਫਾਈਲ ਬਣਦੀ ਹੈ (ਕੁਝ ਸਕਿੰਟ)")
            self._ensure_envelope()

    def _ensure_envelope(self):
        """〰 The song's shape for the parts bar (once per song, in the background)."""
        if not self.path or self._env_for == self.path:
            return
        import practice as prc
        self._env_for = self.path
        want = self.path
        self.run_job(prc.envelope, self.path,
                     on_done=lambda env: want == self.path and self.pr_band.set_song(self.duration, env),
                     on_fail=lambda m: None, busy="〰 ਗੀਤ ਦੀ ਸ਼ਕਲ…")

    def _song_now(self):
        """Where in the SONG we are (a rendered practice file runs on its own clock)."""
        t = self._now()
        if self.practice and not self.practice.get("live"):
            t = (self.practice["a"] or 0) + t * self.practice["speed"]
        return t

    def _clear_chips(self):
        while self.pr_chips.count():
            it = self.pr_chips.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()

    def _ab_text(self):
        a, b = self.loop_a, self.loop_b
        return ("ਸਾਰਾ ਗੀਤ" if a is None and b is None else
                f"{mmss(a or 0, True)} → {mmss(b, True) if b is not None else 'ਅੰਤ'}")

    def _band_seek(self, t):
        if self.practice and self.practice.get("live"):
            self.player.seek(t)
            self._play_off = t
        elif self.practice:                                # ਬਣੀ ਹੋਈ ਫਾਈਲ: ਉਸਦੇ ਆਪਣੇ ਸਮੇਂ ਵਿੱਚ
            a, b = self.practice["a"] or 0.0, self.practice["b"]
            if t >= a and (b is None or t <= b):
                self.player.seek((t - a) / self.practice["speed"])
        elif self._playing:
            if self.player.native:
                self.player.seek(t)
                self._play_off, self._play_t0 = t, time.time()
            else:
                self._play_from(t)
        else:
            self._play_off = t
        self.pr_band.set_pos(t)
        self.time_l.setText(f"{mmss(t)} / {mmss(self.duration)}")

    def _band_loop(self, a, b):
        self.loop_a, self.loop_b = round(a, 2), round(b, 2)
        self.pr_ab.setText(self._ab_text())
        self.pr_band.set_loop(self.loop_a, self.loop_b)
        if self.practice and self.practice.get("live") and self._playing:
            self.player.seek(self.loop_a)

    def _speed_live(self, v):
        """⚡ The speed slider while the song plays: applied at once, no new file."""
        if self.practice and self.practice.get("live"):
            self.player.set_rate(v / 100.0)
            self._live_info()

    def _rebase_soon(self):
        if self.practice and self.practice.get("live"):
            self._rebase_t.start()                         # ਤੇਜ਼-ਤੇਜ਼ ਕਈ ਕਲਿੱਕ → ਇੱਕੋ ਵਾਰ ਬਣੇ

    def _rebase_live(self):
        """Key or click changed while playing live: make that version once; the song keeps playing meanwhile."""
        if self.practice and self.practice.get("live"):
            want = (self.pr_semi.value(), self.pr_click.isChecked())
            if want != (self.practice["semitones"], self.practice["click"]):
                self._live_start(keep_place=True)

    def _beats_for_click(self):
        bt = list((self.chords0 or {}).get("beats") or [])
        if bt:
            return bt
        import chords as ch
        import librosa
        y = ch.load(self.path, ch.SR)
        _, fr = librosa.beat.beat_track(y=y, sr=ch.SR, hop_length=ch.HOP, units="frames")
        return [float(t) for t in librosa.frames_to_time(fr, sr=ch.SR, hop_length=ch.HOP)]

    def _live_start(self, keep_place=False):
        import practice as prc
        semi, click = self.pr_semi.value(), self.pr_click.isChecked()
        path, bpb = self.path, self.bpb.value()
        if semi == 0 and not click:
            self._live_ready(prc.live_base(path), keep_place)
            return
        self.pr_go.setEnabled(False)

        def job(progress=None):
            return prc.live_base(path, semi, self._beats_for_click() if click else None, bpb=bpb, progress=progress)
        msg = f"🎵 {semi:+d} ਸੁਰ" + (" + 🥁" if click else "") + " ਤਿਆਰ ਕਰ ਰਿਹਾ ਹਾਂ (ਇੱਕ ਵਾਰ; ਗੀਤ ਚੱਲਦਾ ਰਹੇਗਾ)…"
        self.run_job(job, on_done=lambda r: path == self.path and self._live_ready(r, keep_place),
                     on_fail=lambda m: (self.pr_go.setEnabled(True), self.pr_info.setText("❌ " + m[:300])), busy=msg)

    def _live_ready(self, r, keep_place=False):
        self.pr_go.setEnabled(True)
        if keep_place and self.practice and self.practice.get("live"):
            t, go = self._now(), self._playing             # ਉਸੇ ਥਾਂ ਤੋਂ, ਨਵੇਂ ਸੁਰ ਵਿੱਚ
        elif self.loop_a is not None:
            t, go = self.loop_a, True
        else:                                              # ਚੱਲਦਾ ਗੀਤ ਉੱਥੋਂ ਹੀ ਜਾਰੀ
            t, go = (self._song_now() if self._playing else 0.0), True
        self.practice = {"file": r["file"], "live": True, "semitones": r["semitones"], "click": r["click"],
                         "a": None, "b": None, "speed": 1.0, "dur": None}
        self._live_r = r
        if go:
            self.player.play(r["file"], start=t)
            self.player.set_rate(self.pr_speed.value() / 100.0)
            self._play_off, self._play_t0, self._playing = t, time.time(), True
            self.play_b.setText("⏸")
            self.timer.start()
        else:
            self.player.load(r["file"])
            self._play_off = t
        self._live_info()

    def _live_info(self):
        r = getattr(self, "_live_r", None) or {}
        sp = self.pr_speed.value()
        made = "" if r.get("cached") else " · ਇਹ ਰੂਪ ਇੱਕ ਵਾਰ ਤਿਆਰ ਕੀਤਾ, ਅਗਲੀ ਵਾਰ ਤੁਰੰਤ"
        self.pr_info.setText(f"⚡ ਲਾਈਵ · {sp}% · {self.practice['semitones']:+d} ਸੁਰ" +
                             (" · 🥁 click" if self.practice["click"] else "") +
                             f" · {self._ab_text()} — ਰਫ਼ਤਾਰ ਚੱਲਦੇ ਗੀਤ ਵਿੱਚ ਹੀ ਬਦਲੋ{made}"
                             + ("  — ਕੌਰਡ strip ਵੀ ਨਾਲ ਚੱਲਦੀ ਹੈ" if self.rows else ""))

    def _save_practice(self):
        """💾 A file with today's settings (part, speed, key, click) — made now if the live player was used."""
        if not self._need_file():
            return
        if self.files.get("practice") and self.practice and not self.practice.get("live"):
            save_copy(self, self.files["practice"])
            return
        import practice as prc
        speed, semi, click = self.pr_speed.value() / 100.0, self.pr_semi.value(), self.pr_click.isChecked()
        a, b, path, bpb = self.loop_a, self.loop_b, self.path, self.bpb.value()

        def job(progress=None):
            return prc.render(path, speed, semi, a, b, click_beats=self._beats_for_click() if click else None,
                              bpb=bpb, progress=progress)

        def done(r):
            self.files["practice"] = r["file"]
            save_copy(self, r["file"])
        self.run_job(job, on_done=done, on_fail=lambda m: self.pr_info.setText("❌ " + m[:300]),
                     busy="💾 ਰਿਆਜ਼ ਵਾਲੀ ਫਾਈਲ ਬਣ ਰਹੀ ਹੈ…")

    def _set_ab(self, which):
        if which is None:
            self.loop_a = self.loop_b = None
        elif which == "a":
            self.loop_a = round(self._song_now(), 2)
        else:
            self.loop_b = round(self._song_now(), 2)
        if self.loop_a is not None and self.loop_b is not None and self.loop_b <= self.loop_a:
            self.loop_a, self.loop_b = self.loop_b, self.loop_a
        self.pr_ab.setText(self._ab_text())
        self.pr_band.set_loop(self.loop_a, self.loop_b)

    def run_sections(self):
        if not self._need_file():
            return
        import practice as prc
        self.pr_sec_b.setEnabled(False)
        self.run_job(prc.sections, self.path, on_done=self._sections_done,
                     on_fail=lambda m: (self.pr_sec_b.setEnabled(True), self.pr_info.setText("❌ " + m[:300])),
                     busy="🧩 ਗੀਤ ਦੇ ਹਿੱਸੇ ਲੱਭ ਰਿਹਾ ਹਾਂ…")

    def _sections_done(self, secs):
        self.pr_sec_b.setEnabled(True)
        self.sections = secs
        self._clear_chips()
        self.pr_band.set_parts(secs)
        colors = PartsBar.COLORS
        for s in secs:
            b = btn(f"{s['label']}  {mmss(s['start'])}", None, tip=f"{s['name']}: {mmss(s['start'])}–{mmss(s['end'])} — "
                    "ਦਬਾਓ: ਇਹੀ ਹਿੱਸਾ ਚੁਣੋ", slot=lambda _=False, s=s: self._pick_section(s))
            b.setStyleSheet(f"QPushButton{{border:1px solid {colors[(ord(s['label']) - 65) % len(colors)]};"
                            "padding:3px 8px;border-radius:6px;}")
            self.pr_chips.addWidget(b)
            b.show()
        self.pr_chips.addStretch()
        self.pr_info.setText(f"🧩 {len(secs)} ਹਿੱਸੇ: " + " ".join(s["label"] for s in secs) +
                             " — ਇੱਕੋ ਅੱਖਰ = ਮਿਲਦਾ ਹਿੱਸਾ (ਜਿਵੇਂ ਮੁਖੜਾ ਦੁਬਾਰਾ). ਦਬਾ ਕੇ loop ਚੁਣੋ.")

    def _pick_section(self, s):
        self.loop_a, self.loop_b = s["start"], s["end"]
        self.pr_ab.setText(f"{s['name']}: {mmss(s['start'], True)} → {mmss(s['end'], True)}")
        self.pr_band.set_loop(self.loop_a, self.loop_b)
        if self.practice and self.practice.get("live") and self._playing:
            self.player.seek(self.loop_a)                  # ⚡ ਸਿੱਧਾ ਉਸ ਹਿੱਸੇ ਤੇ

    def run_practice(self):
        if not self._need_file():
            return
        self._rebase_t.stop()                              # ▶ ਹੁਣੇ ਸਭ ਕੁਝ ਨਵੇਂ ਸਿਰਿਓਂ ਲੈਂਦਾ ਹੈ
        if self.player.live_speed_ok():                    # ⚡ Qt 6.10+: ਰਫ਼ਤਾਰ ਚੱਲਦੇ ਗੀਤ ਵਿੱਚ ਹੀ
            self._live_start()
            return
        import practice as prc
        speed = self.pr_speed.value() / 100.0
        semi = self.pr_semi.value()
        click = self.pr_click.isChecked()
        self.pr_go.setEnabled(False)

        def job(progress=None):
            return prc.render(self.path, speed, semi, self.loop_a, self.loop_b,
                              click_beats=self._beats_for_click() if click else None,
                              bpb=self.bpb.value(), progress=progress)
        self.run_job(job, on_done=self._practice_done,
                     on_fail=lambda m: (self.pr_go.setEnabled(True), self.pr_info.setText("❌ " + m[:300])),
                     busy="🎧 ਰਿਆਜ਼ ਵਾਲੀ ਫਾਈਲ ਬਣ ਰਹੀ ਹੈ…")

    def _practice_done(self, r):
        self.pr_go.setEnabled(True)
        self.files["practice"] = r["file"]
        self.practice = {"file": r["file"], "a": r["start"], "b": r["end"], "speed": r["speed"],
                         "semitones": r["semitones"], "dur": r["duration"]}
        eng = "Rubber Band (ਵਧੀਆ)" if r["engine"] == "rubberband" else ("ਬਿਨਾਂ ਬਦਲਾਅ" if r["engine"] == "copy" else "atempo")
        self.pr_info.setText(f"✅ {int(round(r['speed'] * 100))}% · {r['semitones']:+g} ਸੁਰ · {mmss(r['duration'])} · {eng}"
                             + (" · 🥁 click" if self.pr_click.isChecked() else "")
                             + ("  — ਕੌਰਡ strip ਵੀ ਨਾਲ ਚੱਲਦੀ ਹੈ" if self.rows else ""))
        self._play_practice()

    def _play_practice(self, resume=False):
        pr = self.practice
        if not pr:
            return
        if pr.get("live"):
            start = self._play_off if resume else (self.loop_a or 0.0)
            same = os.path.abspath(str(self.player.source() or "")) == os.path.abspath(pr["file"])
            self.player.play(None if same else pr["file"], start=start)
            self.player.set_rate(self.pr_speed.value() / 100.0)
            self._play_off, self._play_t0, self._playing = start, time.time(), True
            self.play_b.setText("⏸")
            self.timer.start()
            return
        start = self._play_off if resume else 0.0
        self.player.play(pr["file"], start=start)
        self.player.set_rate(1.0)
        self._play_off, self._play_t0, self._playing = start, time.time(), True
        self.play_b.setText("⏸")
        self.timer.start()

    # ═════════════ ਸਾਂਝੇ ═════════════
    def shutdown(self):
        try:
            self.sing.shutdown()
        except Exception:
            pass
        try:
            self._playing = False
            self.timer.stop()
            self.player.stop()
        except Exception:
            pass

    def _reveal(self, p):
        if p and os.path.exists(p):
            reveal(p)
        else:
            self.status.setText("⚠️ ਹਾਲੇ ਕੋਈ ਫਾਈਲ ਨਹੀਂ ਬਣੀ")

    def drop_actions(self, paths, url, text):
        """🖱 ਖਿੱਚੋ-ਛੱਡੋ / ⌘V: ਗੀਤ → ਤਿੰਨ ਕੰਮ; ਬੋਲਾਂ ਦੀ ਫਾਈਲ ਜਾਂ ਲਿਖਤ → ਬੋਲ."""
        from drop_router import Action, ext
        media = [p for p in paths if ext(p) in MEDIA_EXTS]
        lyr = [p for p in paths if ext(p) in LYRIC_EXTS]
        acts = []
        if media:
            m = media[0]

            def go(i, fn=None):
                def run():
                    self.set_file(m)
                    self.tabs.setCurrentIndex(i)
                    if fn:
                        fn()
                    return f"🎸 {os.path.basename(m)}"
                return run
            acts += [Action("🎸 ਕੌਰਡ ਅਤੇ ਸੁਰ ਲੱਭੋ · chords & key", go(0, self.run_chords), self.drop, "", self.isVisible()),
                     Action("🎤 ਬੋਲ ਗੀਤ ਨਾਲ ਮਿਲਾਓ · synced lyrics (LRC)", go(1), None, "", self.isVisible()),
                     Action("✂️ ਲਿਖਤ ਨਾਲ ਕੱਟੋ · edit by text", go(2, self.run_transcribe), None, "", self.isVisible()),
                     Action("🎧 ਰਿਆਜ਼: ਹੌਲੀ / ਆਪਣੇ ਸੁਰ ਵਿੱਚ / loop · practice", go(3), None, "", self.isVisible())]
        if lyr:
            acts.append(Action(f"🎤 ਇਹ ਬੋਲ ਵਰਤੋ · use these lyrics ({os.path.basename(lyr[0])[:30]})",
                               lambda: (self.load_lyrics_file(lyr[0]), "🎤 ਬੋਲ ਆ ਗਏ")[1], None, "", self.isVisible()))
        if text and not paths and not url and "\n" in text.strip():
            def use_text():
                self.ly_text.setPlainText(text)
                self.tabs.setCurrentIndex(1)
                return "🎤 ਬੋਲ paste ਹੋਏ"
            acts.append(Action("🎤 ਇਹ ਲਿਖਤ ਗੀਤ ਦੇ ਬੋਲ ਹਨ · use as lyrics", use_text, None, "", self.isVisible()))
        return acts
