# -*- coding: utf-8 -*-
"""
share_panel.py — 📤 ਹਰ ਮੰਚ ਲਈ ਤਿਆਰ ਕਰੋ · Share pack                                   (2026-10-27)

ਕੋਈ ਵੀ ਆਵਾਜ਼ (ਸਾਫ਼ ਕੀਤੀ recording, ਗੀਤ, ਕਥਾ) + ਤਸਵੀਰ → YouTube / Shorts·Reels·TikTok / Instagram·Facebook
post / WhatsApp / SoundCloud / Spotify·Apple Music (distributor) ਦੀਆਂ ਫਾਈਲਾਂ — ਮੰਚਾਂ ਦੇ ਨਿਯਮਾਂ ਮੁਤਾਬਕ.
ਹਰ ਫਾਈਲ ਖਿੱਚ ਕੇ ਸਿੱਧੀ browser ਦੇ upload ਸਫ਼ੇ ਉੱਤੇ ਛੱਡੀ ਜਾ ਸਕਦੀ ਹੈ.
Engine: engines/media/platform_export.py

2026-11-16: 🌌 ਘੇਰੇ ਵਾਲੀ ਆਵਾਜ਼ (ਵਿਕਲਪਿਕ) — ਤਿਆਰ ਗੀਤ ਦੇ ਚੌੜੀ stereo / 5.1 surround / headphones ਵਾਲੇ ਰੂਪ, ਅਸਲ ਨਾਲ
ਬਰਾਬਰ ਉੱਚਾਈ ਉੱਤੇ ਸੁਣ ਕੇ ਪਰਖਣ ਲਈ. ਆਮ ਮੰਚਾਂ ਵਾਲੀਆਂ ਫਾਈਲਾਂ ਉੱਤੇ ਇਸ ਦਾ ਕੋਈ ਅਸਰ ਨਹੀਂ. Engine: engines/media/spatial.py
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QProgressBar, QSlider,
                               QSpinBox, QVBoxLayout, QWidget)

import platform_export as pe
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QPlainTextEdit, QRadioButton, QButtonGroup
import spatial as spx
from drop_router import copy_files, drag_out
from ui_kit import DropZone, JobHost, Player, btn, heading, open_path, pick_open, reveal, toggle_select_all, trash_paths


class SharePanel(QWidget, JobHost):
    """set_source(path, title, artist) ਨਾਲ ਭਰੋ, ਜਾਂ ਫਾਈਲ ਖਿੱਚ ਕੇ ਛੱਡੋ."""

    def __init__(self, parent=None, compact=False):
        super().__init__(parent)
        self.src, self.image, self.srt, self.pack = None, None, None, None
        self.sp_info, self.sp_playing = None, None
        L = QVBoxLayout(self)
        L.setContentsMargins(0, 0, 0, 0)
        if not compact:
            L.addWidget(heading("📤 ਹਰ ਮੰਚ ਲਈ ਤਿਆਰ ਕਰੋ · Share to every platform",
                                "ਇੱਕ ਆਵਾਜ਼ + ਇੱਕ ਤਸਵੀਰ → YouTube, Shorts/Reels/TikTok, WhatsApp, Spotify ਲਈ ਫਾਈਲਾਂ"))
        top = QHBoxLayout()
        self.src_drop = DropZone("⬆ ਆਵਾਜ਼ / ਗੀਤ ਇੱਥੇ ਖਿੱਚੋ, ਦਬਾਓ ਜਾਂ ⌘V · Drop the audio", "media")
        self.src_drop.drop_label = "📤 ਇਸ ਆਵਾਜ਼ ਤੋਂ ਹਰ ਮੰਚ ਦੀਆਂ ਫਾਈਲਾਂ ਬਣਾਓ"
        self.src_drop.files.connect(lambda fs: self.set_source(fs[0]))
        self.img_drop = DropZone("🖼 ਤਸਵੀਰ (ਵਿਕਲਪਿਕ) · Picture (optional)", "image")
        self.img_drop.drop_label = "🖼 ਮੰਚਾਂ ਦੀ ਵੀਡੀਓ / cover ਲਈ ਤਸਵੀਰ"
        self.img_drop.files.connect(lambda fs: self.set_image(fs[0]))
        self.img_drop.setMaximumWidth(260)
        self.ai_cover = btn("🎨 AI cover · AI ਤਸਵੀਰ", None,
                            tip="Make a cover picture with your image model (⚙️ Brains & Models). "
                                "A record of the prompt and model is saved next to it.", slot=self._ai_cover)
        self.ai_cover.setMaximumWidth(260)
        imgcol = QVBoxLayout()
        imgcol.addWidget(self.img_drop, 1)
        imgcol.addWidget(self.ai_cover)
        top.addWidget(self.src_drop, 2)
        top.addLayout(imgcol, 1)
        L.addLayout(top)

        g = QGridLayout()
        self.title = QLineEdit()
        self.title.setPlaceholderText("ਸਿਰਲੇਖ · Title")
        self.artist = QLineEdit()
        self.artist.setPlaceholderText("ਗਾਇਕ / ਕਲਾਕਾਰ · Artist")
        self.credits = QLineEdit()
        self.credits.setPlaceholderText("ਸਿਹਰਾ / ਮੂਲ recording ਦਾ ਸਾਲ · Credits (e.g. original 1965 recording)")
        self.desc = QPlainTextEdit()
        self.desc.setPlaceholderText("ਵੇਰਵਾ (YouTube / Instagram ਲਈ) · Description")
        self.desc.setFixedHeight(54)
        g.addWidget(self.title, 0, 0)
        g.addWidget(self.artist, 0, 1)
        g.addWidget(self.credits, 1, 0, 1, 2)
        g.addWidget(self.desc, 2, 0, 1, 2)
        L.addLayout(g)

        pg = QGroupBox("ਮੰਚ · Platforms")
        pl = QGridLayout(pg)
        self.plat = {}
        for i, (k, P) in enumerate(pe.PLATFORMS.items()):
            cb = QCheckBox(P["label"])
            cb.setChecked(k in pe.DEFAULT_SET)
            self.plat[k] = cb
            pl.addWidget(cb, i // 2, i % 2)
        L.addWidget(pg)

        opt = QHBoxLayout()
        self.short_mode = QComboBox()
        self.short_mode.addItem("ਛੋਟੀ ਵੀਡੀਓ: ਆਪੇ ਸਭ ਤੋਂ ਭਰਿਆ ਹਿੱਸਾ · Short: auto (chorus)", "auto")
        self.short_mode.addItem("ਛੋਟੀ ਵੀਡੀਓ ਇੱਥੋਂ (ਸਕਿੰਟ) · Short from (s)", "manual")
        self.short_at = QSpinBox()
        self.short_at.setRange(0, 7200)
        self.short_at.setSuffix(" s")
        self.short_at.setEnabled(False)
        self.short_mode.currentIndexChanged.connect(lambda i: self.short_at.setEnabled(i == 1))
        self.srt_lbl = QLabel("subtitles: —")
        self.srt_lbl.setStyleSheet("color:#8a8fb0;font-size:11px;")
        opt.addWidget(self.short_mode)
        opt.addWidget(self.short_at)
        opt.addWidget(btn("📄 .srt", None, tip="Subtitles (ਵਿਕਲਪਿਕ)", slot=self._pick_srt))
        opt.addWidget(self.srt_lbl, 1)
        L.addLayout(opt)

        self.go = btn("📤 ਸਭ ਫਾਈਲਾਂ ਬਣਾਓ · Make the files", "#F4A848", slot=self._make)
        self.go.setEnabled(False)
        L.addWidget(self.go)

        # ── 🌌 ਘੇਰੇ ਵਾਲੀ ਆਵਾਜ਼ — ਵਿਕਲਪਿਕ. ਕੁਝ ਵੀ ਆਪੇ ਨਹੀਂ ਬਣਦਾ; ਉੱਪਰਲੇ ਬਟਨ ਦੀਆਂ ਫਾਈਲਾਂ ਉੱਤੇ ਕੋਈ ਅਸਰ ਨਹੀਂ ──
        sg = QGroupBox("🌌 ਘੇਰੇ ਵਾਲੀ ਆਵਾਜ਼ · Surround / spatial — ਵਿਕਲਪਿਕ (optional)")
        sg.setToolTip(
            "ਤਿਆਰ ਗੀਤ (studio recording ਜਾਂ AI ਦਾ ਬਣਾਇਆ ਸੰਗੀਤ) ਦੇ ਵਾਧੂ ਰੂਪ. ਅਸਲ stereo ਨਹੀਂ ਬਦਲਦੀ.\n"
            "ਹਰ ਰੂਪ ਅਸਲ ਜਿੰਨਾ ਹੀ ਉੱਚਾ ਬਣਦਾ ਹੈ, ਤਾਂ ਜੋ ਸੁਣ ਕੇ ਸਹੀ ਤੁਲਨਾ ਹੋ ਸਕੇ — ਚੰਗਾ ਲੱਗੇ ਤਾਂ ਹੀ ਵਰਤੋ.\n"
            "ਇਹ Dolby Atmos / DTS:X ਨਹੀਂ ਹੈ (ਉਹ licence ਵਾਲੇ format ਹਨ); .ac3 ਸਾਦੀ 5.1 ਫਾਈਲ ਹੈ ਜੋ home theatre ਚਲਾ ਲੈਂਦਾ ਹੈ.\n\n"
            "Extra versions of a finished song. The stereo original is not changed. Every version is made as loud as\n"
            "the original so the comparison is fair. This is not Dolby Atmos / DTS:X (licensed formats); the .ac3 is a\n"
            "plain 5.1 file that home-theatre systems play.")
        sl = QGridLayout(sg)
        sl.setContentsMargins(8, 6, 8, 6)
        self.sp = {}
        for i, (k, K) in enumerate(spx.KINDS.items()):
            cb = QCheckBox(f"{K['pa']} · {K['en']}")
            cb.setToolTip(K["note_pa"] + "\n" + K["note_en"])
            cb.setChecked(False)
            cb.toggled.connect(self._sp_ready)
            self.sp[k] = cb
            sl.addWidget(cb, 0, i)
        self.sp_amount = QSlider(Qt.Horizontal)
        self.sp_amount.setRange(0, 100)
        self.sp_amount.setValue(50)
        self.sp_amount.setToolTip("ਕਿੰਨਾ ਅਸਰ: ਖੱਬੇ = ਹਲਕਾ, ਸੱਜੇ = ਭਰਵਾਂ · How much: left = subtle, right = strong")
        self.sp_amount_lbl = QLabel("ਅਸਰ 50%")
        self.sp_amount_lbl.setStyleSheet("color:#8a8fb0;font-size:11px;")
        self.sp_amount.valueChanged.connect(lambda v: self.sp_amount_lbl.setText(f"ਅਸਰ {v}%"))
        self.sp_go = btn("🌌 ਇਹ ਰੂਪ ਬਣਾਓ · Make these", "#b48cff", slot=self._sp_make,
                         tip="ਚੁਣੇ ਹੋਏ ਰੂਪ ਬਣਾਓ. ਕੁਝ ਨਾ ਚੁਣੋ ਤਾਂ ਕੁਝ ਨਹੀਂ ਬਣਦਾ.")
        self.sp_go.setEnabled(False)
        sl.addWidget(self.sp_amount_lbl, 1, 0)
        sl.addWidget(self.sp_amount, 1, 1)
        sl.addWidget(self.sp_go, 1, 2)
        # ਬਰਾਬਰ ਉੱਚਾਈ ਉੱਤੇ ਸੁਣ ਕੇ ਤੁਲਨਾ (ਉਸੇ ਥਾਂ ਤੋਂ ਬਦਲਦਾ ਹੈ)
        self.sp_player = Player(self)
        self.sp_player.stopped.connect(self._sp_stopped)
        ab = QHBoxLayout()
        self.sp_ab = {}
        for key, lab, tip in (("src", "▶ ਅਸਲ · Original", "ਤੁਹਾਡੀ ਅਸਲ stereo"),
                              ("wide", "▶ ਚੌੜੀ · Wide", "ਚੌੜੀ stereo"),
                              ("binaural", "▶ 🎧 Headphones", "ਸਿਰਫ਼ headphones ਲਾ ਕੇ ਸੁਣੋ"),
                              ("51", "▶ 5.1", "5.1 ਫਾਈਲ — 5.1 speakers ਤੋਂ ਬਿਨਾਂ ਕੰਪਿਊਟਰ ਇਸ ਨੂੰ stereo ਵਿੱਚ ਮੋੜ ਕੇ ਚਲਾਉਂਦਾ ਹੈ")):
            b = btn(lab, None, tip=tip + " — ਚੱਲਦੇ ਗੀਤ ਵਿੱਚ ਉਸੇ ਥਾਂ ਤੋਂ ਬਦਲਦਾ ਹੈ", slot=lambda _=False, k=key: self._sp_play(k))
            b.setEnabled(False)
            self.sp_ab[key] = b
            ab.addWidget(b)
        self.sp_stop_b = btn("⏹", None, tip="ਰੋਕੋ · Stop", slot=self._sp_halt)
        self.sp_stop_b.setEnabled(False)
        ab.addWidget(self.sp_stop_b)
        sl.addLayout(ab, 2, 0, 1, 3)
        self.sp_note = QLabel("ਇਹ Dolby Atmos / DTS:X ਨਹੀਂ — ਆਪਣਾ ਖੁੱਲ੍ਹਾ ਤਰੀਕਾ ਹੈ. ਸੁਣ ਕੇ ਵੇਖੋ; ਚੰਗਾ ਲੱਗੇ ਤਾਂ ਹੀ release ਵਿੱਚ ਵਰਤੋ.")
        self.sp_note.setWordWrap(True)
        self.sp_note.setStyleSheet("color:#8a8fb0;font-size:11px;")
        sl.addWidget(self.sp_note, 3, 0, 1, 3)
        self.sp_box = sg
        L.addWidget(sg)

        self.out = QListWidget()
        self.out.setSelectionMode(QListWidget.ExtendedSelection)
        self.out.setToolTip("⌘-click / Shift-click ਨਾਲ ਕਈ ਫਾਈਲਾਂ ਚੁਣੋ · double-click = ਖੋਲ੍ਹੋ")
        self.out.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and open_path(it.data(Qt.UserRole)))
        drag_out(self.out, lambda pos: (self.out.itemAt(pos).data(Qt.UserRole) if self.out.itemAt(pos) else None))
        L.addWidget(self.out, 1)
        row = QHBoxLayout()
        row.addWidget(btn("📋 ਚੁਣੀ ਫਾਈਲ ਕਾਪੀ", None, tip="ਫਿਰ Finder / WhatsApp ਵਿੱਚ ⌘V", slot=self._copy))
        row.addWidget(btn("📂 ਫੋਲਡਰ", None, slot=lambda: self.pack and reveal(self.pack["dir"])))
        row.addWidget(btn("📄 ਹਦਾਇਤਾਂ", None, tip="ਹਰ ਮੰਚ ਲਈ upload ਹਦਾਇਤਾਂ (ਪੰਜਾਬੀ + English)",
                          slot=lambda: self.pack and open_path(self.pack["readme"])))
        row.addWidget(btn("☑ ਸਭ", None, tip="ਸਭ ਚੁਣੋ / ਹਟਾਓ", slot=lambda: toggle_select_all(self.out)))
        row.addWidget(btn("🗑 ਮਿਟਾਓ", "#c83748", fg="#fff", tip="ਚੁਣੀਆਂ ਫਾਈਲਾਂ Trash ਵਿੱਚ ਭੇਜੋ", slot=self._delete_selected))
        self.upload = QComboBox()
        for k, P in pe.PLATFORMS.items():
            if P.get("upload"):
                self.upload.addItem(P["label"].split("(")[0].strip(), k)
        row.addWidget(self.upload)
        row.addWidget(btn("🌐 upload ਸਫ਼ਾ ਖੋਲ੍ਹੋ", "#00aaff", slot=lambda: pe.open_upload(self.upload.currentData())))
        self.yt_b = btn("▶️ YouTube ਉੱਤੇ ਭੇਜੋ", "#ff3b3b",
                        tip="ਚੁਣੀ (ਜਾਂ YouTube ਵਾਲੀ) ਵੀਡੀਓ ਸਿੱਧੀ ਤੁਹਾਡੇ YouTube ਚੈਨਲ ਉੱਤੇ — ਤੁਹਾਡੇ ਆਪਣੇ ਖਾਤੇ ਦੀ ਇਜਾਜ਼ਤ ਨਾਲ, "
                            "ਪਹਿਲਾਂ ਨਿੱਜੀ (private).\nSend the video straight to your channel (your own permission; private first).",
                        slot=self._youtube)
        row.addWidget(self.yt_b)
        L.addLayout(row)
        self.bar = QProgressBar()
        self.bar.hide()
        self.status = QLabel("ਆਵਾਜ਼ ਪਾਓ · Add an audio file")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#c8cbe0;font-size:11px;")
        L.addWidget(self.bar)
        L.addWidget(self.status)

    def _delete_selected(self):
        items = [it for it in self.out.selectedItems() if it.data(Qt.UserRole)]
        paths = [it.data(Qt.UserRole) for it in items]
        if not paths:
            self.status.setText("ਪਹਿਲਾਂ ਸੂਚੀ ਵਿੱਚੋਂ ਫਾਈਲ ਚੁਣੋ")
            return
        self._sp_halt()
        deleted = set(trash_paths(self, paths))
        if deleted:
            for row in sorted([self.out.row(it) for it in items if it.data(Qt.UserRole) in deleted], reverse=True):
                self.out.takeItem(row)
            self.status.setText(f"🗑 {len(deleted)} ਫਾਈਲਾਂ Trash ਵਿੱਚ ਭੇਜ ਦਿੱਤੀਆਂ")

    # ── ਭਰਨਾ ──
    def set_source(self, path, title=None, artist=None):
        if not path or not os.path.exists(path):
            return
        self.src = path
        self.src_drop.lbl.setText(f"🎵 {os.path.basename(path)}")
        if title is not None or not self.title.text().strip():
            self.title.setText(title or os.path.splitext(os.path.basename(path))[0].replace("_", " "))
        if artist:
            self.artist.setText(artist)
        self.go.setEnabled(True)
        self.status.setText("ਮੰਚ ਚੁਣੋ ਅਤੇ '📤 ਸਭ ਫਾਈਲਾਂ ਬਣਾਓ' ਦਬਾਓ")
        self._sp_halt()
        self.sp_info = None                                   # ਨਵਾਂ ਗੀਤ: ਪੁਰਾਣੇ ਘੇਰੇ ਵਾਲੇ ਰੂਪ ਇਸ ਦੇ ਨਹੀਂ
        for k, b in self.sp_ab.items():
            b.setEnabled(k == "src")
        self._sp_ready()

    def set_image(self, path):
        self.image = path
        self.img_drop.lbl.setText(f"🖼 {os.path.basename(path)}")

    def ai_cover_prompt(self):
        title = self.title.text().strip() or "Punjabi heritage music"
        artist = self.artist.text().strip()
        about = self.desc.toPlainText().strip()[:300]
        return (f"Square album cover artwork for a Punjabi heritage recording titled \"{title}\""
                + (f" by {artist}" if artist else "") + (f". About it: {about}" if about else "")
                + ". Warm, respectful and timeless; traditional Punjabi instruments, textures and colours. "
                  "No text, letters or logos, and no faces of real people.")

    def _ai_cover(self):
        import model_hub as hub
        if not hub.has("image"):
            if QMessageBox.question(self, "AI cover", "No image model is set up yet. Open ⚙️ Brains & Models to add "
                                    "one?\nਕੋਈ ਤਸਵੀਰ model ਨਹੀਂ ਲੱਗਾ — ਹੁਣ ਜੋੜਨਾ ਹੈ?") == QMessageBox.Yes:
                from models_dialog import open_models_dialog
                open_models_dialog(self.window())
            return

        def done(r):
            self.set_image(r["path"])
            self.status.setText(f"🎨 AI cover by {r['backend']} ({r['seconds']} s) — you can drop your own picture instead")
        self.run_job(hub.make_image, self.ai_cover_prompt(), None, "1:1", "2K", on_done=done,
                     busy="🎨 AI cover ਬਣ ਰਿਹਾ ਹੈ · making an AI cover…")

    def set_srt(self, path):
        self.srt = path
        self.srt_lbl.setText(f"subtitles: {os.path.basename(path)}")

    def _pick_srt(self):
        p = pick_open(self, "Subtitles (.srt)", "srt")
        if p:
            self.set_srt(p)

    def _copy(self):
        it = self.out.currentItem()
        p = it.data(Qt.UserRole) if it else None
        if p and copy_files([p]):
            self.status.setText(f"📋 ਕਾਪੀ: {os.path.basename(p)} — ਹੁਣ ਜਿੱਥੇ ਚਾਹੋ ⌘V")

    # ── ਬਣਾਉਣਾ ──
    def _make(self):
        if not self.src:
            return
        plats = [k for k, cb in self.plat.items() if cb.isChecked()]
        if not plats:
            self.status.setText("⚠️ ਘੱਟੋ-ਘੱਟ ਇੱਕ ਮੰਚ ਚੁਣੋ · Choose a platform")
            return
        start = "auto" if self.short_mode.currentData() == "auto" else self.short_at.value()
        self.go.setEnabled(False)
        self.run_job(pe.make_pack, self.src, self.title.text().strip(), self.artist.text().strip(), self.image,
                     plats, self.srt, start, 60, None, self.desc.toPlainText().strip(), self.credits.text().strip(),
                     on_done=self._done, on_fail=lambda m: self.go.setEnabled(True),
                     busy="📤 ਫਾਈਲਾਂ ਬਣ ਰਹੀਆਂ ਹਨ…")

    def _done(self, info):
        self.pack = info
        self.go.setEnabled(True)
        self.out.clear()
        for key, ps in info["files"].items():
            P = pe.PLATFORMS[key]
            for p in ps:
                c = info["checks"].get(p, {})
                extra = ""
                if c.get("video"):
                    extra = f"{c['video']['w']}×{c['video']['h']} · {c['duration']:.0f} s · {c['mb']:.1f} MB"
                elif c.get("audio"):
                    extra = f"{c['audio']['codec']} · {c['duration']:.0f} s · {c['mb']:.1f} MB"
                it = QListWidgetItem(f"{P['label'].split('(')[0].strip()}  ·  {os.path.basename(p)}" +
                                     (f"\n      {extra}" if extra else ""))
                it.setData(Qt.UserRole, p)
                it.setToolTip(P["note_pa"] + "\n" + P["note_en"])
                self.out.addItem(it)
        m = info["master"]
        self.status.setText(f"✅ {sum(len(v) for v in info['files'].values())} ਫਾਈਲਾਂ · {m.get('lufs_after')} LUFS · "
                            f"{info['seconds']} s — ਫਾਈਲ ਖਿੱਚ ਕੇ upload ਸਫ਼ੇ ਉੱਤੇ ਛੱਡੋ")

    # ── ▶️ YouTube (ਵਿਕਲਪਿਕ, 2026-11-22) ──
    def _yt_video(self):
        it = self.out.currentItem()
        p = it.data(Qt.UserRole) if it else None
        if p and os.path.splitext(p)[1].lower() in (".mp4", ".mov", ".m4v", ".webm"):
            return p
        if self.pack:
            for p in (self.pack.get("files") or {}).get("youtube", []):
                if p.lower().endswith(".mp4"):
                    return p
        return None

    def _youtube(self):
        vid = self._yt_video()
        if not vid:
            self.status.setText("ਪਹਿਲਾਂ ▶️ YouTube ਵਾਲੀ ਵੀਡੀਓ ਬਣਾਓ (ਉੱਪਰ YouTube ਚੁਣ ਕੇ), ਜਾਂ ਸੂਚੀ ਵਿੱਚੋਂ ਵੀਡੀਓ ਚੁਣੋ · make or choose a video first")
            return
        d = YouTubeDialog(self, vid, self.title.text().strip(), self.artist.text().strip(), getattr(self, "image", None))
        if d.exec() != QDialog.Accepted:
            return
        meta, thumb = d.result_meta()
        import youtube_upload as yt

        def work(progress=None):
            r = yt.upload(vid, meta, progress)
            if thumb and r.get("id"):
                try:
                    yt.set_thumbnail(r["id"], thumb)
                    r["thumb"] = True
                except Exception as e:
                    r["thumb"] = str(e)
            return r

        def done(r):
            self.yt_last = r
            self.status.setText(f"✅ YouTube ਉੱਤੇ ({r.get('privacy')}): {r.get('url')} · {r.get('seconds')} s — "
                                "YouTube Studio ਵਿੱਚ ਵੇਖ ਕੇ ਜਦੋਂ ਚਾਹੋ public ਕਰੋ")
            if r.get("url"):
                from PySide6.QtWidgets import QApplication
                QApplication.clipboard().setText(r["url"])
        self.run_job(work, on_done=done, busy="⬆ YouTube ਉੱਤੇ ਜਾ ਰਹੀ ਹੈ… · uploading")

    # ── 🌌 ਘੇਰੇ ਵਾਲੀ ਆਵਾਜ਼ (ਵਿਕਲਪਿਕ) ──
    def _sp_kinds(self):
        return [k for k, cb in self.sp.items() if cb.isChecked()]

    def _sp_ready(self, *_):
        self.sp_go.setEnabled(bool(self.src) and bool(self._sp_kinds()))

    def _sp_make(self):
        kinds = self._sp_kinds()
        if not self.src or not kinds:
            return
        self._sp_halt()
        self.sp_go.setEnabled(False)
        self.run_job(spx.make, self.src, kinds, self.sp_amount.value() / 100.0, "auto",
                     self.title.text().strip() or None,
                     on_done=self._sp_done, on_fail=lambda m: self._sp_ready(),
                     busy="🌌 ਘੇਰੇ ਵਾਲੇ ਰੂਪ ਬਣ ਰਹੇ ਹਨ · making the surround versions…")

    def _sp_done(self, info):
        self.sp_info = info
        self._sp_ready()
        for i in reversed(range(self.out.count())):           # ਪਿਛਲੀ ਵਾਰ ਦੇ 🌌 ਰੂਪ ਹਟਾਓ (ਮੰਚਾਂ ਵਾਲੀਆਂ ਫਾਈਲਾਂ ਨਹੀਂ)
            if self.out.item(i).data(Qt.UserRole + 1) == "spatial":
                self.out.takeItem(i)
        lines = {"wide": "", "51": "", "binaural": ""}
        for ln in spx.report_lines(info)[1:]:
            for k, mark in (("wide", "↔️"), ("51", "🔊"), ("binaural", "🎧")):
                if ln.startswith(mark):
                    lines[k] = ln.split(":", 1)[1].strip()
        for k, ps in info["files"].items():
            K = spx.KINDS[k]
            for p in ps:
                it = QListWidgetItem(f"🌌 {K['pa']}  ·  {os.path.basename(p)}" + (f"\n      {lines[k]}" if lines[k] else ""))
                it.setData(Qt.UserRole, p)
                it.setData(Qt.UserRole + 1, "spatial")
                it.setToolTip(K["note_pa"] + "\n" + K["note_en"])
                self.out.addItem(it)
        it = QListWidgetItem("🌌 📄 ਪੜ੍ਹੋ · README — ਇਹ ਰੂਪ ਕੀ ਹਨ, ਕਿੱਥੇ ਚੱਲਦੇ ਹਨ, ਮਾਪ")
        it.setData(Qt.UserRole, info["readme"])
        it.setData(Qt.UserRole + 1, "spatial")
        self.out.addItem(it)
        for k, b in self.sp_ab.items():
            b.setEnabled(k == "src" or k in info["files"])
        n = sum(len(v) for v in info["files"].values())
        extra = (" · " + info["notes"][0].split(" · ")[0]) if info.get("notes") else ""
        self.status.setText(f"✅ 🌌 {n} ਫਾਈਲਾਂ ({info['seconds']} s) — ਅਸਲ ਜਿੰਨੀ ਉੱਚਾਈ ({info['source']['lufs']} LUFS). "
                            f"ਹੇਠਾਂ ▶ ਨਾਲ ਅਸਲ ਅਤੇ ਨਵੇਂ ਰੂਪ ਬਦਲ-ਬਦਲ ਕੇ ਸੁਣੋ{extra}")

    def _sp_file(self, key):
        if key == "src":
            return self.src
        ps = (self.sp_info or {}).get("files", {}).get(key) or []
        return ps[0] if ps else None                          # 5.1 ਲਈ .wav

    def _sp_play(self, key):
        p = self._sp_file(key)
        if not p or not os.path.exists(p):
            return
        at = self.sp_player.pos_sec() if self.sp_playing else 0.0
        self.sp_playing = key
        self.sp_player.play(p, start=at if at > 0.2 else None)
        for k, b in self.sp_ab.items():
            b.setStyleSheet("font-weight:bold;color:#b48cff;" if k == key else "")
        self.sp_stop_b.setEnabled(True)

    def _sp_halt(self):
        self.sp_playing = None
        self.sp_player.stop()
        for b in self.sp_ab.values():
            b.setStyleSheet("")
        self.sp_stop_b.setEnabled(False)

    def _sp_stopped(self):
        if self.sp_playing and self.sp_player.at_end():
            self._sp_halt()

    def drop_actions(self, paths, url, text):
        from drop_router import Action, SRT, ext
        srt = [p for p in paths if ext(p) in SRT]
        if not srt:
            return []
        return [Action("📤 subtitles (.srt) ਮੰਚਾਂ ਦੀ ਵੀਡੀਓ ਲਈ", lambda: (self.set_srt(srt[0]), "✅ subtitles")[1],
                       self.srt_lbl, "", self.isVisible())]


class YouTubeDialog(QDialog):
    """Title, description, tags, privacy (private first), made for kids (must be answered), thumbnail.
    Connects your YouTube account first if needed."""

    def __init__(self, parent, video, title="", artist="", image=None):
        super().__init__(parent)
        import youtube_upload as yt
        self.yt = yt
        self.setWindowTitle("▶️ YouTube")
        self.resize(560, 520)
        f = QFormLayout(self)
        self.who = QLabel()
        self.who.setWordWrap(True)
        self.conn_b = btn("🔑 YouTube ਜੋੜੋ · Connect", "#00aaff", slot=self._connect)
        self.disc_b = btn("ਵੱਖ ਕਰੋ · Disconnect", None, slot=self._disconnect)
        r = QHBoxLayout()
        r.addWidget(self.who, 1)
        r.addWidget(self.conn_b)
        r.addWidget(self.disc_b)
        f.addRow(r)
        f.addRow("ਫ਼ਾਈਲ", QLabel(os.path.basename(video)))
        self.t = QLineEdit(title)
        self.t.setMaxLength(100)
        self.d = QPlainTextEdit((f"{title}\n{artist}\n\n" if artist else "") + "Made with Amrit Virasat Studio")
        self.d.setFixedHeight(110)
        self.tags = QLineEdit("Punjabi, kirtan, Amrit Virasat")
        self.tags.setToolTip("ਕੌਮੇ ਨਾਲ ਵੱਖ · comma separated")
        self.priv = QComboBox()
        for k, v in yt.PRIVACY.items():
            self.priv.addItem(v, k)
        self.cat = QComboBox()
        for k, v in yt.CATEGORIES.items():
            self.cat.addItem(v, k)
        self.kids_yes = QRadioButton("ਹਾਂ · yes")
        self.kids_no = QRadioButton("ਨਹੀਂ · no")
        g = QButtonGroup(self)
        g.addButton(self.kids_yes)
        g.addButton(self.kids_no)
        kr = QHBoxLayout()
        kr.addWidget(self.kids_yes)
        kr.addWidget(self.kids_no)
        kr.addStretch(1)
        self.thumb = QCheckBox("ਤਸਵੀਰ ਨੂੰ thumbnail ਬਣਾਓ · use the picture as thumbnail")
        self.image = image if image and os.path.exists(str(image)) else None
        self.thumb.setEnabled(bool(self.image))
        self.thumb.setChecked(bool(self.image))
        f.addRow("ਸਿਰਲੇਖ · Title", self.t)
        f.addRow("ਵੇਰਵਾ · Description", self.d)
        f.addRow("Tags", self.tags)
        f.addRow("ਕੌਣ ਵੇਖ ਸਕੇ · Privacy", self.priv)
        f.addRow("ਕਿਸਮ · Category", self.cat)
        f.addRow("ਬੱਚਿਆਂ ਲਈ ਬਣਾਈ? · Made for kids?", kr)
        f.addRow(self.thumb)
        note = QLabel("ਪਹਿਲਾਂ 🔒 private ਜਾਂਦੀ ਹੈ — YouTube Studio ਵਿੱਚ ਵੇਖ ਕੇ ਆਪ public ਕਰੋ. ਪਹਿਲੀ ਵਾਰ: ਆਪਣੇ Google Cloud "
                      "project ਦੀ 'Desktop app' OAuth client JSON ਚੁਣੋ (docs/YOUTUBE.md).\n"
                      "Goes up private first; make it public in YouTube Studio. First time: choose your own Google Cloud "
                      "'Desktop app' OAuth client JSON (docs/YOUTUBE.md).")
        note.setWordWrap(True)
        note.setStyleSheet("color:#8a8fb0;font-size:11px;")
        f.addRow(note)
        self.bb = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.send_b = self.bb.addButton("⬆ ਭੇਜੋ · Upload", QDialogButtonBox.AcceptRole)
        self.bb.accepted.connect(self._accept)
        self.bb.rejected.connect(self.reject)
        f.addRow(self.bb)
        self._refresh()

    def _refresh(self):
        on = self.yt.is_connected()
        self.who.setText("✅ YouTube ਜੁੜਿਆ ਹੈ · connected" if on else "🔑 ਹਾਲੇ ਜੁੜਿਆ ਨਹੀਂ · not connected yet")
        self.conn_b.setVisible(not on)
        self.disc_b.setVisible(on)
        self.send_b.setEnabled(on)

    def _connect(self, path=None):
        if not path:
            path = pick_open(self, "Google OAuth client (Desktop app) JSON", "any")
        if not path:
            return False
        try:
            r = self.yt.connect(path)
            self.who.setText(f"✅ {r.get('channel') or 'YouTube'} ਜੁੜਿਆ · connected")
        except Exception as e:
            self.who.setText(f"❌ {str(e)[:200]}")
            return False
        self._refresh()
        return True

    def _disconnect(self):
        self.yt.disconnect()
        self._refresh()

    def _accept(self):
        if not (self.kids_yes.isChecked() or self.kids_no.isChecked()):
            self.who.setText("⚠️ 'ਬੱਚਿਆਂ ਲਈ ਬਣਾਈ?' ਦਾ ਜਵਾਬ ਦਿਓ (YouTube ਦਾ ਨਿਯਮ) · answer 'made for kids'")
            return
        if not self.t.text().strip():
            self.who.setText("⚠️ ਸਿਰਲੇਖ ਲਿਖੋ · enter a title")
            return
        self.accept()

    def result_meta(self):
        meta = self.yt.metadata(self.t.text(), self.d.toPlainText(), self.tags.text().split(","), self.priv.currentData(),
                                self.kids_yes.isChecked(), self.cat.currentData())
        return meta, (self.image if self.thumb.isChecked() else None)
