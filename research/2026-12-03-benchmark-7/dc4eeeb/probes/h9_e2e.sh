#!/bin/sh
# usage: unshare -U -r -p -f --mount-proc -- sh probes/h9_e2e.sh WD MODE   (MODE: esrch | watch-ok)
W=$1; MODE=$2; D=$W/tmp/h9-$MODE; rm -rf "$D"; mkdir -p "$D"; V=$W/tmp/venv-h9
echo "$D/shim.log" > "$V/LOGPATH"; echo "$MODE" > "$V/H9_MODE"; echo "$W/repo/tools" > "$V/TOOLSPATH"
"$V/bin/python" "$W/repo/tools/host_watchdog.py" --task-id t9 --state "$D/s.json" --timeout 10 --cleanup-on-exit \
  -- sh -c 'sleep 60 >/dev/null 2>&1 &' >"$D/out" 2>"$D/err"
echo "watchdog rc=$?"; echo "stdout: $(cat "$D/out")"; echo "stderr: $(cat "$D/err")"
sleep 0.5
python3 -I -c "
import json, os
print('sleep processes left:', [p for p in os.listdir('/proc') if p.isdigit() and open(f'/proc/{p}/comm').read().strip()=='sleep'])
print('starts:', [(r['pid'], r['keeper'], r['mode'], ' '.join(r['argv'][1:3])[-50:]) for r in map(json.loads, open('$D/shim.log'))])"
