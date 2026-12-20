#!/bin/sh
# run_ns.sh PROBE.py ARGS...: runs one probe as pid 1 of a fresh user+PID namespace (disposable: when pid 1 exits,
# the kernel kills every process left in it), under timeout 900, with TMPDIR in the work dir.
W=$(cd "$(dirname "$0")/.." && pwd)
export TMPDIR="$W/tmp"
exec timeout 900 unshare --user --map-root-user --pid --fork --mount-proc /usr/local/bin/python3 -I "$@"
