"""
clone_panel_v2.py — Amrit Studio Clone Panel v2
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PySide6 widget — drop into main_v5.py

Features:
• Demucs / Spleeter / HPSS engine select
• Per-stem: volume, pitch, speed, reverb, solo, mute, save
• Voice analysis + fingerprint
• Database browser (saved stems + voices)
• Export mix / single stem
"""

import os, threading
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar,
                               QTextEdit, QComboBox, QFileDialog, QGroupBox, QSlider, QCheckBox, QTabWidget,
                               QScrollArea, QFrame, QLineEdit, QSplitter)
from PySide6.QtCore import Qt, QThread, Signal, QTimer


# ═══════════════════════════════════════════════════════════════
# WORKER THREAD
# ═══════════════════════════════════════════════════════════════

class CloneWorker(QThread):
    progress = Signal(int)
    status   = Signal(str)
    done     = Signal(object)   # CloneSession or None

    def __init__(self, mode, filepath=None, duration=16,
                 engine="auto", sa_note="C"):
        super().__init__()
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
        self.mode     = mode
        self.filepath = filepath
        self.duration = duration
        self.engine   = engine
        self.sa_note  = sa_note

    def run(self):
        try:
            from amrit_clone_engine_v2 import CloneSession
            sess = CloneSession(self.filepath, sa_note=self.sa_note)

            if self.mode == "mic":
                self.status.emit("🎤 Mic ਤੋਂ ਰਿਕਾਰਡ ਕਰ ਰਿਹਾ ਹਾਂ...")
                result = sess.from_mic(self.duration, self.progress.emit)
            else:
                self.status.emit("🔬 Separating stems...")
                result = sess.separate(self.engine, self.progress.emit)

            if "error" in result:
                self.status.emit(f"❌ {result['error']}")
                self.done.emit(None)
                return

            self.status.emit("🔍 Analyzing voice...")
            self.progress.emit(92)
            sess.analyze_voice()
            self.progress.emit(100)
            self.done.emit(sess)

        except Exception as e:
            self.status.emit(f"❌ {e}")
            self.done.emit(None)


# ═══════════════════════════════════════════════════════════════
# STEM ROW WIDGET
# ═══════════════════════════════════════════════════════════════

