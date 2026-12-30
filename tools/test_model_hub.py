# -*- coding: utf-8 -*-
"""
Test: model_hub + virasat_brain — routing, privacy, memory protection, every API shape, keys,
images/video, command-line tools, plug-ins, and agentic_os compatibility.
No real model or key is needed: small fake servers answer like Ollama, an OpenAI-compatible
server, the Gemini Interactions API and the Claude API.

    .venv/bin/python tools/test_model_hub.py
"""
import ast
import base64
import json
import os
import stat
import sys
import tempfile
import time
from pathlib import Path

_R = Path(__file__).resolve().parent
while not (_R / "amrit_paths.py").exists() and _R != _R.parent:
    _R = _R.parent
sys.path.insert(0, str(_R))
import amrit_paths  # noqa: E402

amrit_paths.setup()
sys.path.insert(0, str(Path(__file__).resolve().parent))
TMP = Path(tempfile.mkdtemp(prefix="hubtest_"))
os.environ["AMRIT_VIRASAT_HOME"] = str(TMP / "cfg")
for v in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY",
          "AMRIT_LOCAL_ONLY"):
    os.environ.pop(v, None)

import model_hub as hub  # noqa: E402

hub.OUT_DIR = TMP / "out"
hub._keyring = lambda: None          # test the 600-permission keys file, never the real Keychain

RESULTS = []


def check(cond, msg):
    RESULTS.append(bool(cond))
    print(("  ✅ " if cond else "  ❌ ") + msg)


from fake_model_servers import MP4, PNG, ClaudeFake, GeminiFake, OllamaFake, OpenAIFake  # noqa: E402


def set_conns(conns, **cfg):
    d = {"version": 1, "never_cloud": False, "protect_memory": True, "connections": conns}
    d.update(cfg)
    hub.save(d)


def C(tid, **kw):
    c = hub.template(tid)
    opts = kw.pop("options", None)
    c.update(kw)
    if opts:
        c["options"].update(opts)
    return c


t0 = time.time()
A, B = OpenAIFake("A"), OpenAIFake("B")
CLOUD = OpenAIFake("CLOUD")
OL, GM, CL = OllamaFake("ollama"), GeminiFake("gemini"), ClaudeFake("claude")

print("\n1. Defaults")
real_home = hub.HOME
hub.HOME = TMP / "plainhome"
(hub.HOME).mkdir()
d = hub.default_config()
check([c["id"] for c in d["connections"]] == ["ollama", "lmstudio", "llamacpp"] and
      all(c["local"] for c in d["connections"]), "a new computer: only local servers (Ollama → LM Studio → llama.cpp/MLX), no cloud")
(hub.HOME / "agentic_os").mkdir()
d = hub.default_config()
ids = [c["id"] for c in d["connections"]]
names = [c["backend_name"] for c in d["connections"]]
check(ids == ["agy", "main_brain"] and names == ["agy", "qwythos"],
      "a Mac with agentic_os: the same order and names as before (agy → main brain :8092 → Ollama)")
mb = d["connections"][1]
check(mb["base_url"] == "http://127.0.0.1:8092/v1" and mb["model"] == hub.QWYTHOS_MODEL and
      mb["options"]["loop_guard"] == [1.15, 1.35] and not d["connections"][0]["local"],
      "main brain keeps its model path and loop guard; agy counts as cloud (never used for private material)")
hub.HOME = real_home
check(not hub.CONFIG_FILE.exists(), "nothing is written until settings are saved")

print("\n2. Order, fallback, privacy, memory protection")
set_conns([C("custom", id="cloud", name="Cloud", base_url="http://10.255.255.1:9/v1", local=False,
             options={"timeout": 2}),
           C("custom", id="a", name="Local A", base_url=A.url("/v1"), model="auto"),
           C("custom", id="b", name="Local B", base_url=B.url("/v1"), model="big-model")])
out = hub.ask("ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ", verbose=False)
check(out and out.startswith("A says") and hub.LAST["name"] == "a", f"cloud unreachable → first local answers ({out!r})")
check("<think>" not in out, "<think> blocks are removed")
check(A.posts("/chat")[-1]["model"] == "small-model", "model 'auto' → first model the server lists")
set_conns([C("custom", id="cloud", name="Cloud", base_url=CLOUD.url("/v1"), local=False),
           C("custom", id="a", name="Local A", base_url=A.url("/v1"))])
