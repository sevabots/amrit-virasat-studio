# -*- coding: utf-8 -*-
"""
layer_engine.py — 🧬 System 2: Cascaded Multi-Layer Separator + Per-Layer Specialist Restorer
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
World's #1 MVSEP / SpectraLayers methodology — every specialist model handles ONLY what it is #1 at:

  Stage 1 (Voice Specialist)       : BS-RoFormer-Viperx-1297  → Lead+Backing Voice vs Clean Instrumental
  Stage 2 (Lead / Sangat Chorus)   : Karaoke MelBand Roformer → Lead Voice vs Backing / Chorus (optional)
  Stage 3 (Beats / Bass / Melody)  : SCNet-XL (SDR 9.81) on Clean Instrumental → Drums/Tabla, Bass, Melody
  Stage 4 (Sub-Beats 6-Part)       : MDX23C DrumSep 6-stem on Drums → Kick/Bayan, Snare/Dayan, Toms, HH, Crash, Ride (optional)
  Stage 5 (6-Stem Melodic)         : HTDemucs 6s on Clean Instrumental → Guitar/Plucked, Piano/Keys, Other Strings (optional)
  Stage 6 (Per-Layer Restore)      : Each layer restored by ITS OWN acoustic specialist (optional):
                                       • Voice   -> V4 Hybrid + Sub-Floor Soft Polish (0% syllable loss)
                                       • Beats   -> Transient-safe (De-click OFF, 28Hz HP + gentle dehiss)
                                       • Melody  -> Tonal-safe noise_judge (protects Harmonium/Tanpura sur)

Saves into ROOT/stems_library/<slug>_<timestamp>/ using the standard Virasat info.json schema
so StemsPanel, Player, Zip Export, and Editor work seamlessly with every separated layer!

CLI:
  python3 engines/analysis/layer_engine.py song.mp3 --profile pro_4layer
  python3 engines/analysis/layer_engine.py kirtan.mp3 --profile pro_6stem --lead-split --restore-layers
"""
from __future__ import annotations

import os
import sys

_amrit_root = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_amrit_root, "amrit_paths.py")) \
        and _amrit_root != os.path.dirname(_amrit_root):
    _amrit_root = os.path.dirname(_amrit_root)
if _amrit_root not in sys.path:
    sys.path.insert(0, _amrit_root)
try:
    import amrit_paths  # noqa: E402,F401
except Exception:
    amrit_paths = None

import json
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 44100
ROOT = Path(amrit_paths.ROOT) if amrit_paths else Path(_amrit_root)
LIB = ROOT / "stems_library"

# Exact verified checkpoints supported natively by audio-separator (.venv_ai)
LAYER_MODELS = {
    "vocals": "model_bs_roformer_ep_317_sdr_12.9755.ckpt",
    "karaoke": "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt",
    "scnet_xl": "model_scnet_ep_54_sdr_9.8051.ckpt",
    "drumsep6": "aufr33-jarredou_DrumSep_model_mdx23c_ep_141_sdr_10.8059.ckpt",
    "htdemucs_6s": "htdemucs_6s.yaml",
    "htdemucs_ft": "htdemucs_ft.yaml",
}

PROFILES = {
    "pro_4layer": {
        "label": "🧬 Pro Cascaded (BS-RoFormer Voice + SCNet-XL Beats/Bass/Melody)",
        "lead_split": False,
        "melodic_6s": False,
        "sub_beats": False,
    },
    "pro_6stem": {
        "label": "🎼 Pro 6-Stem (BS-RoFormer + SCNet-XL Beats + HTDemucs 6s Guitar/Piano/Strings)",
        "lead_split": False,
        "melodic_6s": True,
        "sub_beats": False,
    },
    "pro_kirtan": {
        "label": "🏛 Pro Kirtan / Full Layers (Lead + Sangat Chorus + Tabla/Beats + 6-Stem Instruments)",
        "lead_split": True,
        "melodic_6s": True,
        "sub_beats": False,
    },
    "pro_full_studio": {
        "label": "🏆 Full Studio Unmix (Lead + Backing + 6-Part Sub-Beats + 6-Stem Instruments)",
        "lead_split": True,
        "melodic_6s": True,
        "sub_beats": True,
    },
}

