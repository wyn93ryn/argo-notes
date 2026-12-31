#!/usr/bin/env bash
# Add "Argo Notes" to the apps of Linux or macOS. Remove with: ./install.sh --remove. On Windows: install.ps1
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
if [ "$(uname)" = Darwin ]; then
  app="$HOME/Applications/Argo Notes.app"
  if [ "${1:-}" = "--remove" ]; then
    rm -rf "$HOME/Applications/Argo Notes.app"
    echo "removed $app"; exit 0
  fi
  uv="$(command -v uv)" || { echo "install uv first: https://docs.astral.sh/uv/"; exit 1; }
  command -v pdftotext >/dev/null || echo "for PDFs: brew install poppler"
  (cd "$root" && "$uv" sync --quiet)
  mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
  cp "$root/assets/argo.icns" "$app/Contents/Resources/argo.icns"
  printf '#!/bin/bash\nexec %q %q "$@"\n' "$root/.venv/bin/python" "$root/app/argo_notes.py" > "$app/Contents/MacOS/argo-notes"
  chmod +x "$app/Contents/MacOS/argo-notes"
  cat > "$app/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Argo Notes</string>
<key>CFBundleIdentifier</key><string>io.github.wyn93ryn.argo-notes</string>
<key>CFBundleExecutable</key><string>argo-notes</string>
<key>CFBundleIconFile</key><string>argo</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.1.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>CFBundleURLTypes</key><array><dict>
<key>CFBundleURLName</key><string>Argo Notes</string>
<key>CFBundleURLSchemes</key><array><string>argo-notes</string></array>
</dict></array>
</dict></plist>
EOF
  # Let argo-notes:// addresses open Argo.
  /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$app" || echo "could not register argo-notes:// addresses"
  echo "installed $app"; exit 0
fi
entry="${XDG_DATA_HOME:-$HOME/.local/share}/applications/argo-notes.desktop"
refresh_apps() {
  if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$(dirname "$entry")" || echo "could not update the desktop database"
  fi
}
if [ "${1:-}" = "--remove" ]; then
  rm -f "$entry"
  if [ -d "$(dirname "$entry")" ]; then refresh_apps; fi
  echo "removed $entry"; exit 0
fi
uv="$(command -v uv)" || { echo "install uv first: https://docs.astral.sh/uv/"; exit 1; }
command -v pdftotext >/dev/null || echo "for PDFs: sudo apt install poppler-utils"
(cd "$root" && "$uv" sync --quiet)
mkdir -p "$(dirname "$entry")"
cat > "$entry" <<EOF
[Desktop Entry]
Type=Application
Name=Argo Notes
Comment=AI, humanities, medicine and navigation notes
Exec="$uv" run --project "$root" python "$root/app/argo_notes.py" %u
Icon=$root/assets/pixel/logo.svg
Terminal=false
Categories=Education;
MimeType=x-scheme-handler/argo-notes;
EOF
# Let argo-notes:// addresses open Argo. Argo is installed even if this fails.
refresh_apps
if command -v xdg-mime >/dev/null; then
  xdg-mime default argo-notes.desktop x-scheme-handler/argo-notes || echo "could not set Argo for argo-notes:// addresses"
fi
echo "installed $entry"
