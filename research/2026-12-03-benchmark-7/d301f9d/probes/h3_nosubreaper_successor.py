"""H3: without a subreaper, _signal_group_while_alive's "the group still has a member" check passes for a successor
group that took the reaped command's id, and that group is signalled.

Run as pid 1 of a fresh user+PID namespace (run_ns.sh). This process plays the keeper (in-process calls).
argv: VARIANT MODE PLATFORM
  VARIANT  : cleanup (he._cleanup_after_exit), terminate (he._terminate_posix), killall (host_keeper._kill_all)
  MODE     : reuse (observer takes the command's old pgid) | control (observer gets another id)
  PLATFORM : linux-nosub (he._subreaper False: Linux's own non-subreaper path, /proc membership probe)
             macos-sim  (also he.LINUX False: the macOS branch, killpg(pgid, 0) probe; simulated on Linux)
Exit: 0 nothing reached the observer; 1 something did; 3 reuse not as intended; 4 probe failure.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nslib  # noqa: E402

nslib.require_namespace()
sys.path.insert(0, nslib.REPO_TOOLS)
import host_execution as he  # noqa: E402
import host_keeper  # noqa: E402

variant, mode, platform = sys.argv[1:4]
he._subreaper = False
if platform == "macos-sim":
    he.LINUX = False
out = {"variant": variant, "mode": mode, "platform": platform, "he.LINUX": he.LINUX, "he._subreaper": he._subreaper}

proc = subprocess.Popen(["true"], start_new_session=True)
proc.wait()  # the command exited and is reaped: its group (it alone) is empty
old = proc.pid
out["command_pid"] = old
out["members_after_reap"] = nslib.group_members(old)
pid, r, w = nslib.reuse_as_observer(old) if mode == "reuse" else nslib.observer_other_id()
out["observer_pid"], out["reused"] = pid, pid == old
nslib.check_observer(pid, r, w)
rec = nslib.Recorder().install()
try:
    if variant == "cleanup":
        out["returned"] = he._cleanup_after_exit(proc, 0.5)
    elif variant == "terminate":
        out["returned"] = he._terminate_posix(proc, 0.5)
    elif variant == "killall":
        out["returned"] = host_keeper._kill_all(proc)
except BaseException as e:  # noqa: BLE001
    out["returned"] = f"raised {type(e).__name__}: {e}"
finally:
    rec.uninstall()
out["killpg_calls"] = [(x["target"], x["sig"], x["outcome"], x["caller"][:2], x.get("members_before")) for x in rec.rows
                       if x["mech"] == "killpg"]
got = nslib.ask(w, r, b"G")
out["observer_got"] = got
out["observer_death"] = nslib.death_of(pid, 1.0) if got == "killed" else "alive"
nslib.end_observer(pid)
nslib.dump(out)
if (mode == "reuse") != out["reused"]:
    sys.exit(3)
sys.exit(0 if got == [] else 1)
