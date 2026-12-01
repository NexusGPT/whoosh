#!/usr/bin/env python3
"""
duoupright: the iPhone Duo opened upright (screen O4 of the accepted Duo drawing; plan item mobile-duo-upright), driven through the control socket.

    RIG_SPACE=669x951 WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/duoupright-check.py
    python3 checks/duoupright-check.py --selftest     a stand-in phone, no app: every case clean, then once per MUTANT; exit 0 only when each is red

Prints `N checks, F failed, U not judged` last; exit 1 when F or U is above 0. The space is the rig's input (`iphone-frame.state` input_space): no
Duo size is typed here. A launch without a space that holds the upright split (a mail across, both panes down) says NOT JUDGED with the remedy.
Reads no file: a check never reads under _captures/.

Ids: rows iphone-duo-upright.state (arrangement, split, mail_y/mail_h/list_y/list_h, column_w, edge, mail_id, selected, top) and iphone-frame.state
(space_w, space_h, input_space, mode); clicks iphone-inbox.list.row.<i> (the inbox's own row, which selects the mail above).

DRIVEN since the one stack (21 Nov): "a space change to 951x669 and back keeps the selected mail and builds no stack" (the socket's `layout space`,
PhoneLayoutVerb, and the frame row's `stack_builds`).
"""
import json
import os
import re
import socket
import socketserver
import sys
import tempfile
import threading
import time

WAIT_S, STEP_S = 5.0, 0.1   # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md)
CEILING = [WAIT_S]
TOL = 2.0                   # points: two boxes that meet are read within two points (rounding of a global frame)
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md)"
REMEDY_SPACE = "the launch space does not hold the upright split: run with RIG_SPACE=669x951 (a mail across, both panes down)"
UPRIGHT = "upright-split"
# unit S8.13: a click on a list line returns once the inbox's open has run, 2 s at most (journeys/lib/ctl.py Ctl.click's rule and bounds;
# this check keeps its own client, so the same few lines)
OPEN_WAIT_S, OPEN_NAP_S = 2.0, 0.02
LIST_LINE = re.compile(r"iphone-inbox\.list\.row\.\d+$")


class Unreadable(Exception):
    """A read or an action failed: the case that needed it is not judged."""



# FL3 (the lead, 30 Nov): the requests go through journeys/lib/ctl.py's client: a reply still owed by a request that timed out is read
# and dropped before the next request (or the next request is refused), so no reply is ever read as another request's. Imported at
# the first connect, not with the file: a check copied alone into a tree with no journeys/ still starts (and says what it misses).
def _ctl():
    """journeys/lib/ctl.py, imported once at the first use."""
    if "lib.ctl" not in sys.modules:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "journeys"))
        import lib.ctl  # noqa: F401
    return sys.modules["lib.ctl"]

class Rig:
    """Control-socket client (docs/CONTROL-SOCKET.md). One JSON line out, one back."""

    def __init__(self, sock_dir):
        self.path = os.path.join(sock_dir, "whoosh.sock") if sock_dir else ""
        self.s, self.buf = None, b""

    def connect(self):
        if not self.path or not os.path.exists(self.path):
            raise Unreadable("no phone app socket at %r (run it under scripts/iphone-rig.sh with RIG_SPACE=669x951 and RIG_LEAVE_WELCOME=1)" % self.path)
        ctl = _ctl()
        try:
            self.c = ctl.Ctl(os.path.dirname(self.path)).connect()   # FL3: journeys/lib/ctl.py's client, its 5 s limit
        except ctl.CouldNotDrive as e:
            raise OSError(str(e))   # a refused connect stays an OSError, as the socket's own was
        self.s = self.c.sock   # the same socket: what closed it before (a self-test, a relaunch) closes it still
        return self

    def send(self, verb, *args):
        """FL3: journeys/lib/ctl.py's Ctl.send (the same line protocol, the same limits, the same words); its Unreadable is this check's."""
        try:
            return self.c.send(verb, *args)
        except _ctl().Unreadable as e:
            raise Unreadable(str(e))

    def click(self, ax):
        reply = self.send("click", ax)
        if LIST_LINE.match(str(ax)):   # unit S8.13: the open is handed on past the click; back once no open is pending (Ctl.click's rule)
            end = time.time() + OPEN_WAIT_S
            while True:
                try:
                    st = self.send("rows", "iphone-inbox.state").get("rows", [])
                except Unreadable:
                    break
                if not st or not st[0].get("open_pending"):
                    break
                if time.time() >= end:
                    print("note: click %s returned with open_pending %r still set after %.1f s (unit S8.13)" % (ax, st[0].get("open_pending"), OPEN_WAIT_S))
                    break
                time.sleep(OPEN_NAP_S)
        return reply

    def fixture(self, *args):
        return self.send("fixture", *args)

    def one(self, ax):
        got = self.send("rows", ax).get("rows", [])
        if len(got) != 1:
            raise Unreadable("rows %s: wanted one row, got %d" % (ax, len(got)))
        return got[0]

    def surface(self):
        return str(self.send("uistate").get("state", {}).get("surface", ""))


def until(fn, want, ceiling=None):
    """Reads `fn` until it answers `want`, up to a ceiling (a word follows a tap by 0.1 s or more under load); the last read is returned."""
    end = time.time() + (CEILING[0] if ceiling is None else ceiling)
    while True:
        got = fn()
        if got == want or time.time() > end:
            return got
        time.sleep(STEP_S)


CHECKS = []   # (name, mutant key, mutation words, fn)


class Said:
    """UNIT TR2b: figures printed beside a verdict that never take part in it (equal to any other Said): the lead's device run reads them."""
    def __init__(self, **figures):
        self.figures = figures

    def __eq__(self, other):
        return isinstance(other, Said)

    def __repr__(self):
        return "figures(%s)" % ", ".join("%s %r" % kv for kv in self.figures.items()) if self.figures else "figures"


def check(name, mutant, words):
    def deco(fn):
        CHECKS.append((name, mutant, words, fn))
        return fn
    return deco


def run_checks(rig, only=None):
    out = []
    for name, _m, _w, fn in CHECKS:
        if only and not only(name):
            continue
        try:
            got, want = fn(rig)
            out.append((name, "pass" if got == want else "fail", "expected %r, got %r" % (want, got)))
        except Unreadable as e:
            out.append((name, "unjudged", str(e)))
        except (KeyError, IndexError, TypeError, ValueError) as e:
            out.append((name, "fail", "reply shape: %s %s" % (type(e).__name__, e)))
    return out


def summary(res):
    f = sum(1 for r in res if r[1] == "fail")
    u = sum(1 for r in res if r[1] == "unjudged")
    return "%d checks, %d failed, %d not judged" % (len(res), f, u), f, u


# ---- helpers ------------------------------------------------------------------------------------------------------------------

