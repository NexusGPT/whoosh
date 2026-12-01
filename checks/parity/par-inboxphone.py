#!/usr/bin/env python3
"""Parity: iPhone inbox, pull to refresh (plan todo par-inboxphone). The swipe picks are Settings › Swipes (screen 64), the settings
part's page with its own ids and check (lead's ruling of 19 Nov, round 2): their doors and cases left this file.

Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR, docs/CONTROL-SOCKET.md) through journeys/lib,
the same harness as checks/inboxphone-check.py. Expected values come from the fixture and the board defaults
(docs/design/boards/iphone-layout-3/mail-26), never from a built screen.
Run: sh scripts/launch-one.sh <iphone-bundle> -- --fixture-core sh -c 'WHOOSH_SOCKET_DIR="$D" python3 checks/parity/par-inboxphone.py'
Self-test: python3 checks/parity/par-inboxphone.py --selftest   (the stand-in socket of checks/inboxphone-check.py: every case passes on it and goes RED on its mutant)
Prints a line per case, then the MUTANTS table then 'N checks, F failed, U not judged'; exit 1 when F > 0 or U > 0.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.harness import run_journey, print_cases, print_model_cases, declared_mutants, Journey   # noqa: E402
from lib.ctl import Unreadable                                                  # noqa: E402
from lib.fixture import ROWS                                                    # noqa: E402

ID = "par-inboxphone"
TITLE = "iPhone inbox: pull to refresh"
TARGET = "LOCAL"
VISIBLE_OUTCOME = "a pull reads the mail again and keeps the rows on screen"


def why_not_driven():
    d = os.environ.get("WHOOSH_SOCKET_DIR", "")
    if d and os.path.exists(os.path.join(d, "whoosh.sock")):
        return ""
    try:
        out = subprocess.run(["xcrun", "simctl", "list", "runtimes"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    if "iOS" not in out:
        return "the iPhone simulator cannot run: Xcode reports iOS 26.5 is not installed (owner step: Xcode > Settings > Components > iOS 26.5)"
    return "no iPhone app socket: launch the iPhone app in the simulator, then set WHOOSH_SOCKET_DIR"


def drive(j):
    if j.ctl is None and why_not_driven():
        j.notes.append("could-not-drive: " + why_not_driven())
    L = "iphone-inbox.list"
    r = j.step("par-inboxphone-refresh", "Pull to refresh")
    ids = lambda: [x["id"] for x in r.ctl.rows(L)]
    before = {}
    r.expect("rows-before-refresh", lambda: before.setdefault("ids", ids()) is not None, True)
    r.expect("stamp-before", lambda: before.setdefault("t", r.ctl.rows("iphone-inbox.refresh")[0]["refreshed_at"]) is not None, True)
    r.click("iphone-inbox.list.refresh")
    r.expect("refresh-reads-again", lambda: r.ctl.rows("iphone-inbox.refresh")[0]["refreshed_at"] > before["t"], True)
    r.expect("refresh-keeps-the-rows", lambda: ids() == before["ids"], True)


# MUTANTS: per check, the mutation of the app that must turn it red.
# par-inboxphone-refresh/rows-before-refresh | the list region is not registered
# par-inboxphone-refresh/stamp-before | the refresh region is not registered
# par-inboxphone-refresh/refresh-reads-again | pull to refresh does nothing
# par-inboxphone-refresh/refresh-keeps-the-rows | a refresh blanks or reorders the list


class ParModel:
    """The stand-in phone for this check (written from the board and the fixture, never from the app's reply). One mutant per declared label;
    checks/inboxphone-check.py has its own stand-in for screens 9 to 15."""
    LIST = "iphone-inbox.list"

    def __init__(self, mut=()):
        self.mut, self.stamp = set(mut), 1000

    def has(self, label):
        return label in self.mut

    def close(self):
        pass

    def rows(self, ax):
        if ax == self.LIST:
            if self.has("par-inboxphone-refresh/rows-before-refresh"):
                return [{"ax": ax}]
            out = [{"ax": "%s.row.%d" % (ax, i), "id": m["id"]} for i, m in enumerate(ROWS)]
            if self.has("par-inboxphone-refresh/refresh-keeps-the-rows") and self.stamp > 1000:
                out.reverse()
            return out
        if ax == "iphone-inbox.refresh":
            return [{"ax": ax}] if self.has("par-inboxphone-refresh/stamp-before") else [{"ax": ax, "refreshed_at": self.stamp}]
        raise Unreadable("rows %s: not modelled" % ax)

    def click(self, ax):
        if ax == "iphone-inbox.list.refresh":
            if not self.has("par-inboxphone-refresh/refresh-reads-again"):
                self.stamp += 1
            return
        raise Unreadable("click %s: no control" % ax)


def selftest(path):
    """The clean stand-in is green on every case and each declared mutant turns its own case red."""
    labels = declared_mutants(path)
    def run(mut):
        j = Journey(ID, ParModel(mut))
        drive(j)
        cs = j.checks()
        return {c.label for c in cs if c.state != "pass"}, {c.label for c in cs}, cs, {c.label for c in cs if c.state == "fail"}
    bad, seen, cs, _ = run(())
    print_model_cases(cs)
    print("| check | mutant (declared) | seen red |")
    print("|---|---|---|")
    missed = []
    for label in labels:
        red = label in run((label,))[3]     # a mutant is seen red only by a FAIL on its own case, never by a case not judged
        print("| %s | the model carries this mutant | %s |" % (label, "RED on this case" if red else "NOT RED"))
        if not red:
            missed.append(label)
    stray = sorted(seen - set(labels))
    print("%d mutants, %d not seen red; %d clean failures, %d cases without a mutant" % (len(labels), len(missed), len(bad), len(stray)))
    f = len(missed) + len(bad) + len(stray)
    print("%d checks, %d failed, 0 not judged" % (len(labels) + len(seen), f))
    return 0 if f == 0 else 1


def main():
    path = os.path.abspath(__file__)
    if "--selftest" in sys.argv:
        return selftest(path)
    r = run_journey(sys.modules[__name__], path, force_dry="--dry" in sys.argv)
    rows = [l[1:].strip().split(" | ", 1) for l in open(path, encoding="utf-8") if l.startswith("# par-inboxphone") and " | " in l]
    print_cases(r)
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| check | mutant |")
    print("|---|---|")
    for k, v in rows:
        print("| %s | %s |" % (k, v))
    for line in r["fail_list"]:
        sys.stderr.write("FAIL %s\n" % line)
    for line in r["no_mutant"]:
        sys.stderr.write("NO MUTANT %s\n" % line)
    for line in r["stray_mutant"]:
        sys.stderr.write("STRAY MUTANT %s\n" % line)
    if r["unjudged"] and r["notes"]:
        sys.stderr.write("%s\n" % r["notes"][0])
    sys.stderr.write("%s: %s\n" % (r["verdict"], r["evidence"]))
    print("%d checks, %d failed, %d not judged" % (r["checks"], r["failed"], r["unjudged"]))
    ok = r["failed"] == 0 and r["unjudged"] == 0 and r["checks"] > 0 and not r["no_mutant"] and not r["stray_mutant"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
