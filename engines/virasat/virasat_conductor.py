# -*- coding: utf-8 -*-
"""
virasat_conductor.py — 🎼 System 6: Master Orchestrator Connecting All 6 Independent Systems
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Routes any recording automatically through ONLY the specialist systems it needs:

  [System 1: SceneBrain]  12 physical meters -> Solo Katha / Kirtan / Gurdwara Hall / Tape / Song
         │
         ├──► Mode A (Solo Katha / Gurdwara Hall / Archival Tape):
         │      Wow/Flutter -> De-clip -> De-click -> De-hum -> V4 Hybrid
         │      -> Sub-Floor Soft Polish -> AirPods Lead-Only Isolation (kids/bg off)
         │      -> WPE De-Reverb (if echo) -> EQ + Auto-Leveler + Dragonfly 17%
         │      -> -14 LUFS + 24-bit/48kHz WAV + CEDAR Quality Gate (`noise_removed.wav`)
         │
         └──► Mode B (Gurbani Kirtan / Full Song):
                Cascaded LayerEngine (BS-RoFormer + Karaoke RoFormer + SCNet-XL Beats
                + HTDemucs 6s + Kirtan 4-Layer Tanpura/Tabla/Harmonium Split)
                -> Per-Layer Independent Specialists (Voice / Beats / Tonal Melody)
                -> Multi-Layer Custom Mixer (`mix_layers()`) -> Quality Gate

CLI:
  python3 engines/virasat_conductor.py recording.mp3 --analyze-only
  python3 engines/virasat_conductor.py recording.mp3 --auto
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_amrit_root = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != os.path.dirname(_amrit_root):
    _amrit_root = os.path.dirname(_amrit_root)
if _amrit_root not in sys.path:
    sys.path.insert(0, _amrit_root)
try:
    import amrit_paths  # noqa: E402,F401
except Exception:
    pass

import numpy as np
import soundfile as sf

SR = 44100


def analyze(src: str | Path, run_tagger: bool = False) -> dict:
    """System 1 entry point: 12-point SceneBrain analysis & routing recipe."""
    import scene_brain as sb
    return sb.analyze_scene(src, sr=SR, run_tagger=run_tagger)


def run_auto(src: str | Path, title: str | None = None, progress=None) -> dict:
    """
    Fully automatic end-to-end studio routing:
      1. Analyze with SceneBrain (12 meters)
      2. Dispatch to the exact specialist pipeline recommended by physics
      3. Return unified result dict with analysis + outputs
    """
    import scene_brain as sb
    if progress:
        progress(2, "🧠 System 1 (SceneBrain): 12 ਮੀਟਰਾਂ ਨਾਲ ਜਾਂਚ…")
    analysis = sb.analyze_scene(src, sr=SR)
    recipe = analysis["recipe"]

    if recipe["pipeline"] == "layer_engine":
        import layer_engine as le
        res = le.separate_layers(
            src,
            title=title,
            profile=recipe["layer_profile"] or "pro_kirtan",
            restore_layers=bool(recipe["voice_opts"].get("restore_layers", True)),
            progress=progress,
        )
        return {"pipeline": "layer_engine", "analysis": analysis, "result": res}

    import voice_rescue as vr
    res = vr.rescue(
        src,
        title=title,
        mode="voice",
        engine="none",
        opts=recipe["voice_opts"],
        progress=progress,
    )
    return {"pipeline": "voice_rescue", "analysis": analysis, "result": res}


def mix_layers(
    layer_specs: list[dict],
    out_path: str | Path,
    sr: int = SR,
    target_lufs: float | None = -14.0,
) -> dict:
    """
    System 4 Multi-Layer Pro Mixer:
      `layer_specs`: list of dicts: [{"key": ..., "path": ..., "gain": 1.0, "mute": False, "solo": False}]
      Respects DAW Solo/Mute rules:
        - If ANY layer has `solo=True`, ONLY soloed (non-muted) layers play.
        - Otherwise all non-muted layers play weighted by `gain` (0.0..1.5+).
      Applies safe mastering limiter (`-14 LUFS / -1.0 dBTP` if target_lufs set) and saves 24-bit WAV.
    """
    import voice_rescue as vr
    from loudness import master

    any_solo = any(bool(s.get("solo")) for s in layer_specs)
    active = []
    for s in layer_specs:
        if s.get("mute"):
            continue
        if any_solo and not s.get("solo"):
            continue
        g = float(s.get("gain", 1.0))
        if g <= 0.001:
            continue
        p = Path(s["path"])
        if p.exists() and p.suffix.lower() in (".wav", ".mp3", ".flac", ".m4a", ".ogg"):
            active.append((s.get("key", p.stem), str(p), g))

    if not active:
        raise ValueError("ਘੱਟੋ-ਘੱਟ ਇੱਕ layer ਚਾਲੂ (unmuted) ਰੱਖੋ · Enable at least one audio layer to mix")

    tracks = []
    max_len = 0
    for key, path, g in active:
        y = vr.load(path, sr=sr)
        if y.ndim == 1:
            y = np.stack([y, y], axis=1)
        max_len = max(max_len, len(y))
        tracks.append((key, y, g))

    mix_buf = np.zeros((max_len, 2), dtype=np.float64)
    for _, y, g in tracks:
        mix_buf[:len(y)] += y.astype(np.float64) * g

    mix_f32 = mix_buf.astype(np.float32)
    rep = {}
    if target_lufs is not None:
        mix_f32, rep = master(mix_f32, sr, target_lufs, -1.0)
    else:
        pk = float(np.max(np.abs(mix_f32)) + 1e-12)
        if pk > 0.98:
            mix_f32 = (mix_f32 * (0.98 / pk)).astype(np.float32)

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_p), np.clip(mix_f32, -1.0, 1.0), int(sr), subtype="PCM_24")

    return {
        "path": str(out_p),
        "active_layers": [k for k, _, _ in active],
        "duration_s": round(max_len / float(sr), 2),
        "master": rep,
    }


if __name__ == "__main__":
    import argparse
    import scene_brain as sb
    ap = argparse.ArgumentParser(description="🎼 Amrit Virasat Conductor (6-System Orchestrator)")
    ap.add_argument("src")
    ap.add_argument("--analyze-only", action="store_true")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--title")
    a = ap.parse_args()
    if a.analyze_only or not a.auto:
        an = analyze(a.src)
        print(sb.format_report(an))
    else:
        out = run_auto(a.src, title=a.title, progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True))
        print(json.dumps({"pipeline": out["pipeline"], "scene": out["analysis"]["scene"],
                          "dir": out["result"].get("dir")}, ensure_ascii=False, indent=2))