def start(r):
    """The app on its inbox with the upright split drawn, or NOT JUDGED with the remedy."""
    if "welcome" in r.surface():
        raise Unreadable(REMEDY_WELCOME)
    r.fixture("reset")
    if "welcome" in r.surface():
        raise Unreadable(REMEDY_WELCOME)
    fs = r.one("iphone-frame.state")
    if fs.get("arrangement") != UPRIGHT:   # the frame's own rule says this space is not an upright one: the launch is wrong, not the part
        raise Unreadable("%s (the frame reports %r for input_space %r)" % (REMEDY_SPACE, fs.get("arrangement"), fs.get("input_space")))
    until(lambda: r.one("iphone-duo-upright.state").get("split"), True)   # a split that never draws is the case's failure, read below
    return r.one("iphone-duo-upright.state")


# ---- the cases ----------------------------------------------------------------------------------------------------------------
# UNIT D1b (the owner, 29 Nov: upright the mail in full screen, a drag shows the list; the lead's rulings of 15:3x and 16:1x, rule 1 of his
# continuity table: THE HINGE NEVER CHANGES THE SCREEN ON TOP). Upright, the screen on top takes the whole space: the list on top is the list
# whole (no mail opened by the opening, by the rows' arrival or by a reset); an open mail is the mail whole, its list down by default and
# raised OVER it from the bottom field to the fold or full (`iphone-duo-upright.test.rise.<rest>`, the grip's own settle). The old split's
# figure is not lost: it is the FOLD rest's case.

FOLD_DOOR = "iphone-duo-upright.test.rise.%s"
CLOSED_SPACE = "382x644"   # the closed Duo's app box (PhoneMetrics.duoClosedApp): the arrangement there is the one stack
SETTLE_S = 1.0             # a rest reached within this (the settle is DUO_DRAG_SETTLE_MS, 240 ms; a socket read takes its own time)


def state(r):
    return r.one("iphone-duo-upright.state")


def pick(r, i):
    """A pick of the list's line `i`: the mail opened (served), the setup of a case, not its verdict."""
    before = state(r).get("mail_id")
    r.click("iphone-inbox.list.row.%d" % i)
    until(lambda: state(r).get("mail_id") not in ("", before), True)


def rest_at(r, rest):
    """The list put at a rest place over the open mail by the test door, read until it stands there (settled)."""
    r.click(FOLD_DOOR % rest)
    until(lambda: (state(r).get("rise_rest"), state(r).get("rise_moving")), (rest, False), ceiling=SETTLE_S + CEILING[0])


@check("arrangement-is-upright", "stack-instead", "the root draws the one stack at the upright space")
def _(r):
    st = start(r)
    fs = r.one("iphone-frame.state")
    return (fs["arrangement"], st["split"]), (UPRIGHT, True)


@check("list-whole-at-the-opening", "opening-opens-a-mail", "the opening pushes a mail on top of the list (the closed Duo then shows the mail, not the list)")
def _(r):
    # MOVED from mail-above-list (the lead's rule of 16:1x): the list on top takes the whole space and stays the screen on top: no mail is
    # opened by the opening, read for the settle's bound
    start(r)
    opened = until(lambda: state(r).get("mail_on_top"), True, ceiling=SETTLE_S)
    st = state(r)
    # UNIT TR2b (the lead, 1 Dec): "no mail opened" is read from the facts that say it (mail_on_top, top, the rise's rest), never from an
    # empty `mail_id`: the row's mail_id is ThreadPhoneState.target, which holds the list's FOCUSED row while no mail is open (cde5cc77c)
    return (opened, st.get("top"), st.get("rise_rest")), (False, "inbox", "full")


@check("list-down-at-the-field", "list-above-mail", "with the list down a line of the list is drawn above the bottom field")
def _(r):
    # MOVED from mail-above-list, (a) (the lead's ruling of 15:3x): at the rest DOWN the list's top is the bottom field's top (rise 0)
    start(r)
    pick(r, 0)
    st = state(r)
    # UNIT TR2b (TR2 group H1): the figures the verdict is made of, printed for the lead's device run; the verdict is unchanged
    fs = r.one("iphone-frame.state")
    # the room is not served on its own: DuoUprightFeature.swift writes field_y = list's bottom less room x scale, so it is read back from
    # list_y + list_h (the list's bottom) and field_y
    sc = float(fs.get("scale") or 1) or 1.0
    room = round((float(st.get("list_y") or 0) + float(st.get("list_h") or 0) - float(st.get("field_y") or 0)) / sc, 1)
    said = Said(list_top_y=st.get("list_top_y"), field_y=st.get("field_y"), room_from_list_bottom=room, scale=fs.get("scale"))
    return (st.get("rise_rest"), st.get("rise"), abs(st["list_top_y"] - st["field_y"]) <= TOL, said), ("down", 0.0, True, Said())


@check("list-at-the-fold", "fold-misplaced", "at the fold rest the list's top stands away from the cut (the mail's seen part past the fold)")
def _(r):
    # MOVED from mail-above-list, (b): driven to the FOLD rest, the list's top (its side pane's top edge, the grip's, `list_y`) is at the cut and
    # the mail's seen part (the stack above it) ends at or above it: the old split's figure, on the fold rest
    start(r)
    pick(r, 0)
    rest_at(r, "fold")
    st = state(r)
    return (abs(st["list_y"] - st["cut_y"]) <= TOL, st["list_y"] <= st["cut_y"] + TOL), (True, True)


@check("mail-whole-at-every-rest", "mail-short", "the mail's box changes with the list's rest (laid out again while the list moves)")
def _(r):
    # MOVED from mail-in-the-upper-half (the lead's ruling of 15:3x): the mail's own box takes the whole height down to the bottom field at EVERY
    # rest and is laid out once: its box read at down, the fold and full (each rest the app serves) is one box, the same again back down
    start(r)
    pick(r, 0)
    boxes = []
    for rest in [x for x in ("down", "fold", "full") if x in (state(r).get("rise_places") or [])] + ["down"]:
        rest_at(r, rest)
        st = state(r)
        boxes.append((st["mail_y"], st["mail_h"]))
    st = state(r)
    return (len(set(boxes)), st["mail_y"] + st["mail_h"] <= st["field_y"] + TOL, st["mail_h"] > 0.5 * r.one("iphone-frame.state")["space_h"]), (1, True, True)


@check("full-width-panes", "mail-narrow", "the mail is drawn narrower than the list: a side pane, not a half")
def _(r):
    st = start(r)
    return abs(st["mail_w"] - st["list_w"]) <= TOL and st["mail_w"] > 0, True


@check("no-side-column", "side-column", "a side column is drawn beside the panes")
def _(r):
    # judged on what the APP draws (the frame's mode, the keys' layer width); the system column's edge, when the rig reports one, is the system's
    # fact and the app keeps clear of it (16:2x: with RIG_BAR_EDGE the frame drew its own keys' column, 402 wide, over the upright split)
    start(r)
    fs = r.one("iphone-frame.state")
    st = r.one("iphone-duo-upright.state")
    return (fs["mode"] != "column", st["column_w"]), (True, 0)


