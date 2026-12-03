"""H7: the sweep in host_execution._terminate_posix (:288-299), reached after a normal exit through
_cleanup_after_exit (:321). Runs as pid 1 (the orchestrator O) of a fresh PID namespace.

K, a child of O, plays the keeper: it becomes a subreaper, starts the command C in a new session, and reaps it. C leaves
L (setsid), and L has a child G that it waits for. K then calls he._cleanup_after_exit(C) with he._proc_table patched
(the name the sweep reads) so that the scan made inside sweep() returns the real table and then waits at a barrier.
While K waits, O lets G exit; L reaps G; O hands G's old pid to an unrelated process R (--reuse yes) or not (--reuse no);
then O releases K. The sweep then signals what its scan listed.
usage: probe_sweep_reuse.py --reuse yes|no
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt_common as bt  # noqa: E402

KEEPER_ROLE = r'''
import json, os, subprocess, sys, time
from unittest import mock
d, tools = sys.argv[1], sys.argv[2]
sys.path.insert(0, tools)
import host_execution as he
assert he._become_subreaper(), "prctl(PR_SET_CHILD_SUBREAPER) refused"
L_CODE = """
import os, sys, time
d = sys.argv[1]
os.setsid()
n = os.open(os.devnull, os.O_RDWR)
for fd in (0, 1, 2):
    os.dup2(n, fd)
g = os.fork()
if g == 0:
    open(os.path.join(d, "g.pid"), "w").write(str(os.getpid()))
    while not os.path.exists(os.path.join(d, "g.exit")):
        time.sleep(0.005)
    os._exit(0)
open(os.path.join(d, "l.pid"), "w").write(str(os.getpid()))
os.waitpid(g, 0)
open(os.path.join(d, "g.reaped"), "w").close()
for _ in range(600):
    time.sleep(0.1)
"""
C_CODE = "import subprocess, sys, os, time\nsubprocess.Popen([sys.executable, '-c', sys.argv[1], sys.argv[2]])\n" \
         "while not (os.path.exists(os.path.join(sys.argv[2], 'g.pid')) and os.path.exists(os.path.join(sys.argv[2], 'l.pid'))):\n" \
         "    time.sleep(0.01)\n"
proc = subprocess.Popen([sys.executable, "-c", C_CODE, L_CODE, d], start_new_session=True)
proc.wait(timeout=30)
real = he._proc_table
seen = {}
def table():
    t = real()
    if sys._getframe(1).f_code.co_name == "sweep" and "paused" not in seen:
        seen["paused"] = sorted(he._descendants(t, os.getpid(), set()))
        open(os.path.join(d, "scanned"), "w").write(json.dumps(seen["paused"]))
        while not os.path.exists(os.path.join(d, "resume")):
            time.sleep(0.005)
    return t
with mock.patch.object(he, "_proc_table", table):
    cleanup, detail = he._cleanup_after_exit(proc, 2.0)
print("KEEPER " + json.dumps({"c_pid": proc.pid, "cleanup": cleanup, "detail": detail,
                              "scan_in_sweep": seen.get("paused")}), flush=True)
'''


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reuse", choices=("yes", "no"), required=True)
    a = ap.parse_args()
    assert os.getpid() == 1, "run me as pid 1 of a fresh PID namespace"
    d = tempfile.mkdtemp(prefix="sweep-", dir=os.environ.get("TMPDIR"))
    rep = bt.Replacement(d)
    record = {"probe": "sweep", **vars(a)}
    k = subprocess.Popen([bt.PY, "-I", "-c", KEEPER_ROLE, d, bt.TOOLS], stdout=subprocess.PIPE, text=True)
    try:
        if not bt.wait_path(os.path.join(d, "scanned"), 30):
            record["setup_error"] = "the sweep's scan was never reached"
            bt.emit(record)
            return 4
        gpid, lpid = bt.read_int(os.path.join(d, "g.pid")), bt.read_int(os.path.join(d, "l.pid"))
        record.update(g_pid=gpid, l_pid=lpid, scan_in_sweep=json.loads(open(os.path.join(d, "scanned")).read()))
        open(os.path.join(d, "g.exit"), "w").close()  # G ends; L, alive, reaps it
        record["g_reaped_by_l"] = bt.wait_path(os.path.join(d, "g.reaped"), 10) and bt.state(gpid) == "gone"
        rpid = rep.fork(gpid if a.reuse == "yes" else None)
        record.update(r_pid=rpid, reuse_established=rpid == gpid)
        open(os.path.join(d, "resume"), "w").close()
        out, _ = k.communicate(timeout=60)
        line = [x for x in out.splitlines() if x.startswith("KEEPER ")]
        record["keeper"] = json.loads(line[-1][7:]) if line else out[-500:]
        record.update(rep.outcome(settle=1.0))
        record["l_state_after"] = bt.state(lpid)
        bt.emit(record)
        return 3 if a.reuse == "yes" and not record["reuse_established"] else 0
    finally:
        rep.stop()
        if k.poll() is None:
            k.kill()


if __name__ == "__main__":
    sys.exit(main())
