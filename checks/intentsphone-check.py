#!/usr/bin/env python3
"""Intents (iPhone): Search my mail, New message to, a Focus filter on one account (screen 72; test rows IP-intents-1 and IP-intents-2; risks RI-41, RI-42).

Drives the RUNNING iPhone app in the simulator over the control socket ($WHOOSH_SOCKET_DIR) through journeys/lib. The acts are run by the socket's served verb
`fixture intent <act> <words...>` (Sources/Features/IntentsPhone/IntentsPhoneRig.swift): it builds the REAL intent and runs its `perform`, so the app does what
Siri or Shortcuts would make it do. Acts: `search-mail <words...>` · `new-message <address>` · `focus <account-id,...>|off`.
The verb's one served line is in _captures/intents/outside-owns.patch (the lead applies it; without it the verb answers "not served" and every case here is red).
Expected values come from fixtures/tests-j2.json (the search corpus), docs/design/fixtures/mac-main-sample.json (the accounts) and the test rows, never from a screen.
Run: WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh <phone .app> -- python3 checks/intentsphone-check.py      (RIG_LEAVE_WELCOME=1 and RIG_RUNTIME_ID as docs/IPHONE-DIGEST.md says)
Self-test (no app, no simulator): python3 checks/intentsphone-check.py --selftest   (every case red on its declared mutant; every broken-copy recipe applies to the source)
Prints the MUTANTS table then 'N checks, F failed, U not judged'; exit 1 when F > 0 or U > 0 (a check that could not run is not green).
The welcome: a test copy starts on it. This check leaves it through the flow's own controls; if the app is still on it, every case says NOT JUDGED and names the remedy.
Step ids are lowercase (`ip-intents-1`): journeys/lib/harness.py `declared_mutants` reads labels that start with a lowercase letter only.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.harness import run_journey, Journey, declared_mutants              # noqa: E402
from lib.ctl import Unreadable                                              # noqa: E402
from lib.fixture import ACCOUNT, write_arrival                              # noqa: E402
from lib.phonestart import leave_welcome, WELCOME                           # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "checks", "iphone", "lib"))
import composer_doors                                                        # noqa: E402  unit CD1: the new message's doors as a person has them

ID = "intentsphone"
TITLE = "Intents (iPhone): Search my mail, New message to, a Focus filter"
TARGET = "LOCAL"
PLATFORM = "iphone"
VISIBLE_OUTCOME = ("Search my mail for a word opens the search with that word and its results; New message to an address opens the composer as a new message "
                   "with that address in To; a Focus filter with one account lets that account's notice through and holds the other account's back")

CORPUS = os.path.join(ROOT, "fixtures", "tests-j2.json")
with open(CORPUS, encoding="utf-8") as _f:
    MAIL = json.load(_f)["messages"]
WORD, WORD2 = "quote", "invoice"          # the test row's word, and a second word that is not the first
KEPT, OTHER = "acc-01", "acc-04"          # the account the Focus filter keeps, and one it leaves out (test row IP-intents-2)
KEPT_NAME, OTHER_NAME = ACCOUNT[KEPT]["name"], ACCOUNT[OTHER]["name"]
assert KEPT_NAME != OTHER_NAME, "the two accounts must be told apart by name (the notice rows serve the name)"
ADDRESS = next(m["from"] for m in MAIL if m["id"] == "msg-01")      # a person the corpus holds; the intent's To
SEARCH, COMPOSER, LOCK = "iphone-search", "iphone-composer", "iphone-lock.notifications"
INTENT_DIR = os.path.join("Sources", "Features", "IntentsPhone")
SRC_ROOT = ROOT                           # the selftest points it at a damaged copy


def threads_with(word):
    """The conversations whose subject holds the word, in the corpus."""
    return {m["thread"] for m in MAIL if word in m["subject"].lower()}


def settle(s, read, want, secs=6.0):
    """Reads until the value is `want` or the ceiling: a screen's word follows an act by 0.1 s or more under load, so a step waits for the word it wants, never for two equal reads."""
    end, reads = time.monotonic() + secs, 0
    got = read()
    while got != want and time.monotonic() < end and reads < 80:
        if not getattr(s.j.ctl, "instant", False):
            time.sleep(0.15)
        got, reads = read(), reads + 1
    return got


def surface(s):
    """The surface the app is on. The welcome up is NOT JUDGED, with the remedy: a check cannot pop a screen from under it."""
    got = s.ctl.uistate().get("surface")
    if got == WELCOME:
        raise Unreadable("the welcome (%s) is up and the flow could not leave it: run the rig with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md)" % WELCOME)
    return got


