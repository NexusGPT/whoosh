"""A refused send the engine tries again, on the test engine (root round 16g, for the reply part's case IP-reply-4.retry-line-time).

Driven through the app's control socket ($WHOOSH_SOCKET_DIR, the phone rig's test copy on the test engine). Each case leaves the welcome, runs
`fixture reset`, opens the inbox's first mail, replies with WORDS and sends; `fixture fail-next quick-send` makes that send a refusal. The send's
outbox id comes from the thread's card row (`iphone-reply.cards`), and the engine's answer is read at `outbox/<id>/send_state`.

  T1 default-refusal-no-retry  no arm: state "failed", next_try_ms none (the refusal of every check before this round, unchanged)
  T2 retry-at-reads-back       `fixture send-retry-at <ms>` answers next_try_ms <ms>; the refused send reads state "retrying", next_try_ms <ms>
  T3 arm-taken-once            the refusal after T2's, with no new arm: state "failed" again
  T4 reset-clears-the-arm      `fixture send-retry-at <ms>`, then `fixture reset`: the next refusal reads "failed"
  T5 bad-time-refused          `fixture send-retry-at soon` is refused with its usage
  T6 no-stale-card-after-reset  after the sends above, `fixture reset`, then the inbox's first mail opened: its thread shows NO card at all (the
                               app's outbox mirror, Spine, is emptied by the phone's test reset; before root round 16p it kept every card)

  python3 checks/iphone/lib/retrysend.py              the driven run; without a socket every case is NOT JUDGED (exit 1)
  python3 checks/iphone/lib/retrysend.py --selftest   a stand-in socket: clean green, each MUTANTS row red on its own case
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402
from lib.phonestart import leave_welcome  # noqa: E402
from lib.pagedrawn import wait_drawn, stack_rows  # noqa: E402

WORDS = "Retry check reply"
REASON = "Connection reset by peer"
ROW0, REPLY, SEND, CARDS = "iphone-inbox.list.row.0", "iphone-thread.reply", "iphone-reply.key.act", "iphone-reply.cards"
CASES = ("T1 default-refusal-no-retry", "T2 retry-at-reads-back", "T3 arm-taken-once", "T4 reset-clears-the-arm", "T5 bad-time-refused",
         "T6 no-stale-card-after-reset")


def wait(fn, secs=5.0, every=0.1):
    end = time.time() + secs
    got = fn()
    while not got and time.time() < end:
        time.sleep(every)
        got = fn()
    return got


def refused_send(ctl, reset=True, from_thread=False):
    """Sends one refused reply (from the inbox's first mail, or from the open thread); the engine's send_state of it as a dict."""
    if not from_thread:
        leave_welcome(ctl)
        if reset:
            ctl.send("fixture", "reset")
        ctl.click(ROW0)
        if not wait_drawn(ctl, "iphone-thread"):   # root round 16j: a pushed screen is drawn a render pass after the words name it
            raise Unreadable("the thread is not drawn after %s; iphone-root.stack %s" % (ROW0, stack_rows(ctl)))
    ctl.click(REPLY)
    if not wait_drawn(ctl, "iphone-reply"):
        raise Unreadable("the reply screen is not drawn after %s; iphone-root.stack %s" % (REPLY, stack_rows(ctl)))
    ctl.type(WORDS)
    ctl.send("fixture", "fail-next", "quick-send", REASON)
    ctl.click(SEND)
    cards = wait(lambda: [c for c in ctl.rows(CARDS) if c.get("id")])
    if not cards:
        raise Unreadable("no card row with an outbox id after the send (%s)" % CARDS)
    # Root round 16n: the newest card the ENGINE knows. The thread's cards come from the app's outbox mirror (Sources/Features/Spine), which keeps the
    # cards of sends made before a `fixture reset` while the engine has dropped those entries and numbers its ids from 1 again: T4 read the last
    # card, a stale `outbox-4` of T3, and the engine answered "no core value" (lead's trial, 19 Nov). A card whose id the engine does not know is skipped.
    seen = []
    for c in reversed(cards):
        try:
            v = ctl.core("outbox/%s/send_state" % c["id"])
        except Unreadable as e:
            if "no core value" in str(e):
                seen.append(c["id"])
                continue
            raise
        return json.loads(v) if isinstance(v, str) else v
    raise Unreadable("no card of this send is known to the engine (cards %s; the engine knows none of them)" % seen)


def cases(ctl):
    """[(id, verdict 'PASS'|'FAIL'|'NOT JUDGED', detail)]"""
    out = []

    def case(cid, fn):
        try:
            ok, detail = fn()
            out.append((cid, "PASS" if ok else "FAIL", detail))
        except Unreadable as e:
            out.append((cid, "FAIL", "the app refused: %s" % e))   # a refused verb or read is the defect here, never "not judged"

    at = int((time.time() + 600) * 1000)

    def plain():
        s = refused_send(ctl)
        return (s.get("state"), s.get("next_try_ms")) == ("failed", None), "state %r, next_try_ms %r" % (s.get("state"), s.get("next_try_ms"))
    case(CASES[0], plain)

    def armed():
        ctl.send("fixture", "reset")
        reply = ctl.send("fixture", "send-retry-at", str(at))
        s = refused_send(ctl, reset=False)
        got = (reply.get("next_try_ms"), s.get("state"), s.get("next_try_ms"))
        return got == (at, "retrying", at), "verb answer, state, next_try_ms: %r (wanted %r)" % (got, (at, "retrying", at))
    case(CASES[1], armed)

    def once():
        ctl.send("fixture", "reset")
        ctl.send("fixture", "send-retry-at", str(at))
        refused_send(ctl, reset=False)
        s = refused_send(ctl, reset=False, from_thread=True)   # a second reply from the same thread: no reset, which would clear the arm itself
        return s.get("state") == "failed" and s.get("next_try_ms") is None, "the second refusal: state %r, next_try_ms %r" % (s.get("state"), s.get("next_try_ms"))
    case(CASES[2], once)

    def reset():
        ctl.send("fixture", "send-retry-at", str(at))
        s = refused_send(ctl)   # `fixture reset` first
        return s.get("state") == "failed" and s.get("next_try_ms") is None, "after the reset: state %r, next_try_ms %r" % (s.get("state"), s.get("next_try_ms"))
    case(CASES[3], reset)

    def bad():
        try:
            ctl.send("fixture", "send-retry-at", "soon")
        except Unreadable as e:
            return "usage: fixture send-retry-at" in str(e), "refused: %s" % e
        return False, "`fixture send-retry-at soon` was taken"
    case(CASES[4], bad)

    def no_stale():
        leave_welcome(ctl)
        ctl.send("fixture", "reset")
        ctl.click(ROW0)
        if not wait_drawn(ctl, "iphone-thread"):
            raise Unreadable("the thread is not drawn after %s; iphone-root.stack %s" % (ROW0, stack_rows(ctl)))
        cards = [c.get("id") for c in ctl.rows(CARDS) if c.get("id")]
        return cards == [], "cards on the thread right after the reset: %r (wanted none)" % (cards,)
    case(CASES[5], no_stale)
    try:
        ctl.send("fixture", "reset")
    except Unreadable:
        pass
    return out


def report(rows):
    for cid, verdict, detail in rows:
        print("%s %s: %s" % (verdict, cid, detail))
    failed = sum(v == "FAIL" for _, v, _ in rows)
    nj = sum(v == "NOT JUDGED" for _, v, _ in rows)
    print("%d checks, %d failed, %d not judged" % (len(rows), failed, nj))
    return 1 if failed or nj else 0


# ------------------------------------------------------------------ the stand-in socket: the test engine as round 16g writes it
class StandIn:
    """The phone on the test engine, as far as these cases read it: FixtureVerbs `send-retry-at`, FixtureCoreSendRetry.markRefusedLocked,
    FixtureCore.sendStateServed. The welcome is done (no step row is served, the leave reads the word)."""

    def __init__(self, mut=None):
        self.mut, self.arm, self.marks, self.fail_next, self.entries = mut, None, {}, None, []
        self.surface, self.typed = "iphone-inbox", ""
        # Root round 16n: the app's outbox mirror (Spine) keeps its cards across `fixture reset`, while the engine drops its entries and numbers
        # its ids from 1 again; a card whose id is already there keeps its place (the stream updates it in place)
        self.mirror, self.next_id = [], 1

    def send(self, verb, *args):
        if verb == "fixture" and args[0] == "reset":
            if self.mut != "reset-keeps-arm":
                self.arm, self.marks = None, {}
            self.fail_next, self.surface, self.typed = None, "iphone-inbox", ""
            self.entries, self.next_id = [], 1
            if self.mut != "mirror-keeps-cards":   # Spine.fixtureReset (root round 16p): the outbox mirror is emptied too
                self.mirror = []
            return {"ok": True}
        if verb == "fixture" and args[0] == "send-retry-at":
            if self.mut == "verb-missing":   # the test engine before this round
                raise Unreadable("fixture ('send-retry-at', ...): no fixture verb send-retry-at")
            if len(args) != 2 or not args[1].isdigit() or int(args[1]) <= 0:
                if self.mut == "bad-time-taken":
                    return {"ok": True}
                raise Unreadable("fixture ('send-retry-at', %r): usage: fixture send-retry-at <ms since 1970>" % (args[1:],))
            self.arm = int(args[1])
            return {"ok": True, "armed": "send-retry-at", "next_try_ms": self.arm}
        if verb == "fixture" and args[0] == "fail-next":
            self.fail_next = " ".join(args[2:])
            return {"ok": True}
        if verb == "core":
            path = args[1]
            oid = path[len("outbox/"):-len("/send_state")]
            if oid not in self.entries:
                raise Unreadable("core ('state', %r): no core value at %s" % (path, path))
            at = self.marks.get(oid)
            if at and self.mut != "state-stays-failed":
                return {"ok": True, "value": {"state": "retrying", "attempts": 1, "next_try_ms": at}}
            return {"ok": True, "value": {"state": "failed", "attempts": 1, "next_try_ms": None}}
        raise Unreadable("%s %s not modelled" % (verb, args))

    def core(self, path):
        return self.send("core", "state", path).get("value")

    def uistate(self):
        return {"surface": self.surface}

    def rows(self, ax):
        if ax == CARDS and self.surface == "iphone-thread" and self.mirror:
            return [{"id": i, "state": "failed"} for i in self.mirror]
        return []

    def click(self, ax):
        if ax == ROW0 and self.surface == "iphone-inbox":
            self.surface = "iphone-thread"
        elif ax == REPLY and self.surface == "iphone-thread":
            self.surface, self.typed = "iphone-reply", ""
        elif ax == SEND and self.surface == "iphone-reply":
            oid = "outbox-%d" % self.next_id
            self.next_id += 1
            self.entries.append(oid)
            if oid not in self.mirror:
                self.mirror.append(oid)
            if self.fail_next is not None:   # markRefusedLocked: the arm marks this entry and is gone
                self.marks[oid] = self.arm
                if self.mut != "arm-kept":
                    self.arm = None
                if self.mut == "every-refusal-retries":
                    self.marks[oid] = self.marks[oid] or 1
            self.fail_next, self.surface = None, "iphone-thread"
        else:
            raise Unreadable("click ('%s',): %s did nothing" % (ax, ax))
        return {"ok": True}

    def type(self, text):
        self.typed += text



MUTANTS = {   # name: the case it must turn red
    "verb-missing": "T2 retry-at-reads-back",            # the engine before this round
    "state-stays-failed": "T2 retry-at-reads-back",       # the arm is stored but send_state never says retrying
    "every-refusal-retries": "T1 default-refusal-no-retry",  # the default changed: a plain refusal reads retrying
    "arm-kept": "T3 arm-taken-once",
    "reset-keeps-arm": "T4 reset-clears-the-arm",
    "bad-time-taken": "T5 bad-time-refused",
    "mirror-keeps-cards": "T6 no-stale-card-after-reset",   # the mirror before round 16p; T4 stays green through its own defence
}


def selftest():
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    clean = cases(StandIn())
    ok("the clean stand-in is green on every case (%s)" % [(c, d) for c, v, d in clean if v != "PASS"], all(v == "PASS" for _, v, _ in clean))
    for mut, case in MUTANTS.items():
        got = {c: v for c, v, _ in cases(StandIn(mut))}
        ok("mutant %s turns %s red (red: %s)" % (mut, case, sorted(c for c, v in got.items() if v != "PASS")), got.get(case) == "FAIL")
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.exit(report([(cid, "NOT JUDGED", str(e)) for cid in CASES]))
    try:
        sys.exit(report(cases(c)))
    finally:
        c.close()