@check("first-lines-clear-of-the-top", "title-at-the-edge", "a half's first line stands in the screen's top corner (the owner's picture of 16:48)")
def _(r):
    # the open mail's title under its top row (DuoUprightTop, 52) and duo.css `.dtp .mailm .subj{padding-top:4px}`; boxes in the frame's own
    # (global) points against the mail's own box, read through the frame's scale. A mail is opened first (the list's first row)
    start(r)
    r.click("iphone-inbox.list.row.0")
    until(lambda: r.one("iphone-duo-upright.state")["mail_id"] != "", True)
    st = r.one("iphone-duo-upright.state")
    fs = r.one("iphone-frame.state")
    k = fs.get("scale") or 1.0
    # the lead, 22 Nov: judged on a device's own space only (the real Duo turned upright); NOT JUDGED where the frame serves scale_ok false
    if fs.get("scale_ok") is False:
        raise Unreadable("the space is scaled (scale %r, scale_ok false): a scaled stand-in places every page at origin_y x scale, no judge of "
                         "a top; this case is judged on the real Duo turned upright" % fs.get("scale"))
    # unit S8.13: the title is read until it stands under the half's top row or the bound passes; the last read is judged
    end, f = time.time() + CEILING[0], None
    while True:
        try:
            f = r.send("measure", "iphone-thread.title")["frame"]
        except Unreadable:
            f = None
        if (f is not None and (f["y"] - st["mail_y"]) / k >= 52 + 4 - 0.5) or time.time() > end:
            break
        time.sleep(STEP_S)
    if f is None:
        raise Unreadable("`measure iphone-thread.title` answers nothing with a mail open (mail_id %r)" % st.get("mail_id"))
    gap = round((f["y"] - st["mail_y"]) / k, 1)
    return (gap >= 52 + 4 - 0.5, gap, round(f["y"] / k, 1), round(st["mail_y"] / k, 1)), (True, gap, round(f["y"] / k, 1), round(st["mail_y"] / k, 1))


@check("list-row-selects-the-mail", "tap-inert", "a tap on a list row changes nothing above")
def _(r):
    # MOVED (16:1x; driving only): with the list on top no mail stands before the tap, so the tap is judged by the mail it opens: the row's own
    st = start(r)
    row = listed(r)[1]
    r.click("iphone-inbox.list.row.1")
    until(lambda: r.one("iphone-duo-upright.state")["mail_id"] != st["mail_id"], True)
    after = r.one("iphone-duo-upright.state")
    return (after["mail_id"] == row, after["mail_id"] == after["selected"] or after["top"] != "inbox", after["split"]), (True, True, True)


@check("pick-goes-down", "pick-leaves-the-list-up", "a pick in the raised list leaves the list up over the picked mail")
def _(r):
    # MOVED from both-halves-stay-after-a-pick (the lead's ruling of 15:3x): after a pick in the raised list the mail shown is the picked one and
    # the rest is DOWN within the settle's bound; the list is not gone: the door raises it again
    start(r)
    pick(r, 0)
    rest_at(r, "fold")
    first = state(r)["mail_id"]
    r.click("iphone-inbox.list.row.2")
    down = until(lambda: (state(r)["mail_id"] != first, state(r).get("rise_rest"), state(r).get("rise_moving")), (True, "down", False), ceiling=SETTLE_S)
    rest_at(r, "fold")
    return (down, state(r).get("rise_rest")), ((True, "down", False), "fold")


@check("another-pick-replaces-the-mail", "second-pick-stuck", "a second pick leaves the first mail above")
def _(r):
    # MOVED (driving only): the second pick is made in the list raised to the fold (with the list down no line of it is drawn)
    start(r)
    pick(r, 0)
    first = state(r)["mail_id"]
    rest_at(r, "fold")
    r.click("iphone-inbox.list.row.2")
    until(lambda: state(r)["mail_id"] != first, True)
    second = state(r)["mail_id"]
    return (first != "", second != first), (True, True)


@check("one-stack-across-the-opening", "stack-rebuilt", "the space's change to the opened Duo and back builds the stack again")
def _(r):
    # THE ONE STACK (the lead, 21 Nov; PhoneSideStack): a live change of the space (`layout space 951x669`, two panes) and back (`layout space
    # launch`) never builds a stack again and keeps the selected mail
    st = start(r)
    b0 = r.one("iphone-frame.state").get("stack_builds")
    r.send("layout", "space", "951x669")
    r.send("layout", "space", "launch")
    until(lambda: r.one("iphone-duo-upright.state").get("split"), True)
    b1, after = r.one("iphone-frame.state").get("stack_builds"), r.one("iphone-duo-upright.state")
    return (b0 is not None, b1 == b0, after["selected"] == st["selected"]), (True, True, True)


@check("list-stays-across-a-close", "close-opens-a-mail", "a close and an open of the Duo put a mail on top of the list")
def _(r):
    # NEW (the lead's rule of 16:1x, "after a close"): the list on top stays the list on the closed Duo and again when it opens upright
    start(r)
    try:
        r.send("layout", "space", CLOSED_SPACE)
        closed = state(r).get("top")
        r.send("layout", "space", "launch")
        until(lambda: state(r).get("split"), True)
        st = state(r)
    finally:
        r.send("layout", "space", "launch")
    # UNIT TR2b: no mail on top read from mail_on_top, never from an empty mail_id (it holds the focused row, cde5cc77c)
    return (closed, st.get("top"), st.get("mail_on_top")), ("inbox", "inbox", False)


@check("picked-mail-stays-across-a-close", "close-loses-the-mail", "a close and an open of the Duo lose the picked mail")
def _(r):
    # NEW (16:1x): a picked mail stays the screen on top on the closed Duo and when it opens again upright, the list down
    start(r)
    pick(r, 1)
    mail = state(r)["mail_id"]
    try:
        r.send("layout", "space", CLOSED_SPACE)
        closed = state(r).get("mail_id")
        r.send("layout", "space", "launch")
        until(lambda: state(r).get("split"), True)
        st = state(r)
    finally:
        r.send("layout", "space", "launch")
    return (closed, st.get("mail_id"), st.get("rise_rest")), (mail, mail, "down")


# ---- D1c: A FOUND MAIL upright (the lead's continuity table, row "A found mail": the mail whole, the results down, raised by a drag). The
# search is opened from the list on top (`iphone-search.open`), one letter typed (the socket's `type`), a result picked
# (`iphone-search.results.<i>`): the found mail is on top over the search kept in place (PhoneNav.searching).

QUERY_LETTER = "e"   # one common letter: the sample corpus answers it with several results


