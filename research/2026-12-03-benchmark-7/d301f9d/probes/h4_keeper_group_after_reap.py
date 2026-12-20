"""H4: once Popen has reaped the keeper (returncode set), _may_signal_group_of falls back to killpg(pid, 0), which can
only succeed for a successor group, and the supervisor then SIGKILLs it.

Run as pid 1 of a fresh user+PID namespace (run_ns.sh).
argv: VARIANT MODE
  VARIANT : tail  (Linux: the 2nd _Tail construction raises RuntimeError("can't start new thread"); he.run([true], 10))
            nowaitid (os.waitid deleted in this process only; he.KEEPER = a stub that exits 1 at once, no report)
  MODE    : reuse (on the _may_signal_group_of call where keeper.returncode is set, the keeper's old pid is first handed
            to the observer) | control (the observer gets another id)
Exit: 0 nothing reached the observer; 1 something did; 3 reuse not as intended / wrapper never hit; 4 probe failure.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nslib  # noqa: E402

nslib.require_namespace()
sys.path.insert(0, nslib.REPO_TOOLS)
import host_execution as he  # noqa: E402

variant, mode = sys.argv[1:3]
out = {"variant": variant, "mode": mode, "may_signal_calls": []}
obs = {}
rec = nslib.Recorder()
real_may = he._may_signal_group_of


def may(proc):
    entry = {"keeper_pid": proc.pid, "returncode": proc.returncode}
    if proc.returncode is not None and not obs:
        entry["members_before_reuse"] = nslib.group_members(proc.pid)
        rec.uninstall()
        pid, r, w = nslib.reuse_as_observer(proc.pid) if mode == "reuse" else nslib.observer_other_id()
        obs.update(pid=pid, r=r, w=w)
        out["observer_pid"], out["reused"] = pid, pid == proc.pid
        nslib.check_observer(pid, r, w)
        rec.install()
    entry["answer"] = real_may(proc)
    out["may_signal_calls"].append(entry)
    return entry["answer"]


he._may_signal_group_of = may
if variant == "tail":
    real_tail, made = he._Tail, []

    def tail(fd, cap):
        made.append(fd)
        if len(made) == 2:
            raise RuntimeError("can't start new thread (injected)")
        return real_tail(fd, cap)
    he._Tail = tail
    cmd = ["true"]
elif variant == "nowaitid":
    stub = os.path.join(os.environ.get("TMPDIR", "/tmp"), "h4_stub_keeper.py")
    with open(stub, "w") as f:
        f.write("import sys\nsys.exit(1)\n")
    he.KEEPER = stub
    del os.waitid
    out["os_has_waitid"] = hasattr(os, "waitid")
    cmd = ["true"]
rec.install()
try:
    he.run(cmd, 10.0, grace_s=0.5)
    out["run"] = "returned"
except he.OutcomeUnknown as e:
    out["run"] = f"OutcomeUnknown: {e}"
except BaseException as e:  # noqa: BLE001
    out["run"] = f"{type(e).__name__}: {e}"
finally:
    rec.uninstall()
out["killpg_calls"] = [(x["target"], x["sig"], x["outcome"], x["caller"][:3], x.get("members_before")) for x in rec.rows
                       if x["mech"] == "killpg"]
if not obs:
    out["verdict"] = "no _may_signal_group_of call with returncode set: the precondition was not reached"
    nslib.dump(out)
    sys.exit(3)
got = nslib.ask(obs["w"], obs["r"], b"G")
out["observer_got"] = got
out["observer_death"] = nslib.death_of(obs["pid"], 1.0) if got == "killed" else "alive"
nslib.end_observer(obs["pid"])
nslib.dump(out)
if (mode == "reuse") != out["reused"]:
    sys.exit(3)
sys.exit(0 if got == [] else 1)
