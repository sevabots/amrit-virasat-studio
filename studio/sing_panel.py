# -*- coding: utf-8 -*-
"""
sing_panel.py — 🎤 ਸੁਰ ਲਕੀਰ · sing and see your pitch (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
The 5th tab of 🎸 Song Tools (idea from NaadSadhana): sing into the microphone and your voice is drawn
as a line over the swar lines (ਸਾ ਰੇ ਗ ਮ ਪ ਧ ਨੀ, ਮੰਦਰ–ਮੱਧ–ਤਾਰ) of your own Sa, with a tanpura at that Sa.

  • Sa: pick the note, take it from the song's key (🎸), or 🎤 sing your Sa for 3 seconds
  • 🪕 tanpura at your Sa (first string Pa / Ma / Ni), looping; 🎵 the loaded song can play along
  • the line is green on the swar (±15 cents), amber close, red off; big swar name + cents now
  • ⏹ after singing: how much of the time was on the swar, and which swar runs high or low

Pitch: engines/media/pitch_live.py (YIN, plain numpy, ~40× faster than real time).
Microphone: Qt QAudioSource. On a Mac the first time, allow the microphone for Terminal / Python
(System Settings → Privacy & Security → Microphone).
"""
from __future__ import annotations

import time
from collections import deque

import numpy as np
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout, QWidget)

import pitch_live as pl
from ui_kit import Player, btn

LO, HI = -7, 14                      # ਮੰਦਰ ਮ … ਤਾਰ ਗ (Sa ਤੋਂ semitones)


class PitchView(QWidget):
    """The last `window` seconds of your voice over the swar lines."""

    def __init__(self, parent=None, window=10.0):
        super().__init__(parent)
        self.window = window
        self.pts = deque()               # (t, step-float or None, off)
        self.now = 0.0
        self.setMinimumHeight(300)

    def clear(self):
        self.pts.clear()
        self.now = 0.0
        self.update()

    def add(self, t, cents, off):
        self.now = t
        self.pts.append((t, None if cents is None else cents / 100.0, off))
        while self.pts and self.pts[0][0] < t - self.window:
            self.pts.popleft()

    def _y(self, step):
        top, bot = 14, self.height() - 14
        return bot - (step - LO) / (HI - LO) * (bot - top)

    @staticmethod
    def color(off):
        a = abs(off)
        return QColor("#00ff88") if a <= pl.IN_TUNE else QColor("#F4A848") if a <= 35 else QColor("#ff6b6b")

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0d1022"))
        left = 64
        f = QFont(p.font())
        f.setPointSize(10)
        p.setFont(f)
        for s in range(LO, HI + 1):
            pc, o = s % 12, s // 12
            y = self._y(s)
            shuddh = pc in pl.SHUDDH
            pen = QPen(QColor("#F4A848") if pc == 0 else QColor("#39406a") if shuddh else QColor("#22284a"))
            pen.setWidthF(2.0 if pc == 0 else 1.0)
            if not shuddh:
                pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            p.drawLine(left, int(y), W - 6, int(y))
            if shuddh:
                p.setPen(QColor("#F4A848") if pc == 0 else QColor("#c8cce6"))
                mark = "·" if o < 0 else "'" if o > 0 else ""
                p.drawText(QRectF(4, y - 9, left - 8, 18), Qt.AlignRight | Qt.AlignVCenter,
                           f"{mark}{pl.SWAR_PA[pc]}{mark}")
        if not self.pts:
            p.setPen(QColor("#6b7090"))
            p.drawText(self.rect(), Qt.AlignCenter, "🎤 ਗਾਉਣਾ ਸ਼ੁਰੂ ਕਰੋ — ਤੁਹਾਡੀ ਆਵਾਜ਼ ਇੱਥੇ ਲਕੀਰ ਬਣੇਗੀ")
            return
        x_of = lambda t: left + (W - 6 - left) * (1 - (self.now - t) / self.window)
        prev = None
        for t, st, off in self.pts:
            if st is None or not (LO - 1 <= st <= HI + 1):
                prev = None
                continue
            x, y = x_of(t), self._y(st)
            if prev is not None:
                pen = QPen(self.color(off))
                pen.setWidthF(3.0)
                p.setPen(pen)
                p.drawLine(int(prev[0]), int(prev[1]), int(x), int(y))
            prev = (x, y)
        t, st, off = self.pts[-1]
        if st is not None and LO - 1 <= st <= HI + 1:
            p.setPen(Qt.NoPen)
            p.setBrush(self.color(off))
            p.drawEllipse(QRectF(x_of(t) - 7, self._y(st) - 7, 14, 14))


