"""
amrit_analyzer.py — Amrit Studio Music Intelligence Engine
══════════════════════════════════════════════════════════
ਇਹ system ਕਰਦਾ ਹੈ:

  1. INSTRUMENT DETECTION  — tabla vs dhol vs sitar vs bass...
  2. SWAR DETECTION        — Sa Re Ga Ma Pa Dha Ni Sa
  3. RAAG IDENTIFICATION   — Yaman, Bhairavi, Bhairav, Kafi...
  4. TAAL DETECTION        — Teentaal, Keharwa, Rupak, Dadra...
  5. OCTAVE / SAPTAK       — Mandra / Madhya / Taar saptak
  6. PITCH / SHRUTI        — Hz level, cents from Sa
  7. CLONE ENGINE          — librosa + Spleeter/Demucs both

INSTALL:
  pip install librosa numpy scipy sounddevice pyaudio
  pip install spleeter          (AI source separation)
  pip install demucs            (better AI separation)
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

import os, time, warnings
import numpy as np

warnings.filterwarnings("ignore")

# ── Optional imports ────────────────────────────────────────────
try:
    import librosa
    import librosa.display
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False
    print("[Analyzer] pip install librosa")

try:
    import pyaudio
    PYAUDIO_OK = True
except ImportError:
    PYAUDIO_OK = False

try:
    import sounddevice as sd
    SD_OK = True
except ImportError:
    SD_OK = False

SR = 44100   # sample rate


# ═══════════════════════════════════════════════════════════════
#  INDIAN MUSIC THEORY — Sa Re Ga Ma Pa Dha Ni
# ═══════════════════════════════════════════════════════════════

# Indian swar names (both Punjabi + Hindi)
SWARS = {
    0:  {"short":"Sa", "full":"ਸਾ (Sa)",    "hindi":"सा", "western":"C"},
    1:  {"short":"re", "full":"ਕੋਮਲ ਰੇ",   "hindi":"रे॒", "western":"C#/Db"},
    2:  {"short":"Re", "full":"ਰੇ (Re)",    "hindi":"रे",  "western":"D"},
    3:  {"short":"ga", "full":"ਕੋਮਲ ਗਾ",   "hindi":"ग॒",  "western":"D#/Eb"},
    4:  {"short":"Ga", "full":"ਗਾ (Ga)",    "hindi":"ग",   "western":"E"},
    5:  {"short":"Ma", "full":"ਮਾ (Ma)",    "hindi":"म",   "western":"F"},
    6:  {"short":"ma", "full":"ਤੀਵਰ ਮਾ",   "hindi":"म॑",  "western":"F#/Gb"},
    7:  {"short":"Pa", "full":"ਪਾ (Pa)",    "hindi":"प",   "western":"G"},
    8:  {"short":"dha","full":"ਕੋਮਲ ਧਾ",   "hindi":"ध॒",  "western":"G#/Ab"},
    9:  {"short":"Dha","full":"ਧਾ (Dha)",   "hindi":"ध",   "western":"A"},
    10: {"short":"ni", "full":"ਕੋਮਲ ਨਿ",   "hindi":"नि॒", "western":"A#/Bb"},
    11: {"short":"Ni", "full":"ਨਿ (Ni)",    "hindi":"नि",  "western":"B"},
}

# Saptak (octave) names
SAPTAK = {
    -2: "ਅਤਿ ਮੰਦਰ",
    -1: "ਮੰਦਰ (Mandra) — ਹੇਠਾਂ",
     0: "ਮੱਧ (Madhya) — ਵਿੱਚਕਾਰ",
     1: "ਤਾਰ (Taar) — ਉੱਚਾ",
     2: "ਅਤਿ ਤਾਰ",
}

# Sa frequency mapping (common tanpura tunings)
SA_FREQUENCIES = {
    "C":  261.63, "C#": 277.18, "D":  293.66, "D#": 311.13,
    "E":  329.63, "F":  349.23, "F#": 369.99, "G":  392.00,
    "G#": 415.30, "A":  440.00, "A#": 466.16, "B":  493.88,
}

# ── RAAG DEFINITIONS ────────────────────────────────────────────
# Each raag defined by its swar set (0-11 semitones from Sa)
RAAGS = {
    "Yaman":      {"swars":[0,2,4,6,7,9,11], "time":"Ratri","mood":"ਸ਼ਾਂਤ/ਮਧੁਰ"},
    "Bhairavi":   {"swars":[0,1,3,5,7,8,10], "time":"Prabhat","mood":"ਕਰੁਣਾ/ਭਗਤੀ"},
    "Bhairav":    {"swars":[0,1,4,5,7,8,11], "time":"Prabhat","mood":"ਗੰਭੀਰ/ਸ਼ਾਂਤ"},
    "Kafi":       {"swars":[0,2,3,5,7,9,10], "time":"Ratri","mood":"ਰੋਮਾਂਟਿਕ/ਫੱਕਰੀ"},
    "Khamaj":     {"swars":[0,2,4,5,7,9,10,11], "time":"Ratri","mood":"ਸ਼ਿੰਗਾਰ"},  # ਦੋਵੇਂ ਨੀ
    "Bilawal":    {"swars":[0,2,4,5,7,9,11], "time":"Prabhat","mood":"ਖੁਸ਼ੀ"},
    "Kalyan":     {"swars":[0,2,4,6,7,9,11], "time":"Ratri","mood":"ਭਗਤੀ"},
    "Asavari":    {"swars":[0,2,3,5,7,8,10], "time":"Prabhat","mood":"ਵਿਰਾਗ"},
    "Marwa":      {"swars":[0,1,4,6,9,11],   "time":"Sandhya","mood":"ਗੰਭੀਰ"},  # Pa ਵਰਜਿਤ
    "Purvi":      {"swars":[0,1,4,6,7,8,11], "time":"Sandhya","mood":"ਸ਼ਾਂਤ/ਗੰਭੀਰ"},
    "Todi":       {"swars":[0,1,3,6,7,8,11], "time":"Prabhat","mood":"ਕਰੁਣਾ"},
    "Darbari":    {"swars":[0,2,3,5,7,8,10], "time":"Ratri","mood":"ਗੰਭੀਰ/ਸ਼ਾਂਤ"},
    "Des":        {"swars":[0,2,4,5,7,9,10], "time":"Ratri","mood":"ਦੇਸ਼ ਭਗਤੀ"},
    "Bhupali":    {"swars":[0,2,4,7,9],       "time":"Sandhya","mood":"ਸ਼ਾਂਤ"},
    "Durga":      {"swars":[0,2,5,7,9],       "time":"Ratri","mood":"ਖੁਸ਼ੀ"},
}

# ── TAAL DEFINITIONS (accurate matras, vibhag, authentic bols) ───
TAALS = {
    "Tisra": {
        "beats":3, "vibhag":[3],
        "bols":["Dha","Dhin","Na"],
        "pattern":[1,0,0],
    },
    "Kaharwa4": {
        "beats":4, "vibhag":[2,2],
        "bols":["Dha","Dhin","Na","Tin"],
        "pattern":[1,0,1,0],
    },
    "ArdhaJhaptaal": {
        "beats":5, "vibhag":[2,3],
        "bols":["Dhin","Na","Dhin","Dhin","Na"],
        "pattern":[1,0,1,0,0],
    },
    "Dadra": {
        "beats":6, "vibhag":[3,3],
        "bols":["Dha","Dhin","Na","Dha","Tin","Na"],
        "pattern":[1,0,0,1,0,0],
    },
    "Rupak": {
        "beats":7, "vibhag":[3,2,2],
        "bols":["Tin","Tin","Na","Dhin","Na","Dhin","Na"],
        "pattern":[1,0,0,1,0,1,0],
    },
    "Tivra": {
        "beats":7, "vibhag":[3,2,2],
        "bols":["Dha","Dhin","Ta","Te","Ke","Ge","Na"],
        "pattern":[1,0,0,1,0,1,0],
    },
    "Keharwa": {
        "beats":8, "vibhag":[4,4],
        "bols":["Dha","Ge","Na","Ti","Na","Ke","Dhin","Na"],
        "pattern":[1,0,0,0,1,0,0,0],
    },
    "Bhajani": {
        "beats":8, "vibhag":[4,4],
        "bols":["Dhin","Na","DhinDhin","Na","Tin","Na","TinTin","Na"],
        "pattern":[1,0,1,0,1,0,1,0],
    },
    "Bhangra8": {
        "beats":8, "vibhag":[2,2,2,2],
        "bols":["Dha","Ge","Dha","Dha","Ge","Dha","Ge","Ge"],
        "pattern":[1,0,1,1,0,1,0,0],
    },
    "Matta": {
        "beats":9, "vibhag":[2,2,2,3],
        "bols":["Dha","Ge","Dhin","Na","Te","Te","Dhin","Na","Na"],
        "pattern":[1,0,1,0,1,0,1,0,0],
    },
    "Jhaptaal": {
        "beats":10, "vibhag":[2,3,2,3],
        "bols":["Dhin","Na","Dhin","Dhin","Na","Tin","Na","Dhin","Dhin","Na"],
        "pattern":[1,0,1,0,0,1,0,1,0,0],
    },
    "Sultaal": {
        "beats":10, "vibhag":[2,2,2,2,2],
        "bols":["Dha","Dha","Dhin","Ta","Ke","Dha","Te","Ke","Ge","Na"],
        "pattern":[1,0,1,0,1,0,1,0,1,0],
    },
    "Ektaal": {
        "beats":12, "vibhag":[2,2,2,2,2,2],
        "bols":["Dhin","Dhin","DhaGe","Tirkit","Tun","Na","Ke","Ta","DhaGe","Tirkit","Dhin","Na"],
        "pattern":[1,0,1,0,1,0,1,0,1,0,1,0],
    },
    "Chautaal": {
        "beats":12, "vibhag":[2,2,2,2,2,2],
        "bols":["Dha","Dha","Dhin","Ta","Ke","Dha","Dhin","Ta","Te","Ke","Ge","Na"],
        "pattern":[1,0,1,0,1,0,1,0,1,0,1,0],
    },
    "Deepchandi": {
        "beats":14, "vibhag":[3,4,3,4],
        "bols":["Dha","Dhin","-","Dha","Dha","Tin","-","Ta","Tin","-","Dha","Dha","Dhin","-"],
        "pattern":[1,0,0,1,0,0,0,1,0,0,1,0,0,0],
    },
    "Dhamar": {
        "beats":14, "vibhag":[5,2,3,4],
        "bols":["Ke","Dhin","Te","Dhin","Te","Dha","-","Ge","Ti","Te","Ti","Te","Ta","-"],
        "pattern":[1,0,0,0,0,1,0,1,0,0,1,0,0,0],
    },
    "Teentaal": {
        "beats":16, "vibhag":[4,4,4,4],
        "bols":["Dha","Dhin","Dhin","Dha","Dha","Dhin","Dhin","Dha",
                "Dha","Tin","Tin","Ta","Ta","Dhin","Dhin","Dha"],
        "pattern":[1,0,0,0,1,0,0,0,1,0,0,0,1,0,0,0],
    },
    "Punjabi": {
        "beats":16, "vibhag":[4,4,4,4],
        "bols":["Dha","Dhin","-","Dha","Dha","Dhin","-","Dha",
                "Dha","Tin","-","Ta","Ta","Dhin","-","Dha"],
        "pattern":[1,0,0,0,1,0,0,0,1,0,0,0,1,0,0,0],
    },
    "Tilwada": {
        "beats":16, "vibhag":[4,4,4,4],
        "bols":["Dha","Tirkit","Dhin","Dhin","Dha","Dha","Tin","Tin",
                "Ta","Tirkit","Dhin","Dhin","Dha","Dha","Dhin","Dhin"],
        "pattern":[1,0,0,0,1,0,0,0,1,0,0,0,1,0,0,0],
    },
}

# ── INSTRUMENT FINGERPRINTS ──────────────────────────────────────
# Each instrument has unique spectral signature
INSTRUMENT_PROFILES = {
    "tabla_dayan": {
        "freq_range": (200, 800),
        "spectral_centroid": (350, 650),
        "attack_ms": (2, 15),
        "decay_ms": (80, 400),
        "has_pitch_drop": True,
        "harmonic_ratio": (0.6, 0.9),
        "keywords": ["tabla","dayan","tin","na","re"],
    },
    "tabla_bayan": {
        "freq_range": (80, 300),
        "spectral_centroid": (100, 250),
        "attack_ms": (3, 20),
        "decay_ms": (100, 500),
        "has_pitch_drop": True,
        "harmonic_ratio": (0.5, 0.85),
        "keywords": ["tabla","bayan","ge","ka"],
    },
    "dhol": {
        "freq_range": (60, 400),
        "spectral_centroid": (80, 200),
        "attack_ms": (1, 8),
        "decay_ms": (60, 300),
        "has_pitch_drop": True,
        "harmonic_ratio": (0.3, 0.6),
        "keywords": ["dhol","dhad","chanti"],
    },
    "dholki": {
        "freq_range": (100, 500),
        "spectral_centroid": (150, 350),
        "attack_ms": (2, 10),
        "decay_ms": (50, 200),
        "has_pitch_drop": True,
        "harmonic_ratio": (0.4, 0.7),
        "keywords": ["dholki"],
    },
    "sitar": {
        "freq_range": (150, 3000),
        "spectral_centroid": (600, 1800),
        "attack_ms": (5, 30),
        "decay_ms": (300, 2000),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.7, 0.95),
        "keywords": ["sitar"],
    },
    "tanpura": {
        "freq_range": (65, 600),
        "spectral_centroid": (130, 400),
        "attack_ms": (10, 50),
        "decay_ms": (1000, 5000),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.8, 0.98),
        "keywords": ["tanpura","tambura"],
    },
    "sarangi": {
        "freq_range": (150, 2500),
        "spectral_centroid": (500, 1500),
        "attack_ms": (10, 40),
        "decay_ms": (200, 1500),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.75, 0.95),
        "keywords": ["sarangi"],
    },
    "bansuri": {
        "freq_range": (250, 2000),
        "spectral_centroid": (400, 1200),
        "attack_ms": (15, 60),
        "decay_ms": (200, 1500),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.85, 0.99),
        "keywords": ["bansuri","flute"],
    },
    "harmonium": {
        "freq_range": (130, 2000),
        "spectral_centroid": (350, 900),
        "attack_ms": (5, 30),
        "decay_ms": (500, 3000),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.82, 0.97),
        "keywords": ["harmonium"],
    },
    "bass_guitar": {
        "freq_range": (40, 350),
        "spectral_centroid": (60, 250),
        "attack_ms": (5, 25),
        "decay_ms": (200, 1500),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.65, 0.90),
        "keywords": ["bass"],
    },
    "kick_drum": {
        "freq_range": (40, 150),
        "spectral_centroid": (60, 120),
        "attack_ms": (1, 5),
        "decay_ms": (50, 200),
        "has_pitch_drop": True,
        "harmonic_ratio": (0.1, 0.4),
        "keywords": ["kick","bass drum"],
    },
    "snare": {
        "freq_range": (150, 8000),
        "spectral_centroid": (1000, 4000),
        "attack_ms": (1, 5),
        "decay_ms": (30, 150),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.05, 0.35),
        "keywords": ["snare"],
    },
    "hihat": {
        "freq_range": (5000, 18000),
        "spectral_centroid": (7000, 14000),
        "attack_ms": (1, 3),
        "decay_ms": (10, 80),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.0, 0.15),
        "keywords": ["hihat","hi-hat"],
    },
    "vocals": {
        "freq_range": (80, 1200),
        "spectral_centroid": (300, 900),
        "attack_ms": (20, 100),
        "decay_ms": (100, 2000),
        "has_pitch_drop": False,
        "harmonic_ratio": (0.70, 0.95),
        "keywords": ["vocal","voice","aawaaz"],
    },
}


# ═══════════════════════════════════════════════════════════════
#  CORE ANALYZER CLASS
# ═══════════════════════════════════════════════════════════════

class AmritAnalyzer:
    """
    ਮੁੱਖ analyzer — ਆਵਾਜ਼ ਸੁਣੇ, ਸਭ ਕੁਝ ਪਛਾਣੇ।
    """

    def __init__(self, sa_note="C", sa_freq=None):
        """
        sa_note: ਤੁਹਾਡੇ ਸਾਜ਼ ਦਾ Sa ਕਿਹੜੇ note ਤੇ ਹੈ (C, D, G# etc.)
        sa_freq: ਜਾਂ ਸਿੱਧਾ Hz ਦਿਓ
        """
        self.sa_freq = sa_freq or SA_FREQUENCIES.get(sa_note, 261.63)
        self.sa_note = sa_note
        self._profile_cache = {}

    # ──────────────────────────────────────────────────────────
    #  1. FULL ANALYSIS — ਇੱਕੋ call ਵਿੱਚ ਸਭ ਕੁਝ
    # ──────────────────────────────────────────────────────────
    def analyze(self, audio, sr=SR):
        """
        audio: numpy float32 array
        Returns complete analysis dict.
        """
        if not LIBROSA_OK:
            return {"error": "pip install librosa"}

        result = {
            "duration_sec": len(audio) / sr,
            "sa_note": self.sa_note,
            "sa_freq_hz": self.sa_freq,
        }

        try:
            # Auto-detect exact sub-semitone Sa when sa_note == "auto"
            if self.sa_note == "auto":
                try:
                    import sur_taal_map as _stm
                    sa_info = _stm.detect_tonic_multipitch(audio, sr)
                    if sa_info.get("sa_hz"):
                        self.sa_freq = float(sa_info["sa_hz"])
                        result["sa_freq_hz"] = self.sa_freq
                        result["sa_note"] = sa_info.get("note_full", sa_info.get("note", "C"))
                        result["sa_cents"] = sa_info.get("cents", 0.0)
                        result["sa_detected"] = sa_info
                except Exception:
                    pass
            result["pitch"]       = self.detect_pitch(audio, sr)
            result["swars"]       = self.detect_swars(audio, sr)
            result["saptak"]      = self.detect_saptak(audio, sr)
            # ਰਾਗ v3 (ਚਲਣ ਅਧਾਰਿਤ: ਵਾਦੀ + ਆਰੋਹ/ਅਵਰੋਹ + ਪਕੜ) → ਨਾ ਚੱਲੇ ਤਾਂ v2 Jaccard
            try:
                from raag_engine import identify as _raag_v3
                r3 = _raag_v3(audio, sr,
                              sa_hz=None if self.sa_note == "auto" else self.sa_freq)
                r3["v2_jaccard"] = self.identify_raag(result["swars"]).get("top")
                result["raag"] = r3
            except Exception as _e:
                result["raag"] = self.identify_raag(result["swars"])
                result["raag"]["note"] = f"v2 (Jaccard) — v3 ਨਹੀਂ ਚੱਲਿਆ: {_e}"
            result["taal"]        = self.detect_taal(audio, sr)
            result["instruments"] = self.detect_instruments(audio, sr)
            result["bpm"]         = result["taal"].get("bpm", 90)
            result["pattern_32"]  = self.extract_pattern_32(audio, sr, result["bpm"])
            result["energy"]      = self.analyze_energy(audio, sr)
        except Exception as e:
            result["error"] = str(e)

        return result

    # ──────────────────────────────────────────────────────────
    #  2. PITCH DETECTION — Hz → note → swar → shruti
    # ──────────────────────────────────────────────────────────
    def detect_pitch(self, audio, sr=SR):
        """
        Detect fundamental pitch using YIN algorithm via librosa.
        Returns: {hz, note, swar, cents_from_sa, octave}
        """
        # Use pyin for more accurate pitch
        try:
            f0, voiced_flag, voiced_probs = librosa.pyin(
                audio,
                fmin=librosa.note_to_hz("C2"),
                fmax=librosa.note_to_hz("C7"),
                sr=sr,
                frame_length=2048,
            )
            # Filter voiced frames
            voiced = f0[voiced_flag]
            if len(voiced) == 0:
                return {"hz": 0, "note": "—", "swar": "—", "cents": 0, "octave": 0}

            median_f0 = float(np.nanmedian(voiced))
        except:
            # Fallback: autocorrelation
            median_f0 = self._autocorr_pitch(audio, sr)

        if median_f0 <= 0:
            return {"hz": 0, "note": "—", "swar": "—", "cents": 0, "octave": 0}

        # Convert Hz to MIDI note
        midi = librosa.hz_to_midi(median_f0)
        note = librosa.midi_to_note(int(round(midi)))

        # Semitone distance from Sa
        sa_midi  = librosa.hz_to_midi(self.sa_freq)
        dist     = midi - sa_midi
        semitone = int(round(dist)) % 12
        octave   = int(dist // 12)

        # Cents deviation from nearest swar
        nearest_semi = round(dist) % 12
        cents = (dist - round(dist)) * 100

        swar_info = SWARS.get(semitone, SWARS[0])
        saptak    = SAPTAK.get(octave, f"Octave {octave}")

        return {
            "hz":        round(median_f0, 2),
            "note":      note,
            "swar":      swar_info["short"],
            "swar_full": swar_info["full"],
            "swar_hindi":swar_info["hindi"],
            "cents_from_sa": round(cents, 1),
            "semitone":  semitone,
            "octave":    octave,
            "saptak":    saptak,
        }

    def _autocorr_pitch(self, audio, sr):
        """Fallback pitch detection via autocorrelation."""
        corr = np.correlate(audio, audio, mode='full')
        corr = corr[len(corr)//2:]
        d = np.diff(corr)
        start = np.where(d > 0)[0]
        if len(start) == 0: return 0
        peak = start[0] + np.argmax(corr[start[0]:start[0]+int(sr/100)])
        if peak == 0: return 0
        return sr / peak

    # ──────────────────────────────────────────────────────────
    #  3. SWAR DETECTION — ਕਿਹੜੇ ਕਿਹੜੇ ਸਵਰ ਹਨ
    # ──────────────────────────────────────────────────────────
    def detect_swars(self, audio, sr=SR):
        """
        Detect all swars (notes) present in audio.
        Returns: list of dicts with swar info + strength
        """
        # Chroma features — 12 pitch classes
        chroma = librosa.feature.chroma_cqt(y=audio, sr=sr, bins_per_octave=36)
        chroma_mean = np.mean(chroma, axis=1)  # average over time

        # Rotate to make Sa = index 0
        sa_idx = librosa.note_to_midi(self.sa_note + "4") % 12
        chroma_rotated = np.roll(chroma_mean, -sa_idx)

        # Find active swars (above threshold)
        threshold = np.max(chroma_rotated) * 0.25
        active_swars = []

        for i, strength in enumerate(chroma_rotated):
            if strength > threshold:
                info = SWARS[i].copy()
                info["strength"]   = round(float(strength), 3)
                info["semitone"]   = i
                info["active"]     = True
                active_swars.append(info)

        # Sort by strength
        active_swars.sort(key=lambda x: -x["strength"])

        return {
            "active":    active_swars,
            "chroma":    chroma_rotated.tolist(),
            "sa_index":  sa_idx,
            "count":     len(active_swars),
        }

    # ──────────────────────────────────────────────────────────
    #  4. SAPTAK (OCTAVE) DETECTION
    # ──────────────────────────────────────────────────────────
    def detect_saptak(self, audio, sr=SR):
        """
        Detect which saptak (octave range) the audio is in.
        Returns: {dominant_saptak, range_hz, mandra_pct, madhya_pct, taar_pct}
        """
        # Spectral analysis
        stft  = np.abs(librosa.stft(audio))
        freqs = librosa.fft_frequencies(sr=sr)

        # Energy in each saptak band
        mandra_mask = (freqs >= 65) & (freqs < 262)    # Mandra: C2–C4
        madhya_mask = (freqs >= 262) & (freqs < 1047)   # Madhya: C4–C6
        taar_mask   = (freqs >= 1047) & (freqs < 4186)  # Taar: C6–C8

        mandra_e = float(np.mean(stft[mandra_mask]))
        madhya_e = float(np.mean(stft[madhya_mask]))
        taar_e   = float(np.mean(stft[taar_mask]))
        total    = mandra_e + madhya_e + taar_e + 1e-9

        dominant = max(
            [("ਮੰਦਰ (Mandra)", mandra_e),
             ("ਮੱਧ (Madhya)",  madhya_e),
             ("ਤਾਰ (Taar)",    taar_e)],
            key=lambda x: x[1]
        )[0]

        return {
            "dominant":    dominant,
            "mandra_pct":  round(mandra_e/total*100, 1),
            "madhya_pct":  round(madhya_e/total*100, 1),
            "taar_pct":    round(taar_e/total*100, 1),
        }

    # ──────────────────────────────────────────────────────────
    #  5. RAAG IDENTIFICATION
    # ──────────────────────────────────────────────────────────
    def identify_raag(self, swars_result):
        """
        Match detected swars to known raags.
        Returns: top 3 raag matches with confidence scores.
        """
        if not swars_result or "active" not in swars_result:
            return {"top": "Unknown", "matches": []}

        detected_semitones = set(s["semitone"] for s in swars_result["active"])

        scores = []
        for raag_name, raag_info in RAAGS.items():
            raag_swars = set(raag_info["swars"])

            # Intersection / Union (Jaccard similarity)
            intersection = len(detected_semitones & raag_swars)
            union        = len(detected_semitones | raag_swars)
            jaccard      = intersection / union if union > 0 else 0

            # Bonus: penalize wrong swars
            wrong = len(detected_semitones - raag_swars)
            score = jaccard - (wrong * 0.05)

            scores.append({
                "raag":       raag_name,
                "score":      round(max(0, score), 3),
                "confidence": f"{round(max(0,score)*100)}%",
                "time":       raag_info["time"],
                "mood":       raag_info["mood"],
                "swars":      [SWARS[s]["short"] for s in raag_info["swars"]],
            })

        scores.sort(key=lambda x: -x["score"])
        top3 = scores[:3]

        return {
            "top":         top3[0]["raag"] if top3 else "Unknown",
            "confidence":  top3[0]["confidence"] if top3 else "0%",
            "time":        top3[0].get("time","") if top3 else "",
            "mood":        top3[0].get("mood","") if top3 else "",
            "top3":        top3,
        }

    # ──────────────────────────────────────────────────────────
    #  6. TAAL DETECTION
    # ──────────────────────────────────────────────────────────
    def detect_taal(self, audio, sr=SR):
        """
        Detect taal (rhythmic cycle), matras/min (laya) and Sam via multi-band Indian percussion flux.
        Returns: {taal, bpm, mpm, laya, beats, sam_times, confidence, pattern, ...}
        """
        try:
            import sur_taal_map as _stm
            mb = _stm.detect_taal_multiband(audio, sr)
            best_taal = mb.get("taal", "Unknown")
            taal_meta = TAALS.get(best_taal, {})
            perc_ratio = float(mb.get("percussive_ratio", 0.0))
            conf_f = float(mb.get("confidence", 0.0))
            uncertain = (best_taal in ("Unknown", "No rhythm / Alaap")
                         or perc_ratio < 0.06 or conf_f < 0.25)
            return {
                "uncertain":  uncertain,
                "perc_ratio": round(perc_ratio, 3),
                "bayan_ratio": mb.get("bayan_ratio", 0.0),
                "note":       ("⚠ ਤਾਲ ਪੱਕੀ ਨਹੀਂ — ਥਾਪ ਬਹੁਤ ਘੱਟ ਹੈ ਜਾਂ ਮੇਲ ਕਮਜ਼ੋਰ; "
                               "ਤਬਲਾ/ਢੋਲ ਵਾਲਾ ਹਿੱਸਾ ਦਿਓ") if uncertain else "",
                "taal":       best_taal,
                "bpm":        mb.get("bpm", 0.0),
                "mpm":        mb.get("mpm", 0.0),
                "laya":       mb.get("laya", ""),
                "beats":      mb.get("matras", taal_meta.get("beats", 0)),
                "bols":       taal_meta.get("bols", []),
                "sam_times":  mb.get("sam_times", []),
                "pattern":    mb.get("pattern", taal_meta.get("pattern", [])),
                "confidence": round(conf_f * 100),
                "all_scores": {x["taal"]: round(x["score"] * 100) for x in mb.get("top3", [])},
                "method":     "multiband_bayan_sam",
            }
        except Exception:
            pass
        # Fallback: original librosa onset detector
        onset_frames = librosa.onset.onset_detect(
            y=audio, sr=sr,
            wait=1, pre_avg=3, post_avg=3, pre_max=3, post_max=3
        )
        onset_times = librosa.frames_to_time(onset_frames, sr=sr)

        # Step 2: BPM via tempo estimation
        tempo, beats = librosa.beat.beat_track(y=audio, sr=sr)
        bpm = float(np.atleast_1d(tempo)[0])
        bpm = max(40, min(240, bpm))

        # Step 3: Inter-onset intervals
        if len(onset_times) >= 4:
            ioi = np.diff(onset_times)
            median_ioi = np.median(ioi[ioi > 0.05])  # filter noise
        else:
            median_ioi = 60.0 / bpm

        # Step 4: Match to known taals
        beat_period = 60.0 / bpm
        taal_scores = {}

        for taal_name, taal_info in TAALS.items():
            n_beats = taal_info["beats"]
            cycle_dur = beat_period * n_beats

            # Score based on onset regularity matching taal structure
            score = 0
            pat = taal_info["pattern"]
            if len(onset_times) > 0:
                for ot in onset_times[:32]:
                    phase = (ot % cycle_dur) / cycle_dur
                    step  = int(phase * n_beats)
                    if step < len(pat) and pat[step] == 1:
                        score += 1

            taal_scores[taal_name] = score / max(len(onset_times), 1)

        best_taal = max(taal_scores, key=taal_scores.get)
        confidence = taal_scores[best_taal]

        # ਇਮਾਨਦਾਰੀ ਗੇਟ: ਥਾਪ (percussive) ਊਰਜਾ ਬਹੁਤ ਘੱਟ ਜਾਂ ਭਰੋਸਾ ਘੱਟ → ਤਾਲ ਨਾ ਦੱਸੋ
        try:
            _h, _p = librosa.effects.hpss(audio[: sr * 60])
            perc_ratio = float(np.sqrt(np.mean(_p ** 2)) /
                               (np.sqrt(np.mean(_h ** 2)) + np.sqrt(np.mean(_p ** 2)) + 1e-9))
        except Exception:
            perc_ratio = 0.5
        uncertain = perc_ratio < 0.04 or confidence < 0.4   # ਤਬਲਾ ਸੁਰੀਲਾ ਹੈ — perc_ratio ਘੱਟ ਆਉਂਦਾ

        return {
            "uncertain":  uncertain,
            "perc_ratio": round(perc_ratio, 2),
            "note":       ("⚠ ਤਾਲ ਪੱਕੀ ਨਹੀਂ — ਥਾਪ ਬਹੁਤ ਘੱਟ ਹੈ ਜਾਂ ਮੇਲ ਕਮਜ਼ੋਰ; "
                           "ਤਬਲਾ/ਢੋਲ ਵਾਲਾ ਹਿੱਸਾ ਦਿਓ") if uncertain else "",
            "taal":       best_taal,
            "bpm":        round(bpm, 1),
            "beats":      TAALS[best_taal]["beats"],
            "bols":       TAALS[best_taal]["bols"],
            "confidence": round(confidence * 100),
            "all_scores": {k: round(v*100) for k,v in taal_scores.items()},
            "onset_count":len(onset_times),
        }

    # ──────────────────────────────────────────────────────────
    #  7. INSTRUMENT DETECTION
    # ──────────────────────────────────────────────────────────
    def detect_instruments(self, audio, sr=SR):
        """
        Detect which instruments are present using spectral fingerprinting.
        Returns: list of {instrument, confidence, features}
        """
        # Extract features
        stft    = np.abs(librosa.stft(audio))
        freqs   = librosa.fft_frequencies(sr=sr)
        centroid= float(np.mean(librosa.feature.spectral_centroid(y=audio, sr=sr)))
        rolloff = float(np.mean(librosa.feature.spectral_rolloff(y=audio, sr=sr)))
        zcr     = float(np.mean(librosa.feature.zero_crossing_rate(audio)))
        rms     = float(np.mean(librosa.feature.rms(y=audio)))

        # Harmonic/percussive separation
        try:
            harmonic, percussive = librosa.effects.hpss(audio)
            harm_rms = float(np.sqrt(np.mean(harmonic**2)))
            perc_rms = float(np.sqrt(np.mean(percussive**2)))
            total_rms = harm_rms + perc_rms + 1e-9
            harmonic_ratio = harm_rms / total_rms
        except:
            harmonic_ratio = 0.5

        # Attack time estimation
        attack_ms = self._estimate_attack(audio, sr)

        detected = []
        for inst_name, profile in INSTRUMENT_PROFILES.items():
            score = 0.0
            reasons = []

            f_lo, f_hi = profile["freq_range"]
            sc_lo, sc_hi = profile["spectral_centroid"]

            # Check spectral centroid
            if sc_lo <= centroid <= sc_hi:
                score += 0.30
                reasons.append(f"centroid OK ({centroid:.0f}Hz)")

            # Check energy in freq range
            mask = (freqs >= f_lo) & (freqs < f_hi)
            if mask.any():
                band_e = float(np.mean(stft[mask]))
                total_e= float(np.mean(stft)) + 1e-9
                ratio  = band_e / total_e
                if ratio > 0.3:
                    score += 0.25 * min(ratio, 1.0)
                    reasons.append(f"band energy {ratio:.2f}")

            # Harmonic ratio check
            hr_lo, hr_hi = profile["harmonic_ratio"]
            if hr_lo <= harmonic_ratio <= hr_hi:
                score += 0.20
                reasons.append(f"harmonic ratio {harmonic_ratio:.2f}")

            # Attack time check
            at_lo, at_hi = profile["attack_ms"]
            if at_lo <= attack_ms <= at_hi:
                score += 0.15
                reasons.append(f"attack {attack_ms:.1f}ms")

            # Zero crossing rate (high = noisy = hihat/snare)
            if inst_name in ("hihat","snare") and zcr > 0.1:
                score += 0.10

            if score > 0.25:
                detected.append({
                    "instrument":  inst_name,
                    "confidence":  round(score * 100),
                    "conf_str":    f"{round(score*100)}%",
                    "centroid_hz": round(centroid),
                    "harmonic_ratio": round(harmonic_ratio, 2),
                    "attack_ms":   round(attack_ms, 1),
                    "reasons":     reasons,
                })

        detected.sort(key=lambda x: -x["confidence"])
        detected = detected[:6]
        # ਇਮਾਨਦਾਰੀ ਗੇਟ: ਜੇ ਉੱਪਰਲੇ ਸਾਜ਼ਾਂ ਦੇ score ਲਗਭਗ ਬਰਾਬਰ ਹਨ ਤਾਂ ਇਹ ਢੰਗ
        # ਫ਼ਰਕ ਨਹੀਂ ਕਰ ਸਕਿਆ (ਪੂਰੇ mix ਦੇ ਔਸਤ ਅੰਕੜਿਆਂ ਨਾਲ ਸਾਜ਼ ਪਛਾਣ ਕਮਜ਼ੋਰ ਹੈ).
        if len(detected) >= 3 and detected[0]["confidence"] - detected[2]["confidence"] < 10:
            for d in detected:
                d["uncertain"] = True
        return detected

    def _estimate_attack(self, audio, sr):
        """Estimate attack time in milliseconds."""
        rms = librosa.feature.rms(y=audio, frame_length=256, hop_length=64)[0]
        peak = np.argmax(rms)
        if peak == 0: return 5.0
        # Find where RMS crosses 10% of peak
        threshold = rms[peak] * 0.1
        start = 0
        for i in range(peak):
            if rms[i] >= threshold:
                start = i
                break
        attack_frames = peak - start
        return (attack_frames * 64 / sr) * 1000

    # ──────────────────────────────────────────────────────────
    #  8. 32-STEP PATTERN EXTRACTION
    # ──────────────────────────────────────────────────────────
    def extract_pattern_32(self, audio, sr=SR, bpm=90):
        """
        Extract 32-step drum/rhythm pattern from audio.
        Returns: dict of {instrument_id: [32 steps]}
        """
        if not bpm or bpm < 30: bpm = 90
        step_dur   = 60.0 / bpm / 8   # 32nd note duration
        num_steps  = 32
        patterns   = {}

        # Separate harmonic and percussive
        try:
            harmonic, percussive = librosa.effects.hpss(audio)
        except:
            harmonic = audio; percussive = audio

        # ── Percussive instruments (kick, snare, hihat) ──
        for band_name, y_src, f_lo, f_hi in [
            ("kick",  percussive, 40,  150),
            ("snare", percussive, 150, 5000),
            ("hihat", percussive, 5000,20000),
            ("dhol",  percussive, 60,  400),
        ]:
            # Band-pass filter using FFT
            try:
                S     = np.fft.rfft(y_src)
                freqs = np.fft.rfftfreq(len(y_src), 1/sr)
                mask  = (freqs >= f_lo) & (freqs < f_hi)
                S_filt= S * mask
                y_band= np.fft.irfft(S_filt, n=len(y_src))
            except:
                y_band = y_src

            # Energy per step
            pat = []
            energies = []
            for s in range(num_steps):
                start = int(s * step_dur * sr)
                end   = int((s+1) * step_dur * sr)
                if end > len(y_band):
                    energies.append(0.0); continue
                chunk = y_band[start:end]
                energies.append(float(np.sum(chunk**2)))

            if max(energies) > 0:
                thresh = np.mean(energies) + 0.5 * np.std(energies)
                pat = [1 if e > thresh else 0 for e in energies]
                pat[0] = 1
            else:
                pat = [0] * 32

            patterns[band_name] = pat

        # ── Melodic instruments (tabla, sitar, bass) ──
        for band_name, f_lo, f_hi in [
            ("tabla",  150, 600),
            ("bass",   40,  200),
            ("melody", 400, 2000),
        ]:
            try:
                S     = np.fft.rfft(harmonic)
                freqs = np.fft.rfftfreq(len(harmonic), 1/sr)
                mask  = (freqs >= f_lo) & (freqs < f_hi)
                S_f   = S * mask
                y_band= np.fft.irfft(S_f, n=len(harmonic))
            except:
                y_band = harmonic

            energies = []
            for s in range(num_steps):
                start = int(s * step_dur * sr)
                end   = int((s+1) * step_dur * sr)
                if end > len(y_band):
                    energies.append(0.0); continue
                energies.append(float(np.sum(y_band[start:end]**2)))

            if max(energies) > 0:
                thresh = np.mean(energies) + 0.3 * np.std(energies)
                pat    = [1 if e > thresh else 0 for e in energies]
                pat[0] = 1
                patterns[band_name] = pat

        return patterns

    # ──────────────────────────────────────────────────────────
    #  9. ENERGY ANALYSIS
    # ──────────────────────────────────────────────────────────
    def analyze_energy(self, audio, sr=SR):
        rms   = float(np.sqrt(np.mean(audio**2)))
        db    = 20 * np.log10(rms + 1e-9)
        loud  = "Loud" if db > -10 else "Medium" if db > -25 else "Quiet"
        return {"rms": round(rms, 4), "db": round(db, 1), "level": loud}

    # ──────────────────────────────────────────────────────────
    #  10. LIVE MIC ANALYSIS (16 seconds)
    # ──────────────────────────────────────────────────────────
    def listen_and_analyze(self, duration=16, progress_cb=None):
        """
        Record from mic for duration seconds, then analyze everything.
        Returns full analysis dict.
        """
        if SD_OK:
            return self._listen_sounddevice(duration, progress_cb)
        elif PYAUDIO_OK:
            return self._listen_pyaudio(duration, progress_cb)
        else:
            return {"error": "pip install sounddevice  OR  pip install pyaudio"}

    def _listen_sounddevice(self, duration, progress_cb=None):
        import sounddevice as sd
        if progress_cb: progress_cb(5)
        audio = sd.rec(int(duration * SR), samplerate=SR,
                       channels=1, dtype="float32")
        for i in range(int(duration)):
            time.sleep(1)
            if progress_cb: progress_cb(int((i+1)/duration * 70))
        sd.wait()
        audio = audio.flatten()
        if progress_cb: progress_cb(75)
        result = self.analyze(audio, SR)
        if progress_cb: progress_cb(100)
        return result

    def _listen_pyaudio(self, duration, progress_cb=None):
        import pyaudio
        pa = pyaudio.PyAudio()
        chunk = 4096
        frames = []
        stream = pa.open(format=pyaudio.paFloat32, channels=1,
                         rate=SR, input=True, frames_per_buffer=chunk)
        total = int(SR * duration / chunk)
        for i in range(total):
            frames.append(np.frombuffer(
                stream.read(chunk, exception_on_overflow=False), dtype=np.float32))
            if progress_cb: progress_cb(int(i/total*70))
        stream.stop_stream(); stream.close(); pa.terminate()
        audio = np.concatenate(frames)
        if progress_cb: progress_cb(75)
        result = self.analyze(audio, SR)
        if progress_cb: progress_cb(100)
        return result

    # ──────────────────────────────────────────────────────────
    #  11. ANALYZE FILE (.wav / .mp3)
    # ──────────────────────────────────────────────────────────
    def analyze_file(self, filepath, sa_note=None):
        """
        Analyze any audio file.
        Usage: analyzer.analyze_file("song.mp3")
        """
        if not LIBROSA_OK:
            return {"error": "pip install librosa"}
        if sa_note:
            self.sa_note = sa_note
            self.sa_freq = SA_FREQUENCIES.get(sa_note, 261.63)
        audio, sr = librosa.load(filepath, sr=SR, mono=True)
        return self.analyze(audio, sr)

    # ──────────────────────────────────────────────────────────
    #  12. PRETTY PRINT RESULTS
    # ──────────────────────────────────────────────────────────
    def format_result(self, result):
        """Human-readable formatted output."""
        if "error" in result:
            return f"❌ Error: {result['error']}"

        lines = ["═"*55, "  AMRIT ANALYZER — ਵਿਸ਼ਲੇਸ਼ਣ ਨਤੀਜੇ", "═"*55]

        # Pitch
        p = result.get("pitch", {})
        if p.get("hz"):
            lines += [
                f"\n🎵 SWAR / PITCH:",
                f"   Hz: {p['hz']}  |  Note: {p['note']}",
                f"   Swar: {p.get('swar_full','—')}  ({p.get('swar_hindi','—')})",
                f"   Saptak: {p.get('saptak','—')}",
                f"   Cents from Sa: {p.get('cents_from_sa',0):+.1f}¢",
            ]

        # Swars
        s = result.get("swars", {})
        if s.get("active"):
            swar_list = [f"{sw['short']}({sw['strength']:.2f})"
                         for sw in s["active"][:7]]
            lines += [f"\n🎼 SWARS DETECTED:", f"   {' — '.join(swar_list)}"]

        # Saptak
        sp = result.get("saptak", {})
        if sp:
            lines += [
                f"\n📊 SAPTAK:",
                f"   Dominant: {sp['dominant']}",
                f"   Mandra:{sp['mandra_pct']}% | Madhya:{sp['madhya_pct']}% | Taar:{sp['taar_pct']}%",
            ]

        # Raag
        r = result.get("raag", {})
        if r.get("top") != "Unknown":
            lines += [
                f"\n🌸 RAAG:",
                f"   ਰਾਗ: {r['top']}  ({r['confidence']})",
                f"   ਸਮਾਂ: {r['time']}  |  ਰਸ: {r['mood']}",
            ]
            if r.get("top3"):
                other = " / ".join([f"{x['raag']}({x['confidence']})"
                                    for x in r["top3"][1:3]])
                lines.append(f"   ਹੋਰ ਸੰਭਵ: {other}")
            if r.get("note"):
                lines.append(f"   {r['note']}")
            if r.get("sa_estimated"):
                lines.append(f"   Sa ਦਾ ਅੰਦਾਜ਼ਾ: {r.get('sa_hz')} Hz (ਪੱਕਾ ਨਹੀਂ — Sa ਦੱਸੋ ਤਾਂ ਵਧੀਆ)")
            if r.get("top3") and r["top3"][0].get("parts"):
                p0 = r["top3"][0]["parts"]
                lines.append("   ਕਾਰਨ: " + ", ".join(f"{k} {v}" for k, v in p0.items()))

        # Taal
        t = result.get("taal", {})
        if t:
            lines += [
                f"\n🥁 TAAL:",
                (f"   {t['note']}" if t.get("uncertain") else ""),
                f"   ਤਾਲ{' (ਅੰਦਾਜ਼ਾ)' if t.get('uncertain') else ''}: {t['taal']}  |  BPM: {t['bpm']}",
                f"   ਬੋਲ: {' '.join(t.get('bols',[])[:8])}...",
                f"   Confidence: {t['confidence']}%",
            ]

        # Instruments
        insts = result.get("instruments", [])
        if insts:
            lines.append(f"\n🎹 INSTRUMENTS:")
            if insts[0].get("uncertain"):
                lines.append("   ⚠ ਸਾਜ਼ ਪੱਕੇ ਨਹੀਂ ਪਛਾਣੇ ਗਏ (scores ਬਰਾਬਰ) — ਪਹਿਲਾਂ stems ਵੱਖ ਕਰੋ "
                             "ਜਾਂ ਇਕੱਲੇ ਸਾਜ਼ ਦੀ recording ਦਿਓ")
            for ins in insts[:5]:
                lines.append(f"   {ins['instrument']:16s} {ins['conf_str']:5s}  "
                              f"centroid:{ins['centroid_hz']}Hz")

        # Pattern
        pat = result.get("pattern_32", {})
        if pat:
            lines.append(f"\n🔲 32-STEP PATTERN:")
            if result.get("taal", {}).get("uncertain"):
                lines.append("   ⚠ ਥਾਪ ਘੱਟ ਹੋਣ ਕਾਰਨ ਇਹ pattern ਭਰੋਸੇਯੋਗ ਨਹੀਂ")
            for iid, p32 in list(pat.items())[:5]:
                bar = "".join("█" if b else "·" for b in p32)
                lines.append(f"   {iid:8s}: {bar}")

        lines += ["", "═"*55]
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════
#  AI SOURCE SEPARATION — Spleeter / Demucs
# ═══════════════════════════════════════════════════════════════

class SourceSeparator:
    """
    ਗਾਣੇ ਵਿੱਚੋਂ ਹਰ ਸਾਜ਼ ਵੱਖ ਕਰੋ।
    Uses Spleeter (fast) or Demucs (best quality).
    """

    def __init__(self, engine="spleeter"):
        self.engine = engine
        self._spleeter = None
        self._demucs   = None

    def separate(self, audio_path, output_dir="separated"):
        """
        Separate audio file into stems.
        Returns: dict of {stem_name: numpy_array}
        """
        os.makedirs(output_dir, exist_ok=True)

        if self.engine == "spleeter":
            return self._spleeter_separate(audio_path, output_dir)
        elif self.engine == "demucs":
            return self._demucs_separate(audio_path, output_dir)
        else:
            return self._basic_hpss(audio_path)

    def _spleeter_separate(self, audio_path, output_dir):
        """
        Uses Spleeter (Deezer) — fast, separates into:
        2-stems: vocals + accompaniment
        4-stems: vocals + drums + bass + other
        5-stems: vocals + drums + bass + piano + other
        """
        try:
            from spleeter.separator import Separator
            sep = Separator("spleeter:4stems")
            sep.separate_to_file(audio_path, output_dir)

            # Load separated stems
            base = os.path.splitext(os.path.basename(audio_path))[0]
            stems = {}
            for stem in ["vocals","drums","bass","other"]:
                stem_path = os.path.join(output_dir, base, f"{stem}.wav")
                if os.path.exists(stem_path) and LIBROSA_OK:
                    y, _ = librosa.load(stem_path, sr=SR, mono=True)
                    stems[stem] = y

            return {"stems": stems, "engine": "spleeter"}
        except ImportError:
            print("[SourceSeparator] pip install spleeter")
            return self._basic_hpss(audio_path)
        except Exception as e:
            print(f"[SourceSeparator] Spleeter error: {e}")
            return self._basic_hpss(audio_path)

    def _demucs_separate(self, audio_path, output_dir):
        """
        Uses Demucs (Meta/Facebook) — best quality.
        Separates: drums + bass + vocals + other
        """
        try:
            import subprocess
            cmd = [
                "python", "-m", "demucs",
                "--out", output_dir,
                "--mp3",
                audio_path
            ]
            subprocess.run(cmd, check=True, capture_output=True)

            # Find output
            stems = {}
            base = os.path.splitext(os.path.basename(audio_path))[0]
            demucs_dir = os.path.join(output_dir, "htdemucs", base)
            if os.path.exists(demucs_dir) and LIBROSA_OK:
                for stem in ["drums","bass","vocals","other"]:
                    sp = os.path.join(demucs_dir, f"{stem}.mp3")
                    if os.path.exists(sp):
                        y, _ = librosa.load(sp, sr=SR, mono=True)
                        stems[stem] = y

            return {"stems": stems, "engine": "demucs"}
        except ImportError:
            print("[SourceSeparator] pip install demucs")
            return self._basic_hpss(audio_path)
        except Exception as e:
            print(f"[SourceSeparator] Demucs error: {e}")
            return self._basic_hpss(audio_path)

    def _basic_hpss(self, audio_path):
        """Fallback: librosa HPSS (harmonic/percussive split)."""
        if not LIBROSA_OK:
            return {"error": "pip install librosa"}
        audio, _ = librosa.load(audio_path, sr=SR, mono=True)
        harmonic, percussive = librosa.effects.hpss(audio)
        return {
            "stems": {
                "harmonic":   harmonic,
                "percussive": percussive,
                "full":       audio,
            },
            "engine": "hpss_fallback"
        }

    def analyze_stems(self, stems_dict, sa_note="C"):
        """
        Run AmritAnalyzer on each separated stem.
        Returns: full analysis per stem.
        """
        analyzer = AmritAnalyzer(sa_note=sa_note)
        results  = {}
        for stem_name, audio in stems_dict.get("stems", {}).items():
            if isinstance(audio, np.ndarray) and len(audio) > SR:
                results[stem_name] = analyzer.analyze(audio, SR)
        return results


# ═══════════════════════════════════════════════════════════════
#  CLONE ENGINE — combines analyzer + separation
# ═══════════════════════════════════════════════════════════════

class CloneEngine:
    """
    ਪੂਰਾ clone system:
    1. ਆਵਾਜ਼ ਸੁਣੋ ਜਾਂ ਫਾਈਲ ਲੋਡ ਕਰੋ
    2. ਸਾਜ਼ ਵੱਖ ਕਰੋ (Spleeter/Demucs)
    3. ਹਰ ਸਾਜ਼ analyze ਕਰੋ
    4. Swar + Raag + Taal ਪਛਾਣੋ
    5. Studio ਲਈ patterns ਬਣਾਓ
    6. 3 variations ਦਿਓ
    """

    def __init__(self, sa_note="C", sep_engine="spleeter"):
        self.analyzer  = AmritAnalyzer(sa_note=sa_note)
        self.separator = SourceSeparator(engine=sep_engine)

    def clone_from_mic(self, duration=16, progress_cb=None):
        """Live mic → full analysis → studio patterns."""
        if progress_cb: progress_cb(5)
        result = self.analyzer.listen_and_analyze(duration, progress_cb)
        return self._build_studio_data(result)

    def clone_from_file(self, filepath, sa_note=None, progress_cb=None):
        """Audio file → separate stems → analyze → studio patterns."""
        if not LIBROSA_OK:
            return {"error": "pip install librosa"}

        if progress_cb: progress_cb(10)

        # Step 1: Separate
        sep = self.separator.separate(filepath)
        if progress_cb: progress_cb(40)

        # Step 2: Analyze each stem
        stem_analyses = self.separator.analyze_stems(sep, sa_note or self.analyzer.sa_note)
        if progress_cb: progress_cb(70)

        # Step 3: Full analysis on original
        full = self.analyzer.analyze_file(filepath, sa_note)
        if progress_cb: progress_cb(90)

        # Step 4: Build studio data
        studio = self._build_studio_data(full)
        studio["stems"]    = stem_analyses
        studio["sep_engine"] = sep.get("engine","hpss")
        if progress_cb: progress_cb(100)
        return studio

    def _build_studio_data(self, analysis):
        """Convert analysis into studio-ready format with variations."""
        bpm       = analysis.get("taal",{}).get("bpm", 90)
        taal_name = analysis.get("taal",{}).get("taal","Keharwa")
        raag_name = analysis.get("raag",{}).get("top","Unknown")
        swars     = analysis.get("swars",{}).get("active",[])
        insts     = [i["instrument"] for i in analysis.get("instruments",[])]
        patterns  = analysis.get("pattern_32",{})

        # Map detected instruments to studio instrument IDs
        studio_map = {
            "tabla_dayan":"tabla","tabla_bayan":"tabla",
            "dhol":"dhol","dholki":"dholki",
            "kick_drum":"kick","snare":"snare","hihat":"hihat",
            "sitar":"sitar","tanpura":"tanpura",
            "bass_guitar":"bass","harmonium":"chords",
            "bansuri":"melody","vocals":"melody",
        }
        active_studio = list(set(studio_map.get(i,"melody") for i in insts)) or ["kick","snare","hihat"]

        # Generate 3 variations
        variations = self._make_variations(patterns)

        return {
            "bpm":               round(bpm,1),
            "taal":              taal_name,
            "raag":              raag_name,
            "swars":             [s["short"] for s in swars[:7]],
            "saptak":            analysis.get("saptak",{}).get("dominant","Madhya"),
            "active_instruments":active_studio,
            "patterns":          patterns,
            "variations":        variations,
            "analysis":          analysis,
            "summary":           self.analyzer.format_result(analysis),
        }

    def _make_variations(self, patterns):
        import random
        vars_ = []
        for v in range(3):
            vp = {}
            for iid, pat in patterns.items():
                if v == 0:
                    # A: shifted by 2
                    vp[iid] = pat[-2:] + pat[:-2]
                elif v == 1:
                    # B: double density on high freq
                    if iid in ("hihat","melody"):
                        new = []
                        for i in range(32):
                            new.append(1 if (pat[i//2] if i//2 < len(pat) else 0) else 0)
                        vp[iid] = new
                    else:
                        vp[iid] = pat[:]
                else:
                    # C: sparse + syncopated
                    vp[iid] = [1 if (b and random.random()>.35) else 0 for b in pat]
                    if vp[iid]: vp[iid][0] = 1
            vars_.append(vp)
        return vars_


# ═══════════════════════════════════════════════════════════════
#  QUICK TEST
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("AMRIT ANALYZER — Test")
    print("="*40)

    a = AmritAnalyzer(sa_note="C")

    # Test with synthetic audio
    sr = 44100
    t  = np.linspace(0, 3, sr*3)
    # Sa (C4 = 261.63 Hz) + Pa (G4 = 392 Hz) + Sa upper
    test_audio = (
        0.5 * np.sin(2*np.pi*261.63*t) +  # Sa
        0.4 * np.sin(2*np.pi*392.00*t) +  # Pa
        0.3 * np.sin(2*np.pi*523.25*t) +  # Sa (upper)
        0.1 * np.random.randn(len(t))      # noise
    ).astype(np.float32)

    result = a.analyze(test_audio, sr)
    print(a.format_result(result))

    print("\n✅ analyzer.py ready!")
    print("\nUsage:")
    print("  from amrit_analyzer import AmritAnalyzer, CloneEngine")
    print("  a = AmritAnalyzer(sa_note='C')")
    print("  result = a.analyze_file('song.mp3')")
    print("  result = a.listen_and_analyze(duration=16)")
    print("  print(a.format_result(result))")
    print()
    print("  clone = CloneEngine(sa_note='C', sep_engine='spleeter')")
    print("  data  = clone.clone_from_file('bhangra.mp3')")
    print("  data  = clone.clone_from_mic(duration=16)")
