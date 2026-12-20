"""H3: Linux without a subreaper: a command whose main thread exited while another thread runs is a "Z" row, so
_group_has_members says the group has no member: nothing is signalled and NOT_VERIFIED says no member is left.

usage: python3 -I h3_nosubreaper_leader_exit.py TOOLS_DIR WORKDIR CASE MODE
  CASE: terminate (he._terminate_posix) | exit (he._cleanup_after_exit)
  MODE: leader-exit (the condition) | control (main thread stays)
"""
import json, os, signal, subprocess, sys, time
tools, workdir, case, mode = sys.argv[1:5]
sys.path.insert(0, tools)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import host_execution as he

calls, recording = [], [False]
real_killpg = he.os.killpg
def killpg(pgid, sig):
    if recording[0]:
        calls.append([pgid, int(sig), common.stat_state(pgid)])
    return real_killpg(pgid, sig)
he.os.killpg = killpg
out = {"case": case, "mode": mode, "probe_pid": os.getpid()}
hb = os.path.join(workdir, f"hb3-{case}-{mode}-{os.getpid()}")
c = subprocess.Popen([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "heart.py"), hb, mode],
                     start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    ok = common.wait_until(lambda: common.beat(hb) is not None, 10)
    if mode == "leader-exit":
        ok = ok and common.wait_until(lambda: common.stat_state(c.pid) == "Z", 10)
    time.sleep(0.3)
    he._subreaper = False  # Linux, prctl refused (as the suite forces it, R4/R4b)
    out["setup_ok"] = ok
    out["before"] = {"state": common.stat_state(c.pid), "tasks": common.tasks(c.pid), "poll": c.poll(),
                     "group_has_members": he._group_has_members(c.pid), **common.advancing(hb, 0.5)}
    recording[0] = True
    t0 = time.monotonic()
    fn = he._terminate_posix if case == "terminate" else he._cleanup_after_exit
    out["result"] = list(fn(c, 1.0))
    out["took_s"] = round(time.monotonic() - t0, 2)
    recording[0] = False
    out["killpg_calls"] = calls
    out["after"] = {"state": common.stat_state(c.pid), "tasks": common.tasks(c.pid), "poll": c.poll(),
                    **common.advancing(hb, 1.0)}
finally:
    recording[0] = False
    # cleanup with the mechanism the hypothesis calls correct: the command's group, its pid still unreaped
    if c.poll() is None:
        real_killpg(c.pid, signal.SIGKILL)
        out["cleanup"] = "killpg(c.pid, SIGKILL) while c unreaped"
    out["cleanup_rc"] = c.wait(timeout=10)
    out["after_cleanup_heartbeat"] = common.advancing(hb, 0.5)["advancing"]
print(json.dumps(out))
