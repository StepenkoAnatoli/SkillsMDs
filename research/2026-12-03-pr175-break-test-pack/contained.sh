#!/bin/bash
# contained.sh NAME CMD...: runs CMD in a fresh pids cgroup of its own. After CMD ends, lists any process left in the
# cgroup (a containment finding), kills them through it, and removes the cgroup only once it is empty.
CG=/sys/fs/cgroup/pids/process_api/cc-shell/bt175-$1; shift
mkdir "$CG" || { echo "CONTAINMENT: cannot create $CG"; exit 97; }
rc=0
bash -c 'echo $$ > "$0/cgroup.procs" && exec "$@"' "$CG" "$@" || rc=$?
left=$(cat "$CG/cgroup.procs")
if [ -n "$left" ]; then
  echo "CONTAINMENT: left after the run:"; for p in $left; do ps -o pid=,stat=,args= -p "$p"; done
  for i in 1 2 3 4 5 6 7 8 9 10; do
    for p in $(cat "$CG/cgroup.procs"); do kill -9 "$p" 2>/dev/null; done
    [ -z "$(cat "$CG/cgroup.procs")" ] && break; sleep 0.5
  done
fi
if [ -z "$(cat "$CG/cgroup.procs")" ]; then rmdir "$CG"; echo "CONTAINMENT: empty, removed"; else echo "CONTAINMENT: NOT EMPTY $CG"; fi
exit $rc
