# -*- coding: utf-8 -*-
"""
pro_mixer.py — ਪੇਸ਼ੇਵਰ Mixing + Mastering + LUFS + VST3/AU Plugins
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਆਪ ਲਿਖੇ sine-wave filters ਦੀ ਥਾਂ ਦੁਨੀਆ ਦੇ ਸਾਬਤ ਔਜ਼ਾਰ:
  • pedalboard (Spotify) — JUCE ਤੇ ਬਣਿਆ; compressor, EQ, reverb,
    true-peak limiter, ਅਤੇ ਤੁਹਾਡੇ Mac ਦੇ VST3 / Audio Unit plugins
  • pyloudnorm — ITU-R BS.1770-4 LUFS (YouTube/Spotify ਇਹੀ ਮਾਪਦੇ ਹਨ)

ਹਿੱਸੇ:
  LoudnessMeter  — integrated LUFS, short-term, LRA, true-peak dBTP
                   + normalize(target="youtube"|"spotify"|"apple"|...)
  ChannelStrip   — gain, HPF, 3-band EQ, gate, compressor, pan, sends,
                   + ਕੋਈ ਵੀ VST3/AU plugin insert
  PluginHost     — Mac ਦੇ plugin folders scan, load, parameters, editor
  ProMixer       — channels → sends (reverb/delay buses) → master chain
                   → loudness target → WAV/FLAC/MP3 export

Effects: Spotify ਦਾ `pedalboard` ਹੋਵੇ ਤਾਂ ਉਹ (ਇਹ GPL-3.0 ਹੈ — Studio ਦੇ non-commercial license ਕਰਕੇ ਹੁਣ
ਵਿਕਲਪਿਕ, ਸਿਰਫ਼ VST3/AU plugins ਲਈ ਲੋੜੀਂਦਾ); ਨਹੀਂ ਤਾਂ Studio ਦੇ ਆਪਣੇ effects (builtin_fx.py, numpy/scipy).
Effects: Spotify's pedalboard if installed (GPL-3.0, optional, only needed to host VST3/AU plugins);
otherwise the Studio's own builtin_fx (numpy/scipy). Same sound chain either way.
"""
import os, glob
import numpy as np

try:
    import pedalboard as pb
    from pedalboard.io import AudioFile
    PB_OK = True                         # VST3/AU plugins + pedalboard ਦੇ effects
except ImportError:
    import builtin_fx as pb              # ਆਪਣੇ effects (GPL ਤੋਂ ਬਿਨਾਂ) — ਉਹੀ ਨਾਂ, ਉਹੀ ਵਰਤੋਂ
    PB_OK = False
FX_ENGINE = "pedalboard" if PB_OK else "builtin"

try:
    import pyloudnorm as pyln
    PYLN_OK = True
except ImportError:
    PYLN_OK = False

try:
    from scipy.signal import resample_poly
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False

SR = 44100


def db_to_lin(db): return 10 ** (db / 20.0)
def lin_to_db(x):  return 20.0 * np.log10(max(float(x), 1e-12))


def to_stereo(y):
    """ਕੋਈ ਵੀ shape → (samples, 2) float32."""
    y = np.asarray(y, dtype=np.float32)
    if y.ndim == 1:
        return np.stack([y, y], axis=1)
    if y.shape[0] == 2 and y.shape[1] != 2:
        y = y.T
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    return y[:, :2].copy()


