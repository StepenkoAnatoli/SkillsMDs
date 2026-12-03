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

Not yet adopted. The changes to `SKILL.md` and `references/probe-recipes.md` are still to be written:
- condensed from the answer;
- with the tested venv-`sitecustomize` method for Python started with `-E`, `-s` or `-I`, in place of the answer's own recipe;
- piloted on two old heads (`ff1ebfa`, `01384eb`) before the full benchmark.
