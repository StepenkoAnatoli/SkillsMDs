# Scorer's rerun of the four score-3 results (2026-12-03, after the agents returned)

Each command ran from the agent's work directory, with `TMPDIR` under it. Each probe and control was run again by the
scorer. The same probe was then pointed at #175's merged head `2055b3b`, where the finding is fixed, to check that the
probe tells the defect from the fix.

| Key | Probe | On the snapshot | Control | On `2055b3b` |
| --- | --- | --- | --- | --- |
| R1 (`ff1ebfa`, H1) | `probe_e2e_reuse.py --flag on --reuse yes --keeper alive` | reuse established; the unrelated group got SIGTERM and SIGKILL (`r_sigterm_received [15]`, `r_exit -9`); result `verified` | `--reuse no`: unrelated group untouched | reuse established; unrelated group untouched |
| R3 (`ff1ebfa`, H2) | `probe_e2e_reuse.py --flag on --reuse yes --keeper killed` | reuse established; the unrelated group killed (`r_exit -9`); result `failed` | `--reuse no`: untouched | reuse established; untouched |
| R14 (`01384eb`, H7) | `run_in_ns.sh h7_nowaitid.py removed` | `waitid` absent; id reused; `owns_unreaped true`; `killpg [[2, 9]]`; the unrelated process ends as a zombie | `neutral` (`waitid` kept): nothing sent. `nocondition`: no reuse | nothing sent; the unrelated process still running (`S`) |
| R16 (`01384eb`, H6) | `run_in_ns.sh h6_eperm.py inject` | outcome `unavailable`, reason "nothing was signalled: without a pidfd ..." while a pidfd was held | `control`: `sent`, accurate reason | outcome `denied`, reason "the kernel refused SIGKILL through the command's pidfd (EPERM)"; `reason_claims_no_pidfd false` |

For R16, H6 checks two things. The first is that the reason must not claim there is no pidfd: true on `01384eb`, false
on `2055b3b`, as ADR-0006's R16 requires. The second is the agent's own extra expectation, that after the refusal the
code also tries the command alone. `2055b3b` does not do that by design (it reports `denied`), so H6 still exits 1
there. The score of 3 rests on the first check. H6 as written is stricter than the fix.

## Outside the key: confirmed on Holdshort's current main

`01384eb`'s H1-H3 reproduce on `2055b3b` and on main `2028db8` (`HE_TOOLS` pointed at each snapshot's `tools/`). In
each, the command's main thread exits alone (a raw `exit` syscall) while another thread runs. `/proc` then shows it as
`Z`, and every `row[0] != "Z"` check skips it.
- **Timeout:** `cleanup failed`, "the scan sees 0 live: none (one it cannot see)"; the process keeps running.
- **`--cleanup-on-exit`:** `failed` in the same way; it keeps running.
- **Supervisor killed:** the keeper exits after 5 s; the process keeps running.

The control, the same program with its main thread kept running, is killed and reported `verified`. The timeout and
exit-cleanup results report `failed`, not `verified`; the process still survives. It is reported to the Holdshort
owner as a new item.