class SingTab(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host                 # SongToolsPanel: chords0, player, status, run_job
        self.tracker = None
        self.points = []
        self.mode = None                 # None | "sing" | "sa"
        self._src = self._io = None
        self._fmt = None
        self.sa_fine = 0.0
        self._last_level_t = 0.0
        self.tan = Player(self)
        self.tan.stopped.connect(self._tan_again)
        L = QVBoxLayout(self)
        L.setContentsMargins(8, 8, 8, 8)
        hint = QLabel("ਗਾਓ ਤੇ ਆਪਣਾ ਸੁਰ ਵੇਖੋ — ਸਾ ਰੇ ਗ ਮ ਪ ਧ ਨੀ ਦੀਆਂ ਲਕੀਰਾਂ ਤੇ, ਤਾਨਪੁਰੇ ਨਾਲ · sing and see your pitch on "
                      "your own Sa (ਹਰਾ = ਸੁਰ ਤੇ ±15¢). ਗੀਤ ਨਾਲ ਗਾਉਣਾ ਹੋਵੇ ਤਾਂ headphones ਲਾਓ.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#9aa1c2;font-size:11px;")
        L.addWidget(hint)

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("ਸਾ (Sa):"))
        self.sa_note = QComboBox()
        for i, n in enumerate(pl.NOTE_NAMES):
            self.sa_note.addItem(n, i)
        self.sa_oct = QSpinBox()
        self.sa_oct.setRange(1, 5)
        self.sa_oct.setValue(3)
        self.sa_oct.setToolTip("ਅਸ਼ਟਕ: ਆਦਮੀ ਅਕਸਰ 3 (C3 ≈ 131 Hz), ਔਰਤਾਂ 4")
        self.sa_note.currentIndexChanged.connect(self._sa_changed)
        self.sa_oct.valueChanged.connect(self._sa_changed)
        r1.addWidget(self.sa_note)
        r1.addWidget(self.sa_oct)
        self.sa_l = QLabel()
        self.sa_l.setMinimumWidth(130)
        r1.addWidget(self.sa_l)
        r1.addWidget(btn("🎸 ਗੀਤ ਤੋਂ", None, tip="ਗੀਤ ਦਾ Sa (ਪਹਿਲਾਂ 🎸 ਕੌਰਡ ਟੈਬ ਵਿੱਚ ਕੌਰਡ ਲੱਭੋ)", slot=self._sa_from_song))
        self.sa_sing_b = btn("🎤 ਗਾ ਕੇ ਦੱਸੋ", None, tip="ਆਪਣਾ Sa 3 ਸਕਿੰਟ ਗਾਓ — ਉਹੀ Sa ਬਣ ਜਾਵੇਗਾ (ਬਾਰੀਕ cents ਸਮੇਤ)",
                             slot=self._sa_by_singing)
        r1.addWidget(self.sa_sing_b)
        r1.addStretch()
        L.addLayout(r1)

        r2 = QHBoxLayout()
        self.tan_cb = QCheckBox("🪕 ਤਾਨਪੁਰਾ")
        self.tan_cb.setChecked(True)
        self.tan_first = QComboBox()
        for k, lab in (("Pa", "ਪ–ਸਾ–ਸਾ–ਸਾ"), ("Ma", "ਮ–ਸਾ–ਸਾ–ਸਾ"), ("Ni", "ਨੀ–ਸਾ–ਸਾ–ਸਾ")):
            self.tan_first.addItem(lab, k)
        self.tan_first.setToolTip("ਪਹਿਲੀ ਤਾਰ: ਪ (ਆਮ), ਮ (ਜਿਨ੍ਹਾਂ ਰਾਗਾਂ ਵਿੱਚ ਪ ਨਹੀਂ), ਨੀ")
        self.tan_cb.toggled.connect(lambda _=False: self._tan_update())
        self.tan_first.currentIndexChanged.connect(lambda _=0: self._tan_update(force=True))
        r2.addWidget(self.tan_cb)
        r2.addWidget(self.tan_first)
        self.song_cb = QCheckBox("🎵 ਗੀਤ ਵੀ ਨਾਲ")
        self.song_cb.setToolTip("ਉੱਪਰ ਲੱਦਿਆ ਗੀਤ ਨਾਲ ਚੱਲੇ (A–B ਹੋਵੇ ਤਾਂ ਉੱਥੋਂ) — headphones ਨਾਲ")
        r2.addWidget(self.song_cb)
        r2.addWidget(QLabel("🎙"))
        self.mic = QComboBox()
        self.mic.setMinimumWidth(180)
        r2.addWidget(self.mic)
        r2.addStretch()
        L.addLayout(r2)

        r3 = QHBoxLayout()
        self.go_b = btn("🎤 ਗਾਉਣਾ ਸ਼ੁਰੂ · Start", "#00ff88", slot=self.toggle)
        r3.addWidget(self.go_b)
        self.now_l = QLabel("—")
        self.now_l.setStyleSheet("font-size:28px;font-weight:bold;color:#e8e8f4;padding:0 14px;")
        self.now_l.setMinimumWidth(220)
        r3.addWidget(self.now_l)
        self.off_l = QLabel("")
        self.off_l.setStyleSheet("font-size:16px;color:#9aa1c2;")
        r3.addWidget(self.off_l, 1)
        L.addLayout(r3)

        self.view = PitchView()
        L.addWidget(self.view, 1)
        self.sum_l = QLabel("")
        self.sum_l.setWordWrap(True)
        self.sum_l.setStyleSheet("font-size:13px;color:#d8dcf0;")
        L.addWidget(self.sum_l)
        self._fill_mics()
        try:                                       # ਇੱਕੋ ਸੁਰ: start from the Studio's Sa (sur.py, 2026-11-26)
            import sur
            d = sur.load()
            self.set_sa(sur.NOTE_NAMES.index(d["note"]), d["octave"], d["cents"])
        except Exception:
            self._sa_changed()

    # ── Sa ──
    def sa_hz(self):
        return pl.note_hz(self.sa_note.currentData(), self.sa_oct.value()) * 2 ** (self.sa_fine / 1200)

    def _sa_changed(self, *_):
        if not getattr(self, "_keep_fine", False):
            self.sa_fine = 0.0
        fine = f" {self.sa_fine:+.0f}¢" if abs(self.sa_fine) >= 1 else ""
        self.sa_l.setText(f"{self.sa_note.currentText()}{self.sa_oct.value()}{fine} = {self.sa_hz():.1f} Hz")
        try:                                       # the same Sa for the sequencer, tanpura, tabla and notes
            import sur
            sur.save(note=self.sa_note.currentText(), octave=self.sa_oct.value(), cents_=self.sa_fine)
        except Exception:
            pass
        self._tan_update(force=True)

    def set_sa(self, pc, octave, fine=0.0):
        self._keep_fine = True
        self.sa_fine = float(fine)
        self.sa_note.blockSignals(True)
        self.sa_note.setCurrentIndex(int(pc) % 12)
        self.sa_note.blockSignals(False)
        self.sa_oct.blockSignals(True)
        self.sa_oct.setValue(int(octave))
        self.sa_oct.blockSignals(False)
        self._sa_changed()
        self._keep_fine = False

    def _sa_from_song(self):
        ch = getattr(self.host, "chords0", None)
        if not ch or ch.get("sa") is None:
            self.host.status.setText("🎸 ਪਹਿਲਾਂ 'ਕੌਰਡ ਤੇ ਸੁਰ' ਟੈਬ ਵਿੱਚ ਕੌਰਡ ਲੱਭੋ — ਫਿਰ ਗੀਤ ਦਾ Sa ਇੱਥੇ ਆ ਜਾਵੇਗਾ")
            return False
        self.set_sa(int(ch["sa"]) % 12, self.sa_oct.value())
        self.host.status.setText(f"🎸 ਗੀਤ ਦਾ Sa: {pl.NOTE_NAMES[int(ch['sa']) % 12]} (ਅਸ਼ਟਕ ਆਪਣੀ ਆਵਾਜ਼ ਮੁਤਾਬਕ ਚੁਣੋ)")
        return True

    def _sa_by_singing(self):
        if self.mode:
            return
        self.sum_l.setText("🎤 ਆਪਣਾ Sa ਲੰਮਾ ਗਾਓ… (3 ਸਕਿੰਟ)")
        if self.start("sa"):
            QTimer.singleShot(3200, self._sa_done)

    def _sa_done(self):
        if self.mode != "sa":
            return
        pts = list(self.points)
        self.stop(summary=False)
        self.use_sa_points(pts)

    def use_sa_points(self, pts):
        r = pl.sa_from_singing(pts)
        if r is None:
            self.sum_l.setText("🎤 Sa ਸਾਫ਼ ਨਹੀਂ ਸੁਣਿਆ — ਇੱਕੋ ਸੁਰ ਲੰਮਾ ਤੇ ਟਿਕਵਾਂ ਗਾਓ, ਫਿਰ ਦਬਾਓ")
            return None
        sa, name, off = r
        pc, octv, off = pl.hz_note(sa)
        self.set_sa(pc, octv, off)
        self.sum_l.setText(f"🎤 ਤੁਹਾਡਾ Sa: {name} {off:+.0f}¢ = {sa:.1f} Hz — ਲਕੀਰਾਂ ਤੇ ਤਾਨਪੁਰਾ ਹੁਣ ਇਸੇ ਤੇ")
        return sa

    # ── ਤਾਨਪੁਰਾ ──
    def _tan_update(self, force=False):
        if not hasattr(self, "tan_cb"):
            return
        if self.mode != "sing" or not self.tan_cb.isChecked():
            self.tan.stop()
            return
        if force or not self.tan.is_playing():
            self._tan_start()

    def _tan_start(self):
        sa, first = self.sa_hz(), self.tan_first.currentData()

        def job(progress=None):
            return pl.tanpura_file(sa, first)

        def done(path):
            self.tan_file = path
            if self.mode == "sing" and self.tan_cb.isChecked():
                self.tan.play(path, start=0)
        self.host.run_job(job, on_done=done, on_fail=lambda m: self.sum_l.setText("🪕 ❌ " + m[:200]),
                          busy="🪕 ਤਾਨਪੁਰਾ ਤੁਹਾਡੇ Sa ਤੇ ਮਿਲਾ ਰਿਹਾ ਹਾਂ (ਪਹਿਲੀ ਵਾਰ)…")

    def _tan_again(self):
        if self.mode == "sing" and self.tan_cb.isChecked() and self.tan.at_end():
            self.tan.play(None, start=0)

    # ── mic ──
    def _fill_mics(self):
        self.mic.clear()
        try:
            from PySide6.QtMultimedia import QMediaDevices
            default = QMediaDevices.defaultAudioInput()
            for d in QMediaDevices.audioInputs():
                self.mic.addItem(d.description(), d)
                if d.id() == default.id():
                    self.mic.setCurrentIndex(self.mic.count() - 1)
        except Exception:
            pass
        if not self.mic.count():
            self.mic.addItem("(ਕੋਈ mic ਨਹੀਂ ਮਿਲਿਆ)", None)

    def _ask_permission(self):
        try:
            from PySide6.QtCore import QMicrophonePermission, Qt as _Qt
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            perm = QMicrophonePermission()
            st = app.checkPermission(perm)
            if st == _Qt.PermissionStatus.Undetermined:
                app.requestPermission(perm, self, lambda p: None)
            return st != _Qt.PermissionStatus.Denied
        except Exception:
            return True

    def _mic_open(self):
        from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
        dev = self.mic.currentData()
        if dev is None:
            dev = QMediaDevices.defaultAudioInput()
        if dev is None or dev.isNull():
            raise RuntimeError("ਕੋਈ microphone ਨਹੀਂ ਮਿਲਿਆ")
        fmt = QAudioFormat()
        fmt.setSampleRate(22050)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Float)
        if not dev.isFormatSupported(fmt):
            fmt = dev.preferredFormat()
        self._fmt = fmt
        self._src = QAudioSource(dev, fmt, self)
        self._io = self._src.start()
        if self._io is None:
            raise RuntimeError("microphone ਖੁੱਲ੍ਹਿਆ ਨਹੀਂ")
        self._io.readyRead.connect(self._mic_read)
        return fmt.sampleRate()

    def _mic_read(self):
        if self._io is None:
            return
        data = bytes(self._io.readAll())
        if not data:
            return
        from PySide6.QtMultimedia import QAudioFormat
        sf_ = self._fmt.sampleFormat()
        if sf_ == QAudioFormat.SampleFormat.Float:
            x = np.frombuffer(data, np.float32)
        elif sf_ == QAudioFormat.SampleFormat.Int16:
            x = np.frombuffer(data, np.int16) / 32768.0
        elif sf_ == QAudioFormat.SampleFormat.Int32:
            x = np.frombuffer(data, np.int32) / 2147483648.0
        else:
            x = (np.frombuffer(data, np.uint8).astype(np.float32) - 128) / 128.0
        ch = max(1, self._fmt.channelCount())
        if ch > 1:
            x = x[: len(x) // ch * ch].reshape(-1, ch).mean(axis=1)
        self.feed(x)

    # ── ਚਲਾਉਣਾ ──
    def toggle(self):
        if self.mode == "sing":
            self.stop()
        elif not self.mode:
            self.start("sing")

    def start(self, mode="sing", sr=None):
        """mode 'sing' (with tanpura/song) or 'sa'. sr given = no microphone (samples come via feed())."""
        self.points = []
        self.view.clear()
        self.sum_l.setText(self.sum_l.text() if mode == "sa" else "")
        try:
            if sr is None:
                self._ask_permission()
                sr = self._mic_open()
        except Exception as e:
            self.sum_l.setText(f"🎙 ❌ {e}. Mac ਤੇ: System Settings → Privacy & Security → Microphone → "
                               "Terminal / Python ਨੂੰ ਇਜਾਜ਼ਤ ਦਿਓ.")
            return False
        self.tracker = pl.Tracker(sr)
        self.mode = mode
        self._t0 = time.time()
        self._heard = False
        if mode == "sing":
            self.go_b.setText("⏹ ਰੋਕੋ · Stop")
            self._tan_update(force=True)
            if self.song_cb.isChecked() and getattr(self.host, "path", None):
                h = self.host
                h._play_from(h.loop_a if h.loop_a is not None else 0.0)
            QTimer.singleShot(3000, self._check_heard)
        return True

    def _check_heard(self):
        if self.mode and not self._heard:
            self.sum_l.setText("🎙 mic ਤੋਂ ਆਵਾਜ਼ ਨਹੀਂ ਆ ਰਹੀ — mic ਚੁਣੋ, ਨੇੜੇ ਗਾਓ. Mac ਤੇ ਪਹਿਲੀ ਵਾਰ: System Settings → "
                               "Privacy & Security → Microphone → Terminal / Python ਨੂੰ ਇਜਾਜ਼ਤ.")

    def stop(self, summary=True):
        if self._src is not None:
            try:
                self._src.stop()
            except Exception:
                pass
        self._src = self._io = None
        was = self.mode
        self.mode = None
        self.tan.stop()
        self.go_b.setText("🎤 ਗਾਉਣਾ ਸ਼ੁਰੂ · Start")
        if was == "sing" and self.song_cb.isChecked():
            self.host._stop()
        if summary and was == "sing":
            self.result = pl.summary(self.points, self.sa_hz())
            self.sum_l.setText(self.result["text"])
        return self.points

    def feed(self, samples):
        """Samples from the mic (or a test) → line, big swar name, cents."""
        if not self.tracker:
            return []
        pts = self.tracker.feed(samples)
        if not pts:
            return pts
        self.points.extend(pts)
        sa = self.sa_hz()
        last = None
        for t, hz, lvl in pts:
            if lvl > 0.02:
                self._heard = True
            if hz:
                s = pl.swar_of(hz, sa)
                self.view.add(t, s["cents"], s["off"])
                last = s
            else:
                self.view.add(t, None, 0.0)
        self.view.update()
        if last:
            oct_ = "" if last["octave"] == 0 else f" ({pl.octave_word(last['octave'])})"
            self.now_l.setText(f"{last['pa']}{oct_}")
            c = PitchView.color(last["off"]).name()
            self.now_l.setStyleSheet(f"font-size:28px;font-weight:bold;color:{c};padding:0 14px;")
            word = "ਠੀਕ ✓" if abs(last["off"]) <= pl.IN_TUNE else ("ਉੱਚਾ ↓" if last["off"] > 0 else "ਨੀਵਾਂ ↑")
            self.off_l.setText(f"{last['off']:+.0f}¢ {word}  ·  {last['name']}")
        return pts

    def shutdown(self):
        try:
            self.stop(summary=False)
        except Exception:
            pass
