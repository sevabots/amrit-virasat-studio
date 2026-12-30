# -*- coding: utf-8 -*-
"""
media_lab_panel.py — 🎞 Media Lab ਟੈਬ (2026-10-27)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ⬇ Link ਤੋਂ        YouTube / Instagram / Facebook / TikTok / X … → ਵੀਡੀਓ ਜਾਂ ਸਿਰਫ਼ ਆਵਾਜ਼ (+ subtitles)
  📝 ਆਵਾਜ਼→ਲਿਖਤ     ਪੰਜਾਬੀ/ਹਿੰਦੀ/English → .txt + .srt (IndicConformer ਜਾਂ Whisper)
  🗣 ਲਿਖਤ→ਆਵਾਜ਼     ਤੁਹਾਡੇ ਆਡੀਓਬੁੱਕ narrators ਨਾਲ; ਨਾਲ ਹੀ ਲਿਖਤ→ਵੀਡੀਓ (ਸਲਾਈਡਾਂ + ਆਵਾਜ਼)
  🧾 ਸਾਰ            ਆਵਾਜ਼ / ਵੀਡੀਓ / ਲਿਖਤ ਦਾ ਸਾਰ + ਸਮਾਂ-ਰੇਖਾ
  🎬 ਵੀਡੀਓ Editor    ਵੇਖੋ ਤੇ ਸੰਪਾਦਨ: ਕੱਟ, ਹਟਾਓ, ਜੋੜੋ, ਆਕਾਰ, ਰਫ਼ਤਾਰ, ਘੁਮਾਓ, ਆਵਾਜ਼, ਸੰਗੀਤ, fade,
                     ਗੁਰਮੁਖੀ ਸਿਰਲੇਖ, subtitles, ਚੁੱਪਾਂ ਹਟਾਓ, ਦ੍ਰਿਸ਼, thumbnail — ਹਰ ਕਦਮ undo ਹੋ ਸਕਦਾ ਹੈ
  🎞 ਆਵਾਜ਼→ਵੀਡੀਓ    ਕੀਰਤਨ/ਕਥਾ/ਗੀਤ → YouTube/Shorts ਵੀਡੀਓ (ਤਸਵੀਰ, ਲਹਿਰਾਂ, ਸਿਰਲੇਖ, subtitles)
  ✨ AI ਬਣਾਓ        words → picture / short video with the models in ⚙️ Brains & Models (ai_create_panel.py)
  📚 ਲਾਇਬ੍ਰੇਰੀ · 🩺 ਹਾਲ (ਕੀ ਲੱਗਾ ਹੈ, ਕੀ ਲਾਉਣਾ)
Engine: engines/media/media_lab.py
"""
import os
import shutil
import subprocess
import sys

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QSlider,
                               QSplitter, QTabWidget, QTextEdit, QVBoxLayout, QWidget)

import media_lab as ml
import video_timeline as vt
from drop_router import Action, copy_files, drag_out
from ui_kit import (DropZone, JobHost, Player, btn, heading, logbox, open_path, pick_open, pick_save,
                    reveal, save_copy, toggle_select_all, trash_paths)

try:
    from PySide6.QtMultimediaWidgets import QVideoWidget
    VIDEO_OK = True
except Exception:
    VIDEO_OK = False


def _small(text):
    lb = QLabel(text)
    lb.setWordWrap(True)
    lb.setStyleSheet("color:#8a8fb0;font-size:11px;")
    return lb


def _row(*widgets, stretch_last=False):
    h = QHBoxLayout()
    for w in widgets:
        h.addWidget(w) if isinstance(w, QWidget) else h.addLayout(w)
    if not stretch_last:
        h.addStretch()
    return h


