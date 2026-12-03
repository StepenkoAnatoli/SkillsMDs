"""H5: on a POSIX other than Linux/macOS, _children_auto_reaped() answers True, so no group is ever signalled and
REAPED_TEXT says the keeper "had to reap" a command it did not reap. Simulated on Linux in this process (and, e2e, in
the keeper through sim_keeper.py). usage (pid 1 of a disposable PID namespace): h5_probe.py VARIANT MODE
  VARIANT: unit (he._terminate_posix on this process's own child) | e2e (he.run with a timeout)
  MODE: freebsd (hypothesis) | readable (control: the same simulation, the SIGCHLD disposition taken as readable)"""
import json, os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he

variant, mode = sys.argv[1:3]
assert os.getpid() == 1
d = fresh(f"h5-{variant}-{mode}")
log = os.path.join(d, "rec.jsonl")
os.environ.update(REC_LOG=log, SIM_PLATFORM="freebsd14", SIM_READABLE="1" if mode == "readable" else "0")
he.LINUX = False
he._subreaper = False
sys.platform = "freebsd14"
if mode == "readable":
    he._children_auto_reaped = lambda: False
calls = []
real_killpg = he.os.killpg
def killpg(pgid, sig):
    calls.append([pgid, int(sig)]); return real_killpg(pgid, sig)
he.os.killpg = killpg
out = {"variant": variant, "mode": mode, "auto_reaped": he._children_auto_reaped()}
if variant == "unit":
    proc = subprocess.Popen(["sleep", "60"], start_new_session=True)
    time.sleep(0.2)
    out["owns_unreaped"] = he._owns_unreaped(proc)
    res = he._terminate_posix(proc, 0.5)
    out["result"] = res
    out["is_REAPED_TEXT"] = res[1] == he.REAPED_TEXT.format(pgid=proc.pid)
    out["returncode_after"] = proc.returncode
    out["unreaped_per_waitid"] = os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is None
    out["stat_after"] = stat_state(proc.pid)
    out["killpg_calls"] = calls
    proc.kill(); proc.wait()
else:
    he.KEEPER = os.path.join(HERE, "sim_keeper.py")
    pf = os.path.join(d, "pid")
    code = f"import os, time; open({pf!r}, 'w').write(str(os.getpid())); time.sleep(60)"
    t0 = time.monotonic()
    r = he.run([sys.executable, "-c", code], 2.0, grace_s=0.5)
    out["elapsed"] = round(time.monotonic() - t0, 2)
    out["result"] = {"returncode": r.returncode, "timed_out": r.timed_out, "cleanup": r.cleanup,
                     "cleanup_detail": r.cleanup_detail}
    z = int(open(pf).read())
    time.sleep(0.3)
    reap_orphans()
    out["command_stat_after_run"] = stat_state(z)
    out["keeper_log"] = read_log(log)
    out["supervisor_killpg_calls"] = calls
print(json.dumps(out))
