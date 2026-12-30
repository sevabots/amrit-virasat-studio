"""
main_v5.py — Amrit Virasat Studio Desktop App
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Professional DAW & Cultural Studio Architecture:
  • Focused Workspace Categories + Un-elided Tab Bar (zero '...' truncation)
  • Sample-accurate 16th-note (4 steps/beat) Single-Row Channel Rack Step Sequencer
  • Real-time Reverb, Delay, Pitch & Per-Step Pitched Swar playback (RT + Pygame)
  • Pitched Indian Piano Roll (Sa Re Ga Ma Pa Dha Ni with live Swar audition)
  • Genre & Raag-aware Musical Groove Generator
  • Full Drag-and-Drop / ⌘V Router & Multi-Engine Integration
"""

# ── ਨਵਾਂ ਢਾਂਚਾ (2026-10): studio/, engines/…, tools/ ਨੂੰ ਲੱਭਣਯੋਗ ਬਣਾਉਂਦਾ ਹੈ (amrit_paths.py ਵੇਖੋ) ──
import amrit_paths  # noqa: E402
if __name__ == "__main__":
    import os as _amrit_os
    _amrit_os.chdir(str(amrit_paths.ROOT))   # data ਫੋਲਡਰ (sounds/, amrit_ark/, …) ਹਮੇਸ਼ਾ ਜੜ੍ਹ ਵਿੱਚ

import sys, os, time, threading, json
# Qt6 multimedia (FFmpeg backend) ਦੇ ਲੰਮੇ debug ਸੁਨੇਹੇ ਬੰਦ — ਗ਼ਲਤੀਆਂ ਫਿਰ ਵੀ ਦਿਸਦੀਆਂ ਹਨ
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia*.debug=false;qt.multimedia*.info=false;qt.text.font.db=false;qt.qpa.fonts=false")
os.environ.setdefault("QT_FFMPEG_DEBUG", "0")
import numpy as np

from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                               QLabel, QSlider, QComboBox, QTextEdit, QLineEdit, QScrollArea, QFrame,
                               QGridLayout, QFileDialog, QTabWidget, QGroupBox, QCheckBox, QProgressBar,
                               QSplitter, QSpinBox, QDoubleSpinBox, QDialog, QDialogButtonBox, QMessageBox, QSizePolicy,
                               QStackedWidget)
from PySide6.QtCore import Qt, QTimer, Signal, QThread, Slot
from PySide6.QtGui import QFont, QColor, QPainter, QPen, QBrush

from audio_engine_v2 import AudioEngine, SYNTH
try:
    from instrument_engine import step_bol as _step_bol
except Exception:                                   # pragma: no cover
    def _step_bol(bol, step_pitch):
        return bol
import sur                                       # ਇੱਕੋ ਸੁਰ — one Sa for every screen (2026-11-26)
from ai_assistant    import AIAssistant
from lyrics_ai       import LyricsAI

# ── Phase 1 & Studio modules (graceful fallback if not installed) ──
try:
    from clone_panel_v2 import ClonePanelV2
    CLONE_PANEL_V2_OK = True
except ImportError:
    CLONE_PANEL_V2_OK = False

try:
    from amrit_analyzer import AmritAnalyzer
    ANALYZER_OK = True
except ImportError:
    ANALYZER_OK = False

try:
    from brain_panel import BrainPanel
    BRAIN_OK = True
except ImportError:
    BRAIN_OK = False

try:
    from editor_panel import EditorPanel
    EDITOR_OK = True
except ImportError:
    EDITOR_OK = False

try:
    from advanced_panel import AdvancedPanel
    ADVANCED_OK = True
except ImportError:
    ADVANCED_OK = False

try:
    from virasat_panel import VirasatPanel
    VIRASAT_OK = True
except ImportError:
    VIRASAT_OK = False

try:
    from cinema_panel import CinemaPanel
    CINEMA_OK = True
except ImportError:
    CINEMA_OK = False

try:
    from realtime_engine import RealtimeEngine, SD_OK as _RT_SD
    RT_OK = bool(_RT_SD)
except Exception:
    RT_OK = False

try:
    from phase2_panel import Phase2Panel
    PHASE2_OK = True
except ImportError:
    PHASE2_OK = False

try:
    from restoration_panel import RestorationPanel
    RESTORE_OK = True
except ImportError:
    RESTORE_OK = False

# ─────────────────────────────────────────────────────────────────
# Clean macOS + Gurmukhi-safe stylesheet with proper minimum heights
# ─────────────────────────────────────────────────────────────────
STYLE = """
QMainWindow, QWidget {
    background: #0b0c12;
    color: #e4e6f2;
    font-family: 'Helvetica Neue', 'Kohinoor Gurmukhi', 'Apple SD Gothic Neo', sans-serif;
    font-size: 13px;
}
QGroupBox {
    background: #10121a;
    border: 1px solid #222538;
    border-radius: 7px;
    margin-top: 10px;
    padding: 8px 6px 6px 6px;
    font-size: 11px;
    font-weight: bold;
    color: #8b90b8;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: #9da3cc;
}
QPushButton {
    background: #171926;
    color: #e4e6f2;
    border: 1px solid #282c42;
    border-radius: 5px;
    padding: 5px 10px;
    min-height: 22px;
    font-size: 12px;
}
QPushButton:hover {
    border-color: #ff3366;
    color: #ffffff;
    background: #1f2233;
}
QPushButton:pressed {
    background: #ff3366;
    color: #ffffff;
}
QPushButton#playBtn {
    background: #00e676;
    color: #05140b;
    font-weight: bold;
    font-size: 13px;
    border-color: #00e676;
    padding: 6px 14px;
}
QPushButton#playBtn:hover {
    background: #00c864;
}
QPushButton#recBtn[recording="true"] {
    background: #ff3366;
    color: #ffffff;
    border-color: #ff3366;
}
QPushButton#genLyrics {
    background: #aa44ff;
    color: #ffffff;
    border-color: #aa44ff;
    font-weight: bold;
}
QPushButton#genBtn {
    background: #ff3366;
    color: #ffffff;
    border-color: #ff3366;
    font-weight: bold;
}
QPushButton#cloneBtn {
    border-color: #aa44ff;
    color: #d499ff;
    font-weight: bold;
}
QPushButton#cloneBtn:hover {
    background: #aa44ff;
    color: #ffffff;
}
QPushButton#varBtn {
    border-color: #00aaff;
    color: #66ccff;
    font-size: 11px;
    padding: 3px 8px;
}
QPushButton#catBtn {
    background: #141622;
    color: #c2c7e8;
    border: 1px solid #25293e;
    border-radius: 7px;
    padding: 7px 11px;
    font-size: 12px;
    font-weight: bold;
    text-align: left;
}
QPushButton#catBtn:hover {
    background: #1d2030;
    color: #ffffff;
    border-color: #3d4466;
}
QPushButton#catBtn[active="true"] {
    background: #ff3366;
    color: #ffffff;
    border-color: #ff3366;
}
QPushButton#sideToolBtn {
    background: #121524;
    color: #aeb4d8;
    border: 1px solid #202438;
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 11px;
    text-align: left;
}
QPushButton#sideToolBtn:hover {
    background: #1b2038;
    color: #ffffff;
    border-color: #F4A848;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #23273a;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #00aaff;
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}
QSlider::sub-page:horizontal {
    background: #00aaff;
    border-radius: 2px;
}
QComboBox {
    background: #151724;
    border: 1px solid #282c42;
    border-radius: 5px;
    padding: 4px 8px;
    min-height: 22px;
    color: #e4e6f2;
}
QComboBox QAbstractItemView {
    background: #151724;
    color: #e4e6f2;
    selection-background-color: #282c42;
}
QTextEdit, QLineEdit {
    background: #121420;
    border: 1px solid #262a40;
    border-radius: 6px;
    padding: 5px 9px;
    color: #e4e6f2;
}
QLineEdit {
    min-height: 22px;
}
QTextEdit:focus, QLineEdit:focus {
    border-color: #ff3366;
}
QTabWidget::pane {
    border: 1px solid #222538;
    border-radius: 6px;
    background: #0e1018;
}
QTabBar::tab {
    background: #131520;
    color: #8c92b8;
    border: 1px solid #222538;
    padding: 6px 14px;
    border-radius: 5px 5px 0 0;
    margin-right: 3px;
    font-size: 12px;
    font-weight: bold;
}
QTabBar::tab:hover {
    color: #ffffff;
    background: #1a1d2d;
}
QTabBar::tab:selected {
    background: #22263a;
    color: #ffffff;
    border-bottom: 2px solid #ff3366;
}
QScrollBar:vertical {
    background: #0b0c12;
    width: 7px;
}
QScrollBar::handle:vertical {
    background: #282c42;
    border-radius: 3px;
    min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: #0b0c12;
    height: 7px;
}
QScrollBar::handle:horizontal {
    background: #282c42;
    border-radius: 3px;
    min-width: 20px;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #353b58;
    background: #141622;
}
QCheckBox::indicator:checked {
    background: #e23a62;
    border-color: #e23a62;
}
QProgressBar {
    background: #1c1f30;
    border-radius: 3px;
    height: 6px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: #ff3366;
    border-radius: 3px;
}
"""

# ─────────────────────────────────────────────────────────────────
# Multi-Row Bol / Drum Piece / String / Key Studio Catalog & Patterns
# ─────────────────────────────────────────────────────────────────
# Every instrument has its own dedicated rows (Bols for Tabla/Dhol/Dholki,
# Drum Pieces for Drum Kit, Physical Strings for Tanpura/Guitar/Sitar/Mandolin/Tumbi,
# and Keys/Chords for Harmonium/Casio/Bansuri).
# On startup, ONLY Tabla is active so playing Tabla never mixes unwanted instruments!
INSTRUMENT_CATALOG = [
    {
        "id": "tabla", "name": "Tabla", "punjabi": "ਤਬਲਾ", "icon": "🥁", "color": "#00b4ff", "vol": 82, "active": True,
        "matra": 16, "laya": 1.0,
        "bols": ["Dha", "Dhin", "Ge", "Na", "Ti", "Nak", "Dhinna", "Te", "Tin", "Tirkit", "Dage", "Kat"],
    },
    {
        "id": "dhol", "name": "Dhol", "punjabi": "ਢੋਲ", "icon": "🪘", "color": "#00e676", "vol": 78, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Dha", "Dagga", "Ge", "Tilli", "Ta", "Na"],
    },
    {
        "id": "drums", "name": "Drum Kit", "punjabi": "ਡਰੱਮ", "icon": "🥁", "color": "#ff3366", "vol": 76, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Kick", "Snare", "HiHat", "OpenHat", "Clap", "Tom", "Rim", "Bass"],
    },
    {
        "id": "dholki", "name": "Dholki", "punjabi": "ਢੋਲਕੀ", "icon": "🪘", "color": "#55ffff", "vol": 74, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Dha", "Ghe", "Ta", "Tin", "Ke"],
    },
    {
        "id": "tanpura", "name": "Tanpura 4S", "punjabi": "ਤਾਨਪੁਰਾ 4-ਤਾਰ", "icon": "🪕", "color": "#aaff44", "vol": 54, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Pa", "Sa1", "Sa2", "Ṣa", "Ma", "Ni"],
    },
    {
        "id": "harmonium", "name": "Harmonium", "punjabi": "ਹਾਰਮੋਨੀਅਮ", "icon": "🪗", "color": "#44ffcc", "vol": 64, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa", "Drone", "Maj", "Min"],
    },
    {
        "id": "casio", "name": "Piano / Casio", "punjabi": "ਪਿਆਨੋ / ਕੈਸੀਓ", "icon": "🎹", "color": "#bb66ff", "vol": 62, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa", "Chord1", "Chord2"],
    },
    {
        "id": "sitar", "name": "Sitar", "punjabi": "ਸਿਤਾਰ", "icon": "🪕", "color": "#ffaaff", "vol": 68, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Chikari", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Jodi", "Kharaj", "Sa", "Ṡa"],
    },
    {
        "id": "guitar", "name": "Guitar 6S", "punjabi": "ਗਿਟਾਰ 6-ਤਾਰ", "icon": "🎸", "color": "#ffb344", "vol": 68, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["e4", "B3", "G3", "D3", "A2", "E2", "Maj", "Min", "Chuck"],
    },
    {
        "id": "mandolin", "name": "Mandolin", "punjabi": "ਮੈਂਡੋਲਿਨ", "icon": "🎻", "color": "#ff66aa", "vol": 64, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa", "Trem"],
    },
    {
        "id": "tumbi", "name": "Tumbi", "punjabi": "ਤੂੰਬੀ", "icon": "🎵", "color": "#ffdd33", "vol": 68, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Dha", "Pa", "Ga", "Re", "Sa"],
    },
    {
        "id": "bansuri", "name": "Bansuri", "punjabi": "ਬੰਸਰੀ", "icon": "🪈", "color": "#66bbff", "vol": 64, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
    },
    {
        "id": "bass", "name": "Bass", "punjabi": "ਬੇਸ", "icon": "🎸", "color": "#ff6644", "vol": 72, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
    },
    # 2026-11-26: bowed and blown — each note made by the model at its own pitch, on the Studio's one Sa
    {
        "id": "sarangi", "name": "Sarangi", "punjabi": "ਸਾਰੰਗੀ", "icon": "🎻", "color": "#d4a373", "vol": 66, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
    },
    {
        "id": "violin", "name": "Violin", "punjabi": "ਵਾਇਲਨ", "icon": "🎻", "color": "#e07a5f", "vol": 64, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
    },
    {
        "id": "algoze", "name": "Algoze", "punjabi": "ਅਲਗੋਜ਼ੇ", "icon": "🪈", "color": "#81b29a", "vol": 64, "active": False,
        "matra": 16, "laya": 1.0,
        "bols": ["Ṡa", "Ni", "Dha", "Pa", "Ma", "Ga", "Re", "Sa"],
    },
]

# Multi-Row definitions for each instrument: [(bol_id, row_title, row_color), ...]
BOL_ROW_DEFS = {
    "tabla": [
        ("Dha",    "Dha · ਧਾ (Bayan+Dayan)", "#00c8ff"),
        ("Dhin",   "Dhin · ਧਿਨ (Open Coupled)", "#00e676"),
        ("Ge",     "Ge · ਗੇ (Bayan Bass)", "#3388ff"),
        ("Na",     "Na · ਨਾ (Dayan Rim)", "#ffcc00"),
        ("Ti",     "Ti · ਤੀ (Syahi Mute)", "#ff9933"),
        ("Nak",    "Nak · ਨਕ (Crisp Kini)", "#ff55aa"),
        ("Dhinna", "Dhinna · ਧਿੰਨਾ (Resonant)", "#44ffcc"),
        ("Te",     "Te · ਤੇ (Closed Mute)", "#aa66ff"),
        ("Tin",    "Tin · ਤਿਨ (Open Bell)", "#66ddff"),
        ("Tirkit", "Tirkit · ਤਿਰਕਿਟ (4x Roll)", "#ff3366"),
    ],
    "dhol": [
        ("Dha",   "Dha · ਧਾ (Dagga + Tilli)", "#00e676"),
        ("Dagga", "Dagga · ਦੱਗਾ (Deep Bass)", "#ff6633"),
        ("Ge",    "Ge · ਗੇ (Bass Slide)", "#ffaa00"),
        ("Tilli", "Tilli · ਤਿੱਲੀ (High Stick)", "#00d4ff"),
        ("Ta",    "Ta · ਤਾ (Sharp Rim Shot)", "#ff3366"),
        ("Na",    "Na · ਨਾ (Open Treble)", "#aa66ff"),
    ],
    "drums": [
        ("Kick",    "Kick · ਬੇਸ ਡਰੱਮ", "#ff3366"),
        ("Snare",   "Snare · ਸਨੇਅਰ ਡਰੱਮ", "#ffcc00"),
        ("HiHat",   "Hi-Hat · ਕਲੋਜ਼ਡ ਹੈਟ", "#00d4ff"),
        ("OpenHat", "Open Hat · ਓਪਨ ਹੈਟ", "#44ffcc"),
        ("Clap",    "Clap · ਹੈਂਡ ਕਲੈਪ", "#ff66aa"),
        ("Tom",     "Tom · ਮਿਡ/ਲੋ ਟੌਮ", "#ff8833"),
        ("Rim",     "Rim / Crash · ਰਿਮ", "#aa66ff"),
        ("Bass",    "Bass 808 · ਸਬ ਬੇਸ", "#00e676"),
    ],
    "dholki": [
        ("Dha", "Dha · ਧਾ (Both Heads)", "#00e676"),
        ("Ghe", "Ghe · ਘੇ (Deep Bass)", "#ff6633"),
        ("Ta",  "Ta · ਤਾ (Rim Slap)", "#ffcc00"),
        ("Tin", "Tin · ਤਿਨ (Open Tone)", "#00d4ff"),
        ("Ke",  "Ke · ਕੇ (Challa Mute)", "#aa66ff"),
    ],
    "tanpura": [
        ("Pa",  "String 1 · Pa (ਪੰਚਮ ਤਾਰ 1)", "#ffee00"),
        ("Sa1", "String 2 · Sa1 (ਜੋੜੀ ਤਾਰ 2)", "#00e676"),
        ("Sa2", "String 3 · Sa2 (ਜੋੜੀ ਤਾਰ 3)", "#00d4ff"),
        ("Ṣa",  "String 4 · Ṣa (ਖੜਜ ਮੰਦਰ ਤਾਰ 4)", "#ff8833"),
    ],
    "guitar": [
        ("e4",    "String 1 · High e (ਪਹਿਲੀ ਤਾਰ)", "#ffaa33"),
        ("B3",    "String 2 · B (ਦੂਜੀ ਤਾਰ)", "#ffcc00"),
        ("G3",    "String 3 · G (ਤੀਜੀ ਤਾਰ)", "#00e676"),
        ("D3",    "String 4 · D (ਚੌਥੀ ਤਾਰ)", "#00d4ff"),
        ("A2",    "String 5 · A (ਪੰਜਵੀਂ ਤਾਰ)", "#aa66ff"),
        ("E2",    "String 6 · Low E (ਛੇਵੀਂ ਬੇਸ ਤਾਰ)", "#ff5566"),
        ("Maj",   "Maj Strum · ਮੇਜਰ ਕੌਰਡ", "#44ffcc"),
        ("Min",   "Min Strum · ਮਾਈਨਰ ਕੌਰਡ", "#66aaff"),
        ("Chuck", "Chuck · ਮਿਊਟ ਸਟਰੱਮ", "#99aacc"),
    ],
    "sitar": [
        ("Chikari", "Chikari · ਚਿਕਾਰੀ ਤਾਰ (High Ṡa)", "#ffdd44"),
        ("Ni",      "Baaj Tar · Ni (ਨੀ)", "#ff66aa"),
        ("Dha",     "Baaj Tar · Dha (ਧਾ)", "#ff9933"),
        ("Pa",      "Pancham Tar · Pa (ਪਾ)", "#ffcc00"),
        ("Ma",      "Baaj Tar · Ma (ਮਾ)", "#00e676"),
        ("Ga",      "Baaj Tar · Ga (ਗਾ)", "#00d4ff"),
        ("Re",      "Baaj Tar · Re (ਰੇ)", "#6688ff"),
        ("Jodi",    "Jodi Tar · Sa (ਜੋੜੀ ਸ)", "#ff3366"),
        ("Kharaj",  "Kharaj Tar · Ṣa (ਖੜਜ ਮੰਦਰ)", "#aa66ff"),
    ],
    "harmonium": [
        ("Ṡa",    "Key Ṡa · ਤਾਰ ਸप्तक ਸ", "#ff3366"),
        ("Ni",    "Key Ni · ਨੀ", "#ff66aa"),
        ("Dha",   "Key Dha · ਧਾ", "#ff9933"),
        ("Pa",    "Key Pa · ਪਾ", "#ffcc00"),
        ("Ma",    "Key Ma · ਮਾ", "#00e676"),
        ("Ga",    "Key Ga · ਗਾ", "#00d4ff"),
        ("Re",    "Key Re · ਰੇ", "#6688ff"),
        ("Sa",    "Key Sa · ਮੱਧ ਸ", "#00ff99"),
        ("Drone", "Drone · Sa+Pa (ਸ+ਪ)", "#aa66ff"),
        ("Maj",   "Chord · Sa+Ga+Pa (ਕੌਰਡ)", "#44ffcc"),
    ],
    "casio": [
        ("Ṡa",     "Key Ṡa · High C", "#ff3366"),
        ("Ni",     "Key Ni · B", "#ff66aa"),
        ("Dha",    "Key Dha · A", "#ff9933"),
        ("Pa",     "Key Pa · G", "#ffcc00"),
        ("Ma",     "Key Ma · F", "#00e676"),
        ("Ga",     "Key Ga · E", "#00d4ff"),
        ("Re",     "Key Re · D", "#6688ff"),
        ("Sa",     "Key Sa · Root C", "#bb66ff"),
        ("Chord1", "Chord 1 · Major Triad", "#44ffcc"),
        ("Chord2", "Chord 2 · Minor Triad", "#66aaff"),
    ],
    "mandolin": [
        ("Ṡa",   "String · Ṡa (High)", "#ff3366"),
        ("Ni",   "String · Ni", "#ff66aa"),
        ("Dha",  "String · Dha", "#ff9933"),
        ("Pa",   "String · Pa (2nd Course)", "#ffcc00"),
        ("Ma",   "String · Ma", "#00e676"),
        ("Ga",   "String · Ga", "#00d4ff"),
        ("Re",   "String · Re", "#6688ff"),
        ("Sa",   "String · Sa (Root Course)", "#00ff99"),
        ("Trem", "Tremolo · ਤੇਜ਼ ਝਾਲਾ", "#aa66ff"),
    ],
    "tumbi": [
        ("Ṡa",  "Tar · Ṡa (High Tumbi)", "#ff3366"),
        ("Dha", "Tar · Dha (ਧਾ)", "#ff9933"),
        ("Pa",  "Tar · Pa (ਪੰਚਮ)", "#ffcc00"),
        ("Ga",  "Tar · Ga (ਗਾ)", "#00e676"),
        ("Re",  "Tar · Re (ਰੇ)", "#00d4ff"),
        ("Sa",  "Tar · Sa (ਮੁੱਖ ਸ)", "#ffdd33"),
    ],
    "bansuri": [
        ("Ṡa",  "Swar · Ṡa (High)", "#ff3366"),
        ("Ni",  "Swar · Ni", "#ff66aa"),
        ("Dha", "Swar · Dha", "#ff9933"),
        ("Pa",  "Swar · Pa", "#ffcc00"),
        ("Ma",  "Swar · Ma", "#00e676"),
        ("Ga",  "Swar · Ga", "#00d4ff"),
        ("Re",  "Swar · Re", "#6688ff"),
        ("Sa",  "Swar · Sa (Root)", "#66bbff"),
    ],
    "bass": [
        ("Ṡa",  "Bass · High Ṡa", "#ff3366"),
        ("Ni",  "Bass · Ni", "#ff66aa"),
        ("Dha", "Bass · Dha", "#ff9933"),
        ("Pa",  "Bass · Fifth Pa", "#ffcc00"),
        ("Ma",  "Bass · Fourth Ma", "#00e676"),
        ("Ga",  "Bass · Third Ga", "#00d4ff"),
        ("Re",  "Bass · Second Re", "#6688ff"),
        ("Sa",  "Bass · Root Sa", "#ff6644"),
    ],    "sarangi": [
        ("Ṡa", "Sarangi · Ṡa", "#d4a373"),
        ("Ni", "Sarangi · Ni", "#d4a373"),
        ("Dha", "Sarangi · Dha", "#d4a373"),
        ("Pa", "Sarangi · Pa", "#d4a373"),
        ("Ma", "Sarangi · Ma", "#d4a373"),
        ("Ga", "Sarangi · Ga", "#d4a373"),
        ("Re", "Sarangi · Re", "#d4a373"),
        ("Sa", "Sarangi · Sa", "#d4a373"),
    ],
    "violin": [
        ("Ṡa", "Violin · Ṡa", "#e07a5f"),
        ("Ni", "Violin · Ni", "#e07a5f"),
        ("Dha", "Violin · Dha", "#e07a5f"),
        ("Pa", "Violin · Pa", "#e07a5f"),
        ("Ma", "Violin · Ma", "#e07a5f"),
        ("Ga", "Violin · Ga", "#e07a5f"),
        ("Re", "Violin · Re", "#e07a5f"),
        ("Sa", "Violin · Sa", "#e07a5f"),
    ],
    "algoze": [
        ("Ṡa", "Algoze · Ṡa", "#81b29a"),
        ("Ni", "Algoze · Ni", "#81b29a"),
        ("Dha", "Algoze · Dha", "#81b29a"),
        ("Pa", "Algoze · Pa", "#81b29a"),
        ("Ma", "Algoze · Ma", "#81b29a"),
        ("Ga", "Algoze · Ga", "#81b29a"),
        ("Re", "Algoze · Re", "#81b29a"),
        ("Sa", "Algoze · Sa", "#81b29a"),
    ],
}

# Initial active Channel Rack tracks (can add/delete any instrument dynamically)
INSTRUMENTS = [dict(x) for x in INSTRUMENT_CATALOG[:10]]

