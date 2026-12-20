# run-contained.sh LOG CMD...: CMD in the pids cgroup btgate (made here if missing); after it ends, it must hold no process.
# Exit: CMD's status; 9 when it could not run contained (no cgroup, a process in it already, CMD could not join it), when
# the cgroup's process list could not be read, or when CMD left a process behind. BT_CGROUP: another cgroup, for a run
# inside this one.
C=${BT_CGROUP:-/sys/fs/cgroup/pids/btgate}; log=$1; shift
notrun() { echo "NOT RUN CONTAINED: $1"; exit 9; }
mkdir -p "$C" && [ -e "$C/pids.current" ] || notrun "no cgroup at $C"
procs=$(cat "$C/cgroup.procs") || notrun "cannot read $C/cgroup.procs"
[ -z "$procs" ] || notrun "$C holds processes already"  # left as it was: nothing written to a cgroup in use
echo 2000 > "$C/pids.max" || notrun "cannot set $C/pids.max"
flag=$(mktemp) || notrun "cannot make a flag file"
# The flag goes only once CMD's shell is in the cgroup, so a failed join is told from any status CMD gives.
sh -c 'echo $$ > "$0/cgroup.procs" && rm -f "$1" && shift && exec "$@"' "$C" "$flag" "$@" > "$log" 2>&1; rc=$?
if [ -e "$flag" ]; then rm -f "$flag"; notrun "CMD could not join $C (see $log)"; fi
procs=$(cat "$C/cgroup.procs") || { echo "rc=$rc left=unknown"; notrun "cannot read $C/cgroup.procs after the run"; }
set -- $procs
left=$#
echo "rc=$rc left=$left peak=$(cat "$C/pids.peak" 2> /dev/null)"
if [ "$left" -ne 0 ]; then  # something outlived the command: not a result
  echo "LEFT RUNNING:"; for p in $procs; do tr '\0' ' ' < "/proc/$p/cmdline"; echo; done
  exit 9
fi
exit "$rc"  # the command's own status
