#!/usr/bin/env python3
"""
leftopener: unit LV1, the opened Duo's left half shows the page that opened the screen (the lead's continuity table of 29 Nov, rule 2), the
touch in that half that never goes deeper than the right half (the cut), and what a close keeps (rule 4). Driven through the control socket.

    RIG_SPACE=951x669 WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/leftopener-check.py
    python3 checks/leftopener-check.py --selftest     a stand-in phone, no app: every case clean, then once per MUTANT; exit 0 only when each is red

Prints `N checks, F failed, U not judged` last; exit 1 when F or U is above 0. The space is the rig's input; the close and the opening are the
socket's `layout space 466x678` and `layout space 951x669` (PhoneLayoutVerb), `layout space launch` at the end of each case that changes it.
Reads no file. The opener's touch is played by its two doors, `iphone-duo.pane.opener.touch` and `.touch-end`, which call the two functions its
gesture calls (DuoPanesOpener.touchBegan, touchEnded): a socket click is no finger, so the lead's finger runs and films judge the touch itself.

Ids read: rows iphone-duo.panes (left, right, opener, opener_cuts, opener_idle_touches, menus_drawn, confirms_drawn), iphone-root.stack (shown,
log), iphone-settings.nav (page, depth), iphone-people.people, iphone-people.contact (addresses), iphone-labels-contacts.labels,
iphone-labels-contacts.page (kind, depth, label_id), iphone-inbox.state (filter_menu, selecting, selected_words), iphone-search.state (text),
iphone-frame.undo (outline), iphone-frame.state (arrangement, top_keys).
"""
import json
import os
import socket
import socketserver
import sys
import tempfile
import threading
import time

WAIT_S, STEP_S = 5.0, 0.1   # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md)
PUSH_S = 0.35               # PHONE_PUSH_MS (docs/CONSTANTS.md): the opener's flag outlives a touch's end by one push's time
CLOSED, OPENED = "466x678", "951x669"
TWO = "two-panes"
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md)"
REMEDY_SPACE = "the launch space does not hold the two panes: run with RIG_SPACE=951x669"
PANES, STACK, FRAME = "iphone-duo.panes", "iphone-root.stack", "iphone-frame.state"
TOUCH, TOUCH_END = "iphone-duo.pane.opener.touch", "iphone-duo.pane.opener.touch-end"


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
            raise Unreadable("no phone app socket at %r (run it under scripts/iphone-rig.sh with RIG_SPACE=951x669)" % self.path)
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
        return self.send("click", ax)

    def type(self, text):
        return self.send("type", text)

    def space(self, s):
        return self.send("layout", "space", s)

    def rows(self, ax):
        return self.send("rows", ax).get("rows", [])

    def one(self, ax):
        got = self.rows(ax)
        if len(got) != 1:
            raise Unreadable("rows %s: wanted one row, got %d" % (ax, len(got)))
        return got[0]

    def surface(self):
        return str(self.send("uistate").get("state", {}).get("surface", ""))


def until(fn, want, ceiling=WAIT_S):
    """Reads `fn` until it answers `want`, up to a ceiling; the last read is returned."""
    end = time.time() + ceiling
    while True:
        got = fn()
        if got == want or time.time() > end:
            return got
        time.sleep(STEP_S)


CHECKS = []   # (name, mutant key, mutation words, fn)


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
        finally:
            try:
                rig.space("launch")
            except Unreadable:
                pass
    return out


def summary(res):
    f = sum(1 for r in res if r[1] == "fail")
    u = sum(1 for r in res if r[1] == "unjudged")
    return "%d checks, %d failed, %d not judged" % (len(res), f, u), f, u


# ---- helpers ------------------------------------------------------------------------------------------------------------------

def start(r):
    """The app reset, two panes drawn, Mailboxes on the right (the stack's root): or NOT JUDGED with the remedy."""
    if "welcome" in r.surface():
        raise Unreadable(REMEDY_WELCOME)
    r.send("fixture", "reset")
    r.space(OPENED)
    if until(lambda: r.one(FRAME).get("arrangement"), TWO) != TWO:
        raise Unreadable(REMEDY_SPACE)
    until(lambda: r.one(PANES).get("drawn"), True)
    r.click("iphone-inbox.back")   # the inbox's Back: Mailboxes is the stack's top (an empty path)
    until(lambda: depth(r), 0)


