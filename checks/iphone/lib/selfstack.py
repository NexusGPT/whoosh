"""The runner's own cases for the ONE navigation stack (lib/onestack.py): R5 and R6 each red on a broken model tree, and the driven walk on a
stand-in phone (no app): green on the right one, red when Back on a page does nothing (the mutant `page-back-does-nothing`)."""
import time

import onestack
import routes

SURFACE = {"thread": "iphone-thread", "search": "iphone-search", "composer": "iphone-composer", "welcome": "iphone-welcome-accounts", "inbox": "iphone-inbox", "mailboxes": "iphone-mailboxes", "settings": "iphone-settings", "labels": "iphone-labels-contacts"}


class FakePhone:
    back_works = True    # the mutant sets False

    def __init__(self, lag_s=0.0, stuck=False, welcome=False):
        """lag_s: the surface word follows a screen change this late (red 1 of round 3); stuck: the word never follows a Back to Mailboxes;
        welcome: the phone starts on its first-launch welcome, where (as on the app, round 4) the last Back's word never reaches the router."""
        self.lag_s, self.stuck = lag_s, stuck or welcome
        self.send("fixture", "reset")
        if welcome:
            self.screen = self.shown = "welcome"

    def send(self, verb, *args):
        self.screen, self.settings, self.labels = "inbox", [], []
        self.shown, self.since = "inbox", 0.0
        return {"ok": True}

    def click(self, ax):
        pages = self.settings if self.screen == "settings" else self.labels
        if ax == "iphone-inbox.back":
            self.screen = "mailboxes"
        elif ax == "iphone-mailboxes.settings":
            self.screen = "settings"
        elif ax == "iphone-mailboxes.labels":
            self.screen = "labels"
        elif ax == "iphone-settings.row.sync":
            self.settings.append("sync")
        elif ax.startswith("iphone-labels-contacts.list.label."):
            self.labels.append("label")
        elif ax == "iphone-settings.done" or (ax == "iphone-labels-contacts.back" and not pages):
            self.screen, self.settings, self.labels = "mailboxes", [], []
        elif ax in ("iphone-settings.back", "iphone-labels-contacts.back") and self.back_works:
            pages.pop()

    def rows(self, ax):
        return {"iphone-inbox.list": [{"id": "msg-01"}], "iphone-settings.nav": [{"page": (self.settings or ["home"])[-1]}], "iphone-labels-contacts.labels": [{"id": "L1"}],
                "iphone-labels-contacts.page": [{"kind": (self.labels or ["list"])[-1]}]}.get(ax, [])

    def uistate(self):
        if self.screen != self.shown and not (self.stuck and self.screen == "mailboxes" and self.shown == "labels"):
            if not self.since:
                self.since = time.time()
            if time.time() - self.since >= self.lag_s:
                self.shown, self.since = self.screen, 0.0
        return {"surface": SURFACE[self.shown]}


def old_settled(ctl, probe, want):
    """The rule of round 3 before red 1 (two equal reads 0.1 s apart end the step), kept as the mutant that turns S11 red."""
    last = onestack.read_word(ctl, probe)
    for _ in range(20):
        time.sleep(0.1)
        now = onestack.read_word(ctl, probe)
        if now == last:
            return now
        last = now
    return last


def cases(c6):
    """[(id, case)]; `c6` is selfcases.c6_routes_source(drop, extra), which builds the model tree and runs the source cases."""
    def s8_extra_stack_is_red():
        v, d = c6(extra={"Sources/Features/PeoplePhone/Extra.swift": "struct E { var body: some View { NavigationStack(path: q) { F() } } }\n"})
        return ("PASS" if v == "FAIL" and "R5" in d else "FAIL"), "a second NavigationStack in Sources reads red: %s" % d

    def s9_orphan_pages_are_red():
        v, d = c6(extra={"Sources/Features/InboxPhone/ExtraRegistration.swift": 'PhoneRegistry.addPages(owner: "iphone-nowhere", read: { [] }) { p in G(p) }\n'})
        return ("PASS" if v == "FAIL" and "R6" in d else "FAIL"), "pages of an owner that is no screen read red: %s" % d

    def s10_walk_on_stand_in():
        rows = onestack.driven_cases(FakePhone())
        bad = [r for r in rows if r[1] != "PASS"]
        return ("PASS" if not bad else "FAIL"), "Settings > Sync > Back > Back and Labels > a label > Back > Back: %s" % (bad or [r[0] for r in rows])

    def s11_late_word_is_waited_for():
        rows = onestack.driven_cases(FakePhone(lag_s=0.5))
        bad = [r for r in rows if r[1] != "PASS"]
        return ("PASS" if not bad else "FAIL"), "the word follows each tap 0.5 s late, both walks pass: %s" % (bad or [r[0] for r in rows])

    def s12_word_that_never_comes_is_red():
        keep = onestack.WAIT_S
        onestack.WAIT_S = 1.0
        try:
            rows = {r[0]: r for r in onestack.driven_cases(FakePhone(stuck=True))}
        finally:
            onestack.WAIT_S = keep
        r = rows["D:labels-pages"]
        ok = r[1] == "FAIL" and "'iphone-labels-contacts']" in r[2]
        return ("PASS" if ok else "FAIL"), "the word never leaves Labels: the walk fails with the last word read: %s" % (r,)

    def s13_welcome_up_is_not_judged():
        rows = routes.driven_cases(FakePhone(welcome=True), [("InboxPhone", "iphone-inbox", None, ["iphone-mailboxes.all"])])
        ok = len(rows) >= 3 and all(r[1] == "NOT JUDGED" and "RIG_LEAVE_WELCOME=1" in r[2] for r in rows)
        return ("PASS" if ok else "FAIL"), "a phone on its welcome: every driven case NOT JUDGED with the remedy: %s" % [r[:2] for r in rows]

    return [("S13", s13_welcome_up_is_not_judged), ("S8", s8_extra_stack_is_red), ("S9", s9_orphan_pages_are_red), ("S10", s10_walk_on_stand_in),
            ("S11", s11_late_word_is_waited_for), ("S12", s12_word_that_never_comes_is_red)]


# MUTANTS of this module, merged into lib/selfcases.py MUTANTS: name -> (the case it turns red, (object, attribute, broken value))
MUTANTS = {"welcome-not-looked-at": ("S13", (onestack, "welcome_up", lambda ctl: None)),
           "page-back-does-nothing": ("S10", (FakePhone, "back_works", False)),
           "stops-on-agreement": ("S11", (onestack, "wait_for", old_settled)),
           "reports-the-wanted-word": ("S12", (onestack, "wait_for", lambda ctl, probe, want: want)),
           "stack-scan-skips-features": ("S8", (onestack, "stack_openers", lambda root: [onestack.ROOT_STACK + ":1"]))}
