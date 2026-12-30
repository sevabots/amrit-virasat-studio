#!/bin/sh
set -eu
ROOT=/opt/amrit-virasat
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/amrit-virasat"
APP="$DATA/app"
VENV="$DATA/venv"
BIN="$DATA/bin"
UV="$ROOT/uv"
VERSION="$(cat "$ROOT/VERSION")"
mkdir -p "$DATA/logs" "$BIN"
exec >>"$DATA/logs/launch.log" 2>&1
echo "== $(date '+%Y-%m-%d %H:%M:%S') launch $VERSION"
if [ "$(cat "$APP/.bundle_version" 2>/dev/null || true)" != "$VERSION" ]; then
  mkdir -p "$APP"
  cp -a "$ROOT/app/." "$APP/"
  echo "$VERSION" > "$APP/.bundle_version"
fi
export UV_PYTHON_INSTALL_DIR="$DATA/python" UV_CACHE_DIR="$DATA/uv-cache" UV_PYTHON_PREFERENCE=only-managed
REQ_HASH="$(sha256sum "$APP/requirements.txt" | cut -d' ' -f1)"
if [ ! -x "$VENV/bin/python" ] || [ "$(cat "$VENV/.req_hash" 2>/dev/null || true)" != "$REQ_HASH" ]; then
  "$UV" python install 3.12 || { echo 'Python download failed'; exit 1; }
  BASE="$("$UV" python find 3.12)"
  "$BASE" "$ROOT/first_run.py" --uv "$UV" --venv "$VENV" --app "$APP" --bin "$BIN"
  echo "$REQ_HASH" > "$VENV/.req_hash"
fi
export PATH="$BIN:$PATH" VIRASAT_APP_HOME="$DATA"
cd "$APP"
exec "$VENV/bin/python" main_v5.py "$@"
