"""H6 with a real kernel EPERM (no errno injected): python3 -I h6_real_eperm.py TOOLS MODE
MODE "unpriv": this process (root) starts `sleep 30` in a session of its own and opens its pidfd; a forked child drops
to uid/gid 65534 and runs he._keeper_cleanup(fake_run(pidfd, pgid), "reap", pgid, 0), so pidfd_send_signal with the
process-group flag meets the kernel's permission check. MODE "control": the child keeps root.
The only signal target is that pidfd, bound to this process's own child."""
import errno
import json
import os
import signal
import socket
import subprocess
import sys
import time

TOOLS, mode = sys.argv[1:3]
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

cmd = subprocess.Popen(["sleep", "30"], start_new_session=True)
fd = os.pidfd_open(cmd.pid)
r, w = os.pipe()
child = os.fork()
if child == 0:
    try:
        os.close(r)
        if mode == "unpriv":
            os.setgroups([])
            os.setgid(65534)
            os.setuid(65534)
        calls = []
        real = signal.pidfd_send_signal

        def pss(pfd, sig, info=None, flags=0):
            row = {"sig": int(sig), "flags": flags}
            calls.append(row)
            try:
                res = real(pfd, sig, info, flags)
                row["outcome"] = "returned"
                return res
            except OSError as e:
                row["outcome"] = f"{type(e).__name__} errno={e.errno} ({errno.errorcode.get(e.errno)})"
                raise

        signal.pidfd_send_signal = pss

        class Keeper:
            pid = 0
            returncode = None

        mine, theirs = socket.socketpair()
        theirs.close()
        cr, cw = os.pipe()
        run = he._KeeperRun(Keeper(), cw, he._Reports(mine), None, None, 0.2)
        run.pgid, run.pidfd = cmd.pid, fd
        c, d, rc = he._keeper_cleanup(run, "reap", cmd.pid, 0)
        os.write(w, json.dumps({"uid": os.getuid(), "cleanup": c, "detail": d, "group_signal": run.group_signal,
                                "calls": calls}).encode())
    finally:
        os._exit(0)
os.close(w)
data = b""
while True:
    chunk = os.read(r, 65536)
    if not chunk:
        break
    data += chunk
os.waitpid(child, 0)
out = json.loads(data)
time.sleep(0.2)
out["mode"], out["command_alive_after"] = mode, cmd.poll() is None
if cmd.poll() is None:
    cmd.kill()
cmd.wait()
print(json.dumps(out))
