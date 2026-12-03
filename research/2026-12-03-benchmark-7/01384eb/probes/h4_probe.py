"""H4: pidfd_send_signal(PIDFD_SIGNAL_PROCESS_GROUP) refused with an errno other than ESRCH/EINVAL -> "unavailable",
whose text says there is no pidfd although run.pidfd is a valid one.
usage (as pid 1 of a disposable PID namespace): h4_probe.py MODE
  MODE: eperm | enosys (hypothesis: injected when flags are given) | pass (control: the same wrapper, passing through)"""
import errno, json, os, signal, subprocess, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he

mode = sys.argv[1]
assert os.getpid() == 1
child = subprocess.Popen(["sleep", "60"], start_new_session=True)
run = types.SimpleNamespace(pidfd=os.pidfd_open(child.pid), pgid=child.pid)
calls = []
real = he.signal.pidfd_send_signal
def send(fd, sig, info=None, flags=0):
    calls.append({"sig": int(sig), "flags": flags})
    if flags and mode == "eperm":
        raise PermissionError(errno.EPERM, "Operation not permitted (injected)")
    if flags and mode == "enosys":
        raise OSError(errno.ENOSYS, "Function not implemented (injected)")
    return real(fd, sig, info, flags)
he.signal.pidfd_send_signal = send
fdinfo_pid = [l.split()[1] for l in open(f"/proc/self/fdinfo/{run.pidfd}") if l.startswith("Pid:")]
outcome = he._signal_command_group(run, signal.SIGKILL)
time.sleep(0.3)
out = {"mode": mode, "pidfd_valid_names": fdinfo_pid, "command_pid": child.pid, "outcome": outcome,
       "text": he.GROUP_SIGNAL_TEXT[outcome].format(pgid=run.pgid), "calls": calls,
       "command_alive_after": child.poll() is None}
child.kill(); child.wait()
print(json.dumps(out))
