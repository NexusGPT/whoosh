"""The app's own measure of "open a mail" on the phone, three times in one launch (the owner's bar).

The lead's film of 17:14 logged the tap at 0.61 s and the first change on screen at 0.898 s (290 ms), with the Mac's load at 140 to 370 and the
click a socket door: that number proves nothing. This reads the app's OWN measure instead: `measure mac-main.interaction.commit` (the time
from the event's arrival to the first presented frame, InteractionProbe), right after each `click iphone-inbox.list.row.0`, then the way back
by the top link; the Mac's 1-minute load (`os.getloadavg`, as `sysctl -n vm.loadavg`) beside each.

  O1 open-commit-at-rest   each of the three measures at most INTERACTION_COMMIT_MS (50), judged only at rest (the load gate,
                           journeys/lib/loadgate.py: over PERF_LOAD_MAX the number is printed and the case reads NOT JUDGED)
  O2 commit-arrives        every phone act measured (open a mail, its back, Done) gets a commit from the app: the hidden run on the build of
                           20:38 read "the commit of event 6 did not arrive within 2 s": the measure was armed on the Mac only
                           (InteractionProbe), so the owner's could not be judged on the phone at all. A missing
                           commit FAILS, at any load (the wait is 2 s, far over any load's delay)

  python3 checks/iphone/lib/opencommit.py              inside scripts/iphone-rig.sh (the phone's test copy)
  python3 checks/iphone/lib/opencommit.py --selftest   a stand-in: at rest under 50 green, one over 50 red, a loaded Mac NOT JUDGED
Prints one line per measure and per case, then 'N checks, F failed, U not judged'.
"""
# MUTANTS: mutant | the case it turns red | the broken copy
# MUT slow-open | O1 open-commit-at-rest | the open's commit takes 80 ms at rest
# MUT no-commit | O2 commit-arrives      | the app answers "did not arrive" for every act (the build of 20:38: the measure armed on the Mac only)
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable, click_now  # noqa: E402
from lib.fixture import const  # noqa: E402
from lib import loadgate  # noqa: E402

ROW0 = "iphone-inbox.list.row.0"
BACK = "iphone-thread.back"   # the open mail's own back (ThreadPhoneScreen, its click target `close`)
DONE = "iphone-thread.key.way-out"   # the open mail's Done (a frame key)
TIMES = 3


def commit(c):
    """The app's commit for the last act, or the words of its refusal when none arrived."""
    try:
        return float(c.measure("mac-main.interaction.commit")["ms"]), None
    except Unreadable as e:
        return None, str(e)


def measure_opens(c, load=os.getloadavg, nap=time.sleep, acts=None):
    """The three opens (O1), and every act's commit or its absence into `acts` [(act, ms or None, words)] (O2)."""
    rows = []
    acts = [] if acts is None else acts
    c.send("fixture", "reset")
    nap(1.0)
    for i in range(TIMES):
        before = load()[0]
        click_now(c, ROW0)   # unit S8.13: no wait, no read before the commit (P10.3)
        ms, why = commit(c)
        acts.append(("open %d" % (i + 1), ms, why))
        if ms is not None:
            rows.append((i + 1, ms, before, load()[0]))
        nap(1.0)
        c.click(BACK)
        ms, why = commit(c)
        acts.append(("back %d" % (i + 1), ms, why))
        nap(1.0)
    click_now(c, ROW0)   # unit S8.13: no wait, no read before the commit (P10.3)
    nap(1.0)
    c.click(DONE)
    ms, why = commit(c)
    acts.append(("done", ms, why))
    nap(1.0)
    return rows


def arrives(acts):
    missing = [(a, w) for a, ms, w in acts if ms is None]
    return [("O2 commit-arrives", "FAIL" if missing or not acts else "PASS",
             ("no commit for %s" % "; ".join("%s (%s)" % (a, (w or "")[-70:]) for a, w in missing)) if missing else
             "a commit for each of %d acts: %s" % (len(acts), ", ".join("%s %.1f ms" % (a, ms) for a, ms, _ in acts)))]


