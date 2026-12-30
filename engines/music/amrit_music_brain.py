"""
amrit_music_brain.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
AMRIT MUSIC BRAIN — ਸਿੱਖਣ ਵਾਲਾ AI Music Engine

ਕੀ ਕਰਦਾ ਹੈ:
  1. ਗੀਤ upload ਕਰੋ → ਸਭ ਕੁਝ extract ਕਰੋ:
       BPM, Taal, Raag, Swars, Saptak
       ਹਰ instrument ਦਾ pattern (32-step)
       ਹਰ instrument ਦੀ sound (stem WAV)
       Rhythm, Tempo, Feel

  2. ਸਭ ਕੁਝ database ਵਿੱਚ ਸੇਵ ਕਰੋ
       50 ਗੀਤ → 50 ਤਰ੍ਹਾਂ ਦੇ patterns
       ਹਰ genre ਅਲੱਗ ਫੋਲਡਰ

  3. AI ਸਿੱਖਦਾ ਜਾਵੇ:
       Genre ਤੋਂ ਆਪੇ mix ਬਣਾਵੇ
       "Bhangra ਵਰਗਾ beat" → ਸਿੱਖੇ ਹੋਏ ਵਿੱਚੋਂ ਚੁਣੇ
       Random → ਸਿੱਖੇ ਹੋਏ ਤੋਂ Intelligent random

INSTALL:
  pip install librosa soundfile numpy  (minimum)
  pip install demucs torch             (for stem separation)
"""

import os, json, time, shutil, random, hashlib
import numpy as np

try:
    import librosa, soundfile as sf
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False
    print("[Brain] pip install librosa soundfile")

SR = 44100

# ── Indian Music Constants ────────────────────────────────────
SWAR_NAMES = ["Sa","re","Re","ga","Ga","Ma","ma","Pa","dha","Dha","ni","Ni"]

RAAG_SWARS = {
    "Yaman":    [0,2,4,6,7,9,11],
    "Bhairavi": [0,1,3,5,7,8,10],
    "Bhairav":  [0,1,4,5,7,8,11],
    "Kafi":     [0,2,3,5,7,9,10],
    "Khamaj":   [0,2,4,5,7,9,10],
    "Bilawal":  [0,2,4,5,7,9,11],
    "Asavari":  [0,2,3,5,7,8,10],
    "Darbari":  [0,2,3,5,7,8,10],
    "Des":      [0,2,4,5,7,9,10],
    "Bhupali":  [0,2,4,7,9],
}

TAAL_BEATS = {
    "Tisra":3, "Kaharwa4":4, "ArdhaJhaptaal":5, "Dadra":6,
    "Rupak":7, "Tivra":7, "Keharwa":8, "Bhajani":8, "Bhangra8":8,
    "Matta":9, "Jhaptaal":10, "Jhaptal":10, "Sultaal":10,
    "Ektaal":12, "Chautaal":12, "Deepchandi":14, "Dhamar":14,
    "Teentaal":16, "Punjabi":16, "Tilwada":16,
}

GENRE_KEYWORDS = {
    "bhangra":   ["dhol","dholki","tabla","bass","hihat"],
    "classical": ["tabla","tanpura","sitar","sarangi","harmonium"],
    "sufi":      ["tabla","harmonium","tanpura","vocals","clap"],
    "folk":      ["dholki","clap","bass","hihat","vocals"],
    "pop":       ["kick","snare","hihat","bass","synth"],
    "hiphop":    ["kick","snare","hihat","bass","clap"],
}


