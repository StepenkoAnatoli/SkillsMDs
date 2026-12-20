# H5: C8's flow (the keeper is SIGKILLed while the command runs) with os.pidfd_open failing in every Python start.
# usage (as pid 1 of a fresh pid namespace): h5_c8_nopidfd.py VENV_PYTHON WORKDIR
# The watchdog and, through sys.executable, the keeper and the tree all start with VENV_PYTHON, whose start-up shim
# makes os.pidfd_open raise ENOSYS (venv-nopidfd) or changes nothing (venv-neutral).
import json, os, signal, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
sys.path.insert(0, TOOLS)
from test_watchdog_containment import TREE

py, d = sys.argv[1], sys.argv[2]
if os.getpid() != 1:
    print("not pid 1 of a pid namespace"); sys.exit(4)
open(os.path.join(d, "tree.py"), "w").write(TREE)


def alive(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2] != "Z"
    except OSError:
        return False


out_f = open(os.path.join(d, "first.out"), "wb")
wd = subprocess.Popen([py, os.path.join(TOOLS, "host_watchdog.py"), "--task-id", "keeper", "--state",
                       os.path.join(d, "state.json"), "--timeout", "120", "--escalation-out", os.path.join(d, "esc.json"),
                       "--", py, os.path.join(d, "tree.py"), d, "plain"], stdout=out_f, stderr=subprocess.STDOUT)
for _ in range(1500):
    if os.path.exists(os.path.join(d, "grandchild.pid")):
        break
    time.sleep(0.02)
else:
    print("the tree never started"); sys.exit(4)
child, grand = int(open(os.path.join(d, "child.pid")).read()), int(open(os.path.join(d, "grandchild.pid")).read())
keepers = [int(p) for p in os.listdir("/proc") if p.isdigit() and alive(int(p))
           and open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()[1] == str(wd.pid)]
if len(keepers) != 1:
    print("the watchdog should have one child, its keeper:", keepers); sys.exit(4)
os.kill(keepers[0], signal.SIGKILL)                # the keeper dies hard while the command runs
rc = wd.wait(timeout=60)
state = json.load(open(os.path.join(d, "state.json")))
res = {"python": py, "watchdog_rc": rc, "terminal_reason": state.get("terminal_reason"), "keeper": keepers[0],
       "child": child, "grandchild": grand}
time.sleep(10)
res["alive_after_10s"] = {"child": alive(child), "grandchild": alive(grand)}
print(json.dumps(res))
sys.exit(1 if any(res["alive_after_10s"].values()) else 0)
