"""Keeper wrapper for H5: simulates a POSIX that is neither Linux nor macOS in the keeper process (he.LINUX False,
sys.platform from SIM_PLATFORM, no pidfd sent), optionally with the SIGCHLD disposition taken as readable
(SIM_READABLE=1: _children_auto_reaped answers False, the control). Records killpg calls to REC_LOG, still sending."""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "repo", "tools"))
import host_execution as he
import host_keeper
he.LINUX = False
sys.platform = os.environ["SIM_PLATFORM"]
host_keeper._pidfd = lambda proc: None
if os.environ.get("SIM_READABLE") == "1":
    he._children_auto_reaped = lambda: False
real_killpg = he.os.killpg
def killpg(pgid, sig):
    with open(os.environ["REC_LOG"], "a") as f:
        f.write(json.dumps({"who": "keeper", "call": "killpg", "pgid": pgid, "sig": int(sig)}) + "\n")
    return real_killpg(pgid, sig)
he.os.killpg = killpg
with open(os.environ["REC_LOG"], "a") as f:
    f.write(json.dumps({"who": "keeper", "start": True, "platform": sys.platform, "LINUX": he.LINUX,
                        "auto_reaped": he._children_auto_reaped(), "watch_available": hasattr(os, "waitid")}) + "\n")
sys.exit(host_keeper.main(sys.argv[1:]))
