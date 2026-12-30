# -*- coding: utf-8 -*-
"""
models_dialog.py — ⚙️ Brains & Models · ਦਿਮਾਗ਼ ਅਤੇ Models
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Choose which AI models the Studio uses, and in which order: local servers (Ollama, LM Studio,
llama.cpp/MLX, the Amrit main brain), cloud APIs with your own key (Gemini, Nano Banana, Gemini Omni,
Claude, OpenAI, OpenRouter, …), a program on this computer, or your own plug-in file.
The list order is the order they are tried. Settings: ~/.amrit_virasat/models.json (model_hub).
"""
import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMenu, QMessageBox, QSpinBox, QSplitter,
                               QVBoxLayout, QWidget)

import model_hub as hub
from ui_kit import JobHost, btn, open_path, reveal

TASK_ICON = {"text": "📝", "image": "🖼", "video": "🎬"}
KIND_HELP = {
    "openai": "Base URL usually ends in /v1. Model 'auto' = the first model the server lists.",
    "ollama": "Ollama's address (default http://127.0.0.1:11434). Model 'auto' = first installed model.",
    "gemini": "Base URL https://generativelanguage.googleapis.com/v1beta · key from https://aistudio.google.com/apikey",
    "anthropic": "Base URL https://api.anthropic.com/v1 · key from https://console.anthropic.com",
    "command": "A program on this computer. Placeholders: {prompt} {out} {width} {height} {aspect} {seconds} "
               "{image}. For text, the prompt goes to the program's input unless you use {prompt}.",
    "plugin": "A Python file with text(), image() and/or video() functions. '📄 New plug-in file' makes one.",
}


