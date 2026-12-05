#!/bin/sh
# H6(b)/(a): the watchdog in a PID namespace whose /proc is (b) the parent namespace's (no --mount-proc) or (control)
# its own; (a) the keeper's os.listdir("/proc") made to raise. sh is pid 1: the namespace ends when it exits.
# usage (from outside): unshare -U -r -p -f [--mount-proc] -- sh probes/h6_e2e.sh WD NAME LISTDIR(fail|ok)
W=$1; NAME=$2; LD=$3; D=$W/tmp/h6-$NAME; rm -rf "$D"; mkdir -p "$D"
V=$W/tmp/venv-h6
echo "$D/shim.log" > "$V/LOGPATH"
if [ "$LD" = fail ]; then touch "$V/H6_LISTDIR_FAIL"; else rm -f "$V/H6_LISTDIR_FAIL"; fi
echo "ns pid of this sh: $$; /proc/self -> $(readlink /proc/self)"
"$V/bin/python" "${TOOLS:-$W/repo/tools}/host_watchdog.py" --task-id t6 --state "$D/s.json" --timeout 2 --escalation-out "$D/esc.json" \
  -- "$V/bin/python" -I "$W/probes/heart.py" "$D/hb" control >"$D/out" 2>"$D/err"
echo "watchdog rc=$?"
echo "stderr: $(tail -c 500 "$D/err")"
"$V/bin/python" -I -c "
import json,sys; sys.path.insert(0,'$W/probes'); import common
a=common.advancing('$D/hb', 1.5); print('heartbeat after the watchdog returned:', a)
rows=[json.loads(l) for l in open('$D/shim.log')]
print('starts:', [(r['pid'], r['keeper'], r['listdir_fail'], ' '.join(r['argv'][1:3])[-60:]) for r in rows if r.get('start')])
sig=[r for r in rows if not r.get('start')]
print('keeper nonzero signals:', len(sig)); [print('  ', json.dumps(r)[:260]) for r in sig[:8]]
"
rm -f "$V/H6_LISTDIR_FAIL"
