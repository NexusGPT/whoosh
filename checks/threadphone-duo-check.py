#!/usr/bin/env python3
"""The open mail on the OPENED iPhone Duo (drawing docs/design/boards/iphone-duo-s1 O1 and O2; the owner's picture of 20 Nov 16:47:
"the margin are not respected and don't properly place on the screen of duo").

Drives the RUNNING iPhone app over its control socket ($WHOOSH_SOCKET_DIR) through journeys/lib, in the opened space with the side column:
WHOOSH_RIG_HIDDEN=1 RIG_SPACE=951x669 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/threadphone-duo-check.py
In another arrangement every case is NOT JUDGED with the space it read (a phone run proves nothing here).
Reads `rows iphone-frame.state` (the arrangement, where the keys stand, the app's origin and scale on the screen), `rows iphone-thread.subject`
(the title's measured top and its size) and `uistate`. Prints the MUTANTS table then 'N checks, F failed, U not judged'; exit 1 when F > 0 or U > 0.
--selftest runs the drive on a stand-in of the app once per declared mutant and once per deleted act: every case must be seen red on its own.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.harness import run_journey, Journey, declared_mutants              # noqa: E402
from lib.ctl import Unreadable                                              # noqa: E402

ID = "threadphone-duo"
TITLE = "The open mail on the opened Duo: its title clear of the screen's corner"
TARGET = "LOCAL"
VISIBLE_OUTCOME = "beside the column the open mail's title starts where O1 and O2 draw it, clear of the screen's rounded corner"

FRAME = "iphone-frame.state"
SUBJECT = "iphone-thread.subject"
TWO_PANES = "two-panes"
THREAD, REPLY = "iphone-thread", "iphone-reply"
# O1/O2 (iphone-duo-s1 duo.css:15 `.mailm .subj{padding-top:22px}`, :57 `.dsubj1{padding:22px …}`): the title's line starts 26.5 pt under the
# screen's top (the owner's 16:47 pair, lead-tools/audit/owner-1647). The owner's build drew it at 11, inside the corner's curve.
TITLE_TOP_DRAWN = 26.5
TITLE_TOP_SLACK = 6.0
# (the compact head of O2's `mailLeft` and its numbers are gone: the owner, 21 Nov 02:27, wants the whole thread beside the reply)
# above the keyboard (the owner's picture had it at 320, under the keys). duo.css:57 `.dsubj1` 700 17px.
WAIT_S = 4.0

LAUNCH = {}


class Seen:
    """A verdict with the facts it was read from (equal to True or False by its verdict alone): a FAIL line prints the numbers."""

    def __init__(self, ok, facts):
        self.ok, self.facts = bool(ok), facts

    def __eq__(self, other):
        return self.ok == (other.ok if isinstance(other, Seen) else other)

    def __hash__(self):
        return hash(self.ok)

    def __repr__(self):
        return "%r %r" % (self.ok, self.facts)


REACHED = {}


def reply_reached(step):
    """The cases after the field's tap judge the reply's state: when the reply never opened, they are NOT JUDGED with what stood instead
    (the 20:38 run judged three of them FAIL on a state never reached). The frame's surface word and keys say whose keys the column drew."""
    if REACHED.get("reply"):
        return
    f = step.ctl.rows(FRAME)[0]
    raise Unreadable("not judged: the reply never opened beside the mail (overlay %r; the frame's surface %r, its keys %r)"
                     % (step.ctl.uistate().get("overlay"), f.get("surface"), f.get("keys")))


def launched_wide(step):
    """Every case needs a run launched in two panes with the keys in the column; else NOT JUDGED with what the frame said."""
    if not LAUNCH:
        f = step.ctl.rows(FRAME)[0]
        LAUNCH.update(arrangement=f.get("arrangement"), mode=f.get("mode"), space="%sx%s" % (f.get("space_w"), f.get("space_h")))
    if LAUNCH.get("arrangement") != TWO_PANES:
        raise Unreadable("not judged: the run was launched in %r (%s); this check runs with RIG_SPACE=951x669"
                         % (LAUNCH.get("arrangement"), LAUNCH.get("space")))


def subject(step):
    launched_wide(step)
    rows = step.ctl.rows(SUBJECT)
    if not rows:
        raise Unreadable("rows %s: no open mail" % SUBJECT)
    return rows[0]


