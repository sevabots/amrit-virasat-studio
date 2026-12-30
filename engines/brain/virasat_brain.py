#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
virasat_brain.py — the one text-model door for the Studio and for agentic_os (gurmukh_brain).
═══════════════════════════════════════════════════════════════════════════════════════════
    from virasat_brain import ask, ask_json, available, LAST_BACKEND
    ask("...", system="...", local_only=False)   → str | None
    ask_json("...")                              → dict | list | None

Since 2026-10 the order of models is not hard-wired here any more: it comes from model_hub
(⚙️ Brains & Models in the Studio, saved in ~/.amrit_virasat/models.json). Local models first,
cloud APIs only if you add them; local_only=True (private material) never leaves this computer.

Default on a Mac running agentic_os — unchanged from 2026-09-03 (per Gurpreet):
    agy proxy :8082 (Google subscription, Gemini) → Amrit main brain :8092 (whatever `brain use …`
    selected; loop guard on) → Ollama only when the main brain is not running at all.
Default anywhere else: Ollama → LM Studio → llama.cpp/MLX server, whichever is running.

LAST_BACKEND["name"] keeps the old names for agentic_os: "agy", "qwythos" (= main brain), "ollama",
or the id of any connection you add.
"""
from __future__ import annotations

import model_hub as _hub

AGY_URL = _hub.AGY_URL + "/chat/completions"
AGY_MODEL = _hub.AGY_MODEL
QWYTHOS_URL = _hub.MAIN_BRAIN_URL + "/chat/completions"
QWYTHOS_MODEL = _hub.QWYTHOS_MODEL
OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_MODELS = tuple(_hub.OLLAMA_PREFER)

LAST_BACKEND = _hub.LAST          # the same dict object: callers see every update


def available(local_only: bool = False) -> str | None:
    return _hub.available(local_only=local_only)


def ask(prompt: str, system: str = "", max_tokens: int = 1200, temperature: float = 0.5,
        timeout: int = 240, history: list | None = None, local_only: bool = False) -> str | None:
    return _hub.ask(prompt, system=system, max_tokens=max_tokens, temperature=temperature, timeout=timeout,
                    history=history, local_only=local_only)


def ask_json(prompt: str, system: str = "", max_tokens: int = 2000, timeout: int = 300, local_only: bool = False):
    """JSON answer. On a bad reply: retry once (stricter, colder), then local models only."""
    return _hub.ask_json(prompt, system=system, max_tokens=max_tokens, timeout=timeout, local_only=local_only)


_parse_json = _hub._parse_json
_deloop = _hub._deloop


if __name__ == "__main__":
    print(_hub.report())
    print("backend:", available())
    print(ask("ਇੱਕ ਵਾਕ ਵਿੱਚ ਦੱਸੋ ਕਿ ਤਬਲਾ ਕੀ ਹੈ।", max_tokens=200))
