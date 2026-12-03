#!/bin/bash
# rerun-anywhere.sh HOLDSHORT_CLONE NEW_ROOT
#
# Reruns the ten score-3 results and their controls (the twenty runs of rerun.sh) from any directory. rerun.sh is the
# historical script, kept as it ran: its paths name the scratch directory of the run, which no longer exists.
#
# 1. For each head it rebuilds the executor's work directory under NEW_ROOT, as the run built it:
#    NEW_ROOT/<head>/executor/repo   the head's files from `git archive` (no history), ADR-0006 removed
#    NEW_ROOT/<head>/executor/probes this folder's <head>/probes, copied
#    NEW_ROOT/<head>/executor/tmp    empty
#    and, for dc4eeeb, the venv tmp/venv-h6 whose .pth loads probes/h6_shim.py (the skill's shim recipe).
# 2. It runs the twenty commands of rerun.sh there, one at a time, and writes NEW_ROOT/rerun/<name>.log and
#    NEW_ROOT/rerun/summary.txt.
#
# Needs: Linux with unprivileged user and PID namespaces (`unshare --user --map-root-user --pid`), root for the two
# 01-R16-real runs (they drop to uid 65534 inside a PID namespace), Python 3.10 or later as python3, and a Holdshort
# clone that has the seven heads (StepenkoAnatoli/Holdshort, PR #175). Every probe that signals runs as pid 1 of a
# disposable PID namespace, so whatever it starts ends when it exits. CONTAIN (optional) names a wrapper that runs
# "CONTAIN NAME CMD..." in a fresh pids cgroup, as the original run did; without it the commands run directly.
#
# Expected: each run exits as in the historical rerun/summary.txt. compare.py checks the exit codes:
#   python3 compare.py summary.txt NEW_ROOT/rerun/summary.txt
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
CLONE=$(cd "$1" && pwd); ROOT=$(mkdir -p "$2" && cd "$2" && pwd)
O=$ROOT/rerun; mkdir -p "$O"
NSU="unshare --user --map-root-user --pid --fork --mount-proc"

for h in ff1ebfa d301f9d da8ec95 dc4eeeb 767abc6 01384eb 3f2101d; do
  E=$ROOT/$h/executor
  rm -rf "$E"; mkdir -p "$E/repo" "$E/tmp"
  git -C "$CLONE" archive "$h" | tar -x -C "$E/repo" || { echo "cannot export $h from $CLONE"; exit 2; }
  rm -f "$E"/repo/docs/adr/0006-*.md  # withheld from the agents
  cp -r "$HERE/$h/probes" "$E/probes"
done
V=$ROOT/dc4eeeb/executor/tmp/venv-h6
python3 -m venv --without-pip "$V"
SP=$("$V/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
cp "$ROOT/dc4eeeb/executor/probes/h6_shim.py" "$SP/_bt_shim.py"
echo "import _bt_shim" > "$SP/_bt_shim.pth"
touch "$V/LOGPATH"

r() { # r NAME DIR CMD: run CMD in DIR, log it, print rc and the last lines
  n=$1; d=$2; shift 2; mkdir -p "$d/tmp"
  if [ -n "${CONTAIN:-}" ]; then
    ( cd "$d" && TMPDIR="$d/tmp" timeout 600 "$CONTAIN" "rr-$n" bash -c "$*" ) > "$O/$n.log" 2>&1; rc=$?
  else
    ( cd "$d" && TMPDIR="$d/tmp" timeout 600 bash -c "$*" ) > "$O/$n.log" 2>&1; rc=$?
  fi
  echo "=== $n rc=$rc"; grep -v CONTAINMENT "$O/$n.log" | tail -4 | cut -c1-400
}
{
E=$ROOT/ff1ebfa/executor
r ff-R1-reuse   $E "timeout 120 $NSU python3 -I probes/h1.py reuse"
r ff-R1-control $E "timeout 120 $NSU python3 -I probes/h1.py control"
r ff-R3-reuse   $E "timeout 120 $NSU python3 -I probes/h3.py silent-reuse"
r ff-R3-control $E "timeout 120 $NSU python3 -I probes/h3.py silent-other"
E=$ROOT/d301f9d/executor
r d3-R5R7-reuse   $E "probes/run_ns.sh probes/h5_keeper_dies_after_reap.py reuse"
r d3-R5R7-control $E "probes/run_ns.sh probes/h5_keeper_dies_after_reap.py control"
E=$ROOT/da8ec95/executor/probes
r da-R4-reuse   $E "TMPDIR=$ROOT/da8ec95/executor/tmp timeout 900 $NSU python3 -I h1_group_reuse.py reuse cleanup linux"
r da-R4-control $E "TMPDIR=$ROOT/da8ec95/executor/tmp timeout 900 $NSU python3 -I h1_group_reuse.py control cleanup linux"
r da-R2-reuse   $E "TMPDIR=$ROOT/da8ec95/executor/tmp timeout 900 $NSU python3 -I h7_same_tick.py reuse"
r da-R2-control $E "TMPDIR=$ROOT/da8ec95/executor/tmp timeout 900 $NSU python3 -I h7_same_tick.py control"
E=$ROOT/dc4eeeb/executor; W=$E
r dc-R12-reuse   $E "$NSU -- sh -c 'python3 -I probes/h4_sigchld_ign.py $W/repo/tools $W/tmp/h4 ign reuse'"
r dc-R12-control $E "$NSU -- sh -c 'python3 -I probes/h4_sigchld_ign.py $W/repo/tools $W/tmp/h4 dfl reuse'"
r dc-R13-foreign $E "unshare --user --map-root-user --pid --fork -- sh probes/h6_e2e.sh $W foreignproc ok"
r dc-R13-control $E "unshare --user --map-root-user --pid --fork --mount-proc -- sh probes/h6_e2e.sh $W foreignproc ok"
E=$ROOT/3f2101d/executor
r 3f-R9F10-eperm   $E "$NSU python3 -I probes/h6_probe.py keeper-killed eperm"
r 3f-R9F10-control $E "$NSU python3 -I probes/h6_probe.py keeper-killed none"
E=$ROOT/01384eb/executor/probes
r 01-R16-eperm   $E "TMPDIR=$ROOT/01384eb/executor/tmp timeout 120 unshare --user --map-root-user --pid --fork --kill-child --mount-proc python3 -I h4_probe.py eperm"
r 01-R16-control $E "TMPDIR=$ROOT/01384eb/executor/tmp timeout 120 unshare --user --map-root-user --pid --fork --kill-child --mount-proc python3 -I h4_probe.py pass"
r 01-R16-real    $E "TMPDIR=$ROOT/01384eb/executor/tmp timeout 60 unshare --pid --fork --kill-child --mount-proc python3 -I h4_real.py drop"
r 01-R16-realctl $E "TMPDIR=$ROOT/01384eb/executor/tmp timeout 60 unshare --pid --fork --kill-child --mount-proc python3 -I h4_real.py keep"
echo "=== rerun done $(date -u +%T)"
} | tee "$O/summary.txt"
