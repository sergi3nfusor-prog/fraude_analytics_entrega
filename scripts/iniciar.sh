#!/usr/bin/env bash
set -eu
dir="$(cd "$(dirname "$0")" && pwd)"
for python in "$dir/../.venv/bin/python" python3.13 python3.12 python3 python; do
  if command -v "$python" >/dev/null && "$python" -c 'import sys; sys.exit(sys.version_info[:2] not in [(3,12),(3,13)])'; then
    exec "$python" "$dir/arranque.py" "$@"
  fi
done
echo "Instala Python 3.12 o 3.13 y vuelve a ejecutar el script." >&2
exit 1