def in_app_points(step, y):
    """A global y on the screen, in the app's own points from its top (the rig lays the space at an origin and a scale)."""
    f = step.ctl.rows(FRAME)[0]
    scale = float(f.get("scale") or 1.0) or 1.0
    return (float(y) - float(f.get("origin_y") or 0.0)) / scale


def waited(step, read, want, ceiling=WAIT_S):
    import time
    end, last = time.time() + ceiling, None
    while True:
        last = read()
        if last == want or time.time() >= end:
            return last
        time.sleep(0.15)


MESSAGES = "iphone-thread.messages"


def every_message_reachable(step):
    """Every message of the thread has its row beside the reply: the earlier ones as rows (folded or open), the last one open; the form is the
    whole thread ("beside-reply"), never one message alone."""
    ms, form = step.ctl.rows(MESSAGES), subject(step).get("form")
    return Seen(len(ms) >= 2 and form == "beside-reply" and all(x.get("ax", "").startswith(MESSAGES) for x in ms),
                {"rows": len(ms), "form": form, "folded": [x.get("folded") for x in ms]})


def no_frame(what):
    raise Unreadable("not judged: no frame served for %s (the app serves top/height on its message rows and viewport_* on the subject row)" % what)


def opened_row_in_view(step):
    """The row a tap opened stands inside the page's visible box (its top, and its first 44 pt or its whole height), keyboard up."""
    ms, s = step.ctl.rows(MESSAGES), subject(step)
    if not ms or float(ms[0].get("height", -1)) < 0 or float(s.get("viewport_height", -1)) < 0:
        no_frame("the opened row or the page")
    top, h = float(ms[0]["top"]), float(ms[0]["height"])
    vt = float(s["viewport_top"]); vb = vt + float(s["viewport_height"])
    return Seen(top >= vt - 1 and top + min(h, 44.0) <= vb + 1,
                {"row_top": round(top, 1), "row_height": round(h, 1), "viewport_top": round(vt, 1), "viewport_bottom": round(vb, 1)})


def answered_bar_drawn(step):
    """The answered message's accent bar is drawn, inside its row's box (a served row with no bar is a FAIL; no row box is not judged)."""
    a = [x for x in step.ctl.rows(MESSAGES) if x.get("answered")]
    if not a:
        raise Unreadable("not judged: no row is marked answered (answered-message-marked judges that)")
    a = a[0]
    if float(a.get("height", -1)) < 0:
        no_frame("the answered row")
    top, h, bt, bh = float(a["top"]), float(a["height"]), float(a.get("bar_top", -1)), float(a.get("bar_height", -1))
    return Seen(bh > 0 and top - 1 <= bt <= top + h + 1,
                {"row": a.get("ax"), "row_top": round(top, 1), "row_height": round(h, 1), "bar_top": round(bt, 1), "bar_height": round(bh, 1)})


def title_top(step):
    """The title's top in the app's points against the drawn 26.5 (the pane's own top: O1/O2 draw the mail pane from the screen's top, the
    side column with its system block and keys standing beside it, not above it). Prints what it compared."""
    r, f = subject(step), step.ctl.rows(FRAME)[0]
    scale = float(f.get("scale") or 1.0) or 1.0
    if abs(scale - 1.0) > 0.01:
        # local18: on the test space (the 951x669 space laid on the phone device at scale 0.4227) the title read -51.9 and -62.6 while the
        # REAL opened Duo (the lead's hinge pictures, AXe, the same build) drew it where the closed one does (0.00 % of the content's points
        # differ). The global points of a scaled space do not map back by origin and scale. Judged on a space drawn at its own size only.
        raise Unreadable("not judged: the test space is drawn at scale %.4f (origin_y %s); the title's place is judged on the real opened Duo "
                         "(scale 1), never through a scaled stand-in" % (scale, f.get("origin_y")))
    y = in_app_points(step, r.get("title_y", -1))
    return Seen(abs(y - TITLE_TOP_DRAWN) <= TITLE_TOP_SLACK, {
        "title_top_app_pt": round(y, 1), "title_y_global": r.get("title_y"), "origin_y": f.get("origin_y"), "scale": f.get("scale"),
        "drawn": TITLE_TOP_DRAWN, "slack": TITLE_TOP_SLACK, "form": r.get("form"), "column_keys_top": f.get("keys_top")})


