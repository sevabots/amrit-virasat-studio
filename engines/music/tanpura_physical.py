# -*- coding: utf-8 -*-
"""Physical tanpura: every string is simulated, so it plays at any Sa (2026-12-05).

String model after M. van Walstijn, J. Bridges, S. Mehes, "A Real-Time Synthesis Oriented Tanpura Model", DAFx-16
(pp. 175-182): stiff lossy string by modal expansion; the jawari bridge as a single contact variable with a unity
exponent contact law, solved exactly each step (their Fig. 4); the cotton thread (jiva) as a spring-damper; a
sin^2 pluck with a sinh time warp. String and contact values are the paper's Table 1 (C3 male steel string); the
tension is set per string so it sounds exactly the wanted pitch with the bridge in contact.

The body is ours: a dense set of decaying resonances shaped like a tanpura bridge response (high-pass 300-600 Hz),
which spreads the bridge's impact pulses in time as a gourd does, then a smooth EQ (BODY_EQ_*) measured against the
owner's reference tanpura at C#3.

Owner's verdict on the first version: "bahut better hai ... je pehlan oh na suneye te eh perfect hai".
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

try:
    from numba import njit
except Exception:  # pragma: no cover - numba missing: same code, much slower
    def njit(*a, **k):
        return (lambda f: f) if not (a and callable(a[0])) else a[0]

STRING = dict(L=1.0, rhoA=4.83e-4, EI=6.03e-5, s0=0.6, s1=6.5e-3, s3=5.0e-6,
              xb=10e-3, wb=2.0e-3, kb=4.39e8, xc=5e-3, wc=1.2e-3, kc=1.2e5, rc=1.2,
              ae=-0.4, te=0.05, be=30.0, fmax=20000.0)
HEAVY = dict(rhoA=4.83e-4 * 3, EI=6.03e-5 * 4)     # kharaj: thicker wire, so it is not slack an octave down
NUT_MIX = 0.15                                      # a little of the nut force for the second channel

# Measured against the reference at Sa C#3 = BODY_EQ_REF_SA (1/3-octave centres in Hz, correction in dB, at 44.1 kHz).
# Below ~3x Sa the curve is about the strings (it moves with Sa), above it is the gourd (fixed in Hz).
BODY_EQ_REF_SA = 138.59
BODY_EQ_HZ = [70.2, 88.4, 111.4, 140.3, 176.8, 222.7, 280.6, 353.6, 445.4, 561.2, 707.1, 890.9, 1122.5, 1414.2, 1781.8, 2244.9, 2828.4, 3563.6, 4489.8, 5656.9, 7127.2]
BODY_EQ_DB = [6.1, 3.6, -19.6, -9.0, -3.3, 12.7, 13.6, 29.2, 16.1, -8.9, -6.6, -3.7, -5.3, 15.2, -0.2, 5.7, -0.3, -1.7, 10.5, 33.7, 13.9]


def _g(beta: np.ndarray, x: float, w: float) -> np.ndarray:
    g = np.empty_like(beta)
    for i, b in enumerate(beta):
        den = math.pi ** 2 - (b * w) ** 2
        g[i] = (math.pi / 4 * math.sin(b * x)) if abs(den) < 1e-9 else \
            math.pi ** 2 * math.sin(b * x) * math.cos(b * w / 2) / den
    return g


def _setup(f0: float, sr: int, p: dict) -> dict:
    L, rhoA, EI = p["L"], p["rhoA"], p["EI"]
    b1 = math.pi / L
    T = (rhoA * (2 * math.pi * f0) ** 2 - EI * b1 ** 4) / b1 ** 2
    m = 0.5 * rhoA * L
    dt = 1.0 / sr
    beta = []
    i = 1
    while True:
        b = i * math.pi / L
        k = 0.5 * L * (EI * b ** 4 + T * b ** 2)
        a = p["s0"] + p["s1"] * b + p["s3"] * b ** 3
        w2 = k / m - a * a
        if w2 <= 0 or math.sqrt(w2) >= min(2 * math.pi * p["fmax"], math.pi / dt):
            break
        beta.append(b)
        i += 1
    beta = np.array(beta)
    k = 0.5 * L * (EI * beta ** 4 + T * beta ** 2)
    alpha = p["s0"] + p["s1"] * beta + p["s3"] * beta ** 3
    om = np.sqrt(k / m - alpha ** 2)
    R = np.exp(-alpha * dt)
    Om = np.cos(om * dt)
    A = (1 - 2 * R * Om + R ** 2) / (1 + 2 * R * Om + R ** 2)      # eq. (33): exact modal frequency and damping
    B = 2 * (1 - R ** 2) / (1 + 2 * R * Om + R ** 2)
    sgn = np.where(np.arange(1, len(beta) + 1) % 2 == 0, 1.0, -1.0)
    return dict(A=A, B=B, xi=dt ** 2 / (2 * m), gb=_g(beta, p["xb"], p["wb"]), gc=_g(beta, p["xc"], p["wc"]),
                ge=_g(beta, L / 2, L), nut=-sgn * beta * (T + EI * beta ** 2), dt=dt, T=T, M=len(beta))


@njit(cache=True)
def _run(n, A, B, xi, gb, gc, ge, nut, dt, kb, kc, rc, ae, te, be, plucks):
    M = len(A)
    J = 1.0 + A + B
    eb = xi * gb / J
    ec = xi * gc / J
    tbb = (gb * eb).sum()
    tbc = (gb * ec).sum()
    tcc = (gc * ec).sum()
    phic = kc / 2 + rc / dt
    den_c = 1.0 + phic * tcc
    betac = phic * tbc / den_c
    phi = (tbb - betac * tbc) * kb / 2
    y = np.zeros(M)
    q = np.zeros(M)
    ubar = np.zeros(M)
    Fd = np.zeros(n)
    Fn = np.zeros(n)
    shb = math.sinh(be)
    for t in range(n):
        Fe = 0.0
        for k in range(len(plucks)):
            tt = (t + 0.5) * dt - plucks[k]
            if 0.0 <= tt <= te:
                h = 0.5 * (tt + te * math.sinh(be * tt / te) / shb)
                Fe = ae * math.sin(math.pi / te * h) ** 2
        ub = 0.0
        uc = 0.0
        yb = 0.0
        yc = 0.0
        for i in range(M):
            ubar[i] = (2.0 * (q[i] - A[i] * y[i]) + xi * ge[i] * Fe) / J[i]
            ub += gb[i] * ubar[i]
            uc += gc[i] * ubar[i]
            yb += gb[i] * y[i]
            yc += gc[i] * y[i]
        vc = (kc * (0.0 - yc) - phic * uc) / den_c
        u = -ub - tbc * vc                                         # eq. (48)
        a = 0.0 - yb                                               # penetration into the bridge now
        if a <= 0.0:
            if u <= -a:
                s = -u
            else:
                s = (2 * phi * a - u - math.sqrt(max(u * u - 4 * phi * a * (u + a), 0.0))) / (2 * (1 + phi))
        else:
            if u >= a * (phi - 1):
                s = (2 * phi * a - u) / (1 + phi)
            else:
                s = -0.5 * u + 0.5 * math.sqrt(u * u + 4 * phi * a * a)
        p0 = a if a > 0 else 0.0
        p1 = a - s if a - s > 0 else 0.0
        Fb = -(0.5 * kb * (p1 * p1 - p0 * p0)) / s if abs(s) > 1e-18 else kb * p0
        Fc = vc - betac * Fb
        fn = 0.0
        for i in range(M):
            sb = ubar[i] + eb[i] * Fb + ec[i] * Fc
            q[i] = sb - q[i]
            y[i] = sb + y[i]
            fn += nut[i] * y[i]
        Fd[t] = -Fc - Fb
        Fn[t] = fn
    return Fd, Fn


def _params(heavy: bool) -> dict:
    p = dict(STRING)
    if heavy:
        p.update(HEAVY)
    return p


def string(f_set: float, dur: float, sr: int, plucks=(0.0,), heavy: bool = False):
    p = _params(heavy)
    S = _setup(f_set, sr, p)
    return _run(int(dur * sr), S["A"], S["B"], S["xi"], S["gb"], S["gc"], S["ge"], S["nut"], S["dt"],
                p["kb"], p["kc"], p["rc"], p["ae"], p["te"], p["be"], np.asarray(plucks, dtype=np.float64))


def _sounding_f0(f_set: float, sr: int, heavy: bool) -> float:
    Fd, _ = string(f_set, 2.5, sr, heavy=heavy)
    y = Fd[int(0.6 * sr):]
    n = len(y)
    sp = np.abs(np.fft.rfft(y * np.hanning(n), n=8 * n))
    f = np.fft.rfftfreq(8 * n, 1.0 / sr)
    idx = np.where((f > f_set * 0.9) & (f < f_set * 1.1))[0]
    k = int(idx[np.argmax(sp[idx])])
    a, b, c = (math.log(sp[k + d] + 1e-30) for d in (-1, 0, 1))
    return float(f[k] + 0.5 * (a - c) / (a - 2 * b + c) * f[1])


@lru_cache(maxsize=512)
def _tuned_cached(f_key: float, sr: int, heavy: bool) -> float:
    f_set = f_key
    for _ in range(3):                      # the bridge and thread make the string sound ~14 cents sharp
        f_set *= f_key / _sounding_f0(f_set, sr, heavy)
    return f_set


def tuned(f_target: float, sr: int, heavy: bool = False) -> float:
    """Model pitch to set so the string SOUNDS f_target (within ~0.01 cent)."""
    return _tuned_cached(round(float(f_target), 4), int(sr), bool(heavy))


def _loop_segment(f_set: float, cycle: float, sr: int, heavy: bool, off: float, warm_cycles: int):
    n = int(round(cycle * sr))
    plucks = [(c + off % 1.0) * cycle for c in range(warm_cycles + 1)]
    Fd, Fn = string(f_set, (warm_cycles + 1) * cycle + 1.0 / sr, sr, plucks=plucks, heavy=heavy)
    return Fd[warm_cycles * n:(warm_cycles + 1) * n], Fn[warm_cycles * n:(warm_cycles + 1) * n]


def _nut_blend(seg_d: np.ndarray, seg_n: np.ndarray) -> np.ndarray:
    return seg_d * (1 - NUT_MIX) + seg_n * NUT_MIX * (np.std(seg_d) / (np.std(seg_n) + 1e-12))


def loop_pitch_cents(seg: np.ndarray, f_target: float, sr: int, tol_cents: float = 40.0, rotations: int = 8,
                     pad: int = 4) -> float:
    """Pitch of a looped string, in cents from f_target: the peak of the fundamental's envelope (Hann window,
    zero-padded, parabolic on log magnitude), median over `rotations` circular shifts. A loop has no start, and the
    string is sharper just after its pluck (it rings harder against the bridge), so where a window cuts the loop
    moves the peak by a few cents; the median is what is heard over the whole cycle. (Not the centroid: on a looped
    string that moved 5 cents with any smooth filter tilt; and not the strongest line of a tiled loop, which sits on
    a 1/cycle comb.)"""
    n = len(seg)
    f = np.fft.rfftfreq(pad * n, 1.0 / sr)
    idx = np.where((f > f_target * 2 ** (-tol_cents / 1200)) & (f < f_target * 2 ** (tol_cents / 1200)))[0]
    w = np.hanning(n)
    out = []
    for r in range(rotations):
        S = np.abs(np.fft.rfft(np.roll(seg, int(r * n / rotations)) * w, n=pad * n))
        k = int(idx[np.argmax(S[idx])])
        a, b, c = (math.log(S[k + d] + 1e-30) for d in (-1, 0, 1))
        den = a - 2 * b + c
        out.append(f[k] + (0.5 * (a - c) / den * f[1] if abs(den) > 1e-12 else 0.0))
    return 1200 * math.log2(float(np.median(out)) / f_target)


@lru_cache(maxsize=512)
def _tuned_loop_cached(f_key: float, cycle_key: float, sr: int, heavy: bool, warm_cycles: int, sa_key: float) -> float:
    # Re-plucked every cycle the string rings louder against the bridge than a single pluck does, and a narrow
    # body resonance near the fundamental can pull it: tune what is heard, the looped string through the body.
    f_set = tuned(f_key, sr, heavy)
    for _ in range(3):
        seg_d, seg_n = _loop_segment(f_set, cycle_key, sr, heavy, 0.0, warm_cycles)
        seg = 0.5 * (seg_d + _nut_blend(seg_d, seg_n))            # the two channels as render_loop makes them
        if sa_key > 0:
            seg = body(seg, sr, sa_key)
        f_set *= 2 ** (-loop_pitch_cents(seg, f_key, sr) / 1200)
    return f_set


def tuned_in_loop(f_target: float, cycle: float, sr: int, heavy: bool = False, warm_cycles: int = 3,
                  sa: float = 0.0) -> float:
    return _tuned_loop_cached(round(float(f_target), 4), round(float(cycle), 5), int(sr), bool(heavy), int(warm_cycles),
                              round(float(sa), 4))


@lru_cache(maxsize=8)
def body_ir(sr: int, seed: int = 3, n_res: int = 160, length_s: float = 0.35) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(int(length_s * sr)) / sr
    h = np.zeros_like(t)
    for fk in np.exp(rng.uniform(math.log(150.0), math.log(12000.0), n_res)):
        tau = float(np.clip(0.12 * (300.0 / fk) ** 0.5, 0.008, 0.15)) * rng.uniform(0.6, 1.4)
        g_db = -35.0 + 35.0 * float(np.clip(math.log2(fk / 300.0), 0.0, 1.0))
        g = 10 ** (g_db / 20) * rng.uniform(0.3, 1.0) * rng.choice([-1, 1])
        h += g * np.exp(-t / tau) * np.sin(2 * math.pi * fk * t + rng.uniform(0, 2 * math.pi)) / math.sqrt(tau * fk)
    return h / math.sqrt(float((h ** 2).sum()))


def body_eq_db(f: np.ndarray, sa: float) -> np.ndarray:
    lf = np.log2(np.maximum(f, 1.0))
    lh = np.log2(BODY_EQ_HZ)
    g_rel = np.interp(lf + math.log2(BODY_EQ_REF_SA / sa), lh, BODY_EQ_DB)
    g_abs = np.interp(lf, lh, BODY_EQ_DB)
    x = np.clip((f / sa - 2.8) / 1.0, 0.0, 1.0)
    w = x * x * (3.0 - 2.0 * x)
    return (1.0 - w) * g_rel + w * g_abs


def body(loop: np.ndarray, sr: int, sa: float = BODY_EQ_REF_SA, eq: bool = True) -> np.ndarray:
    """Circular (loop-seamless) tumba body + measured EQ."""
    n = loop.shape[0]
    h = body_ir(sr)
    H = np.fft.rfft(h[:n] if len(h) >= n else np.pad(h, (0, n - len(h))))
    if eq and BODY_EQ_HZ:
        H = H * 10 ** (body_eq_db(np.fft.rfftfreq(n, 1.0 / sr), sa) / 20)
    X = np.fft.rfft(loop, axis=0)
    return np.fft.irfft(X * (H[:, None] if loop.ndim == 2 else H), n=n, axis=0)


def render_loop(specs: list, cycle: float, sr: int, warm_cycles: int = 3, sa: float = 0.0) -> np.ndarray:
    """specs: dicts with f (Hz it must sound), off (pluck time as a fraction of the cycle), gain, pan (-1..1),
    heavy (kharaj wire). Each string is plucked once a cycle and simulated for warm_cycles + 1 cycles; the last
    cycle is returned (stereo, before the body), so every earlier pluck still rings into it as on a real tanpura.
    Give sa (the Sa the body EQ is set for) so the strings are tuned as heard through the body."""
    n = int(round(cycle * sr))
    out = np.zeros((n, 2))
    for sp in specs:
        if sp.get("gain", 1.0) <= 0.0:
            continue
        heavy = bool(sp.get("heavy", False))
        f_set = tuned_in_loop(sp["f"], n / sr, sr, heavy, warm_cycles, sa)
        seg_d, seg_n = _loop_segment(f_set, n / sr, sr, heavy, float(sp.get("off", 0.0)), warm_cycles)
        pan = max(-1.0, min(1.0, float(sp.get("pan", 0.0))))
        gl, gr = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        mono_a = seg_d
        mono_b = _nut_blend(seg_d, seg_n)
        g = float(sp.get("gain", 1.0))
        out[:len(mono_a), 0] += g * gl * mono_a * math.sqrt(2)
        out[:len(mono_b), 1] += g * gr * mono_b * math.sqrt(2)
    return out
