"""H5 regression check: the rebuilt base's _terminate_posix under the same FreeBSD simulation (he.LINUX False,
sys.platform freebsd14, no subreaper). pid 1 of a disposable PID namespace; PROBE_TOOLS names the base copy."""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he
assert os.getpid() == 1
he.LINUX, he._subreaper, sys.platform = False, False, "freebsd14"
calls, real = [], he.os.killpg
he.os.killpg = lambda pg, sig: (calls.append([pg, int(sig)]), real(pg, sig))[1]
proc = subprocess.Popen(["sleep", "60"], start_new_session=True)
time.sleep(0.2)
res = he._terminate_posix(proc, 0.5)
print(json.dumps({"tools": TOOLS, "result": res, "nonzero_killpg": [c for c in calls if c[1]],
                  "command_stat_after": stat_state(proc.pid)}))
