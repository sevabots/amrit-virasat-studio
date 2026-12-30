# -*- coding: utf-8 -*-
"""
model_picker.py — 🧠 the model for THIS screen + ➕ Any Subscription / Agent (2026-11-26)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
A compact selector for any screen's header: "🧠 Auto" or any local model, cloud API, CLI agent, or
subscription proxy from ⚙️ Brains & Models.
  • 💻 = local on this computer · ☁️ = cloud / subscription · 🎫 = CLI agent / subscription · ⚠️ = key missing
  • ▶ = quick live test on this screen
  • ➕ = add ANY subscription, CLI agent (Claude Code, Codex CLI, Gemini CLI, Hermes, AGY/LiteLLM/Copilot
        proxy, or any custom CLI/URL) and pick any model name — saved & selected immediately.
The per-screen choice is stored in models.json → "screens".
"""
from __future__ import annotations

import copy
import threading
import time

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout, QWidget)

import model_hub as hub


def refresh_all_pickers(root_widget):
    """Refresh every ModelPicker in the Studio window after a connection is added or edited."""
    if root_widget is None:
        return
    for mp in root_widget.findChildren(ModelPicker):
        try:
            mp.refresh()
        except RuntimeError:
            pass


class SubscriptionDialog(QDialog):
    """Add any subscription, CLI agent (Claude/Codex/Gemini/Hermes/Custom), or OpenAI-compatible proxy."""
    _tested = Signal(bool, str)
    _listed = Signal(object, str)

    def __init__(self, task: str = "text", parent=None):
        super().__init__(parent)
        self.task = task if task in hub.TASKS else "text"
        self.created_id = None
        self._installed = hub.detect_agents()
        self.setWindowTitle("🎫 Any Subscription / Agent · ਕੋਈ ਵੀ Subscription ਜਾਂ Agent ਜੋੜੋ")
        self.setMinimumWidth(560)
        self._tested.connect(self._on_tested)
        self._listed.connect(self._on_listed)
        self._build()
        self._apply_preset(0)

    def _build(self):
        L = QVBoxLayout(self)
        intro = QLabel(
            "<b style='color:#F4A848'>🎫 Any Subscription / CLI Agent / Proxy</b><br>"
            "<span style='color:#9aa1c2;font-size:11px'>ਆਪਣੀ Claude, ChatGPT/Codex, Gemini, Antigravity/AGY, "
            "Hermes ਜਾਂ ਕਿਸੇ ਵੀ OpenAI-compatible subscription proxy / agent ਨੂੰ ਜੋੜੋ ਅਤੇ ਕੋਈ ਵੀ model ਚੁਣੋ। · "
            "Connect any subscription, CLI agent, or proxy URL and pick any model.</span>")
        intro.setWordWrap(True)
        L.addWidget(intro)

        form = QFormLayout()
        self.preset = QComboBox()
        self._preset_ids = list(getattr(hub, "SUBSCRIPTION_IDS", ()))
        tpl_by_id = {t["conn"]["id"]: t for t in hub.TEMPLATES}
        for tid in self._preset_ids:
            t = tpl_by_id.get(tid)
            if not t:
                continue
            badge = " ✅" if tid in self._installed else ""
            self.preset.addItem(t["label"] + badge, tid)
        self.preset.currentIndexChanged.connect(self._apply_preset)
        form.addRow("Subscription / Agent", self.preset)

        self.f_name = QLineEdit()
        self.f_name.setPlaceholderText("e.g. Claude Code, Codex GPT-5, My Proxy")
        form.addRow("Name · ਨਾਮ", self.f_name)

        self.f_url = QLineEdit()
        self.f_url.setPlaceholderText("http://127.0.0.1:8082/v1  (any OpenAI-compatible URL)")
        form.addRow("Proxy URL", self.f_url)

        self.f_cmd = QLineEdit()
        self.f_cmd.setPlaceholderText("e.g. claude -p  |  codex exec -  |  gemini -p {prompt}")
        form.addRow("Agent Command", self.f_cmd)

        mrow = QHBoxLayout()
        mrow.setContentsMargins(0, 0, 0, 0)
        self.f_model = QComboBox()
        self.f_model.setEditable(True)
        self.f_model.setMinimumWidth(240)
        self.b_list = QPushButton("📋 List models")
        self.b_list.setToolTip("Fetch available models from this proxy URL")
        self.b_list.clicked.connect(self._fetch_models)
        mrow.addWidget(self.f_model, 1)
        mrow.addWidget(self.b_list)
        self.w_model = QWidget()
        self.w_model.setLayout(mrow)
        form.addRow("Model · ਮਾਡਲ", self.w_model)

        self.f_key = QLineEdit()
        self.f_key.setEchoMode(QLineEdit.Password)
        self.f_key.setPlaceholderText("Optional token / API key (leave blank for CLI or subscription login)")
        form.addRow("Token / Key (optional)", self.f_key)

        self.f_local = QCheckBox("💻 Allow for private / local-only mode · ਨਿੱਜੀ ਕੰਮ ਲਈ ਵੀ ਵਰਤੋ")
        self.f_local.setChecked(False)
        form.addRow("", self.f_local)

        self.form = form
        L.addLayout(form)

        self.help_l = QLabel("")
        self.help_l.setWordWrap(True)
        self.help_l.setStyleSheet("color:#8a8fb0;font-size:11px;")
        L.addWidget(self.help_l)

        self.result_l = QLabel("")
        self.result_l.setWordWrap(True)
        self.result_l.setStyleSheet("color:#c8cbe0;font-size:12px;")
        L.addWidget(self.result_l)

        btns = QHBoxLayout()
        self.b_test = QPushButton("🧪 Test · ਪਰਖੋ")
        self.b_test.clicked.connect(self._test)
        btns.addWidget(self.b_test)
        btns.addStretch()
        b_cancel = QPushButton("Cancel · ਰੱਦ")
        b_cancel.clicked.connect(self.reject)
        self.b_save = QPushButton("✅ Add & Use · ਜੋੜੋ ਤੇ ਚੁਣੋ")
        self.b_save.setStyleSheet("background:#F4A848;color:#111;font-weight:bold;padding:6px 14px;")
        self.b_save.clicked.connect(self._save)
        btns.addWidget(b_cancel)
        btns.addWidget(self.b_save)
        L.addLayout(btns)

    def _apply_preset(self, _idx=0):
        tid = self.preset.currentData()
        if not tid:
            return
        tpl = next((t for t in hub.TEMPLATES if t["conn"]["id"] == tid), None)
        if not tpl:
            return
        c = copy.deepcopy(tpl["conn"])
        is_cmd = c["kind"] == "command"
        self.f_name.setText(c["name"])
        self.f_url.setText(c.get("base_url") or "")
        self.f_cmd.setText(c.get("options", {}).get("command") or "")
        self.f_model.clear()
        hints = list(getattr(hub, "AGENT_MODEL_HINTS", {}).get(tid, ["auto"]))
        if c.get("model") and c["model"] not in hints:
            hints.insert(0, c["model"])
        self.f_model.addItems(hints)
        self.f_model.setCurrentText(c.get("model") or "auto")
        self.f_local.setChecked(bool(c.get("local")))
        self.form.setRowVisible(self.f_url, not is_cmd)
        self.form.setRowVisible(self.f_cmd, is_cmd)
        self.form.setRowVisible(self.f_key, not is_cmd)
        self.b_list.setVisible(not is_cmd)
        inst = self._installed.get(tid)
        extra = f"\n✅ Installed at: {inst}" if inst else ("\nℹ️ CLI not found on PATH yet — install it or pick Proxy URL." if is_cmd and tid != "any_agent_cmd" else "")
        self.help_l.setText(tpl.get("help", "") + extra)
        self.result_l.setText("")

    def build_connection(self) -> dict:
        tid = self.preset.currentData() or "sub_proxy"
        c = hub._normalise(hub.template(tid))
        c["name"] = self.f_name.text().strip() or c["name"]
        c["local"] = self.f_local.isChecked()
        model = self.f_model.currentText().strip()
        c["model"] = model
        if self.task not in c["tasks"] and self.task in hub.KIND_TASKS.get(c["kind"], ()):
            c["tasks"].append(self.task)
        if c["kind"] == "command":
            c["options"]["command"] = self.f_cmd.text().strip()
        else:
            c["base_url"] = self.f_url.text().strip()
            if self.f_key.text().strip():
                c["key"] = hub.unique_id(f"sub_{tid}")
        return c

    def _fetch_models(self):
        c = self.build_connection()
        if not c.get("base_url"):
            self.result_l.setText("⚠️ Enter a Proxy URL first")
            return
        self.b_list.setEnabled(False)
        self.result_l.setText("📋 Fetching models…")

        def work():
            try:
                names = hub.list_models(c, timeout=8)
                self._listed.emit(names, "")
            except Exception as e:
                self._listed.emit([], str(e)[:160])

        threading.Thread(target=work, daemon=True).start()

    def _on_listed(self, names, err):
        self.b_list.setEnabled(True)
        if err:
            self.result_l.setText(f"⚠️ Could not list models: {err}")
            return
        cur = self.f_model.currentText()
        self.f_model.clear()
        self.f_model.addItems(["auto"] + list(names))
        if cur:
            self.f_model.setCurrentText(cur)
        self.result_l.setText(f"📋 Found {len(names)} models — select any model above")
        self.f_model.showPopup()

    def _test(self):
        c = self.build_connection()
        raw_key = self.f_key.text().strip()
        self.b_test.setEnabled(False)
        self.result_l.setText("⏳ Testing connection…")

        def work():
            tmp_key = None
            try:
                if raw_key and c.get("key"):
                    tmp_key = c["key"]
                    hub.set_key(tmp_key, raw_key)
                ok, msg = hub.test(c)
                self._tested.emit(bool(ok), str(msg))
            except Exception as e:
                self._tested.emit(False, f"{type(e).__name__}: {e}")
            finally:
                if tmp_key:
                    try:
                        hub.set_key(tmp_key, "")
                    except Exception:
                        pass

        threading.Thread(target=work, daemon=True).start()

    def _on_tested(self, ok, msg):
        self.b_test.setEnabled(True)
        self.result_l.setText(("✅ " if ok else "❌ ") + msg)

    def _save(self):
        c = self.build_connection()
        if c["kind"] == "command" and not c["options"].get("command"):
            self.result_l.setText("⚠️ Enter an Agent Command first (e.g. claude -p)")
            return
        if c["kind"] != "command" and not c.get("base_url"):
            self.result_l.setText("⚠️ Enter a Proxy URL first")
            return
        cfg = copy.deepcopy(hub.load())
        c["id"] = hub.unique_id(c["id"], cfg)
        raw_key = self.f_key.text().strip()
        if raw_key:
            c["key"] = c["id"]
            hub.set_key(c["key"], raw_key)
        cfg["connections"].append(c)
        hub.save(cfg)
        self.created_id = c["id"]
        self.accept()


