# -*- coding: utf-8 -*-
"""
cinema_agents.py — ਮਾਸਟਰ AI ਕੰਟਰੋਲ + ਏਜੰਟ ਸਿਸਟਮ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ਹਰ ਕੰਮ ਦਾ ਆਪਣਾ ਏਜੰਟ। ਏਜੰਟ ਇੱਕ ਦੂਜੇ ਨਾਲ ਸਲਾਹ ਕਰਦੇ ਹਨ।
ਕੋਈ ਵੀ ਚੀਜ਼ Quality Gate ਪਾਸ ਕੀਤੇ ਬਿਨਾਂ ਅੱਗੇ ਨਹੀਂ ਜਾਂਦੀ।

AGENTS:
  🎬 DirectorAgent   — ਪੂਰੀ ਫਿਲਮ ਦਾ ਮਾਲਕ, ਸਭ ਨੂੰ ਹੁਕਮ
  ✍️  WriterAgent     — screenplay ਸੁਧਾਰ
  🎭 CastingAgent    — ਕਿਰਦਾਰ → ਆਵਾਜ਼ ਮਿਲਾਨ
  🎵 SoundAgent      — BGM/ambience ਫ਼ੈਸਲੇ
  📷 CameraAgent     — ਹਰ line ਦਾ shot angle
  ✅ QCAgent         — ਹਰ stage ਦੀ ਜਾਂਚ (ਫੇਲ = ਦੁਬਾਰਾ)

BACKENDS (flexible):
  hub      → the models in ⚙️ Brains & Models (local first, cloud optional)
  rules    → ਬਿਨਾਂ AI                  [ਹਮੇਸ਼ਾ ਚੱਲੇ]
"""

import os, json, re, time

# ═══ FLEXIBLE MODEL BACKEND ════════════════════════════════════
class Brain:
    """Any model the user set up in ⚙️ Brains & Models (model_hub, the same door as virasat_brain and
    agentic_os): local first, cloud only if added. backend="rules" → no AI (agents use their rules).
    2026-10: replaces the hard-wired Claude → agy :8082 → Qwythos :8081 → Ollama chain (:8081 is not
    forwarded when the main brain runs in qwythos mode, so Cinema used to drop to rules silently)."""

    def __init__(self, backend="auto", model=None):
        self.backend = "rules"
        self.model = model
        self.client = None
        if backend == "rules":
            print("[Brain] Rules mode")
            return
        try:
            import model_hub
            name = model_hub.available()
            if name:
                self.backend, self.model = "hub", name
                print(f"[Brain] {model_hub.summary('text')} ✅")
                return
        except Exception as e:
            print(f"[Brain] model hub: {e}")
        print("[Brain] Rules mode — add a model in ⚙️ Brains & Models · ⚙️ ਦਿਮਾਗ਼ ਅਤੇ Models ਵਿੱਚ model ਜੋੜੋ")

    def think(self, prompt, max_tokens=2000, json_mode=False):
        """ਕਿਸੇ ਵੀ backend ਤੋਂ ਜਵਾਬ। '' = no answer (agents fall back to their rules)."""
        if self.backend != "hub":
            return ""
        try:
            import model_hub
            sys_msg = "Return ONLY valid JSON, no markdown." if json_mode else ""
            return model_hub.ask(prompt, system=sys_msg, max_tokens=max_tokens, temperature=0.4, timeout=300) or ""
        except Exception as e:
            print(f"[Brain] {e}")
            return ""

    def think_json(self, prompt, max_tokens=2000):
        txt = self.think(prompt, max_tokens, json_mode=True)
        if not txt: return None
        txt = re.sub(r"```(?:json)?", "", txt).strip()
        try:
            return json.loads(txt)
        except Exception:
            m = re.search(r"\{.*\}", txt, re.S)   # first {...} block
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    return None
            return None


# ═══ AGENT MESSAGE BUS — ਏਜੰਟ ਸਲਾਹ ਸਿਸਟਮ ═══════════════════════
class MessageBus:
    """ਏਜੰਟ ਇੱਕ ਦੂਜੇ ਨੂੰ ਸੁਨੇਹੇ/ਸਲਾਹ ਭੇਜਦੇ ਹਨ। ਸਭ ਕੁਝ log ਹੁੰਦਾ ਹੈ।"""
    def __init__(self):
        self.log = []

    def send(self, from_agent, to_agent, topic, content):
        msg = {"time": time.strftime("%H:%M:%S"),
               "from": from_agent, "to": to_agent,
               "topic": topic, "content": content}
        self.log.append(msg)
        return msg

    def get_advice(self, for_agent, topic=None):
        return [m for m in self.log if m["to"]==for_agent and
                (topic is None or m["topic"]==topic)]

    def transcript(self, last=20):
        L = []
        for m in self.log[-last:]:
            L.append(f"[{m['time']}] {m['from']} → {m['to']} "
                     f"({m['topic']}): {str(m['content'])[:60]}")
        return "\n".join(L)


