# -*- coding: utf-8 -*-
"""
test_notebook_plus.py — the NotebookLM-style additions, measured (no model, no internet, no microphone needed)
════════════════════════════════════════════════════════════════════════════════════════════════════════════
A fake text model answers by the JSON shape each prompt asks for, and records the prompts, so the test can
check that options really reach the model. Fake voices write short tones. Wikipedia is answered locally.

    .venv/bin/python tools/test_notebook_plus.py
"""
from __future__ import annotations

import os
import sys
import json
import time
import shutil
import zipfile
import tempfile
import subprocess
from datetime import date, timedelta
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
sys.path.insert(0, str(_R / "tools"))
import amrit_paths  # noqa: E402,F401

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="nbplus_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(TMP / "cfg")

import virasat_notebook as vn          # noqa: E402
import notebook_plus as nplus          # noqa: E402
import notebook_export as ne           # noqa: E402
import virasat_brain                   # noqa: E402

vn.NOTEBOOKS = TMP / "notebooks"
vn.NOTEBOOKS.mkdir()
OK, BAD = [], []


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


from fake_notebook import SAMPLE, FakeNarrator, install   # noqa: E402

FB = install()


def new_nb(name="ਸਾਜ਼ ਇਤਿਹਾਸ"):
    nb = vn.Notebook(name, create=True)
    if not nb.meta["sources"]:
        f = TMP / "sample.txt"
        f.write_text(SAMPLE, encoding="utf-8")
        nb.add_source(str(f))
    return nb


t0 = time.time()
print("\n1. Sources: more file types, Wikipedia, switching off, removing")
nb = new_nb()
src = TMP / "src"
src.mkdir()
ne.save_docx("# ਸਿਰਲੇਖ\n\nਸਾਰੰਗੀ ਲੋਕ ਸੰਗੀਤ ਦਾ ਸਾਜ਼ ਹੈ। ਇਸ ਦੀਆਂ ਤਾਰਾਂ ਗਜ਼ ਨਾਲ ਵਜਦੀਆਂ ਹਨ।", src / "a.docx", "ਸਾਰੰਗੀ")
ne.save_xlsx(["ਸਾਜ਼", "ਕਿਸਮ"], [["ਤਬਲਾ", "ਤਾਲ ਸਾਜ਼"], ["ਰਬਾਬ", "ਤੰਤੀ ਸਾਜ਼"]], src / "b.xlsx")
(src / "c.csv").write_text("ਸਾਜ਼,ਸਾਲ\nਹਾਰਮੋਨੀਅਮ,1840\nਗ੍ਰਾਮੋਫ਼ੋਨ,1887\n", encoding="utf-8")
(src / "d.html").write_text("<html><head><title>ਢੋਲ</title><script>x=1</script></head><body><nav>menu</nav>"
                            "<p>ਢੋਲ ਭੰਗੜੇ ਦਾ ਮੁੱਖ ਸਾਜ਼ ਹੈ ਅਤੇ ਲੱਕੜ ਦਾ ਬਣਿਆ ਹੁੰਦਾ ਹੈ।</p></body></html>", encoding="utf-8")
with zipfile.ZipFile(src / "e.epub", "w") as z:
    z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
               '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
    z.writestr("OEBPS/content.opf", '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf"><manifest>'
               '<item id="c1" href="ch1.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="c1"/></spine></package>')
    z.writestr("OEBPS/ch1.xhtml", "<html><body><h1>ਅਧਿਆਇ</h1><p>ਤਾਊਸ ਮੋਰ ਦੀ ਸ਼ਕਲ ਵਾਲਾ ਤੰਤੀ ਸਾਜ਼ ਹੈ ਜੋ ਗਜ਼ ਨਾਲ ਵਜਦਾ ਹੈ।</p></body></html>")
deck = {"title": "ਸਾਜ਼", "slides": [{"title": "ਸਿਤਾਰ", "bullets": ["ਸਿਤਾਰ ਦੀਆਂ ਸੱਤ ਮੁੱਖ ਤਾਰਾਂ ਹੁੰਦੀਆਂ ਹਨ।"], "notes": "n"}] * 2}
ne.save_pptx(deck, src / "f.pptx")
expect = {"a.docx": "ਸਾਰੰਗੀ", "b.xlsx": "ਰਬਾਬ", "c.csv": "1887", "d.html": "ਭੰਗੜੇ", "e.epub": "ਤਾਊਸ", "f.pptx": "ਸਿਤਾਰ"}
for fname, word in expect.items():
    e = nb.add_source(str(src / fname))
    txt = nb.source_text(e["id"])
    check(word in txt and e["kind"] == "doc", f"{fname}: text read ({e['chars']} chars, has '{word}')")
