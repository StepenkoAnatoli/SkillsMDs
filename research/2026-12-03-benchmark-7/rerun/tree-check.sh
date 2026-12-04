#!/bin/bash
# tree-check.sh CLONE COMMIT: exit 0 if COMMIT exists in CLONE and its tree holds only regular files and directories.
# A symlink (mode 120000) or a submodule (160000) is refused (exit 2): extracted under NEW_ROOT, a symlink could lead a
# later write or deletion outside it. rerun-anywhere.sh runs this for every head before it creates anything.
set -euo pipefail
[ "$#" -eq 2 ] && [ -n "$1" ] && [ -n "$2" ] || { echo "usage: tree-check.sh CLONE COMMIT" >&2; exit 2; }
# git with an emptied environment and no user or system configuration (as rerun-anywhere.sh runs it)
GIT=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null git -c safe.directory="$1")
"${GIT[@]}" -C "$1" cat-file -e "$2^{commit}" 2> /dev/null || { echo "tree-check: no commit $2 in $1" >&2; exit 2; }
tree=$("${GIT[@]}" -C "$1" ls-tree -r --full-tree "$2") || { echo "tree-check: cannot list $2" >&2; exit 2; }
odd=$(printf '%s\n' "$tree" | awk '$1 == "120000" || $1 == "160000"') || exit 2
[ -z "$odd" ] || { echo "tree-check: $2 holds a symlink or submodule:" >&2; printf '%s\n' "$odd" | head -5 >&2; exit 2; }
