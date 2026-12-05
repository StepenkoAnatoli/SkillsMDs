"""compare.py OLD_SUMMARY NEW_SUMMARY: whether a rerun ended as the historical rerun did.

Both summaries must list exactly the twenty runs below, each once, and each run must have a readable log beside its
summary (<name>.log). For every run, in both reruns, the exit code must be the expected one and the log must record
the expected result. Each log is read whole, against the lines its probe prints: every line must be one of them, at its
place, and each record on a line (JSON, or a Python literal printed with repr) is parsed strictly. A line the probe
does not print there, a missing line, or a record that does not parse, is an error: nothing is skipped (GPT's eighth
review). Checking the historical logs too shows that each check accepts the evidence it was written for. For R9/F10
the reason text must be identical between the refused and the sent case, as the score's reason says. Prints one line
per run; exits 0 only if every check passes in both reruns."""
import ast
import json
import math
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


def _no_constant(name):
    """parse_constant: json.loads accepts NaN, Infinity and -Infinity, which JSON does not have (GPT's ninth review)."""
    raise Bad(f"a JSON record holds {name}, which is not JSON")


def json_record(body):
    """One JSON object, parsed strictly: an error if it does not parse, is not an object, names a key twice, or holds
    NaN, Infinity, -Infinity or a number too large to be finite (1e999), at any depth."""
    try:
        obj = json.loads(body, object_pairs_hook=_unique_keys, parse_constant=_no_constant)
    except ValueError:
        raise Bad(f"a JSON record does not parse: {body[:200]!r}")
    need(isinstance(obj, dict), f"a JSON record is not an object: {body[:200]!r}")
    # a number too large for a float, such as 1e999, parses as inf, which parse_constant never sees (GPT's 10th review)
    need(_finite(obj), f"a JSON record holds a number that is not finite: {body[:200]!r}")
    return obj


def _finite(value):
    """Whether every float in a parsed literal, at any depth, is finite (a literal such as 1e999 is infinite)."""
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, complex):
        return math.isfinite(value.real) and math.isfinite(value.imag)
    if isinstance(value, dict):
        return all(_finite(k) and _finite(v) for k, v in value.items())
    if isinstance(value, (list, tuple, set, frozenset)):
        return all(_finite(v) for v in value)
    return True


def strict_literal(text):
    """A Python literal (the probes print dicts with repr), with no dict, at any depth, naming a key twice, and no
    float that is not finite (as JSON records may hold no NaN or Infinity). Keys are compared as a dict compares them,
    so 1, 1.0 and True are one key (GPT's eighth review), and a dict that unpacks another (**) is an error."""
    try:
        tree = ast.parse(text, mode="eval")
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                need(None not in node.keys, f"a dict unpacks another: {text[:200]!r}")
                seen = {}
                for k in node.keys:
                    key = ast.literal_eval(k)
                    need(key not in seen, f"a dict names the key {key!r} twice (as a dict compares keys): {text[:200]!r}")
                    seen[key] = True
        value = ast.literal_eval(tree)
    except (SyntaxError, ValueError, TypeError, MemoryError, RecursionError):
        raise Bad(f"not a Python literal: {text[:200]!r}")
    need(_finite(value), f"a literal holds a float that is not finite: {text[:200]!r}")
    return value


PARSE = {"str": str, "int": int, "json": json_record, "literal": strict_literal}


def expect(key, pattern, count=1, **parse):
    """One kind of line in a log's grammar: its name, the regular expression the whole line must match, how many such
    lines in a row (1, "?" for none or one, "*" for any number, "+" for one or more), and how to parse each named
    group (PARSE's keys; str when not named)."""
    return key, re.compile(pattern), count, parse


def read_log(text, grammar):
    """Every line of `text`, in order, against `grammar` (a list of expect()): each line must match the pattern its
    place allows, whole, and each named group is parsed. A line that matches nothing allowed at its place, a line
    missing, a log that does not end with a newline (cut short), or a record that does not parse, is an error: a record
    is found by its place in the log, never by what its text looks like (GPT's eighth review). Returns
    {key: [{group: value}, ...]}."""
    need(text.endswith("\n"), "the log does not end with a newline")
    lines = text[:-1].split("\n")
    out, i = {}, 0
    for key, rx, count, parse in grammar:
        most = 1 if count in (1, "?") else len(lines)
        rows = []
        while i < len(lines) and len(rows) < most:
            m = rx.fullmatch(lines[i])
            if m is None:
                break
            rows.append({g: PARSE[parse.get(g, "str")](v) for g, v in m.groupdict().items()})
            i += 1
        if count in (1, "+") and not rows:
            raise Bad(f"line {i + 1}: expected the {key} line, found "
                      + (repr(lines[i][:200]) if i < len(lines) else "the end of the log"))
        out[key] = rows
    if i < len(lines):
        raise Bad(f"line {i + 1} is not a line this probe prints there: {lines[i][:200]!r}")
    return out