# ═══════════════════════════════════════════════════════════════
#  1. LOUDNESS METER — ਅਸਲ ਪਲੇਟਫਾਰਮਾਂ ਦੇ ਮਿਆਰ
# ═══════════════════════════════════════════════════════════════
class LoudnessMeter:
    """
    ਪਲੇਟਫਾਰਮ targets (integrated LUFS, true-peak ceiling dBTP).
    ਸਰੋਤ: ਹਰ ਪਲੇਟਫਾਰਮ ਦੀਆਂ ਜਨਤਕ loudness ਹਦਾਇਤਾਂ; EBU R128; ATSC A/85.
    """
    TARGETS = {
        "youtube":    (-14.0, -1.0),
        "spotify":    (-14.0, -1.0),
        "instagram":  (-14.0, -1.0),
        "apple":      (-16.0, -1.0),   # Apple Music / Apple Podcasts
        "podcast":    (-16.0, -1.0),
        "audiobook":  (-18.0, -3.0),   # ACX ਢੰਗ (RMS -18..-23)
        "broadcast":  (-23.0, -1.0),   # EBU R128 (UK/EU TV)
        "cinema_tv":  (-24.0, -2.0),   # ATSC A/85
        "gurbani_archive": (-18.0, -1.0),  # ਸ਼ਾਂਤ, dynamic ਸੰਭਾਲ
    }

    def __init__(self, sr=SR):
        self.sr = sr
        self.meter = pyln.Meter(sr) if PYLN_OK else None

    def integrated(self, y):
        y = to_stereo(y)
        if len(y) < int(0.4 * self.sr):          # BS.1770: ਘੱਟੋ-ਘੱਟ 400ms
            y = np.pad(y, ((0, int(0.4 * self.sr) - len(y) + 1), (0, 0)))
        if self.meter is not None:
            v = self.meter.integrated_loudness(y)
            return float(v) if np.isfinite(v) else -70.0
        # fallback: RMS ਅੰਦਾਜ਼ਾ (K-weighting ਬਿਨਾਂ)
        rms = np.sqrt(np.mean(y ** 2)) + 1e-12
        return lin_to_db(rms) - 0.691

    def true_peak(self, y):
        """4× oversampling ਨਾਲ true-peak (dBTP) — samples ਵਿਚਕਾਰਲੀ ਚੋਟੀ ਵੀ."""
        y = to_stereo(y)
        if SCIPY_OK and len(y) > 16:
            # ਲੰਬੀ audio ਲਈ ਟੁਕੜਿਆਂ ਵਿੱਚ (RAM ਬਚਾਓ)
            peak = 0.0
            step = self.sr * 30
            for s in range(0, len(y), step):
                seg = y[s:s + step]
                up = resample_poly(seg, 4, 1, axis=0)
                peak = max(peak, float(np.max(np.abs(up))))
            return lin_to_db(peak)
        return lin_to_db(np.max(np.abs(y)))

    def short_term_series(self, y, win=3.0, hop=1.0):
        """3-ਸਕਿੰਟ short-term loudness (EBU) ਹਰ ਸਕਿੰਟ."""
        y = to_stereo(y)
        w, h = int(win * self.sr), int(hop * self.sr)
        if len(y) < w:
            return [self.integrated(y)]
        vals = []
        for s in range(0, len(y) - w + 1, h):
            vals.append(self.integrated(y[s:s + w]))
        return vals

    def loudness_range(self, y):
        """LRA (EBU Tech 3342 ਢੰਗ): short-term ਦਾ 10ਵਾਂ–95ਵਾਂ percentile."""
        st = np.array([v for v in self.short_term_series(y) if v > -70])
        if len(st) < 3:
            return 0.0
        integ = self.integrated(y)
        st = st[st > integ - 20]                    # relative gate
        if len(st) < 3:
            return 0.0
        return float(np.percentile(st, 95) - np.percentile(st, 10))

    def measure(self, y):
        st = self.short_term_series(y)
        return {
            "lufs":            round(self.integrated(y), 1),
            "true_peak_dbtp":  round(float(self.true_peak(y)), 1),
            "short_term_max":  round(max(st), 1) if st else None,
            "lra":             round(self.loudness_range(y), 1),
            "duration":        round(len(to_stereo(y)) / self.sr, 1),
        }

    def normalize(self, y, target="youtube", lufs=None, ceiling=None):
        """
        Audio ਨੂੰ ਪਲੇਟਫਾਰਮ ਦੇ LUFS target ਤੇ ਲਿਆਓ + true-peak limit.
        target: TARGETS ਦੀ key, ਜਾਂ lufs= ਅਤੇ ceiling= ਸਿੱਧੇ.
        """
        t_lufs, t_ceil = self.TARGETS.get(target, (-14.0, -1.0))
        if lufs is not None: t_lufs = lufs
        if ceiling is not None: t_ceil = ceiling
        y = to_stereo(y)
        cur = self.integrated(y)
        if cur <= -69:
            return y                                # ਚੁੱਪ — ਕੁਝ ਨਾ ਕਰੋ
        y = y * db_to_lin(t_lufs - cur)
        # true-peak ਸੁਰੱਖਿਆ
        for _ in range(3):
            tp = self.true_peak(y)
            if tp <= t_ceil + 0.05:
                break
            y = true_peak_limit(y, t_ceil, self.sr)
        return y.astype(np.float32)

    @staticmethod
    def verdict(m, target="youtube"):
        """ਪੰਜਾਬੀ ਵਿੱਚ ਨਤੀਜਾ — ਪਲੇਟਫਾਰਮ ਤੇ ਕਿਵੇਂ ਵੱਜੇਗਾ."""
        t_lufs, t_ceil = LoudnessMeter.TARGETS.get(target, (-14.0, -1.0))
        msgs = []
        d = m["lufs"] - t_lufs
        if abs(d) <= 1.0:
            msgs.append(f"✅ Loudness ਠੀਕ ({m['lufs']} LUFS, target {t_lufs})")
        elif d > 0:
            msgs.append(f"⚠️ {d:.1f} dB ਉੱਚੀ — {target} ਆਪੇ ਹੌਲੀ ਕਰ ਦੇਵੇਗਾ")
        else:
            msgs.append(f"⚠️ {-d:.1f} dB ਹੌਲੀ — ਦੂਜੇ ਗੀਤਾਂ ਤੋਂ ਘੱਟ ਸੁਣੇਗਾ")
        if m["true_peak_dbtp"] > t_ceil:
            msgs.append(f"❌ True-peak {m['true_peak_dbtp']} dBTP > {t_ceil} "
                        "— MP3/AAC ਵਿੱਚ ਟੁੱਟ (distortion) ਹੋ ਸਕਦੀ")
        else:
            msgs.append(f"✅ True-peak {m['true_peak_dbtp']} dBTP ਸੁਰੱਖਿਅਤ")
        if m["lra"] and m["lra"] < 3:
            msgs.append(f"ℹ️ LRA {m['lra']} LU — ਬਹੁਤ ਦਬਿਆ ਹੋਇਆ (dynamics ਘੱਟ)")
        return msgs


