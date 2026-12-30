# -*- coding: utf-8 -*-
"""Video Editor timeline and 9:16 safe-zone preview (2026-12-04).

The owner compared the Studio with TikTok's editor. Before this the editor had only typed In/Out times and a plain
slider; every cut was a separate re-encode of the whole file. Now:

  Timeline      a strip of frames from the video, the playhead, the In/Out range (drag either edge), and segments:
                'Split' cuts at the playhead, clicking a segment selects it, 'Delete' marks it removed (hatched),
                and 'Apply' keeps the remaining segments in one encode (media_lab.keep_segments).
  VideoView     the preview on a QGraphicsVideoItem, so a safe-zone overlay can be drawn over the picture: on a
                9:16 video TikTok, Reels and Shorts cover the top ~11%, the bottom ~22% and a column of buttons on
                the right with their own UI. Text and faces placed there are hidden.

Keys while the timeline has focus: S split · Delete/Backspace remove segment · I / O set In / Out at the playhead.
"""
from __future__ import annotations

import os
import subprocess
import tempfile

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt, QThread, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView, QSizePolicy, QWidget

try:
    from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
    GVIDEO_OK = True
except Exception:  # pragma: no cover
    GVIDEO_OK = False

ACCENT = QColor("#e23a62")
# Areas the short-video apps cover on a 9:16 frame (fractions of width/height).
SAFE_TOP, SAFE_BOTTOM = 0.11, 0.22
SAFE_RIGHT_W, SAFE_RIGHT_Y0, SAFE_RIGHT_Y1 = 0.14, 0.40, 0.78


def strip_thumbs(src, duration, n=24, height=64, out_dir=None, ffmpeg="ffmpeg"):
    """n evenly spaced frames, height px tall, as JPEG paths (one ffmpeg call)."""
    out_dir = out_dir or tempfile.mkdtemp(prefix="vtl_")
    rate = max(n / max(duration, 0.1), 0.01)
    subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(src), "-vf", f"fps={rate:.5f},scale=-2:{height}",
                    "-frames:v", str(n), os.path.join(out_dir, "t_%03d.jpg")], capture_output=True, timeout=300)
    return sorted(os.path.join(out_dir, f) for f in os.listdir(out_dir) if f.startswith("t_"))


class _ThumbJob(QThread):
    ready = Signal(str, list)

    def __init__(self, src, duration, ffmpeg):
        super().__init__()
        self.src, self.duration, self.ffmpeg = src, duration, ffmpeg

    def run(self):
        try:
            self.ready.emit(self.src, strip_thumbs(self.src, self.duration, ffmpeg=self.ffmpeg))
        except Exception:
            self.ready.emit(self.src, [])