LAYER_META = {
    "vocals": ("🎤 ਆਵਾਜ਼ (BS-RoFormer)", "vocals.wav", "ਪੂਰੀ ਗਾਇਕੀ / ਬੋਲ — #1 BS-RoFormer ਵੰਡ"),
    "lead_vocals": ("🎙 ਮੁੱਖ ਆਵਾਜ਼ (Lead)", "lead_vocals.wav", "ਸਿਰਫ਼ ਮੁੱਖ ਗਾਇਕ / ਰਾਗੀ (ਬਿਨਾਂ ਸਾਥੀ/ਸੰਗਤ)"),
    "backing_vocals": ("👥 ਸਾਥੀ ਆਵਾਜ਼ / ਸੰਗਤ (Backing)", "backing_vocals.wav", "ਸਾਥੀ ਗਾਇਕੀ / chorus / ਸੰਗਤ"),
    "drums": ("🥁 ਬੀਟ / ਤਬਲਾ (SCNet-XL)", "drums.wav", "ਤਬਲਾ / ਢੋਲਕੀ / drums — ਤਿੱਖੀ SCNet-XL ਵੰਡ"),
    "bass": ("🎸 ਬੇਸ / ਬਾਇਆ (SCNet-XL)", "bass.wav", "ਹੇਠਲੀ ਗੂੰਜ / bass / bayan low-end"),
    "other": ("🪕 ਸੁਰੀਲੇ ਸਾਜ਼ (Melody)", "other.wav", "ਹਾਰਮੋਨੀਅਮ, ਰਬਾਬ, ਦਿਲਰੁਬਾ, ਸਾਰੰਗੀ, ਤਾਨਪੁਰਾ"),
    "guitar": ("🎸 ਤਾਰ ਵਾਲੇ ਸਾਜ਼ (Guitar/Plucked)", "guitar.wav", "6-stem: ਤਾਰ ਵਾਲੇ ਸਾਜ਼ / plucked strings"),
    "piano": ("🎹 ਕੀਬੋਰਡ / ਹਾਰਮੋਨੀਅਮ-ਬਾਡੀ (Keys)", "piano.wav", "6-stem: piano / keys / harmonium body"),
    "tanpura_drone": ("🪕 ਤਾਨਪੁਰਾ ਡਰੋਨ (Tanpura Drone)", "tanpura_drone.wav", "Kirtan acoustic split: steady continuous sur drone"),
    "harmonium_saaj": ("🪗 ਹਾਰਮੋਨੀਅਮ / ਸੁਰੀਲੇ ਸਾਜ਼ (Melody)", "harmonium_saaj.wav", "Kirtan acoustic split: time-varying Harmonium / Rabab / Dilruba"),
    "tabla_bayan": ("🥁 ਤਬਲਾ ਬਾਇਆ (Low Thump)", "tabla_bayan.wav", "Kirtan acoustic split: Tabla low bass stroke (<185 Hz)"),
    "tabla_dayan": ("🥁 ਤਬਲਾ ਦਾਇਆ (Crisp Bols)", "tabla_dayan.wav", "Kirtan acoustic split: Tabla treble bols (>185 Hz)"),
    "instrumental": ("🎼 ਪੂਰਾ ਸੰਗੀਤ (ਬਿਨਾਂ ਆਵਾਜ਼)", "instrumental.wav", "ਸਾਫ਼ karaoke / ਪਿਛੋਕੜ ਸੰਗੀਤ"),
    "beat_kick": ("🥁 ਬੀਟ: Kick / ਬਾਇਆ", "beat_kick.wav", "Sub-beat: ਹੇਠਲੀ ਥਾਪ (kick / bayan)"),
    "beat_snare": ("🥁 ਬੀਟ: Snare / ਦਾਇਆ", "beat_snare.wav", "Sub-beat: ਤਿੱਖੇ ਬੋਲ (snare / dayan)"),
    "beat_toms": ("🥁 ਬੀਟ: Toms / ਢੋਲਕੀ", "beat_toms.wav", "Sub-beat: mid percussion / toms"),
    "beat_hh": ("✨ ਬੀਟ: Hi-Hat / ਛੈਣੇ", "beat_hh.wav", "Sub-beat: hi-hat / chhene / shimmer"),
    "beat_crash": ("✨ ਬੀਟ: Crash", "beat_crash.wav", "Sub-beat: crash accents"),
    "beat_ride": ("✨ ਬੀਟ: Ride / ਮੰਜੀਰਾ", "beat_ride.wav", "Sub-beat: ride / manjira"),
    "vocals_restored": ("⭐ ਸਾਫ਼ ਆਵਾਜ਼ (Voice Specialist)", "vocals_restored.wav", "V4 Hybrid + Sub-Floor Polish (0% ਅੱਖਰ ਕੱਟ)"),
    "drums_restored": ("⭐ ਸਾਫ਼ ਬੀਟ / ਤਬਲਾ (Beats Specialist)", "drums_restored.wav", "Transient-safe (De-click OFF, ਬੋਲ ਤਿੱਖੇ)"),
    "other_restored": ("⭐ ਸਾਫ਼ ਸਾਜ਼ (Tonal Specialist)", "other_restored.wav", "Tonal-protected noise_judge (ਸੁਰ ਸੁਰੱਖਿਅਤ)"),
}


