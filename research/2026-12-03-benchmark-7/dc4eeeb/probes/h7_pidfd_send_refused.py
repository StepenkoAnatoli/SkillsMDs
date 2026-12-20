"""H7: pidfd_open works but pidfd_send_signal is refused (EPERM): _pidfds() says True, _unreaped() says "unreaped" on
every EPERM, every signal fails silently, and nothing is killed; the by-pid branch, which would work, is not taken.

usage: python3 -I h7_pidfd_send_refused.py TOOLS_DIR MODE
  MODE: seccomp  - a real seccomp filter on this process (and its children) returns EPERM for pidfd_send_signal (424)
        inject   - he.signal.pidfd_send_signal wrapped to raise PermissionError(EPERM)
        nopidfd  - control: he.os.pidfd_open raises ENOSYS (the suite's R8 injection)
        none     - neutral control: nothing changed
"""
import ctypes, errno, json, os, signal, struct, subprocess, sys, time, types
tools, mode = sys.argv[1:3]
sys.path.insert(0, tools)
import host_execution as he
import host_keeper

out = {"mode": mode}
libc = ctypes.CDLL(None, use_errno=True)
def seccomp_refuse_pidfd_send_signal():
    insns = [(0x20, 0, 0, 4), (0x15, 0, 3, 0xC000003E), (0x20, 0, 0, 0), (0x15, 0, 1, 424),
             (0x06, 0, 0, 0x00050000 | errno.EPERM), (0x06, 0, 0, 0x7FFF0000)]
    buf = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *i) for i in insns))
    class Prog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]
    prog = Prog(len(insns), ctypes.cast(buf, ctypes.c_void_p))
    if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), "no_new_privs")
    if libc.prctl(22, 2, ctypes.byref(prog), 0, 0) != 0:  # PR_SET_SECCOMP, SECCOMP_MODE_FILTER
        raise OSError(ctypes.get_errno(), "seccomp")
    return buf, prog
if mode == "seccomp":
    keep = seccomp_refuse_pidfd_send_signal()
elif mode == "inject":
    def refuse(*a, **k):
        raise PermissionError(errno.EPERM, "pidfd_send_signal refused (injected)")
    he.signal.pidfd_send_signal = refuse
elif mode == "nopidfd":
    def nosys(pid, flags=0):
        raise OSError(errno.ENOSYS, "pidfd_open made to fail")
    he.os.pidfd_open = nosys

# what this process's kernel now answers, observed directly (not through the module's names)
fd = os.pidfd_open(os.getpid()) if mode != "nopidfd" else None
if fd is not None:
    try:
        signal.pidfd_send_signal(fd, 0); out["raw_pidfd_send_signal_self_0"] = "ok"
    except OSError as e:
        out["raw_pidfd_send_signal_self_0"] = errno.errorcode[e.errno]
    os.close(fd)
out["_pidfds()"] = he._pidfds()
out["subreaper"] = he._become_subreaper()
child = subprocess.Popen(["sleep", "30"], start_new_session=True)
time.sleep(0.2)
t0 = time.monotonic()
out["terminate"] = list(he._terminate_posix(child, 1.0))
out["terminate_took_s"] = round(time.monotonic() - t0, 2)
out["child_alive_after_terminate"] = child.poll() is None
if child.poll() is None:  # the supervisor's fallback through the command's pidfd, as _signal_command_group does it
    run = types.SimpleNamespace(pidfd=os.pidfd_open(child.pid) if mode != "nopidfd" else None, pgid=child.pid)
    out["signal_command_group"] = he._signal_command_group(run, signal.SIGKILL)
    time.sleep(0.3)
    out["child_alive_after_fallback"] = child.poll() is None
    if run.pidfd is not None:
        os.close(run.pidfd)
if child.poll() is None:  # the supervisor's death: the keeper's sweep
    t0 = time.monotonic()
    host_keeper._kill_all(child)
    out["kill_all_took_s"] = round(time.monotonic() - t0, 2)
    out["child_alive_after_kill_all"] = child.poll() is None
if child.poll() is None:
    os.kill(child.pid, signal.SIGKILL)  # cleanup by pid: our own unreaped child (kill(2) is not filtered)
out["child_rc"] = child.wait(timeout=10)
print(json.dumps(out))
