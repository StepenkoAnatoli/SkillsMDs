"""H2: the supervisor dies (SIGKILL) while the command runs; the keeper's _kill_all must leave no command running.
usage: h2_death.py zleader|mthread  (HE_TOOLS=<base>/tools for the base-code control)
Exit 0: the command is dead once the keeper has exited (correct). Exit 1: it still runs (H2 observed)."""
import os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import tmpdir, wait_file, running_threads, leader_state, finish, cmd, TOOLS, reap_all
mode = sys.argv[1]
d = tmpdir(); pidfile = os.path.join(d, "cmd.pid")
sup_code = ("import sys; sys.path.insert(0, sys.argv[1]); import host_execution as he; "
            "he.run(sys.argv[2:], 120, grace_s=0.5)")
sup = subprocess.Popen([sys.executable, "-I", "-c", sup_code, TOOLS, *cmd(f"{mode}.py", pidfile)])
pid = wait_file(pidfile); time.sleep(0.3)
keepers = open(f"/proc/{sup.pid}/task/{sup.pid}/children").read().split()
out = {"probe": "H2", "mode": mode, "tools": TOOLS, "supervisor": sup.pid, "keepers": keepers, "command_pid": pid,
       "leader_state_before": leader_state(pid)}
assert len(keepers) == 1, keepers
keeper = int(keepers[0])
os.kill(sup.pid, signal.SIGKILL); sup.wait()           # the supervisor dies; it is this probe's child
t0 = time.monotonic()
while time.monotonic() - t0 < 15:                      # the keeper's sweep takes at most 5 s, then it exits
    reap_all()                                         # PID 1 adopts the keeper once the supervisor is gone
    if leader_state(keeper) in (None, "Z"):
        break
    time.sleep(0.05)
out["keeper_exited_after_s"] = round(time.monotonic() - t0, 2)
out["keeper_state"] = leader_state(keeper)
time.sleep(0.5)
out["leader_state_after"], out["running_threads_after"] = leader_state(pid), running_threads(pid)
finish(out, ok=not out["running_threads_after"])
