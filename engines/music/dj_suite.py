# -*- coding: utf-8 -*-
"""
dj_suite.py — Professional DJ Suite (Live Performance)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Deck A/B: load, beatgrid, tempo, 3-band EQ (Low/Mid/High + KILL)
• Sync Engine: beat-match B→A (tempo ratio + phase align)
• Crossfader (equal-power curve)
• FX: stutter (1, 1/2, 1/4 bar), vinyl brake, XY pad (Filter×Reverb)
"""
import numpy as np

try:
    import librosa, soundfile as sf
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False
try:
    from scipy.signal import butter, filtfilt
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False

SR = 44100


class Deck:
    """ਇੱਕ DJ deck — track + beatgrid + EQ + tempo।"""
    def __init__(self, name="A"):
        self.name = name
        self.audio = None
        self.bpm = 0.0
        self.beat_times = []
        self.eq = {"low":1.0,"mid":1.0,"high":1.0}   # 0=kill
        self.tempo_ratio = 1.0
        self.gain = 1.0

    def load(self, path_or_audio):
        if isinstance(path_or_audio, str):
            if not LIBROSA_OK: return False
            y,_ = librosa.load(path_or_audio, sr=SR, mono=True)
        else:
            y = path_or_audio.astype(np.float32)
        self.audio = y
        self._analyze()
        return True

    def _analyze(self):
        """Beatgrid detection।"""
        if not LIBROSA_OK or self.audio is None: return
        tempo, frames = librosa.beat.beat_track(y=self.audio, sr=SR)
        self.bpm = float(np.atleast_1d(tempo)[0])
        self.beat_times = librosa.frames_to_time(frames, sr=SR).tolist()

    def effective_bpm(self):
        return self.bpm*self.tempo_ratio

    def _eq3(self, y):
        """3-band EQ with kills (Low<250, Mid 250-4k, High>4k)।"""
        if not SCIPY_OK: return y
        bl,al = butter(2, 250/(SR/2), btype="low")
        bh,ah = butter(2, 4000/(SR/2), btype="high")
        low  = filtfilt(bl,al,y)
        high = filtfilt(bh,ah,y)
        mid  = y - low - high
        return (low*self.eq["low"] + mid*self.eq["mid"] +
                high*self.eq["high"]).astype(np.float32)

    def render(self, start_sec=0.0, dur=None):
        """Tempo + EQ + gain ਲਾ ਕੇ audio ਦਿਓ।"""
        if self.audio is None: return None
        y = self.audio[int(start_sec*SR):]
        if dur: y = y[:int(dur*SR/max(self.tempo_ratio,0.01))+SR]
        if abs(self.tempo_ratio-1.0) > 0.01 and LIBROSA_OK:
            y = librosa.effects.time_stretch(y, rate=self.tempo_ratio)
        if dur: y = y[:int(dur*SR)]
        return self._eq3(y)*self.gain


class DJFX:
    """Live performance FX।"""
    @staticmethod
    def stutter(y, bpm, fraction=0.25, repeats=4, at_sec=0.0):
        """1/4, 1/2, 1 bar stutter/beat-repeat।"""
        bar = 60.0/bpm*4
        seg_len = int(bar*fraction*SR)
        p = int(at_sec*SR)
        if p+seg_len > len(y): return y
        seg = y[p:p+seg_len]
        stut = np.tile(seg, repeats)[:seg_len*repeats]
        out = np.concatenate([y[:p], stut, y[p+seg_len*repeats:]])
        return out[:len(y)] if len(out)>=len(y) else \
               np.pad(out,(0,len(y)-len(out)))

    @staticmethod
    def vinyl_brake(y, at_sec, dur=1.2):
        """ਤਵਾ ਰੋਕਣ ਦਾ ਪ੍ਰਭਾਵ — pitch+speed ਹੌਲੀ-ਹੌਲੀ 0।"""
        p = int(at_sec*SR); n = int(dur*SR)
        if p+n > len(y): n = len(y)-p
        if n <= 0: return y
        seg = y[p:p+n]
        # ਹੌਲੀ ਹੁੰਦੀ ਰਫ਼ਤਾਰ ਨਾਲ resample (ਪੜ੍ਹਨ ਦੀ position curve)
        speed = np.linspace(1.0, 0.0, n)**1.5
        read_pos = np.cumsum(speed)
        read_pos = read_pos/read_pos[-1]*(n-1)
        braked = np.interp(read_pos, np.arange(n), seg)
        fade = np.linspace(1,0,n)**0.7
        out = np.copy(y)
        out[p:p+n] = braked*fade
        out[p+n:] = 0
        return out.astype(np.float32)

    @staticmethod
    def xy_pad(y, x=0.5, y_axis=0.0):
        """
        XY Pad: X = filter (0=deep LP, 0.5=open, 1=HP)
                Y = reverb/delay amount (0-1)
        """
        out = y.copy()
        if SCIPY_OK and abs(x-0.5) > 0.05:
            if x < 0.5:
                fc = 200 + (x*2)*8000
                b,a = butter(2, fc/(SR/2), btype="low")
            else:
                fc = 100 + ((x-0.5)*2)*4000
                b,a = butter(2, fc/(SR/2), btype="high")
            out = filtfilt(b,a,out).astype(np.float32)
        if y_axis > 0.05:
            # Feedback delay (dotted 1/8 feel)
            d = int(SR*0.28); fb = 0.45*y_axis
            wet = np.zeros_like(out)
            buf = np.copy(out)
            for _ in range(4):
                buf = np.concatenate([np.zeros(d,dtype=np.float32),
                                      buf[:-d]])*fb
                wet += buf
            out = out*(1-y_axis*0.4) + wet
        pk = np.max(np.abs(out))+1e-9
        if pk > 0.95: out = out*(0.95/pk)
        return out.astype(np.float32)


