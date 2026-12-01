#!/bin/sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_DIR="$ROOT_DIR/jarvis_prototype"
PYTHON=${PYTHON:-python3}
VENV="$APP_DIR/.venv"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "Python 3 is required. Install Python 3.10 or newer and try again." >&2
    exit 1
fi

PYTHON_VERSION=$("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])')
if ! "$PYTHON" -c 'import sys; raise SystemExit(sys.version_info < (3, 10))'; then
    echo "B.U.T.L.E.R. requires Python 3.10 or newer (found $PYTHON_VERSION)." >&2
    exit 1
fi

if [ ! -x "$VENV/bin/python" ]; then
    echo "Preparing B.U.T.L.E.R. environment..."
    "$PYTHON" -m venv "$VENV" || {
        echo "Could not create the virtual environment. Install your distribution's Python venv package:" >&2
        echo "  Debian/Ubuntu: sudo apt install python3-venv" >&2
        echo "  Fedora:        sudo dnf install python3" >&2
        echo "  Arch:          sudo pacman -S python" >&2
        echo "  openSUSE:      install Python 3 and your distribution's venv support" >&2
        exit 1
    }
fi

cd "$APP_DIR"

# Version and help are terminal-only and should work without desktop packages.
for arg in "$@"; do
    case "$arg" in
        --version|--help|-h)
            exec "$VENV/bin/python" -m butler "$@"
            ;;
    esac
done

# Headless or disconnected Linux sessions can still use the terminal assistant.
PLATFORM_NAME=$("$PYTHON" -c 'import platform; print(platform.system())')
if [ "$PLATFORM_NAME" = "Linux" ] && [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
    echo "No graphical display detected; starting B.U.T.L.E.R. in the terminal."
    exec "$VENV/bin/python" -m butler --local "$@"
fi

if ! "$VENV/bin/python" -c 'import tkinter' >/dev/null 2>&1; then
    echo "Tkinter is required for the desktop app. Install it with your package manager:" >&2
    echo "  Debian/Ubuntu: sudo apt install python3-tk" >&2
    echo "  Fedora:        sudo dnf install python3-tkinter" >&2
    echo "  Arch:          sudo pacman -S tk" >&2
    echo "  openSUSE:      search for the Tk package matching Python (for example python311-tk)" >&2
    exit 1
fi

if [ "$PLATFORM_NAME" = "Linux" ]; then
    if ! "$VENV/bin/python" -c 'import tkinter as tk; root = tk.Tk(); root.withdraw(); root.update_idletasks(); root.destroy()' >/dev/null 2>&1; then
        echo "The graphical display is unreachable; starting B.U.T.L.E.R. in the terminal."
        exec "$VENV/bin/python" -m butler --local "$@"
    fi
fi

exec "$VENV/bin/python" -m butler --local --gui "$@"
