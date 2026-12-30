# -*- coding: utf-8 -*-
"""
test_gui_models.py — ⚙️ Brains & Models window, ✨ Create with AI, 📤 AI cover and 🎬 Cinema AI pictures,
inside the real Studio window, with fake local/cloud model servers (no real model or key needed).

    .venv/bin/python tools/test_gui_models.py          (works without a screen; ~1 min)
    AMRIT_SHOTS=folder → screenshots
"""
# ── find the project root so this file runs from anywhere (see amrit_paths.py) ──
import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import os as _amrit_os, sys as _amrit_sys
_amrit_root = _amrit_os.path.dirname(_amrit_os.path.abspath(__file__))
while not _amrit_os.path.exists(_amrit_os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != _amrit_os.path.dirname(_amrit_root):
    _amrit_root = _amrit_os.path.dirname(_amrit_root)
if _amrit_root not in _amrit_sys.path:
    _amrit_sys.path.insert(0, _amrit_root)
import amrit_paths  # noqa: E402,F401
# ─────────────────────────────────────────────────────────────────────────────────────────

import contextlib
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="guimodels_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(TMP / "cfg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
for v in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "AMRIT_LOCAL_ONLY"):
    os.environ.pop(v, None)
amrit_paths.setup()
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

import model_hub as hub  # noqa: E402
from fake_model_servers import PNG, GeminiFake, OpenAIFake  # noqa: E402

hub._keyring = lambda: None          # never touch the real Keychain in a test
hub.OUT_DIR = TMP / "ai_creations"
OK = FAIL = 0


def check(cond, msg):
    global OK, FAIL
    print(("  ✅ " if cond else "  ❌ ") + msg)
    OK += bool(cond)
    FAIL += (not cond)


