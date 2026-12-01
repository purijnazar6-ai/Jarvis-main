#!/bin/sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DATA_HOME=${XDG_DATA_HOME:-"$HOME/.local/share"}
APP_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/256x256/apps"

mkdir -p "$APP_DIR" "$ICON_DIR"
cp "$ROOT_DIR/jarvis_prototype/assets/butler-logo.png" "$ICON_DIR/butler.png"

python3 - "$ROOT_DIR" "$APP_DIR/butler.desktop" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1])
target = Path(sys.argv[2])
run = str(root / "run.sh").replace("\\", "\\\\").replace('"', '\\"')
entry = f'''[Desktop Entry]
Version=1.0
Type=Application
Name=B.U.T.L.E.R.
GenericName=Personal Assistant
Comment=Private desktop assistant and computer status
Exec="{run}"
Icon=butler
Terminal=false
Categories=Utility;Accessibility;
StartupWMClass=B.U.T.L.E.R.
'''
target.write_text(entry, encoding="utf-8")
target.chmod(0o644)
PY

echo "Installed B.U.T.L.E.R. in your application menu. Open it, then pin it to your taskbar or dock."
