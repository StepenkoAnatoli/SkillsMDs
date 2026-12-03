"""H6: the supervisor's fallback (_signal_command_group) holds the command's pidfd and the group send is refused with
EPERM (injected at he.signal.pidfd_send_signal, only for calls with flags). Correct: the reason must not say that there
was no pidfd, and the command-alone fallback should be tried (the pidfd is held and works).
usage: h6_eperm.py inject|control
Exit 0: correct. Exit 1: H6 observed (reason claims no pidfd, or no attempt on the command)."""
import errno, os, signal, subprocess, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import he, running_threads, finish
inject = sys.argv[1] == "inject"
proc = subprocess.Popen(["sleep", "300"], start_new_session=True)   # the command: a group leader
time.sleep(0.2)
run = types.SimpleNamespace(pidfd=os.pidfd_open(proc.pid), pgid=proc.pid)   # opened while it is an unreaped child
calls, real_send = [], he.signal.pidfd_send_signal
def send(fd, sig, info=None, flags=0):
    calls.append({"signal": int(sig), "flags": flags})
    if inject and flags:
        raise PermissionError(errno.EPERM, "group send refused (injected)")
    return real_send(fd, sig, info, flags)
he.signal.pidfd_send_signal = send
outcome = he._signal_command_group(run, signal.SIGKILL)
text = he.GROUP_SIGNAL_TEXT[outcome].format(pgid=proc.pid)
time.sleep(0.3)
out = {"probe": "H6", "inject": inject, "pidfd_held": run.pidfd is not None, "outcome": outcome, "reason": text,
       "calls": calls, "command_running_after": running_threads(proc.pid)}
claims_no_pidfd = "without a pidfd" in text
tried_command_alone = any(c["flags"] == 0 and c["signal"] == signal.SIGKILL for c in calls)
out["reason_claims_no_pidfd"], out["tried_command_alone"] = claims_no_pidfd, tried_command_alone
finish(out, ok=not claims_no_pidfd and (outcome == "sent" or tried_command_alone))
