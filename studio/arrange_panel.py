# -*- coding: utf-8 -*-
"""
arrange_panel.py — 🎚 ਅਰੇਂਜ ਟੈਬ: ਪੂਰਾ ਗੀਤ ਇੱਕ timeline ਉੱਤੇ (2026-11-18)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FL Studio's Playlist / Logic's Tracks area, for this Studio: tracks on the left (name, mute, solo, volume,
pan, ⚙ settings), clips on a timeline with bars and beats on the right.

  • ਫ਼ਾਈਲ ਖਿੱਚ ਕੇ ਛੱਡੋ: a lane → a clip there; empty space → a new track (video files make a video track);
    .mid → note tracks; .amritsong → opens the project
  • clip: drag = move (snaps to the grid, also to another track), edges = trim, top corners = fades,
    S = split at the playhead, Ctrl+D = duplicate, Delete, double-click a notes clip = 🎹 note editor
  • ruler: click = playhead, Shift+drag = loop range.   Space = ▶/⏸
  • 〽 automation: the selected track's volume line — click to add a point, drag, right-click to remove
  • 🎚 render · 🎛 stems (one file per track) · 🎬 video with this mix · 💾 project (.amritsong)
Engine: engines/music/arrange.py.  Playback renders the mix from the playhead (cached per track); a change made
while playing is heard on the next ▶.
"""
from __future__ import annotations

import math
import os
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Qt, QPointF, QRectF, Signal, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QFont, QPolygonF, QKeySequence, QShortcut, QPixmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QSlider,
                               QComboBox, QDoubleSpinBox, QSpinBox, QScrollArea, QScrollBar, QDialog, QFormLayout,
                               QDialogButtonBox, QMessageBox, QFileDialog, QFrame, QSizePolicy, QMenu, QCheckBox,
                               QPlainTextEdit)
import threading

import arrange as ar
import arrange_live as al
import arrange_video as av
import numpy as np
from ui_kit import JobHost, Player, btn, pick_open, pick_save, reveal
from PySide6.QtCore import QIODevice, QByteArray

try:
    from tour import TourHost, Step
except Exception:                                   # tours are optional
    TourHost, Step = object, None

LANE_H = 66
RULER_H = 26
HEAD_W = 214
ROOT = Path(os.environ.get("AMRIT_ARRANGE_HOME", str(Path.home() / "Music" / "Amrit_Arrange")))
GRIDS = [("ਬੀਟ · beat", "beat"), ("ਬਾਰ · bar", "bar"), ("½ ਬੀਟ", "half"), ("¼ ਬੀਟ", "quarter"), ("ਬੰਦ · off", "off")]
MID_EXT = {".mid", ".midi"}


def _fmt(t: float) -> str:
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m)}:{s:05.2f}"


