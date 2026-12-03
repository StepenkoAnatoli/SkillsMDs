"""H1 attribution: one SIGKILL sweep (_signal_descendants) over a child whose main thread exited while a thread runs.
Records every pidfd_send_signal call (target read from /proc/self/fdinfo; passed through). Then the same sweep with
only the state letter the scan reports for that pid changed from Z to S (_proc_stat wrapped): if the process is then
killed, the Z filter is what kept it alive.
usage: h1_attrib.py zleader|mthread"""
import os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import he, tmpdir, wait_file, running_threads, leader_state, finish, cmd
mode = sys.argv[1]
d = tmpdir(); pidfile = os.path.join(d, "cmd.pid")
out = {"probe": "H1-attribution", "mode": mode, "subreaper": he._become_subreaper(), "proc_ours": he._proc_is_ours()}
proc = subprocess.Popen(cmd(f"{mode}.py", pidfile), start_new_session=True)
pid = wait_file(pidfile); time.sleep(0.3)
out["pid"], out["leader_state_before"] = pid, leader_state(pid)
out["scan_row"] = he._proc_table().get(pid)
sent, real_send = [], he.signal.pidfd_send_signal
def record(fd, sig, *rest):
    target = None
    for line in open(f"/proc/self/fdinfo/{fd}"):
        if line.startswith("Pid:"):
            target = int(line.split()[1])
    sent.append([target, int(sig)] + list(rest))
    return real_send(fd, sig, *rest)
he.signal.pidfd_send_signal = record
live = he._signal_descendants(signal.SIGKILL, proc)
time.sleep(0.3)
out["sweep_found_live"], out["signals_sent"] = live, sent[:]
out["running_threads_after_sweep"] = running_threads(pid)
if out["running_threads_after_sweep"]:   # the state letter alone changed: does the same sweep then end it?
    real_stat = he._proc_stat
    def stat(p):
        row = real_stat(p)
        return ("S",) + row[1:] if (p == pid and row is not None) else row
    he._proc_stat = stat
    sent.clear()
    he._signal_descendants(signal.SIGKILL, proc)
    time.sleep(0.3)
    out["with_state_S_signals_sent"], out["with_state_S_running_after"] = sent[:], running_threads(pid)
finish(out, ok=not out["running_threads_after_sweep"])
