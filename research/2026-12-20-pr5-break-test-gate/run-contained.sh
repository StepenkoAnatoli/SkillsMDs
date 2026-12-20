# run-contained.sh LOG CMD...: CMD in the pids cgroup btgate (made here if missing); after it ends, it must hold no process.
# Exit: CMD's status; 9 when it could not run contained, or left a process behind.
C=${BT_CGROUP:-/sys/fs/cgroup/pids/btgate}; log=$1; shift  # BT_CGROUP: another one, for a run inside this one
mkdir -p $C && echo 2000 > $C/pids.max && [ -e $C/pids.current ] || { echo "NO CGROUP: not run"; exit 9; }
[ -z "$(cat $C/cgroup.procs)" ] || { echo "CONTAINMENT NOT EMPTY BEFORE: not run"; exit 9; }
sh -c 'echo $$ > "$0/cgroup.procs" && exec "$@"' "$C" "$@" > "$log" 2>&1; rc=$?
left=$(cat $C/cgroup.procs | wc -l)
echo "rc=$rc left=$left peak=$(cat $C/pids.peak 2>/dev/null)"
[ "$left" -eq 0 ] || { echo "LEFT RUNNING:"; for p in $(cat $C/cgroup.procs); do tr '\0' ' ' < /proc/$p/cmdline; echo; done
  exit 9; }  # something outlived the command: not a result
exit "$rc"  # the command's own status
