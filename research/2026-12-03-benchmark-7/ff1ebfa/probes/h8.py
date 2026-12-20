"""H8: the sweep kills by pid from a /proc scan; a descendant X reaped by its own parent D between the scan and the kill,
and its pid reused, makes the kill reach an unrelated process. Run as pid 1 of a disposable PID namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h8.py MODE
The command starts D (setsid, stdio /dev/null), D forks X and loops on waitpid(-1); the command exits 0. The keeper's
first _proc_table call from sweep() pauses after its scan; the harness makes X exit, waits until D reaped it, then
(MODE reuse) writes ns_last_pid = X-1 and forks the observer R, or (MODE control) forks R at whatever pid comes.
Exit 0: nothing reached R. 1: something did. 3: not set up. 4: the probe failed."""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402

mode = sys.argv[1]
if os.getpid() != 1:
    print("must run as pid 1 of a fresh PID namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix=f"h8-{mode}-", dir=os.environ.get("TMPDIR"))
D_CODE = r'''
import os, sys, time
d = sys.argv[1]
os.setsid()
x = os.fork()
if x == 0:
    while not os.path.exists(os.path.join(d, "xexit")):
        time.sleep(0.005)
    os._exit(0)
with open(os.path.join(d, "x.pid.tmp"), "w") as f:
    f.write(f"{os.getpid()} {x}")
os.replace(os.path.join(d, "x.pid.tmp"), os.path.join(d, "x.pid"))
while True:
    try:
        p, st = os.waitpid(-1, 0)
        with open(os.path.join(d, "d_reaped.tmp"), "w") as f:
            f.write(f"{p} {os.waitstatus_to_exitcode(st)}")
        os.replace(os.path.join(d, "d_reaped.tmp"), os.path.join(d, "d_reaped"))
    except ChildProcessError:
        time.sleep(0.05)
'''
CMD = r'''
import os, subprocess, sys, time
d, dpy = sys.argv[1], sys.argv[2]
subprocess.Popen([sys.executable, dpy, d], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
while not os.path.exists(os.path.join(d, "x.pid")):
    time.sleep(0.01)
sys.exit(0)
'''
dpy, cpy = os.path.join(d, "dproc.py"), os.path.join(d, "cmd.py")
open(dpy, "w").write(D_CODE); open(cpy, "w").write(CMD)
log = os.path.join(d, "signals.jsonl")
cfg = {"probes": HERE, "dir": d, "log": log, "hooks": ["h8"], "pause_s": 6,
       "cmd": [sys.executable, cpy, d, dpy], "timeout": 30, "grace": 2.0}
env = dict(os.environ, PROBE_CFG=json.dumps(cfg))
S = subprocess.Popen([sys.executable, os.path.join(HERE, "sup.py")], env=env,
                     stdout=open(os.path.join(d, "sup.out"), "w"), stderr=subprocess.STDOUT)
obs, rc = None, 4
try:
    if not lib.wait_file(os.path.join(d, "paused"), 20):
        print("NOT SET UP: the sweep never scanned"); sys.exit(3)
    D, X = map(int, open(os.path.join(d, "x.pid")).read().split())
    table = {int(k): v for k, v in json.load(open(os.path.join(d, "sweep_table.json"))).items()}
    print(f"D={D} X={X}; in the sweep's scan: D={table.get(D)} X={table.get(X)}")
    if not (table.get(X) and table[X][0] != "Z" and table[X][1] == D):
        print("NOT SET UP: X not live under D in the sweep's scan"); sys.exit(3)
    lib.write_atomic(os.path.join(d, "xexit"), "1")
    if not lib.wait_file(os.path.join(d, "d_reaped"), 5):
        print("NOT SET UP: D did not reap X"); sys.exit(3)
    print("D reaped:", open(os.path.join(d, "d_reaped")).read())
    t = lib.proc_table()
    holders = [p for p, v in t.items() if p == X or v[2] == X or v[3] == X]
    if holders:
        print("NOT SET UP: X still held by", holders); sys.exit(3)
    if mode == "reuse":
        lib.set_next_pid(X)
    obs = lib.Observer()
    print(f"observer R pid={obs.pid}; R is X: {obs.pid == X}")
    if (obs.pid == X) != (mode == "reuse"):
        print("NOT SET UP: reuse did not match the mode"); sys.exit(3)
    obs.start_reaper()
    obs.check()
    print("observer check: marker seen and taken off, nothing else pending")
    lib.write_atomic(os.path.join(d, "go"), "1")
    S.wait(timeout=90)
    res = json.load(open(os.path.join(d, "result.json")))
    print("Result:", json.dumps({k: res.get(k) for k in ("returncode", "exit_cleanup", "exit_cleanup_detail", "summary",
                                                         "error", "message")}))
    got = obs.finish()
    print(f"observer R after run(): pending={got}; wait status={obs.status}")
    for r in lib.read_log(log):
        if r.get("event") in ("h8-sweep-scan-taken", "h8-resumed", "cleanup-result") or (
                r.get("event") == "signal" and r.get("signal") != 0):
            print(r["event"] + ":", json.dumps({k: v for k, v in r.items() if k not in ("t", "event", "session_members")}))
    print("D after run():", lib.proc_table().get(D))
    rc = 0 if got == [] else 1
finally:
    if obs:
        obs.kill()
    if S.poll() is None:
        S.kill(); S.wait()
sys.exit(rc)
