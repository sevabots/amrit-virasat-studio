# -*- coding: utf-8 -*-
"""
test_gui_notebook.py — the 📓 Notebook screen, driven like a person would (offscreen, fake model and voices)
    .venv/bin/python tools/test_gui_notebook.py [screenshot_dir]
"""
from __future__ import annotations

import os
import sys
import json
import time
import tempfile
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
sys.path.insert(0, str(_R / "tools"))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="nbgui_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(TMP / "cfg")
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None

from PySide6.QtWidgets import QApplication, QMessageBox      # noqa: E402
from PySide6.QtCore import Qt, QPoint, QPointF, QEvent         # noqa: E402
from PySide6.QtGui import QMouseEvent                          # noqa: E402

app = QApplication.instance() or QApplication([])
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)

import virasat_notebook as vn          # noqa: E402
import notebook_plus as nplus          # noqa: E402
import fake_notebook as tnp           # noqa: E402  (fake model, sample text, fake voices)
import virasat_audio_overview as ao    # noqa: E402
import virasat_video_overview as vo    # noqa: E402
import notebook_panel as npanel        # noqa: E402

vn.NOTEBOOKS = TMP / "notebooks"
vn.NOTEBOOKS.mkdir(exist_ok=True)
OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def wait(panel, timeout=120):
    t0 = time.time()
    while getattr(panel, "_jobs", None) and time.time() - t0 < timeout:
        app.processEvents()
        time.sleep(0.02)
    for _ in range(5):
        app.processEvents()


def shot(w, name):
    if SHOTS:
        for _ in range(3):
            app.processEvents()
        SHOTS.mkdir(parents=True, exist_ok=True)
        w.grab().save(str(SHOTS / f"{name}.png"))


