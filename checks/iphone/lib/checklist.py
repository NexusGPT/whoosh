"""The phone round's check list: every `checks/iphone/*.check` file, one line `name|kind|command` per check (docs/IPHONE-CONTRACT.md
"Check-list files"). Loaded here once for the round (scripts/iphone-round.sh), the selftest, the orphan scan and the routes check."""
import glob
import os
import re

KINDS = {"p": "phone only", "m": "Mac and phone", "s": "Mac and phone on one shared loopback mail server"}
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


class Entry:
    def __init__(self, name, kind, command, source, line):
        self.name, self.kind, self.command, self.source, self.line = name, kind, command, source, line

    def text(self):
        return "%s|%s|%s" % (self.name, self.kind, self.command)

    def script(self):
        """The repo file the command runs: its first `*.py` word; `journeys/run.py Jn` names journeys/Jn.py (where its MUTANTS live)."""
        words = [w.strip('"\'') for w in self.command.split()]
        py = next((w for w in words if w.endswith(".py")), None)
        if py == "journeys/run.py":
            j = next((w for w in words[words.index(py) + 1:] if re.match(r"^J\d+$", w)), None)
            if j:
                return "journeys/%s.py" % j
        return py

    def is_perf(self):
        return (self.script() or "").startswith("perf/")


def parse(path, text):
    """(entries, problems) of one check-list file. Blank lines and lines starting with # are skipped."""
    out, bad = [], []
    rel = os.path.basename(path)
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split("|", 2)
        if len(parts) != 3:
            bad.append("%s:%d: not 'name|kind|command': %s" % (rel, i, s))
            continue
        name, kind, cmd = (p.strip() for p in parts)
        if not NAME.match(name):
            bad.append("%s:%d: bad name %r" % (rel, i, name))
        elif kind not in KINDS:
            bad.append("%s:%d: kind %r is not one of %s" % (rel, i, kind, ", ".join(sorted(KINDS))))
        elif not cmd:
            bad.append("%s:%d: no command" % (rel, i))
        else:
            out.append(Entry(name, kind, cmd, rel, i))
    if not out and not bad:
        bad.append("%s: no check in the file" % rel)
    return out, bad


def load(root):
    """(entries in round order, problems). Round order: by file name, then line; checks that run a perf/ file go last, alone at the end
    (a speed or memory reading never shares the machine with another check's load). A run of zero checks is a problem, never a pass."""
    files = sorted(glob.glob(os.path.join(root, "checks", "iphone", "*.check")))
    entries, bad = [], []
    for f in files:
        with open(f, encoding="utf-8") as h:
            e, b = parse(f, h.read())
        entries += e
        bad += b
    seen = {}
    for e in entries:
        if e.name in seen:
            bad.append("%s:%d: name %r already used at %s" % (e.source, e.line, e.name, seen[e.name]))
        seen.setdefault(e.name, "%s:%d" % (e.source, e.line))
    if not entries:
        bad.append("a run of zero checks is red: no line in checks/iphone/*.check (%d files)" % len(files))
    ordered = [e for e in entries if not e.is_perf()] + [e for e in entries if e.is_perf()]
    return ordered, bad


def totals(n, failed, not_judged):
    return "%d checks, %d failed, %d not judged" % (n, failed, not_judged)


def rule_problems(root, welcome_judges):
    """The real check lists held to their rule, with no count of lines (round 8): each line loads (three fields, a known kind, a unique name, a
    non-empty file, not zero lines), each command's file is in the tree, and every welcome judge of scripts/iphone-round.sh names a real check."""
    entries, bad = load(root)
    for e in entries:
        s = e.script()
        if not s or not os.path.exists(os.path.join(root, s)):
            bad.append("%s:%d: %s runs %s, which is not in the tree" % (e.source, e.line, e.name, s))
    names = {e.name for e in entries}
    bad += ["welcome judge %r names no check of checks/iphone/*.check" % j for j in welcome_judges if j not in names]
    return bad


if __name__ == "__main__":   # python3 checks/iphone/lib/checklist.py --rules <root> "<welcome judges>" (scripts/iphone-round.sh --selftest)
    import sys
    problems = rule_problems(sys.argv[2], sys.argv[3].split()) if len(sys.argv) == 4 and sys.argv[1] == "--rules" else ["usage: --rules <root> <judges>"]
    for p in problems:
        print("rule: " + p)
    sys.exit(1 if problems else 0)
