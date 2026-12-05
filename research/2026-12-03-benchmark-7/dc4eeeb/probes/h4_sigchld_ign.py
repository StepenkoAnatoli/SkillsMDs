"""H4: the supervisor runs with SIGCHLD ignored, so the kernel reaps the keeper as it dies; finish(done=False) still
treats keeper.returncode None as "unreaped" and kills the keeper's group id, which is then free (or another group's).

Run ONLY as a process of a disposable PID namespace (unshare -U -r -p -f --mount-proc): the real killpg is called.
usage: python3 -I h4_sigchld_ign.py TOOLS_DIR WORKDIR DISPOSITION REUSE
  DISPOSITION: ign (signal.SIG_IGN for SIGCHLD before he.run: the condition) | dfl (SIG_DFL: the neutral control)
  REUSE: reuse (after _wait_unreaped returns in finish, a fresh session leader is given the keeper's pid) | none
"""
import json, os, signal, subprocess, sys, time
tools, workdir, disposition, reuse = sys.argv[1:5]
sys.path.insert(0, tools)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import host_execution as he

assert os.getpid() <= 3, "not in a fresh PID namespace: refusing to run real signals"
d = os.path.join(workdir, f"h4-{disposition}-{reuse}-{time.time_ns()}")
os.makedirs(d)
out = {"disposition": disposition, "reuse": reuse}

# the spawner: a child with SIGCHLD at SIG_DFL that, on request, makes the next pid N and forks a session leader
SPAWNER = r'''
import os, signal, sys, time
signal.signal(signal.SIGCHLD, signal.SIG_DFL)
r, w = int(sys.argv[1]), int(sys.argv[2])
f = os.fdopen(r); kid = None
for line in f:
    word = line.split()
    if word[0] == "spawn":
        with open("/proc/sys/kernel/ns_last_pid", "w") as g:
            g.write(str(int(word[1]) - 1))
        kid = os.fork()
        if kid == 0:
            os.setsid()
            time.sleep(30)
            os._exit(0)
        os.write(w, f"{kid}\n".encode())
    elif word[0] == "status":
        if kid is None:
            os.write(w, b"none\n"); continue
        pid, st = os.waitpid(kid, os.WNOHANG)
        if pid == 0:
            os.write(w, b"running\n")
        else:
            os.write(w, f"ended {os.waitstatus_to_exitcode(st)}\n".encode())
    elif word[0] == "kill":
        if kid is not None:
            try:
                os.kill(kid, signal.SIGKILL); os.waitpid(kid, 0)
            except OSError:
                pass
        os.write(w, b"ok\n")
        break
'''
to_r, to_w = os.pipe(); from_r, from_w = os.pipe()
spawner = subprocess.Popen([sys.executable, "-I", "-c", SPAWNER, str(to_r), str(from_w)], pass_fds=(to_r, from_w))
os.close(to_r); os.close(from_w)
reply = os.fdopen(from_r)
def ask(line):
    os.write(to_w, (line + "\n").encode())
    return reply.readline().strip()

calls = []
real_killpg = he.os.killpg
def killpg(pgid, sig):
    members = [[p, row[0]] for p, row in he._proc_table().items() if row[2] == pgid]
    row = {"pgid": pgid, "sig": int(sig), "proc_entry_exists": os.path.exists(f"/proc/{pgid}"),
           "state": common.stat_state(pgid), "group_members": members,
           "caller": [f"{f.f_code.co_name}:{f.f_lineno}" for f in (sys._getframe(1), sys._getframe(2), sys._getframe(3))]}
    try:
        real_killpg(pgid, sig)
        row["outcome"] = "returned"
    except OSError as e:
        row["outcome"] = type(e).__name__
        raise
    finally:
        calls.append(row)
he.os.killpg = killpg

replacement = {}
real_wait_unreaped = he._wait_unreaped
def wait_unreaped(proc, watch, seconds):
    r = real_wait_unreaped(proc, watch, seconds)
    replacement["keeper_pid"] = proc.pid
    replacement["returned"] = r
    replacement["keeper_returncode_then"] = proc.returncode
    replacement["keeper_state_then"] = common.stat_state(proc.pid)
    if reuse == "reuse":
        new = int(ask(f"spawn {proc.pid}"))
        replacement["pid"] = new
        replacement["reused"] = new == proc.pid
    return r
he._wait_unreaped = wait_unreaped

if disposition == "ign":
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)
code = ("import os, signal, subprocess, sys, time; d = sys.argv[1]\n"
        "g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        "open(os.path.join(d, 'grandchild.pid'), 'w').write(str(g.pid))\n"
        "open(os.path.join(d, 'child.pid'), 'w').write(str(os.getpid()))\n"
        "os.kill(os.getppid(), signal.SIGKILL)\n"
        "time.sleep(60)\n")
t0 = time.monotonic()
try:
    he.run([sys.executable, "-c", code, d], 30, grace_s=1.0)
    out["error"] = None
except he.OutcomeUnknown as e:
    out["error"] = str(e)[:300]
out["took_s"] = round(time.monotonic() - t0, 2)
out["killpg_calls"] = calls
out["replacement"] = replacement
if reuse == "reuse":
    time.sleep(0.3)
    out["replacement_status"] = ask("status")  # "ended -9": SIGKILLed
ask("kill")
spawner.wait() if disposition == "dfl" else None
print(json.dumps(out))
