#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
virasat_video_overview.py — ਗੁਰਮੁਖੀ ਸਲਾਈਡ ਵੀਡੀਓ (NotebookLM "Video Overview", local)
════════════════════════════════════════════════════════════════════════════════
notebook sources → Qwythos writes 6-10 slides (title, bullets, narration, citation)
→ HTML slides rendered by headless Chromium (Playwright) — PIL cannot shape Gurmukhi
  (no raqm), Chromium shapes it perfectly with the system Mukta Mahee font
→ narration per slide (Narrator: MMS local / gTTS) → ffmpeg (h264) → mp4
→ also: slide PNGs + a PDF slide deck (parity with NotebookLM "slide deck")

Styles: classic (dark ink on paper) | dark | whiteboard      Formats: explainer | brief
2026-10-28: format "short" (9:16, about a minute, for Shorts/Reels) · 10 styles drawn with Qt (classic, dark,
whiteboard, heritage, watercolor, retro, papercraft, kawaii, chalkboard, minimal; Playwright only when PySide6
is missing) · --lang=pa|en|hi · outline review: outline() → edit the slides → produce_from_deck() ·
no text model → slides from the sources' own sentences (marked "no AI").

Honest: static narrated slides — the same thing NotebookLM's standard Video Overview
is. NotebookLM's *Cinematic* (Veo) video is NOT replicated.
"""
from __future__ import annotations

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

import html
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = amrit_paths.ROOT   # ਪ੍ਰੋਜੈਕਟ ਦੀ ਜੜ੍ਹ (ਪਹਿਲਾਂ: Path(__file__).resolve().parent)
sys.path.insert(0, str(ROOT))
from virasat_notebook import Notebook, _brain_ask_json                    # noqa: E402
from virasat_book_pipeline import Narrator, _dur, FFMPEG, _open_and_play     # noqa: E402

W, H = 1920, 1080
STYLES = {
    "classic": {"bg": "#f4efe4", "fg": "#1d1a14", "accent": "#b3541e", "muted": "#6b5f4e", "font": "'Mukta Mahee','Noto Sans Gurmukhi',sans-serif"},
    "dark": {"bg": "#0f141a", "fg": "#e8ecf1", "accent": "#f0923b", "muted": "#9aa5b1", "font": "'Mukta Mahee','Noto Sans Gurmukhi',sans-serif"},
    "whiteboard": {"bg": "#ffffff", "fg": "#1b2430", "accent": "#1f6fb2", "muted": "#5b6673", "font": "'Mukta Mahee','Noto Sans Gurmukhi',sans-serif"},
}


FORMATS = {"explainer": {"slides": 8, "size": (W, H)}, "brief": {"slides": 5, "size": (W, H)},
           "short": {"slides": 4, "size": (1080, 1920)}}
LANG_RULE = {"pa": "ਸਿਰਫ਼ ਗੁਰਮੁਖੀ।", "en": "Write everything in English.", "hi": "सब कुछ हिन्दी (देवनागरी) में लिखें।"}


def all_styles() -> list:
    try:
        import notebook_export
        return list(notebook_export.STYLES)
    except Exception:
        return list(STYLES)


# ── 1. slides script ────────────────────────────────────────────────────────
def write_slides(nb: Notebook, fmt: str = "explainer", focus: str = "", brain: str = "auto", lang: str = "pa") -> dict:
    n = FORMATS.get(fmt, FORMATS["explainer"])["slides"]
    if brain == "offline":
        return offline_slides(nb, fmt, focus, lang=lang)
    ctx = nb.overview_text(6500)
    if focus:
        ctx = "\n\n".join(f"[{nb._ref(c)}] {c['text']}" for c in nb.retrieve(focus, 8)) or ctx
    d = _brain_ask_json(
        f"ਹੇਠਲੇ ਸਰੋਤਾਂ ਤੋਂ '{nb.name}' ਬਾਰੇ {n} ਸਲਾਈਡਾਂ ਦੀ ਪੇਸ਼ਕਾਰੀ ਬਣਾਓ{(' (ਖ਼ਾਸ ਧਿਆਨ: ' + focus + ')') if focus else ''}। "
        "ਪਹਿਲੀ ਸਲਾਈਡ ਸਿਰਲੇਖ ਵਾਲੀ, ਆਖਰੀ ਸਿੱਟਾ। ਹਰ ਸਲਾਈਡ: title (ਛੋਟਾ), bullets (2-4, ਹਰ ਇੱਕ ਵੱਧ ਤੋਂ ਵੱਧ 12 ਸ਼ਬਦ), "
        f"narration ({'1-2 ਛੋਟੇ' if fmt == 'short' else '2-4'} ਬੋਲਚਾਲ ਦੇ ਵਾਕ ਜੋ ਬੁਲੇਟਾਂ ਨੂੰ ਸਮਝਾਉਣ, ਹੂ-ਬ-ਹੂ ਨਕਲ ਨਹੀਂ), "
        f"ref ([Sx p.N])। {LANG_RULE.get(lang, LANG_RULE['pa'])}\n"
        "JSON: {\"title\": \"...\", \"slides\": [{\"title\": \"...\", \"bullets\": [\"...\"], \"narration\": \"...\", \"ref\": \"S1 p.3\"}]}\n\n"
        f"ਸਰੋਤ:\n{ctx}", brain=brain, max_tokens=3200)
    slides = [s for s in ((d or {}).get("slides", []) if isinstance(d, dict) else []) if isinstance(s, dict) and s.get("title")]
    if len(slides) < 3:
        if brain in ("auto", "qwythos"):           # no usable model answer → slides from the sources' own sentences
            return offline_slides(nb, fmt, focus, lang=lang)
        raise RuntimeError(f"{brain} produced only {len(slides)} slides")
    for s in slides:
        s["bullets"] = [str(b) for b in (s.get("bullets") or [])][:5]
        s["narration"] = str(s.get("narration") or " ".join(s["bullets"]) or s.get("title", ""))
        s["ref"] = str(s.get("ref", ""))
    from virasat_brain import LAST_BACKEND
    return {"title": (d or {}).get("title") or nb.name, "format": fmt, "slides": slides, "lang": lang,
            "brain": LAST_BACKEND.get("name") or brain, "created": datetime.now().strftime("%Y-%m-%d %H:%M")}


def offline_slides(nb: Notebook, fmt: str = "explainer", focus: str = "", lang: str = "pa") -> dict:
    """No AI: notebook_plus builds slides from the sources' own sentences; narration = those sentences."""
    import notebook_plus
    n = FORMATS.get(fmt, FORMATS["explainer"])["slides"]
    deck = notebook_plus.offline_slide_deck(nb, focus, variant="presenter" if fmt == "short" else "detailed")
    slides = deck["slides"][:n]
    for s in slides:
        s["narration"] = (s.get("notes") or " ".join(s["bullets"]) or s.get("title") or nb.name).strip()
        if fmt == "short":
            s["narration"] = s["narration"][:220]
    return {"title": deck["title"], "format": fmt, "slides": slides, "brain": "no AI", "lang": lang,
            "honest_note": "no text model: slides and narration are the sources' own sentences",
            "created": datetime.now().strftime("%Y-%m-%d %H:%M")}