class MediaLabPanel(QWidget, JobHost):
    MODEL_SCREEN = "media_lab"
    send_to_editor = Signal(str)
    send_to_stems = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.player = Player(self)
        self.transcript = None
        lay = QVBoxLayout(self)
        hrow = QHBoxLayout()
        hrow.addWidget(heading("🎞 Media Lab", "link ਤੋਂ ਲਿਆਓ · ਆਵਾਜ਼↔ਲਿਖਤ · ਸਾਰ · ਵੀਡੀਓ ਸੰਪਾਦਨ"), 1)
        try:                                            # 🧠 ਸਾਰ ਤੇ ਲਿਖਤ ਲਈ model (2026-11-22)
            from model_picker import ModelPicker
            self.model_pick = ModelPicker("media_lab", "text")
            hrow.addWidget(self.model_pick)
        except Exception:
            self.model_pick = None
        lay.addLayout(hrow)
        self.tabs = QTabWidget()
        for name, fn in (("⬇ Link ਤੋਂ", self._tab_link), ("📝 ਆਵਾਜ਼→ਲਿਖਤ", self._tab_stt),
                         ("🗣 ਲਿਖਤ→ਆਵਾਜ਼", self._tab_tts), ("🧾 ਸਾਰ", self._tab_sum),
                         ("🎬 ਵੀਡੀਓ Editor", self._tab_video), ("🎞 ਆਵਾਜ਼→ਵੀਡੀਓ", self._tab_a2v),
                         ("✨ AI ਬਣਾਓ", self._tab_ai), ("📤 ਮੰਚ", self._tab_share), ("📚 ਲਾਇਬ੍ਰੇਰੀ", self._tab_lib),
                         ("🩺 ਹਾਲ", self._tab_status)):
            try:
                self.tabs.addTab(fn(), name)
            except Exception as e:                 # ਇੱਕ ਹਿੱਸਾ ਟੁੱਟੇ ਤਾਂ ਬਾਕੀ ਚੱਲਣ
                w = QLabel(f"⚠️ {name} ਲੋਡ ਨਹੀਂ ਹੋਇਆ: {e}")
                w.setWordWrap(True)
                self.tabs.addTab(w, name)
        lay.addWidget(self.tabs, 1)
        bar, status = self.busy_widgets()
        lay.addWidget(bar)
        lay.addWidget(status)
        self.tabs.currentChanged.connect(lambda i: self.tabs.tabText(i).startswith("📚") and self._lib_refresh())

    # ═════════════ ਸਾਂਝੇ ═════════════
    def _actions(self, getter, editor=True, stems=True, video=True, stt=True):
        """ਕਿਸੇ ਫਾਈਲ ਲਈ ਬਟਨਾਂ ਦੀ ਕਤਾਰ. getter() → path ਜਾਂ None."""
        h = QHBoxLayout()

        def go(fn):
            p = getter()
            if p:
                fn(p)
            else:
                self.status.setText("ਪਹਿਲਾਂ ਕੋਈ ਫਾਈਲ ਚੁਣੋ")
        h.addWidget(btn("▶", "#00aaff", tip="ਚਲਾਓ", slot=lambda: go(lambda p: open_path(p))))
        dl = btn("⬇ ਡਾਊਨਲੋਡ", "#00ff88", slot=lambda: go(lambda p: save_copy(self, p)))
        drag_out(dl, lambda: getter())                  # ਖਿੱਚ ਕੇ ਬਾਹਰ ਛੱਡੋ
        h.addWidget(dl)
        h.addWidget(btn("📋", None, tip="ਫਾਈਲ ਕਾਪੀ — Finder / WhatsApp ਵਿੱਚ ⌘V",
                        slot=lambda: go(lambda p: self.status.setText(
                            f"📋 ਕਾਪੀ ਹੋਈ: {os.path.basename(p)} — ਹੁਣ ਜਿੱਥੇ ਚਾਹੋ ⌘V" if copy_files([p]) else "⚠️ ਫਾਈਲ ਨਹੀਂ ਮਿਲੀ"))))
        h.addWidget(btn("📂", None, tip="Finder ਵਿੱਚ", slot=lambda: go(reveal)))
        if stems:
            h.addWidget(btn("📥 Stems", None, tip="ਆਵਾਜ਼/ਬੀਟ/ਸਾਜ਼ ਵੱਖ ਕਰੋ", slot=lambda: go(self.send_to_stems.emit)))
        if editor:
            h.addWidget(btn("✂️ Editor", None, tip="Audio Editor ਵਿੱਚ", slot=lambda: go(self.send_to_editor.emit)))
        if video:
            h.addWidget(btn("🎬 ਵੀਡੀਓ Editor", None, slot=lambda: go(self._open_in_video)))
        if stt:
            h.addWidget(btn("📝 ਲਿਖਤ", None, slot=lambda: go(self._stt_file)))
            h.addWidget(btn("🧾 ਸਾਰ", None, slot=lambda: go(self._sum_file)))
        h.addWidget(btn("📤 ਮੰਚ", None, tip="ਹਰ ਮੰਚ (YouTube, Shorts, WhatsApp, Spotify…) ਲਈ ਫਾਈਲਾਂ",
                        slot=lambda: go(self._to_share)))
        h.addStretch()
        return h

    # ═════════════ ⬇ Link ਤੋਂ ═════════════
    def _tab_link(self):
        w = QWidget()
        L = QVBoxLayout(w)
        self.url = QLineEdit()
        self.url.setPlaceholderText("YouTube / Instagram / Facebook / TikTok / X / SoundCloud … ਦਾ link ਇੱਥੇ paste ਕਰੋ")
        self.url.returnPressed.connect(self._download)
        L.addWidget(self.url)
        self.dl_kind = QComboBox()
        self.dl_kind.addItem("🎬 ਵੀਡੀਓ (mp4)", "video")
        self.dl_kind.addItem("🎵 ਸਿਰਫ਼ ਆਵਾਜ਼ (mp3)", "audio")
        self.dl_q = QComboBox()
        for q in ("1080", "720", "480", "360", "2160"):
            self.dl_q.addItem(f"{q}p", q)
        self.dl_subs = QCheckBox("subtitles ਵੀ (ਪੰਜਾਬੀ/ਹਿੰਦੀ/English)")
        self.dl_subs.setChecked(True)
        self.dl_pl = QCheckBox("ਪੂਰੀ playlist")
        L.addLayout(_row(self.dl_kind, self.dl_q, self.dl_subs, self.dl_pl,
                         btn("⬇ ਲਿਆਓ", "#F4A848", slot=self._download)))
        self.dl_list = QListWidget()
        L.addWidget(self.dl_list, 1)
        L.addLayout(self._actions(lambda: self.dl_list.currentItem() and self.dl_list.currentItem().data(Qt.UserRole)))
        L.addLayout(_row(btn("🔄 yt-dlp ਨਵਾਂ ਕਰੋ", None, tip="ਸਾਈਟਾਂ ਬਦਲਦੀਆਂ ਰਹਿੰਦੀਆਂ ਹਨ; ਕੰਮ ਨਾ ਕਰੇ ਤਾਂ ਪਹਿਲਾਂ ਇਹ",
                             slot=lambda: self.run_job(ml.update_ytdlp, on_done=lambda t: self.status.setText(
                                 "✅ yt-dlp: " + str(t).strip().splitlines()[-1][:120] if str(t).strip() else "✅")))))
        L.addWidget(_small("ਸਿਰਫ਼ ਉਹੀ ਲਿਆਓ ਜਿਸ ਦੀ ਤੁਹਾਨੂੰ ਇਜਾਜ਼ਤ ਹੈ: ਆਪਣੀ ਸਮੱਗਰੀ, ਖੁੱਲ੍ਹੀ license ਵਾਲੀ, ਜਾਂ ਨਿੱਜੀ ਵਰਤੋਂ ਲਈ. "
                           "YouTube ਲਈ ਇੱਕ ਵਾਰ Terminal ਵਿੱਚ: brew install yt-dlp deno"))
        for it in reversed(ml.list_library("downloads")[:40]):
            if it["path"].lower().endswith(ml.VIDEO_EXT + ml.AUDIO_EXT):
                self._dl_add(it["path"])
        return w

    def _dl_add(self, path):
        it = QListWidgetItem(("🎬 " if path.lower().endswith(ml.VIDEO_EXT) else "🎵 ") + os.path.basename(path))
        it.setData(Qt.UserRole, path)
        self.dl_list.insertItem(0, it)
        self.dl_list.setCurrentRow(0)

    # ═════════════ ✨ AI ਬਣਾਓ ═════════════
    def _tab_ai(self):
        from ai_create_panel import AICreatePanel
        self.ai = AICreatePanel()
        self.ai.send_image_to_share.connect(self._image_to_share)
        self.ai.send_video_to_editor.connect(self._open_in_video)
        return self.ai

    def _image_to_share(self, path):
        if getattr(self, "share", None) is not None:
            self.share.set_image(path)
            self.tabs.setCurrentWidget(self.share)

    # ═════════════ 📤 ਮੰਚ ═════════════
    def _tab_share(self):
        from share_panel import SharePanel
        self.share = SharePanel()
        return self.share

    def _to_share(self, path):
        if getattr(self, "share", None) is not None:
            self.share.set_source(path)
            self.tabs.setCurrentWidget(self.share)

    def drop_actions(self, paths, url, text):
        """ਖਿੱਚ-ਛੱਡ / ⌘V: link → ਡਾਊਨਲੋਡ; ਲਿਖਤ → ✨ AI prompt (ਬਾਕੀ ਬਟਨ drop_router ਆਪੇ ਲੱਭਦਾ)."""
        acts = []
        if text and not url and getattr(self, "ai", None) is not None:
            acts += self.ai.drop_actions(paths, url, text)
        if not url:
            return acts

        def run():
            self.tabs.setCurrentIndex(0)
            self.url.setText(url)
            self._download()
            return f"⬇ ਡਾਊਨਲੋਡ ਸ਼ੁਰੂ: {url[:70]}"
        return acts + [Action("⬇ link ਤੋਂ ਵੀਡੀਓ/ਆਵਾਜ਼ ਲਿਆਓ", run, self.url, "", self.url.isVisible())]

    def _download(self):
        url = self.url.text().strip()
        if not url.startswith(("http://", "https://")):
            self.status.setText("ਪੂਰਾ link ਪਾਓ (https:// ਨਾਲ)")
            return

        def done(r):
            for f in r["files"]:
                self._dl_add(f)
            self.status.setText(f"✅ {len(r['files'])} ਫਾਈਲ(ਾਂ): {r.get('title', '')[:80]}"
                                + (f" · subtitles: {len(r['subs'])}" if r.get("subs") else ""))
        self.run_job(ml.download, url, self.dl_kind.currentData(), self.dl_q.currentData(), self.dl_subs.isChecked(),
                     self.dl_pl.isChecked(), on_done=done, busy="⬇ ਲਿਆ ਰਿਹਾ ਹਾਂ…")

    # ═════════════ 📝 ਆਵਾਜ਼→ਲਿਖਤ ═════════════
    def _lang_combo(self):
        c = QComboBox()
        for code, name in (("pa", "ਪੰਜਾਬੀ"), ("hi", "ਹਿੰਦੀ"), ("en", "English"), ("auto", "ਆਪੇ ਪਛਾਣੋ")):
            c.addItem(name, code)
        return c

    def _tab_stt(self):
        w = QWidget()
        L = QVBoxLayout(w)
        self.stt_drop = DropZone("⬆ ਆਵਾਜ਼ ਜਾਂ ਵੀਡੀਓ ਇੱਥੇ ਖਿੱਚੋ / ਦਬਾ ਕੇ ਚੁਣੋ (ਕਥਾ, ਇੰਟਰਵਿਊ, ਗੀਤ…)", "media")
        self.stt_drop.files.connect(lambda fs: self._stt_file(fs[0]))
        self.stt_drop.drop_label = "📝 ਆਵਾਜ਼→ਲਿਖਤ (ਸੁਣ ਕੇ ਲਿਖੋ)"
        L.addWidget(self.stt_drop)
        self.stt_lang = self._lang_combo()
        self.stt_eng = QComboBox()
        self.stt_eng.addItem("ਆਪੇ (ਪੰਜਾਬੀ ਲਈ IndicConformer ਜੇ ਲੱਗਾ)", "auto")
        self.stt_eng.addItem("IndicConformer (AI4Bharat)", "indicconformer")
        self.stt_eng.addItem("Whisper", "whisper")
        self.stt_model = QComboBox()
        for m, lab in (("small", "Whisper small (ਤੇਜ਼)"), ("medium", "medium"), ("turbo", "large-v3-turbo (ਸਹੀ)")):
            self.stt_model.addItem(lab, m)
        L.addLayout(_row(QLabel("ਭਾਸ਼ਾ:"), self.stt_lang, self.stt_eng, self.stt_model))
        self.stt_text = QTextEdit()
        self.stt_text.setPlaceholderText("ਲਿਖਤ ਇੱਥੇ ਆਵੇਗੀ — ਤੁਸੀਂ ਇੱਥੇ ਹੀ ਸੁਧਾਰ ਵੀ ਕਰ ਸਕਦੇ ਹੋ")
        L.addWidget(self.stt_text, 1)
        L.addLayout(_row(btn("💾 .txt", None, slot=lambda: self._save_text(self.stt_text.toPlainText(), ".txt")),
                         btn("💾 .srt (subtitles)", None, slot=self._save_srt),
                         btn("🧾 ਇਸ ਦਾ ਸਾਰ", "#F4A848", slot=self._sum_from_stt),
                         btn("🎬 subtitles ਵੀਡੀਓ ਵਿੱਚ", None, slot=self._srt_to_video)))
        return w

    def _stt_file(self, path):
        self.tabs.setCurrentIndex(1)
        self.stt_drop.lbl.setText(f"🎵 {os.path.basename(path)}")
        self._stt_src = path

        def done(r):
            self.transcript = r
            self.stt_text.setPlainText(r["text"])
            self.status.setText(f"✅ ਲਿਖਤ ({r['engine']}) · {len(r['segments'])} ਹਿੱਸੇ · ਸੇਵ: {r['files']['txt']}")
        self.run_job(ml.transcribe, path, self.stt_lang.currentData(), self.stt_eng.currentData(),
                     self.stt_model.currentData(), on_done=done, busy="📝 ਸੁਣ ਕੇ ਲਿਖ ਰਿਹਾ ਹਾਂ…")

    def _save_text(self, text, ext, name="ਲਿਖਤ"):
        if not text.strip():
            return
        p = pick_save(self, "ਕਿੱਥੇ ਸੇਵ ਕਰਾਂ?", name + ext, f"(*{ext})")
        if p:
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            self.status.setText(f"💾 {p}")

    def _save_srt(self):
        if not self.transcript:
            self.status.setText("ਪਹਿਲਾਂ ਲਿਖਤ ਬਣਾਓ")
            return
        save_copy(self, self.transcript["files"]["srt"])

    def _srt_to_video(self):
        if not self.transcript:
            self.status.setText("ਪਹਿਲਾਂ ਲਿਖਤ ਬਣਾਓ")
            return
        src = getattr(self, "_stt_src", "")
        if src.lower().endswith(ml.VIDEO_EXT):
            self._open_in_video(src)
            self.v_srt = self.transcript["files"]["srt"]
            self.v_srt_lbl.setText(os.path.basename(self.v_srt))
            self.status.setText("ਵੀਡੀਓ Editor ਵਿੱਚ subtitles ਤਿਆਰ — 'Subtitles ਲਾਓ' ਦਬਾਓ")
        else:
            self.tabs.setCurrentIndex(5)
            self.a2v_audio = src
            self.a2v_lbl.setText(f"🎵 {os.path.basename(src)}")
            self.a2v_srt_path = self.transcript["files"]["srt"]
            self.a2v_srt.setCurrentIndex(2)
            self.status.setText("ਆਵਾਜ਼→ਵੀਡੀਓ ਵਿੱਚ subtitles ਤਿਆਰ — 'ਵੀਡੀਓ ਬਣਾਓ' ਦਬਾਓ")

    # ═════════════ 🗣 ਲਿਖਤ→ਆਵਾਜ਼ ═════════════
    def _tab_tts(self):
        w = QWidget()
        L = QVBoxLayout(w)
        self.tts_text = QTextEdit()
        self.tts_text.setPlaceholderText("ਇੱਥੇ ਪੰਜਾਬੀ (ਜਾਂ ਕੋਈ ਵੀ) ਲਿਖਤ ਲਿਖੋ ਜਾਂ paste ਕਰੋ…")
        L.addWidget(self.tts_text, 1)
        self.tts_eng = QComboBox()
        for k, v in ml.TTS_ENGINES.items():
            self.tts_eng.addItem(v, k)
        self.tts_voice = QLineEdit()
        self.tts_voice.setPlaceholderText("ਆਵਾਜ਼ (ਵਿਕਲਪਿਕ, ਜਿਵੇਂ pa_male)")
        self.tts_voice.setFixedWidth(200)
        L.addLayout(_row(btn("📄 ਫਾਈਲ ਤੋਂ ਲਿਖਤ", None, slot=self._tts_load), QLabel("Engine:"), self.tts_eng,
                         self.tts_voice))
        self.tts_title = QLineEdit()
        self.tts_title.setPlaceholderText("ਵੀਡੀਓ ਦਾ ਸਿਰਲੇਖ (ਵਿਕਲਪਿਕ)")
        self.tts_size = QComboBox()
        for k, v in ml.SIZE_LABELS.items():
            self.tts_size.addItem(v, k)
        self.tts_img = None
        self.tts_img_lbl = QLabel("ਪਿਛੋਕੜ: ਸਾਦਾ")
        L.addLayout(_row(btn("🗣 ਆਵਾਜ਼ ਬਣਾਓ", "#F4A848", slot=self._tts), btn("🎞 ਵੀਡੀਓ ਬਣਾਓ", "#00aaff", slot=self._t2v),
                         self.tts_title, self.tts_size,
                         btn("🖼 ਪਿਛੋਕੜ ਤਸਵੀਰ", None, slot=self._tts_pick_img), self.tts_img_lbl))
        self.tts_out = QLabel("—")
        self.tts_out.setWordWrap(True)
        L.addWidget(self.tts_out)
        self._tts_last = None
        L.addLayout(self._actions(lambda: self._tts_last, stems=False, stt=False))
        L.addWidget(_small("ਆਵਾਜ਼ ਤੁਹਾਡੇ ਆਡੀਓਬੁੱਕ ਵਾਲੇ narrators ਨਾਲ ਬਣਦੀ ਹੈ (ਉਹੀ Python ਜਿਸ ਵਿੱਚ ਕਿਤਾਬਾਂ ਬਣਦੀਆਂ ਹਨ). "
                           "ਹਰ ਵਾਕ ਦਾ ਸਮਾਂ ਮਾਪਿਆ ਜਾਂਦਾ ਹੈ, ਇਸ ਲਈ .srt subtitles ਆਪੇ ਨਾਲ ਬਣਦੇ ਹਨ."))
        return w

    def _tts_load(self):
        p = pick_open(self, "ਲਿਖਤ ਫਾਈਲ", "text")
        if p:
            with open(p, encoding="utf-8", errors="ignore") as f:
                self.tts_text.setPlainText(f.read())

    def _tts_pick_img(self):
        p = pick_open(self, "ਪਿਛੋਕੜ ਤਸਵੀਰ", "image")
        self.tts_img = p or None
        self.tts_img_lbl.setText(f"ਪਿਛੋਕੜ: {os.path.basename(p)}" if p else "ਪਿਛੋਕੜ: ਸਾਦਾ")

    def _tts(self):
        txt = self.tts_text.toPlainText().strip()
        if not txt:
            self.status.setText("ਪਹਿਲਾਂ ਲਿਖਤ ਲਿਖੋ")
            return

        def done(r):
            self._tts_last = r["path"]
            self.tts_out.setText(f"✅ {r['path']}  ·  {r['engine']}  ·  subtitles: {r['srt']}")
        self.run_job(ml.text_to_audio, txt, self.tts_eng.currentData(), self.tts_voice.text().strip() or None,
                     on_done=done, busy="🗣 ਆਵਾਜ਼ ਬਣ ਰਹੀ ਹੈ…")

    def _t2v(self):
        txt = self.tts_text.toPlainText().strip()
        if not txt:
            self.status.setText("ਪਹਿਲਾਂ ਲਿਖਤ ਲਿਖੋ")
            return

        def done(r):
            self._tts_last = r["video"]
            self.tts_out.setText(f"✅ ਵੀਡੀਓ: {r['video']}\n   ਆਵਾਜ਼: {r['audio']} · subtitles: {r['srt']}")
        self.run_job(ml.text_to_video, txt, self.tts_eng.currentData(), self.tts_voice.text().strip() or None,
                     self.tts_title.text().strip(), self.tts_size.currentData(), self.tts_img,
                     on_done=done, busy="🎞 ਲਿਖਤ ਤੋਂ ਵੀਡੀਓ ਬਣ ਰਹੀ ਹੈ…")

    # ═════════════ 🧾 ਸਾਰ ═════════════
    def _tab_sum(self):
        w = QWidget()
        L = QVBoxLayout(w)
        self.sum_drop = DropZone("⬆ ਆਵਾਜ਼ / ਵੀਡੀਓ / .srt / .txt ਇੱਥੇ ਖਿੱਚੋ ਜਾਂ ਚੁਣੋ", "any")
        self.sum_drop.files.connect(lambda fs: self._sum_file(fs[0]))
        self.sum_drop.drop_label = "🧾 ਸਾਰ ਬਣਾਓ"
        L.addWidget(self.sum_drop)
        self.sum_detail = QComboBox()
        self.sum_detail.addItem("ਛੋਟਾ (5-7 ਗੱਲਾਂ)", "short")
        self.sum_detail.addItem("ਵਿਸਥਾਰ (10-15)", "detailed")
        self.sum_lang = self._lang_combo()
        L.addLayout(_row(QLabel("ਸਾਰ:"), self.sum_detail, QLabel("ਭਾਸ਼ਾ:"), self.sum_lang,
                         btn("📝 ਉੱਪਰਲੀ ਲਿਖਤ ਦਾ ਸਾਰ", None, slot=self._sum_from_stt)))
        self.sum_text = QTextEdit()
        L.addWidget(self.sum_text, 1)
        L.addLayout(_row(btn("💾 ਸਾਰ ਸੇਵ (.md)", "#00ff88", slot=lambda: self._save_text(
            self.sum_text.toPlainText(), ".md", "ਸਾਰ"))))
        return w

    def _show_summary(self, md):
        try:
            self.sum_text.setMarkdown(md)
        except Exception:
            self.sum_text.setPlainText(md)

    def _sum_file(self, path):
        self.tabs.setCurrentIndex(3)
        self.sum_drop.lbl.setText(f"📄 {os.path.basename(path)}")
        lang, detail = self.sum_lang.currentData(), self.sum_detail.currentData()
        if path.lower().endswith((".txt", ".md")):
            with open(path, encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            self.run_job(ml.summarize, txt, None, lang, detail, os.path.basename(path),
                         on_done=lambda r: (self._show_summary(r["markdown"]), self.status.setText(f"✅ {r['engine']}")),
                         busy="🧾 ਸਾਰ…")
            return
        self.run_job(ml.summarize_media, path, lang, detail,
                     on_done=lambda r: (self._show_summary(r["summary"]), self.status.setText(f"✅ ਸਾਰ ਸੇਵ: {r['file']}")),
                     busy="🧾 ਸੁਣ ਕੇ ਸਾਰ ਬਣਾ ਰਿਹਾ ਹਾਂ…")

    def _sum_from_stt(self):
        txt = self.stt_text.toPlainText().strip()
        if not txt:
            self.status.setText("ਪਹਿਲਾਂ 📝 ਆਵਾਜ਼→ਲਿਖਤ ਵਿੱਚ ਲਿਖਤ ਬਣਾਓ")
            return
        self.tabs.setCurrentIndex(3)
        segs = self.transcript["segments"] if self.transcript else None
        self.run_job(ml.summarize, txt, segs, self.sum_lang.currentData(), self.sum_detail.currentData(), "",
                     on_done=lambda r: (self._show_summary(r["markdown"]), self.status.setText(f"✅ {r['engine']}")),
                     busy="🧾 ਸਾਰ…")

    # ═════════════ 🎬 ਵੀਡੀਓ Editor ═════════════
    def _tab_video(self):
        w = QWidget()
        L = QVBoxLayout(w)
        self.v_hist = []                          # ਹਰ ਕਦਮ ਦੀ ਫਾਈਲ (undo)
        self.v_srt = None
        top = QHBoxLayout()
        top.addWidget(btn("📂 ਵੀਡੀਓ ਖੋਲ੍ਹੋ", "#00aaff", slot=lambda: self._open_in_video(pick_open(self, "ਵੀਡੀਓ", "media"))))
        self.v_info = QLabel("ਕੋਈ ਵੀਡੀਓ ਨਹੀਂ")
        self.v_info.setStyleSheet("color:#8a8fb0;font-size:11px;")
        top.addWidget(self.v_info, 1)
        top.addWidget(btn("↩ ਪਿਛਲਾ", None, tip="ਆਖ਼ਰੀ ਕਦਮ ਵਾਪਸ", slot=self._v_undo))
        top.addWidget(btn("💾 ਸੇਵ ਕਰੋ…", "#00ff88", slot=lambda: self._v_cur() and save_copy(self, self._v_cur())))
        top.addWidget(btn("📂", None, slot=lambda: self._v_cur() and reveal(self._v_cur())))
        L.addLayout(top)

        sp = QSplitter(Qt.Horizontal)
        L.addWidget(sp, 1)
        # preview
        pv = QWidget()
        P = QVBoxLayout(pv)
        if VIDEO_OK and vt.GVIDEO_OK:
            self.vw = vt.VideoView()
            self.vw.setMinimumSize(320, 180)
            P.addWidget(self.vw, 1)
            self.vplayer = Player(self, self.vw.video_output)
        elif VIDEO_OK:
            self.vw = QVideoWidget()
            self.vw.setMinimumSize(320, 180)
            self.vw.setStyleSheet("background:#000;")
            P.addWidget(self.vw, 1)
            self.vplayer = Player(self, self.vw)
        else:
            self.vw = None
            P.addWidget(QLabel("ਇੱਥੇ preview ਨਹੀਂ ਚੱਲ ਸਕਦੀ — '▶' ਨਾਲ QuickTime ਵਿੱਚ ਖੋਲ੍ਹੋ"), 1)
            self.vplayer = Player(self)
        self.v_pos = QSlider(Qt.Horizontal)
        self.v_pos.setRange(0, 1000)
        self.v_pos.sliderMoved.connect(lambda v: self.vplayer.seek(v / 1000 * self._v_dur()))
        self.v_time = QLabel("0:00.00 / 0:00.00")
        self.v_time.setStyleSheet("font-family:Menlo,monospace;color:#F4A848;")
        self.vplayer.position.connect(self._v_on_pos)
        self.v_in = QLineEdit("0")
        self.v_out = QLineEdit("")
        for e in (self.v_in, self.v_out):
            e.setFixedWidth(80)
            e.textChanged.connect(lambda _t: self._v_sync_inout())
        P.addWidget(self.v_pos)
        self.v_tl = vt.Timeline(ffmpeg=ml.FFMPEG)
        self.v_tl.setToolTip("S = ਪਲੇਹੈੱਡ ਤੇ ਕੱਟੋ · Delete = ਚੁਣਿਆ ਹਿੱਸਾ ਹਟਾਓ · I / O = ਸ਼ੁਰੂ / ਅੰਤ · ਪੀਲੇ ਨਿਸ਼ਾਨ ਖਿੱਚੋ")
        self.v_tl.seek.connect(lambda t: self.vplayer.seek(t))
        self.v_tl.inout_changed.connect(self._v_tl_inout)
        self.v_tl.segments_changed.connect(self._v_tl_changed)
        P.addWidget(self.v_tl)
        self.v_apply = btn("✔ ਕੱਟ ਲਾਗੂ ਕਰੋ", "#00ff88", tip="ਹਟਾਏ ਹਿੱਸੇ ਕੱਢ ਕੇ ਬਾਕੀ ਜੋੜੋ (ਇੱਕੋ ਵਾਰ)", slot=self._v_apply_cuts)
        self.v_apply.setEnabled(False)
        self.v_safe = QCheckBox("📱 9:16 safe zone")
        self.v_safe.setToolTip("TikTok/Reels/Shorts ਦੇ ਬਟਨ ਅਤੇ ਲਿਖਤ ਇਹਨਾਂ ਥਾਵਾਂ ਨੂੰ ਢੱਕਦੇ ਹਨ — ਇੱਥੇ ਲਿਖਤ ਜਾਂ ਚਿਹਰਾ ਨਾ ਰੱਖੋ")
        self.v_safe.toggled.connect(lambda on: hasattr(self.vw, "set_safe_zone") and self.vw.set_safe_zone(on))
        P.addLayout(_row(btn("✂ ਕੱਟੋ (S)", None, tip="ਪਲੇਹੈੱਡ ਵਾਲੀ ਥਾਂ ਤੇ ਵੀਡੀਓ ਦੋ ਹਿੱਸਿਆਂ ਵਿੱਚ", slot=lambda: self.v_tl.split_at()),
                         btn("🗑 ਹਿੱਸਾ ਹਟਾਓ", None, tip="ਚੁਣਿਆ ਹਿੱਸਾ ਹਟਾਓ / ਵਾਪਸ ਲਿਆਓ (Delete)", slot=lambda: self.v_tl.toggle_remove()),
                         btn("ਕੱਟ ਮਿਟਾਓ", None, tip="ਸਾਰੇ ਕੱਟ ਅਤੇ ਹਟਾਏ ਹਿੱਸੇ ਭੁੱਲ ਜਾਓ", slot=lambda: self.v_tl.clear_edits()),
                         self.v_apply, self.v_safe))
        P.addLayout(_row(btn("▶/⏸", "#F4A848", slot=self._v_play), btn("■", None, slot=self.vplayer.stop), self.v_time))
        P.addLayout(_row(btn("⏮ ਸ਼ੁਰੂ ਇੱਥੇ", None, tip="ਹੁਣ ਵਾਲਾ ਸਮਾਂ = ਸ਼ੁਰੂ (In)",
                             slot=lambda: self.v_in.setText(ml.fmt_time(self.vplayer.pos_sec()))), self.v_in,
                         QLabel("→"), self.v_out,
                         btn("ਅੰਤ ਇੱਥੇ ⏭", None, tip="ਹੁਣ ਵਾਲਾ ਸਮਾਂ = ਅੰਤ (Out)",
                             slot=lambda: self.v_out.setText(ml.fmt_time(self.vplayer.pos_sec())))))
        P.addWidget(_small("ਸਮਾਂ ਇਉਂ ਲਿਖੋ: 1:23.5 ਜਾਂ 83.5 (ਸਕਿੰਟ). ਖ਼ਾਲੀ ਅੰਤ = ਵੀਡੀਓ ਦਾ ਅੰਤ."))
        self.v_hist_list = QListWidget()
        self.v_hist_list.setMaximumHeight(110)
        self.v_hist_list.currentRowChanged.connect(self._v_pick_hist)
        P.addWidget(QLabel("ਕਦਮ (ਕਿਸੇ ਤੇ ਦਬਾਓ ਤਾਂ ਉਹ ਰੂਪ):"))
        P.addWidget(self.v_hist_list)
        sp.addWidget(pv)

        # ਕੰਮ
        ops = QWidget()
        G = QGridLayout(ops)
        r = 0

        def sec(title):
            nonlocal r
            lb = QLabel(f"<b style='color:#F4A848'>{title}</b>")
            G.addWidget(lb, r, 0, 1, 4)
            r += 1
        sec("✂️ ਕੱਟ")
        G.addWidget(btn("In→Out ਰੱਖੋ", None, slot=lambda: self._v_op(ml.trim, self._t(self.v_in), self._t(self.v_out, True))), r, 0)
        G.addWidget(btn("In→Out ਹਟਾਓ", None, slot=lambda: self._v_op(ml.cut_out, self._t(self.v_in), self._t(self.v_out, True))), r, 1)
        self.v_sil = QDoubleSpinBox()
        self.v_sil.setRange(-70, -10)
        self.v_sil.setValue(-35)
        self.v_sil.setSuffix(" dB")
        G.addWidget(btn("🤫 ਚੁੱਪਾਂ ਹਟਾਓ", None, tip="ਕਥਾ/ਗੱਲਬਾਤ: 0.6s ਤੋਂ ਲੰਬੀਆਂ ਚੁੱਪਾਂ ਕੱਟੋ (jump-cut)",
                        slot=lambda: self._v_op(lambda s: ml.remove_silence(s, self.v_sil.value())[0])), r, 2)
        G.addWidget(self.v_sil, r, 3)
        r += 1
        G.addWidget(btn("➕ ਹੋਰ clips ਅਖ਼ੀਰ ਜੋੜੋ…", None, slot=self._v_join), r, 0, 1, 2)
        G.addWidget(btn("🎬 ਦ੍ਰਿਸ਼ ਲੱਭੋ", None, slot=self._v_scenes), r, 2)
        G.addWidget(btn("🖼 Thumbnail (ਹੁਣ ਵਾਲਾ)", None, slot=self._v_thumb), r, 3)
        r += 1
        sec("📐 ਆਕਾਰ / ਰਫ਼ਤਾਰ / ਘੁਮਾਓ")
        self.v_size = QComboBox()
        for k, v in ml.SIZE_LABELS.items():
            self.v_size.addItem(v, k)
        self.v_mode = QComboBox()
        self.v_mode.addItem("ਪੂਰੀ ਤਸਵੀਰ (ਧੁੰਦਲਾ ਪਿਛੋਕੜ)", "fit")
        self.v_mode.addItem("ਸਕਰੀਨ ਭਰੋ (ਕਿਨਾਰੇ ਕੱਟੋ)", "crop")
        self.v_mode.addItem("ਕਾਲੀਆਂ ਪੱਟੀਆਂ", "pad")
        G.addWidget(self.v_size, r, 0)
        G.addWidget(self.v_mode, r, 1)
        G.addWidget(btn("ਆਕਾਰ ਬਦਲੋ", None, slot=lambda: self._v_op(ml.resize, self.v_size.currentData(),
                                                                       self.v_mode.currentData())), r, 2)
        r += 1
        self.v_speed = QDoubleSpinBox()
        self.v_speed.setRange(0.25, 4)
        self.v_speed.setValue(1.5)
        self.v_speed.setSingleStep(0.25)
        self.v_speed.setSuffix("×")
        G.addWidget(self.v_speed, r, 0)
        G.addWidget(btn("ਰਫ਼ਤਾਰ", None, slot=lambda: self._v_op(ml.speed, self.v_speed.value())), r, 1)
        G.addWidget(btn("↻ 90°", None, slot=lambda: self._v_op(ml.rotate, "90")), r, 2)
        G.addWidget(btn("⇋ ਸ਼ੀਸ਼ਾ", None, slot=lambda: self._v_op(ml.rotate, "hflip")), r, 3)
        r += 1
        sec("🔊 ਆਵਾਜ਼")
        self.v_gain = QDoubleSpinBox()
        self.v_gain.setRange(-30, 30)
        self.v_gain.setValue(3)
        self.v_gain.setSuffix(" dB")
        G.addWidget(self.v_gain, r, 0)
        G.addWidget(btn("ਉੱਚਾਈ", None, slot=lambda: self._v_op(ml.volume, self.v_gain.value())), r, 1)
        G.addWidget(btn("📏 YouTube ਉੱਚਾਈ", None, tip="-14 LUFS", slot=lambda: self._v_op(lambda s: ml.volume(s, normalize=True))), r, 2)
        G.addWidget(btn("🔇 ਆਵਾਜ਼ ਹਟਾਓ", None, slot=lambda: self._v_op(lambda s: ml.volume(s, mute=True))), r, 3)
        r += 1
        self.v_mdb = QDoubleSpinBox()
        self.v_mdb.setRange(-40, 0)
        self.v_mdb.setValue(-14)
        self.v_mdb.setSuffix(" dB")
        G.addWidget(btn("🎵 ਪਿਛੋਕੜ ਸੰਗੀਤ ਮਿਲਾਓ…", None, tip="ਬੋਲਾਂ ਹੇਠ ਆਪੇ ਨੀਵਾਂ (ducking)",
                        slot=lambda: self._v_audio("mix")), r, 0, 1, 2)
        G.addWidget(self.v_mdb, r, 2)
        G.addWidget(btn("🔁 ਆਵਾਜ਼ ਬਦਲੋ…", None, slot=lambda: self._v_audio("replace")), r, 3)
        r += 1
        G.addWidget(btn("🎧 ਆਵਾਜ਼ ਕੱਢੋ (mp3)", None, slot=self._v_extract), r, 0, 1, 2)
        self.v_fi = QDoubleSpinBox()
        self.v_fi.setValue(1.0)
        self.v_fi.setSuffix(" s")
        self.v_fo = QDoubleSpinBox()
        self.v_fo.setValue(1.5)
        self.v_fo.setSuffix(" s")
        G.addWidget(btn("Fade ਅੰਦਰ/ਬਾਹਰ", None, slot=lambda: self._v_op(ml.fade, self.v_fi.value(), self.v_fo.value())), r, 2)
        G.addLayout(_row(self.v_fi, self.v_fo, stretch_last=True), r, 3)
        r += 1
        sec("🔤 ਲਿਖਤ / Subtitles")
        self.v_text = QLineEdit()
        self.v_text.setPlaceholderText("ਸਿਰਲੇਖ (ਗੁਰਮੁਖੀ ਠੀਕ) — In→Out ਸਮੇਂ ਵਿੱਚ ਦਿਸੇਗਾ")
        self.v_tpos = QComboBox()
        self.v_tpos.addItem("ਹੇਠਾਂ", "bottom")
        self.v_tpos.addItem("ਉੱਪਰ", "top")
        self.v_tpos.addItem("ਵਿਚਕਾਰ", "middle")
        G.addWidget(self.v_text, r, 0, 1, 2)
        G.addWidget(self.v_tpos, r, 2)
        G.addWidget(btn("ਲਿਖਤ ਲਾਓ", None, slot=lambda: self.v_text.text().strip() and self._v_op(
            ml.add_text, self.v_text.text().strip(), self._t(self.v_in), self._t(self.v_out, True), self.v_tpos.currentData())), r, 3)
        r += 1
        G.addWidget(btn("📝 Subtitles ਆਪੇ ਬਣਾਓ", None, tip="ਆਵਾਜ਼→ਲਿਖਤ ਨਾਲ .srt", slot=self._v_auto_srt), r, 0)
        G.addWidget(btn("📄 .srt ਚੁਣੋ", None, slot=self._v_pick_srt), r, 1)
        self.v_srt_lbl = QLabel("—")
        self.v_srt_lbl.setStyleSheet("color:#8a8fb0;font-size:11px;")
        G.addWidget(self.v_srt_lbl, r, 2)
        self.v_burn = QCheckBox("ਤਸਵੀਰ ਵਿੱਚ ਪੱਕੇ")
        self.v_burn.setChecked(True)
        G.addWidget(self.v_burn, r, 3)
        r += 1
        self.v_sstyle = QComboBox()
        self.v_sstyle.addItem("ਪੂਰੀਆਂ ਲਾਈਨਾਂ", "lines")
        self.v_sstyle.addItem("Shorts: 1-3 ਵੱਡੇ ਸ਼ਬਦ", "shorts")
        self.v_sstyle.setToolTip("Shorts/Reels/TikTok ਵਾਂਗ: ਇੱਕ ਵਾਰ 1-3 ਸ਼ਬਦ, ਵੱਡੇ, ਐਪ ਦੇ ਬਟਨਾਂ ਤੋਂ ਉੱਪਰ")
        G.addWidget(self.v_sstyle, r, 0)
        G.addWidget(btn("Subtitles ਲਾਓ", "#00aaff", slot=lambda: self.v_srt and self._v_op(
            ml.subtitles, self.v_srt, self.v_burn.isChecked(), None, None, self.v_sstyle.currentData())), r, 1)
        G.addWidget(btn("📥 Stems (ਆਵਾਜ਼/ਸੰਗੀਤ ਵੱਖ)", None, slot=lambda: self._v_cur() and self.send_to_stems.emit(self._v_cur())), r, 2, 1, 2)
        r += 1
        G.setRowStretch(r, 1)
        sp.addWidget(ops)
        sp.setSizes([520, 520])
        return w

    def _t(self, edit, end=False):
        t = edit.text().strip()
        if not t:
            return None if end else 0.0
        try:
            return ml.parse_time(t)
        except ValueError:
            return None if end else 0.0

    def _v_cur(self):
        return self.v_hist[-1] if self.v_hist else None

    def _v_dur(self):
        return getattr(self, "_v_duration", 0.0) or 1.0

    def _open_in_video(self, path):
        if not path:
            return
        self.tabs.setCurrentIndex(4)
        self.v_hist = [path]
        self._v_show(path)

    def _v_show(self, path, label=None):
        try:
            inf = ml.probe(path)
        except Exception as e:
            QMessageBox.warning(self, "ਖੁੱਲ੍ਹੀ ਨਹੀਂ", str(e))
            return
        self._v_duration = inf["duration"]
        self.v_info.setText(f"{os.path.basename(path)} · {ml.fmt_time(inf['duration'])} · "
                            f"{inf['width']}×{inf['height']} · {inf['fps']} fps · {inf['size_mb']} MB"
                            + ("" if inf["has_audio"] else " · ਆਵਾਜ਼ ਨਹੀਂ"))
        self.v_tl.set_video(path, inf["duration"])
        self.v_out.setText("")
        self.v_in.setText("0")
        self.v_safe.setChecked(inf["height"] > inf["width"] * 1.3)
        self.vplayer.load(path)
        self.v_hist_list.blockSignals(True)
        if label is not None or self.v_hist_list.count() != len(self.v_hist):
            self.v_hist_list.clear()
            for i, p in enumerate(self.v_hist):
                self.v_hist_list.addItem(("📼 ਅਸਲ: " if i == 0 else f"{i}. ") + os.path.basename(p))
        self.v_hist_list.setCurrentRow(len(self.v_hist) - 1)
        self.v_hist_list.blockSignals(False)

    def _v_pick_hist(self, i):
        if 0 <= i < len(self.v_hist):
            self.v_hist = self.v_hist[:i + 1]
            self._v_show(self.v_hist[-1], label="")

    def _v_undo(self):
        if len(self.v_hist) > 1:
            self.v_hist.pop()
            self._v_show(self.v_hist[-1], label="")

    def _v_on_pos(self, s):
        d = self._v_dur()
        self.v_time.setText(f"{ml.fmt_time(s)} / {ml.fmt_time(d)}")
        if not self.v_pos.isSliderDown():
            self.v_pos.setValue(int(s / d * 1000))
        self.v_tl.set_playhead(s)

    def _v_play(self):
        if not self._v_cur():
            return
        if self.vplayer.native:
            self.vplayer.toggle()
        else:
            open_path(self._v_cur())

    def _v_op(self, fn, *a):
        src = self._v_cur()
        if not src:
            self.status.setText("ਪਹਿਲਾਂ ਵੀਡੀਓ ਖੋਲ੍ਹੋ")
            return
        self.vplayer.stop()

        def done(out):
            self.v_hist.append(out)
            self._v_show(out, label="")
            self.status.setText(f"✅ ਨਵਾਂ ਰੂਪ: {os.path.basename(out)} (↩ ਪਿਛਲਾ ਨਾਲ ਵਾਪਸ)")
        self.run_job(fn, src, *a, on_done=done, busy="🎬 ਕੰਮ ਚੱਲ ਰਿਹਾ ਹੈ…")

    def _v_tl_inout(self, a, b):
        self.v_in.blockSignals(True)
        self.v_out.blockSignals(True)
        self.v_in.setText(ml.fmt_time(a))
        self.v_out.setText("" if b >= self.v_tl.dur - 0.01 else ml.fmt_time(b))
        self.v_in.blockSignals(False)
        self.v_out.blockSignals(False)

    def _v_sync_inout(self):
        if hasattr(self, "v_tl"):
            self.v_tl.set_inout(self._t(self.v_in), self._t(self.v_out, True))

    def _v_tl_changed(self):
        n = len(self.v_tl.removed)
        self.v_apply.setEnabled(n > 0)
        self.v_apply.setText(f"✔ ਕੱਟ ਲਾਗੂ ਕਰੋ ({n})" if n else "✔ ਕੱਟ ਲਾਗੂ ਕਰੋ")

    def _v_apply_cuts(self):
        keep = self.v_tl.kept_segments()
        if self.v_tl.has_edits() and keep:
            self._v_op(lambda s: ml.keep_segments(s, keep, tag="cuts", fade=0.01))

    def _v_join(self):
        if not self._v_cur():
            return
        ps = pick_open(self, "ਜੋੜਨ ਲਈ clips (ਤਰਤੀਬ ਨਾਲ)", "media", multi=True)
        if ps:
            self._v_op(lambda s: ml.concat([s] + ps, size="auto"))

    def _v_audio(self, mode):
        p = pick_open(self, "ਆਵਾਜ਼ / ਸੰਗੀਤ ਫਾਈਲ", "audio")
        if p:
            self._v_op(ml.set_audio, p, mode, self.v_mdb.value())

    def _v_extract(self):
        if self._v_cur():
            self.run_job(ml.extract_audio, self._v_cur(), "mp3",
                         on_done=lambda p: (self.status.setText(f"🎧 {p}"), save_copy(self, p)))

    def _v_scenes(self):
        if self._v_cur():
            self.run_job(ml.scenes, self._v_cur(), on_done=lambda ts: QMessageBox.information(
                self, "ਦ੍ਰਿਸ਼ ਬਦਲਣ ਦੇ ਸਮੇਂ", ("\n".join(ml.fmt_time(t) for t in ts[:200]) or "ਕੋਈ ਸਾਫ਼ ਬਦਲਾਅ ਨਹੀਂ ਮਿਲਿਆ")
                + "\n\nਕੋਈ ਸਮਾਂ In/Out ਵਿੱਚ ਲਿਖ ਕੇ ਉਹ ਹਿੱਸਾ ਕੱਟ ਸਕਦੇ ਹੋ."), busy="🎬 ਦ੍ਰਿਸ਼ ਲੱਭ ਰਿਹਾ ਹਾਂ…")

    def _v_thumb(self):
        if self._v_cur():
            self.run_job(ml.thumbnail, self._v_cur(), self.vplayer.pos_sec() or None,
                         on_done=lambda p: (open_path(p), self.status.setText(f"🖼 {p}")))

    def _v_pick_srt(self):
        p = pick_open(self, ".srt ਫਾਈਲ", "srt")
        if p:
            self.v_srt = p
            self.v_srt_lbl.setText(os.path.basename(p))

    def _v_auto_srt(self):
        src = self._v_cur()
        if not src:
            return

        def done(r):
            self.v_srt = r["files"]["srt"]
            self.v_srt_lbl.setText(f"{os.path.basename(self.v_srt)} ({len(r['segments'])})")
            self.status.setText("✅ subtitles ਬਣੇ — ਹੁਣ 'Subtitles ਲਾਓ' (ਪਹਿਲਾਂ .srt ਖੋਲ੍ਹ ਕੇ ਸੁਧਾਰ ਵੀ ਸਕਦੇ ਹੋ)")
        self.run_job(ml.transcribe, src, self.stt_lang.currentData() if hasattr(self, "stt_lang") else "pa",
                     on_done=done, busy="📝 subtitles ਲਈ ਸੁਣ ਰਿਹਾ ਹਾਂ…")

    # ═════════════ 🎞 ਆਵਾਜ਼→ਵੀਡੀਓ ═════════════
    def _tab_a2v(self):
        w = QWidget()
        L = QVBoxLayout(w)
        self.a2v_audio, self.a2v_img, self.a2v_srt_path, self._a2v_last = None, None, None, None
        d = DropZone("⬆ ਕੀਰਤਨ / ਕਥਾ / ਗੀਤ ਦੀ ਆਵਾਜ਼ ਇੱਥੇ ਖਿੱਚੋ ਜਾਂ ਚੁਣੋ", "audio")
        self.a2v_lbl = d.lbl
        d.drop_label = "🎞 ਆਵਾਜ਼→ਵੀਡੀਓ (ਤਸਵੀਰ + ਲਹਿਰਾਂ + subtitles)"
        d.files.connect(lambda fs: (setattr(self, "a2v_audio", fs[0]), self.a2v_lbl.setText(f"🎵 {os.path.basename(fs[0])}")))
        L.addWidget(d)
        self.a2v_title = QLineEdit()
        self.a2v_title.setPlaceholderText("ਸਿਰਲੇਖ (ਜਿਵੇਂ: ਆਸਾ ਕੀ ਵਾਰ — ਭਾਈ …)")
        L.addWidget(self.a2v_title)
        self.a2v_size = QComboBox()
        for k, v in ml.SIZE_LABELS.items():
            self.a2v_size.addItem(v, k)
        self.a2v_waves = QCheckBox("ਆਵਾਜ਼ ਦੀਆਂ ਲਹਿਰਾਂ")
        self.a2v_waves.setChecked(True)
        self.a2v_img_lbl = QLabel("ਪਿਛੋਕੜ: ਗੂੜ੍ਹਾ ਨੀਲਾ")
        self.a2v_srt = QComboBox()
        self.a2v_srt.addItems(["subtitles ਨਹੀਂ", "subtitles ਆਪੇ ਬਣਾਓ (ਆਵਾਜ਼→ਲਿਖਤ)", "ਤਿਆਰ .srt ਵਰਤੋ"])
        L.addLayout(_row(self.a2v_size, self.a2v_waves, btn("🖼 ਤਸਵੀਰ", None, slot=self._a2v_pick_img), self.a2v_img_lbl))
        L.addLayout(_row(self.a2v_srt, btn("📄 .srt ਚੁਣੋ", None, slot=self._a2v_pick_srt),
                         btn("🎞 ਵੀਡੀਓ ਬਣਾਓ", "#F4A848", slot=self._a2v)))
        self.a2v_out = QLabel("—")
        self.a2v_out.setWordWrap(True)
        L.addWidget(self.a2v_out)
        L.addLayout(self._actions(lambda: self._a2v_last, editor=False, stems=False, stt=False))
        L.addStretch()
        return w

    def _a2v_pick_img(self):
        p = pick_open(self, "ਪਿਛੋਕੜ ਤਸਵੀਰ", "image")
        self.a2v_img = p or None
        self.a2v_img_lbl.setText(f"ਪਿਛੋਕੜ: {os.path.basename(p)}" if p else "ਪਿਛੋਕੜ: ਗੂੜ੍ਹਾ ਨੀਲਾ")

    def _a2v_pick_srt(self):
        p = pick_open(self, ".srt", "srt")
        if p:
            self.a2v_srt_path = p
            self.a2v_srt.setCurrentIndex(2)

    def _a2v(self):
        if not self.a2v_audio:
            self.status.setText("ਪਹਿਲਾਂ ਆਵਾਜ਼ ਚੁਣੋ")
            return
        mode = self.a2v_srt.currentIndex()
        audio, img, title = self.a2v_audio, self.a2v_img, self.a2v_title.text().strip()
        size, waves, srt = self.a2v_size.currentData(), self.a2v_waves.isChecked(), self.a2v_srt_path
        lang = self.stt_lang.currentData() if hasattr(self, "stt_lang") else "pa"

        def job(progress=None):
            s = srt if mode == 2 else None
            if mode == 1:
                s = ml.transcribe(audio, lang, progress=lambda p, m: progress and progress(p * 0.5, m))["files"]["srt"]
            return ml.audio_to_video(audio, img, title, size, waves, s,
                                     progress=lambda p, m: progress and progress(50 + p * 0.5 if mode == 1 else p, m))

        def done(p):
            self._a2v_last = p
            self.a2v_out.setText(f"✅ {p}")
        self.run_job(job, on_done=done, busy="🎞 ਵੀਡੀਓ ਬਣ ਰਹੀ ਹੈ…")

    # ═════════════ 📚 ਲਾਇਬ੍ਰੇਰੀ ═════════════
    def _tab_lib(self):
        w = QWidget()
        L = QVBoxLayout(w)
        self.lib_kind = QComboBox()
        self.lib_kind.addItem("ਸਭ", None)
        for k, v in ml.KIND_LABELS.items():
            self.lib_kind.addItem(v, k)
        self.lib_kind.currentIndexChanged.connect(self._lib_refresh)
        L.addLayout(_row(self.lib_kind, btn("🔄", None, slot=self._lib_refresh),
                         btn("📂 ਸਾਰਾ ਫੋਲਡਰ", None, slot=lambda: (ml.LIB.mkdir(parents=True, exist_ok=True), reveal(ml.LIB)))))
        self.lib_list = QListWidget()
        self.lib_list.setSelectionMode(QListWidget.ExtendedSelection)
        self.lib_list.setToolTip("⌘-click / Shift-click ਨਾਲ ਕਈ ਫਾਈਲਾਂ ਚੁਣੋ, ਫਿਰ 🗑 ਚੁਣੀਆਂ ਮਿਟਾਓ ਦਬਾਓ")
        drag_out(self.lib_list, lambda pos: (self.lib_list.itemAt(pos).data(Qt.UserRole)
                                             if self.lib_list.itemAt(pos) is not None else None))
        L.addWidget(self.lib_list, 1)
        act = self._actions(lambda: self.lib_list.currentItem() and self.lib_list.currentItem().data(Qt.UserRole))
        L.addLayout(act)
        del_row = QHBoxLayout()
        del_row.addWidget(btn("☑ ਸਭ ਚੁਣੋ / ਹਟਾਓ", None, tip="Select / Deselect all files",
                              slot=lambda: toggle_select_all(self.lib_list)))
        del_row.addWidget(btn("🗑 ਚੁਣੀਆਂ ਮਿਟਾਓ (Trash)", "#c83748", fg="#fff",
                              tip="ਚੁਣੀਆਂ ਫਾਈਲਾਂ Mac ਦੇ Trash ਵਿੱਚ ਭੇਜੋ (ਵਾਪਸ ਲਿਆ ਸਕਦੇ ਹੋ)",
                              slot=self._lib_delete))
        del_row.addStretch()
        L.addLayout(del_row)
        return w

    def _lib_delete(self):
        paths = [it.data(Qt.UserRole) for it in self.lib_list.selectedItems() if it.data(Qt.UserRole)]
        if not paths:
            self.status.setText("ਪਹਿਲਾਂ ਸੂਚੀ ਵਿੱਚੋਂ 1 ਜਾਂ ਵੱਧ ਫਾਈਲਾਂ ਚੁਣੋ")
            return
        self.player.stop()
        deleted = trash_paths(self, paths)
        if deleted:
            self.status.setText(f"🗑 {len(deleted)} ਫਾਈਲਾਂ Trash ਵਿੱਚ ਭੇਜ ਦਿੱਤੀਆਂ")
            self._lib_refresh()

    def _lib_refresh(self):
        import time as _t
        self.lib_list.clear()
        for it in ml.list_library(self.lib_kind.currentData()):
            li = QListWidgetItem(f"{it['label']}  ·  {it['name']}  ·  {it['mb']} MB  ·  "
                                 f"{_t.strftime('%Y-%m-%d %H:%M', _t.localtime(it['mtime']))}")
            li.setData(Qt.UserRole, it["path"])
            self.lib_list.addItem(li)

    # ═════════════ 🩺 ਹਾਲ ═════════════
    def _tab_status(self):
        w = QWidget()
        L = QVBoxLayout(w)
        L.addWidget(_small("ਹਰ ਹਿੱਸੇ ਨੂੰ ਕਿਹੜਾ ਔਜ਼ਾਰ ਚਾਹੀਦਾ ਹੈ ਅਤੇ ਤੁਹਾਡੇ Mac ਉੱਤੇ ਲੱਗਾ ਹੈ ਜਾਂ ਨਹੀਂ. "
                           "ਜੋ ਨਹੀਂ ਲੱਗਾ, ਉਸ ਦੀ ਕਮਾਂਡ Terminal ਵਿੱਚ ਇੱਕ ਵਾਰ ਚਲਾਓ (ਜਾਂ ਹੇਠਲੇ ਬਟਨ)."))
        self.st_box = logbox()
        L.addWidget(self.st_box, 1)
        L.addLayout(_row(btn("🔄 ਜਾਂਚ ਕਰੋ", "#00aaff", slot=self._status),
                         btn("📦 faster-whisper ਲਾਓ", None, tip="ਆਵਾਜ਼→ਲਿਖਤ (Studio ਦੇ .venv ਵਿੱਚ)",
                             slot=lambda: self._pip([sys.executable, "-m", "pip", "install", "faster-whisper"])),
                         btn("📦 yt-dlp + deno ਲਾਓ (brew)", None, slot=lambda: self._pip(
                             ["brew", "install", "yt-dlp", "deno"] if shutil.which("brew") else
                             [sys.executable, "-c", "raise SystemExit('Homebrew ਨਹੀਂ ਮਿਲਿਆ: https://brew.sh')"]))))
        return w

    def _status(self):
        def done(st):
            lines = []
            for k, (ok, what, how) in st.items():
                lines.append(f"{'✅' if ok else '❌'}  {k}  —  {what}" + ("" if ok else f"\n      ਲਾਓ:  {how}"))
            self.st_box.setPlainText("\n".join(lines))
        self.run_job(ml.status, on_done=done, busy="🩺 ਜਾਂਚ…")

    def _pip(self, cmd):
        def job(progress=None):
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError((r.stderr or r.stdout)[-1200:])
            ml._CACHE.clear()
            return (r.stdout or "")[-600:]
        self.run_job(job, on_done=lambda out: (self.st_box.append("\n✅ ਲੱਗ ਗਿਆ\n" + out), self._status()),
                     busy="📦 ਲੱਗ ਰਿਹਾ ਹੈ (ਕੁਝ ਮਿੰਟ)…")

    def showEvent(self, e):
        super().showEvent(e)
        if not getattr(self, "_status_done", False):
            self._status_done = True
            self._status()

    def shutdown(self):
        self.player.stop()
        try:
            self.vplayer.stop()
        except Exception:
            pass