n0 = len(CLOUD.posts())
hub.ask("private family story", local_only=True, verbose=False)
check(len(CLOUD.posts()) == n0 and hub.LAST["name"] == "a", "local_only=True: the cloud server received nothing")
cfg = hub.load()
cfg["never_cloud"] = True
hub.save(cfg)
hub.ask("hello", verbose=False)
check(len(CLOUD.posts()) == n0 and hub.LAST["name"] == "a", "'Never use the cloud' switch: cloud skipped for every request")
cfg["never_cloud"] = False
hub.save(cfg)
hub.ask("hello", verbose=False)
check(len(CLOUD.posts()) == n0 + 1 and hub.LAST["name"] == "cloud", "switch off: the first connection in the list is used")

A.mode = "fail"
set_conns([C("custom", id="a", name="Local A", base_url=A.url("/v1")),
           C("custom", id="b", name="Local B", base_url=B.url("/v1")),
           C("custom", id="cloud", name="Cloud", base_url=CLOUD.url("/v1"), local=False)])
nb = len(B.posts())
out = hub.ask("hi", verbose=False)
check(len(B.posts()) == nb and hub.LAST["name"] == "cloud",
      "local A is up but failing → local B NOT loaded beside it (memory) → cloud answers")
hub.ask("hi", local_only=True, verbose=False)
check(len(B.posts()) == nb and hub.LAST["name"] is None and "Local A" in (hub.LAST["error"] or ""),
      "private + local A busy → no answer (None) rather than a second local model")
A.mode = "down"
out = hub.ask("hi", local_only=True, verbose=False)
check(out and out.startswith("B says"), "local A not running at all → local B is used")
cfg = hub.load()
cfg["protect_memory"] = False
A.mode = "fail"
hub.save(cfg)
out = hub.ask("hi", local_only=True, verbose=False)
check(out and out.startswith("B says"), "memory protection off → falls through to local B")
A.mode = "ok"

print("\n3. Loop guard, Ollama, JSON")
A.mode = "loop"
set_conns([C("custom", id="mb", base_url=A.url("/v1"), model="m", backend_name="qwythos",
             options={"loop_guard": [1.15, 1.35], "min_tokens": 900, "extra_body": {"repetition_context_size": 64}})])
out = hub.ask("ਗੀਤ", max_tokens=100, verbose=False)
p = A.posts("/chat")[-2:]
check(out and "ਸੰਗੀਤ ਸੰਗੀਤ" not in out and [x["repetition_penalty"] for x in p] == [1.15, 1.35],
      "a looping reply is retried with a stronger repetition penalty")
check(p[0]["max_tokens"] == 900 and p[0]["repetition_context_size"] == 64 and p[1]["temperature"] > p[0]["temperature"],
      "min_tokens, extra body fields and the hotter retry are sent")
A.mode = "ok"
set_conns([C("ollama", base_url=OL.url(), options={"prefer": ["qwythos:latest", "qwen3.5:9b"]})])
out = hub.ask("hi", verbose=False)
check(out == "ollama[qwen3.5:9b] ok" and OL.posts("/api/chat")[-1]["think"] is False,
      "Ollama: preferred model picked from what is installed, thinking off")
set_conns([C("custom", id="a", base_url=A.url("/v1"))])
check(hub.ask_json("raag?") == {"raag": "Bhairavi", "ok": True}, "ask_json pulls the JSON out of a chatty reply")

print("\n4. Gemini, Claude, OpenAI-style images")
hub.set_key("gemini", "G-KEY")
hub.set_key("anthropic", "A-KEY")
mode = stat.S_IMODE(os.stat(hub.KEYS_FILE).st_mode)
check(mode == 0o600 and hub.key_where("gemini") == "keys file", f"keys file is private (permission {oct(mode)})")
check(str(_R) not in str(hub.KEYS_FILE), "keys are stored outside the project folder (never in git)")
os.environ["GEMINI_API_KEY"] = "ENV-KEY"
check(hub.get_key("gemini") == "ENV-KEY" and hub.key_where("gemini") == "environment", "an environment variable wins")
del os.environ["GEMINI_API_KEY"]
gem = GM.url("/v1beta")
set_conns([C("gemini_text", base_url=gem), C("claude", base_url=CL.url("/v1")),
           C("nano_banana", base_url=gem), C("gemini_video", base_url=gem),
           C("openai_images", base_url=A.url("/v1"), key="", model="img-1", local=True)])
