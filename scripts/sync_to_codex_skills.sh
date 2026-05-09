#!/bin/zsh
set -euo pipefail

repo_root=${0:A:h:h}
source_dir="$repo_root/skills"
target_root="${HOME}/.codex/skills"

if [[ ! -d "$source_dir" ]]; then
  echo "source skills directory not found: $source_dir" >&2
  exit 1
fi

mkdir -p "$target_root"

for skill_dir in "$source_dir"/coworker-*; do
  [[ -d "$skill_dir" ]] || continue
  skill_name=${skill_dir:t}
  target_dir="$target_root/$skill_name"
  echo "syncing $skill_name -> $target_dir"
  rsync -a --delete "$skill_dir/" "$target_dir/"
done

echo "sync complete"
