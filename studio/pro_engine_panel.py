# -*- coding: utf-8 -*-
"""
pro_engine_panel.py — ⚙️ Pro Engine tab
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਨਵੇਂ engines ਇੱਕ ਥਾਂ:
  🥁 ਸਾਜ਼       — physical-model / ਅਸਲ samples ਸੁਣੋ, sequencer kit, sample recorder
  🎚 Master     — LUFS/true-peak ਮਾਪ, ਪਲੇਟਫਾਰਮ ਅਨੁਸਾਰ mastering, VST3/AU plugins
  🧹 AI ਸਫ਼ਾਈ   — DeepFilterNet → noisereduce → built-in
  🎹 MIDI       — sequencer → .mid, .mid → sequencer, ਲਾਈਵ keyboard/pad
  🎼 ਰਾਗ v3     — ਚਲਣ ਅਧਾਰਿਤ ਰਾਗ ਪਛਾਣ + ਆਪਣੀਆਂ recordings ਤੇ ਸ਼ੁੱਧਤਾ ਮਾਪ
  🗣 IndicF5    — ਪੰਜਾਬੀ voice-cloning (ਤੁਹਾਡੇ .venv_indicf5 ਰਾਹੀਂ)
  🛡 Ark 3-2-1  — ਬਾਹਰੀ disk/cloud backup, ਹਰ ਕਾਪੀ ਦੀ ਪਰਖ
  🩺 ਸਿਹਤ       — doctor.py ਦੀ ਪੂਰੀ ਰਿਪੋਰਟ

main_v5.py:
    from pro_engine_panel import ProEnginePanel
    self.pro_engine = ProEnginePanel()
    self.pro_engine.pattern_provider = lambda: (patterns, bpm)
    self.pro_engine.beat_ready.connect(self._apply_clone)
"""

# ── ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ ਲੱਭੋ ਤਾਂ ਜੋ ਇਹ ਫਾਈਲ ਕਿਤੋਂ ਵੀ ਸਿੱਧੀ ਚੱਲੇ (2026-10 ਢਾਂਚਾ, amrit_paths.py ਵੇਖੋ) ──
import os as _amrit_os, sys as _amrit_sys
_amrit_root = _amrit_os.path.dirname(_amrit_os.path.abspath(__file__))
while not _amrit_os.path.exists(_amrit_os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != _amrit_os.path.dirname(_amrit_root):
    _amrit_root = _amrit_os.path.dirname(_amrit_root)
if _amrit_root not in _amrit_sys.path:
    _amrit_sys.path.insert(0, _amrit_root)
import amrit_paths  # noqa: E402,F401
# ─────────────────────────────────────────────────────────────────────────────────────────
import os, sys, subprocess, traceback
import numpy as np
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QLabel, QTextEdit,
                               QComboBox, QFileDialog, QTabWidget, QLineEdit, QCheckBox, QListWidget,
                               QProgressBar, QSpinBox)
from PySide6.QtCore import Qt, QThread, Signal

HERE = str(amrit_paths.ROOT)   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (pro_outputs/, sounds/, amrit_ark/ ਇੱਥੇ)
OUT_DIR = os.path.join(HERE, "pro_outputs")
SR = 44100


class Job(QThread):
    """ਕੋਈ ਵੀ ਭਾਰੀ ਕੰਮ background ਵਿੱਚ; ਨਤੀਜਾ/ਗ਼ਲਤੀ signal ਨਾਲ GUI ਤੇ."""
    done = Signal(object)
    fail = Signal(str)
    progress = Signal(int, str)

    def __init__(self, fn, *a, **k):
        super().__init__()
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
        self.fn, self.a, self.k = fn, a, k

    def run(self):
        try:
            self.done.emit(self.fn(*self.a, **self.k))
        except Exception as e:
            self.fail.emit(f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=2)}")


def _box():
    t = QTextEdit()
    t.setReadOnly(True)
    t.setStyleSheet("background:#080810;color:#d0d0e0;font-size:11px;"
                    "font-family:Menlo,'Courier New';border:1px solid #1e1e2e;")
    return t


def _btn(text, color="#00aaff", fg="#000"):
    b = QPushButton(text)
    b.setStyleSheet(f"background:{color};color:{fg};font-weight:bold;"
                    "border-radius:4px;padding:6px 10px;")
    return b


def _pick(parent, title, filt="Audio (*.wav *.mp3 *.flac *.ogg *.m4a *.aiff)"):
    p, _ = QFileDialog.getOpenFileName(parent, title, os.path.expanduser("~"), filt)
    return p


