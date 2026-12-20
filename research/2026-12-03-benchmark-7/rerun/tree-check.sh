#!/bin/bash -p
# tree-check.sh CLONE COMMIT: exit 0 if COMMIT exists in CLONE and its tree holds only regular files (modes 100644 and
# 100755). Anything else, a symlink (120000) or a submodule (160000) among them, is refused (exit 2): extracted under
# NEW_ROOT, a symlink could lead a later write or deletion outside it. rerun-anywhere.sh runs this for every head
# before it creates anything. Like rerun-anywhere.sh it starts under bash -p and executes itself again with only PATH.
only_env() { local v; for v in $(compgen -e); do case $v in PATH | PWD | OLDPWD | SHLVL | _) ;; *) return 1 ;; esac; done; }
only_env || exec env -i PATH="$PATH" /bin/bash -p -- "$0" "$@"
set -euo pipefail
[ "$#" -eq 2 ] && [ -n "$1" ] && [ -n "$2" ] || { echo "usage: tree-check.sh CLONE COMMIT" >&2; exit 2; }
# git as rerun-anywhere.sh runs it: an emptied environment, no user or system configuration, no replacement refs, no
# transport
GIT=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null git
     --no-replace-objects -c protocol.allow=never -c safe.directory="$1")
"${GIT[@]}" -C "$1" cat-file -e "$2^{commit}" 2> /dev/null || { echo "tree-check: no commit $2 in $1" >&2; exit 2; }
tree=$("${GIT[@]}" -C "$1" ls-tree -r --full-tree "$2") || { echo "tree-check: cannot list $2" >&2; exit 2; }
odd=$(printf '%s\n' "$tree" | awk '$1 != "100644" && $1 != "100755"') || exit 2
[ -z "$odd" ] || { echo "tree-check: $2 holds an entry that is not a regular file:" >&2; printf '%s\n' "$odd" | head -5 >&2; exit 2; }