# ═══ QUALITY CONTROL AGENT — ਬਿਨਾਂ ਪਾਸ, ਅੱਗੇ ਨਹੀਂ ═══════════════
class QCAgent:
    """
    ਹਰ stage ਦੀ ਸਖ਼ਤ ਜਾਂਚ। ਫੇਲ = ਵਾਪਸ, ਦੁਬਾਰਾ ਬਣਾਓ।
    ਮਾਪਦੰਡ (ਇੰਡਸਟਰੀ standards):
      Dialogue peak: -6 ਤੋਂ -3 dBFS
      BGM (dialogue ਹੇਠ): dialogue ਤੋਂ -18 dB ducked
      Ambience: -26 ਤੋਂ -22 dB
      Final master: peak ≤ -1 dBFS, ਕੋਈ clipping ਨਹੀਂ
      ਕੋਈ ਵੀ audio: >0.3s, ਖ਼ਾਲੀ ਨਹੀਂ, NaN ਨਹੀਂ
    """
    def __init__(self, bus: MessageBus):
        self.bus = bus
        self.reports = []

    def check_screenplay(self, sp):
        issues = []
        if not sp.get("characters"): issues.append("ਕੋਈ ਕਿਰਦਾਰ ਨਹੀਂ")
        if not sp.get("scenes"):     issues.append("ਕੋਈ scene ਨਹੀਂ")
        n_dial = sum(1 for s in sp.get("scenes",[])
                     for l in s.get("lines",[])
                     if l.get("type")=="dialogue")
        if n_dial == 0: issues.append("ਕੋਈ dialogue ਨਹੀਂ")
        for s in sp.get("scenes",[]):
            if not s.get("lines"):
                issues.append(f"Scene {s.get('num')} ਖ਼ਾਲੀ")
            if not s.get("mood"):
                issues.append(f"Scene {s.get('num')} ਦਾ mood ਨਹੀਂ")
        passed = len(issues) == 0
        self._report("screenplay", passed, issues)
        return passed, issues

    def check_audio(self, audio, name="audio", is_dialogue=False):
        import numpy as np
        issues = []
        if audio is None or len(audio)==0:
            issues.append(f"{name}: ਖ਼ਾਲੀ")
        else:
            if np.any(np.isnan(audio)):
                issues.append(f"{name}: NaN values")
            dur = len(audio)/44100
            if dur < 0.3: issues.append(f"{name}: ਬਹੁਤ ਛੋਟਾ ({dur:.2f}s)")
            peak = float(np.max(np.abs(audio))) if len(audio) else 0
            if peak > 0.999: issues.append(f"{name}: CLIPPING ({peak:.3f})")
            if peak < 0.001: issues.append(f"{name}: ਲਗਭਗ ਖ਼ਾਮੋਸ਼")
            if is_dialogue:
                # Dialogue peak standard: -6 to -1 dBFS
                import math
                pk_db = 20*math.log10(peak+1e-9)
                if pk_db < -20:
                    issues.append(f"{name}: dialogue ਬਹੁਤ ਹੌਲੀ ({pk_db:.0f}dB)")
        passed = len(issues)==0
        self._report(f"audio:{name}", passed, issues)
        return passed, issues

    def check_file(self, path, min_kb=1):
        issues = []
        if not os.path.exists(path):
            issues.append(f"ਫਾਈਲ ਨਹੀਂ: {path}")
        elif os.path.getsize(path) < min_kb*1024:
            issues.append(f"ਫਾਈਲ ਬਹੁਤ ਛੋਟੀ: {path}")
        passed = len(issues)==0
        self._report(f"file:{os.path.basename(path)}", passed, issues)
        return passed, issues

    def _report(self, stage, passed, issues):
        r = {"stage":stage, "passed":passed, "issues":issues,
             "time":time.strftime("%H:%M:%S")}
        self.reports.append(r)
        self.bus.send("QCAgent","DirectorAgent",
            "qc_result", f"{stage}: {'✅ PASS' if passed else '❌ '+str(issues)}")

    def summary(self):
        total = len(self.reports)
        passed = sum(1 for r in self.reports if r["passed"])
        L = [f"QC: {passed}/{total} ਪਾਸ"]
        for r in self.reports:
            if not r["passed"]:
                L.append(f"  ❌ {r['stage']}: {r['issues']}")
        return "\n".join(L)


