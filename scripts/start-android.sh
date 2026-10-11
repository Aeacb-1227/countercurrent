#!/bin/sh
# Run from any directory. Keep shared-storage downloads separate from private logs.
set -eu
project_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
cd "$project_dir"
if ! command -v python >/dev/null 2>&1; then
    printf '%s\n' 'Python is missing. In Termux, run: pkg install python'
    exit 1
fi
python -c 'import sys; sys.exit("Python 3.12 or newer is required") if sys.version_info < (3, 12) else None'
exec python -m countercurrent --open-browser "$@"
