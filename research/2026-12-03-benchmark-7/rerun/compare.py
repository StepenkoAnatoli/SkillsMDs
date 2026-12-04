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


def _unique_keys(pairs):
    """object_pairs_hook: a JSON object, at any depth, that names a key twice is an error. json.loads would keep the
    last value, so a record holding both a result and its opposite would pass (GPT's seventh review)."""
    obj = {}
    for key, value in pairs:
        need(key not in obj, f"a JSON record names the key {key!r} twice")
        obj[key] = value
    return obj


def strict_json(body):
    """One JSON record, parsed strictly: an error if it does not parse or names a key twice."""
    try:
        return json.loads(body, object_pairs_hook=_unique_keys)
    except ValueError:
        raise Bad(f"a JSON record does not parse: {body[:200]!r}")


def strict_literal(text):
    """A Python literal (the probes print dicts with repr), with no dict, at any depth, naming a key twice."""
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError:
        raise Bad(f"not a Python literal: {text[:200]!r}")
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            keys = [ast.literal_eval(k) for k in node.keys if k is not None]
            need(len(keys) == len(node.keys) and len(set(map(repr, keys))) == len(keys),
                 f"a dict names a key twice, or unpacks one: {text[:200]!r}")
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        raise Bad(f"not a Python literal: {text[:200]!r}")


def json_lines(text, prefix=""):
    """Every line that is `prefix` followed by a JSON object, parsed strictly: one that does not parse, or names a key
    twice, is an error, not skipped (GPT's seventh review)."""
    out = []
    for line in text.splitlines():
        if line.startswith(prefix):
            body = line[len(prefix):].strip()
            if body.startswith("{"):
                out.append(strict_json(body))
    return out


def result(text, prefix=""):
    """The probe's result: its one JSON line (after `prefix`). Each of these probes prints exactly one, so none, two,
    or one that does not parse is an error: a second record could contradict the first, and taking either one would
    accept a log that records the opposite result (GPT's sixth review). A line counts as a record when, stripped, it
    starts with the prefix and then "{", parsed or not."""
    tag = prefix.strip()
    rows = [line.strip()[len(tag):].strip() for line in text.splitlines()
            if line.strip().startswith(tag) and line.strip()[len(tag):].lstrip().startswith("{")]
    where = f" after {prefix!r}" if prefix else ""
    need(len(rows) == 1, f"expected one JSON result line{where}, found {len(rows)}")
    return strict_json(rows[0])


def one_line(text, pattern):
    """The single line that matches `pattern` (a regex anchored to a whole line): none, or two, is an error."""
    found = re.findall(pattern, text, re.M)
    need(len(found) == 1, f"expected one line matching {pattern!r}, found {len(found)}")
    return found[0]


def observer(text, reused):
    """The skill's observer R: where it was placed, that its check passed, and what reached it. Returns (P, R)."""
    p = int(one_line(text, r"^P=(\d+); before R: "))
    r, is_p = one_line(text, r"^observer R pid=(\d+); R is P: (True|False)$")
    one_line(text, r"^observer check: marker seen and taken off, nothing else pending$")
    pending, status = one_line(text, r"^observer R after run\(\): pending=(.*); wait status=(.*)$")
    need((is_p == "True") is reused and (int(r) == p) is reused, f"R={r}, P={p}, R is P: {is_p}")
    if reused:  # R took the reaped command's id, and the cleanup killed it
        need((pending, status) == ("killed", "-9"), f"R after the run: pending={pending}, status={status}")
    else:
        need((pending, status) == ("[]", "None"), f"R after the run: pending={pending}, status={status}")
    return p, int(r)


def ff_r1(text, reused):
    p, r = observer(text, reused)
    need(int(one_line(text, r"^command pid P \(keeper's proc\.pid\): (\d+)$")) == p, "P differs between lines")
    group = [s for s in json_lines(text, "signal (x1): ") if s.get("mechanism") == "killpg" and s.get("target") == p]
    if reused:  # SIGTERM and then SIGKILL went to P's group id, and R, alone in it, received them
        need([s["signal"] for s in group] == [15, 9], f"killpg signals to {p}, in order: {[s['signal'] for s in group]}")
        need(all(s["outcome"] == "sent" and [m[0] for m in s["group_members"]] == [r] for s in group),
             f"killpg not sent to R's group alone: {group}")
    else:
        need(group and all(s["outcome"] == "ProcessLookupError" and not s["group_members"] for s in group),
             f"control: {group}")


