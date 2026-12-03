"""H9 (branch test, Windows path simulated on Linux in this one process): the first _active_processes call fails (-1),
the termination is verified; what status and summary does _cleanup_after_exit_windows give?
  python3 -I probes/h9.py
No Windows API is reached: he._active_processes and he._terminate_windows are replaced, he._win32 is made to raise."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib  # noqa: E402
sys.path.insert(0, lib.TOOLS)
import host_execution as he  # noqa: E402

def no_win32():
    raise AssertionError("a Windows API was reached")
he._win32 = no_win32
calls = []
he._terminate_windows = lambda proc, job, grace_s: (calls.append("terminate") or ("verified", ""))
rows = []
for label, n in (("probe: first query fails (-1)", -1), ("control: 2 processes counted", 2), ("control: empty job", 0)):
    calls.clear()
    he._active_processes = lambda job, n=n: n
    c, dt = he._cleanup_after_exit_windows(None, None, 0.1)
    s = he.Result(0, "", "", 0, False, exit_cleanup=c, exit_cleanup_detail=dt).exit_cleanup_summary()
    print(json.dumps({"case": label, "active_processes": n, "terminate_called": calls[:], "exit_cleanup": c,
                      "detail": dt, "summary": s}))