def true_peak_limit(y, ceiling_db=-1.0, sr=SR):
    """True-peak brickwall limiter (pedalboard ਜਾਂ builtin_fx — ਦੋਵੇਂ true-peak ਮਾਪਦੇ)."""
    y = to_stereo(y)
    try:
        lim = pb.BrickwallLimiter(ceiling_db=ceiling_db, release_ms=80,
                                  lookahead_ms=5.0, true_peak=True)
    except AttributeError:                    # ਪੁਰਾਣਾ pedalboard
        lim = pb.Limiter(threshold_db=ceiling_db - 0.3, release_ms=80)
    out = lim(y.T.copy(), sr).T
    return out.astype(np.float32)


# ═══════════════════════════════════════════════════════════════
#  2. PLUGIN HOST — ਤੁਹਾਡੇ Mac ਦੇ VST3 / Audio Unit plugins
# ═══════════════════════════════════════════════════════════════
class PluginHost:
    MAC_DIRS = [
        "/Library/Audio/Plug-Ins/VST3",
        os.path.expanduser("~/Library/Audio/Plug-Ins/VST3"),
        "/Library/Audio/Plug-Ins/Components",           # Audio Units
        os.path.expanduser("~/Library/Audio/Plug-Ins/Components"),
    ]
    OTHER_DIRS = [
        "/usr/lib/vst3", "/usr/local/lib/vst3",
        os.path.expanduser("~/.vst3"),
        r"C:\Program Files\Common Files\VST3",
    ]

    def scan(self):
        found = []
        for d in self.MAC_DIRS + self.OTHER_DIRS:
            if not os.path.isdir(d):
                continue
            for ext in ("*.vst3", "*.component"):
                for p in glob.glob(os.path.join(d, ext)):
                    found.append({
                        "name": os.path.splitext(os.path.basename(p))[0],
                        "path": p,
                        "format": "AU" if p.endswith(".component") else "VST3"})
        return sorted(found, key=lambda x: x["name"].lower())

    def load(self, path, plugin_name=None, params=None):
        if not PB_OK:
            raise ImportError("VST3/AU plugins ਲਈ ਵਿਕਲਪਿਕ pedalboard (GPL-3.0) ਚਾਹੀਦਾ: pip install pedalboard · "
                              "Hosting VST3/AU plugins needs the optional pedalboard package (GPL-3.0)")
        plug = pb.load_plugin(path, plugin_name=plugin_name,
                              parameter_values=params or {})
        return plug

    @staticmethod
    def parameters(plug):
        out = {}
        for k, p in getattr(plug, "parameters", {}).items():
            try:
                out[k] = {"value": getattr(plug, k),
                          "range": (p.min_value, p.max_value)}
            except Exception:
                out[k] = {"value": None}
        return out

    @staticmethod
    def show_editor(plug):
        """Plugin ਦੀ ਆਪਣੀ ਅਸਲ window (Mac ਤੇ) — ਬੰਦ ਕਰਨ ਤੱਕ ਰੁਕਦਾ ਹੈ."""
        if hasattr(plug, "show_editor"):
            plug.show_editor()
            return True
        return False


