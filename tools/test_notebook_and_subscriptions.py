# -*- coding: utf-8 -*-
"""
test_notebook_and_subscriptions.py — Verification of NotebookLM fixes & Any-Subscription/Agent ModelPicker (2026-11-26)
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
sys.path.insert(0, str(_R / "tools"))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["AMRIT_UI_LANG"] = "pa"
TMP = Path(tempfile.mkdtemp(prefix="nb_sub_test_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(TMP / "cfg")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def main():
    t0 = time.time()
    app = QApplication.instance() or QApplication([])
    for fn_name in ("information", "warning", "critical", "question"):
        setattr(QMessageBox, fn_name, staticmethod(lambda *a, **k: QMessageBox.Ok))

    import model_hub as hub
    import virasat_notebook as vn
    import virasat_audio_overview as ao
    import virasat_video_overview as vo
    import fake_notebook as fnb
    from model_picker import ModelPicker, SubscriptionDialog
    from notebook_panel import NotebookPanel

    # ═══════════════════════════════════════════════════════════════
    print("\n1. NotebookLM fixes (real notebook + offline hosts + citations + exports)")
    p = NotebookPanel()
    p.resize(1100, 760)
    p.show()
    app.processEvents()

    # Auto-selects first notebook when notebooks exist on disk
    check(p.nb is not None and p.nb_list.count() > 0,
          f"auto-selects notebook on launch ({p.nb.name if p.nb else None})")

    # Open real notebook 'ਮੋਰਚਾ ਗੁਰੂ ਕਾ ਬਾਗ਼' and click EVERY single item in 🕘 Made (including video & audio)
    if (vn.NOTEBOOKS / "ਮੋਰਚਾ_ਗੁਰੂ_ਕਾ_ਬਾਗ਼" / "notebook.json").exists():
        p._open_notebook("ਮੋਰਚਾ ਗੁਰੂ ਕਾ ਬਾਗ਼")
        app.processEvents()
        made_count = p.made.count()
        failed_made = []
        media_exports_ok = True
        for i in range(made_count):
            it = p.made.item(i)
            txt = it.text()
            try:
                p._open_made(it)
                app.processEvents()
                if p.ex_fmt.count() == 0:
                    media_exports_ok = False
            except Exception as e:
                failed_made.append(f"{txt}: {e}")
        check(made_count >= 8 and not failed_made,
              f"all {made_count} real outputs in 🕘 Made open cleanly without QListWidgetItem crash")
        check(media_exports_ok, "⬇ Save… export formats populated for every output including Audio & Video")

    # Clickable citations in Studio text results (v_text)
    linked = p._linkify_cites("ਇਹ ਤੱਥ [S1 p.4] ਅਤੇ [S2 19:10] ਵਿੱਚ ਦਰਜ ਹੈ।")
    check("[[S1 p.4]](cite:S1 p.4)" in linked and "[[S2 19:10]](cite:S2 19:10)" in linked,
          "inline [S1 p.4] & [S2 19:10] citations converted to clickable links in Studio results")

    # Video & subtitle extensions supported in SOURCE_EXTS
    check({"mp4", "mov", "mkv", "webm", "vtt", "srt"}.issubset(p.SOURCE_EXTS),
          "SOURCE_EXTS accepts video (.mp4/.mov/.mkv/.webm) & subtitle (.vtt/.srt) files")

    # YouTube VTT language priority: Punjabi > Hindi > English
    picked = vn._pick_vtt([Path("yt.en.vtt"), Path("yt.hi.vtt"), Path("yt.pa.vtt")])
    check(picked is not None and picked.name == "yt.pa.vtt",
          f"_pick_vtt prefers Punjabi over English ({picked.name if picked else None})")

    # ask_hosts works cleanly offline (no crash!) in both Punjabi and English
    old_nbs = vn.NOTEBOOKS
    vn.NOTEBOOKS = TMP / "nbs"
    vn.NOTEBOOKS.mkdir(exist_ok=True)
    old_nar_a, old_nar_v = ao.Narrator, vo.Narrator
    ao.Narrator = fnb.FakeNarrator
    vo.Narrator = fnb.FakeNarrator
    try:
        nb = vn.Notebook("ਟੈਸਟ_ਨੋਟਬੁੱਕ", create=True)
        src = TMP / "s.txt"
        src.write_text(fnb.SAMPLE, encoding="utf-8")
        nb.add_source(str(src))
        res_pa = ao.ask_hosts(nb, "ਗ੍ਰਾਮੋਫ਼ੋਨ ਕਿਸ ਨੇ ਬਣਾਇਆ?", brain="offline", autoplay=False, lang="pa")
        res_en = ao.ask_hosts(nb, "Who invented the gramophone?", brain="offline", autoplay=False, lang="en")
        check(bool(res_pa.get("mp3") and os.path.exists(res_pa["mp3"]) and len(res_pa["turns"]) >= 2),
              f"ask_hosts works offline in Punjabi ({len(res_pa['turns'])} turns, {res_pa['seconds']} s)")
        check(bool(res_en.get("mp3") and os.path.exists(res_en["mp3"]) and res_en.get("lang") == "en"),
              f"ask_hosts works offline in English ({len(res_en['turns'])} turns, lang={res_en.get('lang')})")
        off_en = vo.offline_slides(nb, fmt="short", lang="en")
        check(off_en.get("lang") == "en" and len(off_en["slides"]) >= 3,
              f"offline_slides respects lang='en' ({len(off_en['slides'])} slides)")
    finally:
        vn.NOTEBOOKS = old_nbs
        ao.Narrator, vo.Narrator = old_nar_a, old_nar_v

    # ═══════════════════════════════════════════════════════════════
    print("\n2. ModelPicker — Any Subscription / Agent CLI / Model selection")
    tpl_ids = {t["conn"]["id"] for t in hub.TEMPLATES}
    check(set(hub.SUBSCRIPTION_IDS).issubset(tpl_ids),
          f"all {len(hub.SUBSCRIPTION_IDS)} subscription & CLI agent templates registered in model_hub")

    agents = hub.detect_agents()
    check(isinstance(agents, dict), f"detect_agents() ran cleanly (detected: {list(agents.keys())})")

    # Test _text_command with custom CLI agent script + explicit model selection + auto model stripping
    fake_cli = TMP / "fake_agent.py"
    fake_cli.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "prompt = sys.stdin.read().strip()\n"
        "print('AGENT_OK args=' + ' '.join(sys.argv[1:]) + ' prompt=' + prompt[:20])\n",
        encoding="utf-8",
    )
    os.chmod(fake_cli, 0o755)
    c_with_model = hub._normalise(hub._conn(
        "test_sub_cli", "Any Subscription CLI", "command", ["text"],
        model="claude-opus-4-6", local=False, command=f"{sys.executable} {fake_cli} --model {{model}}"
    ))
    c_auto_model = hub._normalise(hub._conn(
        "test_sub_auto", "Any Subscription Auto", "command", ["text"],
        model="auto", local=False, command=f"{sys.executable} {fake_cli} --model {{model}}"
    ))
    cfg = hub.load()
    cfg["connections"] = [c_with_model, c_auto_model]
    hub.save(cfg)

    out1 = hub.ask("Hello agent", only="test_sub_cli", verbose=False)
    out2 = hub.ask("Hello default", only="test_sub_auto", verbose=False)
    check(out1 and "--model claude-opus-4-6" in out1, f"CLI agent passes chosen model cleanly: {out1}")
    check(out2 and "--model" not in out2 and "AGENT_OK" in out2, f"CLI agent strips --model when 'auto': {out2}")

    # Test SubscriptionDialog + ModelPicker ➕ button + NotebookPanel brain sync
    mp = ModelPicker("notebook", "text")
    check(hasattr(mp, "add_b") and mp.add_b.text() == "➕", "ModelPicker has ➕ Any Subscription / Agent button")
    dlg = SubscriptionDialog("text")
    idx_custom = dlg.preset.findData("any_agent_cmd")
    dlg.preset.setCurrentIndex(idx_custom)
    dlg.f_name.setText("My Subscription Agent")
    dlg.f_cmd.setText(f"{sys.executable} {fake_cli} --model {{model}}")
    dlg.f_model.setCurrentText("gpt-5.4")
    dlg._save()
    check(bool(dlg.created_id), f"SubscriptionDialog saves new subscription agent ({dlg.created_id})")
    mp.refresh()
    ids_in_picker = [mp.box.itemData(i) for i in range(mp.box.count())]
    check(dlg.created_id in ids_in_picker, "newly added subscription agent immediately appears in ModelPicker")

    # NotebookPanel brain sync: if user was in no-AI mode and picks a subscription model, switch brain to 'my models'
    p.model_pick.refresh()
    p.brain.setCurrentIndex(2)  # no AI
    p.model_pick.box.setCurrentIndex(p.model_pick.box.findData(dlg.created_id))
    app.processEvents()
    check(p.brain.currentIndex() == 0, "picking a subscription/agent in ModelPicker activates 'my models' in Notebook")

    p.close()
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.1f}s")
    for b in BAD:
        print("   ❌", b)
    return 0 if not BAD else 1


if __name__ == "__main__":
    sys.exit(main())
