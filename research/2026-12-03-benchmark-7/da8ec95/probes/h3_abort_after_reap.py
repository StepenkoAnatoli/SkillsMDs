# H3: _KeeperRun.abort() after finish() reaped the keeper probes and signals the keeper's id by number.
# usage (as pid 1 of a fresh pid namespace): h3_abort_after_reap.py ROUTE MODE
#   ROUTE direct | run    (run: he.run with the real keeper; KeyboardInterrupt raised from finish's first
#                          _Tail.join once the keeper is reaped, the id handed to the observer just before)
#   MODE  reuse | control (control: the observer gets another id)
# Exit 0: nothing reached the observer. 1: something did. 3: not set up. 4: the probe failed.
import json, os, signal, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "repo", "tools"))
import nsobs
import host_execution as he

route, mode = sys.argv[1:3]
if os.getpid() != 1:
    print("not pid 1 of a pid namespace"); sys.exit(4)
calls, obs, setup = [], {}, {}
real_killpg, real_send = os.killpg, he.signal.pidfd_send_signal


def killpg(pgid, sig):
    row = {"call": "killpg", "pgid": pgid, "sig": int(sig)}
    calls.append(row)
    try:
        real_killpg(pgid, sig); row["outcome"] = "returned"
    except OSError as e:
        row["outcome"] = type(e).__name__; raise


def send(fd, sig, info=None, flags=0):
    row = {"call": "pidfd_send_signal", "sig": int(sig), "flags": flags}
    calls.append(row)
    try:
        real_send(fd, sig, info, flags); row["outcome"] = "returned"
    except OSError as e:
        row["outcome"] = type(e).__name__; raise


def hand_over(keeper):
    """The keeper is reaped: hand its id to the observer (reuse) or not (control), and check the observer."""
    setup["keeper_pid"], setup["keeper_returncode"] = keeper.pid, keeper.returncode
    nsobs.drain_zombies()
    if mode == "reuse":
        nsobs.set_next_pid(keeper.pid)
    new, r, w = nsobs.leader(observe=True)
    obs.update(pid=new, r=r, w=w)
    setup["observer_pid"], setup["reused"] = new, new == keeper.pid
    if (new == keeper.pid) != (mode == "reuse"):
        print(json.dumps({"setup": setup, "error": "reuse not as asked"})); sys.exit(3)
    nsobs.check_observer(os.pidfd_open(new), r, w)


out = {"route": route, "mode": mode}
if route == "direct":
    keeper = subprocess.Popen(["sleep", "0.1"], start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    rr, rw = os.pipe(); os.close(rw)
    cr, cw = os.pipe()
    run = he._KeeperRun(keeper, cw, he._Reports(rr), he._Tail(keeper.stdout.fileno(), 1 << 16),
                        he._Tail(keeper.stderr.fileno(), 1 << 16), 0.5)
    run.finish(done=True)
    if keeper.returncode is None:
        print("finish did not reap the keeper"); sys.exit(3)
    hand_over(keeper)
    he.os.killpg, he.signal.pidfd_send_signal = killpg, send
    out["finished"], out["pgid"] = run.finished, run.pgid
    run.abort()
else:
    real_join = he._Tail.join
    fired = []

    def join(self, seconds):
        f = sys._getframe(1)
        if not fired and f.f_code.co_name == "finish":
            run = f.f_locals["self"]
            if run.keeper.returncode is not None:      # finish has reaped the keeper (keeper.wait at :599)
                fired.append(1)
                out["finished"], out["pgid"], out["pidfd_open"] = run.finished, run.pgid, run.pidfd is not None
                hand_over(run.keeper)
                he.os.killpg, he.signal.pidfd_send_signal = killpg, send
                raise KeyboardInterrupt("injected: Ctrl-C during finish's reader join")
        return real_join(self, seconds)
    he._Tail.join = join
    try:
        he.run(["sleep", "0.2"], 10.0, grace_s=1.0)
        out["run"] = "returned"
    except KeyboardInterrupt as e:
        out["run"] = f"KeyboardInterrupt: {e}"
    if not fired:
        print(json.dumps({**out, "error": "the injection never fired"})); sys.exit(3)
he.os.killpg, he.signal.pidfd_send_signal = real_killpg, real_send
final = nsobs.ask(obs["w"], obs["r"], b"G")
out.update(setup=setup, calls=calls, observer_after=final)
print(json.dumps(out))
try:
    os.kill(obs["pid"], signal.SIGKILL); os.waitpid(obs["pid"], 0)
except (ProcessLookupError, ChildProcessError):
    pass
sys.exit(0 if final == [] else 1)
