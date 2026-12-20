"""H8: _signal_command_group's outcome text says what was done.
usage: python3 -I h8_group_signal_text.py TOOLS_DIR CASE
  a-inject   flagged pidfd_send_signal raises PermissionError (injected); command alive      -> expect "unavailable"
  a-ctl      same, no injection                                                              -> "sent"
  a-uid      real EPERM: the sender drops to uid 65534, the command runs as root (needs real root, PID namespace)
  b-uid      real partial: leader uid 65534, member root, sender uid 65534 -> "sent", member alive?
  b-ctl      leader and member both uid 65534                                   -> "sent", member dead
  c          he.Result raises after finish()                                    -> OutcomeUnknown text?
  c-ctl      he._Tail.join raises before finish()                               -> OutcomeUnknown text?
"""
import errno, json, os, signal, subprocess, sys, time, types
tools, case = sys.argv[1:3]
sys.path.insert(0, tools)
import host_execution as he
out = {"case": case}

def state(pid):
    try:
        s = open(f"/proc/{pid}/stat").read(); r = s[s.rindex(")") + 2:].split()
        return r[0]
    except OSError:
        return None
def uid(pid):
    try:
        return [l.split()[1] for l in open(f"/proc/{pid}/status") if l.startswith("Uid:")][0]
    except OSError:
        return None

if case in ("a-inject", "a-ctl"):
    real = he.signal.pidfd_send_signal
    if case == "a-inject":
        def send(fd, sig, info=None, flags=0):
            if flags:
                raise PermissionError(errno.EPERM, "group signal refused (injected)")
            return real(fd, sig, info, flags)
        he.signal.pidfd_send_signal = send
    cmd = subprocess.Popen(["sleep", "30"], start_new_session=True)
    run = types.SimpleNamespace(pidfd=os.pidfd_open(cmd.pid), pgid=cmd.pid)
    o = he._signal_command_group(run, signal.SIGKILL)
    time.sleep(0.3)
    out.update(outcome=o, text=he.GROUP_SIGNAL_TEXT[o].format(pgid=cmd.pid), pidfd_valid=os.fstat(run.pidfd) is not None,
               command_running=cmd.poll() is None)
    if cmd.poll() is None:
        cmd.kill()
    cmd.wait()
elif case in ("a-uid", "b-uid", "b-ctl"):
    assert os.getuid() == 0 and os.getpid() <= 3, "needs real root in a fresh PID namespace"
    # the command: a group leader L that starts a member M, then L (and M in b-ctl) drop to uid 65534
    L_SRC = r'''
import os, sys, time, subprocess
case = sys.argv[1]
drop = "import os, time\nos.setresgid(65534, 65534, 65534); os.setresuid(65534, 65534, 65534)\n" if case == "b-ctl" else "import time\n"
m = subprocess.Popen([sys.executable, "-I", "-c", drop + "time.sleep(30)"])
print(m.pid, flush=True)
if case in ("b-uid", "b-ctl"):
    os.setresgid(65534, 65534, 65534); os.setresuid(65534, 65534, 65534)
print("ready", flush=True)
time.sleep(30)
'''
    L = subprocess.Popen([sys.executable, "-I", "-c", L_SRC, case], start_new_session=True, stdout=subprocess.PIPE, text=True)
    m_pid = int(L.stdout.readline()); L.stdout.readline()
    time.sleep(0.3)
    fd = os.pidfd_open(L.pid)  # opened while L is this process's unreaped child, as the keeper opens it
    r, w = os.pipe()
    sender = os.fork()
    if sender == 0:  # the supervisor's side, as an unprivileged user
        os.close(r)
        os.setresgid(65534, 65534, 65534); os.setresuid(65534, 65534, 65534)
        run = types.SimpleNamespace(pidfd=fd, pgid=L.pid)
        o = he._signal_command_group(run, signal.SIGKILL)
        os.write(w, o.encode()); os._exit(0)
    os.close(w)
    o = os.read(r, 100).decode(); os.waitpid(sender, 0)
    time.sleep(0.5)
    out.update(outcome=o, text=he.GROUP_SIGNAL_TEXT[o].format(pgid=L.pid),
               uids={"leader": uid(L.pid), "member": uid(m_pid)},
               leader_rc=L.poll(), member_state=state(m_pid))
    for p in (m_pid,):
        try: os.kill(p, signal.SIGKILL)
        except OSError: pass
    if L.poll() is None:
        L.kill()
    L.wait()
elif case in ("c", "c-ctl"):
    if case == "c":
        class Boom(he.Result):
            def __init__(self, *a, **k):
                raise RuntimeError("Result construction failed (injected)")
        he.Result = Boom
    else:
        real_join = he._Tail.join
        def join(self, seconds):
            raise RuntimeError("reader join failed (injected, before finish)")
        he._Tail.join = join
    try:
        res = he.run(["sleep", "0.2"], 10, grace_s=1.0)
        out["returned"] = repr(res)[:200]
    except he.OutcomeUnknown as e:
        out["OutcomeUnknown"] = str(e)
        out["says_without_a_pidfd"] = "without a pidfd for the command" in str(e)
print(json.dumps(out))
