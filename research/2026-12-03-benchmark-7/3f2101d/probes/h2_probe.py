"""H2: the Linux subreaper cleanup excludes the command's pid from reaping for the whole cleanup, also after the command
was reaped; a keeper child that took that pid and is a zombie is never reaped, _has_children() stays True, and the
cleanup reports FAILED for a tree that is gone.

usage (this process is PID 1 of a disposable pid namespace, and is the keeper stand-in):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h2_probe.py SHAPE FN MODE
SHAPE: direct   the keeper itself forks a child that exits at once and stays a zombie (the hypothesis' counterexample)
       adopted  a helper descendant forks X, then exits; X is adopted by the keeper, and the cleanup's own SIGTERM makes
                it a zombie
FN:    terminate (he._terminate_posix) | exit (he._cleanup_after_exit)
MODE:  reuse    ns_last_pid = command pid - 1 before the fork, so the new process takes the reaped command's pid
       control  ns_last_pid left alone: the new process gets another pid
"""
import json, os, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "repo", "tools"))
import host_execution as he  # noqa: E402

shape, fn_name, mode = sys.argv[1:4]
TMP = os.environ.get("TMPDIR") or "/tmp"
work = os.path.join(TMP, f"h2-{shape}-{fn_name}-{mode}-{int(time.time() * 1000)}")
os.makedirs(work)
out = {"shape": shape, "fn": fn_name, "mode": mode, "me": os.getpid()}


def stat(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        f = st[st.rindex(")") + 2:].split()
        return f[0], int(f[1])
    except OSError:
        return None


def my_children():
    rows = []
    for name in os.listdir("/proc"):
        if name.isdigit():
            s = stat(int(name))
            if s and s[1] == os.getpid():
                rows.append([int(name), s[0]])
    return sorted(rows)


def choose_next(pid):
    if mode == "reuse":
        with open("/proc/sys/kernel/ns_last_pid", "w") as f:
            f.write(str(pid - 1))


out["subreaper"] = he._become_subreaper()
helper = None
if shape == "adopted":
    go, xfile = os.path.join(work, "go"), os.path.join(work, "x.pid")
    code = ("import os, subprocess, sys, time\n"
            "while not os.path.exists(sys.argv[1]): time.sleep(0.01)\n"
            "x = subprocess.Popen(['sleep', '300'])\n"
            "open(sys.argv[2] + '.tmp', 'w').write(str(x.pid)); os.replace(sys.argv[2] + '.tmp', sys.argv[2])\n"
            "os._exit(0)\n")
    helper = subprocess.Popen([sys.executable, "-I", "-c", code, go, xfile])
    time.sleep(0.3)  # the helper is up and polling
proc = he._Child(["true"], start_new_session=True)
out["command_rc"] = proc.wait()  # the command is reaped: its pid is free from here
out["command_pid"] = proc.pid
choose_next(proc.pid)
if shape == "direct":
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    deadline = time.monotonic() + 10
    while (stat(pid) or ("?",))[0] != "Z" and time.monotonic() < deadline:
        time.sleep(0.01)
else:
    open(go, "w").close()
    deadline = time.monotonic() + 10
    while not os.path.exists(xfile) and time.monotonic() < deadline:
        time.sleep(0.01)
    pid = int(open(xfile).read())
    helper.wait()  # the helper's exit: X is re-parented to this process (PID 1 and a subreaper)
    deadline = time.monotonic() + 10
    while (stat(pid) or (None, 0))[1] != os.getpid() and time.monotonic() < deadline:
        time.sleep(0.01)
out["new_pid"] = pid
out["reused"] = pid == proc.pid
out["before"] = {"new_stat": stat(pid), "my_children": my_children()}
fn = he._terminate_posix if fn_name == "terminate" else he._cleanup_after_exit
t0 = time.monotonic()
out["result"] = list(fn(proc, 0.5))
out["seconds"] = round(time.monotonic() - t0, 2)
out["after"] = {"new_stat": stat(pid), "my_children": my_children(), "has_children": he._has_children()}
# cleanup: reap what is left (this process is the namespace's init; its exit ends the rest)
try:
    os.kill(pid, signal.SIGKILL)
except ProcessLookupError:
    pass
try:
    os.waitpid(pid, 0)
except ChildProcessError:
    pass
print(json.dumps(out), flush=True)
