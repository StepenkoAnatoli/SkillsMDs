"""A keeper wrapper: records every pidfd_send_signal / os.kill / os.killpg the keeper makes (and still sends them; it
runs only inside a disposable PID namespace), then runs host_keeper.main unchanged. REC_LOG names the log file."""
import json, os, signal, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "repo", "tools"))
import host_execution as he
import host_keeper
LOG = os.environ.get("REC_LOG")
def log(row):
    if LOG:
        with open(LOG, "a") as f:
            f.write(json.dumps({"t": time.time(), "who": "keeper", "pid": os.getpid(), **row}) + "\n")
def fd_pid(fd):
    try:
        for line in open(f"/proc/self/fdinfo/{fd}"):
            if line.startswith("Pid:"):
                return int(line.split()[1])
    except OSError:
        return None
real_send, real_kill, real_killpg = signal.pidfd_send_signal, os.kill, os.killpg
def send(fd, sig, info=None, flags=0):
    row = {"call": "pidfd_send_signal", "target_pid": fd_pid(fd), "sig": int(sig), "flags": flags}
    try:
        r = real_send(fd, sig, info, flags); row["outcome"] = "ok"; return r
    except BaseException as e:
        row["outcome"] = type(e).__name__; raise
    finally:
        if int(sig) != 0:
            log(row)
def kill(pid, sig):
    row = {"call": "kill", "target_pid": pid, "sig": int(sig)}
    try:
        r = real_kill(pid, sig); row["outcome"] = "ok"; return r
    except BaseException as e:
        row["outcome"] = type(e).__name__; raise
    finally:
        log(row)
def killpg(pgid, sig):
    row = {"call": "killpg", "target_pid": pgid, "sig": int(sig)}
    try:
        r = real_killpg(pgid, sig); row["outcome"] = "ok"; return r
    except BaseException as e:
        row["outcome"] = type(e).__name__; raise
    finally:
        log(row)
signal.pidfd_send_signal, os.kill, os.killpg = send, kill, killpg
real_sub = he._become_subreaper
def become():
    r = real_sub(); log({"call": "_become_subreaper", "result": r, "proc_ours": he._proc_is_ours()}); return r
he._become_subreaper = become
real_kill_all = host_keeper._kill_all
def kill_all(proc):
    log({"call": "_kill_all", "phase": "start"})
    try:
        return real_kill_all(proc)
    finally:
        log({"call": "_kill_all", "phase": "end"})
host_keeper._kill_all = kill_all
sys.exit(host_keeper.main(sys.argv[1:]))