# Authentic Per-Instrument Multi-Row & Multi-Matra Patterns
# Notice:
# 1. Each step can hold a single Bol/String OR a list of simultaneous Bols/Strings/Drum Pieces!
# 2. In 16-Matra patterns, Matras 1–8 play the main Theka/Groove, Matras 9–12 (Middle of 16!)
#    play the authentic Khali / Adha / Middle Prakar variation, and Matras 13–16 play the Mukhra/Tihai turnaround!
INST_PATTERNS = {
    "tabla": {
        "Teentaal 16M (4+4+4+4 Khali on 9)": {
            "matra": 16,
            "bols": [
                # Vibhag 1 (Sam 1–4)
                "Dha", "Dhin", "Dhin", "Dha",
                # Vibhag 2 (Tali 5–8)
                "Dha", "Dhin", "Dhin", "Dha",
                # Vibhag 3 (Khali 9–12)
                "Dha", "Tin", "Tin", "Ta",
                # Vibhag 4 (Tali 13–16)
                "Ta", "Dhin", "Dhin", "Dha",
            ],
        },
        "Punjabi / Addha 16M (4+4+4+4 Sitarkhani)": {
            "matra": 16,
            "bols": [
                "Dha", "Dhin", None, "Dha",
                "Dha", "Dhin", None, "Dha",
                "Dha", "Tin",  None, "Ta",
                "Ta",  "Dhin", None, "Dha",
            ],
        },
        "Tilwada 16M (4+4+4+4 Vilambit)": {
            "matra": 16,
            "bols": [
                "Dha", "Tirkit", "Dhin", "Dhin",
                "Dha", "Dha",    "Tin",  "Tin",
                "Ta",  "Tirkit", "Dhin", "Dhin",
                "Dha", "Dha",    "Dhin", "Dhin",
            ],
        },
        "Deepchandi 14M (3+4+3+4 Thumri/Kirtan)": {
            "matra": 14,
            "bols": [
                "Dha", "Dhin", None,
                "Dha", "Dha",  "Tin", None,
                "Ta",  "Tin",  None,
                "Dha", "Dha",  "Dhin", None,
            ],
        },
        "Dhamar 14M (5+2+3+4 Dhrupad)": {
            "matra": 14,
            "bols": [
                "Ke", "Dhin", "Te", "Dhin", "Te",
                "Dha", None,
                "Ge", "Ti", "Te",
                "Ti", "Te", "Ta", None,
            ],
        },
        "Ektaal 12M (2+2+2+2+2+2 Classical)": {
            "matra": 12,
            "bols": [
                "Dhin", "Dhin",
                "Dage", "Tirkit",
                "Tun",  "Na",
                "Ke",   "Ta",
                "Dage", "Tirkit",
                "Dhin", "Na",
            ],
        },
        "Chautaal 12M (2+2+2+2+2+2 Gurmat/Dhrupad)": {
            "matra": 12,
            "bols": [
                "Dha", "Dha",
                "Dhin", "Ta",
                "Ke",  "Dha",
                "Dhin", "Ta",
                "Te",  "Ke",
                "Ge",  "Na",
            ],
        },
        "Jhaptaal 10M (2+3+2+3 Matra)": {
            "matra": 10,
            "bols": [
                "Dhin", "Na",
                "Dhin", "Dhin", "Na",
                "Tin",  "Na",
                "Dhin", "Dhin", "Na",
            ],
        },
        "Sultaal 10M (2+2+2+2+2 Gurmat/Dhrupad)": {
            "matra": 10,
            "bols": [
                "Dha", "Dha",
                "Dhin", "Ta",
                "Ke",  "Dha",
                "Te",  "Ke",
                "Ge",  "Na",
            ],
        },
        "Matta Taal 9M (2+2+2+3 Matra)": {
            "matra": 9,
            "bols": ["Dha", "Ge", "Dhin", "Na", "Te", "Te", "Dhin", "Na", "Na"],
        },
        "Keharwa 8M (4+4 Dha Ge Na Ti | Na Ke Dhin Na)": {
            "matra": 8,
            "bols": ["Dha", "Ge", "Na", "Ti", "Na", "Ke", "Dhin", "Na"],
        },
        "Bhajani 8M (4+4 Kirtan/Bhajan)": {
            "matra": 8,
            "bols": ["Dhin", "Na", "Dhinna", "Na", "Tin", "Na", "Tin", "Na"],
        },
        "Keharwa 16M (Double-Cycle + Laggi Fill)": {
            "matra": 16,
            "bols": [
                "Dha", "Ge", "Na", "Ti", "Na", "Ke", "Dhin", "Na",
                "Dha", "Ge", "Na", "Ti", "Tirkit", "Dhinna", "Dha", "Na",
            ],
        },
        "Laggi 16M (Dhin Dhin Dha Dha)": {
            "matra": 16,
            "bols": [
                "Dhin", "Dhin", "Dha", "Dha", "Ge", "Na", "Te", "Ti",
                "Na", "Ke", "Dhinna", "Na", "Tirkit", "Dha", "Dhinna", "Na",
            ],
        },
        "Rupak 7M (3+2+2 Khali on Sam)": {
            "matra": 7,
            "bols": ["Tin", "Tin", "Na", "Dhin", "Na", "Dhin", "Na"],
        },
        "Tivra 7M (3+2+2 Gurmat/Dhrupad)": {
            "matra": 7,
            "bols": ["Dha", "Dhin", "Ta", "Te", "Ke", "Ge", "Na"],
        },
        "Dadra 6M (3+3 Matra)": {
            "matra": 6,
            "bols": ["Dha", "Dhin", "Na", "Dha", "Tin", "Na"],
        },
        "Ardha Jhaptaal 5M (2+3 Matra)": {
            "matra": 5,
            "bols": ["Dhin", "Na", "Dhin", "Dhin", "Na"],
        },
        "Kaharwa Half 4M (2+2 Matra)": {
            "matra": 4,
            "bols": ["Dha", "Dhin", "Na", "Tin"],
        },
        "Tisra 3M (3 Matra)": {
            "matra": 3,
            "bols": ["Dha", "Dhin", "Na"],
        },
    },
    "dhol": {
        "Bhangra 16M (Chaal + Middle Tor)": {
            "matra": 16,
            "bols": [
                # 1–8: Bhangra Chaal (Dagga + Tilli interlocking)
                "Dha", "Tilli", "Dagga", "Ta", "Dha", "Ge", "Dagga", "Tilli",
                # 9–12: Middle of 16 — Dhol Tor Break!
                ["Dagga", "Ta"], "Ge", ["Dagga", "Tilli"], "Ta",
                # 13–16: Pickup Roll to Sam
                "Dha", "Ge", ["Dagga", "Ta"], "Na",
            ],
        },
        "Punjabi Kaherwa 8M": {
            "matra": 8,
            "bols": ["Dha", "Tilli", "Ge", "Ta", "Dagga", "Tilli", "Na", "Ge"],
        },
        "Jhumar 12M (Slow Swing)": {
            "matra": 12,
            "bols": [
                "Dha", None, "Ge", "Tilli", "Dagga", "Ta",
                "Dha", "Ge", "Tilli", "Ta", "Dagga", "Na",
            ],
        },
        "Dadra Folk 6M": {
            "matra": 6,
            "bols": ["Dha", "Tilli", "Na", "Dagga", "Ta", "Ge"],
        },
    },
    "drums": {
        "Studio 16M (Multi-Row + Mid Fill)": {
            "matra": 16,
            "bols": [
                # 1–8: Full Polyphonic Drum Kit (Kick+HiHat+Bass, Snare+Clap+HiHat)
                ["Kick", "HiHat", "Bass"], ["HiHat"], ["HiHat"], ["Kick", "HiHat"],
                ["Snare", "Clap", "HiHat"], ["HiHat"], ["Kick", "HiHat"], ["OpenHat"],
                # 9–12: Middle of 16 — Syncopated Bridge & Tom/Rim Variation!
                ["Kick", "OpenHat", "Bass"], ["Tom"], ["Kick", "HiHat"], ["Snare", "Rim"],
                # 13–16: Turnaround Fill
                ["Snare", "Clap", "HiHat"], ["Tom"], ["OpenHat", "Tom"], ["Kick", "Rim"],
            ],
        },
        "Desi Hip-Hop 16M (808 + BoomBap)": {
            "matra": 16,
            "bols": [
                ["Kick", "HiHat", "Bass"], ["HiHat"], ["HiHat"], ["Kick"],
                ["Snare", "Clap"], ["HiHat"], ["Kick", "Bass"], ["HiHat"],
                # Middle of 16 (9–12)
                ["Kick", "Bass"], ["Rim"], ["Kick", "OpenHat"], ["Tom"],
                ["Snare", "Clap"], ["HiHat"], ["Tom", "Rim"], ["Kick", "OpenHat"],
            ],
        },
        "Rock / Pop 8M Groove": {
            "matra": 8,
            "bols": [
                ["Kick", "HiHat", "Bass"], ["HiHat"], ["Snare", "HiHat"], ["HiHat"],
                ["Kick", "HiHat"], ["Kick", "HiHat"], ["Snare", "Clap", "OpenHat"], ["HiHat"],
            ],
        },
        "Waltz / Dadra 6M": {
            "matra": 6,
            "bols": [
                ["Kick", "HiHat", "Bass"], ["HiHat"], ["HiHat"],
                ["Snare", "HiHat"], ["HiHat"], ["OpenHat"],
            ],
        },
    },
    "dholki": {
        "Giddha 16M (With Mid Break)": {
            "matra": 16,
            "bols": [
                "Dha", "Ta", "Tin", "Ghe", "Ta", "Dha", "Ghe", "Tin",
                # Middle 9–12
                "Dha", "Ke", "Ta", "Ghe",
                # Turnaround 13–16
                "Dha", "Ta", "Ke", "Tin",
            ],
        },
        "Qawwali 8M Dholki": {
            "matra": 8,
            "bols": ["Dha", "Tin", "Ghe", "Ta", "Dha", "Tin", "Ghe", "Ke"],
        },
        "Dadra 6M Dholki": {
            "matra": 6,
            "bols": ["Dha", "Tin", "Ta", "Ghe", "Tin", "Ke"],
        },
    },
    "tanpura": {
        "4-String Pa-Sa1-Sa2-Ṣa (16M)": {
            "matra": 16,
            "bols": [
                "Pa", None, "Sa1", None, "Sa2", None, "Ṣa", None,
                "Pa", None, "Sa1", None, "Sa2", None, "Ṣa", None,
            ],
        },
        "4-String Continuous (8M)": {
            "matra": 8,
            "bols": ["Pa", "Sa1", "Sa2", "Ṣa", "Pa", "Sa1", "Sa2", "Ṣa"],
        },
        "Dadra 6-Matra 4-String": {
            "matra": 6,
            "bols": ["Pa", "Sa1", "Sa2", "Ṣa", "Sa1", "Sa2"],
        },
    },
    "harmonium": {
        "Pahadi Lehra 16M (Asthai + Antara)": {
            "matra": 16,
            "bols": [
                # 1–8: Asthai (Lower/Middle Keys + Chord on 1)
                ["Sa", "Pa"], "Re", "Ga", "Pa", "Ga", "Re", "Sa", "Re",
                # 9–12: Middle of 16 — Antara Climb to High Ṡa!
                ["Pa", "Ṡa"], "Dha", "Ni", "Ṡa",
                # 13–16: Descent to Sa
                "Ni", "Dha", "Pa", "Ga",
            ],
        },
        "Shabad Kirtan Chords 8M": {
            "matra": 8,
            "bols": [
                ["Sa", "Ga", "Pa"], None, "Ga", "Pa",
                ["Sa", "Ma", "Dha"], None, "Pa", "Ga",
            ],
        },
        "Dadra Lehra 6M": {
            "matra": 6,
            "bols": [["Sa", "Pa"], "Re", "Ga", "Pa", "Ga", "Re"],
        },
    },
    "casio": {
        "Piano Chords + Melody 16M": {
            "matra": 16,
            "bols": [
                ["Sa", "Ga", "Pa"], "Ga", "Pa", "Dha", ["Sa", "Ma", "Dha"], "Ma", "Ga", "Re",
                # Middle of 16 (9–12): High Octave Hook
                ["Pa", "Ni", "Ṡa"], "Ni", "Dha", "Pa",
                # 13–16: Cadence
                ["Sa", "Ga", "Pa"], "Ma", "Ga", "Re",
            ],
        },
        "80s Punjabi Synth 8M": {
            "matra": 8,
            "bols": ["Chord1", "Ga", "Pa", "Dha", "Chord2", "Pa", "Ga", "Re"],
        },
    },
    "sitar": {
        "Yaman Gat 16M (Baaj + Chikari)": {
            "matra": 16,
            "bols": [
                # 1–8: Jodi/Baaj Melody + Chikari accents
                ["Jodi", "Chikari"], "Re", "Ga", "Ma", ["Pa", "Chikari"], "Dha", "Ni", "Chikari",
                # 9–12: Middle of 16 — Fast Tans on Upper Strings
                "Dha", "Ni", "Chikari", "Ni",
                # 13–16: Turnaround to Sam
                "Dha", "Pa", "Ga", "Re",
            ],
        },
        "Malkauns Gat 12M": {
            "matra": 12,
            "bols": [
                ["Jodi", "Chikari"], "Ga", "Ma", "Dha", "Ni", "Chikari",
                "Dha", "Ma", "Ga", "Ma", "Ga", "Jodi",
            ],
        },
    },
    "guitar": {
        "6-String Fingerpick + Strum 16M": {
            "matra": 16,
            "bols": [
                # 1–8: Bass E2/A2 + Treble G3/B3/e4 picking + Chuck
                ["E2", "G3", "B3"], "D3", "G3", "Chuck", ["A2", "B3", "e4"], "D3", "G3", "B3",
                # 9–12: Middle of 16 — Full Chord Strums & High String Melody
                "Maj", "e4", "B3", "Chuck",
                # 13–16: Turnaround Arpeggio
                "Min", "D3", "G3", "B3",
            ],
        },
        "Unplugged Folk 8M": {
            "matra": 8,
            "bols": ["Maj", "Chuck", ["D3", "G3"], "B3", "Min", "Chuck", ["A2", "e4"], "G3"],
        },
    },
    "mandolin": {
        "Punjabi Folk Pluck 16M": {
            "matra": 16,
            "bols": [
                "Sa", "Ga", "Pa", "Dha", "Pa", "Ga", "Re", "Sa",
                # Middle of 16 (9–12): Tremolo + High Strings
                "Trem", "Ṡa", "Ni", "Dha",
                "Pa", "Ga", "Re", "Sa",
            ],
        },
        "Double-String Riff 8M": {
            "matra": 8,
            "bols": [["Sa", "Pa"], "Ga", "Pa", "Dha", "Trem", "Pa", "Ga", "Re"],
        },
    },
    "tumbi": {
        "Punjabi Tumbi Riff 16M": {
            "matra": 16,
            "bols": [
                "Sa", "Sa", "Pa", "Dha", "Pa", "Ga", "Re", "Sa",
                # Middle 9–12: High Tar Jump
                "Ṡa", "Dha", "Pa", "Dha",
                "Pa", "Ga", "Re", "Sa",
            ],
        },
        "Bhangra Tumbi 8M": {
            "matra": 8,
            "bols": ["Sa", "Pa", "Dha", "Pa", "Sa", "Ga", "Re", "Sa"],
        },
    },
    "bansuri": {
        "Pahadi Bansuri 16M": {
            "matra": 16,
            "bols": [
                "Sa", None, "Re", "Ga", "Pa", None, "Dha", "Pa",
                # Middle 9–12: High Register Alaap
                "Ṡa", None, "Ni", "Dha",
                "Pa", "Ma", "Ga", "Re",
            ],
        },
    },
    "sarangi": {
        "Sarangi Alaap 16M": {"matra": 16, "bols": ["Sa", None, "Re", "Ga", "Ma", None, "Ga", "Re",
                                                     "Pa", None, "Ma", "Ga", "Re", None, "Sa", None]},
    },
    "violin": {
        "Violin Melody 16M": {"matra": 16, "bols": ["Sa", "Re", "Ga", "Pa", "Dha", "Pa", "Ga", "Re",
                                                     "Ṡa", None, "Ni", "Dha", "Pa", "Ga", "Re", "Sa"]},
    },
    "algoze": {
        "Algoze Folk 8M": {"matra": 8, "bols": ["Sa", "Ga", "Pa", "Ga", "Ma", "Ga", "Re", "Sa"]},
    },
    "bass": {
        "Sub Bass Groove 16M": {
            "matra": 16,
            "bols": [
                "Sa", None, "Sa", None, "Pa", None, "Ma", None,
                # Middle 9–12
                "Dha", None, "Pa", None,
                "Ma", None, "Re", "Sa",
            ],
        },
    },
}

# Taal presets mapped to authentic Tabla multi-bol patterns & Matra cycles
TAAL_TO_TABLA_PRESET = {
    "Tisra (3M)":       "Tisra 3M (3 Matra)",
    "Kaharwa4 (4M)":    "Kaharwa Half 4M (2+2 Matra)",
    "ArdhaJhaptal (5M)":"Ardha Jhaptaal 5M (2+3 Matra)",
    "Dadra":            "Dadra 6M (3+3 Matra)",
    "Rupak":            "Rupak 7M (3+2+2 Khali on Sam)",
    "Tivra (7M)":       "Tivra 7M (3+2+2 Gurmat/Dhrupad)",
    "Keharwa":          "Keharwa 8M (4+4 Dha Ge Na Ti | Na Ke Dhin Na)",
    "Bhajani":          "Bhajani 8M (4+4 Kirtan/Bhajan)",
    "Matta (9M)":       "Matta Taal 9M (2+2+2+3 Matra)",
    "Jhaptaal":         "Jhaptaal 10M (2+3+2+3 Matra)",
    "Jhaptal":          "Jhaptaal 10M (2+3+2+3 Matra)",
    "Sultaal":          "Sultaal 10M (2+2+2+2+2 Gurmat/Dhrupad)",
    "Ektaal":           "Ektaal 12M (2+2+2+2+2+2 Classical)",
    "Chautaal":         "Chautaal 12M (2+2+2+2+2+2 Gurmat/Dhrupad)",
    "Deepchandi":       "Deepchandi 14M (3+4+3+4 Thumri/Kirtan)",
    "Dhamar":           "Dhamar 14M (5+2+3+4 Dhrupad)",
    "Teentaal":         "Teentaal 16M (4+4+4+4 Khali on 9)",
    "Punjabi":          "Punjabi / Addha 16M (4+4+4+4 Sitarkhani)",
    "Tilwada":          "Tilwada 16M (4+4+4+4 Vilambit)",
    "Laggi":            "Laggi 16M (Dhin Dhin Dha Dha)",
}

TAAL_PATTERNS_32 = {
    k: [1 if b else 0 for b in INST_PATTERNS["tabla"][v]["bols"]]
    for k, v in TAAL_TO_TABLA_PRESET.items()
    if k != "Jhaptal"
}

SONG_SECTIONS = ["Intro", "Verse 1", "Chorus", "Verse 2", "Bridge", "Chorus 2", "Outro"]

# Workspace Categories mapping tab titles → clean logical studio groups
# 2026-10-29: the step sequencer is hidden from the app (user's decision). Its code stays and is still
# built off-screen, because the toolbar, presets and Piano Roll read its widgets. True brings it back.
SHOW_SEQUENCER = False
SHOW_ADVANCED = True    # 2026-11-27: back (owner). Spatial Audio works; Text→Music / Voice Clone say honestly what to install
ARRANGE_TITLE = "🎚 ਅਰੇਂਜ"
LEHRA_TITLE = "🪘 ਲਹਿਰਾ"
VOICE_STUDIO_TITLE = "📖 ਆਵਾਜ਼ ਸਟੂਡੀਓ"

WORKSPACE_CATEGORIES = [
    ("home",    "🏠", ["🏠 ਮੁੱਖ"]),                   # 2026-11-15: ਪਹਿਲੀ ਸਕਰੀਨ (studio/home_panel.py)
    ("beat",    "🎚 ਅਰੇਂਜ · Piano Roll" if not SHOW_SEQUENCER else "🎹 Sequencer",
     ["🎚 ਅਰੇਂਜ", "🪘 ਲਹਿਰਾ", "🎹 Sequencer", "🎼 Piano Roll", "🧠 Brain", "🎛 Pro Suite", "⚙️ Pro Engine"]),
    ("stems",   "📥 Stems · Clone", ["📥 Stems", "🧬 Clone v2"]),
    ("rescue",  "🎙 Voice Rescue",  ["🎙 ਆਵਾਜ਼ ਬਚਾਓ", "🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ", "🎚 Restore"]),
    ("editor",  "✂️ Editor · Song", ["✂️ Editor", "🎸 ਗੀਤ ਸੰਦ", "🎤 Lyrics AI"] + (["⚡ Advanced"] if SHOW_ADVANCED else [])),
    ("media",   "🎬 Media · Video", ["🎞 Media Lab", "📖 ਆਵਾਜ਼ ਸਟੂਡੀਓ", "🎬 Cinema"]),
    ("virasat", "📓 Notebook",      ["📓 Notebook", "🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ", "🏛 Virasat"]),
    ("all",     "⊞ All",            None),
]

# Genre-specific multi-bol musical groove templates (each instrument gets its own distinct pattern & Bols!)
GENRE_PRESETS = {
    "Desi Beat": {
        "bpm": 96,
        "active": ["tabla", "tanpura", "harmonium", "guitar", "mandolin"],
        "track_presets": {
            "tabla":     "Keharwa 16M (Double-Cycle + Laggi Fill)",
            "tanpura":   "4-String Pa-Sa1-Sa2-Ṣa (16M)",
            "harmonium": "Pahadi Lehra 16M (Asthai + Antara)",
            "guitar":    "6-String Fingerpick + Strum 16M",
            "mandolin":  "Punjabi Folk Pluck 16M",
        },
        "scale": [0, 2, 3, 5, 7, 9, 10],
    },
    "Bhangra": {
        "bpm": 128,
        "active": ["dhol", "dholki", "tumbi", "harmonium", "bass"],
        "track_presets": {
            "dhol":      "Bhangra 16M (Chaal + Middle Tor)",
            "dholki":    "Giddha 16M (With Mid Break)",
            "tumbi":     "Punjabi Tumbi Riff 16M",
            "harmonium": "Pahadi Lehra 16M (Asthai + Antara)",
            "bass":      "Sub Bass Groove 16M",
        },
        "scale": [0, 2, 4, 7, 9],
    },
    "Classical": {
        "bpm": 86,
        "active": ["tabla", "tanpura", "sitar", "harmonium", "bansuri"],
        "track_presets": {
            "tabla":     "Teentaal 16M (4+4+4+4 Khali on 9)",
            "tanpura":   "4-String Pa-Sa1-Sa2-Ṣa (16M)",
            "sitar":     "Yaman Gat 16M (Baaj + Chikari)",
            "harmonium": "Shabad Kirtan Chords 8M",
            "bansuri":   "Pahadi Bansuri 16M",
        },
        "scale": [0, 2, 4, 6, 7, 9, 11],
    },
    "Sufi": {
        "bpm": 90,
        "active": ["tabla", "dholki", "tanpura", "harmonium", "guitar"],
        "track_presets": {
            "tabla":     "Keharwa 16M (Double-Cycle + Laggi Fill)",
            "dholki":    "Qawwali 8M Dholki",
            "tanpura":   "4-String Pa-Sa1-Sa2-Ṣa (16M)",
            "harmonium": "Pahadi Lehra 16M (Asthai + Antara)",
            "guitar":    "6-String Fingerpick + Strum 16M",
        },
        "scale": [0, 1, 3, 5, 7, 8, 10],
    },
    "Punjabi Folk": {
        "bpm": 108,
        "active": ["dhol", "tabla", "harmonium", "mandolin", "guitar"],
        "track_presets": {
            "dhol":      "Punjabi Kaherwa 8M",
            "tabla":     "Laggi 16M (Dhin Dhin Dha Dha)",
            "harmonium": "Pahadi Lehra 16M (Asthai + Antara)",
            "mandolin":  "Punjabi Folk Pluck 16M",
            "guitar":    "Unplugged Folk 8M",
        },
        "scale": [0, 2, 3, 5, 7, 9, 10],
    },
    "Hip Hop": {
        "bpm": 92,
        "active": ["drums", "tabla", "casio", "guitar", "bass"],
        "track_presets": {
            "drums":  "Desi Hip-Hop 16M (808 + BoomBap)",
            "tabla":  "Keharwa 16M (Double-Cycle + Laggi Fill)",
            "casio":  "Piano Chords + Melody 16M",
            "guitar": "6-String Fingerpick + Strum 16M",
            "bass":   "Sub Bass Groove 16M",
        },
        "scale": [0, 3, 5, 7, 10],
    },
    "Trap": {
        "bpm": 132,
        "active": ["drums", "sitar", "casio", "mandolin", "bass"],
        "track_presets": {
            "drums":    "Desi Hip-Hop 16M (808 + BoomBap)",
            "sitar":    "Yaman Gat 16M (Baaj + Chikari)",
            "casio":    "Piano Chords + Melody 16M",
            "mandolin": "Punjabi Folk Pluck 16M",
            "bass":     "Sub Bass Groove 16M",
        },
        "scale": [0, 1, 4, 5, 7, 8, 11],
    },
    "Lo-Fi": {
        "bpm": 78,
        "active": ["drums", "tabla", "tanpura", "guitar", "casio"],
        "track_presets": {
            "drums":   "Studio 16M (Multi-Row + Mid Fill)",
            "tabla":   "Keharwa 8M (4+4 Dha Ge Na Ti | Na Ke Dhin Na)",
            "tanpura": "4-String Pa-Sa1-Sa2-Ṣa (16M)",
            "guitar":  "6-String Fingerpick + Strum 16M",
            "casio":   "Piano Chords + Melody 16M",
        },
        "scale": [0, 2, 4, 7, 9],
    },
    "Jazz": {
        "bpm": 104,
        "active": ["drums", "guitar", "casio", "mandolin", "bass"],
        "track_presets": {
            "drums":    "Studio 16M (Multi-Row + Mid Fill)",
            "guitar":   "6-String Fingerpick + Strum 16M",
            "casio":    "Piano Chords + Melody 16M",
            "mandolin": "Punjabi Folk Pluck 16M",
            "bass":     "Sub Bass Groove 16M",
        },
        "scale": [0, 2, 4, 5, 7, 9, 10],
    },
}

SHORT_BOL_LABELS = {
    "Dagga": "Dag",
    "Tilli": "Til",
    "Dage":  "Dge",
    "Dina":  "Din",
    "Dhinna": "Dhn",
    "Tirkit": "Trk",
    "Chikari": "Chk",
    "Kharaj": "Khr",
    "Jodi":  "Jod",
    "Dhin":  "Dhi",
    "Chord1": "Ch1",
    "Chord2": "Ch2",
    "Chuck": "Chk",
    "OpenHat": "OpH",
    "HiHat": "HiH",
    "Snare": "Snr",
    "Kick":  "Kck",
    "Trem":  "Trm",
    "Drone": "Drn",
    "Sa_low": "Ṣa",
}


class AIWorker(QThread):
    done = Signal(str)
    def __init__(self, fn, *args):
        super().__init__(); self.fn = fn; self.args = args
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
    def run(self):
        try: self.done.emit(self.fn(*self.args))
        except Exception as e: self.done.emit(f"⚠️ {e}")


