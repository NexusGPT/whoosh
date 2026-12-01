#!/usr/bin/env python3
"""Performance: the phone app's launch to the inbox (9) is under LAUNCH_WARM_MS (docs/CONSTANTS.md; docs/TEST-PLAN.md IP-seams-launch).

    WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh <phone .app> -- python3 perf/launch-iphone.py      alone: no other check on the rig
    python3 perf/launch-iphone.py --selftest                                                    a stand-in; each MUTANT must read red

Reads the app's own clock: `measure mac-main.launch` {"ms"} (on the phone since root/frame 55b06bb31: process start to the turn after the inbox
page first appears) once the frame is on
9 with its foot handed, and prints `measure mac-main.launch.phases` beside it when served. The rig's launch is the one judged: a warm figure
needs the rig to have launched the same copy once before (the line prints which, from LAUNCH_RUNS). Not served = NOT JUDGED with the reason,
never a pass. The one load rule (journeys/lib/loadgate.py): above PERF_LOAD_MAX a launch inside the budget is a PASS naming the load, one over
it is NOT JUDGED with its number. Prints the build stamp and the machine load first. Last line: `N checks, F failed, J not judged`.
"""
# MUTANTS: mutant | the case it turns red | the broken app (the stand-in's answer)
# MUT slow-start      | launch.to-9 | a 500 ms wait in the app's start (rig only): the launch over LAUNCH_WARM_MS
# MUT not-on-9        | launch.to-9 | the launch ends elsewhere than the inbox (a launch time of the wrong screen is no launch to 9)
# MUT clock-missing   | launch.to-9 | the app serves no launch time: NOT JUDGED, never a pass
import importlib.util
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable   # noqa: E402
from lib import loadgate                              # noqa: E402

WAIT_S = 10.0


def _mem():
    spec = importlib.util.spec_from_file_location("memory_iphone", os.path.join(ROOT, "perf", "memory-iphone.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MEM = _mem()


def on_nine(c):
    end = time.time() + WAIT_S
    while time.time() < end:
        try:
            f = (c.rows("iphone-frame.state") or [{}])[0]
            if f.get("surface") == "iphone-inbox" and f.get("foot_handed") is True:
                return True
        except Unreadable:
            pass
        time.sleep(0.1)
    return False


def judge(c):
    lim = MEM.constant("LAUNCH_WARM_MS")
    runs = os.environ.get("LAUNCH_RUNS", "1")
    kind = "warm (the second launch of the same copy, LAUNCH_RUNS=%s)" % runs if runs not in ("", "1") else "the rig's launch (LAUNCH_RUNS unset: it may be cold)"
    if not on_nine(c):
        f = (c.rows("iphone-frame.state") or [{}])[0]
        return [("launch.to-9", "FAIL", "the launch never reached 9 with the foot handed (surface %r)" % f.get("surface"))]
    try:
        ms = float(c.measure("mac-main.launch")["ms"])
    except (Unreadable, KeyError, TypeError, ValueError) as e:
        return [("launch.to-9", "NOT JUDGED", "the app serves no launch time (`measure mac-main.launch`: %s). The phone serves it from root/frame "
                 "55b06bb31 (\"process start to the turn after the inbox page first appears\"): on a build that holds it, this line is a fault to report "
                 "with the build's commit" % str(e)[:160])]
    try:
        phases = c.measure("mac-main.launch.phases").get("phases")
        print("launch: phases %s" % (phases if phases else "not served"))
    except Unreadable:
        print("launch: phases not served")
    over = loadgate.gate(ms >= lim)
    d = "%.0f ms, %s, budget LAUNCH_WARM_MS %g ms%s" % (ms, kind, lim, loadgate.note())
    if over is None:
        return [("launch.to-9", "NOT JUDGED", "%s %s" % (loadgate.LOAD_MARK, d))]
    return [("launch.to-9", "FAIL" if over else "PASS", d)]


def report(res):
    for cid, v, d in res:
        print("%-14s %-10s %s" % (cid, v, d))
    f = sum(1 for r in res if r[1] == "FAIL")
    j = sum(1 for r in res if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(res), f, j))
    return 1 if (f or j or not res) else 0


def header(c):
    print("build: %s" % MEM.build_stamp(c))
    print("machine load: %.2f (one-minute average; PERF_LOAD_MAX %s)" % (loadgate.load_now(), loadgate.load_limit()))


def main(argv):
    if "--selftest" in argv:
        return selftest()
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        header(None)
        return report([("launch.to-9", "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (%s)" % e)])
    try:
        header(c)
        return report(judge(c))
    finally:
        c.close()


class Stand:
    def __init__(self, ms, surface="iphone-inbox", served=True):
        self.ms, self.s, self.served = ms, surface, served

    def rows(self, ax):
        return [{"surface": self.s, "foot_handed": True}] if ax == "iphone-frame.state" else []

    def measure(self, ax):
        if ax == "mac-main.launch" and self.served:
            return {"ms": self.ms}
        raise Unreadable("measure %s: no measurement at %s" % (ax, ax))


def selftest():
    global WAIT_S
    WAIT_S = 0.2
    lim = MEM.constant("LAUNCH_WARM_MS")
    saved = loadgate.load_now
    hi = (loadgate.load_limit() or 12) + 4.0
    cases = [  # (name, mutant, stand-in, load, expected verdict)
        ("calm, inside", "-", Stand(lim - 100), 1.0, "PASS"),
        ("calm, a 500 ms wait in the start", "slow-start", Stand(lim - 100 + 500), 1.0, "FAIL"),
        ("calm, ends on 16", "not-on-9", Stand(lim - 100, surface="iphone-mailboxes"), 1.0, "FAIL"),
        ("calm, no launch time served", "clock-missing", Stand(0, served=False), 1.0, "NOT JUDGED"),
        ("busy, inside", "-", Stand(lim - 100), hi, "PASS"),
        ("busy, over", "-", Stand(lim + 500), hi, "NOT JUDGED"),
    ]
    bad = 0
    print("| case | mutant | want | got |")
    print("|---|---|---|---|")
    try:
        for name, mut, st, load, want in cases:
            loadgate.load_now = lambda load=load: load
            got = judge(st)[0][1]
            bad += 0 if got == want else 1
            print("| %s | %s | %s | %s%s |" % (name, mut, want, got, "" if got == want else "  WRONG"))
    finally:
        loadgate.load_now = saved
    print("budget read from docs/CONSTANTS.md: LAUNCH_WARM_MS %g" % lim)
    print("%d checks, %d failed, 0 not judged" % (len(cases), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
