"""H3 precondition: the keeper's exit watch (waitid WNOWAIT) does not report a command whose leader thread exited
while another thread runs, so the keeper (no subreaper) keeps it unreaped and a timeout reaches _terminate_posix."""
import json, os, signal, subprocess, sys, time
tools, workdir, mode = sys.argv[1:4]
sys.path.insert(0, tools); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, host_execution as he
hb = os.path.join(workdir, f"hb3w-{mode}-{os.getpid()}")
c = subprocess.Popen([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "heart.py"), hb, mode],
                     start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
common.wait_until(lambda: common.beat(hb) is not None, 10)
if mode == "leader-exit":
    common.wait_until(lambda: common.stat_state(c.pid) == "Z", 10)
time.sleep(0.3)
w = he._ExitWatch(c)
out = {"mode": mode, "state": common.stat_state(c.pid), "available": w.available, "polls": [w.poll() for _ in range(5)],
       "popen_poll": c.poll()}
os.kill(c.pid, signal.SIGKILL)
common.wait_until(lambda: w.poll(), 5)
out["after_sigkill_poll"], out["status"], out["rc"] = w.poll(), w.status, c.wait(timeout=5)
print(json.dumps(out))
