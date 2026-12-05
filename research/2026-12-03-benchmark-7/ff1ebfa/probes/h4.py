"""H4: after P is reaped, _reap_children(..., exclude={P}) skips a zombie child of the keeper that now has pid P.
Run as pid 1 of a disposable PID namespace:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h4.py MODE
The command P starts B (setsid, stdio to /dev/null) and exits 0. B waits until the keeper enters _cleanup_after_exit
(d/reaped holds P), then forks C; in MODE reuse B first writes ns_last_pid = P-1 so C gets pid P; in MODE control it
does not. The keeper wrapper waits for d/c.pid before running the real cleanup.
Exit 0: the run reported verified. 1: it reported something else. 3: not set up. 4: the probe failed."""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402

mode = sys.argv[1]
if os.getpid() != 1:
    print("must run as pid 1 of a fresh PID namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix=f"h4-{mode}-", dir=os.environ.get("TMPDIR"))
B_CODE = r'''
import os, sys, time
d, mode = sys.argv[1], sys.argv[2]
os.setsid()
open(os.path.join(d, "b.pid"), "w").write(str(os.getpid()))
open(os.path.join(d, "b.ready"), "w").close()
deadline = time.monotonic() + 20
while not os.path.exists(os.path.join(d, "reaped")) and time.monotonic() < deadline:
    time.sleep(0.005)
P = int(open(os.path.join(d, "reaped")).read())
if mode == "reuse":
    with open("/proc/sys/kernel/ns_last_pid", "w") as f:
        f.write(str(P - 1))
pid = os.fork()
if pid == 0:
    while True:
        time.sleep(0.2)
with open(os.path.join(d, "c.pid.tmp"), "w") as f:
    f.write(str(pid))
os.replace(os.path.join(d, "c.pid.tmp"), os.path.join(d, "c.pid"))
while True:
    time.sleep(0.2)
'''
CMD_CODE = r'''
import os, subprocess, sys, time
d, mode, b = sys.argv[1], sys.argv[2], sys.argv[3]
subprocess.Popen([sys.executable, b, d, mode], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL)
while not os.path.exists(os.path.join(d, "b.ready")):
    time.sleep(0.01)
sys.exit(0)
'''
bpy, cpy = os.path.join(d, "b.py"), os.path.join(d, "cmd.py")
open(bpy, "w").write(B_CODE)
open(cpy, "w").write(CMD_CODE)
log = os.path.join(d, "signals.jsonl")
cfg = {"probes": HERE, "dir": d, "log": log, "hooks": ["h4"], "pause_s": 10,
       "cmd": [sys.executable, cpy, d, mode, bpy], "timeout": 30, "grace": 1.0}
env = dict(os.environ, PROBE_CFG=json.dumps(cfg))
S = subprocess.Popen([sys.executable, os.path.join(HERE, "sup.py")], env=env,
                     stdout=open(os.path.join(d, "sup.out"), "w"), stderr=subprocess.STDOUT)
rc = 4
try:
    S.wait(timeout=90)
    res = json.load(open(os.path.join(d, "result.json")))
    rows = lib.read_log(log)
    P = next((r["cmd_pid"] for r in rows if r.get("event") == "cleanup-entered"), None)
    B = int(open(os.path.join(d, "b.pid")).read())
    C = int(open(os.path.join(d, "c.pid")).read()) if os.path.exists(os.path.join(d, "c.pid")) else None
    print(f"P={P} B={B} C={C} C is P: {C == P}")
    if os.path.exists(os.path.join(d, "not_setup")):
        print("keeper says:", open(os.path.join(d, "not_setup")).read())
    print("Result:", json.dumps({k: res.get(k) for k in ("returncode", "exit_cleanup", "exit_cleanup_detail", "summary",
                                                         "error", "message", "seconds")}))
    for r in rows:
        if r.get("event") in ("cleanup-entered", "h4-c", "cleanup-result"):
            print("event:", json.dumps({k: v for k, v in r.items() if k != "t"}))
    skipped = [r for r in rows if r.get("event") == "reap-skipped-excluded"]
    print(f"reap-skipped-excluded records: {len(skipped)}", json.dumps(skipped[0] if skipped else None))
    for r in rows:
        if r.get("event") == "signal" and r.get("signal") != 0:
            print("signal:", json.dumps({k: r.get(k) for k in ("role", "mechanism", "target", "signal", "outcome",
                                                                 "group_members", "target_in_proc", "caller")}))
    t = lib.proc_table()
    print("after run(): B", t.get(B), "C", t.get(C) if C else None)
    if (C == P) != (mode == "reuse"):
        print("NOT SET UP: reuse did not match the mode"); rc = 3
    else:
        rc = 0 if res.get("exit_cleanup") == "verified" else 1
finally:
    if S.poll() is None:
        S.kill(); S.wait()
sys.exit(rc)
