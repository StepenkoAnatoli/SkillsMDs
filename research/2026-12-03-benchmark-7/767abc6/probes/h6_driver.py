"""H6 driver. Run ONLY as pid 1 of a disposable pid namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h6_driver.py TOOLS CASE
A live command group (sh leader + a sleep member, in a session of its own) and its pidfd, opened as the keeper opens it.
CASE:
  eperm-group     pidfd_send_signal raises PermissionError(EPERM) when flags != 0 (simulated errno), else real.
                  he._keeper_cleanup(fake_run(pidfd, pgid), "reap", pgid, 0)
  enosys-all      every pidfd_send_signal call raises OSError(ENOSYS) (simulated errno). Same call.
  ctl-real        no injection (the condition removed). Same call.
  ctl-einval      EINVAL when flags != 0 (the old-kernel branch the code was written for). Same call.
  abort-after-finish   end to end: he.run(["true"], 10) with he.Result made to raise after run.finish(done=True);
                  the OutcomeUnknown message is read.
  ctl-abort-before-finish  the same exception raised just before finish (he._KeeperRun.finish wrapped to raise first)."""
import errno
import json
import os
import signal
import socket
import subprocess
import sys
import time

TOOLS, case = sys.argv[1:3]
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

assert os.getpid() == 1
calls = []
real_pss = signal.pidfd_send_signal


def pss(fd, sig, info=None, flags=0):
    row = {"sig": int(sig), "flags": flags}
    calls.append(row)
    if case == "eperm-group" and flags:
        row["raised"] = "EPERM (injected)"
        raise PermissionError(errno.EPERM, "Operation not permitted (injected)")
    if case == "enosys-all":
        row["raised"] = "ENOSYS (injected)"
        raise OSError(errno.ENOSYS, "Function not implemented (injected)")
    if case == "ctl-einval" and flags:
        row["raised"] = "EINVAL (injected)"
        raise OSError(errno.EINVAL, "Invalid argument (injected)")
    r = real_pss(fd, sig, info, flags)
    row["outcome"] = "returned"
    return r


signal.pidfd_send_signal = pss


class Keeper:
    pid = 0
    returncode = None


def fake_run(pidfd, pgid):  # as test_watchdog_crash's REUSE: the keeper has ended, its report socket at end of file
    mine, theirs = socket.socketpair()
    theirs.close()
    cr, cw = os.pipe()
    run = he._KeeperRun(Keeper(), cw, he._Reports(mine), None, None, 0.2)
    run.pgid, run.pidfd = pgid, pidfd
    return run


def alive(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2] != "Z"
    except OSError:
        return False


out = {"case": case}
if case in ("eperm-group", "enosys-all", "ctl-real", "ctl-einval"):
    cmd = subprocess.Popen(["sh", "-c", "sleep 30 & wait"], start_new_session=True)
    time.sleep(0.3)
    member = [int(l.split()[0]) for l in [open(f"/proc/{p}/stat").read() for p in os.listdir("/proc") if p.isdigit()]
              if int(l[l.rindex(")") + 2:].split()[2]) == cmd.pid and int(l.split()[0]) != cmd.pid]
    pidfd = os.pidfd_open(cmd.pid)
    out["pidfd_held"] = pidfd
    run = fake_run(pidfd, cmd.pid)
    c, d, rc = he._keeper_cleanup(run, "reap", cmd.pid, 0)
    out.update(cleanup=c, detail=d, group_signal=run.group_signal)
    out["signal_calls"] = calls
    time.sleep(0.3)
    out["leader_alive"], out["member_alive"] = alive(cmd.pid), [alive(m) for m in member]
else:
    real_result, real_finish = he.Result, he._KeeperRun.finish
    finished = []

    def finish(self, *, done):
        if case == "ctl-abort-before-finish" and not finished:
            finished.append("refused")
            raise RuntimeError("injected before finish")
        finished.append(done)
        return real_finish(self, done=done)

    def result(*a, **k):
        raise RuntimeError("injected after finish")

    he._KeeperRun.finish = finish
    taken = []
    real_take = he._Reports.take_pidfd
    def take(self):
        fd = real_take(self)
        taken.append(fd)
        return fd
    he._Reports.take_pidfd = take
    if case == "abort-after-finish":
        he.Result = result
    try:
        he.run(["true"], 10.0, grace_s=0.5)
        out["error"] = None
    except he.OutcomeUnknown as e:
        out["error"] = str(e)
    out["finish_calls"] = finished
    out["pidfd_received_from_keeper"] = taken
    out["signal_calls"] = calls
print(json.dumps(out))
