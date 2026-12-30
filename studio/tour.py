# -*- coding: utf-8 -*-
"""
tour.py — 🧭 ਪਹਿਲੀ ਵਾਰ ਦੀ ਸੈਰ · first-run guided tour (2026-11-15)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Idea from reading Audapolis' source (open source, AGPL — idea only, no code copied): every screen has a
short tour that dims the window, lights up one part at a time with a speech bubble, runs once by itself
and can be started again from a button.

  Tour(window, "home", steps).start()        steps = [Step(target, title, body), …]
  target = a widget, a list of widgets (lit together), a function that returns one, or None (centre).

Done tours are remembered in ~/.amrit_virasat/tours.json (AMRIT_STATE overrides the folder).
A tour never starts by itself in offscreen/test runs, so tests cannot mark it "seen" for the user.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget


def _store() -> Path:
    return Path(os.environ.get("AMRIT_STATE") or (Path.home() / ".amrit_virasat")) / "tours.json"


def _load() -> dict:
    try:
        return json.loads(_store().read_text(encoding="utf-8"))
    except Exception:
        return {}


def was_run(page: str) -> bool:
    return bool(_load().get(page))


def mark_run(page: str, done: bool = True) -> None:
    d = _load()
    d[page] = bool(done)
    try:
        _store().parent.mkdir(parents=True, exist_ok=True)
        _store().write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def reset_all() -> None:
    try:
        _store().unlink()
    except Exception:
        pass


def auto_ok() -> bool:
    """May a tour start by itself here? Not in offscreen/test runs or with AMRIT_NO_TOUR=1."""
    if os.environ.get("AMRIT_NO_TOUR"):
        return False
    try:
        return QGuiApplication.platformName() not in ("offscreen", "minimal")
    except Exception:
        return False


@dataclass
class Step:
    target: Any
    title: str
    body: str


class Tour(QWidget):
    """Dims the window, cuts a lit hole around the step's target and shows a bubble next to it."""

    PAD = 6

    def __init__(self, window: QWidget, page: str, steps: list[Step], on_close=None):
        super().__init__(window)
        self.win, self.page, self.steps, self.on_close = window, page, list(steps), on_close
        self.i = 0
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.StrongFocus)
        self.bubble = QFrame(self)
        self.bubble.setObjectName("tourBubble")
        self.bubble.setStyleSheet(
            "#tourBubble{background:#151a33;border:2px solid #F4A848;border-radius:12px;}"
            "QLabel{background:transparent;border:none;color:#e8e8f4;}"
            "QPushButton{background:#22284a;color:#e8e8f4;border:1px solid #39406a;border-radius:6px;padding:5px 10px;}"
            "QPushButton:hover{border-color:#F4A848;}"
            "QPushButton#tourNext{background:#F4A848;color:#111;font-weight:bold;border:none;}")
        B = QVBoxLayout(self.bubble)
        B.setContentsMargins(14, 10, 14, 10)
        head = QHBoxLayout()
        self.title_l = QLabel()
        self.title_l.setStyleSheet("font-size:15px;font-weight:bold;color:#F4A848;")
        self.title_l.setWordWrap(True)
        head.addWidget(self.title_l, 1)
        self.count_l = QLabel()
        self.count_l.setStyleSheet("color:#8a8fb0;font-size:11px;")
        head.addWidget(self.count_l)
        x = QPushButton("✕")
        x.setFixedWidth(30)
        x.setToolTip("ਸੈਰ ਬੰਦ ਕਰੋ · close the tour (Esc)")
        x.clicked.connect(self.finish)
        head.addWidget(x)
        B.addLayout(head)
        self.body_l = QLabel()
        self.body_l.setWordWrap(True)
        self.body_l.setTextFormat(Qt.RichText)
        self.body_l.setStyleSheet("font-size:13px;color:#d8dcf0;")
        B.addWidget(self.body_l)
        row = QHBoxLayout()
        self.skip_b = QPushButton("ਛੱਡੋ · Skip")
        self.skip_b.clicked.connect(self.finish)
        row.addWidget(self.skip_b)
        row.addStretch()
        self.back_b = QPushButton("⟵ ਪਿੱਛੇ")
        self.back_b.clicked.connect(self.back)
        row.addWidget(self.back_b)
        self.next_b = QPushButton("ਅੱਗੇ ⟶")
        self.next_b.setObjectName("tourNext")
        self.next_b.clicked.connect(self.next)
        row.addWidget(self.next_b)
        B.addLayout(row)
        self.bubble.setFixedWidth(400)
        window.installEventFilter(self)
        self.hide()

    # ── ਚਲਾਉਣਾ ──
    def start(self, at: int = 0):
        self.i = max(0, min(at, len(self.steps) - 1))
        self.setGeometry(self.win.rect())
        self.raise_()
        self.show()
        self.setFocus()
        self._place()
        return self

    def next(self):
        if self.i >= len(self.steps) - 1:
            self.finish()
        else:
            self.i += 1
            self._place()

    def back(self):
        if self.i > 0:
            self.i -= 1
            self._place()

    def finish(self):
        mark_run(self.page)
        try:
            self.win.removeEventFilter(self)
        except Exception:
            pass
        self.hide()
        if self.on_close:
            try:
                self.on_close()
            except Exception:
                pass
        self.deleteLater()

    # ── ਥਾਂ ──
    def _target_rect(self) -> QRect | None:
        t = self.steps[self.i].target
        if callable(t) and not isinstance(t, QWidget):
            try:
                t = t()
            except Exception:
                t = None
        ws = [w for w in (t if isinstance(t, (list, tuple)) else [t]) if isinstance(w, QWidget)]
        ws = [w for w in ws if w.isVisible() and w.width() > 0]
        if not ws:
            return None
        for w in ws:                                          # ਸਕਰੋਲ ਵਾਲੀ ਥਾਂ ਵਿੱਚ ਲੁਕਿਆ ਹੋਵੇ ਤਾਂ ਸਾਹਮਣੇ ਲਿਆਓ
            par = w.parentWidget()
            while par is not None and par is not self.win:
                if isinstance(par, QScrollArea):
                    par.ensureWidgetVisible(w, 20, 20)
                    break
                par = par.parentWidget()
        r = QRect()
        for w in ws:
            tl = w.mapTo(self.win, QPoint(0, 0))
            r = r.united(QRect(tl, w.size()))
        return r.adjusted(-self.PAD, -self.PAD, self.PAD, self.PAD).intersected(self.rect())

    def _place(self):
        s = self.steps[self.i]
        self.title_l.setText(s.title)
        self.body_l.setText(s.body)
        self.count_l.setText(f"{self.i + 1}/{len(self.steps)}")
        self.back_b.setEnabled(self.i > 0)
        last = self.i == len(self.steps) - 1
        self.next_b.setText("✓ ਸਮਝ ਗਿਆ · Done" if last else "ਅੱਗੇ ⟶")
        self.skip_b.setVisible(not last)
        self.hole = self._target_rect()
        self.bubble.adjustSize()
        bw, bh = self.bubble.width(), self.bubble.sizeHint().height()
        W, H, m = self.width(), self.height(), 12
        if self.hole is None:
            x, y = (W - bw) // 2, (H - bh) // 2
        else:
            h = self.hole
            if h.bottom() + m + bh <= H:                       # ਹੇਠਾਂ
                x, y = h.left(), h.bottom() + m
            elif h.top() - m - bh >= 0:                       # ਉੱਪਰ
                x, y = h.left(), h.top() - m - bh
            elif h.right() + m + bw <= W:                     # ਸੱਜੇ
                x, y = h.right() + m, h.top()
            else:                                             # ਖੱਬੇ / ਅੰਦਰ
                x, y = max(m, h.left() - m - bw), h.top() + m
        self.bubble.setGeometry(max(m, min(x, W - bw - m)), max(m, min(y, H - bh - m)), bw, bh)
        self.bubble.raise_()
        self.update()

    def bubble_rect(self) -> QRect:
        return self.bubble.geometry()

    # ── ਰੰਗ ──
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRect(QRectF(self.rect()))
        if getattr(self, "hole", None) is not None:
            hole = QPainterPath()
            hole.addRoundedRect(QRectF(self.hole), 10, 10)
            path = path.subtracted(hole)
        p.fillPath(path, QColor(5, 7, 18, 175))
        if getattr(self, "hole", None) is not None:
            p.setPen(QPen(QColor("#F4A848"), 2))
            p.drawRoundedRect(QRectF(self.hole), 10, 10)

    def mousePressEvent(self, e):
        e.accept()                                            # ਸੈਰ ਦੌਰਾਨ ਪਿੱਛੇ ਕੁਝ ਨਾ ਦੱਬੇ

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_Escape:
            self.finish()
        elif k in (Qt.Key_Right, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.next()
        elif k == Qt.Key_Left:
            self.back()
        else:
            super().keyPressEvent(e)

    def eventFilter(self, obj, ev):
        if obj is self.win and ev.type() == QEvent.Resize and self.isVisible():
            self.setGeometry(self.win.rect())
            QTimer.singleShot(0, self._place)
        return False


class TourHost:
    """Mixin for a panel: set TOUR_PAGE, write tour_steps(); call tour_on_show() from showEvent and put
    tour_button() in the header. The tour runs by itself the first time the tab is opened, then only from 🧭."""
    TOUR_PAGE = ""

    def tour_steps(self):
        return []

    def start_tour(self, force=False):
        try:
            self._tour = maybe_start(self.window(), self.TOUR_PAGE, self.tour_steps(), force=force)
        except Exception as e:
            print(f"[tour] {self.TOUR_PAGE}: {e}")
            self._tour = None
        return self._tour

    def tour_button(self):
        b = QPushButton("🧭 ਸੈਰ")
        b.setToolTip("ਇਸ ਟੈਬ ਦੀ ਛੋਟੀ ਸੈਰ — ਕੀ ਕਿੱਥੇ ਹੈ · a short tour of this tab")
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet("QPushButton{background:#22284a;color:#e8e8f4;border:1px solid #39406a;border-radius:6px;"
                        "padding:4px 10px;} QPushButton:hover{border-color:#F4A848;}")
        b.clicked.connect(lambda _=False: self.start_tour(force=True))
        self.tour_b = b
        return b

    def tour_header(self, heading_widget):
        """heading + stretch + 🧭 button, as one row."""
        row = QHBoxLayout()
        row.addWidget(heading_widget, 1)
        row.addWidget(self.tour_button())
        return row

    def tour_on_show(self):
        if not getattr(self, "_tour_seen_show", False):
            self._tour_seen_show = True
            QTimer.singleShot(700, self.start_tour)


def maybe_start(window: QWidget, page: str, steps: list[Step], force: bool = False):
    """Start the page's tour if it was never finished (or `force`). Returns the Tour or None."""
    if window is None or not steps:
        return None
    if not force and (was_run(page) or not auto_ok()):
        return None
    old = window.findChild(Tour)
    if old is not None and old.isVisible():
        return old
    return Tour(window, page, steps).start()
