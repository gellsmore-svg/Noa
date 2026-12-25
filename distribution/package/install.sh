#!/bin/sh
# Installs the Digital Mind for you alone. It needs no administrator, no Python and no internet.
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
exec "$here/python/bin/python3" -I -X utf8 "$here/digital_mind.py" install "$@"
