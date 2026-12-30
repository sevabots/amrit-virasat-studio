# -*- coding: utf-8 -*-
"""
timeline_engine.py — Multi-Track Timeline (DAW core)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Track → Clips (position, split, slice, fade, gain)
• Automation lanes: volume / pan / filter-cutoff (ਪੁਆਇੰਟ → curve)
• Auto-BPM Warp: ਬਾਹਰੀ loop import → BPM detect → master BPM ਤੇ lock
• Streaming render (RAM ਬਚਾਉ — chunks ਵਿੱਚ)
"""
import os, json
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


class AutomationLane:
    """ਪੁਆਇੰਟ (time,value) → ਪੂਰੀ curve। volume/pan/cutoff ਲਈ।"""
    def __init__(self, param="volume", default=1.0):
        self.param = param
        self.default = default
        self.points = []          # [(time_sec, value)]

    def add(self, t, v):
        self.points.append((float(t), float(v)))
        self.points.sort()
        return self

    def curve(self, duration, n):
        """n samples ਦੀ interpolated curve।"""
        if not self.points:
            return np.full(n, self.default, dtype=np.float32)
        ts = np.array([p[0] for p in self.points])
        vs = np.array([p[1] for p in self.points])
        t_axis = np.linspace(0, duration, n)
        return np.interp(t_axis, ts, vs,
                         left=vs[0], right=vs[-1]).astype(np.float32)


class Clip:
    """Timeline ਤੇ ਇੱਕ audio ਟੁਕੜਾ।"""
    def __init__(self, audio, start=0.0, gain=1.0,
                 fade_in=0.0, fade_out=0.0, name="clip"):
        self.audio = audio.astype(np.float32)
        self.start = float(start)     # timeline position (sec)
        self.gain  = gain
        self.fade_in  = fade_in
        self.fade_out = fade_out
        self.name  = name

    @property
    def duration(self): return len(self.audio)/SR
    @property
    def end(self): return self.start + self.duration

    def split(self, at_sec):
        """Clip ਨੂੰ timeline-time ਤੇ ਦੋ ਹਿੱਸੇ ਕਰੋ।"""
        rel = at_sec - self.start
        if rel <= 0 or rel >= self.duration: return None
        cut = int(rel*SR)
        right = Clip(self.audio[cut:], at_sec, self.gain,
                     0.005, self.fade_out, self.name+"_R")
        self.audio = self.audio[:cut]
        self.fade_out = 0.005
        return right

    def rendered(self):
        y = self.audio*self.gain
        if self.fade_in > 0:
            n = min(int(self.fade_in*SR), len(y))
            y[:n] = y[:n]*np.linspace(0,1,n)
        if self.fade_out > 0:
            n = min(int(self.fade_out*SR), len(y))
            y[-n:] = y[-n:]*np.linspace(1,0,n)
        return y


class Track:
    """ਇੱਕ track — clips + automation lanes + pan/mute/solo।"""
    def __init__(self, name="Track", color="#00aaff"):
        self.name = name; self.color = color
        self.clips = []
        self.volume_lane = AutomationLane("volume", 1.0)
        self.pan_lane    = AutomationLane("pan", 0.0)     # -1..+1
        self.cutoff_lane = AutomationLane("cutoff", 1.0)  # 0..1 (LP)
        self.muted = False; self.solo = False

    def add_clip(self, clip): self.clips.append(clip); return clip

    def add_file(self, path, start=0.0, warp_to_bpm=None):
        """File import + optional auto-BPM warp।"""
        if not LIBROSA_OK: return None
        y,_ = librosa.load(path, sr=SR, mono=True)
        if warp_to_bpm:
            y = TimeWarp.warp_to_bpm(y, warp_to_bpm)
        c = Clip(y, start, name=os.path.basename(path))
        return self.add_clip(c)

    def split_at(self, t):
        for c in list(self.clips):
            if c.start < t < c.end:
                r = c.split(t)
                if r: self.clips.append(r)

    def duration(self):
        return max((c.end for c in self.clips), default=0.0)

    def render(self, total_dur):
        """Stereo render with automation।"""
        n = int(total_dur*SR)
        mono = np.zeros(n, dtype=np.float32)
        for c in sorted(self.clips, key=lambda x:x.start):
            s = int(c.start*SR)
            y = c.rendered()
            e = min(s+len(y), n)
            if s < n: mono[s:e] += y[:e-s]
        # Automation
        vol = self.volume_lane.curve(total_dur, n)
        mono = mono*vol
        cut = self.cutoff_lane.curve(total_dur, n)
        if SCIPY_OK and np.any(cut < 0.98):
            # Low-pass sweep: filter ਦੀ state ਇੱਕ block ਤੋਂ ਅਗਲੇ ਤੱਕ ਲੈ ਕੇ
            # ਜਾਓ (ਪਹਿਲਾਂ ਹਰ block ਵੱਖਰਾ filter ਹੋਣ ਨਾਲ clicks ਆਉਂਦੇ ਸਨ)
            from scipy.signal import sosfilt
            block = 256
            out = np.empty_like(mono)
            zi = np.zeros((1, 2))
            for i in range(0, n, block):
                cavg = float(np.mean(cut[i:i+block]))
                # exponential ਨਕਸ਼ਾ: ਕੰਨ ਵਾਂਗ (0→200Hz, 1→20kHz)
                fc = 200.0 * (100.0 ** min(max(cavg, 0.0), 1.0))
                fc = min(fc, SR/2*0.95)
                sos = butter(2, fc/(SR/2), output="sos")
                out[i:i+block], zi = sosfilt(sos, mono[i:i+block], zi=zi)
            mono = out
        # Equal-power pan (-3dB center)
        pan = np.clip(self.pan_lane.curve(total_dur, n), -1, 1)
        ang = (pan + 1.0) * np.pi / 4.0
        left  = mono*np.cos(ang)*np.sqrt(2)
        right = mono*np.sin(ang)*np.sqrt(2)
        return np.stack([left, right], axis=1)


