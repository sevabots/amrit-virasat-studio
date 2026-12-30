# -*- coding: utf-8 -*-
"""
midi_io.py — MIDI ਅੰਦਰ/ਬਾਹਰ + ਲਾਈਵ MIDI keyboard/pad
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਕਿਉਂ: MIDI ਹਰ DAW (Logic, GarageBand, Ableton, FL, Reaper) ਦੀ ਸਾਂਝੀ ਬੋਲੀ ਹੈ.
      ਅਮ੍ਰਿਤ ਵਿੱਚ ਬਣਿਆ ਤਾਲ/ਧੁਨ → ਕਿਸੇ ਵੀ DAW ਵਿੱਚ; ਉੱਥੋਂ ਦਾ MIDI → ਅਮ੍ਰਿਤ ਵਿੱਚ.

  export_patterns()  — Sequencer ਦੇ 32-step patterns → .mid (ਹਰ ਸਾਜ਼ ਵੱਖਰਾ track)
  export_melody()    — ਸਵਰ ਧੁਨ [(semitone|None, beats)] → .mid (AI Composer ਤੋਂ)
  export_arrangement() — AI Composer ਦਾ ਪੂਰਾ ਗੀਤ (sections) → .mid
  import_midi()      — .mid → notes + 32-step patterns (Sequencer ਲਈ)
  midi_to_swar()     — 62 → "Re" (Sa ਦੇ ਹਿਸਾਬ ਨਾਲ)
  MidiLive           — MIDI keyboard/pad ਨਾਲ ਲਾਈਵ ਵਜਾਓ (RealtimeEngine.trigger)

ਇੰਸਟਾਲ:  pip install mido            (ਫਾਈਲਾਂ ਲਈ ਕਾਫ਼ੀ)
         pip install python-rtmidi   (ਸਿਰਫ਼ ਲਾਈਵ keyboard ਲਈ)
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
import os

try:
    import mido
    MIDO_OK = True
except ImportError:
    MIDO_OK = False

STEPS_PER_BEAT = 4          # the same grid the sequencer plays: 4 steps a beat, 16 a bar, 32 = 2 bars
                            # (2026-11-26: was 8 — an exported MIDI file ran twice as fast as what you heard)
PPQ = 480                   # ticks per beat

# ਸਾਜ਼ → MIDI. ਢੋਲ/ਤਬਲਾ GM ਵਿੱਚ ਨਹੀਂ; ਨੇੜਲੇ drum ਨੋਟ (channel 10) ਵਰਤੇ.
# ਆਪਣੇ DAW ਵਿੱਚ ਇਨ੍ਹਾਂ ਨੋਟਾਂ ਤੇ ਅਸਲ ਢੋਲ/ਤਬਲਾ samples ਰੱਖ ਲਓ.
DRUM_MAP = {
    "kick": 36, "snare": 38, "clap": 39, "hihat": 42, "open_hat": 46,
    "dhol": 41,        # Low floor tom  → ਡੱਗਾ
    "dhol_tilli": 37,  # Side stick     → ਤੀਲੀ
    "tabla": 50,       # High tom       → ਦਾਇਆਂ
    "tabla_bayan": 45, # Low tom        → ਬਾਇਆਂ
    "chimta": 81,      # Open triangle
    "dholki": 43,
}
# ਸੁਰੀਲੇ ਸਾਜ਼: (channel 0-15 ਬਿਨਾਂ 9, GM program, ਨੋਟ ਜੇ ਸਿਰਫ਼ ਥਾਪ ਹੋਵੇ)
MELODIC_MAP = {
    "bass":      (1, 33, 36),    # Electric bass (finger)
    "tanpura":   (2, 104, 48),   # Sitar (GM ਵਿੱਚ ਤਾਨਪੁਰਾ ਨਹੀਂ)
    "melody":    (3, 72, 60),    # Clarinet/ਬੰਸਰੀ-ਨੇੜੇ (GM 73 = Flute ਹੈ, 0-based 72)
    "chords":    (4, 20, 60),    # Reed organ → ਹਾਰਮੋਨੀਅਮ ਨੇੜੇ
    "harmonium": (4, 20, 60),
    "sitar":     (5, 104, 60),
    "sarangi":   (6, 40, 60),    # Violin
    "tumbi":     (7, 105, 72),   # Banjo (ਨੇੜੇ)
    "bansuri":   (8, 73, 72),    # Flute
}
SWAR_SHORT = ["Sa", "re", "Re", "ga", "Ga", "Ma", "Ma#", "Pa", "dha", "Dha", "ni", "Ni"]


def _need():
    if not MIDO_OK:
        raise RuntimeError("pip install mido")


def midi_to_swar(midi, sa_midi=60):
    d = midi - sa_midi
    name = SWAR_SHORT[d % 12]
    octv = d // 12
    return name + ("'" * octv if octv > 0 else "." * (-octv))


def swar_to_midi(semitone, sa_midi=60):
    return int(sa_midi + semitone)


def _tempo_track(bpm, name="Amrit Studio"):
    t = mido.MidiTrack()
    t.append(mido.MetaMessage("track_name", name=name, time=0))
    t.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    t.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    return t


def _events_to_track(events, name, channel, program=None):
    """events: [(abs_tick, 'on'|'off', note, vel)] → MidiTrack (delta times)."""
    tr = mido.MidiTrack()
    tr.append(mido.MetaMessage("track_name", name=name, time=0))
    if program is not None and channel != 9:
        tr.append(mido.Message("program_change", program=program, channel=channel, time=0))
    # off ਪਹਿਲਾਂ (ਇੱਕੋ tick ਤੇ ਨਵਾਂ on ਠੀਕ ਵੱਜੇ)
    events = sorted(events, key=lambda e: (e[0], 0 if e[1] == "off" else 1))
    now = 0
    for tick, kind, note, vel in events:
        msg = "note_on" if kind == "on" else "note_off"
        tr.append(mido.Message(msg, note=int(note), velocity=int(vel),
                               channel=channel, time=int(tick - now)))
        now = tick
    return tr


# ═══════════════════════════════════════════════════════════════
#  EXPORT
# ═══════════════════════════════════════════════════════════════
def export_patterns(patterns, bpm, path, bars=4, velocities=None, gains=None):
    """
    patterns: {"dhol":[32 × 0/1 ਜਾਂ 0..1], "tabla":[...], ...}
    bars: ਕਿੰਨੀ ਵਾਰ ਦੁਹਰਾਉਣਾ. velocity = ਮੁੱਲ×gain (0..1 → 1..127).
    """
    _need()
    mid = mido.MidiFile(ticks_per_beat=PPQ)
    mid.tracks.append(_tempo_track(bpm))
    step_ticks = PPQ // STEPS_PER_BEAT
    for inst, pat in patterns.items():
        if not any(pat):
            continue
        g = (gains or {}).get(inst, 1.0)
        if inst in DRUM_MAP:
            ch, prog, note = 9, None, DRUM_MAP[inst]
            length = step_ticks
        else:
            ch, prog, note = MELODIC_MAP.get(inst, (10, 0, 60))
            length = step_ticks * 2
        ev = []
        for b in range(bars):
            for i, v in enumerate(pat):
                if not v:
                    continue
                vel = int(max(1, min(127, round(127 * float(v) * g))))
                if velocities and inst in velocities:
                    vel = velocities[inst]
                t0 = (b * len(pat) + i) * step_ticks
                ev += [(t0, "on", note, vel), (t0 + length, "off", note, 0)]
        mid.tracks.append(_events_to_track(ev, inst, ch, prog))
    mid.save(path)
    return path


def export_melody(melody, bpm, path, sa_midi=60, name="melody", program=73, extra=None):
    """
    melody: [(semitone ਜਾਂ None, ਮਿਆਦ beats ਵਿੱਚ)] — None = ਵਿਸ਼ਰਾਮ.
    extra: {"alto": [...], "tenor": [...]} (Harmonizer ਦੀਆਂ ਆਵਾਜ਼ਾਂ) → ਵੱਖਰੇ tracks
    """
    _need()
    mid = mido.MidiFile(ticks_per_beat=PPQ)
    mid.tracks.append(_tempo_track(bpm))
    voices = {name: melody}
    voices.update(extra or {})
    for ch, (vname, mel) in enumerate(voices.items()):
        if ch >= 9:
            ch += 1
        t, ev = 0, []
        for semi, dur in mel:
            ticks = int(round(dur * PPQ))
            if semi is not None:
                n = max(0, min(127, swar_to_midi(semi, sa_midi)))
                ev += [(t, "on", n, 96 if ch == 0 else 70), (t + ticks, "off", n, 0)]
            t += ticks
        mid.tracks.append(_events_to_track(ev, vname, ch, program))
    mid.save(path)
    return path


def export_arrangement(arranger, plan, path, sa_midi=60):
    """AI Composer (ai_composer.Arranger) ਦਾ ਪੂਰਾ ਗੀਤ: melody + ਹਰ section ਦੇ ਤਾਲ patterns."""
    _need()
    from ai_composer import TAAL_BEATS
    bpm = arranger.bpm
    beats = TAAL_BEATS.get(arranger.taal, 8)
    seq = arranger.to_sequencer_patterns(plan)
    mid = mido.MidiFile(ticks_per_beat=PPQ)
    mel_ev, drum_ev = [], {}
    t = 0
    for sec in plan:
        sec_ticks = int(sec["bars"] * beats / 2 * PPQ)
        # ਧੁਨ
        pos = t
        for semi, dur in sec["melody"]:
            tk = int(round(dur * PPQ))
            if pos + tk > t + sec_ticks:
                break
            if semi is not None:
                n = swar_to_midi(semi, sa_midi)
                mel_ev += [(pos, "on", n, 96), (pos + tk, "off", n, 0)]
            pos += tk
        # ਤਾਲ (section ਦਾ 32-step pattern ਦੁਹਰਾਇਆ)
        pats = seq["sections"].get(sec["section"], {})
        step_ticks = PPQ // STEPS_PER_BEAT
        for inst, pat in pats.items():
            if inst not in DRUM_MAP:
                continue
            k = 0
            while True:
                t0 = t + k * step_ticks
                if t0 >= t + sec_ticks:
                    break
                if pat[k % 32]:
                    n = DRUM_MAP[inst]
                    drum_ev.setdefault(inst, []).extend(
                        [(t0, "on", n, 100), (t0 + step_ticks, "off", n, 0)])
                k += 1
        t += sec_ticks
    # marker ਦੇ time ਠੀਕ ਕਰੋ (ਹਰ section ਦੇ ਸ਼ੁਰੂ ਤੇ)
    tt = _tempo_track(bpm)
    t = 0
    last = 0
    for sec in plan:
        tt.append(mido.MetaMessage("marker", text=sec["section"], time=t - last))
        last = t
        t += int(sec["bars"] * beats / 2 * PPQ)
    mid.tracks.append(tt)
    mid.tracks.append(_events_to_track(mel_ev, f"melody ({arranger.raag})", 0, 73))
    for inst, ev in drum_ev.items():
        mid.tracks.append(_events_to_track(ev, inst, 9))
    mid.save(path)
    return path


# ═══════════════════════════════════════════════════════════════
#  IMPORT
# ═══════════════════════════════════════════════════════════════
def import_midi(path, sa_midi=60):
    """
    Returns {bpm, notes:[{start_beat, dur_beats, midi, vel, channel, track, swar}],
             patterns:{inst:[32]}, tracks:[names]}
    patterns = ਪਹਿਲੀ bar ਦੇ drum ਨੋਟ, ਅਮ੍ਰਿਤ ਦੇ ਸਾਜ਼ਾਂ ਵਿੱਚ (DRUM_MAP ਉਲਟਾ).
    """
    _need()
    mid = mido.MidiFile(path)
    ppq = mid.ticks_per_beat
    bpm = 120.0
    notes, names = [], []
    for ti, tr in enumerate(mid.tracks):
        tname = f"track{ti}"
        t = 0
        open_ = {}
        for msg in tr:
            t += msg.time
            if msg.type == "track_name":
                tname = msg.name
            elif msg.type == "set_tempo" and bpm == 120.0:
                bpm = round(mido.tempo2bpm(msg.tempo), 2)
            elif msg.type == "note_on" and msg.velocity > 0:
                open_[(msg.channel, msg.note)] = (t, msg.velocity)
            elif msg.type in ("note_off", "note_on"):
                k = (msg.channel, msg.note)
                if k in open_:
                    t0, vel = open_.pop(k)
                    notes.append({"start_beat": t0 / ppq, "dur_beats": (t - t0) / ppq,
                                  "midi": msg.note, "vel": vel, "channel": msg.channel,
                                  "track": tname, "swar": midi_to_swar(msg.note, sa_midi)})
        names.append(tname)
    notes.sort(key=lambda n: n["start_beat"])
    rev = {}
    for inst, n in DRUM_MAP.items():
        rev.setdefault(n, inst)
    patterns = {}
    for n in notes:
        if n["channel"] != 9 or n["start_beat"] >= 32 / STEPS_PER_BEAT:
            continue
        inst = rev.get(n["midi"])
        if not inst:
            continue
        step = int(round(n["start_beat"] * STEPS_PER_BEAT)) % 32
        patterns.setdefault(inst, [0] * 32)[step] = round(n["vel"] / 127, 2)
    return {"bpm": bpm, "notes": notes, "patterns": patterns, "tracks": names}


# ═══════════════════════════════════════════════════════════════
#  LIVE MIDI (keyboard / drum pad)
# ═══════════════════════════════════════════════════════════════
class MidiLive:
    """
    live = MidiLive(engine)          # engine = realtime_engine.RealtimeEngine
    live.ports()                     # ਜੁੜੇ MIDI ਜੰਤਰ
    live.open()                      # ਪਹਿਲਾ port
    Drum pad ਨੋਟ → DRUM_MAP ਵਾਲੇ ਸਾਜ਼; ਹੋਰ ਨੋਟ → `melodic_inst` (ਮਿਸਾਲ "sitar")
    ਉਸ ਸਵਰ ਤੇ (instrument_engine ਚਾਹੀਦਾ).

    2026-11-26:
      • every key plays its own note, fine-tuned with the Studio Sa's cents (sa_midi=None). Before, C4 was always
        Sa whatever the Studio's Sa, and the tivra Ma key played Sa ("Ma#" is not a swar the bank knows).
        Give sa_midi to make any key Sa (a movable Sa, like a scale-change harmonium).
      • hold a key and a harmonium / sarangi / violin / bansuri / algoze note holds (up to 8 s); let go and it
        stops with a short fade. Plucked notes are damped when the key is let go.
    """
    HOLD_S = 8.0

    def __init__(self, engine, melodic_inst=None, sa_midi=None, bank=None):
        self.engine = engine
        self.melodic_inst = melodic_inst
        self.sa_midi = sa_midi
        self.bank = bank
        self.port = None
        self._rev = {n: i for i, n in DRUM_MAP.items()}
        self._made_at_sa = None
        self._held = set()
        self.log = []

    def note_hz(self, note):
        """The pitch a key plays: equal temperament around the bank's Sa (its cents included)."""
        import math
        sa = float(self.bank.sa)
        sa_note = self.sa_midi if self.sa_midi is not None else int(round(69 + 12 * math.log2(sa / 440.0)))
        return sa * 2 ** ((int(note) - sa_note) / 12.0)

    @staticmethod
    def ports():
        _need()
        try:
            return mido.get_input_names()
        except Exception as e:
            return [f"(MIDI ਨਹੀਂ ਚੱਲਿਆ: {e} — pip install python-rtmidi)"]

    def open(self, name=None):
        _need()
        names = self.ports()
        if not names or names[0].startswith("("):
            raise RuntimeError("ਕੋਈ MIDI ਜੰਤਰ ਨਹੀਂ ਮਿਲਿਆ")
        self.port = mido.open_input(name or names[0], callback=self.handle)
        return self.port.name

    def handle(self, msg):
        """ਹਰ MIDI ਸੁਨੇਹਾ (ਟੈਸਟ ਵਿੱਚ ਸਿੱਧਾ ਵੀ ਚਲਾ ਸਕਦੇ ਹੋ)."""
        off = msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0)
        if off:
            key = f"{self.melodic_inst}@{msg.note}"
            if key in self._held:
                self._held.discard(key)
                if hasattr(self.engine, "release"):
                    self.engine.release(key, 0.08)
                self.log.append(("off", key))
            return
        if msg.type != "note_on":
            return
        vel = msg.velocity / 127.0
        inst = self._rev.get(msg.note) if msg.channel == 9 or msg.note in self._rev else None
        if inst and inst in self.engine.samples:
            self.engine.trigger(inst, vel)
            self.log.append((inst, msg.note))
            return
        if self.melodic_inst and self.bank is not None:
            from instrument_engine import SUSTAINED, MODEL_ALIAS
            if self._made_at_sa != float(self.bank.sa):          # Sa changed: every key is made again
                for k in [k for k in self.engine.samples if k.startswith(f"{self.melodic_inst}@")]:
                    self.engine.samples.pop(k, None)
                self._made_at_sa = float(self.bank.sa)
            key = f"{self.melodic_inst}@{msg.note}"
            if key not in self.engine.samples:
                name = MODEL_ALIAS.get(self.melodic_inst, self.melodic_inst)
                hold = name in SUSTAINED
                snd = self.bank.play(self.melodic_inst, freq=self.note_hz(msg.note),
                                     dur=self.HOLD_S if hold else None, velocity=1.0)
                self.engine.load_sample(key, snd)
            self.engine.trigger(key, vel)
            self._held.add(key)
            self.log.append((key, msg.note))

    def close(self):
        if self.port:
            self.port.close()
            self.port = None


