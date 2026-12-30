# -*- coding: utf-8 -*-
"""
raag_engine.py — ਰਾਗ ਪਛਾਣ v3 (ਚਲਣ ਅਧਾਰਿਤ)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਪਹਿਲਾਂ (v2): ਸਿਰਫ਼ "ਕਿਹੜੇ ਸਵਰ ਹਨ" ਦਾ Jaccard ਮਿਲਾਨ. ਇੱਕੋ ਸਵਰਾਂ ਵਾਲੇ ਰਾਗ
            (Asavari/Darbari, Kafi ਵਰਗੇ) ਵਿੱਚ ਫ਼ਰਕ ਨਹੀਂ ਸੀ ਕਰ ਸਕਦਾ.

ਹੁਣ (v3) — ਚਾਰ ਗਵਾਹੀਆਂ ਜੋੜ ਕੇ:
  1. ਸਵਰ-ਭਾਰ (pitch-class distribution): ਰਾਗ ਤੋਂ ਬਾਹਰਲੇ ਸਵਰਾਂ ਤੇ ਕਿੰਨਾ ਸਮਾਂ
  2. ਵਾਦੀ-ਸੰਵਾਦੀ: ਸਭ ਤੋਂ ਵੱਧ ਠਹਿਰਾਅ ਵਾਲੇ ਸਵਰ ਰਾਗ ਦੇ ਵਾਦੀ/ਸੰਵਾਦੀ ਨਾਲ ਮਿਲਦੇ?
  3. ਆਰੋਹ-ਅਵਰੋਹ ਦੀ ਦਿਸ਼ਾ: ਚੜ੍ਹਦਿਆਂ ਸਿਰਫ਼ ਆਰੋਹ ਵਾਲੇ ਸਵਰ, ਉਤਰਦਿਆਂ ਅਵਰੋਹ ਵਾਲੇ?
     (ਮਿਸਾਲ: Des ਵਿੱਚ ਚੜ੍ਹਦਿਆਂ Ga ਅਤੇ Dha ਵਰਜਿਤ; Asavari ਵਿੱਚ Ga, Ni)
  4. ਪਕੜ: ਰਾਗ ਦੇ ਪਛਾਣੂ phrases ਕਿੰਨੀ ਵਾਰ ਆਏ
  + ਮੰਦਰ ਸਪਤਕ ਦਾ ਜ਼ੋਰ (Darbari ਦੀ ਨਿਸ਼ਾਨੀ)

ਇਮਾਨਦਾਰ ਨੋਟ:
  • ਰਾਗਾਂ ਦੇ ਆਰੋਹ/ਅਵਰੋਹ/ਵਾਦੀ/ਪਕੜ ਆਮ ਛਪੀਆਂ ਹਿੰਦੁਸਤਾਨੀ ਪਾਠ-ਪੁਸਤਕਾਂ ਵਾਲੇ ਹਨ;
    ਘਰਾਣਿਆਂ ਵਿੱਚ ਫ਼ਰਕ ਹੁੰਦਾ ਹੈ. ਗੁਰਮਤਿ ਸੰਗੀਤ ਦੇ ਰਾਗਾਂ ਦੀ ਚਲਣ ਵੱਖਰੀ ਹੋ
    ਸਕਦੀ ਹੈ — ਉਹ ਕਿਸੇ ਉਸਤਾਦ ਨਾਲ ਬੈਠ ਕੇ ਜੋੜਨੀ ਚਾਹੀਦੀ ਹੈ.
  • ਅਸਲ recordings ਤੇ ਸ਼ੁੱਧਤਾ ਅਜੇ ਮਾਪੀ ਨਹੀਂ ਗਈ. evaluate_folder() ਨਾਲ ਆਪਣੀਆਂ
    ਨਾਮ ਵਾਲੀਆਂ recordings (ਮਿਸਾਲ: yaman_01.wav) ਤੇ ਅਸਲ % ਕੱਢੋ.
  • ਪੂਰੇ ਗੀਤ (ਸਾਜ਼ਾਂ ਸਮੇਤ) ਤੇ pitch ਗੜਬੜ ਹੁੰਦੀ ਹੈ — vocals stem ਜਾਂ ਇਕੱਲੇ
    ਸਾਜ਼ ਤੇ ਚਲਾਓ.
"""
import os
import numpy as np

try:
    import librosa
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