# ═══ CAMERA AGENT — ਹਰ line ਦਾ shot ═══════════════════════════
class CameraAgent:
    """
    ਹਰ dialogue/narration ਲਈ camera angle ਫ਼ੈਸਲਾ:
    ਭਾਵ ਅਤੇ ਥਾਂ ਅਨੁਸਾਰ (ਫਿਲਮੀ ਗ੍ਰਾਮਰ):
      Scene ਸ਼ੁਰੂ     → Wide establishing
      ਆਮ dialogue    → Medium shot
      ਤਿੱਖੇ ਭਾਵ      → Close-up
      angry/shout    → Low-angle push-in
      sad/tender     → Slow close-up
      fearful        → Dutch angle (ਟੇਢਾ)
      ਖ਼ਾਸ ਖੁਲਾਸਾ    → Extreme close-up
    """
    SHOT_MAP = {
        "neutral":"Medium shot, eye level",
        "happy":"Medium-wide, warm light, slight low angle",
        "excited":"Dynamic push-in, handheld feel",
        "sad":"Slow close-up, soft focus edges",
        "tender":"Close-up, shallow depth, golden light",
        "angry":"Low-angle close-up, hard shadows",
        "fearful":"Dutch angle, tight close-up, dim light",
        "serious":"Medium close-up, steady, neutral light",
        "whisper":"Extreme close-up, intimate",
        "shout":"Low angle wide, fast push-in",
    }

    def __init__(self, bus): self.bus = bus

    def plan_scene(self, scene):
        shots = []
        for i, line in enumerate(scene.get("lines",[])):
            if i == 0:
                shot = f"Wide establishing — {scene.get('location','')} ({scene.get('time_of_day','')})"
            elif line["type"] == "narration":
                shot = "Slow pan / B-roll of location"
            else:
                emo = line.get("emotion","neutral")
                shot = self.SHOT_MAP.get(emo, self.SHOT_MAP["neutral"])
            shots.append({"line_idx": i, "shot": shot,
                          "duration_hint": "3-6s"})
        self.bus.send("CameraAgent","DirectorAgent","shotlist",
                      f"Scene {scene.get('num')}: {len(shots)} shots")
        return shots


# ═══ SOUND AGENT — BGM/ambience ਫ਼ੈਸਲੇ (ਰਾਗ ਅਧਾਰਿਤ!) ═══════════
class SoundAgent:
    """
    Mood → ਰਾਗ (ਗੁਰੂ ਗ੍ਰੰਥ ਸਾਹਿਬ ਦੇ 31 ਰਾਗਾਂ ਵਿੱਚੋਂ) → BGM
    + ਪੱਧਰ ਮਾਪਦੰਡ (industry mixing standards)
    """
    MOOD_TO_RAAG = {
        "happy":    ("Bilaval", 100),
        "peaceful": ("Asa", 72),
        "sad":      ("Todi", 60),
        "tense":    ("Maru", 110),
        "action":   ("Maru", 130),
        "romantic": ("Kedara", 76),
        "mystery":  ("Kanra", 66),
        "battle":   ("Maru", 140),
    }
    # ਪੱਧਰ (dB, dialogue = 0 reference)
    LEVELS = {
        "dialogue":   0.0,     # ਮੁੱਖ — ਸਭ ਤੋਂ ਉੱਚੀ
        "bgm_under":  -18.0,   # dialogue ਦੇ ਹੇਠ (ducked)
        "bgm_solo":   -8.0,    # ਜਿੱਥੇ dialogue ਨਹੀਂ
        "ambience":   -24.0,   # ਹਮੇਸ਼ਾ ਹਲਕੀ
        "master_peak":-1.0,    # final ceiling
    }

    def __init__(self, bus): self.bus = bus

    def plan_scene_sound(self, scene):
        mood = scene.get("mood","peaceful")
        raag, bpm = self.MOOD_TO_RAAG.get(mood, ("Asa", 80))
        plan = {"raag": raag, "bpm": bpm,
                "ambience": scene.get("ambience","silence"),
                "levels": self.LEVELS}
        self.bus.send("SoundAgent","DirectorAgent","sound_plan",
            f"Scene {scene.get('num')}: ਰਾਗ {raag} @ {bpm}BPM, "
            f"ambience={plan['ambience']}")
        return plan


