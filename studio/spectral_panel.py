# -*- coding: utf-8 -*-
"""
spectral_panel.py — 🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ · spectral repair by hand (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Idea from iZotope RX's spectral editor. The recording as a picture: time runs right, pitch goes up,
brighter = louder. Drag a box around one unwanted sound (a cough, a phone, a chair, a click the
automatic cleaners missed) and:

  🩹 Repair    fill the box from the sound just before and after it — the singing carries on
  🔉 Turn down the box only, by the dB you choose
  ▶ listen to the box (cleaned) · 🅰 the same spot in the original · ↶ ↷ undo / redo
  💾 a new 24-bit file — the original is never changed

Zoom with + / − (or Ctrl + wheel), scroll with the bar. "Full height" makes the box cover every pitch
(best for clicks and thumps). Engine: engines/restore/spectral_edit.py.
"""
from __future__ import annotations

import os
import tempfile

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QScrollBar, QSpinBox, QVBoxLayout, QWidget)

import spectral_edit as se
from tour import Step, TourHost
from ui_kit import DropZone, JobHost, Player, btn, heading, reveal, save_copy


def mmss(t):
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{t % 60:05.2f}"


class SpecView(QWidget):
    """The picture. Drag = box (time × pitch). Click = put the playhead there."""
    boxChanged = Signal()
    clicked = Signal(float)
    LEFT, BOTTOM = 52, 18

    def __init__(self, parent=None):
        super().__init__(parent)
        self.doc = None
        self.t0, self.t1 = 0.0, 1.0
        self.box = None                    # (t0, t1, f0, f1)
        self.full_height = False
        self.pos = None
        self._img = None
        self._key = None
        self._press = None
        self.setMinimumHeight(320)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)

    def set_doc(self, doc):
        self.doc = doc
        self.box = None
        self.pos = None
        self.t0, self.t1 = 0.0, (doc.duration if doc else 1.0)
        self._key = None
        self.update()

    def set_view(self, t0, t1):
        if not self.doc:
            return
        span = max(0.05, min(t1 - t0, self.doc.duration))
        t0 = min(max(0.0, t0), self.doc.duration - span)
        self.t0, self.t1 = t0, t0 + span
        self.update()

    # ── ਥਾਂ ↔ ਮੁੱਲ ──
    def _area(self):
        return QRectF(self.LEFT, 4, max(10, self.width() - self.LEFT - 6), max(10, self.height() - self.BOTTOM - 4))

    def x_of(self, t):
        a = self._area()
        return a.left() + (t - self.t0) / (self.t1 - self.t0) * a.width()

    def t_of(self, x):
        a = self._area()
        return self.t0 + min(max((x - a.left()) / a.width(), 0.0), 1.0) * (self.t1 - self.t0)

    def y_of(self, hz):
        a = self._area()
        return a.bottom() - self.doc.hz_to_y(hz) * a.height()

    def hz_of(self, y):
        a = self._area()
        return self.doc.y_to_hz(min(max((a.bottom() - y) / a.height(), 0.0), 1.0))

    # ── ਰੰਗ ──
    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0b0e1c"))
        a = self._area()
        if not self.doc:
            p.setPen(QColor("#6b7090"))
            p.drawText(self.rect(), Qt.AlignCenter, "ਰਿਕਾਰਡਿੰਗ ਛੱਡੋ — ਇੱਥੇ ਉਸਦੀ ਤਸਵੀਰ ਬਣੇਗੀ (ਸਮਾਂ → ਸੱਜੇ, ਸੁਰ ↑ ਉੱਪਰ, ਚਮਕ = ਉੱਚੀ)")
            return
        key = (round(self.t0, 4), round(self.t1, 4), int(a.width()), int(a.height()), self.doc.version)
        if key != self._key:
            arr = self.doc.image(self.t0, self.t1, int(a.width()), int(a.height()))
            self._arr = arr                                   # ਜਿਊਂਦਾ ਰੱਖੋ (QImage ਇਸੇ memory ਤੇ ਹੈ)
            self._img = QImage(arr.data, arr.shape[1], arr.shape[0], arr.shape[1] * 3, QImage.Format_RGB888)
            self._key = key
        p.drawImage(a.topLeft(), self._img)
        f = p.font()
        f.setPointSize(8)
        p.setFont(f)
        p.setPen(QColor("#8a90b8"))
        for hz in (50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000):
            if hz < self.doc.sr / 2:
                y = self.y_of(hz)
                p.drawText(QRectF(0, y - 7, self.LEFT - 6, 14), Qt.AlignRight | Qt.AlignVCenter,
                           f"{hz // 1000}k" if hz >= 1000 else str(hz))
                p.drawLine(int(a.left() - 3), int(y), int(a.left()), int(y))
        span = self.t1 - self.t0
        step = next(s for s in (0.1, 0.2, 0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600, 1800) if span / s <= 12)
        t = (int(self.t0 / step) + 1) * step
        while t < self.t1:
            x = self.x_of(t)
            p.drawLine(int(x), int(a.bottom()), int(x), int(a.bottom() + 3))
            p.drawText(QRectF(x - 30, a.bottom() + 3, 60, 14), Qt.AlignCenter, mmss(t) if step < 1 else mmss(t)[:-3])
            t += step
        if self.box:
            b0, b1, f0, f1 = self.box
            r = QRectF(self.x_of(b0), self.y_of(f1), self.x_of(b1) - self.x_of(b0), self.y_of(f0) - self.y_of(f1)).intersected(a)
            p.setBrush(QColor(255, 255, 255, 40))
            pen = QPen(QColor("#ffffff"))
            pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            p.drawRect(r)
        if self.pos is not None and self.t0 <= self.pos <= self.t1:
            pen = QPen(QColor("#00ff88"))
            pen.setWidthF(1.5)
            p.setPen(pen)
            x = int(self.x_of(self.pos))
            p.drawLine(x, int(a.top()), x, int(a.bottom()))

    # ── ਮਾਊਸ ──
    def mousePressEvent(self, e):
        if self.doc and e.button() == Qt.LeftButton:
            self._press = (e.position().x(), e.position().y())

    def _box_from(self, x0, y0, x1, y1):
        t0, t1 = sorted((self.t_of(x0), self.t_of(x1)))
        if self.full_height:
            f0, f1 = 0.0, self.doc.sr / 2
        else:
            f0, f1 = sorted((self.hz_of(y0), self.hz_of(y1)))
        return (round(t0, 4), round(t1, 4), round(f0, 1), round(f1, 1))

    def mouseMoveEvent(self, e):
        if self._press and (abs(e.position().x() - self._press[0]) > 3 or abs(e.position().y() - self._press[1]) > 3):
            self.box = self._box_from(*self._press, e.position().x(), e.position().y())
            self.update()

    def mouseReleaseEvent(self, e):
        if not self._press:
            return
        x0, y0 = self._press
        self._press = None
        if abs(e.position().x() - x0) > 3 or abs(e.position().y() - y0) > 3:
            self.box = self._box_from(x0, y0, e.position().x(), e.position().y())
            self.boxChanged.emit()
        else:
            self.clicked.emit(self.t_of(e.position().x()))
        self.update()

    def wheelEvent(self, e):
        if self.doc and (e.modifiers() & Qt.ControlModifier):
            c = self.t_of(e.position().x())
            k = 0.8 if e.angleDelta().y() > 0 else 1.25
            self.set_view(c - (c - self.t0) * k, c + (self.t1 - c) * k)
            self.boxChanged.emit()
            e.accept()
        else:
            super().wheelEvent(e)


