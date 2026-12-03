"""compare.py OLD_SUMMARY NEW_SUMMARY: whether a rerun ended as the historical rerun did.

Both summaries must list exactly the twenty runs below, each once, and each run must have a readable log beside its
summary (<name>.log). For every run, in both reruns, the exit code must be the expected one and the log must record
the expected result, parsed from the probe's own records (JSON lines, or the probe's printed fields), not matched
as loose text. Checking the historical logs too shows that each check accepts the evidence it was written for.
For R9/F10 the reason text must be identical between the refused and the sent case, as the score's reason says.
Prints one line per run; exits 0 only if every check passes in both reruns."""
import ast
import json
import os
import re
import sys

EXPECTED_RC = {  # the historical exit codes: 1 is how several probes report the failure they reproduced
    "ff-R1-reuse": 1, "ff-R1-control": 0, "ff-R3-reuse": 1, "ff-R3-control": 0,
    "d3-R5R7-reuse": 1, "d3-R5R7-control": 0,
    "da-R4-reuse": 1, "da-R4-control": 0, "da-R2-reuse": 1, "da-R2-control": 0,
    "dc-R12-reuse": 0, "dc-R12-control": 0, "dc-R13-foreign": 0, "dc-R13-control": 0,
    "3f-R9F10-eperm": 0, "3f-R9F10-control": 0,
    "01-R16-eperm": 0, "01-R16-control": 0, "01-R16-real": 0, "01-R16-realctl": 0,
}


class Bad(Exception):
    pass


def need(cond, why):
    if not cond:
        raise Bad(why)


def json_lines(text, prefix=""):
    """Every line that is `prefix` followed by a JSON object, parsed."""
    out = []
    for line in text.splitlines():
        if line.startswith(prefix):
            body = line[len(prefix):].strip()
            if body.startswith("{"):
                try:
                    out.append(json.loads(body))
                except ValueError:
                    pass
    return out


def result(text, prefix=""):
    """The probe's result: its last JSON line."""
    rows = json_lines(text, prefix)
    need(rows, f"no JSON result line{' after ' + repr(prefix) if prefix else ''}")
    return rows[-1]


def ff_r1(text, reused):
    m = re.search(r"^command pid P \(keeper's proc\.pid\): (\d+)$", text, re.M)
    need(m, "no command pid line")
    p = int(m.group(1))
    group = [s for s in json_lines(text, "signal (x1): ") if s.get("mechanism") == "killpg" and s.get("target") == p]
    need(group, f"no killpg to the command's group id {p} recorded")
    if reused:  # SIGTERM and SIGKILL reached a group that had taken the reaped command's id
        need(all(s["outcome"] == "sent" and s["group_members"] for s in group), f"killpg not sent to a live group: {group}")
    else:
        need(all(s["outcome"] == "ProcessLookupError" and not s["group_members"] for s in group), f"control: {group}")


def ff_r3(text, reused):
    calls = [s for s in json_lines(text, "signal: ")
             if s.get("mechanism") == "killpg" and any("_keeper_cleanup" in c for c in s.get("caller", []))]
    need(len(calls) == 1, f"expected one killpg from _keeper_cleanup, got {calls}")
    s = calls[0]
    if reused:
        need(s["outcome"] == "sent" and s["group_members"], f"the supervisor's killpg did not reach a live group: {s}")
    else:
        need(s["outcome"] == "ProcessLookupError" and not s["group_members"], f"control: {s}")


def d3(text, reused):
    r = result(text, "RESULT ")
    need(r["reused"] is reused, f"reused is {r['reused']}")
    if reused:
        need(r["observer_got"] == "killed", f"observer_got {r['observer_got']!r}")
    else:
        need(r["observer_got"] == [], f"observer_got {r['observer_got']!r}")


def da_r4(text, reused):
    r = result(text)
    need(r["setup"]["reused"] is reused, f"setup {r['setup']}")
    if reused:
        p = r["setup"]["command_pid"]
        need(r["killpg_calls"] and all(c["pgid"] == p for c in r["killpg_calls"]), f"killpg_calls {r['killpg_calls']}")
    else:
        need(r["killpg_calls"] == [], f"killpg_calls {r['killpg_calls']}")


def da_r2(text, reused):
    r = result(text)
    if reused:
        hits = [x for x in r["same_tick_reuses"]
                if x["reused"] and x["orig_start"] == x["repl_start"] and x["signal_process_returned"]
                and x["repl_after"] == -9]
        need(hits, f"no same-tick reuse signalled: {r['same_tick_reuses']}")
    else:
        need(r["same_tick_reuses"] == [] and r["no_reuse"], f"control: {r}")
        need(not any(x["signal_process_returned"] for x in r["no_reuse"]), f"control signalled: {r['no_reuse']}")


def dc_r12(text, reused):
    r = result(text)
    need(r["replacement"]["reused"] is reused, f"replacement {r['replacement']}")
    need(r["replacement_status"] == ("ended -9" if reused else "running"), f"status {r['replacement_status']!r}")