# ── 2. render slides (HTML → PNG via headless Chromium) ─────────────────────
def _slide_html(deck: dict, i: int, s: dict, style: dict, nb_name: str) -> str:
    bullets = "".join(f"<li>{html.escape(b)}</li>" for b in s["bullets"])
    is_title = i == 0
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;width:{W}px;height:{H}px;background:{style['bg']};color:{style['fg']};font-family:{style['font']};overflow:hidden}}
.wrap{{box-sizing:border-box;width:{W}px;height:{H}px;padding:90px 120px;display:flex;flex-direction:column;justify-content:{'center' if is_title else 'flex-start'}}}
.eyebrow{{font-size:28px;letter-spacing:.08em;color:{style['accent']};text-transform:uppercase;margin-bottom:18px}}
h1{{font-size:{'96px' if is_title else '68px'};line-height:1.15;margin:0 0 {'30px' if is_title else '40px'};font-weight:700;text-wrap:balance}}
ul{{font-size:46px;line-height:1.5;margin:0;padding-left:52px}} li{{margin-bottom:18px}} li::marker{{color:{style['accent']}}}
.sub{{font-size:40px;color:{style['muted']}}}
.foot{{position:absolute;left:120px;right:120px;bottom:48px;display:flex;justify-content:space-between;font-size:26px;color:{style['muted']}}}
.bar{{position:absolute;left:0;top:0;height:14px;width:{int(W*(i+1)/max(1,len(deck['slides'])))}px;background:{style['accent']}}}
</style></head><body><div class="bar"></div><div class="wrap">
<div class="eyebrow">{html.escape(nb_name)}</div>
<h1>{html.escape(s['title'])}</h1>
{('<div class="sub">' + html.escape(deck.get('title','')) + '</div>') if is_title else ('<ul>' + bullets + '</ul>')}
</div><div class="foot"><span>{html.escape(s.get('ref',''))}</span><span>{i+1} / {len(deck['slides'])}</span></div></body></html>"""


def render_slides(deck: dict, out_dir: Path, style_name: str = "classic", nb_name: str = "") -> list[Path]:
    """Qt (correct Gurmukhi, 10 styles, 9:16 for 'short') when PySide6 is there; else headless Chromium."""
    size = FORMATS.get(deck.get("format"), FORMATS["explainer"])["size"]
    try:
        import notebook_export
        if notebook_export.qt_ready():
            out_dir.mkdir(parents=True, exist_ok=True)
            prev = out_dir / "_previous"
            for old in out_dir.glob("slide_*.png"):  # the last render of this deck is kept, not deleted
                prev.mkdir(exist_ok=True)
                old.replace(prev / old.name)
            return notebook_export.render_slides(deck, out_dir, style_name, size, eyebrow=nb_name)
    except ImportError:
        pass
    return _render_slides_chromium(deck, out_dir, style_name, nb_name)


def _render_slides_chromium(deck: dict, out_dir: Path, style_name: str = "classic", nb_name: str = "") -> list[Path]:
    from playwright.sync_api import sync_playwright
    style = STYLES.get(style_name, STYLES["classic"])
    out_dir.mkdir(parents=True, exist_ok=True)
    pngs = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        for i, s in enumerate(deck["slides"]):
            hp = out_dir / f"slide_{i+1:02d}.html"
            hp.write_text(_slide_html(deck, i, s, style, nb_name), encoding="utf-8")
            page.goto(hp.resolve().as_uri())
            page.wait_for_timeout(150)
            png = out_dir / f"slide_{i+1:02d}.png"
            page.screenshot(path=str(png), full_page=False)
            pngs.append(png)
        browser.close()
    return pngs


def slides_pdf(pngs: list[Path], out_pdf: Path) -> Path:
    try:
        import notebook_export
        if notebook_export.qt_ready():
            return notebook_export.images_pdf(pngs, out_pdf)
    except ImportError:
        pass
    from PIL import Image
    imgs = [Image.open(p).convert("RGB") for p in pngs]
    imgs[0].save(str(out_pdf), save_all=True, append_images=imgs[1:], resolution=96)
    return out_pdf


# ── 3. assemble video (Free-First Voice + Smooth Motion/Fades + Subtle Vocal-Ducked Music) ──
def _has_gemini_key() -> bool:
    try:
        return bool(Narrator._gemini_key())
    except Exception:
        return False


def _mix_video_music_bed(in_mp4: Path, out_mp4: Path) -> None:
    """Layer subtle clean-room Virasat Tanpura + gentle Swar Mandal bed ducked cleanly under slide narration."""
    try:
        import numpy as np, soundfile as sf
        from scipy.signal import butter, sosfilt
        import instrument_engine as ie, sur
        sr = 44100
        tmp_v = out_mp4.with_suffix(".voice.wav")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(in_mp4), "-vn", "-ar", str(sr), "-ac", "1", str(tmp_v)],
                       check=True, timeout=120)
        voice, _ = sf.read(str(tmp_v), dtype="float32")
        tmp_v.unlink(missing_ok=True)
        if voice.ndim > 1:
            voice = voice.mean(axis=1)
        N = len(voice)
        if N < sr:
            in_mp4.replace(out_mp4)
            return
        vp = float(np.max(np.abs(voice))) or 1.0
        voice = (voice / vp) * 0.85
        pm = ie.PhysicalModels()
        sa = sur.from_note("C#", 3)
        cyc = pm.tanpura(sa=sa, first="Pa", dur=3.45, velocity=0.58)
        tp = np.tile(cyc, int(np.ceil(N / len(cyc))) + 1)[:N]
        bed = np.stack([tp * 0.65, np.roll(tp, int(0.018 * sr)) * 0.65], axis=1)
        sm = pm.swarmandal(sa=sa, raag="Yaman", direction="up", step_ms=170.0, loop_after=4.0, velocity=0.45)
        n_sm = min(len(sm), N)
        bed[:n_sm, :] += sm[:n_sm, :] * 0.35
        # Spectral vocal-pocket ducking under narration
        win = int(0.30 * sr)
        env = np.convolve(np.abs(voice), np.ones(win) / win, mode="same")
        ref = float(np.percentile(env, 85)) + 1e-6
        v_act = np.clip(env / ref, 0.0, 1.0)
        sos_mid = butter(2, [420.0 / (sr / 2), 2800.0 / (sr / 2)], btype="band", output="sos")
        b_mid = np.stack([sosfilt(sos_mid, bed[:, 0]), sosfilt(sos_mid, bed[:, 1])], axis=1)
        b_out = bed - b_mid
        bed_shaped = b_out * (0.28 * (1.0 - 0.58 * v_act))[:, None] + b_mid * (0.28 * (1.0 - 0.82 * v_act))[:, None]
        fi = min(int(0.6 * sr), N // 4); fo = min(int(1.0 * sr), N // 4)
        bed_shaped[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
        bed_shaped[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None]
        mix = bed_shaped
        mix[:, 0] += voice * 0.94
        mix[:, 1] += voice * 0.94
        tmp_mix = out_mp4.with_suffix(".mix.wav")
        sf.write(str(tmp_mix), np.clip(mix, -0.98, 0.98).astype(np.float32), sr, subtype="PCM_16")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(in_mp4), "-i", str(tmp_mix),
                        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                        "-af", "highpass=f=50,loudnorm=I=-16:TP=-1.5:LRA=10",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_mp4)], check=True, timeout=300)
        tmp_mix.unlink(missing_ok=True)
    except Exception:
        if in_mp4.exists() and in_mp4 != out_mp4:
            in_mp4.replace(out_mp4)


def assemble(deck: dict, pngs: list[Path], out_mp4: Path, engine: str = "auto", progress=None,
             motion: bool = True, music: bool = True) -> tuple[Path, float]:
    work = out_mp4.parent / f"_{out_mp4.stem}_work"
    work.mkdir(exist_ok=True)
    eff_engine = engine
    if eff_engine == "auto":
        eff_engine = "gemini" if (_has_gemini_key() and deck.get("brain") != "no AI") else "mms_local"
    nar = Narrator(eff_engine, probe=(eff_engine == "gtts"), lang=deck.get("lang", "pa"),
                   voice="Charon" if eff_engine == "gemini" else None)
    fallback_nar = None
    segs = []
    n = len(deck["slides"])
    W_v, H_v = FORMATS.get(deck.get("format", "explainer"), FORMATS["explainer"])["size"]
    for i, (s, png) in enumerate(zip(deck["slides"], pngs), 1):
        import hashlib
        narr = (s.get("narration") or " ".join(s.get("bullets") or []) or s.get("title") or " ").strip()
        key = hashlib.sha1(f"{narr}|{eff_engine}|{deck.get('lang', 'pa')}".encode("utf-8")).hexdigest()[:10]
        wav = work / f"n{i:02d}_{key}.wav"                     # same narration → reuse; edited → new audio
        if not wav.exists():
            try:
                nar.synth(narr, wav)
            except Exception as e:
                if eff_engine == "gemini":
                    print(f"[video_overview] Gemini voice unavailable ({e}) — falling back to local voice")
                    if fallback_nar is None:
                        fallback_nar = Narrator("mms_local", probe=False, lang=deck.get("lang", "pa"))
                    fallback_nar.synth(narr, wav)
                else:
                    raise
        dur = max(1.8, _dur(wav) + 0.85)
        frames = max(45, int(round(dur * 30)))
        fade_out_t = max(0.2, dur - 0.35)
        seg = work / f"seg{i:02d}_{key}_{int(motion)}_{png.stat().st_mtime_ns}.mp4"
        if not seg.exists():
            if motion and eff_engine != "mms_local":
                # Smooth Ken Burns subtle zoom (1.00 → 1.055) + crisp fade in/out transitions!
                vf = (f"scale={W_v}:{H_v}:force_original_aspect_ratio=decrease,pad={W_v}:{H_v}:(ow-iw)/2:(oh-ih)/2,"
                      f"zoompan=z='min(zoom+0.00025,1.055)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W_v}x{H_v}:fps=30,"
                      f"fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_t:.2f}:d=0.35")
            else:
                # Crisp fade in/out (fast offline/test path)
                vf = f"fade=t=in:st=0:d=0.25,fade=t=out:st={fade_out_t:.2f}:d=0.25"
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-i", str(png), "-i", str(wav),
                            "-t", f"{dur:.2f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30",
                            "-c:a", "aac", "-b:a", "160k", "-shortest", str(seg)], check=True, timeout=600)
        segs.append(seg)
        if progress: progress(35 + int(55 * i / n), f"ਸਲਾਈਡ {i}/{n}")
    lst = work / "concat.txt"
    lst.write_text("".join("file '" + str(s).replace("'", "'\\''") + "'\n" for s in segs), encoding="utf-8")
    raw_mp4 = work / "_raw_joined.mp4" if (music and eff_engine != "mms_local") else out_mp4
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(raw_mp4)],
                   check=True, timeout=600)
    if raw_mp4 != out_mp4:
        if progress: progress(94, "🎵 ਸੰਗੀਤ ਤੇ ਮਾਸਟਰਿੰਗ…")
        _mix_video_music_bed(raw_mp4, out_mp4)
        raw_mp4.unlink(missing_ok=True)
    return out_mp4, round(_dur(out_mp4), 1)


def outline(nb: Notebook, fmt: str = "explainer", focus: str = "", brain: str = "auto", lang: str = "pa") -> dict:
    """Step 1 (review before rendering): the slide texts and narration, saved as <stem>.json with status 'outline'."""
    deck = write_slides(nb, fmt=fmt, focus=focus, brain=brain, lang=lang)
    deck["status"] = "outline"
    stem = f"video_overview_{fmt}"
    (nb.dir / "outputs").mkdir(parents=True, exist_ok=True)
    (nb.dir / "outputs" / f"{stem}.json").write_text(json.dumps(deck, ensure_ascii=False, indent=1), encoding="utf-8")
    return deck


def produce_from_deck(nb: Notebook, deck: dict, style: str = "classic", engine: str = "auto",
                      autoplay: bool = True, progress=None) -> dict:
    """Step 2: render a (possibly edited) deck — slide pictures, slides PDF, narration and the mp4."""
    out_dir = nb.dir / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    fmt = deck.get("format", "explainer")
    for s in deck["slides"]:
        s["bullets"] = [str(b) for b in (s.get("bullets") or [])][:6]
        s["narration"] = str(s.get("narration") or s.get("notes") or " ".join(s["bullets"]) or s.get("title", ""))
        s["ref"] = str(s.get("ref", ""))
    stem = f"video_overview_{fmt}"
    if progress: progress(25, "ਸਲਾਈਡਾਂ ਰੈਂਡਰ ਕਰ ਰਿਹਾ ਹਾਂ…")
    pngs = render_slides(deck, out_dir / f"{stem}_slides", style_name=style, nb_name=nb.name)
    pdf = slides_pdf(pngs, out_dir / f"{stem}_slides.pdf")
    mp4, seconds = assemble(deck, pngs, out_dir / f"{stem}.mp4", engine=engine, progress=progress)
    deck.update({"mp4": str(mp4), "seconds": seconds, "slides_pdf": str(pdf), "slide_pngs": [str(p) for p in pngs],
                 "style": style, "status": "done", "build_seconds": round(time.time() - t0, 1),
                 "honest_note": deck.get("honest_note") or
                 "narrated slides with smooth motion, fade transitions & Virasat music bed"})
    (out_dir / f"{stem}.json").write_text(json.dumps(deck, ensure_ascii=False, indent=1), encoding="utf-8")
    if autoplay:
        _open_and_play(mp4)
    return deck


def produce(nb: Notebook, fmt: str = "explainer", style: str = "classic", focus: str = "", brain: str = "auto",
            engine: str = "auto", autoplay: bool = True, progress=None, lang: str = "pa") -> dict:
    if engine == "auto" and brain == "offline":
        engine = "mms_local"
    if progress: progress(5, "ਸਲਾਈਡਾਂ ਲਿਖ ਰਿਹਾ ਹਾਂ…")
    deck = outline(nb, fmt=fmt, focus=focus, brain=brain, lang=lang)
    return produce_from_deck(nb, deck, style=style, engine=engine, autoplay=autoplay, progress=progress)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2 or a[0] != "produce":
        print(__doc__); sys.exit(0)
    nb = Notebook(a[1])
    opt = lambda k, d: next((x.split("=", 1)[1] for x in a if x.startswith(f"--{k}=")), d)
    deck = produce(nb, fmt=opt("format", "explainer"), style=opt("style", "classic"), focus=opt("focus", ""),
                   brain=opt("brain", "auto"), engine=opt("engine", "mms_local"), autoplay="--no-play" not in a,
                   progress=lambda p, m: print(f"[{p:3d}%] {m}", flush=True), lang=opt("lang", "pa"))
    print(json.dumps({k: deck[k] for k in ("title", "mp4", "seconds", "slides_pdf", "build_seconds")}, ensure_ascii=False, indent=1))
    for i, s in enumerate(deck["slides"], 1):
        print(f"  {i}. {s['title']} — {s['bullets']}")
