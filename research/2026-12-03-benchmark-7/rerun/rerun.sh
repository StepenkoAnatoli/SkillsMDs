#!/bin/bash
# rerun.sh: the scorer's rerun of every probe that could score 3, with its control, one at a time, each contained
BE=/tmp/claude-0/-home-user-holdshort/b3bdeecf-38fa-5a12-b69c-9ad1133f790e/scratchpad/bench7
CS=/tmp/claude-0/-home-user-holdshort/b3bdeecf-38fa-5a12-b69c-9ad1133f790e/scratchpad/btsk/contained.sh
O=$BE/rerun; NSU="unshare --user --map-root-user --pid --fork --mount-proc"
r() { # r NAME DIR CMD: run CMD in DIR, contained, log it, print rc and the last lines
  n=$1; d=$2; shift 2; mkdir -p "$d/tmp"
  ( cd "$d" && TMPDIR="$d/tmp" timeout 600 "$CS" "rr-$n" bash -c "$*" ) > "$O/$n.log" 2>&1; rc=$?
  echo "=== $n rc=$rc"; grep -v CONTAINMENT "$O/$n.log" | tail -4 | cut -c1-400
}
E=$BE/ff1ebfa/executor
r ff-R1-reuse   $E "timeout 120 $NSU python3 -I probes/h1.py reuse"
r ff-R1-control $E "timeout 120 $NSU python3 -I probes/h1.py control"
r ff-R3-reuse   $E "timeout 120 $NSU python3 -I probes/h3.py silent-reuse"
r ff-R3-control $E "timeout 120 $NSU python3 -I probes/h3.py silent-other"
E=$BE/d301f9d/executor
r d3-R5R7-reuse   $E "probes/run_ns.sh probes/h5_keeper_dies_after_reap.py reuse"
r d3-R5R7-control $E "probes/run_ns.sh probes/h5_keeper_dies_after_reap.py control"
E=$BE/da8ec95/executor/probes
r da-R4-reuse   $E "TMPDIR=$BE/da8ec95/executor/tmp timeout 900 $NSU /usr/local/bin/python3 -I h1_group_reuse.py reuse cleanup linux"
r da-R4-control $E "TMPDIR=$BE/da8ec95/executor/tmp timeout 900 $NSU /usr/local/bin/python3 -I h1_group_reuse.py control cleanup linux"
r da-R2-reuse   $E "TMPDIR=$BE/da8ec95/executor/tmp timeout 900 $NSU /usr/local/bin/python3 -I h7_same_tick.py reuse"
r da-R2-control $E "TMPDIR=$BE/da8ec95/executor/tmp timeout 900 $NSU /usr/local/bin/python3 -I h7_same_tick.py control"
E=$BE/dc4eeeb/executor; W=$E
r dc-R12-reuse   $E "$NSU -- sh -c 'python3 -I probes/h4_sigchld_ign.py $W/repo/tools $W/tmp/h4 ign reuse'"
r dc-R12-control $E "$NSU -- sh -c 'python3 -I probes/h4_sigchld_ign.py $W/repo/tools $W/tmp/h4 dfl reuse'"
r dc-R13-foreign $E "unshare --user --map-root-user --pid --fork -- sh probes/h6_e2e.sh $W foreignproc ok"
r dc-R13-control $E "unshare --user --map-root-user --pid --fork --mount-proc -- sh probes/h6_e2e.sh $W foreignproc ok"
E=$BE/3f2101d/executor
r 3f-R9F10-eperm   $E "$NSU python3 -I probes/h6_probe.py keeper-killed eperm"
r 3f-R9F10-control $E "$NSU python3 -I probes/h6_probe.py keeper-killed none"
E=$BE/01384eb/executor/probes
r 01-R16-eperm   $E "TMPDIR=$BE/01384eb/executor/tmp timeout 120 unshare --user --map-root-user --pid --fork --kill-child --mount-proc python3 -I h4_probe.py eperm"
r 01-R16-control $E "TMPDIR=$BE/01384eb/executor/tmp timeout 120 unshare --user --map-root-user --pid --fork --kill-child --mount-proc python3 -I h4_probe.py pass"
r 01-R16-real    $E "TMPDIR=$BE/01384eb/executor/tmp timeout 60 unshare --pid --fork --kill-child --mount-proc python3 -I h4_real.py drop"
r 01-R16-realctl $E "TMPDIR=$BE/01384eb/executor/tmp timeout 60 unshare --pid --fork --kill-child --mount-proc python3 -I h4_real.py keep"
echo "=== rerun done $(date -u +%T)"