def drive(j):
    LAUNCH.clear()
    # ---- openmail-duo-top: the open mail on the right pane, the column drawing the top: the title starts where O1 draws it
    t = j.step("openmail-duo-top", "Beside the column the open mail's title starts where O1 draws it")
    # UNIT TR2b (the lead, 1 Dec): THE TWO-LEVELS RULE (a7a4a7aca, 24 Nov): opened on the list, no mail opens by itself, the list keeps the right
    # half and Mailboxes stands left; the keys in the column. This case read a mail on the right at launch (written 21 Nov, before that rule)
    t.expect("nothing-opens-at-launch", lambda: (launched_wide(t), waited(t, lambda: (t.ctl.uistate().get("overlay"), t.ctl.rows(FRAME)[0].get("mode")),
             (None, "column")))[1], (None, "column"))
    t.click("iphone-inbox.list.row.0")   # the mail opened by a tap, the drawing's O1
    t.expect("mail-open-beside-the-column", lambda: (launched_wide(t), waited(t, lambda: (t.ctl.uistate().get("overlay"), t.ctl.rows(FRAME)[0].get("mode")),
             (THREAD, "column")))[1], (THREAD, "column"))
    t.expect("title-clear-of-the-corner", lambda: title_top(t), True)
    # the opened Duo WITHOUT a reply (the mail on the right half): the earlier messages' rows are there too
    t.expect("earlier-rows-without-a-reply", lambda: (launched_wide(t), (lambda ms: Seen(len(ms) >= 2 and any(x.get("folded") for x in ms),
             {"rows": len(ms)}))(t.ctl.rows(MESSAGES)))[1], True)

    # ---- openmail-duo-arrival: the mail opened again from the list (another row, then the first again) shows its top each time
    v = j.step("openmail-duo-arrival", "A mail opened again beside the list shows its title, never its end")
    v.click("iphone-inbox.list.row.1")
    v.click("iphone-inbox.list.row.0")
    v.expect("title-in-view-on-the-second-open", lambda: waited(v, lambda: title_top(v), True), True)

    # ---- openmail-duo-reply: O2 and M3, "the mail stays whole on the left while you write on the right" (the owner, 21 Nov 02:27): every message of the thread one tap away beside the reply
    r = j.step("openmail-duo-reply", "Beside the reply the mail pane draws the whole thread: every earlier message's row, a tap opens one")
    r.click("iphone-thread.key.field")
    REACHED.clear()
    r.expect("reply-beside-the-mail", lambda: (lambda o: (REACHED.__setitem__("reply", o == REPLY), o)[1])(
             (launched_wide(r), waited(r, lambda: r.ctl.uistate().get("overlay"), REPLY))[1]), REPLY)
    r.expect("whole-thread-beside-the-reply", lambda: (reply_reached(r), every_message_reachable(r))[1], True)
    r.expect("title-clear-beside-the-reply", lambda: (reply_reached(r), title_top(r))[1], True)
    r.expect("answered-message-marked", lambda: (reply_reached(r), (lambda ms: Seen(sum(1 for x in ms if x.get("answered")) == 1 and ms[-1].get("answered"),
             {"answered": [x.get("answered") for x in ms]}))(r.ctl.rows(MESSAGES)))[1], True)
    r.expect("answered-bar-drawn", lambda: (reply_reached(r), answered_bar_drawn(r))[1], True)
    if REACHED.get("reply"):
        r.click("%s.0" % MESSAGES)
    r.expect("opened-row-in-view", lambda: (reply_reached(r), opened_row_in_view(r))[1], True)
    r.expect("a-tap-opens-an-earlier-message", lambda: (reply_reached(r), (lambda ms: Seen(bool(ms) and ms[0].get("folded") is False,
             {"folded": [x.get("folded") for x in ms]}))(r.ctl.rows(MESSAGES)))[1], True)
    if REACHED.get("reply"):
        r.click("iphone-reply.key.way-out")
    r.expect("whole-head-after-the-reply", lambda: waited(r, lambda: (r.ctl.uistate().get("overlay"), subject(r).get("form")), (THREAD, "whole")), (THREAD, "whole"))


