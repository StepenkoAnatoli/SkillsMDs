"""H10 (branch choice only, on Linux): _ExitWatch picks waitid or kqueue by attribute presence (hasattr(os, "waitid")),
not by platform. Shows the branch taken with sys.platform reading "darwin" and waitid present, and with waitid removed.
Says nothing about whether macOS's CPython 3.13 has os.waitid, nor about XNU's waitid (the external facts)."""
import json, os, subprocess, select, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "repo", "tools"))
import host_execution as he
class NoWaitid:
    def __getattr__(self, name):
        if name == "waitid":
            raise AttributeError(name)
        return getattr(os, name)
out = {"python": sys.version.split()[0], "has_waitid_here": hasattr(os, "waitid"), "has_kqueue_here": hasattr(select, "kqueue")}
real_platform = he.sys.platform
p = subprocess.Popen(["sleep", "5"])
try:
    he.sys.platform = "darwin"  # only what _ExitWatch could read; it reads none of it
    w = he._ExitWatch(p)
    out["darwin_label_with_waitid"] = {"available": w.available, "kqueue_used": w._kq is not None}
    he.os = NoWaitid()
    w = he._ExitWatch(p)
    out["darwin_label_without_waitid"] = {"available": w.available, "kqueue_used": w._kq is not None}
finally:
    he.os, he.sys.platform = os, real_platform
    p.kill(); p.wait()
print(json.dumps(out))
