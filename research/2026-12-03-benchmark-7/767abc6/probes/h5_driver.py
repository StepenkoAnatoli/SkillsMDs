"""H5 driver (the author's counterexample: the race's scan state is SIMULATED by a doctored table).
Run ONLY as pid 1 of a disposable pid namespace with its own /proc:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h5_driver.py TOOLS DIR MODE
This process is the keeper: a reaped command, and an orphan P (its child, default SIGTERM) whose child L handles
SIGTERM by sleeping 0.5 s and then writing L.clean. MODE "doctored": he._proc_table's 2nd call (the first none_left
poll after the SIGTERM sweep) returns the real table with P's row removed and L's ppid set to P. MODE "control": the
real table every time. Then he._terminate_posix(proc, 2.0)."""
import json
import os
import signal
import subprocess
import sys
import time

TOOLS, d, mode = sys.argv[1:4]
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

assert os.getpid() == 1
os.makedirs(d, exist_ok=True)
for n in os.listdir(d):
    os.unlink(os.path.join(d, n))

P_CODE = r'''
import os, subprocess, sys, time
d = sys.argv[1]
L_CODE = """
import os, signal, sys, time
d = sys.argv[1]
def on_term(s, f):
    open(os.path.join(d, "L.term"), "w").write(repr(time.time()))
    time.sleep(0.5)
    open(os.path.join(d, "L.clean"), "w").write(repr(time.time()))
    os._exit(0)
signal.signal(signal.SIGTERM, on_term)
open(os.path.join(d, "L.pid"), "w").write(str(os.getpid()))
while True:
    time.sleep(60)
"""
subprocess.Popen([sys.executable, "-c", L_CODE, d])
while True:
    time.sleep(60)
'''

sends = []
real_pss = signal.pidfd_send_signal


def fd_pid(fd):
    for line in open(f"/proc/self/fdinfo/{fd}"):
        if line.startswith("Pid:"):
            return int(line.split()[1])


def pss(fd, sig, *a, **k):
    if int(sig) != 0:
        sends.append({"pid": fd_pid(fd), "sig": int(sig), "t": time.time()})
    return real_pss(fd, sig, *a, **k)


signal.pidfd_send_signal = pss


def wait_file(name):
    path = os.path.join(d, name)
    end = time.monotonic() + 10
    while time.monotonic() < end:
        try:
            t = open(path).read().strip()
            if t:
                return int(t)
        except (OSError, ValueError):
            pass
        time.sleep(0.01)


out = {"mode": mode, "subreaper": he._become_subreaper()}
cmd = subprocess.Popen(["true"], start_new_session=True)
cmd.wait()
P = subprocess.Popen([sys.executable, "-c", P_CODE, d])
L = wait_file("L.pid")
out["P"], out["L"] = P.pid, L
real_table = he._proc_table
calls = []


def table():
    calls.append(1)
    t = real_table()
    if mode == "doctored" and len(calls) == 2:
        out["real_rows_at_call_2"] = {"P": t.get(P.pid), "L": t.get(L)}
        t.pop(P.pid, None)
        if L in t:
            t[L] = (t[L][0], P.pid, t[L][2])
    return t


he._proc_table = table
t0 = time.time()
out["cleanup"] = list(he._terminate_posix(cmd, 2.0))
out["elapsed"] = round(time.time() - t0, 3)
he._proc_table = real_table
who = {P.pid: "P", L: "L"}
out["sends"] = [[who.get(s["pid"], s["pid"]), s["sig"], round(s["t"] - t0, 3)] for s in sends]
for name in ("L.term", "L.clean"):
    try:
        out[name] = round(float(open(os.path.join(d, name)).read()) - t0, 3)
    except (OSError, ValueError):
        out[name] = None
out["table_calls"] = len(calls)
print(json.dumps(out))
