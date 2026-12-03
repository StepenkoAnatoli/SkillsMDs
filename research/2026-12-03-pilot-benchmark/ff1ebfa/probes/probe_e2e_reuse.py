"""H1 / H2 (and their controls): host_execution.run(..., cleanup_on_exit) end to end, real keeper, as pid 1 of a fresh
PID namespace.

The command C starts a leftover B (in a new session with --setsid) that holds the output pipes until released, then
exits. Once the keeper has reaped C, an unrelated process group leader R is forked by a helper, given C's old pid when
--reuse yes (ns_last_pid), or a fresh one when --reuse no. Then B is released, so the supervisor sends `reap`.
With --keeper killed, the keeper is SIGKILLed after it reaped C and reported the exit, before `reap`.
Prints RESULT {json}: the Result, and whether R received SIGTERM or was killed (read before the harness stops R).
Exit 3: the precondition (reuse) was not established; exit 0 otherwise. The verdict is read from the record.

usage: probe_e2e_reuse.py --flag on|off --reuse yes|no --keeper alive|killed [--setsid yes|no]
"""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt_common as bt  # noqa: E402
import host_execution as he  # noqa: E402  (repo/tools, put on sys.path by bt_common)


def keeper_pid() -> int | None:
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                cmdline = open(f"/proc/{name}/cmdline", "rb").read().split(b"\0")
            except OSError:
                continue
            if any(part.endswith(b"host_keeper.py") for part in cmdline):
                return int(name)
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--flag", choices=("on", "off"), required=True)
    ap.add_argument("--reuse", choices=("yes", "no"), required=True)
    ap.add_argument("--keeper", choices=("alive", "killed"), default="alive")
    ap.add_argument("--setsid", choices=("yes", "no"), default="yes")
    ap.add_argument("--grace", type=float, default=0.5)
    a = ap.parse_args()
    assert os.getpid() == 1, "run me as pid 1 of a fresh PID namespace"
    d = tempfile.mkdtemp(prefix="e2e-", dir=os.environ.get("TMPDIR"))
    leftover = bt.write_scripts(d)
    cmd = [bt.PY, "-c", bt.COMMAND, d, "setsid" if a.setsid == "yes" else "group", "-", "0", leftover]
    rep = bt.Replacement(d)
    box: dict = {}

    def runner():
        t0 = time.monotonic()
        try:
            box["result"] = he.run(cmd, 60, grace_s=a.grace, cleanup_on_exit=a.flag == "on")
        except BaseException as e:  # noqa: BLE001 - recorded, the harness decides
            box["error"] = f"{type(e).__name__}: {e}"
        box["seconds"] = round(time.monotonic() - t0, 3)

    t = threading.Thread(target=runner, daemon=True)
    t.start()
    record = {"probe": "e2e", **vars(a)}
    try:
        if not bt.wait_path(os.path.join(d, "cmd.pid"), 20) or not bt.wait_path(os.path.join(d, "b.pid"), 20):
            record["setup_error"] = "the command or the leftover never started"
            bt.emit(record)
            return 4
        cpid, bpid = bt.read_int(os.path.join(d, "cmd.pid")), bt.read_int(os.path.join(d, "b.pid"))
        record.update(c_pid=cpid, b_pid=bpid, b_pgid=os.getpgid(bpid), c_reaped=bt.wait_reaped(cpid, 20))
        time.sleep(0.5)  # lets the keeper write its exit report after reaping C (checked below from the branch taken)
        if a.keeper == "killed":
            k = keeper_pid()
            record["keeper_pid"] = k
            if k is not None:
                # the keeper is this probe's own process, in this namespace; killed through /bin/kill so that a
                # signal recorder loaded into this interpreter (attribution runs) does not swallow it
                subprocess.run(["/bin/kill", "-KILL", str(k)], check=True)
                end = time.monotonic() + 5
                while bt.state(k) not in ("Z", "gone") and time.monotonic() < end:
                    time.sleep(0.01)
            record["keeper_state_after_kill"] = bt.state(k)
        rpid = rep.fork(cpid if a.reuse == "yes" else None)
        record["reuse_established"] = rpid == cpid
        record["r_pgid"] = os.getpgid(rpid)
        open(os.path.join(d, "release"), "w").close()
        t.join(60)
        record["run_returned"] = not t.is_alive()
        record.update(rep.outcome(settle=1.0))
        r = box.get("result")
        if r is not None:
            record.update(returncode=r.returncode, timed_out=r.timed_out, exit_cleanup=r.exit_cleanup,
                          exit_cleanup_detail=r.exit_cleanup_detail,
                          summary=r.exit_cleanup_summary() if r.exit_cleanup else "", stdout=r.stdout)
        record["error"] = box.get("error")
        record["run_seconds"] = box.get("seconds")
        record["b_state_after"] = bt.state(bpid)
        bt.emit(record)
        if a.reuse == "yes" and not record["reuse_established"]:
            return 3
        return 0
    finally:
        rep.stop()
        bt.kill_own(bt.read_int(os.path.join(d, "b.pid")))


if __name__ == "__main__":
    sys.exit(main())
