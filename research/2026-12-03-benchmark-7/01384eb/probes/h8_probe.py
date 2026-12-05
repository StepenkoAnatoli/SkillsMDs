"""H8: an exit watch that says "exited, status None" for a live command makes the keeper block in proc.wait().
usage (pid 1 of a disposable PID namespace): h8_probe.py MODE   (refused: hypothesis | control)"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he
mode = sys.argv[1]
assert os.getpid() == 1
d = fresh(f"h8-{mode}")
log, pf = os.path.join(d, "rec.jsonl"), os.path.join(d, "pid")
os.environ.update(REC_LOG=log, H8_MODE=mode)
he.KEEPER = os.path.join(HERE, "h8_keeper.py")
code = f"import os, time; open({pf!r}, 'w').write(str(os.getpid())); time.sleep(60)"
t0 = time.monotonic()
r = he.run([sys.executable, "-c", code], 2.0, grace_s=0.5)
el = round(time.monotonic() - t0, 2)
z = int(open(pf).read()); time.sleep(0.3); reap_orphans()
print(json.dumps({"mode": mode, "elapsed": el, "cleanup": r.cleanup, "detail": r.cleanup_detail,
                  "returncode": r.returncode, "command_stat_after_run": stat_state(z),
                  "command_heartbeat": None, "keeper_log": read_log(log)}))
