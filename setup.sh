#!/bin/bash
# Amrit Virasat Studio — one-time setup (safe to run again).   ਇੱਕ ਵਾਰ ਚਲਾਓ (ਦੁਬਾਰਾ ਚਲਾਉਣਾ ਸੁਰੱਖਿਅਤ):  ./setup.sh
#   1. Python environment (.venv) — created if missing           · .venv ਨਾ ਹੋਵੇ ਤਾਂ ਬਣਾਉਂਦਾ
#   2. Python libraries from requirements.txt                       · libraries
#   3. ffmpeg, yt-dlp, deno with Homebrew (if missing)              · ਬਾਹਰੀ ਔਜ਼ਾਰ
#   4. Full health check: tools/doctor.py → doctor_report.txt       · ਪੂਰੀ ਜਾਂਚ
# Deletes nothing. · ਕੁਝ ਨਹੀਂ ਮਿਟਾਉਂਦਾ.
cd "$(dirname "$0")" || exit 1

pick_python() {
    for p in /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 /usr/local/bin/python3.12 \
             /usr/local/bin/python3.11 python3.12 python3.11 python3.13 python3; do
        if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
            echo "$p"; return 0
        fi
    done
    return 1
}

echo "━━━ 1. Python environment ━━━"
if [ ! -x .venv/bin/python ]; then
    BASE=$(pick_python) || { echo "❌ Python 3.9+ not found. Install it: brew install python@3.12"; exit 1; }
    echo "📦 Creating .venv with $($BASE -V 2>&1) …"
    "$BASE" -m venv .venv || exit 1
fi
PY=.venv/bin/python
echo "✅ $($PY -V 2>&1)  (.venv)"

echo
echo "━━━ 2. Libraries ━━━"
$PY -m pip install --upgrade pip >/dev/null 2>&1
if ! $PY -m pip install -r requirements.txt; then
    echo "⚠️  Some libraries did not install — see the red error above. The check below still runs."
    echo "    ਕੁਝ libraries ਨਹੀਂ ਲੱਗੀਆਂ — ਉੱਪਰ ਲਾਲ ਗ਼ਲਤੀ ਵੇਖੋ।"
fi

echo
echo "━━━ 3. External tools (ffmpeg, yt-dlp, deno) ━━━"
if command -v brew >/dev/null 2>&1; then
    for t in ffmpeg yt-dlp deno; do
        if command -v "$t" >/dev/null 2>&1; then
            echo "✅ $t"
        else
            echo "📦 brew install $t …"
            brew install "$t" || echo "⚠️  $t did not install — later: brew install $t"
        fi
    done
else
    echo "⚠️  Homebrew not found (https://brew.sh). Without ffmpeg / yt-dlp / deno parts of Media Lab, Voice Rescue"
    echo "    and the platform pack will not work. · Homebrew ਤੋਂ ਬਿਨਾਂ ਕੁਝ ਹਿੱਸੇ ਨਹੀਂ ਚੱਲਣਗੇ."
fi

echo "   Optional, for scanned PDFs/images in the 📓 Notebook (~600 MB of language data):"
echo "   brew install tesseract tesseract-lang"

echo
echo "━━━ 4. Health check ━━━"
$PY tools/doctor.py

echo
echo "✅ Done. Start the Studio:   ./run_virasat.sh"
echo "   ਪੂਰਾ। Studio ਚਲਾਓ:      ./run_virasat.sh"
echo "   Guide: README.md"
