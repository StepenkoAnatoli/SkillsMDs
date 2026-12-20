"""H3 driver.

Linux cases, run ONLY as pid 1 of a disposable pid namespace with its own /proc:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h3_driver.py TOOLS CASE
  linux          a reaped command; he._proc_table's first call takes the real table, then starts z (`true`), waits
                 until z is a zombie (unreaped), and returns the earlier table. he._cleanup_after_exit(proc, 1.0).
  linux-none     the same wrapper; no z (the condition removed).
  linux-inscan   z started and a zombie BEFORE the first table is read (in the scan; the condition removed).
Windows simulation (any process; the Windows APIs are stubs, nothing of Windows runs):
  python3 -I h3_driver.py TOOLS win-sim      he._active_processes answers -1 (query failed), then 0
  python3 -I h3_driver.py TOOLS win-sim-ctl  he._active_processes answers 3, then 0 (the condition removed)
"""
import json
import os
import signal
import subprocess
import sys
import time
import types

TOOLS, case = sys.argv[1:3]
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

out = {"case": case}
sent = []


def record(real, name):
    def call(target, sig, *a, **k):
        if int(sig) != 0:
            sent.append([name, target, int(sig)])
        return real(target, sig, *a, **k)
    return call


def state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2]
    except OSError:
        return None


if case.startswith("linux"):
    assert os.getpid() == 1, "must run as pid 1 of a disposable pid namespace"
    signal.pidfd_send_signal = record(signal.pidfd_send_signal, "pidfd_send_signal")
    os.kill = record(os.kill, "kill")
    os.killpg = record(os.killpg, "killpg")
    out["subreaper"] = he._become_subreaper()
    proc = subprocess.Popen(["true"], start_new_session=True)
    proc.wait()  # the command exited and is reaped, as the keeper's _reap leaves it
    real_table = he._proc_table
    calls, z = [], []

    def start_zombie():
        p = subprocess.Popen(["true"])
        end = time.monotonic() + 5
        while state(p.pid) != "Z" and time.monotonic() < end:
            time.sleep(0.005)
        z.append(p)
        out["z_pid"], out["z_state_when_returned"] = p.pid, state(p.pid)

    def table():
        calls.append(1)
        if len(calls) == 1:
            if case == "linux-inscan":
                start_zombie()
            t = real_table()
            if case == "linux":
                start_zombie()
            out["z_in_first_table"] = bool(z) and z[0].pid in t
            return t
        return real_table()

    he._proc_table = table
    c, d = he._cleanup_after_exit(proc, 1.0)
    he._proc_table = real_table
    out["table_calls"] = len(calls)
    out["z_state_after"] = state(z[0].pid) if z else None
    out["nonzero_signals"] = sent
else:
    seq = [-1, 0] if case == "win-sim" else [3, 0]
    answers = []

    def active(job):
        v = seq[min(len(answers), len(seq) - 1)]
        answers.append(v)
        return v

    k32_calls = []
    k32 = types.SimpleNamespace(TerminateJobObject=lambda job, code: k32_calls.append(["TerminateJobObject", job, code]) or 1)
    he._active_processes = active
    he._win32 = lambda: (None, k32, None, None)
    proc = types.SimpleNamespace(pid=4242, wait=lambda timeout=None: 0)
    c, d = he._cleanup_after_exit_windows(proc, "JOB", 1.0)
    out["active_processes_answers"] = answers
    out["k32_calls"] = k32_calls
out["cleanup"], out["detail"] = c, d
out["summary"] = he.Result(0, "", "", 0.0, False, exit_cleanup=c, exit_cleanup_detail=d).exit_cleanup_summary()
print(json.dumps(out))
