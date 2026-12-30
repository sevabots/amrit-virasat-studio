#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Short comparison samples for Morcha Guru Ka Bagh narration:
   1) Gemini short call (Charon)   2) IndicF5 local zero-shot
Usage: .venv/bin/python tools/production/make_morcha_samples.py gemini
       .venv_indicf5/bin/python tools/production/make_morcha_samples.py indicf5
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
import sys
from pathlib import Path

ROOT = amrit_paths.ROOT   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (ਪਹਿਲਾਂ: Path(__file__).resolve().parent)
OUT = ROOT / "audiobooks" / "MORCHA_GURU_KA_BAGH" / "_samples"
OUT.mkdir(parents=True, exist_ok=True)

TEXT = ("ਗੁਰਦੁਆਰਾ ਗੁਰੂ ਦਾ ਦਰ ਹੈ, ਜਿੱਥੇ ਕੋਈ ਵੀ ਵਿਅਕਤੀ ਕਿਸੇ ਭੇਦ-ਭਾਵ ਤੋਂ ਬਿਨਾਂ ਆ ਸਕਦਾ ਹੈ। "
        "ਭਾਈ ਕਾਨ੍ਹ ਸਿੰਘ ਨਾਭਾ ਅਨੁਸਾਰ ਇਹ ਸ਼ਰਨਾਰਥੀ ਲਈ ਦੁਰਗ ਅਤੇ ਮੁਸਾਫ਼ਰਾਂ ਲਈ ਵਿਸ਼ਰਾਮ ਦਾ ਅਸਥਾਨ ਹੈ। "
        "ਅਠਾਰ੍ਹਵੀਂ ਸਦੀ ਦੌਰਾਨ ਜ਼ਾਲਮ ਸਰਕਾਰਾਂ ਖ਼ਿਲਾਫ਼ ਜੂਝਦੇ ਸਿੰਘਾਂ ਨੇ ਜਦੋਂ ਘੋੜਿਆਂ ਦੀਆਂ ਕਾਠੀਆਂ 'ਤੇ ਨਿਵਾਸ ਕੀਤਾ, "
        "ਉਸ ਸਮੇਂ ਗੁਰਦੁਆਰਿਆਂ ਦੀ ਸੇਵਾ ਉਦਾਸੀ ਕਰਦੇ ਰਹੇ।")

def gemini():
    sys.path.insert(0, str(ROOT))
    from virasat_book_pipeline import Narrator
    out = OUT / "sample_gemini_charon.wav"
    used = Narrator("gemini").synth(TEXT, out)
    print(f"gemini engine={used} -> {out}")

def indicf5():
    import glob, os, time
    import torch
    import torchaudio, soundfile as sf
    def _sf_load(path, *a, **k):
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return torch.from_numpy(data.T.copy()), sr
    torchaudio.load = _sf_load
    from f5_tts.model import DiT
    from f5_tts.infer.utils_infer import load_model, load_checkpoint, load_vocoder, preprocess_ref_audio_text, infer_process

    sys.path.insert(0, str(ROOT))
    from indicf5_test import SNAP, CKPT, VOCAB, REF_TEXT, make_reference

    ref_wav = make_reference(ROOT / "audiobooks" / "_indicf5_test" / "ref_gtts.wav")
    cfg = dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)
    device = "cpu"
    model = load_model(DiT, cfg, mel_spec_type="vocos", vocab_file=VOCAB, device=device)
    from safetensors.torch import load_file
    sd = load_file(CKPT, device="cpu")
    def _strip(k):
        for pre in ("ema_model._orig_mod.", "ema_model.", "_orig_mod."):
            if k.startswith(pre):
                return k[len(pre):]
        return k
    sd = {_strip(k): v for k, v in sd.items() if not k.startswith(("step", "initted"))}
    if "ema_model_state_dict" in sd:
        sd = sd["ema_model_state_dict"]
    res = model.load_state_dict(sd, strict=False)
    print(f"state_dict: missing={len(res.missing_keys)} unexpected={len(res.unexpected_keys)}")
    model = model.to(device).eval()
    vocoder = load_vocoder(vocoder_name="vocos", device=device)

    ref_audio, ref_text = preprocess_ref_audio_text(str(ref_wav), REF_TEXT, device=device)
    t1 = time.time()
    wav, sr, _ = infer_process(ref_audio, ref_text, TEXT, model, vocoder, mel_spec_type="vocos",
                               speed=1.0, nfe_step=16, cfg_strength=2.0, device=device)
    out = OUT / "sample_indicf5.wav"
    sf.write(str(out), wav, sr)
    print(f"synth {time.time()-t1:.1f}s -> {out} ({len(wav)/sr:.1f}s @ {sr} Hz)")

if __name__ == "__main__":
    {"gemini": gemini, "indicf5": indicf5}[sys.argv[1]]()