# The lines each probe prints (its source is in <head>/probes/), and the containment wrapper's last line, which a run
# without CONTAIN does not have; a wrapper that found processes left after the run prints another line, an error here.
CONTAINED = expect("contained", r"CONTAINMENT: empty, removed", "?")
ONE_RECORD = [expect("record", r"(?P<rec>.*)", rec="json"), CONTAINED]  # R2, R4, R12, R9/F10, R16: one JSON line
D3 = [expect("record", r"RESULT (?P<rec>.*)", rec="json"), CONTAINED]  # R5/R7
OBSERVER = [  # R1 and R3 (h1.py, h3.py): the observer R, placed at the reaped command's id P or elsewhere
    expect("observer", r"observer R pid=(?P<r>\d+); R is P: (?P<is_p>True|False)", r="int"),
    expect("check", r"observer check: marker seen and taken off, nothing else pending"),
    expect("result", r"Result: (?P<rec>.*)", rec="json"),
    expect("after", r"observer R after run\(\): pending=(?P<pending>.*); wait status=(?P<status>.*)"),
]
R1 = [
    expect("before", r"P=(?P<p>\d+); before R: /proc/P exists=(?P<exists>True|False); "
                     r"processes holding P as pid/pgid/sid: (?P<holders>.*)", p="int", holders="literal"),
    *OBSERVER,
    expect("leftover", r"leftover G=(?P<g>\d+) after run\(\): (?P<state>.*)", g="int", state="literal"),
    expect("entered", r"cleanup-entered: (?P<rec>.*)", rec="literal"),
    # h1.py prints a run of identical signal records once, with their number: "signal (x2): ..." stands for two
    expect("signals", r"signal \(x(?P<n>[1-9]\d*)\): (?P<rec>.*)", "*", n="int", rec="json"),
    expect("pid", r"command pid P \(keeper's proc\.pid\): (?P<p>\d+)", p="int"),
    CONTAINED,
]
R3 = [
    expect("before", r"P=(?P<p>\d+); before R: /proc/P exists=(?P<exists>True|False); holders of P: (?P<holders>.*)",
           p="int", holders="literal"),
    *OBSERVER,
    expect("records", r"(?P<tag>event|signal): (?P<rec>.*)", "+", rec="json"),
    CONTAINED,
]
R13 = [  # h6_e2e.sh
    expect("ns", r"ns pid of this sh: (?P<sh>\d+); /proc/self -> (?P<self>\d+)"),
    expect("rc", r"watchdog rc=(?P<rc>\d+)", rc="int"),
    expect("stderr", r"stderr: (?P<err>.*)"),
    expect("heartbeat", r"heartbeat after the watchdog returned: (?P<hb>.*)", hb="literal"),
    expect("starts", r"starts: (?P<starts>.*)", starts="literal"),
    expect("count", r"keeper nonzero signals: (?P<n>\d+)", n="int"),
    expect("signals", r"   (?P<rec>.*)", "*", rec="json"),  # print('  ', record): every line here is a record
    CONTAINED,
]


def record(text, grammar=ONE_RECORD):
    """The probe's one result record: the log must be exactly that line (and the containment line)."""
    return read_log(text, grammar)["record"][0]["rec"]


def is_int(x):
    return type(x) is int  # a bool is an int in Python: true would pass as signal 1 (GPT's seventh review)


def observer(log, reused):
    """The skill's observer R: where it was placed, that its check passed, and what reached it. Returns (P, R).

    The process groups: before R was made, no process held P as its pid, group or session (the probe's "before" line,
    read from /proc), so no group P existed; R calls setsid() as it starts (probes/lib.py, Observer), so it leads a
    group and session of its own, R. Which records can reach P or R is then read from each record (to_observed)."""
    p = log["before"][0]["p"]
    before = log["before"][0]
    need(before["exists"] == "False" and before["holders"] == [],
         f"before R: /proc/P exists={before['exists']}, holders of P {before['holders']!r} (none expected)")
    o, after = log["observer"][0], log["after"][0]
    need((o["is_p"] == "True") is reused and (o["r"] == p) is reused, f"R={o['r']}, P={p}, R is P: {o['is_p']}")
    got = (after["pending"], after["status"])
    if reused:  # R took the reaped command's id, and the cleanup killed it
        need(got == ("killed", "-9"), f"R after the run: pending={got[0]}, status={got[1]}")
    else:
        need(got == ("[]", "None"), f"R after the run: pending={got[0]}, status={got[1]}")
    return p, o["r"]


