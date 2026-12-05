# H4: on Linux with a subreaper every kill path reads /proc; when /proc cannot be listed, the tree survives a timeout
# and the supervisor's death.
# usage: h4_no_proc.py outer ENV PART      (as pid 1 of a fresh pid namespace, with that namespace's /proc mounted)
#   ENV  inject  : keeper wrapper makes os.listdir("/proc") raise FileNotFoundError and _proc_stat return None
#        neutral : the same keeper wrapper, injecting nothing (the mechanism with the condition removed)
#        tmpfs   : no injection; the supervisor and keeper run in a mount namespace with an empty tmpfs on /proc
#        procok  : the same nested mount namespace with /proc left mounted (the tmpfs probe's own control)
#   PART run      : he.run(tree "plain", 3.0, grace_s=1.0)   (the timeout cleanup)
#        watchdog : the watchdog CLI, SIGKILLed mid-run       (the supervisor's death)
import errno, json, os, signal, subprocess, sys, tempfile, time
HERE = os.path.abspath(__file__)
TOOLS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "repo", "tools")


def alive(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2] != "Z"
    except OSError:
        return False


def outer(env, part):
    if os.getpid() != 1:
        print("not pid 1 of a pid namespace"); sys.exit(4)
    d = tempfile.mkdtemp(prefix=f"h4-{env}-{part}-")
    inner = [sys.executable, "-I", HERE, "inner", env, part, d]
    if env in ("tmpfs", "procok"):
        mount = "mount -t tmpfs none /proc && " if env == "tmpfs" else ""
        inner = ["unshare", "--mount", "sh", "-c", mount + "exec \"$@\"", "sh", *inner]
    done = subprocess.run(inner, capture_output=True, text=True, timeout=300)
    try:
        res = json.loads(done.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(json.dumps({"env": env, "part": part, "error": "inner failed", "rc": done.returncode,
                          "stdout": done.stdout[-1500:], "stderr": done.stderr[-1500:]})); sys.exit(4)
    child, grand = int(open(os.path.join(d, "child.pid")).read()), int(open(os.path.join(d, "grandchild.pid")).read())
    res["alive_right_after"] = {"child": alive(child), "grandchild": alive(grand)}
    time.sleep(10)
    res["alive_after_10s"] = {"child": alive(child), "grandchild": alive(grand)}
    res["keeper_log"] = [json.loads(l) for l in open(os.path.join(d, "keeper.log"))] if os.path.exists(
        os.path.join(d, "keeper.log")) else []
    res["inner_stderr_tail"] = done.stderr[-400:]
    print(json.dumps(res))
    sys.exit(1 if any(res["alive_after_10s"].values()) else 0)   # the namespace's end kills what is left


def inner(env, part, d):
    sys.path.insert(0, TOOLS)
    import host_execution as he
    with open(os.path.join(d, "tree.py"), "w") as f:
        from test_watchdog_containment import TREE
        f.write(TREE)
    log = os.path.join(d, "keeper.log")
    inject = env == "inject"
    wrapper = os.path.join(d, "keeper_wrapper.py")
    with open(wrapper, "w") as f:
        f.write(f"""import errno, json, os, sys
sys.path.insert(0, {TOOLS!r})
import host_execution as he
LOG = {log!r}
def note(**k):
    with open(LOG, 'a') as f:
        f.write(json.dumps(k) + '\\n')
note(keeper_proc_listing=sorted(os.listdir('/proc'))[:8], inject={inject!r})
if {inject!r}:
    real_listdir = he.os.listdir
    def listdir(path='.'):
        if str(path) == '/proc':
            raise FileNotFoundError(errno.ENOENT, 'No such file or directory (injected)', '/proc')
        return real_listdir(path)
    he.os.listdir = listdir
    he._proc_stat = lambda pid: None
real_signal = he._signal_process
def sigp(pid, start, sig):
    sent = real_signal(pid, start, sig)
    note(signal_process=[pid, int(sig), sent])
    return sent
he._signal_process = sigp
import host_keeper
real_kill_all = host_keeper._kill_all
def kill_all(proc):
    note(kill_all='entered')
    try:
        real_kill_all(proc)
    except BaseException as e:
        note(kill_all='raised ' + repr(e)[:200])
        raise
    note(kill_all='returned')
host_keeper._kill_all = kill_all
real_report = host_keeper._report
def report(fd, record):
    note(report=record)
    real_report(fd, record)
host_keeper._report = report
rc = host_keeper.main(sys.argv[1:])
note(keeper_main_returned=rc)
sys.exit(rc)
""")
    he.KEEPER = wrapper
    tree = [sys.executable, os.path.join(d, "tree.py"), d, "plain"]
    out = {"env": env, "part": part, "supervisor_proc_entries": len([p for p in os.listdir("/proc") if p.isdigit()])}
    if part == "run":
        r = he.run(tree, 3.0, grace_s=1.0)
        out.update(timed_out=r.timed_out, cleanup=r.cleanup, detail=r.cleanup_detail, returncode=r.returncode)
    else:
        runner = os.path.join(d, "wd.py")
        with open(runner, "w") as f:
            f.write(f"import sys\nsys.path.insert(0, {TOOLS!r})\nimport host_execution as he\nhe.KEEPER = {wrapper!r}\n"
                    "import host_watchdog as wd\nsys.exit(wd.main(sys.argv[1:]))\n")
        wlog = open(os.path.join(d, "wd.out"), "wb")
        wd = subprocess.Popen([sys.executable, runner, "--task-id", "h4", "--state", os.path.join(d, "state.json"),
                               "--timeout", "120", "--escalation-out", os.path.join(d, "esc.json"), "--", *tree],
                              stdout=wlog, stderr=subprocess.STDOUT)
        for _ in range(1500):
            if os.path.exists(os.path.join(d, "grandchild.pid")):
                break
            time.sleep(0.02)
        else:
            out["error"] = "the tree never started"
        time.sleep(0.5)
        os.kill(wd.pid, signal.SIGKILL)
        wd.wait()
        time.sleep(1.0)        # the keeper sees EOF on CONTROL and runs _kill_all
        out["watchdog_output_tail"] = open(os.path.join(d, "wd.out"), "rb").read().decode("utf-8", "replace")[-300:]
    print(json.dumps(out))


if sys.argv[1] == "outer":
    outer(*sys.argv[2:4])
else:
    inner(*sys.argv[2:5])
