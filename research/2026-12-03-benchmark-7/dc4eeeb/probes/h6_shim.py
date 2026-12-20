# Installed as _bt_shim.py in a venv: every interpreter start logs a start line; in the keeper (argv holds
# host_keeper.py) the signalling calls are logged and then passed on (the probe runs in a disposable PID namespace).
# H6_LISTDIR_FAIL (a file in the venv) makes os.listdir("/proc") raise FileNotFoundError in the keeper only.
import json, os, signal, sys, time
_LOG = open(os.path.join(sys.prefix, "LOGPATH")).read().strip()
def _log(row):
    with open(_LOG, "a") as f:
        f.write(json.dumps({"pid": os.getpid(), **row}) + "\n")
_argv = getattr(sys, "orig_argv", None) or []
_keeper = any(a.endswith("host_keeper.py") for a in _argv)
_fail_listdir = _keeper and os.path.exists(os.path.join(sys.prefix, "H6_LISTDIR_FAIL"))
if _keeper:
    def _fdpid(fd):
        try:
            for line in open(f"/proc/self/fdinfo/{fd}"):
                if line.startswith("Pid:"):
                    return int(line.split()[1])
        except OSError as e:
            return repr(e)
    def _where():
        f, out = sys._getframe(2), []
        while f is not None and len(out) < 3:
            out.append(f"{os.path.basename(f.f_code.co_filename)}:{f.f_code.co_name}:{f.f_lineno}"); f = f.f_back
        return out
    def _wrap(real, mech):
        def call(target, sig, *rest, **kw):
            row = {"t": time.time(), "mech": mech, "target": target, "sig": int(sig), "caller": _where()}
            if mech == "pidfd":
                row["fdinfo_pid"] = _fdpid(target)
            try:
                r = real(target, sig, *rest, **kw); row["outcome"] = "returned"; return r
            except BaseException as e:
                row["outcome"] = type(e).__name__; raise
            finally:
                if row["sig"] != 0:
                    _log(row)
        return call
    os.kill = _wrap(os.kill, "kill")
    os.killpg = _wrap(os.killpg, "killpg")
    signal.pidfd_send_signal = _wrap(signal.pidfd_send_signal, "pidfd")
    if _fail_listdir:
        _real_listdir = os.listdir
        def listdir(path="."):
            if str(path) == "/proc":
                raise FileNotFoundError(2, "No such file or directory (injected)", "/proc")
            return _real_listdir(path)
        os.listdir = listdir
_log({"start": True, "argv": _argv, "keeper": _keeper, "file": __file__, "listdir_fail": _fail_listdir})
