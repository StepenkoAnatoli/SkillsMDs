#!/bin/bash
# linger.sh CGNAME PY TESTFILE TESTID: runs one test, then watches its own cgroup (builtins only, no forks while
# sampling) and prints how long each process left by the test lives after the test returned
CG=/sys/fs/cgroup/pids/process_api/cc-shell/bt175-$1; PY=$2; F=$3; ID=$4
"$PY" "$F" "$ID" > /dev/null 2>&1; echo "test rc=$?"
start=$EPOCHREALTIME; declare -A seen
for i in $(seq 1 600); do
  mapfile -t procs < "$CG/cgroup.procs"; left=()
  for p in "${procs[@]}"; do [ "$p" != $$ ] && [ -r /proc/$p/cmdline ] && left+=("$p"); done
  for p in "${left[@]}"; do [ -z "${seen[$p]}" ] && { seen[$p]=1; echo "after test: pid $p $(tr '\0' ' ' < /proc/$p/cmdline | cut -c1-160)"; }; done
  [ ${#left[@]} -eq 0 ] && { echo "empty $(echo "$EPOCHREALTIME - $start" | bc) s after the test returned"; exit 0; }
  read -t 0.1 < /dev/zero 2>/dev/null; sleep 0.1
done
echo "STILL PRESENT 60s after the test returned: ${left[*]}"
