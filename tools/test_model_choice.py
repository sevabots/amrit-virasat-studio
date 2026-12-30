# -*- coding: utf-8 -*-
"""
test_model_choice.py — 🧠 a model per screen (2026-11-22)

Three stand-in connections (plug-in files, no network): "A" answers, "B" answers, "C" always fails, plus a
cloud connection whose key is missing. Checked: your order is used everywhere by default; a screen's choice is
tried first only for that screen's work (also inside a background job); a chosen model that fails falls back to
your order; the picker lists, saves and tests; the three screens have their pickers.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
HOME = Path(tempfile.mkdtemp(prefix="models_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(HOME)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("AMRIT_STATE", str(HOME / "state"))
for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)
import amrit_paths  # noqa: E402,F401

OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


for name, body in (("a", "return 'A says ' + prompt[:10]"), ("b", "return 'B says ' + prompt[:10]"),
                   ("c", "raise RuntimeError('C is down')")):
    (HOME / f"{name}.py").write_text(f"def text(prompt, system='', messages=None, max_tokens=0, temperature=0, options=None):\n    {body}\n")
cfg = {"connections": [
    {"id": "a", "name": "Model A", "kind": "plugin", "tasks": ["text"], "local": True, "options": {"path": str(HOME / "a.py")}},
    {"id": "b", "name": "Model B", "kind": "plugin", "tasks": ["text"], "local": True, "options": {"path": str(HOME / "b.py")}},
    {"id": "c", "name": "Model C", "kind": "plugin", "tasks": ["text"], "local": True, "options": {"path": str(HOME / "c.py")}},
    {"id": "g", "name": "Gemini", "kind": "gemini", "tasks": ["text", "image"], "local": False, "key": "gemini",
     "model": "x", "options": {}}]}
(HOME / "models.json").write_text(json.dumps(cfg))

sys.path.insert(0, str(_R / "engines" / "brain"))
import model_hub as hub   # noqa: E402

t0 = time.time()
print("\n1. The hub")
check(hub.ask("hello", verbose=False).startswith("A says") and hub.screen_choice("notebook") is None,
      "by default your order is used: Model A answers")
hub.set_screen_choice("notebook", "text", "b")
check(hub.ask("hello", verbose=False).startswith("A says"), "a screen's choice does not change other work (still A)")
with hub.screen("notebook"):
    r = hub.ask("hello", verbose=False)
    order = [c["id"] for c in hub.route("text")]
check(r.startswith("B says") and order[:3] == ["b", "a", "c"], f"inside the Notebook's work: Model B first ({' → '.join(order)})")
hub.set_screen_choice("media_lab", "text", "c")
with hub.screen("media_lab"):
    r = hub.ask("hello", verbose=False)
check(r.startswith("A says") and hub.LAST["id"] == "a", "the chosen model is down (C) → your order takes over (A); the work does not stop")
saved = json.loads((HOME / "models.json").read_text())
check(saved["screens"] == {"notebook:text": "b", "media_lab:text": "c"} and len(saved["connections"]) == 4,
      "choices are kept in models.json → screens, the connections untouched")
c2 = hub.load()
hub.save(c2)
check(json.loads((HOME / "models.json").read_text()).get("screens") == saved["screens"],
      "saving from ⚙️ Brains & Models keeps the per-screen choices")
hub.set_screen_choice("media_lab", "text", None)
check("media_lab:text" not in hub.load().get("screens", {}), "choosing Auto again removes the choice")

print("\n2. Background work of a screen")
from PySide6.QtWidgets import QApplication, QWidget   # noqa: E402
app = QApplication.instance() or QApplication([])
from ui_kit import JobHost   # noqa: E402


class FakeScreen(QWidget, JobHost):
    MODEL_SCREEN = "notebook"


fs = FakeScreen()
got = {}
fs.run_job(lambda: hub.ask("from a job", verbose=False), on_done=lambda r: got.setdefault("r", r))
t = time.time()
while "r" not in got and time.time() - t < 10:
    app.processEvents()
    time.sleep(0.01)
check(str(got.get("r", "")).startswith("B says"), "a background job of the Notebook screen uses the Notebook's model (B)")


class Plain(QWidget, JobHost):
    pass


ps = Plain()
got2 = {}
ps.run_job(lambda: hub.ask("plain", verbose=False), on_done=lambda r: got2.setdefault("r", r))
t = time.time()
while "r" not in got2 and time.time() - t < 10:
    app.processEvents()
    time.sleep(0.01)
check(str(got2.get("r", "")).startswith("A says"), "a screen without a choice keeps your order (A)")

print("\n3. The picker")
from model_picker import ModelPicker   # noqa: E402
mp = ModelPicker("notebook", "text")
items = [mp.box.itemText(i) for i in range(mp.box.count())]
check(items[0].endswith("Auto") and len(items) == 5 and any("☁️ Gemini ⚠️" in x for x in items) and any("💻 Model B" in x for x in items),
      f"lists Auto + your 4 connections; 💻 local, ☁️ cloud, ⚠️ key missing: {items}")
check(mp.choice() == "b" and "Model A → Model B → Model C → Gemini" in mp.box.toolTip(), "shows the saved choice (B) and your order")
mp.box.setCurrentIndex(mp.box.findData("a"))
check(hub.screen_choice("notebook") == "a", "choosing in the box saves it at once")
mp.test()
t = time.time()
while not getattr(mp, "last_test", None) and time.time() - t < 10:
    app.processEvents()
    time.sleep(0.02)
for _ in range(5):
    app.processEvents()
check(str(getattr(mp, "last_test", "")).startswith("✅ a") and "A says" in mp.last_test and mp.test_b.isEnabled(),
      f"▶ test: {getattr(mp, 'last_test', '')}")
mi = ModelPicker("ai_create", "image", "🖼")
check([mi.box.itemData(i) for i in range(mi.box.count())] == [None, "g"] and mi.test_b.isHidden(),
      "an image picker lists only connections that make images")

print("\n4. The screens")
os.environ["AMRIT_ARRANGE_HOME"] = str(HOME / "arr")
import notebook_panel, ai_create_panel, media_lab_panel   # noqa: E402
nb = notebook_panel.NotebookPanel()
ac = ai_create_panel.AICreatePanel()
ml = media_lab_panel.MediaLabPanel()
check(nb.MODEL_SCREEN == "notebook" and isinstance(nb.model_pick, ModelPicker), "📓 Notebook has its model box")
check(ac.MODEL_SCREEN == "ai_create" and isinstance(ac.pick_img, ModelPicker) and isinstance(ac.pick_vid, ModelPicker),
      "✨ AI Create has a box for pictures and one for video")
check(ml.MODEL_SCREEN == "media_lab" and isinstance(ml.model_pick, ModelPicker), "🎞 Media Lab has its model box (summaries, text)")

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
for b in BAD:
    print("   ❌", b)
os._exit(1 if BAD else 0)
