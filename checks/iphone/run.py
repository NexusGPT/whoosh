#!/usr/bin/env python3
"""The phone round's runner: loads every check of checks/iphone/*.check (one line `name|kind|command`, docs/IPHONE-CONTRACT.md section 7).
  --list             the round's lines in round order (scripts/iphone-round.sh); exit 1 on a bad line, a name twice, an empty file or zero checks
  --selftest         IP-root-1: the runner's own cases, then each loaded check's own --selftest (a line running this runner: --selftest-runner, lib/judge.py)
  --selftest-runner  the runner's own cases only (no check of the repo runs)
  --orphans          IP-root-2: every phone check file of the repo is loaded, or waived with its reason (lib/waived.txt)
  --routes           IP-root-3: the registry's source half; with WHOOSH_SOCKET_DIR, each registered route driven
  --first-start      round 7: the Mac's first-start flow is closed on the phone (R8, and the phone at first launch on the real engine: kind s, welcome up)
Every mode but --list ends with 'N checks, F failed, U not judged', exit 1 when F or U is above 0. No mode opens a window or a browser.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "lib"))
import budgets  # noqa: E402
import checklist  # noqa: E402
import firststart  # noqa: E402
import judge  # noqa: E402
import orphans  # noqa: E402
import routes  # noqa: E402
import selfcases  # noqa: E402

CHILD_TIMEOUT_S = 300   # the owner's rule of 2026-11-10: every test command under a time limit; the default, a slower program's own is in lib/budgets.txt

# MUTANTS: broken copy, the case it turns red, how it is made ("in --selftest": lib/selfcases.py; else by hand, IPHONE_RUN_ROOT=<copy>).
#   glob-dropped               runner.S1                   checklist.glob.glob answers []                                  (in --selftest)
#   zero-not-named             runner.S2                   checklist.load answers no problem on an empty tree              (in --selftest)
#   exit-is-enough             runner.S4                   judge.read_result passes any exit 0                             (in --selftest)
#   orphan-comparison-skipped  runner.S5                   orphans.candidates answers []                                   (in --selftest)
#   perf-not-last              runner.S1                   Entry.is_perf answers False                                     (in --selftest)
#   registrations-unread       runner.S6                   routes.ADD matches nothing                                      (in --selftest)
#   table-deleted              --selftest <check name>     a copy of the tree with the word MUTANTS removed from one check file
#   new-phone-check            --orphans <path>            a copy of the repo with checks/newphone-check.py added and committed, no .check line
#   route-removed              --routes R1                 SettingsPhoneRegistration.swift without its addScreen line
#   part-without-reset-hook    --routes R10                a part holding screen state with no `fixture reset` observer (partreset.py --selftest)
#   registration-not-called    --routes R4                 PhoneRegistry.swift without SettingsPhoneRegistration.register()
#   screen-not-drawn           --routes D:<surface>        a registration file emptied in a built copy: the surface draws iphone-root.unregistered.<surface>


def report(rows):
    """rows: [(id, verdict, detail)]. Prints each, then the totals line; returns the exit code."""
    for cid, verdict, detail in rows:
        print("%-10s %s :: %s" % (verdict, cid, detail))
    failed = sum(1 for r in rows if r[1] == "FAIL")
    nj = sum(1 for r in rows if r[1] == "NOT JUDGED")
    if not rows:
        print("FAIL       zero :: a run of zero checks is red")
        failed = 1
    print(checklist.totals(len(rows), failed, nj))
    return 1 if failed or nj else 0


def mode_list(root):
    entries, bad = checklist.load(root)
    for b in bad:
        sys.stderr.write("check list: %s\n" % b)
    if bad:
        return 1
    print("\n".join(e.text() for e in entries))
    return 0


def real_tree_cases(root):
    entries, bad = checklist.load(root)
    rows = [("load", "FAIL", b) for b in bad]
    files = sorted({os.path.basename(e.source) for e in entries})
    rows.append(("files", "PASS" if files else "FAIL", "%d check-list files: %s" % (len(files), ", ".join(files))))
    bad = budgets.problems(root, CHILD_TIMEOUT_S, listed={e.script() for e in entries})   # J3: one budget per program, each from its measure
    rows.append(("budgets", "FAIL" if bad else "PASS", "; ".join(bad) or "%d programs with their own budget, the rest %d s" % (len(budgets.load(root)), CHILD_TIMEOUT_S)))
    for e in entries:
        s = e.script()
        p = os.path.join(root, s) if s else ""
        if not s or not os.path.exists(p):
            rows.append((e.name, "FAIL", "%s: the file it runs (%s) is not in the repo" % (e.source, s)))
        else:
            rows.append((e.name,) + judge.seen_red(root, s, budgets.timeout_for(root, s, CHILD_TIMEOUT_S)))
    return rows


def mode_orphans(root):
    paths, problem = orphans.tracked(root)
    if problem:
        return report([("ls-files", "NOT JUDGED", problem)])
    entries, bad = checklist.load(root)
    return report([("load", "FAIL", b) for b in bad] + orphans.scan(paths, entries, orphans.waived(root)))


def mode_routes(root):
    rows, screens = routes.source_cases(root)
    print("registered screens: %d (%s)" % (len(screens), ", ".join(s[1] for s in screens)))
    for line in routes.RESET_LIST:   # R10's list: the message to each part quotes its line
        print(line)
    d = os.environ.get("WHOOSH_SOCKET_DIR", "")
    if not d or not os.path.exists(os.path.join(d, "whoosh.sock")):
        rows += [(cid, "NOT JUDGED", "no phone app socket: run under scripts/iphone-rig.sh") for cid in routes.undriven(screens)]
        return report(rows)
    sys.path.insert(0, os.path.join(root, "journeys"))
    from lib.ctl import Ctl  # noqa: E402 - journeys/lib, the socket client every check uses
    ctl = Ctl().connect()
    try:
        rows += routes.driven_cases(ctl, screens)
    finally:
        ctl.close()
    return report(rows)


def main(argv):
    root = os.environ.get("IPHONE_RUN_ROOT") or ROOT
    if "--list" in argv:
        return mode_list(root)
    if "--selftest-runner" in argv:
        return report(selfcases.run())
    if "--selftest" in argv:
        return report(selfcases.run() + real_tree_cases(root))
    if "--orphans" in argv:
        return mode_orphans(root)
    if "--routes" in argv or "--first-start" in argv:
        return mode_routes(root) if "--routes" in argv else report(firststart.run_mode(root))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