def halves(r):
    p = r.one(PANES)
    return p.get("right"), p.get("left"), p.get("opener")


def depth(r):
    return len(r.one(STACK).get("shown") or [])


def touched(r, ax):
    """A touch in the opener: its start, the row's act, its end (the two doors stand for the finger; module doc)."""
    r.click(TOUCH)
    r.click(ax)
    r.click(TOUCH_END)


def settle(r, read, ceiling=PUSH_S * 3 + 0.5):
    """The flag's life ends (one push's time after the touch's end): the read after it."""
    time.sleep(ceiling)
    return read()


def settings_accounts(r):
    start(r)
    r.click("iphone-mailboxes.settings")
    until(lambda: halves(r)[0], "iphone-settings")
    r.click("iphone-settings.row.accounts")
    return until(lambda: halves(r), ("iphone-settings", "opener", "iphone-settings"))


def people_first(r):
    start(r)
    r.click("iphone-mailboxes.people")
    until(lambda: halves(r)[0], "iphone-people")
    people = r.rows("iphone-people.people")
    if len(people) < 2:
        raise Unreadable("the fixture lists %d people; two are needed" % len(people))
    r.click(people[0]["ax"])
    until(lambda: halves(r)[2], "iphone-people")
    return people


def a_label(r):
    start(r)
    r.click("iphone-mailboxes.labels")
    until(lambda: halves(r)[0], "iphone-labels-contacts")
    labels = r.rows("iphone-labels-contacts.labels")
    if len(labels) < 2:
        raise Unreadable("the fixture lists %d labels; two are needed" % len(labels))
    r.click(labels[0]["ax"])
    until(lambda: r.one("iphone-labels-contacts.page").get("kind"), "label")
    return labels


def mail_beside_the_list(r):
    start(r)
    r.click("iphone-mailboxes.all")
    until(lambda: halves(r)[0], "iphone-inbox")
    r.click("iphone-inbox.list.row.0")
    until(lambda: halves(r)[:2], ("iphone-thread", "list"))


# ---- the cases ----------------------------------------------------------------------------------------------------------------

@check("settings-page-has-settings-left", "page-left-mailboxes", "a page of Settings has Mailboxes on its left (today's rule)")
def _(r):
    return settings_accounts(r), ("iphone-settings", "opener", "iphone-settings")


@check("right-half-goes-deeper", "right-touch-cut", "a row pressed in the RIGHT half replaces its page instead of going one level deeper")
def _(r):
    a_label(r)   # the label page in the right half, Labels left (the opener)
    d0 = depth(r)
    r.click("iphone-labels-contacts.label.mail")   # a row of the right half's page, no touch in the opener: one level deeper, as today
    return until(lambda: depth(r), d0 + 1), d0 + 1


@check("settings-touch-replaces", "settings-touch-appends", "a row touched in the opener goes one level deeper than the right half")
def _(r):
    settings_accounts(r)
    d0, c0 = depth(r), r.one(PANES).get("opener_cuts")
    touched(r, "iphone-settings.row.sync")
    got = until(lambda: (r.one("iphone-settings.nav").get("page"), halves(r)[2], depth(r), r.one(PANES).get("opener_cuts")),
                ("sync", "iphone-settings", d0, c0 + 1))
    return got, ("sync", "iphone-settings", d0, c0 + 1)


@check("new-page-made-once", "new-page-made-twice", "the touched row's page is built twice (the cut gave it a new token)")
def _(r):
    settings_accounts(r)
    n0 = len(r.one(STACK).get("log") or [])
    touched(r, "iphone-settings.row.sync")
    until(lambda: r.one("iphone-settings.nav").get("page"), "sync")
    log = settle(r, lambda: r.one(STACK).get("log") or [])
    built = [e for e in log[n0:] if "built iphone-settings.page" in json.dumps(e)]
    return len(built), 1


