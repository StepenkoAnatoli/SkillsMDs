"""H5 with the scan state produced by real processes (no doctored table). Run ONLY as pid 1 of a disposable pid ns:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h5_real.py TOOLS DIR ORDER
This process is the keeper (subreaper), with a reaped command. Its child Q (ignores SIGTERM) starts P and reaps it,
then exits. P's SIGTERM handler waits for DIR/release, then exits. P's child L handles SIGTERM by sleeping 0.5 s and
writing L.clean. Pids are placed with ns_last_pid: Q=50, P=60, and L=10 (ORDER "low": /proc lists L before Q and P,
as after a pid wraparound) or L=70 (ORDER "natural", the control).
Barrier at the seam he._proc_stat, during the first none_left scan only: right after L's row is read, P is released,
and the scan waits until Q has reaped P and exited (Q's state "Z"), then goes on. Then he._terminate_posix(cmd, 2.0).
Correct: L.clean is written (L gets its grace period)."""
import json
import os
import signal
import subprocess
import sys
import time

if sys.argv[1] in ("q", "p", "l"):  # the processes of the case
    role, d = sys.argv[1], sys.argv[2]

    def put(name, text):
        tmp = os.path.join(d, name + ".tmp")
        open(tmp, "w").write(text)
        os.replace(tmp, os.path.join(d, name))

    def at(last):
        with open("/proc/sys/kernel/ns_last_pid", "w") as f:
            f.write(str(int(last) - 1))

    if role == "q":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        at(sys.argv[3])
        p = subprocess.Popen([sys.executable, "-I", __file__, "p", d, sys.argv[4]])
        put("Q.pid", str(os.getpid()))
        os.waitpid(p.pid, 0)  # Q reaps P
        put("Q.reaped_P", repr(time.time()))
        os._exit(0)
    if role == "p":
        def on_term(s, f):
            put("P.term", repr(time.time()))
            while not os.path.exists(os.path.join(d, "release")):
                time.sleep(0.005)
            os._exit(0)
        signal.signal(signal.SIGTERM, on_term)
        at(sys.argv[3])
        subprocess.Popen([sys.executable, "-I", __file__, "l", d])
        put("P.pid", str(os.getpid()))
        while True:
            time.sleep(60)
    def on_term_l(s, f):
        put("L.term", repr(time.time()))
        time.sleep(0.5)
        put("L.clean", repr(time.time()))
        os._exit(0)
    signal.signal(signal.SIGTERM, on_term_l)
    put("L.pid", str(os.getpid()))
    while True:
        time.sleep(60)

TOOLS, d, order = sys.argv[1:4]
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

assert os.getpid() == 1
os.makedirs(d, exist_ok=True)
for n in os.listdir(d):
    os.unlink(os.path.join(d, n))


def state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2]
    except OSError:
        return None


def wait_file(name, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            t = open(os.path.join(d, name)).read().strip()
            if t:
                return int(t)
        except (OSError, ValueError):
            pass
        time.sleep(0.01)


sends = []
real_pss = signal.pidfd_send_signal


def fd_pid(fd):
    for line in open(f"/proc/self/fdinfo/{fd}"):
        if line.startswith("Pid:"):
            return int(line.split()[1])


def pss(fd, sig, *a, **k):
    if int(sig) != 0:
        sends.append({"pid": fd_pid(fd), "sig": int(sig), "t": time.time()})
    return real_pss(fd, sig, *a, **k)


signal.pidfd_send_signal = pss
out = {"order": order, "subreaper": he._become_subreaper()}
cmd = subprocess.Popen(["true"], start_new_session=True)
cmd.wait()
with open("/proc/sys/kernel/ns_last_pid", "w") as f:
    f.write("49")
Q = subprocess.Popen([sys.executable, "-I", __file__, "q", d, "60", "10" if order == "low" else "70"])
L = wait_file("L.pid")
P = wait_file("P.pid")
out["pids"] = {"cmd": cmd.pid, "Q": Q.pid, "P": P, "L": L}
out["placed"] = [Q.pid, P, L] == [50, 60, 10 if order == "low" else 70]
real_table, real_stat = he._proc_table, he._proc_stat
scan = {"n": 0, "barrier": None}


def table():
    scan["n"] += 1
    try:
        return real_table()
    finally:
        pass


def proc_stat(pid):
    row = real_stat(pid)
    if scan["n"] == 2 and pid == L and scan["barrier"] is None:  # the first none_left scan, L's row just read
        open(os.path.join(d, "release"), "w").close()
        end = time.monotonic() + 5
        while state(Q.pid) != "Z" and time.monotonic() < end:
            time.sleep(0.002)
        scan["barrier"] = {"L_row_returned": row, "Q_state_after": state(Q.pid), "P_exists_after": state(P) is not None}
    return row


he._proc_table, he._proc_stat = table, proc_stat
t0 = time.time()
out["cleanup"] = list(he._terminate_posix(cmd, 2.0))
out["elapsed"] = round(time.time() - t0, 3)
he._proc_table, he._proc_stat = real_table, real_stat
out["barrier"] = scan["barrier"]
who = {Q.pid: "Q", P: "P", L: "L"}
out["sends"] = [[who.get(s["pid"], s["pid"]), s["sig"], round(s["t"] - t0, 3)] for s in sends]
for name in ("P.term", "L.term", "L.clean", "Q.reaped_P"):
    try:
        out[name] = round(float(open(os.path.join(d, name)).read()) - t0, 3)
    except (OSError, ValueError):
        out[name] = None
print(json.dumps(out))
