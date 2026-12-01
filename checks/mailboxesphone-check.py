#!/usr/bin/env python3
"""The phone's Mailboxes screens 16 and 17 (IP-mailboxes-1 and IP-mailboxes-2, docs/TEST-PLAN.md; todo ux-mailboxes, docs/lanes/iphone-plan.json).

Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR) and reads the app's own words, never a picture:
  rows iphone-mailboxes.title     the word of the screen on top ("Mailboxes", "Accounts") and its second line ("3 of 30 shown")
  rows iphone-mailboxes.state     the screen (mailboxes | accounts), Edit, the ticked accounts, the hidden mailboxes
  rows iphone-mailboxes.chips     each chip as drawn: its title, on, and for an account chip the mark's name, colour and icon
  rows iphone-mailboxes.rows      the lines of screen 16 in the order drawn: mailboxes (Outbox first), labels, smart folders
  rows iphone-mailboxes.accounts  every account with its tick and the line screen 17 draws under its name
  rows iphone-inbox.list/.title   the inbox the Show selected act and every line opens
  rows iphone-frame.state         the frame's keys for the screen on top (Back, Go to..., Settings)
  rows iphone-mailboxes.add-door  whether the screen the "+" key of 17 opens (iphone-add-account) is registered: not yet = that case is NOT JUDGED naming the screen
  core split_tab/all/unread        the All view's figure the All inboxes line must draw (SAMPLE's 198 is the file's number before the test engine's seeded mail)
Expected values come from docs/design/fixtures/mac-main-sample.json (30 accounts with icon_id and colour, the mailboxes, the labels, the smart folders) and
from the accepted drawing's order (docs/design/boards/iphone-screens-s1/g1.mjs, screens 16 and 17), never from a built screen.
The app starts a test copy on the first-launch welcome: this check leaves it through the flow's own controls first (journeys/lib/phonestart.py), and
says NOT JUDGED naming the remedy when it cannot. Every step waits for the word it wants, up to IPHONE_WALK_WAIT_S (docs/CONSTANTS.md), never for two equal reads.
Self-test: python3 checks/mailboxesphone-check.py --selftest   (a stand-in phone: clean is green; every mutant below turns its named case red; no app, no simulator)
Run: WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<the iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/mailboxesphone-check.py
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable      # noqa: E402
from lib.fixture import FX, const                         # noqa: E402
from lib.phonestart import leave_welcome, WELCOME         # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "checks", "iphone", "lib"))
import composer_doors                                                        # noqa: E402  unit CD1: the new message's doors as a person has them
try:
    from lib.pagedrawn import stack_rows                   # noqa: E402  the root part's function (journeys/lib/pagedrawn.py), present once its part is merged
except ImportError:
    def stack_rows(ctl):                                   # the same read until then: `rows iphone-root.stack` as text
        try:
            return "%r" % (ctl.rows("iphone-root.stack"),)
        except Exception as e:                             # noqa: BLE001 - an older build serves none
            return "not served (%s)" % str(e)[:80]

AX = "iphone-mailboxes"
WAIT_S, STEP_S = 5.0, 0.1            # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md): the word follows a tap by 0.1 s or more under load
CHIP_ACCOUNTS = 3                    # MAILBOXES_CHIP_ACCOUNTS (docs/CONSTANTS.md, row to add): the drawing's Work, Personal, Nordlicht, then "+27"
ACCOUNTS = FX["accounts"]
TOTAL = len(ACCOUNTS)                # 30
PICK = ["acc-01", "acc-04", "acc-07"]   # docs/TEST-PLAN.md IP-mailboxes-2
PICK_WORDS = "3 of %d shown" % TOTAL
SEVERAL_TITLE = "Inboxes"             # the inbox's title while several accounts are ticked: a noun; the count is the line under it (lane/inbox InboxPhoneState.severalTitle, the lead's default of 19 Nov)
# The 20 glyph ids of the account-mark library (Sources/Features/Components/AccountMark.swift AccountMarkIcon.libraryIds): an id outside it draws the provider default.
LIBRARY = {"briefcase", "house", "chart", "star", "pen", "bolt", "globe", "code", "bank", "heart", "sail", "key", "mail", "book", "phone", "cup", "plane", "flag", "camera", "leaf"}
ORDER = [m["name"] for m in FX["mailboxes"]]   # the Mac sidebar's order and names (the sample's list): one list, one order on both devices
slug = lambda s: s.lower().replace(" ", "-")
SAMPLE_COUNT = {m["name"]: m.get("count") for m in FX["mailboxes"]}
EXPECT_BOXES = [slug(n) for n in ORDER]       # no Outbox at rest: the Mac draws it only while a mail waits
BUILT_IN_LABELS = [t["name"] for t in FX["tabs"][1:] if t["name"] != "VIPs"]     # the Mac sidebar's rule (checks/sidebar-check.py): the built-in labels, then the owner's, at depth 0
EXPECT_LABELS = BUILT_IN_LABELS + [l["name"] for l in FX["labels"]]
EXPECT_SMART = [f["name"] for f in FX["smart_folders"]]
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run it with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md) or fix journeys/lib/phonestart.py"
# The new-message door of the composer part (checks/composerphone-check.py, drive_new): the inbox's field-key opens the composer, To takes two letters and a tap on the person.
DOOR, C = "iphone-inbox.key.field-key", "iphone-composer"
COMPL = C + ".to.completions"
LINEA = next(m for m in FX["messages"] if m["sender"] == "Linea Supply")
BODY_TEXT, SUBJECT = "Hi Karen, one question before we confirm.", "Delivery in week 4"
WINDOW = const("UNDO_SEND_DEFAULT_S")      # the send's undo window, seconds (docs/CONSTANTS.md): the clock is advanced past it so the composer closes
PEOPLE = "iphone-people"             # the people part's screen: the door `iphone-mailboxes.people` opens it, its VIP act marks the open person's sender
# The People screen's way out: the FRAME's key `<surface>.key.way-out` (PhoneKeySet.id), the same on the list and on a person's page, whose act is
# PeoplePhoneState.back (PeoplePhoneKeys.swift, lane/people ff877fd1e). The part's own foot ids (`iphone-people.foot.way-out`) are retired there.
WAY_OUT_KEY = PEOPLE + ".key.way-out"
ADD_ID, ADD_SCREEN = AX + ".add-account", "iphone-add-account"     # screen 17's "+" key (owner 2026-11-19) and the screen it opens (the quick start part's)
NEW_ADDRESS, NEW_SECRET = "new.person@added-example.com", "test-secret"    # the test engine takes it in memory; nothing leaves the app (docs/CONSTRAINTS.md)
LIST_WAIT_S = 90                     # welcomephone-check.py LIST_WAIT_S: the first sync of the server's mail
ADD_WAIT_S = 120                     # welcomephone-check.py ADD_WAIT_S: the engine's detect, check and add run in the background (same row, same limit)
SEEDED_UNREAD = 30                  # stand-in only: the unread the test engine's seeded mail adds to the All view (the app run read 228 where the file says 198)
SURFACES = {"inbox": "iphone-inbox", "mailboxes": "iphone-mailboxes", "settings": "iphone-settings", "labels": "iphone-labels-contacts", "palette": "iphone-palette"}

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT starts-elsewhere        | IP-mailboxes-1.on-16            | the inbox's Back opens Settings, not Mailboxes (MailboxesKeys / PhoneRouter.showMailboxes)
# MUT chips-no-more           | IP-mailboxes-1.chips            | the "+27" chip is not drawn (MailboxesModel.chips drops the rest chip)
# MUT chips-five-accounts     | IP-mailboxes-1.chips            | five account chips before "+25" (MailboxesModel.chipAccounts = 5)
# MUT chip-typed-colour       | IP-mailboxes-1.chip-emblems     | one chip drawn with a typed colour (AccountMark given "#123456" instead of the account's colour)
# MUT chip-icon-default       | IP-mailboxes-1.chip-emblems     | one chip's emblem is the provider default, not the account's icon_id
# MUT outbox-always          | IP-mailboxes-1.outbox-absent-when-empty | the Outbox line drawn with nothing waiting (MailboxesModel.mailboxes without its `waiting > 0`)
# MUT outbox-hidden-waiting   | IP-mailboxes-1.outbox-first     | no Outbox line while a mail waits to leave
# MUT outbox-last             | IP-mailboxes-1.outbox-first     | Outbox drawn after All inboxes while a mail waits
# MUT outbox-no-count         | IP-mailboxes-1.outbox-first     | the Outbox line carries no count while one mail waits
# MUT order-drawing           | IP-mailboxes-1.mailboxes        | the drawing's order (Drafts and Sent before Snoozed) instead of the Mac sidebar's
# MUT mailbox-missing         | IP-mailboxes-1.mailboxes        | the Archive row is not drawn
# MUT junk-missing            | IP-mailboxes-1.mailboxes        | the Junk row (the spam mailbox) is not drawn
# MUT count-typed             | IP-mailboxes-1.mailbox-counts   | the VIPs count is a typed number, not the core's
# MUT all-count-sample        | IP-mailboxes-1.mailbox-counts   | the All inboxes count is the file's fixed 198, not the core's All view figure (MailboxesModel: not SidebarState.shownCount of the core)
# MUT vips-not-followed       | IP-mailboxes-1.vips-follow-people | the VIPs line is not read from the core (nothing drawn): after a VIP is marked through People its figure does not rise
# MUT real-engine-no-accounts | IP-mailboxes-src.real-engine-accounts | on the real engine the account list is empty: `guard m.host.kind == .fixture else { return [] }` in PhoneAccounts.all (the owner's real phone shows no account line)
# MUT sentence-uncatalogued   | IP-mailboxes-src.catalogue      | a sentence the part passes to Words.text is not a key of the string catalogue with 14 languages (it shows in English on a French phone)
# MUT way-back-press-lost     | IP-mailboxes-1.vips-follow-people | the second way-out press from People is lost once (it works on the third): a key that had to be pressed twice fails the case
# MUT way-out-key-missing     | IP-mailboxes-1.vips-follow-people | People draws no control with the frame's way-out key id (the press is refused: the screen does not move, FAIL)
# MUTADD add-lands-nowhere    | IP-mailboxes-add.listed         | the add runs but the account list is not the engine's: the new account is on no chip and in no list
# MUTADD chip-opens-wrong     | IP-mailboxes-add.opens-inbox    | the new account's chip opens the inbox of another account
# MUTADD plus-key-opens-nothing | IP-mailboxes-add.second      | the + key of screen 17 is drawn and opens nothing
# MUTADD new-row-other-mail   | IP-mailboxes-add.second         | the account added through the + key shows another account's mail in its inbox
# MUTADD key-pinned-with-five  | IP-mailboxes-add.five-key-under-note | with 5 accounts the key is pinned at the foot instead of standing under the note
# MUTADD too-few-addresses    | IP-mailboxes-add.second         | RIG_MAIL_ADDRESSES holds fewer than 5 addresses: NOT JUDGED naming RIG_MAIL_ACCOUNTS, never a failure
# MUTADD add-no-server        | IP-mailboxes-add.added          | no loopback server in the environment (WHOOSH_SHARED_SERVER unset): NOT JUDGED naming the run line, never green
# MUT sample-file-read        | IP-mailboxes-src.real-engine-accounts | PhoneAccounts.all reads the design sample file itself (FixtureFile.locate) under the test engine
# MUT top-capsule-glass       | IP-mailboxes-src.frame-pieces   | the Edit and Done keys are drawn as a glass capsule again (whooshGlass(in: Capsule()) in MailboxesPhone.swift), not the frame's PhoneTopLine
# MUT title-typed-plain       | IP-mailboxes-src.frame-pieces   | screen 16's title is a plain Text again, not the frame's PhoneTitleLine
# MUT count-own-line          | IP-mailboxes-src.frame-pieces   | screen 17's count is a Text under the title again, not the PhoneTitleLine's line
# MUT title-not-registered    | IP-mailboxes-src.frame-pieces   | the part adds no title to the frame's registry (PhoneTitles.add), so a pushed screen cannot name its parent
# MUT account-mark-own        | IP-mailboxes-src.frame-pieces   | an account chip or row draws AccountMark itself again, not the frame's PhoneAccountMark
# MUT key-id-missing-pinned   | IP-mailboxes-src.key-id        | one of the two layouts of screen 17 draws no "Show selected" key carrying the id iphone-mailboxes.show-selected
# MUT look-card-radius        | IP-mailboxes-src.look-from-drawing | the frame's group corner is 24 again, not the drawing's 14 (PhoneMetrics.groupRadius; kit.css:25)
# MUT look-line-inset         | IP-mailboxes-src.look-from-drawing | the lines between rows start after the tile again (padding(.leading)) instead of the card's full width (kit.css `.gr+.gr`)
# MUT look-tile-32            | IP-mailboxes-src.look-from-drawing | the frame's group tile is 32 again, not the drawing's 29 (PhoneMetrics.groupTile; kit.css:27 `.gi`)
# MUT look-row-inset          | IP-mailboxes-src.look-from-drawing | a line's insets are one 16 again, not the drawing's 14 and 12 (kit.css:26 `.gr`)
# MUT look-address-middle     | IP-mailboxes-src.look-from-drawing | an address is cut in its middle again ("assem@cha…example.com"), not at its end and only when the line has no room
# MUT look-title-gap          | IP-mailboxes-src.look-from-drawing | a gap of 12 stands between the title line and the accounts card again (the card at 170, not the drawn 158)
# MUT look-tick-24            | IP-mailboxes-src.look-from-drawing | the tick is 24 again, not the drawing's 22 (kit.css:5 `.tick`)
# MUT look-tick-system        | IP-mailboxes-src.look-from-drawing | an account's tick is the system's heavy-ring symbol again, not the drawn thin ring
# MUT look-gap-below          | IP-mailboxes-src.look-from-drawing | a card leaves 4 under it, not the drawn 14 (kit.css:25 `.gl` margin-bottom): the section gap shrinks as in the 21 and 15 measured
# MUT look-button-side        | IP-mailboxes-src.look-from-drawing | "Show selected" stands 16 from each side again, not the drawn 22 (kit.css:33 `.btn` margin)
# MUT look-chip-bare          | IP-mailboxes-src.look-from-drawing | an account chip holds a bare emblem again, without the ringed pill the drawing gives it (chip 32 tall instead of 44)
# MUT look-chip-font          | IP-mailboxes-src.look-from-drawing | the chip's word is 15 again (the phone scale's subhead), not the drawn 14 (MailboxesLook.chipText; kit.css:24)
# MUT look-group-row-gap      | IP-mailboxes-src.look-from-drawing | the frame's row gap is 10, not the drawing's 12 (PhoneMetrics.groupRowGap; kit.css `.gr{gap:12px}`)
# MUT look-group-row-font     | IP-mailboxes-src.look-from-drawing | the frame's row text is 17 again, not the drawing's 16.5 (PhoneType.groupRow; kit.css `.gr{font-size:16.5px}`)
# MUT look-line-height        | IP-mailboxes-src.look-from-drawing | a line between rows takes its own 1 of height again (pitch 50 and more, not the drawn 49): kit.css `.gr+.gr{box-shadow:inset}`
# MUT look-all-chip-short     | IP-mailboxes-src.look-from-drawing | the All chip is 29 high again, not as tall as the account chips (`.chips{display:flex}` stretches its items)
# MUT look-own-chevron        | IP-mailboxes-src.look-from-drawing | a line draws its own chevron again, not the frame's PhoneGroupChevron (root 714f61676)
# MUT look-own-count          | IP-mailboxes-src.look-from-drawing | a line draws its own count text again, not the frame's PhoneGroupCount
# MUT look-own-sign           | IP-mailboxes-src.look-from-drawing | the tile's sign is typed at 19 again, not the frame's PhoneGroupSign
# MUT row-taller              | IP-mailboxes-1.line-pitch      | a line is 1.75 taller than the tile plus the frame's padding twice (50.75, not 49): the box that pushes it is named in the line
# MUT line-taller             | IP-mailboxes-2.line-geometry   | an account's address line is 18 high again (the phone scale's footnote line): the line is 59.5 and more, not the drawn 57.0
# MUT note-pinned             | IP-mailboxes-2.note-at-list-end | the note stands in the pinned block above the foot, not at the end of the list
# MUT look-row-style-on-stack | IP-mailboxes-src.look-from-drawing | the row's text style wraps the whole stack again: `phoneText` pads it by the extra leading (1.76), so a line is 50.76, not 49
# MUT look-title-top-fixed    | IP-mailboxes-src.look-from-drawing | the title keeps 44 above it on the closed Duo, where the frame's head already keeps 22 (the title stands 44 low)
# MUT duo-title-low           | IP-mailboxes-1.duo-title-top   | on the closed Duo the title keeps the old top room (12 over the frame's 22): the head stands 12 low
# MUT look-press-plain        | IP-mailboxes-src.look-from-drawing | a mailbox line is a plain Button again: a sideways drag along it opens it (the film: x 1 to 340 along "Drafts" pushed the Drafts list)
# MUT look-press-no-limit     | IP-mailboxes-src.look-from-drawing | the press no longer drops the action after a drag of more than 10 points
# MUT look-builder-not-escaping | IP-mailboxes-src.look-from-drawing | a builder parameter of the account line is not @escaping again, though MailboxesPress stores its label (9d8c0ad81: the compile stopped)
# MUT label-missing           | IP-mailboxes-1.labels           | a label of the Mac's list is not drawn
# MUT smart-missing           | IP-mailboxes-1.smart-folders    | a smart folder of the core is not drawn
# MUT sections-swapped        | IP-mailboxes-1.section-order    | the smart folders drawn above the labels
# MUT doors-missing           | IP-mailboxes-1.doors-drawn      | the People and Notes lines are not drawn (MailboxesPhone.swift)
# MUT chip-act-removed        | IP-mailboxes-1.click-chip       | no act for the account chips (MailboxesPhoneFeature.clickTargets)
# MUT chip-sets-nothing       | IP-mailboxes-1.click-chip       | the chip's act runs and picks nothing (MailboxesPhoneState.chip)
# MUT edit-act-removed        | IP-mailboxes-1.click-edit       | no act for Edit
# MUT hide-keeps-row          | IP-mailboxes-1.click-edit       | a hidden mailbox is still drawn outside Edit
# MUT mailbox-opens-nothing   | IP-mailboxes-1.click-mailbox    | a mailbox line's act is empty
# MUT label-opens-all-inboxes | IP-mailboxes-1.click-label      | a label line opens the inbox with no label (SidebarState.showInList not called)
# MUT built-in-label-no-tab   | IP-mailboxes-1.click-built-in-label | a built-in label line opens the inbox on the Primary tab, not on its own (SidebarState.showInList not called)
# MUT smart-opens-nothing     | IP-mailboxes-1.click-smart      | a smart folder line's act is empty
# MUT labels-caption-dead     | IP-mailboxes-1.click-labels     | the Labels caption's act is empty
# MUT field-key-dead          | IP-mailboxes-1.click-keys       | the Settings key's action is `{}` (MailboxesKeys)
# MUT way-out-dead            | IP-mailboxes-1.click-keys       | the Back key's action is `{}` (MailboxesKeys)
# MUT more-chip-dead          | IP-mailboxes-2.more-opens-17    | the "+27" chip's act does nothing
# MUT accounts-first-twenty   | IP-mailboxes-2.accounts-listed  | screen 17 lists the first 20 accounts
# MUT sub-line-wrong          | IP-mailboxes-2.sub-lines        | the sign-in line is the address (a failing account looks live)
# MUT tail-in-head            | IP-mailboxes-2.sub-line-whole   | the unread count is part of the shortenable address text (a narrow line cuts "5 unr…"); MailboxesAccountLine.tail empty
# MUT tick-act-removed        | IP-mailboxes-2.ticks            | act removed: no tick (MailboxesPhoneFeature.clickTargets)
# MUT shown-count-stale       | IP-mailboxes-2.ticks            | the second line keeps "30 of 30 shown" after the ticks
# MUT all-accounts-dead       | IP-mailboxes-2.all-accounts     | the All accounts line clears nothing
# MUT show-selected-dead      | IP-mailboxes-2.show-selected    | the Show selected act opens nothing
# MUT pinned-hidden           | IP-mailboxes-2.show-selected   | the inbox over ticked accounts drops a pinned mail of another account (the Mac shows a pinned mail on every account filter, on top)
# MUT filter-first-three      | IP-mailboxes-2.show-selected    | the filter keeps the first three accounts whatever is ticked
# MUT title-accounts-word     | IP-mailboxes-2.inbox-title      | the inbox's line says "3 accounts" (MailboxesScope.shown / InboxPhoneState.line)
# MUT back-lands-on-17        | IP-mailboxes-2.back-lands-on-16 | the inbox's Back returns to screen 17 (the mode is not left on the way into the inbox)
# MUT add-key-settings        | IP-mailboxes-2.add-key          | screen 17's right key is still the Settings gear (MailboxesKeys.set, accounts branch)
# MUT add-key-dead            | IP-mailboxes-2.add-key          | the "+" key is drawn and its act does nothing (openPart not called)
# MUT show-selected-in-scroll | IP-mailboxes-2.show-selected-in-view | "Show selected" sits after the 30 rows in the scroll again (not an inset above the foot): its frame is far below the foot's field
# MUT done-dead               | IP-mailboxes-2.done             | the Done act on screen 17 does nothing


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


TRANSPORT = re.compile(r"Errno|timed out|socket closed|Broken pipe|not connected|Expecting value|no socket|NoSocket", re.I)


def stack_tail(ctl, n=8):
    """The navigation record's NEWEST n entries per row (the record is oldest first, and a line is cut at 1500 characters: the whole record kept only the launch), compact:
    the act, the milliseconds since the first kept entry, and the paths; plus the router, shown path and handed path now."""
    try:
        rows = ctl.rows("iphone-root.stack")
    except Exception as e:                                     # noqa: BLE001 - an older build serves none
        return "not served (%s)" % str(e)[:80]
    out = []
    for row in rows:
        log = row.get("log") or []
        t0 = log[-n]["at_ms"] if len(log) >= n else (log[0]["at_ms"] if log else 0)
        out.append({"now": {k: v for k, v in row.items() if k != "log"}, "last": ["%s +%d router=%s path=%s" % (e.get("act"), e.get("at_ms", 0) - t0, e.get("router"), e.get("path")) for e in log[-n:]]})
    return "%r" % (out,)


def ctl_ok(ctl):
    """False for the stand-in of no app (NoSocket): its reads all raise, so no record can be added."""
    return not isinstance(ctl, NoSocket)


class Run:
    def __init__(self, ctl, clock=Clock):
        self.ctl, self.clock, self.cases, self.refused = ctl, clock, [], []

    def case(self, cid, fn):
        """fn returns (ok, detail); a read that failed makes the case NOT JUDGED, never green. A click the app refuses (no such act) is not a failed
        read: the effect it should have had is missing, so the case reads red and names the refusal."""
        self.refused = []
        try:
            ok, detail = fn()
        except Exception as e:      # noqa: BLE001 - Unreadable, a missing field, no socket
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        if self.refused and ok is not None:
            detail = "%s | refused clicks: %s" % (detail, "; ".join(self.refused))
        if ok is None and ctl_ok(self.ctl):                    # a NOT JUDGED line too: without the record it cannot be read
            detail = "%s | navigation record: %s" % (detail, stack_tail(self.ctl))
        if ok is False:                                        # a FAIL carries the navigation stack's own record: who moved the screen back
            detail = "%s | navigation record: %s" % (detail, stack_tail(self.ctl))
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def not_judged(self, cid, why):
        self.cases.append((cid, "NOT JUDGED", why))

    def until(self, read, ok):
        """Reads until ok(value), up to WAIT_S; returns the last value read."""
        end, got = self.clock.now() + WAIT_S, read()
        while not ok(got) and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def until_for(self, read, ok, secs):
        end, got = self.clock.now() + secs, read()
        while not ok(got) and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    # -- reads
    def surface(self):
        return self.ctl.uistate().get("surface")

    def title(self):
        return self.ctl.rows(AX + ".title")[0]

    def state(self):
        return self.ctl.rows(AX + ".state")[0]

    def rows(self):
        return self.ctl.rows(AX + ".rows")

    def chips(self):
        return self.ctl.rows(AX + ".chips")

    def inbox_title(self):
        rows = self.ctl.rows("iphone-inbox.title")
        return rows[0]["text"] if rows else None

    def inbox_line(self):
        """The line under the inbox's title (`iphone-inbox.title` row, field `line`, lane/inbox InboxPhoneProbe)."""
        rows = self.ctl.rows("iphone-inbox.title")
        return rows[0].get("line") if rows else None

    def where(self):
        return (self.surface(), self.title()["text"])

    def click(self, ax):
        try:
            self.ctl.click(ax)
            return True
        except Unreadable as e:
            if TRANSPORT.search(str(e)):
                raise
            self.refused.append("%s: %s" % (ax, str(e)[-80:]))
            return False

    # -- ways in
    def reach16(self, reset=True):
        """From a reset: the inbox's Back, then the word 'Mailboxes' on the Mailboxes surface. Returns what was read. `reset=False` (the real engine, which serves no
        `fixture` verb) acts on where the app stands: the inbox's Back only while the inbox is up."""
        if reset:
            self.ctl.send("fixture", "reset")
        if reset or self.surface() == "iphone-inbox":
            self.click("iphone-inbox.back")
        got = self.until(self.where, lambda w: w == ("iphone-mailboxes", "Mailboxes"))
        if got == ("iphone-mailboxes", "Mailboxes") and (self.state()["picked"] or self.state()["editing"]):
            self.click(AX + ".chip.all")
            if self.state()["editing"]:
                self.click(AX + ".edit")
        return got

    def reach17(self, reset=True):
        got = self.reach16(reset)
        if got != ("iphone-mailboxes", "Mailboxes"):
            return got
        self.click(AX + ".chip.more")
        return self.until(self.where, lambda w: w == ("iphone-mailboxes", "Accounts"))


