# run-contained.sh LOG CMD...: CMD in the pids cgroup btgate (made here if missing); after it ends, it must hold no process
C=/sys/fs/cgroup/pids/btgate; log=$1; shift
mkdir -p $C && echo 2000 > $C/pids.max && [ -e $C/pids.current ] || { echo "NO CGROUP: not run"; exit 9; }
[ -z "$(cat $C/cgroup.procs)" ] || { echo "CONTAINMENT NOT EMPTY BEFORE: not run"; exit 9; }
sh -c 'echo $$ > /sys/fs/cgroup/pids/btgate/cgroup.procs && exec "$@"' sh "$@" > "$log" 2>&1; rc=$?
left=$(cat $C/cgroup.procs | wc -l)
echo "rc=$rc left=$left peak=$(cat $C/pids.peak 2>/dev/null)"
[ "$left" -eq 0 ] || { echo "LEFT RUNNING:"; for p in $(cat $C/cgroup.procs); do tr '\0' ' ' < /proc/$p/cmdline; echo; done; }
