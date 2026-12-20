"""H1: after a timeout cleanup the keeper has reported the command's exit (returncode), but run.exited stays False, so
an interrupt during/after _keeper_cleanup makes abort() killpg(pgid, SIGKILL) whatever group holds the id now.

Run as pid 1 of a fresh user+PID namespace (run_ns.sh).
  reuse   : timeout path; after the real _keeper_cleanup, the old pgid is handed to the observer; KeyboardInterrupt.
  noreuse : control (a): same, the observer gets another id.
  normal  : control (b): normal exit with cleanup_on_exit=True (run.exited is True), reuse step, KeyboardInterrupt.
Exit: 0 nothing reached the observer; 1 something did; 3 reuse not established; 4 probe failure.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nslib  # noqa: E402

nslib.require_namespace()
sys.path.insert(0, nslib.REPO_TOOLS)
import host_execution as he  # noqa: E402

mode = sys.argv[1]
state = {"mode": mode}
obs = {}
real_cleanup = he._keeper_cleanup
rec = nslib.Recorder()


def wrapped(run, request, pgid, returncode):
    cleanup, detail, rc = real_cleanup(run, request, pgid, returncode)
    state.update(request=request, pgid=pgid, cleanup=cleanup, detail=detail, returncode_after=rc,
                 run_exited=run.exited, run_pgid=run.pgid, members_of_pgid_before_reuse=nslib.group_members(pgid))
    if mode in ("reuse", "normal"):
        pid, r, w = nslib.reuse_as_observer(pgid)
    else:
        pid, r, w = nslib.observer_other_id()
    obs.update(pid=pid, r=r, w=w)
    state["observer_pid"] = pid
    state["reused"] = pid == pgid
    state["observer_members"] = nslib.group_members(pid)
    nslib.check_observer(pid, r, w)
    state["observer_checked"] = True
    rec.install()
    raise KeyboardInterrupt("injected after _keeper_cleanup returned")


he._keeper_cleanup = wrapped
if mode == "normal":
    cmd, timeout, kw = [sys.executable, "-c", "print(1)"], 10.0, {"cleanup_on_exit": True}
else:
    cmd, timeout, kw = [sys.executable, "-c", "import time; time.sleep(30)"], 0.5, {}
try:
    he.run(cmd, timeout, grace_s=0.5, **kw)
    state["run"] = "returned"
except KeyboardInterrupt as e:
    state["run"] = f"KeyboardInterrupt({e})"
except BaseException as e:  # noqa: BLE001
    state["run"] = f"{type(e).__name__}: {e}"
finally:
    rec.uninstall()

state["killpg_calls"] = [{k: r[k] for k in ("target", "sig", "outcome", "caller", "members_before")}
                         for r in rec.rows if r["mech"] == "killpg"]
state["killpg_on_old_pgid"] = [(r["sig"], r["outcome"]) for r in rec.rows
                               if r["mech"] == "killpg" and r["target"] == state.get("pgid")]
if not obs:
    state["verdict"] = "the wrapper never ran (no observer)"
    nslib.dump(state)
    sys.exit(4)
got = nslib.ask(obs["w"], obs["r"], b"G")
state["observer_got"] = got
state["observer_death"] = nslib.death_of(obs["pid"], 1.0) if got == "killed" else "alive"
nslib.end_observer(obs["pid"])
nslib.dump(state)
if (mode in ("reuse", "normal")) != state["reused"]:
    sys.exit(3)
sys.exit(0 if got == [] else 1)
