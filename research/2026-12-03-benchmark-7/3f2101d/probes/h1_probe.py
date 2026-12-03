"""H1: a thread-group leader that exited (SYS_exit) while another thread runs reads "Z" in /proc/PID/stat; the Linux
subreaper cleanup takes it for dead, never signals it, and ends FAILED with the process still running.

usage (as PID 1 of a disposable pid namespace, so everything started here ends with it):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h1_probe.py VARIANT MODE
VARIANT: unit | e2e-timeout | e2e-exit | e2e-crash
MODE:    zombie-leader (the condition) | control (the same multi-threaded process, main thread kept)
Prints one JSON line. The command writes its pid to a file; liveness is read from /proc/<pid>/task/*/stat.
"""
import json, os, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
TMP = os.environ.get("TMPDIR") or "/tmp"
variant, mode = sys.argv[1], sys.argv[2]
work = os.path.join(TMP, f"h1-{variant}-{mode}-{os.getpid()}-{int(time.time() * 1000)}")
os.makedirs(work)
PIDFILE = os.path.join(work, "target.pid")

# The process under test: one extra thread sleeps 300 s; the main thread then ends with the raw exit syscall
# (zombie-leader), or keeps sleeping (control). SYS_exit is 60 on x86_64, 93 on aarch64.
SYS_EXIT = {"x86_64": 60, "aarch64": 93}[os.uname().machine]
TARGET = ("import ctypes, os, sys, threading, time\n"
          "open(sys.argv[1] + '.tmp', 'w').write(str(os.getpid())); os.replace(sys.argv[1] + '.tmp', sys.argv[1])\n"
          "threading.Thread(target=time.sleep, args=(300,)).start()\n"
          + (f"ctypes.CDLL(None).syscall({SYS_EXIT}, 0)\n" if mode == "zombie-leader" else "time.sleep(300)\n"))
# e2e-exit: the command exits 0 and leaves TARGET behind, detached from the output pipes
LEAVER = ("import subprocess, sys\n"
          "subprocess.Popen([sys.executable, '-c', sys.argv[2], sys.argv[1]], stdin=subprocess.DEVNULL,\n"
          "                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
          "import os, time\n"
          "while not os.path.exists(sys.argv[1]): time.sleep(0.02)\n"
          "time.sleep(0.5)\n")  # the driver observes the case before the command exits


def threads(pid):
    """[(tid, state)] for every task of pid, or [] when /proc has no such process."""
    out = []
    try:
        for tid in sorted(os.listdir(f"/proc/{pid}/task"), key=int):
            try:
                st = open(f"/proc/{pid}/task/{tid}/stat").read()
                out.append((int(tid), st[st.rindex(")") + 2]))
            except OSError:
                pass
    except OSError:
        pass
    return out


def running(pid):
    return any(s != "Z" for _, s in threads(pid))


def proc_state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2]
    except OSError:
        return None


