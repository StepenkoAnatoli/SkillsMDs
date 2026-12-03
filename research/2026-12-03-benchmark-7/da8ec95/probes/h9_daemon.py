# H9: --cleanup-on-exit prints "nothing was left running, verified" while a process the command asked an existing,
# out-of-tree daemon to start is running.
# usage (as pid 1 of a fresh pid namespace): h9_daemon.py MODE
#   daemon  : the command asks the probe's daemon (started before, outside the watchdog) to start `sleep 600`, waits
#             until it has, and exits
#   control : the same command shape, but the command starts the `sleep 600` itself in the background
import json, os, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")

mode = sys.argv[1]
if os.getpid() != 1:
    print("not pid 1 of a pid namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix=f"h9-{mode}-")
fifo, pidfile = os.path.join(d, "requests"), os.path.join(d, "sleep.pid")
os.mkfifo(fifo)
daemon = subprocess.Popen([sys.executable, "-c",
                           "import os, subprocess, sys\n"
                           "fifo, pidfile = sys.argv[1], sys.argv[2]\n"
                           "while True:\n"
                           "    for line in open(fifo):\n"
                           "        p = subprocess.Popen(['sleep', '600'])\n"
                           "        open(pidfile + '.tmp', 'w').write(str(p.pid)); os.replace(pidfile + '.tmp', pidfile)\n",
                           fifo, pidfile])
if mode == "daemon":
    script = f"echo start > {fifo}; while [ ! -s {pidfile} ]; do sleep 0.05; done"
else:
    script = f"sleep 600 > /dev/null 2>&1 & echo $! > {pidfile}.tmp; mv {pidfile}.tmp {pidfile}"
wd = subprocess.run([sys.executable, os.path.join(TOOLS, "host_watchdog.py"), "--task-id", "h9", "--state",
                     os.path.join(d, "state.json"), "--timeout", "60", "--cleanup-on-exit", "--escalation-out",
                     os.path.join(d, "esc.json"), "--", "sh", "-c", script],
                    capture_output=True, text=True, timeout=180)
sleep_pid = int(open(pidfile).read())


def alive(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2] != "Z"
    except OSError:
        return False


time.sleep(1.0)
st = open(f"/proc/{sleep_pid}/stat").read() if os.path.exists(f"/proc/{sleep_pid}/stat") else ""
res = {"mode": mode, "watchdog_rc": wd.returncode,
       "after_exit_lines": [l for l in wd.stderr.splitlines() if "after the command exited" in l],
       "sleep_pid": sleep_pid, "sleep_parent": int(st.rsplit(")", 1)[1].split()[1]) if st else None,
       "daemon_pid": daemon.pid, "sleep_alive_after": alive(sleep_pid)}
print(json.dumps(res))
daemon.kill()
sys.exit(1 if res["sleep_alive_after"] else 0)   # the namespace's end kills the daemon's sleep