# ਸਵਰ → semitone (Sa ਤੋਂ). ਵੱਡਾ = ਸ਼ੁੱਧ, ਛੋਟਾ = ਕੋਮਲ, M# = ਤੀਵਰ ਮਾ
S, r, R, g, G, M, Mt, P, d, D, n, N = range(12)
SWAR_SHORT = ["Sa", "re", "Re", "ga", "Ga", "Ma", "Ma#", "Pa", "dha", "Dha", "ni", "Ni"]

# ─────────────────────────────────────────────────────────────────────────
#  ਰਾਗ ਮਾਡਲ — ਆਰੋਹ/ਅਵਰੋਹ ਦੇ ਸਵਰ, ਵਾਦੀ, ਸੰਵਾਦੀ, ਪਕੜ (pitch-class ਕ੍ਰਮ)
#  alpa = ਕਮਜ਼ੋਰ ਸਵਰ (ਘੱਟ ਵਰਤਿਆ, ਪਰ ਗ਼ਲਤ ਨਹੀਂ)
# ─────────────────────────────────────────────────────────────────────────
RAAG_MODELS = {
    "Yaman":    dict(aroh=[N, R, G, Mt, D, N, S], avroh=[S, N, D, P, Mt, G, R, S],
                     vadi=G, samvadi=N, alpa=[],
                     pakad=[[N, R, G, R, S], [P, Mt, G, R, S], [G, Mt, D, N]],
                     time="ਰਾਤ ਦਾ ਪਹਿਲਾ ਪਹਿਰ", mood="ਸ਼ਾਂਤ/ਮਧੁਰ"),
    "Kalyan":   dict(aroh=[S, R, G, Mt, P, D, N, S], avroh=[S, N, D, P, Mt, G, M, G, R, S],
                     vadi=G, samvadi=N, alpa=[M],       # Yaman-Kalyan: ਸ਼ੁੱਧ Ma ਅਵਰੋਹ ਵਿੱਚ
                     pakad=[[G, M, G, R, S], [P, Mt, G, M, G, R]],
                     time="ਰਾਤ", mood="ਭਗਤੀ"),
    "Bilawal":  dict(aroh=[S, R, G, M, P, D, N, S], avroh=[S, N, D, P, M, G, R, S],
                     vadi=D, samvadi=G, alpa=[],
                     pakad=[[G, R, G, P], [D, N, S], [G, M, R, S]],
                     time="ਸਵੇਰ", mood="ਖੁਸ਼ੀ"),
    "Bhairavi": dict(aroh=[S, r, g, M, P, d, n, S], avroh=[S, n, d, P, M, g, r, S],
                     vadi=M, samvadi=S, alpa=[],
                     pakad=[[M, g, r, S], [g, M, P, d, P], [d, n, S]],
                     time="ਸਵੇਰ", mood="ਕਰੁਣਾ/ਭਗਤੀ"),
    "Bhairav":  dict(aroh=[S, r, G, M, P, d, N, S], avroh=[S, N, d, P, M, G, r, S],
                     vadi=d, samvadi=r, alpa=[],
                     pakad=[[G, M, d, P], [G, M, r, S], [d, P, M, G]],
                     time="ਸਵੇਰ", mood="ਗੰਭੀਰ/ਸ਼ਾਂਤ"),
    "Kafi":     dict(aroh=[S, R, g, M, P, D, n, S], avroh=[S, n, D, P, M, g, R, S],
                     vadi=P, samvadi=S, alpa=[],
                     pakad=[[R, g, M, P], [M, g, R, S], [n, D, P]],
                     time="ਰਾਤ", mood="ਰੋਮਾਂਟਿਕ/ਫੱਕਰੀ"),
    "Khamaj":   dict(aroh=[S, G, M, P, D, N, S], avroh=[S, n, D, P, M, G, R, S],
                     vadi=G, samvadi=N, alpa=[R],
                     pakad=[[n, D, M, P, D], [M, G], [G, M, P, D, N, S]],
                     time="ਰਾਤ", mood="ਸ਼ਿੰਗਾਰ"),
    "Asavari":  dict(aroh=[S, R, M, P, d, S], avroh=[S, n, d, P, M, g, R, S],
                     vadi=d, samvadi=g, alpa=[],
                     pakad=[[R, M, P], [n, d, P], [M, P, d, M, P, g, R, S]],
                     time="ਸਵੇਰ", mood="ਵਿਰਾਗ"),
    "Darbari":  dict(aroh=[n, S, R, g, R, S, M, P, d, n, S],   # ਵਕ੍ਰ ਚਲਣ
                     avroh=[S, d, n, P, M, P, g, M, R, S],
                     vadi=R, samvadi=P, alpa=[], mandra=True,
                     pakad=[[g, M, R, S], [d, n, P], [M, P, g, M, R, S]],
                     time="ਅੱਧੀ ਰਾਤ", mood="ਗੰਭੀਰ/ਸ਼ਾਂਤ"),
    "Marwa":    dict(aroh=[N, r, G, Mt, D, N, r, S], avroh=[S, N, D, Mt, G, r, S],
                     vadi=r, samvadi=D, alpa=[],          # Pa ਵਰਜਿਤ
                     pakad=[[D, Mt, G, r], [G, Mt, D], [Mt, G, r, S]],
                     time="ਸ਼ਾਮ (ਸੰਧਿਆ)", mood="ਗੰਭੀਰ/ਬੇਚੈਨੀ"),
    "Purvi":    dict(aroh=[N, r, G, Mt, P, d, N, S], avroh=[S, N, d, P, Mt, G, M, G, r, S],
                     vadi=G, samvadi=N, alpa=[M],
                     pakad=[[Mt, G, M, G], [r, G, r, S], [N, r, G]],
                     time="ਸ਼ਾਮ", mood="ਸ਼ਾਂਤ/ਗੰਭੀਰ"),
    "Todi":     dict(aroh=[S, r, g, Mt, d, N, S], avroh=[S, N, d, P, Mt, g, r, S],
                     vadi=d, samvadi=g, alpa=[P],
                     pakad=[[r, g, r, S], [Mt, d, N, S], [d, Mt, g, r]],
                     time="ਸਵੇਰ", mood="ਕਰੁਣਾ"),
    "Des":      dict(aroh=[S, R, M, P, N, S], avroh=[S, n, D, P, M, G, R, G, S],
                     vadi=R, samvadi=P, alpa=[],
                     pakad=[[R, M, P, N], [n, D, P], [M, G, R, G, S]],
                     time="ਰਾਤ", mood="ਦੇਸ਼ ਭਗਤੀ/ਮੀਂਹ"),
    "Bhupali":  dict(aroh=[S, R, G, P, D, S], avroh=[S, D, P, G, R, S],
                     vadi=G, samvadi=D, alpa=[],
                     pakad=[[G, R, S], [S, R, G], [P, G, D, P, G, R, S]],
                     time="ਸ਼ਾਮ", mood="ਸ਼ਾਂਤ"),
    "Durga":    dict(aroh=[S, R, M, P, D, S], avroh=[S, D, P, M, R, S],
                     vadi=M, samvadi=S, alpa=[],
                     pakad=[[R, M, P, D], [D, P, M, R], [M, P, D, S]],
                     time="ਰਾਤ", mood="ਖੁਸ਼ੀ"),
}


