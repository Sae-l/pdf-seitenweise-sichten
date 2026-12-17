#!/usr/bin/env bash
# Links this clone into the skill folders of Claude Code, VS Code/Copilot/Codex and Antigravity.
# Update: run `git pull` in the clone; all links point to the same state.
set -euo pipefail
NAME=pagecite
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_HOME="${1:-$HOME}"
conflicts=0

for dir in "$SKILL_HOME/.claude/skills" "$SKILL_HOME/.agents/skills" "$SKILL_HOME/.gemini/config/skills" "$SKILL_HOME/.gemini/antigravity-cli/skills"; do
  mkdir -p "$dir"
  target="$dir/$NAME"
  if [ -L "$target" ] && [ "$(readlink "$target")" = "$SRC" ]; then
    echo "already linked: $target"
    continue
  fi
  if [ -e "$target" ] || [ -L "$target" ]; then
    echo "Conflict: $target stays unchanged; check the existing copy or foreign link first" >&2
    conflicts=1
    continue
  fi
  ln -s "$SRC" "$target"
  echo "linked: $target -> $SRC"
done

echo "Requires Python packages: python3 -m pip install -r \"$SRC/scripts/requirements.txt\""
exit "$conflicts"