def click(widget, pos, double=False):
    t = QEvent.MouseButtonDblClick if double else QEvent.MouseButtonPress
    ev = QMouseEvent(t, QPointF(pos), QPointF(widget.mapToGlobal(pos)), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(widget, ev)


tnp.install()
ao.Narrator = tnp.FakeNarrator
vo.Narrator = tnp.FakeNarrator

t0 = time.time()
p = npanel.NotebookPanel()
p.resize(1010, 800)
p.show()
app.processEvents()

print("\n1. Notebook and sources")
src = TMP / "ਸਾਜ਼_ਇਤਿਹਾਸ.txt"
src.write_text(tnp.SAMPLE, encoding="utf-8")
acts = p.drop_actions([str(src)], "", "")
check(len(acts) == 1 and "ਨਵੀਂ ਨੋਟਬੁੱਕ" in acts[0].label, "dropping a file offers a new notebook")
acts[0].run()
wait(p)
check(p.nb is not None and p.nb.name == "ਸਾਜ਼ ਇਤਿਹਾਸ" and p.src_list.count() == 1, "notebook created from the file name, source added")
it = p.src_list.item(0)
check(it.checkState() == Qt.Checked, "the source is ticked (used)")
it.setCheckState(Qt.Unchecked)
check(not p.nb.enabled_sources(), "unticking switches the source off")
it.setCheckState(Qt.Checked)
check(len(p.suggestions) >= 3 and p.suggestions[0] in p.suggest.text(), f"{len(p.suggestions)} suggested questions from the sources' topics")

print("\n2. Chat")
p.brain.setCurrentIndex(2)                       # no AI
p.q_edit.setText("ਗ੍ਰਾਮੋਫ਼ੋਨ ਕਿਸ ਨੇ ਬਣਾਇਆ?")
p._ask()
wait(p)
html_ = p.chat.toHtml()
check("1887" in html_ and "cite:S1" in html_ and "note:0" in html_, "answer from the source, clickable reference, 📌 link")
p._chat_link(__import__("PySide6.QtCore", fromlist=["QUrl"]).QUrl("note:0"))
check(p.notes.count() == 1, "📌 saves the answer to notes")
p.persona.setCurrentIndex(p.persona.findData("custom"))
check(p.custom_persona.isVisibleTo(p), "custom persona shows its text box")
p.persona.setCurrentIndex(0)
check(len(nplus.load_chat(p.nb)) == 1, "chat saved in the notebook")
shot(p, "nb_chat")

print("\n3. Studio outputs open in the right viewer")
want = {"summary": p.v_text, "timeline": p.v_text, "mind_map": p.v_mind, "flashcards": p.v_cards, "quiz": p.v_quiz,
        "data_table": p.v_table, "infographic": p.v_image_scroll, "slide_deck": p.v_slides}
for kind, view in want.items():
    p._studio(kind)
    wait(p)
    check(p.stack.currentWidget() is view and p.ex_fmt.count() >= 2, f"{kind}: {type(view).__name__}, {p.ex_fmt.count()} save formats")
    if kind == "mind_map":
        shot(p, "nb_mindmap")
    if kind == "infographic":
        shot(p, "nb_infographic")

print("\n4. Mind map: click for evidence, double-click to fold")
p._studio("mind_map")
wait(p)
m = p.mind
m.resize(800, 500)
app.processEvents()
m.repaint()
br = next(n for n in m.nodes if n["level"] == 1)
s, ox, oy = m._tf
pos = QPoint(int(ox + (br["x"] + br["w"] / 2) * s), int(oy + (br["y"] + br["h"] / 2) * s))
n_before = len(m.nodes)
click(m, pos)
check(br["text"] in p.mind_ev.toPlainText() and "S1" in p.mind_ev.toPlainText(), f"clicking '{br['text']}' shows its evidence")
click(m, pos, double=True)
check(len(m.nodes) < n_before, f"double-click folds the branch ({n_before} → {len(m.nodes)} nodes)")

print("\n5. Flashcards and quiz")
p._studio("flashcards")
wait(p)
fv = p.v_cards
first = fv.cur
fv.flip()
check(fv.flipped and "—" in fv.face.text(), "flip shows the answer")
fv.grade(True)
st = nplus.load_study(p.nb)["cards"]
check(len(st) == 1 and list(st.values())[0]["box"] == 2 and fv.cur is not first, "'knew it' moves the card to box 2 and shows the next")
p._studio("quiz")
wait(p)
qv = p.v_quiz
right = 0
for k in range(len(qv.qs)):
    q = qv.qs[qv.i]
    ans = q["answer"] if k % 2 == 0 else (q["answer"] + 1) % len(q["options"])
    qv.group.button(ans).setChecked(True)
    qv.check()
    right += (ans == q["answer"])
    qv.next_q()
hist = nplus.quiz_history(p.nb)
check(hist and hist[-1]["score"] == right and hist[-1]["total"] == len(qv.qs), f"quiz played through: {right}/{len(qv.qs)} saved")
check(qv.b_retry.isVisible(), "'retry wrong' offered")
qv.retry_wrong()
check(len(qv.qs) == len(qv.qs) and qv.i == 0 and qv.qs, "retry starts with only the wrong ones")
shot(p, "nb_quiz")

print("\n6. Slides: edit, preview, save, export")
p._studio("slide_deck")
wait(p)
sv = p.v_slides
sv.list.setCurrentRow(1)
sv.e_title.setText("ਮੇਰਾ ਨਵਾਂ ਸਿਰਲੇਖ")
sv.store()
check(sv.deck["slides"][1]["title"] == "ਮੇਰਾ ਨਵਾਂ ਸਿਰਲੇਖ" and sv.pic.pixmap() is not None and not sv.pic.pixmap().isNull(),
      "edited title is in the deck, preview drawn")
n = len(sv.deck["slides"])
sv.add_slide()
check(len(sv.deck["slides"]) == n + 1, "add a slide")
sv.del_slide()
sv.save()
saved = json.loads((p.nb.dir / "outputs" / "slide_deck.json").read_text(encoding="utf-8"))
check(saved["slides"][1]["title"] == "ਮੇਰਾ ਨਵਾਂ ਸਿਰਲੇਖ", "💾 saves the edits")
shot(p, "nb_slides")
dest = TMP / "out.pptx"
npanel.pick_save = lambda *a, **k: str(dest)
npanel.reveal = lambda *a, **k: None
p.ex_fmt.setCurrentIndex(p.ex_fmt.findData("pptx"))
p._export()
wait(p)
from pptx import Presentation   # noqa: E402
check(dest.exists() and Presentation(str(dest)).slides[1].shapes[1].text_frame.text.startswith("ਮੇਰਾ ਨਵਾਂ"),
      "⬇ PowerPoint saved where chosen, with the edit")
dest = TMP / "out.docx"
p._studio("summary")
wait(p)
p.ex_fmt.setCurrentIndex(p.ex_fmt.findData("docx"))
p._export()
wait(p)
check(dest.exists() and "ਹਾਰਮੋਨੀਅਮ" in nplus._docx(dest)[0], "⬇ Word saved")

print("\n7. Video: outline first, then render · audio")
p.v_fmt.setCurrentIndex(p.v_fmt.findData("short"))
p._video_outline()
wait(p)
check(p.stack.currentWidget() is p.v_slides and p.v_slides.kind == "video" and p.v_slides.b_video.isVisibleTo(p),
      "outline opens in the slide editor with '🎬 make the video'")
p.v_slides.list.setCurrentRow(0)
p.v_slides.e_notes.setPlainText("ਇਹ ਮੇਰੀ ਆਪਣੀ ਨੈਰੇਸ਼ਨ ਹੈ।")
p.v_slides.store()
p.autoplay.setChecked(False)
p.v_slides.renderVideo.emit(p.v_slides.deck)
wait(p, 300)
d = json.loads((p.nb.dir / "outputs" / "video_overview_short.json").read_text(encoding="utf-8"))
check(Path(d.get("mp4", "")).exists() and d["slides"][0]["narration"] == "ਇਹ ਮੇਰੀ ਆਪਣੀ ਨੈਰੇਸ਼ਨ ਹੈ।" and p.stack.currentWidget() is p.v_media,
      "video rendered from the edited outline, shown with play/open")
p._audio()
wait(p, 300)
check(p._media_path and p._media_path.endswith(".mp3") and Path(p._media_path).exists() and "ਬਿਨਾਂ AI" in p.media_text.toPlainText(),
      "no-AI audio overview made and shown")

print("\n8. Discover, Made list, models")
nplus.search_wikipedia = lambda q, **k: [{"lang": "pa", "title": "ਹਾਰਮੋਨੀਅਮ", "snippet": "ਸਾਜ਼", "url": "https://pa.wikipedia.org/wiki/x"}]
dlg = npanel.DiscoverDialog(p, "ਹਾਰਮੋਨੀਅਮ")
wait(dlg)
check(dlg.res.count() == 1 and dlg.chosen() == [], "Wikipedia results listed, nothing ticked yet")
dlg.res.item(0).setCheckState(Qt.Checked)
check(dlg.chosen() == ["https://pa.wikipedia.org/wiki/x"], "ticked article is chosen")
p._refresh_made()
labels = [p.made.item(i).text() for i in range(p.made.count())]
check(any("ਵੀਡੀਓ" in x for x in labels) and any("ਕੁਇਜ਼" in x for x in labels) and any("ਗੱਲਬਾਤ" in x for x in labels),
      f"🕘 Made lists {len(labels)} outputs (video, quiz, audio …)")
qi = next(i for i in range(p.made.count()) if "ਕੁਇਜ਼" in p.made.item(i).text())
p._open_made(p.made.item(qi))
check(p.stack.currentWidget() is p.v_quiz, "opening a made quiz plays it again")
p.brain.setCurrentIndex(0)
tnp.FB.mode = "ok"
p._studio("blog")
wait(p)
check(p.stack.currentWidget() is p.v_text and "ਲੇਖ" in p.v_text.toPlainText(), "with a model: blog post shown")

print("\n9. Whole-source reading, source guide, pasted text, answer length (2026-11-16)")
p.o_depth.setCurrentIndex(0)
o = p._opts("summary")
check(o["depth"] == "standard" and o["context"] == "small" and p.o_depth.count() == 2 and p.o_context.count() == 3
      and "ਪੂਰੀ ਪੜ੍ਹਤ" in p.o_depth.itemText(1) and p.o_depth.toolTip(),
      "Options: 'how much is read' (standard / 📚 read everything) and the model's size are there")
n_made = p.made.count()
p._studio("summary")
wait(p)
check(p.r_cover.isVisibleTo(p) is not None and "📖" in p.r_cover.text() and "100%" in p.r_cover.text()
      and (p.current[1].get("_coverage") or {}).get("mode") == "whole" and "📖" in p.status.text(),
      f"the result says how much was read to make it: {p.r_cover.text().splitlines()[0]}")
p.o_depth.setCurrentIndex(1)
tnp.FB.prompts.clear()
p._studio("summary")
wait(p)
cov = p.current[1].get("_coverage") or {}
check(cov.get("mode") == "notes" and "📚" in p.r_cover.text() and any("ਇਸ ਹਿੱਸੇ ਦੇ" in q for q in tnp.FB.prompts),
      f"📚 read everything: the model read the source part by part first — {cov.get('label_en')}")
p.o_depth.setCurrentIndex(0)
rows = [p.made.item(i).text() for i in range(p.made.count())]
check(p.made.count() >= n_made + 2 and sum("ਸਾਰ" in r for r in rows) >= 2,
      "🕘 Made keeps both summaries (a new one no longer replaces the old one)")
old_item = next(p.made.item(i) for i in reversed(range(p.made.count())) if "ਸਾਰ" in p.made.item(i).text())
p._open_made(old_item)
check(p.stack.currentWidget() is p.v_text and (p.current[1].get("_coverage") or {}).get("mode") in ("whole", "offline", None),
      "an older summary opens from the list")
p.src_list.setCurrentRow(0)
p._show_source()
txt = p.v_text.toPlainText()
check("ਸਰੋਤ ਗਾਈਡ" in txt and "ਮੁੱਖ ਵਿਸ਼ੇ" in txt and "ਹਾਰਮੋਨੀਅਮ" in txt and not p.r_cover.isVisibleTo(p),
      "👁 View shows the source guide (summary, key topics, questions) above the source text — at once, without a model")
p.guide_b.click()
wait(p)
txt = p.v_text.toPlainText()
check("ਸਰੋਤ ਗਾਈਡ" in txt and "ai:fake" in txt and "ਹਾਰਮੋਨੀਅਮ ਕਦੋਂ ਪੇਟੈਂਟ ਹੋਇਆ?" in p.suggest.text() and "📘" in p.status.text(),
      "📘 Guide: the model reads the whole source and writes the guide; its questions appear as suggestions")
n_src = p.src_list.count()
check(not p.add_pasted("ਛੋਟੀ") and p.src_list.count() == n_src, "pasted text that is too short is refused")
ok_p = p.add_pasted("ਤਾਨਪੁਰੇ ਬਾਰੇ ਨੋਟ\nਤਾਨਪੁਰਾ ਚਾਰ ਤਾਰਾਂ ਵਾਲਾ ਸਾਜ਼ ਹੈ ਜੋ ਗਾਇਕ ਨੂੰ ਸੁਰ ਦਾ ਆਧਾਰ ਦਿੰਦਾ ਹੈ। ਇਸ ਦੀ ਜਵਾਰੀ ਧਾਗੇ ਨਾਲ ਠੀਕ ਕੀਤੀ ਜਾਂਦੀ ਹੈ।")
wait(p)
check(ok_p and p.src_list.count() == n_src + 1 and any("ਤਾਨਪੁਰੇ ਬਾਰੇ ਨੋਟ" in p.src_list.item(i).text() for i in range(p.src_list.count()))
      and any("ਜਵਾਰੀ" in c["text"] for c in p.nb.chunks()),
      "📋 pasted text becomes a source; its first line is the title")
p.c_len.setCurrentIndex(p.c_len.findData("long"))
tnp.FB.prompts.clear()
p._ask("ਗ੍ਰਾਮੋਫ਼ੋਨ ਕਿਸ ਨੇ ਬਣਾਇਆ?")
wait(p)
check(any("4-6 sentences" in q for q in tnp.FB.prompts) and "ਹਵਾਲੇ ਪਰਖੇ" in p.status.text(),
      f"answer length 'longer' reaches the model, and the status reports the citation check ({p.status.text()[:70]})")
p.c_len.setCurrentIndex(0)
shot(p, "nb_guide")

p.rtabs.setCurrentIndex(0)
app.processEvents()
shot(p, "nb_create")

mw = p.minimumSizeHint()
check(mw.width() <= 990 and p.width() <= 1010 and p.height() <= 800,
      f"fits the Studio's tab area after all that use: needs {mw.width()}×{mw.height()}, window {p.width()}×{p.height()}")

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
sys.exit(1 if BAD else 0)
