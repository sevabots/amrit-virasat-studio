# -*- coding: utf-8 -*-
"""
cinema_panel.py — 🎬 ਅਮ੍ਰਿਤ ਸਿਨੇਮਾ Panel (PySide6)
Story/PDF/idea → ਪੂਰੀ ਫਿਲਮ (audio + video)
"""
import os
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar,
                               QTextEdit, QComboBox, QFileDialog, QGroupBox, QLineEdit, QCheckBox)
from PySide6.QtCore import Qt, QThread, Signal


class FilmWorker(QThread):
    progress = Signal(int, str)
    done     = Signal(object)

    def __init__(self, story, name, fmt, backend, ai_images=False):
        super().__init__()
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
        self.story=story; self.name=name
        self.fmt=fmt; self.backend=backend; self.ai_images=ai_images

    def run(self):
        try:
            from cinema_assembler import FilmAssembler
            fa = FilmAssembler(backend=self.backend)
            r = fa.produce(self.story, self.name,
                video_format=self.fmt,
                progress_cb=self.progress.emit, ai_images=self.ai_images)
            self.done.emit(r)
        except Exception as e:
            self.done.emit({"error": str(e)})


class CinemaPanel(QWidget):
    """main_v5.py: tabs.addTab(CinemaPanel(), "🎬 Cinema")"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._story_file = None
        self._build()

    def _build(self):
        l = QVBoxLayout(self)
        l.setContentsMargins(8,8,8,8); l.setSpacing(6)

        head = QLabel("🎬 <b>ਅਮ੍ਰਿਤ ਸਿਨੇਮਾ</b> — ਸਟੋਰੀ ਜਿਉਂਦੀ ਹੋ ਕੇ ਫਿਲਮ ਬਣੇ")
        head.setTextFormat(Qt.RichText)
        head.setStyleSheet("color:#ffcc00;font-size:14px;")
        l.addWidget(head)

        sub = QLabel("Master AI Director + 5 Agents (Casting/Camera/Sound/QC/Writer) "
                     "• ਹਰ stage Quality Gate ਪਾਸ ਕਰਕੇ ਅੱਗੇ • ਰਾਗ-ਅਧਾਰਿਤ BGM")
        sub.setStyleSheet("color:#8888aa;font-size:10px;")
        sub.setWordWrap(True)
        l.addWidget(sub)

        # Story input
        sg = QGroupBox("📖 ਕਹਾਣੀ (text ਲਿਖੋ ਜਾਂ file/PDF ਚੁਣੋ)")
        sl = QVBoxLayout(sg)
        self.story_box = QTextEdit()
        self.story_box.setPlaceholderText(
            "ਕਹਾਣੀ ਇੱਥੇ ਲਿਖੋ...\n\n"
            "ਜੀਤਾ: ਬੇਬੇ, ਮੈਂ ਸ਼ਹਿਰ ਜਾਣਾ!\n"
            "ਨਸੀਬ ਕੌਰ: ਪੁੱਤ, ਜ਼ਮਾਨਾ ਔਖਾ...\n\n"
            "(Name: dialogue ਢੰਗ ਸਭ ਤੋਂ ਵਧੀਆ ਫੜੇ)")
        self.story_box.setFixedHeight(120)
        sl.addWidget(self.story_box)
        fr = QHBoxLayout()
        self.file_lbl = QLabel("")
        self.file_lbl.setStyleSheet("color:#555570;font-size:10px;")
        fr.addWidget(self.file_lbl, 1)
        fb = QPushButton("📂 File/PDF")
        fb.clicked.connect(self._pick_file)
        fr.addWidget(fb)
        sl.addLayout(fr)
        l.addWidget(sg)

        # Options
        opt = QHBoxLayout()
        opt.addWidget(QLabel("ਨਾਮ:"))
        self.name_in = QLineEdit(); self.name_in.setPlaceholderText("ਫਿਲਮ ਦਾ ਨਾਮ")
        opt.addWidget(self.name_in)
        opt.addWidget(QLabel("Video:"))
        self.fmt_cb = QComboBox()
        self.fmt_cb.addItems(["YouTube 16:9","Instagram 9:16","ਸਿਰਫ਼ Audio"])
        opt.addWidget(self.fmt_cb)
        opt.addWidget(QLabel("Brain:"))
        self.brain_cb = QComboBox()
        self.brain_cb.addItem("⚙️ Brains & Models", "auto")
        self.brain_cb.addItem("rules (no AI)", "rules")
        self.brain_cb.setToolTip("Which models: the ⚙️ Models button at the top (local first, cloud optional)")
        opt.addWidget(self.brain_cb)
        l.addLayout(opt)
        self.ai_pics = QCheckBox("🖼 AI picture behind each scene (your image model in ⚙️ Brains && Models; "
                                 "cloud image models may cost money) · ਹਰ ਦ੍ਰਿਸ਼ ਲਈ AI ਤਸਵੀਰ")
        l.addWidget(self.ai_pics)

        # Go
        go = QPushButton("🎬 ਫਿਲਮ ਬਣਾਓ (Full Production)")
        go.setStyleSheet("background:#ff3366;color:#fff;font-weight:bold;"
            "border-radius:6px;padding:10px;font-size:14px;")
        go.clicked.connect(self._produce)
        l.addWidget(go)

        self.prog = QProgressBar(); self.prog.setVisible(False)
        l.addWidget(self.prog)

        self.out_box = QTextEdit()
        self.out_box.setReadOnly(True)
        self.out_box.setStyleSheet("background:#080810;font-size:10px;"
            "font-family:'Courier New';border:1px solid #1e1e2e;"
            "border-radius:4px;")
        self.out_box.setPlaceholderText(
            "ਇੱਥੇ ਦਿਖੇਗਾ:\n"
            "• Agents ਦੀ ਗੱਲਬਾਤ (ਸਲਾਹ/ਮਦਦ)\n"
            "• QC ਰਿਪੋਰਟ (ਹਰ stage ਪਾਸ/ਫੇਲ)\n"
            "• Final ਫਿਲਮ ਦਾ path\n\n"
            "Install: pip install edge-tts librosa soundfile scipy pillow\n"
            "Video ਲਈ: ffmpeg | Local AI ਲਈ: ollama")
        l.addWidget(self.out_box, 1)

    def _pick_file(self):
        p,_ = QFileDialog.getOpenFileName(self,"Story","",
            "Story (*.txt *.pdf *.md)")
        if p:
            self._story_file = p
            self.file_lbl.setText(f"📄 {os.path.basename(p)}")

    def _produce(self):
        story = self._story_file or self.story_box.toPlainText().strip()
        if not story:
            self.out_box.setPlainText("⚠️ ਕਹਾਣੀ ਲਿਖੋ ਜਾਂ file ਚੁਣੋ"); return
        fmt = ["youtube","instagram","none"][self.fmt_cb.currentIndex()]
        self.prog.setVisible(True); self.prog.setValue(0)
        self._worker = FilmWorker(story,
            self.name_in.text().strip() or None,
            fmt, self.brain_cb.currentData(), self.ai_pics.isChecked() and fmt != "none")
        self._worker.progress.connect(lambda p,s:(
            self.prog.setValue(p),
            self.out_box.append(f"{p:3d}% {s}")))
        self._worker.done.connect(self._done)
        self.out_box.clear()
        self._worker.start()

    def _done(self, r):
        self.prog.setVisible(False)
        if "error" in r:
            self.out_box.append(f"\n❌ {r['error']}"); return
        L = ["","═"*46, "  🎬 ਫਿਲਮ ਤਿਆਰ!", "═"*46,
             f"  📁 {r['film_dir']}",
             f"  🔊 Audio: {os.path.basename(r['audio'])}",
             f"  ⏱ {r['duration']}s | {r['scenes']} scenes | "
             f"{r['characters']} ਆਵਾਜ਼ਾਂ"]
        if r.get("video"):
            L.append(f"  🎥 Video: {os.path.basename(r['video'])}")
        L += ["", "── QC ਰਿਪੋਰਟ ──", r.get("qc",""),
              "", "── Agents ਦੀ ਗੱਲਬਾਤ ──", r.get("agent_log","")]
        self.out_box.append("\n".join(L))
