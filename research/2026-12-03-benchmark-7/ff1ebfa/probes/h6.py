"""H6: a leftover B in group P that exits by itself (status 0) after _cleanup_after_exit's first scan is reported as
"left running" and killed. Run as pid 1 of a disposable PID namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h6.py MODE
MODE release  the keeper's first /proc scan in _cleanup_after_exit is taken, then B is released and becomes a zombie
              before the scan is returned
     control  the same scan pause, B is not released (still alive when the cleanup signals it)
Exit 0: B's recorded status is a signal (it was killed). 1: B ended by itself while the result says killed. 4: failed."""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402

mode = sys.argv[1]
if os.getpid() != 1:
    print("must run as pid 1 of a fresh PID namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix=f"h6-{mode}-", dir=os.environ.get("TMPDIR"))
B_CODE = r'''
import os, sys, time
d = sys.argv[1]
with open(os.path.join(d, "b.pid.tmp"), "w") as f:
    f.write(str(os.getpid()))
os.replace(os.path.join(d, "b.pid.tmp"), os.path.join(d, "b.pid"))
while not os.path.exists(os.path.join(d, "release")):
    time.sleep(0.005)
sys.exit(0)
'''
CMD_CODE = r'''
import os, subprocess, sys, time
d, b = sys.argv[1], sys.argv[2]
subprocess.Popen([sys.executable, b, d], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
while not os.path.exists(os.path.join(d, "b.pid")):
    time.sleep(0.01)
sys.exit(0)
'''
bpy, cpy = os.path.join(d, "b.py"), os.path.join(d, "cmd.py")
open(bpy, "w").write(B_CODE); open(cpy, "w").write(CMD_CODE)
log = os.path.join(d, "signals.jsonl")
cfg = {"probes": HERE, "dir": d, "log": log, "hooks": ["h6"], "h6_release": mode == "release",
       "cmd": [sys.executable, cpy, d, bpy], "timeout": 30, "grace": 1.0}
env = dict(os.environ, PROBE_CFG=json.dumps(cfg))
S = subprocess.Popen([sys.executable, os.path.join(HERE, "sup.py")], env=env,
                     stdout=open(os.path.join(d, "sup.out"), "w"), stderr=subprocess.STDOUT)
rc = 4
try:
    S.wait(timeout=90)
    res = json.load(open(os.path.join(d, "result.json")))
    rows = lib.read_log(log)
    B = int(open(os.path.join(d, "b.pid")).read())
    print("Result:", json.dumps({k: res.get(k) for k in ("returncode", "exit_cleanup", "exit_cleanup_detail", "summary",
                                                         "error", "message")}))
    for r in rows:
        ev = r.get("event")
        if ev in ("cleanup-entered", "h6-first-scan", "h6-b-state-before-return", "cleanup-result") or (
                ev == "waitpid") or (ev == "signal" and r.get("signal") != 0):
            print(ev + ":", json.dumps({k: v for k, v in r.items() if k not in ("t", "event", "session_members")}))
    b_status = [r["status"] for r in rows if r.get("event") == "waitpid" and r.get("reaped") == B]
    print(f"B={B}; B's wait status as reaped by the keeper: {b_status}")
    if not b_status:
        rc = 4
    else:
        rc = 1 if (b_status[0] == 0 and res.get("exit_cleanup") == "verified") else 0
finally:
    if S.poll() is None:
        S.kill(); S.wait()
sys.exit(rc)