def expected_icon(a):
    return a["icon_id"] if a.get("icon_id") in LIBRARY else "provider-default"


def cases_screen16(r):
    me = {}

    def on16():
        me["got"] = r.reach16()
        return me["got"] == ("iphone-mailboxes", "Mailboxes"), "surface and title read %s" % (me["got"],)
    ok = r.case("IP-mailboxes-1.on-16", on16)
    if not ok:
        why = "screen 16 was not reached (%s); %s" % (me.get("got"), REMEDY_WELCOME if str((me.get("got") or ("",))[0]).startswith(WELCOME) else "see IP-mailboxes-1.on-16")
        for cid in CASES16[1:]:
            r.not_judged(cid, why)
        return False
    chips, rows = r.chips(), r.rows()
    want = ["all"] + [a["id"] for a in ACCOUNTS[:CHIP_ACCOUNTS]] + ["more"]
    rest = TOTAL - CHIP_ACCOUNTS
    r.case("IP-mailboxes-1.chips", lambda: ([c["id"] for c in chips] == want and [c["title"] for c in chips][-1] == "+%d" % rest,
                                            "chips %s, last title %r (want %s and '+%d')" % ([c["id"] for c in chips], chips[-1]["title"], want, rest)))

    def emblems():
        bad = []
        for c in chips:
            a = next((x for x in ACCOUNTS if x["id"] == c["id"]), None)
            if a is None:
                continue
            got = (c.get("mark_icon"), str(c.get("mark_colour", "")).lower(), c.get("mark_label"))
            exp = (expected_icon(a), a["colour"].lower(), a["name"])
            if got != exp:
                bad.append("%s: drawn %s, SAMPLE %s" % (c["id"], got, exp))
        return not bad, "; ".join(bad) if bad else "each account chip carries its SAMPLE icon_id, colour and name"
    r.case("IP-mailboxes-1.chip-emblems", emblems)
    r.case("IP-mailboxes-1.outbox-absent-when-empty", lambda: ("outbox" not in [x["key"] for x in rows], "lines %s (the Outbox is drawn only while a mail waits)" % [x["key"] for x in rows[:2]]))
    boxes = [x for x in rows if x["kind"] == "mailbox"]
    r.case("IP-mailboxes-1.mailboxes", lambda: ([x["key"] for x in boxes] == EXPECT_BOXES, "mailboxes %s, want %s" % ([x["key"] for x in boxes], EXPECT_BOXES)))

    def counts():
        got = {x["key"]: x.get("count") for x in boxes}
        want_counts = {slug(n): (c if c else None) for n, c in SAMPLE_COUNT.items()}
        # All inboxes is the core's All view unread (FixtureCore.counts: "the file's fixed number stayed at 198 while the All tab said 228 after the seeded mail"):
        # the file's 198 is the number before the seeded mail, so the expected figure is read from the core, the source the screen must draw (never from the screen).
        live = r.ctl.core("split_tab/all/unread")
        if not isinstance(live, int) or isinstance(live, bool):
            return None, "the core's All view figure (split_tab/all/unread) reads %r: the All inboxes count cannot be judged" % (live,)
        want_counts["all-inboxes"] = live if live else None
        # VIPs: the engine counts the unread mail it holds in the "vips" category (root round 16, FixtureLabels.swift vipsUnreadLocked), so a fresh test engine serves 0
        # (no count drawn) and marking a VIP moves it; the file's typed 2 is no longer the figure. Read from the core, as All inboxes is.
        vips = r.ctl.core("counts/vips")
        if not isinstance(vips, int) or isinstance(vips, bool):
            return None, "the core's VIPs figure (counts/vips) reads %r: the VIPs count cannot be judged" % (vips,)
        want_counts["vips"] = vips if vips else None
        diff = {k: (got.get(k), want_counts.get(k)) for k in want_counts if got.get(k) != want_counts.get(k)}
        return not diff, "counts differ from the core (drawn, wanted; wanted is SAMPLE's, and for All inboxes the core's All view %s): %s" % (live, diff) if diff else "every count is the core's (SAMPLE's, All inboxes from the All view = %s), none drawn where there is none" % live
    r.case("IP-mailboxes-1.mailbox-counts", counts)
    labels = [x["title"] for x in rows if x["kind"] == "label"]
    r.case("IP-mailboxes-1.labels", lambda: (labels == EXPECT_LABELS, "labels %s, want %s" % (labels, EXPECT_LABELS)))
    smart = [x["title"] for x in rows if x["kind"] == "smart"]
    r.case("IP-mailboxes-1.smart-folders", lambda: (smart == EXPECT_SMART, "smart folders %s, want %s" % (smart, EXPECT_SMART)))
    kinds = [x["kind"] for x in rows]
    order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
    r.case("IP-mailboxes-1.section-order", lambda: (order == ["mailbox", "label", "smart", "door"], "sections in order %s" % order))
    doors = [(x["key"], x["title"], x["ax"]) for x in rows if x["kind"] == "door"]
    want_doors = [("people", "People", AX + ".people"), ("notes", "Notes", AX + ".notes")]
    r.case("IP-mailboxes-1.doors-drawn", lambda: (doors == want_doors, "doors drawn %s, want %s (their acts are the people part's)" % (doors, want_doors)))
    return True


CASES16 = ["IP-mailboxes-1.on-16", "IP-mailboxes-1.chips", "IP-mailboxes-1.chip-emblems", "IP-mailboxes-1.outbox-absent-when-empty", "IP-mailboxes-1.mailboxes",
           "IP-mailboxes-1.mailbox-counts", "IP-mailboxes-1.labels", "IP-mailboxes-1.smart-folders", "IP-mailboxes-1.section-order", "IP-mailboxes-1.doors-drawn",
           "IP-mailboxes-1.click-chip", "IP-mailboxes-1.click-edit", "IP-mailboxes-1.click-mailbox", "IP-mailboxes-1.click-label",
           "IP-mailboxes-1.click-built-in-label", "IP-mailboxes-1.click-smart", "IP-mailboxes-1.click-labels", "IP-mailboxes-1.click-keys", "IP-mailboxes-1.outbox-first", "IP-mailboxes-1.line-pitch", "IP-mailboxes-1.vips-follow-people"]


def opens(r, ax, want_title):
    """From screen 16: click one line, wait for the inbox and its title."""
    if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
        return None, "screen 16 not reached"
    r.click(ax)
    got = r.until(lambda: (r.surface(), r.inbox_title()), lambda w: w[0] == "iphone-inbox" and w[1] == want_title)
    return got == ("iphone-inbox", want_title), "after %s: surface and inbox title read %s, want inbox and %r" % (ax, got, want_title)


def cases_controls(r):
    """Owner's rule of 8 Nov: every control of the screen is clicked once and its outcome read."""
    def chip():
        if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        ids = [c["id"] for c in r.chips() if c["id"] not in ("all", "more")]
        out = []
        for i in ids:
            r.click("%s.chip.%s" % (AX, i))
            out.append((i, r.until(lambda: [c["id"] for c in r.chips() if c["on"]], lambda v, i=i: v == [i])))
        r.click(AX + ".chip.all")
        back = r.until(lambda: [c["id"] for c in r.chips() if c["on"]], lambda v: v == ["all"])
        bad = ["chip %s: on %s" % (i, got) for i, got in out if got != [i]]
        return not bad and back == ["all"] and len(ids) == CHIP_ACCOUNTS, "each of %d account chips alone on after its tap (%s), All on after All (%s)" % (len(ids), bad or "ok", back)
    r.case("IP-mailboxes-1.click-chip", chip)

    def edit():
        if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        r.click(AX + ".edit")
        e1 = r.until(lambda: r.state()["editing"], lambda v: v is True)
        r.click(AX + ".mailbox.junk")
        h1 = r.until(lambda: r.state()["hidden"], lambda v: v == ["junk"])
        r.click(AX + ".edit")
        e2 = r.until(lambda: r.state()["editing"], lambda v: v is False)
        drawn = [x["key"] for x in r.rows() if x["kind"] == "mailbox"]
        r.click(AX + ".edit")                                 # put it back: show Junk again, Edit off
        r.click(AX + ".mailbox.junk")
        r.click(AX + ".edit")
        back = r.until(lambda: (r.state()["hidden"], r.state()["editing"]), lambda v: v == ([], False))
        ok = e1 is True and h1 == ["junk"] and e2 is False and "junk" not in drawn and back == ([], False)
        return ok, "Edit on %s; Junk tapped in Edit, hidden %s; Edit off %s, Junk drawn outside Edit %s; restored %s" % (e1, h1, e2, "junk" in drawn, back)
    r.case("IP-mailboxes-1.click-edit", edit)
    def mailboxes():
        titles = {slug(n): n for n in ORDER}
        titles.update({"outbox": "Outbox", "all-inboxes": "All inboxes"})   # the inbox's word for no scope is the Mac's name "All inboxes" (the lead's ruling; InboxPhoneState.title)
        bad = []
        for key in EXPECT_BOXES:
            ok, detail = opens(r, AX + (".all" if key == "all-inboxes" else ".mailbox." + key), titles[key])
            if ok is None:
                return None, detail
            if not ok:
                bad.append(detail)
        return not bad, "; ".join(bad) if bad else "every one of the %d mailbox lines opens the inbox titled with its name" % len(EXPECT_BOXES)
    r.case("IP-mailboxes-1.click-mailbox", mailboxes)
    def label():
        bad = []
        for name in [l["name"] for l in FX["labels"]]:       # the owner's labels: each filters the inbox (a built-in label is a pinned tab, the next case)
            if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
                return None, "screen 16 not reached"
            key = next((x["key"] for x in r.rows() if x["kind"] == "label" and x["title"] == name), "")
            ok, detail = opens(r, AX + ".label." + key, name)
            if ok is None:
                return None, detail
            if not ok:
                bad.append(detail)
        return not bad, "; ".join(bad) if bad else "every owner label opens the inbox titled with its name"
    r.case("IP-mailboxes-1.click-label", label)

    def built_in():
        if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        row = next(x for x in r.rows() if x["kind"] == "label" and x["title"] == BUILT_IN_LABELS[0])
        r.click(AX + ".label." + row["key"])
        got = r.until(lambda: (r.surface(), r.ctl.uistate().get("tab")), lambda w: w[0] == "iphone-inbox" and w[1] == row["key"])
        return got == ("iphone-inbox", row["key"]), "after the built-in label %r surface and tab read %s, want the inbox on tab %r" % (BUILT_IN_LABELS[0], got, row["key"])
    r.case("IP-mailboxes-1.click-built-in-label", built_in)

    def smart():
        bad = []
        for name in EXPECT_SMART:
            if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
                return None, "screen 16 not reached"
            key = next((x["key"] for x in r.rows() if x["kind"] == "smart" and x["title"] == name), "")
            ok, detail = opens(r, AX + ".smart." + key, name)
            if ok is None:
                return None, detail
            if not ok:
                bad.append(detail)
        return not bad, "; ".join(bad) if bad else "every smart folder opens the inbox titled with its name"
    r.case("IP-mailboxes-1.click-smart", smart)

    def labels():
        if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        r.click(AX + ".labels")
        got = r.until(r.surface, lambda s: s == SURFACES["labels"])
        return got == SURFACES["labels"], "after the Labels caption the surface reads %r, want %r" % (got, SURFACES["labels"])
    r.case("IP-mailboxes-1.click-labels", labels)

    def keys():
        if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        f = r.ctl.rows("iphone-frame.state")[0]
        want_keys = ["%s.key.way-out" % AX, "%s.key.field-key" % AX]
        mode = f.get("mode")
        if mode == "column":                                   # the closed Duo: the keys stand in the side column (way out, Edit, the field's key); the order is the frame's
            want_keys = ["%s.key.way-out" % AX, "%s.key.tools.0" % AX, "%s.key.field-key" % AX]
            want_words = ["Back", "Edit", "Settings"]
            ok_keys = sorted(f.get("keys") or []) == sorted(want_keys) and sorted(f.get("words") or []) == sorted(want_words)
            if not ok_keys or f.get("field") != "%s.key.field" % AX or f.get("field_word") != "Go to…":
                return False, "the column draws keys/words/field/phrase %s, want the set %s" % ((f.get("keys"), f.get("words"), f.get("field"), f.get("field_word")), (want_keys, want_words, AX + ".key.field", "Go to…"))
            want_keys = [want_keys[0], want_keys[2]]            # the doors pressed below: Back and Settings
        elif mode != "foot":
            return None, "the frame draws mode %r here, neither the phone's foot nor the closed Duo's column" % (mode,)
        else:
            read = (f.get("keys"), f.get("words"), f.get("field"), f.get("field_word"))
            if read != (want_keys, ["Back", "Settings"], "%s.key.field" % AX, "Go to…"):
                return False, "the frame draws keys/words/field/phrase %s, want %s" % (read, (want_keys, ["Back", "Settings"], AX + ".key.field", "Go to…"))
        out = []
        for ax, want in ((want_keys[1], SURFACES["settings"]), ("%s.key.field" % AX, SURFACES["palette"]), (want_keys[0], SURFACES["inbox"])):
            if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
                return None, "screen 16 not reached before %s" % ax
            r.click(ax)
            out.append((ax.rsplit(".", 1)[1], r.until(r.surface, lambda s, w=want: s == w), want))
        bad = ["%s opened %r, want %r" % o for o in out if o[1] != o[2]]
        return not bad, "; ".join(bad) if bad else "Settings, Go to… and Back each open their screen: %s" % [o[1] for o in out]
    r.case("IP-mailboxes-1.click-keys", keys)