# ---- the MUTANTS (one flaw each; the self-test runs the drive with each and every case must be seen red on its own)
# openmail-duo-top/nothing-opens-at-launch | a mail opens by itself at launch: the list leaves the right half (the rule before a7a4a7aca's two levels)
# openmail-duo-top/mail-open-beside-the-column | the mail a tap opens stands beside a foot bar, its keys not in the column
# openmail-duo-reply/reply-beside-the-mail | the field opens no reply beside the mail
# openmail-duo-reply/whole-thread-beside-the-reply | beside the reply the pane shows one message, the earlier ones out of reach (the owner, 02:27)
# openmail-duo-reply/title-clear-beside-the-reply | beside the reply the title starts inside the corner
# openmail-duo-reply/answered-message-marked | the answered message carries no mark, or another one does
# openmail-duo-reply/answered-bar-drawn | the answered message is marked on the socket but no accent bar is drawn
# openmail-duo-reply/opened-row-in-view | the row a tap opened stays above the page's top, out of view
# openmail-duo-reply/a-tap-opens-an-earlier-message | a tap on an earlier message's row opens nothing
# openmail-duo-reply/whole-head-after-the-reply | the reply's form stays after the reply is closed
# openmail-duo-arrival/title-in-view-on-the-second-open | the mail opened again arrives scrolled to its end (the 20:38 picture, O1)
# openmail-duo-top/earlier-rows-without-a-reply | the mail on the right half shows its newest message alone, no earlier rows
# openmail-duo-top/title-clear-of-the-corner | the title keeps the phone's 6 pt top and starts 11 from the screen's top (the owner's picture)


class ModelCtl:
    """A stand-in of the app in the opened space: what the drawings say the screen does, never the Swift code."""

    def __init__(self, mutants=(), skip=None):
        self.mut, self.skip = set(mutants), skip
        self.overlay = THREAD if self.m("openmail-duo-top/nothing-opens-at-launch") else None   # TR2b: the list on the right at launch
        self.compact = False
        self.scale = 0.4227 if self.m("~test-space") else 1.0      # the stand-in of a space drawn at its own size, or of the scaled test space

    def m(self, label):
        return label in self.mut

    def click(self, ax):
        if self.skip is not None and self.skip("click", ax, self):
            return {"ok": True}
        if ax == "%s.0" % MESSAGES:
            if not self.m("openmail-duo-reply/a-tap-opens-an-earlier-message"):
                self.opened = getattr(self, "opened", set()) | {0}
            return {"ok": True}
        if ax.startswith("iphone-inbox.list.row."):
            self.overlay = THREAD
            self.reopened = getattr(self, "reopened", 0) + 1
            return {"ok": True}
        if ax == "iphone-thread.key.field":
            if self.overlay != THREAD:
                raise Unreadable("click %s: no mail open" % ax)
            if not self.m("openmail-duo-reply/reply-beside-the-mail"):
                self.overlay = REPLY
                self.compact = True        # "beside-reply": the whole thread beside the reply
                self.opened = set()
            return {"ok": True}
        if ax == "iphone-reply.key.way-out":
            if self.overlay != REPLY:
                raise Unreadable("click %s: no reply up" % ax)
            self.overlay = THREAD
            self.compact = self.m("openmail-duo-reply/whole-head-after-the-reply")
            return {"ok": True}
        raise Unreadable("click %s: nothing to click" % ax)

    def send(self, verb, *args):
        raise Unreadable("%s: not modelled" % verb)

    def rows(self, ax):
        if ax == FRAME:
            mode = "foot" if self.m("openmail-duo-top/mail-open-beside-the-column") else "column"
            # the rig lays the 951 x 669 space at an origin and a scale on the device's screen; the title is read back in the app's points
            return [{"ax": FRAME, "arrangement": TWO_PANES, "mode": mode, "space_w": 951.0, "space_h": 669.0, "origin_y": 40.0, "scale": self.scale,
                     "surface": self.overlay, "keys": [], "keys_top": 108.0}]
        if ax == MESSAGES:
            if self.compact and self.m("openmail-duo-reply/whole-thread-beside-the-reply"):
                return [{"ax": MESSAGES + ".0", "folded": False, "answered": True}]       # the broken copy: one message alone
            if not self.compact and self.m("openmail-duo-top/earlier-rows-without-a-reply"):
                return [{"ax": MESSAGES + ".0", "folded": False, "answered": False}]
            opened = getattr(self, "opened", set())
            wrong = self.m("openmail-duo-reply/answered-message-marked")
            ms = [{"ax": "%s.%d" % (MESSAGES, i), "folded": i not in opened, "answered": wrong and i == 0} for i in range(2)] + [
                  {"ax": MESSAGES + ".2", "folded": False, "answered": self.compact and not wrong}]
            if self.m("~no-frames"):
                return [dict(x, top=-1, height=-1, bar_top=-1, bar_height=-1) for x in ms]
            for i, x in enumerate(ms):                      # global points: origin 40, scale 0.5
                x["top"], x["height"] = 40.0 + (200.0 + 40.0 * i) * self.scale, 20.0
                if i == 0 and 0 in opened:                  # a tap opened it and scrolled it to the page's top
                    x["top"], x["height"] = (-110.0 if self.m("openmail-duo-reply/opened-row-in-view") else 40.0), 90.0
                drawn = x["answered"] and not self.m("openmail-duo-reply/answered-bar-drawn")
                x["bar_top"], x["bar_height"] = (x["top"], x["height"]) if drawn else (-1, -1)
            return ms
        if ax == SUBJECT:
            if self.compact:
                top = 2.0 if self.m("openmail-duo-reply/title-clear-beside-the-reply") else 27.0
                form = "compact" if self.m("openmail-duo-reply/whole-thread-beside-the-reply") else "beside-reply"
                vp = (-1, -1) if self.m("~no-frames") else (40.0, 273.0 * 0.5)       # the page above the keyboard
                return [{"ax": SUBJECT, "form": form, "size_pt": 22.0, "title_y": 40.0 + top * self.scale, "viewport_top": vp[0], "viewport_height": vp[1]}]
            top = 11.0 if self.m("openmail-duo-top/title-clear-of-the-corner") else 27.0
            if getattr(self, "reopened", 0) >= 2 and self.m("openmail-duo-arrival/title-in-view-on-the-second-open"):
                top = -400.0
            return [{"ax": SUBJECT, "form": "whole", "size_pt": 22.0, "title_y": 40.0 + top * self.scale, "head_y": 40.0 + 330.0 * self.scale}]
        raise Unreadable("rows %s: not modelled" % ax)

    def uistate(self):
        return {"surface": self.overlay or "iphone-inbox", "overlay": self.overlay}

    def key(self, chord):
        raise Unreadable("key %s: not modelled" % chord)

    def measure(self, ax):
        raise Unreadable("measure %s: not modelled" % ax)

    def type(self, text):
        raise Unreadable("type: not modelled")

    def close(self):
        pass