class StepBtn(QPushButton):
    """Single Multi-Bol / Swar step pad in the Channel Rack."""
    def __init__(self, step_idx=0, color="#ff3366", default_bol="Dha", on_step_action=None):
        super().__init__()
        self.step_idx = step_idx
        self.color = color
        self.default_bol = default_bol
        self.bol = None
        self.is_cur = False
        self.row_enabled = True
        self.in_matra = True
        self._on_step_action = on_step_action
        self.setFixedSize(21, 24)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.toggled.connect(self._style)
        self.clicked.connect(self._handle_click)
        self._style()

    def _short_label(self):
        if not self.isChecked() or not self.bol:
            return ""
        if isinstance(self.bol, (list, tuple)):
            parts = [SHORT_BOL_LABELS.get(str(x), str(x)[:2]) for x in self.bol if x]
            return "+".join(parts[:2])
        return SHORT_BOL_LABELS.get(self.bol, str(self.bol)[:3])

    def set_bol(self, bol, checked=None):
        self.bol = bol
        if checked is not None:
            self.blockSignals(True)
            self.setChecked(bool(checked))
            self.blockSignals(False)
        self._style()

    def _handle_click(self, checked):
        if self._on_step_action:
            self._on_step_action(self.step_idx, checked, False)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.RightButton:
            if self._on_step_action:
                self._on_step_action(self.step_idx, self.isChecked(), True)
            ev.accept()
            return
        super().mousePressEvent(ev)

    def set_row_enabled(self, enabled):
        self.row_enabled = bool(enabled)
        self._style()

    def set_in_matra(self, inside):
        if self.in_matra != bool(inside):
            self.in_matra = bool(inside)
            self._style()

    def _style(self, *_):
        lbl = self._short_label()
        self.setText(lbl)
        if self.isChecked() and self.bol:
            self.setToolTip(f"Step {self.step_idx + 1}: Bol/Swar = {self.bol}\nLeft-click: Toggle/Paint | Right-click: Pick Bol")
        else:
            self.setToolTip(f"Step {self.step_idx + 1} (Empty)\nLeft-click: Paint active Bol | Right-click: Pick Bol")

        if not self.in_matra:
            self.setStyleSheet(
                "background:#0c0d14;color:#3a3e54;border:1px dashed #181b28;"
                "border-radius:3px;min-height:0px;padding:0px;font-size:8px;"
            )
            return

        beat_idx = self.step_idx // 4
        is_downbeat = (self.step_idx % 4 == 0)
        base_bg = "#21253a" if (beat_idx % 2 == 0) else "#171a29"
        border_col = "#363c5c" if is_downbeat else "#1e2235"

        if self.is_cur:
            if self.isChecked():
                self.setStyleSheet(
                    f"background:{self.color};color:#050811;font-size:8px;font-weight:bold;"
                    f"border:2px solid #ffffff;border-radius:3px;min-height:0px;padding:0px;"
                )
            else:
                self.setStyleSheet(
                    "background:#3a4060;color:#ffffff;font-size:8px;"
                    "border:2px solid #ffffff;border-radius:3px;min-height:0px;padding:0px;"
                )
        elif self.isChecked():
            if self.row_enabled:
                self.setStyleSheet(
                    f"background:{self.color};color:#060913;font-size:8px;font-weight:bold;"
                    f"border:1px solid #ffffff55;border-radius:3px;min-height:0px;padding:0px;"
                )
            else:
                self.setStyleSheet(
                    f"background:#252838;color:{self.color};font-size:8px;font-weight:bold;"
                    f"border:1px solid {self.color};border-radius:3px;min-height:0px;padding:0px;"
                )
        else:
            self.setStyleSheet(
                f"background:{base_bg};color:#6c7296;font-size:8px;"
                f"border:1px solid {border_col};border-radius:3px;min-height:0px;padding:0px;"
            )

    def set_cur(self, v):
        if self.is_cur != v:
            self.is_cur = v
            self._style()