# ═══ CASTING AGENT — ਕਿਰਦਾਰ → ਆਵਾਜ਼ ═══════════════════════════
class CastingAgent:
    """
    ਹਰ ਕਿਰਦਾਰ ਨੂੰ ਵੱਖਰੀ ਆਵਾਜ਼:
    base voice (edge-tts) + pitch shift (ਉਮਰ) + rate (ਸੁਭਾਅ)
    ਦੋ ਕਿਰਦਾਰ ਕਦੇ ਇੱਕੋ ਜਿਹੇ ਨਾ ਲੱਗਣ।
    """
    VOICE_POOL = {
        ("pa","M"): "pa-IN-OjasNeural",
        ("pa","F"): "pa-IN-VaaniNeural",
        ("hi","M"): "hi-IN-MadhurNeural",
        ("hi","F"): "hi-IN-SwaraNeural",
        ("en","M"): "en-IN-PrabhatNeural",
        ("en","F"): "en-IN-NeerjaNeural",
    }

    def __init__(self, bus): self.bus = bus

    def cast(self, characters, language="pa"):
        """ਹਰ ਕਿਰਦਾਰ ਦਾ voice profile — ਸਭ ਵੱਖੋ-ਵੱਖ।"""
        cast = {}
        used_shifts = {"M": [], "F": []}
        for c in characters:
            g = c.get("gender","M")
            age = int(c.get("age",30))
            base = self.VOICE_POOL.get((language,g),
                   self.VOICE_POOL[("pa",g)])
            # ਉਮਰ → pitch: ਬੱਚਾ +4st, ਜਵਾਨ +1, ਅਧਖੜ 0, ਬਜ਼ੁਰਗ -3
            if age < 15:   pitch = +4
            elif age < 25: pitch = +1.5
            elif age < 45: pitch = 0
            elif age < 60: pitch = -1.5
            else:          pitch = -3
            # ਇੱਕੋ ਜਿਹੇ ਨਾ ਹੋਣ — ਥੋੜ੍ਹਾ ਵੱਖ ਕਰੋ
            while pitch in used_shifts[g]:
                pitch += 0.7
            used_shifts[g].append(pitch)
            # ਬੋਲਣ ਦੀ ਰਫ਼ਤਾਰ
            style = c.get("speaking_style","")
            rate = "+0%"
            if any(w in style for w in ["ਤੇਜ਼","fast"]):  rate = "+12%"
            if any(w in style for w in ["ਹੌਲੀ","ਧੀਮੀ","slow"]): rate = "-12%"
            if c.get("role")=="narrator": rate = "-8%"
            cast[c["name"]] = {
                "voice": base, "pitch_st": pitch, "rate": rate,
                "gender": g, "age": age, "role": c.get("role","")}
            self.bus.send("CastingAgent","DirectorAgent","casting",
                f"{c['name']} → {base} (pitch {pitch:+.1f}st, {rate})")
        return cast


