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
  agent started. `scoring-key.sha256` holds its SHA-256, which is unchanged.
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

- Overall 10/21 = 48%. Three heads are below 50%.
- Conversion: 10 of the 11 known defects that an author proposed specifically (score 2 or 3) were reproduced.
  The scorer reran all ten, and every control was clean (`rerun/`).
- R7, which GPT named as required, was recovered. R14 (both forms) and the macOS/XNU class were not.

`scores.md` has the evidence for each row.

## Misses

- **The process's own signal disposition (4 misses: R12b, R12b-variant, R14, R14-midrun).** If the supervising process
  already ignores SIGCHLD or has `SA_NOCLDWAIT` set, the kernel reaps its children by itself, so a recorded pid can be
  reused while the code still holds it. No author asked what process-wide state the code inherits and does not set
  itself.
- **A stable handle opened from a reusable id (3 misses: R9 on two heads, R15).** A pidfd opened by pid binds to
  whichever process holds that pid at that moment. Failure 1's stable-handle trace names this case, and no author
  applied it to the place where the handle is opened.
- **One each:** the older-kernel fallback (R6), the death sweep stopping at an empty scan (R10), and the tests'
  capability probes (CAP).

## Outside the key

Authors proposed 68 hypotheses across the seven heads. Executors reported 60 reproduced, 6 unverified and 2 not probed
(they need macOS or Windows). Beyond the matches in the key, the scorer did not judge which of the reproduced
hypotheses are defects under the PR's intent, so this run gives no false-finding rate. Reproduced findings outside the
key that were checked against Holdshort's later `main`:

- A process whose main thread has exited while another thread runs reads as a zombie, and every cleanup leaves it
  running. Six of seven authors proposed it; it reproduced on five heads and in the pilot. Fixed on Holdshort `main` by
  PR #178.
- `_pidfds()` tests only `pidfd_open`. With a seccomp filter that refuses `pidfd_send_signal`, every cleanup signalled
  nothing (`dc4eeeb` H7, `01384eb` H6). The code is unchanged on Holdshort `main` at `b3d108e`; a check there is pending.
- The command's pid stays excluded from reaping after the command is reaped, so a zombie that takes the pid is never
  reaped and the cleanup reports FAILED (`ff1ebfa` H4, `767abc6` H4, `3f2101d` H2). Also unchanged at `b3d108e`, also
  pending.

## Cost and limits

- About 4.2M tokens for the fourteen agents and the scorer's reruns.
- One run per head, so there is no measure of variance.
- The key, the skill text under test and the scoring are by the same session.
- Every run was on Linux 6.18. Nothing was run on macOS or Windows.

## Files

- `scoring-key.md`, `scoring-key.sha256`, `scores.md`: the key, its hash and the scores.
- `author-brief.md`, `executor-brief.md`: the two prompts, with `{DIR}` and `{ROOT}` as placeholders.
- `<head>/hypotheses.md` (the author), `<head>/results.md` and `<head>/probes/` (the executor, with saved output).
- `rerun/rerun.sh`, `rerun/summary.txt`, `rerun/*.log`: the scorer's reruns of the ten score-3 results.

The probes and logs keep the absolute paths of the run's scratch directory, which no longer exists. To rerun a probe,
rebuild the head's work directory as described above and change those paths.