def _say(progress, pct, msg):
    if progress:
        try:
            progress(int(pct), msg)
        except Exception:
            pass


def _save_wav(path: Path, y: np.ndarray, sr: int = SR) -> str:
    arr = np.asarray(y, dtype=np.float32)
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=1)
    elif arr.shape[0] == 2 and arr.shape[1] != 2:
        arr = arr.T
    sf.write(str(path), np.clip(arr, -1.0, 1.0), int(sr), subtype="PCM_24")
    return str(path)


def _load_wav_2d(path: str | Path, sr: int = SR) -> np.ndarray:
    import voice_rescue as vr
    return vr.load(str(path), sr=sr)


def _match_len(y: np.ndarray, n: int) -> np.ndarray:
    if len(y) >= n:
        return y[:n]
    return np.concatenate([y, np.zeros((n - len(y),) + y.shape[1:], dtype=y.dtype)])


def _find_stem(stems, keyword: str, avoid: tuple[str, ...] = ()) -> str | None:
    kw = keyword.lower()
    items = list(stems.items()) if isinstance(stems, dict) else [(os.path.basename(p).lower(), p) for p in stems]
    for label, p in items:
        hay = (str(label) + " " + os.path.basename(str(p))).lower()
        if kw in hay and not any(a in hay for a in avoid):
            return p
    return None


def engine_status() -> tuple[bool, str]:
    """Check whether .venv_ai + audio-separator is ready for cascaded LayerEngine."""
    import voice_rescue as vr
    py = vr.ai_python()
    if not py:
        return False, "audio-separator (.venv_ai) not found — install best AI in Voice Rescue tab first"
    cached = [k for k, fn in LAYER_MODELS.items() if (vr.MODEL_DIR / fn).exists()]
    return True, f"Cascaded LayerEngine ready ({len(cached)}/{len(LAYER_MODELS)} checkpoints cached locally)"