def found_mail(r):
    """The setup: the search opened from the list on top, a letter typed, the first result picked; NOT JUDGED with no two results."""
    r.click("iphone-search.open")
    r.send("type", QUERY_LETTER)
    rows = until(lambda: len(r.send("rows", "iphone-search.results").get("rows", [])) >= 2, True)
    if rows is not True:
        # UNIT TR2b (TR2 group H2): how many results the one-letter search gave, for the lead's device run
        n = len(r.send("rows", "iphone-search.results").get("rows", []))
        raise Unreadable("the search for %r answers fewer than two results (%d): a found mail needs them" % (QUERY_LETTER, n))
    first = r.send("rows", "iphone-search.results")["rows"][0]["id"]
    r.click("iphone-search.results.0")
    until(lambda: state(r).get("mail_id"), first)
    return first


@check("results-rise-over-a-found-mail", "results-not-the-list", "over a found mail the list that rises is the inbox, not the search's results")
def _(r):
    # NEW (D1c): a found mail on top, its list raised to the fold: the list that rose is the search's results, which still stand
    start(r)
    try:
        found_mail(r)
        rest_at(r, "fold")
        st = state(r)
        n = len(r.send("rows", "iphone-search.results").get("rows", []))
    finally:
        r.fixture("reset")
    return (st.get("rise_list"), st.get("rise_rest"), n >= 2), ("results", "fold", True)


@check("query-kept-in-the-field", "query-dropped", "raised over a found mail the bottom field is not the search's, or its query is gone")
def _(r):
    # NEW (D1c): raised past DUO_RISE_FIELD_PT the bottom field is the search's own, holding the typed query
    start(r)
    try:
        found_mail(r)
        rest_at(r, "fold")
        st, ss = state(r), r.one("iphone-search.state")
    finally:
        r.fixture("reset")
    return (st.get("field_surface"), ss.get("text")), ("iphone-search", QUERY_LETTER)


@check("pick-from-results-goes-down", "found-pick-leaves-it-up", "a pick in the raised results leaves the list up, or opens another mail")
def _(r):
    # NEW (D1c): a second result picked in the raised results: that found mail on top and the rest DOWN within the settle's bound; the list
    # that rises is still the results
    start(r)
    try:
        found_mail(r)
        rest_at(r, "fold")
        second = r.send("rows", "iphone-search.results")["rows"][1]["id"]
        r.click("iphone-search.results.1")
        got = until(lambda: (state(r).get("mail_id"), state(r).get("rise_rest"), state(r).get("rise_moving")), (second, "down", False), ceiling=SETTLE_S)
        lst = state(r).get("rise_list")
    finally:
        r.fixture("reset")
    return (got, lst), ((second, "down", False), "results")


@check("results-stay-across-a-close", "close-ends-the-search", "a close and an open of the Duo lose the found mail or the search under it")
def _(r):
    # NEW (D1c, rule 1): the found mail stays on top on the closed Duo and when it opens upright again, its list down and still the results,
    # the query kept
    start(r)
    try:
        mail = found_mail(r)
        r.send("layout", "space", CLOSED_SPACE)
        closed = state(r).get("mail_id")
        r.send("layout", "space", "launch")
        until(lambda: state(r).get("split"), True)
        st, ss = state(r), r.one("iphone-search.state")
    finally:
        r.send("layout", "space", "launch")
        r.fixture("reset")
    return (closed, st.get("mail_id"), st.get("rise_rest"), st.get("rise_list"), ss.get("text")), (mail, mail, "down", "results", QUERY_LETTER)


# ---- THE DUO WITH NOTHING TO OPEN, upright (the lead's R1 and R3 of 24 Nov; MOVED by his rule of 16:1x: the list on top takes the whole
# space, so with nothing open there is no mail half and no empty reader). The app's own listing of what it draws (`rows iphone-duo.drawn`,
# Sources/Features/DuoPanes/DuoPanesDrawn.swift), never a picture. `fixture accounts none` (FixtureVerbs.swift:104); `fixture accounts all`
# and the reset after, whatever the verdict.

DRAWN = "iphone-duo.drawn"
WRITING_WORDS = ("Cancel", "Write a draft", "Attach a file", "Dictate", "Send")   # the reply's five keys (ReplyPhoneKeys), the half fold's desk


def drawn_facts(r, head=True):
    """What the Duo draws, counted from the app's served listing (as checks/duopanes-check.py counts it). A build that serves no listing gives
    what it does serve (the frame's mode, keys and field): a red."""
    try:
        row = r.one(DRAWN)
    except Unreadable as e:
        fs = r.one("iphone-frame.state")
        return {"served": "no rows %s (%s)" % (DRAWN, e), "frame_mode": fs.get("mode"), "frame_keys": fs.get("keys"), "frame_field": fs.get("field")}
    items = row.get("items") or []
    def n(word):
        return sum(1 for i in items if i.get("word") == word)
    facts = {"arrangement": row.get("arrangement"), "inbox": n("inbox"), "field": n("field"), "Compose": n("Compose"), "Mailboxes": n("Mailboxes"),
             "reader": row.get("reader"), "empty_readers": row.get("empty_readers"),
             "reader_holds": sorted(str(i.get("id")) for i in items if i.get("half") == "reader"),
             "column_or_top": sorted(str(i.get("id")) for i in items if i.get("half") in ("column", "top")),
             "writing_keys": sorted(str(i.get("id")) for i in items if i.get("word") in WRITING_WORDS or str(i.get("id", "")).startswith("iphone-reply.key."))}
    if head:
        facts.update(title=n("title"), Select=n("Select"), Filter=n("Filter"))
    return facts


def nothing_open(r, read):
    """No account, then `read` until it answers what it wants (the ceiling, 5 s), the accounts back whatever came."""
    start(r)
    r.fixture("accounts", "none")
    try:
        return read()
    finally:
        r.fixture("accounts", "all")
        r.fixture("reset")


@check("upright-nothing-open", "upright-inbox-twice", "with no account the inbox is drawn a second time, its tabs and its empty block (the owner's \"half open\")")
def _(r):
    # MOVED (16:1x): the list on top takes the space: the inbox once with its foot (one field, Compose, Mailboxes), the screen on top the inbox,
    # no empty reader and nothing in a reader's half, no key of a mail's top row, none of the writing keys
    want = {"arrangement": UPRIGHT, "inbox": 1, "field": 1, "Compose": 1, "Mailboxes": 1, "reader": "iphone-inbox", "empty_readers": 0,
            "reader_holds": [], "column_or_top": [], "writing_keys": []}
    return nothing_open(r, lambda: until(lambda: drawn_facts(r, head=False), want)), want


@check("upright-inbox-head-once", "upright-no-head", "with nothing open the inbox's title, Select and Filter are drawn nowhere")
def _(r):
    # the list on top draws the inbox's whole head once (InboxPhoneTop.listHalf is false while no mail is open: PhonePanes.readerEmpty)
    want = {"title": 1, "Select": 1, "Filter": 1}
    def read():
        f = drawn_facts(r)
        return {k: f.get(k) for k in want} if "served" not in f else f
    return nothing_open(r, lambda: until(read, want)), want