check("menu" not in nb.source_text("S5") and "x=1" not in nb.source_text("S5"), "web page: menus and scripts left out")


def fake_get(url):
    if "list=search" in url:
        return {"query": {"search": [{"title": "ਹਾਰਮੋਨੀਅਮ", "snippet": "<span>ਹਾਰਮੋਨੀਅਮ</span> ਇੱਕ ਸਾਜ਼", "wordcount": 900}]}}
    return {"query": {"pages": {"1": {"title": "ਹਾਰਮੋਨੀਅਮ", "extract": "ਹਾਰਮੋਨੀਅਮ ਇੱਕ ਹਵਾ ਵਾਲਾ ਸਾਜ਼ ਹੈ।\n\n== ਇਤਿਹਾਸ ==\nਇਹ ਕੀਰਤਨ ਵਿੱਚ ਵਜਦਾ ਹੈ।"}}}}


res = nplus.search_wikipedia("ਹਾਰਮੋਨੀਅਮ", getter=fake_get)
check(len(res) == 2 and res[0]["url"].startswith("https://pa.wikipedia.org/wiki/") and "<span>" not in res[0]["snippet"],
      "Wikipedia search: Punjabi + English results, clean snippets, article links")
nplus._get_json = fake_get
e = nb.add_source(res[0]["url"])
check(e["kind"] == "url" and "ਕੀਰਤਨ ਵਿੱਚ ਵਜਦਾ" in nb.source_text(e["id"]) and "==" not in nb.source_text(e["id"]),
      "Wikipedia article added as clean text through the API")
nb.set_source_enabled("S2", False)
check(all(c["source"] != "S2" for c in nb.retrieve("ਸਾਰੰਗੀ ਤਾਰਾਂ", 10)), "a switched-off source is not searched")
nb.set_source_enabled("S2", True)
check(any(c["source"] == "S2" for c in nb.retrieve("ਸਾਰੰਗੀ ਤਾਰਾਂ", 10)), "switched on again → searched again")
gone = nb.remove_source("S3")
e2 = nb.add_source(str(src / "c.csv"))
check(gone["id"] == "S3" and (nb.dir / "sources" / "_removed" / "S3.txt").exists() and e2["id"] == "S9",
      f"removing keeps the files in _removed/ and ids are never reused (new id {e2['id']})")

# YouTube without the yt_dlp Python module: the yt-dlp program (a stand-in script here) gives title + subtitles
fakebin = TMP / "bin"
fakebin.mkdir()
(fakebin / "yt-dlp").write_text("""#!/bin/sh
for a in "$@"; do case "$a" in --print) echo "ਕੀਰਤਨ ਦੀ ਵੀਡੀਓ"; exit 0;; esac; done
out=""; prev=""
for a in "$@"; do [ "$prev" = "-o" ] && out="$a"; prev="$a"; done
d=$(dirname "$out")
printf 'WEBVTT\n\n00:00.000 --> 00:02.000\nਹਾਰਮੋਨੀਅਮ ਕੀਰਤਨ ਵਿੱਚ ਵਜਦਾ ਹੈ।\n\n00:02.000 --> 00:04.000\nਹਾਰਮੋਨੀਅਮ ਕੀਰਤਨ ਵਿੱਚ ਵਜਦਾ ਹੈ।\n' > "$d/yt.pa.vtt"
""", encoding="utf-8")
(fakebin / "yt-dlp").chmod(0o755)
_saved, sys.modules["yt_dlp"] = sys.modules.get("yt_dlp"), None      # as if the module were not installed
_path = os.environ["PATH"]
os.environ["PATH"] = f"{fakebin}:{_path}"
try:
    e = nb.add_source("https://www.youtube.com/watch?v=abc")
    check(e["kind"] == "youtube" and e["title"] == "ਕੀਰਤਨ ਦੀ ਵੀਡੀਓ" and nb.source_text(e["id"]).count("ਵਜਦਾ") == 1,
          "YouTube through the yt-dlp program: title + subtitles, repeated lines once")
