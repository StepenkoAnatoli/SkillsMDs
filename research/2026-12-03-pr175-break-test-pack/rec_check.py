# rec_check.py LOG: summarises a signal record. Flags every nonzero kill/killpg sent from host_execution, host_keeper or
# host_watchdog code (on the caller stack) whose target was not, at that moment, the sender's own unreaped child.
import collections, json, sys
rows = [json.loads(line) for line in open(sys.argv[1])]
starts = {r["pid"]: r["argv"] for r in rows if "file" in r}
OURS = ("host_execution.py", "host_keeper.py", "host_watchdog.py")
by, flag = collections.Counter(), []
for r in rows:
    if "mechanism" not in r:
        continue
    code = any(c.split(":")[0] in OURS for c in r.get("caller", []))
    by[(r["mechanism"], "code" if code else "test", r.get("signal"), r.get("child_state"), r["outcome"])] += 1
    if (code and r["mechanism"] in ("kill", "killpg") and r.get("signal") not in (0, None)
            and r.get("child_state") not in ("child-running", "child-exited")):
        flag.append(r)
print("starts:", len(starts), "| signal calls:", sum(by.values()))
for k, v in sorted(by.items(), key=str):
    print(f"  {v:5d} {k}")
for r in flag:
    print("FLAG", r["pid"], " ".join((starts.get(r["pid"]) or ["?"])[1:4])[-90:], json.dumps(r))
print("flagged:", len(flag))