def main():
    t0 = time.time()
    app = QApplication.instance() or QApplication([])
    for name in ("information", "warning", "critical"):
        setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.Ok))
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
    shots = os.environ.get("AMRIT_SHOTS")
    LOCAL, GM = OpenAIFake("LOCAL"), GeminiFake("gemini")
    try:
        LMS = OpenAIFake("LMSTUDIO", port=1234)          # stands in for LM Studio on its usual port
    except OSError:
        LMS = None

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        import main_v5
        w = main_v5.AmritStudio()
        w.resize(1440, 900)
        w.show()
        app.processEvents()

    def wait(obj, timeout=120):
        t1 = time.time()
        while time.time() - t1 < timeout:
            app.processEvents()
            time.sleep(0.02)
            if not getattr(obj, "_jobs", []):
                for _ in range(5):
                    app.processEvents()
                return True
        return False

    print("\n1. ⚙️ Brains & Models window")
    from models_dialog import ModelsDialog
    from PySide6.QtWidgets import QPushButton
    btns = [b.text() for b in w.findChildren(QPushButton)]
    check("⚙️ Models" in btns, "header has the ⚙️ Models button")
    w._models()
    app.processEvents()
    d = w._models_dialog
    check(isinstance(d, ModelsDialog) and d.isVisible() and d.lst.count() == 3,
          f"opens with the default list ({d.lst.count()} local servers, nothing saved yet)")
    check("Ollama → LM Studio → llama.cpp / MLX" in d.l_order.text(), "order line shows local first")
    if shots:
        d.grab().save(os.path.join(shots, "models_dialog.png"))

    # remove LM Studio, then 🔎 find it again on its port
    row = next(i for i, c in enumerate(d.conns()) if c["id"] == "lmstudio")
    d.lst.setCurrentRow(row)
    d._remove()
    check(d.lst.count() == 2 and all(c["id"] != "lmstudio" for c in d.conns()), "🗑 removes it from the list")
    if LMS:
        d._find_local()
        wait(d)
        names = [c["name"] for c in d.conns()]
        check("LM Studio" in names and "found 1 new" in d.status.text(), f"🔎 finds the running LM Studio ({d.status.text()[:60]})")
    # add an OpenAI-compatible server, point it at the fake, move it to the top
    d._add("custom")
    c = d.current()
    d.f_url.setText(LOCAL.url("/v1"))
    d.f_url.editingFinished.emit()
    d.f_name.setText("My GPU box")
    d.f_name.editingFinished.emit()
    check(c["base_url"] == LOCAL.url("/v1") and c["name"] == "My GPU box", "editing the address and name updates the entry")
    d._list_models()
    wait(d)
    items = [d.f_model.itemText(i) for i in range(d.f_model.count())]
    check("small-model" in items and "big-model" in items, f"📋 List models fills the box ({items})")
    d.f_model.setCurrentText("big-model")
    d.f_model.lineEdit().editingFinished.emit()
    while d.lst.currentRow() > 0:
        d._move(-1)
    check(d.conns()[0]["name"] == "My GPU box" and d.l_order.text().split("</b>: ")[1].startswith("My GPU box"),
          "▲ moves it to the top: it is tried first")
    d._test()
    wait(d)
    check(d.results.get(c["id"], (False,))[0] and "big-model" in d.l_result.text() + d.results[c["id"]][1],
          f"🧪 Test asks the model a tiny question ({d.results.get(c['id'])})")
    # cloud: Nano Banana with a key, pointed at the fake Gemini
    d._add("nano_banana")
    nb = d.current()
    d.f_url.setText(GM.url("/v1beta"))
    d.f_url.editingFinished.emit()
    check(d.form.isRowVisible(d.w_key) and not d.form.isRowVisible(d.f_cmd) and not nb["local"],
          "a cloud connection shows the key row and is marked ☁️ cloud")
    d.f_key.setText("G-KEY")
    d._save_key()
    check(hub.get_key("gemini") == "G-KEY" and d.f_key.text() == "" and "keys file" in d.l_keywhere.text(),
          "💾 Save key stores it privately and clears the box (the key is never shown again)")
    d._test()
    wait(d)
    check(d.results.get(nb["id"], (False,))[0], f"🧪 image connection checked without making an image ({d.results.get(nb['id'])})")
    # a command-line program for video
    d._add("local_video_cmd")
    vc = d.current()
    check(d.form.isRowVisible(d.f_cmd) and not d.form.isRowVisible(d.w_key) and vc["local"],
          "a local program shows the command row, no key, marked 💻 local")
    # turn Ollama off, cloud switch on/off, save
    orow = next(i for i, x in enumerate(d.conns()) if x["id"] == "ollama")
    d.lst.item(orow).setCheckState(Qt.Unchecked)
    check(not d.conns()[orow]["enabled"] and "Ollama" not in d.l_order.text().split("<br>")[1],
          "unticking a model removes it from the order")
    d.never.setChecked(True)
    check("cloud off" in d.l_order.text() and "Nano Banana" not in d.l_order.text(), "🔒 never-cloud hides cloud models")
    d.never.setChecked(False)
    check(d.dirty and d.b_save.text().endswith("*"), "unsaved changes are marked *")
    p = d.save()
    saved = json.loads(Path(p).read_text())
    check(saved["connections"][0]["name"] == "My GPU box" and not d.dirty and "G-KEY" not in Path(p).read_text(),
          "💾 Save writes the settings file — without the key")
    out = hub.ask("hello", verbose=False)
    check(out and out.startswith("LOCAL says") and hub.LAST["id"] == c["id"], "the Studio's brain now uses the new order")
    d.close()
    app.processEvents()

    print("\n2. ✨ Create with AI (Media Lab)")
    ml = w.media_lab
    titles = [ml.tabs.tabText(i) for i in range(ml.tabs.count())]
    check("✨ AI ਬਣਾਓ" in titles, f"Media Lab has the ✨ sub-tab ({len(titles)} sub-tabs)")
    ml.tabs.setCurrentWidget(ml.ai)
    ai = ml.ai
    ai._show_order()
    check("Nano Banana" in ai.order.text(), "it shows which image/video models are set up")
    ai.prompt.setPlainText("ਪਿੰਡ ਦੇ ਵਿਹੜੇ ਵਿੱਚ ਪੁਰਾਣਾ ਗ੍ਰਾਮੋਫ਼ੋਨ, ਸ਼ਾਮ ਦੀ ਧੁੱਪ")
    ai.aspect.setCurrentText("16:9")
    ai._make()
    wait(ai)
    it = ai.out.item(0)
    path = it.data(Qt.UserRole) if it else ""
    check(path and Path(path).read_bytes() == PNG and GM.posts("/interactions")[-1]["response_format"]["aspect_ratio"] == "16:9",
          "✨ Make → the picture appears in the list (16:9 asked)")
    ai.out.setCurrentRow(0)
    ai._show_record()
    check("Nano Banana" in ai.status.text() and "ਗ੍ਰਾਮੋਫ਼ੋਨ" in ai.status.text(), "📝 shows the prompt and model that made it")
    ai._sel(ai.send_image_to_share.emit, (".png",))
    app.processEvents()
    check(ml.share.image == path and ml.tabs.currentWidget() is ml.share, "📤 Use as cover → the Share tab gets the picture")
    ml.tabs.setCurrentWidget(ai)
    ai.k_vid.setChecked(True)
    check([ai.aspect.itemText(i) for i in range(ai.aspect.count())] == ["16:9", "9:16"], "video offers 16:9 and 9:16")
    ai._make()
    app.processEvents()
    check("video" in ai.status.text().lower() and not ai._jobs,
          f"no video model working → a clear message, settings offered ({ai.status.text()[:70]})")
    if shots:
        ai.k_img.setChecked(True)
        w.main_tabs.setCurrentWidget(ml)
        ml.tabs.setCurrentWidget(ai)
        for _ in range(5):
            app.processEvents()
        w.grab().save(os.path.join(shots, "ai_create.png"))

    print("\n3. 📤 Share: AI cover · 🎬 Cinema: AI scene pictures")
    sh = ml.share
    sh.title.setText("ਮਿਰਜ਼ਾ")
    sh.artist.setText("ਪੁਰਾਣੀ recording")
    sh._ai_cover()
    wait(sh)
    body = GM.posts("/interactions")[-1]
    check(sh.image and Path(sh.image).read_bytes() == PNG and body["response_format"]["aspect_ratio"] == "1:1"
          and "ਮਿਰਜ਼ਾ" in body["input"][0]["text"] and "no faces of real people" in body["input"][0]["text"],
          "🎨 AI cover: square picture from the title; the prompt avoids text and real people's faces")
    from cinema_assembler import FilmAssembler
    import numpy as np
    import soundfile as sf
    with contextlib.redirect_stdout(io.StringIO()):
        fa = FilmAssembler(output_dir=str(TMP / "films"), backend="rules")
    film = TMP / "films" / "t"
    film.mkdir(parents=True)
    wav = film / "a.wav"
    sf.write(wav, np.zeros(44100 * 3, np.float32), 44100)
    sp = {"title": "ਪਿੰਡ", "scenes": [{"num": 1, "location": "ਖੂਹ", "time_of_day": "ਸਵੇਰ", "mood": "peaceful"},
                                      {"num": 2, "location": "ਖੇਤ", "time_of_day": "ਸ਼ਾਮ", "mood": "sad"}]}
    plan = {"scenes": [{"num": 1, "shots": [{"shot": "wide"}]}, {"num": 2, "shots": [{"shot": "close"}]}]}
    n0 = len(GM.posts("/interactions"))
    fa._cards_via_chromium = lambda *a, **k: False       # test the PIL cards (Chromium may be missing)
    with contextlib.redirect_stdout(io.StringIO()):
        vid = fa._make_video(sp, plan, str(wav), str(film), "youtube", ai_images=True)
    asked = GM.posts("/interactions")[n0:]
    from PIL import Image
    px = Image.open(film / "frames" / "scene_000.png").convert("RGB").getpixel((5, 5))
    check(len(asked) == 2 and "ਖੂਹ" in asked[0]["input"][0]["text"] and vid and os.path.exists(vid),
          "🎬 one AI picture per scene is asked for, and the film is made")
    check(abs(px[0] - 100) <= 3 and abs(px[1] - 60) <= 3, f"the scene card uses the AI picture, darkened for the text ({px})")

    n = OK + FAIL
    print(f"\n{OK}/{n} ਠੀਕ · {time.time() - t0:.0f}s")
    w.close()
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
