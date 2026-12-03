"""H4 driver. Run ONLY as pid 1 of a disposable pid namespace with its own /proc:
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I h4_driver.py TOOLS MODE
MODE "reuse": after the command is reaped, the next fork is made to take its pid (ns_last_pid); that process exits
and stays an unreaped zombie child of this process (the keeper). MODE "control": no ns_last_pid write.
Then he._cleanup_after_exit(proc, 1.0) and he._terminate_posix(proc, 1.0).
Exit 3 when the reuse (or, for control, its absence) was not established."""
import json
import os
import signal
import subprocess
import sys
import time

TOOLS, mode = sys.argv[1:3]
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

assert os.getpid() == 1, "must run as pid 1 of a disposable pid namespace"
sent = []
real_pss = signal.pidfd_send_signal


def pss(fd, sig, *a, **k):
    if int(sig) != 0:
        sent.append(int(sig))
    return real_pss(fd, sig, *a, **k)


signal.pidfd_send_signal = pss


def state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        rest = st[st.rindex(")") + 2:].split()
        return rest[0], int(rest[1])
    except OSError:
        return None


out = {"mode": mode, "subreaper": he._become_subreaper()}
proc = subprocess.Popen(["true"], start_new_session=True)
proc.wait()
out["command_pid"], out["command_returncode"] = proc.pid, proc.returncode
if mode == "reuse":
    with open("/proc/sys/kernel/ns_last_pid", "w") as f:
        f.write(str(proc.pid - 1))
z = subprocess.Popen(["true"])
end = time.monotonic() + 5
while (state(z.pid) or ("?",))[0] != "Z" and time.monotonic() < end:
    time.sleep(0.005)
out["z_pid"], out["z_state"] = z.pid, state(z.pid)
out["reused"] = z.pid == proc.pid
if out["reused"] != (mode == "reuse") or (out["z_state"] or ("?",))[0] != "Z":
    print(json.dumps(out))
    sys.exit(3)
t0 = time.monotonic()
out["cleanup_after_exit"] = list(he._cleanup_after_exit(proc, 1.0))
out["cleanup_after_exit_s"] = round(time.monotonic() - t0, 2)
out["z_state_after_first"] = state(z.pid)
t0 = time.monotonic()
out["terminate_posix"] = list(he._terminate_posix(proc, 1.0))
out["terminate_posix_s"] = round(time.monotonic() - t0, 2)
out["z_state_after_second"] = state(z.pid)
out["has_children_after"] = he._has_children()
out["nonzero_signals"] = sent
print(json.dumps(out))
