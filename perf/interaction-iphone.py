#!/usr/bin/env python3
"""Performance: every phone act commits under INTERACTION_COMMIT_MS (docs/CONSTANTS.md; docs/TEST-PLAN.md IP-seams-speed-1 to -8).

    WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh <phone .app> -- python3 perf/interaction-iphone.py [--act open,done,...] [--n 100]
    WHOOSH_RIG_HIDDEN=1 RIG_SPACE=466x678 RIG_BAR_EDGE=trailing sh scripts/iphone-rig.sh <phone .app> -- python3 perf/interaction-iphone.py --act arrow
    WHOOSH_RIG_HIDDEN=1 RIG_SPACE=951x669 sh scripts/iphone-rig.sh <phone .app> -- python3 perf/interaction-iphone.py --act space
    python3 perf/interaction-iphone.py --selftest      a stand-in that answers as the app does; each MUTANT must read red

Each act is pressed through the socket, which times it in the app (`measure mac-main.interaction.commit`, InteractionProbe: served on the
phone too); then the act's visible outcome is read, so a press that changed nothing is a FAIL, never a fast pass. Acts (TEST-PLAN rows):
  open       9 -> 23: a row's tap, the mail's subject on screen          judged on the median of the acts, the worst printed (speed-1)
  done       9: the row's short right swipe (Done): the row gone and the capsule shown, every act under (speed-2)
  search     19: each letter of "quote" typed, the result list changes, every letter under (speed-3)
  send       33: Send on a new message: the card leaves, every act under (speed-4)
  back       23 -> 9, every act under (speed-5)          mailboxes   9 -> 16, every act under (speed-5)
  undo       the capsule's Undo: the row back, every act under (speed-6)
  arrow      C2 (closed Duo, RIG_SPACE=466x678): the column's down arrow on an open mail: the next mail, every act under (speed-7)
  space      O1 (RIG_SPACE=951x669): `layout space 466x678` <-> `951x669`: the same mail open after the change (speed-8). The app serves no commit
             time for a space change, so the socket's round trip is read: inside the budget a PASS; over it NOT JUDGED with the number
Prints the build stamp and the machine load first. The one load rule (journeys/lib/loadgate.py, docs/CONSTANTS.md PERF_LOAD_MAX): above it a
timing inside its budget is a PASS whose line names the load, one over it is NOT JUDGED with its number. Last line: `N checks, F failed, J not judged`.
"""
# MUTANTS: mutant | the act it turns red | the broken app (the stand-in's answer)
# MUT slow-open       | open      | a 60 ms wait before the open commits
# MUT open-does-nothing | open    | the row's tap commits fast and opens nothing
# MUT slow-done       | done      | a 60 ms wait on Done (one act of the 100 is enough)
# MUT search-waits    | search    | the list waits on the meaning model: one letter at 80 ms
# MUT send-waits      | send      | Send waits on the outbox write
# MUT slow-back       | back      | a 60 ms wait on the route change
# MUT undo-waits      | undo      | Undo waits on the engine's answer
# MUT slow-arrow      | arrow     | a 60 ms wait on the arrow
# MUT space-rebuilds  | space     | the layout rebuilt from the store on each change (the space change answers after 120 ms)
import importlib.util
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable   # noqa: E402
from lib import loadgate                              # noqa: E402

MSG = "msg-01"
WAIT_S = 3.0
PHONE_ACTS = ["open", "done", "search", "send", "back", "mailboxes", "undo"]
MEDIAN_ACTS = {"open"}
TO = "karen@linea-supply-example.com"   # a fixture address (*-example.*): nothing leaves the Mac, the test engine sends nowhere


