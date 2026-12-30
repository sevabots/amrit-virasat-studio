#!/usr/bin/env python3
"""Mix clarity: render what the Riyaz mixer actually plays, offline, and measure how clearly each instrument is heard.

Owner 2026-12-04: "saaj te sur da ik ik hissa clear sunna chahida hai ... pehlan ik miyaar rakhna chahida hai fer oas
naal sabh kujh maapna". tools/miyaar_gate.py measures each instrument alone at Sa C#3; the owner plays at the Sa saved
in ~/.amrit_virasat/riyaz_state.json (C#4 on 2026-12-04) with all channels together, through _MultiTrackMixer. This tool
renders exactly that path (same buffers, gains, master staging and soft clip, by calling the mixer's own callback) and
reports, per instrument:

  audible   share of the instrument's own energy that lies in time-frequency cells where it is louder than all the
            others together (ideal-binary-mask retained energy). 1.0 = never covered, 0.0 = completely buried.
  bol_sir   (tabla) at each stroke, the stroke's 1.5-8 kHz energy over the other instruments' energy in the same band
            and frames, median in dB: does each bol cut through.

usage: tools/mix_clarity.py [--sa C#4] [--channels tanpura,tabla,lehra,swar_mandal] [--seconds 14] [--wav out.wav]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for sub in ("engines/music", "engines/analysis", "engines/media"):
    sys.path.insert(0, str(ROOT / sub))

import riyaz_conductor as rc  # noqa: E402
import sur  # noqa: E402

SR = rc.SR
ALL = ("tanpura", "tabla", "lehra", "swar_mandal")


def conductor_for(sa_note: str | None, octave: int | None) -> rc.RiyazConductor:
    cond = rc.RiyazConductor(audio_out=False)
    if sa_note:
        cond.state.update({"note": sa_note, "octave": octave, "cents": 0.0, "sa_hz": sur.from_note(sa_note, octave)})
    return cond


def stems(cond: rc.RiyazConductor, channels: tuple[str, ...]) -> dict[str, tuple[np.ndarray, float, float | None]]:
    """name -> (buffer, gain, period_s) exactly as _sync_channels hands them to the mixer."""
    st = cond.state
    out = {}
    if "lehra" in channels:
        out["lehra"] = (cond._render_lehra(), float(st.get("lehra_vol", 0.62)), None)
    if "tanpura" in channels:
        tp = cond._render_tanpura()
        if hasattr(cond, "_tanpura_for_mix"):  # what _sync_channels hands the mixer
            tp = cond._tanpura_for_mix(tp)
        out["tanpura"] = (tp, float(st.get("tanpura_vol", 0.78)), None)
    if "tabla" in channels:
        out["tabla"] = (cond._render_tabla(), float(st.get("tabla_vol", 0.82)), None)
    if "swar_mandal" in channels:
        buf, period = cond._render_swarmandal()
        out["swar_mandal"] = (buf, float(st.get("swar_mandal_vol", 0.45)), period)
    return out


def play_offline(parts: dict, seconds: float, solo: str | None = None) -> np.ndarray:
    """Run _MultiTrackMixer's real callback block by block. solo=name keeps the master staging of the full mix
    (so a solo stem is exactly that instrument's contribution to the mix) but zeroes the other channels' audio."""
    mx = rc._MultiTrackMixer(SR)
    mx.running = True  # never open a sound device
    for name, (buf, gain, period) in parts.items():
        audio = buf if (solo is None or name == solo) else np.zeros_like(buf)
        mx.set_channel(name, audio, enabled=True, gain=gain, period_s=period,
                       sync_to="tabla" if name == "lehra" else None)
        mx.channels[name].cur_gain = gain  # already playing: no fade-in ramp
    frames = int(seconds * SR)
    out = np.zeros((frames, 2), dtype=np.float32)
    w = 0
    while w < frames:
        n = min(1024, frames - w)
        block = np.zeros((n, 2), dtype=np.float32)
        mx._callback(block, n, None, None)
        out[w:w + n] = block
        w += n
    return out


def stft_mag2(x: np.ndarray, n: int = 2048, hop: int = 512) -> np.ndarray:
    m = x.mean(axis=1) if x.ndim > 1 else x
    win = np.hanning(n).astype(np.float32)
    frames = 1 + max(0, (len(m) - n) // hop)
    idx = np.arange(n)[None, :] + hop * np.arange(frames)[:, None]
    return np.abs(np.fft.rfft(m[idx] * win, axis=1)) ** 2


def audible_share(solo_specs: dict[str, np.ndarray]) -> dict[str, float]:
    total = sum(solo_specs.values())
    res = {}
    for name, s in solo_specs.items():
        others = total - s
        own = float(s.sum()) + 1e-20
        res[name] = round(float(s[s > others].sum()) / own, 3)
    return res


def bol_sir_db(tabla_solo: np.ndarray, others: np.ndarray, hop: int = 512) -> float:
    """At each tabla stroke (peaks of the tabla's own 1.5-8 kHz flux), the stroke's high-band energy over what the
    other instruments put in the same band and frames, median over strokes, in dB. Above ~+6 dB a bol cuts through."""
    f = np.fft.rfftfreq(2048, 1.0 / SR)
    band = (f >= 1500) & (f < 8000)
    st = stft_mag2(tabla_solo, hop=hop)[:, band]
    so = stft_mag2(others, hop=hop)[:, band]
    flux = np.maximum(0.0, np.diff(np.sqrt(st), axis=0)).sum(axis=1)
    thr = np.percentile(flux, 90)
    peaks = [i + 1 for i in range(1, len(flux) - 1) if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]]
    if not peaks:
        return float("nan")
    ratios = [10 * math.log10((st[p:p + 3].sum() + 1e-20) / (so[p:p + 3].sum() + 1e-20)) for p in peaks]
    return round(float(np.median(ratios)), 1)


def measure(cond: rc.RiyazConductor, channels: tuple[str, ...], seconds: float, wav: str | None = None) -> dict:
    parts = stems(cond, channels)
    mix = play_offline(parts, seconds)
    solos = {n: play_offline(parts, seconds, solo=n) for n in parts}
    specs = {n: stft_mag2(a) for n, a in solos.items()}
    res = {
        "sa": f"{cond.state['note']}{cond.state['octave']} ({cond.state['sa_hz']:.1f} Hz)",
        "channels": list(parts),
        "gains": {n: parts[n][1] for n in parts},
        "audible": audible_share(specs),
        "peak": round(float(np.abs(mix).max()), 3),
    }
    if "tabla" in solos:
        others = sum(a for n, a in solos.items() if n != "tabla")
        res["bol_sir_db"] = bol_sir_db(solos["tabla"], others) if len(solos) > 1 else None
    if wav:
        import soundfile as sf
        sf.write(wav, mix, SR, subtype="PCM_16")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sa", default=None, help="e.g. C#4; default = the owner's saved Sa")
    ap.add_argument("--channels", default=",".join(ALL))
    ap.add_argument("--seconds", type=float, default=14.0)
    ap.add_argument("--wav", default=None)
    a = ap.parse_args()
    note = octave = None
    if a.sa:
        note, octave = a.sa[:-1], int(a.sa[-1])
    cond = conductor_for(note, octave)
    print(json.dumps(measure(cond, tuple(a.channels.split(",")), a.seconds, a.wav), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