def group_members(rec):
    """The pids the recorder saw in the target group just before a group signal (killpg, or kill of a negative id),
    from /proc: its group_members, each [pid, ppid, state]. A group signal must carry them; a signal to one pid must
    not (the recorder records them only for a group)."""
    m = rec.get("group_members")
    if rec["mechanism"] == "killpg" or rec["target"] < -1:
        need(isinstance(m, list) and all(isinstance(x, list) and len(x) == 3 and is_int(x[0]) and is_int(x[1])
                                         and isinstance(x[2], str) for x in m),
             f"a group signal record without its group's members: {rec}")
        return [x[0] for x in m]
    need(m is None, f"a signal to one pid with group members: {rec}")
    return []


def to_observed(records, p, r):
    """Of the probe's signal records (lib.install_recorder's, for os.kill and os.killpg), the ones that can reach the
    command's id P or the observer R, all of them: every record must have that shape (kill or killpg, an int target and
    signal, an outcome; a group signal with its members), and none may be a broadcast (kill of 0 or -1). A record can
    reach P or R when its target is P or R, as a pid or as a group (a negative kill target is a group), or when P or R
    was among the members of the group it signalled, whatever that group's id (GPT's tenth review: a process's group
    is not assumed to be its pid). The caller then checks every one of them, so a record more, by another mechanism,
    caller, role or group, is not passed over as unrelated (GPT's ninth review)."""
    out = []
    for rec in records:
        need(rec.get("mechanism") in ("kill", "killpg") and is_int(rec.get("target")) and is_int(rec.get("signal"))
             and isinstance(rec.get("outcome"), str), f"a signal record of the wrong shape: {rec}")
        need(rec["target"] not in (0, -1), f"a broadcast signal record: {rec}")
        members = group_members(rec)  # checked for every record, relevant or not
        if abs(rec["target"]) in (p, r) or {p, r} & set(members):
            out.append(rec)
    return out


def calls_from(rec, function):
    """Whether the record's caller frames include FUNCTION (each frame is file:line:function). These are the strings
    the recorder wrote from the Python stack it saw; this checks the record, it does not authenticate a call stack."""
    return isinstance(rec.get("caller"), list) and any(isinstance(c, str) and c.endswith(f":{function}")
                                                        for c in rec["caller"])


def ff_r1(text, reused):
    log = read_log(text, R1)
    p, r = observer(log, reused)
    need(log["pid"][0]["p"] == p, "P differs between lines")
    # h1.py prints a run of N identical records once, as (xN): each counts N times
    group = to_observed([s["rec"] for s in log["signals"] for _ in range(s["n"])], p, r)
    # every signal that can reach P or R is the keeper's killpg of P's group from _terminate_posix; G's own SIGKILL
    # (another pid) is not one of them
    need(all(s.get("role") == "keeper" and s["mechanism"] == "killpg" and s["target"] == p
             and calls_from(s, "_terminate_posix") for s in group),
         f"a signal that can reach P={p} or R={r} that is not the keeper's killpg of P's group: {group}")
    sigs = [s["signal"] for s in group]
    if reused:  # SIGTERM and then SIGKILL went to P's group id, and R, alone in it, received them
        need(sigs == [15, 9], f"killpg signals to {p}, in order: {sigs}")
        need(all(s.get("outcome") == "sent" and [m[0] for m in s["group_members"]] == [r] for s in group),
             f"killpg not sent to R's group alone: {group}")
    else:
        # ff1ebfa's _terminate_posix sends SIGTERM to the group, and SIGKILL only if the group is still alive after
        # the grace period. In the control the group is already empty, so its one signal is SIGTERM, which finds no
        # process (the historical log); a SIGKILL as well would mean the group was seen alive (GPT's eighth review)
        need(sigs == [15], f"control: killpg signals to {p}, in order: {sigs}")
        need(all(s.get("outcome") == "ProcessLookupError" and s.get("group_members") == [] for s in group),
             f"control: {group}")


def ff_r3(text, reused):
    log = read_log(text, R3)
    p, r = observer(log, reused)
    # every signal record that can reach P or R: exactly one, the supervisor's killpg of P's group from
    # _keeper_cleanup; its other signal (to the keeper's own group) is not one of them
    calls = to_observed([x["rec"] for x in log["records"] if x["tag"] == "signal"], p, r)
    need(len(calls) == 1 and calls[0].get("role") == "supervisor" and calls[0]["mechanism"] == "killpg"
         and calls[0]["target"] == p and calls_from(calls[0], "_keeper_cleanup"),
         f"expected one signal that can reach P={p} or R={r}, the supervisor's killpg of P from _keeper_cleanup, "
         f"got {calls}")
    s = calls[0]
    # the supervisor's SIGKILL to the id, in the reuse and in the control alike (GPT's eighth review)
    need(s["signal"] == 9, f"the supervisor's killpg of {p} is not SIGKILL: {s}")
    if reused:  # it reached R, alone in that group
        need(s.get("outcome") == "sent" and [m[0] for m in s["group_members"]] == [r],
             f"the supervisor's killpg did not reach R's group: {s}")
    else:
        need(s.get("outcome") == "ProcessLookupError" and s.get("group_members") == [], f"control: {s}")


