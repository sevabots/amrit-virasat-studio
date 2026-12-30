"""
instrument_tagger.py — real, honest instrument identification for Virasat Studio.

Shared by virasat_engine.py (LayerLibrary) and amrit_clone_engine_v2.py
(SeparationEngine / CloneSession) so there is exactly ONE tagging
implementation instead of two divergent copies.

Why this file exists
---------------------
Demucs only ever gives 4 generic stems (vocals / drums / bass / other).
It has never heard of sarangi, sitar, santoor, dhol, tabla, rabab,
dilruba, taus, tumbi or algoze — those are not Demucs classes.
Before this file, virasat_engine.py's HPSS fallback path was inventing
instrument names ("tabla", "vocals", "melody") for arbitrary frequency
bands with zero evidence. That is the same fabrication pattern already
caught twice in this project's history (see project_punjabi_tts_audit
memory). This module replaces guessing with three real, clearly labeled
confidence tiers and never promotes a guess into a false "identified".

Tier 1 — IDENTIFIED (AudioSet class == the instrument itself)
    AST (Audio Spectrogram Transformer, MIT/ast-finetuned-audioset-
    10-10-0.4593, 527 AudioSet classes) has *exact* classes for a few
    of our instruments: Sitar, Tabla, Banjo, Mandolin, Zither,
    Tambourine, Bagpipes. If the model's top prediction is one of
    these above a confidence threshold, we call it identified.

Tier 2 — FAMILY CANDIDATE (AudioSet class is a broader family)
    AudioSet has no dedicated class for sarangi, dilruba, taus,
    santoor, tumbi, rabab, dhol or harmonium. But it does have
    "Bowed string instrument", "Plucked string instrument",
    "Drum"/"Drum kit" and "Accordion"/"Organ" — real acoustic
    families those instruments fall into. We surface these as a
    short candidate list, explicitly labeled "candidate", never as
    an identification.

Tier 3 — FEW-SHOT MATCH (reference-clip cosine similarity) — INFORMATIONAL ONLY
    For instruments AudioSet cannot see at all, the system can be
    *taught*: drop a few clean solo clips of e.g. sarangi into
    instrument_refs/sarangi/, and new stems get compared against
    them by embedding cosine similarity (same AST backbone, pooled
    hidden state, no extra training needed). Zero reference clips
    for a name means zero score for that name — reported honestly
    as "no reference yet", never faked.

    MEASURED, not assumed: seeded 12 instruments with real 30-60s
    YouTube demo/solo clips (2026-09-06) and ran held-out clips of
    different dhol/santoor recordings against the library. Results:
    the dhol clip's top match was "algoze" at 0.92 cosine similarity;
    the santoor clip's top match was "tumbi" at 0.89 — both wrong,
    both above what looked like a safe 0.85 threshold. AST's generic
    pooled embedding does not reliably separate these instruments'
    timbre. Because of this, few_shot_match is surfaced for a human
    to look at but is NEVER used by LayerLibrary/_classify_stem to
    choose where a stem gets filed — only Tier 1 does that. Treat any
    future re-enabling of Tier-3 auto-filing as requiring a real
    precision/recall check across held-out clips for every pair of
    instruments, not a self-match sanity check (a file compared to
    its own cached embedding always scores 1.0 and proves nothing).

Nothing here ever writes an instrument name into the library index
without Tier 1 backing it, and every tag records which tier produced
each part of the evidence — including the parts that turned out
unreliable, so a future session doesn't have to re-discover this.
"""

from __future__ import annotations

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
import os
import glob
import json
import hashlib
import numpy as np

REFS_DIR = os.path.join(str(amrit_paths.ROOT), "instrument_refs")

# All Punjabi / Indian-classical instruments this project cares about,
# even the ones AudioSet has never heard of. This is the master list
# the UI should offer for "Teach a new instrument" — not proof any of
# them are actually detectable yet.
TARGET_INSTRUMENTS = [
    "sarangi", "santoor", "dhol", "tabla", "sitar", "rabab", "dilruba",
    "taus", "tumbi", "algoze", "harmonium", "tanpura",
]

# Tier 1: AudioSet label -> our name, only where it's a genuine 1:1 match.
_EXACT_MATCH = {
    "Sitar": "sitar",
    "Tabla": "tabla",
    "Banjo": "banjo",
    "Mandolin": "mandolin",
    "Zither": "zither",
    "Tambourine": "tambourine",
    "Bagpipes": "bagpipes",
}

