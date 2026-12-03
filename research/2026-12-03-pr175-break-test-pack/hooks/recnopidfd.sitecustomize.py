# records signal targets and never sends a nonzero signal. For kill/killpg it also asks the kernel, without reaping,
# whether the target is this process's unreaped child at that moment (waitid WNOWAIT): "child", "not-our-child"
# (ECHILD: never ours, or already reaped), so a target reaped before its signal can be found in the log.
import json, operator, os, signal, sys, time
LOG = os.environ.get("SIGNAL_LOG") or open(os.path.join(sys.prefix, "LOGPATH")).read().strip()
try:
    _fd = os.open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
except OSError:
    _fd = None
_waitid = getattr(os, "waitid", None)
def _log(row):
    line = (json.dumps({"pid": os.getpid(), **row}) + "\n").encode()
    try:
        if os.write(_fd, line) == len(line):
            return
        problem = "a short write"
    except Exception as e:
        problem = repr(e)
    try:
        os.close(os.open(LOG + ".incomplete", os.O_WRONLY | os.O_CREAT, 0o644))
    except Exception:
        pass
    try:
        os.write(2, f"signal recorder: a line was lost ({problem})\n".encode())
    except Exception:
        pass
def _child_state(target):
    if _waitid is None or target <= 0:
        return None
    try:
        info = _waitid(os.P_PID, target, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        return "child-exited" if info else "child-running"
    except ChildProcessError:
        return "not-our-child"
    except Exception as e:
        return type(e).__name__
def _wrap(real, mechanism):
    def call(target, sig, *rest, **kw):
        row = {"t": time.time(), "mechanism": mechanism, "target": None, "signal": None, "outcome": "not sent"}
        f, where = sys._getframe(1), []
        while f is not None and len(where) < 4:
            where.append(f"{os.path.basename(f.f_code.co_filename)}:{f.f_lineno}"); f = f.f_back
        row["caller"] = where
        try:
            target, sig = operator.index(target), operator.index(sig)
            row.update(target=target, signal=sig)
            if mechanism != "pidfd":
                row["child_state"] = _child_state(target)
            if sig == 0:
                result = real(target, 0, *rest, **kw)
                row["outcome"] = "returned"
                return result
        except BaseException as e:
            row["outcome"] = type(e).__name__
            raise
        finally:
            _log(row)
    return call
os.kill = _wrap(os.kill, "kill")
if hasattr(os, "killpg"):
    os.killpg = _wrap(os.killpg, "killpg")
if hasattr(signal, "pidfd_send_signal"):
    signal.pidfd_send_signal = _wrap(signal.pidfd_send_signal, "pidfd")
REMOVE = ((os, "waitid"), (os, "pidfd_open"), (signal, "pidfd_send_signal"))
for _m, _n in REMOVE:
    if hasattr(_m, _n):
        delattr(_m, _n)
_log({"argv": getattr(sys, "orig_argv", None), "file": __file__, "still_present": [n for m, n in REMOVE if hasattr(m, n)]})
