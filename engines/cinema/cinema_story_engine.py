# -*- coding: utf-8 -*-
"""
cinema_story_engine.py — ਅਮ੍ਰਿਤ ਸਿਨੇਮਾ: ਸਟੋਰੀ → ਸਕ੍ਰੀਨਪਲੇ
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Text story / PDF / idea → ਪੂਰੀ structured screenplay:
  • Scenes (ਥਾਂ, ਸਮਾਂ, mood)
  • Characters (ਉਮਰ, ਲਿੰਗ, ਸੁਭਾਅ, ਬੋਲਣ ਦਾ ਢੰਗ)
  • Dialogues (ਭਾਵ ਨਾਲ: ਗੁੱਸਾ, ਖੁਸ਼ੀ, ਦੁੱਖ, ਡਰ...)
  • Narration (ਸੂਤਰਧਾਰ)

2 ways:
  1. The models in ⚙️ Brains & Models (local first; Gemini/Claude/OpenAI only if you add them)
  2. Rule-based parser → no AI, offline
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

import os, re, json, time

EMOTIONS = ["neutral","happy","sad","angry","fearful",
            "excited","tender","serious","whisper","shout"]

SCREENPLAY_PROMPT = """ਤੁਸੀਂ ਇੱਕ ਮਹਾਨ ਫਿਲਮ ਲੇਖਕ ਹੋ। ਹੇਠਲੀ ਕਹਾਣੀ ਨੂੰ ਪੂਰੀ screenplay ਵਿੱਚ ਬਦਲੋ।

ਸਿਰਫ਼ ਇਹ JSON ਵਾਪਸ ਕਰੋ (ਹੋਰ ਕੁਝ ਨਹੀਂ):
{
 "title": "ਫਿਲਮ ਦਾ ਨਾਮ",
 "logline": "ਇੱਕ ਲਾਈਨ ਸਾਰ",
 "language": "pa|hi|en",
 "characters": [
   {"name":"ਨਾਮ","gender":"M|F","age":25,
    "personality":"ਸੁਭਾਅ","speaking_style":"ਹੌਲੀ/ਤੇਜ਼/ਗਰਜਵੀਂ...",
    "dress":"ਪਹਿਰਾਵਾ","role":"hero|villain|support|narrator"}
 ],
 "scenes": [
   {"num":1,"location":"ਥਾਂ","time_of_day":"ਸਵੇਰ/ਦੁਪਹਿਰ/ਸ਼ਾਮ/ਰਾਤ",
    "mood":"happy|sad|tense|romantic|action|peaceful|mystery",
    "ambience":"rain|wind|market|night|birds|river|crowd|silence|battle",
    "camera_notes":"ਸ਼ਾਟ ਦੇ ਸੁਝਾਅ",
    "lines":[
      {"type":"narration","text":"..."},
      {"type":"dialogue","character":"ਨਾਮ","emotion":"happy|sad|angry|fearful|excited|tender|serious|neutral","text":"..."}
    ]}
 ]
}

ਧਿਆਨ:
- ਹਰ ਕਿਰਦਾਰ ਦੀ ਵੱਖਰੀ ਪਛਾਣ, ਉਮਰ, ਬੋਲੀ ਦਾ ਢੰਗ
- ਭਾਵ (emotion) ਹਰ dialogue ਨਾਲ ਜ਼ਰੂਰ
- ਕਹਾਣੀ ਦੀ ਭਾਸ਼ਾ ਵਿੱਚ ਹੀ dialogues (ਪੰਜਾਬੀ ਕਹਾਣੀ → ਪੰਜਾਬੀ dialogues)
- 3-8 scenes, ਹਰ scene ਵਿੱਚ narration + dialogues

