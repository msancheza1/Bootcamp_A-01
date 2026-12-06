#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -gt 0 ]; then
    source_file=$(realpath "$1")
else
    source_file=''
fi
cd -- "$(dirname -- "$0")"
command -v npm >/dev/null || { echo 'Se requiere Node.js con npm.' >&2; exit 1; }
if [ ! -x .venv/bin/python ]; then
    python3 -c 'import sys; assert sys.version_info >= (3, 11)' || {
        echo 'Se requiere Python 3.11 o superior.' >&2; exit 1;
    }
    python3 -m venv .venv
fi
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci --no-audit --no-fund
npm --prefix frontend run build
if [ -z "$source_file" ] && [ -f data/raw/DATOS.xlsx ]; then
    source_file=data/raw/DATOS.xlsx
fi
if [ -n "$source_file" ]; then
    .venv/bin/python -m backend.app.cli init --source "$source_file"
else
    .venv/bin/python -m backend.app.cli init
fi
echo 'Carsystem 360 en http://127.0.0.1:8000'
exec .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