ARRIVE_S = 3.0   # the lines' arrival read every 0.1 s for 3 s, each read judged


def inbox_twice(row):
    """The inbox's own things (ids starting `iphone-inbox`) drawn more than once in one served listing, by word: {} when each stands once."""
    counts = {}
    for i in row.get("items") or []:
        if str(i.get("id", "")).startswith("iphone-inbox"):
            counts[i.get("word")] = counts.get(i.get("word"), 0) + 1
    return {w: n for w, n in counts.items() if n > 1}


def stays(read_row, seconds):
    """Every listing for `seconds`: the inbox's things drawn twice (the most by word) and whether a mail was ever the screen on top."""
    began, twice, mail = time.monotonic(), {}, False
    while True:
        try:
            row = read_row()
        except Unreadable as e:
            return {"served": "no listing (%s)" % e}
        for w, n in inbox_twice(row).items():
            twice[w] = max(n, twice.get(w, 0))
        mail = mail or row.get("reader") == THREAD
        if time.monotonic() - began >= seconds:
            return {"inbox_twice": twice, "mail_opened": mail, "accounts": (row.get("accounts") or 0) > 0}
        time.sleep(STEP_S)


@check("upright-lines-arrive", "upright-lines-arrive-open-a-mail", "the accounts' lines arrive and a mail opens by itself (the screen on top changed by no person)")
def _(r):
    # MOVED (16:1x): no account (the list on top), then every account back: for 3 s the lines arrive, the inbox once, and NO mail opens by
    # itself (the mail's lines arrive at a PICK: list-row-selects-the-mail)
    want = {"inbox_twice": {}, "mail_opened": False, "accounts": True}
    start(r)
    r.fixture("accounts", "none")
    try:
        until(lambda: drawn_facts(r, head=False).get("reader"), "iphone-inbox")
        r.fixture("accounts", "all")
        got = stays(lambda: r.one(DRAWN), ARRIVE_S)
    finally:
        r.fixture("accounts", "all")
        r.fixture("reset")
    return got, want


R8_S = 3.0   # R8: a tab change under an open mail settles within 3 s (as checks/duopanes-check.py R8_S)
THREAD = "iphone-thread"


def listed(r):
    """The ids of the list shown (the inbox's own rows, `rows iphone-inbox.list`)."""
    return [x.get("id") for x in r.send("rows", "iphone-inbox.list").get("rows", [])]


def tab_door(r, tab_id):
    """The drawn tab key of the tab `tab_id` (the inbox's row of tabs, `iphone-inbox.tabs.<i>`, by its served id)."""
    tabs = r.send("rows", "iphone-inbox.tabs").get("rows", [])
    for i, x in enumerate(tabs):
        if x.get("id") == tab_id:
            return "iphone-inbox.tabs.%d" % i
    raise Unreadable("rows iphone-inbox.tabs lists no tab %r (%s)" % (tab_id, [x.get("id") for x in tabs]))


def settles(r, facts, want, seconds):
    """`facts` read every STEP_S until it answers `want` or `seconds` pass; every read's listing judged for the inbox drawn twice."""
    began, twice, got = time.monotonic(), {}, None
    while True:
        row = r.one(DRAWN)
        for w, n in inbox_twice(row).items():
            twice[w] = max(n, twice.get(w, 0))
        got = facts(row)
        if got == want or time.monotonic() - began >= seconds:
            break
        time.sleep(STEP_S)
    return dict(got, inbox_twice=twice)


def mail_in_list(r):
    """What the screen on top shows and whether its mail is a line of the list shown (R8's facts, upright)."""
    def facts(row):
        st = r.one("iphone-duo-upright.state")
        return {"reader": row.get("reader"), "open_mail_in_list": row.get("reader") == THREAD and st.get("mail_id") in listed(r)}
    return facts


def open_a_mail(r):
    """The setup, not a verdict: a mail picked (the list on top opens none by itself), then its list raised to the fold so its tabs are drawn."""
    r.click("iphone-inbox.list.row.0")
    if until(lambda: r.one(DRAWN).get("reader"), THREAD) != THREAD:
        raise Unreadable("no mail opened by a pick (served reader %r): R8 needs one open first" % r.one(DRAWN).get("reader"))
    rest_at(r, "fold")


@check("upright-reset-keeps-the-list", "upright-reset-opens-a-mail", "after a reset with lines in the list a mail opens by itself")
def _(r):
    # MOVED from upright-reset-opens-a-mail (16:1x): accounts present, `fixture reset`: for 3 s the list stays the screen on top, the inbox once
    start(r)
    r.fixture("accounts", "all")
    r.fixture("reset")
    got = stays(lambda: r.one(DRAWN), ARRIVE_S)
    return got, {"inbox_twice": {}, "mail_opened": False, "accounts": True}


@check("upright-empty-tab-gives-the-list", "upright-empty-tab-keeps-the-mail", "a tab with no line tapped under an open mail leaves the mail (\"This message is not here\") on top (R8; device s48 on ae66b5866, two panes)")
def _(r):
    # MOVED (16:1x; R8 upright): a mail open (picked), its list raised, the tab "needs-reply" emptied (`fixture tab-empty`, FixtureVerbs.swift:73)
    # and tapped: the mail goes and the list (empty) is the screen on top within 3 s, the inbox once (was: the empty reader in the mail half)
    start(r)
    try:
        open_a_mail(r)
        r.fixture("tab-empty", "needs-reply")
        r.click(tab_door(r, "needs-reply"))
        got = settles(r, mail_in_list(r), {"reader": "iphone-inbox", "open_mail_in_list": False}, R8_S)
    finally:
        r.fixture("reset")
    return got, {"reader": "iphone-inbox", "open_mail_in_list": False, "inbox_twice": {}}


@check("upright-tab-with-lines-opens-its-first", "upright-tab-keeps-the-gone-mail", "a tab with lines tapped under an open mail keeps the mail of the tab left, a mail the list shown does not hold (R8; device s48 on ae66b5866, two panes)")
def _(r):
    # R8 upright: a mail of the first tab open (picked), its list raised, the tab "needs-reply" tapped with its lines: a mail of THAT list on
    # top within 3 s, the inbox once
    start(r)
    try:
        open_a_mail(r)
        r.click(tab_door(r, "needs-reply"))
        got = settles(r, mail_in_list(r), {"reader": THREAD, "open_mail_in_list": True}, R8_S)
    finally:
        r.fixture("reset")
    return got, {"reader": THREAD, "open_mail_in_list": True, "inbox_twice": {}}


# ---- the mutation rig: a model of the design, and each way it can be wrong ---------------------------------------------------

