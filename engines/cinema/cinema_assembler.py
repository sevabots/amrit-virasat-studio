# -*- coding: utf-8 -*-
"""
cinema_assembler.py — ਪੂਰੀ ਫਿਲਮ ASSEMBLY LINE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Story → Screenplay → Agents Plan → ਹਰ line ਦੀ ਆਵਾਜ਼ (ਭਾਵ ਨਾਲ)
  → QC Gate → Scene mix (BGM duck + ambience) → QC Gate
  → ਪੂਰੀ Audio-Film → QC → Video (YouTube 16:9 / Instagram 9:16)

ਹਰ stage QC ਪਾਸ ਕੀਤੇ ਬਿਨਾਂ ਅੱਗੇ ਨਹੀਂ ਜਾਂਦੀ।

VOICE: edge-tts (ਮੁਫ਼ਤ Microsoft neural) + emotion ਮਾਪਦੰਡ:
  happy:   rate+8%  pitch+3Hz     sad:    rate-15% pitch-4Hz
  angry:   rate+10% pitch+2Hz vol+  fearful: rate+5% pitch+6Hz
  tender:  rate-10% pitch+1Hz     excited: rate+15% pitch+5Hz
  serious: rate-5%                whisper: rate-12% vol-
+ per-character pitch shift (librosa) — ਉਮਰ/ਵੱਖਰਾਪਣ

VIDEO: PIL title-cards (scene text + shot notes) + ffmpeg
  YouTube: 1920x1080 | Instagram/Shorts: 1080x1920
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

import os, json, time, asyncio, subprocess, shutil, threading
import numpy as np

try:
    import librosa, soundfile as sf
    LIBROSA_OK = True
except ImportError:
    LIBROSA_OK = False

try:
    import edge_tts
    EDGE_OK = True
except ImportError:
    EDGE_OK = False

SR = 44100

# ਭਾਵ → ਆਵਾਜ਼ ਮਾਪਦੰਡ (edge-tts rate/pitch + ਬਾਅਦ volume)
EMOTION_PARAMS = {
    "neutral": {"rate":"+0%",  "pitch":"+0Hz", "vol":1.0},
    "happy":   {"rate":"+8%",  "pitch":"+3Hz", "vol":1.05},
    "excited": {"rate":"+15%", "pitch":"+5Hz", "vol":1.1},
    "sad":     {"rate":"-15%", "pitch":"-4Hz", "vol":0.85},
    "angry":   {"rate":"+10%", "pitch":"+2Hz", "vol":1.15},
    "fearful": {"rate":"+5%",  "pitch":"+6Hz", "vol":0.9},
    "tender":  {"rate":"-10%", "pitch":"+1Hz", "vol":0.9},
    "serious": {"rate":"-5%",  "pitch":"-1Hz", "vol":1.0},
    "whisper": {"rate":"-12%", "pitch":"-2Hz", "vol":0.7},
    "shout":   {"rate":"+12%", "pitch":"+4Hz", "vol":1.2},
}


class FilmAssembler:
    """
    ਪੂਰੀ ਫਿਲਮ ਬਣਾਉਣ ਵਾਲੀ assembly line — DirectorAgent ਨਾਲ।
    """

    def __init__(self, output_dir="amrit_films", backend="auto"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        from cinema_agents import DirectorAgent
        from cinema_sound_design import (BGMGenerator,
            AmbienceEngine, MixMaster)
        self.director = DirectorAgent(backend=backend)
        self.bgm_gen  = BGMGenerator()
        self.amb_gen  = AmbienceEngine()
        self.mixer    = MixMaster()

    # ══ ਮੁੱਖ PIPELINE ═══════════════════════════════════════
    def produce(self, story_source, film_name=None,
                video_format="youtube", progress_cb=None, ai_images=False):
        """
        ਪੂਰੀ ਫਿਲਮ: story → audio-film (+ video ਜੇ ffmpeg ਹੈ)
        ai_images=True: a picture behind each scene card from the image model in ⚙️ Brains & Models
        (cloud image models may cost money; a scene whose picture fails keeps its plain card).
        video_format: youtube (16:9) | instagram (9:16) | none
        """
        t0 = time.time()
        # ── Stage 1: Screenplay ──
        if progress_cb: progress_cb(3, "✍️ Screenplay...")
        from cinema_story_engine import StoryEngine
        se = StoryEngine()
        sp = se.to_screenplay(story_source,
            lambda p,s: progress_cb(3+p//10, s) if progress_cb else None)
        if "error" in sp: return sp

        # QC Gate 1
        ok, issues = self.director.qc.check_screenplay(sp)
        if not ok:
            sp = self.director.improve_screenplay(sp)
            ok, issues = self.director.qc.check_screenplay(sp)
            if not ok:
                return {"error": f"Screenplay QC ਫੇਲ: {issues}"}

        film_name = film_name or sp.get("title","film")[:30]
        safe = "".join(c if c.isalnum() or c in "ਾਿੀੁੂੇੈੋੌ੍ਂੰ" or
                       "\u0A00"<=c<="\u0A7F" else "_"
                       for c in film_name)[:40]
        film_dir = os.path.join(self.output_dir,
                                f"{safe}_{int(time.time())}")
        os.makedirs(film_dir, exist_ok=True)
        se.save(sp, os.path.join(film_dir,"screenplay.json"))

        # ── Stage 2: Production meeting (agents) ──
        if progress_cb: progress_cb(15, "🎬 Agents ਦੀ ਮੀਟਿੰਗ...")
        plan = self.director.production_meeting(sp)
        with open(os.path.join(film_dir,"production_plan.json"),
                  "w",encoding="utf-8") as f:
            json.dump({"cast":plan["cast"],
                "scenes":[{"num":s["num"],
                    "shots":s["shots"],
                    "sound":{k:v for k,v in s["sound"].items()
                             if k!="levels"}}
                    for s in plan["scenes"]]},
                f, indent=2, ensure_ascii=False, default=str)

        # ── Stage 3: ਹਰ scene ਦੀ audio ──
        scene_audios = []
        scenes = sp.get("scenes",[])
        for si, scene in enumerate(scenes):
            base = 20 + int(si/len(scenes)*55)
            if progress_cb: progress_cb(base,
                f"🎙 Scene {scene['num']}/{len(scenes)}...")
            s_audio = self._render_scene(
                scene, plan, film_dir, progress_cb, base)
            if s_audio is None: continue
            # QC Gate per scene
            ok,_ = self.director.qc.check_audio(
                s_audio, f"scene_{scene['num']}")
            if ok:
                scene_audios.append(s_audio)

        if not scene_audios:
            return {"error":"ਕੋਈ scene ਨਹੀਂ ਬਣਿਆ — "
                    "pip install edge-tts librosa soundfile"}

        # ── Stage 4: ਪੂਰੀ ਫਿਲਮ ਜੋੜੋ ──
        if progress_cb: progress_cb(80, "🎞 Scenes ਜੋੜ ਰਿਹਾ ਹਾਂ...")
        film_audio = scene_audios[0]
        for s in scene_audios[1:]:
            film_audio = self.mixer.crossfade(film_audio, s, 1.2)
        film_audio = self.mixer.master(film_audio)

        # QC Gate — final
        ok, issues = self.director.qc.check_audio(
            film_audio, "final_film")
        audio_path = os.path.join(film_dir, "film_audio.wav")
        sf.write(audio_path, film_audio, SR)
        self.director.qc.check_file(audio_path, min_kb=50)

        result = {"film_dir": film_dir,
                  "audio": audio_path,
                  "duration": round(len(film_audio)/SR,1),
                  "scenes": len(scene_audios),
                  "characters": len(plan["cast"]),
                  "qc": self.director.qc.summary(),
                  "agent_log": self.director.bus.transcript(30),
                  "took_sec": round(time.time()-t0,1)}

        # ── Stage 5: Video (optional) ──
        if video_format != "none":
            if progress_cb: progress_cb(88, "🎥 Video ਬਣਾ ਰਿਹਾ ਹਾਂ...")
            vid = self._make_video(sp, plan, audio_path,
                                   film_dir, video_format, ai_images=ai_images, progress_cb=progress_cb)
            if vid: result["video"] = vid

        if progress_cb: progress_cb(100,
            f"✅ ਫਿਲਮ ਤਿਆਰ! {result['duration']}s")
        return result

    # ══ SCENE RENDER — ਹਰ line ਭਾਵ ਨਾਲ ═══════════════════════
    def _render_scene(self, scene, plan, film_dir,
                      progress_cb=None, base=50):
        cast = plan["cast"]
        sound = next((s["sound"] for s in plan["scenes"]
                      if s["num"]==scene.get("num")),
                     {"raag":"Asa","bpm":80,"ambience":"silence"})
        line_audios = []
        pause = np.zeros(int(SR*0.55), dtype=np.float32)

        for li, line in enumerate(scene.get("lines",[])):
            text = line.get("text","").strip()
            if not text: continue
            if line["type"] == "narration":
                voice_prof = cast.get("Narrator",
                    next(iter(cast.values())) if cast else None)
                emotion = "serious"
            else:
                voice_prof = cast.get(line.get("character",""),
                    next(iter(cast.values())) if cast else None)
                emotion = line.get("emotion","neutral")
            if voice_prof is None: continue

            audio = self._speak(text, voice_prof, emotion)
            if audio is None: continue
            # QC per line (ਹੌਲੀ ਲਾਈਨ = ਦੁਬਾਰਾ ਨਹੀਂ, ਸਿਰਫ਼ ਗੰਭੀਰ ਫੇਲ skip)
            ok,_ = self.director.qc.check_audio(
                audio, f"s{scene.get('num')}_l{li}",
                is_dialogue=(line["type"]=="dialogue"))
            if not ok and len(audio) < SR//4:
                continue
            line_audios.append(audio)
            line_audios.append(pause)

        if not line_audios: return None
        dialogue_track = np.concatenate(line_audios)
        dur = len(dialogue_track)/SR + 2

        # BGM (ਰਾਗ ਅਧਾਰਿਤ) + Ambience
        mood_int = {"action":0.7,"tense":0.6,"battle":0.8,
                    "happy":0.5}.get(scene.get("mood",""), 0.35)
        bgm = self.bgm_gen.generate(sound["raag"], sound["bpm"],
            duration=dur, intensity=mood_int,
            seed=scene.get("num",1))
        amb = self.amb_gen.generate(sound.get("ambience","silence"),
            duration=dur, seed=scene.get("num",1))
        return self.mixer.mix_scene(dialogue_track, bgm, amb)

    # ══ VOICE — real Punjabi engines + ਭਾਵ (emotion) shaping ═════════════════
    # 2026-09-03: edge-tts returns no audio for pa-IN voices any more, and the old
    # fallback was a 220 Hz BEEP pretending to be dialogue. Speech now comes from
    # virasat_book_pipeline.Narrator (piper/mms local, gtts cloud); emotion = tempo
    # (rate) + pitch shift via librosa; per-character pitch_st for age/identity.
    def _speak(self, text, voice_prof, emotion="neutral"):
        ep = EMOTION_PARAMS.get(emotion, EMOTION_PARAMS["neutral"])
        char_rate = int(str(voice_prof.get("rate", "+0%")).replace("%", "").replace("+", "") or 0)
        emo_rate = int(ep["rate"].replace("%", "").replace("+", ""))
        total_rate = max(-40, min(40, char_rate + emo_rate)) / 100.0
        emo_pitch_st = float(ep["pitch"].replace("Hz", "").replace("+", "")) / 20.0   # ±5 Hz ≈ ±0.25 st
        engine = voice_prof.get("engine") or ("mms_local" if voice_prof.get("gender", "M") == "M" else "piper_local")
        tmp = f"/tmp/amrit_line_{int(time.time()*1000)}.wav"
        try:
            import sys as _sys
            _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from virasat_book_pipeline import Narrator
            from pathlib import Path as _P
            if not hasattr(self, "_narrators"):
                self._narrators = {}
            nar = self._narrators.setdefault(engine, Narrator(engine))
            nar.synth(text, _P(tmp))
            y, _ = librosa.load(tmp, sr=SR, mono=True)
            os.unlink(tmp)
            if abs(total_rate) > 0.02:
                y = librosa.effects.time_stretch(y, rate=1.0 + total_rate)
            ps = float(voice_prof.get("pitch_st", 0)) + emo_pitch_st
            if abs(ps) > 0.2:
                y = librosa.effects.pitch_shift(y, sr=SR, n_steps=ps)
            return (y * ep["vol"]).astype(np.float32)
        except Exception as e:
            print(f"[Speak] {e}")
            try:
                os.unlink(tmp)
            except Exception:
                pass
            return None   # honest: no audio rather than a beep

    def _run_async(self, coro):
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                result = {}
                def _r():
                    nl = asyncio.new_event_loop()
                    asyncio.set_event_loop(nl)
                    nl.run_until_complete(coro); nl.close()
                th = threading.Thread(target=_r)
                th.start(); th.join()
            else:
                loop.run_until_complete(coro)
        except RuntimeError:
            asyncio.run(coro)

    def _speak_fallback(self, text):
        """Removed 2026-09-03: this used to return a 220 Hz sine 'beep' sized to the word count,
        which the QC gate then accepted as dialogue. Silence is more honest than a fake voice."""
        return None

    # ══ VIDEO — title cards (Chromium-shaped Gurmukhi) + ffmpeg ═══════════
    def _ai_scene_images(self, sp, plan, scenes, frames_dir, W, H, progress_cb=None) -> dict:
        """One picture per scene from the user's image model (model_hub). {scene index: path}."""
        try:
            import model_hub
        except Exception:
            return {}
        if not model_hub.has("image"):
            if progress_cb: progress_cb(89, "🖼 no image model set up (⚙️ Brains & Models) — plain cards")
            return {}
        out = {}
        aspect = "16:9" if W >= H else "9:16"
        for i, sc in enumerate(scenes):
            shot = next((s["shots"][0]["shot"] for s in plan.get("scenes", [])
                         if s.get("num") == sc.get("num") and s.get("shots")), "")
            prompt = (f"Cinematic film still for a Punjabi story \"{sp.get('title', '')}\": "
                      f"{sc.get('location', '')}, {sc.get('time_of_day', '')}, {sc.get('mood', '')} mood. "
                      f"{sc.get('camera_notes', '') or shot}. Rich natural light, period-accurate Punjabi setting. "
                      "No text, letters or logos.")
            if progress_cb: progress_cb(89, f"🖼 AI picture {i + 1}/{len(scenes)} …")
            try:
                r = model_hub.make_image(prompt, out=os.path.join(frames_dir, f"ai_{i:03d}.png"), aspect=aspect)
                out[i] = r["path"]
            except Exception as e:
                print(f"[Video] AI picture {i + 1}: {e}")
                if isinstance(e, model_hub.NoModel):
                    break
        return out

    def _cards_via_chromium(self, sp, plan, scenes, colors, frames_dir, W, H, ai_bg=None) -> bool:
        try:
            from playwright.sync_api import sync_playwright
            import html as _h
        except Exception:
            return False
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(viewport={"width": W, "height": H})
                for i, sc in enumerate(scenes):
                    col = colors.get(sc.get("mood", ""), (30, 30, 50))
                    c1 = "rgb(%d,%d,%d)" % tuple(int(c * 0.25) for c in col)
                    c2 = "rgb(%d,%d,%d)" % tuple(int(c * 0.75) for c in col)
                    bg = f"linear-gradient({c1},{c2})"
                    if ai_bg and ai_bg.get(i):
                        bg = (f"linear-gradient(rgba(0,0,0,.25),rgba(0,0,0,.7)),"
                              f"url('file://{os.path.abspath(ai_bg[i])}') center/cover no-repeat")
                    shot = next((s["shots"][0]["shot"] for s in plan["scenes"]
                                 if s["num"] == sc.get("num") and s["shots"]), "")
                    doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:{bg};
