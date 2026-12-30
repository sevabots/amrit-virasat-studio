# -*- coding: utf-8 -*-
"""
model_hub.py — one door to every AI model: local first, cloud optional.
═══════════════════════════════════════════════════════════════════════
Every part of the Studio that needs a model asks here, and so does agentic_os (through
virasat_brain → gurmukh_brain). Which models are used, and in which order, is the user's choice
in ⚙️ Brains & Models — nothing is hard-wired.

    import model_hub as hub
    hub.ask("…", system="…", local_only=False)         → str | None      (text)
    hub.make_image("a tabla on a carpet", aspect="16:9") → {"path", "backend", …}
    hub.make_video("…", aspect="9:16")                  → {"path", "backend", …}
    hub.has("image")                                    → True if any image model is set up

A *connection* is one model door. Kinds:
    openai     any OpenAI-compatible server: Ollama (/v1), LM Studio, llama.cpp, MLX, vLLM, Jan,
               the Amrit main brain, OpenAI, OpenRouter, Groq, …  (text; images via /images/generations)
    ollama     Ollama's own API (text)
    gemini     Google Gemini API, Interactions endpoint (text, Nano Banana images, Omni/Veo-class video)
    anthropic  Anthropic Claude API (text)
    command    any program on this computer, e.g. a local image or video model (text, image, video)
    plugin     your own Python file with text()/image()/video() functions (anything)

Privacy: a connection marked local runs on this computer. local_only=True (private material) and the
"never use the cloud" switch only ever use local connections.
Memory: if a local server is up but busy or failing, the hub does not load a second local model beside
it (a 16 GB Mac runs out of memory); it moves on to the cloud only if that is allowed.

Settings live in ~/.amrit_virasat/models.json (or $AMRIT_VIRASAT_HOME). Until you save settings
nothing is written: a default list is used (on a Mac running agentic_os: the same order as before —
agy → main brain :8092 → Ollama).
API keys: macOS Keychain (via the `keyring` package) → else ~/.amrit_virasat/keys.json (permission 600)
→ or environment variables (GEMINI_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, OPENROUTER_API_KEY).
Keys are never written into the project folder or git.

Standard library only (Python 3.9+): agentic_os imports this with the system Python.
"""
from __future__ import annotations

import base64
import copy
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path.home()
CONFIG_DIR = Path(os.environ.get("AMRIT_VIRASAT_HOME") or (HOME / ".amrit_virasat"))
CONFIG_FILE = CONFIG_DIR / "models.json"
KEYS_FILE = CONFIG_DIR / "keys.json"
PLUGIN_DIR = CONFIG_DIR / "plugins"
KEYRING_SERVICE = "amrit-virasat"
try:
    import amrit_paths as _ap
    ROOT = Path(_ap.ROOT)
except Exception:
    ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "ai_creations"

TASKS = ("text", "image", "video")
TASK_LABEL = {"text": "📝 Text · ਲਿਖਤ", "image": "🖼 Images · ਤਸਵੀਰਾਂ", "video": "🎬 Video · ਵੀਡੀਓ"}
KINDS = {
    "openai": "OpenAI-compatible server (Ollama, LM Studio, llama.cpp, MLX, OpenAI, OpenRouter, …)",
    "ollama": "Ollama (its own API)",
    "gemini": "Google Gemini API",
    "anthropic": "Anthropic Claude API",
    "command": "A program on this computer (command line)",
    "plugin": "Your own Python plug-in file",
}
KIND_TASKS = {"openai": ("text", "image"), "ollama": ("text",), "gemini": ("text", "image", "video"),
              "anthropic": ("text",), "command": TASKS, "plugin": TASKS}
KEY_ENV = {"gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"), "openai": ("OPENAI_API_KEY",),
           "anthropic": ("ANTHROPIC_API_KEY",), "openrouter": ("OPENROUTER_API_KEY",)}

# Kept for virasat_brain / agentic_os (same values as before 2026-10).
AGY_URL = "http://127.0.0.1:8082/v1"
AGY_MODEL = "gemini-3.6-flash-high"
MAIN_BRAIN_URL = "http://127.0.0.1:8092/v1"
QWYTHOS_MODEL = str(Path.home() / "models" / "Qwythos-9B-MLX-4bit")
OLLAMA_PREFER = ["qwythos:latest", "qwen3.5:9b", "gemma3:12b"]

LAST = {"name": None, "id": None, "model": None, "task": None, "error": None}


class NoModel(RuntimeError):
    """No connection is set up (or allowed) for this task."""


# ══ Connections: templates and defaults ══════════════════════════════════════════════════════════
def _conn(id, name, kind, tasks, base_url="", model="", key="", local=True, enabled=True, **options):
    c = {"id": id, "name": name, "kind": kind, "tasks": list(tasks), "base_url": base_url, "model": model,
         "key": key, "local": local, "enabled": enabled}
    if "backend_name" in options:              # only for names agentic_os relies on ("qwythos", …)
        c["backend_name"] = options.pop("backend_name")
    c["options"] = options
    return c


