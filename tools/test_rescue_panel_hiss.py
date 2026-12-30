"""🎙 Voice Rescue panel: 'Clean song' must get hiss cleaning from the noise slider (music_noise). It was never
passed, so the song kept all its hiss even with the 📻 old-record preset (2026-11-25).
Run: QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tools/test_rescue_panel_hiss.py"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_r = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_r, "amrit_paths.py")):
    _r = os.path.dirname(_r)
sys.path.insert(0, _r)
import amrit_paths  # noqa: E402
amrit_paths.setup()
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
from voice_rescue_panel import VoiceRescuePanel  # noqa: E402


def test_tape_preset_cleans_the_song_hiss():
    p = VoiceRescuePanel()
    p._apply_preset("tape")
    assert p._opts()["music_noise"] == 0.3          # the engine's documented light clean


def test_pure_preset_leaves_the_song_alone():
    p = VoiceRescuePanel()
    p._apply_preset("pure")
    assert p._opts()["music_noise"] == 0.0
