"""Shared helpers. Every probe runs as PID 1 of a disposable PID namespace (run_in_ns.sh), so each process it observes
or signals was started by the probe, and everything left dies with the namespace."""
import json, os, signal, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
TOOLS = os.environ.get("HE_TOOLS") or os.path.join(WORK, "repo", "tools")   # base/tools for the base-code control
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

def tmpdir():
    d = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"probe-{os.getpid()}-{time.monotonic_ns()}")
    os.makedirs(d)
    return d

def wait_file(path, seconds=20):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if os.path.exists(path):
            t = open(path).read().strip()
            if t:
                return int(t)
        time.sleep(0.02)
    raise TimeoutError(path)

def running_threads(pid):
    """Task states of pid's threads that are not Z/X: non-empty means the process still runs code."""
    try:
        tasks = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return []
    states = []
    for t in tasks:
        try:
            st = open(f"/proc/{pid}/task/{t}/stat").read()
            states.append(st[st.rindex(")") + 2])
        except OSError:
            pass
    return [s for s in states if s not in "ZX"]

def leader_state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2]
    except OSError:
        return None

def reap_all():
    while True:
        try:
            if os.waitpid(-1, os.WNOHANG)[0] == 0:
                return
        except ChildProcessError:
            return

def finish(out, ok):
    """Print the record and exit 0 when the correct behaviour held, 1 when the hypothesis' failure was observed."""
    out["correct_behaviour_held"] = ok
    print(json.dumps(out, default=str))
    sys.stdout.flush()
    # clean up: every process left is ours (this namespace); SIGKILL them, then exit (the namespace dies with PID 1)
    for name in os.listdir("/proc"):
        if name.isdigit() and int(name) != 1:
            try:
                os.kill(int(name), signal.SIGKILL)
            except OSError:
                pass
    time.sleep(0.2)
    reap_all()
    sys.exit(0 if ok else 1)

def cmd(script, pidfile):
    return [sys.executable, os.path.join(HERE, script), pidfile]
