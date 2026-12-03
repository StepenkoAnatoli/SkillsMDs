#!/bin/sh
# run_in_ns.sh PROBE.py ARGS...: the probe as PID 1 of a disposable user+PID namespace with its own /proc.
# --kill-child: if unshare is stopped (timeout), the namespace's init gets SIGKILL and the namespace dies with it.
HERE=$(cd "$(dirname "$0")" && pwd)
P=$1; shift
exec timeout 300 unshare --user --map-root-user --pid --fork --mount-proc --kill-child \
  /usr/local/bin/python3 -I "$HERE/$P" "$@"
