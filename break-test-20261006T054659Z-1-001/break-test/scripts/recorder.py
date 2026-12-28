# $S/recorder.py: installed into a venv as _bt_shim.py (shim_venv); records, never sends a nonzero signal
import errno, json, operator, os, signal, sys, time
LOG = os.environ.get("SIGNAL_LOG") or open(os.path.join(sys.prefix, "LOGPATH")).read().strip()
_fstat, _open, _read, _write, _close, _listdir = os.fstat, os.open, os.read, os.write, os.close, os.listdir  # kept, all nine: a
_getpid, _getpgrp, _time = os.getpid, os.getpgrp, time.time  # test can put a stand-in in the place of any while the code signals
try:
    _fd = os.open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)    # one write per line
    _id = _fstat(_fd)[1:3]
except OSError:
    _fd = _id = None                   # every line is then reported lost; the wrappers are installed all the same
def _logfd():                          # code that closes every descriptor can have given that number to a file of its own
    global _fd
    try:
        if _fstat(_fd)[1:3] == _id:
            return _fd
    except (OSError, TypeError):
        pass
    fd = _open(LOG, os.O_WRONLY | os.O_APPEND)
    if _fstat(fd)[1:3] != _id:
        _close(fd)
        raise OSError("the log is another file now")
    _fd = fd
    return fd
_waitid = getattr(os, "waitid", None)  # taken before any shim removes it
def _negative_killpg():                # what this libc does with killpg(-id): found once, before any wrapper
    try:
        os.killpg(-os.getpid(), 0)     # signal 0 delivers nothing; a pass-through libc makes it kill(own pid, 0)
        return "pid"
    except OSError as e:
        return "invalid" if e.errno == errno.EINVAL else "unresolved"
NEGATIVE_KILLPG = _negative_killpg()
def _log(row):                         # never raises and holds no lock: a lost line is reported, not passed on
    try:
        line = (json.dumps({"pid": _getpid(), **row}) + "\n").encode()
        if _write(_logfd(), line) == len(line):
            return
        problem = "a short write"
    except Exception as e:
        problem = repr(e)
    try:
        _close(_open(LOG + ".incomplete", os.O_WRONLY | os.O_CREAT, 0o644))
    except Exception:
        pass
    try:
        _write(2, f"signal recorder: a line was lost ({problem})\n".encode())
    except Exception:
        pass
def _child_state(pid):                 # one pid, as the sender's child, without reaping; None where waitid is missing
    if _waitid is None or pid <= 0:
        return None
    try:
        info = _waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        return "child-exited" if info else "child-no-exit-seen"
    except ChildProcessError:
        return "not-our-child"
    except Exception as e:
        return type(e).__name__
def _target_kind(mechanism, target):  # what kill/killpg's target means, and the group id it names, if any
    if mechanism == "kill":
        if target > 0:
            return "pid", None
        if target == 0:
            return "own-group", _getpgrp()
        if target == -1:
            return "broadcast", None
        return "group", -target
    if target == 1:                                                      # killpg: libc calls kill(-target)
        return "broadcast", None
    if target > 1:
        return "group", target
    if target == 0:
        return "own-group", _getpgrp()
    return NEGATIVE_KILLPG, None                                         # invalid, pid or unresolved (this libc)
def _group_members(pgid):              # processes this /proc shows in group pgid; None without /proc
    try:
        names, rows = _listdir("/proc"), []
    except OSError:
        return None
    if "self" not in names:
        return None
    for name in names:
        if name.isdigit():
            try:
                fd = _open(f"/proc/{name}/stat", os.O_RDONLY)
                try:
                    fields = _read(fd, 4096).rsplit(b")", 1)[1].split()  # state, ppid, pgrp, ...
                finally:
                    _close(fd)
            except OSError:
                continue                                              # ended during the scan
            if int(fields[2]) == pgid:
                rows.append([int(name), int(fields[1]), fields[0].decode()])
    return rows
def _wrap(real, mechanism):
    def call(target, sig, *rest, **kw):
        row = {"t": _time(), "mechanism": mechanism, "target": None, "signal": None, "outcome": "not sent"}
        f, where = sys._getframe(1), []
        while f is not None and len(where) < 4:
            where.append(f"{os.path.basename(f.f_code.co_filename)}:{f.f_lineno}"); f = f.f_back
        row["caller"] = where
        try:
            target, sig = operator.index(target), operator.index(sig)   # once: only these integers are passed on
            row.update(target=target, signal=sig)
            if mechanism != "pidfd":                                     # a pidfd target is a descriptor
                kind, group = _target_kind(mechanism, target)
                row["target_kind"] = kind
                if kind in ("pid", "unresolved"):                          # one process, or possibly one
                    row["child_state"] = _child_state(abs(target))
                elif group is not None:                                  # group or own-group
                    row.update(group=group, group_members=_group_members(group),
                               leader_child_state=_child_state(group))
            if sig == 0:                                                 # asks whether the target exists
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
_log({"argv": getattr(sys, "orig_argv", None), "file": __file__, "still_present": [],
      "negative_killpg": NEGATIVE_KILLPG})