SPACE_W, SPACE_H = 669.0, 951.0   # the stand-in's launch space (the rig's input, never read by the app's code)
ROOM, GRIP, CUT = 54.0, 26.0, 411.0   # the stand-in's bottom field, the grip and the cut (the model's own numbers, never the app's)
MAILS = ["m-0", "m-1", "m-2", "m-3"]


class Model:
    """What the screen must do, as the socket sees it. `mut` is the set of mutations in force (empty = the design)."""

    def __init__(self, mut):
        self.mut = mut
        self.reset()
        self.pend_n, self.pend_reads, self.state_reads = 1, 0, 0   # unit S8.13: a list line's open is pending for this many state reads

    def has(self, k):
        return k in self.mut

    def reset(self):
        self.focus, self.top, self.welcome = 0, "inbox", False
        self.reset_unredrawn = True   # the app's 16:2x fault: `fixture reset` cleared the boxes while the halves stayed drawn and unmoved
        self.tab, self.tab_emptied, self.gone_pending, self.rest = "primary", False, False, "down"
        self.searching, self.query = False, ""   # D1c: the search in place, its typed text
        self.reset_pass = True   # the broken copies that open a mail by themselves do it in the pass after a reset

    def lines(self):
        """The list shown: none with no account or on the emptied tab; the first tab's mails, the second tab's own two."""
        if getattr(self, "no_accounts", False) or (self.tab == "needs-reply" and self.tab_emptied):
            return []
        return MAILS if self.tab == "primary" else ["n-0", "n-1"]

    def on_mail(self):
        return str(self.top).startswith("thread(")

    def self_open(self, why):
        """A broken copy's mail opened by itself (the old split's rule M1), never the design's."""
        if self.has(why) and self.lines() and not self.on_mail():
            self.top = "thread(%s)" % self.lines()[self.focus if self.focus < len(self.lines()) else 0]

    def after_a_pass(self):
        """The app's events that run in the pass after a served read: R8 after a tab change; the broken copies' own opens."""
        if self.reset_pass:
            self.reset_pass = False
            self.self_open("opening-opens-a-mail")
            self.self_open("upright-reset-opens-a-mail")
        if self.gone_pending:
            self.gone_pending = False
            ls = self.lines()
            if not ls and not self.has("upright-empty-tab-keeps-the-mail"):
                self.top = "inbox"   # R8, no line: the mail goes (dropTheMail), the list is on top
            elif ls and not self.has("upright-tab-keeps-the-gone-mail"):
                self.focus, self.top = 0, "thread(%s)" % ls[0]   # R8, lines: the first line opens

    def handle(self, verb, args):
        if verb == "rows":
            rep = self.rows(args[0])
            if args[0] in ("iphone-duo.drawn", "iphone-duo-upright.state", "iphone-frame.state"):
                self.after_a_pass()   # the read served the pass before the app's events
            return rep
        if verb == "click" and str(args[0]).startswith("iphone-duo-upright.test.rise."):
            rest = args[0].rsplit(".", 1)[1]
            if not self.on_mail() or rest not in ("down", "fold", "full"):
                return {"ok": False, "error": "refused %s" % args[0]}
            self.rest = rest
            return {"ok": True}
        hidden = self.on_mail() and self.rest == "down"   # the list down: none of its lines or tabs drawn, no touch
        if verb == "click" and args[0] == "iphone-search.open":
            if self.on_mail():
                return {"ok": False, "error": "no such control %s" % args[0]}
            self.searching, self.query = True, ""
            return {"ok": True}
        if verb == "type":
            self.query += args[0]
            return {"ok": True}
        if verb == "click" and re.fullmatch(r"iphone-search\.results\.(\d+)", args[0]):
            i = int(args[0].rsplit(".", 1)[1])
            if not self.searching or (self.on_mail() and hidden) or i >= len(self.results()):
                return {"ok": False, "error": "no such control %s" % args[0]}
            from_list = not self.on_mail()
            self.top = "thread(%s)" % self.results()[i]
            self.rest = "fold" if (self.has("found-pick-leaves-it-up") and not from_list) else "down"
            if self.has("query-dropped"):
                self.query = ""
            return {"ok": True}
        if verb == "click" and re.fullmatch(r"iphone-inbox\.tabs\.(\d+)", args[0]):
            if hidden:
                return {"ok": False, "error": "no such control %s" % args[0]}
            self.tab = ["primary", "needs-reply"][int(args[0].rsplit(".", 1)[1])]
            # R8's event in the next pass: the open mail is no line of the list shown now
            self.gone_pending = self.on_mail() and self.top[7:-1] not in self.lines()
            return {"ok": True}
        if verb == "click":
            m = re.fullmatch(r"iphone-inbox\.list\.row\.(\d+)", args[0])
            if not m or hidden:
                return {"ok": False, "error": "no such control %s" % args[0]}
            i = int(m.group(1))
            if i >= len(MAILS):
                return {"ok": False, "error": "no row %d" % i}
            from_list = not self.on_mail()
            if not self.has("tap-inert") or i == 0:
                self.focus = i
            self.top = "thread(%s)" % self.lines()[i] if i < len(self.lines()) else "thread(%s)" % MAILS[i]
            self.rest = "fold" if (self.has("pick-leaves-the-list-up") and not from_list) else "down"
            self.reset_unredrawn = False   # a move redraws the halves: their boxes are written again
            self.pend_reads = self.pend_n
            return {"ok": True}
        if verb == "measure" and args[:1] == ["iphone-thread.title"]:
            if not self.on_mail():   # as the app: no title while the list is on top
                return {"ok": False, "error": "nothing to measure at iphone-thread.title"}
            return {"ok": True, "frame": {"x": 16.0, "y": 20.0 if self.has("title-at-the-edge") else 56.0, "w": 300.0, "h": 30.0}}
        if verb == "fixture" and args[:1] == ["reset"]:
            self.reset()
            return {"ok": True}
        if verb == "fixture" and args[:2] == ["tab-empty", "needs-reply"]:
            self.tab_emptied = True
            return {"ok": True}
        if verb == "fixture" and args[:1] == ["accounts"] and args[1:] in (["none"], ["all"]):
            self.no_accounts = args[1] == "none"   # FixtureVerbs.swift:104; with none the list holds no row and the open mail goes (R5)
            if self.no_accounts:
                self.top = "inbox"
            else:
                self.self_open("upright-lines-arrive-open-a-mail")
            return {"ok": True, "accounts": args[1]}
        if verb == "layout" and args[:1] == ["space"]:
            if self.has("stack-rebuilt"):
                self.builds = getattr(self, "builds", 1) + 1
            if args[1:] == [CLOSED_SPACE]:
                self.self_open("close-opens-a-mail")
                if self.has("close-ends-the-search"):
                    self.searching, self.query = False, ""
                if self.has("close-loses-the-mail"):
                    self.top = "inbox"
            return {"ok": True}
        if verb == "uistate":
            return {"ok": True, "state": {"surface": "iphone-welcome-accounts" if self.welcome else "iphone-inbox"}}
        return {"ok": False, "error": "unknown verb %s %s" % (verb, args)}

    def rows(self, ax):
        if ax == "iphone-frame.state":
            return {"ok": True, "rows": [self.frame()]}
        if ax == "iphone-duo-upright.state":
            return {"ok": True, "rows": [self.state()]}
        if ax == "iphone-duo.drawn":
            return {"ok": True, "rows": [self.drawn()]}
        if ax == "iphone-inbox.tabs":
            return {"ok": True, "rows": [{"id": "primary"}, {"id": "needs-reply"}]}
        if ax == "iphone-inbox.list":
            return {"ok": True, "rows": [{"id": x} for x in self.lines()]}
        if ax == "iphone-search.results":
            return {"ok": True, "rows": [{"ax": "iphone-search.results.%d" % i, "id": x} for i, x in enumerate(self.results())]}
        if ax == "iphone-search.state":
            return {"ok": True, "rows": [{"ax": ax, "active": self.searching, "text": self.query, "count": len(self.results())}]}
        if ax == "iphone-inbox.state":   # unit S8.13: the tap's open handed on past the click (InboxPhoneOpenAsk): pending, then empty
            self.state_reads += 1
            self.pend_reads -= 1
            return {"ok": True, "rows": [{"ax": ax, "open_pending": MAILS[self.focus] if self.pend_reads >= 0 else ""}]}
        return {"ok": False, "error": "no rows %s" % ax}

    def results(self):
        """The search's results for the typed text (the model's own three found mails)."""
        return ["s-0", "s-1", "s-2"] if self.searching and self.query else []

    def seen(self):
        """The list's seen height over the mail at its rest; nothing with the list on top (it is the stack itself)."""
        if not self.on_mail():
            return 0.0
        fold = SPACE_H - CUT - ROOM - GRIP + (60.0 if self.has("fold-misplaced") else 0.0)
        h = {"down": 40.0 if self.has("list-above-mail") else 0.0, "fold": fold, "full": SPACE_H - ROOM - GRIP}[self.rest]
        return h

    def drawn(self):
        """`rows iphone-duo.drawn` of the stand-in (DuoPanesDrawn) as the design asks: the list on top drawn once with its whole head and its
        foot; over an open mail the list only when raised, the mail's top row keys. Broken copies: the inbox again, its head drawn nowhere."""
        items = []
        def add(half, ax, word):
            items.append({"half": half, "id": ax, "word": word})
        on_mail = self.on_mail()
        if not on_mail or self.seen() > 0:
            add("list", "iphone-inbox", "inbox")
            if not on_mail and not self.has("upright-no-head"):   # the list on top draws its whole head (listHalf false)
                for ax, word in (("iphone-inbox.title", "title"), ("iphone-inbox.select", "Select"), ("iphone-inbox.filter", "Filter")):
                    add("list", ax, word)
        for ax, word in (("iphone-inbox.key.way-out", "Mailboxes"), ("iphone-inbox.key.field", "field"), ("iphone-inbox.key.field-key", "Compose")):
            add("list", ax, word)
        if not on_mail and self.has("upright-inbox-twice"):
            add("reader", "iphone-inbox", "inbox")
        if on_mail:
            for ax in ("iphone-thread.key.act", "iphone-thread.key.snooze"):
                add("top", ax, ax)
        return {"ax": "iphone-duo.drawn", "arrangement": UPRIGHT, "reader": "iphone-thread" if on_mail else "iphone-inbox",
                "empty_readers": 0, "accounts": 0 if getattr(self, "no_accounts", False) else len(MAILS), "items": items}

    def frame(self):
        return {"ax": "iphone-frame.state", "arrangement": UPRIGHT,
                "space_w": SPACE_W, "space_h": SPACE_H, "input_space": "%dx%d" % (SPACE_W, SPACE_H),
                "mode": "column" if self.has("side-column") else "foot", "stack_builds": getattr(self, "builds", 1),
                "scale": 0.86 if self.has("scaled-space") else 1.0, "scale_ok": not self.has("scaled-space")}

    def state(self):
        split = not self.has("stack-instead")
        if self.has("reset-forgets-boxes") and getattr(self, "reset_unredrawn", False):
            return {"ax": "iphone-duo-upright.state", "arrangement": UPRIGHT, "surface": "iphone-inbox", "split": False, "mail_y": 0.0, "mail_h": 0.0,
                    "mail_w": 0.0, "list_y": 0.0, "list_h": 0.0, "list_w": 0.0, "column_w": 0.0, "edge": "", "mail_id": "", "selected": MAILS[self.focus],
                    "top": self.top}
        on_mail, seen = self.on_mail(), self.seen()
        room = ROOM + (GRIP if on_mail else 0.0)
        mail_h = SPACE_H - room - (seen if self.has("mail-short") else 0.0)
        list_h = room + seen
        list_y = SPACE_H - list_h
        w = SPACE_W - (120.0 if self.has("side-column") else 0.0)
        mail_w = w - 200.0 if self.has("mail-narrow") else w
        stuck = self.has("second-pick-stuck") and on_mail
        top_mail = self.top[7:-1] if on_mail else None
        # the open mail (ThreadPhoneState.target): a mail of another tab by its own id; the first tab's by the focus; none with the list on top
        mail = (MAILS[0] if stuck else (top_mail if top_mail not in MAILS else MAILS[self.focus])) if on_mail else ""
        if not on_mail and self.has("mail-id-is-the-focus"):
            mail = MAILS[self.focus]   # TR2b: the app's own row since cde5cc77c (target falls back to the focused row), as the device served it
        return {"ax": "iphone-duo-upright.state", "arrangement": UPRIGHT, "surface": "iphone-inbox",
                "split": split, "mail_y": 0.0, "mail_h": mail_h, "mail_w": mail_w, "list_y": list_y, "list_h": list_h, "list_w": w,
                "column_w": 120.0 if self.has("side-column") else 0.0, "edge": "trailing" if self.has("side-column") else "",
                "mail_id": mail, "selected": MAILS[self.focus], "top": self.top if on_mail else "inbox",
                "mail_on_top": on_mail, "rise": seen, "rise_rest": self.rest if on_mail else "full", "rise_moving": False,
                "rise_places": ["down", "fold", "full"], "list_top_y": list_y + (GRIP if on_mail else 0.0), "field_y": SPACE_H - ROOM, "cut_y": CUT,
                "rise_list": "results" if (self.searching and on_mail and not self.has("results-not-the-list")) else "list",
                "field_surface": ("iphone-thread" if on_mail and seen <= 40.0 else ("iphone-search" if self.searching else "iphone-inbox"))}


