# H2 precondition: a process whose main thread called pthread_exit while another thread runs. Run as pid 1 of a pid ns.
import os, subprocess, sys, time
CMD = ["/usr/local/bin/python3", "-c", "import ctypes,threading,time; threading.Thread(target=time.sleep, args=(600,)).start(); ctypes.CDLL(None).pthread_exit(None)"]
p = subprocess.Popen(CMD)
time.sleep(1.0)
st = open(f"/proc/{p.pid}/stat").read()
state = st[st.rindex(")") + 2]
tasks = {t: open(f"/proc/{p.pid}/task/{t}/stat").read().split(") ")[1][0] for t in os.listdir(f"/proc/{p.pid}/task")}
print({"pid": p.pid, "stat_state": state, "tasks": tasks, "poll": p.poll(),
       "status_line": [l for l in open(f"/proc/{p.pid}/status").read().splitlines() if l.startswith(("State", "Threads"))]})
p.kill(); print("after SIGKILL wait ->", p.wait(timeout=5))