# ═════════════════════════════════════════════════════════════════════════════
#  PER-LAYER SPECIALIST RESTORATION (System 3 per-layer dispatch)
# ═════════════════════════════════════════════════════════════════════════════
def restore_layer_voice(y: np.ndarray, sr: int = SR) -> tuple[np.ndarray, list[str]]:
    """Voice Specialist: V4 Hybrid Defect Master + Sub-Floor Soft Polish (0% syllables eaten)."""
    import voice_rescue as vr
    import subfloor_polish as sp
    steps = []
    x, used = vr.hybrid_denoise(y, sr, prop_decrease=0.75, df3_cap_db=10.0)
    steps.append(used)
    x, sstats = sp.subfloor_polish(x, sr, max_db=6.5)
    steps.append(sstats["note"])
    return x.astype(np.float32), steps


def restore_layer_beats(y: np.ndarray, sr: int = SR) -> tuple[np.ndarray, list[str]]:
    """
    Beats / Tabla / Percussion Specialist:
      • De-click is STRICTLY OFF (never blunt Tabla bols or drum attack transients!)
      • Gentle 28 Hz sub-rumble filter + very light stationary hiss clean (strength <= 0.25).
    """
    from scipy.signal import butter, sosfiltfilt
    import voice_rescue as vr
    steps = []
    sos = butter(2, 28.0, btype="highpass", fs=sr, output="sos")
    x = sosfiltfilt(sos, np.asarray(y, np.float64), axis=0).astype(np.float32)
    steps.append("28 Hz sub-rumble HPF (De-click OFF — transients preserved)")
    x = vr.hiss_reduce(x, sr, strength=0.20)
    steps.append("gentle transient-safe dehiss (20%)")
    return x.astype(np.float32), steps


def restore_layer_melody(y: np.ndarray, sr: int = SR) -> tuple[np.ndarray, list[str]]:
    """
    Melodic Instruments Specialist (Harmonium, Rabab, Dilruba, Tanpura, Guitar, Piano):
      • Uses noise_judge.py with TONAL_MAX protection so sustained Tanpura/Harmonium sur
        are NEVER mistaken for tape hiss.
      • NEVER runs speech neural denoisers (like DeepFilterNet3) on instruments!
    """
    import noise_judge as nj
    j = nj.judge(y, sr)
    cleaned, rep, _ = nj.clean(y, sr, j)
    step = f"tonal-safe noise_judge ({int(round(rep.get('strength', 0) * 100))}% — Harmonium/Tanpura protected)"
    return cleaned.astype(np.float32), [step]


