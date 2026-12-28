# ns_run.sh [ARG...]: started with `export S SNAP; sh "$S/ns_run.sh" ARG...`, as root, in the box or on a disposable machine, it runs
# the interpreter under test (the python3 on PATH) with ARG... (`-m pytest TEST_FILE`) as a uid with no account. Without an
# ARG it prints that uid, the pid and the working directory
: "${S:?export S first: it is the scratch directory}"
id=$(python3 -I -S -c 'import grp, os, pwd  # a uid and gid with no account and no process here: not the user, nor a service
used = {n for a in pwd.getpwall() for n in (a.pw_uid, a.pw_gid)} | {g.gr_gid for g in grp.getgrall()}
for p in filter(str.isdigit, os.listdir("/proc")):  # each of its ids: real, effective, saved, filesystem, and its groups
    try: used |= {int(n) for l in open(f"/proc/{p}/status", "rb") if l.startswith((b"Uid:", b"Gid:", b"Groups:")) for n in l.split()[1:]}
    except OSError: pass  # it has ended
print(next(n for n in range(47113, 60000) if n not in used))') ||
  { printf '%s\n' "NOT PROBED: no free uid found"; exit 4; }
u=$(mktemp -d "$S/u.XXXXXX") && mkdir "$u/tree" "$u/tmp" && chown "$id:$id" "$u/tree" "$u/tmp" "$u" ||  # new, and
  { printf '%s\n' "NOT PROBED: cannot make a directory for uid $id under $S"; exit 4; }  # these three alone: no -R
py=$(python3 -I -S -c "import sys; print(sys.executable + 'x')") && py=${py%x}  # x: a trailing newline kept; absolute,
# the interpreter itself: a venv's link, not a shim; -I -S: no startup code, PYTHONPATH's or a venv's, runs as root
case $py in /*) ;; *) printf '%s\n' "NOT PROBED: no interpreter path ('$py')"; exit 4 ;; esac
m=$(cd -P /mnt && pwd -P && echo x) && m=${m%?x} ||  # x: a trailing newline kept
  m=/mnt  # where the mount lands: /mnt can be a link (ostree's /mnt -> var/mnt)
rest=$py res= n=0  # resolved one component at a time: every path a link leads through is kept out of /mnt
while [ -n "$rest" ]; do
  while case $rest in /*) true ;; *) false ;; esac; do rest=${rest#/}; done
  c=${rest%%/*}; case $rest in */*) rest=${rest#*/} ;; *) rest= ;; esac
  case $c in "" | .) continue ;; ..) res=${res%/*}; continue ;; esac
  case $res/$c in /mnt | /mnt/* | "$m" | "$m"/*)
    printf '%s\n' "NOT PROBED: $py is under /mnt, which this run mounts over"; exit 4 ;; esac
  if [ -L "$res/$c" ]; then  # a link: its target walked in its place, from / or from here
    n=$((n + 1)); l=$(readlink -- "$res/$c" && echo x) && [ "$n" -le 40 ] ||  # x: a trailing newline kept
      { printf '%s\n' "NOT PROBED: $py: cannot resolve $res/$c (or more than 40 links)"; exit 4; }
    l=${l%?x}; case $l in /*) res= ;; esac; rest=$l/$rest
  else
    res=$res/$c
  fi
done
unshare -pfi --mount-proc --kill-child=SIGKILL env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin bash -c '  # no BASH_ENV
  for f in /proc/"$BASHPID"/fd/*; do f=${f##*/}; [ "$f" -le 2 ] || eval "exec $f>&-"; done  # a descriptor open for
  # writing outlives a read-only mount: none is inherited, and the code gets /dev/null and a file of its own below
  fail() { printf "NOT PROBED: %s\n" "$1"; exit 4; }
  id=$2 snap=$4
  if [ -n "$snap" ]; then exec 6< "$snap" || fail "cannot read $snap"; fi  # opened here, where its path still leads to it
  run() {  # run CMD...: as that uid, with nothing of root left to it
    setsid -w setpriv --reuid="$id" --regid="$id" --clear-groups --no-new-privs \
      env -i PATH=/usr/bin:/bin HOME=/mnt/tmp TMPDIR=/mnt/tmp "$@" 6<&- 7<&-
  }
  mount --make-rprivate / && mount --bind "$0" /mnt && cd /mnt/tree || fail "cannot mount $0 on /mnt"
  while read -r _ _ _ _ point opts _; do  # every other mount read-only, its other options kept: a mount namespace
    printf -v point %b "$point"           # alone leaves the whole filesystem writable (mountinfo writes a space \040)
    case $point in "$3" | "$3"/* | /proc | /proc/*) continue ;; esac  # the run'"'"'s own two, and what they cover
    mount -o "remount,bind,ro${opts#r[ow]}" none "$point" 2> /dev/null  # fails for one another mount covers: judged below
  done < <(cat /proc/self/mountinfo)
  "$1" -I -S -c "if 1:  # what counts is the result: no mount that a path still leads to can be written
    import os, re, sys
    for line in open(\"/proc/self/mountinfo\", \"rb\"):
        point = re.sub(rb\"\\\\([0-7]{3})\", lambda m: bytes([int(m[1], 8)]), line.split()[4])
        if any(point == own or point.startswith(own + b\"/\") for own in (os.fsencode(sys.argv[1]), b\"/proc\")): continue
        try: flags = os.statvfs(point).f_flag
        except (FileNotFoundError, NotADirectoryError): continue  # covered by another mount
        if not flags & os.ST_RDONLY: sys.exit(f\"{point} can still be written\")" "$3" || fail "not every other mount is read-only"
  [ ! -d /dev/shm ] || mount -t tmpfs -o nosuid,nodev,mode=1777 none /dev/shm || fail "cannot mount /dev/shm"
  : > /mnt/out && exec 7< /mnt/out || fail "cannot make its output file"
  if [ -n "$snap" ]; then  # unpacked by that uid itself, behind the same wall: its files are its own with no chown
    run tar -xf - <&6 > /mnt/out 2>&1 || { cat <&7; fail "uid $id cannot unpack $snap"; }
  fi
  py=$1; shift 4; [ "$#" -gt 0 ] || set -- -c "import os; print(\"uid\", os.getuid(), \"pid\", os.getpid(), \"cwd\", repr(os.getcwd()))"
  < /dev/null > /mnt/out 2>&1 run "$py" "$@"
  rc=$?; cat <&7; echo "rc=$rc"; exit "$rc"' "$u" "$py" "$id" "$m" "${SNAP:-}" "$@"  # the interpreter under test, by its path