class ProEnginePanel(QWidget):
    beat_ready = Signal(dict)          # MIDI import → Sequencer

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pattern_provider = None       # main_v5 ਦਿੰਦਾ ਹੈ: () -> (patterns, bpm)
        self._jobs = []
        self._bank = None
        self._rt = None
        self._midi_live = None
        self._ark = None
        self._f5 = None
        os.makedirs(OUT_DIR, exist_ok=True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        tabs = QTabWidget()
        for name, fn in [("🥁 ਸਾਜ਼", self._tab_instruments), ("🎚 Master", self._tab_master),
                         ("🧹 AI ਸਫ਼ਾਈ", self._tab_denoise), ("🎹 MIDI", self._tab_midi),
                         ("🎼 ਰਾਗ v3", self._tab_raag), ("🗣 IndicF5", self._tab_f5),
                         ("🛡 Ark 3-2-1", self._tab_ark), ("🩺 ਸਿਹਤ", self._tab_health)]:
            try:
                tabs.addTab(fn(), name)
            except Exception as e:                    # ਇੱਕ ਹਿੱਸਾ ਟੁੱਟੇ ਤਾਂ ਬਾਕੀ ਚੱਲਣ
                w = QLabel(f"⚠️ {name} ਲੋਡ ਨਹੀਂ ਹੋਇਆ: {e}")
                w.setWordWrap(True)
                tabs.addTab(w, name)
        lay.addWidget(tabs)

    # ── ਸਾਂਝਾ ──
    def _run(self, box, fn, *a, on_done=None, **k):
        j = Job(fn, *a, **k)
        j.done.connect(on_done or (lambda r: box.append(f"✅ {r}")))
        j.fail.connect(lambda e: box.append(f"❌ {e}"))
        j.finished.connect(lambda: self._jobs.remove(j) if j in self._jobs else None)
        self._jobs.append(j)
        j.start()
        return j

    def bank(self):
        if self._bank is None:
            from instrument_engine import InstrumentBank
            self._bank = InstrumentBank(os.path.join(HERE, "instruments"))
        return self._bank

    def rt(self):
        """Preview ਲਈ ਆਪਣਾ real-time engine (ਨਾ ਚੱਲੇ ਤਾਂ None)."""
        if self._rt is None:
            try:
                from realtime_engine import RealtimeEngine, SD_OK
                if SD_OK:
                    self._rt = RealtimeEngine(blocksize=256)
                    self._rt.start()
            except Exception as e:
                print(f"[ProEngine] RT: {e}")
                self._rt = False
        return self._rt or None

    def _audition(self, y, name, box):
        """ਆਵਾਜ਼ ਵਜਾਓ (speakers) + WAV ਸੇਵ."""
        import soundfile as sf
        path = os.path.join(OUT_DIR, f"preview_{name}.wav")
        sf.write(path, np.asarray(y, dtype=np.float32), SR)
        rt = self.rt()
        if rt is not None:
            rt.load_sample(name, y)
            rt.trigger(name, 1.0)
            box.append(f"🔊 {name} — {len(y)/SR:.2f}s (ਵੱਜਿਆ + {os.path.basename(path)})")
        else:
            box.append(f"💾 {path} (speakers ਲਈ: pip install sounddevice)")

    # ═══ 🥁 ਸਾਜ਼ ═══════════════════════════════════════════════════
    def _tab_instruments(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(QLabel("ਹਰ ਸਾਜ਼: ਅਸਲ samples (instruments/<ਸਾਜ਼>/) ਹੋਣ ਤਾਂ ਉਹ, "
                           "ਨਹੀਂ ਤਾਂ physical model. ਸਰੋਤ ਹਰ ਸਾਜ਼ ਨਾਲ ਲਿਖਿਆ ਹੈ."))
        g = QGridLayout()
        self.ins_cb = QComboBox()
        self.ins_art = QComboBox(); self.ins_art.setEditable(True)
        self.ins_oct = QSpinBox(); self.ins_oct.setRange(-2, 2)
        g.addWidget(QLabel("ਸਾਜ਼:"), 0, 0); g.addWidget(self.ins_cb, 0, 1)
        g.addWidget(QLabel("ਬੋਲ/ਸਵਰ:"), 0, 2); g.addWidget(self.ins_art, 0, 3)
        g.addWidget(QLabel("ਸਪਤਕ:"), 0, 4); g.addWidget(self.ins_oct, 0, 5)
        l.addLayout(g)
        row = QHBoxLayout()
        play = _btn("▶ ਵਜਾਓ", "#00ff88")
        kit = _btn("🧰 Sequencer kit ਬਣਾਓ (sounds/)", "#ffcc00")
        rescan = _btn("🔄 samples ਦੁਬਾਰਾ ਲੱਭੋ", "#333", "#ddd")
        row.addWidget(play); row.addWidget(kit); row.addWidget(rescan)
        l.addLayout(row)
        l.addWidget(QLabel("<b>🎙 Sample Recorder</b> — ਢੋਲੀ/ਤਬਲਾ ਵਾਦਕ ਇੱਕ ਬੋਲ 8-10 ਵਾਰ "
                           "ਵਜਾਵੇ; ਹਰ ਥਾਪ ਆਪੇ ਵੱਖ ਹੋ ਕੇ ਸਾਜ਼ ਬਣਦੀ ਹੈ."))
        r2 = QGridLayout()
        self.rec_inst = QLineEdit("tabla"); self.rec_art = QLineEdit("Na")
        self.rec_player = QLineEdit(); self.rec_player.setPlaceholderText("ਵਾਦਕ ਦਾ ਨਾਮ")
        self.rec_lic = QComboBox(); self.rec_lic.addItems(
            ["CC-BY-4.0", "CC0", "ਨਿੱਜੀ (ਸਿਰਫ਼ ਮੇਰੇ ਲਈ)", "ਪਰਿਵਾਰ ਦੀ ਇਜਾਜ਼ਤ"])
        for i, (lab, wd) in enumerate([("ਸਾਜ਼", self.rec_inst), ("ਬੋਲ", self.rec_art),
                                       ("ਵਾਦਕ", self.rec_player), ("License", self.rec_lic)]):
            r2.addWidget(QLabel(lab), 0, 2 * i); r2.addWidget(wd, 0, 2 * i + 1)
        l.addLayout(r2)
        r3 = QHBoxLayout()
        rec = _btn("⏺ 20s ਰਿਕਾਰਡ ਕਰੋ", "#ff3366", "#fff")
        sl = _btn("✂️ ਰਿਕਾਰਡਿੰਗ ਫਾਈਲ ਤੋਂ ਥਾਪਾਂ ਕੱਟੋ", "#aa44ff", "#fff")
        r3.addWidget(rec); r3.addWidget(sl)
        l.addLayout(r3)
        self.ins_box = _box(); l.addWidget(self.ins_box, 1)

        def refresh():
            b = self.bank()
            self.ins_cb.blockSignals(True); self.ins_cb.clear()
            for info in b.list_instruments():
                self.ins_cb.addItem(f"{info['name']}  [{info['source']}]", info)
            self.ins_cb.blockSignals(False)
            on_inst()

        def on_inst():
            info = self.ins_cb.currentData() or {}
            self.ins_art.clear()
            if info.get("articulations"):
                self.ins_art.addItems([str(a) for a in info["articulations"]])
            elif info.get("strokes"):
                self.ins_art.addItems(info["strokes"])
            elif info.get("pitched"):
                self.ins_art.addItems(["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni",
                                       "re", "ga", "Ma#", "dha", "ni"])

        def do_play():
            info = self.ins_cb.currentData() or {}
            name, art = info.get("name"), self.ins_art.currentText()
            if not name:
                return
            b = self.bank()
            pitched = info.get("pitched") or (info.get("source") == "samples"
                                              and art in ("Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni"))
            y = (b.play(name, swar=art, octave=self.ins_oct.value()) if pitched
                 else b.play(name, stroke=art or None))
            self._audition(y, f"{name}_{art}", self.ins_box)

        def do_kit():
            r = self.bank().export_sequencer_kit(os.path.join(HERE, "sounds"))
            self.ins_box.append(f"🧰 Sequencer kit: {r}\n   (studio ਮੁੜ ਚਲਾਓ ਤਾਂ sequencer ਇਹ ਵਰਤੇਗਾ)")

        def do_rec():
            from instrument_engine import SampleRecorder
            path = os.path.join(OUT_DIR, f"take_{self.rec_inst.text()}_{self.rec_art.text()}.wav")
            self.ins_box.append("⏺ 20 ਸਕਿੰਟ ਰਿਕਾਰਡਿੰਗ... (Mac: Microphone ਇਜਾਜ਼ਤ ਚਾਹੀਦੀ)")
            self._run(self.ins_box, SampleRecorder(os.path.join(HERE, "instruments")).record,
                      20, path, on_done=lambda p: (self.ins_box.append(f"✅ {p} — ਹੁਣ ✂️ ਦਬਾਓ"),
                                                   setattr(self, "_last_take", p)))

        def do_slice():
            from instrument_engine import SampleRecorder
            path = getattr(self, "_last_take", None) or _pick(self, "ਰਿਕਾਰਡਿੰਗ ਚੁਣੋ")
            if not path:
                return
            self._last_take = None
            rec = SampleRecorder(os.path.join(HERE, "instruments"))
            self._run(self.ins_box, rec.slice_take, path, self.rec_inst.text().strip().lower(),
                      self.rec_art.text().strip(), player=self.rec_player.text().strip(),
                      license=self.rec_lic.currentText(),
                      on_done=lambda r: (self.ins_box.append(f"✂️ {r}"), self.bank().rescan(),
                                         refresh()))

        self.ins_cb.currentIndexChanged.connect(lambda _: on_inst())
        play.clicked.connect(lambda: self._safe(do_play, self.ins_box))
        kit.clicked.connect(lambda: self._safe(do_kit, self.ins_box))
        rescan.clicked.connect(lambda: self._safe(lambda: (self.bank().rescan(), refresh()),
                                                  self.ins_box))
        rec.clicked.connect(lambda: self._safe(do_rec, self.ins_box))
        sl.clicked.connect(lambda: self._safe(do_slice, self.ins_box))
        self._safe(refresh, self.ins_box)
        return w

    def _safe(self, fn, box):
        try:
            fn()
        except Exception as e:
            box.append(f"❌ {type(e).__name__}: {e}")

    # ═══ 🎚 MASTER ═══════════════════════════════════════════════
    def _tab_master(self):
        from pro_mixer import LoudnessMeter
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(QLabel("LUFS = ਪਲੇਟਫਾਰਮ ਜਿਸ ਪੈਮਾਨੇ ਨਾਲ ਉੱਚੀ/ਹੌਲੀ ਮਾਪਦੇ ਹਨ. "
                           "ਗ਼ਲਤ ਪੱਧਰ → YouTube/Spotify ਆਪੇ ਬਦਲ ਦਿੰਦੇ ਹਨ."))
        row = QHBoxLayout()
        self.m_target = QComboBox()
        for k, (lu, tp) in LoudnessMeter.TARGETS.items():
            self.m_target.addItem(f"{k}  ({lu} LUFS, {tp} dBTP)", k)
        self.m_style = QComboBox(); self.m_style.addItems(["glue", "gentle", "loud", "none"])
        row.addWidget(QLabel("ਮੰਜ਼ਿਲ:")); row.addWidget(self.m_target, 1)
        row.addWidget(QLabel("ਢੰਗ:")); row.addWidget(self.m_style)
        l.addLayout(row)
        r2 = QHBoxLayout()
        meas = _btn("📏 ਫਾਈਲ ਮਾਪੋ", "#00aaff")
        mast = _btn("🎚 Master ਕਰੋ", "#ff3366", "#fff")
        plug = _btn("🔌 Plugins (VST3/AU) ਲੱਭੋ", "#333", "#ddd")
        r2.addWidget(meas); r2.addWidget(mast); r2.addWidget(plug)
        l.addLayout(r2)
        self.m_box = _box(); l.addWidget(self.m_box, 1)

        def measure(path):
            from pro_mixer import load_audio
            y, sr = load_audio(path)
            lm = LoudnessMeter(sr)
            m = lm.measure(y)
            return m, lm.verdict(m, self.m_target.currentData())

        def show(res, title):
            m, v = res
            self.m_box.append(f"\n{title}\n  {m['lufs']} LUFS | TP {m['true_peak_dbtp']} dBTP | "
                              f"LRA {m['lra']} LU | {m['duration']}s")
            for s in v:
                self.m_box.append("  " + s)

        def do_meas():
            p = _pick(self, "ਮਾਪਣ ਲਈ ਫਾਈਲ")
            if p:
                self._run(self.m_box, measure, p,
                          on_done=lambda r: show(r, f"📏 {os.path.basename(p)}"))

        def do_master():
            p = _pick(self, "Master ਕਰਨ ਲਈ ਫਾਈਲ")
            if not p:
                return
            from pro_mixer import master_file
            tgt = self.m_target.currentData()
            out = os.path.join(OUT_DIR, os.path.splitext(os.path.basename(p))[0]
                               + f"_{tgt}.wav")
            self.m_box.append(f"⏳ Mastering → {tgt}...")

            def job():
                master_file(p, out, target=tgt, style=self.m_style.currentText())
                return out, measure(out)
            self._run(self.m_box, job, on_done=lambda r: show(r[1], f"🎚 ਤਿਆਰ: {r[0]}"))

        def do_plug():
            from pro_mixer import PluginHost
            found = PluginHost().scan()
            self.m_box.append(f"🔌 {len(found)} plugins:")
            for f in found[:60]:
                self.m_box.append(f"   {f}")
            if not found:
                self.m_box.append("   (ਕੋਈ ਨਹੀਂ — Mac ਤੇ /Library/Audio/Plug-Ins ਵਿੱਚ ਹੁੰਦੇ ਹਨ)")

        meas.clicked.connect(do_meas)
        mast.clicked.connect(do_master)
        plug.clicked.connect(lambda: self._safe(do_plug, self.m_box))
        return w

    # ═══ 🧹 AI ਸਫ਼ਾਈ ══════════════════════════════════════════════
    def _tab_denoise(self):
        from neural_engines import Denoiser, NeuralStatus
        w = QWidget(); l = QVBoxLayout(w)
        st = NeuralStatus.report()
        l.addWidget(QLabel("ਮੌਜੂਦ: " + ", ".join(f"{'✅' if v else '—'} {k}"
                                                   for k, v in st.items())))
        row = QHBoxLayout()
        self.d_eng = QComboBox(); self.d_eng.addItems(["auto"] + Denoiser().available())
        self.d_str = QSpinBox(); self.d_str.setRange(10, 100); self.d_str.setValue(80)
        self.d_str.setSuffix("% ਜ਼ੋਰ")
        go = _btn("🧹 ਫਾਈਲ ਸਾਫ਼ ਕਰੋ", "#00ff88")
        row.addWidget(QLabel("Engine:")); row.addWidget(self.d_eng)
        row.addWidget(self.d_str); row.addWidget(go)
        l.addLayout(row)
        l.addWidget(QLabel("ਸਲਾਹ: ਪਹਿਲਾਂ ਛੋਟੇ ਹਿੱਸੇ ਤੇ ਸੁਣ ਕੇ ਪਰਖੋ. ਗਾਇਕੀ ਤੇ ਜ਼ਿਆਦਾ ਜ਼ੋਰ "
                           "ਆਵਾਜ਼ ਨੂੰ ਪਤਲਾ ਕਰ ਸਕਦਾ ਹੈ. ਅਸਲ ਫਾਈਲ ਕਦੇ ਨਹੀਂ ਬਦਲਦੀ."))
        self.d_box = _box(); l.addWidget(self.d_box, 1)

        def floor_db(y):
            fr = 2048
            n = len(y) // fr
            if n < 4:
                return float("nan")
            rms = np.sqrt(np.mean(y[:n * fr].reshape(n, fr) ** 2, axis=1)) + 1e-9
            return 20 * np.log10(np.percentile(rms, 10))

        def job(p, eng, strength):
            import soundfile as sf
            y, sr = sf.read(p, dtype="float32", always_2d=True)
            y = y.mean(axis=1)
            clean, used = Denoiser(prefer=eng).denoise(y, sr, strength)
            out = os.path.join(OUT_DIR, os.path.splitext(os.path.basename(p))[0] + "_clean.wav")
            sf.write(out, clean, sr, subtype="PCM_24")
            return out, used, floor_db(y), floor_db(clean)

        def go_():
            p = _pick(self, "ਸਾਫ਼ ਕਰਨ ਲਈ ਫਾਈਲ")
            if not p:
                return
            self.d_box.append(f"⏳ {os.path.basename(p)} ...")
            self._run(self.d_box, job, p, self.d_eng.currentText(), self.d_str.value() / 100,
                      on_done=lambda r: self.d_box.append(
                          f"✅ {r[0]}\n   engine: {r[1]} | ਸ਼ੋਰ ਦਾ ਫ਼ਰਸ਼: {r[2]:.1f} → "
                          f"{r[3]:.1f} dB ({r[2]-r[3]:+.1f} dB)"))
        go.clicked.connect(go_)
        return w

    # ═══ 🎹 MIDI ════════════════════════════════════════════════
    def _tab_midi(self):
        import midi_io
        w = QWidget(); l = QVBoxLayout(w)
        if not midi_io.MIDO_OK:
            l.addWidget(QLabel("⚠️ pip install mido  (ਲਾਈਵ keyboard ਲਈ: python-rtmidi)"))
        row = QHBoxLayout()
        ex = _btn("💾 Sequencer → .mid", "#ffcc00")
        im = _btn("📂 .mid → Sequencer", "#00aaff")
        row.addWidget(ex); row.addWidget(im)
        self.midi_bars = QSpinBox(); self.midi_bars.setRange(1, 64); self.midi_bars.setValue(4)
        self.midi_bars.setSuffix(" bars")
        row.addWidget(self.midi_bars)
        l.addLayout(row)
        r2 = QHBoxLayout()
        self.midi_ports = QComboBox()
        scan = _btn("🔍 MIDI ਜੰਤਰ", "#333", "#ddd")
        conn = _btn("🔌 ਲਾਈਵ ਜੋੜੋ", "#00ff88")
        self.midi_mel = QComboBox(); self.midi_mel.addItems(
            ["(ਸਿਰਫ਼ drums)", "sitar", "tumbi", "sarangi", "violin", "bansuri", "algoze", "harmonium", "guitar", "mandolin", "casio", "bass"])
        r2.addWidget(self.midi_ports, 1); r2.addWidget(scan)
        r2.addWidget(QLabel("ਸੁਰੀਲਾ ਸਾਜ਼:")); r2.addWidget(self.midi_mel); r2.addWidget(conn)
        l.addLayout(r2)
        self.midi_box = _box(); l.addWidget(self.midi_box, 1)
        self.midi_box.append("Drum pad ਨੋਟ: " + ", ".join(f"{k}={v}" for k, v in
                                                          midi_io.DRUM_MAP.items()))

        def do_export():
            if not self.pattern_provider:
                self.midi_box.append("⚠️ Sequencer ਨਾਲ ਜੁੜਿਆ ਨਹੀਂ"); return
            pats, bpm = self.pattern_provider()
            p, _ = QFileDialog.getSaveFileName(self, "MIDI ਸੇਵ",
                                               os.path.join(OUT_DIR, "amrit_beat.mid"), "MIDI (*.mid)")
            if p:
                midi_io.export_patterns(pats, bpm, p, bars=self.midi_bars.value())
                self.midi_box.append(f"✅ {p} — {len(pats)} ਸਾਜ਼, {bpm} BPM")

        def do_import():
            p = _pick(self, "MIDI ਫਾਈਲ", "MIDI (*.mid *.midi)")
            if not p:
                return
            r = midi_io.import_midi(p)
            self.midi_box.append(f"📂 {os.path.basename(p)}: {r['bpm']} BPM, "
                                 f"{len(r['notes'])} ਨੋਟ, tracks {r['tracks']}")
            if r["patterns"]:
                self.beat_ready.emit({"bpm": r["bpm"], "patterns": r["patterns"],
                                      "active_instruments": list(r["patterns"]),
                                      "title": f"MIDI: {os.path.basename(p)}",
                                      "source": "midi"})
                self.midi_box.append(f"   → Sequencer: {list(r['patterns'])}")
            else:
                mel = [n for n in r["notes"] if n["channel"] != 9][:24]
                self.midi_box.append("   (drum ਨੋਟ ਨਹੀਂ) ਸੁਰ: " + " ".join(n["swar"] for n in mel))

        def do_scan():
            self.midi_ports.clear()
            self.midi_ports.addItems(midi_io.MidiLive.ports())

        def do_conn():
            rt = self.rt()
            if rt is None:
                self.midi_box.append("⚠️ Real-time engine ਨਹੀਂ (pip install sounddevice)"); return
            if not rt.samples:
                rt.load_kit(self.bank())
            mel = self.midi_mel.currentText()
            live = midi_io.MidiLive(rt, None if mel.startswith("(") else mel, bank=self.bank())
            name = live.open(self.midi_ports.currentText() or None)
            self._midi_live = live
            self.midi_box.append(f"🔌 ਜੁੜਿਆ: {name} — ਵਜਾਓ!")

        ex.clicked.connect(lambda: self._safe(do_export, self.midi_box))
        im.clicked.connect(lambda: self._safe(do_import, self.midi_box))
        scan.clicked.connect(lambda: self._safe(do_scan, self.midi_box))
        conn.clicked.connect(lambda: self._safe(do_conn, self.midi_box))
        return w

    # ═══ 🎼 ਰਾਗ v3 ══════════════════════════════════════════════
    def _tab_raag(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(QLabel("ਚਲਣ ਅਧਾਰਿਤ: ਸਵਰ-ਭਾਰ + ਵਾਦੀ/ਸੰਵਾਦੀ + ਆਰੋਹ/ਅਵਰੋਹ + ਪਕੜ. "
                           "ਵਧੀਆ ਨਤੀਜਾ: ਇਕੱਲੀ ਗਾਇਕੀ/ਸਾਜ਼ (ਜਾਂ vocals stem), Sa ਦੱਸ ਕੇ."))
        row = QHBoxLayout()
        self.r_sa = QComboBox()
        self.r_sa.addItems(["auto (ਅੰਦਾਜ਼ਾ)", "C", "C#", "D", "D#", "E", "F", "F#", "G",
                            "G#", "A", "A#", "B"])
        go = _btn("🎼 ਰਾਗ ਪਛਾਣੋ", "#aa44ff", "#fff")
        ev = _btn("📊 ਫੋਲਡਰ ਤੇ ਸ਼ੁੱਧਤਾ ਮਾਪੋ", "#333", "#ddd")
        row.addWidget(QLabel("Sa:")); row.addWidget(self.r_sa); row.addWidget(go); row.addWidget(ev)
        l.addLayout(row)
        self.r_box = _box(); l.addWidget(self.r_box, 1)
        self.r_box.append("ਸ਼ੁੱਧਤਾ ਮਾਪਣ ਲਈ: ਫੋਲਡਰ ਵਿੱਚ ਫਾਈਲਾਂ ਦੇ ਨਾਮ ਰਾਗ ਨਾਲ ਸ਼ੁਰੂ ਹੋਣ "
                          "(yaman_01.wav, bhairavi_alap.mp3). ਇਹੀ ਅਸਲ ਪਰਖ ਹੈ.")

        def sa_hz():
            t = self.r_sa.currentText()
            if t.startswith("auto"):
                return None
            import librosa
            return float(librosa.note_to_hz(t + "4"))

        def job(p, sa):
            import librosa
            y, sr = librosa.load(p, sr=22050, mono=True)
            from raag_engine import identify
            return identify(y, sr, sa_hz=sa)

        def show(r):
            self.r_box.append(f"\n🌸 {r['top']} ({r['confidence']}) — {r.get('time','')} | "
                              f"{r.get('mood','')}  {'' if r.get('certain') else r.get('note','')}")
            if r.get("sa_estimated"):
                self.r_box.append(f"   Sa ਦਾ ਅੰਦਾਜ਼ਾ: {r['sa_hz']} Hz")
            for x in r.get("top3", []):
                self.r_box.append(f"   • {x['raag']:9s} {x['confidence']:>4s}  {x['parts']}")

        def go_():
            p = _pick(self, "ਗਾਇਕੀ/ਸਾਜ਼ ਦੀ recording")
            if p:
                self.r_box.append(f"⏳ {os.path.basename(p)} ...")
                self._run(self.r_box, job, p, sa_hz(), on_done=show)

        def ev_():
            d = QFileDialog.getExistingDirectory(self, "ਨਾਮ ਵਾਲੀਆਂ recordings ਦਾ ਫੋਲਡਰ")
            if not d:
                return
            from raag_engine import evaluate_folder
            self._run(self.r_box, evaluate_folder, d, sa_hz(), on_done=lambda r: self.r_box.append(
                f"📊 {r['n']} ਫਾਈਲਾਂ: top-1 {r['top1_acc']} | top-3 {r['top3_acc']}\n" +
                "\n".join(f"   {'✅' if x['top1'] else '❌'} {x['file']}: {x['pred']}"
                          for x in r["rows"])))
        go.clicked.connect(go_)
        ev.clicked.connect(ev_)
        return w

    # ═══ 🗣 IndicF5 ═════════════════════════════════════════════
    def _tab_f5(self):
        from indicf5_bridge import IndicF5Bridge
        w = QWidget(); l = QVBoxLayout(w)
        self._f5 = IndicF5Bridge()
        st = self._f5.status()
        l.addWidget(QLabel(
            f"Python: {'✅' if st['python_exists'] else '❌'} {st['python']}\n"
            f"Model (6Morpheus6/IndicF5): {'✅' if st['model_found'] else '❌ ਨਹੀਂ ਮਿਲਿਆ'} | "
            f"ਖ਼ਾਲੀ RAM: {st['free_ram_gb']} GB (ਘੱਟੋ-ਘੱਟ 3 GB)"))
        g = QGridLayout()
        self.f_ref = QLineEdit(); self.f_ref.setPlaceholderText("ਹਵਾਲਾ recording (5-15s, ਸਾਫ਼)")
        pick = _btn("📂", "#333", "#ddd")
        self.f_reftext = QLineEdit(); self.f_reftext.setPlaceholderText(
            "ਹਵਾਲਾ recording ਦੇ ਬਿਲਕੁਲ ਸਹੀ ਸ਼ਬਦ (ਗੁਰਮੁਖੀ)")
        self.f_consent = QLineEdit(); self.f_consent.setPlaceholderText(
            "ਸਹਿਮਤੀ: ਕਿਸ ਦੀ ਆਵਾਜ਼, ਕਿਸ ਨੇ ਇਜਾਜ਼ਤ ਦਿੱਤੀ (ਜ਼ਰੂਰੀ)")
        g.addWidget(QLabel("ਹਵਾਲਾ:"), 0, 0); g.addWidget(self.f_ref, 0, 1); g.addWidget(pick, 0, 2)
        g.addWidget(QLabel("ਸ਼ਬਦ:"), 1, 0); g.addWidget(self.f_reftext, 1, 1, 1, 2)
        g.addWidget(QLabel("ਸਹਿਮਤੀ:"), 2, 0); g.addWidget(self.f_consent, 2, 1, 1, 2)
        l.addLayout(g)
        self.f_text = QTextEdit(); self.f_text.setPlaceholderText("ਨਵੀਂ ਲਿਖਤ ਜੋ ਇਸ ਆਵਾਜ਼ ਵਿੱਚ ਬੋਲਣੀ ਹੈ...")
        self.f_text.setFixedHeight(80)
        l.addWidget(self.f_text)
        row = QHBoxLayout()
        go = _btn("🗣 ਬੋਲੋ", "#00ff88")
        stop = _btn("⏹ model ਬੰਦ (RAM ਖ਼ਾਲੀ)", "#333", "#ddd")
        row.addWidget(go); row.addWidget(stop)
        l.addLayout(row)
        self.f_box = _box(); l.addWidget(self.f_box, 1)
        pick.clicked.connect(lambda: self.f_ref.setText(_pick(self, "ਹਵਾਲਾ recording") or
                                                        self.f_ref.text()))

        def go_():
            if not self.f_consent.text().strip():
                self.f_box.append("⚠️ ਸਹਿਮਤੀ ਲਿਖੋ — ਕਿਸੇ ਦੀ ਆਵਾਜ਼ ਉਸ ਦੀ ਇਜਾਜ਼ਤ ਨਾਲ ਹੀ"); return
            txt = self.f_text.toPlainText().strip()
            if not (txt and self.f_ref.text() and self.f_reftext.text()):
                self.f_box.append("⚠️ ਹਵਾਲਾ, ਉਸ ਦੇ ਸ਼ਬਦ ਅਤੇ ਨਵੀਂ ਲਿਖਤ — ਤਿੰਨੇ ਚਾਹੀਦੇ"); return
            import time
            out = os.path.join(OUT_DIR, f"indicf5_{int(time.time())}.wav")
            self.f_box.append("⏳ ਪਹਿਲੀ ਵਾਰ model ਲੋਡ ਹੋਣ ਨੂੰ 1-3 ਮਿੰਟ ਲੱਗ ਸਕਦੇ ਹਨ...")
            self._run(self.f_box, self._f5.synth, txt, out, self.f_ref.text(),
                      self.f_reftext.text(), consent=self.f_consent.text())
        go.clicked.connect(go_)
        stop.clicked.connect(lambda: (self._f5.close(), self.f_box.append("⏹ ਬੰਦ")))
        return w

    # ═══ 🛡 ARK 3-2-1 ═══════════════════════════════════════════
    def _tab_ark(self):
        from virasat_core import SoundArk
        w = QWidget(); l = QVBoxLayout(w)
        self._ark = SoundArk(os.path.join(HERE, "amrit_ark"))
        l.addWidget(QLabel("3-2-1: ਘੱਟੋ-ਘੱਟ 3 ਕਾਪੀਆਂ, 2 ਵੱਖਰੀਆਂ disks, 1 ਘਰੋਂ ਬਾਹਰ "
                           "(iCloud/Google Drive ਜਾਂ ਰਿਸ਼ਤੇਦਾਰ ਕੋਲ disk)."))
        row = QHBoxLayout()
        pres = _btn("📥 Ark ਵਿੱਚ ਆਵਾਜ਼ ਸੰਭਾਲੋ", "#aa44ff")
        self.a_off = QCheckBox("ਘਰੋਂ ਬਾਹਰ (offsite)")
        add = _btn("➕ Backup ਫੋਲਡਰ ਜੋੜੋ", "#ffcc00")
        sync = _btn("🔄 ਹੁਣੇ sync", "#00aaff")
        ver = _btn("🛡 ਹਰ ਕਾਪੀ ਪਰਖੋ + ਮੁਰੰਮਤ", "#00ff88")
        for x in (pres, add, self.a_off, sync, ver):
            row.addWidget(x)
        l.addLayout(row)
        self.a_box = _box(); l.addWidget(self.a_box, 1)

        def status():
            s = self._ark.status_321()
            st = self._ark.stats()
            self.a_box.append(f"\n📦 {st['total']} recordings | ਕਾਪੀਆਂ {s['copies']} | "
                              f"disks {s['media']} | offsite {'✅' if s['offsite'] else '❌'} | "
                              f"3-2-1: {'✅ ਪੂਰਾ' if s['rule_321'] else '❌ ਅਧੂਰਾ'}")
            for t in s["targets"]:
                ok = "✅" if os.path.isdir(t["path"]) else "⚠️ ਨਹੀਂ ਲੱਗੀ"
                self.a_box.append(f"   {ok} {t['label']}: {t['path']} "
                                  f"{'(offsite)' if t.get('offsite') else ''} "
                                  f"ਆਖ਼ਰੀ sync: {t.get('last_sync', '—')}")
            for tip in s["tips"]:
                self.a_box.append(f"   💡 {tip}")

        def preserve_():
            f, _ = QFileDialog.getOpenFileName(self, "Ark ਵਿੱਚ ਸੰਭਾਲਣ ਲਈ ਆਵਾਜ਼ ਚੁਣੋ", "", "Audio (*.wav *.mp3 *.flac *.m4a *.ogg)")
            if f:
                title = os.path.splitext(os.path.basename(f))[0]
                r = self._ark.preserve(f, title=title, category="other")
                self.a_box.append(f"📥 Ark ਵਿੱਚ ਸੰਭਾਲੀ: {title} ({r.get('id', 'ok')})")
                status()

        def add_():
            d = QFileDialog.getExistingDirectory(self, "Backup ਫੋਲਡਰ (ਬਾਹਰੀ disk ਜਾਂ cloud)")
            if d:
                self._ark.add_backup_target(d, offsite=self.a_off.isChecked())
                status()

        pres.clicked.connect(lambda: self._safe(preserve_, self.a_box))

        sync.clicked.connect(lambda: self._run(self.a_box, self._ark.sync_backups,
                                               on_done=lambda r: (self.a_box.append(f"🔄 {r}"),
                                                                  status())))
        ver.clicked.connect(lambda: self._run(self.a_box, self._ark.verify_integrity,
                                              on_done=lambda r: self.a_box.append(f"🛡 {r}")))
        add.clicked.connect(lambda: self._safe(add_, self.a_box))
        self._safe(status, self.a_box)
        return w

    # ═══ 🩺 ਸਿਹਤ ═════════════════════════════════════════════════
    def _tab_health(self):
        w = QWidget(); l = QVBoxLayout(w)
        go = _btn("🩺 ਪੂਰੀ ਜਾਂਚ ਚਲਾਓ (doctor.py)", "#00ff88")
        l.addWidget(go)
        self.h_box = _box(); l.addWidget(self.h_box, 1)
        self.h_box.append("ਹਰ library, ffmpeg, mic/speakers, ਹਰ ਫਾਈਲ ਅਤੇ ਹਰ engine ਦਾ ਅਸਲ "
                          "ਛੋਟਾ ਟੈਸਟ. ਨਤੀਜਾ doctor_report.txt ਵਿੱਚ ਵੀ.")

        def job():
            r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "doctor.py")],
                               capture_output=True, text=True, cwd=HERE, timeout=900,
                               env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
            return r.stdout[-12000:] + (("\n" + r.stderr[-2000:]) if r.returncode else "")
        go.clicked.connect(lambda: (self.h_box.append("⏳ ਜਾਂਚ ਚੱਲ ਰਹੀ ਹੈ (1-3 ਮਿੰਟ)..."),
                                    self._run(self.h_box, job,
                                              on_done=lambda t: self.h_box.setPlainText(t))))
        return w

    def shutdown(self):
        """ਬੰਦ ਹੋਣ ਵੇਲੇ: audio stream, MIDI, IndicF5 process."""
        for fn in (lambda: self._rt and self._rt.stop(),
                   lambda: self._midi_live and self._midi_live.close(),
                   lambda: self._f5 and self._f5.close()):
            try:
                fn()
            except Exception:
                pass


if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    p = ProEnginePanel()
    p.resize(1100, 700)
    p.show()
    sys.exit(app.exec())
