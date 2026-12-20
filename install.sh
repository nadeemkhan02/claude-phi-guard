#!/usr/bin/env bash
# Copies the phi-guard files into a project. Never overwrites existing files.
# Usage: ./install.sh [target-dir] [--dry-run]
set -euo pipefail

SRC="$(cd "$(dirname "$0")/phi-guard" && pwd)"
TARGET="."
DRY=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    *) TARGET="$a" ;;
  esac
done
[ -d "$TARGET" ] || { echo "Target folder not found: $TARGET" >&2; exit 1; }

copied=0
skipped=0
while IFS= read -r rel; do
  dest="$TARGET/$rel"
  if [ -e "$dest" ]; then
    echo "skip (already exists): $rel"
    skipped=$((skipped + 1))
    continue
  fi
  if [ "$DRY" = 1 ]; then
    echo "would copy: $rel"
  else
    mkdir -p "$(dirname "$dest")"
    cp "$SRC/$rel" "$dest"
    echo "copied: $rel"
  fi
  copied=$((copied + 1))
done < <(cd "$SRC" && find .claude hooks PLACEHOLDERS.md -type f ! -name '*.pyc' ! -path '*__pycache__*' | sort)

echo
echo "Done: $copied new, $skipped skipped$([ "$DRY" = 1 ] && echo ' (dry run, nothing written)')."
if [ -e "$TARGET/.claude/settings.json" ] && [ "$skipped" -gt 0 ]; then
  echo "If .claude/settings.json already existed, merge the hooks block from:"
  echo "  $SRC/.claude/settings.json"
fi
echo "Next: add '.claude/phi-audit.log' to .gitignore, edit hooks/phi_config.json for your data,"
echo "then restart Claude Code in the project and accept the hooks trust prompt."
