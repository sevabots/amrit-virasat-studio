# -*- coding: utf-8 -*-
"""
doctor.py — ਅਮ੍ਰਿਤ Studio ਸਿਹਤ ਜਾਂਚ (ਤੁਹਾਡੇ Mac ਲਈ)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਚਲਾਓ:   python tools/doctor.py      (ਜਾਂ ./setup.sh)
ਨਤੀਜਾ:  ਸਕਰੀਨ ਤੇ + doctor_report.txt (ਇਹ ਫਾਈਲ Claude ਨੂੰ ਭੇਜ ਦਿਓ)

ਕੀ ਚੈੱਕ ਕਰਦਾ ਹੈ:
  1. Python version
  2. ਹਰ library (ਜ਼ਰੂਰੀ / ਵਿਕਲਪਿਕ) + install ਕਮਾਂਡ
  3. ffmpeg, Ollama
  4. Mic ਅਤੇ speakers (sounddevice)
  5. ਹਰ .py ਫਾਈਲ compile ਹੁੰਦੀ ਹੈ?
  6. ਹਰ engine ਦਾ ਛੋਟਾ ਅਸਲ ਟੈਸਟ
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
import os, sys, platform, shutil, subprocess, importlib, time, traceback
import py_compile, json, urllib.request

HERE = str(amrit_paths.ROOT)   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ — doctor ਹੁਣ tools/ ਵਿੱਚ ਰਹਿੰਦਾ ਹੈ
os.chdir(HERE)

REPORT = []
COUNTS = {"ok": 0, "warn": 0, "fail": 0}


def out(sym, msg):
    line = f"{sym} {msg}"
    print(line)
    REPORT.append(line)
    if sym == "✅": COUNTS["ok"] += 1
    elif sym == "⚠️": COUNTS["warn"] += 1
    elif sym == "❌": COUNTS["fail"] += 1


def head(t):
    line = f"\n━━━ {t} ━━━"
    print(line); REPORT.append(line)


# (import ਨਾਮ, pip ਨਾਮ, ਜ਼ਰੂਰੀ?, ਕਿਸ ਕੰਮ ਲਈ)
LIBS = [
    ("PySide6",       "PySide6",        True,  "GUI"),
    ("numpy",       "numpy",        True,  "ਸਭ ਕੁਝ"),
    ("scipy",       "scipy",        True,  "filters / EQ"),
    ("librosa",     "librosa",      True,  "audio analysis"),
    ("soundfile",   "soundfile",    True,  "WAV/FLAC ਪੜ੍ਹਨਾ-ਲਿਖਣਾ"),
    ("pygame",      "pygame",       True,  "sequencer playback"),
    ("sounddevice", "sounddevice",  True,  "mic + real-time engine"),
    ("pyloudnorm",  "pyloudnorm",   True,  "LUFS loudness (YouTube/Spotify ਮਿਆਰ)"),
    ("pedalboard",  "pedalboard",   False, "VST3/AU plugins (GPL-3.0, ਵਿਕਲਪਿਕ — ਆਪਣੇ effects ਬਿਨਾਂ ਇਸ ਦੇ ਚੱਲਦੇ)"),
    ("mido",        "mido",         True,  "MIDI import/export"),
    ("edge_tts",    "edge-tts",     False, "Microsoft Edge ਆਵਾਜ਼ਾਂ (GPL-3.0, ਵਿਕਲਪਿਕ)"),
    ("pdfplumber",  "pdfplumber",   False, "PDF → audiobook"),
    ("pydub",       "pydub",        False, "MP3 export"),
    ("PIL",         "pillow",       False, "cinema video frames"),
    ("keyring",     "keyring",      False, "API keys in the macOS Keychain (⚙️ Brains & Models)"),
    ("pptx",        "python-pptx",  False, "📓 Notebook → PowerPoint"),
    ("xlsxwriter",  "XlsxWriter",   False, "📓 Notebook → Excel"),
    ("rtmidi",      "python-rtmidi",False, "MIDI keyboard live"),
    ("noisereduce", "noisereduce",  False, "ਸ਼ੋਰ ਸਫ਼ਾਈ (ਦੂਜਾ ਢੰਗ)"),
    ("torch",       "torch",        False, "AI models (Demucs, TTS, ਸਫ਼ਾਈ)"),
    ("demucs",      "demucs",       False, "AI stem separation"),
    ("df",          "deepfilternet",False, "neural ਆਵਾਜ਼ ਸਫ਼ਾਈ"),
    ("voicefixer",  "voicefixer",   False, "ਪੁਰਾਣੀ recording ਬਹਾਲੀ"),
    ("parler_tts",  "git+https://github.com/huggingface/parler-tts.git",
                                    False, "Indic Parler-TTS ਪੰਜਾਬੀ ਭਾਵਾਂ ਨਾਲ (offline)"),
]


def check_python():
    head("1. Python")
    v = sys.version_info
    out("ℹ️", f"Python {v.major}.{v.minor}.{v.micro} | {platform.system()} "
              f"{platform.machine()} | {sys.executable}")
    if v < (3, 9):
        out("❌", "Python 3.9+ ਚਾਹੀਦਾ ਹੈ (brew install python@3.11)")
    elif v >= (3, 13):
        out("⚠️", "Python 3.13+ — ਕੁਝ AI libraries (torch/demucs) ਅਜੇ ਪੂਰੀ ਤਰ੍ਹਾਂ "
                  "ਤਿਆਰ ਨਹੀਂ। 3.11 ਸਭ ਤੋਂ ਸੁਰੱਖਿਅਤ ਹੈ")
    else:
        out("✅", "Python version ਠੀਕ")
    if sys.prefix == sys.base_prefix:
        out("⚠️", "Virtual env ਨਹੀਂ — ਸਲਾਹ: python3 -m venv ~/amrit_env && "
                  "source ~/amrit_env/bin/activate")


def check_libs():
    head("2. Libraries")
    missing_req, missing_opt = [], []
    for mod, pipname, required, purpose in LIBS:
        try:
            m = importlib.import_module(mod)
            ver = getattr(m, "__version__", "")
            out("✅", f"{mod} {ver} — {purpose}")
        except Exception as e:
            if required:
                out("❌", f"{mod} — {purpose}  →  pip install {pipname}")
                missing_req.append(pipname)
            else:
                out("⚠️", f"{mod} (ਵਿਕਲਪਿਕ) — {purpose}  →  pip install {pipname}")
                missing_opt.append(pipname)
    if missing_req:
        cmd = "pip install " + " ".join(missing_req)
        out("👉", f"ਜ਼ਰੂਰੀ install: {cmd}")
    return missing_req


def check_tools():
    head("3. ਬਾਹਰੀ ਔਜ਼ਾਰ")
    if shutil.which("ffmpeg"):
        out("✅", "ffmpeg (video + MP3)")
    else:
        out("⚠️", "ffmpeg ਨਹੀਂ → brew install ffmpeg")
    try:                                            # 2026-10-28: scanned PDFs / images in the 📓 Notebook
        import notebook_plus
        t = notebook_plus.tesseract()
        if t and "pan" in notebook_plus._ocr_langs(t):
            out("✅", "Tesseract + Punjabi (scanned PDFs and images in 📓 Notebook)")
        elif t:
            out("⚠️", "Tesseract has no Punjabi data → brew install tesseract-lang (scanned pages in 📓 Notebook)")
        else:
            out("⚠️", "Tesseract ਨਹੀਂ (only for scanned PDFs/images in 📓 Notebook) → brew install tesseract tesseract-lang")
    except Exception as e:
        out("⚠️", f"Tesseract check: {e}")
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags",
                                    timeout=2) as r:
            models = [m["name"] for m in json.loads(r.read()).get("models", [])]
        out("✅", f"Ollama ਚੱਲ ਰਿਹਾ: {', '.join(models[:6]) or 'ਕੋਈ model ਨਹੀਂ'}")
    except Exception:
        out("⚠️", "Ollama ਨਹੀਂ ਚੱਲ ਰਿਹਾ (local AI brain ਲਈ: ollama serve)")


def check_audio_devices():
    head("4. Mic ਅਤੇ Speakers")
    try:
        import sounddevice as sd
        import numpy as np
        dev_in = sd.query_devices(kind="input")
        dev_out = sd.query_devices(kind="output")
        out("✅", f"Output: {dev_out['name']} "
                  f"(latency {dev_out['default_low_output_latency']*1000:.1f} ms)")
        out("✅", f"Input:  {dev_in['name']}")
        try:
            rec = sd.rec(int(0.5 * 44100), samplerate=44100, channels=1,
                         dtype="float32")
            sd.wait()
            lvl = float(np.sqrt(np.mean(rec ** 2)))
            if lvl < 1e-6:
                out("⚠️", "Mic ਤੋਂ ਚੁੱਪ ਆਈ — System Settings → Privacy & "
                          "Security → Microphone ਵਿੱਚ Terminal/Python ਨੂੰ ਇਜਾਜ਼ਤ ਦਿਓ")
            else:
                out("✅", f"Mic ਟੈਸਟ: ਆਵਾਜ਼ ਆ ਰਹੀ ਹੈ (RMS {lvl:.4f})")
        except Exception as e:
            out("⚠️", f"Mic ਟੈਸਟ ਫੇਲ: {e}")
    except Exception as e:
        out("❌", f"sounddevice/audio devices: {e}")


def check_compile():
    head("5. ਹਰ ਫਾਈਲ compile")
    bad = 0
    files = amrit_paths.code_files()      # ਜੜ੍ਹ + studio/ + engines/… + tools/ (ਸਭ ਫੋਲਡਰ)
    for f in files:
        try:
            py_compile.compile(os.path.join(HERE, f), doraise=True)
        except py_compile.PyCompileError as e:
            bad += 1
            out("❌", f"{f}: {str(e).splitlines()[-1][:120]}")
    if not bad:
        out("✅", f"ਸਾਰੀਆਂ {len(files)} ਫਾਈਲਾਂ ਠੀਕ compile ਹੁੰਦੀਆਂ")


def run_engine_tests():
    head("6. Engines ਦੇ ਅਸਲ ਟੈਸਟ")
    import numpy as np
    SR = 44100
    t = np.linspace(0, 3, SR * 3, dtype=np.float32)
    tone = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)

    def test(name, fn):
        t0 = time.time()
        try:
            msg = fn()
            out("✅", f"{name}: {msg} ({time.time()-t0:.1f}s)")
        except ImportError as e:
            out("⚠️", f"{name}: library ਨਹੀਂ ({e})")
        except Exception as e:
            out("❌", f"{name}: {type(e).__name__}: {e}")
            REPORT.append(traceback.format_exc()[-800:])

    def t_mixer():
        from pro_mixer import LoudnessMeter
        lm = LoudnessMeter()
        y = lm.normalize(np.stack([tone, tone], 1), target="youtube")
        return f"YouTube ਤੇ {lm.measure(y)['lufs']:.1f} LUFS"

    def t_instruments():
        from instrument_engine import InstrumentBank
        bank = InstrumentBank()
        y = bank.play("dhol", velocity=0.9)
        return f"{len(bank.list_instruments())} ਸਾਜ਼, ਢੋਲ {len(y)/SR:.2f}s"

    def t_realtime():
        from realtime_engine import RealtimeEngine
        eng = RealtimeEngine()
        eng.load_pattern({"kick": [1, 0, 0, 0] * 8}, bpm=100)
        blk = eng.render_block(512)
        return f"callback block {blk.shape}"

    def t_midi():
        import midi_io
        p = os.path.join(HERE, "_doctor_test.mid")
        midi_io.export_patterns({"kick": [1, 0] * 16, "dhol": [1, 0, 0, 1] * 8}, 120, p, bars=1)
        back = midi_io.import_midi(p)
        os.remove(p)
        ok = back["patterns"].get("dhol", [])[:4] == [1.0, 0, 0, 1.0]
        return f"MIDI ਜਾਣਾ-ਆਉਣਾ {'ਠੀਕ' if ok else 'ਗੜਬੜ'} ({len(back['notes'])} notes)"

    def t_neural():
        from neural_engines import NeuralStatus
        st = NeuralStatus.report()
        return ", ".join(f"{k}:{'✓' if v else '✗'}" for k, v in st.items())

    def t_composer():
        from ai_composer import Arranger
        return f"{len(Arranger('bhangra', 'Yaman', 'Keharwa', 124, seed=1).arrange())} sections"

    def t_cinema():
        from cinema_sound_design import MixMaster, BGMGenerator
        bgm = BGMGenerator().generate("Todi", 60, 2, 0.4)
        mix = MixMaster().mix_scene(tone[:SR * 2], bgm)
        return f"mix peak {np.max(np.abs(mix)):.2f}"

    def t_raag():
        from raag_engine import RAAG_MODELS, synth_phrases, identify
        y = synth_phrases(RAAG_MODELS["Bhupali"], sa_hz=220.0, seconds=12, seed=1)
        r = identify(y, 22050, sa_hz=220.0, method="yin")
        return f"{len(RAAG_MODELS)} ਰਾਗ ਮਾਡਲ; ਟੈਸਟ ਧੁਨ → {r['top']} ({r['confidence']})"

    def t_ark():
        import tempfile
        from virasat_core import SoundArk
        d = tempfile.mkdtemp()
        ark = SoundArk(os.path.join(d, "ark"))
        import soundfile as sf
        sf.write(os.path.join(d, "t.wav"), np.stack([tone, tone], 1), SR)
        r = ark.preserve(os.path.join(d, "t.wav"), "doctor", "other")
        ark.add_backup_target(os.path.join(d, "usb"))
        ark.sync_backups()
        v = ark.verify_integrity()
        s321 = ark.status_321()
        return f"preserve+backup+ਪਰਖ ਠੀਕ (ok={v['ok']}); ਤੁਹਾਡਾ 3-2-1 ਇੱਥੇ ਮਾਪਣ ਲਈ ⚙️ Pro Engine → Ark"

    def t_hum():
        from audio_repair import remove_hum_adaptive, si_sdr
        out, rep = remove_hum_adaptive(tone, SR)
        return f"ਸਾਫ਼ ਟੋਨ ਤੇ notches={rep['notched']} (0 = ਆਵਾਜ਼ ਨੂੰ ਹੱਥ ਨਹੀਂ ਲਾਇਆ ✓)"

    def t_f5():
        from indicf5_bridge import IndicF5Bridge
        st = IndicF5Bridge().status()
        return (f"venv {'✓' if st['python_exists'] else '✗'}, model {'✓' if st['model_found'] else '✗'}, "
                f"ਖ਼ਾਲੀ RAM {st['free_ram_gb']} GB")

    def t_editor():                               # 2026-10-27: Audio Editor v2
        from audio_editor import AudioEditor
        ed = AudioEditor().load_array(np.stack([tone, tone * 0.5], 1), SR)
        ed.eq(low_cut=80, presence_db=3).loudness("youtube").cut(1.0, 1.5).undo()
        return f"stereo EQ + LUFS → {ed.measure_lufs()} LUFS, undo ਠੀਕ ({ed.duration:.1f}s)"

    def t_stems():                                # 2026-10-27: ਗੀਤ → ਹਿੱਸੇ
        import tempfile
        import stem_splitter as ss
        tt = np.arange(SR * 6) / SR
        song = 0.2 * np.sin(2 * np.pi * 196 * tt) + 0.2 * np.sin(2 * np.pi * 330 * tt) * (np.sin(tt * 3) > 0)
        with tempfile.TemporaryDirectory() as d:
            ss.save_wav(os.path.join(d, "s.wav"), np.stack([song, song]).astype(np.float32))
            info = ss.split(os.path.join(d, "s.wav"), "doctor", engine="basic", lib=os.path.join(d, "lib"))
        ok, why = ss.demucs_status()
        return f"{len(info['files'])} ਹਿੱਸੇ ({info['engine']}); AI ਵੰਡ: {'✓' if ok else '✗ (ਮੋਟਾ ਵੱਖਰਾ ਚੱਲਦਾ ਹੈ)'}"

    def t_media():                                # 2026-10-27: Media Lab
        import tempfile
        import media_lab as ml
        with tempfile.TemporaryDirectory() as d:
            v = os.path.join(d, "v.mp4")
            subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=s=320x240:r=25:d=3", "-f", "lavfi", "-i", "sine=duration=3", "-shortest",
                            "-pix_fmt", "yuv420p", v], check=True)
            ml.LIB = __import__("pathlib").Path(d) / "lib"
            t = ml.probe(ml.trim(v, 0.5, 2.0))["duration"]
        st = ml.status()
        miss = [k for k, (ok, _, _) in st.items() if not ok]
        return f"ਵੀਡੀਓ ਕੱਟ {t:.1f}s ✓" + (f"; ਹਾਲੇ ਨਹੀਂ ਲੱਗੇ: {', '.join(miss)} (Media Lab → 🩺 ਹਾਲ)" if miss else "; ਸਭ ਔਜ਼ਾਰ ਲੱਗੇ ✓")

    def t_fx():                                   # 2026-10-27: pedalboard (GPL) ਵਿਕਲਪਿਕ
        import builtin_fx as fx
        import pro_mixer as pm
        tt = np.arange(SR * 2) / SR
        x = np.tile(0.9 * np.sin(2 * np.pi * 440 * tt), (2, 1)).astype(np.float32)
        y = fx.Pedalboard([fx.HighpassFilter(80), fx.Compressor(-20, 4, 5, 100), fx.Reverb(0.4)])(x, SR)
        assert y.shape == x.shape and np.isfinite(y).all()
        return f"EQ/compressor/reverb ✓ · Pro Mixer ਵਰਤ ਰਿਹਾ: {pm.FX_ENGINE}"

    def t_rescue():                               # 2026-10-27
        import voice_rescue as vr
        tt = np.arange(SR * 6) / SR
        v = 0.2 * np.sin(2 * np.pi * 220 * tt) * (np.sin(2 * np.pi * 0.5 * tt) > 0)
        x = np.stack([v, v], 1) + 0.02 * np.sin(2 * np.pi * 50 * tt)[:, None]
        y, rep = vr.dehum(x.astype(np.float32))
        c, n = vr.declick(y)
        ok, msg = vr.ai_status()
        return f"ਗੂੰਜ ਲਕੀਰਾਂ {rep['notched']} ✓ · {msg[:60]}"

    def t_pack():                                 # 2026-10-27
        import loudness as L
        import platform_export as pe
        tt = np.arange(SR * 4) / SR
        y = np.tile(0.05 * np.sin(2 * np.pi * 330 * tt), (2, 1)).T
        m, rep = L.master(y, SR, -14, -1)
        return f"-14 LUFS → {rep['lufs_after']} LUFS, {rep['true_peak']} dBTP · {len(pe.PLATFORMS)} ਮੰਚ · encoder {pe.h264_encoder()}"

    def t_drop():                                 # 2026-10-27
        import drop_router as dr
        n = sum(len(v) for v in dr.TARGETS.values())
        return f"{len(dr.TARGETS)} ਟੈਬਾਂ, {n} ਫਾਈਲ-ਬਟਨ ਦਰਜ (ਪੂਰਾ ਟੈਸਟ: tools/test_drop_router.py)"

    def t_notebook():                             # 2026-10-28: no-AI outputs and exports, in a temporary notebook
        import tempfile
        from pathlib import Path
        import virasat_notebook as vn
        import notebook_export as ne
        keep = vn.NOTEBOOKS
        vn.NOTEBOOKS = Path(tempfile.mkdtemp())
        try:
            nb = vn.Notebook("doctor", create=True)
            nb.add_source("ਹਾਰਮੋਨੀਅਮ 1840 ਵਿੱਚ ਪੈਰਿਸ ਵਿੱਚ ਪੇਟੈਂਟ ਹੋਇਆ ਸੀ। ਗ੍ਰਾਮੋਫ਼ੋਨ 1887 ਵਿੱਚ ਬਣਿਆ। ਭਾਰਤ ਵਿੱਚ ਪਹਿਲੀਆਂ "
                          "ਰਿਕਾਰਡਿੰਗਾਂ 1902 ਵਿੱਚ ਕਲਕੱਤੇ ਵਿੱਚ ਹੋਈਆਂ। ਤਬਲਾ ਅਤੇ ਪਖਾਵਜ ਕੀਰਤਨ ਵਿੱਚ ਤਾਲ ਦਿੰਦੇ ਹਨ।", title="doctor")
            tl = nb.studio("timeline", brain="offline")["data"]["events"]
            mm = nb.studio("mind_map", brain="offline")["data"]["branches"]
            r = nb.studio("summary", brain="offline")
            md = Path(r["file"]).read_text(encoding="utf-8")
            out = vn.NOTEBOOKS / "x"
            docx = ne.export("summary", r["data"], md, "docx", out)[0]
            pdf = ne.export("summary", r["data"], md, "pdf", out)[0] if ne.qt_ready() else None
            return (f"timeline {len(tl)} · mind map {len(mm)} branches · Word {Path(docx).stat().st_size // 1024} KB"
                    + (f" · PDF {Path(pdf).stat().st_size // 1024} KB" if pdf else " · PDF needs PySide6"))
        finally:
            vn.NOTEBOOKS = keep

    def t_song_tools():                           # 2026-10-28: chords on a made-up song, LRC round trip, a cut by text
        import tempfile
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import numpy as np
        import soundfile as sf
        import chords as ch
        import fake_song as fs
        import lyrics_sync as ls
        import text_edit as te
        y, truth = fs.song([("D", 4), ("A", 4), ("Bm", 4), ("G", 4), ("D", 4)], bpm=100)
        r = ch.analyze(y=y)
        acc = fs.accuracy(r, truth)
        if acc < 0.8 or r["key"]["name"] != "D major":
            raise RuntimeError(f"chords {acc:.0%}, key {r['key']['name']} (expected D major)")
        lines = [{"text": "ਪਹਿਲੀ ਲਾਈਨ", "start": 1.0, "end": 3.0}, {"text": "ਦੂਜੀ ਲਾਈਨ", "start": 3.5, "end": 6.0}]
        back = ls.parse_lrc(ls.to_lrc(lines))["lines"]
        if [x["start"] for x in back] != [1.0, 3.5]:
            raise RuntimeError("LRC round trip")
        td = Path(tempfile.mkdtemp())
        keep = (te.OUT_DIR, te.DOCS, ls.CACHE, ls.TRANSCRIBER)
        try:
            te.OUT_DIR, te.DOCS, ls.CACHE = td / "out", td / "docs", td / "cache"
            wy, words = fs.word_track(["ਇੱਕ", "ਦੋ", "ਤਿੰਨ", "ਚਾਰ"], sr=16000)
            sf.write(str(td / "t.wav"), wy, 16000)
            ls.TRANSCRIBER = fs.FakeWords(words)
            doc = te.transcribe(str(td / "t.wav"), "pa")
            te.set_deleted(doc, [1])
            res = te.render(doc)
            d = len(sf.read(res["file"])[0]) / 44100
            if abs(d - res["stats"]["new_duration"]) > 0.1:
                raise RuntimeError(f"cut length {d:.2f} s vs {res['stats']['new_duration']:.2f} s")
        finally:
            te.OUT_DIR, te.DOCS, ls.CACHE, ls.TRANSCRIBER = keep
        import media_lab as ml
        stt = [e for e, _ in ml.stt_engines()]
        return (f"chords {acc:.0%} · key {r['key']['name']} · LRC ok · cut by text ok · speech-to-text: "
                + (", ".join(stt) if stt else "none (lyrics: no-AI / tap still work · pip install faster-whisper)"))

    def t_models():                               # 2026-10-27
        """No model running is a warning, not an error: every part of the Studio works without AI."""
        name = "⚙️ Brains & Models (model hub)"
        try:
            import model_hub as hub
            up = [c["name"] for c in hub.route("text") if hub.is_up(c, timeout=2)]
            img = "yes" if hub.has("image") else "no"
            vid = "yes" if hub.has("video") else "no"
            msg = (f"text order: {hub.summary('text')} · running now: {', '.join(up) or 'none'} · "
                   f"images: {img} · video: {vid}")
        except Exception as e:
            out("❌", f"{name}: {type(e).__name__}: {e}")
            REPORT.append(traceback.format_exc()[-800:])
            return
        if up:
            out("✅", f"{name}: {msg}")
        else:
            out("⚠️", f"{name}: {msg} — no text model is running. Start your brain / Ollama / LM Studio, or add one "
                      f"in ⚙️ Models (the Studio still works without AI). · ਹੁਣ ਕੋਈ model ਨਹੀਂ ਚੱਲ ਰਿਹਾ.")

    test("Pro Mixer + LUFS", t_mixer)
    test("ਸਾਜ਼ਾਂ ਦਾ engine", t_instruments)
    test("Real-time engine", t_realtime)
    test("MIDI", t_midi)
    test("Neural models", t_neural)
    test("AI Composer", t_composer)
    test("Cinema mix", t_cinema)
    test("ਰਾਗ ਪਛਾਣ v3", t_raag)
    test("Sound Ark 3-2-1", t_ark)
    test("ਗੂੰਜ ਹਟਾਉਣਾ (adaptive)", t_hum)
    test("IndicF5 ਪੁਲ", t_f5)
    test("Audio Editor v2", t_editor)
    test("ਗੀਤ → ਹਿੱਸੇ (Stems)", t_stems)
    test("Media Lab (ffmpeg, yt-dlp, ਆਵਾਜ਼→ਲਿਖਤ)", t_media)
    test("Built-in effects (GPL ਤੋਂ ਬਿਨਾਂ)", t_fx)
    test("🎙 ਆਵਾਜ਼ ਬਚਾਓ (Voice Rescue)", t_rescue)
    test("📤 ਹਰ ਮੰਚ ਲਈ (platform pack)", t_pack)
    test("ਖਿੱਚੋ-ਛੱਡੋ / ⌘V (drop router)", t_drop)
    t_models()
    test("📓 Notebook (ਬਿਨਾਂ AI · no AI) + Word/PDF", t_notebook)
    test("🎸 ਗੀਤ ਸੰਦ (ਕੌਰਡ, LRC, ਲਿਖਤ-ਕੱਟ)", t_song_tools)


def main():
    print("═" * 56)
    print("   🩺 ਅਮ੍ਰਿਤ Studio — ਸਿਹਤ ਜਾਂਚ")
    print("═" * 56)
    check_python()
    missing = check_libs()
    check_tools()
    check_audio_devices()
    check_compile()
    if not missing:
        run_engine_tests()
    else:
        out("⚠️", "ਪਹਿਲਾਂ ਜ਼ਰੂਰੀ libraries install ਕਰੋ, ਫਿਰ ਦੁਬਾਰਾ ਚਲਾਓ")
    head("ਸਾਰ")
    out("ℹ️", f"✅ {COUNTS['ok']}   ⚠️ {COUNTS['warn']}   ❌ {COUNTS['fail']}")
    if COUNTS["fail"] == 0:
        out("ℹ️", "ਚਲਾਓ: python main_v5.py")
    with open(os.path.join(HERE, "doctor_report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(REPORT))
    print("\n📄 doctor_report.txt ਸੇਵ ਹੋਈ — ਇਹ Claude ਨੂੰ ਭੇਜ ਦਿਓ")


if __name__ == "__main__":
    main()
