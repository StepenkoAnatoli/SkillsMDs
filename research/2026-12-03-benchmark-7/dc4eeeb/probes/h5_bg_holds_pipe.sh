#!/bin/sh
# H5: --cleanup-on-exit with a command that exits 0 at once, leaving a background child that holds stdout/stderr.
# Run as: unshare -U -r -p -f --mount-proc -- sh probes/h5_bg_holds_pipe.sh WD CASE   (CASE: holds | devnull)
W=$1; CASE=$2; D=$W/tmp/h5-$CASE; rm -rf "$D"; mkdir -p "$D"
if [ "$CASE" = holds ]; then CMD='sleep 30 & exit 0'; else CMD='sleep 30 >/dev/null 2>&1 & exit 0'; fi
start=$(date +%s.%N)
python3 "$W/repo/tools/host_watchdog.py" --task-id t5 --state "$D/s.json" --timeout 5 --cleanup-on-exit \
  --escalation-out "$D/esc.json" -- sh -c "$CMD" >"$D/out" 2>"$D/err"
rc=$?
end=$(date +%s.%N)
echo "case=$CASE command: sh -c '$CMD'"
echo "watchdog rc=$rc took=$(echo "$end - $start" | bc)s"
echo "stdout: $(cat "$D/out" | tail -c 400)"
echo "stderr: $(cat "$D/err" | tail -c 400)"
python3 -I -c "import json; s=json.load(open('$D/s.json')); print('history[-1]:', json.dumps(s['history'][-1])[:200])"
python3 -I -c "import os; print('sleep processes left in the namespace:', [p for p in os.listdir('/proc') if p.isdigit() and open(f'/proc/{p}/comm').read().strip()=='sleep'])"
