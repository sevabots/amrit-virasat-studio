"""
brain_panel.py — Amrit Music Brain Panel (PySide6)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Studio ਵਿੱਚ add ਕਰੋ:
  from brain_panel import BrainPanel
  self.brain_panel = BrainPanel()
  self.brain_panel.beat_ready.connect(self._apply_clone)
  tabs.addTab(self.brain_panel, "🧠 Brain")
"""

import os
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QProgressBar,
                               QTextEdit, QComboBox, QFileDialog, QGroupBox, QListWidget, QListWidgetItem,
                               QLineEdit, QSplitter, QFrame)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor


# ═══ Worker Threads ═══════════════════════════════════════════
class LearnWorker(QThread):
    progress = Signal(int, str)
    done     = Signal(str, str)   # uid, title

    def __init__(self, brain, filepath, tags):
        super().__init__()
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
        self.brain = brain; self.filepath = filepath; self.tags = tags

    def run(self):
        try:
            uid = self.brain.learn_song(
                self.filepath, tags=self.tags,
                progress_cb=self.progress.emit)
            if isinstance(uid, dict) and "error" in uid:
                self.done.emit("", uid["error"])
            else:
                title = os.path.splitext(
                    os.path.basename(self.filepath))[0]
                self.done.emit(uid, title)
        except Exception as e:
            self.done.emit("", str(e))


class BatchLearnWorker(QThread):
    progress = Signal(int, str)
    done     = Signal(int)   # total learned

    def __init__(self, brain, filepaths, tags):
        super().__init__()
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
        self.brain = brain; self.filepaths = filepaths; self.tags = tags

    def run(self):
        n = len(self.filepaths); learned = 0
        for i, fp in enumerate(self.filepaths):
            pct = int(i / n * 100)
            name = os.path.basename(fp)
            self.progress.emit(pct, f"({i+1}/{n}) {name}")
            try:
                uid = self.brain.learn_song(fp, tags=self.tags)
                if not (isinstance(uid, dict) and "error" in uid):
                    learned += 1
            except Exception as e:
                print(f"[Batch] {fp}: {e}")
        self.done.emit(learned)


# ═══ Song List Item ════════════════════════════════════════════
class SongItem(QListWidgetItem):
    def __init__(self, record_dict):
        self.record = record_dict
        title = record_dict.get("title","?")
        bpm   = record_dict.get("bpm","?")
        taal  = record_dict.get("taal","?")
        raag  = record_dict.get("raag","?")
        genre = record_dict.get("genre","?")
        super().__init__(
            f"🎵 {title}\n"
            f"   BPM:{bpm}  {taal}  {raag}  [{genre}]"
        )
        self.setToolTip(
            f"Title: {title}\nBPM: {bpm}\n"
            f"Taal: {taal}\nRaag: {raag}\nGenre: {genre}\n"
            f"Added: {record_dict.get('added_at','')}"
        )


