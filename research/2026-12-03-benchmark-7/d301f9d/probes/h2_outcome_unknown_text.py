"""H2: OutcomeUnknown says "the command's process group N was killed" although abort() sent nothing to N (the exit had
been reported, so _signal_command_group returned False before probing).

Run as pid 1 of a fresh user+PID namespace (run_ns.sh); the recorder passes signals through.
  exit-reported : print(1), cleanup_on_exit=True, _Reports.next raises OSError on its 3rd call (inside _keeper_cleanup).
  control       : sleep(30), _Reports.next raises OSError on its 2nd call (before the exit report): group alive.
  watchdog      : as exit-reported, through host_watchdog.main(... --cleanup-on-exit ...); reads terminal_reason.
"""
import json
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nslib  # noqa: E402

nslib.require_namespace()
sys.path.insert(0, nslib.REPO_TOOLS)
import host_execution as he  # noqa: E402

mode = sys.argv[1]
fail_on = 2 if mode == "control" else 3
calls = []
real_next = he._Reports.next


def next_(self, until):
    n = len(calls) + 1
    where = [f"{os.path.basename(f.filename)}:{f.lineno}:{f.name}" for f in traceback.extract_stack(limit=3)[:-1]]
    if n == fail_on:
        calls.append({"n": n, "caller": where, "returned": "raised OSError(5) (injected)"})
        raise OSError(5, "Input/output error (injected)")
    r = real_next(self, until)
    calls.append({"n": n, "caller": where, "returned": r})
    return r


he._Reports.next = next_
rec = nslib.Recorder().install()
out = {"mode": mode}
cmd = [sys.executable, "-c", "import time; time.sleep(30)"] if mode == "control" else [sys.executable, "-c", "print(1)"]
try:
    if mode == "watchdog":
        import contextlib
        import io
        import host_watchdog as wd
        d = tempfile.mkdtemp(prefix="h2-")
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = wd.main(["--task-id", "h2", "--state", os.path.join(d, "state.json"), "--timeout", "10",
                            "--escalation-out", os.path.join(d, "esc.json"), "--cleanup-on-exit", "--", *cmd])
        state = json.load(open(os.path.join(d, "state.json")))
        out.update(watchdog_exit=code, terminal_reason=state.get("terminal_reason"), watchdog_stderr=err.getvalue()[-600:])
    else:
        r = he.run(cmd, 10.0, grace_s=0.5, cleanup_on_exit=(mode != "control"))
        out["run"] = "returned " + repr(r)
except he.OutcomeUnknown as e:
    out["run"] = "OutcomeUnknown"
    out["message"] = str(e)
except BaseException as e:  # noqa: BLE001
    out["run"] = f"{type(e).__name__}: {e}"
finally:
    rec.uninstall()
out["next_calls"] = calls
pid_reports = [c["returned"] for c in calls if isinstance(c["returned"], dict) and "pid" in c["returned"]]
pgid = pid_reports[0]["pid"] if pid_reports else None
out["pgid"] = pgid
out["killpg_calls"] = [{k: r[k] for k in ("target", "sig", "outcome", "caller", "members_before")}
                       for r in rec.rows if r["mech"] == "killpg"]
out["killpg_on_pgid"] = [(r["sig"], r["outcome"]) for r in rec.rows if r["mech"] == "killpg" and r["target"] == pgid]
nslib.dump(out)