out = hub.ask("ਤਬਲਾ?", system="Be brief", verbose=False)
body = GM.posts("/interactions")[-1]
check(out == "Gemini: ਤਬਲਾ?" and body["system_instruction"] == "Be brief" and body["model"] == "gemini-3.8-flash",
      "Gemini Interactions: system instruction, model, text reply (thoughts skipped)")
check(hub.LAST["name"] == "gemini_text" and not hub.connection("gemini_text")["local"], "Gemini is marked cloud")
out = hub.ask("hi", only="claude", verbose=False)
check(out == "Claude: hi", "Claude Messages API with key + version headers")
ok, msg = hub.test(hub.connection("nano_banana"))
check(ok and "3 models" in msg, f"Test (image connection): key and model checked without making an image — {msg}")
r = hub.make_image("ਤਬਲਾ ਗਲੀਚੇ ਉੱਤੇ", aspect="16:9", size="2k")
fmt = GM.posts("/interactions")[-1]["response_format"]
check(Path(r["path"]).read_bytes() == PNG and fmt == {"type": "image", "aspect_ratio": "16:9", "image_size": "2K"},
      "Nano Banana: picture saved, aspect ratio and size (uppercase K) sent")
side = json.loads(Path(r["path"] + ".json").read_text())
check(side["ai_generated"] and side["prompt"] == "ਤਬਲਾ ਗਲੀਚੇ ਉੱਤੇ" and side["connection"] == "Nano Banana (images)",
      "every AI file gets a record: prompt, model, 'AI generated'")
src = TMP / "in.png"
src.write_bytes(PNG)
hub.make_image("make it old-photo style", images=[str(src)])
parts = GM.posts("/interactions")[-1]["input"]
check(parts[1]["type"] == "image" and base64.b64decode(parts[1]["data"]) == PNG, "editing: the input picture is sent")
r = hub.make_image("logo", only="openai_images")
check(Path(r["path"]).read_bytes() == PNG and A.posts("/images/generations")[-1]["size"] == "1024x1024",
      "OpenAI-style /images/generations")
r = hub.make_video("ਖੇਤਾਂ ਵਿੱਚ ਸਵੇਰ", aspect="9:16")
check(Path(r["path"]).read_bytes() == MP4 and GM.posts("/interactions")[-1]["response_format"]["aspect_ratio"] == "9:16",
      "video (Gemini Omni, inline reply)")
GM.mode = "uri"
r = hub.make_video("same, as a link")
check(Path(r["path"]).read_bytes() == MP4 and GM.polls >= 2, "video delivered as a link: waits until ready, then downloads")
GM.mode = "ok"
hub.set_key("gemini", "WRONG")
ok, msg = hub.test(hub.connection("gemini_text"))
check(not ok and "API key not valid" in msg, f"a wrong key shows the provider's message — {msg}")
hub.set_key("gemini", "")
check(not hub.has("video") and hub.key_where("gemini") is None, "key removed → video counts as not set up")
try:
    hub.make_video("x")
    check(False, "no video model → clear message")
except hub.NoModel:
    check(False, "should have tried and failed, not NoModel")
except RuntimeError as e:
    check("Gemini Omni" in str(e), f"key missing → the error names the connection ({str(e)[:70]}…)")

print("\n5. Programs on this computer and plug-ins")
tool = TMP / "fake_tool.py"
tool.write_text("import sys\nfrom PIL import Image\nImage.new('RGB',(int(sys.argv[3]),int(sys.argv[4])),'red').save(sys.argv[2])\n")
echo = TMP / "fake_llm.py"
echo.write_text("import sys\nprint('local-cli: ' + sys.stdin.read()[:20])\n")
py = sys.executable
set_conns([C("local_image_cmd", options={"command": f"{py} {tool} {{prompt}} {{out}} {{width}} {{height}}"}),
           C("custom", id="cli", name="CLI model", kind="command", tasks=["text"], options={"command": f"{py} {echo}"})])
