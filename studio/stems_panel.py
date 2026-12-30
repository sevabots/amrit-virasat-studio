# -*- coding: utf-8 -*-
"""
stems_panel.py — 📥 Stems ਟੈਬ: ਗੀਤ ਪਾਓ → ਆਵਾਜ਼ / ਬੀਟ / ਸਾਜ਼ / ਧੁਨ ਵੱਖ → ਸੁਣੋ → ਡਾਊਨਲੋਡ (2026-10-27)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਖੱਬੇ: ਗੀਤ ਪਾਓ (ਖਿੱਚ ਕੇ ਜਾਂ ਚੁਣ ਕੇ) + ਲਾਇਬ੍ਰੇਰੀ (ਪੁਰਾਣੇ ਸਾਰੇ ਗੀਤ, Layer Library ਵਾਲੇ ਵੀ).
ਸੱਜੇ: ਚੁਣੇ ਗੀਤ ਦਾ ਹਰ ਹਿੱਸਾ — ▶ ਸੁਣੋ · ⬇ ਡਾਊਨਲੋਡ (WAV/MP3) · ✂️ Editor ਵਿੱਚ · ਸਾਰੇ zip ਵਿੱਚ.
Engine: engines/analysis/stem_splitter.py
"""
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QScrollArea, QSlider, QSplitter, QVBoxLayout, QWidget, QMessageBox)

import stem_splitter as ss
import layer_engine as le
import virasat_conductor as vc
from ui_kit import DropZone, JobHost, Player, btn, heading, reveal, save_copy, pick_save, toggle_select_all, trash_paths
from drop_router import drag_out


