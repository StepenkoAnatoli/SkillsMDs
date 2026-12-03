"""A keeper for probes: host_keeper.main with host_execution patched as PROBE_CFG says (the pattern of HARNESS "hidden"
in tools/test_host_execution_failures.py). Started by host_execution as `python -E -s keeper_wrap.py ...`."""
import json, os, sys, time

cfg = json.loads(os.environ["PROBE_CFG"])
sys.path.insert(0, cfg["probes"])
import lib  # noqa: E402
sys.path.insert(0, lib.TOOLS)
import host_execution as he  # noqa: E402

d, log, hooks = cfg["dir"], cfg["log"], set(cfg.get("hooks", []))
lib.install_recorder(log, "keeper")
if "linux_false" in hooks:  # emulate macOS in this process: no subreaper, _group_alive takes the killpg(P, 0) branch
    he.LINUX = False
if "no_subreaper" in hooks:  # Linux where prctl(PR_SET_CHILD_SUBREAPER) fails: LINUX stays True, _subreaper False
    he._become_subreaper = lambda: False

state = {"in_cleanup": False, "h6_done": False, "h8_done": False}
real_cleanup = he._cleanup_after_exit


def cleanup(proc, grace_s):
    P = proc.pid
    lib.log_line(log, {"role": "keeper", "event": "cleanup-entered", "cmd_pid": P, "returncode": proc.returncode,
                       "cmd_in_proc": os.path.exists(f"/proc/{P}"), "linux": he.LINUX, "subreaper": he._subreaper})
    if "pause" in hooks or "h4" in hooks:
        lib.write_atomic(os.path.join(d, "reaped"), str(P))
    if "pause" in hooks:
        ok = lib.wait_file(os.path.join(d, "go"), cfg.get("pause_s", 5))
        lib.log_line(log, {"role": "keeper", "event": "resumed", "go_seen": ok})
    if "h4" in hooks:
        ok = lib.wait_file(os.path.join(d, "c.pid"), cfg.get("pause_s", 5))
        c = int(open(os.path.join(d, "c.pid")).read()) if ok else None
        lib.log_line(log, {"role": "keeper", "event": "h4-c", "c_pid": c, "cmd_pid": P, "c_is_P": c == P})
        if c != P:
            lib.write_atomic(os.path.join(d, "not_setup"), f"C got {c}, P is {P}")
    if "block" in hooks:  # a keeper that never answers "reap"
        lib.log_line(log, {"role": "keeper", "event": "blocking"})
        time.sleep(60)
    state["in_cleanup"] = True
    try:
        result = real_cleanup(proc, grace_s)
    finally:
        state["in_cleanup"] = False
    lib.log_line(log, {"role": "keeper", "event": "cleanup-result", "result": list(result)})
    return result


he._cleanup_after_exit = cleanup

if "h4" in hooks:  # record each zombie child that _reap_children skips because it is excluded
    real_reap_children = he._reap_children

    def reap_children(table, exclude):
        me = os.getpid()
        skipped = [p for p, (st, pp, _) in table.items() if pp == me and st == "Z" and p in exclude]
        if skipped:
            lib.log_line(log, {"role": "keeper", "event": "reap-skipped-excluded", "skipped": skipped,
                               "exclude": sorted(exclude)})
        return real_reap_children(table, exclude)

    he._reap_children = reap_children

if "h6" in hooks or "h8" in hooks:
    real_table = he._proc_table

    def table():
        t = real_table()
        caller = sys._getframe(1).f_code.co_name
        if "h6" in hooks and state["in_cleanup"] and not state["h6_done"] and caller == "_cleanup_after_exit":
            state["h6_done"] = True
            b = int(open(os.path.join(d, "b.pid")).read())
            lib.log_line(log, {"role": "keeper", "event": "h6-first-scan", "b": b, "b_in_table": t.get(b)})
            if cfg.get("h6_release", True):
                lib.write_atomic(os.path.join(d, "release"), "1")
            deadline, st = time.monotonic() + (5 if cfg.get("h6_release", True) else 0.3), None
            while time.monotonic() < deadline:
                try:
                    s = open(f"/proc/{b}/stat").read()
                    st = s[s.rindex(")") + 2]
                except OSError:
                    st = "gone"
                if st in ("Z", "gone"):
                    break
                time.sleep(0.005)
            lib.log_line(log, {"role": "keeper", "event": "h6-b-state-before-return", "state": st})
        if "h8" in hooks and not state["h8_done"] and caller == "sweep":
            state["h8_done"] = True
            lib.write_atomic(os.path.join(d, "sweep_table.json"), json.dumps({str(k): v for k, v in t.items()}))
            lib.log_line(log, {"role": "keeper", "event": "h8-sweep-scan-taken"})
            lib.write_atomic(os.path.join(d, "paused"), "1")
            ok = lib.wait_file(os.path.join(d, "go"), cfg.get("pause_s", 5))
            lib.log_line(log, {"role": "keeper", "event": "h8-resumed", "go_seen": ok})
        return t

    he._proc_table = table

if "h6" in hooks:  # record what each waitpid reaped
    real_waitpid = os.waitpid

    def waitpid(pid, options):
        r = real_waitpid(pid, options)
        if r[0]:
            lib.log_line(log, {"role": "keeper", "event": "waitpid", "asked": pid, "reaped": r[0],
                               "status": os.waitstatus_to_exitcode(r[1])})
        return r

    os.waitpid = waitpid

if "cmd_at" in hooks:  # this keeper's command takes pid cfg["cmd_at_pid"] (ns_last_pid just before its Popen)
    import subprocess
    _RealPopen = subprocess.Popen

    class _Popen(_RealPopen):
        def __init__(self, *a, **k):
            if k.get("start_new_session"):
                lib.set_next_pid(cfg["cmd_at_pid"])
            super().__init__(*a, **k)

    subprocess.Popen = _Popen

import host_keeper  # noqa: E402

sys.exit(host_keeper.main(sys.argv[1:]))
