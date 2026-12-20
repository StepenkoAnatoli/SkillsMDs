"""H1 kernel-side check, run ONLY as pid 1 of a disposable pid namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h1_direct.py DIR
A zleader whose main thread exited: can waitpid reap it, and does a signal through its pidfd end it?"""
import json, os, signal, subprocess, sys, time

d = sys.argv[1]
assert os.getpid() == 1
os.makedirs(d, exist_ok=True)
for n in os.listdir(d):
    os.unlink(os.path.join(d, n))
here = os.path.dirname(os.path.abspath(__file__))
p = subprocess.Popen([sys.executable, os.path.join(here, "zleader.py"), d, "exit-main"])


def state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2]
    except OSError:
        return None


def hb():
    try:
        return int(open(os.path.join(d, "heartbeat")).read())
    except (OSError, ValueError):
        return None


end = time.monotonic() + 5
while time.monotonic() < end and not (hb() and state(p.pid) == "Z"):
    time.sleep(0.02)
out = {"state": state(p.pid), "tasks": os.listdir(f"/proc/{p.pid}/task")}
out["waitpid_WNOHANG"] = os.waitpid(p.pid, os.WNOHANG)  # (0, 0): not reapable while a thread lives
h1 = hb(); time.sleep(0.4); out["advancing_before"] = hb() > h1
fd = os.pidfd_open(p.pid)
signal.pidfd_send_signal(fd, signal.SIGTERM)
pid, status = os.waitpid(p.pid, 0)  # blocks until the whole thread group has ended
out["reaped"] = [pid, os.waitstatus_to_exitcode(status)]
h1 = hb(); time.sleep(0.4); out["advancing_after"] = hb() > h1
print(json.dumps(out))
