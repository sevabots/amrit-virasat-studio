# -*- coding: utf-8 -*-
"""
ai_composer.py — AI ਸੰਗੀਤਕਾਰ (Intelligent Co-Producer)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Smart Arrangement — genre → Intro→Verse→Chorus→Hook→Bridge→Outro
2. Markov Melody — ਰਾਗ ਦੇ ਸਵਰਾਂ ਵਿੱਚ, ਤਾਲ ਨਾਲ locked
3. Auto-Harmonizer — 3-part (Soprano/Alto/Tenor) scale ਵਿੱਚ
"""
import numpy as np

try:
    import librosa
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

SR = 44100

RAAG_SWARS = {
    "Bilaval":[0,2,4,5,7,9,11], "Bhairavi":[0,1,3,5,7,8,10],
    "Yaman":[0,2,4,6,7,9,11],   "Kafi":[0,2,3,5,7,9,10],
    "Bhupali":[0,2,4,7,9],      "Asa":[0,2,4,5,7,9,11],
    "Todi":[0,1,3,6,7,8,11],    "Maru":[0,2,4,5,7,9,10],
    "Kedara":[0,2,5,6,7,9,11],  "Malar":[0,2,3,5,7,9,10,11],
}
TAAL_BEATS = {
    "Tisra":3, "Kaharwa4":4, "ArdhaJhaptaal":5, "Dadra":6,
    "Rupak":7, "Tivra":7, "Keharwa":8, "Bhajani":8, "Bhangra8":8,
    "Matta":9, "Jhaptaal":10, "Jhaptal":10, "Sultaal":10,
    "Ektaal":12, "Chautaal":12, "Deepchandi":14, "Dhamar":14,
    "Teentaal":16, "Punjabi":16, "Tilwada":16,
}

# Genre → structure + section bars
STRUCTURES = {
    "bhangra":  [("Intro",4),("Verse",8),("PreHook",4),("Hook",8),
                 ("Verse",8),("Hook",8),("Bridge",4),("Hook",8),("Outro",4)],
    "classical":[("Alap",8),("Sthayi",8),("Antara",8),
                 ("Sthayi",8),("Taan",8),("Sthayi",4)],
    "sufi":     [("Intro",8),("Verse",8),("Chorus",8),("Verse",8),
                 ("Chorus",8),("Climax",8),("Outro",4)],
    "pop":      [("Intro",4),("Verse",8),("Chorus",8),("Verse",8),
                 ("Chorus",8),("Bridge",4),("Chorus",8),("Outro",4)],
    "filmi":    [("Intro",4),("Mukhda",8),("Antara",8),("Mukhda",8),
                 ("Antara2",8),("Mukhda",8),("Outro",4)],
}
# Section → ਸੰਗੀਤਕ ਸੁਭਾਅ (density, octave-lift, ਸਾਜ਼)
SECTION_TRAITS = {
    "Intro":  {"density":0.35,"lift":0,"insts":["tanpura","melody"]},
    "Alap":   {"density":0.25,"lift":0,"insts":["tanpura","melody"]},
    "Verse":  {"density":0.55,"lift":0,"insts":["tabla","bass","melody"]},
    "Sthayi": {"density":0.5, "lift":0,"insts":["tabla","tanpura","melody"]},
    "Mukhda": {"density":0.6, "lift":0,"insts":["dhol","bass","melody"]},
    "PreHook":{"density":0.65,"lift":0,"insts":["dhol","bass","melody","hihat"]},
    "Chorus": {"density":0.8, "lift":12,"insts":["dhol","bass","melody","hihat","clap"]},
    "Hook":   {"density":0.85,"lift":12,"insts":["dhol","bass","melody","hihat","clap"]},
    "Antara": {"density":0.6, "lift":5, "insts":["tabla","bass","melody"]},
    "Antara2":{"density":0.65,"lift":7, "insts":["tabla","bass","melody"]},
    "Taan":   {"density":0.9, "lift":12,"insts":["tabla","melody"]},
    "Bridge": {"density":0.4, "lift":-5,"insts":["bass","melody"]},
    "Climax": {"density":0.95,"lift":12,"insts":["dhol","tabla","bass","melody","clap"]},
    "Outro":  {"density":0.3, "lift":0, "insts":["tanpura","melody"]},
}