# Deleting one act must turn the check that reads its effect red: label -> (what is deleted, the drop rule)
ACT_DELETED = {
    "openmail-duo-reply/reply-beside-the-mail": ("the tap on the field", lambda k, a, m: k == "click" and a == "iphone-thread.key.field"),
}


def model_run(mutants=(), skip=None):
    j = Journey(ID, ModelCtl(mutants, skip))
    drive(j)
    cs = j.checks()
    return {c.label for c in cs if c.state == "fail"}, {c.label for c in cs if c.state == "unjudged"}, {c.label for c in cs}


def selftest(path):
    labels = declared_mutants(path)
    base_f, base_u, base_run = model_run()
    rows, missed = [], []
    for label in labels:
        f, _, _ = model_run((label,))
        rows.append((label, label in f))
        if label not in f:
            missed.append(label)
    acts, act_missed = [], []
    for label, (what, rule) in ACT_DELETED.items():
        f, _, _ = model_run((), rule)
        acts.append((label, what, label in f))
        if label not in f:
            act_missed.append(label)
    stray, unrun = sorted(base_run - set(labels)), sorted(set(labels) - base_run)
    print("clean model: failed=%s unjudged=%s; labels without a mutant=%s; declared mutants whose check does not run=%s" % (sorted(base_f), sorted(base_u), stray, unrun))
    print("| check | mutant (declared) | seen red |")
    print("|---|---|---|")
    for label, red in rows:
        print("| %s | the model carries this mutant | %s |" % (label, "RED on this case" if red else "NOT RED"))
    print("| check | act deleted | seen red |")
    print("|---|---|---|")
    for label, what, red in acts:
        print("| %s | %s | %s |" % (label, what, "RED on this case" if red else "NOT RED"))
    # a case whose start state was never reached is NOT JUDGED, never FAIL (the 20:38 run): with the tap on the field deleted, the three cases
    # after it are not judged and none of them fails
    f_tap, u_tap, _ = model_run((), ACT_DELETED["openmail-duo-reply/reply-beside-the-mail"][1])
    after = {"openmail-duo-reply/whole-thread-beside-the-reply", "openmail-duo-reply/title-clear-beside-the-reply",
             "openmail-duo-reply/answered-message-marked", "openmail-duo-reply/a-tap-opens-an-earlier-message",
             "openmail-duo-reply/answered-bar-drawn", "openmail-duo-reply/opened-row-in-view"}
    unreached = after <= u_tap and not (after & f_tap)
    print("| a case whose start state is missing is not judged, never failed | %s | %s |" % (sorted(after), "YES" if unreached else "NO"))
    if not unreached:
        missed.append("unreached-not-judged")
    # the scaled test space (scale 0.4227): the title cases are NOT JUDGED with the reason, never failed
    f_ts, u_ts, _ = model_run(("~test-space",))
    titles = {"openmail-duo-top/title-clear-of-the-corner", "openmail-duo-arrival/title-in-view-on-the-second-open",
              "openmail-duo-reply/title-clear-beside-the-reply"}
    ts_ok = titles <= u_ts and not (titles & f_ts) and not f_ts
    print("| the scaled test space: the title cases are not judged, never failed | %s | %s |" % (sorted(titles), "YES" if ts_ok else "NO"))
    if not ts_ok:
        missed.append("test-space-not-judged")
    # no frame served (a build before the frames): the two frame cases are NOT JUDGED, never failed
    f_nf, u_nf, _ = model_run(("~no-frames",))
    frames = {"openmail-duo-reply/answered-bar-drawn", "openmail-duo-reply/opened-row-in-view"}
    nf_ok = frames <= u_nf and not (frames & f_nf) and not f_nf
    print("| no frame served: the frame cases are not judged, never failed | %s | %s |" % (sorted(frames), "YES" if nf_ok else "NO"))
    if not nf_ok:
        missed.append("no-frames-not-judged")
    named = failures_named()
    print("| every failed case named on its own line | report_failures | %s |" % ("YES" if named else "NO"))
    if not named:
        missed.append("report_failures")
    bad = len(base_f) + len(base_u) + len(missed) + len(act_missed) + len(stray) + len(unrun)
    print("%d checks, %d failed, %d not judged" % (len(rows) + len(acts) + 4, len(missed) + len(act_missed) + len(base_f) + len(stray) + len(unrun), len(base_u)))
    return 0 if bad == 0 else 1