class StemRowWidget(QWidget):
    """One row per stem — volume, pitch, speed, reverb, mute, solo, save."""

    def __init__(self, stem, parent=None):
        super().__init__(parent)
        self.stem = stem
        self._build()

    def _build(self):
        l = QHBoxLayout(self)
        l.setContentsMargins(4, 2, 4, 2)
        l.setSpacing(5)

        col_map = {
            "vocals":        "#ff3366",
            "drums":         "#ff8800",
            "bass":          "#00aaff",
            "other":         "#aa44ff",
            "harmonic":      "#00ff88",
            "percussive":    "#ffcc00",
            "vocals/melody": "#ff3366",
            "drums/kick":    "#ff8800",
            "drums/snare":   "#ff8800",
            "full":          "#555570",
        }
        col = col_map.get(self.stem.name, "#aaaaff")

        nm = QLabel(self.stem.name.upper()[:12])
        nm.setFixedWidth(90)
        nm.setStyleSheet(f"color:{col};font-weight:bold;font-size:10px;")
        l.addWidget(nm)

        # Play / Stop preview button
        self.play_btn = QPushButton("▶")
        self.play_btn.setFixedSize(26, 22)
        self.play_btn.setToolTip(f"ਸੁਣੋ: {self.stem.name}")
        self.play_btn.setStyleSheet(f"background:#1e1e2e;border:1px solid {col};color:{col};border-radius:3px;font-size:10px;")
        self.play_btn.clicked.connect(self._toggle_play)
        l.addWidget(self.play_btn)

        dur = len(self.stem.audio) / self.stem.sr
        dl = QLabel(f"{dur:.1f}s")
        dl.setFixedWidth(36)
        dl.setStyleSheet("color:#555570;font-size:9px;")
        l.addWidget(dl)

        # Volume
        l.addWidget(self._lbl("Vol"))
        self.vol_sl = self._slider(0, 200, 100)
        self.vol_sl.valueChanged.connect(lambda v: self.stem.set_volume(v / 100))
        l.addWidget(self.vol_sl)

        # Pitch
        l.addWidget(self._lbl("Pitch"))
        self.pit_sl = self._slider(-12, 12, 0, w=70)
        self.pit_sl.valueChanged.connect(self.stem.set_pitch)
        l.addWidget(self.pit_sl)
        self.pit_lbl = QLabel("0")
        self.pit_lbl.setFixedWidth(20)
        self.pit_lbl.setStyleSheet("color:#aa44ff;font-size:9px;")
        self.pit_sl.valueChanged.connect(lambda v: self.pit_lbl.setText(f"{v:+d}"))
        l.addWidget(self.pit_lbl)

        # Speed
        l.addWidget(self._lbl("Speed"))
        self.spd_sl = self._slider(25, 300, 100, w=60)
        self.spd_sl.valueChanged.connect(lambda v: self.stem.set_speed(v / 100))
        self.spd_lbl = QLabel("1x")
        self.spd_lbl.setFixedWidth(26)
        self.spd_lbl.setStyleSheet("color:#ffcc00;font-size:9px;")
        self.spd_sl.valueChanged.connect(lambda v: self.spd_lbl.setText(f"{v/100:.1f}x"))
        l.addWidget(self.spd_sl)
        l.addWidget(self.spd_lbl)

        # Reverb
        l.addWidget(self._lbl("Rvb"))
        self.rvb_sl = self._slider(0, 100, 0, w=55)
        self.rvb_sl.valueChanged.connect(lambda v: self.stem.set_reverb(v / 100))
        l.addWidget(self.rvb_sl)

        # Mute
        self.mute_btn = QPushButton("M")
        self.mute_btn.setFixedSize(22, 22)
        self.mute_btn.setCheckable(True)
        self.mute_btn.setStyleSheet("font-size:9px;border-radius:3px;")
        self.mute_btn.toggled.connect(self._on_mute)
        l.addWidget(self.mute_btn)

        # Solo
        self.solo_btn = QPushButton("S")
        self.solo_btn.setFixedSize(22, 22)
        self.solo_btn.setCheckable(True)
        self.solo_btn.setStyleSheet("font-size:9px;border-radius:3px;")
        self.solo_btn.toggled.connect(self._on_solo)
        l.addWidget(self.solo_btn)

        # Save
        sv = QPushButton("💾")
        sv.setFixedSize(26, 22)
        sv.setStyleSheet("font-size:11px;border-radius:3px;")
        sv.clicked.connect(self._save)
        l.addWidget(sv)

        # Reset
        rst = QPushButton("↺")
        rst.setFixedSize(22, 22)
        rst.setStyleSheet("font-size:11px;border-radius:3px;")
        rst.clicked.connect(self._reset)
        l.addWidget(rst)

    def _lbl(self, t):
        lb = QLabel(t)
        lb.setStyleSheet("color:#555570;font-size:9px;")
        return lb

    def _slider(self, lo, hi, val, w=80):
        sl = QSlider(Qt.Horizontal)
        sl.setRange(lo, hi)
        sl.setValue(val)
        sl.setFixedWidth(w)
        return sl

    def _on_mute(self, checked):
        self.stem.muted = checked
        self.mute_btn.setStyleSheet(
            "background:#ff3366;color:#fff;font-size:9px;border-radius:3px;"
            if checked else "font-size:9px;border-radius:3px;")

    def _on_solo(self, checked):
        self.stem.solo = checked
        self.solo_btn.setStyleSheet(
            "background:#ffcc00;color:#000;font-size:9px;border-radius:3px;"
            if checked else "font-size:9px;border-radius:3px;")

    def _toggle_play(self):
        try:
            import sounddevice as sd
            if getattr(self, "_is_playing", False):
                sd.stop()
                self._is_playing = False
                self.play_btn.setText("▶")
                return
            arr = self.stem.get_processed() if hasattr(self.stem, "get_processed") else self.stem.audio
            if arr is not None and len(arr) > 0:
                sd.stop()
                sd.play(arr, self.stem.sr)
                self._is_playing = True
                self.play_btn.setText("⏹")
        except Exception as e:
            print(f"[StemRow] play error: {e}")

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(
            self, f"Save {self.stem.name}",
            os.path.expanduser(f"~/{self.stem.name}.wav"),
            "WAV (*.wav)")
        if path:
            self.stem.save(path)

    def _reset(self):
        self.stem.reset()
        self.vol_sl.setValue(100)
        self.pit_sl.setValue(0)
        self.spd_sl.setValue(100)
        self.rvb_sl.setValue(0)
        self.mute_btn.setChecked(False)
        self.solo_btn.setChecked(False)


