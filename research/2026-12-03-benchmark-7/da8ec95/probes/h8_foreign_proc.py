# H8: the keeper reads pids from a /proc that belongs to another pid namespace and resolves them with pidfd_open in
# its own, so it signals unrelated processes and never its real descendants.
# usage: h8_foreign_proc.py outer MODE   (as pid 1 of a fresh pid namespace with its own /proc: the "outer" one)
#   MODE foreign : the inner pid namespace (unshare --pid --fork, no --mount-proc) sees the outer's /proc
#        control : the same nesting, with the inner's own /proc mounted (unshare --pid --fork --mount --mount-proc)
# Layout: outer pid 20 is a "foreign parent" (sh) with children at outer pids 21 and 22. In the inner namespace two
# observer sentinels get inner pids 21 and 22, and the keeper gets inner pid 20. Every process is this probe's own.
import json, os, signal, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)
import nsobs


def children_of(pid):
    out = []
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                st = open(f"/proc/{p}/stat").read()
            except OSError:
                continue
            if int(st.rsplit(")", 1)[1].split()[1]) == pid:
                out.append(int(p))
    return sorted(out)


def outer(mode):
    if os.getpid() != 1:
        print("not pid 1 of a pid namespace"); sys.exit(4)
    d = tempfile.mkdtemp(prefix=f"h8-{mode}-")
    nsobs.set_next_pid(20)
    fp = subprocess.Popen(["sh", "-c", "sleep 600 & sleep 600 & wait"])
    for _ in range(200):
        if len(children_of(fp.pid)) == 2:
            break
        time.sleep(0.02)
    layout = {"foreign_parent": fp.pid, "its_children": children_of(fp.pid)}
    if layout != {"foreign_parent": 20, "its_children": [21, 22]}:
        print(json.dumps({"error": "outer layout not set up", **layout})); fp.kill(); sys.exit(3)
    extra = ["--mount", "--mount-proc"] if mode == "control" else []
    done = subprocess.run(["unshare", "--pid", "--fork", *extra, sys.executable, "-I", os.path.abspath(__file__),
                           "inner", mode, d], capture_output=True, text=True, timeout=300)
    try:
        res = json.loads(done.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(json.dumps({"error": "inner failed", "rc": done.returncode, "stdout": done.stdout[-2000:],
                          "stderr": done.stderr[-2000:]})); sys.exit(4)
    res["outer_layout"] = layout
    res["foreign_children_alive_after"] = [p for p in layout["its_children"] if os.path.exists(f"/proc/{p}")
                                           and open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"]
    res["inner_stderr_tail"] = done.stderr[-300:]
    print(json.dumps(res))
    fp.kill()
    sys.exit(1 if res.get("sentinels_reached") else 0)


def inner(mode, d):
    import host_execution as he
    from test_watchdog_containment import TREE
    me = os.getpid()
    self_stat_pid = int(open("/proc/self/stat").read().split()[0])
    res = {"mode": mode, "inner_getpid": me, "proc_self_stat_pid": self_stat_pid}
    if me != 1:
        print(json.dumps({**res, "error": "not pid 1 of the inner namespace"})); sys.exit(4)
    sentinels = []
    nsobs.set_next_pid(21)
    for _ in range(2):
        pid, r, w = nsobs.leader(observe=True)
        nsobs.check_observer(os.pidfd_open(pid), r, w)
        sentinels.append((pid, r, w))
    res["sentinels"] = [s[0] for s in sentinels]
    if res["sentinels"] != [21, 22]:
        print(json.dumps({**res, "error": "sentinels not at 21, 22"})); sys.exit(3)
    open(os.path.join(d, "tree.py"), "w").write(TREE)
    log = os.path.join(d, "keeper.log")
    wrapper = os.path.join(d, "keeper_wrapper.py")
    with open(wrapper, "w") as f:
        f.write(f"""import json, os, sys
sys.path.insert(0, {TOOLS!r})
import host_execution as he
def note(**k):
    open({log!r}, 'a').write(json.dumps(k) + '\\n')
note(keeper_getpid=os.getpid(), keeper_proc_self=int(open('/proc/self/stat').read().split()[0]))
real_sp, real_desc = he._signal_process, he._descendants
def sp(pid, start, sig):
    sent = real_sp(pid, start, sig)
    note(signal_process=[pid, int(sig), sent])
    return sent
he._signal_process = sp
import host_keeper
sys.exit(host_keeper.main(sys.argv[1:]))
""")
    he.KEEPER = wrapper
    nsobs.set_next_pid(20)                         # the keeper (the next fork) gets inner pid 20
    r = he.run([sys.executable, os.path.join(d, "tree.py"), d, "plain"], 3.0, grace_s=1.0)
    res.update(timed_out=r.timed_out, cleanup=r.cleanup, detail=r.cleanup_detail)
    res["sentinel_pending_after"] = {s[0]: nsobs.ask(s[2], s[1], b"G") for s in sentinels}
    res["sentinels_reached"] = any(v != [] for v in res["sentinel_pending_after"].values())
    keeper_log = [json.loads(l) for l in open(log)] if os.path.exists(log) else []
    res["keeper_log_head"] = keeper_log[:1]
    sp = [e["signal_process"] for e in keeper_log if "signal_process" in e]
    res["signal_process_distinct"] = sorted({(p, s, sent) for p, s, sent in map(tuple, sp)})
    res["signal_process_calls"] = len(sp)
    child, grand = int(open(os.path.join(d, "child.pid")).read()), int(open(os.path.join(d, "grandchild.pid")).read())
    res["tree"] = {"child": child, "grandchild": grand}
    # liveness of the tree in this namespace, independent of /proc: a pidfd per pid, readable once the process exits
    import select
    def alive(pid):
        try:
            fd = os.pidfd_open(pid)
        except ProcessLookupError:
            return False
        try:
            return not select.select([fd], [], [], 0)[0]
        finally:
            os.close(fd)
    res["tree_alive_after_run"] = {"child": alive(child), "grandchild": alive(grand)}
    print(json.dumps(res))


if sys.argv[1] == "outer":
    outer(sys.argv[2])
else:
    inner(sys.argv[2], sys.argv[3])