def ff_r3(text, reused):
    p, r = observer(text, reused)
    calls = [s for s in json_lines(text, "signal: ")
             if s.get("mechanism") == "killpg" and any("_keeper_cleanup" in c for c in s.get("caller", []))]
    need(len(calls) == 1 and calls[0]["target"] == p, f"expected one killpg of {p} from _keeper_cleanup, got {calls}")
    s = calls[0]
    if reused:  # the supervisor's SIGKILL to the id reached R, alone in that group
        need(s["signal"] == 9 and s["outcome"] == "sent" and [m[0] for m in s["group_members"]] == [r],
             f"the supervisor's killpg did not reach R's group: {s}")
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
    setup = r["setup"]
    need(setup["reused"] is reused, f"setup {setup}")
    need((setup["observer_pid"] == setup["command_pid"]) is reused, f"setup {setup}")
    if reused:  # SIGTERM reached the observer (pending, it blocks signals), then SIGKILL ended it
        calls = r["killpg_calls"]
        need([(c["pgid"], c["sig"], c["outcome"]) for c in calls] == [(setup["command_pid"], 15, "returned"),
                                                                      (setup["command_pid"], 9, "returned")],
             f"killpg_calls {calls}")
        need(15 in calls[0].get("observer_pending_after", []), f"SIGTERM not pending at the observer: {calls[0]}")
        need(r["observer_after"] == "killed", f"observer_after {r['observer_after']!r}")
    else:
        need(r["killpg_calls"] == [] and r["observer_after"] == [], f"control: {r['killpg_calls']}, {r['observer_after']}")


def da_r2(text, reused):
    r = result(text)
    if reused:
        hits = [x for x in r["same_tick_reuses"]
                if x["reused"] and x["orig_start"] == x["repl_start"] and x["signal_process_returned"]
                and x["repl_after"] == -9]
        need(hits, f"no same-tick reuse signalled: {r['same_tick_reuses']}")
    else:  # no reuse: nothing was signalled, and every replacement is still alive
        need(r["same_tick_reuses"] == [] and r["no_reuse"], f"control: {r}")
        need(all(not x["reused"] and not x["signal_process_returned"] and x["repl_after"] is None for x in r["no_reuse"]),
             f"control: {r['no_reuse']}")


def dc_r12(text, reused):
    r = result(text)
    need(r["replacement"]["reused"] is reused, f"replacement {r['replacement']}")
    need(r["replacement_status"] == ("ended -9" if reused else "running"), f"status {r['replacement_status']!r}")


def dc_r13(text, foreign):
    one_line(text, r"^watchdog rc=(\d+)$")
    err = one_line(text, r"^stderr: (.*)$")
    advancing = strict_literal(one_line(text, r"^heartbeat after the watchdog returned: (\{.*\})$"))["advancing"]
    signals = int(one_line(text, r"^keeper nonzero signals: (\d+)$"))
    # the keeper's signal records (indented JSON lines) must be exactly that many, each a nonzero signal: a record more
    # or less contradicts the count (GPT's sixth review)
    records = [line.strip() for line in text.splitlines() if line.startswith(" ") and line.strip().startswith("{")]
    try:
        sigs = [strict_json(r)["sig"] for r in records]
    except (KeyError, TypeError):
        raise Bad(f"a signal record has no signal: {records}")
    # type(s) is int: a bool is an int in Python, and true would pass as a nonzero signal (GPT's seventh review)
    need(len(sigs) == signals and all(type(s) is int and s != 0 for s in sigs),
         f"{len(sigs)} signal record(s) {sigs} for 'keeper nonzero signals: {signals}'")
    failed, verified = "cleanup FAILED" in err, "cleanup verified" in err
    if foreign:  # the keeper signalled nothing, the cleanup failed, and the command tree ran on
        need(failed and not verified and advancing is True and signals == 0,
             f"{err[:120]!r}, advancing={advancing}, keeper signals={signals}")
    else:
        need(verified and not failed and advancing is False and signals >= 1,
             f"{err[:120]!r}, advancing={advancing}, keeper signals={signals}")


def f3_r9(text, refused):
    r = result(text)
    kk = r["kill_keeper_group"]
    need(len(kk) == 1, f"kill_keeper_group {kk}")
    need(kk[0]["outcome"] == ("denied" if refused else "pidfd-group"), f"outcome {kk[0]['outcome']!r}")
    need(r["text_mentions_refusal"] is False, f"text_mentions_refusal {r['text_mentions_refusal']}")
    # the scored defect: the reason says nothing of what was done to the keeper's group. Only the exact text 3f2101d's
    # code gives for this case (the historical logs) is accepted, the command's group id aside
    need(isinstance(r.get("error"), str) and R9_REASON.fullmatch(r["error"]) is not None, f"reason {r.get('error')!r}")


R9_REASON = re.compile(r"the keeper ended while the command ran; SIGKILL was sent to the command's process group \d+ "
                       r"through the command's pidfd; that every member died was not checked, and a descendant that "
                       r"left the group may still run")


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