@check("people-touch-replaces", "people-touch-appends", "a person touched in the opener goes one level deeper")
def _(r):
    people = people_first(r)
    d0 = depth(r)
    touched(r, people[1]["ax"])
    want = (people[1]["address"] in (r.one("iphone-people.contact").get("addresses") or []), "iphone-people", d0)
    got = until(lambda: (people[1]["address"] in (r.one("iphone-people.contact").get("addresses") or []), halves(r)[2], depth(r)), (True, "iphone-people", d0))
    return got, (True, "iphone-people", d0)


@check("labels-touch-replaces", "labels-touch-appends", "a label touched in the opener goes one level deeper")
def _(r):
    labels = a_label(r)
    d0 = depth(r)
    touched(r, labels[1]["ax"])
    got = until(lambda: (r.one("iphone-labels-contacts.page").get("label_id"), halves(r)[2], depth(r)), (labels[1]["id"], "iphone-labels-contacts", d0))
    return got, (labels[1]["id"], "iphone-labels-contacts", d0)


@check("label-page-touch-replaces", "label-page-touch-appends", "a label page's row touched in the opener goes one level deeper")
def _(r):
    a_label(r)
    r.click("iphone-labels-contacts.label.mail")   # the label's mails, on the right; the label page stands left (the opener)
    until(lambda: r.one("iphone-labels-contacts.page").get("kind"), "mail")
    opener, d0 = halves(r)[2], depth(r)
    touched(r, "iphone-labels-contacts.label.mail")   # the same row again in the left copy: its act appends; the cut keeps the depth
    got = settle(r, lambda: (r.one("iphone-labels-contacts.page").get("kind"), halves(r)[2], depth(r)))
    return got, ("mail", opener, d0)


@check("settings-ai-touch-replaces", "top-route-stays", "a Settings row touched under Settings AI on top leaves Settings AI on top (FL690)")
def _(r):
    start(r)
    r.click("iphone-mailboxes.settings")
    until(lambda: halves(r)[0], "iphone-settings")
    r.click("iphone-settings.row.decisions")   # Settings AI's door from Settings' home: a route over Settings
    until(lambda: halves(r), ("iphone-settings-ai", "opener", "iphone-settings"))
    touched(r, "iphone-settings.row.sync")   # a Settings row touched in the opener: its page is inserted under Settings AI
    want = ("sync", "iphone-settings", 2)   # Settings AI gone: the right half shows Sync, the opener's level (Settings) plus one
    return until(lambda: (r.one("iphone-settings.nav").get("page"), halves(r)[0], depth(r)), want), want


@check("decision-opener-changes-nothing", "decision-opener-drops-preview", "a decision page drawn in the opener changes the right half's preview")
def _(r):
    start(r)
    r.click("iphone-mailboxes.settings")
    until(lambda: halves(r)[0], "iphone-settings")
    r.click("iphone-settings.row.decisions")
    until(lambda: halves(r)[0], "iphone-settings-ai")
    pages = r.rows("iphone-settings-ai.decisions.pages")
    if not pages:
        raise Unreadable("Settings AI lists no decision page")
    r.click(pages[0]["ax"])
    read = lambda: (lambda d: (d.get("page"), d.get("preview"), d.get("preview_rows")))(r.one("iphone-settings-ai.decision"))
    before = until(lambda: read()[0], pages[0]["id"]) and read()
    r.click("iphone-settings-ai.decision.entry.1")   # the entry's page on the right: the decision page stands in the opener (its appear)
    beside = until(lambda: str(halves(r)[2]).startswith("iphone-settings-ai/"), True) and read()   # the opener is a page of Settings AI
    r.space(CLOSED)   # the opener's copy leaves (its leave)
    until(lambda: r.one(FRAME).get("arrangement"), "stack")
    after = settle(r, read)
    return (beside, after), (before, before)


@check("idle-touch-changes-nothing", "idle-touch-keeps-flag", "a touch that pushes nothing (a scroll) leaves a flag that cuts the next push")
def _(r):
    settings_accounts(r)
    d0, i0 = depth(r), r.one(PANES).get("opener_idle_touches")
    r.click(TOUCH)
    r.click(TOUCH_END)
    idle = settle(r, lambda: r.one(PANES).get("opener_idle_touches"))
    r.click("iphone-settings.row.sync")   # a later press with no touch: one level deeper, never cut
    return (idle, until(lambda: depth(r), d0 + 1)), (i0 + 1, d0 + 1)


