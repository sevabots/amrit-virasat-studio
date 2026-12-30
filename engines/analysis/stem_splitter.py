# -*- coding: utf-8 -*-
"""
stem_splitter.py — ਗੀਤ ਪਾਓ → ਹਿੱਸੇ ਵੱਖ ਕਰੋ → ਡਾਊਨਲੋਡ ਕਰੋ (2026-10-27)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਕਿਸੇ ਵੀ ਗੀਤ (wav / mp3 / m4a / flac / ogg, ਜਾਂ mp4/mov video ਦੀ ਆਵਾਜ਼) ਤੋਂ:

  ਆਵਾਜ਼      vocals.wav        ਗਾਇਕ ਦੀ ਆਵਾਜ਼ ਇਕੱਲੀ
  ਬੀਟ        drums.wav         ਢੋਲ / ਤਬਲਾ / drums — ਤਾਲ ਵਾਲਾ ਹਿੱਸਾ
  ਸਾਜ਼        other.wav         ਹਾਰਮੋਨੀਅਮ, ਸਾਰੰਗੀ, ਸਿਤਾਰ ਆਦਿ (ਬਾਕੀ ਸੁਰੀਲੇ ਸਾਜ਼)
  ਬੇਸ        bass.wav          ਹੇਠਲੀ ਗੂੰਜ
  ਸੰਗੀਤ      instrumental.wav  ਸਾਰਾ ਸੰਗੀਤ, ਆਵਾਜ਼ ਤੋਂ ਬਿਨਾਂ (karaoke / ਪਿਛੋਕੜ)
  ਧੁਨ        tune.wav          ਗਾਇਕ ਦੀ ਧੁਨ ਹਾਰਮੋਨੀਅਮ ਵਰਗੀ ਆਵਾਜ਼ ਵਿੱਚ (ਮੀਂਡ ਸਮੇਤ)
             tune.mid          ਉਹੀ ਧੁਨ MIDI ਵਿੱਚ (ਕਿਸੇ ਵੀ DAW / Sequencer ਲਈ)
             tune_sargam.txt   ਧੁਨ ਸਰਗਮ ਵਿੱਚ (ਅੰਦਾਜ਼ਨ Sa ਤੋਂ)

ਹਰ ਗੀਤ ROOT/stems_library/<ਗੀਤ>_<ਸਮਾਂ>/ ਵਿੱਚ ਸਾਂਭਿਆ ਜਾਂਦਾ ਹੈ (+ original ਅਤੇ info.json),
ਇਸ ਲਈ ਪੁਰਾਣੇ ਗੀਤ ਹਮੇਸ਼ਾ ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਰਹਿੰਦੇ ਹਨ. Layer Library (ਵਿਰਾਸਤ ਟੈਬ) ਦੇ ਪੁਰਾਣੇ
ਗੀਤ ਵੀ list_library() ਵਿੱਚ ਦਿਸਦੇ ਹਨ.

ਵੰਡ ਦੇ ਤਿੰਨ ਰਾਹ (ਸਭ ਤੋਂ ਵਧੀਆ ਪਹਿਲਾਂ; ਜੋ ਵਰਤਿਆ ਗਿਆ ਉਹ info.json ਵਿੱਚ ਲਿਖਿਆ ਜਾਂਦਾ ਹੈ):
  1. demucs (AI) ਇਸੇ Python ਵਿੱਚ
  2. demucs ਕਿਸੇ ਹੋਰ Python ਵਿੱਚ — .venv_indicf5 ਵਿੱਚ torch ਪਹਿਲਾਂ ਹੀ ਹੈ;
     ਇੱਕ ਵਾਰ:  .venv_indicf5/bin/python -m pip install demucs
  3. AI ਤੋਂ ਬਿਨਾਂ: HPSS (ਤਾਲ/ਸੁਰ) + REPET-SIM (ਦੁਹਰਾਉ ਵਾਲਾ ਸੰਗੀਤ ਬਨਾਮ ਆਵਾਜ਼).
     ਇਹ ਮੋਟਾ ਵੱਖਰਾ ਹੈ — ਆਵਾਜ਼ ਵਿੱਚ ਕੁਝ ਸਾਜ਼ ਸੁਣੇਗਾ. ਸਾਫ਼ ਵੰਡ ਲਈ demucs ਲਾਓ.

ਵਰਤੋਂ:
  python3 engines/analysis/stem_splitter.py ਗੀਤ.mp3 [--title ਨਾਮ] [--engine auto|demucs|basic]
  python3 engines/analysis/stem_splitter.py --list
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

import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

SR = 44100
LIB = amrit_paths.ROOT / "stems_library"
LAYER_INDEX = amrit_paths.ROOT / "amrit_layer_library" / "layers_index.json"

if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
FFMPEG = shutil.which("ffmpeg")

# ਹਰ ਹਿੱਸਾ: key → (ਪੰਜਾਬੀ ਨਾਮ, ਫਾਈਲ, ਕੀ ਹੈ)
PARTS = [
    ("vocals", "ਆਵਾਜ਼", "vocals.wav", "ਗਾਇਕ ਦੀ ਆਵਾਜ਼ ਇਕੱਲੀ"),
    ("drums", "ਬੀਟ", "drums.wav", "ਢੋਲ / ਤਬਲਾ / drums — ਤਾਲ"),
    ("other", "ਸਾਜ਼", "other.wav", "ਹਾਰਮੋਨੀਅਮ, ਸਾਰੰਗੀ, ਸਿਤਾਰ… ਸੁਰੀਲੇ ਸਾਜ਼"),
    ("bass", "ਬੇਸ", "bass.wav", "ਹੇਠਲੀ ਗੂੰਜ"),
    ("instrumental", "ਸੰਗੀਤ (ਬਿਨਾਂ ਆਵਾਜ਼)", "instrumental.wav", "karaoke / ਪਿਛੋਕੜ ਸੰਗੀਤ"),
    ("tune", "ਧੁਨ", "tune.wav", "ਗਾਇਕ ਦੀ ਧੁਨ ਹਾਰਮੋਨੀਅਮ ਵਰਗੀ ਆਵਾਜ਼ ਵਿੱਚ"),
    ("tune_mid", "ਧੁਨ (MIDI)", "tune.mid", "DAW / Sequencer ਵਿੱਚ ਖੋਲ੍ਹਣ ਲਈ"),
    ("sargam", "ਧੁਨ (ਸਰਗਮ)", "tune_sargam.txt", "ਸਰਗਮ ਲਿਖਤ, ਅੰਦਾਜ਼ਨ Sa ਤੋਂ"),
    ("original", "ਅਸਲ ਗੀਤ", None, "ਜੋ ਤੁਸੀਂ ਪਾਇਆ ਸੀ"),
]
PART_INFO = {k: (label, fn, what) for k, label, fn, what in PARTS}
AUDIO_EXT = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aiff", ".aif", ".wma")
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _slug(s):
    s = re.sub(r"[\\/:*?\"<>|\s]+", "_", str(s).strip())
    return s.strip("._")[:60] or "song"


# ═════════════════════════════════════════════════════════════════════════════
#  1. ਗੀਤ ਪੜ੍ਹਨਾ / ਲਿਖਣਾ
# ═════════════════════════════════════════════════════════════════════════════
def load_audio(path, sr=SR):
    """ਕੋਈ ਵੀ ਆਵਾਜ਼/ਵੀਡੀਓ ਫਾਈਲ → (2, n) float32 stereo. ffmpeg ਪਹਿਲਾਂ (mp3/m4a/mp4 ਸਭ)."""
    path = str(path)
    if FFMPEG:
        r = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-vn", "-f", "f32le",
                            "-ac", "2", "-ar", str(sr), "-"], capture_output=True)
        if r.returncode == 0 and r.stdout:
            y = np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).T.copy()
            return y
    try:
        import soundfile as sf
        y, fsr = sf.read(path, dtype="float32", always_2d=True)
        y = y.T
    except Exception:
        import librosa
        y, fsr = librosa.load(path, sr=None, mono=False)
        y = np.atleast_2d(y).astype(np.float32)
    if y.shape[0] == 1:
        y = np.vstack([y, y])
    y = y[:2]
    if fsr != sr:
        import librosa
        y = np.vstack([librosa.resample(ch, orig_sr=fsr, target_sr=sr) for ch in y]).astype(np.float32)
    return y


def save_wav(path, y, sr=SR):
    import soundfile as sf
    y = np.asarray(y, dtype=np.float32)
    data = y.T if y.ndim == 2 else y
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if peak > 0.999:                              # clip ਨਾ ਹੋਵੇ
        data = data * (0.999 / peak)
    sf.write(str(path), data, sr, subtype="PCM_24")


def _dur(y, sr=SR):
    return round(y.shape[-1] / sr, 1)


# ═════════════════════════════════════════════════════════════════════════════
#  2. ਵੰਡ — demucs (AI)
# ═════════════════════════════════════════════════════════════════════════════
def _demucs_api(y, sr=SR, progress=None):
    """demucs ਇਸੇ Python ਵਿੱਚ. y: (2, n). Returns {vocals, drums, bass, other} (2, n)."""
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    model = get_model("htdemucs")
    model.eval()
    if getattr(model, "samplerate", sr) != sr:
        raise RuntimeError(f"demucs samplerate {model.samplerate} ≠ {sr}")
    wav = torch.tensor(y, dtype=torch.float32)
    ref = wav.mean(0)
    mu, sd = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        out = apply_model(model, ((wav - mu) / sd)[None], device="cpu", split=True,
                          overlap=0.25, progress=False)[0]
    out = out * sd + mu
    return {name: out[i].numpy().astype(np.float32) for i, name in enumerate(model.sources)}


def demucs_here():
    try:
        import importlib.util
        return bool(importlib.util.find_spec("demucs") and importlib.util.find_spec("torch"))
    except Exception:
        return False


_HELPER = {}


def demucs_helper_python():
    """ਕਿਸੇ ਹੋਰ Python ਵਿੱਚ demucs ਲੱਭੋ (ਪਹਿਲਾਂ .venv_indicf5 — ਉੱਥੇ torch ਹੈ). ਨਤੀਜਾ cache."""
    if "py" in _HELPER:
        return _HELPER["py"]
    found = None
    cands = [amrit_paths.ROOT / ".venv_indicf5" / "bin" / "python",
             Path("/opt/homebrew/bin/python3"), Path("/usr/local/bin/python3"), Path("/usr/bin/python3")]
    for py in cands:
        if not py.exists() or os.path.realpath(str(py)) == os.path.realpath(sys.executable):
            continue
        try:
            r = subprocess.run([str(py), "-c", "import torch, demucs.pretrained, soundfile"],
                               capture_output=True, timeout=60)
            if r.returncode == 0:
                found = str(py)
                break
        except Exception:
            continue
    _HELPER["py"] = found
    return found


def demucs_status():
    """GUI ਲਈ ਇੱਕ ਲਾਈਨ: AI ਵੰਡ ਤਿਆਰ ਹੈ ਜਾਂ ਨਹੀਂ."""
    if demucs_here():
        return True, "AI ਵੰਡ (demucs) ਤਿਆਰ ✓"
    py = demucs_helper_python()
    if py:
        return True, f"AI ਵੰਡ (demucs) ਤਿਆਰ ✓  ({os.path.relpath(py, amrit_paths.ROOT) if py.startswith(str(amrit_paths.ROOT)) else py})"
    return False, ("AI ਵੰਡ (demucs) ਨਹੀਂ ਲੱਗੀ — ਹੁਣ ਮੋਟਾ ਵੱਖਰਾ ਹੋਵੇਗਾ. "
                   "ਸਾਫ਼ ਵੰਡ ਲਈ ਇੱਕ ਵਾਰ: .venv_indicf5/bin/python -m pip install demucs")


def install_demucs_cmd():
    """demucs ਲਾਉਣ ਦੀ ਕਮਾਂਡ (torch ਵਾਲੇ .venv_indicf5 ਵਿੱਚ, ਜੇ ਹੈ)."""
    py = amrit_paths.ROOT / ".venv_indicf5" / "bin" / "python"
    if py.exists():
        return [str(py), "-m", "pip", "install", "demucs"]
    return [sys.executable, "-m", "pip", "install", "torch", "demucs"]


def _demucs_subprocess(py, src_wav, out_dir, progress=None):
    cmd = [py, os.path.abspath(__file__), "--demucs-worker", str(src_wav), str(out_dir)]
    _say(progress, 22, "🤖 AI ਵੰਡ (demucs) ਚੱਲ ਰਹੀ ਹੈ — ਗੀਤ ਦੀ ਲੰਬਾਈ ਜਿੰਨਾ ਸਮਾਂ ਲੱਗ ਸਕਦਾ ਹੈ…")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("demucs: " + (r.stderr or r.stdout)[-600:])
    stems = {}
    for name in ("vocals", "drums", "bass", "other"):
        p = Path(out_dir) / f"_demucs_{name}.wav"
        stems[name] = load_audio(p)
        p.unlink()
    return stems


def _worker(src, out_dir):
    """--demucs-worker: ਦੂਜੇ Python (torch ਵਾਲੇ) ਵਿੱਚ ਚੱਲਦਾ ਹੈ."""
    import soundfile as sf
    y, sr = sf.read(src, dtype="float32", always_2d=True)
    stems = _demucs_api(y.T, sr)
    for name, s in stems.items():
        sf.write(os.path.join(out_dir, f"_demucs_{name}.wav"), s.T, sr, subtype="FLOAT")


# ═════════════════════════════════════════════════════════════════════════════
#  3. ਵੰਡ — AI ਤੋਂ ਬਿਨਾਂ (HPSS + REPET-SIM)
# ═════════════════════════════════════════════════════════════════════════════
# REPET-SIM ਦੀਆਂ ਸੈਟਿੰਗਾਂ — tools/test_stem_splitter.py ਦੇ ਗੀਤ ਤੇ ਮਾਪ ਕੇ ਚੁਣੀਆਂ (30 s ਟੁਕੜਾ):
#   k=96 median (librosa ਦਾ ਆਮ) → ਆਵਾਜ਼ 0.18 · k=300 → 0.52 · k=400 p20 → 0.85 · k=2000 → 0.97 ਪਰ 4× ਹੌਲੀ
#   ਅਤੇ ਬਦਲਦੇ ਸਾਜ਼ ਆਵਾਜ਼ ਵਿੱਚ ਚਲੇ ਜਾਂਦੇ. p10 ਥੋੜ੍ਹਾ ਵੱਧ ਪਰ ਅਸਲ ਗੀਤਾਂ ਵਿੱਚ ਸਾਜ਼ਾਂ ਦੀ ਹਿਲਜੁਲ ਵੀ ਆਵਾਜ਼ ਬਣ ਜਾਂਦੀ.
REPET_K = 400
REPET_PERCENTILE = 20


def _background_percentile(x, axis=0):
    return np.percentile(x, REPET_PERCENTILE, axis=axis)


def basic_split(y, sr=SR, progress=None):
    """
    ਤਾਲ ਬਨਾਮ ਸੁਰ (HPSS), ਫਿਰ ਸੁਰ ਵਿੱਚੋਂ ਦੁਹਰਾਉਣ ਵਾਲਾ ਸੰਗੀਤ ਬਨਾਮ ਆਵਾਜ਼ (REPET-SIM).
    ਆਵਾਜ਼ ਸਿਰਫ਼ 90 Hz – 9 kHz ਵਿੱਚ; ਬੇਸ = 180 Hz ਤੋਂ ਹੇਠਲਾ ਸੁਰੀਲਾ ਸੰਗੀਤ.
    """
    import librosa
    n_fft, hop = 2048, 512
    mono = y.mean(0)
    S = librosa.stft(mono, n_fft=n_fft, hop_length=hop)
    mag = np.abs(S)
    _say(progress, 25, "🔬 ਤਾਲ ਅਤੇ ਸੁਰ ਵੱਖ (HPSS)…")
    mH, mP = librosa.decompose.hpss(mag, mask=True, margin=(1.0, 2.0))
    H = mag * mH
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    voice_band = (freqs >= 85).astype(np.float32)[:, None]
    low = (freqs < 180).astype(np.float32)[:, None]
    del S, mag
    fg = np.zeros_like(H)
    seg = int(librosa.time_to_frames(30, sr=sr, hop_length=hop))       # 30 s ਟੁਕੜੇ (RAM ਘੱਟ)
    width = int(librosa.time_to_frames(2, sr=sr, hop_length=hop))
    n = H.shape[1]
    for a in range(0, n, seg):
        b = min(n, a + seg)
        Hs = H[:, a:b]
        if Hs.shape[1] > 2 * width + 2:
            # ਗੁਆਂਢੀ ਦੂਰੀ ਨਾਲ ਚੁਣੋ: nn_filter ਦੇ ਆਪਣੇ (connectivity) ਢੰਗ ਵਿੱਚ ਸਾਰੇ ਗੁਆਂਢੀ '1' ਹੁੰਦੇ ਹਨ,
            # ਤਾਂ 'ਸਭ ਤੋਂ ਨੇੜਲੇ k' ਅਸਲ ਵਿੱਚ ਬੇਤਰਤੀਬ ਚੁਣੇ ਜਾਂਦੇ — Intel ਤੇ ਇੱਕ ਨਤੀਜਾ, Apple (arm) ਤੇ ਹੋਰ.
            # ਬਹੁਤੇ ਗੁਆਂਢੀ (REPET_K) + ਹੇਠਲਾ percentile: ਜੋ ਸੁਰ ਗਾਇਕ ਵਾਰ ਵਾਰ ਗਾਉਂਦਾ ਹੈ ਉਹ ਸਿਰਫ਼
            # ਕੁਝ ਗੁਆਂਢੀਆਂ ਵਿੱਚ ਹੁੰਦਾ ਹੈ, ਇਸ ਲਈ 'ਪਿਛੋਕੜ' ਵਿੱਚ ਨਹੀਂ ਗਿਣਿਆ ਜਾਂਦਾ.
            rec = librosa.segment.recurrence_matrix(Hs, width=width, metric="cosine", k=REPET_K,
                                                    mode="affinity", sparse=True)
            Sf = librosa.decompose.nn_filter(Hs, rec=rec, aggregate=_background_percentile)
            Sf = np.minimum(Hs, Sf)
        else:
            Sf = Hs * 0.7
        fg[:, a:b] = librosa.util.softmask(Hs - Sf, 2.0 * Sf, power=2)
        _say(progress, 30 + 25 * b / n, f"🔬 ਆਵਾਜ਼ ਬਨਾਮ ਸੰਗੀਤ… {int(100 * b / n)}%")
    del H
    m_vox = (mH * fg * voice_band).astype(np.float32)
    m_rest = (mH - m_vox).astype(np.float32)
    del fg, mH
    masks = {"vocals": m_vox, "drums": mP.astype(np.float32),
             "bass": m_rest * low, "other": m_rest * (1 - low)}
    out = {k: [] for k in masks}
    for ch in y:                                   # ਹਰ ਚੈਨਲ ਦਾ STFT ਇੱਕੋ ਵਾਰ
        Sc = librosa.stft(ch, n_fft=n_fft, hop_length=hop)
        for name, m in masks.items():
            out[name].append(librosa.istft(Sc * m, hop_length=hop, length=y.shape[1]))
    return {k: np.vstack(v).astype(np.float32) for k, v in out.items()}


# ═════════════════════════════════════════════════════════════════════════════
#  4. ਧੁਨ — ਆਵਾਜ਼ ਤੋਂ pitch → ਹਾਰਮੋਨੀਅਮ ਧੁਨ, MIDI, ਸਰਗਮ
# ═════════════════════════════════════════════════════════════════════════════
SARGAM = ["S", "r", "R", "g", "G", "m", "M", "P", "d", "D", "n", "N"]
SARGAM_HELP = ("S=ਸਾ  R=ਰੇ  G=ਗਾ  m=ਮਾ  P=ਪਾ  D=ਧਾ  N=ਨੀ  |  r g d n = ਕੋਮਲ  M = ਤੀਵਰ ਮਾ  |  "
               ".S = ਮੰਦਰ ਸਪਤਕ,  S' = ਤਾਰ ਸਪਤਕ")


def pitch_contour(mono, sr=SR, max_seconds=900, progress=None):
    """pyin (16 kHz, 20 ms) → f0 (Hz, NaN = ਚੁੱਪ), frame ਸਮਾਂ, ਹਰ frame ਦੀ ਤਾਕਤ."""
    import librosa
    y = librosa.resample(np.asarray(mono, dtype=np.float32)[: int(sr * max_seconds)], orig_sr=sr, target_sr=16000)
    hop = 320
    _say(progress, 74, "🎼 ਧੁਨ ਲੱਭ ਰਿਹਾ ਹਾਂ (pitch)…")
    f0, voiced, prob = librosa.pyin(y, fmin=65.0, fmax=1000.0, sr=16000, frame_length=1024,
                                    hop_length=hop, fill_na=np.nan)
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=hop)[0][: len(f0)]
    ok = voiced & (prob > 0.45) & (rms > 10 ** (-42 / 20) * (rms.max() + 1e-9))
    f0 = np.where(ok, f0, np.nan)
    # ਛੋਟੀ ਛਾਲ-ਗੜਬੜ ਹਟਾਓ (median, ਸਿਰਫ਼ ਆਵਾਜ਼ ਵਾਲੇ frames ਵਿੱਚ)
    f = f0.copy()
    for i in range(2, len(f) - 2):
        w = f0[i - 2:i + 3]
        w = w[np.isfinite(w)]
        if np.isfinite(f0[i]) and len(w) >= 3:
            f[i] = np.median(w)
    t = np.arange(len(f)) * hop / 16000.0
    return f, t, rms / (rms.max() + 1e-9)


def render_tune(f0, t, amp, sr=22050):
    """f0 ਦੀ ਲਕੀਰ ਉੱਤੇ ਹਾਰਮੋਨੀਅਮ ਵਰਗੀ ਆਵਾਜ਼ — ਮੀਂਡ/ਗਮਕ ਉਵੇਂ ਹੀ ਰਹਿੰਦੇ ਹਨ."""
    n = int((t[-1] + 0.3) * sr) if len(t) else sr
    ts = np.arange(n) / sr
    fi = np.interp(ts, t, np.nan_to_num(f0, nan=0.0))
    on = np.interp(ts, t, np.isfinite(f0).astype(float))
    a = np.interp(ts, t, amp) * on
    k = max(1, int(0.015 * sr))                    # 15 ms ਨਰਮ ਸ਼ੁਰੂ/ਅੰਤ
    a = np.convolve(a, np.ones(k) / k, mode="same")
    a = 0.25 + 0.75 * np.clip(a / (a.max() + 1e-9), 0, 1) * (a > 0.02)
    a *= (on > 0.5)
    a = np.convolve(a, np.ones(k) / k, mode="same")
    ph = 2 * np.pi * np.cumsum(fi) / sr
    tone = sum((1.0 / h ** 1.15) * np.sin(h * ph + 0.3 * h) for h in range(1, 9))
    tone *= 1 + 0.02 * np.sin(2 * np.pi * 5.5 * ts)    # ਹਾਰਮੋਨੀਅਮ ਦੀ ਹਲਕੀ ਧੜਕ
    out = (tone * a).astype(np.float32)
    peak = float(np.max(np.abs(out))) or 1.0
    return out * (0.8 / peak), sr


def tuning_offset(f0):
    """ਸਾਰੇ ਗੀਤ ਦੀ ਟਿਊਨਿੰਗ (semitone ਦਾ ਹਿੱਸਾ, -0.5..0.5): ਹਾਰਮੋਨੀਅਮ A440 ਤੇ ਨਾ ਹੋਵੇ ਤਾਂ ਵੀ ਸੁਰ ਠੀਕ ਗਿਣੇ ਜਾਣ."""
    v = f0[np.isfinite(f0)]
    if len(v) < 20:
        return 0.0
    m = 69 + 12 * np.log2(v / 440.0)
    ang = 2 * np.pi * (m - np.round(m))
    return float(np.angle(np.mean(np.exp(1j * ang))) / (2 * np.pi))


def notes_from_contour(f0, t, min_dur=0.10, merge_gap=0.06, tuning=0.0):
    """ਲਕੀਰ → ਸੁਰ (start, dur, midi). ਗਮਕ ਵਾਲੇ ਛੋਟੇ ਟੁਕੜੇ ਗੁਆਂਢੀ ਸੁਰ ਵਿੱਚ ਮਿਲਾਏ ਜਾਂਦੇ ਹਨ."""
    if not len(t):
        return []
    dt = t[1] - t[0] if len(t) > 1 else 0.02
    midi = np.where(np.isfinite(f0), np.round(69 + 12 * np.log2(np.maximum(f0, 1e-6) / 440.0) - tuning), -1).astype(int)
    notes, cur, start = [], None, 0
    for i, m in enumerate(list(midi) + [-1]):
        if m != cur:
            if cur is not None and cur >= 0:
                notes.append([start * dt, (i - start) * dt, int(cur)])
            cur, start = m, i
    # ਬਹੁਤ ਛੋਟੇ ਟੁਕੜੇ: ਪਿਛਲੇ ਨਾਲ ਜੋੜੋ ਜਾਂ ਛੱਡੋ
    out = []
    for s, d, m in notes:
        if out and s - (out[-1][0] + out[-1][1]) <= merge_gap and (m == out[-1][2] or d < min_dur):
            out[-1][1] = s + d - out[-1][0]
            continue
        if d >= min_dur:
            out.append([s, d, m])
    return [(round(s, 3), round(d, 3), m) for s, d, m in out]


def write_midi(notes, path, bpm=120.0, program=20, name="ਧੁਨ"):
    """ਬਿਨਾਂ ਕਿਸੇ library ਦੇ ਸਾਦੀ MIDI (format 0). program 20 = Reed Organ (ਹਾਰਮੋਨੀਅਮ ਦੇ ਨੇੜੇ)."""
    ppq = 480
    tps = ppq * bpm / 60.0

    def vlq(v):
        v = int(max(0, v))
        b = [v & 0x7F]
        v >>= 7
        while v:
            b.insert(0, (v & 0x7F) | 0x80)
            v >>= 7
        return bytes(b)

    tempo = int(60_000_000 / bpm)
    nm = name.encode("utf-8")
    ev = [vlq(0) + b"\xff\x03" + vlq(len(nm)) + nm,
          vlq(0) + b"\xff\x51\x03" + tempo.to_bytes(3, "big"),
          vlq(0) + bytes([0xC0, program & 0x7F])]
    timeline = []
    for s, d, m in notes:
        if 0 <= m <= 127:
            timeline.append((int(round(s * tps)), 1, m))
            timeline.append((int(round((s + d) * tps)), 0, m))
    timeline.sort(key=lambda x: (x[0], x[1]))
    last = 0
    for tick, on, m in timeline:
        ev.append(vlq(tick - last) + bytes([0x90 if on else 0x80, m, 90 if on else 0]))
        last = tick
    ev.append(vlq(0) + b"\xff\x2f\x00")
    trk = b"".join(ev)
    data = b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big") + \
        ppq.to_bytes(2, "big") + b"MTrk" + len(trk).to_bytes(4, "big") + trk
    Path(path).write_bytes(data)


def estimate_sa(f0, background=None, sr=SR, tuning=0.0):
    """
    Sa ਦਾ ਅੰਦਾਜ਼ਾ. ਭਾਰਤੀ ਸੰਗੀਤ ਵਿੱਚ Sa ਸਭ ਤੋਂ ਪੱਕਾ ਪਿਛੋਕੜ (ਤਾਨਪੁਰਾ / ਹਾਰਮੋਨੀਅਮ ਦਾ ਡਰੋਨ)
    ਵਿੱਚ ਸੁਣਦਾ ਹੈ, ਇਸ ਲਈ ਪਹਿਲਾਂ ਸਾਜ਼ਾਂ ਦਾ chroma (ਕਿਹੜੀ ਸੁਰ ਕਿੰਨੀ ਵਾਰ), ਫਿਰ ਗਾਇਕ ਦੀ ਧੁਨ.
    ਹਰ ਉਮੀਦਵਾਰ k: Sa + Pa (+7) + Ma (+5) ਦਾ ਭਾਰ. Returns (sa_hz, ਭਰੋਸਾ 0-1).
    """
    v = f0[np.isfinite(f0)]
    mel = np.zeros(12)
    if len(v) >= 20:
        pcs = np.mod(np.round(69 + 12 * np.log2(v / 440.0) - tuning), 12).astype(int)
        mel = np.bincount(pcs, minlength=12).astype(float)
        mel /= mel.sum()
    bg = np.zeros(12)
    if background is not None:
        try:
            import librosa
            b = librosa.resample(np.asarray(background, dtype=np.float32)[: sr * 120], orig_sr=sr, target_sr=22050)
            if np.sqrt(np.mean(b ** 2)) > 1e-4:
                c = librosa.feature.chroma_cqt(y=b, sr=22050, hop_length=2048, tuning=tuning)
                bg = c.mean(axis=1)
                bg = np.roll(bg, 0) / (bg.sum() + 1e-9)          # bin 0 = C (midi % 12 == 0)
        except Exception:
            pass
    w_bg = 1.0 if bg.any() else 0.0
    score = np.array([w_bg * (bg[k] + 0.5 * bg[(k + 7) % 12] + 0.3 * bg[(k + 5) % 12]) +
                      0.7 * (mel[k] + 0.6 * mel[(k + 7) % 12] + 0.25 * mel[(k + 5) % 12]) for k in range(12)])
    if not score.any():
        return 261.63, 0.0
    k = int(np.argmax(score))
    srt = np.sort(score)
    conf = float((srt[-1] - srt[-2]) / (srt[-1] + 1e-9))
    sa_midi = k + tuning + 12 * 4                                 # C4 ਦੇ ਸਪਤਕ ਤੋਂ ਸ਼ੁਰੂ
    if len(v):                                                    # ਸਪਤਕ: ਧੁਨ ਦਾ ਮੱਧ [Sa, Sa') ਵਿੱਚ
        med = float(np.median(69 + 12 * np.log2(v / 440.0)))
        while med < sa_midi:
            sa_midi -= 12
        while med >= sa_midi + 12:
            sa_midi += 12
    return round(440.0 * 2 ** ((sa_midi - 69) / 12), 2), round(conf, 2)


def sargam_text(notes, sa_hz, title="", tuning=0.0):
    """ਸੁਰ → ਸਰਗਮ ਲਿਖਤ, ਹਰ ਲਾਈਨ ਨਾਲ ਸਮਾਂ. notes ਦੇ midi ਪਹਿਲਾਂ ਹੀ tuning ਘਟਾ ਕੇ ਹਨ."""
    sa_midi = 69 + 12 * np.log2(sa_hz / 440.0) - tuning
    lines = [f"ਧੁਨ (ਸਰਗਮ) — {title}".strip(" —"),
             f"Sa ≈ {sa_hz:.1f} Hz (ਅੰਦਾਜ਼ਾ; ਗਲਤ ਲੱਗੇ ਤਾਂ ਸਾਰੀ ਲਿਖਤ ਉਸੇ ਹਿਸਾਬ ਖਿਸਕਾ ਲਓ)",
             SARGAM_HELP, ""]
    row, row_t = [], None
    for s, d, m in notes:
        rel = int(round(m - sa_midi))
        sw = SARGAM[rel % 12]
        octv = rel // 12
        tok = ("." * -octv + sw) if octv < 0 else (sw + "'" * octv)
        if row_t is None:
            row_t = s
        row.append(tok)
        if len(row) >= 16:
            lines.append(f"[{int(row_t // 60)}:{int(row_t % 60):02d}]  " + " ".join(row))
            row, row_t = [], None
    if row:
        lines.append(f"[{int(row_t // 60)}:{int(row_t % 60):02d}]  " + " ".join(row))
    return "\n".join(lines) + "\n"


# ═════════════════════════════════════════════════════════════════════════════
#  5. ਪੂਰਾ ਕੰਮ: ਗੀਤ → ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਹਿੱਸੇ
# ═════════════════════════════════════════════════════════════════════════════
def split(song, title=None, engine="auto", progress=None, lib=None):
    """
    engine: "auto" (demucs ਜੇ ਮਿਲੇ, ਨਹੀਂ ਤਾਂ basic) | "demucs" (ਨਾ ਮਿਲੇ ਤਾਂ ਗ਼ਲਤੀ) | "basic".
    Returns info dict (ਉਹੀ ਜੋ info.json ਵਿੱਚ ਲਿਖਿਆ ਜਾਂਦਾ ਹੈ) + "dir".
    """
    import librosa
    song = Path(song).expanduser()
    if not song.exists():
        raise FileNotFoundError(str(song))
    lib = Path(lib or LIB)
    title = (title or song.stem).strip()
    out = lib / f"{_slug(title)}_{time.strftime('%Y%m%d-%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    _say(progress, 3, "📂 ਗੀਤ ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ…")
    y = load_audio(song)
    if y.shape[1] < SR:
        raise ValueError("ਗੀਤ 1 ਸਕਿੰਟ ਤੋਂ ਛੋਟਾ ਹੈ")
    # ਅਸਲ ਗੀਤ ਸਾਂਭੋ: ਆਵਾਜ਼ ਵਾਲੀ ਫਾਈਲ ਉਵੇਂ ਹੀ; ਵੀਡੀਓ ਤੋਂ ਸਿਰਫ਼ ਆਵਾਜ਼
    if song.suffix.lower() in VIDEO_EXT:
        orig = out / "original.wav"
        save_wav(orig, y)
    else:
        orig = out / ("original" + song.suffix.lower())
        shutil.copy2(song, orig)

    used, note = None, ""
    stems = None
    if engine in ("auto", "demucs"):
        try:
            if demucs_here():
                _say(progress, 15, "🤖 AI ਵੰਡ (demucs)…")
                stems, used = _demucs_api(y), "demucs"
            else:
                py = demucs_helper_python()
                if py:
                    tmp = out / "_in.wav"
                    import soundfile as sf
                    sf.write(str(tmp), y.T, SR, subtype="FLOAT")
                    try:
                        stems, used = _demucs_subprocess(py, tmp, out, progress), "demucs"
                    finally:
                        if tmp.exists():
                            tmp.unlink()
        except Exception as e:
            note = f"demucs ਨਹੀਂ ਚੱਲਿਆ ({str(e)[:160]}); "
            if engine == "demucs":
                raise
        if stems is None and engine == "demucs":
            raise RuntimeError(demucs_status()[1])
    if stems is None:
        stems, used = basic_split(y, SR, progress), "basic"
        note += "AI ਤੋਂ ਬਿਨਾਂ ਮੋਟਾ ਵੱਖਰਾ (HPSS + REPET-SIM): ਆਵਾਜ਼ ਵਿੱਚ ਕੁਝ ਸਾਜ਼ ਸੁਣ ਸਕਦਾ ਹੈ."

    _say(progress, 60, "💾 ਹਿੱਸੇ ਸੇਵ…")
    files = {}
    for name in ("vocals", "drums", "bass", "other"):
        save_wav(out / PART_INFO[name][1], stems[name])
        files[name] = PART_INFO[name][1]
    inst = y - stems["vocals"]                      # ਆਵਾਜ਼ + ਸੰਗੀਤ = ਅਸਲ ਗੀਤ (ਬਿਲਕੁਲ)
    save_wav(out / "instrumental.wav", inst)
    files["instrumental"] = "instrumental.wav"
    files["original"] = orig.name

    _say(progress, 68, "🥁 ਲੈਅ (BPM)…")
    try:
        drums_m = librosa.resample(stems["drums"].mean(0), orig_sr=SR, target_sr=22050)
        tempo = librosa.beat.beat_track(y=drums_m, sr=22050)[0]
        bpm = float(np.atleast_1d(tempo)[0])
    except Exception:
        bpm = 0.0

    # ਧੁਨ ਗਾਇਕ ਦੀ ਆਵਾਜ਼ ਤੋਂ; ਆਵਾਜ਼ ਬਹੁਤ ਮੱਧਮ ਹੋਵੇ (ਸਾਜ਼-ਸੰਗੀਤ) ਤਾਂ ਸਾਜ਼ਾਂ ਤੋਂ
    def _rms(a):
        return float(np.sqrt(np.mean(a ** 2)) + 1e-12)
    vox_share = _rms(stems["vocals"]) / _rms(y)
    src_name = "vocals" if vox_share > 0.12 else "other"
    f0, t, amp = pitch_contour(stems[src_name].mean(0), SR, progress=progress)
    voiced_s = float(np.isfinite(f0).sum() * (t[1] - t[0])) if len(t) > 1 else 0.0
    notes, sa, sa_conf = [], 0.0, 0.0
    if voiced_s >= 1.0:
        _say(progress, 88, "🎹 ਧੁਨ: ਹਾਰਮੋਨੀਅਮ, MIDI, ਸਰਗਮ…")
        tune, tsr = render_tune(f0, t, amp)
        save_wav(out / "tune.wav", tune, tsr)
        tuning = tuning_offset(f0)
        notes = notes_from_contour(f0, t, tuning=tuning)
        write_midi(notes, out / "tune.mid", bpm=bpm if 40 <= bpm <= 240 else 120.0)
        bg_mono = (stems["other"] + stems["bass"]).mean(0)          # ਤਾਨਪੁਰਾ/ਹਾਰਮੋਨੀਅਮ ਇੱਥੇ
        sa, sa_conf = estimate_sa(f0, bg_mono, SR, tuning)
        (out / "tune_sargam.txt").write_text(sargam_text(notes, sa, title, tuning), encoding="utf-8")
        files.update({"tune": "tune.wav", "tune_mid": "tune.mid", "sargam": "tune_sargam.txt"})

    raag = None
    try:
        _say(progress, 94, "🎼 ਰਾਗ ਦਾ ਅੰਦਾਜ਼ਾ…")
        from raag_engine import identify
        seg = stems[src_name].mean(0)[: SR * 90]
        r = identify(seg, SR, sa_hz=sa or None)
        if r and r.get("top"):
            raag = {"top": r.get("top"), "confidence": r.get("confidence"), "certain": bool(r.get("certain"))}
    except Exception:
        pass

    info = {
        "title": title,
        "source_file": str(song),
        "added": time.strftime("%Y-%m-%d %H:%M"),
        "duration_s": _dur(y),
        "engine": used,
        "note": note.strip(),
        "bpm": round(bpm, 1),
        "tune_from": src_name,
        "tune_notes": len(notes),
        "sa_hz": round(sa, 2) if sa else None,
        "sa_confidence": sa_conf,
        "raag_guess": raag,
        "files": files,
        "build_seconds": round(time.time() - t0, 1),
    }
    (out / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    _say(progress, 100, f"✅ ਤਿਆਰ — {len(files)} ਹਿੱਸੇ ({'AI' if used == 'demucs' else 'ਮੋਟਾ ਵੱਖਰਾ'})")
    info["dir"] = str(out)
    return info


# ═════════════════════════════════════════════════════════════════════════════
#  6. ਲਾਇਬ੍ਰੇਰੀ (ਪੁਰਾਣੇ ਗੀਤ) ਅਤੇ ਡਾਊਨਲੋਡ
# ═════════════════════════════════════════════════════════════════════════════
def list_library(lib=None, include_layers=True):
    """
    ਸਾਰੇ ਗੀਤ, ਨਵੇਂ ਪਹਿਲਾਂ. ਹਰ ਇੱਕ: {title, added, engine, kind, dir, parts:[{key,label,path,what}]}.
    kind = "stems" (ਇਸ ਟੈਬ ਤੋਂ) ਜਾਂ "layers" (ਵਿਰਾਸਤ → Layers ਤੋਂ ਪੁਰਾਣੇ).
    """
    lib = Path(lib or LIB)
    items = []
    if lib.exists():
        for d in sorted(lib.iterdir(), reverse=True):
            f = d / "info.json"
            if not f.exists():
                continue
            try:
                info = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            parts = []
            seen_keys = set()
            if isinstance(info.get("parts"), list) and info["parts"]:
                for p in info["parts"]:
                    pp = Path(p.get("path", ""))
                    if pp.exists():
                        parts.append({"key": p["key"], "label": p.get("label", p["key"]),
                                      "path": str(pp), "what": p.get("what", "")})
                        seen_keys.add(p["key"])
            for key, label, fn, what in PARTS:
                if key in seen_keys:
                    continue
                name = info.get("files", {}).get(key)
                if name and (d / name).exists():
                    parts.append({"key": key, "label": label, "path": str(d / name), "what": what})
            items.append({"title": info.get("title", d.name), "added": info.get("added", ""),
                          "engine": info.get("engine", ""), "kind": "stems", "dir": str(d),
                          "info": info, "parts": parts})
    if include_layers and LAYER_INDEX.exists():
        try:
            idx = json.loads(LAYER_INDEX.read_text(encoding="utf-8"))
            rows = [x for v in (idx.values() if isinstance(idx, dict) else [idx]) for x in (v if isinstance(v, list) else [])]
        except Exception:
            rows = []
        songs = {}
        for x in rows:
            p = amrit_paths.ROOT / x.get("path", "")
            if not p.exists():
                continue
            key = (x.get("song") or "?", x.get("artist") or "")
            s = songs.setdefault(key, {"title": key[0] + (f" — {key[1]}" if key[1] and key[1] != "unknown" else ""),
                                       "added": x.get("added", ""), "engine": "", "kind": "layers",
                                       "dir": str(p.parent.parent), "info": {}, "parts": []})
            src = (x.get("analysis") or {}).get("separation_source", "")
            s["engine"] = s["engine"] or src
            layer = x.get("layer", "layer")
            label = {"vocals": "ਆਵਾਜ਼", "drums": "ਬੀਟ", "bass": "ਬੇਸ", "other": "ਸਾਜ਼",
                     "percussive": "ਬੀਟ (ਤਾਲ ਹਿੱਸਾ)", "harmonic": "ਸੁਰੀਲਾ ਹਿੱਸਾ", "melody": "ਧੁਨ"}.get(layer, layer)
            s["parts"].append({"key": layer, "label": label, "path": str(p),
                               "what": f"Layer Library · {layer}"})
            s["added"] = max(s["added"], x.get("added", ""))
        items.extend(sorted(songs.values(), key=lambda s: s["added"], reverse=True))
    return items


def export(src, dest):
    """ਇੱਕ ਹਿੱਸਾ ਡਾਊਨਲੋਡ: dest .mp3 ਹੋਵੇ ਤਾਂ ffmpeg ਨਾਲ MP3 (320k), ਨਹੀਂ ਤਾਂ ਸਿੱਧੀ ਕਾਪੀ."""
    src, dest = Path(src), Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.suffix.lower() == ".mp3" and src.suffix.lower() != ".mp3":
        if not FFMPEG:
            raise RuntimeError("MP3 ਲਈ ffmpeg ਚਾਹੀਦਾ ਹੈ (brew install ffmpeg) — WAV ਚੁਣੋ")
        r = subprocess.run([FFMPEG, "-y", "-v", "error", "-i", str(src), "-b:a", "320k", str(dest)],
                           capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr[-300:])
    else:
        shutil.copy2(src, dest)
    return str(dest)


def export_zip(item, dest):
    """ਇੱਕ ਗੀਤ ਦੇ ਸਾਰੇ ਹਿੱਸੇ ਇੱਕ zip ਵਿੱਚ."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    base = _slug(item["title"])
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for p in item["parts"]:
            z.write(p["path"], f"{base}/{p['key']}_{os.path.basename(p['path'])}"
                    if item["kind"] == "layers" else f"{base}/{os.path.basename(p['path'])}")
        info = Path(item["dir"]) / "info.json"
        if item["kind"] == "stems" and info.exists():
            z.write(info, f"{base}/info.json")
    return str(dest)


# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "--demucs-worker":
        _worker(a[1], a[2])
        sys.exit(0)
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    if a[0] == "--list":
        for it in list_library():
            print(f"{it['added']:16s}  {it['kind']:6s}  {it['engine'] or '-':7s}  {it['title']}  ({len(it['parts'])} ਹਿੱਸੇ)")
        sys.exit(0)
    title = next((a[i + 1] for i, x in enumerate(a[:-1]) if x == "--title"), None)
    engine = next((a[i + 1] for i, x in enumerate(a[:-1]) if x == "--engine"), "auto")
    print(demucs_status()[1])
    info = split(a[0], title=title, engine=engine, progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True))
    print(json.dumps({k: info[k] for k in ("dir", "engine", "bpm", "tune_notes", "sa_hz", "raag_guess", "note")},
                     ensure_ascii=False, indent=1))
