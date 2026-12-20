"""H2 driver. Run ONLY as pid 1 of a disposable pid namespace with its own /proc:

  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h2_driver.py TOOLS DIR CASE [N]

This process acts as the keeper: he._become_subreaper(), then the command in a session of its own, then
he._terminate_posix(command, grace). Every nonzero signal sent through signal.pidfd_send_signal (the name
_signal_shown calls) is recorded with its target pid (from /proc/self/fdinfo) and passed on.

CASE:
  forced        C (Python, default SIGTERM) starts G. Seam: after each SIGTERM, wait (select on the pidfd, at most
                1 s) until the process just signalled has exited, so C is gone before the walk reaches G.
  forced-ctl    the same seam; C ignores SIGTERM (the condition removed: C does not die during the walk).
  natural N     no seam; the command is sh -c 'PY h2_procs.py g DIR G & wait'; N runs; rate of missing G.term.
  natural-ctl N the same with trap "" TERM in sh (sh survives the walk).
  afterscan     C ignores SIGTERM; he._proc_table's first call returns its table, then C starts G2 (SIGUSR1), and
                the earlier table is returned. G2.term must appear.
  afterscan-ctl the same, but G2 is started before the table is read.
"""
import json
import os
import select
import signal
import subprocess
import sys
import time

TOOLS, d, case = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 1
HERE = os.path.dirname(os.path.abspath(__file__))
PROCS = os.path.join(HERE, "h2_procs.py")
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

assert os.getpid() == 1, "must run as pid 1 of a disposable pid namespace"
os.makedirs(d, exist_ok=True)
FORCE = case in ("forced", "forced-ctl")
GRACE = 2.0 if FORCE or case.startswith("afterscan") else 1.0


def fd_pid(fd):
    try:
        for line in open(f"/proc/self/fdinfo/{fd}"):
            if line.startswith("Pid:"):
                return int(line.split()[1])
    except OSError:
        return None


def ppid_of(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return int(st[st.rindex(")") + 2:].split()[1])
    except (OSError, ValueError):
        return None


sends = []
G_PID = [None]
real_send = signal.pidfd_send_signal


def send(fd, sig, info=None, flags=0):
    if int(sig) == 0:
        return real_send(fd, sig, info, flags)
    row = {"pid": fd_pid(fd), "sig": int(sig), "t": time.time()}
    try:
        r = real_send(fd, sig, info, flags)
        row["outcome"] = "returned"
        return r
    except OSError as e:
        row["outcome"] = type(e).__name__
        raise
    finally:
        if FORCE and int(sig) == signal.SIGTERM:
            row["exited_within_1s"] = bool(select.select([fd], [], [], 1.0)[0])
            if G_PID[0]:
                row["G_ppid_after_select"] = ppid_of(G_PID[0])
        sends.append(row)


signal.pidfd_send_signal = send  # the module attribute host_execution reads at each call
out = {"case": case, "subreaper": he._become_subreaper(), "pidfds": he._pidfds(), "grace": GRACE, "runs": []}


def wait_file(name, seconds=10):
    path = os.path.join(d, name)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            text = open(path).read().strip()
            if text:
                return int(text)
        except (OSError, ValueError):
            pass
        time.sleep(0.01)
    return None


def term_time(name):
    try:
        return float(open(os.path.join(d, name + ".term")).read())
    except (OSError, ValueError):
        return None


def one():
    for name in os.listdir(d):
        os.unlink(os.path.join(d, name))
    if case.startswith("natural"):
        trap = "trap '' TERM; " if case == "natural-ctl" else ""
        cmd = ["sh", "-c", f"{trap}{sys.executable} {PROCS} g {d} G & wait"]
    else:
        cmd = [sys.executable, PROCS, "c", d, "ignore" if case in ("forced-ctl", "afterscan", "afterscan-ctl") else "default"]
    proc = subprocess.Popen(cmd, start_new_session=True)
    g = wait_file("G.pid")
    G_PID[0] = g
    c = wait_file("C.pid") if not case.startswith("natural") else proc.pid
    real_table = he._proc_table
    if case.startswith("afterscan"):
        calls = []

        def trigger():
            os.kill(c, signal.SIGUSR1)  # C: this process's own child, unreaped, in this namespace
            return wait_file("G2.pid", 5)

        def table():
            calls.append(1)
            if len(calls) == 1:
                if case == "afterscan-ctl":
                    g2 = trigger()
                    t = real_table()
                else:
                    t = real_table()
                    g2 = trigger()
                run_info["G2"] = g2
                run_info["G2_in_first_table"] = g2 in t
                return t
            return real_table()

        he._proc_table = table
    run_info = {"C": c, "G": g, "G_ppid_before": ppid_of(g)}
    sends.clear()
    t0 = time.time()
    try:
        run_info["cleanup"] = list(he._terminate_posix(proc, GRACE))
    finally:
        he._proc_table = real_table
    run_info["elapsed"] = round(time.time() - t0, 3)
    run_info["sends"] = [{**s, "t": round(s["t"] - t0, 3),
                          "who": {c: "C", g: "G", run_info.get("G2"): "G2"}.get(s["pid"], s["pid"])} for s in sends]
    for name in ("G", "G2"):
        tt = term_time(name)
        run_info[name + "_term_at"] = None if tt is None else round(tt - t0, 3)
    run_info["has_children_after"] = he._has_children()
    return run_info


for i in range(N):
    out["runs"].append(one())
if case.startswith("natural"):
    out["missing_G_term"] = sum(1 for r in out["runs"] if r["G_term_at"] is None)
    out["runs"] = [r for r in out["runs"] if r["G_term_at"] is None][:3] + out["runs"][:1]  # misses first, then one
print(json.dumps(out))
