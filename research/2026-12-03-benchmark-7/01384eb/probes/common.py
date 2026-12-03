"""Shared helpers for the probes. The project is imported from repo/tools through sys.path; nothing in repo/ is edited."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.environ.get("PROBE_TOOLS") or os.path.join(os.path.dirname(HERE), "repo", "tools")
sys.path.insert(0, TOOLS)
ZLEADER = os.path.join(HERE, "zleader.py")
REC_KEEPER = os.path.join(HERE, "rec_keeper.py")

def fresh(name):
    d = os.path.join(os.environ["TMPDIR"], name)
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        os.unlink(os.path.join(d, f))
    return d

def wait_file(path, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if os.path.exists(path) and open(path).read().strip():
            return int(open(path).read())
        time.sleep(0.02)
    raise TimeoutError(path)

def task_states(pid):
    """{tid: state} for every task of pid, or {} when /proc has no such pid (reaped)."""
    try:
        tids = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return {}
    out = {}
    for t in tids:
        try:
            out[t] = open(f"/proc/{pid}/task/{t}/stat").read().rsplit(")", 1)[1].split()[0]
        except OSError:
            pass
    return out

def stat_state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2]
    except OSError:
        return None

def has_live_task(pid):
    return any(s != "Z" for s in task_states(pid).values())

def beat_growing(hb, seconds=0.6):
    a = os.path.getsize(hb) if os.path.exists(hb) else -1
    time.sleep(seconds)
    b = os.path.getsize(hb) if os.path.exists(hb) else -1
    return a, b, b > a

def reap_orphans():
    """As pid 1 of the namespace: reap whatever orphan has exited."""
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            return

def read_log(path):
    return [json.loads(l) for l in open(path)] if os.path.exists(path) else []
