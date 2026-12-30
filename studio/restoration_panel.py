"""
restoration_panel.py — ਪੁਰਾਣੀ ਰਿਕਾਰਡਿੰਗ ਬਹਾਲੀ Panel
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
2 tabs:
  🎚 Restore   — ਤਵੇ ਵਾਲੀਆਂ ਰਿਕਾਰਡਿੰਗਾਂ ਸਾਫ਼ ਕਰੋ
  🎙 Archive   — ਕਲਾਕਾਰਾਂ ਦੀ ਵਿਰਾਸਤ ਸੰਭਾਲੋ
"""

import os
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar,
                               QTextEdit, QComboBox, QFileDialog, QGroupBox, QSlider, QCheckBox, QTabWidget,
                               QLineEdit, QSpinBox)
from PySide6.QtCore import Qt, QThread, Signal


class RestoreWorker(QThread):
    progress = Signal(int, str)
    done     = Signal(object)   # engine or None

    def __init__(self, engine, mode, **kwargs):
        super().__init__()
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
        self.engine = engine; self.mode = mode; self.kwargs = kwargs

    def run(self):
        try:
            if self.mode == "full":
                self.engine.full_restore(
                    strength=self.kwargs.get("strength", 0.5),
                    is_78rpm=self.kwargs.get("is_78rpm", True),
                    hum_freq=self.kwargs.get("hum_freq", 50),
                    progress_cb=self.progress.emit)
            self.done.emit(self.engine)
        except Exception as e:
            self.progress.emit(0, f"❌ {e}")
            self.done.emit(None)


