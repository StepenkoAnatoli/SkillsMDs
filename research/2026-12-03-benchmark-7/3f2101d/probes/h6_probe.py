"""H6: _kill_keeper_group's outcome ("denied", "nothing") is stored in run.keeper_kill, and no Result or message but the
"keeper ended before saying whether the command started" one reports it.

usage (PID 1 of a disposable pid namespace runs the driver as its child):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h6_probe.py SCENARIO INJECT
SCENARIO: keeper-killed  the command SIGKILLs its keeper while it runs (R9's case): OutcomeUnknown
          done-ignored   the command exits 0; the keeper (a wrapper) stays alive 2 x grace after "done": a Result
INJECT:   none           control: no injection
          eperm          in the supervisor, inside _kill_keeper_group only: pidfd_send_signal raises EPERM, killpg EPERM
          old-eperm      the same, but the process-group flag gives EINVAL first (a kernel before 6.9), so the group path
                         by id (_signal_group_unreaped -> killpg) is the one refused
The injection is at he.signal.pidfd_send_signal and he.os.killpg (as host_execution looks them up), active only while
the real _kill_keeper_group runs (a wrapper around it sets the gate and records its return value).
"""
import errno, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
scenario, inject = sys.argv[1], sys.argv[2]
if os.getpid() == 1:
    sys.exit(subprocess.run([sys.executable, "-I", os.path.abspath(__file__), scenario, inject]).returncode)

sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

TMP = os.environ.get("TMPDIR") or "/tmp"
work = os.path.join(TMP, f"h6-{scenario}-{inject}-{int(time.time() * 1000)}")
os.makedirs(work)
GRACE = 1.0
gate = {"on": False}
calls, outcomes = [], []
real_send, real_killpg, real_kkg = he.signal.pidfd_send_signal, he.os.killpg, he._kill_keeper_group


def send(fd, sig, info=None, flags=0):
    if gate["on"] and inject != "none" and sig:
        calls.append(["pidfd", int(sig), flags])
        if inject == "old-eperm" and flags:
            raise OSError(errno.EINVAL, "flags (simulated kernel before 6.9)")
        raise PermissionError(errno.EPERM, "injected")
    if gate["on"] and sig:
        calls.append(["pidfd", int(sig), flags, "sent"])
    return real_send(fd, sig, info, flags)


def killpg(pgid, sig):
    if gate["on"] and sig:
        calls.append(["killpg", pgid, int(sig)] + (["refused"] if inject != "none" else ["sent"]))
        if inject != "none":
            raise PermissionError(errno.EPERM, "injected")
    return real_killpg(pgid, sig)


def kill_keeper_group(keeper, watch, keeper_fd):
    gate["on"] = True
    try:
        r = real_kkg(keeper, watch, keeper_fd)
    finally:
        gate["on"] = False
    outcomes.append({"keeper_pid": keeper.pid, "had_keeper_fd": keeper_fd is not None, "outcome": r,
                     "keeper_alive_after": alive(keeper.pid)})
    return r


def alive(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2] != "Z"
    except OSError:
        return False


he.signal.pidfd_send_signal, he.os.killpg, he._kill_keeper_group = send, killpg, kill_keeper_group
out = {"scenario": scenario, "inject": inject}
if scenario == "keeper-killed":
    code = ("import os, signal, subprocess, sys, time; d = sys.argv[1]\n"
            "g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
            "open(os.path.join(d, 'grandchild.pid'), 'w').write(str(g.pid))\n"
            "os.kill(os.getppid(), signal.SIGKILL)\n"
            "time.sleep(60)\n")
    try:
        r = he.run([sys.executable, "-c", code, work], 30, grace_s=GRACE)
        out["result"] = r.__dict__
    except he.OutcomeUnknown as e:
        out["error"] = str(e)
else:
    wrapper = os.path.join(work, "lingering_keeper.py")
    with open(wrapper, "w") as f:
        f.write(f"import sys, time\nsys.path.insert(0, {TOOLS!r})\nimport host_keeper\n"
                f"rc = host_keeper.main(sys.argv[1:])\ntime.sleep({2 * GRACE})  # ignores 'done' for 2 x grace\n"
                "sys.exit(rc)\n")
    he.KEEPER = wrapper
    r = he.run([sys.executable, "-c", "print('ok')"], 30, grace_s=GRACE)
    out["result"] = r.__dict__
out["kill_keeper_group"] = outcomes
out["injected_calls"] = calls
text = json.dumps(out.get("result")) + (out.get("error") or "")
out["text_mentions_refusal"] = any(w in text for w in ("denied", "refused", "EPERM", "nothing was sent to its own"))
print(json.dumps(out), flush=True)
