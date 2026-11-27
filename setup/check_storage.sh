#!/usr/bin/env bash
# Storage report against the 220 GB quota (cheap; fine on the login node).
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
echo "== quota"; (command -v quota >/dev/null && quota -s) || echo "  'quota' command not available"
echo "== project breakdown"
du -sh datasets checkpoints results logs original_diffpir .venv .cache 2>/dev/null | sort -h
echo "== largest files"
find . -type f -size +200M -printf "%s\t%p\n" 2>/dev/null | sort -n | tail -10 | awk '{printf "  %8.1f MB  %s\n", $1/1048576, $2}'
echo "== home directory total"; du -sh "$HOME" 2>/dev/null
echo "Planned total for the full experiment (estimate): ~25 GB (see REPRODUCIBILITY.md 'Storage budget')."
