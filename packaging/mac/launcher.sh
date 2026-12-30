#!/bin/bash
# Amrit Virasat.app → Contents/MacOS/AmritVirasat
# The .app carries the code and uv. The Studio writes next to its code and installs optional AI with pip, so it
# runs from a writable home: ~/Library/Application Support/Amrit Virasat/ (app/, venv/, python/, bin/, logs/).
#   first launch / new version → copy code (user data inside app/ is kept: no --delete)
#   no venv / requirements changed → first_run.py window: Python 3.12 + libraries + ffmpeg (one time)
#   then → venv/bin/python main_v5.py
# VIRASAT_HOME overrides the home (tests). VIRASAT_SETUP_ONLY=1 stops after setup (tests).
RES="$(cd "$(dirname "$0")/../Resources" && pwd)"
HOME_DIR="${VIRASAT_HOME:-$HOME/Library/Application Support/Amrit Virasat}"
APP="$HOME_DIR/app"
VENV="$HOME_DIR/venv"
UV="$RES/bin/uv"
VERSION="$(cat "$RES/VERSION")"
mkdir -p "$HOME_DIR/logs" "$HOME_DIR/bin"
LOG="$HOME_DIR/logs/launch.log"
exec >>"$LOG" 2>&1
echo "== $(date '+%Y-%m-%d %H:%M:%S') launch $VERSION"

export PATH="$HOME_DIR/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export UV_PYTHON_INSTALL_DIR="$HOME_DIR/python"
export UV_CACHE_DIR="$HOME_DIR/uv-cache"
export UV_PYTHON_PREFERENCE=only-managed       # never pick up a Homebrew/system Python: same Python for everyone

alert() {
  echo "ERROR: $1"
  [ -n "$VIRASAT_SETUP_ONLY" ] && return
  /usr/bin/osascript -e "display alert \"Amrit Virasat could not start\" message \"$1

Log: $LOG\" as critical" >/dev/null 2>&1
}

# 1. code
if [ "$(cat "$APP/.bundle_version" 2>/dev/null)" != "$VERSION" ]; then
  echo "copying code $VERSION"
  mkdir -p "$APP" && rsync -a "$RES/app/" "$APP/" && echo "$VERSION" > "$APP/.bundle_version" \
    || { alert "Copying the Studio into $HOME_DIR failed."; exit 1; }
fi

# 2. Python + libraries + ffmpeg
REQ_HASH="$(shasum "$APP/requirements.txt" | cut -c1-16)"
if [ ! -x "$VENV/bin/python" ] || [ "$(cat "$VENV/.req_hash" 2>/dev/null)" != "$REQ_HASH" ]; then
  echo "installing (first run or new libraries)"
  [ -z "$VIRASAT_SETUP_ONLY" ] && /usr/bin/osascript -e 'display notification "First-time setup: getting Python (about a minute)…" with title "Amrit Virasat"' >/dev/null 2>&1
  "$UV" python install 3.12 || { alert "Downloading Python failed. Check the internet connection and open the app again."; exit 1; }
  BASE="$("$UV" python find 3.12)" || { alert "Python 3.12 was downloaded but cannot be found."; exit 1; }
  "$BASE" "$RES/first_run.py" --uv "$UV" --venv "$VENV" --app "$APP" --bin "$HOME_DIR/bin" \
    ${VIRASAT_SETUP_ONLY:+--no-window} || { alert "Installing the Studio's libraries failed."; exit 1; }
  echo "$REQ_HASH" > "$VENV/.req_hash"
fi

if [ -n "$VIRASAT_SETUP_ONLY" ]; then echo "setup only: done"; exit 0; fi

# 3. run (VIRASAT_APP_HOME tells the Studio it runs as the Mac download: narrators use this Python, not /usr/bin)
export VIRASAT_APP_HOME="$HOME_DIR"
cd "$APP" || exit 1
exec "$VENV/bin/python" "$RES/mac_identity.py" "$RES/AppIcon.icns" main_v5.py "$@"
