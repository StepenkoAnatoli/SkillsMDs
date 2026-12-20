"""extract-tree.py CLONE COMMIT DEST: write COMMIT's tree into the empty directory DEST, from the clone's objects.

No git archive and no tar (GPT's fifth review of PR #3): the listing comes from `git ls-tree -r -z --full-tree` and
each file's bytes from `git cat-file --batch`, which apply no attribute (export-ignore, export-subst, eol, a filter
driver), so neither the clone's .git/info/attributes nor its configuration changes what is written. Replacement refs
are not read (--no-replace-objects), and no transport may be used (protocol.allow=never), so a missing object fails
instead of being fetched. Each blob's bytes are hashed and must match its id; COMMIT must be a full object id.

Only regular files (modes 100644 and 100755) are taken; any other entry, and any path that is not plain relative
components, is refused. Every directory and file is created here, relative to DEST's descriptor and never through a
symlink; afterwards DEST must hold exactly the tree: its files, as regular files, and only the directories that hold
them (no other entry, no empty directory; GPT's tenth review). Exit 0 on success, 2 with a message on any refusal.

DEST must not be changed by another process while this runs: the writes go through descriptors, but the final check
walks DEST by path, so a concurrent change could pass it or fail it. rerun-anywhere.sh makes DEST itself, inside a
NEW_ROOT it has just created; nothing else is meant to write there.
"""
import hashlib
import os
import stat
import subprocess
import sys


def die(msg):
    sys.stderr.write(f"extract-tree: {msg}\n")
    sys.exit(2)


if len(sys.argv) != 4:
    die("usage: extract-tree.py CLONE COMMIT DEST")
clone, commit, dest = sys.argv[1:]
if len(commit) not in (40, 64) or any(c not in "0123456789abcdef" for c in commit):
    die(f"not a full object id: {commit!r}")
ENV = {"PATH": os.environ.get("PATH", ""), "HOME": "/nonexistent", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_NO_REPLACE_OBJECTS": "1"}
GIT = ["git", "--no-replace-objects", "-c", f"safe.directory={clone}", "-c", "protocol.allow=never", "-C", clone]


def git(*args, data=None):
    p = subprocess.run([*GIT, *args], input=data, capture_output=True, env=ENV)
    if p.returncode:
        die(f"git {args[0]} failed: {p.stderr.decode(errors='replace').strip()[-300:]}")
    return p.stdout


fmt = git("rev-parse", "--show-object-format").strip().decode()
if fmt not in ("sha1", "sha256") or len(commit) != {"sha1": 40, "sha256": 64}[fmt]:
    die(f"object format {fmt!r} does not fit {commit}")
if git("cat-file", "-t", commit).strip() != b"commit":
    die(f"{commit} is not a commit")

entries = []  # (mode, oid, path components)
for rec in git("ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0"):
    if not rec:
        continue
    meta, tab, path = rec.partition(b"\t")
    fields = meta.split(b" ")
    if not tab or len(fields) != 3:
        die(f"unreadable ls-tree record {rec[:200]!r}")
    mode, typ, oid = fields
    if typ != b"blob" or mode not in (b"100644", b"100755"):
        die(f"not a regular file: {mode.decode()} {typ.decode()} {path!r}")
    parts = path.split(b"/")
    if any(p in (b"", b".", b"..") for p in parts):
        die(f"not a plain relative path: {path!r}")
    entries.append((mode, oid.decode(), parts))
if not entries:
    die(f"the tree of {commit} is empty")

if os.path.islink(dest) or not os.path.isdir(dest) or os.listdir(dest):
    die(f"DEST must be an existing, empty directory: {dest}")
batch = git("cat-file", "--batch", data=b"".join(oid.encode() + b"\n" for _, oid, _ in entries))
root = os.open(dest, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
pos = 0
for mode, oid, parts in entries:
    nl = batch.find(b"\n", pos)
    head = batch[pos:nl].split(b" ") if nl >= 0 else []
    if len(head) != 3 or head[0].decode() != oid or head[1] != b"blob" or not head[2].isdigit():
        die(f"cat-file did not return blob {oid}: {batch[pos:pos + 120]!r}")
    size = int(head[2])
    data = batch[nl + 1:nl + 1 + size]
    if len(data) != size or batch[nl + 1 + size:nl + 2 + size] != b"\n":
        die(f"blob {oid} is truncated")
    pos = nl + 2 + size
    if hashlib.new(fmt, b"blob %d\0" % size + data).hexdigest() != oid:
        die(f"blob {oid}'s bytes do not hash to its id")
    fd = root
    for name in parts[:-1]:  # each directory made here, then opened without following a symlink
        try:
            os.mkdir(name, 0o755, dir_fd=fd)
        except FileExistsError:
            pass
        sub = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
        if fd != root:
            os.close(fd)
        fd = sub
    out = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    with os.fdopen(out, "wb") as f:
        f.write(data)
        os.fchmod(f.fileno(), 0o755 if mode == b"100755" else 0o644)
    if fd != root:
        os.close(fd)
if pos != len(batch):
    die("cat-file returned more than was asked for")
os.close(root)

# DEST holds exactly the tree: its files as regular files, the directories that hold them, no symlink, no other entry
want = {b"/".join(parts) for _, _, parts in entries}
want_dirs = {b"/".join(parts[:i]) for _, _, parts in entries for i in range(1, len(parts))}
found, found_dirs = set(), set()
base = os.fsencode(dest)
for top, dirs, files in os.walk(base, followlinks=False):
    for name in dirs + files:
        p = os.path.join(top, name)
        st = os.lstat(p)
        if not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)):
            die(f"an entry that is neither a directory nor a regular file: {p!r}")
        (found_dirs if stat.S_ISDIR(st.st_mode) else found).add(os.path.relpath(p, base))
if found != want:
    die(f"DEST does not hold exactly the tree: {len(found - want)} extra, {len(want - found)} missing")
if found_dirs != want_dirs:
    die(f"DEST does not hold exactly the tree's directories: {sorted(found_dirs - want_dirs)[:5]} extra, "
        f"{len(want_dirs - found_dirs)} missing")
print(f"extract-tree: {commit}: {len(entries)} files, each blob's hash checked")
