#!/bin/sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PORT=${PORT:-3000}
APP_URL="http://127.0.0.1:$PORT"

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    echo "Node.js and npm are required. Install Node.js 20 or newer and try again." >&2
    exit 1
fi

BROWSER_BIN=${BUTLER_BROWSER:-}
if [ -z "$BROWSER_BIN" ]; then
    for browser in chromium chromium-browser google-chrome google-chrome-stable; do
        if command -v "$browser" >/dev/null 2>&1; then
            BROWSER_BIN=$(command -v "$browser")
            break
        fi
    done
fi
if [ -z "$BROWSER_BIN" ] || ! command -v "$BROWSER_BIN" >/dev/null 2>&1; then
    echo "A Chromium-based browser is required for the desktop app. Install Chromium for your system or set BUTLER_BROWSER." >&2
    exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
    echo "curl is required to check that the desktop app has started." >&2
    exit 1
fi

cd "$ROOT_DIR"
if [ ! -d node_modules ] || ! npm ls --depth=0 >/dev/null 2>&1; then
    echo "Installing B.U.T.L.E.R. dependencies..."
    npm install --no-package-lock
fi

export PORT HOST=127.0.0.1
STATE_HOME=${XDG_STATE_HOME:-"$HOME/.local/state"}
LOG_DIR="$STATE_HOME/butler"
mkdir -p "$LOG_DIR"
PROFILE_DIR=$(mktemp -d "${TMPDIR:-/tmp}/butler-chromium-profile.XXXXXX")
LOG_FILE="$LOG_DIR/app-server.log"

node --import tsx server.ts >"$LOG_FILE" 2>&1 &
SERVER_PID=$!
cleanup() {
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
    rm -rf "$PROFILE_DIR"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

attempt=0
while [ "$attempt" -lt 30 ]; do
    if grep -Fq "listening on http://127.0.0.1:$PORT" "$LOG_FILE" &&
        curl -fsS "$APP_URL/" >/dev/null 2>&1; then
        break
    fi
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then
        echo "B.U.T.L.E.R. failed to start. Server log: $LOG_FILE" >&2
        cat "$LOG_FILE" >&2
        exit 1
    fi
    attempt=$((attempt + 1))
    sleep 1
done

if [ "$attempt" -eq 30 ]; then
    echo "B.U.T.L.E.R. did not start within 30 seconds. Server log: $LOG_FILE" >&2
    cat "$LOG_FILE" >&2
    exit 1
fi

"$BROWSER_BIN" --app="$APP_URL" --start-fullscreen --user-data-dir="$PROFILE_DIR" --no-first-run
