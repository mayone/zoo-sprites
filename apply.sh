#!/usr/bin/env bash
set -euo pipefail

source_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)/plugin/zoo-theme"
skills="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
target="$skills/zoo-theme"

if [[ ! -f "$source_dir/hooks/scenes.js" ]]; then
  echo "apply.sh: plugin/zoo-theme/hooks/scenes.js is missing: run python3 -B theme.py first" >&2
  exit 1
fi

mkdir -p -- "$skills"
rm -rf -- "$target"
cp -R -- "$source_dir" "$target"
echo "Installed the zoo theme in $target. Start a new session in the Code tab of the Claude desktop app."
