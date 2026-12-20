"""H1 variant: run 1 (C10 shape, cleanup_on_exit) is paused before _cleanup_after_exit after its command P was reaped;
a concurrent run 2 (its own supervisor and keeper) starts a command that takes pid P (MODE reuse) or another pid
(MODE control). Run 2's command sleeps 3 s and exits 0. Run as pid 1 of a disposable PID namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h1c.py MODE
Exit 0: run 2's command was not signalled by run 1. 1: it was. 3: not set up. 4: the probe failed."""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402
sys.path.insert(0, lib.TOOLS)
from test_watchdog_containment import TREE  # noqa: E402

mode = sys.argv[1]
if os.getpid() != 1:
    print("must run as pid 1 of a fresh PID namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix=f"h1c-{mode}-", dir=os.environ.get("TMPDIR"))
d2 = os.path.join(d, "run2"); os.mkdir(d2)
tree = os.path.join(d, "tree.py"); open(tree, "w").write(TREE)
log = os.path.join(d, "signals.jsonl")
cfg1 = {"probes": HERE, "dir": d, "log": log, "hooks": ["pause"], "pause_s": 8,
        "cmd": [sys.executable, tree, d, "detach-setsid"], "timeout": 30, "grace": 2.0}
S1 = subprocess.Popen([sys.executable, os.path.join(HERE, "sup.py")], env=dict(os.environ, PROBE_CFG=json.dumps(cfg1)),
                      stdout=open(os.path.join(d, "sup1.out"), "w"), stderr=subprocess.STDOUT)
S2, rc = None, 4
try:
    if not lib.wait_file(os.path.join(d, "reaped"), 20):
        print("NOT SET UP: run 1 never reached _cleanup_after_exit"); sys.exit(3)
    P = int(open(os.path.join(d, "reaped")).read())
    t = lib.proc_table()
    holders = [p for p, v in t.items() if p == P or v[2] == P or v[3] == P]
    print(f"run 1: P={P}; holders of P: {holders}")
    if holders:
        print("NOT SET UP: P is not free"); sys.exit(3)
    c2file = os.path.join(d2, "c2.pid")
    code = ("import os, sys, time; f = sys.argv[1]; open(f + '.tmp', 'w').write(str(os.getpid())); "
            "os.replace(f + '.tmp', f); time.sleep(3)")
    cfg2 = {"probes": HERE, "dir": d2, "log": log, "hooks": ["cmd_at"] if mode == "reuse" else [], "cmd_at_pid": P,
            "cmd": [sys.executable, "-c", code, c2file], "timeout": 20, "grace": 1.0, "cleanup_on_exit": False}
    S2 = subprocess.Popen([sys.executable, os.path.join(HERE, "sup.py")], env=dict(os.environ, PROBE_CFG=json.dumps(cfg2)),
                          stdout=open(os.path.join(d2, "sup2.out"), "w"), stderr=subprocess.STDOUT)
    if not lib.wait_file(c2file, 5):
        print("NOT SET UP: run 2's command did not start"); sys.exit(3)
    C2 = int(open(c2file).read())
    t = lib.proc_table()
    print(f"run 2: command C2={C2} {t.get(C2)} (state, ppid, pgrp, sid); C2 is P: {C2 == P}")
    if (C2 == P) != (mode == "reuse"):
        print("NOT SET UP: reuse did not match the mode"); sys.exit(3)
    lib.write_atomic(os.path.join(d, "go"), "1")
    S1.wait(timeout=60); S2.wait(timeout=60)
    r1 = json.load(open(os.path.join(d, "result.json"))); r2 = json.load(open(os.path.join(d2, "result.json")))
    print("run 1 Result:", json.dumps({k: r1.get(k) for k in ("returncode", "exit_cleanup", "exit_cleanup_detail")}))
    print("run 2 Result:", json.dumps({k: r2.get(k) for k in ("returncode", "timed_out", "cleanup", "exit_cleanup",
                                                              "error", "message")}))
    for r in lib.read_log(log):
        if r.get("event") == "signal" and r.get("signal") != 0 and r.get("role") == "keeper":
            print("signal:", json.dumps({k: r.get(k) for k in ("pid", "mechanism", "target", "signal", "outcome",
                                                                 "group_members", "caller")}))
    rc = 1 if r2.get("returncode") not in (0,) else 0
finally:
    for s in (S1, S2):
        if s and s.poll() is None:
            s.kill(); s.wait()
sys.exit(rc)
