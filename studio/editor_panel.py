"""
editor_panel.py — ✂️ Audio Editor ਟੈਬ (v2, 2026-10-27: ਪੂਰਾ ਕੰਟਰੋਲ)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  • ਸੁਣੋ: ▶/⏸ (Space), ਸਿਰਫ਼ ਚੁਣਿਆ ਹਿੱਸਾ ਸੁਣੋ, ਚੱਲਦੀ ਲਕੀਰ (playhead), ਕਲਿੱਕ ਨਾਲ ਕਿਤੋਂ ਵੀ
  • ਵੇਖੋ: zoom (+ / − / ਮਾਊਸ ਪਹੀਆ), ਸਮੇਂ ਦੀ ਪੱਟੀ, ਚੋਣ ਸਕਿੰਟਾਂ ਵਿੱਚ ਲਿਖ ਕੇ ਵੀ
  • ਕੱਟ: Trim, Cut, Copy, Paste, Delete, ਚੁੱਪ ਪਾਓ, ਸਿਰੇ/ਵਿਚਲੀ ਚੁੱਪ ਹਟਾਓ, Loop
  • ਉੱਚਾਈ: dB, Normalize, LUFS (YouTube / ਆਡੀਓਬੁੱਕ…), Compressor, Limiter, Fade
  • EQ: low-cut, high-cut, bass, presence, treble + ਤਿਆਰ presets (ਬੋਲ ਸਾਫ਼, ਕੀਰਤਨ, ਗਰਮ…)
  • ਸਫ਼ਾਈ: ਸ਼ੋਰ (ਬੋਲ ਲਈ AI / ਸੰਗੀਤ ਲਈ ਨਰਮ), ਬਿਜਲੀ ਦੀ ਗੂੰਜ
  • ਪ੍ਰਭਾਵ: ਰਫ਼ਤਾਰ, ਸੁਰ, reverb, ਉਲਟਾ  · ਚੈਨਲ: mono/stereo, pan, ਅਦਲਾ-ਬਦਲੀ · ਦੂਜੀ ਫਾਈਲ ਮਿਲਾਓ
  • 🎙 ਰਿਕਾਰਡ (mic), 50 ਕਦਮ Undo/Redo, ਸੇਵ: WAV/MP3/FLAC/M4A/OGG — ਪੂਰਾ ਜਾਂ ਸਿਰਫ਼ ਚੁਣਿਆ ਹਿੱਸਾ
"(ਹਿੱਸਾ)" ਵਾਲੇ ਕੰਮ: ਕੁਝ ਚੁਣਿਆ ਹੋਵੇ ਤਾਂ ਸਿਰਫ਼ ਉਸ ਉੱਤੇ, ਨਹੀਂ ਤਾਂ ਸਾਰੀ ਫਾਈਲ ਉੱਤੇ.
Engine: studio/audio_editor.py
"""

import os
import tempfile
import time

import numpy as np
from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QKeySequence, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QScrollBar, QSlider, QSpinBox, QTabWidget, QVBoxLayout,
                               QWidget)
from PySide6.QtGui import QShortcut

from audio_editor import AudioEditor, LOUDNESS_TARGETS
from ui_kit import JobHost, Player, btn, pick_open, pick_save
from drop_router import drag_out


def fmt(sec):
    sec = max(0.0, float(sec))
    return f"{int(sec // 60)}:{sec % 60:05.2f}"


def parse(t):
    t = str(t).strip().replace(",", ".")
    if not t:
        return None
    s = 0.0
    for part in t.split(":"):
        s = s * 60 + float(part)
    return s


