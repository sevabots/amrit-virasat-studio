#!/bin/bash
# Builds dist/Amrit Virasat.app and dist/AmritVirasat-<VERSION>-arm64.dmg from the COMMITTED code (git archive HEAD).
# Personal/working data never goes in: audiobooks/, notebooks*/, test_artifacts/, _archive/.
# Signed ad hoc (like Seva Bots): not notarized, so users press "Open Anyway" in Privacy & Security once.
# Check: .venv/bin/python -m pytest -q tools/test_mac_package.py   (VIRASAT_E2E=1 for a real first-run install)
set -euo pipefail
cd "$(dirname "$0")/../.."
V="$(cat packaging/mac/VERSION)"
APP="dist/Amrit Virasat.app"
RES="$APP/Contents/Resources"
rm -rf "$APP" dist/dmg_stage
mkdir -p "$APP/Contents/MacOS" "$RES/app" "$RES/bin"

git diff --quiet HEAD -- . ':(exclude)dist' || echo "note: uncommitted changes are NOT in the build (it uses HEAD)"
git archive HEAD -- . ':(exclude)audiobooks' ':(exclude)books' ':(exclude)pro_outputs' ':(exclude)notebooks*' ':(exclude)test_artifacts' ':(exclude)_archive' ':(exclude).claude' ':(exclude)packaging' \
  ':(exclude)profile_update.bundle' | tar -x -C "$RES/app"

cp packaging/mac/launcher.sh "$APP/Contents/MacOS/AmritVirasat"
cp packaging/mac/first_run.py "$RES/first_run.py"
cp packaging/mac/mac_identity.py "$RES/mac_identity.py"
cp packaging/mac/VERSION "$RES/VERSION"
chmod +x "$APP/Contents/MacOS/AmritVirasat"
UV_BIN="${UV_BIN:-$(command -v uv)}"
cp "$UV_BIN" "$RES/bin/uv" && chmod +x "$RES/bin/uv"
.venv/bin/python packaging/mac/make_icon.py dist/icon >/dev/null && cp dist/icon/AppIcon.icns "$RES/AppIcon.icns"

cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Amrit Virasat</string>
  <key>CFBundleDisplayName</key><string>Amrit Virasat</string>
  <key>CFBundleIdentifier</key><string>com.sevabots.virasat</string>
  <key>CFBundleExecutable</key><string>AmritVirasat</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$V</string>
  <key>CFBundleVersion</key><string>$V</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.music</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSMicrophoneUsageDescription</key><string>Amrit Virasat records your voice and instruments when you press record.</string>
  <key>NSHumanReadableCopyright</key><string>Licensed under Apache-2.0. sevabots.com</string>
</dict>
</plist>
EOF

codesign --force --deep -s - "$APP"
codesign --verify --deep --strict "$APP"

mkdir -p dist/dmg_stage
cp -R "$APP" dist/dmg_stage/
ln -s /Applications dist/dmg_stage/Applications
DMG="dist/AmritVirasat-$V-arm64.dmg"
rm -f "$DMG"
hdiutil create -quiet -volname "Amrit Virasat $V" -srcfolder dist/dmg_stage -ov -format UDZO "$DMG"
rm -rf dist/dmg_stage
echo "built $APP and $DMG ($(du -h "$DMG" | cut -f1))"
