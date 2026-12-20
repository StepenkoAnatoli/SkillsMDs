"""H3: on a timeout without a subreaper, NOT_VERIFIED is also returned when nothing was signalled, and
Result.cleanup_summary() then writes "process group killed" into the watchdog's terminal reason.

usage (PID 1 of a disposable pid namespace runs the driver as its child; the namespace ends with it):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h3_probe.py MODE
MODE: exited   the command exits at once; a setsid grandchild holds the output pipes past the deadline (the condition)
      running  the same tree, but the command keeps running until the deadline (control: its group has a member)
The keeper is a wrapper (the F1 pattern, he.KEEPER): he._become_subreaper = lambda: False (Linux where prctl fails),
and he.os.killpg / he.os.kill recorded in the keeper process (passed through: only the command's own group, which
the keeper holds unreaped, inside this namespace). The watchdog runs in the driver process (wd.main).
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
mode = sys.argv[1]
if os.getpid() == 1:  # namespace init: run the driver as a child, then end (and with it every process left)
    r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), mode])
    sys.exit(r.returncode)

sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402
import host_watchdog as wd  # noqa: E402

TMP = os.environ.get("TMPDIR") or "/tmp"
work = os.path.join(TMP, f"h3-{mode}-{int(time.time() * 1000)}")
os.makedirs(work)
log = os.path.join(work, "keeper-signals.jsonl")
wrapper = os.path.join(work, "keeper_wrapper.py")
with open(wrapper, "w") as f:
    f.write(f"""import json, os, sys, time
sys.path.insert(0, {TOOLS!r})
import host_execution as he
he._become_subreaper = lambda: False
LOG = {log!r}
def rec(row):
    with open(LOG, "a") as f:
        f.write(json.dumps(row) + "\\n")
real_killpg, real_kill = he.os.killpg, he.os.kill
def killpg(pgid, sig):
    rec({{"t": time.time(), "call": "killpg", "target": pgid, "sig": int(sig)}})
    return real_killpg(pgid, sig)
def kill(pid, sig):
    rec({{"t": time.time(), "call": "kill", "target": pid, "sig": int(sig)}})
    return real_kill(pid, sig)
he.os.killpg, he.os.kill = killpg, kill
rec({{"start": os.getpid()}})
import host_keeper
sys.exit(host_keeper.main(sys.argv[1:]))
""")
he.KEEPER = wrapper
cmd_code = ("import os, subprocess, sys, time; d = sys.argv[1]\n"
            "g = subprocess.Popen([sys.executable, '-c', 'import os, sys, time; os.setsid(); "
            "open(sys.argv[1] + \"/grand.pid\", \"w\").write(str(os.getpid())); time.sleep(300)', d])\n"
            "open(d + '/cmd.pid', 'w').write(str(os.getpid()))\n"
            "while not os.path.exists(d + '/grand.pid'): time.sleep(0.02)\n"
            + ("sys.exit(0)\n" if mode == "exited" else "time.sleep(300)\n"))
state = os.path.join(work, "state.json")
code = wd.main(["--task-id", "h3", "--state", state, "--timeout", "3", "--escalation-out", os.path.join(work, "esc.json"),
                "--", sys.executable, "-c", cmd_code, work])
st = json.load(open(state))
rows = [json.loads(line) for line in open(log)] if os.path.exists(log) else []
cmd_pid = int(open(os.path.join(work, "cmd.pid")).read())
print(json.dumps({"mode": mode, "watchdog_exit": code, "terminal_reason": st.get("terminal_reason"),
                  "keeper_started_with_wrapper": [r["start"] for r in rows if "start" in r],
                  "command_pid": cmd_pid,
                  "nonzero_signals_from_keeper": [r for r in rows if r.get("sig")],
                  "probes_sig0": len([r for r in rows if r.get("sig") == 0])}), flush=True)
