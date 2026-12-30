# -*- coding: utf-8 -*-
"""
fake_song.py — made-up songs with a known answer, for testing 🎸 Chords / 🎤 Lyrics / ✂️ Edit by text.

  song(progression, bpm, …) → (audio, truth)   harmonium chords + bass + dhol-like drums + a sung-like melody,
                                               optionally out of tune (a harmonium not at A440)
  word_track(words, …)      → (audio, truth)   one short "word" (a tone with its own pitch) per word with pauses,
                                               so a cut can be checked by listening to which pitches are left
  FakeWords                                    a stand-in speech recogniser that returns known word timings
Nothing here needs internet or AI models.
"""
from __future__ import annotations

import numpy as np

NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7,
        "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
IV = {"maj": (0, 4, 7), "min": (0, 3, 7), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "min7": (0, 3, 7, 10),
      "sus4": (0, 5, 7), "dim": (0, 3, 6)}


def parse(name):
    """'Bm' → (11, 'min'), 'G7' → (7, '7'), 'C' → (0, 'maj')."""
    root = name[:2] if len(name) > 1 and name[1] in "#b" else name[:1]
    rest = name[len(root):]
    q = {"": "maj", "m": "min", "7": "7", "maj7": "maj7", "m7": "min7", "sus4": "sus4", "dim": "dim"}[rest]
    return NOTE[root], q


def _hz(midi, cents=0.0):
    return 440.0 * 2 ** ((midi - 69 + cents / 100.0) / 12)


def _tone(f, n, sr, harmonics=8, decay=1.1):
    t = np.arange(n) / sr
    return sum((1.0 / h ** decay) * np.sin(2 * np.pi * f * h * t + 0.7 * h) for h in range(1, harmonics + 1))


