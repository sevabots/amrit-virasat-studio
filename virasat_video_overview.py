# -*- coding: utf-8 -*-
"""ਪੁਲ-ਫਾਈਲ (compatibility bridge) — ਅਸਲ ਕੋਡ: engines/virasat/virasat_video_overview.py
agentic_os ਇਸ ਨੂੰ ਪੁਰਾਣੇ ਰਸਤੇ ~/Amrit_Virasat/virasat_video_overview.py ਤੋਂ ਵਰਤਦਾ ਹੈ (import ਅਤੇ
`python3 ~/Amrit_Virasat/virasat_video_overview.py …` ਦੋਵੇਂ ਪਹਿਲਾਂ ਵਾਂਗ ਚੱਲਦੇ ਹਨ). ਇੱਥੇ ਕੋਡ ਨਾ ਲਿਖੋ —
ਬਦਲਾਅ engines/virasat/virasat_video_overview.py ਵਿੱਚ ਕਰੋ."""
import os as _os, sys as _sys
_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import amrit_paths as _ap  # noqa: E402
_ap.bridge(__name__, "engines/virasat/virasat_video_overview.py")
