# $S/prctl_shim.py: prctl(PR_SET_DUMPABLE, ...) answers 0 and is not made, in a library loaded through ctypes.CDLL
# after this runs. It answers only a call it can answer as a policy would, with nothing of ctypes' own skipped: the
# documented shape prctl(option, arg2, arg3, arg4, arg5), untyped (no argtypes or errcheck set, restype the default
# c_int), every argument a C int as passed (a Python int in the C int range, or a c_int: those types exactly, not a
# subclass), so the value the native function receives is the value matched. While it is active, a call through a
# typed prctl, a call whose option is passed in any other form, and a matched call in any other shape raise TypeError
# before the real call: the probe then fails instead of misleading. Every other call, and every other name, goes to the
# real function. MATCH = None is its neutral control: every call made, typed or not. Each answer and each refusal is
# appended to the file BT_PRCTL_LOG names, if it names one: a refusal the code under test catches (except Exception)
# still shows there, and so do answers and refusals in other processes the shim acts in.
import ctypes
import os

MATCH = 4  # PR_SET_DUMPABLE
LOG_LOST = 0  # lines BT_PRCTL_LOG did not get: nonzero means the log is not the whole record
_Real = ctypes.CDLL


def _c_int(a):  # the C int a native int parameter receives from A, where that is certain; else None
    if type(a) is ctypes.c_int:  # the exact type: a subclass's value can say another number than ctypes passes
        return a.value
    if type(a) is int and -2 ** 31 <= a < 2 ** 31:
        return a
    return None


_LOG_NAMED = os.environ.get("BT_PRCTL_LOG") or ""
try:  # a relative name anchored where the shim was imported (link/.. left to the kernel); an absolute one as it is
    _LOG_RESOLVED = os.path.join(os.getcwd(), _LOG_NAMED) if _LOG_NAMED and not os.path.isabs(_LOG_NAMED) else ""
except OSError:  # none at import: fixed by the first line that finds a working directory, written or not
    _LOG_RESOLVED = ""


def _record(line):
    global LOG_LOST, _LOG_RESOLVED
    path = os.environ.get("BT_PRCTL_LOG")
    if path:
        try:
            if not os.path.isabs(path) and path == _LOG_NAMED:  # resolved once: the same pathname for the whole process
                _LOG_RESOLVED = _LOG_RESOLVED or os.path.join(os.getcwd(), path)
                path = _LOG_RESOLVED
            elif not os.path.isabs(path):  # a name the code set later: where it is used
                path = os.path.join(os.getcwd(), path)
            with open(path, "a", encoding="utf-8", errors="backslashreplace") as log:  # no locale default: no
                log.write(f"{os.getpid()} {line}\n")                                  # EncodingWarning to raise
        except Exception as error:  # the answer or refusal stands; the log is incomplete: LOG_LOST counts it, and
            LOG_LOST += 1           # stderr says so where it can
            try:  # straight to descriptor 2: a buffered write that failed would fail again at exit (status 120)
                why = getattr(error, "strerror", None) or error
                os.write(2, f"prctl_shim: BT_PRCTL_LOG {path}: {why}: not logged: {line}\n"
                         .encode("utf-8", errors="backslashreplace"))  # a path's non-UTF-8 bytes too
            except Exception:  # the note is best effort: nothing here may replace the answer or the refusal
                pass


def _refuse(why):
    _record("refused: " + why)
    raise TypeError("prctl_shim " + why)


class _Prctl:
    answered = 0

    def __init__(self, real):
        object.__setattr__(self, "_real", real)

    def __call__(self, /, *args, **kwargs):  # keywords too, self=0 among them: ctypes accepts them untyped
        if MATCH is None:
            return self._real(*args, **kwargs)
        real = self._real
        if real.argtypes is not None or real.errcheck is not None or real.restype is not ctypes.c_int:
            _refuse("cannot answer through a typed prctl: ctypes converts the values first")
        option = _c_int(args[0]) if args else None
        if option is None:
            _refuse("cannot tell which option this call passes: pass it as an int in C int range")
        if option != MATCH:
            return real(*args, **kwargs)
        if len(args) != 5 or kwargs or any(_c_int(a) is None for a in args):
            _refuse("answers only prctl(option, arg2, arg3, arg4, arg5), five C ints, as a policy would")
        type(self).answered += 1
        _record(f"answered prctl({MATCH}, ...)")
        return 0

    def __getattr__(self, name):  # argtypes, restype, errcheck: the real function's
        return getattr(self._real, name)

    def __setattr__(self, name, value):
        setattr(self._real, name, value)

    def __delattr__(self, name):  # del lib.prctl.errcheck: the real function's, back to its default
        delattr(self._real, name)


class _CDLL(_Real):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        try:
            self.prctl = _Prctl(self["prctl"])  # one wrapper, kept: lib.prctl is the same object each time
        except AttributeError:  # a library without prctl is left as it is
            pass


ctypes.CDLL = _CDLL