CASES17 = ["IP-mailboxes-2.more-opens-17", "IP-mailboxes-2.accounts-listed", "IP-mailboxes-2.sub-lines", "IP-mailboxes-2.sub-line-whole", "IP-mailboxes-2.ticks", "IP-mailboxes-2.all-accounts",
           "IP-mailboxes-2.show-selected", "IP-mailboxes-2.inbox-title", "IP-mailboxes-2.back-lands-on-16", "IP-mailboxes-2.done", "IP-mailboxes-2.add-key", "IP-mailboxes-2.show-selected-in-view", "IP-mailboxes-2.line-geometry", "IP-mailboxes-2.note-at-list-end"]


def cases_outbox(r):
    """A message sent while the network is off waits in the Outbox: screen 16 then draws it first, with its count. The mail goes through the new-message door
    as the composer part's check does (checks/composerphone-check.py drive_new): New mail on the bar, To takes two letters and the person, a subject, a body, Send,
    the clock moves past the undo window so the composer closes, then the inbox's Back. A step that does not answer makes the case NOT JUDGED naming it."""
    def waiting():
        c = r.ctl
        c.send("fixture", "reset")
        c.send("fixture", "offline", "on")
        try:
            def step(ax, want):
                r.click(ax)
                got = r.until(r.surface, lambda s: s == want)
                return None if got == want else "step %s did not reach %s (got %r)" % (ax, want, got)
            bad = step(DOOR, C)
            if bad:
                return None, bad + " (the new-message door)"
            r.click(C + ".to")
            c.type("Li")
            names = r.until(lambda: {x.get("name"): x.get("ax") for x in c.rows(COMPL)}, lambda d: LINEA["sender"] in d)
            if LINEA["sender"] not in names:
                return None, "To listed %s after two letters, not %r (the new-message door)" % (sorted(n for n in names if n), LINEA["sender"])
            r.click(names[LINEA["sender"]])
            r.click(C + ".subject")
            c.type(SUBJECT)
            r.click(C + ".body")
            c.type(BODY_TEXT)
            r.click(composer_doors.door_when_ready(c, "send"))
            n = r.until(lambda: c.core("outbox_entry/count"), lambda v: isinstance(v, int) and v >= 1)
            if not isinstance(n, int) or n < 1:
                return None, "Send wrote no outbox entry (outbox_entry/count reads %r)" % (n,)
            c.send("clock", "advance", WINDOW + 1)
            if r.until(r.surface, lambda s: s != C) == C:
                return None, "the composer did not close after the undo window (clock advanced %d s)" % (WINDOW + 1)
            if r.surface() == "iphone-inbox":
                r.click("iphone-inbox.back")
            got = r.until(r.where, lambda w: w == ("iphone-mailboxes", "Mailboxes"))
            if got != ("iphone-mailboxes", "Mailboxes"):
                return None, "screen 16 not reached with a mail waiting (%s)" % (got,)
            first = r.rows()[0]
            return (first["key"] == "outbox" and first["title"] == "Outbox" and first.get("count") == 1,
                    "first line %s (want the Outbox with count 1; the core holds %s outbox entries)" % ({k: first.get(k) for k in ("key", "title", "count")}, n))
        finally:
            c.send("fixture", "offline", "off")
    r.case("IP-mailboxes-1.outbox-first", waiting)


def cases_vips(r):
    """The VIPs line follows the engine: a VIP marked through the People door (its screen, a person, its VIP act) raises the Mailboxes figure by that person's
    unread mail. The expected rise is counted from SAMPLE's mail of the sender the act marks (the first mail of the person's page, whose address the page says).
    A door that does not answer makes the case NOT JUDGED naming it."""
    def figure():
        v = next((x for x in r.rows() if x["key"] == "vips"), None)
        return (v or {}).get("count") or 0

    def follow():
        c = r.ctl
        if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        before = figure()
        r.click(AX + ".people")
        if r.until(r.surface, lambda s: s == PEOPLE) != PEOPLE:
            return None, "the People door (%s.people) did not open %s" % (AX, PEOPLE)
        drawn = r.until(lambda: {p.get("name"): p.get("ax") for p in c.rows(PEOPLE + ".people")}, lambda d: LINEA["sender"] in d)
        if LINEA["sender"] not in drawn:
            return None, "the People list (%s.people) does not hold %r: %s" % (PEOPLE, LINEA["sender"], sorted(n for n in drawn if n))
        row_ax = drawn[LINEA["sender"]]                      # the id People itself gives the row it draws for this person
        r.click(row_ax)
        kind = r.until(lambda: (c.rows(PEOPLE + ".page") or [{}])[0].get("kind"), lambda k: k == "contact")
        if kind != "contact":
            return None, "a tap on %r (%s) in People did not open the person's page (page kind %r)" % (LINEA["sender"], row_ax, kind)
        opened = r.until(lambda: (c.rows(PEOPLE + ".contact") or [{}])[0].get("name"), lambda n: n is not None)   # the page row follows the page word by a moment
        if opened != LINEA["sender"]:
            return None, "a tap on %r (%s) opened the page of %r (page row read for %.0f s), not that person's: the People part's fault, the VIP step is not judged" % (LINEA["sender"], row_ax, opened, WAIT_S)
        mail = c.rows(PEOPLE + ".contact.messages")
        if not mail:
            return None, "the person's page lists no mail (%s.contact.messages): the sender the VIP act marks is unknown" % PEOPLE
        address = str(mail[0]["address"]).strip().lower()
        rise = sum(1 for m in FX["messages"] if m["from"].strip().lower() == address and m.get("unread"))
        if rise == 0:
            return None, "SAMPLE holds no unread mail of %s: a rise of the VIPs figure cannot be shown" % address
        r.click(PEOPLE + ".contact.vip")
        if r.until(lambda: (c.rows(PEOPLE + ".contact") or [{}])[0].get("vip"), lambda v: v is True) is not True:
            return None, "the VIP act of the People door (%s.contact.vip) did not mark the person" % PEOPLE
        # Back to Mailboxes by the People screen's own way-out key, EXACTLY two presses (owner: every control is pressed once, with a visible outcome): the person's
        # page to the list, then the list to Mailboxes. After each press the reading must move to the expected one within WAIT_S; a press that leaves it unchanged,
        # or a third press being needed, is a FAIL (the app's or the navigation's), never a pass and never NOT JUDGED.
        def reading():
            return (r.surface(), (c.rows(PEOPLE + ".page") or [{}])[0].get("kind"))
        steps, refused = [("before press 1", reading())], []
        for n, want in ((1, lambda w: w[0] == PEOPLE and w[1] == "list"), (2, lambda w: w[0] == "iphone-mailboxes")):
            mark = len(r.refused)
            r.click(WAY_OUT_KEY)
            refused += r.refused[mark:]
            steps.append(("after press %d" % n, r.until(reading, want)))
            if not want(steps[-1][1]):
                return False, "the way-out key pressed %d time(s) left People unmoved: readings (screen word, People page kind) %s; refused presses %s; want %s after press 1 and the screen word iphone-mailboxes after press 2 (the Back from People is a pop)" % (
                    n, steps, refused or "none", '("iphone-people", "list")')
        after = r.until(figure, lambda v: v == before + rise)
        return after == before + rise, "VIPs figure %d before, %d after marking %s (wanted %d: its %d unread mail)" % (before, after, address, before + rise, rise)
    r.case("IP-mailboxes-1.vips-follow-people", follow)


def page_mark(ctl, surface):
    """The stack's mark behind a pushed screen (`iphone-root.page.<surface>`, PhoneStackMark, journeys/lib/pagedrawn.py `drawn`): its frame when the screen is on the
    phone, else the refusal's words. Printed beside the rows so a failing line says whether the page was gone or the mail was truly listed."""
    try:
        f = (ctl.measure("iphone-root.page." + surface) or {}).get("frame") or {}
        return "drawn at x %.0f w %.0f" % (f.get("x", -1), f.get("w", 0)) if f else "no frame"
    except Exception as e:                                     # noqa: BLE001
        return "not drawn (%s)" % str(e)[-70:]


SAMPLE_PINNED = [m["id"] for m in FX["messages"] if m.get("pinned")]


def account_view(rows, accounts):
    """The Mac's accepted rule (journeys/J1.py:320, J1.4/on-every-account-filter): a PINNED mail shows on EVERY account filter, on top; every other row belongs to a
    ticked account. `rows` are the inbox rows as the app reports them (id, account, pinned). Returns (strays, missing, misplaced): unpinned rows of another account,
    the sample's pinned mails not listed, and whether an unpinned row stands above a pinned one."""
    strays = sorted({x.get("account") for x in rows if not x.get("pinned") and x.get("account") not in accounts})
    missing = [i for i in SAMPLE_PINNED if i not in [x.get("id") for x in rows]]
    flags = [bool(x.get("pinned")) for x in rows]
    misplaced = any(not a and b for a, b in zip(flags, flags[1:]))
    return strays, missing, misplaced


def frame_number(name):
    """A number the frame declares (`static let name: CGFloat = N` in any file of Sources/Features/PhoneFrame), or the self-test's stand-in text."""
    text = FRAME_TEXT.get("text")
    if text is None:
        folder = os.path.join(ROOT, "Sources", "Features", "PhoneFrame")
        text = "\n".join(open(os.path.join(folder, n), encoding="utf-8").read() for n in sorted(os.listdir(folder)) if n.endswith(".swift")) if os.path.isdir(folder) else ""
    m = re.search(r"static let %s:\s*CGFloat\s*=\s*([\d.]+)" % name, text)
    if not m:
        raise Unreadable("the frame does not declare %s in this tree" % name)
    return float(m.group(1))


def cases_duo_title(r):
    """The closed Duo only (the frame's mode is "column"): the frame's head already keeps the drawn 22 above the title (`PhoneHead.closedDuo`), so on screens 16 and
    17 the head block's top stands within 2 points of the page's top (`iphone-mailboxes.page`), and on screen 16 the chips line starts within 2 points of the head
    block's bottom. On the phone the case is not part of the run."""
    def case():
        if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        a = AX + ".edit"
        try:
            f = measure_frames(r, a, AX + ".page", AX + ".head", AX + ".chip.all")
        except Exception as e:                                 # noqa: BLE001
            return None, "the page, the head block or the chips line of screen 16 cannot be measured: %s" % str(e)[-120:]
        home_off = f[AX + ".head"]["y"] - f[AX + ".page"]["y"]
        gap = f[AX + ".chip.all"]["y"] - (f[AX + ".head"]["y"] + f[AX + ".head"]["h"])
        r.click(AX + ".chip.more")
        if r.until(r.where, lambda w: w == ("iphone-mailboxes", "Accounts")) != ("iphone-mailboxes", "Accounts"):
            return None, "screen 17 not reached"
        try:
            pg, hd = r.ctl.measure(AX + ".page")["frame"], r.ctl.measure(AX + ".head")["frame"]
        except Exception as e:                                 # noqa: BLE001
            return None, "the page or the head block of screen 17 cannot be measured: %s" % str(e)[-120:]
        acc_off = hd["y"] - pg["y"]
        ok = abs(home_off) <= 2 and abs(acc_off) <= 2 and abs(gap) <= 2
        return ok, "head top from the page top: Mailboxes %.1f, Accounts %.1f (at most 2); chips line from the head block's bottom %.1f (at most 2)" % (home_off, acc_off, gap)
    r.case("IP-mailboxes-1.duo-title-top", case)


def cases_pitch(r):
    """The line pitch of screen 16: a line is the tile plus the frame's vertical padding twice (kit.css `.gr{padding:10px ... 10px}`, the 29 tile): 49, and the
    boxes are measured on the screen: the row, its tile, its word. A row taller than that names the element that is too tall in the failing line."""
    def case():
        if r.reach16() != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        want = 2 * frame_number("groupRowPadV") + frame_number("groupTile")
        ax = AX + ".all"
        try:
            fr = measure_frames(r, AX + ".edit", ax, ax + ".tile", ax + ".word", ax + ".count", ax + ".trail", ax + ".inner")
        except Exception as e:                                 # noqa: BLE001
            return None, "a frame cannot be measured (after one redraw with the probe on): %s" % str(e)[-120:]
        parts = {k: fr[ax + "." + k]["h"] for k in ("tile", "word", "count", "trail", "inner")}
        row = fr[ax]["h"]
        tallest = max(("tile", "word", "count", "trail"), key=lambda k: parts[k])
        pads = row - parts["inner"]          # what the row adds around its content: the frame's padding twice (20) when nothing else sits there
        return abs(row - want) < 0.5 and abs(parts["tile"] - frame_number("groupTile")) < 0.5, \
            "a line is %.2f high (want %.2f = 2 x %s + %s); its content %.2f (tallest part: %s %.2f), the row adds %.2f around it (want %.2f); parts %s" % (
                row, want, frame_number("groupRowPadV"), frame_number("groupTile"), parts["inner"], tallest, parts[tallest], pads, 2 * frame_number("groupRowPadV"),
                {k: round(v, 2) for k, v in parts.items()})
    r.case("IP-mailboxes-1.line-pitch", case)


DRAWN_ACCOUNT_LINE = float(const("PHONE_TWO_LINE_ROW_PT")) if os.path.exists(os.path.join(ROOT, "docs", "CONSTANTS.md")) and "PHONE_TWO_LINE_ROW_PT" in open(os.path.join(ROOT, "docs", "CONSTANTS.md"), encoding="utf-8").read() else 57.0     # the ledger row PHONE_TWO_LINE_ROW_PT (57; the stand-in value until the row is in this tree); the rendered board's account lines stand 57.0 apart (the lead's script on the separators, 21 Nov; the css names no line height for the small line)


def cases_accounts_geometry(r):
    """Screen 17's lines: a line is its content (the name over the address line) plus the frame's padding twice, nothing else; the note stands at the END of the list,
    below the last account. The boxes are measured; the failing line names the parts. (Drawn pitch 57 against 60 built: the content must be name + address.)"""
    def lines():
        if r.reach17() != ("iphone-mailboxes", "Accounts"):
            return None, "screen 17 not reached"
        rows = r.ctl.rows(AX + ".accounts")
        if len(rows) < 2:
            return None, "screen 17 lists %d account(s)" % len(rows)
        a = "%s.account.%s.tick" % (AX, rows[0]["id"])
        try:
            fr = measure_frames(r, a, a, a + ".name", a + ".sub", a + ".inner")
        except Exception as e:                                 # noqa: BLE001
            return None, "a frame cannot be measured (after one redraw with the probe on): %s" % str(e)[-120:]
        row, name, sub, inner = fr[a]["h"], fr[a + ".name"]["h"], fr[a + ".sub"]["h"], fr[a + ".inner"]["h"]
        pad = 2 * frame_number("groupRowPadV")
        drawn = DRAWN_ACCOUNT_LINE
        ok = abs(row - inner - pad) < 0.5 and abs(inner - (name + sub)) < 0.5 and abs(row - drawn) < 0.5
        return ok, "an account line is %.2f high: content %.2f (name %.2f + address %.2f), the row adds %.2f (want %.2f), so the content is %s" % (
            row, inner, name, sub, row - inner, pad, "name + address" if abs(inner - (name + sub)) < 0.5 else "%.2f more than name + address: another part is taller" % (inner - name - sub)) + "; the line is %.2f, the rendered drawing's 57.0 apart (off %.2f)" % (row, row - drawn)
    r.case("IP-mailboxes-2.line-geometry", lines)

    def note_at_end():
        if r.reach17() != ("iphone-mailboxes", "Accounts"):
            return None, "screen 17 not reached"
        rows = r.ctl.rows(AX + ".accounts")
        last = "%s.account.%s.tick" % (AX, rows[-1]["id"])
        try:
            fr = measure_frames(r, "%s.account.%s.tick" % (AX, rows[0]["id"]), last, AX + ".note")
        except Exception as e:                                 # noqa: BLE001
            return None, "a frame cannot be measured: %s" % str(e)[-120:]
        gap = fr[AX + ".note"]["y"] - (fr[last]["y"] + fr[last]["h"])
        return 0 <= gap < 60, "the note stands %.0f points under the last account line (it belongs at the list's end, right under the card)" % gap
    r.case("IP-mailboxes-2.note-at-list-end", note_at_end)


