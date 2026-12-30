# -*- coding: utf-8 -*-
"""
phase2_panel.py — 🎛 Pro Suite Panel (Timeline/Composer/DJ/VideoFX)
"""
import os
import numpy as np
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar,
                               QTextEdit, QComboBox, QFileDialog, QGroupBox, QTabWidget, QLineEdit, QSpinBox,
                               QSlider, QDoubleSpinBox)
from PySide6.QtCore import Qt, QThread, Signal


class PWorker(QThread):
    progress = Signal(int, str)
    done = Signal(object)
    def __init__(self, fn, *a, **k):
        super().__init__(); self.fn=fn; self.a=a; self.k=k
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
    def run(self):
        try:
            self.done.emit(self.fn(*self.a, **self.k))
        except Exception as e:
            self.done.emit({"error":str(e)})


class Phase2Panel(QWidget):
    """tabs.addTab(Phase2Panel(), "🎛 Pro Suite")"""
    beat_ready = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._workers = []
        self._build()

    def _build(self):
        l = QVBoxLayout(self); l.setContentsMargins(0,0,0,0)
        tabs = QTabWidget()
        tabs.addTab(self._tab_composer(), "🎼 AI Composer")
        tabs.addTab(self._tab_timeline(), "📐 Timeline")
        tabs.addTab(self._tab_dj(),       "🎧 DJ Suite")
        tabs.addTab(self._tab_video(),    "📹 Video FX")
        l.addWidget(tabs)

    # ══ AI COMPOSER ══════════════════════════════════════════
    def _tab_composer(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)
        l.addWidget(QLabel("🎼 ਪੂਰਾ ਗੀਤ ਢਾਂਚਾ + Markov ਰਾਗ melody + 3-part harmony"))
        r = QHBoxLayout()
        r.addWidget(QLabel("Genre:"))
        self.cmp_genre = QComboBox()
        self.cmp_genre.addItems(["bhangra","classical","sufi","pop","filmi"])
        r.addWidget(self.cmp_genre)
        r.addWidget(QLabel("ਰਾਗ:"))
        self.cmp_raag = QComboBox()
        self.cmp_raag.addItems(["Yaman","Bilaval","Bhairavi","Kafi",
                                "Bhupali","Todi","Kedara","Malar"])
        r.addWidget(self.cmp_raag)
        r.addWidget(QLabel("ਤਾਲ:"))
        self.cmp_taal = QComboBox()
        self.cmp_taal.addItems(["Keharwa","Teentaal","Dadra","Rupak"])
        r.addWidget(self.cmp_taal)
        r.addWidget(QLabel("BPM:"))
        self.cmp_bpm = QSpinBox()
        self.cmp_bpm.setRange(50,200); self.cmp_bpm.setValue(124)
        r.addWidget(self.cmp_bpm)
        l.addLayout(r)
        br = QHBoxLayout()
        b1 = QPushButton("🎲 Arrange + Render")
        b1.setStyleSheet("background:#aa44ff;color:#fff;font-weight:bold;"
                         "border-radius:4px;padding:6px;")
        b1.clicked.connect(self._cmp_go)
        br.addWidget(b1)
        b2 = QPushButton("🎹 Sequencer ਨੂੰ ਭੇਜੋ")
        b2.clicked.connect(self._cmp_to_seq)
        br.addWidget(b2)
        l.addLayout(br)
        self.cmp_out = QTextEdit(); self.cmp_out.setReadOnly(True)
        self.cmp_out.setStyleSheet("background:#080810;font-size:10px;"
            "font-family:'Courier New';")
        l.addWidget(self.cmp_out, 1)
        return w

    def _cmp_go(self):
        from ai_composer import Arranger
        ar = Arranger(self.cmp_genre.currentText(),
                      self.cmp_raag.currentText(),
                      self.cmp_taal.currentText(),
                      self.cmp_bpm.value())
        plan = ar.arrange()
        self._cmp_plan = (ar, plan)
        struct = " → ".join(s["section"] for s in plan)
        self.cmp_out.setPlainText(
            f"🎼 Structure:\n{struct}\n\n⏳ Rendering...")
        def render():
            audio = ar.render_audio(plan)
            import soundfile as sf
            p = os.path.expanduser("~/amrit_composed.wav")
            sf.write(p, audio, 44100)
            return p
        w = PWorker(render)
        w.done.connect(lambda p: self.cmp_out.append(
            f"\n✅ {p}" if isinstance(p,str) else f"❌ {p}"))
        w.start(); self._workers.append(w)

    def _cmp_to_seq(self):
        if not hasattr(self,"_cmp_plan"):
            self._cmp_go(); return
        ar, plan = self._cmp_plan
        seq = ar.to_sequencer_patterns(plan)
        first = seq["structure"][1] if len(seq["structure"])>1 \
                else seq["structure"][0]
        self.beat_ready.emit({
            "bpm": seq["bpm"], "taal": seq["taal"],
            "raag": seq["raag"],
            "patterns": seq["sections"][first],
            "active_instruments":
                list(seq["sections"][first].keys()),
            "title": f"AI: {first}"})
        self.cmp_out.append(f"\n🎹 '{first}' section Sequencer ਵਿੱਚ ✅")

    # ══ TIMELINE ═════════════════════════════════════════════
    def _tab_timeline(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)
        l.addWidget(QLabel(
            "📐 Multi-track: files ਜੋੜੋ → auto-BPM warp → "
            "automation (volume fade) → master render"))
        r = QHBoxLayout()
        r.addWidget(QLabel("Master BPM:"))
        self.tl_bpm = QSpinBox()
        self.tl_bpm.setRange(50,200); self.tl_bpm.setValue(124)
        r.addWidget(self.tl_bpm)
        ab = QPushButton("📂 Loop/Track ਜੋੜੋ (auto-warp)")
        ab.clicked.connect(self._tl_add)
        r.addWidget(ab)
        rb = QPushButton("🎚 Master Render")
        rb.setStyleSheet("background:#ff3366;color:#fff;"
            "font-weight:bold;border-radius:4px;padding:5px;")
        rb.clicked.connect(self._tl_render)
        r.addWidget(rb)
        l.addLayout(r)
        self.tl_out = QTextEdit(); self.tl_out.setReadOnly(True)
        self.tl_out.setStyleSheet("background:#080810;font-size:10px;"
            "font-family:'Courier New';")
        self.tl_out.setPlainText("Timeline ਖ਼ਾਲੀ — loops ਜੋੜੋ")
        l.addWidget(self.tl_out, 1)
        self._timeline = None
        return w

    def _tl_get(self):
        if self._timeline is None:
            from timeline_engine import Timeline
            self._timeline = Timeline(self.tl_bpm.value())
        return self._timeline

    def _tl_add(self):
        p,_ = QFileDialog.getOpenFileName(self,"Loop","",
            "Audio (*.wav *.mp3 *.ogg *.flac)")
        if not p: return
        tl = self._tl_get()
        tr = tl.add_track(os.path.basename(p)[:20])
        start = tl.duration()
        tr.add_file(p, start=0.0, warp_to_bpm=tl.bpm)
        tr.volume_lane.add(0,0.0).add(0.5,1.0)  # fade-in
        self.tl_out.append(
            f"✅ Track {len(tl.tracks)}: {os.path.basename(p)} "
            f"(warped→{tl.bpm}BPM, fade-in)")

    def _tl_render(self):
        tl = self._tl_get()
        if not tl.tracks:
            self.tl_out.append("⚠️ ਪਹਿਲਾਂ tracks ਜੋੜੋ"); return
        out = os.path.expanduser("~/amrit_timeline_master.wav")
        w = PWorker(tl.render, out)
        w.done.connect(lambda p: self.tl_out.append(
            f"🎚 Master: {p}"))
        w.start(); self._workers.append(w)

    # ══ DJ SUITE ═════════════════════════════════════════════
    def _tab_dj(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)
        l.addWidget(QLabel("🎧 Dual Deck + Sync + EQ Kills + Crossfade mix"))
        r = QHBoxLayout()
        a = QPushButton("📂 Deck A"); a.clicked.connect(
            lambda: self._dj_load("a"))
        b = QPushButton("📂 Deck B"); b.clicked.connect(
            lambda: self._dj_load("b"))
        s = QPushButton("🔄 SYNC B→A")
        s.setStyleSheet("background:#ffcc00;color:#000;"
            "font-weight:bold;border-radius:4px;")
        s.clicked.connect(self._dj_sync)
        r.addWidget(a); r.addWidget(b); r.addWidget(s)
        l.addLayout(r)
        # EQ kills
        eq = QHBoxLayout()
        eq.addWidget(QLabel("Deck A kills:"))
        self.kill_low = QPushButton("LOW"); self.kill_low.setCheckable(True)
        self.kill_mid = QPushButton("MID"); self.kill_mid.setCheckable(True)
        self.kill_hi  = QPushButton("HIGH"); self.kill_hi.setCheckable(True)
        for k in (self.kill_low,self.kill_mid,self.kill_hi):
            k.setFixedWidth(52)
            k.setStyleSheet("QPushButton:checked{background:#ff3366;color:#fff;}")
            eq.addWidget(k)
        eq.addStretch()
        mx = QPushButton("🎚 Auto-Mix Render (A→B crossfade)")
        mx.setStyleSheet("background:#ff3366;color:#fff;"
            "font-weight:bold;border-radius:4px;padding:5px;")
        mx.clicked.connect(self._dj_mix)
        eq.addWidget(mx)
        l.addLayout(eq)
        self.dj_out = QTextEdit(); self.dj_out.setReadOnly(True)
        self.dj_out.setStyleSheet("background:#080810;font-size:10px;"
            "font-family:'Courier New';")
        l.addWidget(self.dj_out, 1)
        self._dj = None
        return w

    def _dj_get(self):
        if self._dj is None:
            from dj_suite import DJMixer
            self._dj = DJMixer()
        return self._dj

    def _dj_load(self, deck):
        p,_ = QFileDialog.getOpenFileName(self,f"Deck {deck.upper()}","",
            "Audio (*.wav *.mp3 *.ogg)")
        if not p: return
        dj = self._dj_get()
        d = dj.deck_a if deck=="a" else dj.deck_b
        d.load(p)
        self.dj_out.append(
            f"✅ Deck {deck.upper()}: {os.path.basename(p)} "
            f"— {d.bpm:.0f} BPM")

    def _dj_sync(self):
        dj = self._dj_get()
        if dj.sync_b_to_a():
            self.dj_out.append(
                f"🔄 SYNC: B ratio {dj.deck_b.tempo_ratio:.3f} → "
                f"{dj.deck_b.effective_bpm():.0f} BPM (=A) ✅")

    def _dj_mix(self):
        dj = self._dj_get()
        if dj.deck_a.audio is None or dj.deck_b.audio is None:
            self.dj_out.append("⚠️ ਦੋਵੇਂ decks ਲੋਡ ਕਰੋ"); return
        dj.deck_a.eq["low"]  = 0.0 if self.kill_low.isChecked() else 1.0
        dj.deck_a.eq["mid"]  = 0.0 if self.kill_mid.isChecked() else 1.0
        dj.deck_a.eq["high"] = 0.0 if self.kill_hi.isChecked() else 1.0
        def mix():
            import soundfile as sf
            m = dj.render_mix(24, fade_curve=[(0,-1),(12,0),(24,1)])
            p = os.path.expanduser("~/amrit_dj_mix.wav")
            sf.write(p, m, 44100); return p
        w = PWorker(mix)
        w.done.connect(lambda p: self.dj_out.append(f"🎚 Mix: {p}"))
        w.start(); self._workers.append(w)

    # ══ VIDEO FX ═════════════════════════════════════════════
    def _tab_video(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)
        l.addWidget(QLabel(
            "📹 Bass→zoom/shake reactive video + Beat ਤੇ auto-cuts"))
        r = QHBoxLayout()
        b1 = QPushButton("🎵 Audio ਚੁਣੋ")
        b1.clicked.connect(self._vf_audio)
        r.addWidget(b1)
        b2 = QPushButton("🖼 Image (reactive)")
        b2.clicked.connect(self._vf_image)
        r.addWidget(b2)
        b3 = QPushButton("🎬 Clips (auto-cut)")
        b3.clicked.connect(self._vf_clips)
        r.addWidget(b3)
        l.addLayout(r)
        r2 = QHBoxLayout()
        g1 = QPushButton("📊 Beat-Cut List ਕੱਢੋ")
        g1.clicked.connect(self._vf_cuts)
        r2.addWidget(g1)
        g2 = QPushButton("🎥 Reactive Video ਬਣਾਓ")
        g2.setStyleSheet("background:#00aaff;color:#000;"
            "font-weight:bold;border-radius:4px;padding:5px;")
        g2.clicked.connect(self._vf_render)
        r2.addWidget(g2)
        g3 = QPushButton("✂️ Auto-Cut Video ਬਣਾਓ")
        g3.setStyleSheet("background:#ff3366;color:#fff;"
            "font-weight:bold;border-radius:4px;padding:5px;")
        g3.clicked.connect(self._vf_autocut)
        r2.addWidget(g3)
        l.addLayout(r2)
        self.vf_out = QTextEdit(); self.vf_out.setReadOnly(True)
        self.vf_out.setStyleSheet("background:#080810;font-size:10px;"
            "font-family:'Courier New';")
        l.addWidget(self.vf_out, 1)
        self._vf_a = None; self._vf_img = None; self._vf_c = []
        return w

    def _vf_audio(self):
        p,_ = QFileDialog.getOpenFileName(self,"Audio","",
            "Audio (*.wav *.mp3)")
        if p: self._vf_a = p; self.vf_out.append(f"🎵 {os.path.basename(p)}")

    def _vf_image(self):
        p,_ = QFileDialog.getOpenFileName(self,"Image","",
            "Image (*.png *.jpg *.jpeg)")
        if p: self._vf_img = p; self.vf_out.append(f"🖼 {os.path.basename(p)}")

    def _vf_clips(self):
        ps,_ = QFileDialog.getOpenFileNames(self,"Clips","",
            "Video (*.mp4 *.mov)")
        if ps: self._vf_c = ps; self.vf_out.append(f"🎬 {len(ps)} clips")

    def _vf_cuts(self):
        if not self._vf_a:
            self.vf_out.append("⚠️ ਪਹਿਲਾਂ audio ਚੁਣੋ"); return
        from video_reactive import AutoCutter
        cuts = AutoCutter().detect_cuts(self._vf_a)
        self.vf_out.append(f"📊 {len(cuts)} beat-cuts: "
            f"{[round(c,2) for c in cuts[:10]]}...")

    def _vf_render(self):
        if not (self._vf_a and self._vf_img):
            self.vf_out.append("⚠️ Audio + Image ਦੋਵੇਂ ਚੁਣੋ"); return
        from video_reactive import ReactiveRenderer
        out = os.path.expanduser("~/amrit_reactive.mp4")
        w = PWorker(ReactiveRenderer().render_from_image,
                    self._vf_img, self._vf_a, out)
        w.done.connect(lambda p: self.vf_out.append(
            f"🎥 {p or 'ffmpeg install ਕਰੋ'}"))
        w.start(); self._workers.append(w)

    def _vf_autocut(self):
        if not (self._vf_a and self._vf_c):
            self.vf_out.append("⚠️ Audio + Clips ਚੁਣੋ"); return
        from video_reactive import AutoCutter
        out = os.path.expanduser("~/amrit_autocut.mp4")
        w = PWorker(AutoCutter().make_cut_video,
                    self._vf_c, self._vf_a, out)
        w.done.connect(lambda p: self.vf_out.append(
            f"✂️ {p or 'ffmpeg install ਕਰੋ'}"))
        w.start(); self._workers.append(w)