# ═══════════════════════════════════════════════════════════════
#  SONG RECORD — ਇੱਕ ਗੀਤ ਦਾ ਸਭ ਕੁਝ
# ═══════════════════════════════════════════════════════════════
class SongRecord:
    """
    ਇੱਕ ਗੀਤ ਤੋਂ extract ਕੀਤਾ ਸਭ ਕੁਝ।
    Database ਵਿੱਚ JSON ਵਜੋਂ ਸੇਵ ਹੁੰਦਾ ਹੈ।
    """
    def __init__(self, uid, source_path, title=""):
        self.uid         = uid
        self.source_path = source_path
        self.title       = title or os.path.splitext(
                               os.path.basename(source_path))[0]
        # Core music info
        self.bpm         = 90.0
        self.taal        = "Unknown"
        self.raag        = "Unknown"
        self.swars       = []          # detected swar list
        self.saptak      = "Madhya"
        self.genre       = "unknown"
        self.key         = "C"
        self.duration    = 0.0
        # Patterns — {instrument_id: [32 steps]}
        self.patterns    = {}
        # Stems — {stem_name: wav_path}
        self.stem_paths  = {}
        # Instrument list detected
        self.instruments = []
        # Metadata
        self.tags        = []
        self.added_at    = time.strftime("%Y-%m-%d %H:%M")
        self.analysis    = {}          # raw full analysis

    def to_dict(self):
        return {
            "uid":         self.uid,
            "title":       self.title,
            "source_path": self.source_path,
            "bpm":         self.bpm,
            "taal":        self.taal,
            "raag":        self.raag,
            "swars":       self.swars,
            "saptak":      self.saptak,
            "genre":       self.genre,
            "key":         self.key,
            "duration":    self.duration,
            "patterns":    self.patterns,
            "stem_paths":  self.stem_paths,
            "instruments": self.instruments,
            "tags":        self.tags,
            "added_at":    self.added_at,
            "analysis":    self.analysis,
        }

    @staticmethod
    def from_dict(d):
        r = SongRecord(d["uid"], d.get("source_path",""), d.get("title",""))
        for k,v in d.items():
            if hasattr(r, k):
                setattr(r, k, v)
        return r


