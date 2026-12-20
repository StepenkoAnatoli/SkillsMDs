"""Install a real seccomp filter in this process (inherited by its children) that makes pidfd_send_signal (x86_64
nr 424) fail with the given errno, and allows everything else, as a sandbox's profile would."""
import ctypes, struct
def deny_pidfd_send_signal(err):
    libc = ctypes.CDLL(None, use_errno=True)
    ins = [(0x20, 0, 0, 4),                 # A = seccomp_data.arch
           (0x15, 0, 3, 0xC000003E),        # if A != AUDIT_ARCH_X86_64 -> allow
           (0x20, 0, 0, 0),                 # A = seccomp_data.nr
           (0x15, 0, 1, 424),               # if A != __NR_pidfd_send_signal -> allow
           (0x06, 0, 0, 0x00050000 | err),  # SECCOMP_RET_ERRNO | err
           (0x06, 0, 0, 0x7FFF0000)]        # SECCOMP_RET_ALLOW
    buf = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *i) for i in ins))
    prog = struct.pack("HxxxxxxQ", len(ins), ctypes.addressof(buf))
    progbuf = ctypes.create_string_buffer(prog)
    if libc.prctl(38, 1, 0, 0, 0) != 0:                                   # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), "PR_SET_NO_NEW_PRIVS")
    if libc.prctl(22, 2, ctypes.c_void_p(ctypes.addressof(progbuf)), 0, 0) != 0:           # PR_SET_SECCOMP, SECCOMP_MODE_FILTER
        raise OSError(ctypes.get_errno(), "PR_SET_SECCOMP")
    deny_pidfd_send_signal._keep = (buf, progbuf)