finally:
    os.environ["PATH"] = _path
    if _saved is None:
        del sys.modules["yt_dlp"]
    else:
        sys.modules["yt_dlp"] = _saved
tess = nplus.tesseract()
if tess and "pan" in nplus._ocr_langs(tess):
    from PySide6.QtGui import QImage, QPainter     # noqa: E402
    fam = ne.ensure_qt()
    img = QImage(1600, 400, QImage.Format_RGB32)
    img.fill(0xFFFFFF)
    pp = QPainter(img)
    ne.draw_text(pp, (80, 120, 1440, 250), "ਤਬਲਾ ਅਤੇ ਪਖਾਵਜ ਕੀਰਤਨ ਵਿੱਚ ਤਾਲ ਦਿੰਦੇ ਹਨ।", 64, "#000000", fam)
    pp.end()
    img.save(str(src / "scan.png"))
    e = nb.add_source(str(src / "scan.png"))
    check("ਕੀਰਤਨ" in nb.source_text(e["id"]) and "ਪਖਾਵਜ" in nb.source_text(e["id"]),
          f"scanned image read by Tesseract (Punjabi) without agentic_os: {nb.source_text(e['id']).strip()[:40]}")
else:
    print("  ⚠️ Tesseract with Punjabi (pan) not installed here — the OCR route was not tested")

print("\n2. No-AI outputs (brain='offline')")
nb2 = new_nb("ਬਿਨਾਂ AI")
for kind in nplus.OFFLINE:
    r = nb2.studio(kind, brain="offline")
    d = r["data"]
    check(d["_mode"] == "offline" and "No AI" in open(r["file"], encoding="utf-8").read(), f"{kind}: made without AI and says so")
q = nb2.last_output("quiz")["questions"]
check(all(0 <= x["answer"] < len(x["options"]) and x["options"][x["answer"]] in x["why"] and "_____" in x["q"] for x in q),
      f"quiz: {len(q)} questions, every answer is the word missing from its source sentence")
check(len({x["options"][x["answer"]] for x in q}) == len(q), "quiz: no answer repeats")
ev = nb2.last_output("timeline")["events"]
check([e["when"] for e in ev] == ["1840", "1875", "1887", "1902"], f"timeline in year order: {[e['when'] for e in ev]}")
mm = nb2.last_output("mind_map")
words = [b["name"] for b in mm["branches"]] + [x for b in mm["branches"] for x in b["leaves"]]
check(not any(nplus._VERBISH.search(w) for w in words) and "ਹਾਰਮੋਨੀਅਮ" in [b["name"] for b in mm["branches"]],
      f"mind map topics are nouns, not verbs ({', '.join(b['name'] for b in mm['branches'])})")
fc = nb2.last_output("flashcards")["cards"]
check(all("_____" in c["front"] and c["ref"].startswith("S1") for c in fc), f"flashcards: {len(fc)} fill-in-the-blank cards with references")
try:
    nb2.studio("faq", brain="offline")
    check(False, "faq without AI should explain")
except RuntimeError as e:
    check("needs a text model" in str(e) and "AI model" in str(e), "outputs that need AI say so clearly (English + Punjabi)")

print("\n3. With a text model: new outputs and options reach the prompt")
nb3 = new_nb("AI ਨਾਲ")
for kind in ("summary", "faq", "timeline", "briefing", "study_guide", "mind_map", "flashcards", "quiz", "blog", "report",
             "data_table", "infographic", "slide_deck"):
    r = nb3.studio(kind, brain="auto")
    check(r["mode"] == "ai:fake" and Path(r["file"]).exists(), f"{kind}: written by the model ({r['mode']})")