# The "Add" menu. Model ids are only starting points: providers rename models often, so every
# connection has "List models" and "Test" in ⚙️ Brains & Models (checked against the docs 2026-10-27).
TEMPLATES = [
    dict(label="🧠 Amrit main brain (agentic_os, :8092)", help="The brain switched with `brain use …` in agentic_os.",
         conn=_conn("main_brain", "Amrit main brain", "openai", ["text"], MAIN_BRAIN_URL, "auto",
                    backend_name="qwythos")),
    dict(label="🦙 Ollama (local)", help="https://ollama.com — `ollama pull <model>`, then pick it here.",
         conn=_conn("ollama", "Ollama", "ollama", ["text"], "http://127.0.0.1:11434", "auto")),
    dict(label="🖥 LM Studio (local, :1234)", help="Start the server in LM Studio's Developer tab.",
         conn=_conn("lmstudio", "LM Studio", "openai", ["text"], "http://127.0.0.1:1234/v1", "auto")),
    dict(label="⚙️ llama.cpp / MLX server (local, :8080)",
         help="`llama-server -m model.gguf` or `mlx_lm.server --model …` (both OpenAI-compatible).",
         conn=_conn("llamacpp", "llama.cpp / MLX", "openai", ["text"], "http://127.0.0.1:8080/v1", "auto")),
    dict(label="✨ Google Gemini — text", help="Key: https://aistudio.google.com/apikey",
         conn=_conn("gemini_text", "Gemini (text)", "gemini", ["text"],
                    "https://generativelanguage.googleapis.com/v1beta", "gemini-3.8-flash", "gemini", local=False)),
    dict(label="🍌 Google Nano Banana — images", help="Key: https://aistudio.google.com/apikey (images carry a SynthID watermark)",
         conn=_conn("nano_banana", "Nano Banana (images)", "gemini", ["image"],
                    "https://generativelanguage.googleapis.com/v1beta", "gemini-nano-banana-2.1", "gemini", local=False)),
    dict(label="🎬 Google Gemini Omni — video (replaces Veo 3.1 Preview in the Gemini API)",
         help="Key: https://aistudio.google.com/apikey · paid; 16:9 or 9:16; videos carry a SynthID watermark",
         conn=_conn("gemini_video", "Gemini Omni (video)", "gemini", ["video"],
                    "https://generativelanguage.googleapis.com/v1beta", "gemini-omni-1.1-flash", "gemini", local=False)),
    dict(label="🟠 Anthropic Claude — text", help="Key: https://console.anthropic.com",
         conn=_conn("claude", "Claude", "anthropic", ["text"], "https://api.anthropic.com/v1", "claude-sonnet-5-5",
                    "anthropic", local=False)),
    dict(label="⚪ OpenAI — text", help="Key: https://platform.openai.com/api-keys · press 'List models' to choose",
         conn=_conn("openai", "OpenAI", "openai", ["text"], "https://api.openai.com/v1", "", "openai", local=False)),
    dict(label="⚪ OpenAI — images", help="Uses /images/generations · press 'List models' to choose",
         conn=_conn("openai_images", "OpenAI images", "openai", ["image"], "https://api.openai.com/v1", "", "openai",
                    local=False)),
    dict(label="🔀 OpenRouter — many models with one key", help="Key: https://openrouter.ai/keys",
         conn=_conn("openrouter", "OpenRouter", "openai", ["text"], "https://openrouter.ai/api/v1", "", "openrouter",
                    local=False)),
    dict(label="🔌 Any OpenAI-compatible server", help="Base URL usually ends in /v1.",
         conn=_conn("custom", "My server", "openai", ["text"], "http://127.0.0.1:8000/v1", "auto")),
    # ── Any Subscription / CLI Agents (2026-11-26): use existing Claude, ChatGPT/Codex, Gemini, AGY, Hermes or any proxy/CLI ──
    dict(label="🎫 Any Subscription / Agent Proxy (OpenAI URL)",
         help="Connect any subscription bridge (Antigravity/AGY, LiteLLM, Copilot proxy, CLIProxyAPI, Cursor/OpenWebUI). "
              "Leave API key blank if your proxy handles login.",
         conn=_conn("sub_proxy", "Subscription Proxy", "openai", ["text", "image"],
                    "http://127.0.0.1:8082/v1", "auto", local=False, timeout=240)),
    dict(label="🟠 Claude Code (Anthropic subscription CLI)",
         help="Uses your existing `claude` CLI login (Claude Pro/Max). Leave Model blank for default, or type any Claude model.",
         conn=_conn("claude_sub", "Claude Code (Subscription)", "command", ["text"], model="", local=False,
                    command="claude -p", timeout=300)),
    dict(label="⚪ OpenAI Codex CLI (ChatGPT subscription)",
         help="Uses your existing `codex` CLI login (ChatGPT Plus/Pro). Leave Model blank for default, or pick any GPT/o-series model.",
         conn=_conn("codex_sub", "Codex CLI (ChatGPT Sub)", "command", ["text"], model="", local=False,
                    command="codex exec -", timeout=300)),
    dict(label="✨ Gemini CLI (Google subscription)",
         help="Uses your existing `gemini` CLI login. Leave Model blank for default, or set any Gemini model.",
         conn=_conn("gemini_sub", "Gemini CLI (Subscription)", "command", ["text"], model="", local=False,
                    command="gemini -p {prompt}", timeout=300)),
    dict(label="🚀 Antigravity / AGY Proxy (Google subscription, :8082)",
         help="Google subscription via local AGY OpenAI-compatible proxy. Press 'List models' to choose any model.",
         conn=_conn("agy_sub", "AGY Proxy (Subscription)", "openai", ["text"],
                    AGY_URL, "auto", local=False, timeout=240)),
    dict(label="🤖 Hermes Agent (any subscription / multi-model)",
         help="Uses your installed `hermes` CLI agent (with whichever model/provider Hermes is configured for).",
         conn=_conn("hermes_agent", "Hermes Agent", "command", ["text"], model="", local=False,
                    command="hermes chat -q {prompt} --max-turns 2", timeout=300)),
    dict(label="💻 Any Subscription / CLI Agent (custom command)",
         help="Run any agent CLI on this computer. Placeholders: {prompt} {model}. Without {prompt}, text is piped via stdin.",
         conn=_conn("any_agent_cmd", "Custom Agent CLI", "command", ["text"], model="", local=False,
                    command="", timeout=300)),
    dict(label="💻 A program on this computer — images",
         help="Example (Flux on Apple silicon): mflux-generate --model schnell --prompt {prompt} --width {width} "
              "--height {height} --output {out}",
         conn=_conn("local_image_cmd", "Local image program", "command", ["image"], command="", timeout=1800)),
    dict(label="💻 A program on this computer — video",
         help="Placeholders: {prompt} {out} {width} {height} {aspect} {seconds} {image}",
         conn=_conn("local_video_cmd", "Local video program", "command", ["video"], command="", timeout=3600)),
    dict(label="🧩 My own plug-in file (Python)", help="Creates a ready-to-edit file in ~/.amrit_virasat/plugins/",
         conn=_conn("my_plugin", "My plug-in", "plugin", ["text", "image", "video"], path="")),
]

SUBSCRIPTION_IDS = ("claude_sub", "codex_sub", "gemini_sub", "agy_sub", "hermes_agent", "sub_proxy", "any_agent_cmd")
AGENT_MODEL_HINTS = {
    "claude_sub": ["auto", "claude-sonnet-4-6", "claude-opus-4-6", "claude-haiku-4-5"],
    "codex_sub": ["auto", "gpt-5.4", "gpt-5.3-codex", "o4-mini", "o3"],
    "gemini_sub": ["auto", "gemini-2.5-pro", "gemini-2.5-flash", "gemini-3.8-flash"],
    "agy_sub": ["auto", "gemini-3.8-flash", "gemini-3.6-flash-high", "claude-sonnet-4-6"],
    "hermes_agent": ["auto"],
    "sub_proxy": ["auto"],
    "any_agent_cmd": ["auto"],
}