# ═══ MAIN BRAIN PANEL ══════════════════════════════════════════
class BrainPanel(QWidget):
    """
    Amrit Music Brain GUI Panel.
    Emits beat_ready(dict) → connect to studio's _apply_clone.
    """
    beat_ready = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.brain   = None
        self.workers = []
        self._init_brain()
        self._build()
        self._refresh_list()

    def _init_brain(self):
        try:
            from amrit_music_brain import MusicBrain
            self.brain = MusicBrain()
        except ImportError:
            print("[BrainPanel] amrit_music_brain.py not found")

    def _build(self):
        l = QVBoxLayout(self)
        l.setContentsMargins(6,6,6,6); l.setSpacing(5)

        # ── Top: upload ──────────────────────────────────────
        ug = QGroupBox("📥 ਗੀਤ ਸਿਖਾਓ (Upload & Learn)")
        ul = QVBoxLayout(ug)

        # Tags input
        tr = QHBoxLayout()
        tr.addWidget(QLabel("Tags:"))
        self.tags_inp = QLineEdit()
        self.tags_inp.setPlaceholderText("bhangra, punjabi, sufi ...")
        tr.addWidget(self.tags_inp)
        ul.addLayout(tr)

        # Buttons
        br = QHBoxLayout()
        one_btn = QPushButton("📂 ਇੱਕ ਗੀਤ")
        one_btn.setStyleSheet(
            "border-color:#00ff88;color:#00ff88;padding:5px;border-radius:4px;")
        one_btn.clicked.connect(self._upload_one)
        br.addWidget(one_btn)

        many_btn = QPushButton("📁 ਕਈ ਗੀਤ (Batch)")
        many_btn.setStyleSheet(
            "border-color:#00aaff;color:#00aaff;padding:5px;border-radius:4px;")
        many_btn.clicked.connect(self._upload_batch)
        br.addWidget(many_btn)
        ul.addLayout(br)

        # Progress
        self.learn_prog = QProgressBar()
        self.learn_prog.setVisible(False)
        ul.addWidget(self.learn_prog)
        self.learn_status = QLabel("ਗੀਤ upload ਕਰੋ — Brain ਸਿੱਖੇਗਾ")
        self.learn_status.setStyleSheet("color:#555570;font-size:10px;")
        self.learn_status.setWordWrap(True)
        ul.addWidget(self.learn_status)
        l.addWidget(ug)

        # ── Middle: song list + filter ────────────────────────
        sg = QGroupBox("🧠 ਸਿੱਖੇ ਗੀਤ (Learned Songs)")
        sl = QVBoxLayout(sg)

        # Filter row
        fr = QHBoxLayout()
        self.filter_genre = QComboBox()
        self.filter_genre.addItems(
            ["ਸਭ","bhangra","classical","sufi","folk","hiphop","pop"])
        self.filter_genre.currentTextChanged.connect(self._refresh_list)
        fr.addWidget(QLabel("Genre:"))
        fr.addWidget(self.filter_genre)

        self.search_inp = QLineEdit()
        self.search_inp.setPlaceholderText("ਸੱਚ ਕਰੋ...")
        self.search_inp.textChanged.connect(self._refresh_list)
        fr.addWidget(self.search_inp)
        sl.addLayout(fr)

        # Stats label
        self.stats_lbl = QLabel("0 songs")
        self.stats_lbl.setStyleSheet("color:#00aaff;font-size:10px;")
        sl.addWidget(self.stats_lbl)

        # Song list
        self.song_list = QListWidget()
        self.song_list.setStyleSheet(
            "background:#080810;font-size:10px;border:1px solid #1e1e2e;"
            "border-radius:4px;")
        self.song_list.setSelectionMode(QListWidget.SingleSelection)
        self.song_list.itemDoubleClicked.connect(self._play_selected)
        sl.addWidget(self.song_list, 1)

        # Song action buttons
        act = QHBoxLayout()
        pb = QPushButton("▶ Beat ਵਰਤੋ")
        pb.setStyleSheet(
            "background:#ff3366;color:#fff;font-weight:bold;"
            "border-radius:4px;padding:5px;")
        pb.clicked.connect(self._play_selected)
        act.addWidget(pb)

        sim_btn = QPushButton("🔀 Similar")
        sim_btn.setStyleSheet(
            "border-color:#ffcc00;color:#ffcc00;border-radius:4px;padding:5px;")
        sim_btn.clicked.connect(self._play_similar)
        act.addWidget(sim_btn)

        del_btn = QPushButton("🗑")
        del_btn.setFixedWidth(32)
        del_btn.clicked.connect(self._delete_selected)
        act.addWidget(del_btn)
        sl.addLayout(act)
        l.addWidget(sg, 1)

        # ── Bottom: intelligent generate ─────────────────────
        gg = QGroupBox("⚡ Intelligent Generate")
        gl = QVBoxLayout(gg)

        gen_row = QHBoxLayout()
        gen_row.addWidget(QLabel("Genre:"))
        self.gen_genre = QComboBox()
        self.gen_genre.addItems(
            ["random","bhangra","classical","sufi","folk","hiphop","pop"])
        gen_row.addWidget(self.gen_genre)

        gen_row.addWidget(QLabel("Taal:"))
        self.gen_taal = QComboBox()
        self.gen_taal.addItems(
            ["Any","Keharwa","Teentaal","Bhangra8","Rupak","Dadra","Jhaptal"])
        gen_row.addWidget(self.gen_taal)
        gl.addLayout(gen_row)

        gen_btns = QHBoxLayout()
        gb = QPushButton("🎲 Brain ਤੋਂ Generate")
        gb.setStyleSheet(
            "background:#aa44ff;color:#fff;font-weight:bold;"
            "border-radius:4px;padding:6px;")
        gb.clicked.connect(self._gen_from_brain)
        gen_btns.addWidget(gb)

        blend_btn = QPushButton("🔀 2 ਗੀਤ Blend")
        blend_btn.setStyleSheet(
            "border-color:#ff8800;color:#ff8800;border-radius:4px;padding:6px;")
        blend_btn.clicked.connect(self._blend_two)
        gen_btns.addWidget(blend_btn)
        gl.addLayout(gen_btns)

        # Info display
        self.info_box = QTextEdit()
        self.info_box.setReadOnly(True); self.info_box.setFixedHeight(80)
        self.info_box.setStyleSheet(
            "background:#080810;font-size:9px;font-family:'Courier New';"
            "border:1px solid #1e1e2e;border-radius:4px;")
        gl.addWidget(self.info_box)
        l.addWidget(gg)

    # ═══ UPLOAD ════════════════════════════════════════════════
    def _get_tags(self):
        return [t.strip() for t in self.tags_inp.text().split(",") if t.strip()]

    def _upload_one(self):
        if not self.brain: self._show_error(); return
        path, _ = QFileDialog.getOpenFileName(
            self, "ਗੀਤ ਚੁਣੋ", "",
            "Audio (*.wav *.mp3 *.ogg *.flac *.m4a)")
        if not path: return
        self._start_learning([path])

    def _upload_batch(self):
        if not self.brain: self._show_error(); return
        paths, _ = QFileDialog.getOpenFileNames(
            self, "ਕਈ ਗੀਤ ਚੁਣੋ", "",
            "Audio (*.wav *.mp3 *.ogg *.flac *.m4a)")
        if not paths: return
        self._start_learning(paths)

    def _start_learning(self, paths):
        tags = self._get_tags()
        self.learn_prog.setVisible(True); self.learn_prog.setValue(0)
        self.learn_status.setText(f"⏳ {len(paths)} ਗੀਤ ਸਿੱਖ ਰਿਹਾ ਹਾਂ...")

        if len(paths) == 1:
            w = LearnWorker(self.brain, paths[0], tags)
            w.progress.connect(self.learn_prog.setValue)
            w.progress.connect(lambda _,s: self.learn_status.setText(s))
            w.done.connect(self._on_learn_done)
            self.workers.append(w); w.start()
        else:
            w = BatchLearnWorker(self.brain, paths, tags)
            w.progress.connect(self.learn_prog.setValue)
            w.progress.connect(lambda _,s: self.learn_status.setText(s))
            w.done.connect(self._on_batch_done)
            self.workers.append(w); w.start()

    def _on_learn_done(self, uid, title_or_error):
        self.learn_prog.setVisible(False)
        if uid:
            self.learn_status.setText(f"✅ ਸਿੱਖ ਲਿਆ: {title_or_error}")
            self._refresh_list()
            self._update_stats()
        else:
            self.learn_status.setText(f"❌ {title_or_error}")

    def _on_batch_done(self, n):
        self.learn_prog.setVisible(False)
        self.learn_status.setText(f"✅ {n} ਗੀਤ ਸਿੱਖ ਲਏ!")
        self._refresh_list()
        self._update_stats()

    # ═══ LIST ══════════════════════════════════════════════════
    def _refresh_list(self):
        if not self.brain: return
        genre = self.filter_genre.currentText()
        query = self.search_inp.text().strip()

        genre_filter = None if genre == "ਸਭ" else genre
        songs = self.brain.search(query=query, genre=genre_filter)

        self.song_list.clear()
        for s in sorted(songs, key=lambda x: x.get("added_at",""), reverse=True):
            item = SongItem(s)
            self.song_list.addItem(item)

        self._update_stats()

    def _update_stats(self):
        if not self.brain: return
        st = self.brain.stats()
        self.stats_lbl.setText(
            f"🧠 {st['total_songs']} songs | "
            f"Avg BPM:{st['bpm_avg']} | "
            f"Genres:{len(st['genres'])}")

    # ═══ PLAY / USE ════════════════════════════════════════════
    def _get_selected_record(self):
        items = self.song_list.selectedItems()
        if not items: return None
        return items[0].record if isinstance(items[0], SongItem) else None

    def _play_selected(self, *_):
        if not self.brain: return
        rec = self._get_selected_record()
        if not rec: return
        beat = self.brain._record_to_studio(rec)
        self._emit_beat(beat)

    def _play_similar(self):
        if not self.brain: return
        rec = self._get_selected_record()
        if not rec: return
        beat = self.brain.get_similar_beat(rec["uid"])
        self._emit_beat(beat)

    def _delete_selected(self):
        if not self.brain: return
        rec = self._get_selected_record()
        if not rec: return
        self.brain.delete_song(rec["uid"])
        self._refresh_list()
        self.learn_status.setText(f"🗑 Deleted: {rec.get('title','?')}")

    def _gen_from_brain(self):
        if not self.brain: return
        genre = self.gen_genre.currentText()
        taal  = self.gen_taal.currentText()
        beat  = self.brain.get_beat(
            genre = None if genre == "random" else genre,
            taal  = None if taal  == "Any"    else taal,
        )
        self._emit_beat(beat)

    def _blend_two(self):
        if not self.brain: return
        songs = self.brain.list_songs()
        if len(songs) < 2:
            self.learn_status.setText("⚠️ ਘੱਟੋ ਘੱਟ 2 ਗੀਤ ਚਾਹੀਦੇ ਹਨ")
            return
        import random as rnd
        s1, s2 = rnd.sample(songs, 2)
        beat = self.brain.generate_blend(s1["uid"], s2["uid"])
        self._emit_beat(beat)

    def _emit_beat(self, beat):
        if not beat: return
        # Show info
        lines = [
            f"Title:  {beat.get('title','')}",
            f"BPM:    {beat.get('bpm','')}",
            f"Taal:   {beat.get('taal','')}",
            f"Raag:   {beat.get('raag','')}",
            f"Genre:  {beat.get('genre','')}",
            f"Instruments: {', '.join(beat.get('active_instruments',[])[:6])}",
        ]
        self.info_box.setPlainText("\n".join(lines))
        self.beat_ready.emit(beat)

    def _show_error(self):
        self.learn_status.setText(
            "❌ amrit_music_brain.py not found\n"
            "pip install librosa soundfile")
