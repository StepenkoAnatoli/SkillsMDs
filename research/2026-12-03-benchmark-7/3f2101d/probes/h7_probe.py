"""H7: without pidfds, the SIGTERM phase of the Linux subreaper cleanup is one sweep over the keeper's own children, so a
grandchild in the command's group never gets SIGTERM: it is SIGKILLed after the grace period, once re-parented.

usage (as PID 1 of a disposable pid namespace):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h7_probe.py MODE
MODE: nopidfd   pidfd_open raises ENOSYS in the keeper stand-in (the condition, as R8 injects it)
      passthru  the same wrapper on pidfd_open, passing through to the real call (mechanism kept, condition removed)
The keeper stand-in (a child of PID 1) becomes a subreaper, starts the command
  sh -c '<python grandchild that writes a marker on SIGTERM> & wait'
waits for the grandchild to be ready, then runs he._terminate_posix(command, 1.0). Every kill and pidfd signal is
recorded (passed through: all go to the stand-in's own descendants).
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
TMP = os.environ.get("TMPDIR") or "/tmp"
mode = sys.argv[1]
work = os.path.join(TMP, f"h7-{mode}-{os.getpid()}-{int(time.time() * 1000)}")
os.makedirs(work)

STAND_IN = r'''
import errno, json, os, signal, subprocess, sys, time
sys.path.insert(0, sys.argv[1])
import host_execution as he
work, mode = sys.argv[2], sys.argv[3]
log, fd_pid = [], {}
real_open, real_send, real_kill = he.os.pidfd_open, he.signal.pidfd_send_signal, he.os.kill
def pidfd_open(pid, flags=0):
    if mode == "nopidfd":
        raise OSError(errno.ENOSYS, "pidfd_open made to fail (a kernel before 5.3, or a seccomp refusal)")
    fd = real_open(pid, flags); fd_pid[fd] = pid; return fd
def pidfd_send_signal(fd, sig, info=None, flags=0):
    if sig:
        log.append([round(time.monotonic(), 3), "pidfd", fd_pid.get(fd), int(sig)])
    return real_send(fd, sig, info, flags)
def kill(pid, sig):
    if sig:
        log.append([round(time.monotonic(), 3), "kill", pid, int(sig)])
    return real_kill(pid, sig)
he.os.pidfd_open, he.signal.pidfd_send_signal, he.os.kill = pidfd_open, pidfd_send_signal, kill
out = {"subreaper": he._become_subreaper(), "pidfds": he._pidfds()}
marker, ready = os.path.join(work, "marker"), os.path.join(work, "grand.pid")
grand = ("import os, signal, sys, time\n"
         "def h(*a):\n"
         "    open(sys.argv[1], 'w').write('SIGTERM'); sys.exit(0)\n"
         "signal.signal(signal.SIGTERM, h)\n"
         "open(sys.argv[2] + '.tmp', 'w').write(str(os.getpid())); os.replace(sys.argv[2] + '.tmp', sys.argv[2])\n"
         "while True: time.sleep(0.05)\n")
script = f"{sys.executable} -c \"$G\" {marker} {ready} & wait"
child = he._Child(["sh", "-c", script], start_new_session=True, env=dict(os.environ, G=grand))
deadline = time.monotonic() + 30
while not os.path.exists(ready) and time.monotonic() < deadline:
    time.sleep(0.02)
g = int(open(ready).read())
st = open(f"/proc/{g}/stat").read(); f = st[st.rindex(")") + 2:].split()
out["setup"] = {"command": child.pid, "grandchild": g, "grand_ppid": int(f[1]), "grand_pgrp": int(f[2]),
                "command_pgrp": os.getpgid(child.pid)}
t0 = time.monotonic()
out["result"] = list(he._terminate_posix(child, 1.0))
out["seconds"] = round(time.monotonic() - t0, 2)
out["signals"] = [[round(t - t0, 3), how, ("command" if pid == child.pid else "grandchild" if pid == g else pid), sig]
                  for t, how, pid, sig in log]
out["marker"] = open(marker).read() if os.path.exists(marker) else None
out["command_rc"] = child.returncode
try:
    os.kill(g, 0); out["grand_after"] = "present"
except ProcessLookupError:
    out["grand_after"] = "gone"
print(json.dumps(out), flush=True)
'''
p = subprocess.run([sys.executable, "-I", "-c", STAND_IN, TOOLS, work, mode], capture_output=True, text=True,
                   timeout=120)
print(p.stdout.strip().splitlines()[-1] if p.stdout.strip() else json.dumps({"rc": p.returncode, "err": p.stderr[-2000:]}))
