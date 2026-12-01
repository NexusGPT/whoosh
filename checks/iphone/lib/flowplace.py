"""The flow example's test rows stand BELOW drawing 9's sample (grant 30, lead 20 Nov: the first screen a person sees was filled with them).

SOURCE half (no app): the code says it.
  F1 appended-not-on-top    FixtureFlow.seedFlowMessagesLocked appends each row to `messages` and `order` (never an insert at 0) and dates it
                            before the sample's oldest mail, one minute apart (`oldest - placed * 60_000`), never at the launch's clock
  F2 helper-says-the-order  journeys/lib/fixture.py serves ROWS as the pinned mails, the sample, then the rejected flow rows (one definition)
DRIVEN half (the phone test copy, $WHOOSH_SOCKET_DIR), from a `fixture reset`:
  E1 sample-first           `rows iphone-inbox.list`: the first unpinned row is the file's first unpinned message, and no flow row stands
                            above a sample row

  python3 checks/iphone/lib/flowplace.py              both halves; without a socket the driven case is NOT JUDGED (exit 1)
  python3 checks/iphone/lib/flowplace.py --selftest   the source half on broken copies and the driven half on a stand-in, each red on its mutant
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

FLOW = "Sources/CoreBridge/FixtureFlow.swift"
HELPER = "journeys/lib/fixture.py"
FILE = "docs/design/fixtures/mac-main-sample.json"
LIST = "iphone-inbox.list"


def read(root, rel, comment="//"):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return "\n".join(l.split(comment)[0] for l in f.read().splitlines())


def seed_body(text):
    i = text.find("func seedFlowMessagesLocked() {")
    j = text.find("\n    }\n", i)
    return text[i:j] if i >= 0 and j > i else ""


def source_cases(root):
    body = seed_body(read(root, FLOW))
    appended = ("messages.append(m); order.append(r.id)" in body and not re.search(r"\.insert\([^)]*at: 0\)", body)
                and "let oldest = receivedAt.values.min() ?? clock.nowMs()" in body
                and "receivedAt[r.id] = oldest - placed * 60_000" in body and "receivedAt[r.id] = clock.nowMs()" not in body)
    helper = re.search(r"(?m)^ROWS = _PINNED \+ _UNPINNED \+ FLOW_PRIMARY\s*$", read(root, HELPER, "#")) is not None
    return [("F1 appended-not-on-top", "PASS" if appended else "FAIL",
             "the seeding appends each flow row and dates it before the sample's oldest mail: %s" % appended),
            ("F2 helper-says-the-order", "PASS" if helper else "FAIL",
             "journeys/lib/fixture.py: ROWS = the pinned mails, the sample, then the rejected flow rows: %s" % helper)]


def sample_ids(root=ROOT):
    with open(os.path.join(root, FILE), encoding="utf-8") as f:
        fx = json.load(f)
    flow = [r["id"] for r in fx.get("flow_example", [])]
    unpinned = [m["id"] for m in fx["messages"] if not m.get("pinned")]
    return unpinned, set(flow)


def driven_cases(ctl, root=ROOT):
    unpinned, flow = sample_ids(root)
    ctl.send("fixture", "reset")
    rows = ctl.rows(LIST)
    if not rows:
        return [("E1 sample-first", "NOT JUDGED", "rows %s is empty after a reset" % LIST)]
    ids = [r.get("id") for r in rows]
    first = next((r.get("id") for r in rows if not r.get("pinned")), None)
    last_sample = max((i for i, x in enumerate(ids) if x not in flow), default=-1)
    early = [x for x in ids[:last_sample] if x in flow]
    ok = first == unpinned[0] and not early
    return [("E1 sample-first", "PASS" if ok else "FAIL",
             "first unpinned row %r (wanted %r); flow rows above a sample row: %s" % (first, unpinned[0], early[:4] or "none"))]


def report(rows):
    for cid, verdict, detail in rows:
        print("%s %s: %s" % (verdict, cid, detail))
    failed = sum(v == "FAIL" for _, v, _ in rows)
    nj = sum(v == "NOT JUDGED" for _, v, _ in rows)
    print("%d checks, %d failed, %d not judged" % (len(rows), failed, nj))
    return 1 if failed or nj else 0


class StandIn:
    """The inbox list as the seeding orders it; `flow-on-top` is the old seeding (each flow row inserted at the front)."""

    def __init__(self, mut=None):
        self.mut = mut
        with open(os.path.join(ROOT, FILE), encoding="utf-8") as f:
            self.fx = json.load(f)

    def send(self, verb, *args):
        if (verb, args) == ("fixture", ("reset",)):
            return {}
        raise Unreadable("not modelled: %s %s" % (verb, args))

    def rows(self, ax):
        if ax != LIST:
            raise Unreadable("no rows at %s" % ax)
        msgs = [{"id": m["id"], "pinned": bool(m.get("pinned"))} for m in self.fx["messages"]]
        flow = [{"id": r["id"], "pinned": False} for r in self.fx.get("flow_example", []) if r["step"] == "rejected"]
        order = flow[::-1] + msgs if self.mut == "flow-on-top" else msgs + flow
        if self.mut == "one-flow-row-in-the-sample":
            order = msgs[:3] + flow[:1] + msgs[3:] + flow[1:]
        return sorted(order, key=lambda r: not r["pinned"])   # the pinned rows first, every other row keeping its place


MUTANTS = {"flow-on-top": "E1 sample-first", "one-flow-row-in-the-sample": "E1 sample-first"}
SOURCE_MUTANTS = {
    "inserted-at-the-front": (FLOW, "messages.append(m); order.append(r.id)", "messages.insert(m, at: 0); order.insert(r.id, at: 0)",
                              "F1 appended-not-on-top"),
    "timed-at-launch": (FLOW, "receivedAt[r.id] = oldest - placed * 60_000", "receivedAt[r.id] = clock.nowMs()", "F1 appended-not-on-top"),
    "helper-old-order": (HELPER, "ROWS = _PINNED + _UNPINNED + FLOW_PRIMARY", "ROWS = _PINNED + FLOW_PRIMARY[::-1] + _UNPINNED", "F2 helper-says-the-order"),
}


def selftest():
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    src = source_cases(ROOT)
    ok("the source half is green on this tree (%s)" % [d for _, v, d in src if v != "PASS"], all(v == "PASS" for _, v, _ in src))
    for mut, (rel, old, new, cid) in SOURCE_MUTANTS.items():
        d = tempfile.mkdtemp(prefix="flowplace-")
        try:
            for r in (FLOW, HELPER):
                os.makedirs(os.path.dirname(os.path.join(d, r)), exist_ok=True)
                shutil.copy(os.path.join(ROOT, r), os.path.join(d, r))
            p = os.path.join(d, rel)
            text = open(p, encoding="utf-8").read()
            assert old in text, "selftest bug: %s: its text moved" % mut
            open(p, "w", encoding="utf-8").write(text.replace(old, new, 1))
            got = {c: v for c, v, _ in source_cases(d)}
        finally:
            shutil.rmtree(d)
        ok("broken copy %s turns %s red" % (mut, cid), got.get(cid) == "FAIL")
    clean = driven_cases(StandIn())
    ok("the stand-in is green on the driven case (%s)" % [(c, d) for c, v, d in clean if v != "PASS"], all(v == "PASS" for _, v, _ in clean))
    for mut, cid in MUTANTS.items():
        got = {c: v for c, v, _ in driven_cases(StandIn(mut))}
        ok("stand-in broken copy %s turns %s red" % (mut, cid), got.get(cid) == "FAIL")
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    rows = source_cases(ROOT)
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.exit(report(rows + [("E1 sample-first", "NOT JUDGED", str(e))]))
    try:
        sys.exit(report(rows + driven_cases(c)))
    finally:
        c.close()
