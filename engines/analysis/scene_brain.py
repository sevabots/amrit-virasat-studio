# -*- coding: utf-8 -*-
"""
scene_brain.py — 🧠 System 1: Scene, Layer & 12-Point Studio Defect Brain
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Every recording is different (Solo Katha, Kirtan with Tabla/Harmonium/Tanpura,
Full Song/Band, Gurdwara Live Hall, or Archival Cassette/78rpm).
SceneBrain measures 12 independent physical criteria FIRST and outputs an honest,
editable Specialist Routing Recipe so no recording ever gets forced into one blind preset!

12 Independent Studio Meters:
  1. DC offset (ADC / cassette bias)
  2. Peak Clipping %
  3. Wow & Flutter speed-drift (cents)
  4. Clicks / Crackle transient rate
  5. Electrical Hum (50/60 Hz + harmonics dB)
  6. Broadband Noise Floor (dBFS)
  7. Background Voices / Kids / Crowd Activity score (non-stationary pause intrusion)
  8. Room / Hall Reverb Tail score
  9. Usable Audio Bandwidth cutoff (kHz)
 10. Stereo Width & Phase Correlation (-1..+1)
 11. Loudness & Dynamic Range (LUFS, True Peak, LRA)
 12. Acoustic Content Signature (Percussive Beats ratio · Tonal Drone ratio · Speech ratio)

CLI:
  python3 engines/analysis/scene_brain.py recording.mp3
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
from scipy.ndimage import median_filter
from scipy.signal import stft

SR = 44100

SCENES = {
    "solo_katha": ("🎙 Solo Katha / Discourse", "ਇਕੱਲੀ ਕਥਾ / ਭਾਸ਼ਣ — AirPods Voice Isolation + V5 Hybrid Master"),
    "kirtan_gurbani": ("🏛 Gurbani Kirtan (Voice + Tabla + Harmonium/Tanpura)", "ਕੀਰਤਨ — Cascaded Voice + Tabla + Tanpura/Harmonium Layer Split"),
    "gurdwara_hall": ("🕌 Live Gurdwara Hall (Echo + Sangat)", "ਗੁਰਦੁਆਰਾ ਹਾਲ — WPE De-Reverb + AirPods Crowd/Kids Isolation"),
    "archival_tape": ("📼 Archival Cassette / 78rpm Rescue", "ਪੁਰਾਣੀ ਕੈਸਟ/ਤਵਾ — Wow/Flutter + De-clip + De-click + V5 Master"),
    "full_song": ("🎼 Full Song / Multi-Instrument Band", "ਪੂਰਾ ਗੀਤ — Cascaded Pro 6-Stem (BS-RoFormer + SCNet-XL + HTDemucs 6s)"),
}


def _mono(y: np.ndarray) -> np.ndarray:
    a = np.asarray(y, dtype=np.float32)
    return a.mean(axis=1) if a.ndim > 1 else a


def _stereo_phase(y: np.ndarray) -> tuple[float, float]:
    """Return (phase_correlation [-1..1], stereo_width [0..1])."""
    a = np.asarray(y, dtype=np.float64)
    if a.ndim == 1 or a.shape[1] < 2:
        return 1.0, 0.0
    L, R = a[:, 0], a[:, 1]
    denom = float(np.linalg.norm(L) * np.linalg.norm(R))
    corr = float(np.dot(L, R) / denom) if denom > 1e-10 else 1.0
    mid = 0.5 * (L + R)
    side = 0.5 * (L - R)
    width = float(np.sqrt(np.mean(side ** 2)) / (np.sqrt(np.mean(mid ** 2)) + 1e-10))
    return round(float(np.clip(corr, -1.0, 1.0)), 3), round(float(np.clip(width, 0.0, 1.0)), 3)


def _acoustic_layers_probe(m: np.ndarray, sr: int) -> dict:
    """
    Fast STFT physics probe (no giant models needed) estimating:
      - percussive_ratio: vertical transient energy (Tabla / Dholki / Drums)
      - drone_ratio: long-persistence horizontal tonal lines (Tanpura / Harmonium sustain)
      - bandwidth_khz: frequency containing 98.5% of spectral energy
      - bg_intrusion_score: non-stationary high-frequency / speech-band bursts during pauses (kids/crowd!)
      - reverb_score: late energy tail ratio after sudden drops
    """
    probe = m[:min(len(m), sr * 45)]
    n_fft, hop = 2048, 512
    freqs, _, Z = stft(probe, fs=sr, nperseg=n_fft, noverlap=n_fft - hop, boundary="zeros")
    mag = np.abs(Z).astype(np.float32)
    P = mag ** 2

    # 1. Bandwidth cutoff (98.5% cumulative power)
    spec_mean = np.mean(P, axis=1)
    cum = np.cumsum(spec_mean)
    tot = float(cum[-1]) + 1e-12
    bw_idx = int(np.searchsorted(cum, 0.985 * tot))
    bw_khz = round(float(freqs[min(bw_idx, len(freqs) - 1)]) / 1000.0, 2)

    # 2. HPSS physics: Harmonic (horizontal median) vs Percussive (vertical median)
    H = median_filter(mag, size=(1, 17))
    V = median_filter(mag, size=(17, 1))
    e_h = float(np.sum(H ** 2))
    e_v = float(np.sum(V ** 2))
    perc_ratio = round(e_v / (e_h + e_v + 1e-12), 3)

    # 3. Long-persistence drone ratio (>2.5s steady tonal lines in 100-1500 Hz -> Tanpura / Harmonium!)
    drone_band = (freqs >= 100.0) & (freqs <= 1500.0)
    if mag.shape[1] > 120:
        D = median_filter(mag[drone_band, :], size=(1, 95))  # ~1.1s+ steady horizontal persistence
        drone_ratio = round(float(np.sum(D ** 2)) / (float(np.sum(P[drone_band, :])) + 1e-12), 3)
    else:
        drone_ratio = 0.0

    # 4. Pause background-voice / kids intrusion score
    # Look at quietest 30% frames (pauses) in 350–4000 Hz: steady hiss has flat frame-to-frame variance,
    # whereas background kids/crowd/coughs create spiky high variance during pauses!
    f_pow = np.mean(P, axis=0)
    f_db = 10.0 * np.log10(np.maximum(f_pow, 1e-12))
    valid = f_db > -82.0
    bg_intrusion = 0.0
    if np.sum(valid) > 40:
        q30 = np.percentile(f_db[valid], 30)
        p_idx = valid & (f_db <= q30)
        if np.sum(p_idx) > 15:
            hi_voice = (freqs >= 350.0) & (freqs <= 4000.0)
            p_band_db = 10.0 * np.log10(np.maximum(np.mean(P[hi_voice][:, p_idx], axis=0), 1e-12))
            # IQR + p90-p50 burstiness in pauses
            burst = float(np.percentile(p_band_db, 92) - np.percentile(p_band_db, 40))
            bg_intrusion = round(float(np.clip((burst - 4.0) / 14.0, 0.0, 1.0)), 3)

    # 5. Reverb tail score (100 ms decay rate on syllables; 8 hops ≈ 93 ms at 44.1 kHz)
    env_db = f_db[valid]
    if len(env_db) > 40:
        step = 8
        diffs = env_db[step:] - env_db[:-step]
        neg = diffs[diffs < -1.0]
        # Dry speech drops rapidly (-8 to -18 dB per 93 ms); echoey Gurdwara hall decays slowly (-2 to -5 dB)
        med_drop = abs(float(np.median(neg))) if len(neg) > 10 else 10.0
        reverb_score = round(float(np.clip((9.0 - med_drop) / 6.0, 0.0, 1.0)), 3)
    else:
        reverb_score = 0.0

    return {
        "bandwidth_khz": bw_khz,
        "percussive_ratio": perc_ratio,
        "drone_ratio": drone_ratio,
        "bg_intrusion_score": bg_intrusion,
        "reverb_score": reverb_score,
    }


def analyze_scene(src_or_audio, sr: int = SR, run_tagger: bool = False) -> dict:
    """
    Run all 12 independent Studio meters + Scene Classification + Specialist Routing Recipe.
    Accepts either a file path (str/Path) or a numpy audio array.
    """
    import voice_rescue as vr
    import wow_flutter as wf

    if isinstance(src_or_audio, (str, Path)):
        src_name = Path(src_or_audio).name
        y = vr.load(str(src_or_audio), sr=sr)
    else:
        src_name = "audio_buffer"
        y = np.asarray(src_or_audio, dtype=np.float32)
        if y.ndim == 1:
            y = np.stack([y, y], axis=1)

    # Cap analysis slice at first 90s for fast, low-RAM metering even on 1-hour tapes
    probe_y = y[:min(len(y), sr * 90)]
    m = _mono(probe_y)

    # Base Virasat physical meters (noise_floor, hum, lufs, true_peak, dnsmos)
    base_m = vr.measure(probe_y, sr=sr)
    dc_off = round(float(np.max(np.abs(np.mean(probe_y, axis=0)))), 5)
    clip_pct = round(float(np.mean(np.abs(probe_y) >= 0.985) * 100.0), 3)

    # Clicks estimate via high-frequency derivative spikes
    diff2 = np.abs(np.diff(m, n=2))
    thr = max(float(np.median(diff2) * 18.0), 0.08)
    clicks_est = int(np.sum(diff2 > thr) // 4)
    dur_min = max(len(m) / float(sr) / 60.0, 0.05)
    clicks_per_min = round(clicks_est / dur_min, 1)

    phase_corr, stereo_width = _stereo_phase(probe_y)
    wf_res = wf.measure_wow_flutter(probe_y, sr=sr)
    ac = _acoustic_layers_probe(m, sr)

    # Dynamic range (p95 - p20 of active frames)
    blk = max(1, int(sr * 0.1))
    nb = len(m) // blk
    lra_db = 0.0
    if nb >= 10:
        fdb = 10.0 * np.log10(np.maximum(np.mean(m[:nb * blk].reshape(nb, blk) ** 2, axis=1), 1e-12))
        act = fdb[fdb > -65.0]
        if len(act) >= 8:
            lra_db = round(float(np.percentile(act, 95) - np.percentile(act, 20)), 1)

    meters = {
        "1_dc_offset": dc_off,
        "2_clip_pct": clip_pct,
        "3_wow_flutter_cents": wf_res["drift_cents_p95"],
        "4_clicks_per_min": clicks_per_min,
        "5_hum_db": base_m.get("hum_db", 0.0),
        "6_noise_floor_db": base_m.get("noise_floor_db", -90.0),
        "7_bg_crowd_score": ac["bg_intrusion_score"],
        "8_reverb_score": ac["reverb_score"],
        "9_bandwidth_khz": ac["bandwidth_khz"],
        "10_phase_corr": phase_corr,
        "10_stereo_width": stereo_width,
        "11_lufs": base_m.get("lufs", -24.0),
        "11_true_peak": base_m.get("true_peak", -1.0),
        "11_lra_db": lra_db,
        "12_percussive_ratio": ac["percussive_ratio"],
        "12_drone_ratio": ac["drone_ratio"],
        "dnsmos": base_m.get("dnsmos"),
    }

    # Optional honest instrument tagging (only if requested)
    instruments = None
    if run_tagger and isinstance(src_or_audio, (str, Path)):
        try:
            import instrument_tagger as itag
            instruments = itag.tag_file(str(src_or_audio))
        except Exception:
            instruments = None

    # ── Scene Classification Logic (Physics-grounded) ──
    is_archival = (
        ac["bandwidth_khz"] <= 9.5
        or clip_pct >= 0.08
        or wf_res["detected"]
        or (base_m.get("noise_floor_db", -90.0) > -46.0 and clicks_per_min > 40)
    )
    has_music_beats = ac["percussive_ratio"] >= 0.22
    has_drone = ac["drone_ratio"] >= 0.24
    is_wide_stereo = stereo_width >= 0.25

    if has_drone and (has_music_beats or ac["percussive_ratio"] >= 0.14):
        scene = "kirtan_gurbani"
    elif has_music_beats and is_wide_stereo:
        scene = "full_song"
    elif ac["reverb_score"] >= 0.55 and not has_music_beats:
        scene = "gurdwara_hall"
    elif is_archival and not has_music_beats:
        scene = "archival_tape"
    else:
        scene = "solo_katha"

    recipe = recommend_recipe(scene, meters, wf_res)
    scene_label, scene_desc = SCENES[scene]

    return {
        "source": src_name,
        "duration_s": round(len(y) / float(sr), 1),
        "scene": scene,
        "scene_label": scene_label,
        "scene_desc": scene_desc,
        "meters": meters,
        "wow_flutter": wf_res,
        "instruments": instruments,
        "recipe": recipe,
    }


def recommend_recipe(scene: str, m: dict, wf_res: dict) -> dict:
    """Build exact independent specialist routing plan from the 12 meters."""
    need_wf = bool(wf_res.get("detected", False))
    need_declip = m["2_clip_pct"] >= 0.05
    need_clicks = m["4_clicks_per_min"] >= 25.0 or scene == "archival_tape"
    need_hum = m["5_hum_db"] >= 6.0
    need_hybrid = m["6_noise_floor_db"] > -58.0
    need_subfloor = m["6_noise_floor_db"] > -64.0
    need_airpods = (scene in ("solo_katha", "gurdwara_hall", "archival_tape")) and (
        m["7_bg_crowd_score"] >= 0.18 or m["6_noise_floor_db"] > -52.0
    )
    need_wpe = m["8_reverb_score"] >= 0.45

    if scene in ("kirtan_gurbani", "full_song"):
        pipeline = "layer_engine"
        layer_profile = "pro_kirtan" if scene == "kirtan_gurbani" else "pro_6stem"
        voice_opts = {
            "declip": need_declip,
            "clicks": False,  # Never run de-click on drums/Tabla!
            "hum": need_hum,
            "restore_layers": True,
        }
        summary = (
            f"🧬 Route → LayerEngine ({layer_profile}) + "
            + ("Kirtan 3-Layer Split (Tanpura/Tabla/Harmonium) + " if scene == "kirtan_gurbani" else "")
            + "Per-Layer Independent Specialists (Voice / Beats / Tonal Melody)"
        )
    else:
        pipeline = "voice_rescue"
        layer_profile = None
        voice_opts = {
            "wow_flutter": need_wf,
            "declip": need_declip,
            "clicks": need_clicks,
            "hum": need_hum,
            "smart_noise": not need_hybrid,
            "hybrid_denoise": need_hybrid,
            "subfloor_polish": need_subfloor,
            "subfloor_db": 7.5,
            "lead_isolation": need_airpods,
            "isolation_mode": "lead",
            "wpe_dereverb": need_wpe,
            "voice_eq": True,
            "warmth_db": 0.4,
            "presence_db": 1.2,
            "leveler": True,
            "gate": False,
            "reverb": 0.17 if not need_wpe else 0.0,
            "reverb_rt60": 1.15,
            "target": "youtube",
            "archival_wav": True,
        }
        active = [k for k in ("wow_flutter", "declip", "clicks", "hum", "hybrid_denoise",
                              "subfloor_polish", "lead_isolation", "wpe_dereverb") if voice_opts.get(k)]
        summary = "🎙 Route → VoiceRescue V5 Specialists: " + (" → ".join(active) or "gentle preserve")

    return {
        "pipeline": pipeline,
        "layer_profile": layer_profile,
        "voice_opts": voice_opts,
        "summary": summary,
    }


def format_report(res: dict) -> str:
    m = res["meters"]
    lines = [
        f"🧠 SceneBrain: {res['scene_label']} ({res['duration_s']}s)",
        f"   {res['scene_desc']}",
        f"📏 12 Meters:",
        f"   DC={m['1_dc_offset']} | Clip={m['2_clip_pct']}% | Wow/Flutter=±{m['3_wow_flutter_cents']}c | Clicks={m['4_clicks_per_min']}/m",
        f"   Hum={m['5_hum_db']} dB | NoiseFloor={m['6_noise_floor_db']} dB | BgCrowd={m['7_bg_crowd_score']} | Reverb={m['8_reverb_score']}",
        f"   BW={m['9_bandwidth_khz']} kHz | Phase={m['10_phase_corr']} (Width {m['10_stereo_width']}) | LUFS={m['11_lufs']} (LRA {m['11_lra_db']} dB)",
        f"   Layers: Percussive={m['12_percussive_ratio']} | Drone/Sustain={m['12_drone_ratio']}",
        f"🎯 Auto-Route: {res['recipe']['summary']}",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 engines/analysis/scene_brain.py <audio_file> [--json]")
        sys.exit(0)
    res = analyze_scene(sys.argv[1])
    if "--json" in sys.argv:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(format_report(res))
