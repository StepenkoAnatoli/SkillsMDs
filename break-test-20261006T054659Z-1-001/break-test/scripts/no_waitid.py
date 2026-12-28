# $S/no_waitid.py: the process APIs Python on macOS lacks (installed into the venv as _bt_shim.py). From 3.13 on it has
# os.waitid there: take (os, "waitid") out of REMOVE for a project that needs 3.13 or later
import json, os, signal, sys
REMOVE = ((os, "waitid"), (os, "pidfd_open"), (signal, "pidfd_send_signal"))
for module, name in REMOVE:
    if hasattr(module, name):
        delattr(module, name)
with open(os.environ.get("SHIM_LOG") or open(os.path.join(sys.prefix, "LOGPATH")).read().strip(), "a") as f:
    f.write(json.dumps({"pid": os.getpid(), "argv": getattr(sys, "orig_argv", None), "file": __file__,
                        "still_present": [n for m, n in REMOVE if hasattr(m, n)]}) + "\n")
