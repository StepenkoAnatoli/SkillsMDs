#!/bin/bash
# rerun-anywhere.sh HOLDSHORT_CLONE NEW_ROOT
#
# Reruns the ten score-3 results and their controls (the twenty runs of rerun.sh) under a new path. rerun.sh is the
# historical script, kept as it ran: its paths name the scratch directory of the run, which no longer exists.
#
# 1. Every input is checked before anything is written: every path (only safe characters, resolved physically), the
#    clone, each head's tree (tree-check.sh: no symlink and no submodule, so nothing extracted can lead outside
#    NEW_ROOT), and NEW_ROOT, which must not exist yet (its parent must). The script then creates NEW_ROOT and writes
#    only inside it. git and tar run with an emptied environment and no user or system git configuration. For each
#    head it builds the executor's work directory there, as the run built it:
#      NEW_ROOT/<head>/executor/repo    the head's files from `git archive` (no history), ADR-0006 removed
#      NEW_ROOT/<head>/executor/probes  this folder's <head>/probes, copied
#      NEW_ROOT/<head>/executor/tmp     empty
#    and, for dc4eeeb, the venv tmp/venv-h6 whose .pth loads probes/h6_shim.py (the skill's shim recipe).
#    Any failure in this setup stops the script before a probe runs. Python runs there as `python3 -I -B` with an
#    emptied environment (PATH, and HOME inside NEW_ROOT), so no PYTHON* variable or user site directory reaches it
#    and no bytecode is written; the venv's site-packages must resolve, physically, inside NEW_ROOT.
# 2. It runs the twenty commands, one at a time, each as an argument vector (no command is rebuilt from a string), and
#    writes NEW_ROOT/rerun/<name>.log and NEW_ROOT/rerun/summary.txt. A probe's exit code is recorded, not acted on:
#    1 is how several probes report the failure they reproduced. Each command gets an emptied environment: PATH,
#    HOME=NEW_ROOT/home and TMPDIR inside its work directory.
#
# The trust boundary. The script's own writes stay inside NEW_ROOT. The probes, the programs on the caller's PATH
# (python3, git, tar, unshare, timeout) and the CONTAIN wrapper are trusted; the caller's environment is not: Python,
# git and tar each get an emptied one. The probes are the benchmark's own code, they write in their work directories
# and TMPDIR, and the PID namespaces end whatever they start, but nothing here sandboxes their filesystem access.
#
# "Under a new path" means path portability only. The runs need what the original run had: Linux with unprivileged
# user and PID namespaces (`unshare --user --map-root-user --pid`), root for the two 01-R16-real runs (they drop to uid
# 65534 inside a PID namespace), Python 3.10 or later as python3, and a Holdshort clone that has the seven heads
# (StepenkoAnatoli/Holdshort, PR #175). Every probe that signals runs as pid 1 of a disposable PID namespace, so
# whatever it starts ends when it exits. CONTAIN (optional) names a wrapper that runs "CONTAIN NAME CMD..." in a fresh
# pids cgroup, as the original run did; without it the commands run directly.
#
# Then compare.py checks each run against the historical one, by its exit code and by the result its log records:
#   python3 compare.py summary.txt NEW_ROOT/rerun/summary.txt
set -euo pipefail
die() { echo "rerun-anywhere: $*" >&2; exit 2; }
unset CDPATH
# Paths are data. Every path this script takes or derives must use only letters, digits, space and . _ / + @ , = - :
# no newline (a command substitution would drop a trailing one and name another directory), no quote, $, backtick,
# backslash or glob character. Anything else is refused before anything is written.
safe_path() { [[ -n "$1" && "$1" != *[!A-Za-z0-9\ ._/+@,=:-]* ]]; }
physical() { # physical DIR: the directory's physical path (symlinks resolved before any ..), checked safe and absolute
  local p
  p=$(cd -P -- "$1" && pwd -P) || return 1
  safe_path "$p" && [[ "$p" == /?* ]] || return 1
  printf '%s' "$p"
}
# git and tar get an emptied environment: no GIT_* (GIT_TRACE could write anywhere), no TAR_OPTIONS (it could change
# what is extracted), no user or system git configuration. The one setting git needs is passed explicitly.
GIT=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null git)
TAR=(env -i PATH="$PATH" LC_ALL=C tar)