class Timeline(QWidget):
    """Frames strip + playhead + In/Out + segments. Times are seconds of the current video."""
    seek = Signal(float)
    inout_changed = Signal(float, float)
    segments_changed = Signal()

    def __init__(self, parent=None, ffmpeg="ffmpeg"):
        super().__init__(parent)
        self.ffmpeg = ffmpeg
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.src, self.dur = None, 0.0
        self.pos = 0.0
        self.t_in, self.t_out = 0.0, 0.0
        self.cuts: list[float] = []          # split times, sorted, strictly inside (0, dur)
        self.removed: set[int] = set()       # indices of removed segments
        self.selected: int | None = None
        self._thumbs: list[QPixmap] = []
        self._drag = None                    # "in" | "out" | "pos"
        self._job = None

    # ── model ──────────────────────────────────────────────────────────────
    def set_video(self, src, duration):
        self.src, self.dur = str(src), max(0.0, float(duration))
        self.pos, self.t_in, self.t_out = 0.0, 0.0, self.dur
        self.cuts, self.removed, self.selected = [], set(), None
        self._thumbs = []
        if src and self.dur > 0:
            self._job = _ThumbJob(self.src, self.dur, self.ffmpeg)
            self._job.ready.connect(self._got_thumbs)
            self._job.start()
        self.segments_changed.emit()
        self.update()

    def _got_thumbs(self, src, paths):
        if src == self.src:
            self._thumbs = [QPixmap(p) for p in paths]
            self.update()

    def segments(self) -> list[tuple[float, float]]:
        edges = [0.0] + self.cuts + [self.dur]
        return [(edges[i], edges[i + 1]) for i in range(len(edges) - 1)]

    def kept_segments(self) -> list[tuple[float, float]]:
        return [s for i, s in enumerate(self.segments()) if i not in self.removed]

    def has_edits(self) -> bool:
        return bool(self.removed)

    def segment_at(self, t: float) -> int:
        for i, (a, b) in enumerate(self.segments()):
            if a <= t < b:
                return i
        return len(self.segments()) - 1

    def split_at(self, t: float | None = None) -> bool:
        t = self.pos if t is None else float(t)
        if self.dur <= 0 or t <= 0.05 or t >= self.dur - 0.05 or any(abs(t - c) < 0.05 for c in self.cuts):
            return False
        i = self.segment_at(t)
        # segments after the split shift index by one; a removed segment stays removed on both sides
        self.removed = {j + 1 if j > i else j for j in self.removed} | ({i + 1} if i in self.removed else set())
        self.cuts = sorted(self.cuts + [t])
        self.selected = i + 1
        self.segments_changed.emit()
        self.update()
        return True

    def toggle_remove(self, i: int | None = None):
        i = self.selected if i is None else i
        if i is None:
            return
        if i in self.removed:
            self.removed.discard(i)
        elif len(self.removed) + 1 < len(self.segments()):   # never remove everything
            self.removed.add(i)
        self.segments_changed.emit()
        self.update()

    def clear_edits(self):
        self.cuts, self.removed, self.selected = [], set(), None
        self.segments_changed.emit()
        self.update()

    def set_playhead(self, t: float):
        self.pos = max(0.0, min(self.dur, float(t)))
        self.update()

    def set_inout(self, a: float | None, b: float | None):
        self.t_in = max(0.0, min(self.dur, a or 0.0))
        self.t_out = max(self.t_in, min(self.dur, self.dur if b is None else b))
        self.update()

    # ── geometry ───────────────────────────────────────────────────────────
    def _x(self, t):
        return 8 + (self.width() - 16) * (t / self.dur if self.dur else 0)

    def _t(self, x):
        return max(0.0, min(self.dur, (x - 8) / max(1, self.width() - 16) * self.dur)) if self.dur else 0.0

    # ── painting ───────────────────────────────────────────────────────────
    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0d0f17"))
        top, sh = 18, H - 30                     # strip area
        strip = QRectF(8, top, W - 16, sh)
        p.fillRect(strip, QColor("#161a26"))
        if self._thumbs:
            tw = strip.width() / len(self._thumbs)
            for k, pm in enumerate(self._thumbs):
                if not pm.isNull():
                    p.drawPixmap(QRectF(strip.left() + k * tw, top, tw + 0.5, sh), pm, QRectF(pm.rect()))
        if not self.dur:
            p.setPen(QColor("#6b7090"))
            p.drawText(self.rect(), Qt.AlignCenter, "—")
            return
        # In/Out range: dim outside
        dim = QColor(0, 0, 0, 120)
        p.fillRect(QRectF(strip.left(), top, self._x(self.t_in) - strip.left(), sh), dim)
        p.fillRect(QRectF(self._x(self.t_out), top, strip.right() - self._x(self.t_out), sh), dim)
        # removed segments: hatched
        for i, (a, b) in enumerate(self.segments()):
            r = QRectF(self._x(a), top, self._x(b) - self._x(a), sh)
            if i in self.removed:
                p.fillRect(r, QColor(20, 8, 12, 190))
                p.fillRect(r, QBrush(QColor(226, 58, 98, 120), Qt.BDiagPattern))
            if i == self.selected:
                p.setPen(QPen(ACCENT, 2))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 4, 4)
        # split lines
        p.setPen(QPen(QColor("#ffffff"), 2))
        for c in self.cuts:
            p.drawLine(QPointF(self._x(c), top - 2), QPointF(self._x(c), top + sh + 2))
        # In/Out handles
        for t, lab in ((self.t_in, "I"), (self.t_out, "O")):
            x = self._x(t)
            p.setPen(QPen(QColor("#F4A848"), 2))
            p.drawLine(QPointF(x, top), QPointF(x, top + sh))
            p.setBrush(QColor("#F4A848"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(x - 7, 2, 14, 14), 3, 3)
            p.setPen(QColor("#111"))
            f = QFont(self.font())
            f.setPixelSize(10)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(x - 7, 2, 14, 14), Qt.AlignCenter, lab)
        # playhead
        x = self._x(self.pos)
        p.setPen(QPen(QColor("#ffffff"), 2))
        p.drawLine(QPointF(x, top - 4), QPointF(x, H - 6))
        p.setBrush(QColor("#ffffff"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(x, H - 6), 4, 4)
        # time ruler
        p.setPen(QColor("#8a8fb0"))
        f = QFont(self.font())
        f.setPixelSize(10)
        p.setFont(f)
        step = next((s for s in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600) if self.dur / s <= 12), 1200)
        t = 0.0
        while t <= self.dur + 1e-6:
            xx = self._x(t)
            p.drawLine(QPointF(xx, H - 10), QPointF(xx, H - 6))
            p.drawText(QRectF(xx + 2, H - 13, 60, 12), Qt.AlignLeft | Qt.AlignVCenter, f"{int(t // 60)}:{int(t % 60):02d}")
            t += step

    # ── mouse / keys ───────────────────────────────────────────────────────
    def mousePressEvent(self, ev):
        if not self.dur:
            return
        x = ev.position().x()
        if ev.position().y() < 18 or abs(x - self._x(self.t_in)) < 6 or abs(x - self._x(self.t_out)) < 6:
            d_in, d_out = abs(x - self._x(self.t_in)), abs(x - self._x(self.t_out))
            if min(d_in, d_out) < 10:
                self._drag = "in" if d_in <= d_out else "out"
                return
        self._drag = "pos"
        t = self._t(x)
        self.selected = self.segment_at(t)
        self.set_playhead(t)
        self.seek.emit(t)

    def mouseMoveEvent(self, ev):
        x = ev.position().x()
        if self._drag is None:
            near = self.dur and min(abs(x - self._x(self.t_in)), abs(x - self._x(self.t_out))) < 6
            self.setCursor(Qt.SizeHorCursor if near else Qt.ArrowCursor)
            return
        t = self._t(x)
        if self._drag == "in":
            self.t_in = min(t, self.t_out)
            self.inout_changed.emit(self.t_in, self.t_out)
        elif self._drag == "out":
            self.t_out = max(t, self.t_in)
            self.inout_changed.emit(self.t_in, self.t_out)
        else:
            self.set_playhead(t)
            self.seek.emit(t)
        self.update()

    def mouseReleaseEvent(self, _ev):
        self._drag = None

    def keyPressEvent(self, ev):
        k = ev.key()
        if k == Qt.Key_S:
            self.split_at()
        elif k in (Qt.Key_Delete, Qt.Key_Backspace):
            self.toggle_remove()
        elif k == Qt.Key_I:
            self.set_inout(self.pos, self.t_out)
            self.inout_changed.emit(self.t_in, self.t_out)
        elif k == Qt.Key_O:
            self.set_inout(self.t_in, self.pos)
            self.inout_changed.emit(self.t_in, self.t_out)
        else:
            super().keyPressEvent(ev)