r = hub.make_image("a sitar", aspect="16:9")
from PIL import Image  # noqa: E402
check(Image.open(r["path"]).size == hub.ASPECTS["16:9"] and r["local"], "image from a program (placeholders filled, local)")
check(hub.ask("ਸਾਰੰਗੀ", verbose=False) == "local-cli: ਸਾਰੰਗੀ", "text from a program (prompt on stdin)")
pf = hub.new_plugin_file("my plug")
ok = "def video(" in pf.read_text() and pf.parent == hub.PLUGIN_DIR
pf.write_text("def text(prompt, **kw):\n    return 'plugin: ' + prompt\n"
              "def image(prompt, out, **kw):\n    open(out, 'wb').write(%r)\n    return out\n" % PNG)
set_conns([C("my_plugin", options={"path": str(pf)})])
check(ok and hub.ask("x", verbose=False) == "plugin: x", "plug-in file: template created, text() used")
check(Path(hub.make_image("y")["path"]).read_bytes() == PNG, "plug-in image()")
try:
    hub.make_video("z")
    check(False, "plug-in without video()")
except RuntimeError as e:
    check("no video() function" in str(e), "plug-in without video() → clear message, nothing crashes")
set_conns([])
try:
    hub.make_image("nothing")
    check(False, "NoModel")
except hub.NoModel as e:
    check("Brains & Models" in str(e) and "ਦਿਮਾਗ਼" in str(e), "nothing set up → bilingual 'add one in ⚙️ Brains & Models'")
check(hub.ask("anyone?", verbose=False) is None and hub.LAST["error"], "no text model → None (callers keep their own fallback)")

print("\n6. Settings file and agentic_os compatibility")
set_conns([C("custom", id="a", base_url=A.url("/v1"))])
raw = json.loads(hub.CONFIG_FILE.read_text())
raw["connections"][0]["id"] = "renamed"
time.sleep(0.01)
hub.CONFIG_FILE.write_text(json.dumps(raw))
os.utime(hub.CONFIG_FILE, (time.time() + 2, time.time() + 2))
hub.ask("hi", verbose=False)
check(hub.LAST["id"] == "renamed", "a running program sees saved changes at once (agentic_os needs no restart)")
hub.CONFIG_FILE.write_text("{broken json")
os.utime(hub.CONFIG_FILE, (time.time() + 4, time.time() + 4))
check(hub.load()["connections"], "a broken settings file → defaults, no crash")
set_conns([C("custom", id="mb", base_url=A.url("/v1"), backend_name="qwythos")])
sys.path.insert(0, str(_R))
# the root bridge file, imported exactly as agentic_os's gurmukh_brain does
from virasat_brain import ask, ask_json, available, LAST_BACKEND, AGY_MODEL, QWYTHOS_MODEL  # noqa: E402,F401
check(LAST_BACKEND is hub.LAST and AGY_MODEL == "gemini-3.6-flash-high" and QWYTHOS_MODEL.endswith("Qwythos-9B-MLX-4bit"),
      "gurmukh_brain's import line works; LAST_BACKEND is the live dict")
out = ask("ਗੁਰਮੁਖ, ਤੂੰ ਕੌਣ ਹੈਂ?", system="sys", max_tokens=700, temperature=0.5, timeout=150, history=[], local_only=False)
check(out and LAST_BACKEND.get("name") == "qwythos" and available() == "qwythos",
      "virasat_brain.ask/available go through the hub; name 'qwythos' kept for the main brain")
srcs = {p: Path(amrit_paths.ROOT, p).read_text(encoding="utf-8") for p in
        ("engines/brain/model_hub.py", "engines/brain/virasat_brain.py")}
bad = []
for p, s in srcs.items():
    try:
        ast.parse(s, feature_version=(3, 9))
    except SyntaxError as e:
        bad.append(f"{p}: {e}")
check(not bad, "Python 3.9 syntax (agentic_os runs the system Python 3.9)" + (f" — {bad}" if bad else ""))
imports = [ln for s in srcs.values() for ln in s.splitlines() if ln.startswith(("import ", "from "))]
allowed = ("__future__", "base64", "copy", "importlib", "json", "os", "re", "shlex", "shutil", "subprocess",
           "threading", "time", "urllib", "pathlib", "model_hub")
check(all(ln.split()[1].split(".")[0] in allowed for ln in imports), "standard library only (no extra packages for agentic_os)")

n = len(RESULTS)
print(f"\n{sum(RESULTS)}/{n} ਠੀਕ · {time.time() - t0:.0f}s")
sys.exit(0 if all(RESULTS) else 1)
