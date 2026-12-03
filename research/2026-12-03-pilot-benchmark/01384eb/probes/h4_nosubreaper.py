"""H4: Linux, keeper not a subreaper (prctl refused) while /proc is this namespace's: the timeout cleanup of a running
command must signal its group (the command is unreaped, so the id is its own) and must not report that no member is
left while one runs. Called in-process at the keeper's seam, as the project's R4 does (this process plays the keeper:
the command is its unreaped child; _subreaper is left False).
usage: h4_nosubreaper.py zleader|mthread
Exit 0: the command is dead after the cleanup (correct). Exit 1: it runs on (H4 observed)."""
import os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import he, tmpdir, wait_file, running_threads, leader_state, finish, cmd
mode = sys.argv[1]
d = tmpdir(); pidfile = os.path.join(d, "cmd.pid")
proc = subprocess.Popen(cmd(f"{mode}.py", pidfile), start_new_session=True)
pid = wait_file(pidfile); time.sleep(0.3)
calls, real_killpg = [], he.os.killpg
def killpg(pgid, sig):                       # recorded and passed through (every process here is this namespace's)
    calls.append([pgid, int(sig)])
    return real_killpg(pgid, sig)
he.os.killpg = killpg
out = {"probe": "H4", "mode": mode, "subreaper": he._subreaper, "proc_ours": he._proc_is_ours(),
       "owns_unreaped": he._owns_unreaped(proc), "group_has_members": he._group_has_members(proc.pid),
       "leader_state_before": leader_state(pid)}
out["cleanup"], out["detail"] = he._terminate_posix(proc, 0.5)
time.sleep(0.5)
out["killpg_calls"], out["running_threads_after"] = calls, running_threads(pid)
finish(out, ok=not out["running_threads_after"])