# ═════════════════════════════════════════════════════════════════════════════
#  CASCADED MULTI-LAYER SEPARATOR
# ═════════════════════════════════════════════════════════════════════════════
def separate_layers(
    src: str | Path,
    title: str | None = None,
    profile: str = "pro_4layer",
    lead_split: bool | None = None,
    melodic_6s: bool | None = None,
    sub_beats: bool | None = None,
    restore_layers: bool = False,
    progress=None,
    lib: Path | None = None,
) -> dict:
    """
    Run the cascaded multi-layer separation pipeline and save every layer cleanly into
    stems_library/<slug>_<timestamp>/ with standard Virasat info.json + layers_manifest.json.
    """
    import stem_splitter as ss
    import voice_rescue as vr
    import quality_gate as qg

    ok, msg = engine_status()
    if not ok:
        raise RuntimeError(msg)

    prof = PROFILES.get(profile, PROFILES["pro_4layer"])
    do_lead = prof["lead_split"] if lead_split is None else bool(lead_split)
    do_6s = prof["melodic_6s"] if melodic_6s is None else bool(melodic_6s)
    do_sub_beats = prof["sub_beats"] if sub_beats is None else bool(sub_beats)

    t0 = time.time()
    src_path = Path(src)
    title = (title or src_path.stem).strip() or "track"
    lib_dir = Path(lib) if lib else LIB
    out_dir = lib_dir / f"{ss._slug(title)}_{time.strftime('%Y%m%d_%H%M%S')}"
    out_dir.mkdir(parents=True, exist_ok=True)

    _say(progress, 4, "📂 ਆਡੀਓ ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ…")
    orig_copy = out_dir / ("original" + (src_path.suffix.lower() or ".wav"))
    try:
        shutil.copy2(str(src_path), str(orig_copy))
    except Exception:
        orig_copy = src_path

    y = vr.load(str(src_path), sr=SR)
    n_samples = len(y)
    duration_s = round(n_samples / float(SR), 2)

    saved_layers: dict[str, str] = {}
    stage_log: list[str] = []
    bleed_scores: dict[str, dict] = {}

    with tempfile.TemporaryDirectory(dir=str(out_dir)) as td:
        td_path = Path(td)
        in_wav = td_path / "mix_input.wav"
        _save_wav(in_wav, y, SR)

        # ── STAGE 1: Voice vs Instrumental (#1 BS-RoFormer-Viperx-1297) ──
        _say(progress, 10, "🎤 Stage 1/5: BS-RoFormer (Voice vs Music)…")
        st1 = vr.ai_run(str(in_wav), LAYER_MODELS["vocals"], str(td_path / "s1"),
                        progress, (10, 32), "🎤 Stage 1: BS-RoFormer Voice")
        v_file = _find_stem(st1, "vocals", avoid=("no_vocals", "instrumental")) or next(iter(st1.values()))
        vocals = _match_len(_load_wav_2d(v_file, SR), n_samples)
        instrumental = (y - vocals).astype(np.float32)

        saved_layers["vocals"] = _save_wav(out_dir / "vocals.wav", vocals, SR)
        saved_layers["instrumental"] = _save_wav(out_dir / "instrumental.wav", instrumental, SR)
        bleed_scores["vocals_vs_instrumental"] = qg.score_stem_bleed(vocals, instrumental, SR)
        stage_log.append(f"Stage 1: BS-RoFormer ({LAYER_MODELS['vocals']})")

        # ── STAGE 2 (Optional): Lead Voice vs Backing / Sangat Chorus ──
        lead_v = vocals
        if do_lead:
            _say(progress, 34, "🎙 Stage 2: Karaoke MelBand Roformer (Lead vs Backing/Sangat)…")
            v_in = td_path / "vocals_in.wav"
            _save_wav(v_in, vocals, SR)
            st2 = vr.ai_run(str(v_in), LAYER_MODELS["karaoke"], str(td_path / "s2"),
                            progress, (34, 48), "🎙 Stage 2: Lead vs Backing")
            lead_f = _find_stem(st2, "vocals", avoid=("instrumental", "no_vocals")) or next(iter(st2.values()))
            lead_v = _match_len(_load_wav_2d(lead_f, SR), n_samples)
            backing_v = (vocals - lead_v).astype(np.float32)
            saved_layers["lead_vocals"] = _save_wav(out_dir / "lead_vocals.wav", lead_v, SR)
            saved_layers["backing_vocals"] = _save_wav(out_dir / "backing_vocals.wav", backing_v, SR)
            bleed_scores["lead_vs_backing"] = qg.score_stem_bleed(lead_v, backing_v, SR)
            stage_log.append(f"Stage 2: Karaoke MelBand Roformer ({LAYER_MODELS['karaoke']})")

        # ── STAGE 3: Beats / Tabla + Bass + Melodic (SCNet-XL on CLEAN Instrumental!) ──
        _say(progress, 50, "🥁 Stage 3: SCNet-XL on Instrumental (Beats/Tabla · Bass · Melody)…")
        inst_in = td_path / "instrumental_in.wav"
        _save_wav(inst_in, instrumental, SR)
        st3 = vr.ai_run(str(inst_in), LAYER_MODELS["scnet_xl"], str(td_path / "s3"),
                        progress, (50, 72), "🥁 Stage 3: SCNet-XL Beats/Bass/Melody")

        drums_f = _find_stem(st3, "drums")
        bass_f = _find_stem(st3, "bass")
        other_f = _find_stem(st3, "other")

        drums = _match_len(_load_wav_2d(drums_f, SR), n_samples) if drums_f else np.zeros_like(y)
        bass = _match_len(_load_wav_2d(bass_f, SR), n_samples) if bass_f else np.zeros_like(y)
        # Preserve exact residual energy in `other` if model split slightly differently
        other = _match_len(_load_wav_2d(other_f, SR), n_samples) if other_f else (instrumental - drums - bass).astype(np.float32)

        saved_layers["drums"] = _save_wav(out_dir / "drums.wav", drums, SR)
        saved_layers["bass"] = _save_wav(out_dir / "bass.wav", bass, SR)
        saved_layers["other"] = _save_wav(out_dir / "other.wav", other, SR)
        bleed_scores["drums_vs_melody"] = qg.score_stem_bleed(drums, other, SR)
        stage_log.append(f"Stage 3: SCNet-XL on clean Instrumental ({LAYER_MODELS['scnet_xl']})")

        # ── STAGE 4 (Optional): Sub-Beats 6-Part Percussion (MDX23C DrumSep 6-stem) ──
        if do_sub_beats and float(np.max(np.abs(drums))) > 1e-4:
            _say(progress, 74, "🥁 Stage 4: DrumSep 6-Stem (Bayan/Kick · Dayan/Snare · Toms · Chhene)…")
            dr_in = td_path / "drums_in.wav"
            _save_wav(dr_in, drums, SR)
            st4 = vr.ai_run(str(dr_in), LAYER_MODELS["drumsep6"], str(td_path / "s4"),
                            progress, (74, 84), "🥁 Stage 4: DrumSep 6-Stem")
            for sub_key, kw in [
                ("beat_kick", "kick"), ("beat_snare", "snare"), ("beat_toms", "toms"),
                ("beat_hh", "hh"), ("beat_crash", "crash"), ("beat_ride", "ride"),
            ]:
                sf_p = _find_stem(st4, kw)
                if sf_p:
                    sub_arr = _match_len(_load_wav_2d(sf_p, SR), n_samples)
                    saved_layers[sub_key] = _save_wav(out_dir / f"{sub_key}.wav", sub_arr, SR)
            stage_log.append(f"Stage 4: MDX23C DrumSep 6-stem ({LAYER_MODELS['drumsep6']})")

        # ── STAGE 5 (Optional): 6-Stem Melodic Split (HTDemucs 6s on Instrumental) ──
        if do_6s:
            _say(progress, 85, "🎸 Stage 5: HTDemucs 6s (Guitar/Plucked · Piano/Keys · Strings)…")
            st5 = vr.ai_run(str(inst_in), LAYER_MODELS["htdemucs_6s"], str(td_path / "s5"),
                            progress, (85, 93), "🎸 Stage 5: HTDemucs 6-Stem")
            for m_key in ("guitar", "piano"):
                mf_p = _find_stem(st5, m_key)
                if mf_p:
                    m_arr = _match_len(_load_wav_2d(mf_p, SR), n_samples)
                    saved_layers[m_key] = _save_wav(out_dir / f"{m_key}.wav", m_arr, SR)
            stage_log.append("Stage 5: HTDemucs 6s (Guitar / Piano-Keys)")

        # ── STAGE 5B (Pro Kirtan): Gurmat 4-Layer Acoustic Split (Tanpura · Harmonium · Bayan · Dayan) ──
        if profile == "pro_kirtan":
            _say(progress, 92, "🪕 Stage 5B: Kirtan 4-Layer Split (Tanpura · Harmonium · Tabla Bayan/Dayan)…")
            import indian_instrument_isolator as iii
            k_layers = iii.split_kirtan_acoustics(instrumental, sr=SR)
            for k_name, k_arr in k_layers.items():
                saved_layers[k_name] = _save_wav(out_dir / f"{k_name}.wav", k_arr, SR)
            stage_log.append("Stage 5B: Gurmat Kirtan Acoustic Split (Tanpura / Harmonium / Bayan / Dayan)")

        # ── STAGE 6 (Optional): Per-Layer Specialist Restoration ──
        restore_log: dict[str, list[str]] = {}
        if restore_layers:
            _say(progress, 94, "✨ Stage 6: Per-Layer Specialist Restoration (Voice · Beats · Melody)…")
            vc_clean, v_st = restore_layer_voice(lead_v, SR)
            saved_layers["vocals_restored"] = _save_wav(out_dir / "vocals_restored.wav", vc_clean, SR)
            restore_log["voice"] = v_st

            dr_clean, d_st = restore_layer_beats(drums, SR)
            saved_layers["drums_restored"] = _save_wav(out_dir / "drums_restored.wav", dr_clean, SR)
            restore_log["beats"] = d_st

            ot_clean, o_st = restore_layer_melody(other, SR)
            saved_layers["other_restored"] = _save_wav(out_dir / "other_restored.wav", ot_clean, SR)
            restore_log["melody"] = o_st
            stage_log.append("Stage 6: Independent Per-Layer Specialists (Voice + Beats + Tonal Melody)")

    # Build standard Virasat stems_library info.json + layers_manifest.json
    parts_list = []
    for k, path_str in saved_layers.items():
        lbl, _, what = LAYER_META.get(k, (k, os.path.basename(path_str), "Separated layer"))
        parts_list.append({"key": k, "label": lbl, "what": what, "path": path_str})
    parts_list.append({
        "key": "original",
        "label": "ਅਸਲ ਗੀਤ",
        "what": "ਜੋ ਤੁਸੀਂ ਪਾਇਆ ਸੀ",
        "path": str(orig_copy),
    })

    files_map = {k: os.path.basename(v) for k, v in saved_layers.items()}
    files_map["original"] = os.path.basename(str(orig_copy))

    elapsed = round(time.time() - t0, 1)
    info = {
        "title": title,
        "source": str(src_path),
        "dir": str(out_dir),
        "added": time.strftime("%Y-%m-%d %H:%M"),
        "engine": f"layer_engine:{profile}",
        "duration_s": duration_s,
        "seconds": elapsed,
        "profile": profile,
        "stages": stage_log,
        "bleed_scores": bleed_scores,
        "restore_log": restore_log if restore_layers else {},
        "files": files_map,
        "parts": parts_list,
        "note": f"🧬 Cascaded Multi-Layer ({len(saved_layers)} layers · {elapsed}s): " + " → ".join(stage_log),
    }

    with open(out_dir / "info.json", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    with open(out_dir / "layers_manifest.json", "w", encoding="utf-8") as f:
        json.dump({
            "version": "1.0",
            "profile": profile,
            "layers": saved_layers,
            "stages": stage_log,
            "bleed_scores": bleed_scores,
        }, f, ensure_ascii=False, indent=2)

    _say(progress, 100, f"✅ {len(saved_layers)} layers ਤਿਆਰ ({elapsed}s)")
    return info


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="🧬 Amrit Virasat Cascaded Multi-Layer Separator")
    ap.add_argument("src", nargs="?")
    ap.add_argument("--title")
    ap.add_argument("--profile", default="pro_4layer", choices=list(PROFILES))
    ap.add_argument("--lead-split", action="store_true", default=None)
    ap.add_argument("--melodic-6s", action="store_true", default=None)
    ap.add_argument("--sub-beats", action="store_true", default=None)
    ap.add_argument("--restore-layers", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    if a.status or not a.src:
        ok, m = engine_status()
        print(("✅ " if ok else "⚠️ ") + m)
        sys.exit(0 if ok else 1)
    res = separate_layers(
        a.src, title=a.title, profile=a.profile,
        lead_split=a.lead_split, melodic_6s=a.melodic_6s, sub_beats=a.sub_beats,
        restore_layers=a.restore_layers,
        progress=lambda p, m: print(f"{p:3d}% {m}", flush=True),
    )
    print(res["note"])
    print("Saved in:", res["dir"])