# ═══════════════════════════════════════════════════════════════
#  3. CHANNEL STRIP — ਹਰ track ਦਾ ਪੂਰਾ console
# ═══════════════════════════════════════════════════════════════
class ChannelStrip:
    """
    ਕ੍ਰਮ (ਅਸਲ console ਵਾਂਗ):
    input gain → HPF → gate → EQ (low shelf / mid peak / high shelf)
    → compressor → [ਤੁਹਾਡੇ plugins] → fader → pan → sends
    """
    # ਸਾਜ਼ਾਂ ਲਈ ਸ਼ੁਰੂਆਤੀ presets (ਆਮ mixing ਅਭਿਆਸ ਤੋਂ)
    PRESETS = {
        "vocal_clarity": dict(hpf=90, low_db=-2, low_hz=200, mid_db=2.5,
                              mid_hz=3000, mid_q=1.0, high_db=2.0, high_hz=10000,
                              comp_th=-20, comp_ratio=3.0, comp_att=8, comp_rel=120),
        "gurbani_kirtan": dict(hpf=70, low_db=-1, low_hz=180, mid_db=1.5,
                               mid_hz=2500, mid_q=0.8, high_db=1.0, high_hz=9000,
                               comp_th=-24, comp_ratio=2.0, comp_att=20, comp_rel=250),
        "dhol_punch":   dict(hpf=40, low_db=3, low_hz=90, mid_db=-3, mid_hz=400,
                             mid_q=1.2, high_db=2, high_hz=5000,
                             comp_th=-16, comp_ratio=4.0, comp_att=15, comp_rel=90),
        "tabla_crisp":  dict(hpf=60, low_db=1.5, low_hz=110, mid_db=-2, mid_hz=500,
                             mid_q=1.0, high_db=3, high_hz=6000,
                             comp_th=-18, comp_ratio=2.5, comp_att=5, comp_rel=80),
        "tumbi_bright": dict(hpf=150, low_db=-3, low_hz=300, mid_db=2, mid_hz=2000,
                             mid_q=1.0, high_db=1.5, high_hz=8000,
                             comp_th=-18, comp_ratio=3.0, comp_att=5, comp_rel=100),
        "sarangi_warm": dict(hpf=120, low_db=1, low_hz=250, mid_db=-2, mid_hz=1200,
                             mid_q=1.2, high_db=-1, high_hz=7000,
                             comp_th=-22, comp_ratio=2.0, comp_att=25, comp_rel=200),
        "bansuri_air":  dict(hpf=200, low_db=-2, low_hz=350, mid_db=1, mid_hz=1500,
                             mid_q=0.9, high_db=3, high_hz=11000,
                             comp_th=-22, comp_ratio=2.0, comp_att=15, comp_rel=150),
        "bass_tight":   dict(hpf=30, low_db=2, low_hz=70, mid_db=-3, mid_hz=250,
                             mid_q=1.0, high_db=0, high_hz=5000,
                             comp_th=-18, comp_ratio=4.0, comp_att=10, comp_rel=100),
        "podcast_voice":dict(hpf=80, low_db=-1, low_hz=180, mid_db=3, mid_hz=3500,
                             mid_q=1.0, high_db=1, high_hz=10000,
                             comp_th=-22, comp_ratio=3.5, comp_att=5, comp_rel=100,
                             gate_th=-50),
        "flat":         dict(),
    }

    def __init__(self, name="Track", audio=None, sr=SR, preset="flat"):
        self.name = name
        self.sr = sr
        self.audio = to_stereo(audio) if audio is not None else None
        self.gain_db = 0.0
        self.fader_db = 0.0
        self.pan = 0.0                   # -1 ਖੱਬਾ .. +1 ਸੱਜਾ
        self.mute = False
        self.solo = False
        self.sends = {}                  # bus_name → dB
        self.plugins = []                # pedalboard plugin objects
        self.hpf = 0; self.gate_th = None
        self.low_db = 0; self.low_hz = 120
        self.mid_db = 0; self.mid_hz = 1000; self.mid_q = 0.8
        self.high_db = 0; self.high_hz = 8000
        self.comp_th = 0; self.comp_ratio = 1.0
        self.comp_att = 10; self.comp_rel = 100
        self.apply_preset(preset)

    def apply_preset(self, preset):
        for k, v in self.PRESETS.get(preset, {}).items():
            setattr(self, k, v)
        self.preset = preset

    def add_plugin(self, plugin):
        self.plugins.append(plugin)

    def _chain(self):
        fx = []
        if self.gain_db:
            fx.append(pb.Gain(gain_db=self.gain_db))
        if self.hpf:
            fx.append(pb.HighpassFilter(cutoff_frequency_hz=float(self.hpf)))
        if self.gate_th is not None:
            fx.append(pb.NoiseGate(threshold_db=float(self.gate_th), ratio=4,
                                   attack_ms=2, release_ms=150))
        if self.low_db:
            fx.append(pb.LowShelfFilter(cutoff_frequency_hz=float(self.low_hz),
                                        gain_db=float(self.low_db)))
        if self.mid_db:
            fx.append(pb.PeakFilter(cutoff_frequency_hz=float(self.mid_hz),
                                    gain_db=float(self.mid_db), q=float(self.mid_q)))
        if self.high_db:
            fx.append(pb.HighShelfFilter(cutoff_frequency_hz=float(self.high_hz),
                                         gain_db=float(self.high_db)))
        if self.comp_ratio > 1.0:
            fx.append(pb.Compressor(threshold_db=float(self.comp_th),
                                    ratio=float(self.comp_ratio),
                                    attack_ms=float(self.comp_att),
                                    release_ms=float(self.comp_rel)))
        if PB_OK:
            fx.extend(self.plugins)
        return pb.Pedalboard(fx)

    def process(self):
        """Pre-fader processing → (post-fader-panned, pre-pan dry)."""
        if self.audio is None:
            return None
        y = self.audio
        y = self._chain()(y.T.copy(), self.sr).T
        y = y * db_to_lin(self.fader_db)
        # Equal-power pan (-3 dB center law)
        ang = (self.pan + 1.0) * np.pi / 4.0
        if self.pan != 0:
            y = np.stack([y[:, 0] * np.cos(ang) * np.sqrt(2),
                          y[:, 1] * np.sin(ang) * np.sqrt(2)], axis=1)
        return y.astype(np.float32)


