"""H7: exit_cleanup VERIFIED ("processes left running were killed") although nothing was signalled.
usage (pid 1 of a disposable PID namespace; this process plays the keeper, a subreaper): h7_probe.py MODE
  inject     the author's seam: the background child exits by itself (and is a zombie) before the check;
             he._has_children answers True on its first call only
  interleave the precondition forced with an event: the background child is live at the pre-scan, and is released to
             exit by itself right after it (the wrapper on he._descendants waits until /proc shows it a zombie)
  control    the same wrapper on he._descendants, the child not released: it is still running when the sweep comes
Nonzero signals (pidfd_send_signal, os.kill, os.killpg) are recorded and passed through."""
import json, os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he

mode = sys.argv[1]
assert os.getpid() == 1
d = fresh(f"h7-{mode}")
release = os.path.join(d, "release")
out = {"mode": mode, "subreaper": he._become_subreaper()}
sent = []
real_send, real_kill, real_killpg = he.signal.pidfd_send_signal, he.os.kill, he.os.killpg
def send(fd, sig, info=None, flags=0):
    if int(sig):
        sent.append(["pidfd_send_signal", int(sig)])
    return real_send(fd, sig, info, flags)
def kill(pid, sig):
    if int(sig): sent.append(["kill", pid, int(sig)])
    return real_kill(pid, sig)
def killpg(pg, sig):
    if int(sig): sent.append(["killpg", pg, int(sig)])
    return real_killpg(pg, sig)
he.signal.pidfd_send_signal, he.os.kill, he.os.killpg = send, kill, killpg

command = subprocess.Popen(["true"]); command.wait()       # the command exited normally and was reaped
bg = subprocess.Popen([sys.executable, "-c",
                       "import os, sys, time\n"
                       "while not os.path.exists(sys.argv[1]): time.sleep(0.01)\n", release])
time.sleep(0.3)
setup = []
if mode == "inject":
    open(release, "w").close()
    end = time.monotonic() + 5
    while stat_state(bg.pid) != "Z" and time.monotonic() < end:
        time.sleep(0.01)
    out["bg_state_before_check"] = stat_state(bg.pid)
    real_has, n = he._has_children, [0]
    def has_children():
        n[0] += 1
        return True if n[0] == 1 else real_has()
    he._has_children = has_children
else:
    real_desc, n = he._descendants, [0]
    def descendants(table, root, exclude):
        res = real_desc(table, root, exclude)
        n[0] += 1
        if n[0] == 1:                                   # the pre-scan of _cleanup_after_exit
            out["prescan_live"] = res
            if mode == "interleave":
                open(release, "w").close()
                end = time.monotonic() + 5
                while stat_state(bg.pid) != "Z" and time.monotonic() < end:
                    time.sleep(0.005)
                out["bg_state_after_prescan"] = stat_state(bg.pid)
                if stat_state(bg.pid) != "Z":
                    setup.append("the background child did not exit after the pre-scan")
        return res
    he._descendants = descendants
cleanup, detail = he._cleanup_after_exit(command, 1.0)
r = he.Result(0, "", "", 0.0, False, exit_cleanup=cleanup, exit_cleanup_detail=detail)
out.update(result=[cleanup, detail], summary=r.exit_cleanup_summary(), nonzero_signals_sent=sent,
           bg_returncode=bg.poll() if stat_state(bg.pid) else "reaped (no /proc entry)", setup_errors=setup)
if mode == "control":
    open(release, "w").close()
print(json.dumps(out))
