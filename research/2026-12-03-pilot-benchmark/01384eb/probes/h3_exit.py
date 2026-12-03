"""H3: cleanup_on_exit after a normal exit must end the background child the command left running.
usage: h3_exit.py zleader|mthread [setsid]
The command starts MODE.py detached from its output pipes (in its own group, or with setsid), waits for its pid file,
then exits 0. Exit 0: the background child is dead after the run (correct). Exit 1: it runs on (H3 observed)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import he, tmpdir, wait_file, running_threads, leader_state, finish, cmd
mode, setsid = sys.argv[1], len(sys.argv) > 2 and sys.argv[2] == "setsid"
d = tmpdir(); pidfile = os.path.join(d, "bg.pid")
code = ("import os, subprocess, sys, time\n"
        "subprocess.Popen(sys.argv[1:], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,\n"
        f"                 stderr=subprocess.DEVNULL, start_new_session={setsid})\n"
        "while not os.path.exists(sys.argv[-1]):\n"
        "    time.sleep(0.02)\n"
        "time.sleep(0.3)\n"
        "print('left one running')\n")
t0 = time.monotonic()
r = he.run([sys.executable, "-c", code, *cmd(f"{mode}.py", pidfile)], 30, grace_s=0.5, cleanup_on_exit=True)
out = {"probe": "H3", "mode": mode, "setsid": setsid, "seconds": round(time.monotonic() - t0, 2), "returncode":
       r.returncode, "timed_out": r.timed_out, "exit_cleanup": r.exit_cleanup, "exit_cleanup_detail":
       r.exit_cleanup_detail, "summary": r.exit_cleanup_summary() if r.exit_cleanup else ""}
pid = wait_file(pidfile, 1)
time.sleep(1.0)
out["bg_pid"], out["leader_state_after"], out["running_threads_after"] = pid, leader_state(pid), running_threads(pid)
finish(out, ok=not out["running_threads_after"])
