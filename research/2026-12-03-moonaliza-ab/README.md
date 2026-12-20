# A blind A/B of section 3A's wording on MoonAliza (2026-12-03)

**Question.** The seven-head benchmark of section 3A (PR #3, `research/2026-12-03-benchmark-7/`) missed two families
of defect: a reusable id turned into a handle with nothing keeping it bound to the original, and process-wide state
the code inherits and does not set. A wording change aimed at both was drafted. Does it make fresh reviewers propose
better hypotheses on a project the benchmark did not use?

**Answer: no measurable gain. The wording change was not adopted** (the owner's decision, 2026-12-05). The skill's text
is unchanged; the wording tested is kept here (`wording-tested.diff`) so it is not lost.

## Setup

- **Project:** MoonAliza at `88bc16e` (the owner's Electron/TypeScript Windows coding assistant with a C++ Windows
  helper), from `git archive` without history or `.claude/`. In scope: the code that starts, owns, identifies, inspects
  and stops processes (`native/host.cpp`, `native/connection.cpp`, `src/tools/commands.ts`, `src/main/commands.ts`,
  `src/models/managed-ollama.ts`, `owned-transport.ts`, `managed-provider.ts`) and their tests, treated as a change
  added whole. The brief is `brief.md` (`{DIR}` stands for each reviewer's own folder).
- **Arms:** two fresh-context reviewers per arm, each in its own folder with the project and the skill text only (no
  network, no other files, no earlier reviews), writing hypotheses as section 3A step 1 asks.
  - A (A1, A2): `break-test/SKILL.md` and `references/probe-recipes.md` as at `d8df47c`, without their history
    sections (SKILL.md's "Provenance", the recipes' "What ... taught" sections), so neither arm reads how the skill
    was made.
  - B (B1, B2): the same, with the draft wording (`wording-tested.diff`): failure 1 asks for every place the code turns
    an id into a handle and what keeps it bound there; a new failure 7, "State the code inherits and does not set". Its
    examples are from other domains than the benchmark's, so it does not carry the benchmark's answers.
- **Blind:** the reviewers did not know there were arms. The comparison was made from their files afterwards.
- **What it measures:** which hypotheses reviewers propose. The helper is Windows-only and this session ran on Linux, so
  the A/B itself ran nothing. Afterwards an executor ran, once each, the eight deduplicated hypotheses that could run on
  Linux (`executor-results.md`); the others were not run.

## Results

| | A1 | A2 | B1 | B2 |
| --- | --- | --- | --- | --- |
| Hypotheses written | 10 | 9 | 7 | 6 |
| Inherited state (the new failure 7's family) | the helper path taken from the working directory | Node's own job object | the working-directory helper | the working-directory helper |
| An id or path turned into a handle (failure 1) | hash checked, then the file launched by path | cleared it as a documented limitation | the same hash-then-launch gap | the same hash-then-launch gap |

The new wording made the B reviewers name inherited state explicitly, but the A reviewers found the same issues under
the current wording, and the B arm wrote fewer hypotheses.

Of the eight hypotheses the executor ran (`executor-results.md`; each row cites every reviewer who proposed it):

| | Proposed by | Result |
| --- | --- | --- |
| P1 storage-overlap check misses `..home` | A1, A2 | REPRODUCED |
| P2 a secret cut at the output limit escapes redaction | A1 | REPRODUCED |
| P3 the default helper path depends on the working directory | A1, B1, B2 | REPRODUCED (mechanism; latent in the app) |
| P4 a "failed" record after the command ran | A1, A2, B1, B2 | REPRODUCED (TS chain; native trigger unverified) |
| P5 a failed start faults the scheduler | A2 | REPRODUCED (latent: not wired into main) |
| P6 an output-limit stop recorded as cancelled | B2 | REPRODUCED |
| P7 the executable swapped after its hash check | A1, B1, B2 (A2 cleared it as documented) | behaviour reproduced; a documented limitation |
| P8 the loaded-model check between two snapshots | A2 | UNVERIFIED (rests on Ollama's behaviour) |

Reproduced defects proposed by each arm: A, 5 (P1 to P5); B, 3 (P3, P4, P6). This counts only the hypotheses that
could run here; the Windows-only ones are unrun.

**Reading.** With two reviewers per arm, neither the hypothesis counts nor the reproduced counts are evidence for or
against the wording; they do not show a gain. GPT's caution on the benchmark applies too: changing the text to name
what one benchmark missed risks fitting the skill to that benchmark. A wording change should be tried later on a
project neither the benchmark nor this A/B used, with more reviewers per arm.

**Cost.** About 1.4M tokens for the four reviewers.

**What came of it.** The reproduced defects were fixed in MoonAliza's own pull requests (P2, P4, P6 in one, P1, P3, P5
in another), each through its own review.

## Files

- `brief.md`: the reviewers' brief.
- `wording-tested.diff`: arm B's SKILL.md against arm A's (the only difference; the recipes were the same).
- `hypotheses/A1.md`, `A2.md`, `B1.md`, `B2.md`: the four reviewers' records, as written.
- `executor-results.md`: the executor's results for the eight Linux-runnable hypotheses, as written. Its commands
  name `$WORK`, the executor's work folder, which no longer exists; the probe files were in that folder, not here.
