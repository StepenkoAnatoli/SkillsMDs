# Seven-head benchmark of the contract probes (2026-12-03)

The run the pilot (`../2026-12-03-pilot-benchmark/`) called for: section 3A of the break-test skill, as merged on
SkillsMDs `main` at `d8df47c`, applied blind to the seven old heads of Holdshort PR #175 (base `25d5308`). GPT's bar
for calling section 3A validated is at least 80% of the known defects recovered overall and at least 50% on each head.

**Result: 10 of 21 known defects recovered (48%). The bar is not met, and section 3A stays provisional.**

## Setup

- **Snapshots.** Each head was exported with `git archive`, so it had no history and no later commit messages. ADR-0006,
  which records the reviews' findings, was withheld. Each work directory held the snapshot, the PR's diff from
  `25d5308` to that head, and the skill at `d8df47c` without its history sections ("What #175's reviews taught" and
  Provenance).
- **Two agents per head, each fresh.** The author (`author-brief.md`) read the code and wrote hypotheses under section
  3A step 1, without running probes. A separate executor (`executor-brief.md`) ran only the author's hypotheses, with
  controls, under steps 2-4. Signals to ids that may be reused were sent only inside disposable user and PID
  namespaces.
- **Blindness was by instruction.** The briefs forbade reading other paths, and nothing enforced it. The run was not
  blind to failure 1's stable-handle trace, which was added after the pilot missed R9 and R15.
- **Key before run.** `scoring-key.md` was written from ADR-0006's red-first test record at about 15:55Z, before any
  agent started. That time is the scorer's own record. `scoring-key.sha256` identifies the copy that was scored
  against; it cannot show when the key was fixed.
