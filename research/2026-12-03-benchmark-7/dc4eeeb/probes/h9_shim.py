# Installed as _bt_shim.py in a venv. In the keeper only (argv holds host_keeper.py): no subreaper (as on macOS), and
# with H9_MODE=esrch an exit watch that behaves as a macOS kqueue registration refused with ESRCH (available, exited,
# status None: the keeper must reap the command to learn its status). Every start logs a line.
import json, os, sys
_d = sys.prefix
_LOG = open(os.path.join(_d, "LOGPATH")).read().strip()
_argv = getattr(sys, "orig_argv", None) or []
_keeper = any(a.endswith("host_keeper.py") for a in _argv)
_mode = open(os.path.join(_d, "H9_MODE")).read().strip() if os.path.exists(os.path.join(_d, "H9_MODE")) else "none"
if _keeper:
    sys.path.insert(0, open(os.path.join(_d, "TOOLSPATH")).read().strip())
    import host_execution as _he
    _he._become_subreaper = lambda: False
    if _mode == "esrch":
        class _EsrchWatch:
            def __init__(self, proc):
                self.proc, self.available, self.exited, self.status, self._kq = proc, True, True, None, None
            def poll(self):
                return True
            def close(self):
                pass
        _he._ExitWatch = _EsrchWatch
with open(_LOG, "a") as f:
    f.write(json.dumps({"pid": os.getpid(), "argv": _argv, "keeper": _keeper, "mode": _mode if _keeper else None}) + "\n")
