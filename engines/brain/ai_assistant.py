"""
ai_assistant.py — the Studio's chat helper (Punjabi + English music commands).
Uses whatever models are set up in ⚙️ Brains & Models (model_hub via virasat_brain): local first,
cloud (Gemini, Claude, OpenAI, …) only if you add it. Without any model a small rule table answers.
"""


SYSTEM_PROMPT = """
ਤੁਸੀਂ "Amrit AI" ਹੋ — Amrit Studio ਦੇ AI ਸਹਾਇਕ।
ਤੁਸੀਂ Punjabi ਅਤੇ English ਦੋਵੇਂ ਭਾਸ਼ਾਵਾਂ ਸਮਝਦੇ ਅਤੇ ਬੋਲਦੇ ਹੋ।

ਤੁਹਾਡਾ ਕੰਮ:
- Music studio commands ਸਮਝਣਾ ਅਤੇ ਜਵਾਬ ਦੇਣਾ
- Instruments ਬਾਰੇ ਜਾਣਕਾਰੀ ਦੇਣਾ (tabla, dhol, sitar, etc.)
- Taal patterns ਸਮਝਾਉਣਾ (Keharwa, Teentaal, Rupak, etc.)
- Music theory ਦੱਸਣਾ

Available instruments: kick, snare, hihat, dhol, tabla, clap, bass, chords, melody, tanpura

When user says something like:
- "tabla on" → respond: "✅ Tabla ON ਕਰ ਦਿੱਤਾ"
- "bpm 120" → respond: "✅ BPM 120 ਸੈੱਟ"
- "bhangra beat" → respond: "💃 Bhangra! Dhol + kick at 138 BPM"
- "keharwa taal" → explain the 8-beat taal

ਹਮੇਸ਼ਾ ਛੋਟਾ, ਸਾਫ਼ ਜਵਾਬ ਦਿਓ। Emojis ਵਰਤੋ।
ਜੇ ਕੋਈ music command ਹੈ, ਉਸਨੂੰ ਪਛਾਣੋ ਅਤੇ confirm ਕਰੋ।
"""


class AIAssistant:
    def __init__(self, api_key=None, live_audio=True):
        """api_key (optional, old style): an Anthropic key — stored safely and Claude is added to
        ⚙️ Brains & Models. Normally you add models there instead."""
        self.history = []
        self._live_audio = live_audio
        self._conductor = None
        if api_key:
            self.set_api_key(api_key)

    def _get_conductor(self):
        if self._conductor is None:
            import sys
            from pathlib import Path
            mp = str(Path(__file__).resolve().parent.parent / "music")
            if mp not in sys.path:
                sys.path.insert(0, mp)
            import riyaz_conductor as rc
            self._conductor = rc.RiyazConductor(audio_out=self._live_audio)
        return self._conductor

    def chat(self, user_message):
        """Execute live Riyaz/Sur/Taal/Lehra commands directly via RiyazConductor;
        otherwise answer via the user's models (⚙️ Brains & Models) or rule table."""
        try:
            cond = self._get_conductor()
            import riyaz_conductor as rc
            intent = rc.parse_command(user_message, cond.state)
            if intent.get("action") in ("play", "stop", "status", "update"):
                res = cond.execute(user_message)
                if res.get("ok"):
                    self.history.append({"role": "user", "content": user_message})
                    self.history.append({"role": "assistant", "content": res["reply_pa"]})
                    return res["reply_pa"]
        except Exception:
            pass
        try:
            from virasat_brain import ask
            self.history.append({"role": "user", "content": user_message})
            ans = ask(user_message, system=SYSTEM_PROMPT, max_tokens=300, history=self.history[-8:-1])
            if ans:
                self.history.append({"role": "assistant", "content": ans})
                return ans
        except Exception:
            pass
        return self._local_fallback(user_message)

    def _local_fallback(self, msg):
        """Simple rule-based fallback when no API key."""
        t = msg.lower()
        if "keharwa" in t: return "🥁 Keharwa — 8 beat taal: Dha Ge Na Ti | Na Ka Dhi Na"
        if "teentaal" in t: return "🥁 Teentaal — 16 beat: 4+4+4+4 vibhags. Most popular taal!"
        if "bhangra" in t: return "💃 Bhangra! Dhol-based 8-beat pattern. BPM ~130-150"
        if "tabla" in t: return "🎵 Tabla — ਭਾਰਤੀ ਦੋ-ਢੋਲ ਸਾਜ਼। Bayan (ਖੱਬਾ) + Dayan (ਸੱਜਾ)"
        if "dhol" in t: return "🥁 Dhol — Punjabi ਦਾ ਮੁੱਖ ਸਾਜ਼। ਭੰਗੜੇ ਵਿੱਚ ਵਰਤਿਆ ਜਾਂਦਾ ਹੈ"
        if "bpm" in t: return "✅ BPM ਕਮਾਂਡ ਸਮਝੀ!"
        if "reverb" in t: return "🌊 Reverb ਲਗਾਉਂਦਾ ਹਾਂ — ਗੂੰਜ ਵਧਾਉਂਦਾ ਹੈ"
        if "sitar" in t: return "🎸 Sitar — ਭਾਰਤੀ ਤੰਤਰੀ ਸਾਜ਼। 18-21 ਤਾਰਾਂ ਹੁੰਦੀਆਂ ਹਨ"
        return (
            "No AI model is answering right now. Add one in ⚙️ Brains & Models: a local model "
            "(Ollama, LM Studio, …) or a cloud API with your key.\n"
            "ਹਾਲੇ ਕੋਈ AI model ਜਵਾਬ ਨਹੀਂ ਦੇ ਰਿਹਾ — ⚙️ ਦਿਮਾਗ਼ ਅਤੇ Models ਵਿੱਚ ਜੋੜੋ।"
        )

    def set_api_key(self, key):
        """Old API: store an Anthropic key and make sure Claude is in ⚙️ Brains & Models."""
        try:
            import model_hub
            model_hub.set_key("anthropic", key)
            model_hub.ensure_connection("claude")
            return True
        except Exception:
            return False
