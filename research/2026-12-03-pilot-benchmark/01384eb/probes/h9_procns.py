"""H9: README says --cleanup-on-exit gives, on Linux, "nothing was left running, verified" or "... cleanup verified".
Run as PID 1 of a PID namespace WITHOUT its own /proc (the parent's /proc is visible): a command that leaves nothing.
Exit 0: a Linux-verified result as the README rows say. Exit 1: another result. No /proc sweep here (the /proc seen is
the parent namespace's); the namespace's processes die with this PID 1."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import he
r = he.run([sys.executable, "-c", "print('done')"], 30, grace_s=0.5, cleanup_on_exit=True)
out = {"probe": "H9", "pid": os.getpid(), "proc_ours": he._proc_is_ours(), "why": he._proc_why, "returncode": r.returncode,
       "exit_cleanup": r.exit_cleanup, "summary": r.exit_cleanup_summary()}
ok = r.exit_cleanup in (he.NONE_LEFT, he.VERIFIED)
out["correct_behaviour_held"] = ok
print(json.dumps(out)); sys.exit(0 if ok else 1)
