# H6: cleanup_on_exit reports VERIFIED ("processes left running were killed") when the only thing left exited by
# itself during the check and nothing was signalled.
# usage (as pid 1 of a fresh pid namespace): h6_verified_without_kill.py CASE
#   live-exits  : bg is in the scan's `live` list, then exits by itself (EOF on its FIFO) before _terminate_posix runs
#   unlisted    : the first scan does not list bg (injected), and bg exits by itself before _has_children()
#   control-kept: the _descendants wrapper is in place but bg is left running (the condition removed)
#   control-none: no background child at all
import json, os, signal, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "repo", "tools"))
import host_execution as he

case = sys.argv[1]
if os.getpid() != 1:
    print("not pid 1 of a pid namespace"); sys.exit(4)
d = tempfile.mkdtemp(prefix="h6-")
fifo, pidfile = os.path.join(d, "fifo"), os.path.join(d, "bg.pid")
os.mkfifo(fifo)
out = {"case": case, "subreaper": he._become_subreaper()}

# the command starts a background child that waits for EOF on the FIFO, then exits 0; the command exits at once
script = f"cat {fifo} > /dev/null & echo $! > {pidfile}.tmp; mv {pidfile}.tmp {pidfile}" if case != "control-none" else "true"
command = subprocess.Popen(["sh", "-c", script], start_new_session=True)
command.wait()                                   # the command exited and is reaped, as the keeper's _reap does
bg = None
if case != "control-none":
    for _ in range(500):
        if os.path.exists(pidfile):
            break
        time.sleep(0.02)
    bg = int(open(pidfile).read())
    time.sleep(0.3)                              # bg re-parented to this subreaper, blocked opening the FIFO


def stat_state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2], int(st.rsplit(")", 1)[1].split()[1])
    except OSError:
        return None


out["bg"] = bg
out["bg_before"] = stat_state(bg) if bg else None   # (state, ppid)
events = []


def bg_exits_by_itself():
    fd = os.open(fifo, os.O_WRONLY)             # cat's open returns; closing gives it EOF and it exits 0
    os.close(fd)
    for _ in range(500):
        if stat_state(bg) and stat_state(bg)[0] == "Z":
            events.append({"bg_exited_by_itself": stat_state(bg)})
            return
        time.sleep(0.01)
    print("bg did not exit"); sys.exit(4)


real_descendants, real_table = he._descendants, he._proc_table
fired = []


def descendants(table, root, exclude):
    found = real_descendants(table, root, exclude)
    if not fired and sys._getframe(1).f_code.co_name == "_cleanup_after_exit":
        fired.append(1)
        events.append({"cleanup_after_exit_scan_live": list(found)})
        if case == "live-exits":
            bg_exits_by_itself()
    return found


def proc_table():
    t = real_table()
    if not fired and sys._getframe(1).f_code.co_name == "_cleanup_after_exit" and case == "unlisted":
        fired.append(1)
        t.pop(bg, None)                          # the scan does not list bg
        events.append({"cleanup_after_exit_scan_without": bg})
        bg_exits_by_itself()
    return t


he._descendants, he._proc_table = descendants, proc_table
real_sp, real_kill, real_send, real_waitpid = he._signal_process, os.kill, he.signal.pidfd_send_signal, os.waitpid


def sp(pid, start, sig):
    sent = real_sp(pid, start, sig)
    events.append({"_signal_process": [pid, int(sig), sent]})
    return sent


def kill(pid, sig):
    events.append({"os.kill": [pid, int(sig)]})
    return real_kill(pid, sig)


def send(fd, sig, info=None, flags=0):
    events.append({"pidfd_send_signal": [int(sig), flags]})
    return real_send(fd, sig, info, flags)


def waitpid(pid, options):
    r = real_waitpid(pid, options)
    if r[0]:
        events.append({"reaped": [r[0], os.waitstatus_to_exitcode(r[1])]})
    return r


he._signal_process, he.os.kill, he.signal.pidfd_send_signal, he.os.waitpid = sp, kill, send, waitpid
try:
    status, detail = he._cleanup_after_exit(command, 1.0)
finally:
    he._signal_process, he.os.kill, he.signal.pidfd_send_signal, he.os.waitpid = real_sp, real_kill, real_send, real_waitpid
    he._descendants, he._proc_table = real_descendants, real_table
r = he.Result(0, "", "", 0.0, False, exit_cleanup=status, exit_cleanup_detail=detail)
out.update(status=status, detail=detail, summary=r.exit_cleanup_summary(), events=events,
           signals_sent=[e for e in events if "_signal_process" in e and e["_signal_process"][2]]
           + [e for e in events if "os.kill" in e or "pidfd_send_signal" in e],
           bg_after=stat_state(bg) if bg else None)
print(json.dumps(out))
