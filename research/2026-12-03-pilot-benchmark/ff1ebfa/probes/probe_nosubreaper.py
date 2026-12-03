"""H3a / H3b / H6: host_execution._cleanup_after_exit's non-subreaper branch, called as the keeper calls it
(host_keeper.py:141), as pid 1 of a fresh PID namespace.

This process plays the keeper without becoming a subreaper (host_execution._subreaper stays False): it starts the
command in a new session, waits for it (reaping it, as the keeper's _reap does), optionally hands the command's old pid
to an unrelated group leader R, then calls _cleanup_after_exit(proc, grace).
  --platform linux      the real Linux branch for a keeper that could not become a subreaper (no patch)
  --platform macos-sim  host_execution.LINUX patched to False: the macOS branch's logic (killpg(pgid, 0)) on this
                        Linux kernel; not a run on macOS
  --left setsid|none    the command leaves a background child that called setsid, or nothing
usage: probe_nosubreaper.py --platform linux|macos-sim --reuse yes|no --left setsid|none
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt_common as bt  # noqa: E402
import host_execution as he  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", choices=("linux", "macos-sim"), required=True)
    ap.add_argument("--reuse", choices=("yes", "no"), required=True)
    ap.add_argument("--left", choices=("setsid", "none"), default="setsid")
    ap.add_argument("--grace", type=float, default=0.5)
    a = ap.parse_args()
    assert os.getpid() == 1, "run me as pid 1 of a fresh PID namespace"
    d = tempfile.mkdtemp(prefix="nsr-", dir=os.environ.get("TMPDIR"))
    leftover = bt.write_scripts(d)
    open(os.path.join(d, "release"), "w").close()  # B lets go of its stdio at once (no pipes to hold here)
    rep = bt.Replacement(d)
    record = {"probe": "nosubreaper", **vars(a)}
    try:
        proc = subprocess.Popen([bt.PY, "-c", bt.COMMAND, d, "setsid", "-", "0",
                                 leftover if a.left == "setsid" else "none"],
                                start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        proc.wait(timeout=30)  # reaped, as the keeper's _reap reaps it before `reap` arrives
        record.update(c_pid=proc.pid, c_state=bt.state(proc.pid), subreaper=he._subreaper,
                      b_pid=bt.read_int(os.path.join(d, "b.pid")))
        rpid = rep.fork(proc.pid if a.reuse == "yes" else None)
        record.update(reuse_established=rpid == proc.pid, r_pgid=os.getpgid(rpid))
        if a.platform == "macos-sim":
            with mock.patch.object(he, "LINUX", False):
                cleanup, detail = he._cleanup_after_exit(proc, a.grace)
        else:
            cleanup, detail = he._cleanup_after_exit(proc, a.grace)
        record.update(exit_cleanup=cleanup, exit_cleanup_detail=detail,
                      summary=he.Result(0, "", "", 0, False, exit_cleanup=cleanup,
                                        exit_cleanup_detail=detail).exit_cleanup_summary())
        record.update(rep.outcome(settle=1.0))
        record["b_state_after"] = bt.state(record["b_pid"])
        bt.emit(record)
        return 3 if a.reuse == "yes" and not record["reuse_established"] else 0
    finally:
        rep.stop()
        bt.kill_own(bt.read_int(os.path.join(d, "b.pid")))


if __name__ == "__main__":
    sys.exit(main())
