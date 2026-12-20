"""H1: a process whose thread-group leader exited while another thread runs ("Z" in /proc/<pid>/stat) is never
signalled by the Linux subreaper cleanup (_terminate_posix) nor by the supervisor-death sweep (host_keeper._kill_all).

usage: python3 -I h1_leader_exit.py TOOLS_DIR WORKDIR CASE MODE
  CASE: timeout (he._terminate_posix) | killall (host_keeper._kill_all)
  MODE: leader-exit (the condition) | control (same command, main thread stays: state S)
Prints one JSON line. Liveness is read from the heartbeat file, not from /proc's state letter.
"""
import json, os, signal, subprocess, sys, time
tools, workdir, case, mode = sys.argv[1:5]
sys.path.insert(0, tools)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import host_execution as he
import host_keeper

out = {"tools": tools, "case": case, "mode": mode, "pid": os.getpid()}
rec, recording = [], [False]
real_send, real_kill, real_killpg = he.signal.pidfd_send_signal, he.os.kill, he.os.killpg
def send(fd, sig, info=None, flags=0):
    if recording[0]:
        rec.append(["pidfd", common.fd_pid(fd), int(sig), flags])
    return real_send(fd, sig, info, flags)
def kill(pid, sig):
    if recording[0]:
        rec.append(["kill", pid, int(sig)])
    return real_kill(pid, sig)
def killpg(pgid, sig):
    if recording[0]:
        rec.append(["killpg", pgid, int(sig)])
    return real_killpg(pgid, sig)
he.signal.pidfd_send_signal, he.os.kill, he.os.killpg = send, kill, killpg

out["subreaper"] = he._become_subreaper()
hb = os.path.join(workdir, f"hb-{case}-{mode}-{os.getpid()}")
c = subprocess.Popen([sys.executable, "-I", "-c", common.HEART, hb, mode], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
pidfd = os.pidfd_open(c.pid)  # the probe's own handle for cleanup, opened while c is our unreaped child
try:
    ok = common.wait_until(lambda: common.beat(hb) is not None, 10)
    if mode == "leader-exit":
        ok = ok and common.wait_until(lambda: common.stat_state(c.pid) == "Z", 10)
    time.sleep(0.3)
    out["setup_ok"] = ok
    out["before"] = {"state": common.stat_state(c.pid), "tasks": common.tasks(c.pid),
                     "poll": c.poll(), **common.advancing(hb, 0.5)}
    t0 = time.monotonic()
    recording[0] = True
    if case == "timeout":
        out["result"] = list(he._terminate_posix(c, 1.0))
    else:
        host_keeper._kill_all(c)
        out["result"] = "returned"
    recording[0] = False
    out["took_s"] = round(time.monotonic() - t0, 2)
    out["signals"] = rec
    out["c_pid"] = c.pid
    out["after"] = {"state": common.stat_state(c.pid), "tasks": common.tasks(c.pid), "poll": c.poll(),
                    **common.advancing(hb, 1.0)}
finally:
    # cleanup, and the "correct" mechanism: SIGKILL through c's pidfd ends the whole thread group
    recording[0] = False
    try:
        real_send(pidfd, signal.SIGKILL)
        out["cleanup_pidfd_kill"] = "sent"
    except ProcessLookupError:
        out["cleanup_pidfd_kill"] = "ESRCH"
    try:
        out["cleanup_rc"] = c.wait(timeout=10)
    except subprocess.TimeoutExpired:
        out["cleanup_rc"] = "still running"
    out["after_cleanup_heartbeat"] = common.advancing(hb, 0.5)["advancing"]
    os.close(pidfd)
print(json.dumps(out))
