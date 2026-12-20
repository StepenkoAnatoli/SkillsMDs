# H1: _signal_group_while_alive / _group_alive (no subreaper) signals a group that took the reaped command's id.
# usage (as pid 1 of a fresh pid namespace): h1_group_reuse.py MODE VARIANT BRANCH
#   MODE    reuse | control      (control: the observer gets another id)
#   VARIANT cleanup | terminate | kill_all
#   BRANCH  linux | mac          (mac: he.LINUX patched False, so _group_alive takes the killpg(pgid, 0) branch)
# Exit 0: nothing reached the observer. 1: something did. 3: the case was not set up. 4: the probe failed.
import json, os, signal, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "repo", "tools"))
import nsobs
import host_execution as he
import host_keeper

mode, variant, branch = sys.argv[1:4]
if os.getpid() != 1:
    print("not pid 1 of a pid namespace"); sys.exit(4)
assert he._subreaper is False  # the keeper without a subreaper (macOS; Linux where prctl failed)
if branch == "mac":
    he.LINUX = False

proc = subprocess.Popen(["sleep", "0.2"], start_new_session=True)  # the command: leads its own session and group
old = proc.pid
proc.wait()                       # reaped by the keeper (here: this process)
nsobs.drain_zombies()             # the group is empty: no member, no zombie
if mode == "reuse":
    nsobs.set_next_pid(old)
new, r, w = nsobs.leader(observe=True)
own = os.pidfd_open(new)
setup = {"command_pid": old, "observer_pid": new, "reused": new == old,
         "observer_pgrp": os.getpgid(new)}
if (new == old) != (mode == "reuse"):
    print(json.dumps({"setup": setup, "error": "reuse not as asked"})); sys.exit(3)
nsobs.check_observer(own, r, w)

calls = []
real_killpg = os.killpg
def killpg(pgid, sig):            # he.os.killpg is os.killpg: the name the module calls
    row = {"pgid": pgid, "sig": int(sig)}
    calls.append(row)
    try:
        real_killpg(pgid, sig)
        row["outcome"] = "returned"
    except OSError as e:
        row["outcome"] = type(e).__name__
        raise
    finally:
        if int(sig) not in (0, signal.SIGKILL):
            row["observer_pending_after"] = nsobs.ask(w, r, b"G")
he.os.killpg = killpg

if variant == "cleanup":
    result = list(he._cleanup_after_exit(proc, 1.0))
elif variant == "terminate":
    result = list(he._terminate_posix(proc, 1.0))
else:
    result = host_keeper._kill_all(proc)
he.os.killpg = real_killpg
final = nsobs.ask(w, r, b"G")
out = {"mode": mode, "variant": variant, "branch": branch, "setup": setup, "result": result,
       "killpg_calls": calls, "observer_after": final}
print(json.dumps(out))
try:
    os.kill(new, signal.SIGKILL); os.waitpid(new, 0)
except (ProcessLookupError, ChildProcessError):
    pass
sys.exit(0 if final == [] else 1)