ਕਹਾਣੀ:
"""


class StoryEngine:
    """ਸਟੋਰੀ → Screenplay JSON"""

    def __init__(self, api_key=None):
        if api_key:                       # old style: store the key, add Claude to ⚙️ Brains & Models
            try:
                import model_hub
                model_hub.set_key("anthropic", api_key)
                model_hub.ensure_connection("claude")
            except Exception as e:
                print(f"[Cinema] key: {e}")

    # ── INPUT LOADERS ─────────────────────────────────────────
    def load_story(self, source):
        """Text file / PDF / ਸਿੱਧਾ text — ਸਭ ਚੱਲੇ।"""
        if os.path.exists(source):
            ext = os.path.splitext(source)[1].lower()
            if ext == ".pdf":
                return self._load_pdf(source)
            with open(source, encoding="utf-8") as f:
                return f.read()
        return source   # ਸਿੱਧਾ text/idea

    def _load_pdf(self, path):
        try:
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                return "\n".join(p.extract_text() or ""
                                 for p in pdf.pages)
        except ImportError:
            try:
                from pypdf import PdfReader
                r = PdfReader(path)
                return "\n".join(p.extract_text() or ""
                                 for p in r.pages)
            except ImportError:
                return ""

    # ── MAIN: STORY → SCREENPLAY ──────────────────────────────
    def to_screenplay(self, story_source, progress_cb=None):
        if progress_cb: progress_cb(5, "📖 ਕਹਾਣੀ ਪੜ੍ਹ ਰਿਹਾ ਹਾਂ...")
        story = self.load_story(story_source)
        if not story.strip():
            return {"error":"ਕਹਾਣੀ ਖ਼ਾਲੀ ਹੈ"}

        sp = self._via_local_brain(story, progress_cb)
        if sp:
            return sp
        return self._via_rules(story, progress_cb)

    def _via_local_brain(self, story, progress_cb=None):
        """The user's models (⚙️ Brains & Models) write the screenplay JSON; rules on bad JSON."""
        try:
            from virasat_brain import ask_json
        except Exception:
            return None
        if progress_cb: progress_cb(20, "🎬 AI ਨਾਲ screenplay ਲਿਖ ਰਿਹਾ ਹਾਂ · writing the screenplay…")
        sp = ask_json(SCREENPLAY_PROMPT + story[:9000], max_tokens=3500, timeout=420)
        if not isinstance(sp, dict) or not sp.get("scenes") or not sp.get("characters"):
            if progress_cb: progress_cb(30, "⚠️ AI JSON ਅਧੂਰਾ — rule-based ਵਰਤ ਰਿਹਾ ਹਾਂ")
            return None
        for sc in sp["scenes"]:
            sc.setdefault("lines", []); sc.setdefault("mood", "peaceful"); sc.setdefault("ambience", "silence")
        try:
            from virasat_brain import LAST_BACKEND
            sp["_brain"] = LAST_BACKEND.get("name") or "ai"
        except Exception:
            sp["_brain"] = "ai"
        if progress_cb: progress_cb(60, f"✅ '{sp.get('title','')}' — {len(sp['characters'])} ਕਿਰਦਾਰ, {len(sp['scenes'])} scenes")
        return sp

    # ── RULE-BASED PARSER (offline) ───────────────────────────
    def _via_rules(self, story, progress_cb=None):
        """
        ਬਿਨਾਂ API: ਕਹਾਣੀ ਵਿੱਚੋਂ ਕਿਰਦਾਰ, dialogues, scenes ਲੱਭੋ।
        Patterns: "ਨਾਮ: ..." ਜਾਂ "ਨਾਮ ਨੇ ਕਿਹਾ" ਜਾਂ quotes.
        """
        if progress_cb: progress_cb(25,
            "🔍 Rule-based parsing...")

        lang = self._detect_lang(story)
        # 2026-09-03: "ਨਾਮ: ਗੱਲ" lines separated by single newlines were swallowed into one
        # paragraph, so no dialogue was ever detected → QC "ਕੋਈ dialogue ਨਹੀਂ". Split them out.
        story = re.sub(r"\n(?=[ਏ-ੌA-Za-z\u0A00-\u0A7F]{2,15}(?:\s[ਏ-ੌA-Za-z\u0A00-\u0A7F]{2,15})?\s*[:：])", "\n\n", story)
        paragraphs = [p.strip() for p in
                      re.split(r"\n\s*\n", story) if p.strip()]

        # ਕਿਰਦਾਰ ਲੱਭੋ: "Name: dialogue" ਜਾਂ ਨਾਮ ਨੇ ਕਿਹਾ
        char_names = set()
        for p in paragraphs:
            for m in re.finditer(
                r"^([ਏ-ੌA-Za-z\u0A00-\u0A7F]{2,15}(?:\s[ਏ-ੌA-Za-z\u0A00-\u0A7F]{2,15})?)\s*[:：]", p,
                re.MULTILINE):
                char_names.add(m.group(1).strip())
            for m in re.finditer(
                r"([ਏ-ੌA-Za-z\u0A00-\u0A7F]{2,15}(?:\s[ਏ-ੌA-Za-z\u0A00-\u0A7F]{2,15})?)\s*ਨੇ\s*(ਕਿਹਾ|ਆਖਿਆ|ਬੋਲਿਆ|ਪੁੱਛਿਆ)",
                p):
                char_names.add(m.group(1).strip())

        # Characters ਬਣਾਓ (rotating gender/age ਅੰਦਾਜ਼ੇ ਨਾਲ)
        characters = [{"name":"Narrator","gender":"M","age":45,
                       "personality":"ਗੰਭੀਰ ਸੂਤਰਧਾਰ",
                       "speaking_style":"ਧੀਮੀ, ਡੂੰਘੀ",
                       "dress":"", "role":"narrator"}]
        genders = ["M","F"]; ages = [28, 24, 55, 35, 16, 60]
        for i, name in enumerate(sorted(char_names)[:8]):
            characters.append({
                "name": name,
                "gender": genders[i % 2],
                "age": ages[i % len(ages)],
                "personality": "ਕਹਾਣੀ ਦਾ ਕਿਰਦਾਰ",
                "speaking_style": "ਸੁਭਾਵਿਕ",
                "dress": "", "role": "support" if i else "hero"})

        # Scenes: ~3 paragraphs = 1 scene
        moods = ["peaceful","tense","happy","sad","action","mystery"]
        ambs  = ["birds","wind","night","market","river","silence"]
        scenes = []
        chunk = max(1, len(paragraphs)//6) or 1
        scene_paras = [paragraphs[i:i+chunk]
                       for i in range(0, len(paragraphs), chunk)][:8]

        for si, paras in enumerate(scene_paras):
            lines = []
            for p in paras:
                # Dialogue "Name: text"
                dm = re.match(
                    r"^([ਏ-ੌA-Za-z\u0A00-\u0A7F]{2,15}(?:\s[ਏ-ੌA-Za-z\u0A00-\u0A7F]{2,15})?)\s*[:：]\s*(.+)",
                    p, re.DOTALL)
                if dm and dm.group(1) in char_names:
                    emotion = self._guess_emotion(dm.group(2))
                    lines.append({"type":"dialogue",
                        "character":dm.group(1),
                        "emotion":emotion,
                        "text":dm.group(2).strip()[:500]})
                else:
                    # Quotes ਵਾਲੇ dialogues ਕੱਢੋ
                    quotes = re.findall(r'[""«]([^""»]{5,300})[""»]', p)
                    narr = re.sub(r'[""«][^""»]+[""»]', '', p).strip()
                    if narr:
                        lines.append({"type":"narration",
                                      "text":narr[:600]})
                    for q in quotes:
                        speaker = characters[1]["name"] \
                            if len(characters)>1 else "Narrator"
                        lines.append({"type":"dialogue",
                            "character":speaker,
                            "emotion":self._guess_emotion(q),
                            "text":q.strip()})
            if not lines: continue
            scenes.append({
                "num": si+1,
                "location": f"Scene {si+1}",
                "time_of_day": ["ਸਵੇਰ","ਦੁਪਹਿਰ","ਸ਼ਾਮ","ਰਾਤ"][si%4],
                "mood": moods[si % len(moods)],
                "ambience": ambs[si % len(ambs)],
                "camera_notes": "Wide establishing → close-ups on dialogue",
                "lines": lines})

        title = paragraphs[0][:40] if paragraphs else "ਕਹਾਣੀ"
        if progress_cb: progress_cb(60,
            f"✅ {len(characters)} ਕਿਰਦਾਰ, {len(scenes)} scenes")
        return {"title": title, "logline":"", "language": lang,
                "characters": characters, "scenes": scenes}

    def _detect_lang(self, text):
        gurmukhi = len(re.findall(r"[\u0A00-\u0A7F]", text))
        devanagari = len(re.findall(r"[\u0900-\u097F]", text))
        if gurmukhi > 50: return "pa"
        if devanagari > 50: return "hi"
        return "en"

    def _guess_emotion(self, text):
        t = text.lower()
        if "!" in text and "?" not in text:
            if any(w in t for w in ["ਨਹੀਂ","ਛੱਡ","ਦਫ਼ਾ","no!","stop"]):
                return "angry"
            return "excited"
        if any(w in t for w in ["ਰੋ","ਦੁੱਖ","ਹੰਝੂ","sad","cry","ਮੌਤ"]):
            return "sad"
        if any(w in t for w in ["ਡਰ","fear","ਭੱਜ","ਬਚਾ"]):
            return "fearful"
        if any(w in t for w in ["ਪਿਆਰ","ਸੋਹਣ","love","ਦਿਲ"]):
            return "tender"
        if any(w in t for w in ["ਹਾਹਾ","ਖੁਸ਼","ਵਧਾਈ","happy"]):
            return "happy"
        if "?" in text: return "serious"
        return "neutral"

    # ── SAVE / FORMAT ─────────────────────────────────────────
    def save(self, screenplay, path="screenplay.json"):
        with open(path,"w",encoding="utf-8") as f:
            json.dump(screenplay, f, indent=2, ensure_ascii=False)
        return path

    def format_screenplay(self, sp):
        L = ["═"*56, f"  🎬 {sp.get('title','')}", "═"*56]
        if sp.get("logline"): L.append(f"  {sp['logline']}")
        L.append(f"\n  ਕਿਰਦਾਰ ({len(sp.get('characters',[]))}):")
        for c in sp.get("characters",[]):
            L.append(f"    • {c['name']} ({c['gender']},{c['age']}) "
                     f"— {c.get('personality','')[:30]} [{c.get('role','')}]")
        L.append(f"\n  Scenes ({len(sp.get('scenes',[]))}):")
        for s in sp.get("scenes",[]):
            n_d = sum(1 for l in s["lines"] if l["type"]=="dialogue")
            L.append(f"    {s['num']}. {s['location']} "
                     f"({s['time_of_day']}, {s['mood']}) "
                     f"— {n_d} dialogues, ambience: {s['ambience']}")
        L.append("═"*56)
        return "\n".join(L)


if __name__ == "__main__":
    print("CINEMA STORY ENGINE — Test")
    se = StoryEngine()
    test_story = """ਪਿੰਡ ਦੀ ਫਿਰਨੀ ਤੇ ਸਵੇਰ ਹੋਈ। ਬੇਬੇ ਨਸੀਬ ਕੌਰ ਵਿਹੜੇ ਵਿੱਚ ਦੁੱਧ ਰਿੜਕ ਰਹੀ ਸੀ।

ਜੀਤਾ: ਬੇਬੇ, ਮੈਂ ਸ਼ਹਿਰ ਜਾਣਾ! ਮੈਂ ਗਾਇਕ ਬਣਨਾ!

ਨਸੀਬ ਕੌਰ: ਪੁੱਤ, ਤੇਰੇ ਬਾਪੂ ਦਾ ਸੁਪਨਾ ਵੀ ਇਹੀ ਸੀ... ਪਰ ਜ਼ਮਾਨਾ ਬੜਾ ਔਖਾ।

ਜੀਤੇ ਨੇ ਬੇਬੇ ਦੇ ਪੈਰੀਂ ਹੱਥ ਲਾਇਆ। "ਤੇਰਾ ਅਸ਼ੀਰਵਾਦ ਹੋਵੇ ਤਾਂ ਸਭ ਸੌਖਾ।"

ਰਾਤ ਨੂੰ ਗੱਡੀ ਚੜ੍ਹ ਗਿਆ। ਪਿੱਛੇ ਪਿੰਡ ਦੀਆਂ ਬੱਤੀਆਂ ਟਿਮ ਟਿਮ ਕਰਦੀਆਂ ਰਹੀਆਂ।"""
    sp = se.to_screenplay(test_story, print)
    print(se.format_screenplay(sp))
    se.save(sp, "/tmp/test_screenplay.json")
    print("\n✅ Story Engine ਤਿਆਰ!")
