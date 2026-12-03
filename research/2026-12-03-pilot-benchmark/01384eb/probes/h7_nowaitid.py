"""H7: _kill_keeper_group without a keeper pidfd (as on macOS) and without os.waitid (macOS's Python has none): the
keeper was reaped by the kernel while SIGCHLD was ignored, the disposition was then restored, and an unrelated group
took the keeper's id. Correct: nothing is sent by the id; the unrelated group lives.
usage: h7_nowaitid.py removed|neutral|nocondition
  removed     os.waitid removed in this process (the only process that runs the code), SIGCHLD ignored then restored
  neutral     the same, os.waitid kept (Linux as it is)
  nocondition os.waitid removed, SIGCHLD never ignored (the keeper stays a zombie: its id cannot be taken)
Exit 0: the unrelated group survived (correct). Exit 1: it was killed through the old id (H7 observed)."""
import os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import he, tmpdir, wait_file, leader_state, finish, HERE
mode = sys.argv[1]
if mode in ("removed", "nocondition"):
    del os.waitid
out = {"probe": "H7", "mode": mode, "waitid_present": hasattr(os, "waitid"), "kqueue_present": hasattr(he.select, "kqueue")}
if mode != "nocondition":
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)
keeper = subprocess.Popen(["sleep", "300"], start_new_session=True)       # the keeper's stand-in, a group leader
watch = he._ExitWatch(keeper)
out["watch_available"] = watch.available
os.kill(keeper.pid, signal.SIGKILL)                                        # this probe's own child
deadline = time.monotonic() + 5
while time.monotonic() < deadline and leader_state(keeper.pid) not in ((None,) if mode != "nocondition" else ("Z",)):
    time.sleep(0.02)
out["keeper_state_after_kill"] = leader_state(keeper.pid)
signal.signal(signal.SIGCHLD, signal.SIG_DFL)                              # the disposition restored
out["returncode_says"], out["auto_reaped_now"] = keeper.returncode, he._children_auto_reaped()
d = tmpdir(); pf = os.path.join(d, "other.pid")
holder = subprocess.Popen([sys.executable, "-I", os.path.join(HERE, "holder.py"), str(keeper.pid), pf])
other = wait_file(pf)
out["old_id"], out["other_pid"], out["reused"] = keeper.pid, other, other == keeper.pid
calls, real_killpg = [], he.os.killpg
def killpg(pgid, sig):                        # recorded and passed through: every process here is this namespace's
    calls.append([pgid, int(sig)])
    return real_killpg(pgid, sig)
he.os.killpg = killpg
out["owns_unreaped"] = he._owns_unreaped(keeper, watch)
out["kill"] = he._kill_keeper_group(keeper, watch, None)
time.sleep(0.3)
out["killpg_calls"], out["other_state_after"] = calls, leader_state(other)
finish(out, ok=leader_state(other) not in (None, "Z"))
