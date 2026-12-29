# The gate of PR #5, and its kept counterexamples

`gate-skill.py` is the gate the break-test skill's pull request #5 (branch `claude/break-test-lessons-179`) was reviewed with, from round 7 to the final head, `e2c2943`, merged into `main` as `cb984e7` on 2026-12-28. It checks the skill's form, builds and validates the zip, then extracts every recipe from the files of `break-test/references/`, with each script of `break-test/scripts/` put where the text names it, and runs it as written, comparing each output with what the text says. Every finding a GPT review round or a break test reproduced was kept here as a check that failed on the head it was found on and passes once it is fixed. `inventory.md` lists them, with where each came from.

## Files

- `gate-skill.py TREE WORK`: the gate. `TREE` is a checkout of this repository with the skill in `break-test-20261006T054659Z-1-001/break-test`, `WORK` an empty scratch directory. Each check prints `CHECK <name>: PASS|FAIL|NOT PROBED <detail>`, and the last line is `GATE: <passed> PASS, <failed> FAIL, <n> NOT PROBED, <run> run`; it exits 1 on any FAIL.
- `run-contained.sh LOG CMD...`: runs CMD in the pids cgroup `/sys/fs/cgroup/pids/btgate` (`/sys/fs/cgroup/btgate` on a host with version 2, by reading alone: not tried on one, and CMD leaves the caller's memory and CPU limits there; made if missing), writes its output to LOG, and prints `rc=<status> left=<processes left> peak=<pids.peak>`. It exits with CMD's status, or 9 when it could not run CMD contained (no cgroup, a process in it or in a cgroup below it already, CMD could not join it), when it could not read the cgroup's process list or its `pids.current`, or when CMD left a process behind, in it or below it (it prints the ones in the cgroup itself). It counts by `pids.current`, which counts the cgroups below too, and drops a moment after a process is reaped: where the cgroup lists no process of its own and the count is still above 0, it waits up to 5 seconds for 0, before the run and after it, and a count still above 0 then is a process in use or left. `BT_CGROUP` names another cgroup; the gate's own self-test makes one of its own, under a name no other run has, and cleans up only that one. One run at a time per cgroup: a second run on a cgroup whose lock another run holds (`flock` on a file in `/tmp` named after the cgroup) is not run, exit 9. CMD gets `BT_IN_CGROUP`, the cgroup it runs in, which is how the gate finds its own, whatever the cgroup's name or hierarchy. A count above 0 with no process listed in the cgroup or below it after the 5 seconds is a task that exited and was not reaped (a PID 1 that never waits for orphans) or one this shell cannot see: still 9, printed as `COUNTED, NOT LISTED`, not as a process running.
- `inventory.md`: one row per kept counterexample.

## Running it

The skill is kept in [Break-Test-Skill](https://github.com/StepenkoAnatoli/Break-Test-Skill) now, and is not in this repository any more. These lines, run in this directory, fetch it and check it:

```sh
(
S=$(mktemp -d)  # the run's scratch directory
T="$S/tree" K="$S/tree/break-test-20261006T054659Z-1-001/break-test"  # a clone of this repository, with the current skill put in it
git clone -q "$PWD/../.." "$T" && git clone -q https://github.com/StepenkoAnatoli/Break-Test-Skill "$S/skill" &&
  mkdir -p "$K" && cp -R "$S/skill/SKILL.md" "$S/skill/references" "$S/skill/scripts" "$K/" || exit
BT_VALIDATE=/path/to/skill-creator/scripts/quick_validate.py sh run-contained.sh "$S/gate.log" \
  /usr/bin/python3 -I gate-skill.py "$T" "$S/work" < /dev/null
status=$?  # the gate's own: 1 on any FAIL; 9 when it could not run contained or left a process
tail -1 "$S/gate.log"
exit "$status"
)
```

- Root with `CAP_SYS_ADMIN` (mount and PID namespaces, overlayfs, seccomp, bind mounts) runs the root-only checks; as another user, or as root without that capability (most containers) or kept from mounting, they are NOT PROBED with that reason. Even as root, a check whose other needs the host lacks (a cgroup of its own, `BT_RELOC_PY`, both `python3.11` and `python3.12` in `/usr/bin`, a directory it cannot read, which root never meets) is NOT PROBED, each with its reason; `inventory.md` lists them, and the gate requires a reason in every NOT PROBED record.
- `pandoc` (3.x, its `gfm` reader) on PATH: the gate reads the history heading, the history table, the inventory's table and code fences through it, as CommonMark and GFM define them, and checks each table line as written; without it those checks are NOT PROBED with that reason (R91-F1 to R91-F3). `BT_PANDOC` names another pandoc, or one that is not there for a run without it.
- `BT_VALIDATE` names skill-creator's `quick_validate.py` (it needs PyYAML, and runs under `/usr/bin/python3`). It is not copied here.
- `BT_RELOC_PY`, optional: the directory of a relocatable Python (a python-build-standalone build, such as one `uv python install` makes). The checks that build a throwaway root with `/mnt` as a link use it; without it they are NOT PROBED.
- `BT_ZSH`, optional: a zsh that is not on PATH, for the check that reads `layout.sh` with zsh; without any zsh it is NOT PROBED.
- The recipes run under the first `python3` on PATH: put another version first to run them under it.
- One check (BT2-H8, the interpreter under test) uses `/usr/bin/python3.11` and `/usr/bin/python3.12` as a version manager's two choices; it was written on a host that has both.
- Where no such cgroup can be made (an unprivileged container, another user), run the gate without the wrapper: `/usr/bin/python3 -I gate-skill.py "$T" "$S/work" < /dev/null > "$S/gate.log"`, with `BT_VALIDATE` as above. What a timed-out command leaves outside its session is not looked for then.
- A run takes about three minutes. Ended from outside (SIGTERM, SIGHUP, Ctrl-C), it ends the command that runs, removes what it made and prints the summary as a FAIL. A cgroup or a process that one of its own tests had just made can stay then: the cgroup's name begins with `selftest-`.
- `/bin/sh` is dash, as on Debian and Ubuntu: where it is bash, some checks (nine, when it was tried) compare with dash's wording or behaviour and FAIL.
- The gate uses nothing of the caller's git settings or the machine's, and a home of its own under `WORK`.
- `TREE` and `WORK`: paths without spaces or shell metacharacters. Many of the older checks put them into shell commands as they are; the wrapper's own checks quote them.
- One suite at a time on the machine, and stdin from `/dev/null` (a socket on stdin makes bash read its rc file).

The pull request's runs used it under the system Python, Python 3.10 to 3.15, env -i (with a PATH, and with none: the gate then takes the default search path, `/bin:/usr/bin`), `LC_ALL=C` with `TZ=Pacific/Kiritimati`, `de_DE.UTF-8` with `TZ=America/St_Johns`, an autocrlf clone, `ulimit -n 256`, `unshare -n`, one CPU, and as uid 1000 in a PID and mount namespace; the commit messages on the branch give each head's results.