def _swars(model):
    return sorted(set(model["aroh"]) | set(model["avroh"]) | set(model.get("alpa", [])))


# ═════════════════════════════════════════════════════════════════════════
#  1. ਸੁਰ ਟਰੈਕ → ਸਥਿਰ ਸਵਰ (note events)
# ═════════════════════════════════════════════════════════════════════════
def pitch_track(y, sr, max_seconds=90, method="auto"):
    """
    method: "pyin" (ਸਹੀ, ਹੌਲੀ), "yin" (~20x ਤੇਜ਼, voicing = ਊਰਜਾ+ਸਥਿਰਤਾ),
            "auto" = 30s ਤੋਂ ਲੰਬੀ audio ਤੇ yin.
    ਲੰਬੀ audio ਦਾ ਵਿਚਕਾਰਲਾ max_seconds ਹਿੱਸਾ.
    """
    if not LIBROSA_OK:
        raise RuntimeError("pip install librosa")
    y = np.asarray(y, dtype=np.float32)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != 22050:
        y = librosa.resample(y, orig_sr=sr, target_sr=22050)
        sr = 22050
    if len(y) > max_seconds * sr:
        mid = len(y) // 2
        half = int(max_seconds * sr / 2)
        y = y[mid - half: mid + half]
    hop = 220
    if method == "auto":
        method = "yin" if len(y) > 30 * sr else "pyin"
    if method == "pyin":
        f0, voiced, prob = librosa.pyin(y, fmin=65.0, fmax=1400.0, sr=sr,
                                        frame_length=2048, hop_length=hop)
        return f0, voiced, prob, hop / sr
    f0 = librosa.yin(y, fmin=65.0, fmax=1400.0, sr=sr,
                     frame_length=2048, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0][:len(f0)]
    loud = rms > max(1e-4, 0.12 * np.percentile(rms, 95))
    # ਸਥਿਰਤਾ: ਗੁਆਂਢੀ frame ਨਾਲ <60 cents ਫ਼ਰਕ
    c = 1200 * np.log2(np.maximum(f0, 1e-6))
    stable = np.r_[False, np.abs(np.diff(c)) < 60]
    voiced = loud & stable
    f0 = np.where(voiced, f0, np.nan)
    return f0, voiced, voiced.astype(float), hop / sr


