# removes the process APIs Python on macOS lacks: waitid and the pidfd calls
import json, os, signal, sys
REMOVE = ((os, "waitid"), (os, "pidfd_open"), (signal, "pidfd_send_signal"))
for module, name in REMOVE:
    if hasattr(module, name):
        delattr(module, name)
if True:  # the log path: SHIM_LOG, or LOGPATH in the venv
    with open(os.environ.get("SHIM_LOG") or open(os.path.join(sys.prefix, "LOGPATH")).read().strip(), "a") as f:
        f.write(json.dumps({"pid": os.getpid(), "argv": getattr(sys, "orig_argv", None), "file": __file__,
                            "still_present": [n for m, n in REMOVE if hasattr(m, n)]}) + "\n")
