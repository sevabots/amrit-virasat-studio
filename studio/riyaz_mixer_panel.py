# -*- coding: utf-8 -*-
"""
riyaz_mixer_panel.py — 🎛️ 4-Channel Live Riyaz Mixer Console (PySide6)  (2026-12-02)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Every instrument sits cleanly in its OWN independent stereo channel with its OWN:
  • ON / OFF button (click-free 30 ms fade)
  • Live Volume slider (0–100%, zero re-render latency!)
  • Independent Speed / Cycle / Loop-After control
All locked to the Studio's ONE shared Sa (`sur.py`) + Numeric Auto-Tuner + AI Command Bar.

Run standalone:
  cd ~/Amrit_Virasat && .venv/bin/python studio/riyaz_mixer_panel.py
"""
from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

ROOT = Path(__file__).resolve().parent.parent
for sub in ("", "engines/music", "engines/analysis", "engines/media", "studio"):
    p = str(ROOT / sub) if sub else str(ROOT)
    if p not in sys.path:
        sys.path.insert(0, p)

import sur  # noqa: E402
import lehra as L  # noqa: E402
import instrument_engine as ie  # noqa: E402
import riyaz_conductor as rc  # noqa: E402
import itp_presets as itp  # noqa: E402


DARK_QSS = """
QWidget { background: #101322; color: #e8ecff; font-family: -apple-system, 'Helvetica Neue', sans-serif; }
QFrame#card { background: #181d35; border: 1px solid #2b335c; border-radius: 12px; }
QLabel#title { font-size: 16px; font-weight: 700; color: #ffd166; }
QLabel#saBadge { font-size: 15px; font-weight: 700; color: #00f5a0; padding: 4px 10px;
                 background: #13292a; border: 1px solid #1f6f5b; border-radius: 8px; }
QPushButton { background: #262e52; border: 1px solid #3c477a; border-radius: 8px; padding: 6px 10px; font-weight: 600; }
QPushButton:hover { background: #333e6e; }
QPushButton#toggleOn { background: #167a52; border: 1px solid #23c483; color: #ffffff; font-size: 14px; }
QPushButton#toggleOff { background: #262b42; border: 1px solid #3f4668; color: #aab2d5; font-size: 14px; }
QPushButton#stopBtn { background: #8f2430; border: 1px solid #d94657; color: #ffffff; }
QPushButton#tunerBtn { background: #2b4c7e; border: 1px solid #5294e2; color: #ffffff; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
    background: #121629; border: 1px solid #353f6e; border-radius: 6px; padding: 4px 8px; color: #ffffff;
}
QSlider::groove:horizontal { height: 6px; background: #272f54; border-radius: 3px; }
QSlider::handle:horizontal { width: 16px; margin: -5px 0; background: #ffd166; border-radius: 8px; }
"""


