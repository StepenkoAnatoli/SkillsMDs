"""H6 end to end: he.run with a timeout under a seccomp filter refusing pidfd_send_signal (inherited by the keeper and
the command). MODE: seccomp (hypothesis, ENOSYS) | none (control: no filter). pid 1 of a disposable PID namespace."""
import errno, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he
mode = sys.argv[1]
assert os.getpid() == 1
d = fresh(f"h6e2e-{mode}")
pf = os.path.join(d, "pid")
if mode == "seccomp":
    from seccomp_deny import deny_pidfd_send_signal
    deny_pidfd_send_signal(errno.ENOSYS)
code = f"import os, time; open({pf!r}, 'w').write(str(os.getpid())); time.sleep(60)"
r = he.run([sys.executable, "-c", code], 1.5, grace_s=0.5)
z = int(open(pf).read()); time.sleep(0.3); reap_orphans()
print(json.dumps({"mode": mode, "cleanup": r.cleanup, "detail": r.cleanup_detail, "returncode": r.returncode,
                  "command_stat_after_run": stat_state(z)}))