# ═══════════════════════════════════════════════════════════════
#  MUSIC BRAIN — main learning engine
# ═══════════════════════════════════════════════════════════════
class MusicBrain:
    """
    ਅਮ੍ਰਿਤ ਮਿਊਜ਼ਿਕ ਬ੍ਰੇਨ — ਹਰ ਗੀਤ ਤੋਂ ਸਿੱਖਦਾ ਹੈ।

    Usage:
        brain = MusicBrain()
        brain.learn_song("bhangra.mp3", tags=["bhangra","punjabi"])
        brain.learn_song("classical.mp3", tags=["classical"])

        # Get beat for studio
        beat = brain.get_beat(genre="bhangra")
        beat = brain.get_random_beat()
        beat = brain.get_similar_beat(bpm=130, taal="Keharwa")
    """

    def __init__(self, db_dir="amrit_brain"):
        self.db_dir      = db_dir
        self.songs_dir   = os.path.join(db_dir, "songs")
        self.stems_dir   = os.path.join(db_dir, "stems")
        self.index_path  = os.path.join(db_dir, "brain_index.json")

        for d in [self.db_dir, self.songs_dir, self.stems_dir]:
            os.makedirs(d, exist_ok=True)

        self._songs = self._load_index()   # uid → SongRecord dict
        print(f"[Brain] Loaded {len(self._songs)} songs from database")

    # ──────────────────────────────────────────────────────────
    #  LEARN SONG — main entry point
    # ──────────────────────────────────────────────────────────
    def learn_song(self, filepath, tags=None, progress_cb=None):
        """
        Upload ਕੀਤੇ ਗੀਤ ਤੋਂ ਸਭ ਕੁਝ ਸਿੱਖੋ ਅਤੇ database ਵਿੱਚ ਸੇਵ ਕਰੋ।

        Returns: SongRecord uid
        """
        if not os.path.exists(filepath):
            return {"error": f"File not found: {filepath}"}

        if progress_cb: progress_cb(2, "ਫਾਈਲ ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ...")

        # Generate unique ID
        uid = hashlib.md5(filepath.encode()).hexdigest()[:10] + \
              f"_{int(time.time())}"

        record = SongRecord(uid, filepath)
        record.tags = tags or []

        # Step 1: Load audio
        if not LIBROSA_OK:
            return {"error": "pip install librosa soundfile"}

        try:
            audio, sr = librosa.load(filepath, sr=SR, mono=True)
            record.duration = len(audio) / SR
            if progress_cb: progress_cb(10, "ਆਡੀਓ ਲੋਡ ✅")
        except Exception as e:
            return {"error": f"Load failed: {e}"}

        # Step 2: Full analysis
        if progress_cb: progress_cb(15, "BPM + Taal ਲੱਭ ਰਿਹਾ ਹਾਂ...")
        self._analyze_audio(record, audio, sr, progress_cb)

        # Step 3: Extract 32-step patterns per instrument
        if progress_cb: progress_cb(60, "Patterns extract ਕਰ ਰਿਹਾ ਹਾਂ...")
        self._extract_patterns(record, audio, sr)

        # Step 4: Stem separation (if demucs available)
        if progress_cb: progress_cb(72, "Stems ਵੱਖ ਕਰ ਰਿਹਾ ਹਾਂ...")
        self._separate_stems(record, filepath)

        # Step 5: Save to database
        if progress_cb: progress_cb(90, "Database ਵਿੱਚ ਸੇਵ ਕਰ ਰਿਹਾ ਹਾਂ...")
        self._save_record(record)

        if progress_cb: progress_cb(100, f"✅ '{record.title}' ਸਿੱਖ ਲਿਆ!")
        print(f"[Brain] Learned: {record.title} | BPM:{record.bpm} "
              f"| {record.taal} | {record.raag}")
        return record.uid

    # ──────────────────────────────────────────────────────────
    #  ANALYZE — BPM, Taal, Raag, Swars, Saptak
    # ──────────────────────────────────────────────────────────
    def _analyze_audio(self, record, audio, sr, progress_cb=None):
        try:
            # ── BPM ──
            tempo, beats = librosa.beat.beat_track(y=audio, sr=sr)
            record.bpm = round(float(np.atleast_1d(tempo)[0]), 1)
            record.bpm = max(40, min(220, record.bpm))

            # ── Taal (match BPM + onset pattern) ──
            onset_frames = librosa.onset.onset_detect(y=audio, sr=sr)
            onset_times  = librosa.frames_to_time(onset_frames, sr=sr)
            record.taal  = self._detect_taal(record.bpm, onset_times)

            # ── Chroma → Swars + Raag ──
            chroma = librosa.feature.chroma_cqt(y=audio, sr=sr)
            chroma_mean = np.mean(chroma, axis=1)
            # Detect active swars (above 25% of max)
            th = np.max(chroma_mean) * 0.25
            active = [i for i,v in enumerate(chroma_mean) if v > th]
            record.swars = [SWAR_NAMES[i] for i in active]
            record.raag  = self._match_raag(set(active))

            # ── Saptak ──
            stft  = np.abs(librosa.stft(audio))
            freqs = librosa.fft_frequencies(sr=sr)
            def band_e(lo,hi):
                m=(freqs>=lo)&(freqs<hi); return float(np.mean(stft[m])) if m.any() else 0
            m_e = band_e(65,262); md_e = band_e(262,1047); t_e = band_e(1047,4186)
            record.saptak = ["ਮੰਦਰ","ਮੱਧ","ਤਾਰ"][[m_e,md_e,t_e].index(max(m_e,md_e,t_e))]

            # ── Key (musical key) ──
            keys = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
            record.key = keys[int(np.argmax(chroma_mean))]

            # ── Genre guess from BPM + taal ──
            record.genre = self._guess_genre(record.bpm, record.taal, record.tags)

            # ── Instrument detection ──
            record.instruments = self._detect_instruments(audio, sr)

            if progress_cb: progress_cb(55, f"BPM:{record.bpm} | {record.taal} | {record.raag}")

        except Exception as e:
            print(f"[Brain] Analysis error: {e}")
            record.bpm = 90.0

    def _detect_taal(self, bpm, onset_times):
        beat_dur = 60.0 / bpm
        best = "Keharwa"; best_score = 0
        for taal, beats in TAAL_BEATS.items():
            cycle = beat_dur * beats
            score = 0
            for ot in onset_times[:64]:
                phase = (ot % cycle) / cycle
                # Favour downbeat (phase near 0)
                if phase < 0.05 or phase > 0.95:
                    score += 2
                elif phase < 0.1:
                    score += 1
            if score > best_score:
                best_score = score; best = taal
        return best

    def _match_raag(self, active_semitones):
        best = "Unknown"; best_score = 0
        for raag, swars in RAAG_SWARS.items():
            s = set(swars)
            inter = len(active_semitones & s)
            union = len(active_semitones | s)
            score = inter / union if union > 0 else 0
            if score > best_score:
                best_score = score; best = raag
        return best if best_score > 0.3 else "Unknown"

    def _guess_genre(self, bpm, taal, tags):
        tag_str = " ".join(tags).lower()
        for genre in ["bhangra","classical","sufi","folk","hiphop","pop"]:
            if genre in tag_str: return genre
        if bpm > 125 and taal in ("Keharwa","Bhangra8"):
            return "bhangra"
        if taal in ("Teentaal","Rupak","Jhaptal"):
            return "classical"
        if 85 <= bpm <= 110:
            return "sufi"
        return "folk"

    def _detect_instruments(self, audio, sr):
        """Simple instrument detection from spectral bands."""
        stft  = np.abs(librosa.stft(audio))
        freqs = librosa.fft_frequencies(sr=sr)
        def band_e(lo,hi):
            m=(freqs>=lo)&(freqs<hi); return float(np.mean(stft[m])) if m.any() else 0

        total = band_e(20,20000) + 1e-9
        found = []
        if band_e(40,150)/total  > 0.05: found.append("kick")
        if band_e(80,250)/total  > 0.08: found.append("bass")
        if band_e(60,400)/total  > 0.07: found.append("dhol")
        if band_e(150,5000)/total> 0.08: found.append("snare")
        if band_e(200,700)/total > 0.06: found.append("tabla")
        if band_e(5000,18000)/total>0.05:found.append("hihat")
        if band_e(300,1800)/total> 0.05: found.append("melody")
        if band_e(130,600)/total > 0.06: found.append("tanpura")
        return found if found else ["kick","snare","hihat"]

    # ──────────────────────────────────────────────────────────
    #  EXTRACT PATTERNS — 32-step per instrument
    # ──────────────────────────────────────────────────────────
    def _extract_patterns(self, record, audio, sr):
        bpm      = record.bpm
        step_dur = 60.0 / bpm / 8   # 32nd note = 1/8 beat
        n        = len(audio)

        def band_pass(src, lo, hi):
            S = np.fft.rfft(src)
            f = np.fft.rfftfreq(len(src), 1/sr)
            S[(f < lo)|(f >= hi)] = 0
            return np.fft.irfft(S, n=len(src)).astype(np.float32)

        try:
            harmonic, percussive = librosa.effects.hpss(audio)
        except Exception:
            harmonic = audio; percussive = audio

        # Per-instrument band → energy → threshold → pattern
        layers = [
            ("kick",    percussive, 40,   150),
            ("snare",   percussive, 150, 5000),
            ("hihat",   percussive, 5000,20000),
            ("dhol",    percussive, 60,   400),
            ("dholki",  percussive, 100,  500),
            ("clap",    percussive, 800, 5000),
            ("tabla",   harmonic,   150,  700),
            ("bass",    harmonic,    40,  250),
            ("melody",  harmonic,   400, 2500),
            ("tanpura", harmonic,    65,  400),
            ("sitar",   harmonic,   200, 3000),
            ("chords",  harmonic,   200, 1500),
        ]

        for iid, src, lo, hi in layers:
            try:
                y_band = band_pass(src, lo, hi)
                energies = []
                for step in range(32):
                    s = int(step * step_dur * sr)
                    e = int((step+1) * step_dur * sr)
                    chunk = y_band[s:e] if e <= n else np.zeros(
                        int(step_dur*sr))
                    energies.append(float(np.sum(chunk**2)))

                arr = np.array(energies)
                if arr.max() < 1e-12:
                    continue  # silent layer, skip
                thresh = arr.mean() + 0.45 * arr.std()
                pat = [1 if e > thresh else 0 for e in arr]
                pat[0] = 1   # always start on beat 1
                record.patterns[iid] = pat
            except Exception:
                pass

    # ──────────────────────────────────────────────────────────
    #  STEM SEPARATION
    # ──────────────────────────────────────────────────────────
    def _separate_stems(self, record, filepath):
        stems_out = os.path.join(self.stems_dir, record.uid)
        os.makedirs(stems_out, exist_ok=True)

        # Try Demucs first
        try:
            import torch
            from demucs.apply import apply_model
            from demucs.pretrained import get_model

            audio, _ = librosa.load(filepath, sr=44100, mono=False)
            if audio.ndim == 1:
                audio = np.stack([audio, audio])
            wav = torch.tensor(audio).unsqueeze(0).float()
            model = get_model("htdemucs")
            model.eval()
            with torch.no_grad():
                sources = apply_model(model, wav, device="cpu",
                                      progress=False, num_workers=0)
            for idx, name in enumerate(model.sources):
                stem_wav = sources[0, idx].mean(dim=0).numpy()
                path = os.path.join(stems_out, f"{name}.wav")
                sf.write(path, stem_wav.astype(np.float32), SR)
                record.stem_paths[name] = path
            print(f"[Brain] Demucs stems saved for {record.title}")
            return
        except Exception:
            pass

        # Fallback: HPSS
        try:
            y, _ = librosa.load(filepath, sr=SR, mono=True)
            h, p = librosa.effects.hpss(y)
            for name, stem in [("harmonic", h), ("percussive", p)]:
                path = os.path.join(stems_out, f"{name}.wav")
                sf.write(path, stem, SR)
                record.stem_paths[name] = path
        except Exception as e:
            print(f"[Brain] Stem separation skipped: {e}")

    # ──────────────────────────────────────────────────────────
    #  SAVE / LOAD DATABASE
    # ──────────────────────────────────────────────────────────
    def _save_record(self, record):
        # Save full JSON
        json_path = os.path.join(self.songs_dir, f"{record.uid}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(record.to_dict(), f, indent=2, ensure_ascii=False)
        # Update in-memory index
        self._songs[record.uid] = record.to_dict()
        self._save_index()

    def _save_index(self):
        index = {
            "total":   len(self._songs),
            "updated": time.strftime("%Y-%m-%d %H:%M"),
            "songs":   {uid: {
                "title":  d["title"],
                "bpm":    d["bpm"],
                "taal":   d["taal"],
                "raag":   d["raag"],
                "genre":  d["genre"],
                "tags":   d["tags"],
                "added_at": d["added_at"],
            } for uid, d in self._songs.items()}
        }
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=2, ensure_ascii=False)

    def _load_index(self):
        songs = {}
        if os.path.isdir(self.songs_dir):
            for fname in os.listdir(self.songs_dir):
                if fname.endswith(".json"):
                    try:
                        with open(os.path.join(self.songs_dir, fname),
                                  encoding="utf-8") as f:
                            d = json.load(f)
                            songs[d["uid"]] = d
                    except Exception:
                        pass
        return songs

    # ──────────────────────────────────────────────────────────
    #  QUERY — ਸਿੱਖੇ ਹੋਏ ਤੋਂ beat ਲਓ
    # ──────────────────────────────────────────────────────────
    def get_beat(self, genre=None, taal=None, bpm_range=None,
                 raag=None, tags=None):
        """
        ਸਿੱਖੇ ਹੋਏ ਗੀਤਾਂ ਵਿੱਚੋਂ best match ਲਓ।
        Returns studio-ready dict: {bpm, taal, raag, patterns, title}
        """
        candidates = list(self._songs.values())
        if not candidates:
            return self._default_beat()

        # Filter
        if genre:
            g = genre.lower()
            filtered = [s for s in candidates if s.get("genre","") == g]
            if filtered: candidates = filtered

        if taal:
            filtered = [s for s in candidates if s.get("taal","") == taal]
            if filtered: candidates = filtered

        if raag:
            filtered = [s for s in candidates if s.get("raag","") == raag]
            if filtered: candidates = filtered

        if bpm_range:
            lo, hi = bpm_range
            filtered = [s for s in candidates
                        if lo <= s.get("bpm",90) <= hi]
            if filtered: candidates = filtered

        if tags:
            filtered = [s for s in candidates
                        if any(t in s.get("tags",[]) for t in tags)]
            if filtered: candidates = filtered

        # Pick one
        chosen = random.choice(candidates)
        return self._record_to_studio(chosen)

    def get_random_beat(self):
        """ਸਿੱਖੇ ਹੋਏ ਤੋਂ intelligent random beat."""
        if not self._songs:
            return self._default_beat()
        chosen = random.choice(list(self._songs.values()))
        return self._record_to_studio(chosen)

    def get_similar_beat(self, reference_uid):
        """ਕਿਸੇ ਗੀਤ ਵਰਗਾ beat ਲੱਭੋ।"""
        if reference_uid not in self._songs:
            return self.get_random_beat()
        ref = self._songs[reference_uid]
        ref_bpm = ref.get("bpm", 90)
        # Find closest BPM
        candidates = sorted(
            self._songs.values(),
            key=lambda s: abs(s.get("bpm",90) - ref_bpm)
        )
        # Skip the same song
        candidates = [s for s in candidates if s["uid"] != reference_uid]
        if not candidates: return self._record_to_studio(ref)
        return self._record_to_studio(candidates[0])

    def generate_blend(self, uid1, uid2):
        """
        ਦੋ ਗੀਤਾਂ ਦੇ patterns ਮਿਲਾਓ।
        Song1 ਦੇ percussive + Song2 ਦੇ melodic.
        """
        if uid1 not in self._songs or uid2 not in self._songs:
            return self.get_random_beat()

        s1 = self._songs[uid1]; s2 = self._songs[uid2]
        p1 = s1.get("patterns", {}); p2 = s2.get("patterns", {})

        percussive = ["kick","snare","hihat","dhol","dholki","clap"]
        melodic    = ["bass","melody","tanpura","sitar","chords","tabla"]

        blended = {}
        for iid in percussive:
            if iid in p1: blended[iid] = p1[iid]
        for iid in melodic:
            if iid in p2: blended[iid] = p2[iid]

        avg_bpm = (s1.get("bpm",90) + s2.get("bpm",90)) / 2
        return {
            "bpm":               round(avg_bpm, 1),
            "taal":              s1.get("taal","Keharwa"),
            "raag":              s2.get("raag","Unknown"),
            "patterns":          blended,
            "active_instruments":list(blended.keys()),
            "title":             f"{s1['title']} × {s2['title']}",
            "source":            "blend",
        }

    def _record_to_studio(self, d):
        """Convert SongRecord dict → studio-ready format."""
        return {
            "bpm":               d.get("bpm", 90),
            "taal":              d.get("taal", "Keharwa"),
            "raag":              d.get("raag", "Unknown"),
            "swars":             d.get("swars", []),
            "saptak":            d.get("saptak", "ਮੱਧ"),
            "genre":             d.get("genre", ""),
            "patterns":          d.get("patterns", {}),
            "active_instruments":d.get("instruments", []),
            "stem_paths":        d.get("stem_paths", {}),
            "title":             d.get("title", ""),
            "uid":               d.get("uid", ""),
            "source":            "brain",
            "variations":        self._make_variations(d.get("patterns",{})),
        }

    def _make_variations(self, patterns):
        """3 variations from a pattern set."""
        vars_ = []
        for v in range(3):
            vp = {}
            for iid, pat in patterns.items():
                if v == 0:   # shifted
                    vp[iid] = pat[-2:] + pat[:-2]
                elif v == 1: # double hihat
                    if iid in ("hihat","melody"):
                        vp[iid] = [pat[i//2] if i//2 < len(pat) else 0
                                   for i in range(32)]
                    else:
                        vp[iid] = pat[:]
                else:        # sparse
                    vp[iid] = [b if random.random() > 0.3 else 0
                                for b in pat]
                    if vp[iid]: vp[iid][0] = 1
            vars_.append(vp)
        return vars_

    def _default_beat(self):
        """Fallback when no songs learned yet."""
        return {
            "bpm": 90, "taal":"Keharwa", "raag":"Unknown",
            "patterns": {
                "kick":  [1,0,0,0,1,0,0,0,1,0,0,0,1,0,0,0,
                          1,0,0,0,1,0,0,0,1,0,0,0,1,0,0,0],
                "snare": [0,0,0,0,1,0,0,0,0,0,0,0,1,0,0,0,
                          0,0,0,0,1,0,0,0,0,0,0,0,1,0,0,0],
                "hihat": [1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,
                          1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0],
            },
            "active_instruments":["kick","snare","hihat"],
            "title":"Default Beat", "source":"default",
        }

    # ──────────────────────────────────────────────────────────
    #  STATS + SEARCH
    # ──────────────────────────────────────────────────────────
    def stats(self):
        songs = list(self._songs.values())
        genres  = {}; taals  = {}; raags  = {}
        for s in songs:
            genres[s.get("genre","?")] = genres.get(s.get("genre","?"),0)+1
            taals[s.get("taal","?")]   = taals.get(s.get("taal","?"),0)+1
            raags[s.get("raag","?")]   = raags.get(s.get("raag","?"),0)+1
        return {
            "total_songs": len(songs),
            "genres":  genres,
            "taals":   taals,
            "raags":   raags,
            "bpm_avg": round(np.mean([s.get("bpm",90) for s in songs]),1) if songs else 0,
            "bpm_range": (
                round(min(s.get("bpm",90) for s in songs),1),
                round(max(s.get("bpm",90) for s in songs),1)
            ) if songs else (0,0),
        }

    def search(self, query="", genre=None, taal=None, raag=None):
        results = list(self._songs.values())
        if query:
            q = query.lower()
            results = [s for s in results if
                       q in s.get("title","").lower() or
                       q in " ".join(s.get("tags",[])).lower()]
        if genre: results = [s for s in results if s.get("genre")==genre]
        if taal:  results = [s for s in results if s.get("taal")==taal]
        if raag:  results = [s for s in results if s.get("raag")==raag]
        return results

    def list_songs(self):
        return list(self._songs.values())

    def get_song(self, uid):
        d = self._songs.get(uid)
        return SongRecord.from_dict(d) if d else None

    def delete_song(self, uid):
        if uid not in self._songs: return False
        # Remove JSON
        json_path = os.path.join(self.songs_dir, f"{uid}.json")
        if os.path.exists(json_path): os.remove(json_path)
        # Remove stems
        stems_dir = os.path.join(self.stems_dir, uid)
        if os.path.isdir(stems_dir): shutil.rmtree(stems_dir)
        del self._songs[uid]
        self._save_index()
        return True

    def format_stats(self):
        s = self.stats()
        lines = ["═"*45, "  AMRIT BRAIN — Statistics", "═"*45,
                 f"  Total songs learned: {s['total_songs']}",
                 f"  Avg BPM: {s['bpm_avg']}  "
                 f"Range: {s['bpm_range'][0]}–{s['bpm_range'][1]}",
                 "", "  Genres:"]
        for g,c in sorted(s["genres"].items(), key=lambda x:-x[1]):
            lines.append(f"    {g:12s} {c} songs")
        lines.append("  Taals:")
        for t,c in sorted(s["taals"].items(), key=lambda x:-x[1]):
            lines.append(f"    {t:12s} {c} songs")
        lines.append("  Raags:")
        for r,c in sorted(s["raags"].items(), key=lambda x:-x[1])[:5]:
            lines.append(f"    {r:12s} {c} songs")
        lines.append("═"*45)
        return "\n".join(lines)


# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("AMRIT MUSIC BRAIN — Test")
    brain = MusicBrain()
    print(brain.format_stats())
    print("\nUsage:")
    print("  brain = MusicBrain()")
    print("  brain.learn_song('bhangra.mp3', tags=['bhangra'])")
    print("  beat  = brain.get_beat(genre='bhangra')")
    print("  beat  = brain.get_random_beat()")
    print("  beat  = brain.generate_blend(uid1, uid2)")
