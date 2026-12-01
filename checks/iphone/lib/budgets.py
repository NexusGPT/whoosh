"""J3 (the lead, 30 Nov 05:0x): the owner's rule of 10 Nov keeps ONE time limit per test command. A listed program whose self-test takes longer
than the runner's default alone on this Mac has its OWN stated budget, a row of checks/iphone/lib/budgets.txt:
    <program path> | <seconds> | <its measure: seconds alone, the date, the margin>
Every other program keeps the default (run.py CHILD_TIMEOUT_S). There is no global number to raise."""
import os

TABLE = os.path.join("checks", "iphone", "lib", "budgets.txt")


def rows(root):
    """[(program, seconds or None, measure, line number)] from the table at root (none when the table is absent)."""
    p = os.path.join(root, TABLE)
    if not os.path.exists(p):
        return []
    out = []
    with open(p, encoding="utf-8") as h:
        for n, raw in enumerate(h, 1):
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            parts = [x.strip() for x in s.split("|", 2)] + ["", ""]
            program, secs, measure = parts[0], parts[1], parts[2]
            out.append((program, int(secs) if secs.isdigit() else None, measure, n))
    return out


def load(root):
    """{program: seconds} of the well-formed rows."""
    return {p: s for p, s, _, _ in rows(root) if isinstance(s, int)}


def problems(root, default, listed=None):
    """What is wrong with the table: a budget that is not a whole number of seconds, one at or under the default (it would say nothing), a row
    with no measure, a program twice, and, given the listed programs, a row for a program the check lists do not run."""
    bad, seen = [], set()
    for program, secs, measure, n in rows(root):
        where = "%s:%d %s" % (TABLE, n, program)
        if secs is None:
            bad.append("%s: its budget is not a whole number of seconds" % where)
        elif secs <= default:
            bad.append("%s: its budget %d s is not above the default %d s (the row says nothing)" % (where, secs, default))
        if not measure:
            bad.append("%s: no measure (seconds alone, the date, the margin)" % where)
        if program in seen:
            bad.append("%s: the program twice" % where)
        seen.add(program)
        if listed is not None and program not in listed:
            bad.append("%s: a program the check lists do not run" % where)
    return bad


def timeout_for(root, program, default):
    """The time limit of one listed program's self-test: its own budget, else the default."""
    return load(root).get(program, default)