def row(s, ax):
    rows = s.ctl.rows(ax)
    return rows[0] if rows else {}


def field_text(s):
    surface(s)
    return row(s, SEARCH + ".field").get("text")


def result_threads(s):
    surface(s)
    return {r["thread"] for r in s.ctl.rows(SEARCH + ".results")}


def covers(s, word):
    want, got = threads_with(word), result_threads(s)
    return bool(want) and want <= got


def to_of(s):
    surface(s)
    return row(s, COMPOSER + ".header").get("to")


def notice_accounts(s):
    surface(s)
    return [r["account"] for r in s.ctl.rows(LOCK)]


def arrival(name, account, subject):
    fields = {"id": name, "thread": "thr-" + name, "account": account, "from": "no-reply@intents-example.com", "sender": "Intents Sender",
              "subject": subject, "first_lines": "A notice for the Focus filter."}
    return write_arrival(name, fields)


def deliver(s, name, account):
    s.raw("fixture", "deliver", name, arrival(name, account, "Notice " + name), "eventsource")


def drive(j):
    s = j.step("ip-intents-1", "Search my mail, New message to")
    s._act(lambda: leave_welcome(s.j.ctl))      # a test copy starts on the welcome (docs/IPHONE-DIGEST.md): left through its own controls first
    s.raw("fixture", "reset")
    s.raw("fixture", "corpus", CORPUS)
    s.expect("starts-on-inbox", lambda: surface(s), "iphone-inbox")
    # Search my mail for "quote": the search opens, holds the word, shows the conversations of the corpus that carry it
    s.raw("fixture", "intent", "search-mail", WORD)
    s.expect("search-opens", lambda: settle(s, lambda: surface(s), SEARCH), SEARCH)
    s.expect("search-field-holds-words", lambda: settle(s, lambda: field_text(s), WORD), WORD)
    s.expect("search-shows-results", lambda: settle(s, lambda: covers(s, WORD), True), True)
    # the same act with other words, the search still open: the words are the act's, not a constant
    s.raw("fixture", "intent", "search-mail", WORD2)
    s.expect("search-words-vary-field", lambda: settle(s, lambda: field_text(s), WORD2), WORD2)
    s.expect("search-words-vary-results", lambda: settle(s, lambda: covers(s, WORD2), True), True)
    # a person leaves the search after an intent as on a phone: the field takes the keyboard, then the frame's way-out key (Cancel while the keyboard is up).
    # A refused click here is a failure with its own words, so a retired id is seen at once (round 22: `iphone-search.close` was retired and nothing said so)
    refused = []
    for ax in (SEARCH + ".key.field", SEARCH + ".key.way-out"):
        try:
            s.ctl.click(ax)
        except Unreadable as e:
            refused.append(str(e))
    s.expect("search-closes-to-inbox", lambda: ("click refused: " + "; ".join(refused)) if refused else settle(s, lambda: surface(s), "iphone-inbox"), "iphone-inbox")   # a refused click is this case's own failure
    # New message to a person: the composer opens as a new message with the address in To
    s.raw("fixture", "intent", "new-message", ADDRESS)
    s.expect("new-message-opens-composer", lambda: settle(s, lambda: surface(s), COMPOSER), COMPOSER)
    s.expect("new-message-is-new", lambda: (surface(s), row(s, COMPOSER + ".header").get("kind")), (COMPOSER, "new"))
    s.expect("new-message-to-filled", lambda: settle(s, lambda: to_of(s), [ADDRESS]), [ADDRESS])
    s.click(composer_doors.door_when_ready(s.ctl, "cancel"))
    s.expect("new-message-leaves", lambda: settle(s, lambda: surface(s), "iphone-inbox"), "iphone-inbox")

    # ---- the Focus filter (IP-intents-2): the fixture arrivals of two accounts, one account allowed
    s = j.step("ip-intents-2", "Focus filter with one account")
    s._act(lambda: leave_welcome(s.j.ctl))
    s.raw("fixture", "reset")                                   # empties the recorded notices and the filter
    deliver(s, "intents-plain", OTHER)
    s.expect("unfiltered-notice-posts", lambda: settle(s, lambda: notice_accounts(s), [OTHER_NAME]), [OTHER_NAME])
    s.raw("fixture", "reset")
    s.raw("fixture", "intent", "focus", KEPT)
    deliver(s, "intents-other", OTHER)                          # decided first; the kept account's notice follows it in the same stream
    deliver(s, "intents-kept", KEPT)
    s.expect("filter-lets-the-chosen-account-through", lambda: settle(s, lambda: KEPT_NAME in notice_accounts(s), True), True)
    s.expect("filter-holds-back-other-account", lambda: notice_accounts(s), [KEPT_NAME])
    s.raw("fixture", "intent", "focus", "off")
    deliver(s, "intents-after", OTHER)
    s.expect("focus-off-restores", lambda: settle(s, lambda: OTHER_NAME in notice_accounts(s), True), True)

    # ---- the source half: the part opens no stack of its own and reads nothing of the device
    s = j.step("ip-intents-src", "Source of the part")
    code = "\n".join(open(p, encoding="utf-8").read() for p in sorted(swift_files()))
    s.expect("one-stack", lambda: re.findall(r"NavigationStack\(", code), [])
    s.expect("no-device-reads", lambda: re.findall(r"UIScreen\.main|UIDevice\.current|orientation", code), [])
    s.expect("no-network", lambda: re.findall(r"URLSession|https?://|NWConnection", code), [])
    doors = read_src("IntentsPhoneDoors.swift")
    s.expect("doors-through-router", lambda: [d in doors for d in ("PhoneRouter.shared.openSearch()", "PhoneRouter.shared.compose()")], [True, True])
    preview = read_src("IntentsPhonePreview.swift")
    s.expect("preview-reads-the-intents", lambda: [d in preview for d in ("SearchMailIntent.title", "NewMessageIntent.title", "SearchMailIntent.description", "NewMessageIntent.description")], [True] * 4)
    intents = read_src("IntentsPhoneIntents.swift")
    # drawing 72, SI1: each act is a tile with its summary words and its parameter as a token; the words have ONE source (IntentsPhoneSummary), the Summary literal and the parameter title equal it
    consts = dict(re.findall(r'static let (\w+): LocalizedStringResource = "([^"]*)"', intents))
    summaries = re.findall(r'Summary\("([^"\\]*?) \\\(\\\.\$(\w+)\)"\)', intents)
    titles = re.findall(r'@Parameter\(title: "([^"]*)"', intents)
    s.expect("preview-reads-summary-words", lambda: [d in preview for d in ("IntentsPhoneSummary.searchLead", "IntentsPhoneSummary.messageLead", "IntentsPhoneSummary.searchToken", "IntentsPhoneSummary.messageToken")], [True] * 4)
    s.expect("summary-one-source", lambda: [(l, w) for l, w in summaries], [(consts.get("searchLead"), "words"), (consts.get("messageLead"), "recipient")])
    s.expect("token-one-source", lambda: titles, [consts.get("searchToken"), consts.get("messageToken")])
    # drawing 72, SI3: the Focus card reads the filter's own title and description and the accounts through the one directory and the store; it draws no value the filter does not hold
    s.expect("focus-reads-the-filter", lambda: [d in preview for d in ("WhooshFocusFilter.title", "IntentsPhoneAccounts.all()", "IntentsFocusStore.shared.accountIds")], [True] * 3)
    # drawing 72 round 3: the app's own icon before the name, ONE grouped card holding the head and both tiles, the Focus accounts on one line
    siri_card = preview.split("PhoneGroupCard {")[1] if preview.count("PhoneGroupCard {") == 2 else ""
    s.expect("preview-icon-from-asset", lambda: [d in preview for d in ("WelcomeAppIcon.image", "iphone-outside-siri.preview.icon")], [True, True])
    s.expect("preview-one-grouped-card", lambda: (preview.count("PhoneGroupCard {"), "PhoneGround.grouped)\n        .onAppear" in preview, 'Text("Whoosh")' in siri_card, "IntentsPhoneActTile(act: $0)" in siri_card, "PhoneGround.grouped, in:" in preview), (2, True, True, True, True))
    s.expect("focus-accounts-one-line", lambda: [d in preview for d in ("Words.text(\"All accounts\")", "Words.text(\"+%lld more\"", ".lineLimit(1).truncationMode(.tail).whooshAx(\"iphone-outside-siri.preview.accounts\")", "named.prefix(2)")], [True] * 4)
    s.expect("tile-words-at-drawn-size", lambda: [d in preview for d in ("Text(act.lead).phoneText(PhoneType.callout)", "Text(act.token).phoneText(PhoneType.callout, emphasized: true)")], [True, True])
    s.expect("focus-value-bold-label", lambda: "Text(focus.accounts).phoneText(PhoneType.body, emphasized: true).foregroundStyle(WhooshPalette.label)" in preview, True)
    s.expect("focus-head-outline-moon-in-hue", lambda: ('Image(systemName: "moon")' in preview, "moon.fill" in preview, "WhooshSystemHue.indigo" in preview), (True, False, True))
    s.expect("focus-card-one-line-no-sentence", lambda: ("WhooshFocusFilter.description" in preview, "focus.detail" in preview, "descriptionText" in preview.split("struct Focus")[1], preview.count("PhoneGroupCard {")), (False, False, False, 2))
    s.expect("focus-draws-only-held-values", lambda: [w for w in ("May notify", "VIPs", "Needs Reply") if w in preview], [])
    intents = read_src("IntentsPhoneIntents.swift")
    s.expect("intents-pass-their-words", lambda: [d in intents for d in ("searchMail(words: words)", "newMessage(to: recipient)")], [True, True])