# ═══════════════════════════════════════════════════════════════
#  WAVEFORM — zoom, ਚੋਣ, playhead, ਸਮੇਂ ਦੀ ਪੱਟੀ
# ═══════════════════════════════════════════════════════════════
class WaveformWidget(QWidget):
    region_selected = Signal(float, float)     # ਪੁਰਾਣੀ ਅਨੁਕੂਲਤਾ
    selection_changed = Signal(object, object)
    seek = Signal(float)
    view_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(170)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.peaks_fn = None                       # (n, start, end) -> (pos, neg)
        self.duration = 0.0
        self.v0, self.v1 = 0.0, 0.0                # ਵੇਖਣ ਵਾਲਾ ਹਿੱਸਾ (ਸਕਿੰਟ)
        self.sel = None                            # (a, b) ਸਕਿੰਟ
        self.playhead = 0.0
        self._drag = None
        self._cache = None

    # ── ਡਾਟਾ ──
    def set_source(self, peaks_fn, duration, keep_view=False):
        self.peaks_fn, self.duration = peaks_fn, float(duration)
        if not keep_view or self.v1 <= self.v0 or self.v1 > self.duration:
            self.v0, self.v1 = 0.0, self.duration
        if self.sel and (self.sel[0] >= self.duration):
            self.sel = None
        self._cache = None
        self.update()
        self.view_changed.emit()

    def set_audio(self, pos_peaks, neg_peaks, duration):
        """ਪੁਰਾਣਾ API: ਸਿੱਧੇ peaks."""
        p, n = np.asarray(pos_peaks), np.asarray(neg_peaks)
        self.set_source(lambda k, a, b: (np.interp(np.linspace(0, len(p) - 1, k), np.arange(len(p)), p),
                                         np.interp(np.linspace(0, len(n) - 1, k), np.arange(len(n)), n)), duration)

    def clear(self):
        self.peaks_fn, self.duration, self.sel = None, 0.0, None
        self.update()

    def set_playhead(self, sec):
        self.playhead = float(sec)
        if self.duration and not (self.v0 <= sec <= self.v1):           # ਲਕੀਰ ਨਾਲ ਨਾਲ ਚੱਲੇ
            span = self.v1 - self.v0
            self.v0 = max(0.0, min(self.duration - span, sec - span * 0.1))
            self.v1 = self.v0 + span
            self._cache = None
            self.view_changed.emit()
        self.update()

    # ── zoom ──
    def zoom(self, factor, center=None):
        if not self.duration:
            return
        span = self.v1 - self.v0
        c = center if center is not None else (self.playhead if self.v0 <= self.playhead <= self.v1 else self.v0 + span / 2)
        new = max(0.05, min(self.duration, span / factor))
        self.v0 = max(0.0, min(self.duration - new, c - (c - self.v0) * new / span))
        self.v1 = self.v0 + new
        self._cache = None
        self.update()
        self.view_changed.emit()

    def zoom_to(self, a, b):
        if self.duration and b > a:
            pad = (b - a) * 0.05
            self.v0, self.v1 = max(0.0, a - pad), min(self.duration, b + pad)
            self._cache = None
            self.update()
            self.view_changed.emit()

    def scroll_to(self, start):
        span = self.v1 - self.v0
        self.v0 = max(0.0, min(self.duration - span, start))
        self.v1 = self.v0 + span
        self._cache = None
        self.update()

    def x_to_t(self, x):
        w = max(1, self.width())
        return self.v0 + (self.v1 - self.v0) * min(max(x, 0), w) / w

    def t_to_x(self, t):
        span = (self.v1 - self.v0) or 1
        return (t - self.v0) / span * self.width()

    # ── ਚਿੱਤਰ ──
    def paintEvent(self, e):
        p = QPainter(self)
        W, H = self.width(), self.height()
        ruler = 18
        p.fillRect(0, 0, W, H, QColor("#080810"))
        if not self.peaks_fn or not self.duration:
            p.setPen(QColor("#555570"))
            p.drawText(self.rect(), Qt.AlignCenter, "📂 ਫਾਈਲ ਖੋਲ੍ਹੋ, 🎙 ਰਿਕਾਰਡ ਕਰੋ, ਜਾਂ ਇੱਥੇ ਖਿੱਚ ਕੇ ਛੱਡੋ")
            return
        key = (W, self.v0, self.v1)
        if self._cache is None or self._cache[0] != key:
            pos, neg = self.peaks_fn(W, self.v0, self.v1)
            self._cache = (key, np.asarray(pos), np.asarray(neg))
        _, pos, neg = self._cache
        mid = ruler + (H - ruler) / 2
        amp = (H - ruler) / 2 - 4
        # ਚੋਣ
        if self.sel:
            xa, xb = self.t_to_x(self.sel[0]), self.t_to_x(self.sel[1])
            p.fillRect(QRectF(xa, ruler, xb - xa, H - ruler), QColor(244, 168, 72, 55))
        # ਲਹਿਰ
        path = QPainterPath()
        path.moveTo(0, mid)
        for i in range(len(pos)):
            path.lineTo(i, mid - pos[i] * amp)
        for i in range(len(neg) - 1, -1, -1):
            path.lineTo(i, mid - neg[i] * amp)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor("#00aaff")))
        p.drawPath(path)
        p.setPen(QPen(QColor("#1e1e2e"), 1))
        p.drawLine(0, int(mid), W, int(mid))
        # ਸਮੇਂ ਦੀ ਪੱਟੀ
        p.fillRect(0, 0, W, ruler, QColor("#0f1324"))
        span = self.v1 - self.v0
        step = next(s for s in (0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1e9)
                    if span / s <= max(4, W / 90))
        t = np.ceil(self.v0 / step) * step
        p.setPen(QColor("#7a80a8"))
        while t <= self.v1:
            x = self.t_to_x(t)
            p.drawLine(int(x), ruler - 5, int(x), ruler)
            p.drawText(int(x) + 3, ruler - 5, fmt(t) if step >= 1 else f"{t:.2f}")
            t += step
        # playhead
        if self.v0 <= self.playhead <= self.v1:
            x = self.t_to_x(self.playhead)
            p.setPen(QPen(QColor("#ff3366"), 2))
            p.drawLine(int(x), 0, int(x), H)
        # ਚੋਣ ਦੇ ਕਿਨਾਰੇ
        if self.sel:
            p.setPen(QPen(QColor("#F4A848"), 1))
            for t in self.sel:
                x = self.t_to_x(t)
                p.drawLine(int(x), ruler, int(x), H)

    # ── ਮਾਊਸ ──
    def mousePressEvent(self, e):
        if not self.duration:
            return
        self._drag = self.x_to_t(e.position().x())
        self._moved = False

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        t = self.x_to_t(e.position().x())
        if abs(self.t_to_x(t) - self.t_to_x(self._drag)) > 3:
            self._moved = True
            self.sel = (min(self._drag, t), max(self._drag, t))
            self.selection_changed.emit(*self.sel)
            self.update()

    def mouseReleaseEvent(self, e):
        if self._drag is None:
            return
        if not self._moved:                         # ਕਲਿੱਕ = ਇੱਥੇ ਜਾਓ, ਚੋਣ ਹਟਾਓ
            self.sel = None
            self.playhead = self._drag
            self.seek.emit(self._drag)
            self.selection_changed.emit(None, None)
        elif self.sel:
            self.region_selected.emit(*self.sel)
        self._drag = None
        self.update()

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.ShiftModifier or abs(e.angleDelta().x()) > abs(e.angleDelta().y()):
            self.scroll_to(self.v0 - (self.v1 - self.v0) * d / 1200)
            self.view_changed.emit()
        else:
            self.zoom(1.25 if d > 0 else 0.8, self.x_to_t(e.position().x()))

    def get_selection_sec(self):
        return self.sel if self.sel else (None, None)


