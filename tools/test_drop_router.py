# -*- coding: utf-8 -*-
"""
test_drop_router.py — ਖਿੱਚੋ-ਛੱਡੋ / ⌘V / ਬਾਹਰ ਖਿੱਚਣਾ: ਪੂਰੀ Studio window ਉੱਤੇ ਅਸਲ ਟੈਸਟ.

ਕੀ ਪਰਖਦਾ ਹੈ:
  1. ਹਰ ਟੈਬ ਦਾ ਹਰ ਦਰਜ "ਫਾਈਲ ਚੁਣੋ" ਬਟਨ ਮਿਲਦਾ ਹੈ, ਅਤੇ ਦਬਾਉਣ ਤੇ ਸੱਚਮੁੱਚ ਫਾਈਲ ਮੰਗਦਾ ਹੈ
     ਜਿਸਦਾ filter ਸਾਡੀ ਫਾਈਲ ਕਿਸਮ ਲੈਂਦਾ ਹੈ (ਨਹੀਂ ਤਾਂ ਸੂਚੀ ਗ਼ਲਤ ਹੈ).
  2. ਅਸਲ ਰਾਹ: Stems, Editor (ਖੋਲ੍ਹੋ + ਮਿਲਾਓ), Media Lab ਵੀਡੀਓ, Restore (⌘V), ਲਿਖਤ paste → ਬੋਲੋ,
     Pro Suite ਦੇ ਬਟਨ ਉੱਤੇ ਛੱਡਣਾ, ਹੋਰ ਟੈਬਾਂ ਦੇ ਰਾਹ (PDF ਨੂੰ Sequencer ਉੱਤੇ), link.
  3. ਬਾਹਰ ਖਿੱਚਣਾ (drag-out) ਅਤੇ ਫਾਈਲ ਕਾਪੀ (clipboard) ਸਹੀ ਫਾਈਲ ਦਿੰਦੇ ਹਨ.

ਚਲਾਓ:  .venv/bin/python tools/test_drop_router.py     (ਸਕ੍ਰੀਨ ਤੋਂ ਬਿਨਾਂ ਵੀ ਚੱਲਦਾ, ~1 ਮਿੰਟ)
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
import subprocess
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np                                                   # noqa: E402
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QGuiApplication, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

OK = FAIL = 0


def check(cond, msg):
    global OK, FAIL
    print(("  ✅ " if cond else "  ❌ ") + msg)
    OK += bool(cond)
    FAIL += (not cond)


def make_samples(d):
    """ਹਰ ਕਿਸਮ ਦੀ ਇੱਕ ਛੋਟੀ ਅਸਲ ਫਾਈਲ."""
    import soundfile as sf
    from PIL import Image
    sr = 44100
    t = np.arange(sr * 3) / sr
    y = (0.2 * np.sin(2 * np.pi * 220 * t) + 0.1 * np.sin(2 * np.pi * 330 * t)).astype(np.float32)
    s = {}
    s["wav"] = os.path.join(d, "ਨਮੂਨਾ ਗੀਤ.wav")
    sf.write(s["wav"], np.stack([y, y], 1), sr)
    s["wav2"] = os.path.join(d, "ਤਾਨਪੁਰਾ.wav")
    sf.write(s["wav2"], 0.5 * np.stack([y, y], 1), sr)
    ff = "ffmpeg"
    s["mp3"] = os.path.join(d, "ਨਮੂਨਾ.mp3")
    subprocess.run([ff, "-y", "-v", "error", "-i", s["wav"], "-b:a", "128k", s["mp3"]], check=True)
    s["mp4"] = os.path.join(d, "ਵੀਡੀਓ.mp4")
    subprocess.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=3", "-i", s["wav"],
                    "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    s["mp4"]], check=True)
    s["mov"] = s["mp4"]
    s["png"] = os.path.join(d, "ਤਸਵੀਰ.png")
    Image.new("RGB", (320, 180), (200, 120, 40)).save(s["png"])
    s["jpg"] = s["png"]
    s["txt"] = os.path.join(d, "ਲਿਖਤ.txt")
    with open(s["txt"], "w", encoding="utf-8") as f:
        f.write("ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ. ਇਹ ਇੱਕ ਟੈਸਟ ਹੈ.")
    s["md"] = s["txt"]
    s["pdf"] = os.path.join(d, "ਕਿਤਾਬ.pdf")
    Image.new("RGB", (595, 842), (255, 255, 255)).save(s["pdf"])
    s["srt"] = os.path.join(d, "ਬੋਲ.srt")
    with open(s["srt"], "w", encoding="utf-8") as f:
        f.write("1\n00:00:00,000 --> 00:00:02,000\nਸਤਿ ਸ੍ਰੀ ਅਕਾਲ\n")
    s["mid"] = os.path.join(d, "ਤਾਲ.mid")
    import mido
    m = mido.MidiFile()
    tr = mido.MidiTrack()
    m.tracks.append(tr)
    tr.append(mido.Message("note_on", note=60, velocity=90, time=0))
    tr.append(mido.Message("note_off", note=60, velocity=0, time=480))
    m.save(s["mid"])
    s["<dir>"] = os.path.join(d, "ਫੋਲਡਰ")
    os.makedirs(s["<dir>"], exist_ok=True)
    return s


def main():
    t0 = time.time()
    app = QApplication.instance() or QApplication([])
    # ਟੈਸਟ ਵੇਲੇ ਕੋਈ ਸੁਨੇਹਾ-ਡੱਬਾ ਨਾ ਰੁਕੇ
    for name in ("information", "warning", "critical"):
        setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.Ok))
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)

    import drop_router as dr
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        import main_v5
        w = main_v5.AmritStudio()
        w.resize(1440, 900)
        w.show()
        app.processEvents()
    router = getattr(w, "drop_router", None)
    tabs = w.main_tabs
    titles = [tabs.tabText(i) for i in range(tabs.count())]
    print(f"Studio: {len(titles)} ਟੈਬਾਂ")
    check(router is not None, "router ਲੱਗਾ ਹੈ (ਹਰ ਟੈਬ ਵਿੱਚ ਖਿੱਚੋ-ਛੱਡੋ ਅਤੇ ⌘V)")
    if router is None:
        return 1

    def wait_jobs(panel, timeout=120):
        t1 = time.time()
        while time.time() - t1 < timeout:
            app.processEvents()
            time.sleep(0.02)
            if not getattr(panel, "_jobs", []):
                for _ in range(5):
                    app.processEvents()
                return True
        return False

    with tempfile.TemporaryDirectory() as d:
        S = make_samples(d)

        # ── 1. ਹਰ ਦਰਜ ਬਟਨ ਮਿਲਦਾ + ਸੱਚਮੁੱਚ ਫਾਈਲ ਮੰਗਦਾ ──
        print("\n1. ਹਰ ਟੈਬ ਦੇ ਫਾਈਲ-ਬਟਨ (ਬਟਨ ਮਿਲਿਆ · ਫਾਈਲ ਮੰਗੀ · ਸਾਡੀ ਕਿਸਮ ਲਈ)")
        missing, silent, wrong, n_ok = [], [], [], 0
        for title, targets in dr.TARGETS.items():
            page = next((tabs.widget(i) for i in range(tabs.count()) if tabs.tabText(i) == title), None)
            if page is None and title == "🎹 Sequencer" and not getattr(main_v5, "SHOW_SEQUENCER", True):
                continue                          # ਜਾਣ-ਬੁੱਝ ਕੇ ਲੁਕਾਈ ਟੈਬ (SHOW_SEQUENCER = False)
            if page is None:
                missing.append(f"{title} (ਟੈਬ ਨਹੀਂ)")
                continue
            for t in targets:
                bs = dr.find_buttons(page, t)
                if not bs:
                    missing.append(f"{title}: {t.label}")
                    continue
                if t.when is not None:
                    continue                      # ਹਾਲਤ ਵਾਲੇ — ਹੇਠਾਂ ਅਸਲ ਰਾਹ ਵਿੱਚ ਪਰਖੇ
                sample = next((S[e] for e in sorted(t.exts) if e in S), None)
                tabs.setCurrentWidget(page)
                inj = dr.click_with(bs[0], [sample], probe=True)
                app.processEvents()
                if not inj.calls:
                    silent.append(f"{title}: {t.label}")
                elif inj.miss:
                    wrong.append(f"{title}: {t.label} ({inj.calls[0][1]})")
                else:
                    n_ok += 1
        total = sum(len(v) for v in dr.TARGETS.values())
        check(not missing, f"ਸਾਰੇ ਦਰਜ ਬਟਨ ਮਿਲੇ ({total - len(missing)}/{total})" + (f" — ਨਹੀਂ: {missing}" if missing else ""))
        check(not silent, f"ਹਰ ਬਟਨ ਨੇ ਫਾਈਲ ਮੰਗੀ ({n_ok} ਪਰਖੇ)" + (f" — ਨਹੀਂ ਮੰਗੀ: {silent}" if silent else ""))
        check(not wrong, "ਹਰ ਬਟਨ ਦਾ filter ਸਾਡੀ ਦੱਸੀ ਕਿਸਮ ਲੈਂਦਾ" + (f" — ਗ਼ਲਤ: {wrong}" if wrong else ""))

        # ── 2. ਅਸਲ ਰਾਹ ──
        print("\n2. ਅਸਲ ਰਾਹ (ਛੱਡੋ / ⌘V → ਸਹੀ ਕੰਮ)")
        menus = []

        def chooser(pick):
            def f(acts, title):
                menus.append([a.label for a in acts])
                return pick(acts)
            return f

        # Stems: ਇੱਕੋ ਰਾਹ → ਸਿੱਧਾ
        sp = w.stems_panel
        tabs.setCurrentWidget(sp)
        dr.CHOOSER = chooser(lambda acts: None)
        msg = router.handle([S["wav"]])
        check(getattr(sp, "_song", None) == S["wav"] and not menus, f"📥 Stems: ਗੀਤ ਛੱਡਿਆ → ਸਿੱਧਾ ਚੁਣਿਆ ({msg})")

        # Editor: ਖੋਲ੍ਹੋ
        ed = w.editor_panel
        tabs.setCurrentWidget(ed)
        msg = router.handle([S["wav"]])
        wait_jobs(ed)
        check(ed._editor.audio is not None and abs(ed._editor.duration - 3.0) < 0.05,
              f"✂️ Editor: ਛੱਡੀ ਫਾਈਲ ਖੁੱਲ੍ਹੀ ({ed._editor.duration:.2f}s) — {msg}")
        # Editor: ਖੁੱਲ੍ਹੀ ਹੋਵੇ ਤਾਂ menu (ਖੋਲ੍ਹੋ / ਮਿਲਾਓ / ਪਾਓ) → ਮਿਲਾਓ
        menus.clear()
        before = float(np.abs(ed._editor.audio).max())
        dr.CHOOSER = chooser(lambda acts: next(i for i, a in enumerate(acts) if "mix" in a.label))
        msg = router.handle([S["wav2"]])
        wait_jobs(ed)
        after = float(np.abs(ed._editor.audio).max())
        check(menus and len(menus[-1]) == 3, f"✂️ Editor: ਖੁੱਲ੍ਹੀ ਫਾਈਲ ਉੱਤੇ ਛੱਡਣ ਤੇ 3 ਰਾਹ ਪੁੱਛੇ: {menus[-1] if menus else '—'}")
        check(after > before * 1.2, f"✂️ Editor: ਦੂਜੀ ਫਾਈਲ ਮਿਲਾਈ (ਸਿਖਰ {before:.2f} → {after:.2f})")

        # Media Lab: ਵੀਡੀਓ sub-tab ਉੱਤੇ mp4 → ਵੀਡੀਓ Editor
        ml_p = w.media_lab
        tabs.setCurrentWidget(ml_p)
        ml_p.tabs.setCurrentIndex(4)
        app.processEvents()
        menus.clear()
        dr.CHOOSER = chooser(lambda acts: 0)
        msg = router.handle([S["mp4"]])
        check(getattr(ml_p, "v_hist", None) == [S["mp4"]], f"🎞 Media Lab: ਵੀਡੀਓ ਛੱਡੀ → ਵੀਡੀਓ Editor ਵਿੱਚ ਖੁੱਲ੍ਹੀ ({msg})")
        # link → ਡਾਊਨਲੋਡ ਦਾ ਰਾਹ ਮਿਲਦਾ (ਅਸਲ ਡਾਊਨਲੋਡ test_media_lab ਵਿੱਚ)
        acts = dr.panel_actions(ml_p, "🎞 Media Lab", [], "https://www.youtube.com/watch?v=abc", "")
        check(any("link" in a.label for a in acts), f"🎞 Media Lab: link ਛੱਡਣ ਤੇ ਡਾਊਨਲੋਡ ਦਾ ਰਾਹ ({[a.label for a in acts]})")
        nb = next(tabs.widget(i) for i in range(tabs.count()) if tabs.tabText(i) == "📓 Notebook")
        acts = dr.panel_actions(nb, "📓 Notebook", [], "https://pa.wikipedia.org/wiki/ਪੰਜਾਬੀ", "")
        check(any("ਨੋਟਬੁੱਕ" in a.label for a in acts), "📓 Notebook: link ਛੱਡਣ ਤੇ ਸਰੋਤ ਜੋੜਨ ਦਾ ਰਾਹ")
        acts = dr.panel_actions(nb, "📓 Notebook", [S["pdf"], S["mp3"]], "", "")
        check(len(acts) == 1 and "(2)" in acts[0].label and (nb.nb is not None or "ਨਵੀਂ ਨੋਟਬੁੱਕ" in acts[0].label),
              f"📓 Notebook: PDF + mp3 ਛੱਡਣ ਤੇ ਦੋਵੇਂ ਸਰੋਤ, ਨੋਟਬੁੱਕ ਨਾ ਹੋਵੇ ਤਾਂ ਆਪੇ ਬਣੇਗੀ ({acts[0].label if acts else '—'})")

        # 🎸 ਗੀਤ ਸੰਦ: ਗੀਤ ਛੱਡੋ → ਚਾਰ ਰਾਹ (ਕੌਰਡ / ਬੋਲ / ਲਿਖਤ-ਕੱਟ / ਰਿਆਜ਼), DropZone ਦੋ ਵਾਰ ਨਹੀਂ
        stp_i = next((i for i in range(tabs.count()) if tabs.tabText(i) == "🎸 ਗੀਤ ਸੰਦ"), None)
        if stp_i is not None:
            sp = tabs.widget(stp_i)
            acts = dr.panel_actions(sp, "🎸 ਗੀਤ ਸੰਦ", [S["mp3"]], "", "")
            check(len(acts) == 4 and "ਕੌਰਡ" in acts[0].label and "ਰਿਆਜ਼" in acts[3].label,
                  f"🎸 ਗੀਤ ਸੰਦ: ਗੀਤ ਛੱਡਣ ਤੇ 4 ਰਾਹ ({[a.label[:18] for a in acts]})")
            acts[1].run()
            check(sp.path == S["mp3"] and sp.tabs.currentIndex() == 1, "🎸 ਗੀਤ ਸੰਦ: 'ਬੋਲ ਮਿਲਾਓ' ਚੁਣਿਆ → ਗੀਤ ਖੁੱਲ੍ਹਿਆ, ਬੋਲ ਵਾਲਾ ਹਿੱਸਾ")
        else:
            check(False, "🎸 ਗੀਤ ਸੰਦ ਟੈਬ ਨਹੀਂ ਮਿਲੀ")

        # ਲਿਖਤ ⌘V → ਬੋਲਣ ਵਾਲੀ ਲਿਖਤ (TTS sub-tab ਖੁੱਲ੍ਹੀ)
        ml_p.tabs.setCurrentIndex(2)
        app.processEvents()
        md = QMimeData()
        md.setText("ਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖ਼ਾਲਸਾ, ਵਾਹਿਗੁਰੂ ਜੀ ਕੀ ਫ਼ਤਹਿ.")
        QGuiApplication.clipboard().setMimeData(md)
        menus.clear()
        msg = router.paste()
        check("ਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖ਼ਾਲਸਾ" in ml_p.tts_text.toPlainText(), f"🗣 ਲਿਖਤ ⌘V → ਬੋਲਣ ਵਾਲੇ ਡੱਬੇ ਵਿੱਚ ({msg})")

        # Restore: Finder ਵਿੱਚ ⌘C ਵਾਂਗ (file url) → ⌘V
        rp = next(tabs.widget(i) for i in range(tabs.count()) if tabs.tabText(i) == "🎚 Restore")
        tabs.setCurrentWidget(rp)
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(S["mp3"])])
        QGuiApplication.clipboard().setMimeData(md)
        msg = router.paste()
        check(getattr(rp, "_loaded_file", None) == S["mp3"], f"🎚 Restore: Finder ਤੋਂ ਕਾਪੀ → ⌘V ਨਾਲ ਲੋਡ ({msg})")

        # ਅਸਲ drag events: Restore ਟੈਬ ਉੱਤੇ wav ਛੱਡੋ
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(S["wav"])])
        pos = QPoint(rp.width() // 2, rp.height() - 20)
        ev = QDragEnterEvent(pos, Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier)
        QApplication.sendEvent(rp, ev)
        banner = router._banners.get(id(rp))
        check(ev.isAccepted() and banner is not None and banner.isVisible() and "ਛੱਡੋ" in banner.text(),
              f"ਖਿੱਚਦੇ ਸਮੇਂ ਉੱਪਰ ਪੱਟੀ ਦੱਸਦੀ ਹੈ: {banner.text() if banner else '—'}")
        QApplication.sendEvent(rp, QDropEvent(QPointF(pos), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier))
        for _ in range(5):
            app.processEvents()
        check(getattr(rp, "_loaded_file", None) == S["wav"] and not banner.isVisible(),
              "🎚 Restore: ਟੈਬ ਉੱਤੇ ਛੱਡੀ ਫਾਈਲ ਲੋਡ, ਪੱਟੀ ਲੁਕੀ")

        # ਬਟਨ ਉੱਤੇ ਛੱਡਣਾ: Pro Suite → "📂 Deck B"
        ps = next(tabs.widget(i) for i in range(tabs.count()) if tabs.tabText(i) == "🎛 Pro Suite")
        tabs.setCurrentWidget(ps)
        deck_b = dr.find_buttons(ps, dr.T("📂 Deck B", set()))[0]
        dr.show_widget(deck_b)
        app.processEvents()
        bpos = deck_b.mapTo(ps, deck_b.rect().center())
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(S["wav"])])
        menus.clear()
        dr.CHOOSER = chooser(lambda acts: None)
        QApplication.sendEvent(ps, QDragEnterEvent(bpos, Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier))
        btxt = router._banners[id(ps)].text()
        QApplication.sendEvent(ps, QDropEvent(QPointF(bpos), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier))
        for _ in range(5):
            app.processEvents()
        out = ps.dj_out.toPlainText() if hasattr(ps, "dj_out") else ""
        check("Deck B" in btxt and "Deck B" in out and not menus,
              f"🎛 'Deck B' ਬਟਨ ਉੱਤੇ ਛੱਡਿਆ → ਸਿੱਧਾ Deck B ਵਿੱਚ, menu ਨਹੀਂ (ਪੱਟੀ: {btxt})")

        # ਹੋਰ ਟੈਬਾਂ ਦੇ ਰਾਹ: PDF ਨੂੰ Sequencer ਉੱਤੇ
        tabs.setCurrentIndex(0)
        menus.clear()
        dr.CHOOSER = chooser(lambda acts: None)
        msg = router.handle([S["pdf"]])
        opts = menus[-1] if menus else []
        check(any(o.startswith("🏛 Virasat") and "ਆਡੀਓਬੁੱਕ" in o for o in opts) and any(o.startswith("📓 Notebook") for o in opts),
              f"🎹 Sequencer ਉੱਤੇ PDF → ਹੋਰ ਟੈਬਾਂ ਦੇ ਰਾਹ ਪੁੱਛੇ ({len(opts)}): {opts[:4]}")
        check(tabs.currentIndex() == 0 and "ਰਹਿਣ" in msg, "menu ਰੱਦ ਕਰਨ ਤੇ ਕੁਝ ਨਹੀਂ ਬਦਲਿਆ")

        # ── 3. ਬਾਹਰ ਖਿੱਚਣਾ ਅਤੇ ਕਾਪੀ ──
        print("\n3. ਬਾਹਰ ਖਿੱਚਣਾ (drag-out) ਅਤੇ ਕਾਪੀ")
        got = []

        class FakeDrag:
            def __init__(self, src):
                self.src = src

            def setMimeData(self, md):
                got.append([u.toLocalFile() for u in md.urls()])

            def exec(self, *a):
                return Qt.CopyAction
        real_drag = dr.QDrag
        dr.QDrag = FakeDrag
        try:
            from PySide6.QtTest import QTest
            from PySide6.QtWidgets import QPushButton
            save_b = next(b for b in ed.findChildren(QPushButton) if b.text() == "💾 ਸੇਵ…")
            tabs.setCurrentWidget(ed)
            app.processEvents()
            from PySide6.QtCore import QEvent
            from PySide6.QtGui import QMouseEvent
            QTest.mousePress(save_b, Qt.LeftButton, Qt.NoModifier, QPoint(5, 5))
            QApplication.sendEvent(save_b, QMouseEvent(QEvent.MouseMove, QPointF(60, 40), QPointF(60, 40),
                                                       Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
            app.processEvents()
            QTest.mouseRelease(save_b, Qt.LeftButton, Qt.NoModifier, QPoint(60, 40))
            p = got[-1][0] if got and got[-1] else ""
            import soundfile as sf
            dur = sf.info(p).duration if p and os.path.exists(p) else 0
            check(p.endswith(".wav") and abs(dur - ed._editor.duration) < 0.05,
                  f"✂️ Editor ਦਾ 💾 ਬਟਨ ਖਿੱਚਿਆ → ਤਿਆਰ wav ({os.path.basename(p)}, {dur:.2f}s)")
        finally:
            dr.QDrag = real_drag
        n = dr.copy_files([S["wav"], S["mp4"]])
        paths, url, text = dr.from_mime(QGuiApplication.clipboard().mimeData())
        check(n == 2 and paths == [S["wav"], S["mp4"]], "📋 ਫਾਈਲਾਂ ਕਾਪੀ → clipboard ਵਿੱਚ ਉਹੀ ਫਾਈਲਾਂ (Finder ⌘V ਲਈ)")
        md = QMimeData()
        md.setText("file://" + S["txt"])
        check(dr.from_mime(md)[0] == [S["txt"]], "📋 'file://…' ਲਿਖਤ ਵੀ ਫਾਈਲ ਵਜੋਂ ਪਛਾਣੀ")
        md = QMimeData()
        img = QImage(64, 32, QImage.Format_RGB32)
        img.fill(Qt.red)
        md.setImageData(img)
        ps_ = dr.from_mime(md, save_dir=d)[0]
        check(len(ps_) == 1 and ps_[0].endswith(".png") and os.path.getsize(ps_[0]) > 0,
              "📋 screenshot/ਤਸਵੀਰ paste → png ਫਾਈਲ ਬਣੀ")

    dr.CHOOSER = None
    print(f"\n{OK}/{OK + FAIL} ਠੀਕ · {time.time() - t0:.0f}s")
    w.close()
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