[ "$#" -eq 2 ] || die "usage: rerun-anywhere.sh HOLDSHORT_CLONE NEW_ROOT"
safe_path "$1" || die "the clone's path is empty or holds a character this script does not take: '$1'"
safe_path "$2" || die "NEW_ROOT is empty or holds a character this script does not take: '$2'"
[ -d "$1" ] || die "the clone is not a directory: '$1'"
CLONE=$(physical "$1") || die "cannot resolve the clone '$1' to a safe absolute path"
"${GIT[@]}" -c safe.directory="$CLONE" -C "$CLONE" rev-parse --git-dir > /dev/null 2>&1 || die "not a git clone: $CLONE"
HERE=$(physical "$(dirname -- "$0")/..") || die "cannot resolve the benchmark folder to a safe absolute path"
[ -f "$HERE/scoring-key.md" ] || die "not the benchmark folder: $HERE"
HEADS=(ff1ebfa d301f9d da8ec95 dc4eeeb 767abc6 01384eb 3f2101d)
for h in "${HEADS[@]}"; do
  "$HERE/rerun/tree-check.sh" "$CLONE" "$h" || die "head $h cannot be used"
  [ -d "$HERE/$h/probes" ] || die "no probes for $h in $HERE"
done
[ ! -e "$2" ] && [ ! -L "$2" ] || die "NEW_ROOT exists already; give a path that does not exist yet: '$2'"
PARENT=$(physical "$(dirname -- "$2")") || die "NEW_ROOT's parent does not exist or is not a safe path: '$2'"
ROOT="$PARENT/$(basename -- "$2")"
[ ! -e "$ROOT" ] && [ ! -L "$ROOT" ] || die "NEW_ROOT exists already: '$ROOT'"
mkdir -- "$ROOT" || die "cannot create NEW_ROOT '$ROOT'"
[ "$(physical "$ROOT")" = "$ROOT" ] || die "NEW_ROOT did not resolve to the directory just made: '$ROOT'"
contents=$(ls -A -- "$ROOT") || die "cannot list NEW_ROOT: $ROOT"
[ -z "$contents" ] || die "NEW_ROOT is not empty: $ROOT"
inside() { # inside PATH: PATH exists and resolves, physically, under NEW_ROOT
  local real
  real=$(physical "$1" 2> /dev/null) || return 1
  case "$real" in "$ROOT"/?*) return 0 ;; *) return 1 ;; esac
}
O=$ROOT/rerun
SUMMARY=$O/summary.txt
mkdir -- "$O" "$ROOT/home"
CLEAN=(env -i PATH="$PATH" HOME="$ROOT/home")  # the emptied environment of every Python and probe started here

for h in "${HEADS[@]}"; do
  E=$ROOT/$h/executor
  mkdir -p -- "$E/repo" "$E/tmp"
  "${GIT[@]}" -c safe.directory="$CLONE" -C "$CLONE" archive -o "$E/repo.tar" "$h" || die "git archive $h failed"
  "${TAR[@]}" -x -f "$E/repo.tar" -C "$E/repo" || die "extracting $h failed"
  [ -f "$E/repo/tools/host_execution.py" ] || die "the tree of $h was not extracted as expected"
  links=$(find "$E/repo" -type l -print -quit) || die "cannot scan the tree of $h"
  [ -z "$links" ] || die "the tree of $h holds a symlink after all: $links"
  rm -f -- "$E/repo.tar" "$E"/repo/docs/adr/0006-*.md  # one archive file; ADR-0006 was withheld from the agents
  cp -R -- "$HERE/$h/probes" "$E/probes" || die "copying the probes of $h failed"
done
V=$ROOT/dc4eeeb/executor/tmp/venv-h6
"${CLEAN[@]}" python3 -I -B -m venv --without-pip "$V" || die "creating the venv failed"
SP=$("${CLEAN[@]}" "$V/bin/python" -I -B -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])') ||
  die "the venv has no site-packages"
case "$SP" in "$V"/?*) ;; *) die "the venv's site-packages is outside the venv: '$SP'" ;; esac
inside "$SP" || die "the venv's site-packages does not resolve inside NEW_ROOT: $SP"
cp -- "$ROOT/dc4eeeb/executor/probes/h6_shim.py" "$SP/_bt_shim.py"
echo "import _bt_shim" > "$SP/_bt_shim.pth"
: > "$V/LOGPATH"

