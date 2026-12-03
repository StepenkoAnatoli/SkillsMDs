#!/bin/bash
# gate.sh PY LOGDIR [CLONE]: the gate, every step run and logged; exits nonzero when any step fails
PY=$1; L=$2; C=${3:-${BT_SCRATCH:?set BT_SCRATCH to the run's scratch directory}/clone}
mkdir -p "$L"; cd "$C" || exit 2
export TMPDIR=${BT_SCRATCH:?set BT_SCRATCH to the run's scratch directory}/tmp
GATE=0
step() { name=$1; shift; printf '### %s: %s\n' "$name" "$*" >> "$L/gate.log"; s=$(date +%s)
  rc=0; "$@" > "$L/$name.log" 2>&1 || rc=$?; printf '### %s rc=%s %ss\n' "$name" "$rc" "$(( $(date +%s) - s ))" >> "$L/gate.log"
  [ "$rc" = 0 ] || GATE=1; }
step hooks "$PY" tools/install_hooks.py
step regression "$PY" tools/run_regression.py
step crash_pidns env HOLDSHORT_REQUIRE_PIDNS=1 "$PY" tools/test_watchdog_crash.py
step node node --test hosts/claude-code/route.test.mjs
printf '### gate rc=%s\n' "$GATE" >> "$L/gate.log"
exit "$GATE"
