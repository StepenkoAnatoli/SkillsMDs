"""H8: on an ABI whose struct sigaction is not in SIGACTION_ABIS, _children_auto_reaped() answers yes, so the keeper's
command (_Child) is never held, even though the keeper set its own SIGCHLD handler before starting it; without a
subreaper, the timeout cleanup and the death sweep then signal nothing.

usage (PID 1 of a disposable pid namespace runs the keeper stand-in as its child):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h8_probe.py MACHINE
MACHINE: mips    platform.machine() made to return "mips" and he._SIGACTION reset (as R12b simulates it)
         native  platform.machine() left alone (x86_64 here): control, same steps
The stand-in sets a SIGCHLD handler (as host_keeper does), sets he._subreaper = False, starts
he._Child(["sleep", "30"], start_new_session=True), runs he._terminate_posix(proc, 0.5), then host_keeper._kill_all(proc),
recording every killpg/kill (passed through: only its own child's group, inside this namespace).
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
machine = sys.argv[1]
if os.getpid() == 1:
    sys.exit(subprocess.run([sys.executable, "-I", os.path.abspath(__file__), machine]).returncode)
sys.path.insert(0, TOOLS)
import signal  # noqa: E402
import platform  # noqa: E402
import host_execution as he  # noqa: E402
import host_keeper  # noqa: E402

calls = []
real_killpg, real_kill = he.os.killpg, he.os.kill
def killpg(pgid, sig):
    calls.append(["killpg", pgid, int(sig)]); return real_killpg(pgid, sig)
def kill(pid, sig):
    calls.append(["kill", pid, int(sig)]); return real_kill(pid, sig)
he.os.killpg, he.os.kill = killpg, kill

signal.signal(signal.SIGCHLD, lambda s, f: None)  # as the keeper does before it starts the command
if machine == "mips":
    platform.machine = lambda: "mips"
he._SIGACTION = None
he._subreaper = False
out = {"machine": platform.machine(), "sigaction_abi_loaded": bool(he._sigaction()),
       "auto_reaped_answer": he._children_auto_reaped(), "sigchld_handler_is_python": callable(signal.getsignal(signal.SIGCHLD))}
proc = he._Child(["sleep", "30"], start_new_session=True)
out["held"] = proc.held
def alive(pid):
    try:
        st = open(f"/proc/{pid}/stat").read(); return st[st.rindex(")") + 2] != "Z"
    except OSError:
        return False
out["terminate"] = list(he._terminate_posix(proc, 0.5))
time.sleep(0.2)
out["alive_after_terminate"] = alive(proc.pid)
host_keeper._kill_all(proc)
time.sleep(0.2)
out["alive_after_kill_all"] = alive(proc.pid)
out["nonzero_signals"] = [c for c in calls if c[2]]
out["probes"] = [c for c in calls if not c[2]]
print(json.dumps(out), flush=True)
if proc.poll() is None:
    proc.kill()
proc.wait()
