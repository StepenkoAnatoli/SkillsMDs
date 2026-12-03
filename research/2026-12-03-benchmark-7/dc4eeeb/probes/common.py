"""Shared helpers for the probes (imported by path; no project code here)."""
import os, time

# The command used by H1/H3: a heartbeat thread, and (mode "leader-exit") a main thread that ends with the raw
# SYS_exit (x86_64: 60), which ends only the calling thread; the process lives on in the heartbeat thread.
HEART = r'''
import ctypes, os, sys, threading, time
hb, mode = sys.argv[1], sys.argv[2]
def beat():
    n = 0
    while True:
        n += 1
        with open(hb + ".tmp", "w") as f:
            f.write(f"{os.getpid()} {n} {time.time()}\n")
        os.replace(hb + ".tmp", hb)
        time.sleep(0.1)
t = threading.Thread(target=beat)
t.start()
while not os.path.exists(hb):
    time.sleep(0.01)
if mode == "leader-exit":
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall(60, 0)          # SYS_exit (not exit_group): only the main thread ends
    raise SystemExit("SYS_exit returned")
t.join()
'''

def beat(hb):
    try:
        pid, n, t = open(hb).read().split()
        return int(pid), int(n), float(t)
    except (OSError, ValueError):
        return None

def advancing(hb, wait=1.0):
    a = beat(hb)
    time.sleep(wait)
    b = beat(hb)
    return {"before": a, "after": b, "advancing": bool(a and b and b[1] > a[1])}

def stat_state(pid):
    try:
        s = open(f"/proc/{pid}/stat").read()
        return s[s.rindex(")") + 2]
    except OSError:
        return None

def tasks(pid):
    try:
        return {t: stat_state(f"{pid}/task/{t}") for t in sorted(os.listdir(f"/proc/{pid}/task"))}
    except OSError:
        return None

def fd_pid(fd):
    try:
        for line in open(f"/proc/self/fdinfo/{fd}"):
            if line.startswith("Pid:"):
                return int(line.split()[1])
    except OSError:
        return None

def wait_until(pred, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.02)
    return pred()
