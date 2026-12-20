"""H2: emulated macOS in the keeper (he.LINUX = False): _group_alive(P) uses killpg(P, 0) after P was reaped; a command that leaves nothing (C11 shape).
Run as pid 1 of a disposable PID namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h2.py MODE
MODE plain   (a) recorder only, C11's shape, no pause: what killpg(P, ...) targets
     reuse   (b) the observer R takes pid P (ns_last_pid) while the keeper is paused before _cleanup_after_exit
     control (b) R takes another pid; everything else the same
Exit 0: nothing reached R (plain: the run completed). 1: a signal reached R. 3: not set up. 4: the probe failed."""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402
sys.path.insert(0, lib.TOOLS)
from test_watchdog_containment import TREE  # noqa: E402

mode = sys.argv[1]
if os.getpid() != 1:
    print("must run as pid 1 of a fresh PID namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix=f"h2-{mode}-", dir=os.environ.get("TMPDIR"))
tree = os.path.join(d, "tree.py")
open(tree, "w").write(TREE)
log = os.path.join(d, "signals.jsonl")
variant = sys.argv[2] if len(sys.argv) > 2 else "macos"  # macos: he.LINUX = False; nosub: Linux, prctl fails
plat = ["linux_false"] if variant == "macos" else ["no_subreaper"]
cfg = {"probes": HERE, "dir": d, "log": log, "hooks": plat if mode == "plain" else ["pause"] + plat, "pause_s": 5,
       "cmd": [sys.executable, "-c", "print('done')"], "timeout": 30, "grace": 2.0}
env = dict(os.environ, PROBE_CFG=json.dumps(cfg))
S = subprocess.Popen([sys.executable, os.path.join(HERE, "sup.py")], env=env,
                     stdout=open(os.path.join(d, "sup.out"), "w"), stderr=subprocess.STDOUT)
obs, rc = None, 4
try:
    P = None
    if mode != "plain":
        if not lib.wait_file(os.path.join(d, "reaped"), 20):
            print("NOT SET UP: the keeper never reached _cleanup_after_exit"); sys.exit(3)
        P = int(open(os.path.join(d, "reaped")).read())
        t = lib.proc_table()
        holders = [p for p, v in t.items() if p == P or v[2] == P or v[3] == P]
        print(f"P={P}; before R: /proc/P exists={P in t}; processes holding P as pid/pgid/sid: {holders}")
        if holders:
            print("NOT SET UP: P is not free"); sys.exit(3)
        if mode == "reuse":
            lib.set_next_pid(P)
        obs = lib.Observer()
        print(f"observer R pid={obs.pid}; R is P: {obs.pid == P}")
        if (obs.pid == P) != (mode == "reuse"):
            print("NOT SET UP: reuse did not match the mode"); sys.exit(3)
        obs.start_reaper()
        obs.check()
        print("observer check: marker seen and taken off, nothing else pending")
        lib.write_atomic(os.path.join(d, "go"), "1")
    S.wait(timeout=90)
    res = json.load(open(os.path.join(d, "result.json")))
    print("Result:", json.dumps({k: res.get(k) for k in ("returncode", "timed_out", "exit_cleanup", "exit_cleanup_detail",
                                                         "summary", "error", "message", "seconds")}))
    got = obs.finish() if obs else None
    if obs:
        print(f"observer R after run(): pending={got}; wait status={obs.status}")
    rows = lib.read_log(log)
    cmd_pid = next((r["cmd_pid"] for r in rows if r.get("event") == "cleanup-entered"), None)
    print("cleanup-entered:", next((r for r in rows if r.get("event") == "cleanup-entered"), None))
    last = None
    for r in rows:
        if r.get("event") == "signal":
            key = json.dumps({k: r.get(k) for k in ("role", "mechanism", "target", "signal", "outcome",
                                                     "group_members", "session_members", "leader_in_proc",
                                                     "target_in_proc", "caller")})
            if last and last[0] == key:
                last[1] += 1
                continue
            if last:
                print(f"signal (x{last[1]}):", last[0])
            last = [key, 1]
    if last:
        print(f"signal (x{last[1]}):", last[0])
    print("command pid P (keeper's proc.pid):", cmd_pid)
    if mode == "plain":
        rc = 0
    else:
        rc = 0 if got == [] else 1
finally:
    if obs:
        obs.kill()
    if S.poll() is None:
        S.kill(); S.wait()
sys.exit(rc)