# ═════════════════════════════════════════════════════════════════════════════
#  ਟ੍ਰੈਕ ਦਾ ਸਿਰਾ (ਖੱਬੇ)
# ═════════════════════════════════════════════════════════════════════════════
class Meter(QWidget):
    """Two thin peak bars (L, R) with a slow fall, red above −1 dBFS."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(8, 26)
        self.l = self.r = 0.0

    def set(self, l, r):
        self.l = max(float(l), self.l * 0.82)
        self.r = max(float(r), self.r * 0.82)
        self.update()

    def paintEvent(self, ev):
        P = QPainter(self)
        P.fillRect(self.rect(), QColor("#0b0d18"))
        h = self.height()
        for i, v in enumerate((self.l, self.r)):
            db = 20 * math.log10(max(v, 1e-6))
            frac = max(0.0, min(1.0, (db + 48) / 48))
            col = QColor("#ff3b3b") if db > -1 else QColor("#ffd54f") if db > -9 else QColor("#00e676")
            P.fillRect(i * 4, int(h * (1 - frac)), 3, int(h * frac) + 1, col)
        P.end()


class TrackHeader(QFrame):
    live = Signal(str, str, object)     # track id, key, value — heard at once while playing
    changed = Signal(str, str)          # track id, what (for the undo label)
    selected = Signal(str)
    settings = Signal(str)

    def __init__(self, tr: dict, parent=None):
        super().__init__(parent)
        self.tid = tr["id"]
        self.setFixedHeight(LANE_H)
        self.setFixedWidth(HEAD_W)
        self.setObjectName("th")
        self.setStyleSheet(f"QFrame#th{{background:#151827;border-bottom:1px solid #262a40;border-left:4px solid {tr['color']};}}"
                           "QLabel{color:#c8cbe0;}")
        g = QVBoxLayout(self)
        g.setContentsMargins(6, 3, 4, 3)
        g.setSpacing(2)
        r1 = QHBoxLayout()
        icon = {"audio": "🎙", "notes": "🎹", "video": "🎬"}[tr["kind"]]
        lab = QLabel(icon)
        r1.addWidget(lab)
        self.name = QLineEdit(tr["name"])
        self.name.setStyleSheet("background:transparent;border:none;color:#e8e8f0;font-weight:bold;")
        self.name.editingFinished.connect(lambda: self._set("name", self.name.text().strip() or tr["name"], "ਨਾਂ"))
        r1.addWidget(self.name, 1)
        self.m = self._tog("M", tr["mute"], "#ff5c5c", "ਚੁੱਪ · mute")
        self.s = self._tog("S", tr["solo"], "#ffd54f", "ਇਕੱਲਾ · solo")
        self.m.toggled.connect(lambda v: self._set("mute", v, "mute"))
        self.s.toggled.connect(lambda v: self._set("solo", v, "solo"))
        r1.addWidget(self.m)
        r1.addWidget(self.s)
        gear = QPushButton("⚙")
        gear.setFixedSize(22, 20)
        gear.setToolTip("EQ, compressor, reverb, ducking, ਸਾਜ਼, ਰੰਗ, ਹਟਾਓ · track settings")
        gear.clicked.connect(lambda: self.settings.emit(self.tid))
        r1.addWidget(gear)
        g.addLayout(r1)
        r2 = QHBoxLayout()
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(-600, 60)
        self.vol.setValue(int(round(tr["volume_db"] * 10)))
        self.vol.setToolTip("ਉੱਚਾਈ · volume (dB)")
        self.vlab = QLabel(f"{tr['volume_db']:+.1f}")
        self.vlab.setFixedWidth(34)
        self.vlab.setStyleSheet("color:#9aa1c2;font-size:10px;")
        self.vol.valueChanged.connect(lambda v: self.vlab.setText(f"{v / 10:+.1f}"))
        self.vol.valueChanged.connect(lambda v: self.live.emit(self.tid, "volume_db", v / 10))
        self.vol.sliderReleased.connect(lambda: self._set("volume_db", self.vol.value() / 10, "ਉੱਚਾਈ"))
        self.pan = QSlider(Qt.Horizontal)
        self.pan.setRange(-100, 100)
        self.pan.setValue(int(round(tr["pan"] * 100)))
        self.pan.setFixedWidth(46)
        self.pan.setToolTip("ਖੱਬੇ / ਸੱਜੇ · pan (double-click: ਵਿਚਕਾਰ)")
        self.pan.sliderReleased.connect(lambda: self._set("pan", self.pan.value() / 100, "pan"))
        self.pan.valueChanged.connect(lambda v: self.live.emit(self.tid, "pan", v / 100))
        r2.addWidget(self.vol, 1)
        r2.addWidget(self.vlab)
        r2.addWidget(QLabel("◐"))
        r2.addWidget(self.pan)
        g.addLayout(r2)
        self.meter = Meter(self)
        self.meter.move(HEAD_W - 12, 34)
        self.arm = None
        if tr["kind"] == "audio":                        # ⏺ ਇਸ ਟ੍ਰੈਕ ਉੱਤੇ recording
            self.arm = self._tog("⏺", bool(tr.get("armed")), "#ff3b3b", "ਇਸ ਟ੍ਰੈਕ ਉੱਤੇ record ਕਰੋ · arm for recording")
            self.arm.toggled.connect(lambda v: self._set("armed", v, "arm"))
            r1.insertWidget(r1.count() - 1, self.arm)
        self._tr = tr

    def _tog(self, t, on, col, tip):
        b = QPushButton(t)
        b.setCheckable(True)
        b.setChecked(on)
        b.setFixedSize(22, 20)
        b.setToolTip(tip)
        b.setStyleSheet(f"QPushButton{{background:#23263a;color:#ccc;border-radius:3px;font-weight:bold;}}"
                        f"QPushButton:checked{{background:{col};color:#000;}}")
        return b

    def _set(self, key, val, label):
        if self._tr.get(key) == val:
            return
        self._tr[key] = val
        self.changed.emit(self.tid, label)

    def mousePressEvent(self, e):
        self.selected.emit(self.tid)
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        super().mouseDoubleClickEvent(e)


class TrackSettings(QDialog):
    def __init__(self, project, tr, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"⚙ {tr['name']}")
        f = QFormLayout(self)
        self.low = QSpinBox(); self.low.setRange(0, 1000); self.low.setSuffix(" Hz"); self.low.setValue(int(tr["low_cut"]))
        self.low.setToolTip("ਹੇਠਲੀ ਗੂੰਜ ਕੱਟੋ (0 = ਬੰਦ). ਆਵਾਜ਼ ਲਈ 80–120 Hz · low cut")
        self.high = QSpinBox(); self.high.setRange(0, 20000); self.high.setSingleStep(500); self.high.setSuffix(" Hz")
        self.high.setValue(int(tr["high_cut"]))
        self.high.setToolTip("ਉੱਪਰਲੀ ਤਿੱਖ ਕੱਟੋ (0 = ਬੰਦ) · high cut")
        self.comp = QSlider(Qt.Horizontal); self.comp.setRange(0, 100); self.comp.setValue(int(tr["comp"] * 100))
        self.comp.setToolTip("ਆਵਾਜ਼ ਨੂੰ ਇੱਕਸਾਰ ਕਰੋ · compressor amount")
        self.rev = QSlider(Qt.Horizontal); self.rev.setRange(0, 100); self.rev.setValue(int(tr["reverb"] * 100))
        self.rev.setToolTip("ਗੂੰਜ ਵੱਲ ਭੇਜੋ · reverb send")
        self.duck = QComboBox()
        self.duck.addItem("— ਨਹੀਂ · none", None)
        for t in project["tracks"]:
            if t["id"] != tr["id"]:
                self.duck.addItem(f"{t['name']} ਹੇਠਾਂ · under", t["id"])
        i = self.duck.findData(tr["duck"].get("under"))
        self.duck.setCurrentIndex(max(0, i))
        self.duck.setToolTip("ਜਦੋਂ ਉਹ ਟ੍ਰੈਕ ਵੱਜੇ (ਜਿਵੇਂ ਬੋਲ / ਕਥਾ), ਇਹ ਟ੍ਰੈਕ ਆਪੇ ਹੌਲੀ ਹੋ ਜਾਵੇ — ਪਿੱਛੇ ਵਾਲੇ ਸੰਗੀਤ ਲਈ.\n"
                             "Ducking: this track goes down while that one sounds (background music under a voice).")
        self.duck_db = QDoubleSpinBox(); self.duck_db.setRange(0, 30); self.duck_db.setSuffix(" dB")
        self.duck_db.setValue(float(tr["duck"].get("amount_db", 10)))
        f.addRow("Low cut", self.low)
        f.addRow("High cut", self.high)
        f.addRow("Compressor", self.comp)
        f.addRow("Reverb", self.rev)
        f.addRow("🦆 Duck", self.duck)
        f.addRow("  ਕਿੰਨਾ · amount", self.duck_db)
        self.inst = None
        if tr["kind"] == "notes":
            self.inst = QComboBox()
            for k, v in ar.INSTRUMENTS.items():
                self.inst.addItem(v[0], k)
            self.inst.setCurrentIndex(max(0, self.inst.findData(tr.get("instrument"))))
            f.addRow("🎹 ਸਾਜ਼", self.inst)
        self.auto_mode = QComboBox()
        for lab, k in (("ਸਿੱਧੀ · linear", "linear"), ("ਨਰਮ · smooth", "smooth"), ("ਪੌੜੀ · steps", "discrete")):
            self.auto_mode.addItem(lab, k)
        self.auto_mode.setCurrentIndex(max(0, self.auto_mode.findData(tr["automation"].get("mode", "linear"))))
        f.addRow("〽 ਆਟੋਮੇਸ਼ਨ", self.auto_mode)
        self.delete = QCheckBox("🗑 ਇਹ ਟ੍ਰੈਕ ਹਟਾਓ · remove this track")
        f.addRow(self.delete)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def apply(self, tr):
        tr["low_cut"] = float(self.low.value())
        tr["high_cut"] = float(self.high.value())
        tr["comp"] = self.comp.value() / 100
        tr["reverb"] = self.rev.value() / 100
        tr["duck"] = {"under": self.duck.currentData(), "amount_db": float(self.duck_db.value())}
        tr["automation"]["mode"] = self.auto_mode.currentData()
        if self.inst is not None:
            tr["instrument"] = self.inst.currentData()


# ═════════════════════════════════════════════════════════════════════════════
#  Timeline (ਸੱਜੇ)
# ═════════════════════════════════════════════════════════════════════════════
class Timeline(QWidget):
    edited = Signal(str)                 # undo label
    seek = Signal(float)
    clip_selected = Signal(str)
    open_notes = Signal(str)
    files_dropped = Signal(list, object, float)      # paths, track id or None, time

    def __init__(self, panel):
        super().__init__(panel)
        self.p = panel
        self.pps = 40.0                  # pixels per second
        self.x0 = 0.0                    # first visible second
        self.sel = None
        self.drag = None
        self.auto_on = False
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(RULER_H + LANE_H)
        self._peaks = {}

    # ── geometry ──
    @property
    def proj(self):
        return self.p.project

    def t_to_x(self, t):
        return (t - self.x0) * self.pps

    def x_to_t(self, x):
        return max(0.0, self.x0 + x / self.pps)

    def lane_of(self, y):
        i = int((y - RULER_H) // LANE_H)
        ts = self.proj["tracks"]
        return ts[i] if 0 <= i < len(ts) and y >= RULER_H else None

    def clip_rect(self, ti, c):
        return QRectF(self.t_to_x(c["start"]), RULER_H + ti * LANE_H + 3, max(4.0, c["length"] * self.pps), LANE_H - 6)

    def hit(self, pos):
        for ti, tr in enumerate(self.proj["tracks"]):
            for c in reversed(sorted(tr["clips"], key=lambda c: c["start"])):
                r = self.clip_rect(ti, c)
                if r.contains(pos):
                    x, y = pos.x() - r.left(), pos.y() - r.top()
                    fi, fo = c["fade_in"] * self.pps, c["fade_out"] * self.pps
                    if y < 12 and x <= max(10, fi + 6) and x >= fi - 8:
                        zone = "fade_in"
                    elif y < 12 and (r.width() - x) <= max(10, fo + 6) and (r.width() - x) >= fo - 8:
                        zone = "fade_out"
                    elif x < 6:
                        zone = "left"
                    elif r.width() - x < 6:
                        zone = "right"
                    else:
                        zone = "move"
                    return tr, c, zone
        return None, None, None

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(800, RULER_H + LANE_H * max(1, len(self.proj["tracks"])) + 40)

    def update_size(self):
        self.setMinimumHeight(RULER_H + LANE_H * max(1, len(self.proj["tracks"])) + 40)
        self.updateGeometry()
        self.update()

    def _peak(self, path):
        if path not in self._peaks:
            try:
                self._peaks[path] = ar.peaks(path, 100)
            except Exception:
                self._peaks[path] = None
        return self._peaks[path]

    # ── drawing ──
    def paintEvent(self, ev):
        P = QPainter(self)
        P.setRenderHint(QPainter.Antialiasing, False)
        W, H = self.width(), self.height()
        P.fillRect(0, 0, W, H, QColor("#0e1020"))
        proj = self.proj
        spb = 60.0 / proj["bpm"]
        bar = spb * proj["beats_per_bar"]
        t_end = self.x_to_t(W)
        # lanes
        for i, tr in enumerate(proj["tracks"]):
            y = RULER_H + i * LANE_H
            P.fillRect(0, y, W, LANE_H, QColor("#121528" if i % 2 else "#101325"))
            if self.p.sel_track == tr["id"]:
                P.fillRect(0, y, W, LANE_H, QColor(255, 255, 255, 10))
        # grid
        step = spb if self.pps * spb >= 14 else bar
        k = int(self.x0 // step)
        while k * step <= t_end:
            x = self.t_to_x(k * step)
            is_bar = abs((k * step / bar) - round(k * step / bar)) < 1e-6
            P.setPen(QPen(QColor("#2b3050" if is_bar else "#1b1f36"), 1))
            P.drawLine(int(x), RULER_H, int(x), H)
            k += 1
        # loop
        lp = proj.get("loop")
        if lp:
            P.fillRect(QRectF(self.t_to_x(lp[0]), RULER_H, (lp[1] - lp[0]) * self.pps, H), QColor(244, 168, 72, 22))
        # clips
        f = QFont()
        f.setPointSize(8)
        P.setFont(f)
        for ti, tr in enumerate(proj["tracks"]):
            col = QColor(tr["color"])
            for c in sorted(tr["clips"], key=lambda c: c["start"]):
                r = self.clip_rect(ti, c)
                if r.right() < 0 or r.left() > W:
                    continue
                body = QColor(col)
                body.setAlpha(70 if c.get("mute") else 150)
                if c.get("missing"):
                    body = QColor(120, 40, 40, 160)
                P.setPen(QPen(QColor("#ffffff") if self.sel == c["id"] else col.darker(140), 2 if self.sel == c["id"] else 1))
                P.setBrush(QBrush(body))
                P.drawRoundedRect(r, 4, 4)
                self._draw_content(P, r, c, tr)
                # fades
                P.setPen(QPen(QColor(255, 255, 255, 160), 1))
                if c["fade_in"] > 0:
                    P.drawLine(QPointF(r.left(), r.bottom()), QPointF(r.left() + c["fade_in"] * self.pps, r.top()))
                if c["fade_out"] > 0:
                    P.drawLine(QPointF(r.right() - c["fade_out"] * self.pps, r.top()), QPointF(r.right(), r.bottom()))
                P.setBrush(QColor("#ffffff"))
                P.drawRect(QRectF(r.left() + c["fade_in"] * self.pps - 3, r.top(), 6, 6))
                P.drawRect(QRectF(r.right() - c["fade_out"] * self.pps - 3, r.top(), 6, 6))
                P.setPen(QColor("#ffffff"))
                label = ("⚠ " if c.get("missing") else "") + c.get("name", "")
                P.drawText(r.adjusted(5, 1, -4, 0), Qt.AlignLeft | Qt.AlignTop, label)
            # automation
            pts = tr["automation"].get("volume") or []
            if self.auto_on and self.p.sel_track == tr["id"] or pts:
                y0 = RULER_H + ti * LANE_H
                P.setPen(QPen(QColor("#ffd54f") if self.auto_on and self.p.sel_track == tr["id"] else QColor(255, 213, 79, 90), 1.5))
                if pts:
                    sp = sorted(pts)
                    poly = [QPointF(0, self._db_y(y0, sp[0][1]))] + [QPointF(self.t_to_x(t), self._db_y(y0, v)) for t, v in sp] + \
                           [QPointF(W, self._db_y(y0, sp[-1][1]))]
                    P.drawPolyline(QPolygonF(poly))
                    for t, v in sp:
                        P.drawEllipse(QPointF(self.t_to_x(t), self._db_y(y0, v)), 3, 3)
                elif self.auto_on:
                    yy = self._db_y(y0, tr["volume_db"])
                    P.drawLine(0, int(yy), W, int(yy))
        # ruler
        P.fillRect(0, 0, W, RULER_H, QColor("#1a1d33"))
        P.setPen(QColor("#9aa1c2"))
        k = int(self.x0 // bar)
        every = max(1, int(60 / max(1e-6, bar * self.pps)) + 1)
        while k * bar <= t_end:
            x = self.t_to_x(k * bar)
            if k % every == 0:
                P.drawLine(int(x), RULER_H - 8, int(x), RULER_H)
                P.drawText(int(x) + 3, 15, f"{k + 1}")
            k += 1
        if lp:
            P.fillRect(QRectF(self.t_to_x(lp[0]), 0, (lp[1] - lp[0]) * self.pps, 5), QColor("#F4A848"))
        # ⟿ dissolves (picture): a band over the overlap
        try:
            for d in av.transitions(self.proj):
                i = next(k for k, t in enumerate(self.proj["tracks"]) if t["id"] == d["track"])
                y = RULER_H + i * LANE_H
                xa, xb = self.t_to_x(d["start"]), self.t_to_x(d["start"] + d["length"])
                P.setPen(Qt.NoPen)
                P.setBrush(QColor(255, 255, 255, 46))
                P.drawRect(QRectF(xa, y + 3, max(2.0, xb - xa), LANE_H - 6))
                P.setPen(QPen(QColor(255, 255, 255, 150), 1))
                P.drawLine(QPointF(xa, y + LANE_H - 4), QPointF(xb, y + 4))
        except Exception:
            pass
        # playhead
        x = self.t_to_x(self.p.playhead)
        P.setPen(QPen(QColor("#ff3366"), 2))
        P.drawLine(int(x), 0, int(x), H)
        P.end()

    def _db_y(self, y0, db):
        return y0 + 4 + (LANE_H - 8) * (1 - (min(6, max(-48, db)) + 48) / 54)

    def _y_db(self, y0, y):
        return round(min(6.0, max(-48.0, 54 * (1 - (y - y0 - 4) / (LANE_H - 8)) - 48)), 1)

    def _draw_content(self, P, r, c, tr):
        P.save()
        P.setClipRect(r.adjusted(1, 12, -1, -1))
        if c["type"] == "notes":
            ns = c.get("notes") or []
            if ns:
                lo, hi = min(n["pitch"] for n in ns), max(n["pitch"] for n in ns)
                span = max(12, hi - lo + 1)
                spb = 60.0 / self.proj["bpm"]
                P.setPen(Qt.NoPen)
                P.setBrush(QColor(255, 255, 255, 190))
                for n in ns:
                    x = r.left() + (n["start"] * spb - c["offset"]) * self.pps
                    w = max(2.0, n["length"] * spb * self.pps)
                    y = r.top() + 12 + (r.height() - 16) * (1 - (n["pitch"] - lo + 1) / span)
                    P.drawRect(QRectF(x, y, w, 3))
        elif c.get("file") and not c.get("missing"):
            pk = self._peak(c["file"])
            if pk is not None and len(pk):
                mid = r.center().y() + 5
                amp = (r.height() - 16) / 2
                P.setPen(QPen(QColor(255, 255, 255, 150), 1))
                x0 = max(int(r.left()), 0)
                x1 = min(int(r.right()), self.width())
                g = ar.db_to_lin(c.get("gain_db", 0))
                for x in range(x0, x1, 1):
                    t = c["offset"] + (x - r.left()) / self.pps
                    i = int(t * 100)
                    if 0 <= i < len(pk):
                        a, b = pk[i]
                        P.drawLine(x, int(mid - b * amp * g), x, int(mid - a * amp * g))
            if c["type"] == "video":
                P.setPen(QColor(255, 255, 255, 120))
                P.drawText(r.adjusted(5, 0, -4, -3), Qt.AlignLeft | Qt.AlignBottom, "🎬")
        if c["type"] in ("image", "title"):
            P.setPen(QColor(255, 255, 255, 200))
            mark = "🖼" if c["type"] == "image" else "🅣"
            extra = (" · ↗" if c.get("ken_burns") else "") if c["type"] == "image" else ""
            lay = "" if (c.get("layout") or "full") == "full" else " · ◳"
            P.drawText(r.adjusted(5, 12, -4, -3), Qt.AlignLeft | Qt.AlignVCenter,
                       f"{mark} {c.get('text', c.get('name', ''))[:60]}{extra}{lay}")
        P.restore()

    # ── mouse ──
    def mousePressEvent(self, e):
        self.setFocus()
        pos = e.position()
        if pos.y() < RULER_H:
            t = self.x_to_t(pos.x())
            if e.modifiers() & Qt.ShiftModifier:
                self.drag = {"kind": "loop", "t0": ar.snap(t, self.proj, self.p.grid())}
            else:
                self.seek.emit(t)
            return
        tr_lane = self.lane_of(pos.y())
        if self.auto_on and tr_lane is not None and tr_lane["id"] == self.p.sel_track:
            self._auto_press(e, tr_lane)
            return
        tr, c, zone = self.hit(pos)
        if c is None:
            self.sel = None
            self.clip_selected.emit("")
            if tr_lane is not None:
                self.p.select_track(tr_lane["id"])
            self.seek.emit(self.x_to_t(pos.x()))
            self.update()
            return
        self.sel = c["id"]
        self.p.select_track(tr["id"])
        self.clip_selected.emit(c["id"])
        if e.button() == Qt.RightButton:
            self._menu(e, tr, c)
            return
        self.drag = {"kind": zone, "cid": c["id"], "x": pos.x(), "y": pos.y(), "start": c["start"], "len": c["length"],
                     "fi": c["fade_in"], "fo": c["fade_out"], "moved": False}
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        d = self.drag
        if not d:
            tr, c, zone = self.hit(pos)
            self.setCursor({"left": Qt.SizeHorCursor, "right": Qt.SizeHorCursor, "fade_in": Qt.PointingHandCursor,
                            "fade_out": Qt.PointingHandCursor, "move": Qt.OpenHandCursor}.get(zone, Qt.ArrowCursor))
            return
        if d["kind"] == "loop":
            t1 = ar.snap(self.x_to_t(pos.x()), self.proj, self.p.grid())
            a, b = sorted((d["t0"], t1))
            self.proj["loop"] = [a, b] if b - a > 0.05 else None
            self.update()
            return
        if d["kind"] == "auto":
            pts = d["track"]["automation"]["volume"]
            pts[d["i"]] = [round(self.x_to_t(pos.x()), 3), self._y_db(d["y0"], pos.y())]
            d["moved"] = True
            self.update()
            return
        tr, c = ar.find_clip(self.proj, d["cid"])
        dt = (pos.x() - d["x"]) / self.pps
        g = self.p.grid()
        if d["kind"] == "move":
            new = ar.snap(d["start"] + dt, self.proj, g)
            dst = self.lane_of(pos.y())
            to = dst["id"] if dst is not None else None
            try:
                ar.move_clip(self.proj, c["id"], new, to)
            except ValueError:
                ar.move_clip(self.proj, c["id"], new)
        elif d["kind"] == "left":
            ar.trim_clip(self.proj, c["id"], left=ar.snap(d["start"] + dt, self.proj, g))
        elif d["kind"] == "right":
            ar.trim_clip(self.proj, c["id"], right=ar.snap(d["start"] + d["len"] + dt, self.proj, g))
        elif d["kind"] == "fade_in":
            c["fade_in"] = float(max(0.0, min(c["length"] - c["fade_out"], d["fi"] + dt)))
        elif d["kind"] == "fade_out":
            c["fade_out"] = float(max(0.0, min(c["length"] - c["fade_in"], d["fo"] - dt)))
        d["moved"] = True
        self.update()

    def mouseReleaseEvent(self, e):
        d, self.drag = self.drag, None
        if not d:
            return
        if d["kind"] == "loop":
            self.edited.emit("loop")
        elif d.get("moved"):
            self.edited.emit({"move": "ਹਿਲਾਇਆ", "left": "ਕੱਟਿਆ", "right": "ਕੱਟਿਆ", "fade_in": "fade", "fade_out": "fade",
                              "auto": "ਆਟੋਮੇਸ਼ਨ"}.get(d["kind"], "edit"))

    def mouseDoubleClickEvent(self, e):
        pos = e.position()
        tr, c, _ = self.hit(pos)
        if c is not None and c["type"] == "notes":
            self.open_notes.emit(c["id"])
            return
        if c is not None and c["type"] == "title":
            self.p.edit_title(c["id"])
            return
        lane = self.lane_of(pos.y())
        if c is None and lane is not None and lane["kind"] == "notes":
            spb = 60.0 / self.proj["bpm"]
            t = ar.snap(self.x_to_t(pos.x()), self.proj, "bar")
            nc = ar.add_notes_clip(self.proj, lane, t / spb, 4)
            self.sel = nc["id"]
            self.edited.emit("ਨਵਾਂ ਧੁਨ clip")
            self.open_notes.emit(nc["id"])

    def wheelEvent(self, e):
        if e.modifiers() & (Qt.ControlModifier | Qt.MetaModifier):
            t = self.x_to_t(e.position().x())
            self.pps = float(min(800, max(4, self.pps * (1.2 if e.angleDelta().y() > 0 else 1 / 1.2))))
            self.x0 = max(0.0, t - e.position().x() / self.pps)
            self.p.sync_scroll()
            self.update()
        elif e.angleDelta().x() or (e.modifiers() & Qt.ShiftModifier):
            dx = e.angleDelta().x() or e.angleDelta().y()
            self.x0 = max(0.0, self.x0 - dx / self.pps * 0.5)
            self.p.sync_scroll()
            self.update()
        else:
            e.ignore()

    def _auto_press(self, e, tr):
        y0 = RULER_H + self.proj["tracks"].index(tr) * LANE_H
        pts = tr["automation"].setdefault("volume", [])
        pos = e.position()
        near = [i for i, (t, v) in enumerate(pts)
                if abs(self.t_to_x(t) - pos.x()) < 7 and abs(self._db_y(y0, v) - pos.y()) < 7]
        if e.button() == Qt.RightButton:
            if near:
                pts.pop(near[0])
                self.edited.emit("ਆਟੋਮੇਸ਼ਨ ਬਿੰਦੂ ਹਟਾਇਆ")
                self.update()
            return
        if near:
            i = near[0]
        else:
            pts.append([round(self.x_to_t(pos.x()), 3), self._y_db(y0, pos.y())])
            i = len(pts) - 1
            self.edited.emit("ਆਟੋਮੇਸ਼ਨ ਬਿੰਦੂ")
        self.drag = {"kind": "auto", "track": tr, "i": i, "y0": y0, "moved": False}
        self.update()

    def _menu(self, e, tr, c):
        m = QMenu(self)
        m.addAction("✂ ਇੱਥੇ ਕੱਟੋ · split here", lambda: self.p.split_at(c["id"], self.x_to_t(e.position().x())))
        m.addAction("⧉ ਦੁਹਰਾਓ · duplicate (Ctrl+D)", lambda: self.p.duplicate(c["id"]))
        m.addAction("🔇 ਚੁੱਪ / ਚਾਲੂ · mute clip", lambda: self.p.toggle_clip_mute(c["id"]))
        m.addAction("🔊 Gain…", lambda: self.p.clip_gain(c["id"]))
        sh = m.addMenu("〰 ਫੇਡ ਦੀ ਸ਼ਕਲ · fade shape")
        for k in ar.FADE_SHAPES:
            sh.addAction(ar.FADE_LABEL[k], lambda k=k: self.p.fade_shape(c["id"], k))
        if c["type"] == "notes":
            m.addAction("🎹 ਨੋਟ ਸੰਪਾਦਕ · note editor", lambda: self.open_notes.emit(c["id"]))
        if av.is_visual(c):
            m.addSeparator()
            m.addAction("⟿ ਪਿਛਲੇ clip ਨਾਲ ਰਲਾਓ (1 s) · dissolve from the clip before", lambda: self.p.dissolve(c["id"]))
            if c["type"] != "title":
                lm = m.addMenu("📐 ਥਾਂ · place on the picture")
                for k, lab in av.LAYOUT_LABEL.items():
                    a = lm.addAction(lab, lambda k=k: self.p.clip_layout(c["id"], layout=k))
                    a.setCheckable(True)
                    a.setChecked((c.get("layout") or "full") == k)
                lm.addSeparator()
                for fit, lab in (("fit", "▭ ਪੂਰੀ ਦਿਸੇ (ਪੱਟੀਆਂ ਨਾਲ) · fit"), ("fill", "▣ ਭਰ ਦਿਓ (ਕਿਨਾਰੇ ਕੱਟ) · fill")):
                    a = lm.addAction(lab, lambda fit=fit: self.p.clip_layout(c["id"], fit=fit))
                    a.setCheckable(True)
                    a.setChecked((c.get("fit") == "fill") == (fit == "fill"))
            om = m.addMenu("◐ ਪਾਰਦਰਸ਼ਤਾ · opacity")
            for v in (1.0, 0.75, 0.5, 0.25):
                a = om.addAction(f"{int(v * 100)} %", lambda v=v: self.p.clip_layout(c["id"], opacity=v))
                a.setCheckable(True)
                a.setChecked(abs(c.get("opacity", 1.0) - v) < 0.01)
            if c["type"] == "image":
                a = m.addAction("↗ ਹੌਲੀ zoom · slow zoom", lambda: self.p.toggle_zoom(c["id"]))
                a.setCheckable(True)
                a.setChecked(bool(c.get("ken_burns")))
            if c["type"] == "title":
                m.addAction("🅣 ਸਿਰਲੇਖ ਬਦਲੋ · edit title", lambda: self.p.edit_title(c["id"]))
        m.addSeparator()
        m.addAction("🗑 ਹਟਾਓ · delete", lambda: self.p.delete_clip(c["id"]))
        m.exec(e.globalPosition().toPoint())

    # ── drops ──
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile()]
        if not paths:
            return
        pos = e.position()
        lane = self.lane_of(pos.y())
        t = ar.snap(self.x_to_t(pos.x()), self.proj, self.p.grid())
        self.files_dropped.emit(paths, lane["id"] if lane else None, t)
        e.acceptProposedAction()


# ═════════════════════════════════════════════════════════════════════════════
#  🎹 ਨੋਟ ਸੰਪਾਦਕ (piano roll)
# ═════════════════════════════════════════════════════════════════════════════
class NoteGrid(QWidget):
    ROW = 14
    KEYW = 86

    def __init__(self, notes, beats, sa_midi=60, grid=0.25, parent=None):
        super().__init__(parent)
        self.notes = [dict(n) for n in notes]
        self.beats = beats
        self.sa = sa_midi
        self.lo, self.hi = sa_midi - 12, sa_midi + 24
        self.grid = grid
        self.bw = 48.0                 # pixels per beat
        self.drag = None
        self.setMouseTracking(True)
        self.setMinimumSize(int(self.KEYW + beats * self.bw), (self.hi - self.lo + 1) * self.ROW)

    def p_to_y(self, p):
        return (self.hi - p) * self.ROW

    def y_to_p(self, y):
        return int(self.hi - y // self.ROW)

    def b_to_x(self, b):
        return self.KEYW + b * self.bw

    def x_to_b(self, x):
        return max(0.0, (x - self.KEYW) / self.bw)

    def snapb(self, b):
        return round(b / self.grid) * self.grid if self.grid else b

    def paintEvent(self, ev):
        P = QPainter(self)
        P.fillRect(self.rect(), QColor("#0e1020"))
        f = QFont()
        f.setPointSize(8)
        P.setFont(f)
        for p in range(self.lo, self.hi + 1):
            y = self.p_to_y(p)
            black = (p % 12) in (1, 3, 6, 8, 10)
            P.fillRect(self.KEYW, y, self.width(), self.ROW, QColor("#131629" if black else "#171a30"))
            if (p - self.sa) % 12 == 0:
                P.fillRect(self.KEYW, y, self.width(), self.ROW, QColor(244, 168, 72, 25))
            P.fillRect(0, y, self.KEYW - 2, self.ROW - 1, QColor("#2a2d40" if black else "#d8d8e0"))
            P.setPen(QColor("#e8e8f0" if black else "#111"))
            P.drawText(4, y + self.ROW - 3, ar.note_name(p, self.sa))
        b = 0.0
        while b <= self.beats:
            x = self.b_to_x(b)
            P.setPen(QPen(QColor("#3a3f66" if abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 0 else
                                 "#262a45" if abs(b - round(b)) < 1e-6 else "#1b1f36"), 1))
            P.drawLine(int(x), 0, int(x), self.height())
            b += self.grid or 0.25
        for n in self.notes:
            r = QRectF(self.b_to_x(n["start"]), self.p_to_y(n["pitch"]) + 1, max(4, n["length"] * self.bw), self.ROW - 2)
            c = QColor("#F4A848")
            c.setAlpha(int(90 + 165 * n.get("vel", 0.8)))
            P.setPen(QPen(QColor("#000"), 1))
            P.setBrush(c)
            P.drawRect(r)
        P.end()

    def _hit(self, pos):
        for i, n in enumerate(self.notes):
            r = QRectF(self.b_to_x(n["start"]), self.p_to_y(n["pitch"]), max(4, n["length"] * self.bw), self.ROW)
            if r.contains(pos):
                return i, ("end" if r.right() - pos.x() < 6 else "move")
        return None, None

    def mousePressEvent(self, e):
        pos = e.position()
        if pos.x() < self.KEYW:
            return
        i, zone = self._hit(pos)
        if e.button() == Qt.RightButton:
            if i is not None:
                self.notes.pop(i)
                self.update()
            return
        if i is None:
            b = self.snapb(self.x_to_b(pos.x()) - (self.grid / 2 if self.grid else 0))
            self.notes.append({"pitch": self.y_to_p(pos.y()), "start": max(0.0, b), "length": max(self.grid or 0.25, 1.0 if self.grid >= 1 else self.grid * 2),
                               "vel": 0.8})
            i, zone = len(self.notes) - 1, "end"
        n = self.notes[i]
        self.drag = {"i": i, "zone": zone, "x": pos.x(), "y": pos.y(), "start": n["start"], "len": n["length"], "pitch": n["pitch"]}
        self.update()

    def mouseMoveEvent(self, e):
        d = self.drag
        if not d:
            return
        pos = e.position()
        n = self.notes[d["i"]]
        db = (pos.x() - d["x"]) / self.bw
        if d["zone"] == "move":
            n["start"] = max(0.0, self.snapb(d["start"] + db))
            n["pitch"] = int(min(self.hi, max(self.lo, d["pitch"] - round((pos.y() - d["y"]) / self.ROW))))
        else:
            n["length"] = max(self.grid or 0.05, self.snapb(d["len"] + db) or (self.grid or 0.05))
        self.update()

    def mouseReleaseEvent(self, e):
        self.drag = None

    def wheelEvent(self, e):
        i, _ = self._hit(e.position())
        if i is None:
            e.ignore()
            return
        n = self.notes[i]
        n["vel"] = round(min(1.0, max(0.05, n.get("vel", 0.8) + (0.05 if e.angleDelta().y() > 0 else -0.05))), 2)
        self.update()


class NoteEditor(QDialog):
    def __init__(self, project, tr, clip, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"🎹 {clip.get('name', '')} — ਨੋਟ ਸੰਪਾਦਕ")
        self.resize(900, 560)
        self.project, self.tr, self.clip = project, tr, clip
        spb = 60.0 / project["bpm"]
        beats = clip["length"] / spb
        L = QVBoxLayout(self)
        top = QHBoxLayout()
        self.inst = QComboBox()
        for k, v in ar.INSTRUMENTS.items():
            self.inst.addItem(v[0], k)
        self.inst.setCurrentIndex(max(0, self.inst.findData(tr.get("instrument"))))
        self.grid = QComboBox()
        for lab, g in (("¼ ਬੀਟ", 0.25), ("½ ਬੀਟ", 0.5), ("1 ਬੀਟ", 1.0), ("⅛ ਬੀਟ", 0.125), ("ਬੰਦ", 0.0)):
            self.grid.addItem(lab, g)
        self.bars = QSpinBox()
        self.bars.setRange(1, 256)
        self.bars.setValue(max(1, int(round(beats / project["beats_per_bar"]))))
        self.bars.setSuffix(" ਬਾਰ")
        top.addWidget(QLabel("ਸਾਜ਼"))
        top.addWidget(self.inst)
        top.addWidget(QLabel("Grid"))
        top.addWidget(self.grid)
        top.addWidget(QLabel("ਲੰਬਾਈ"))
        top.addWidget(self.bars)
        self.play_b = btn("▶ ਸੁਣੋ", "#00e676", slot=self._preview)
        top.addWidget(self.play_b)
        self.sa_b = btn("🎵 ਸਟੂਡੀਓ ਦਾ Sa", tip="ਇਸ ਗੀਤ ਦਾ ਸ ਸਟੂਡੀਓ ਦੇ ਇੱਕੋ Sa ਉੱਤੇ (🎤 ਗਾਓ / Piano Roll) · put this song on the Studio's Sa",
                        slot=self._use_studio_sa)
        top.addWidget(self.sa_b)
        self.sa_l = QLabel("")
        self.sa_l.setStyleSheet("color:#00aaff;")
        top.addWidget(self.sa_l)
        top.addStretch(1)
        hint = QLabel("ਕਲਿੱਕ = ਨੋਟ · ਖਿੱਚੋ = ਹਿਲਾਓ / ਲੰਬਾ · ਸੱਜਾ ਕਲਿੱਕ = ਹਟਾਓ · ਪਹੀਆ = ਜ਼ੋਰ (velocity)")
        hint.setStyleSheet("color:#8a8fb0;font-size:11px;")
        L.addLayout(top)
        L.addWidget(hint)
        self.view = NoteGrid(clip.get("notes") or [], beats, project.get("sa_midi", 60), 0.25)
        self.grid.currentIndexChanged.connect(lambda: setattr(self.view, "grid", self.grid.currentData()) or self.view.update())
        self.bars.valueChanged.connect(self._bars)
        sc = QScrollArea()
        sc.setWidget(self.view)
        sc.setWidgetResizable(False)
        L.addWidget(sc, 1)
        sc.verticalScrollBar().setValue(int(self.view.p_to_y(project.get("sa_midi", 60) + 12)))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        L.addWidget(bb)
        self.player = Player(self)
        self._show_sa()

    def _show_sa(self):
        m = self.project.get("sa_midi", 60)
        self.sa_l.setText(f"ਸ = {ar.WEST[m % 12]}{m // 12 - 1} {self.project.get('tune_cents', 0.0):+.0f}¢")

    def _use_studio_sa(self):
        m, _ = ar.use_studio_sa(self.project)
        self.view.sa = m
        self.view.lo, self.view.hi = m - 12, m + 24
        self.view.update()
        self._show_sa()

    def _bars(self, v):
        self.view.beats = v * self.project["beats_per_bar"]
        self.view.setMinimumSize(int(self.view.KEYW + self.view.beats * self.view.bw), self.view.minimumHeight())
        self.view.update()

    def result_clip(self):
        spb = 60.0 / self.project["bpm"]
        return {"notes": sorted(self.view.notes, key=lambda n: (n["start"], n["pitch"])),
                "length": self.bars.value() * self.project["beats_per_bar"] * spb, "instrument": self.inst.currentData()}

    def _preview(self):
        r = self.result_clip()
        y = ar.render_notes(r["notes"], self.project["bpm"], r["instrument"], r["length"] + 1.0, ar.SR,
                            self.project.get("tune_cents", 0.0), self.project.get("sa_midi", 60))
        out = os.path.join(tempfile.gettempdir(), f"amrit_notes_{os.getpid()}.wav")
        ar._write(out, y * 0.8, bits=16)
        self.player.play(out)

    def done(self, r):
        try:
            self.player.stop()
        except Exception:
            pass
        super().done(r)


# ═════════════════════════════════════════════════════════════════════════════
#  ਪੈਨਲ
# ═════════════════════════════════════════════════════════════════════════════
class LiveFeed(QIODevice):
    """The sound card pulls bytes; each pull asks the live mixer for the next block (count-in clicks before 0)."""

    def __init__(self, panel, start_sec: float):
        super().__init__(panel)
        self.p = panel
        self.pos = int(round(start_sec * al.SR))       # may be negative: count-in
        self.start = self.pos
        self.finished = False
        self._click = al.click_bar(panel.project["bpm"], panel.project["beats_per_bar"]) if start_sec < panel.playhead else None
        self._click_at = self.pos

    def isSequential(self):
        return True

    def bytesAvailable(self):
        return 1 << 20

    def heard_sec(self) -> float:
        lat = 0.0
        sink = self.p.sink
        if sink is not None:
            lat = (sink.bufferSize() - sink.bytesFree()) / 4 / al.SR
        return self.pos / al.SR - lat

    def readData(self, maxlen):
        n = max(0, int(maxlen) // 4)
        if n == 0:
            return bytes()
        out = np.zeros((n, 2), np.float32)
        lp = self.p.project.get("loop")
        looping = self.p.loop_b.isChecked() and lp and self.p.recorder is None
        done = 0
        while done < n:
            if self.pos < 0:                            # count-in
                k = min(n - done, -self.pos)
                if self._click is not None:
                    a = self.pos - self._click_at
                    seg = self._click[a:a + k]
                    out[done:done + len(seg)] += seg
                self.pos += k
                done += k
                continue
            end = int(lp[1] * al.SR) if looping else self.p.live.length
            k = min(n - done, max(0, end - self.pos))
            if k <= 0:
                if looping:
                    self.pos = int(lp[0] * al.SR)
                    continue
                self.finished = True
                break
            out[done:done + k] = self.p.live.block(self.pos, k)
            self.pos += k
            done += k
        return al.to_int16(out)

    def writeData(self, data):
        return 0


class ArrangePanel(QWidget, JobHost, TourHost):
    TOUR_PAGE = "arrange"
    rendered = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.project = ar.new_project()
        self.history = ar.History(self.project)
        self.path = None
        self.dirty = False
        self.playhead = 0.0
        self.sel_track = None
        self._play_from = 0.0
        self._playing = False
        self._play_file = None
        self.player = Player(self)
        self.player.position.connect(self._on_pos)
        self.player.stopped.connect(self._on_stopped)
        # ⚡ live ਇੰਜਣ (2026-11-22): ਵਜਾਉਂਦਿਆਂ ਹਰ ਤਬਦੀਲੀ ਸੁਣਦੀ ਹੈ
        self.live = al.LiveMixer(self.project)
        self.sink = None
        self.feed = None
        self.recorder = None
        self.mic = None
        self._rec_dev = None
        self._live_mode = False
        self.meter_timer = QTimer(self)
        self.meter_timer.setInterval(40)
        self.meter_timer.timeout.connect(self._tick)
        self._pv_timer = QTimer(self)
        self._pv_timer.setSingleShot(True)
        self._pv_timer.setInterval(250)
        self._pv_timer.timeout.connect(self._preview_now)
        self._pv_busy = False
        self._pv_last = 0.0
        self._pv_file = os.path.join(tempfile.gettempdir(), f"amrit_arrange_pv_{os.getpid()}.png")
        self._build()
        self._rebuild()

    # ── UI ──
    def _build(self):
        L = QVBoxLayout(self)
        L.setContentsMargins(6, 6, 6, 6)
        L.setSpacing(4)
        r1 = QHBoxLayout()
        title = QLabel("🎚 ਅਰੇਂਜ · Arrange")
        title.setStyleSheet("color:#F4A848;font-weight:bold;font-size:15px;")
        r1.addWidget(title)
        self.add_audio_b = btn("➕🎙 ਆਵਾਜ਼", tip="ਨਵਾਂ ਆਵਾਜ਼ ਟ੍ਰੈਕ · new audio track", slot=lambda: self.add_track("audio"))
        self.add_notes_b = btn("➕🎹 ਧੁਨ", tip="ਨਵਾਂ ਨੋਟਸ ਟ੍ਰੈਕ (ਸਾਜ਼ ਨਾਲ) · new notes track", slot=lambda: self.add_track("notes"))
        self.add_video_b = btn("➕🎬 ਵੀਡੀਓ", tip="ਨਵਾਂ ਵੀਡੀਓ ਟ੍ਰੈਕ · new video track", slot=lambda: self.add_track("video"))
        self.import_b = btn("📂 ਫ਼ਾਈਲ ਪਾਓ", tip="ਆਵਾਜ਼ / ਵੀਡੀਓ / ਤਸਵੀਰ / MIDI ਫ਼ਾਈਲਾਂ ਪਾਓ (ਖਿੱਚ ਕੇ ਛੱਡ ਵੀ ਸਕਦੇ ਹੋ) · import files", slot=self._import)
        self.title_b = btn("🅣 ਸਿਰਲੇਖ", tip="ਤਸਵੀਰ ਉੱਤੇ ਲਿਖਤ (playhead ਤੋਂ) · a title on the picture", slot=self.add_title)
        for b in (self.add_audio_b, self.add_notes_b, self.add_video_b, self.import_b, self.title_b):
            r1.addWidget(b)
        r1.addStretch(1)
        self.undo_b = btn("↶", tip="ਵਾਪਸ · undo (Ctrl+Z)", slot=self.undo)
        self.redo_b = btn("↷", tip="ਮੁੜ · redo (Ctrl+Shift+Z)", slot=self.redo)
        self.new_b = btn("🆕", tip="ਨਵਾਂ ਗੀਤ · new project", slot=self.new_project)
        self.open_b = btn("📂 ਖੋਲ੍ਹੋ", tip="ਪ੍ਰੋਜੈਕਟ ਖੋਲ੍ਹੋ · open project (.amritsong)", slot=self._open)
        self.save_b = btn("💾 ਸੰਭਾਲੋ", "#00aaff", tip="ਪ੍ਰੋਜੈਕਟ ਸੰਭਾਲੋ · save project", slot=self._save)
        for b in (self.undo_b, self.redo_b, self.new_b, self.open_b, self.save_b):
            r1.addWidget(b)
        r1.addWidget(self.tour_button() if hasattr(self, "tour_button") and Step else QLabel(""))
        L.addLayout(r1)

        r2 = QHBoxLayout()
        self.play_b = btn("▶", "#00e676", tip="ਵਜਾਓ / ਰੋਕੋ · play / pause (Space)", slot=self.toggle_play)
        self.stop_b = btn("⏹", tip="ਰੋਕੋ, ਸ਼ੁਰੂ ਉੱਤੇ · stop", slot=self.stop)
        self.loop_b = QPushButton("🔁")
        self.loop_b.setCheckable(True)
        self.loop_b.setToolTip("ਦੁਹਰਾਓ (ruler ਉੱਤੇ Shift+ਖਿੱਚ ਕੇ ਹਿੱਸਾ ਚੁਣੋ) · loop the range")
        self.time_l = QLabel("0:00.00")
        self.time_l.setStyleSheet("color:#e8e8f0;font-family:Menlo,monospace;font-size:14px;padding:0 8px;")
        self.bpm = QDoubleSpinBox()
        self.bpm.setRange(30, 300)
        self.bpm.setDecimals(1)
        self.bpm.setSuffix(" BPM")
        self.bpm.editingFinished.connect(self._bpm_changed)
        self.bpb = QSpinBox()
        self.bpb.setRange(1, 16)
        self.bpb.setPrefix("ਤਾਲ ")
        self.bpb.setToolTip("ਇੱਕ ਬਾਰ ਵਿੱਚ ਬੀਟਾਂ (ਤੀਨਤਾਲ ਲਈ 16, ਕਹਿਰਵਾ 8, ਦਾਦਰਾ 6) · beats per bar")
        self.bpb.editingFinished.connect(self._bpb_changed)
        self.grid_c = QComboBox()
        for lab, k in GRIDS:
            self.grid_c.addItem(lab, k)
        self.grid_c.setToolTip("ਖਿੱਚਣ ਵੇਲੇ ਕਿਸ ਉੱਤੇ ਟਿਕੇ · snap")
        self.auto_b = QPushButton("〽")
        self.auto_b.setCheckable(True)
        self.auto_b.setToolTip("ਚੁਣੇ ਟ੍ਰੈਕ ਦੀ ਉੱਚਾਈ ਦੀ ਲਕੀਰ (automation): ਕਲਿੱਕ = ਬਿੰਦੂ, ਖਿੱਚੋ, ਸੱਜਾ ਕਲਿੱਕ = ਹਟਾਓ")
        self.auto_b.toggled.connect(self._auto_toggle)
        zo = btn("−", tip="ਦੂਰ · zoom out (Ctrl+ਪਹੀਆ)", slot=lambda: self.zoom(1 / 1.4))
        zi = btn("+", tip="ਨੇੜੇ · zoom in", slot=lambda: self.zoom(1.4))
        self.rec_b = btn("⏺", "#ff3b3b", tip="Mic ਤੋਂ record (⏺ ਵਾਲੇ ਟ੍ਰੈਕ ਉੱਤੇ, playhead ਤੋਂ; ਗੀਤ ਨਾਲ-ਨਾਲ ਵੱਜਦਾ ਹੈ) · record", slot=self.toggle_record)
        self.count_in = QCheckBox("1 ਬਾਰ")
        self.count_in.setToolTip("Recording ਤੋਂ ਪਹਿਲਾਂ ਇੱਕ ਬਾਰ ਦੀ ਗਿਣਤੀ (click) · one bar count-in")
        self.latency = QSpinBox()
        self.latency.setRange(0, 500)
        self.latency.setSuffix(" ms")
        self.latency.setToolTip("Recording ਨੂੰ ਇੰਨਾ ਪਹਿਲਾਂ ਰੱਖੋ (sound card ਦੀ ਦੇਰੀ). ਇੱਕ ਵਾਰ ਤਾੜੀ ਨਾਲ ਮਿਲਾ ਲਓ · input latency")
        self.latency.valueChanged.connect(lambda v: self.project["master"].__setitem__("latency_ms", int(v)))
        self.master_meter = Meter(self)
        self.master_meter.setToolTip("Master ਪੱਧਰ · master level")
        for w in (self.play_b, self.stop_b, self.rec_b, self.count_in, self.latency, self.loop_b, self.time_l, self.master_meter,
                  self.bpm, self.bpb, self.grid_c, self.auto_b, zo, zi):
            r2.addWidget(w)
        r2.addStretch(1)
        self.target = QComboBox()
        for lab, v in (("Master: ਜਿਵੇਂ ਹੈ", None), ("−14 LUFS (YouTube/Spotify)", -14.0), ("−16 LUFS (Apple)", -16.0),
                       ("−18 LUFS (ਕਥਾ/ਆਡੀਓਬੁੱਕ)", -18.0)):
            self.target.addItem(lab, v)
        self.target.setToolTip("ਪੂਰੇ mix ਦੀ ਉੱਚਾਈ · master loudness (peak −1 dBTP ਤੋਂ ਹੇਠਾਂ ਰੱਖੀ ਜਾਂਦੀ ਹੈ)")
        self.target.currentIndexChanged.connect(self._target)
        self.render_b = btn("🎚 Render", "#F4A848", tip="ਪੂਰਾ mix ਇੱਕ ਫ਼ਾਈਲ ਵਿੱਚ (WAV / MP3 / FLAC)", slot=self._render)
        self.stems_b = btn("🎛 Stems", tip="ਹਰ ਟ੍ਰੈਕ ਵੱਖਰੀ ਫ਼ਾਈਲ (ਜੋੜੋ ਤਾਂ mix ਬਣੇ) · one file per track", slot=self._stems)
        self.video_b = btn("🎬 ਵੀਡੀਓ", tip="ਵੀਡੀਓ ਟ੍ਰੈਕ ਦੀ ਤਸਵੀਰ + ਇਹ mix → MP4", slot=self._video)
        self.aspect = QComboBox()
        for k, lab in av.ASPECT_LABEL.items():
            self.aspect.addItem(lab, k)
        self.aspect.setToolTip("ਵੀਡੀਓ ਦਾ ਆਕਾਰ · picture shape (Shorts / Reels = 9:16)")
        self.aspect.currentIndexChanged.connect(self._aspect_changed)
        self.cc_b = btn("💬", tip="ਸੁਰਖੀਆਂ (subtitles) ਤਸਵੀਰ ਉੱਤੇ: .srt ਪਾਓ ਜਾਂ ਕਿਸੇ ਟ੍ਰੈਕ ਦੀ ਬੋਲੀ ਤੋਂ ਬਣਾਓ · captions",
                        slot=self._captions_menu)
        for w in (self.target, self.render_b, self.stems_b, self.aspect, self.cc_b, self.video_b):
            r2.addWidget(w)
        L.addLayout(r2)

        # ── tracks + timeline ──
        body = QHBoxLayout()
        body.setSpacing(0)
        self.head_wrap = QWidget()
        self.head_col = QVBoxLayout(self.head_wrap)
        self.head_col.setContentsMargins(0, 0, 0, 0)
        self.head_col.setSpacing(0)
        self.tl = Timeline(self)
        self.tl.edited.connect(self.commit)
        self.tl.seek.connect(self.set_playhead)
        self.tl.open_notes.connect(self.edit_notes)
        self.tl.files_dropped.connect(self.drop_files)
        self.tl.clip_selected.connect(lambda cid: self._sel_info(cid))
        holder = QWidget()
        holder.setObjectName("arrHolder")
        holder.setStyleSheet("QWidget#arrHolder{background:#0e1020;}")
        hl = QHBoxLayout(holder)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        hl.addWidget(self.head_wrap, 0, Qt.AlignTop)
        hl.addWidget(self.tl, 1)
        self.vscroll = QScrollArea()
        self.vscroll.setWidget(holder)
        self.vscroll.setWidgetResizable(True)
        self.vscroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body.addWidget(self.vscroll, 1)
        self.preview = QLabel("")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setFixedWidth(330)
        self.preview.setMinimumHeight(190)
        self.preview.setStyleSheet("background:#000;border:1px solid #262a40;color:#8a8fb0;font-size:11px;")
        self.preview.setToolTip("Playhead ਉੱਤੇ ਤਸਵੀਰ — export ਵਾਲੇ ਢੰਗ ਨਾਲ ਹੀ ਬਣੀ · the picture at the playhead, made the export's way")
        self.preview.hide()
        body.addWidget(self.preview, 0, Qt.AlignTop)
        L.addLayout(body, 1)
        self.hbar = QScrollBar(Qt.Horizontal)
        self.hbar.valueChanged.connect(self._hscroll)
        L.addWidget(self.hbar)
        self.empty = QLabel("⬆ ਆਵਾਜ਼, ਵੀਡੀਓ ਜਾਂ MIDI ਫ਼ਾਈਲਾਂ ਇੱਥੇ ਖਿੱਚ ਕੇ ਛੱਡੋ — ਹਰ ਫ਼ਾਈਲ ਆਪਣਾ ਟ੍ਰੈਕ ਬਣੇਗੀ.\n"
                            "ਜਾਂ ➕🎹 ਧੁਨ ਨਾਲ ਆਪਣੀ ਧੁਨ ਲਿਖੋ (ਖ਼ਾਲੀ ਥਾਂ ਉੱਤੇ double-click).   Drop audio, video or MIDI files here.")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setStyleSheet("color:#8a8fb0;font-size:13px;padding:10px;")
        L.addWidget(self.empty)
        foot = QHBoxLayout()
        self.info = QLabel("")
        self.info.setStyleSheet("color:#9aa1c2;font-size:11px;")
        bar, status = self.busy_widgets()
        bar.setMaximumWidth(160)
        foot.addWidget(self.info, 1)
        foot.addWidget(status, 2)
        foot.addWidget(bar)
        L.addLayout(foot)

        for seq, fn in (("Space", self.toggle_play), ("S", self.split_selected), ("Delete", self.delete_selected),
                        ("Backspace", self.delete_selected), ("Ctrl+D", self.duplicate_selected),
                        (QKeySequence.Undo, self.undo), (QKeySequence.Redo, self.redo), ("Ctrl+Shift+Z", self.redo),
                        (QKeySequence.Save, self._save)):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.drop_files([u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile()], None, self.playhead)

    # ── state ──
    def grid(self):
        return self.grid_c.currentData()

    def _rebuild(self):
        """Track headers from the project (after load / undo / add / remove)."""
        while self.head_col.count():
            w = self.head_col.takeAt(0).widget()
            if w:
                w.deleteLater()
        sp = QWidget()
        sp.setFixedSize(HEAD_W, RULER_H)
        sp.setStyleSheet("background:#1a1d33;")
        self.head_col.addWidget(sp)
        self.headers = {}
        for tr in self.project["tracks"]:
            h = TrackHeader(tr)
            h.changed.connect(self._header_changed)
            h.live.connect(self._live_param)
            h.selected.connect(self.select_track)
            h.settings.connect(self.track_settings)
            self.head_col.addWidget(h)
            self.headers[tr["id"]] = h
        self.head_col.addStretch(1)
        self.bpm.blockSignals(True)
        self.bpm.setValue(self.project["bpm"])
        self.bpm.blockSignals(False)
        self.bpb.blockSignals(True)
        self.bpb.setValue(self.project["beats_per_bar"])
        self.bpb.blockSignals(False)
        self.target.blockSignals(True)
        self.target.setCurrentIndex(max(0, self.target.findData(self.project["master"].get("target_lufs"))))
        self.target.blockSignals(False)
        self.latency.blockSignals(True)
        self.latency.setValue(int(self.project["master"].get("latency_ms", 0)))
        self.latency.blockSignals(False)
        self.live.update(self.project)
        if self.sel_track not in {t["id"] for t in self.project["tracks"]}:
            self.sel_track = self.project["tracks"][0]["id"] if self.project["tracks"] else None
        self.empty.setVisible(not self.project["tracks"])
        self.tl.update_size()
        self.sync_scroll()
        self._update_title()

    def _update_title(self):
        n = len(self.project["tracks"])
        cl = sum(len(t["clips"]) for t in self.project["tracks"])
        name = Path(self.path).stem if self.path else self.project["name"]
        self.info.setText(f"{'● ' if self.dirty else ''}{name} · {n} ਟ੍ਰੈਕ · {cl} clips · {_fmt(ar.project_length(self.project))}")
        self.undo_b.setEnabled(self.history.can_undo())
        self.redo_b.setEnabled(self.history.can_redo())
        if hasattr(self, "aspect"):
            k = av.settings(self.project)["aspect"]
            if self.aspect.currentData() != k:
                self.aspect.blockSignals(True)
                self.aspect.setCurrentIndex(max(0, self.aspect.findData(k)))
                self.aspect.blockSignals(False)
            self.preview_soon()

    def commit(self, label: str = "edit", rebuild: bool = False):
        """One undo step after a change."""
        self.history.push(self.project, label)
        self.dirty = True
        self.live.update(self.project)
        if rebuild:
            self._rebuild()
        else:
            self.tl.update_size()
            self.sync_scroll()
            self._update_title()

    def _live_param(self, tid, key, val):
        """While a slider moves: heard at once (the undo step comes when it is released)."""
        with self.live.lock:
            tr = next((t for t in self.live.project["tracks"] if t["id"] == tid), None)
            if tr is not None:
                tr[key] = val

    def _header_changed(self, tid, label):
        self.commit(label)
        self.tl.update()

    def select_track(self, tid):
        self.sel_track = tid
        for k, h in getattr(self, "headers", {}).items():
            tr = ar.track(self.project, k)
            h.setStyleSheet(f"QFrame#th{{background:{'#20253d' if k == tid else '#151827'};border-bottom:1px solid #262a40;"
                            f"border-left:4px solid {tr['color']};}}QLabel{{color:#c8cbe0;}}")
        self.tl.update()

    def sync_scroll(self):
        L = ar.project_length(self.project)
        vis = max(1.0, self.tl.width() / self.tl.pps)
        self.hbar.blockSignals(True)
        self.hbar.setRange(0, int(max(0.0, L + 30 - vis) * 10))
        self.hbar.setPageStep(int(vis * 10))
        self.hbar.setValue(int(self.tl.x0 * 10))
        self.hbar.blockSignals(False)

    def _hscroll(self, v):
        self.tl.x0 = v / 10
        self.tl.update()

    def zoom(self, f):
        c = self.tl.x0 + self.tl.width() / self.tl.pps / 2
        self.tl.pps = float(min(800, max(4, self.tl.pps * f)))
        self.tl.x0 = max(0.0, c - self.tl.width() / self.tl.pps / 2)
        self.sync_scroll()
        self.tl.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.sync_scroll()

    # ── tracks & clips ──
    def add_track(self, kind, name=""):
        t = ar.new_track(self.project, kind, name)
        self.sel_track = t["id"]
        self.commit(f"ਨਵਾਂ ਟ੍ਰੈਕ ({kind})", rebuild=True)
        return t

    def track_settings(self, tid):
        tr = ar.track(self.project, tid)
        d = TrackSettings(self.project, tr, self)
        if d.exec() != QDialog.Accepted:
            return
        if d.delete.isChecked():
            ar.remove_track(self.project, tid)
            self.commit("ਟ੍ਰੈਕ ਹਟਾਇਆ", rebuild=True)
            return
        d.apply(tr)
        self.commit("ਟ੍ਰੈਕ ਸੈਟਿੰਗ")
        self.tl.update()

    def drop_files(self, paths, tid, t):
        """Files onto the timeline. Returns the clips made."""
        made = []
        for p in paths:
            ext = Path(p).suffix.lower()
            try:
                if ext == ar.PROJECT_EXT:
                    self.open_project(p)
                    return []
                if ext in MID_EXT:
                    ts = ar.import_midi(self.project, p)
                    made += [c for tr in ts for c in tr["clips"]]
                    continue
                if ext in av.IMAGE_EXT:
                    tr = ar.track(self.project, tid) if tid else None
                    if tr is None or tr["kind"] != "video":
                        tr = self._top_video_track(Path(p).stem[:24])
                    made.append(av.add_image_clip(self.project, tr, p, t))
                    t += made[-1]["length"]                     # several photos: one after another
                    tid = tr["id"]
                    continue
                if ext not in ar.AUDIO_EXT | ar.VIDEO_EXT:
                    self.status.setText(f"⚠️ ਇਹ ਫ਼ਾਈਲ ਨਹੀਂ ਪਾਈ ਜਾ ਸਕਦੀ: {Path(p).name}")
                    continue
                tr = ar.track(self.project, tid) if tid else None
                if tr is None or tr["kind"] == "notes" or (tr["kind"] == "video" and ext not in ar.VIDEO_EXT):
                    kind = "video" if ext in ar.VIDEO_EXT and ar.has_video(p) else "audio"
                    tr = ar.new_track(self.project, kind, Path(p).stem[:24])
                c = ar.add_file_clip(self.project, tr, p, t)
                made.append(c)
                tid = None                        # ਅਗਲੀ ਫ਼ਾਈਲ ਆਪਣੇ ਟ੍ਰੈਕ ਉੱਤੇ
            except Exception as e:
                self.status.setText(f"❌ {Path(p).name}: {str(e)[:120]}")
        if made:
            self.tl.sel = made[-1]["id"]
            self.commit(f"{len(made)} ਫ਼ਾਈਲ(ਾਂ) ਪਾਈਆਂ", rebuild=True)
            self.status.setText(f"✅ {len(made)} clip(s) ਪਾਏ")
        return made

    def _import(self):
        ps = pick_open(self, "ਆਵਾਜ਼ / ਵੀਡੀਓ / ਤਸਵੀਰ / MIDI", "any", multi=True)
        if ps:
            self.drop_files(ps, self.sel_track, self.playhead)

    def _sel(self):
        if not self.tl.sel:
            return None, None
        try:
            return ar.find_clip(self.project, self.tl.sel)
        except KeyError:
            self.tl.sel = None
            return None, None

    def _sel_info(self, cid):
        tr, c = self._sel()
        if c:
            self.status.setText(f"{c.get('name', '')}: {_fmt(c['start'])} → {_fmt(ar.clip_end(c))} · gain {c['gain_db']:+.1f} dB"
                                + (f" · fade {c['fade_in']:.2f}/{c['fade_out']:.2f}s" if c['fade_in'] or c['fade_out'] else ""))

    def split_at(self, cid, t):
        try:
            ar.split_clip(self.project, cid, t)
        except ValueError as e:
            self.status.setText(f"⚠️ {e}")
            return
        self.commit("ਕੱਟ (split)")

    def split_selected(self):
        tr, c = self._sel()
        if c:
            self.split_at(c["id"], self.playhead)

    def duplicate(self, cid):
        d = ar.duplicate_clip(self.project, cid)
        self.tl.sel = d["id"]
        self.commit("ਦੁਹਰਾਇਆ")

    def duplicate_selected(self):
        tr, c = self._sel()
        if c:
            self.duplicate(c["id"])

    def delete_clip(self, cid):
        ar.delete_clip(self.project, cid)
        if self.tl.sel == cid:
            self.tl.sel = None
        self.commit("ਹਟਾਇਆ")

    def delete_selected(self):
        tr, c = self._sel()
        if c:
            self.delete_clip(c["id"])

    def toggle_clip_mute(self, cid):
        _, c = ar.find_clip(self.project, cid)
        c["mute"] = not c.get("mute")
        self.commit("clip mute")
        self.tl.update()

    def clip_gain(self, cid):
        from PySide6.QtWidgets import QInputDialog
        _, c = ar.find_clip(self.project, cid)
        v, ok = QInputDialog.getDouble(self, "Gain", "dB", c["gain_db"], -48, 24, 1)
        if ok:
            c["gain_db"] = float(v)
            self.commit("gain")
            self.tl.update()

    def fade_shape(self, cid, shape):
        _, c = ar.find_clip(self.project, cid)
        c["fade_in_shape"] = c["fade_out_shape"] = shape
        self.commit("ਫੇਡ ਸ਼ਕਲ")

    def edit_notes(self, cid):
        tr, c = ar.find_clip(self.project, cid)
        d = NoteEditor(self.project, tr, c, self)
        if d.exec() != QDialog.Accepted:
            return
        r = d.result_clip()
        c["notes"], c["length"] = r["notes"], r["length"]
        tr["instrument"] = r["instrument"]
        self.commit("ਨੋਟ ਬਦਲੇ")
        self.tl.update()

    def _auto_toggle(self, on):
        self.tl.auto_on = on
        if on and not self.sel_track and self.project["tracks"]:
            self.sel_track = self.project["tracks"][0]["id"]
        self.tl.update()

    def _bpm_changed(self):
        if abs(self.bpm.value() - self.project["bpm"]) > 1e-6:
            old = self.project["bpm"]
            self.project["bpm"] = float(self.bpm.value())
            for t in self.project["tracks"]:          # ਨੋਟਸ ਬੀਟਾਂ ਵਿੱਚ ਹਨ: ਉਨ੍ਹਾਂ ਦੇ clips ਨਵੀਂ ਰਫ਼ਤਾਰ ਮੁਤਾਬਕ
                for c in t["clips"]:
                    if c["type"] == "notes":
                        c["start"] *= old / self.project["bpm"]
                        c["length"] *= old / self.project["bpm"]
                        c["offset"] *= old / self.project["bpm"]
            self.commit("BPM")

    def _bpb_changed(self):
        if self.bpb.value() != self.project["beats_per_bar"]:
            self.project["beats_per_bar"] = int(self.bpb.value())
            self.commit("ਤਾਲ")

    def _target(self):
        self.project["master"]["target_lufs"] = self.target.currentData()
        self.commit("master")

    # ── undo ──
    def undo(self):
        r = self.history.undo()
        if r:
            self.project, label = r
            self.dirty = True
            self._rebuild()
            self.status.setText(f"↶ {label}")

    def redo(self):
        r = self.history.redo()
        if r:
            self.project, label = r
            self.dirty = True
            self._rebuild()
            self.status.setText(f"↷ {label}")

    # ── playback ──
    def set_playhead(self, t):
        self.playhead = max(0.0, float(t))
        self.time_l.setText(_fmt(self.playhead))
        if self._playing:
            self.stop(keep=True)
            self.play()
        self.tl.update()
        self.preview_soon()

    def _on_pos(self, s):
        if self._playing:
            self.playhead = self._play_from + s
            self.time_l.setText(_fmt(self.playhead))
            lp = self.project.get("loop")
            if self.loop_b.isChecked() and lp and self.playhead >= lp[1]:
                self.playhead = lp[0]
                self.player.seek(0.0)
            x = self.tl.t_to_x(self.playhead)
            if x > self.tl.width() * 0.92:
                self.tl.x0 = self.playhead - self.tl.width() * 0.1 / self.tl.pps
                self.sync_scroll()
            self.tl.update()

    def _on_stopped(self):
        if self._playing and self.loop_b.isChecked() and self.project.get("loop"):
            self.player.play(self._play_file)
            self.playhead = self._play_from
            return
        if self._playing and self.player.at_end():
            self._playing = False
            self.play_b.setText("▶")

    def toggle_play(self):
        if self._playing:
            self.stop(keep=True)
        else:
            self.play()

    def _out_device(self):
        try:
            from PySide6.QtMultimedia import QMediaDevices
            d = QMediaDevices.defaultAudioOutput()
            return None if d.isNull() else d
        except Exception:
            return None

    def play(self):
        if not any(t["clips"] for t in self.project["tracks"]):
            self.status.setText("ਪਹਿਲਾਂ ਕੋਈ ਫ਼ਾਈਲ ਜਾਂ ਧੁਨ ਪਾਓ · add a file or notes first")
            return
        dev = self._out_device()
        if dev is None:
            return self._play_render()
        self.live.update(self.project, background=False) if not self.live.pre else self.live.update(self.project)
        lp = self.project.get("loop")
        if self.loop_b.isChecked() and lp and not (lp[0] <= self.playhead < lp[1]):
            self.playhead = lp[0]
        pre_roll = 0.0
        if self.recorder is not None and self.count_in.isChecked():
            pre_roll = 60.0 / self.project["bpm"] * self.project["beats_per_bar"]
        self.start_live(dev, self.playhead - pre_roll)

    def start_live(self, dev, start_sec):
        from PySide6.QtMultimedia import QAudioFormat, QAudioSink
        fmt = QAudioFormat()
        fmt.setSampleRate(al.SR)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.Int16)
        self.feed = LiveFeed(self, start_sec)
        self.feed.open(QIODevice.ReadOnly)
        self.sink = QAudioSink(dev, fmt, self)
        self.sink.setBufferSize(int(al.SR * 4 * 0.08))        # ~80 ms
        self.sink.start(self.feed)
        self._live_mode = True
        self._playing = True
        self.play_b.setText("⏸")
        self.meter_timer.start()
        self.status.setText("▶ ⚡ live — ਵਜਾਉਂਦਿਆਂ ਤਬਦੀਲੀ ਸੁਣਦੀ ਹੈ · changes are heard while playing")

    def _tick(self):
        """Meters, playhead, end of song (UI thread, 25 times a second)."""
        if self.feed is None:
            return
        self.playhead = max(0.0, self.feed.heard_sec())
        self.time_l.setText(_fmt(self.playhead))
        for tid, h in getattr(self, "headers", {}).items():
            l, r = self.live.peaks.get(tid, (0.0, 0.0))
            h.meter.set(l, r)
        self.master_meter.set(*self.live.master_peak)
        if self.preview.isVisible() and not self._pv_busy and time.time() - self._pv_last > 0.4:
            self._preview_now()
        x = self.tl.t_to_x(self.playhead)
        if x > self.tl.width() * 0.92:
            self.tl.x0 = self.playhead - self.tl.width() * 0.1 / self.tl.pps
            self.sync_scroll()
        self.tl.update()
        if self.feed.finished and self.recorder is None:
            self.stop(keep=True)

    def _play_render(self):
        """No sound output found (or a test): render the mix and play the file, as before."""
        lp = self.project.get("loop")
        if self.loop_b.isChecked() and lp:
            start, end = lp
            if not (lp[0] <= self.playhead < lp[1]):
                self.playhead = lp[0]
        else:
            start, end = self.playhead, ar.project_length(self.project)
        if end - start < 0.05:
            start = self.playhead = 0.0
            end = ar.project_length(self.project)
        out = os.path.join(tempfile.gettempdir(), f"amrit_arrange_play_{os.getpid()}_{int(time.time() * 1000) % 100000}.wav")
        proj = ar.copy.deepcopy(self.project)
        play_start = self.playhead if (self.loop_b.isChecked() and lp) else start

        def work(progress=None):
            y = ar.mix(proj, start, end, progress=progress)
            ar._write(out, y, bits=16)
            return out

        def done(path):
            old = self._play_file
            self._play_file = path
            self._play_from = start
            self._playing = True
            self._live_mode = False
            self.play_b.setText("⏸")
            self.player.play(path, start=max(0.0, play_start - start))
            self.status.setText("▶ ਵੱਜ ਰਿਹਾ ਹੈ · playing")
            if old and old != path:
                try:
                    os.remove(old)
                except OSError:
                    pass
        self.run_job(work, on_done=done, busy="🎚 mix ਬਣ ਰਿਹਾ ਹੈ… · mixing")

    def stop(self, keep=False):
        was = self._playing
        if self.recorder is not None:
            self.stop_record()
        self._playing = False
        if self.sink is not None:
            try:
                self.sink.stop()
            except Exception:
                pass
            self.sink = None
        if self.feed is not None:
            self.feed.close()
            self.feed = None
        self.meter_timer.stop()
        self._live_mode = False
        self.player.stop()
        self.play_b.setText("▶")
        if not keep and not was:
            self.playhead = 0.0
        self.time_l.setText(_fmt(self.playhead))
        self.tl.update()
        self.preview_soon()

    # ── ⏺ recording ──
    def armed_track(self):
        return next((t for t in self.project["tracks"] if t.get("armed") and t["kind"] == "audio"), None)

    def toggle_record(self):
        if self.recorder is not None:
            self.stop(keep=True)
        else:
            self.start_record()

    def start_record(self, source=None):
        """source=None → the default microphone; a test can feed bytes to _rec_bytes() itself."""
        tr = self.armed_track()
        if tr is None:
            tr = self.add_track("audio", "⏺ Recording")
            tr["armed"] = True
            self._rebuild()
        self.recorder = al.Recorder(al.SR, 1)
        pre = 60.0 / self.project["bpm"] * self.project["beats_per_bar"] if self.count_in.isChecked() else 0.0
        self.recorder.start_time = self.playhead - pre
        self._rec_pre = pre
        self._rec_track = tr["id"]
        if source is None:
            try:
                from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
                d = QMediaDevices.defaultAudioInput()
                if d.isNull():
                    raise RuntimeError("no microphone")
                fmt = QAudioFormat()
                fmt.setSampleRate(al.SR)
                fmt.setChannelCount(1)
                fmt.setSampleFormat(QAudioFormat.Int16)
                self.mic = QAudioSource(d, fmt, self)
                self._rec_dev = self.mic.start()
                self._rec_dev.readyRead.connect(lambda: self._rec_bytes(bytes(self._rec_dev.readAll())))
            except Exception as e:
                self.recorder = None
                QMessageBox.warning(self, "⏺", f"Mic ਨਹੀਂ ਮਿਲਿਆ · no microphone ({e}).\n"
                                              "Mac: System Settings → Privacy & Security → Microphone")
                return False
        self.rec_b.setText("⏹⏺")
        self.status.setText(f"⏺ {tr['name']} ਉੱਤੇ record ਹੋ ਰਿਹਾ ਹੈ… · recording")
        if not self._playing and self._out_device() is not None:
            self.play()
        self.meter_timer.start()
        return True

    def _rec_bytes(self, data: bytes):
        if self.recorder is not None and data:
            self.recorder.feed(al.from_int16(data, 1))

    def stop_record(self):
        rec, self.recorder = self.recorder, None
        if self.mic is not None:
            try:
                self.mic.stop()
            except Exception:
                pass
            self.mic, self._rec_dev = None, None
        self.rec_b.setText("⏺")
        if rec is None or rec.seconds() - getattr(self, "_rec_pre", 0.0) < 0.2:
            self.status.setText("⏺ ਕੁਝ record ਨਹੀਂ ਹੋਇਆ · nothing recorded")
            return None
        try:
            tr = ar.track(self.project, self._rec_track)
        except StopIteration:
            tr = self.add_track("audio", "⏺ Recording")
        base = Path(self.path).stem if self.path else self.project["name"]
        folder = (Path(self.path).parent if self.path else ROOT) / f"{base}_recordings"
        n = len(list(folder.glob("take_*.wav"))) + 1 if folder.exists() else 1
        path = str(folder / f"take_{n:02d}.wav")
        c = rec.to_clip(self.project, tr, path, float(self.project["master"].get("latency_ms", 0)), self._rec_pre)
        self.tl.sel = c["id"]
        self.commit(f"⏺ recording ({rec.seconds():.1f} s)")
        self.status.setText(f"⏺ ✅ {Path(path).name} · {rec.seconds():.1f} s → {tr['name']}")
        return c

    # ── files ──
    def new_project(self):
        if not self._ok_to_drop():
            return
        self.stop()
        self.project = ar.new_project()
        self.history = ar.History(self.project)
        self.path, self.dirty = None, False
        self._rebuild()

    def _ok_to_drop(self):
        if not self.dirty or not any(t["clips"] for t in self.project["tracks"]):
            return True
        r = QMessageBox.question(self, "ਸੰਭਾਲਿਆ ਨਹੀਂ", "ਇਸ ਗੀਤ ਦੀਆਂ ਤਬਦੀਲੀਆਂ ਸੰਭਾਲੀਆਂ ਨਹੀਂ. ਪਹਿਲਾਂ ਸੰਭਾਲਾਂ?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return bool(self._save())
        return r == QMessageBox.Discard

    def _save(self):
        p = self.path
        if not p:
            ROOT.mkdir(parents=True, exist_ok=True)
            p = pick_save(self, "ਪ੍ਰੋਜੈਕਟ ਸੰਭਾਲੋ", str(ROOT / (self.project["name"] + ar.PROJECT_EXT)),
                          f"Amrit song (*{ar.PROJECT_EXT})")
            if not p:
                return None
        return self.save_project(p)

    def save_project(self, p):
        self.path = ar.save(self.project, p)
        self.project["name"] = Path(self.path).stem
        self.dirty = False
        self._update_title()
        self.status.setText(f"💾 {Path(self.path).name}")
        return self.path

    def _open(self):
        if not self._ok_to_drop():
            return
        p, _ = QFileDialog.getOpenFileName(self, "ਪ੍ਰੋਜੈਕਟ ਖੋਲ੍ਹੋ", str(ROOT), f"Amrit song (*{ar.PROJECT_EXT})")
        if p:
            self.open_project(p)

    def open_project(self, p):
        self.stop()
        proj, missing = ar.load(p)
        self.project = proj
        self.history = ar.History(self.project)
        self.path, self.dirty = p, False
        self.tl.sel = None
        self.tl._peaks.clear()
        self._rebuild()
        if missing:
            self.status.setText(f"⚠️ {len(missing)} ਫ਼ਾਈਲ(ਾਂ) ਨਹੀਂ ਲੱਭੀਆਂ (ਲਾਲ clips): {Path(missing[0]).name}")
        else:
            self.status.setText(f"📂 {Path(p).name}")
        return missing

    def _out_name(self, ext):
        ROOT.mkdir(parents=True, exist_ok=True)
        base = Path(self.path).stem if self.path else self.project["name"]
        return str(ROOT / f"{base}{ext}")

    def _render(self):
        if not any(t["clips"] for t in self.project["tracks"]):
            return
        p = pick_save(self, "Render", self._out_name(".wav"), "WAV (*.wav);;MP3 (*.mp3);;FLAC (*.flac)")
        if p:
            self.render_to(p)

    def render_to(self, p):
        proj = ar.copy.deepcopy(self.project)
        self.run_job(ar.render, proj, p, on_done=lambda r: (self.status.setText(f"✅ {Path(r['file']).name} · {_fmt(r['seconds'])} · "
                                                                                 f"peak {r['peak_db']} dBFS"),
                                                             self.rendered.emit(r["file"])),
                     busy="🎚 Render…")

    def _stems(self):
        if not any(t["clips"] for t in self.project["tracks"]):
            return
        d = QFileDialog.getExistingDirectory(self, "Stems ਕਿੱਥੇ?", str(ROOT))
        if d:
            self.stems_to(os.path.join(d, (Path(self.path).stem if self.path else self.project["name"]) + "_stems"))

    def stems_to(self, d):
        proj = ar.copy.deepcopy(self.project)
        self.run_job(ar.stems, proj, d, on_done=lambda fs: self.status.setText(f"✅ {len(fs)} stems → {d}"), busy="🎛 Stems…")

    def _video(self):
        if not ar.video_clips(self.project):
            QMessageBox.information(self, "ਵੀਡੀਓ", "ਪਹਿਲਾਂ ਕੋਈ ਵੀਡੀਓ, ਤਸਵੀਰ ਜਾਂ 🅣 ਸਿਰਲੇਖ ਪਾਓ (ਉਹ 🎬 ਟ੍ਰੈਕ ਉੱਤੇ ਜਾਂਦੇ ਹਨ).")
            return
        p = pick_save(self, "ਵੀਡੀਓ", self._out_name(".mp4"), "MP4 (*.mp4)")
        if p:
            self.video_to(p)

    def video_to(self, p):
        proj = ar.copy.deepcopy(self.project)
        self.run_job(ar.export_video, proj, p, on_done=lambda r: (self.status.setText(f"✅ 🎬 {Path(r['file']).name}"),
                                                                  self.rendered.emit(r["file"])),
                     busy="🎬 ਵੀਡੀਓ ਬਣ ਰਿਹਾ ਹੈ…")

    # ── 🎬 picture (arrange_video.py) ──
    def _top_video_track(self, name=""):
        """The uppermost video track, or a new one at the top (drawn over the rest)."""
        vt = av.video_tracks(self.project)
        if vt:
            return vt[0]
        tr = ar.new_track(self.project, "video", name)
        self.project["tracks"].remove(tr)
        self.project["tracks"].insert(0, tr)
        return tr

    def _title_dialog(self, c=None):
        d = QDialog(self)
        d.setWindowTitle("🅣 ਸਿਰਲੇਖ · title")
        f = QFormLayout(d)
        txt = QPlainTextEdit((c or {}).get("text", ""))
        txt.setPlaceholderText("ਲਿਖਤ (ਗੁਰਮੁਖੀ ਠੀਕ ਜੁੜਦੀ ਹੈ) · text")
        txt.setMinimumHeight(80)
        size = QSpinBox()
        size.setRange(0, 400)
        size.setSpecialValueText("ਆਪੇ · auto")
        size.setValue(int((c or {}).get("font_px") or 0))
        pos = QComboBox()
        for k, lab in (("bottom", "⬇ ਹੇਠਾਂ · bottom"), ("middle", "⏺ ਵਿਚਕਾਰ · middle"), ("top", "⬆ ਉੱਪਰ · top")):
            pos.addItem(lab, k)
        pos.setCurrentIndex(max(0, pos.findData((c or {}).get("valign", "bottom"))))
        col = QComboBox()
        for k, lab in (("#FFFFFF", "⬜ ਚਿੱਟਾ · white"), ("#F4A848", "🟧 ਕੇਸਰੀ · saffron"), ("#FFD54F", "🟨 ਪੀਲਾ · yellow"),
                       ("#000000", "⬛ ਕਾਲਾ · black")):
            col.addItem(lab, k)
        col.setCurrentIndex(max(0, col.findData((c or {}).get("color", "#FFFFFF"))))
        box = QCheckBox("ਪਿੱਛੇ ਗੂੜ੍ਹੀ ਪੱਟੀ · dark band behind")
        box.setChecked((c or {}).get("box", True))
        secs = QDoubleSpinBox()
        secs.setRange(0.5, 600)
        secs.setValue(float((c or {}).get("length", 4.0)))
        secs.setSuffix(" s")
        f.addRow(txt)
        f.addRow("ਆਕਾਰ · size", size)
        f.addRow("ਥਾਂ · place", pos)
        f.addRow("ਰੰਗ · colour", col)
        f.addRow(box)
        f.addRow("ਸਮਾਂ · length", secs)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec() != QDialog.Accepted or not txt.toPlainText().strip():
            return None
        return {"text": txt.toPlainText().strip(), "font_px": size.value() or None, "valign": pos.currentData(),
                "color": col.currentData(), "box": box.isChecked(), "length": secs.value()}

    def add_title(self, values=None):
        """🅣 A title at the playhead on the uppermost video track. `values` skips the dialog (tests, other tabs)."""
        v = values or self._title_dialog()
        if not v:
            return None
        tr = next((t for t in av.video_tracks(self.project) if t.get("titles")), None)
        if tr is None:                                    # titles get their own track, over every picture
            tr = ar.new_track(self.project, "video", "🅣 ਸਿਰਲੇਖ")
            tr["titles"] = True
            self.project["tracks"].remove(tr)
            self.project["tracks"].insert(0, tr)
        c = av.add_title_clip(self.project, tr, v["text"], self.playhead, v.get("length", 4.0), v.get("font_px"),
                              v.get("color", "#FFFFFF"), v.get("valign", "bottom"), v.get("box", True))
        self.tl.sel = c["id"]
        self.commit("🅣 ਸਿਰਲੇਖ", rebuild=True)
        return c

    def edit_title(self, cid, values=None):
        tr, c = ar.find_clip(self.project, cid)
        v = values or self._title_dialog(c)
        if not v:
            return
        av.edit_title(c, **v)
        if v.get("length"):
            c["length"] = float(v["length"])
        self.commit("🅣 ਸਿਰਲੇਖ ਬਦਲਿਆ")
        self.tl.update()

    def dissolve(self, cid, seconds=av.MIX_DEFAULT):
        try:
            d = av.make_transition(self.project, cid, seconds)
        except ValueError as e:
            self.status.setText(f"⚠️ {e}")
            return 0.0
        self.commit("⟿ ਰਲਾਅ")
        self.tl.update()
        self.status.setText(f"⟿ {d:.2f} s ਰਲਾਅ · dissolve")
        return d

    def clip_layout(self, cid, layout=None, fit=None, opacity=None):
        _, c = ar.find_clip(self.project, cid)
        av.set_layout(c, layout, fit, opacity)
        self.commit("📐 ਥਾਂ")
        self.tl.update()

    def toggle_zoom(self, cid):
        _, c = ar.find_clip(self.project, cid)
        c["ken_burns"] = not c.get("ken_burns")
        self.commit("↗ zoom")
        self.tl.update()

    def _aspect_changed(self, _i):
        k = self.aspect.currentData()
        if k and av.settings(self.project)["aspect"] != k:
            av.set_aspect(self.project, k)
            self.commit(f"ਆਕਾਰ {k}")

    def _captions_menu(self):
        m = QMenu(self)
        cap = av.settings(self.project).get("captions")
        m.addAction("📄 ਸੁਰਖੀਆਂ ਦੀ ਫ਼ਾਈਲ (.srt) ਪਾਓ · load an .srt", self._captions_file)
        sm = m.addMenu("🗣 ਟ੍ਰੈਕ ਦੀ ਬੋਲੀ ਤੋਂ ਬਣਾਓ · from a track's speech")
        for tr in self.project["tracks"]:
            if tr["kind"] in ("audio", "video") and any(c.get("file") for c in tr["clips"]):
                sm.addAction(tr["name"], lambda tid=tr["id"]: self.captions_from_track(tid))
        if cap:
            m.addAction(f"✕ ਬੰਦ · off ({Path(cap['srt']).name})", lambda: self.set_captions(None))
        m.exec(self.cc_b.mapToGlobal(self.cc_b.rect().bottomLeft()))

    def _captions_file(self):
        p = pick_open(self, "ਸੁਰਖੀਆਂ (.srt)", "any")
        if p:
            self.set_captions(p)

    def set_captions(self, srt):
        try:
            n = av.set_captions(self.project, srt)
        except Exception as e:
            self.status.setText(f"❌ {str(e)[:120]}")
            return 0
        self.commit("💬 ਸੁਰਖੀਆਂ")
        self.status.setText(f"💬 {n} ਸਤਰਾਂ · lines" if srt else "💬 ਬੰਦ · off")
        return n

    def captions_from_track(self, tid):
        """Speech → text on one track's sound (as heard in the song), → .srt next to the project."""
        tr = ar.track(self.project, tid)
        proj = ar.copy.deepcopy(self.project)
        for t in proj["tracks"]:
            t["mute"] = t["id"] != tid
            t["solo"] = False
        base = Path(self.path).with_suffix("") if self.path else Path(tempfile.gettempdir()) / "amrit_arrange"
        wav, srt = f"{base}_{tr['name'][:20]}_speech.wav", f"{base}_{tr['name'][:20]}.srt"

        def work(progress=None):
            import media_lab
            ar.render(proj, wav, 0.0, ar.project_length(proj))
            r = media_lab.transcribe(wav, lang="pa", progress=progress)
            media_lab.write_srt(r["segments"], srt)
            return srt
        self.run_job(work, on_done=self.set_captions, busy="🗣 ਬੋਲੀ → ਲਿਖਤ… · speech to text")

    def preview_soon(self):
        if hasattr(self, "_pv_timer"):
            self._pv_timer.start()

    def _preview_now(self):
        if not av.has_picture(self.project):
            self.preview.hide()
            return
        self.preview.show()
        if self._pv_busy:
            self._pv_timer.start()
            return
        self._pv_busy, self._pv_last = True, time.time()
        proj, t, out = ar.copy.deepcopy(self.project), self.playhead, self._pv_file

        def run():
            try:
                av.frame_at(proj, t, out, width=320)
                ok = True
            except Exception as e:
                ok = str(e)[:200]
            QTimer.singleShot(0, self, lambda: self._preview_done(ok, t))
        threading.Thread(target=run, daemon=True).start()

    def _preview_done(self, ok, t):
        self._pv_busy = False
        if ok is True:
            pm = QPixmap(self._pv_file)
            self.preview.setPixmap(pm.scaled(self.preview.width() - 4, 600, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.preview_time = t
        else:
            self.preview.setText(f"⚠️ {ok}")

    # ── other tabs ──
    def add_from_path(self, path, kind=None):
        """Called from other tabs (Home / drop router): the file on a new track at the playhead."""
        return self.drop_files([path], None, self.playhead)

    def drop_actions(self, paths, url="", text=""):
        try:
            from drop_router import Action
        except Exception:
            return []
        ok = [p for p in paths if Path(p).suffix.lower() in ar.AUDIO_EXT | ar.VIDEO_EXT | MID_EXT | {ar.PROJECT_EXT}]
        if not ok:
            return []

        def run():
            made = self.drop_files(ok, None, self.playhead)
            return f"🎚 ਅਰੇਂਜ: {len(made)} clip(s) timeline ਉੱਤੇ" if made else "🎚 ਅਰੇਂਜ"
        return [Action(f"🎚 ਅਰੇਂਜ ਵਿੱਚ ਪਾਓ ({len(ok)}) · put on the Arrange timeline", run, self.tl, "", self.isVisible())]

    # ── tour ──
    def tour_steps(self):
        if not Step:
            return []
        return [Step(self.add_audio_b, "ਟ੍ਰੈਕ ਜੋੜੋ", "ਆਵਾਜ਼, ਧੁਨ (ਨੋਟਸ) ਜਾਂ ਵੀਡੀਓ ਦਾ ਟ੍ਰੈਕ. ਫ਼ਾਈਲਾਂ ਸਿੱਧੀਆਂ timeline ਉੱਤੇ ਖਿੱਚ ਕੇ ਵੀ ਛੱਡ ਸਕਦੇ ਹੋ."),
                Step(self.tl, "Timeline", "clip ਖਿੱਚੋ = ਹਿਲਾਓ, ਕਿਨਾਰੇ = ਕੱਟੋ, ਉੱਪਰਲੇ ਕੋਨੇ = fade. S = ਕੱਟ, Ctrl+D = ਦੁਹਰਾਓ, "
                                       "ਧੁਨ ਵਾਲੇ clip ਉੱਤੇ double-click = ਨੋਟ ਸੰਪਾਦਕ."),
                Step(self.play_b, "ਵਜਾਓ", "Space ਨਾਲ ਵੀ. ruler ਉੱਤੇ Shift+ਖਿੱਚ ਕੇ ਹਿੱਸਾ ਚੁਣੋ ਅਤੇ 🔁 ਨਾਲ ਦੁਹਰਾਓ."),
                Step(self.render_b, "ਬਾਹਰ ਕੱਢੋ", "ਪੂਰਾ mix, ਹਰ ਟ੍ਰੈਕ ਵੱਖਰਾ (stems), ਜਾਂ ਵੀਡੀਓ ਨਾਲ MP4. ⚙ ਵਿੱਚ 🦆 duck ਨਾਲ ਪਿੱਛੇ ਵਾਲਾ "
                                               "ਸੰਗੀਤ ਬੋਲਾਂ ਹੇਠਾਂ ਆਪੇ ਹੌਲੀ ਹੁੰਦਾ ਹੈ.")]

    def showEvent(self, e):
        super().showEvent(e)
        if hasattr(self, "tour_on_show"):
            self.tour_on_show()

    def shutdown(self):
        try:
            self.stop(keep=True)
            self.player.stop()
        except Exception:
            pass