class RestorationPanel(QWidget):
    """
    Add to main_v5.py:
      from restoration_panel import RestorationPanel
      self.restore_panel = RestorationPanel()
      tabs.addTab(self.restore_panel, "🎚 Restore")
    """
    restored_ready = Signal(str)   # output path

    def __init__(self, parent=None):
        super().__init__(parent)
        self._engine  = None
        self._archive = None
        self._loaded_file = None
        self._init()
        self._build()

    def _init(self):
        try:
            from amrit_restoration import RestorationEngine, LegacyArchive
            self._engine  = RestorationEngine()
            self._archive = LegacyArchive()
        except ImportError as e:
            print(f"[RestorationPanel] {e}")

    def _build(self):
        l = QVBoxLayout(self)
        l.setContentsMargins(0,0,0,0)
        tabs = QTabWidget()
        tabs.addTab(self._tab_restore(), "🎚 Restore")
        tabs.addTab(self._tab_archive(), "🎙 Archive")
        l.addWidget(tabs)

    # ── TAB 1: RESTORE ────────────────────────────────────────
    def _tab_restore(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)

        intro = QLabel(
            "ਤਵੇ ਵਾਲੀਆਂ (78rpm) ਪੁਰਾਣੀਆਂ ਰਿਕਾਰਡਿੰਗਾਂ ਨੂੰ ਜ਼ਿੰਦਾ ਕਰੋ।\n"
            "ਬੜੇ ਗ਼ੁਲਾਮ ਅਲੀ ਖਾਂ, ਉਸਤਾਦ ਅੱਲਾ ਰੱਖਾ ਖਾਂ ਵਰਗੇ ਖ਼ਜ਼ਾਨੇ ਸੰਭਾਲੋ।")
        intro.setStyleSheet("color:#00aaff;font-size:11px;")
        intro.setWordWrap(True)
        l.addWidget(intro)

        # Load + Preview row
        fr = QHBoxLayout()
        load_btn = QPushButton("📂 ਪੁਰਾਣੀ ਰਿਕਾਰਡਿੰਗ ਲੋਡ ਕਰੋ")
        load_btn.setMinimumHeight(30)
        load_btn.setStyleSheet(
            "border-color:#00aaff;color:#00aaff;padding:6px 12px;border-radius:4px;")
        load_btn.clicked.connect(self._load)
        fr.addWidget(load_btn, 1)

        play_orig_btn = QPushButton("▶ ਅਸਲੀ ਸੁਣੋ")
        play_orig_btn.setMinimumHeight(30)
        play_orig_btn.setStyleSheet("border-color:#00aaff;color:#00aaff;padding:6px 10px;border-radius:4px;")
        play_orig_btn.clicked.connect(self._play_original)
        fr.addWidget(play_orig_btn)

        play_rest_btn = QPushButton("▶ ਸਾਫ਼ ਸੁਣੋ")
        play_rest_btn.setMinimumHeight(30)
        play_rest_btn.setStyleSheet("border-color:#00ff88;color:#00ff88;padding:6px 10px;border-radius:4px;")
        play_rest_btn.clicked.connect(self._play_restored)
        fr.addWidget(play_rest_btn)

        stop_btn = QPushButton("⏹")
        stop_btn.setMinimumHeight(30)
        stop_btn.setFixedWidth(34)
        stop_btn.clicked.connect(self._stop_audio)
        fr.addWidget(stop_btn)
        l.addLayout(fr)
        self.file_lbl = QLabel("ਕੋਈ ਫਾਈਲ ਨਹੀਂ")
        self.file_lbl.setStyleSheet("color:#555570;font-size:10px;")
        l.addWidget(self.file_lbl)

        # Strength
        sg = QGroupBox("ਬਹਾਲੀ ਦੀ ਤਾਕਤ (Restoration Strength)")
        sl2 = QVBoxLayout(sg)
        self.strength = QSlider(Qt.Horizontal)
        self.strength.setRange(10, 100); self.strength.setValue(50)
        self.strength_lbl = QLabel("0.5 — ਸੰਤੁਲਿਤ (ਸੁਝਾਇਆ)")
        self.strength_lbl.setStyleSheet("color:#ffcc00;font-size:10px;")
        self.strength.valueChanged.connect(self._update_strength_lbl)
        sl2.addWidget(self.strength)
        sl2.addWidget(self.strength_lbl)
        warn = QLabel("⚠️ ਜ਼ਿਆਦਾ ਤਾਕਤ = ਆਵਾਜ਼ ਨਕਲੀ ਹੋ ਸਕਦੀ। ਹੌਲੀ ਬਹਾਲੀ ਸਭ ਤੋਂ ਵਧੀਆ।")
        warn.setStyleSheet("color:#ff8800;font-size:9px;")
        warn.setWordWrap(True)
        sl2.addWidget(warn)
        l.addWidget(sg)

        # Options
        og = QGroupBox("ਵਿਕਲਪ")
        ol = QVBoxLayout(og)
        self.is_78rpm = QCheckBox("78rpm ਤਵਾ (ਕਲਿੱਕ/ਖੜਾਕ ਹਟਾਓ)")
        self.is_78rpm.setChecked(True)
        ol.addWidget(self.is_78rpm)

        hr = QHBoxLayout()
        hr.addWidget(QLabel("ਬਿਜਲੀ ਗੂੰਜ (Hum):"))
        self.hum_cb = QComboBox()
        self.hum_cb.addItems(["50 Hz (ਭਾਰਤ/ਯੂਰਪ)","60 Hz (ਅਮਰੀਕਾ)"])
        hr.addWidget(self.hum_cb); hr.addStretch()
        ol.addLayout(hr)
        l.addWidget(og)

        # Full restore button
        full_btn = QPushButton("✨ ਪੂਰੀ ਬਹਾਲੀ ਕਰੋ (Full Restore)")
        full_btn.setStyleSheet(
            "background:#ff3366;color:#fff;font-weight:bold;"
            "border-radius:5px;padding:8px;font-size:13px;")
        full_btn.clicked.connect(self._full_restore)
        l.addWidget(full_btn)

        # Individual steps
        ig = QGroupBox("ਜਾਂ ਇੱਕ-ਇੱਕ ਕਦਮ")
        il = QHBoxLayout(ig)
        for label, fn in [
            ("🔇 De-noise", "denoise"),
            ("⚡ De-click", "declick"),
            ("〰 De-hum",   "dehum"),
            ("🔉 De-hiss",  "dehiss"),
        ]:
            b = QPushButton(label)
            b.setMinimumHeight(28)
            b.setStyleSheet("font-size:11px;border-radius:4px;padding:4px 8px;")
            b.clicked.connect(lambda _, f=fn: self._single_step(f))
            il.addWidget(b)
        l.addWidget(ig)

        ig2 = QHBoxLayout()
        for label, fn in [
            ("📡 Bandwidth", "extend_bandwidth"),
            ("🌡 Warmth",    "add_warmth"),
            ("📊 Normalize", "normalize"),
            ("↩ Undo",      "undo"),
        ]:
            b = QPushButton(label)
            b.setMinimumHeight(28)
            b.setStyleSheet("font-size:11px;border-radius:4px;padding:4px 8px;")
            b.clicked.connect(lambda _, f=fn: self._single_step(f))
            ig2.addWidget(b)
        l.addLayout(ig2)

        # Progress
        self.prog = QProgressBar(); self.prog.setVisible(False)
        l.addWidget(self.prog)
        self.status = QLabel("ਰਿਕਾਰਡਿੰਗ ਲੋਡ ਕਰੋ → ਬਹਾਲੀ ਕਰੋ")
        self.status.setStyleSheet("color:#555570;font-size:10px;")
        self.status.setWordWrap(True)
        l.addWidget(self.status)

        # Report + Export
        self.report = QTextEdit(); self.report.setReadOnly(True)
        self.report.setFixedHeight(120)
        self.report.setStyleSheet(
            "background:#080810;font-size:10px;font-family:'Courier New';"
            "border:1px solid #1e1e2e;border-radius:4px;")
        l.addWidget(self.report)

        exp_row = QHBoxLayout()
        exp_btn = QPushButton("💾 ਬਹਾਲ ਰਿਕਾਰਡਿੰਗ Export ਕਰੋ")
        exp_btn.setStyleSheet(
            "background:#00ff88;color:#000;font-weight:bold;"
            "border-radius:4px;padding:5px;")
        exp_btn.clicked.connect(self._export)
        exp_row.addWidget(exp_btn)
        archive_btn = QPushButton("🎙 Archive ਵਿੱਚ ਸੰਭਾਲੋ")
        archive_btn.clicked.connect(self._add_to_archive)
        exp_row.addWidget(archive_btn)
        l.addLayout(exp_row)
        return w

    # ── TAB 2: ARCHIVE ────────────────────────────────────────
    def _tab_archive(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)

        l.addWidget(QLabel("🎙 ਅਮ੍ਰਿਤ ਵਿਰਾਸਤ ਅਜਾਇਬਘਰ"))

        # Add artist
        ag = QGroupBox("ਨਵਾਂ ਕਲਾਕਾਰ ਜੋੜੋ")
        al = QVBoxLayout(ag)
        self.artist_name = QLineEdit()
        self.artist_name.setPlaceholderText("ਬੜੇ ਗ਼ੁਲਾਮ ਅਲੀ ਖਾਂ ਸਾਹਿਬ")
        al.addWidget(self.artist_name)
        row = QHBoxLayout()
        self.artist_era = QLineEdit()
        self.artist_era.setPlaceholderText("1902-1968")
        self.artist_gharana = QLineEdit()
        self.artist_gharana.setPlaceholderText("ਪਟਿਆਲਾ ਘਰਾਣਾ")
        row.addWidget(self.artist_era); row.addWidget(self.artist_gharana)
        al.addLayout(row)
        self.artist_specialty = QLineEdit()
        self.artist_specialty.setPlaceholderText("ਖ਼ਿਆਲ, ਠੁਮਰੀ, ਟੱਪਾ")
        al.addWidget(self.artist_specialty)
        add_btn = QPushButton("➕ ਕਲਾਕਾਰ ਜੋੜੋ")
        add_btn.setStyleSheet(
            "background:#aa44ff;color:#fff;border-radius:4px;padding:5px;")
        add_btn.clicked.connect(self._add_artist)
        al.addWidget(add_btn)
        l.addWidget(ag)

        # Archive display
        self.archive_display = QTextEdit()
        self.archive_display.setReadOnly(True)
        self.archive_display.setStyleSheet(
            "background:#080810;font-size:11px;border:1px solid #1e1e2e;"
            "border-radius:4px;")
        l.addWidget(self.archive_display, 1)

        ref_btn = QPushButton("🔄 Refresh")
        ref_btn.clicked.connect(self._refresh_archive)
        l.addWidget(ref_btn)

        self._refresh_archive()
        return w

    # ── ACTIONS ───────────────────────────────────────────────
    def _update_strength_lbl(self, v):
        s = v/100
        if s <= 0.3:   txt = f"{s:.1f} — ਬਹੁਤ ਹੌਲੀ (ਸਭ ਤੋਂ ਸੁਰੱਖਿਅਤ)"
        elif s <= 0.6: txt = f"{s:.1f} — ਸੰਤੁਲਿਤ (ਸੁਝਾਇਆ)"
        else:          txt = f"{s:.1f} — ਭਾਰੀ (ਸਿਰਫ਼ ਬਹੁਤ ਖ਼ਰਾਬ ਲਈ)"
        self.strength_lbl.setText(txt)

    def _load(self):
        if not self._engine:
            self.status.setText("❌ amrit_restoration.py missing"); return
        path, _ = QFileDialog.getOpenFileName(
            self, "ਪੁਰਾਣੀ ਰਿਕਾਰਡਿੰਗ", "",
            "Audio (*.wav *.mp3 *.ogg *.flac *.m4a)")
        if not path: return
        try:
            self._engine.load(path)
            self._loaded_file = path
            self.file_lbl.setText(
                f"✅ {os.path.basename(path)} | {self._engine.duration:.1f}s")
            self.status.setText("ਹੁਣ ਬਹਾਲੀ ਕਰੋ")
        except Exception as e:
            self.status.setText(f"❌ {e}")

    def _full_restore(self):
        if not self._engine or self._engine.audio is None:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਰਿਕਾਰਡਿੰਗ ਲੋਡ ਕਰੋ"); return
        self.prog.setVisible(True); self.prog.setValue(0)
        hum = 50 if self.hum_cb.currentIndex()==0 else 60
        self._worker = RestoreWorker(
            self._engine, "full",
            strength=self.strength.value()/100,
            is_78rpm=self.is_78rpm.isChecked(),
            hum_freq=hum)
        self._worker.progress.connect(
            lambda p,s: (self.prog.setValue(p), self.status.setText(s)))
        self._worker.done.connect(self._on_restore_done)
        self._worker.start()

    def _on_restore_done(self, engine):
        self.prog.setVisible(False)
        if engine:
            self.status.setText("✅ ਬਹਾਲੀ ਮੁਕੰਮਲ!")
            try:
                self.report.setPlainText(engine.compare_report())
            except Exception:
                pass

    def _single_step(self, fn_name):
        if not self._engine or self._engine.audio is None:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਰਿਕਾਰਡਿੰਗ ਲੋਡ ਕਰੋ"); return
        try:
            s = self.strength.value()/100
            fn = getattr(self._engine, fn_name)
            # Pass strength to functions that accept it
            if fn_name in ("denoise","dehiss","extend_bandwidth"):
                fn(strength=s)
            elif fn_name == "declick":
                fn(sensitivity=0.4+s*0.3)
            elif fn_name == "dehum":
                hum = 50 if self.hum_cb.currentIndex()==0 else 60
                fn(freq=hum)
            elif fn_name == "add_warmth":
                fn(amount=0.15)
            else:
                fn()
            self.status.setText(f"✅ {fn_name} ਕੀਤਾ")
            try:
                self.report.setPlainText(self._engine.compare_report())
            except Exception:
                pass
        except Exception as e:
            self.status.setText(f"❌ {e}")

    def _play_original(self):
        if not self._loaded_file:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਰਿਕਾਰਡਿੰਗ ਲੋਡ ਕਰੋ"); return
        try:
            import sounddevice as sd, soundfile as sf
            y, sr = sf.read(self._loaded_file, dtype="float32")
            sd.stop(); sd.play(y, sr)
            self.status.setText("▶ ਅਸਲੀ ਰਿਕਾਰਡਿੰਗ ਚੱਲ ਰਹੀ ਹੈ...")
        except Exception as e:
            self.status.setText(f"⚠️ {e}")

    def _play_restored(self):
        if not self._engine or self._engine.audio is None:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਰਿਕਾਰਡਿੰਗ ਲੋਡ ਕਰੋ"); return
        try:
            import sounddevice as sd
            sd.stop()
            sd.play(self._engine.audio, getattr(self._engine, "sr", 44100))
            self.status.setText("▶ ਸਾਫ਼ ਕੀਤੀ ਰਿਕਾਰਡਿੰਗ ਚੱਲ ਰਹੀ ਹੈ...")
        except Exception as e:
            self.status.setText(f"⚠️ {e}")

    def _stop_audio(self):
        try:
            import sounddevice as sd
            sd.stop()
            self.status.setText("⏹ ਰੋਕਿਆ")
        except Exception:
            pass

    def _export(self):
        if not self._engine or self._engine.audio is None:
            self.status.setText("⚠️ ਕੁਝ ਨਹੀਂ ਬਹਾਲ ਕੀਤਾ"); return
        path, _ = QFileDialog.getSaveFileName(
            self, "ਬਹਾਲ ਰਿਕਾਰਡਿੰਗ",
            os.path.expanduser("~/restored.wav"),
            "WAV (*.wav)")
        if path:
            self._engine.export(path)
            self.status.setText(f"✅ Saved: {os.path.basename(path)}")
            self.restored_ready.emit(path)

    def _add_to_archive(self):
        if not self._archive or not self._loaded_file:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਰਿਕਾਰਡਿੰਗ ਲੋਡ ਕਰੋ"); return
        # Save restored first
        out = os.path.expanduser(
            f"~/archived_{int(__import__('time').time())}.wav")
        self._engine.export(out)
        self.status.setText(
            "ℹ️ Archive tab ਵਿੱਚ ਕਲਾਕਾਰ ਚੁਣੋ → ਫਿਰ ਇਹ ਰਿਕਾਰਡਿੰਗ ਜੁੜੇਗੀ")

    def _add_artist(self):
        if not self._archive: return
        name = self.artist_name.text().strip()
        if not name:
            self.status.setText("⚠️ ਕਲਾਕਾਰ ਦਾ ਨਾਮ ਲਿਖੋ"); return
        self._archive.add_artist(
            name,
            era=self.artist_era.text().strip(),
            gharana=self.artist_gharana.text().strip(),
            specialty=self.artist_specialty.text().strip())
        self.artist_name.clear(); self.artist_era.clear()
        self.artist_gharana.clear(); self.artist_specialty.clear()
        self._refresh_archive()

    def _refresh_archive(self):
        if self._archive:
            self.archive_display.setPlainText(
                self._archive.format_archive())
