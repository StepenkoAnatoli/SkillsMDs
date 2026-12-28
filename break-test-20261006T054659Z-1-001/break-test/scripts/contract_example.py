import errno, multiprocessing, os, threading, unittest
from unittest import mock
import cache                                          # the module under test

def pin_during_eviction(conn, at):
    """Runs in a child process. The eviction is paused after its check, after a second check where it makes one, or at its
    removal (a lock given back between two of them lets a pin in there alone); a pin is made, then the eviction is released.
    The child sends what happened and ends itself inside the patches, so no thread of it ever runs unpatched."""
    checked, go, settled, pinned = (threading.Event() for _ in range(4))
    events, errors, checks, setup = [], [], [], None
    real_check, real_pin = cache.entry_unused, cache.pin
    real_lock = getattr(cache, "_lock", None)    # the lock the code may hold across check and act, if any
    class SeenLock:                               # tells the test when the pin finds that lock taken
        def __enter__(self):
            if real_lock is not None and not real_lock.acquire(blocking=False):
                if threading.current_thread().name == "pin":
                    events.append("pin blocked"); settled.set()
                real_lock.acquire()
            return self
        def __exit__(self, *exc):
            if real_lock is not None:
                real_lock.release()
            if "pin blocked" in events and threading.current_thread().name != "pin":
                pinned.wait(2)                    # the pin that waits for it comes next, not this thread again
    def pause(here):
        if here == at:
            checked.set()
            if not go.wait(5):
                raise TimeoutError("the test never released the action")
    def check(*a):
        ok = real_check(*a); checks.append(ok); pause("check" if len(checks) == 1 else "second check")
        return ok
    def remove(path):
        pause("removal"); events.append("removed")
    def pin(key):
        real_pin(key); events.append("pinned"); settled.set(); pinned.set()
    def run(fn, *args):                           # a thread's exception is kept for the test, not only printed
        try:
            fn(*args)
        except BaseException as e:
            errors.append(repr(e))
    t = threading.Thread(target=run, args=(cache.evict, "k"))
    r = threading.Thread(target=run, args=(pin, "k"), name="pin")
    with mock.patch.object(cache, "entry_unused", check), \
         mock.patch.object(cache, "_lock", SeenLock(), create=True), \
         mock.patch.object(cache.os, "remove", remove):
        try:
            t.start()
            while t.is_alive() and not checked.wait(0.05) and not (errors or len(checks) > 9):
                pass
            if not checked.is_set():              # code that checks once has no second check to stop at
                setup = None if at == "second check" and checks and not errors else "the eviction never reached its " + at
                events.append("no " + at)
            else:
                r.start()
                # Release the action only once the pin has either finished or found the lock taken. Both are events
                # the code's own path sets, so a pin thread that has not run yet cannot make the test pass.
                if not settled.wait(5):
                    setup = "the pin neither finished nor blocked: the interleaving was not set up"
        finally:
            go.set()
            for th in (t, r):
                if th.is_alive():
                    th.join(5)
            conn.send({"events": events, "errors": errors, "setup": setup,
                       "alive": [th.name for th in (t, r) if th.is_alive()]})
            os._exit(0)                           # still inside the patches: a thread left running ends with us

class Contract(unittest.TestCase):
    def test_refused_read_is_raised_not_reported_missing(self):   # failure 5: an error code given one meaning
        # The contract under test: only a missing entry is "missing"; a refusal is raised to the caller.
        refused = PermissionError(errno.EACCES, "injected refusal")
        with mock.patch.object(cache, "_read", side_effect=refused):
            with self.assertRaises(PermissionError):
                cache.lookup("k")

    def test_no_removal_after_the_entry_is_pinned(self):    # failure 2: the interleaving is established, not hoped for
        for at in ("check", "second check", "removal"):
            with self.subTest(paused_at=at):
                ctx = multiprocessing.get_context("fork")  # the child starts from this process, which has no other thread
                recv, send = ctx.Pipe(duplex=False)
                child = ctx.Process(target=pin_during_eviction, args=(send, at))
                child.start()
                try:
                    self.assertTrue(recv.poll(30), "the scenario did not report")
                    got = recv.recv()
                finally:
                    child.kill(); child.join()            # whatever still runs in it ends now, never unpatched
                self.assertIsNone(got["setup"], got["setup"])
                self.assertEqual(got["alive"], [], "a thread did not finish")
                self.assertEqual(got["errors"], [], "a thread raised")
                events = got["events"]
                if "no second check" in events:
                    continue
                self.assertIn("pinned", events, "the pin never happened")
                if at == "removal" or "removed" in events:  # code that checks again under its lock sees a pin made after the check
                    self.assertIn("removed", events, "the eviction under test never removed anything")
                    self.assertLess(events.index("removed"), events.index("pinned"), "removed after the entry was pinned")