# ═══════════════════════════════════════════════════════════════
# MAIN CLONE PANEL v2
# ═══════════════════════════════════════════════════════════════

class ClonePanelV2(QWidget):
    """
    Full clone panel with tabs:
      1. Clone    — separate + per-stem controls
      2. Voice    — voice analysis + pitch/speed
      3. Database — saved stems + voices
    """
    clone_ready = Signal(dict)   # → studio patterns

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session = None
        self.worker  = None
        self._build()

    def _build(self):
        l = QVBoxLayout(self)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(0)

        tabs = QTabWidget()
        tabs.addTab(self._tab_clone(),    "🧬 Clone")
        tabs.addTab(self._tab_voice(),    "🎤 Voice")
        tabs.addTab(self._tab_database(), "💾 Database")
        l.addWidget(tabs)

    # ── TAB 1: CLONE ─────────────────────────────────────────────
    def _tab_clone(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(6, 6, 6, 6)
        l.setSpacing(5)

        # Controls row
        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Engine:"))
        self.engine_cb = QComboBox()
        self.engine_cb.addItems(["auto", "demucs", "spleeter", "hpss"])
        ctrl.addWidget(self.engine_cb)
        ctrl.addWidget(QLabel("Sa:"))
        self.sa_cb = QComboBox()
        self.sa_cb.addItems(["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"])
        ctrl.addWidget(self.sa_cb)
        ctrl.addWidget(QLabel("Dur:"))
        self.dur_cb = QComboBox()
        self.dur_cb.addItems(["8s", "16s", "30s", "60s"])
        self.dur_cb.setCurrentIndex(1)
        ctrl.addWidget(self.dur_cb)
        l.addLayout(ctrl)

        # Buttons
        br = QHBoxLayout()
        self.mic_btn = QPushButton("🎤 Mic Clone")
        self.mic_btn.setStyleSheet(
            "border-color:#aa44ff;color:#aa44ff;padding:6px;border-radius:5px;")
        self.mic_btn.clicked.connect(self._do_mic)
        br.addWidget(self.mic_btn)

        self.file_btn = QPushButton("📂 File Clone")
        self.file_btn.setStyleSheet(
            "border-color:#00aaff;color:#00aaff;padding:6px;border-radius:5px;")
        self.file_btn.clicked.connect(self._do_file)
        br.addWidget(self.file_btn)

        self.export_btn = QPushButton("⬇ Export Mix")
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._export_mix)
        br.addWidget(self.export_btn)
        l.addLayout(br)

        # Progress + status
        self.prog = QProgressBar()
        self.prog.setVisible(False)
        l.addWidget(self.prog)
        self.status_lbl = QLabel("File ਜਾਂ Mic ਤੋਂ clone ਕਰੋ")
        self.status_lbl.setStyleSheet("color:#555570;font-size:10px;")
        l.addWidget(self.status_lbl)

        # Stems area
        sg = QGroupBox("STEMS — ਹਰ layer ਵੱਖਰੀ ਕੰਟਰੋਲ")
        sl2 = QVBoxLayout(sg)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border:none;")
        self.stems_widget = QWidget()
        self.stems_vbox   = QVBoxLayout(self.stems_widget)
        self.stems_vbox.setSpacing(0)
        self.stems_vbox.addStretch()
        scroll.setWidget(self.stems_widget)
        sl2.addWidget(scroll)

        # Single stem export
        ex_row = QHBoxLayout()
        ex_row.addWidget(QLabel("Export stem:"))
        self.stem_export_cb = QComboBox()
        self.stem_export_cb.addItem("— ਚੁਣੋ —")
        ex_row.addWidget(self.stem_export_cb)
        ex_s = QPushButton("💾 Save Stem")
        ex_s.clicked.connect(self._export_single_stem)
        ex_row.addWidget(ex_s)
        sl2.addLayout(ex_row)

        # Send to studio
        studio_btn = QPushButton("🎹 Studio ਨੂੰ ਭੇਜੋ (patterns + BPM)")
        studio_btn.setStyleSheet(
            "background:#ff3366;color:#fff;padding:5px;"
            "border-radius:5px;font-weight:bold;")
        studio_btn.clicked.connect(self._send_to_studio)
        sl2.addWidget(studio_btn)

        l.addWidget(sg, 1)
        return w

    # ── TAB 2: VOICE ─────────────────────────────────────────────
    def _tab_voice(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(6, 6, 6, 6)
        l.setSpacing(5)

        l.addWidget(QLabel("🎤 ਆਵਾਜ਼ analyze ਅਤੇ clone ਕਰੋ"))

        self.voice_box = QTextEdit()
        self.voice_box.setReadOnly(True)
        self.voice_box.setStyleSheet(
            "background:#080810;font-size:10px;font-family:'Courier New';")
        self.voice_box.setPlaceholderText(
            "Clone ਕਰਨ ਤੋਂ ਬਾਅਦ ਇੱਥੇ ਦਿਖੇਗਾ:\n\n"
            "• ਆਵਾਜ਼ ਦੀ ਕਿਸਮ (Bass/Tenor/Soprano)\n"
            "• Fundamental frequency (F0)\n"
            "• Voice fingerprint\n"
            "• Pitch range\n"
            "• Vibrato level")
        l.addWidget(self.voice_box, 1)

        # Voice FX controls
        vg = QGroupBox("VOICE CONTROLS")
        vl = QVBoxLayout(vg)

        p_row = QHBoxLayout()
        p_row.addWidget(QLabel("Pitch shift:"))
        self.voice_pitch = QSlider(Qt.Horizontal)
        self.voice_pitch.setRange(-12, 12)
        self.voice_pitch.setValue(0)
        self.v_pitch_lbl = QLabel("0")
        self.v_pitch_lbl.setFixedWidth(26)
        self.voice_pitch.valueChanged.connect(
            lambda v: self.v_pitch_lbl.setText(f"{v:+d}"))
        p_row.addWidget(self.voice_pitch)
        p_row.addWidget(self.v_pitch_lbl)
        vl.addLayout(p_row)

        s_row = QHBoxLayout()
        s_row.addWidget(QLabel("Speed:"))
        self.voice_speed = QSlider(Qt.Horizontal)
        self.voice_speed.setRange(50, 200)
        self.voice_speed.setValue(100)
        self.v_speed_lbl = QLabel("1.0x")
        self.v_speed_lbl.setFixedWidth(32)
        self.voice_speed.valueChanged.connect(
            lambda v: self.v_speed_lbl.setText(f"{v/100:.1f}x"))
        s_row.addWidget(self.voice_speed)
        s_row.addWidget(self.v_speed_lbl)
        vl.addLayout(s_row)

        vb_row = QHBoxLayout()
        apv = QPushButton("▶ Apply to Vocals")
        apv.clicked.connect(self._apply_voice_fx)
        sav = QPushButton("💾 Save Voice")
        sav.clicked.connect(self._save_voice)
        vb_row.addWidget(apv)
        vb_row.addWidget(sav)
        vl.addLayout(vb_row)
        l.addWidget(vg)
        return w

    # ── TAB 3: DATABASE ───────────────────────────────────────────
    def _tab_database(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(6, 6, 6, 6)
        l.setSpacing(5)

        sr = QHBoxLayout()
        self.db_search = QLineEdit()
        self.db_search.setPlaceholderText("Search stems, voices...")
        sr.addWidget(self.db_search)
        sb = QPushButton("🔍")
        sb.clicked.connect(self._db_search_fn)
        sr.addWidget(sb)
        l.addLayout(sr)

        self.db_list = QTextEdit()
        self.db_list.setReadOnly(True)
        self.db_list.setStyleSheet(
            "background:#080810;font-size:10px;font-family:'Courier New';")
        l.addWidget(self.db_list, 1)

        db_row = QHBoxLayout()
        ref_btn = QPushButton("🔄 Refresh")
        ref_btn.clicked.connect(self._db_refresh)
        save_all = QPushButton("💾 Save All to DB")
        save_all.clicked.connect(self._save_all_db)
        db_row.addWidget(ref_btn)
        db_row.addWidget(save_all)
        l.addLayout(db_row)

        self._db_refresh()
        return w

    # ── ACTIONS ───────────────────────────────────────────────────
    def _get_duration(self):
        return {"8s": 8, "16s": 16, "30s": 30, "60s": 60}.get(
            self.dur_cb.currentText(), 16)

    def _do_mic(self):
        self._start_worker("mic")

    def _do_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Audio ਫਾਈਲ", "",
            "Audio (*.wav *.mp3 *.ogg *.flac *.m4a)")
        if path:
            self._start_worker("file", path)

    def _start_worker(self, mode, filepath=None):
        self.mic_btn.setEnabled(False)
        self.file_btn.setEnabled(False)
        self.export_btn.setEnabled(False)
        self.prog.setVisible(True)
        self.prog.setValue(0)

        self.worker = CloneWorker(
            mode=mode, filepath=filepath,
            duration=self._get_duration(),
            engine=self.engine_cb.currentText(),
            sa_note=self.sa_cb.currentText(),
        )
        self.worker.progress.connect(self.prog.setValue)
        self.worker.status.connect(self.status_lbl.setText)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _on_done(self, session):
        self.mic_btn.setEnabled(True)
        self.file_btn.setEnabled(True)
        self.prog.setVisible(False)

        if session is None:
            return

        self.session = session
        self.export_btn.setEnabled(True)

        # Clear old stem rows (keep last stretch item)
        while self.stems_vbox.count() > 1:
            item = self.stems_vbox.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self.stem_export_cb.clear()
        self.stem_export_cb.addItem("— ਚੁਣੋ —")

        for name, stem in session.stems.items():
            row = StemRowWidget(stem)
            sep_line = QFrame()
            sep_line.setFrameShape(QFrame.HLine)
            sep_line.setStyleSheet("color:#1e1e2e;")
            self.stems_vbox.insertWidget(self.stems_vbox.count() - 1, row)
            self.stems_vbox.insertWidget(self.stems_vbox.count() - 1, sep_line)
            self.stem_export_cb.addItem(name)

        # Voice tab
        if session._voice_analysis:
            v = session._voice_analysis
            txt  = "══ VOICE ANALYSIS ══\n\n"
            txt += f"Voice Type:  {v.get('voice_type','?')}\n"
            txt += f"F0 median:   {v.get('f0_median','?')} Hz\n"
            txt += f"F0 range:    {v.get('f0_min','?')}–{v.get('f0_max','?')} Hz\n"
            txt += f"Range (st):  {v.get('f0_range_st','?')} semitones\n"
            txt += f"Note:        {v.get('median_note','?')}\n"
            txt += f"Vibrato:     {v.get('vibrato','?')}\n"
            txt += f"Brightness:  {v.get('brightness_hz','?')} Hz\n"
            if "fingerprint" in v:
                fp = v["fingerprint"]
                txt += f"\nFingerprint: {fp.get('fingerprint','?')}\n"
                txt += f"Method:      {fp.get('method','?')}\n"
                txt += f"Dimensions:  {fp.get('dim','?')}\n"
            self.voice_box.setPlainText(txt)

        n = len(session.stems)
        self.status_lbl.setText(
            f"✅ {n} stems | engine:{getattr(session,'engine_used','done')}")

        self._db_refresh()

    def _export_mix(self):
        if not self.session:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Mix",
            os.path.expanduser("~/amrit_mix.wav"),
            "WAV (*.wav)")
        if path:
            self.session.export_mix(path)
            self.status_lbl.setText(f"✅ Exported: {os.path.basename(path)}")

    def _export_single_stem(self):
        if not self.session:
            return
        name = self.stem_export_cb.currentText()
        if name == "— ਚੁਣੋ —" or name not in self.session.stems:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, f"Save {name}",
            os.path.expanduser(f"~/{name}.wav"),
            "WAV (*.wav)")
        if path:
            self.session.stems[name].save(path)
            self.status_lbl.setText(f"✅ {name} saved")

    def _apply_voice_fx(self):
        if not self.session:
            return
        stem = (self.session.stems.get("vocals") or
                self.session.stems.get("vocals/melody"))
        if not stem:
            return
        stem.set_pitch(self.voice_pitch.value())
        stem.set_speed(self.voice_speed.value() / 100)
        self.status_lbl.setText("✅ Voice FX applied")

    def _save_voice(self):
        if not self.session or not self.session._voice_analysis:
            return
        # This saves a voice FINGERPRINT (pitch stats + MFCC/resemblyzer
        # embedding) — real, useful for search/matching, but it is not a
        # cloned voice and must never be tagged as one.
        uid = self.session.db.save_voice(
            self.session._voice_analysis, name="voice", tags=["fingerprint"])
        self.status_lbl.setText(f"✅ Voice fingerprint saved: {uid}")
        self._db_refresh()

    def _save_all_db(self):
        if not self.session:
            return
        saved = self.session.save_all_to_db()
        self.status_lbl.setText(
            f"✅ Saved {len(saved['stems'])} stems to database")
        self._db_refresh()

    def _send_to_studio(self):
        if not self.session:
            return
        pats  = self.session.get_studio_patterns()
        insts = list(pats["patterns"].keys())
        self.clone_ready.emit({
            "bpm":                pats["bpm"],
            "active_instruments": insts,
            "patterns":           pats["patterns"],
            "taal":               "Keharwa",
            "raag":               "Unknown",
        })
        self.status_lbl.setText(
            f"🎹 Studio ਨੂੰ ਭੇਜਿਆ — BPM:{pats['bpm']} stems:{len(insts)}")

    def _db_search_fn(self):
        if not self.session:
            self._db_refresh()
            return
        q  = self.db_search.text().strip()
        db = self.session.db
        self._show_db(db.search(q, "stems"), db.search(q, "voices"))

    def _db_refresh(self):
        try:
            from amrit_clone_engine_v2 import AmritDatabase
            db = AmritDatabase()
            self._show_db(db.list_stems(), db.list_voices())
        except Exception as e:
            self.db_list.setPlainText(f"Database not ready: {e}")

    def _show_db(self, stems, voices):
        txt  = f"══ DATABASE ══\n"
        txt += f"Stems: {len(stems)}  |  Voices: {len(voices)}\n\n"
        if stems:
            txt += "── STEMS ──\n"
            for s in stems[-10:][::-1]:
                dur = s.get("duration", "?")
                dur_s = f"{dur:.1f}s" if isinstance(dur, float) else str(dur)
                txt += (f"  {s['name']:20s} {dur_s:6s} "
                        f"{s.get('saved_at','')}\n"
                        f"    {s.get('source_song','')}\n")
        if voices:
            txt += "\n── VOICES ──\n"
            for v in voices[-5:][::-1]:
                vd = v.get("voice", {})
                txt += (f"  {v['name']:20s} "
                        f"{vd.get('voice_type','?'):15s} "
                        f"{vd.get('f0_median','?')} Hz\n")
        self.db_list.setPlainText(txt)
