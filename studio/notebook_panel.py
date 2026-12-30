# -*- coding: utf-8 -*-
"""
notebook_panel.py — 📓 Virasat Notebook (a NotebookLM-style tab for main_v5.py)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Front end for virasat_notebook · notebook_plus · notebook_export · virasat_audio_overview · virasat_video_overview.

  Left    notebooks · sources (tick = used, untick = left out) · add files / links / 🔎 Wikipedia · notes
  Middle  chat with references you can click · personas · saved history · suggested questions · 📌 save to notes
  Right   ✨ Create: 13 outputs with options, 🎙 two-host audio, 🎬 video (outline first, then render)
          📄 Result: the right viewer for each output — interactive mind map, flashcard review, scored quiz,
                     slide editor with live preview, table, infographic, text — and ⬇ save in any format
          🕘 Made: everything this notebook has made

Brain: your models (⚙️ Models) · local only · no AI (built from the sources' own sentences).

main_v5.py:
    from notebook_panel import NotebookPanel
    tabs.addTab(NotebookPanel(), "📓 Notebook")
"""
import html
import json
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QLineEdit,
                               QComboBox, QGroupBox, QSplitter, QInputDialog, QTextBrowser, QCheckBox, QGridLayout,
                               QTabWidget, QStackedWidget, QRadioButton, QButtonGroup, QTableWidget, QTableWidgetItem,
                               QDialog, QDialogButtonBox, QPlainTextEdit, QMessageBox, QPushButton, QScrollArea, QFrame,
                               QAbstractItemView, QSizePolicy)

from tour import Step, TourHost
from ui_kit import btn, JobHost, pick_save, reveal, open_path, Player

KIND_LABELS = [  # (button, kind, needs AI?)
    ("📝 ਸਾਰ · Summary", "summary", False), ("❓ FAQ", "faq", True), ("🕰 ਸਮਾਂ-ਰੇਖਾ · Timeline", "timeline", False),
    ("📋 ਬ੍ਰੀਫਿੰਗ · Briefing", "briefing", True), ("🎓 ਅਧਿਐਨ ਗਾਈਡ · Study guide", "study_guide", True),
    ("✍️ ਬਲੌਗ · Blog post", "blog", True), ("🧾 ਆਪਣੀ ਰਿਪੋਰਟ · Report", "report", True),
    ("🧠 ਮਨ-ਨਕਸ਼ਾ · Mind map", "mind_map", False), ("🃏 ਫਲੈਸ਼ਕਾਰਡ · Flashcards", "flashcards", False),
    ("✅ ਕੁਇਜ਼ · Quiz", "quiz", False), ("📊 ਸਾਰਣੀ · Data table", "data_table", False),
    ("🖼 ਇਨਫੋਗ੍ਰਾਫਿਕ · Infographic", "infographic", False), ("🖥 ਸਲਾਈਡ ਡੈੱਕ · Slide deck", "slide_deck", False),
]
TEXT_KINDS = {"summary", "faq", "timeline", "briefing", "study_guide", "blog", "report"}
LANGS = [("ਪੰਜਾਬੀ", "pa"), ("English", "en"), ("हिन्दी", "hi")]


def _compact(combo, n=12):
    """Combo boxes that can shrink (the Studio's tab area is about 1000 px wide)."""
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(n)
    return combo


def ibtn(text, tip=None, slot=None, w=34):
    """A small icon button (the default button is at least 80 px wide)."""
    b = btn(text, tip=tip, slot=slot)
    b.setFixedWidth(w)
    return b