def d3(text, reused):
    r = record(text, D3)
    need(r["reused"] is reused, f"reused is {r['reused']}")
    if reused:
        need(r["observer_got"] == "killed", f"observer_got {r['observer_got']!r}")
    else:
        need(r["observer_got"] == [], f"observer_got {r['observer_got']!r}")


def da_r4(text, reused):
    r = record(text)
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
    r = record(text)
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
    r = record(text)
    need(r["replacement"]["reused"] is reused, f"replacement {r['replacement']}")
    need(r["replacement_status"] == ("ended -9" if reused else "running"), f"status {r['replacement_status']!r}")


def dc_r13(text, foreign):
    log = read_log(text, R13)
    err = log["stderr"][0]["err"]
    hb = log["heartbeat"][0]["hb"]
    need(isinstance(hb, dict) and "advancing" in hb, f"heartbeat {hb!r}")
    advancing = hb["advancing"]
    signals = log["count"][0]["n"]
    # every line after the count is a signal record (read_log); there must be as many as the count says, up to the
    # eight the probe prints, each a nonzero signal number: a record more or less contradicts the count (GPT's sixth
    # and eighth reviews)
    sigs = [x["rec"].get("sig") for x in log["signals"]]
    need(len(sigs) == min(signals, 8) and all(is_int(s) and s != 0 for s in sigs),
         f"{len(sigs)} signal record(s) {sigs} for 'keeper nonzero signals: {signals}'")
    failed, verified = "cleanup FAILED" in err, "cleanup verified" in err
    if foreign:  # the keeper signalled nothing, the cleanup failed, and the command tree ran on
        need(failed and not verified and advancing is True and signals == 0,
             f"{err[:120]!r}, advancing={advancing}, keeper signals={signals}")
    else:
        need(verified and not failed and advancing is False and signals >= 1,
             f"{err[:120]!r}, advancing={advancing}, keeper signals={signals}")


def f3_r9(text, refused):
    r = record(text)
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
    r = record(text)
    need(r["outcome"] == ("unavailable" if refused else "sent"), f"outcome {r['outcome']!r}")
    need(r["command_alive_after"] is refused, f"command_alive_after {r['command_alive_after']}")


def r16_real(text, refused):
    r16(text, refused)
    r = record(text)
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

RUN_LINE = re.compile(r"=== (?P<name>\S+) rc=(?P<rc>0|[1-9]\d*)")
DONE_LINE = re.compile(r"=== rerun done \d\d:\d\d:\d\d")


def summary(path):
    """The exit code of each run: exactly the expected twenty names, each once, then the line that ends the rerun.
    Every line that starts with "===" (spaces before it aside) must be one of those two, whole: a malformed one, such
    as a second entry for a run with a broken exit code, is an error, not skipped (GPT's eighth review). The lines
    between them are each log's last lines, for a reader; compare.py reads the logs themselves."""
    rows, done = [], 0
    for line in open(path).read().split("\n"):
        if not line.lstrip().startswith("==="):
            continue
        need(done == 0, f"{path}: a line after the rerun's end: {line[:200]!r}")
        m = RUN_LINE.fullmatch(line)
        if m:
            rows.append((m["name"], int(m["rc"])))
        elif DONE_LINE.fullmatch(line):
            done += 1
        else:
            raise Bad(f"{path}: a malformed summary line: {line[:200]!r}")
    need(done == 1, f"{path}: no line ends the rerun ('=== rerun done HH:MM:SS')")
    names = [n for n, _ in rows]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise Bad(f"{path}: runs listed more than once: {dup}")
    missing, extra = sorted(set(EXPECTED_RC) - set(names)), sorted(set(names) - set(EXPECTED_RC))
    if missing or extra:
        raise Bad(f"{path}: missing runs {missing}, unexpected runs {extra}")
    return dict(rows)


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
        except (OSError, Bad, KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
            why = f"{type(e).__name__}: {e}"
        ok = ok and why is None
        lines.append(f"{'ok' if why is None else 'FAILED':6} {name:18} rc={codes[name]}" + (f"  {why}" if why else ""))
    try:  # the score's reason: the text is the same whether the keeper's group signal was refused or sent
        a, b = (record(texts[n])["error"] for n in ("3f-R9F10-eperm", "3f-R9F10-control"))
        need(a == b, f"the two reasons differ:\n  refused: {a}\n  sent:    {b}")
        lines.append("ok     3f-R9F10 pair      the reason is identical whether the signal was refused or sent")
    except (KeyError, Bad, TypeError, ValueError, AttributeError, IndexError) as e:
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