def to_cents(f0, sa_hz):
    return 1200.0 * np.log2(f0 / sa_hz)


def note_events(cents, voiced, frame_dt, tol=40.0, min_dur=0.08):
    """
    ਲਗਾਤਾਰ frames ਜੋ ਇੱਕੋ semitone ਦੇ ±tol cents ਅੰਦਰ ਰਹਿਣ = ਇੱਕ ਸਥਿਰ ਸਵਰ.
    Returns list of (semitone_abs, duration_s). (ਮੀਂਡ/ਗਮਕ ਵਾਲੇ ਟੁਕੜੇ ਛੱਡੇ ਜਾਂਦੇ)
    """
    ev = []
    cur, n = None, 0
    for c, v in zip(cents, voiced):
        if v and np.isfinite(c):
            semi = int(np.round(c / 100.0))
            ok = abs(c - semi * 100) <= tol
        else:
            semi, ok = None, False
        if ok and semi == cur:
            n += 1
            continue
        if cur is not None and n * frame_dt >= min_dur:
            ev.append((cur, n * frame_dt))
        cur, n = (semi, 1) if ok else (None, 0)
    if cur is not None and n * frame_dt >= min_dur:
        ev.append((cur, n * frame_dt))
    # ਲਗਾਤਾਰ ਇੱਕੋ ਸਵਰ ਜੋੜੋ
    merged = []
    for s, dur in ev:
        if merged and merged[-1][0] == s:
            merged[-1] = (s, merged[-1][1] + dur)
        else:
            merged.append((s, dur))
    return merged


def pcd(events):
    """Pitch-class distribution (ਹਰ ਸਵਰ ਉੱਤੇ ਕੁੱਲ ਠਹਿਰਾਅ ਦਾ ਹਿੱਸਾ)."""
    h = np.zeros(12)
    for s, dur in events:
        h[s % 12] += dur
    tot = h.sum()
    return h / tot if tot > 0 else h


def estimate_sa(f0, voiced, ref_hz=261.63):
    """
    Sa ਦਾ ਅੰਦਾਜ਼ਾ (ਤਾਨਪੁਰੇ/ਡਰੋਨ ਵਾਲੀ ਗਾਇਕੀ ਲਈ): ਜਿਸ pitch-class ਤੇ ਸਭ ਤੋਂ ਵੱਧ
    ਠਹਿਰਾਅ ਹੋਵੇ ਅਤੇ ਉਸ ਤੋਂ Pa (+7) ਵੀ ਮਜ਼ਬੂਤ ਹੋਵੇ. ਨਤੀਜਾ = ਅੰਦਾਜ਼ਾ, ਪੱਕਾ ਨਹੀਂ.
    """
    good = voiced & np.isfinite(f0)
    if good.sum() < 20:
        return ref_hz, 0.0
    c = 1200 * np.log2(f0[good] / ref_hz)
    # 10-cent bins ਵਿੱਚ histogram, ਫਿਰ ਹਰ semitone ਦਾ ਭਾਰ
    pcs = np.mod(np.round(c / 100.0), 12).astype(int)
    h = np.bincount(pcs, minlength=12).astype(float)
    h /= h.sum()
    score = np.array([h[k] + 0.6 * h[(k + 7) % 12] + 0.25 * h[(k + 5) % 12]
                      for k in range(12)])
    k = int(np.argmax(score))
    # ਉਸ semitone ਦੇ ਅੰਦਰ ਅਸਲ ਮੱਧ (cents)
    sel = c[pcs == k]
    fine = float(np.median(np.mod(sel + 50, 1200) - 50 - 100 * k)) if len(sel) else 0.0
    # ਅਸ਼ਟਕ ਦੀ ਪਰਵਾਹ ਨਹੀਂ; ref ਦੇ ਨੇੜੇ ਵਾਲਾ Sa
    sa = ref_hz * 2 ** ((100 * k + fine) / 1200)
    while sa > ref_hz * 1.42:
        sa /= 2
    while sa < ref_hz / 1.42:
        sa *= 2
    conf = float((np.sort(score)[-1] - np.sort(score)[-2]) / (score.max() + 1e-9))
    return sa, round(conf, 2)


