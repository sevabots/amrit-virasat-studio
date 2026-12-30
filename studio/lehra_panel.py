# -*- coding: utf-8 -*-
"""
lehra_panel.py — 🪘 ਲਹਿਰਾ tab (2026-11-26)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
A lehra (nagma) in a raag and taal, the way iLehra plays one: pick it, set the tempo in matras a minute
(½×, 2×, tap), choose harmonium / sarangi / violin / bansuri / sitar, with the tabla's theka and a tanpura tuned to the
raag. It loops without a gap and always sits on the Studio's one Sa (🎤 Sing / Piano Roll). Write your own
in the same small notation; the screen checks it against the taal and the raag before saving.
Engine: engines/music/lehra.py.
"""
from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QComboBox,
                               QSpinBox, QCheckBox, QPlainTextEdit, QSplitter, QFileDialog, QApplication, QInputDialog)

import i18n
import lehra as L
import sur
from ui_kit import JobHost, btn, heading

try:
    from PySide6.QtMultimedia import QSoundEffect
except Exception:                                      # pragma: no cover
    QSoundEffect = None

OUT_DIR = Path(os.environ.get("AMRIT_LEHRA_OUT", str(Path.home() / "Music" / "Amrit_Lehra")))


class LehraPanel(QWidget, JobHost):
    def __init__(self, parent=None, host=None):
        super().__init__(parent)
        self.host = host
        self.lehra = None
        self.file = None
        self.loop_file = os.path.join(tempfile.gettempdir(), f"amrit_lehra_loop_{os.getpid()}.wav")
        self.playing = False
        self._taps = []
        self._t0 = 0.0
        self._loop_len = 0.0
        self.fx = QSoundEffect(self) if QSoundEffect else None
        self._build()
        self.refresh_library()

    # ── UI ──
    def _build(self):
        Lo = QVBoxLayout(self)
        Lo.setContentsMargins(6, 6, 6, 6)
        Lo.addWidget(heading("🪘 ਲਹਿਰਾ · Lehra",
                             "ਰਾਗ ਤੇ ਤਾਲ ਵਿੱਚ ਨਗਮਾ — ਤਬਲੇ, ਕਥਕ ਤੇ ਰਿਆਜ਼ ਲਈ; ਹਮੇਸ਼ਾ Studio ਦੇ ਇੱਕੋ Sa ਉੱਤੇ"))
        sp = QSplitter(Qt.Horizontal)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._picked)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(4, 0, 0, 0)
        r1 = QHBoxLayout()
        self.inst = QComboBox()
        for k, v in L.INSTRUMENTS.items():
            self.inst.addItem(v, k)
        self.inst.currentIndexChanged.connect(self._settings_changed)
        self.mpm = QSpinBox()
        self.mpm.setRange(*L.MPM_RANGE)
        self.mpm.setValue(160)
        self.mpm.setSuffix(" ਮਾਤਰਾ/ਮਿੰਟ")
        self.mpm.setToolTip("ਲੈਅ ਮਾਤਰਾਵਾਂ ਪ੍ਰਤੀ ਮਿੰਟ (iLehra ਵਾਂਗ, 15–500) · tempo in matras per minute")
        self.mpm.valueChanged.connect(self._settings_changed)
        self.laya = QLabel("")
        self.laya.setStyleSheet("color:#ffcc00;")
        r1.addWidget(QLabel("ਸਾਜ਼"))
        r1.addWidget(self.inst)
        r1.addWidget(self.mpm)
        r1.addWidget(btn("½×", tip="ਅੱਧੀ ਲੈਅ · half tempo", slot=lambda: self.mpm.setValue(max(L.MPM_RANGE[0], self.mpm.value() // 2))))
        r1.addWidget(btn("2×", tip="ਦੁੱਗਣੀ ਲੈਅ · double tempo", slot=lambda: self.mpm.setValue(min(L.MPM_RANGE[1], self.mpm.value() * 2))))
        r1.addWidget(btn("👆 ਤਾਲੀ", tip="ਹਰ ਮਾਤਰਾ ਉੱਤੇ ਦਬਾਓ — ਲੈਅ ਆਪੇ · tap each matra", slot=self.tap))
        r1.addWidget(self.laya)
        r1.addStretch(1)
        rl.addLayout(r1)
        r2 = QHBoxLayout()
        self.melody_cb = QCheckBox("🎹 ਲਹਿਰਾ ਸੁਰ")
        self.melody_cb.setChecked(True)
        self.melody_cb.setToolTip("ਲਹਿਰੇ ਦੀ ਧੁਨ ਚਲਾਓ/ਬੰਦ ਕਰੋ (ਬੰਦ ਕਰਨ 'ਤੇ ਸਿਰਫ਼ ਤਬਲਾ + ਤਾਨਪੁਰਾ) · toggle melody (off = pure Tabla + Tanpura)")
        self.tabla = QCheckBox("🪘 ਤਬਲਾ ਠੇਕਾ")
        self.tabla.setChecked(True)
        self.tanpura = QCheckBox("🎻 ਤਾਨਪੁਰਾ")
        self.tanpura.setChecked(True)
        self.tanpura.setToolTip("ਤਾਨਪੁਰਾ ਆਪਣੀ ਚਾਲ ਉੱਤੇ, ਪਹਿਲੀ ਤਾਰ ਰਾਗ ਅਨੁਸਾਰ (ਪ, ਜਾਂ ਮ ਜਿੱਥੇ ਪ ਨਹੀਂ) · tuned to the raag")
        self.avartans = QSpinBox()
        self.avartans.setRange(1, 64)
        self.avartans.setValue(4)
        self.avartans.setPrefix("× ")
        self.avartans.setToolTip("ਕਿੰਨੇ ਆਵਰਤਨ (loop ਅਤੇ WAV) · avartans")
        for w in (self.melody_cb, self.tabla, self.tanpura):
            w.toggled.connect(self._settings_changed)
        self.avartans.valueChanged.connect(self._settings_changed)
        self.sa_l = QLabel("")
        self.sa_l.setStyleSheet("color:#00aaff;")
        self.sa_l.setToolTip("Sa 🎤 ਗਾਓ ਜਾਂ 🎹 Piano Roll ਵਿੱਚ ਬਦਲੋ — ਸਾਰਾ Studio ਇੱਕੋ ਸੁਰ ਉੱਤੇ · change Sa in Sing or Piano Roll")
        for w in (self.melody_cb, self.tabla, self.tanpura, QLabel("ਆਵਰਤਨ"), self.avartans, self.sa_l):
            r2.addWidget(w)
        r2.addStretch(1)
        rl.addLayout(r2)
        self.theka_l = QLabel("")
        self.theka_l.setWordWrap(True)
        self.theka_l.setStyleSheet("color:#F4A848;font-size:12px;font-family:monospace;")
        rl.addWidget(self.theka_l)
        r3 = QHBoxLayout()
        self.play_b = btn("▶ ਚਲਾਓ", "#00e676", slot=self.toggle_play)
        r3.addWidget(self.play_b)
        r3.addWidget(btn("💾 WAV", tip="ਆਵਰਤਨਾਂ ਸਮੇਤ WAV ਫ਼ਾਈਲ · save as WAV", slot=self._export))
        r3.addWidget(btn("➕ 🎚 ਅਰੇਂਜ", tip="ਅਰੇਂਜ ਵਿੱਚ ਨਵੇਂ ਟ੍ਰੈਕ ਉੱਤੇ · onto a new Arrange track", slot=self.to_arrange))
        self.matra_l = QLabel("")
        self.matra_l.setStyleSheet("font-size:20px;color:#F4A848;font-weight:bold;")
        r3.addStretch(1)
        r3.addWidget(self.matra_l)
        rl.addLayout(r3)
        self.edit = QPlainTextEdit()
        self.edit.setStyleSheet("font-family:monospace;font-size:13px;")
        self.edit.setToolTip("ਇੱਕ ਸਤਰ = ਇੱਕ ਆਵਰਤਨ · | = ਵਿਭਾਗ · ਹਰ ਸ਼ਬਦ = ਇੱਕ ਮਾਤਰਾ\n"
                             "S R g M P d N (ਛੋਟਾ = ਕੋਮਲ, m = ਤੀਵ੍ਰ) · .N ਮੰਦਰ · S' ਤਾਰ · R,g = ਇੱਕ ਮਾਤਰਾ ਵਿੱਚ ਦੋ · - ਲਮਕਾਓ · ~ ਚੁੱਪ")
        rl.addWidget(self.edit, 1)
        r4 = QHBoxLayout()
        r4.addWidget(btn("✔ ਜਾਂਚੋ", tip="ਤਾਲ ਦੇ ਵਿਭਾਗ ਅਤੇ ਰਾਗ ਦੇ ਸੁਰ · check against taal and raag", slot=self.check_text))
        r4.addWidget(btn("💾 ਮੇਰਾ ਲਹਿਰਾ", "#00aaff", tip="ਆਪਣਾ ਲਹਿਰਾ ਸੰਭਾਲੋ (~/.amrit_virasat/lehras) · save as yours", slot=self.save_mine))
        self.check_l = QLabel("")
        self.check_l.setWordWrap(True)
        r4.addWidget(self.check_l, 1)
        rl.addLayout(r4)
        self.by_l = QLabel("")
        self.by_l.setWordWrap(True)
        self.by_l.setStyleSheet("color:#8b90b8;font-size:11px;")
        rl.addWidget(self.by_l)
        sp.addWidget(self.list)
        sp.addWidget(right)
        sp.setSizes([260, 700])
        Lo.addWidget(sp, 1)
        foot = QHBoxLayout()
        bar, status = self.busy_widgets()
        foot.addWidget(status, 1)
        foot.addWidget(bar)
        Lo.addLayout(foot)
        self._tick = QTimer(self)
        self._tick.setInterval(50)
        self._tick.timeout.connect(self._show_matra)
        self._rerender = QTimer(self)
        self._rerender.setSingleShot(True)
        self._rerender.setInterval(350)
        self._rerender.timeout.connect(self._restart)
        self._update_laya()

    # ── library ──
    def refresh_library(self, select=None):
        self.items = L.library()
        self.list.blockSignals(True)
        self.list.clear()
        for it in self.items:
            self.list.addItem(QListWidgetItem(self.label(it)))
        self.list.blockSignals(False)
        idx = next((i for i, it in enumerate(self.items) if select and it["file"] == select), 0)
        if self.items:
            self.list.setCurrentRow(idx)
            self._picked(idx)

    @staticmethod
    def label(it):
        """Two lines for the list: the name (yours marked 🙋), then raag · taal · matras — in English on an English screen."""
        t = L.TAALS.get(it["taal"], {})
        if i18n.current() == "en":
            top = it["name"] if it["mine"] else f"{it['raag']} · {it['taal']}"
            return f"{'🙋 ' if it['mine'] else ''}{top}\n   {it['raag']} · {it['taal']} · {t.get('matras', '?')} matras"
        raag = L.RAAGS.get(it["raag"], {}).get("pa", it["raag"])
        return f"{'🙋 ' if it['mine'] else ''}{it['name']}\n   {raag} · {t.get('pa', it['taal'])} · {t.get('matras', '?')} ਮਾਤਰਾ"

    def _picked(self, i):
        if not 0 <= i < len(self.items):
            return
        self.file = self.items[i]["file"]
        self.lehra = L.load(self.file)
        self.edit.setPlainText(Path(self.file).read_text(encoding="utf-8"))
        self.by_l.setText(self.lehra.get("by") or "")
        self.check_text()
        if self.playing:
            self._rerender.start()

    # ── checks / own lehras ──
    def check_text(self):
        try:
            lh = L.parse(self.edit.toPlainText())
            errs = L.check(lh)
        except Exception as e:
            lh, errs = None, [str(e)]
        if errs:
            self.check_l.setText("⚠️ " + " · ".join(errs[:3]))
            self.check_l.setStyleSheet("color:#ff8a65;")
            return None
        self.lehra = lh
        t = L.TAALS[lh["taal"]]
        en = i18n.current() == "en"
        raag = lh["raag"] if en else L.RAAGS.get(lh["raag"], {}).get("pa", lh["raag"])
        self.check_l.setText(f"✅ {raag} · {lh['taal'] if en else t['pa']} {t['vibhag']} · "
                             f"{len(lh['avartans'])} ਆਵਰਤਨ")
        self.check_l.setStyleSheet("color:#00e676;")
        # Show the authentic vibhag-grouped theka bols so users see the exact chaal
        toks = t["theka"].split()
        parts, pos = [], 0
        for sz in t["vibhag"]:
            parts.append(" ".join(toks[pos:pos + sz]))
            pos += sz
        self.theka_l.setText(f"🪘 ਠੇਕਾ · {t['matras']}M ({t.get('mpm', 120)} MPM):  | " + " | ".join(parts) + " |")
        return lh

    def save_mine(self, name=None):
        lh = self.check_text()
        if lh is None:
            return None
        if name is None:
            name, ok = QInputDialog.getText(self, "ਮੇਰਾ ਲਹਿਰਾ", "ਨਾਂ · name", text=lh["name"])
            if not ok:
                return None
        lh["name"] = name or lh["name"]
        p = L.save_mine(lh, name)
        self.refresh_library(select=p)
        self.status.setText(f"💾 {Path(p).name}")
        return p

    # ── tempo ──
    def tap(self):
        now = time.monotonic()
        self._taps = [t for t in self._taps if now - t < 4.0] + [now]
        if len(self._taps) >= 3:
            gaps = [b - a for a, b in zip(self._taps, self._taps[1:])]
            self.mpm.setValue(int(round(60.0 / (sum(gaps) / len(gaps)))))

    def _update_laya(self):
        m = self.mpm.value()
        laya = sur.laya(m)
        if i18n.current() == "en":
            laya = laya.split(" · ")[-1]
        self.laya.setText(f"{laya} · {60.0 / m:.2f} s/ਮਾਤਰਾ")
        d = sur.load()
        self.sa_l.setText(f"Sa {d['note']}{d['octave']} {d['cents']:+.0f}¢ = {d['sa_hz']:.1f} Hz")

    def _settings_changed(self, *_):
        self._update_laya()
        if self.playing:
            self._rerender.start()

    # ── sound ──
    def make(self, avartans=None, loop=True):
        lh = self.check_text()
        if lh is None:
            raise ValueError(self.check_l.text())
        return L.render(lh, self.mpm.value(), avartans or self.avartans.value(), self.inst.currentData(),
                        sur.sa_hz(), self.tabla.isChecked(), self.tanpura.isChecked(), loop=loop,
                        melody=self.melody_cb.isChecked())

    def toggle_play(self):
        if self.playing:
            self.stop()
        else:
            self.play()

    def play(self):
        self._update_laya()

        def work(progress=None):
            y = self.make(loop=True)
            L.save_wav(y, self.loop_file)
            return len(y) / L.SR

        def done(secs):
            self._loop_len = secs
            self.playing = True
            self.play_b.setText("■ ਰੋਕੋ")
            if self.fx is not None:
                self.fx.stop()
                self.fx.setSource(QUrl.fromLocalFile(self.loop_file))
                self.fx.setLoopCount(-2)                 # QSoundEffect.Infinite: the loop joins without a gap
                self.fx.play()
            self._t0 = time.monotonic()
            self._tick.start()
            self.status.setText(f"▶ {self.lehra['name']} · {self.mpm.value()} ਮਾਤਰਾ/ਮਿੰਟ · loop {secs:.1f} s")
        self.run_job(work, on_done=done, busy="🪘 ਲਹਿਰਾ ਬਣ ਰਿਹਾ ਹੈ… · making the lehra")

    def _restart(self):
        if self.playing:
            self.play()

    def stop(self):
        self.playing = False
        if self.fx is not None:
            self.fx.stop()
        self._tick.stop()
        self.play_b.setText("▶ ਚਲਾਓ")
        self.matra_l.setText("")

    def current_matra(self):
        """(matra 1…N, is sam, is khali) from the time since play started — what the big counter shows."""
        if not self.lehra or not self._loop_len:
            return None
        t = L.TAALS[self.lehra["taal"]]
        m = int(((time.monotonic() - self._t0) % self._loop_len) / (60.0 / self.mpm.value())) % t["matras"] + 1
        return m, m == 1, m in t["khali"]

    def _show_matra(self):
        cm = self.current_matra()
        if cm:
            m, sam, khali = cm
            self.matra_l.setText(f"{'✕ ਸਮ' if sam else ('○ ਖ਼ਾਲੀ' if khali else '')} {m}")

    def _export(self):
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        base = f"{self.lehra['name'] if self.lehra else 'lehra'}_{self.mpm.value()}mpm".replace(" ", "_").replace("·", "")
        p, _ = QFileDialog.getSaveFileName(self, "WAV", str(OUT_DIR / f"{base}.wav"), "WAV (*.wav)")
        if p:
            self.export_to(p)

    def export_to(self, path):
        def done(p):
            self.exported = p
            self.status.setText(f"💾 {Path(p).name}")
        self.run_job(lambda progress=None: L.save_wav(self.make(loop=False), path), on_done=done,
                     busy="💾 ਲਹਿਰਾ WAV ਬਣ ਰਿਹਾ ਹੈ…")

    def to_arrange(self):
        host = self.host
        if host is None:
            for w in QApplication.topLevelWidgets():
                if getattr(w, "arrange_panel", None) is not None:
                    host = w
                    break
        ap = getattr(host, "arrange_panel", None) if host is not None else None
        if ap is None:
            self.status.setText("⚠️ 🎚 ਅਰੇਂਜ ਨਹੀਂ ਮਿਲਿਆ · Arrange is not open")
            return None
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        p = str(OUT_DIR / f"lehra_{int(time.time())}.wav")
        L.save_wav(self.make(loop=False), p)
        made = ap.add_from_path(p)
        self.status.setText(f"➕ 🎚 ਅਰੇਂਜ: {Path(p).name}")
        return made

    def showEvent(self, e):
        self._update_laya()
        super().showEvent(e)

    def shutdown(self):
        self.stop()
