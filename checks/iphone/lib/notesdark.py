#!/usr/bin/env python3
"""Notes in dark (merge 20's picture run, tree b74bd1cd1: iphone-notes/list/dark showed Mailboxes and iphone-notes/due/dark a black page with only
a glass back circle, while the words said `iphone-notes` both times; the light pictures of the same states were right). A driven check, phone rig.

  N1 notes-after-theme-dark   the appearance switched to dark, then at once: `fixture reset`, iphone-inbox.back, iphone-mailboxes.notes. Notes' page
                              mark (iphone-root.page.iphone-notes) is drawn, the words say `iphone-notes`, and a body control is drawn inside the
                              page (measure iphone-notes.tab.due): a page whose body is not drawn is red here (the black page)
  N2 notes-picture-walk-dark  in dark, the picture list's own walk for iphone-notes/due (checks/phone-shots.d/people.json, lane/riglists): two notes
                              saved from two mails, Back, Mailboxes, Notes, the Reminders due tab; the same three reads
  N3 notes-after-theme-light  N1 with the appearance switched to light: the control (the light pictures were right)
Each line ends with `rows iphone-root.stack` (router path, shown path, the last moves): the moment the words and the drawn page part, the record
says whether a system write was taken, dropped (system-stale, system-echo) or never made. Needs RIG_UDID (the appearance is switched with
`xcrun simctl ui <udid> appearance`, the picture run's own command); without it every case is NOT JUDGED.

  python3 checks/iphone/lib/notesdark.py              the driven run
  python3 checks/iphone/lib/notesdark.py --selftest   a stand-in socket: clean green, each MUTANTS row red on its own case
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "journeys"))
import stackpace as sp  # noqa: E402  (frame, drawn, evidence, APPEARANCE: one reading of a page's mark)
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402
from lib.phonestart import leave_welcome  # noqa: E402

NOTES = "iphone-notes"
BODY = NOTES + ".tab.due"
CASES = ("N1 notes-after-theme-dark", "N2 notes-picture-walk-dark", "N3 notes-after-theme-light")
SHORT = (("click", "iphone-inbox.back"), ("click", "iphone-mailboxes.notes"))
WALK = (("click", "iphone-inbox.list.row.0"), ("click", "iphone-thread.key.field-key"), ("click", "iphone-thread.more.note"),
        ("type", "Check the paper weight with Nina before I confirm."), ("click", "iphone-thread.note.save"), ("click", "iphone-thread.back"),
        ("click", "iphone-inbox.list.row.1"), ("click", "iphone-thread.key.field-key"), ("click", "iphone-thread.more.note"),
        ("type", "Ask Karim about the liquidation preference."), ("click", "iphone-thread.note.save"), ("click", "iphone-thread.back"),
        ("click", "iphone-inbox.back"), ("click", "iphone-mailboxes.notes"), ("click", BODY))


def walk_then_read(ctl, steps, start_mode, mode, udid):
    if start_mode != mode:
        sp.APPEARANCE["set"](udid, mode)
    leave_welcome(ctl)
    ctl.send("fixture", "reset")
    since = int(time.time() * 1000)
    for kind, arg in steps:
        if kind == "click":
            ctl.click(arg)
        else:
            ctl.type(arg)
    end = time.time() + sp.WAIT_S
    f = sp.frame(ctl, NOTES)
    while not sp.drawn(f) and time.time() < end and not getattr(ctl, "instant", False):
        time.sleep(0.1)
        f = sp.frame(ctl, NOTES)
    try:
        body = (ctl.measure(BODY) or {}).get("frame")   # a control of the page's body, not a page mark
    except Unreadable:
        body = None
    words = ctl.uistate().get("surface")
    # a body control has its own size (drawn() is the PAGE's test: full width at x 0); it must have a size and stand inside the page
    inside = bool(body) and body.get("w", 0) > 0 and body.get("h", 0) > 0 and sp.drawn(f) and f["y"] <= body["y"] <= f["y"] + f["h"]
    ok = sp.drawn(f) and words == NOTES and inside
    detail = "mark iphone-root.page.%s %r; body control %s %r inside the page %s; the words say %r; %s" % (
        NOTES, f, BODY, body, inside, words, sp.stack_line(ctl, since))
    return ok, detail if ok else detail + "; " + sp.evidence(ctl)


def cases(ctl, udid):
    if not udid:
        why = "RIG_UDID is not set: the phone's appearance is switched with `xcrun simctl ui <udid> appearance`"
        return [(c, "NOT JUDGED", why) for c in CASES]
    out, start = [], None
    try:
        start = sp.APPEARANCE["get"](udid)
        mode = start
        for cid, steps, want in ((CASES[0], SHORT, "dark"), (CASES[1], WALK, "dark"), (CASES[2], SHORT, "light")):
            try:
                ok, detail = walk_then_read(ctl, steps, mode, want, udid)
                mode = want
                out.append((cid, "PASS" if ok else "FAIL", detail))
            except Unreadable as e:
                out.append((cid, "FAIL", "the app refused: %s" % e))
    except RuntimeError as e:
        done = {c for c, _, _ in out}
        out += [(c, "NOT JUDGED", "the appearance could not be switched: %s" % e) for c in CASES if c not in done]
    finally:
        if start in ("light", "dark"):
            try:
                sp.APPEARANCE["set"](udid, start)
            except RuntimeError as e:
                out.append(("appearance-restored", "FAIL", "the device's appearance was not put back to %s: %s" % (start, e)))
    return out


class StandIn:
    """The router takes each door; the page and its body are drawn unless a broken copy says otherwise in dark."""
    instant = True

    def __init__(self, mut=None):
        self.mut, self.theme, self.routes, self.log = mut, "light", ["inbox"], []

    def send(self, verb, *args):
        if verb == "fixture" and args[0] == "reset":
            self.routes = ["inbox"]
            return {"ok": True}
        raise Unreadable("%s %s not modelled" % (verb, args))

    def type(self, text):
        return {"ok": True}

    def click(self, ax):
        if ax == "iphone-inbox.back":
            self.routes = []
        elif ax == "iphone-mailboxes.notes":
            self.routes = [NOTES]
        elif ax == "iphone-inbox.list.row.0" or ax == "iphone-inbox.list.row.1":
            self.routes = ["inbox", "iphone-thread"]
        elif ax == "iphone-thread.back":
            self.routes = ["inbox"]
        return {"ok": True}

    def _dark_fault(self, what):
        return self.theme == "dark" and self.mut == what and self.routes[-1:] == [NOTES]

    def measure(self, ax):
        top = self.routes[-1] if self.routes else "iphone-mailboxes"
        shown = "iphone-mailboxes" if self._dark_fault("push-never-drawn-in-dark") else ("iphone-inbox" if top == "inbox" else top)
        if ax == "iphone-root.page." + shown:
            return {"frame": {"x": 0.0, "y": 0.0, "w": 402.0, "h": 874.0}}
        if ax == BODY and shown == NOTES and not self._dark_fault("body-not-drawn-in-dark"):
            return {"frame": {"x": 16.0, "y": 120.0, "w": 120.0, "h": 32.0}}
        raise Unreadable("measure ('%s',): no measurement at %s" % (ax, ax))

    def uistate(self):
        top = self.routes[-1] if self.routes else "iphone-mailboxes"
        return {"surface": "iphone-inbox" if top == "inbox" else top}

    def rows(self, ax):
        if ax == "iphone-root.stack":
            return [{"router": list(self.routes), "shown": list(self.routes), "log": list(self.log)}]
        raise Unreadable("rows ('%s',): no rows at %s" % (ax, ax))


MUTANTS = {"body-not-drawn-in-dark": (CASES[0], CASES[1]), "push-never-drawn-in-dark": (CASES[0], CASES[1])}


def report(rows):
    for cid, verdict, detail in rows:
        print("%s %s: %s" % (verdict, cid, detail))
    failed = sum(v == "FAIL" for _, v, _ in rows)
    nj = sum(v == "NOT JUDGED" for _, v, _ in rows)
    print("%d checks, %d failed, %d not judged" % (len(rows), failed, nj))
    return 1 if failed or nj else 0


def selftest():
    n = bad = 0

    def ok(name, cond):
        nonlocal n, bad
        n += 1
        bad += not cond
        print(("PASS " if cond else "FAIL ") + name)

    def run(mut=None, udid="STANDIN"):
        s = StandIn(mut)
        saved, saved_welcome = dict(sp.APPEARANCE), globals()["leave_welcome"]
        sp.APPEARANCE["get"] = lambda u: s.theme
        sp.APPEARANCE["set"] = lambda u, mode: setattr(s, "theme", mode) or mode
        globals()["leave_welcome"] = lambda c: "iphone-inbox"
        try:
            return {c: v for c, v, _ in cases(s, udid)}, s
        finally:
            sp.APPEARANCE.update(saved)
            globals()["leave_welcome"] = saved_welcome
    clean, s = run()
    ok("the clean stand-in is green on every case (%s)" % clean, all(v == "PASS" for v in clean.values()))
    ok("the appearance is put back (%s)" % s.theme, s.theme == "light")
    for mut, want in MUTANTS.items():
        got = run(mut)[0]
        ok("broken copy %s turns %s red, N3 (light) stays green (%s)" % (mut, ", ".join(want), got),
           all(got.get(c) == "FAIL" for c in want) and got.get(CASES[2]) == "PASS")
    ok("without RIG_UDID every case is NOT JUDGED", all(v == "NOT JUDGED" for v in run(udid=None)[0].values()))
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    udid = os.environ.get("RIG_UDID", "").strip() or None
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        sys.exit(report([(cid, "NOT JUDGED", str(e)) for cid in CASES]))
    try:
        sys.exit(report(cases(c, udid)))
    finally:
        c.close()
