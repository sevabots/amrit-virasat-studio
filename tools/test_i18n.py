# -*- coding: utf-8 -*-
"""
test_i18n.py — 🌐 Punjabi / English screen language (2026-11-22)

  1. the rules: English already written next to the Punjabi, f-string patterns, numbers, composite texts
  2. Punjabi (the default): the Studio is exactly as before — not one text changed
  3. English (in a second process): the real Studio window opened in English — every main tab name, every
     workspace button, the Home screen; code that finds tabs by their Punjabi title still works; and how much
     of all visible text is English, with the texts still waiting for tools/i18n_fill.py
"""
from __future__ import annotations

import os as _os_sur, tempfile as _tf_sur  # noqa: E401
_os_sur.environ.setdefault("AMRIT_SUR_FILE", _os_sur.path.join(_tf_sur.gettempdir(), f"amrit_test_sur_{_os_sur.getpid()}.json"))  # tests never change your Sa
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("AMRIT_STATE", tempfile.mkdtemp(prefix="i18n_state_"))
G = re.compile(r"[਀-੿]")
OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


def visible_texts(root, i18n):
    from PySide6.QtWidgets import QWidget, QLabel, QAbstractButton, QGroupBox, QTabWidget, QComboBox
    out = []
    for w in [root] + root.findChildren(QWidget):
        try:
            if not w.isVisible():
                continue
            if isinstance(w, (QLabel, QAbstractButton)):
                s = i18n.shown(w, "text")
                if s and s.strip():
                    out.append(("text", type(w).__name__, s))
            elif isinstance(w, QGroupBox):
                out.append(("title", "QGroupBox", i18n.shown(w, "title")))
            elif isinstance(w, QTabWidget):
                for i in range(w.count()):
                    if w.isTabVisible(i):
                        out.append(("tab", "QTabWidget", i18n.shown(w, "tabText", i)))
            elif isinstance(w, QComboBox):
                out.append(("combo", "QComboBox", i18n.shown(w, "currentText")))
            tip = w.toolTip()
            if tip:
                out.append(("tip", type(w).__name__, tip))
        except RuntimeError:
            pass
    return out


def english_run():
    """The real window in English (runs in its own process: the translation hooks are global)."""
    os.environ["AMRIT_UI_LANG"] = "en"
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([])
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
    import i18n
    import main_v5
    w = main_v5.AmritStudio()
    w.resize(1500, 950)
    w.show()
    for _ in range(20):
        app.processEvents()
    tabs = w.main_tabs
    titles = [i18n.shown(tabs, "tabText", i) for i in range(tabs.count())]
    pa_titles = [tabs.tabText(i) for i in range(tabs.count())]
    res = {"titles": titles, "pa_titles": pa_titles}
    res["cat_buttons"] = [i18n.shown(b, "text") for b in getattr(w, "_cat_buttons", {}).values()] if hasattr(w, "_cat_buttons") else []
    # category switching uses the Punjabi titles inside: it must still work
    try:
        w._select_category("beat", switch_tab=True)
        for _ in range(5):
            app.processEvents()
        vis = [i18n.shown(tabs, "tabText", i) for i in range(tabs.count()) if tabs.isTabVisible(i)]
        res["beat_visible"] = vis
    except Exception as e:
        res["beat_visible"] = [f"ERROR {e}"]
    try:
        hp = w.home_panel
        res["home_go"] = bool(hp.go(main_v5.ARRANGE_TITLE))
        for _ in range(5):
            app.processEvents()
        res["after_go"] = i18n.shown(tabs, "tabText", tabs.currentIndex())
    except Exception as e:
        res["home_go"], res["after_go"] = False, f"ERROR {e}"
    w._select_category("all", switch_tab=False)
    every = []
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i)
        for _ in range(4):
            app.processEvents()
        every += visible_texts(tabs.widget(i), i18n)
    try:
        tabs.setCurrentWidget(w.home_panel)
        for _ in range(4):
            app.processEvents()
        res["home"] = visible_texts(w.home_panel, i18n)
        res["lang_box"] = i18n.shown(w.home_panel.lang_box, "currentText") if w.home_panel.lang_box else None
    except Exception as e:
        res["home"] = []
        res["lang_box"] = f"ERROR {e}"
    seen = {}
    for kind, cls, s in every:
        seen.setdefault(s, kind)
    res["all"] = len(seen)
    res["pa_left"] = [s for s in seen if G.search(re.sub(r"<[^>]+>", "", s))]
    res["title"] = i18n.shown(w, "windowTitle") if False else w.windowTitle()
    i18n.save_missing()
    res["missing_file"] = i18n.missing_file().exists()
    print("JSON:" + json.dumps(res, ensure_ascii=False))
    w.close()
    sys.stdout.flush()  # os._exit skips the flush: piped to the parent test, the JSON line was lost
    os._exit(0)


