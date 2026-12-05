#!/bin/sh
# H1(c): end to end through the watchdog. Run as: unshare -U -r -p -f --mount-proc -- sh probes/h1_e2e.sh WD MODE
# (sh is pid 1 of the namespace: when it exits, whatever the run left is killed with the namespace.)
W=$1; MODE=$2; D=$W/tmp/h1e2e-$MODE; rm -rf "$D"; mkdir -p "$D"
python3 "$W/repo/tools/host_watchdog.py" --task-id t1 --state "$D/s.json" --timeout 3 --escalation-out "$D/esc.json" \
  -- python3 -I "$W/probes/heart.py" "$D/hb" "$MODE" >"$D/out" 2>"$D/err"
echo "watchdog rc=$?"
echo "stderr: $(tail -c 600 "$D/err")"
python3 -I -c "
import json,sys; sys.path.insert(0,'$W/probes'); import common
s=json.load(open('$D/s.json')); print('history[-1]:', json.dumps(s['history'][-1])[:300])
a=common.advancing('$D/hb', 1.0); print('heartbeat after the watchdog returned:', a)
pid=a['after'][0] if a['after'] else None
print('state of the command pid', pid, ':', common.stat_state(pid) if pid else None, common.tasks(pid) if pid else None)
"
