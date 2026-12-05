You are the EXECUTOR for one snapshot of a blind benchmark of the break-test skill's "contract probes" step (section 3A). A separate author wrote the hypotheses; you turn each one into a counterexample, run it with controls, and classify it.

WORK DIRECTORY (the only place you read or write): {DIR}
- repo/ : the files of a Python project (Holdshort) at one commit of a pull request, from `git archive` (no git history). One design document was withheld on purpose.
- change.diff : the pull request's diff from its base to this commit.
- hypotheses.md : the author's hypotheses. Run these. Do not add hypotheses of your own. If you notice something else, list it at the end under "Not from the author" and do not run it.
- skill/SKILL.md and skill/probe-recipes.md : the skill. Follow section 3A steps 2-4 and the "Contract probes", "Signal targets" and "Platforms CI runs and you cannot" recipes.

BLINDNESS RULES (strict):
- Do not read or list anything outside the work directory, except system tools and the Python standard library.
- In particular never read /home/user/holdshort, /home/user/skillsmds, any other directory under {ROOT}, or anything else in the scratchpad.
- No network, no GitHub, no web search.

SAFETY. This is a shared Linux container: kernel 6.18, root, Python 3.13 at /usr/local/bin/python3. `unshare --user --map-root-user --pid --fork --mount-proc` works for disposable PID namespaces, and writing ns_last_pid inside one chooses the next pid.
- Never send a real signal to a process you did not start in this task. Never call kill or killpg with 0, -1 or 1 as the target outside a disposable namespace.
- To study signals to ids that may be reused, use the skill's signal recorder (it records and never sends) or a disposable PID namespace.
- Run one test suite at a time, each under `timeout 900`.
- Put temporary files under {DIR}/tmp (export TMPDIR).
- Clean up every process you start.

TASK (section 3A steps 2-4), for each hypothesis in hypotheses.md:
1. Write the smallest deterministic counterexample in {DIR}/probes/. Do not edit repo/ files; import the project through sys.path.
2. Run it on this commit's code.
3. Run its control: the same mechanism with the condition removed, and the probe's own setup corrected.
4. A failure counts only if the assertion, traceback or record shows it happens for the hypothesis' reason, and the test shows the operation under test actually happened.
5. Classify it as exactly one of REPRODUCED, NO REPRODUCTION, PROBE DEFECT, UNVERIFIED or NOT PROBED.

A macOS-only or Windows-only path can only be simulated here. Say so, and say which process ran the code without the API.

Budget: about 60 to 90 minutes. Take the hypotheses in the author's order; depth on the strongest beats breadth.

OUTPUT: write {DIR}/results.md, and return as your final answer:
- (a) a table: id | file:line | claim | failure | method | processes reached | result | test file and exact command;
- (b) for each REPRODUCED result, the exact observed failure line(s) and the control's result;
- (c) limitations.

Do not claim a reproduction you did not observe.
