"""H4 (structure only, on Linux): without a subreaper the keeper learns the exit from its exit watch, but its loop
selects only on [control, wake_r]; if the watch becomes readable after the SIGCHLD wake-up (as a NOTE_EXIT posted after
SIGCHLD would on macOS), the exit report waits for select's 1.0 s timeout.

usage (PID 1 of a disposable pid namespace runs the driver as its child):
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/h4_probe.py WATCH CMD_SLEEP TIMEOUT
WATCH: late  he._ExitWatch replaced in the keeper: it wraps the real (waitid) watch, and reports the exit only 50 ms after
             the first poll that saw it (a late NOTE_EXIT)
       real  the same wrapper with no lateness (mechanism kept, condition removed)
CMD_SLEEP: seconds the command sleeps before it exits; TIMEOUT: he.run's timeout
The keeper is a wrapper (he.KEEPER) with he._become_subreaper = lambda: False; it logs when it sends the exit report.
This runs on Linux: the kqueue code is NOT run (Linux Python has no select.kqueue); the keeper process ran the
no-subreaper loop with the replaced watch.
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
watch_kind, cmd_sleep, timeout = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
if os.getpid() == 1:
    sys.exit(subprocess.run([sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]]).returncode)
sys.path.insert(0, TOOLS)
import host_execution as he  # noqa: E402

TMP = os.environ.get("TMPDIR") or "/tmp"
work = os.path.join(TMP, f"h4-{watch_kind}-{cmd_sleep}-{int(time.time() * 1000)}")
os.makedirs(work)
log = os.path.join(work, "keeper.jsonl")
wrapper = os.path.join(work, "keeper_late_watch.py")
lateness = 0.05 if watch_kind == "late" else 0.0
open(wrapper, "w").write(f"""import json, os, sys, time
sys.path.insert(0, {TOOLS!r})
import host_execution as he
import host_keeper
he._become_subreaper = lambda: False
def rec(row):
    with open({log!r}, "a") as f:
        f.write(json.dumps(row) + "\\n")
Real = he._ExitWatch
class LateWatch(Real):
    def poll(self):
        seen = Real.poll(self)
        if not seen or {lateness!r} == 0:
            return seen
        now = time.time()
        if getattr(self, "first_seen", None) is None:
            self.first_seen = now
            rec({{"t": now, "watch": "exit seen by waitid; held back"}})
        if now - self.first_seen < {lateness!r}:
            return False
        return True
he._ExitWatch = LateWatch
real_report = host_keeper._report
def report(fd, record, fds=None):
    if "exit" in record:
        rec({{"t": time.time(), "report": record}})
    return real_report(fd, record, fds)
host_keeper._report = report
sys.exit(host_keeper.main(sys.argv[1:]))
""")
he.KEEPER = wrapper
code = (f"import os, sys, time; time.sleep({cmd_sleep!r}); "
        "open(sys.argv[1], 'w').write(repr(time.time())); os._exit(0)")
exit_file = os.path.join(work, "exited_at")
t0 = time.time()
r = he.run([sys.executable, "-c", code, exit_file], timeout, grace_s=1.0)
rows = [json.loads(line) for line in open(log)] if os.path.exists(log) else []
exited_at = float(open(exit_file).read())
reports = [x for x in rows if "report" in x and "cleanup" not in x["report"]]
print(json.dumps({"watch": watch_kind, "cmd_sleep": cmd_sleep, "timeout": timeout,
                  "exit_report_delay_s": round(reports[0]["t"] - exited_at, 3) if reports else None,
                  "keeper_log": [[round(x["t"] - exited_at, 3), x.get("watch") or x.get("report")] for x in rows],
                  "command_exit_since_start_s": round(exited_at - t0, 3),
                  "result": {"returncode": r.returncode, "timed_out": r.timed_out, "cleanup": r.cleanup,
                             "elapsed": round(r.elapsed, 3)}}), flush=True)