class RiyazMixerPanel(QWidget):
    """4-Channel Independent Live Riyaz Mixer Console (Tanpura · Tabla · Lehra · Swar Mandal)."""

    tuner_done = Signal(dict)

    def __init__(self, parent=None, host=None, audio_out: bool = True):
        super().__init__(parent)
        self.host = host
        if host is None:
            self.setWindowTitle("🎛️ Amrit Virasat — 4-Channel AI Riyaz Mixer")
            self.setMinimumSize(940, 620)
        self.setStyleSheet(DARK_QSS)
        self.cond = rc.RiyazConductor(audio_out=audio_out)
        self._updating_ui = False
        self._presets: list[dict] = []
        self.tuner_done.connect(self._on_tuner_done)
        self._build_ui()
        self._autoload_default_itp()
        self._sync_ui_from_state()

    def _card(self, heading_text: str) -> tuple[QFrame, QVBoxLayout]:
        fr = QFrame()
        fr.setObjectName("card")
        lay = QVBoxLayout(fr)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        lbl = QLabel(heading_text)
        lbl.setObjectName("title")
        lay.addWidget(lbl)
        return fr, lay

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # ── TOP MASTER SA + RAAG + TUNER BAR ──
        top_fr = QFrame()
        top_fr.setObjectName("card")
        top = QHBoxLayout(top_fr)
        top.setContentsMargins(12, 10, 12, 10)
        top.setSpacing(8)

        top.addWidget(QLabel("🎵 Sa:"))
        self.cb_note = QComboBox()
        for n in sur.NOTE_NAMES:
            self.cb_note.addItem(f"{n} · {rc.NOTE_TO_INDIAN[n]}", n)
        self.cb_note.currentIndexChanged.connect(self._on_sa_changed)
        top.addWidget(self.cb_note)

        self.sp_oct = QSpinBox()
        self.sp_oct.setRange(2, 4)
        self.sp_oct.setPrefix("Oct ")
        self.sp_oct.valueChanged.connect(self._on_sa_changed)
        top.addWidget(self.sp_oct)

        self.sp_cents = QSpinBox()
        self.sp_cents.setRange(-50, 50)
        self.sp_cents.setSuffix(" ¢")
        self.sp_cents.valueChanged.connect(self._on_sa_changed)
        top.addWidget(self.sp_cents)

        self.lbl_sa = QLabel("")
        self.lbl_sa.setObjectName("saBadge")
        top.addWidget(self.lbl_sa)

        top.addWidget(QLabel("ਰਾਗ:"))
        self.cb_raag = QComboBox()
        for rname in sorted(ie.PhysicalModels.SWARMANDAL_RAAGS.keys()):
            self.cb_raag.addItem(rname)
        self.cb_raag.currentTextChanged.connect(self._on_raag_changed)
        top.addWidget(self.cb_raag)

        self.btn_tuner = QPushButton("🎛️ Auto-Tuner (ਸੁਰ ਨਾਪੋ)")
        self.btn_tuner.setObjectName("tunerBtn")
        self.btn_tuner.clicked.connect(self._run_tuner)
        top.addWidget(self.btn_tuner)

        self.btn_stop = QPushButton("⏹️ Stop All")
        self.btn_stop.setObjectName("stopBtn")
        self.btn_stop.clicked.connect(self._stop_all)
        top.addWidget(self.btn_stop)

        if self.host is None:
            self.btn_home = QPushButton("🏠 Main Studio")
            self.btn_home.clicked.connect(self._open_main_studio)
            top.addWidget(self.btn_home)
        root.addWidget(top_fr)

        # ── PRESET BAR (User .itp Presets — 116 Raags, Favorites First) ──
        pre_fr = QFrame()
        pre_fr.setObjectName("card")
        pre = QHBoxLayout(pre_fr)
        pre.setContentsMargins(12, 8, 12, 8)
        pre.setSpacing(8)
        pre.addWidget(QLabel("⭐ Presets (.itp):"))
        self.cb_preset = QComboBox()
        self.cb_preset.setMinimumWidth(280)
        self.cb_preset.currentIndexChanged.connect(self._on_preset_selected)
        pre.addWidget(self.cb_preset, 1)
        b_imp = QPushButton("📥 Load .itp File")
        b_imp.clicked.connect(self._browse_itp)
        pre.addWidget(b_imp)
        self.lbl_preset_cnt = QLabel("")
        self.lbl_preset_cnt.setStyleSheet("color:#ffd166; font-size:12px;")
        pre.addWidget(self.lbl_preset_cnt)
        root.addWidget(pre_fr)

        # ── 4 INDEPENDENT CHANNEL STRIPS (2 × 2 GRID) ──
        grid = QGridLayout()
        grid.setSpacing(10)

        # 1. TANPURA CHANNEL (Dual-Tanpura Wide Stereo -0.70 L / +0.70 R)
        c_tp, l_tp = self._card("🪕 1. ਤਾਨਪੁਰਾ · Dual Tanpura (Wide Stereo L/R)")
        self.btn_tp = self._make_toggle("tanpura", "ਤਾਨਪੁਰਾ")
        l_tp.addWidget(self.btn_tp)
        self.sl_tp_vol, self.lbl_tp_vol = self._make_vol_row(l_tp, "tanpura", "ਆਵਾਜ਼ (Volume)")
        r_tp1 = QHBoxLayout()
        r_tp1.addWidget(QLabel("T1 (L):"))
        self.cb_tp_first = QComboBox()
        for s1 in ("Pa", "Ma", "Ni", "Dha", "Sa"):
            self.cb_tp_first.addItem(s1)
        self.cb_tp_first.currentTextChanged.connect(self._on_tp_first)
        r_tp1.addWidget(self.cb_tp_first)
        r_tp1.addWidget(QLabel("T2 (R):"))
        self.cb_tp2_first = QComboBox()
        for s2 in ("Pa", "Ni", "Ma", "Dha", "Sa", "Off"):
            self.cb_tp2_first.addItem(s2)
        self.cb_tp2_first.currentTextChanged.connect(self._on_tp2_first)
        r_tp1.addWidget(self.cb_tp2_first)
        r_tp1.addWidget(QLabel("Cycle:"))
        self.sp_tp_speed = QDoubleSpinBox()
        self.sp_tp_speed.setRange(2.2, 6.0)
        self.sp_tp_speed.setSingleStep(0.15)
        self.sp_tp_speed.setSuffix(" s")
        self.sp_tp_speed.valueChanged.connect(self._on_tp_speed)
        r_tp1.addWidget(self.sp_tp_speed)
        l_tp.addLayout(r_tp1)
        l_tp.addStretch(1)
        grid.addWidget(c_tp, 0, 0)

        # 2. TABLA CHANNEL
        c_tb, l_tb = self._card("🪘 2. ਤਬਲਾ · Tabla (Bayan Left · Dayan Right)")
        self.btn_tb = self._make_toggle("tabla", "ਤਬਲਾ")
        l_tb.addWidget(self.btn_tb)
        self.sl_tb_vol, self.lbl_tb_vol = self._make_vol_row(l_tb, "tabla", "ਆਵਾਜ਼ (Volume)")
        r_tb1 = QHBoxLayout()
        r_tb1.addWidget(QLabel("ਤਾਲ:"))
        self.cb_taal = QComboBox()
        for k, v in L.TAALS.items():
            self.cb_taal.addItem(f"{v['pa']} · {k} ({v['matras']})", k)
        self.cb_taal.currentIndexChanged.connect(self._on_taal_changed)
        r_tb1.addWidget(self.cb_taal)
        self.sp_mpm = QSpinBox()
        self.sp_mpm.setRange(*L.MPM_RANGE)
        self.sp_mpm.setSuffix(" mpm")
        self.sp_mpm.valueChanged.connect(self._on_mpm_changed)
        r_tb1.addWidget(self.sp_mpm)
        l_tb.addLayout(r_tb1)

        r_tb2 = QHBoxLayout()
        for label, delta in (("-25 (×5)", -25), ("-5", -5), ("+5", +5), ("+25 (×5)", +25)):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, d=delta: self._step_mpm(d))
            r_tb2.addWidget(b)
        b_half = QPushButton("½×")
        b_half.clicked.connect(lambda: self.sp_mpm.setValue(max(L.MPM_RANGE[0], self.sp_mpm.value() // 2)))
        b_dbl = QPushButton("2×")
        b_dbl.clicked.connect(lambda: self.sp_mpm.setValue(min(L.MPM_RANGE[1], self.sp_mpm.value() * 2)))
        r_tb2.addWidget(b_half)
        r_tb2.addWidget(b_dbl)
        l_tb.addLayout(r_tb2)

        r_tb3 = QHBoxLayout()
        for label, mpm_val in (("ਵਿਲੰਬਿਤ (56)", 56), ("ਮੱਧ (140)", 140), ("ਦ੍ਰੁਤ (220)", 220)):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, v=mpm_val: self.sp_mpm.setValue(v))
            r_tb3.addWidget(b)
        l_tb.addLayout(r_tb3)
        r_tb4 = QHBoxLayout()
        self.chk_groove = QCheckBox("✨ Human Groove + Laggi")
        self.chk_groove.setChecked(True)
        self.chk_groove.toggled.connect(self._on_pro_acoustic_opts)
        self.chk_room = QCheckBox("🏛️ Light Room Air")
        self.chk_room.setChecked(False)
        self.chk_room.toggled.connect(self._on_pro_acoustic_opts)
        r_tb4.addWidget(self.chk_groove)
        r_tb4.addWidget(self.chk_room)
        l_tb.addLayout(r_tb4)
        grid.addWidget(c_tb, 0, 1)

        # 3. LEHRA CHANNEL
        c_lh, l_lh = self._card("🎹 3. ਲਹਿਰਾ · Lehra (Sam-Locked to Tabla)")
        self.btn_lh = self._make_toggle("lehra", "ਲਹਿਰਾ")
        l_lh.addWidget(self.btn_lh)
        self.sl_lh_vol, self.lbl_lh_vol = self._make_vol_row(l_lh, "lehra", "ਆਵਾਜ਼ (Volume)")
        r_lh1 = QHBoxLayout()
        r_lh1.addWidget(QLabel("ਸਾਜ਼:"))
        self.cb_inst = QComboBox()
        for k, v in L.INSTRUMENTS.items():
            self.cb_inst.addItem(f"{v} · {k}", k)
        self.cb_inst.currentIndexChanged.connect(self._on_inst_changed)
        r_lh1.addWidget(self.cb_inst)
        l_lh.addLayout(r_lh1)
        self.lbl_lehra_info = QLabel("ਲਹਿਰਾ ਤਬਲੇ ਦੇ ਸਮ (Matra 1) ਨਾਲ ਬਿਲਕੁਲ 0 ms lock ਰਹਿੰਦਾ ਹੈ।")
        self.lbl_lehra_info.setStyleSheet("color:#9aa3c7; font-size:12px;")
        l_lh.addWidget(self.lbl_lehra_info)
        l_lh.addStretch(1)
        grid.addWidget(c_lh, 1, 0)

        # 4. SWAR MANDAL CHANNEL
        c_sm, l_sm = self._card("🎼 4. ਸਵਰ ਮੰਡਲ · Swar Mandal (Raag 22-Shruti)")
        self.btn_sm = self._make_toggle("swar_mandal", "ਸਵਰ ਮੰਡਲ")
        l_sm.addWidget(self.btn_sm)
        self.sl_sm_vol, self.lbl_sm_vol = self._make_vol_row(l_sm, "swar_mandal", "ਆਵਾਜ਼ (Volume)")
        r_sm1 = QHBoxLayout()
        r_sm1.addWidget(QLabel("Loop After:"))
        self.sp_sm_loop = QSpinBox()
        self.sp_sm_loop.setRange(10, 3600)
        self.sp_sm_loop.setSuffix(" s")
        self.sp_sm_loop.valueChanged.connect(self._on_sm_params)
        r_sm1.addWidget(self.sp_sm_loop)
        r_sm1.addWidget(QLabel("Sweep:"))
        self.cb_sm_dir = QComboBox()
        for k, lbl in (("down", "Down (ਅਵਰੋਹ)"), ("up", "Up (ਆਰੋਹ)"), ("up_down", "Up-Down (ਦੋਵੇਂ)")):
            self.cb_sm_dir.addItem(lbl, k)
        self.cb_sm_dir.currentIndexChanged.connect(self._on_sm_params)
        r_sm1.addWidget(self.cb_sm_dir)
        l_sm.addLayout(r_sm1)
        r_sm2 = QHBoxLayout()
        for sec_lbl, sec_v in (("10s", 10), ("15s", 15), ("30s", 30), ("1 min", 60), ("5 min", 300)):
            b = QPushButton(sec_lbl)
            b.clicked.connect(lambda _=False, v=sec_v: self.sp_sm_loop.setValue(v))
            r_sm2.addWidget(b)
        l_sm.addLayout(r_sm2)
        grid.addWidget(c_sm, 1, 1)

        root.addLayout(grid, 1)

        # ── BOTTOM AI COMMAND BAR + STATUS ──
        bot = QHBoxLayout()
        self.ed_cmd = QLineEdit()
        self.ed_cmd.setPlaceholderText("🎤 ਪੰਜਾਬੀ/English ਕਮਾਂਡ ਲਿਖੋ — ਜਿਵੇਂ: '2nd kaley te', 'dadra wilambit', 'darbari', 'swar mandal on', '+5', 'band karo'")
        self.ed_cmd.returnPressed.connect(self._run_ai_cmd)
        bot.addWidget(self.ed_cmd, 1)
        b_go = QPushButton("▶ ਚਲਾਓ")
        b_go.clicked.connect(self._run_ai_cmd)
        bot.addWidget(b_go)
        root.addLayout(bot)

        self.lbl_status = QLabel("ਤਿਆਰ — ਕਿਸੇ ਵੀ ਸਾਜ਼ ਦਾ ON ਬਟਨ ਦਬਾਓ ਜਾਂ ਹੇਠਾਂ ਕਮਾਂਡ ਲਿਖੋ।")
        self.lbl_status.setStyleSheet("color:#8be9fd; font-size:13px; padding:2px 4px;")
        root.addWidget(self.lbl_status)

    def _make_toggle(self, ch_name: str, label_pa: str) -> QPushButton:
        b = QPushButton(f"▶ {label_pa} OFF")
        b.setCheckable(True)
        b.setObjectName("toggleOff")
        b.clicked.connect(lambda checked, n=ch_name: self._on_toggle(n, checked))
        return b

    def _make_vol_row(self, parent_lay: QVBoxLayout, ch_name: str, title: str):
        row = QHBoxLayout()
        row.addWidget(QLabel(title))
        sl = QSlider(Qt.Horizontal)
        sl.setRange(0, 100)
        lbl = QLabel("75%")
        lbl.setMinimumWidth(38)
        sl.valueChanged.connect(lambda v, n=ch_name, l=lbl: self._on_vol(n, v, l))
        row.addWidget(sl, 1)
        row.addWidget(lbl)
        parent_lay.addLayout(row)
        return sl, lbl

    def _style_toggle(self, btn: QPushButton, label_pa: str, on: bool):
        btn.blockSignals(True)
        btn.setChecked(on)
        btn.setText(f"● {label_pa} ON" if on else f"○ {label_pa} OFF")
        btn.setObjectName("toggleOn" if on else "toggleOff")
        btn.style().unpolish(btn)
        btn.style().polish(btn)
        btn.blockSignals(False)

    def _sync_ui_from_state(self):
        self._updating_ui = True
        st = self.cond.state
        try:
            idx_n = self.cb_note.findData(st["note"])
            if idx_n >= 0:
                self.cb_note.setCurrentIndex(idx_n)
            self.sp_oct.setValue(int(st["octave"]))
            self.sp_cents.setValue(int(round(st["cents"])))
            self.lbl_sa.setText(f"{st['note']}{st['octave']} {st['cents']:+.0f}¢ = {st['sa_hz']:.1f} Hz")

            idx_r = self.cb_raag.findText(st["raag"], Qt.MatchFixedString)
            if idx_r >= 0:
                self.cb_raag.setCurrentIndex(idx_r)

            self._style_toggle(self.btn_tp, "ਤਾਨਪੁਰਾ", bool(st.get("tanpura_on")))
            self._style_toggle(self.btn_tb, "ਤਬਲਾ", bool(st.get("tabla_on")))
            self._style_toggle(self.btn_lh, "ਲਹਿਰਾ", bool(st.get("lehra_on")))
            self._style_toggle(self.btn_sm, "ਸਵਰ ਮੰਡਲ", bool(st.get("swar_mandal")))

            for sl, lbl, key in (
                (self.sl_tp_vol, self.lbl_tp_vol, "tanpura_vol"),
                (self.sl_tb_vol, self.lbl_tb_vol, "tabla_vol"),
                (self.sl_lh_vol, self.lbl_lh_vol, "lehra_vol"),
                (self.sl_sm_vol, self.lbl_sm_vol, "swar_mandal_vol"),
            ):
                pct = int(round(float(st.get(key, 0.7)) * 100))
                sl.setValue(pct)
                lbl.setText(f"{pct}%")

            self.cb_tp_first.setCurrentText(st.get("tanpura_first", "Pa"))
            t2_txt = st.get("tanpura2_first", "Ni") if st.get("tanpura2_on", True) else "Off"
            self.cb_tp2_first.setCurrentText(t2_txt)
            self.sp_tp_speed.setValue(float(st.get("tanpura_cycle", 3.45)))

            idx_t = self.cb_taal.findData(st.get("taal", "Teentaal"))
            if idx_t >= 0:
                self.cb_taal.setCurrentIndex(idx_t)
            self.sp_mpm.setValue(int(st.get("mpm", 140)))

            idx_i = self.cb_inst.findData(st.get("instrument", "harmonium"))
            if idx_i >= 0:
                self.cb_inst.setCurrentIndex(idx_i)

            self.sp_sm_loop.setValue(int(round(float(st.get("swar_mandal_loop_after", 15.0)))))
            idx_d = self.cb_sm_dir.findData(st.get("swar_mandal_dir", "down"))
            if idx_d >= 0:
                self.cb_sm_dir.setCurrentIndex(idx_d)
        finally:
            self._updating_ui = False

    # ── SLOTS ──
    def _on_toggle(self, ch_name: str, checked: bool):
        if self._updating_ui:
            return
        res = self.cond.set_channel_enabled(ch_name, checked)
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _on_vol(self, ch_name: str, val: int, lbl: QLabel):
        lbl.setText(f"{val}%")
        if self._updating_ui:
            return
        self.cond.set_channel_volume(ch_name, val / 100.0)

    def _on_sa_changed(self):
        if self._updating_ui:
            return
        note = self.cb_note.currentData()
        octv = self.sp_oct.value()
        cents = float(self.sp_cents.value())
        res = self.cond.execute_structured(note=note, octave=octv, cents=cents, action="update")
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _on_raag_changed(self, raag: str):
        if self._updating_ui or not raag:
            return
        res = self.cond.execute_structured(raag=raag, action="update")
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _autoload_default_itp(self):
        """Auto-load user's exported MyiTablaProPresets.itp if present in ~/Downloads or ~/.amrit_virasat."""
        candidates = [
            Path.home() / "Downloads" / "MyiTablaProPresets.itp",
            Path.home() / ".amrit_virasat" / "MyiTablaProPresets.itp",
        ]
        for p in candidates:
            try:
                if p.exists():
                    self._load_itp_file(p)
                    return
            except Exception:
                pass

    def _load_itp_file(self, path: Path):
        presets = itp.load_itp(path)
        if not presets:
            return
        self._presets = presets
        self._updating_ui = True
        try:
            self.cb_preset.clear()
            self.cb_preset.addItem("— ਕੋਈ Preset ਚੁਣੋ (Pick a Raag Preset) —", None)
            for idx, pr in enumerate(presets):
                star = "⭐ " if pr["favorite"] else ""
                lbl = f"{star}{pr['name']}  ·  {pr['note']}{pr['octave']}  ·  {pr['taal']} ({pr['mpm']} mpm)"
                self.cb_preset.addItem(lbl, idx)
            self.lbl_preset_cnt.setText(f"{len(presets)} Presets ਲੋਡ ({path.name})")
        finally:
            self._updating_ui = False

    def _browse_itp(self):
        fn, _ = QFileDialog.getOpenFileName(self, "Import iTablaPro Presets (.itp)",
                                            str(Path.home() / "Downloads"), "iTablaPro Presets (*.itp)")
        if fn:
            try:
                self._load_itp_file(Path(fn))
                self.lbl_status.setText(f"✅ {len(self._presets)} Presets ਲੋਡ ਹੋ ਗਏ ({Path(fn).name})")
            except Exception as e:
                self.lbl_status.setText(f"⚠️ .itp ਪੜ੍ਹਨ ਵਿੱਚ ਗ਼ਲਤੀ: {e}")

    def _on_preset_selected(self):
        if self._updating_ui:
            return
        idx = self.cb_preset.currentData()
        if idx is None or not (0 <= idx < len(self._presets)):
            return
        res = self.cond.apply_preset(self._presets[idx], auto_play=True)
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _on_tp2_first(self, val: str):
        if self._updating_ui:
            return
        if val == "Off":
            self.cond.state["tanpura2_on"] = False
        else:
            self.cond.state["tanpura2_on"] = True
            self.cond.state["tanpura2_first"] = val
        if self.cond.state.get("tanpura_on"):
            self.cond._sync_channels(dirty={"tanpura"})
        else:
            self.cond._save_state()
        self.lbl_status.setText(f"🪕 Tanpura 2 (Right): {val}")

    def _on_tp_first(self, first: str):
        if self._updating_ui:
            return
        res = self.cond.execute_structured(tanpura_first=first, action="update")
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _on_tp_speed(self, val: float):
        if self._updating_ui:
            return
        self.cond.set_tanpura_speed(val)
        self.lbl_status.setText(f"🪕 ਤਾਨਪੁਰਾ ਰਫ਼ਤਾਰ: {val:.2f} s/cycle")

    def _on_taal_changed(self):
        if self._updating_ui:
            return
        taal = self.cb_taal.currentData()
        res = self.cond.execute_structured(taal=taal, action="update")
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _on_mpm_changed(self, val: int):
        if self._updating_ui:
            return
        res = self.cond.execute_structured(mpm=val, action="update")
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _step_mpm(self, delta: int):
        self.sp_mpm.setValue(max(L.MPM_RANGE[0], min(L.MPM_RANGE[1], self.sp_mpm.value() + delta)))

    def _on_pro_acoustic_opts(self):
        if self._updating_ui:
            return
        self.cond.state["humanize"] = bool(self.chk_groove.isChecked())
        self.cond.state["variations"] = bool(self.chk_groove.isChecked())
        self.cond.state["room_wet"] = 0.06 if self.chk_room.isChecked() else 0.0
        if self.cond.state.get("playing"):
            self.cond._sync_channels(dirty={"tanpura", "tabla", "lehra"})
        else:
            self.cond._save_state()
        self.lbl_status.setText(
            f"🎛️ Pro Studio: Groove={'ON' if self.chk_groove.isChecked() else 'OFF'} · "
            f"Room={'ON' if self.chk_room.isChecked() else 'OFF'}"
        )

    def _on_inst_changed(self):
        if self._updating_ui:
            return
        inst = self.cb_inst.currentData()
        res = self.cond.execute_structured(instrument=inst, action="update")
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _on_sm_params(self):
        if self._updating_ui:
            return
        self.cond.state["swar_mandal_loop_after"] = float(self.sp_sm_loop.value())
        self.cond.state["swar_mandal_dir"] = self.cb_sm_dir.currentData()
        if self.cond.state.get("swar_mandal"):
            self.cond._sync_channels(dirty={"swar_mandal"})
        else:
            self.cond._save_state()
        self.lbl_status.setText(f"🎼 ਸਵਰ ਮੰਡਲ: Loop After {self.sp_sm_loop.value()}s · {self.cb_sm_dir.currentText()}")

    def _run_tuner(self):
        self.btn_tuner.setEnabled(False)
        self.lbl_status.setText("🎤 3.5 ਸਕਿੰਟ ਲਈ 'ਸਾਂ...' ਬੋਲੋ ਜਾਂ ਹਾਰਮੋਨੀਅਮ ਵਜਾਓ...")

        def worker():
            res = self.cond.tuner_measure(seconds=3.5, auto_lock=True)
            self.tuner_done.emit(res)

        threading.Thread(target=worker, daemon=True).start()

    def _on_tuner_done(self, res: dict):
        self.btn_tuner.setEnabled(True)
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _run_ai_cmd(self):
        txt = self.ed_cmd.text().strip()
        if not txt:
            return
        self.ed_cmd.clear()
        res = self.cond.execute(txt)
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _stop_all(self):
        res = self.cond.stop()
        self._sync_ui_from_state()
        self.lbl_status.setText(res.get("reply_pa", ""))

    def _open_main_studio(self):
        self.shutdown()
        subprocess.Popen(
            [sys.executable, str(ROOT / "main_v5.py")],
            cwd=str(ROOT),
            start_new_session=True,
        )
        self.close()

    def shutdown(self):
        try:
            self.cond.stop()
        except Exception:
            pass

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = RiyazMixerPanel(audio_out=("--dry-run" not in sys.argv))
    w.show()
    sys.exit(app.exec())