def judge(rows, limit, budget):
    lines = ["open %d: commit %.1f ms; the Mac's load %.0f before, %.0f after" % r for r in rows]
    loaded = [r for r in rows if limit is not None and max(r[2], r[3]) > limit]
    over = [r for r in rows if r[1] > budget]
    if loaded:
        v, d = "NOT JUDGED", "the Mac was loaded over PERF_LOAD_MAX %s at %d of %d opens: the numbers are printed, not judged" % (limit, len(loaded), len(rows))
    else:
        v, d = ("FAIL" if over else "PASS"), "the open's commits %s ms (budget %s)%s" % ([round(r[1], 1) for r in rows], budget,
                                                                                     "; over: %s" % [r[0] for r in over] if over else "")
    return lines, [("O1 open-commit-at-rest", v, d)]


def report(lines, res):
    for l in lines:
        print(l)
    for cid, v, d in res:
        print("%-24s %-10s %s" % (cid, v, d))
    f = sum(1 for r in res if r[1] == "FAIL")
    u = sum(1 for r in res if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(res), f, u))
    return 1 if (f or u or not res) else 0


class StandIn:
    def __init__(self, ms):
        self.ms = ms

    def send(self, *a):
        return {"ok": True}

    def click(self, ax):
        self.last = ax
        return {"ok": True}

    def measure(self, ax):
        if self.ms == "none":
            raise Unreadable("measure ('mac-main.interaction.commit',): not judged: the commit of event 6 did not arrive within 2 s")
        return {"ms": self.ms.pop(0) if self.last == ROW0 and self.ms else 9.0}   # an open takes the next of its numbers; back and Done 9


def selftest():
    bad = 0
    for name, ms, load, want in (("at rest, fast", [12.0, 14.0, 11.0], 4.0, "PASS"), ("slow-open", [12.0, 80.0, 11.0], 4.0, "FAIL"),
                                 ("loaded Mac", [12.0, 80.0, 11.0], 400.0, "NOT JUDGED")):
        acts = []
        rows = measure_opens(StandIn(list(ms)), load=lambda: (load, 0, 0), nap=lambda s: None, acts=acts)
        _l, res = judge(rows, 100.0, 50)
        ok = res[0][1] == want and arrives(acts)[0][1] == "PASS"
        bad += 0 if ok else 1
        print("%-14s %-10s %s" % (name, res[0][1], "as expected" if ok else "NOT as expected (%s)" % want))
    acts = []
    measure_opens(StandIn("none"), load=lambda: (4.0, 0, 0), nap=lambda s: None, acts=acts)
    red = arrives(acts)[0][1] == "FAIL"
    bad += 0 if red else 1
    print("%-14s %-10s %s" % ("no-commit", arrives(acts)[0][1], "as expected" if red else "NOT as expected (FAIL)"))
    # unit S8.13: each open's click is click_now (no wait, no read), so the app's commit is the first read after it (P10.3, as duopanes-o1)
    s = StandIn([12.0, 14.0, 11.0])
    s.raw = []
    s._raw_click = lambda ax: (s.raw.append(ax), StandIn.click(s, ax))[1]
    measure_opens(s, load=lambda: (4.0, 0, 0), nap=lambda x: None, acts=[])
    first = s.raw.count(ROW0) == TIMES + 1   # the three opens and the open before Done
    bad += 0 if first else 1
    print("%-14s %-10s %s" % ("commit-first", "PASS" if first else "FAIL", "each open clicked with click_now" if first else
                              "NOT as expected: %d of %d opens clicked with no wait" % (s.raw.count(ROW0), TIMES + 1)))
    print("selftest: %s" % ("fast green, slow red, loaded NOT JUDGED, no commit red on O2, the commit first" if not bad else "%d problem(s)" % bad))
    print("%d checks, %d failed, 0 not judged" % (5, bad))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        return report([], [("O1 open-commit-at-rest", "NOT JUDGED", "no app socket: %s" % e)])
    from lib.phonestart import leave_welcome
    leave_welcome(c)
    acts = []
    try:
        rows = measure_opens(c, acts=acts)
    except Unreadable as e:
        return report([], [("O1 open-commit-at-rest", "NOT JUDGED", "a read failed: %s" % e)] + arrives(acts))
    lines, res = judge(rows, loadgate.load_limit(), const("INTERACTION_COMMIT_MS")) if rows else ([], [("O1 open-commit-at-rest", "NOT JUDGED", "no open got a commit (O2)")])
    return report(lines, res + arrives(acts))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