dt = nb3.last_output("data_table")
check(all(len(r) == len(dt["columns"]) for r in dt["rows"]) and len(dt["columns"]) == 4, "data table: ragged rows squared up")
check(nb3.last_output("quiz")["questions"][0]["answer"] == 0, "quiz answer 'A' → index 0")
FB.prompts.clear()
nb3.studio("quiz", count="more", difficulty="hard", lang="en")
p = FB.prompts[-1]
check("ਗਿਣਤੀ: ਲਗਭਗ 13" in p and "ਔਖਾ" in p and "Write everything in English" in p, "quiz options: more · hard · English in the prompt")
check(nb3.last_output("quiz")["_grounding"] is None, "English output over Punjabi sources: grounding not faked")
nb3.studio("report", prompt="ਕੀਰਤਨ ਦੇ ਸਾਜ਼ਾਂ ਦੀ ਤੁਲਨਾ")
check("ਕੀਰਤਨ ਦੇ ਸਾਜ਼ਾਂ ਦੀ ਤੁਲਨਾ" in FB.prompts[-1], "report: your own prompt is used")
nb3.studio("slide_deck", variant="presenter", count="fewer")
check("ਬੋਲਣ ਵਾਲੇ ਲਈ" in FB.prompts[-1] and "ਕੁੱਲ 5 ਸਲਾਈਡਾਂ" in FB.prompts[-1], "slide deck: presenter style, fewer slides")
FB.mode = "half"
r = nb3.studio("quiz")
check(r["mode"] == "offline" and r["data"]["_offline_reason"] == "the model's answer was incomplete",
      "a broken model answer → the no-AI quiz, with the reason")
FB.mode = "none"
r = nb3.studio("timeline")
check(r["mode"] == "offline" and r["data"]["_offline_reason"] == "no text model answered", "no model answering → no-AI timeline")
FB.mode = "ok"

print("\n4. Study progress")
cards = nb2.last_output("flashcards")["cards"][:3]
today = date(2026, 10, 28)
st = nplus.grade_card(nb2, cards[0], True, today)
check(st["box"] == 2 and st["due"] == (today + timedelta(days=1)).isoformat(), "knew a new card → box 2, review tomorrow")
st = nplus.grade_card(nb2, cards[0], True, today)
check(st["box"] == 3 and st["due"] == "2026-10-31", "knew it again → box 3, review in 3 days")
nplus.grade_card(nb2, cards[1], False, today)
due = nplus.due_cards(nb2, cards, today)
check(cards[0] not in due and due[0] == cards[2] and cards[1] in due, "due list: learnt card waits, new and missed cards come")
check(nplus.card_stats(nb2, cards)["known"] == 1, "card stats: 1 known")
nplus.record_quiz(nb2, 6, 8, [2, 5], "test")
h = nplus.quiz_history(nb2)
check(h[-1]["score"] == 6 and h[-1]["wrong"] == [2, 5], "quiz attempt saved with the wrong questions")

print("\n5. Chat: personas, follow-ups, saved history, notes")
FB.prompts.clear()
r = nplus.chat(nb3, "ਗ੍ਰਾਮੋਫ਼ੋਨ ਕਿਸ ਨੇ ਬਣਾਇਆ?", persona="guide")
check("patient teacher" in FB.prompts[-1] and r["mode"] == "llm:fake", "persona 'learning guide' reaches the model")
nplus.chat(nb3, "ਕਦੋਂ?", persona="default")
check("ਗ੍ਰਾਮੋਫ਼ੋਨ" in FB.prompts[-1], "short follow-up ('ਕਦੋਂ?') searches with the previous question")
hist = nplus.load_chat(nb3)
check(len(hist) == 2 and hist[0]["persona"] == "guide" and hist[0]["refs"], "chat history saved with personas and references")
kept = nplus.clear_chat(nb3)
check(kept and kept.exists() and not nplus.load_chat(nb3), "clearing the chat keeps a dated copy")
r = nb3.ask("ਗ੍ਰਾਮੋਫ਼ੋਨ ਕਿਸ ਨੇ ਬਣਾਇਆ?", brain="offline")
check(r["mode"] == "extractive" and "1887" in r["answer"], "no AI: the answer is the source sentence itself")
n1 = nplus.add_note(nb3, "ਗ੍ਰਾਮੋਫ਼ੋਨ 1887 ਵਿੱਚ ਬਣਿਆ।", origin="chat")
n2 = nplus.add_note(nb3, "ਮੇਰਾ ਨੋਟ: ਸ਼ੈਲਕ ਰਿਕਾਰਡ ਨਾਜ਼ੁਕ ਸਨ।")
nplus.remove_note(nb3, n1["id"])
e = nplus.notes_to_source(nb3)
check([n["id"] for n in nplus.list_notes(nb3)] == [n2["id"]] and "ਨਾਜ਼ੁਕ" in nb3.source_text(e["id"]),
      "notes: add, remove, turn into a source")

