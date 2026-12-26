#!/usr/bin/env bash
cd -- "$(dirname -- "$0")" || exit 1
if [ -x .venv/bin/python ]; then
    exec .venv/bin/python play.py "$@"
fi
exec python3 play.py "$@"