# ═══════════════════════════════════════════════════════════════
#  4. PRO MIXER — channels + buses + master
# ═══════════════════════════════════════════════════════════════
class ProMixer:
    """
    mixer = ProMixer()
    ch = mixer.add_channel("Vocal", vocal_audio, preset="vocal_clarity")
    ch.sends["reverb"] = -12
    mixer.add_channel("Dhol", dhol_audio, preset="dhol_punch").pan = -0.3
    result = mixer.render("song.wav", target="youtube")
    """
    def __init__(self, sr=SR):
        self.sr = sr
        self.channels = []
        self.buses = {}
        self.master_fx = "glue"          # "glue" | "none" | list of plugins
        if True:                         # pedalboard ਜਾਂ builtin_fx — ਦੋਵਾਂ ਵਿੱਚ ਇਹ effects ਹਨ
            self.buses = {
                "reverb": pb.Pedalboard([
                    pb.HighpassFilter(cutoff_frequency_hz=200),
                    pb.Reverb(room_size=0.55, damping=0.5, wet_level=1.0,
                              dry_level=0.0, width=1.0),
                    pb.LowShelfFilter(cutoff_frequency_hz=300, gain_db=-3)]),
                "hall": pb.Pedalboard([
                    pb.HighpassFilter(cutoff_frequency_hz=250),
                    pb.Reverb(room_size=0.85, damping=0.35, wet_level=1.0,
                              dry_level=0.0, width=1.0)]),
                "delay": pb.Pedalboard([
                    pb.HighpassFilter(cutoff_frequency_hz=300),
                    pb.Delay(delay_seconds=0.375, feedback=0.3, mix=1.0),
                    pb.LowpassFilter(cutoff_frequency_hz=6000)]),
            }
        self.meter = LoudnessMeter(sr)

    def add_channel(self, name, audio, preset="flat"):
        ch = ChannelStrip(name, audio, self.sr, preset)
        self.channels.append(ch)
        return ch

    def _master_chain(self):
        if self.master_fx == "none":
            return None
        if isinstance(self.master_fx, list):
            return pb.Pedalboard(self.master_fx) if PB_OK else None
        if self.master_fx == "gentle":          # ਕੀਰਤਨ/ਗੁਰਬਾਣੀ/ਪੁਰਾਣੀਆਂ recordings: dynamics ਬਚਾਓ
            return pb.Pedalboard([
                pb.HighpassFilter(cutoff_frequency_hz=25),
                pb.Compressor(threshold_db=-10, ratio=1.3, attack_ms=50, release_ms=300),
            ])
        if self.master_fx == "loud":            # ਭੰਗੜਾ/ਪੌਪ: ਵੱਧ ਦਬਾਅ (limiter ਬਾਅਦ ਵਿੱਚ normalize ਕਰਦਾ)
            return pb.Pedalboard([
                pb.HighpassFilter(cutoff_frequency_hz=30),
                pb.Compressor(threshold_db=-18, ratio=3.0, attack_ms=10, release_ms=120),
                pb.HighShelfFilter(cutoff_frequency_hz=10000, gain_db=1.5),
            ])
        # "glue": ਹਲਕਾ bus compression + ਹਲਕਾ tonal balance
        return pb.Pedalboard([
            pb.HighpassFilter(cutoff_frequency_hz=25),
            pb.Compressor(threshold_db=-14, ratio=1.8, attack_ms=30,
                          release_ms=200),
            pb.HighShelfFilter(cutoff_frequency_hz=12000, gain_db=0.8),
        ])

    def render(self, out_path=None, target="youtube", progress_cb=None):
        if not self.channels:
            return None
        n = max(len(c.audio) for c in self.channels if c.audio is not None)
        mix = np.zeros((n, 2), dtype=np.float32)
        bus_in = {b: np.zeros((n, 2), dtype=np.float32) for b in self.buses}
        solos = [c for c in self.channels if c.solo]
        active = solos if solos else [c for c in self.channels if not c.mute]

        for i, ch in enumerate(active):
            if progress_cb:
                progress_cb(int(i / len(active) * 70), f"🎚 {ch.name}")
            y = ch.process()
            if y is None:
                continue
            mix[:len(y)] += y
            for bus, lvl in ch.sends.items():
                if bus in bus_in:
                    bus_in[bus][:len(y)] += y * db_to_lin(lvl)

        # Buses (send/return)
        for bus, sig in bus_in.items():
            if np.any(sig):
                ret = self.buses[bus](sig.T.copy(), self.sr).T
                mix[:len(ret)] += ret[:n]

        if progress_cb: progress_cb(80, "🎛 Master chain...")
        mc = self._master_chain()
        if mc is not None:
            mix = mc(mix.T.copy(), self.sr).T

        if progress_cb: progress_cb(90, f"📏 Loudness → {target}...")
        mix = self.meter.normalize(mix, target=target)
        report = self.meter.measure(mix)

        if out_path:
            export_audio(mix, out_path, self.sr)
        if progress_cb:
            progress_cb(100, f"✅ {report['lufs']} LUFS, "
                             f"{report['true_peak_dbtp']} dBTP")
        return {"audio": mix, "path": out_path, "loudness": report,
                "verdict": LoudnessMeter.verdict(report, target)}