# ═════════════════════════════════════════════════════════════════════════
#  2. ਹਰ ਰਾਗ ਨਾਲ ਮਿਲਾਨ
# ═════════════════════════════════════════════════════════════════════════
def _pakad_hits(pc_seq, pakad):
    """ਪਕੜ ਨੂੰ ਲੜੀ ਵਿੱਚ ਲੱਭੋ (ਵਿਚਕਾਰ 1 ਵਾਧੂ ਸਵਰ ਦੀ ਛੋਟ — ਕਣ/ਸ੍ਵਰ ਲਗਾਅ)."""
    hits = 0
    L = len(pakad)
    i = 0
    while i < len(pc_seq):
        j, k, skips = i, 0, 0
        while j < len(pc_seq) and k < L:
            if pc_seq[j] == pakad[k]:
                k += 1
            elif k > 0 and skips < 1:
                skips += 1
            else:
                break
            j += 1
        if k == L:
            hits += 1
            i = j
        else:
            i += 1
    return hits


def score_raag(name, model, events, dist, mandra_share=None):
    swars = set(_swars(model))
    alpa = set(model.get("alpa", []))
    aroh, avroh = set(model["aroh"]), set(model["avroh"])
    # 1. ਸਵਰ-ਭਾਰ: ਰਾਗ ਤੋਂ ਬਾਹਰ ਕਿੰਨਾ ਠਹਿਰਾਅ
    outside = sum(dist[k] for k in range(12) if k not in swars)
    coverage = np.mean([1.0 if dist[k] > 0.015 else 0.0
                        for k in swars if k not in alpa]) if swars else 0
    s_set = max(0.0, 1.0 - 3.0 * outside) * (0.6 + 0.4 * coverage)
    # 2. ਵਾਦੀ-ਸੰਵਾਦੀ: ਉਹ ਉੱਪਰਲੇ ਸਵਰਾਂ ਵਿੱਚ?
    order = list(np.argsort(-dist))
    rank_v = order.index(model["vadi"]) if dist.sum() > 0 else 11
    rank_s = order.index(model["samvadi"]) if dist.sum() > 0 else 11
    s_vadi = (max(0, 1 - rank_v / 6.0) * 0.6 + max(0, 1 - rank_s / 6.0) * 0.4)
    # 3. ਆਰੋਹ/ਅਵਰੋਹ ਦਿਸ਼ਾ
    ok = tot = 0
    for (a, _), (b, _) in zip(events, events[1:]):
        if a == b:
            continue
        tot += 1
        pa, pb = a % 12, b % 12
        if b > a:
            ok += (pa in aroh or pa in alpa) and (pb in aroh or pb in alpa)
        else:
            ok += (pa in avroh or pa in alpa) and (pb in avroh or pb in alpa)
    s_dir = ok / tot if tot else 0.5
    # 4. ਪਕੜ
    pc_seq = [s % 12 for s, _ in events]
    hits = sum(_pakad_hits(pc_seq, p) for p in model["pakad"])
    s_pakad = min(1.0, hits / max(1.0, len(events) / 14.0))
    score = 0.35 * s_set + 0.2 * s_vadi + 0.2 * s_dir + 0.25 * s_pakad
    # ਮੰਦਰ ਸਪਤਕ (Darbari)
    if mandra_share is not None and model.get("mandra"):
        score += 0.06 * (mandra_share - 0.25)
    return {
        "raag": name, "score": round(float(score), 3),
        "parts": {"ਸਵਰ": round(s_set, 2), "ਵਾਦੀ": round(s_vadi, 2),
                  "ਆਰੋਹ/ਅਵਰੋਹ": round(s_dir, 2), "ਪਕੜ": int(hits)},
        "time": model["time"], "mood": model["mood"],
        "swars": [SWAR_SHORT[k] for k in sorted(swars)],
    }


