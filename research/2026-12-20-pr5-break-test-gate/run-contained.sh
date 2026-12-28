# run-contained.sh LOG CMD...: CMD in the pids cgroup btgate (made here if missing); after it ends, it must hold no process.
# Exit: CMD's status; 9 when it could not run contained (no cgroup, a process in it or in a cgroup below it already, CMD
# could not join it), when the cgroup's process list or count could not be read, or when CMD left a process behind, in
# it or in a cgroup below it (pids.current counts both; with none of its own listed, a count above 0 gets 5 s to drop,
# since it drops a moment after a reap). BT_CGROUP: another cgroup, for a run inside this one. One run at a time per
# cgroup: a second, while the first holds the lock (flock, BT8-H7), is not run. CMD gets BT_IN_CGROUP, the cgroup it runs
# in (BT8-H1). A count with no process listed in it or below it is a task that exited and was not reaped (a PID 1 that
# never waits) or one this shell cannot see: still 9, said as such, not as a process running (BT8-H8).
C=/sys/fs/cgroup/pids; [ ! -e /sys/fs/cgroup/cgroup.controllers ] || C=/sys/fs/cgroup  # version 1 has a directory for each controller, version 2 one for all
C=${BT_CGROUP:-$C/btgate}; log=$1; shift
notrun() { echo "NOT RUN CONTAINED: $1"; exit 9; }
command -v flock > /dev/null || notrun "no flock, to keep a second run out of $C"
lock=/tmp/run-contained$(printf '%s' "$C" | tr / _).lock
command exec 8> "$lock" || notrun "cannot open the lock $lock"  # R80-F2: command, so a failed redirection is not fatal (dash)
flock -n 8 || notrun "$C is in use by another run (the lock $lock is held)"
settle() {  # pids.current drops a moment after a reap: with no process of its own listed, give it 5 s to reach 0
  n=$(cat "$C/pids.current") || return 1; i=0
  while [ "$n" != 0 ] && [ "$i" -lt 50 ]; do  # every read checked: one that fails is 9, not an empty list
    procs=$(cat "$C/cgroup.procs") || return 1
    [ -z "$procs" ] || break
    sleep 0.1; i=$((i + 1)); n=$(cat "$C/pids.current") || return 1
  done
}
made=; [ -d "$C" ] || { mkdir "$C" 2> /dev/null && made=y; }
[ -e "$C/pids.current" ] || { [ -z "$made" ] || rmdir "$C"; notrun "no cgroup at $C that counts processes (BT_CGROUP names another)"; }
procs=$(cat "$C/cgroup.procs") || notrun "cannot read $C/cgroup.procs"
[ -z "$procs" ] || notrun "$C holds processes already"  # left as it was: nothing written to a cgroup in use
settle || notrun "cannot read $C/pids.current or $C/cgroup.procs"
[ "$n" = 0 ] || notrun "$C holds $n processes already, in it or in a cgroup below it"  # pids counts the whole tree
echo 2000 > "$C/pids.max" || notrun "cannot set $C/pids.max"
( : > "$log" ) 2> /dev/null || notrun "cannot write $log"  # its own shell: a failed redirection ends dash
flag=$(mktemp) || notrun "cannot make a flag file"
trap 'echo "ENDED FROM OUTSIDE: CMD has ended too"' TERM HUP INT  # run once CMD, which a signal to the group reaches too, has ended (BT34-H1)
# The flag goes only once CMD's shell is in the cgroup, so a failed join is told from any status CMD gives.
BT_IN_CGROUP=$C sh -c 'echo $$ > "$0/cgroup.procs" && rm -f "$1" && shift && exec "$@"' "$C" "$flag" "$@" > "$log" 2>&1 8>&-
rc=$?
if [ -e "$flag" ]; then rm -f "$flag"; notrun "CMD could not join $C (see $log)"; fi
settle && procs=$(cat "$C/cgroup.procs") && left=$n ||  # left: the whole tree, cgroups below it too
  { echo "rc=$rc left=unknown"; notrun "cannot read $C/cgroup.procs or pids.current after the run"; }
echo "rc=$rc left=$left peak=$(cat "$C/pids.peak" 2> /dev/null)"
if [ "$left" != 0 ]; then  # something outlived the command: not a result
  below=$(find "$C" -mindepth 2 -name cgroup.procs -exec cat {} + 2> /dev/null)
  if [ -z "$procs$below" ]; then  # BT8-H8: counted, but listed nowhere: not reaped, or not visible from here
    echo "COUNTED, NOT LISTED: $left task(s) still counted in $C, none listed in it or below it (exited and not reaped, or not visible here)"
    exit 9
  fi
  echo "LEFT RUNNING (in $C itself; the rest are in cgroups below it):"
  for p in $procs; do tr '\0' ' ' < "/proc/$p/cmdline"; echo; done
  exit 9
fi
exit "$rc"  # the command's own status
