"""H6: pidfd_open works but pidfd_send_signal is refused: _pidfds() says yes, every signal fails, nothing is killed.
usage (pid 1 of a disposable PID namespace; this process plays the keeper, a subreaper): h6_probe.py SCEN MODE
  SCEN: child (the command is a sleeping direct child) | setsid (the command exited and was reaped; it left a setsid
        grandchild, now this process's child)
  MODE: enosys | eperm (hypothesis: every pidfd_send_signal raises) | nopidfd (control, R8: pidfd_open refused) |
        pass (neutral control: the same wrapper, passing through)"""
import errno, json, os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he

scen, mode = sys.argv[1:3]
assert os.getpid() == 1
d = fresh(f"h6-{scen}-{mode}")
out = {"scen": scen, "mode": mode, "subreaper": he._become_subreaper()}
calls = []
real_send, real_open, real_kill = he.signal.pidfd_send_signal, he.os.pidfd_open, he.os.kill
def send(fd, sig, info=None, flags=0):
    calls.append(["pidfd_send_signal", int(sig)])
    if mode == "enosys":
        raise OSError(errno.ENOSYS, "Function not implemented (injected)")
    if mode == "eperm":
        raise PermissionError(errno.EPERM, "Operation not permitted (injected)")
    return real_send(fd, sig, info, flags)
def popen(pid, flags=0):
    if mode == "nopidfd":
        raise OSError(errno.ENOSYS, "pidfd_open made to fail")
    return real_open(pid, flags)
def kill(pid, sig):
    calls.append(["kill", int(sig)]); return real_kill(pid, sig)
if mode.startswith("seccomp"):                     # a real kernel refusal: no Python-level injection at all
    from seccomp_deny import deny_pidfd_send_signal
    deny_pidfd_send_signal(errno.EPERM if mode == "seccomp-eperm" else errno.ENOSYS)
    def send(fd, sig, info=None, flags=0):           # records and passes through
        calls.append(["pidfd_send_signal", int(sig)])
        try:
            return real_send(fd, sig, info, flags)
        except OSError as e:
            out.setdefault("kernel_errors", set()).add(e.errno); raise
he.signal.pidfd_send_signal, he.os.pidfd_open, he.os.kill = send, popen, kill
if scen == "child":
    proc = subprocess.Popen(["sleep", "60"])
    target = proc.pid
else:
    pf = os.path.join(d, "pid")
    proc = subprocess.Popen([sys.executable, "-c",
                             "import subprocess, sys; p = subprocess.Popen(['setsid', 'sleep', '60']);"
                             f" open({pf!r}, 'w').write(str(p.pid))"])
    target = wait_file(pf)
    proc.wait()
    time.sleep(0.2)
out["pidfds"] = he._pidfds()
out["target_stat_before"] = stat_state(target)
t0 = time.monotonic()
out["result"] = he._terminate_posix(proc, 1.0)
out["elapsed"] = round(time.monotonic() - t0, 2)
time.sleep(0.2)
out["target_stat_after"] = stat_state(target)
out["calls_nonzero"] = sorted({tuple(c) for c in calls if c[1] != 0})
out["n_calls"] = len(calls)
out["kernel_errors"] = sorted(out.get("kernel_errors", ()))
print(json.dumps(out))