def template(tid):
    """A fresh copy of a template connection (change its id before adding it)."""
    for t in TEMPLATES:
        if t["conn"]["id"] == tid:
            return copy.deepcopy(t["conn"])
    raise KeyError(tid)


def amrit_ecosystem() -> bool:
    """True on a Mac that runs Gurpreet's agentic_os (it has ~/.amrit or ~/agentic_os)."""
    return (HOME / ".amrit").is_dir() or (HOME / "agentic_os").is_dir()


def default_config() -> dict:
    if amrit_ecosystem():
        # Same order as virasat_brain before 2026-10 (2026-09-03, per Gurpreet).
        conns = [
            _conn("agy", "agy proxy (Gemini via Google subscription, :8082)", "openai", ["text"], AGY_URL, AGY_MODEL,
                  local=False, timeout=240),
            _conn("main_brain", "Amrit main brain (:8092)", "openai", ["text"], MAIN_BRAIN_URL, QWYTHOS_MODEL,
                  backend_name="qwythos", min_tokens=900, loop_guard=[1.15, 1.35],
                  extra_body={"repetition_context_size": 64, "chat_template_kwargs": {"enable_thinking": False}}),
            # 2026-11-05: no Ollama here. With the brain off it loaded a second model and ran the Mac out of
            # memory; `brain` is the one switch, so a stopped brain now means a plain failure.
        ]
    else:
        conns = [template("ollama"), template("lmstudio"), template("llamacpp")]
    return {"version": 1, "never_cloud": False, "protect_memory": True, "connections": [_normalise(c) for c in conns]}


# ══ Settings file ═══════════════════════════════════════════════════════════════════════════════
_lock = threading.RLock()
_cache = {"mtime": None, "cfg": None}


def _normalise(c: dict) -> dict:
    c = dict(c)
    c.setdefault("id", "conn")
    c.setdefault("name", c["id"])
    c.setdefault("kind", "openai")
    c["tasks"] = [t for t in (c.get("tasks") or ["text"]) if t in TASKS]
    c.setdefault("base_url", "")
    c.setdefault("model", "")
    c.setdefault("key", "")
    c.setdefault("local", True)
    c.setdefault("enabled", True)
    c["backend_name"] = c.get("backend_name") or c["id"]
    c["options"] = dict(c.get("options") or {})
    return c


def load() -> dict:
    """Current settings (re-read when the file changes, so a running agentic_os sees new choices)."""
    with _lock:
        try:
            mt = CONFIG_FILE.stat().st_mtime
        except OSError:
            mt = None
        if _cache["cfg"] is not None and _cache["mtime"] == mt:
            return _cache["cfg"]
        cfg = None
        if mt is not None:
            try:
                cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"[model_hub] {CONFIG_FILE} unreadable ({e}) — using defaults")
        if not isinstance(cfg, dict) or not isinstance(cfg.get("connections"), list):
            cfg = default_config()
        cfg.setdefault("never_cloud", False)
        cfg.setdefault("protect_memory", True)
        cfg["connections"] = [_normalise(c) for c in cfg["connections"] if isinstance(c, dict)]
        _cache.update(mtime=mt, cfg=cfg)
        return cfg


def save(cfg: dict) -> Path:
    with _lock:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, CONFIG_FILE)
        _cache.update(mtime=None, cfg=None)
        return CONFIG_FILE


def connection(cid: str) -> dict | None:
    return next((c for c in load()["connections"] if c["id"] == cid), None)


def ensure_connection(tid: str, enable: bool = True) -> dict:
    """Add a template connection if it is missing (saved at the end of the list); return it."""
    cfg = copy.deepcopy(load())
    c = next((x for x in cfg["connections"] if x["id"] == tid), None)
    if c is None:
        c = _normalise(template(tid))
        cfg["connections"].append(c)
    c["enabled"] = c.get("enabled") or enable
    save(cfg)
    return c


def unique_id(base: str, cfg: dict | None = None) -> str:
    ids = {c["id"] for c in (cfg or load())["connections"]}
    if base not in ids:
        return base
    i = 2
    while f"{base}_{i}" in ids:
        i += 1
    return f"{base}_{i}"


# ══ API keys ═══════════════════════════════════════════════════════════════════════════════════
def _keyring():
    try:
        import keyring
        from keyring.backends import fail
        kr = keyring.get_keyring()
        if isinstance(kr, fail.Keyring):
            return None
        return keyring
    except Exception:
        return None


