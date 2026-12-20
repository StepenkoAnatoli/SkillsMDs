"""H9: the Linux SIGTERM phase signals only the processes one /proc scan saw; a descendant forked after that scan gets
SIGKILL without ever getting SIGTERM.

Run as pid 1 of a fresh user+PID namespace (run_ns.sh).
argv: MODE
  after  : the wrapper keeper's first _proc_table call after "terminate" takes the real table, writes <d>/scanned,
           waits for <d>/forked, returns that (stale) table. The command waits for <d>/scanned, forks C (SIGTERM handler
           writes <d>/child-term), waits for C to be ready, writes <d>/forked, sleeps.
  before : control: the same keeper and barrier, but the command forks C at its start (before the scan) and writes
           <d>/forked when it sees <d>/scanned.
The keeper logs every _signal_process(pid, start, sig) call to <d>/signals.log.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nslib  # noqa: E402

nslib.require_namespace()
sys.path.insert(0, nslib.REPO_TOOLS)
import host_execution as he  # noqa: E402

mode = sys.argv[1]
d = tempfile.mkdtemp(prefix="h9-")
KEEPER = os.path.join(d, "pausing_keeper.py")
with open(KEEPER, "w") as f:
    f.write(f"""import os, sys, time
sys.path.insert(0, {nslib.REPO_TOOLS!r})
import host_execution as he
D = {d!r}
state = {{"terminating": False, "paused": False}}
real_table, real_term, real_sig = he._proc_table, he._terminate_posix, he._signal_process
def table():
    t = real_table()
    if state["terminating"] and not state["paused"]:
        state["paused"] = True
        open(os.path.join(D, "scanned"), "w").write(" ".join(map(str, sorted(t))))
        end = time.monotonic() + 10
        while not os.path.exists(os.path.join(D, "forked")) and time.monotonic() < end:
            time.sleep(0.005)
        open(os.path.join(D, "resumed"), "w").write("forked seen" if os.path.exists(os.path.join(D, "forked")) else "timeout")
    return t
def terminate(proc, grace_s):
    state["terminating"] = True
    return real_term(proc, grace_s)
def sig(pid, start, s):
    with open(os.path.join(D, "signals.log"), "a") as f:
        f.write(f"{{time.monotonic():.4f}} {{pid}} {{int(s)}}\\n")
    return real_sig(pid, start, s)
he._proc_table, he._terminate_posix, he._signal_process = table, terminate, sig
import host_keeper
sys.exit(host_keeper.main(sys.argv[1:]))
""")
CMD = f"""import os, signal, sys, time
D = {d!r}
def child():
    def on_term(signum, frame):
        open(os.path.join(D, "child-term"), "w").write("SIGTERM")
        os._exit(0)
    signal.signal(signal.SIGTERM, on_term)
    open(os.path.join(D, "child-ready"), "w").write(str(os.getpid()))
    while True:
        time.sleep(60)
def fork_child():
    pid = os.fork()
    if pid == 0:
        try:
            child()
        finally:
            os._exit(0)
    end = time.monotonic() + 10
    while not os.path.exists(os.path.join(D, "child-ready")) and time.monotonic() < end:
        time.sleep(0.002)
    open(os.path.join(D, "child.pid"), "w").write(str(pid))
mode = {mode!r}
open(os.path.join(D, "command.pid"), "w").write(str(os.getpid()))
if mode == "before":
    fork_child()
end = time.monotonic() + 20
while not os.path.exists(os.path.join(D, "scanned")) and time.monotonic() < end:
    time.sleep(0.002)
if mode == "after":
    fork_child()
open(os.path.join(D, "forked"), "w").write("1")
while True:
    time.sleep(60)
"""
he.KEEPER = KEEPER
out = {"mode": mode}
try:
    r = he.run([sys.executable, "-c", CMD], 1.0, grace_s=1.0)
    out["result"] = {"timed_out": r.timed_out, "cleanup": r.cleanup, "detail": r.cleanup_detail, "returncode": r.returncode}
except BaseException as e:  # noqa: BLE001
    out["result"] = f"{type(e).__name__}: {e}"


def read(name):
    p = os.path.join(d, name)
    return open(p).read().strip() if os.path.exists(p) else None


child = read("child.pid")
out["command_pid"], out["child_pid"] = read("command.pid"), child
out["scanned_pids"] = read("scanned")
out["child_in_scan"] = bool(child) and child in (read("scanned") or "").split()
out["resumed"] = read("resumed")
out["child_term_file"] = read("child-term")
log = [line.split() for line in (read("signals.log") or "").splitlines()]
out["signals_to_child"] = [int(s) for _, p, s in log if p == child]
out["signals_to_command"] = [int(s) for _, p, s in log if p == out["command_pid"]]
out["child_alive_after"] = bool(child) and os.path.exists(f"/proc/{child}") and \
    open(f"/proc/{child}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"
nslib.dump(out)