class MarkovMelody:
    """
    ਰਾਗ-constrained Markov chain:
    ਰਾਗ ਦੀ ਚਲਣ ਦੇ ਨਿਯਮ — ਗੁਆਂਢੀ ਸਵਰ ਵੱਧ, ਛਾਲ ਘੱਟ,
    Sa/Pa ਤੇ ਟਿਕਾਅ (nyas), ਤਾਲ ਦੇ ਸਮ ਤੇ ਜ਼ੋਰ।
    """
    def __init__(self, raag="Yaman", seed=None):
        self.swars = RAAG_SWARS.get(raag, RAAG_SWARS["Yaman"])
        self.rng = np.random.default_rng(seed)
        self._build_transitions()

    def _build_transitions(self):
        n = len(self.swars)
        T = np.zeros((n,n))
        for i in range(n):
            for j in range(n):
                d = abs(i-j)
                if d == 0:   T[i,j] = 0.15          # ਟਿਕਾਅ
                elif d == 1: T[i,j] = 0.42          # ਗੁਆਂਢੀ (ਮੁੱਖ ਚਲਣ)
                elif d == 2: T[i,j] = 0.22
                elif d == 3: T[i,j] = 0.10
                else:        T[i,j] = 0.03          # ਵੱਡੀ ਛਾਲ ਘੱਟ
            # Sa (0) ਅਤੇ Pa ਵੱਲ ਖਿੱਚ (nyas swar)
            if 7 in self.swars:
                T[i, self.swars.index(7)] *= 1.4
            T[i, 0] *= 1.3
            T[i] /= T[i].sum()
        self.T = T

    def generate(self, n_notes=32, taal="Keharwa", density=0.6):
        """
        Returns: [(semitone|None, dur_beats)] — None = ਵਿਸ਼ਰਾਮ
        ਤਾਲ ਦਾ ਸਮ (beat 1) = ਹਮੇਸ਼ਾ note + ਲੰਬੀ।
        """
        beats = TAAL_BEATS.get(taal, 8)
        idx = 0   # Sa ਤੋਂ ਸ਼ੁਰੂ
        out = []
        beat_pos = 0
        for k in range(n_notes):
            on_sam = (beat_pos % beats) == 0
            if not on_sam and self.rng.random() > density:
                out.append((None, 0.5)); beat_pos += 0.5; continue
            idx = int(self.rng.choice(len(self.swars), p=self.T[idx]))
            # ਸਮ ਤੇ ਲੰਬੀ, ਬਾਕੀ ਛੋਟੀ/ਮੱਧ
            dur = 1.0 if on_sam else \
                  float(self.rng.choice([0.5,0.5,1.0],
                                        p=[0.5,0.3,0.2]))
            out.append((self.swars[idx], dur))
            beat_pos += dur
        return out