def _keys_file() -> dict:
    try:
        return json.loads(KEYS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def get_key(name: str) -> str:
    if not name:
        return ""
    for var in KEY_ENV.get(name, ()) + (f"AMRIT_KEY_{name.upper()}",):
        if os.environ.get(var):
            return os.environ[var].strip()
    kr = _keyring()
    if kr:
        try:
            v = kr.get_password(KEYRING_SERVICE, name)
            if v:
                return v
        except Exception:
            pass
    return (_keys_file().get(name) or "").strip()


def key_where(name: str) -> str | None:
    """'environment' | 'Keychain' | 'keys file' | None — for the settings window."""
    if not name:
        return None
    for var in KEY_ENV.get(name, ()) + (f"AMRIT_KEY_{name.upper()}",):
        if os.environ.get(var):
            return "environment"
    kr = _keyring()
    if kr:
        try:
            if kr.get_password(KEYRING_SERVICE, name):
                return "Keychain"
        except Exception:
            pass
    return "keys file" if _keys_file().get(name) else None


def set_key(name: str, value: str) -> str:
    """Store a key. Returns where it went ('Keychain' or 'keys file')."""
    value = (value or "").strip()
    kr = _keyring()
    if kr:
        try:
            if value:
                kr.set_password(KEYRING_SERVICE, name, value)
            else:
                try:
                    kr.delete_password(KEYRING_SERVICE, name)
                except Exception:
                    pass
            d = _keys_file()
            if name in d:                              # one place only
                d.pop(name)
                _write_keys(d)
            return "Keychain"
        except Exception:
            pass
    d = _keys_file()
    if value:
        d[name] = value
    else:
        d.pop(name, None)
    _write_keys(d)
    return "keys file"


def _write_keys(d: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(KEYS_FILE), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.chmod(KEYS_FILE, 0o600)


# ══ HTTP ═══════════════════════════════════════════════════════════════════════════════════════
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _is_local_url(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1", "0.0.0.0") or host.endswith(".local")


def _http(method: str, url: str, body=None, headers=None, timeout=60, raw=False):
    data = None
    h = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    opener = _NO_PROXY if _is_local_url(url) else urllib.request.build_opener()
    try:
        with opener.open(req, timeout=timeout) as r:
            payload = r.read()
    except urllib.error.HTTPError as e:
        try:
            msg = e.read().decode("utf-8", "replace")
            j = json.loads(msg)
            msg = (j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else (j.get("error") or msg)
        except Exception:
            pass
        raise RuntimeError(f"HTTP {e.code}: {str(msg)[:300]}") from None
    if raw:
        return payload
    return json.loads(payload.decode("utf-8")) if payload else {}


def _auth_headers(c: dict) -> dict:
    key = get_key(c.get("key"))
    if c["kind"] == "gemini":
        return {"x-goog-api-key": key} if key else {}
    if c["kind"] == "anthropic":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"} if key else {"anthropic-version": "2023-06-01"}
    h = {"Authorization": f"Bearer {key}"} if key else {}
    if "openrouter.ai" in c.get("base_url", ""):
        h.update({"HTTP-Referer": "https://github.com/gurpreetsingh5523-source/Amrit_Virasat",
                  "X-Title": "Amrit Virasat Studio"})
    return h


def _base(c: dict) -> str:
    return (c.get("base_url") or "").rstrip("/")


# ══ Reachability and model lists ═══════════════════════════════════════════════════════════════
_models_cache = {}


def list_models(c: dict, timeout: int = 8) -> list:
    k, b = c["kind"], _base(c)
    if k == "openai":
        d = _http("GET", b + "/models", headers=_auth_headers(c), timeout=timeout)
        return [m.get("id") for m in d.get("data", []) if m.get("id")]
    if k == "ollama":
        d = _http("GET", b + "/api/tags", timeout=timeout)
        return [m.get("name") for m in d.get("models", []) if m.get("name")]
    if k == "gemini":
        d = _http("GET", b + "/models?pageSize=1000", headers=_auth_headers(c), timeout=timeout)
        return [m.get("name", "").split("/", 1)[-1] for m in d.get("models", []) if m.get("name")]
    if k == "anthropic":
        d = _http("GET", b + "/models?limit=100", headers=_auth_headers(c), timeout=timeout)
        return [m.get("id") for m in d.get("data", []) if m.get("id")]
    return []


def _extra_path() -> str:
    extra = [str(HOME / ".local" / "bin"), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]
    cur = os.environ.get("PATH", "").split(os.pathsep) if os.environ.get("PATH") else []
    merged = []
    for p in cur + extra:
        if p and p not in merged:
            merged.append(p)
    return os.pathsep.join(merged)


def _which(exe: str) -> str | None:
    if not exe:
        return None
    exp = os.path.expanduser(exe)
    if os.path.isabs(exp) or os.sep in exp:
        return exp if os.path.isfile(exp) and os.access(exp, os.X_OK) else None
    return shutil.which(exe, path=_extra_path())


def detect_agents() -> dict:
    """Return installed subscription CLI agents on this machine: {template_id: exe_path}."""
    bins = {"claude_sub": "claude", "codex_sub": "codex", "gemini_sub": "gemini", "hermes_agent": "hermes"}
    out = {}
    for tid, b in bins.items():
        found = _which(b)
        if found:
            out[tid] = found
    return out


def is_up(c: dict, timeout: float = 3) -> bool:
    """Can this connection be used right now? Local servers are probed; cloud ones need a key."""
    k = c["kind"]
    try:
        if k == "command":
            cmd = c["options"].get("command", "")
            first = shlex.split(cmd)[0] if cmd.strip() else ""
            return bool(first) and (_which(first) is not None or os.path.exists(os.path.expanduser(first)))
        if k == "plugin":
            return Path(os.path.expanduser(c["options"].get("path", ""))).is_file()
        if k in ("openai", "ollama") and _is_local_url(_base(c)):
            path = "/api/tags" if k == "ollama" else "/models"
            _http("GET", _base(c) + path, headers=_auth_headers(c), timeout=timeout)
            return True
        return bool(get_key(c.get("key"))) or not c.get("key")
    except Exception:
        return False


def resolve_model(c: dict) -> str:
    m = (c.get("model") or "").strip()
    if m and m != "auto":
        return m
    now = time.time()
    hit = _models_cache.get(c["id"])
    if hit and now - hit[0] < 120:
        return hit[1]
    names = list_models(c, timeout=5)
    if not names:
        raise RuntimeError("no model loaded on this server")
    prefer = c["options"].get("prefer") or []
    pick = next((p for p in prefer if p in names), names[0])
    _models_cache[c["id"]] = (now, pick)
    return pick


# ══ Per-screen choice (2026-11-22) ═══════════════════════════════════════════════════════════════
# Each screen of the Studio can put one connection first ("Notebook: Gemini", "AI Create: my local model").
# Stored in models.json under "screens" as {"notebook:text": "<connection id>"}; nothing stored = your order.
# The Studio runs a screen's work inside `with screen("notebook"):` (ui_kit.Job does it), so every ask() made
# by that work — directly or through engines — sees the choice. The others stay behind it as a fallback.
_CTX = threading.local()


class screen:
    def __init__(self, name):
        self.name = name

    def __enter__(self):
        self.prev = getattr(_CTX, "screen", None)
        _CTX.screen = self.name
        return self

    def __exit__(self, *exc):
        _CTX.screen = self.prev
        return False


def current_screen():
    return getattr(_CTX, "screen", None)


def screen_choice(name: str, task: str = "text", cfg: dict | None = None):
    cfg = cfg or load()
    return (cfg.get("screens") or {}).get(f"{name}:{task}")


def set_screen_choice(name: str, task: str, cid) -> None:
    cfg = copy.deepcopy(load())
    sc = dict(cfg.get("screens") or {})
    if cid:
        sc[f"{name}:{task}"] = cid
    else:
        sc.pop(f"{name}:{task}", None)
    cfg["screens"] = sc
    save(cfg)


# ══ Routing ════════════════════════════════════════════════════════════════════════════════════
def route(task: str, private: bool = False, cfg: dict | None = None) -> list:
    cfg = cfg or load()
    private = private or bool(cfg.get("never_cloud")) or os.environ.get("AMRIT_LOCAL_ONLY") == "1"
    out = [c for c in cfg["connections"]
           if c.get("enabled") and task in c.get("tasks", []) and task in KIND_TASKS.get(c["kind"], ())
           and (c.get("local") or not private)]
    sc = current_screen()
    if sc:
        cid = screen_choice(sc, task, cfg)
        first = [c for c in out if c["id"] == cid]
        if first:
            out = first + [c for c in out if c["id"] != cid]
    return out


def has(task: str, private: bool = False) -> bool:
    """Is any connection set up for this task? (Cheap: does not probe servers.)"""
    for c in route(task, private):
        if c["kind"] in ("command",) and not c["options"].get("command", "").strip():
            continue
        if c["kind"] == "plugin" and not c["options"].get("path"):
            continue
        if c.get("key") and not get_key(c["key"]):
            continue
        return True
    return False


def summary(task: str = "text") -> str:
    names = [c["name"] for c in route(task)]
    return " → ".join(names) if names else "—"


# ══ Text ═══════════════════════════════════════════════════════════════════════════════════════
_LOOP = re.compile(r"(\S+)(?:\s+\1){5,}")          # same token 6+ times in a row = degenerate loop
_THINK = re.compile(r"<think>.*?</think>", re.S)


def _deloop(text: str):
    m = _LOOP.search(text)
    return (text, False) if not m else (text[:m.start()].rstrip(), True)


def _text_openai(c, messages, max_tokens, temperature, timeout):
    o = c["options"]
    body = {"model": resolve_model(c), "messages": messages,
            "max_tokens": max(int(o.get("min_tokens") or 0), max_tokens), "temperature": temperature}
    body.update(o.get("extra_body") or {})
    penalties = o.get("loop_guard") or [None]
    out = None
    for i, pen in enumerate(penalties):
        b = dict(body)
        if pen is not None:
            b["repetition_penalty"] = pen
            if i:
                b["temperature"] = min(0.95, temperature + 0.3)
        d = _http("POST", _base(c) + "/chat/completions", b, _auth_headers(c), timeout)
        msg = (d.get("choices") or [{}])[0].get("message") or {}
        out = _THINK.sub("", msg.get("content") or "").strip()
        if not o.get("loop_guard"):
            return out or None
        out, looped = _deloop(out)
        if out and not looped:
            return out
        if out and looped and i == len(penalties) - 1:
            return out
    return out or None


def _text_ollama(c, messages, max_tokens, temperature, timeout):
    d = _http("POST", _base(c) + "/api/chat",
              {"model": resolve_model(c), "messages": messages, "stream": False, "think": False,
               "options": {"num_predict": max_tokens, "temperature": temperature}}, timeout=timeout)
    msg = d.get("message") or {}
    out = msg.get("content") or msg.get("thinking") or ""
    return _THINK.sub("", out).strip() or None


def _gemini_blocks(d: dict) -> list:
    """Content blocks of the final model output (Interactions API), or of a generateContent reply."""
    steps = d.get("steps") or []
    outs = [s for s in steps if s.get("type") == "model_output"] or steps[-1:]
    blocks = list((outs[-1].get("content") or []) if outs else [])
    for o in d.get("outputs") or []:
        blocks.append(o)
    for cand in d.get("candidates") or []:
        for p in (cand.get("content") or {}).get("parts") or []:
            if "text" in p and not p.get("thought"):
                blocks.append({"type": "text", "text": p["text"]})
            idata = p.get("inlineData") or p.get("inline_data")
            if idata:
                mime = idata.get("mimeType") or idata.get("mime_type") or ""
                blocks.append({"type": "video" if mime.startswith("video") else "image",
                               "mime_type": mime, "data": idata.get("data")})
    return blocks


def _gemini_post(c, body, timeout):
    if c["options"].get("api") == "generateContent":
        raise RuntimeError("generateContent style is only used for text")
    return _http("POST", _base(c) + "/interactions", body, _auth_headers(c), timeout)


def _flatten(messages):
    """Interactions input from chat messages: system separately, earlier turns as plain text."""
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    turns = [m for m in messages if m["role"] != "system"]
    if len(turns) == 1:
        return system, turns[0]["content"]
    lines = [("User: " if m["role"] == "user" else "Assistant: ") + str(m["content"]) for m in turns[:-1]]
    return system, "\n".join(lines) + "\n\nUser: " + str(turns[-1]["content"])


def _text_gemini(c, messages, max_tokens, temperature, timeout):
    system, text = _flatten(messages)
    if c["options"].get("api") == "generateContent":
        body = {"contents": [{"role": "user", "parts": [{"text": text}]}],
                "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature}}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        d = _http("POST", f"{_base(c)}/models/{resolve_model(c)}:generateContent", body, _auth_headers(c), timeout)
    else:
        body = {"model": resolve_model(c), "input": text,
                "generation_config": {"max_output_tokens": max_tokens, "temperature": temperature}}
        if system:
            body["system_instruction"] = system
        d = _gemini_post(c, body, timeout)
    out = "".join(b.get("text", "") for b in _gemini_blocks(d) if b.get("type") == "text")
    return out.strip() or None


def _text_anthropic(c, messages, max_tokens, temperature, timeout):
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    turns = [{"role": m["role"], "content": m["content"]} for m in messages if m["role"] in ("user", "assistant")]
    body = {"model": resolve_model(c), "max_tokens": max_tokens, "temperature": temperature, "messages": turns}
    if system:
        body["system"] = system
    d = _http("POST", _base(c) + "/messages", body, _auth_headers(c), timeout)
    out = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
    return out.strip() or None


def _subst(template_: str, values: dict) -> list:
    args = shlex.split(template_)
    out = []
    skip_next = False
    for i, a in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        # If a template has `--model {model}` and model is empty/auto, drop both cleanly
        if a in ("--model", "-m") and i + 1 < len(args) and args[i + 1] == "{model}" and not str(values.get("model", "")).strip():
            skip_next = True
            continue
        for k, v in values.items():
            a = a.replace("{" + k + "}", str(v))
        if a or a == "-":
            out.append(os.path.expanduser(a))
    return out


def _run_command(c, values: dict, stdin_text=None, timeout=None, extra_args=None):
    cmd = c["options"].get("command", "")
    if not cmd.strip():
        raise RuntimeError("no command set for this connection")
    args = _subst(cmd, values)
    if extra_args:
        if args and args[-1] == "-":
            args = args[:-1] + list(extra_args) + ["-"]
        else:
            args = args + list(extra_args)
    resolved = _which(args[0])
    if resolved:
        args[0] = resolved
    env = dict(os.environ, PATH=_extra_path())
    r = subprocess.run(args, input=stdin_text, capture_output=True, text=True, env=env,
                       timeout=timeout or int(c["options"].get("timeout") or 1800))
    if r.returncode:
        raise RuntimeError(f"{Path(args[0]).name} exit {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout


def _text_command(c, messages, max_tokens, temperature, timeout):
    system, text = _flatten(messages)
    prompt = (system + "\n\n" + text).strip() if system else text
    cmd = c["options"].get("command", "")
    uses_prompt = "{prompt}" in cmd
    raw_model = (c.get("model") or "").strip()
    model = "" if raw_model.lower() in ("", "auto", "default") else raw_model
    extra = []
    if model and "{model}" not in cmd:
        first = Path(shlex.split(cmd)[0]).name if cmd.strip() else ""
        if first in ("claude", "codex", "gemini"):
            extra = ["--model", model]
    out = _run_command(c, {"prompt": prompt, "model": model, "max_tokens": max_tokens, "temperature": temperature},
                       None if uses_prompt else prompt, timeout, extra_args=extra)
    return out.strip() or None


_plugins = {}


def _plugin(c):
    p = Path(os.path.expanduser(c["options"].get("path", "")))
    if not p.is_file():
        raise RuntimeError(f"plug-in file not found: {p}")
    key = (str(p), p.stat().st_mtime)
    mod = _plugins.get(key)
    if mod is None:
        spec = importlib.util.spec_from_file_location("amrit_plugin_" + re.sub(r"\W", "_", c["id"]), p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _plugins[key] = mod
    return mod


def _text_plugin(c, messages, max_tokens, temperature, timeout):
    mod = _plugin(c)
    if not hasattr(mod, "text"):
        raise RuntimeError("this plug-in has no text() function")
    system, text = _flatten(messages)
    out = mod.text(prompt=text, system=system, messages=messages, max_tokens=max_tokens,
                   temperature=temperature, options=c["options"])
    return (out or "").strip() or None


_TEXT = {"openai": _text_openai, "ollama": _text_ollama, "gemini": _text_gemini, "anthropic": _text_anthropic,
         "command": _text_command, "plugin": _text_plugin}


def _note(c, task, error=None):
    LAST.update(name=c.get("backend_name") or c["id"], id=c["id"], model=c.get("model"), task=task, error=error)


def ask(prompt: str, system: str = "", max_tokens: int = 1200, temperature: float = 0.5, timeout: int = 240,
        history: list | None = None, local_only: bool = False, only: str | None = None,
        verbose: bool = True) -> str | None:
    """Text answer from the first connection that works, in the user's order. None if none answers."""
    messages = ([{"role": "system", "content": system}] if system else []) + list(history or []) + \
               [{"role": "user", "content": prompt}]
    cfg = load()
    conns = route("text", local_only, cfg)
    if only:
        conns = [c for c in conns if c["id"] == only]
    LAST.update(name=None, id=None, model=None, task="text", error=None)
    local_busy = False
    errors = []
    for c in conns:
        if c.get("local") and local_busy:
            continue
        cto = min(timeout, int(c["options"].get("timeout") or timeout))
        try:
            out = _TEXT[c["kind"]](c, messages, max_tokens, temperature, cto)
        except Exception as e:
            errors.append(f"{c['name']}: {type(e).__name__}: {str(e)[:160]}")
            if verbose:
                print(f"[model_hub] {c['name']} unavailable ({type(e).__name__}) — trying the next one")
            if c.get("local") and cfg.get("protect_memory", True) and c["kind"] in ("openai", "ollama") \
                    and _is_local_url(_base(c)) and is_up(c):
                local_busy = True          # the server is up but failing/busy: don't load a 2nd local model
            continue
        if out:
            _note(c, "text")
            return out
        if c.get("local") and cfg.get("protect_memory", True) and c["kind"] in ("openai", "ollama"):
            local_busy = True
    LAST["error"] = "; ".join(errors) or ("no text connection is set up" if not conns else "no answer")
    return None


def available(local_only: bool = False) -> str | None:
    """backend_name of the first text connection that can be used now, or None."""
    for c in route("text", local_only):
        if is_up(c, timeout=8 if not c.get("local") else 3):
            return c.get("backend_name") or c["id"]
    return None


def _parse_json(txt: str):
    txt = re.sub(r"```(?:json)?", "", txt).strip()
    try:
        return json.loads(txt)
    except Exception:
        pass
    m = re.search(r"\{.*\}", txt, re.S) or re.search(r"\[.*\]", txt, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            return None
    return None


def ask_json(prompt: str, system: str = "", max_tokens: int = 2000, timeout: int = 300, local_only: bool = False):
    """JSON answer. On a bad reply: retry once (stricter, colder), then local connections only."""
    sysm = (system + "\nReturn ONLY valid JSON. No markdown, no prose.").strip()
    last = ""
    for temp, lo in ((0.3, local_only), (0.15, local_only), (0.3, True)):
        p = prompt if temp != 0.15 else prompt + "\n\nSTRICT: output must start with { or [ and be valid JSON only."
        txt = ask(p, system=sysm, max_tokens=max_tokens, temperature=temp, timeout=timeout, local_only=lo)
        if not txt:
            continue
        last = txt
        d = _parse_json(txt)
        if d is not None:
            return d
    try:
        (CONFIG_DIR / "last_bad_json.txt").parent.mkdir(parents=True, exist_ok=True)
        (CONFIG_DIR / "last_bad_json.txt").write_text(last, encoding="utf-8")
    except Exception:
        pass
    return None


# ══ Images and video ═══════════════════════════════════════════════════════════════════════════
ASPECTS = {"1:1": (1024, 1024), "16:9": (1344, 768), "9:16": (768, 1344), "4:5": (896, 1120), "3:2": (1216, 832),
           "2:3": (832, 1216), "4:3": (1152, 864), "3:4": (864, 1152)}
VIDEO_SIZES = {"16:9": {"720p": (1280, 720), "1080p": (1920, 1080)}, "9:16": {"720p": (720, 1280), "1080p": (1080, 1920)}}


def _slug(s: str, n=40) -> str:
    s = re.sub(r"[^\w਀-੿]+", "_", s or "ai").strip("_")
    return (s[:n] or "ai")


def _out_path(prompt, ext, out=None) -> Path:
    if out:
        p = Path(out)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUT_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}_{_slug(prompt)}{ext}"


def _sidecar(path: Path, c: dict, task: str, prompt: str, extra: dict):
    """Keep a record next to every AI file: which model made it, from which prompt (honest provenance)."""
    info = {"ai_generated": True, "task": task, "prompt": prompt, "connection": c["name"], "kind": c["kind"],
            "model": c.get("model"), "made": time.strftime("%Y-%m-%d %H:%M:%S"), **extra}
    try:
        path.with_suffix(path.suffix + ".json").write_text(json.dumps(info, ensure_ascii=False, indent=2),
                                                           encoding="utf-8")
    except Exception:
        pass


def _mime(path) -> str:
    ext = Path(path).suffix.lower()
    return {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
            ".mp4": "video/mp4", ".mov": "video/quicktime"}.get(ext, "application/octet-stream")


def _gemini_media(c, d, kind, timeout):
    for b in _gemini_blocks(d):
        if b.get("type") != kind:
            continue
        if b.get("data"):
            return base64.b64decode(b["data"]), b.get("mime_type") or ""
        if b.get("uri"):
            return _gemini_download(c, b["uri"], timeout), b.get("mime_type") or ""
    raise RuntimeError(f"the reply had no {kind} (the model may have refused the prompt)")


def _gemini_download(c, uri, timeout):
    fid = uri.rstrip("/").split("/")[-1].split(":")[0]
    t_end = time.time() + timeout
    while time.time() < t_end:
        st = _http("GET", f"{_base(c)}/files/{fid}", headers=_auth_headers(c), timeout=30)
        if st.get("state") in (None, "ACTIVE"):
            break
        if st.get("state") == "FAILED":
            raise RuntimeError("video processing failed on the server")
        time.sleep(5)
    return _http("GET", f"{_base(c)}/files/{fid}:download?alt=media", headers=_auth_headers(c), timeout=timeout,
                 raw=True)


def _ext_for(mime, default):
    return {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "video/mp4": ".mp4"}.get(mime, default)


def _image_gemini(c, prompt, out, aspect, size, images, timeout):
    parts = [{"type": "text", "text": prompt}]
    for im in images or []:
        parts.append({"type": "image", "mime_type": _mime(im), "data": base64.b64encode(Path(im).read_bytes()).decode()})
    fmt = {"type": "image", "aspect_ratio": aspect}
    if size:
        fmt["image_size"] = str(size).upper()
    data, mime = _gemini_media(c, _gemini_post(c, {"model": resolve_model(c), "input": parts, "response_format": fmt},
                                               timeout), "image", timeout)
    p = _out_path(prompt, _ext_for(mime, ".png"), out)
    p.write_bytes(data)
    return p


def _image_openai(c, prompt, out, aspect, size, images, timeout):
    if images:
        raise RuntimeError("this connection makes new images only (no input picture)")
    w, h = ASPECTS.get(aspect, (1024, 1024))
    dims = c["options"].get("size") or ("1024x1024" if w == h else ("1536x1024" if w > h else "1024x1536"))
    d = _http("POST", _base(c) + "/images/generations",
              {"model": resolve_model(c), "prompt": prompt, "size": dims, "n": 1}, _auth_headers(c), timeout)
    item = (d.get("data") or [{}])[0]
    if item.get("b64_json"):
        data = base64.b64decode(item["b64_json"])
    elif item.get("url"):
        data = _http("GET", item["url"], timeout=timeout, raw=True)
    else:
        raise RuntimeError("the reply had no image")
    p = _out_path(prompt, ".png", out)
    p.write_bytes(data)
    return p


def _media_command(c, prompt, out, ext, values, timeout):
    p = _out_path(prompt, ext, out)
    vals = {"prompt": prompt, "out": str(p), **values}
    _run_command(c, vals, None, timeout)
    if not p.exists() or p.stat().st_size == 0:
        # some tools add their own extension or write into a folder
        cand = sorted(p.parent.glob(p.stem + "*"), key=lambda x: x.stat().st_mtime)
        cand = [x for x in cand if x.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov")]
        if not cand:
            raise RuntimeError(f"the program finished but wrote no file at {p}")
        return cand[-1]
    return p


def _image_command(c, prompt, out, aspect, size, images, timeout):
    w, h = ASPECTS.get(aspect, (1024, 1024))
    return _media_command(c, prompt, out, ".png", {"width": w, "height": h, "aspect": aspect,
                                                   "size": size or "", "image": (images or [""])[0]}, timeout)


def _image_plugin(c, prompt, out, aspect, size, images, timeout):
    mod = _plugin(c)
    if not hasattr(mod, "image"):
        raise RuntimeError("this plug-in has no image() function")
    p = _out_path(prompt, ".png", out)
    r = mod.image(prompt=prompt, out=str(p), aspect=aspect, size=size, images=list(images or []), options=c["options"])
    return Path(r or p)


def _video_gemini(c, prompt, out, aspect, resolution, seconds, image, timeout):
    inp = prompt
    body = {"model": resolve_model(c), "response_format": {"type": "video", "aspect_ratio": aspect,
                                                          "resolution": resolution}}
    if image:
        inp = [{"type": "text", "text": prompt},
               {"type": "image", "mime_type": _mime(image), "data": base64.b64encode(Path(image).read_bytes()).decode()}]
        body["generation_config"] = {"video_config": {"task": "image_to_video"}}
    body["input"] = inp
    data, mime = _gemini_media(c, _gemini_post(c, body, timeout), "video", timeout)
    p = _out_path(prompt, _ext_for(mime, ".mp4"), out)
    p.write_bytes(data)
    return p


def _video_command(c, prompt, out, aspect, resolution, seconds, image, timeout):
    w, h = VIDEO_SIZES.get(aspect, VIDEO_SIZES["16:9"]).get(resolution, (1280, 720))
    return _media_command(c, prompt, out, ".mp4", {"width": w, "height": h, "aspect": aspect, "seconds": seconds or 8,
                                                   "resolution": resolution, "image": image or ""}, timeout)


def _video_plugin(c, prompt, out, aspect, resolution, seconds, image, timeout):
    mod = _plugin(c)
    if not hasattr(mod, "video"):
        raise RuntimeError("this plug-in has no video() function")
    p = _out_path(prompt, ".mp4", out)
    r = mod.video(prompt=prompt, out=str(p), aspect=aspect, resolution=resolution, seconds=seconds, image=image,
                  options=c["options"])
    return Path(r or p)


_IMAGE = {"gemini": _image_gemini, "openai": _image_openai, "command": _image_command, "plugin": _image_plugin}
_VIDEO = {"gemini": _video_gemini, "command": _video_command, "plugin": _video_plugin}


def _no_model_msg(task):
    what = {"image": "image", "video": "video", "text": "text"}[task]
    return (f"No {what} model is set up — add one in ⚙️ Brains & Models (a local program, your own plug-in, "
            f"or a cloud API with your key). · ਕੋਈ {what} model ਨਹੀਂ ਲੱਗਾ — ⚙️ ਦਿਮਾਗ਼ ਅਤੇ Models ਵਿੱਚ ਜੋੜੋ.")


def _generate(task, table, prompt, args, local_only, only, timeout, progress):
    conns = [c for c in route(task, local_only) if c["kind"] in table]
    if only:
        conns = [c for c in conns if c["id"] == only]
    if not conns:
        raise NoModel(_no_model_msg(task))
    errors = []
    for i, c in enumerate(conns):
        if progress:                                   # Studio convention: progress(percent, message)
            progress(int(90 * i / len(conns)), f"{TASK_LABEL[task]} · {c['name']} …")
        try:
            t0 = time.time()
            p = Path(table[c["kind"]](c, prompt, *args, int(c["options"].get("timeout") or timeout)))
            _note(c, task)
            info = {"path": str(p), "backend": c["name"], "id": c["id"], "model": c.get("model"),
                    "seconds": round(time.time() - t0, 1), "local": bool(c.get("local"))}
            _sidecar(p, c, task, prompt, {"seconds": info["seconds"]})
            return info
        except Exception as e:
            errors.append(f"{c['name']}: {str(e)[:200]}")
    LAST.update(task=task, error="; ".join(errors))
    raise RuntimeError(" · ".join(errors))


def make_image(prompt: str, out=None, aspect: str = "1:1", size: str | None = None, images=None,
               local_only: bool = False, only: str | None = None, timeout: int = 600, progress=None) -> dict:
    """Prompt (+ optional input pictures) → image file. Raises NoModel if none is set up."""
    return _generate("image", _IMAGE, prompt, (out, aspect, size, images), local_only, only, timeout, progress)


def make_video(prompt: str, out=None, aspect: str = "16:9", resolution: str = "720p", seconds=None, image=None,
               local_only: bool = False, only: str | None = None, timeout: int = 1800, progress=None) -> dict:
    """Prompt (+ optional starting picture) → video file. Raises NoModel if none is set up."""
    return _generate("video", _VIDEO, prompt, (out, aspect, resolution, seconds, image), local_only, only,
                     timeout, progress)


# ══ Testing a connection (⚙️ Brains & Models → Test) ═════════════════════════════════════════════
def test(c: dict, timeout: int = 60) -> tuple:
    """(ok, message). Text connections answer a tiny prompt; image/video ones are only checked (free)."""
    c = _normalise(c)
    t0 = time.time()
    try:
        if c.get("key") and not get_key(c["key"]):
            return False, f"no API key for '{c['key']}' yet"
        if "text" in c["tasks"]:
            out = _TEXT[c["kind"]](c, [{"role": "user", "content": "Reply with exactly one word: OK"}], 20, 0.0,
                                   timeout)
            return bool(out), f"answered “{(out or '')[:40]}” in {time.time() - t0:.1f} s · model {resolve_model(c)}"
        if c["kind"] in ("command", "plugin"):
            return (is_up(c), "program found" if is_up(c) else "program / file not found")
        names = list_models(c, timeout=min(timeout, 20))
        m = resolve_model(c)
        found = (m in names) if names else True
        return found, (f"key works · {len(names)} models · '{m}' " + ("is available" if found else "NOT in the list"))
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:240]}"


PLUGIN_TEMPLATE = '''# -*- coding: utf-8 -*-
"""
My model plug-in for Amrit Virasat Studio.  ·  Amrit Virasat Studio ਲਈ ਮੇਰਾ model plug-in.

Fill in any of the three functions; delete the ones you don't need. The Studio calls them when
this plug-in is enabled in ⚙️ Brains & Models for that task. Return None / raise to let the
next connection in the list try.

    text(prompt, system, messages, max_tokens, temperature, options) -> str
    image(prompt, out, aspect, size, images, options)                -> path of the image you wrote
    video(prompt, out, aspect, resolution, seconds, image, options)  -> path of the video you wrote

`options` is this connection's settings dict. Read API keys with:
    import model_hub; key = model_hub.get_key("my_service")
"""


def text(prompt, system="", messages=None, max_tokens=1200, temperature=0.5, options=None):
    # Example: call your own server, an SDK, a local model …
    raise NotImplementedError("write your text model here")


def image(prompt, out, aspect="1:1", size=None, images=None, options=None):
    # Example: run a local diffusion model and save to `out`, or call a cloud API (Vertex AI Imagen, …)
    raise NotImplementedError("write your image model here")


def video(prompt, out, aspect="16:9", resolution="720p", seconds=None, image=None, options=None):
    # Example: Veo on Vertex AI / Gemini Enterprise, Runway, Kling, a local video model …
    raise NotImplementedError("write your video model here")
'''


def new_plugin_file(name: str = "my_plugin") -> Path:
    PLUGIN_DIR.mkdir(parents=True, exist_ok=True)
    p = PLUGIN_DIR / f"{_slug(name)}.py"
    i = 2
    while p.exists():
        p = PLUGIN_DIR / f"{_slug(name)}_{i}.py"
        i += 1
    p.write_text(PLUGIN_TEMPLATE, encoding="utf-8")
    return p


def main_brain_status() -> str:
    """What agentic_os's `brain` switch says is active (Gurpreet's Mac only), else ''."""
    f = HOME / ".amrit" / "brain.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return ""
    for k in ("active", "brain", "name", "current"):
        if isinstance(d.get(k), str):
            return d[k]
    return ""


def report() -> str:
    cfg = load()
    lines = [f"settings: {CONFIG_FILE if CONFIG_FILE.exists() else 'defaults (not saved yet)'}",
             f"never use the cloud: {'yes' if cfg.get('never_cloud') else 'no'}"]
    mb = main_brain_status()
    if mb:
        lines.append(f"agentic_os main brain: {mb}")
    for t in TASKS:
        lines.append(f"{TASK_LABEL[t]}: {summary(t)}")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    print(report())
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        for c in load()["connections"]:
            if c.get("enabled"):
                ok, msg = test(c)
                print(("✅ " if ok else "❌ ") + c["name"] + " — " + msg)
