# -*- coding: utf-8 -*-
"""
test_voice_studio.py — 📖 Voice Studio (paragraph-level narration editor), measured (2026-11-22)

A stand-in voice (a tone whose length follows the text) replaces the real narrators, so the editor's own work is
measured: chapters and paragraphs from text, speakers, pauses, your pronunciation rules (top to bottom, first
match), takes kept and restored, status after an edit, locked paragraphs, automatic re-takes when the quality
check fails, export (chapter MP3s, book MP3, M4B with chapter marks, loudness), save/load, and the screen.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve()
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402,F401
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = Path(tempfile.mkdtemp(prefix="vstudio_"))
os.environ["AMRIT_VOICE_STUDIO_HOME"] = str(TMP / "home")
os.environ.setdefault("AMRIT_STATE", str(TMP / "state"))
import voice_studio as vs   # noqa: E402

OK, BAD = [], []
FF = vs.FFMPEG


def check(cond, msg):
    (OK if cond else BAD).append(msg)
    print(("  ✅ " if cond else "  ❌ ") + msg, flush=True)


CALLS = []


def fake_synth(text, engine, voice, out_path, progress=None):
    """A stand-in narrator: a tone, 0.3 s + 0.05 s per letter; its pitch tells which voice spoke."""
    CALLS.append((text, engine, voice))
    f = {"gtts": 300, "mms_local": 200, "gemini": 500}.get(engine, 400)
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency={f}:duration={0.3 + 0.05 * len(text):.2f}",
                    "-ar", "24000", "-ac", "1", out_path], check=True)
    return {"path": out_path, "engine": engine}


BOOK = """# ਅਧਿਆਇ 1: ਗੁਰੂ ਕਾ ਬਾਗ਼

ਮੋਰਚਾ 1922 ਵਿੱਚ ਸ਼ੁਰੂ ਹੋਇਆ। ਸੰਗਤ ਸ਼ਾਂਤ ਰਹੀ।

[ਜਥੇਦਾਰ] ਅਸੀਂ ਸ਼ਾਂਤ ਰਹਾਂਗੇ। [ਰੁਕੋ 1.5] ਵਾਹਿਗੁਰੂ।

# ਅਧਿਆਇ 2: ਜੈਤੋ

