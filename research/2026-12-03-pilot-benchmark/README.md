# Pilot of the contract-probe benchmark (2026-12-03)

GPT's proposal (`../2026-12-03-gpt-contract-probes.md`, section E) keeps section 3A only if a blind run on #175's old
heads recovers most of the defects its reviews found. This pilot ran two of the seven heads: `ff1ebfa` (round 1, the
easiest) and `01384eb` (round 5, among the hardest).

- **Setup.** Each head was snapshotted with `git archive`, so it had no history and no later commit messages, and
  ADR-0006 was withheld. One fresh agent per head got the snapshot, the PR's diff from `25d5308`, and the skill
  (this branch at `dbbed9e`) without its history sections. It wrote hypotheses under section 3A and ran each as a
  counterexample. Blindness was by instruction: the agents could have read other paths, and both reports say they
  did not.
- **Scoring.** `scoring-key.md` was written from ADR-0006's red-first test record before either agent ran.
  `scores.md` was written after: 0 not found, 1 a general concern, 2 a specific counterexample proposed, 3 reproduced
  on that head's code with a control.
- **Result.** 4 of 7 known findings recovered (score 3):
  - `ff1ebfa`: R1 and R3 (2/2);
  - `01384eb`: R14 and R16 (2/5). R9 and R15 (a pidfd opened by pid) were missed, and R12b's variant was only touched.

  Both agents also reproduced defects outside the key. `01384eb`'s H1-H3 is a command whose main thread has exited
  while another thread runs: it reads as a zombie and is skipped by cleanup. It is checked against Holdshort's
  current main separately.
- **Limits.**
  - n = 2.
  - The same agent wrote and ran the hypotheses; section 3A asks for a separate reviewer.
  - The prior skill's probe 7 already named R1's class.
  - GPT's thresholds (80% overall, at least 50% per head) are for the seven-head run; `01384eb` alone is below 50%.

Each folder holds the agent's `hypotheses.md`, `results.md` and its probe scripts with their saved output.

## What this pilot does not establish, and what comes next

GPT's review of PR #2 (round 1): the pilot shows the method can find defects, including ones outside the key. It does
not show the method reliably recovers the known ones. On the harder head it recovered 40%. Section 3A is therefore
marked provisional in `SKILL.md`. Still required before it is called validated:

1. **The seven-head benchmark** (`ff1ebfa`, `d301f9d`, `da8ec95`, `dc4eeeb`, `767abc6`, `01384eb`, `3f2101d`). Each
   head gets a separate hypothesis author and executor, each a fresh agent, with snapshots built as here. Both the
   misses and the false findings are published.
2. **The scoring rules, fixed before that run.**
   - A score of 3 needs a counterexample and control that the scorer has rerun, not only the agent's report.
   - An ambiguous match counts as 3 only when the reproduced violation is the key entry's invariant with the same
     practical consequence; otherwise it is 2. The scorer writes down the reason for each ambiguous match.
3. **A note on blindness.** Failure 1's stable-handle trace was added after this pilot missed R9 and R15. A later run
   is not blind to that wording for those two findings, and its report says so.

In this pilot the four score-3 results were rerun by the scorer from the agents' saved probes. See `rerun.md`.
