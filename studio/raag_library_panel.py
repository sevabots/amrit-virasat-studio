# -*- coding: utf-8 -*-
"""
raag_library_panel.py — 🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ · your keertan recordings by raag (2026-11-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Left: the 31 raags of Sri Guru Granth Sahib Ji in the Granth's order, with how many of YOUR recordings
are under each. Middle: the recordings of the chosen raag (drop files or a folder to add). Right: the
shabad's first line, Ang (typing it picks the raag), ragi, taal, notes; ▶ listen; 🎧 open in Song Tools
to practise or sing along; 🔍 a raag guess (a hint only).

Nothing is shipped with it: no recordings, notations or Gurbani text. Files are not copied or moved, and
removing an entry never deletes the recording. Engine: engines/virasat/raag_library.py.
"""
from __future__ import annotations

import os

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QSpinBox, QSplitter, QVBoxLayout, QWidget)

import raag_library as rl
from tour import Step, TourHost
from ui_kit import DropZone, JobHost, Player, btn, heading, reveal

ALL, NONE = "__all__", ""


def mmss(t):
    t = int(max(0, float(t or 0)))
    return f"{t // 60}:{t % 60:02d}"


class RaagLibraryPanel(QWidget, JobHost, TourHost):
    TOUR_PAGE = "raag_library"
    send_to_song_tools = Signal(str)

    def __init__(self):
        super().__init__()
        self.lib = rl.load()
        self.raag = ALL
        self.cur = None
        self._filling = False
        self.player = Player(self)
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.addLayout(self.tour_header(heading(
            "🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ · Raag Library",
            "ਆਪਣੀਆਂ ਕੀਰਤਨ recordings ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਜੀ ਦੇ 31 ਰਾਗਾਂ ਹੇਠ ਸਾਂਭੋ — your own keertan recordings, by raag")))
        sp = QSplitter(Qt.Horizontal)
        root.addWidget(sp, 1)

        # ── ਖੱਬੇ: ਰਾਗ ──
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.raags = QListWidget()
        self.raags.currentRowChanged.connect(self._raag_picked)
        ll.addWidget(self.raags, 1)
        sp.addWidget(left)

        # ── ਵਿਚਕਾਰ: recordings ──
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        self.drop = DropZone("⬆ ਕੀਰਤਨ ਦੀਆਂ recordings ਜਾਂ ਪੂਰਾ ਫੋਲਡਰ ਇੱਥੇ ਛੱਡੋ — ਚੁਣੇ ਹੋਏ ਰਾਗ ਹੇਠ ਜੁੜਨਗੀਆਂ\n"
                             "(ਫਾਈਲਾਂ ਆਪਣੀ ਥਾਂ ਹੀ ਰਹਿੰਦੀਆਂ ਹਨ)", kind="media", multi=True)
        self.drop.setMaximumHeight(72)
        self.drop.drop_label = "🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਜੋੜੋ"
        self.drop.files.connect(self.add_files)
        ml.addWidget(self.drop)
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔎 ਲੱਭੋ: ਸ਼ਬਦ, ਰਾਗੀ, ਤਾਲ, ਅੰਗ… · search")
        self.search.textChanged.connect(lambda _=None: self._fill_list())
        ml.addWidget(self.search)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.RichText)
        self.info.setStyleSheet("background:#0b0e1c;border:1px solid #22263a;border-radius:6px;padding:6px;")
        ml.addWidget(self.info)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._picked)
        self.list.itemDoubleClicked.connect(lambda _=None: self.play())
        ml.addWidget(self.list, 1)
        sp.addWidget(mid)

        # ── ਸੱਜੇ: ਵੇਰਵਾ ──
        right = QWidget()
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        gb = QGroupBox("ਇਸ recording ਬਾਰੇ · About this recording")
        form = QFormLayout(gb)
        self.e_title = QLineEdit()
        self.e_title.setPlaceholderText("ਸ਼ਬਦ ਦੀ ਪਹਿਲੀ ਤੁਕ / ਨਾਂ")
        self.e_raag = QComboBox()
        self.e_raag.addItem("— ਰਾਗ ਨਹੀਂ ਚੁਣਿਆ —", NONE)
        for k, pa, en, a, b in rl.SGGS_RAAGS:
            self.e_raag.addItem(f"{pa} · {en}", k)
        self.e_ang = QSpinBox()
        self.e_ang.setRange(0, 1430)
        self.e_ang.setSpecialValueText("—")
        self.e_ang.setToolTip("ਅੰਗ ਲਿਖੋ — ਰਾਗ ਨਾ ਚੁਣਿਆ ਹੋਵੇ ਤਾਂ ਆਪੇ ਚੁਣਿਆ ਜਾਂਦਾ ਹੈ (ਅੰਗ 14–1353)")
        self.e_singer = QLineEdit()
        self.e_singer.setPlaceholderText("ਰਾਗੀ / ਜਥਾ")
        self.e_taal = QLineEdit()
        self.e_taal.setPlaceholderText("ਤਿੰਨ ਤਾਲ, ਇੱਕ ਤਾਲ, ਦਾਦਰਾ…")
        self.e_notes = QPlainTextEdit()
        self.e_notes.setPlaceholderText("ਤੁਹਾਡੇ ਨੋਟ: ਰੀਤ, ਘਰ, ਕਿੱਥੋਂ ਰਿਕਾਰਡ ਹੋਈ…")
        self.e_notes.setMaximumHeight(90)
        form.addRow("ਸ਼ਬਦ:", self.e_title)
        form.addRow("ਰਾਗ:", self.e_raag)
        form.addRow("ਅੰਗ:", self.e_ang)
        form.addRow("ਰਾਗੀ:", self.e_singer)
        form.addRow("ਤਾਲ:", self.e_taal)
        form.addRow("ਨੋਟ:", self.e_notes)
        self.e_title.editingFinished.connect(lambda: self._edit("title", self.e_title.text().strip()))
        self.e_singer.editingFinished.connect(lambda: self._edit("singer", self.e_singer.text().strip()))
        self.e_taal.editingFinished.connect(lambda: self._edit("taal", self.e_taal.text().strip()))
        self.e_ang.editingFinished.connect(lambda: self._edit("ang", self.e_ang.value() or None))
        self.e_raag.activated.connect(lambda _=0: self._edit("raag", self.e_raag.currentData()))
        self.e_notes.installEventFilter(self)
        rlay.addWidget(gb)
        self.file_l = QLabel("")
        self.file_l.setWordWrap(True)
        self.file_l.setStyleSheet("color:#9aa1c2;font-size:11px;")
        rlay.addWidget(self.file_l)
        row = QHBoxLayout()
        self.play_b = btn("▶ ਸੁਣੋ", "#00ff88", slot=self.play)
        row.addWidget(self.play_b)
        row.addWidget(btn("⏹", None, slot=self.player.stop))
        self.st_b = btn("🎧 ਰਿਆਜ਼ ਲਈ ਖੋਲ੍ਹੋ", None, tip="ਗੀਤ ਸੰਦ ਵਿੱਚ: ਹੌਲੀ ਕਰੋ, ਹਿੱਸਾ ਵਾਰ-ਵਾਰ, ਨਾਲ ਗਾ ਕੇ ਸੁਰ ਵੇਖੋ",
                        slot=lambda: self.cur and self.send_to_song_tools.emit(self.cur["file"]))
        row.addWidget(self.st_b)
        row.addWidget(btn("📂", None, tip="Finder ਵਿੱਚ", slot=lambda: self.cur and reveal(self.cur["file"])))
        rlay.addLayout(row)
        row2 = QHBoxLayout()
        self.guess_b = btn("🔍 ਰਾਗ ਦਾ ਅੰਦਾਜ਼ਾ", None,
                           tip="Studio ਦਾ raag engine ਸੁਣ ਕੇ ਅੰਦਾਜ਼ਾ ਦਿੰਦਾ ਹੈ — ਸਿਰਫ਼ ਸੰਕੇਤ (ਇਹ 15 ਹਿੰਦੁਸਤਾਨੀ ਰਾਗ ਜਾਣਦਾ ਹੈ); "
                               "ਰਾਗ ਆਪੇ ਨਹੀਂ ਬਦਲਦਾ", slot=self.guess)
        row2.addWidget(self.guess_b)
        self.rm_b = btn("✕ ਸੂਚੀ ਵਿੱਚੋਂ ਹਟਾਓ", None, tip="ਸਿਰਫ਼ ਸੂਚੀ ਵਿੱਚੋਂ — recording ਵਾਲੀ ਫਾਈਲ ਨਹੀਂ ਮਿਟਦੀ", slot=self.remove)
        row2.addWidget(self.rm_b)
        rlay.addLayout(row2)
        self.guess_l = QLabel("")
        self.guess_l.setWordWrap(True)
        self.guess_l.setStyleSheet("color:#c8cce6;font-size:12px;")
        rlay.addWidget(self.guess_l)
        gr = QGroupBox("ਇਸ ਰਾਗ ਬਾਰੇ ਤੁਹਾਡੇ ਨੋਟ · Your notes on this raag")
        gl = QVBoxLayout(gr)
        self.raag_notes = QPlainTextEdit()
        self.raag_notes.setPlaceholderText("ਆਪਣੀ ਰੀਤ ਦਾ ਆਰੋਹ-ਅਵਰੋਹ, ਵਾਦੀ-ਸੰਵਾਦੀ, ਸਮਾਂ, ਪਕੜ… (ਇਹੀ ਸਭ ਤੋਂ ਪਹਿਲਾਂ ਦਿਸੇਗਾ)")
        self.raag_notes.setMaximumHeight(110)
        gl.addWidget(self.raag_notes)
        self.notes_b = btn("💾 ਰਾਗ ਦੇ ਨੋਟ ਸੰਭਾਲੋ", None, slot=self.save_raag_notes)
        gl.addWidget(self.notes_b)
        rlay.addWidget(gr)
        rlay.addStretch()
        sp.addWidget(right)
        sp.setSizes([250, 520, 430])
        bar, status = self.busy_widgets()
        bar.hide()
        root.addWidget(bar)
        root.addWidget(status)
        self._fill_raags()
        self._fill_list()
        self._show(None)

    # ── 🧭 ──
    def showEvent(self, e):
        super().showEvent(e)
        self.tour_on_show()

    def tour_steps(self):
        return [
            Step(self.raags, "🪕 31 ਰਾਗ, ਗ੍ਰੰਥ ਦੇ ਕ੍ਰਮ ਵਿੱਚ",
                 "ਸਿਰੀਰਾਗੁ ਤੋਂ ਜੈਜਾਵੰਤੀ ਤੱਕ, ਹਰ ਰਾਗ ਦੇ ਅੰਗ ਅਤੇ ਤੁਹਾਡੀਆਂ recordings ਦੀ ਗਿਣਤੀ. ਰਾਗ ਦਬਾਓ ਤਾਂ ਉਸਦੀਆਂ recordings ਦਿਸਦੀਆਂ ਹਨ."),
            Step(self.drop, "⬆ ਆਪਣੀਆਂ recordings ਜੋੜੋ",
                 "ਫਾਈਲਾਂ ਜਾਂ ਪੂਰਾ ਫੋਲਡਰ ਛੱਡੋ — ਚੁਣੇ ਰਾਗ ਹੇਠ ਜੁੜਦੀਆਂ ਹਨ. ਫਾਈਲਾਂ ਆਪਣੀ ਥਾਂ ਹੀ ਰਹਿੰਦੀਆਂ ਹਨ; ਇੱਥੇ ਸਿਰਫ਼ ਸੂਚੀ ਬਣਦੀ ਹੈ. "
                 "Studio ਨਾਲ ਕੋਈ recording ਜਾਂ ਗੁਰਬਾਣੀ-ਲਿਖਤ ਨਹੀਂ ਆਉਂਦੀ."),
            Step(self.e_ang, "ਅੰਗ ਲਿਖੋ → ਰਾਗ ਆਪੇ",
                 "ਸ਼ਬਦ ਦਾ ਅੰਗ ਲਿਖੋ: ਜੇ ਰਾਗ ਨਹੀਂ ਚੁਣਿਆ ਤਾਂ ਉਸ ਅੰਗ ਵਾਲਾ ਰਾਗ ਆਪੇ ਚੁਣਿਆ ਜਾਂਦਾ ਹੈ. ਪਹਿਲੀ ਤੁਕ, ਰਾਗੀ, ਤਾਲ ਤੇ ਨੋਟ ਵੀ ਇੱਥੇ."),
            Step(self.st_b, "🎧 ਰਿਆਜ਼ ਲਈ ਖੋਲ੍ਹੋ",
                 "ਇਹੀ recording ਗੀਤ ਸੰਦ ਵਿੱਚ ਖੁੱਲ੍ਹਦੀ ਹੈ: ਹੌਲੀ ਕਰਕੇ ਸੁਣੋ, ਇੱਕ ਹਿੱਸਾ ਵਾਰ-ਵਾਰ, ਤਾਨਪੁਰੇ ਨਾਲ ਗਾ ਕੇ ਆਪਣਾ ਸੁਰ ਵੇਖੋ."),
        ]

    # ── ਸੂਚੀਆਂ ──
    def _fill_raags(self):
        c = rl.counts(self.lib)
        keep = self.raag
        self.raags.blockSignals(True)
        self.raags.clear()
        rows = [(ALL, f"📚 ਸਾਰੀਆਂ recordings  ({len(self.lib['entries'])})")]
        rows += [(k, f"{i + 1:>2}. {pa} · {en}   ਅੰਗ {a}–{b}" + (f"   ● {c[k]}" if c.get(k) else ""))
                 for i, (k, pa, en, a, b) in enumerate(rl.SGGS_RAAGS)]
        rows.append((NONE, f"❔ ਰਾਗ ਨਹੀਂ ਚੁਣਿਆ  ({c.get('', 0)})"))
        for key, text in rows:
            it = QListWidgetItem(text, self.raags)
            it.setData(Qt.UserRole, key)
            if key not in (ALL, NONE) and not c.get(key):
                it.setForeground(Qt.gray)
        idx = next((i for i, (k, _) in enumerate(rows) if k == keep), 0)
        self.raags.setCurrentRow(idx)
        self.raags.blockSignals(False)

    def _raag_picked(self, row):
        it = self.raags.item(row)
        if it is None:
            return
        self.raag = it.data(Qt.UserRole)
        self._fill_list()

    def _raag_card(self):
        if self.raag in (ALL, NONE):
            self.info.setText("<b>ਸਾਰੀਆਂ recordings</b> — ਗ੍ਰੰਥ ਦੇ ਰਾਗ-ਕ੍ਰਮ ਵਿੱਚ" if self.raag == ALL else
                              "<b>ਰਾਗ ਨਹੀਂ ਚੁਣਿਆ</b> — recording ਚੁਣ ਕੇ ਸੱਜੇ ਰਾਗ ਜਾਂ ਅੰਗ ਭਰੋ")
            self.raag_notes.setPlainText("")
            self.raag_notes.setEnabled(False)
            self.notes_b.setEnabled(False)
            return
        r = rl.raag_info(self.raag, self.lib)
        html = f"<b style='color:#F4A848;font-size:15px'>{r['pa']}</b> · {r['en']} · ਰਾਗ {r['n']}/31 · ਅੰਗ {r['ang0']}–{r['ang1']}"
        if r["notes"]:
            html += "<br><b>ਤੁਹਾਡੇ ਨੋਟ:</b> " + r["notes"].replace("\n", "<br>")
        if r["model"]:
            m = r["model"]
            html += (f"<br><span style='color:#9aa1c2'>ਆਮ ਹਿੰਦੁਸਤਾਨੀ ਰੂਪ ({m['name']}): ਆਰੋਹ {m['aroh']} · ਅਵਰੋਹ {m['avroh']} · "
                     f"ਵਾਦੀ {m['vadi']}, ਸੰਵਾਦੀ {m['samvadi']} · {m['time']}. ਗੁਰਮਤਿ ਰੂਪ ਵੱਖ ਹੋ ਸਕਦਾ ਹੈ — ਆਪਣੀ ਰੀਤ ਨੋਟਾਂ ਵਿੱਚ ਲਿਖੋ.</span>")
        elif not r["notes"]:
            html += "<br><span style='color:#9aa1c2'>ਸਵਰ-ਰੂਪ ਇੱਥੇ ਨਹੀਂ ਭਰਿਆ (ਗ਼ਲਤ ਲਿਖਣ ਨਾਲੋਂ ਖ਼ਾਲੀ ਚੰਗਾ) — ਆਪਣੀ ਰੀਤ ਦਾ ਰੂਪ ਸੱਜੇ ਨੋਟਾਂ ਵਿੱਚ ਲਿਖੋ.</span>"
        self.info.setText(html)
        self.raag_notes.setEnabled(True)
        self.notes_b.setEnabled(True)
        self.raag_notes.setPlainText(r["notes"])

    def _fill_list(self, select=None):
        self._raag_card()
        raag = None if self.raag == ALL else self.raag
        self.rows = rl.entries(self.lib, raag, self.search.text())
        keep = select or (self.cur["id"] if self.cur else None)
        self.list.blockSignals(True)
        self.list.clear()
        for e in self.rows:
            bits = [e["title"] or os.path.basename(e["file"])]
            if self.raag == ALL and e.get("raag"):
                bits.append(rl.RAAG[e["raag"]]["pa"])
            if e.get("ang"):
                bits.append(f"ਅੰਗ {e['ang']}")
            if e.get("singer"):
                bits.append(e["singer"])
            if e.get("duration"):
                bits.append(mmss(e["duration"]))
            QListWidgetItem(("⚠️ " if rl.missing(e) else "") + "  ·  ".join(bits), self.list)
        self.list.blockSignals(False)
        idx = next((i for i, e in enumerate(self.rows) if e["id"] == keep), 0 if self.rows else -1)
        if idx >= 0:
            self.list.setCurrentRow(idx)
            self._show(self.rows[idx])
        else:
            self._show(None)
        if not self.rows:
            self.status.setText("ਇੱਥੇ ਹਾਲੇ ਕੋਈ recording ਨਹੀਂ — ਉੱਪਰ ਫਾਈਲਾਂ ਜਾਂ ਫੋਲਡਰ ਛੱਡੋ" if not self.search.text() else
                                "ਇਸ ਖੋਜ ਨਾਲ ਕੁਝ ਨਹੀਂ ਮਿਲਿਆ")

    def _picked(self, row):
        self.save_notes()
        self._show(self.rows[row] if 0 <= row < len(self.rows) else None)

    def _show(self, e):
        self.cur = e
        self._filling = True
        for w in (self.e_title, self.e_raag, self.e_ang, self.e_singer, self.e_taal, self.e_notes, self.play_b,
                  self.st_b, self.guess_b, self.rm_b):
            w.setEnabled(e is not None)
        self.e_title.setText(e["title"] if e else "")
        self.e_raag.setCurrentIndex(max(0, self.e_raag.findData(e.get("raag") or NONE)) if e else 0)
        self.e_ang.setValue(int(e.get("ang") or 0) if e else 0)
        self.e_singer.setText(e.get("singer", "") if e else "")
        self.e_taal.setText(e.get("taal", "") if e else "")
        self.e_notes.setPlainText(e.get("notes", "") if e else "")
        if e:
            gone = rl.missing(e)
            self.file_l.setText(("⚠️ ਫਾਈਲ ਆਪਣੀ ਥਾਂ ਤੇ ਨਹੀਂ ਮਿਲੀ: " if gone else "📄 ") + e["file"])
            self.play_b.setEnabled(not gone)
            self.st_b.setEnabled(not gone)
            self.guess_b.setEnabled(not gone)
            self.guess_l.setText(rl.guess_text(e["guess"]) if e.get("guess") else "")
        else:
            self.file_l.setText("")
            self.guess_l.setText("")
        self._filling = False

    # ── ਕੰਮ ──
    def add_files(self, paths):
        raag = self.raag if self.raag not in (ALL, NONE) else ""
        new = rl.add(paths, raag, self.lib)
        self._fill_raags()
        self._fill_list(select=new[0]["id"] if new else None)
        where = rl.raag_label(raag) if raag else "ਰਾਗ ਨਹੀਂ ਚੁਣਿਆ (ਅੰਗ ਜਾਂ ਰਾਗ ਭਰੋ)"
        self.status.setText(f"➕ {len(new)} recording ਜੁੜੀ → {where}" if new else
                            "ਕੁਝ ਨਵਾਂ ਨਹੀਂ ਜੁੜਿਆ (ਪਹਿਲਾਂ ਹੀ ਸੂਚੀ ਵਿੱਚ ਹਨ, ਜਾਂ ਆਵਾਜ਼ ਵਾਲੀ ਫਾਈਲ ਨਹੀਂ)")
        return new

    def _edit(self, field, value):
        if self._filling or not self.cur:
            return
        if field == "notes":
            value = self.e_notes.toPlainText().strip()
        if (self.cur.get(field) or None) == (value or None):
            return
        try:
            e = rl.update(self.cur["id"], self.lib, **{field: value})
        except Exception as ex:
            self.status.setText(f"❌ {ex}")
            return
        msg = f"💾 ਸੰਭਾਲਿਆ: {e['title']}"
        if field == "ang" and e.get("raag") and e.get("ang"):
            msg += f" · ਅੰਗ {e['ang']} → {rl.RAAG[e['raag']]['pa']}"
            if rl.ang_raag(e["ang"]) and rl.ang_raag(e["ang"]) != e["raag"]:
                msg += f"  ⚠️ ਇਹ ਅੰਗ {rl.RAAG[rl.ang_raag(e['ang'])]['pa']} ਵਿੱਚ ਪੈਂਦਾ ਹੈ — ਰਾਗ ਜਾਂਚ ਲਓ"
        self._fill_raags()
        self._fill_list(select=e["id"])
        if not self.cur:                                   # ਰਾਗ ਬਦਲਣ ਨਾਲ ਇਸ ਸੂਚੀ ਵਿੱਚੋਂ ਨਿਕਲ ਗਈ
            msg += f" → ਹੁਣ '{rl.raag_label(e.get('raag'))}' ਹੇਠ"
        self.status.setText(msg)

    def eventFilter(self, obj, ev):
        if obj is self.e_notes and ev.type() == QEvent.FocusOut:
            self.save_notes()                              # ਨੋਟ ਲਿਖ ਕੇ ਬਾਹਰ ਦਬਾਉਂਦੇ ਹੀ ਸੰਭਲ ਜਾਣ
        return False

    def save_notes(self):
        self._edit("notes", None)

    def play(self):
        if self.cur and not rl.missing(self.cur):
            self.save_notes()
            self.player.play(self.cur["file"], start=0)

    def guess(self):
        if not self.cur:
            return
        eid = self.cur["id"]
        self.guess_b.setEnabled(False)

        def done(g):
            self.guess_b.setEnabled(True)
            if self.cur and self.cur["id"] == eid:
                self.guess_l.setText(rl.guess_text(g))
        self.run_job(rl.guess, eid, self.lib, on_done=done,
                     on_fail=lambda m: (self.guess_b.setEnabled(True), self.guess_l.setText("🔍 ❌ " + m[:200])),
                     busy="🔍 ਰਾਗ ਦਾ ਅੰਦਾਜ਼ਾ ਲਾ ਰਿਹਾ ਹਾਂ…")

    def remove(self):
        if not self.cur:
            return
        title = self.cur["title"]
        rl.remove(self.cur["id"], self.lib)
        self.cur = None
        self._fill_raags()
        self._fill_list()
        self.status.setText(f"✕ '{title}' ਸੂਚੀ ਵਿੱਚੋਂ ਹਟੀ — recording ਵਾਲੀ ਫਾਈਲ ਆਪਣੀ ਥਾਂ ਤੇ ਹੈ")

    def save_raag_notes(self):
        if self.raag in (ALL, NONE):
            return
        rl.set_raag_notes(self.raag, self.raag_notes.toPlainText(), self.lib)
        self._raag_card()
        self.status.setText(f"💾 {rl.RAAG[self.raag]['pa']} ਦੇ ਨੋਟ ਸੰਭਾਲੇ")

    def shutdown(self):
        try:
            self.save_notes()
            self.player.stop()
        except Exception:
            pass
