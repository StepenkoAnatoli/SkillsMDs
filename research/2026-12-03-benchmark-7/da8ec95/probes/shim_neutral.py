# start-up shim: the same start-up change, removing nothing
import json, os, sys
with open(os.environ.get("SHIM_LOG") or open(os.path.join(sys.prefix, "LOGPATH")).read().strip(), "a") as f:
    f.write(json.dumps({"pid": os.getpid(), "argv": getattr(sys, "orig_argv", None), "file": __file__,
                        "still_present": []}) + "\n")