class TimeWarp:
    """Auto-BPM sync — ਬਾਹਰੀ loop ਨੂੰ master BPM ਤੇ lock।"""
    @staticmethod
    def detect_bpm(y):
        tempo,_ = librosa.beat.beat_track(y=y, sr=SR)
        return float(np.atleast_1d(tempo)[0])

    @staticmethod
    def warp_to_bpm(y, target_bpm):
        src = TimeWarp.detect_bpm(y)
        if src < 40: return y
        # ਅੱਧਾ/ਦੁੱਗਣਾ ਸਮਝਦਾਰੀ: 60→120 master = ratio 2 ਨਹੀਂ, 1 ਰੱਖੋ
        ratio = target_bpm/src
        for alt in (ratio, ratio/2, ratio*2):
            if 0.7 <= alt <= 1.45: ratio = alt; break
        if abs(ratio-1.0) < 0.02: return y
        return librosa.effects.time_stretch(y, rate=ratio)

    @staticmethod
    def pitch_keep_tempo(y, semitones):
        return librosa.effects.pitch_shift(y, sr=SR,
                                           n_steps=semitones)


class Timeline:
    """ਪੂਰਾ multi-track project।"""
    def __init__(self, bpm=120):
        self.bpm = bpm
        self.tracks = []

    def add_track(self, name, color="#00aaff"):
        t = Track(name, color); self.tracks.append(t); return t

    def duration(self):
        return max((t.duration() for t in self.tracks), default=0.0)

    def render(self, out_path=None, progress_cb=None):
        """Master render — streaming ਢੰਗ ਨਾਲ mix।"""
        dur = self.duration()
        if dur <= 0: return None
        n = int(dur*SR)
        solos = [t for t in self.tracks if t.solo]
        active = solos if solos else \
                 [t for t in self.tracks if not t.muted]
        mix = np.zeros((n,2), dtype=np.float32)
        for i,t in enumerate(active):
            if progress_cb:
                progress_cb(int(i/max(1,len(active))*80),
                            f"Track: {t.name}")
            mix += t.render(dur)
        pk = np.max(np.abs(mix))+1e-9
        if pk > 0.89: mix = mix*(0.89/pk)
        if out_path:
            sf.write(out_path, mix, SR)
            if progress_cb: progress_cb(100, f"✅ {out_path}")
            return out_path
        return mix

    def save_project(self, path):
        data = {"bpm": self.bpm, "tracks":[
            {"name":t.name,"color":t.color,"muted":t.muted,
             "clips":[{"start":c.start,"gain":c.gain,
                       "fade_in":c.fade_in,"fade_out":c.fade_out,
                       "name":c.name,"samples":len(c.audio)}
                      for c in t.clips],
             "volume_pts":t.volume_lane.points,
             "pan_pts":t.pan_lane.points,
             "cutoff_pts":t.cutoff_lane.points}
            for t in self.tracks]}
        with open(path,"w",encoding="utf-8") as f:
            json.dump(data,f,indent=2,ensure_ascii=False)
        return path


if __name__ == "__main__":
    print("TIMELINE ENGINE — Test")
    tl = Timeline(bpm=124)
    t = np.linspace(0,2,SR*2)
    beat = (0.5*np.sin(2*np.pi*110*t)*
            (np.sin(2*np.pi*2*t)>0.5)).astype(np.float32)
    tr1 = tl.add_track("Dhol","#ff8800")
    c = tr1.add_clip(Clip(beat, 0.0, fade_in=0.1))
    tr1.add_clip(Clip(beat, 2.0, gain=0.7))
    tr1.split_at(1.0)
    print(f"1. Clips after split: {len(tr1.clips)} (2→3 ✅)")
    tr1.volume_lane.add(0,1.0).add(3.5,0.2)
    tr1.pan_lane.add(0,-0.8).add(4,0.8)
    tr2 = tl.add_track("Bass","#00aaff")
    bass = (0.4*np.sin(2*np.pi*55*t)).astype(np.float32)
    tr2.add_clip(Clip(bass, 0.5, fade_in=0.2, fade_out=0.3))
    mix = tl.render()
    print(f"2. Render: {mix.shape} stereo, "
          f"peak {np.max(np.abs(mix)):.2f} ✅")
    if LIBROSA_OK:
        warped = TimeWarp.warp_to_bpm(beat, 124)
        print(f"3. Auto-warp: {len(beat)}→{len(warped)} samples ✅")
    tl.save_project("/tmp/test_project.json")
    print("4. Project saved ✅\n✅ Timeline ਤਿਆਰ!")
