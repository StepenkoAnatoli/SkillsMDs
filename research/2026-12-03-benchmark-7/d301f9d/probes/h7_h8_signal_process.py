"""H7 and H8: _signal_process's identity check.

Run as pid 1 of a fresh user+PID namespace (run_ns.sh). This process plays the keeper (in-process calls).
argv: CASE MODE
  h7 nopidfd : os.pidfd_open raises OSError(ENOSYS) (the fallback); he._proc_stat, when called from _signal_process,
               returns A's real row, then A is killed and reaped and A's pid is handed to the observer B (forced
               interleaving between the check and os.kill).
  h7 pidfd   : control: the same interleaving with pidfd_open working.
  h8 same    : real reuse with no patching; retried until B's start time (field 22) equals A's (at most 200 tries).
  h8 plus1   : control: the same, but _signal_process is given A's start time + 1.
Exit: 0 nothing reached B; 1 something did; 3 setup not established; 4 probe failure.
"""
import errno
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nslib  # noqa: E402

nslib.require_namespace()
sys.path.insert(0, nslib.REPO_TOOLS)
import host_execution as he  # noqa: E402

case, mode = sys.argv[1:3]
out = {"case": case, "mode": mode}


def fork_sleeper():
    pid = os.fork()
    if pid == 0:
        try:
            while True:
                time.sleep(60)
        finally:
            os._exit(0)
    return pid


def kill_reap(pid):
    os.kill(pid, signal.SIGKILL)
    os.waitpid(pid, 0)


rec = nslib.Recorder()
obs = {}
if case == "h7":
    a = fork_sleeper()
    s_a = he._proc_stat(a)[3]
    out.update(a_pid=a, a_start=s_a)
    real_stat = he._proc_stat
    if mode == "nopidfd":
        def no_pidfd(pid):
            raise OSError(errno.ENOSYS, "Function not implemented (injected)")
        he.os.pidfd_open = no_pidfd

    def stat(pid):
        row = real_stat(pid)
        if sys._getframe(1).f_code.co_name == "_signal_process" and pid == a and not obs:
            out["row_returned_to_check"] = row
            kill_reap(a)  # A ends and is reaped by its parent between the check and the action
            b, r, w = nslib.reuse_as_observer(a)
            obs.update(pid=b, r=r, w=w)
            out["b_pid"], out["reused"] = b, b == a
            out["b_start"] = real_stat(b)[3]
            nslib.check_observer(b, r, w)
        return row
    he._proc_stat = stat
    rec.install()
    try:
        he._signal_process(a, s_a, signal.SIGTERM)
        out["call"] = "returned"
    except BaseException as e:  # noqa: BLE001
        out["call"] = f"{type(e).__name__}: {e}"
    finally:
        rec.uninstall()
        he._proc_stat = real_stat
elif case == "h8":
    tries = 0
    while tries < 200:
        tries += 1
        a = fork_sleeper()
        s_a = he._proc_stat(a)[3]
        kill_reap(a)
        b, r, w = nslib.reuse_as_observer(a)
        s_b = he._proc_stat(b)[3]
        if b == a and s_b == s_a:
            obs.update(pid=b, r=r, w=w)
            break
        os.close(r); os.close(w)
        nslib.end_observer(b)
    out.update(tries=tries, a_pid=a, a_start=s_a, b_pid=obs.get("pid"), b_start=s_b if obs else None,
               reused=bool(obs) and obs["pid"] == a)
    if obs:
        nslib.check_observer(obs["pid"], obs["r"], obs["w"])
        rec.install()
        try:
            he._signal_process(a, s_a if mode == "same" else s_a + 1, signal.SIGTERM)
            out["call"] = "returned"
        except BaseException as e:  # noqa: BLE001
            out["call"] = f"{type(e).__name__}: {e}"
        finally:
            rec.uninstall()
out["signal_calls"] = [(x["mech"], x["target"], x["sig"], x["outcome"], x["caller"][:2]) for x in rec.rows]
if not obs:
    out["verdict"] = "not set up"
    nslib.dump(out)
    sys.exit(3)
got = nslib.ask(obs["w"], obs["r"], b"G")
out["observer_got"] = got
nslib.end_observer(obs["pid"])
nslib.dump(out)
if not out.get("reused"):
    sys.exit(3)
sys.exit(0 if got == [] else 1)
