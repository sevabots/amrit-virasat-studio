# -*- coding: utf-8 -*-
"""
voice_studio_panel.py — 📖 ਆਵਾਜ਼ ਸਟੂਡੀਓ ਟੈਬ (2026-11-22)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
A book, paragraph by paragraph (ElevenLabs Studio's way of working, for Punjabi): chapters on the left, the
chapter's paragraphs in the middle (✅ made · ✏️ changed · ⬜ not made · 🔒 locked), the chosen paragraph on the
right — edit its text, give it a speaker, add a pause, ↻ make just this one, listen, go back to an earlier take.
Below: the cast (speaker → voice) and your pronunciation rules. ▶▶ makes only what is new or changed;
📤 exports chapter MP3s + the whole book as MP3 and M4B (chapter marks), at audiobook loudness.
Engine: engines/voice/voice_studio.py.
"""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QCheckBox, QDoubleSpinBox, QTableWidget,
                               QTableWidgetItem, QTabWidget, QSplitter, QFileDialog, QMessageBox, QHeaderView)

import voice_studio as vs
from ui_kit import JobHost, Player, btn, heading, pick_open, pick_save, reveal

ROOT = Path(os.environ.get("AMRIT_VOICE_STUDIO_HOME", str(Path.home() / "Music" / "Amrit_Voice_Studio")))


def _engines():
    try:
        import media_lab
        return dict(media_lab.TTS_ENGINES)
    except Exception:
        return {"gtts": "Google", "mms_local": "Meta MMS", "gemini": "Gemini", "omnivoice": "OmniVoice"}


