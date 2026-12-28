# Kept counterexamples: inventory

Each row is one check in `gate-skill.py`, named by the identifier of the finding it keeps. The identifier says where the finding came from: `R<n>-F<m>` (`R<n>-P<k>-F<m>` where the request came in parts), a GPT review round on the head it reviewed; `Codex P<n>`, a Codex review finding; `FB-F<n>`, `FB2-F<n>`, `FB3-F<n>`, `FB4-F<n>`, `FB5-F<n>`, `FB6-F<n>`, `FB7-F<n>`, `FB8-F<n>`, `FB9-F<n>`, `FB10-F<n>`, `FB11-F<n>`, `FB12-F<n>`, `FB13-F<n>`, `FB14-F<n>`, `FB15-F<n>`, `FB16-F<n>` and `FB18-F<n>`, a finding of the first to the eighteenth Fable review (the seventeenth had none); `BT8-H<n>`, the eighth break test's hypothesis; `BT<k>-H<m>` (and `H<m>`, `BT-1` for the first), a break test's hypothesis or finding on the head it tested. Command, for every row: `python3 -I gate-skill.py TREE WORK` (see README.md). Expected on PR #5's fixed head: `PASS`, or `NOT PROBED` with the reason the check gives: not root, root without `CAP_SYS_ADMIN`, or root in a user namespace or kept from mounting; that uid cannot reach the interpreter; no relocatable interpreter given (BT_RELOC_PY); `python3.11` and `python3.12` not both in `/usr/bin` (BT2-H8); no cgroup of its own could be made for the wrapper's self-test (R56-F1); root reads every directory (R75-F1, the real case: the stand-in covers root); not root, or no kept `run-contained.sh` in the tree that takes `BT_CGROUP`, or no cgroup of its own could be made (the two Codex P2 checks run contained); not run contained, in a cgroup run-contained.sh names in BT_IN_CGROUP (the no-cgroup check, BT8-H1); a bash that reads no bashrc under ssh (BT7-H1's control, BT8-H3); no user attributes file reaching git (BT8-H2's control). A check a skipped block would have run prints NOT PROBED "not run: <the block's reason>" (BT8-H5). Checks without an identifier in their name (the skill's form, the recipes' own runs) are not listed; every check whose name ends with one is, which the gate checks (R88-F3). The table is one block: its header, its separator, then one row per check, each line with one pipe at each end and two cells; the gate refuses any other shape, a second table at any depth, and any block after the table with a pipe in its text outside code and HTML (R93-F4, R93-F6); pandoc's gfm reader finds the table, as it does the history heading and code fences (R91-F1 to R91-F3), and the gate checks each of the table's lines as written (R84-F1, R85-F1, R85-F2); without pandoc those checks are NOT PROBED.

382 checks.

