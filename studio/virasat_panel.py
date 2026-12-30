# -*- coding: utf-8 -*-
"""
virasat_panel.py — ਵਿਰਾਸਤ Dashboard (PySide6)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
6 sections ਇੱਕ dashboard ਵਿੱਚ:
  📊 Dashboard    — ਸਭ ਦਾ ਹਾਲ
  🧹 Restore      — ਪੁਰਾਣੀ ਆਵਾਜ਼ ਸਾਫ਼
  📚 Layers       — ਗੀਤ → layers → library
  🎛 Remix        — ਪੁਰਾਤਨ + ਨਵਾਂ
  🎵 22 ਵਾਰਾਂ    — ਧੁਨੀਆਂ ਦਾ ਖ਼ਜ਼ਾਨਾ
  📖 Audiobook    — PDF → ਆਡੀਓਬੁੱਕ
  🌹 Legacy       — ਕਲਾਕਾਰਾਂ ਦੀ ਯਾਦ
"""

import os
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar,
                               QTextEdit, QComboBox, QFileDialog, QGroupBox, QTabWidget, QLineEdit, QSpinBox,
                               QSlider, QListWidget, QListWidgetItem, QDoubleSpinBox, QGridLayout)
from PySide6.QtCore import Qt, QThread, Signal


class VWorker(QThread):
    progress = Signal(int, str)
    done     = Signal(object)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
        self.fn=fn; self.args=args; self.kwargs=kwargs

    def run(self):
        try:
            r = self.fn(*self.args,
                        progress_cb=self.progress.emit,
                        **self.kwargs)
            self.done.emit(r)
        except Exception as e:
            self.done.emit({"error": str(e)})


