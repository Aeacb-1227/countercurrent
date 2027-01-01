#!/bin/sh
# Run from any directory. Keep shared-storage downloads separate from private logs.
set -eu
project_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
cd "$project_dir"
python_bin=
if command -v python >/dev/null 2>&1; then
    python_bin=python
elif command -v python3 >/dev/null 2>&1; then
    python_bin=python3
else
    printf '%s\n' 'Python is missing. In Termux, run: pkg install python'
    exit 1
fi
"$python_bin" -c 'import sys; sys.exit("Python 3.12 or newer is required") if sys.version_info < (3, 12) else None'
exec "$python_bin" -m countercurrent --open-browser "$@"