def identify(y, sr, sa_hz=None, models=None, method="auto"):
    """
    ਮੁੱਖ function. sa_hz=None → Sa ਦਾ ਅੰਦਾਜ਼ਾ ਆਪੇ (ਨਤੀਜੇ ਵਿੱਚ ਦੱਸਿਆ ਜਾਂਦਾ).
    Returns dict: top, confidence, top3 (ਕਾਰਨਾਂ ਸਮੇਤ), sa_hz, sa_estimated, certain.
    """
    models = models or RAAG_MODELS
    f0, voiced, prob, dt = pitch_track(y, sr, method=method)
    sa_est = sa_hz is None
    sa_conf = None
    f0c = np.where(np.isfinite(f0), f0, np.nan)
    if sa_est:
        # 1) Sub-semitone multipitch harmonic-salience Sa (drone + harmonium + vocal)
        mp_sa = None
        mp_conf = 0.0
        try:
            import sur_taal_map as _stm
            mp = _stm.detect_tonic_multipitch(y, sr)
            if mp.get("sa_hz") and mp.get("confidence", 0.0) >= 0.18:
                mp_sa = float(mp["sa_hz"])
                mp_conf = float(mp["confidence"])
        except Exception:
            mp_sa = None

        # Reference preserves exact fractional cents (e.g. harmonium 30¢ off C#)
        ref = mp_sa if mp_sa else estimate_sa(f0, voiced)[0]
        base_events = note_events(to_cents(f0c, ref), voiced, dt)
        if len(base_events) < 6:
            sa_hz = ref
            sa_conf = round(mp_conf, 3) if mp_sa else 0.0
        elif mp_sa and mp_conf >= 0.55:
            # High-confidence drone/multipitch Sa: trust exact sub-semitone Hz directly
            sa_hz = mp_sa
            sa_conf = round(mp_conf, 3)
        else:
            # Verify across 12 semitone shifts relative to sub-semitone ref (never snaps to C4 grid!)
            per_k = []
            for k in range(12):
                ev = [(s - k, d) for s, d in base_events]
                dist_k = pcd(ev)
                best = max(score_raag(n, m, ev, dist_k)["score"]
                           for n, m in models.items())
                # Small prior bonus for the multipitch drone winner (k == 0)
                if mp_sa and k == 0:
                    best += 0.08 * mp_conf
                per_k.append(best)
            order = np.argsort(per_k)[::-1]
            k = int(order[0])
            sa_hz = ref * 2 ** (k / 12)
            # Re-center fine cents of the chosen Sa on actual voiced frames (sub-semitone precision)
            c_rel = to_cents(f0c[voiced & np.isfinite(f0c)], sa_hz)
            if len(c_rel):
                near_sa = ((c_rel + 50.0) % 1200.0) - 50.0
                on_sa = near_sa[np.abs(near_sa) <= 40.0]
                if len(on_sa) >= 5:
                    sa_hz = sa_hz * 2 ** (float(np.median(on_sa)) / 1200.0)
            sa_conf = round(float(per_k[order[0]] - per_k[order[1]]), 3)
    cents = to_cents(f0c, sa_hz)
    events = note_events(cents, voiced, dt)
    if len(events) < 6:
        return {"top": "Unknown", "confidence": "0%", "top3": [], "certain": False,
                "time": "", "mood": "",
                "note": "ਬਹੁਤ ਘੱਟ ਸਥਿਰ ਸਵਰ ਮਿਲੇ (ਸਾਫ਼ ਗਾਇਕੀ/ਇਕੱਲਾ ਸਾਜ਼ ਵਰਤੋ)",
                "sa_hz": round(float(sa_hz), 2), "sa_estimated": sa_est}
    dist = pcd(events)
    low = sum(d for s, d in events if s < 0)
    mandra = low / (sum(d for _, d in events) + 1e-9)
    scored = sorted((score_raag(n, m, events, dist, mandra) for n, m in models.items()),
                    key=lambda x: -x["score"])
    top = scored[0]
    margin = top["score"] - scored[1]["score"]
    certain = margin >= 0.05 and top["score"] >= 0.55
    for s in scored[:3]:
        s["confidence"] = f"{round(s['score'] * 100)}%"
    return {
        "top": top["raag"],
        "confidence": top["confidence"],
        "certain": bool(certain),
        "note": ("" if certain else
                 "⚠ ਪੱਕਾ ਨਹੀਂ — ਪਹਿਲੇ ਦੋ ਰਾਗ ਨੇੜੇ-ਨੇੜੇ ਹਨ; ਲੰਬਾ/ਸਾਫ਼ ਹਿੱਸਾ ਦਿਓ ਜਾਂ Sa ਦੱਸੋ"),
        "time": top["time"], "mood": top["mood"],
        "top3": scored[:3],
        "sa_hz": round(float(sa_hz), 2), "sa_estimated": sa_est,
        "sa_confidence": sa_conf,   # ਸਭ ਤੋਂ ਵਧੀਆ ਅਤੇ ਦੂਜੇ Sa ਦੇ score ਦਾ ਫ਼ਰਕ
        "n_notes": len(events),
        "pcd": [round(float(x), 3) for x in dist],
        "method": "v3: ਸਵਰ-ਭਾਰ + ਵਾਦੀ/ਸੰਵਾਦੀ + ਆਰੋਹ/ਅਵਰੋਹ + ਪਕੜ",
    }