class VideoView(QGraphicsView):
    """Video preview with an optional 9:16 safe-zone overlay. Give `video_output` to the Player."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(QColor("#000"))
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.item = QGraphicsVideoItem() if GVIDEO_OK else None
        self.video_output = self.item
        self._native = QSizeF(1920, 1080)
        if self.item is not None:
            self.item.setSize(self._native)
            self.scene().addItem(self.item)
            self.item.nativeSizeChanged.connect(self._native_changed)
        self.safe_on = False
        self._zones = []
        shade, line = QColor(0, 0, 0, 120), QPen(QColor(226, 58, 98, 230), 6)
        for _ in range(3):
            r = QGraphicsRectItem()
            r.setBrush(shade)
            r.setPen(line)
            r.setZValue(5)
            r.setVisible(False)
            self.scene().addItem(r)
            self._zones.append(r)
        self._label = QGraphicsSimpleTextItem("TikTok / Reels / Shorts UI")
        self._label.setBrush(QColor("#ffffff"))
        self._label.setZValue(6)
        self._label.setVisible(False)
        self.scene().addItem(self._label)

    def _native_changed(self, s):
        if s.width() > 0 and s.height() > 0:
            self._native = QSizeF(s)
            self.item.setSize(self._native)
            self._layout()

    def is_vertical(self) -> bool:
        return self._native.height() > self._native.width() * 1.3

    def set_safe_zone(self, on: bool):
        self.safe_on = bool(on)
        self._layout()

    def _layout(self):
        W, H = self._native.width(), self._native.height()
        self.scene().setSceneRect(QRectF(0, 0, W, H))
        show = self.safe_on and self.is_vertical()
        rects = [QRectF(0, 0, W, H * SAFE_TOP), QRectF(0, H * (1 - SAFE_BOTTOM), W, H * SAFE_BOTTOM),
                 QRectF(W * (1 - SAFE_RIGHT_W), H * SAFE_RIGHT_Y0, W * SAFE_RIGHT_W, H * (SAFE_RIGHT_Y1 - SAFE_RIGHT_Y0))]
        for z, r in zip(self._zones, rects):
            z.setRect(r)
            z.setVisible(show)
        f = QFont()
        f.setPixelSize(max(12, int(H * 0.022)))
        self._label.setFont(f)
        self._label.setPos(W * 0.03, H * (1 - SAFE_BOTTOM) + H * 0.01)
        self._label.setVisible(show)
        self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)

    def showEvent(self, ev):
        super().showEvent(ev)
        self._layout()
