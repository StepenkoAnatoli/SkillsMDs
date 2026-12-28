# Research inputs

Material that informs a change to a skill. These files are inputs, not skill text, and nothing here is loaded by a skill.

## 2026-12-03: making break-test find bugs that code-reading reviews find

- `2026-12-03-gpt-contract-probes-prompt.md`: the question put to GPT. It is pinned to this repository at `0ed0a7f` and to Holdshort PR #175 (base `25d5308`, final head `2055b3b`).
- `2026-12-03-gpt-contract-probes.md`: GPT's answer, verbatim. It proposes:
  - a claim ledger and six reasoning failures for a fresh-context reviewer;
  - contract probes that turn each hypothesis into a repro with controls;
  - a blind benchmark on the old #175 heads.
- `2026-12-03-pr175-break-test-pack/`: the break test of Holdshort #175 at `2055b3b`, with its report (`report.md`) and the scripts it used:
  - the cgroup containment;
  - the venv `sitecustomize` shims that remove `os.waitid` and the pidfd calls;
  - the signal recorder;
  - the failure-set comparison.

  Set `BT_SCRATCH` to the run's scratch directory before running `gate.sh` or `probes2.sh`.

Adopted on 2026-12-03, condensed, in `break-test/SKILL.md` (principle 9, two definitions, section 3A, the report's contract-probe rows) and `references/probe-recipes.md`, since split (`references/contract-probes.md`, `references/history.md`: "Contract probes", "What #175's reviews taught"):
- the six reasoning failures and the fresh-reader hand-off, with examples from other domains than #175's, so the skill teaches the method and does not carry #175's answers (GPT's section E7);
- GPT's recipe for Python started with `-E`, `-s` or `-I` replaced by a venv whose site-packages holds the shim behind a `.pth` file: it reaches `-I`, `-E -s` and cleaned-environment starts, and is not shadowed by a standard-library `sitecustomize`, which shadowed the venv `sitecustomize` of #175's run on this session's Python 3.13;
- the recorder's `LOGPATH` fallback and `child_state`, from the #175 pack;
- deterministic pid reuse in a PID namespace through `ns_last_pid`.

The benchmark's pilot (`ff1ebfa`, `01384eb`) is in `2026-12-03-pilot-benchmark/`.

## 2026-12-20: the gate of PR #5 and its kept counterexamples

- `2026-12-20-pr5-break-test-gate/`: the gate PR #5 (`claude/break-test-lessons-179`) was reviewed with, which runs every recipe it changed as written and keeps each reproduced finding, from every GPT review round from 7 on, thirty break tests and the Codex reviews, as a check. `inventory.md` lists them; `README.md` says how to run it. Kept here as section 3A, step 5 of the skill asks, so that a later head, in another session, can rerun them.
