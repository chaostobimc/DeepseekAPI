#!/usr/bin/env bash
# Generate a local gateway key. Run after installing requirements.txt.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

NAME="default"
if [[ "${1:-}" == "--name" ]]; then
  [[ -n "${2:-}" ]] || { echo "Usage: $0 [--name NAME]" >&2; exit 2; }
  NAME="$2"
elif [[ $# -ne 0 ]]; then
  echo "Usage: $0 [--name NAME]" >&2; exit 2
fi

python3 -c 'from app.auth import create_key; import sys; print(create_key(name=sys.argv[1]))' "$NAME"
echo "IMPORTANT: Save the key now. Only its salted hash was stored in data/api_keys.json." >&2
