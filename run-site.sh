#!/bin/sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    echo "Node.js and npm are required. Install Node.js 20 or newer and try again." >&2
    exit 1
fi

cd "$ROOT_DIR"

if [ ! -d node_modules ] || ! npm ls --depth=0 >/dev/null 2>&1; then
    echo "Installing B.U.T.L.E.R. dependencies..."
    npm install --no-package-lock
fi

echo "Starting the B.U.T.L.E.R. website at http://localhost:${PORT:-3000}"
exec npm run dev