class StemsPanel(QWidget, JobHost):
    send_to_editor = Signal(str)          # main_v5 ਇਸ ਨੂੰ Editor ਟੈਬ ਨਾਲ ਜੋੜਦਾ ਹੈ

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = []
        self.cur = None
        self.player = Player(self)
        self._song = None

        root = QVBoxLayout(self)
        root.addWidget(heading("📥 ਗੀਤ → ਹਿੱਸੇ", "ਕੋਈ ਵੀ ਗੀਤ ਪਾਓ, ਉਸ ਵਿੱਚੋਂ ਆਵਾਜ਼, ਬੀਟ, ਸਾਜ਼ ਅਤੇ ਧੁਨ ਵੱਖ ਕਰਕੇ ਡਾਊਨਲੋਡ ਕਰੋ"))
        sp = QSplitter(Qt.Horizontal)
        root.addWidget(sp, 1)

        # ── ਖੱਬਾ: ਪਾਓ + ਲਾਇਬ੍ਰੇਰੀ ──
        left = QWidget()
        L = QVBoxLayout(left)
        self.drop = DropZone("⬆ ਗੀਤ ਇੱਥੇ ਖਿੱਚ ਕੇ ਛੱਡੋ, ਦਬਾ ਕੇ ਚੁਣੋ, ਜਾਂ ⌘V\n(mp3, wav, m4a, flac… ਜਾਂ ਵੀਡੀਓ)", "media")
        self.drop.drop_label = "📥 ਗੀਤ → ਹਿੱਸੇ (ਆਵਾਜ਼ · ਬੀਟ · ਸਾਜ਼ · ਧੁਨ)"
        self.drop.files.connect(lambda fs: self._chosen(fs[0]))
        L.addWidget(self.drop)
        row = QHBoxLayout()
        self.title = QLineEdit()
        self.title.setPlaceholderText("ਗੀਤ ਦਾ ਨਾਮ (ਖ਼ਾਲੀ = ਫਾਈਲ ਦਾ ਨਾਮ)")
        row.addWidget(self.title, 1)
        self.engine = QComboBox()
        self.engine.addItem("🧬 Pro Cascaded (RoFormer + SCNet-XL Beats)", "layer:pro_4layer")
        self.engine.addItem("🎼 Pro 6-Stem (Voice + Beats + Guitar/Piano/Strings)", "layer:pro_6stem")
        self.engine.addItem("🏛 Pro Kirtan (Lead + Sangat + Tabla + 6-Stem)", "layer:pro_kirtan")
        self.engine.addItem("🏆 Full Studio Unmix (Lead + 6-Part Sub-Beats + 6-Stem)", "layer:pro_full_studio")
        self.engine.addItem("ਆਪੇ (AI ਜੇ ਲੱਗਾ · demucs)", "auto")
        self.engine.addItem("ਸਿਰਫ਼ AI (demucs)", "demucs")
        self.engine.addItem("ਬਿਨਾਂ AI (ਤੇਜ਼, ਮੋਟਾ)", "basic")
        row.addWidget(self.engine)
        L.addLayout(row)
        self.restore_layers = QCheckBox("✨ ਹਰ Layer ਦੀ ਵੱਖਰੀ ਸਫ਼ਾਈ (Voice / Beats / Tonal Melody Specialists)")
        self.restore_layers.setToolTip(
            "Pro Cascaded mode ਵਿੱਚ ਹਰ ਵੱਖ ਕੀਤੀ layer ਤੇ ਉਸਦਾ ਆਪਣਾ specialist ਚਲਾਓ:\n"
            "• Voice → V4 Hybrid + Sub-Floor Polish (0% syllable loss)\n"
            "• Beats/Tabla → Transient-safe (De-click OFF)\n"
            "• Melody/Harmonium → Tonal-safe noise_judge"
        )
        L.addWidget(self.restore_layers)
        self.go = btn("✂️ ਹਿੱਸੇ ਵੱਖ ਕਰੋ", "#F4A848", slot=self._split)
        self.go.setEnabled(False)
        L.addWidget(self.go)
        bar, status = self.busy_widgets()
        L.addWidget(bar)
        L.addWidget(status)
        self.ai = QLabel("…")
        self.ai.setWordWrap(True)
        self.ai.setStyleSheet("color:#8a8fb0;font-size:11px;")
        L.addWidget(self.ai)
        self.inst = btn("📦 AI ਵੰਡ (demucs) ਲਾਓ · Install AI split", None, tip="ਇੱਕ ਵਾਰ, ਕੁਝ ਮਿੰਟ. torch ਵਾਲੇ .venv_indicf5 ਵਿੱਚ.",
                        slot=self._install)
        self.inst.hide()
        L.addWidget(self.inst)
        lh = QHBoxLayout()
        lh.addWidget(QLabel("<b>📚 ਲਾਇਬ੍ਰੇਰੀ</b> (ਪੁਰਾਣੇ ਗੀਤ)"))
        lh.addStretch()
        lh.addWidget(btn("🔄", None, tip="ਤਾਜ਼ਾ ਕਰੋ", slot=self.refresh))
        L.addLayout(lh)
        self.lib = QListWidget()
        self.lib.setSelectionMode(QListWidget.ExtendedSelection)
        self.lib.setToolTip("⌘-click / Shift-click ਨਾਲ ਕਈ ਗੀਤ ਚੁਣੋ, ਫਿਰ 🗑 ਮਿਟਾਓ ਦਬਾਓ")
        self.lib.currentRowChanged.connect(self._select)
        drag_out(self.lib, self._lib_drag)
        L.addWidget(self.lib, 1)
        lr = QHBoxLayout()
        lr.addWidget(btn("☑ ਸਭ", None, tip="ਸਭ ਚੁਣੋ / ਹਟਾਓ", slot=lambda: toggle_select_all(self.lib)))
        lr.addWidget(btn("🗑 ਮਿਟਾਓ", "#c83748", fg="#fff", tip="ਚੁਣੇ ਗੀਤ Trash ਵਿੱਚ ਭੇਜੋ", slot=self._delete_selected))
        L.addLayout(lr)
        sp.addWidget(left)

        # ── ਸੱਜਾ: ਹਿੱਸੇ ──
        right = QWidget()
        R = QVBoxLayout(right)
        self.info = QLabel("ਖੱਬੇ ਪਾਸੇ ਕੋਈ ਗੀਤ ਚੁਣੋ ਜਾਂ ਨਵਾਂ ਪਾਓ.")
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.RichText)
        R.addWidget(self.info)
        self.parts_box = QWidget()
        self.grid = QGridLayout(self.parts_box)
        self.grid.setColumnStretch(0, 1)
        self._mixer_rows = []
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.parts_box)
        R.addWidget(sc, 1)
        bot = QHBoxLayout()
        bot.addWidget(btn("🎚 Mix & Play Blend", "#F4A848",
                          tip="Mute / Solo / Volume ਮੁਤਾਬਕ ਨਵਾਂ mix ਬਣਾ ਕੇ ਸੁਣੋ (mixed_custom.wav)",
                          slot=self._mix_blend))
        bot.addWidget(btn("🧠 SceneBrain", "#7fd6ff",
                          tip="12 Studio ਮੀਟਰਾਂ ਨਾਲ ਇਸ ਗੀਤ ਦੀ ਜਾਂਚ ਕਰੋ",
                          slot=self._scene_check))
        bot.addWidget(btn("⬇ Zip", "#00ff88", slot=self._zip))
        bot.addWidget(btn("📂", None, tip="ਫੋਲਡਰ ਖੋਲ੍ਹੋ", slot=lambda: self.cur and reveal(self.cur["dir"])))
        bot.addWidget(btn("■ ਰੋਕੋ", None, slot=self.player.stop))
        R.addLayout(bot)
        sp.addWidget(right)
        sp.setSizes([380, 620])

        self.refresh()
        self.run_job(ss.demucs_status, on_done=self._ai_status, busy="AI ਵੰਡ ਦੀ ਜਾਂਚ…")

    # ── ਲਾਇਬ੍ਰੇਰੀ ──
    def _lib_drag(self, pos):
        """ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚੋਂ ਗੀਤ ਖਿੱਚੋ → ਉਸਦਾ ਪੂਰਾ ਹਿੱਸਿਆਂ ਵਾਲਾ ਫੋਲਡਰ."""
        it = self.lib.itemAt(pos)
        i = self.lib.row(it) if it is not None else -1
        return self.items[i]["dir"] if 0 <= i < len(self.items) else None

    def refresh(self, select_dir=None):
        self.items = ss.list_library()
        self.lib.blockSignals(True)
        self.lib.clear()
        for it in self.items:
            eng_name = it.get("engine") or ""
            tag = "🧬 Pro" if eng_name.startswith("layer_engine:") else (
                "🧠 AI" if eng_name == "demucs" else ("🏛 Layers" if it["kind"] == "layers" else "✂️"))
            QListWidgetItem(f"{it['title']}\n   {it['added']} · {tag} · {len(it['parts'])} ਹਿੱਸੇ", self.lib)
        self.lib.blockSignals(False)
        if not self.items:
            self.info.setText("ਲਾਇਬ੍ਰੇਰੀ ਖ਼ਾਲੀ ਹੈ. ਉੱਪਰ ਕੋਈ ਗੀਤ ਪਾਓ.")
        idx = next((i for i, it in enumerate(self.items) if select_dir and it["dir"] == select_dir), 0 if self.items else -1)
        if idx >= 0:
            self.lib.setCurrentRow(idx)
        else:
            self.cur = None

    def _delete_selected(self):
        rows = sorted({self.lib.row(it) for it in self.lib.selectedItems()})
        paths = [self.items[r]["dir"] for r in rows if 0 <= r < len(self.items) and self.items[r].get("dir")]
        if not paths:
            self.status.setText("ਪਹਿਲਾਂ ਸੂਚੀ ਵਿੱਚੋਂ ਗੀਤ ਚੁਣੋ")
            return
        self.player.stop()
        deleted = trash_paths(self, paths)
        if deleted:
            self.status.setText(f"🗑 {len(deleted)} ਗੀਤ Trash ਵਿੱਚ ਭੇਜ ਦਿੱਤੇ")
            self.refresh()

    def _select(self, i):
        if not 0 <= i < len(self.items):
            return
        self.cur = it = self.items[i]
        inf = it.get("info") or {}
        bits = [f"<b style='font-size:14px'>{it['title']}</b>", f"ਪਾਇਆ: {it['added']}"]
        if inf.get("duration_s"):
            bits.append(f"ਲੰਬਾਈ: {int(inf['duration_s'] // 60)}:{int(inf['duration_s'] % 60):02d}")
        if inf.get("bpm"):
            bits.append(f"ਲੈਅ: {inf['bpm']:.0f} BPM")
        if inf.get("sa_hz"):
            bits.append(f"Sa ≈ {inf['sa_hz']} Hz")
        rg = inf.get("raag_guess")
        if rg and rg.get("top"):
            bits.append(f"ਰਾਗ ਅੰਦਾਜ਼ਾ: {rg['top']}" + ("" if rg.get("certain") else " (ਪੱਕਾ ਨਹੀਂ)"))
        eng = {"demucs": "🧠 AI ਵੰਡ (demucs)", "basic": "✂️ ਬਿਨਾਂ AI (ਮੋਟਾ ਵੱਖਰਾ)"}.get(it["engine"], it["engine"] or "")
        if eng:
            bits.append(eng)
        note = f"<br><span style='color:#8a8fb0'>{inf['note']}</span>" if inf.get("note") else ""
        self.info.setText(" · ".join(bits) + note)
        self._mixer_rows = []
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        for r, p in enumerate(it["parts"]):
            lbl = QLabel(f"<b>{p['label']}</b><br><span style='color:#8a8fb0;font-size:11px'>{p['what']} · "
                         f"{os.path.basename(p['path'])}</span>")
            self.grid.addWidget(lbl, r, 0)
            audio = p["path"].lower().endswith((".wav", ".mp3", ".m4a", ".flac", ".ogg"))
            is_mixable = audio and p["key"] not in ("original", "instrumental", "mixed_custom")
            if is_mixable:
                m_btn = QPushButton("M")
                m_btn.setCheckable(True)
                m_btn.setFixedWidth(28)
                m_btn.setToolTip("Mute this layer")
                s_btn = QPushButton("S")
                s_btn.setCheckable(True)
                s_btn.setFixedWidth(28)
                s_btn.setToolTip("Solo this layer")
                sld = QSlider(Qt.Horizontal)
                sld.setRange(0, 150)
                sld.setValue(100)
                sld.setFixedWidth(90)
                sld.setToolTip("Layer Volume (0–150%)")
                self.grid.addWidget(m_btn, r, 1)
                self.grid.addWidget(s_btn, r, 2)
                self.grid.addWidget(sld, r, 3)
                self._mixer_rows.append({"key": p["key"], "path": p["path"], "mute": m_btn, "solo": s_btn, "slider": sld})
            if audio:
                self.grid.addWidget(btn("▶", "#00aaff", tip="ਸੁਣੋ", slot=lambda _=0, q=p["path"]: self.player.play(q)), r, 4)
            dl = btn("⬇", "#00ff88", tip="ਡਾਊਨਲੋਡ", slot=lambda _=0, q=p: self._download(q))
            drag_out(dl, lambda q=p["path"]: q)            # ਖਿੱਚ ਕੇ Finder / WhatsApp / upload ਸਫ਼ੇ ਤੇ
            self.grid.addWidget(dl, r, 5)
            if audio:
                self.grid.addWidget(btn("✂️", None, tip="Editor ਟੈਬ ਵਿੱਚ ਖੋਲ੍ਹੋ",
                                        slot=lambda _=0, q=p["path"]: self.send_to_editor.emit(q)), r, 6)

    # ── ਨਵਾਂ ਗੀਤ ──
    def _chosen(self, path):
        self._song = path
        self.drop.lbl.setText(f"🎵 {os.path.basename(path)}\n(ਦੂਜਾ ਗੀਤ: ਫਿਰ ਖਿੱਚੋ ਜਾਂ ਦਬਾਓ)")
        if not self.title.text().strip():
            self.title.setPlaceholderText(os.path.splitext(os.path.basename(path))[0])
        self.go.setEnabled(True)

    def _split(self):
        if not self._song:
            return
        self.go.setEnabled(False)
        title = self.title.text().strip() or None
        eng = self.engine.currentData() or "auto"
        if isinstance(eng, str) and eng.startswith("layer:"):
            prof = eng.split(":", 1)[1]
            self.run_job(le.separate_layers, self._song, title=title, profile=prof,
                         restore_layers=self.restore_layers.isChecked(),
                         on_done=self._done, on_fail=self._fail,
                         busy=f"🧬 Cascaded Multi-Layer ({prof}) ਸ਼ੁਰੂ…")
        else:
            self.run_job(ss.split, self._song, title=title, engine=eng,
                         on_done=self._done, on_fail=self._fail, busy="✂️ ਵੰਡ ਸ਼ੁਰੂ…")

    def _done(self, info):
        self.go.setEnabled(True)
        self.title.clear()
        self.refresh(select_dir=info["dir"])

    def _fail(self, msg):
        self.go.setEnabled(True)
        QMessageBox.warning(self, "ਵੰਡ ਨਹੀਂ ਹੋਈ", msg[:1500])

    def _ai_status(self, st):
        ok, msg = st
        self.ai.setText(("✅ " if ok else "ℹ️ ") + msg)
        self.inst.setVisible(not ok)
        self.status.setText("ਤਿਆਰ")

    def _install(self):
        import subprocess
        cmd = ss.install_demucs_cmd()
        self.inst.setEnabled(False)

        def run(progress=None):
            p = subprocess.run(cmd, capture_output=True, text=True)
            if p.returncode:
                raise RuntimeError((p.stderr or p.stdout)[-800:])
            ss._HELPER.clear()
            return ss.demucs_status()
        self.run_job(run, on_done=self._ai_status, busy="📦 demucs ਲੱਗ ਰਿਹਾ ਹੈ (ਕੁਝ ਮਿੰਟ)…")

    # ── ਡਾਊਨਲੋਡ ──
    def _download(self, part):
        name = f"{ss._slug(self.cur['title'])}_{part['key']}{os.path.splitext(part['path'])[1]}"
        dest = save_copy(self, part["path"], name, convert=ss.export)
        if dest:
            self.status.setText(f"⬇ ਸੇਵ ਹੋਈ: {dest}")

    def _zip(self):
        if not self.cur:
            return
        dest = pick_save(self, "ਸਾਰੇ ਹਿੱਸੇ ਕਿੱਥੇ ਰੱਖਾਂ?", f"{ss._slug(self.cur['title'])}_ਹਿੱਸੇ.zip", "Zip (*.zip)")
        if dest:
            self.run_job(ss.export_zip, self.cur, dest, on_done=lambda p: self.status.setText(f"⬇ ਸੇਵ ਹੋਈ: {p}"))

    def _mix_blend(self):
        if not self.cur or not self._mixer_rows:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਕੋਈ multi-layer ਗੀਤ ਚੁਣੋ")
            return
        specs = [{
            "key": r["key"],
            "path": r["path"],
            "gain": r["slider"].value() / 100.0,
            "mute": r["mute"].isChecked(),
            "solo": r["solo"].isChecked(),
        } for r in self._mixer_rows]
        out_wav = os.path.join(self.cur["dir"], "mixed_custom.wav")
        self.run_job(
            vc.mix_layers, specs, out_wav,
            on_done=lambda res: (
                self.status.setText(f"🎚 Custom Mix ਤਿਆਰ ({', '.join(res['active_layers'])}) — playing…"),
                self.player.play(res["path"]),
            ),
            on_fail=lambda m: self.status.setText(f"⚠️ Mix: {m[:120]}"),
            busy="🎚 Custom Multi-Layer Mix ਬਣਾ ਰਿਹਾ ਹਾਂ…",
        )

    def _scene_check(self):
        src = self._song or (self.cur and next((p["path"] for p in self.cur.get("parts", []) if p["key"] == "original"), None))
        if not src:
            self.status.setText("⚠️ ਪਹਿਲਾਂ ਕੋਈ ਗੀਤ ਪਾਓ ਜਾਂ ਚੁਣੋ")
            return
        import scene_brain as sb
        self.run_job(
            sb.analyze_scene, src,
            on_done=lambda an: QMessageBox.information(self, "🧠 SceneBrain 12-Meter Analysis", sb.format_report(an)),
            on_fail=lambda m: self.status.setText(f"⚠️ SceneBrain: {m[:120]}"),
            busy="🧠 SceneBrain 12 ਮੀਟਰ ਜਾਂਚ…",
        )

    def shutdown(self):
        self.player.stop()
