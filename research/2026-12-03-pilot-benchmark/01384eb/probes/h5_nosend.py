"""H5: pidfd_open works but pidfd_send_signal is refused (ENOSYS, as a seccomp filter could answer): _pidfds() still says
yes, so the by-pid fallback for the keeper's own children is not taken. This process plays the keeper (a subreaper;
the command, `sleep 300` in its own session, is its child). The refusal is injected at the name the module calls.
usage: h5_nosend.py inject|control
Exit 0: the command is dead after the timeout cleanup (correct). Exit 1: it runs on (H5 observed)."""
import errno, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import he, running_threads, finish
inject = sys.argv[1] == "inject"
out = {"probe": "H5", "inject": inject, "subreaper": he._become_subreaper()}
proc = subprocess.Popen(["sleep", "300"], start_new_session=True)
time.sleep(0.2)
calls, real_send, real_kill = [], he.signal.pidfd_send_signal, he.os.kill
def send(fd, sig, *rest):
    calls.append(["pidfd_send_signal", int(sig)])
    if inject:
        raise OSError(errno.ENOSYS, "pidfd_send_signal refused (injected)")
    return real_send(fd, sig, *rest)
def kill(pid, sig):
    calls.append(["kill", pid, int(sig)])
    return real_kill(pid, sig)
he.signal.pidfd_send_signal, he.os.kill = send, kill
out["pidfds_says"] = he._pidfds()
out["cleanup"], out["detail"] = he._terminate_posix(proc, 0.5)
time.sleep(0.3)
out["calls_by_kind"] = {k: sum(1 for c in calls if c[0] == k and c[-1] != 0) for k in ("pidfd_send_signal", "kill")}
out["nonzero_signals_reaching_kernel"] = 0 if inject else out["calls_by_kind"]["pidfd_send_signal"]
out["command_running_after"] = running_threads(proc.pid)
finish(out, ok=not out["command_running_after"])