def swift_files():
    d = os.path.join(SRC_ROOT, INTENT_DIR)
    return [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".swift")] if os.path.isdir(d) else []


def read_src(name):
    p = os.path.join(SRC_ROOT, INTENT_DIR, name)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


# MUTANTS: per check, the mutation of the app that must turn it red. The broken copy for the real app is BROKEN_COPIES below (same label).
# ip-intents-1/starts-on-inbox | the test copy starts on another screen (the welcome is never left, or a reset leaves Settings up)
# ip-intents-1/search-opens | the intent opens the inbox again: the app opens on 9, not on the search
# ip-intents-1/search-field-holds-words | the intent ignores its words: the search opens with an empty field
# ip-intents-1/search-shows-results | the words reach the field but the results are not run, or are another word's
# ip-intents-1/search-words-vary-field | a second run keeps the first run's words
# ip-intents-1/search-words-vary-results | a second run keeps the first run's results
# ip-intents-1/search-closes-to-inbox | the search's Close does not return to the inbox
# ip-intents-1/new-message-opens-composer | the intent opens no composer
# ip-intents-1/new-message-is-new | the intent opens a reply, not a new message
# ip-intents-1/new-message-to-filled | the intent leaves To empty
# ip-intents-1/new-message-leaves | the composer's Cancel leaves the composer open
# ip-intents-2/unfiltered-notice-posts | with no filter the app posts nothing
# ip-intents-2/filter-lets-the-chosen-account-through | the filter holds back the account it was given
# ip-intents-2/filter-holds-back-other-account | the filter is not read: the other account's notice posts too
# ip-intents-2/focus-off-restores | the Focus turning off leaves the filter on
# ip-intents-src/one-stack | an intent opens a NavigationStack of its own
# ip-intents-src/no-device-reads | the part reads UIScreen.main or UIDevice.current
# ip-intents-src/no-network | the part reaches a network
# ip-intents-src/doors-through-router | an intent opens its screen by something other than the router's doors
# ip-intents-src/preview-reads-the-intents | the Siri preview page (drawing 72) types the acts' words itself instead of reading the intents' declarations
# ip-intents-src/intents-pass-their-words | an intent's perform passes other words than its parameter
# ip-intents-src/preview-reads-summary-words | the preview types an act's summary words or its token itself instead of reading IntentsPhoneSummary
# ip-intents-src/summary-one-source | a Summary(...) literal says other words than IntentsPhoneSummary, so the preview shows words the system does not
# ip-intents-src/token-one-source | a parameter's title says other words than IntentsPhoneSummary's token, so the preview's token is not the parameter's own
# ip-intents-src/focus-reads-the-filter | the Focus card types the filter's title instead of reading WhooshFocusFilter.title
# ip-intents-src/focus-draws-only-held-values | the Focus card draws a "May notify" line the filter holds no value for
# ip-intents-src/preview-icon-from-asset | the head draws no app icon, or one not read from the app's icon asset (WelcomeAppIcon)
# ip-intents-src/preview-one-grouped-card | the head and the tiles stand on a bare ground, not in one card on the grouped ground
# ip-intents-src/focus-accounts-one-line | the Focus accounts wrap onto many lines instead of one line cut with the system's tail
# ip-intents-src/tile-words-at-drawn-size | the tiles' words are set at the body's 17 instead of the drawn 16 (PhoneType.callout)
# ip-intents-src/focus-value-bold-label | the Focus accounts' value is regular and grey instead of bold in the label colour
# ip-intents-src/focus-head-outline-moon-in-hue | the Focus head draws a filled moon, or in the accent instead of the Focus hue
# ip-intents-src/focus-card-one-line-no-sentence | the Focus card shows the filter's description sentence (not a catalogue entry) as a head line


