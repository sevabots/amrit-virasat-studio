"""📖 Voice Studio in the Mac download must use the Studio's own Python for voices, not /usr/bin/python3
(no gTTS there, or a 'install developer tools' dialog). Run: .venv/bin/python -m pytest -q tools/test_app_narrator_python.py"""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = "import amrit_paths; amrit_paths.setup(); import virasat_book_pipeline as B, media_lab as M; print(B.PY); print(M.tts_python())"


def run(env_extra):
    env = {k: v for k, v in os.environ.items() if k != "VIRASAT_APP_HOME"}
    env.update(env_extra)
    return subprocess.run([sys.executable, "-c", CODE], cwd=ROOT, env=env, capture_output=True, text=True).stdout.split()


def test_mac_download_uses_its_own_python():
    assert run({"VIRASAT_APP_HOME": "/tmp/x"}) == [sys.executable, sys.executable]


def test_developer_mac_keeps_system_python():
    assert run({})[0] == "/usr/bin/python3"


def test_gtts_is_a_requirement():
    assert any(l.lower().startswith("gtts") for l in open(os.path.join(ROOT, "requirements.txt")))