# Tier 2: AudioSet family label -> our candidate list (never a single answer).
_FAMILY_CANDIDATES = {
    "Bowed string instrument": ["sarangi", "dilruba", "taus"],
    "String instrument":       ["sarangi", "dilruba", "taus", "sitar", "tanpura"],
    "Plucked string instrument": ["tumbi", "rabab", "tanpura", "sitar"],
    "Drum": ["dhol", "tabla", "dholki"],
    "Drum kit": ["dhol", "tabla", "dholki"],
    "Accordion": ["harmonium"],
    "Organ": ["harmonium"],
    "Electronic organ": ["harmonium"],
    "Hammond organ": ["harmonium"],
}

_TOPK = 8
_IDENTIFY_THRESHOLD = 0.15   # AST logits are multi-label sigmoid, not softmax
_MODEL_ID = "MIT/ast-finetuned-audioset-10-10-0.4593"
_AST_SR = 16000

_model = None
_feature_extractor = None
_id2label = None
_load_error = None


def _lazy_load():
    """Load AST once, process-wide. Returns True if the real model is usable."""
    global _model, _feature_extractor, _id2label, _load_error
    if _model is not None or _load_error is not None:
        return _model is not None
    try:
        import torch
        from transformers import ASTFeatureExtractor, ASTForAudioClassification
        _feature_extractor = ASTFeatureExtractor.from_pretrained(_MODEL_ID)
        _model = ASTForAudioClassification.from_pretrained(_MODEL_ID)
        _model.eval()
        _id2label = _model.config.id2label
        return True
    except Exception as e:
        _load_error = str(e)
        _model = None
        return False


def is_available() -> bool:
    return _lazy_load()


def _resample(y: np.ndarray, sr: int) -> np.ndarray:
    if sr == _AST_SR:
        return y.astype(np.float32)
    import librosa
    return librosa.resample(y.astype(np.float32), orig_sr=sr, target_sr=_AST_SR)


_WINDOW_SEC = 10.0     # AST was trained on ~10s AudioSet clips
_MAX_WINDOWS = 6        # cap compute on very long stems (full songs)


def _run_ast_window(y16k: np.ndarray):
    """One <=10s window through AST. Returns (probs[527], pooled_embedding)."""
    import torch
    inputs = _feature_extractor(y16k, sampling_rate=_AST_SR, return_tensors="pt")
    with torch.no_grad():
        out = _model(**inputs, output_hidden_states=True)
        probs = torch.sigmoid(out.logits)[0].numpy()
        h = out.hidden_states[-1][0]              # [seq, hidden]
        embed = h.mean(dim=0).numpy().astype(np.float32)
    return probs, embed