# BROKEN_COPIES: how the lead makes each broken copy of the REAL source before one driven run: label -> (file, text that occurs once, its replacement).
# A path ending .patch means the text is in a line the patch adds (apply _captures/intents/outside-owns.patch first, then make the copy in the patched file).
# `--selftest` proves every recipe applies (the text occurs exactly once). The recipe of a source-half case is also RUN by the selftest on a damaged copy.
# Model-only mutants (no source edit makes them): search-shows-results (the engine runs the search on every read of the screen, so only the model can break it), and the three
# cases of other parts' doors, starts-on-inbox, search-closes-to-inbox and new-message-leaves; the stand-in carries each of them.
PATCH_FILE = "PATCH:PushClientRig.swift"     # the line the patch adds to PushClientRig.swift, kept below so the selftest reads no file outside this part's folder
PATCH_ADDED = "    func isEnabled(accountId: String) -> Bool { IntentsFocusStore.shared.allows(accountId: accountId) }   // a Focus filter (screen 72) limits the accounts that notify"
BROKEN_COPIES = {
    "ip-intents-1/search-opens": (INTENT_DIR + "/IntentsPhoneDoors.swift", "        PhoneRouter.shared.openSearch()\n", "        PhoneRouter.shared.showInbox()\n"),
    "ip-intents-1/search-field-holds-words": (INTENT_DIR + "/IntentsPhoneIntents.swift", "IntentsPhoneDoors.searchMail(words: words)", "IntentsPhoneDoors.searchMail(words: \"\")"),
    "ip-intents-1/search-words-vary-field": (INTENT_DIR + "/IntentsPhoneDoors.swift", "        AppModel.shared.typed = words.trimmingCharacters(in: .whitespacesAndNewlines)\n",
                                               "        if AppModel.shared.typed.isEmpty { AppModel.shared.typed = words.trimmingCharacters(in: .whitespacesAndNewlines) }\n"),
    "ip-intents-1/new-message-opens-composer": (INTENT_DIR + "/IntentsPhoneDoors.swift", "        PhoneRouter.shared.compose()\n", "        PhoneRouter.shared.showInbox()\n"),
    "ip-intents-1/new-message-is-new": (INTENT_DIR + "/IntentsPhoneDoors.swift", "        PhoneRouter.shared.compose()\n",
                                          "        PhoneRouter.shared.reply(messageId: AppModel.shared.rows.first?.messageId ?? \"\")\n"),
    "ip-intents-1/new-message-to-filled": (INTENT_DIR + "/IntentsPhoneIntents.swift", "IntentsPhoneDoors.newMessage(to: recipient)", "IntentsPhoneDoors.newMessage(to: \"\")"),
    "ip-intents-2/unfiltered-notice-posts": (INTENT_DIR + "/IntentsFocusStore.swift", "return chosen.isEmpty || chosen.contains(accountId)", "return chosen.contains(accountId)"),
    "ip-intents-2/filter-lets-the-chosen-account-through": (INTENT_DIR + "/IntentsFocusStore.swift", "return chosen.isEmpty || chosen.contains(accountId)", "return chosen.isEmpty"),
    "ip-intents-2/filter-holds-back-other-account": (PATCH_FILE, "IntentsFocusStore.shared.allows(accountId: accountId) }   // a Focus filter", "true }   // a Focus filter"),
    "ip-intents-2/focus-off-restores": (INTENT_DIR + "/IntentsPhoneFocus.swift", "IntentsFocusStore.shared.set(accounts.map(\\.id))", "if !accounts.isEmpty { IntentsFocusStore.shared.set(accounts.map(\\.id)) }"),
}
SOURCE_DAMAGE = {      # label -> (file, text appended to the end of the file): the source half must go red on a copy that breaks its rule
    "ip-intents-src/focus-draws-only-held-values": ("IntentsPhonePreview.swift", "\nlet bad = Text(\"May notify\")\n"),
    "ip-intents-src/one-stack": ("IntentsPhoneDoors.swift", "\nlet bad = NavigationStack(path: $p) { }\n"),
    "ip-intents-src/no-device-reads": ("IntentsPhoneDoors.swift", "\nlet bad = UIScreen.main.bounds\n"),
    "ip-intents-src/no-network": ("IntentsPhoneDoors.swift", "\nlet bad = URLSession.shared\n"),
}
SOURCE_REPLACE = {     # label -> (file, old, new): a rewrite of the file text
    "ip-intents-src/focus-card-one-line-no-sentence": ("IntentsPhonePreview.swift", "Text(focus.title).phoneText(PhoneType.body)", "Text(String(localized: WhooshFocusFilter.description.descriptionText)).phoneText(PhoneType.body)"),
    "ip-intents-src/tile-words-at-drawn-size": ("IntentsPhonePreview.swift", "Text(act.lead).phoneText(PhoneType.callout)", "Text(act.lead).phoneText(PhoneType.body)"),
    "ip-intents-src/focus-value-bold-label": ("IntentsPhonePreview.swift", "Text(focus.accounts).phoneText(PhoneType.body, emphasized: true).foregroundStyle(WhooshPalette.label)", "Text(focus.accounts).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.secondaryLabel)"),
    "ip-intents-src/focus-head-outline-moon-in-hue": ("IntentsPhonePreview.swift", 'Image(systemName: "moon")', 'Image(systemName: "moon.fill")'),
    "ip-intents-src/preview-icon-from-asset": ("IntentsPhonePreview.swift", "if let icon = WelcomeAppIcon.image", "if let icon: Image = nil"),
    "ip-intents-src/preview-one-grouped-card": ("IntentsPhonePreview.swift", ".background(PhoneGround.grouped)\n        .onAppear", ".background(PhoneGround.list)\n        .onAppear"),
    "ip-intents-src/focus-accounts-one-line": ("IntentsPhonePreview.swift", ".lineLimit(1).truncationMode(.tail).whooshAx", ".whooshAx"),
    "ip-intents-src/preview-reads-summary-words": ("IntentsPhonePreview.swift", "String(localized: IntentsPhoneSummary.searchLead)", "\"Search my mail for\""),
    "ip-intents-src/summary-one-source": ("IntentsPhoneIntents.swift", "Summary(\"Search my mail for \\(\\.$words)\")", "Summary(\"Search for \\(\\.$words)\")"),
    "ip-intents-src/token-one-source": ("IntentsPhoneIntents.swift", "@Parameter(title: \"Words\"", "@Parameter(title: \"Terms\""),
    "ip-intents-src/focus-reads-the-filter": ("IntentsPhonePreview.swift", "String(localized: WhooshFocusFilter.title)", "\"Accounts\""),
    "ip-intents-src/preview-reads-the-intents": ("IntentsPhonePreview.swift", "String(localized: SearchMailIntent.title)", "\"Search my mail\""),
    "ip-intents-src/doors-through-router": ("IntentsPhoneDoors.swift", "PhoneRouter.shared.compose()", "AppModel.shared.overlay = \"iphone-composer\""),
    "ip-intents-src/intents-pass-their-words": ("IntentsPhoneIntents.swift", "searchMail(words: words)", "searchMail(words: \"\")"),
}


