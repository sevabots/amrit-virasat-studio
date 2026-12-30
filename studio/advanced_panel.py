"""
advanced_panel.py — Amrit Studio Advanced Features Panel
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
3 tabs:
  🎵 Text-to-Music  (ACE-Step)
  🎤 Voice Clone    (RVC)
  🔊 Spatial Audio  (our own free method — not Dolby Atmos)

2026-11-27 honest mode: without ACE-Step, Text→Music no longer makes the old sine-wave stand-in and calls it
"✅ Synthesized" — it says what is missing and points to 🎚 ਅਰੇਂਜ (the Studio's real song maker). Without RVC,
"Train" refuses (an MFCC fingerprint is not a voice model) and "Convert" says it only shifted the pitch.
Voice clone: only your own voice, or with the singer's clear permission.
"""

import os
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar,
                               QTextEdit, QComboBox, QFileDialog, QGroupBox, QTabWidget, QLineEdit, QSpinBox,
                               QSlider, QListWidget, QListWidgetItem, QCheckBox)
from PySide6.QtCore import Qt, QThread, Signal


# ── Worker ────────────────────────────────────────────────────
class AdvancedWorker(QThread):
    progress = Signal(int, str)
    done     = Signal(str)   # output path or message

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        # A QThread on macOS gets a 512 KB stack; scipy filtfilt → OpenBLAS dgesv overflowed it and the whole Studio
        # crashed on '🔊 Spatial Audio ਬਣਾਓ' ("Thread stack size exceeded", 2026-11-27). Same 16 MB as Python threads.
        self.setStackSize(16 * 1024 * 1024)
        self.fn = fn; self.args = args; self.kwargs = kwargs

    def run(self):
        try:
            result = self.fn(*self.args,
                             progress_cb=self.progress.emit,
                             **self.kwargs)
            self.done.emit(str(result) if result else "❌ no output")
        except Exception as e:
            self.done.emit(f"❌ {e}")


def _result_text(r) -> str:
    """'✅ path' only when there is a real file; errors stay errors (it used to print '✅ ❌ …')."""
    r = str(r or "")
    if r.startswith("❌"):
        return r
    return f"✅ {r}" if os.path.exists(r) else f"⚠️ {r}"


