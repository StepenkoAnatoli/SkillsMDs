"""H9: in a pid namespace whose /proc is the parent's (unshare -rpf, no --mount-proc), cleanup_on_exit on a command
that leaves nothing gives NOT_VERIFIED and costs a full grace period, against the README's Linux outcomes.
Run as pid 1 of the namespace; the control runs the same file under --mount-proc. Prints one JSON line."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he
assert os.getpid() == 1
out = {"proc_is_ours_here": he._proc_is_ours(), "why": he._proc_why,
       "nspid": [l.split()[1:] for l in open("/proc/self/status") if l.startswith("NSpid:")]}
for flag in (False, True):
    t0 = time.monotonic()
    r = he.run([sys.executable, "-c", "print('done')"], 10, cleanup_on_exit=flag)
    out["flag" if flag else "noflag"] = {"elapsed": round(time.monotonic() - t0, 2), "returncode": r.returncode,
                                         "stdout": r.stdout.strip(), "exit_cleanup": r.exit_cleanup,
                                         "summary": r.exit_cleanup_summary() if flag else ""}
out["extra_s"] = round(out["flag"]["elapsed"] - out["noflag"]["elapsed"], 2)
out["GRACE_S"] = he.GRACE_S
print(json.dumps(out))