# ---------------------------------------------------------------- the selftest: a stand-in socket that behaves as the contract says
# Written from the test rows and the fixtures, never from the app's reply. Each declared mutant is one change of the stand-in; a second table deletes the ACT of
# a case (the `skip` hook drops one act of the journey) and demands the check goes red, because a check already true before its act is decoration.
class ModelCtl:
    instant = True

    def __init__(self, mut=(), skip=None):
        self.mut, self.skip = set(mut), skip
        self.surf = "iphone-inbox"
        self.typed, self.found, self.active = "", set(), False
        self.draft_to, self.kind, self.composer = [], "new", False
        self.notices, self.filter = [], set()

    def has(self, label):
        return label in self.mut

    def _acted(self, verb, arg):
        return bool(self.skip and self.skip(verb, arg, self))

    # -- the socket verbs
    def send(self, verb, *args):
        if self._acted(verb, args):
            return {"ok": True}
        if verb != "fixture":
            return {"ok": True}
        what = args[0]
        if what == "reset":
            self.surf = "iphone-settings" if self.has("ip-intents-1/starts-on-inbox") else "iphone-inbox"
            self.active, self.typed, self.found, self.notices, self.filter = False, "", set(), [], set()
        elif what == "intent":
            self._intent(args[1], list(args[2:]))
        elif what == "deliver":
            with open(args[2], encoding="utf-8") as f:
                self._notice(next(iter(json.load(f)["arrivals"].values()))["account"])
        return {"ok": True}

    def _intent(self, act, rest):
        if act == "search-mail":
            words = " ".join(rest)
            first = not self.active
            self.surf = "iphone-inbox" if self.has("ip-intents-1/search-opens") else SEARCH
            self.active = self.surf == SEARCH
            if first or not self.has("ip-intents-1/search-words-vary-field"):
                self.typed = "" if self.has("ip-intents-1/search-field-holds-words") else words
            if first or not self.has("ip-intents-1/search-words-vary-results"):
                self.found = set() if self.has("ip-intents-1/search-shows-results") else threads_with(words)
        elif act == "new-message":
            if self.has("ip-intents-1/new-message-opens-composer"):
                return
            self.surf, self.composer = COMPOSER, True
            self.kind = "reply" if self.has("ip-intents-1/new-message-is-new") else "new"
            if not self.has("ip-intents-1/new-message-to-filled") and rest[0] not in self.draft_to:
                self.draft_to.append(rest[0])
        elif act == "focus":
            if rest[0] == "off":
                if not self.has("ip-intents-2/focus-off-restores"):
                    self.filter = set()
            else:
                self.filter = set(rest[0].split(","))

    def _notice(self, account):
        if self.has("ip-intents-2/unfiltered-notice-posts"):
            return
        if self.filter:
            allowed = account in self.filter
            if self.has("ip-intents-2/filter-lets-the-chosen-account-through"):
                allowed = False
            if self.has("ip-intents-2/filter-holds-back-other-account"):
                allowed = True
            if not allowed:
                return
        self.notices.append(ACCOUNT[account]["name"])

    def key(self, chord):
        raise Unreadable("key %s: not modelled" % chord)

    def type(self, text):
        raise Unreadable("type: not modelled")

    def click(self, ax):
        if self._acted("click", ax):
            return {"ok": True}
        if ax == SEARCH + ".key.field":
            pass
        elif ax == SEARCH + ".key.way-out":
            if not self.has("ip-intents-1/search-closes-to-inbox"):
                self.surf, self.active = "iphone-inbox", False
        elif ax == COMPOSER + ".cancel":
            if not self.has("ip-intents-1/new-message-leaves"):
                self.surf, self.composer = "iphone-inbox", False
        else:
            raise Unreadable("click %s: nothing to click" % ax)
        return {"ok": True}

    # -- the reads
    def rows(self, ax):
        if ax == SEARCH + ".field":
            return [{"ax": ax, "text": self.typed}] if self.active else []
        if ax == SEARCH + ".results":
            return [{"ax": "%s.%d" % (ax, i), "id": "r%d" % i, "thread": t} for i, t in enumerate(sorted(self.found))]
        if ax == COMPOSER + ".header":
            return [{"ax": ax, "is_open": self.composer, "kind": self.kind, "to": list(self.draft_to)}] if self.composer else [{"ax": ax, "is_open": False}]
        if ax == LOCK:
            return [{"ax": "%s.%d" % (LOCK, i), "account": a} for i, a in enumerate(self.notices)]
        raise Unreadable("rows %s: not modelled" % ax)

    def uistate(self):
        return {"surface": self.surf}

    def core(self, path):
        raise Unreadable("core %s: not modelled" % path)

    def close(self):
        pass


