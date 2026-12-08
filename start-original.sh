#!/usr/bin/env bash
set -euo pipefail

app_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
venv="${XDG_DATA_HOME:-$HOME/.local/share}/bookshop-original/venv"
if [[ ! -x "$venv/bin/python" ]]; then
    python3 -m venv "$venv"
    "$venv/bin/python" -m pip install -r "$app_dir/requirements.txt"
fi
export BOOKSHOP_HOST=${BOOKSHOP_HOST:-127.0.0.1}
export BOOKSHOP_PORT=${BOOKSHOP_PORT:-5432}
export BOOKSHOP_DATABASE=${BOOKSHOP_DATABASE:-book_shop}
cd -- "$app_dir"
exec "$venv/bin/python" -m bookshop "$@"
