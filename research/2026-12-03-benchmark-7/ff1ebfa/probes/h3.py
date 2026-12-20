"""H3: the supervisor signals the command's group id P after the keeper reported {"exit"} (P reaped).
Run as pid 1 of a disposable PID namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h3.py MODE
MODE silent        the keeper blocks in "reap" (never reports): what _keeper_cleanup's killpg(P, SIGKILL) targets
     normal        control: the same, the keeper answers
     silent-reuse  silent, and the observer R takes pid P while the keeper is paused before blocking
     silent-other  control of silent-reuse: R gets another pid
     abort         the first report read after "reap" raises OSError: abort()'s killpg(P, SIGKILL) at :424
     abort-reuse   abort, with R at pid P before the OSError is raised
     abort-other   control of abort-reuse: R at another pid
Exit 0: nothing reached R (or no R). 1: a signal reached R. 3: not set up. 4: the probe failed."""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402

mode = sys.argv[1]
if os.getpid() != 1:
    print("must run as pid 1 of a fresh PID namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix=f"h3-{mode}-", dir=os.environ.get("TMPDIR"))
log = os.path.join(d, "signals.jsonl")
with_r = mode.endswith("-reuse") or mode.endswith("-other")
hooks = []
if mode.startswith("silent"):
    hooks.append("block")
if with_r:
    hooks.append("pause")
cfg = {"probes": HERE, "dir": d, "log": log, "hooks": hooks, "pause_s": 5,
       "cmd": [sys.executable, "-c", "print('done')"], "timeout": 20, "grace": 1.0,
       "oserror_after_reap": mode.startswith("abort"), "oserror_wait_go": with_r}
env = dict(os.environ, PROBE_CFG=json.dumps(cfg))
S = subprocess.Popen([sys.executable, os.path.join(HERE, "sup.py")], env=env,
                     stdout=open(os.path.join(d, "sup.out"), "w"), stderr=subprocess.STDOUT)
obs, rc = None, 4
try:
    if with_r:
        if not lib.wait_file(os.path.join(d, "reaped"), 20):
            print("NOT SET UP: the keeper never reached _cleanup_after_exit"); sys.exit(3)
        P = int(open(os.path.join(d, "reaped")).read())
        t = lib.proc_table()
        holders = [p for p, v in t.items() if p == P or v[2] == P or v[3] == P]
        print(f"P={P}; before R: /proc/P exists={P in t}; holders of P: {holders}")
        if holders:
            print("NOT SET UP: P is not free"); sys.exit(3)
        if mode.endswith("-reuse"):
            lib.set_next_pid(P)
        obs = lib.Observer()
        print(f"observer R pid={obs.pid}; R is P: {obs.pid == P}")
        if (obs.pid == P) != mode.endswith("-reuse"):
            print("NOT SET UP: reuse did not match the mode"); sys.exit(3)
        obs.start_reaper()
        obs.check()
        print("observer check: marker seen and taken off, nothing else pending")
        lib.write_atomic(os.path.join(d, "go"), "1")
    S.wait(timeout=90)
    res = json.load(open(os.path.join(d, "result.json")))
    print("Result:", json.dumps(res))
    got = obs.finish() if obs else None
    if obs:
        print(f"observer R after run(): pending={got}; wait status={obs.status}")
    rows = lib.read_log(log)
    for r in rows:
        if r.get("event") in ("cleanup-entered", "blocking", "reap-sent", "injected-oserror", "cleanup-result") or (
                r.get("event") == "tell"):
            print("event:", json.dumps({k: v for k, v in r.items() if k not in ("t",)}))
        if r.get("event") == "signal":
            print("signal:", json.dumps({k: r.get(k) for k in ("role", "pid", "mechanism", "target", "signal", "outcome",
                                                                 "group_members", "session_members", "leader_in_proc",
                                                                 "target_in_proc", "caller")}))
    rc = 0 if got in ([], None) else 1
finally:
    if obs:
        obs.kill()
    if S.poll() is None:
        S.kill(); S.wait()
sys.exit(rc)
