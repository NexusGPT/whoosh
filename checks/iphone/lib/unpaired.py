"""A phone that never paired with a Mac, on the test engine (root round 16e; owner rule A205).

Driven through the app's control socket ($WHOOSH_SOCKET_DIR, the phone rig's test copy on the test engine). From a `fixture reset`:

  U1 paired-by-default         the launch state is unchanged: settings_sync/devices ["Mac"], a last sync time, records carried
  U2 none-sets-unpaired        `fixture sync none` answers paired false; devices [], no last sync, no error, 0 records carried
  U3 unpaired-fails-nothing    `fixture sync broken` while unpaired: settings_sync/error stays absent (no Mac, nothing is failing to sync)
  U4 paired-puts-the-mac-back  `fixture sync paired`: devices ["Mac"] and a last sync time again
  U5 reset-puts-the-mac-back   `fixture sync none`, then `fixture reset`: devices ["Mac"] (a check never leaves the next one a phone alone)

  python3 checks/iphone/lib/unpaired.py              the driven run; without a socket every case is NOT JUDGED (exit 1)
  python3 checks/iphone/lib/unpaired.py --selftest   a stand-in socket: clean green, each MUTANTS row red on its own case
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

MAC = "Mac"   # FixtureCore.pairedMacName


def value(ctl, path):
    """A core state value as the socket decodes it (Verbs.swift `core state`); None when the core has no value there, which the verb answers
    with "no core value at <path>" (an absent last sync or error is that, not a failure)."""
    try:
        return ctl.core(path)
    except Unreadable as e:
        if "no core value at" in str(e):
            return None
        raise


def sync(ctl, word):
    return ctl.send("fixture", "sync", word)


def cases(ctl):
    """[(id, verdict 'PASS'|'FAIL'|'NOT JUDGED', detail)]"""
    out = []

    def case(cid, fn):
        try:
            ok, detail = fn()
            out.append((cid, "PASS" if ok else "FAIL", detail))
        except Unreadable as e:
            out.append((cid, "FAIL", "the app refused: %s" % e))   # a refused verb or read is the defect here, never "not judged"

    ctl.send("fixture", "reset")
    case("U1 paired-by-default", lambda: (
        (value(ctl, "settings_sync/devices") == [MAC] and isinstance(value(ctl, "settings_sync/last_sync_ms"), (int, float)), "devices %r, last sync %r" % (
            value(ctl, "settings_sync/devices"), value(ctl, "settings_sync/last_sync_ms")))))

    def none():
        reply = sync(ctl, "none")
        got = (reply.get("paired"), value(ctl, "settings_sync/devices"), value(ctl, "settings_sync/last_sync_ms"),
               value(ctl, "settings_sync/error"), value(ctl, "settings_sync/records_carried"))
        return got == (False, [], None, None, 0), "paired, devices, last sync, error, records carried: %r" % (got,)
    case("U2 none-sets-unpaired", none)

    def broken():
        sync(ctl, "broken")
        e = value(ctl, "settings_sync/error")
        sync(ctl, "ok")
        return e is None, "error while unpaired and broken: %r" % (e,)
    case("U3 unpaired-fails-nothing", broken)

    def paired():
        reply = sync(ctl, "paired")
        got = (reply.get("paired"), value(ctl, "settings_sync/devices"), isinstance(value(ctl, "settings_sync/last_sync_ms"), (int, float)))
        return got == (True, [MAC], True), "paired, devices, a last sync: %r" % (got,)
    case("U4 paired-puts-the-mac-back", paired)

    def reset():
        sync(ctl, "none")
        ctl.send("fixture", "reset")
        d = value(ctl, "settings_sync/devices")
        return d == [MAC], "devices after the reset: %r" % (d,)
    case("U5 reset-puts-the-mac-back", reset)
    try:
        sync(ctl, "paired")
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


# ------------------------------------------------------------------ the stand-in socket: the test engine as round 16e writes it
class StandIn:
    def __init__(self, mut=None):
        self.mut, self.paired, self.broken, self.clock = mut, True, False, 1_000_000

    def send(self, verb, *args):
        if verb == "fixture" and args[0] == "reset":
            if self.mut != "reset-keeps-unpaired":
                self.paired = True
            self.broken = False
            return {"ok": True}
        if verb == "fixture" and args[0] == "sync":
            w = args[1]
            if w in ("none", "paired"):
                if self.mut == "verb-refuses-none":   # the test engine before round 16e: `fixture sync broken|ok` only
                    raise Unreadable("fixture ('sync', '%s'): usage: fixture sync broken|ok" % w)
                if not (self.mut == "paired-ignored" and w == "paired"):
                    self.paired = w == "paired"
            else:
                self.broken = w == "broken"
            return {"ok": True, "paired": self.paired}
        if verb == "core":
            v = self.state(args[1])
            if v is None:   # as Verbs.swift `core state`: a nil value is refused in these words
                raise Unreadable("core ('state', %r): no core value at %s" % (args[1], args[1]))
            return {"ok": True, "value": json.loads(v)}
        raise Unreadable("%s %s not modelled" % (verb, args))

    def state(self, path):
        on = self.paired or self.mut == "devices-ignore-pairing"
        if path == "settings_sync/devices":
            return json.dumps([MAC] if on else [])
        if path == "settings_sync/last_sync_ms":
            return str(self.clock - 120_000) if on else None
        if path == "settings_sync/error":
            return json.dumps("The Mac did not answer.") if self.broken and (self.paired or self.mut == "error-while-unpaired") else None
        if path == "settings_sync/records_carried":
            return "6" if on else "0"
        return None

    def core(self, path):
        return self.send("core", "state", path).get("value")


MUTANTS = {   # name: the case it must turn red
    "verb-refuses-none": "U2 none-sets-unpaired",        # the engine before this round
    "devices-ignore-pairing": "U2 none-sets-unpaired",
    "error-while-unpaired": "U3 unpaired-fails-nothing",
    "paired-ignored": "U4 paired-puts-the-mac-back",
    "reset-keeps-unpaired": "U5 reset-puts-the-mac-back",
}


def selftest():
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    clean = cases(StandIn())
    ok("the clean stand-in is green on every case (%s)" % [c for c, v, _ in clean if v != "PASS"], all(v == "PASS" for _, v, _ in clean))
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
        rows = [(cid, "NOT JUDGED", str(e)) for cid in ("U1 paired-by-default", "U2 none-sets-unpaired", "U3 unpaired-fails-nothing",
                                                        "U4 paired-puts-the-mac-back", "U5 reset-puts-the-mac-back")]
        sys.exit(report(rows))
    try:
        sys.exit(report(cases(c)))
    finally:
        c.close()
