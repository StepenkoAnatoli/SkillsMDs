#!/bin/bash
# probes2.sh: suite-level probes, one at a time, each in a pids cgroup of its own under a hard time limit
S=${BT_SCRATCH:?set BT_SCRATCH to the run's scratch directory}
P312=$S/py/cpython-3.12-linux-x86_64-gnu/bin/python3.12; L=$S/logs/p2; mkdir -p "$L"; cd "$S/clone" || exit 2
export TMPDIR=$S/tmp
SUITES="test_host_watchdog test_watchdog_containment test_host_execution_failures test_watchdog_crash"
one() { # one NAME LIMIT CMD...
  n=$1; lim=$2; shift 2; s=$(date +%s); t0=$(ls -A "$TMPDIR" | wc -l)
  "$S/contained.sh" "p2-$n" timeout -s KILL "$lim" "$@" > "$L/$n.log" 2>&1; rc=$?
  fails=$(grep -oE "^(FAIL|ERROR): \S+ \(\S+\)" "$L/$n.log" | sort -u | tr '\n' ';')
  echo "$n rc=$rc $(( $(date +%s) - s ))s | $(grep -E '^Ran [0-9]+ test' "$L/$n.log" | tail -1) | $(grep -E '^(OK|FAILED)' "$L/$n.log" | tail -1) | tmp+$(( $(ls -A "$TMPDIR" | wc -l) - t0 )) | fails: ${fails:-none} | $(grep CONTAINMENT "$L/$n.log" | tr '\n' ' ')" >> "$L/summary.txt"
}
shim() { # shim NAME VENV SUITE ROLES: a suite under a venv whose sitecustomize also loads in -E -s starts (the keeper)
  n=$1; v=$2; t=$3; roles=$4; D=$(mktemp -d "$S/shimlog.XXXXXX") || { echo "$n NOT PERFORMED: no fresh dir" >> "$L/summary.txt"; return; }
  case $v in rec*) echo "$D/signals" ;; *) echo "$D/shim.log" ;; esac > "$S/venv-$v/LOGPATH"
  one "$n" 900 "$S/venv-$v/bin/python" "tools/$t.py"
  log="$D/shim.log"; [ -f "$D/signals" ] && log="$D/signals"
  echo "  startup: $("$P312" -I "$S/startup_check.py" "$log" "$S/venv-$v/lib/python3.12/site-packages/sitecustomize.py" "$roles" | tr '\n' ' ') rc=$?" >> "$L/summary.txt"
  [ -f "$D/signals" ] && { "$P312" -I "$S/rec_check.py" "$D/signals" > "$L/$n.rec"; echo "  record: $(tail -1 "$L/$n.rec")" >> "$L/summary.txt"; }
  echo "  evidence: $D" >> "$L/summary.txt"
}
roles() { # roles SUITE
  case $1 in
    test_host_execution_failures) sup='"harness": {"argv": {"1": ".*/harness[.]py"}}' ;;
    *) sup='"watchdog_cli": {"argv": {"1": ".*/host_watchdog[.]py"}}' ;;
  esac
  echo "{\"runner\": {\"argv\": {\"1\": \"tools/$1[.]py\"}}, $sup, \"keeper\": {\"argv\": {\"3\": \".*/host_keeper[.]py\"}}}"
}
phase() { echo "=== $* $(date -u +%H:%M:%S)" >> "$L/summary.txt"; }

if [ "$1" != B ]; then
phase "1 installed package"
one pkg 600 "$S/pkg_probe.sh"

phase "5 environment"
for t in $SUITES; do one "envi-$t" 900 env -i PATH=/usr/bin:/bin HOME=/nonexistent TMPDIR="$TMPDIR" "$P312" "tools/$t.py"; done
one envi-regression 1200 env -i PATH=/opt/node22/bin:/usr/bin:/bin HOME=/nonexistent TMPDIR="$TMPDIR" "$P312" tools/run_regression.py
one lcctype-empty 600 env LC_CTYPE= "$P312" tools/test_watchdog_crash.py
one lcctype-set 600 env LC_CTYPE=C.UTF-8 "$P312" tools/test_watchdog_crash.py

phase "6 order"
for seed in 11 20261203; do for t in $SUITES; do one "shuf$seed-$t" 900 "$P312" "$S/shuffle.py" "$seed" "tools/$t.py"; done; done
for t in test_watchdog_crash test_host_execution_failures; do
  for id in $("$P312" "$S/list_ids.py" "tools/$t.py"); do one "solo-$t-$id" 600 "$P312" "tools/$t.py" "$id"; done
done

phase "7 repeat"
for i in $(seq 1 10); do one "rep$i-crash" 900 "$P312" tools/test_watchdog_crash.py; done
for i in $(seq 1 10); do one "rep$i-failures" 900 "$P312" tools/test_host_execution_failures.py; done
for i in $(seq 1 10); do one "rep$i-containment" 900 "$P312" tools/test_watchdog_containment.py; done
for i in $(seq 1 5); do one "rep$i-watchdog" 900 "$P312" tools/test_host_watchdog.py; done
fi
if [ "$1" != A ]; then
phase "7 signal record"
for t in test_watchdog_crash test_host_execution_failures; do
  shim "rec-$t" recorder "$t" "$(roles "$t")"
  shim "recnopidfd-$t" recnopidfd "$t" "$(roles "$t")"
done

phase "8 platform APIs removed (venv sitecustomize: reaches the keeper's -E -s start)"
for t in $SUITES; do for v in neutral no_waitid no_pidfd; do shim "$v-$t" "$v" "$t" "$(roles "$t")"; done; done
phase "8 timezone and locale"
one tz-kiritimati 1200 env TZ=Pacific/Kiritimati "$P312" tools/run_regression.py
one locale-c 1200 env LANG=C LC_ALL=C "$P312" tools/run_regression.py
one tz-stjohns-de 1200 env TZ=America/St_Johns LANG=de_DE.UTF-8 LC_ALL=de_DE.UTF-8 "$P312" tools/run_regression.py

phase "11 limits"
one nofile256 1200 bash -c "ulimit -n 256 && exec \"$P312\" tools/run_regression.py"
for t in $SUITES; do one "cpu1-$t" 900 taskset -c 0 "$P312" "tools/$t.py"; done
fi
phase "done $1"
