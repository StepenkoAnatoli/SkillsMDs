# run-contained.sh LOG CMD...: CMD in the pids cgroup btgate (made here if missing); after it ends, it must hold no process.
# Exit: CMD's status; 9 when it could not run contained (no cgroup, a process in it or in a cgroup below it already, CMD
# could not join it), when the cgroup's process list or count could not be read, or when CMD left a process behind, in
# it or in a cgroup below it (pids.current counts both; with none of its own listed, a count above 0 gets 5 s to drop,
# since it drops a moment after a reap). BT_CGROUP: another cgroup, for a run inside this one.
C=${BT_CGROUP:-/sys/fs/cgroup/pids/btgate}; log=$1; shift
notrun() { echo "NOT RUN CONTAINED: $1"; exit 9; }
settle() {  # pids.current drops a moment after a reap: with no process of its own listed, give it 5 s to reach 0
  n=$(cat "$C/pids.current") || return 1; i=0
  while [ "$n" != 0 ] && [ "$i" -lt 50 ]; do  # every read checked: one that fails is 9, not an empty list
    procs=$(cat "$C/cgroup.procs") || return 1
    [ -z "$procs" ] || break
    sleep 0.1; i=$((i + 1)); n=$(cat "$C/pids.current") || return 1
  done
}
mkdir -p "$C" && [ -e "$C/pids.current" ] || notrun "no cgroup at $C"
procs=$(cat "$C/cgroup.procs") || notrun "cannot read $C/cgroup.procs"
[ -z "$procs" ] || notrun "$C holds processes already"  # left as it was: nothing written to a cgroup in use
settle || notrun "cannot read $C/pids.current or $C/cgroup.procs"
[ "$n" = 0 ] || notrun "$C holds $n processes already, in it or in a cgroup below it"  # pids counts the whole tree
echo 2000 > "$C/pids.max" || notrun "cannot set $C/pids.max"
flag=$(mktemp) || notrun "cannot make a flag file"
# The flag goes only once CMD's shell is in the cgroup, so a failed join is told from any status CMD gives.
sh -c 'echo $$ > "$0/cgroup.procs" && rm -f "$1" && shift && exec "$@"' "$C" "$flag" "$@" > "$log" 2>&1; rc=$?
if [ -e "$flag" ]; then rm -f "$flag"; notrun "CMD could not join $C (see $log)"; fi
settle && procs=$(cat "$C/cgroup.procs") && left=$n ||  # left: the whole tree, cgroups below it too
  { echo "rc=$rc left=unknown"; notrun "cannot read $C/cgroup.procs or pids.current after the run"; }
echo "rc=$rc left=$left peak=$(cat "$C/pids.peak" 2> /dev/null)"
if [ "$left" != 0 ]; then  # something outlived the command: not a result
  echo "LEFT RUNNING (in $C itself; the rest are in cgroups below it):"
  for p in $procs; do tr '\0' ' ' < "/proc/$p/cmdline"; echo; done
  exit 9
fi
exit "$rc"  # the command's own status
