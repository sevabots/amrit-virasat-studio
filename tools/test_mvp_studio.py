# -*- coding: utf-8 -*-
"""
test_mvp_studio.py — End-to-End verification of the 4-step Studio cleanup & MVP focus (2026-11-26)
  1. Engine Status Bar: green only for what is really ready; ⚡ Advanced is back and honest about what is missing
  2. 3 MVP Core Tools: real audio/video dropped & processed end-to-end in Voice Rescue, Speech-to-Text, and Arrange Video Studio
  3. Clean UI & Sidebar: short top bar, Left Sidebar with More Tools collapsed, Recent hidden when empty & shown after work, zero scroll on Home
  4. Zero Python / Qt exceptions across UI & engines
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
TMP = Path(tempfile.mkdtemp(prefix="mvp_e2e_"))
os.environ["AMRIT_ARRANGE_HOME"] = str(TMP / "arrange_home")
os.environ.setdefault("AMRIT_STATE", str(TMP / "state"))
SHOTS = Path(os.environ["AMRIT_SHOTS"]) if os.environ.get("AMRIT_SHOTS") else None

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton, QTabWidget  # noqa: E402

ERRORS = []
OK, BAD = [], []


def _hook(t, v, tb):
    ERRORS.append("".join(traceback.format_exception(t, v, tb))[-1200:])


sys.excepthook = _hook


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def pump(app, n=8):
    for _ in range(n):
        app.processEvents()
        time.sleep(0.01)


def wait_job(app, host, timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        busy = getattr(host, "_busy", False) or bool(getattr(host, "_jobs", None))
        th = getattr(host, "_thread", None)
        alive = th is not None and hasattr(th, "isRunning") and th.isRunning()
        if not busy and not alive:
            break
        time.sleep(0.03)
    pump(app, 6)


def save_shot(w, app, name):
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        pump(app, 4)
        w.grab().save(str(SHOTS / f"{name}.png"))


def main():
    t0 = time.time()
    app = QApplication.instance() or QApplication([])
    for fn_name in ("information", "warning", "critical", "question"):
        setattr(QMessageBox, fn_name, staticmethod(lambda *a, **k: QMessageBox.Ok))

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        import main_v5
        import home_panel as hp
        win = main_v5.AmritStudio()
        win.resize(1400, 860)
        win.show()
        pump(app, 12)

    # Wait for background readiness check to finish
    t_wait = time.time()
    while not getattr(win.home_panel, "ready", None) and time.time() - t_wait < 20:
        pump(app, 4)
        time.sleep(0.05)
    pump(app, 6)

    # ═══════════════════════════════════════════════════════════════
    print("\n1. ਕਦਮ 1 ਜਾਂਚ — Engine Status Bar ਤੇ Warnings")
    # Honest, not all-green: the bar must show exactly what readiness found (2026-11-27: agy's first version
    # forced the brain to True so this check could pass on a computer with no model).
    rd = win.home_panel.ready or hp.readiness()
    check(len(rd) == 4, f"readiness checked 4 things ({[(k, ok) for k, ok, *_ in rd]})")
    bar_html = win.status_engines_lbl.text()
    names = {"ffmpeg": "FFmpeg", "sep": "Voice AI (BS-Roformer)", "stt": "Speech-to-Text", "brain": "AI Brain"}
    honest = all((f"#00e676'>● {names[k]}" in bar_html) == bool(ok) and
                 (f"○ {names[k]}" in bar_html) == (not ok) for k, ok, *_ in rd)
    check(honest, "bottom status bar: green only for what is really ready, grey ○ for what is missing")
    check("checking" not in bar_html, "status bar updated from the real check (no placeholder left)")
    import model_hub as _mh
    has_model = bool(_mh.available(local_only=True) or _mh.available())
    check(dict((k, ok) for k, ok, *_ in rd)["brain"] == has_model,
          f"AI brain shown ready only when a model answers (model found: {has_model})")
    _orig_av = _mh.available
    _mh.available = lambda *a, **k: None
    try:
        check(not [r for r in hp.readiness() if r[0] == "brain"][0][1], "no model → AI brain is NOT shown ready")
    finally:
        _mh.available = _orig_av
    tab_titles = [win.main_tabs.tabText(i) for i in range(win.main_tabs.count())]
    check("⚡ Advanced" in tab_titles and win.adv_panel is not None, "⚡ Advanced tab is in the Studio (2026-11-27)")
    ap = win.adv_panel
    if ap is not None:
        made_before = set(os.listdir(ap._ttm.output_dir)) if ap._ttm and os.path.isdir(ap._ttm.output_dir) else set()
        if ap._ttm and not ap._ttm._acestep:
            ap._do_ttm()
            pump(app, 4)
            made_after = set(os.listdir(ap._ttm.output_dir)) if os.path.isdir(ap._ttm.output_dir) else set()
            check("ACE-Step" in ap.ttm_status.text() and made_after == made_before,
                  "Text→Music without ACE-Step: says so and makes no fake music")
        if ap._vc and not ap._vc._rvc:
            ap.vc_name.setText("my_voice")
            ap._vc_audio_files = ["x.wav"]
            ap._do_vc_train()
            check("RVC" in ap.vc_status.text(), "Voice Clone without RVC: Train refuses honestly")
        check("surjit" not in ap.vc_name.placeholderText().lower(), "no real singer's name as the voice-clone example")
        import numpy as _np, soundfile as _sf
        _src = TMP / "spatial_in.wav"
        _sf.write(str(_src), (0.3 * _np.sin(2 * _np.pi * 220 * _np.arange(44100 * 2) / 44100)).astype("float32"), 44100)
        ap._sa_input_file = str(_src)
        ap._do_spatial()
        t0 = time.time()
        while not ap.sa_status.text().startswith(("✅", "❌", "⚠️")) and time.time() - t0 < 60:
            pump(app, 4)
            time.sleep(0.05)
        out = str(TMP / "spatial_in_binaural.wav")
        check(ap.sa_status.text().startswith("✅") and os.path.exists(out) and _sf.info(out).channels == 2,
              f"🔊 Spatial Audio makes a 2-channel binaural file ({ap.sa_status.text()[:60]})")
    side_adv = [b for b in win.more_tools_drawer.findChildren(QPushButton) if "Advanced" in b.text() or "3D" in b.text()]
    check(bool(side_adv), "⚡ Advanced is listed under ਹੋਰ ਸੰਦ · More Tools")

    # ═══════════════════════════════════════════════════════════════
    print("\n2. ਕਦਮ 3 ਜਾਂਚ — ਸਾਫ਼ Sidebar, ਛੋਟੀ Top Bar, Above-the-Fold 3 MVP ਕਾਰਡ ਤੇ Dynamic Recent")
    check(win.sidebar.isVisible() and win.sidebar.width() <= 220, f"clean Left Sidebar visible ({win.sidebar.width()} px)")
    check(not win.more_tools_drawer.isVisible(), "'ਹੋਰ ਸੰਦ · More Tools' drawer collapsed by default")
    check(not win.main_tabs.tabBar().isVisible(), "redundant top tab strip hidden on Home")
    n_mvp = sum(len(c) for *_, c in hp.GROUPS)
    check(n_mvp == 3, f"exactly 3 MVP cards on Home ({list(win.home_panel.cards.keys())})")

    # Test empty Recent hides recent_box, and non-empty shows recent_box
    old_root = hp.ROOT
    empty_root = TMP / "empty_studio_root"
    empty_root.mkdir(parents=True, exist_ok=True)
    hp.ROOT = empty_root
    win.home_panel.refresh()
    pump(app, 4)
    check(not win.home_panel.recent_box.isVisible(), "Recent panel hidden when no files processed yet")
    vscroll_max = win.home_panel.grid_area.verticalScrollBar().maximum()
    check(vscroll_max == 0, f"DropZone + 3 MVP cards visible above the fold without scrolling (scroll max={vscroll_max})")
    save_shot(win, app, "01_home_clean_empty")

    # Test Tour on clean Home (without recent_box)
    tr = win.home_panel.start_tour(force=True)
    pump(app, 3)
    holes = []
    for _ in range(1, len(tr.steps)):
        tr.next()
        pump(app, 2)
        holes.append((tr.hole, tr.bubble_rect()))
    check(all(h is not None and not h.intersects(b) for h, b in holes),
          f"Home tour lights every visible area cleanly without overlap ({len(holes)} steps)")
    tr.finish()
    pump(app, 2)

    # Restore ROOT and verify Recent appears when items exist
    hp.ROOT = old_root
    (empty_root / "voice_rescue" / "sample_1").mkdir(parents=True, exist_ok=True)
    sample_out = empty_root / "voice_rescue" / "sample_1" / "voice.wav"
    sr = 22050
    t_arr = np.linspace(0, 2.5, int(sr * 2.5), endpoint=False)
    test_audio = (0.35 * np.sin(2 * np.pi * 220 * t_arr) + 0.03 * np.sin(2 * np.pi * 50 * t_arr)).astype(np.float32)
    sf.write(str(sample_out), test_audio, sr)
    (empty_root / "voice_rescue" / "sample_1" / "info.json").write_text(
        json.dumps({"title": "ਟੈਸਟ ਆਵਾਜ਼", "final": "voice", "files": {"voice": str(sample_out)}}), encoding="utf-8"
    )
    hp.ROOT = empty_root
    win.home_panel.refresh()
    pump(app, 4)
    check(win.home_panel.recent_box.isVisible(), "Recent panel automatically appears once a file is processed")
    save_shot(win, app, "02_home_with_recent")
    hp.ROOT = old_root
    win.home_panel.refresh()

    # Check More Tools toggle in Sidebar
    win.more_tools_btn.setChecked(True)
    pump(app, 3)
    side_tools = win.more_tools_drawer.findChildren(QPushButton, "sideToolBtn")
    check(win.more_tools_drawer.isVisible() and len(side_tools) >= 15,
          f"expanding 'ਹੋਰ ਸੰਦ' reveals all {len(side_tools)} additional Studio tools in Sidebar")
    save_shot(win, app, "03_sidebar_more_tools")
    win.more_tools_btn.setChecked(False)
    pump(app, 2)

    # ═══════════════════════════════════════════════════════════════
    print("\n3. ਕਦਮ 2 ਜਾਂਚ — 3 MVP ਟੂਲਾਂ ਦਾ End-to-End ਅਸਲੀ ਫਾਈਲ ਟੈਸਟ")
    src_wav = TMP / "input_song.wav"
    sf.write(str(src_wav), test_audio, sr)

    # MVP 1: 🎙 ਆਵਾਜ਼ ਬਚਾਓ (Voice Rescue)
    win.home_panel.cards["ਆਵਾਜ਼ ਬਚਾਓ"].click()
    pump(app, 5)
    vr_panel = win.voice_rescue
    check(win.main_tabs.currentWidget() is vr_panel, "MVP Card 1 opens 🎙 ਆਵਾਜ਼ ਬਚਾਓ")
    vr_panel.drop.files.emit([str(src_wav)])
    pump(app, 4)
    # Run fast clean/separation ('basic' so E2E finishes in ~2s deterministically, or full pipeline)
    idx_basic = vr_panel.engine.findData("basic")
    if idx_basic >= 0:
        vr_panel.engine.setCurrentIndex(idx_basic)
    vr_panel.go.click()
    wait_job(app, vr_panel, timeout=60)
    vr_dir = (vr_panel.cur or {}).get("dir")
    vr_final = (vr_panel.cur or {}).get("files", {}).get((vr_panel.cur or {}).get("final", ""))
    check(bool(vr_final and os.path.exists(vr_final) and os.path.getsize(vr_final) > 1000),
          f"MVP 1 (Voice Rescue) end-to-end output created: {os.path.basename(vr_final or '')}")
    if vr_dir and os.path.isdir(vr_dir) and "input_song" in os.path.basename(vr_dir):
        shutil.rmtree(vr_dir, ignore_errors=True)

    # MVP 2: 📝 ਆਵਾਜ਼ → ਲਿਖਤ (Speech-to-Text via Media Lab)
    win._select_category("home")
    pump(app, 3)
    win.home_panel.cards["ਆਵਾਜ਼ → ਲਿਖਤ"].click()
    pump(app, 5)
    ml_panel = win.media_lab
    check(win.main_tabs.currentWidget() is ml_panel and "ਆਵਾਜ਼→ਲਿਖਤ" in ml_panel.tabs.tabText(ml_panel.tabs.currentIndex()),
          "MVP Card 2 opens 📝 ਆਵਾਜ਼→ਲਿਖਤ directly")
    # Use a real spoken sample if present in repo, else synthesized speech/audio file
    real_speech = next((p for p in (_R / "audiobooks").rglob("*.mp3") if p.stat().st_size < 600_000), None)
    stt_input = str(real_speech) if real_speech else str(src_wav)
    idx_wh = ml_panel.stt_eng.findData("whisper")
    if idx_wh >= 0:
        ml_panel.stt_eng.setCurrentIndex(idx_wh)
    ml_panel.stt_drop.files.emit([stt_input])
    wait_job(app, ml_panel, timeout=120)
    tr_files = (ml_panel.transcript or {}).get("files") or {}
    check(bool(tr_files.get("txt") and os.path.exists(tr_files["txt"]) and os.path.exists(tr_files.get("srt", ""))),
          f"MVP 2 (Speech-to-Text) end-to-end .txt & .srt created from {os.path.basename(stt_input)}")
    for fp in tr_files.values():
        try:
            if fp and os.path.exists(fp):
                os.remove(fp)
        except OSError:
            pass

    # MVP 3: 🎚 ਅਰੇਂਜ · ਵੀਡੀਓ ਸਟੂਡੀਓ (Arrange + Video Export)
    win._select_category("home")
    pump(app, 3)
    win.home_panel.cards["ਅਰੇਂਜ · ਗੀਤ ਤੇ video"].click()
    pump(app, 5)
    ar_panel = win.arrange_panel
    check(win.main_tabs.currentWidget() is ar_panel, "MVP Card 3 opens 🎚 ਅਰੇਂਜ · ਵੀਡੀਓ ਸਟੂਡੀਓ")
    import subprocess
    import arrange as ar_eng
    src_mp4 = TMP / "input_clip.mp4"
    subprocess.run([ar_eng.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=#182038:s=640x360:d=2.5",
                    "-i", str(src_wav), "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(src_mp4)], check=True)
    ar_panel.drop_files([str(src_mp4), str(src_wav)], None, 0.0)
    pump(app, 4)
    out_mp4 = TMP / "mvp_video_out.mp4"
    ar_panel.project.setdefault("video", {})["aspect"] = "9:16"
    ar_panel.project["title"] = "ਅੰਮ੍ਰਿਤ ਵਿਰਾਸਤ"
    ar_eng.export_video(ar_panel.project, str(out_mp4))
    check(out_mp4.exists() and out_mp4.stat().st_size > 5000,
          f"MVP 3 (Arrange Video Studio) end-to-end 9:16 MP4 video rendered ({out_mp4.stat().st_size // 1024} KB)")
    save_shot(win, app, "04_arrange_video_studio")

    # ═══════════════════════════════════════════════════════════════
    print("\n4. ਕਦਮ 4 ਜਾਂਚ — Console / Exception Zero-Error Audit")
    load_errs = [ln for ln in buf.getvalue().splitlines() if ln.startswith("[main]")]
    check(not ERRORS and not load_errs, f"zero uncaught Python/Qt errors (errors={len(ERRORS)}, load={len(load_errs)})")

    win.close()
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.1f}s")
    for b in BAD:
        print("   ❌", b)
    return 0 if not BAD else 1


if __name__ == "__main__":
    sys.exit(main())