def measure_frames(r, tick_ax, *ids):
    """The drawn frames of `ids`. The probe mounts its readers only after the first `measure` asks, so a view already on screen has none then: on a miss the
    tick is pressed twice (the screen redraws with the probe on, the same account ticked again) and the frames are asked again. Returns {id: frame};
    raises the last refusal when a frame is still missing."""
    try:
        return {i: r.ctl.measure(i)["frame"] for i in ids}
    except Exception:                                          # noqa: BLE001 - the first ask turns the probe on
        r.click(tick_ax)
        r.click(tick_ax)
        return {i: r.ctl.measure(i)["frame"] for i in ids}


def cases_screen17(r):
    me = {}

    def more():
        me["got"] = r.reach17()
        return me["got"] == ("iphone-mailboxes", "Accounts"), "after the +%d chip surface and title read %s" % (TOTAL - CHIP_ACCOUNTS, me["got"])
    if not r.case("IP-mailboxes-2.more-opens-17", more):
        for cid in CASES17[1:]:
            r.not_judged(cid, "screen 17 was not reached (%s)" % (me.get("got"),))
        return
    acc = r.ctl.rows(AX + ".accounts")
    r.case("IP-mailboxes-2.accounts-listed", lambda: ([a["id"] for a in acc] == [a["id"] for a in ACCOUNTS], "%d accounts listed, SAMPLE has %d" % (len(acc), TOTAL)))

    def sub():
        by = {a["id"]: a.get("line", "") for a in acc}
        failing = FX["states"]["sync"]["failing_account"]
        ok = by.get(failing) == "Needs sign-in" and by.get("acc-01", "").startswith(ACCOUNTS[0]["address"])
        return ok, "%s reads %r (want 'Needs sign-in'), acc-01 reads %r (want it to start with its address)" % (failing, by.get(failing), by.get("acc-01"))
    r.case("IP-mailboxes-2.sub-lines", sub)

    def whole():
        """The line under a name has two parts: the address (the view shortens it in its middle when narrow) and the count (`tail`, drawn whole at every width).
        Every row: line = head + tail; an address line carries its SAMPLE unread count in the tail, never in the head; a sign-in or paused line has no tail."""
        bad = []
        for a in acc:
            sample = next((x for x in ACCOUNTS if x["id"] == a["id"]), {})
            head, tail, line = a.get("line_head"), a.get("line_tail"), a.get("line", "")
            if head is None or tail is None:
                return None, "row %s carries no line_head/line_tail: the app's account rows do not say how the line is split" % a["id"]
            want_tail = " \u00b7 %d unread" % sample["unread"] if (head == a["address"] and sample.get("unread", 0) > 0) else ""
            if head + tail != line or tail != want_tail or (head != a["address"] and head not in ("Needs sign-in", "Paused")):
                bad.append("%s: head %r tail %r line %r (want tail %r)" % (a["id"], head, tail, line, want_tail))
        return not bad, "; ".join(bad[:3]) if bad else "all %d rows end with a whole, separate count (or none)" % len(acc)
    r.case("IP-mailboxes-2.sub-line-whole", whole)

    def ticks():
        for a in PICK:
            r.click("%s.account.%s.tick" % (AX, a))
        picked = r.until(lambda: r.state()["picked"], lambda v: v == sorted(PICK))
        words = r.until(lambda: r.title().get("sub"), lambda v: v == PICK_WORDS)
        return picked == sorted(PICK) and words == PICK_WORDS, "after three ticks picked %s (want %s) and the second line reads %r (want %r)" % (picked, sorted(PICK), words, PICK_WORDS)
    r.case("IP-mailboxes-2.ticks", ticks)

    def all_accounts():
        r.click(AX + ".accounts.all")
        picked = r.until(lambda: r.state()["picked"], lambda v: v == [])
        for a in PICK:                                          # tick them again for the next cases
            r.click("%s.account.%s.tick" % (AX, a))
        r.until(lambda: r.state()["picked"], lambda v: v == sorted(PICK))
        return picked == [], "after All accounts the ticked accounts read %s" % (picked,)
    r.case("IP-mailboxes-2.all-accounts", all_accounts)

    def show():
        r.click(AX + ".show-selected")
        got = r.until(lambda: (r.surface(), r.ctl.rows("iphone-inbox.list")),
                      lambda w: w[0] == "iphone-inbox" and len(w[1]) > 0 and not account_view(w[1], PICK)[0])
        rows = got[1]
        stray, missing, misplaced = account_view(rows, PICK)
        return got[0] == "iphone-inbox" and bool(rows) and not stray and not missing and not misplaced, \
            "after Show selected the surface reads %r, %d rows, unpinned rows of other accounts %s, pinned mails missing %s, an unpinned row above a pinned one: %s (a pinned mail shows on every account filter, on top, as on the Mac)" % (got[0], len(rows), stray, missing, misplaced)
    r.case("IP-mailboxes-2.show-selected", show)
    r.case("IP-mailboxes-2.inbox-title", lambda: ((r.inbox_title(), r.inbox_line()) == (SEVERAL_TITLE, PICK_WORDS),
                                                  "the inbox title reads %r and the line under it %r, want %r and %r" % (r.inbox_title(), r.inbox_line(), SEVERAL_TITLE, PICK_WORDS)))

    def back():
        r.click("iphone-inbox.back")
        got = r.until(r.where, lambda w: w == ("iphone-mailboxes", "Mailboxes"))
        return got == ("iphone-mailboxes", "Mailboxes"), "after the inbox's Back surface and title read %s, want screen 16" % (got,)
    r.case("IP-mailboxes-2.back-lands-on-16", back)

    def done():
        got = r.reach17()
        if got != ("iphone-mailboxes", "Accounts"):
            return None, "screen 17 not reached (%s)" % (got,)
        r.click(AX + ".done")
        got = r.until(r.where, lambda w: w == ("iphone-mailboxes", "Mailboxes"))
        return got == ("iphone-mailboxes", "Mailboxes"), "after Done surface and title read %s, want screen 16" % (got,)
    r.case("IP-mailboxes-2.done", done)

    def add_key():
        got = r.reach17()
        if got != ("iphone-mailboxes", "Accounts"):
            return None, "screen 17 not reached (%s)" % (got,)
        f = r.ctl.rows("iphone-frame.state")[0]
        mode = f.get("mode")
        if mode == "column":                                   # the closed Duo: Back, Done and the + key stand in the column (the order is the frame's)
            want = ([AX + ".key.way-out", AX + ".key.act", ADD_ID], ["Back", "Done", "Add account"])
            read = (sorted(f.get("keys") or []), sorted(f.get("words") or []))
            if read != (sorted(want[0]), sorted(want[1])):
                return False, "the column of screen 17 draws keys/words %s, want the set %s" % ((f.get("keys"), f.get("words")), want)
        elif mode != "foot":
            return None, "the frame draws mode %r here, neither the phone's foot nor the closed Duo's column" % (mode,)
        else:
            want = ([AX + ".key.way-out", ADD_ID], ["Back", "Add account"])
            read = (f.get("keys"), f.get("words"))
            if read != want:
                return False, "the foot of screen 17 draws keys/words %s, want %s (Back, then the + key that adds an account)" % (read, want)
        door = r.ctl.rows(AX + ".add-door")[0]
        if not door.get("registered"):
            return None, "the + key is drawn as the drawing has it, but the screen %s is not registered yet (the quick start part's screen arrives with its merge): its outcome is not judged" % door.get("surface")
        r.click(ADD_ID)
        got = r.until(r.surface, lambda s: s == ADD_SCREEN)
        more = ""
        if got != ADD_SCREEN:                                  # say what the screen itself answers: its own rows mean the stack shows it while the word is stale
            try:
                own = r.ctl.rows(ADD_SCREEN + ".state")
            except Exception as e:                             # noqa: BLE001
                own = "no answer (%s)" % str(e)[-60:]
            more = "; %s.state rows: %s; frame keys now %s" % (ADD_SCREEN, own, (r.ctl.rows("iphone-frame.state") or [{}])[0].get("keys"))
        return got == ADD_SCREEN, "after the + key (%s, whose act calls PhoneRouter.openPart(%r) after chip.more opened screen 17) the surface reads %r, want %r%s" % (ADD_ID, ADD_SCREEN, got, ADD_SCREEN, more)
    r.case("IP-mailboxes-2.add-key", add_key)

    def in_view():
        """With 30 accounts and one ticked, "Show selected" is ON SCREEN above the foot's field (nobody scrolls 30 lines to reach it), and pressing it shows that
        account's mail. Frames are the drawn ones (`measure`, window points, origin top left); a frame that cannot be measured makes the case NOT JUDGED."""
        got = r.reach17()
        if got != ("iphone-mailboxes", "Accounts"):
            return None, "screen 17 not reached (%s)" % (got,)
        one = next(a["id"] for a in ACCOUNTS if any(m["account"] == a["id"] for m in FX["messages"]))      # an account that holds sample mail
        r.click("%s.account.%s.tick" % (AX, one))
        if r.until(lambda: r.state()["picked"], lambda v: v == [one]) != [one]:
            return None, "the tick of %s did not register" % one
        try:
            fr = measure_frames(r, "%s.account.%s.tick" % (AX, one), AX + ".show-selected", AX + ".key.field")
            key, field = fr[AX + ".show-selected"], fr[AX + ".key.field"]
        except Exception as e:                                 # noqa: BLE001
            return None, "a frame cannot be measured (after one redraw with the probe on): %s" % str(e)[-120:]
        visible = key["h"] > 0 and key["y"] >= 0 and key["y"] + key["h"] <= field["y"]
        if not visible:
            return False, "with %d accounts and one ticked, Show selected is drawn at y %.0f to %.0f, the foot's field starts at y %.0f: it is not on screen above the foot" % (len(ACCOUNTS), key["y"], key["y"] + key["h"], field["y"])
        r.click(AX + ".show-selected")
        # The inbox is built again around the press (the navigation record shows the page appear, go and appear again within ~200 ms), so the first non-empty read can be
        # a list of the moment before the filter landed. The list is SETTLED when every row is the ticked account's: wait for that up to WAIT_S; a list that is still
        # mixed after it is the app's (a persistent stray fails here, with the count per account and the filter the app holds).
        full = r.until_for(lambda: r.ctl.rows("iphone-inbox.list"), lambda v: len(v) > 0 and not account_view(v, [one])[0], WAIT_S)
        rows = [x.get("account") for x in full]
        stray, missing, misplaced = account_view(full, [one])
        count = {a: rows.count(a) for a in sorted(set(rows))}
        odd = [{k: x.get(k) for k in ("id", "account", "pinned", "sender", "subject")} for x in full if x.get("account") != one]
        held = r.state().get("picked")
        return r.surface() == "iphone-inbox" and bool(rows) and not stray and not missing and not misplaced, "pinned mails missing %s, an unpinned row above a pinned one %s; the inbox page mark: %s; ticked %s (the app holds the ticks %s); Show selected at y %.0f to %.0f above the field (y %.0f); pressed: the inbox shows %d rows %s, unpinned rows of other accounts %s; the rows of other accounts: %s" % (missing, misplaced, page_mark(r.ctl, "iphone-inbox"), one, held, key["y"], key["y"] + key["h"], field["y"], len(rows), count, stray, odd)
    r.case("IP-mailboxes-2.show-selected-in-view", in_view)


GUARD = re.compile(r"guard[^\n]*host\.kind\s*==\s*\.fixture[^\n]*else\s*\{\s*return\s*(\[\]|nil)")


def cases_src(r, extra=""):
    """The part's Swift on the real engine. The rig runs the test engine only, so no driven case can see the real engine's path: this case reads the source. It fails
    on a guard that makes the part return nothing off the test engine (the owner's real phone then shows no account line), and on a PhoneAccounts that does not
    read the core's own list (`core.accounts()`) there. `extra` is text a broken copy adds (--selftest)."""
    def real_accounts():
        folder = os.path.join(ROOT, "Sources", "Features", "MailboxesPhone")
        try:
            files = {n: open(os.path.join(folder, n), encoding="utf-8").read() for n in sorted(os.listdir(folder)) if n.endswith(".swift")}
        except OSError as e:
            return None, "the part's Swift cannot be read: %s" % e
        files["(broken copy)"] = extra
        bad = [n for n, t in files.items() if GUARD.search(t)]
        acc = files.get("PhoneAccounts.swift", "")
        reads_core = "core.accounts()" in acc
        from_file = sorted(n for n, t in files.items() if re.search(r"FixtureFile|JSONDecoder", t))      # the sample file read in the part: a list that never holds an added account
        return not bad and reads_core and not from_file, ("a guard returns nothing off the test engine in %s" % bad if bad else
                                        "the part reads the design sample file itself in %s: an account the engine added would never show" % from_file if from_file else
                                        "PhoneAccounts.all returns the core's own accounts on every engine (core.accounts()), no sample file read" if reads_core else
                                        "PhoneAccounts.all does not return `m.core.accounts()`")
    r.case("IP-mailboxes-src.real-engine-accounts", real_accounts)