@check("switch-touch-changes-nothing", "switch-touch-cuts", "a switch touched in the opener (People's VIPs) changes the stack")
def _(r):
    people_first(r)
    d0, c0 = depth(r), r.one(PANES).get("opener_cuts")
    touched(r, "iphone-people.vips")
    got = settle(r, lambda: (depth(r), r.one(PANES).get("opener_cuts"), halves(r)[2]))
    return got, (d0, c0, "iphone-people")


@check("shown-row-touch-changes-nothing", "shown-row-touch-cuts", "the row of the page already shown, touched in the opener, changes the stack")
def _(r):
    settings_accounts(r)
    d0, c0 = depth(r), r.one(PANES).get("opener_cuts")
    touched(r, "iphone-settings.row.accounts")
    got = settle(r, lambda: (depth(r), r.one(PANES).get("opener_cuts"), r.one("iphone-settings.nav").get("page")))
    return got, (d0, c0, "accounts")


@check("add-account-from-mailboxes", "add-account-left-list", "add account opened from Mailboxes has the list on its left")
def _(r):
    start(r)
    r.click("iphone-mailboxes.chip.more")
    return until(lambda: halves(r), ("iphone-add-account", "mailboxes", "iphone-mailboxes")), ("iphone-add-account", "mailboxes", "iphone-mailboxes")


@check("add-account-from-settings", "add-account-left-mailboxes", "add account opened from Settings has Mailboxes on its left")
def _(r):
    start(r)
    r.click("iphone-mailboxes.settings")
    until(lambda: halves(r)[0], "iphone-settings")
    r.click("iphone-settings.row.add-account")
    return until(lambda: halves(r), ("iphone-add-account", "opener", "iphone-settings")), ("iphone-add-account", "opener", "iphone-settings")


@check("files-page-has-the-mail-left", "files-left-list", "the mail's Files page has the list on its left")
def _(r):
    mail_beside_the_list(r)
    r.click("iphone-thread.files")
    return until(lambda: halves(r)[:2], ("iphone-thread", "mail")), ("iphone-thread", "mail")


@check("menu-closed-at-the-close", "menu-left-raised", "the filter menu raised in the left list stands unseen after the close")
def _(r):
    mail_beside_the_list(r)
    r.click("iphone-inbox.filter")
    raised = until(lambda: (bool(r.one("iphone-inbox.state").get("filter_menu")), r.one(PANES).get("menus_drawn")), (True, 1))
    r.space(CLOSED)
    until(lambda: r.one(FRAME).get("arrangement"), "stack")
    return (raised, until(lambda: bool(r.one("iphone-inbox.state").get("filter_menu")), False)), ((True, 1), False)


@check("menu-kept-with-the-list-on-top", "menu-closed-on-the-list", "the filter menu raised over the list on top is closed by the close")
def _(r):
    start(r)
    r.click("iphone-mailboxes.all")
    until(lambda: halves(r)[0], "iphone-inbox")
    r.click("iphone-inbox.filter")
    until(lambda: bool(r.one("iphone-inbox.state").get("filter_menu")), True)
    r.space(CLOSED)
    until(lambda: r.one(FRAME).get("arrangement"), "stack")
    return settle(r, lambda: bool(r.one("iphone-inbox.state").get("filter_menu"))), True


@check("confirm-drawn-once", "confirm-drawn-twice", "the block confirm is drawn in both halves")
def _(r):
    mail_beside_the_list(r)
    r.click("iphone-inbox.list.row.0.press")
    r.click("iphone-inbox.peek.block")
    return until(lambda: r.one(PANES).get("confirms_drawn"), 1), 1


@check("search-words-kept", "search-words-lost", "the search's typed words are gone after a close and an opening")
def _(r):
    start(r)
    r.click("iphone-mailboxes.all")
    until(lambda: halves(r)[0], "iphone-inbox")
    r.click("iphone-search.open")
    r.type("invoice")
    until(lambda: r.one("iphone-search.state").get("text"), "invoice")
    r.space(CLOSED)
    closed = until(lambda: (r.one(FRAME).get("arrangement"), r.one("iphone-search.state").get("text")), ("stack", "invoice"))
    r.space(OPENED)
    opened = until(lambda: (r.one(FRAME).get("arrangement"), r.one("iphone-search.state").get("text")), (TWO, "invoice"))
    return (closed, opened), (("stack", "invoice"), (TWO, "invoice"))