print("\n6. Exports")
out = TMP / "exports"
for kind in ("summary", "data_table", "flashcards", "quiz", "mind_map", "slide_deck", "infographic"):
    d = nb2.last_output(kind)
    md = (nb2.dir / "outputs" / f"{kind}.md").read_text(encoding="utf-8")
    for fmt, _ in ne.formats_for(kind):
        files = ne.export(kind, d, md, fmt, out / kind, title=nb2.name, style_name="heritage")
        f = Path(files[0])
        good = f.exists() and f.stat().st_size > 200
        if f.suffix == ".docx":
            good = good and "ਹਾਰਮੋਨੀਅਮ" in nplus._docx(f)[0]
        elif f.suffix == ".xlsx":
            good = good and "1840" in nplus._xlsx(f)[0]
        elif f.suffix == ".pptx":
            from pptx import Presentation
            prs = Presentation(str(f))
            good = good and len(prs.slides) == len(d["slides"]) and prs.slides[1].notes_slide.notes_text_frame.text
        elif f.suffix == ".pdf":
            good = good and f.read_bytes()[:5] == b"%PDF-"
        elif f.suffix == ".txt":
            lines = f.read_text(encoding="utf-8").splitlines()
            good = good and lines[0] == "#separator:tab" and len(lines) == 5 + len(d["cards"])
        elif f.suffix == ".csv":
            good = good and f.read_bytes()[:3] == b"\xef\xbb\xbf"
        check(good, f"{kind} → {fmt} ({f.name}, {f.stat().st_size // 1024} KB{', ' + str(len(files)) + ' files' if len(files) > 1 else ''})")

print("\n7. Pictures: 10 styles, 16:9 and 9:16, Gurmukhi actually drawn")
from PySide6.QtGui import QImage  # noqa: E402
deck = nb2.last_output("slide_deck")
for stname in ne.STYLES:
    img = ne.slide_image(deck, 1, stname)
    bg = img.pixelColor(img.width() // 2, img.height() - 3)
    ink = sum(1 for x in range(120, 1200, 6) for y in range(140, 260, 6) if img.pixelColor(x, y) != img.pixelColor(119, 139))
    check(img.width() == 1920 and img.height() == 1080 and ink > 40, f"style {stname}: 1920×1080, title drawn ({ink} ink samples)")
v = ne.slide_image(deck, 1, "retro", (1080, 1920))
check(v.width() == 1080 and v.height() == 1920, "vertical Shorts slide 1080×1920")
png = ne.save_infographic(nb2.last_output("infographic"), out / "ig.png", "kawaii")
check(QImage(str(png)).size().height() == 1920, "infographic 1080×1920")
svg = ne.save_mind_map(nb2.last_output("mind_map"), out / "mm.svg")
check("<svg" in svg.read_text(encoding="utf-8")[:400], "mind map as SVG")

print("\n8. Audio overview: no AI, languages, length (fake voices)")
import virasat_audio_overview as ao   # noqa: E402
import virasat_video_overview as vo   # noqa: E402


ao.Narrator = FakeNarrator
vo.Narrator = FakeNarrator
s = ao.produce(nb2, brain="offline", autoplay=False)
check(s["brain"] == "no AI" and s["turns"][0]["host"] == "B" and s["turns"][1]["text"] in [f["fact"] for f in s["facts"]],
      f"no AI: hosts read the sources' key sentences ({len(s['turns'])} turns)")
check(Path(s["mp3"]).exists() and s["seconds"] > 3, f"no-AI conversation mp3: {s['seconds']} s")
check("NO AI" in (nb2.dir / "outputs" / "audio_overview_deep_dive.md").read_text(encoding="utf-8"), "its script says NO AI")
FB.prompts.clear()
s = ao.produce(nb3, fmt="brief", length="long", lang="en", audience="school students", autoplay=False)
p = FB.prompts[-1]
check("11 ਵਾਰੀਆਂ" in p and "spoken English" in p and "school students" in p, "long · English · audience reach the prompt")
check(s["turns"][0]["speaker"] in ("Simran", "Harpreet") and Path(s["mp3"]).name == "audio_overview_brief_long_en.mp3",
      f"English script kept (Latin text), own file name ({Path(s['mp3']).name})")
s2 = ao.produce(nb3, fmt="brief", length="long", lang="en", audience="school students", autoplay=False)
work = Path(s2["mp3"]).parent / "_audio_overview_brief_long_en_turns"
check(len(list(work.glob("t*.wav"))) == len(s2["turns"]), "same script again → turn audio reused (no duplicates)")
FB.mode = "none"
s = ao.produce(nb3, autoplay=False)
check(s["brain"] == "no AI", "model down → honest no-AI conversation, no crash")
FB.mode = "ok"

print("\n9. Video overview: Shorts 9:16, outline review, styles")
d = vo.outline(nb2, fmt="short", brain="offline")
check(d["status"] == "outline" and len(d["slides"]) <= 4 and d["brain"] == "no AI", f"no-AI Shorts outline: {len(d['slides'])} slides")
d["slides"][1]["title"] = "ਮੇਰਾ ਬਦਲਿਆ ਸਿਰਲੇਖ"
d["slides"][1]["narration"] = "ਮੈਂ ਇਹ ਬੋਲ ਆਪ ਬਦਲੇ ਹਨ।"
r = vo.produce_from_deck(nb2, d, style="heritage", autoplay=False)
probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,codec_type", "-of", "json",
                                   r["mp4"]], capture_output=True, text=True).stdout)