# ═════════════════════════════════════════════════════════════════════════
#  3. ਅਸਲ ਸ਼ੁੱਧਤਾ ਮਾਪੋ — ਆਪਣੀਆਂ recordings ਨਾਲ
# ═════════════════════════════════════════════════════════════════════════
def evaluate_folder(folder, sa_hz=None):
    """
    folder ਵਿੱਚ ਫਾਈਲਾਂ ਦੇ ਨਾਮ ਰਾਗ ਨਾਲ ਸ਼ੁਰੂ ਹੋਣ: yaman_01.wav, bhairavi-alap.mp3 ...
    Returns: accuracy (top-1, top-3) + ਹਰ ਫਾਈਲ ਦਾ ਨਤੀਜਾ.
    """
    import soundfile as sf
    names = {k.lower(): k for k in RAAG_MODELS}
    rows = []
    for fn in sorted(os.listdir(folder)):
        if not fn.lower().endswith((".wav", ".mp3", ".flac", ".m4a", ".ogg")):
            continue
        truth = next((names[k] for k in names if fn.lower().startswith(k)), None)
        if not truth:
            continue
        path = os.path.join(folder, fn)
        try:
            y, sr = sf.read(path, dtype="float32", always_2d=True)
            y = y.mean(axis=1)
        except Exception:
            y, sr = librosa.load(path, sr=None, mono=True)
        res = identify(y, sr, sa_hz)
        top3 = [x["raag"] for x in res.get("top3", [])]
        rows.append({"file": fn, "truth": truth, "pred": res["top"],
                     "top1": res["top"] == truth, "top3": truth in top3})
    n = len(rows)
    return {"n": n,
            "top1_acc": round(sum(r["top1"] for r in rows) / n, 3) if n else None,
            "top3_acc": round(sum(r["top3"] for r in rows) / n, 3) if n else None,
            "rows": rows}


# ═════════════════════════════════════════════════════════════════════════
#  ਟੈਸਟ ਲਈ: ਰਾਗ ਦੀ ਚਲਣ ਵਰਗੀ ਸੁਰਲਿਪੀ ਗਾਓ (synthetic — ਸਿਰਫ਼ ਮਸ਼ੀਨਰੀ ਪਰਖਣ ਲਈ)
# ═════════════════════════════════════════════════════════════════════════
def synth_phrases(model, sa_hz=220.0, sr=22050, seconds=24, seed=0, vibrato=True):
    rng = np.random.default_rng(seed)
    phrases = [model["aroh"], model["avroh"]] + model["pakad"] * 2
    seq = []
    while sum(d for _, d in seq) < seconds:
        ph = phrases[rng.integers(len(phrases))]
        base = -12 if model.get("mandra") and rng.random() < 0.4 else 0
        prev = None
        for k, pc in enumerate(ph):
            semi = base + pc
            # ਆਰੋਹ ਵਿੱਚ ਅੱਗੇ ਵਾਲਾ Sa ਉੱਪਰਲਾ; ਅਵਰੋਹ ਸ਼ੁਰੂ Sa ਉੱਪਰਲਾ
            if prev is not None and pc < prev % 12 and ph is model["aroh"]:
                base += 12; semi = base + pc
            if ph is model["avroh"] and k == 0 and pc == 0:
                semi = base + 12
            prev = semi
            dur = rng.choice([0.25, 0.35, 0.5, 0.8])
            if pc in (model["vadi"], model["samvadi"]):
                dur *= 1.8
            seq.append((semi, dur))
    out = []
    for semi, dur in seq:
        n = int(sr * dur)
        t = np.arange(n) / sr
        f = sa_hz * 2 ** (semi / 12)
        vib = 1 + (0.004 * np.sin(2 * np.pi * 5.5 * t) if vibrato else 0)
        ph = 2 * np.pi * np.cumsum(f * vib) / sr
        env = np.minimum(1, np.minimum(t / 0.02, (dur - t) / 0.03))
        out.append((0.5 * np.sin(ph) + 0.2 * np.sin(2 * ph) + 0.1 * np.sin(3 * ph)) * env)
    return np.concatenate(out).astype(np.float32)


