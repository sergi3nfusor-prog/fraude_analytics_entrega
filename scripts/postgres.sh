#!/usr/bin/env bash
set -eu
dir="$(cd "$(dirname "$0")" && pwd)"
exec bash "$dir/iniciar.sh" --postgres "$@"