ਜੈਤੋ ਦਾ ਮੋਰਚਾ ਲੰਬਾ ਚੱਲਿਆ।
ਇਹ ਉਸੇ ਪੈਰੇ ਦੀ ਦੂਜੀ ਸਤਰ ਹੈ।
"""
t0 = time.time()
print("\n1. Text → chapters, paragraphs, speakers, pauses")
P = vs.from_text(BOOK, "ਮੋਰਚੇ", "ਲੇਖਕ", engine="gtts")
ch = P["chapters"]
check(len(ch) == 2 and ch[0]["title"].startswith("ਅਧਿਆਇ 1") and [len(c["blocks"]) for c in ch] == [2, 1],
      f"2 chapters from the headings; paragraphs split at blank lines: {[len(c['blocks']) for c in ch]}")
b2 = ch[0]["blocks"][1]
check(b2["speaker"] == "ਜਥੇਦਾਰ" and "ਜਥੇਦਾਰ" in P["cast"] and not b2["text"].startswith("["),
      "a paragraph starting with [ਜਥੇਦਾਰ] is that cast member's (added to the cast)")
check("ਇਹ ਉਸੇ ਪੈਰੇ" in ch[1]["blocks"][0]["text"], "lines without a blank line between them stay one paragraph")
check(vs.pieces("ਇੱਕ। [ਰੁਕੋ 1.5] ਦੋ। [pause] ਤਿੰਨ [ਰੁਕੋ 9]") == [("say", "ਇੱਕ।"), ("pause", 1.5), ("say", "ਦੋ।"), ("pause", 1.0),
                                                                ("say", "ਤਿੰਨ"), ("pause", 5.0)],
      "pauses: [ਰੁਕੋ 1.5], [pause] = 1 s, longer than 5 s is held to 5 s")

print("\n2. Your pronunciation rules")
rules = [{"word": "1922", "say": "ਉੱਨੀ ਸੌ ਬਾਈ"}, {"word": "ਬਾਗ਼", "say": "ਬਾਗ"}, {"word": "ਬਾਗ਼", "say": "XXX"},
         {"word": "SGPC", "say": "ਐੱਸ ਜੀ ਪੀ ਸੀ"}]
out, used = vs.apply_lexicon("ਸੰਨ 1922 ਵਿੱਚ ਗੁਰੂ ਕਾ ਬਾਗ਼, ਬਾਗ਼ਾਂ ਨਹੀਂ। sgpc ਨੇ ਕਿਹਾ।", rules, builtin=False)
check(out == "ਸੰਨ ਉੱਨੀ ਸੌ ਬਾਈ ਵਿੱਚ ਗੁਰੂ ਕਾ ਬਾਗ, ਬਾਗ਼ਾਂ ਨਹੀਂ। ਐੱਸ ਜੀ ਪੀ ਸੀ ਨੇ ਕਿਹਾ।",
      f"whole words only ('ਬਾਗ਼ਾਂ' untouched), top to bottom and the first rule wins, not case-sensitive: {out}")
check([u[0] for u in used] == ["1922", "ਬਾਗ਼", "SGPC"], "the report says which rules were used")

print("\n3. Making paragraphs, takes, status")
P["lexicon"] = rules
P["builtin_lexicon"] = False
P["cast"]["ਜਥੇਦਾਰ"] = {"engine": "mms_local", "voice": None}
folder = TMP / "takes"
r = vs.make_block(P, ch[0]["blocks"][0]["id"], folder, synth=fake_synth, check=lambda p, n: {"ok": True, "grade": "A"})
b1 = ch[0]["blocks"][0]
check(r["ok"] and len(b1["takes"]) == 1 and vs.status(P, b1) == "made" and Path(b1["takes"][0]["file"]).exists(),
      "a paragraph made: one take, status ✅")
check(CALLS[-1][0].startswith("ਮੋਰਚਾ ਉੱਨੀ ਸੌ ਬਾਈ") and b1["takes"][0]["said"], "the voice was given the text after your rules")
CALLS.clear()
vs.make_block(P, b2["id"], folder, synth=fake_synth, check=lambda p, n: {"ok": True, "grade": "A"})
d2 = b2["takes"][0]["seconds"]
expect = (0.3 + 0.05 * len("ਅਸੀਂ ਸ਼ਾਂਤ ਰਹਾਂਗੇ।")) + 1.5 + (0.3 + 0.05 * len("ਵਾਹਿਗੁਰੂ।"))
check(len(CALLS) == 2 and all(c[1] == "mms_local" for c in CALLS) and abs(d2 - expect) < 0.08,
      f"the speaker's own voice, two pieces around the 1.5 s pause: {d2:.2f} s (expected {expect:.2f})")
b1["text"] += " ਨਵਾਂ ਵਾਕ।"
check(vs.status(P, b1) == "changed", "editing the text marks the paragraph ✏️ changed")
vs.make_block(P, b1["id"], folder, synth=fake_synth, check=lambda p, n: {"ok": True, "grade": "A"})
check(len(b1["takes"]) == 2 and b1["current"] == 1 and vs.status(P, b1) == "made", "remake: the new take is current, the old one kept")
vs.restore_take(P, b1["id"], 0)
check(b1["current"] == 0 and vs.status(P, b1) == "changed", "restoring the old take works (and shows it no longer matches the text)")
vs.restore_take(P, b1["id"], 1)
b1["locked"] = True
try:
    vs.make_block(P, b1["id"], folder, synth=fake_synth)
    check(False, "a locked paragraph cannot be remade")
except ValueError:
    check(True, "🔒 a locked paragraph cannot be remade")
b1["locked"] = False

print("\n4. Automatic re-take when the quality check fails")
grades = iter([{"ok": False, "grade": "F", "problems": ["empty"]}, {"ok": False, "grade": "C", "problems": ["fade:9dB"]},
               {"ok": True, "grade": "A", "problems": []}])
b3 = ch[1]["blocks"][0]
r = vs.make_block(P, b3["id"], folder, synth=fake_synth, check=lambda p, n: next(grades))
check(r["tries"] == 3 and r["ok"] and len(b3["takes"]) == 3 and b3["takes"][b3["current"]]["qc"]["grade"] == "A",
      "two broken takes → made again automatically, the good third take is current (all three kept)")
always_bad = lambda p, n: {"ok": False, "grade": "F", "problems": ["empty"]}
r = vs.make_block(P, b3["id"], folder, synth=fake_synth, check=always_bad)
check(r["tries"] == 3 and not r["ok"], "at most 2 re-takes; a paragraph that stays broken is reported, not hidden")
vs.restore_take(P, b3["id"], 2)
real = vs.check_take(b1["takes"][1]["file"], 20)
check("grade" in real, f"the real quality judge runs on a take (grade {real.get('grade')})")

print("\n5. Make all, export")
vs.make_all(P, folder, synth=fake_synth)
check(all(vs.status(P, b) == "made" for c in P["chapters"] for b in c["blocks"]), "make all: only new / changed paragraphs; now all ✅")
n_calls = len(CALLS)
res = vs.make_all(P, folder, synth=fake_synth)
check(res["todo"] == 0 and len(CALLS) == n_calls, "a second 'make all' makes nothing (nothing changed)")
ex = vs.export(P, TMP / "out")
check(len(ex["chapters"]) == 2 and all(Path(f).exists() for f in ex["chapters"]) and Path(ex["mp3"]).exists() and Path(ex["m4b"]).exists(),
      f"export: {len(ex['chapters'])} chapter MP3s, the book MP3 and M4B ({ex['seconds']} s)")
pr = subprocess.run(["ffprobe", "-v", "error", "-show_chapters", "-of", "json", ex["m4b"]], capture_output=True, text=True)
chs = json.loads(pr.stdout or "{}").get("chapters", [])
check(len(chs) == 2 and chs[0]["tags"]["title"].startswith("ਅਧਿਆਇ 1") and abs(float(chs[1]["start_time"]) - ex["marks"][1][0]) < 0.1,
      "the M4B has 2 chapter marks with their titles, at the right times")
lr = subprocess.run([FF, "-v", "info", "-nostats", "-i", ex["mp3"], "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                    capture_output=True, text=True).stderr
js = json.loads(lr[lr.rfind("{"):lr.rfind("}") + 1])
check(abs(float(js["input_i"]) - vs.TARGET_LUFS) < 1.5 and float(js["input_tp"]) <= vs.PEAK_DBTP + 0.6,
      f"loudness {float(js['input_i']):.1f} LUFS (target {vs.TARGET_LUFS}), peak {float(js['input_tp']):.1f} dBTP")
P2 = vs.from_text("ਇੱਕ ਪੈਰਾ।\n\nਦੂਜਾ ਪੈਰਾ।")
try:
    vs.export(P2, TMP / "out2")
    check(False, "export refuses when paragraphs are not made")
except ValueError as e:
    check("2" in str(e), f"export refuses and says how many paragraphs are not made ({e})")

print("\n6. Save, open, lexicon file")
pth = vs.save(P, TMP / "home" / "ਮੋਰਚੇ")
P3 = vs.load(pth)
check(pth.endswith(vs.EXT) and P3["chapters"][0]["blocks"][0]["takes"][1]["file"] == b1["takes"][1]["file"]
      and vs.status(P3, P3["chapters"][0]["blocks"][0]) == "made", "saved and opened: takes and status kept")
lx = vs.lexicon_export(P, str(TMP / "lex.json"))
P4 = vs.new_project()
P4["lexicon"] = [{"word": "SGPC", "say": "old"}]
n = vs.lexicon_import(P4, lx)
check(n == 4 and len(P4["lexicon"]) == 4 and P4["lexicon"][0]["say"] == "old", "lexicon file: import adds new words, keeps yours")

print("\n6b. A new rule marks only the paragraphs it changes (as ElevenLabs Studio's \"clear affected audio\")")
P5 = vs.load(pth)
allb = [b for c in P5["chapters"] for b in c["blocks"]]
before = [vs.status(P5, b) for b in allb]
word = "ਮੋਰਚਾ"
hit = vs.rule_hits(P5, word)
P5["lexicon"] = (P5.get("lexicon") or []) + [{"word": word, "say": "ਮੋਰਚਾ ਜੀ"}]
after = {b["id"]: vs.status(P5, b) for b in allb}
check(hit and all(after[i] == "changed" for i in hit if before[[b["id"] for b in allb].index(i)] == "made")
      and all(after[b["id"]] == before[k] for k, b in enumerate(allb) if b["id"] not in hit),
      f"rule “{word}” → only its {len(hit)} paragraph(s) ✏️, the other {len(allb) - len(hit)} keep their mark")
old_take = dict(allb[-1]["takes"][allb[-1]["current"]]) if allb[-1].get("takes") else None
if old_take:
    allb[-1]["takes"][allb[-1]["current"]]["key"] = vs._legacy_key(P5, allb[-1])
    check(vs.status(P5, allb[-1]) == "made", "a take saved before this change keeps its ✅")
pv = vs.preview_rule(P5, {"word": word, "say": "ਬਾਗ"}, str(TMP / "pv"), fake_synth)
check(Path(pv).exists() and Path(pv).stat().st_size > 1000, "▶ a rule can be heard on its own before making the book")

print("\n7. The screen")
from PySide6.QtWidgets import QApplication, QMessageBox   # noqa: E402
app = QApplication.instance() or QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Discard)
import voice_studio_panel as vp   # noqa: E402
p = vp.VoiceStudioPanel(synth=fake_synth, check=lambda pth, n: {"ok": True, "grade": "A", "problems": []})
p.resize(1200, 700)
p.show()
p.load_text(BOOK, "ਮੋਰਚੇ")
app.processEvents()
check(p.chapters.count() == 2 and p.blocks.count() == 2 and "⬜" in p.blocks.item(0).text(), "the book appears: 2 chapters, paragraphs marked ⬜")
p.blocks.setCurrentRow(0)
p.make_current()
t = time.time()
while getattr(p, "_jobs", None) and time.time() - t < 30:
    app.processEvents()
    time.sleep(0.02)
app.processEvents()
check("✅" in p.blocks.item(0).text() and p.takes.count() == 1, "↻ make this paragraph → ✅ and its take listed")
p.editor.setPlainText(p.editor.toPlainText() + " ਹੋਰ।")
p._text_changed()
check("✏️" in p.blocks.item(0).text(), "typing in the paragraph marks it ✏️")
p.lex_add("ਬਾਗ਼", "ਬਾਗ")
check(p.project["lexicon"][-1] == {"word": "ਬਾਗ਼", "say": "ਬਾਗ"} and p.lex.rowCount() >= 1, "a pronunciation rule added in the table")
p.lex_add("ਜੈਤੋ", "ਜੈਤੋ")
row = p.lex.rowCount() - 1
check(p.lex.item(row, 2) is not None and int(p.lex.item(row, 2).text()) == len(vs.rule_hits(p.project, "ਜੈਤੋ")) == 1,
      f"the table shows how many paragraphs the rule changes ({p.lex.item(row, 2).text() if p.lex.item(row, 2) else '-'})")
p.lex.setCurrentCell(row, 0)
p.lex_preview()
t = time.time()
while getattr(p, "_jobs", None) and time.time() - t < 30:
    app.processEvents()
    time.sleep(0.02)
check(Path(getattr(p, "last_preview", "")).exists(), "▶ ਸੁਣੋ plays the chosen rule")
p.make_all()
t = time.time()
while getattr(p, "_jobs", None) and time.time() - t < 60:
    app.processEvents()
    time.sleep(0.02)
app.processEvents()
allmade = all(vs.status(p.project, b) == "made" for c in p.project["chapters"] for b in c["blocks"])
check(allmade, "▶▶ make all → every paragraph ✅")
p.export_to(str(TMP / "screen_out"))
t = time.time()
while getattr(p, "_jobs", None) and time.time() - t < 60:
    app.processEvents()
    time.sleep(0.02)
check(any(Path(TMP / "screen_out").glob("*.m4b")) and "✅" in p.status.text(), f"export from the screen ({p.status.text()[:60]})")

print(f"\n{len(OK)}/{len(OK) + len(BAD)} ਠੀਕ · {time.time() - t0:.0f}s")
for b in BAD:
    print("   ❌", b)
shutil.rmtree(TMP, ignore_errors=True)
os._exit(1 if BAD else 0)