@check("selection-kept", "selection-lost", "a selection is lost at a close or an opening")
def _(r):
    start(r)
    r.click("iphone-mailboxes.all")
    until(lambda: halves(r)[0], "iphone-inbox")
    r.click("iphone-inbox.select")
    r.click("iphone-inbox.list.row.0.tick")
    words = until(lambda: r.one("iphone-inbox.state").get("selected_words"), "1 selected")
    r.space(CLOSED)
    closed = until(lambda: r.one("iphone-inbox.state").get("selected_words"), words)
    r.space(OPENED)
    opened = until(lambda: r.one("iphone-inbox.state").get("selected_words"), words)
    return (words, closed, opened), ("1 selected", "1 selected", "1 selected")


@check("undo-moves-to-the-closed-screen", "undo-lost-at-the-close", "the undo capsule leaves with the half that closes")
def _(r):
    start(r)
    r.click("iphone-mailboxes.all")
    until(lambda: halves(r)[0], "iphone-inbox")
    r.click("iphone-inbox.select")
    r.click("iphone-inbox.list.row.0.tick")
    r.click("iphone-inbox.selection.archive")
    first = until(lambda: len(r.rows("iphone-frame.undo")) > 0, True)
    o1 = r.rows("iphone-frame.undo")[0].get("outline", 0) if first else -1
    r.space(CLOSED)
    until(lambda: r.one(FRAME).get("arrangement"), "stack")
    time.sleep(0.5)
    rows = r.rows("iphone-frame.undo")
    o2 = rows[0].get("outline", 0) if rows else -1
    return (first, bool(rows), o2 > o1), (True, True, True)


@check("closed-inbox-keeps-its-top-keys", "top-keys-cleared", "after a close with the list on top, the closed inbox's top keys are empty (FL686)")
def _(r):
    start(r)
    r.click("iphone-mailboxes.all")
    until(lambda: halves(r)[0], "iphone-inbox")
    r.space(CLOSED)
    until(lambda: r.one(FRAME).get("arrangement"), "stack")
    return settle(r, lambda: len(r.one(FRAME).get("top_keys") or []) > 0), True


# ---- the self-test: a stand-in phone that plays the code's rules (DuoPanesOpener, DuoPanesActs.left, PhonePanes.levelAbove) ----------------

MUTANTS = {name: words for name, words in [(m, w) for _n, m, w, _f in CHECKS]}