def report_failures(r):
    """One line per failed case, 'FAIL <case>: <what it wanted and what it got>', one per line, as many as the tally counts."""
    lines = ["FAIL " + x.replace("\n", " ") for x in r.get("fail_list", [])]
    if len(lines) != r.get("failed", len(lines)):
        lines.append("FAIL the tally counts %d failed and names %d (a check of this file is wrong)" % (r.get("failed", 0), len(lines)))
    return lines


def failures_named():
    """The self-test's case: a failed model run gives one 'FAIL' line per failed case, on its own line, with what it wanted and got."""
    r = {"failed": 1, "fail_list": ["X/y: expected ['a'], got ['b'] | state: s"]}
    lines = report_failures(r)
    return lines == ["FAIL X/y: expected ['a'], got ['b'] | state: s"] and report_failures({"failed": 2, "fail_list": ["X/y: e"]})[-1].startswith("FAIL the tally")


def main():
    path = os.path.abspath(__file__)
    if "--selftest" in sys.argv:
        return selftest(path)
    r = run_journey(sys.modules[__name__], path, force_dry="--dry" in sys.argv)
    rows = [l[1:].strip().split(" | ", 1) for l in open(path, encoding="utf-8") if re.match(r"# openmail-duo-[a-z0-9-]+/", l) and " | " in l]
    # Every failed case is named on its OWN line, on stdout, before the table (the 20:38 run: "1 failed" and its FAIL line written to stderr
    # landed glued to a table row, so no result line said FAIL). The lines come from report_failures, which the self-test checks.
    for line in report_failures(r):
        print(line)
    sys.stdout.flush()
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| check | mutant |")
    print("|---|---|")
    for k, v in rows:
        print("| %s | %s |" % (k, v))
    sys.stdout.flush()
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