if __name__ == "__main__":
    import time
    print("ਰਾਗ ਪਛਾਣ v3 — ਟੈਸਟ")
    print("ਨੋਟ: ਇਹ synthetic ਸੁਰਲਿਪੀਆਂ ਹਨ (ਉਸੇ ਮਾਡਲ ਤੋਂ ਬਣੀਆਂ) — ਇਹ ਸਿਰਫ਼ ਮਸ਼ੀਨਰੀ\n"
          "ਪਰਖਦਾ ਹੈ, ਅਸਲ ਗਾਇਕੀ ਤੇ ਸ਼ੁੱਧਤਾ ਨਹੀਂ. ਅਸਲ ਲਈ evaluate_folder() ਵਰਤੋ.\n")
    # v2 (Jaccard) ਨਾਲ ਮੁਕਾਬਲਾ — ਇੱਕੋ ਸਵਰਾਂ ਵਾਲੇ ਜੋੜੇ
    def jaccard_top(dist):
        det = {k for k in range(12) if dist[k] > 0.03}
        best = max(RAAG_MODELS, key=lambda nm: len(det & set(_swars(RAAG_MODELS[nm]))) /
                   max(1, len(det | set(_swars(RAAG_MODELS[nm])))))
        return best
    ok3 = ok2 = tot = 0
    t0 = time.time()
    for name, model in RAAG_MODELS.items():
        y = synth_phrases(model, seed=hash(name) % 1000)
        res = identify(y, 22050, sa_hz=220.0)
        f0, v, _, dt = pitch_track(y, 22050)
        ev = note_events(to_cents(np.where(np.isfinite(f0), f0, np.nan), 220.0), v, dt)
        j = jaccard_top(pcd(ev))
        tot += 1; ok3 += res["top"] == name; ok2 += j == name
        mark = "✅" if res["top"] == name else "❌"
        print(f"  {mark} {name:9s} → v3: {res['top']:9s} ({res['confidence']:>4s}"
              f"{'' if res['certain'] else ', ਪੱਕਾ ਨਹੀਂ'}) | v2 Jaccard: {j}")
    print(f"\n  v3: {ok3}/{tot}   v2: {ok2}/{tot}   ({time.time()-t0:.1f}s)")
    # Sa ਦਾ ਅੰਦਾਜ਼ਾ (ਅਸਲ Sa ਨਹੀਂ ਦੱਸਿਆ)
    good = 0
    trials = [("Yaman", 233.08), ("Bhairavi", 196.0), ("Des", 261.63), ("Bhupali", 207.65),
              ("Darbari", 146.83), ("Kafi", 277.18)]
    for nm, true_sa in trials:
        y = synth_phrases(RAAG_MODELS[nm], sa_hz=true_sa, seed=7)
        res = identify(y, 22050, sa_hz=None)
        cents_off = 1200 * np.log2(res["sa_hz"] / true_sa)
        cents_off = (cents_off + 600) % 1200 - 600          # ਅਸ਼ਟਕ ਦੀ ਪਰਵਾਹ ਨਹੀਂ
        ok = abs(cents_off) < 50
        good += ok and res["top"] == nm
        print(f"  {'✅' if ok else '❌'} Sa ਆਪੇ: {nm:8s} ਅਸਲ {true_sa:7.2f} → {res['sa_hz']:7.2f} Hz"
              f" ({cents_off:+.0f}¢), ਰਾਗ → {res['top']}")
    print(f"  Sa+ਰਾਗ ਦੋਵੇਂ ਠੀਕ: {good}/{len(trials)}")
    # ਤੇਜ਼ yin ਢੰਗ
    t0 = time.time(); ok = 0
    for name, model in RAAG_MODELS.items():
        y = synth_phrases(model, seed=hash(name) % 1000)
        ok += identify(y, 22050, sa_hz=220.0, method="yin")["top"] == name
    print(f"\n  ਤੇਜ਼ yin ਢੰਗ: {ok}/{len(RAAG_MODELS)} ({time.time()-t0:.1f}s)")
