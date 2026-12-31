#!/usr/bin/env bash
# Add "Argo Notes" to the Ubuntu app menu. Remove with: ./install.sh --remove
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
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