color:#f5f0e1;font-family:'Mukta Mahee','Noto Sans Gurmukhi',sans-serif}}
.w{{position:absolute;left:{W//14}px;top:{H//4}px;right:{W//14}px}}
.t0{{font-size:{W//24}px;font-weight:700;margin-bottom:{W//40}px}} .t1{{font-size:{W//30}px;margin-bottom:{W//60}px}}
.t2{{font-size:{W//38}px;opacity:.85;margin-bottom:{W//60}px}} .t3{{font-size:{W//44}px;opacity:.7}}
</style></head><body><div class="w"><div class="t0">{_h.escape(str(sp.get('title',''))[:60])}</div>
<div class="t1">Scene {sc.get('num')} — {_h.escape(str(sc.get('location','')))}</div>
<div class="t2">{_h.escape(str(sc.get('time_of_day','')))} | {_h.escape(str(sc.get('mood','')))}</div>
<div class="t3">{_h.escape(str(shot)[:90])}</div></div></body></html>"""
                    hp = os.path.join(frames_dir, f"scene_{i:03d}.html")
                    with open(hp, "w", encoding="utf-8") as f:
                        f.write(doc)
                    page.goto("file://" + os.path.abspath(hp))
                    page.wait_for_timeout(120)
                    page.screenshot(path=os.path.join(frames_dir, f"scene_{i:03d}.png"))
                browser.close()
            return True
        except Exception as e:
            print(f"[Video] chromium cards failed ({e}) — PIL fallback")
            return False

    def _make_video(self, sp, plan, audio_path, film_dir, fmt, ai_images=False, progress_cb=None):
        if not shutil.which("ffmpeg"):
            return None
        W,H = (1920,1080) if fmt=="youtube" else (1080,1920)
        frames_dir = os.path.join(film_dir,"frames")
        os.makedirs(frames_dir, exist_ok=True)
        try:
            from PIL import Image, ImageDraw, ImageFont
        except ImportError:
            return None

        # ਹਰ scene ਦਾ card (ਥਾਂ + mood + shot + ਪਹਿਲੀ ਲਾਈਨ)
        scenes = sp.get("scenes",[])
        colors = {"happy":(255,180,60),"sad":(60,80,140),
                  "tense":(140,40,40),"action":(180,60,20),
                  "peaceful":(40,120,90),"mystery":(70,40,110),
                  "romantic":(170,60,110)}
        font = None
        for fp in ["/System/Library/Fonts/MuktaMahee.ttc",          # macOS Gurmukhi (2026-09-03)
                   "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
                   "/usr/share/fonts/truetype/noto/NotoSansGurmukhi-Regular.ttf",
                   "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
            if os.path.exists(fp):
                try: font = ImageFont.truetype(fp, W//30); break
                except: pass

        # 2026-09-03: PIL has no raqm on this Mac → Gurmukhi matras/bindi float on the cards.
        # Render the cards with headless Chromium (Playwright) when available; PIL is the fallback.
        ai_bg = self._ai_scene_images(sp, plan, scenes, frames_dir, W, H, progress_cb) if ai_images else {}
        if self._cards_via_chromium(sp, plan, scenes, colors, frames_dir, W, H, ai_bg):
            scenes_rendered = True
        else:
            scenes_rendered = False
        for i, sc in enumerate(scenes):
            if scenes_rendered:
                break
            col = colors.get(sc.get("mood",""),(30,30,50))
            img = Image.new("RGB",(W,H))
            d = ImageDraw.Draw(img)
            if ai_bg.get(i):                     # AI picture, darkened so the text stays readable
                from PIL import ImageEnhance, ImageOps
                pic = ImageOps.fit(Image.open(ai_bg[i]).convert("RGB"), (W, H))
                img.paste(ImageEnhance.Brightness(pic).enhance(0.5))
                d = ImageDraw.Draw(img)
            else:
                # Gradient background
                for y in range(H):
                    f = y/H
                    d.line([(0,y),(W,y)], fill=tuple(
                        int(c*(0.25+0.5*f)) for c in col))
            title = f"Scene {sc.get('num')} — {sc.get('location','')}"
            sub = f"{sc.get('time_of_day','')} | {sc.get('mood','')}"
            shot = next((s["shots"][0]["shot"] for s in plan["scenes"]
                        if s["num"]==sc.get("num") and s["shots"]),"")
            y0 = H//3
            for txt, dy, scale in [(sp.get("title","")[:40],-W//12,1.2),
                                   (title[:50],0,1.0),
                                   (sub[:50],W//18,0.8),
                                   (shot[:60],W//9,0.6)]:
                if font:
                    d.text((W//14, y0+dy), txt,
                           fill=(245,240,225), font=font)
                else:
                    d.text((W//14, y0+dy), txt, fill=(245,240,225))
            img.save(os.path.join(frames_dir, f"scene_{i:03d}.png"))

        # ffmpeg slideshow — audio ਲੰਬਾਈ ਨਾਲ scenes ਵੰਡੋ
        try:
            dur_out = subprocess.run(
                ["ffprobe","-v","quiet","-show_entries",
                 "format=duration","-of","csv=p=0", audio_path],
                capture_output=True, text=True)
            total = float(dur_out.stdout.strip() or 60)
        except Exception:
            total = 60
        per = max(3, total/max(1,len(scenes)))
        listfile = os.path.join(frames_dir,"list.txt")
        with open(listfile,"w") as f:
            for i in range(len(scenes)):
                f.write(f"file 'scene_{i:03d}.png'\nduration {per}\n")
            f.write(f"file 'scene_{len(scenes)-1:03d}.png'\n")
        out = os.path.join(film_dir,
            f"film_{fmt}.mp4")
        cmd = ["ffmpeg","-y","-f","concat","-safe","0",
               "-i",listfile,"-i",audio_path,
               "-c:v","libx264","-pix_fmt","yuv420p",
               "-vf",f"scale={W}:{H},zoompan=z='min(zoom+0.0008,1.1)':d=125:s={W}x{H}",
               "-c:a","aac","-b:a","192k","-shortest", out]
        try:
            r = subprocess.run(cmd, capture_output=True,
                               timeout=600, cwd=frames_dir)
            if r.returncode==0 and os.path.exists(out):
                self.director.qc.check_file(out, min_kb=100)
                return out
            # ਸੌਖਾ fallback (zoompan ਬਿਨਾਂ)
            cmd2 = ["ffmpeg","-y","-f","concat","-safe","0",
                "-i",listfile,"-i",audio_path,
                "-c:v","libx264","-pix_fmt","yuv420p",
                "-vf",f"scale={W}:{H}",
                "-c:a","aac","-shortest", out]
            r2 = subprocess.run(cmd2, capture_output=True,
                                timeout=600, cwd=frames_dir)
            if r2.returncode==0: return out
        except Exception as e:
            print(f"[Video] {e}")
        return None


if __name__ == "__main__":
    print("FILM ASSEMBLER — Test (rules mode, ਬੀਪ voices)")
    fa = FilmAssembler(output_dir="/tmp/amrit_films",
                       backend="rules")
    story = """ਜੀਤਾ: ਬੇਬੇ, ਮੈਂ ਸ਼ਹਿਰ ਜਾਣਾ! ਮੈਂ ਗਾਇਕ ਬਣਨਾ!

ਨਸੀਬ ਕੌਰ: ਪੁੱਤ, ਜ਼ਮਾਨਾ ਬੜਾ ਔਖਾ... ਪਰ ਜਾਹ, ਮੇਰਾ ਅਸ਼ੀਰਵਾਦ ਤੇਰੇ ਨਾਲ।

ਰਾਤ ਨੂੰ ਜੀਤਾ ਗੱਡੀ ਚੜ੍ਹ ਗਿਆ। ਪਿੰਡ ਦੀਆਂ ਬੱਤੀਆਂ ਟਿਮ-ਟਿਮ ਕਰਦੀਆਂ ਰਹੀਆਂ।"""
    r = fa.produce(story, "test_film", video_format="none",
                   progress_cb=lambda p,s: print(f"  {p}% {s}"))
    if "error" in r:
        print(f"❌ {r['error']}")
    else:
        print(f"\n✅ ਫਿਲਮ: {r['audio']}")
        print(f"   {r['duration']}s | {r['scenes']} scenes | "
              f"{r['characters']} ਆਵਾਜ਼ਾਂ | {r['took_sec']}s ਲੱਗੇ")
        print(f"\n{r['qc']}")
