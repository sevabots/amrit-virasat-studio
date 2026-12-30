# -*- coding: utf-8 -*-
"""
i18n.py — 🌐 ਸਕ੍ਰੀਨ ਦੀ ਭਾਸ਼ਾ: ਪੰਜਾਬੀ ਜਾਂ English (2026-11-22)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
The Studio's screens were written with Punjabi (and often English) text directly in the code — about 2,000
strings in 27 files. Rewriting every call would touch thousands of lines, so the translation is applied where
text reaches the screen:

  • ਪੰਜਾਬੀ ("pa", the default): nothing changes — the Studio looks exactly as before.
  • English ("en"): every text set on a widget (labels, buttons, tooltips, tab names, list items, placeholders,
    window titles, message boxes) passes through t():
        1. the exact string in i18n/en.json
        2. a pattern: f-strings and numbers ("✅ 3 ਫ਼ਾਈਲਾਂ" → "✅ {#} ਫ਼ਾਈਲਾਂ" → "✅ 3 files")
        3. a string that already carries its English ("ਸੰਭਾਲੋ · Save", or a Punjabi line + an English line)
           → the English part
        4. otherwise it stays Punjabi and is remembered in ~/.amrit_virasat/i18n_missing.json, so
           tools/i18n_fill.py can translate it next time (with your own model — Gemini, Claude, Ollama …)
    Texts given in widget constructors are caught when the widget is first shown (Qt's Polish event).

The choice is kept in ~/.amrit_virasat/ui.json; AMRIT_UI_LANG overrides it (tests). A change takes effect after
a restart (the Studio offers to restart). What the AI writes (summaries, scripts, audiobooks) keeps its own
language choice on each screen; prompts to AI models are not translated.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
from pathlib import Path

LANGS = {"pa": "ਪੰਜਾਬੀ", "en": "English"}
_G = re.compile(r"[਀-੿]")
_LATIN = re.compile(r"[A-Za-z]{2,}")
_NUM = re.compile(r"(?<![A-Za-z਀-੿{])[-+]?\d+(?:[.,:]\d+)*")
_ROOT = Path(__file__).resolve().parent.parent
EN_FILE = _ROOT / "i18n" / "en.json"
_lock = threading.Lock()


def _state_dir() -> Path:
    return Path(os.environ.get("AMRIT_STATE") or (Path.home() / ".amrit_virasat"))


def settings_file() -> Path:
    return _state_dir() / "ui.json"


def missing_file() -> Path:
    return _state_dir() / "i18n_missing.json"


def saved_lang() -> str:
    try:
        v = json.loads(settings_file().read_text(encoding="utf-8")).get("lang", "pa")
    except Exception:
        v = "pa"
    return v if v in LANGS else "pa"


def current() -> str:
    v = os.environ.get("AMRIT_UI_LANG") or saved_lang()
    return v if v in LANGS else "pa"


def set_lang(lang: str) -> None:
    if lang not in LANGS:
        raise ValueError(lang)
    f = settings_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d["lang"] = lang
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


# ═════════════════════════════════════════════════════════════════════════════
#  ਅਨੁਵਾਦ
# ═════════════════════════════════════════════════════════════════════════════
class Catalog:
    """en.json: {"strings": {punjabi: english}, "patterns": {template with {} / {#}: english}}"""

    def __init__(self, path: Path = EN_FILE):
        self.path = Path(path)
        self.strings: dict = {}
        self.patterns: list = []      # (regex, english template, kinds)
        self.missing: dict = {}
        self._dirty_missing = False
        self.load()

    def load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            d = {}
        self.strings = {k: v for k, v in (d.get("strings") or {}).items() if v}
        self.patterns = []
        for k, v in (d.get("patterns") or {}).items():
            if v:
                rx = compile_pattern(k)
                if rx is not None:
                    self.patterns.append((rx, v))
        self.patterns.sort(key=lambda p: -len(p[0].pattern))
        self._cache = {}

    def lookup(self, s: str):
        r = self._lookup(s)
        if r is None:                            # '⚠️ ਸਭ ਤੋਂ ਸਾਫ਼ ਵੰਡ' → '⚠️ ' + the known text
            m = re.match(r"^([^\w\u0A00-\u0A7F{<]+)(.+)$", s, re.S)
            if m and _G.search(m.group(2)):
                r2 = self._lookup(m.group(2))
                if r2 is not None:
                    return m.group(1) + r2
        return r

    def _lookup(self, s: str):
        if s in self.strings:
            return self.strings[s]
        st = s.strip()
        if st != s and st in self.strings:
            return s[: len(s) - len(s.lstrip())] + self.strings[st] + s[len(s.rstrip()):]
        key, nums = number_key(s)
        if nums and key in self.strings:
            return fill_numbers(self.strings[key], nums)
        for rx, en in self.patterns:
            m = rx.fullmatch(s)
            if m:
                vals = [t(g) if g else g for g in m.groups()]
                return fill_template(en, vals)
        return None


def compile_pattern(tpl: str):
    """'✅ {} clip(s) ਪਾਏ' → regex with one group per {} (and per {#} = a number)."""
    parts = re.split(r"(\{\}|\{#\})", tpl)
    if len(parts) == 1:
        return None
    rx = ""
    for p in parts:
        if p == "{}":
            rx += "(.*?)"
        elif p == "{#}":
            rx += r"([-+]?\d+(?:[.,:]\d+)*)"
        else:
            rx += re.escape(p)
    try:
        return re.compile(rx, re.S)
    except re.error:
        return None


def fill_template(en: str, vals: list) -> str:
    it = iter(vals)
    return re.sub(r"\{\}|\{#\}", lambda m: str(next(it, "")), en)


def number_key(s: str):
    nums = _NUM.findall(s)
    return (_NUM.sub("{#}", s), nums) if nums else (s, [])


def fill_numbers(en: str, nums: list) -> str:
    it = iter(nums)
    return re.sub(r"\{#\}", lambda m: next(it, ""), en)


_TAG = re.compile(r"(<[^>]+>)")
_LEAD = re.compile(r"^[^\w\u0A00-\u0A7F{]*")
KEEP = {"🌐 ਪੰਜਾਬੀ"}          # shown as is in every language (a language's own name)


def _tags(s: str) -> list:
    return sorted(x for x in _TAG.findall(s) if x.lower() not in ("<br>", "<br/>", "<br />"))


def _holes(s: str) -> int:
    return s.count("{}") + s.count("{#}")


def english_part(s: str):
    r = _english_part(s)
    if r and _G.search(s.lstrip()[:1] or "") is not None or (r and re.match(r"^[^A-Za-z\u0A00-\u0A7F]*[\u0A00-\u0A7F]", s)):
        m = re.search(r"[A-Za-z]", _TAG.sub(lambda x: "\0" * len(x.group()), r))
        if m and r[m.start()].islower() and not r.lstrip().startswith(("·", "{")):
            r = r[:m.start()] + r[m.start()].upper() + r[m.start() + 1:]   # 'ਸੰਭਾਲੋ · save' → 'Save'
    return r


def _english_part(s: str):
    """The English already written next to the Punjabi, or None.
    'ਸੰਭਾਲੋ · Save' → 'Save'; '💾 ਸੰਭਾਲੋ · Save project' → '💾 Save project'; 'ਸੰਭਾਲੋ (Save)' → 'Save';
    '<b>🔍 ਜਾਂਚ · Check</b>' → '<b>🔍 Check</b>'; a Punjabi line + an English line → the English line.
    Only ' · ' counts as 'this is the same in English' (an em dash usually starts an explanation)."""
    if "<br>" in s:                              # Punjabi<br>English
        pieces = s.split("<br>")
        en_p = []
        for x in pieces:
            if not _G.search(x) and _LATIN.search(_TAG.sub("", x)):
                en_p.append(x)
            elif _G.search(x):
                e = _english_part(x) if "·" in x else None      # a piece that carries its own English
                if e:
                    en_p.append(e)
        if en_p and any(_G.search(x) for x in pieces):
            res = "<br>".join(en_p)
            if _holes(res) == _holes(s) and _tags(res) == _tags(s):
                return res
    if "<" in s and _TAG.search(s):
        out = []
        for seg in _TAG.split(s):
            if not seg or _TAG.fullmatch(seg) or not _G.search(seg):
                out.append(seg)
                continue
            e = _english_part(seg)
            if e is None:
                return None
            out.append(e)
        return "".join(out)
    if "\n" in s:
        blocks = re.split(r"\n\s*\n", s)
        if len(blocks) > 1:                      # a Punjabi paragraph, then the same in English
            pa_b = [x for x in blocks if _G.search(x)]
            en_b = [x for x in blocks if not _G.search(x) and _LATIN.search(x)]
            if pa_b and len(en_b) >= len(pa_b) and all(not _G.search(x) or x in pa_b for x in blocks):
                res = "\n\n".join(en_b)
                if _holes(res) == _holes(s):
                    return res
        lines = s.split("\n")
        kinds = ["p" if _G.search(x) else ("e" if _LATIN.search(x) else "-") for x in lines]
        ks = "".join(k for k in kinds if k != "-")
        if re.fullmatch(r"p+e+", ks):            # Punjabi lines, then the same in English
            res = "\n".join(x for x, k in zip(lines, kinds) if k == "e")
            lead = _LEAD.match(lines[0]).group(0).strip()
            if lead and not res.lstrip().startswith(lead):
                res = lead + " " + res.lstrip()
            if _holes(res) == _holes(s):
                return res
        out = []
        for x in lines:                          # otherwise every Punjabi line must carry its own English
            if not _G.search(x):
                out.append(x)
                continue
            e = english_part(x)
            if e is None:
                return None
            out.append(e)
        res = "\n".join(out)
        return res if _holes(res) == _holes(s) else None
    sep = " · "
    if sep in s:
        parts = s.split(sep)
        eng = [p for p in parts if _LATIN.search(p) and not _G.search(p)]
        pa = [p for p in parts if _G.search(p)]
        mixed = [p for p in pa if _LATIN.search(re.sub(r"\([^()]*\)", "", p)) or re.search(r"\d", p)]
        colon = any(":" in p for p in pa) and not any(":" in p for p in eng)
        if eng and pa and not mixed and not colon:
            lead = _LEAD.match(parts[0]).group(0) if _G.search(parts[0]) else ""
            body = sep.join(eng).strip()
            gaps = re.match(r"^\s*((?:\{#?\}\s*)+)", parts[0])
            if gaps and _holes(body) < _holes(s) and not body.startswith("{"):
                body = gaps.group(1) + body
            if lead.strip() and not body.startswith(lead.strip()):
                body = lead.lstrip() + body
            body = (s[: len(s) - len(s.lstrip())]) + body
            if parts[0] == "":
                body = sep + body.lstrip()
            if _holes(body) == _holes(s):
                return body
        return None
    if s.count("(") == 1 and s.count(")") == 1:                                 # 'ਸੰਭਾਲੋ (Save)'
        m = re.fullmatch(r"([^()]*?)\s*\(([^()]*[A-Za-z]{2,}[^()]*)\)\s*", s, re.S)
        if m and _G.search(m.group(1)) and not _G.search(m.group(2)) and not _LATIN.search(m.group(1)) \
                and "." not in m.group(2) and "_" not in m.group(2) and len(m.group(1).split()) <= 4:
            lead = _LEAD.match(m.group(1)).group(0)
            res = (lead + m.group(2)).strip()
            if _holes(res) == _holes(s):
                return res
    return None


_CAT = None
_LANG = None


def catalog() -> Catalog:
    global _CAT
    if _CAT is None:
        _CAT = Catalog()
    return _CAT


def t(s):
    """The text in the screen language. Always safe: a non-string or a text without Gurmukhi comes back as is."""
    if not isinstance(s, str) or not s or (_LANG or current()) != "en":
        return s
    if not _G.search(s) or s in KEEP:
        if len(_PLAIN) < 20000:
            _PLAIN.add(s)                        # the program wrote this itself: reading it back must give it back
        return s
    cat = catalog()
    c = cat._cache.get(s)
    if c is not None:
        return c
    r = cat.lookup(s)
    if r is None:
        r = english_part(s)
    if r is None:
        r, unknown = _compose(s)
        if r is None:
            for u in (unknown or [s]):
                _remember(u)
            r = s
    if len(cat._cache) < 20000:
        cat._cache[s] = r
    if r is not s and r != s:
        REV.setdefault(r, s)
    return r


_RAW: dict = {}          # the unwrapped Qt getters (what is really on screen) — for tests
REV: dict = {}           # English shown → the Punjabi the program wrote (so code that reads a text back still works)
_PLAIN: set = set()      # texts the program wrote in English itself ('🎚 Restore' tab). A Punjabi label whose English
#                          is the same ('🎚 ਮੁਰੰਮਤ · Restore' → '🎚 Restore') must not turn the tab's name into Punjabi
#                          on read-back, or code that finds a tab by its name stops finding it (2026-11-27)
_SPLIT_DASH = re.compile(r"(\s+—\s+|\n)")
_SPLIT_STRONG = re.compile(r"(\s*(?:→|—|:|\n|\|)\s*)")
_SPLIT = re.compile(r"(\s*(?:→|—|·|:|\n|\|)\s*)")


def _piece(core: str):
    cat = catalog()
    return cat.lookup(core) or english_part(core)


def _compose(s: str):
    """A text made of known pieces → each piece translated: HTML text between tags, or parts around
    → — · : | and line breaks ('→ 🎚 ਅਰੇਂਜ', '<div>ਆਵਾਜ਼ ਬਚਾਓ</div><div>…</div>').
    → (translation or None, [pieces still unknown])"""
    if "<" in s and _TAG.search(s):
        out, unknown = [], []
        for seg in _TAG.split(s):
            if not seg or _TAG.fullmatch(seg) or not _G.search(seg):
                out.append(seg)
                continue
            core = seg.strip()
            r = _piece(core)
            if r is None:
                r2, u2 = _compose(core)
                if r2 is None:
                    unknown += u2 or [core]
                    continue
                r = r2
            out.append(seg.replace(core, r))
        return ("".join(out), []) if not unknown else (None, unknown)
    best_unknown = None
    for rx in (_SPLIT_DASH, _SPLIT_STRONG, _SPLIT):   # first — and lines, then → : |, then also ·
        pieces = rx.split(s)
        if len(pieces) < 3:
            continue
        out, unknown = [], []
        for p in pieces:
            if not _G.search(p) or rx.fullmatch(p):
                out.append(p)
                continue
            core = p.strip()
            r = _piece(core)
            if r is None:
                unknown.append(core)
                continue
            out.append(p.replace(core, r))
        if not unknown:
            return "".join(out), []
        if best_unknown is None or len(unknown) < len(best_unknown):
            best_unknown = unknown
    return None, best_unknown or [s.strip()]


def original(s):
    """The text as the program wrote it (Punjabi), for a text read back from a widget."""
    if not isinstance(s, str) or s in _PLAIN:
        return s
    return REV.get(s, s)


def shown(widget, name="text", *a):
    """What the screen really shows (for tests): the Qt getter without the read-back mapping."""
    for cls in type(widget).__mro__:
        f = _RAW.get((cls.__name__, name))
        if f:
            return f(widget, *a)
    return getattr(widget, name)(*a)


def _remember(s: str):
    cat = catalog()
    key = number_key(s)[0]
    if key in cat.missing or len(cat.missing) > 5000:
        return
    cat.missing[key] = 1
    cat._dirty_missing = True


def save_missing():
    """Write what was shown untranslated (merged with earlier runs)."""
    cat = _CAT
    if cat is None or not cat._dirty_missing:
        return
    f = missing_file()
    with _lock:
        try:
            old = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            old = {}
        for k in cat.missing:
            old[k] = old.get(k, 0) + 1
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
        cat._dirty_missing = False


# ═════════════════════════════════════════════════════════════════════════════
#  Qt ਵਿੱਚ ਲਾਗੂ ਕਰਨਾ
# ═════════════════════════════════════════════════════════════════════════════
_INSTALLED = False


def _wrap(cls, name, argpos=(0,), kw=()):
    orig = getattr(cls, name, None)
    if orig is None or getattr(orig, "_i18n", False):
        return

    def f(self, *a, **k):
        if a:
            a = list(a)
            for i in argpos:
                if i < len(a) and isinstance(a[i], str):
                    a[i] = t(a[i])
                elif i < len(a) and isinstance(a[i], (list, tuple)) and name == "addItems":
                    a[i] = [t(x) for x in a[i]]
        for key in kw:
            if isinstance(k.get(key), str):
                k[key] = t(k[key])
        return orig(self, *a, **k)
    f._i18n = True
    f.__name__ = name
    setattr(cls, name, f)


def _wrap_static(cls, name, argpos):
    orig = getattr(cls, name, None)
    if orig is None or getattr(orig, "_i18n", False):
        return

    def f(*a, **k):
        a = [t(x) if i in argpos and isinstance(x, str) else x for i, x in enumerate(a)]
        return orig(*a, **k)
    f._i18n = True
    setattr(cls, name, staticmethod(f))


def translate_widget(w) -> None:
    """Translate texts a widget already has (set in its constructor, before install could see them)."""
    from PySide6.QtWidgets import (QLabel, QAbstractButton, QGroupBox, QLineEdit, QTextEdit, QPlainTextEdit,
                                   QTabWidget, QComboBox, QListWidget, QToolBox, QMenu, QDockWidget)
    try:
        tip = w.toolTip()
        if tip and _G.search(tip):
            w.setToolTip(tip)
        if w.isWindow() and _G.search(w.windowTitle() or ""):
            w.setWindowTitle(w.windowTitle())
        if isinstance(w, (QLabel, QAbstractButton)):
            s = w.text()
            if s and _G.search(s):
                w.setText(s)
        elif isinstance(w, QGroupBox):
            if _G.search(w.title() or ""):
                w.setTitle(w.title())
        elif isinstance(w, (QLineEdit, QTextEdit, QPlainTextEdit)):
            ph = w.placeholderText()
            if ph and _G.search(ph):
                w.setPlaceholderText(ph)
        elif isinstance(w, QTabWidget):
            for i in range(w.count()):
                s = w.tabText(i)
                if _G.search(s):
                    w.setTabText(i, s)
                tt = w.tabToolTip(i)
                if tt and _G.search(tt):
                    w.setTabToolTip(i, tt)
        elif isinstance(w, QComboBox):
            for i in range(w.count()):
                s = w.itemText(i)
                if _G.search(s):
                    w.setItemText(i, t(s))
        elif isinstance(w, QListWidget):
            for i in range(w.count()):
                it = w.item(i)
                if _G.search(it.text()):
                    it.setText(t(it.text()))
                if it.toolTip() and _G.search(it.toolTip()):
                    it.setToolTip(t(it.toolTip()))
        elif isinstance(w, QToolBox):
            for i in range(w.count()):
                if _G.search(w.itemText(i)):
                    w.setItemText(i, t(w.itemText(i)))
        elif isinstance(w, QMenu):
            for act in w.actions():
                if _G.search(act.text() or ""):
                    act.setText(t(act.text()))
        elif isinstance(w, QDockWidget):
            pass
    except RuntimeError:
        pass                                     # ਵਿਜੇਟ ਮਿਟ ਚੁੱਕਾ


def translate_tree(root) -> None:
    from PySide6.QtWidgets import QWidget
    translate_widget(root)
    for w in root.findChildren(QWidget):
        translate_widget(w)


def install(app=None) -> bool:
    """Call once, after QApplication exists and before windows are built. Does nothing in Punjabi."""
    global _INSTALLED, _LANG
    _LANG = current()
    if _LANG != "en" or _INSTALLED:
        return False
    from PySide6.QtCore import QObject, QEvent
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QAbstractButton, QGroupBox, QLineEdit, QTextEdit,
                                   QPlainTextEdit, QTabWidget, QComboBox, QListWidgetItem, QMenu, QMessageBox,
                                   QInputDialog, QFileDialog, QToolBox, QTreeWidgetItem, QStatusBar, QProgressBar)
    _wrap(QLabel, "setText")
    _wrap(QAbstractButton, "setText")
    _wrap(QWidget, "setToolTip")
    _wrap(QWidget, "setWindowTitle")
    _wrap(QWidget, "setStatusTip")
    _wrap(QGroupBox, "setTitle")
    for cls in (QLineEdit, QTextEdit, QPlainTextEdit):
        _wrap(cls, "setPlaceholderText")
    _wrap(QTabWidget, "addTab", (1,))
    _wrap(QTabWidget, "insertTab", (2,))
    _wrap(QTabWidget, "setTabText", (1,))
    _wrap(QTabWidget, "setTabToolTip", (1,))
    _wrap(QComboBox, "addItem", (0, 1))
    _wrap(QComboBox, "addItems", (0,))
    _wrap(QComboBox, "insertItem", (1, 2))
    _wrap(QComboBox, "setItemText", (1,))
    _wrap(QComboBox, "setPlaceholderText")
    _wrap(QListWidgetItem, "setText")
    _wrap(QListWidgetItem, "setToolTip")
    _wrap(QTreeWidgetItem, "setText", (1,))
    _wrap(QToolBox, "addItem", (1, 2))
    _wrap(QMenu, "addAction", (0, 1))
    _wrap(QMenu, "addMenu", (0, 1))
    _wrap(QMenu, "setTitle")
    _wrap(QAction, "setText")
    _wrap(QAction, "setToolTip")
    _wrap(QStatusBar, "showMessage")
    _wrap(QProgressBar, "setFormat")
    _wrap(QMessageBox, "setText")
    _wrap(QMessageBox, "setInformativeText")
    for name in ("information", "warning", "critical", "question", "about"):
        _wrap_static(QMessageBox, name, (1, 2))
    for name in ("getText", "getMultiLineText", "getInt", "getDouble", "getItem"):
        _wrap_static(QInputDialog, name, (1, 2))
    for name in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory"):
        _wrap_static(QFileDialog, name, (1,))
    # ── ਪਿੱਛੇ ਪੜ੍ਹਨਾ: ਪ੍ਰੋਗਰਾਮ ਨੂੰ ਉਸ ਦੀ ਆਪਣੀ (ਪੰਜਾਬੀ) ਲਿਖਤ ਵਾਪਸ ਮਿਲੇ ──
    def _wrap_get(cls, name):
        orig = getattr(cls, name, None)
        if orig is None or getattr(orig, "_i18n", False):
            return

        _RAW[(cls.__name__, name)] = orig

        def g(self, *a, **k):
            return original(orig(self, *a, **k))
        g._i18n = True
        setattr(cls, name, g)

    for cls, name in ((QTabWidget, "tabText"), (QComboBox, "currentText"), (QComboBox, "itemText"),
                      (QAbstractButton, "text"), (QAction, "text"), (QListWidgetItem, "text"), (QGroupBox, "title"),
                      (QLabel, "text"), (QMenu, "title")):
        _wrap_get(cls, name)
    orig_find = QComboBox.findText

    def find_text(self, text, *a, **k):
        i = orig_find(self, t(text), *a, **k)
        return i if i >= 0 else orig_find(self, text, *a, **k)
    QComboBox.findText = find_text
    try:
        from PySide6.QtWidgets import QListWidget
        orig_add = QListWidget.addItem

        def add_item(self, item, *a, **k):
            if isinstance(item, str):
                item = t(item)
            return orig_add(self, item, *a, **k)
        QListWidget.addItem = add_item
    except Exception:
        pass

    class _Polish(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.Polish and isinstance(obj, QWidget):
                translate_widget(obj)
            return False

    app = app or QApplication.instance()
    app._i18n_filter = _Polish(app)
    app.installEventFilter(app._i18n_filter)
    app.aboutToQuit.connect(save_missing)
    _INSTALLED = True
    return True


# ═════════════════════════════════════════════════════════════════════════════
#  ਭਾਸ਼ਾ ਬਦਲਣ ਦਾ ਬਟਨ
# ═════════════════════════════════════════════════════════════════════════════
def language_box(parent=None):
    """A small combo 🌐 ਪੰਜਾਬੀ / English. Changing it saves the choice and offers a restart."""
    from PySide6.QtWidgets import QComboBox, QMessageBox
    box = QComboBox(parent)
    box.setToolTip("🌐 ਸਕ੍ਰੀਨ ਦੀ ਭਾਸ਼ਾ · Screen language")
    for k, v in LANGS.items():
        box.addItem(f"🌐 {v}", k)
    box.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    box.setMinimumContentsLength(10)
    box.setCurrentIndex(max(0, box.findData(current())))

    def changed(_i):
        lang = box.currentData()
        if lang == saved_lang() and not os.environ.get("AMRIT_UI_LANG"):
            return
        set_lang(lang)
        msg_pa = "ਭਾਸ਼ਾ ਬਦਲ ਗਈ. Studio ਮੁੜ ਖੋਲ੍ਹਣ ਉੱਤੇ ਲਾਗੂ ਹੋਵੇਗੀ. ਹੁਣੇ ਮੁੜ ਖੋਲ੍ਹਾਂ?"
        msg_en = "Language changed. It applies when the Studio restarts. Restart now?"
        r = QMessageBox.question(box, "🌐", msg_en if lang == "en" else msg_pa,
                                 QMessageBox.Yes | QMessageBox.No)
        if r == QMessageBox.Yes:
            restart()
    box.currentIndexChanged.connect(changed)
    return box


def restart():
    from PySide6.QtCore import QProcess
    from PySide6.QtWidgets import QApplication
    save_missing()
    QProcess.startDetached(sys.executable, sys.argv)
    QApplication.instance().quit()
