#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -f "$here/scripts/install_macos.py" ]; then
    installer="$here/scripts/install_macos.py"
else
    installer="$here/install_macos.py"
fi
if [ -n "${PYTHON:-}" ]; then
    exec "$PYTHON" "$installer" "$@"
fi
for python in /opt/homebrew/bin/python3 /usr/local/bin/python3 "$(command -v python3 || true)"; do
    if [ -n "$python" ] && [ -x "$python" ] && "$python" -c 'import sys; sys.exit(sys.version_info < (3,9))' 2>/dev/null; then
        exec "$python" "$installer" "$@"
    fi
done
echo 'Python 3.9+ is required. Install Python, or set PYTHON to its full executable path.' >&2
exit 1