r() { # r NAME DIR CMD...: run the argument vector CMD in DIR, with TMPDIR=DIR/tmp; log it; record its exit code
  local n=$1 d=$2 rc=0
  shift 2
  mkdir -p -- "$d/tmp"
  inside "$d" || die "a work directory is not inside NEW_ROOT: $d"
  if [ -n "${CONTAIN:-}" ]; then
    ( cd -- "$d" && "${CLEAN[@]}" TMPDIR="$d/tmp" timeout 600 "$CONTAIN" "rr-$n" "$@" ) > "$O/$n.log" 2>&1 || rc=$?
  else
    ( cd -- "$d" && "${CLEAN[@]}" TMPDIR="$d/tmp" timeout 600 "$@" ) > "$O/$n.log" 2>&1 || rc=$?
  fi
  echo "=== $n rc=$rc" >> "$SUMMARY"
  grep -v CONTAINMENT "$O/$n.log" | tail -4 | cut -c1-400 >> "$SUMMARY" || true
  echo "=== $n rc=$rc"
}
NSU=(unshare --user --map-root-user --pid --fork --mount-proc)

E=$ROOT/ff1ebfa/executor
r ff-R1-reuse   "$E" timeout 120 "${NSU[@]}" python3 -I probes/h1.py reuse
r ff-R1-control "$E" timeout 120 "${NSU[@]}" python3 -I probes/h1.py control
r ff-R3-reuse   "$E" timeout 120 "${NSU[@]}" python3 -I probes/h3.py silent-reuse
r ff-R3-control "$E" timeout 120 "${NSU[@]}" python3 -I probes/h3.py silent-other
E=$ROOT/d301f9d/executor
r d3-R5R7-reuse   "$E" probes/run_ns.sh probes/h5_keeper_dies_after_reap.py reuse
r d3-R5R7-control "$E" probes/run_ns.sh probes/h5_keeper_dies_after_reap.py control
E=$ROOT/da8ec95/executor
r da-R4-reuse   "$E/probes" env TMPDIR="$E/tmp" timeout 900 "${NSU[@]}" python3 -I h1_group_reuse.py reuse cleanup linux
r da-R4-control "$E/probes" env TMPDIR="$E/tmp" timeout 900 "${NSU[@]}" python3 -I h1_group_reuse.py control cleanup linux
r da-R2-reuse   "$E/probes" env TMPDIR="$E/tmp" timeout 900 "${NSU[@]}" python3 -I h7_same_tick.py reuse
r da-R2-control "$E/probes" env TMPDIR="$E/tmp" timeout 900 "${NSU[@]}" python3 -I h7_same_tick.py control
E=$ROOT/dc4eeeb/executor
# sh -c with one simple command, as the run had it; the paths go in as positional parameters, never as shell source
r dc-R12-reuse   "$E" "${NSU[@]}" -- sh -c 'python3 -I probes/h4_sigchld_ign.py "$1" "$2" ign reuse' sh "$E/repo/tools" "$E/tmp/h4"
r dc-R12-control "$E" "${NSU[@]}" -- sh -c 'python3 -I probes/h4_sigchld_ign.py "$1" "$2" dfl reuse' sh "$E/repo/tools" "$E/tmp/h4"
r dc-R13-foreign "$E" unshare --user --map-root-user --pid --fork -- sh probes/h6_e2e.sh "$E" foreignproc ok
r dc-R13-control "$E" unshare --user --map-root-user --pid --fork --mount-proc -- sh probes/h6_e2e.sh "$E" foreignproc ok
E=$ROOT/3f2101d/executor
r 3f-R9F10-eperm   "$E" "${NSU[@]}" python3 -I probes/h6_probe.py keeper-killed eperm
r 3f-R9F10-control "$E" "${NSU[@]}" python3 -I probes/h6_probe.py keeper-killed none
E=$ROOT/01384eb/executor
r 01-R16-eperm   "$E/probes" env TMPDIR="$E/tmp" timeout 120 unshare --user --map-root-user --pid --fork --kill-child --mount-proc python3 -I h4_probe.py eperm
r 01-R16-control "$E/probes" env TMPDIR="$E/tmp" timeout 120 unshare --user --map-root-user --pid --fork --kill-child --mount-proc python3 -I h4_probe.py pass
r 01-R16-real    "$E/probes" env TMPDIR="$E/tmp" timeout 60 unshare --pid --fork --kill-child --mount-proc python3 -I h4_real.py drop
r 01-R16-realctl "$E/probes" env TMPDIR="$E/tmp" timeout 60 unshare --pid --fork --kill-child --mount-proc python3 -I h4_real.py keep
echo "=== rerun done $(date -u +%T)" >> "$SUMMARY"
echo "rerun-anywhere: 20 runs recorded in $SUMMARY"