def model_run(mutants=(), skip=None):
    """The journey on the stand-in: (labels failed, labels not judged, labels run)."""
    j = Journey(ID, ModelCtl(mutants, skip))
    drive(j)
    cs = j.checks()
    return {c.label for c in cs if c.state == "fail"}, {c.label for c in cs if c.state == "unjudged"}, {c.label for c in cs}


# Deleting one act of the journey must turn the check that reads its effect red: label -> (what is deleted, the drop rule)
def _intent_is(*head):
    return lambda v, a, m: v == "fixture" and a[0] == "intent" and tuple(a[1:1 + len(head)]) == head


ACT_DELETED = {
    "ip-intents-1/search-opens": ("the Search my mail act", _intent_is("search-mail")),
    "ip-intents-1/search-words-vary-field": ("the second Search my mail act (other words)", lambda v, a, m: v == "fixture" and a[0] == "intent" and a[1:2] == ("search-mail",) and a[2:3] == (WORD2,)),
    "ip-intents-1/new-message-opens-composer": ("the New message act", _intent_is("new-message")),
    "ip-intents-1/search-closes-to-inbox": ("the click on the search's way-out key (Cancel)", lambda v, a, m: v == "click" and a == SEARCH + ".key.way-out"),
    "ip-intents-1/new-message-leaves": ("the click on the composer's Cancel", lambda v, a, m: v == "click" and a == COMPOSER + ".cancel"),
    "ip-intents-2/filter-holds-back-other-account": ("the Focus filter act with the kept account", _intent_is("focus", KEPT)),
    "ip-intents-2/focus-off-restores": ("the Focus filter act that turns it off", _intent_is("focus", "off")),
}