class VirasatPanel(QWidget):
    """
    main_v5.py ਵਿੱਚ:
      from virasat_panel import VirasatPanel
      self.virasat = VirasatPanel()
      self.virasat.beat_ready.connect(self._apply_clone)
      tabs.addTab(self.virasat, "🏛 Virasat")
    """
    beat_ready = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._workers = []
        self._init_engines()
        self._build()

    def _init_engines(self):
        self.vr = self.lib = self.remix = self.legacy = None
        self.dhuni = self.ark = self.audiobook = None
        try:
            from virasat_engine import (VoiceRestoration,
                LayerLibrary, RemixEngine, LegacyArtists)
            self.vr     = VoiceRestoration()
            self.lib    = LayerLibrary()
            self.remix  = RemixEngine(self.lib)
            self.legacy = LegacyArtists()
        except ImportError as e:
            print(f"[Virasat] engine: {e}")
        try:
            from virasat_core import DhuniReconstructor, SoundArk
            self.dhuni = DhuniReconstructor()
            self.ark   = SoundArk()
        except ImportError as e:
            print(f"[Virasat] core: {e}")
        try:
            from pdf_audiobook import PDFAudiobook
            self.audiobook = PDFAudiobook()
        except ImportError as e:
            print(f"[Virasat] audiobook: {e}")

    def _build(self):
        l = QVBoxLayout(self); l.setContentsMargins(0,0,0,0)
        tabs = QTabWidget()
        tabs.addTab(self._tab_dashboard(), "📊 Dashboard")
        tabs.addTab(self._tab_restore(),   "🧹 Restore")
        tabs.addTab(self._tab_layers(),    "📚 Layers")
        tabs.addTab(self._tab_remix(),     "🎛 Remix")
        tabs.addTab(self._tab_vaars(),     "🎵 22 ਵਾਰਾਂ")
        tabs.addTab(self._tab_audiobook(), "📖 Audiobook")
        tabs.addTab(self._tab_legacy(),    "🌹 Legacy")
        l.addWidget(tabs)
        self._tabs = tabs

    # ═══ 📊 DASHBOARD ═════════════════════════════════════════
    def _tab_dashboard(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(10,10,10,10); l.setSpacing(8)

        title = QLabel(
            "🏛 <b>ਅਮ੍ਰਿਤ ਵਿਰਾਸਤ</b> — ਧੁਨੀਆਂ ਸਦਾ ਜਿਉਂਦੀਆਂ")
        title.setTextFormat(Qt.RichText)
        title.setStyleSheet("color:#ffcc00;font-size:16px;")
        l.addWidget(title)

        sub = QLabel("ਦੁਨੀਆ ਤੋਂ ਗਏ ਕਲਾਕਾਰਾਂ ਦੀ ਯਾਦ • ਪੁਰਾਤਨ ਧੁਨੀਆਂ ਦੀ ਸੰਭਾਲ • ਨਵੀਂ ਪੀੜ੍ਹੀ ਲਈ ਨਵੇਂ ਰੂਪ")
        sub.setStyleSheet("color:#8888aa;font-size:11px;")
        sub.setWordWrap(True)
        l.addWidget(sub)

        self.dash_stats = QTextEdit()
        self.dash_stats.setReadOnly(True)
        self.dash_stats.setStyleSheet(
            "background:#080810;font-size:11px;"
            "font-family:'Courier New';border:1px solid #1e1e2e;"
            "border-radius:6px;")
        l.addWidget(self.dash_stats, 1)

        btn_row = QHBoxLayout()
        rb = QPushButton("🔄 Refresh")
        rb.clicked.connect(self._refresh_dashboard)
        btn_row.addWidget(rb)
        vb = QPushButton("🛡 Ark Integrity ਚੈੱਕ")
        vb.clicked.connect(self._verify_ark)
        btn_row.addWidget(vb)
        l.addLayout(btn_row)

        self._refresh_dashboard()
        return w

    def _refresh_dashboard(self):
        lines = ["══════════════════════════════════════════",
                 "  ਅਮ੍ਰਿਤ ਵਿਰਾਸਤ — ਖ਼ਜ਼ਾਨੇ ਦਾ ਹਾਲ",
                 "══════════════════════════════════════════",""]
        if self.ark:
            s = self.ark.stats()
            lines += [f"  🛡 SOUND ARK (ਸਦੀਵੀ ਸੰਦੂਕ):",
                      f"     ਕੁੱਲ ਸੰਭਾਲੀਆਂ: {s['total']} recordings",
                      f"     ਕੁੱਲ ਸਮਾਂ: {s['total_hours']} ਘੰਟੇ",""]
            for cat,n in s.get("categories",{}).items():
                lines.append(f"       {cat}: {n}")
            lines.append("")
        if self.lib:
            s = self.lib.stats()
            lines += [f"  📚 LAYER LIBRARY:",
                      f"     ਕੁੱਲ layers: {s['total']}"]
            for t,n in s.get("by_type",{}).items():
                lines.append(f"       {t}: {n}")
            lines.append("")
        if self.legacy:
            artists = self.legacy.list_all()
            lines += [f"  🌹 LEGACY ARTISTS: {len(artists)}"]
            for a in artists[:6]:
                lines.append(f"       • {a['name']} "
                    f"({len(a['recordings'])} recordings)")
            lines.append("")
        if self.dhuni:
            dv = self.dhuni.list_dhuni_vaars()
            lines += [f"  🎵 ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਦੀਆਂ ਵਾਰਾਂ:",
                      f"     22 ਵਾਰਾਂ, {len(dv)} ਨਾਲ ਨਿਰਧਾਰਿਤ ਧੁਨੀ",""]
        if self.audiobook:
            books = self.audiobook.list_books()
            lines += [f"  📖 AUDIOBOOKS: {len(books)}",""]
        if self.ark:
            lines += ["  ⚠️ ਲੁਪਤ ਹੋ ਰਹੇ ਸਾਜ਼ (ਪਹਿਲ ਨਾਲ ਸੰਭਾਲੋ):"]
            for inst in self.ark.ENDANGERED_INSTRUMENTS[:5]:
                lines.append(f"     • {inst['name']} — {inst['status']}")
        lines += ["","══════════════════════════════════════════",
                  "  ਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖਾਲਸਾ ਵਾਹਿਗੁਰੂ ਜੀ ਕੀ ਫ਼ਤਿਹ"]
        self.dash_stats.setPlainText("\n".join(lines))

    def _verify_ark(self):
        if not self.ark: return
        r = self.ark.verify_integrity()
        self.dash_stats.setPlainText(
            f"🛡 ARK INTEGRITY CHECK:\n\n"
            f"  ✅ ਠੀਕ: {r['ok']}\n"
            f"  🔧 Repair ਕੀਤੇ (mirror ਤੋਂ): {r['repaired']}\n"
            f"  ❌ ਖ਼ਰਾਬ: {len(r['corrupted'])}\n"
            f"  ⚠️ ਗੁੰਮ: {len(r['missing'])}\n")

    # ═══ 🧹 RESTORE ═══════════════════════════════════════════
    def _tab_restore(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(10,10,10,10); l.setSpacing(6)

        l.addWidget(QLabel("🧹 ਪੁਰਾਣੀ recording ਸਾਫ਼ ਕਰੋ — clicks, noise, hum ਹਟਾਓ, clarity ਵਧਾਓ"))

        fr = QHBoxLayout()
        self.rst_file = QLabel("ਕੋਈ ਫਾਈਲ ਨਹੀਂ")
        self.rst_file.setStyleSheet("color:#555570;font-size:10px;")
        fr.addWidget(self.rst_file, 1)
        fb = QPushButton("📂 ਫਾਈਲ ਚੁਣੋ")
        fb.clicked.connect(self._rst_pick)
        fr.addWidget(fb)
        l.addLayout(fr)
        self._rst_path = None

        # Controls
        g = QGridLayout()
        g.addWidget(QLabel("Noise ਸਫ਼ਾਈ:"), 0,0)
        self.rst_noise = QSlider(Qt.Horizontal)
        self.rst_noise.setRange(0,100); self.rst_noise.setValue(80)
        g.addWidget(self.rst_noise, 0,1)
        g.addWidget(QLabel("Clarity:"), 1,0)
        self.rst_clarity = QSlider(Qt.Horizontal)
        self.rst_clarity.setRange(0,100); self.rst_clarity.setValue(50)
        g.addWidget(self.rst_clarity, 1,1)
        g.addWidget(QLabel("Hum freq:"), 2,0)
        self.rst_hum = QComboBox()
        self.rst_hum.addItems(["50 Hz (India)","60 Hz (US)"])
        g.addWidget(self.rst_hum, 2,1)
        l.addLayout(g)

        go = QPushButton("✨ ਪੂਰੀ Restoration ਕਰੋ")
        go.setStyleSheet("background:#00ff88;color:#000;"
            "font-weight:bold;border-radius:5px;padding:8px;")
        go.clicked.connect(self._rst_go)
        l.addWidget(go)

        self.rst_prog = QProgressBar(); self.rst_prog.setVisible(False)
        l.addWidget(self.rst_prog)
        self.rst_status = QLabel(
            "ਪੁਰਾਣੇ ਤਵੇ/cassette ਦੀ recording ਲੋਡ ਕਰੋ")
        self.rst_status.setStyleSheet("color:#555570;font-size:10px;")
        self.rst_status.setWordWrap(True)
        l.addWidget(self.rst_status)
        l.addStretch()
        return w

    def _rst_pick(self):
        p,_ = QFileDialog.getOpenFileName(self,"ਪੁਰਾਣੀ recording","",
            "Audio (*.wav *.mp3 *.ogg *.flac *.m4a)")
        if p:
            self._rst_path = p
            self.rst_file.setText(os.path.basename(p))

    def _rst_go(self):
        if not self.vr or not self._rst_path:
            self.rst_status.setText("⚠️ ਪਹਿਲਾਂ ਫਾਈਲ ਚੁਣੋ"); return
        self.rst_prog.setVisible(True)
        hum = 50 if self.rst_hum.currentIndex()==0 else 60
        w = VWorker(self.vr.restore_full, self._rst_path,
                    noise_strength=self.rst_noise.value()/100,
                    clarity=self.rst_clarity.value()/100,
                    hum_freq=hum)
        w.progress.connect(lambda p,s:(
            self.rst_prog.setValue(p), self.rst_status.setText(s)))
        w.done.connect(lambda r:(
            self.rst_prog.setVisible(False),
            self.rst_status.setText(
                f"✅ {r.get('output','')}" if "error" not in r
                else f"❌ {r['error']}")))
        w.start(); self._workers.append(w)

    # ═══ 📚 LAYERS ════════════════════════════════════════════
    def _tab_layers(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(10,10,10,10); l.setSpacing(6)

        l.addWidget(QLabel(
            "📚 ਗੀਤ → ਹਰ layer ਵੱਖ (tabla, sitar, vocals...) → library ਵਿੱਚ ਸਦਾ ਲਈ"))

        # Extract section
        er = QHBoxLayout()
        self.lay_artist = QLineEdit()
        self.lay_artist.setPlaceholderText("ਕਲਾਕਾਰ ਦਾ ਨਾਮ...")
        er.addWidget(self.lay_artist)
        self.lay_era = QLineEdit()
        self.lay_era.setPlaceholderText("ਯੁੱਗ (1960s...)")
        self.lay_era.setFixedWidth(100)
        er.addWidget(self.lay_era)
        eb = QPushButton("📂 ਗੀਤ ਚੁਣੋ + Layers ਕੱਢੋ")
        eb.setStyleSheet("background:#aa44ff;color:#fff;"
            "border-radius:4px;padding:5px;font-weight:bold;")
        eb.clicked.connect(self._lay_extract)
        er.addWidget(eb)
        l.addLayout(er)

        self.lay_prog = QProgressBar(); self.lay_prog.setVisible(False)
        l.addWidget(self.lay_prog)
        self.lay_status = QLabel("")
        self.lay_status.setStyleSheet("color:#555570;font-size:10px;")
        l.addWidget(self.lay_status)

        # Library browser
        br = QHBoxLayout()
        self.lay_filter = QComboBox()
        self.lay_filter.addItems(["ਸਭ"] + (self.lib.LAYER_TYPES
            if self.lib else []))
        self.lay_filter.currentTextChanged.connect(self._lay_refresh)
        br.addWidget(QLabel("Layer:")); br.addWidget(self.lay_filter)
        self.lay_search = QLineEdit()
        self.lay_search.setPlaceholderText("ਲੱਭੋ...")
        self.lay_search.textChanged.connect(self._lay_refresh)
        br.addWidget(self.lay_search)
        l.addLayout(br)

        self.lay_list = QListWidget()
        self.lay_list.setStyleSheet(
            "background:#080810;font-size:10px;"
            "border:1px solid #1e1e2e;border-radius:4px;")
        self.lay_list.setSelectionMode(QListWidget.MultiSelection)
        l.addWidget(self.lay_list, 1)
        self._lay_refresh()
        return w

    def _lay_extract(self):
        if not self.lib: return
        p,_ = QFileDialog.getOpenFileName(self,"ਗੀਤ ਚੁਣੋ","",
            "Audio (*.wav *.mp3 *.ogg *.flac)")
        if not p: return
        self.lay_prog.setVisible(True)
        w = VWorker(self.lib.extract_and_store, p,
                    artist=self.lay_artist.text().strip(),
                    era=self.lay_era.text().strip())
        w.progress.connect(lambda pc,s:(
            self.lay_prog.setValue(pc), self.lay_status.setText(s)))
        w.done.connect(lambda r:(
            self.lay_prog.setVisible(False),
            self.lay_status.setText(
                f"✅ {len(r.get('layers',[]))} layers ਸੰਭਾਲੀਆਂ"
                if "error" not in r else f"❌ {r['error']}"),
            self._lay_refresh()))
        w.start(); self._workers.append(w)

    def _lay_refresh(self):
        if not self.lib: return
        self.lay_list.clear()
        ft = self.lay_filter.currentText()
        items = self.lib.search(
            layer_type=None if ft=="ਸਭ" else ft,
            query=self.lay_search.text().strip())
        for it in items[::-1][:200]:
            a = it.get("analysis",{})
            tag = a.get("instrument_tag") or {}
            tag_note = ""
            if tag.get("identified"):
                tag_note = f" 🎯{tag['identified']}({tag.get('identified_confidence','?')})"
            elif tag.get("family_candidates"):
                tag_note = f" 🤔{'/'.join(tag['family_candidates'])}?"
            item = QListWidgetItem(
                f"🎵 [{it['layer']}] {it['song'][:30]} "
                f"— {it.get('artist','')} "
                f"({a.get('duration','?')}s, {a.get('bpm','?')}BPM)"
                f"{tag_note}")
            item.setData(Qt.UserRole, it["uid"])
            self.lay_list.addItem(item)

    # ═══ 🎛 REMIX ═════════════════════════════════════════════
    def _tab_remix(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(10,10,10,10); l.setSpacing(6)

        l.addWidget(QLabel(
            "🎛 Layers tab ਵਿੱਚ layers ਚੁਣੋ (multi-select) → ਇੱਥੇ remix ਕਰੋ\n"
            "ਪੁਰਾਤਨ ਆਵਾਜ਼ + ਨਵਾਂ ਸੰਗੀਤ = ਨਵੀਂ ਪੀੜ੍ਹੀ ਦਾ ਗੀਤ"))

        cr = QHBoxLayout()
        cr.addWidget(QLabel("Target BPM:"))
        self.rmx_bpm = QSpinBox()
        self.rmx_bpm.setRange(0,220); self.rmx_bpm.setValue(0)
        self.rmx_bpm.setSpecialValueText("Auto")
        cr.addWidget(self.rmx_bpm)
        cr.addWidget(QLabel("Key shift:"))
        self.rmx_key = QSpinBox()
        self.rmx_key.setRange(-12,12); self.rmx_key.setValue(0)
        cr.addWidget(self.rmx_key)
        cr.addStretch()
        l.addLayout(cr)

        go = QPushButton("🎛 ਚੁਣੀਆਂ Layers ਦਾ Remix ਬਣਾਓ")
        go.setStyleSheet("background:#ff3366;color:#fff;"
            "font-weight:bold;border-radius:5px;padding:8px;")
        go.clicked.connect(self._rmx_go)
        l.addWidget(go)

        self.rmx_prog = QProgressBar(); self.rmx_prog.setVisible(False)
        l.addWidget(self.rmx_prog)
        self.rmx_status = QLabel("")
        self.rmx_status.setStyleSheet("color:#555570;font-size:10px;")
        self.rmx_status.setWordWrap(True)
        l.addWidget(self.rmx_status)
        l.addStretch()
        return w

    def _rmx_go(self):
        if not self.remix: return
        uids = [self.lay_list.item(i).data(Qt.UserRole)
                for i in range(self.lay_list.count())
                if self.lay_list.item(i).isSelected()]
        if not uids:
            self.rmx_status.setText(
                "⚠️ Layers tab ਵਿੱਚ ਪਹਿਲਾਂ layers select ਕਰੋ"); return
        out,_ = QFileDialog.getSaveFileName(self,"Remix ਸੇਵ",
            os.path.expanduser("~/amrit_remix.wav"),"WAV (*.wav)")
        if not out: return
        bpm = self.rmx_bpm.value() or None
        self.rmx_prog.setVisible(True)
        w = VWorker(self.remix.remix, uids,
                    target_bpm=bpm,
                    target_key_shift=self.rmx_key.value(),
                    output_path=out)
        w.progress.connect(lambda p,s:(
            self.rmx_prog.setValue(p), self.rmx_status.setText(s)))
        w.done.connect(lambda r:(
            self.rmx_prog.setVisible(False),
            self.rmx_status.setText(
                f"✅ {r.get('output','')} ({r.get('layers_used',0)} layers)"
                if "error" not in r else f"❌ {r['error']}")))
        w.start(); self._workers.append(w)

    # ═══ 🎵 22 ਵਾਰਾਂ ═══════════════════════════════════════════
    def _tab_vaars(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(10,10,10,10); l.setSpacing(6)

        l.addWidget(QLabel(
            "🎵 ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਦੀਆਂ 22 ਵਾਰਾਂ — 9 ਨਿਰਧਾਰਿਤ ਧੁਨੀਆਂ ਦਾ ਖ਼ਜ਼ਾਨਾ"))

        self.vaar_cb = QComboBox()
        if self.dhuni:
            from virasat_core import VAARS_22
            for v in VAARS_22:
                mark = "🎵" if v["dhuni"] else "  "
                self.vaar_cb.addItem(
                    f"{mark} {v['num']}. {v['name']} ({v['raag']})",
                    v["num"])
        self.vaar_cb.currentIndexChanged.connect(self._vaar_show)
        l.addWidget(self.vaar_cb)

        self.vaar_info = QTextEdit()
        self.vaar_info.setReadOnly(True)
        self.vaar_info.setStyleSheet(
            "background:#080810;font-size:11px;"
            "font-family:'Courier New';border:1px solid #1e1e2e;"
            "border-radius:4px;")
        l.addWidget(self.vaar_info, 1)

        br = QHBoxLayout()
        sb = QPushButton("🎹 Studio ਵਿੱਚ ਧੁਨੀ ਢਾਂਚਾ ਭੇਜੋ")
        sb.setStyleSheet("background:#ffcc00;color:#000;"
            "font-weight:bold;border-radius:4px;padding:6px;")
        sb.clicked.connect(self._vaar_to_studio)
        br.addWidget(sb)
        rb = QPushButton("🔊 Reference Audio ਬਣਾਓ")
        rb.clicked.connect(self._vaar_reference)
        br.addWidget(rb)
        l.addLayout(br)

        self.vaar_status = QLabel("")
        self.vaar_status.setStyleSheet("color:#555570;font-size:10px;")
        l.addWidget(self.vaar_status)
        self._vaar_show()
        return w

    def _vaar_show(self):
        if not self.dhuni: return
        num = self.vaar_cb.currentData()
        if num:
            self.vaar_info.setPlainText(
                self.dhuni.format_vaar_info(num))

    def _vaar_to_studio(self):
        if not self.dhuni: return
        num = self.vaar_cb.currentData()
        data = self.dhuni.build_studio_pattern(num)
        if data:
            self.beat_ready.emit(data)
            self.vaar_status.setText(
                f"✅ '{data['dhuni_title'] or data['title']}' "
                f"ਢਾਂਚਾ Studio ਵਿੱਚ — {data['bpm']} BPM, "
                f"ਰਾਗ {data['raag']}")

    def _vaar_reference(self):
        if not self.dhuni: return
        num = self.vaar_cb.currentData()
        out,_ = QFileDialog.getSaveFileName(self,"Reference ਸੇਵ",
            os.path.expanduser(f"~/dhuni_vaar_{num}.wav"),
            "WAV (*.wav)")
        if not out: return
        w = VWorker(lambda progress_cb=None:
                    self.dhuni.synthesize_reference(num, 30, out))
        w.done.connect(lambda r: self.vaar_status.setText(
            f"✅ Reference: {r}"))
        w.start(); self._workers.append(w)

    # ═══ 📖 AUDIOBOOK ═════════════════════════════════════════
    def _tab_audiobook(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(10,10,10,10); l.setSpacing(6)

        l.addWidget(QLabel(
            "📖 PDF → ਪੂਰੀ Audiobook ਆਪੇ (chapters + ਪੰਜਾਬੀ ਆਵਾਜ਼)"))

        # 2026-09-03: real pipeline (scanned PDF → OCR → chapters → narration → mp3, autoplay)
        vr = QHBoxLayout()
        vr.addWidget(QLabel("ਇੰਜਣ:"))
        self.ab_engine = QComboBox()
        self.ab_engine.addItems(["auto (gTTS → MMS ਫਾਲਬੈਕ)", "mms_local (ਆਫਲਾਈਨ)", "gtts (Google, cloud)"])
        vr.addWidget(self.ab_engine)
        vr.addWidget(QLabel("ਪੰਨੇ:"))
        self.ab_pages = QLineEdit(); self.ab_pages.setPlaceholderText("ਸਾਰੇ ਜਾਂ 1-20"); self.ab_pages.setMaximumWidth(90)
        vr.addWidget(self.ab_pages)
        from PySide6.QtWidgets import QCheckBox
        self.ab_autoplay = QCheckBox("ਤਿਆਰ ਹੋਣ ਤੇ ਚਲਾਓ"); self.ab_autoplay.setChecked(True)
        vr.addWidget(self.ab_autoplay); vr.addStretch()
        l.addLayout(vr)

        # legacy voice list kept (used only by the old engine button below)
        vr2 = QHBoxLayout()
        vr2.addWidget(QLabel("ਪੁਰਾਣਾ ਇੰਜਣ ਆਵਾਜ਼:"))
        self.ab_voice = QComboBox()
        self.ab_voice.addItems([
            "ਪੰਜਾਬੀ ਔਰਤ (Vaani)", "ਪੰਜਾਬੀ ਮਰਦ (Ojas)",
            "ਹਿੰਦੀ ਔਰਤ", "ਹਿੰਦੀ ਮਰਦ",
            "English Female", "English Male"])
        vr2.addWidget(self.ab_voice); vr2.addStretch()
        l.addLayout(vr2)

        gb = QPushButton("📖 PDF ਚੁਣੋ → Audiobook ਬਣਾਓ (ਸਕੈਨ PDF ਵੀ — OCR ਆਪੇ)")
        gb.setStyleSheet("background:#00aaff;color:#000;"
            "font-weight:bold;border-radius:5px;padding:8px;")
        gb.clicked.connect(self._ab_go)
        l.addWidget(gb)

        row = QHBoxLayout()
        b_ocr = QPushButton("👁️ ਸਿਰਫ਼ OCR ਲਿਖਤ ਕੱਢੋ"); b_ocr.clicked.connect(self._ab_ocr_only); row.addWidget(b_ocr)
        b_rep = QPushButton("🔧 fallback ਚੰਕ ਦੁਬਾਰਾ (repair)"); b_rep.clicked.connect(self._ab_repair); row.addWidget(b_rep)
        b_old = QPushButton("🕰 ਪੁਰਾਣਾ ਇੰਜਣ (pdf_audiobook)"); b_old.clicked.connect(self._ab_go_legacy); row.addWidget(b_old)
        b_open = QPushButton("📂 audiobooks ਫੋਲਡਰ"); b_open.clicked.connect(
            lambda: __import__("subprocess").Popen(["open", os.path.expanduser("~/Amrit_Virasat/audiobooks")])); row.addWidget(b_open)
        l.addLayout(row)

        self.ab_prog = QProgressBar(); self.ab_prog.setVisible(False)
        l.addWidget(self.ab_prog)
        self.ab_status = QTextEdit()
        self.ab_status.setReadOnly(True)
        self.ab_status.setStyleSheet(
            "background:#080810;font-size:10px;"
            "border:1px solid #1e1e2e;border-radius:4px;")
        self.ab_status.setPlaceholderText(
            "PDF ਚੁਣੋ → ਸਕੈਨ ਹੋਵੇ ਤਾਂ OCR (tesseract pan) → ਕਾਂਡ/ਅਧਿਆਇ ਆਪੇ → ਹਰ chapter ਦੀ MP3 → "
            "ਪੂਰੀ ਕਿਤਾਬ ਦੀ MP3 + book.json (engine, ਅਸਲ ਮਿੰਟ)। ਤਿਆਰ ਹੋਣ ਤੇ ਪਹਿਲਾ chapter ਆਪਣੇ-ਆਪ ਚੱਲਦਾ ਹੈ।")
        l.addWidget(self.ab_status, 1)
        self._ab_job = None
        from PySide6.QtCore import QTimer
        self._ab_timer = QTimer(self); self._ab_timer.setInterval(2000); self._ab_timer.timeout.connect(self._ab_poll)
        return w

    # ── real pipeline (background job + polling) ──────────────────────────
    def _ab_engine_key(self):
        return ["gtts", "mms_local", "gtts"][self.ab_engine.currentIndex()]

    def _ab_go(self):
        p,_ = QFileDialog.getOpenFileName(self,"PDF ਚੁਣੋ", os.path.expanduser("~/Amrit_Virasat/books"), "PDF (*.pdf)")
        if not p: return
        try:
            from virasat_book_pipeline import start_audiobook_job
            pages = self.ab_pages.text().strip() or None
            job = start_audiobook_job(p, engine=self._ab_engine_key(), pages=pages)
            self._ab_job = job["job_id"]
            self.ab_prog.setVisible(True); self.ab_prog.setValue(0)
            self.ab_status.setPlainText(f"🚀 ਸ਼ੁਰੂ: {job['title']} (job {self._ab_job})\nOCR → chapters → ਆਵਾਜ਼ …")
            self._ab_timer.start()
        except Exception as e:
            self.ab_status.setPlainText(f"❌ pipeline: {e}")

    def _ab_poll(self):
        if not self._ab_job: self._ab_timer.stop(); return
        try:
            from virasat_book_pipeline import job_status
            j = job_status(self._ab_job)
        except Exception as e:
            self.ab_status.setPlainText(f"❌ {e}"); self._ab_timer.stop(); return
        self.ab_prog.setValue(int(j.get("progress") or 0))
        st = j.get("status")
        line = (f"{st} · {j.get('stage')} · {j.get('progress',0)}% · ਪੰਨੇ {j.get('pages_done','?')}/{j.get('pages_total','?')} · "
                f"chapters {j.get('chapters_done','?')}/{j.get('chapters_total','?')} · {j.get('chunk','')} · {j.get('engine_stats','')}")
        if st == "done":
            self._ab_timer.stop(); self.ab_prog.setVisible(False)
            fb = j.get("fallback_chunks")
            self.ab_status.setPlainText(f"✅ ਤਿਆਰ: {j.get('total_minutes')} ਮਿੰਟ → {j.get('full_mp3')}\n{j.get('book_dir')}"
                                        + (f"\n⚠️ {fb} chunks ਆਫਲਾਈਨ ਆਵਾਜ਼ ਵਿੱਚ — 'repair' ਦਬਾਓ ਜਦੋਂ gTTS ਫਿਰ ਚੱਲੇ" if fb else ""))
            if not self.ab_autoplay.isChecked():
                pass   # the pipeline autoplays by default; nothing else to do
        elif st == "error":
            self._ab_timer.stop(); self.ab_prog.setVisible(False)
            self.ab_status.setPlainText(f"❌ {j.get('error')}")
        else:
            self.ab_status.setPlainText(line)

    def _ab_ocr_only(self):
        p,_ = QFileDialog.getOpenFileName(self,"PDF ਚੁਣੋ", os.path.expanduser("~/Amrit_Virasat/books"), "PDF (*.pdf)")
        if not p: return
        pages = self.ab_pages.text().strip() or "1-3"
        self.ab_status.setPlainText(f"👁️ OCR {pages} …")
        import sys as _sys; _sys.path.insert(0, os.path.expanduser("~/agentic_os"))
        from tools.punjabi_ocr import ocr_pdf
        w = VWorker(lambda progress_cb=None: ocr_pdf(p, pages=pages))
        w.done.connect(lambda r: self.ab_status.setPlainText(
            (f"✅ {r.get('pages_done')} ਪੰਨੇ · ਗੁਰਮੁਖੀ {r.get('gurmukhi_ratio')} · {r.get('seconds')}s\n\n" + (r.get('text') or '')[:6000])
            if isinstance(r, dict) and r.get("ok") else f"❌ {r}"))
        w.start(); self._workers.append(w)

    def _ab_repair(self):
        d = QFileDialog.getExistingDirectory(self, "ਕਿਤਾਬ ਦਾ ਫੋਲਡਰ (book.json ਵਾਲਾ)", os.path.expanduser("~/Amrit_Virasat/audiobooks"))
        if not d: return
        self.ab_status.setPlainText("🔧 fallback chunks ਦੁਬਾਰਾ ਬਣਾ ਰਿਹਾ ਹਾਂ …")
        from virasat_book_pipeline import repair_audiobook
        w = VWorker(lambda progress_cb=None: repair_audiobook(d, engine=self._ab_engine_key()))
        w.done.connect(lambda r: self.ab_status.setPlainText(f"✅ repair: {r}" if not (isinstance(r, dict) and "error" in r) else f"❌ {r['error']}"))
        w.start(); self._workers.append(w)

    # ── legacy engine (kept, not removed) ────────────────────────────────
    def _ab_go_legacy(self):
        if not self.audiobook:
            self.ab_status.setPlainText(
                "❌ pdf_audiobook.py missing"); return
        p,_ = QFileDialog.getOpenFileName(self,"PDF ਚੁਣੋ","",
            "PDF (*.pdf)")
        if not p: return
        voice_map = ["pa_female","pa_male","hi_female",
                     "hi_male","en_female","en_male"]
        voice = voice_map[self.ab_voice.currentIndex()]
        self.ab_prog.setVisible(True)
        w = VWorker(self.audiobook.convert, p, voice=voice)
        w.progress.connect(lambda pc,s:(
            self.ab_prog.setValue(pc),
            self.ab_status.setPlainText(s)))
        w.done.connect(self._ab_done)
        w.start(); self._workers.append(w)

    def _ab_done(self, r):
        self.ab_prog.setVisible(False)
        if "error" in r:
            self.ab_status.setPlainText(f"❌ {r['error']}")
            return
        lines = [f"✅ Audiobook ਤਿਆਰ: {r['book_dir']}",""]
        for ch in r.get("chapters",[]):
            if "mp3" in ch:
                lines.append(f"  🎧 {ch['title'][:40]}")
            else:
                lines.append(f"  ❌ {ch['title'][:30]}: "
                             f"{ch.get('error','')[:40]}")
        self.ab_status.setPlainText("\n".join(lines))

    # ═══ 🌹 LEGACY ════════════════════════════════════════════
    def _tab_legacy(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.setContentsMargins(10,10,10,10); l.setSpacing(6)

        l.addWidget(QLabel(
            "🌹 ਦੁਨੀਆ ਤੋਂ ਗਏ ਕਲਾਕਾਰਾਂ ਦੀ ਯਾਦ — ਪ੍ਰੋਫ਼ਾਈਲ + ਸਾਰੀਆਂ recordings"))

        # Add artist
        ar = QGridLayout()
        self.lg_name = QLineEdit()
        self.lg_name.setPlaceholderText("ਕਲਾਕਾਰ ਦਾ ਨਾਮ *")
        ar.addWidget(self.lg_name, 0,0)
        self.lg_years = QLineEdit()
        self.lg_years.setPlaceholderText("ਜਨਮ-ਦੇਹਾਂਤ (1935-2003)")
        ar.addWidget(self.lg_years, 0,1)
        self.lg_genre = QLineEdit()
        self.lg_genre.setPlaceholderText("ਵਿਧਾ (ਢਾਡੀ/ਕੀਰਤਨ/ਲੋਕ...)")
        ar.addWidget(self.lg_genre, 1,0)
        self.lg_info = QLineEdit()
        self.lg_info.setPlaceholderText("ਜਾਣਕਾਰੀ...")
        ar.addWidget(self.lg_info, 1,1)
        l.addLayout(ar)

        ab = QPushButton("🌹 ਕਲਾਕਾਰ ਸ਼ਾਮਿਲ ਕਰੋ")
        ab.setStyleSheet("border-color:#ff44aa;color:#ff44aa;"
            "border-radius:4px;padding:5px;")
        ab.clicked.connect(self._lg_add)
        l.addWidget(ab)

        self.lg_list = QComboBox()
        self.lg_list.currentTextChanged.connect(self._lg_show)
        l.addWidget(self.lg_list)

        self.lg_memorial = QTextEdit()
        self.lg_memorial.setReadOnly(True)
        self.lg_memorial.setStyleSheet(
            "background:#080810;font-size:11px;"
            "font-family:'Courier New';border:1px solid #1e1e2e;"
            "border-radius:4px;")
        l.addWidget(self.lg_memorial, 1)

        self._lg_refresh()
        return w

    def _lg_add(self):
        if not self.legacy: return
        name = self.lg_name.text().strip()
        if not name: return
        years = self.lg_years.text().strip()
        born = died = ""
        if "-" in years:
            parts = years.split("-")
            born = parts[0].strip(); died = parts[1].strip()
        self.legacy.add_artist(name,
            info=self.lg_info.text().strip(),
            born=born, died=died,
            genre=self.lg_genre.text().strip())
        self._lg_refresh()
        self.lg_list.setCurrentText(name)

    def _lg_refresh(self):
        if not self.legacy: return
        self.lg_list.clear()
        for a in self.legacy.list_all():
            self.lg_list.addItem(a["name"])

    def _lg_show(self, name):
        if not self.legacy or not name: return
        self.lg_memorial.setPlainText(
            self.legacy.format_memorial(name))
