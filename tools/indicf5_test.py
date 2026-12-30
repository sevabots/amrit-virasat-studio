#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
indicf5_test.py — one-sentence smoke test of the downloaded IndicF5 Punjabi TTS
════════════════════════════════════════════════════════════════════════════
Run with the dedicated venv (torch 2.14 + f5_tts 0.1.0 from ai4bharat/IndicF5):
    .venv_indicf5/bin/python indicf5_test.py

NOT executed during the 2026-09-03 audit: only ~2.9 GB RAM was available with
Qwythos resident and a 232-page OCR job running; a 1.3 GB F5 model on top has
caused Metal OOM crash-loops on this Mac before. Run it when Qwythos is idle or
stopped (launchctl kill SIGTERM gui/$(id -u)/com.amrit.qwythosserver).

Notes: the HF mirror 6Morpheus6/IndicF5 ships only model.safetensors +
checkpoints/vocab.txt + prompts/ (no config/modeling code), so it is loaded the
F5-TTS way (DiT base config) rather than via transformers AutoModel.
IndicF5 is zero-shot: it needs a reference clip + its exact transcript.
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
import glob, os, subprocess, sys, time
from pathlib import Path

SNAP = sorted(glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--6Morpheus6--IndicF5/snapshots/*/")))[-1]
CKPT = os.path.join(SNAP, "model.safetensors")
VOCAB = os.path.join(SNAP, "checkpoints", "vocab.txt")
OUT = amrit_paths.ROOT / "audiobooks" / "_indicf5_test"
OUT.mkdir(parents=True, exist_ok=True)

REF_TEXT = "ਗੁਰਦੁਆਰਾ ਗੁਰੂ ਦਾ ਦਰ ਹੈ, ਜਿਥੇ ਕੋਈ ਵੀ ਵਿਅਕਤੀ ਕਿਸੇ ਭੇਦ ਭਾਵ ਤੋਂ ਬਿਨਾਂ ਆ ਸਕਦਾ ਹੈ।"
GEN_TEXT = "ਪੰਜਾਬ ਦੀ ਧਰਤੀ ਉੱਤੇ ਸਵੇਰ ਦਾ ਚਾਨਣ ਫੈਲ ਰਿਹਾ ਸੀ। ਪਿੰਡ ਦੇ ਬਾਹਰਵਾਰ ਪੁਰਾਣੇ ਤੂਤਾਂ ਵਾਲੇ ਖੂਹ ਉੱਤੇ ਟੱਲੀਆਂ ਦੀ ਮਿੱਠੀ ਆਵਾਜ਼ ਗੂੰਜ ਰਹੀ ਸੀ।"


def make_reference(path: Path) -> Path:
    """A known-transcript Punjabi reference clip (gTTS) if no human clip is given."""
    if path.exists():
        return path
    # gTTS is rate-limited (429) today → local MMS voice for the reference (same sentence = same ref_text)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from virasat_book_pipeline import Narrator
    Narrator("mms_local", probe=False).synth(REF_TEXT, path)
    return path


def main():
    import torch
    # torchaudio 2.11 needs torchcodec to load files; use soundfile instead (offline, no extra dep)
    import torchaudio, soundfile as sf
    def _sf_load(path, *a, **k):
        data, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return torch.from_numpy(data.T.copy()), sr
    torchaudio.load = _sf_load
    from f5_tts.model import DiT
    from f5_tts.infer.utils_infer import load_model, load_checkpoint, load_vocoder, preprocess_ref_audio_text, infer_process
    import soundfile as sf

    ref_wav = make_reference(OUT / "ref_gtts.wav")
    t0 = time.time()
    cfg = dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)   # F5-TTS base (IndicF5 arch)
    device = "cpu"   # MPS deliberately avoided (shares Metal with Qwythos)
    # this fork builds the model first, then loads the safetensors separately
    model = load_model(DiT, cfg, mel_spec_type="vocos", vocab_file=VOCAB, device=device)
    # The mirror checkpoint was saved from a torch.compile'd model: every key carries an
    # "_orig_mod." prefix, so the fork's load_checkpoint reports all keys missing/unexpected.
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
    if res.missing_keys:
        print("  first missing:", res.missing_keys[:5])
    if res.unexpected_keys:
        print("  first unexpected:", res.unexpected_keys[:5])
    if len(res.missing_keys) > 20:
        raise SystemExit("architecture mismatch — checkpoint keys do not fit the F5-TTS base DiT")
    model = model.to(device).eval()
    vocoder = load_vocoder(vocoder_name="vocos", device=device)   # charactr/vocos-mel-24khz is already in the HF cache
    print(f"loaded in {time.time()-t0:.1f}s")

    ref_audio, ref_text = preprocess_ref_audio_text(str(ref_wav), REF_TEXT, device=device)
    t1 = time.time()
    wav, sr, _ = infer_process(ref_audio, ref_text, GEN_TEXT, model, vocoder, mel_spec_type="vocos",
                               speed=1.0, nfe_step=16, cfg_strength=2.0, device=device)
    out = OUT / "indicf5_sample.wav"
    sf.write(str(out), wav, sr)
    print(f"synth {time.time()-t1:.1f}s → {out} ({len(wav)/sr:.1f}s audio @ {sr} Hz)")
    print("Now listen: afplay", out)


if __name__ == "__main__":
    sys.exit(main())
