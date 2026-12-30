"""
lyrics_ai.py — Amrit Studio Lyrics AI
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Uses the models set up in ⚙️ Brains & Models (local first, cloud optional) to generate:
  • Punjabi / Hindi / English / Mixed lyrics
  • Taal-synced syllables (matras)
  • Multiple styles: Bhangra, Sufi, Folk, Romantic, Rap
  • Antara / Mukhda / Chorus sections
  • Export as .txt or .pdf
"""


def _ask(prompt, system="", max_tokens=800):
    """The user's models through virasat_brain → model_hub; None when nothing answers."""
    try:
        from virasat_brain import ask
        return ask(prompt, system=system, max_tokens=max_tokens)
    except Exception:
        return None

LYRIC_SYSTEM = """
ਤੁਸੀਂ ਇੱਕ ਪੰਜਾਬੀ ਸੰਗੀਤ ਲੇਖਕ (lyricist) ਹੋ ਜੋ Bollywood, Punjabi Pop, ਅਤੇ Sufi ਗੀਤ ਲਿਖਦੇ ਹੋ।
You are an expert Punjabi/Hindi/English lyricist who deeply understands:
- Punjabi taal systems (Keharwa, Teentaal, Bhangra 8-beat etc.)
- Gurmukhi script and phonetics
- Classical Indian poetry (doha, ghazal, shabad)
- Modern Punjabi pop, Bhangra, Sufi styles
- Beat/syllable alignment (matras)

When generating lyrics, ALWAYS:
1. Structure with clear sections: [Mukhda/Chorus], [Antara 1], [Antara 2]
2. Show syllable count per line in (brackets)
3. Keep consistent rhyme scheme in each section
4. Write phonetically singable — match vowel sounds to beat stress
5. Offer BOTH Gurmukhi script AND Roman transliteration
6. Stay in requested language/style
7. Keep lines SHORT enough for one musical phrase (max 12 syllables)

Format response EXACTLY as:
═══ [SECTION NAME] ═══
[Line in requested script]
[Roman transliteration]  (syllables: N)

Keep total under 300 words unless asked for longer.
"""


