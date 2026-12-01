"""The runner's own cases (checks/iphone/run.py --selftest-runner), each on a model tree in a temporary folder, and the MUTANTS table:
each mutant breaks the runner in one way and must turn its case red. No check of the repo runs; the model checks print one line."""
import os
import shutil

import checklist
import judge
import orphans
import routes
import selfadd
import selfbudget
import selffirst
import selflinks
import selfstack
from selfmodel import model_files, tree

def c1_load_and_order():
    t = tree({"a.check": "one|p|python3 checks/one.py\nmem|p|python3 perf/memory-iphone.py\n", "b.check": "two|m|python3 checks/two.py --live\n"})
    try:
        e, bad = checklist.load(t)
        order = [x.name for x in e]
        ok = not bad and order == ["one", "two", "mem"]
        return "PASS" if ok else "FAIL", "3 lines from 2 files, perf last: %s %s" % (order, bad)
    finally:
        shutil.rmtree(t)


def c2_zero_is_red():
    t = tree()
    try:
        e, bad = checklist.load(t)
        ok = not e and any("zero" in b for b in bad)
        return "PASS" if ok else "FAIL", "no check-list file: %s" % (bad or "no problem reported")
    finally:
        shutil.rmtree(t)


def c3_bad_lines():
    t = tree({"a.check": "x|q|cmd\nx|p|cmd\nx|p|cmd2\njust words\n", "empty.check": "# nothing\n"})
    try:
        _, bad = checklist.load(t)
        want = ["kind 'q'", "already used", "not 'name|kind|command'", "no check in the file"]
        miss = [w for w in want if not any(w in b for b in bad)]
        return "PASS" if not miss else "FAIL", "bad kind, a name twice, a malformed line, an empty file: missing %s" % miss
    finally:
        shutil.rmtree(t)


def c4_mutants_and_seen_red():
    """Judged by running: a check whose --selftest is answered by an imported runner passes (no word MUTANTS or --selftest in its file); one
    that prints green without naming a mutant fails; one whose mutant stayed green fails; one that ignores --selftest fails."""
    runner = "import sys\ndef run(muts):\n    if '--selftest' in sys.argv:\n        print('  | mutant | seen |')\n        for m in muts: print('  | %s | RED: a |' % m)\n        print('2 checks, 0 failed, 0 not judged')\n"
    t = tree(files={"checks/seamrun.py": runner,
                    "checks/imported.py": "import os, sys\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport seamrun\nseamrun.run(['m1', 'm2'])\n",
                    "checks/greenonly.py": "print('selftest: 3 cases, 0 failed')\n",
                    "checks/stayed.py": "print('| m1 | NOT RED (red: none) |')\nprint('selftest: 1 problem(s)')\n",
                    "checks/ignores.py": "import sys\nprint('NOT JUDGED all: no socket')\nsys.exit(1)\n"})
    keep, judge.emit = judge.emit, lambda *a, **k: None   # round 10: the fixtures' own words ("NOT RED") stay out of this run's output, which is judged too
    try:
        r = tuple(judge.seen_red(t, "checks/%s.py" % n, 30)[0] for n in ("imported", "greenonly", "stayed", "ignores"))
        return ("PASS" if r == ("PASS", "FAIL", "FAIL", "FAIL") else "FAIL"), "imported runner, green only, a mutant stayed, no answer: %s" % (r,)
    finally:
        judge.emit = keep
        shutil.rmtree(t)


def c5_orphans():
    t = tree({"a.check": "one|p|python3 checks/onephone-check.py\nJ|m|python3 journeys/run.py J4\n"})
    try:
        e, _ = checklist.load(t)
        paths = ["checks/onephone-check.py", "checks/newphone-check.py", "checks/oldphone-check.py", "checks/mac-check.py", "checks/iphone/run.py"]
        rows = {p: v for p, v, _ in orphans.scan(paths, e, {"checks/oldphone-check.py": "reason"})}
        want = {"checks/onephone-check.py": "PASS", "checks/newphone-check.py": "FAIL", "checks/oldphone-check.py": "WAIVED"}
        return ("PASS" if rows == want else "FAIL"), "loaded, new and unloaded, waived: %s" % rows
    finally:
        shutil.rmtree(t)


def c6_routes_source(drop=None, extra=None):
    t = tree(files=model_files(drop, extra))
    try:
        rows, _ = routes.source_cases(t)
        bad = [r for r in rows if r[1] != "PASS"]
        return ("PASS" if not bad else "FAIL"), "registry source cases: %s" % (bad or [r[0] for r in rows])
    finally:
        shutil.rmtree(t)


def c7_route_removed_is_red():
    v, d = c6_routes_source(drop="ThreadPhone")
    return ("PASS" if v == "FAIL" else "FAIL"), "one screen's addScreen removed reads red: %s" % d


CASES = [("S1", c1_load_and_order), ("S2", c2_zero_is_red), ("S3", c3_bad_lines), ("S4", c4_mutants_and_seen_red),
         ("S5", c5_orphans), ("S6", c6_routes_source), ("S7", c7_route_removed_is_red)] + selfstack.cases(c6_routes_source) + selflinks.cases(c6_routes_source) + selffirst.cases() + selfadd.cases() + selfbudget.cases()

# MUTANTS: name -> (the case it must turn red, how the runner is broken)
MUTANTS = {
    "glob-dropped": ("S1", (checklist.glob, "glob", lambda *a, **k: [])),
    "zero-not-named": ("S2", (checklist, "load", lambda root: ([], []))),
    "exit-is-enough": ("S4", (judge, "read_result", lambda code, out: ("PASS" if code == 0 else "FAIL", "exit %d" % code))),
    "orphan-comparison-skipped": ("S5", (orphans, "candidates", lambda paths: [])),
    "perf-not-last": ("S1", (checklist.Entry, "is_perf", lambda self: False)),
    "registrations-unread": ("S6", (routes, "ADD", routes.re.compile(r"(?!x)x"))),
}
for _m in (selfstack, selflinks, selffirst, selfadd, selfbudget):
    MUTANTS.update(_m.MUTANTS)


def run():
    rows = [("runner." + cid, *fn()) for cid, fn in CASES]
    for name, spec in MUTANTS.items():
        case, (obj, attr, value) = spec
        old = getattr(obj, attr)
        setattr(obj, attr, value)
        try:
            got = dict(CASES)[case]()[0]
        finally:
            setattr(obj, attr, old)
        rows.append(("mutant." + name, "PASS" if got == "FAIL" else "FAIL", "turns %s red: %s" % (case, got == "FAIL")))
    return rows
