# -*- coding: utf-8 -*-
"""
test_gui_voice_rescue.py — 🎙 ਆਵਾਜ਼ ਬਚਾਓ ਟੈਬ ਪੂਰੀ Studio window ਵਿੱਚ: ਫਾਈਲ ਛੱਡੋ → ਸਾਫ਼ ਕਰੋ → ਨਤੀਜੇ → 📤 ਮੰਚ.
ਚਲਾਓ:  .venv/bin/python tools/test_gui_voice_rescue.py      (ਸਕ੍ਰੀਨ ਤੋਂ ਬਿਨਾਂ ਵੀ, ~1-2 ਮਿੰਟ)
        AMRIT_SHOTS=folder → screenshots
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
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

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
    shots = os.environ.get("AMRIT_SHOTS")
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        import voice_rescue as vr
        import platform_export as pe
        vr.LIB = td / "voice_rescue"                 # ਟੈਸਟ ਤੁਹਾਡੀ ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਕੁਝ ਨਹੀਂ ਲਿਖਦਾ
        pe.LIB = td / "share_packs"
        sys.path.insert(0, os.path.join(amrit_paths.ROOT, "tools"))
        import test_voice_rescue as TV
        dirty, voice, music, _ = TV.make_old_recording(12)
        src = td / "ਪੁਰਾਣਾ_ਗੀਤ.wav"
        vr.save(src, dirty, bits=0)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            import main_v5
            w = main_v5.AmritStudio()
            w.resize(1440, 900)
            w.show()
            app.processEvents()
        tabs = w.main_tabs
        titles = [tabs.tabText(i) for i in range(tabs.count())]
        p = getattr(w, "voice_rescue", None)
        check(p is not None and "🎙 ਆਵਾਜ਼ ਬਚਾਓ" in titles, f"ਟੈਬ ਲੱਗੀ ({len(titles)} ਟੈਬਾਂ)")

        def wait(timeout=600):
            t1 = time.time()
            while time.time() - t1 < timeout:
                app.processEvents()
                time.sleep(0.02)
                if not getattr(p, "_jobs", []) and not getattr(p.share, "_jobs", []):
                    for _ in range(5):
                        app.processEvents()
                    return True
            return False
        wait(120)                                      # AI ਦੀ ਜਾਂਚ
        tabs.setCurrentWidget(p)
        app.processEvents()
        msg = w.drop_router.handle([str(src)])
        check(p.src == str(src) and p.go.isEnabled(), f"ਫਾਈਲ ਛੱਡੀ → ਚੁਣੀ, 'ਸਾਫ਼ ਕਰੋ' ਤਿਆਰ ({msg})")
        p.engine.setCurrentIndex(list(vr.ENGINES).index("basic"))
        p._go()
        check(wait(), "ਸਾਫ਼ ਕਰਨਾ ਪੂਰਾ")
        it = p.cur
        check(it is not None and it.get("final") == "voice_master" and os.path.exists(it["files"]["voice_master"]),
              f"ਨਤੀਜਾ: ਸਾਫ਼ ਆਵਾਜ਼ ({it and it.get('seconds')} s)")
        check(p.grid.count() >= 6 * 5 and "Engine" in p.report.toPlainText(), f"ਹਰ ਫਾਈਲ ਦੇ ਬਟਨ ({p.grid.count()}) + ਮਾਪ")
        check(p.lib.count() == 1, "ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਦਿਸੀ")
        if shots:
            for _ in range(10):
                app.processEvents()
            w.grab().save(os.path.join(shots, "voice_rescue.png"))

        # ਨਵਾਂ ਸੰਗੀਤ: ਸੰਗੀਤ ਛੱਡਣ ਤੇ ਆਪੇ ਤੀਜਾ ਰਾਹ
        import numpy as np
        tt = np.arange(44100 * 5) / 44100
        new = td / "ਤਾਨਪੁਰਾ.wav"
        vr.save(new, np.stack([0.1 * np.sin(2 * np.pi * 87.3 * tt)] * 2, 1), bits=0)
        p._music(str(new))
        check(p._mode() == "new_music" and p.go.isEnabled(), "ਨਵਾਂ ਸੰਗੀਤ ਪਾਇਆ → 'ਨਵਾਂ ਸੰਗੀਤ' ਰਾਹ ਆਪੇ ਚੁਣਿਆ")
        p._go()
        wait()
        check(p.cur and p.cur.get("final") == "song_new", "ਨਵਾਂ ਗੀਤ ਬਣਿਆ (ਸਾਫ਼ ਆਵਾਜ਼ + ਨਵਾਂ ਸੰਗੀਤ)")

        # 📤 ਮੰਚ: ਸਿਰਫ਼ WhatsApp (ਤੇਜ਼)
        sh = p.share
        check(sh.src and os.path.exists(sh.src), f"📤 ਨਤੀਜਾ ਆਪੇ ਮੰਚਾਂ ਵਾਲੇ ਹਿੱਸੇ ਵਿੱਚ ({os.path.basename(sh.src or '')})")
        for k, cb in sh.plat.items():
            cb.setChecked(k == "whatsapp")
        p.rtabs.setCurrentWidget(sh)
        sh._make()
        check(wait() and sh.pack is not None and sh.out.count() == 2, f"📤 WhatsApp ਫਾਈਲਾਂ ਬਣੀਆਂ ({sh.out.count()})")
        if shots:
            for _ in range(10):
                app.processEvents()
            w.grab().save(os.path.join(shots, "voice_rescue_share.png"))
        # Media Lab ਵਿੱਚ ਵੀ 📤 ਮੰਚ
        ml = w.media_lab
        names = [ml.tabs.tabText(i) for i in range(ml.tabs.count())]
        check("📤 ਮੰਚ" in names, "🎞 Media Lab ਵਿੱਚ ਵੀ '📤 ਮੰਚ' sub-tab")
        w.close()
    print(f"\n{OK}/{OK + FAIL} ਠੀਕ · {time.time() - t0:.0f}s")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
