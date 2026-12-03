#!/bin/sh
# H6(a), supervisor death: the watchdog is SIGKILLed mid-run; the keeper's os.listdir("/proc") raises (LD=fail) or not.
# usage: unshare -U -r -p -f --mount-proc -- sh probes/h6_death.sh WD NAME LD
W=$1; NAME=$2; LD=$3; D=$W/tmp/h6d-$NAME; rm -rf "$D"; mkdir -p "$D"
V=$W/tmp/venv-h6
echo "$D/shim.log" > "$V/LOGPATH"
if [ "$LD" = fail ]; then touch "$V/H6_LISTDIR_FAIL"; else rm -f "$V/H6_LISTDIR_FAIL"; fi
"$V/bin/python" "$W/repo/tools/host_watchdog.py" --task-id t6d --state "$D/s.json" --timeout 30 \
  -- "$V/bin/python" -I "$W/probes/heart.py" "$D/hb" control >"$D/out" 2>"$D/err" &
WD=$!
i=0; while [ ! -s "$D/hb" ] && [ $i -lt 100 ]; do sleep 0.1; i=$((i+1)); done
sleep 0.5
kill -9 $WD; wait $WD; echo "watchdog (pid $WD, started by this script) killed: rc=$?"
sleep 2
"$V/bin/python" -I -c "
import json,sys; sys.path.insert(0,'$W/probes'); import common
print('heartbeat 2 s after the supervisor died:', common.advancing('$D/hb', 1.0))
rows=[json.loads(l) for l in open('$D/shim.log')]
print('keeper starts (pid, listdir_fail):', [(r['pid'], r['listdir_fail']) for r in rows if r.get('start') and r['keeper']])
print('keeper nonzero signals:', [ (r['mech'], r.get('fdinfo_pid', r['target']), r['sig'], r['outcome']) for r in rows if not r.get('start')])
"
rm -f "$V/H6_LISTDIR_FAIL"