| Check | Found |
|---|---|
| shim: a log it cannot write changes no answer, and is said on stderr (H8) | H8: break test 1, on a86ff08 |
| shim: no log and no stderr: answers stand, LOG_LOST counts (R24-F3) | R24-F3: GPT round 24, on d649d35 |
| shim: a non-UTF-8 log path, stderr writable: answers stand (R25-F1) | R25-F1: GPT round 25, on 0bf550c |
| shim: a non-UTF-8 log path, stderr 2>/dev/full: answers stand (R25-F1) | R25-F1: GPT round 25, on 0bf550c |
| shim: a writable log under -X warn_default_encoding -Werror: answers and both records (R26-F1) | R26-F1: GPT round 26, on d30049c |
| shim: a relative log stays the same file after a chdir (BT2-H2) | BT2-H2: break test 2, on 662a537 |
| shim: a relative log through link/.. is the file the kernel names, after a chdir (R37-F1) | R37-F1: GPT round 37, on be9aeaa |
| shim: no working directory: absolute log written, relative one counted lost, answers stand (R38-F1) | R38-F1: GPT round 38, on d1ba12c |
| shim: a relative log unresolvable at import is fixed by its first line (R39-F1) | R39-F1: GPT round 39, on c81cbb2 |
| shim: anchored at the first line's directory, written or not, as the text says (R40-F1) | R40-F1: GPT round 40, on d61db47 |
| shim: fixed by the first line that finds a working directory, as the text says (R41-F1) | R41-F1: GPT round 41, on 8baf0be |
| errno0: another architecture refused, not installed answering nothing, nnp known (BT2-H9a, BT3-H4) | BT2-H9a: break test 2, on 662a537; BT3-H4: break test 3, on 415d8dc |
| errno0: a first refusal other than EACCES leaves nnp known (BT2-H9b) | BT2-H9b: break test 2, on 662a537 |
| namespace run: a relative python3 made absolute before the cd (R24-F2) | R24-F2: GPT round 24, on d649d35 |
| namespace run: the interpreter is the one under test (H13) | H13: break test 1, on a86ff08 |
| namespace run: an interpreter under /mnt is NOT PROBED, not a missing file (R31-F2) | R31-F2: GPT round 31, on 40f38c8 |
| namespace run: an interpreter reached through a link into /mnt is NOT PROBED (R32-F1) | R32-F1: GPT round 32, on a6036f2 |
| namespace run: a link chain through /mnt is NOT PROBED (R32-F1, a hop in the middle) | R32-F1: GPT round 32, on a6036f2 |
| namespace run: a directory link into /mnt that leads back out is NOT PROBED (R33-F1) | R33-F1: GPT round 33, on d3dd948 |
| namespace run: a link target ending in a newline, on the way into /mnt, is NOT PROBED (R34-F1) | R34-F1: GPT round 34, on f3449dc |
| namespace run: a version manager's shim resolved to the interpreter itself (BT2-H8) | BT2-H8: break test 2, on 662a537 |
| compare_runs: usage, no stdout, a full disk, no record, a BOM: exit 2 (H6, H7) | H6: break test 1, on a86ff08; H7: break test 1, on a86ff08 |
| compare_runs: both streams full, stderr full or closed: 2, 2, 2, and 0 (R24-F4) | R24-F4: GPT round 24, on d649d35 |
| compare_runs: a full nonblocking pipe, -u and buffered, same and changed: exit 2 (R27-F1) | R27-F1: GPT round 27, on 5206b6a |
| compare_runs: a full disk with /dev/null refused: exit 2 (R28-F1) | R28-F1: GPT round 28, on c751c72 |
| compare_runs: a stream codec that refuses backslashreplace (idna): 0, 1, 2 with reports (R29-F1) | R29-F1: GPT round 29, on 0c391c2 |
| compare_runs: a BOM on a later line, and a last line cut short: exit 2 (BT2-H4, BT2-H6) | BT2-H4: break test 2, on 662a537; BT2-H6: break test 2, on 662a537 |
| compare_runs: a big report on a nonblocking pipe: 1 with a reader that keeps up, 2 without; the text says so (R31-F1) | R31-F1: GPT round 31, on 40f38c8 |
| text: the stated limits (BT2-H1, H3, H5, H10) | BT2-H1: break test 2, on 662a537; H3: break test 1, on a86ff08; H5: break test 1, on a86ff08; H10: break test 1, on a86ff08 |
| text: running hide.sh from bash is not offered as a way to keep exported functions (R24-F1) | R24-F1: GPT round 24, on d649d35 |
| hide.sh from bash: an exported function is dropped, as the text now says (R24-F1) | R24-F1: GPT round 24, on d649d35 |
| text: the limits stated (H1, H2, H4, H5, H9) | H1: break test 1, on a86ff08; H2: break test 1, on a86ff08; H4: break test 1, on a86ff08; H5: break test 1, on a86ff08; H9: break test 1, on a86ff08 |
| hide.sh [bash]: a builtin's file hidden (H10) | H10: break test 1, on a86ff08 |
| hide.sh [sh]: a builtin's file hidden (H10) | H10: break test 1, on a86ff08 |
| hide.sh [bash]: a noexec or read-only PATH directory stays so (BT2-H7) | BT2-H7: break test 2, on 662a537 |
| hide.sh [sh]: a noexec or read-only PATH directory stays so (BT2-H7) | BT2-H7: break test 2, on 662a537 |
| hide.sh [bash]: / as a PATH directory is NOT PROBED (R35-F1) | R35-F1: GPT round 35, on 1b736aa |
| hide.sh [sh]: / as a PATH directory is NOT PROBED (R35-F1) | R35-F1: GPT round 35, on 1b736aa |
| hide.sh [bash]: //usr/bin and //, the inner shell /bin/sh as written (R36-F1) | R36-F1: GPT round 36, on 6e98d12; the inner shell by path, R82-F4: GPT round 82, on 25b9059 |
| hide.sh [bash]: //usr/bin and //, the inner shell /bin/bash (R36-F1) | R36-F1: GPT round 36, on 6e98d12; the inner shell by path, R82-F4: GPT round 82, on 25b9059 |
| hide.sh [sh]: //usr/bin and //, the inner shell /bin/sh as written (R36-F1) | R36-F1: GPT round 36, on 6e98d12; the inner shell by path, R82-F4: GPT round 82, on 25b9059 |
| hide.sh [sh]: //usr/bin and //, the inner shell /bin/bash (R36-F1) | R36-F1: GPT round 36, on 6e98d12; the inner shell by path, R82-F4: GPT round 82, on 25b9059 |
| errno0: a 64-bit interpreter under setarch i686 is not refused (BT3-H3) | BT3-H3: break test 3, on 415d8dc |
| errno0: and the filter answers there as elsewhere (BT3-H3) | BT3-H3: break test 3, on 415d8dc |
| shim: a child in another working directory writes a log of its own, as the text says (BT3-H2) | BT3-H2: break test 3, on 415d8dc |
| hide.sh: ro kept, case a, a read-only bind stacked on the mount, hidden and in the control (BT3-H1) | BT3-H1: break test 3, on 415d8dc |
| hide.sh: ro kept, case b, a read-only filesystem under a rw mount, hidden and in the control (BT3-H1) | BT3-H1: break test 3, on 415d8dc |
| namespace run: /mnt a link, the interpreter where it leads, is NOT PROBED (BT3-H5) | BT3-H5: break test 3, on 415d8dc |
| namespace run: no interpreter path is NOT PROBED (BT3-H5) | BT3-H5: break test 3, on 415d8dc |
| shim: the log is a path name, not a file, as the text says (R43-F1) | R43-F1: GPT round 43, on 00bdde4 |
| shim: the comment says a path name, not a file (R44-F1) | R44-F1: GPT round 44, on c7ed202 |
| hide.sh: owner and mode kept, hidden and in the control, umask 022 and 077 (BT4-H1) | BT4-H1: break test 4, on c7ed202 |
| hide.sh: a covered mount's options not taken, ro kept, hidden and in the control (BT4-H2) | BT4-H2: break test 4, on c7ed202 |
| hide.sh: a colon in the directory's name is NOT PROBED, hidden and in the control (BT4-H3) | BT4-H3: break test 4, on c7ed202 |
| hide.sh: a missing chown or chmod is NOT PROBED (BT4-H1) | BT4-H1: break test 4, on c7ed202 |
| hide.sh: running CMD is a try, not a start: 127 and 126 from the shell, as the text says (R45-F1) | R45-F1: GPT round 45, on b3655ca |
| hide.sh: the text lists all five commands it will not hide (R45-F2) | R45-F2: GPT round 45, on b3655ca |
| namespace run: /mnt a link to a name ending in a newline is NOT PROBED (R46-F1) | R46-F1: GPT round 46, on 8241b94 |
| hide.sh: an inherited descriptor 9 kept, hidden and in the control (R47-F1) | R47-F1: GPT round 47, on 748f9b1 |
| namespace run: the physical working directory, by its repr, where /mnt is a link (R47-F2) | R47-F2: GPT round 47, on 748f9b1 |
| shim: a forked child starts from its parent's LOG_LOST, as the text says (R48-F1) | R48-F1: GPT round 48, on f532f0b |
| hide.sh: nosymfollow kept, hidden and in the control (BT5-H1) | BT5-H1: break test 5, on f532f0b |
| hide.sh: a double quote in a name is NOT PROBED, hidden and in the control (BT5-H3) | BT5-H3: break test 5, on f532f0b |
| hide.sh: an S with a comma is NOT PROBED (BT5-H3) | BT5-H3: break test 5, on f532f0b |
| shim: a forked child starts from its parent's answered count, as the text says (BT6-H1) | BT6-H1: break test 6, on 277fed1 |
| shim: a relative name set after import follows each line's working directory, as the text says (R49-F1) | R49-F1: GPT round 49, on 277fed1 |
| hide.sh: an exported function named like a command it runs never runs, by bash, bash --posix or sh (BT6-H2, R50-F1) | BT6-H2: break test 6, on 277fed1; R50-F1: GPT round 50, on 5fd911b |
| hide.sh: a function of another name is not dropped by that step (R50-F1 control) | R50-F1: GPT round 50, on 5fd911b |
| hide.sh: a refusal with a backslash in the text says it whole (R51-F2) | R51-F2: GPT round 51, on bb4bfef |
| hide.sh: with /bin/sh as bash, an exported type function or BASH_ENV does not answer the last lookup (R51-F1) | R51-F1: GPT round 51, on bb4bfef |
| SKILL.md: an unresolved cause comes before the newly exposed finding (R52-F2) | R52-F2: GPT round 52, on 0663896 |
| hide.sh: a tool whose name starts with a hyphen is hidden, not read as an option (R52-F1) | R52-F1: GPT round 52, on 0663896 |
| hide.sh: a tool named -n, after --, hidden and in the control (R53-F1) | R53-F1: GPT round 53, on 5a38e11 |
| hide.sh: a command starting with - is NOT PROBED, under dash and bash as /bin/sh (R54-F1) | R54-F1: GPT round 54, on 8df3f68 |
| hide.sh: such a command by its path runs, its status passed through (R54-F1) | R54-F1: GPT round 54, on 8df3f68 |
| hide.sh: the last lookup reads no bashrc, under ssh with SHLVL unset (BT7-H1) | BT7-H1: break test 7, on 602084b; its control, BT8-H3: break test 8, on 34f4db5 |
| hide.sh: bash refusing its environment leaves no hide: line, read as NOT PROBED, as the text says (BT7-H2) | BT7-H2: break test 7, on 602084b |
| shim: children in PID namespaces of their own log the same pid, as the text says (BT7-H3) | BT7-H3: break test 7, on 602084b |
| line endings: the check sees a CRLF file (R56-F2) | R56-F2: GPT round 56, on a84a523 |
| run-contained.sh: the command's status, 9 for a process left, the command having run (R56-F1, R60-F1) | R56-F1: GPT round 56, on a84a523; R60-F1: GPT round 60, on b05dbac |
| run-contained.sh: a process list it cannot read after the run is 9 (R57-F2) | R57-F2: GPT round 57, on 043c432 |
| run-contained.sh: a command that cannot join the cgroup is 9, and never runs (R57-F3) | R57-F3: GPT round 57, on 043c432 |
| run-contained.sh: a cgroup in use is refused, its limit left as it was (R58-F1) | R58-F1: GPT round 58, on 2596573 |
| run-contained.sh: a cgroup in use only below it is refused, its limit left as it was (R59-F1) | R59-F1: GPT round 59, on 9ee320c |
| run-contained.sh: a process left only below it is 9 (R59-F1) | R59-F1: GPT round 59, on 9ee320c |
| run-contained.sh: a refusal before the run is not taken for a process left (R60-F1) | R60-F1: GPT round 60, on b05dbac |
| run-contained.sh: a count that drops within the grace period gives the command's status (R61-F1, R64-F1) | R61-F1: GPT round 61, on 8635a88; R64-F1: GPT round 64, on a8e35be |
| run-contained.sh: a process list it cannot read while it waits is 9 (R62-F1, R63-F1) | R62-F1: GPT round 62, on 012c7e5; R63-F1: GPT round 63, on 7c38a71 |
| .gitattributes keeps the skill and the kept gate LF, as git applies it to each file (R65-F1, R66-F1) | R65-F1: GPT round 65, on c0d10d9; R66-F1: GPT round 66, on a394204; R67-F1: GPT round 67, on 5a19745 |
| attributes: a non-ASCII name with the right attributes passes (R66-F1 fixture) | R66-F1: GPT round 66, on a394204; R68-F1: GPT round 68, on 01f7205 |
| attributes: a nested file git makes CRLF is caught (R67-F1 fixture) | R67-F1: GPT round 67, on 5a19745; R68-F1: GPT round 68, on 01f7205 |
| attributes: a commented-out rule is caught (R65-F1 fixture) | R65-F1: GPT round 65, on c0d10d9; R68-F1: GPT round 68, on 01f7205; R69-F1: GPT round 69, on d38af6a |
| attributes: git config given in the environment does not reach the fixtures (R70-F1) | R70-F1: GPT round 70, on 10170b1 |
| namespace run: the command's status passes through (R70-F2) | R70-F2: GPT round 70, on 10170b1 |
| gate: a recipe not found once stops it, its summary printed, exit 1 (R72-F1) | R72-F1: GPT round 72, on 00f175b |
| gate: no history heading is a FAIL, not an error, and the summary follows (R73-F1) | R73-F1: GPT round 73, on c857307 |
| gate: an error it did not expect is a FAIL, with the summary, exit 1 (R73-F1) | R73-F1: GPT round 73, on c857307 |
| gate: an error in its own setup is a FAIL, with the summary, exit 1 (R74-F1) | R74-F1: GPT round 74, on b3b8b70 |
| gate: a command that times out is stopped with its descendants (Codex P2) | Codex P2: Codex review, on 2a7323f |
| gate: a timed-out command that left its session stops the gate, run contained (Codex P2) | Codex P2: Codex review, on 2a7323f |
| gate: a timed-out command that moved into a cgroup below the gate's stops it too, run contained (Codex on e8a8dd1) | Codex review, on e8a8dd1 (P2) |
| gate: its own parents in the cgroup are not leftovers of a timed-out command (Codex P2, uid run) | Codex P2: the uid 1000 run of its fix; two parents, BT8-H6: break test 8, on 34f4db5 |
| gate: each contained timeout check is recorded, NOT PROBED with its reason when it cannot run (R77-F1, R77-F2) | R77-F1, R77-F2: GPT round 77, on 653a987; its reasons checked, R78-F1: GPT round 78, on 34f4db5 |
| gate: a btgate cgroup a namespace hides is no cgroup, so a timeout cannot stop the gate on it (the no-cgroup run) | R77-F2's no-cgroup run, on 56baa7e |
| attributes: a directory it cannot read is a mismatch, not left out (R75-F1, a stand-in) | R75-F1: GPT round 75, on e0038de |
| attributes: a directory it cannot read, for real (R75-F1) | R75-F1: GPT round 75, on e0038de |
| history table: one row alone, or no separator, is not a table (R75-F2) | R75-F2: GPT round 75, on e0038de |
| history table: rows with other lines between them are not one table (R77-F3) | R77-F3: GPT round 77, on 653a987 |
| gate: run contained, it knows its cgroup, so a timed-out command's leftovers stop it (BT8-H1) | BT8-H1: break test 8, on 34f4db5 |
| attributes: the main check reads no user's attributes, and reports the clone's info/attributes (BT8-H2) | BT8-H2: break test 8, on 34f4db5 |
| gate: a cgroup it makes but cannot use is NOT PROBED for each contained check, with the reason (BT8-H4) | BT8-H4: break test 8, on 34f4db5 |
| gate: the inventory reconciliation finds a row with no record, and one a skipped block covers (BT8-H5) | BT8-H5: break test 8, on 34f4db5 |
| gate: every inventory row printed a record, PASS, FAIL or NOT PROBED with its reason (BT8-H5) | BT8-H5: break test 8, on 34f4db5 |
| run-contained.sh: a second run on a cgroup a run holds is refused, and the first's result is its own (BT8-H7) | BT8-H7: break test 8, on 34f4db5 |
| run-contained.sh: a count left by tasks exited and not reaped is said so, not as a process running (BT8-H8) | BT8-H8: break test 8, on 34f4db5 |
| gate: started with env -i in the default btgate cgroup, it still finds it (the env -i run of BT8-H1's fix) | the env -i run of BT8-H1's fix, on 8ae0a2b |
| gate: a NOT PROBED record with no reason is found, one with a reason is not (R79-F1) | R79-F1: GPT round 79, on bbfa1e2; None, R81-F1: GPT round 81, on 90d3bd9 |
| gate: every NOT PROBED record says why (R79-F1) | R79-F1: GPT round 79, on bbfa1e2 |
| gate: a skipped block's empty reason stays empty through its prefix, and is found (R80-F1) | R80-F1: GPT round 80, on 4d624a2; None, R81-F1: GPT round 81, on 90d3bd9 |
| run-contained.sh: a lock it cannot open is 9, NOT RUN CONTAINED, under dash and bash (R80-F2) | R80-F2: GPT round 80, on 4d624a2 |
| namespace run: a setup that fails is NOT PROBED, exit 4, and runs nothing after it (R80-F3) | R80-F3: GPT round 80, on 4d624a2 |
| gate: every inventory row names one check, no placeholder (R82-F1) | R82-F1: GPT round 82, on 25b9059; every row, none twice, R83-F1: GPT round 83, on 3a50716 |
| prctl check: a shim it cannot import exits 1, the summary line still printed (R82-F3) | R82-F3: GPT round 82, on 25b9059 |
| compare_runs: a skipped run with no reason is refused, in either file; a passed one may have none (R83-F2) | R83-F2: GPT round 83, on 3a50716 |
| namespace run: success is judged by where /mnt leads, a link to /var/mnt included (R84-F2) | R84-F2: GPT round 84, on b7ac10c |
| errno0: the refusals say NO_NEW_PRIVS as inherited, under setpriv --no-new-privs (R84-F3) | R84-F3: GPT round 84, on b7ac10c |
| gate: the inventory is read whatever a row's spacing, and a row of another shape is refused (R84-F1) | R84-F1: GPT round 84, on b7ac10c |
| gate: an inventory row with no outer pipe, after the table or in it, no separator, an extra pipe or another header is refused (R85-F1, R85-F2) | R85-F1, R85-F2: GPT round 85, on 437adb5 |
| history table: a row cut off after the table, a valid one or not, makes it not one table (R85-F3) | R85-F3: GPT round 85, on 437adb5 |
| history table: a table in code is no table, prose with a pipe before it is free, code after it too (R86-F1, R86-F2) | R86-F1, R86-F2: GPT round 86, on 953c29a; code refused, R87-F1 to F3: GPT round 87, on bfd5ff6 |
| history table: a closing fence with text after it, or a space and a tab, still code; a fence ends a table (R87-F1..F3) | R87-F1 to R87-F3: GPT round 87, on bfd5ff6 |
| errno0 check: descriptors 3 to 5 inherited (R16-F1) | R16-F1: GPT round 16, on 365b635 |
| errno0 check: descriptor 6 inherited (R17-F1) | R17-F1: GPT round 17, on ab9fa1f |
| errno0 check under setpriv --no-new-privs: inherited, not set here (R7-F3) | R7-F3: GPT round 7, on 0e53d54 |
| errno0 check as root without CAP_SYS_ADMIN (H12) | H12: break test 1, on a86ff08 |
| history table: its heading is the line itself, once, not the words inside another line (R88-F1) | R88-F1: GPT round 88, on a6979cd |
| history table: a table in an HTML block is no table, and HTML before or after one is HTML (R88-F2) | R88-F2: GPT round 88, on a6979cd |
| gate: every check named by a finding is in the inventory, and its count is the rows' (R88-F3) | R88-F3: GPT round 88, on a6979cd |
| history table: a heading in a code block is no heading, before it or after it (R89-F1) | R89-F1: GPT round 89, on 71f19fc |
| gate: the names from its own source include a skipped block's, and a suffixed identifier counts (R89-F2, R89-F3) | R89-F2, R89-F3: GPT round 89, on 71f19fc |
| code fences: one left open, or closed by a shorter or another fence, is not closed (R90-F4) | R90-F4: GPT round 90, on fd53004 |
| history table: a heading in an HTML block is no heading, and any level-1 or level-2 heading ends the section (R90-F1, R90-F2) | R90-F1, R90-F2: GPT round 90, on fd53004 |
| history table: an autolink before the heading, two thematic breaks, a setext heading of two lines, a fence with a backtick in its info, as CommonMark reads them (R91-F1..F3) | R91-F1 to R91-F3: GPT round 91, on 2b15a2b |
| code fences: in a list or a blockquote, a closer indented four spaces, indented code of tildes; a table then code or a pipe in a blockquote (R92-F1, R92-F2) | R92-F1, R92-F2: GPT round 92, on 1f6edab |
| code fences: an opener's info as its only line, a closer less indented than its opener, U+2028 and CRLF; a second table in a blockquote; UTF-8 to pandoc (R93-F1..F5) | R93-F1 to R93-F5: GPT round 93, on 92f1bd7 |
| code fences: a tab after a blockquote marker, CR line ends; a block with ``` in its text extracted whole (R94-F1, R94-F3, R94-F5) | R94-F1, R94-F3, R94-F5: GPT round 94, on 29f71d8 |
| attributes: under an ASCII locale with UTF-8 mode off, a UTF-8 inventory, a UTF-8 write and résumé.md read right, and the old locale reads and writes fail (R94-F2, R94-F4, R95-F2, R95-F3) | R94-F2, R94-F4: GPT round 94, on 29f71d8; R95-F2, R95-F3: GPT round 95, on f7601cb |
| code fences: a byte order mark before an unclosed fence (R95-F1) | R95-F1: GPT round 95, on f7601cb |
| namespace run: files an earlier probe left mounted or hard-linked under S keep their owner (R97-F1) | R97-F1: GPT round 97, on 4a58226 |
| namespace run: SNAP is unpacked as the run's uid, its files its own; one it cannot read is NOT PROBED (R97-F1) | R97-F1: GPT round 97, on 4a58226 |
| compare_runs: a skip's reason is decoded, each escape once, before it is called blank (R97-F2) | R97-F2: GPT round 97, on 4a58226 |
| errno0: a worker already running is not answered, one started after is; TSYNC answers both, as the text says (R97-F3) | R97-F3: GPT round 97, on 4a58226 |
| hide.sh: PATH unset stays unset for CMD, hidden and in the control, under dash and bash (R97-F4) | R97-F4: GPT round 97, on 4a58226 |
| intermittent execution: a rerun does not clear a check that runs less often; its counts compared as written (R98-F1) | R98-F1: GPT round 98, on 9599df1 |
| intermittent execution: compared for every fix, unresolved is not retained, and its rates are those the text gives (R99-F1..F3) | R99-F1 to R99-F3: GPT round 99, on 142e95b |
| SKILL.md: a newly exposed check is given the state the earlier one leaves under the fix, by one rule (FB-F5) | FB-F5: the Fable review, on 69873a1 |
| intermittent execution: listed from the sources too, complete sets, what decides kept, an outcome unattended (R100-F1..F3, FB-F3) | R100-F1 to R100-F3: GPT round 100, on 69873a1; FB-F3: the Fable review, on 69873a1 |
| compare_runs: an OLD cut short at a line's end is refused when COUNT is given, and a COUNT too long for a number (FB-F11, R101-F3, FB2-F5) | FB-F11: the Fable review, on 69873a1; R101-F3: GPT round 101, on aea0ec5; FB2-F5: the second Fable review, on aea0ec5 |
| hand-off: the kept counterexamples are left out of the snapshot and the diff when named (FB-F4) | FB-F4: the Fable review, on 69873a1 |
| text: likelihood on the scale, the report's places, no version for --map-current-user, provenance (FB-F6..F10) | FB-F6 to FB-F10: the Fable review, on 69873a1 |
| hide.sh: where unshare leaves the mounts shared, its overlays stay in its own namespace (FB-F2) | FB-F2: the Fable review, on 69873a1 |
| namespace run: the user's files, world-writable or its uid's own, cannot be written, nor /tmp; its tree, TMPDIR, /dev/shm and /proc can (R101-F1) | R101-F1: GPT round 101, on aea0ec5 |
| text: a check that cannot run here, the counterexamples' branch, the gate's own word, places in the report, the chroot, the rate per check (FB2-F2..F4, FB2-F6..F8) | FB2-F2 to FB2-F4, FB2-F6 to FB2-F8: the second Fable review, on aea0ec5 |
| hide.sh: PATH unset with no default from the shell is NOT PROBED, not taken for the working directory (R101-F2) | R101-F2: GPT round 101, on aea0ec5 |
| namespace run: a mount left writable stops it, one covered by another does not (R101-F1) | R101-F1: GPT round 101, on aea0ec5 |
| session layout: fixes are made in a clone and handed over; the checkout's files, hooks and configuration stay as they were (FB-F1, FB2-F1, FB3-F1..F3, FB3-F6, R102-F1, R102-F2) | FB-F1: the Fable review, on 69873a1; FB2-F1: the second, on aea0ec5; FB3-F1 to FB3-F3, FB3-F6: Fable's third review, on d3ea3f8; R102-F1, R102-F2: GPT round 102, on d3ea3f8 |
| text: GREEN against a baseline's failures, the counterexamples' branch on a later head (FB3-F7, FB3-F8) | FB3-F7, FB3-F8: Fable's third review, on d3ea3f8 |
| namespace run: an IPC namespace of its own, and a user lookup's failure is the run's, as the text says (FB3-F4, FB3-F5) | FB3-F4, FB3-F5: Fable's third review, on d3ea3f8 |
| namespace run: no inherited descriptor, its output a file of its own, NO_NEW_PRIVS, so a setuid program gains nothing (R103-P2-F1, R103-P2-F2) | R103-P2-F1, R103-P2-F2: GPT round 103, on 046d1df |
| session layout: from the head under test, no hook run, a global hooks directory not shared, no user.name, a link that leads out (R103-P1-F1, R103-P1-F2, FB4-F2, FB4-F5..F7) | R103-P1-F1, R103-P1-F2: GPT round 103, on 046d1df; FB4-F2, FB4-F5 to FB4-F7: Fable's fourth review, on 046d1df |
| text: the hand-over after every commit and before the clones go, the pinned branch's gate, the corpus and report commits, PATH (FB4-F1, FB4-F3, FB4-F4, FB4-F8, R103-P2-F3, R103-P3-F1) | FB4-F1, FB4-F3, FB4-F4, FB4-F8: Fable's fourth review, on 046d1df; R103-P2-F3, R103-P3-F1: GPT round 103, on 046d1df |
| namespace run: nothing inherited runs first: not tar's options, Python's startup module or bash's file (R104-P2-F1, R104-P2-F2) | R104-P2-F1, R104-P2-F2: GPT round 104, on 9dc4ec0 |
| session layout: git's inherited variables cleared, no alternates, a template's hook, no python3, the links at the pinned head, a rejected clone out of the way (R104-P1-F1..F3, FB5-F1..F5) | R104-P1-F1 to R104-P1-F3: GPT round 104, on 9dc4ec0; FB5-F1 to FB5-F5: Fable's fifth review, on 9dc4ec0 |
| hand-off: a failed snapshot is said, status not 0; hide.sh: a relative S is NOT PROBED (R104-P2-F4, R104-P3-F3) | R104-P2-F4, R104-P3-F3: GPT round 104, on 9dc4ec0 |
| text: the user agrees before a gate in the checkout, an unrun probe is no finding, the free uid, sh for hide.sh, configured hooks (R104-P1-F4, R104-P1-F5, R104-P2-F3, R104-P3-F2, FB5-F6) | R104-P1-F4, R104-P1-F5, R104-P2-F3, R104-P3-F2: GPT round 104, on 9dc4ec0; FB5-F6: Fable's fifth review, on 9dc4ec0 |
| session layout: a link to what is not built yet, another name for origin, STOP's status, no branch name (R105-P1-F1, FB6-F1, FB6-F2, FB6-F4, FB6-F5) | R105-P1-F1: GPT round 105, on c57eca2; FB6-F1, FB6-F2, FB6-F4, FB6-F5: Fable's sixth review, on c57eca2 |
| errno0 check: a filter that does not answer is exit 1; the count comparison: impossible counts are refused (R105-P2-F4, R105-P3-F3) | R105-P2-F4, R105-P3-F3: GPT round 105, on c57eca2 |
| text: a clone half made, global filters, the first run here, a whole comparison's length, the diff, a descriptor, other bytes (R105-P1-F2..F5, R105-P2-F5, R105-P3-F1, R105-P3-F4, FB6-F3, FB6-F6) | R105-P1-F2 to R105-P1-F5, R105-P2-F5, R105-P3-F1, R105-P3-F4: GPT round 105, on c57eca2; FB6-F3, FB6-F6: Fable's sixth review, on c57eca2 |
| namespace run: a venv's startup code does not run as root, and a uid in use as a real one alone is not taken (R105-P2-F1, R105-P2-F3) | R105-P2-F1, R105-P2-F3: GPT round 105, on c57eca2 |
| namespace run: a process name cut inside a letter does not stop the search for a uid (FB7-F1) | FB7-F1: Fable's seventh review, on cbc2afb |
| session layout: the final gate's clone is of the fix branch, and later ones still of the head under test (FB7-F2) | FB7-F2: Fable's seventh review, on cbc2afb |
| hand-off: every file as committed, whatever its export attributes say (R106-P2-F3) | R106-P2-F3: GPT round 106, on cbc2afb |
| SKILL.md: a newly exposed failure is judged with the untouched code's own state as well as the fix's (R106-P1-F3) | R106-P1-F3: GPT round 106, on cbc2afb |
| text: the user asked before changed scripts run, links looked at again, what root runs, a clone that holds commits (R106-P1-F1, R106-P1-F2, R106-P2-F1, FB7-F3) | R106-P1-F1, R106-P1-F2, R106-P2-F1: GPT round 106, on cbc2afb; FB7-F3: Fable's seventh review, on cbc2afb |
| hand-off: with no clone nothing is written, the clone's own archive stays as it was, SNAP holds every file, and the diff is from where the branch left the base, without colours or conversion, bare repositories only by name (FB8-F1..F3, BT9-H11, FB9-F5, FB9-F6) | FB8-F1 to FB8-F3: Fable's eighth review, on 5d2aedb; BT9-H11: break test 9, on 5d2aedb; FB9-F5, FB9-F6: Fable's ninth review, on 2664953 |
| the pinned branch: a fix is a patch with its mode, refused over the user's own change, committed alone, no hook run (BT9-H1, BT9-H7, FB9-F1, FB9-F3, FB10-F1) | BT9-H1, BT9-H7: break test 9, on 5d2aedb; FB9-F1, FB9-F3: Fable's ninth review, on 2664953; FB10-F1: the tenth, on 9e7cae0 |
| the pinned branch: the final gate's clone is of its last commit, and says which; no such branch is said; a bundle of it is taken by a user who has it out (BT9-H4, FB8-F4, FB14-F3) | BT9-H4: break test 9, on 5d2aedb; FB8-F4: Fable's eighth review, on 5d2aedb; FB14-F3: Fable's fourteenth review, on 43c6653 |
| session layout: what changed in the checkout is found by time, ignored files too, and what did not is not named (BT9-H9) | BT9-H9: break test 9, on 5d2aedb |
| session layout: a head that only the host's clone has: clones from there, and the fix branch in the user's repository (BT9-H10) | BT9-H10: break test 9, on 5d2aedb |
| session layout: another user's repository is not written, and a bundle hands the branch over (BT9-H2, R108-P2-F1) | BT9-H2: break test 9, on 5d2aedb; R108-P2-F1: GPT round 108, on 2664953 |
| summarize.py: a test file that did not load, or whose hook failed, is in the failure set (BT9-H3) | BT9-H3: break test 9, on 5d2aedb |
| compare_runs: a run that still fails, and a new one, are named; exit 0 is said to be no pass (BT9-H5) | BT9-H5: break test 9, on 5d2aedb |
| text: the host read at both ends, no report commit on the pinned branch, a toolchain's link, the gate script's log directory (BT9-H6, BT9-H8, BT9-H12, BT9-H13) | BT9-H6, BT9-H8, BT9-H12, BT9-H13: break test 9, on 5d2aedb (H13: seen by its reader below the cut) |
| the pinned branch: what is committed is the patch, whatever the user saves meanwhile, and it is undone over their staged work (R108-P1-F1, FB9-F4, FB10-F3) | R108-P1-F1: GPT round 108, on 2664953; FB9-F4: Fable's ninth review, on 2664953; FB10-F3: the tenth, on 9e7cae0 |
| session layout: a file that is gone is named, and a checkout reached through a link is looked at (R108-P1-F2, R108-P2-F2, FB9-F2, R109-P1-F1, R109-P2-F1) | R108-P1-F2, R108-P2-F2: GPT round 108, on 2664953; FB9-F2: Fable's ninth review, on 2664953; R109-P1-F1, R109-P2-F1: GPT round 109, on 9e7cae0 |
| summarize.py: files of one name in two packages are two, named from the clone's top (R108-P3-F2) | R108-P3-F2: GPT round 108, on 2664953 |
| the gate script: a run whose log cannot be written, or that has another run's, is not green; a reader that stops does not stop it (R108-P3-F1, FB10-F2) | R108-P3-F1: GPT round 108, on 2664953; FB10-F2: Fable's tenth review, on 9e7cae0 |
| the pinned branch: with another branch put out meanwhile, the commit is on its own branch and the files are as they were (R109-P1-F2) | R109-P1-F2: GPT round 109, on 9e7cae0 |
| the pinned branch: where git stops halfway the files are as they were: a read-only directory, a file or a directory in the way, a name like a pattern, a link (BT10-H4, FB12-F3, FB13-F2, FB14-F2) | BT10-H4: break test 10, on 840414c; FB12-F3: Fable's twelfth review, on 8720fe0; FB13-F2: Fable's thirteenth review, on e451622; FB14-F2: Fable's fourteenth review, on 43c6653 |
| the pinned branch: with another branch put out just after the commit, or a commit of the user's just before it, nothing is staged that the branch does not have (FB11-F1, FB12-F6) | FB11-F1: Fable's eleventh review, on 840414c; FB12-F6: the twelfth, on 8720fe0 |
| session layout: a branch of the same name that is not this run's fix branch is not taken for it at the final gate (BT10-H5) | BT10-H5: break test 10, on 840414c |
| session layout: a hook or a setting put into the checkout's .git during the run, gone from it, of another mode, or a link to nothing, is named, and none in an honest run, nor after a change of time zone; one not read is said, the rest compared; CDPATH, or nothing to list, changes nothing (BT10-H8, R111-P1-F2, R111-P2-F2, FB12-F4, FB13-F4, R112-P1-F1, R112-P2-F1, R113-P1-F1, R113-P1-F2, R113-P2-F1, R113-P2-F2, FB14-F1, R114-P1-F1, R114-P2-F1, FB15-F1..F3, FB16-F3, R115-P1-F1, R115-P2-F1) | BT10-H8: break test 10, on 840414c; R111-P1-F2, R111-P2-F2: GPT round 111, on 8720fe0; FB12-F4: Fable's twelfth review, on 8720fe0; FB13-F4: Fable's thirteenth review, on e451622; R112-P1-F1, R112-P2-F1: GPT round 112, on e451622; R113-P1-F1, R113-P1-F2, R113-P2-F1, R113-P2-F2: GPT round 113, on 43c6653; FB14-F1: Fable's fourteenth review, on 43c6653; R114-P1-F1, R114-P2-F1: GPT round 114, on 0721370; FB15-F1 to FB15-F3: Fable's fifteenth review, on 0721370; FB16-F3: Fable's sixteenth review, on 2833353; R115-P1-F1, R115-P2-F1: GPT round 115, on 2833353 |
| session layout: another user's checkout is not worked on: the recipes change nothing in it, and set no git configuration (BT10-H7, FB12-F2, FB12-F5, R111-P1-F1, R111-P2-F1, FB13-F1, FB13-F3) | BT10-H7: break test 10, on 840414c; FB12-F2, FB12-F5: Fable's twelfth review, on 8720fe0; R111-P1-F1, R111-P2-F1: GPT round 111, on 8720fe0; FB13-F1, FB13-F3: Fable's thirteenth review, on e451622 |
| text: which head without a pull request, the order comm reads, errors that are no test's, a short scratch path, the host's main in a clone (BT10-H1, BT10-H3, BT10-H6, BT10-H9, BT10-H10, FB12-F1, FB15-F5, FB15-F6) | BT10-H1, BT10-H3, BT10-H6, BT10-H9, BT10-H10: break test 10, on 840414c; FB12-F1: Fable's twelfth review, on 8720fe0; FB15-F5, FB15-F6: Fable's fifteenth review, on 0721370 |
| summarize.py: a run with no failure writes an empty set, not one blank name (R111-P3-F1) | R111-P3-F1: GPT round 111, on 8720fe0 |
| session layout: a path with a space left unquoted stops it before anything is written, read or run, and in a shell with another layout's values (FB15-F4, FB16-F2) | FB15-F4: Fable's fifteenth review, on 0721370; FB16-F2: Fable's sixteenth review, on 2833353 |
| the pinned branch: a fix with a directory in a file's place, or a file in a directory's, is committed in the checkout and in the clone alike (FB16-F1) | FB16-F1: Fable's sixteenth review, on 2833353 |
| another toolchain: every step of the gate runs on it, not the install alone (BT11-H1) | BT11-H1: break test 11, on 410f5b3 |
| the gate script: outside a clone of the run nothing is run, and nothing written (BT11-H9) | BT11-H9: break test 11, on 410f5b3 |
| shim: a gate whose python3 is a venv keeps that venv's packages, .pth files too, before the system's (BT11-H6) | BT11-H6: break test 11, on 410f5b3 |
| the pinned branch: a refused fix is taken out of the clone, and the next one is recorded alone (BT11-H8) | BT11-H8: break test 11, on 410f5b3; Fable's seventeenth review saw it too (U1) |
| text: what did not run is no pass: caches, retries, a zone or a locale the machine lacks; a full restore; the run's own fixes; the user's own checkout; the kit in a clone; a time limit (BT11-H2..H5, BT11-H7, BT11-H10..H12) | BT11-H2 to BT11-H5, BT11-H7, BT11-H10 to BT11-H12: break test 11, on 410f5b3 |
| bare environment: HOME is a directory that not even root can make, and nothing is left (FB18-F1) | FB18-F1: Fable's eighteenth review, on 15e2471 |
| another toolchain: it installs in its own clone, and nowhere where that is not there (BT12-H4) | BT12-H4: break test 12, on 7780ce0 |
| runs: what one run leaves in the temporary directory is not there for the next, nor for a shell that reads the layout again (BT12-H1) | BT12-H1: break test 12, on 7780ce0 |
| the gate script: its log names the commit, the changed files and the directory, and its install has a cache of the run's (BT12-H7, BT12-H8) | BT12-H7, BT12-H8: break test 12, on 7780ce0 |
| no command is offered that makes an old clone new, and each git reset or clean to run names its clone (BT12-H3, BT15-H3) | BT12-H3: break test 12, on 7780ce0; BT15-H3: break test 15, on 9518ebf |
| order and flakiness: no configured retry, each failure counted in as many runs as it was in, and no count from another run's files (BT12-H5, BT12-H6) | BT12-H5, BT12-H6: break test 12, on 7780ce0 |
| recorder: a run that the time limit cut short says so, and one that failed does not (BT12-H2) | BT12-H2: break test 12, on 7780ce0 |
| fetchproof.md: from the user's checkout, the kit's project and its commit go to the clone, and their staged file stays theirs (BT12-H12) | BT12-H12: break test 12, on 7780ce0 |
| prctl shim and errno0: with S unset nothing is written where the shell is (BT12-H13) | BT12-H13, seen when Fable's nineteenth review left an empty file |
| text: ENOTDIR of the bare HOME, the run's own fixes at the end check, retries off for the order runs (BT12-H6, BT12-H10, BT12-H11) | BT12-H6, BT12-H10, BT12-H11: break test 12, on 7780ce0 |
| order and flakiness: each of the twelve runs has an empty temporary directory of its own, and a run that failed as a whole, with no report, is counted (R119-P3-F1, R119-P3-F2, FB20-F1) | R119-P3-F1, R119-P3-F2: GPT round 119, on acaa446; FB20-F1: Fable's twentieth review, on acaa446 |
| session layout: with no temporary directory to be made, reading it stops there, with status 1 (R119-P2-F1) | R119-P2-F1: GPT round 119, on acaa446; Fable's twentieth review, a follow-up of it, saw it too |
| text: a fresh directory before each run of the recipes, what a run writes in the clone, a branch that was set back, the restore in a shell that read the layout (R119-P3-F3, FB20-F1) | R119-P3-F3: GPT round 119, on acaa446; FB20-F1 and three follow-ups of Fable's twentieth review, on acaa446 |
| runs: CI is set as CI sets it, by the layout and by the gate script, unless it has a value already (BT13-H1) | BT13-H1: break test 13, on 607fa92 |
| fresh: outside a clone of the run it stops and nothing is run; in one it names what the runs so far left, in an ignored directory too, and nothing else; every block that runs tests or generators calls it (BT13-H3, BT13-H4, BT13-H5) | BT13-H3, BT13-H4, BT13-H5: break test 13, on 607fa92 |
| offline: the run has an empty home directory (BT13-H2) | BT13-H2: break test 13, on 607fa92 |
| order and flakiness: two tests of one name count once for each run, and the summary says how many runs are on record (BT13-H6, R120-P1-F2) | BT13-H6: break test 13, on 607fa92; R120-P1-F2: GPT round 120, on 607fa92 |
| text: CI's environment, an empty home for two probes, what errno0 cannot give, a run not to rerun, the kit's folder (BT13-H1, BT13-H2, BT13-H8, BT13-H9) | BT13-H1, BT13-H2, BT13-H8, BT13-H9: break test 13, on 607fa92 |
| fresh and the gate script: a clone is known by the mark that mkclone leaves, its own path: a checkout whose push address is no-push, and a copy of a clone, are not taken for one (R121-P1-F1, R121-P2-F1, R121-P3-F1) | R121-P1-F1, R121-P2-F1, R121-P3-F1: GPT round 121, on 6266106 |
| fresh: every directory in which the last run left a file is named, and every file is in a list, however many (FB22-F1) | FB22-F1: Fable's twenty-second review, on 6266106 |
| fresh: a clone that cannot be searched, or marked, stops the run, and TMPDIR stays as it was (R121-P1-F2, R121-P1-F3, R121-P2-F2, R121-P2-F3) | R121-P1-F2, R121-P1-F3, R121-P2-F2, R121-P2-F3: GPT round 121, on 6266106 |
| the gate script: run again in a clone, it says that the clone is not new; what it left is still named two runs later (R121-P3-F2) | R121-P3-F2: GPT round 121, on 6266106 |
| text: what a project does only where CI is set, CI in the bare environment, an install that keeps things at home, the cache directory's own variable (R121-P1-F4) | R121-P1-F4: GPT round 121, on 6266106; the rest: follow-ups of Fable's twenty-second review |
| fresh: a leftover is seen beside a tree of more than forty directories, after a second install, and with a newline in its name (FB23-F1, R122-P1-F1, R122-P2-F1) | FB23-F1: Fable's twenty-third review, on e94bfb0; R122-P1-F1, R122-P2-F1: GPT round 122, on e94bfb0 |
| the gate script: a mark that cannot be made fails the gate (R122-P3-F1) | R122-P3-F1: GPT round 122, on e94bfb0 |
| text: what the list of leftovers shows and where it is whole, a clone with its install alone for the offline probe (FB23-F1) | FB23-F1 and a follow-up of Fable's twenty-third review, on e94bfb0 |
| fresh: an empty directory, a committed file that is gone, a file in another repository's .git and one written right after the mark are named (BT14-H6, BT14-H7, BT14-H10, R123-P1-F1) | BT14-H6, BT14-H7, BT14-H10: break test 14, on 6ff7647; R123-P1-F1: GPT round 123, on 6ff7647 |
| outside: what the run's user wrote in /tmp since the run began is named, not what was there, nor what is in the scratch directory (BT14-H1) | BT14-H1: break test 14, on 6ff7647 |
| generated files: a generator that fails, or writes a new file, is no pass; outside a clone neither it nor git runs (BT14-H2) | BT14-H2: break test 14, on 6ff7647 |
| session layout: the clone that a fix's pass is tried in again has the fix (BT14-H3) | BT14-H3: break test 14, on 6ff7647 |
| text: fixed places, the gate script without fresh, what changed and by whom, a step left out of the gate (BT14-H1, BT14-H4, BT14-H5, BT14-H8) | BT14-H1, BT14-H4, BT14-H5, BT14-H8: break test 14, on 6ff7647 |
| outside: an empty directory made at a fixed place is named, and a run whose start is not on record is said, not passed over (R124-P1-F1, R124-P2-F1) | R124-P1-F1, R124-P2-F1: GPT round 124, on 98c1d46 |
| generated files: what a generator writes where git ignores it is named, and is no drift; the block's status is the check's own (R124-P3-F1) | R124-P3-F1: GPT round 124, on 98c1d46; the status: a follow-up of Fable's twenty-fifth review |
| session layout: a fix that is not committed is not taken for one in the clone it is tried in again (FB25-F2) | FB25-F2: a follow-up of Fable's twenty-fifth review, on 98c1d46 |
| session layout: a clone alone in its directory does not see what a run left beside another clone (BT15-H1) | BT15-H1: break test 15, on 9518ebf |
| session layout: with newhome a run has a home of its own, no directory of the user's (BT15-H2) | BT15-H2: break test 15, on 9518ebf |
| session layout: each fix is tried in a clone of its own, with the checkout's origin/main, and the tip of a branch committed in the checkout too (BT15-H7, BT15-H8, FB26-F1) | BT15-H7, BT15-H8: break test 15, on 9518ebf; FB26-F1: a follow-up of Fable's twenty-sixth review, on 9518ebf |
| generated files: output that only the user's own ignore file covers, or that the generator commits, is drift, and a status that cannot be read is no pass (BT15-H5, BT15-H6, R125-P1-F1, R125-P3-F2) | BT15-H5, BT15-H6: break test 15, on 9518ebf; R125-P1-F1, R125-P3-F2: GPT round 125, on 9518ebf |
| the gate script: after a gate that was cut short before its tests, it says that the clone is not new (BT15-H12) | BT15-H12: break test 15, on 9518ebf |
| text: what fresh and outside do not see, a fix verified and handed over only after its recheck (BT15-H1, BT15-H2, BT15-H4, BT15-H9, BT15-H10, BT15-H11) | BT15-H1, BT15-H2, BT15-H4, BT15-H9 to BT15-H11: break test 15, on 9518ebf |
| session layout: newhome tells a JVM the empty home too, one with a space in its name, and keeps the options it had (FB27-F1) | FB27-F1: Fable's twenty-seventh review, on d7dc9c5 |
| the final gate: with the empty home a fix that breaks a build step does not pass on what an earlier run built at home, and the clone is new to it (R126-P1-F1) | R126-P1-F1: GPT round 126, on d7dc9c5; the clone new to it: a follow-up of Fable's twenty-seventh review |
| session layout: a clone to be alone in its directory is not made in one that is there already, and has no ignore rules of the user's git template (R126-P1-F2, R126-P3-F1) | R126-P1-F2, R126-P3-F1: follow-ups of GPT round 126, on d7dc9c5 |
| text: the final gate is run as the clean-checkout probe was, and compared with it; what an empty home does not reach (R126-P1-F1, FB27-F1) | R126-P1-F1: GPT round 126; FB27-F1: Fable's twenty-seventh review; both on d7dc9c5 |
| clones and the hand-off: a file or a directory of the user's that their git template links to is not written, and a linked hook of it does not reject a clone (R127-P1-F1, R127-P2-F1, R127-P3-F1, FB28-F1) | R127-P1-F1, R127-P2-F1, R127-P3-F1: GPT round 127; FB28-F1: Fable's twenty-eighth review; both on bd59e45 |
| session layout: newhome holds against JVM options of the user's, and of a gate that sets JAVA_TOOL_OPTIONS itself (R127-P1-F2, R127-P2-F2, FB29-F1) | R127-P1-F2, R127-P2-F2: GPT round 127, on bd59e45; FB29-F1: Fable's twenty-ninth review, on 66e8f5f |
| text: a log directory for each run, set-up that keeps things at home after newhome, a check that an empty home stops run with the user's too, what still leads to the user's home (R127-P1-F3) | R127-P1-F3: GPT round 127, on bd59e45; the rest: follow-ups of Fable's twenty-eighth review |
| text: a Python that uv installs for the run puts nothing in the user's ~/.local/bin; an empty home is looked at after the run (FB29-F2, FB29-F1) | FB29-F1, FB29-F2: Fable's twenty-ninth review, on 66e8f5f |
| session layout: a clone in any directory that is there already is refused, and one with no name (R128-P2-F1) | R128-P2-F1: a follow-up of GPT round 128, on 66e8f5f |
| the pinned branch: where git stops halfway, what the user saves at that moment is not lost, before any command that moves or removes a file | GPT's round 129, on f6aec4a: the second row of its table, a candidate it did not run; the author made it happen |
| mkclone: a link to nothing where the clone would be is refused, and left as it is (R129-P1-F1, R129-P2-F1) | R129-P1-F1, R129-P2-F1: follow-ups of GPT round 129, on f6aec4a |
| the gate script: a clone that git cannot read fails the gate, and its commit is said not to be known | GPT's round 129, the fourth row of its table; a follow-up of Fable's twenty-seventh review |
| summarize.py: a test's name with a newline in it is one line, and no two failures are written alike (R128-P3-F2, R130-P4-F1, R130-P4-F3) | R128-P3-F2: a follow-up of GPT round 128, on 66e8f5f; R130-P4-F1, R130-P4-F3: GPT round 130, on 27cfec8 |
| text: uv's variables hold for the commands of one job and no others, nor for an empty home; a limit that cannot be set runs nothing, an empty new home proves nothing by itself (FB31-F1, FB32-F1, FB30-F1, R129-P1-F2, R129-P2-F2, R129-P3-F1) | R129-P1-F2, R129-P2-F2, R129-P3-F1: follow-ups of GPT round 129; FB30-F1: the first follow-up of Fable's thirtieth review; all on f6aec4a; FB31-F1: Fable's thirty-first review, on 27cfec8; FB32-F1: Fable's thirty-second, on 809c15a |
| the pinned branch: where git stops halfway a file whose place a directory took is back, and what is set aside goes into a new directory (R130-P2-F1) | R130-P2-F1: a follow-up of GPT round 130; the file: a follow-up of Fable's thirty-first review; both on 27cfec8 |
| the empty home: a gate that fails leaves its status and the listing, under set -e too (R130-P2-F2) | R130-P2-F2: a follow-up of GPT round 130, on 27cfec8 |
| session layout: an environment of the user's that is active is left out of the shell, one of the run's is not, and pip installs into neither theirs nor the machine's (BT16-H1) | BT16-H1: break test 16, on 03c9bfa |
| the gate script: with an empty home its install has a new cache each time, else the run's (BT16-H4) | BT16-H4: break test 16, on 03c9bfa |
| the shim's environment: made again in another clone, it sees that clone's code and not the first one's (BT16-H3) | BT16-H3: break test 16, on 03c9bfa |
| text: a gate that installs into the home runs with an empty one, the tools at home that PATH still gives, the shim's environment made in each clone (BT16-H2, BT16-H3, BT16-H5) | BT16-H2, BT16-H3, BT16-H5: break test 16, on 03c9bfa |
| the empty home: Go's, Cargo's and Gradle's own variables do not lead back to the user's, and a gate that installs into the home never runs with the user's (FB34-F1) | FB34-F1: Fable's thirty-fourth review, on 0821bdb |
| the empty home: a tool that a step of the gate installs there is the one that a later step runs, not the user's older copy (FB35-F1) | FB35-F1: Fable's thirty-fifth review, on 6872c2c |
| session layout: a variable that gives all the user's checkouts one environment or build directory is unset in every shell that works on a clone, and a Cargo configuration that does so is asked for (R134-F1) | R134-F1: GPT's round 134, on 6872c2c, with uv's variable and Cargo's configuration found when it was made to happen |
| session layout: each such variable is named, and the tools of the environment that it gave are off PATH, but not a directory that is no environment; what the gate reads or calls by name gets a place in each clone (FB36-F1) | FB36's follow-up 1: Fable's thirty-sixth review, on a9a61d1; made to happen by the author, a false pass |
| the empty home: a tool that a step installs and that is not found in the new home gets its directory there first on PATH (FB36-F2) | FB36's follow-up 2: Fable's thirty-sixth review, on a9a61d1, with bun; made to happen by the author, a false pass |
| the gate script: a step finds the tool that the step before it installed, not the one its shell had found earlier (R135-F1) | R135-F1: GPT's round 135, on a9a61d1; made to happen in the gate script by the author, a false pass |
| session layout: the tools of a Python environment of the user's are off PATH, however PATH or a variable spells it; the run's own stay (R137-F1) | R137-F1: GPT's round 137, on 0f0102c, a clone's pip install that overwrote a package in the user's environment; four more spellings of it found by the author |
| session layout: where a shim still leads python to an environment of the user's, no layout is read and no clone is made (R137-F1) | R137-F1, and Fable's follow-up 1 of round 34 (pyenv's shims) |
| session layout: uv's variables that send a clone's uv pip install to the machine's Python, or to the user's environment, are unset; a version stays (R137-F1) | Fable's follow-up 3 of round 36 (UV_SYSTEM_PYTHON), with UV_PYTHON found by the author |
| the empty home: npm's global installs and links go to it, and not beside the user's node or to their own prefix (R137-F1) | found by the author after GPT's round 137: with node from nvm, npm install -g and npm link replaced the user's tool |
| session layout: UV_PYTHON is unset where it is a path, relative or back out of the scratch directory too; a version or a name stays (R138-F1) | R138-F1: GPT's round 138, on 7b485d4; made to happen there with real uv, damage |
| session layout: a bare pip that is not the clone's own runs nothing, whatever it is: a link, a wrapper, one with a version in its name (R138-F2, FB38-F1) | R138-F2 and FB38-F1: GPT's round 138 and Fable's thirty-eighth review, on 7b485d4; made to happen by the author too, damage |
| session layout: PATH is as it was, but for the stop for pip; a second read changes nothing; a scratch directory reached through a link is known by its real path (FB38's follow-up 2) | Fable's thirty-eighth review, follow-up 2, on 7b485d4; made to happen by the author |
| the empty home: the places that yarn and pnpm take for global packages are in it (FB38-F3) | FB38-F3 and follow-up 4: Fable's thirty-eighth review, on 7b485d4; yarn's place seen by the author too |
| text: each installer that the gate calls is asked where it would write, before anything is installed, and a clone's exports name its own environment to every tool (FB38-F2, R138-F3) | FB38-F2: Fable's thirty-eighth review, uv's own configuration; R138-F3: GPT's round 138, one clone's environment kept for the next |
| the box: what runs in it writes nothing in the checkout or in the machine's directories, what it writes in the home goes to a layer of the run's, and its status is kept (FB39-F1 to F4, R139-F1) | FB39-F1 to F4: Fable's thirty-ninth review, and R139-F1: GPT's round 139, on 332f550: damage by installers that were asked where they write, or that a link in the scratch directory led to; made to happen by the author with real tools, each stopped in the box |
| the box: with the checkout in the home, the scratch directory in the home, and names with a space (FB39-F4) | found by the author on writing the box |
| the box: where the system gives none, NO BOX and nothing is run; fresh and the gate script stop outside it, and run where the user agreed (FB39-F1 to F4) | the same findings: the owner's rule asks for a stop, not a warning |
| text: all that runs in a clone runs in the box, and without one the user is asked first; what an installer is asked, with the step's own options and for the executables too (FB39-F1 to F3) | FB39-F1 to F3: Fable's thirty-ninth review, on 332f550 |
| session layout: a clone's own environment is known by its real path where the clone is named through a link (FB39's follow-up 1) | Fable's thirty-ninth review, follow-up 1, on 332f550 |
| the box: directories in the home can be renamed and removed there, in an ordinary user's box too (FB40-F1) | FB40-F1: Fable's fortieth review, on 8872fbc: uv could not install; made to happen by the author |
| the box: what it started ends with it, a second one at the same time is refused, and the next one works (FB40-F2) | FB40-F2: Fable's fortieth review, on 8872fbc: Gradle's daemon over two boxes, a gpg-agent that outlived the run; the first made to happen by the author |
| the box: the caller's variables reach what it runs unchanged, and none of its own does (FB40's follow-up 2) | Fable's fortieth review, follow-up 2, on 8872fbc |
| the box: with the scratch directory in the home, what is written there is there outside; a checkout that is the run's own copy can be written (FB40's follow-ups 3 and 5) | Fable's fortieth review, follow-ups 3 and 5, on 8872fbc |
| text: one box at a time, it is the containment that section 2 asks for, ssh in an ordinary user's box, a step agreed in the checkout, the home's layer (FB40's follow-ups 1, 4, 6 and 7) | Fable's fortieth review, follow-ups 1, 4, 6 and 7, on 8872fbc |
| the box: a build daemon of the user's that runs already is not found there, so that the clone's build does not run outside (BT17-H1) | break test 17, H1, on 7106273: Gradle's; made to happen with real Gradle, a file written in the user's real home |
| the box: a service that listens at a socket in the home is reached (BT17-H7) | break test 17, H7, on 7106273: refused through the layer |
| the box: a disk of the user's under /run/media cannot be written there, and a rename between /tmp and a scratch directory in it works (BT17-H3, BT17-H6) | break test 17, H3 and H6, on 7106273 |
| session layout: what leads into the checkout is taken out of the shell, a variable or an entry of PATH (BT17-H4) | break test 17, H4, on 7106273: PYTHONPATH, a pass on the user's uncommitted code; also on main |
| session layout: conda's activation goes whole, so that a clone's own environment can be activated; a scratch directory in the checkout is refused (BT17-H9) | break test 17, H9, on 7106273: made to happen with real conda; the second noticed by its reader |
| the box: a busy one says which process has it and is not NO BOX, killing that process ends it, and an unshare that lacks an option is NO BOX (BT17-H11, BT17-H12) | break test 17, H11 and H12, on 7106273 |
| text: a commit in a clone in the box, containers that outlive it, what a run meets only because of the box, ssh's settings with and without a file of the user's (BT17-H2, H5, H6, H8, H10) | break test 17, H2, H5, H6, H8 and H10, on 7106273; H2, a hook run outside the box, made to happen; H5 and H10 not run |
| the box: the registries of the user's build daemons are hidden where Kotlin keeps its own, where GRADLE_USER_HOME and XDG_DATA_HOME name them, and sccache gets a server of the box's (BT18-H1) | break test 18, H1, on 724ddac: made to happen with real Gradle (a file put into the user's real ~/.m2), real Kotlin in its default place, and sccache |
| the box: a home that gets no layer is read-only, as the message says, where it is under /tmp too (BT18-H4) | break test 18, H4, on 724ddac: a home under /var/tmp with a mount in it, two files of the user's changed |
| the box: endbox ends the box that is open, and no process that only has its number (BT18-H5) | break test 18, H5, on 724ddac: made to happen with a pid given again, in a PID namespace |
| the box: RUN is not the namespace's first process where sh is bash, so a signal ends it and what it leaves is taken in (BT18-H8) | break test 18, H8, on 724ddac: sh as bash, as Fedora and Arch have it; a test's own SIGTERM did nothing |
| the box: a scratch directory under /run/media can be written (BT18-H10) | break test 18, H10, on 724ddac |
| session layout: what leads into the checkout by another name is unset too, and another account's scratch directory is refused (BT18-H6, BT18-H3) | break test 18, H6 and H3, on 724ddac: a pass on the user's uncommitted code through a link; H6 without the link is BT17-H4 |
| session layout: zsh reads it, makes a clone and runs in the box (BT18-H12) | break test 18, H12, on 724ddac: layout.sh stopped half way, with PATH emptied |
| text: hooks of every git command in a clone, a property that names a daemon's registry, set-uid programs, a submodule's relative url, what else leads into the checkout (BT18-H1, H2, H6, H7, H9) | break test 18, H1, H2, H6, H7 and H9, on 724ddac: each made to happen |
| the box: a script on its input is bash's, so that a failing run whose output goes to a file with &> is not read as passed (BT19-H2) | break test 19, H2, on 3bea323: made to happen where sh is dash (Debian, Ubuntu): status 0 for a failing command |
| session layout: a find that lacks -cnewer, and a scratch directory where nothing can be executed, stop it, each with its reason (BT19-H5, BT19-H11) | break test 19, H5 (BusyBox's find, Alpine's) and H11 (a noexec mount), on 3bea323: both made to happen |
| session layout: a cd of the user's that prints is not read as a path (BT19-H10) | break test 19, H10, on 3bea323: a function, an alias, and zsh's chpwd |
| reuse.py: a refusal of the code under test is not reported as a signal that arrived, and one that arrived is (BT19-H4) | break test 19, H4, on 3bea323: exit 1 for a RuntimeError; also on main |
| the gate script: a failing step whose output goes to a file with &> fails the gate, though sh starts the script (BT19-H2) | found by the author after break test 19's H2, on 3bea323: the same in the gate script, where sh is dash |
| text: what boxed does not do without a box, the offline probe's uid, a stopped replacement (BT19-H1, H3, H7) | break test 19, H1, H3 and H7, on 3bea323: each made to happen; H3 and H7 also on main |
| the gate script: a file that BASH_ENV names does not put the user's environment back on PATH (BT20-H1) | break test 20, H1, on 827b6f7: a clone's pip wrote into the user's environment where there is no box; new since the gate script is bash's |
| session layout: renewed names a login of the user's that a step in the box renewed, and nothing else that differs (BT20-H2) | break test 20, H2, on 827b6f7: with a server that takes each refresh token once, the user's own login was dead after the box |
| reuse.py: an exit or a slip of the code under test is not a pass, and a failure of the probe is not a result (BT20-H4) | break test 20, H4, on 827b6f7: 0 after a signal and SystemExit, 0 for a slip, 1 where the pid could not be set; the second new since BT19-H4 |
| the clone that the fixes go on: its commits are not signed with the user's key, whatever their configuration says (BT20-H8) | break tests 19, H9, and 20, H8, on 3bea323 and 827b6f7 |
| text: git-lfs content, a deep socket, a check that reads the whole tree, the layer before it is removed (BT20-H2, H3, H7, H9) | break test 20, H2, H3, H7 and H9, on 827b6f7: each made to happen |
| session layout: renewed does not name a copy that is older than the user's own login (BT21-H1) | break test 21, H1, on 2d37cfe: copied over the user's, as the text said, it would have put a dead login in the place of a good one |
| session layout: a clone shares no file with the checkout's git-lfs store (BT21-H5) | break test 21, H5, on 2d37cfe: made to happen with real git-lfs; a write in the box, in the clone's store, corrupted the user's object; the same on main |
| text: when the layer over the home stays, a step that uses a login where the home is read-only, a fix to a git-lfs file (BT21-H2, H3, H4, H7) | break test 21, H2, H3, H4 and H7, on 2d37cfe: each made to happen |
| session layout: renewed says so where it is run in the box, and does not answer with nothing (BT22-H1) | break test 22, H1, on 4874242: silent in the box, where the home has the layer's own files |
| text: no step that uses a login that renews itself is run with the user's home, no file is copied over theirs, and a clone's own filter runs in the box (BT22-H2, H3, H4) | break test 22, H2 to H4, on 4874242: each made to happen; H4 also on main |
| session layout: docker compose has a project name of the run's own, whatever the user's shell or the project's file gives, and Turborepo's shared cache is off (BT23-H1, H2) | break test 23, H1 and H2, on d570c5a: made to happen with a real Docker daemon (the user's running database container replaced, its volume deleted) and real Turborepo; also on main |
| session layout: an empty home does not leave the user's logins in reach by a variable (BT23-H4) | break test 23, H4, on d570c5a: KUBECONFIG, DOCKER_CONFIG and the like |
| text: the run's own containers alone are removed, a name past the variable is looked for, no shared cache is written, every git command in a set-up clone goes in the box (BT23-H1, H2, H5, H10) | break test 23, H1, H2, H5 and H10, on d570c5a |
| session layout: each clone that the text has made is alone in its directory, so that none passes on what another wrote beside it (Codex on 76ae666) | Codex, 2026-12-28, on 76ae666: a check for a missing build failed in the first clone and passed in the two others; the same on main |
| text: the emptied environment keeps the run's name for docker compose (BT24-H3) | break test 24, H3, on 5dbcf7c: made to happen with a real Docker daemon; also on main; its H1 and H2 are covered by the checks of break test 25 |
| session layout: undock removes what the run's own compose project has at Docker, its images too, and nothing of the user's; it fails where Docker is not reached or a removal is refused (BT25-H1, H6, H7) | break test 25, H1, H6 and H7, on c6caa7e: made to happen with a real Docker daemon: an image that one clone built was used by the next, so that a fix was tested on the old code; also on main |
| text: before each run a service of the user's is looked for at a port and a socket file, and what uses it is run only with their yes; the command given for a port tells one in use from a free one (BT25-H2 to H4) | break test 25, H1 to H5, on c6caa7e: the user's volume written to, their data flushed by a second run, a socket and another account's port not seen, their image replaced; a directory of theirs that the compose file mounts, written to from the box, found by the author; also on main |
| hand-off: it runs as written with what layout.sh and the pinning recipe leave, from the host's clone or, without one, from the checkout, which stays as it was; with no base it says so (Codex on 6faa7bd) | Codex, 2026-12-28, on 6faa7bd: two names that nothing sets, so that the block stopped; the same on main |
| gate script: must ends the gate where a service of the run's own is not up, so that no test goes to one of the user's (BT26-H1) | break test 26, H1, on eb000ed: made to happen: the user's service, started while the run installed, got the tests' writes; also on main |
| session layout: a Turborepo that does not know TURBO_CACHE does not reach the shared cache either (BT26-H4) | break test 26, H4, on eb000ed: made to happen with real releases, 1.10.16, 1.13.4, 2.0.14 and 2.2.3, each of which stored a probe's build there; also on main; break test 32, H2, on 6e6b216: with a real release, a script's own --api reached the shared cache |
| text: a step that uses Docker is run only with the user's yes, told what of theirs it can reach (BT25-H1, H5, BT26-H2, H3, H5, H7) | break tests 25 and 26: made to happen with a real Docker daemon: a Makefile's own project name (the user's containers and volume removed), a mounted directory that was missing (made in their real home by root), a build taken from the cache, a container's network in the offline probe; also on main |
| Fetchproof's project is made in a clone of its own, so that recheck and the gate do not meet its files, and goes to the fixes' clone by the commit alone (BT26-H9) | break test 26, H9, on eb000ed: recheck refused the fixes' clone |
| text: the scratch directory is the one that the pinning recipe made, and the offline probe's report is in the new directory of each run (BT26-H8, H10) | break test 26, H8 and H10, on eb000ed: an earlier run's report read as this one's; the hand-off stopped, as the recipe had made a scratch directory of its own |
| gate script: free, with must, ends the gate where something has come up at a port of the run's own since the look (BT27-H1) | break test 27, H1, on ba00130: made to happen: a start script that takes a service which is up for its own passed, and the tests wrote to the user's; also on main |
| session layout: an alias of the user's does not change what a function of these recipes is called, in bash and zsh (BT27-H8) | break test 27, H8, on ba00130: made to happen: with alias g=git, git became a function that calls itself |
| text: the scratch directory that the pinning recipe makes is short wherever TMPDIR is, and what a compose project named after the clone's directory leaves is removed (BT27-H3, H5) | break test 27, H3 and H5, on ba00130: made to happen: an image of the first clone run in the next, with a real Docker daemon; a socket's path too long under a TMPDIR as macOS has it |
| Fetchproof's project: a commit where that project is there already says so, and what the project's ignore rules leave out of it is named (BT27-H6, H7) | break test 27, H6 and H7, on ba00130: made to happen: a second run of the same day stopped without a word; a capture left out |
| text: the name that Compose takes from the compose file's directory is told, and what an earlier run left at a port is not taken for the user's (BT28-H1, H6) | break test 28, H1 and H6, on aab3777: made to happen: with a real Docker daemon, a compose file in docker/, under an emptied environment, removed the user's containers and volume; also on main; a second gate in one box stopped at the first one's service |
| mkclone: a clone that lacks files of the commit, as one of a partial checkout does, is rejected (BT29-H6) | break test 29, H6, on 7516139: made to happen: mkclone ended 0 with a file missing; on main git clone fails |
| SKILL.md: the command given before the last clean-up opens every directory under the scratch one and changes no file (BT29-H3) | break test 29, H3, on 7516139: made to happen as an ordinary user: Go's module cache could not be removed; not on main |
| interleaving test: it fails code that holds its lock for the check alone, or for the act alone, and passes code that holds it over both or checks again (follow-up 1) | break test 22, H5, on 4874242; break test 33, H4, on a7f077b: a lock given back and taken again passed 60 of 60 times; break test 35, H2, on da5baf2: a second check, and the lock given back after it |
| recorder: a process that closed every descriptor and opened a file of its own has its line in the log (follow-up 2) | break tests 22, H6, and 28, H4 |
| session layout: undock removes Compose 1's images too, and those of a second project by its suffix (follow-ups 3 and 17) | break tests 30, H2, and 24, H5 |
| session layout: a scratch directory that others can enter, and what lies above it that a clone's tools read, are named once (follow-ups 9 and 10) | break tests 18, 19 and 28, H2 and H3; Codex on 0d92010 (P2): a directory open to its group alone |
| the box: a named pipe as a mount point does not stop it (follow-ups 11 and 16) | break test 29, H5; the automount half is by the type of the mount alone |
| session layout: a step whose own flags Turborepo refuses beside its cache setting is told how to run (follow-up 13, BT35-H1) | break tests 24, H6, and 27, H2: made to happen with real releases; break test 35, H1, on da5baf2: without that setting a script's own server and token reached the shared cache |
| mkclone: a clone of a partial checkout is named as one that lacks older files (follow-up 14) | break test 30, H4 |
| gate script: free says that there is no bash, not that the port is taken (follow-up 15) | break test 30, H6 |
| clones: a link to what is not there yet is followed without readlink -m, and one that leads out is still named (follow-up 18) | break test 25, H9: with a stand-in for macOS's readlink |
| text: the follow-ups that are a sentence or a word (4 to 8, 19 to 24) | the list of open points that PR #5 was merged with |
| clones: a step that names the checkout by its full path is found: at a line's end, in quotes, in a copied .env, in a submodule; a longer name is not (BT32-H1) | break test 32, H1, on 6e6b216: made to happen: one of six forms was found; break test 33, H3, on a7f077b: straight after an option's letter |
| a new home: a step that installs gems still finds Ruby's own (rake, minitest), and not those of a GEM_PATH of the user's (BT32-H5) | break test 32, H5, on 6e6b216: made to happen: with GEM_PATH set to the new home, no rake and no minitest; not on main |
| recorder: a signal sent while a test has its stand-in for os.fstat is in the log (BT32-H9) | break test 32, H9, on 6e6b216: made to happen: the line was lost, and said to be; not on main |
| text: the state a new baseline is taken with, an intermittent test that fails again, the waitid entry, a file in /, another account's step, a token in a script (BT32-H3, H4, H6 to H8, BT33-H1, H2, H5) | break test 32, H3, H4, H6, H7 and H8, on 6e6b216: by reading; break test 33, H1 (made to happen with a real release), H2 and H5, on a7f077b |
| gate: nothing of the caller's git reaches its fixtures, and its home is its own (BT31-H1, H2, H3) | break test 31, H1 to H3, on 64f5242: the caller's global git configuration written to, commits in the repository that GIT_DIR names, files in their home; break test 34, H4, on e2faeea: the machine's own git configuration |
| run-contained.sh: where the cgroup cannot count processes it is 9, and nothing that it made stays (BT31-H9) | break test 31, H9, on 64f5242: by reading, for a host with version 2 alone |
| run-contained.sh: a LOG it cannot write is 9, said as such, and CMD never runs (BT31-H9) | break test 31, H9, on 64f5242: README's command where its LOG directory was missing, reported as a cgroup that could not be joined |
| recorder: a stand-in for the clock or the process id changes nothing in what os.kill does, and the line is written (BT33-H6) | break test 33, H6, on a7f077b: made to happen: os.kill raised, and no line was reported lost; on main too |
| gate: another name, a long description and none are a FAIL (BT34-H3) | break test 34, H3, on e2faeea: a shallow clone's wrong name was NOT PROBED |
| attributes: a tree that another account owns is looked at all the same (BT34-H7) | break test 34, H7, on e2faeea: git's refusal of such a tree was a FAIL |
| gate: ended from outside, it ends its command and gives the summary, and the wrapper still reports (BT34-H1) | break test 34, H1, on e2faeea: the command ran on, no summary, no report |
| gate: a row of a skipped block whose check is gone from the source is a FAIL, not NOT PROBED (BT34-H5) | break test 34, H5, on e2faeea: made to happen as root without CAP_SYS_ADMIN |
| recorder: a stand-in for the calls that the group scan makes changes neither the record nor the call (BT35-H6) | break test 35, H6, on da5baf2: made to happen, on main too: an empty group, or a TypeError |
| files: each pointer to a heading of another file leads to one that is there (BT36-H2) | break test 36, H2, on 6478835: made to happen: without the box, the rule on what an installer is asked stood in another file than the one named; a second such pointer was found by this check |
| the scripts as the files they are: a pull request whose base the checkout lacks is handed to the reviewer from the host's clone, and without a host it is said what is missing (BT36-H4) | break test 36, H4, on 6478835: made to happen: NO HAND-OFF, and no way on; not on main |
| the scripts as the files they are: a fix goes into the checkout by apply_fix.sh alone, beside what the user has staged, and stays the run's own once it is pushed (BT36-H5, BT36-H7) | break test 36, H5 and H7, on 6478835: made to happen: started as a file it knew no function and no value of the run's, and applied nothing; a pushed fix voided the run. H5 not on main |
| pin.sh: commits of the checkout's own that the host's head lacks are said, on top of it or apart from it, for a branch and a pull request, and it runs where there is no bash (BT36-H9, BT37-H3) | break test 36, H9 and a note, on 6478835: made to happen: a syntax for bash alone, as in Alpine's images there is none; break test 37, H3, on 79ab80f: made to happen: an amended commit was not named |
| pin.sh: a skill whose files are read-only gives a run that can be set up, by an ordinary user too (BT36-H8) | break test 36, H8, on 6478835: by reading |
| namespace run: as the file it is, its arguments are what the interpreter runs (BT36-H6) | break test 36, H6, on 6478835: made to happen: without S exported it was NOT PROBED for no reason of the project's; not on main |
| summarize.py: a report that names no test, or none at all, is an error and writes nothing; several reports are read as one (BT36-H3) | break test 36, H3, on 6478835: made to happen: NUnit's XML, and one cut short, gave two empty sets and exit 0; not on main |
| text: without the box only what is the run's is ended, and the installers are asked first; a start asks once the build is mapped (BT36-H1, BT36-H2) | break test 36, H1, H2 and a note, on 6478835: by reading |
| pin.sh: a fix is not put on a branch that lacks the head under test, and the start says so (BT37-H2) | break test 37, H2, on 79ab80f: made to happen, on main too: the fix went on an older commit, and the end said HEAD UNCHANGED |
| pin.sh: no hook of the project's runs at the start, where the user's git configuration names a directory of the tree for them (BT37-H1) | break test 37, H1, on 79ab80f: made to happen, on main too |
| pin.sh: a checkout that is only behind, or is on a branch that the host has, is not said to have commits of its own; one that the host has replaced is APART; those on another branch are named, and the command given tests them (BT38-H1 to H4) | break test 38, H1 to H4, on 18042a3: made to happen, H1 and H2 in ordinary set-ups where main said nothing; H5 to H7: three checks that could pass with the fault there |
