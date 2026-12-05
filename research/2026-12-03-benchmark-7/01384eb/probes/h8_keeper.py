"""Keeper wrapper for H8 (simulates the macOS keeper's selection on Linux): no subreaper, no pidfd sent, and an exit
watch stub. H8_MODE=refused: the stub says exited with status None from the start, as a registration refused with
ESRCH yields (he._ExitWatch's except ProcessLookupError branch). H8_MODE=control: the same stub, status None, but
"exited" only once waitid (WNOWAIT) shows the command really exited. Logs to REC_LOG when the keeper calls proc.wait,
and every killpg (still sent)."""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "repo", "tools"))
import host_execution as he
import host_keeper
LOG, MODE = os.environ["REC_LOG"], os.environ["H8_MODE"]
def log(row):
    with open(LOG, "a") as f:
        f.write(json.dumps({"t": round(time.time(), 3), **row}) + "\n")
he._become_subreaper = lambda: False
host_keeper._pidfd = lambda proc: None
class Watch:
    def __init__(self, proc):
        self.proc, self.available, self.lost, self.status = proc, True, False, None
        self.exited = MODE == "refused"
    def poll(self):
        if not self.exited and MODE == "control":
            self.exited = os.waitid(os.P_PID, self.proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
        return self.exited
    def close(self):
        pass
he._ExitWatch = Watch
real_exit_status = host_keeper._exit_status
def exit_status(proc, watch):
    if watch is not None and watch.poll() and watch.status is None and proc.returncode is None:
        log({"keeper": "proc.wait() with no timeout, command returncode None"})
    r = real_exit_status(proc, watch)
    return r
host_keeper._exit_status = exit_status
real_killpg = he.os.killpg
def killpg(pg, sig):
    log({"keeper": "killpg", "pgid": pg, "sig": int(sig)}); return real_killpg(pg, sig)
he.os.killpg = killpg
real_term = he._terminate_posix
def term(proc, grace):
    log({"keeper": "_terminate_posix start"}); r = real_term(proc, grace); log({"keeper": "_terminate_posix", "result": r}); return r
he._terminate_posix = term
log({"keeper": "start", "mode": MODE})
sys.exit(host_keeper.main(sys.argv[1:]))
