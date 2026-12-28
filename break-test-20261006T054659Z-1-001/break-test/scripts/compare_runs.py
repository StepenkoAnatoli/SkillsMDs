# $S/compare_runs.py OLD NEW [COUNT]: each file has one tab-separated line per run: its name, its outcome (passed,
# skipped, failed), the reason's whole text, and what it left running (a backslash, tab, newline and carriage return
# in a field written as \\, \t, \n and \r). Prints each run whose line changed, the runs OLD had that NEW lacks
# (exit 1 if any), each new run, and each that failed in both alike. A usage error, a report it cannot write, a file
# that cannot be read, one with no record or a BOM, or one with a line of another shape (an empty line is allowed), a
# backslash in a field that is not one of those escapes, a skipped run with no reason (empty, or only spaces and escaped
# tabs, newlines and carriage returns), or a name twice, is refused: exit 2. So is an OLD that does not hold COUNT runs,
# when COUNT is given.
import os, re, sys


def encoded(text, stream):  # the stream's own encoding, escaped where it cannot say a character; UTF-8 where it
    try:                       # cannot be used so (an unknown codec, or one like idna that takes no error handler)
        return text.encode(getattr(stream, "encoding", None) or "utf-8", errors="backslashreplace")
    except (UnicodeError, LookupError):
        return text.encode("utf-8", errors="backslashreplace")


def say(message):  # a diagnostic, best effort, straight to descriptor 2: nothing buffered that could fail again at
    try:           # exit and turn exit 2 into 120
        os.write(2, encoded(f"{message}\n", sys.stderr))
    except OSError:
        pass


ESCAPED = re.compile(r"(?:[^\\]|\\[\\tnr])*")  # a field: no backslash but \\, \t, \n and \r
OUTCOMES = ("passed", "skipped", "failed")


def decoded(field):  # each escape read once, from the left: \\\t is a backslash and a tab
    return re.sub(r"\\([\\tnr])", lambda m: {"t": "\t", "n": "\n", "r": "\r"}.get(m[1], m[1]), field)


def load(path):
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="\n") as source:
            lines = source.readlines()
    except OSError as error:  # missing or unreadable: no comparison was made, so not exit 1 (a change)
        say(f"{path}: cannot be read: {error.strerror or error}")
        sys.exit(2)
    if not any(line != "\n" for line in lines) or lines[0].startswith("\ufeff"):  # nothing recorded, or a BOM
        say(f"{path}: no record, or a byte order mark before the first: refused")
        sys.exit(2)
    runs = {}
    if not lines[-1].endswith("\n"):  # every record ends with a newline: a last line without one was cut short
        say(f"{path}:{len(lines)}: cut short, no newline at its end: refused")
        sys.exit(2)
    for number, line in enumerate(lines, 1):
        if line.startswith("\ufeff"):  # a byte order mark on any line (a file joined from one written with it)
            say(f"{path}:{number}: a byte order mark: refused")
            sys.exit(2)
        if line in ("\n", ""):  # an empty line; one of spaces or tabs is not a record, and is refused below
            continue
        fields = line.rstrip("\n").split("\t")  # lines end at \n alone: a raw \r stays in its field, and is refused
        if (len(fields) != 4 or not fields[0] or fields[1] not in OUTCOMES or "\r" in line
                or not all(ESCAPED.fullmatch(f) for f in fields)):
            say(f"{path}:{number}: not a record (name, outcome, reason, left running): {line!r}")
            sys.exit(2)
        if fields[1] == "skipped" and not decoded(fields[2]).strip():  # a skip says why it skipped
            say(f"{path}:{number}: {fields[0]} skipped with no reason: refused")
            sys.exit(2)
        if fields[0] in runs:
            say(f"{path}:{number}: {fields[0]} recorded twice")
            sys.exit(2)
        runs[fields[0]] = fields[1:]
    return runs


if len(sys.argv) not in (3, 4) or not all(re.fullmatch("[0-9]{1,9}", c) for c in sys.argv[3:]) or sys.stdout is None:
    say("usage: compare_runs.py OLD NEW [COUNT], with a standard output")  # no comparison
    sys.exit(2)
old, new = load(sys.argv[1]), load(sys.argv[2])
if len(sys.argv) == 4 and len(old) != int(sys.argv[3]):  # OLD cut short at a line's end reads as fewer runs
    say(f"{sys.argv[1]}: {len(old)} runs, not {sys.argv[3]}: refused")
    sys.exit(2)
changed = [n for n in sorted(new) if n in old and old[n] != new[n]]
missing = sorted(old.keys() - new.keys())
report = [f"{n}: was {old[n]}, now {new[n]}" for n in changed] + [f"{n}: not rerun" for n in missing]
report += [f"{n}: new, {new[n]}" for n in sorted(new.keys() - old.keys())]
report += [f"{n}: still {new[n]}" for n in sorted(new) if new[n][0] == "failed" and old.get(n) == new[n]]
report.append(f"{len(new.keys() & old.keys())} compared, {len(changed)} changed, {len(new.keys() - old.keys())} new, "
              f"{sum(new[n][0] == 'failed' for n in new)} failed now")
data = encoded("".join(line + "\n" for line in report), sys.stdout)
try:  # written to the descriptor, each byte accounted for: a buffered or unbuffered write can lose it silently
    sys.stdout.flush()
    while data:
        data = data[os.write(sys.stdout.fileno(), data):]  # BlockingIOError (a full nonblocking pipe) is an OSError
except OSError as error:  # the report did not reach its reader (a full disk, a closed or full pipe): not exit 1
    say(f"compare_runs.py: could not write the report: {error.strerror or error}")
    sys.exit(2)  # nothing is left in stdout's buffer (written with os.write), so the flush at exit cannot fail
sys.exit(1 if changed or missing else 0)
