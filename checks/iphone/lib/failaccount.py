"""`fixture fail-account <id>`: the test engine makes a healthy account fail (root round 16o), the direction of `fixture reauth` reversed.

SOURCE half (no app): the code says it.
  A1 verb-routes            FixtureVerbs.swift routes `fail-account <id>` to `f.failAccount(accountId: a[1])`, refuses an unknown id
  A2 sets-the-failing-one   FixtureCoreFailAccount.swift sets `failingAccountId = accountId`, the one field every failing read uses
  A3 announces-the-change   it delivers `CoreEvent.syncStateChanged` to the `.syncStatus` sinks, as `reauth` does
  A4 reset-puts-it-back     FixtureReset.swift sets `failingAccountId = "acc-18"` again
DRIVEN half (the phone or Mac test copy, $WHOOSH_SOCKET_DIR), from a `fixture reset`:
  F1 healthy-then-failing   `sync_state/acc-01/healthy` reads true, then `fixture fail-account acc-01`: false, status "needs you to sign in again"
  F2 one-failing-at-a-time  acc-18 (failing at start-up) reads healthy after F1
  F3 reauth-reverses-it     `fixture reauth acc-01`: acc-01 healthy again
  F4 reset-puts-it-back     `fixture fail-account acc-01`, `fixture reset`: acc-01 healthy, acc-18 failing
  F5 unknown-id-refused     `fixture fail-account acc-99` is refused in words

  python3 checks/iphone/lib/failaccount.py              both halves; without a socket the driven cases are NOT JUDGED (exit 1)
  python3 checks/iphone/lib/failaccount.py --selftest   the source half on broken copies and the driven half on a stand-in, each red on its mutant
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

VERBS = "Sources/ControlSocket/FixtureVerbs.swift"
FAIL = "Sources/CoreBridge/FixtureCoreFailAccount.swift"
RESET = "Sources/CoreBridge/FixtureReset.swift"
WORDS = "needs you to sign in again"
DRIVEN = ("F1 healthy-then-failing", "F2 one-failing-at-a-time", "F3 reauth-reverses-it", "F4 reset-puts-it-back", "F5 unknown-id-refused")


def read(root, rel):
    try:
        return "\n".join(re.sub(r"//.*$", "", l) for l in open(os.path.join(root, rel), encoding="utf-8").read().splitlines())
    except OSError:
        return ""


def source_cases(root):
    v, f, r = read(root, VERBS), read(root, FAIL), read(root, RESET)
    out = []
    route = re.search(r'case \("fail-account", 2\):[^\n]*\n\s*guard f\.failAccount\(accountId: a\[1\]\) else \{ throw ControlFailure', v)
    out.append(("A1 verb-routes", bool(route), "the case of `fail-account` calls f.failAccount and refuses in words: %s" % bool(route)))
    out.append(("A2 sets-the-failing-one", "failingAccountId = accountId" in f, "failingAccountId = accountId in %s: %s" % (FAIL, "failingAccountId = accountId" in f)))
    sends = "CoreEvent.syncStateChanged" in f and "$0.0 == .syncStatus" in f
    out.append(("A3 announces-the-change", sends, "syncStateChanged to the .syncStatus sinks: %s" % sends))
    back = 'failingAccountId = "acc-18"' in r
    out.append(("A4 reset-puts-it-back", back, 'failingAccountId = "acc-18" in %s: %s' % (RESET, back)))
    return [(c, "PASS" if ok else "FAIL", d) for c, ok, d in out]


def healthy(ctl, acc):
    return ctl.core("sync_state/%s/healthy" % acc)


def driven_cases(ctl):
    out = []

    def case(cid, fn):
        try:
            ok, detail = fn()
            out.append((cid, "PASS" if ok else "FAIL", detail))
        except Unreadable as e:
            out.append((cid, "FAIL", "the app refused: %s" % e))
    ctl.send("fixture", "reset")

    def f1():
        before = healthy(ctl, "acc-01")
        ctl.send("fixture", "fail-account", "acc-01")
        got = (before, healthy(ctl, "acc-01"), ctl.core("sync_state/acc-01/status"))
        return got == (True, False, WORDS), "acc-01 healthy before, after, status: %r" % (got,)
    case(DRIVEN[0], f1)
    case(DRIVEN[1], lambda: (healthy(ctl, "acc-18") is True, "acc-18 healthy after acc-01 failed: %r" % healthy(ctl, "acc-18")))

    def f3():
        ctl.send("fixture", "reauth", "acc-01")
        return healthy(ctl, "acc-01") is True, "acc-01 healthy after reauth: %r" % healthy(ctl, "acc-01")
    case(DRIVEN[2], f3)

    def f4():
        ctl.send("fixture", "fail-account", "acc-01")
        ctl.send("fixture", "reset")
        got = (healthy(ctl, "acc-01"), healthy(ctl, "acc-18"))
        return got == (True, False), "after the reset acc-01, acc-18 healthy: %r" % (got,)
    case(DRIVEN[3], f4)

    def f5():
        try:
            ctl.send("fixture", "fail-account", "acc-99")
        except Unreadable as e:
            return "no account acc-99" in str(e), "refused: %s" % e
        return False, "`fixture fail-account acc-99` was taken"
    case(DRIVEN[4], f5)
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


# ------------------------------------------------------------------ the stand-in: the test engine as round 16o writes it
class StandIn:
    def __init__(self, mut=None):
        self.mut, self.failing = mut, "acc-18"
        self.accounts = ["acc-%02d" % i for i in range(1, 31)]

    def send(self, verb, *args):
        if verb == "fixture" and args[0] == "reset":
            if self.mut != "reset-keeps-it":
                self.failing = "acc-18"
            return {"ok": True}
        if verb == "fixture" and args[0] == "fail-account":
            if self.mut == "verb-missing":   # the test engine before this round
                raise Unreadable("fixture ('fail-account', ...): unknown fixture verb fail-account")
            if args[1] not in self.accounts:
                if self.mut == "unknown-taken":
                    return {"ok": True}
                raise Unreadable("fixture ('fail-account', %r): no account %s in the test engine" % (args[1], args[1]))
            if self.mut != "verb-does-nothing":
                self.failing = args[1]
                if self.mut == "two-failing":
                    self.also = "acc-18"
            return {"ok": True, "failing": args[1]}
        if verb == "fixture" and args[0] == "reauth":
            if args[1] != self.failing:
                raise Unreadable("%s is not the failing account" % args[1])
            self.failing = None
            return {"ok": True}
        if verb == "core":
            acc, field = args[1].split("/")[1:3]
            bad = acc == self.failing or (acc == getattr(self, "also", None))
            return {"ok": True, "value": (not bad) if field == "healthy" else (WORDS if bad else "synced")}
        raise Unreadable("%s %s not modelled" % (verb, args))

    def core(self, path):
        return self.send("core", "state", path).get("value")


MUTANTS = {"verb-missing": "F1 healthy-then-failing", "verb-does-nothing": "F1 healthy-then-failing", "two-failing": "F2 one-failing-at-a-time",
           "reset-keeps-it": "F4 reset-puts-it-back", "unknown-taken": "F5 unknown-id-refused"}
SOURCE_MUTANTS = {   # label: (file, text, replacement, the case it must turn red)
    "route-gone": (VERBS, 'case ("fail-account", 2):', 'case ("fail-account-x", 2):', "A1 verb-routes"),
    "field-not-set": (FAIL, "failingAccountId = accountId", "_ = accountId", "A2 sets-the-failing-one"),
    "no-event": (FAIL, "CoreEvent.syncStateChanged", "CoreEvent.countsChanged", "A3 announces-the-change"),
    "reset-forgets": (RESET, 'failingAccountId = "acc-18"', "failingAccountId = nil", "A4 reset-puts-it-back"),
}


def selftest():
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    src = source_cases(ROOT)
    ok("the source half is green on this copy (%s)" % [c for c, v, _ in src if v != "PASS"], all(v == "PASS" for _, v, _ in src))
    for mut, (rel, old, new, cid) in SOURCE_MUTANTS.items():
        d = tempfile.mkdtemp(prefix="failaccount-")
        try:
            for p in (VERBS, FAIL, RESET):
                os.makedirs(os.path.join(d, os.path.dirname(p)), exist_ok=True)
                shutil.copy(os.path.join(ROOT, p), os.path.join(d, p))
            t = open(os.path.join(d, rel), encoding="utf-8").read()
            assert old in t, "selftest bug: %r not in %s" % (old, rel)
            open(os.path.join(d, rel), "w", encoding="utf-8").write(t.replace(old, new, 1))
            got = {c: v for c, v, _ in source_cases(d)}
        finally:
            shutil.rmtree(d)
        ok("broken copy %s turns %s red" % (mut, cid), got.get(cid) == "FAIL")
    clean = driven_cases(StandIn())
    ok("the driven half is green on the stand-in (%s)" % [(c, d) for c, v, d in clean if v != "PASS"], all(v == "PASS" for _, v, _ in clean))
    for mut, cid in MUTANTS.items():
        got = {c: v for c, v, _ in driven_cases(StandIn(mut))}
        ok("stand-in mutant %s turns %s red" % (mut, cid), got.get(cid) == "FAIL")
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    rows = source_cases(ROOT)
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.exit(report(rows + [(cid, "NOT JUDGED", str(e)) for cid in DRIVEN]))
    try:
        sys.exit(report(rows + driven_cases(c)))
    finally:
        c.close()