class VoiceStudioPanel(QWidget, JobHost):
    MODEL_SCREEN = "voice_studio"

    def __init__(self, parent=None, synth=None, check=None):
        super().__init__(parent)
        self.synth, self.check = synth, (check or vs.check_take)
        self.project = vs.new_project()
        self.path = None
        self.dirty = False
        self.player = Player(self)
        self._loading = False
        self._build()
        self._fill()

    # ── UI ──
    def _build(self):
        L = QVBoxLayout(self)
        L.setContentsMargins(6, 6, 6, 6)
        L.addWidget(heading("📖 ਆਵਾਜ਼ ਸਟੂਡੀਓ · Voice Studio",
                            "ਕਿਤਾਬ ਪੈਰੇ-ਪੈਰੇ: ਇੱਕ ਪੈਰਾ ਠੀਕ ਕਰੋ, ਸਿਰਫ਼ ਉਹੀ ਦੁਬਾਰਾ ਬਣਾਓ, ਪੁਰਾਣਾ take ਵਾਪਸ ਲਿਆਓ, ਆਪਣੇ ਉਚਾਰਨ ਨਿਯਮ"))
        top = QHBoxLayout()
        self.title = QLineEdit()
        self.title.setPlaceholderText("ਕਿਤਾਬ ਦਾ ਨਾਂ · title")
        self.author = QLineEdit()
        self.author.setPlaceholderText("ਲੇਖਕ · author")
        self.engine = QComboBox()
        for k, v in _engines().items():
            self.engine.addItem(v, k)
        self.engine.setToolTip("ਕਥਾਵਾਚਕ ਦੀ ਆਵਾਜ਼ · narrator voice")
        self.voice = QLineEdit()
        self.voice.setPlaceholderText("voice (ਖ਼ਾਲੀ = ਆਮ)")
        self.voice.setMaximumWidth(140)
        self.builtin = QCheckBox("ਗੁਰਮੁਖੀ ਨਿਯਮ")
        self.builtin.setChecked(True)
        self.builtin.setToolTip("Studio ਦੇ ਆਪਣੇ ਉਚਾਰਨ ਨਿਯਮ ਵੀ ਲਾਓ (ਅੰਕ → ਸ਼ਬਦ, ਨੁਕਤੇ ਵਾਲੇ ਸ਼ਬਦ) · the Studio's own Gurmukhi lexicon")
        for w in (self.title, self.author):
            w.editingFinished.connect(self._meta_changed)
        self.engine.currentIndexChanged.connect(self._meta_changed)
        self.voice.editingFinished.connect(self._meta_changed)
        self.builtin.toggled.connect(self._meta_changed)
        top.addWidget(self.title, 2)
        top.addWidget(self.author, 1)
        top.addWidget(QLabel("🗣"))
        top.addWidget(self.engine)
        top.addWidget(self.voice)
        top.addWidget(self.builtin)
        L.addLayout(top)
        r2 = QHBoxLayout()
        r2.addWidget(btn("📄 ਲਿਖਤ ਪਾਓ", tip="ਲਿਖਤ ਫ਼ਾਈਲ (.txt / .md): '# ਅਧਿਆਇ …' = ਅਧਿਆਇ, ਖ਼ਾਲੀ ਸਤਰ = ਨਵਾਂ ਪੈਰਾ, [ਨਾਂ] = ਬੋਲਣ ਵਾਲਾ",
                         slot=self._load_text_file))
        r2.addWidget(btn("📂 ਖੋਲ੍ਹੋ", tip="ਪ੍ਰੋਜੈਕਟ ਖੋਲ੍ਹੋ (.amritbook)", slot=self._open))
        r2.addWidget(btn("💾 ਸੰਭਾਲੋ", "#00aaff", slot=self._save))
        r2.addStretch(1)
        self.make_all_b = btn("▶▶ ਸਭ ਬਣਾਓ", "#F4A848", tip="ਸਿਰਫ਼ ਨਵੇਂ ਅਤੇ ਬਦਲੇ ਪੈਰੇ (🔒 ਅਤੇ ✅ ਨਹੀਂ ਛੇੜੇ ਜਾਂਦੇ) · make what is new or changed",
                              slot=self.make_all)
        self.export_b = btn("📤 ਕਿਤਾਬ ਬਾਹਰ ਕੱਢੋ", "#00e676", tip="ਹਰ ਅਧਿਆਇ MP3 + ਪੂਰੀ ਕਿਤਾਬ MP3 ਅਤੇ M4B (ਅਧਿਆਇ ਨਿਸ਼ਾਨ), −18 LUFS",
                            slot=self._export)
        r2.addWidget(self.make_all_b)
        r2.addWidget(self.export_b)
        L.addLayout(r2)

        sp = QSplitter(Qt.Horizontal)
        self.chapters = QListWidget()
        self.chapters.currentRowChanged.connect(self._chapter_changed)
        self.blocks = QListWidget()
        self.blocks.setWordWrap(True)
        self.blocks.currentRowChanged.connect(self._block_changed)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(4, 0, 0, 0)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("ਪੈਰੇ ਦੀ ਲਿਖਤ · paragraph text")
        self.editor.textChanged.connect(self._text_changed)
        er = QHBoxLayout()
        self.speaker = QComboBox()
        self.speaker.setToolTip("ਕੌਣ ਬੋਲੇ · speaker")
        self.speaker.currentIndexChanged.connect(self._speaker_changed)
        self.lock = QCheckBox("🔒")
        self.lock.setToolTip("ਇਹ ਪੈਰਾ ਬੰਦ — ਦੁਬਾਰਾ ਨਹੀਂ ਬਣੇਗਾ · lock")
        self.lock.toggled.connect(self._lock_changed)
        self.gap = QDoubleSpinBox()
        self.gap.setRange(0, 5)
        self.gap.setSingleStep(0.1)
        self.gap.setSuffix(" s")
        self.gap.setToolTip("ਇਸ ਪੈਰੇ ਮਗਰੋਂ ਚੁੱਪ · silence after this paragraph")
        self.gap.valueChanged.connect(self._gap_changed)
        er.addWidget(self.speaker, 1)
        er.addWidget(self.lock)
        er.addWidget(self.gap)
        er.addWidget(btn("⏸ ਰੁਕੋ", tip="ਕਰਸਰ ਵਾਲੀ ਥਾਂ ਉੱਤੇ [ਰੁਕੋ 1] · insert a pause", slot=self._insert_pause))
        br = QHBoxLayout()
        self.make_b = btn("↻ ਇਹ ਪੈਰਾ ਬਣਾਓ", "#F4A848", slot=self.make_current)
        self.play_b = btn("▶ ਸੁਣੋ", "#00aaff", slot=self.play_current)
        br.addWidget(self.make_b)
        br.addWidget(self.play_b)
        self.qc = QLabel("")
        self.qc.setWordWrap(True)
        self.qc.setStyleSheet("color:#9aa1c2;font-size:11px;")
        self.takes = QListWidget()
        self.takes.setSelectionMode(QListWidget.ExtendedSelection)
        self.takes.setToolTip("ਹਰ ਬਣਾਇਆ take ਰੱਖਿਆ ਜਾਂਦਾ ਹੈ — double-click = ਇਹੀ ਵਰਤੋ · ⌘-click ਨਾਲ ਕਈ ਚੁਣ ਕੇ 🗑 ਮਿਟਾਓ")
        self.takes.itemDoubleClicked.connect(self._take_restore)
        rl.addWidget(self.editor, 3)
        rl.addLayout(er)
        rl.addLayout(br)
        rl.addWidget(self.qc)
        th = QHBoxLayout()
        th.addWidget(QLabel("Takes"))
        th.addStretch()
        th.addWidget(btn("🗑 Take ਮਿਟਾਓ", "#c83748", fg="#fff", tip="ਚੁਣੇ takes ਮਿਟਾਓ · Delete selected takes",
                         slot=self._take_delete))
        rl.addLayout(th)
        rl.addWidget(self.takes, 1)
        sp.addWidget(self.chapters)
        sp.addWidget(self.blocks)
        sp.addWidget(right)
        sp.setSizes([180, 420, 420])
        tabs = QTabWidget()
        tabs.addTab(sp, "📖 ਪੈਰੇ · Paragraphs")
        cast = QWidget()
        cl = QVBoxLayout(cast)
        self.cast = QTableWidget(0, 3)
        self.cast.setHorizontalHeaderLabels(["ਬੋਲਣ ਵਾਲਾ · speaker", "ਆਵਾਜ਼ · engine", "voice"])
        self.cast.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.cast.itemChanged.connect(self._cast_edited)
        cl.addWidget(self.cast)
        cl.addWidget(QLabel("ਲਿਖਤ ਵਿੱਚ ਪੈਰੇ ਦੇ ਸ਼ੁਰੂ [ਨਾਂ] ਲਿਖੋ ਤਾਂ ਉਹ ਇੱਥੇ ਆ ਜਾਂਦਾ ਹੈ · start a paragraph with [Name]"))
        tabs.addTab(cast, "🎭 ਕਲਾਕਾਰ · Cast")
        lexw = QWidget()
        ll = QVBoxLayout(lexw)
        self.lex = QTableWidget(0, 3)
        self.lex.setHorizontalHeaderLabels(["ਸ਼ਬਦ · word", "ਇੰਝ ਬੋਲੋ · say as", "ਪੈਰੇ · paragraphs"])
        self.lex.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.lex.itemChanged.connect(self._lex_edited)
        lr = QHBoxLayout()
        lr.addWidget(btn("➕", tip="ਨਵਾਂ ਨਿਯਮ · new rule", slot=lambda: self.lex_add("", "")))
        lr.addWidget(btn("➖", tip="ਚੁਣਿਆ ਹਟਾਓ · remove", slot=self._lex_remove))
        lr.addWidget(btn("▶ ਸੁਣੋ", "#00aaff", tip="ਚੁਣਿਆ ਨਿਯਮ ਕਥਾਵਾਚਕ ਦੀ ਆਵਾਜ਼ ਵਿੱਚ ਸੁਣੋ · hear the chosen rule",
                         slot=self.lex_preview))
        lr.addWidget(btn("⬇ JSON", tip="ਨਿਯਮ ਫ਼ਾਈਲ ਪਾਓ · import", slot=self._lex_import))
        lr.addWidget(btn("⬆ JSON", tip="ਨਿਯਮ ਫ਼ਾਈਲ ਸੰਭਾਲੋ · export", slot=self._lex_export))
        lr.addStretch(1)
        ll.addWidget(self.lex)
        ll.addLayout(lr)
        ll.addWidget(QLabel("ਉੱਪਰੋਂ ਹੇਠਾਂ, ਪਹਿਲਾ ਮਿਲਦਾ ਨਿਯਮ ਲੱਗਦਾ ਹੈ; ਸਿਰਫ਼ ਪੂਰੇ ਸ਼ਬਦ · top to bottom, first match, whole words"))
        tabs.addTab(lexw, "🔤 ਉਚਾਰਨ · Pronunciation")
        L.addWidget(tabs, 1)
        foot = QHBoxLayout()
        bar, status = self.busy_widgets()
        foot.addWidget(status, 1)
        foot.addWidget(bar)
        L.addLayout(foot)

    # ── filling ──
    def _fill(self):
        self._loading = True
        p = self.project
        self.title.setText(p.get("title", ""))
        self.author.setText(p.get("author", ""))
        self.engine.setCurrentIndex(max(0, self.engine.findData(p["narrator"].get("engine"))))
        self.voice.setText(p["narrator"].get("voice") or "")
        self.builtin.setChecked(p.get("builtin_lexicon", True))
        self.chapters.clear()
        for c in p["chapters"]:
            self.chapters.addItem(c["title"])
        self.speaker.clear()
        self.speaker.addItem("🗣 ਕਥਾਵਾਚਕ · narrator", "")
        for name in p["cast"]:
            self.speaker.addItem(f"🎭 {name}", name)
        self.cast.blockSignals(True)
        self.cast.setRowCount(0)
        for name, v in p["cast"].items():
            r = self.cast.rowCount()
            self.cast.insertRow(r)
            it = QTableWidgetItem(name)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            self.cast.setItem(r, 0, it)
            self.cast.setItem(r, 1, QTableWidgetItem(v.get("engine") or ""))
            self.cast.setItem(r, 2, QTableWidgetItem(v.get("voice") or ""))
        self.cast.blockSignals(False)
        self._fill_lex_only()
        self._loading = False
        if self.chapters.count():
            self.chapters.setCurrentRow(0)
        else:
            self.blocks.clear()

    def _chapter(self):
        i = self.chapters.currentRow()
        return self.project["chapters"][i] if 0 <= i < len(self.project["chapters"]) else None

    def _block(self):
        c = self._chapter()
        i = self.blocks.currentRow()
        return c["blocks"][i] if c and 0 <= i < len(c["blocks"]) else None

    def _row_text(self, b):
        icon = vs.STATUS_ICON[vs.status(self.project, b)]
        sp = f"[{b['speaker']}] " if b.get("speaker") else ""
        t = b["text"].replace("\n", " ")
        return f"{icon} {sp}{t[:140]}{'…' if len(t) > 140 else ''}"

    def _chapter_changed(self, i):
        self.blocks.blockSignals(True)
        self.blocks.clear()
        c = self._chapter()
        for b in (c["blocks"] if c else []):
            self.blocks.addItem(self._row_text(b))
        self.blocks.blockSignals(False)
        if self.blocks.count():
            self.blocks.setCurrentRow(0)

    def _refresh_rows(self):
        c = self._chapter()
        if not c:
            return
        for i, b in enumerate(c["blocks"]):
            if i < self.blocks.count():
                self.blocks.item(i).setText(self._row_text(b))

    def _block_changed(self, i):
        b = self._block()
        self._loading = True
        self.editor.setPlainText(b["text"] if b else "")
        self.speaker.setCurrentIndex(max(0, self.speaker.findData(b.get("speaker", "") if b else "")))
        self.lock.setChecked(bool(b and b.get("locked")))
        self.gap.setValue(float(b.get("pause_after", vs.PARA_GAP)) if b else vs.PARA_GAP)
        self._loading = False
        self._fill_takes()

    def _fill_takes(self):
        self.takes.clear()
        b = self._block()
        if not b:
            self.qc.setText("")
            return
        for i, tk in enumerate(b["takes"]):
            q = tk.get("qc") or {}
            mark = "▶ " if i == b.get("current") else "   "
            warn = " ⚠️" if tk.get("missing") else ""
            it = QListWidgetItem(f"{mark}#{i + 1} · {tk.get('made', '')[-8:]} · {tk.get('engine')} · {tk.get('seconds', 0)} s · "
                                 f"ਜਾਂਚ {q.get('grade', '?')}{warn}")
            it.setData(Qt.UserRole, i)
            self.takes.addItem(it)
        tk = b["takes"][b["current"]] if b.get("current") is not None and b["takes"] else None
        if tk:
            q = tk.get("qc") or {}
            said = f"\nਬੋਲਿਆ ਗਿਆ · spoken as: {tk['said'][:200]}" if tk.get("said") else ""
            self.qc.setText(f"ਜਾਂਚ · check: {q.get('grade', '?')} {', '.join(q.get('problems', [])[:3])}{said}")
        else:
            self.qc.setText("⬜ ਹਾਲੇ ਨਹੀਂ ਬਣਿਆ · not made yet")

    # ── edits ──
    def _touch(self):
        self.dirty = True
        self._refresh_rows()

    def _meta_changed(self, *_):
        if self._loading:
            return
        p = self.project
        p["title"], p["author"] = self.title.text().strip() or p["title"], self.author.text().strip()
        p["narrator"] = {"engine": self.engine.currentData(), "voice": self.voice.text().strip() or None}
        p["builtin_lexicon"] = self.builtin.isChecked()
        self._touch()

    def _text_changed(self):
        if self._loading:
            return
        b = self._block()
        if b is not None:
            b["text"] = self.editor.toPlainText().strip()
            self._touch()

    def _speaker_changed(self, _i):
        if self._loading:
            return
        b = self._block()
        if b is not None:
            b["speaker"] = self.speaker.currentData() or ""
            self._touch()

    def _lock_changed(self, v):
        if not self._loading and self._block() is not None:
            self._block()["locked"] = bool(v)
            self._touch()

    def _gap_changed(self, v):
        if not self._loading and self._block() is not None:
            self._block()["pause_after"] = float(v)
            self.dirty = True

    def _insert_pause(self):
        try:
            from i18n import t
        except Exception:
            def t(x):
                return x
        self.editor.insertPlainText(t(" [ਰੁਕੋ 1] "))   # English screen: [pause 1] — both are understood

    def _cast_edited(self, it):
        name = self.cast.item(it.row(), 0).text()
        eng = (self.cast.item(it.row(), 1).text() if self.cast.item(it.row(), 1) else "").strip()
        voice = (self.cast.item(it.row(), 2).text() if self.cast.item(it.row(), 2) else "").strip()
        self.project["cast"][name] = {"engine": eng or self.project["narrator"]["engine"], "voice": voice or None}
        self._touch()

    def lex_add(self, word, say):
        self.project.setdefault("lexicon", []).append({"word": word, "say": say})
        self._fill_lex_only()
        self._touch()

    def _fill_lex_only(self):
        self.lex.blockSignals(True)
        self.lex.setRowCount(0)
        for rule in self.project.get("lexicon", []):
            r = self.lex.rowCount()
            self.lex.insertRow(r)
            self.lex.setItem(r, 0, QTableWidgetItem(rule.get("word", "")))
            self.lex.setItem(r, 1, QTableWidgetItem(rule.get("say", "")))
            n = QTableWidgetItem(str(len(vs.rule_hits(self.project, rule.get("word", "")))))
            n.setFlags(n.flags() & ~Qt.ItemIsEditable)
            n.setToolTip("ਕਿੰਨੇ ਪੈਰਿਆਂ ਵਿੱਚ ਇਹ ਸ਼ਬਦ ਹੈ — ਨਿਯਮ ਬਦਲੋ ਤਾਂ ਸਿਰਫ਼ ਇਹੀ ✏️ ਹੁੰਦੇ ਹਨ · paragraphs this rule changes")
            self.lex.setItem(r, 2, n)
        self.lex.blockSignals(False)

    def lex_preview(self, row=None):
        r = self.lex.currentRow() if row is None else row
        rules = self.project.get("lexicon", [])
        if not 0 <= r < len(rules):
            self.status.setText("🔤 ਪਹਿਲਾਂ ਕੋਈ ਨਿਯਮ ਚੁਣੋ · choose a rule")
            return

        def done(path):
            self.last_preview = path
            self.player.play(path)
            self.status.setText(f"▶ {rules[r].get('say') or rules[r].get('word')}")
        self.run_job(vs.preview_rule, self.project, dict(rules[r]), str(self._folder() / "previews"), self.synth,
                     on_done=done, busy="🔤 ਸੁਣਾਉਣ ਲਈ ਬਣ ਰਿਹਾ ਹੈ… · making a preview")

    def _lex_edited(self, it):
        rules = []
        for r in range(self.lex.rowCount()):
            w = self.lex.item(r, 0).text().strip() if self.lex.item(r, 0) else ""
            s = self.lex.item(r, 1).text().strip() if self.lex.item(r, 1) else ""
            rules.append({"word": w, "say": s})
        self.project["lexicon"] = rules
        self._touch()
        QTimer.singleShot(0, self._fill_lex_only)          # paragraph counts follow the edited word

    def _lex_remove(self):
        r = self.lex.currentRow()
        if 0 <= r < len(self.project.get("lexicon", [])):
            self.project["lexicon"].pop(r)
            self._fill_lex_only()
            self._touch()

    def _lex_import(self):
        p = pick_open(self, "ਉਚਾਰਨ ਨਿਯਮ (JSON)", "any")
        if p:
            n = vs.lexicon_import(self.project, p)
            self._fill_lex_only()
            self._touch()
            self.status.setText(f"🔤 {n} ਨਿਯਮ ਪੜ੍ਹੇ · rules read")

    def _lex_export(self):
        p = pick_save(self, "ਉਚਾਰਨ ਨਿਯਮ", str(ROOT / "pronunciation.json"), "JSON (*.json)")
        if p:
            vs.lexicon_export(self.project, p)

    # ── making ──
    def _folder(self):
        base = Path(self.path).stem if self.path else (self.project.get("title") or "book")
        return (Path(self.path).parent if self.path else ROOT) / f"{base}_takes"

    def make_current(self):
        b = self._block()
        if b is None:
            return
        if b.get("locked"):
            self.status.setText("🔒 ਇਹ ਪੈਰਾ ਬੰਦ ਹੈ · locked")
            return

        def done(r):
            self.dirty = True
            self._refresh_rows()
            self._fill_takes()
            rules = f" · 🔤 {', '.join(u[0] for u in r['used_rules'])}" if r["used_rules"] else ""
            if r["ok"]:
                self.status.setText(f"✅ ਪੈਰਾ ਬਣਿਆ · ਕੋਸ਼ਿਸ਼ਾਂ: {r['tries']}{rules}")
            else:
                self.status.setText(f"⚠️ ਪੈਰਾ ਬਣਿਆ ਪਰ ਜਾਂਚ ਵਿੱਚ ਕਮੀ — ਸੁਣ ਕੇ ਵੇਖੋ · ਕੋਸ਼ਿਸ਼ਾਂ: {r['tries']}{rules}")
        self.run_job(vs.make_block, self.project, b["id"], str(self._folder()), self.synth, check=self.check,
                     on_done=done, busy="🗣 ਪੈਰਾ ਬਣ ਰਿਹਾ ਹੈ… · making the paragraph")

    def make_all(self):
        def work(progress=None):
            todo = [b for c in self.project["chapters"] for b in c["blocks"]
                    if not b.get("locked") and vs.status(self.project, b) in ("new", "changed")]
            bad = []
            for i, b in enumerate(todo):
                if progress:
                    progress(int(100 * i / max(1, len(todo))), f"🗣 {i + 1}/{len(todo)}")
                r = vs.make_block(self.project, b["id"], str(self._folder()), self.synth, check=self.check)
                if not r["ok"]:
                    bad.append(b["id"])
            return {"made": len(todo), "bad": bad}

        def done(r):
            self.dirty = True
            self._refresh_rows()
            self._fill_takes()
            if r["bad"]:
                self.status.setText(f"✅ {r['made']} ਪੈਰੇ ਬਣੇ · ⚠️ {len(r['bad'])} ਦੀ ਜਾਂਚ ਵਿੱਚ ਕਮੀ")
            else:
                self.status.setText(f"✅ {r['made']} ਪੈਰੇ ਬਣੇ")
        self.run_job(work, on_done=done, busy="▶▶ ਪੈਰੇ ਬਣ ਰਹੇ ਹਨ… · making paragraphs")

    def play_current(self):
        b = self._block()
        if b and b.get("current") is not None and b["takes"]:
            self.player.play(b["takes"][b["current"]]["file"])

    def _take_restore(self, it):
        b = self._block()
        if b is None:
            return
        vs.restore_take(self.project, b["id"], it.data(Qt.UserRole))
        self.dirty = True
        self._refresh_rows()
        self._fill_takes()
        self.player.play(b["takes"][b["current"]]["file"])

    def _take_delete(self):
        b = self._block()
        if b is None:
            return
        idxs = sorted({it.data(Qt.UserRole) for it in self.takes.selectedItems() if it.data(Qt.UserRole) is not None},
                      reverse=True)
        if not idxs:
            self.status.setText("ਪਹਿਲਾਂ ਕੋਈ Take ਚੁਣੋ")
            return
        ans = QMessageBox.question(self, "🗑 Take ਮਿਟਾਓ", f"ਕੀ {len(idxs)} ਚੁਣੇ take ਮਿਟਾਉਣੇ ਹਨ?",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        self.player.stop()
        for idx in idxs:
            vs.delete_take(self.project, b["id"], idx, remove_file=True)
        self.dirty = True
        self._refresh_rows()
        self._fill_takes()
        self.status.setText(f"🗑 {len(idxs)} take ਮਿਟਾ ਦਿੱਤੇ")

    # ── files ──
    def load_text(self, text, title="ਨਵੀਂ ਕਿਤਾਬ"):
        self.project = vs.from_text(text, title, "", self.engine.currentData() or "gtts", self.voice.text().strip() or None)
        self.path, self.dirty = None, True
        self._fill()

    def _load_text_file(self):
        p = pick_open(self, "ਲਿਖਤ (.txt / .md)", "text")
        if p:
            self.load_text(Path(p).read_text(encoding="utf-8", errors="ignore"), Path(p).stem)

    def _save(self):
        p = self.path or pick_save(self, "ਸੰਭਾਲੋ", str(ROOT / ((self.project.get("title") or "book") + vs.EXT)),
                                   f"Voice Studio (*{vs.EXT})")
        if p:
            self.path = vs.save(self.project, p)
            self.dirty = False
            self.status.setText(f"💾 {Path(self.path).name}")

    def _open(self):
        p, _ = QFileDialog.getOpenFileName(self, "ਖੋਲ੍ਹੋ", str(ROOT), f"Voice Studio (*{vs.EXT})")
        if p:
            self.project = vs.load(p)
            self.path, self.dirty = p, False
            self._fill()

    def _export(self):
        d = QFileDialog.getExistingDirectory(self, "ਕਿੱਥੇ?", str(ROOT))
        if d:
            self.export_to(os.path.join(d, (self.project.get("title") or "book")))

    def export_to(self, d):
        def done(r):
            self.status.setText(f"✅ {len(r['chapters'])} ਅਧਿਆਇ + MP3 + M4B · {r['seconds']} s → {d}")
            self.exported = r
        self.run_job(vs.export, self.project, d, on_done=done, busy="📤 ਕਿਤਾਬ ਬਣ ਰਹੀ ਹੈ… · exporting")

    def shutdown(self):
        try:
            self.player.stop()
        except Exception:
            pass