# ═══════════════════════════════════════════════════════════════
class AdvancedPanel(QWidget):
    """
    Add to main_v5.py:
      from advanced_panel import AdvancedPanel
      self.adv_panel = AdvancedPanel()
      tabs.addTab(self.adv_panel, "⚡ Advanced")
    """

    audio_ready = Signal(str)   # output file path

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ttm = None
        self._vc  = None
        self._sa  = None
        self._init_engines()
        self._build()

    def _init_engines(self):
        try:
            from amrit_advanced_features import (
                TextToMusic, VoiceCloneRVC, SpatialAudio)
            self._ttm = TextToMusic()
            self._vc  = VoiceCloneRVC()
            self._sa  = SpatialAudio()
        except ImportError as e:
            print(f"[AdvancedPanel] {e}")

    def _build(self):
        l = QVBoxLayout(self)
        l.setContentsMargins(0,0,0,0)
        tabs = QTabWidget()
        tabs.addTab(self._tab_ttm(),    "🎵 Text→Music")
        tabs.addTab(self._tab_voice(),  "🎤 Voice Clone")
        tabs.addTab(self._tab_spatial(),"🔊 Spatial Audio")
        l.addWidget(tabs)

    # ── TAB 1: TEXT-TO-MUSIC ──────────────────────────────────
    def _tab_ttm(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)

        # Status
        status_color = "#00ff88" if (self._ttm and
            self._ttm._acestep) else "#ff8800"
        status_txt = (f"✅ ACE-Step: {self._ttm._acestep}"
                      if self._ttm and self._ttm._acestep
                      else "⚠️ ACE-Step ਨਹੀਂ ਲੱਗਾ — Text→Music ਬੰਦ · not installed (see the guide below). "
                           "ਅਸਲ ਗੀਤ ਲਈ 🎚 ਅਰੇਂਜ ਵਰਤੋ · for a real song use 🎚 Arrange")
        sl = QLabel(status_txt)
        sl.setStyleSheet(f"color:{status_color};font-size:10px;")
        sl.setWordWrap(True)
        l.addWidget(sl)

        # Prompt
        pg = QGroupBox("TEXT PROMPT")
        pl = QVBoxLayout(pg)
        pl.addWidget(QLabel("ਸੰਗੀਤ ਦਾ ਵਰਣਨ (Describe the music):"))
        self.ttm_prompt = QTextEdit()
        self.ttm_prompt.setFixedHeight(60)
        self.ttm_prompt.setPlaceholderText(
            "bhangra beat, dhol, tabla, 130 BPM, punjabi folk, energetic\n"
            "sufi qawwali, harmonium, slow, devotional, 80 BPM")
        self.ttm_prompt.setPlainText(
            "bhangra beat, dhol, tabla, 130 BPM, punjabi folk, energetic")
        pl.addWidget(self.ttm_prompt)
        l.addWidget(pg)

        # Lyrics
        lg = QGroupBox("LYRICS (optional)")
        ll = QVBoxLayout(lg)
        self.ttm_lyrics = QTextEdit()
        self.ttm_lyrics.setFixedHeight(70)
        self.ttm_lyrics.setPlaceholderText(
            "[verse]\nਤੇਰੀਆਂ ਯਾਦਾਂ ਵਿੱਚ ਖੋਇਆ\n"
            "[chorus]\nਦਿਲ ਮੇਰਾ ਨੱਚੇ")
        ll.addWidget(self.ttm_lyrics)
        l.addWidget(lg)

        # Duration
        dr = QHBoxLayout()
        dr.addWidget(QLabel("Duration:"))
        self.ttm_dur = QSpinBox()
        self.ttm_dur.setRange(10,240); self.ttm_dur.setValue(60)
        self.ttm_dur.setSuffix(" sec")
        dr.addWidget(self.ttm_dur); dr.addStretch()
        l.addLayout(dr)

        # Generate button
        gen_btn = QPushButton("⚡ ਸੰਗੀਤ Generate ਕਰੋ")
        gen_btn.setStyleSheet(
            "background:#ff3366;color:#fff;font-weight:bold;"
            "border-radius:5px;padding:8px;font-size:13px;")
        gen_btn.clicked.connect(self._do_ttm)
        l.addWidget(gen_btn)

        # Progress + status
        self.ttm_prog = QProgressBar()
        self.ttm_prog.setVisible(False)
        l.addWidget(self.ttm_prog)
        self.ttm_status = QLabel("Prompt ਲਿਖੋ → Generate ਦਬਾਓ")
        self.ttm_status.setStyleSheet("color:#555570;font-size:10px;")
        self.ttm_status.setWordWrap(True)
        l.addWidget(self.ttm_status)

        # Install guide
        ig = QPushButton("📖 ACE-Step Install Guide")
        ig.setStyleSheet("color:#555570;font-size:10px;border:none;")
        ig.clicked.connect(lambda: self.ttm_status.setText(
            self._ttm.install_guide() if self._ttm else
            "amrit_advanced_features.py not found"))
        l.addWidget(ig)
        l.addStretch()
        return w

    # ── TAB 2: VOICE CLONE ────────────────────────────────────
    def _tab_voice(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)

        status_color = "#00ff88" if (self._vc and
            self._vc._rvc) else "#ff8800"
        status_txt = (f"✅ RVC: {self._vc._rvc}"
                      if self._vc and self._vc._rvc
                      else "⚠️ RVC ਨਹੀਂ ਲੱਗਾ — Train ਬੰਦ; Convert ਸਿਰਫ਼ ਸੁਰ (pitch) ਬਦਲਦਾ ਹੈ, ਆਵਾਜ਼ ਨਹੀਂ · "
                           "RVC not installed: no training; Convert only shifts pitch")
        sl = QLabel(status_txt)
        sl.setStyleSheet(f"color:{status_color};font-size:10px;")
        sl.setWordWrap(True)
        l.addWidget(sl)
        consent = QLabel("🙏 ਸਿਰਫ਼ ਆਪਣੀ ਆਵਾਜ਼, ਜਾਂ ਗਾਇਕ ਦੀ ਸਾਫ਼ ਇਜਾਜ਼ਤ ਨਾਲ · only your own voice, or with clear permission")
        consent.setStyleSheet("color:#F4A848;font-size:10px;")
        consent.setWordWrap(True)
        l.addWidget(consent)

        # Train section
        tg = QGroupBox("🎓 VOICE TRAIN ਕਰੋ")
        tl = QVBoxLayout(tg)

        nr = QHBoxLayout()
        nr.addWidget(QLabel("ਨਾਮ:"))
        self.vc_name = QLineEdit()
        self.vc_name.setPlaceholderText("my_voice")
        nr.addWidget(self.vc_name)
        tl.addLayout(nr)

        self.vc_files_lbl = QLabel("ਕੋਈ ਫਾਈਲ ਨਹੀਂ ਚੁਣੀ")
        self.vc_files_lbl.setStyleSheet("color:#555570;font-size:10px;")
        self.vc_files_lbl.setWordWrap(True)
        tl.addWidget(self.vc_files_lbl)
        self._vc_audio_files = []

        sel_btn = QPushButton("📂 Audio ਫਾਈਲਾਂ ਚੁਣੋ (5-10 min)")
        sel_btn.clicked.connect(self._vc_select_files)
        tl.addWidget(sel_btn)

        er = QHBoxLayout()
        er.addWidget(QLabel("Epochs:"))
        self.vc_epochs = QSpinBox()
        self.vc_epochs.setRange(50, 500); self.vc_epochs.setValue(100)
        er.addWidget(self.vc_epochs); er.addStretch()
        tl.addLayout(er)

        train_btn = QPushButton("🚀 Train ਕਰੋ")
        train_btn.setStyleSheet(
            "background:#aa44ff;color:#fff;font-weight:bold;"
            "border-radius:4px;padding:6px;")
        train_btn.clicked.connect(self._do_vc_train)
        tl.addWidget(train_btn)
        l.addWidget(tg)

        # Convert section
        cg = QGroupBox("🔄 VOICE CONVERT ਕਰੋ")
        cl = QVBoxLayout(cg)

        self.vc_model_cb = QComboBox()
        self.vc_model_cb.addItem("— Voice Model ਚੁਣੋ —")
        self._refresh_vc_models()
        cl.addWidget(self.vc_model_cb)

        inp_row = QHBoxLayout()
        self.vc_input_lbl = QLabel("Input: ਕੋਈ ਨਹੀਂ")
        self.vc_input_lbl.setStyleSheet("color:#555570;font-size:10px;")
        inp_row.addWidget(self.vc_input_lbl, 1)
        inp_sel = QPushButton("📂")
        inp_sel.setFixedWidth(32)
        inp_sel.clicked.connect(self._vc_select_input)
        inp_row.addWidget(inp_sel)
        cl.addLayout(inp_row)
        self._vc_input_file = None

        pr = QHBoxLayout()
        pr.addWidget(QLabel("Pitch:"))
        self.vc_pitch = QSlider(Qt.Horizontal)
        self.vc_pitch.setRange(-12,12); self.vc_pitch.setValue(0)
        self.vc_pitch_lbl = QLabel("0")
        self.vc_pitch_lbl.setFixedWidth(26)
        self.vc_pitch.valueChanged.connect(
            lambda v: self.vc_pitch_lbl.setText(f"{v:+d}"))
        pr.addWidget(self.vc_pitch); pr.addWidget(self.vc_pitch_lbl)
        cl.addLayout(pr)

        conv_btn = QPushButton("🎤 Convert ਕਰੋ")
        conv_btn.setStyleSheet(
            "background:#ff3366;color:#fff;font-weight:bold;"
            "border-radius:4px;padding:6px;")
        conv_btn.clicked.connect(self._do_vc_convert)
        cl.addWidget(conv_btn)
        l.addWidget(cg)

        # Progress
        self.vc_prog = QProgressBar(); self.vc_prog.setVisible(False)
        l.addWidget(self.vc_prog)
        self.vc_status = QLabel("Voice model train ਕਰੋ ਜਾਂ convert ਕਰੋ")
        self.vc_status.setStyleSheet("color:#555570;font-size:10px;")
        self.vc_status.setWordWrap(True)
        l.addWidget(self.vc_status)
        l.addStretch()
        return w

    # ── TAB 3: SPATIAL AUDIO ──────────────────────────────────
    def _tab_spatial(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)

        info = QLabel(
            "🔊 Spatial audio — ਮੁਫ਼ਤ, ਆਪਣਾ ਤਰੀਕਾ (Dolby Atmos ਨਹੀਂ)\n"
            "Stereo → 3D Binaural (headphones) ਜਾਂ 5.1 Surround")
        info.setStyleSheet("color:#00aaff;font-size:11px;")
        info.setWordWrap(True)
        l.addWidget(info)

        # Input file
        fg = QGroupBox("INPUT AUDIO")
        fl = QVBoxLayout(fg)
        inp_row = QHBoxLayout()
        self.sa_input_lbl = QLabel("ਕੋਈ ਫਾਈਲ ਨਹੀਂ")
        self.sa_input_lbl.setStyleSheet("color:#555570;font-size:10px;")
        inp_row.addWidget(self.sa_input_lbl, 1)
        sa_sel = QPushButton("📂 ਚੁਣੋ")
        sa_sel.clicked.connect(self._sa_select_file)
        inp_row.addWidget(sa_sel)
        fl.addLayout(inp_row)
        self._sa_input_file = None
        l.addWidget(fg)

        # Stem positions display
        pg = QGroupBox("INSTRUMENT POSITIONS (3D Space)")
        pl = QVBoxLayout(pg)
        pos_info = QLabel(
            "🎤 Vocals → ਸਾਹਮਣੇ ਕੇਂਦਰ (0°)\n"
            "🥁 Dhol   → ਖੱਬੇ (270°)\n"
            "🎵 Tabla  → ਸੱਜੇ (90°)\n"
            "🎸 Bass   → ਹੇਠਾਂ (LFE)\n"
            "🎶 Melody → ਉੱਪਰ (30° elevation)\n"
            "🎸 Sitar  → ਖੱਬੇ-ਉੱਪਰ (330°, +20°)\n"
            "🎺 Tanpura→ ਪਿੱਛੇ (180°, drone)"
        )
        pos_info.setStyleSheet("color:#aaaacc;font-size:10px;")
        pl.addWidget(pos_info)
        l.addWidget(pg)

        # Format
        fr = QHBoxLayout()
        fr.addWidget(QLabel("Format:"))
        self.sa_fmt = QComboBox()
        self.sa_fmt.addItems([
            "Binaural Stereo (headphones)",
            "5.1 Surround (speakers)"
        ])
        fr.addWidget(self.sa_fmt); fr.addStretch()
        l.addLayout(fr)

        # Process button
        proc_btn = QPushButton("🔊 Spatial Audio ਬਣਾਓ")
        proc_btn.setStyleSheet(
            "background:#00aaff;color:#000;font-weight:bold;"
            "border-radius:5px;padding:8px;font-size:13px;")
        proc_btn.clicked.connect(self._do_spatial)
        l.addWidget(proc_btn)

        # From Clone Session
        clone_btn = QPushButton("🧬 Clone Stems ਤੋਂ Spatial ਬਣਾਓ")
        clone_btn.setStyleSheet(
            "border-color:#aa44ff;color:#aa44ff;border-radius:4px;padding:6px;")
        clone_btn.clicked.connect(self._spatial_from_clone)
        l.addWidget(clone_btn)

        self.sa_prog = QProgressBar(); self.sa_prog.setVisible(False)
        l.addWidget(self.sa_prog)
        self.sa_status = QLabel(
            "Audio ਫਾਈਲ ਲੋਡ ਕਰੋ → Spatial ਬਣਾਓ")
        self.sa_status.setStyleSheet("color:#555570;font-size:10px;")
        self.sa_status.setWordWrap(True)
        l.addWidget(self.sa_status)
        l.addStretch()
        return w

    # ── ACTIONS ───────────────────────────────────────────────
    def _do_ttm(self):
        if not self._ttm:
            self.ttm_status.setText(
                "❌ amrit_advanced_features.py missing"); return
        prompt = self.ttm_prompt.toPlainText().strip()
        lyrics = self.ttm_lyrics.toPlainText().strip()
        dur    = self.ttm_dur.value()
        if not prompt:
            self.ttm_status.setText("⚠️ Prompt ਲਿਖੋ!"); return
        if not self._ttm._acestep:
            self.ttm_status.setText(
                "⚠️ ACE-Step ਨਹੀਂ ਲੱਗਾ, ਇਸ ਲਈ ਕੁਝ ਨਹੀਂ ਬਣਾਇਆ (ਨਕਲੀ ਸੰਗੀਤ ਨਹੀਂ) · ACE-Step is not installed, so nothing "
                "was made. 🎚 ਅਰੇਂਜ ਵਿੱਚ ਰਾਗ/ਤਾਲ ਨਾਲ ਅਸਲ ਗੀਤ ਬਣਾਓ, ਜਾਂ 📖 Install Guide ਵੇਖੋ.")
            return

        self.ttm_prog.setVisible(True); self.ttm_prog.setValue(0)
        self.ttm_status.setText("⏳ Generating...")

        w = AdvancedWorker(self._ttm.generate,
                           prompt=prompt, lyrics=lyrics, duration=dur)
        w.progress.connect(lambda p,s: (
            self.ttm_prog.setValue(p),
            self.ttm_status.setText(s)))
        w.done.connect(lambda r: (
            self.ttm_prog.setVisible(False),
            self.ttm_status.setText(_result_text(r)),
            self.audio_ready.emit(r) if r and os.path.exists(r) else None))
        w.start(); self._worker = w

    def _vc_select_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Audio ਫਾਈਲਾਂ", "",
            "Audio (*.wav *.mp3 *.ogg *.flac)")
        if files:
            self._vc_audio_files = files
            names = [os.path.basename(f) for f in files]
            self.vc_files_lbl.setText(
                f"{len(files)} files: {', '.join(names[:3])}"
                + ("..." if len(names)>3 else ""))

    def _do_vc_train(self):
        if not self._vc: return
        name = self.vc_name.text().strip()
        if not name:
            self.vc_status.setText("⚠️ ਨਾਮ ਲਿਖੋ!"); return
        if not self._vc_audio_files:
            self.vc_status.setText("⚠️ Audio ਫਾਈਲਾਂ ਚੁਣੋ!"); return
        if not self._vc._rvc:
            self.vc_status.setText("⚠️ RVC ਨਹੀਂ ਲੱਗਾ — voice model train ਨਹੀਂ ਹੋ ਸਕਦਾ · RVC is not installed, "
                                   "so no voice model can be trained")
            return

        self.vc_prog.setVisible(True)
        w = AdvancedWorker(self._vc.train_voice, name,
                           self._vc_audio_files,
                           epochs=self.vc_epochs.value())
        w.progress.connect(lambda p,s: (
            self.vc_prog.setValue(p), self.vc_status.setText(s)))
        w.done.connect(lambda r: (
            self.vc_prog.setVisible(False),
            self.vc_status.setText(_result_text(r)),
            self._refresh_vc_models()))
        w.start(); self._worker2 = w

    def _vc_select_input(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Input Audio", "",
            "Audio (*.wav *.mp3 *.ogg)")
        if f:
            self._vc_input_file = f
            self.vc_input_lbl.setText(os.path.basename(f))

    def _do_vc_convert(self):
        if not self._vc or not self._vc_input_file:
            self.vc_status.setText("⚠️ Input ਫਾਈਲ ਚੁਣੋ!"); return
        model = self.vc_model_cb.currentText()
        if model.startswith("—"):
            self.vc_status.setText("⚠️ Voice model ਚੁਣੋ!"); return

        if not self._vc._rvc:
            self.vc_status.setText("ℹ️ RVC ਨਹੀਂ: ਸਿਰਫ਼ ਸੁਰ ਬਦਲ ਰਿਹਾ ਹਾਂ, ਆਵਾਜ਼ ਨਹੀਂ · no RVC: pitch shift only, not a voice clone")
        self.vc_prog.setVisible(True)
        w = AdvancedWorker(self._vc.convert,
                           self._vc_input_file, model,
                           pitch_shift=self.vc_pitch.value())
        w.progress.connect(lambda p,s: (
            self.vc_prog.setValue(p), self.vc_status.setText(s)))
        w.done.connect(lambda r: (
            self.vc_prog.setVisible(False),
            self.vc_status.setText(_result_text(r) + ("" if self._vc._rvc else "  (pitch shift only · ਸਿਰਫ਼ ਸੁਰ)")),
            self.audio_ready.emit(r) if r and os.path.exists(r) else None))
        w.start(); self._worker3 = w

    def _refresh_vc_models(self):
        self.vc_model_cb.clear()
        self.vc_model_cb.addItem("— Voice Model ਚੁਣੋ —")
        if self._vc:
            for m in self._vc.list_models():
                status = m.get("status","?")
                self.vc_model_cb.addItem(
                    f"{m['name']} [{status}]", m["name"])

    def _sa_select_file(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Audio ਫਾਈਲ", "",
            "Audio (*.wav *.mp3 *.ogg *.flac)")
        if f:
            self._sa_input_file = f
            self.sa_input_lbl.setText(os.path.basename(f))

    def _do_spatial(self):
        if not self._sa:
            self.sa_status.setText("❌ missing"); return
        if not self._sa_input_file:
            self.sa_status.setText("⚠️ ਫਾਈਲ ਚੁਣੋ!"); return

        fmt = "binaural" if self.sa_fmt.currentIndex()==0 else "5.1"
        self.sa_prog.setVisible(True)
        w = AdvancedWorker(self._sa.process_file,
                           self._sa_input_file, format=fmt)
        w.progress.connect(lambda p,s: (
            self.sa_prog.setValue(p), self.sa_status.setText(s)))
        w.done.connect(lambda r: (
            self.sa_prog.setVisible(False),
            self.sa_status.setText(_result_text(r)),
            self.audio_ready.emit(r) if r and os.path.exists(r) else None))
        w.start(); self._worker4 = w

    def _spatial_from_clone(self):
        self.sa_status.setText(
            "ℹ️ Clone v2 tab ਵਿੱਚ ਜਾਓ → stems separate ਕਰੋ\n"
            "ਫਿਰ session.export_mix() ਨਾਲ file ਲਓ → ਇੱਥੇ ਲੋਡ ਕਰੋ")