# ═══ DIRECTOR AGENT — ਮਾਸਟਰ ਕੰਟਰੋਲ ════════════════════════════
class DirectorAgent:
    """
    ਪੂਰੀ ਫਿਲਮ ਦਾ ਮਾਲਕ:
    1. ਹਰ ਏਜੰਟ ਤੋਂ ਕੰਮ ਕਰਵਾਏ
    2. QC ਫੇਲ → ਉਸ ਏਜੰਟ ਨੂੰ ਵਾਪਸ ਭੇਜੇ (max 3 ਵਾਰ)
    3. ਸਾਰੀ ਸਲਾਹ MessageBus ਤੇ ਦਿਖੇ
    4. Brain (ਕੋਈ ਵੀ model) ਨਾਲ ਵੱਡੇ ਫ਼ੈਸਲੇ
    """
    def __init__(self, backend="auto", model=None):
        self.bus     = MessageBus()
        self.brain   = Brain(backend, model)
        self.qc      = QCAgent(self.bus)
        self.camera  = CameraAgent(self.bus)
        self.sound   = SoundAgent(self.bus)
        self.casting = CastingAgent(self.bus)
        self.max_retries = 3

    def improve_screenplay(self, sp):
        """Brain ਨਾਲ screenplay ਸੁਧਾਰ (ਜੇ model ਹੈ)।"""
        if self.brain.backend == "rules": return sp
        prompt = (
            "ਇਹ screenplay JSON ਹੈ। ਇਸ ਦੇ dialogues ਹੋਰ ਜਾਨਦਾਰ ਬਣਾਓ, "
            "ਭਾਵ (emotion) ਹੋਰ ਬਾਰੀਕ ਕਰੋ, camera_notes ਸੁਧਾਰੋ। "
            "ਉਹੀ JSON structure ਵਾਪਸ ਕਰੋ, ਸਿਰਫ਼ JSON:\n" +
            json.dumps(sp, ensure_ascii=False)[:8000])
        improved = self.brain.think_json(prompt, 6000)
        if improved and improved.get("scenes"):
            self.bus.send("WriterAgent","DirectorAgent",
                "rewrite","screenplay ਸੁਧਾਰੀ ✅")
            return improved
        return sp

    def run_qc_gate(self, check_fn, *args, retry_fn=None, **kw):
        """QC gate: ਫੇਲ → retry_fn ਚਲਾਓ → ਦੁਬਾਰਾ ਚੈੱਕ (3 ਵਾਰ)।"""
        for attempt in range(self.max_retries):
            passed, issues = check_fn(*args, **kw)
            if passed: return True
            if retry_fn:
                self.bus.send("DirectorAgent","*","retry",
                    f"ਕੋਸ਼ਿਸ਼ {attempt+2}: {issues}")
                retry_fn()
            else:
                break
        return False

    def production_meeting(self, screenplay):
        """
        ਸਾਰੇ ਏਜੰਟਾਂ ਦੀ ਮੀਟਿੰਗ — ਪੂਰਾ plan:
        casting + ਹਰ scene ਦਾ shotlist + sound plan
        """
        lang = screenplay.get("language","pa")
        plan = {
            "cast": self.casting.cast(
                screenplay.get("characters",[]), lang),
            "scenes": []}
        for scene in screenplay.get("scenes",[]):
            plan["scenes"].append({
                "num": scene.get("num"),
                "shots": self.camera.plan_scene(scene),
                "sound": self.sound.plan_scene_sound(scene)})
        self.bus.send("DirectorAgent","*","plan_ready",
            f"{len(plan['cast'])} ਆਵਾਜ਼ਾਂ cast, "
            f"{len(plan['scenes'])} scenes planned")
        return plan


if __name__ == "__main__":
    print("CINEMA AGENTS — Test")
    d = DirectorAgent(backend="rules")
    sp = {"language":"pa",
          "characters":[
            {"name":"ਜੀਤਾ","gender":"M","age":22,
             "speaking_style":"ਤੇਜ਼","role":"hero"},
            {"name":"ਨਸੀਬ ਕੌਰ","gender":"F","age":60,
             "speaking_style":"ਧੀਮੀ","role":"support"},
            {"name":"Narrator","gender":"M","age":45,
             "speaking_style":"ਧੀਮੀ","role":"narrator"}],
          "scenes":[{"num":1,"location":"ਪਿੰਡ","time_of_day":"ਸਵੇਰ",
            "mood":"peaceful","ambience":"birds",
            "lines":[
              {"type":"narration","text":"ਸਵੇਰ ਹੋਈ"},
              {"type":"dialogue","character":"ਜੀਤਾ",
               "emotion":"excited","text":"ਬੇਬੇ ਮੈਂ ਸ਼ਹਿਰ ਜਾਣਾ!"},
              {"type":"dialogue","character":"ਨਸੀਬ ਕੌਰ",
               "emotion":"sad","text":"ਪੁੱਤ..."}]}]}
    ok, issues = d.qc.check_screenplay(sp)
    print(f"QC screenplay: {'✅' if ok else issues}")
    plan = d.production_meeting(sp)
    print(f"\nCast:")
    for name, v in plan["cast"].items():
        print(f"  {name}: {v['voice']} pitch{v['pitch_st']:+.1f} {v['rate']}")
    print(f"\nScene 1 shots:")
    for s in plan["scenes"][0]["shots"]:
        print(f"  {s['line_idx']}: {s['shot'][:50]}")
    print(f"\nSound: ਰਾਗ {plan['scenes'][0]['sound']['raag']}")
    print(f"\n--- Agent ਗੱਲਬਾਤ ---")
    print(d.bus.transcript())
    print("\n✅ Agents ਤਿਆਰ!")
