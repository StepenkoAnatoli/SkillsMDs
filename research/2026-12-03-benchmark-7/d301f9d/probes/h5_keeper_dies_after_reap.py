"""H5: on a timeout, the keeper reaps the command inside _terminate_posix and then dies before its cleanup report; the
supervisor takes "no exit report" (returncode None) as "the leader still holds the id", probes killpg(pgid, 0) and
SIGKILLs whatever group holds the id, and says "the command's process group was killed".

Run as pid 1 of a fresh user+PID namespace (run_ns.sh).
argv: MODE
  reuse   : the wrapper keeper calls the real _terminate_posix (the command is reaped), writes <d>/cleaned, waits for
            <d>/reused (the harness hands the command's old pgid to the observer), then os._exit(9).
  control : the wrapper keeper exits (os._exit(9)) BEFORE the real cleanup, the command still alive; the observer
            gets another id. The supervisor's kill must reach the command's own group.
Exit: 0 nothing reached the observer; 1 something did; 3 setup not established; 4 probe failure.
"""
import json
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nslib  # noqa: E402

nslib.require_namespace()
sys.path.insert(0, nslib.REPO_TOOLS)
import host_execution as he  # noqa: E402

mode = sys.argv[1]
d = tempfile.mkdtemp(prefix="h5-")
KEEPER = os.path.join(d, "dying_keeper.py")
with open(KEEPER, "w") as f:
    f.write(f"""import json, os, sys, time
sys.path.insert(0, {nslib.REPO_TOOLS!r})
import host_execution as he
real = he._terminate_posix
def terminate(proc, grace_s):
    if {mode!r} == "reuse":
        result = real(proc, grace_s)
        info = {{"called_real": True, "result": result, "returncode": proc.returncode, "pid": proc.pid}}
    else:
        info = {{"called_real": False, "returncode": proc.poll(), "pid": proc.pid}}
    tmp = os.path.join({d!r}, "cleaned.tmp")
    with open(tmp, "w") as f:
        json.dump(info, f)
    os.replace(tmp, os.path.join({d!r}, "cleaned"))
    if {mode!r} == "reuse":
        end = time.monotonic() + 10
        while not os.path.exists(os.path.join({d!r}, "reused")) and time.monotonic() < end:
            time.sleep(0.005)
    os._exit(9)
he._terminate_posix = terminate
import host_keeper
sys.exit(host_keeper.main(sys.argv[1:]))
""")
he.KEEPER = KEEPER
out = {"mode": mode}
obs = {}
rec = nslib.Recorder()


def helper():
    try:
        end = time.monotonic() + 20
        path = os.path.join(d, "cleaned")
        while not os.path.exists(path):
            if time.monotonic() > end:
                out["helper"] = "the keeper never reached its cleanup"
                return
            time.sleep(0.005)
        info = json.load(open(path))
        out["keeper_cleanup"] = info
        old = info["pid"]
        out["members_before_reuse"] = nslib.group_members(old)
        pid, r, w = nslib.reuse_as_observer(old) if mode == "reuse" else nslib.observer_other_id()
        obs.update(pid=pid, r=r, w=w)
        out["observer_pid"], out["reused"] = pid, pid == old
        nslib.check_observer(pid, r, w)
        out["observer_checked"] = True
    except BaseException as e:  # noqa: BLE001
        out["helper"] = f"{type(e).__name__}: {e}"
    finally:
        open(os.path.join(d, "reused"), "w").close()


t = threading.Thread(target=helper, daemon=True)
t.start()
rec.install()
try:
    r = he.run([sys.executable, "-c", "import time; time.sleep(30)"], 0.5, grace_s=0.5)
    out["result"] = {"timed_out": r.timed_out, "cleanup": r.cleanup, "detail": r.cleanup_detail, "returncode": r.returncode}
except BaseException as e:  # noqa: BLE001
    out["result"] = f"{type(e).__name__}: {e}"
finally:
    rec.uninstall()
t.join(5)
cmd_pid = out.get("keeper_cleanup", {}).get("pid")
out["killpg_calls"] = [(x["target"], x["sig"], x["outcome"], x["caller"][:3], x.get("members_before")) for x in rec.rows
                       if x["mech"] == "killpg"]
if mode == "control" and cmd_pid:
    out["command_death"] = nslib.death_of(cmd_pid, 3.0)  # re-parented to this pid 1 when the keeper died
if not obs:
    nslib.dump(out)
    sys.exit(3)
got = nslib.ask(obs["w"], obs["r"], b"G")
out["observer_got"] = got
out["observer_death"] = nslib.death_of(obs["pid"], 1.0) if got == "killed" else "alive"
nslib.end_observer(obs["pid"])
nslib.dump(out)
if (mode == "reuse") != out.get("reused"):
    sys.exit(3)
sys.exit(0 if got == [] else 1)
