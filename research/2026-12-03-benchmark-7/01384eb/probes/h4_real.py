"""H4 with a real kernel refusal (no injection): the supervisor-side call runs in a forked child that has dropped to
uid/gid 65534, so the kernel refuses to signal the root-owned command group (EPERM). The pidfd was opened while the
command was this process's unreaped child. MODE: drop (hypothesis) | keep (control: same fork, no privilege drop).
Run as real root, as pid 1 of a disposable PID namespace (unshare --pid, no user namespace)."""
import json, os, signal, subprocess, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he

mode = sys.argv[1]
assert os.getpid() == 1
child = subprocess.Popen(["sleep", "60"], start_new_session=True)
run = types.SimpleNamespace(pidfd=os.pidfd_open(child.pid), pgid=child.pid)
real = he.signal.pidfd_send_signal
r, w = os.pipe()
pid = os.fork()
if pid == 0:
    calls = []
    def send(fd, sig, info=None, flags=0):          # records, injects nothing
        try:
            res = real(fd, sig, info, flags); calls.append([int(sig), flags, "ok"]); return res
        except OSError as e:
            calls.append([int(sig), flags, f"{type(e).__name__} errno={e.errno}"]); raise
    he.signal.pidfd_send_signal = send
    if mode == "drop":
        os.setgroups([]); os.setresgid(65534, 65534, 65534); os.setresuid(65534, 65534, 65534)
    outcome = he._signal_command_group(run, signal.SIGKILL)
    os.write(w, json.dumps({"uid": os.getuid(), "outcome": outcome, "calls": calls}).encode())
    os._exit(0)
os.close(w)
os.waitpid(pid, 0)
got = json.loads(os.read(r, 65536))
time.sleep(0.3)
got.update(mode=mode, command_pid=child.pid, command_alive_after=child.poll() is None,
           text=he.GROUP_SIGNAL_TEXT[got["outcome"]].format(pgid=run.pgid)[:90])
child.kill(); child.wait()
print(json.dumps(got))