class Harmonizer:
    """3-part ਹਾਰਮਨੀ — scale ਦੇ ਅੰਦਰ 3rd ਅਤੇ 5th (SATB ਢੰਗ)।"""
    def __init__(self, raag="Bilaval"):
        self.swars = RAAG_SWARS.get(raag, RAAG_SWARS["Bilaval"])

    def _scale_interval(self, semi, steps):
        """Scale ਦੇ ਅੰਦਰ steps ਡਿਗਰੀ ਉੱਪਰ (chromatic ਨਹੀਂ)।"""
        if semi is None: return None
        base = semi % 12; octv = semi//12
        if base not in self.swars:
            base = min(self.swars, key=lambda s:abs(s-base))
        i = self.swars.index(base)
        j = i + steps
        return self.swars[j % len(self.swars)] + \
               12*(octv + j//len(self.swars))

    def harmonize(self, melody):
        """melody [(semi,dur)] → dict of 3 voices।"""
        return {
            "lead":    melody,
            "alto":    [(self._scale_interval(s,2), d)
                        for s,d in melody],   # ~3rd ਉੱਪਰ
            "tenor":   [(self._scale_interval(s,-3), d)
                        for s,d in melody],   # ~4th ਹੇਠ
            "soprano": [(self._scale_interval(s,4), d)
                        for s,d in melody],   # ~6th ਉੱਪਰ (ਹਲਕੀ)
        }

    def harmonize_audio(self, vocal, sr=SR):
        """ਅਸਲ vocal → 3 harmony tracks (pitch-shift in scale)।"""
        if not LIBROSA_OK: return {}
        return {
            "alto":  librosa.effects.pitch_shift(vocal,sr=sr,n_steps=4)*0.5,
            "tenor": librosa.effects.pitch_shift(vocal,sr=sr,n_steps=-5)*0.5,
            "soprano":librosa.effects.pitch_shift(vocal,sr=sr,n_steps=7)*0.35,
        }


class Arranger:
    """ਪੂਰਾ ਗੀਤ arrange + synth render + sequencer patterns।"""
    def __init__(self, genre="bhangra", raag="Yaman",
                 taal="Keharwa", bpm=124, sa_freq=261.63, seed=None):
        self.genre=genre; self.raag=raag; self.taal=taal
        self.bpm=bpm; self.sa=sa_freq
        self.structure = STRUCTURES.get(genre, STRUCTURES["pop"])
        self.melody_gen = MarkovMelody(raag, seed)
        self.harm = Harmonizer(raag)

    def arrange(self):
        """ਹਰ section ਦਾ ਪੂਰਾ plan + melody।"""
        beats = TAAL_BEATS.get(self.taal, 8)
        plan = []
        for name, bars in self.structure:
            tr = SECTION_TRAITS.get(name, SECTION_TRAITS["Verse"])
            n_notes = bars*beats//2
            mel = self.melody_gen.generate(n_notes, self.taal,
                                           tr["density"])
            # Chorus lift — octave ਉੱਪਰ
            if tr["lift"]:
                mel = [(s+tr["lift"] if s is not None else None, d)
                       for s,d in mel]
            plan.append({"section":name, "bars":bars,
                         "insts":tr["insts"], "melody":mel,
                         "density":tr["density"]})
        return plan

    def render_audio(self, plan=None, progress_cb=None):
        """ਪੂਰਾ arrangement → audio (synth)।"""
        plan = plan or self.arrange()
        beat_dur = 60.0/self.bpm
        beats = TAAL_BEATS.get(self.taal, 8)
        parts = []
        for pi, sec in enumerate(plan):
            if progress_cb:
                progress_cb(int(pi/len(plan)*90), sec["section"])
            sec_dur = sec["bars"]*beats*beat_dur/2
            n = int(SR*sec_dur)
            audio = np.zeros(n, dtype=np.float32)
            # Melody
            pos = 0
            for semi, dur in sec["melody"]:
                ln = int(dur*beat_dur*SR)
                if pos+10 >= n: break
                if semi is not None:
                    freq = self.sa*(2**(semi/12))
                    e = min(pos+ln, n)
                    t = np.linspace(0,(e-pos)/SR,e-pos)
                    env = np.exp(-t*3)
                    audio[pos:e] += (0.3*np.sin(2*np.pi*freq*t)*
                                     env).astype(np.float32)
                pos += ln
            # ਤਾਲ (density ਅਨੁਸਾਰ)
            if any(i in sec["insts"] for i in ("dhol","tabla")):
                bn = int(beat_dur*SR/2)
                for bp in range(0, n-bn, bn):
                    k = (bp//bn) % 8
                    if k in (0,4) or (sec["density"]>0.7 and k in (3,6)):
                        t = np.linspace(0,bn/SR,bn)
                        audio[bp:bp+bn] += (0.3*np.sin(2*np.pi*85*t)*
                            np.exp(-t*20)).astype(np.float32)
            # Drone
            if "tanpura" in sec["insts"]:
                t = np.linspace(0,sec_dur,n)
                audio += 0.08*np.sin(2*np.pi*self.sa/2*t).astype(np.float32)
            parts.append(audio)
        full = np.concatenate(parts)
        pk = np.max(np.abs(full))+1e-9
        return (full/pk*0.85).astype(np.float32)

    def to_sequencer_patterns(self, plan=None):
        """Studio sequencer ਲਈ — ਹਰ section ਦੇ 32-step patterns।"""
        plan = plan or self.arrange()
        sections = {}
        for sec in plan:
            pats = {}
            d = sec["density"]
            for inst in sec["insts"]:
                if inst == "melody":
                    pat = [1 if (s is not None) else 0
                           for s,_ in sec["melody"][:32]]
                    pat += [0]*(32-len(pat))
                elif inst in ("dhol","tabla"):
                    pat = [1 if i%4==0 or (d>0.7 and i%8==6) else 0
                           for i in range(32)]
                elif inst == "bass":
                    pat = [1 if i%8==0 else 0 for i in range(32)]
                elif inst == "hihat":
                    pat = [1 if i%2==0 else 0 for i in range(32)]
                elif inst == "clap":
                    pat = [1 if i%8==4 else 0 for i in range(32)]
                else:
                    pat = [1]+[0]*31
                pats[inst] = pat[:32]
            sections[sec["section"]] = pats
        return {"bpm":self.bpm,"taal":self.taal,"raag":self.raag,
                "sections":sections,
                "structure":[s["section"] for s in plan]}


if __name__ == "__main__":
    print("AI COMPOSER — Test")
    ar = Arranger("bhangra","Yaman","Keharwa",124,seed=42)
    plan = ar.arrange()
    print(f"1. Structure ({len(plan)} sections):")
    print("   " + " → ".join(s["section"] for s in plan))
    mel = plan[1]["melody"][:8]
    print(f"2. Markov melody (Yaman): {[(s,d) for s,d in mel]}")
    h = Harmonizer("Yaman").harmonize(mel)
    print(f"3. Harmonizer: lead/alto/tenor/soprano ✅ "
          f"(alto[0]={h['alto'][0]})")
    audio = ar.render_audio(plan[:3])
    print(f"4. Render: {len(audio)/SR:.1f}s, "
          f"peak {np.max(np.abs(audio)):.2f} ✅")
    seq = ar.to_sequencer_patterns(plan[:2])
    print(f"5. Sequencer patterns: {list(seq['sections'].keys())} ✅")
    print("\n✅ AI Composer ਤਿਆਰ!")
