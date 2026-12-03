#!/usr/bin/env bash
# Reruns every contract probe and control, one at a time, each as pid 1 of its own fresh user+PID namespace, and saves
# the RESULT lines in probes/out/<name>.txt. Usage: bash probes/run_all.sh  (from the work directory)
set -u
W=$(cd "$(dirname "$0")/.." && pwd)
export TMPDIR="$W/tmp"
mkdir -p "$TMPDIR" "$W/probes/out"
PY=/usr/local/bin/python3
NS=(timeout 120 unshare --user --map-root-user --pid --fork --mount-proc)
run() {
  local name=$1; shift
  local rc=0
  "${NS[@]}" "$PY" -I "$@" > "$W/probes/out/$name.txt" 2>&1 || rc=$?
  echo "$name rc=$rc :: $(grep -c '^RESULT ' "$W/probes/out/$name.txt") RESULT line(s)"
}
cd "$W"
run smoke-reuse                 probes/reuse_smoke.py
run H1-repro                    probes/probe_e2e_reuse.py --flag on  --reuse yes --keeper alive
run H1-control-noreuse          probes/probe_e2e_reuse.py --flag on  --reuse no  --keeper alive
run H1-control-flagoff          probes/probe_e2e_reuse.py --flag off --reuse yes --keeper alive
run H2-repro                    probes/probe_e2e_reuse.py --flag on  --reuse yes --keeper killed
run H2-control-noreuse          probes/probe_e2e_reuse.py --flag on  --reuse no  --keeper killed
run H3a-repro                   probes/probe_nosubreaper.py --platform linux --reuse yes
run H3a-control-noreuse         probes/probe_nosubreaper.py --platform linux --reuse no
run H3b-macos-sim               probes/probe_nosubreaper.py --platform macos-sim --reuse yes
run H3b-control-noreuse         probes/probe_nosubreaper.py --platform macos-sim --reuse no
run H6-linux-nosubreaper-none   probes/probe_nosubreaper.py --platform linux --reuse no --left none
for i in 1 2 3 4 5; do run H4-storm-flagon-$i probes/probe_e2e_misc.py --case storm --flag on; done
run H4-control-flagoff          probes/probe_e2e_misc.py --case storm --flag off
for i in 1 2 3; do run H5-timing-$i probes/probe_e2e_misc.py --case timing --flag on; done
run H7-repro                    probes/probe_sweep_reuse.py --reuse yes
run H7-control-noreuse          probes/probe_sweep_reuse.py --reuse no
