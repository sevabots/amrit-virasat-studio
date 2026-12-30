"""The '📦 Install best AI' button must work on a Mac without Homebrew (the Mac download, Python 3.12).
Run: .venv/bin/python -m pytest -q tools/test_ai_install_python.py"""
import os, sys
_r = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_r, "amrit_paths.py")):
    _r = os.path.dirname(_r)
sys.path.insert(0, _r)
import amrit_paths  # noqa: E402,F401
import voice_rescue as V  # noqa: E402


def test_own_python_first_when_new_enough(monkeypatch):
    monkeypatch.setattr(V.sys, "version_info", (3, 12, 0))
    monkeypatch.setattr(V.sys, "executable", "/app/venv/bin/python")
    monkeypatch.setattr(V.Path, "exists", lambda self: False)      # no Homebrew, no /usr/local
    assert V._base_python() == "/app/venv/bin/python"
    cmds = V.install_ai_cmds()
    assert cmds[0][:3] == ["/app/venv/bin/python", "-m", "venv"] and cmds[0][3].endswith(".venv_ai")


def test_old_python_still_looks_elsewhere(monkeypatch):
    monkeypatch.setattr(V.sys, "version_info", (3, 9, 6))
    monkeypatch.setattr(V.Path, "exists", lambda self: False)
    monkeypatch.setattr(V.shutil, "which", lambda name: None)
    assert V._base_python() is None


def test_install_names_audioread(monkeypatch):
    monkeypatch.setattr(V.sys, "version_info", (3, 12, 0))
    monkeypatch.setattr(V.Path, "exists", lambda self: False)
    assert "audioread" in V.install_ai_cmds()[-1]       # audio-separator imports it but does not declare it