def dc_r13(text, foreign):
    err = re.search(r"^stderr: (.*)$", text, re.M)
    hb = re.search(r"^heartbeat after the watchdog returned: (\{.*\})$", text, re.M)
    need(err and hb, "no stderr or heartbeat line")
    advancing = ast.literal_eval(hb.group(1))["advancing"]
    if foreign:  # the cleanup failed and the command tree ran on
        need("cleanup FAILED" in err.group(1) and advancing is True, f"{err.group(1)[:120]!r}, advancing={advancing}")
    else:
        need("cleanup verified" in err.group(1) and advancing is False, f"{err.group(1)[:120]!r}, advancing={advancing}")


def f3_r9(text, refused):
    r = result(text)
    kk = r["kill_keeper_group"]
    need(len(kk) == 1, f"kill_keeper_group {kk}")
    need(kk[0]["outcome"] == ("denied" if refused else "pidfd-group"), f"outcome {kk[0]['outcome']!r}")
    need(r["text_mentions_refusal"] is False, f"text_mentions_refusal {r['text_mentions_refusal']}")
    need(isinstance(r.get("error"), str) and r["error"], "no reason text")


def r16(text, refused):
    r = result(text)
    need(r["outcome"] == ("unavailable" if refused else "sent"), f"outcome {r['outcome']!r}")
    need(r["command_alive_after"] is refused, f"command_alive_after {r['command_alive_after']}")


def r16_real(text, refused):
    r16(text, refused)
    r = result(text)
    need(r["uid"] == (65534 if refused else 0), f"uid {r['uid']}")


CHECKS = {
    "ff-R1-reuse": lambda t: ff_r1(t, True), "ff-R1-control": lambda t: ff_r1(t, False),
    "ff-R3-reuse": lambda t: ff_r3(t, True), "ff-R3-control": lambda t: ff_r3(t, False),
    "d3-R5R7-reuse": lambda t: d3(t, True), "d3-R5R7-control": lambda t: d3(t, False),
    "da-R4-reuse": lambda t: da_r4(t, True), "da-R4-control": lambda t: da_r4(t, False),
    "da-R2-reuse": lambda t: da_r2(t, True), "da-R2-control": lambda t: da_r2(t, False),
    "dc-R12-reuse": lambda t: dc_r12(t, True), "dc-R12-control": lambda t: dc_r12(t, False),
    "dc-R13-foreign": lambda t: dc_r13(t, True), "dc-R13-control": lambda t: dc_r13(t, False),
    "3f-R9F10-eperm": lambda t: f3_r9(t, True), "3f-R9F10-control": lambda t: f3_r9(t, False),
    "01-R16-eperm": lambda t: r16(t, True), "01-R16-control": lambda t: r16(t, False),
    "01-R16-real": lambda t: r16_real(t, True), "01-R16-realctl": lambda t: r16_real(t, False),
}
assert set(CHECKS) == set(EXPECTED_RC)


def summary(path):
    """The exit code of each run, with exactly the expected twenty names, each once."""
    rows = re.findall(r"^=== (\S+) rc=(\d+)$", open(path).read(), re.M)
    names = [n for n, _ in rows]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise Bad(f"{path}: runs listed more than once: {dup}")
    missing, extra = sorted(set(EXPECTED_RC) - set(names)), sorted(set(names) - set(EXPECTED_RC))
    if missing or extra:
        raise Bad(f"{path}: missing runs {missing}, unexpected runs {extra}")
    return {n: int(rc) for n, rc in rows}


def check_rerun(summary_path):
    """One line per run, and whether every run of this rerun passed."""
    codes = summary(summary_path)
    folder = os.path.dirname(os.path.abspath(summary_path))
    lines, ok, texts = [], True, {}
    for name, expected in EXPECTED_RC.items():
        why = None
        try:
            with open(os.path.join(folder, f"{name}.log")) as f:
                texts[name] = f.read()
            need(texts[name].strip(), "the log is empty")
            need(codes[name] == expected, f"rc={codes[name]}, expected {expected}")
            CHECKS[name](texts[name])
        except (OSError, Bad, KeyError, TypeError, ValueError, SyntaxError) as e:
            why = f"{type(e).__name__}: {e}"
        ok = ok and why is None
        lines.append(f"{'ok' if why is None else 'FAILED':6} {name:18} rc={codes[name]}" + (f"  {why}" if why else ""))
    try:  # the score's reason: the text is the same whether the keeper's group signal was refused or sent
        a, b = (result(texts[n])["error"] for n in ("3f-R9F10-eperm", "3f-R9F10-control"))
        need(a == b, f"the two reasons differ:\n  refused: {a}\n  sent:    {b}")
        lines.append("ok     3f-R9F10 pair      the reason is identical whether the signal was refused or sent")
    except (KeyError, Bad, ValueError) as e:
        ok = False
        lines.append(f"FAILED 3f-R9F10 pair      {type(e).__name__}: {e}")
    return lines, ok


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    all_ok = True
    for label, path in (("historical", argv[1]), ("new", argv[2])):
        print(f"== {label}: {path}")
        try:
            lines, ok = check_rerun(path)
        except (OSError, Bad) as e:
            lines, ok = [f"FAILED {e}"], False
        print("\n".join(lines))
        all_ok = all_ok and ok
    print("both reruns ended as recorded: 20 of 20 runs each" if all_ok else "the reruns do NOT match")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
