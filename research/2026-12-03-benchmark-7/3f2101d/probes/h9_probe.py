"""H9: _cleanup_after_exit returns VERIFIED with "a descendant was ending as the check ran" when its first scan missed
a keeper child that the kernel still lists, and Result.exit_cleanup_summary() then says "processes left running were
killed" though nothing was signalled.

usage (PID 1 of a disposable pid namespace runs the keeper stand-in as its child):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h9_probe.py MISSED
MISSED: zombie  the child the first scan omits has already exited (a zombie): the condition
        live    the child the first scan omits is a running sleep: control (the cleanup must kill it)
The stand-in is a subreaper; the command (`true`) has exited and been reaped, as after a normal exit. he._proc_table is
patched for its first call only, to omit the child. Every nonzero pidfd/kill signal is recorded (passed through: its
own child, inside this namespace).
"""
import json, os, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
missed = sys.argv[1]
if os.getpid() == 1:
    sys.exit(subprocess.run([sys.executable, "-I", os.path.abspath(__file__), missed]).returncode)
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

sent, fd_pid = [], {}
real_open, real_send, real_kill = he.os.pidfd_open, he.signal.pidfd_send_signal, he.os.kill
def pidfd_open(pid, flags=0):
    fd = real_open(pid, flags); fd_pid[fd] = pid; return fd
def pidfd_send_signal(fd, sig, info=None, flags=0):
    if sig:
        sent.append(["pidfd", fd_pid.get(fd), int(sig)])
    return real_send(fd, sig, info, flags)
def kill(pid, sig):
    if sig:
        sent.append(["kill", pid, int(sig)])
    return real_kill(pid, sig)
he.os.pidfd_open, he.signal.pidfd_send_signal, he.os.kill = pidfd_open, pidfd_send_signal, kill

out = {"missed": missed, "subreaper": he._become_subreaper()}
proc = he._Child(["true"], start_new_session=True)
proc.wait()  # the command exited normally and was reaped (as the keeper's loop does)
if missed == "zombie":
    other = os.fork()
    if other == 0:
        os._exit(0)
else:
    other = subprocess.Popen(["sleep", "30"]).pid
def state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read(); return st[st.rindex(")") + 2]
    except OSError:
        return None
deadline = time.monotonic() + 5
while state(other) != ("Z" if missed == "zombie" else "S") and time.monotonic() < deadline:
    time.sleep(0.01)
out["other"], out["other_state_before"] = other, state(other)
real_table, n = he._proc_table, []
def table():
    n.append(1)
    t = real_table()
    if len(n) == 1:
        t.pop(other, None)  # the first scan misses it
    return t
he._proc_table = table
cleanup, detail = he._cleanup_after_exit(proc, 0.5)
out["scans"] = len(n)
out["cleanup"], out["detail"] = cleanup, detail
out["summary"] = he.Result(0, "", "", 0.0, False, exit_cleanup=cleanup, exit_cleanup_detail=detail).exit_cleanup_summary()
out["signals_sent"] = sent
out["other_state_after"] = state(other)
out["has_children_after"] = he._has_children()
print(json.dumps(out), flush=True)
