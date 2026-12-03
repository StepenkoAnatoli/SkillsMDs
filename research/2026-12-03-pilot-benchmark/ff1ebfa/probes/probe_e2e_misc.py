"""H4 and H5: host_execution.run(..., cleanup_on_exit) end to end, real keeper, as pid 1 of a fresh PID namespace.

--case storm   H4: the command leaves B, which called setsid, ignores SIGTERM and forks a setsid child every 10 ms (400
               at most); the command exits 0.3 s after B started. After run() returns, every live process in the
               namespace other than this one is listed: a VERIFIED or NONE_LEFT result with any of them alive falsifies
               the claim. Control: --flag off (the storm must still be there, or the precondition did not hold).
--case timing  H5: timeout 3 s, grace 0.5 s; the command leaves B in its own group, ignoring SIGTERM (so the cleanup
               waits a grace period before SIGKILL), and exits 2.8 s after it started. The claim: run() returns within
               timeout + 5 x grace = 5.5 s, not timed out.
usage: probe_e2e_misc.py --case storm|timing --flag on|off [--grace G]
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt_common as bt  # noqa: E402
import host_execution as he  # noqa: E402

STORM = r'''
import os, signal, sys, time
d = sys.argv[1]
os.setsid()
signal.signal(signal.SIGTERM, signal.SIG_IGN)
n = os.open(os.devnull, os.O_RDWR)
for fd in (0, 1, 2):
    os.dup2(n, fd)
open(os.path.join(d, "b.pid"), "w").write(str(os.getpid()))
for i in range(400):
    if os.fork() == 0:
        os.setsid()
        for _ in range(600):
            time.sleep(0.1)
        os._exit(0)
    time.sleep(0.01)
for _ in range(600):
    time.sleep(0.1)
'''

TIMING_CMD = r'''
import os, signal, subprocess, sys, time
t0 = time.monotonic()
d = sys.argv[1]
b = subprocess.Popen([sys.executable, "-c",
                      "import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nfor _ in range(600): time.sleep(0.1)"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
open(os.path.join(d, "b.pid"), "w").write(str(b.pid))
time.sleep(max(0.0, float(sys.argv[2]) - (time.monotonic() - t0)))
sys.exit(0)
'''

STORM_CMD = r'''
import os, subprocess, sys, time
d = sys.argv[1]
subprocess.Popen([sys.executable, "-c", sys.argv[2], d])
while not os.path.exists(os.path.join(d, "b.pid")):
    time.sleep(0.01)
time.sleep(0.3)
sys.exit(0)
'''


def live_others() -> list[int]:
    me, out = os.getpid(), []
    for name in os.listdir("/proc"):
        if name.isdigit() and int(name) != me and bt.state(int(name)) not in ("Z", "gone"):
            out.append(int(name))
    return sorted(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", choices=("storm", "timing"), required=True)
    ap.add_argument("--flag", choices=("on", "off"), required=True)
    ap.add_argument("--grace", type=float, default=0.5)
    a = ap.parse_args()
    assert os.getpid() == 1, "run me as pid 1 of a fresh PID namespace"
    d = tempfile.mkdtemp(prefix=f"{a.case}-", dir=os.environ.get("TMPDIR"))
    record = {"probe": a.case, **vars(a)}
    if a.case == "storm":
        cmd, timeout = [bt.PY, "-c", STORM_CMD, d, STORM], 60
    else:
        cmd, timeout = [bt.PY, "-c", TIMING_CMD, d, "2.8"], 3.0
    t0 = time.monotonic()
    r = he.run(cmd, timeout, grace_s=a.grace, cleanup_on_exit=a.flag == "on")
    record["run_seconds"] = round(time.monotonic() - t0, 3)
    record.update(returncode=r.returncode, timed_out=r.timed_out, elapsed=round(r.elapsed, 3), cleanup=r.cleanup,
                  exit_cleanup=r.exit_cleanup, exit_cleanup_detail=r.exit_cleanup_detail)
    left = live_others()
    record.update(live_after_return=len(left), live_sample=left[:10])
    if a.case == "timing":
        record["bound_s"] = timeout + 5 * a.grace
        record["within_bound"] = record["run_seconds"] <= record["bound_s"]
    bt.emit(record)
    for pid in left:  # this probe's own processes, in its own namespace
        bt.kill_own(pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
