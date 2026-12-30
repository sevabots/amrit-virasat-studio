# -*- coding: utf-8 -*-
"""
voice_rescue_panel.py — 🎙 ਆਵਾਜ਼ ਬਚਾਓ ਟੈਬ · Voice Rescue tab                             (2026-10-27)

ਖੱਬੇ: recording ਪਾਓ → ਕੀ ਚਾਹੀਦਾ (ਸਿਰਫ਼ ਆਵਾਜ਼ / ਉਹੀ ਸੰਗੀਤ ਸਾਫ਼ / ਨਵਾਂ ਸੰਗੀਤ) → ਸਫ਼ਾਈ ਦੀਆਂ ਚੋਣਾਂ → ਸਾਫ਼ ਕਰੋ.
ਸੱਜੇ: ਪਹਿਲਾਂ/ਬਾਅਦ ਸੁਣੋ, ਮਾਪ, ਹਰ ਫਾਈਲ (▶ ⬇ 📋 ✂️) ਅਤੇ 📤 ਹਰ ਮੰਚ ਲਈ ਤਿਆਰ ਕਰੋ.
Engine: engines/restore/voice_rescue.py
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QProgressBar,
                               QRadioButton, QScrollArea, QSlider, QSplitter, QTabWidget, QVBoxLayout, QWidget)

import voice_rescue as vr
from drop_router import copy_files, drag_out
from loudness import TARGETS
from share_panel import SharePanel
from tour import Step, TourHost
from ui_kit import DropZone, JobHost, Player, StudioKnob, btn, heading, logbox, reveal, toggle_select_all, trash_paths


class VoiceRescuePanel(QWidget, JobHost, TourHost):
    TOUR_PAGE = "voice_rescue"
    send_to_editor = Signal(str)
    send_to_stems = Signal(str)
    batch_item = Signal(int, str, object)       # ਕਤਾਰ ਦੀ ਫਾਈਲ ਦੀ ਹਾਲਤ (ਕੰਮ ਵਾਲੇ thread ਤੋਂ)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.player = Player(self)
        self.src = self.music = None
        self.batch_files = []
        self._batch_stop = False
        self.batch_result = None
        self.batch_item.connect(self._batch_mark)
        self.cur = None
        root = QVBoxLayout(self)
        root.addLayout(self.tour_header(heading(
            "🎙 ਆਵਾਜ਼ ਬਚਾਓ · Voice Rescue",
            "ਪੁਰਾਣੇ ਗੀਤ / recording ਵਿੱਚੋਂ ਪੂਰੀ ਆਵਾਜ਼ ਕੱਢੋ, ਸ਼ੋਰ-ਗੂੰਜ-ਤਿੜਕ ਹਟਾਓ, ਫਿਰ ਹਰ ਮੰਚ ਲਈ ਤਿਆਰ ਕਰੋ")))
        sp = QSplitter(Qt.Horizontal)
        root.addWidget(sp, 1)
        left, right = self._left(), self._right()
        left.setMinimumWidth(460)
        right.setMinimumWidth(480)
        sp.addWidget(left)
        sp.addWidget(right)
        sp.setStretchFactor(0, 0)
        sp.setStretchFactor(1, 1)
        sp.setSizes([480, 680])
        self.bar = QProgressBar()
        self.bar.hide()
        self.status = QLabel("ਗੀਤ ਜਾਂ ਪੁਰਾਣੀ recording ਪਾਓ · Add a song or old recording")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#c8cbe0;font-size:11px;")
        root.addWidget(self.bar)
        root.addWidget(self.status)
        self.refresh()
        self.run_job(vr.ai_status, on_done=self._ai, on_fail=lambda m: None, busy="AI ਦੀ ਜਾਂਚ…")

    # ═════════ ਖੱਬਾ ═════════
    def _left(self):
        w = QWidget()
        L = QVBoxLayout(w)
        L.setContentsMargins(0, 0, 0, 0)
        self.drop = DropZone("⬆ ਗੀਤ / ਪੁਰਾਣੀ recording ਇੱਥੇ ਖਿੱਚੋ, ਦਬਾ ਕੇ ਚੁਣੋ ਜਾਂ ⌘V\n"
                             "Drop a song or old recording (mp3, wav, m4a, ਵੀਡੀਓ ਵੀ) — "
                             "📚 ਕਈ ਫਾਈਲਾਂ ਜਾਂ ਪੂਰਾ ਫੋਲਡਰ ਵੀ", "media", multi=True)
        self.drop.drop_label = "🎙 ਆਵਾਜ਼ ਬਚਾਓ: ਇਸ recording ਨੂੰ ਸਾਫ਼ ਕਰੋ"
        self.drop.files.connect(self._dropped)
        L.addWidget(self.drop)
        # 📚 ਕਤਾਰ (2026-11-16: UVR ਦੀ batch queue ਤੋਂ ਸਿੱਖਿਆ) — ਕਈ ਫਾਈਲਾਂ/ਫੋਲਡਰ ਛੱਡਣ ਤੇ ਦਿਸਦੀ ਹੈ
        self.batch_box = QGroupBox("📚 ਕਤਾਰ · Batch")
        bl = QVBoxLayout(self.batch_box)
        self.queue = QListWidget()
        self.queue.setMaximumHeight(150)
        bl.addWidget(self.queue)
        self.batch_auto = QCheckBox("🔍 ਹਰ ਫਾਈਲ ਦੀ ਆਪਣੀ ਜਾਂਚ — ਚੋਣਾਂ ਆਪੇ (ਸਿਫ਼ਾਰਸ਼)")
        self.batch_auto.setChecked(True)
        self.batch_auto.setToolTip("ਹਰ recording ਪਹਿਲਾਂ ਮਾਪੀ ਜਾਂਦੀ ਹੈ ਅਤੇ ਉਸਨੂੰ ਸਿਰਫ਼ ਉਹੀ ਸਫ਼ਾਈ ਮਿਲਦੀ ਹੈ ਜੋ ਉਸਨੂੰ ਚਾਹੀਦੀ ਹੈ. "
                                   "ਬੰਦ = ਹੇਠਾਂ ਵਾਲੀਆਂ ਚੋਣਾਂ ਸਭ ਤੇ ਇੱਕੋ ਜਿਹੀਆਂ.")
        bl.addWidget(self.batch_auto)
        brow = QHBoxLayout()
        self.batch_go = btn("📚 ਸਾਰੀਆਂ ਸਾਫ਼ ਕਰੋ", "#F4A848", slot=self._batch_run)
        self.batch_stop_b = btn("⏹ ਇਸ ਤੋਂ ਬਾਅਦ ਰੁਕੋ", None, tip="ਚੱਲਦੀ ਫਾਈਲ ਪੂਰੀ ਹੋ ਕੇ ਕਤਾਰ ਰੁਕ ਜਾਵੇਗੀ", slot=self._batch_halt)
        self.batch_stop_b.setEnabled(False)
        self.batch_clear_b = btn("✕ ਕਤਾਰ ਹਟਾਓ", None, slot=lambda: self._batch_set([]))
        for b in (self.batch_go, self.batch_stop_b, self.batch_clear_b):
            brow.addWidget(b)
        bl.addLayout(brow)
        self.batch_box.hide()
        L.addWidget(self.batch_box)
        self.title = QLineEdit()
        self.title.setPlaceholderText("ਨਾਂ (ਵਿਕਲਪਿਕ) · Name (optional)")
        L.addWidget(self.title)

        mg = QGroupBox("ਕੀ ਚਾਹੀਦਾ ਹੈ? · What do you want?")
        ml = QVBoxLayout(mg)
        self.mode = QButtonGroup(self)
        for i, (k, lab) in enumerate(vr.MODES.items()):
            r = QRadioButton(lab)
            r.setProperty("mode", k)
            r.setChecked(i == 0)
            self.mode.addButton(r, i)
            ml.addWidget(r)
        self.music_drop = DropZone("🎹 ਨਵਾਂ ਸੰਗੀਤ ਇੱਥੇ (ਤਾਨਪੁਰਾ, ਧੁਨ, beat…) · New music here", "audio")
        self.music_drop.drop_label = "🎹 ਇਹ ਨਵਾਂ ਸੰਗੀਤ ਸਾਫ਼ ਆਵਾਜ਼ ਹੇਠ ਲਾਓ"
        self.music_drop.files.connect(lambda fs: self._music(fs[0]))
        ml.addWidget(self.music_drop)
        self.mode.buttonClicked.connect(lambda _: self._mode_changed())
        L.addWidget(mg)

        eg = QGroupBox("ਆਵਾਜ਼ ਵੱਖ ਕਰਨ ਦਾ ਰਾਹ · Separation")
        el = QVBoxLayout(eg)
        self.engine = QComboBox()
        self.engine.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.engine.setMinimumContentsLength(18)
        for k, lab in vr.ENGINES.items():
            self.engine.addItem(lab, k)
        i = self.engine.findData("ensemble")
        if i >= 0:
            self.engine.setItemData(i, "ਦੋਵੇਂ AI (BS-Roformer ਅਤੇ demucs) ਚਲਾ ਕੇ ਔਸਤ — ਹਰ ਇੱਕ ਦੀ ਆਪਣੀ ਗ਼ਲਤੀ ਅੱਧੀ ਰਹਿ ਜਾਂਦੀ "
                                       "ਹੈ; ਸਮਾਂ ਦੁੱਗਣਾ. ਇੱਕ ਹੀ ਲੱਗਾ ਹੋਵੇ ਤਾਂ ਉਹੀ ਵਰਤਿਆ ਜਾਂਦਾ ਹੈ. (UVR ਦਾ ensemble ਵਿਚਾਰ)",
                                    Qt.ToolTipRole)
        el.addWidget(self.engine)
        self.ai_lbl = QLabel("…")
        self.ai_lbl.setWordWrap(True)
        self.ai_lbl.setStyleSheet("color:#8a8fb0;font-size:11px;")
        el.addWidget(self.ai_lbl)
        self.ai_btn = btn("📦 ਸਭ ਤੋਂ ਸਾਫ਼ AI ਲਾਓ (~2 GB) · Install best AI", None, slot=self._install_ai)
        self.ai_btn.hide()
        el.addWidget(self.ai_btn)
        L.addWidget(eg)

        cg = QGroupBox("ਸਫ਼ਾਈ · Cleaning (Preset ਚੁਣੋ ਜਾਂ ਹੇਠਾਂ ਬਦਲੋ)")
        cl = QGridLayout(cg)
        preset_row = QHBoxLayout()
        preset_row.addWidget(btn("🎵 Pure Vocal (ਅਸਲੀ)", "#00ff88",
                                 tip="ਗੀਤ ਵਿੱਚੋਂ ਆਵਾਜ਼ ਬਿਲਕੁਲ ਅਸਲੀ ਰੰਗ ਵਿੱਚ (ਬਿਨਾਂ EQ/filter ਦੇ)",
                                 slot=lambda: self._apply_preset("pure")))
        preset_row.addWidget(btn("📻 78rpm / Tape", "#F4A848",
                                 tip="ਪੁਰਾਣੀ ਕੈਸਟ ਜਾਂ ਤਵੇ ਦੀ ਖੜ-ਖੜ, ਗੂੰਜ ਤੇ ਸ਼ੋਰ ਹਟਾਓ",
                                 slot=lambda: self._apply_preset("tape")))
        preset_row.addWidget(btn("🎙 Phone / Room", "#00aaff",
                                 tip="ਫ਼ੋਨ ਜਾਂ ਕਮਰੇ ਦੀ ਰਿਕਾਰਡਿੰਗ ਸਾਫ਼ ਕਰੋ",
                                 slot=lambda: self._apply_preset("room")))
        preset_row.addWidget(btn("🏛 Katha / Darbar", "#b88cff",
                                 tip="ਕਥਾ / ਗੁਰਬਾਣੀ: DeepFilterNet3 ਪੂਰੀ ਸਫ਼ਾਈ + ਨਰਮ ਦਰਬਾਰ ਹਾਲ ਗੂੰਜ (17%) + YouTube (-14 LUFS)",
                                 slot=lambda: self._apply_preset("katha")))
        cl.addLayout(preset_row, 0, 0, 1, 2)

        self.cb = {}
        for i, (k, lab, tip, on) in enumerate([
                ("declip", "🔧 ਫਟੀ ਆਵਾਜ਼ ਠੀਕ · De-clip", "ਕੈਸਟ / mic clipping ਦੇ ਸਿਖਰ ਮੁੜ ਬਣਾਓ (adeclip)", False),
                ("hum", "⚡ ਬਿਜਲੀ ਦੀ ਗੂੰਜ · Hum", "50/60 Hz — ਸਿਰਫ਼ ਜੇ ਸੱਚਮੁੱਚ ਹੈ (ਤਾਨਪੁਰੇ ਨੂੰ ਨਹੀਂ ਛੂੰਹਦਾ)", False),
                ("clicks", "🎞 ਤਿੜਕ · Clicks", "ਪੁਰਾਣੇ ਰਿਕਾਰਡ / cassette ਦੀ ਤਿੜਕ", False),
                ("gate", "🔇 ਖ਼ਾਲੀ ਥਾਵਾਂ ਸਾਫ਼ · Gaps", "ਬੋਲਾਂ ਵਿਚਲੀਆਂ ਖ਼ਾਲੀ ਥਾਵਾਂ ਵਿੱਚ ਬਚਿਆ ਸੰਗੀਤ ਨੀਵਾਂ", False),
                ("voice_eq", "🎚 ਆਵਾਜ਼ EQ · Voice EQ", "80 Hz ਤੋਂ ਹੇਠ ਗੜਗੜ ਹਟਾਓ, ਬੋਲ ਥੋੜ੍ਹੇ ਸਾਫ਼", False),
                ("leveler", "🎚 ਬਰਾਬਰ ਆਵਾਜ਼ · Auto-Leveler", "ਧੀਮੀ ਤੇ ਉੱਚੀ ਆਵਾਜ਼ ਨੂੰ ਇੱਕੋ level ਤੇ ਰੱਖੋ (smooth broadcast AGC)", False),
                ("hybrid_denoise", "🏆 Hybrid Master (Spec80+DF10)", "Blind-test winner: Stationary Spectral 80% + Gentle 10 dB DF3 (0% syllable loss, 50x faster)", False),
                ("subfloor_polish", "✨ Sub-Floor Soft Polish", "CEDAR-style soft-knee pause whisper clean (-7.5 dB cap, zero pumping, 0% speech touched)", False),
                ("lead_isolation", "🎧 AirPods Voice Isolation (Kids/Bg Off)", "Owner-approved AirPods-style Lead Speaker Lock (Karaoke MelBand Roformer): strips kids/crowd/bg voices, 0% syllable loss", False),
                ("wpe_dereverb", "🏛 WPE De-Reverb (Zero AI)", "Deterministic mathematical room-echo cleaner (zero voice coloration)", False),
                ("ai_denoise", "🧠 AI ਸ਼ੋਰ · AI denoise", "Mel-Band Roformer Voice/Noise Separation (AI ਲੱਗਾ ਹੋਵੇ ਤਾਂ)", False),
                ("ai_dereverb", "🧠 AI ਗੂੰਜ · AI de-reverb", "ਕਮਰੇ / ਹਾਲ ਦੀ ਗੂੰਜ ਘਟਾਓ (AI)", False),
                ("archival_wav", "🏛 24-bit/48kHz Master WAV", "ਅਸਲੀ ਫਾਈਲ ਸੁਰੱਖਿਅਤ + lossless 24-bit/48kHz archival WAV", True)]):
            c = QCheckBox(lab)
            c.setToolTip(tip)
            c.setChecked(on)
            self.cb[k] = c
            cl.addWidget(c, 1 + (i // 2), i % 2)
        # 🧠 ਸ਼ੋਰ ਆਪੇ: ਖ਼ਾਲੀ ਥਾਵਾਂ ਤੋਂ ਸ਼ੋਰ ਸਿੱਖ ਕੇ, ਸਿਰਫ਼ ਇਕਸਾਰ ਸ਼ੋਰ, ਪਹਿਰੇ ਹੇਠ (engines/restore/noise_judge.py).
        # ਸ਼ੋਰ ਨਾ ਹੋਵੇ ਜਾਂ ਸੁਣਦਾ ਨਾ ਹੋਵੇ ਤਾਂ ਕੁਝ ਨਹੀਂ ਛੇੜਦਾ — ਇਸ ਲਈ Pure ਵਿੱਚ ਵੀ ਚਾਲੂ ਰਹਿ ਸਕਦਾ ਹੈ.
        self.smart = QCheckBox("🧠 ਸ਼ੋਰ ਆਪੇ, ਮਾਪ ਕੇ · Smart noise")
        self.smart.setChecked(True)
        self.smart.setToolTip(
            "ਸਿਸਟਮ ਪਹਿਲਾਂ ਮਾਪਦਾ ਹੈ: ਗਾਇਕ / ਸਾਜ਼ ਦੇ ਰੁਕਣ ਉੱਤੇ ਜੋ ਚੱਲਦਾ ਰਹੇ ਅਤੇ ਜਿਸ ਵਿੱਚ ਸੁਰ ਨਾ ਹੋਵੇ, ਉਹੀ ਸ਼ੋਰ ਹੈ\n"
            "(ਤਾਨਪੁਰਾ / ਹਾਰਮੋਨੀਅਮ ਸ਼ੋਰ ਨਹੀਂ ਗਿਣੇ ਜਾਂਦੇ). ਸਿਰਫ਼ ਇਕਸਾਰ ਸ਼ੋਰ ਹਟਦਾ ਹੈ, ਓਨਾ ਹੀ ਜਿੰਨਾ ਲੋੜ ਹੈ;\n"
            "ਸ਼ੋਰ ਸੁਣਦਾ ਨਾ ਹੋਵੇ ਤਾਂ ਕੁਝ ਨਹੀਂ ਛੇੜਦਾ. ਜੋ ਹਟਾਇਆ ਗਿਆ ਉਹ ਵੱਖਰੀ ਫਾਈਲ ਵਿੱਚ ਸੁਣ ਸਕਦੇ ਹੋ.\n\n"
            "The Studio measures first: noise is what keeps going when the performer stops and has no musical\n"
            "lines in it (tanpura / harmonium are not noise). Only steady noise is reduced, only as much as needed;\n"
            "inaudible noise is left alone. What was removed is saved as its own file so you can listen to it.")
        cl.addWidget(self.smart, 8, 0, 1, 2)
        # ── Pro 10-Knob DJ/Broadcast Voice Console (djay-Pro-inspired · drag/scroll · Right-click = MIDI Learn) ──
        knob_box = QGroupBox("🎛 Pro Voice Console (djay-Style Knobs + Instant FX · Right-click = MIDI Learn)")
        kg = QGridLayout(knob_box)
        kg.setSpacing(6)
        self.noise = StudioKnob("Noise AI", 0, 100, 0, "%", 0, "#00e5a0", midi_cc=1,
                                tip="DeepFilterNet3 AI ਸ਼ੋਰ-ਸਫ਼ਾਈ (0–100%)")
        self.reverb = StudioKnob("Reverb", 0, 30, 0, "%", 0, "#b88cff", midi_cc=2,
                                 tip="Dragonfly Hall / Warm Darbar Reverb (0–30%)")
        self.hall_size = StudioKnob("Hall Size", 0.5, 2.2, 1.15, "s", 2, "#4fc3f7", midi_cc=3,
                                    tip="ਹਾਲ ਦੀ ਗੂੰਜ ਦਾ ਸਮਾਂ (0.7s Room · 1.15s Darbar · 1.8s Large Hall)")
        self.echo_fx = StudioKnob("Echo/Delay", 0, 40, 0, "%", 0, "#26c6da", midi_cc=7,
                                  tip="DJ-style Studio Echo/Delay tail (0–40%)")
        self.voice_db = StudioKnob("Voice Vol", -12.0, 12.0, 0.0, "dB", 1, "#e23a62", midi_cc=6,
                                   tip="ਆਵਾਜ਼ ਦੀ ਉੱਚਾਈ / Volume (-12 to +12 dB)")
        self.demud = StudioKnob("Low/De-Mud", -8.0, 6.0, 0.0, "dB", 1, "#F4A848", midi_cc=8,
                                tip="280 Hz Bass / Mud cut (-3.5 dB iPhone clarity)")
        self.warmth = StudioKnob("Warmth", -6.0, 6.0, 0.0, "dB", 1, "#ffb74d", midi_cc=4,
                                 tip="220 Hz ਨਿੱਘ / ਭਾਰੀਪਣ (-6 to +6 dB)")
        self.presence = StudioKnob("Mid/Pres", -4.0, 8.0, 1.5, "dB", 1, "#ff8a65", midi_cc=5,
                                   tip="2.4–3 kHz ਬੋਲਾਂ ਦੀ ਸਾਫ਼ੀ (-4 to +8 dB)")
        self.air_db = StudioKnob("Hi/Air", -6.0, 8.0, 0.0, "dB", 1, "#80cbc4", midi_cc=9,
                                 tip="4.5 kHz ਖੁੱਲ੍ਹਾਪਣ / Crisp Air (-6 to +8 dB)")
        self.exciter = StudioKnob("Phone Air", 0, 100, 0, "%", 0, "#00ff88", midi_cc=10,
                                  tip="Harmonic Clarity Exciter (3.2–10.5 kHz — iPhone speaker loud punch!)")
        self.color_filter = StudioKnob("HPF↔LPF", -100, 100, 0, "%", 0, "#ce93d8", midi_cc=11,
                                       tip="djay-style Bi-Polar Filter: ਖੱਬੇ = Rumble Cut HPF · ਸੱਜੇ = Soft LPF")
        self.knobs = [self.noise, self.reverb, self.hall_size, self.echo_fx, self.voice_db,
                      self.demud, self.warmth, self.presence, self.air_db, self.exciter, self.color_filter]
        for idx_k, kb in enumerate(self.knobs):
            kg.addWidget(kb, idx_k // 4, idx_k % 4, Qt.AlignCenter)
        rev_row = QHBoxLayout()
        for rlab, rval, rrt in [
            ("🔇 Dry 0%", 0, 0.70),
            ("🏠 Room 10%", 10, 0.70),
            ("🏛 Darbar 17%", 17, 1.15),
            ("🌌 Deep 25%", 25, 1.80),
        ]:
            rev_row.addWidget(btn(rlab, None, tip=f"Reverb {rval}% ({rrt}s hall)",
                                  slot=lambda _=False, v=rval, t=rrt: self._set_reverb(v, t)))
        kg.addLayout(rev_row, 3, 0, 1, 4)
        fx_row = QHBoxLayout()
        fx_row.addWidget(btn("📱 iPhone Max (#3)", "#00ff88",
                             tip="Awaaz 2 Match: De-Mud -3.5 · Pres +4 · Air +3.5 · Phone Air 90% · Tight Comp",
                             slot=lambda: self._apply_voice_fx("iphone_max")))
        fx_row.addWidget(btn("🎙 Dry Broadcast", "#7fd6ff",
                             tip="Close-mic crisp podcast tone (0% echo, max clarity)",
                             slot=lambda: self._apply_voice_fx("dry_broadcast")))
        fx_row.addWidget(btn("🔄 Reset EQ/FX", None,
                             tip="ਸਾਰੇ EQ/Filter/Exciter/Echo knobs 0 ਤੇ ਵਾਪਸ",
                             slot=self._reset_voice_fx))
        kg.addLayout(fx_row, 4, 0, 1, 4)
        midi_row = QHBoxLayout()
        self.midi_btn = btn("🎹 MIDI Connect", "#00aaff",
                            tip="USB MIDI controller ਜਾਂ macOS IAC Driver (Open Stage Control) ਜੋੜੋ",
                            slot=self._connect_midi)
        self.phone_btn = btn("📱 Phone Knobs (Wi-Fi)", "#00aaff",
                             tip="ਆਪਣੇ iPhone / iPad ਤੇ Wi-Fi ਰਾਹੀਂ rotary knobs ਖੋਲ੍ਹੋ (zero install)",
                             slot=self._toggle_phone_knobs)
        midi_row.addWidget(self.midi_btn)
        midi_row.addWidget(self.phone_btn)
        kg.addLayout(midi_row, 5, 0, 1, 4)
        cl.addWidget(knob_box, 9, 0, 1, 2)
        self._init_midi_knobs()

        cl.addWidget(QLabel("ਨਵਾਂ ਸੰਗੀਤ · Music dB:"), 10, 0)
        self.music_db = QDoubleSpinBox()
        self.music_db.setRange(-30, 6)
        self.music_db.setValue(vr.MUSIC_DB["new_music"])
        cl.addWidget(self.music_db, 10, 1)
        cl.addWidget(QLabel("ਉੱਚਾਈ · Loudness:"), 11, 0)
        self.target = QComboBox()
        self.target.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.target.setMinimumContentsLength(18)
        for k, (lu, tp, note) in TARGETS.items():
            self.target.addItem(note, k)
        cl.addWidget(self.target, 11, 1)
        L.addWidget(cg)

        # 🔍 ਜਾਂਚ + ⏱ ਨਮੂਨਾ + 🎧 Blind A/B/C Test (Archival Voice Preservation Standard 2026-12-14)
        crow = QHBoxLayout()
        self.check_b = btn("🔍 ਜਾਂਚ ਕਰੋ · Check", "#7fd6ff",
                           tip="ਪਹਿਲਾਂ ਮਾਪੋ ਕੀ ਖ਼ਰਾਬ ਹੈ (ਗੂੰਜ, ਤਿੜਕ, ਸ਼ੋਰ, ਚੌੜਾਈ, ਫਟੀ ਆਵਾਜ਼) — ਫਿਰ ਸਿਰਫ਼ ਲੋੜੀਂਦੀ ਸਫ਼ਾਈ",
                           slot=self._check)
        self.prev_b = btn("⏱ 30 s ਨਮੂਨਾ · Preview", None,
                          tip="ਸਭ ਤੋਂ ਉੱਚੇ 30 ਸਕਿੰਟ ਹੀ ਇਨ੍ਹਾਂ ਚੋਣਾਂ ਨਾਲ ਸਾਫ਼ ਕਰਕੇ ਸੁਣੋ — ਪੂਰੇ ਗੀਤ ਤੋਂ ਪਹਿਲਾਂ ਪਰਖੋ",
                          slot=self._preview)
        self.blind_b = btn("🎧 Blind A/B/C", "#b88cff",
                           tip="3 ਤਰੀਕੇ (-14 LUFS) ਅੰਨ੍ਹੇ ਟੈਸਟ (Clip 1/2/3) ਵਿੱਚ ਸੁਣੋ — ਫਿਰ Winner Reveal ਕਰੋ",
                           slot=self._blind_abc)
        for b in (self.check_b, self.prev_b, self.blind_b):
            b.setEnabled(False)
            crow.addWidget(b)
        L.addLayout(crow)
        self.blind_box = QGroupBox("🎧 Blind A/B/C Test (ਪਹਿਲਾਂ ਸੁਣੋ, ਫਿਰ Reveal ਕਰੋ)")
        bbl = QVBoxLayout(self.blind_box)
        self.blind_row = QHBoxLayout()
        self.blind_btns = []
        for idx_b in range(3):
            bb = btn(f"▶ Clip {idx_b + 1}", "#00aaff", slot=lambda _=False, j=idx_b: self._play_blind(j))
            self.blind_btns.append(bb)
            self.blind_row.addWidget(bb)
        self.blind_reveal_b = btn("🔓 Reveal & Score", "#F4A848", slot=self._reveal_blind)
        self.blind_row.addWidget(self.blind_reveal_b)
        bbl.addLayout(self.blind_row)
        self.blind_lbl = QLabel("")
        self.blind_lbl.setWordWrap(True)
        self.blind_lbl.setStyleSheet("color:#c8cbe0;font-size:11px;")
        bbl.addWidget(self.blind_lbl)
        self.blind_box.hide()
        self.blind_data = None
        L.addWidget(self.blind_box)
        self.diag = QLabel("")
        self.diag.setWordWrap(True)
        self.diag.setTextFormat(Qt.RichText)
        self.diag.setStyleSheet("background:#0b0e1c;border:1px solid #22263a;border-radius:6px;padding:6px;")
        self.diag.hide()
        L.addWidget(self.diag)
        self.apply_b = btn("✅ ਸੁਝਾਅ ਲਾਓ · Apply suggestion", "#00ff88", slot=self._apply_diag)
        self.apply_b.hide()
        L.addWidget(self.apply_b)
        self.diag_data = None
        self.go = btn("🎙 ਸਾਫ਼ ਕਰੋ · Clean", "#F4A848", slot=self._go)
        self.go.setEnabled(False)
        L.addWidget(self.go)
        L.addWidget(QLabel("<b>ਪਹਿਲਾਂ ਬਚਾਈਆਂ · Library</b>"))
        self.lib = QListWidget()
        self.lib.setSelectionMode(QListWidget.ExtendedSelection)
        self.lib.setToolTip("⌘-click / Shift-click ਨਾਲ ਕਈ ਫਾਈਲਾਂ ਚੁਣੋ, ਫਿਰ 🗑 ਮਿਟਾਓ ਦਬਾਓ")
        self.lib.currentRowChanged.connect(self._select)
        drag_out(self.lib, lambda pos: (self.items[self.lib.row(self.lib.itemAt(pos))]["dir"]
                                        if self.lib.itemAt(pos) is not None else None))
        L.addWidget(self.lib, 1)
        lr = QHBoxLayout()
        lr.addWidget(btn("☑ ਸਭ", None, tip="ਸਭ ਚੁਣੋ / ਹਟਾਓ", slot=lambda: toggle_select_all(self.lib)))
        lr.addWidget(btn("🗑 ਮਿਟਾਓ", "#c83748", fg="#fff", tip="ਚੁਣੀਆਂ recordings Trash ਵਿੱਚ ਭੇਜੋ", slot=self._delete_selected))
        L.addLayout(lr)
        self._mode_changed()
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(w)
        self.left_scroll = sc
        return sc

    # ═════════ ਸੱਜਾ ═════════
    def _right(self):
        tabs = QTabWidget()
        self.rtabs = tabs
        w = QWidget()
        L = QVBoxLayout(w)
        ab = QHBoxLayout()
        ab.addWidget(btn("▶ ਪਹਿਲਾਂ · Before", "#00aaff", slot=lambda: self._play("original")))
        ab.addWidget(btn("▶ ਬਾਅਦ · After", "#00ff88", slot=lambda: self._play(self.cur and self.cur.get("final"))))
        ab.addWidget(btn("🔊 ਹਟਾਇਆ ਸ਼ੋਰ · Removed", "#F4A848",
                         tip="CEDAR Audit: ਜੋ ਸ਼ੋਰ ਹਟਾਇਆ ਗਿਆ ਉਹ ਸੁਣੋ (ਜੇ ਆਵਾਜ਼ ਸੁਣੇ ਤਾਂ ਸਫ਼ਾਈ ਵੱਧ ਹੈ)",
                         slot=lambda: self._play("noise_removed")))
        ab.addWidget(btn("⏹", None, slot=self.player.stop))
        ab.addStretch()
        ab.addWidget(btn("📂 ਫੋਲਡਰ", None, slot=lambda: self.cur and reveal(self.cur["dir"])))
        L.addLayout(ab)
        self.report = logbox(150)
        L.addWidget(self.report)
        self.grid = QGridLayout()
        self.grid.setColumnStretch(0, 1)
        gw = QWidget()
        gw.setLayout(self.grid)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(gw)
        L.addWidget(sc, 1)
        tabs.addTab(w, "🎧 ਨਤੀਜੇ · Results")
        self.share = SharePanel(compact=False)
        tabs.addTab(self.share, "📤 ਹਰ ਮੰਚ ਲਈ · Share")
        return tabs

    # ═════════ ਕੰਮ ═════════
    def _mode(self):
        b = self.mode.checkedButton()
        return b.property("mode") if b else "voice"

    def _mode_changed(self):
        nm = self._mode() == "new_music"
        self.music_drop.setEnabled(nm)
        self.music_db.setEnabled(nm)
        self.cb["gate"].setEnabled(self._mode() != "clean_song")
        self.cb["voice_eq"].setEnabled(self._mode() != "clean_song")
        self.cb["leveler"].setEnabled(self._mode() != "clean_song")
        self.reverb.setEnabled(self._mode() != "clean_song")
        self.hall_size.setEnabled(self._mode() != "clean_song")
        self.warmth.setEnabled(self._mode() != "clean_song")
        self.presence.setEnabled(self._mode() != "clean_song")
        self._ready()

    def _ready(self):
        ok = bool(self.src) and (self._mode() != "new_music" or bool(self.music))
        self.go.setEnabled(ok)
        if hasattr(self, "check_b"):
            self.check_b.setEnabled(bool(self.src))
            self.prev_b.setEnabled(ok)
            if hasattr(self, "blind_b"):
                self.blind_b.setEnabled(bool(self.src))

    # ── 🔍 ਜਾਂਚ / ⏱ ਨਮੂਨਾ ──
    def _check(self):
        if not self.src:
            return
        import repair_assistant as ra
        self.check_b.setEnabled(False)
        self.run_job(ra.diagnose, self.src, on_done=self._diag_done,
                     on_fail=lambda m: self.check_b.setEnabled(True), busy="🔍 ਜਾਂਚ ਕਰ ਰਿਹਾ ਹਾਂ…")

    def _diag_done(self, d):
        import html as _h
        self.check_b.setEnabled(True)
        self.diag_data = d
        rows = "".join(f"<div>{f['icon']} {_h.escape(f['pa'])}"
                       + (f" <span style='color:#8a8fb0'>→ {_h.escape(f['fix'])}</span>" if f.get("fix") else "")
                       + "</div>" for f in d["findings"])
        self.diag.setText(f"<b>🔍 {len(d['findings'])}-Monitor ਜਾਂਚ · Multi-Criteria Check</b>{rows}"
                          f"<div style='margin-top:4px;color:#F4A848'><b>➡ "
                          f"{_h.escape(d['summary'])}</b></div>")
        self.diag.show()
        self.apply_b.show()
        self.status.setText("🔍 " + d["summary"] + " — '✅ ਸੁਝਾਅ ਲਾਓ' ਦਬਾਓ")
        sc = getattr(self, "left_scroll", None)
        if sc is not None:                                    # ਨਤੀਜਾ ਹੇਠਾਂ ਲੁਕਿਆ ਨਾ ਰਹੇ (ਛੋਟੀ ਸਕ੍ਰੀਨ)
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: sc.ensureWidgetVisible(self.apply_b, 10, 10))

    def _apply_diag(self):
        d = self.diag_data
        if not d:
            return
        o = d["opts"]
        for k in ("declip", "hum", "clicks", "gate", "voice_eq", "leveler", "hybrid_denoise", "ai_denoise", "ai_dereverb", "archival_wav"):
            if k in self.cb and self.cb[k].isEnabled():
                self.cb[k].setChecked(bool(o.get(k, k == "archival_wav")))
        self.noise.setValue(int(round(float(o.get("noise", 0)) * 100)))
        self.smart.setChecked(bool(o.get("smart_noise", True)))
        self._set_reverb(int(round(float(o.get("reverb", 0)) * 100)), float(o.get("reverb_rt60", 1.15)))
        idx = self.target.findData(o.get("target"))
        if idx >= 0:
            self.target.setCurrentIndex(idx)
        self.status.setText(f"✅ ਸੁਝਾਅ ਲੱਗਾ: {d['preset_name']} — ਹੁਣ '⏱ 30 s ਨਮੂਨਾ' ਸੁਣੋ ਜਾਂ '🎙 ਸਾਫ਼ ਕਰੋ'")

    def _preview(self):
        if not self.src:
            return
        import repair_assistant as ra
        self.prev_b.setEnabled(False)
        self.run_job(ra.preview, self.src, self._mode(), self.music, self.engine.currentData(), self._opts(),
                     on_done=self._preview_done, on_fail=lambda m: self._ready(),
                     busy="⏱ 30 ਸਕਿੰਟ ਦਾ ਨਮੂਨਾ ਸਾਫ਼ ਹੋ ਰਿਹਾ ਹੈ…")

    def _preview_done(self, info):
        self._ready()
        self._show(info)
        a, b = info.get("preview_range", (0, 0))
        self.status.setText(f"⏱ ਨਮੂਨਾ ({int(a // 60)}:{int(a % 60):02d}–{int(b // 60)}:{int(b % 60):02d}) ਤਿਆਰ — "
                            "'▶ ਬਾਅਦ' ਸੁਣੋ. ਠੀਕ ਲੱਗੇ ਤਾਂ '🎙 ਸਾਫ਼ ਕਰੋ' ਪੂਰੇ ਗੀਤ ਲਈ")
        fin = info["files"].get(info.get("final") or "")
        if fin:
            self.player.play(fin)

    def _blind_abc(self):
        if not self.src:
            return
        import repair_assistant as ra
        self.blind_b.setEnabled(False)
        self.run_job(ra.blind_compare_3way, self.src, 30, self.reverb.value() / 100.0,
                     on_done=self._blind_done, on_fail=lambda m: self._ready(),
                     busy="🎧 3 Blind A/B/C clips ਤਿਆਰ ਹੋ ਰਹੇ ਹਨ…")

    def _blind_done(self, data):
        self._ready()
        self.blind_data = data
        self.blind_box.show()
        self.blind_lbl.setText("Clip 1, Clip 2 ਤੇ Clip 3 ਇੱਕੋ Volume (-14 LUFS) ਤੇ ਹਨ — ਬਿਨਾਂ ਨਾਂ ਵੇਖੇ ਸੁਣੋ, ਫਿਰ 🔓 Reveal & Score ਦਬਾਓ!")
        self.status.setText("🎧 Blind A/B/C Test ਤਿਆਰ — Clip 1 ਸੁਣੋ!")
        if data and data.get("clips"):
            self.player.play(data["clips"][0]["path"])

    def _play_blind(self, idx):
        if not self.blind_data or idx >= len(self.blind_data.get("clips", [])):
            return
        c = self.blind_data["clips"][idx]
        self.player.play(c["path"])
        self.status.setText(f"▶ {c['blind_id']} ਚੱਲ ਰਿਹਾ ਹੈ (-14 LUFS)…")

    def _reveal_blind(self):
        if not self.blind_data:
            return
        lines = []
        for c in self.blind_data["clips"]:
            sc = c["scorecard"]
            lines.append(
                f"{c['blind_id']} = {c['method_label']} | "
                f"Voice SIG={sc['voice_preservation_sig']} · Floor={sc['noise_floor_db']} dB · "
                f"Eaten={sc['intelligibility_eaten_pct']}% · Clip={sc['clipping_after_pct']}% · OVRL={sc['overall_ovrl']}"
            )
        self.blind_lbl.setText("\n".join(lines))
        self.status.setText("🔓 Blind A/B/C Scorecard ਖੁੱਲ੍ਹ ਗਿਆ — ਜੋ ਕੰਨਾਂ ਨੂੰ ਸਭ ਤੋਂ ਅਸਲੀ ਲੱਗਾ ਉਹੀ ਚੁਣੋ!")

    # ── 🧭 ਸੈਰ ──
    def showEvent(self, e):
        super().showEvent(e)
        self.tour_on_show()

    def tour_steps(self):
        return [
            Step(self.drop, "⬆ ਪੁਰਾਣੀ recording ਇੱਥੇ",
                 "ਇੱਕ ਗੀਤ ਛੱਡੋ, ਜਾਂ <b>ਕਈ ਫਾਈਲਾਂ / ਪੂਰਾ ਫੋਲਡਰ</b> — ਫਿਰ 📚 ਕਤਾਰ ਬਣ ਜਾਂਦੀ ਹੈ ਅਤੇ ਹਰ ਫਾਈਲ ਦੀ ਆਪਣੀ ਜਾਂਚ ਹੁੰਦੀ ਹੈ."
                 "<br><span style='color:#8a8fb0'>One recording, or many / a folder for a batch queue.</span>"),
            Step(lambda: self.mode.buttons()[0].parentWidget(), "ਕੀ ਚਾਹੀਦਾ ਹੈ?",
                 "ਸਿਰਫ਼ ਆਵਾਜ਼ ਕੱਢਣੀ ਹੈ, ਪੂਰਾ ਗੀਤ ਸਾਫ਼ ਕਰਨਾ ਹੈ, ਜਾਂ ਸਾਫ਼ ਆਵਾਜ਼ ਹੇਠ ਨਵਾਂ ਸੰਗੀਤ ਲਾਉਣਾ ਹੈ — ਇੱਥੋਂ ਚੁਣੋ."),
            Step(lambda: [self.check_b, self.prev_b], "🔍 ਪਹਿਲਾਂ ਜਾਂਚ, ਫਿਰ ⏱ ਨਮੂਨਾ",
                 "<b>ਜਾਂਚ ਕਰੋ</b> ਸੁਣ ਕੇ ਦੱਸਦਾ ਹੈ ਕੀ ਖ਼ਰਾਬ ਹੈ (ਗੂੰਜ, ਤਿੜਕ, ਸ਼ੋਰ, ਪਤਲਾਪਣ) ਅਤੇ ਸੁਝਾਅ ਇੱਕ ਕਲਿੱਕ ਨਾਲ ਲੱਗਦਾ ਹੈ. "
                 "<b>30 s ਨਮੂਨਾ</b> ਪੂਰੇ ਗੀਤ ਤੋਂ ਪਹਿਲਾਂ ਸਭ ਤੋਂ ਉੱਚਾ ਹਿੱਸਾ ਸਾਫ਼ ਕਰਕੇ ਸੁਣਾਉਂਦਾ ਹੈ."),
            Step(self.go, "🎙 ਸਾਫ਼ ਕਰੋ",
                 "ਪੂਰੀ recording ਸਾਫ਼ ਹੁੰਦੀ ਹੈ. ਅਸਲ ਫਾਈਲ ਕਦੇ ਨਹੀਂ ਬਦਲਦੀ — ਨਤੀਜਾ ਹੇਠਾਂ 'ਪਹਿਲਾਂ ਬਚਾਈਆਂ' ਵਿੱਚ ਆਉਂਦਾ ਹੈ."),
            Step(self.rtabs, "▶ ਪਹਿਲਾਂ / ਬਾਅਦ ਸੁਣੋ, 📤 ਹਰ ਮੰਚ ਲਈ",
                 "ਇੱਥੇ ਅਸਲ ਤੇ ਸਾਫ਼ ਕੀਤੀ ਆਵਾਜ਼ ਸੁਣੋ, ਰਿਪੋਰਟ ਪੜ੍ਹੋ, ਅਤੇ YouTube / Spotify / WhatsApp ਲਈ ਤਿਆਰ ਫਾਈਲਾਂ ਲਓ. "
                 "ਇੱਕ ਖੰਘ ਜਾਂ ਕਲਿੱਕ ਰਹਿ ਜਾਵੇ ਤਾਂ ਨਾਲ ਵਾਲੀ ਟੈਬ <b>🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ</b>."),
        ]

    # ── 📚 ਕਤਾਰ ──
    def _dropped(self, files):
        import batch_rescue as br
        many = br.expand(files)
        if len(many) > 1:
            self._batch_set(self.batch_files + [f for f in many if f not in self.batch_files])
        elif many:
            self._chosen(many[0])
        elif files:
            self.status.setText("⚠️ ਇਸ ਵਿੱਚ ਕੋਈ ਆਵਾਜ਼/ਵੀਡੀਓ ਫਾਈਲ ਨਹੀਂ ਮਿਲੀ")

    def _batch_set(self, files):
        self.batch_files = list(files)
        self.batch_result = None
        self.queue.clear()
        for f in self.batch_files:
            QListWidgetItem(f"⏳ {os.path.basename(f)}", self.queue)
        self.batch_box.setVisible(bool(self.batch_files))
        self.batch_go.setText(f"📚 ਸਾਰੀਆਂ ਸਾਫ਼ ਕਰੋ ({len(self.batch_files)})")
        self.batch_go.setEnabled(bool(self.batch_files))
        if self.batch_files:
            self.status.setText(f"📚 {len(self.batch_files)} ਫਾਈਲਾਂ ਕਤਾਰ ਵਿੱਚ — '📚 ਸਾਰੀਆਂ ਸਾਫ਼ ਕਰੋ' ਦਬਾਓ. "
                                "ਹੋਰ ਜੋੜਨ ਲਈ ਫਿਰ ਛੱਡੋ.")

    def _batch_mark(self, i, state, item):
        it = self.queue.item(i)
        if it is None:
            return
        mark = {"running": "▶", "done": "✅", "failed": "❌", "skipped": "⏭", "waiting": "⏳"}.get(state, "?")
        extra = ""
        if state == "done":
            extra = f"  · {item['seconds']:.0f} s" + (f" · 🔍 {item['preset']}" if item.get("preset") else "")
        elif state == "failed":
            extra = f"  · {item.get('error') or ''}"[:90]
        it.setText(f"{mark} {os.path.basename(item['file'])}{extra}")
        it.setToolTip(item.get("summary") or item.get("error") or "")
        if state == "running":
            self.queue.setCurrentRow(i)
        elif state == "done":
            self.refresh(select_dir=item.get("dir"))

    def _batch_run(self):
        if not self.batch_files:
            return
        if self._mode() == "new_music" and not self.music:
            self.status.setText("⚠️ 'ਨਵਾਂ ਸੰਗੀਤ' ਲਈ ਪਹਿਲਾਂ ਸੰਗੀਤ ਵਾਲੀ ਫਾਈਲ ਛੱਡੋ")
            return
        import batch_rescue as br
        self._batch_stop = False
        for b, on in ((self.batch_go, False), (self.batch_clear_b, False), (self.go, False), (self.batch_stop_b, True)):
            b.setEnabled(on)
        for i, f in enumerate(self.batch_files):
            self.queue.item(i).setText(f"⏳ {os.path.basename(f)}")
        self.run_job(br.run, list(self.batch_files), self._mode(), self.engine.currentData(), self._opts(),
                     self.batch_auto.isChecked(), self.music,
                     should_stop=lambda: self._batch_stop, on_item=self.batch_item.emit,
                     on_done=self._batch_done, on_fail=lambda m: self._batch_done(None),
                     busy=f"📚 {len(self.batch_files)} ਫਾਈਲਾਂ ਸਾਫ਼ ਕਰ ਰਿਹਾ ਹਾਂ…")

    def _batch_halt(self):
        self._batch_stop = True
        self.batch_stop_b.setEnabled(False)
        self.status.setText("⏹ ਚੱਲਦੀ ਫਾਈਲ ਪੂਰੀ ਹੋ ਕੇ ਕਤਾਰ ਰੁਕ ਜਾਵੇਗੀ…")

    def _batch_done(self, res):
        import batch_rescue as br
        self.batch_result = res
        self.batch_go.setEnabled(bool(self.batch_files))
        self.batch_clear_b.setEnabled(True)
        self.batch_stop_b.setEnabled(False)
        self._ready()
        if res:
            self.status.setText(br.summary_line(res) + " — ਨਤੀਜੇ ਹੇਠਾਂ 'ਪਹਿਲਾਂ ਬਚਾਈਆਂ' ਵਿੱਚ" +
                                (f" · ਰਿਪੋਰਟ: {os.path.basename(res['report'])}" if res.get("report") else ""))

    def _chosen(self, path):
        self.src = path
        self.drop.lbl.setText(f"🎵 {os.path.basename(path)}\n(ਦੂਜੀ: ਫਿਰ ਖਿੱਚੋ ਜਾਂ ਦਬਾਓ)")
        self._ready()
        self.status.setText("ਚੋਣਾਂ ਵੇਖੋ ਅਤੇ '🎙 ਸਾਫ਼ ਕਰੋ' ਦਬਾਓ · Check options and press Clean")

    def _music(self, path):
        self.music = path
        self.music_drop.lbl.setText(f"🎹 {os.path.basename(path)}")
        if self._mode() != "new_music":
            self.mode.button(2).setChecked(True)
            self._mode_changed()
        self._ready()

    def _ai(self, r):
        ok, msg = r
        self.ai_lbl.setText(msg)
        self.ai_btn.setVisible(not ok)
        for k in ("lead_isolation", "ai_denoise", "ai_dereverb"):
            self.cb[k].setEnabled(ok)

    def _install_ai(self):
        self.ai_btn.setEnabled(False)
        self.run_job(vr.install_ai, on_done=lambda m: (self.ai_btn.setEnabled(True), self._ai((True, m))),
                     on_fail=lambda m: self.ai_btn.setEnabled(True),
                     busy="📦 AI ਲੱਗ ਰਿਹਾ ਹੈ (ਕੁਝ ਮਿੰਟ, ~2 GB)…")

    def _init_midi_knobs(self):
        self.midi_bridge = None
        try:
            import midi_knobs as mk
            self.midi_bridge = mk.MidiKnobBridge(self)
            for kb in self.knobs:
                if kb.midi_cc is not None:
                    self.midi_bridge.bind(kb.midi_cc, kb)
                kb.learnRequested.connect(self.midi_bridge.start_learn)
            self.midi_bridge.preset_received.connect(self._apply_preset)
            self.midi_bridge.status_changed.connect(lambda m: hasattr(self, "status") and self.status.setText(m))
        except Exception:
            self.midi_bridge = None

    def _connect_midi(self):
        if not self.midi_bridge:
            self.status.setText("⚠️ MIDI bridge unavailable")
            return
        ok, msg = self.midi_bridge.open_midi(0)
        self.status.setText(f"🎹 MIDI ਜੁੜਿਆ: {msg}" if ok else f"⚠️ {msg}")

    def _toggle_phone_knobs(self):
        if not self.midi_bridge:
            self.status.setText("⚠️ Phone console unavailable")
            return
        if self.midi_bridge._web_server is not None:
            self.midi_bridge.stop_phone_console()
            self.phone_btn.setText("📱 Phone Knobs (Wi-Fi)")
            self.status.setText("📱 Phone Knobs ਬੰਦ")
        else:
            url = self.midi_bridge.start_phone_console(8765)
            self.phone_btn.setText("📱 Stop Phone Knobs")
            self.status.setText(f"📱 iPhone/iPad ਤੇ ਖੋਲ੍ਹੋ: {url}")

    def _set_reverb(self, pct, rt60):
        self.reverb.setValue(float(pct))
        self.hall_size.setValue(float(rt60))

    def _apply_voice_fx(self, preset_key):
        import voice_console_fx as vfx
        p = vfx.VOICE_FX_PRESETS.get(preset_key)
        if not p:
            return
        self.demud.setValue(float(p["demud_db"]))
        self.presence.setValue(float(p["presence_db"]))
        self.air_db.setValue(float(p["air_db"]))
        self.exciter.setValue(float(round(p["exciter"] * 100)))
        self.color_filter.setValue(float(p["color_filter"]))
        self.echo_fx.setValue(float(p["echo_pct"]))
        self.reverb.setValue(float(p["reverb_pct"]))
        self.cb["leveler"].setChecked(True)
        self._tight_comp_on = bool(p["tight_comp"])
        self.status.setText(f"⚡ Instant FX ਲਾਗੂ: {p['label']}")

    def _reset_voice_fx(self):
        self.demud.setValue(0.0)
        self.warmth.setValue(0.0)
        self.presence.setValue(1.5)
        self.air_db.setValue(0.0)
        self.exciter.setValue(0.0)
        self.color_filter.setValue(0.0)
        self.echo_fx.setValue(0.0)
        self._tight_comp_on = False
        self.status.setText("🔄 Voice Console EQ / Filter / Exciter / Echo reset")

    def _apply_preset(self, name):
        if name == "pure":
            for k in ("declip", "hum", "clicks", "gate", "voice_eq", "leveler",
                      "hybrid_denoise", "subfloor_polish", "lead_isolation", "wpe_dereverb", "ai_denoise", "ai_dereverb"):
                self.cb[k].setChecked(False)
            self.noise.setValue(0)
            self.smart.setChecked(True)
            self._set_reverb(0, 0.70)
            idx = self.target.findData("preserve")
            if idx >= 0:
                self.target.setCurrentIndex(idx)
            self.status.setText("🎵 Pure Vocal: ਆਵਾਜ਼ ਅਸਲੀ ਰੰਗ ਅਤੇ ਉੱਚਾਈ ਵਿੱਚ; ਸਿਰਫ਼ ਮਾਪਿਆ ਹੋਇਆ ਇਕਸਾਰ ਸ਼ੋਰ ਹਟੇਗਾ (🧠). "
                                "ਬਿਲਕੁਲ ਕੁਝ ਨਾ ਛੇੜਨਾ ਹੋਵੇ ਤਾਂ '🧠 ਸ਼ੋਰ ਆਪੇ' ਬੰਦ ਕਰੋ")
        elif name == "tape":
            for k in ("declip", "hum", "clicks", "gate", "voice_eq", "leveler", "subfloor_polish"):
                self.cb[k].setChecked(True)
            for k in ("hybrid_denoise", "lead_isolation", "wpe_dereverb", "ai_denoise", "ai_dereverb"):
                self.cb[k].setChecked(False)
            self.noise.setValue(60)
            self.smart.setChecked(False)                      # ਇਸ preset ਦੀ ਆਪਣੀ ਪੱਕੀ ਮਾਤਰਾ ਹੈ — ਦੋਹਰੀ ਸਫ਼ਾਈ ਨਾ ਹੋਵੇ
            self._set_reverb(0, 0.70)
            idx = self.target.findData("streaming")
            if idx >= 0:
                self.target.setCurrentIndex(idx)
            self.status.setText("📻 ਪੁਰਾਣੀ ਟੇਪ / ਤਵਾ: De-clip, ਖੜ-ਖੜ, ਗੂੰਜ, ਸ਼ੋਰ ਅਤੇ Sub-Floor Polish ਚਾਲੂ")
        elif name == "room":
            for k in ("declip", "hum", "clicks", "hybrid_denoise", "lead_isolation", "ai_denoise", "ai_dereverb"):
                self.cb[k].setChecked(False)
            for k in ("wpe_dereverb", "gate", "voice_eq", "leveler", "subfloor_polish"):
                self.cb[k].setChecked(True)
            self.noise.setValue(45)
            self.smart.setChecked(False)
            self._set_reverb(10, 0.70)
            idx = self.target.findData("podcast")
            if idx >= 0:
                self.target.setCurrentIndex(idx)
            self.status.setText("🎙 ਫ਼ੋਨ / ਕਮਰਾ: WPE De-Reverb + ਹਲਕੀ ਸ਼ੋਰ-ਸਫ਼ਾਈ + Sub-Floor Polish + ਬਰਾਬਰ ਆਵਾਜ਼")
        elif name == "katha":
            self.cb["declip"].setChecked(True)
            self.cb["hum"].setChecked(True)
            self.cb["clicks"].setChecked(True)
            self.cb["gate"].setChecked(False)
            self.cb["voice_eq"].setChecked(True)
            self.cb["leveler"].setChecked(True)
            self.cb["hybrid_denoise"].setChecked(True)
            self.cb["subfloor_polish"].setChecked(True)
            self.cb["lead_isolation"].setChecked(True)
            self.cb["wpe_dereverb"].setChecked(False)
            self.cb["ai_denoise"].setChecked(False)
            self.cb["ai_dereverb"].setChecked(False)
            self.cb["archival_wav"].setChecked(True)
            self.noise.setValue(0)
            self.warmth.setValue(0.4)
            self.presence.setValue(1.2)
            self.smart.setChecked(False)
            self._set_reverb(17, 1.15)
            idx = self.target.findData("youtube")
            if idx >= 0:
                self.target.setCurrentIndex(idx)
            self.status.setText("🏆 ਕਥਾ / ਦਰਬਾਰ: AirPods Voice Isolation (Kids/Bg Off) + Hybrid Master + Sub-Floor Polish (0% loss) + 17% Darbar Hall")

    def _opts(self):
        o = {k: c.isChecked() and c.isEnabled() for k, c in self.cb.items()}
        o["noise"] = self.noise.value() / 100
        # 'Clean song' reads music_noise, not noise. It was never passed, so DEFAULTS' 0.0 won and the song got no
        # hiss cleaning at all, even with the 📻 old-record preset (measured 2026-11-25: noise floor -37.7 → -33.1 dB
        # after loudness). Half the slider: preset 60 % → 0.3, the engine's documented light clean; Pure (0) → 0.
        o["music_noise"] = round(0.5 * o["noise"], 2)
        o["smart_noise"] = self.smart.isChecked()
        o["reverb"] = (self.reverb.value() / 100.0) if self.reverb.isEnabled() else 0.0
        o["reverb_rt60"] = round(float(self.hall_size.value()), 2)
        o["warmth_db"] = round(float(self.warmth.value()), 1)
        o["presence_db"] = round(float(self.presence.value()), 1)
        o["demud_db"] = round(float(self.demud.value()), 1)
        o["air_db"] = round(float(self.air_db.value()), 1)
        o["exciter"] = round(float(self.exciter.value()) / 100.0, 2)
        o["color_filter"] = round(float(self.color_filter.value()), 1)
        o["echo_pct"] = round(float(self.echo_fx.value()), 1)
        o["tight_comp"] = bool(getattr(self, "_tight_comp_on", False))
        o["voice_db"] = round(float(self.voice_db.value()), 1)
        o["music_db"] = self.music_db.value() if self._mode() == "new_music" else None
        o["target"] = self.target.currentData()
        return o

    def _go(self):
        if not self.src:
            return
        self.go.setEnabled(False)
        self.run_job(vr.rescue, self.src, self.title.text().strip() or None, self._mode(), self.music,
                     self.engine.currentData(), self._opts(), on_done=self._done,
                     on_fail=lambda m: self._ready(), busy="🎙 ਸਾਫ਼ ਕਰ ਰਿਹਾ ਹਾਂ…")

    def _done(self, info):
        self._ready()
        self.refresh(select_dir=info["dir"])
        self.status.setText(f"✅ ਤਿਆਰ ({info['seconds']} s) — '▶ ਬਾਅਦ' ਸੁਣੋ, ਫਿਰ '📤 ਹਰ ਮੰਚ ਲਈ'")

    # ── ਲਾਇਬ੍ਰੇਰੀ / ਨਤੀਜੇ ──
    def refresh(self, select_dir=None):
        self.items = vr.list_library()
        self.lib.blockSignals(True)
        self.lib.clear()
        for it in self.items:
            QListWidgetItem(f"{it['title']}\n   {it['created']} · {vr.MODES.get(it['mode'], it['mode']).split('·')[0]}",
                            self.lib)
        self.lib.blockSignals(False)
        idx = next((i for i, it in enumerate(self.items) if it["dir"] == select_dir), 0 if self.items else -1)
        if idx >= 0:
            self.lib.setCurrentRow(idx)
            self._select(idx)
        else:
            self.cur = None

    def _delete_selected(self):
        rows = sorted({self.lib.row(it) for it in self.lib.selectedItems()})
        paths = [self.items[r]["dir"] for r in rows if 0 <= r < len(self.items) and self.items[r].get("dir")]
        if not paths:
            self.status.setText("ਪਹਿਲਾਂ ਸੂਚੀ ਵਿੱਚੋਂ ਫਾਈਲ ਚੁਣੋ")
            return
        self.player.stop()
        deleted = trash_paths(self, paths)
        if deleted:
            self.status.setText(f"🗑 {len(deleted)} ਫਾਈਲਾਂ Trash ਵਿੱਚ ਭੇਜ ਦਿੱਤੀਆਂ")
            self.refresh()

    def _select(self, i):
        if not 0 <= i < len(self.items):
            return
        self._show(self.items[i])

    def _show(self, it):
        self.cur = it
        try:
            self.report.setPlainText(vr.report_text(it))
        except Exception as e:
            self.report.setPlainText(str(e))
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        order = [it.get("final"), (it.get("final") or "") + "_mp3", "voice_clean", "music_clean", "voice_raw", "original"]
        keys = [k for k in order if k in it["files"]] + [k for k in it["files"] if k not in order]
        for r, k in enumerate(keys):
            p = it["files"][k]
            lab = it.get("labels", {}).get(k, k)
            star = k == it.get("final")
            self.grid.addWidget(QLabel(("<b>" if star else "") + lab + ("</b>" if star else "") +
                                       f"<br><span style='color:#8a8fb0;font-size:11px'>{os.path.basename(p)}</span>"), r, 0)
            self.grid.addWidget(btn("▶", "#00aaff", slot=lambda _=0, q=p: self.player.play(q)), r, 1)
            dl = btn("⬇ ਸੇਵ", "#00ff88", tip="ਸੇਵ ਕਰੋ — ਜਾਂ ਖਿੱਚ ਕੇ ਬਾਹਰ ਛੱਡੋ", slot=lambda _=0, q=p: self._save(q))
            drag_out(dl, lambda q=p: q)
            self.grid.addWidget(dl, r, 2)
            self.grid.addWidget(btn("📋", None, tip="ਕਾਪੀ → Finder / WhatsApp ਵਿੱਚ ⌘V",
                                    slot=lambda _=0, q=p: copy_files([q]) and self.status.setText(f"📋 {os.path.basename(q)}")), r, 3)
            self.grid.addWidget(btn("✂️", None, tip="Editor ਵਿੱਚ", slot=lambda _=0, q=p: self.send_to_editor.emit(q)), r, 4)
            self.grid.addWidget(btn("📤", None, tip="ਇਸ ਤੋਂ ਹਰ ਮੰਚ ਦੀਆਂ ਫਾਈਲਾਂ",
                                    slot=lambda _=0, q=p: self._to_share(q)), r, 5)
        fin = it["files"].get(it.get("final") or "")
        if fin:
            self.share.set_source(fin, it.get("title"))

    def _play(self, key):
        if self.cur and key in self.cur["files"]:
            self.player.play(self.cur["files"][key])

    def _save(self, p):
        from ui_kit import save_copy
        save_copy(self, p)

    def _to_share(self, p):
        self.share.set_source(p, self.cur.get("title") if self.cur else None)
        self.rtabs.setCurrentWidget(self.share)

    def drop_actions(self, paths, url, text):
        return self.share.drop_actions(paths, url, text)

    def shutdown(self):
        try:
            self.player.stop()
        except Exception:
            pass