class _H(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            try:
                req = json.loads(line.decode())
                rep = self.server.model.handle(req["verb"], req.get("args", []))
            except Exception as e:  # a model bug must show as a refused request
                rep = {"ok": False, "error": "model: %s" % e}
            self.wfile.write((json.dumps(rep) + "\n").encode())


class _S(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def with_fake(model, fn):
    d = tempfile.mkdtemp(prefix="duoupfake")
    # the stand-in's socket is bound and reached by its name inside its own folder: a TMPDIR deep in a working copy passes the 104 bytes a Unix
    # socket's path may hold (the duo-empty unit, 24 Nov: TMPDIR under _captures/ gave "AF_UNIX path too long")
    here = os.getcwd()
    os.chdir(d)
    srv = _S("whoosh.sock", _H)
    srv.model = model
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r = None
    try:
        r = Rig(".").connect()
        return fn(r)
    finally:
        if r is not None and r.s is not None:
            r.s.close()
        srv.shutdown()
        srv.server_close()
        os.chdir(here)
        for n in os.listdir(d):
            os.unlink(os.path.join(d, n))
        os.rmdir(d)


def selftest():
    """The base model: every case passes. Each mutant: its own case goes red. A stand-in that left the welcome up is NOT JUDGED, not red."""
    CEILING[0] = 0.2
    bad = 0
    base = with_fake(Model(set()), lambda r: run_checks(r))
    line, f, u = summary(base)
    print("base model: " + line)
    if f or u:
        bad += 1
        for n, st, d in base:
            if st != "pass":
                print("  BASE %s %s: %s" % (st.upper(), n, d))
    print("| check | mutant | mutation | seen red |")
    print("|---|---|---|---|")
    for name, mut, words, _fn in CHECKS:
        res = with_fake(Model({mut}), lambda r, name=name: run_checks(r, only=lambda n: n == name))
        ok = name in [n for n, st, _d in res if st == "fail"]
        bad += 0 if ok else 1
        print("| %s | %s | %s | %s |" % (name, mut, words, ("red on %s" % name) if ok else "NOT RED (%s)" % res))
    # UNIT TR2b: the device's mail_id (the focused row with the list on top, cde5cc77c): the two "no mail opened" cases stay green on it,
    # and each still turns red when a mail is pushed (the opening, the close) with that mail_id served
    for name in ("list-whole-at-the-opening", "list-stays-across-a-close"):
        res = with_fake(Model({"mail-id-is-the-focus"}), lambda r, name=name: run_checks(r, only=lambda n: n == name))
        ok = res and res[0][1] == "pass"
        bad += 0 if ok else 1
        print("| %s | mail-id-is-the-focus | the device's mail_id (the focused row) with no mail open: GREEN | %s |" % (name, "green" if ok else "NOT GREEN (%s)" % res))
    for name, mut in (("list-whole-at-the-opening", "opening-opens-a-mail"), ("list-stays-across-a-close", "close-opens-a-mail")):
        res = with_fake(Model({"mail-id-is-the-focus", mut}), lambda r, name=name: run_checks(r, only=lambda n: n == name))
        ok = res and res[0][1] == "fail"
        bad += 0 if ok else 1
        print("| %s | %s with the focused row served | a mail pushed: RED | %s |" % (name, mut, ("red on %s" % name) if ok else "NOT RED (%s)" % res))
    # the 16:2x run's cause (the four reds at once): the reset cleared the drawn halves' boxes and nothing wrote them again
    res = with_fake(Model({"reset-forgets-boxes"}), lambda r: run_checks(r, only=lambda n: n == "arrangement-is-upright"))
    ok = res[0][1] == "fail"
    bad += 0 if ok else 1
    print("| arrangement-is-upright | reset-forgets-boxes | `fixture reset` clears the boxes of halves that stay drawn | %s |" % ("red on arrangement-is-upright" if ok else "NOT RED (%s)" % res))
    m = Model({"scaled-space"})
    res = with_fake(m, lambda r: run_checks(r, only=lambda n: n == "first-lines-clear-of-the-top"))
    nj = res[0][1] == "unjudged" and "scale_ok false" in res[0][2]
    bad += 0 if nj else 1
    print("| first-lines-clear-of-the-top | scaled-space | a scaled stand-in space: NOT JUDGED with its reason, never a verdict | %s |" % (
        "NOT JUDGED, reason named" if nj else "NOT RED (%s)" % res))
    m = Model(set())
    m.welcome = True
    res = with_fake(m, lambda r: run_checks(r, only=lambda n: n == "arrangement-is-upright"))
    nj = res[0][1] == "unjudged" and "RIG_LEAVE_WELCOME" in res[0][2]
    bad += 0 if nj else 1
    print("| arrangement-is-upright | welcome-up | the app stayed on the welcome: NOT JUDGED with the remedy | %s |" % ("red (NOT JUDGED, remedy named)" if nj else "NOT RED"))
    # unit S8.13: a click on a list line returns once the inbox's state reads no open pending (journeys/lib/ctl.py's rule), 2 s at most
    m = Model(set())
    m.pend_n = 3
    with_fake(m, lambda r: r.click("iphone-inbox.list.row.1"))
    ok = m.state_reads == 4
    bad += 0 if ok else 1
    print("| (the client) | open-pending | a list line's click returns while its open is pending | %s |" % (
        "waits: 3 reads pending, the 4th empty" if ok else "NOT WAITED (%d state reads)" % m.state_reads))
    m, keep = Model(set()), OPEN_WAIT_S
    m.pend_n = 10 ** 9
    globals()["OPEN_WAIT_S"] = 0.05
    began = time.time()
    try:
        with_fake(m, lambda r: r.click("iphone-inbox.list.row.1"))
    finally:
        globals()["OPEN_WAIT_S"] = keep
    ok = m.state_reads > 1 and time.time() - began < 1.0
    bad += 0 if ok else 1
    print("| (the client) | open-never-ends | the wait has no bound | %s |" % ("bounded (%d reads)" % m.state_reads if ok else "NOT BOUNDED (%d reads)" % m.state_reads))
    m = Model(set())
    with_fake(m, lambda r: r.click("iphone-inbox.tabs.0"))
    ok = m.state_reads == 0
    bad += 0 if ok else 1
    print("| (the client) | every-click-waits | another control's click waits too | %s |" % ("no read" if ok else "READ %d times" % m.state_reads))
    print("selftest: %s" % ("every check seen red on its mutant" if not bad else "%d problem(s)" % bad))
    return 1 if bad else 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    try:
        rig = Rig(os.environ.get("WHOOSH_SOCKET_DIR") or os.environ.get("D") or "").connect()
    except (Unreadable, OSError) as e:
        print("could not drive: %s" % e, file=sys.stderr)
        res = [(n, "unjudged", str(e)) for n, *_ in CHECKS]
    else:
        res = run_checks(rig)
    line, f, u = summary(res)
    for n, st, d in res:
        if st != "pass":
            print("  %s %s: %s" % (st.upper(), n, d), file=sys.stderr)
    print(line)
    return 1 if (f or u) else 0


if __name__ == "__main__":
    sys.exit(main())