class Model:
    """The phone's stack as items (route, owner, page), the opener's rule and the cut, the inbox's flags, the search and the undo."""
    LEVEL_ABOVE = {"iphone-inbox": "iphone-mailboxes", "iphone-thread": "iphone-inbox", "iphone-settings": "iphone-mailboxes",
                   "iphone-labels-contacts": "iphone-mailboxes", "iphone-people": "iphone-mailboxes"}

    def __init__(self, mut=None):
        self.mut = mut
        self.reset()

    def m(self, name):
        return self.mut == name

    def reset(self):
        self.routes, self.pages = [], {}
        self.space, self.cuts, self.idle, self.touched, self.log = OPENED, 0, 0, 0.0, []
        self.filter, self.block, self.selecting, self.selected, self.search, self.undo_at = False, False, False, 0, None, None
        self.tokens, self.next = [], 1
        self.vips = False
        self.preview = "ready"

    def items(self):
        out = []
        for r in self.routes:
            out.append(("route", r, None))
            out += [("page", r, p) for p in self.pages.get(r, [])]
        return out

    def keys(self):
        return [(k, o, p) for k, o, p in self.items()]

    def assign(self):
        keys = self.keys()
        common = 0
        while common < len(keys) and common < len(self.tokens) and keys[common] == self.tokens[common][0]:
            common += 1
        new = self.tokens[:common]
        for k in keys[common:]:
            new.append((k, self.next)); self.next += 1
            self.log.append({"built": "built %s #%d" % (k[1] + ".page" if k[0] == "page" else k[1], self.next - 1)})
        self.tokens = new

    def two(self):
        return self.space == OPENED

    def top(self):
        it = self.items()
        return it[-1] if it else None

    def right(self):
        t = self.top()
        return t[1] if t else "iphone-mailboxes"

    def opener(self):
        it = self.items()
        if not self.two() or not it or self.search is not None and self.search[0]:
            return None
        t = it[-1]
        if t[0] == "route" and (t[1] in self.LEVEL_ABOVE or t[1] == "iphone-inbox"):
            return None
        if self.m("page-left-mailboxes") and t[0] == "page" and t[1] != "iphone-thread":
            return None
        return it[-2] if len(it) >= 2 else ("mailboxes", "iphone-mailboxes", None)

    def left(self):
        o = self.opener()
        if o is not None:
            if o[0] == "mailboxes":
                return "list" if self.m("add-account-left-list") else "mailboxes"
            if o[0] == "route" and o[1] == "iphone-thread":
                return "list" if self.m("files-left-list") else "mail"
            if self.m("add-account-left-mailboxes") and self.top()[1] == "iphone-add-account":
                return "mailboxes"
            return "opener"
        t = self.top()
        if t is None:
            return "list"
        above = self.LEVEL_ABOVE.get(t[1]) if t[0] == "route" else None
        return "mailboxes" if above == "iphone-mailboxes" else "list"

    def served_opener(self):
        o = self.opener()
        if o is None:
            return ""
        if o[0] == "mailboxes":
            return "iphone-mailboxes"
        return o[1] if o[0] == "route" else "%s/%s" % (o[1], o[2])

    def push_page(self, owner, page, append_always=True):
        before = self.keys()
        pages = self.pages.setdefault(owner, [])
        if not append_always and pages and pages[-1] == page:
            return
        pages.append(page)
        self.after_push(before)

    def push_route(self, route):
        before = self.keys()
        self.routes.append(route)
        self.after_push(before)

    def after_push(self, before):
        self.assign()
        if self.m("right-touch-cut") and not self.touched:
            self.touched = time.time()   # the broken copy: a press with no touch in the opener is cut too
        if not self.touched or self.m("settings-touch-appends") or self.m("people-touch-appends") and self.top()[1] == "iphone-people" \
                or self.m("labels-touch-appends") and self.top()[1] == "iphone-labels-contacts" and self.top()[2] != "mail" \
                or self.m("label-page-touch-appends") and self.top()[2] == "mail":
            if self.touched and not self.m("idle-touch-keeps-flag"):
                self.touched = 0.0
            return
        now = self.keys()
        self.touched = 0.0
        if len(before) >= 2 and len(now) == len(before) + 1 and now[-1] == before[-1] and now[-1][0] == "route":
            if not self.m("top-route-stays"):
                self.routes.remove(now[-1][1]); self.assign(); self.cuts += 1
            return
        if len(now) != len(before) + 1 or now[:len(before)] != before or len(before) < 2:
            return
        gone = before[-1]
        if not self.m("new-page-made-twice"):
            i = max(i for i, (k, _t) in enumerate(self.tokens) if k == gone)
            self.tokens.pop(i)
        if gone[0] == "page":
            self.pages[gone[1]].remove(gone[2])
        else:
            self.routes.remove(gone[1])
        self.assign()
        self.cuts += 1

    def row(self, ax):
        if ax == PANES:
            menus = 1 if self.filter else 0
            return [{"drawn": self.two(), "left": self.left(), "right": self.right(), "opener": self.served_opener(), "opener_cuts": self.cuts,
                     "opener_idle_touches": self.idle, "menus_drawn": menus, "confirms_drawn": (2 if self.m("confirm-drawn-twice") else 1) if self.block else 0}]
        if ax == STACK:
            return [{"shown": [k[1] for k in self.keys()], "log": list(self.log)}]
        if ax == FRAME:
            list_top = self.top() == ("route", "iphone-inbox", None)
            return [{"arrangement": TWO if self.two() else "stack", "top_keys": [] if self.m("top-keys-cleared") or not list_top else ["iphone-inbox.select"]}]
        if ax == "iphone-settings-ai.decisions.pages":
            return [{"ax": "iphone-settings-ai.decisions.page.d1", "id": "d1"}]
        if ax == "iphone-settings-ai.decision":
            return [{"page": "d1", "preview": self.preview, "preview_rows": 2 if self.preview == "ready" else 0}]
        if ax == "iphone-settings.nav":
            p = self.pages.get("iphone-settings", [])
            return [{"page": p[-1] if p else "home", "depth": len(p)}]
        if ax == "iphone-people.people":
            return [{"ax": "iphone-people.list.person.%d" % i, "address": "p%d@example.com" % i} for i in range(3)]
        if ax == "iphone-people.contact":
            p = self.pages.get("iphone-people", [])
            return [{"addresses": [p[-1]]}] if p else []
        if ax == "iphone-labels-contacts.labels":
            return [{"ax": "iphone-labels-contacts.list.label.l%d" % i, "id": "l%d" % i} for i in range(3)]
        if ax == "iphone-labels-contacts.page":
            p = self.pages.get("iphone-labels-contacts", [])
            last = p[-1] if p else None
            return [{"kind": "mail" if last == "mail" else ("label" if last else "list"), "depth": len(p),
                     "label_id": next((x for x in reversed(p) if x != "mail"), None)}]
        if ax == "iphone-inbox.state":
            return [{"filter_menu": ["Unread"] if self.filter else [], "selecting": self.selecting,
                     "selected_words": "%d selected" % self.selected if self.selecting else ""}]
        if ax == "iphone-search.state":
            return [{"text": self.search[1] if self.search else ""}]
        if ax == "iphone-frame.undo":
            if self.undo_at is None:
                return []
            return [{"outline": min(1.0, (time.time() - self.undo_at) / 5.0)}]
        raise KeyError(ax)

    def click(self, ax):
        if ax == TOUCH:
            self.touched = self.touched or time.time()
            return True
        if ax == TOUCH_END:
            mark = self.touched
            if mark:
                def later():
                    time.sleep(PUSH_S)
                    if self.touched == mark and not self.m("idle-touch-keeps-flag"):
                        self.idle += 1; self.touched = 0.0
                threading.Thread(target=later, daemon=True).start()
            return True
        if ax == "iphone-inbox.back":
            self.routes, self.pages = [], {}; self.assign(); return True
        if ax == "iphone-mailboxes.settings":
            self.push_route("iphone-settings"); return True
        if ax == "iphone-mailboxes.people":
            self.push_route("iphone-people"); return True
        if ax == "iphone-mailboxes.labels":
            self.push_route("iphone-labels-contacts"); return True
        if ax == "iphone-mailboxes.all":
            self.routes, self.pages = ["iphone-inbox"], {}; self.assign(); return True
        if ax == "iphone-mailboxes.chip.more" or ax == "iphone-settings.row.add-account":
            self.push_route("iphone-add-account"); return True
        if ax == "iphone-settings.row.decisions":
            self.push_route("iphone-settings-ai"); return True
        if ax == "iphone-settings-ai.decisions.page.d1":
            self.push_page("iphone-settings-ai", "decision(d1)"); return True
        if ax == "iphone-settings-ai.decision.entry.1":
            if self.m("decision-opener-drops-preview"):
                self.preview = "none"
            self.push_page("iphone-settings-ai", "entry(d1)"); return True
        if ax.startswith("iphone-settings.row."):
            page = ax.rsplit(".", 1)[1]
            if self.m("shown-row-touch-cuts") and self.touched:
                self.pages.setdefault("iphone-settings", []).append(page); self.cuts += 1; return True
            self.push_page("iphone-settings", page, append_always=False)
            return True
        if ax.startswith("iphone-people.list.person."):
            self.push_page("iphone-people", "p%s@example.com" % ax.rsplit(".", 1)[1]); return True
        if ax == "iphone-people.vips":
            self.vips = not self.vips
            if self.m("switch-touch-cuts"):
                self.cuts += 1
            return True
        if ax.startswith("iphone-labels-contacts.list.label."):
            self.push_page("iphone-labels-contacts", ax.rsplit(".", 1)[1]); return True
        if ax == "iphone-labels-contacts.label.mail":
            self.push_page("iphone-labels-contacts", "mail"); return True
        if ax == "iphone-inbox.list.row.0":
            self.routes = ["iphone-inbox", "iphone-thread"]; self.assign(); return True
        if ax == "iphone-thread.files":
            self.push_page("iphone-thread", "files"); return True
        if ax == "iphone-inbox.filter":
            self.filter = not self.filter; return True
        if ax == "iphone-inbox.list.row.0.press":
            return True
        if ax == "iphone-inbox.peek.block":
            self.block = True; return True
        if ax == "iphone-search.open":
            self.search = [True, ""]; return True
        if ax == "iphone-inbox.select":
            self.selecting = True; return True
        if ax == "iphone-inbox.list.row.0.tick":
            self.selected += 1; return True
        if ax == "iphone-inbox.selection.archive":
            self.undo_at = time.time(); return True
        return False

    def type(self, text):
        if self.search is not None:
            self.search[1] += text

    def set_space(self, s):
        s = OPENED if s == "launch" else s
        if s == CLOSED and self.two():
            if self.top() != ("route", "iphone-inbox", None) and not self.m("menu-left-raised"):
                self.filter = False
            if self.m("menu-closed-on-the-list"):
                self.filter = False
            if self.m("search-words-lost") and self.search:
                self.search[1] = ""
            if self.m("selection-lost"):
                self.selected = 0
            if self.m("undo-lost-at-the-close"):
                self.undo_at = None
        self.space = s


