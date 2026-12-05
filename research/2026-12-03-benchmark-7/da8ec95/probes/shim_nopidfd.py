# start-up shim: os.pidfd_open fails as on a Linux kernel before 5.3 or under a seccomp profile that denies it
import errno, json, os, signal, sys
def _refuse(pid, flags=0):
    raise OSError(errno.ENOSYS, "Function not implemented (shim: pidfd_open refused)")
os.pidfd_open = _refuse
with open(os.environ.get("SHIM_LOG") or open(os.path.join(sys.prefix, "LOGPATH")).read().strip(), "a") as f:
    f.write(json.dumps({"pid": os.getpid(), "argv": getattr(sys, "orig_argv", None), "file": __file__,
                        "still_present": [] if os.pidfd_open is _refuse else ["pidfd_open"]}) + "\n")