class LyricsAI:
    def __init__(self, api_key=None):
        self.history = []
        if api_key:
            self.set_api_key(api_key)

    def generate(self, prompt, style="Punjabi Folk", taal="Keharwa",
                 language="Punjabi", bpm=90, mood="ਖੁਸ਼ੀ"):
        """
        Generate lyrics based on prompt.
        Returns dict: {mukhda, antara1, antara2, full_text, syllables_per_bar}
        """
        syllables_per_bar = self._calc_syllables(taal, bpm)

        full_prompt = f"""
ਵਿਸ਼ਾ (Topic): {prompt}
ਸ਼ੈਲੀ (Style): {style}
ਤਾਲ (Taal): {taal}
ਭਾਸ਼ਾ (Language): {language}
BPM: {bpm}  → ਇੱਕ ਬਾਰ ਵਿੱਚ ਲਗਭਗ {syllables_per_bar} ਮਾਤਰਾਵਾਂ
ਭਾਵਨਾ (Mood): {mood}

ਉੱਪਰ ਦਿੱਤੀਆਂ ਜਾਣਕਾਰੀਆਂ ਅਨੁਸਾਰ ਗੀਤ ਲਿਖੋ।
Include: 1 Mukhda (chorus) + 2 Antaras.
Each line must be singable in one breath phrase at {bpm} BPM.
"""
        text = _ask(full_prompt, system=LYRIC_SYSTEM, max_tokens=900)
        if text and len(text) > 40:
            return self._parse_lyrics(text, syllables_per_bar)
        return self._local_fallback(prompt, style, language)

    def suggest_words(self, partial_line, taal="Keharwa", language="Punjabi"):
        """Given a partial line, suggest next words that fit the taal."""
        prompt = f"""
ਲਾਈਨ ਅਧੂਰੀ ਹੈ: "{partial_line}"
ਤਾਲ: {taal}, ਭਾਸ਼ਾ: {language}

5 ਸੰਭਵ ਅਗਲੇ ਸ਼ਬਦ ਜਾਂ ਵਾਕਾਂਸ਼ ਦੱਸੋ ਜੋ ਤਾਲ ਵਿੱਚ ਫਿੱਟ ਹੋਣ।
ਸਿਰਫ਼ comma-separated list ਦਿਓ, ਕੋਈ explanation ਨਹੀਂ।
"""
        text = _ask(prompt, max_tokens=100)
        if not text:
            return ["ਦਿਲ", "ਪਿਆਰ", "ਯਾਰ", "ਰਾਤ", "ਸੁਣ"]
        return [w.strip() for w in text.split(",") if w.strip()][:5]

    def translate(self, lyrics_text, target_lang="English"):
        """Translate lyrics while preserving meter and feel."""
        prompt = f"""
ਇਹ ਗੀਤ {target_lang} ਵਿੱਚ ਅਨੁਵਾਦ ਕਰੋ।
ਮੂਲ ਭਾਵਨਾ, ਛੰਦ, ਅਤੇ ਸੰਗੀਤਕ flow ਬਰਕਰਾਰ ਰੱਖੋ।

Original:
{lyrics_text}
"""
        return _ask(prompt, max_tokens=600) or lyrics_text

    def _calc_syllables(self, taal, bpm):
        taal_beats = {
            "Keharwa":8,"Teentaal":16,"Rupak":7,
            "Jhaptal":10,"Dadra":6,"Bhangra":8,
        }
        beats = taal_beats.get(taal, 8)
        # at 90 BPM one beat = 0.67s; 2 syllables per beat roughly
        return beats * 2

    def _parse_lyrics(self, text, syllables_per_bar):
        lines = text.strip().split("\n")
        sections = {"mukhda": [], "antara1": [], "antara2": [], "full_text": text, "syllables_per_bar": syllables_per_bar}
        current = "mukhda"
        for line in lines:
            l = line.strip()
            if not l: continue
            low = l.lower()
            if "antara 2" in low or "antara2" in low or "verse 2" in low:
                current = "antara2"
            elif "antara" in low or "verse" in low:
                current = "antara1"
            elif "mukhda" in low or "chorus" in low or "refrain" in low:
                current = "mukhda"
            else:
                sections[current].append(l)
        return sections

    def _local_fallback(self, topic, style, language):
        """Returns sample lyrics when no API key."""
        samples = {
            "Punjabi": {
                "mukhda": [
                    "═══ [ਮੁਖੜਾ / Mukhda] ═══",
                    "ਤੇਰੀਆਂ ਯਾਦਾਂ ਵਿੱਚ ਖੋਇਆ ਮੈਂ",
                    "Terian yaadan vich khoia main  (ਮਾਤਰਾ: 10)",
                    "ਦਿਲ ਦੀ ਗੱਲ ਕਹਾਂ ਕਿਵੇਂ ਤੈਨੂੰ",
                    "Dil di gall kahan kiven tainu  (ਮਾਤਰਾ: 11)",
                ],
                "antara1": [
                    "═══ [ਅੰਤਰਾ 1] ═══",
                    "ਰਾਹ ਵੇਖਦਾ ਹਾਂ ਤੇਰਾ ਸਾਜਨਾ",
                    "Raah vekhda haan tera saajna  (ਮਾਤਰਾ: 10)",
                    "ਮਿਲ ਜਾ ਇੱਕ ਵਾਰੀ ਮੇਰੇ ਯਾਰਾ",
                    "Mil ja ik vaari mere yaara  (ਮਾਤਰਾ: 10)",
                ],
                "antara2": [
                    "═══ [ਅੰਤਰਾ 2] ═══",
                    "ਖ਼ਾਬਾਂ ਵਿੱਚ ਆਉਂਦਾ ਤੇਰਾ ਚਿਹਰਾ",
                    "Khaaban vich aunda tera chehra  (ਮਾਤਰਾ: 11)",
                    "ਸੱਚਾ ਇਸ਼ਕ ਹੈ ਮੇਰਾ ਤੇਰੇ ਨਾਲ",
                    "Sachcha ishq hai mera tere naal  (ਮਾਤਰਾ: 11)",
                ],
            }
        }
        s = samples.get(language, samples["Punjabi"])
        full = "\n".join(s["mukhda"]+[""]+s["antara1"]+[""]+s["antara2"])
        return {
            "mukhda": s["mukhda"], "antara1": s["antara1"],
            "antara2": s["antara2"], "full_text": full,
            "syllables_per_bar": 16,
            "note": "Sample lyrics — no AI model answered. Add one in ⚙️ Brains & Models. · ਨਮੂਨੇ ਦੇ ਬੋਲ"
        }

    def export_txt(self, lyrics_dict, filepath):
        text = lyrics_dict.get("full_text", "")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("AMRIT STUDIO — LYRICS\n")
            f.write("="*40 + "\n\n")
            f.write(text)
        return filepath

    def set_api_key(self, key):
        """Old API: store an Anthropic key and make sure Claude is in ⚙️ Brains & Models."""
        try:
            import model_hub
            model_hub.set_key("anthropic", key)
            model_hub.ensure_connection("claude")
            return True
        except Exception:
            return False
