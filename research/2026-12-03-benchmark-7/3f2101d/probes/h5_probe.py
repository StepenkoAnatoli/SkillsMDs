"""H5: finish(done=False) SIGKILLs the keeper's group after 0.75 x grace_s, whatever the keeper is doing; a death sweep
(_kill_all) that needs longer is cut off, and a setsid descendant it had not reached keeps running.

usage (PID 1 of a disposable pid namespace runs the observer as its child):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h5_probe.py MODE [GRACE] [DELAY]
MODE:  abort  the supervisor's third _Reports.next raises OSError (F10's POSTLAUNCH injection): abort -> finish(done=False)
       death  at the same point the supervisor SIGKILLs itself (control: the keeper gets its own 5 s)
GRACE: grace_s passed to he.run (default 0.4)
DELAY: seconds the keeper's FIRST he._signal_descendants call sleeps before returning [] (default 2 x GRACE; 0 = none)
The keeper is a wrapper (he.KEEPER) that injects DELAY and logs each sweep's start and end. The tree is the tests'
TREE in mode "setsid" (the grandchild leaves the command's group). The observer checks the grandchild 10 s later.
"""
import json, os, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
mode = sys.argv[1]
grace = float(sys.argv[2]) if len(sys.argv) > 2 else 0.4
delay = float(sys.argv[3]) if len(sys.argv) > 3 else 2 * grace
if os.getpid() == 1:
    sys.exit(subprocess.run([sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]]).returncode)

sys.path.insert(0, TOOLS)
from test_watchdog_containment import TREE  # noqa: E402

TMP = os.environ.get("TMPDIR") or "/tmp"
work = os.path.join(TMP, f"h5-{mode}-{grace}-{delay}-{int(time.time() * 1000)}")
os.makedirs(work)
open(os.path.join(work, "tree.py"), "w").write(TREE)
sweeps = os.path.join(work, "sweeps.jsonl")
wrapper = os.path.join(work, "slow_keeper.py")
open(wrapper, "w").write(f"""import json, os, sys, time
sys.path.insert(0, {TOOLS!r})
import host_execution as he
real, n = he._signal_descendants, []
def rec(row):
    with open({sweeps!r}, "a") as f:
        f.write(json.dumps(row) + "\\n")
def sweep(sig, command):
    n.append(1)
    rec({{"t": time.time(), "sweep": len(n), "sig": int(sig), "at": "start"}})
    if len(n) == 1 and {delay!r} > 0:
        time.sleep({delay!r})  # a slow first scan, which finds nothing (as R10 injects an empty first scan)
        found = []
    else:
        found = real(sig, command)
    rec({{"t": time.time(), "sweep": len(n), "at": "end", "found": found}})
    return found
he._signal_descendants = sweep
import host_keeper
sys.exit(host_keeper.main(sys.argv[1:]))
""")

SUP = r'''
import json, os, signal, sys, time
sys.path.insert(0, sys.argv[1])
import host_execution as he
work, mode, grace, wrapper = sys.argv[2], sys.argv[3], float(sys.argv[4]), sys.argv[5]
he.KEEPER = wrapper
real_next, n = he._Reports.next, []
def next_(self, until):
    n.append(1)
    if len(n) == 3:
        while not os.path.exists(os.path.join(work, "grandchild.pid")):
            time.sleep(0.02)
        open(os.path.join(work, "injected_at"), "w").write(str(time.time()))
        if mode == "death":
            os.kill(os.getpid(), signal.SIGKILL)  # this process: the supervisor dies here
        raise OSError(5, "Input/output error (injected)")
    return real_next(self, until)
he._Reports.next = next_
real_kkg, kk = he._kill_keeper_group, []
def kkg(keeper, watch, keeper_fd):
    r = real_kkg(keeper, watch, keeper_fd)
    kk.append({"t": time.time(), "outcome": r})
    return r
he._kill_keeper_group = kkg
out = {}
try:
    he.run([sys.executable, os.path.join(work, "tree.py"), work, "setsid"], 30, grace_s=grace)
    out["error"] = None
except he.OutcomeUnknown as e:
    out["error"] = str(e)
out["keeper_kill"] = kk
out["returned_at"] = time.time()
print(json.dumps(out), flush=True)
'''


def alive(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2] != "Z"
    except OSError:
        return False


p = subprocess.run([sys.executable, "-I", "-c", SUP, TOOLS, work, mode, str(grace), wrapper],
                   capture_output=True, text=True, timeout=120)
res = {"mode": mode, "grace": grace, "delay": delay, "supervisor_rc": p.returncode}
if p.stdout.strip():
    res.update(json.loads(p.stdout.strip().splitlines()[-1]))
inj = float(open(os.path.join(work, "injected_at")).read())
grand = int(open(os.path.join(work, "grandchild.pid")).read())
child = int(open(os.path.join(work, "child.pid")).read())
res["grandchild"], res["child"] = grand, child
time.sleep(10)
res["grandchild_alive_after_10s"] = alive(grand)
res["child_alive_after_10s"] = alive(child)
rows = [json.loads(line) for line in open(sweeps)] if os.path.exists(sweeps) else []
res["keeper_sweeps"] = [[round(r["t"] - inj, 3), r["sweep"], r["at"], r.get("sig"), r.get("found")] for r in rows]
res["keeper_kill"] = [[round(k["t"] - inj, 3), k["outcome"]] for k in res.get("keeper_kill", [])]
print(json.dumps(res), flush=True)