class ModelsDialog(QDialog, JobHost):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("⚙️ Brains & Models · ਦਿਮਾਗ਼ ਅਤੇ Models")
        self.resize(1080, 680)
        self.cfg = copy.deepcopy(hub.load())
        self.dirty = False
        self._loading = False
        self.results = {}                       # id → (ok, msg) from the last test
        self._build()
        self._refresh_list(0)

    # ── layout ──────────────────────────────────────────────────────────────────────────────────
    def _build(self):
        L = QVBoxLayout(self)
        intro = QLabel("<b style='color:#F4A848;font-size:14px'>⚙️ Brains &amp; Models</b> "
                       "<span style='color:#9aa1c2'>— local models first, cloud APIs only if you add them. "
                       "The list order is the order they are tried. Private material never leaves this computer."
                       "<br>ਪਹਿਲਾਂ ਤੁਹਾਡੇ ਕੰਪਿਊਟਰ ਦੇ models; cloud ਸਿਰਫ਼ ਜੇ ਤੁਸੀਂ ਜੋੜੋ। ਸੂਚੀ ਦੀ ਤਰਤੀਬ = ਵਰਤਣ ਦੀ ਤਰਤੀਬ।</span>")
        intro.setWordWrap(True)
        L.addWidget(intro)
        mb = hub.main_brain_status()
        if hub.amrit_ecosystem():
            note = QLabel("🔗 agentic_os (Gurmukh) uses these same settings through virasat_brain"
                          + (f" · main brain now: <b>{mb}</b> (switch with <code>brain use …</code>)" if mb else ""))
            note.setStyleSheet("color:#7fd1b9;font-size:11px;")
            note.setWordWrap(True)
            L.addWidget(note)

        split = QSplitter(Qt.Horizontal)
        # left: the list
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.lst = QListWidget()
        self.lst.setMinimumWidth(360)
        self.lst.currentRowChanged.connect(self._select)
        self.lst.itemChanged.connect(self._item_checked)
        ll.addWidget(self.lst, 1)
        row = QHBoxLayout()
        self.b_up = btn("▲", tip="Try earlier · ਪਹਿਲਾਂ", slot=lambda: self._move(-1))
        self.b_down = btn("▼", tip="Try later · ਬਾਅਦ ਵਿੱਚ", slot=lambda: self._move(1))
        self.b_add = btn("➕ Add · ਜੋੜੋ", "#00ff88")
        menu = QMenu(self)
        for t in hub.TEMPLATES:
            a = menu.addAction(t["label"])
            a.setToolTip(t["help"])
            a.triggered.connect(lambda _=False, tid=t["conn"]["id"]: self._add(tid))
        self.b_add.setMenu(menu)
        self.b_del = btn("🗑 Remove", tip="Removes it from this list only (no files are deleted)", slot=self._remove)
        self.b_find = btn("🔎 Find local models & agents",
                          tip="Look for Ollama, LM Studio, llama.cpp/MLX, Amrit brain and installed subscription CLI agents (Claude, Codex, Gemini, Hermes)",
                          slot=self._find_local)
        for b in (self.b_up, self.b_down, self.b_add, self.b_del):
            row.addWidget(b)
        ll.addLayout(row)
        ll.addWidget(self.b_find)
        self.never = QCheckBox("🔒 Never use the cloud (only models on this computer) · ਕਦੇ ਵੀ cloud ਨਹੀਂ")
        self.never.setChecked(bool(self.cfg.get("never_cloud")))
        self.never.toggled.connect(lambda v: self._set_cfg("never_cloud", v))
        self.protect = QCheckBox("🧠 Protect memory: never load a second local model while one is busy")
        self.protect.setChecked(bool(self.cfg.get("protect_memory", True)))
        self.protect.toggled.connect(lambda v: self._set_cfg("protect_memory", v))
        ll.addWidget(self.never)
        ll.addWidget(self.protect)
        split.addWidget(left)

        # right: the editor
        right = QFrame()
        right.setFrameShape(QFrame.StyledPanel)
        rl = QVBoxLayout(right)
        self.f_title = QLabel()
        self.f_title.setStyleSheet("color:#F4A848;font-weight:bold;font-size:13px;")
        rl.addWidget(self.f_title)
        form = self.form = QFormLayout()
        self.f_name = QLineEdit()
        self.f_name.editingFinished.connect(lambda: self._set("name", self.f_name.text().strip() or "Model"))
        form.addRow("Name · ਨਾਮ", self.f_name)
        tb = QHBoxLayout()
        self.f_tasks = {}
        for t in hub.TASKS:
            cb = QCheckBox(hub.TASK_LABEL[t])
            cb.toggled.connect(self._tasks_changed)
            self.f_tasks[t] = cb
            tb.addWidget(cb)
        tb.addStretch()
        form.addRow("Used for · ਕੰਮ", tb)
        self.f_url = QLineEdit()
        self.f_url.editingFinished.connect(lambda: self._set("base_url", self.f_url.text().strip()))
        form.addRow("Address (URL)", self.f_url)
        mrow = QHBoxLayout()
        self.f_model = QComboBox()
        self.f_model.setEditable(True)
        self.f_model.setMinimumWidth(260)
        self.f_model.lineEdit().editingFinished.connect(lambda: self._set("model", self.f_model.currentText().strip()))
        self.f_model.activated.connect(lambda _i: self._set("model", self.f_model.currentText().strip()))
        self.b_models = btn("📋 List models", tip="Ask the server or provider which models you can use",
                            slot=self._list_models)
        mrow.addWidget(self.f_model, 1)
        mrow.addWidget(self.b_models)
        self.w_model = QWidget()
        self.w_model.setLayout(mrow)
        mrow.setContentsMargins(0, 0, 0, 0)
        form.addRow("Model", self.w_model)
        krow = QHBoxLayout()
        krow.setContentsMargins(0, 0, 0, 0)
        self.f_keyname = QLineEdit()
        self.f_keyname.setPlaceholderText("key name, e.g. gemini")
        self.f_keyname.setMaximumWidth(140)
        self.f_keyname.editingFinished.connect(self._keyname_changed)
        self.f_key = QLineEdit()
        self.f_key.setEchoMode(QLineEdit.Password)
        self.f_key.setPlaceholderText("paste your API key here (stored in Keychain, never in the project)")
        self.b_key = btn("💾 Save key", slot=self._save_key)
        self.l_keywhere = QLabel()
        self.l_keywhere.setStyleSheet("color:#9aa1c2;font-size:11px;")
        for w in (self.f_keyname, self.f_key, self.b_key):
            krow.addWidget(w)
        self.w_key = QWidget()
        kv = QVBoxLayout(self.w_key)
        kv.setContentsMargins(0, 0, 0, 0)
        kv.addLayout(krow)
        kv.addWidget(self.l_keywhere)
        form.addRow("API key", self.w_key)
        self.f_local = QCheckBox("💻 Runs on this computer — allowed for private material")
        self.f_local.toggled.connect(lambda v: self._set("local", bool(v)))
        form.addRow("", self.f_local)
        self.f_cmd = QLineEdit()
        self.f_cmd.setPlaceholderText("e.g. mflux-generate --model schnell --prompt {prompt} --output {out}")
        self.f_cmd.editingFinished.connect(lambda: self._set_opt("command", self.f_cmd.text().strip()))
        form.addRow("Command", self.f_cmd)
        prow = QHBoxLayout()
        prow.setContentsMargins(0, 0, 0, 0)
        self.f_plugin = QLineEdit()
        self.f_plugin.editingFinished.connect(lambda: self._set_opt("path", self.f_plugin.text().strip()))
        self.b_newplug = btn("📄 New plug-in file", slot=self._new_plugin)
        self.b_openplug = btn("📂 Open", slot=lambda: self.f_plugin.text() and open_path(self.f_plugin.text()))
        for w in (self.f_plugin, self.b_newplug, self.b_openplug):
            prow.addWidget(w)
        self.w_plugin = QWidget()
        self.w_plugin.setLayout(prow)
        form.addRow("Plug-in file", self.w_plugin)
        self.f_timeout = QSpinBox()
        self.f_timeout.setRange(5, 7200)
        self.f_timeout.setSuffix(" s")
        self.f_timeout.valueChanged.connect(lambda v: (not self._loading) and self._set_opt("timeout", int(v)))
        form.addRow("Time limit", self.f_timeout)
        rl.addLayout(form)
        self.l_help = QLabel()
        self.l_help.setWordWrap(True)
        self.l_help.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.l_help.setStyleSheet("color:#8a8fb0;font-size:11px;")
        rl.addWidget(self.l_help)
        trow = QHBoxLayout()
        self.b_test = btn("🧪 Test this model · ਪਰਖੋ", "#4fc3f7", slot=self._test)
        trow.addWidget(self.b_test)
        trow.addStretch()
        rl.addLayout(trow)
        self.l_result = QLabel()
        self.l_result.setWordWrap(True)
        self.l_result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        rl.addWidget(self.l_result)
        rl.addStretch()
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        L.addWidget(split, 1)

        self.l_order = QLabel()
        self.l_order.setWordWrap(True)
        self.l_order.setStyleSheet("color:#d0d0e0;font-size:12px;")
        L.addWidget(self.l_order)
        bar, status = self.busy_widgets()
        L.addWidget(bar)
        bottom = QHBoxLayout()
        bottom.addWidget(status, 1)
        self.b_folder = btn("📂 Settings folder", slot=lambda: reveal(str(hub.CONFIG_DIR)
                                                                     if hub.CONFIG_DIR.exists() else str(hub.HOME)))
        self.b_save = btn("💾 Save · ਸੇਵ", "#F4A848", slot=self.save)
        self.b_close = btn("Close", slot=self.close)
        for b in (self.b_folder, self.b_save, self.b_close):
            bottom.addWidget(b)
        L.addLayout(bottom)

    # ── list ────────────────────────────────────────────────────────────────────────────────────
    def conns(self):
        return self.cfg["connections"]

    def current(self):
        r = self.lst.currentRow()
        return self.conns()[r] if 0 <= r < len(self.conns()) else None

    def _label(self, c):
        tasks = "".join(TASK_ICON[t] for t in c["tasks"])
        res = self.results.get(c["id"])
        mark = "" if res is None else ("  ✅" if res[0] else "  ❌")
        where = "💻" if c.get("local") else "☁️"
        return f"{where} {c['name']}   {tasks}{mark}"

    def _refresh_list(self, select=None):
        self._loading = True
        row = self.lst.currentRow() if select is None else select
        self.lst.clear()
        for c in self.conns():
            it = QListWidgetItem(self._label(c))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if c.get("enabled") else Qt.Unchecked)
            it.setToolTip(f"{hub.KINDS.get(c['kind'], c['kind'])}\n{c.get('base_url') or ''}\nmodel: {c.get('model') or '—'}")
            self.lst.addItem(it)
        self._loading = False
        if self.conns():
            self.lst.setCurrentRow(max(0, min(row, len(self.conns()) - 1)))
        else:
            self._select(-1)
        self._update_order()

    def _update_order(self):
        cfg = self.cfg
        parts = []
        for t in hub.TASKS:
            names = [c["name"] for c in hub.route(t, cfg=cfg)]
            parts.append(f"<b>{hub.TASK_LABEL[t]}</b>: " + (" → ".join(names) if names else
                                                            "<span style='color:#8a8fb0'>none set up</span>"))
        lock = " · 🔒 cloud off" if cfg.get("never_cloud") else ""
        self.l_order.setText("Order · ਤਰਤੀਬ" + lock + "<br>" + "<br>".join(parts))
        self.b_save.setText("💾 Save · ਸੇਵ" + (" *" if self.dirty else ""))

    def _item_checked(self, it):
        if self._loading:
            return
        r = self.lst.row(it)
        self.conns()[r]["enabled"] = it.checkState() == Qt.Checked
        self._changed()

    def _move(self, d):
        r = self.lst.currentRow()
        n = r + d
        if r < 0 or not (0 <= n < len(self.conns())):
            return
        cs = self.conns()
        cs[r], cs[n] = cs[n], cs[r]
        self._changed()
        self._refresh_list(n)

    def _add(self, tid):
        c = hub._normalise(hub.template(tid))
        c["id"] = hub.unique_id(c["id"], self.cfg)
        if c["kind"] == "plugin" and not c["options"].get("path"):
            c["options"]["path"] = str(hub.new_plugin_file(c["id"]))
        self.conns().append(c)
        self._changed()
        self._refresh_list(len(self.conns()) - 1)

    def _remove(self):
        c = self.current()
        if not c:
            return
        if QMessageBox.question(self, "Remove", f"Remove '{c['name']}' from the list?\n(No files are deleted.)") \
                != QMessageBox.Yes:
            return
        r = self.lst.currentRow()
        self.conns().pop(r)
        self._changed()
        self._refresh_list(max(0, r - 1))

    # ── editor ──────────────────────────────────────────────────────────────────────────────────
    def _select(self, r):
        c = self.current() if r is not None and r >= 0 else None
        self._loading = True
        for w in (self.f_name, self.f_url, self.w_model, self.w_key, self.f_local, self.f_cmd, self.w_plugin,
                  self.f_timeout, self.b_test, self.b_del, self.b_up, self.b_down):
            w.setEnabled(c is not None)
        if not c:
            self.f_title.setText("Add a model with ➕ · ➕ ਨਾਲ model ਜੋੜੋ")
            self.l_help.setText("")
            self.l_result.setText("")
            self._loading = False
            return
        k = c["kind"]
        self.f_title.setText(f"{'💻' if c.get('local') else '☁️'} {c['name']} — {hub.KINDS.get(k, k)}")
        self.f_name.setText(c["name"])
        for t, cb in self.f_tasks.items():
            cb.setChecked(t in c["tasks"])
            cb.setEnabled(t in hub.KIND_TASKS.get(k, ()))
        self.f_url.setText(c.get("base_url", ""))
        self.f_model.clear()
        hints = list(getattr(hub, "AGENT_MODEL_HINTS", {}).get(c["id"], []))
        cur_m = c.get("model") or ""
        if cur_m and cur_m not in hints:
            hints.insert(0, cur_m)
        self.f_model.addItems(hints or [cur_m])
        self.f_model.setCurrentText(cur_m)
        self.f_keyname.setText(c.get("key", ""))
        self.f_key.clear()
        self._show_keywhere()
        self.f_local.setChecked(bool(c.get("local")))
        self.f_cmd.setText(c["options"].get("command", ""))
        self.f_plugin.setText(c["options"].get("path", ""))
        self.f_timeout.setValue(int(c["options"].get("timeout") or 240))
        net = k in ("openai", "ollama", "gemini", "anthropic")
        self.b_models.setVisible(net)
        for w, vis in ((self.f_url, net), (self.w_model, net or k == "command"), (self.w_key, k in ("openai", "gemini", "anthropic")),
                       (self.f_cmd, k == "command"), (self.w_plugin, k == "plugin")):
            self.form.setRowVisible(w, vis)
        tpl = next((t for t in hub.TEMPLATES if c["id"].startswith(t["conn"]["id"])), None)
        self.l_help.setText(((tpl["help"] + "\n") if tpl else "") + KIND_HELP.get(k, ""))
        res = self.results.get(c["id"])
        self.l_result.setText("" if res is None else (("✅ " if res[0] else "❌ ") + res[1]))
        self._loading = False

    def _show_keywhere(self):
        c = self.current()
        name = (c or {}).get("key", "")
        where = hub.key_where(name) if name else None
        self.l_keywhere.setText(("🔑 key saved (" + where + ")") if where else
                                ("no key saved yet" if name else "no key needed"))

    def _set(self, field, value):
        c = self.current()
        if self._loading or not c or c.get(field) == value:
            return
        c[field] = value
        self._changed()
        it = self.lst.currentItem()
        if it:
            self._loading = True
            it.setText(self._label(c))
            self._loading = False
        if field in ("local", "name"):
            self.f_title.setText(f"{'💻' if c.get('local') else '☁️'} {c['name']} — {hub.KINDS.get(c['kind'])}")

    def _set_opt(self, key, value):
        c = self.current()
        if self._loading or not c or c["options"].get(key) == value:
            return
        c["options"][key] = value
        self._changed()

    def _tasks_changed(self):
        if self._loading:
            return
        self._set("tasks", [t for t, cb in self.f_tasks.items() if cb.isChecked()])

    def _set_cfg(self, key, value):
        if self.cfg.get(key) != value:
            self.cfg[key] = bool(value)
            self._changed()

    def _keyname_changed(self):
        self._set("key", self.f_keyname.text().strip())
        self._show_keywhere()

    def _save_key(self):
        c = self.current()
        if not c:
            return
        name = self.f_keyname.text().strip() or c["kind"]
        self._set("key", name)
        self.f_keyname.setText(name)
        where = hub.set_key(name, self.f_key.text())
        self.f_key.clear()
        self._show_keywhere()
        self.status.setText(f"🔑 key '{name}' saved in {where}" if hub.get_key(name) else f"🔑 key '{name}' removed")

    def _new_plugin(self):
        c = self.current()
        if not c:
            return
        p = hub.new_plugin_file(c["id"])
        self.f_plugin.setText(str(p))
        self._set_opt("path", str(p))
        open_path(str(p))

    def _changed(self):
        self.dirty = True
        self._update_order()

    # ── actions (background) ────────────────────────────────────────────────────────────────────
    def _test(self):
        c = self.current()
        if not c:
            return
        snap = copy.deepcopy(c)
        self.l_result.setText("⏳ …")

        def done(res):
            ok, msg = res
            self.results[snap["id"]] = (ok, msg)
            self._refresh_list()
            self.status.setText(("✅ " if ok else "❌ ") + snap["name"])

        self.run_job(hub.test, snap, on_done=done, busy=f"🧪 {snap['name']} …")

    def _list_models(self):
        c = self.current()
        if not c:
            return
        snap = copy.deepcopy(c)

        def done(names):
            cur = self.f_model.currentText()
            self.f_model.clear()
            self.f_model.addItems(["auto"] + list(names) if snap["kind"] in ("openai", "ollama") else list(names))
            self.f_model.setCurrentText(cur)
            self.status.setText(f"📋 {len(names)} models — pick one from the list")
            self.f_model.showPopup()

        self.run_job(hub.list_models, snap, on_done=done, busy="📋 …")

    def _find_local(self):
        cfg = self.cfg

        def find():
            found = []
            tids = (["main_brain"] if hub.amrit_ecosystem() else []) + ["ollama", "lmstudio", "llamacpp"]
            known = {(c["kind"], c.get("base_url", "").rstrip("/")) for c in cfg["connections"]}
            known_cmds = {(c["kind"], c["options"].get("command", "").strip()) for c in cfg["connections"]}
            for tid in tids:
                c = hub._normalise(hub.template(tid))
                if (c["kind"], c["base_url"].rstrip("/")) in known:
                    continue
                if hub.is_up(c, timeout=2):
                    try:
                        names = hub.list_models(c, timeout=4)
                    except Exception:
                        names = []
                    if names or tid == "main_brain":
                        found.append(c)
            # Also discover installed subscription CLI agents (Claude Code, Codex, Gemini CLI, Hermes)
            for tid in hub.detect_agents():
                c = hub._normalise(hub.template(tid))
                if ("command", c["options"].get("command", "").strip()) in known_cmds:
                    continue
                found.append(c)
            return found

        def done(found):
            for c in found:
                c["id"] = hub.unique_id(c["id"], self.cfg)
                self.conns().append(c)
            if found:
                self._changed()
                self._refresh_list(len(self.conns()) - 1)
            self.status.setText(f"🔎 found {len(found)} new: " + ", ".join(c["name"] for c in found) if found else
                                "🔎 no new local model servers or agents found")

        self.run_job(find, on_done=done, busy="🔎 looking for local model servers & subscription agents …")

    # ── save / close ────────────────────────────────────────────────────────────────────────────
    def save(self):
        self.f_name.clearFocus()
        self.cfg["screens"] = dict(hub.load().get("screens") or {})   # per-screen choices made meanwhile
        p = hub.save(self.cfg)
        self.dirty = False
        self._update_order()
        try:
            from model_picker import refresh_all_pickers
            refresh_all_pickers(self.parent())
        except Exception:
            pass
        self.status.setText(f"💾 saved → {p}" + (" · agentic_os uses it at once" if hub.amrit_ecosystem() else ""))
        return p

    def closeEvent(self, e):
        if self.dirty:
            r = QMessageBox.question(self, "Brains & Models", "Save your changes? · ਬਦਲਾਅ ਸੇਵ ਕਰੀਏ?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                e.ignore()
                return
            if r == QMessageBox.Save:
                self.save()
        super().closeEvent(e)


def open_models_dialog(parent=None):
    """Open (or raise) the one settings window."""
    dlg = getattr(parent, "_models_dialog", None) if parent is not None else None
    if dlg is None or not dlg.isVisible():
        dlg = ModelsDialog(parent)
        if parent is not None:
            parent._models_dialog = dlg
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()
    return dlg


if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)
    d = ModelsDialog()
    d.show()
    sys.exit(app.exec())
