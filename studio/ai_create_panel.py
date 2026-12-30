# -*- coding: utf-8 -*-
"""
ai_create_panel.py — ✨ Create with AI · AI ਨਾਲ ਬਣਾਓ (Media Lab sub-tab)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Words (+ an optional picture) → a picture or a short video, with whichever image/video models the user
set up in ⚙️ Brains & Models: a local program, their own plug-in, or a cloud API with their own key
(Nano Banana, Gemini Omni, OpenAI images, …). Every file gets a record of its prompt and model beside it.
Engine: engines/brain/model_hub.py
"""
import json
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QRadioButton, QVBoxLayout, QWidget)

import model_hub as hub
from drop_router import Action, copy_files, drag_out
from ui_kit import DropZone, JobHost, btn, heading, open_path, reveal, toggle_select_all, trash_paths

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
VID_EXT = (".mp4", ".mov", ".webm")


class AICreatePanel(QWidget, JobHost):
    MODEL_SCREEN = "ai_create"
    send_image_to_share = Signal(str)
    send_video_to_editor = Signal(str)
    NO_INPUT = "🖼 Starting picture (optional) · ਸ਼ੁਰੂਆਤੀ ਤਸਵੀਰ (ਵਿਕਲਪਿਕ)"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.input_image = None
        L = QVBoxLayout(self)
        L.addWidget(heading("✨ Create with AI · AI ਨਾਲ ਬਣਾਓ",
                            "words → picture or short video, with your models in ⚙️ Brains &amp; Models"))
        top = QHBoxLayout()
        self.order = QLabel()
        self.order.setWordWrap(True)
        self.order.setStyleSheet("color:#9aa1c2;font-size:11px;")
        top.addWidget(self.order, 1)
        try:                                            # 🧠 ਇਸ ਸਕ੍ਰੀਨ ਦੇ models (2026-11-22)
            from model_picker import ModelPicker
            self.pick_img = ModelPicker("ai_create", "image", "🖼")
            self.pick_vid = ModelPicker("ai_create", "video", "🎬")
            top.addWidget(self.pick_img)
            top.addWidget(self.pick_vid)
        except Exception:
            self.pick_img = self.pick_vid = None
        top.addWidget(btn("⚙️ Brains && Models", None, slot=self._settings))
        L.addLayout(top)

        kind = QHBoxLayout()
        self.k_img = QRadioButton("🖼 Picture · ਤਸਵੀਰ")
        self.k_vid = QRadioButton("🎬 Video · ਵੀਡੀਓ")
        self.k_img.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.k_img)
        grp.addButton(self.k_vid)
        self.k_img.toggled.connect(self._kind_changed)
        kind.addWidget(self.k_img)
        kind.addWidget(self.k_vid)
        kind.addStretch()
        L.addLayout(kind)

        self.prompt = QPlainTextEdit()
        self.prompt.setPlaceholderText("Describe it · ਲਿਖੋ ਕੀ ਬਣਾਉਣਾ ਹੈ — e.g. 'An old gramophone playing in a village "
                                       "courtyard at dusk, warm light, Punjab 1960s'")
        self.prompt.setFixedHeight(90)
        L.addWidget(self.prompt)

        row = QHBoxLayout()
        self.aspect = QComboBox()
        self.size = QComboBox()
        self.local_only = QCheckBox("🔒 only models on this computer")
        row.addWidget(QLabel("Shape:"))
        row.addWidget(self.aspect)
        row.addWidget(QLabel("Size:"))
        row.addWidget(self.size)
        row.addWidget(self.local_only)
        row.addStretch()
        L.addLayout(row)

        self.drop = DropZone(self.NO_INPUT, "image")
        self.drop.setToolTip("To change a picture, or to start a video from it · ਤਸਵੀਰ ਬਦਲਣ ਜਾਂ ਉਸ ਤੋਂ ਵੀਡੀਓ ਸ਼ੁਰੂ ਕਰਨ ਲਈ")
        self.drop.drop_label = "✨ AI ਲਈ ਸ਼ੁਰੂਆਤੀ ਤਸਵੀਰ · starting picture for AI"
        self.drop.files.connect(lambda fs: self.set_input(fs[0]))
        drow = QHBoxLayout()
        drow.addWidget(self.drop, 1)
        drow.addWidget(btn("✖", None, tip="No starting picture · ਤਸਵੀਰ ਹਟਾਓ", slot=lambda: self.set_input(None)))
        L.addLayout(drow)

        self.go = btn("✨ Make it · ਬਣਾਓ", "#F4A848", slot=self._make)
        L.addWidget(self.go)
        note = QLabel("Cloud models can cost money and send your words/picture to that company; local ones don't. "
                      "Each file gets a .json record (prompt, model, 'AI generated') — please say it is AI-made when "
                      "you share it, especially beside real heritage recordings.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#8a8fb0;font-size:11px;")
        L.addWidget(note)

        self.out = QListWidget()
        self.out.setSelectionMode(QListWidget.ExtendedSelection)
        self.out.setToolTip("double-click = open · ⌘-click / Shift-click = multi-select · drag out to Finder")
        self.out.itemDoubleClicked.connect(lambda it: open_path(it.data(Qt.UserRole)))
        drag_out(self.out, lambda pos: (self.out.itemAt(pos).data(Qt.UserRole) if self.out.itemAt(pos) else None))
        L.addWidget(self.out, 1)
        act = QHBoxLayout()
        act.addWidget(btn("▶ Open", None, slot=lambda: self._sel(open_path)))
        act.addWidget(btn("📂", None, tip="Show in Finder", slot=lambda: self._sel(reveal)))
        act.addWidget(btn("📋", None, tip="Copy the file — then ⌘V in Finder / WhatsApp",
                          slot=lambda: self._sel(lambda p: copy_files([p]))))
        act.addWidget(btn("📤 Use as cover", None, tip="Share tab: use this picture",
                          slot=lambda: self._sel(self.send_image_to_share.emit, IMG_EXT)))
        act.addWidget(btn("🎬 Video Editor", None, slot=lambda: self._sel(self.send_video_to_editor.emit, VID_EXT)))
        act.addWidget(btn("📝 Prompt", None, tip="Show the prompt and model that made it", slot=self._show_record))
        act.addWidget(btn("☑ ਸਭ", None, tip="Select / Clear all", slot=lambda: toggle_select_all(self.out)))
        act.addWidget(btn("🗑 ਮਿਟਾਓ", "#c83748", fg="#fff", tip="Move selected to Trash", slot=self._delete_selected))
        act.addStretch()
        L.addLayout(act)
        bar, status = self.busy_widgets()
        L.addWidget(bar)
        L.addWidget(status)
        self._kind_changed()
        self.refresh()

    # ── state ──
    def task(self):
        return "image" if self.k_img.isChecked() else "video"

    def _kind_changed(self, *_):
        img = self.task() == "image"
        self.aspect.clear()
        self.size.clear()
        if img:
            for a in ("1:1", "16:9", "9:16", "4:5", "3:2", "2:3"):
                self.aspect.addItem(a)
            for s in ("auto", "1K", "2K", "4K"):
                self.size.addItem(s)
        else:
            for a in ("16:9", "9:16"):
                self.aspect.addItem(a)
            for s in ("720p", "1080p"):
                self.size.addItem(s)
        self._show_order()

    def _show_order(self):
        parts = []
        for t in ("image", "video"):
            names = [c["name"] for c in hub.route(t)]
            parts.append(f"{hub.TASK_LABEL[t]}: " + (" → ".join(names) if names else "none set up yet"))
        self.order.setText(" · ".join(parts))

    def refresh(self):
        """Show earlier creations (newest first)."""
        self._show_order()
        self.out.clear()
        if not hub.OUT_DIR.is_dir():
            return
        files = [p for p in hub.OUT_DIR.iterdir() if p.suffix.lower() in IMG_EXT + VID_EXT]
        for p in sorted(files, key=lambda x: x.stat().st_mtime, reverse=True)[:200]:
            self._add(str(p), insert=False)

    def _add(self, path, insert=True, who=""):
        it = QListWidgetItem(("🖼 " if path.lower().endswith(IMG_EXT) else "🎬 ") + os.path.basename(path)
                             + (f"   · {who}" if who else ""))
        it.setData(Qt.UserRole, path)
        if insert:
            self.out.insertItem(0, it)
            self.out.setCurrentRow(0)
        else:
            self.out.addItem(it)

    def set_input(self, path):
        self.input_image = path
        self.drop.lbl.setText(f"🖼 {os.path.basename(path)}" if path else self.NO_INPUT)

    def _sel(self, fn, exts=None):
        it = self.out.currentItem()
        p = it.data(Qt.UserRole) if it else None
        if not p:
            self.status.setText("Pick a file in the list first · ਪਹਿਲਾਂ ਸੂਚੀ ਵਿੱਚੋਂ ਫਾਈਲ ਚੁਣੋ")
            return
        if exts and not p.lower().endswith(exts):
            self.status.setText("That button is for a " + ("picture" if exts == IMG_EXT else "video"))
            return
        fn(p)

    def _delete_selected(self):
        paths = [it.data(Qt.UserRole) for it in self.out.selectedItems() if it.data(Qt.UserRole)]
        if not paths:
            self.status.setText("ਪਹਿਲਾਂ ਸੂਚੀ ਵਿੱਚੋਂ ਫਾਈਲ ਚੁਣੋ")
            return
        deleted = trash_paths(self, paths, extra_sidecars=True)
        if deleted:
            self.status.setText(f"🗑 {len(deleted)} ਫਾਈਲਾਂ Trash ਵਿੱਚ ਭੇਜ ਦਿੱਤੀਆਂ")
            self.refresh()

    def _show_record(self):
        it = self.out.currentItem()
        if not it:
            return
        rec = it.data(Qt.UserRole) + ".json"
        try:
            d = json.loads(open(rec, encoding="utf-8").read())
            self.status.setText(f"📝 {d.get('connection')} · {d.get('model')} · {d.get('made')}\n{d.get('prompt')}")
        except Exception:
            self.status.setText("no record for this file")

    def _settings(self):
        from models_dialog import open_models_dialog
        dlg = open_models_dialog(self.window())
        dlg.finished.connect(lambda *_: self._show_order())

    def showEvent(self, e):
        self._show_order()                     # settings may have changed while another tab was open
        super().showEvent(e)

    # ── make ──
    def _make(self):
        prompt = self.prompt.toPlainText().strip()
        if not prompt:
            self.status.setText("Write what to make first · ਪਹਿਲਾਂ ਲਿਖੋ ਕੀ ਬਣਾਉਣਾ ਹੈ")
            return
        task = self.task()
        if not hub.has(task, private=self.local_only.isChecked()):
            self.status.setText("❌ " + hub._no_model_msg(task))
            self._settings()
            return

        def done(r):
            self._add(r["path"], who=f"{r['backend']} · {r['seconds']} s")
            self.status.setText(f"✅ {os.path.basename(r['path'])} — {r['backend']} ({r['seconds']} s)")

        size = self.size.currentText()
        if task == "image":
            self.run_job(hub.make_image, prompt, None, self.aspect.currentText(), None if size == "auto" else size,
                         [self.input_image] if self.input_image else None, self.local_only.isChecked(),
                         on_done=done, busy="✨ making the picture · ਤਸਵੀਰ ਬਣ ਰਹੀ ਹੈ…")
        else:
            self.run_job(hub.make_video, prompt, None, self.aspect.currentText(), size, None, self.input_image,
                         self.local_only.isChecked(), on_done=done,
                         busy="✨ making the video (can take minutes) · ਵੀਡੀਓ ਬਣ ਰਹੀ ਹੈ…")

    def drop_actions(self, paths, url, text):
        """⌘V / dropped text → the prompt (pictures go to the DropZone, which drop_router finds itself)."""
        acts = []
        if text and not paths and not url:
            acts.append(Action("✨ use as the AI prompt", lambda: (self.prompt.setPlainText(text), "📝 prompt set")[1],
                               self.prompt, "", self.isVisible()))
        return acts