def main():
    t0 = time.time()
    sys.path.insert(0, str(_R / "studio"))
    import i18n

    print("\n1. Rules")
    ep = i18n.english_part
    cases = [("💾 ਸੰਭਾਲੋ · Save project", "💾 Save project"), ("ਸੰਭਾਲੋ · save", "Save"), ("✂️ ਚੁਣਿਆ ਰੱਖੋ (Trim)", "✂️ Trim"),
             ("<b>🔍 ਜਾਂਚ · Check</b>", "<b>🔍 Check</b>"), ("ਪੰਜਾਬੀ ਸਤਰ\nEnglish line", "English line"),
             ("ਪੈਰਾ ਪੰਜਾਬੀ\n\nThe same in English.", "The same in English."), ("{} ਨਤੀਜੇ · results", "{} results"),
             ("ਸਿਰਫ਼ ਪੰਜਾਬੀ", None), ("24-bit wav — ਅਸਲ ਫਾਈਲ ਨਹੀਂ ਬਦਲਦੀ", None), ("String 2 · Sa1 (ਜੋੜੀ ਤਾਰ 2)", None),
             ("ਮੁਸ਼ਕਲ: ਦਰਮਿਆਨੀ · medium", None), ("{} ਮਾਤਰਾ ਚੱਕਰ ({} Matra Cycle)", None)]
    bad = [(s, ep(s), want) for s, want in cases if ep(s) != want]
    check(not bad, f"{len(cases)} rule cases (English already present is used; an explanation after '—' or a half "
                   f"translation is not)" + (f" — wrong: {bad}" if bad else ""))
    os.environ["AMRIT_UI_LANG"] = "en"
    i18n._LANG = "en"
    cat = i18n.catalog()
    cat.strings["ਫ਼ਾਈਲ ਸੰਭਾਲੀ"] = "File saved"
    cat.strings["✅ {#} ਫ਼ਾਈਲਾਂ ਪਾਈਆਂ"] = "✅ {#} files added"
    cat.patterns.append((i18n.compile_pattern("📂 {} ਖੋਲ੍ਹਿਆ"), "📂 opened {}"))
    cat._cache.clear()
    check(i18n.t("ਫ਼ਾਈਲ ਸੰਭਾਲੀ") == "File saved" and i18n.t("✅ 12 ਫ਼ਾਈਲਾਂ ਪਾਈਆਂ") == "✅ 12 files added"
          and i18n.t("📂 song.wav ਖੋਲ੍ਹਿਆ") == "📂 opened song.wav", "exact text, a number inside, an f-string pattern")
    check(i18n.t("ਨਤੀਜਾ: ਫ਼ਾਈਲ ਸੰਭਾਲੀ") == "ਨਤੀਜਾ: ਫ਼ਾਈਲ ਸੰਭਾਲੀ" and i18n.t("→ ਫ਼ਾਈਲ ਸੰਭਾਲੀ") == "→ File saved",
          "a composite text is translated only when every piece is known")
    check(i18n.t("English only") == "English only" and i18n.t(None) is None and i18n.t("🌐 ਪੰਜਾਬੀ") == "🌐 ਪੰਜਾਬੀ",
          "English stays, non-text is safe, a language's own name is never translated")
    check(i18n.original("File saved") == "ਫ਼ਾਈਲ ਸੰਭਾਲੀ", "the program can read back its own Punjabi text")
    # 2026-11-27: the sidebar button '🎚 ਮੁਰੰਮਤ · Restore' shows '🎚 Restore', the same as the English-named tab;
    # the tab's name must still read back as '🎚 Restore', or finding the tab by name fails (Restore/Cinema lost)
    i18n.t("🎚 Restore")
    shown = i18n.t("🎚 ਮੁਰੰਮਤ · Restore")
    check(shown == "🎚 Restore" and i18n.original("🎚 Restore") == "🎚 Restore",
          "an English name the program wrote reads back as itself, even when a Punjabi label translates to it")
    i18n.t("ਇਹ ਲਿਖਤ ਹਾਲੇ ਕਿਤੇ ਨਹੀਂ 7")
    i18n.save_missing()
    m = json.loads(i18n.missing_file().read_text(encoding="utf-8"))
    check("ਇਹ ਲਿਖਤ ਹਾਲੇ ਕਿਤੇ ਨਹੀਂ {#}" in m, "a text shown untranslated is remembered (numbers as {#}) for tools/i18n_fill.py")
    os.environ["AMRIT_UI_LANG"] = "pa"
    i18n._LANG = "pa"
    check(i18n.t("ਫ਼ਾਈਲ ਸੰਭਾਲੀ") == "ਫ਼ਾਈਲ ਸੰਭਾਲੀ", "in Punjabi t() changes nothing")
    i18n.set_lang("en")
    check(i18n.saved_lang() == "en" and json.loads(i18n.settings_file().read_text())["lang"] == "en", "the choice is saved")
    i18n.set_lang("pa")

    data = json.loads(i18n.EN_FILE.read_text(encoding="utf-8"))
    import importlib.util
    spec = importlib.util.spec_from_file_location("i18n_fill", str(_R / "tools" / "i18n_fill.py"))
    fill = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fill)
    bad_entries = [k for sect in ("strings", "patterns") for k, v in data[sect].items() if v and not fill.ok(k, v)]
    check(not bad_entries, f"every filled entry in i18n/en.json keeps its gaps, tags and leading emoji ({len(bad_entries)} bad)"
          + (f": {bad_entries[:3]}" if bad_entries else ""))
    check(fill.ok("✅ {} ਫ਼ਾਈਲਾਂ", "✅ {} files") and not fill.ok("✅ {} ਫ਼ਾਈਲਾਂ", "✅ files")
          and not fill.ok("<b>ਹਾਂ</b>", "yes") and not fill.ok("ਹਾਂ", "ਹਾਂ yes"),
          "the fill tool refuses an answer that loses a gap or a tag, or still has Gurmukhi")
    # the fill tool end to end, with a stand-in model (no network): a good answer, a lost gap, Gurmukhi left
    import shutil
    tmp_cat = Path(os.environ["AMRIT_STATE"]) / "en_test.json"
    tmp_cat.write_text(json.dumps({"strings": {"ਫ਼ਾਈਲ ਖੋਲ੍ਹੋ": None, "ਹਾਂ ਜੀ": None},
                                   "patterns": {"✅ {} ਫ਼ਾਈਲਾਂ ਪਾਈਆਂ": None}}, ensure_ascii=False), encoding="utf-8")
    try:
        i18n.missing_file().unlink()
    except OSError:
        pass
    sys.path.insert(0, str(_R / "engines" / "brain"))
    import model_hub
    asked = []

    def fake_ask_json(prompt, **k):
        asked.append(prompt)
        req = json.loads(prompt.split("\n\n", 1)[1])
        ans = {}
        for key, src in req.items():
            ans[key] = {"ਫ਼ਾਈਲ ਖੋਲ੍ਹੋ": "Open file", "ਹਾਂ ਜੀ": "ਹਾਂ yes", "✅ {} ਫ਼ਾਈਲਾਂ ਪਾਈਆਂ": "✅ files added"}[src]
        return ans
    old_file, old_ask = i18n.EN_FILE, model_hub.ask_json
    i18n.EN_FILE, model_hub.ask_json = tmp_cat, fake_ask_json
    sys.argv = ["i18n_fill.py"]
    try:
        fill.main()
    finally:
        i18n.EN_FILE, model_hub.ask_json = old_file, old_ask
    got = json.loads(tmp_cat.read_text(encoding="utf-8"))
    check(len(asked) == 1 and got["strings"]["ਫ਼ਾਈਲ ਖੋਲ੍ਹੋ"] == "Open file" and got["strings"]["ਹਾਂ ਜੀ"] is None
          and got["patterns"]["✅ {} ਫ਼ਾਈਲਾਂ ਪਾਈਆਂ"] is None,
          "i18n_fill.py with a stand-in model: the good answer kept; the one with Gurmukhi left and the one that lost "
          "its {} gap refused (tried again next time)")
    done = sum(1 for s in ("strings", "patterns") for v in data[s].values() if v)
    total = sum(len(data[s]) for s in ("strings", "patterns"))
    print(f"  ℹ️ catalogue: {done}/{total} texts have English ({100 * done // max(1, total)} %)")

    print("\n2. Punjabi (default): nothing changes")
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton
    app = QApplication.instance() or QApplication([])
    check(i18n.install(app) is False and not i18n._INSTALLED, "install() does nothing in Punjabi")
    lab = QLabel("ਸੰਭਾਲੋ · Save")
    lab.setText("ਫ਼ਾਈਲ ਸੰਭਾਲੀ")
    check(lab.text() == "ਫ਼ਾਈਲ ਸੰਭਾਲੀ" and QPushButton("💾 ਸੰਭਾਲੋ · Save").text() == "💾 ਸੰਭਾਲੋ · Save", "texts stay exactly as written")

    print("\n3. English: the real Studio window")
    env = dict(os.environ, AMRIT_UI_LANG="en")
    r = subprocess.run([sys.executable, __file__, "--en"], capture_output=True, text=True, env=env, timeout=600)
    line = next((l for l in r.stdout.splitlines() if l.startswith("JSON:")), None)
    if not line:
        check(False, "the window opens in English\n" + r.stdout[-1500:] + r.stderr[-2500:])
    else:
        res = json.loads(line[5:])
        pa_tabs = [t for t in res["titles"] if G.search(t)]
        check(not pa_tabs and len(res["titles"]) > 15, f"all {len(res['titles'])} main tab names in English" + (f" — left: {pa_tabs}" if pa_tabs else "")
              + f" (e.g. {', '.join(res['titles'][:6])})")
        check(any(G.search(t) for t in res["pa_titles"]), "…while the program still reads its own Punjabi titles (tab finding keeps working)")
        bv = res["beat_visible"]
        check(bv and not str(bv[0]).startswith("ERROR") and "🎚 Arrange" in bv, f"workspace groups still show the right tabs: {bv}")
        check(res["home_go"] and res["after_go"] == "🎚 Arrange", f"Home opens a tab by its Punjabi title → '{res['after_go']}'")
        TAGS = re.compile(r"<[^>]+>")
        home_pa = sorted({s for _, _, s in res["home"] if G.search(TAGS.sub("", s))})
        check(len(home_pa) <= 2, f"Home screen in English ({len(home_pa)} Punjabi texts left)" + (f": {home_pa[:5]}" if home_pa else ""))
        check(res["lang_box"] == "🌐 English", "the language box on Home shows 🌐 English")
        n_all, left = res["all"], res["pa_left"]
        pct = 100 * (n_all - len(left)) // max(1, n_all)
        print(f"  ℹ️ all tabs: {n_all} different visible texts, {n_all - len(left)} in English ({pct} %), {len(left)} still Punjabi "
              f"(they go to tools/i18n_fill.py). A few: " + " | ".join(x[:40].replace("\n", " ") for x in left[:8]))
        check(pct >= 40, f"at least 40 % of all visible text is English before any model is used ({pct} %)")
        check(res["missing_file"], "texts shown untranslated were written to i18n_missing.json")
    print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
    for b in BAD:
        print("   ❌", b[:300])
    sys.stdout.flush()
    os._exit(1 if BAD else 0)


if __name__ == "__main__":
    if "--en" in sys.argv:
        sys.path.insert(0, str(_R / "studio"))
        english_run()
    else:
        main()
