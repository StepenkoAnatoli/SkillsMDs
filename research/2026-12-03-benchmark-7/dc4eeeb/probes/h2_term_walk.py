"""H2: one top-down SIGTERM walk; a parent P that dies of the SIGTERM before its child G's /proc entry is read leaves G
re-parented to the keeper, so G is skipped and gets no SIGTERM, only SIGKILL after the grace period.

usage: python3 -I h2_term_walk.py TOOLS_DIR WORKDIR P_MODE FORCE
  P_MODE: default (P dies of SIGTERM: the condition) | ignore (P ignores SIGTERM: the neutral control)
  FORCE:  force (he._proc_stat, called from _signal_shown for G, waits until P is a zombie or gone, at most 3 s)
          | natural (no wrapper)
Prints one JSON line.
"""
import json, os, signal, subprocess, sys, time
tools, workdir, p_mode, force = sys.argv[1:5]
sys.path.insert(0, tools)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import host_execution as he

G_SRC = r'''
import os, signal, sys, time
d = sys.argv[1]
def term(signum, frame):
    open(os.path.join(d, "TERM"), "w").write("TERM")
    os._exit(0)
signal.signal(signal.SIGTERM, term)
open(os.path.join(d, "g.pid.tmp"), "w").write(str(os.getpid())); os.replace(os.path.join(d, "g.pid.tmp"), os.path.join(d, "g.pid"))
while True:
    time.sleep(0.2)
'''
P_SRC = r'''
import os, signal, subprocess, sys, time
d, mode, g_src = sys.argv[1], sys.argv[2], sys.argv[3]
if mode == "ignore":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
g = subprocess.Popen([sys.executable, "-I", "-c", g_src, d])
while True:
    time.sleep(0.2)
'''
d = os.path.join(workdir, f"h2-{p_mode}-{force}-{os.getpid()}-{time.time_ns()}")
os.makedirs(d)
out = {"p_mode": p_mode, "force": force}
rec, reaped = [], []
real_send, real_stat, real_waitpid = he.signal.pidfd_send_signal, he._proc_stat, he.os.waitpid
def send(fd, sig, info=None, flags=0):
    if int(sig):
        rec.append([round(time.monotonic() - t0, 3), common.fd_pid(fd), int(sig)])
    return real_send(fd, sig, info, flags)
def waitpid(pid, options):
    r = real_waitpid(pid, options)
    if r[0]:
        reaped.append([r[0], r[1]])
    return r
forced = []
def proc_stat(pid):
    if force == "force" and pid == g_pid and sys._getframe(1).f_code.co_name == "_signal_shown":
        ok = common.wait_until(lambda: common.stat_state(p.pid) in ("Z", None), 3)
        forced.append({"p_state_when_g_read": common.stat_state(p.pid), "waited_ok": ok})
    row = real_stat(pid)
    if pid == g_pid and sys._getframe(1).f_code.co_name == "_signal_shown":
        forced.append({"g_row_read_by_walk": row, "p_state_after_read": common.stat_state(p.pid)})  # records only
    return row
he.signal.pidfd_send_signal, he.os.waitpid, he._proc_stat = send, waitpid, proc_stat

out["subreaper"] = he._become_subreaper()
p = subprocess.Popen([sys.executable, "-I", "-c", P_SRC, d, p_mode, G_SRC], start_new_session=True)
gfile = os.path.join(d, "g.pid")
if not common.wait_until(lambda: os.path.exists(gfile), 10):
    print(json.dumps({"setup": "G never started"})); p.kill(); sys.exit(4)
g_pid = int(open(gfile).read())
time.sleep(0.2)
out["pids"] = {"keeper": os.getpid(), "P": p.pid, "G": g_pid}
out["G_row_before"] = he._proc_stat(g_pid)
t0 = time.monotonic()
out["result"] = list(he._terminate_posix(p, 1.0))
out["took_s"] = round(time.monotonic() - t0, 2)
out["nonzero_signals"] = rec  # [t, target pid, signal]
out["forced"] = forced
out["G_got_TERM"] = os.path.exists(os.path.join(d, "TERM"))
out["reaped_status"] = reaped
out["G_status"] = [os.waitstatus_to_exitcode(s) for pid, s in reaped if pid == g_pid]
out["P_rc"] = p.poll()
# cleanup: whatever is still ours
for pid in (g_pid,):
    if common.stat_state(pid) not in (None, "Z"):
        try: os.kill(pid, signal.SIGKILL)
        except OSError: pass
if p.poll() is None:
    p.kill(); p.wait()
print(json.dumps(out))
