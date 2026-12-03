"""H1 driver. Run ONLY as pid 1 of a disposable pid namespace with its own /proc:

  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h1_driver.py TOOLS DIR VARIANT MODE KEEPER

VARIANT: timeout (A: he.run times out), watchdog (B: host_watchdog SIGKILLed), exit (C: cleanup_on_exit),
         nosub (D: cleanup_on_exit, the keeper's _become_subreaper patched to False)
MODE:    exit-main (the condition: zleader's main thread exits, other threads run) or control (it does not)
KEEPER:  rec (the real host_keeper.main in a wrapper that records every nonzero pidfd_send_signal/kill/killpg and
         passes it on) or real (host_execution's own KEEPER, untouched; not allowed with nosub)
Prints one JSON line. Everything the namespace holds dies with this process.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time

TOOLS, d, variant, mode, keeper_kind = sys.argv[1:6]
HERE = os.path.dirname(os.path.abspath(__file__))
ZLEADER = os.path.join(HERE, "zleader.py")
SPAWNER = os.path.join(HERE, "spawner.py")
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

assert os.getpid() == 1, "must run as pid 1 of a disposable pid namespace"
os.makedirs(d, exist_ok=True)
for name in os.listdir(d):
    os.unlink(os.path.join(d, name))
LOG = os.path.join(d, "signals.jsonl")

REC_KEEPER = r'''
import json, os, signal, sys
sys.path.insert(0, TOOLS)
import host_execution as he
def fd_pid(fd):
    try:
        for line in open(f"/proc/self/fdinfo/{fd}"):
            if line.startswith("Pid:"):
                return int(line.split()[1])
    except OSError:
        return None
def log(row):
    with open(LOG, "a") as f:
        f.write(json.dumps(row) + "\n")
def wrap(real, name):
    def call(target, sig, *rest, **kw):
        row = {"keeper": os.getpid(), "fn": name, "target": target, "sig": int(sig), "rest": [repr(x) for x in rest],
               "kw": {k: repr(v) for k, v in kw.items()}}
        if name == "pidfd_send_signal":
            row["pid"] = fd_pid(target)
        try:
            r = real(target, sig, *rest, **kw)
            row["outcome"] = "returned"
            return r
        except OSError as e:
            row["outcome"] = type(e).__name__
            raise
        finally:
            if int(sig) != 0:
                log(row)
    return call
signal.pidfd_send_signal = wrap(signal.pidfd_send_signal, "pidfd_send_signal")
os.kill = wrap(os.kill, "kill")
os.killpg = wrap(os.killpg, "killpg")
if NOSUB:
    he._become_subreaper = lambda: False
import host_keeper, time
def event(name, **kw):
    with open(LOG + ".events", "a") as f:
        f.write(json.dumps({"keeper": os.getpid(), "event": name, "t": time.time(), **kw}) + "\n")
for mod, name in ((host_keeper, "_kill_all"), (he, "_terminate_posix"), (he, "_cleanup_after_exit")):
    def make(real, name):
        def call(*a, **k):
            event(name + " start")
            r = real(*a, **k)
            event(name + " end", result=repr(r)[:300])
            return r
        return call
    setattr(mod, name, make(getattr(mod, name), name))
sys.exit(host_keeper.main(sys.argv[1:]))
'''

fake = None
if keeper_kind == "rec":
    fake = os.path.join(d, "rec_keeper.py")
    with open(fake, "w") as f:
        f.write(f"TOOLS = {TOOLS!r}\nLOG = {LOG!r}\nNOSUB = {variant == 'nosub'!r}\n" + REC_KEEPER)
    he.KEEPER = fake
elif variant == "nosub":
    raise SystemExit("nosub needs the wrapper keeper")


def state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2]
    except OSError:
        return None


def stat_row(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        rest = st[st.rindex(")") + 2:].split()
        return {"state": rest[0], "ppid": int(rest[1]), "pgrp": int(rest[2])}
    except OSError:
        return None


def tasks(pid):
    out = {}
    try:
        for tid in sorted(os.listdir(f"/proc/{pid}/task"), key=int):
            out[tid] = state(f"{pid}/task/{tid}")
    except OSError:
        return None
    return out


def hb():
    try:
        return int(open(os.path.join(d, "heartbeat")).read())
    except (OSError, ValueError):
        return None


def wait_file(name, seconds):
    path = os.path.join(d, name)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            text = open(path).read().strip()
            if text:
                return int(text)
        except (OSError, ValueError):
            pass
        time.sleep(0.02)
    return None


out = {"variant": variant, "mode": mode, "keeper": keeper_kind, "kernel": os.uname().release}


def observe_pre():
    """Before the cleanup: the precondition (exit-main: leader 'Z' while the heartbeat advances)."""
    pid = wait_file("z.pid", 10)
    out["z_pid"] = pid
    if pid is None:
        return
    end = time.monotonic() + 5
    while time.monotonic() < end and hb() is None:
        time.sleep(0.02)
    while time.monotonic() < end and mode == "exit-main" and state(pid) != "Z":
        time.sleep(0.02)
    h1 = hb()
    time.sleep(0.4)
    h2 = hb()
    out["pre"] = {"stat": stat_row(pid), "tasks": tasks(pid), "heartbeat": [h1, h2],
                  "advancing": h1 is not None and h2 is not None and h2 > h1}


def observe_post(wait_s):
    pid = out.get("z_pid")
    h1 = hb()
    time.sleep(wait_s)
    h2 = hb()
    out["post"] = {"stat": stat_row(pid) if pid else None, "tasks": tasks(pid) if pid else None,
                   "heartbeat": [h1, h2], "advancing": h1 is not None and h2 is not None and h2 > h1}


def signals():
    rows = []
    if os.path.exists(LOG):
        rows = [json.loads(line) for line in open(LOG)]
    pid = out.get("z_pid")
    out["nonzero_signals_recorded"] = rows
    out["keeper_events"] = [json.loads(line) for line in open(LOG + ".events")] if os.path.exists(LOG + ".events") else []
    out["nonzero_signals_to_z"] = [r for r in rows if r.get("pid") == pid or r.get("target") == pid
                                   or (r["fn"] == "killpg" and pid is not None and r.get("target") == (stat_row(pid) or {}).get("pgrp"))]


try:
    if variant in ("timeout", "exit", "nosub"):
        pre = threading.Thread(target=observe_pre)
        pre.start()
        if variant == "timeout":
            cmd = [sys.executable, ZLEADER, d, mode]
            t0 = time.monotonic()
            r = he.run(cmd, 3.0, grace_s=1.0)
        else:
            cmd = [sys.executable, SPAWNER, d, mode, ZLEADER]
            t0 = time.monotonic()
            r = he.run(cmd, 10.0, grace_s=1.0, cleanup_on_exit=True)
        out["run_s"] = round(time.monotonic() - t0, 2)
        pre.join(15)
        out["result"] = {"returncode": r.returncode, "timed_out": r.timed_out, "cleanup": r.cleanup,
                         "cleanup_detail": r.cleanup_detail, "exit_cleanup": r.exit_cleanup,
                         "exit_cleanup_detail": r.exit_cleanup_detail}
        out["summary"] = r.cleanup_summary() if r.timed_out else (r.exit_cleanup_summary() if r.exit_cleanup else "")
        if variant != "timeout":
            try:
                out["spawner"] = open(os.path.join(d, "spawner.result")).read()
            except OSError:
                out["spawner"] = None
        observe_post(1.0)
    elif variant == "watchdog":
        wrap = os.path.join(d, "wd_wrap.py")
        with open(wrap, "w") as f:
            f.write("import sys\n"
                    f"sys.path.insert(0, {TOOLS!r})\n"
                    "import host_execution\n"
                    "if sys.argv[1] != 'real':\n"
                    "    host_execution.KEEPER = sys.argv[1]\n"
                    "import host_watchdog\n"
                    "sys.exit(host_watchdog.main(sys.argv[2:]))\n")
        err = open(os.path.join(d, "watchdog.stderr"), "w")
        wd = subprocess.Popen([sys.executable, wrap, fake or "real", "--task-id", "h1b", "--state",
                               os.path.join(d, "state.json"), "--timeout", "60", "--", sys.executable, ZLEADER, d, mode],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err)
        observe_pre()
        pid = out.get("z_pid")
        keeper = (stat_row(pid) or {}).get("ppid") if pid else None
        out["keeper_pid"], out["watchdog_pid"] = keeper, wd.pid
        out["keeper_cmdline"] = open(f"/proc/{keeper}/cmdline").read().replace("\0", " ")[:200] if keeper else None
        out["watchdog_killed_at"] = time.time()
        os.kill(wd.pid, signal.SIGKILL)  # the probe's own child, inside this namespace
        wd.wait()
        t0 = time.monotonic()
        beats = []
        while time.monotonic() - t0 < 10:
            beats.append([round(time.monotonic() - t0, 1), hb()])
            time.sleep(1.0)
        out["beats_after_watchdog_killed"] = beats
        out["keeper_state_at_10s"] = state(keeper) if keeper else None
        observe_post(1.0)
    signals()
finally:
    pid = out.get("z_pid")
    if pid and pid != 1:
        try:
            os.kill(pid, signal.SIGKILL)  # inside this namespace; the namespace's end would kill it anyway
        except OSError:
            pass
    print(json.dumps(out))