def _mem():
    spec = importlib.util.spec_from_file_location("memory_iphone", os.path.join(ROOT, "perf", "memory-iphone.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MEM = _mem()   # constant() (reads A / B rows) and build_stamp(): one copy, in perf/memory-iphone.py


def budget():
    return MEM.constant("INTERACTION_COMMIT_MS")


def wait(pred, secs=None):
    end = time.time() + (WAIT_S if secs is None else secs)
    while True:
        try:
            v = pred()
        except Unreadable:
            v = None
        if v or time.time() > end:
            return v
        time.sleep(0.02)


def surface(c):
    r = c.rows("iphone-frame.state")
    return (r[0] if r else {}).get("surface")


def ids(c):
    return [r.get("id") for r in c.rows("iphone-inbox.list")]


def commit_ms(c):
    return float(c.measure("mac-main.interaction.commit")["ms"])


def to_inbox(c):
    s = surface(c)
    if s == "iphone-thread":
        c.click("iphone-thread.back")
    elif s == "iphone-mailboxes":
        c.click("iphone-mailboxes.all")
    elif s == "iphone-search":
        c.click("iphone-search.key.way-out")
    if not wait(lambda: surface(c) == "iphone-inbox"):
        raise Unreadable("never back on iphone-inbox (on %r)" % surface(c))


def one(c, act, rep):
    """One act: the untimed set-up, the timed press, the outcome. Returns (ms, outcome_ok, what)."""
    if act in ("open", "back", "mailboxes", "done", "undo", "send"):
        to_inbox(c)
    if act == "open":
        c.click("iphone-inbox.list.row.%d" % ids(c).index(MSG))
        ms = commit_ms(c)
        ok = wait(lambda: surface(c) == "iphone-thread" and (c.rows("iphone-thread.subject") or [{}])[0].get("subject"))
        return ms, bool(ok), "the mail's subject on 23"
    if act == "back":
        c.click("iphone-inbox.list.row.%d" % ids(c).index(MSG))
        if not wait(lambda: surface(c) == "iphone-thread"):
            raise Unreadable("the row never opened 23")
        c.click("iphone-thread.back")
        ms = commit_ms(c)
        return ms, bool(wait(lambda: surface(c) == "iphone-inbox")), "9 on top"
    if act == "mailboxes":
        c.click("iphone-inbox.key.way-out")
        ms = commit_ms(c)
        return ms, bool(wait(lambda: surface(c) == "iphone-mailboxes")), "16 on top"
    if act in ("done", "undo"):
        first = ids(c)[0]
        c.click("iphone-inbox.list.row.0.swipe.right-short")
        if act == "done":
            ms = commit_ms(c)
            ok = wait(lambda: first not in ids(c) and c.rows("iphone-inbox.undo"))
            c.click("iphone-frame.undo")   # untimed: the list never empties
            wait(lambda: first in ids(c))
            return ms, bool(ok), "the row gone and the capsule shown"
        if not wait(lambda: first not in ids(c)):
            raise Unreadable("Done never took the row away")
        c.click("iphone-frame.undo")
        ms = commit_ms(c)
        return ms, bool(wait(lambda: first in ids(c))), "the row back"
    if act == "send":
        c.click("iphone-inbox.key.field-key")
        if not wait(lambda: surface(c) == "iphone-composer"):
            raise Unreadable("Compose never opened 33")
        c.click("iphone-composer.to")
        c.type(TO)
        c.click("iphone-composer.subject")
        c.type("Seams speed %d" % rep)
        c.click("iphone-composer.send")
        ms = commit_ms(c)
        return ms, bool(wait(lambda: surface(c) != "iphone-composer")), "the card gone (the send goes on behind)"
    if act == "arrow":
        if surface(c) != "iphone-thread":
            to_inbox(c)
            c.click("iphone-inbox.list.row.0")
            wait(lambda: surface(c) == "iphone-thread")
        before = (c.rows("iphone-thread.open") or [{}])[0].get("message")
        c.click("iphone-thread.key.wheel.down")
        ms = commit_ms(c)
        return ms, bool(wait(lambda: (c.rows("iphone-thread.open") or [{}])[0].get("message") not in (None, before))), "the next mail"
    if act == "space":
        if (c.rows("iphone-thread.open") or [{}])[0].get("message") != MSG:
            to_inbox(c)
            c.click("iphone-inbox.list.row.%d" % ids(c).index(MSG))
            if not wait(lambda: (c.rows("iphone-thread.open") or [{}])[0].get("message") == MSG):
                raise Unreadable("%s never opened" % MSG)
        target = "466x678" if rep % 2 == 0 else "951x669"
        w, h = (float(x) for x in target.split("x"))
        t0 = time.time()
        c.send("layout", "space", target)
        ok = wait(lambda: (lambda f: f.get("space_w") == w and f.get("space_h") == h)((c.rows("iphone-frame.state") or [{}])[0]))
        ms = (time.time() - t0) * 1000
        same = (c.rows("iphone-thread.open") or [{}])[0].get("message") == MSG
        return ms, bool(ok) and same, "the space %s with %s still open (round trip, an upper bound)" % (target, MSG)
    raise ValueError("no act %s" % act)


def run_act(c, act, n):
    """[(cell, verdict, detail)] of one act over n presses (search: n letters)."""
    lim = budget()
    times, bad = [], []
    if act == "search":
        to_inbox(c)
        word = "quote"
        while len(times) < n:
            c.click("iphone-search.open")
            if not wait(lambda: surface(c) == "iphone-search"):
                return [("speed.search", "NOT JUDGED", "search never opened (on %r)" % surface(c))]
            for ch in word:
                before = [r.get("id") for r in c.rows("iphone-search.results")]
                c.type(ch)
                ms = commit_ms(c)
                changed = wait(lambda: [r.get("id") for r in c.rows("iphone-search.results")] != before)
                times.append(ms)
                if not changed:
                    bad.append("letter %r: the list did not change" % ch)
                if len(times) >= n:
                    break
            to_inbox(c)
    else:
        for rep in range(n):
            ms, ok, what = one(c, act, rep)
            times.append(ms)
            if not ok:
                bad.append("act %d: %s not seen" % (rep + 1, what))
    if bad:
        return [("speed.%s" % act, "FAIL", "%d of %d acts had no outcome: %s" % (len(bad), len(times), "; ".join(bad[:3])))]
    med, worst = statistics.median(times), max(times)
    judged = med if act in MEDIAN_ACTS else worst
    rule = "median" if act in MEDIAN_ACTS else "worst"
    over = loadgate.gate(judged >= lim)
    detail = "%d acts, median %.1f ms, worst %.1f ms (act %d), judged on the %s, budget %g ms%s" % (
        len(times), med, worst, times.index(worst) + 1, rule, lim, loadgate.note())
    if act == "space" and judged >= lim:
        return [("speed.space", "NOT JUDGED", detail + ": a socket round trip over the budget proves no slow commit (the app serves none for a space change)")]
    if over is None:
        return [("speed.%s" % act, "NOT JUDGED", "%s %s" % (loadgate.LOAD_MARK, detail))]
    return [("speed.%s" % act, "FAIL" if over else "PASS", detail)]


def header(c):
    print("build: %s" % MEM.build_stamp(c))
    print("machine load: %.2f (one-minute average; PERF_LOAD_MAX %s)" % (loadgate.load_now(), loadgate.load_limit()))


def report(res):
    for cid, v, d in res:
        print("%-18s %-10s %s" % (cid, v, d))
    f = sum(1 for r in res if r[1] == "FAIL")
    j = sum(1 for r in res if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(res), f, j))
    return 1 if (f or j or not res) else 0


def parse(argv):
    acts, n = PHONE_ACTS, 100
    if "--act" in argv:
        acts = argv[argv.index("--act") + 1].split(",")
    if "--n" in argv:
        n = int(argv[argv.index("--n") + 1])
    return acts, n


def drive(c, acts, n):
    out = []
    for act in acts:
        try:
            out += run_act(c, act, min(n, 20) if act == "send" else n)
        except (Unreadable, ValueError, KeyError, IndexError, TypeError) as e:
            out.append(("speed.%s" % act, "NOT JUDGED", "a read or an act failed: %s" % str(e)[:200]))
    return out


def main(argv):
    if "--selftest" in argv:
        return selftest()
    acts, n = parse(argv)
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        header(None)
        return report([("speed.%s" % a, "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (%s)" % e) for a in acts])
    try:
        header(c)
        from lib.phonestart import leave_welcome
        leave_welcome(c)
        return report(drive(c, acts, n))
    finally:
        c.close()


# ---- the stand-in -------------------------------------------------------------------------------------------------------------------------

class Stand:
    """Answers as the phone app does, from a tiny list; `mut` names the broken copy."""

    def __init__(self, mut=""):
        self.mut, self.surface, self.mail = mut, "iphone-inbox", ["msg-00", MSG, "msg-02", "msg-03"]
        self.gone, self.ms, self.open, self.results, self.space, self.n = None, 0.0, None, [], (402.0, 874.0), 0

    def rows(self, ax):
        if ax == "iphone-frame.state":
            return [{"surface": self.surface, "space_w": self.space[0], "space_h": self.space[1]}]
        if ax == "iphone-inbox.list":
            return [{"id": i} for i in self.mail]
        if ax == "iphone-inbox.undo":
            return [{"verb": "Marked done"}] if self.gone else []
        if ax == "iphone-thread.subject":
            return [{"subject": "Quote"}] if self.surface == "iphone-thread" else []
        if ax == "iphone-thread.open":
            return [{"message": self.open}] if self.open else []
        if ax == "iphone-search.results":
            return [{"id": x} for x in self.results]
        return []

    def _ms(self, slow, mut, every=True):
        self.n += 1
        self.ms = 60.0 if (self.mut == mut and (every or self.n == 7)) else slow

    def click(self, ax):
        m = self.mut
        if ax.startswith("iphone-inbox.list.row.") and ax.endswith(".swipe.right-short"):
            self.gone = (0, self.mail.pop(0))
            self._ms(4.0, "slow-done", every=False)
        elif ax.startswith("iphone-inbox.list.row."):
            self._ms(5.0, "slow-open")
            if m != "open-does-nothing":
                self.surface, self.open = "iphone-thread", self.mail[int(ax.rsplit(".", 1)[1])]
        elif ax == "iphone-frame.undo":
            self.mail.insert(*self.gone)
            self.gone = None
            self.ms = 90.0 if m == "undo-waits" else 4.0
        elif ax in ("iphone-thread.back", "iphone-mailboxes.all", "iphone-search.key.way-out"):
            self._ms(3.0, "slow-back")
            self.surface, self.open = "iphone-inbox", None
        elif ax == "iphone-inbox.key.way-out":
            self.surface, self.ms = "iphone-mailboxes", 4.0
        elif ax == "iphone-search.open":
            self.surface, self.results, self.ms = "iphone-search", [], 3.0
        elif ax == "iphone-inbox.key.field-key":
            self.surface = "iphone-composer"
        elif ax == "iphone-composer.send":
            self.surface, self.ms = "iphone-inbox", (70.0 if m == "send-waits" else 6.0)
        elif ax == "iphone-thread.key.wheel.down":
            i = self.mail.index(self.open) if self.open in self.mail else 0
            self.open = self.mail[(i + 1) % len(self.mail)]
            self._ms(5.0, "slow-arrow")
        elif ax in ("iphone-composer.to", "iphone-composer.subject"):
            pass
        else:
            raise Unreadable("click %s: no such control" % ax)
        return {"ok": True}

    def type(self, text):
        if self.surface == "iphone-search":
            self.results = self.results + ["r%d" % len(self.results)]
            self.n += 1
            self.ms = 80.0 if (self.mut == "search-waits" and self.n == 3) else 2.0
        return {"ok": True}

    def measure(self, ax):
        return {"ms": self.ms}

    def send(self, verb, *args):
        if verb == "layout":
            if self.mut == "space-rebuilds":
                time.sleep(0.12)
            w, h = args[1].split("x")
            self.space = (float(w), float(h))
            return {"ok": True}
        raise Unreadable("no verb %s" % verb)


ACTS_ALL = PHONE_ACTS + ["arrow", "space"]


def selftest():
    global WAIT_S
    WAIT_S = 0.2
    saved = loadgate.load_now
    bad, n = 0, 0
    lim = budget()
    try:
        loadgate.load_now = lambda: 1.0
        res = drive(Stand(), ACTS_ALL, 10)
        green = all(v == "PASS" for _c, v, _d in res)
        n += 1
        bad += 0 if green else 1
        print("stand-in, calm machine: %s" % ("every act PASS" if green else "NOT GREEN: %s" % [r for r in res if r[1] != "PASS"]))
        print("| mutant | act | seen red |")
        print("|---|---|---|")
        for line in open(os.path.abspath(__file__), encoding="utf-8").read().splitlines():
            if not line.startswith("# MUT "):
                continue
            mut, act = [x.strip() for x in line[6:].split("|")[:2]]
            r = drive(Stand(mut), [act], 10)[0]
            want = "NOT JUDGED" if act == "space" else "FAIL"   # space: an upper bound over the budget proves nothing
            ok = r[1] == want
            n += 1
            bad += 0 if ok else 1
            print("| %s | %s | %s |" % (mut, act, ("%s: %s" % (r[1], r[2][:110])) if ok else "NOT RED: %s %s" % (r[1], r[2][:110])))
        hi = (loadgate.load_limit() or 12) + 4.0
        loadgate.load_now = lambda: hi
        r_over = drive(Stand("slow-open"), ["open"], 10)[0]
        r_in = drive(Stand(), ["open"], 10)[0]
        for name, got, want in (("busy machine, over the budget", r_over[1], "NOT JUDGED"), ("busy machine, inside the budget", r_in[1], "PASS")):
            ok = got == want
            n += 1
            bad += 0 if ok else 1
            print("load rule, %s: %s (want %s)%s" % (name, got, want, "" if ok else "  WRONG"))
    finally:
        loadgate.load_now = saved
    print("budget read from docs/CONSTANTS.md: INTERACTION_COMMIT_MS %g" % lim)
    print("%d checks, %d failed, 0 not judged" % (n, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