class WrapLabel(QLabel):
    """A word-wrapped label that always gets the height its text needs (Qt's stacked views don't ask)."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

    def _fit(self):
        h = self.heightForWidth(max(50, self.width()))
        if h > 0 and h != self.minimumHeight():
            self.setMinimumHeight(h)

    def setText(self, t):
        super().setText(t)
        self._fit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()


def _nb_mods():
    import virasat_notebook as vn
    import notebook_plus as nplus
    import notebook_export as ne
    return vn, nplus, ne


# ══ interactive mind map ═══════════════════════════════════════════════════════════════════
class MindMapView(QWidget):
    """Click a topic: its evidence from the sources. Double-click a branch: fold / unfold its leaves."""
    nodeClicked = Signal(str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data, self.style_name, self.selected, self.collapsed = None, "classic", None, set()
        self.nodes, self._tf = [], (1.0, 0.0, 0.0)
        self.zoom, self.pan, self._drag = 1.0, [0.0, 0.0], None
        self.setMinimumHeight(260)
        self.setMouseTracking(True)
        self.setToolTip("ਪਹੀਆ: ਵੱਡਾ/ਛੋਟਾ · wheel: zoom · ਖਿੱਚੋ: ਹਿਲਾਓ · drag: move · ਦੋ ਵਾਰ ਦਬਾਓ: ਸ਼ਾਖ਼ ਬੰਦ/ਖੋਲ੍ਹੋ")

    def set_data(self, d, style_name="classic"):
        self.data, self.style_name, self.selected, self.collapsed = d, style_name, None, set()
        self.zoom, self.pan = 1.0, [0.0, 0.0]
        self._relayout()

    def _relayout(self):
        if not self.data:
            self.nodes = []
            return
        _, _, ne = _nb_mods()
        fam = ne.ensure_qt()
        d = dict(self.data)
        d["branches"] = [dict(b, leaves=[] if b.get("name") in self.collapsed else b.get("leaves", []))
                         for b in self.data.get("branches", [])]
        m = ne._qt_measure(fam)
        self.vw, self.vh = ne.mind_map_size(d, m)
        self.nodes = ne.mind_map_layout(d, self.vw, self.vh, m)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        _, _, ne = _nb_mods()
        st = ne.style(self.style_name)
        p.fillRect(self.rect(), ne._c(st["bg"]))
        if not self.nodes:
            p.setPen(ne._c(st["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "ਮਨ-ਨਕਸ਼ਾ ਇੱਥੇ ਦਿਸੇਗਾ · the mind map appears here")
            return
        s = min(self.width() / self.vw, self.height() / self.vh) * self.zoom
        ox = (self.width() - self.vw * s) / 2 + self.pan[0]
        oy = (self.height() - self.vh * s) / 2 + self.pan[1]
        self._tf = (s, ox, oy)
        p.translate(ox, oy)
        p.scale(s, s)
        ne.paint_mind_map(p, self.nodes, self.style_name, ne.ensure_qt(), self.selected)
        p.end()

    def node_at(self, pos):
        s, ox, oy = self._tf
        x, y = (pos.x() - ox) / s, (pos.y() - oy) / s
        return next((n for n in self.nodes if n["x"] <= x <= n["x"] + n["w"] and n["y"] <= y <= n["y"] + n["h"]), None)

    def mousePressEvent(self, e):
        n = self.node_at(e.position())
        if n:
            self.selected = n["id"]
            self.update()
            self.nodeClicked.emit(n["text"], n["level"])
        else:
            self._drag = (e.position().x(), e.position().y(), list(self.pan))

    def mouseReleaseEvent(self, e):
        self._drag = None

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.zoom = max(0.5, min(6.0, self.zoom * f))
        self.update()

    def reset_view(self):
        self.zoom, self.pan = 1.0, [0.0, 0.0]
        self.update()

    def zoom_step(self, factor: float):
        self.zoom = max(0.5, min(6.0, self.zoom * factor))
        self.update()

    def toggle_fold_all(self):
        if not self.data:
            return
        all_names = {b.get("name") for b in self.data.get("branches", []) if b.get("name")}
        self.collapsed = set() if len(self.collapsed) >= len(all_names) else all_names
        self._relayout()

    def mouseDoubleClickEvent(self, e):
        n = self.node_at(e.position())
        if n and n["level"] == 1:
            self.collapsed ^= {n["text"]}
            self._relayout()

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() & Qt.LeftButton:
            x0, y0, p0 = self._drag
            self.pan = [p0[0] + e.position().x() - x0, p0[1] + e.position().y() - y0]
            self.update()
            return
        self.setCursor(Qt.PointingHandCursor if self.node_at(e.position()) else Qt.OpenHandCursor)


# ══ flashcards ═══════════════════════════════════════════════════════════════════════════
class FlashcardView(QWidget):
    def __init__(self, panel, parent=None):
        super().__init__(parent)
        self.panel, self.cards, self.queue, self.cur, self.flipped = panel, [], [], None, False
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.stats = QLabel("")
        self.stats.setStyleSheet("color:#9aa1c2;")
        self.all_cards = QCheckBox("ਸਾਰੇ · all")
        self.all_cards.setToolTip("ਸਾਰੇ ਕਾਰਡ, ਸਿਰਫ਼ ਅੱਜ ਵਾਲੇ ਨਹੀਂ · all cards, not only the ones due today")
        self.stats.setWordWrap(True)
        self.all_cards.toggled.connect(self.restart)
        top.addWidget(self.stats, 1)
        top.addWidget(self.all_cards)
        lay.addLayout(top)
        self.face = QLabel("")
        self.face.setWordWrap(True)
        self.face.setAlignment(Qt.AlignCenter)
        self.face.setMinimumHeight(180)
        self.face.setStyleSheet("background:#1b2030;color:#f2f2f2;border:2px solid #F4A848;border-radius:14px;"
                                "padding:22px;font-size:20px;")
        self.face.mousePressEvent = lambda e: self.flip()
        lay.addWidget(self.face, 1)
        row = QHBoxLayout()
        self.b_flip = btn("🔄 ਪਲਟੋ · Flip", "#3c4a6b", "#fff", tip="Space", slot=self.flip)
        self.b_no = btn("❌ ਦੁਬਾਰਾ · Again", "#7c1d1d", "#fff", tip="1 / ←", slot=lambda: self.grade(False))
        self.b_yes = btn("✅ ਆਉਂਦਾ · Knew it", "#2f6b3a", "#fff", tip="2 / →", slot=lambda: self.grade(True))
        for b in (self.b_flip, self.b_no, self.b_yes):
            row.addWidget(b)
        lay.addLayout(row)

    def set_cards(self, cards):
        self.cards = list(cards)
        self.restart()

    def restart(self):
        _, nplus, _ = _nb_mods()
        nb = self.panel.nb
        self.queue = list(self.cards) if (self.all_cards.isChecked() or nb is None) else nplus.due_cards(nb, self.cards)
        self.next_card()

    def next_card(self):
        _, nplus, _ = _nb_mods()
        nb = self.panel.nb
        if nb is not None and self.cards:
            s = nplus.card_stats(nb, self.cards)
            self.stats.setText(f"ਕੁੱਲ {s['total']} · ਨਵੇਂ {s['new']} · ਸਿੱਖ ਰਹੇ {s['learning']} · ਆਉਂਦੇ {s['known']} · "
                               f"ਅੱਜ ਦੁਹਰਾਉਣੇ {len(self.queue)}")
        self.cur = self.queue.pop(0) if self.queue else None
        self.flipped = False
        self.show_face()

    def show_face(self):
        if self.cur is None:
            self.face.setText("🎉 ਅੱਜ ਦੇ ਸਾਰੇ ਕਾਰਡ ਹੋ ਗਏ · All due cards done.<br><small>Tick 'all cards' to practise more.</small>"
                              if self.cards else "ਫਲੈਸ਼ਕਾਰਡ ਬਣਾਓ · make flashcards first")
            for b in (self.b_flip, self.b_no, self.b_yes):
                b.setEnabled(False)
            return
        self.b_flip.setEnabled(True)
        self.b_no.setEnabled(self.flipped)
        self.b_yes.setEnabled(self.flipped)
        if self.flipped:
            ref = f"<br><small style='color:#9aa1c2'>{html.escape(self.cur.get('ref', ''))}</small>" if self.cur.get("ref") else ""
            self.face.setText(f"<b>{html.escape(self.cur.get('back', ''))}</b>{ref}")
        else:
            self.face.setText(html.escape(self.cur.get("front", "")))

    def flip(self):
        if self.cur is not None:
            self.flipped = not self.flipped
            self.show_face()

    def grade(self, knew):
        _, nplus, _ = _nb_mods()
        if self.cur is not None and self.panel.nb is not None:
            nplus.grade_card(self.panel.nb, self.cur, knew)
            if not knew:
                self.queue.append(self.cur)              # again later in this session
        self.next_card()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Space:
            self.flip()
        elif e.key() in (Qt.Key_1, Qt.Key_Left) and self.flipped:
            self.grade(False)
        elif e.key() in (Qt.Key_2, Qt.Key_Right) and self.flipped:
            self.grade(True)
        else:
            super().keyPressEvent(e)


# ══ quiz ════════════════════════════════════════════════════════════════════════════════
class QuizView(QWidget):
    def __init__(self, panel, parent=None):
        super().__init__(parent)
        self.panel, self.qs, self.i, self.score, self.wrong, self.answered = panel, [], 0, 0, [], False
        lay = QVBoxLayout(self)
        self.head = QLabel("")
        self.head.setWordWrap(True)
        self.head.setStyleSheet("color:#9aa1c2;")
        lay.addWidget(self.head)
        self.q = WrapLabel("")
        self.q.setStyleSheet("font-size:17px;font-weight:bold;")
        lay.addWidget(self.q)
        self.opts_box = QVBoxLayout()
        lay.addLayout(self.opts_box)
        self.group = QButtonGroup(self)
        self.feedback = WrapLabel("")
        lay.addWidget(self.feedback)
        lay.addStretch()
        row = QHBoxLayout()
        self.b_check = btn("ਜਾਂਚੋ · Check", "#F4A848", slot=self.check)
        self.b_next = btn("ਅਗਲਾ → · Next", slot=self.next_q)
        self.b_retry = btn("🔁 ਗ਼ਲਤ ਦੁਬਾਰਾ · Retry", tip="Retry the questions you got wrong", slot=self.retry_wrong)
        for b in (self.b_check, self.b_next, self.b_retry):
            row.addWidget(b)
        lay.addLayout(row)
        self.history = QLabel("")
        self.history.setWordWrap(True)
        self.history.setStyleSheet("color:#8a8fb0;font-size:11px;")
        lay.addWidget(self.history)

    def set_questions(self, qs, title=""):
        self.all_qs, self.title = list(qs), title
        self.start(self.all_qs)

    def start(self, qs):
        self.qs, self.i, self.score, self.wrong = list(qs), 0, 0, []
        self.show_q()
        self._history()

    def _history(self):
        _, nplus, _ = _nb_mods()
        if self.panel.nb is not None:
            h = nplus.quiz_history(self.panel.nb)[-5:]
            self.history.setText("ਪਿਛਲੇ ਨੰਬਰ · last scores: " + " · ".join(f"{a['score']}/{a['total']}" for a in h) if h else "")

    def show_q(self):
        for b in list(self.group.buttons()):
            self.group.removeButton(b)
        self.feedback.setText("")
        self.answered = False
        self.b_retry.setVisible(False)
        if self.i >= len(self.qs):
            self.finish()
            return
        q = self.qs[self.i]
        self.head.setText(f"ਸਵਾਲ {self.i + 1} / {len(self.qs)} · ਸਹੀ {self.score}")
        self.q.setText(q.get("q", ""))
        while self.opts_box.count():
            item = self.opts_box.takeAt(0)
            if item.widget():
                item.widget().hide()                       # gone at once, freed on the next event loop pass
                item.widget().deleteLater()
        for j, o in enumerate(q.get("options", [])):
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rb = QRadioButton(f"{'ABCDEF'[j]}.")
            rb.setStyleSheet("font-size:15px;padding:4px;")
            lab = WrapLabel(str(o))                        # long answers wrap instead of widening the window
            lab.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            lab.setStyleSheet("font-size:15px;")
            lab.mousePressEvent = lambda e, b=rb: b.setChecked(True) if b.isEnabled() else None
            rb.option_label = lab
            rl.addWidget(rb)
            rl.addWidget(lab, 1)
            self.group.addButton(rb, j)
            self.opts_box.addWidget(row)
            row.show()
        self.b_check.setEnabled(True)
        self.b_next.setEnabled(False)

    def check(self):
        if self.answered or self.i >= len(self.qs):
            return
        pick = self.group.checkedId()
        if pick < 0:
            self.feedback.setText("ਪਹਿਲਾਂ ਇੱਕ ਜਵਾਬ ਚੁਣੋ · choose an answer first")
            return
        q = self.qs[self.i]
        right = pick == q.get("answer", 0)
        self.answered = True
        if right:
            self.score += 1
        else:
            self.wrong.append(self.all_qs.index(q) if q in self.all_qs else self.i)
        for b in self.group.buttons():
            j = self.group.id(b)
            b.setEnabled(False)
            if j == q.get("answer", 0):
                b.option_label.setStyleSheet("font-size:15px;color:#6fdc8c;font-weight:bold;")
            elif j == pick:
                b.option_label.setStyleSheet("font-size:15px;color:#ff7b7b;text-decoration:line-through;")
        why = html.escape(q.get("why", ""))
        ref = html.escape(q.get("ref", ""))
        self.feedback.setText(("✅ <b>ਸਹੀ!</b> " if right else "❌ <b>ਗ਼ਲਤ।</b> ") + why +
                              (f" <span style='color:#9aa1c2'>[{ref}]</span>" if ref else ""))
        self.b_check.setEnabled(False)
        self.b_next.setEnabled(True)

    def next_q(self):
        self.i += 1
        self.show_q()

    def finish(self):
        _, nplus, _ = _nb_mods()
        n = len(self.qs)
        self.head.setText("")
        self.q.setText(f"🏁 ਨਤੀਜਾ · Score: {self.score} / {n}")
        self.feedback.setText("ਸ਼ਾਬਾਸ਼! ਸਾਰੇ ਸਹੀ।" if self.score == n else "ਗ਼ਲਤ ਵਾਲੇ ਸਵਾਲ ਦੁਬਾਰਾ ਕਰੋ।")
        self.b_check.setEnabled(False)
        self.b_next.setEnabled(False)
        self.b_retry.setVisible(bool(self.wrong))
        if self.panel.nb is not None and n:
            nplus.record_quiz(self.panel.nb, self.score, n, self.wrong, self.title)
            self._history()

    def retry_wrong(self):
        self.start([self.all_qs[k] for k in self.wrong if k < len(self.all_qs)])


# ══ slide editor (slide deck output and the video outline) ═══════════════════════════════
class SlidesView(QWidget):
    renderVideo = Signal(dict)

    def __init__(self, panel, parent=None):
        super().__init__(parent)
        self.panel, self.deck, self.kind, self.cur = panel, None, "slide_deck", -1
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("ਸ਼ੈਲੀ · Style:"))
        self.style_box = _compact(QComboBox(), 10)
        _, _, ne = _nb_mods()
        for k, v in ne.STYLES.items():
            self.style_box.addItem(v["label"], k)
        self.style_box.currentIndexChanged.connect(self.preview)
        top.addWidget(self.style_box, 1)
        self.info = QLabel("")
        self.info.setStyleSheet("color:#9aa1c2;")
        self.info.setWordWrap(True)
        top.addWidget(self.info, 2)
        lay.addLayout(top)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self.select)
        ll.addWidget(self.list, 1)
        r = QHBoxLayout()
        for t, tip, f in (("＋", "add a slide", self.add_slide), ("－", "remove this slide", self.del_slide),
                          ("↑", "move up", lambda: self.move(-1)), ("↓", "move down", lambda: self.move(1))):
            r.addWidget(ibtn(t, tip, f))
        ll.addLayout(r)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.pic = QLabel()
        self.pic.setAlignment(Qt.AlignCenter)
        self.pic.setMinimumSize(160, 120)
        self.pic.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)   # the picture must not size the window
        rl.addWidget(self.pic, 2)
        self.e_title = QLineEdit()
        self.e_title.setPlaceholderText("ਸਿਰਲੇਖ · Title")
        self.e_bullets = QPlainTextEdit()
        self.e_bullets.setPlaceholderText("ਨੁਕਤੇ — ਹਰ ਲਾਈਨ ਇੱਕ · Bullets, one per line")
        self.e_notes = QPlainTextEdit()
        self.e_notes.setPlaceholderText("ਬੋਲਣ ਵਾਲੀ ਲਿਖਤ (ਵੀਡੀਓ ਵਿੱਚ ਇਹੀ ਬੋਲੀ ਜਾਵੇਗੀ) · Narration / speaker notes")
        for w, h in ((self.e_bullets, 90), (self.e_notes, 70)):
            w.setMaximumHeight(h)
        rl.addWidget(self.e_title)
        rl.addWidget(self.e_bullets)
        rl.addWidget(self.e_notes)
        for w in (self.e_title,):
            w.editingFinished.connect(self.store)
        self.e_bullets.textChanged.connect(self._dirty)
        self.e_notes.textChanged.connect(self._dirty)
        split.addWidget(right)
        self.list.setMinimumWidth(120)
        split.setSizes([170, 520])
        lay.addWidget(split, 1)
        row = QHBoxLayout()
        row.addWidget(btn("💾 ਸੰਭਾਲੋ · Save edits", slot=self.save))
        self.b_video = btn("🎬 ਵੀਡੀਓ ਬਣਾਓ · Make video", "#F4A848",
                           slot=lambda: (self.store(), self.renderVideo.emit(self.deck)))
        row.addWidget(self.b_video)
        lay.addLayout(row)

    def _dirty(self):
        self._pending = True

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.preview()

    def set_deck(self, deck, kind="slide_deck", style_name=None):
        self.deck, self.kind = deck, kind
        if style_name:
            i = self.style_box.findData(style_name)
            if i >= 0:
                self.style_box.setCurrentIndex(i)
        self.b_video.setVisible(kind == "video")
        self.info.setText(("🎬 ਖਰੜਾ: ਵੇਖੋ, ਬਦਲੋ, ਫਿਰ ਵੀਡੀਓ · outline: review, edit, render"
                           if kind == "video" else f"{len(deck.get('slides', []))} ਸਲਾਈਡਾਂ"))
        self.refresh_list(0)

    def refresh_list(self, row=0):
        self.list.blockSignals(True)
        self.list.clear()
        for i, s in enumerate(self.deck.get("slides", []) if self.deck else []):
            self.list.addItem(f"{i + 1}. {s.get('title', '')}")
        self.list.blockSignals(False)
        self.cur = -1
        if self.list.count():
            self.list.setCurrentRow(min(row, self.list.count() - 1))

    def store(self):
        if not self.deck or not (0 <= self.cur < len(self.deck["slides"])):
            return
        s = self.deck["slides"][self.cur]
        s["title"] = self.e_title.text().strip()
        s["bullets"] = [x.strip() for x in self.e_bullets.toPlainText().splitlines() if x.strip()]
        key = "narration" if self.kind == "video" else "notes"
        s[key] = self.e_notes.toPlainText().strip()
        if self.kind == "video":
            s["notes"] = s[key]
        it = self.list.item(self.cur)
        if it:
            it.setText(f"{self.cur + 1}. {s['title']}")
        self.preview()

    def select(self, row):
        if self.cur >= 0:
            self.store()
        self.cur = row
        if not self.deck or not (0 <= row < len(self.deck["slides"])):
            return
        s = self.deck["slides"][row]
        self.e_title.setText(s.get("title", ""))
        self.e_bullets.setPlainText("\n".join(s.get("bullets") or []))
        self.e_notes.setPlainText(s.get("narration") or s.get("notes") or "")
        self.preview()

    def preview(self):
        if not self.deck or not (0 <= self.cur < len(self.deck.get("slides", []))):
            self.pic.clear()
            return
        _, _, ne = _nb_mods()
        size = (1080, 1920) if self.deck.get("format") == "short" else (1920, 1080)
        img = ne.slide_image(self.deck, self.cur, self.style_box.currentData(), size,
                             eyebrow=self.panel.nb.name if self.panel.nb else "")
        pm = QPixmap.fromImage(img).scaled(max(160, self.pic.width() - 4), max(120, self.pic.height() - 4),
                                           Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.pic.setPixmap(pm)

    def add_slide(self):
        if not self.deck:
            return
        self.store()
        self.deck["slides"].insert(self.cur + 1, {"title": "ਨਵੀਂ ਸਲਾਈਡ", "bullets": [], "notes": "", "narration": "", "ref": ""})
        self.refresh_list(self.cur + 1)

    def del_slide(self):
        if self.deck and len(self.deck["slides"]) > 1 and self.cur >= 0:
            del self.deck["slides"][self.cur]
            self.refresh_list(max(0, self.cur - 1))

    def move(self, d):
        if not self.deck or self.cur < 0:
            return
        self.store()
        j = self.cur + d
        sl = self.deck["slides"]
        if 0 <= j < len(sl):
            sl[self.cur], sl[j] = sl[j], sl[self.cur]
            self.refresh_list(j)

    def save(self):
        self.store()
        nb = self.panel.nb
        if nb is None or not self.deck:
            return
        out_dir = nb.dir / "outputs"
        out_dir.mkdir(parents=True, exist_ok=True)
        if self.kind == "video":
            name = f"video_overview_{self.deck.get('format', 'explainer')}.json"
        else:
            name = "slide_deck.json"
            try:
                vn, _, _ = _nb_mods()
                md = vn._studio_markdown("slide_deck", vn.Notebook.STUDIO["slide_deck"][0], self.deck, nb,
                                         self.deck.get("_mode") or "edited")
                (out_dir / "slide_deck.md").write_text(md, encoding="utf-8")
            except Exception:
                pass
        (out_dir / name).write_text(json.dumps(self.deck, ensure_ascii=False, indent=1), encoding="utf-8")
        self.panel._refresh_made()
        self.panel.status.setText(f"💾 ਸੰਭਾਲਿਆ · saved: {name}")


# ══ discover sources (Wikipedia) ═══════════════════════════════════════════════════════════
class DiscoverDialog(QDialog, JobHost):
    def __init__(self, parent=None, query=""):
        super().__init__(parent)
        self.setWindowTitle("🔎 ਸਰੋਤ ਲੱਭੋ · Discover sources (Wikipedia)")
        self.resize(640, 480)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("ਪੰਜਾਬੀ ਅਤੇ English Wikipedia ਵਿੱਚ ਲੱਭੋ। ਜੋ ਲੇਖ ਚਾਹੀਦੇ ਹਨ ਉਹਨਾਂ ਉੱਤੇ ✓ ਲਾਓ।\n"
                             "Search Punjabi and English Wikipedia; tick the articles to add."))
        row = QHBoxLayout()
        self.q = QLineEdit(query)
        self.q.setPlaceholderText("ਵਿਸ਼ਾ · topic, e.g. ਹਾਰਮੋਨੀਅਮ")
        self.q.returnPressed.connect(self.search)
        row.addWidget(self.q, 1)
        row.addWidget(btn("ਲੱਭੋ · Search", "#F4A848", slot=self.search))
        lay.addLayout(row)
        self.res = QListWidget()
        lay.addWidget(self.res, 1)
        bar, status = self.busy_widgets()
        lay.addWidget(bar)
        lay.addWidget(status)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("ਜੋੜੋ · Add ticked")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        if query:
            self.search()

    def search(self):
        q = self.q.text().strip()
        if not q:
            return
        _, nplus, _ = _nb_mods()
        self.run_job(nplus.search_wikipedia, q, on_done=self.show_results, busy="🔎 ਲੱਭ ਰਿਹਾ ਹਾਂ…")

    def show_results(self, res):
        self.res.clear()
        for r in res:
            if r.get("error"):
                self.res.addItem(f"⚠️ {r['lang']}: {r['snippet']}")
                continue
            it = QListWidgetItem(f"[{r['lang']}] {r['title']} — {r['snippet'][:120]}")
            it.setData(Qt.UserRole, r["url"])
            it.setToolTip(r["url"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            self.res.addItem(it)
        self.status.setText(f"{sum(1 for r in res if not r.get('error'))} ਨਤੀਜੇ · results")

    def chosen(self):
        return [self.res.item(i).data(Qt.UserRole) for i in range(self.res.count())
                if self.res.item(i).data(Qt.UserRole) and self.res.item(i).checkState() == Qt.Checked]


# ══ the panel ═══════════════════════════════════════════════════════════════════════════
class NotebookPanel(QWidget, JobHost, TourHost):
    MODEL_SCREEN = "notebook"
    TOUR_PAGE = "notebook"
    SOURCE_EXTS = {"pdf", "txt", "md", "wav", "mp3", "m4a", "flac", "ogg", "aac", "mp4", "mov", "mkv", "webm",
                   "vtt", "srt", "png", "jpg", "jpeg", "docx", "epub", "csv", "tsv", "xlsx", "pptx", "html", "htm"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.nb = None
        self.current = None              # (kind, data, md_path)
        self._shown_md = ""
        self._media_meta = {}
        self.player = Player(self)
        try:
            _, _, ne = _nb_mods()
            ne.ensure_qt()               # register the Gurmukhi font in the GUI thread
        except Exception:
            pass
        self._build()
        self._refresh_notebooks(select_first=True)

    # ── 🧭 ਸੈਰ ──
    def showEvent(self, e):
        super().showEvent(e)
        self.tour_on_show()

    def tour_steps(self):
        return [
            Step(self.nb_list, "📓 ਨੋਟਬੁੱਕਾਂ",
                 "ਹਰ ਵਿਸ਼ੇ ਦੀ ਆਪਣੀ ਨੋਟਬੁੱਕ — ਇੱਕ ਰਾਗ, ਇੱਕ ਕਿਤਾਬ, ਇੱਕ ਕਥਾ. <b>＋ ਨਵੀਂ</b> ਨਾਲ ਸ਼ੁਰੂ ਕਰੋ."),
            Step(self.src_list, "📚 ਸਰੋਤ",
                 "PDF, ਲਿਖਤ, ਆਵਾਜ਼, ਤਸਵੀਰ ਜਾਂ link ਪਾਓ. ਜਵਾਬ ਸਿਰਫ਼ ਇਨ੍ਹਾਂ ਸਰੋਤਾਂ ਵਿੱਚੋਂ ਆਉਂਦੇ ਹਨ; ✓ ਵਾਲੇ ਹੀ ਵਰਤੇ ਜਾਂਦੇ ਹਨ."),
            Step(self.q_edit, "💬 ਸਵਾਲ ਪੁੱਛੋ",
                 "ਆਪਣੇ ਸਰੋਤਾਂ ਬਾਰੇ ਪੰਜਾਬੀ ਜਾਂ ਅੰਗਰੇਜ਼ੀ ਵਿੱਚ ਪੁੱਛੋ — ਜਵਾਬ ਨਾਲ ਦੱਸਿਆ ਜਾਂਦਾ ਹੈ ਕਿ ਕਿਹੜੇ ਸਰੋਤ ਵਿੱਚੋਂ ਹੈ."),
            Step(self.rtabs, "✨ ਬਣਾਓ",
                 "ਸਾਰ, ਸਮਾਂ-ਰੇਖਾ, flashcards, ਕੁਇਜ਼, mind map, slides, ਆਡੀਓ ਗੱਲਬਾਤ ਅਤੇ ਵੀਡੀਓ — ਸਭ ਤੁਹਾਡੇ ਸਰੋਤਾਂ ਤੋਂ. "
                 "ਬਣੀਆਂ ਚੀਜ਼ਾਂ '🕘 ਬਣੇ' ਵਿੱਚ ਰਹਿੰਦੀਆਂ ਹਨ."),
        ]

    # ── UI ──────────────────────────────────────────────────────────────────
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)
        head = QHBoxLayout()
        t = QLabel("📓 <b>ਵਿਰਾਸਤ ਨੋਟਬੁੱਕ</b> · Notebook")
        t.setToolTip("ਸਰੋਤ ਪਾਓ, ਸਵਾਲ ਪੁੱਛੋ, ਸਿੱਖੋ ਅਤੇ ਬਣਾਓ · add sources, ask, learn and create")
        t.setTextFormat(Qt.RichText)
        t.setStyleSheet("color:#ffcc00;font-size:15px;")
        head.addWidget(t)
        head.addStretch()
        head.addWidget(self.tour_button())
        head.addWidget(QLabel("ਦਿਮਾਗ਼:"))
        self.brain = QComboBox()
        self.brain.addItems(["ਮੇਰੇ models · my models (⚙️)", "ਸਿਰਫ਼ local · local only", "ਬਿਨਾਂ AI · no AI"])
        _compact(self.brain, 14)
        self.brain.setToolTip("No AI: summary, timeline, flashcards, quiz, mind map, table, infographic and slides are "
                              "built from the sources' own sentences; answers quote the sources.")
        head.addWidget(self.brain)
        try:                                            # 🧠 ਇਸ ਸਕ੍ਰੀਨ ਦਾ model (2026-11-22)
            from model_picker import ModelPicker
            self.model_pick = ModelPicker("notebook", "text")
            self.model_pick.box.currentIndexChanged.connect(self._on_model_picked)
            head.addWidget(self.model_pick)
        except Exception:
            self.model_pick = None
        head.addWidget(QLabel("ਭਾਸ਼ਾ:"))
        self.lang = QComboBox()
        for name, code in LANGS:
            self.lang.addItem(name, code)
        self.lang.setToolTip("Language of answers and outputs (sources can be in any language)")
        _compact(self.lang, 7)
        head.addWidget(self.lang)
        self.autoplay = QCheckBox("▶ ਆਪੇ ਚਲਾਓ")
        self.autoplay.setToolTip("ਤਿਆਰ ਹੋਣ ਤੇ ਆਪੇ ਚਲਾਓ · play audio/video when ready")
        self.autoplay.setChecked(True)
        head.addWidget(self.autoplay)
        root.addLayout(head)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self._left())
        split.addWidget(self._middle())
        split.addWidget(self._right())
        split.setSizes([215, 330, 460])
        split.setChildrenCollapsible(False)
        root.addWidget(split, 1)
        bar, status = self.busy_widgets()
        root.addWidget(bar)
        root.addWidget(status)
        self.status.setText("ਤਿਆਰ। ਨੋਟਬੁੱਕ ਚੁਣੋ ਜਾਂ ਨਵੀਂ ਬਣਾਓ · choose or create a notebook")

    def _left(self):
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        gb = QGroupBox("ਨੋਟਬੁੱਕਾਂ · Notebooks")
        gl = QVBoxLayout(gb)
        self.nb_list = QListWidget()
        self.nb_list.setMinimumHeight(60)
        self.nb_list.currentTextChanged.connect(self._open_notebook)
        gl.addWidget(self.nb_list)
        r = QHBoxLayout()
        r.addWidget(btn("＋ ਨਵੀਂ · New", slot=self._new_notebook))
        r.addWidget(btn("📂 ਫੋਲਡਰ", slot=self._open_outputs))
        gl.addLayout(r)
        ll.addWidget(gb, 1)
        gs = QGroupBox("ਸਰੋਤ · Sources (✓ = ਵਰਤੋ)")
        sl = QVBoxLayout(gs)
        self.src_list = QListWidget()
        self.src_list.setMinimumHeight(75)
        self.src_list.itemChanged.connect(self._source_toggled)
        self.src_list.itemDoubleClicked.connect(lambda it: self._show_source())
        sl.addWidget(self.src_list, 1)
        r1 = QHBoxLayout()
        r1.addWidget(btn("📄 ਫਾਈਲਾਂ", tip="PDF, Word, EPUB, Excel, CSV, PowerPoint, web page, text, audio, image",
                         slot=self._add_file))
        r1.addWidget(btn("🔎 ਲੱਭੋ", tip="Discover: Wikipedia in Punjabi and English", slot=self._discover))
        r1.addWidget(ibtn("📋", "ਲਿਖਤ ਚਿਪਕਾ ਕੇ ਸਰੋਤ ਬਣਾਓ · Paste text as a source", self._paste_text, 40))
        sl.addLayout(r1)
        r2 = QHBoxLayout()
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://… · YouTube · Wikipedia link")
        self.url_edit.returnPressed.connect(self._add_url)
        r2.addWidget(self.url_edit, 1)
        r2.addWidget(ibtn("🌐", "Add this link as a source", self._add_url, 40))
        sl.addLayout(r2)
        r3 = QHBoxLayout()
        r3.addWidget(btn("👁 ਵੇਖੋ", tip="View the source: its guide (summary, key topics, questions) and its text",
                         slot=self._show_source))
        self.guide_b = ibtn("📘", "ਸਰੋਤ ਗਾਈਡ: model ਸਾਰਾ ਸਰੋਤ ਹਿੱਸਾ-ਹਿੱਸਾ ਪੜ੍ਹ ਕੇ ਸਾਰ, ਮੁੱਖ ਵਿਸ਼ੇ ਅਤੇ ਸਵਾਲ ਬਣਾਉਂਦਾ ਹੈ (ਵੱਡੇ ਸਰੋਤ ਲਈ ਸਮਾਂ "
                            "ਲੱਗਦਾ ਹੈ; ਇੱਕ ਵਾਰ ਪੜ੍ਹਿਆ ਸੰਭਾਲਿਆ ਰਹਿੰਦਾ ਹੈ).\nSource guide: the model reads the whole source part by "
                            "part and writes a summary, key topics and questions.", self._source_guide, 40)
        r3.addWidget(self.guide_b)
        r3.addWidget(btn("🗑 ਹਟਾਓ", tip="Remove: takes the source out of this notebook; its files are kept in sources/_removed",
                         slot=self._remove_source))
        sl.addLayout(r3)
        ll.addWidget(gs, 2)
        gn = QGroupBox("📌 ਨੋਟ · Notes")
        nl = QVBoxLayout(gn)
        self.notes = QListWidget()
        self.notes.setMinimumHeight(55)
        self.notes.itemDoubleClicked.connect(self._show_note)
        nl.addWidget(self.notes, 1)
        r4 = QHBoxLayout()
        r4.addWidget(btn("📝 ਨਵਾਂ", slot=self._new_note))
        r4.addWidget(btn("➕ ਸਰੋਤ", tip="Turn the notes into a source", slot=self._notes_to_source))
        r4.addWidget(ibtn("🗑", "Delete the selected note", self._del_note))
        nl.addLayout(r4)
        ll.addWidget(gn, 1)
        return left

    def _middle(self):
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(QLabel("<b>💬 ਗੱਲਬਾਤ</b>"))
        row.addStretch()
        self.persona = QComboBox()
        self.persona.setToolTip("ਜਵਾਬ ਦਾ ਅੰਦਾਜ਼ · answer style (persona)")
        _, nplus, _ = _nb_mods()
        for k, (lab, _) in nplus.PERSONAS.items():
            self.persona.addItem(lab, k)
        _compact(self.persona, 10)
        self.persona.currentIndexChanged.connect(lambda: self.custom_persona.setVisible(self.persona.currentData() == "custom"))
        row.addWidget(self.persona)
        row.addWidget(ibtn("🧹", "Clear the chat (a dated copy is kept)", self._clear_chat))
        ml.addLayout(row)
        self.custom_persona = QLineEdit()
        self.custom_persona.setPlaceholderText("ਆਪਣਾ ਅੰਦਾਜ਼ · your style, e.g. 'answer like a radio presenter'")
        self.custom_persona.setVisible(False)
        ml.addWidget(self.custom_persona)
        self.chat = QTextBrowser()
        self.chat.setOpenLinks(False)
        self.chat.anchorClicked.connect(self._chat_link)
        ml.addWidget(self.chat, 1)
        self.suggest = QLabel("")
        self.suggest.setWordWrap(True)
        self.suggest.setTextFormat(Qt.RichText)
        self.suggest.linkActivated.connect(lambda q: self._ask(q))
        ml.addWidget(self.suggest)
        qrow = QHBoxLayout()
        self.q_edit = QLineEdit()
        self.q_edit.setPlaceholderText("ਸਵਾਲ ਲਿਖੋ… (Enter) · ask about your sources")
        self.q_edit.returnPressed.connect(self._ask)
        qrow.addWidget(self.q_edit, 1)
        self.c_len = QComboBox()                               # 2026-11-16: ਜਵਾਬ ਦੀ ਲੰਬਾਈ (NotebookLM: response length)
        self.c_len.setToolTip("ਜਵਾਬ ਦੀ ਲੰਬਾਈ · answer length")
        for k, (lab, _) in nplus.LENGTHS.items():
            self.c_len.addItem(lab, k)
        _compact(self.c_len, 6)
        qrow.addWidget(self.c_len)
        qrow.addWidget(btn("ਪੁੱਛੋ · Ask", "#F4A848", slot=self._ask))
        ml.addLayout(qrow)
        self._answers = []
        return mid

    def _right(self):
        self.rtabs = QTabWidget()
        self.rtabs.addTab(self._create_tab(), "✨ ਬਣਾਓ · Create")
        self.rtabs.addTab(self._result_tab(), "📄 ਨਤੀਜਾ · Result")
        self.rtabs.addTab(self._made_tab(), "🕘 ਬਣੇ · Made")
        return self.rtabs

    def _create_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(8)

        # ── NOTEBOOKLM-STYLE 8 STUDIO TILES (2 × 4 Clean Card Grid) ──
        tiles_box = QGroupBox("✨ Studio — ਨਵਾਂ ਬਣਾਓ · Generate new (1-Click)")
        tg = QGridLayout(tiles_box)
        tg.setSpacing(6)
        tile_defs = [
            ("🎙️ Audio Overview\n2-ਹੋਸਟ ਪੌਡਕਾਸਟ", "#282c42", "#e8ecff", self._audio),
            ("🎬 Video Overview\nਸਲਾਈਡ ਵੀਡੀਓ", "#26332d", "#e8fff0", self._video),
            ("🧠 Mind Map\nਮਨ-ਨਕਸ਼ਾ ★", "#332638", "#f7e8ff", lambda: self._studio("mind_map")),
            ("📑 Slide Deck\nਸਲਾਈਡ ਡੈੱਕ ★", "#363125", "#fff5e0", lambda: self._studio("slide_deck")),
            ("🃏 Flashcards\nਫਲੈਸ਼ਕਾਰਡ ★", "#382c25", "#ffece0", lambda: self._studio("flashcards")),
            ("❓ Quiz\nਕੁਇਜ਼ ★", "#24303b", "#e0f2ff", lambda: self._studio("quiz")),
            ("📊 Infographic\nਇਨਫੋਗ੍ਰਾਫਿਕ ★", "#352635", "#fce8ff", lambda: self._studio("infographic")),
            ("📄 Reports\nਸਾਰ · Summary ★", "#2d3325", "#f0ffe0", lambda: self._studio("summary")),
        ]
        for idx, (label, bg, fg, slot) in enumerate(tile_defs):
            tb = QPushButton(label)
            tb.setStyleSheet(
                f"QPushButton{{background:{bg};color:{fg};border:1px solid #3c4260;border-radius:10px;"
                f"padding:8px 6px;font-weight:600;text-align:left;}}"
                f"QPushButton:hover{{border:1px solid #F4A848;background:#323856;}}"
            )
            tb.clicked.connect(slot)
            tg.addWidget(tb, idx // 2, idx % 2)
        lay.addWidget(tiles_box)

        # ── Audio Overview Controls + Live Mic Join ──
        ga = QGroupBox("🎙 ਦੋ-ਹੋਸਟ ਗੱਲਬਾਤ · Audio Overview (ਹਰਪ੍ਰੀਤ + ਸਿਮਰਨ)")
        al = QGridLayout(ga)
        self.a_fmt = QComboBox()
        for lab, v in (("ਡੂੰਘੀ · Deep dive", "deep_dive"), ("ਛੋਟੀ · Brief", "brief"), ("ਬਹਿਸ · Debate", "debate"),
                       ("ਸਮੀਖਿਆ · Critique", "critique")):
            self.a_fmt.addItem(lab, v)
        self.a_len = QComboBox()
        for lab, v in (("ਲੰਬਾਈ: ਆਮ · default", "default"), ("ਛੋਟੀ · shorter", "short"), ("ਲੰਬੀ · longer", "long")):
            self.a_len.addItem(lab, v)
        self.a_voice = QComboBox()
        self.a_voice.addItem("🔊 Auto (ਮੁਫ਼ਤ ਵਧੀਆ · Free Best)", "auto")
        self.a_voice.addItem("💻 Offline Local (ਬਿਨਾਂ Internet)", "mms_local")
        _compact(self.a_fmt, 9)
        _compact(self.a_len, 9)
        _compact(self.a_voice, 10)
        al.addWidget(self.a_fmt, 0, 0)
        al.addWidget(self.a_len, 0, 1)
        al.addWidget(btn("🎙 ਬਣਾਓ · Make", "#F4A848", slot=self._audio), 0, 2)
        al.addWidget(self.a_voice, 1, 0, 1, 3)
        self.host_q = QLineEdit()
        self.host_q.setPlaceholderText("ਹੋਸਟਾਂ ਨੂੰ ਸਵਾਲ ਪੁੱਛੋ · ask the hosts…")
        self.host_q.returnPressed.connect(self._ask_hosts)
        al.addWidget(self.host_q, 2, 0, 1, 1)
        al.addWidget(btn("ਪੁੱਛੋ · Ask", slot=self._ask_hosts), 2, 1)
        al.addWidget(btn("🎤 ਬੋਲ ਕੇ Join", "#167a52", fg="#fff",
                         tip="ਮਾਈਕ ਵਿੱਚ 5 ਸਕਿੰਟ ਸਵਾਲ ਬੋਲੋ — ਹਰਪ੍ਰੀਤ ਤੇ ਸਿਮਰਨ ਜਵਾਬ ਦੇਣਗੇ! · Speak to join live",
                         slot=self._mic_join_hosts), 2, 2)
        lay.addWidget(ga)

        # ── Video Overview Controls ──
        gv = QGroupBox("🎬 ਵੀਡੀਓ · Video Overview (ਸਲਾਈਡਾਂ + Motion + ਸੰਗੀਤ)")
        vl = QGridLayout(gv)
        self.v_fmt = QComboBox()
        for lab, v in (("ਸਮਝਾਉਣ ਵਾਲੀ · Explainer 16:9", "explainer"), ("ਛੋਟੀ · Brief 16:9", "brief"),
                       ("Shorts / Reels 9:16 (~1 ਮਿੰਟ)", "short")):
            self.v_fmt.addItem(lab, v)
        _compact(self.v_fmt, 14)
        vl.addWidget(self.v_fmt, 0, 0, 1, 2)
        vl.addWidget(btn("📝 ਪਹਿਲਾਂ ਖਰੜਾ · Outline first", tip="Write the slides, check and edit them, then render",
                         slot=self._video_outline), 1, 0)
        vl.addWidget(btn("⚡ ਸਿੱਧੀ ਵੀਡੀਓ · Straight to video", "#F4A848", slot=self._video), 1, 1)
        lay.addWidget(gv)

        # ── Reports & Extra Written Outputs ──
        grid_box = QGroupBox("📄 ਹੋਰ ਰਿਪੋਰਟਾਂ ਤੇ ਲਿਖਤ · Reports & Study (★ = ਬਿਨਾਂ AI ਵੀ)")
        grid = QGridLayout(grid_box)
        for i, (lab, kind, needs_ai) in enumerate(KIND_LABELS):
            b = btn(lab + ("" if needs_ai else " ★"), slot=lambda _=False, k=kind: self._studio(k))
            grid.addWidget(b, i // 2, i % 2)
        lay.addWidget(grid_box)

        # ── Collapsible Options Drawer ──
        self._opts_toggle = QPushButton("⚙️ ਚੋਣਾਂ · Options (▼)")
        self._opts_toggle.setCheckable(True)
        self._opts_toggle.setChecked(True)
        self._opts_toggle.setStyleSheet("QPushButton{text-align:left;padding:5px 8px;background:#16192c;border:1px solid #2b3154;border-radius:6px;color:#cfd6f6;}")
        lay.addWidget(self._opts_toggle)

        opts = QGroupBox()
        og = QGridLayout(opts)
        self.o_focus = QLineEdit()
        self.o_focus.setPlaceholderText("ਖ਼ਾਸ ਵਿਸ਼ਾ (ਵਿਕਲਪਿਕ) · focus topic (optional)")
        og.addWidget(self.o_focus, 0, 0, 1, 4)
        self.o_count = QComboBox()
        for lab, v in (("ਗਿਣਤੀ: ਆਮ · standard", "standard"), ("ਘੱਟ · fewer", "fewer"), ("ਵੱਧ · more", "more")):
            self.o_count.addItem(lab, v)
        self.o_diff = QComboBox()
        for lab, v in (("ਮੁਸ਼ਕਲ: ਦਰਮਿਆਨੀ · medium", "medium"), ("ਆਸਾਨ · easy", "easy"), ("ਔਖੀ · hard", "hard")):
            self.o_diff.addItem(lab, v)
        self.o_variant = QComboBox()
        for lab, v in (("ਸਲਾਈਡਾਂ: ਪੜ੍ਹਨ ਲਈ · detailed", "detailed"), ("ਬੋਲਣ ਲਈ · presenter", "presenter")):
            self.o_variant.addItem(lab, v)
        self.o_style = QComboBox()
        _, _, ne = _nb_mods()
        for k, v in ne.STYLES.items():
            self.o_style.addItem("ਸ਼ੈਲੀ: " + v["label"], k)
        for c in (self.o_count, self.o_diff, self.o_variant, self.o_style):
            _compact(c, 12)
        og.addWidget(self.o_count, 1, 0, 1, 2)
        og.addWidget(self.o_diff, 1, 2, 1, 2)
        og.addWidget(self.o_variant, 2, 0, 1, 2)
        og.addWidget(self.o_style, 2, 2, 1, 2)
        self.o_audience = QLineEdit()
        self.o_audience.setPlaceholderText("ਕਿਸ ਲਈ? · audience, e.g. 'school students'")
        og.addWidget(self.o_audience, 3, 0, 1, 4)
        self.o_prompt = QLineEdit()
        self.o_prompt.setPlaceholderText("🧾 ਆਪਣੀ ਰਿਪੋਰਟ: ਕੀ ਲਿਖਣਾ ਹੈ? · what should the report be?")
        og.addWidget(self.o_prompt, 4, 0, 1, 4)
        self.o_depth = QComboBox()
        self.o_depth.addItem("ਪੜ੍ਹਤ: ਆਮ · standard", "standard")
        self.o_depth.addItem("📚 ਪੂਰੀ ਪੜ੍ਹਤ · read everything", "deep")
        self.o_depth.setToolTip(
            "ਆਮ: ਸਰੋਤ ਛੋਟੇ ਹੋਣ ਤਾਂ ਸਾਰੀ ਲਿਖਤ; ਵੱਡੇ ਹੋਣ ਤਾਂ ਹਰ ਹਿੱਸੇ ਦਾ ਸਭ ਤੋਂ ਮੁੱਖ ਵਾਕ.\n"
            "📚 ਪੂਰੀ ਪੜ੍ਹਤ: model ਪਹਿਲਾਂ ਹਰ ਸਰੋਤ ਦਾ ਹਰ ਹਿੱਸਾ ਪੜ੍ਹ ਕੇ ਤੱਥ ਕੱਢਦਾ ਹੈ (ਹਰ ਤੱਥ ਲਿਖਤ ਨਾਲ ਪਰਖਿਆ ਜਾਂਦਾ ਹੈ), ਫਿਰ ਉਨ੍ਹਾਂ ਤੋਂ ਬਣਾਉਂਦਾ ਹੈ.\n\n"
            "Standard: whole text when small; otherwise key sentences of every part.\n"
            "Read everything: map-reduce over every section with fact verification.")
        self.o_context = QComboBox()
        import notebook_deep as nd0
        for k in ("small", "medium", "large"):
            self.o_context.addItem("Model: " + nd0.BUDGET_NOTE[k], k)
        self.o_context.setToolTip("ਤੁਹਾਡਾ model ਇੱਕ ਵਾਰ ਵਿੱਚ ਕਿੰਨੀ ਲਿਖਤ ਪੜ੍ਹ ਸਕਦਾ ਹੈ. Cloud models ਲਈ ਆਪਣੇ-ਆਪ 'large' ਚੁਣਿਆ ਜਾਂਦਾ ਹੈ।")
        for c in (self.o_depth, self.o_context):
            _compact(c, 12)
        og.addWidget(self.o_depth, 5, 0, 1, 2)
        og.addWidget(self.o_context, 5, 2, 1, 2)
        self._opts_box = opts
        self._opts_toggle.toggled.connect(lambda on: (opts.setVisible(on), self._opts_toggle.setText(f"⚙️ ਚੋਣਾਂ · Options ({'▼' if on else '▶'})")))
        lay.addWidget(opts)

        lay.addStretch()
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(w)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        return sc

    def _result_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 4, 4, 4)
        self.r_title = QLabel("")
        self.r_title.setMinimumWidth(10)
        self.r_title.setWordWrap(True)
        self.r_title.setStyleSheet("color:#F4A848;font-weight:bold;")
        lay.addWidget(self.r_title)
        self.r_cover = QLabel("")                              # ਇਹ ਚੀਜ਼ ਕਿੰਨਾ ਪੜ੍ਹ ਕੇ ਬਣੀ
        self.r_cover.setMinimumWidth(10)
        self.r_cover.setWordWrap(True)
        self.r_cover.setStyleSheet("color:#8a8fb0;font-size:11px;")
        self.r_cover.hide()
        lay.addWidget(self.r_cover)
        self.stack = QStackedWidget()
        self.v_text = QTextBrowser()
        self.v_text.setOpenLinks(False)
        self.v_text.anchorClicked.connect(self._result_link)
        self.v_mind = QWidget()
        mv = QVBoxLayout(self.v_mind)
        mv.setContentsMargins(0, 0, 0, 0)
        self.mind = MindMapView()
        self.mind.nodeClicked.connect(self._mind_clicked)
        mv.addWidget(self.mind, 3)
        mrow = QHBoxLayout()
        self.mind_hint = QLabel("ਕਿਸੇ ਵਿਸ਼ੇ ਉੱਤੇ ਦਬਾਓ: ਸਰੋਤਾਂ ਵਿੱਚੋਂ ਸਬੂਤ। ਸ਼ਾਖ਼ ਉੱਤੇ ਦੋ ਵਾਰ: ਬੰਦ/ਖੋਲ੍ਹੋ · click a topic for evidence, "
                                "double-click a branch to fold")
        self.mind_hint.setWordWrap(True)
        self.mind_hint.setStyleSheet("color:#9aa1c2;font-size:11px;")
        mrow.addWidget(self.mind_hint, 1)
        self.mind_ask = btn("💬 ਪੁੱਛੋ · Ask", tip="Ask about this topic in the chat", slot=self._mind_ask)
        mrow.addWidget(self.mind_ask)
        mrow.addWidget(ibtn("➕", "Zoom in · ਵੱਡਾ ਕਰੋ", lambda: self.mind.zoom_step(1.22)))
        mrow.addWidget(ibtn("➖", "Zoom out · ਛੋਟਾ ਕਰੋ", lambda: self.mind.zoom_step(1 / 1.22)))
        mrow.addWidget(ibtn("⊞", "Fold / Unfold all branches · ਸਭ ਸ਼ਾਖ਼ਾਂ ਬੰਦ/ਖੋਲ੍ਹੋ", lambda: self.mind.toggle_fold_all()))
        mrow.addWidget(ibtn("⟲", "fit to the window", lambda: self.mind.reset_view()))
        mrow.addWidget(ibtn("⛶", "open big (a window you can maximise)", self._mind_big))
        mv.addLayout(mrow)
        self.mind_ev = QTextBrowser()
        self.mind_ev.setMaximumHeight(150)
        mv.addWidget(self.mind_ev, 1)
        self.v_cards = FlashcardView(self)
        self.v_quiz = QuizView(self)
        self.v_table = QTableWidget()
        self.v_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.v_table.setWordWrap(True)
        self.v_image = QLabel()
        self.v_image.setAlignment(Qt.AlignCenter)
        self.v_image_scroll = QScrollArea()
        self.v_image_scroll.setWidgetResizable(True)
        self.v_image_scroll.setWidget(self.v_image)
        self.v_slides = SlidesView(self)
        self.v_slides.renderVideo.connect(self._render_video_from_deck)
        self.v_media = QWidget()
        mdl = QVBoxLayout(self.v_media)
        self.media_text = QTextBrowser()
        mdl.addWidget(self.media_text, 1)
        mr = QHBoxLayout()
        mr.addWidget(btn("▶ / ⏸ ਚਲਾਓ · Play", "#F4A848", slot=self._media_play))
        mr.addWidget(btn("↗ ਖੋਲ੍ਹੋ · Open", slot=lambda: self._media_path and open_path(self._media_path)))
        mr.addWidget(btn("📂 Finder", slot=lambda: self._media_path and reveal(self._media_path)))
        mdl.addLayout(mr)
        self._media_path = None
        try:                                      # drag the mp3/mp4 straight to Finder, WhatsApp, a browser…
            from drop_router import drag_out
            drag_out(self.media_text.viewport(), lambda *a: self._media_path)
        except Exception:
            pass
        for v in (self.v_text, self.v_mind, self.v_cards, self.v_quiz, self.v_table, self.v_image_scroll, self.v_slides,
                  self.v_media):
            self.stack.addWidget(v)
        lay.addWidget(self.stack, 1)
        ex = QHBoxLayout()
        self.ex_fmt = _compact(QComboBox(), 12)
        self.ex_fmt.setToolTip("ਕਿਸ ਰੂਪ ਵਿੱਚ ਸੰਭਾਲਾਂ · save as")
        ex.addWidget(self.ex_fmt, 2)
        ex.addWidget(btn("⬇ ਸੰਭਾਲੋ · Save…", "#F4A848", slot=self._export))
        self.ex_style = _compact(QComboBox(), 10)
        _, _, ne = _nb_mods()
        for k, v in ne.STYLES.items():
            self.ex_style.addItem(v["label"], k)
        self.ex_style.setToolTip("Style for slides, infographic and mind map pictures")
        self.ex_style.currentIndexChanged.connect(self._restyle)
        ex.addWidget(self.ex_style, 1)
        lay.addLayout(ex)
        return w

    def _made_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lab = QLabel("ਇਸ ਨੋਟਬੁੱਕ ਨੇ ਜੋ ਬਣਾਇਆ — ਦਬਾਓ ਤਾਂ ਖੁੱਲ੍ਹਦਾ ਹੈ · everything this notebook made (click to open)")
        lab.setWordWrap(True)
        lay.addWidget(lab)
        self.made = QListWidget()
        self.made.itemClicked.connect(self._open_made)
        lay.addWidget(self.made, 1)
        return w

    # ── helpers ─────────────────────────────────────────────────────────────
    def _on_model_picked(self, _idx=0):
        if getattr(self, "model_pick", None) is None:
            return
        cid = self.model_pick.choice()
        if not cid:
            return
        try:
            import model_hub as hub
            c = hub.connection(cid)
            if self.brain.currentIndex() == 2 or (c and not c.get("local") and self.brain.currentIndex() == 1):
                self.brain.setCurrentIndex(0)
            # Auto-scale context budget to 'large' (60k chars) for cloud/subscription models!
            if c and not c.get("local") and hasattr(self, "o_context"):
                idx_lg = self.o_context.findData("large")
                if idx_lg >= 0:
                    self.o_context.setCurrentIndex(idx_lg)
        except Exception:
            pass

    def _result_link(self, url: QUrl):
        s = url.toString()
        if s.startswith(("cite:", "note:")):
            self._chat_link(url)
        elif s.startswith(("http://", "https://")):
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(url)

    @staticmethod
    def _linkify_cites(md: str) -> str:
        """Turn inline [S1 p.3] / [S1 19:10] references in Studio Markdown into clickable citation links."""
        import re
        return re.sub(r"\[(S\d+ (?:p\.\d+|\d{2,3}:\d\d))\](?!\()", lambda m: f"[[{m.group(1)}]](cite:{m.group(1)})", md or "")

    def _brain(self) -> str:
        return ("auto", "qwythos", "offline")[self.brain.currentIndex()]

    def _lang(self) -> str:
        return self.lang.currentData() or "pa"

    def _need_nb(self) -> bool:
        if self.nb is None:
            self.status.setText("ਪਹਿਲਾਂ ਨੋਟਬੁੱਕ ਚੁਣੋ ਜਾਂ ਬਣਾਓ · choose or create a notebook first")
            return False
        if not self.nb.enabled_sources():
            self.status.setText("ਕੋਈ ਸਰੋਤ ਚਾਲੂ ਨਹੀਂ — ਸਰੋਤ ਜੋੜੋ ਜਾਂ ✓ ਲਾਓ · add a source or tick one")
            return False
        return True

    # ── notebooks / sources ─────────────────────────────────────────────────
    def _refresh_notebooks(self, select_first: bool = False):
        try:
            vn, _, _ = _nb_mods()
            cur = self.nb.name if self.nb is not None else None
            self.nb_list.blockSignals(True)
            self.nb_list.clear()
            for n in vn.Notebook.list_all():
                self.nb_list.addItem(n["name"])
            if cur:
                matches = self.nb_list.findItems(cur, Qt.MatchExactly)
                if matches:
                    self.nb_list.setCurrentItem(matches[0])
            self.nb_list.blockSignals(False)
            if select_first and self.nb is None and self.nb_list.count() > 0:
                self.nb_list.setCurrentRow(0)
        except Exception as e:
            self.status.setText(f"notebook module: {e}")

    def _open_notebook(self, name: str):
        if not name:
            return
        try:
            vn, nplus, _ = _nb_mods()
            self.nb = vn.Notebook(name)
            self._refresh_sources()
            self._refresh_notes()
            self._load_chat()
            self._refresh_made()
            self._suggest()
            self.status.setText(f"ਨੋਟਬੁੱਕ '{name}' ਖੁੱਲ੍ਹੀ — {len(self.nb.meta['sources'])} ਸਰੋਤ")
        except Exception as e:
            self.status.setText(f"ਖੋਲ੍ਹ ਨਹੀਂ ਸਕਿਆ: {e}")

    def _refresh_sources(self):
        self.src_list.blockSignals(True)
        self.src_list.clear()
        for s in self.nb.meta["sources"]:
            it = QListWidgetItem(f"{s['id']} · {s['title'][:42]}")
            it.setToolTip(f"{s['kind']} · {s.get('pages', 1)} p · {s.get('chars', 0)} chars\n{s.get('origin', '')}")
            it.setData(Qt.UserRole, s["id"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if s.get("enabled", True) else Qt.Unchecked)
            self.src_list.addItem(it)
        self.src_list.blockSignals(False)

    def _source_toggled(self, it):
        if self.nb is not None:
            self.nb.set_source_enabled(it.data(Qt.UserRole), it.checkState() == Qt.Checked)
            on = len(self.nb.enabled_sources())
            self.status.setText(f"{on} / {len(self.nb.meta['sources'])} ਸਰੋਤ ਵਰਤੇ ਜਾਣਗੇ · sources in use")

    def _selected_source(self):
        it = self.src_list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _show_source(self):
        sid = self._selected_source()
        if self.nb is None or not sid:
            return
        s = next(x for x in self.nb.meta["sources"] if x["id"] == sid)
        import notebook_deep as nd
        g = nd.cached_guide(self.nb, sid)
        if g is None:                                          # ਤੁਰੰਤ, ਬਿਨਾਂ AI: ਸਰੋਤ ਦੇ ਆਪਣੇ ਮੁੱਖ ਵਾਕ ਅਤੇ ਵਿਸ਼ੇ
            try:
                g = nd.source_guide(self.nb, sid, brain="offline", lang=self._lang())
            except Exception:
                g = None
        self._guide = g
        text = self.nb.source_text(sid)[:60000]
        md = nd.guide_markdown(g, text) if g else "```\n" + text + "\n```"
        self._show_text(f"{sid} · {s['title']}", md, "source", {})

    def _source_guide(self):
        """📘 The model reads the whole source (part by part, checked) and writes its guide."""
        sid = self._selected_source()
        if self.nb is None or not sid:
            self.status.setText("ਪਹਿਲਾਂ ਇੱਕ ਸਰੋਤ ਚੁਣੋ · choose a source first")
            return
        import notebook_deep as nd
        nb, brain, lang = self.nb, self._brain(), self._lang()

        def done(g):
            self._guide = g
            s = next((x for x in nb.meta["sources"] if x["id"] == sid), {"title": sid})
            self._show_text(f"{sid} · {s['title']}", nd.guide_markdown(g, nb.source_text(sid)[:60000]), "source", {})
            if g.get("questions"):
                self.suggest.setText("💡 " + " · ".join(f'<a href="{html.escape(q)}" style="color:#00aaff">{html.escape(q)}</a>'
                                                       for q in g["questions"][:3]))
            self.status.setText(f"📘 {sid}: {g.get('sections')} ਹਿੱਸੇ ਪੜ੍ਹੇ, {g.get('facts')} ਤੱਥ ({g.get('mode')})")
        self.run_job(nd.source_guide, nb, sid, brain, lang, on_done=done,
                     busy=f"📘 {sid} ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ… · reading the whole source")

    def _paste_text(self):
        """📋 Pasted text becomes a source (NotebookLM: 'Copied text')."""
        from PySide6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getMultiLineText(self, "📋 ਲਿਖਤ ਚਿਪਕਾਓ · Paste text",
                                                 "ਪਹਿਲੀ ਸਤਰ ਸਿਰਲੇਖ ਬਣੇਗੀ · the first line becomes the title")
        if ok:
            self.add_pasted(text)

    def add_pasted(self, text: str) -> bool:
        text = (text or "").strip()
        if len(text) < 20:
            self.status.setText("⚠️ ਲਿਖਤ ਬਹੁਤ ਛੋਟੀ ਹੈ · the text is too short")
            return False
        title = " ".join(text.split("\n", 1)[0].split())[:50] or "ਲਿਖਤ"
        if not self._ensure_nb(title):
            return False
        d = self.nb.dir / "sources" / "_pasted"
        d.mkdir(parents=True, exist_ok=True)
        import re
        safe = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", title).strip()[:40] or "text"      # ਗੁਰਮੁਖੀ ਦੀਆਂ ਲਗਾਂ-ਮਾਤਰਾਂ ਰਹਿਣ
        p = d / f"{time.strftime('%Y%m%d-%H%M%S')}_{safe}.txt"
        p.write_text(text, encoding="utf-8")
        self._add_many([str(p)], titles={str(p): title})
        return True

    def _remove_source(self):
        sid = self._selected_source()
        if self.nb is None or not sid:
            return
        if QMessageBox.question(self, "ਸਰੋਤ ਹਟਾਓ", f"{sid} ਨੂੰ ਇਸ ਨੋਟਬੁੱਕ ਵਿੱਚੋਂ ਹਟਾਵਾਂ? ਇਸ ਦੀਆਂ ਫਾਈਲਾਂ sources/_removed ਵਿੱਚ "
                                "ਰਹਿਣਗੀਆਂ।\nRemove from this notebook? Its files are kept in sources/_removed.") != QMessageBox.Yes:
            return
        self.nb.remove_source(sid)
        self._refresh_sources()

    def _new_notebook(self):
        name, ok = QInputDialog.getText(self, "ਨਵੀਂ ਨੋਟਬੁੱਕ · New notebook", "ਨਾਮ · Name:")
        if ok and name.strip():
            vn, _, _ = _nb_mods()
            vn.Notebook(name.strip(), create=True)
            self._refresh_notebooks()
            items = self.nb_list.findItems(name.strip(), Qt.MatchExactly)
            if items:
                self.nb_list.setCurrentItem(items[0])

    def _add_file(self):
        from PySide6.QtWidgets import QFileDialog
        start = os.path.expanduser("~/Amrit_Virasat/books") if os.path.isdir(os.path.expanduser("~/Amrit_Virasat/books")) \
            else os.path.expanduser("~")
        ps, _ = QFileDialog.getOpenFileNames(self, "ਸਰੋਤ ਚੁਣੋ · Choose sources", start,
                                             "Sources (" + " ".join(f"*.{x}" for x in sorted(self.SOURCE_EXTS)) + ");;All (*)")
        if ps and (self.nb is not None or self._ensure_nb(ps[0])):
            self._add_many(ps)

    def _discover(self):
        if self.nb is None and not self._ensure_nb("ਨਵੀਂ ਨੋਟਬੁੱਕ"):
            return
        d = DiscoverDialog(self, self.o_focus.text().strip() or (self.nb.name if self.nb else ""))
        if d.exec() == QDialog.Accepted and d.chosen():
            self._add_many(d.chosen())

    # ── ਖਿੱਚੋ-ਛੱਡੋ / ⌘V (drop_router) ──
    def _ensure_nb(self, hint: str) -> bool:
        """ਨੋਟਬੁੱਕ ਨਾ ਚੁਣੀ ਹੋਵੇ ਤਾਂ ਫਾਈਲ/link ਦੇ ਨਾਂ ਤੇ ਨਵੀਂ ਬਣਾਓ."""
        if self.nb is not None:
            return True
        vn, _, _ = _nb_mods()
        base = os.path.splitext(os.path.basename(hint.rstrip("/")))[0] or "ਨਵੀਂ ਨੋਟਬੁੱਕ"
        name = " ".join(base.replace("_", " ").split())[:40] or "ਨਵੀਂ ਨੋਟਬੁੱਕ"
        vn.Notebook(name, create=True)
        self._refresh_notebooks()
        items = self.nb_list.findItems(name, Qt.MatchExactly)
        if items:
            self.nb_list.setCurrentItem(items[0])
        if self.nb is None or self.nb.name != name:
            self._open_notebook(name)
        return self.nb is not None

    def _add_many(self, srcs, titles=None):
        nb = self.nb
        titles = titles or {}

        def work(progress=None):
            last, errors = None, []
            for i, s in enumerate(srcs):
                if progress:
                    progress(int(100 * i / max(1, len(srcs))), f"ਜੋੜ ਰਿਹਾ ਹਾਂ · adding {os.path.basename(str(s))[:40]}")
                try:
                    last = nb.add_source(s, title=titles.get(s))
                except Exception as e:
                    errors.append(f"{os.path.basename(str(s))[:40]}: {e}")
            return {"last": last, "errors": errors, "n": len(srcs)}
        self.run_job(work, on_done=self._on_added, busy=f"ਸਰੋਤ ਜੋੜ ਰਿਹਾ ਹਾਂ (OCR/transcribe ਹੋ ਸਕਦਾ ਹੈ)… {len(srcs)}")

    def drop_actions(self, paths, url, text):
        from drop_router import Action, ext
        ok = [p for p in paths if ext(p) in self.SOURCE_EXTS]
        srcs = ok or ([url] if url else [])
        if not srcs:
            return []
        lab = (f"📓 ਨੋਟਬੁੱਕ ਵਿੱਚ ਸਰੋਤ ਜੋੜੋ ({len(srcs)})" if ok else "📓 link ਨੂੰ ਨੋਟਬੁੱਕ ਸਰੋਤ ਬਣਾਓ") + \
            ("" if self.nb is not None else " — ਨਵੀਂ ਨੋਟਬੁੱਕ ਬਣੇਗੀ")

        def run():
            if not self._ensure_nb(srcs[0]):
                return "⚠️ ਨੋਟਬੁੱਕ ਨਹੀਂ ਬਣ ਸਕੀ"
            self._add_many(srcs)
            return f"📓 '{self.nb.name}' ਵਿੱਚ ਜੋੜ ਰਿਹਾ ਹਾਂ: " + ", ".join(os.path.basename(s)[:40] for s in srcs[:3])
        return [Action(lab, run, self.src_list, "", self.isVisible())]

    def _add_url(self):
        u = self.url_edit.text().strip()
        if u and (self.nb is not None or self._ensure_nb(u)):
            self.url_edit.clear()
            self._add_many([u])

    def _add_source(self, src: str):
        self._add_many([src])

    def _on_added(self, r):
        if self.nb is None:
            return
        self._open_notebook(self.nb.name)
        errs = r.get("errors") or []
        last = r.get("last") or {}
        msg = (f"ਜੋੜਿਆ · added {r['n'] - len(errs)}/{r['n']}" +
               (f" · {last.get('id')} {last.get('chars')} chars, ਗੁਰਮੁਖੀ {last.get('gurmukhi_ratio')}" if last else ""))
        self.status.setText(msg + (f" · ⚠️ {errs[0]}" if errs else ""))
        if errs:
            QMessageBox.warning(self, "ਕੁਝ ਸਰੋਤ ਨਹੀਂ ਜੁੜੇ · Some sources failed", "\n".join(errs)[:1500])

    # ── notes ───────────────────────────────────────────────────────────────
    def _refresh_notes(self):
        _, nplus, _ = _nb_mods()
        self.notes.clear()
        for n in nplus.list_notes(self.nb):
            it = QListWidgetItem(f"{n['id']} · {n['title']}")
            it.setData(Qt.UserRole, n["id"])
            it.setToolTip(n["text"][:500])
            self.notes.addItem(it)

    def _new_note(self):
        if self.nb is None:
            return
        text, ok = QInputDialog.getMultiLineText(self, "ਨਵਾਂ ਨੋਟ · New note", "ਨੋਟ · Note:")
        if ok and text.strip():
            _, nplus, _ = _nb_mods()
            nplus.add_note(self.nb, text.strip())
            self._refresh_notes()

    def _show_note(self, it):
        _, nplus, _ = _nb_mods()
        n = next((x for x in nplus.list_notes(self.nb) if x["id"] == it.data(Qt.UserRole)), None)
        if n:
            self._show_text(f"📌 {n['title']}", n["text"], "note", {})

    def _del_note(self):
        it = self.notes.currentItem()
        if self.nb is None or not it:
            return
        _, nplus, _ = _nb_mods()
        nplus.remove_note(self.nb, it.data(Qt.UserRole))
        self._refresh_notes()

    def _notes_to_source(self):
        if self.nb is None:
            return
        _, nplus, _ = _nb_mods()
        try:
            e = nplus.notes_to_source(self.nb)
            self._refresh_sources()
            self.status.setText(f"📌 ਨੋਟ ਹੁਣ ਸਰੋਤ {e['id']} ਹਨ · notes are now source {e['id']}")
        except Exception as ex:
            self.status.setText(f"⚠️ {ex}")

    # ── chat ────────────────────────────────────────────────────────────────
    def _chat_html(self, i, q, a, refs, mode, grounding=None):
        ans = html.escape(a or "").replace("\n", "<br>")
        links = ", ".join(f"<a href='cite:{html.escape(r)}'>{html.escape(r)}</a>" for r in refs) or "—"
        g = f", grounding {grounding}" if grounding is not None and str(mode).startswith("llm") else ""
        return (f"<p><b>ਤੁਸੀਂ:</b> {html.escape(q)}</p><p style='margin-left:8px'><b>ਜਵਾਬ</b> "
                f"<span style='color:#888'>({html.escape(str(mode))}{g})</span><br>{ans}<br>"
                f"<span style='color:#888'>ਹਵਾਲੇ: {links} · <a href='note:{i}'>📌 ਨੋਟ ਵਿੱਚ ਸੰਭਾਲੋ</a></span></p><hr>")

    def _load_chat(self):
        _, nplus, _ = _nb_mods()
        self.chat.clear()
        self._answers = []
        for h in nplus.load_chat(self.nb, 60):
            self._answers.append(h)
            self.chat.append(self._chat_html(len(self._answers) - 1, h["q"], h["a"], h.get("refs", []), h.get("mode"),
                                             h.get("grounding")))

    def _ask(self, q=None):
        q = (q if isinstance(q, str) else self.q_edit.text()).strip()
        if not q or not self._need_nb():
            return
        self.q_edit.clear()
        _, nplus, _ = _nb_mods()
        nb, brain, lang = self.nb, self._brain(), self._lang()
        persona, custom = self.persona.currentData(), self.custom_persona.text()
        self.run_job(nplus.chat, nb, q, persona, custom, brain, lang, True, self.c_len.currentData(),
                     self.o_context.currentData(), on_done=lambda r: self._on_answer(q, r),
                     busy="ਜਵਾਬ ਲੱਭ ਰਿਹਾ ਹਾਂ… · finding the answer")

    def _on_answer(self, q, r):
        refs = [c["ref"] for c in r.get("citations", [])]
        self._answers.append({"q": q, "a": r.get("answer", ""), "refs": refs, "mode": r.get("mode")})
        self.chat.append(self._chat_html(len(self._answers) - 1, q, r.get("answer", ""), refs, r.get("mode"), r.get("grounding")))
        cc = r.get("citation_check") or {}
        ex = (r.get("search") or {}).get("expanded") or []
        self.status.setText(f"ਜਵਾਬ ({r.get('mode')}) · {len(refs)} ਹਵਾਲੇ"
                            + (f" · ਹਵਾਲੇ ਪਰਖੇ: {cc.get('ok', 0)} ਠੀਕ, {cc.get('fixed', 0)} ਸੁਧਾਰੇ, {cc.get('dropped', 0)} ਹਟਾਏ"
                               if cc else "")
                            + (f" · 🔎 ਸਰੋਤ ਦੀ ਭਾਸ਼ਾ ਵਿੱਚ ਵੀ ਲੱਭਿਆ: {ex[0][:40]}" if ex else ""))

    def _chat_link(self, url: QUrl):
        s = url.toString()
        if s.startswith("cite:") and self.nb is not None:
            ref = s[5:]
            sid = ref.split()[0]
            hits = [c for c in self.nb.chunks() if self.nb._ref(c) == ref]
            text = "\n\n".join(c["text"] for c in hits[:3]) or "(ਨਹੀਂ ਮਿਲਿਆ)"
            title = next((x["title"] for x in self.nb.meta["sources"] if x["id"] == sid), sid)
            link = self.nb.ref_link(ref) if hasattr(self.nb, "ref_link") else None
            if not link:
                QMessageBox.information(self, f"{ref} · {title}", text[:3000])
                return
            box = QMessageBox(QMessageBox.Information, f"{ref} · {title}", text[:3000], QMessageBox.Close, self)
            go = box.addButton("▶ ਵੀਡੀਓ ਵਿੱਚ ਇਸ ਥਾਂ ਖੋਲ੍ਹੋ · open the video here", QMessageBox.ActionRole)
            box.exec()
            if box.clickedButton() is go:
                from PySide6.QtGui import QDesktopServices
                QDesktopServices.openUrl(QUrl(link))
        elif s.startswith("note:") and self.nb is not None:
            i = int(s[5:])
            if 0 <= i < len(self._answers):
                _, nplus, _ = _nb_mods()
                a = self._answers[i]
                nplus.add_note(self.nb, f"{a['a']}\n({', '.join(a.get('refs', []))})", title=a["q"][:60], origin="chat")
                self._refresh_notes()
                self.status.setText("📌 ਨੋਟ ਵਿੱਚ ਸੰਭਾਲਿਆ · saved to notes")

    def _clear_chat(self):
        if self.nb is None:
            return
        _, nplus, _ = _nb_mods()
        kept = nplus.clear_chat(self.nb)
        self._load_chat()
        if kept:
            self.status.setText(f"🧹 ਗੱਲਬਾਤ ਸਾਫ਼ — ਕਾਪੀ ਰੱਖੀ: {kept.name}")

    def _suggest(self):
        """Suggested questions (links) from the sources' main topics — made without AI, instantly."""
        self.suggestions = []
        self.suggest.setText("")
        if self.nb is None or not self.nb.enabled_sources():
            return
        try:
            _, nplus, _ = _nb_mods()
            mm = nplus.offline_mind_map(self.nb)
            self.suggestions = [f"{b['name']} ਬਾਰੇ ਸਰੋਤ ਕੀ ਦੱਸਦੇ ਹਨ?" for b in mm["branches"][:4]]
            self.suggest.setText("💡 " + " · ".join(f"<a href=\"{html.escape(q)}\">{html.escape(q)}</a>" for q in self.suggestions))
        except Exception:
            pass

    # ── studio ──────────────────────────────────────────────────────────────
    def _opts(self, kind):
        o = {"lang": self._lang(), "count": self.o_count.currentData(), "difficulty": self.o_diff.currentData(),
             "variant": self.o_variant.currentData(), "audience": self.o_audience.text().strip(),
             "depth": self.o_depth.currentData(), "context": self.o_context.currentData()}
        if kind == "report":
            o["prompt"] = self.o_prompt.text().strip()
        return o

    def _studio(self, kind: str):
        if not self._need_nb():
            return
        if kind == "report" and not self.o_prompt.text().strip() and self._brain() != "offline":
            self.o_prompt.setFocus()
            self.status.setText("🧾 ਪਹਿਲਾਂ ਲਿਖੋ ਕਿ ਰਿਪੋਰਟ ਕਿਸ ਬਾਰੇ ਹੋਵੇ (Options) · write what the report should be")
            return
        nb, brain, focus, opts = self.nb, self._brain(), self.o_focus.text().strip(), self._opts(kind)
        self.run_job(nb.studio, kind, brain, focus, on_done=self._on_studio,
                     busy=f"{kind} ਬਣਾ ਰਿਹਾ ਹਾਂ… · making {kind}", **opts)

    def _on_studio(self, r):
        self.show_output(r["kind"], r["data"], r["file"], r.get("label", r["kind"]), r.get("mode"))
        self._refresh_made()
        g = r["data"].get("_grounding")
        cov = (r["data"].get("_coverage") or {}).get("label_pa", "")
        self.status.setText(f"✅ {r.get('label')} ({r.get('mode')}{', grounding ' + str(g) if g is not None else ''})"
                            + (f" · {cov}" if cov else ""))

    def show_output(self, kind, data, md_file, label="", mode=""):
        """Open an output in the right viewer and fill the save-as formats."""
        _, _, ne = _nb_mods()
        self.current = (kind, data, md_file)
        st = self.o_style.currentData() or "classic"
        off = " · ਬਿਨਾਂ AI · no AI" if str(mode).startswith("offline") or data.get("_mode") == "offline" else ""
        self.r_title.setText(f"{label or kind}{off}")
        cov = data.get("_coverage") or {}
        self.r_cover.setText(f"{cov.get('label_pa', '')}\n{cov.get('label_en', '')}" if cov.get("label_pa") else "")
        self.r_cover.setVisible(bool(cov.get("label_pa")))
        if kind == "mind_map":
            self.mind.set_data(data, st if st in ("classic", "dark", "whiteboard", "minimal", "chalkboard", "kawaii") else "classic")
            self.mind_ev.setPlainText("")
            self.stack.setCurrentWidget(self.v_mind)
        elif kind == "flashcards":
            self.v_cards.set_cards(data.get("cards", []))
            self.stack.setCurrentWidget(self.v_cards)
        elif kind == "quiz":
            self.v_quiz.set_questions(data.get("questions", []), label)
            self.stack.setCurrentWidget(self.v_quiz)
        elif kind == "data_table":
            cols, rows = data.get("columns", []), data.get("rows", [])
            self.v_table.clear()
            self.v_table.setColumnCount(len(cols))
            self.v_table.setRowCount(len(rows))
            self.v_table.setHorizontalHeaderLabels(cols)
            for i, r in enumerate(rows):
                for j, c in enumerate(r):
                    self.v_table.setItem(i, j, QTableWidgetItem(str(c)))
            self.v_table.resizeColumnsToContents()
            self.v_table.resizeRowsToContents()
            self.stack.setCurrentWidget(self.v_table)
        elif kind == "infographic":
            self._show_infographic(data, st)
        elif kind == "slide_deck":
            self.v_slides.set_deck(data, "slide_deck", st)
            self.stack.setCurrentWidget(self.v_slides)
        else:
            try:
                md = Path(md_file).read_text(encoding="utf-8") if md_file and Path(md_file).exists() else ""
            except Exception:
                md = ""
            raw_md = md or json.dumps(data, ensure_ascii=False, indent=1)
            self._shown_md = raw_md
            self.v_text.setMarkdown(self._linkify_cites(raw_md))
            self.stack.setCurrentWidget(self.v_text)
        self.ex_fmt.clear()
        for f, lab in ne.formats_for(kind if kind in ne.FORMATS else "text"):
            self.ex_fmt.addItem(lab, f)
        self.rtabs.setCurrentIndex(1)

    def _show_text(self, title, md, kind, data):
        _, _, ne = _nb_mods()
        self.current = (kind, data, None)
        self._shown_md = md or ""
        self.r_title.setText(title)
        self.r_cover.hide()
        self.v_text.setMarkdown(self._linkify_cites(md or ""))
        self.stack.setCurrentWidget(self.v_text)
        self.ex_fmt.clear()
        for f, lab in ne.formats_for("text"):
            self.ex_fmt.addItem(lab, f)
        self.rtabs.setCurrentIndex(1)

    def _show_infographic(self, data, st):
        _, _, ne = _nb_mods()
        img = ne.infographic_image(data, st)
        self.v_image.setPixmap(QPixmap.fromImage(img).scaledToWidth(min(720, max(360, self.width() // 3)),
                                                                    Qt.SmoothTransformation))
        self.stack.setCurrentWidget(self.v_image_scroll)

    def _restyle(self):
        if not self.current:
            return
        kind, data, _ = self.current
        st = self.ex_style.currentData()
        i = self.o_style.findData(st)
        if i >= 0:
            self.o_style.setCurrentIndex(i)
        if kind == "infographic":
            self._show_infographic(data, st)
        elif kind == "mind_map":
            self.mind.style_name = st if st in ("classic", "dark", "whiteboard", "minimal", "chalkboard", "kawaii") else "classic"
            self.mind.update()
        elif kind in ("slide_deck", "video"):
            j = self.v_slides.style_box.findData(st)
            if j >= 0:
                self.v_slides.style_box.setCurrentIndex(j)

    def _mind_clicked(self, text, level):
        if self.nb is None:
            return
        center = (self.mind.data or {}).get("center", "")
        hits = self.nb.retrieve(text if level == 0 else f"{text} {center}", 4)
        hits = [h for h in hits if text.lower() in h["text"].lower()] or hits
        self._mind_topic = text
        if not hits:
            self.mind_ev.setPlainText(f"'{text}' — ਸਰੋਤਾਂ ਵਿੱਚ ਸਿੱਧਾ ਨਹੀਂ ਮਿਲਿਆ · not found directly in the sources")
            return
        self.mind_ev.setHtml(f"<b>{html.escape(text)}</b> — ਸਰੋਤਾਂ ਵਿੱਚੋਂ · from the sources:<br>" + "".join(
            f"<p>{html.escape(h['text'][:400]).replace(html.escape(text), '<b>' + html.escape(text) + '</b>')} "
            f"<span style='color:#888'>[{html.escape(self.nb._ref(h))}]</span></p>" for h in hits[:3]))

    def _mind_big(self):
        """The mind map in its own large window (same clicks: evidence goes to this tab)."""
        if not self.mind.data:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"🧠 {self.mind.data.get('center', '')}")
        dlg.resize(1400, 900)
        lay = QVBoxLayout(dlg)
        big = MindMapView()
        big.set_data(self.mind.data, self.mind.style_name)
        big.nodeClicked.connect(self._mind_clicked)
        lay.addWidget(big)
        dlg.setWindowFlags(dlg.windowFlags() | Qt.WindowMaximizeButtonHint)
        self._big_map = dlg
        dlg.show()

    def _mind_ask(self):
        t = getattr(self, "_mind_topic", "")
        if t:
            self._ask(f"{t} ਬਾਰੇ ਸਰੋਤ ਕੀ ਦੱਸਦੇ ਹਨ?")

    # ── export ──────────────────────────────────────────────────────────────
    def _export(self):
        if not self.current or self.nb is None or not self.ex_fmt.count():
            return
        kind, data, md_file = self.current
        fmt = self.ex_fmt.currentData()
        if kind == "media":
            src_map = {"media_file": self._media_path, "slides_pdf": (self._media_meta or {}).get("slides_pdf")}
            if fmt in src_map:
                src = src_map[fmt]
                if not src or not os.path.exists(src):
                    self.status.setText("⚠️ ਫਾਈਲ ਨਹੀਂ ਮਿਲੀ · file not found")
                    return
                ext = Path(src).suffix or ".mp3"
                dest = pick_save(self, "ਕਿੱਥੇ ਸੰਭਾਲਾਂ? · Save where?", Path(src).name, f"(*{ext})")
                if dest:
                    import shutil
                    shutil.copy2(src, dest)
                    self.status.setText(f"⬇ ਸੰਭਾਲਿਆ · saved: {dest}")
                    reveal(dest)
                return
            kind = "text"
        if kind in ("slide_deck", "video"):
            self.v_slides.store()
            data = self.v_slides.deck
            kind = "slide_deck"
        _, _, ne = _nb_mods()
        ext = {"anki": ".txt", "pptx_pictures": ".pptx", "png": ".png"}.get(fmt, "." + fmt)
        multi = kind == "slide_deck" and fmt == "png"
        suggested = f"{self.nb.name}_{kind}{ext}"
        if multi:
            dest = None
        else:
            dest = pick_save(self, "ਕਿੱਥੇ ਸੰਭਾਲਾਂ? · Save where?", suggested, f"(*{ext})")
            if not dest:
                return
        md = Path(md_file).read_text(encoding="utf-8") if md_file and Path(md_file).exists() else (self._shown_md or "")
        out_base = self.nb.dir / "outputs" / "exports" / f"{kind}_{time.strftime('%Y%m%d-%H%M%S')}"
        st, title = self.ex_style.currentData(), self.nb.name

        def work():
            files = ne.export(kind, data, md, fmt, out_base, title=title, style_name=st)
            if dest and files:
                import shutil
                shutil.copy2(files[0], dest)
                return [dest]
            return [str(f) for f in files]

        def done(files):
            if not files:
                return
            self.status.setText(f"⬇ ਸੰਭਾਲਿਆ · saved: {files[0]}" + (f" (+{len(files) - 1})" if len(files) > 1 else ""))
            reveal(files[0])
        self.run_job(work, on_done=done, busy=f"⬇ {fmt} ਬਣਾ ਰਿਹਾ ਹਾਂ…")

    # ── audio / video ───────────────────────────────────────────────────────
    def _voice_engine(self) -> str:
        return self.a_voice.currentData() if hasattr(self, "a_voice") else "auto"

    def _audio(self):
        if not self._need_nb():
            return
        from virasat_audio_overview import produce
        nb, fmt, focus, brain = self.nb, self.a_fmt.currentData(), self.o_focus.text().strip(), self._brain()
        length, lang, aud, play = self.a_len.currentData(), self._lang(), self.o_audience.text().strip(), self.autoplay.isChecked()
        eng = self._voice_engine()
        self.run_job(lambda progress=None: produce(nb, fmt=fmt, focus=focus, brain=brain, engine=eng, autoplay=play,
                                                   progress=progress, length=length, lang=lang, audience=aud),
                     on_done=self._on_audio, busy="🎙 2-ਹੋਸਟ ਪੌਡਕਾਸਟ ਬਣ ਰਿਹਾ ਹੈ (1-2 ਮਿੰਟ)…")

    def _on_audio(self, s, refresh_made: bool = True):
        v = s.get("voices") or {}
        vinfo = f" · {v.get('hostA', '')} + {v.get('hostB', '')}" if v.get("hostA") else ""
        lines = [f"## 🎙 {html.escape(str(s.get('title')))}", "",
                 f"*{s.get('seconds')} s · {s.get('brain')} · {s.get('lang', 'pa')}{vinfo}*" +
                 (" · **ਬਿਨਾਂ AI: ਹੋਸਟ ਸਰੋਤਾਂ ਦੇ ਮੁੱਖ ਵਾਕ ਪੜ੍ਹਦੇ ਹਨ**" if s.get("brain") == "no AI" else ""), ""]
        lines += [f"**{t['speaker']}** *({t['tone']})*: {t['text']}" for t in s.get("turns", [])]
        self._show_media("🎙 ਗੱਲਬਾਤ · Audio overview", "\n\n".join(lines), s.get("mp3"), meta=s)
        if refresh_made:
            self._refresh_made()

    def _ask_hosts(self):
        q = self.host_q.text().strip()
        if not q or not self._need_nb():
            return
        self.host_q.clear()
        from virasat_audio_overview import ask_hosts
        nb, brain, play, lang, eng = self.nb, self._brain(), self.autoplay.isChecked(), self._lang(), self._voice_engine()
        self.run_job(lambda: ask_hosts(nb, q, brain=brain, engine=eng, autoplay=play, lang=lang), on_done=self._on_audio,
                     busy="ਹੋਸਟ ਜਵਾਬ ਦੇ ਰਹੇ ਹਨ…")

    def _mic_join_hosts(self):
        """Live Mic 'Join the Conversation': record 5.5s spoken question → STT → 2 hosts answer!"""
        if not self._need_nb():
            return
        from virasat_audio_overview import ask_hosts, record_mic_question
        nb, brain, play, lang, eng = self.nb, self._brain(), self.autoplay.isChecked(), self._lang(), self._voice_engine()

        def work():
            q = record_mic_question(seconds=5.5, lang=lang)
            if not q:
                raise RuntimeError("ਆਵਾਜ਼ ਸਮਝ ਨਹੀਂ ਆਈ — ਦੁਬਾਰਾ ਸਾਫ਼ ਬੋਲੋ · Could not hear a question, try again")
            return ask_hosts(nb, q, brain=brain, engine=eng, autoplay=play, lang=lang)

        self.run_job(work, on_done=self._on_audio, busy="🎤 5.5 ਸਕਿੰਟ ਬੋਲੋ (ਸੁਣ ਕੇ ਹੋਸਟ ਜਵਾਬ ਦੇਣਗੇ)…")

    def _video_outline(self):
        if not self._need_nb():
            return
        from virasat_video_overview import outline
        nb, fmt, focus, brain, lang = self.nb, self.v_fmt.currentData(), self.o_focus.text().strip(), self._brain(), self._lang()
        self.run_job(lambda: outline(nb, fmt=fmt, focus=focus, brain=brain, lang=lang), on_done=self._on_outline,
                     busy="📝 ਸਲਾਈਡਾਂ ਦਾ ਖਰੜਾ ਲਿਖ ਰਿਹਾ ਹਾਂ…")

    def _on_outline(self, deck):
        _, _, ne = _nb_mods()
        self.current = ("video", deck, None)
        self.r_title.setText(f"🎬 ਵੀਡੀਓ ਖਰੜਾ · Video outline ({deck.get('format')}, {deck.get('brain')})")
        self.v_slides.set_deck(deck, "video", self.o_style.currentData())
        self.stack.setCurrentWidget(self.v_slides)
        self.ex_fmt.clear()
        for f, lab in ne.formats_for("slide_deck"):
            self.ex_fmt.addItem(lab, f)
        self.rtabs.setCurrentIndex(1)
        self.status.setText("📝 ਖਰੜਾ ਤਿਆਰ — ਸਲਾਈਡਾਂ ਵੇਖੋ/ਬਦਲੋ, ਫਿਰ '🎬 ਵੀਡੀਓ ਬਣਾਓ' · outline ready: review, then render")

    def _render_video_from_deck(self, deck):
        if self.nb is None:
            return
        from virasat_video_overview import produce_from_deck
        nb, st, play, eng = self.nb, self.v_slides.style_box.currentData(), self.autoplay.isChecked(), self._voice_engine()
        self.run_job(lambda progress=None: produce_from_deck(nb, deck, style=st, engine=eng, autoplay=play, progress=progress),
                     on_done=self._on_video, busy="🎬 ਵੀਡੀਓ ਬਣ ਰਹੀ ਹੈ (1-3 ਮਿੰਟ)…")

    def _video(self):
        if not self._need_nb():
            return
        from virasat_video_overview import produce
        nb, fmt, focus, brain, lang = self.nb, self.v_fmt.currentData(), self.o_focus.text().strip(), self._brain(), self._lang()
        st, play, eng = self.o_style.currentData(), self.autoplay.isChecked(), self._voice_engine()
        self.run_job(lambda progress=None: produce(nb, fmt=fmt, style=st, focus=focus, brain=brain, engine=eng,
                                                   autoplay=play, progress=progress, lang=lang),
                     on_done=self._on_video, busy="🎬 ਸਲਾਈਡਾਂ, Motion ਤੇ ਵੀਡੀਓ ਬਣ ਰਹੀ ਹੈ (1-3 ਮਿੰਟ)…")

    def _on_video(self, d, refresh_made: bool = True):
        lines = [f"## 🎬 {html.escape(str(d.get('title')))}", "",
                 f"*{d.get('seconds')} s · {d.get('format')} · {d.get('style')} · {d.get('brain')}*", "",
                 f"Slides PDF: `{d.get('slides_pdf')}`", ""]
        lines += [f"{i}. **{s['title']}** — {' · '.join(s['bullets'])}" for i, s in enumerate(d.get("slides", []), 1)]
        self._show_media("🎬 ਵੀਡੀਓ · Video overview", "\n".join(lines), d.get("mp4"), meta=d)
        if refresh_made:
            self._refresh_made()

    def _show_media(self, title, md, path, meta=None):
        _, _, ne = _nb_mods()
        self.current = ("media", meta or {}, None)
        self._media_path = path
        self._media_meta = meta or {}
        self._shown_md = md or ""
        self.r_title.setText(title)
        self.r_cover.hide()
        self.media_text.setMarkdown(md)
        self.stack.setCurrentWidget(self.v_media)
        self.ex_fmt.clear()
        if path and os.path.exists(path):
            ext = Path(path).suffix.upper().lstrip(".") or "MEDIA"
            self.ex_fmt.addItem(f"⬇ {ext} ਫਾਈਲ · Save {ext}", "media_file")
        if (meta or {}).get("slides_pdf") and os.path.exists(meta["slides_pdf"]):
            self.ex_fmt.addItem("📄 ਸਲਾਈਡਾਂ PDF · Slides PDF", "slides_pdf")
        for f, lab in ne.formats_for("text"):
            self.ex_fmt.addItem(lab, f)
        self.rtabs.setCurrentIndex(1)

    def _media_play(self):
        if self._media_path:
            if str(self._media_path).endswith(".mp4"):
                open_path(self._media_path)
            elif self.player.is_playing():
                self.player.pause()
            else:
                self.player.play(self._media_path)

    # ── made ────────────────────────────────────────────────────────────────
    def _refresh_made(self):
        self.made.clear()
        if self.nb is None:
            return
        vn, _, _ = _nb_mods()
        out = self.nb.dir / "outputs"
        labels = {k: v[0] for k, v in vn.Notebook.STUDIO.items()}
        items = []
        hist = self.nb.output_history()
        have = {h["kind"] for h in hist}
        for h in hist:                                         # 2026-11-16: ਹਰ ਬਣੀ ਚੀਜ਼ ਰੱਖੀ ਜਾਂਦੀ ਹੈ, ਪੁਰਾਣੀ ਉੱਤੇ ਨਹੀਂ ਲਿਖੀ ਜਾਂਦੀ
            f = Path(h["file"])
            items.append((f.stat().st_mtime, f"📄 {labels[h['kind']]}", ("studio_file", h["file"])))
        for f in out.glob("*.json"):
            k = f.stem
            if k in labels:
                if k not in have:                              # ਪੁਰਾਣੀਆਂ ਨੋਟਬੁੱਕਾਂ (history ਤੋਂ ਪਹਿਲਾਂ ਦੀਆਂ)
                    items.append((f.stat().st_mtime, f"📄 {labels[k]}", ("studio", k)))
            elif k.startswith("video_overview_"):
                items.append((f.stat().st_mtime, f"🎬 ਵੀਡੀਓ {k[15:]}", ("video", str(f))))
            elif k.startswith(("audio_overview_", "audio_followup_")):
                items.append((f.stat().st_mtime, f"🎙 ਗੱਲਬਾਤ {k.split('_', 2)[-1]}", ("audio", str(f))))
        for _, lab, data in sorted(items, key=lambda x: -x[0]):
            it = QListWidgetItem(f"{lab}  ·  {time.strftime('%d %b %H:%M', time.localtime(_))}")
            it.setData(Qt.UserRole, data)
            self.made.addItem(it)

    def _open_made(self, it):
        typ, val = it.data(Qt.UserRole)
        if typ == "studio_file":
            vn, _, _ = _nb_mods()
            try:
                d = json.loads(Path(val).read_text(encoding="utf-8"))
            except Exception:
                return
            kind = Path(val).stem.rsplit("_", 1)[0]
            self.show_output(kind, d, str(Path(val).with_suffix(".md")), vn.Notebook.STUDIO[kind][0], d.get("_mode"))
        elif typ == "studio":
            d = self.nb.last_output(val)
            if d is not None:
                vn, _, _ = _nb_mods()
                self.show_output(val, d, str(self.nb.dir / "outputs" / f"{val}.md"), vn.Notebook.STUDIO[val][0], d.get("_mode"))
        else:
            try:
                d = json.loads(Path(val).read_text(encoding="utf-8"))
            except Exception as e:
                self.status.setText(f"⚠️ ਖੋਲ੍ਹ ਨਹੀਂ ਸਕਿਆ · could not open: {e}")
                return
            if typ == "video":
                if d.get("status") == "outline" or not d.get("mp4"):
                    self._on_outline(d)
                else:
                    self._on_video(d, refresh_made=False)
            else:
                self._on_audio(d, refresh_made=False)

    def _open_outputs(self):
        if self.nb is not None:
            reveal(self.nb.dir / "outputs")
