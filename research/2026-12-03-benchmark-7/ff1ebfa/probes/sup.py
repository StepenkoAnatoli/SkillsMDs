"""The supervisor for probes: host_execution.run with he.KEEPER = keeper_wrap.py, the recorder on os.kill/os.killpg
in this process, and optional injections. Writes the Result (or the exception) to <dir>/result.json."""
import json, os, sys, time

cfg = json.loads(os.environ["PROBE_CFG"])
sys.path.insert(0, cfg["probes"])
import lib  # noqa: E402
sys.path.insert(0, lib.TOOLS)
import host_execution as he  # noqa: E402

d, log = cfg["dir"], cfg["log"]
lib.install_recorder(log, "supervisor")
he.KEEPER = os.path.join(cfg["probes"], "keeper_wrap.py")

if cfg.get("oserror_after_reap"):  # H3 variant: the first report read after "reap" was written raises OSError
    real_tell, real_next = he._tell, he._Reports.next
    flag = {"reap_sent": False, "raised": False}

    def tell(fd, line):
        if line.startswith("reap "):
            flag["reap_sent"] = True
            lib.log_line(log, {"role": "supervisor", "event": "reap-sent"})
        return real_tell(fd, line)

    def next_(self, until):
        if flag["reap_sent"] and not flag["raised"]:
            flag["raised"] = True
            if cfg.get("oserror_wait_go"):  # let the harness place its observer first
                lib.wait_file(os.path.join(d, "go"), 5)
            lib.log_line(log, {"role": "supervisor", "event": "injected-oserror"})
            raise OSError(5, "Input/output error (injected)")
        return real_next(self, until)

    he._tell, he._Reports.next = tell, next_
else:
    real_tell = he._tell

    def tell(fd, line):
        lib.log_line(log, {"role": "supervisor", "event": "tell", "line": line})
        return real_tell(fd, line)

    he._tell = tell

out = {}
t0 = time.monotonic()
try:
    r = he.run(cfg["cmd"], cfg.get("timeout", 30), grace_s=cfg.get("grace", 2.0),
               cleanup_on_exit=cfg.get("cleanup_on_exit", True))
    out = {"returncode": r.returncode, "timed_out": r.timed_out, "cleanup": r.cleanup, "cleanup_detail": r.cleanup_detail,
           "exit_cleanup": r.exit_cleanup, "exit_cleanup_detail": r.exit_cleanup_detail,
           "summary": r.exit_cleanup_summary() if r.exit_cleanup else None, "stdout": r.stdout[-300:]}
except BaseException as e:  # noqa: BLE001
    out = {"error": type(e).__name__, "message": str(e)}
out["seconds"] = round(time.monotonic() - t0, 2)
lib.write_atomic(os.path.join(d, "result.json"), json.dumps(out))