class SpectralPanel(QWidget, JobHost, TourHost):
    TOUR_PAGE = "spectral"
    send_to_rescue = Signal(str)

    def __init__(self):
        super().__init__()
        self.doc = None
        self.path = None
        self.saved = None
        self._tmp = tempfile.mkdtemp(prefix="amrit_spec_")
        self._listen_off = 0.0
        self.player = Player(self)
        self.player.stopped.connect(lambda: self.timer.stop())
        self.timer = QTimer(self)
        self.timer.setInterval(60)
        self.timer.timeout.connect(self._tick)
        L = QVBoxLayout(self)
        L.setContentsMargins(10, 8, 10, 8)
        L.addLayout(self.tour_header(heading(
            "🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ · Spectral Repair",
            "ਤਸਵੀਰ ਵਿੱਚ ਅਣਚਾਹੀ ਆਵਾਜ਼ (ਖੰਘ, ਫ਼ੋਨ, ਕੁਰਸੀ, ਕਲਿੱਕ) ਦੁਆਲੇ ਡੱਬਾ ਖਿੱਚੋ ਤੇ ਸਿਰਫ਼ ਉਹੀ ਹਟਾਓ — "
            "draw a box around one unwanted sound and remove only that")))
        self.drop = DropZone("⬆ ਰਿਕਾਰਡਿੰਗ ਇੱਥੇ ਛੱਡੋ, ਜਾਂ ਦਬਾ ਕੇ ਚੁਣੋ", kind="media")
        self.drop.setMaximumHeight(64)
        self.drop.files.connect(lambda fs: self._chosen(fs[0]))
        L.addWidget(self.drop)

        tools = QHBoxLayout()
        self.repair_b = btn("🩹 ਮੁਰੰਮਤ · Repair", "#00ff88",
                            tip="ਡੱਬੇ ਨੂੰ ਉਸ ਤੋਂ ਪਹਿਲਾਂ ਤੇ ਬਾਅਦ ਦੀ ਆਵਾਜ਼ ਨਾਲ ਭਰੋ — ਗਾਇਕੀ ਚੱਲਦੀ ਰਹਿੰਦੀ ਹੈ (R)", slot=self.do_repair)
        tools.addWidget(self.repair_b)
        self.att_b = btn("🔉 ਘਟਾਓ", None, tip="ਸਿਰਫ਼ ਡੱਬੇ ਵਾਲੀ ਆਵਾਜ਼ ਨੂੰ ਇੰਨੇ dB ਘਟਾਓ (ਫ਼ੋਨ ਦੀ ਘੰਟੀ, ਸੀਟੀ, ਗੂੰਜ)", slot=self.do_attenuate)
        tools.addWidget(self.att_b)
        self.att_db = QSpinBox()
        self.att_db.setRange(-80, -3)
        self.att_db.setValue(-24)
        self.att_db.setSuffix(" dB")
        tools.addWidget(self.att_db)
        self.full_cb = QCheckBox("↕ ਪੂਰੀ ਉਚਾਈ")
        self.full_cb.setToolTip("ਡੱਬਾ ਹਰ ਸੁਰ (ਹੇਠੋਂ ਉੱਪਰ ਤੱਕ) ਢਕੇ — ਕਲਿੱਕ ਤੇ ਧਮਕ ਲਈ ਵਧੀਆ")
        self.full_cb.toggled.connect(self._full)
        tools.addWidget(self.full_cb)
        self.undo_b = btn("↶", None, tip="ਵਾਪਸ (⌘Z)", slot=self.do_undo)
        self.redo_b = btn("↷", None, tip="ਮੁੜ (⇧⌘Z)", slot=self.do_redo)
        tools.addWidget(self.undo_b)
        tools.addWidget(self.redo_b)
        tools.addSpacing(12)
        tools.addWidget(btn("▶ ਡੱਬਾ ਸੁਣੋ", None, tip="ਡੱਬੇ ਵਾਲਾ ਹਿੱਸਾ (ਅੱਗੇ-ਪਿੱਛੇ 1 s) — ਜਿਵੇਂ ਹੁਣ ਹੈ (Space)", slot=lambda: self.listen("box")))
        tools.addWidget(btn("🅰 ਅਸਲ", None, tip="ਉਹੀ ਹਿੱਸਾ ਅਸਲ ਫਾਈਲ ਵਿੱਚ — ਫ਼ਰਕ ਸੁਣੋ", slot=lambda: self.listen("orig")))
        tools.addWidget(btn("▶ ਸਾਰਾ", None, tip="ਨਿਸ਼ਾਨ ਤੋਂ ਅੱਗੇ ਸਾਰੀ (ਠੀਕ ਕੀਤੀ) ਰਿਕਾਰਡਿੰਗ", slot=lambda: self.listen("all")))
        tools.addWidget(btn("⏹", None, slot=self._stop))
        tools.addStretch()
        tools.addWidget(btn("−", None, tip="ਦੂਰ (zoom out)", slot=lambda: self.zoom(1.6)))
        tools.addWidget(btn("+", None, tip="ਨੇੜੇ (zoom in) · Ctrl + wheel", slot=lambda: self.zoom(1 / 1.6)))
        tools.addWidget(btn("⤢", None, tip="ਸਾਰੀ ਰਿਕਾਰਡਿੰਗ", slot=lambda: self.zoom(None)))
        L.addLayout(tools)

        self.view = SpecView()
        self.view.boxChanged.connect(self._box_changed)
        self.view.clicked.connect(self._clicked)
        L.addWidget(self.view, 1)
        self.scroll = QScrollBar(Qt.Horizontal)
        self.scroll.valueChanged.connect(self._scrolled)
        L.addWidget(self.scroll)

        bottom = QHBoxLayout()
        self.box_l = QLabel("ਡੱਬਾ: —")
        self.box_l.setStyleSheet("color:#c8cce6;")
        bottom.addWidget(self.box_l, 1)
        self.save_b = btn("💾 ਨਵੀਂ ਫਾਈਲ ਬਣਾਓ · Save", "#F4A848", tip="24-bit wav — ਅਸਲ ਫਾਈਲ ਨਹੀਂ ਬਦਲਦੀ", slot=self.do_save)
        bottom.addWidget(self.save_b)
        bottom.addWidget(btn("📥 ਕਾਪੀ", None, tip="ਬਣੀ ਫਾਈਲ ਦੀ ਕਾਪੀ ਆਪਣੀ ਥਾਂ ਰੱਖੋ", slot=lambda: self.saved and save_copy(self, self.saved)))
        bottom.addWidget(btn("📂", None, tip="Finder ਵਿੱਚ", slot=lambda: self.saved and reveal(self.saved)))
        self.rescue_b = btn("🎙 ਆਵਾਜ਼ ਬਚਾਓ ਵੱਲ", None, tip="ਬਣੀ ਫਾਈਲ ਨੂੰ ਬਾਕੀ ਸਫ਼ਾਈ (ਗੂੰਜ, ਸ਼ੋਰ) ਲਈ ਭੇਜੋ",
                            slot=lambda: self.saved and self.send_to_rescue.emit(self.saved))
        bottom.addWidget(self.rescue_b)
        L.addLayout(bottom)
        bar, status = self.busy_widgets()
        L.addWidget(bar)
        L.addWidget(status)
        QShortcut(QKeySequence.Undo, self, activated=self.do_undo)
        QShortcut(QKeySequence.Redo, self, activated=self.do_redo)
        QShortcut(QKeySequence(Qt.Key_R), self, activated=self.do_repair)
        QShortcut(QKeySequence(Qt.Key_Space), self, activated=lambda: self.listen("box"))
        self._buttons()

    # ── 🧭 ਸੈਰ ──
    def showEvent(self, e):
        super().showEvent(e)
        self.tour_on_show()

    def tour_steps(self):
        return [
            Step(self.drop, "⬆ ਰਿਕਾਰਡਿੰਗ ਇੱਥੇ", "ਕਥਾ, ਕੀਰਤਨ ਜਾਂ ਗੀਤ ਛੱਡੋ — ਲੰਮੀ ਰਿਕਾਰਡਿੰਗ ਵੀ ਚੱਲਦੀ ਹੈ."),
            Step(self.view, "🖼 ਆਵਾਜ਼ ਦੀ ਤਸਵੀਰ",
                 "ਸਮਾਂ ਸੱਜੇ ਵੱਲ, ਸੁਰ ਉੱਪਰ ਵੱਲ, ਚਮਕ = ਉੱਚੀ ਆਵਾਜ਼. ਗਾਇਕੀ ਲੇਟਵੀਆਂ ਲਕੀਰਾਂ ਹੈ; ਖੰਘ ਇੱਕ ਧੱਬਾ, ਕਲਿੱਕ ਖੜ੍ਹੀ ਧਾਰੀ. "
                 "<b>ਅਣਚਾਹੀ ਆਵਾਜ਼ ਦੁਆਲੇ ਮਾਊਸ ਨਾਲ ਡੱਬਾ ਖਿੱਚੋ.</b>"),
            Step(lambda: [self.repair_b, self.att_b, self.att_db, self.full_cb], "🩹 ਮੁਰੰਮਤ ਜਾਂ 🔉 ਘਟਾਓ",
                 "<b>ਮੁਰੰਮਤ</b> ਡੱਬੇ ਨੂੰ ਅੱਗੇ-ਪਿੱਛੇ ਦੀ ਆਵਾਜ਼ ਨਾਲ ਭਰਦੀ ਹੈ (ਖੰਘ, ਕੁਰਸੀ). <b>ਘਟਾਓ</b> ਸਿਰਫ਼ ਡੱਬੇ ਨੂੰ ਨੀਵਾਂ ਕਰਦਾ ਹੈ "
                 "(ਫ਼ੋਨ, ਸੀਟੀ). <b>ਪੂਰੀ ਉਚਾਈ</b> ਕਲਿੱਕ ਲਈ. ਡੱਬਾ ਖ਼ਰਾਬੀ ਜਿੰਨਾ ਛੋਟਾ ਰੱਖੋ."),
            Step(self.save_b, "💾 ਨਵੀਂ ਫਾਈਲ",
                 "▶ ਡੱਬਾ ਸੁਣੋ / 🅰 ਅਸਲ ਨਾਲ ਫ਼ਰਕ ਸੁਣ ਕੇ, ਇੱਥੋਂ ਨਵੀਂ ਫਾਈਲ ਬਣਾਓ — ਅਸਲ ਨਹੀਂ ਬਦਲਦੀ. ↶ ਨਾਲ ਹਰ ਕਦਮ ਵਾਪਸ."),
        ]

    # ── ਫਾਈਲ ──
    def _chosen(self, path):
        self._stop()
        self.path = str(path)
        self.saved = None
        self.drop.lbl.setText(f"🎵 {os.path.basename(self.path)} — ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ…")
        self.run_job(lambda progress=None: se.Spectral.open(self.path), on_done=self._opened,
                     busy="🖼 ਆਵਾਜ਼ ਦੀ ਤਸਵੀਰ ਬਣਾ ਰਿਹਾ ਹਾਂ…")

    def _opened(self, doc):
        self.doc = doc
        self.view.set_doc(doc)
        self.view.full_height = self.full_cb.isChecked()
        self.drop.lbl.setText(f"🎵 {os.path.basename(self.path)} · {mmss(doc.duration)[:-3]} · {doc.sr} Hz   (ਬਦਲਣ ਲਈ ਨਵੀਂ ਫਾਈਲ ਛੱਡੋ)")
        self.status.setText("🖱 ਅਣਚਾਹੀ ਆਵਾਜ਼ ਦੁਆਲੇ ਡੱਬਾ ਖਿੱਚੋ → 🩹 ਮੁਰੰਮਤ. ਸੁਣ ਕੇ ਪਰਖੋ: ▶ ਡੱਬਾ ਸੁਣੋ / 🅰 ਅਸਲ.")
        self._sync_scroll()
        self._box_changed()
        self._buttons()

    # ── ਵੇਖਣਾ ──
    def zoom(self, k):
        if not self.doc:
            return
        v = self.view
        if k is None:
            v.set_view(0.0, self.doc.duration)
        else:
            c = (v.box[0] + v.box[1]) / 2 if v.box else (v.t0 + v.t1) / 2
            half = (v.t1 - v.t0) * k / 2
            v.set_view(c - half, c + half)
        self._sync_scroll()

    def _sync_scroll(self):
        v = self.view
        self.scroll.blockSignals(True)
        span = v.t1 - v.t0
        self.scroll.setRange(0, int(max(0.0, self.doc.duration - span) * 100))
        self.scroll.setPageStep(int(span * 100))
        self.scroll.setValue(int(v.t0 * 100))
        self.scroll.blockSignals(False)

    def _scrolled(self, val):
        if self.doc:
            span = self.view.t1 - self.view.t0
            self.view.set_view(val / 100.0, val / 100.0 + span)

    def _full(self, on):
        self.view.full_height = bool(on)
        if self.view.box and self.doc:
            b = self.view.box
            self.view.box = (b[0], b[1], 0.0, self.doc.sr / 2) if on else b
            self.view.update()
            self._box_changed()

    def _box_changed(self):
        self._sync_scroll() if self.doc else None
        b = self.view.box
        if not b:
            self.box_l.setText("ਡੱਬਾ: — (ਤਸਵੀਰ ਉੱਤੇ ਖਿੱਚੋ)")
        else:
            hz = lambda f: f"{f / 1000:.1f} kHz" if f >= 1000 else f"{f:.0f} Hz"
            self.box_l.setText(f"ਡੱਬਾ: {mmss(b[0])} → {mmss(b[1])} ({b[1] - b[0]:.2f} s) · {hz(b[2])} – {hz(b[3])}")
        self._buttons()

    def _clicked(self, t):
        self.view.pos = t
        self.view.update()

    def _buttons(self):
        has, box = self.doc is not None, bool(self.doc and self.view.box)
        self.repair_b.setEnabled(box)
        self.att_b.setEnabled(box)
        self.undo_b.setEnabled(bool(has and self.doc._undo))
        self.redo_b.setEnabled(bool(has and self.doc._redo))
        self.save_b.setEnabled(bool(has and self.doc.edits))
        self.rescue_b.setEnabled(bool(self.saved))

    # ── ਸੰਦ ──
    def do_repair(self):
        if not (self.doc and self.view.box):
            self.status.setText("🖱 ਪਹਿਲਾਂ ਤਸਵੀਰ ਉੱਤੇ ਡੱਬਾ ਖਿੱਚੋ")
            return False
        b = self.view.box
        self.doc.repair(*b)
        self._after(f"🩹 ਮੁਰੰਮਤ ਹੋਈ: {mmss(b[0])} → {mmss(b[1])} — ▶ ਡੱਬਾ ਸੁਣੋ / 🅰 ਅਸਲ ਨਾਲ ਪਰਖੋ (↶ ਨਾਲ ਵਾਪਸ)")
        return True

    def do_attenuate(self):
        if not (self.doc and self.view.box):
            self.status.setText("🖱 ਪਹਿਲਾਂ ਤਸਵੀਰ ਉੱਤੇ ਡੱਬਾ ਖਿੱਚੋ")
            return False
        b = self.view.box
        self.doc.attenuate(*b, db=self.att_db.value())
        self._after(f"🔉 {self.att_db.value()} dB ਘਟਾਇਆ: {mmss(b[0])} → {mmss(b[1])} (↶ ਨਾਲ ਵਾਪਸ)")
        return True

    def do_undo(self):
        if self.doc and self.doc.undo():
            self._after("↶ ਵਾਪਸ ਕੀਤਾ")

    def do_redo(self):
        if self.doc and self.doc.redo():
            self._after("↷ ਮੁੜ ਕੀਤਾ")

    def _after(self, msg):
        self.saved = None
        self.view.update()
        self.status.setText(msg + f"  ·  {len(self.doc.edits)} ਬਦਲਾਅ")
        self._buttons()

    # ── ਸੁਣਨਾ ──
    def listen(self, what="box"):
        if not self.doc:
            return None
        self.player.stop()
        if what == "all":
            a, b = (self.view.pos or 0.0), self.doc.duration
        else:
            if not self.view.box:
                self.status.setText("🖱 ਸੁਣਨ ਲਈ ਪਹਿਲਾਂ ਡੱਬਾ ਖਿੱਚੋ")
                return None
            a, b = max(0.0, self.view.box[0] - 1.0), min(self.doc.duration, self.view.box[1] + 1.0)
        self._listen_off = a
        if what == "orig":
            self._listen_file = self.path
            self.player.play(self.path, start=a, end=b)
            self._listen_local = False
        else:
            f = os.path.join(self._tmp, f"listen_{self.doc.version}_{int(a * 1000)}_{int(b * 1000)}.wav")
            if not os.path.exists(f):
                self.doc.save(f, start=a, end=b)
            self._listen_file = f
            self.player.play(f, start=0)
            self._listen_local = True
        self.timer.start()
        return self._listen_file

    def _tick(self):
        t = self.player.pos_sec()
        self.view.pos = t + self._listen_off if getattr(self, "_listen_local", False) else t
        self.view.update()

    def _stop(self):
        self.player.stop()
        self.timer.stop()

    # ── ਸੰਭਾਲਣਾ ──
    def do_save(self):
        if not self.doc:
            return

        def done(path):
            self.saved = path
            self.status.setText(f"✅ {os.path.basename(path)} — ਨਵੀਂ ਫਾਈਲ (ਅਸਲ ਉਵੇਂ ਹੀ ਹੈ) · {len(self.doc.edits)} ਬਦਲਾਅ")
            self._buttons()
        self.run_job(lambda progress=None: self.doc.save(), on_done=done, busy="💾 ਨਵੀਂ ਫਾਈਲ ਬਣ ਰਹੀ ਹੈ…")

    def shutdown(self):
        try:
            self._stop()
        except Exception:
            pass
