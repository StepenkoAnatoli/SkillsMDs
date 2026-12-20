"""H6: with --cleanup-on-exit, a process started on the command's request by a process outside the command's tree is
left running while the watchdog prints "nothing was left running, verified".

Run as pid 1 of a fresh user+PID namespace (run_ns.sh); every process is the probe's own and dies with pid 1.
argv: MODE
  external : a spawner (this harness's child, outside the watchdog's tree) starts `sleep 60` per FIFO line; the
             command writes one line, waits for the pid file, exits 0.
  control  : the command starts `sleep 60` itself (start_new_session, a descendant in its tree) and exits 0.
"""
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nslib  # noqa: E402

nslib.require_namespace()
mode = sys.argv[1]
d = tempfile.mkdtemp(prefix="h6-")
fifo, pidfile = os.path.join(d, "spawn.fifo"), os.path.join(d, "sleep.pid")
os.mkfifo(fifo)
SPAWNER = f"""import os, subprocess
while True:
    with open({fifo!r}) as f:
        for line in f:
            p = subprocess.Popen(["sleep", "60"])
            tmp = {pidfile!r} + ".tmp"
            open(tmp, "w").write(str(p.pid))
            os.replace(tmp, {pidfile!r})
"""
WAIT = f"""
import os, time
end = time.monotonic() + 10
while not os.path.exists({pidfile!r}) and time.monotonic() < end:
    time.sleep(0.01)
print("command: sleep pid", open({pidfile!r}).read())
"""
if mode == "external":
    code = f"open({fifo!r}, 'w').write('go\\n')\n" + WAIT
else:
    # probe-defect fix (first control run): the sleep held the command's output pipes, which made the run a timeout;
    # its stdio now goes to /dev/null, as the external spawner's sleep's does not touch the command's pipes either
    code = (f"import subprocess, os\np = subprocess.Popen(['sleep', '60'], start_new_session=True, "
            f"stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
            f"tmp = {pidfile!r} + '.tmp'\nopen(tmp, 'w').write(str(p.pid))\nos.replace(tmp, {pidfile!r})\n" + WAIT)
spawner = subprocess.Popen([sys.executable, "-c", SPAWNER]) if mode == "external" else None
out = {"mode": mode}
try:
    wd = subprocess.run([sys.executable, os.path.join(nslib.REPO_TOOLS, "host_watchdog.py"), "--task-id", "h6",
                         "--state", os.path.join(d, "state.json"), "--timeout", "30", "--cleanup-on-exit", "--",
                         sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    out["watchdog_exit"] = wd.returncode
    out["watchdog_stderr"] = wd.stderr.strip().splitlines()[-3:]
    out["watchdog_stdout_tail"] = wd.stdout.strip()[-200:]
    sleep_pid = int(open(pidfile).read()) if os.path.exists(pidfile) else None
    out["sleep_pid"] = sleep_pid
    if sleep_pid:
        stat = None
        try:
            stat = open(f"/proc/{sleep_pid}/stat").read().rsplit(")", 1)[1].split()[:3]
        except OSError:
            pass
        out["sleep_state_ppid_pgrp"] = stat
        out["sleep_cmdline"] = open(f"/proc/{sleep_pid}/cmdline").read().replace("\0", " ") if stat else None
        out["sleep_alive"] = bool(stat) and stat[0] != "Z"
finally:
    if spawner is not None:
        spawner.kill()
        spawner.wait()
nslib.dump(out)
