# $S/errno0.py: SECCOMP_RET_ERRNO with data 0 for one system call (x86_64) whose first argument, a C int such as a
# descriptor, is at least MIN: the call returns 0 and is not made. The low 32 bits are read as the int; a negative one
# (sign bit set) is let through, and the rest are compared unsigned. The filter binds the calling thread and every
# thread and process it starts afterwards; threads already running are not filtered (no SECCOMP_FILTER_FLAG_TSYNC). With
# CAP_SYS_ADMIN (root, unless its capabilities were dropped) it is installed alone; without, the kernel asks for
# NO_NEW_PRIVS too, which every descendant inherits: a setuid or file-capability program then runs without its
# privileges. errno0.nnp_set is True when it had to set NO_NEW_PRIVS (also when the filter then failed: it cannot be
# unset, and the error says so); errno0.nnp is whether NO_NEW_PRIVS is in effect afterwards, set here or inherited.
import ctypes, os, struct


def errno0(nr, minimum=0):
    ins = [(0x20, 0, 0, 4), (0x15, 0, 6, 0xC000003E),  # arch is x86_64, else allow
           (0x20, 0, 0, 0), (0x15, 0, 4, nr),           # this call, else allow
           (0x20, 0, 0, 16), (0x45, 2, 0, 0x80000000),  # its first argument's low 32 bits; negative: allow
           (0x35, 0, 1, minimum),                       # >= MINIMUM (unsigned, now that it is not negative), else allow
           (0x06, 0, 0, 0x00050000), (0x06, 0, 0, 0x7FFF0000)]  # SECCOMP_RET_ERRNO | 0; SECCOMP_RET_ALLOW

    class Prog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]
    code = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *i) for i in ins))
    prog = Prog(len(ins), ctypes.addressof(code))
    libc = ctypes.CDLL(None, use_errno=True)
    errno0.nnp_set = False
    errno0.nnp = libc.prctl(39, 0, 0, 0, 0) == 1  # known before any refusal below, then read again after
    with open("/proc/self/exe", "rb") as exe:  # the interpreter's own ABI: uname's machine follows the personality
        head = exe.read(20)
    if head[:6] != b"\x7fELF\x02\x01" or head[18:20] != b"\x3e\x00":  # ELF64, little-endian, EM_X86_64: not i386, x32
        raise OSError(95, "errno0 models x86_64 calls only, which this interpreter does not make: not installed")
    if libc.prctl(22, 2, ctypes.byref(prog), 0, 0):  # SECCOMP_MODE_FILTER, with CAP_SYS_ADMIN and no NO_NEW_PRIVS
        if ctypes.get_errno() != 13 or libc.prctl(38, 1, 0, 0, 0):
            raise OSError(ctypes.get_errno(), "the filter was not installed")
        errno0.nnp_set = True  # EACCES: no CAP_SYS_ADMIN, so NO_NEW_PRIVS first; it cannot be unset
        if libc.prctl(22, 2, ctypes.byref(prog), 0, 0):
            errno0.nnp = True
            raise OSError(ctypes.get_errno(), "the filter was not installed, and NO_NEW_PRIVS is now set")
    errno0.nnp = libc.prctl(39, 0, 0, 0, 0) == 1  # PR_GET_NO_NEW_PRIVS: in effect now, set here or inherited
    errno0.keep = (code, prog)