- **Scoring rules, fixed before the run** (from the pilot's plan):
  - 0 not found; 1 a general concern; 2 a specific counterexample proposed; 3 reproduced on that head with a control.
  - A 3 needs the scorer's own rerun of the probe and its control, not only the executor's report.
  - An ambiguous match scores 3 only when the reproduced violation is the key entry's invariant with the same practical
    consequence; otherwise it scores 2. The scorer writes down why.

## Result

| Head | Recovered | Found (score 3) | Missed |
|---|---|---|---|
| `ff1ebfa` | 2/2 | R1, R3 | |
| `d301f9d` | 2/2 | R5, R7 | |
| `da8ec95` | 2/5 | R2, R4 | R6, R9, R10 |
| `dc4eeeb` | 2/3 | R12, R13 | CAP |
| `767abc6` | 0/1 | | R12b |
| `01384eb` | 1/5 | R16 | R9, R12b-variant, R14, R15 |
| `3f2101d` | 1/3 | R9/F10 (ambiguous, scored 3 with the reason given) | R14-midrun; R16-wording scored 2 |

- Overall 10/21 = 48%. Four heads are below 50%: `da8ec95`, `767abc6`, `01384eb` and `3f2101d`.
- Eleven key entries scored 2 or 3, and ten of them scored 3. The scorer reran all ten, and every control was clean
  (`rerun/`). The one at 2, `3f2101d` R16-wording, was not a failed reproduction. The author proposed, and the executor
  reproduced, a different wording failure from the keyed scenario, and the scoring rule gives that a 2.
- R7, which GPT named as required, was recovered. R14 (both forms) and the macOS/XNU class were not.

`scores.md` has the evidence for each row.

## Misses

Eleven key entries scored below 3.

- **Variants of the process's own signal disposition (4 misses: R12b, R12b-variant, R14, R14-midrun).** If the
  supervising process ignores SIGCHLD or has `SA_NOCLDWAIT` set, the kernel reaps its children by itself, so a recorded
  pid can be reused while the code still holds it. The base case was found: `dc4eeeb` R12, SIGCHLD ignored from Python,
  scored 3. No author proposed any of the four variants:
  - a disposition set natively, which Python's `signal` module does not show, or `SA_NOCLDWAIT` (R12b);
  - a child that still runs, checked while children are reaped at exit (R12b-variant);
  - a keeper started while children are reaped at exit, or reaped by the kernel mid-run, with the disposition restored
    before the supervisor acts (R14, R14-midrun).
- **A stable handle opened from a reusable id (3 misses: R9 on two heads, R15).** A pidfd opened by pid binds to
  whichever process holds that pid at that moment. Failure 1's stable-handle trace names this case, and no author
  applied it to the place where the handle is opened.
- **One each:** the older-kernel fallback (R6), the death sweep stopping at an empty scan (R10), the tests'
  capability probes (CAP), and `3f2101d` R16-wording, which scored 2 as described above.

## Outside the key

Authors proposed 68 hypotheses across the seven heads. Executors reported 60 reproduced, 6 unverified and 2 not probed
(they need macOS or Windows). Beyond the matches in the key, the scorer did not judge which of the reproduced
hypotheses are defects under the PR's intent, so this run gives no false-finding rate. The benchmark's plan asked for
the false findings to be published. That criterion is still open, beside the recovery bar that was not met.

Reproduced findings outside the key that were checked against Holdshort's later `main`:

- A process whose main thread has exited while another thread runs reads as a zombie, and every cleanup leaves it
  running. Six of seven authors proposed it; it reproduced on five heads and in the pilot. Fixed on Holdshort `main` by
  PR #178.
- `_pidfds()` tests only `pidfd_open`. With a seccomp filter that refuses `pidfd_send_signal`, every cleanup signalled
  nothing (`dc4eeeb` H7, `01384eb` H6). Reproduced on Holdshort `main` at `b3d108e`; the fix is Holdshort PR #179.
- The command's pid stays excluded from reaping after the command is reaped, so a zombie that takes the pid is never
  reaped and the cleanup reports FAILED (`ff1ebfa` H4, `767abc6` H4, `3f2101d` H2). Also reproduced at `b3d108e`, and
  fixed by the same PR.

## Cost and limits

- About 4.2M tokens for the fourteen agents and the scorer's reruns.
- One run per head, so there is no measure of variance.
- The key, the skill text under test and the scoring are by the same session.
- Every run was on Linux 6.18. Nothing was run on macOS or Windows.

## Files

- `scoring-key.md`, `scoring-key.sha256`, `scores.md`: the key, its hash and the scores.
- `author-brief.md`, `executor-brief.md`: the two prompts, with `{DIR}` and `{ROOT}` as placeholders.
- `<head>/hypotheses.md` (the author), `<head>/results.md` and `<head>/probes/` (the executor, with saved output).
- `rerun/rerun.sh`, `rerun/summary.txt`, `rerun/*.log`: the scorer's reruns of the ten score-3 results and their
  controls, as they ran. Their paths name the run's scratch directory, which no longer exists.

## Rerunning the ten scored results

`rerun/rerun-anywhere.sh` reruns the same twenty commands under a new path. That is path portability only: the runs
still need Linux as below.
- **The environment.** Run the script directly, not as `bash rerun-anywhere.sh`. Its first line starts bash with
  `-p`, so `BASH_ENV` and `ENV` are not read, no function is imported from the environment, and `SHELLOPTS`, `BASHOPTS`,
  `CDPATH` and `GLOBIGNORE` are ignored. It then executes itself again under `env -i` with only `PATH` and `CONTAIN`,
  so no other variable of the caller's reaches any command it runs. `tree-check.sh` and `check-tooling.sh` do the same
  (with `PATH` only).
- **Inputs first.** Before it writes anything, it checks the paths, the Holdshort clone, each head's tree and NEW_ROOT:
  - every path, given or derived (the script's own among them), may hold only letters, digits, space and
    `. _ / + @ , = - :`. A newline, quote, `$`, backtick, backslash or glob character is refused;
  - directories are resolved physically (`cd -P`, `pwd -P`, `CDPATH` unset), and `pwd`'s output is kept whole: a
    command substitution would drop a trailing newline, so a symlink to a directory whose name ends in one would
    resolve to its sibling without it. Kept, the newline is refused;
  - `rerun/tree-check.sh` refuses a head that holds anything but regular files, so nothing extracted can lead outside;
  - NEW_ROOT must not exist yet, and its parent must. NEW_ROOT is the parent's physical path plus the given name, and
    after `mkdir` it must resolve to exactly that path and be empty.
- **Then the setup.** It creates NEW_ROOT and rebuilds each head's executor work directory there: the head's files
  with ADR-0006 removed, the head's `probes/`, and for `dc4eeeb` the shim venv.
  - The heads are named by their full commit ids; a short id could be taken by a branch or tag of that name.
  - `rerun/extract-tree.py` writes each head's files from the clone's objects: the listing from `git ls-tree`, each
    file's bytes from `git cat-file --batch`, each blob's hash checked against its id. No `git archive` and no `tar`:
    so no attribute (`.git/info/attributes`, a local `core.attributesFile`, `export-ignore`, `export-subst`, `eol`, a
    filter driver) changes what is written, and no filter command runs. Replacement refs are not read
    (`--no-replace-objects`) and no transport may be used (`protocol.allow=never`). Afterwards the directory must hold
    exactly the tree: its files, as regular files, and only the directories that hold them (no empty one). That
    last check walks the directory by path; nothing but the script writes there while it runs (the writes themselves
    go through descriptors and never follow a symlink).
  - git gets an emptied environment and no user or system configuration; the one setting it needs, `safe.directory`
    for the clone, is on its command line.
  - Python runs as `python3 -I -B` with an emptied environment, so no `PYTHON*` variable or user site reaches it and no
    bytecode is written.
  - The venv's site-packages must resolve, physically, inside NEW_ROOT.
  - Every work directory the twenty runs use is checked to be inside NEW_ROOT, then its `tmp/` is made and checked,
    before the first probe starts; a run only asserts that this was done. The `da8ec95` and `01384eb` commands set
    their own TMPDIR, to their executor's `tmp/`: those two are checked before the first probe too.
  - Any failure stops the setup before a probe runs.
- **The runs.** Each command runs as an argument vector, so a path is never read as shell code. Each gets an emptied
  environment: PATH, HOME inside NEW_ROOT, and TMPDIR inside its work directory.

**The trust boundary.** The script's own writes stay inside NEW_ROOT. Trusted: the operating system and `/bin/bash`
(and how a process starts, before the script's first line), the programs on the caller's PATH (`python3`, `git`,
`unshare`, `timeout`, coreutils), the `CONTAIN` wrapper, and the probes. The clone is trusted to hold the seven
commits, not to leave what is extracted unchanged: its attributes and replacement refs are not read, and each blob is
checked against its id. Its local configuration is still read by git's plumbing commands (and, in the harness, by the
upload-pack of the one fetch from it), none of which runs a configured command here: the one setting that would make
upload-pack run a command, `uploadpack.packObjectsHook`, git honours only from protected configuration (system, global
or command line), never from the repository's own, and the harness shows a clone's own one does not run. The probes are the benchmark's own code and write in their work directories and TMPDIR, and
the PID namespaces end whatever they start. Nothing here sandboxes their filesystem access. The path checks are not
race-resistant either: another process changing the filesystem while the script runs is outside the guarantee.

So the scripts protect against inherited settings that change what Python, git or bash do (the `PYTHON*` and `GIT_*`
variables, `BASH_ENV`, exported functions, user and system git configuration, the clone's attributes and replacement
refs). They do not protect against a hostile execution environment: a replaced `/bin/bash` or program on PATH, or a
setting that acts when a process starts (such as `LD_PRELOAD` on the first bash, before it re-executes itself).

`rerun/compare.py` then checks both reruns, the historical one and the new one:
- each summary must list exactly the twenty runs, each once, then the line that ends the rerun, and every run must
  have its log. Every summary line that starts with `===` must be one of those, whole: a malformed entry (such as
  `rc=0x` beside a run's genuine entry) is rejected, not skipped;
- each run's exit code must match;
- each log is read whole, line by line, against the lines its probe prints (the probes are in `<head>/probes/`): every
  line must be one of them, at its place, and a record is found by its place, never by what its text looks like. A
  line the probe does not print there (a line no probe prints, a second result, a record that is not JSON at all,
  with or without a brace), a missing line, a log cut short (no final newline), or a containment line other than
  `CONTAINMENT: empty, removed` is rejected. Every JSON record is parsed strictly: one that names a key twice, at any
  depth, is rejected (`json.loads` would keep the last value), and so is one holding `NaN`, `Infinity` or
  `-Infinity`, which `json.loads` accepts and JSON does not have, or a number too large to be finite (`1e999`, which
  `json.loads` turns into infinity). The values a probe prints with `repr` (R13's
  heartbeat, R1's cleanup record and the like) are parsed as Python literals the same way, keys compared as a dict
  compares them (so `1` and `True` are one key), and with no float that is not finite. From those records, the result.
  That includes the observer:
  - for R1, R3 and R4, that it took the reaped id and was killed (in the controls, that it did not and was not). For
    R1 also that SIGTERM and then SIGKILL, in that order, went to its group; in R1's control exactly one SIGTERM, which
    found no process (`ff1ebfa`'s cleanup sends SIGKILL only to a group still alive after the grace period). A record
    R1's probe prints once for a run of identical ones (`signal (x2)`) counts as often as it says. In both of R3's
    cases the supervisor's signal to the id is SIGKILL. For R1 and R3, every signal record that could reach P or the
    observer is checked, not only the expected ones. The process groups come from the evidence, not from an
    assumption that a group's id is a pid: before R was made, no process held P as its pid, group or session (the
    probe's `before` line, required to say so), and R leads its own group (it calls `setsid()`); every group signal
    carries the members the recorder read from `/proc` just before it. A record can reach P or R when its target is P
    or R, as a pid or a group, or when P or R is among the members of the group it signalled, whatever that group's
    id. Each such record must be the expected `killpg` of P's group, from the expected function and role, so a record
    more, by another mechanism, caller, role or group, is rejected; a broadcast (`kill` of 0 or -1), a group signal
    without its members, or a record of the wrong shape is rejected too. Other signals, such as R1's SIGKILL to its
    own descendant G, are left alone. The function and role are the strings the recorder wrote from the stack and the
    process it ran in: the check reads the record, it does not authenticate a call stack;
  - for R2's control, that no replacement was signalled and each is alive;
  - for R13, one verdict, the heartbeat and the keeper's signal count; every line after the count is a signal record,
    and there must be exactly that many (up to the eight the probe prints), each a nonzero integer signal (a JSON
    `true` is not one);
- for R9/F10, each reason must be exactly the text `3f2101d` gives for this case, the command's group id aside (the
  historical logs hold it), so it says nothing of the keeper's group. The two must be identical whether the keeper's
  group signal was refused or sent.

    rerun/rerun-anywhere.sh /path/to/holdshort-clone /new/scratch/root
    python3 -I rerun/compare.py rerun/summary.txt /new/scratch/root/rerun/summary.txt

It needs Linux with unprivileged user and PID namespaces, and root for the two `01-R16-real` runs, which drop to uid
65534. Every probe that signals runs as pid 1 of a disposable PID namespace. `CONTAIN=<wrapper>` runs each command
through a wrapper that puts it in a fresh pids cgroup, as the original run did.

Verified on 2026-12-05 with that wrapper, from a NEW_ROOT whose path contains spaces: 20 of 20 runs ended as recorded,
and the historical logs passed the same checks (`rerun/relocated-check.txt`). `rerun/check-tooling.sh` runs the
negative checks (229 checks, all PASS; `rerun/tooling-checks.txt`). It was run twice:
- given the clone as a relative path, and started with `GIT_DIR`, `GIT_TRACE` and `BASH_ENV` pointing into a watched
  directory, which afterwards held only the `BASH_ENV` script it was given: no git directory, no trace, and no sign that
  the script ran;
- given, as the clone, a hostile clone of Holdshort: `.git/info/attributes` with a filter whose smudge command writes
  into another watched directory, `export-ignore` and `eol` settings, an `uploadpack.packObjectsHook` writing into the
  same directory, and a replacement ref. Controls before the run: a plain `git archive` of that clone ran the smudge
  command; a fetch from it with the same hook in a global configuration ran that hook, and not the clone's own. After
  the run that directory was empty, and every check passed.

The harness resolves the clone to its physical absolute path before it makes anything. Its own git commands read no
system or global configuration. The caller's clone is read only by
`rerun-anywhere.sh` (the subject) and by one fetch of the seven commits, by full id, into a new bare repository in
SCRATCH. The reference trees, the controls and the hostile test clones are all made from that repository, so the
harness runs no `git archive`, and nothing that applies attributes or filters, in the caller's clone. That fetch runs
upload-pack in the caller's clone, which reads the clone's configuration: a clone whose own configuration sets
`uploadpack.packObjectsHook` (writing into the sentinel directory) is fetched from the same way, and the hook does not
run, while the seven commits arrive; the control shows the same hook in a global configuration does run. A failed
fixture step, a failed write included (the stub's and the fixture self-test's own), counts as a failure and also fails
the check that depends on it; each mutation of the evidence first shows that its unaltered copy passes. The reference trees lack only the withheld ADR-0006, removed by
its exact path, and are compared with the extractions with no exclusion. Its stub `timeout` is static code that finds its canary
file beside its own directory; it records any probe launch and runs nothing.
- Bad, empty, existing or symlinked paths are refused before anything is written, with no launch. So are a NEW_ROOT
  with a trailing newline, a NEW_ROOT under a safe-looking symlink to a directory whose name ends in a newline (in
  both cases the directory without the newline stays untouched), a SCRATCH under that symlink, paths holding a
  quote, `$(...)` or backticks (nothing in them runs), and the script run from a folder named with a quote. The stub,
  copied into a directory named with such characters, runs nothing.
- A head with anything but regular files is refused, and a failed object read, venv or probe copy stops the setup,
  with no launch.
- Whole setups run under hostile settings, each pointing into a sentinel directory: `PYTHONPYCACHEPREFIX`, `PYTHONPATH`
  and `PYTHONUSERBASE`; then `GIT_DIR`, `GIT_TRACE`, `GIT_TRACE2_EVENT`, `BASH_ENV`, exported `mkdir` and `python3`
  functions, and a git configuration that marks every file `export-ignore`; then a clone whose
  `.git/info/attributes` (every `.md` file `export-ignore`, `.py` files converted to CRLF), local
  `core.attributesFile` (every `.json` file `export-ignore`) and a filter driver (its smudge command writing into the
  sentinel directory) would change a `git archive`, and whose replacement ref swaps `ff1ebfa` for `d301f9d`. Controls
  show each of these acts on a plain `git`, `git archive` or `bash`. After each setup the sentinel directory is
  unchanged, the stub saw all twenty launches, and every head's files, bytes and exec bits, equal a plain
  `git archive` of the clean clone (ADR-0006 aside). The sentinel shows that the directory those settings point into
  is unchanged; it is not proof that nothing was written anywhere else.
- `compare.py` rejects empty, incomplete, duplicated or unexpected summaries, a missing log, a changed exit code, and
  logs altered to contradict their result. Those alterations cover R1 (the SIGKILL missing, the signals swapped), R3,
  R4, R2's control, R12, R13 and R9/F10 (among them both reasons rewritten to "its process group was successfully
  killed"). In each of the fifteen logs that hold one result record (or, for R13's control, signal records), a second,
  contradicting record is inserted before the genuine one and, separately, after it; a record that is not JSON at all
  (no brace), before and after; and a second, contradicting value for a key inside the one record, before and after
  the genuine value: each is rejected. So are R13's heartbeat naming `advancing` twice (before and after, both logs),
  or one key as `1` and as `True`; a signal record whose signal is `true`; signal records that do not parse, with and
  without a brace, before and after the genuine ones (R1, R3, R13, and R3's event records); a second `Result` line;
  signal records that name a key twice (R1, R3); a line no probe prints; a containment line that found processes
  left; a log cut short. For the controls: R1's one SIGTERM changed to SIGKILL, a SIGKILL added after it, and the
  SIGTERM counted twice (`x2`, also in the reuse case); R3's SIGKILL changed to SIGTERM. In the summary: a run listed
  twice, an unexpected run, the closing line missing, a run line after it, a run line with no space after `===`, and a
  malformed entry (`rc=0x`) before and after a run's genuine one. And: a record holding `NaN`, `Infinity` or
  `-Infinity`, at its top level and nested; a heartbeat holding `1e999`; in R1 (reuse and control) a SIGKILL to P by
  `kill`, a SIGKILL to P's group by `kill` of -P, a `killpg` of P from another caller, a `kill` of -1, and in the
  control a SIGKILL to R; a signal record with no target; in R3 (both cases) a second `killpg` of P from another
  caller, a SIGKILL to P by `kill`, and the one `killpg` of P from another function. And: a record holding `1e999`
  (top level) or `-1e999` (nested); in R1 and R3 (both cases each) P held by another process before R, and `/proc/P`
  existing before R; a SIGKILL to another group (50) whose recorded members include R (R1 and R3, both cases), and a
  `kill` of -50 likewise (R1); a group signal recorded without its members. `extract-tree.py` rejects an empty
  directory that is not in the tree, made just before its final check (its final walk patched to make one; the same
  patch making nothing passes).
- `CONTAIN` naming a wrapper whose path holds spaces passes through the re-execution under `env -i` as one word: all
  twenty launches go through it. (Unquoted, `env` would run the second half of the path as the command;
  `"${CONTAIN:+...}"` would give `env` an empty command name when `CONTAIN` is not set. The form used,
  `${CONTAIN+"CONTAIN=$CONTAIN"}`, gives one word when it is set and none when it is not.)
- Every check counts in the failure count, the sentinel's included, and a final check reads the sentinel again,
  byte for byte. `check-tooling.sh --self-test=replace` changes the sentinel's text and `--self-test=newline` only
  appends a newline: in each, the 25 checks that include the sentinel fail and the exit code is 1.
  `--self-test=fixture` makes one fixture step fail (a file where the fake git's folder is made): that step and the
  check that depends on it fail, and the exit code is 1
  (`rerun/tooling-selftest.txt`).

The historical `rerun.sh`, summary and logs are unchanged.