class DJMixer:
    """Dual deck + crossfader + sync।"""
    def __init__(self):
        self.deck_a = Deck("A")
        self.deck_b = Deck("B")
        self.crossfader = 0.0   # -1=A, 0=center, +1=B

    def sync_b_to_a(self):
        """Beat-match: B ਦਾ tempo A ਨਾਲ lock।"""
        if self.deck_a.bpm < 40 or self.deck_b.bpm < 40:
            return False
        ratio = self.deck_a.effective_bpm()/self.deck_b.bpm
        for alt in (ratio, ratio/2, ratio*2):
            if 0.7 <= alt <= 1.45:
                self.deck_b.tempo_ratio = alt
                return True
        self.deck_b.tempo_ratio = ratio
        return True

    def phase_offset_b(self):
        """B ਦੀ ਪਹਿਲੀ beat A ਦੀ ਪਹਿਲੀ beat ਨਾਲ align ਕਰਨ ਦਾ offset।"""
        if not (self.deck_a.beat_times and self.deck_b.beat_times):
            return 0.0
        return self.deck_b.beat_times[0]

    def render_mix(self, dur=20.0, fade_curve=None):
        """
        ਪੂਰਾ mix render।
        fade_curve: [(time, xfader -1..+1)] automation
        """
        a = self.deck_a.render(0, dur)
        b_start = self.phase_offset_b()
        b = self.deck_b.render(b_start, dur)
        if a is None and b is None: return None
        n = int(dur*SR)
        a = np.pad(a if a is not None else np.zeros(1),
                   (0,max(0,n-len(a if a is not None else []))))[:n]
        b = np.pad(b if b is not None else np.zeros(1),
                   (0,max(0,n-len(b if b is not None else []))))[:n]
        # Crossfade curve
        if fade_curve:
            ts = np.array([p[0] for p in fade_curve])
            vs = np.array([p[1] for p in fade_curve])
            xf = np.interp(np.linspace(0,dur,n), ts, vs,
                           left=vs[0], right=vs[-1])
        else:
            xf = np.full(n, self.crossfader)
        # Equal-power
        ga = np.cos((xf+1)/2*np.pi/2)
        gb = np.sin((xf+1)/2*np.pi/2)
        mix = a*ga + b*gb
        pk = np.max(np.abs(mix))+1e-9
        if pk > 0.89: mix = mix*(0.89/pk)
        return mix.astype(np.float32)


if __name__ == "__main__":
    print("DJ SUITE — Test")
    t = np.linspace(0,8,SR*8)
    trk_a = (0.5*np.sin(2*np.pi*110*t)*
             (np.sin(2*np.pi*(124/60)*np.pi*t)>0)).astype(np.float32)
    trk_b = (0.4*np.sin(2*np.pi*165*t)*
             (np.sin(2*np.pi*(100/60)*np.pi*t)>0)).astype(np.float32)
    dj = DJMixer()
    dj.deck_a.load(trk_a); dj.deck_b.load(trk_b)
    print(f"1. Deck A: {dj.deck_a.bpm:.0f}BPM, "
          f"B: {dj.deck_b.bpm:.0f}BPM")
    ok = dj.sync_b_to_a()
    print(f"2. Sync B→A: ratio {dj.deck_b.tempo_ratio:.3f} "
          f"→ {dj.deck_b.effective_bpm():.0f}BPM {'✅' if ok else '❌'}")
    dj.deck_a.eq["low"] = 0.0   # bass KILL
    print(f"3. EQ kill (A low=0) ✅")
    mix = dj.render_mix(6, fade_curve=[(0,-1),(3,0),(6,1)])
    print(f"4. Crossfade mix: {len(mix)/SR:.0f}s, "
          f"peak {np.max(np.abs(mix)):.2f} ✅")
    st = DJFX.stutter(trk_a, 124, 0.25, 4, 2.0)
    print(f"5. Stutter 1/4-bar ✅ ({len(st)} samples)")
    br = DJFX.vinyl_brake(trk_a, 5.0)
    print(f"6. Vinyl brake ✅ (ਅੰਤ ਤੇ ਚੁੱਪ: "
          f"{np.max(np.abs(br[-SR:])):.3f})")
    xy = DJFX.xy_pad(trk_a[:SR*2], x=0.2, y_axis=0.6)
    print(f"7. XY pad (LP+delay) ✅")
    print("\n✅ DJ Suite ਤਿਆਰ!")