# ═══════════════════════════════════════════════════════════════
#  PANEL
# ═══════════════════════════════════════════════════════════════
EQ_PRESETS = {
    "— ਤਿਆਰ ਰੰਗ —": None,
    "ਬੋਲ ਸਾਫ਼ (ਕਥਾ/ਪੋਡਕਾਸਟ)": dict(low_cut=80, high_cut=None, bass_db=-1, presence_db=4, treble_db=1),
    "ਕੀਰਤਨ / ਗਾਇਕੀ": dict(low_cut=60, high_cut=None, bass_db=1, presence_db=2.5, treble_db=1.5),
    "ਗਰਮ ਆਵਾਜ਼": dict(low_cut=50, high_cut=14000, bass_db=3, presence_db=0, treble_db=-2),
    "ਪੁਰਾਣਾ ਤਵਾ ਸਾਫ਼": dict(low_cut=100, high_cut=9000, bass_db=0, presence_db=2, treble_db=0),
    "ਰੇਡੀਓ / ਫ਼ੋਨ": dict(low_cut=300, high_cut=3400, bass_db=0, presence_db=3, treble_db=0),
    "ਹੇਠਲੀ ਗੂੰਜ ਹਟਾਓ": dict(low_cut=120, high_cut=None, bass_db=0, presence_db=0, treble_db=0),
}


