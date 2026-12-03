"""Shared pieces of the contract probes. Every probe runs as pid 1 of a fresh user+PID namespace
(unshare --user --map-root-user --pid --fork --mount-proc), so every process it can signal is its own."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(WORK, "repo", "tools")
sys.path.insert(0, TOOLS)
PY = sys.executable

# The unrelated process R: forked by a helper H (so H, not the code under test, reaps it and records how it ended).
# R leads its own process group, records each SIGTERM it receives (and survives it), and exits 0 only on r.stop.
HELPER = r'''
import os, signal, sys, time
d = sys.argv[1]
sys.stdin.readline()                                   # the harness says when to fork (after setting ns_last_pid)
pid = os.fork()
if pid == 0:
    os.setpgid(0, 0)
    def term(signum, frame):
        with open(os.path.join(d, "r.signals"), "a") as f:
            f.write(f"{signum}\n")
    signal.signal(signal.SIGTERM, term)
    open(os.path.join(d, "r.ready"), "w").close()
    for _ in range(1200):
        if os.path.exists(os.path.join(d, "r.stop")):
            os._exit(0)
        time.sleep(0.05)
    os._exit(0)
try:
    os.setpgid(pid, pid)
except OSError:
    pass
sys.stdout.write(f"{pid}\n"); sys.stdout.flush()
_, status = os.waitpid(pid, 0)
with open(os.path.join(d, "r.status.tmp"), "w") as f:
    f.write(str(os.waitstatus_to_exitcode(status)))
os.replace(os.path.join(d, "r.status.tmp"), os.path.join(d, "r.status"))
'''

# The leftover B: started by the command; optionally leaves the group (setsid); holds the inherited stdout/stderr
# until d/release exists, then points them at /dev/null and keeps running until killed (60 s at most).
LEFTOVER = r'''
import os, signal, sys, time
d, ignore_term = sys.argv[1], sys.argv[2] == "ignore-term"
if ignore_term:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
open(os.path.join(d, "b.pid.tmp"), "w").write(str(os.getpid()))
os.replace(os.path.join(d, "b.pid.tmp"), os.path.join(d, "b.pid"))
for _ in range(3000):
    if os.path.exists(os.path.join(d, "release")):
        break
    time.sleep(0.02)
n = os.open(os.devnull, os.O_RDWR)
for fd in (0, 1, 2):
    os.dup2(n, fd)
open(os.path.join(d, "b.released"), "w").close()
for _ in range(600):
    time.sleep(0.1)
'''

# The command C: records its pid, starts B (in a new session when asked), waits until B has started, prints, exits.
COMMAND = r'''
import os, subprocess, sys, time
d, setsid, ignore_term, linger = sys.argv[1], sys.argv[2] == "setsid", sys.argv[3], float(sys.argv[4])
open(os.path.join(d, "cmd.pid.tmp"), "w").write(str(os.getpid()))
os.replace(os.path.join(d, "cmd.pid.tmp"), os.path.join(d, "cmd.pid"))
if sys.argv[5] != "none":
    subprocess.Popen([sys.executable, "-c", open(sys.argv[5]).read(), d, ignore_term], start_new_session=setsid)
    while not os.path.exists(os.path.join(d, "b.pid")):
        time.sleep(0.02)
time.sleep(linger)
print("cmd done", flush=True)
sys.exit(0)
'''


def write_scripts(d: str) -> str:
    path = os.path.join(d, "leftover.py")
    with open(path, "w") as f:
        f.write(LEFTOVER)
    return path


def wait_path(path: str, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if os.path.exists(path):
            return True
        time.sleep(0.01)
    return os.path.exists(path)


def read_int(path: str):
    try:
        return int(open(path).read().strip())
    except (OSError, ValueError):
        return None


def state(pid) -> str:
    """'gone', or the /proc state letter (Z for a zombie)."""
    if pid is None:
        return "unknown"
    try:
        stat = open(f"/proc/{pid}/stat").read()
        return stat[stat.rindex(")") + 2:].split()[0]
    except OSError:
        return "gone"


def wait_reaped(pid: int, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if state(pid) == "gone":
            return True
        time.sleep(0.005)
    return state(pid) == "gone"


class Replacement:
    """H, a helper that forks R on demand; R's pid can be chosen with ns_last_pid."""

    def __init__(self, d: str):
        self.d = d
        self.helper = subprocess.Popen([PY, "-I", "-c", HELPER, d], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       text=True)
        self.pid = None

    def fork(self, reuse: int | None) -> int:
        if reuse is not None:
            with open("/proc/sys/kernel/ns_last_pid", "w") as f:
                f.write(str(reuse - 1))
        self.helper.stdin.write("go\n")
        self.helper.stdin.flush()
        self.pid = int(self.helper.stdout.readline())
        if not wait_path(os.path.join(self.d, "r.ready"), 10):
            raise RuntimeError("R never became ready")
        return self.pid

    def outcome(self, settle: float = 1.0) -> dict:
        """How R fared, read before the harness stops it: its signals and whether it was killed."""
        wait_path(os.path.join(self.d, "r.status"), settle)
        sigs = open(os.path.join(self.d, "r.signals")).read().split() if os.path.exists(
            os.path.join(self.d, "r.signals")) else []
        return {"r_pid": self.pid, "r_pgid_is_pid": True, "r_sigterm_received": [int(s) for s in sigs],
                "r_exit": read_int(os.path.join(self.d, "r.status")), "r_alive": state(self.pid) not in ("gone", "Z")}

    def stop(self) -> None:
        open(os.path.join(self.d, "r.stop"), "w").close()
        try:
            self.helper.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.helper.kill()


def kill_own(pid) -> None:
    """SIGKILL a process this probe started, inside its own PID namespace."""
    if pid is not None and state(pid) not in ("gone", "Z"):
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def emit(record: dict) -> None:
    print("RESULT " + json.dumps(record, sort_keys=True), flush=True)