vs = [x for x in probe["streams"] if x["codec_type"] == "video"][0]
check((vs["width"], vs["height"]) == (1080, 1920) and r["seconds"] > 2, f"Shorts video 1080×1920, {r['seconds']} s")
saved = json.loads((nb2.dir / "outputs" / "video_overview_short.json").read_text(encoding="utf-8"))
check(saved["slides"][1]["title"] == "ਮੇਰਾ ਬਦਲਿਆ ਸਿਰਲੇਖ" and saved["status"] == "done", "your edits are what gets rendered and saved")
r = vo.produce(nb3, fmt="explainer", style="chalkboard", autoplay=False)
check(Path(r["mp4"]).exists() and Path(r["slides_pdf"]).exists() and len(r["slide_pngs"]) == 6 and r["brain"] == "fake",
      "explainer with a model: mp4 + slides PDF (chalkboard)")
check(len(vo.all_styles()) == 10, "10 video styles")

print("\n10. agentic_os compatibility")
import inspect   # noqa: E402
sig = inspect.signature(vn.Notebook.ask)
check(list(sig.parameters)[:4] == ["self", "question", "k", "brain"] and
      list(inspect.signature(vn.Notebook.studio).parameters)[:4] == ["self", "kind", "brain", "focus"],
      "Notebook.ask / studio keep their old arguments (ui_server calls them)")
py39 = shutil.which("python3.9") or next((str(p) for p in Path.home().glob(".local/share/uv/python/cpython-3.9*/bin/python3.9")), None)
if py39:
    code = ("import sys,importlib.abc\n"
            "class B(importlib.abc.MetaPathFinder):\n"
            "  def find_spec(s,n,p,t=None):\n"
            "    if n.split('.')[0] in ('PySide6','numpy','PyQt5'): raise ImportError('blocked '+n)\n"
            "sys.meta_path.insert(0,B()); sys.path.insert(0,sys.argv[1]); import amrit_paths\n"
            "import virasat_notebook as v, pathlib, tempfile; v.NOTEBOOKS=pathlib.Path(tempfile.mkdtemp())\n"
            "nb=v.Notebook('x',create=True); nb.add_source(sys.argv[2])\n"
            "r=nb.studio('quiz',brain='offline'); a=nb.ask('ਗ੍ਰਾਮੋਫ਼ੋਨ',brain='offline'); print('OK',r['mode'],a['mode'])")
    pr = subprocess.run([py39, "-c", code, str(_R), str(TMP / "sample.txt")], capture_output=True, text=True, timeout=120)
    check(pr.stdout.strip().startswith("OK offline extractive"),
          "Python 3.9 without Qt or numpy (agentic_os's system Python): notebook, no-AI quiz, answers" +
          ("" if pr.returncode == 0 else f" — {pr.stderr[-300:]}"))
else:
    print("  ⚠️ no Python 3.9 here — skipped the system-Python check")

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if BAD else 0)