def song(progression, bpm=96, sr=22050, cents=0.0, drums=True, melody=True, seed=1, lead_in=0.0):
    """
    progression: [("D", 4), ("A", 4), ("Bm", 4), ("G", 4)] — chord name, beats.
    Returns (y float32, truth [(start, end, root, quality)]).
    """
    rng = np.random.default_rng(seed)
    beat = 60.0 / bpm
    total = lead_in + sum(b for _, b in progression) * beat + 0.5
    y = np.zeros(int(total * sr) + sr)
    truth, t = [], lead_in
    for name, nb in progression:
        root, q = parse(name)
        a, d = t, nb * beat
        i0, n = int(a * sr), int(d * sr)
        env = np.minimum(1.0, np.arange(n) / (0.03 * sr)) * np.minimum(1.0, (n - np.arange(n)) / (0.05 * sr))
        for iv in IV[q]:                                     # ਹਾਰਮੋਨੀਅਮ (close voicing, C4 ਦੇ ਨੇੜੇ)
            m = 55 + (root + iv - 7) % 12
            y[i0:i0 + n] += 0.16 * env * _tone(_hz(m, cents), n, sr)
        for k in range(int(nb)):                             # bass ਹਰ beat
            j0, m = int((a + k * beat) * sr), int(beat * sr)
            e = np.exp(-np.arange(m) / (0.35 * sr))
            y[j0:j0 + m] += 0.30 * e * _tone(_hz(36 + root + 12, cents), m, sr, harmonics=3, decay=1.5)
        if melody:                                           # ਗਾਇਕ ਵਰਗੀ ਧੁਨ: ਕੌਰਡ ਦੇ ਸੁਰ + ਕਦੇ ਕਦੇ ਵਿਚਲਾ ਸੁਰ
            for k in range(int(nb)):
                tones = list(IV[q][:3])
                iv = tones[rng.integers(len(tones))] if rng.random() > 0.2 else int(rng.choice([2, 5, 9]))
                m = 72 + (root + iv) % 12
                j0, mm = int((a + k * beat) * sr), int(beat * 0.9 * sr)
                tt = np.arange(mm) / sr
                vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * tt)
                ph = 2 * np.pi * np.cumsum(_hz(m, cents) * vib) / sr
                e = np.minimum(1, tt / 0.04) * np.minimum(1, (mm / sr - tt) / 0.08)
                y[j0:j0 + mm] += 0.10 * e * (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph))
        truth.append((round(a, 3), round(a + d, 3), root, q))
        t += d
    if drums:
        nbeats = int((t - lead_in) / beat)
        for k in range(nbeats * 2):                           # ਢੋਲ: ਡੱਗਾ ਹਰ beat, ਤੀਲੀ ਵਿਚਕਾਰ
            j0 = int((lead_in + k * beat / 2) * sr)
            m = int(0.18 * sr)
            tt = np.arange(m) / sr
            if k % 2 == 0:
                hit = np.sin(2 * np.pi * (70 + 60 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 18) * 0.6
            else:
                hit = rng.standard_normal(m) * np.exp(-tt * 40) * 0.18
            y[j0:j0 + m] += hit[: len(y) - j0]
    y = y[: int(total * sr)]
    return (0.85 * y / (np.abs(y).max() + 1e-9)).astype(np.float32), truth


def accuracy(result, truth, step=0.05, family=True):
    """Share of time where the detected chord equals the truth (family=True: 7/maj7 count as major, m7 as minor)."""
    fam = {"maj": "maj", "7": "maj", "maj7": "maj", "min": "min", "min7": "min", "sus4": "sus4", "dim": "dim"}
    good = tot = 0
    for a, b, r, q in truth:
        for t in np.arange(a + step / 2, b, step):
            c = next((c for c in result["chords"] if c["start"] <= t < c["end"]), None)
            tot += 1
            if c and c["root"] == r and (fam[c["quality"]] == fam[q] if family else c["quality"] == q):
                good += 1
    return good / max(1, tot)


def word_track(words, sr=16000, gap=0.35, word_len=0.4, lead=0.5, pauses=None):
    """
    words: list of strings. Each word = a 0.4 s tone with its own pitch (220 Hz · 2^(i/12)).
    pauses: {index: seconds} extra silence before that word.
    Returns (y float32, truth [{start, end, word, hz}]).
    """
    pauses = pauses or {}
    t, truth = lead, []
    for i, w in enumerate(words):
        t += pauses.get(i, 0.0)
        hz = 220.0 * 2 ** (i / 12.0)
        truth.append({"start": round(t, 3), "end": round(t + word_len, 3), "word": w, "hz": round(hz, 2)})
        t += word_len + gap
    y = np.zeros(int((t + lead) * sr))
    for d in truth:
        i0, n = int(d["start"] * sr), int(word_len * sr)
        tt = np.arange(n) / sr
        e = np.minimum(1, tt / 0.02) * np.minimum(1, (word_len - tt) / 0.02)
        y[i0:i0 + n] += 0.5 * e * np.sin(2 * np.pi * d["hz"] * tt)
    return y.astype(np.float32), truth


class FakeWords:
    """Stand-in recogniser: transcriber(path, lang, engine, model, vad, progress) → result with word times."""

    def __init__(self, words, engine="fake-whisper", jitter=0.0, swap=None, drop=None, seed=3):
        self.words = words
        self.engine = engine
        self.calls = 0
        self.jitter, self.swap, self.drop = jitter, swap or {}, set(drop or [])
        self.rng = np.random.default_rng(seed)

    def __call__(self, path, lang="pa", engine="auto", model="small", vad=True, progress=None):
        self.calls += 1
        out = []
        for i, w in enumerate(self.words):
            if i in self.drop:
                continue
            j = float(self.rng.uniform(-self.jitter, self.jitter)) if self.jitter else 0.0
            out.append({"start": round(max(0.0, w["start"] + j), 3), "end": round(w["end"] + j, 3),
                        "word": self.swap.get(i, w["word"]), "prob": 0.9})
        if progress:
            progress(100, "✅ fake")
        return {"words": out, "segments": [], "engine": self.engine, "estimated": False}