def serve(model, sock_dir):
    path = os.path.join(sock_dir, "whoosh.sock")

    class H(socketserver.StreamRequestHandler):
        def handle(self):
            for line in self.rfile:
                q = json.loads(line.decode())
                v, a = q.get("verb"), q.get("args", [])
                try:
                    if v == "rows":
                        out = {"ok": True, "rows": model.row(a[0])}
                    elif v == "click":
                        out = {"ok": model.click(a[0])}
                        if not out["ok"]:
                            out["error"] = "nothing at %s" % a[0]
                    elif v == "type":
                        model.type(a[0]); out = {"ok": True}
                    elif v == "layout":
                        model.set_space(a[1]); out = {"ok": True}
                    elif v == "fixture":
                        model.reset(); out = {"ok": True}
                    elif v == "uistate":
                        out = {"ok": True, "state": {"surface": model.right()}}
                    else:
                        out = {"ok": False, "error": "verb %s" % v}
                except KeyError as e:
                    out = {"ok": False, "error": "no rows at %s" % e}
                self.wfile.write((json.dumps(out) + "\n").encode()); self.wfile.flush()

    srv = socketserver.ThreadingUnixStreamServer(path, H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def selftest():
    bad = 0

    def one(mut):
        d = tempfile.mkdtemp(prefix="leftopener-")
        srv = serve(Model(mut), d)
        try:
            return run_checks(Rig(d).connect())
        finally:
            srv.shutdown(); srv.server_close()

    clean = one(None)
    line, f, u = summary(clean)
    for name, verdict, detail in clean:
        if verdict != "pass":
            print("CLEAN %s: %s %s" % (name, verdict, detail))
    print("clean stand-in: " + line)
    bad += f + u
    print("broken copies of the stand-in (one mutant per case), each must turn its case red:")   # J3: the round's judge reads this word
    for name, mut, words, _fn in CHECKS:
        res = dict((n, v) for n, v, _d in one(mut))
        red = res.get(name) == "fail"
        others = sorted(n for n, v in res.items() if v != "pass" and n != name)
        print("%s %-40s %s%s" % ("RED  " if red else "NOT RED", mut, name, ("  (also red: %s)" % others) if others else ""))
        bad += 0 if red else 1
    total = 1 + len(CHECKS)
    print("%d checks, %d failed, 0 not judged" % (total, min(total, bad)))
    return 0 if bad == 0 else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    try:
        rig = Rig(os.environ.get("WHOOSH_SOCKET_DIR", "")).connect()
    except Unreadable as e:
        print("NOT JUDGED: %s" % e)
        print("%d checks, 0 failed, %d not judged" % (len(CHECKS), len(CHECKS)))
        sys.exit(1)
    res = run_checks(rig)
    for name, verdict, detail in res:
        print("%-8s %s: %s" % (verdict.upper(), name, detail))
    line, f, u = summary(res)
    print(line)
    sys.exit(1 if f or u else 0)


if __name__ == "__main__":
    main()
