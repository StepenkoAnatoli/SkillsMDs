"""H7 driver: the macOS keeper path SIMULATED on Linux. Run ONLY as pid 1 of a disposable pid namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h7_driver.py TOOLS DIR VARIANT MODE
The keeper is the real host_keeper.main in a wrapper that, in the keeper process only: makes he._become_subreaper
return False; deletes os.pidfd_open (macOS has none); MODE "esrch": replaces he._ExitWatch with one that reports
available=True, exited=True, status=None from the start (the state the kqueue ESRCH branch produces); MODE "control":
keeps the real _ExitWatch (waitid WNOWAIT on Linux). It logs Popen.wait calls and the cleanup functions.
VARIANT "timeout": he.run(sh -c 'echo $$ > cmd.pid; exec sleep 20', 3.0, grace_s=1.0) in this process.
VARIANT "supkill": the same run in a child supervisor, SIGKILLed 1 s after the command started.
"""
import json
import os
import signal
import subprocess
import sys
import time

TOOLS, d, variant, mode = sys.argv[1:5]
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

assert os.getpid() == 1
os.makedirs(d, exist_ok=True)
for n in os.listdir(d):
    os.unlink(os.path.join(d, n))
EVENTS = os.path.join(d, "events.jsonl")
fake = os.path.join(d, "mac_keeper.py")
with open(fake, "w") as f:
    f.write(f"TOOLS, EVENTS, MODE = {TOOLS!r}, {EVENTS!r}, {mode!r}\n" + r'''
import json, os, subprocess, sys, time
sys.path.insert(0, TOOLS)
import host_execution as he
def ev(name, **kw):
    with open(EVENTS, "a") as f:
        f.write(json.dumps({"event": name, "t": time.time(), **kw}) + "\n")
he._become_subreaper = lambda: False
if hasattr(os, "pidfd_open"):
    del os.pidfd_open
if MODE == "esrch":
    class Watch:
        def __init__(self, proc):
            self.proc, self.available, self.exited, self.lost, self.status = proc, True, True, False, None
        def poll(self):
            return True
        def close(self):
            pass
    he._ExitWatch = Watch
real_wait = subprocess.Popen.wait
def wait(self, timeout=None):
    ev("Popen.wait start", pid=self.pid, timeout=timeout)
    r = real_wait(self, timeout)
    ev("Popen.wait end", pid=self.pid, rc=r)
    return r
subprocess.Popen.wait = wait
import host_keeper
for mod, name in ((host_keeper, "_kill_all"), (he, "_terminate_posix"), (he, "_cleanup_after_exit")):
    def make(real, name):
        def call(*a, **k):
            ev(name + " start")
            r = real(*a, **k)
            ev(name + " end", result=repr(r)[:300])
            return r
        return call
    setattr(mod, name, make(getattr(mod, name), name))
ev("keeper start", pid=os.getpid(), pidfd_open=hasattr(os, "pidfd_open"))
sys.exit(host_keeper.main(sys.argv[1:]))
''')
CMD = ["sh", "-c", f"echo $$ > {d}/cmd.pid; exec sleep 20"]


def alive(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2] != "Z"
    except OSError:
        return False


def wait_file(name, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            t = open(os.path.join(d, name)).read().strip()
            if t:
                return int(t)
        except (OSError, ValueError):
            pass
        time.sleep(0.02)


out = {"variant": variant, "mode": mode}
t0 = time.time()
if variant == "timeout":
    he.KEEPER = fake
    r = he.run(CMD, 3.0, grace_s=1.0)
    out["run_s"] = round(time.time() - t0, 2)
    out["result"] = {"returncode": r.returncode, "timed_out": r.timed_out, "cleanup": r.cleanup,
                     "cleanup_detail": r.cleanup_detail}
    cmd = wait_file("cmd.pid", 1)
    out["cmd_pid"], out["command_alive_after_run"] = cmd, alive(cmd) if cmd else None
else:
    sup = subprocess.Popen([sys.executable, "-I", "-c",
                            "import sys; sys.path.insert(0, sys.argv[1]); import host_execution as he; "
                            "he.KEEPER = sys.argv[2]; he.run(sys.argv[3:], 60.0, grace_s=1.0)",
                            TOOLS, fake, *CMD])
    cmd = wait_file("cmd.pid")
    time.sleep(1.0)
    out["cmd_pid"], out["supervisor_pid"] = cmd, sup.pid
    out["killed_supervisor_at"] = round(time.time() - t0, 2)
    os.kill(sup.pid, signal.SIGKILL)  # the probe's own child, in this namespace
    sup.wait()
    time.sleep(5.0)
    out["command_alive_5s_after_supervisor_killed"] = alive(cmd)
out["events"] = [{**e, "t": round(e["t"] - t0, 2)} for e in
                 (json.loads(line) for line in open(EVENTS))] if os.path.exists(EVENTS) else []
print(json.dumps(out))
