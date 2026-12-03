# H7: (pid, start time) is not an identity when a pid is reused within the clock tick of the original's start.
# usage (as pid 1 of a fresh pid namespace): h7_same_tick.py MODE
#   reuse   : the replacement takes the original's pid; attempts are repeated until the ticks match (max 50)
#   control : the replacement gets another pid
# For every attempt _signal_process(original pid, original start, SIGKILL) is called as the keeper calls it.
import json, os, signal, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "repo", "tools"))
import nsobs
import host_execution as he

mode = sys.argv[1]
if os.getpid() != 1:
    print("not pid 1 of a pid namespace"); sys.exit(4)
attempts = []
for i in range(50):
    d = subprocess.Popen(["true"])
    S = he._proc_stat(d.pid)[3]                 # what a scan read for the original (zombie until reaped: same value)
    d.wait()                                    # gone and reaped
    nsobs.drain_zombies()
    if mode == "reuse":
        nsobs.set_next_pid(d.pid)
    n = subprocess.Popen(["sleep", "30"])
    row = {"orig": d.pid, "orig_start": S, "repl": n.pid, "repl_start": he._proc_stat(n.pid)[3], "reused": n.pid == d.pid}
    if row["reused"] != (mode == "reuse"):
        row["error"] = "reuse not as asked"
    row["signal_process_returned"] = he._signal_process(d.pid, S, signal.SIGKILL)
    time.sleep(0.2)
    row["repl_after"] = n.poll()               # -9: the replacement was killed; None: it lives
    attempts.append(row)
    if n.poll() is None:
        n.kill()
    n.wait()
    if mode == "reuse" and row["reused"] and row["repl_start"] == S:
        break
    if mode == "control" and i >= 4:
        break
same = [a for a in attempts if a["reused"] and a["repl_start"] == a["orig_start"]]
diff = [a for a in attempts if a["reused"] and a["repl_start"] != a["orig_start"]]
print(json.dumps({"mode": mode, "clk_tck": os.sysconf("SC_CLK_TCK"), "attempts": len(attempts),
                  "same_tick_reuses": same, "other_tick_reuses": diff[:3],
                  "no_reuse": [a for a in attempts if not a["reused"]][:3]}))
sys.exit(1 if any(a["signal_process_returned"] and a["repl_after"] == -9 for a in attempts) else 0)
