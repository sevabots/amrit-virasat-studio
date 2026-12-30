# -*- coding: utf-8 -*-
"""
arrange_video.py — 🎬 ਅਰੇਂਜ ਦੀ ਤਸਵੀਰ: ਕਈ ਪਰਤਾਂ, ਤਸਵੀਰਾਂ, ਸਿਰਲੇਖ, ਰਲਾਅ, ਸੁਰਖੀਆਂ   (2026-11-22)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Why. The comparison with Kdenlive, Shotcut, DaVinci Resolve and CapCut (docs/VIDEO_COMPARISON.md) found that the
Studio had many one-shot video tools (Media Lab: trim, join, speed, text, subtitles, silence cut) and an Arrange
video track that only joined clips end to end. Every editor above is built on a layered picture timeline. That is
this file, inside 🎚 Arrange, so song + background music + voice + picture are one project:

  canvas         16:9 · 9:16 (Shorts / Reels) · 1:1 · 4:5, 30 fps (project["video"])
  layers         every video track is a layer; a track higher in the list is drawn over the ones below
                 (Shotcut / Kdenlive: V2 over V1)
  clips          video (its own sound stays in the mix) · image (photo, with optional slow zoom) ·
                 title (Gurmukhi text drawn by the Studio's own text renderer, so ਮਾਤਰਾਂ are shaped right)
  place          a box on the canvas: full · picture-in-picture corners · halves; fit (bars) or fill (crop);
                 opacity
  transitions    a later clip covers an earlier one on the same track; where they overlap, its fade-in is a
                 dissolve (the picture) and a crossfade (the sound) — Shotcut makes a transition from an
                 overlap the same way. make_transition() makes one at a cut, half before and half after, from
                 the clips' spare material (Kdenlive's "mix", 1 s by default)
  fades          a clip's fade in / out fades its picture to what lies below (black at the bottom)
  captions       an .srt (yours, or made by speech → text) drawn over everything, line by line
  frame_at()     the picture at any time — made by the SAME graph as the export, so the preview is the export
  export()       MP4 (H.264 + AAC) with the whole mix

All of it is one ffmpeg filter graph: a black canvas, then each clip trimmed, faded, placed and overlaid at its
time. Ideas from Shotcut and Kdenlive source (GPL) — no code copied.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import arrange as ar

ASPECTS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}
ASPECT_LABEL = {"16:9": "16:9 · YouTube", "9:16": "9:16 · Shorts / Reels", "1:1": "1:1 · square", "4:5": "4:5 · Instagram"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
VISUAL = ("video", "image", "title")
LAYOUTS = {   # x, y, w, h as parts of the canvas
    "full": (0.0, 0.0, 1.0, 1.0),
    "pip_tr": (0.63, 0.04, 0.33, 0.33), "pip_tl": (0.04, 0.04, 0.33, 0.33),
    "pip_br": (0.63, 0.63, 0.33, 0.33), "pip_bl": (0.04, 0.63, 0.33, 0.33),
    "left": (0.0, 0.0, 0.5, 1.0), "right": (0.5, 0.0, 0.5, 1.0),
    "top": (0.0, 0.0, 1.0, 0.5), "bottom": (0.0, 0.5, 1.0, 0.5),
}
LAYOUT_LABEL = {"full": "⬛ ਪੂਰੀ · full", "pip_tr": "◳ ਕੋਨਾ ਉੱਪਰ ਸੱਜੇ · top right", "pip_tl": "◰ ਕੋਨਾ ਉੱਪਰ ਖੱਬੇ · top left",
                "pip_br": "◲ ਕੋਨਾ ਹੇਠਾਂ ਸੱਜੇ · bottom right", "pip_bl": "◱ ਕੋਨਾ ਹੇਠਾਂ ਖੱਬੇ · bottom left",
                "left": "▌ ਖੱਬਾ ਅੱਧ · left half", "right": "▐ ਸੱਜਾ ਅੱਧ · right half",
                "top": "▀ ਉੱਪਰਲਾ ਅੱਧ · top half", "bottom": "▄ ਹੇਠਲਾ ਅੱਧ · bottom half"}
MIX_DEFAULT = 1.0          # Kdenlive's default mix duration
KB_ZOOM = 0.12             # slow zoom on photos: 1.00 → 1.12 over the clip
MAX_CAPTIONS = 600


def _media():
    try:
        import media_lab
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "media"))
        import media_lab
    return media_lab


# ── settings ──
def settings(project: dict) -> dict:
    v = project.setdefault("video", {})
    v.setdefault("aspect", "16:9")
    v.setdefault("fps", 30)
    v.setdefault("captions", None)
    return v


def canvas(project: dict) -> tuple:
    v = settings(project)
    W, H = ASPECTS.get(v["aspect"], ASPECTS["16:9"])
    return W, H, int(v.get("fps") or 30)


def set_aspect(project: dict, aspect: str) -> None:
    if aspect not in ASPECTS:
        raise ValueError(aspect)
    settings(project)["aspect"] = aspect


def set_captions(project: dict, srt: str | None, font_px: int | None = None) -> int:
    """An .srt drawn over the picture (None = off). → number of lines."""
    v = settings(project)
    if not srt:
        v["captions"] = None
        return 0
    lines = _media().read_srt(srt)
    v["captions"] = {"srt": str(Path(srt).resolve()), "font_px": font_px}
    return len(lines)


def is_visual(c: dict) -> bool:
    return c.get("type") in VISUAL


# ── clips ──
def _base_clip(kind, name, start, length):
    return {"id": ar._id(), "type": kind, "name": name[:40], "start": float(start), "offset": 0.0, "length": float(length),
            "file_length": None, "gain_db": 0.0, "fade_in": 0.0, "fade_out": 0.0,
            "fade_in_shape": "linear", "fade_out_shape": "linear", "mute": False, "layout": "full", "fit": "fit",
            "opacity": 1.0}


def add_image_clip(project: dict, tr: dict, path: str, start: float = 0.0, length: float = 5.0,
                   ken_burns: bool = True) -> dict:
    """A photo on a video track: free length, an optional slow zoom (Ken Burns)."""
    if tr["kind"] != "video":
        raise ValueError("ਤਸਵੀਰ ਸਿਰਫ਼ ਵੀਡੀਓ ਟ੍ਰੈਕ ਉੱਤੇ · images go on video tracks")
    c = _base_clip("image", Path(path).stem, start, length)
    c.update(file=str(Path(path).resolve()), ken_burns=bool(ken_burns), fit="fill")
    tr["clips"].append(c)
    return c


def add_title_clip(project: dict, tr: dict, text: str, start: float = 0.0, length: float = 4.0, font_px: int | None = None,
                   color: str = "#FFFFFF", valign: str = "bottom", box: bool = True) -> dict:
    """Text on the picture (Gurmukhi shaped by the Studio's text renderer). Free length; fades 0.4 s."""
    if tr["kind"] != "video":
        raise ValueError("ਸਿਰਲੇਖ ਸਿਰਫ਼ ਵੀਡੀਓ ਟ੍ਰੈਕ ਉੱਤੇ · titles go on video tracks")
    c = _base_clip("title", text.split("\n")[0] or "ਸਿਰਲੇਖ", start, length)
    c.update(text=text, font_px=font_px, color=color, valign=valign, box=bool(box), fade_in=0.4, fade_out=0.4)
    tr["clips"].append(c)
    return c


def edit_title(c: dict, **kw) -> dict:
    for k in ("text", "font_px", "color", "valign", "box"):
        if k in kw:
            c[k] = kw[k]
    if "text" in kw:
        c["name"] = (kw["text"].split("\n")[0] or "ਸਿਰਲੇਖ")[:40]
    return c


def set_layout(c: dict, layout: str | None = None, fit: str | None = None, opacity: float | None = None) -> dict:
    if layout is not None:
        if layout not in LAYOUTS:
            raise ValueError(layout)
        c["layout"] = layout
    if fit is not None:
        c["fit"] = "fill" if fit == "fill" else "fit"
    if opacity is not None:
        c["opacity"] = float(min(1.0, max(0.0, opacity)))
    return c


def video_tracks(project: dict) -> list:
    return [t for t in project["tracks"] if t["kind"] == "video"]


def layers(project: dict) -> list:
    """[(track, clip)] in drawing order: bottom track first (the last in the list), and on one track by start
    time (a later clip covers an earlier one)."""
    out = []
    for tr in reversed(video_tracks(project)):
        if tr.get("mute"):
            continue
        order = sorted(enumerate(tr["clips"]), key=lambda ic: (ic[1]["start"], ic[0]))
        out += [(tr, c) for _, c in order if is_visual(c) and not c.get("mute")]
    return out


def _dissolves(c: dict) -> bool:
    """Videos and photos dissolve into what they cover; a title is text over the picture and only fades."""
    return c.get("type") in ("video", "image") and not c.get("mute")


def overlaps(project: dict) -> dict:
    """clip id → seconds it overlaps the clip it covers on the same track (that part is a dissolve)."""
    res = {}
    for tr in video_tracks(project):
        cs = sorted([c for c in tr["clips"] if _dissolves(c)], key=lambda c: c["start"])
        for i, b in enumerate(cs):
            best = 0.0
            for a in cs[:i]:
                if a["start"] < b["start"] < ar.clip_end(a):
                    best = max(best, min(ar.clip_end(a), ar.clip_end(b)) - b["start"])
            if best > 0.001:
                res[b["id"]] = round(best, 4)
    return res


def transitions(project: dict) -> list:
    """[{track, a, b, start, length}] — every dissolve between two clips on one track."""
    out = []
    for tr in video_tracks(project):
        cs = sorted([c for c in tr["clips"] if _dissolves(c)], key=lambda c: c["start"])
        for i, b in enumerate(cs):
            for a in cs[:i]:
                if a["start"] < b["start"] < ar.clip_end(a):
                    out.append({"track": tr["id"], "a": a["id"], "b": b["id"], "start": b["start"],
                                "length": round(min(ar.clip_end(a), ar.clip_end(b)) - b["start"], 4)})
    return out


def _spare_after(c):
    return 1e9 if c["type"] != "video" else max(0.0, (c.get("file_length") or 0) - c["offset"] - c["length"])


def _spare_before(c):
    return 1e9 if c["type"] != "video" else max(0.0, c["offset"])


def make_transition(project: dict, cid: str, seconds: float = MIX_DEFAULT) -> float:
    """A dissolve at the cut before clip `cid` (it must touch or nearly touch the clip before it on its track).
    Half the length comes from after the cut (the earlier clip is made longer) and half from before it (the later
    clip starts earlier), each from the file's spare material, so the cut keeps its place in the song
    (Kdenlive's mix). → the length made (less when the files have less to spare)."""
    tr, b = ar.find_clip(project, cid)
    if not _dissolves(b):
        raise ValueError("ਸਿਰਲੇਖ ਰਲਦਾ ਨਹੀਂ, ਸਿਰਫ਼ fade ਹੁੰਦਾ ਹੈ · a title fades, it does not dissolve")
    prev = [c for c in tr["clips"] if c is not b and _dissolves(c)
            and abs(ar.clip_end(c) - b["start"]) < 0.25 and c["start"] < b["start"]]
    if not prev:
        raise ValueError("ਇਸ clip ਤੋਂ ਪਹਿਲਾਂ ਨਾਲ ਲੱਗਦਾ clip ਨਹੀਂ · no clip right before this one on its track")
    a = max(prev, key=ar.clip_end)
    cut = b["start"]
    a_end_extra = cut - ar.clip_end(a)                  # a small gap is closed too
    want = max(0.04, float(seconds))
    sa, sb = _spare_after(a) - max(0.0, a_end_extra), _spare_before(b)
    da = min(want / 2, max(0.0, sa))
    db = min(want - da, sb)
    da = min(want - db, max(0.0, sa))                    # whatever one side cannot give, the other gives
    if da + db < 0.04:
        raise ValueError("ਫ਼ਾਈਲਾਂ ਵਿੱਚ ਵਾਧੂ ਹਿੱਸਾ ਨਹੀਂ · the files have no spare material at the cut")
    a["length"] = (cut + da) - a["start"]
    b["start"] -= db
    b["offset"] -= db if b["type"] == "video" else 0.0
    b["length"] += db
    b["fade_in"] = round(da + db, 4)
    b["fade_in_shape"] = "constant_power"                # the sound: a crossfade without a dip
    a["fade_out"] = 0.0
    return round(da + db, 4)


# ── the graph ──
def _even(x):
    return max(2, int(round(x / 2.0)) * 2)


def _title_png(c, W, H, folder, scale=1.0):
    fp = int(c["font_px"] * scale) if c.get("font_px") else max(10, H // 12)   # default: 1/12 of the picture height
    key = hashlib.md5(repr((c.get("text"), fp, c.get("color"), c.get("valign"), c.get("box"), W, H)).encode()).hexdigest()[:12]
    out = Path(folder) / f"title_{key}.png"
    if not out.exists():
        _media().render_text_png(c.get("text") or "", str(out), size=(W, H), font_px=fp, color=c.get("color") or "#FFFFFF",
                                 bg=None, box=c.get("box", True), valign=c.get("valign") or "bottom")
    return str(out)


def _caption_clips(project, W, H, folder, t0, t1):
    cap = settings(project).get("captions")
    if not cap or not cap.get("srt") or not os.path.exists(cap["srt"]):
        return []
    out = []
    fp = cap.get("font_px") or max(26, H // 20)
    for s in _media().read_srt(cap["srt"])[:MAX_CAPTIONS]:
        if s["end"] <= t0 or s["start"] >= t1:
            continue
        c = _base_clip("title", "cc", s["start"], max(0.05, s["end"] - s["start"]))
        c.update(text=s["text"], font_px=fp, valign="bottom", box=True, color="#FFFFFF")
        out.append(c)
    return out


def _build(project, t0, t1, folder, scale=1.0):
    """→ (ffmpeg inputs, filter graph, output label, W, H, fps) for the picture on [t0, t1)."""
    W0, H0, fps = canvas(project)
    W, H = _even(W0 * scale), _even(H0 * scale)
    dur = max(1.0 / fps, t1 - t0)
    inputs, filt = [], [f"color=c=black:s={W}x{H}:r={fps}:d={dur:.4f},format=yuv420p[base]"]
    last = "base"
    ov = overlaps(project)
    items = [(c, ov.get(c["id"], 0.0)) for _, c in layers(project)]
    items += [(c, 0.0) for c in _caption_clips(project, W0, H0, folder, t0, t1)]
    k = 0
    for c, overlap in items:
        start, length = c["start"], c["length"]
        end = start + length
        vs, ve = max(start, t0), min(end, t1)
        if ve - vs < 1e-4:
            continue
        if c["type"] in ("video", "image") and (c.get("missing") or not c.get("file") or not os.path.exists(c["file"])):
            continue
        skip = vs - start
        fi = max(float(c.get("fade_in") or 0.0), overlap)
        fo = float(c.get("fade_out") or 0.0)
        fi, fo = min(fi, length), min(fo, length)
        # L: where the input starts inside the clip. As late as possible (a preview in the middle of a long clip
        # must not decode it all), but never inside a fade, so every fade keeps its true place.
        L = 0.0 if (skip < fi or length - fo < fi) else min(skip, max(0.0, length - fo))
        if c["type"] == "video":
            inputs += ["-ss", f"{c['offset'] + L:.4f}", "-t", f"{ve - start - L + 0.05:.4f}", "-i", c["file"]]
        else:
            src = c["file"] if c["type"] == "image" else _title_png(c, W, H, folder, scale)
            inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{ve - start - L + 0.05:.4f}", "-i", src]
        idx = sum(1 for x in inputs if x == "-i") - 1
        x, y, bw, bh = LAYOUTS.get(c.get("layout") or "full", LAYOUTS["full"])
        if c["type"] == "title":
            x, y, bw, bh = LAYOUTS["full"]
        X, Y, BW, BH = int(round(x * W)), int(round(y * H)), _even(bw * W), _even(bh * H)
        ch = [f"[{idx}:v]"]
        steps = [f"fps={fps}"] if c["type"] == "video" else []
        if c["type"] == "image" and c.get("ken_burns"):
            n = max(1, int(round(length * fps)))
            steps += [f"scale={BW * 2}:{BH * 2}:force_original_aspect_ratio=increase", f"crop={BW * 2}:{BH * 2}",
                      f"zoompan=z='1+{KB_ZOOM}*(on+{int(round(L * fps))})/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={BW}x{BH}:fps={fps}"]
        elif c["type"] == "title":
            steps += [f"scale={BW}:{BH}"]
        elif c.get("fit") == "fill":
            steps += [f"scale={BW}:{BH}:force_original_aspect_ratio=increase", f"crop={BW}:{BH}"]
        else:
            steps += [f"scale={BW}:{BH}:force_original_aspect_ratio=decrease", "format=yuva420p",
                      f"pad={BW}:{BH}:(ow-iw)/2:(oh-ih)/2:color=black@0"]
        steps += ["setsar=1", "format=yuva420p"]
        op = float(c.get("opacity", 1.0))
        if op < 0.999:
            steps += ["format=rgba", f"colorchannelmixer=aa={op:.3f}", "format=yuva420p"]
        if fi > 0.001 and L == 0.0:
            steps.append(f"fade=t=in:st=0:d={fi:.4f}:alpha=1")
        if fo > 0.001:
            steps.append(f"fade=t=out:st={max(0.0, length - fo - L):.4f}:d={fo:.4f}:alpha=1")
        steps.append(f"trim=start={skip - L:.4f}:duration={ve - vs:.4f}")
        steps.append(f"setpts=PTS-STARTPTS+{vs - t0:.4f}/TB")
        filt.append(ch[0] + ",".join(steps) + f"[c{k}]")
        filt.append(f"[{last}][c{k}]overlay=x={X}:y={Y}:eof_action=pass:format=auto[o{k}]")
        last = f"o{k}"
        k += 1
    filt.append(f"[{last}]format=yuv420p[vout]")
    return inputs, ";".join(filt), "vout", W, H, fps, k


def has_picture(project: dict) -> bool:
    return bool(layers(project)) or bool(settings(project).get("captions"))


def frame_at(project: dict, t: float, out_png: str, width: int = 640) -> str:
    """The picture at time t, from the same graph the export uses (so the preview is the export)."""
    W0, H0, fps = canvas(project)
    with tempfile.TemporaryDirectory() as td:
        inputs, graph, lab, W, H, fps, n = _build(project, float(t), float(t) + 2.0 / fps, td, scale=min(1.0, width / W0))
        cmd = [ar.FFMPEG, "-y", "-v", "error"] + inputs + ["-filter_complex", graph, "-map", f"[{lab}]",
                                                           "-frames:v", "1", out_png]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-600:])
    return out_png


def export(project: dict, out_path: str, progress=None, t0: float = 0.0, t1: float | None = None) -> dict:
    """The whole project as MP4: every picture layer + the full mix."""
    total = ar.project_length(project) if t1 is None else float(t1)
    if total - t0 <= 0:
        raise ValueError("ਪ੍ਰੋਜੈਕਟ ਖ਼ਾਲੀ ਹੈ · the project is empty")
    if not has_picture(project):
        raise ValueError("ਕੋਈ ਤਸਵੀਰ ਨਹੀਂ · no picture: add a video, a photo or a title to a video track")
    mix = Path(out_path).with_suffix(".mix.wav")
    ar.render(project, str(mix), t0, total, progress=(lambda p, m: progress(int(p * 0.5), m)) if progress else None)
    with tempfile.TemporaryDirectory() as td:
        inputs, graph, lab, W, H, fps, n = _build(project, t0, total, td)
        ai = sum(1 for x in inputs if x == "-i")
        cmd = [ar.FFMPEG, "-y", "-v", "error", "-progress", "pipe:1", "-nostats"] + inputs + ["-i", str(mix),
               "-filter_complex", graph, "-map", f"[{lab}]", "-map", f"{ai}:a", "-c:v", "libx264", "-preset", "veryfast",
               "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", f"{total - t0:.4f}",
               "-movflags", "+faststart", out_path]
        if progress:
            progress(55, f"🎬 ffmpeg · {n} ਪਰਤਾਂ")
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in p.stdout:
            if progress and line.startswith("out_time_ms="):
                try:
                    done = int(line.split("=")[1]) / 1e6
                    progress(55 + int(44 * min(1.0, done / max(0.01, total - t0))), f"🎬 {done:.0f}/{total - t0:.0f} s")
                except ValueError:
                    pass
        err = p.stderr.read()
        p.wait()
    try:
        os.remove(mix)
    except OSError:
        pass
    if p.returncode != 0:
        raise RuntimeError(err[-800:])
    return {"file": out_path, "seconds": round(total - t0, 3), "layers": n, "size": (W, H)}
