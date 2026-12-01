"""J3: the runner's own cases for the per-program time budget (lib/budgets.py), each on a model tree in a temporary folder.
  B1 the table is read: a well-formed row is a budget; a row under the default, one with no measure, one not a number and a doubled program are named
  B2 a listed program runs under ITS budget: a 2 s self-test passes under a 1 s default when its row says 5, and fails over 1 s with no row
  B3 the runner's real round asks the budget of each program (run.py's real_tree_cases)"""
import os
import shutil

import budgets
import judge
from selfmodel import tree

SLOW = "import sys, time\nif '--selftest' in sys.argv:\n    time.sleep(2)\n    print('| mutant m1 | RED: a |')\n    print('1 checks, 0 failed, 0 not judged')\n"
TABLE = ("# program | seconds | measure\n"
         "checks/slow.py | 5 | 2.0 s alone (model), margin x2.5\n"
         "checks/low.py | 1 | 0.1 s alone (model)\n"
         "checks/nomeasure.py | 400 |\n"
         "checks/word.py | soon | 1 s alone\n"
         "checks/slow.py | 6 | 2.0 s alone, again\n")


def b1_table_read():
    t = tree(files={budgets.TABLE: TABLE, "checks/slow.py": SLOW})
    try:
        got = budgets.load(t).get("checks/slow.py")
        bad = budgets.problems(t, 2, listed=["checks/slow.py"])
        want = ("checks/low.py", "checks/nomeasure.py", "checks/word.py", "twice")
        named = all(any(w in b for b in bad) for w in want)
        unlisted = any("checks/low.py" in b and "not run" in b for b in bad)
        ok = got in (5, 6) and named and unlisted
        return ("PASS" if ok else "FAIL"), "checks/slow.py's budget %r; problems named %s" % (got, bad)
    finally:
        shutil.rmtree(t)


def b2_program_under_its_budget():
    t = tree(files={budgets.TABLE: "checks/slow.py | 5 | 2.0 s alone (model)\n", "checks/slow.py": SLOW, "checks/other.py": SLOW})
    keep, judge.emit = judge.emit, lambda *a, **k: None
    try:
        own = judge.seen_red(t, "checks/slow.py", budgets.timeout_for(t, "checks/slow.py", 1))[0]
        bare = judge.seen_red(t, "checks/other.py", budgets.timeout_for(t, "checks/other.py", 1))
        ok = own == "PASS" and bare[0] == "FAIL" and "over 1 s" in bare[1]
        return ("PASS" if ok else "FAIL"), "under its budget %s; with no row %s" % (own, bare)
    finally:
        judge.emit = keep
        shutil.rmtree(t)


def b3_round_asks_the_budget():
    run_py = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "run.py")
    src = open(run_py, encoding="utf-8").read()
    body = src.split("def real_tree_cases(root):")[1].split("\ndef ")[0] if "def real_tree_cases(root):" in src else ""
    asks = "judge.seen_red(root, s, budgets.timeout_for(root, s, CHILD_TIMEOUT_S))" in body
    table = "budgets.problems(root, CHILD_TIMEOUT_S" in body
    return ("PASS" if asks and table else "FAIL"), "the round's limit is each program's budget %s; the table's problems are a row of the round %s" % (asks, table)


def cases():
    return [("B1", b1_table_read), ("B2", b2_program_under_its_budget), ("B3", b3_round_asks_the_budget)]


MUTANTS = {
    "budget-rows-unread": ("B1", (budgets, "rows", lambda root: [])),
    "budget-ignored": ("B2", (budgets, "timeout_for", lambda root, program, default: default)),
}
