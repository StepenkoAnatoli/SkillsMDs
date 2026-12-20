# H2: a command whose main thread called pthread_exit while another thread runs shows "Z" in /proc/<pid>/stat;
# _descendants skips it, so no cleanup path signals it.
# usage (as pid 1 of a fresh pid namespace): h2_zombie_leader.py PART VARIANT
#   PART    run | watchdog | direct
#   VARIANT pthread_exit | control   (control: the main thread sleeps instead of exiting)
import json, os, signal, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
sys.path.insert(0, TOOLS)
import host_execution as he

part, variant = sys.argv[1:3]
if os.getpid() != 1:
    print("not pid 1 of a pid namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix="h2-")
pidfile, siglog = os.path.join(d, "cmd.pid"), os.path.join(d, "signals.jsonl")
tail = "ctypes.CDLL(None).pthread_exit(None)" if variant == "pthread_exit" else "time.sleep(600)"
CMD = [sys.executable, "-c",
       "import ctypes, os, threading, time\n"
       "threading.Thread(target=time.sleep, args=(600,)).start()\n"
       f"open({pidfile + '.tmp'!r}, 'w').write(str(os.getpid())); os.replace({pidfile + '.tmp'!r}, {pidfile!r})\n"
       + tail]

# a keeper that records every _signal_process call (pid, signal, sent) and is otherwise the real keeper
wrapper = os.path.join(d, "recording_keeper.py")
with open(wrapper, "w") as f:
    f.write("import json, os, sys\n"
            f"sys.path.insert(0, {TOOLS!r})\n"
            "import host_execution as he\n"
            "real = he._signal_process\n"
            "def rec(pid, start, sig):\n"
            "    sent = real(pid, start, sig)\n"
            f"    with open({siglog!r}, 'a') as f:\n"
            "        f.write(json.dumps({'pid': pid, 'sig': int(sig), 'sent': sent}) + '\\n')\n"
            "    return sent\n"
            "he._signal_process = rec\n"
            "import host_keeper\n"
            "real_kill_all = host_keeper._kill_all\n"
            "def kill_all(proc):\n"
            f"    open({siglog!r}, 'a').write(json.dumps({{'kill_all': 'entered'}}) + '\\n')\n"
            "    real_kill_all(proc)\n"
            f"    open({siglog!r}, 'a').write(json.dumps({{'kill_all': 'returned'}}) + '\\n')\n"
            "host_keeper._kill_all = kill_all\n"
            "sys.exit(host_keeper.main(sys.argv[1:]))\n")


def state(pid):
    """The leader's stat state and the states of its threads; None when the process is gone."""
    try:
        st = open(f"/proc/{pid}/stat").read()
        tasks = {}
        for t in os.listdir(f"/proc/{pid}/task"):
            s = open(f"/proc/{pid}/task/{t}/stat").read()
            tasks[t] = s[s.rindex(")") + 2]
        return {"leader": st[st.rindex(")") + 2], "threads": tasks}
    except OSError:
        return None


def alive(pid):
    s = state(pid)
    return bool(s) and any(v != "Z" for v in s["threads"].values())


def wait_pid():
    for _ in range(500):
        if os.path.exists(pidfile):
            return int(open(pidfile).read())
        time.sleep(0.02)
    print("the command never wrote its pid"); sys.exit(4)


def signals():
    return [json.loads(l) for l in open(siglog)] if os.path.exists(siglog) else []


out = {"part": part, "variant": variant}
if part == "run":
    he.KEEPER = wrapper
    r = he.run(CMD, 3.0, grace_s=1.0)
    pid = int(open(pidfile).read())
    out.update(timed_out=r.timed_out, cleanup=r.cleanup, detail=r.cleanup_detail, returncode=r.returncode)
elif part == "watchdog":
    runner = os.path.join(d, "wd.py")
    with open(runner, "w") as f:
        f.write(f"import sys\nsys.path.insert(0, {TOOLS!r})\nimport host_execution as he\nhe.KEEPER = {wrapper!r}\n"
                "import host_watchdog as wd\nsys.exit(wd.main(sys.argv[1:]))\n")
    log = open(os.path.join(d, "wd.out"), "wb")
    wd = subprocess.Popen([sys.executable, runner, "--task-id", "h2", "--state", os.path.join(d, "state.json"),
                           "--timeout", "120", "--escalation-out", os.path.join(d, "esc.json"), "--", *CMD],
                          stdout=log, stderr=subprocess.STDOUT)
    pid = wait_pid()
    time.sleep(0.5)
    out["before_kill"] = state(pid)
    os.kill(wd.pid, signal.SIGKILL)         # the watchdog (supervisor) dies hard; the keeper sees EOF on CONTROL
    wd.wait()
    time.sleep(10)
    out["watchdog_output_tail"] = open(os.path.join(d, "wd.out"), "rb").read().decode("utf-8", "replace")[-300:]
else:  # direct: this process is the keeper
    out["subreaper"] = he._become_subreaper()
    real = he._signal_process
    calls = []
    def rec(p, start, sig):
        sent = real(p, start, sig)
        calls.append({"pid": p, "sig": int(sig), "sent": sent})
        return sent
    he._signal_process = rec
    proc = subprocess.Popen(CMD, start_new_session=True)
    pid = wait_pid()
    time.sleep(0.5)
    out["before"] = state(pid)
    out["cleanup"], out["detail"] = he._terminate_posix(proc, 1.0)
    he._signal_process = real
    with open(siglog, "w") as f:
        for c in calls:
            f.write(json.dumps(c) + "\n")
out["command_pid"] = pid
out["after"] = state(pid)
out["command_alive_after"] = alive(pid)
out["signal_process_calls"] = signals()
out["signal_process_calls_for_command"] = [c for c in signals() if c.get("pid") == pid]
print(json.dumps(out))
sys.exit(1 if out["command_alive_after"] else 0)   # the namespace's end kills whatever is left