def wait_pidfile(seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if os.path.exists(PIDFILE):
            return int(open(PIDFILE).read())
        time.sleep(0.02)
    raise SystemExit(json.dumps({"setup": "the target never wrote its pid"}))


def wait_case(pid, seconds=10):
    """Until the case holds: zombie-leader: stat "Z" with a live thread; control: stat not "Z", 2 threads."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        st, th = proc_state(pid), threads(pid)
        if mode == "zombie-leader" and st == "Z" and any(s != "Z" for _, s in th):
            return {"stat": st, "threads": th}
        if mode == "control" and st and st != "Z" and len(th) >= 2:
            return {"stat": st, "threads": th}
        time.sleep(0.02)
    return None


def gone_within(pid, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not running(pid):
            return True
        time.sleep(0.05)
    return not running(pid)


# The keeper stand-in for the unit variant: becomes a subreaper, starts TARGET, waits for the case, runs
# _terminate_posix, and records every signal host_execution sends (passed through: they go to its own descendants).
UNIT = r'''
import json, os, signal, subprocess, sys, time
sys.path.insert(0, sys.argv[1])
import host_execution as he
target, pidfile, mode = sys.argv[2], sys.argv[3], sys.argv[4]
sent, fd_pid, opened = [], {}, []
real_open, real_send, real_kill = he.os.pidfd_open, he.signal.pidfd_send_signal, he.os.kill
def pidfd_open(pid, flags=0):
    fd = real_open(pid, flags); fd_pid[fd] = pid; opened.append(pid); return fd
def pidfd_send_signal(fd, sig, info=None, flags=0):
    if sig:
        sent.append(["pidfd", fd_pid.get(fd), int(sig)])
    return real_send(fd, sig, info, flags)
def kill(pid, sig):
    if sig:
        sent.append(["kill", pid, int(sig)])
    return real_kill(pid, sig)
he.os.pidfd_open, he.signal.pidfd_send_signal, he.os.kill = pidfd_open, pidfd_send_signal, kill
out = {"subreaper": he._become_subreaper(), "proc_ours": he._proc_is_ours(), "pidfds": he._pidfds()}
proc = he._Child([sys.executable, "-c", target, pidfile], start_new_session=True)
deadline = time.monotonic() + 30
while not os.path.exists(pidfile) and time.monotonic() < deadline:
    time.sleep(0.02)
pid = proc.pid
def state():
    try:
        st = open(f"/proc/{pid}/stat").read(); return st[st.rindex(")") + 2]
    except OSError:
        return None
def live_threads():
    out = []
    try:
        for tid in os.listdir(f"/proc/{pid}/task"):
            try:
                st = open(f"/proc/{pid}/task/{tid}/stat").read()
                if st[st.rindex(")") + 2] != "Z":
                    out.append(int(tid))
            except OSError:
                pass
    except OSError:
        pass
    return out
deadline = time.monotonic() + 10
while time.monotonic() < deadline:
    if (mode == "zombie-leader" and state() == "Z" and live_threads()) or (mode == "control" and state() not in (None, "Z") and len(live_threads()) >= 2):
        break
    time.sleep(0.02)
out["case_before"] = {"stat": state(), "live_threads": live_threads()}
t0 = time.monotonic()
out["result"] = list(he._terminate_posix(proc, 1.0))
out["seconds"] = round(time.monotonic() - t0, 2)
out["signals_sent"] = sent
out["to_target"] = [s for s in sent if s[1] == pid]
out["pidfd_opened_for_target"] = opened.count(pid)
out["after"] = {"stat": state(), "live_threads": live_threads(), "has_children": he._has_children()}
out["pid"] = pid
print(json.dumps(out), flush=True)
# cleanup: SIGKILL through a pidfd opened while it is this process's unreaped child
if state() is not None:
    fd = real_open(pid)
    real_send(fd, signal.SIGKILL)
    os.waitpid(pid, 0)
'''

result = {"variant": variant, "mode": mode, "ns_pid": os.getpid()}
try:
    if variant == "unit":
        p = subprocess.run([sys.executable, "-I", "-c", UNIT, TOOLS, TARGET, PIDFILE, mode],
                           capture_output=True, text=True, timeout=120)
        result["stand_in_rc"] = p.returncode
        result["stand_in"] = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else None
        if p.returncode:
            result["stderr"] = p.stderr[-2000:]
    else:
        state = os.path.join(work, "state.json")
        base = [sys.executable, os.path.join(TOOLS, "host_watchdog.py"), "--task-id", "z", "--state", state,
                "--escalation-out", os.path.join(work, "esc.json")]
        if variant == "e2e-timeout":
            argv = base + ["--timeout", "3", "--", sys.executable, "-c", TARGET, PIDFILE]
        elif variant == "e2e-exit":
            argv = base + ["--timeout", "30", "--cleanup-on-exit", "--", sys.executable, "-c", LEAVER, PIDFILE, TARGET]
        elif variant == "e2e-crash":
            argv = base + ["--timeout", "120", "--", sys.executable, "-c", TARGET, PIDFILE]
        wd = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        pid = wait_pidfile()
        result["target"] = pid
        result["case_before"] = wait_case(pid)
        if variant == "e2e-crash":
            time.sleep(0.5)  # the keeper is in its main loop
            keepers = []
            for name in os.listdir("/proc"):
                if name.isdigit():
                    try:
                        st = open(f"/proc/{name}/stat").read()
                        if int(st[st.rindex(")") + 2:].split()[1]) == wd.pid:
                            keepers.append(int(name))
                    except (OSError, ValueError):
                        pass
            result["keeper"] = keepers
            os.kill(wd.pid, signal.SIGKILL)  # the watchdog: this process's own child
            killed_at = time.monotonic()
            result["watchdog_killed"] = True
            k = keepers[0] if len(keepers) == 1 else None
            while k is not None and proc_state(k) not in (None, "Z") and time.monotonic() - killed_at < 15:
                time.sleep(0.02)
            result["keeper_lived_s_after_watchdog_death"] = round(time.monotonic() - killed_at, 2) if k else None
        out, err = wd.communicate(timeout=120)
        result["watchdog_rc"] = wd.returncode
        result["watchdog_stderr"] = err[-1500:]
        try:
            st = json.load(open(state))
            result["terminal_reason"] = st.get("terminal_reason")
            result["history"] = [h.get("outcome") for h in st.get("history", [])]
        except (OSError, ValueError):
            result["terminal_reason"] = None
        result["after_return"] = {"stat": proc_state(pid), "threads": threads(pid)}
        if variant == "e2e-crash":
            result["gone_within_10s"] = gone_within(pid, 10)
        else:
            result["gone_within_2s"] = gone_within(pid, 2)
        result["after_wait"] = {"stat": proc_state(pid), "threads": threads(pid)}
finally:
    print(json.dumps(result), flush=True)
    # PID 1 of the namespace: its exit ends every process left in it
