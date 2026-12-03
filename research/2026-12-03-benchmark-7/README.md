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
still need Linux as below. The script takes a Holdshort clone and a NEW_ROOT that does not exist yet, creates
NEW_ROOT, and writes only inside it. It rebuilds each head's executor work directory there: `git archive` of the head
with ADR-0006 removed, the head's `probes/`, and for `dc4eeeb` the shim venv. Any failure in that setup stops it
before a probe runs. Each command runs as an argument vector, so a path is never read as shell code.

`rerun/compare.py` then checks both reruns, the historical one and the new one:
- each summary must list exactly the twenty runs, each once, and every run must have its log;
- each run's exit code must match;
- each log must record the run's result, read from the probe's own records (its JSON lines or printed fields);
- for R9/F10, the reason text must be identical whether the keeper's group signal was refused or sent.

    rerun/rerun-anywhere.sh /path/to/holdshort-clone /new/scratch/root
    python3 rerun/compare.py rerun/summary.txt /new/scratch/root/rerun/summary.txt

It needs Linux with unprivileged user and PID namespaces, and root for the two `01-R16-real` runs, which drop to uid
65534. Every probe that signals runs as pid 1 of a disposable PID namespace. `CONTAIN=<wrapper>` runs each command
through a wrapper that puts it in a fresh pids cgroup, as the original run did.

Verified on 2026-12-03, with that wrapper, from a NEW_ROOT whose path contains spaces: 20 of 20 runs ended as
recorded, and the historical logs passed the same checks (`rerun/relocated-check.txt`). `rerun/check-tooling.sh` runs
the negative checks, and its output is `rerun/tooling-checks.txt`:
- bad, empty or existing paths are refused before anything is written;
- a failed `git archive`, venv or probe copy stops the setup;
- `compare.py` rejects empty, incomplete, duplicated or unexpected summaries, a missing log, a changed exit code, a
  log that records no harm, and R9/F10 reasons that differ.
The historical `rerun.sh`, summary and logs are unchanged.