class EditorPanel(QWidget, JobHost):
    """
    Full audio editor panel — main_v5.py ਵਿੱਚ:
      from editor_panel import EditorPanel
      self.editor_panel = EditorPanel()
      tabs.addTab(self.editor_panel, "✂️ Editor")
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._editor = AudioEditor()
        self._tmp = os.path.join(tempfile.gettempdir(), f"amrit_editor_{os.getpid()}.wav")
        self._dirty = True
        self._label = ""
        self._rec = None
        self.player = Player(self)
        self.player.position.connect(self._on_pos)
        self.setAcceptDrops(True)
        self._build()
        self._shortcuts()
        self._refresh(full=True)

    # ── UI ──────────────────────────────────────────────────
    def _build(self):
        L = QVBoxLayout(self)
        L.setContentsMargins(6, 6, 6, 6)
        L.setSpacing(5)

        top = QHBoxLayout()
        top.addWidget(btn("📂 ਖੋਲ੍ਹੋ", "#00aaff", slot=self._load_file))
        self.rec_btn = btn("🎙 ਰਿਕਾਰਡ", "#ff3366", fg="#fff", slot=self._record)
        top.addWidget(self.rec_btn)
        self.info_lbl = QLabel("ਕੋਈ ਫਾਈਲ ਨਹੀਂ")
        self.info_lbl.setStyleSheet("color:#8a8fb0;font-size:11px;")
        top.addWidget(self.info_lbl, 1)
        top.addWidget(btn("↩ Undo", None, tip="⌘Z", slot=self._undo))
        top.addWidget(btn("↪ Redo", None, tip="⇧⌘Z", slot=self._redo))
        save_b = btn("💾 ਸੇਵ…", "#00ff88", tip="⌘S", slot=self._export)
        drag_out(save_b, self._drag_file)               # ਖਿੱਚ ਕੇ Finder / WhatsApp / upload ਸਫ਼ੇ ਤੇ
        top.addWidget(save_b)
        top.addWidget(btn("⬇ ਚੁਣਿਆ ਹਿੱਸਾ ਸੇਵ…", None, slot=lambda: self._export(region=True)))
        L.addLayout(top)

        tr = QHBoxLayout()
        self.play_btn = btn("▶ ਚਲਾਓ", "#F4A848", tip="Space", slot=self._play_toggle)
        tr.addWidget(self.play_btn)
        tr.addWidget(btn("▶ ਚੁਣਿਆ ਹਿੱਸਾ", None, slot=self._play_sel))
        tr.addWidget(btn("■", None, slot=self._stop))
        self.time_lbl = QLabel("0:00.00 / 0:00.00")
        self.time_lbl.setStyleSheet("font-family:Menlo,monospace;color:#F4A848;font-size:13px;")
        tr.addWidget(self.time_lbl)
        tr.addStretch()
        tr.addWidget(QLabel("Zoom:"))
        tr.addWidget(btn("−", None, slot=lambda: self.waveform.zoom(0.5)))
        tr.addWidget(btn("+", None, slot=lambda: self.waveform.zoom(2.0)))
        tr.addWidget(btn("🔍 ਚੁਣਿਆ", None, slot=lambda: self.waveform.sel and self.waveform.zoom_to(*self.waveform.sel)))
        tr.addWidget(btn("⤢ ਪੂਰਾ", None, slot=lambda: self.waveform.zoom_to(0, self._editor.duration)))
        L.addLayout(tr)

        self.waveform = WaveformWidget()
        self.waveform.selection_changed.connect(self._on_sel)
        self.waveform.seek.connect(self._on_seek)
        self.waveform.view_changed.connect(self._sync_scroll)
        L.addWidget(self.waveform, 1)
        self.scroll = QScrollBar(Qt.Horizontal)
        self.scroll.valueChanged.connect(lambda v: self.waveform.scroll_to(v / 1000.0))
        L.addWidget(self.scroll)

        sr = QHBoxLayout()
        sr.addWidget(QLabel("ਚੋਣ: ਸ਼ੁਰੂ"))
        self.sel_a = QLineEdit()
        self.sel_a.setFixedWidth(80)
        self.sel_a.setPlaceholderText("0:00.00")
        sr.addWidget(self.sel_a)
        sr.addWidget(QLabel("ਅੰਤ"))
        self.sel_b = QLineEdit()
        self.sel_b.setFixedWidth(80)
        sr.addWidget(self.sel_b)
        for w in (self.sel_a, self.sel_b):
            w.editingFinished.connect(self._typed_sel)
        sr.addWidget(btn("ਸਾਰਾ ਚੁਣੋ", None, tip="⌘A", slot=self._select_all))
        sr.addWidget(btn("ਚੋਣ ਹਟਾਓ", None, slot=lambda: self._set_sel(None)))
        self.sel_lbl = QLabel("ਖਿੱਚ ਕੇ ਹਿੱਸਾ ਚੁਣੋ · ਕਲਿੱਕ = ਉੱਥੋਂ ਚਲਾਓ · ਪਹੀਆ = zoom")
        self.sel_lbl.setStyleSheet("color:#8a8fb0;font-size:11px;")
        sr.addWidget(self.sel_lbl, 1)
        L.addLayout(sr)

        tabs = QTabWidget()
        tabs.addTab(self._tab_cut(), "✂️ ਕੱਟ")
        tabs.addTab(self._tab_level(), "🔊 ਉੱਚਾਈ")
        tabs.addTab(self._tab_eq(), "🎛 EQ")
        tabs.addTab(self._tab_clean(), "🧹 ਸਫ਼ਾਈ")
        tabs.addTab(self._tab_fx(), "🎚 ਪ੍ਰਭਾਵ")
        tabs.addTab(self._tab_mix(), "🎧 ਚੈਨਲ / ਮਿਲਾਓ")
        tabs.setMaximumHeight(170)
        L.addWidget(tabs)
        bar, status = self.busy_widgets()
        L.addWidget(bar)
        L.addWidget(status)

    def _grid(self):
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(6, 6, 6, 6)
        return w, g

    def _spin(self, lo, hi, val, step=0.1, suffix="", dec=2, width=80):
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(dec)
        s.setSingleStep(step)
        s.setValue(val)
        s.setSuffix(suffix)
        s.setFixedWidth(width)
        return s

    def _tab_cut(self):
        w, g = self._grid()
        g.addWidget(btn("✂️ ਚੁਣਿਆ ਰੱਖੋ (Trim)", None, slot=lambda: self._sel_op("trim")), 0, 0)
        g.addWidget(btn("🔪 ਕੱਟੋ (⌘X)", None, slot=lambda: self._sel_op("cut")), 0, 1)
        g.addWidget(btn("📋 Copy (⌘C)", None, slot=lambda: self._sel_op("copy")), 0, 2)
        g.addWidget(btn("📥 Paste (⌘V)", None, slot=self._paste), 0, 3)
        g.addWidget(btn("🗑 ਹਟਾਓ (Delete)", None, slot=lambda: self._sel_op("delete")), 0, 4)
        self.sil_len = self._spin(0.1, 60, 1.0, 0.5, " s", 1)
        g.addWidget(btn("➕ ਚੁੱਪ ਪਾਓ", None, slot=lambda: self._op("insert_silence", self._cursor(),
                                                                  self.sil_len.value())), 1, 0)
        g.addWidget(self.sil_len, 1, 1)
        g.addWidget(btn("🔇 ਸਿਰਿਆਂ ਦੀ ਚੁੱਪ ਕੱਟੋ", None, slot=lambda: self._op("crop_silence")), 1, 2)
        g.addWidget(btn("🤫 ਲੰਬੀਆਂ ਚੁੱਪਾਂ ਛੋਟੀਆਂ", None, tip="ਕਥਾ/ਗੱਲਬਾਤ ਵਿੱਚੋਂ 0.5s ਤੋਂ ਲੰਬੀਆਂ ਚੁੱਪਾਂ",
                        slot=lambda: self._op("remove_silence", -40.0, 0.5, 0.2)), 1, 3)
        self.loop_n = QSpinBox()
        self.loop_n.setRange(2, 64)
        self.loop_n.setValue(2)
        self.loop_n.setPrefix("×")
        g.addWidget(btn("🔁 Loop", None, slot=self._loop), 1, 4)
        g.addWidget(self.loop_n, 1, 5)
        return w

    def _tab_level(self):
        w, g = self._grid()
        self.gain = self._spin(-40, 40, 3, 0.5, " dB", 1)
        g.addWidget(QLabel("ਉੱਚਾਈ (ਹਿੱਸਾ):"), 0, 0)
        g.addWidget(self.gain, 0, 1)
        g.addWidget(btn("ਲਾਓ", None, slot=lambda: self._op("gain_db", self.gain.value(), *self._region())), 0, 2)
        g.addWidget(btn("📊 Normalize −1 dB", None, slot=lambda: self._op("normalize", -1.0, *self._region())), 0, 3)
        self.lufs = QComboBox()
        for k, (l, c) in LOUDNESS_TARGETS.items():
            self.lufs.addItem(f"{k}  ({l:g} LUFS)", k)
        g.addWidget(QLabel("ਮਿਆਰੀ ਉੱਚਾਈ:"), 0, 4)
        g.addWidget(self.lufs, 0, 5)
        g.addWidget(btn("ਲਾਓ", "#00ff88", slot=lambda: self._heavy("loudness", self.lufs.currentData())), 0, 6)
        self.c_th = self._spin(-60, 0, -18, 1, " dB", 0)
        self.c_ra = self._spin(1, 20, 3, 0.5, ":1", 1)
        g.addWidget(QLabel("Compressor:"), 1, 0)
        g.addWidget(self.c_th, 1, 1)
        g.addWidget(self.c_ra, 1, 2)
        g.addWidget(btn("ਲਾਓ (ਹਿੱਸਾ)", None, slot=lambda: self._heavy(
            "compressor", self.c_th.value(), self.c_ra.value(), 10, 120, None, *self._region())), 1, 3)
        g.addWidget(btn("🧱 Limiter −1 dB", None, slot=lambda: self._heavy("limiter", -1.0)), 1, 4)
        self.f_in = self._spin(0, 30, 0.5, 0.25, " s", 2)
        self.f_out = self._spin(0, 30, 1.0, 0.25, " s", 2)
        g.addWidget(QLabel("Fade ਅੰਦਰ/ਬਾਹਰ:"), 2, 0)
        g.addWidget(self.f_in, 2, 1)
        g.addWidget(self.f_out, 2, 2)
        g.addWidget(btn("ਲਾਓ", None, slot=lambda: self._op("fade", self.f_in.value(), self.f_out.value())), 2, 3)
        return w

    def _tab_eq(self):
        w, g = self._grid()
        self.eq_preset = QComboBox()
        self.eq_preset.addItems(list(EQ_PRESETS))
        self.eq_preset.currentTextChanged.connect(self._eq_preset)
        g.addWidget(self.eq_preset, 0, 0, 1, 2)
        self.lc = self._spin(0, 1000, 0, 10, " Hz", 0)
        self.hc = self._spin(0, 22000, 0, 500, " Hz", 0, 90)
        g.addWidget(QLabel("Low-cut (0=ਬੰਦ):"), 1, 0)
        g.addWidget(self.lc, 1, 1)
        g.addWidget(QLabel("High-cut (0=ਬੰਦ):"), 1, 2)
        g.addWidget(self.hc, 1, 3)
        self.eq_b = self._spin(-15, 15, 0, 0.5, " dB", 1)
        self.eq_p = self._spin(-15, 15, 0, 0.5, " dB", 1)
        self.eq_t = self._spin(-15, 15, 0, 0.5, " dB", 1)
        for i, (lab, s) in enumerate((("Bass 100Hz", self.eq_b), ("ਸਾਫ਼ੀ 3kHz", self.eq_p), ("Treble 10kHz", self.eq_t))):
            g.addWidget(QLabel(lab), 2, i * 2)
            g.addWidget(s, 2, i * 2 + 1)
        g.addWidget(btn("🎛 EQ ਲਾਓ (ਹਿੱਸਾ)", "#00ff88", slot=self._apply_eq), 1, 4, 2, 1)
        return w

    def _tab_clean(self):
        w, g = self._grid()
        self.dn = QSlider(Qt.Horizontal)
        self.dn.setRange(10, 100)
        self.dn.setValue(85)
        g.addWidget(QLabel("ਤਾਕਤ:"), 0, 0)
        g.addWidget(self.dn, 0, 1)
        g.addWidget(btn("🧹 ਸ਼ੋਰ ਹਟਾਓ — ਬੋਲ/ਕਥਾ (ਹਿੱਸਾ)", "#00aaff", tip="DeepFilterNet ਜੇ ਲੱਗਾ, ਨਹੀਂ ਤਾਂ ਨਰਮ gate",
                        slot=lambda: self._heavy("denoise", self.dn.value() / 100, *self._region(), kind="speech")), 1, 0)
        g.addWidget(btn("🎵 ਸ਼ੋਰ ਹਟਾਓ — ਸੰਗੀਤ (ਹਿੱਸਾ)", None, tip="ਨਰਮ spectral gate, ਸਾਜ਼ ਸਲਾਮਤ",
                        slot=lambda: self._heavy("denoise", self.dn.value() / 100, *self._region(), kind="music")), 1, 1)
        g.addWidget(btn("⚡ ਬਿਜਲੀ ਦੀ ਗੂੰਜ ਹਟਾਓ", None, tip="50/60 Hz — ਸਿਰਫ਼ ਜਿੱਥੇ ਮਾਪ ਕੇ ਮਿਲੇ",
                        slot=lambda: self._heavy("remove_hum", *self._region())), 1, 2)
        return w

    def _tab_fx(self):
        w, g = self._grid()
        self.speed = self._spin(0.25, 4.0, 1.0, 0.05, "×", 2)
        g.addWidget(QLabel("ਰਫ਼ਤਾਰ (ਸੁਰ ਉਹੀ):"), 0, 0)
        g.addWidget(self.speed, 0, 1)
        g.addWidget(btn("ਲਾਓ", None, slot=lambda: self._heavy("change_speed", self.speed.value())), 0, 2)
        self.pitch = self._spin(-24, 24, 0, 0.5, " ਸੁਰ", 1)
        g.addWidget(QLabel("ਸੁਰ ਉੱਪਰ/ਹੇਠਾਂ:"), 0, 3)
        g.addWidget(self.pitch, 0, 4)
        g.addWidget(btn("ਲਾਓ", None, slot=lambda: self._heavy("change_pitch", self.pitch.value())), 0, 5)
        self.rv = self._spin(0.05, 1.0, 0.3, 0.05, "", 2)
        self.rv_d = self._spin(0.2, 5.0, 1.2, 0.1, " s", 1)
        g.addWidget(QLabel("Reverb ਮਾਤਰਾ / ਲੰਬਾਈ:"), 1, 0)
        g.addWidget(self.rv, 1, 1)
        g.addWidget(self.rv_d, 1, 2)
        g.addWidget(btn("🌊 ਲਾਓ (ਹਿੱਸਾ)", None, slot=lambda: self._heavy(
            "add_reverb", self.rv.value(), self.rv_d.value(), *self._region())), 1, 3)
        g.addWidget(btn("⏪ ਉਲਟਾ (ਹਿੱਸਾ)", None, slot=lambda: self._op("reverse", *self._region())), 1, 4)
        return w

    def _tab_mix(self):
        w, g = self._grid()
        g.addWidget(btn("Mono", None, slot=lambda: self._op("to_mono")), 0, 0)
        g.addWidget(btn("Stereo", None, slot=lambda: self._op("to_stereo")), 0, 1)
        self.pan = QSlider(Qt.Horizontal)
        self.pan.setRange(-100, 100)
        g.addWidget(QLabel("ਖੱਬੇ ⟵ Pan ⟶ ਸੱਜੇ"), 0, 2)
        g.addWidget(self.pan, 0, 3)
        g.addWidget(btn("ਲਾਓ", None, slot=lambda: self._op("pan", self.pan.value() / 100)), 0, 4)
        g.addWidget(btn("⇄ ਚੈਨਲ ਬਦਲੋ", None, slot=lambda: self._op("swap_channels")), 0, 5)
        self.mix_gain = self._spin(-40, 12, -10, 1, " dB", 0)
        self.mix_loop = QCheckBox("ਅੰਤ ਤੱਕ ਦੁਹਰਾਓ")
        g.addWidget(btn("🎵 ਦੂਜੀ ਫਾਈਲ ਮਿਲਾਓ…", "#00aaff", tip="ਤਾਨਪੁਰਾ / ਪਿਛੋਕੜ ਸੰਗੀਤ — playhead ਜਾਂ ਚੋਣ ਤੋਂ ਸ਼ੁਰੂ",
                        slot=self._mix_file), 1, 0, 1, 2)
        g.addWidget(QLabel("ਉੱਚਾਈ:"), 1, 2)
        g.addWidget(self.mix_gain, 1, 3)
        g.addWidget(self.mix_loop, 1, 4)
        g.addWidget(btn("➕ ਫਾਈਲ ਇੱਥੇ ਪਾਓ…", None, tip="playhead ਤੇ ਦੂਜੀ ਫਾਈਲ ਵਿੱਚ ਪਾਓ (insert)",
                        slot=self._insert_file), 1, 5)
        return w

    def _shortcuts(self):
        for keys, fn in (("Space", self._play_toggle), (QKeySequence.Undo, self._undo), (QKeySequence.Redo, self._redo),
                         ("Ctrl+Shift+Z", self._redo), (QKeySequence.Copy, lambda: self._sel_op("copy")),
                         (QKeySequence.Cut, lambda: self._sel_op("cut")), (QKeySequence.Paste, self._paste),
                         ("Delete", lambda: self._sel_op("delete")), ("Backspace", lambda: self._sel_op("delete")),
                         (QKeySequence.SelectAll, self._select_all), (QKeySequence.Save, self._export),
                         ("+", lambda: self.waveform.zoom(2)), ("=", lambda: self.waveform.zoom(2)),
                         ("-", lambda: self.waveform.zoom(0.5))):
            sc = QShortcut(QKeySequence(keys), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)

    # ── ਡਾਟਾ ਤਾਜ਼ਾ ──
    def _refresh(self, full=False):
        ed = self._editor
        self._dirty = True
        if ed.audio is None:
            self.waveform.clear()
            self.info_lbl.setText("ਕੋਈ ਫਾਈਲ ਨਹੀਂ")
            self.time_lbl.setText("0:00.00 / 0:00.00")
            return
        self.waveform.set_source(lambda n, a, b: ed.get_waveform_peaks(n, a, b), ed.duration, keep_view=not full)
        ch = {1: "mono", 2: "stereo"}.get(ed.channels, f"{ed.channels}ch")
        peak = float(np.max(np.abs(ed.audio))) if ed.samples else 0
        self.info_lbl.setText(f"{self._label} · {fmt(ed.duration)} · {ed.sr} Hz {ch} · peak "
                              f"{20 * np.log10(peak + 1e-9):.1f} dB · undo {len(ed._undo_stack)}")
        self.time_lbl.setText(f"{fmt(self.waveform.playhead)} / {fmt(ed.duration)}")
        self._sync_scroll()

    def _sync_scroll(self):
        w = self.waveform
        span = max(0.0, w.v1 - w.v0)
        self.scroll.blockSignals(True)
        self.scroll.setRange(0, int(max(0.0, w.duration - span) * 1000))
        self.scroll.setPageStep(int(span * 1000))
        self.scroll.setValue(int(w.v0 * 1000))
        self.scroll.setVisible(w.duration > 0 and span < w.duration - 1e-3)
        self.scroll.blockSignals(False)

    # ── ਲੋਡ ──
    def _load_file(self):
        p = pick_open(self, "ਆਵਾਜ਼ ਫਾਈਲ ਖੋਲ੍ਹੋ", "media")
        if p:
            self.load_path(p)

    def load_path(self, path):
        def job(progress=None):
            ed = AudioEditor().load(path)
            return ed
        self.run_job(job, on_done=lambda ed: self._set_editor(ed, os.path.basename(path)), busy="📂 ਖੋਲ੍ਹ ਰਿਹਾ ਹਾਂ…")

    def _set_editor(self, ed, label):
        self.player.stop()
        self._editor, self._label = ed, label
        self.waveform.sel, self.waveform.playhead = None, 0.0
        self._refresh(full=True)
        self.status.setText(f"✅ {label} ਖੁੱਲ੍ਹੀ")

    def load_array(self, audio_array, sr=44100, label="recording"):
        """ਪੁਰਾਣਾ API (main_v5 ਦੀ ਰਿਕਾਰਡਿੰਗ ਇੱਥੇ ਭੇਜਦਾ ਹੈ)."""
        self._set_editor(AudioEditor().load_array(audio_array, sr), label)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        ps = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if ps:
            self.load_path(ps[0])

    # ── ਚੋਣ ──
    def _region(self):
        s = self.waveform.sel
        return (s[0], s[1]) if s else (None, None)

    def _cursor(self):
        return self.waveform.sel[0] if self.waveform.sel else self.waveform.playhead

    def _set_sel(self, sel):
        self.waveform.sel = sel
        self.waveform.update()
        self._on_sel(*(sel or (None, None)))

    def _on_sel(self, a, b):
        if a is None:
            self.sel_a.clear()
            self.sel_b.clear()
            self.sel_lbl.setText("ਚੋਣ ਨਹੀਂ — ਕੰਮ ਸਾਰੀ ਫਾਈਲ ਉੱਤੇ ਲੱਗਣਗੇ")
        else:
            self.sel_a.setText(fmt(a))
            self.sel_b.setText(fmt(b))
            self.sel_lbl.setText(f"ਚੁਣਿਆ: {b - a:.2f} s — '(ਹਿੱਸਾ)' ਵਾਲੇ ਕੰਮ ਸਿਰਫ਼ ਇਸ ਉੱਤੇ")

    def _typed_sel(self):
        try:
            a, b = parse(self.sel_a.text()), parse(self.sel_b.text())
        except ValueError:
            return
        if a is not None and b is not None and b > a and self._editor.audio is not None:
            self._set_sel((max(0.0, a), min(self._editor.duration, b)))

    def _select_all(self):
        if self._editor.audio is not None:
            self._set_sel((0.0, self._editor.duration))

    # ── ਕੰਮ ──
    def _guard(self):
        if self._editor.audio is None:
            self.status.setText("ਪਹਿਲਾਂ ਕੋਈ ਫਾਈਲ ਖੋਲ੍ਹੋ")
            return False
        return True

    def _op(self, name, *a, **k):
        """ਛੋਟਾ ਕੰਮ, ਹੁਣੇ."""
        if not self._guard():
            return
        try:
            getattr(self._editor, name)(*a, **k)
        except Exception as e:
            QMessageBox.warning(self, "ਨਹੀਂ ਹੋਇਆ", str(e))
            return
        if name in ("trim", "cut", "delete", "crop_silence", "remove_silence", "loop", "loop_section",
                    "insert_silence", "paste", "insert"):
            self._set_sel(None)
        self._refresh()
        self.status.setText(f"✅ {name}")

    def _heavy(self, name, *a, **k):
        """ਭਾਰੀ ਕੰਮ (EQ, ਸਫ਼ਾਈ, ਸੁਰ…) background ਵਿੱਚ."""
        if not self._guard():
            return
        ed = self._editor

        def job(progress=None):
            t0 = time.time()
            getattr(ed, name)(*a, **k)
            return time.time() - t0

        def done(sec):
            self._refresh()
            extra = f" ({ed.last_engine})" if name == "denoise" and getattr(ed, "last_engine", "") else ""
            if name == "remove_hum":
                extra = f" ({getattr(ed, 'last_hum_report', {}).get('notched', 0)} ਥਾਵਾਂ)"
            if name == "loudness":
                extra = f" → {ed.measure_lufs()} LUFS"
            self.status.setText(f"✅ {name}{extra} · {sec:.1f}s")
        self.run_job(job, on_done=done, busy=f"⏳ {name}…")

    def _sel_op(self, what):
        if not self._guard():
            return
        a, b = self._region()
        if a is None:
            self.status.setText("ਪਹਿਲਾਂ ਖਿੱਚ ਕੇ ਹਿੱਸਾ ਚੁਣੋ")
            return
        if what == "copy":
            self._editor.copy_region(a, b)
            self.status.setText(f"📋 {b - a:.2f} s copy ਹੋਇਆ")
            return
        self._op(what, a, b)
        if what in ("cut", "delete"):
            self.waveform.playhead = a

    def _paste(self):
        if not self._guard():
            return
        a, b = self._region()
        self._op("paste", a if a is not None else self.waveform.playhead, b)

    def _loop(self):
        a, b = self._region()
        if a is None:
            self._op("loop", self.loop_n.value())
        else:
            self._op("loop_section", a, b, self.loop_n.value())

    def _eq_preset(self, name):
        p = EQ_PRESETS.get(name)
        if p:
            self.lc.setValue(p["low_cut"] or 0)
            self.hc.setValue(p["high_cut"] or 0)
            self.eq_b.setValue(p["bass_db"])
            self.eq_p.setValue(p["presence_db"])
            self.eq_t.setValue(p["treble_db"])

    def _apply_eq(self):
        self._heavy("eq", self.lc.value() or None, self.hc.value() or None, self.eq_b.value(),
                    self.eq_p.value(), self.eq_t.value(), *self._region())

    def _mix_file(self):
        if not self._guard():
            return
        p = pick_open(self, "ਮਿਲਾਉਣ ਲਈ ਫਾਈਲ (ਤਾਨਪੁਰਾ, ਸੰਗੀਤ…)", "media")
        if p:
            self._heavy("mix_in", p, self._cursor(), self.mix_gain.value(), self.mix_loop.isChecked())

    def _insert_file(self):
        if not self._guard():
            return
        p = pick_open(self, "ਪਾਉਣ ਲਈ ਫਾਈਲ", "media")
        if p:
            other, _ = AudioEditor.read_file(p, self._editor.sr, mono=self._editor.channels == 1)
            self._op("insert", other, self._cursor())

    def _undo(self):
        self._editor.undo()
        self._refresh()

    def _redo(self):
        self._editor.redo()
        self._refresh()

    # ── ਸੁਣਨਾ ──
    def _ensure_tmp(self):
        if self._dirty and self._editor.audio is not None:
            import soundfile as sf
            sf.write(self._tmp, self._editor.audio, self._editor.sr, subtype="PCM_16")
            self._dirty = False
            self.player.load(self._tmp)

    def _play_toggle(self):
        if not self._guard():
            return
        if self.player.is_playing():
            self.player.pause()
            self.play_btn.setText("▶ ਚਲਾਓ")
            return
        self._ensure_tmp()
        self.player.play(None, start=self.waveform.playhead)
        self.play_btn.setText("⏸ ਰੋਕੋ")

    def _play_sel(self):
        if not self._guard():
            return
        a, b = self._region()
        self._ensure_tmp()
        self.player.play(None, start=a or 0.0, end=b)
        self.play_btn.setText("⏸ ਰੋਕੋ")

    def _stop(self):
        self.player.stop()
        self.play_btn.setText("▶ ਚਲਾਓ")

    def _on_pos(self, sec):
        self.waveform.set_playhead(sec)
        self.time_lbl.setText(f"{fmt(sec)} / {fmt(self._editor.duration)}")
        if not self.player.is_playing():
            self.play_btn.setText("▶ ਚਲਾਓ")

    def _on_seek(self, sec):
        self.time_lbl.setText(f"{fmt(sec)} / {fmt(self._editor.duration)}")
        if self.player.is_playing():
            self.player.seek(sec)

    # ── ਰਿਕਾਰਡ ──
    def _record(self):
        try:
            import sounddevice as sd
        except Exception:
            QMessageBox.information(self, "Mic", "ਰਿਕਾਰਡ ਲਈ sounddevice ਚਾਹੀਦਾ ਹੈ.\nTerminal: cd ~/Amrit_Virasat && ./setup.sh")
            return
        if self._rec is None:
            self._rec_chunks = []

            def cb(indata, frames, t, status):
                self._rec_chunks.append(indata.copy())
            try:
                self._rec = sd.InputStream(samplerate=44100, channels=1, dtype="float32", callback=cb)
                self._rec.start()
            except Exception as e:
                self._rec = None
                QMessageBox.warning(self, "Mic", f"Mic ਨਹੀਂ ਖੁੱਲ੍ਹਿਆ: {e}")
                return
            self._rec_t0 = time.time()
            self.rec_btn.setText("⏹ ਰੋਕੋ (0s)")
            self._rec_timer = QTimer(self)
            self._rec_timer.timeout.connect(lambda: self.rec_btn.setText(f"⏹ ਰੋਕੋ ({time.time() - self._rec_t0:.0f}s)"))
            self._rec_timer.start(500)
        else:
            self._rec.stop()
            self._rec.close()
            self._rec = None
            self._rec_timer.stop()
            self.rec_btn.setText("🎙 ਰਿਕਾਰਡ")
            if self._rec_chunks:
                y = np.concatenate(self._rec_chunks)[:, 0]
                self.load_array(y, 44100, f"ਰਿਕਾਰਡਿੰਗ {time.strftime('%H:%M')}")

    # ── ਸੇਵ ──
    def _drag_file(self):
        """ਮੌਜੂਦਾ ਆਵਾਜ਼ (ਜਾਂ ਚੁਣਿਆ ਹਿੱਸਾ) ਆਰਜ਼ੀ wav ਬਣਾ ਕੇ ਬਾਹਰ ਖਿੱਚਣ ਲਈ."""
        if self._editor is None or self._editor.audio is None:
            return None
        import tempfile
        a, b = self._region()
        stem = os.path.splitext(os.path.basename(self._label or "amrit"))[0] + ("_ਹਿੱਸਾ" if a is not None else "_edit")
        d = os.path.join(tempfile.gettempdir(), "amrit_drag")
        os.makedirs(d, exist_ok=True)
        return self._editor.export(os.path.join(d, stem + ".wav"), "320k", a, b)

    def _export(self, region=False):
        if not self._guard():
            return
        a, b = self._region() if region else (None, None)
        if region and a is None:
            self.status.setText("ਪਹਿਲਾਂ ਹਿੱਸਾ ਚੁਣੋ")
            return
        stem = os.path.splitext(self._label or "amrit_export")[0] + ("_ਹਿੱਸਾ" if region else "_edit")
        p = pick_save(self, "ਕਿੱਥੇ ਸੇਵ ਕਰਾਂ?", f"{stem}.wav",
                      "WAV (*.wav);;MP3 (*.mp3);;FLAC (*.flac);;M4A (*.m4a);;OGG (*.ogg)")
        if not p:
            return
        if not os.path.splitext(p)[1]:
            p += ".wav"
        self.run_job(self._editor.export, p, "320k", a, b,
                     on_done=lambda out: self.status.setText(f"💾 ਸੇਵ: {out}"), busy="💾 ਸੇਵ ਹੋ ਰਹੀ ਹੈ…")

    def shutdown(self):
        self.player.stop()
        if self._rec is not None:
            try:
                self._rec.stop()
            except Exception:
                pass
        try:
            os.remove(self._tmp)
        except Exception:
            pass
