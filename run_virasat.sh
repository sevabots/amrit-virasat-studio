#!/bin/bash
# Amrit Virasat Studio — start.   ਚਲਾਓ:  ./run_virasat.sh
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$DIR" || exit 1

if [ ! -x .venv/bin/python ]; then
    echo "❌ .venv not found — run ./setup.sh first.   ਪਹਿਲਾਂ ./setup.sh ਚਲਾਓ।"
    exit 1
fi
if ! .venv/bin/python -c "import PySide6" 2>/dev/null; then
    echo "❌ PySide6 is missing (the Studio moved from PyQt5 to PySide6) — run ./setup.sh once."
    echo "   PySide6 ਨਹੀਂ ਲੱਗਾ — ਇੱਕ ਵਾਰ ./setup.sh ਚਲਾਓ।"
    exit 1
fi

echo "🏛 Amrit Virasat Studio …"
exec .venv/bin/python main_v5.py "$@"