WORDS = re.compile(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"')


def catalogue_file():
    import json
    with open(os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings"), encoding="utf-8") as f:
        return {k: len(v.get("localizations", {})) for k, v in json.load(f)["strings"].items()}


def part_sentences():
    folder = os.path.join(ROOT, "Sources", "Features", "MailboxesPhone")
    out = {}
    for n in sorted(os.listdir(folder)):
        if n.endswith(".swift"):
            for m in WORDS.finditer(open(os.path.join(folder, n), encoding="utf-8").read()):
                if "\\(" not in m.group(1):
                    out.setdefault(m.group(1).replace('\\"', '"'), n)
    return out


def cases_catalogue(r, catalogue):
    """Owner 8 Nov: [words not kept]. Every literal sentence the part passes to Words.text is a key of the string catalogue with 14 languages. A sentence
    is never accepted because a report lists it. `catalogue` maps key to its number of languages (the real file, or the stand-in's)."""
    def case():
        try:
            cat, sentences = catalogue(), part_sentences()
        except (OSError, ValueError, KeyError) as e:
            return None, "the catalogue or the part's Swift cannot be read: %s" % e
        bad = sorted("%s (%s: %d languages)" % (k, f, cat.get(k, 0)) for k, f in sentences.items() if cat.get(k, 0) < 14)
        return not bad, ("sentences not in the catalogue in 14 languages: %s" % bad) if bad else "all %d sentences of the part are catalogue keys in 14 languages" % len(sentences)
    r.case("IP-mailboxes-src.catalogue", case)


def cases_frame(r, broken=()):
    """The frame's shared pieces (root/frame PhoneTopLine.swift): the top line's acts (words in the accent, no glass), the title line, the title registry. Reads the
    part's Swift; `broken` names the stand-in's broken copies, which put the old drawing back into the text read."""
    def pieces():
        folder = os.path.join(ROOT, "Sources", "Features", "MailboxesPhone")
        try:
            t = {n: open(os.path.join(folder, n), encoding="utf-8").read() for n in ("MailboxesPhone.swift", "MailboxesAccountsScreen.swift", "MailboxesPhoneRegistration.swift")}
        except OSError as e:
            return None, "the part's Swift cannot be read: %s" % e
        if "top-capsule-glass" in broken:
            t["MailboxesPhone.swift"] += "\n.whooshGlass(in: Capsule())"
        if "title-typed-plain" in broken:
            t["MailboxesPhone.swift"] = t["MailboxesPhone.swift"].replace("PhoneTitleLine(", "Text(")
        if "count-own-line" in broken:
            t["MailboxesAccountsScreen.swift"] = t["MailboxesAccountsScreen.swift"].replace("PhoneTitleLine(", "Text(")
        if "title-not-registered" in broken:
            t["MailboxesPhoneRegistration.swift"] = t["MailboxesPhoneRegistration.swift"].replace("PhoneTitles.add(", "(")
        t["MailboxesPhoneChips.swift"] = open(os.path.join(folder, "MailboxesPhoneChips.swift"), encoding="utf-8").read()
        if "account-mark-own" in broken:
            t["MailboxesPhoneChips.swift"] = t["MailboxesPhoneChips.swift"].replace("PhoneAccountMark(account: a)", "AccountMark(name: a.name)")
        code = {n: re.sub(r"//[^\n]*", "", x) for n, x in t.items()}      # comments do not count
        want = [("MailboxesPhone.swift", "PhoneTopLine(", True), ("MailboxesPhone.swift", "PhoneTitleLine(", True), ("MailboxesPhone.swift", "whooshGlass(in: Capsule", False),
                ("MailboxesAccountsScreen.swift", "PhoneTitleLine(", True), ("MailboxesPhoneRegistration.swift", "PhoneTitles.add(surface:", True),
                ("MailboxesPhoneChips.swift", "PhoneAccountMark(account:", True), ("MailboxesPhoneChips.swift", " AccountMark(", False), ("MailboxesAccountsScreen.swift", "PhoneAccountMark(account:", True)]
        bad = ["%s %s %r" % (f, "lacks" if need else "still holds", what) for f, what, need in want if (what in code[f]) != need]
        return not bad, "; ".join(bad) if bad else "Edit/Done through PhoneTopLine, the titles through PhoneTitleLine, the title in PhoneTitles, no glass capsule"
    r.case("IP-mailboxes-src.frame-pieces", pieces)


def cases_key_id(r, broken=()):
    """Both layouts of screen 17 (the plain column and the scroll with the pinned key) draw the SAME key view, which carries the id the socket presses and measures."""
    def case():
        try:
            t = re.sub(r"//[^\n]*", "", open(os.path.join(ROOT, "Sources", "Features", "MailboxesPhone", "MailboxesAccountsScreen.swift"), encoding="utf-8").read())
        except OSError as e:
            return None, "the screen's Swift cannot be read: %s" % e
        if "key-id-missing-pinned" in broken:
            t = t.replace("showSelected.padding(.top, WhooshSpacing.s8)", "EmptyView().padding(.top, WhooshSpacing.s8)")
        uses = len(re.findall(r"(?<![.\w])showSelected\b(?!\()", t)) - 1       # the view's uses (not `st.showSelected()`, the act), minus its definition
        body = t[t.index("private var showSelected"):]
        has_id = 'whooshAx("iphone-mailboxes.show-selected")' in body[:body.index("\n    }\n") if "\n    }\n" in body else len(body)]
        return uses >= 2 and has_id, "the key view is used %d time(s) (want one per layout, 2) and %s the id iphone-mailboxes.show-selected" % (uses, "carries" if has_id else "lacks")
    r.case("IP-mailboxes-src.key-id", case)


# The accepted drawing lives beside the repo (<smart-email>/docs/design/boards/iphone-screens-s1), three folders above a lane's worktree; WHOOSH_DRAWING overrides.
DRAWING = os.environ.get("WHOOSH_DRAWING") or os.path.join(ROOT, "..", "..", "..", "docs", "design", "boards", "iphone-screens-s1")
# MailboxesLook constant -> (css file, a regex whose group 1 is the drawn number). Each point of the look list adds its rows here.
LOOK_RULES = {
    "captionTop": ("kit.css", r"\.sh\{[^}]*padding:(\d+)px \d+px \d+px"),
    "captionSide": ("kit.css", r"\.sh\{[^}]*padding:\d+px (\d+)px \d+px"),
    "captionBottom": ("kit.css", r"\.sh\{[^}]*padding:\d+px \d+px (\d+)px"),
    "noteBottom": ("kit.css", r"\.note\{[^}]*padding:0 \d+px (\d+)px"),
    "buttonSide": ("kit.css", r"\.btn\{height:52px;[^}]*margin:0 (\d+)px \d+px"),
    "buttonBottom": ("kit.css", r"\.btn\{height:52px;[^}]*margin:0 \d+px (\d+)px"),
    "chipRadius": ("kit.css", r"\.chips span\{[^}]*border-radius:(\d+)px"),
    "chipGap": ("kit.css", r"\.chips span\{[^}]*gap:(\d+)px"),
    "chipPadVertical": ("kit.css", r"\.chips span\{[^}]*padding:(\d+)px \d+px \d+px \d+px"),
    "chipPadTrailing": ("kit.css", r"\.chips span\{[^}]*padding:\d+px (\d+)px \d+px \d+px"),
    "chipPadLeading": ("kit.css", r"\.chips span\{[^}]*padding:\d+px \d+px \d+px (\d+)px"),
    "chipOnLeading": ("kit.css", r"\.chips \.on\{[^}]*padding-left:(\d+)px"),
    "chipAddLeading": ("kit.css", r"\.chips \.add\{[^}]*padding-left:(\d+)px"),
    "chipsTop": ("kit.css", r"\.chips\{[^}]*padding:(\d+)px \d+px \d+px"),
    "chipsBottom": ("kit.css", r"\.chips\{[^}]*padding:\d+px \d+px (\d+)px"),
    "tick": ("kit.css", r"\.tick\{width:(\d+)px;"),
    "tickRing": ("kit.css", r"\.tick\{[^}]*inset 0 0 0 ([\d.]+)px"),
    "tickGlyph": ("kit.css", r"\.tick svg\{width:(\d+)px;"),
}
# The frame's shared group names (PhoneMetrics.groupRadius ...), read from the frame's own file in this tree when root/frame has landed; until then NOT JUDGED naming them.
FRAME_RULES = {
    "groupTile": ("kit.css", r"\.gi\{width:(\d+)px;"),
    "groupTileRadius": ("kit.css", r"\.gi\{[^}]*border-radius:(\d+)px"),
    "groupSignBox": ("kit.css", r"\.gi svg\{width:(\d+)px"),
    "signViewBox": ("k.mjs", r'const p = d => `<svg viewBox="0 0 (\d+) \d+">'),
    "signMargin": ("k.mjs", r"tray: p\('<path d=\"M(\d+) "),
    "groupChevronBox": ("kit.css", r"\.chev svg\{width:(\d+)px"),
    "groupChevronStroke": ("kit.css", r"\.chev svg\{[^}]*stroke-width:([\d.]+)"),
    "groupRadius": ("kit.css", r"\.gl\{margin:0 16px 14px;border-radius:(\d+)px"),
    "groupGap": ("kit.css", r"\.gl\{margin:0 16px (\d+)px;"),
    "groupRowGap": ("kit.css", r"\.gr\{display:flex;align-items:center;gap:(\d+)px;"),
    "groupRowPadV": ("kit.css", r"\.gr\{[^}]*padding:(\d+)px \d+px \d+px \d+px;"),
    "groupRowTrail": ("kit.css", r"\.gr\{[^}]*padding:\d+px (\d+)px \d+px \d+px;"),
    "groupRowLead": ("kit.css", r"\.gr\{[^}]*padding:\d+px \d+px \d+px (\d+)px;"),
    "groupRowMin": ("kit.css", r"\.gr\{[^}]*min-height:(\d+)px"),
}
# What the views must do (Swift text read, comments cut): (file, regex that must be present or absent, present?, why)
LOOK_USES = [
    ("MailboxesPhoneRows.swift", r"cornerRadius:\s*PhoneMetrics\.groupRadius", True, "the rows card takes the drawn corner"),
    ("MailboxesAccountsScreen.swift", r"cornerRadius:\s*PhoneMetrics\.groupRadius", True, "the accounts card takes the drawn corner"),
    ("MailboxesPhoneRows.swift", r"PhoneMetrics\.cardRadius", False, "the rows card does not keep the Mac's 24"),
    ("MailboxesAccountsScreen.swift", r"PhoneMetrics\.cardRadius", False, "the accounts card does not keep the Mac's 24"),
    ("MailboxesPhoneRows.swift", r"separator\)\.frame\(height: WhooshMetrics\.separator\)(?!\s*\.padding\(\.leading)", True, "a line between rows runs the card's full width (`.gr+.gr{box-shadow:inset 0 1px 0}`)"),
    ("MailboxesAccountsScreen.swift", r"separator\)\.frame\(height: WhooshMetrics\.separator\)(?!\s*\.padding\(\.leading)", True, "a line between accounts runs the card's full width"),
    ("MailboxesPhoneRows.swift", r"MailboxesTile\(symbol: row\.symbol\)", True, "a mailbox line draws the drawn 29 tile"),
    ("MailboxesPhoneRows.swift", r"padding\(\.leading, PhoneMetrics\.groupRowLead\)", True, "a mailbox line takes the drawn insets"),
    ("MailboxesAccountsScreen.swift", r"padding\(\.leading, PhoneMetrics\.groupRowLead\)", True, "an account line takes the drawn insets"),
    ("MailboxesAccountsScreen.swift", r"MailboxesTile\(symbol: \"tray\"\)", True, "All accounts draws the drawn tile"),
    ("MailboxesAccountsScreen.swift", r"truncationMode\(\.middle\)", False, "an address is not cut in its middle (kit.css `.gt small{text-overflow:ellipsis}`: at its end)"),
    ("MailboxesAccountsScreen.swift", r"mark\(\)\.frame\(", False, "the account mark keeps its own 20, centred at the drawn x 40 (`.gr .emw`), not a 32 column"),
    ("MailboxesPhoneRows.swift", r"padding\(\.bottom, PhoneMetrics\.groupGap\)", True, "a card leaves the drawn 14 under it (`.gl` margin-bottom)"),
    ("MailboxesAccountsScreen.swift", r"padding\(\.bottom, PhoneMetrics\.groupGap\)", True, "the accounts card leaves the drawn 14 under it"),
    ("MailboxesPhoneRows.swift", r"padding\(\.top, MailboxesLook\.captionTop\)", True, "a section caption takes the drawn insets (`.sh`)"),
    ("MailboxesAccountsScreen.swift", r"padding\(\.horizontal, MailboxesLook\.captionSide\)", True, "the note takes the drawn side inset (`.note` 30)"),
    ("MailboxesAccountsScreen.swift", r"padding\(\.horizontal, MailboxesLook\.buttonSide\)", True, "Show selected stands 22 from each side (`.btn` margin)"),
    ("MailboxesPhoneRows.swift", r"\.overlay\(alignment: \.top\) \{ if i > 0 \{ Rectangle\(\)", True, "a line between rows is inset, no layout height (pitch 49, not 50): an overlay"),
    ("MailboxesAccountsScreen.swift", r"\.overlay\(alignment: \.top\) \{ Rectangle\(\)", True, "a line between accounts is inset, no layout height"),
    ("MailboxesLookViews.swift", r"PhoneGroupSign\(symbol: symbol\)", True, "the tile's sign is the frame's PhoneGroupSign"),
    ("MailboxesPhoneRows.swift", r"\.whooshAx\(row\.ax \+ \"\.inner\"\)\s*\.phoneText", False, "no text style on the row's stack: `phoneText` adds vertical padding of the extra leading (WhooshTypography.swift:64) to whatever it wraps, so it goes on the word only (it was the 1.76)"),
    ("MailboxesPhoneRows.swift", r"Text\(row\.title\)\.phoneText\(PhoneType\.groupRow\)", True, "the word carries the row text style"),
    ("MailboxesPhone.swift", r"PhoneTitleLine\(title: Words\.text\(\"Mailboxes\"\)\)[^\n]*\.mailboxesTitleTop\(\)", True, "screen 16's title takes the screen's top rule (closed Duo: 0 over the frame's head, not 44)"),
    ("MailboxesAccountsScreen.swift", r"\.mailboxesTitleTop\(\)", True, "screen 17's title takes the inbox's top rule"),
    ("MailboxesAccountsScreen.swift", r"PhoneMetrics\.titleTop\)\s*//", False, "no fixed 44 above the accounts title"),
    ("MailboxesPhone.swift", r"func mailboxesTitleTop\(\) -> some View \{ modifier", True, "the modifier exists"),
    ("MailboxesPhone.swift", r"inColumn \? 0 : PhoneMetrics\.titleTop", True, "no top room of its own with the keys in the column (the frame's closed-Duo head keeps the drawn 22), titleTop otherwise"),
    ("MailboxesAccountsScreen.swift", r"@ViewBuilder \w+: \(\) ->", False, "a view builder parameter drawn inside MailboxesPress { } escapes with it: it must be `@escaping` (the compile: 'escaping closure captures non-escaping parameter')"),
    ("MailboxesAccountsScreen.swift", r"@ViewBuilder mark: @escaping \(\) -> Mark[\s\S]*@ViewBuilder sub: @escaping \(\) -> Sub", True, "the account line's two builders are @escaping"),
    ("MailboxesPhoneRows.swift", r"@ViewBuilder \w+: \(\) ->", False, "no non-escaping builder parameter in a file that draws MailboxesPress"),
    ("MailboxesPhoneRows.swift", r"MailboxesPress\(act: go\)", True, "a mailbox line is a press that a drag does not trigger"),
    ("MailboxesPhoneRows.swift", r"MailboxesPress\(act: act\)", True, "the section caption's press (LABELS) takes the same rule"),
    ("MailboxesAccountsScreen.swift", r"MailboxesPress\(act: act\)", True, "an account line is a press that a drag does not trigger"),
    ("MailboxesPhoneRows.swift", r"\bButton\(", False, "no plain Button on a line: a sideways drag along it would open it (Apple Mail does nothing there)"),
    ("MailboxesAccountsScreen.swift", r"private func line[\s\S]*?\bButton\(", False, "no plain Button on an account line"),
    ("MailboxesLook.swift", r"static let pressTravel: CGFloat = 10\b", True, "a finger past 10 points is a drag, not a press (the system's list rule, the lead's ask)"),
    ("MailboxesLookViews.swift", r"DragGesture\(minimumDistance: 0\)[\s\S]*?> MailboxesLook\.pressTravel \{ travelled = true \}[\s\S]*?if travelled \{ return \}|if travelled \{ return \}[\s\S]*?DragGesture\(minimumDistance: 0\)[\s\S]*?> MailboxesLook\.pressTravel", True, "the press reads the finger's travel and drops the action past the limit"),
    ("MailboxesPhoneRows.swift", r"PhoneGroupChevron\(\)", True, "a line's chevron is the frame's"),
    ("MailboxesPhoneRows.swift", r"PhoneGroupCount\(words:", True, "a line's count is the frame's"),
    ("MailboxesPhoneRows.swift", r"Image\(systemName:", False, "no own chevron or sign in the rows"),
    ("MailboxesAccountsScreen.swift", r"Image\(systemName:", False, "no own chevron or sign in the accounts screen"),
    ("MailboxesLook.swift", r"(font\(\.system\(size: (?!MailboxesLook\.tickGlyph)|TextStyleToken\(size: (?!14|13,))", False, "no sign size, chevron size or count style typed in the folder (the tick's check, the chip's 14 and the address line's 13 on the board's 1.3 line are the only own sizes)"),
    ("MailboxesLookViews.swift", r"(font\(\.system\(size: (?!MailboxesLook\.tickGlyph)|TextStyleToken\()", False, "the file that declares views names no type size: the sizes live in MailboxesLook.swift, a file without views"),
    ("MailboxesPhoneChips.swift", r"stretch: true", True, "the chips stretch to the tallest (`.chips{display:flex}`): All is as tall as its neighbours"),
    ("MailboxesPhoneChips.swift", r"PhoneAccountMark\(account: a\)", True, "an account chip holds the frame's emblem"),
    ("MailboxesPhoneChips.swift", r"shell\(on: false, leading: MailboxesLook\.chipPadLeading\) \{ PhoneAccountMark", True, "the emblem stands in the ringed pill the drawing gives it (`.chips span` matches the emblem's span)"),
    ("MailboxesPhoneChips.swift", r"segmentHeight|segmentPad", False, "no fixed 32 chip height: the chip is 44 around the pill"),
    ("MailboxesAccountsScreen.swift", r"MailboxesTick\(on: tick\)", True, "an account's tick is the drawn 22 with its thin ring"),
    ("MailboxesAccountsScreen.swift", r"checkmark\.circle\.fill", False, "no system tick of 24 with a heavy ring"),
    ("MailboxesPhoneRows.swift", r"MailboxesTick\(on:", True, "the Edit tick of a mailbox line is the same drawn tick"),
    ("MailboxesAccountsScreen.swift", r"mailboxesTitleTop\(\)\s*\.padding\(\.bottom", False, "the accounts card starts right under the title line (drawn y 158, not 170)"),
    ("MailboxesAccountsScreen.swift", r"HStack\(spacing: 0\) \{\s*if l\.account\.needsAttention", True, "no gap between the address and the dot: one space, the tail's own"),
]


def ledger_value(name):
    """A ledger row of docs/CONSTANTS.md (`| NAME | value | ...`), or the self-test's stand-in value."""
    if name in LEDGER_STAND_IN:
        return LEDGER_STAND_IN[name]
    path = os.path.join(ROOT, "docs", "CONSTANTS.md")
    m = re.search(r"^\|\s*%s\s*\|\s*([\d.]+)" % re.escape(name), open(path, encoding="utf-8").read(), re.M) if os.path.exists(path) else None
    return float(m.group(1)) if m else None


LEDGER_STAND_IN = {}


def swift_number(text, name):
    """`static let name: CGFloat = 14` or `static let name = CGFloat(WhooshConstants.LEDGER_NAME)` (followed to the ledger's value); None when the name is not declared as a number."""
    m = re.search(r"static let %s(?::\s*CGFloat)?\s*=\s*([\d.]+)\s*(?://|$|\n)" % name, text)
    if m:
        return float(m.group(1))
    m = re.search(r"static let %s(?::\s*CGFloat)?\s*=\s*CGFloat\(WhooshConstants\.(\w+)\)" % name, text)
    return ledger_value(m.group(1)) if m else None


def cases_look(r, broken=()):
    """The look of screens 16 and 17 follows the accepted drawing's own css (the owner of 20 Nov: the mock-up judges the phone's look). Reads the Swift and the css."""
    def case():
        folder = os.path.join(ROOT, "Sources", "Features", "MailboxesPhone")
        try:
            files = {n: re.sub(r"//[^\n]*", "", open(os.path.join(folder, n), encoding="utf-8").read()) for n in os.listdir(folder) if n.endswith(".swift")}
            css = {n: open(os.path.join(DRAWING, n), encoding="utf-8").read() for n in ("kit.css", "brand.css", "k.mjs")}
        except OSError as e:
            return None, "the Swift or the drawing's css cannot be read: %s" % e
        for b in broken:                                        # the stand-in's broken copies edit the text read
            if b.startswith("look-"):
                name = b[len("look-"):]
                for n in files:
                    files[n] = LOOK_BROKEN.get(name, lambda t: t)(files[n])
        bad = []
        for name, (cssfile, rx) in LOOK_RULES.items():
            m = re.search(rx, css[cssfile])
            got = re.search(r"static let %s:\s*CGFloat\s*=\s*([\d.]+)" % name, files["MailboxesLook.swift"])
            if not m or not got:
                bad.append("%s: not found (css rule %s, Swift %s)" % (name, bool(m), bool(got)))
            elif float(got.group(1)) != float(m.group(1)):
                bad.append("%s: Swift %s, drawing %s" % (name, got.group(1), m.group(1)))
        frame_file = os.path.join(ROOT, "Sources", "Features", "PhoneFrame", "PhoneMetrics.swift")
        frame_dir = os.path.join(ROOT, "Sources", "Features", "PhoneFrame")      # the names are declared in any file of the frame (root: PhoneGroupMetrics.swift, an extension)
        frame_text = FRAME_TEXT.get("text") if FRAME_TEXT.get("text") is not None else "\n".join(
            re.sub(r"//[^\n]*", "", open(os.path.join(frame_dir, n), encoding="utf-8").read()) for n in sorted(os.listdir(frame_dir)) if n.endswith(".swift")) if os.path.isdir(frame_dir) else ""
        if "look-tile-32" in broken:
            frame_text = re.sub(r"(static let groupTile: CGFloat = )[\d.]+", r"\g<1>32", frame_text)
        if "look-group-row-gap" in broken:
            frame_text = re.sub(r"(static let groupRowGap: CGFloat = )[\d.]+", r"\g<1>10", frame_text)
        if "look-group-row-font" in broken:
            frame_text = frame_text.replace("TextStyleToken(size: 16.5", "TextStyleToken(size: 17")
        if "look-card-radius" in broken:
            frame_text = re.sub(r"(static let groupRadius: CGFloat = )[\d.]+", r"\g<1>24", frame_text)
        absent = [n for n in FRAME_RULES if not re.search(r"static let %s\b" % n, frame_text)]
        if absent and len(absent) == len(FRAME_RULES):
            return None, "the frame's group names (%s) are not in this tree's PhoneMetrics.swift yet (root/frame): the group card and row values are not judged" % ", ".join(sorted(FRAME_RULES))
        for name, (cssfile, rx) in FRAME_RULES.items():
            m = re.search(rx, css[cssfile])
            got_v = swift_number(frame_text, name)
            if not m or got_v is None:
                bad.append("frame %s: not found (css rule %s, Swift %s)" % (name, bool(m), got_v is not None))
            elif got_v != float(m.group(1)):
                bad.append("frame %s: Swift %s, drawing %s" % (name, got_v, m.group(1)))
        gfont, want_font = re.search(r"static let groupRow\s*=\s*TextStyleToken\(size:\s*([\d.]+)", frame_text), re.search(r"\.gr\{[^}]*font-size:([\d.]+)px", css["kit.css"])
        if not gfont or not want_font or float(gfont.group(1)) != float(want_font.group(1)):
            bad.append("frame PhoneType.groupRow: Swift %s, drawing %s" % (gfont.group(1) if gfont else None, want_font.group(1) if want_font else None))
        gcount, want_cnt = re.search(r"static let groupCount\s*=\s*TextStyleToken\(size:\s*([\d.]+)", frame_text), re.search(r"\.gv\{[^}]*font-size:([\d.]+)px", css["kit.css"])
        if not gcount or not want_cnt or float(gcount.group(1)) != float(want_cnt.group(1)):
            bad.append("frame PhoneType.groupCount: Swift %s, drawing %s" % (gcount.group(1) if gcount else None, want_cnt.group(1) if want_cnt else None))
        chip = re.search(r"chipText\s*=\s*TextStyleToken\(size:\s*([\d.]+)", files["MailboxesLook.swift"])
        want = re.search(r"\.chips span\{[^}]*font-size:(\d+)px", css["kit.css"])
        if not chip or not want or float(chip.group(1)) != float(want.group(1)):
            bad.append("chipText: Swift %s, drawing %s" % (chip.group(1) if chip else None, want.group(1) if want else None))
        for f, rx, want, why in LOOK_USES:
            if bool(re.search(rx, files.get(f, ""))) != want:
                bad.append("%s %s: %s" % (f, "lacks" if want else "still has", why))
        return not bad, "; ".join(bad) if bad else "%d look values equal the drawing's css and %d view rules hold" % (len(LOOK_RULES), len(LOOK_USES))
    r.case("IP-mailboxes-src.look-from-drawing", case)


FRAME_TEXT = {}                                                # the self-test sets the frame's file text (a stand-in of root/frame's PhoneMetrics)


def stand_in_frame_text(css_kit, radius=None):
    """What root/frame's PhoneMetrics holds for the group names when it follows the drawing (the self-test's clean stand-in)."""
    vals = {}
    for name, (cssfile, rx) in FRAME_RULES.items():
        m = re.search(rx, css_kit[cssfile])
        vals[name] = m.group(1)
    if radius:
        vals["groupRadius"] = radius
    size = re.search(r"\.gr\{[^}]*font-size:([\d.]+)px", css_kit["kit.css"]).group(1)
    vals["rowLineHeight"] = "1.3"
    LEDGER_STAND_IN["GROUP_CHEVRON_BOX_PT"] = float(vals.pop("groupChevronBox"))
    LEDGER_STAND_IN["GROUP_CHEVRON_STROKE"] = float(vals.pop("groupChevronStroke"))
    cnt = re.search(r"\.gv\{[^}]*font-size:([\d.]+)px", css_kit["kit.css"]).group(1)
    return "\n".join("    static let %s: CGFloat = %s" % kv for kv in vals.items()) + "\n    static let groupChevronBox = CGFloat(WhooshConstants.GROUP_CHEVRON_BOX_PT)\n    static let groupChevronStroke = CGFloat(WhooshConstants.GROUP_CHEVRON_STROKE)" + "\n    static let groupCount = TextStyleToken(size: %s, lineHeight: 20)" % cnt + "\n    static let groupRow = TextStyleToken(size: %s, lineHeight: 21.5)" % size


LOOK_BROKEN = {
    "builder-not-escaping": lambda t: t.replace("@ViewBuilder mark: @escaping () -> Mark", "@ViewBuilder mark: () -> Mark"),
    "press-plain": lambda t: t.replace("MailboxesPress(act: go)", "Button(action: go)"),
    "press-no-limit": lambda t: t.replace("if travelled { return }", ""),
    "title-top-fixed": lambda t: t.replace("inColumn ? 0 : PhoneMetrics.titleTop", "PhoneMetrics.titleTop").replace(".mailboxesTitleTop()", ".padding(.top, 44)"),
    "row-style-on-stack": lambda t: t.replace('.whooshAx(row.ax + ".inner")', '.whooshAx(row.ax + ".inner").phoneText(PhoneType.groupRow)'),
    "own-chevron": lambda t: t.replace("PhoneGroupChevron()", 'Image(systemName: "chevron.right")'),
    "own-count": lambda t: t.replace("PhoneGroupCount(words:", "Text("),
    "own-sign": lambda t: t.replace("PhoneGroupSign(symbol: symbol)", "Image(systemName: symbol).font(.system(size: 19))"),
    "line-height": lambda t: t.replace(".overlay(alignment: .top) { if i > 0 { Rectangle()", ".background { if i > 0 { Rectangle()"),
    "all-chip-short": lambda t: t.replace("stretch: true", "stretch: false"),
    "chip-font": lambda t: t.replace("chipText = TextStyleToken(size: 14", "chipText = TextStyleToken(size: 15"),
    "chip-bare": lambda t: t.replace("shell(on: false, leading: MailboxesLook.chipPadLeading) { PhoneAccountMark(account: a) }", "PhoneAccountMark(account: a)"),
    "button-side": lambda t: t.replace("static let buttonSide: CGFloat = 22", "static let buttonSide: CGFloat = 16"),
    "gap-below": lambda t: t.replace("padding(.bottom, PhoneMetrics.groupGap)", "padding(.bottom, 4)"),
    "tick-24": lambda t: t.replace("static let tick: CGFloat = 22", "static let tick: CGFloat = 24"),
    "tick-system": lambda t: t.replace("MailboxesTick(on: tick)", 'Image(systemName: "checkmark.circle.fill")'),
    "title-gap": lambda t: t.replace(".mailboxesTitleTop()", ".mailboxesTitleTop().padding(.bottom, WhooshSpacing.s12)"),
    "address-middle": lambda t: t.replace("truncationMode(.tail)", "truncationMode(.middle)"),
    "row-inset": lambda t: t.replace("padding(.leading, PhoneMetrics.groupRowLead)", "padding(.horizontal, 16)"),
    "line-inset": lambda t: t.replace("WhooshMetrics.separator)", "WhooshMetrics.separator).padding(.leading, 64)"),
    "card-radius": lambda t: t.replace("X", "X"),
}


def run_cases(ctl, clock=Clock):
    r = Run(ctl, clock)
    cases_look(r, getattr(ctl, "mut", ()))
    cases_key_id(r, getattr(ctl, "mut", ()))
    cases_frame(r, getattr(ctl, "mut", ()))
    cases_src(r, getattr(ctl, "source_extra", ""))
    cases_catalogue(r, getattr(ctl, "catalogue", catalogue_file))
    try:
        surface = leave_welcome(ctl)
    except Exception:       # noqa: BLE001 - no socket: every case below says NOT JUDGED
        surface = None
    if surface and str(surface).startswith(WELCOME):
        for cid in CASES16 + CASES17:
            r.not_judged(cid, REMEDY_WELCOME)
        return r.cases
    if cases_screen16(r):
        cases_controls(r)
        cases_outbox(r)
        cases_pitch(r)
        if (r.ctl.rows("iphone-frame.state") or [{}])[0].get("mode") == "column":
            cases_duo_title(r)
        cases_vips(r)
    cases_screen17(r)
    cases_accounts_geometry(r)
    return r.cases


class NoSocket:
    """No app: every read raises, so every case is NOT JUDGED (the count stays exact)."""
    def __init__(self, why):
        self.why = why

    def _no(self, *a, **k):
        raise Unreadable(self.why)
    uistate = rows = click = send = type = key = core = measure = _no


def totals(cases):
    f = sum(1 for c in cases if c[1] == "FAIL")
    u = sum(1 for c in cases if c[1] == "NOT JUDGED")
    return "%d checks, %d failed, %d not judged" % (len(cases), f, u), f, u


def add_mutants_table():
    rows = []
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        m = re.match(r"^# MUTADD (\S+)\s*\|\s*(\S+)\s*\|\s*(.+?)\s*$", line)
        if m:
            rows.append(m.groups())
    return rows


def mutants_table():
    rows = []
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        m = re.match(r"^# MUT (\S+)\s*\|\s*(\S+)\s*\|\s*(.+?)\s*$", line)
        if m:
            rows.append(m.groups())
    return rows


# ---------------------------------------------------------------- the self-test: a stand-in phone that serves what the brief says
# Written from the accepted drawing (screens 16 and 17), docs/TEST-PLAN.md IP-mailboxes-1 and -2 and the SAMPLE fixture, never from the app's reply.
# It proves the cases can fail (each broken copy below is a behaviour a wrong build would have); it proves nothing about the app.
class FakeClock:
    """A clock the stand-in advances itself: a case that waits for a word that never comes takes no real time."""
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Phone:
    def __init__(self, mut=(), add_screen=True):
        self.mut = set(mut)
        self.add_screen = add_screen          # False: the quick start part's screen is not registered yet
        self.catalogue = self.stand_in_catalogue
        self.duo = "duo-run" in self.mut or any(m.startswith("duo-") for m in self.mut)      # the closed Duo: the frame's mode is "column"
        self.source_extra = "guard m.host.kind == .fixture else { return [] }" if "real-engine-no-accounts" in self.mut else ("let url = FixtureFile.locate()" if "sample-file-read" in self.mut else "")   # the broken copy of PhoneAccounts.swift
        self.msgs = FX["messages"]
        self.labels = [(l["name"], "lbl-%d" % i) for i, l in enumerate(FX["labels"])]
        self.built_in = [(t["name"], t["id"]) for t in FX["tabs"][1:] if t["name"] != "VIPs"]
        self.smart = [(f["name"], "sf-%d" % i) for i, f in enumerate(FX["smart_folders"])]
        self.reset()

    def has(self, name):
        return name in self.mut

    def reset(self):
        self.surface, self.mode, self.editing, self.tab = "iphone-inbox", "mailboxes", False, "primary"
        self.picked, self.hidden, self.scope, self.outbox = set(), set(), None, 0
        self.sending, self.to = False, False
        self.vip_marked, self.people_page, self.person, self.lost = set(), "list", None, False
        self.added, self.typing = [], None

    # -- the socket's verbs
    def close(self):
        pass

    def send(self, verb, *args):
        if verb == "fixture" and args[:1] == ("offline",):
            return {"ok": True}
        if verb == "fixture" and args == ("reset",):
            self.reset()
            return {"ok": True}
        if verb == "clock" and args[:1] == ("advance",):      # the undo window ends: the composer closes on the inbox, the held mail stays in the Outbox
            if self.sending:
                self.sending, self.surface = False, "iphone-inbox"
            return {"ok": True}
        raise Unreadable("%s %s: not modelled" % (verb, args))

    def type(self, text):
        self.need(self.surface in (C, ADD_SCREEN), "type")
        return {"ok": True}

    def key(self, chord):
        raise Unreadable("key: not modelled")

    def core(self, path):
        if path == "split_tab/all/unread":                  # the All view as the core counts it: the file's fixed figure plus the seeded mail
            return SAMPLE_COUNT["All inboxes"] + SEEDED_UNREAD
        if path == "counts/vips":                              # the engine counts the unread mail it holds in the vips category
            return self.vips_unread()
        if path == "outbox_entry/count":
            return self.outbox
        raise Unreadable("core %s: not modelled" % path)

    def stand_in_catalogue(self):
        """The real catalogue plus the lead's merge of this part's additions (the clean stand-in stands for the tree after the merge); the broken copy drops one."""
        cat = dict(catalogue_file())
        for k in part_sentences():
            cat[k] = 14
        if self.has("sentence-uncatalogued"):
            cat["Show selected"] = 0
        return cat

    def vips_unread(self):
        return sum(1 for m in self.msgs if m["from"].strip().lower() in self.vip_marked and m.get("unread"))

    def measure(self, ax):
        if ax == AX + ".head" and self.surface == "iphone-mailboxes":
            return {"frame": {"x": 0, "y": 12.0 if self.has("duo-title-low") else (0.0 if self.duo else 46.0), "w": 400, "h": 52}}
        if ax == AX + ".page" and self.surface == "iphone-mailboxes":
            return {"frame": {"x": 0, "y": 0.0, "w": 400, "h": 800}}
        if ax == AX + ".chip.all" and self.surface == "iphone-mailboxes" and self.mode == "mailboxes" and self.duo:
            return {"frame": {"x": 16, "y": (12.0 if self.has("duo-title-low") else 0.0) + 52 + 2, "w": 50, "h": 34}}
        if ax == "iphone-inbox.head" and self.surface == "iphone-inbox":
            return {"frame": {"x": 0, "y": 14.0, "w": 400, "h": 52}}
        if ax == AX + ".note" and self.surface == "iphone-mailboxes" and self.mode == "accounts" and not hasattr(self, "_never"):
            return {"frame": {"x": 32, "y": 700 if self.has("note-pinned") else 2100, "w": 330, "h": 36}}
        if ax.startswith(AX + ".account.") and self.surface == "iphone-mailboxes" and self.mode == "accounts":
            sub = 18.0 if self.has("line-taller") else 15.55
            kind = ax.rsplit(".", 1)[1]
            if kind == "tick":
                return {"frame": {"x": 16, "y": 2000, "w": 370, "h": 21.45 + sub + 20}}
            h = {"name": 21.45, "sub": sub, "inner": 21.45 + sub}.get(kind)
            if h is not None:
                return {"frame": {"x": 76, "y": 2010, "w": 200, "h": h}}
        if ax in (AX + ".all", AX + ".all.tile", AX + ".all.word", AX + ".all.count", AX + ".all.trail", AX + ".all.inner"):
            if self.surface != "iphone-mailboxes" or self.mode != "mailboxes":
                raise Unreadable("measure ('%s',): no measurement at %s: nothing on screen carries that id" % (ax, ax))
            h = {AX + ".all": 50.75 if self.has("row-taller") else 49.0, AX + ".all.tile": 29.0, AX + ".all.word": 21.45, AX + ".all.count": 20.15, AX + ".all.trail": 8.0, AX + ".all.inner": 29.0 if not self.has("row-taller") else 30.75}[ax]
            return {"frame": {"x": 16, "y": 261, "w": 370, "h": h}}
        if ax == AX + ".show-selected" and self.surface == "iphone-mailboxes" and self.mode == "accounts" and self.picked:
            return {"frame": {"x": 16, "y": 2400 if self.has("show-selected-in-scroll") else 690, "w": 358, "h": 52}}      # after 30 rows in the scroll, or above the foot
        if ax == AX + ".key.field" and self.surface == "iphone-mailboxes":
            return {"frame": {"x": 76, "y": 770, "w": 250, "h": 52}}
        raise Unreadable("measure %s: not modelled" % ax)

    def uistate(self):
        return {"surface": self.surface, "tab": self.tab}

    # -- reads
    def acc(self, i):
        return ACCOUNTS[i]

    def chip_accounts(self):
        n = 5 if self.has("chips-five-accounts") else CHIP_ACCOUNTS
        return ACCOUNTS[:n]

    def rows(self, ax):
        if ax == AX + ".title":
            if self.mode == "accounts":
                total = TOTAL + (0 if self.has("accounts-from-file") else len(self.added))
                shown = total if (self.has("shown-count-stale") or not self.picked) else len(self.picked)
                return [{"ax": ax, "text": "Accounts", "sub": "%d of %d shown" % (shown, total)}]
            return [{"ax": ax, "text": "Mailboxes", "sub": ""}]
        if ax == AX + ".state":
            return [{"ax": ax, "mode": self.mode, "editing": self.editing, "picked": sorted(self.picked), "hidden": sorted(self.hidden)}]
        if ax == AX + ".chips":
            return self.chips()
        if ax == AX + ".rows":
            return self.lines()
        if ax == AX + ".accounts":
            return self.accounts()
        if ax == "iphone-inbox.list":
            return self.inbox_rows()
        if ax == "iphone-inbox.title":
            return [{"ax": ax, "text": self.inbox_title_text(), "line": self.inbox_line_text()}]
        if ax == ADD_SCREEN + ".add":
            return [{"ax": ax, "error_text": ""}]
        if ax == "iphone-root.stack":
            return [{"ax": ax, "router": [self.surface], "shown": [self.surface], "moves": []}]
        if ax == PEOPLE + ".page":
            return [{"ax": ax, "kind": "contact" if self.people_page == "contact" else "list"}]
        if ax == PEOPLE + ".people":
            return [{"ax": "%s.list.person.%d" % (PEOPLE, i), "name": c["name"]} for i, c in enumerate(FX["contacts"])]
        if ax == PEOPLE + ".contact":
            return [{"ax": ax, "name": FX["contacts"][self.person]["name"], "vip": self.contact_vip()}]
        if ax == PEOPLE + ".contact.messages":
            addrs = [a.lower() for a in FX["contacts"][self.person]["addresses"]]
            return [{"ax": "%s.contact.messages.%d" % (PEOPLE, i), "address": m["from"]} for i, m in enumerate(x for x in self.msgs if x["from"].lower() in addrs)]
        if ax == AX + ".add-door":
            return [{"ax": ax, "surface": ADD_SCREEN, "registered": self.add_screen}]
        if ax == COMPL:
            return [{"ax": COMPL + ".0", "name": LINEA["sender"]}] if self.surface == C else []
        if ax == "iphone-frame.state":
            if self.duo:
                if self.mode == "accounts" and self.surface == "iphone-mailboxes":
                    return [{"ax": ax, "mode": "column", "keys": [AX + ".key.way-out", AX + ".key.act", ADD_ID], "words": ["Back", "Done", "Add account"], "field": AX + ".key.field", "field_word": "Find an account"}]
                return [{"ax": ax, "mode": "column", "keys": [AX + ".key.way-out", AX + ".key.tools.0", AX + ".key.field-key"], "words": ["Back", "Edit", "Settings"], "field": AX + ".key.field", "field_word": "Go to…"}]
            if self.mode == "accounts" and self.surface == "iphone-mailboxes":
                key, word = (AX + ".key.field-key", "Settings") if self.has("add-key-settings") else (ADD_ID, "Add account")
                return [{"ax": ax, "mode": "foot", "keys": [AX + ".key.way-out", key], "words": ["Back", word], "field": AX + ".key.field", "field_word": "Find an account"}]
            return [{"ax": ax, "mode": "foot", "keys": [AX + ".key.way-out", AX + ".key.field-key"], "words": ["Back", "Settings"], "field": AX + ".key.field", "field_word": "Go to…"}]
        raise Unreadable("rows %s: not modelled" % ax)

    def chips(self):
        out = [{"ax": AX + ".chip.all", "id": "all", "title": "All", "on": not self.picked}]
        for i, a in enumerate(self.chip_accounts()):
            colour = "#123456" if (self.has("chip-typed-colour") and i == 1) else a["colour"]
            icon = "provider-default" if (self.has("chip-icon-default") and i == 0) else expected_icon(a)
            out.append({"ax": AX + ".chip.%s" % a["id"], "id": a["id"], "title": a["name"], "on": self.picked == {a["id"]},
                        "mark_label": a["name"], "mark_colour": colour, "mark_icon": icon, "mark_attention": False})
        rest = TOTAL - len(self.chip_accounts())
        if not self.has("chips-no-more"):
            out.append({"ax": AX + ".chip.more", "id": "more", "title": "+%d" % rest, "on": False})
        return out

    def lines(self):
        names = list(ORDER)
        if self.has("order-drawing"):
            names = ["All inboxes", "VIPs", "Pinned", "Drafts", "Sent", "Snoozed", "Junk", "Trash", "Archive"]
        if self.has("mailbox-missing"):
            names.remove("Archive")
        if self.has("junk-missing"):
            names.remove("Junk")
        keys = [slug(n) for n in names]
        if (self.outbox and not self.has("outbox-hidden-waiting")) or self.has("outbox-always"):
            keys = ["outbox"] + keys
            if self.has("outbox-last"):
                keys = keys[1:2] + keys[:1] + keys[2:]
        boxes = []
        for k in keys:
            if k in self.hidden and not self.editing and not self.has("hide-keeps-row"):
                continue
            row = {"ax": AX + (".all" if k == "all-inboxes" else ".mailbox." + k), "kind": "mailbox", "key": k, "symbol": "tray",
                   "title": "Outbox" if k == "outbox" else next(n for n in ORDER if slug(n) == k), "hidden": k in self.hidden}
            count = SAMPLE_COUNT.get(row["title"])
            if k == "all-inboxes" and not self.has("all-count-sample"):
                count = SAMPLE_COUNT["All inboxes"] + SEEDED_UNREAD     # the core's All view figure, as the app draws it
            if k == "outbox":
                count = None if self.has("outbox-no-count") else (self.outbox or None)
            if k == "vips":
                count = None if self.has("vips-not-followed") else (self.vips_unread() or None)
            if k == "vips" and self.has("count-typed"):
                count = 99
            if count:
                row["count"] = count
            boxes.append(row)
        labels = [{"ax": AX + ".label." + k, "kind": "label", "key": k, "title": n, "symbol": "tag"} for n, k in self.built_in + self.labels]
        if self.has("label-missing"):
            labels = labels[:-1]
        smart = [{"ax": AX + ".smart." + k, "kind": "smart", "key": k, "title": n, "symbol": "folder"} for n, k in self.smart]
        if self.has("smart-missing"):
            smart = smart[:-1]
        doors = [] if self.has("doors-missing") else [{"ax": AX + ".people", "kind": "door", "key": "people", "title": "People", "symbol": "person.2"},
                                                     {"ax": AX + ".notes", "kind": "door", "key": "notes", "title": "Notes", "symbol": "note.text"}]
        return boxes + (smart + labels if self.has("sections-swapped") else labels + smart) + doors

    def contact_vip(self):
        return any(a.lower() in self.vip_marked for a in FX["contacts"][self.person]["addresses"])

    def accounts(self):
        out = []
        every = ACCOUNTS if self.has("accounts-from-file") else ACCOUNTS + self.added      # the engine's list holds the added account; a file list does not
        for i, a in enumerate(every[:20] if self.has("accounts-first-twenty") else every):
            failing = a["id"] == FX["states"]["sync"]["failing_account"]
            line = "Needs sign-in" if failing and not self.has("sub-line-wrong") else a["address"]
            head, tail = (line, "") if (failing and not self.has("sub-line-wrong")) else (a["address"], " \u00b7 %d unread" % a["unread"] if a.get("unread") else "")
            if self.has("tail-in-head"):
                head, tail = head + tail, ""
            if not (failing and not self.has("sub-line-wrong")):
                line = head + tail if not self.has("tail-in-head") else head
            out.append({"ax": AX + ".account.%d" % i, "id": a["id"], "name": a["name"], "address": a["address"], "group": a.get("group", ""), "mark_label": a["name"],
                        "mark_colour": a["colour"], "mark_icon": expected_icon(a), "mark_attention": failing, "picked": a["id"] in self.picked, "line": line, "line_head": head, "line_tail": tail})
        return out

    def inbox_rows(self):
        accounts = self.picked
        if self.has("filter-first-three") and self.picked:
            accounts = {m["account"] for m in self.msgs[:3]}
        keep = lambda m: not accounts or m["account"] in accounts or (m.get("pinned") and not self.has("pinned-hidden"))
        rows = [m for m in self.msgs if keep(m)]
        rows = [m for m in rows if m.get("pinned")] + [m for m in rows if not m.get("pinned")]          # pinned on top, as the engine lists them
        return [{"ax": "iphone-inbox.list.row.%d" % i, "id": m["id"], "account": m["account"], "pinned": bool(m.get("pinned"))} for i, m in enumerate(rows)]

    def inbox_line_text(self):
        if len(self.picked) > 1:
            return "%d accounts" % len(self.picked) if self.has("title-accounts-word") else "%d of %d shown" % (len(self.picked), TOTAL)
        return "23 unread"

    def inbox_title_text(self):
        if len(self.picked) > 1:
            return SEVERAL_TITLE
        if len(self.picked) == 1:
            return next(a["name"] for a in ACCOUNTS if a["id"] in self.picked)
        return self.scope or "All inboxes"

    # -- acts: one per drawn control; an id with no act is a control that does nothing, which the real socket refuses
    def need(self, ok, ax):
        if not ok:
            raise Unreadable("click %s: no control" % ax)

    def open_inbox(self, scope=None):
        self.surface, self.scope = "iphone-inbox", scope
        if self.mode == "accounts" and not self.has("back-lands-on-17"):
            self.mode = "mailboxes"
        self.editing = False

    def click(self, ax):
        if ax == DOOR:
            self.need(self.surface == "iphone-inbox", ax)
            self.surface, self.to = C, False
            return
        if ax in (C + ".to", C + ".subject", C + ".body"):
            self.need(self.surface == C, ax)
            return
        if ax == COMPL + ".0":
            self.need(self.surface == C, ax)
            self.to = True
            return
        if ax == C + ".send":
            self.need(self.surface == C and self.to, ax)       # a message with no recipient is refused
            self.outbox += 1
            self.sending = True                                # the undo window runs; the composer stays until the clock moves past it
            return
        if ax == AX + ".people":
            self.need(self.surface == "iphone-mailboxes" and self.mode == "mailboxes", ax)
            self.surface, self.people_page = PEOPLE, "list"
            return
        if ax.startswith(PEOPLE + "."):
            self.need(self.surface == PEOPLE, ax)
            r = ax[len(PEOPLE) + 1:]
            if r.startswith("list.person."):
                self.need(self.people_page == "list", ax)
                self.person, self.people_page = int(r.rsplit(".", 1)[1]), "contact"
            elif r == "contact.vip":
                self.need(self.people_page == "contact", ax)
                first = next(m for m in self.msgs if m["from"].lower() in [a.lower() for a in FX["contacts"][self.person]["addresses"]])
                address = first["from"].strip().lower()
                self.vip_marked ^= {address}            # the act marks the first mail's sender (PeoplePhoneState.toggleVip)
            elif r == "key.way-out":
                self.need(not self.has("way-out-key-missing"), ax)
                if self.people_page == "contact":
                    self.people_page = "list"
                elif self.has("way-back-press-lost") and not self.lost:
                    self.lost = True                           # the press runs and the screen does not move, once
                else:
                    self.surface = "iphone-mailboxes"
            else:
                raise Unreadable("click %s: no control" % ax)
            return
        if ax in (ADD_SCREEN + ".add.address", ADD_SCREEN + ".add.password"):
            self.need(self.surface == ADD_SCREEN, ax)
            self.typing = ax.rsplit(".", 1)[1]
            return
        if ax == ADD_SCREEN + ".add.continue":
            self.need(self.surface == ADD_SCREEN, ax)
            self.added.append({"id": "acc-new-%d" % len(self.added), "name": NEW_ADDRESS, "address": NEW_ADDRESS, "colour": "#888888", "icon_id": None, "unread": 0})
            self.surface = "iphone-mailboxes"
            return
        if ax == ADD_ID:
            self.need(self.surface == "iphone-mailboxes" and self.mode == "accounts" and not self.has("add-key-settings"), ax)
            if self.add_screen and not self.has("add-key-dead"):
                self.surface = ADD_SCREEN
            return
        if ax == "iphone-inbox.back":
            self.need(self.surface == "iphone-inbox", ax)
            self.surface = "iphone-settings" if self.has("starts-elsewhere") else "iphone-mailboxes"
            return
        self.need(ax.startswith(AX + "."), ax)
        r = ax[len(AX) + 1:]
        on16 = self.surface == "iphone-mailboxes" and self.mode == "mailboxes"
        on17 = self.surface == "iphone-mailboxes" and self.mode == "accounts"
        if r.startswith("key."):
            self.need(self.surface == "iphone-mailboxes", ax)
            if r == "key.field-key" and not self.has("field-key-dead"):
                self.surface = "iphone-settings"
            elif r == "key.field":
                self.surface = "iphone-palette"
            elif r == "key.way-out" and not self.has("way-out-dead"):
                self.open_inbox()
            return
        if r.startswith("chip."):
            self.need(on16 and not (self.has("chip-act-removed") and r not in ("chip.all", "chip.more")), ax)
            who = r[5:]
            if who == "all":
                self.picked = set()
            elif who == "more":
                if not self.has("more-chip-dead"):
                    self.mode = "accounts"
            elif not self.has("chip-sets-nothing"):
                self.picked = set() if self.picked == {who} else {who}
            return
        if r == "edit":
            self.need(on16 and not self.has("edit-act-removed"), ax)
            self.editing = not self.editing
            return
        if r == "labels":
            self.need(on16, ax)
            if not self.has("labels-caption-dead"):
                self.surface = "iphone-labels-contacts"
            return
        if r == "all" or r.startswith("mailbox."):
            self.need(on16, ax)
            slug_ = "all-inboxes" if r == "all" else r[len("mailbox."):]
            if self.editing and slug_ not in ("outbox", "all-inboxes"):
                self.hidden ^= {slug_}
            elif not self.has("mailbox-opens-nothing"):
                names = {slug(n): n for n in ORDER}
                names["outbox"] = "Outbox"
                self.open_inbox(None if slug_ == "all-inboxes" else names[slug_])
            return
        if r.startswith("label.") or r.startswith("smart."):
            self.need(on16, ax)
            pool = (self.built_in + self.labels) if r.startswith("label.") else self.smart
            name = next((n for n, k in pool if k == r.split(".", 1)[1]), None)
            self.need(name is not None, ax)
            if r.startswith("smart.") and self.has("smart-opens-nothing"):
                return
            if r.startswith("label.") and name in BUILT_IN_LABELS:        # a built-in label is a pinned tab: the inbox shows that tab
                self.open_inbox()
                self.tab = "primary" if self.has("built-in-label-no-tab") else r.split(".", 1)[1]
                return
            self.open_inbox(None if (r.startswith("label.") and self.has("label-opens-all-inboxes")) else name)
            return
        if r == "accounts.all":
            self.need(on17, ax)
            if not self.has("all-accounts-dead"):
                self.picked = set()
            return
        if r.startswith("account.") and r.endswith(".tick"):
            self.need(on17 and not self.has("tick-act-removed"), ax)
            self.picked ^= {r[len("account."):-len(".tick")]}
            return
        if r == "show-selected":
            self.need(on17 and bool(self.picked), ax)
            if not self.has("show-selected-dead"):
                self.open_inbox()
            return
        if r == "done":
            self.need(on17, ax)
            if not self.has("done-dead"):
                self.mode = "mailboxes"
            return
        raise Unreadable("click %s: no control" % ax)


FAKE_SECRETS = ("owner@whoosh-check.invalid", "check-password")      # checks/realcore_mailfake.py ADDRESS and PASSWORD (read at run time by --add)


ADDRESSES5 = ["owner@whoosh-check.invalid"] + ["account%d@whoosh-check.invalid" % i for i in range(2, 6)]


class AddPhone:
    """A stand-in of the kind-s run: a phone on its welcome with no account, the quick start's screen 6, Settings' accounts page, Mailboxes with its "+N" chip
    and screen 17, the add screen, and an engine that adds the account typed (one shared password)."""
    def __init__(self, mut=()):
        self.mut = set(mut)
        self.surface, self.screen, self.step, self.typed, self.accounts, self.picked = WELCOME, "1", "first", None, [], None
        self.fields, self.mode, self.page, self.back_to, self.ticked = {}, "mailboxes", "home", "iphone-mailboxes", None

    def close(self):
        pass

    def uistate(self):
        return {"surface": self.surface}

    def send(self, verb, *args):
        if verb == "fixture" and args == ("reset",):
            return {"ok": True}
        raise Unreadable("%s %s: not modelled" % (verb, args))

    def type(self, text):
        self.fields[self.typed] = text
        return {"ok": True}

    def _add(self, key):
        if self.fields.get(key + "add.password") == FAKE_SECRETS[1]:
            n = len(self.accounts) + 1
            self.accounts.append({"id": "acc-fake-%d" % n, "address": self.fields.get(key + "add.address"), "n": n})
            return True
        return False

    def click(self, ax):
        if ax == W + "skip":
            self.screen, self.step = "6", "account"
        elif ax in (W + "add.address", W + "add.password", ADD_SCREEN + ".add.address", ADD_SCREEN + ".add.password"):
            self.typed = ax
        elif ax == W + "add.continue" and self.screen == "6":
            if self._add(W):
                self.screen, self.step = "7", "ai"
        elif ax == ADD_SCREEN + ".add.continue":
            self.need(self.surface == ADD_SCREEN, ax)
            if self._add(ADD_SCREEN + "."):
                self.surface = self.back_to                      # the add screen pops to the screen that opened it
        elif ax in (W + "continue", W + "not-now"):
            if ax == W + "not-now":
                self.surface, self.step = "iphone-inbox", "done"
        elif ax == "iphone-inbox.back":
            self.need(self.surface == "iphone-inbox", ax)
            self.surface = "iphone-mailboxes"
        elif ax == AX + ".settings":
            self.need(self.surface == "iphone-mailboxes", ax)
            self.surface, self.page = "iphone-settings", "home"
        elif ax == SET_ACCOUNTS:
            self.need(self.surface == "iphone-settings", ax)
            self.page = "accounts"
        elif ax == SET_ADD:
            self.need(self.surface == "iphone-settings" and self.page == "accounts", ax)
            self.surface, self.back_to, self.fields = ADD_SCREEN, "iphone-settings", {}
        elif ax == "iphone-settings.back":
            self.need(self.surface == "iphone-settings", ax)
            self.page = "home"
        elif ax == "iphone-settings.done":
            self.need(self.surface == "iphone-settings", ax)
            self.surface = "iphone-mailboxes"
        elif ax == AX + ".chip.more":
            self.need(self.surface == "iphone-mailboxes" and len(self.accounts) > CHIP_ACCOUNTS, ax)
            self.mode = "accounts"
        elif ax == ADD_ID:
            self.need(self.surface == "iphone-mailboxes" and self.mode == "accounts", ax)
            if not self.has("plus-key-opens-nothing"):
                self.surface, self.back_to, self.fields = ADD_SCREEN, "iphone-mailboxes", {}
        elif ax.startswith(AX + ".account.") and ax.endswith(".tick"):
            self.need(self.surface == "iphone-mailboxes" and self.mode == "accounts", ax)
            self.ticked = ax[len(AX + ".account."):-len(".tick")]
        elif ax == AX + ".show-selected":
            self.need(self.ticked is not None, ax)
            self.surface, self.mode = "iphone-inbox", "mailboxes"
        elif ax.startswith(AX + ".chip."):
            who = ax.rsplit(".", 1)[1]
            self.need(self.surface == "iphone-mailboxes" and who in [a["id"] for a in self.accounts], ax)
            self.ticked = who
        elif ax == AX + ".all":
            self.need(self.surface == "iphone-mailboxes", ax)
            self.surface = "iphone-inbox"
        else:
            raise Unreadable("click %s: no control" % ax)
        return {"ok": True}

    def need(self, ok, ax):
        if not ok:
            raise Unreadable("click %s: no control" % ax)

    def rows(self, ax):
        if ax == W + "step":
            return [{"ax": ax, "step": self.step, "screen": self.screen}]
        if ax in (W + "add", ADD_SCREEN + ".add"):
            return [{"ax": ax, "error_text": ""}]
        if ax == AX + ".title":
            return [{"ax": ax, "text": "Accounts" if self.mode == "accounts" else "Mailboxes", "sub": ""}]
        if ax == AX + ".state":
            return [{"ax": ax, "mode": self.mode, "editing": False, "picked": [], "hidden": []}]
        if ax == AX + ".chips":
            out = [{"ax": AX + ".chip.all", "id": "all", "title": "All", "on": True}]
            if not self.has("add-lands-nowhere"):
                out += [{"ax": AX + ".chip.%s" % a["id"], "id": a["id"], "title": a["address"], "on": False} for a in self.accounts[:CHIP_ACCOUNTS]]
            return out
        if ax == AX + ".accounts":
            return [] if self.has("add-lands-nowhere") else [{"ax": AX + ".account.%d" % i, "id": a["id"], "address": a["address"]} for i, a in enumerate(self.accounts)]
        if ax == "iphone-inbox.list":
            if self.has("chip-opens-wrong"):
                return [{"ax": "iphone-inbox.list.row.0", "id": "m1", "account": "acc-other", "subject": "Account 9: message 1"}]
            who = next((a for a in self.accounts if a["id"] == self.ticked), self.accounts[0] if self.accounts else {"id": "acc-fake-1", "n": 1})
            n = 1 if self.has("new-row-other-mail") else who["n"]
            return [{"ax": "iphone-inbox.list.row.0", "id": "m1", "account": who["id"], "subject": "Account %d: message 1" % n}]
        if ax == "iphone-inbox.title":
            return [{"ax": ax, "text": "x", "line": ""}]
        raise Unreadable("rows %s: not modelled" % ax)

    def measure(self, ax):
        if ax == AX + ".note":
            return {"frame": {"x": 32, "y": 560, "w": 330, "h": 36}}
        if ax == AX + ".show-selected":
            return {"frame": {"x": 16, "y": 690 if self.has("key-pinned-with-five") else 612, "w": 358, "h": 52}}
        raise Unreadable("measure %s: not modelled" % ax)

    def has(self, name):
        return name in self.mut


def selftest_add():
    """The add run on its stand-in: clean is green; each MUTADD broken copy turns its case red; no server in the environment is NOT JUDGED."""
    clean = run_add(AddPhone(), FakeClock(), FAKE_SECRETS, ADDRESSES5)
    bad = [c for c in clean if c[1] != "PASS"]
    for cid, verdict, detail in clean:
        print("add model %-10s %s :: %s" % (verdict, cid, " ".join(str(detail).split())[:200]))
    missed = []
    for name, case, how in add_mutants_table():
        if name == "add-no-server":
            cs = run_add(AddPhone(), FakeClock(), None, ADDRESSES5)
            red = any(c[0] == case and c[1] == "NOT JUDGED" and "mailboxesphone-add|s|" in c[2] for c in cs)
        elif name == "too-few-addresses":
            cs = run_add(AddPhone(), FakeClock(), FAKE_SECRETS, ADDRESSES5[:3])
            red = any(c[0] == case and c[1] == "NOT JUDGED" and "RIG_MAIL_ACCOUNTS" in c[2] for c in cs)
        else:
            cs = run_add(AddPhone([name]), FakeClock(), FAKE_SECRETS, ADDRESSES5)
            red = any(c[0] == case and c[1] == "FAIL" for c in cs)
        print("| %s | %s | %s |" % (name, case, "seen (red or not judged as declared)" if red else "NOT RED"))
        if not red:
            missed.append(name)
    return bad, missed, clean


def selftest():
    """Clean stand-in green on every case; every declared mutant red on its named case. Prints the clean cases, the table and the totals line."""
    kit = {n: open(os.path.join(DRAWING, n), encoding="utf-8").read() for n in ("kit.css", "brand.css", "k.mjs")}
    FRAME_TEXT["text"] = stand_in_frame_text(kit)
    muts = mutants_table()
    clean = run_cases(Phone(), FakeClock())
    ids = [c[0] for c in clean]
    bad_clean = [c for c in clean if c[1] != "PASS"]
    for cid, verdict, detail in clean:
        print("model %-10s %s :: %s" % (verdict, cid, " ".join(str(detail).split())[:200]))
    rows, missed = [], []
    for name, case, how in muts:
        cases = run_cases(Phone([name]), FakeClock())
        red = any(c[0] == case and c[1] == "FAIL" for c in cases)
        also = sorted(c[0].split(".", 1)[1] for c in cases if c[1] == "FAIL" and c[0] != case)
        rows.append((name, case, red, also))
        if not red:
            missed.append(name)
    named = {case for _, case, _ in muts}
    stray = [i for i in ids if i not in named]
    unknown = sorted(named - set(ids) - {c[0] for c in run_cases(Phone(["duo-run"]), FakeClock())})     # a case only the closed Duo's run has
    print("| mutant (declared) | case | seen red |")
    print("|---|---|---|")
    for name, case, red, also in rows:
        print("| %s | %s | %s%s |" % (name, case, "RED on this case" if red else "NOT RED", ("; also red: " + ", ".join(also)) if also and red else ""))
    for i in stray:
        print("NO MUTANT %s" % i)
    for i in unknown:
        print("STRAY MUTANT names the case %s, which no run has" % i)
    print("%d mutants, %d not seen red; %d clean failures or not judged, %d cases without a mutant, %d mutants naming no case" % (
        len(rows), len(missed), len(bad_clean), len(stray), len(unknown)))
    away = [c for c in run_cases(Phone(add_screen=False), FakeClock()) if c[0] == "IP-mailboxes-2.add-key"]
    nj_ok = len(away) == 1 and away[0][1] == "NOT JUDGED" and ADD_SCREEN in away[0][2]
    print("screen not registered: %s :: %s" % (away[0][1] if away else "missing", " ".join(str(away[0][2]).split())[:160] if away else ""))
    duo_clean = run_cases(Phone(["duo-run"]), FakeClock())
    duo_bad = [c for c in duo_clean if c[1] != "PASS"]
    print("duo run (the closed Duo's column, frame mode column): %d cases, %d not green%s" % (len(duo_clean), len(duo_bad), "".join("; %s %s: %s" % (c[0], c[1], str(c[2])[:120]) for c in duo_bad)))
    add_bad, add_missed, add_clean = selftest_add()
    print("add run: %d cases, %d not green on the clean stand-in, %d mutants not seen" % (len(add_clean), len(add_bad), len(add_missed)))
    line, f, u = totals(clean)
    print(line)
    return 0 if not (missed or bad_clean or stray or unknown or add_bad or add_missed) and len(clean) > 0 and nj_ok and not duo_bad else 1



# ---------------------------------------------------------------- the add run (--add): the REAL engine against the rig's loopback mail server
# Run line (checks/iphone/mailboxes.check): `mailboxesphone-add|s|python3 checks/mailboxesphone-check.py --add`, the same kind `s` as the quick start's
# `welcomephone-add` (--with-mac --shared-server: no --fixture-core, WHOOSH_SHARED_SERVER=<imap>:<smtp>, the phone's socket in WHOOSH_IPHONE_SOCKET_DIR).
# With no account yet the phone is on its welcome, so the account is added the owner's way there (screen 6, the quick start's own ids, the fake's address and
# password), then Mailboxes lists it. One account is one chip and no "+N" chip, so screen 17 (reached by "+N") does not exist in this run: what the owner sees
# is the account's chip on screen 16 and its mail in the inbox.
W = "iphone-welcome."
WhooshGap = 16                      # WhooshSpacing.s16, the gap the layout puts between the note and the key (MailboxesAccountsScreen.swift); a tolerance of two steps
ADD_CASES = ["IP-mailboxes-add.added", "IP-mailboxes-add.listed", "IP-mailboxes-add.opens-inbox", "IP-mailboxes-add.second", "IP-mailboxes-add.five-key-under-note"]
SET_ACCOUNTS, SET_ADD = "iphone-settings.row.accounts", "iphone-settings.row.add-account"      # Settings' accounts page and its add row (lane/settings SettingsPhoneAddAccount.ax)
NEEDED = CHIP_ACCOUNTS + 2          # "+N" and screen 17 appear with more than CHIP_ACCOUNTS accounts (MailboxesModel.chips): CHIP_ACCOUNTS + 1 added first, the + key adds one more


def card_words(ctl, password):
    """The add card's refusal words first (a failing line is cut at 300 characters, the cause must not be): error_text, error_header, engine_words, notice,
    wait_line, then the other fields; a field that holds the password is left out."""
    try:
        row = (ctl.rows(ADD_SCREEN + ".add") or ctl.rows(W + "add") or [{}])[0]
    except Exception as e:                                     # noqa: BLE001
        return "the card does not answer (%s)" % str(e)[-60:]
    first = [(k, row.get(k)) for k in ("error_text", "error_header", "engine_words", "notice", "wait_line") if row.get(k)]
    rest = [(k, v) for k, v in row.items() if k not in dict(first) and password not in str(v)]
    return "; ".join("%s=%r" % kv for kv in first + rest) or "the card holds no words"


def run_add(ctl, clock=Clock, secrets=None, addresses=None):
    r = Run(ctl, clock)
    if not secrets:
        for cid in ADD_CASES:
            r.not_judged(cid, "no loopback mail server: run it as the line `mailboxesphone-add|s|python3 checks/mailboxesphone-check.py --add` (WHOOSH_SHARED_SERVER is not set, the engine is the test engine)")
        return r.cases
    address, password = secrets
    wait = lambda read, ok, secs=ADD_WAIT_S: r.until_for(read, ok, secs)
    c = r.ctl

    def added():
        try:
            if not str(c.uistate().get("surface", "")).startswith(WELCOME):
                return None, "the phone is not on its welcome (surface %r): this run starts with no account (the kind-s launch)" % c.uistate().get("surface")
            for ax in (W + "skip",):
                r.click(ax)
            if wait(lambda: (c.rows(W + "step") or [{}])[0].get("screen"), lambda v: v == "6", WAIT_S) != "6":
                return None, "screen 6 of the quick start was not reached after Skip"
            for ax, text in ((W + "add.address", address), (W + "add.password", password)):
                r.click(ax)
                c.type(text)
            r.click(W + "add.continue")
            seven = wait(lambda: (c.rows(W + "step") or [{}])[0].get("screen") == "7" or bool((c.rows(W + "add") or [{}])[0].get("error_text")), lambda v: v is True)
            if (c.rows(W + "step") or [{}])[0].get("screen") != "7":
                return False, "the add did not land within %d s; the card says: %s" % (ADD_WAIT_S, card_words(c, password))
            phonestart_left = leave_welcome(c)
            return str(phonestart_left).startswith("iphone-inbox"), "the account was added and the welcome left (surface %r)" % (phonestart_left,)
        except Unreadable as e:
            return None, "a step did not answer: %s" % e
    ok = r.case("IP-mailboxes-add.added", added)
    if not ok:
        for cid in ADD_CASES[1:]:
            r.not_judged(cid, "the add did not complete (IP-mailboxes-add.added)")
        return r.cases
    me = {}

    def listed():
        if r.reach16(False) != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        chips = r.until(r.chips, lambda v: any(x.get("title") == address for x in v))
        accounts = r.ctl.rows(AX + ".accounts")
        me["chip"] = next((x for x in chips if x.get("title") == address), None)
        in_list = any(x.get("address") == address for x in accounts)
        return me["chip"] is not None and in_list, "chips %s; accounts listed %s (want the added address %s on a chip and in the list)" % ([x.get("title") for x in chips], [x.get("address") for x in accounts], address)
    r.case("IP-mailboxes-add.listed", listed)

    def opens():
        if not me.get("chip"):
            return None, "no chip for the added account (IP-mailboxes-add.listed)"
        r.click(me["chip"]["ax"])
        r.click(AX + ".all")
        rows = r.until_for(lambda: c.rows("iphone-inbox.list"), lambda v: len(v) > 0, LIST_WAIT_S)
        title = r.inbox_title()
        stray = sorted({x.get("account") for x in rows if x.get("account") not in (me["chip"]["id"],)})
        return r.surface() == "iphone-inbox" and bool(rows) and not stray, "after the chip and All inboxes the surface reads %r, title %r, %d rows, accounts of other rows %s" % (r.surface(), title, len(rows), stray)
    r.case("IP-mailboxes-add.opens-inbox", opens)

    def second():
        """The + key of screen 17 with several accounts: the first account was added on the welcome; Settings' accounts page adds up to CHIP_ACCOUNTS + 1 (the
        only drawn door while no "+N" exists), screen 17 opens by "+N", the + key adds one more, its row is on screen 17 and its inbox shows mail naming it."""
        have = list(addresses or [])
        if len(have) < NEEDED or have[0] != address:
            return None, "RIG_MAIL_ADDRESSES holds %d address(es) %s, the run needs %d (the first is the one added on the welcome, %s): set RIG_MAIL_ACCOUNTS=%d outside the tool" % (len(have), have, NEEDED, address, NEEDED)

        def add_through(door, addr):
            r.click(door)
            if r.until(r.surface, lambda x: x == ADD_SCREEN) != ADD_SCREEN:
                return "the door %s did not open %s" % (door, ADD_SCREEN)
            for ax, text in ((ADD_SCREEN + ".add.address", addr), (ADD_SCREEN + ".add.password", password)):
                if not r.click(ax):
                    return "step %s: no control" % ax
                c.type(text)
            r.click(ADD_SCREEN + ".add.continue")
            end = r.clock.now() + ADD_WAIT_S
            while r.clock.now() < end and r.surface() == ADD_SCREEN and not (c.rows(ADD_SCREEN + ".add") or [{}])[0].get("error_text"):
                r.clock.sleep(STEP_S)
            if r.surface() == ADD_SCREEN:
                return "the add of %s did not land in %d s; the card says: %s" % (addr, ADD_WAIT_S, card_words(c, password))
            return ""
        if r.reach16(False) != ("iphone-mailboxes", "Mailboxes"):
            return None, "screen 16 not reached"
        r.click(AX + ".settings")
        if r.until(r.surface, lambda x: x == "iphone-settings") != "iphone-settings":
            return None, "Settings did not open from Mailboxes"
        r.click(SET_ACCOUNTS)
        for addr in have[1:CHIP_ACCOUNTS + 1]:
            why = add_through(SET_ADD, addr)
            if why:
                return None, "adding %s through Settings' accounts page: %s" % (addr, why)
        r.click("iphone-settings.back")
        r.click("iphone-settings.done")
        if r.reach16(False) != ("iphone-mailboxes", "Mailboxes"):
            return None, "Mailboxes not reached after Settings"
        r.click(AX + ".chip.more")
        if r.until(r.where, lambda w: w == ("iphone-mailboxes", "Accounts")) != ("iphone-mailboxes", "Accounts"):
            return None, "screen 17 did not open from the +N chip with %d accounts added" % (CHIP_ACCOUNTS + 1)
        listed_before = len(c.rows(AX + ".accounts"))
        new = have[CHIP_ACCOUNTS + 1]
        r.click(ADD_ID)
        if r.until(r.surface, lambda x: x == ADD_SCREEN) != ADD_SCREEN:
            return False, "after the + key the surface reads %r, want %r (the + key opened nothing)" % (r.surface(), ADD_SCREEN)
        for ax, text in ((ADD_SCREEN + ".add.address", new), (ADD_SCREEN + ".add.password", password)):
            if not r.click(ax):
                return None, "step %s: no control" % ax
            c.type(text)
        r.click(ADD_SCREEN + ".add.continue")
        end = r.clock.now() + ADD_WAIT_S
        while r.clock.now() < end and r.surface() == ADD_SCREEN and not (c.rows(ADD_SCREEN + ".add") or [{}])[0].get("error_text"):
            r.clock.sleep(STEP_S)
        if r.surface() == ADD_SCREEN:
            return None, "the add of %s through the + key did not land in %d s; the card says: %s" % (new, ADD_WAIT_S, card_words(c, password))
        rows = r.until_for(lambda: c.rows(AX + ".accounts"), lambda v: any(x.get("address") == new for x in v), WAIT_S)
        row = next((x for x in rows if x.get("address") == new), None)
        if row is None:
            return False, "screen 17 lists %d accounts (%d before the + key), none with the address %s" % (len(rows), listed_before, new)
        r.click("%s.account.%s.tick" % (AX, row["id"]))
        r.click(AX + ".show-selected")
        mail = r.until_for(lambda: c.rows("iphone-inbox.list"), lambda v: len(v) > 0, LIST_WAIT_S)
        tag = "Account %d" % (CHIP_ACCOUNTS + 2)
        wrong = sorted({str(x.get("subject")) for x in mail if tag not in str(x.get("subject"))})
        return bool(mail) and not wrong, "the + key added %s: its row is on screen 17; its inbox shows %d rows, subjects not naming %r: %s" % (new, len(mail), tag, wrong[:3])
    r.case("IP-mailboxes-add.second", second)

    def five_under_note():
        """With 5 accounts the title, the list, the note and the key fit above the foot: the key stands UNDER the note, as frame 17 draws it."""
        if r.reach17(False) != ("iphone-mailboxes", "Accounts"):
            return None, "screen 17 not reached"
        rows = c.rows(AX + ".accounts")
        if len(rows) != NEEDED:
            return None, "the run holds %d accounts, this case judges the layout with %d (the second case's result)" % (len(rows), NEEDED)
        r.click("%s.account.%s.tick" % (AX, rows[0]["id"]))
        try:
            fr = measure_frames(r, "%s.account.%s.tick" % (AX, rows[0]["id"]), AX + ".show-selected", AX + ".note")
            key, note = fr[AX + ".show-selected"], fr[AX + ".note"]
        except Exception as e:                                 # noqa: BLE001
            return None, "a frame cannot be measured (after one redraw with the probe on): %s" % str(e)[-120:]
        gap = key["y"] - (note["y"] + note["h"])
        under = 0 <= gap <= 2 * WhooshGap                          # right under the note: the layout's own gap (one step of the spacing scale), not a key pinned far below it
        return under, "%d accounts, one ticked: Show selected at y %.0f, the note at y %.0f to %.0f, a gap of %.0f (want the key right under the note, at most %d)" % (len(rows), key["y"], note["y"], note["y"] + note["h"], gap, 2 * WhooshGap)
    r.case("IP-mailboxes-add.five-key-under-note", five_under_note)
    return r.cases


def main():
    if "--selftest" in sys.argv:
        return selftest()
    try:
        ctl = Ctl(os.environ.get("WHOOSH_IPHONE_SOCKET_DIR", "") if "--add" in sys.argv else "").connect() if "--add" in sys.argv else Ctl().connect()
        why = ""
    except CouldNotDrive as e:
        ctl, why = NoSocket(str(e)), str(e)
    try:
        if "--add" in sys.argv:
            secrets = None
            if os.environ.get("WHOOSH_SHARED_SERVER", "").strip():
                sys.path.insert(0, os.path.join(ROOT, "journeys"))
                from lib import sharedserver
                fake = sharedserver.mailfake()
                secrets = (fake.ADDRESS, fake.PASSWORD)
            addresses = [a.strip() for a in os.environ.get("RIG_MAIL_ADDRESSES", "").split(",") if a.strip()]
            cases = run_add(ctl, Clock, secrets, addresses)
        else:
            cases = run_cases(ctl)
    finally:
        if why == "":
            ctl.close()
    for cid, verdict, detail in cases:
        print("%-10s %s :: %s" % (verdict, cid, " ".join(str(detail).split())[:1500]))
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| mutant | case it turns red | how it is made |")
    print("|---|---|---|")
    for name, case, how in mutants_table():
        print("| %s | %s | %s |" % (name, case, how))
    line, f, u = totals(cases)
    if why:
        sys.stderr.write("NOT JUDGED: %s\n" % why)
    print(line)
    return 1 if f or u else 0


if __name__ == "__main__":
    sys.exit(main())
