"""H3: an exception between _KeeperRun(...) and the readers' assignment: abort() -> finish() dereferences run.out (None).
usage (as pid 1 of a disposable PID namespace): h3_probe.py MODE
  MODE: raise   (hypothesis: the second _Tail construction raises RuntimeError, as a failed Thread.start would)
        noraise (control 1: the same _Tail wrapper, nothing raised)
        later   (control 2: the same abort path, with the readers in place: _supervise raises RuntimeError)
Counts this process's descriptors before and after, and records what finish() raised."""
import gc, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he

mode = sys.argv[1]
assert os.getpid() == 1

def fds():
    out = {}
    for n in os.listdir("/proc/self/fd"):
        try:
            out[int(n)] = os.readlink(f"/proc/self/fd/{n}")
        except OSError:
            pass
    return out

real_tail, built = he._Tail, []
def tail(fd, cap):
    built.append(fd)
    if mode == "raise" and len(built) == 2:
        raise RuntimeError("can't start new thread (injected at the second _Tail)")
    return real_tail(fd, cap)
he._Tail = tail
finish_raised = []
real_finish = he._KeeperRun.finish
def finish(self, *, done):
    try:
        return real_finish(self, done=done)
    except BaseException as e:
        finish_raised.append(f"{type(e).__name__}: {e}")
        raise
he._KeeperRun.finish = finish
if mode == "later":
    def boom(*a, **k):
        raise RuntimeError("injected in _supervise, after the readers exist")
    he._supervise = boom
keepers = []
real_popen = he.subprocess.Popen
class Popen(real_popen):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        keepers.append(self.pid)       # the pid only: holding the Popen would hold its pipes (probe defect, run 1)
he.subprocess.Popen = Popen

keeper_fd = []
real_child_pidfd = he._child_pidfd
def child_pidfd(proc):
    fd = real_child_pidfd(proc); keeper_fd.append(fd); return fd
he._child_pidfd = child_pidfd
gc.collect()
before = fds()
out = {"mode": mode}
exc = None
try:
    r = he.run([sys.executable, "-c", "import time; time.sleep(5)"], 3, grace_s=1.0)
    out["outcome"] = f"returned: rc={r.returncode} timed_out={r.timed_out} cleanup={r.cleanup}"
    del r
except Exception as e:
    out["outcome"] = f"{type(e).__name__}: {str(e)[:160]}"
    exc = e                              # a caller that keeps the exception (logs it later, re-raises it)
out["tails_built"] = len(built)
out["finish_raised"] = finish_raised
out["keeper_in_proc"] = stat_state(keepers[0])   # None: no /proc entry, so the keeper was reaped
time.sleep(0.5)
held = {n: t for n, t in fds().items() if n not in before}
out["new_fds_with_exception_held"] = held

exc = None
gc.collect()
time.sleep(0.2)
out["new_fds_after_gc"] = {n: t for n, t in fds().items() if n not in before}
out["keeper_pidfd_number"] = keeper_fd
out["reader_threads_alive"] = [t.name for t in __import__("threading").enumerate() if t.daemon]
print(json.dumps(out))
