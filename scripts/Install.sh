#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -f "$here/scripts/install_linux.py" ]; then
    installer="$here/scripts/install_linux.py"
else
    installer="$here/install_linux.py"
fi
exec "${PYTHON:-python3}" "$installer" "$@"
