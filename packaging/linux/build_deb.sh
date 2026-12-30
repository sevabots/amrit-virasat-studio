#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
V="$(cat packaging/mac/VERSION)"
OUT="$PWD/dist"
STAGE="$OUT/linux-stage"
PKG="$STAGE/pkg"
rm -rf "$STAGE" && mkdir -p "$PKG/opt/amrit-virasat/app" "$PKG/usr/bin" "$PKG/usr/share/applications" "$PKG/usr/share/icons/hicolor/256x256/apps" "$PKG/DEBIAN"
git archive HEAD -- . ':(exclude)audiobooks' ':(exclude)books' ':(exclude)pro_outputs' ':(exclude)notebooks*' ':(exclude)test_artifacts' ':(exclude)_archive' ':(exclude).claude' ':(exclude)packaging' | tar -x -C "$PKG/opt/amrit-virasat/app"
cp packaging/linux/launcher.sh "$PKG/opt/amrit-virasat/launcher.sh"
cp packaging/linux/amrit-virasat.desktop "$PKG/usr/share/applications/amrit-virasat.desktop"
cp packaging/mac/first_run.py packaging/mac/VERSION "$PKG/opt/amrit-virasat/"
UV_BIN="${UV_BIN:-$(command -v uv)}"
cp "$UV_BIN" "$PKG/opt/amrit-virasat/uv" && chmod 755 "$PKG/opt/amrit-virasat/uv" "$PKG/opt/amrit-virasat/launcher.sh"
ln -s /opt/amrit-virasat/launcher.sh "$PKG/usr/bin/amrit-virasat"
cat > "$PKG/DEBIAN/control" <<CONTROL
Package: amrit-virasat
Version: $V
Section: sound
Priority: optional
Architecture: amd64
Maintainer: Seva Bots <hello@sevabots.com>
Depends: libc6, libasound2, libgl1, libegl1, libxkbcommon-x11-0, libdbus-1-3
Description: Punjabi-first desktop studio for music and audio
CONTROL
dpkg-deb --root-owner-group --build "$PKG" "$OUT/AmritVirasat-$V-Linux-amd64.deb"
echo "built $OUT/AmritVirasat-$V-Linux-amd64.deb"