def damaged_copy(label):
    """A copy of the part's folder with one source-half rule broken, as a SRC_ROOT."""
    global SRC_ROOT
    tmp = tempfile.mkdtemp(prefix="intents-src-")
    shutil.copytree(os.path.join(ROOT, INTENT_DIR), os.path.join(tmp, INTENT_DIR))
    if label in SOURCE_DAMAGE:
        name, add = SOURCE_DAMAGE[label]
        with open(os.path.join(tmp, INTENT_DIR, name), "a", encoding="utf-8") as f:
            f.write(add)
    else:
        name, old, new = SOURCE_REPLACE[label]
        p = os.path.join(tmp, INTENT_DIR, name)
        text = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write(text.replace(old, new))
    SRC_ROOT = tmp
    return tmp


def recipe_applies(label, rel, old):
    """The text a broken copy replaces occurs exactly once in its file (a patch: in the lines the patch adds)."""
    if rel.startswith("PATCH:"):
        return PATCH_ADDED.count(old) == 1
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        return False
    text = open(path, encoding="utf-8").read()
    return text.count(old) == 1


def selftest(path):
    global SRC_ROOT
    # The self-test proves the check on its stand-in only: nothing of a launch (socket folders, rig pid, udid) may reach it, and it reads only this part's folder.
    for k in ("WHOOSH_SOCKET_DIR", "WHOOSH_IPHONE_SOCKET_DIR", "WHOOSH_MAC_SOCKET_DIR", "RIG_UDID", "RIG_PID", "WHOOSH_RESULTS_DIR"):
        os.environ.pop(k, None)
    labels = declared_mutants(path)
    base_f, base_u, base_run = model_run()
    rows, missed = [], []
    for label in labels:
        if label in SOURCE_DAMAGE or label in SOURCE_REPLACE:
            tmp = damaged_copy(label)
            try:
                f, _, _ = model_run()
            finally:
                SRC_ROOT = ROOT
                shutil.rmtree(tmp, ignore_errors=True)
            how = "the source copy carries this damage"
        else:
            f, _, _ = model_run((label,))
            how = "the model carries this mutant"
        rows.append((label, how, label in f))
        if label not in f:
            missed.append(label)
    acts, act_missed = [], []
    for label, (what, rule) in ACT_DELETED.items():
        f, _, _ = model_run((), rule)
        acts.append((label, what, label in f))
        if label not in f:
            act_missed.append(label)
    recipes, recipe_bad = [], []
    for label, (rel, old, _new) in BROKEN_COPIES.items():
        ok = recipe_applies(label, rel, old) and label in labels
        recipes.append((label, rel, ok))
        if not ok:
            recipe_bad.append(label)
    stray = sorted(base_run - set(labels))
    print("clean model: failed=%s unjudged=%s; labels without a mutant=%s" % (sorted(base_f), sorted(base_u), stray))
    print("| check | mutant (declared) | seen red |")
    print("|---|---|---|")
    for label, how, red in rows:
        print("| %s | %s | %s |" % (label, how, "RED on this case" if red else "NOT RED"))
    print("| check | act deleted | seen red |")
    print("|---|---|---|")
    for label, what, red in acts:
        print("| %s | %s | %s |" % (label, what, "RED on this case" if red else "NOT RED"))
    print("| check | broken copy of the real source | recipe applies |")
    print("|---|---|---|")
    for label, rel, ok in recipes:
        print("| %s | %s | %s |" % (label, rel, "yes, the text occurs once" if ok else "NO RECIPE APPLIES"))
    bad = len(base_f) + len(base_u) + len(missed) + len(act_missed) + len(stray) + len(recipe_bad)
    print("%d mutants, %d not seen red; %d acts deleted, %d not seen red; %d recipes, %d do not apply; %d clean failures, %d clean not judged" % (
        len(rows), len(missed), len(acts), len(act_missed), len(recipes), len(recipe_bad), len(base_f), len(base_u)))
    for what, names in (("clean failures", base_f), ("clean not judged", base_u), ("mutants not seen red", missed), ("acts not seen red", act_missed),
                        ("recipes that do not apply", recipe_bad), ("labels without a mutant", stray)):
        if names:
            print("FAILING %s: %s" % (what, sorted(names)))
    print("%d checks, %d failed, %d not judged" % (len(base_run), len(base_f) + len(missed) + len(act_missed) + len(recipe_bad) + len(stray), len(base_u)))
    return 0 if bad == 0 else 1


def main():
    path = os.path.abspath(__file__)
    if "--selftest" in sys.argv:
        return selftest(path)
    r = run_journey(sys.modules[__name__], path, force_dry="--dry" in sys.argv)
    rows = [l[1:].strip().split(" | ", 1) for l in open(path, encoding="utf-8") if l.startswith("# ip-intents-") and " | " in l]
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| check | mutant |")
    print("|---|---|")
    for k, v in rows:
        print("| %s | %s |" % (k, v))
    for line in r["fail_list"]:
        sys.stderr.write("FAIL %s\n" % line)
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
