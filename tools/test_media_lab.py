# -*- coding: utf-8 -*-
"""
test_media_lab.py — 🎞 Media Lab ਦਾ ਅਸਲ ਟੈਸਟ (ਹਰ ਵੀਡੀਓ/ਆਵਾਜ਼ ਕੰਮ ਮਾਪ ਕੇ)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ffmpeg ਨਾਲ ਇੱਕ ਟੈਸਟ ਵੀਡੀਓ (12 s: ਟੋਨ, ਫਿਰ 3 s ਚੁੱਪ, ਫਿਰ ਟੋਨ) ਬਣਾ ਕੇ ਹਰ ਕੰਮ ਦਾ ਨਤੀਜਾ ਮਾਪਦਾ ਹੈ:
ਲੰਬਾਈ, ਆਕਾਰ, ਆਵਾਜ਼ ਦੀ ਉੱਚਾਈ, ਲਿਖਤ ਸੱਚਮੁੱਚ ਦਿਸਦੀ ਹੈ ਜਾਂ ਨਹੀਂ. ਲਿਖਤ→ਆਵਾਜ਼ ਨਕਲੀ ਟੋਨ ਨਾਲ ਪਰਖੀ ਜਾਂਦੀ
ਹੈ (ਅਸਲ narrators ਨੂੰ internet/models ਚਾਹੀਦੇ ਹਨ), link ਤੋਂ ਲਿਆਉਣਾ ਇੱਕ local server ਤੋਂ.
ਕੁਝ ਵੀ ਤੁਹਾਡੀ media_library ਵਿੱਚ ਨਹੀਂ ਲਿਖਦਾ.

ਚਲਾਓ:  .venv/bin/python tools/test_media_lab.py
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

import functools
import http.server
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

import media_lab as ml

OK = FAIL = 0


def check(cond, msg):
    global OK, FAIL
    print(("  ✅ " if cond else "  ❌ ") + msg)
    OK += bool(cond)
    FAIL += (not cond)


def near(a, b, tol):
    return abs(a - b) <= tol


def frame(path, t, w=320):
    """ਇੱਕ frame → numpy (h, w, 3)."""
    info = ml.probe(path)
    h = int(round(info["height"] * w / info["width"] / 2)) * 2
    r = subprocess.run([ml.FFMPEG, "-v", "error", "-ss", str(t), "-i", path, "-frames:v", "1", "-vf", f"scale={w}:{h}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3).astype(float)


def loud_db(path, a=None, b=None):
    y = ml.load_mono16k(path)
    if a is not None:
        y = y[int(a * 16000):int(b * 16000)]
    return 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9)


def make_video(path, color="testsrc2", seconds=12, size="1280x720"):
    expr = "if(lt(t,4),0.3*sin(2*PI*440*t),if(lt(t,7),0,0.3*sin(2*PI*660*t)))"
    subprocess.run([ml.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", f"{color}=s={size}:r=30:d={seconds}",
                    "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={seconds}", "-shortest",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", path], check=True)
    return path


def main():
    t0 = time.time()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        ml.LIB = td / "lib"                       # ਤੁਹਾਡੀ ਲਾਇਬ੍ਰੇਰੀ ਨੂੰ ਨਾ ਛੂਹੋ
        v = make_video(str(td / "test.mp4"))
        info = ml.probe(v)

        print("1. ਜਾਣਕਾਰੀ ਅਤੇ ਕੱਟ")
        check(near(info["duration"], 12, 0.15) and info["width"] == 1280 and info["has_audio"],
              f"probe: {info['duration']:.2f}s {info['width']}×{info['height']} {info['fps']}fps")
        tr = ml.trim(v, "0:02", "5")
        check(near(ml.probe(tr)["duration"], 3, 0.15), f"ਕੱਟੋ 2-5s → {ml.probe(tr)['duration']:.2f}s")
        co = ml.cut_out(v, 4, 7)
        d = ml.probe(co)["duration"]
        check(near(d, 9, 0.2), f"ਵਿੱਚੋਂ ਹਟਾਓ 4-7s → {d:.2f}s")
        check(loud_db(co, 3.5, 4.5) > -20, "ਹਟਾਉਣ ਤੋਂ ਬਾਅਦ ਚੁੱਪ ਵਾਲਾ ਹਿੱਸਾ ਨਹੀਂ ਰਿਹਾ (4s ਤੇ ਸਿੱਧਾ ਦੂਜੀ ਟੋਨ)")

        print("\n2. ਆਕਾਰ, ਰਫ਼ਤਾਰ, ਘੁਮਾਉਣਾ, ਜੋੜਨਾ")
        for preset, mode in (("shorts", "fit"), ("square", "crop"), ("youtube", "pad")):
            r = ml.probe(ml.resize(v, preset, mode))
            check((r["width"], r["height"]) == ml.SIZES[preset], f"{preset} ({mode}) → {r['width']}×{r['height']}")
        s2 = ml.probe(ml.speed(v, 2))["duration"]
        s05 = ml.probe(ml.speed(v, 0.5))["duration"]
        check(near(s2, 6, 0.2) and near(s05, 24, 0.4), f"ਰਫ਼ਤਾਰ 2× → {s2:.2f}s, 0.5× → {s05:.2f}s")
        r = ml.probe(ml.rotate(v, "90"))
        check((r["width"], r["height"]) == (720, 1280), f"90° ਘੁਮਾਓ → {r['width']}×{r['height']}")
        v2 = make_video(str(td / "b.mp4"), "smptebars", 5, "640x480")
        j = ml.concat([v, v2], size="youtube")
        jr = ml.probe(j)
        check(near(jr["duration"], 17, 0.3) and (jr["width"], jr["height"]) == (1920, 1080),
              f"ਜੋੜੋ (ਵੱਖ ਆਕਾਰ) → {jr['duration']:.2f}s {jr['width']}×{jr['height']}")
        sc = ml.scenes(j)
        check(any(near(x, 12, 0.5) for x in sc), f"ਦ੍ਰਿਸ਼ ਬਦਲਣਾ ਲੱਭਿਆ: {sc[:5]}")

        print("\n3. ਆਵਾਜ਼")
        base = loud_db(v, 0, 4)
        up = loud_db(ml.volume(v, 6), 0, 4)
        check(near(up - base, 6, 0.7), f"+6 dB → {up - base:+.1f} dB")
        check(not ml.probe(ml.volume(v, mute=True))["has_audio"], "ਚੁੱਪ (ਆਵਾਜ਼ ਹਟਾਈ)")
        music = str(td / "music.wav")
        subprocess.run([ml.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=200:duration=4",
                        music], check=True)
        rep = ml.set_audio(v, music, "replace")
        check(near(ml.probe(rep)["duration"], 12, 0.3) and loud_db(rep, 5, 6) > -30,
              "ਆਵਾਜ਼ ਬਦਲੋ (ਛੋਟਾ ਸੰਗੀਤ ਦੁਹਰਾਇਆ, ਪੂਰੀ ਲੰਬਾਈ)")
        mix = ml.set_audio(v, music, "mix", music_db=-12)
        check(loud_db(mix, 5, 6) > -45 and near(ml.probe(mix)["duration"], 12, 0.3),
              f"ਸੰਗੀਤ ਮਿਲਾਓ: ਚੁੱਪ ਹਿੱਸੇ ਵਿੱਚ ਹੁਣ ਸੰਗੀਤ ({loud_db(mix, 5, 6):.0f} dB)")
        fd = ml.fade(v, 1, 1)
        check(loud_db(fd, 0, 0.2) < loud_db(fd, 2, 3) - 10, "fade: ਸ਼ੁਰੂ ਵਿੱਚ ਆਵਾਜ਼ ਹੌਲੀ-ਹੌਲੀ")
        sil = ml.silent_parts(v)
        check(len(sil) == 1 and near(sil[0][0], 4, 0.15) and near(sil[0][1], 7, 0.15), f"ਚੁੱਪ ਲੱਭੀ: {sil}")
        ns, removed = ml.remove_silence(v)
        check(near(removed, 2.7, 0.3) and near(ml.probe(ns)["duration"], 12 - removed, 0.3),
              f"ਚੁੱਪ ਹਟਾਈ: {removed}s ਘੱਟ → {ml.probe(ns)['duration']:.2f}s")
        mp3 = ml.extract_audio(v, "mp3")
        check(near(ml.probe(mp3)["duration"], 12, 0.2) and not ml.probe(mp3)["has_video"], "ਆਵਾਜ਼ ਕੱਢੋ (mp3)")

        print("\n4. ਗੁਰਮੁਖੀ ਲਿਖਤ ਅਤੇ subtitles")
        png = ml.render_text_png("ਵਾਹਿਗੁਰੂ ਜੀ ਕਾ ਖ਼ਾਲਸਾ", td / "t.png", (800, 200), 60, box=False, valign="middle")
        from PIL import Image
        alpha = np.array(Image.open(png))[..., 3]
        check(alpha.max() == 255 and 0.03 < (alpha > 0).mean() < 0.6, f"ਗੁਰਮੁਖੀ ਤਸਵੀਰ ਬਣੀ ({(alpha > 0).mean():.0%} ਭਰੀ)")
        tx = ml.add_text(v, "ਅਮ੍ਰਿਤ ਵਿਰਾਸਤ — ਟੈਸਟ", 0, 3, "bottom")
        diff_in = np.abs(frame(tx, 1.0)[150:] - frame(v, 1.0)[150:]).mean()
        diff_out = np.abs(frame(tx, 6.0) - frame(v, 6.0)).mean()
        check(diff_in > 3 and diff_out < 2, f"ਸਿਰਲੇਖ 0-3s ਵਿੱਚ ਦਿਸਦਾ (ਫ਼ਰਕ {diff_in:.1f}), ਬਾਅਦ ਵਿੱਚ ਨਹੀਂ ({diff_out:.1f})")
        srt = ml.write_srt([{"start": 0.5, "end": 3.0, "text": "ਪਹਿਲੀ ਲਾਈਨ ਗੁਰਮੁਖੀ ਵਿੱਚ"},
                            {"start": 7.5, "end": 10.0, "text": "ਦੂਜੀ ਲਾਈਨ"}], td / "a.srt")
        back = ml.read_srt(srt)
        check(len(back) == 2 and back[1]["text"] == "ਦੂਜੀ ਲਾਈਨ" and near(back[1]["start"], 7.5, 0.01), "srt ਲਿਖੋ/ਪੜ੍ਹੋ")
        burned = ml.subtitles(v, srt, burn=True)
        dsub = np.abs(frame(burned, 1.5)[150:] - frame(v, 1.5)[150:]).mean()
        check(dsub > 2, f"subtitles ਤਸਵੀਰ ਵਿੱਚ ਪੱਕੇ (ਫ਼ਰਕ {dsub:.1f})")
        soft = ml.subtitles(v, srt, burn=False)
        st = subprocess.run([ml.FFPROBE, "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", soft],
                            capture_output=True, text=True).stdout.split()
        check("subtitle" in st, f"subtitles ਵੱਖਰੀ track ਵਜੋਂ: {st}")

        print("\n5. ਆਵਾਜ਼ → ਵੀਡੀਓ, ਲਿਖਤ → ਆਵਾਜ਼ → ਵੀਡੀਓ")
        av = ml.audio_to_video(mp3, None, "ਕੀਰਤਨ — ਟੈਸਟ", "youtube", True, srt)
        ai = ml.probe(av)
        check((ai["width"], ai["height"]) == (1920, 1080) and near(ai["duration"], 12, 0.3) and ai["has_audio"],
              f"ਆਵਾਜ਼→ਵੀਡੀਓ: {ai['width']}×{ai['height']} {ai['duration']:.1f}s")
        os.environ["AMRIT_TEST_FAKE_TTS"] = "1"
        text = ("ਪੰਜਾਬ ਦੀ ਧਰਤੀ ਉੱਤੇ ਸਵੇਰ ਦਾ ਚਾਨਣ ਫੈਲ ਰਿਹਾ ਸੀ। ਪਿੰਡ ਦੇ ਬਾਹਰਵਾਰ ਪੁਰਾਣੇ ਖੂਹ ਉੱਤੇ ਟੱਲੀਆਂ ਵੱਜ ਰਹੀਆਂ ਸਨ। "
                "ਬਜ਼ੁਰਗ ਸੱਥ ਵਿੱਚ ਬੈਠੇ ਸਨ।")
        tts = ml.text_to_audio(text, "gtts", py=sys.executable)
        ss = tts["sentences"]
        check(len(ss) == 3 and all(ss[i]["end"] <= ss[i + 1]["start"] for i in range(2)),
              f"ਲਿਖਤ→ਆਵਾਜ਼: 3 ਵਾਕ, ਸਮੇਂ ਤਰਤੀਬ ਵਿੱਚ ({[s['start'] for s in ss]})")
        check(near(ml.probe(tts["path"])["duration"], ss[-1]["end"], 0.3) and Path(tts["srt"]).exists(),
              "ਆਵਾਜ਼ ਦੀ ਲੰਬਾਈ = ਆਖ਼ਰੀ ਵਾਕ ਦਾ ਅੰਤ; subtitles ਆਪੇ ਬਣੇ")
        tv = ml.text_to_video(text, "gtts", title="ਪਿੰਡ ਦੀ ਸਵੇਰ")
        vi = ml.probe(tv["video"])
        check(vi["has_video"] and vi["has_audio"] and near(vi["duration"], ml.probe(tv["audio"])["duration"], 0.6),
              f"ਲਿਖਤ→ਵੀਡੀਓ: {vi['duration']:.1f}s, ਹਰ ਵਾਕ ਦੀ ਸਲਾਈਡ")
        del os.environ["AMRIT_TEST_FAKE_TTS"]

        print("\n6. ਲਿਖਤ ਦੇ ਸੰਦ")
        check(ml.dev_to_gurmukhi("पंजाबी भाषा") == "ਪੰਜਾਬੀ ਭਾਸ਼ਾ" or ml.dev_to_gurmukhi("पंजाबी") == "ਪੰਜਾਬੀ",
              f"ਦੇਵਨਾਗਰੀ→ਗੁਰਮੁਖੀ: पंजाबी → {ml.dev_to_gurmukhi('पंजाबी')}")
        y = np.concatenate([np.sin(np.arange(16000 * 30) * 0.05) * 0.3, np.zeros(16000 * 2),
                            np.sin(np.arange(16000 * 8) * 0.05) * 0.3]).astype(np.float32)
        ch = ml.speech_chunks(y)
        check(all(b - a <= 25.5 for a, b in ch) and len(ch) >= 3 and near(ch[-1][1], 40, 0.3),
              f"ਆਵਾਜ਼ ਟੁਕੜੇ (≤25s, ਚੁੱਪ ਤੇ): {[(round(a, 1), round(b, 1)) for a, b in ch]}")
        story = ("ਗੁਰੂ ਨਾਨਕ ਦੇਵ ਜੀ ਨੇ ਕਰਤਾਰਪੁਰ ਵਸਾਇਆ। ਉੱਥੇ ਉਹਨਾਂ ਨੇ ਖੇਤੀ ਕੀਤੀ ਅਤੇ ਲੰਗਰ ਚਲਾਇਆ। "
                 "ਕਰਤਾਰਪੁਰ ਵਿੱਚ ਸੰਗਤ ਰੋਜ਼ ਕੀਰਤਨ ਸੁਣਦੀ ਸੀ। ਭਾਈ ਲਹਿਣਾ ਜੀ ਕਰਤਾਰਪੁਰ ਆਏ ਅਤੇ ਸੇਵਾ ਕੀਤੀ। "
                 "ਮੀਂਹ ਵਾਲੇ ਦਿਨ ਵੀ ਸੇਵਾ ਨਹੀਂ ਰੁਕੀ। ਬਾਅਦ ਵਿੱਚ ਭਾਈ ਲਹਿਣਾ ਜੀ ਗੁਰੂ ਅੰਗਦ ਦੇਵ ਜੀ ਬਣੇ।")
        segs = [{"start": i * 70.0, "end": i * 70 + 60.0, "text": s} for i, s in enumerate(story.split("। "))]
        sm = ml.summarize(story, segs, "pa", "short", "ਕਰਤਾਰਪੁਰ")
        body = sm["markdown"]
        check("## ਮੁੱਖ ਗੱਲਾਂ" in body and "ਕਰਤਾਰਪੁਰ" in body and "ਸਮਾਂ-ਰੇਖਾ" in body,
              f"ਸਾਰ ਬਣਿਆ ({sm['engine'][:40]}…)")
        try:
            ml.transcribe(mp3, "pa")
            check(True, "ਆਵਾਜ਼→ਲਿਖਤ ਚੱਲਿਆ (ਇਸ ਮਸ਼ੀਨ ਤੇ engine ਲੱਗਾ ਹੈ)")
        except RuntimeError as e:
            check("faster-whisper" in str(e), "ਆਵਾਜ਼→ਲਿਖਤ engine ਨਾ ਹੋਵੇ ਤਾਂ ਸਾਫ਼ ਦੱਸਦਾ ਹੈ ਕਿ ਕੀ ਲਾਉਣਾ")

        print("\n7. link ਤੋਂ ਲਿਆਉਣਾ (local server ਤੋਂ, yt-dlp)")
        if ml.ytdlp_cmd():
            class _Quiet(http.server.SimpleHTTPRequestHandler):
                def log_message(self, *a, **k):
                    pass

                def handle(self):
                    try:
                        super().handle()
                    except (ConnectionResetError, BrokenPipeError):
                        pass                       # yt-dlp ਪਹਿਲਾਂ ਸਿਰਫ਼ ਝਾਤੀ ਮਾਰਦਾ ਹੈ
            handler = functools.partial(_Quiet, directory=str(td))
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{srv.server_address[1]}/test.mp4"
            os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"
            try:
                dv = ml.download(url, "video", subtitles=False)
                check(dv["files"] and near(ml.probe(dv["files"][0])["duration"], 12, 0.3), "ਵੀਡੀਓ ਲਿਆਂਦੀ")
                da = ml.download(url, "audio", subtitles=False)
                check(da["files"] and da["files"][0].endswith(".mp3") and not ml.probe(da["files"][0])["has_video"],
                      "ਸਿਰਫ਼ ਆਵਾਜ਼ (mp3) ਲਿਆਂਦੀ")
            finally:
                srv.shutdown()
        else:
            print("  ⏭ yt-dlp ਨਹੀਂ ਲੱਗਾ (brew install yt-dlp deno) — ਇਹ ਹਿੱਸਾ ਛੱਡਿਆ")
        items = ml.list_library()
        check(len(items) > 10 and {"edits", "videos"} <= {i["kind"] for i in items}, f"ਲਾਇਬ੍ਰੇਰੀ: {len(items)} ਫਾਈਲਾਂ")

    print(f"\n{OK}/{OK + FAIL} ਠੀਕ · {time.time() - t0:.0f}s")
    for k, (ok, what, how) in ml.status().items():
        print(f"   {'✅' if ok else '❌'} {k}: {what}" + ("" if ok else f"  → {how}"))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