if __name__ == "__main__":
    import tempfile
    print("MIDI I/O — ਟੈਸਟ")
    d = tempfile.mkdtemp()
    pats = {"dhol": [1, 0, 0, 1, 0, 0, 1, 0] * 4, "tabla": [0, 1] * 16,
            "hihat": [1, 0, 1, 0] * 8, "bass": [1] + [0] * 15 + [1] + [0] * 15}
    p = export_patterns(pats, 124, os.path.join(d, "beat.mid"), bars=2)
    back = import_midi(p)
    same = all(back["patterns"].get(k) and
               [1 if x else 0 for x in back["patterns"][k]] == [1 if x else 0 for x in v]
               for k, v in pats.items() if k in DRUM_MAP)
    print(f"1. Patterns → MIDI → ਵਾਪਸ: BPM {back['bpm']}, drum patterns ਇੱਕੋ ਜਿਹੇ: "
          f"{'✅' if same else '❌'} ({len(back['notes'])} ਨੋਟ, tracks {back['tracks']})")
    mel = [(0, 1), (2, .5), (4, .5), (None, .5), (7, 1), (9, .5), (7, .5), (4, 1), (2, .5), (0, 1)]
    p2 = export_melody(mel, 90, os.path.join(d, "yaman.mid"), sa_midi=62,
                       extra={"alto": [(s + 4 if s is not None else None, du) for s, du in mel]})
    b2 = import_midi(p2, sa_midi=62)
    lead = [n["swar"] for n in b2["notes"] if n["track"] == "melody"]
    print(f"2. ਧੁਨ (Sa=D): {' '.join(lead)} ✅" if lead[:3] == ["Sa", "Re", "Ga"] else f"2. ❌ {lead}")
    try:
        from ai_composer import Arranger
        ar = Arranger("bhangra", "Yaman", "Keharwa", 124, seed=1)
        plan = ar.arrange()
        p3 = export_arrangement(ar, plan, os.path.join(d, "song.mid"))
        b3 = import_midi(p3)
        mk = [m.text for m in mido.MidiFile(p3).tracks[0] if m.type == "marker"]
        print(f"3. ਪੂਰਾ ਗੀਤ: {len(b3['notes'])} ਨੋਟ, {len(mido.MidiFile(p3).tracks)} tracks, "
              f"{mido.MidiFile(p3).length:.0f}s, sections: {' → '.join(mk)} ✅")
    except Exception as e:
        print(f"3. ❌ {e}")

    class FakeEngine:
        samples = {"dhol": 1, "tabla": 1}
        hits = []
        def trigger(self, i, v): self.hits.append(i)
        def load_sample(self, k, a): self.samples[k] = a
    fe = FakeEngine()
    live = MidiLive(fe)
    live.handle(mido.Message("note_on", note=41, velocity=100, channel=9))
    live.handle(mido.Message("note_on", note=50, velocity=90, channel=9))
    print(f"4. ਲਾਈਵ pad → {fe.hits} ✅ | ਜੰਤਰ: {MidiLive.ports()}")
    print(f"5. midi_to_swar(67)={midi_to_swar(67)}, (48)={midi_to_swar(48)}, (73)={midi_to_swar(73)}")
    print("\n✅ MIDI I/O ਤਿਆਰ")