def master_file(in_path, out_path=None, target="youtube", style="glue"):
    """ਇੱਕ ਪੂਰੀ ਫਾਈਲ ਦੀ ਤੇਜ਼ mastering (ਕਿਸੇ ਵੀ engine ਦੀ output ਲਈ)."""
    y, sr = load_audio(in_path)
    mx = ProMixer(sr)
    mx.master_fx = style
    mx.add_channel("master_in", y)
    out_path = out_path or os.path.splitext(in_path)[0] + f"_{target}.wav"
    return mx.render(out_path, target=target)


# ═══════════════════════════════════════════════════════════════
#  I/O
# ═══════════════════════════════════════════════════════════════
def load_audio(path, sr=SR):
    if PB_OK:
        with AudioFile(path).resampled_to(sr) as f:
            y = f.read(f.frames)
        return to_stereo(y.T), sr
    try:
        import soundfile as sf
        y, s = sf.read(path, dtype="float32", always_2d=True)
    except Exception:                    # mp3/m4a ਆਦਿ: ffmpeg
        import shutil, subprocess
        r = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-i", path, "-f", "f32le",
                            "-ac", "2", "-ar", str(sr), "-"], capture_output=True, check=True)
        y, s = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy(), sr
    return to_stereo(y), s


def export_audio(y, path, sr=SR, bit_depth=24, mp3_quality="V0"):
    """WAV (24-bit) / FLAC / MP3 / OGG — extension ਤੋਂ ਆਪੇ."""
    y = to_stereo(y)
    ext = os.path.splitext(path)[1].lower()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if PB_OK:
        kw = {}
        if ext == ".mp3":
            kw["quality"] = mp3_quality
        elif ext in (".wav", ".flac"):
            kw["bit_depth"] = bit_depth
        with AudioFile(path, "w", sr, 2, **kw) as f:
            f.write(y.T.copy())
        return path
    import soundfile as sf
    if ext in (".wav", ".flac"):
        sf.write(path, y, sr, subtype={16: "PCM_16", 24: "PCM_24"}.get(bit_depth, "PCM_24"))
        return path
    import shutil, subprocess, tempfile           # mp3 / ogg / m4a: ffmpeg
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as t:
        tmp = t.name
    sf.write(tmp, y, sr, subtype="FLOAT")
    q = {".mp3": ["-c:a", "libmp3lame", "-q:a", "0"], ".ogg": ["-c:a", "libvorbis", "-q:a", "6"],
         ".m4a": ["-c:a", "aac", "-b:a", "256k"]}.get(ext, [])
    subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-v", "error", "-i", tmp, *q, path], check=True)
    os.unlink(tmp)
    return path


# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("PRO MIXER — Test")
    print(f"pedalboard: {'✅' if PB_OK else '❌'}  pyloudnorm: {'✅' if PYLN_OK else '❌'}")
    t = np.linspace(0, 6, SR * 6, dtype=np.float32)
    rng = np.random.default_rng(0)
    voice = (0.25 * np.sin(2 * np.pi * 220 * t) * (1 + 0.5 * np.sin(2 * np.pi * 3 * t))
             + 0.01 * rng.standard_normal(len(t))).astype(np.float32)
    dhol = np.zeros_like(t)
    for k in range(12):
        p = int(k * 0.5 * SR); seg = np.arange(int(0.2 * SR)) / SR
        dhol[p:p + len(seg)] += 0.9 * np.sin(2 * np.pi * 80 * seg) * np.exp(-seg * 18)

    lm = LoudnessMeter()
    m0 = lm.measure(voice)
    print(f"1. Voice ਕੱਚੀ: {m0['lufs']} LUFS, TP {m0['true_peak_dbtp']} dBTP")

    mx = ProMixer()
    v = mx.add_channel("Vocal", voice, "vocal_clarity"); v.sends["reverb"] = -14
    d = mx.add_channel("Dhol", dhol, "dhol_punch"); d.pan = -0.3
    r = mx.render("/tmp/pro_mix_test.mp3", target="youtube")
    L = r["loudness"]
    print(f"2. Mix → YouTube: {L['lufs']} LUFS, TP {L['true_peak_dbtp']} dBTP, LRA {L['lra']}")
    for line in r["verdict"]:
        print("   ", line)
    assert abs(L["lufs"] + 14) < 1.0, "LUFS target miss"
    assert L["true_peak_dbtp"] <= -0.9, "true peak over"
    for tgt in ("apple", "broadcast", "audiobook"):
        y2 = lm.normalize(r["audio"], tgt)
        print(f"3. {tgt:10s}: {lm.integrated(y2):.1f} LUFS, TP {lm.true_peak(y2):.1f}")
    print(f"4. MP3 export: {os.path.getsize('/tmp/pro_mix_test.mp3')//1024} KB ✅")
    print(f"5. Plugins ਮਿਲੇ: {len(PluginHost().scan())} (Mac ਤੇ ਤੁਹਾਡੇ VST3/AU ਦਿਖਣਗੇ)")
    print("\n✅ Pro Mixer ਤਿਆਰ!")