def _run_ast(y16k: np.ndarray):
    """
    Full-clip tagging. AST's feature extractor silently truncates/pads to
    a fixed ~10.24s window — feeding it a full song would judge the whole
    track on its first 10 seconds only. So for anything longer than one
    window, sample up to _MAX_WINDOWS evenly-spaced 10s windows across the
    full duration and average — a mean instrument profile over the whole
    stem, not just its intro.

    Returns (probs: np.ndarray[527] averaged, pooled_embedding averaged).
    """
    win = int(_WINDOW_SEC * _AST_SR)
    n = len(y16k)
    if n <= win:
        return _run_ast_window(y16k)

    n_windows = min(_MAX_WINDOWS, max(1, n // win))
    starts = np.linspace(0, n - win, n_windows).astype(int)
    probs_acc, embed_acc = [], []
    for s in starts:
        p, e = _run_ast_window(y16k[s:s + win])
        probs_acc.append(p)
        embed_acc.append(e)
    return np.mean(probs_acc, axis=0), np.mean(embed_acc, axis=0).astype(np.float32)


class RefLibrary:
    """
    Few-shot reference clips: instrument_refs/<name>/*.wav
    Embeddings are cached next to the clip as <clip>.npy so re-tagging
    doesn't recompute them every time.
    """

    def __init__(self, refs_dir: str = REFS_DIR):
        self.refs_dir = refs_dir
        os.makedirs(refs_dir, exist_ok=True)

    def available_names(self):
        """Instruments that actually have >=1 reference clip right now."""
        if not os.path.isdir(self.refs_dir):
            return []
        names = []
        for name in sorted(os.listdir(self.refs_dir)):
            d = os.path.join(self.refs_dir, name)
            if os.path.isdir(d) and glob.glob(os.path.join(d, "*.wav")):
                names.append(name)
        return names

    MIN_REF_SECONDS = 3.0
    # AST's feature extractor pads/truncates every clip to a fixed ~10.24s
    # window. A one-shot sample (a single tabla stroke, a single sitar
    # pluck) is mostly silence once padded to that window, so its
    # embedding is dominated by padding, not timbre — verified empirically
    # here: seeding from 0.4-2s one-shot samples produced a 0.74 cosine
    # "match" between a completely unrelated drums stem and "sitar". A
    # reference clip must contain several real seconds of the instrument
    # actually playing before it is trustworthy for few-shot matching.
    def add_clip(self, name: str, src_wav_path: str):
        """Teach the system: copy a clean, long-enough solo clip in as a
        reference. Raises ValueError for anything under MIN_REF_SECONDS —
        a short one-shot sample must not silently become a bad reference."""
        import shutil
        import soundfile as sf
        info = sf.info(src_wav_path)
        if info.duration < self.MIN_REF_SECONDS:
            raise ValueError(
                f"{src_wav_path} is only {info.duration:.1f}s — need at least "
                f"{self.MIN_REF_SECONDS}s of the instrument actually playing "
                f"for a usable reference (short one-shots give unreliable matches)")
        d = os.path.join(self.refs_dir, name)
        os.makedirs(d, exist_ok=True)
        uid = hashlib.md5(src_wav_path.encode()).hexdigest()[:8]
        dst = os.path.join(d, f"{uid}.wav")
        shutil.copyfile(src_wav_path, dst)
        return dst

    def _embedding_for(self, wav_path: str) -> np.ndarray | None:
        cache = wav_path + ".embed.npy"
        if os.path.exists(cache):
            return np.load(cache)
        if not _lazy_load():
            return None
        import soundfile as sf
        try:
            y, sr = sf.read(wav_path, dtype="float32", always_2d=False)
            if y.ndim > 1:
                y = y.mean(axis=1)
            y16k = _resample(y, sr)
            _, embed = _run_ast(y16k)
            np.save(cache, embed)
            return embed
        except Exception:
            return None

    def match(self, query_embed: np.ndarray, top_k: int = 3):
        """Cosine similarity of query_embed against every reference clip's
        embedding, aggregated per instrument name (max similarity wins).
        Returns [] honestly if there are no reference clips at all yet."""
        results = {}
        for name in self.available_names():
            d = os.path.join(self.refs_dir, name)
            best = -1.0
            for wav in glob.glob(os.path.join(d, "*.wav")):
                emb = self._embedding_for(wav)
                if emb is None:
                    continue
                denom = (np.linalg.norm(query_embed) * np.linalg.norm(emb)) + 1e-9
                sim = float(np.dot(query_embed, emb) / denom)
                best = max(best, sim)
            if best > -1.0:
                results[name] = round(best, 3)
        ranked = sorted(results.items(), key=lambda kv: -kv[1])
        return ranked[:top_k]


_ref_lib = RefLibrary()


def tag_stem(audio: np.ndarray, sr: int) -> dict:
    """
    The single entry point both engines should call after separating a
    stem. Returns a fully honest tag record — never a bare guess.

    {
      "identified": "sitar" | None,          # Tier 1, only if AST is confident
      "identified_confidence": 0.0-1.0 | None,
      "family_candidates": ["sarangi", ...], # Tier 2, may be []
      "family_label": "Bowed string instrument" | None,
      "few_shot_match": {"name": "dhol", "score": 0.82} | None,  # Tier 3
      "top_audioset": [["Sitar", 0.83], ...],  # raw evidence, always shown
      "method": "ast" | "unavailable"
    }
    """
    out = {
        "identified": None, "identified_confidence": None,
        "family_candidates": [], "family_label": None,
        "few_shot_match": None, "top_audioset": [], "method": "unavailable",
    }
    if not _lazy_load():
        out["error"] = _load_error or "AST model not available"
        return out

    y16k = _resample(audio, sr)
    probs, embed = _run_ast(y16k)
    order = np.argsort(-probs)[:_TOPK]
    top = [(_id2label[int(i)], round(float(probs[i]), 3)) for i in order]
    out["top_audioset"] = top
    out["method"] = "ast"

    top_label, top_score = top[0]
    if top_label in _EXACT_MATCH and top_score >= _IDENTIFY_THRESHOLD:
        out["identified"] = _EXACT_MATCH[top_label]
        out["identified_confidence"] = top_score
    else:
        for label, score in top:
            if label in _FAMILY_CANDIDATES and score >= _IDENTIFY_THRESHOLD:
                out["family_candidates"] = _FAMILY_CANDIDATES[label]
                out["family_label"] = label
                break

    match = _ref_lib.match(embed, top_k=1)
    if match:
        out["few_shot_match"] = {"name": match[0][0], "score": match[0][1]}

    return out


def teach(name: str, wav_path: str):
    """Public helper the GUI's 'Teach instrument' button should call."""
    if name not in TARGET_INSTRUMENTS:
        TARGET_INSTRUMENTS.append(name)
    return _ref_lib.add_clip(name, wav_path)


def reference_status() -> dict:
    """Which target instruments have real reference clips vs none yet —
    for the GUI/report to show an honest coverage picture."""
    have = set(_ref_lib.available_names())
    return {name: (name in have) for name in TARGET_INSTRUMENTS}