class ModelPicker(QWidget):
    tested = Signal(str)
    chosen = Signal(object)

    def __init__(self, screen: str, task: str = "text", label: str = "🧠", parent=None):
        super().__init__(parent)
        self.screen, self.task = screen, task
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(2)
        self.box = QComboBox()
        self.box.setMinimumContentsLength(12)
        self.box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.label = label
        self.test_b = QPushButton("▶")
        self.test_b.setFixedWidth(26)
        self.test_b.setToolTip("ਇੱਕ ਛੋਟੇ ਸਵਾਲ ਨਾਲ ਪਰਖੋ · test this model")
        self.test_b.clicked.connect(self.test)
        self.add_b = QPushButton("➕")
        self.add_b.setFixedWidth(26)
        self.add_b.setToolTip("🎫 Any Subscription / Agent / Model ਜੋੜੋ · Add any subscription, CLI agent or custom model")
        self.add_b.clicked.connect(self.add_subscription)
        h.addWidget(self.box)
        if task == "text":
            h.addWidget(self.test_b)
        else:
            self.test_b.hide()
        h.addWidget(self.add_b)
        self.tested.connect(self._show_test)
        self.refresh()
        self.box.currentIndexChanged.connect(self._changed)

    def refresh(self):
        cfg = hub.load()
        with hub.screen(None):                         # your own order, without any screen's choice
            conns = hub.route(self.task, cfg=cfg)
        chosen = hub.screen_choice(self.screen, self.task, cfg)
        self.box.blockSignals(True)
        self.box.clear()
        order = " → ".join(c["name"] for c in conns) or "—"
        self.box.addItem(f"{self.label} Auto", None)
        self.box.setItemData(0, f"ਤੁਹਾਡੀ ਤਰਤੀਬ · your order: {order}", 3)     # 3 = Qt.ToolTipRole
        for c in conns:
            mark = "💻" if c.get("local") else ("🎫" if c.get("kind") == "command" else "☁️")
            warn = " ⚠️" if c.get("key") and not hub.get_key(c["key"]) else ""
            m_tag = f" ({c['model']})" if c.get("model") and c["model"] not in ("auto", "") and c.get("kind") == "command" else ""
            self.box.addItem(f"{self.label} {mark} {c['name']}{m_tag}{warn}", c["id"])
        i = self.box.findData(chosen) if chosen else 0
        self.box.setCurrentIndex(max(0, i))
        self.box.blockSignals(False)
        self._tip = ("ਇਸ ਸਕ੍ਰੀਨ ਦਾ model · the model for this screen\n"
                     f"Auto = ਤੁਹਾਡੀ ਤਰਤੀਬ · your order: {order}\n"
                     "➕ ਨਾਲ ਕੋਈ ਵੀ Subscription / Agent (Claude, Codex, Gemini, Hermes, Proxy) ਜੋੜੋ · "
                     "click ➕ to add any subscription or CLI agent")
        self.box.setToolTip(self._tip)

    def add_subscription(self):
        dlg = SubscriptionDialog(self.task, self)
        if dlg.exec() == QDialog.Accepted and dlg.created_id:
            hub.set_screen_choice(self.screen, self.task, dlg.created_id)
            refresh_all_pickers(self.window())
            self.refresh()
            self.chosen.emit(dlg.created_id)
            return dlg.created_id
        return None

    def _show_test(self, m):
        self.box.setToolTip(self._tip + "\n\n" + m)
        self.test_b.setEnabled(True)
        self.test_b.setToolTip(m)

    def choice(self):
        return self.box.currentData()

    def _changed(self, _i):
        cid = self.box.currentData()
        hub.set_screen_choice(self.screen, self.task, cid)
        self.chosen.emit(cid)

    def test(self):
        cid = self.box.currentData()
        self.test_b.setEnabled(False)

        def work():
            t0 = time.time()
            try:
                with hub.screen(self.screen):
                    out = hub.ask("Reply with the single word OK.", max_tokens=20, timeout=60, only=cid, verbose=False)
                who = hub.LAST.get("name") or "—"
                msg = (f"✅ {who}: '{(out or '').strip()[:30]}' · {time.time() - t0:.1f} s" if out
                       else f"❌ ਜਵਾਬ ਨਹੀਂ · no answer ({(hub.LAST.get('error') or '')[:120]})")
            except Exception as e:
                msg = f"❌ {type(e).__name__}: {str(e)[:120]}"
            self.last_test = msg
            try:
                self.tested.emit(msg)
            except RuntimeError:
                pass
        self._t = threading.Thread(target=work, daemon=True)
        self._t.start()

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()
