# -*- coding: utf-8 -*-
"""
test_stem_splitter.py — 'ਗੀਤ → ਹਿੱਸੇ' ਦਾ ਅਸਲ ਟੈਸਟ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਇੱਕ ਨਕਲੀ ਗੀਤ ਬਣਾਉਂਦਾ ਹੈ ਜਿਸ ਦੇ ਹਿੱਸੇ ਸਾਨੂੰ ਪਤਾ ਹਨ (ਤਾਨਪੁਰਾ + ਹਾਰਮੋਨੀਅਮ ਚੱਕਰ, ਢੋਲ/ਤਬਲਾ,
ਅਤੇ ਬਿਲਾਵਲ ਥਾਟ ਦੀ ਇੱਕ ਧੁਨ ਗਾਉਂਦੀ 'ਆਵਾਜ਼', Sa = 196 Hz). ਫਿਰ ਵੰਡ ਕੇ ਮਾਪਦਾ ਹੈ:
  • ਆਵਾਜ਼ ਵਾਲਾ ਹਿੱਸਾ ਸਭ ਤੋਂ ਵੱਧ ਅਸਲ ਆਵਾਜ਼ ਨਾਲ ਮਿਲੇ, ਬੀਟ ਵਾਲਾ ਢੋਲ ਨਾਲ
  • ਆਵਾਜ਼ + ਸੰਗੀਤ(ਬਿਨਾਂ ਆਵਾਜ਼) = ਅਸਲ ਗੀਤ
  • ਧੁਨ ਦੇ ਸੁਰ ਅਸਲ ਧੁਨ ਨਾਲ ਮਿਲਣ, Sa ਦਾ ਅੰਦਾਜ਼ਾ ਸਹੀ ਹੋਵੇ, MIDI ਅਤੇ ਸਰਗਮ ਬਣਨ
  • ਲਾਇਬ੍ਰੇਰੀ, WAV/MP3 ਡਾਊਨਲੋਡ ਅਤੇ zip ਚੱਲਣ

ਚਲਾਓ:  .venv/bin/python tools/test_stem_splitter.py      (ਲਗਭਗ 1 ਮਿੰਟ; ਕੁਝ ਵੀ ਤੁਹਾਡੀ ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਨਹੀਂ ਲਿਖਦਾ)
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
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np

import stem_splitter as ss

SR = 44100
SA = 196.0
BILAWAL = [0, 2, 4, 5, 7, 9, 11, 12]                 # S R G m P D N S'


def make_song(seconds=30, seed=3):
    rng = np.random.default_rng(seed)
    n = SR * seconds
    t = np.arange(n) / SR
    # ── ਤਾਨਪੁਰਾ (ਹਰ 2 s ਦੁਹਰਾਉਂਦਾ: .P S S .S) + ਹਾਰਮੋਨੀਅਮ ਚੱਕਰ (ਦੁਹਰਾਉਂਦਾ ਸੰਗੀਤ) ──
    bg = np.zeros(n)
    for k, st in enumerate([-5, 0, 0, -12] * (seconds // 2 + 1)):
        a = int(k * 0.5 * SR)
        if a >= n:
            break
        seg = np.arange(min(int(1.8 * SR), n - a)) / SR
        f = SA * 2 ** (st / 12)
        bg[a:a + len(seg)] += 0.05 * np.exp(-seg * 1.2) * sum(np.sin(2 * np.pi * f * h * seg) / h for h in range(1, 7))
    chord_cycle = [[0, 4, 7], [5, 9, 12], [7, 11, 14], [0, 4, 7]]
    for k in range(seconds):
        a = k * SR
        ch = chord_cycle[k % 4]
        seg = np.arange(SR) / SR
        env = np.minimum(1, seg * 20) * np.minimum(1, (1 - seg) * 10)
        for st in ch:
            f = SA * 2 ** (st / 12)
            bg[a:a + SR] += 0.025 * env * sum(np.sin(2 * np.pi * f * h * seg) / h ** 1.3 for h in range(1, 6))
    # ── ਢੋਲ/ਤਬਲਾ: 100 BPM ──
    drums = np.zeros(n)
    beat = 60 / 100
    for k in range(int(seconds / beat * 2)):
        a = int(k * beat / 2 * SR)
        if a >= n - SR // 4:
            break
        seg = np.arange(SR // 4) / SR
        if k % 2 == 0:                                 # ਧਮਾਕਾ (dha/kick)
            drums[a:a + len(seg)] += 0.5 * np.exp(-seg * 25) * np.sin(2 * np.pi * (55 + 60 * np.exp(-seg * 40)) * seg)
        else:                                          # ਤਬਲੇ ਦੀ 'ਨਾ'
            drums[a:a + len(seg)] += 0.18 * np.exp(-seg * 45) * (np.sin(2 * np.pi * 520 * seg) + 0.6 * rng.standard_normal(len(seg)))
    # ── 'ਆਵਾਜ਼': ਬਿਲਾਵਲ ਦੀ ਨਾ-ਦੁਹਰਾਉਂਦੀ ਧੁਨ, ਵਾਈਬ੍ਰੇਟੋ, ਵਿੱਚ ਵਿੱਚ ਸਾਹ ----
    voice = np.zeros(n)
    truth = []                                         # (start, dur, semitone ਤੋਂ Sa)
    pos, idx = 1.0, 3
    while pos < seconds - 1.5:
        dur = float(rng.choice([0.5, 0.75, 1.0]))
        idx = int(np.clip(idx + rng.choice([-2, -1, 1, 1, 2]), 0, len(BILAWAL) - 1))
        st = BILAWAL[idx]
        a, b = int(pos * SR), int((pos + dur) * SR)
        seg = np.arange(b - a) / SR
        f = SA * 2 ** (st / 12) * 2 ** (0.2 / 12 * np.sin(2 * np.pi * 5.5 * seg))
        ph = 2 * np.pi * np.cumsum(f) / SR
        env = np.minimum(1, seg * 25) * np.minimum(1, (dur - seg) * 25)
        # 'ਆ' ਵਰਗਾ ਰੰਗ: ਦੂਜਾ-ਤੀਜਾ harmonic ਉੱਚਾ
        amps = [1.0, 0.9, 0.7, 0.35, 0.25, 0.15, 0.1, 0.06]
        voice[a:b] += 0.12 * env * sum(am * np.sin((h + 1) * ph) for h, am in enumerate(amps))
        truth.append((pos, dur, st))
        pos += dur + (0.25 if rng.random() < 0.3 else 0.0)
    pan = lambda x, l, r: np.vstack([l * x, r * x])
    song = pan(bg, 1.0, 0.85) + pan(drums, 0.9, 1.0) + pan(voice, 1.0, 1.0)
    parts = {"voice": pan(voice, 1, 1), "drums": pan(drums, 0.9, 1.0), "music": pan(bg, 1.0, 0.85)}
    return song.astype(np.float32), parts, truth


def corr(a, b):
    a, b = a.mean(0), b.mean(0)
    m = min(len(a), len(b))
    a, b = a[:m], b[:m]
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def main():
    t0 = time.time()
    ok = fail = 0

    def check(cond, msg):
        nonlocal ok, fail
        print(("  ✅ " if cond else "  ❌ ") + msg)
        ok += bool(cond)
        fail += (not cond)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        song, parts, truth = make_song()
        src = tmp / "ਟੈਸਟ_ਗੀਤ.wav"
        ss.save_wav(src, song)
        lib = tmp / "lib"
        print("ਗੀਤ ਵੰਡ ਰਿਹਾ ਹਾਂ (AI ਤੋਂ ਬਿਨਾਂ ਰਾਹ — ਹਰ ਮਸ਼ੀਨ ਤੇ ਇੱਕੋ ਨਤੀਜਾ)…")
        info = ss.split(src, title="ਟੈਸਟ ਗੀਤ", engine="basic", lib=lib)
        d = Path(info["dir"])
        st = {k: ss.load_audio(d / f) for k, f in info["files"].items() if f.endswith(".wav") and k != "tune"}

        print("\n1. ਹਿੱਸੇ")
        for k in ("vocals", "drums", "bass", "other", "instrumental", "original"):
            check(k in info["files"] and (d / info["files"][k]).exists(), f"{info['files'].get(k, k)} ਬਣੀ")
        cv = {p: corr(st["vocals"], parts[p]) for p in parts}
        cd = {p: corr(st["drums"], parts[p]) for p in parts}
        check(max(cv, key=cv.get) == "voice", "ਆਵਾਜ਼ ਵਾਲਾ ਹਿੱਸਾ ਸਭ ਤੋਂ ਵੱਧ ਅਸਲ ਆਵਾਜ਼ ਨਾਲ ਮਿਲਦਾ: "
              + ", ".join(f"{p} {v:.2f}" for p, v in cv.items()))
        check(max(cd, key=cd.get) == "drums", "ਬੀਟ ਵਾਲਾ ਹਿੱਸਾ ਸਭ ਤੋਂ ਵੱਧ ਢੋਲ/ਤਬਲੇ ਨਾਲ ਮਿਲਦਾ: "
              + ", ".join(f"{p} {v:.2f}" for p, v in cd.items()))
        ci = corr(st["instrumental"], parts["music"] + parts["drums"])
        check(ci > corr(st["instrumental"], parts["voice"]), f"ਸੰਗੀਤ (ਬਿਨਾਂ ਆਵਾਜ਼) ਸੰਗੀਤ ਨਾਲ ਵੱਧ ਮਿਲਦਾ ({ci:.2f})")
        rec = st["vocals"] + st["instrumental"]
        err = float(np.max(np.abs(rec - st["original"][:, :rec.shape[1]])))
        check(err < 2e-3, f"ਆਵਾਜ਼ + ਸੰਗੀਤ = ਅਸਲ ਗੀਤ (ਵੱਧ ਤੋਂ ਵੱਧ ਫ਼ਰਕ {err:.4f}, 16-bit ਗੋਲਾਈ)")
        check(abs(info["bpm"] - 100) < 4 or abs(info["bpm"] - 200) < 8 or abs(info["bpm"] - 50) < 3,
              f"ਲੈਅ {info['bpm']} BPM (ਅਸਲ 100)")

        print("\n2. ਧੁਨ")
        check(info["files"].get("tune") == "tune.wav" and (d / "tune.wav").exists(), "tune.wav (ਹਾਰਮੋਨੀਅਮ ਧੁਨ) ਬਣੀ")
        f0, t, _ = ss.pitch_contour(st["vocals"].mean(0))
        frames_ok = frames = 0
        for s, du, stn in truth:
            sel = (t >= s + 0.08) & (t <= s + du - 0.08) & np.isfinite(f0)
            if sel.any():
                rel = 12 * np.log2(f0[sel] / SA)
                frames += sel.sum()
                frames_ok += int(np.sum(np.abs(rel - stn) < 0.5))
        acc = frames_ok / max(frames, 1)
        check(acc > 0.8, f"ਧੁਨ ਦੀ pitch ਅਸਲ ਸੁਰਾਂ ਨਾਲ ਮਿਲਦੀ: {100 * acc:.0f}% frames (ਅੱਧੇ ਸੁਰ ਦੇ ਅੰਦਰ)")
        sa = info["sa_hz"] or 0
        cents = (1200 * np.log2(sa / SA) + 600) % 1200 - 600 if sa else 999
        check(abs(cents) < 50, f"Sa ਦਾ ਅੰਦਾਜ਼ਾ {sa} Hz (ਅਸਲ {SA}, ਫ਼ਰਕ {cents:+.0f} cents)")
        txt = (d / "tune_sargam.txt").read_text(encoding="utf-8")
        toks = [x.strip(".'") for line in txt.splitlines() if line.startswith("[") for x in line.split()[1:]]
        bil = {"S", "R", "G", "m", "P", "D", "N"}
        share = sum(x in bil for x in toks) / max(len(toks), 1)
        check(share > 0.85, f"ਸਰਗਮ: {len(toks)} ਸੁਰ, {100 * share:.0f}% ਬਿਲਾਵਲ ਦੇ ਸੁਰ (ਅਸਲ ਧੁਨ ਬਿਲਾਵਲ ਵਿੱਚ ਹੈ)")
        mid = (d / "tune.mid").read_bytes()
        check(mid[:4] == b"MThd" and mid.count(b"\x90") >= len(truth) // 2,
              f"tune.mid ਠੀਕ MIDI ({info['tune_notes']} ਸੁਰ; ਅਸਲ ਧੁਨ ਵਿੱਚ {len(truth)})")
        try:
            import mido
            mf = mido.MidiFile(str(d / "tune.mid"))
            non = sum(1 for m in mf if m.type == "note_on" and m.velocity > 0)
            check(non == info["tune_notes"], f"mido ਨਾਲ ਖੁੱਲ੍ਹੀ: {non} note_on, ਲੰਬਾਈ {mf.length:.1f}s")
        except ImportError:
            print("  ⏭ mido ਨਹੀਂ (setup.sh ਲਾਉਂਦਾ ਹੈ) — MIDI ਦੀ ਦੂਜੀ ਜਾਂਚ ਛੱਡੀ")

        print("\n3. ਲਾਇਬ੍ਰੇਰੀ ਅਤੇ ਡਾਊਨਲੋਡ")
        items = ss.list_library(lib, include_layers=False)
        check(len(items) == 1 and items[0]["title"] == "ਟੈਸਟ ਗੀਤ" and len(items[0]["parts"]) >= 8,
              f"ਲਾਇਬ੍ਰੇਰੀ ਵਿੱਚ ਗੀਤ ਦਿਸਦਾ ({len(items[0]['parts']) if items else 0} ਹਿੱਸੇ)")
        it = items[0]
        voc = next(p for p in it["parts"] if p["key"] == "vocals")
        out_wav = ss.export(voc["path"], tmp / "dl" / "ਆਵਾਜ਼.wav")
        check(Path(out_wav).stat().st_size > 100_000, "WAV ਡਾਊਨਲੋਡ")
        if ss.FFMPEG:
            out_mp3 = ss.export(voc["path"], tmp / "dl" / "ਆਵਾਜ਼.mp3")
            check(Path(out_mp3).read_bytes()[:3] in (b"ID3", b"\xff\xfb", b"\xff\xf3") or
                  Path(out_mp3).stat().st_size > 50_000, "MP3 ਡਾਊਨਲੋਡ (ffmpeg)")
        z = ss.export_zip(it, tmp / "dl" / "ਸਾਰੇ.zip")
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
        check(len(names) >= 9 and any(n.endswith("tune.mid") for n in names), f"zip ਵਿੱਚ {len(names)} ਫਾਈਲਾਂ")
        meta = json.loads((d / "info.json").read_text(encoding="utf-8"))
        check(meta["engine"] == "basic" and "ਮੋਟਾ" in meta["note"], "info.json ਸਾਫ਼ ਦੱਸਦੀ ਹੈ ਕਿ ਕਿਹੜਾ ਰਾਹ ਵਰਤਿਆ")

    print(f"\n{ok}/{ok + fail} ਠੀਕ · {time.time() - t0:.0f}s · {ss.demucs_status()[1]}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
