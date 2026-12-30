# -*- coding: utf-8 -*-
"""
test_gui_smoke.py — every tab and sub-tab of the Studio is opened and drawn; any Python error fails the test.
ਹਰ ਟੈਬ ਅਤੇ ਅੰਦਰਲੀ ਟੈਬ ਖੋਲ੍ਹ ਕੇ ਖਿੱਚੀ ਜਾਂਦੀ ਹੈ; ਕੋਈ ਵੀ Python ਗ਼ਲਤੀ = ਟੈਸਟ ਫ਼ੇਲ੍ਹ.

Run:  .venv/bin/python tools/test_gui_smoke.py           (works without a screen, ~20 s)
      AMRIT_SHOTS=folder → one screenshot per tab
"""
# ── ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ ਲੱਭੋ ਤਾਂ ਜੋ ਇਹ ਫਾਈਲ ਕਿਤੋਂ ਵੀ ਸਿੱਧੀ ਚੱਲੇ (2026-10 ਢਾਂਚਾ, amrit_paths.py ਵੇਖੋ) ──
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
import os
import re
import sys
import time
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from PySide6.QtWidgets import QApplication, QMessageBox, QTabWidget  # noqa: E402

ERRORS = []


def _hook(t, v, tb):
    ERRORS.append("".join(traceback.format_exception(t, v, tb))[-1200:])


def main():
    t0 = time.time()
    sys.excepthook = _hook                       # Qt slots/paint ਵਿੱਚ ਗ਼ਲਤੀਆਂ ਵੀ ਫੜੋ
    app = QApplication.instance() or QApplication([])
    for name in ("information", "warning", "critical"):
        setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.Ok))
    shots = os.environ.get("AMRIT_SHOTS")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        import main_v5
        w = main_v5.AmritStudio()
        w.resize(1440, 900)
        w.show()
        for _ in range(5):
            app.processEvents()
    load_issues = [ln for ln in buf.getvalue().splitlines() if ln.startswith("[main]")]
    tabs = w.main_tabs
    seen = 0

    def visit(tw: QTabWidget, prefix: str):
        nonlocal seen
        for i in range(tw.count()):
            tw.setCurrentIndex(i)
            for _ in range(3):
                app.processEvents()
            page = tw.widget(i)
            page.grab()                           # paintEvent ਚਲਾਓ
            seen += 1
            name = prefix + tw.tabText(i)
            if shots and tw is tabs:
                w.grab().save(os.path.join(shots, f"tab_{i:02d}_{re.sub(r'[^A-Za-z0-9]+', '_', tw.tabText(i)).strip('_') or i}.png"))
            for sub in page.findChildren(QTabWidget):
                if sub.parent() is not None and sub.isVisibleTo(page):
                    visit(sub, name + " › ")

    visit(tabs, "")
    for _ in range(10):
        app.processEvents()
    ok = not ERRORS and not load_issues
    print(f"{'✅' if not load_issues else '❌'} {tabs.count()} ਟੈਬਾਂ ਲੱਗੀਆਂ" + (f" — {load_issues}" if load_issues else ""))
    print(f"{'✅' if not ERRORS else '❌'} {seen} ਟੈਬਾਂ/sub-tabs ਖੋਲ੍ਹ ਕੇ ਖਿੱਚੀਆਂ, Python ਗ਼ਲਤੀਆਂ: {len(ERRORS)}")
    for e in ERRORS[:5]:
        print(e)
    w.close()
    print(f"\n{'2/2' if ok else 'FAIL'} ਠੀਕ · {time.time() - t0:.0f}s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