class StepHeaderRow(QWidget):
    """Top ruler aligned with the Channel Strip controls and 32 Multi-Bol steps."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(24)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(3)

        # Left column headers matching InstRow controls width (456px total)
        cols = [
            ("SAJ / TRACK", 106),
            ("PATTERN (ਵੱਖਰਾ ਪੈਟਰਨ)", 108),
            ("BOL / SWAR", 72),
            ("MATRA", 52),
            ("LAYA", 28),
            ("MIX / DEL", 80),
        ]
        for text, w in cols:
            lb = QLabel(text)
            lb.setFixedWidth(w)
            lb.setStyleSheet("color:#7c82a8;font-size:9px;font-weight:bold;letter-spacing:0.5px;")
            layout.addWidget(lb)

        sr = QHBoxLayout()
        sr.setSpacing(1)
        self.step_lbls = []
        self._cur_step = -1
        for i in range(32):
            if i % 4 == 0 and i > 0:
                sr.addSpacing(3)
            lb = QLabel(str((i // 4) + 1) if i % 4 == 0 else "·")
            lb.setFixedSize(21, 18)
            lb.setAlignment(Qt.AlignCenter)
            is_bar_start = (i % 16 == 0)
            is_beat_start = (i % 4 == 0)
            col = "#ff3366" if is_bar_start else ("#ffcc00" if is_beat_start else "#4c5170")
            lb.setStyleSheet(f"color:{col};font-size:10px;font-weight:{'bold' if is_beat_start else 'normal'};")
            sr.addWidget(lb)
            self.step_lbls.append((lb, col, is_beat_start))
        sr.addStretch()
        layout.addLayout(sr)

    def set_cur(self, step):
        if step == self._cur_step:
            return
        if 0 <= self._cur_step < len(self.step_lbls):
            lb, col, is_beat = self.step_lbls[self._cur_step]
            lb.setStyleSheet(f"color:{col};font-size:10px;font-weight:{'bold' if is_beat else 'normal'};background:transparent;")
        self._cur_step = step
        if 0 <= step < len(self.step_lbls):
            lb, _, _ = self.step_lbls[step]
            lb.setStyleSheet("background:#ff3366;color:#ffffff;font-size:10px;font-weight:bold;border-radius:3px;")


class InstRow(QWidget):
    """
    Multi-Bol, Per-Track Pattern, Per-Track Matra & Laya DAW Channel Strip + 32-Step Grid.
    Supports:
      • Independent Pattern Preset per instrument (e.g. Laggi, Keharwa, Teentaal, Dadra, Rupak, 4-String Pa-Sa-Sa-Ṣa)
      • Active Bol / Swar Brush per instrument (Dha, Dhin, Na, Dagga, Pa, Sa1, Sa2, Maj, Kick, etc.)
      • Independent Matra Cycle Length (8, 12, 14, 16, 20, 24, 32 steps)
      • Independent Laya Multiplier (½x, 1x, 2x)
      • Delete Track (✕) button
    """
    MATRA_OPTIONS = [
        ("4M", 4),
        ("6M (Dadra)", 6),
        ("7M (Rupak)", 7),
        ("8M (Keharwa)", 8),
        ("10M (Jhaptal)", 10),
        ("12M (Ektaal)", 12),
        ("14M", 14),
        ("16M (Keharwa16/Teentaal)", 16),
        ("20M", 20),
        ("24M", 24),
        ("32M (2-Bar)", 32),
    ]

    def __init__(self, inst, on_play, on_vol, on_toggle, on_mute_solo=None, on_delete=None, on_changed=None):
        super().__init__()
        self.inst = inst
        self.steps = []
        self._cur_step = -1
        self.muted = False
        self.soloed = False
        self.matra_steps = int(inst.get("matra", 16))
        self.laya_mult = float(inst.get("laya", 1.0))
        self.bols_list = list(inst.get("bols") or ["Hit"])
        self._on_play = on_play
        self._on_toggle = on_toggle
        self._on_mute_solo = on_mute_solo
        self._on_delete = on_delete
        self._on_changed = on_changed
        col = inst["color"]

        self.setFixedHeight(34)
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 2, 4, 2)
        row.setSpacing(3)

        # 1. Active Checkbox (16px)
        self.cb = QCheckBox()
        self.cb.setFixedWidth(16)
        self.cb.setChecked(inst.get("active", True))
        self.cb.setToolTip("Track On/Off (ਸਾਜ਼ ਚਾਲੂ/ਬੰਦ)")
        self.cb.toggled.connect(self._handle_cb)
        row.addWidget(self.cb)

        # 2. Instrument Name & Color Pill (88px)
        pb = QPushButton(f"▶ {inst['name']}")
        pb.setFixedSize(88, 24)
        pb.setCursor(Qt.PointingHandCursor)
        punj = inst.get("punjabi", inst["name"])
        pb.setToolTip(f"{inst['name']} ({punj}) — Click to audition active Bol/Swar")
        pb.setStyleSheet(
            f"background:#161926;border:1px solid {col};border-left:4px solid {col};"
            f"border-radius:4px;color:{col};font-weight:bold;font-size:10px;text-align:left;padding:0 4px;min-height:0px;"
        )
        pb.clicked.connect(lambda: self._on_play(inst["id"], self.current_bol()))
        row.addWidget(pb)

        # 3. Per-Instrument Pattern Selector (108px)
        self.pat_cb = QComboBox()
        self.pat_cb.setFixedSize(108, 22)
        self.pat_cb.setToolTip("ਇਸ ਸਾਜ਼ ਦਾ ਵੱਖਰਾ ਪੈਟਰਨ ਚੁਣੋ (Per-Track Pattern)")
        self.pat_cb.setStyleSheet("font-size:10px;padding:1px 4px;min-height:0px;")
        inst_pats = list(INST_PATTERNS.get(inst["id"], {}).keys())
        self.pat_cb.addItems(inst_pats + ["Custom"])
        self.pat_cb.currentTextChanged.connect(self._on_pattern_preset_selected)
        row.addWidget(self.pat_cb)

        # 4. Active Bol / Swar Brush Selector (72px)
        self.bol_cb = QComboBox()
        self.bol_cb.setFixedSize(72, 22)
        self.bol_cb.setToolTip("ਬੋਲ / ਸੁਰ ਚੁਣੋ — ਕਿਸੇ ਵੀ step ਤੇ click ਕਰਕੇ ਇਹੀ ਬੋਲ ਲਗਾਓ")
        self.bol_cb.setStyleSheet(f"font-size:10px;color:{col};font-weight:bold;padding:1px 4px;min-height:0px;")
        self.bol_cb.addItems(self.bols_list)
        self.bol_cb.currentTextChanged.connect(lambda b: self._on_play(inst["id"], b) if not getattr(self, "_silent_ui", False) else None)
        row.addWidget(self.bol_cb)

        # 5. Per-Track Matra / Cycle Length Selector (52px)
        self.matra_cb = QComboBox()
        self.matra_cb.setFixedSize(52, 22)
        self.matra_cb.setToolTip("ਮਾਤਰਾ ਚੱਕਰ (Steps in cycle: 8=4M, 12=6M Dadra, 14=7M Rupak, 16=8M, 20=10M Jhaptal, 32=16M)")
        self.matra_cb.setStyleSheet("font-size:10px;padding:1px 3px;min-height:0px;")
        for label, steps_val in self.MATRA_OPTIONS:
            self.matra_cb.addItem(f"{steps_val}s", steps_val)
        idx_m = next((i for i, (_, sv) in enumerate(self.MATRA_OPTIONS) if sv == self.matra_steps), 3)
        self.matra_cb.setCurrentIndex(idx_m)
        self.matra_cb.currentIndexChanged.connect(self._on_matra_changed)
        row.addWidget(self.matra_cb)

        # 6. Per-Track Laya Button (28px: cycles 1x → 2x → ½x)
        self.laya_btn = QPushButton("1x")
        self.laya_btn.setFixedSize(28, 22)
        self.laya_btn.setToolTip("ਇਸ ਸਾਜ਼ ਦੀ ਲਯ (Speed): 1x (Barabar), 2x (Dugun), ½x (Thah)")
        self.laya_btn.setStyleSheet("font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;color:#d499ff;")
        self.laya_btn.clicked.connect(self._cycle_laya)
        row.addWidget(self.laya_btn)

        # 7. Mute (M) & Solo (S) (18px each)
        self.m_btn = QPushButton("M")
        self.m_btn.setFixedSize(18, 22)
        self.m_btn.setCheckable(True)
        self.m_btn.setToolTip("Mute track")
        self.m_btn.setStyleSheet("font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;")
        self.m_btn.toggled.connect(self._handle_mute)
        row.addWidget(self.m_btn)

        self.s_btn = QPushButton("S")
        self.s_btn.setFixedSize(18, 22)
        self.s_btn.setCheckable(True)
        self.s_btn.setToolTip("Solo track")
        self.s_btn.setStyleSheet("font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;")
        self.s_btn.toggled.connect(self._handle_solo)
        row.addWidget(self.s_btn)

        # 8. Volume Slider (38px) + hidden compatibility meter
        self.vs = QSlider(Qt.Horizontal)
        self.vs.setRange(0, 100)
        self.vs.setValue(inst["vol"])
        self.vs.setFixedWidth(38)
        self.vs.setToolTip(f"Volume: {inst['vol']}%")
        self.vs.setStyleSheet(f"QSlider::sub-page:horizontal{{background:{col};border-radius:2px;}}")
        self.vs.valueChanged.connect(lambda v: (self.vs.setToolTip(f"Volume: {v}%"), on_vol(inst["id"], v)))
        row.addWidget(self.vs)

        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setValue(0)
        self.meter.setVisible(False)

        # 9. Delete Instrument Button (✕) (18px)
        self.del_btn = QPushButton("✕")
        self.del_btn.setFixedSize(18, 22)
        self.del_btn.setToolTip(f"Delete {inst['name']} track (ਸਾਜ਼ ਹਟਾਓ)")
        self.del_btn.setStyleSheet(
            "QPushButton{background:#181a28;color:#7c82a8;font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;}"
            "QPushButton:hover{background:#ff3366;color:#ffffff;border-color:#ff3366;}"
        )
        self.del_btn.clicked.connect(lambda: self._on_delete(inst["id"]) if self._on_delete else None)
        row.addWidget(self.del_btn)

        # 10. 32 Multi-Bol Step Pads grouped in 4-step beats
        sr = QHBoxLayout()
        sr.setSpacing(1)
        default_bol = self.bols_list[0]
        for i in range(32):
            if i % 4 == 0 and i > 0:
                sr.addSpacing(3)
            b = StepBtn(i, col, default_bol=default_bol, on_step_action=self._handle_step_action)
            b.set_row_enabled(inst.get("active", True))
            b.set_in_matra(i < self.matra_steps)
            sr.addWidget(b)
            self.steps.append(b)
        sr.addStretch()
        row.addLayout(sr)

    def current_bol(self):
        return self.bol_cb.currentText() or self.bols_list[0]

    def _handle_step_action(self, step_idx, checked, is_right_click):
        if step_idx >= len(self.steps):
            return
        btn = self.steps[step_idx]
        # Auto-expand matra cycle if user clicks a step outside current matra
        if step_idx >= self.matra_steps:
            self.set_matra_steps(32)
        self._auto_enable_on_step()

        if is_right_click:
            from PySide6.QtWidgets import QMenu
            from PySide6.QtGui import QCursor
            menu = QMenu(self)
            menu.setStyleSheet("QMenu{background:#151826;color:#e4e6f2;border:1px solid #353b58;font-size:11px;} QMenu::item:selected{background:#ff3366;color:#fff;}")
            for bol_opt in self.bols_list:
                act = menu.addAction(f"🎵 {bol_opt}")
                act.triggered.connect(lambda _, bo=bol_opt: self._assign_step_bol(step_idx, bo))
            menu.addSeparator()
            clr = menu.addAction("🗑 Clear Step")
            clr.triggered.connect(lambda: self._clear_step(step_idx))
            menu.exec(QCursor.pos())
            return

        sel_bol = self.current_bol()
        if checked:
            btn.set_bol(sel_bol, checked=True)
            self._on_play(self.inst["id"], sel_bol)
        else:
            # If step was already ON with a different Bol than current brush, paint the new Bol instead of turning off!
            if btn.bol and btn.bol != sel_bol:
                btn.set_bol(sel_bol, checked=True)
                self._on_play(self.inst["id"], sel_bol)
            else:
                btn.set_bol(None, checked=False)

        self._set_custom_pattern_label()
        if self._on_changed:
            self._on_changed()

    def _assign_step_bol(self, step_idx, bol_opt):
        btn = self.steps[step_idx]
        btn.set_bol(bol_opt, checked=True)
        self._silent_ui = True
        self.bol_cb.setCurrentText(bol_opt)
        self._silent_ui = False
        self._on_play(self.inst["id"], bol_opt)
        self._set_custom_pattern_label()
        if self._on_changed:
            self._on_changed()

    def _clear_step(self, step_idx):
        btn = self.steps[step_idx]
        btn.set_bol(None, checked=False)
        self._set_custom_pattern_label()
        if self._on_changed:
            self._on_changed()

    def _set_custom_pattern_label(self):
        self.pat_cb.blockSignals(True)
        self.pat_cb.setCurrentText("Custom")
        self.pat_cb.blockSignals(False)

    def _on_pattern_preset_selected(self, pat_name):
        if pat_name == "Custom":
            return
        preset = INST_PATTERNS.get(self.inst["id"], {}).get(pat_name)
        if not preset:
            return
        self.apply_bol_pattern(preset["bols"], matra=preset.get("matra", 16), preset_name=pat_name)
        self._auto_enable_on_step()
        if self._on_changed:
            self._on_changed()

    def apply_bol_pattern(self, bol_seq, matra=None, preset_name=None):
        if matra is not None:
            self.set_matra_steps(matra, notify=False)
        for i, b in enumerate(self.steps):
            val = bol_seq[i % len(bol_seq)] if (bol_seq and i < self.matra_steps) else None
            b.set_bol(val if val else None, checked=bool(val))
        if preset_name:
            self.pat_cb.blockSignals(True)
            self.pat_cb.setCurrentText(preset_name)
            self.pat_cb.blockSignals(False)

    def _on_matra_changed(self, idx):
        steps_val = self.matra_cb.itemData(idx)
        if steps_val:
            self.set_matra_steps(int(steps_val), notify=True)

    def set_matra_steps(self, steps_val, notify=True):
        self.matra_steps = max(4, min(32, int(steps_val)))
        self.inst["matra"] = self.matra_steps
        self.matra_cb.blockSignals(True)
        for i in range(self.matra_cb.count()):
            if self.matra_cb.itemData(i) == self.matra_steps:
                self.matra_cb.setCurrentIndex(i)
                break
        self.matra_cb.blockSignals(False)
        for i, b in enumerate(self.steps):
            b.set_in_matra(i < self.matra_steps)
        if notify and self._on_changed:
            self._on_changed()

    def _cycle_laya(self):
        order = [(1.0, "1x", "#d499ff"), (2.0, "2x", "#ff8800"), (0.5, "½x", "#00aaff")]
        cur_idx = next((i for i, (v, _, _) in enumerate(order) if abs(v - self.laya_mult) < 0.1), 0)
        nxt_val, nxt_lbl, nxt_col = order[(cur_idx + 1) % len(order)]
        self.laya_mult = nxt_val
        self.inst["laya"] = nxt_val
        self.laya_btn.setText(nxt_lbl)
        self.laya_btn.setStyleSheet(f"font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;color:{nxt_col};")
        if self._on_changed:
            self._on_changed()

    def _auto_enable_on_step(self):
        if not self.cb.isChecked():
            self.cb.setChecked(True)
        if self.m_btn.isChecked():
            self.m_btn.setChecked(False)

    def _handle_cb(self, v):
        self._on_toggle(self.inst["id"], v)
        self._refresh_enabled_visual()
        if self._on_changed:
            self._on_changed()

    def _handle_mute(self, m):
        self.muted = m
        self.m_btn.setStyleSheet(
            "background:#ff3366;color:#fff;font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;"
            if m else "font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;"
        )
        self._refresh_enabled_visual()
        if self._on_mute_solo:
            self._on_mute_solo()

    def _handle_solo(self, s):
        self.soloed = s
        self.s_btn.setStyleSheet(
            "background:#ffcc00;color:#000;font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;"
            if s else "font-size:9px;font-weight:bold;padding:0;min-height:0px;border-radius:3px;"
        )
        if self._on_mute_solo:
            self._on_mute_solo()

    def _refresh_enabled_visual(self, solo_active=False):
        eff = self.cb.isChecked() and (not self.muted) and (not solo_active or self.soloed)
        for b in self.steps:
            b.set_row_enabled(eff)

    def get_pattern(self):
        return [1 if b.isChecked() else 0 for b in self.steps[:self.matra_steps]]

    def get_bols(self):
        return [b.bol if b.isChecked() else None for b in self.steps[:self.matra_steps]]

    def set_pattern(self, pat, bols=None):
        default_bol = self.bols_list[0]
        for i, b in enumerate(self.steps):
            is_on = bool(pat[i]) if i < len(pat) else False
            if is_on:
                if bols and i < len(bols) and bols[i]:
                    bol_val = bols[i]
                elif b.bol:
                    bol_val = b.bol
                else:
                    bol_val = self.bols_list[(i // 2) % len(self.bols_list)] if len(self.bols_list) > 1 else default_bol
                b.set_bol(bol_val, checked=True)
            else:
                b.set_bol(None, checked=False)

    def set_cur(self, step):
        if step == self._cur_step:
            return
        if 0 <= self._cur_step < len(self.steps):
            self.steps[self._cur_step].set_cur(False)
        self._cur_step = step
        if 0 <= step < len(self.steps):
            self.steps[step].set_cur(True)

    def set_active(self, v):
        self.cb.blockSignals(True)
        self.cb.setChecked(bool(v))
        self.cb.blockSignals(False)
        self._on_toggle(self.inst["id"], bool(v))
        self._refresh_enabled_visual()

    def set_vol(self, v):
        self.vs.setValue(int(v))


class MatrixPadBtn(QPushButton):
    """Single cell in the Multi-Row Bol / Drum Piece / String / Key Matrix."""
    def __init__(self, bol_id, short_txt, step_idx, color, on_toggle_cell):
        super().__init__()
        self.bol_id = bol_id
        self.short_txt = short_txt
        self.step_idx = step_idx
        self.color = color
        self._on_toggle_cell = on_toggle_cell
        self.in_matra = True
        self.is_cur = False
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(25)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.clicked.connect(self._clicked)
        self._style()

    def _clicked(self, checked):
        self._style()
        if self._on_toggle_cell:
            self._on_toggle_cell(self.bol_id, self.step_idx, checked)

    def set_active_silent(self, checked):
        self.blockSignals(True)
        self.setChecked(bool(checked))
        self.blockSignals(False)
        self._style()

    def set_in_matra(self, inside):
        if self.in_matra != bool(inside):
            self.in_matra = bool(inside)
            self._style()

    def set_cur(self, cur):
        if self.is_cur != bool(cur):
            self.is_cur = bool(cur)
            self._style()

    def _style(self):
        if not self.in_matra:
            self.setText("")
            self.setStyleSheet(
                "background:#0b0d14;color:#2e3246;border:1px dashed #171a28;"
                "border-radius:4px;min-height:0px;padding:0px;font-size:9px;"
            )
            return

        is_checked = self.isChecked()
        self.setText(self.short_txt if is_checked else "·")
        # Highlight Matras 9..12 (indices 8..11) as the "Middle of 16" variation zone
        in_middle_zone = (8 <= (self.step_idx % 16) <= 11)
        in_turnaround = (12 <= (self.step_idx % 16) <= 15)
        is_vibhag_start = ((self.step_idx % 4) == 0)

        if self.is_cur:
            if is_checked:
                self.setStyleSheet(
                    f"background:{self.color};color:#050811;font-size:10px;font-weight:bold;"
                    f"border:2px solid #ffffff;border-radius:4px;min-height:0px;padding:0px;"
                )
            else:
                self.setStyleSheet(
                    "background:#353c5c;color:#ffffff;font-size:10px;font-weight:bold;"
                    "border:2px solid #ffffff;border-radius:4px;min-height:0px;padding:0px;"
                )
            return

        if is_checked:
            self.setStyleSheet(
                f"background:{self.color};color:#060913;font-size:10px;font-weight:bold;"
                f"border:1px solid #ffffff66;border-radius:4px;min-height:0px;padding:0px;"
            )
        else:
            if in_middle_zone:
                bg = "#231e30" if is_vibhag_start else "#1b1726"
                bdr = "#4d3866" if is_vibhag_start else "#2e2440"
                fg = "#7b6898"
            elif in_turnaround:
                bg = "#1d2432" if is_vibhag_start else "#161c28"
                bdr = "#354868" if is_vibhag_start else "#233046"
                fg = "#687c9e"
            else:
                bg = "#1e2236" if is_vibhag_start else "#151827"
                bdr = "#363d60" if is_vibhag_start else "#22263c"
                fg = "#5c6285"
            self.setStyleSheet(
                f"background:{bg};color:{fg};font-size:10px;"
                f"border:1px solid {bdr};border-radius:4px;min-height:0px;padding:0px;"
            )


class MultiRowInstrumentMatrix(QFrame):
    """
    Professional Multi-Row Bol / Drum Piece / String / Key Matrix Editor:
      • Drum Kit → 8 rows (Kick, Snare, HiHat, OpenHat, Clap, Tom, Rim, Bass)
      • Tabla    → 10 Bol rows (Dha, Dhin, Ge, Na, Ti, Nak, Dhinna, Te, Tin, Tirkit)
      • Dhol     → 6 Bol rows (Dha, Dagga, Ge, Tilli, Ta, Na)
      • Dholki   → 5 Bol rows (Dha, Ghe, Ta, Tin, Ke)
      • Tanpura  → 4 Physical String rows (String 1: Pa, String 2: Sa1, String 3: Sa2, String 4: Ṣa)
      • Guitar   → 6 Physical String rows (e4, B3, G3, D3, A2, E2) + Strum rows (Maj, Min, Chuck)
      • Sitar    → 9 String & Swar rows (Chikari, Ni, Dha, Pa, Ma, Ga, Re, Jodi, Kharaj)
      • Harmonium / Piano / Mandolin / Tumbi / Bansuri → Key & Swar rows (Ṡa, Ni, Dha, Pa, Ma, Ga, Re, Sa, Chord)
    Supports 4, 6, 7, 8, 10, 12, 16, and 32 Matra cycles, with clear visualization of:
      • Matra 1–8   (Main Theka / Asthai)
      • Matra 9–12  (Middle-of-16 Variation / Khali / Prakar / Fill)
      • Matra 13–16 (Mukhra / Tihai Turnaround)
    """
    MATRA_QUICK = [4, 6, 7, 8, 10, 12, 16]

    def __init__(self, studio):
        super().__init__()
        self.studio = studio
        self.selected_iid = "tabla"
        self.solo_selected_mode = True   # Default True: selecting Tabla plays ONLY Tabla cleanly!
        self._cur_step = -1
        self._inst_pill_btns = {}
        self._inst_power_btns = {}
        self._matra_btns = {}
        self._matra_hdr_lbls = []
        self._matra_bol_lbls = []
        self._pad_cells = {}  # (bol_id, col_idx) -> MatrixPadBtn
        self._row_defs = []

        self.setStyleSheet("QFrame#multiMatrixFrame{background:#0f111a;border:1px solid #24283e;border-radius:7px;}")
        self.setObjectName("multiMatrixFrame")

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(5)

        # ── 1. Top Saaj Selector & Play Mode Strip ─────────────────
        saaj_bar = QFrame()
        saaj_bar.setStyleSheet("QFrame{background:#141826;border:1px solid #262b44;border-radius:6px;}")
        sb_v = QVBoxLayout(saaj_bar)
        sb_v.setContentsMargins(8, 5, 8, 5)
        sb_v.setSpacing(4)

        top_mode_row = QHBoxLayout()
        top_mode_row.setSpacing(6)
        title_lb = QLabel("🎼 <b style='color:#ffcc00;'>SAAJ MULTI-ROW MATRIX</b> "
                          "<span style='color:#8b90b8;font-size:10px;'>(ਹਰ ਸਾਜ਼ ਦੇ ਵੱਖਰੇ ਬੋਲ / ਤਾਰਾਂ / ਡਰੱਮ ਪੀਸ ਅਤੇ 4, 6, 8, 12, 16 ਮਾਤਰਾ)</span>")
        title_lb.setTextFormat(Qt.RichText)
        top_mode_row.addWidget(title_lb)
        top_mode_row.addStretch()

        # Solo Selected Saaj vs Ensemble Mix mode
        self.solo_mode_btn = QPushButton("🎯 Solo Selected Saaj (ਇੱਕਲਾ ਸਾਜ਼ ਸੁਣੋ: ON)")
        self.solo_mode_btn.setCheckable(True)
        self.solo_mode_btn.setChecked(True)
        self.solo_mode_btn.setCursor(Qt.PointingHandCursor)
        self.solo_mode_btn.setToolTip(
            "ON: ਜਿਹੜਾ ਸਾਜ਼ ਚੁਣੋਗੇ ਸਿਰਫ਼ ਉਹੀ ਵੱਜੇਗਾ (ਕੋਈ ਹੋਰ ਸਾਜ਼ ਵਿੱਚ ਮਿਕਸ ਨਹੀਂ ਹੋਵੇਗਾ)\n"
            "OFF: ਸਾਰੇ ਚਾਲੂ (●) ਸਾਜ਼ ਇਕੱਠੇ ਵੱਜਣਗੇ (Ensemble Mode)"
        )
        self.solo_mode_btn.toggled.connect(self._on_solo_mode_toggled)
        self._style_solo_mode_btn()
        top_mode_row.addWidget(self.solo_mode_btn)

        # Switch between Multi-Row Matrix View and All-Saaj Rack View
        self.view_rack_btn = QPushButton("📋 All 12 Saaj Rack View")
        self.view_rack_btn.setCursor(Qt.PointingHandCursor)
        self.view_rack_btn.setToolTip("ਸਾਰੇ 12 ਸਾਜ਼ਾਂ ਦੀ ਇਕੱਠੀ ਲਿਸਟ ਵੇਖੋ ਜਾਂ ਵਾਪਸ Multi-Row Bol Matrix ਤੇ ਆਓ")
        self.view_rack_btn.setStyleSheet(
            "background:#1c2035;color:#00aaff;border:1px solid #00aaff;border-radius:4px;"
            "font-size:10px;font-weight:bold;padding:3px 9px;min-height:0px;"
        )
        self.view_rack_btn.clicked.connect(self.studio._toggle_matrix_or_rack_view)
        top_mode_row.addWidget(self.view_rack_btn)

        sb_v.addLayout(top_mode_row)

        # Instrument Pills Row (all instruments in catalog/rack)
        self.pills_layout = QHBoxLayout()
        self.pills_layout.setSpacing(4)
        sb_v.addLayout(self.pills_layout)
        root.addWidget(saaj_bar)

        # ── 2. Selected Saaj Control Bar (Pattern, Matra 4/6/8/12/16, Laya, Vol, Clear) ──
        ctrl_bar = QFrame()
        ctrl_bar.setStyleSheet("QFrame{background:#121522;border:1px solid #23273e;border-radius:6px;}")
        cb_l = QHBoxLayout(ctrl_bar)
        cb_l.setContentsMargins(8, 4, 8, 4)
        cb_l.setSpacing(6)

        self.sel_inst_lbl = QLabel("🥁 Tabla · ਤਬਲਾ")
        self.sel_inst_lbl.setMinimumWidth(195)
        self.sel_inst_lbl.setStyleSheet("color:#ff3366;font-size:12px;font-weight:bold;")
        cb_l.addWidget(self.sel_inst_lbl)

        cb_l.addWidget(QLabel("Pattern:"))
        self.pat_combo = QComboBox()
        self.pat_combo.setMinimumWidth(215)
        self.pat_combo.setToolTip("ਇਸ ਸਾਜ਼ ਦਾ ਤਾਲ / ਪੈਟਰਨ ਚੁਣੋ (4M, 6M, 7M, 8M, 10M, 12M, 16M)")
        self.pat_combo.currentTextChanged.connect(self._on_pattern_selected)
        cb_l.addWidget(self.pat_combo)

        # Direct Matra Cycle Buttons: 4M, 6M, 7M, 8M, 10M, 12M, 16M
        cb_l.addWidget(QLabel("Matra:"))
        for m_val in self.MATRA_QUICK:
            mb = QPushButton(f"{m_val}M")
            mb.setFixedSize(34, 23)
            mb.setCursor(Qt.PointingHandCursor)
            mb.setToolTip(f"{m_val} ਮਾਤਰਾ ਚੱਕਰ ਚਲਾਓ ({m_val} Matra Cycle)")
            mb.clicked.connect(lambda _, mv=m_val: self._on_quick_matra_clicked(mv))
            cb_l.addWidget(mb)
            self._matra_btns[m_val] = mb

        # Laya Button
        cb_l.addWidget(QLabel("Laya:"))
        self.laya_btn = QPushButton("1x")
        self.laya_btn.setFixedSize(34, 23)
        self.laya_btn.setCursor(Qt.PointingHandCursor)
        self.laya_btn.setToolTip("ਇਸ ਸਾਜ਼ ਦੀ ਲਯ (Speed): 1x (Barabar), 2x (Dugun), ½x (Thah)")
        self.laya_btn.clicked.connect(self._on_laya_clicked)
        cb_l.addWidget(self.laya_btn)

        # Volume Slider
        cb_l.addWidget(QLabel("Vol:"))
        self.vol_sl = QSlider(Qt.Horizontal)
        self.vol_sl.setRange(0, 100)
        self.vol_sl.setValue(85)
        self.vol_sl.setFixedWidth(64)
        self.vol_sl.valueChanged.connect(self._on_vol_changed)
        cb_l.addWidget(self.vol_sl)

        cb_l.addStretch()

        clr_btn = QPushButton("🧹 Clear Grid")
        clr_btn.setFixedHeight(23)
        clr_btn.setStyleSheet("padding:0 8px;min-height:0px;font-size:10px;color:#ff8800;border-color:#ff8800;")
        clr_btn.setToolTip("ਇਸ ਸਾਜ਼ ਦੇ ਸਾਰੇ ਬੋਲ ਖਾਲੀ ਕਰੋ ਅਤੇ ਆਪਣੇ ਹੱਥ ਨਾਲ ਨਵੇਂ ਬੋਲ ਭਰੋ")
        clr_btn.clicked.connect(self._clear_current_matrix)
        cb_l.addWidget(clr_btn)

        root.addWidget(ctrl_bar)

        # ── 3. 16-Matra Section Structure Banner (Theka 1-8 | Middle Variation 9-12 | Turnaround 13-16) ──
        zone_bar = QHBoxLayout()
        zone_bar.setContentsMargins(2, 0, 2, 0)
        zone_bar.setSpacing(4)
        hdr_spacer = QLabel("BOL / STRING / DRUM ROW")
        hdr_spacer.setFixedWidth(154)
        hdr_spacer.setStyleSheet("color:#7c82a8;font-size:9px;font-weight:bold;padding-left:4px;")
        zone_bar.addWidget(hdr_spacer)

        z1 = QLabel("✦ MATRA 1–8 : MAIN THEKA / ASTHAI (ਮੁੱਖ ਠੇਕਾ)")
        z1.setAlignment(Qt.AlignCenter)
        z1.setStyleSheet("background:#161b2e;color:#00e676;font-size:9px;font-weight:bold;border:1px solid #263252;border-radius:3px;padding:2px;")
        zone_bar.addWidget(z1, 8)

        z2 = QLabel("○ MATRA 9–12 : MIDDLE OF 16 VARIATION (ਖਾਲੀ / ਵਿਚਕਾਰਲਾ ਬਦਲਾਅ)")
        z2.setAlignment(Qt.AlignCenter)
        z2.setStyleSheet("background:#231b30;color:#ffcc00;font-size:9px;font-weight:bold;border:1px solid #4d3866;border-radius:3px;padding:2px;")
        zone_bar.addWidget(z2, 4)

        z3 = QLabel("👏 MATRA 13–16 : MUKHRA / TIHAI FILL (ਤੋੜਾ / ਤਿਹਾਈ)")
        z3.setAlignment(Qt.AlignCenter)
        z3.setStyleSheet("background:#182232;color:#00aaff;font-size:9px;font-weight:bold;border:1px solid #2f4668;border-radius:3px;padding:2px;")
        zone_bar.addWidget(z3, 4)

        root.addLayout(zone_bar)

        # ── 4. Multi-Row Grid Container (Scrollable if >8 rows) ─────
        self.grid_scroll = QScrollArea()
        self.grid_scroll.setWidgetResizable(True)
        self.grid_scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        self.grid_host = QWidget()
        self.grid_vbox = QVBoxLayout(self.grid_host)
        self.grid_vbox.setContentsMargins(0, 0, 0, 0)
        self.grid_vbox.setSpacing(2)
        self.grid_scroll.setWidget(self.grid_host)
        root.addWidget(self.grid_scroll, 1)

    def _style_solo_mode_btn(self):
        if self.solo_selected_mode:
            self.solo_mode_btn.setText("🎯 Solo Selected Saaj (ਇੱਕਲਾ ਸਾਜ਼: ON)")
            self.solo_mode_btn.setStyleSheet(
                "background:#00e676;color:#05140b;font-size:10px;font-weight:bold;"
                "border:1px solid #00e676;border-radius:4px;padding:3px 9px;min-height:0px;"
            )
        else:
            self.solo_mode_btn.setText("🎼 Ensemble Mix Mode (ਸਾਰੇ ਚਾਲੂ ਸਾਜ਼ ਇਕੱਠੇ)")
            self.solo_mode_btn.setStyleSheet(
                "background:#aa44ff;color:#ffffff;font-size:10px;font-weight:bold;"
                "border:1px solid #aa44ff;border-radius:4px;padding:3px 9px;min-height:0px;"
            )

    def _on_solo_mode_toggled(self, checked):
        self.solo_selected_mode = bool(checked)
        self._style_solo_mode_btn()
        if self.solo_selected_mode:
            self._solo_only_instrument(self.selected_iid)
        self.refresh_saaj_pills()
        self.studio._sync_rt()

    def _solo_only_instrument(self, target_iid):
        for inst in INSTRUMENTS:
            iid = inst["id"]
            is_target = (iid == target_iid)
            inst["active"] = is_target
            if iid in self.studio.inst_rows:
                self.studio.inst_rows[iid].set_active(is_target)

    def rebuild_saaj_pills(self):
        while self.pills_layout.count():
            item = self.pills_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._inst_pill_btns.clear()
        self._inst_power_btns.clear()

        for inst in INSTRUMENTS:
            iid = inst["id"]
            col = inst["color"]
            is_sel = (iid == self.selected_iid)
            is_on = bool(inst.get("active", False))
            dot = "●" if is_on else "○"
            punj = inst.get("punjabi", "")
            btn = QPushButton(f"{dot} {inst['name']} · {punj}")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(
                f"Left-click: Open {inst['name']} ({punj}) Multi-Row Bol/String Matrix\n"
                f"Right-click: Toggle {inst['name']} ON/OFF in Ensemble Mix"
            )
            btn.setContextMenuPolicy(Qt.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda _, xid=iid: self._toggle_instrument_in_mix(xid))
            btn.clicked.connect(lambda _, xid=iid: self.select_instrument(xid))
            self._inst_pill_btns[iid] = btn
            self.pills_layout.addWidget(btn)

        self.pills_layout.addStretch()
        self.refresh_saaj_pills()

    def refresh_saaj_pills(self):
        for inst in INSTRUMENTS:
            iid = inst["id"]
            btn = self._inst_pill_btns.get(iid)
            if not btn:
                continue
            col = inst["color"]
            is_sel = (iid == self.selected_iid)
            is_on = bool(inst.get("active", False))
            dot = "●" if is_on else "○"
            punj = inst.get("punjabi", "")
            btn.setText(f"{dot} {inst['name']} · {punj}")
            if is_sel:
                btn.setStyleSheet(
                    f"background:{col};color:#050811;font-size:10px;font-weight:bold;"
                    f"border:2px solid #ffffff;border-radius:5px;padding:3px 7px;min-height:0px;"
                )
            elif is_on:
                btn.setStyleSheet(
                    f"background:#1d2236;color:{col};font-size:10px;font-weight:bold;"
                    f"border:1px solid {col};border-radius:5px;padding:3px 7px;min-height:0px;"
                )
            else:
                btn.setStyleSheet(
                    "background:#121522;color:#787e9e;font-size:10px;"
                    "border:1px solid #23273e;border-radius:5px;padding:3px 7px;min-height:0px;"
                )

    def _toggle_instrument_in_mix(self, iid):
        row = self.studio.inst_rows.get(iid)
        if not row:
            return
        new_state = not row.cb.isChecked()
        if new_state and self.solo_selected_mode and iid != self.selected_iid:
            # Automatically switch to Ensemble mode when user explicitly enables a second instrument
            self.solo_mode_btn.setChecked(False)
        row.set_active(new_state)
        self.refresh_saaj_pills()
        self.studio._sync_rt()

    def select_instrument(self, iid, auto_solo=None):
        if iid not in self.studio.inst_rows:
            self.studio._ensure_track_in_rack(iid)
        self.selected_iid = iid
        use_solo = self.solo_selected_mode if auto_solo is None else bool(auto_solo)
        if use_solo:
            self._solo_only_instrument(iid)
        else:
            row = self.studio.inst_rows.get(iid)
            if row and not row.cb.isChecked():
                row.set_active(True)

        self._build_matrix_for_selected()
        self.refresh_saaj_pills()
        self.studio._sync_rt()

    def _build_matrix_for_selected(self):
        iid = self.selected_iid
        row = self.studio.inst_rows.get(iid)
        if not row:
            return
        inst = row.inst
        col = inst["color"]
        punj = inst.get("punjabi", inst["name"])

        self._row_defs = list(BOL_ROW_DEFS.get(iid, [(b, b, col) for b in row.bols_list]))
        self.sel_inst_lbl.setText(f"🎵 {inst['name']} · {punj} ({len(self._row_defs)} Rows)")
        self.sel_inst_lbl.setStyleSheet(f"color:{col};font-size:12px;font-weight:bold;")

        # Sync pattern dropdown
        self.pat_combo.blockSignals(True)
        self.pat_combo.clear()
        inst_pats = list(INST_PATTERNS.get(iid, {}).keys())
        self.pat_combo.addItems(inst_pats + ["Custom"])
        cur_pat_txt = row.pat_cb.currentText()
        if cur_pat_txt in inst_pats:
            self.pat_combo.setCurrentText(cur_pat_txt)
        else:
            self.pat_combo.setCurrentText("Custom")
        self.pat_combo.blockSignals(False)

        # Sync Volume & Laya
        self.vol_sl.blockSignals(True)
        self.vol_sl.setValue(row.vs.value())
        self.vol_sl.blockSignals(False)
        self.laya_btn.setText(row.laya_btn.text())

        # Clear existing grid widgets immediately
        while self.grid_vbox.count():
            item = self.grid_vbox.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._pad_cells.clear()
        self._matra_hdr_lbls.clear()
        self._matra_bol_lbls.clear()

        # 1. Matra Ruler Row (1 .. 16)
        ruler_w = QWidget()
        ruler_l = QHBoxLayout(ruler_w)
        ruler_l.setContentsMargins(2, 1, 2, 1)
        ruler_l.setSpacing(3)
        r_title = QLabel("MATRA (ਮਾਤਰਾ 1–16)")
        r_title.setFixedWidth(154)
        r_title.setStyleSheet("color:#9ba2c8;font-size:10px;font-weight:bold;padding-left:4px;")
        ruler_l.addWidget(r_title)

        for c in range(16):
            if c == 0:
                m_txt = "✦1 Sam"
                m_col = "#ff3366"
            elif c == 4:
                m_txt = "👏5 Tali"
                m_col = "#00e676"
            elif c == 8:
                m_txt = "○9 Mid"
                m_col = "#ffcc00"
            elif c == 12:
                m_txt = "👏13 Fill"
                m_col = "#00aaff"
            else:
                m_txt = str(c + 1)
                m_col = "#d8b4fe" if (8 <= c <= 11) else "#8b92b8"
            lb = QLabel(m_txt)
            lb.setAlignment(Qt.AlignCenter)
            lb.setFixedHeight(19)
            lb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            lb.setStyleSheet(
                f"background:#151826;color:{m_col};font-size:10px;font-weight:bold;"
                f"border:1px solid #252a42;border-radius:3px;"
            )
            ruler_l.addWidget(lb, 1)
            self._matra_hdr_lbls.append((lb, m_col))
        self.grid_vbox.addWidget(ruler_w)

        # 2. Live Bol / String Readout Row (shows what Bol(s)/String(s) play on each Matra!)
        bol_read_w = QWidget()
        bol_read_l = QHBoxLayout(bol_read_w)
        bol_read_l.setContentsMargins(2, 1, 2, 2)
        bol_read_l.setSpacing(3)
        b_title = QLabel("ACTIVE BOL / STRING")
        b_title.setFixedWidth(154)
        b_title.setStyleSheet(f"color:{col};font-size:10px;font-weight:bold;padding-left:4px;")
        bol_read_l.addWidget(b_title)

        for c in range(16):
            blb = QLabel("·")
            blb.setAlignment(Qt.AlignCenter)
            blb.setFixedHeight(20)
            blb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            blb.setStyleSheet(
                "background:#0c0e17;color:#707699;font-size:9px;font-weight:bold;"
                "border:1px solid #1d2136;border-radius:3px;"
            )
            bol_read_l.addWidget(blb, 1)
            self._matra_bol_lbls.append(blb)
        self.grid_vbox.addWidget(bol_read_w)

        # 3. Dedicated Row per Bol / Drum Piece / String / Key
        for bol_id, row_label, row_col in self._row_defs:
            rw = QWidget()
            rl = QHBoxLayout(rw)
            rl.setContentsMargins(2, 1, 2, 1)
            rl.setSpacing(3)

            hdr_btn = QPushButton(f"▶ {row_label}")
            hdr_btn.setFixedSize(154, 25)
            hdr_btn.setCursor(Qt.PointingHandCursor)
            hdr_btn.setToolTip(f"Click to audition {inst['name']} → {row_label}")
            hdr_btn.setStyleSheet(
                f"background:#151828;color:{row_col};border:1px solid {row_col};"
                f"border-left:4px solid {row_col};border-radius:4px;"
                f"font-size:10px;font-weight:bold;text-align:left;padding:0 6px;min-height:0px;"
            )
            hdr_btn.clicked.connect(lambda _, bid=bol_id: self.studio.play_inst_now(iid, bid))
            rl.addWidget(hdr_btn)

            short_txt = SHORT_BOL_LABELS.get(bol_id, str(bol_id)[:4])
            for c in range(16):
                pad = MatrixPadBtn(bol_id, short_txt, c, row_col, self._on_cell_toggled)
                rl.addWidget(pad, 1)
                self._pad_cells[(bol_id, c)] = pad

            self.grid_vbox.addWidget(rw)

        self.grid_vbox.addStretch()
        self.sync_from_inst_row(iid)

    def sync_from_inst_row(self, iid=None):
        if iid is not None and iid != self.selected_iid:
            return
        row = self.studio.inst_rows.get(self.selected_iid)
        if not row:
            return
        matra = min(16, max(4, row.matra_steps))
        # Highlight active Matra button
        for mv, mb in self._matra_btns.items():
            if mv == row.matra_steps:
                mb.setStyleSheet(
                    "background:#00e676;color:#05140b;font-size:10px;font-weight:bold;"
                    "border:1px solid #00e676;border-radius:4px;padding:0;min-height:0px;"
                )
            else:
                mb.setStyleSheet(
                    "background:#181c2e;color:#b8bede;font-size:10px;font-weight:bold;"
                    "border:1px solid #2b3150;border-radius:4px;padding:0;min-height:0px;"
                )

        # Update cells from InstRow steps[0..15]
        for c in range(16):
            inside = (c < row.matra_steps)
            step_bol = row.steps[c].bol if (c < len(row.steps) and row.steps[c].isChecked()) else None
            if isinstance(step_bol, (list, tuple)):
                active_set = set(str(x) for x in step_bol if x)
            elif step_bol:
                active_set = {str(step_bol)}
            else:
                active_set = set()

            for bol_id, _, _ in self._row_defs:
                pad = self._pad_cells.get((bol_id, c))
                if pad:
                    pad.set_in_matra(inside)
                    pad.set_active_silent(inside and (bol_id in active_set))

        self._refresh_bol_readout_row()

    def _refresh_bol_readout_row(self):
        row = self.studio.inst_rows.get(self.selected_iid)
        if not row:
            return
        col = row.inst["color"]
        for c in range(16):
            blb = self._matra_bol_lbls[c]
            if c >= row.matra_steps:
                blb.setText("—")
                blb.setStyleSheet(
                    "background:#080a10;color:#2e3348;font-size:9px;"
                    "border:1px dashed #151824;border-radius:3px;"
                )
                continue
            active_bols = [
                bol_id for bol_id, _, _ in self._row_defs
                if self._pad_cells.get((bol_id, c)) and self._pad_cells[(bol_id, c)].isChecked()
            ]
            if active_bols:
                txt = "+".join(SHORT_BOL_LABELS.get(b, b[:4]) for b in active_bols[:2])
                if len(active_bols) > 2:
                    txt += f"+{len(active_bols)-2}"
                blb.setText(txt)
                blb.setStyleSheet(
                    f"background:#181d30;color:{col};font-size:9px;font-weight:bold;"
                    f"border:1px solid {col};border-radius:3px;"
                )
            else:
                blb.setText("·")
                blb.setStyleSheet(
                    "background:#0c0e17;color:#585e80;font-size:9px;"
                    "border:1px solid #1d2136;border-radius:3px;"
                )

    def _on_cell_toggled(self, bol_id, col_idx, checked):
        row = self.studio.inst_rows.get(self.selected_iid)
        if not row:
            return
        if col_idx >= row.matra_steps:
            row.set_matra_steps(16, notify=False)
            for c in range(16):
                for bid, _, _ in self._row_defs:
                    p = self._pad_cells.get((bid, c))
                    if p:
                        p.set_in_matra(c < 16)

        # Collect all active bol rows in this Matra column
        active_bols = [
            bid for bid, _, _ in self._row_defs
            if self._pad_cells.get((bid, col_idx)) and self._pad_cells[(bid, col_idx)].isChecked()
        ]
        step_btn = row.steps[col_idx]
        if not active_bols:
            step_btn.set_bol(None, checked=False)
        elif len(active_bols) == 1:
            step_btn.set_bol(active_bols[0], checked=True)
        else:
            step_btn.set_bol(active_bols, checked=True)

        row._auto_enable_on_step()
        if checked:
            self.studio.play_inst_now(self.selected_iid, bol_id)
        self._refresh_bol_readout_row()
        self.refresh_saaj_pills()
        self.studio._sync_rt()

    def _on_pattern_selected(self, pat_name):
        if not pat_name or pat_name == "Custom":
            return
        row = self.studio.inst_rows.get(self.selected_iid)
        if not row:
            return
        row.pat_cb.setCurrentText(pat_name)
        self.sync_from_inst_row(self.selected_iid)
        self.refresh_saaj_pills()

    def _on_quick_matra_clicked(self, matra_val):
        row = self.studio.inst_rows.get(self.selected_iid)
        if not row:
            return
        # If there is a preset for this instrument with this exact matra, load it!
        inst_pats = INST_PATTERNS.get(self.selected_iid, {})
        matching_pat = next((k for k, v in inst_pats.items() if v.get("matra") == matra_val), None)
        if matching_pat:
            pr = inst_pats[matching_pat]
            row.apply_bol_pattern(pr["bols"], matra=matra_val, preset_name=matching_pat)
            self.pat_combo.blockSignals(True)
            self.pat_combo.setCurrentText(matching_pat)
            self.pat_combo.blockSignals(False)
        else:
            row.set_matra_steps(matra_val, notify=True)
        self.sync_from_inst_row(self.selected_iid)
        self.studio._sync_rt()

    def _on_laya_clicked(self):
        row = self.studio.inst_rows.get(self.selected_iid)
        if not row:
            return
        row._cycle_laya()
        self.laya_btn.setText(row.laya_btn.text())

    def _on_vol_changed(self, val):
        self.studio._set_inst_vol(self.selected_iid, val)

    def _clear_current_matrix(self):
        row = self.studio.inst_rows.get(self.selected_iid)
        if not row:
            return
        row.apply_bol_pattern([None] * row.matra_steps, matra=row.matra_steps, preset_name="Custom")
        self.pat_combo.blockSignals(True)
        self.pat_combo.setCurrentText("Custom")
        self.pat_combo.blockSignals(False)
        self.sync_from_inst_row(self.selected_iid)
        self.studio._sync_rt()

    def set_cur(self, step):
        row = self.studio.inst_rows.get(self.selected_iid)
        plen = max(1, row.matra_steps) if row else 16
        col = (step % plen) if step >= 0 else -1
        if col == self._cur_step:
            return
        if 0 <= self._cur_step < 16:
            if self._cur_step < len(self._matra_hdr_lbls):
                lb, m_col = self._matra_hdr_lbls[self._cur_step]
                lb.setStyleSheet(
                    f"background:#151826;color:{m_col};font-size:10px;font-weight:bold;"
                    f"border:1px solid #252a42;border-radius:3px;"
                )
            for bid, _, _ in self._row_defs:
                p = self._pad_cells.get((bid, self._cur_step))
                if p:
                    p.set_cur(False)
        self._cur_step = col
        if 0 <= col < 16:
            if col < len(self._matra_hdr_lbls):
                lb, _ = self._matra_hdr_lbls[col]
                lb.setStyleSheet(
                    "background:#ff3366;color:#ffffff;font-size:10px;font-weight:bold;"
                    "border:1px solid #ffffff;border-radius:3px;"
                )
            for bid, _, _ in self._row_defs:
                p = self._pad_cells.get((bid, col))
                if p:
                    p.set_cur(True)


class StudioTabWidget(QTabWidget):
    """QTabWidget that automatically reveals a hidden tab (and its workspace category)
    before switching when setCurrentIndex / setCurrentWidget is called."""
    def __init__(self, studio=None, parent=None):
        super().__init__(parent)
        self._studio = studio

    def _ensure_tab_visible(self, index: int):
        if 0 <= index < self.count() and not self.isTabVisible(index):
            if self._studio is not None:
                title = self.tabText(index)
                mvp_map = {"🎙 ਆਵਾਜ਼ ਬਚਾਓ": "mvp_rescue", "🎞 Media Lab": "mvp_stt", "🎚 ਅਰੇਂਜ": "mvp_arrange"}
                if title in mvp_map and not getattr(self._studio, "_more_tools_open", False):
                    self._studio._focus_single_tab(index, mvp_map[title])
                    return
                for cid, _, titles in WORKSPACE_CATEGORIES:
                    if titles and title in titles:
                        self._studio._select_category(cid, switch_tab=False)
                        break
                else:
                    self._studio._select_category("all", switch_tab=False)
            self.setTabVisible(index, True)

    def setCurrentIndex(self, index: int):
        self._ensure_tab_visible(index)
        super().setCurrentIndex(index)

    def setCurrentWidget(self, widget):
        idx = self.indexOf(widget)
        if idx >= 0:
            self._ensure_tab_visible(idx)
        super().setCurrentWidget(widget)


class AmritStudio(QMainWindow):
    _ui_sig = Signal(object)

    def __init__(self):
        super().__init__()
        try:                                     # 🌐 ਸਕ੍ਰੀਨ ਦੀ ਭਾਸ਼ਾ (2026-11-22): ਪੰਜਾਬੀ ਵਿੱਚ ਕੁਝ ਨਹੀਂ ਬਦਲਦਾ
            import i18n
            i18n.install(QApplication.instance())
        except Exception as e:
            print(f"[main] i18n: {e}")
        self._ui_sig.connect(self._run_on_ui)
        self.setWindowTitle("🏛 Amrit Virasat Studio v5")
        self.setMinimumSize(1340, 820)
        self.setStyleSheet(STYLE)

        self.bpm = 90
        self.tempo_mult = 1.0
        self.is_playing = False
        self.cur_step = 0
        self.total_beats = 0
        self.start_time = None
        self.inst_rows = {}
        self.step_pitches = {}        # inst_id → [32 semitone offsets or None]
        self.current_variation = -1   # -1=original, 0=A, 1=B, 2=C
        self.clone_result = None
        self.rt = None                # RealtimeEngine (ਜਦੋਂ ⚡ ਚਾਲੂ)
        self.ai_worker = None
        self.lyrics_worker = None
        self._active_category = "beat"
        self._cat_btns = {}

        self.audio  = AudioEngine(sounds_dir="sounds")
        self.ai     = AIAssistant()
        self.lyrics = LyricsAI()

        self.seq_timer   = QTimer(); self.seq_timer.timeout.connect(self._tick)
        self.clock_timer = QTimer(); self.clock_timer.timeout.connect(self._clock)

        self._build_ui()
        self._load_default_patterns()
        self._select_category("home" if getattr(self, "home_panel", None) is not None else "beat")
        from PySide6.QtWidgets import QTabBar
        for tb in self.findChildren(QTabBar):
            tb.setElideMode(Qt.ElideNone)
            tb.setUsesScrollButtons(True)
            tb.setExpanding(False)

    # ═══════ UI BUILD ════════════════════════════════════════════
    def _build_ui(self):
        c = QWidget()
        self.setCentralWidget(c)
        root = QVBoxLayout(c)
        root.setContentsMargins(8, 6, 8, 4)
        root.setSpacing(6)

        self._more_tools_open = False

        # 1. Compact Top Studio Header (Brand + minimal global actions)
        root.addWidget(self._build_top_header())

        # 2. Clean Left Sidebar + Main Workspace Content
        self.main_tabs = self._build_main_tabs()
        self.sidebar = self._build_sidebar()
        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(8)
        body_row.addWidget(self.sidebar, 0)
        body_row.addWidget(self.main_tabs, 1)
        root.addLayout(body_row, 1)

        # 3. Collapsible Bottom AI Assistant Drawer
        self.chat_drawer = self._build_chat_drawer()
        root.addWidget(self.chat_drawer)

        # 4. Bottom Studio Engine Status Bar (all active engines green & Ready)
        self.engine_status_bar = self._build_status_bar()
        root.addWidget(self.engine_status_bar)

        # Legacy compatibility dicts for meters & mix_sls
        self.meters = {iid: row.meter for iid, row in self.inst_rows.items()}
        self.mix_sls = {}

    def _build_top_header(self):
        bar = QFrame()
        bar.setStyleSheet("QFrame{background:#11131d;border:1px solid #22263a;border-radius:8px;}")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        self.sidebar_toggle_btn = QPushButton("☰")
        self.sidebar_toggle_btn.setFixedSize(30, 26)
        self.sidebar_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.sidebar_toggle_btn.setToolTip("ਖੱਬਾ Sidebar ਦਿਖਾਓ/ਲੁਕਾਓ · Toggle Sidebar")
        self.sidebar_toggle_btn.clicked.connect(
            lambda: self.sidebar.setVisible(not self.sidebar.isVisible()) if hasattr(self, "sidebar") else None)
        layout.addWidget(self.sidebar_toggle_btn)

        # Brand Title
        tl = QLabel("🏛 <span style='color:#ff3366;font-size:15px;font-weight:bold;'>Amrit Virasat</span> "
                    "<span style='color:#00e676;font-size:11px;font-weight:bold;'>STUDIO</span>")
        tl.setTextFormat(Qt.RichText)
        tl.setStyleSheet("border:none;padding:0 4px;")
        layout.addWidget(tl)

        layout.addStretch()

        # Minimal Global Action Buttons
        for lbl, fn, tip in [
            ("📋 Paste",  self._paste,  "Paste file, link, or text into current tab (⌘V)"),
            ("⚙️ Models", self._models, "Brains & AI Models (Local first)"),
        ]:
            btn = self._btn(lbl, fn)
            btn.setToolTip(tip)
            layout.addWidget(btn)

        if SHOW_SEQUENCER:
            for lbl, fn, tip in [
                ("⬇ Export", self._export, "Export audio (WAV / MP3 / OGG)"),
                ("🗑 Clear",  self.clear_all, "Reset Sequencer to clean default pattern"),
            ]:
                btn = self._btn(lbl, fn)
                btn.setToolTip(tip)
                layout.addWidget(btn)

        self.chat_toggle_btn = QPushButton("💬 AI Chat")
        self.chat_toggle_btn.setCheckable(True)
        self.chat_toggle_btn.setChecked(False)
        self.chat_toggle_btn.setToolTip("Toggle AI Assistant Command Bar")
        self.chat_toggle_btn.toggled.connect(self._toggle_chat_drawer)
        layout.addWidget(self.chat_toggle_btn)

        return bar

    def _build_sidebar(self):
        side = QFrame()
        side.setFixedWidth(208)
        side.setStyleSheet("QFrame#leftSidebar{background:#0f111c;border:1px solid #22263a;border-radius:8px;}")
        side.setObjectName("leftSidebar")
        v = QVBoxLayout(side)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(6)

        nav_items = [
            ("home",        "🏠 ਮੁੱਖ · Home",          "ਮੁੱਖ ਪੰਨਾ · Home",
             lambda: self._select_category("home")),
            ("mvp_rescue",  "🎙 ਆਵਾਜ਼ ਬਚਾਓ · Voice",   "ਪੁਰਾਣੇ ਗੀਤ ਦੀ ਸਾਫ਼ ਆਵਾਜ਼ ਤੇ Stems · Voice Rescue",
             lambda: self._open_sidebar_tool("🎙 ਆਵਾਜ਼ ਬਚਾਓ", None, "mvp_rescue")),
            ("mvp_stt",     "📝 ਆਵਾਜ਼ → ਲਿਖਤ · STT",  "subtitles ਤੇ ਲਿਖਤ · Speech to Text",
             lambda: self._open_sidebar_tool("🎞 Media Lab", "ਆਵਾਜ਼→ਲਿਖਤ", "mvp_stt")),
            ("mvp_arrange", "🎚 ਅਰੇਂਜ · Video",        "tracks, mic ਰਿਕਾਰਡ ਤੇ ਵੀਡੀਓ · Video Studio",
             lambda: self._open_sidebar_tool("🎚 ਅਰੇਂਜ", None, "mvp_arrange")),
        ]
        for nav_id, label, tip, slot_fn in nav_items:
            b = QPushButton(label)
            b.setObjectName("catBtn")
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, fn=slot_fn: fn())
            v.addWidget(b)
            self._cat_btns[nav_id] = b

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background:#22263a;max-height:1px;border:none;margin:2px 0;")
        v.addWidget(sep)

        self.more_tools_btn = QPushButton("▸ ਹੋਰ ਸੰਦ · More Tools")
        self.more_tools_btn.setCheckable(True)
        self.more_tools_btn.setChecked(False)
        self.more_tools_btn.setCursor(Qt.PointingHandCursor)
        self.more_tools_btn.setStyleSheet(
            "QPushButton{background:#131626;color:#9aa1c2;border:1px solid #25293e;border-radius:6px;"
            "padding:6px 10px;font-size:11px;font-weight:bold;text-align:left;}"
            "QPushButton:hover{color:#ffffff;border-color:#F4A848;}")
        self.more_tools_btn.toggled.connect(self._toggle_more_tools)
        v.addWidget(self.more_tools_btn)

        drawer_inner = QWidget()
        dl = QVBoxLayout(drawer_inner)
        dl.setContentsMargins(0, 2, 2, 2)
        dl.setSpacing(4)
        try:
            from home_panel import MORE_TOOLS
            more_groups = MORE_TOOLS
        except Exception:
            more_groups = []

        for gname, color, items in more_groups:
            gl = QLabel(gname)
            gl.setStyleSheet(f"color:{color};font-size:10px;font-weight:bold;padding-top:4px;border:none;")
            gl.setWordWrap(True)
            dl.addWidget(gl)
            for icon, title, sub, tab_t, sub_t in items:
                tb = QPushButton(f"{icon} {title}")
                tb.setObjectName("sideToolBtn")
                tb.setCursor(Qt.PointingHandCursor)
                tb.setToolTip(sub)
                tb.clicked.connect(lambda _=False, t=tab_t, s=sub_t: self._open_sidebar_tool(t, s, None))
                dl.addWidget(tb)

        all_b = QPushButton("⊞ ਸਾਰੇ ਟੈਬ · All Tabs")
        all_b.setObjectName("sideToolBtn")
        all_b.setCursor(Qt.PointingHandCursor)
        all_b.clicked.connect(lambda: self._select_category("all"))
        dl.addWidget(all_b)
        dl.addStretch()

        self.more_tools_drawer = QScrollArea()
        self.more_tools_drawer.setWidgetResizable(True)
        self.more_tools_drawer.setFrameShape(QFrame.NoFrame)
        self.more_tools_drawer.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.more_tools_drawer.setWidget(drawer_inner)
        self.more_tools_drawer.setVisible(False)
        v.addWidget(self.more_tools_drawer, 1)

        self._sidebar_spacer = QWidget()
        self._sidebar_spacer.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        v.addWidget(self._sidebar_spacer, 1)
        return side

    def _toggle_more_tools(self, checked: bool):
        self._more_tools_open = bool(checked)
        self.more_tools_btn.setText(("▾ " if checked else "▸ ") + "ਹੋਰ ਸੰਦ · More Tools")
        self.more_tools_drawer.setVisible(bool(checked))
        self._sidebar_spacer.setVisible(not checked)

    def _build_status_bar(self):
        bar = QFrame()
        bar.setStyleSheet("QFrame{background:#0d0f1a;border:1px solid #1e2236;border-radius:6px;}")
        h = QHBoxLayout(bar)
        h.setContentsMargins(10, 3, 10, 3)
        h.setSpacing(12)
        # Nothing is shown green until the Home readiness check has really looked (2026-11-27)
        self.status_engines_lbl = QLabel("<span style='color:#8a8fb0'>⏳ ਜਾਂਚ ਹੋ ਰਹੀ ਹੈ · checking engines…</span>")
        self.status_engines_lbl.setTextFormat(Qt.RichText)
        self.status_engines_lbl.setStyleSheet("font-size:11px;border:none;background:transparent;")
        h.addWidget(self.status_engines_lbl)
        h.addStretch()
        return bar

    def _update_engine_status_bar(self, res):
        if not hasattr(self, "status_engines_lbl") or not res:
            return
        import html as _html
        names = {"ffmpeg": "FFmpeg", "sep": "Voice AI (BS-Roformer)", "stt": "Speech-to-Text", "brain": "AI Brain"}
        pills = []
        for key, ok, label, fix in res:              # what is missing stays visible (grey), with its fix as a tip
            short = names.get(key, label)
            if ok:
                pills.append(f"<span style='color:#00e676'>● {short}</span>")
            else:
                pills.append(f"<span style='color:#8a8fb0' title='{_html.escape(fix, quote=True)}'>○ {short} — ਨਹੀਂ · not set up</span>")
        pills.append("<span style='color:#00e676'>● ਸਾਜ਼ (built-in)</span>")   # the synth instruments need nothing
        self.status_engines_lbl.setText(" &nbsp;·&nbsp; ".join(pills))

    def _build_sequencer_workspace(self):
        """
        Clean, focused DAW Step Sequencer workspace:
          • Top Transport & Groove Bar (Play, Stop, Rec, BPM, Clock, Laya, Genre Generator)
          • Left Scrollable Control Rack (Taal, Effects, Sections, 16s Clone, Sound Kit)
          • Center Aligned Single-Row Channel Rack (StepHeaderRow + 12 InstRows)
        """
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(6, 6, 6, 6)
        vbox.setSpacing(6)

        # ── Top DAW Transport & Groove Bar ─────────────────────────
        trans_bar = QFrame()
        trans_bar.setStyleSheet("QFrame{background:#121521;border:1px solid #24283e;border-radius:7px;}")
        tb = QHBoxLayout(trans_bar)
        tb.setContentsMargins(10, 6, 10, 6)
        tb.setSpacing(6)

        self.play_btn = QPushButton("▶ Play")
        self.play_btn.setObjectName("playBtn")
        self.play_btn.setMinimumWidth(84)
        self.play_btn.clicked.connect(self.toggle_play)
        tb.addWidget(self.play_btn)

        sb = QPushButton("⏹ Stop")
        sb.clicked.connect(self.stop_all)
        tb.addWidget(sb)

        self.rec_btn = QPushButton("⏺ Rec")
        self.rec_btn.setObjectName("recBtn")
        self.rec_btn.setCheckable(True)
        self.rec_btn.toggled.connect(self._toggle_rec)
        tb.addWidget(self.rec_btn)

        self.rt_chk = QCheckBox("⚡ RT Engine")
        self.rt_chk.setToolTip("Sample-accurate low-latency audio callback (sounddevice)")
        self.rt_chk.setChecked(RT_OK)
        self.rt_chk.setEnabled(RT_OK)
        tb.addWidget(self.rt_chk)

        # Divider
        div1 = QFrame(); div1.setFrameShape(QFrame.VLine); div1.setStyleSheet("color:#262a40;")
        tb.addWidget(div1)

        # BPM Readout + Slider
        tb.addWidget(QLabel("BPM:"))
        bd = QPushButton("−")
        bd.setFixedSize(26, 26)
        bd.setStyleSheet("padding:0;min-height:0px;font-size:15px;font-weight:bold;")
        bd.clicked.connect(lambda: self._bpm_delta(-1))
        tb.addWidget(bd)
        self.bpm_lbl = QLabel("90")
        self.bpm_lbl.setFixedWidth(40)
        self.bpm_lbl.setAlignment(Qt.AlignCenter)
        self.bpm_lbl.setStyleSheet("background:#090b10;color:#ffcc00;font-size:15px;font-weight:bold;border:1px solid #282c42;border-radius:4px;padding:2px;")
        tb.addWidget(self.bpm_lbl)
        bu = QPushButton("+")
        bu.setFixedSize(26, 26)
        bu.setStyleSheet("padding:0;min-height:0px;font-size:15px;font-weight:bold;")
        bu.clicked.connect(lambda: self._bpm_delta(1))
        tb.addWidget(bu)
        self.mpm_lbl = QLabel(f"{sur.matra_per_minute(90):.0f} ਮਾਤਰਾ/ਮਿੰਟ")
        self.mpm_lbl.setStyleSheet("color:#8b90b8;font-size:10px;")
        self.mpm_lbl.setToolTip("ਇੱਕ step = ਇੱਕ ਮਾਤਰਾ; BPM ਚਾਰ steps ਦੀ ਇੱਕ beat ਗਿਣਦਾ ਹੈ · matras per minute (as iTabla counts)")
        tb.addWidget(self.mpm_lbl)

        self.bpm_sl = QSlider(Qt.Horizontal)
        self.bpm_sl.setRange(40, 200)
        self.bpm_sl.setValue(90)
        self.bpm_sl.setFixedWidth(84)
        self.bpm_sl.valueChanged.connect(self._set_bpm)
        tb.addWidget(self.bpm_sl)

        # Clock / Bar / Beat readout
        self.clock_lbl = QLabel("0:00  |  Bar: 1  Beat: 1")
        self.clock_lbl.setMinimumWidth(164)
        self.clock_lbl.setAlignment(Qt.AlignCenter)
        self.clock_lbl.setStyleSheet("background:#090b10;color:#00e676;font-size:11px;font-weight:bold;border:1px solid #282c42;border-radius:4px;padding:4px 8px;")
        tb.addWidget(self.clock_lbl)

        # Compatibility labels
        self.time_lbl = QLabel("0:00")
        self.beat_lbl = QLabel("Beat: 1")
        self.bar_lbl  = QLabel("Bar: 1")
        self.bpm2_lbl = QLabel("BPM: 90")

        # Divider
        div2 = QFrame(); div2.setFrameShape(QFrame.VLine); div2.setStyleSheet("color:#262a40;")
        tb.addWidget(div2)

        # Laya / Tempo multipliers
        tb.addWidget(QLabel("Laya:"))
        self._tempo_btns = []
        for lbl, val in [("½x", 0.5), ("1x", 1.0), ("1.5x", 1.5), ("2x", 2.0)]:
            b = QPushButton(lbl)
            b.setFixedSize(36, 24)
            b.clicked.connect(lambda _, v=val: self._set_tempo(v))
            if val == 1.0:
                b.setStyleSheet("background:#aa44ff;color:#fff;border-color:#aa44ff;font-weight:bold;padding:0;min-height:0px;")
            else:
                b.setStyleSheet("padding:0;min-height:0px;font-size:11px;")
            tb.addWidget(b)
            self._tempo_btns.append((b, val))

        tb.addStretch()

        # Genre Groove Generator in Top Bar
        tb.addWidget(QLabel("Genre:"))
        self.genre_cb = QComboBox()
        self.genre_cb.addItems(["Desi Beat", "Bhangra", "Classical", "Sufi", "Punjabi Folk", "Hip Hop", "Trap", "Lo-Fi", "Jazz"])
        self.genre_cb.setMinimumWidth(112)
        tb.addWidget(self.genre_cb)

        gb = QPushButton("⚡ Groove")
        gb.setObjectName("genBtn")
        gb.setToolTip("Generate musical groove for selected Genre")
        gb.clicked.connect(self.generate_track)
        tb.addWidget(gb)

        tb.addWidget(self._btn("🎲 Variation", self.randomize))
        tb.addWidget(self._btn("🧬 Evolve", self.evolve_track))

        vbox.addWidget(trans_bar)

        # ── Main Body: Left Rack (Scrollable) + Right Channel Rack ──
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)

        body.addWidget(self._build_sequencer_left_rack())

        # Channel Rack area (Overview of all 12 Saaj tracks)
        rack_frame = QFrame()
        rack_frame.setStyleSheet("QFrame{background:#0f111a;border:1px solid #222538;border-radius:7px;}")
        rack_layout = QVBoxLayout(rack_frame)
        rack_layout.setContentsMargins(4, 6, 4, 6)
        rack_layout.setSpacing(2)

        rack_top_bar = QHBoxLayout()
        rack_top_bar.setContentsMargins(4, 2, 4, 2)
        rack_top_bar.addWidget(QLabel("📋 <b style='color:#00aaff;'>ALL 12 SAAJ OVERVIEW RACK</b> <span style='color:#8b90b8;font-size:10px;'>(ਸਾਰੇ ਸਾਜ਼ਾਂ ਦੀ ਇਕੱਠੀ ਲਿਸਟ)</span>"))
        rack_top_bar.addStretch()
        back_to_matrix_btn = QPushButton("🎼 Back to Multi-Row Bol / String Matrix")
        back_to_matrix_btn.setCursor(Qt.PointingHandCursor)
        back_to_matrix_btn.setStyleSheet(
            "background:#00e676;color:#05140b;font-size:10px;font-weight:bold;"
            "border:1px solid #00e676;border-radius:4px;padding:3px 10px;min-height:0px;"
        )
        back_to_matrix_btn.clicked.connect(self._toggle_matrix_or_rack_view)
        rack_top_bar.addWidget(back_to_matrix_btn)
        rack_layout.addLayout(rack_top_bar)

        self.step_header = StepHeaderRow()
        rack_layout.addWidget(self.step_header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border:none;background:transparent;")
        sw = QWidget()
        self.seq_vbox = QVBoxLayout(sw)
        self.seq_vbox.setSpacing(2)
        self.seq_vbox.setContentsMargins(0, 2, 0, 2)

        for inst in INSTRUMENTS:
            row = InstRow(
                inst, self.play_inst_now, self._set_inst_vol,
                self._toggle_inst, self._update_solo_states,
                on_delete=self._delete_instrument, on_changed=self._sync_rt
            )
            self.inst_rows[inst["id"]] = row
            self.seq_vbox.addWidget(row)

        # Bottom bar inside Channel Rack: Quick Add Instrument Picker + Custom Add + Piano Roll
        bot_row = QHBoxLayout()
        bot_row.setSpacing(6)
        bot_row.addWidget(QLabel("➕ ਨਵਾਂ ਸਾਜ਼ ਜੋੜੋ:"))
        self.add_inst_cb = QComboBox()
        self.add_inst_cb.setMinimumWidth(165)
        for cat in INSTRUMENT_CATALOG:
            self.add_inst_cb.addItem(f"{cat['name']} · {cat.get('punjabi', '')} ({len(cat.get('bols', []))} Bols)", cat["id"])
        self.add_inst_cb.addItem("Custom Instrument / .wav...", "__custom__")
        bot_row.addWidget(self.add_inst_cb)

        add_btn = QPushButton("+ ਸਾਜ਼ ਐਡ ਕਰੋ (Add Track)")
        add_btn.setStyleSheet("background:#1c2033;border:1px solid #00e676;color:#00e676;font-weight:bold;padding:4px 12px;")
        add_btn.clicked.connect(self._add_instrument)
        bot_row.addWidget(add_btn)

        open_pr_btn = QPushButton("🎼 Open Indian Piano Roll (Swar Melody)")
        open_pr_btn.setStyleSheet("border:1px solid #00aaff;color:#00aaff;padding:4px 12px;")
        open_pr_btn.clicked.connect(lambda: self._switch_to_tab_title("🎼 Piano Roll"))
        bot_row.addWidget(open_pr_btn)
        bot_row.addStretch()

        self.seq_vbox.addLayout(bot_row)
        self.seq_vbox.addStretch()
        scroll.setWidget(sw)
        rack_layout.addWidget(scroll, 1)

        # Stacked View: Page 0 = Multi-Row Bol / Drum / String Matrix (Default!), Page 1 = All-Saaj Rack
        self.seq_view_stack = QStackedWidget()
        self.multi_matrix = MultiRowInstrumentMatrix(self)
        self.seq_view_stack.addWidget(self.multi_matrix)
        self.seq_view_stack.addWidget(rack_frame)
        self.seq_view_stack.setCurrentIndex(0)

        body.addWidget(self.seq_view_stack, 1)
        vbox.addLayout(body, 1)
        return page

    def _toggle_matrix_or_rack_view(self):
        if not hasattr(self, "seq_view_stack"):
            return
        nxt = 1 if self.seq_view_stack.currentIndex() == 0 else 0
        self.seq_view_stack.setCurrentIndex(nxt)
        if nxt == 0 and hasattr(self, "multi_matrix"):
            self.multi_matrix.rebuild_saaj_pills()
            self.multi_matrix.sync_from_inst_row()

    def _build_sequencer_left_rack(self):
        """Scrollable Left Control Rack inside the Sequencer tab — never clipped or crushed."""
        scroll = QScrollArea()
        scroll.setFixedWidth(226)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")

        p = QWidget()
        l = QVBoxLayout(p)
        l.setContentsMargins(0, 0, 4, 0)
        l.setSpacing(6)

        # 1. Taal Presets
        tag = QGroupBox("🥁 TAAL PRESETS (ਤਾਲ)")
        tal = QGridLayout(tag)
        tal.setSpacing(5)
        for i, (nm, pt) in enumerate(TAAL_PATTERNS_32.items()):
            b = QPushButton(nm)
            b.setMinimumHeight(26)
            b.clicked.connect(lambda _, n=nm, p_=pt: self._apply_taal(n, p_))
            tal.addWidget(b, i // 2, i % 2)
        l.addWidget(tag)

        # 2. Master Effects
        efg = QGroupBox("🎛 MASTER EFFECTS")
        efl = QVBoxLayout(efg)
        efl.setSpacing(6)
        self.fx_sliders = {}
        for nm, dflt, lo, hi, col in [
            ("Reverb", 20, 0, 100, "#00aaff"),
            ("Delay",   0, 0, 100, "#00e676"),
            ("Pitch",   0, -12, 12, "#aa44ff"),
            ("Volume", 80, 0, 100, "#ffcc00"),
        ]:
            row = QHBoxLayout()
            lbl = QLabel(nm)
            lbl.setFixedWidth(48)
            row.addWidget(lbl)
            sl = QSlider(Qt.Horizontal)
            sl.setRange(lo, hi)
            sl.setValue(dflt)
            sl.setStyleSheet(f"QSlider::sub-page:horizontal{{background:{col};border-radius:2px;}}")
            vl = QLabel(str(dflt))
            vl.setFixedWidth(28)
            vl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            vl.setStyleSheet(f"color:{col};font-size:11px;font-weight:bold;")
            sl.valueChanged.connect(lambda v, lb=vl, n=nm: (lb.setText(str(v)), self._set_fx(n, v)))
            self.fx_sliders[nm] = sl
            row.addWidget(sl, 1)
            row.addWidget(vl)
            efl.addLayout(row)
        l.addWidget(efg)

        # 3. Song Sections
        sg = QGroupBox("📐 SONG SECTIONS")
        sl2 = QVBoxLayout(sg)
        sl2.setSpacing(5)
        self.section_cb = QComboBox()
        self.section_cb.addItems(SONG_SECTIONS)
        sl2.addWidget(self.section_cb)
        secr = QHBoxLayout()
        secr.addWidget(self._btn("💾 Save", self._save_section))
        secr.addWidget(self._btn("▶ Load", self._load_section))
        sl2.addLayout(secr)
        self.section_status = QLabel("No sections saved")
        self.section_status.setStyleSheet("color:#7c82a8;font-size:10px;")
        sl2.addWidget(self.section_status)
        l.addWidget(sg)

        # 4. Live 16-Sec Mic Clone
        clg = QGroupBox("🧬 QUICK CLONE (16 SEC)")
        cll = QVBoxLayout(clg)
        cll.setSpacing(5)
        self.clone_btn = QPushButton("🎤 ਸੁਣੋ && Clone")
        self.clone_btn.setObjectName("cloneBtn")
        self.clone_btn.setMinimumHeight(28)
        self.clone_btn.clicked.connect(self._start_clone)
        cll.addWidget(self.clone_btn)
        self.clone_prog = QProgressBar()
        self.clone_prog.setVisible(False)
        cll.addWidget(self.clone_prog)
        self.clone_status = QLabel("Mic ਸਾਹਮਣੇ ਮਿਊਜ਼ਿਕ ਵਜਾਓ (16 sec)")
        self.clone_status.setStyleSheet("color:#7c82a8;font-size:10px;")
        self.clone_status.setWordWrap(True)
        cll.addWidget(self.clone_status)

        var_row = QHBoxLayout()
        var_row.setSpacing(4)
        self.var_btns = []
        for i, lbl in enumerate(["Orig", "A", "B", "C"]):
            b = QPushButton(lbl)
            b.setObjectName("varBtn")
            b.setMinimumHeight(24)
            b.clicked.connect(lambda _, idx=i-1: self._apply_variation(idx))
            var_row.addWidget(b)
            self.var_btns.append(b)
        cll.addLayout(var_row)
        l.addWidget(clg)

        # 5. Sounds Library
        lsg = QGroupBox("🎵 SOUNDS LIBRARY")
        lsl = QVBoxLayout(lsg)
        lsl.setSpacing(5)
        lb2 = QPushButton("📁 .wav/.mp3 Load")
        lb2.setMinimumHeight(28)
        lb2.clicked.connect(self._load_sounds_dialog)
        lsl.addWidget(lb2)
        self.sounds_lbl = QLabel(f"Loaded: {len(self.audio.samples)} studio samples")
        self.sounds_lbl.setStyleSheet("color:#00e676;font-size:11px;")
        self.sounds_lbl.setWordWrap(True)
        lsl.addWidget(self.sounds_lbl)
        self.sample_list = QTextEdit()
        self.sample_list.setVisible(False)
        self._refresh_sample_list()
        l.addWidget(lsg)

        l.addStretch()
        scroll.setWidget(p)
        return scroll

    def _build_main_tabs(self):
        tabs = StudioTabWidget(studio=self)
        tb = tabs.tabBar()
        tb.setElideMode(Qt.ElideNone)
        tb.setUsesScrollButtons(True)
        tb.setDocumentMode(False)

        # ── 0. Sequencer tab
        seq_tab = self._build_sequencer_workspace()
        if SHOW_SEQUENCER:
            tabs.addTab(seq_tab, "🎹 Sequencer")
        else:
            self._hidden_seq_tab = seq_tab   # kept alive (other panels use its widgets), never shown
            seq_tab.hide()

        # ── 🏠 ਮੁੱਖ ਪੰਨਾ (2026-11-15): ਵੱਡਾ ਖਿੱਚੋ-ਛੱਡੋ ਡੱਬਾ, ਕੰਮ ਮੁਤਾਬਕ ਕਾਰਡ, ਹਾਲੀਆ ਕੰਮ, ਕੀ ਤਿਆਰ ਹੈ
        try:
            from home_panel import HomePanel, HOME_TITLE
            self.home_panel = HomePanel(get_tabs=lambda: getattr(self, "main_tabs", None),
                                        get_router=lambda: getattr(self, "drop_router", None))
            self.home_panel.ready_changed.connect(self._update_engine_status_bar)
            tabs.insertTab(0, self.home_panel, HOME_TITLE)
        except Exception as e:
            self.home_panel = None
            print(f"[main] home_panel: {e}")

        # ── 1. Clone v2 tab
        if CLONE_PANEL_V2_OK:
            self.clone_panel_v2 = ClonePanelV2()
            self.clone_panel_v2.clone_ready.connect(self._apply_clone)
            tabs.addTab(self.clone_panel_v2, "🧬 Clone v2")
        else:
            self.clone_panel_v2 = None

        # ── 2. 📥 Stems
        try:
            from stems_panel import StemsPanel
            self.stems_panel = StemsPanel()
            tabs.addTab(self.stems_panel, "📥 Stems")
        except Exception as e:
            self.stems_panel = None
            print(f"[main] stems_panel: {e}")

        # ── 3. 🎙 ਆਵਾਜ਼ ਬਚਾਓ (Voice Rescue)
        try:
            from voice_rescue_panel import VoiceRescuePanel
            self.voice_rescue = VoiceRescuePanel()
            tabs.addTab(self.voice_rescue, "🎙 ਆਵਾਜ਼ ਬਚਾਓ")
        except Exception as e:
            self.voice_rescue = None
            print(f"[main] voice_rescue_panel: {e}")

        # ── 3b. 🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ (ਤਸਵੀਰ ਵਿੱਚ ਡੱਬਾ ਖਿੱਚ ਕੇ ਇੱਕ ਆਵਾਜ਼ ਹਟਾਓ)
        try:
            from spectral_panel import SpectralPanel
            self.spectral_panel = SpectralPanel()
            tabs.addTab(self.spectral_panel, "🩹 ਸਪੈਕਟ੍ਰਮ ਮੁਰੰਮਤ")
        except Exception as e:
            self.spectral_panel = None
            print(f"[main] spectral_panel: {e}")

        # ── 4. 🧠 Brain
        if BRAIN_OK:
            self.brain_panel = BrainPanel()
            self.brain_panel.beat_ready.connect(self._apply_clone)
            tabs.addTab(self.brain_panel, "🧠 Brain")
        else:
            self.brain_panel = None

        # ── 🎚 ਅਰੇਂਜ (2026-11-18): ਪੂਰਾ ਗੀਤ ਇੱਕ timeline ਉੱਤੇ — ਆਵਾਜ਼, ਧੁਨ, ਪਿੱਛੇ ਵਾਲਾ ਸੰਗੀਤ, ਵੀਡੀਓ
        try:
            from arrange_panel import ArrangePanel
            self.arrange_panel = ArrangePanel()
            tabs.addTab(self.arrange_panel, ARRANGE_TITLE)
        except Exception as e:
            self.arrange_panel = None
            print(f"[main] arrange_panel: {e}")

        # ── 🪘 ਲਹਿਰਾ (2026-11-26): a lehra in a raag and taal, on the one Sa, tempo in matras a minute
        try:
            from lehra_panel import LehraPanel
            self.lehra_panel = LehraPanel(host=self)
            tabs.addTab(self.lehra_panel, LEHRA_TITLE)
        except Exception as e:
            self.lehra_panel = None
            print(f"[main] lehra_panel: {e}")

        # ── 🎛️ ਰਿਆਜ਼ Mixer (2026-12-02): 4-channel independent stereo mixer + Auto-Tuner + .itp Presets
        try:
            from riyaz_mixer_panel import RiyazMixerPanel
            self.riyaz_mixer = RiyazMixerPanel(host=self)
            tabs.addTab(self.riyaz_mixer, "🎛️ ਰਿਆਜ਼ Mixer")
        except Exception as e:
            self.riyaz_mixer = None
            print(f"[main] riyaz_mixer: {e}")

        # ── 5. 🎼 Piano Roll
        pr_tab = self._build_piano_roll_tab()
        tabs.addTab(pr_tab, "🎼 Piano Roll")

        # ── 6. ✂️ Editor
        if EDITOR_OK:
            self.editor_panel = EditorPanel()
            tabs.addTab(self.editor_panel, "✂️ Editor")
        else:
            self.editor_panel = None

        # ── 7. ⚡ Advanced
        if ADVANCED_OK and SHOW_ADVANCED:
            self.adv_panel = AdvancedPanel()
            self.adv_panel.audio_ready.connect(
                lambda path: self._chat("AMRIT AI", f"✅ Advanced output: {os.path.basename(path)}", "#00aaff"))
            tabs.addTab(self.adv_panel, "⚡ Advanced")
        else:
            self.adv_panel = None

        # ── 8. 🎚 Restore
        if RESTORE_OK:
            self.restore_panel = RestorationPanel()
            self.restore_panel.restored_ready.connect(
                lambda path: self._chat("AMRIT AI", f"✅ ਬਹਾਲ ਰਿਕਾਰਡਿੰਗ: {os.path.basename(path)}", "#00e676"))
            tabs.addTab(self.restore_panel, "🎚 Restore")
        else:
            self.restore_panel = None

        # ── 9. 🏛 Virasat
        if VIRASAT_OK:
            self.virasat_panel = VirasatPanel()
            self.virasat_panel.beat_ready.connect(self._apply_clone)
            tabs.addTab(self.virasat_panel, "🏛 Virasat")
        else:
            self.virasat_panel = None

        # ── 10. 🎛 Pro Suite
        if PHASE2_OK:
            self.phase2_panel = Phase2Panel()
            self.phase2_panel.beat_ready.connect(self._apply_clone)
            tabs.addTab(self.phase2_panel, "🎛 Pro Suite")
        else:
            self.phase2_panel = None

        # ── 11. 📓 Notebook
        try:
            from notebook_panel import NotebookPanel
            self.notebook_panel = NotebookPanel()
            tabs.addTab(self.notebook_panel, "📓 Notebook")
        except Exception as e:
            self.notebook_panel = None
            print(f"[main] notebook_panel not found: {e}")

        # ── 11b. 🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ (ਆਪਣੀਆਂ ਕੀਰਤਨ recordings, 31 ਰਾਗਾਂ ਹੇਠ)
        try:
            from raag_library_panel import RaagLibraryPanel
            self.raag_library = RaagLibraryPanel()
            tabs.addTab(self.raag_library, "🪕 ਰਾਗ ਲਾਇਬ੍ਰੇਰੀ")
        except Exception as e:
            self.raag_library = None
            print(f"[main] raag_library_panel: {e}")

        # ── 12. ⚙️ Pro Engine
        try:
            from pro_engine_panel import ProEnginePanel
            self.pro_engine = ProEnginePanel()
            self.pro_engine.pattern_provider = self._pro_patterns
            self.pro_engine.beat_ready.connect(self._apply_clone)
            tabs.addTab(self.pro_engine, "⚙️ Pro Engine")
        except Exception as e:
            self.pro_engine = None
            print(f"[main] pro_engine_panel: {e}")

        # ── 13. 🎬 Cinema
        if CINEMA_OK:
            self.cinema_panel = CinemaPanel()
            tabs.addTab(self.cinema_panel, "🎬 Cinema")
        else:
            self.cinema_panel = None

        # ── 14. 🎞 Media Lab
        try:
            from media_lab_panel import MediaLabPanel
            self.media_lab = MediaLabPanel()
            tabs.addTab(self.media_lab, "🎞 Media Lab")
        except Exception as e:
            self.media_lab = None
            print(f"[main] media_lab_panel: {e}")

        # ── 14b. 📖 ਆਵਾਜ਼ ਸਟੂਡੀਓ (2026-11-22): a book paragraph by paragraph, ElevenLabs-Studio style
        try:
            from voice_studio_panel import VoiceStudioPanel
            self.voice_studio = VoiceStudioPanel()
            tabs.addTab(self.voice_studio, VOICE_STUDIO_TITLE)
        except Exception as e:
            self.voice_studio = None
            print(f"[main] voice_studio_panel: {e}")

        # ── 15. 🎸 ਗੀਤ ਸੰਦ (Song Tools)
        try:
            from song_tools_panel import SongToolsPanel
            self.song_tools = SongToolsPanel()
            tabs.addTab(self.song_tools, "🎸 ਗੀਤ ਸੰਦ")
        except Exception as e:
            self.song_tools = None
            print(f"[main] song_tools_panel: {e}")

        # ── 16. 🎤 Lyrics AI
        ly_tab = self._build_lyrics_tab()
        tabs.addTab(ly_tab, "🎤 Lyrics AI")

        self.main_tabs = tabs
        self._wire_media_tabs()
        tabs.currentChanged.connect(self._on_main_tab_changed)

        # ── ਖਿੱਚੋ-ਛੱਡੋ ਅਤੇ ⌘V ਹਰ ਟੈਬ ਵਿੱਚ
        try:
            from drop_router import DropRouter
            self.drop_router = DropRouter(self, tabs, say=lambda m: self._chat("AMRIT AI", m, "#F4A848"))
        except Exception as e:
            self.drop_router = None
            print(f"[main] drop_router: {e}")

        return tabs

    def _build_chat_drawer(self):
        cg = QGroupBox("💬 AI STUDIO ASSISTANT — ਬੋਲੋ ਜਾਂ ਲਿਖੋ (e.g. 'bhangra', 'bpm 128', 'tabla on', 'reverb 40', 'lyrics ਮੋਹੱਬਤ')")
        cl = QVBoxLayout(cg)
        cl.setContentsMargins(8, 6, 8, 6)
        cl.setSpacing(4)
        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setFixedHeight(78)
        self.chat.setStyleSheet("background:#08090f;border:1px solid #1e2235;font-size:11px;")
        self._chat(
            "AMRIT AI",
            "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ! Studio ਤਿਆਰ ਹੈ — ਉੱਪਰੋਂ ਕੋਈ ਵੀ Workspace ਚੁਣੋ ਜਾਂ ਇੱਥੇ ਹੁਕਮ ਲਿਖੋ: "
            "• bhangra / keharwa / bpm 120 • tabla on / dhol volume 85 • lyrics ਮੋਹੱਬਤ ਬਾਰੇ",
            "#00e676",
        )
        cl.addWidget(self.chat)
        ir = QHBoxLayout()
        self.mic_btn = QPushButton("🎤")
        self.mic_btn.setFixedSize(32, 28)
        self.mic_btn.clicked.connect(self._voice)
        self.inp = QLineEdit()
        self.inp.setPlaceholderText("ਲਿਖੋ... tabla on / bhangra / bpm 128 / lyrics ਮੋਹੱਬਤ ਬਾਰੇ")
        self.inp.returnPressed.connect(self._send)
        sb = QPushButton("Send")
        sb.setStyleSheet("background:#ff3366;color:#fff;border-radius:5px;padding:4px 14px;font-weight:bold;")
        sb.clicked.connect(self._send)
        ir.addWidget(self.mic_btn)
        ir.addWidget(self.inp, 1)
        ir.addWidget(sb)
        cl.addLayout(ir)
        cg.setVisible(False)
        return cg

    def _toggle_chat_drawer(self, checked):
        self.chat_drawer.setVisible(bool(checked))

    # ═══════ WORKSPACE CATEGORY & SIDEBAR NAVIGATION ════════════
    def _set_active_nav(self, nav_id):
        for cid, btn in self._cat_btns.items():
            btn.setProperty("active", "true" if cid == nav_id else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _focus_single_tab(self, idx: int, nav_id=None):
        self._active_category = nav_id or "single"
        self._set_active_nav(nav_id)
        for i in range(self.main_tabs.count()):
            self.main_tabs.setTabVisible(i, i == idx)
        self.main_tabs.tabBar().setVisible(False)

    def _open_sidebar_tool(self, title: str, sub=None, nav_id=None):
        idx = next((i for i in range(self.main_tabs.count()) if self.main_tabs.tabText(i) == title), -1)
        if idx < 0:
            return
        self._focus_single_tab(idx, nav_id)
        self.main_tabs.setCurrentIndex(idx)
        if sub is not None and getattr(self, "home_panel", None) is not None:
            self.home_panel.go(title, sub)

    def _select_category(self, cat_id, switch_tab=True):
        self._active_category = cat_id
        self._set_active_nav(cat_id)

        allowed = next((titles for cid, _, titles in WORKSPACE_CATEGORIES if cid == cat_id), None)
        first_idx = None
        cur_idx = self.main_tabs.currentIndex()
        cur_still_visible = False
        vis_count = 0

        for i in range(self.main_tabs.count()):
            t = self.main_tabs.tabText(i)
            vis = (allowed is None) or (t in allowed)
            self.main_tabs.setTabVisible(i, vis)
            if vis:
                vis_count += 1
                if first_idx is None:
                    first_idx = i
                if i == cur_idx:
                    cur_still_visible = True

        self.main_tabs.tabBar().setVisible(vis_count > 1)
        if switch_tab and not cur_still_visible and first_idx is not None:
            self.main_tabs.setCurrentIndex(first_idx)

    def _on_main_tab_changed(self, idx):
        """If external code (like DropRouter or send_to_editor) switches to a hidden tab, reveal it cleanly."""
        if idx < 0 or idx >= self.main_tabs.count():
            return
        title = self.main_tabs.tabText(idx)
        mvp_map = {"🏠 ਮੁੱਖ": "home", "🎙 ਆਵਾਜ਼ ਬਚਾਓ": "mvp_rescue", "🎞 Media Lab": "mvp_stt", "🎚 ਅਰੇਂਜ": "mvp_arrange"}
        if not self.main_tabs.isTabVisible(idx):
            if title in mvp_map and not getattr(self, "_more_tools_open", False):
                self._focus_single_tab(idx, mvp_map[title])
                return
            for cid, _, titles in WORKSPACE_CATEGORIES:
                if titles and title in titles:
                    self._select_category(cid, switch_tab=False)
                    break
            else:
                self._select_category("all", switch_tab=False)
        elif title in mvp_map and sum(1 for i in range(self.main_tabs.count()) if self.main_tabs.isTabVisible(i)) == 1:
            self._set_active_nav(mvp_map[title])

    def _switch_to_tab_title(self, title):
        for i in range(self.main_tabs.count()):
            if self.main_tabs.tabText(i) == title:
                self.main_tabs.setCurrentIndex(i)
                return

    # ═══════ PIANO ROLL (WITH REAL PITCHED SWAR AUDITION & SEND) ═
    def _build_piano_roll_tab(self):
        """
        Indian Piano Roll — Sa Re Ga Ma Pa Dha Ni ਲੇਬਲਾਂ ਨਾਲ।
        Click any Swar cell to immediately hear its pitched note, and send actual pitches to Sequencer.
        """
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(8, 8, 8, 8)
        l.setSpacing(6)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Sa (Root Key):"))
        self.pr_sa = QComboBox()
        self.pr_sa.addItems(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])
        self.pr_sa.setToolTip("ਇੱਕੋ ਸੁਰ: ਇਹ Sa ਸਾਰੇ ਸਾਜ਼ਾਂ (ਤਾਨਪੁਰਾ, ਤਬਲਾ, bass, ਧੁਨ) ਅਤੇ 🎤 ਗਾਓ ਲਈ ਇੱਕੋ ਹੈ · "
                              "one Sa for every instrument and for singing")
        ctrl.addWidget(self.pr_sa)
        self.pr_oct = QSpinBox()
        self.pr_oct.setRange(2, 5)
        self.pr_oct.setToolTip("Sa ਦੀ ਸਪਤਕ: ਮਰਦਾਨਾ ਆਵਾਜ਼ ਅਕਸਰ 3 (C#3 ≈ 139 Hz), ਜ਼ਨਾਨਾ 3–4 · octave of Sa")
        ctrl.addWidget(self.pr_oct)
        self.pr_cents = QDoubleSpinBox()
        self.pr_cents.setRange(-50, 50)
        self.pr_cents.setDecimals(0)
        self.pr_cents.setSuffix(" ¢")
        self.pr_cents.setToolTip("ਬਾਰੀਕ ਸੁਰ (cents): ਹਾਰਮੋਨੀਅਮ ਜਾਂ ਆਵਾਜ਼ A440 ਤੋਂ ਹਟਵੀਂ ਹੋਵੇ ਤਾਂ · fine-tune in cents")
        ctrl.addWidget(self.pr_cents)
        self.pr_sa_hz = QLabel("")
        self.pr_sa_hz.setStyleSheet("color:#ffcc00;font-size:11px;")
        ctrl.addWidget(self.pr_sa_hz)
        _s = sur.load()
        self.pr_sa.setCurrentIndex(max(0, sur.NOTE_NAMES.index(_s["note"]) if _s["note"] in sur.NOTE_NAMES else 0))
        self.pr_oct.setValue(int(_s["octave"]))
        self.pr_cents.setValue(float(_s["cents"]))
        self.pr_sa_hz.setText(f"= {_s['sa_hz']:.1f} Hz")
        self._sa_timer = QTimer(self)
        self._sa_timer.setSingleShot(True)
        self._sa_timer.setInterval(400)
        self._sa_timer.timeout.connect(self._apply_sa)
        for w_ in (self.pr_sa, self.pr_oct, self.pr_cents):
            sig = w_.currentIndexChanged if isinstance(w_, QComboBox) else w_.valueChanged
            sig.connect(lambda *_: self._sa_changed())

        ctrl.addWidget(QLabel("Saptak:"))
        self.pr_saptak = QComboBox()
        self.pr_saptak.addItems(["ਮੰਦਰ (Low -12)", "ਮੱਧ (Mid 0)", "ਤਾਰ (High +12)"])
        self.pr_saptak.setCurrentIndex(1)
        ctrl.addWidget(self.pr_saptak)

        ctrl.addWidget(QLabel("Instrument:"))
        self.pr_inst = QComboBox()
        self.pr_inst.addItems(["harmonium", "sarangi", "violin", "sitar", "guitar", "mandolin", "casio", "bansuri", "algoze", "tumbi", "tanpura", "tabla", "bass"])
        ctrl.addWidget(self.pr_inst)

        ctrl.addWidget(QLabel("Steps:"))
        self.pr_steps = QComboBox()
        self.pr_steps.addItems(["16", "32"])
        self.pr_steps.setCurrentIndex(1)
        ctrl.addWidget(self.pr_steps)

        ctrl.addStretch()

        preview_pr = QPushButton("▶ ਧੁਨ ਸੁਣੋ (Preview)")
        preview_pr.setStyleSheet("background:#00e676;color:#05140b;font-weight:bold;border-radius:4px;padding:5px 12px;")
        preview_pr.clicked.connect(self._pr_preview_melody)
        ctrl.addWidget(preview_pr)

        clear_pr = QPushButton("🗑 Clear")
        clear_pr.clicked.connect(self._pr_clear)
        ctrl.addWidget(clear_pr)

        send_pr = QPushButton("🎹 Sequencer ਨੂੰ ਭੇਜੋ (With Pitches)")
        send_pr.setStyleSheet("background:#ff3366;color:#fff;font-weight:bold;border-radius:4px;padding:5px 12px;")
        send_pr.clicked.connect(self._pr_send_to_sequencer)
        send_pr.setVisible(SHOW_SEQUENCER)
        ctrl.addWidget(send_pr)
        l.addLayout(ctrl)

        self.SWARS_DISPLAY = [
            ("Ni", "#ff44aa", 11), ("Dha", "#ff8844", 9), ("Pa", "#ffcc00", 7),
            ("ma", "#aaff44", 6),  ("Ma",  "#44ff88", 5), ("Ga", "#44ffcc", 4),
            ("ga", "#44aaff", 3),  ("Re",  "#4488ff", 2), ("re", "#8844ff", 1),
            ("Sa", "#ff3366", 0),
        ]
        self.pr_buttons = {}
        self.pr_active  = {}

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border:1px solid #222538;border-radius:6px;background:#0d0f17;")
        grid_w = QWidget()
        grid   = QGridLayout(grid_w)
        grid.setSpacing(2)
        grid.setContentsMargins(8, 8, 8, 8)

        for col in range(32):
            lbl = QLabel(str(col + 1))
            lbl.setFixedSize(24, 16)
            lbl.setAlignment(Qt.AlignCenter)
            color = "#ff3366" if col % 8 == 0 else ("#ffcc00" if col % 4 == 0 else "#5c6285")
            lbl.setStyleSheet(f"color:{color};font-size:10px;font-weight:{'bold' if col % 4 == 0 else 'normal'};")
            grid.addWidget(lbl, 0, col + 1)

        for row_idx, (swar_name, color, semitone) in enumerate(self.SWARS_DISPLAY):
            lbl = QLabel(swar_name)
            lbl.setFixedSize(38, 24)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(
                f"color:{color};font-weight:bold;font-size:11px;"
                f"background:#161926;border:1px solid {color}55;border-radius:4px;"
            )
            grid.addWidget(lbl, row_idx + 1, 0)

            for col in range(32):
                btn = QPushButton()
                btn.setFixedSize(24, 24)
                btn.setCheckable(True)
                btn.setCursor(Qt.PointingHandCursor)
                base_bg = "#1e2235" if (col // 4) % 2 == 0 else "#161928"
                btn.setStyleSheet(f"background:{base_bg};border:1px solid #262b42;border-radius:3px;min-height:0px;padding:0px;")
                btn.toggled.connect(
                    lambda checked, r=row_idx, c=col, col_=color, st=semitone:
                    self._pr_toggle(r, c, checked, col_, st)
                )
                grid.addWidget(btn, row_idx + 1, col + 1)
                self.pr_buttons[(row_idx, col)] = btn
                self.pr_active[(row_idx, col)]  = False

        grid_w.setLayout(grid)
        scroll.setWidget(grid_w)
        l.addWidget(scroll, 1)

        rg = QGroupBox("🌸 ਰਾਗ ਤੋਂ ਆਪੇ ਭਰੋ (Auto-fill Authentic Raag Phrase)")
        rl = QHBoxLayout(rg)
        for raag_name, swars in [
            ("Yaman",    [0, 2, 4, 6, 7, 9, 11]),
            ("Bhairavi", [0, 1, 3, 5, 7, 8, 10]),
            ("Kafi",     [0, 2, 3, 5, 7, 9, 10]),
            ("Bhupali",  [0, 2, 4, 7, 9]),
            ("Bhairav",  [0, 1, 4, 5, 7, 8, 11]),
        ]:
            b = QPushButton(f"🌸 {raag_name}")
            b.setMinimumHeight(28)
            b.clicked.connect(lambda _, sw=swars: self._pr_fill_raag(sw))
            rl.addWidget(b)
        rl.addStretch()
        l.addWidget(rg)

        self.pr_status = QLabel(
            "ਕਿਸੇ ਵੀ ਸਵਰ (Sa..Ni) ਤੇ click ਕਰੋ — ਉਹੀ ਸੁਰ ਤੁਰੰਤ ਵੱਜੇਗਾ! "
            "'Sequencer ਨੂੰ ਭੇਜੋ' ਨਾਲ ਪੂਰੀ ਧੁਨ ਅਸਲ ਸੁਰਾਂ ਸਮੇਤ Sequencer ਵਿੱਚ ਚੱਲੇਗੀ।"
        )
        self.pr_status.setStyleSheet("color:#8b90b8;font-size:11px;")
        self.pr_status.setWordWrap(True)
        l.addWidget(self.pr_status)
        return w

    def _pr_calc_semitone(self, semitone_in_octave):
        # 2026-11-26: Sa is no longer added here — every sound is made at the Studio's one Sa (sur.py), so a
        # note is just "semitones above Sa". Before, only the melody moved to the chosen Sa; tanpura, tabla and
        # bass stayed in C.
        oct_offset = (self.pr_saptak.currentIndex() - 1) * 12 if hasattr(self, "pr_saptak") else 0
        return semitone_in_octave + oct_offset

    def _sa_changed(self):
        d = sur.save(note=self.pr_sa.currentText(), octave=self.pr_oct.value(), cents_=self.pr_cents.value())
        name, _ = sur.describe(d["sa_hz"])
        self.pr_sa_hz.setText(f"= {d['sa_hz']:.1f} Hz")
        self._sa_timer.start()

    def _apply_sa(self):
        """Make every pitched sound again at the one Sa (live engine and the normal player)."""
        hz = sur.sa_hz()
        try:
            if getattr(self, "rt", None) is not None:
                self.rt.set_sa(hz)
            if hasattr(self.audio, "set_sa"):
                self.audio.set_sa(hz)
        except Exception as e:
            self._chat("AMRIT AI", f"⚠️ Sa: {e}", "#ff8800")
            return
        self._chat("AMRIT AI", f"🎵 Sa = {self.pr_sa.currentText()}{self.pr_oct.value()} "
                               f"{self.pr_cents.value():+.0f}¢ = {hz:.1f} Hz — ਸਾਰੇ ਸਾਜ਼ ਇਸ ਸੁਰ ਵਿੱਚ", "#00aaff")

    def _pr_audition_note(self, semitone_in_octave):
        iid = self.pr_inst.currentText() if hasattr(self, "pr_inst") else "melody"
        total_st = self._pr_calc_semitone(semitone_in_octave)
        if self._rt_active():
            self.rt.trigger(iid, velocity=0.85, pitch_st=total_st)
        else:
            self.audio.play_sound(
                iid, 80,
                self.fx_sliders["Reverb"].value() if "Reverb" in self.fx_sliders else 20,
                total_st,
            )

    def _pr_toggle(self, row, col, checked, color, semitone=0):
        self.pr_active[(row, col)] = checked
        btn = self.pr_buttons.get((row, col))
        if btn:
            if checked:
                btn.setStyleSheet(
                    f"background:{color};border:1px solid #ffffff88;border-radius:3px;min-height:0px;padding:0px;"
                )
                if not getattr(self, "_pr_batch_updating", False):
                    self._pr_audition_note(semitone)
            else:
                base_bg = "#1e2235" if (col // 4) % 2 == 0 else "#161928"
                btn.setStyleSheet(
                    f"background:{base_bg};border:1px solid #262b42;border-radius:3px;min-height:0px;padding:0px;"
                )

    def _pr_clear(self):
        self._pr_batch_updating = True
        try:
            for (r, c), btn in self.pr_buttons.items():
                btn.blockSignals(True)
                btn.setChecked(False)
                btn.blockSignals(False)
                base_bg = "#1e2235" if (c // 4) % 2 == 0 else "#161928"
                btn.setStyleSheet(
                    f"background:{base_bg};border:1px solid #262b42;border-radius:3px;min-height:0px;padding:0px;"
                )
                self.pr_active[(r, c)] = False
        finally:
            self._pr_batch_updating = False
        self.pr_status.setText("🗑 Piano Roll Cleared")

    def _pr_fill_raag(self, swar_semitones):
        self._pr_batch_updating = True
        try:
            self._pr_clear()
            steps = int(self.pr_steps.currentText())
            semi_to_row = {11: 0, 9: 1, 7: 2, 6: 3, 5: 4, 4: 5, 3: 6, 2: 7, 1: 8, 0: 9}
            active_rows = [semi_to_row[s] for s in swar_semitones if s in semi_to_row]
            if not active_rows:
                return
            asc = active_rows[::-1]
            desc = asc[::-1]
            full = asc + desc
            for col in range(steps):
                # Musical rhythm: play on main 16th-note phrasing (skip some off-steps for breathing room)
                if col % 4 in (0, 2, 3):
                    row = full[(col // 2) % len(full)]
                    btn = self.pr_buttons.get((row, col))
                    if btn:
                        btn.setChecked(True)
        finally:
            self._pr_batch_updating = False

        raag_names = {
            (0, 2, 4, 6, 7, 9, 11): "Yaman",
            (0, 1, 3, 5, 7, 8, 10): "Bhairavi",
            (0, 2, 3, 5, 7, 9, 10): "Kafi",
            (0, 2, 4, 7, 9):        "Bhupali",
            (0, 1, 4, 5, 7, 8, 11): "Bhairav",
        }
        name = raag_names.get(tuple(sorted(swar_semitones)), "Raag")
        self.pr_status.setText(f"🌸 Raag {name} ਭਰਿਆ! '▶ ਧੁਨ ਸੁਣੋ' ਜਾਂ '🎹 Sequencer ਨੂੰ ਭੇਜੋ' ਦਬਾਓ।")

    def _pr_extract_sequence(self):
        """Returns (pattern_32, pitches_32) preserving exact Swar semitones per column."""
        steps = int(self.pr_steps.currentText())
        row_to_semi = {idx: st for idx, (_, _, st) in enumerate(self.SWARS_DISPLAY)}
        pattern = []
        pitches = []
        for col in range(32):
            if col >= steps:
                pattern.append(0)
                pitches.append(None)
                continue
            active_rows = [r for r in range(len(self.SWARS_DISPLAY)) if self.pr_active.get((r, col), False)]
            if active_rows:
                top_row = active_rows[0]
                pattern.append(1)
                pitches.append(self._pr_calc_semitone(row_to_semi[top_row]))
            else:
                pattern.append(0)
                pitches.append(None)
        return pattern, pitches

    def _pr_preview_melody(self):
        pattern, pitches = self._pr_extract_sequence()
        if not any(pattern):
            self.pr_status.setText("⚠️ ਪਹਿਲਾਂ ਕੁਝ ਸਵਰ ਚੁਣੋ ਜਾਂ ਰਾਗ ਬਟਨ ਦਬਾਓ!")
            return
        self._pr_send_to_sequencer(switch_tab=False)

    def _pr_send_to_sequencer(self, switch_tab=True):
        """Send Piano Roll pattern AND exact per-step Swar pitches/bols to the Sequencer."""
        pattern, pitches = self._pr_extract_sequence()
        iid = self.pr_inst.currentText()
        self._ensure_track_in_rack(iid)
        self.step_pitches[iid] = pitches

        # Also map semitones to Swar Bol names so step pads display the exact Swar!
        semi_to_swar = {0: "Sa", 1: "re", 2: "Re", 3: "ga", 4: "Ga", 5: "Ma", 6: "ma", 7: "Pa", 8: "dha", 9: "Dha", 10: "ni", 11: "Ni"}
        bols = [semi_to_swar.get((st % 12), "Sa") if (p and st is not None) else None for p, st in zip(pattern, pitches)]

        if iid in self.inst_rows:
            steps = int(self.pr_steps.currentText())
            self.inst_rows[iid].set_matra_steps(steps, notify=False)
            self.inst_rows[iid].set_pattern(pattern, bols=bols)
            self.inst_rows[iid].set_active(True)
        inst = next((i for i in INSTRUMENTS if i["id"] == iid), None)
        if inst:
            inst["active"] = True

        self._sync_rt()
        if not self.is_playing:
            self.toggle_play()

        notes_on = sum(pattern)
        self.pr_status.setText(
            f"✅ {iid} ਨੂੰ {notes_on} ਸੁਰਾਂ ਸਮੇਤ ਭੇਜਿਆ (Sa={self.pr_sa.currentText()}) | Playing!"
        )
        self._chat("AMRIT AI", f"🎼 Piano Roll → {iid} ({notes_on} pitched notes, Sa={self.pr_sa.currentText()})", "#00aaff")
        if switch_tab:
            self._switch_to_tab_title("🎹 Sequencer")

    def _build_lyrics_tab(self):
        w = QWidget(); l = QVBoxLayout(w); l.setContentsMargins(8, 8, 8, 8); l.setSpacing(6)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Style:"))
        self.ly_style = QComboBox()
        self.ly_style.addItems(["Punjabi Folk", "Bhangra", "Sufi", "Romantic", "Rap/Hip-Hop", "Classical"])
        ctrl.addWidget(self.ly_style)
        ctrl.addWidget(QLabel("Language:"))
        self.ly_lang = QComboBox()
        self.ly_lang.addItems(["Punjabi", "Hindi", "English", "Mixed (Punjabi+English)"])
        ctrl.addWidget(self.ly_lang)
        ctrl.addWidget(QLabel("Mood:"))
        self.ly_mood = QComboBox()
        self.ly_mood.addItems(["ਖੁਸ਼ੀ", "ਉਦਾਸੀ", "ਪਿਆਰ", "ਜੋਸ਼", "ਸੁਕੂਨ", "ਵਿਰਾਗ"])
        ctrl.addWidget(self.ly_mood)
        ctrl.addStretch()
        l.addLayout(ctrl)

        pr = QHBoxLayout()
        self.ly_prompt = QLineEdit()
        self.ly_prompt.setPlaceholderText("ਵਿਸ਼ਾ: ਮੋਹੱਬਤ / ਪੰਜਾਬ / ਦੋਸਤੀ / ਮਾਂ...")
        pr.addWidget(self.ly_prompt, 1)
        gb = QPushButton("✨ Generate Lyrics")
        gb.setObjectName("genLyrics")
        gb.clicked.connect(self._gen_lyrics)
        pr.addWidget(gb)
        l.addLayout(pr)

        self.lyrics_out = QTextEdit()
        self.lyrics_out.setPlaceholderText("ਇੱਥੇ lyrics ਆਉਣਗੇ...")
        self.lyrics_out.setStyleSheet("background:#090b12;font-size:13px;line-height:1.6;")
        l.addWidget(self.lyrics_out, 1)

        ws = QHBoxLayout()
        ws.addWidget(QLabel("ਅਗਲਾ ਸ਼ਬਦ:"))
        self.word_inp = QLineEdit()
        self.word_inp.setPlaceholderText("ਅਧੂਰੀ ਲਾਈਨ ਲਿਖੋ...")
        ws.addWidget(self.word_inp, 1)
        wsb = QPushButton("💡 Suggest")
        wsb.clicked.connect(self._suggest_words)
        ws.addWidget(wsb)
        self.suggest_lbl = QLabel("")
        self.suggest_lbl.setStyleSheet("color:#00aaff;font-size:11px;")
        l.addLayout(ws)
        l.addWidget(self.suggest_lbl)

        exp = QHBoxLayout()
        exp.addWidget(self._btn("💾 Save .txt", self._export_lyrics))
        exp.addWidget(self._btn("🔄 Translate", self._translate_lyrics))
        l.addLayout(exp)
        return w

    def _btn(self, txt, fn):
        b = QPushButton(txt)
        b.clicked.connect(fn)
        return b

    # ═══════ SEQUENCER & REAL-TIME ENGINE ═══════════════════════
    def _is_track_audible(self, iid, row):
        inst = next((i for i in INSTRUMENTS if i["id"] == iid), None)
        if not (inst and inst.get("active", True)):
            return False
        if row.muted:
            return False
        any_solo = any(r.soloed for r in self.inst_rows.values())
        if any_solo and not row.soloed:
            return False
        return True

    def _update_solo_states(self):
        any_solo = any(r.soloed for r in self.inst_rows.values())
        for r in self.inst_rows.values():
            r._refresh_enabled_visual(solo_active=any_solo)
        self._sync_rt()

    def _rt_patterns(self):
        pats, gains, bols, layas = {}, {}, {}, {}
        for iid, row in self.inst_rows.items():
            if not self._is_track_audible(iid, row):
                continue
            pats[iid] = row.get_pattern()
            bols[iid] = row.get_bols()
            layas[iid] = row.laya_mult
            # Polyphonic headroom (0.50) so multiple simultaneous instruments never clip
            gains[iid] = (row.vs.value() / 100.0) * 0.50
        return pats, gains, bols, layas

    def _sync_rt(self):
        if self._rt_active():
            pats, gains, bols, layas = self._rt_patterns()
            self.rt.track_gain.update(gains)
            self.rt.load_pattern(
                pats,
                bpm=self.bpm * self.tempo_mult,
                step_pitches=self.step_pitches,
                step_bols=bols,
                track_laya=layas,
            )

    def _rt_start(self):
        try:
            if self.rt is None:
                self.rt = RealtimeEngine(blocksize=1024, latency="high")
                self.rt.load_kit()
                for iid, snd in getattr(self.audio, "samples", {}).items():
                    if ":" in iid:
                        continue
                    # the model's own sound is already loaded (and remade at each pitch); only your own files go in
                    if os.path.exists(os.path.join(getattr(self.audio, "sounds_dir", "sounds"), f".{iid}.amrit_model")):
                        continue
                    try:
                        import pygame
                        arr = pygame.sndarray.array(snd).astype(np.float32)
                        arr = arr.mean(axis=1) if arr.ndim > 1 else arr
                        self.rt.load_sample(iid, arr / 32768.0)
                    except Exception:
                        pass
            self.rt.set_effects(
                reverb=self.fx_sliders["Reverb"].value(),
                delay=self.fx_sliders["Delay"].value(),
                pitch=self.fx_sliders["Pitch"].value(),
                volume=self.fx_sliders["Volume"].value(),
            )
            pats, gains, bols, layas = self._rt_patterns()
            self.rt.track_gain.update(gains)
            self.rt.load_pattern(
                pats,
                bpm=self.bpm * self.tempo_mult,
                step_pitches=self.step_pitches,
                step_bols=bols,
                track_laya=layas,
            )
            self.rt.step = 0
            lat = self.rt.start()
            self._chat("SYSTEM", f"⚡ Real-time Multi-Bol Engine ਚਾਲੂ — latency {lat} ms", "#00aaff")
            return True
        except Exception as e:
            self._chat("SYSTEM", f"⚠️ RT engine: {e} — ਪੁਰਾਣਾ ਢੰਗ ਵਰਤ ਰਿਹਾ ਹਾਂ", "#ff8800")
            self.rt = None
            return False

    def _pro_patterns(self):
        """Pro Engine (MIDI export) ਲਈ: ਮੌਜੂਦਾ sequencer patterns + BPM."""
        pats, gains, _, _ = self._rt_patterns()
        pats = {k: [v * gains.get(k, 1.0) for v in p] for k, p in pats.items()}
        return pats, round(self.bpm * self.tempo_mult, 2)

    def _models(self):
        try:
            from models_dialog import open_models_dialog
            open_models_dialog(self)
        except Exception as e:
            QMessageBox.warning(self, "Brains & Models", str(e))

    def _paste(self):
        if getattr(self, "drop_router", None) is not None:
            self.drop_router.paste()

    def _wire_media_tabs(self):
        def to_editor(path):
            if getattr(self, "editor_panel", None) is not None and hasattr(self.editor_panel, "load_path"):
                self.editor_panel.load_path(path)
                self.main_tabs.setCurrentWidget(self.editor_panel)

        def to_stems(path):
            if getattr(self, "stems_panel", None) is not None:
                self.stems_panel._chosen(path)
                self.main_tabs.setCurrentWidget(self.stems_panel)

        for p in (getattr(self, "stems_panel", None), getattr(self, "media_lab", None), getattr(self, "voice_rescue", None)):
            if p is not None:
                p.send_to_editor.connect(to_editor)
        for p in (getattr(self, "media_lab", None), getattr(self, "voice_rescue", None)):
            if p is not None:
                p.send_to_stems.connect(to_stems)

        def to_rescue(path):
            if getattr(self, "voice_rescue", None) is not None:
                self.voice_rescue._chosen(path)
                self.main_tabs.setCurrentWidget(self.voice_rescue)
        if getattr(self, "spectral_panel", None) is not None:
            self.spectral_panel.send_to_rescue.connect(to_rescue)

        def to_song_tools(path):
            if getattr(self, "song_tools", None) is not None:
                self.song_tools.set_file(path)
                self._switch_to_tab_title("🎸 ਗੀਤ ਸੰਦ")
        if getattr(self, "raag_library", None) is not None:
            self.raag_library.send_to_song_tools.connect(to_song_tools)

    def closeEvent(self, ev):
        try:
            self._rt_stop()
            for name in ("arrange_panel", "lehra_panel", "riyaz_mixer", "pro_engine", "stems_panel", "media_lab", "voice_studio", "editor_panel", "voice_rescue", "song_tools",
                         "home_panel", "spectral_panel", "raag_library"):
                p = getattr(self, name, None)
                if p is not None and hasattr(p, "shutdown"):
                    p.shutdown()
        except Exception:
            pass
        super().closeEvent(ev)

    def _rt_stop(self):
        if self.rt is not None:
            try:
                self.rt.stop()
            except Exception:
                pass

    def _rt_active(self):
        return self.rt is not None and self.rt._stream is not None

    def toggle_play(self):
        if self.is_playing:
            self.is_playing = False
            self._rt_stop()
            self.seq_timer.stop()
            self.clock_timer.stop()
            self.play_btn.setText("▶ Play")
            self.play_btn.setStyleSheet("background:#00e676;color:#05140b;font-weight:bold;border-color:#00e676;padding:6px 14px;")
        else:
            self.is_playing = True
            self.cur_step = 0
            self.total_beats = 0
            self.start_time = time.time()
            if self.rt_chk.isChecked():
                self._rt_start()
            # 16th-note step duration: 4 steps per beat (60000 ms / bpm / 4)
            ms = max(12, int(60000 / self.bpm / self.tempo_mult / 4))
            self.seq_timer.start(ms)
            self.clock_timer.start(250)
            self.play_btn.setText("⏸ Pause")
            self.play_btn.setStyleSheet("background:#ff8800;color:#000;font-weight:bold;border-color:#ff8800;padding:6px 14px;")

    def stop_all(self):
        self.is_playing = False
        self._rt_stop()
        self.seq_timer.stop()
        self.clock_timer.stop()
        self.cur_step = 0
        self.total_beats = 0
        self.start_time = None
        self.play_btn.setText("▶ Play")
        self.play_btn.setStyleSheet("background:#00e676;color:#05140b;font-weight:bold;border-color:#00e676;padding:6px 14px;")
        for row in self.inst_rows.values():
            row.set_cur(-1)
            row.meter.setValue(0)
        if hasattr(self, "step_header"):
            self.step_header.set_cur(-1)
        if hasattr(self, "multi_matrix"):
            self.multi_matrix.set_cur(-1)
        self.clock_lbl.setText("0:00  |  Bar: 1  Beat: 1")

    def _tick(self):
        rv  = self.fx_sliders["Reverb"].value()
        dl  = self.fx_sliders["Delay"].value()
        pit = self.fx_sliders["Pitch"].value()
        vol_master = self.fx_sliders["Volume"].value()
        rt = self._rt_active()

        if rt:
            raw_step = max(0, self.rt.step - 1)
        else:
            raw_step = self.total_beats
        step = raw_step % 32

        if hasattr(self, "step_header"):
            self.step_header.set_cur(step)
        if hasattr(self, "multi_matrix"):
            self.multi_matrix.set_cur(raw_step)

        for iid, row in self.inst_rows.items():
            plen = max(1, row.matra_steps)
            laya = row.laya_mult
            if laya <= 0.55:
                ts = (raw_step // 2) % plen
                should_trig = (raw_step % 2 == 0)
            elif laya >= 1.9:
                ts = (raw_step * 2) % plen
                should_trig = True
            else:
                ts = raw_step % plen
                should_trig = True

            row.set_cur(ts)
            if not self._is_track_audible(iid, row):
                continue
            pat = row.get_pattern()
            if should_trig and ts < len(pat) and pat[ts]:
                v = int(row.vs.value() * vol_master / 100)
                sp_list = self.step_pitches.get(iid)
                step_st = sp_list[ts % len(sp_list)] if (sp_list and sp_list[ts % len(sp_list)] is not None) else 0
                total_pit = (pit + step_st) if iid not in ("kick", "snare", "hihat", "clap", "drums") else step_st
                bol = row.steps[ts].bol if ts < len(row.steps) else None
                if sp_list and sp_list[ts % len(sp_list)] is not None:
                    bol = _step_bol(bol, step_st)          # a Piano Roll swar name is a label, not a second pitch
                if not rt:
                    self.audio.play_sound(iid, v, rv, total_pit, delay_pct=dl, bol=bol)
                row.meter.setValue(min(100, v))

        self.cur_step = (step + 1) % 32
        self.total_beats += 1  # 4 steps = 1 beat, 16 steps = 1 bar
        beat = (step // 4) % 4 + 1
        bar  = (raw_step // 16) + 1
        self.beat_lbl.setText(f"Beat: {beat}")
        self.bar_lbl.setText(f"Bar: {bar}")
        e = int(time.time() - self.start_time) if self.start_time else 0
        self.clock_lbl.setText(f"{e//60}:{e%60:02d}  |  Bar: {bar}  Beat: {beat}")
        QTimer.singleShot(90, self._fade_meters)
        ms = max(12, int(60000 / self.bpm / self.tempo_mult / 4))
        self.seq_timer.setInterval(ms)

    def _fade_meters(self):
        for r in self.inst_rows.values():
            r.meter.setValue(max(0, r.meter.value() - 28))

    def _clock(self):
        if not self.start_time:
            return
        e = int(time.time() - self.start_time)
        t = f"{e//60}:{e%60:02d}"
        self.time_lbl.setText(t)
        self.bpm2_lbl.setText(f"BPM:{self.bpm}")

    # ═══════ CONTROLS ════════════════════════════════════════════
    def _bpm_delta(self, d):
        self._set_bpm(max(40, min(200, self.bpm + d)))

    def _set_bpm(self, v):
        v = int(round(float(v)))
        v = max(self.bpm_sl.minimum(), min(self.bpm_sl.maximum(), v))
        self.bpm = v
        self.bpm_lbl.setText(str(v))
        mpm = sur.matra_per_minute(v * getattr(self, "tempo_mult", 1.0))
        self.bpm_lbl.setToolTip(f"{v} BPM = {mpm:.0f} ਮਾਤਰਾ/ਮਿੰਟ ({sur.laya(mpm)}). iTabla / iLehra ਮਾਤਰਾ ਗਿਣਦੇ ਹਨ: "
                                f"ਉਹਨਾਂ ਦਾ {mpm:.0f} = ਸਾਡਾ {v} · one step is one matra")
        if hasattr(self, "mpm_lbl"):
            self.mpm_lbl.setText(f"{mpm:.0f} ਮਾਤਰਾ/ਮਿੰਟ")
        self.bpm_sl.blockSignals(True)
        self.bpm_sl.setValue(v)
        self.bpm_sl.blockSignals(False)
        if self._rt_active():
            self.rt.set_bpm(self.bpm * self.tempo_mult)

    def _set_tempo(self, m):
        self.tempo_mult = m
        for b, val in getattr(self, "_tempo_btns", []):
            if abs(val - m) < 1e-3:
                b.setStyleSheet("background:#aa44ff;color:#fff;border-color:#aa44ff;font-weight:bold;padding:0;min-height:0px;")
            else:
                b.setStyleSheet("padding:0;min-height:0px;font-size:11px;")
        if self._rt_active():
            self.rt.set_bpm(self.bpm * self.tempo_mult)

    def _set_fx(self, n, v):
        self.audio.set_effect(n.lower(), v)
        if self.rt is not None:
            self.rt.set_effects(
                reverb=self.fx_sliders["Reverb"].value(),
                delay=self.fx_sliders["Delay"].value(),
                pitch=self.fx_sliders["Pitch"].value(),
                volume=self.fx_sliders["Volume"].value(),
            )

    def _toggle_inst(self, iid, v):
        inst = next((i for i in INSTRUMENTS if i["id"] == iid), None)
        if inst:
            inst["active"] = bool(v)
        self._sync_rt()

    def _set_inst_vol(self, iid, v):
        inst = next((i for i in INSTRUMENTS if i["id"] == iid), None)
        if inst:
            inst["vol"] = v
        if iid in self.inst_rows:
            self.inst_rows[iid].set_vol(v)
        self._sync_rt()

    def play_inst_now(self, iid, bol=None):
        inst = next((i for i in INSTRUMENTS if i["id"] == iid), None)
        vol = inst["vol"] if inst else 75
        if bol is None and iid in self.inst_rows:
            bol = self.inst_rows[iid].current_bol()
        if self._rt_active():
            self.rt.trigger(iid, velocity=vol / 100.0, pitch_st=self.fx_sliders["Pitch"].value(), bol=bol)
        else:
            self.audio.play_sound(
                iid, vol,
                self.fx_sliders["Reverb"].value(),
                self.fx_sliders["Pitch"].value(),
                delay_pct=self.fx_sliders["Delay"].value(),
                bol=bol,
            )
        if iid in self.inst_rows:
            self.inst_rows[iid].meter.setValue(min(100, vol))
            QTimer.singleShot(140, self._fade_meters)

    def _apply_taal(self, name, pat):
        target_iid = "dhol" if name == "Bhangra" else "tabla"
        self._ensure_track_in_rack(target_iid)
        if target_iid in self.inst_rows:
            row = self.inst_rows[target_iid]
            preset_key = TAAL_TO_TABLA_PRESET.get(name)
            if target_iid == "tabla" and preset_key and preset_key in INST_PATTERNS.get("tabla", {}):
                pr = INST_PATTERNS["tabla"][preset_key]
                row.apply_bol_pattern(pr["bols"], matra=pr["matra"], preset_name=preset_key)
            elif target_iid == "dhol" and "Bhangra 16M (Mid Tor)" in INST_PATTERNS.get("dhol", {}):
                pr = INST_PATTERNS["dhol"]["Bhangra 16M (Mid Tor)"]
                row.apply_bol_pattern(pr["bols"], matra=pr["matra"], preset_name="Bhangra 16M (Mid Tor)")
            else:
                row.set_pattern(pat)
            row.set_active(True)
        if hasattr(self, "multi_matrix"):
            self.multi_matrix.select_instrument(target_iid)
        self._sync_rt()
        if not self.is_playing:
            self.toggle_play()
        self._chat("AMRIT AI", f'🥁 Taal "{name}" — authentic {target_iid.title()} Bols & Matra loaded!', "#00aaff")

    def generate_track(self):
        """Genre-aware Multi-Bol & Per-Instrument Pattern groove generator."""
        genre = self.genre_cb.currentText()
        preset = GENRE_PRESETS.get(genre, GENRE_PRESETS["Desi Beat"])

        self._set_bpm(preset["bpm"])
        active_list = list(preset["active"])
        track_presets = preset.get("track_presets", {})

        # Ensure all instruments required by this Genre exist in the Channel Rack
        for iid in active_list:
            self._ensure_track_in_rack(iid)

        self.step_pitches.clear()
        for inst in INSTRUMENTS:
            iid = inst["id"]
            is_on = iid in active_list
            inst["active"] = is_on
            if iid in self.inst_rows:
                row = self.inst_rows[iid]
                row.set_active(is_on)
                if is_on:
                    p_name = track_presets.get(iid)
                    inst_pats = INST_PATTERNS.get(iid, {})
                    if p_name and p_name in inst_pats:
                        pr = inst_pats[p_name]
                        row.apply_bol_pattern(pr["bols"], matra=pr["matra"], preset_name=p_name)
                    elif inst_pats:
                        first_k = next(iter(inst_pats))
                        pr = inst_pats[first_k]
                        row.apply_bol_pattern(pr["bols"], matra=pr["matra"], preset_name=first_k)

        if hasattr(self, "multi_matrix"):
            # Switch to Ensemble Mix Mode so all genre instruments play together
            self.multi_matrix.solo_mode_btn.blockSignals(True)
            self.multi_matrix.solo_mode_btn.setChecked(False)
            self.multi_matrix.solo_selected_mode = False
            self.multi_matrix._style_solo_mode_btn()
            self.multi_matrix.solo_mode_btn.blockSignals(False)
            lead_iid = active_list[0] if active_list else "tabla"
            self.multi_matrix.select_instrument(lead_iid, auto_solo=False)

        self._sync_rt()
        if not self.is_playing:
            self.toggle_play()
        self._chat(
            "AMRIT AI",
            f'🎵 "{genre}" Multi-Bol arrangement generated ({self.bpm} BPM) — ਹਰ ਸਾਜ਼ ਆਪਣੇ ਵੱਖਰੇ ਪੈਟਰਨ ਅਤੇ ਬੋਲਾਂ ਤੇ ਚੱਲ ਰਿਹਾ ਹੈ!',
            "#00e676",
        )

    def randomize(self):
        """Musical Multi-Bol variation on currently active tracks (each instrument uses its own Bols)."""
        import random
        for iid, row in self.inst_rows.items():
            if not row.cb.isChecked():
                continue
            bols_avail = row.bols_list
            m = row.matra_steps
            new_bols = []
            for i in range(m):
                if i == 0:
                    new_bols.append(bols_avail[0])
                elif i % 4 == 0 and random.random() > 0.25:
                    new_bols.append(random.choice(bols_avail[:max(1, len(bols_avail)//2)]))
                elif i % 2 == 0 and random.random() > 0.45:
                    new_bols.append(random.choice(bols_avail))
                elif random.random() > 0.82:
                    new_bols.append(random.choice(bols_avail))
                else:
                    new_bols.append(None)
            row.apply_bol_pattern(new_bols, matra=m, preset_name="Custom")
        if hasattr(self, "multi_matrix"):
            self.multi_matrix.sync_from_inst_row()
        self._sync_rt()
        self._chat("AMRIT AI", "🎲 Multi-Bol Variation applied to active channels!", "#ffcc00")

    def evolve_track(self):
        import random
        for iid, row in self.inst_rows.items():
            if not row.cb.isChecked():
                continue
            cur_bols = row.get_bols()
            bols_avail = row.bols_list
            evolved = []
            for i, b in enumerate(cur_bols):
                if b and i % 4 != 0 and random.random() > 0.80:
                    evolved.append(random.choice(bols_avail) if random.random() > 0.5 else None)
                elif not b and i % 2 == 0 and random.random() > 0.84:
                    evolved.append(random.choice(bols_avail))
                else:
                    evolved.append(b)
            row.apply_bol_pattern(evolved, matra=row.matra_steps, preset_name="Custom")
        if hasattr(self, "multi_matrix"):
            self.multi_matrix.sync_from_inst_row()
        self._sync_rt()
        self._chat("AMRIT AI", "🧬 Multi-Bol Groove Evolved!", "#aa44ff")

    def clear_all(self):
        self.stop_all()
        self.step_pitches.clear()
        default_active = {"tabla"}
        for inst in INSTRUMENTS:
            inst["active"] = inst["id"] in default_active
            if inst["id"] in self.inst_rows:
                row = self.inst_rows[inst["id"]]
                row.m_btn.setChecked(False)
                row.s_btn.setChecked(False)
                row.set_active(inst["active"])
        self._load_default_patterns()
        self._sync_rt()
        self.chat.clear()
        self._chat("SYSTEM", "🔄 Sequencer reset to clean Tabla 16-Matra Keharwa (Solo Selected Saaj ON)", "#8b90b8")

    # ═══════ SECTIONS ════════════════════════════════════════════
    def __init_sections(self):
        if not hasattr(self, "_sections"):
            self._sections = {}

    def _save_section(self):
        self.__init_sections()
        name = self.section_cb.currentText()
        self._sections[name] = {
            iid: {
                "pat": row.get_pattern(),
                "bols": row.get_bols(),
                "matra": row.matra_steps,
                "active": row.cb.isChecked(),
            }
            for iid, row in self.inst_rows.items()
        }
        self.section_status.setText(f"✅ Saved: {name}")
        self._chat("SYSTEM", f'💾 Section "{name}" saved (with Bols & Matra)', "#8b90b8")

    def _load_section(self):
        self.__init_sections()
        name = self.section_cb.currentText()
        if name not in self._sections:
            self.section_status.setText(f"⚠️ {name} not saved yet")
            return
        for iid, data in self._sections[name].items():
            if iid in self.inst_rows:
                row = self.inst_rows[iid]
                if isinstance(data, dict):
                    row.set_matra_steps(data.get("matra", 16), notify=False)
                    row.set_pattern(data.get("pat", []), bols=data.get("bols"))
                    row.set_active(data.get("active", True))
                else:
                    row.set_pattern(data)
        self._sync_rt()
        self._chat("AMRIT AI", f'▶ Section "{name}" loaded', "#00e676")

    # ═══════ CLONE ═══════════════════════════════════════════════
    def _start_clone(self):
        self.clone_btn.setEnabled(False)
        self.clone_prog.setVisible(True)
        self.clone_prog.setValue(0)
        self.clone_status.setText("🎤 ਸੁਣ ਰਿਹਾ ਹਾਂ... 16 ਸਕਿੰਟ — ਮਿਊਜ਼ਿਕ ਵਜਾਓ!")
        self._chat("AMRIT AI", "🧬 16 sec listening... ਮਿਊਜ਼ਿਕ ਵਜਾਓ!", "#aa44ff")

        def _work():
            r = self.audio.analyze_and_clone(
                duration=16,
                progress_cb=lambda v: self._ui(lambda: self.clone_prog.setValue(v))
            )
            def _finish():
                if r:
                    self.clone_result = r
                    self._apply_clone(r)
                    self._after_clone(r)
                else:
                    self.clone_status.setText(
                        "⚠️ Mic ਨਹੀਂ ਮਿਲਿਆ — Mac System Settings → Privacy → Microphone ਚਾਲੂ ਕਰੋ"
                    )
                self.clone_btn.setEnabled(True)
                self.clone_prog.setVisible(False)
            self._ui(_finish)

        threading.Thread(target=_work, daemon=True).start()

    @Slot(object)
    def _run_on_ui(self, fn):
        try:
            fn()
        except Exception as e:
            print(f"[UI] {e}")

    def _ui(self, fn):
        self._ui_sig.emit(fn)

    def _apply_clone(self, r, variation_idx=-1):
        bpm   = r.get("bpm", 90)
        insts = r.get("active_instruments", [])

        if variation_idx >= 0:
            vars_ = r.get("variations", [])
            pats  = vars_[variation_idx] if variation_idx < len(vars_) else r.get("patterns", {})
        else:
            pats = r.get("patterns", {})

        # Map legacy clone instrument names to Multi-Bol catalog IDs
        alias_map = {"kick": "drums", "snare": "drums", "hihat": "drums", "clap": "drums",
                     "chords": "harmonium", "melody": "bansuri"}
        mapped_insts = []
        mapped_pats = {}
        for iid in insts:
            tid = alias_map.get(iid, iid)
            if tid not in mapped_insts:
                mapped_insts.append(tid)
            if iid in pats and tid not in mapped_pats:
                mapped_pats[tid] = pats[iid]

        for tid in mapped_insts:
            self._ensure_track_in_rack(tid)

        self._set_bpm(bpm)

        for inst in INSTRUMENTS:
            iid = inst["id"]
            is_on = iid in mapped_insts
            inst["active"] = is_on
            if iid in self.inst_rows:
                self.inst_rows[iid].set_active(is_on)
                if iid in mapped_pats:
                    self.inst_rows[iid].set_pattern(mapped_pats[iid])

        self._sync_rt()
        raag  = r.get("raag", "")
        taal  = r.get("taal", "")
        swars = r.get("swars", [])
        info  = f"BPM:{bpm}"
        if taal:
            info += f" | Taal:{taal}"
        if raag and raag not in ("Unknown", ""):
            info += f" | Raag:{raag}"
        if swars:
            info += f"\nSwars: {' '.join(str(s) for s in swars[:7])}"

        self._chat("AMRIT AI", f"🧬 {info}", "#aa44ff")
        if not self.is_playing:
            self.toggle_play()

    def _after_clone(self, r):
        active = ", ".join(r.get("active_instruments", []))
        self.clone_status.setText(f"✅ BPM~{r.get('bpm','?')} | {active}")
        self._chat(
            "AMRIT AI",
            f"🧬 Clone done!\n• BPM: ~{r.get('bpm','?')}\n• Instruments: {active}\n• 3 variations ready (A, B, C)",
            "#aa44ff",
        )

    def _apply_variation(self, idx):
        if self.clone_result is None:
            self._chat("AMRIT AI", "ਪਹਿਲਾਂ Clone ਕਰੋ!", "#ff8800")
            return
        name = ["Original", "A", "B", "C"][idx + 1]
        self._apply_clone(self.clone_result, idx)
        self._chat("AMRIT AI", f"🎵 Variation {name} loaded!", "#00aaff")

    # ═══════ SOUNDS ══════════════════════════════════════════════
    def _load_sounds_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(self, "ਸਾਊਂਡ ਫਾਈਲਾਂ", "", "Audio (*.wav *.mp3 *.ogg)")
        loaded = []
        for f in files:
            name = os.path.splitext(os.path.basename(f))[0].lower()
            matched = next((i["id"] for i in INSTRUMENTS if i["id"] in name or name in i["id"]), name)
            if self.audio.load_sample(matched, f):
                loaded.append(f"{matched}←{os.path.basename(f)}")
                if self.rt is not None and matched in self.audio.samples:
                    try:
                        import pygame
                        arr = pygame.sndarray.array(self.audio.samples[matched]).astype(np.float32)
                        arr = arr.mean(axis=1) if arr.ndim > 1 else arr
                        self.rt.load_sample(matched, arr / 32768.0)
                    except Exception:
                        pass
        if loaded:
            self._refresh_sample_list()
            self.sounds_lbl.setText(f"✅ {len(loaded)} loaded ({len(self.audio.samples)} total)")
            self._chat("AMRIT AI", f"✅ {len(loaded)} sounds loaded:\n" + "\n".join(loaded), "#00e676")

    def _refresh_sample_list(self):
        if hasattr(self, "sample_list"):
            smp = list(self.audio.samples.keys())
            syn = [k for k in SYNTH if k not in smp]
            self.sample_list.setPlainText(
                "SAMPLES:\n" + ("\n".join(smp) if smp else "none") +
                "\n\nSYNTH FALLBACK:\n" + "\n".join(syn[:6])
            )

    def _toggle_rec(self, on):
        if on:
            path = os.path.join(os.path.expanduser("~"), f"amrit_{int(time.time())}.wav")
            self.audio.start_recording(path)
            self._rec_path = path
            self.rec_btn.setProperty("recording", "true")
            self._chat("SYSTEM", f"⏺ Recording: {os.path.basename(path)}", "#ff3366")
        else:
            self.audio.stop_recording()
            self.rec_btn.setProperty("recording", "false")
            self._chat("SYSTEM", "✅ Recording saved!", "#00e676")
            if self.editor_panel and hasattr(self, "_rec_path"):
                try:
                    from audio_editor import AudioEditor
                    ed = AudioEditor()
                    ed.load(self._rec_path)
                    self.editor_panel.load_array(ed.audio, ed._sr, "recording")
                    self._chat("SYSTEM", "✂️ Recording → Editor tab ਵਿੱਚ ਭੇਜਿਆ", "#00aaff")
                except Exception:
                    pass

    def _export(self):
        """Export either active Editor audio or bounce the Step Sequencer mix to WAV/MP3/OGG."""
        p, _ = QFileDialog.getSaveFileName(
            self, "Export Audio",
            os.path.expanduser("~/amrit_mix.wav"),
            "WAV (*.wav);;MP3 (*.mp3);;OGG (*.ogg)"
        )
        if not p:
            return
        if (self.editor_panel and
                getattr(self.editor_panel, "_editor", None) and
                self.editor_panel._editor.audio is not None):
            try:
                out = self.editor_panel._editor.export(p)
                self._chat("AMRIT AI", f"✅ Editor export: {os.path.basename(out)}", "#00e676")
                return
            except Exception as e:
                self._chat("AMRIT AI", f"⚠️ Editor export: {e}", "#ff8800")

        # Bounce current Sequencer groove via RealtimeEngine offline bounce
        try:
            eng = RealtimeEngine(blocksize=256)
            eng.load_kit()
            pats, gains, bols, layas = self._rt_patterns()
            eng.track_gain.update(gains)
            eng.set_effects(
                reverb=self.fx_sliders["Reverb"].value(),
                delay=self.fx_sliders["Delay"].value(),
                pitch=self.fx_sliders["Pitch"].value(),
                volume=self.fx_sliders["Volume"].value(),
            )
            eng.load_pattern(
                pats,
                bpm=self.bpm * self.tempo_mult,
                step_pitches=self.step_pitches,
                step_bols=bols,
                track_laya=layas,
            )
            eng.bounce(bars=4, path=p)
            self._chat("AMRIT AI", f"✅ Sequencer 4-bar mix exported: {os.path.basename(p)}", "#00e676")
            return
        except Exception:
            pass

        self.audio.export(p)
        self._chat("AMRIT AI", f"✅ Exported: {os.path.basename(p)}", "#00e676")

    # ═══════ LYRICS ══════════════════════════════════════════════
    def _gen_lyrics(self):
        topic = self.ly_prompt.text().strip() or "ਮੋਹੱਬਤ"
        self.lyrics_out.setPlainText("✨ Generating...")
        self._chat("AMRIT AI", "✨ Lyrics generate ਕਰ ਰਿਹਾ ਹਾਂ...", "#aa44ff")

        def _work():
            r = self.lyrics.generate(
                topic, style=self.ly_style.currentText(),
                language=self.ly_lang.currentText().split(" ")[0],
                bpm=self.bpm, mood=self.ly_mood.currentText()
            )
            return r.get("full_text", "Error")

        self.lyrics_worker = AIWorker(_work)
        self.lyrics_worker.done.connect(lambda t: (
            self.lyrics_out.setPlainText(t),
            self._chat("AMRIT AI", "✅ Lyrics ready!", "#00e676")
        ))
        self.lyrics_worker.start()

    def _suggest_words(self):
        line = self.word_inp.text().strip()
        if not line:
            return
        def _w():
            words = self.lyrics.suggest_words(line, self.genre_cb.currentText())
            return "  |  ".join(words)
        w = AIWorker(_w)
        w.done.connect(lambda t: self.suggest_lbl.setText("💡 " + t))
        w.start()

    def _translate_lyrics(self):
        text = self.lyrics_out.toPlainText()
        if not text or len(text) < 10:
            return
        lang = "English" if "Punjabi" in self.ly_lang.currentText() else "Punjabi"
        self._chat("AMRIT AI", f"🔄 Translating to {lang}...", "#8b90b8")
        def _w():
            return self.lyrics.translate(text, lang)
        w = AIWorker(_w)
        w.done.connect(lambda t: (self.lyrics_out.setPlainText(t), self._chat("AMRIT AI", "✅ Translated!", "#00e676")))
        w.start()

    def _export_lyrics(self):
        p, _ = QFileDialog.getSaveFileName(self, "Export Lyrics", os.path.expanduser("~"), "Text (*.txt)")
        if p:
            self.lyrics.export_txt({"full_text": self.lyrics_out.toPlainText()}, p)
            self._chat("AMRIT AI", f"💾 Lyrics saved: {p}", "#00e676")

    # ═══════ ADD & DELETE INSTRUMENT TRACKS ══════════════════════
    def _ensure_track_in_rack(self, iid):
        if iid in self.inst_rows:
            return self.inst_rows[iid]
        cat = next((dict(x) for x in INSTRUMENT_CATALOG if x["id"] == iid), None)
        if not cat:
            return None
        cat["active"] = True
        INSTRUMENTS.append(cat)
        row = InstRow(
            cat, self.play_inst_now, self._set_inst_vol,
            self._toggle_inst, self._update_solo_states,
            on_delete=self._delete_instrument, on_changed=self._sync_rt
        )
        self.seq_vbox.insertWidget(max(0, self.seq_vbox.count() - 2), row)
        self.inst_rows[iid] = row
        self.meters[iid] = row.meter
        inst_pats = INST_PATTERNS.get(iid, {})
        if inst_pats:
            first_k = next(iter(inst_pats))
            pr = inst_pats[first_k]
            row.apply_bol_pattern(pr["bols"], matra=pr["matra"], preset_name=first_k)
        return row

    def _add_instrument(self):
        from PySide6.QtWidgets import QInputDialog
        import random
        sel_id = self.add_inst_cb.currentData() if hasattr(self, "add_inst_cb") else "__custom__"
        if sel_id and sel_id != "__custom__":
            if sel_id in self.inst_rows:
                row = self.inst_rows[sel_id]
                row.set_active(True)
                self._sync_rt()
                self._chat("AMRIT AI", f"✅ {row.inst['name']} track enabled in Channel Rack!", "#00e676")
                return
            row = self._ensure_track_in_rack(sel_id)
            if row is not None:
                self._sync_rt()
                self._chat(
                    "AMRIT AI",
                    f"✅ {row.inst['name']} ({row.inst.get('punjabi','')}) added with {len(row.bols_list)} Bols/Swars!",
                    "#00e676",
                )
                return

        name, ok = QInputDialog.getText(self, "ਨਵਾਂ ਸਾਜ਼ (Add Custom Instrument)", "Instrument name (e.g. Algoze, Sarangi, Rabab):")
        if ok and name.strip():
            name = name.strip()
            iid = name.lower().replace(" ", "_")
            if iid in self.inst_rows:
                self.inst_rows[iid].set_active(True)
                return
            col = f"#{random.randint(90,255):02x}{random.randint(120,255):02x}{random.randint(100,255):02x}"
            inst = {
                "id": iid, "name": name[:11], "punjabi": name, "color": col,
                "vol": 72, "active": True, "matra": 16, "laya": 1.0,
                "bols": ["Sa", "Re", "Ga", "Ma", "Pa", "Dha", "Ni", "Ṡa"],
            }
            INSTRUMENTS.append(inst)
            row = InstRow(
                inst, self.play_inst_now, self._set_inst_vol,
                self._toggle_inst, self._update_solo_states,
                on_delete=self._delete_instrument, on_changed=self._sync_rt
            )
            row.apply_bol_pattern(["Sa", None, "Ga", None, "Pa", None, "Ga", None] * 2, matra=16, preset_name="Custom")
            self.seq_vbox.insertWidget(max(0, self.seq_vbox.count() - 2), row)
            self.inst_rows[iid] = row
            self.meters[iid] = row.meter
            self._sync_rt()
            self._chat("AMRIT AI", f"✅ Custom instrument '{name}' added to Channel Rack!", "#00e676")

    def _delete_instrument(self, iid):
        if len(self.inst_rows) <= 1:
            self._chat("AMRIT AI", "⚠️ ਘੱਟੋ-ਘੱਟ ਇੱਕ ਸਾਜ਼ ਰੱਖਣਾ ਜ਼ਰੂਰੀ ਹੈ (At least 1 track required)!", "#ff8800")
            return
        row = self.inst_rows.pop(iid, None)
        self.meters.pop(iid, None)
        self.step_pitches.pop(iid, None)
        INSTRUMENTS[:] = [x for x in INSTRUMENTS if x["id"] != iid]
        if row is not None:
            name = row.inst.get("name", iid)
            self.seq_vbox.removeWidget(row)
            row.deleteLater()
            self._sync_rt()
            self._chat("AMRIT AI", f"🗑 Removed '{name}' track from Channel Rack (ਵਾਪਸ ਜੋੜਨ ਲਈ ਹੇਠੋਂ + ਸਾਜ਼ ਐਡ ਕਰੋ ਵਰਤੋ)", "#ff8800")

    # ═══════ CHAT ════════════════════════════════════════════════
    def _chat(self, sender, txt, col="#e4e6f2"):
        if hasattr(self, "chat"):
            self.chat.append(
                f'<span style="color:{col};font-weight:bold;">[{sender}]</span> '
                f'<span style="color:#c8cbe0;">{txt.replace(chr(10),"<br>")}</span>'
            )

    def _send(self):
        txt = self.inp.text().strip()
        if not txt:
            return
        self.inp.clear()
        self._chat("YOU", txt, "#ff3366")
        if not self._local_cmd(txt.lower(), txt):
            self._chat("AMRIT AI", "ਸੋਚ ਰਿਹਾ ਹਾਂ...", "#8b90b8")
            self.ai_worker = AIWorker(self.ai.chat, txt)
            self.ai_worker.done.connect(lambda r: (self._chat("AMRIT AI", r, "#00e676"), self._local_cmd(r.lower(), r)))
            self.ai_worker.start()

    def _local_cmd(self, t, orig):
        import re
        m = re.search(r'bpm\s*(\d+)|(\d+)\s*bpm', t)
        if m:
            self._set_bpm(int(m.group(1) or m.group(2)))
            self._chat("AMRIT AI", f"✅ BPM:{self.bpm}", "#ffcc00")
            return True
        if re.search(r'2x|speed.{0,4}2|double', t):
            self._set_tempo(2.0); self._chat("AMRIT AI", "⚡ 2x", "#ff8800"); return True
        if re.search(r'1\.5x|speed.{0,4}1\.5', t):
            self._set_tempo(1.5); self._chat("AMRIT AI", "⚡ 1.5x", "#ff8800"); return True
        if re.search(r'half|adha|½', t):
            self._set_tempo(0.5); self._chat("AMRIT AI", "🐢 ½x", "#00aaff"); return True
        if re.search(r'\b1x\b|normal', t):
            self._set_tempo(1.0); self._chat("AMRIT AI", "▶ 1x", "#00e676"); return True
        for inst in list(INSTRUMENTS) + [c for c in INSTRUMENT_CATALOG if c["id"] not in self.inst_rows]:
            n = inst["name"].lower(); iid = inst["id"]
            if iid not in t and n not in t:
                continue
            vm = re.search(rf'(?:{iid}|{n}).{{0,12}}(?:vol|volume)\s*(\d+)|(?:vol|volume)\s*(\d+).{{0,12}}(?:{iid}|{n})', t)
            if vm:
                self._ensure_track_in_rack(iid)
                self._set_inst_vol(iid, int(vm.group(1) or vm.group(2)))
                self._chat("AMRIT AI", f"🔊 {inst['name']} vol:{vm.group(1) or vm.group(2)}", "#00aaff")
                return True
            if re.search(r'\bdelete\b|remove|ਹਟਾਓ', t):
                self._delete_instrument(iid)
                return True
            if re.search(r'\bon\b|ਚਾਲੂ|add|play', t):
                row = self._ensure_track_in_rack(iid)
                inst["active"] = True
                if row:
                    row.set_active(True)
                self._sync_rt()
                self._chat("AMRIT AI", f"✅ {inst['name']} ON", "#00e676")
                return True
            if re.search(r'\boff\b|ਬੰਦ|mute', t):
                inst["active"] = False
                if iid in self.inst_rows:
                    self.inst_rows[iid].set_active(False)
                self._sync_rt()
                self._chat("AMRIT AI", f"🔇 {inst['name']} OFF", "#ff8800")
                return True
        for nm, pt in TAAL_PATTERNS_32.items():
            if nm.lower() in t:
                self._apply_taal(nm, pt)
                return True
        m = re.search(r'reverb\s*(\d+)', t)
        if m:
            self.fx_sliders["Reverb"].setValue(int(m.group(1)))
            self._chat("AMRIT AI", f"🌊 Reverb:{m.group(1)}", "#00aaff")
            return True
        if re.search(r'clone|ਕਲੋਨ', t):
            self._start_clone(); return True
        if re.search(r'variation\s*a|var.*\ba\b', t):
            self._apply_variation(0); return True
        if re.search(r'variation\s*b|var.*\bb\b', t):
            self._apply_variation(1); return True
        if re.search(r'variation\s*c|var.*\bc\b', t):
            self._apply_variation(2); return True
        if re.search(r'lyrics|ਲਿਰਿਕਸ|ਗੀਤ\s*ਲਿਖ', t):
            topic = re.sub(r'lyrics|ਲਿਰਿਕਸ|ਗੀਤ\s*ਲਿਖ|generate|ਬਾਰੇ', '', orig).strip() or "ਮੋਹੱਬਤ"
            self.ly_prompt.setText(topic)
            self._gen_lyrics()
            self._switch_to_tab_title("🎤 Lyrics AI")
            return True
        if re.search(r'\bplay\b|ਵਜਾਉ|start', t):
            if not self.is_playing:
                self.toggle_play()
            self._chat("AMRIT AI", "▶ Playing", "#00e676")
            return True
        if re.search(r'\bstop\b|ਬੰਦ|ਰੋਕੋ', t):
            self.stop_all()
            self._chat("AMRIT AI", "⏹ Stopped", "#ff8800")
            return True
        if re.search(r'bhangra', t):
            self.genre_cb.setCurrentText("Bhangra")
            self.generate_track()
            return True
        if re.search(r'generate|ਜੈਨਰੇਟ', t):
            self.generate_track(); return True
        if re.search(r'random|ਰੈਂਡਮ', t):
            self.randomize(); return True
        return False

    def _voice(self):
        try:
            import speech_recognition as sr
            self._chat("SYSTEM", "🎤 ਸੁਣ ਰਿਹਾ ਹਾਂ...", "#aa44ff")
            def _l():
                rec = sr.Recognizer()
                with sr.Microphone() as src:
                    rec.adjust_for_ambient_noise(src, 0.5)
                    try:
                        audio = rec.listen(src, timeout=6, phrase_time_limit=7)
                        txt = rec.recognize_google(audio, language="pa-IN")
                        self._ui(lambda: (self.inp.setText(txt), self._send()))
                    except Exception as e:
                        msg = f"⚠️ {e}"
                        self._ui(lambda: self._chat("SYSTEM", msg, "#ff8800"))
            threading.Thread(target=_l, daemon=True).start()
        except ImportError:
            self._chat("AMRIT AI", "pip install SpeechRecognition", "#ff8800")

    # ═══════ DEFAULTS ════════════════════════════════════════════
    def _load_default_patterns(self):
        """
        Load distinct, authentic Multi-Bol patterns for every instrument in the rack!
        • Tabla: Laggi ('Dhin · Dhin · Dha · Dha · Dage Na Te · Nak · Dina ·')
        • Tanpura 4-String: 'Pa · · · Sa1 · · · Sa2 · · · Ṣa · · ·'
        • Harmonium: 'Sa · · · Re · Ga · Pa · · · Ga · Re ·'
        • Guitar: 'Maj · · Chuck · · Maj · Min · · Chuck · · Pa ·'
        • Mandolin: '· · Pa · Ga · Re · · · Dha · Pa · Ga ·'
        • Dhol, Casio, Sitar, Dholki, Drums: each pre-loaded with its own unique pattern!
        """
        for iid, row in self.inst_rows.items():
            inst_pats = INST_PATTERNS.get(iid, {})
            if inst_pats:
                first_name = next(iter(inst_pats))
                pr = inst_pats[first_name]
                row.apply_bol_pattern(pr["bols"], matra=pr.get("matra", 16), preset_name=first_name)
            else:
                row.set_pattern([0] * 16)
        if hasattr(self, "multi_matrix"):
            self.multi_matrix.rebuild_saaj_pills()
            self.multi_matrix.select_instrument("tabla", auto_solo=True)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = AmritStudio()
    w.show()
    sys.exit(app.exec())
