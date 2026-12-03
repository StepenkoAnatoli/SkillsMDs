"""H1: a timed-out command whose main thread exited while a worker thread runs is not ended by the timeout cleanup.
usage: h1_timeout.py zleader|mthread   (HE_TOOLS=<base>/tools for the base-code control)
Exit 0: the command is not running after the run returned (correct). Exit 1: it still runs (H1 observed)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import he, tmpdir, wait_file, running_threads, leader_state, finish, cmd, TOOLS
mode = sys.argv[1]
d = tmpdir(); pidfile = os.path.join(d, "cmd.pid")
t0 = time.monotonic()
r = he.run(cmd(f"{mode}.py", pidfile), 2.0, grace_s=0.5)
out = {"probe": "H1", "mode": mode, "tools": TOOLS, "pid_ns_init": os.getpid() == 1, "proc_ours":
       getattr(he, "_proc_is_ours", lambda: None)(), "seconds": round(time.monotonic() - t0, 2),
       "timed_out": r.timed_out, "cleanup": r.cleanup, "detail": r.cleanup_detail, "returncode": r.returncode}
pid = wait_file(pidfile, 1)
time.sleep(1.0)  # well after the run returned
out["command_pid"], out["leader_state"], out["running_threads_after"] = pid, leader_state(pid), running_threads(pid)
finish(out, ok=not out["running_threads_after"])
