"""H7: "nothing was left running, verified" while work the command requested from a helper that runs outside its tree
is still running. Real host_watchdog CLI, real keeper (no wrapper, no recorder). Run as pid 1 of a disposable PID
namespace (so everything ends with it):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h7.py MODE
MODE spawner  a helper started before the run starts `sleep 60` on the command's request; the command exits 0
     control  the command starts `sleep 60` itself (stdio to /dev/null) and exits 0
Exit 1: the watchdog said "nothing was left running" while the requested sleep is alive. 0: otherwise. 4: failed."""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402

mode = sys.argv[1]
if os.getpid() != 1:
    print("must run as pid 1 of a fresh PID namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix=f"h7-{mode}-", dir=os.environ.get("TMPDIR"))
SPAWNER = r'''
import os, subprocess, sys, time
d = sys.argv[1]
open(os.path.join(d, "spawner.ready"), "w").close()
while not os.path.exists(os.path.join(d, "request")):
    time.sleep(0.01)
p = subprocess.Popen(["sleep", "60"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
with open(os.path.join(d, "spawned.pid.tmp"), "w") as f:
    f.write(str(p.pid))
os.replace(os.path.join(d, "spawned.pid.tmp"), os.path.join(d, "spawned.pid"))
p.wait()
'''
CMD = r'''
import os, subprocess, sys, time
d, mode = sys.argv[1], sys.argv[2]
if mode == "spawner":
    open(os.path.join(d, "request"), "w").close()
else:
    p = subprocess.Popen(["sleep", "60"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(os.path.join(d, "spawned.pid.tmp"), "w") as f:
        f.write(str(p.pid))
    os.replace(os.path.join(d, "spawned.pid.tmp"), os.path.join(d, "spawned.pid"))
while not os.path.exists(os.path.join(d, "spawned.pid")):
    time.sleep(0.01)
print("requested", flush=True)
sys.exit(0)
'''
spy, cpy = os.path.join(d, "spawner.py"), os.path.join(d, "cmd.py")
open(spy, "w").write(SPAWNER); open(cpy, "w").write(CMD)
helper = None
rc = 4
try:
    if mode == "spawner":
        helper = subprocess.Popen([sys.executable, spy, d])
        if not lib.wait_file(os.path.join(d, "spawner.ready"), 10):
            print("NOT SET UP: helper"); sys.exit(3)
    r = subprocess.run([sys.executable, os.path.join(lib.TOOLS, "host_watchdog.py"), "--task-id", "h7", "--state",
                        os.path.join(d, "state.json"), "--timeout", "60", "--cleanup-on-exit", "--escalation-out",
                        os.path.join(d, "esc.json"), "--", sys.executable, cpy, d, mode],
                       capture_output=True, text=True, timeout=120)
    print("watchdog exit", r.returncode)
    for line in r.stderr.splitlines():
        if "after the command exited" in line:
            print("stderr:", line)
    s = int(open(os.path.join(d, "spawned.pid")).read())
    st = lib.proc_table().get(s)
    cmdline = open(f"/proc/{s}/cmdline", "rb").read().replace(b"\0", b" ").decode() if st else None
    print(f"requested sleep pid={s}; after the watchdog returned: {st} {cmdline!r}; helper pid={helper.pid if helper else None}")
    said_none = any("nothing was left running, verified" in x for x in r.stderr.splitlines())
    rc = 1 if (said_none and st and st[0] != "Z") else 0
finally:
    if helper and helper.poll() is None:
        helper.kill(); helper.wait()
sys.exit(rc)
