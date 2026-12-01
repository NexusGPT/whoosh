#!/usr/bin/env python3
"""The phone's inbox, screens 9 and 11 to 15 and 8c of the accepted drawing (IP-inbox-1 to IP-inbox-4, docs/TEST-PLAN.md; RI-04, RI-14,
RI-15, RI-32, RI-35).

Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR) and reads the app's own rows, never a built screen's words:
  rows iphone-inbox.state   title, line, select mode, "3 selected", filter, menus, network, banner, empty state (InboxPhoneProbe.state)
  rows iphone-inbox.peek    the long-press peek and its menu while it is up
  rows iphone-inbox.list    the rows as drawn; rows iphone-inbox.undo the capsule; rows iphone-frame.state the top keys
  rows iphone-inbox.refresh the list's last read (`refreshed_at`), the pull's mark (`pulling`) and the engine's server checks (`server_checks`)
Every control of screens 9 and 11 to 15 is clicked once (its id is the drawn control's id) and its outcome read; a step waits for the value
it wants up to WAIT_S, never for two equal reads. Expected values come from the fixture (journeys/lib/fixture.py, fixtures/tests-j7.json)
and the drawing's words (docs/design/boards/iphone-screens-s1/g1.mjs, g0.mjs 8c).
The check leaves the first-launch welcome first (journeys/lib/phonestart.py); if it stays, every driven case is NOT JUDGED with the remedy.
Source cases run with no app: the inbox folder opens no NavigationStack, says no sentence that needs a Mac, and 8c's key calls the one
add-account screen.
Run (the lead): WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/inboxphone-check.py
Self-test: python3 checks/inboxphone-check.py --selftest   (a stand-in phone: clean is green; every mutant below turns its case red)
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import json
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.fixture import ROWS, ACCOUNT          # noqa: E402
sys.path.append(os.path.join(ROOT, "checks", "iphone", "lib"))
import composer_doors                          # noqa: E402  unit M2.10: the new message's doors as a person has them

INBOX_DIR = os.path.join(ROOT, "Sources", "Features", "InboxPhone")
# Ruling P2.8 (24 Nov 2026): the server check is a plain blocking call. UniFFI 0.29's Swift for an async method of the interface does not
# compile in Swift 6 mode (build d035bbfad: Generated/contracts.swift:35839 and :35868, "passing closure as a 'sending' parameter"). Each
# declaration below is read from the repo (path from ROOT): (path, language, the item that must not carry async_trait, or None).
SERVER_CALL_FILES = [
    ("core/crates/contracts/src/command.rs", "rust", r"pub trait WhooshCore\b"),
    ("core/crates/engine/src/rust_core.rs", "rust", r"impl WhooshCore for RustCore\b"),
    ("Sources/CoreBridge/FixtureServerCheck.swift", "swift", None),
    ("Sources/CoreBridge/WhooshCoreDefaults.swift", "swift", None),
]
S = "iphone-inbox"
ROW = lambda i: "%s.list.row.%d" % (S, i)
WAIT_S, STEP_S = 5.0, 0.1                     # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md)
TOP_KEYS = [S + ".back", S + ".select", S + ".filter"]
MENU_IDS = ["reply", "archive", "snooze", "label", "pin", "read", "why", "rule", "junk", "block"]   # drawing 11; "rule" since the AI settings part sets InboxPhoneRuleDoor.open (lane/settingsai 4a97587e2)
MENU_MUST = {"Reply", "Mark done", "Snooze", "Label", "Why here?", "Create a rule from this message", "Junk", "Block sender"}   # IP-inbox-3: every swipe act by its NAME (SwipeAction.title: "Mark done", the Mac's word, lane/swipes d68ec6311), then Junk and Block sender
READ_WORD = lambda unread: "Mark read" if unread else "Mark unread"   # the read act follows the row (SwipeAction.word(unread:))
PIN_WORD = lambda pinned: "Unpin" if pinned else "Pin"          # Pin follows the row: a pinned row offers Unpin (driven 3c33a3474: msg-01 is pinned)
# This account only (lead's ruling of 19 Nov, round 3): the account of the mail in view, the first row shown when no single account is ticked
# on Mailboxes; its menu row and chip name it ("Only <the account's name>"); absent on an empty list.
FIRST_ACCOUNT = ROWS[0]["account"]
ONLY = "Only %s" % ACCOUNT[FIRST_ACCOUNT]["name"]
COMPOSER_WAY_OUT = "iphone-composer.key.way-out"   # the new message's Cancel in the frame's column on a Duo (unit D4, ComposerPhoneKeys.swift:65)
UNDO_BUTTON = "iphone-frame.undo.button"   # the frame's capsule button: the frame registers its click on the shown source (root/frame c14670e80)
CAPSULE_GAP = 12                 # drawing 15: the capsule 12 above the foot bar (the frame's PhoneUndoHost `room`, root/frame 991cd36b5)
EMPTY_FOOT = 120                # kit.css `.empty{padding:0 40px 120px}` (PhoneMetrics.listBottomRoom)
PEEK_CARD_H = 180               # kit.css `.peek` with g1.mjs screen 11's words: 96 to 276 (InboxDrawn.peekCardHeight)
CHIP_BELOW = 6                  # kit.css `.fchip{margin:0 18px 6px}`: the list's top line 6 under the chip; the chip right under the tabs
PEEK_MENU_BELOW = 216            # g1.mjs screen 11: the menu at top 312, the card at top 96 (InboxDrawn.peekMenuTop - peekTop)
PEEK_SIDE = 14                  # g1.mjs screen 11: `.peek{left:14px}`, `cm(..., "left:14px")` (InboxDrawn.peekSide)
MENU_PEEK_W = 262               # drawing 11's menu width (g1.mjs:10 `width:262px`; InboxMenuWidth.peek)
CAPSULE_H = 46                  # the frame's capsule height (PhoneCapsule.swift, PhoneMetrics.undoHeight, drawn `.undo` 46)
TITLE = "All inboxes"            # the Mac's name (SidebarState "All inboxes"; the open mail's Back reads the same): one name per thing
FILTER_WORDS = ["Unread", "Needs Reply", "With files", "From VIPs", ONLY]   # the drawing's order (g1.mjs screen 13)
JUNK_VERB = "Moved to Junk"
BANNER = "No network. Showing stored mail."
with open(os.path.join(ROOT, "fixtures", "tests-j7.json"), encoding="utf-8") as _f:
    REFUSED = json.load(_f)["refused_account"]
PRIMARY = ROWS                                 # the primary tab as served, in its order (the J7.3 order: pinned first)
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md) or fix journeys/lib/phonestart.py"

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT tabs-missing          | IP-inbox-1.9-tabs-under-title | InboxPhoneScreen draws no PhoneHeader tabs (the tabs row source answers none)
# MUT top-keys-old          | IP-inbox-1.9-top-keys         | the frame's old top (back, Select, the three dots) drawn instead of InboxPhoneTop
# MUT peek-not-opened       | IP-inbox-3.11-peek-up         | the row's long press (`.press`) sets no peek (InboxPhoneActs.openPeek returns before `state.peek =`)
# MUT menu-says-done       | IP-inbox-3.11-menu-words      | the menu offers the act by the swiped row's word "Done", not its name "Mark done"
# MUT label-missing         | IP-inbox-3.11-menu-words      | Label removed from InboxPhoneActs.rowMenu
# MUT peek-stays            | IP-inbox-1.11-close           | the dimmer's tap leaves `state.peek` set
# MUT menu-pin-noop         | IP-inbox-1.11-pin             | the menu's Pin item runs nothing (`{}`)
# MUT menu-read-noop        | IP-inbox-1.11-read            | the menu's Mark read item runs nothing
# MUT menu-snooze-noop      | IP-inbox-1.11-snooze          | the menu's Snooze item opens no time sheet
# MUT reply-noop            | IP-inbox-1.11-reply           | the menu's Reply item opens no composer
# MUT label-noop            | IP-inbox-1.11-label           | the menu's Label item opens no picker
# MUT no-tick               | IP-inbox-1.12-three-selected  | a tick in select mode changes nothing ("3 selected" absent)
# MUT select-all-partial    | IP-inbox-1.12-select-all      | Select all ticks the first row only
# MUT cancel-stays          | IP-inbox-1.12-cancel          | Cancel leaves select mode on
# MUT reset-keeps-select   | IP-inbox-1.12-reset-ends-select | `fixture reset` leaves select mode on and the ticks in place (no reset hook in the inbox part, round 18)
# MUT acts-on-first-rows    | IP-inbox-2.ticked-gone        | Mark done on the selection acts on rows 0-2, not the ticked 1-3
# MUT no-capsule            | IP-inbox-2.15-capsule         | the selection's Mark done shows no capsule
# MUT undo-wrong            | IP-inbox-2.15-undo            | Undo brings back nothing
# MUT sel-read-noop         | IP-inbox-1.12-read            | the bar's Unread changes no row
# MUT sel-more-empty        | IP-inbox-1.12-more            | the bar's More opens no menu
# MUT sel-pin-noop          | IP-inbox-1.12-more-pin        | More › Pin pins nothing
# MUT sel-snooze-noop       | IP-inbox-1.12-snooze          | the bar's Snooze leaves the row
# MUT filter-menu-empty     | IP-inbox-1.13-menu            | the filter key opens no menu
# MUT chip-shows-all        | IP-inbox-1.13-only-unread     | the Unread chip shows all rows (the filter's predicate keeps every row)
# MUT chip-stays            | IP-inbox-1.13-chip-clears     | the chip's x leaves the filter on
# MUT files-keeps-all       | IP-inbox-1.13-with-files      | With files keeps every row
# MUT list-waits            | IP-inbox-4.14-rows-stay       | the list waits for the network (empty while offline)
# MUT no-banner             | IP-inbox-4.14-banner          | no "No network. Showing stored mail." line while offline
# MUT done-waits            | IP-inbox-4.14-done-commits    | Mark done is refused while offline
# MUT refusal-drops-row     | IP-inbox-1.refused-row-stays  | a refused Mark done drops the row anyway
# MUT refusal-no-name       | IP-inbox-1.refusal-names-account | the refusal shows no account name
# MUT no-account-hidden     | IP-inbox-1.8c-no-account      | with no account the inbox draws the tab's empty state, not 8c
# MUT list-top-line-missing | IP-inbox-1.9-list-top-line  | no hairline across the width under the tabs (only the chosen tab's line), the owner's picture of 20 Nov
# MUT signin-line-kept     | IP-inbox-1.9-no-signin-line   | the inbox still draws "Provanta RFP needs a new sign-in · Sign in" under its title (no board draws it)
# MUT no-account-count-kept | IP-inbox-1.8c-no-account     | with no account listed, the title keeps its unread count ("31 unread")
# MUT add-account-noop      | IP-inbox-1.8c-add-account     | 8c's Add account opens nothing
# MUT junk-noop            | IP-inbox-1.11-junk            | the menu's Junk writes nothing (no markSpam): the row stays
# MUT junk-no-capsule      | IP-inbox-1.11-junk-capsule    | Junk shows no capsule
# MUT junk-undo-noop       | IP-inbox-1.11-junk-undo       | the capsule's Undo after Junk runs the engine's undo (markSpam has no undo entry): the mail stays in Junk
# MUT block-at-once        | IP-inbox-1.11-block-asks      | Block sender blocks on the first tap, before any confirm
# MUT block-no-confirm     | IP-inbox-1.11-block-asks      | Block sender opens no confirm naming the address
# MUT block-cancel-blocks  | IP-inbox-1.11-block-cancel    | the confirm's Cancel blocks
# MUT block-dim-stays      | IP-inbox-1.11-block-dim       | a tap on the dimmed list leaves the confirm up
# MUT block-confirm-noop   | IP-inbox-1.11-block-confirm   | the confirm's Block writes nothing
# MUT needs-reply-ignored  | IP-inbox-1.13-needs-reply     | Needs Reply keeps every row (the query's filters stay empty)
# MUT vips-ignored         | IP-inbox-1.13-vips            | From VIPs keeps every row (the query's mailbox stays the inbox)
# MUT account-ignored      | IP-inbox-1.13-this-account    | This account only keeps every account's rows (accountIds stays empty)
# MUT account-keeps-pinned  | IP-inbox-1.13-this-account    | the engine's rule shows through: another account's pinned row stays (driven b029e9680: acc-05's msg-02 beside acc-04's 5)
# MUT account-hidden-default | IP-inbox-1.13-this-account  | This account only takes the engine's first account (acc-01), not the first row shown's
# MUT account-row-unnamed  | IP-inbox-1.13-menu            | the menu row reads "This account only" without the account's name
# MUT chip-unnamed         | IP-inbox-1.13-this-account    | the chip reads "This account only" without the account's name
# MUT account-row-on-empty | IP-inbox-1.8c-no-account-row  | the menu offers This account only on an empty list (no row shown, no account ticked)
# MUT label-sheet-empty    | IP-inbox-1.12-label-sheet     | the bar's Label opens no sheet of labels
# MUT label-one-mail       | IP-inbox-1.12-label-all       | the picked label lands on the first ticked mail only
# MUT capsule-not-drawn    | IP-inbox-2.15-capsule-drawn   | the capsule's state is set but nothing is drawn (no frame for iphone-frame.undo)
# MUT title-capital-i      | IP-inbox-1.9-title-word       | the title reads 'All Inboxes' (InboxPhoneState.title's old key), not the Mac's 'All inboxes'
# MUT tab-name-raw         | IP-inbox-1.9-tab-names        | the strip draws the fixture's raw tab name 'all' (m.host.fixture?.tabName), not the catalogue's
# MUT capsule-under-foot   | IP-inbox-2.15-capsule-above-foot | the capsule sits at the screen's bottom, under the frame's foot bar (no footClearance)
# MUT banner-minute-one-digit | IP-inbox-4.14-banner-time  | PhoneTime writes the minute in one digit ('14:2'); the round 6 patch writes two
# MUT several-title-count  | IP-inbox-1.17-title-noun      | with several accounts ticked the title reads "3 of 30 shown" (the integration 12 picture, I1)
# MUT several-line-unread  | IP-inbox-1.17-line-count      | the line under the title keeps "23 unread", not "3 of 30 shown"
# MUT count-line-hidden-by-signin | IP-inbox-1.17-line-count | the count line is not drawn: "3 of 30 shown" only in the state (integration 14b picture shown-three)
# MUT emblems-first-three  | IP-inbox-1.17-ticked-emblems  | the emblems capsule shows the first three of all accounts, not the ticked ones
# MUT several-drops-pinned | IP-inbox-1.17-pinned-of-unticked | several ticked: a pinned mail of an unticked account leaves the list (merge 23: msg-02 of acc-05 missing)
# MUT peek-shows-tab       | IP-inbox-3.11-peek-label      | the peek's third field names the tab ("Primary") on a labelled mail, the build before this commit
# MUT peek-blank-unlabelled | IP-inbox-3.11-peek-tab-when-unlabelled | a mail with no label shows an empty third field
# MUT capsule-paper-kept   | IP-inbox-2.15-capsule-clear   | this part's paper band still stands under the frame's solid capsule (round 14's capsuleGround)
# MUT capsule-old-glass    | IP-inbox-2.15-capsule-clear   | the old 44 pt glass capsule, not the frame's solid 46 pt one
# MUT capsule-gap-from-fade | IP-inbox-2.15-capsule-gap    | the capsule placed from the 150 tall fade, a mail line too high (merge 21, drawing 15)
# MUT label-sheet-twice    | IP-inbox-1.12-label-sheet-once | the label sheet drawn twice (duo-panes: once by the list, once by the stack's inbox)
# MUT row-mark-unnamed    | IP-inbox-1.9-row-mark-names   | a mail line's emblem is named by the sender's address, not its account's name (PR4)
# MUT marks-pressed       | IP-inbox-1.9-marks-apart      | the three top emblems pressed together (merge 21 picture, drawing 9 `.accs` gap 5)
# MUT menu-narrow          | IP-inbox-3.11-menu-width      | the long-press menu narrower than drawn (merge 21 picture, drawing 11 width 262)
# MUT label-close-stays   | IP-inbox-1.12-label-close     | a tap on the dimmed list leaves the label sheet up
# MUT welcome-stays         | (every driven case NOT JUDGED) | the app cannot leave the welcome
# MUT pull-store-only       | IP-inbox-5.pull-new-line      | unit P2: the list's pull reads the phone's own store only (the build before this unit): no server check, no new line
# MUT pull-no-mark          | IP-inbox-5.pull-mark          | the pull's check runs but the list does not wait for it (no mark while it runs)
# MUT pull-checks-twice     | IP-inbox-5.pull-one-check     | one pull asks the engine's server check twice
# MUT src-pull-store-only   | IP-inbox-src.pull-asks-server | InboxPhoneScreen's `.refreshable` reads the store only again (`state.refresh(m)`, the build before unit P2)
# MUT src-pull-no-server    | IP-inbox-src.pull-asks-server | InboxPhoneState's pull never calls the engine's `checkServerNow`
# MUT src-pull-not-awaited  | IP-inbox-src.pull-asks-server | the pull reads the store before the server check ended (its task not awaited)
# MUT src-pull-on-main      | IP-inbox-src.pull-asks-server | ruling P2.8: the pull makes the engine's blocking call on the main actor, not on a detached task
# MUT core-interface-async  | IP-inbox-src.server-call-plain | ruling P2.8: the interface's `check_server_now` is `async` again (contracts command.rs, build d035bbfad)
# MUT core-trait-async-trait | IP-inbox-src.server-call-plain | `#[async_trait::async_trait]` back on the interface's trait WhooshCore
# MUT core-engine-async     | IP-inbox-src.server-call-plain | RustCore's `check_server_now` is `async` again, with async_trait on its impl
# MUT core-twin-async       | IP-inbox-src.server-call-plain | the test engine's twin (FixtureServerCheck.swift) declares `checkServerNow` `async` again
# MUT core-default-async    | IP-inbox-src.server-call-plain | the protocol default (WhooshCoreDefaults.swift) declares `checkServerNow` `async` again
# MUT src-inner-stack       | IP-inbox-src.one-stack        | a NavigationStack( opened in an InboxPhone file (selftest copies the folder)
# MUT src-mac-sentence      | IP-inbox-src.no-mac-sentence  | a phone sentence that names the Mac ("Open Whoosh on your Mac") in an InboxPhone file
# MUT src-tab-name-from-fixture | IP-inbox-src.no-test-engine-reads | a tab's name read as `m.host.fixture?.tabName(id) ?? id` (the raw id off the test engine)
# MUT src-top-glass        | IP-inbox-src.top-as-drawn     | a top key drawn in a glass capsule again (the build before round 13)
# MUT src-double-fade      | IP-inbox-src.one-foot-fade    | this screen's own ground drawn in the normal mode under the frame's foot ground (a double ground)
# MUT two-panes-top-hidden | IP-inbox-1.9-top-in-two-panes | in two panes the list hides its top because a column is up (it holds the mail's keys): no emblems, Select, filter
# MUT upright-title-kept   | IP-inbox-1.9-upright-list-half | the upright split's list half still draws the title line "All inboxes  23 unread" (O4: the tabs alone)
# MUT upright-top-kept     | IP-inbox-1.9-upright-list-half | the upright split's list half still draws the emblems, Select and the filter (drawing O4 gives them no place)
# MUT head-marks-missing   | IP-inbox-1.9-head-marks       | on the closed Duo no emblems end the title line (the top hides with its keys; the 15:48 picture)
# MUT duo-select-count-kept | IP-inbox-1.12-duo-head      | on the closed Duo the heading "3 selected" keeps "31 unread" beside it (not drawn, d.mjs:70)
# MUT head-marks-over-count | IP-inbox-1.9-head-line-clear | on the closed Duo in French the emblems are drawn over "31 non lus" (the owner's photograph, 22:3x)
# MUT duo-select-nil       | IP-inbox-1.12-select-keys     | on the closed Duo the set stays nil while selecting: the column is empty (the Duo helper's red, d.mjs:26)
# MUT duo-select-bar       | IP-inbox-1.12-select-keys     | on the closed Duo the phone's own selection bar is drawn under the column's keys (d.mjs:70: the foot keeps the field)
# MUT duo-cancel-twice     | IP-inbox-1.12-cancel-once     | on the closed Duo the top still draws Cancel beside the column's Cancel (805ce6b38)
# MUT src-select-nil       | IP-inbox-src.select-in-column | InboxPhoneKeys.set returns nil while selecting, column or not
# MUT src-select-done-filled | IP-inbox-src.select-done-as-mail | the column's Done is a filled key (prominent), not the open mail's plain key with the accent check
# MUT src-select-ground-short | IP-inbox-src.select-ground-opaque | the ground sized to the screen only: the safe area pushes it down, the list shows through the bar (007)
# MUT src-select-bar-low   | IP-inbox-src.12-select-bar-place | the selection bar on the safe area, 8 points lower than `.sel5{bottom:42px}` (007)
# MUT src-select-keys-cells | IP-inbox-src.12-select-keys-around | the bar's keys in equal cells, the first one 15 points left of the drawn place (007)
# MUT src-empty-room-short | IP-inbox-src.14-empty-room-to-edge | the empty block's room stops at the safe area: "All done" 17 points high (009)
# MUT src-filter-menu-place | IP-inbox-src.13-filter-menu-place | the filter menu 16 from the right and 4 lower than drawn (008)
# MUT src-chip-gutter      | IP-inbox-src.13-filter-menu-place | the filter chip 16 in, not the drawn 18 (008)
# MUT src-select-fade      | IP-inbox-src.select-ground-opaque | the selection bar's ground is the old 150 tall gradient from clear (faded list text, the owner's fault)
# MUT src-bar-black        | IP-inbox-src.12-bar-first-accent | the bar's Mark done drawn in the second ink, not the accent (merge 20, frame 12)
# MUT src-menu-flat        | IP-inbox-src.13-menu-card     | the filter menu a flat panel with no shadow (merge 20, frame 13)
# MUT src-chip-grey        | IP-inbox-src.13-chip-tint     | the Unread chip a grey capsule, not accent words on the tint (merge 20, frame 13)
# MUT src-banner-two-lines | IP-inbox-src.14-banner-one-line | the offline notice wraps on two plain lines (merge 20, frame 14)
# MUT src-8c-tray          | IP-inbox-src.8c-as-drawn      | a tray sign over "No account yet" (merge 20, frame 8c)
# MUT peek-menu-under-card | IP-inbox-3.11-peek-place     | the menu stands right under the peek card, not at the drawn top 312 (the 14:59 picture, 005)
# MUT src-filter-key-filled | IP-inbox-src.13-filter-key-plain | the filter key turns into a filled blue circle with a filter on (not drawn, 007)
# MUT src-row-sign-in-mark | IP-inbox-src.9-row-emblem-plain | a mail line's emblem keeps the account's sign-in mark (the orange dot of the 14:59 picture, 001)
# MUT empty-at-top         | IP-inbox-4.14-empty-centred   | "All done" sits a short way under the notice, not in the middle of the room (the 14:59 picture, 008)
# MUT src-empty-bare-sign  | IP-inbox-src.14-empty-badge   | the empty block's sign drawn bare, with no tint disc (the 14:59 picture, 008)
# MUT src-select-bar-old   | IP-inbox-src.12-select-bar-shape | the selection bar 52 tall (the foot bar's key), not the drawn 60 (006)
# MUT zero-line-kept       | IP-inbox-4.14-no-zero-line    | the title keeps "0 unread" over a tab with nothing unread (the 14:59 picture, 008)
# MUT src-title-sizes-scale | IP-inbox-src.11-14-drawn-title-sizes | the card's subject back on the phone's 17 semibold, not the drawn 18 bold
# MUT src-duo-select-all-high | IP-inbox-src.12-duo-select-all-on-line | Select all set in a top-aligned box over the title line, not on its baseline
# MUT src-label-sheet-twice | IP-inbox-src.on-top-overlays | the label sheet drawn by the inbox under the open mail too (the opened Duo: drawn twice)
# MUT src-search-gone-under-a-page | IP-inbox-src.search-under-a-page | the search's results taken away under a page pushed over them (unit B2: the plain inbox under a found mail)
# MUT src-more-card-capsule | IP-inbox-src.12-more-card-width | the selection bar's More card sized by the undo capsule's width (270), not a menu's
# MUT empty-room-screen    | IP-inbox-4.14-empty-centred   | the empty block laid against the screen's bottom, not the phone's edge (17 high, the 16:02 picture 009)
# MUT src-filter-sign-big  | IP-inbox-src.9-filter-sign-size | the filter sign set at 20 again: about 20 wide and heavy, drawn about 14 and thin (001)
# MUT src-capsule-own-block | IP-inbox-src.15-capsule-room-frame-rule | the screen draws its own PhoneCapsule again beside the frame's (two capsules)
# MUT src-undo-unregistered | IP-inbox-src.15-capsule-room-frame-rule | the inbox's state not registered as the frame's undo source (no capsule drawn)
# MUT src-swipe-pane-unnoted | IP-inbox-src.15-capsule-room-frame-rule | the swipe's act names no pane (the opened Duo's capsule in the wrong half)
# MUT src-surface-write    | IP-inbox-src.9-no-surface-write | the inbox's screen writes the surface word again (its appear over the open mail on the opened Duo)
# MUT surface-word-stale   | IP-inbox-1.9-surface-word-at-launch | at launch no one wrote the word: the socket reads mac-main under the inbox
# MUT src-pane-block-twice | IP-inbox-src.o1-pane-top     | the pane's shorter title block taken twice (here and in the frame's PhoneTitleLine): the title 3 high
# MUT src-pane-top-phone   | IP-inbox-src.o1-pane-top     | the list pane takes the phone's title top again (the O1 picture: the title 8 high, the tabs 6)
# MUT src-head-line-fixed  | IP-inbox-src.c1-head-line-gives-way | the title line keeps its three emblems whatever the language (no arrangement gives way)
# MUT src-no-reserve       | IP-inbox-src.c1-plus-reserved | the title line keeps no room for "+N": the emblems drop out while the count stays on the line
# MUT src-frame-button-in-part | IP-inbox-src.15-no-own-undo-door | the inbox registers the frame's own button id (two doors for one control)
# MUT src-own-undo-door    | IP-inbox-src.15-no-own-undo-door | the inbox registers its old undo door again (a click runs its global undo, not the shown source's)
# MUT src-menu-sign-big    | IP-inbox-src.11-menu-signs    | the menu's signs drawn at 20 points over a 20 point box (the 14:59 picture, 005: larger and heavier than drawn)
# MUT src-menu-sign-thin  | IP-inbox-src.11-menu-signs    | the menu's signs in the regular weight, thinner than drawn (006 against drawing 11, 21 Nov)
# MUT src-peek-foot-kept  | IP-inbox-src.11-veil          | the long-press menu open, the inbox still hands the frame its foot keys (006: the foot bright over the veil)
# MUT src-rule-always     | IP-inbox-src.11-rule-door     | "Create a rule from this message" drawn with no call behind it (a dead control)
# MUT src-rule-dropped    | IP-inbox-src.11-rule-door     | the rule line never reaches the menu, even with the call registered (drawing 11)
# MUT head-gap-spaced     | IP-inbox-src.9-head-gap       | the head line's fit keeps 28 after the count, not 8 (the second emblem lost)
# MUT peek-foot-kept      | IP-inbox-3.11-veil-over-foot  | the long-press menu open, the frame's foot keys and field still drawn above the veil (006, 21 Nov)
# MUT head-box-missing    | IP-inbox-1.9-head-measure     | the title block carries no `iphone-inbox.head` measure (the mailboxes part cannot compare tops)
# MUT head-marks-cut      | IP-inbox-duo.head-fit         | on the closed Duo the emblems' box runs past the title block's right edge ("+N" cut)
# MUT duo-column-dead     | IP-inbox-duo.column-keys      | on the closed Duo the column's keys are drawn but none does anything
# MUT rule-missing        | IP-inbox-3.11-menu-words      | the long-press menu without "Create a rule from this message" though the AI settings part set its door
# MUT peek-card-short     | IP-inbox-3.11-peek-card-height | the peek card 145 tall: the pressed line read under its foot (local8 pair 006)
# MUT chip-boxed          | IP-inbox-1.13-chip-place      | the filter chip laid in a 44 tall box: 9 under the tabs and the list 12 lower (local8 pair 008)
# MUT capsule-on-holder   | IP-inbox-2.15-capsule-gap     | the capsule set 12 above the closed Duo's holder box, 8 above the drawn foot
# MUT src-reserve-plus-only | IP-inbox-src.c1-plus-reserved | the frame keeps "+N" alone free while the head draws three emblems (local25: over the count)
# MUT src-box-reader     | IP-inbox-src.c1-plus-reserved | the head's fit reads its box from a reader less its safe insets (f45d6dcfd: no marks on the closed Duo)
# MUT src-head-box-any-copy | IP-inbox-src.9-head-box-on-top | every copy of the screen serves `iphone-inbox.head` (local25: x -233, y -327)
# MUT src-empty-title-own | IP-inbox-src.14-empty-title-kit-role | the badge form's title keeps the part's own InboxDrawn.emptyTitle (the file before 22 Nov)
# MUT src-empty-title-22-token | IP-inbox-src.14-empty-title-kit-role | the part defines a 22 bold title token of its own beside the kit's role
# MUT duo-head-room       | IP-inbox-duo.head-one-line    | on the closed Duo 12 of the part's own above the frame's head: the title and the tabs 12 low (local38)
# MUT duo-marks-above-title | IP-inbox-duo.head-one-line  | on the closed Duo the marks' centre 12 above the title's (local38: 15.5)
# MUT src-duo-top-room    | IP-inbox-src.duo-head-frame-numbers | the screen keeps 12 of its own above the closed Duo's head (the file before 22 Nov)
# MUT src-head-phone-font | IP-inbox-src.duo-head-frame-numbers | the marks' copy laid with the phone's 34 title, not the frame's head numbers
# MUT src-reserve-read-before | IP-inbox-src.c1-plus-reserved | the reserve read before the overlay that sets it: it stays 0, the count never moves (local38 Duo, French)
# MUT head-marks-tall     | IP-inbox-1.9-head-marks       | on the closed Duo the emblem group keeps its 44 tap box on the title line: it reaches into the tabs (local43)
# MUT head-plus-dropped   | IP-inbox-duo.head-fit         | in French no group at all where "+N" alone fits (the case before local43 wanted at least one emblem)
# MUT src-head-marks-tall | IP-inbox-src.duo-head-frame-numbers | the title line's group drawn with the top key's 44 box
# MUT head-plus-alone     | IP-inbox-duo.head-fit         | in French "+N" alone beside the count, no emblem, with several accounts (the old middle step)
# MUT src-head-plus-alone | IP-inbox-src.c1-head-line-gives-way | the fit keeps its middle step: "+N" alone beside the count
# MUT upright-row-unlit   | IP-inbox-1.o4-open-row-lit    | upright on the Duo no row is lit under the open mail (the real Duo, 532d06a08)
# MUT src-open-row-two-panes-only | IP-inbox-src.o4-open-row-rule | the open mail's row lit on two panes only (the file before this commit)
# MUT src-stored-inset   | IP-inbox-src.duo-no-stored-inset | a safe inset kept in a stored property (2c29e611e's safeBottom)
# MUT src-inset-kept-by-reader | IP-inbox-src.duo-no-stored-inset | a geometry callback copies the bottom safe inset out of layout
# MUT veil-stops-at-page | IP-inbox-3.11-veil-covers-screen | on the closed Duo the veil ends at the page's edge: a white column beside it (9a7fc0349)
# MUT src-veil-own-scrim  | IP-inbox-src.11-veil-blur     | the veil the part's own scrim, not the frame's one dim: it stops at the page, no blur (9a7fc0349)
# MUT src-head-drops-plus | IP-inbox-src.c1-head-line-gives-way | when "+N" does not fit beside the count, no emblems at all (none beside the title alone)
# MUT src-head-fit-ignores-count | IP-inbox-src.c1-head-line-gives-way | the fit leaves the count out of its width: two emblems over "31 non lus" (local18 Duo, French)
# MUT head-meets-in-de    | IP-inbox-duo.head-fit         | on the closed Duo in German the emblems meet the count (a language other than French, the case reads all 14)
# MUT src-head-no-slack   | IP-inbox-src.c1-plus-reserved | the frame's reserve exactly "+N" and its 8: equal widths round apart and "+N" goes
# MUT src-menu-one-line   | IP-inbox-src.11-menu-wrap     | the menu's words on one line, cut with dots
# MUT src-menu-signs-mac   | IP-inbox-src.11-menu-signs    | Why here? keeps the Mac's "sparkles" (three stars), not the board's one spark
# MUT src-junk-black       | IP-inbox-src.11-red-acts      | Junk drawn in the label ink, not the danger red (merge 20 picture beside frame 11)
# MUT why-noop             | IP-inbox-1.11-why             | the menu's Why here? opens no sheet
# MUT src-tabs-reordered   | IP-inbox-src.tabs-one-list    | the doors' tab list in another order than the header's: index i names two tabs
# MUT tab-empty-ignored    | IP-inbox-4.14-empty-tab-offline | `fixture tab-empty` leaves the tab's mail (no "All done")
# MUT empty-hidden-offline | IP-inbox-4.14-empty-tab-offline | offline, the empty tab draws no "All done" under the notice
# MUT src-add-account-call  | IP-inbox-src.add-account-call | 8c's key no longer calls PhoneRouter.shared.openPart("iphone-add-account")
# MUT mailbox-tabs-kept    | IP-inbox-1.m2-mailbox-head    | unit M2.1, today's app (67dbda2d1): the Sent list draws the inbox's tabs (the owner's phone, 25 Nov 16:39)
# MUT tabs-lost-after-mailbox | IP-inbox-1.m2-mailbox-head | the strip, gone on Sent, stays gone on All inboxes (a fix too wide)
# MUT src-mailbox-tabs-kept | IP-inbox-src.m2-mailbox-no-tabs | InboxPhoneLines.tabStrip answers the inbox's tabs for every list again (InboxPhoneLines.swift:9 of 67dbda2d1)
# MUT src-mailbox-strip-room | IP-inbox-src.m2-mailbox-no-tabs | the screen draws the frame's PhoneHeader again: its 40 tall strip frame stands empty under a mailbox's title
# MUT mailbox-count-kept   | IP-inbox-1.m2-mailbox-head    | unit M2.2, today's app (5af583f00): "23 unread", the inbox's count, beside the Sent list's title
# MUT src-mailbox-count-kept | IP-inbox-src.m2-mailbox-no-count | InboxPhoneLines' line(_:) reads the tab's unread for a mailbox's list again
# MUT mailbox-empty-inbox-words | IP-inbox-1.m2-mailbox-head | unit M2.3, today's app (f689d25c9): the empty Sent list says the inbox's "All done / Nothing waits for your reply."
# MUT src-mailbox-empty-inbox-words | IP-inbox-src.m2-empty-words | InboxPhoneLines.emptyWords gives a list of its own the inbox's line again
# MUT composer-key-dead    | IP-inbox-1.9-list-top-line    | ruling M2.8, the closed Duo: the column's Cancel of the new message does nothing, so the inbox stays covered (as the page's refused Cancel left it, 589d631c1)
# MUT src-several-drops-pinned | IP-inbox-src.several-keeps-pinned | InboxPhoneState.rows narrows the ticked accounts without keeping a pinned row (merge 23 line 51)
# MUT src-press-past-the-switch | IP-inbox-src.line-press-switch | the line's long press attached directly again, past the test copy's switch
# MUT src-scroll-every-screen | IP-inbox-src.scroll-record | the list's scroll reader writes from every inbox drawn, not the screen on top only


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Run:
    def __init__(self, ctl, clock):
        self.ctl, self.clock, self.cases = ctl, clock, []

    def case(self, cid, fn):
        """fn returns (ok, detail); None as ok = not judged."""
        try:
            ok, detail = fn()
        except Exception as e:      # a read that failed: the case is not judged, never green
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def act(self, verb, *args):
        """A click or fixture door; its answer is never the proof (the case reads the effect). False when the app refused it."""
        try:
            (self.ctl.click(args[0]) if verb == "click" else self.ctl.send(verb, *args))
            return True
        except Exception:           # noqa: BLE001 - a refused control: the effect read after it says what happened
            return False

    def wait_for(self, read, ok):
        """Reads until ok(value) holds, up to WAIT_S; returns the last value read (the word follows a tap by 0.1 s or more)."""
        end, got = self.clock.now() + WAIT_S, read()
        while not ok(got) and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def st(self):
        return self.ctl.rows(S + ".state")[0]

    def ids(self):
        return [r["id"] for r in self.ctl.rows(S + ".list")]

    def rows(self):
        return self.ctl.rows(S + ".list")

    def peek(self):
        p = self.ctl.rows(S + ".peek")
        return p[0] if p else None

    def surface(self):
        u = self.ctl.uistate()
        return u.get("overlay") or u.get("surface")


def top_want(fs):
    """The keys the inbox's top draws in the run's arrangement: none while the column draws THE INBOX'S keys (the closed Duo) and none in the
    upright split's list half (O4); else the emblems' way, Select and the filter (screen 9; the opened Duo's list pane, O1)."""
    column = fs.get("mode") == "column" and fs.get("arrangement") != "two-panes"
    return [] if column or fs.get("arrangement") == "upright-split" else TOP_KEYS


def top_where_column_has_none(r):
    """The inbox's top (emblems, Select, filter) is drawn unless the column draws THE INBOX'S keys. In two panes (the opened Duo, drawing O1,
    d.mjs:86 `leftList`: `inboxTop + ttl(...)`) the column holds the mail's keys, so the list pane draws its own top. Red first at 13db543c7:
    the owner's picture of 20 Nov 14:00 showed the opened Duo's list with no emblems, no Select, no filter."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    want = top_want(fs)
    return fs.get("top_keys") == want, "arrangement %r, frame keys %r: top keys %s (wanted %s)" % (fs.get("arrangement"), fs.get("mode"), fs.get("top_keys"), want)


def head_marks(r):
    """The closed Duo, the column holding the inbox's keys (drawing C1, d.mjs `dhead("All inboxes", "23 unread", accs)`; duo.css `.dhead .dr
    {margin-left:auto}`): the emblems with "+N" end the title line, right of "N unread" and above the tabs. Elsewhere the top draws them and the
    title line has none. Red first at ae694ca6b (the 15:48 picture of the real closed Duo: no emblems anywhere)."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    try:
        hm = r.ctl.measure(S + ".head.marks")["frame"]
    except Exception:      # noqa: BLE001 - "nothing to measure": not drawn
        hm = None
    if top_want(fs) != [] or fs.get("arrangement") == "upright-split":
        return hm is None, "the top draws the emblems (arrangement %r): on the title line %r" % (fs.get("arrangement"), hm)
    if hm is None:
        return False, "closed Duo: no emblems on the title line"
    ln = r.ctl.measure("iphone-inbox.line")["frame"]
    tab = r.ctl.measure(S + ".tabs.0")["frame"]
    # The group's own box (since local43 no 44 tap box on the title line: it is no key there; the 44 stood 4 into the tabs)
    right_of_count = float(hm["x"]) >= float(ln["x"]) + float(ln["w"])
    above_tabs = float(hm["y"]) + float(hm["h"]) <= float(tab["y"]) + 2
    failed = [w for w, good in (("emblems start before the count ends", right_of_count), ("emblems' box reaches into the tabs", above_tabs)) if not good]
    return not failed, "closed Duo: failed %s; emblems at %s, the line at %s, the first tab at %s" % (failed or "none", hm, ln, tab)


def _longest_title_language():
    """The catalogue language whose "All inboxes" plus "%lld unread" is the longest (the closed Duo's title line's two words)."""
    cat = json.load(open(os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings"), encoding="utf-8"))["strings"]
    def words(key, code):
        u = cat.get(key, {}).get("localizations", {}).get(code, {}).get("stringUnit", {})
        return u.get("value", key)
    codes = sorted(cat.get("All inboxes", {}).get("localizations", {}))
    return max(codes, key=lambda c: len(words("All inboxes", c)) + len(words("%lld unread", c))) if codes else "en"


LONG_TITLE_LANGUAGE = _longest_title_language()


HEAD_FORMS = {3: 98.7, 2: 74.7, 1: 50.7, 0: 26.7}      # the emblems' widths with k shown, as measured on the local18 Duo (2: 74.7)


def head_fit(box, title, line, forms):
    """The mirror of InboxHeadFit.shown (InboxPhoneOverlays.swift): three, two, one emblems (with "+N"), at least 8 after the count (10 after
    the title); else the same beside the title alone (the count goes under the title); else none. Never "+N" alone."""
    order = [3, 2, 1]      # the lead's ruling, 22 Nov: "+N" alone is no mark group
    beside_count = box - title - ((10 + line) if line > 0 else 0) - 8
    for k in order:
        if forms.get(k, float("inf")) <= beside_count:
            return k
    for k in order:
        if forms.get(k, float("inf")) <= box - title - 8:
            return k
    return None


def _catalogue_languages():
    cat = json.load(open(os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings"), encoding="utf-8"))["strings"]
    return sorted(cat.get("All inboxes", {}).get("localizations", {})) or ["en"]


CATALOGUE_LANGUAGES = _catalogue_languages()      # the 14 of Settings > General (the owner: every language of the catalogue fits)


def head_line_clear(r):
    """The owner's closed Duo in French (22:3x): the title line's emblems were drawn over "31 non lus". On the closed Duo, in French and in
    the catalogue's longest title line (LONG_TITLE_LANGUAGE), the emblems' box never meets the count's (the title stands before the count, so
    it is clear too): fewer emblems, then "+N" alone, then none. Elsewhere the title line carries no emblems. Red first at cdfb66c6a."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    if top_want(fs) != [] or fs.get("arrangement") == "upright-split":
        return not drawn(r, S + ".head.marks"), "the title line carries no emblems in arrangement %r" % fs.get("arrangement")
    seen = []
    for code in ("fr", LONG_TITLE_LANGUAGE):
        r.act("click", "iphone-settings.language.%s" % code)
        try:
            ln = r.ctl.measure("iphone-inbox.line")["frame"]
        except Exception as e:      # noqa: BLE001 - no count drawn
            return False, "%s: the title's count is not drawn: %s" % (code, e)
        try:
            hm = r.ctl.measure(S + ".head.marks")["frame"]
        except Exception:      # noqa: BLE001 - no emblems drawn: nothing can overlap
            hm = None
        meet = hm is not None and float(hm["x"]) < float(ln["x"]) + float(ln["w"]) and float(ln["x"]) < float(hm["x"]) + float(hm["w"]) \
            and float(hm["y"]) < float(ln["y"]) + float(ln["h"]) and float(ln["y"]) < float(hm["y"]) + float(hm["h"])
        seen.append((code, meet, hm and (hm["x"], hm["w"]), (ln["x"], ln["w"])))
    r.act("click", "iphone-settings.language.system")
    return not any(m for _c, m, _h, _l in seen), "closed Duo: (language, emblems meet the count, emblems x/w, count x/w) %s" % seen


def _frame(r, ax):
    try:
        return r.ctl.measure(ax)["frame"]
    except Exception:      # noqa: BLE001 - "nothing to measure": not drawn
        return None


DUO_MARKS_OFF = 4      # the lead, 22 Nov: the marks' centre within 4 of the title's on the closed Duo (drawn: both near 39 to 40)
DUO_TABS_OFF = 2       # the tabs' top within 2 of the kit's place: right under the frame's head block, the head at the page's top


def duo_head_line(r):
    """The closed Duo (drawing D1 at the device's measures, docs/design/boards/iphone-duo-device-r1; `.dhead`): the title, its count and the
    marks on ONE line in the page's 382: the marks' centre within 4 of the title's (the frame's head, `head_title_*`); the head at the page's
    top (`content_y`, no room of this part's own above it) and the tabs right under the head block, each within 2. Red first on the local38
    Duo: the title 15.5 under the marks, the tabs and every line 12 lower than drawn. Elsewhere the title line carries no marks."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    if not column_run(fs):
        return _frame(r, S + ".head.marks") is None, "not the closed Duo (mode %r): no marks on the title line" % fs.get("mode")
    hm, tab = _frame(r, S + ".head.marks"), _frame(r, S + ".tabs.0")
    if hm is None or tab is None or "head_title_y" not in fs:
        return False, "marks %s, tabs %s, frame head %s" % (hm, tab, {k: fs.get(k) for k in ("head_y", "head_h", "head_title_y", "head_title_h")})
    title_c = float(fs["head_title_y"]) + float(fs["head_title_h"]) / 2
    marks_c = float(hm["y"]) + float(hm["h"]) / 2
    head_bottom = float(fs["head_y"]) + float(fs["head_h"])
    room = float(fs["head_y"]) - float(fs.get("content_y", fs["head_y"]))
    ok = abs(marks_c - title_c) <= DUO_MARKS_OFF and abs(float(tab["y"]) - head_bottom) <= DUO_TABS_OFF and abs(room) <= DUO_TABS_OFF
    return ok, "page %s wide: marks centre %.1f, title centre %.1f; head %.1f under the page's top; tabs top %.1f, head bottom %.1f" % (
        fs.get("content_w"), marks_c, title_c, room, float(tab["y"]), head_bottom)


def head_measure(r):
    """The title block's measure `iphone-inbox.head` (asked 21 Nov: the mailboxes part compares its title's top with the inbox's on the closed
    Duo): drawn wherever the title line is, its top at or above the count's, the count inside it. The upright split's list half has neither."""
    hd, ln = _frame(r, S + ".head"), _frame(r, "iphone-inbox.line")
    if ln is None:
        return hd is None, "no title line drawn; head box %s" % hd
    if hd is None:
        return False, "the title line is drawn (%s) but no `iphone-inbox.head` box" % ln
    ok = float(hd["h"]) > 0 and float(hd["y"]) <= float(ln["y"]) < float(hd["y"]) + float(hd["h"])
    return ok, "head box %s, count %s" % (hd, ln)


def duo_head_fit(r):
    """The closed Duo, in every language of the catalogue (drawing C1; lead 21 Nov; red first on the local18 Duo in French): the emblems and "+N" end the title line, never cut (inside the title
    block, every shown emblem inside their box) and never over the title or its count. Elsewhere the title line carries no emblems."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    if not column_run(fs):
        return _frame(r, S + ".head.marks") is None, "not the closed Duo (mode %r, arrangement %r): no emblems on the title line" % (
            fs.get("mode"), fs.get("arrangement"))
    seen, ok = [], True
    for code in CATALOGUE_LANGUAGES:
        r.act("click", "iphone-settings.language.%s" % code)
        hm, ln, hd = _frame(r, S + ".head.marks"), _frame(r, "iphone-inbox.line"), _frame(r, S + ".head")
        if hm is None or ln is None or hd is None:
            seen.append((code, "emblems %s, count %s, head %s" % (hm, ln, hd)))
            ok = False
            continue
        marks = [m for m in (_frame(r, S + ".top.mark.%d" % i) for i in range(3)) if m is not None]
        inside = all(float(hm["x"]) <= float(m["x"]) and float(m["x"]) + float(m["w"]) <= float(hm["x"]) + float(hm["w"]) + 0.5 for m in marks)
        clear = float(hm["x"]) >= float(ln["x"]) + float(ln["w"])
        uncut = float(hm["x"]) + float(hm["w"]) <= float(hd["x"]) + float(hd["w"]) + 0.5
        # The lead's ruling of 22 Nov: "+N" alone is no mark group. With several accounts at least one emblem is drawn; when none fits after
        # the count, the count goes under the title (local43: es, fi, pl; and since the ruling de, fr, it, pt).
        several = int(r.st().get("accounts", 0)) > 1
        failed = [w for w, good in (("over the count", clear), ("past the block", uncut), ("an emblem outside its group", inside),
                                    ('"+N" alone, no emblem (several accounts)', len(marks) >= 1 or not several)) if not good]
        ok = ok and not failed
        seen.append((code, "failed %s; %d emblem(s), clear of the count %r, inside the block %r, emblems inside their box %r; marks x/w %.1f/%.1f, count x/w %.1f/%.1f" % (
            failed or "none", len(marks), clear, uncut, inside, float(hm["x"]), float(hm["w"]), float(ln["x"]), float(ln["w"]))))
    r.act("click", "iphone-settings.language.system")
    return ok, "closed Duo: %s" % seen


def duo_column_keys(r):
    """The closed Duo: every column key of the inbox's (Mailboxes, Filter, Select, Compose; d.mjs C1) pressed once, each with its outcome:
    Mailboxes opens and All inboxes comes back; the filter's menu opens and Show only unread filters; Select starts select mode and the
    column's Cancel ends it; Compose opens the composer and Cancel comes back. Elsewhere no column holds the inbox's keys."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    want = [S + ".key.way-out", S + ".key.tools.0", S + ".key.tools.1", S + ".key.field-key"]
    if not column_run(fs):
        return not any(k in (fs.get("keys") or []) for k in want[:3] if fs.get("mode") == "column"), \
            "not the closed Duo (mode %r, arrangement %r): no column of the inbox's keys" % (fs.get("mode"), fs.get("arrangement"))
    out = {}
    r.act("click", want[0])
    out["mailboxes"] = r.wait_for(r.surface, lambda v: v == "iphone-mailboxes") == "iphone-mailboxes"
    r.act("click", "iphone-mailboxes.all")
    r.wait_for(r.surface, lambda v: v == S)
    r.act("click", want[1])
    menu = r.wait_for(r.st, lambda v: v["filter_menu"] != [])["filter_menu"] != []
    r.act("click", (S + ".filter.unread") if menu else (want[1] + ".unread"))      # the inbox's menu, or the frame's own menu of that key
    out["filter"] = r.wait_for(r.st, lambda v: v["filter"] == "unread")["filter"] == "unread"
    r.act("click", S + ".filter.chip")
    r.wait_for(r.st, lambda v: v["filter"] == "")
    r.act("click", want[2])
    out["select"] = r.wait_for(r.st, lambda v: v["selecting"])["selecting"] is True
    r.act("click", want[0])      # in select mode the column's first key is Cancel
    out["cancel"] = r.wait_for(r.st, lambda v: not v["selecting"])["selecting"] is False
    r.act("click", want[3])
    out["compose"] = r.wait_for(r.surface, lambda v: v == "iphone-composer") == "iphone-composer"
    leave_composer(r)
    r.wait_for(r.surface, lambda v: v == S)
    keys_ok = fs.get("keys") == want
    return keys_ok and all(out.values()), "column %s (wanted %s); outcomes %s" % (fs.get("keys"), want, out)


def open_row_lit(r):
    """A mail open BESIDE the list (the opened Duo's two panes, O1; turned upright, O4 `#O4 .dp`): exactly one row is lit (`current` of rows
    iphone-inbox.list), and it is the open mail's. The phone and the closed Duo cover the list with the mail: no row lit. Red first on the
    real Duo upright (532d06a08): the rule held for two panes only. NOT JUDGED where a mail beside the list is not open in this run."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    rows = r.rows()
    lit = [x["id"] for x in rows if x.get("current")]
    if fs.get("arrangement") not in ("two-panes", "upright-split"):
        return not lit, "arrangement %r: the mail covers the list; rows lit %s" % (fs.get("arrangement"), lit)
    if "current" not in (rows[0] if rows else {}):
        return None, "the list's rows serve no `current` (an older build)"
    return len(lit) == 1, "arrangement %r: rows lit %s (wanted exactly the open mail's)" % (fs.get("arrangement"), lit)


def upright_list_half(r):
    """The upright split (the opened Duo turned upright, drawing O4, d.mjs:95 `O.up`, RIG_SPACE=669x951): the list half is the tabs and the
    mail lines only, so the inbox's top draws no emblems, no Select, no filter (the drawing gives them no place; its upper half's top is the
    mail's: up, down, 1 of 23, Done, Snooze, Label, More). Other arrangements: the top keys as `IP-inbox-1.9-top-in-two-panes` reads them.
    Red first at 7ac41c455 (the whole screen with its top in the lower half)."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    if fs.get("arrangement") != "upright-split":
        return fs.get("top_keys") is not None, "arrangement %r: not the upright split; top keys %s" % (fs.get("arrangement"), fs.get("top_keys"))
    try:
        r.ctl.measure("iphone-inbox.line")
        title = True
    except Exception:      # noqa: BLE001 - "nothing to measure": no title line drawn, as wanted
        title = False
    return fs.get("top_keys") == [] and not title, "upright split: top keys %s, title line drawn %r (wanted none: the half is tabs and mails)" % (
        fs.get("top_keys"), title)


def surface_word(r, when):
    """The surface word the socket reads is `iphone-inbox` while the inbox is the stack's top. Its one writer is the router (PhoneRouter.settle,
    root/frame 791855041); the inbox's own appear no longer writes it (it overwrote the open mail's word on the opened Duo)."""
    u = r.ctl.uistate()
    return u.get("surface") == S and not u.get("overlay"), "%s: surface %r, overlay %r" % (when, u.get("surface"), u.get("overlay"))


def screen9(r):
    s = r.wait_for(r.st, lambda v: v.get("rows", 0) > 0)
    r.case("IP-inbox-1.9-surface-word-at-launch", lambda: surface_word(r, "at launch"))
    tabs = r.ctl.rows(S + ".tabs")
    r.case("IP-inbox-1.9-tabs-under-title", lambda: (len(tabs) > 1 and s["title"] != "" and s["line"].endswith("unread") and any(t["on"] for t in tabs),
                                                     "title=%r line=%r tabs=%d" % (s["title"], s["line"], len(tabs))))
    fs0 = r.ctl.rows("iphone-frame.state")[0]
    top = fs0.get("top_keys")
    r.case("IP-inbox-1.9-top-keys", lambda: (top == top_want(fs0), "top keys %s (wanted %s in arrangement %r)" % (top, top_want(fs0), fs0.get("arrangement"))))
    r.case("IP-inbox-1.9-top-in-two-panes", lambda: top_where_column_has_none(r))
    r.case("IP-inbox-1.9-upright-list-half", lambda: upright_list_half(r))
    r.case("IP-inbox-1.o4-open-row-lit", lambda: open_row_lit(r))
    r.case("IP-inbox-1.9-head-marks", lambda: head_marks(r))
    # PR4 (the lead, 30 Nov; the old account-mark-label-per-row): each mail line's emblem names its own account (InboxPhoneProbe.swift:46 `mark_label`)
    marks = [(x["account"], x.get("mark_label")) for x in r.ctl.rows(S + ".list")]
    r.case("IP-inbox-1.9-row-mark-names", lambda: (bool(marks) and all(lab == ACCOUNT[a]["name"] for a, lab in marks),
                                                   "each line's account and emblem name %s" % marks[:4]))
    r.case("IP-inbox-1.9-head-line-clear", lambda: head_line_clear(r))
    r.case("IP-inbox-1.9-head-measure", lambda: head_measure(r))
    r.case("IP-inbox-duo.head-one-line", lambda: duo_head_line(r))
    r.case("IP-inbox-duo.head-fit", lambda: duo_head_fit(r))
    r.case("IP-inbox-duo.column-keys", lambda: duo_column_keys(r))
    # No board draws a sign-in line under the inbox's title (lead, 20 Nov): the account's state is drawn on the accounts list (drawing 17, "Needs
    # sign-in") and by its emblem's dashed ring. The sample holds a failing account (acc-18), so the line would show here. Red first at 6e11995b3.
    def no_signin():
        try:
            f = r.ctl.measure("iphone-inbox.signin")["frame"]
            return False, "a sign-in line is drawn at %s" % f
        except Exception:      # noqa: BLE001 - "nothing to measure": no such line, as wanted
            return True, "no sign-in line under the title"
    r.case("IP-inbox-1.9-no-signin-line", no_signin)
    # Drawing 9 (index.html `.list{border-top:1px solid var(--line)}`): a hairline across the whole width under the tabs, the list's top; the
    # first mail line under it. Red first at aea8bf074 (only the chosen tab's line under the tabs, the owner's picture of 20 Nov).
    def list_line():
        try:
            f = r.ctl.measure(S + ".list.line")["frame"]
        except Exception as e:      # noqa: BLE001 - "nothing to measure": no line drawn
            return False, "no hairline at the list's top: %s" % e
        # The phone's `measure` reads published frames only (`.whooshAx`, FrameProbe); a mail line carries an accessibility id only, which the
        # phone does not walk (the 15:3x run: "0 accessibility elements walked"). So the line is read against the tabs (each tab is published)
        # and the frame's width: across the width, under the tabs.
        tab = r.ctl.measure(S + ".tabs.0")["frame"]
        w = float(r.ctl.rows("iphone-frame.state")[0].get("space_w") or 0)
        if not w:
            return None, "the frame serves no space width"
        ok = float(f["h"]) > 0 and float(f["w"]) >= 0.95 * w and float(f["y"]) >= float(tab["y"]) + float(tab["h"]) - 2
        return ok, "list top line %s, first tab %s, space %.0f wide" % (f, tab, w)
    r.case("IP-inbox-1.9-list-top-line", list_line)
    # red at 651f35a1d: the title read 'All Inboxes' (the Mac and the open mail read 'All inboxes')
    r.case("IP-inbox-1.9-title-word", lambda: (s["title"] == TITLE, "title %r (wanted the Mac's %r)" % (s["title"], TITLE)))
    names = [t["title"] for t in tabs]

    def tab_names():
        low = [n for n in names if n[:1].islower()]
        try:
            mac = [t["title"] for t in r.ctl.rows("mac-main.splits")]   # the Mac's tab strip, the same source (PinnedTabs) when the phone serves it
        except Exception:      # noqa: BLE001 - a build that serves no Mac strip: the lower-case rule alone judges
            mac = None
        same = mac is None or mac == names
        return not low and same, "tabs %s; lower case %s; the Mac's %s" % (names, low, mac)
    # red at 651f35a1d: the strip read 'Primary 31 | all 228 | Needs Reply 30' (the fixture's raw tab name, not the catalogue's)
    r.case("IP-inbox-1.9-tab-names", tab_names)
    r.case("IP-inbox-1.9-rows", lambda: (r.ids() == [m["id"] for m in PRIMARY], "rows %s" % r.ids()[:4]))

    def marks_apart():
        # brand.css `.accs{gap:5px}`, `.accs .emw{margin:0}`: three separate emblems (merge 21 picture: pressed together in one pill)
        if column_run(r.ctl.rows("iphone-frame.state")[0]):
            # the closed Duo: the title line shows as many as fit (IP-inbox-duo.head-fit); the ones shown stand apart
            f = [m for m in (_frame(r, "%s.top.mark.%d" % (S, i)) for i in range(3)) if m is not None]
            gaps = [float(f[i + 1]["x"]) - (float(f[i]["x"]) + float(f[i]["w"])) for i in range(len(f) - 1)]
            return len(f) >= 1 and all(g > 0 for g in gaps), "closed Duo: %d emblem(s) on the title line, gaps %s" % (len(f), [round(g, 1) for g in gaps])
        try:
            f = [r.ctl.measure("%s.top.mark.%d" % (S, i))["frame"] for i in range(3)]
        except Exception as e:      # noqa: BLE001 - fewer than three emblems drawn
            return False, "three emblems not drawn: %s" % e
        gaps = [float(f[i + 1]["x"]) - (float(f[i]["x"]) + float(f[i]["w"])) for i in range(2)]
        return all(g > 0 for g in gaps), "gaps between the emblems %s" % [round(g, 1) for g in gaps]
    r.case("IP-inbox-1.9-marks-apart", marks_apart)


def screen11(r):
    first = r.ids()[0]
    before = r.ctl.rows("iphone-frame.state")[0]
    r.act("click", ROW(0) + ".press")
    p = r.wait_for(r.peek, lambda v: v is not None)
    r.case("IP-inbox-3.11-peek-up", lambda: (p is not None and p["id"] == first, "peek %s (wanted %s)" % (p and p["id"], first)))

    def menu_width():
        # g1.mjs screen 11: cm(..., "left:14px;top:312px;width:262px") (merge 21 picture: narrower than drawn)
        w = float(r.ctl.measure(S + ".peek.menu")["frame"]["w"])
        return abs(w - MENU_PEEK_W) <= 1, "menu %.0f wide (drawn %d)" % (w, MENU_PEEK_W)
    r.case("IP-inbox-3.11-menu-width", menu_width)

    def peek_place():
        # g1.mjs screen 11: `.peek` at top 96 and `cm(..., "left:14px;top:312px")`: the menu 216 under the card's top, both 14 from the left.
        # Red first at 869549278 (the menu right under the card, 48 higher than drawn; the 14:59 picture, 005).
        c = r.ctl.measure(S + ".peek.card")["frame"]
        mn = r.ctl.measure(S + ".peek.menu")["frame"]
        gap = float(mn["y"]) - float(c["y"])
        ok = abs(gap - PEEK_MENU_BELOW) <= 2 and abs(float(c["x"]) - PEEK_SIDE) <= 2 and abs(float(mn["x"]) - PEEK_SIDE) <= 2
        return ok, "card at %s, menu at %s: menu %.0f under the card's top (drawn %d), sides %.0f and %.0f (drawn %d)" % (
            (c["x"], c["y"]), (mn["x"], mn["y"]), gap, PEEK_MENU_BELOW, float(c["x"]), float(mn["x"]), PEEK_SIDE)
    r.case("IP-inbox-3.11-peek-place", peek_place)

    def peek_card_covers():
        # g1.mjs screen 11: the card 180 tall (96 to 276), over the pressed line. Red first on local8 (pair 006: the card 35 shorter, the
        # pressed line's subject and snippet read under its foot).
        c = r.ctl.measure(S + ".peek.card")["frame"]
        return float(c["h"]) >= PEEK_CARD_H - 1, "card %.0f tall (drawn %d)" % (float(c["h"]), PEEK_CARD_H)
    r.case("IP-inbox-3.11-peek-card-height", peek_card_covers)

    def veil_over_foot():
        # drawing 11 (006, 21 Nov): the menu dims the WHOLE screen. With it open the frame draws no foot keys and no field (mode "none"),
        # so nothing stands bright above the veil and nothing can be pressed through it; before it opened, the foot was there.
        fs = r.ctl.rows("iphone-frame.state")[0]
        ok = before.get("mode") != "none" and fs.get("mode") == "none" and not fs.get("keys") and not fs.get("field")
        return ok, "foot before %r, with the menu open: mode %r keys %s field %r" % (before.get("mode"), fs.get("mode"), fs.get("keys"), fs.get("field"))
    r.case("IP-inbox-3.11-veil-over-foot", veil_over_foot)

    def veil_covers_screen():
        # kit.css `.dimmer{inset:0}` (screen 11): the frame's one dim (PhoneFrameDim, root/frame fd31982b2) is on while the menu is up and its
        # laid box is the whole screen, the closed Duo's column included (466 x 678 there). Read from the frame's served `dim_on` and `dim_box`,
        # what is DRAWN, never the veil's own layout box (that could pass while the drawing was clipped). Red first on 9a7fc0349.
        fs = r.ctl.rows("iphone-frame.state")[0]
        if "dim_on" not in fs or "screen_w" not in fs:
            return None, "the frame serves no dim (dim_on, dim_box) or no screen box (an older frame)"
        box = [float(x) for x in (fs.get("dim_box") or [0, 0, 0, 0])]
        screen = [float(fs["screen_" + k]) for k in "xywh"]
        ok = fs.get("dim_on") is True and max(abs(a - b) for a, b in zip(box, screen)) <= 1
        return ok, "dim_on %r, dim_box %s, screen %s, dim_hole %s" % (fs.get("dim_on"), [round(x, 1) for x in box], screen, fs.get("dim_hole"))
    r.case("IP-inbox-3.11-veil-covers-screen", veil_covers_screen)
    words = set(p["words"]) if p else set()
    ids = [ROW(0) + ".menu." + a for a in MENU_IDS]
    pin = {PIN_WORD(r.rows()[0]["pinned"]), READ_WORD(r.rows()[0]["unread"])}
    r.case("IP-inbox-3.11-menu-words", lambda: (MENU_MUST | pin <= words and p["items"] == ids, "words %s (wanted %s) ids %s" % (sorted(words), sorted(MENU_MUST | pin), p and p["items"])))
    r.act("click", S + ".peek.close")
    closed = r.wait_for(r.peek, lambda v: v is None)
    r.case("IP-inbox-1.11-close", lambda: (closed is None, "peek closed" if closed is None else "peek still up"))

    def via_menu(i, act):
        r.act("click", ROW(i) + ".press")
        r.wait_for(r.peek, lambda v: v is not None)
        r.act("click", "%s.menu.%s" % (ROW(i), act))
    target = r.rows()[0]
    pinned_of = lambda: next((x["pinned"] for x in r.rows() if x["id"] == target["id"]), None)   # by id: a pin moves the row (pinned rows lead)
    via_menu(0, "pin")
    got = r.wait_for(pinned_of, lambda v: v == (not target["pinned"]))
    r.case("IP-inbox-1.11-pin", lambda: (got == (not target["pinned"]), "%s pinned %r (was %r)" % (target["id"], got, target["pinned"])))
    via_menu(r.ids().index(target["id"]), "pin")          # back as it was
    r.wait_for(pinned_of, lambda v: v == target["pinned"])
    k = r.ids().index(target["id"])
    via_menu(k, "read")
    got = r.wait_for(lambda: next(x["unread"] for x in r.rows() if x["id"] == target["id"]), lambda v: v == (not target["unread"]))
    r.case("IP-inbox-1.11-read", lambda: (got == (not target["unread"]), "unread %r (was %r)" % (got, target["unread"])))
    via_menu(r.ids().index(target["id"]), "read")
    snz = [x["id"] for x in r.rows() if x["account"] != REFUSED][1]
    via_menu(r.ids().index(snz), "snooze")
    r.act("click", "iphone-swipe-row.snooze.tomorrow")
    gone = r.wait_for(lambda: snz in r.ids(), lambda v: not v)
    r.case("IP-inbox-1.11-snooze", lambda: (gone is False, "snoozed row %s still listed" % snz if gone else "left"))
    r.act("click", UNDO_BUTTON)
    r.wait_for(lambda: snz in r.ids(), lambda v: v)


SELECT_COLUMN = [S + ".key.way-out", S + ".key.act", S + ".key.tools.0", S + ".key.tools.1", S + ".key.bar"]   # Duo d.mjs:26, the gap is the frame's
SELECT_SLOTS = ["way-out", "act", "tools", "tools", "bar"]

# The closed Duo (the frame draws THE INBOX'S keys in the system's column, mode "column", not two panes): the phone's own controls below are
# not drawn there; their acts are the column's keys (InboxPhoneKeys). A case presses what the run DRAWS: press() follows the column's id.
COLUMN_KEY = {S + ".back": S + ".key.way-out", S + ".filter": S + ".key.tools.0", S + ".select": S + ".key.tools.1",
              S + ".select.cancel": S + ".key.way-out", S + ".selection.archive": S + ".key.act", S + ".selection.snooze": S + ".key.tools.0",
              S + ".selection.label": S + ".key.tools.1", S + ".selection.more": S + ".key.bar"}


def column_run(fs):
    return fs.get("mode") == "column" and fs.get("arrangement") != "two-panes"


def press(r, ax):
    """Presses the phone control `ax`, or on the closed Duo the column key that carries its act (Unread: More, then its Read item)."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    if column_run(fs) and ax == S + ".selection.read":
        r.act("click", S + ".key.bar")
        return r.act("click", S + ".key.bar.read")
    return r.act("click", COLUMN_KEY[ax] if column_run(fs) and ax in COLUMN_KEY else ax)


def leave_composer(r):
    """Leaves the new message as a person does on this arrangement (ruling M2.8): where the frame's column holds the new message's keys (a
    Duo since unit D4: the page's own Cancel is refused there, ComposerPhoneFeature.swift:90), the column's Cancel; else the page's Cancel.
    Red first on the stand-in of 589d631c1: the page's Cancel pressed on the closed Duo left the new message up, and 22 cases after it red."""
    r.act("click", composer_doors.door_when_ready(r.ctl, "cancel", WAIT_S, r.clock.now, r.clock.sleep))   # unit CD1: the one shared function


def select_keys(r):
    """Select mode, judged in the arrangement the run has (`mode` of rows iphone-frame.state). The closed Duo (the frame draws the column): the
    selection's keys in the column (Cancel, Done, Snooze, Label, the gap, More; d.mjs:26), the foot keeps the search field (d.mjs:70), and the
    phone's own selection bar is NOT drawn. A plain phone: the frame draws no keys and this screen's own bar is drawn. Red first at da16e42ea on the
    closed Duo: the column was empty (InboxPhoneKeys.set returned nil while selecting)."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    try:
        r.ctl.measure(S + ".selection.archive")
        bar = True
    except Exception:      # noqa: BLE001 - "nothing to measure": the bar is not drawn
        bar = False
    if fs.get("mode") == "column":
        ok = fs.get("keys") == SELECT_COLUMN and fs.get("slots") == SELECT_SLOTS and fs.get("field_word") == "Search or type a command" and not bar
        return ok, "closed Duo: column %s %s, field %r, own bar drawn %r" % (fs.get("keys"), fs.get("slots"), fs.get("field_word"), bar)
    if fs.get("edge"):
        return False, "the frame draws a side column (edge %r) but serves no keys in it (mode %r): the column is empty" % (fs.get("edge"), fs.get("mode"))
    return fs.get("mode") == "none" and bar, "phone: frame keys %r, own bar drawn %r" % (fs.get("mode"), bar)


def drawn(r, ax):
    try:
        f = r.ctl.measure(ax)["frame"]
        return float(f["w"]) > 0 and float(f["h"]) > 0
    except Exception:      # noqa: BLE001 - "nothing to measure": not drawn
        return False


def duo_select_head(r):
    """Select mode's heading. The closed Duo (d.mjs:70 `dhead("3 selected", "", Select all)`): the count is the heading and no second count
    stands beside it (the title's line draws nothing). A plain phone (drawing 12: `ttl("All inboxes", "23 unread")`): the line keeps its count.
    Red first at 5cb8d8eb3 on the closed Duo ("3 selected  31 unread"; the picture iphone-inbox-select-three of the real device)."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    try:
        ln = r.ctl.measure("iphone-inbox.line")["frame"]
        line = float(ln["w"]) > 1
    except Exception:      # noqa: BLE001 - "nothing to measure": no line drawn
        line = False
    column = fs.get("mode") == "column" and fs.get("arrangement") != "two-panes"
    if column:
        return not line and drawn(r, S + ".select.all"), "closed Duo: a count beside the heading %r, Select all drawn %r" % (line, drawn(r, S + ".select.all"))
    return line, "phone: the title's line drawn %r" % line


def cancel_once(r):
    """Select mode: Cancel is drawn ONCE, and Select all is drawn. On the closed Duo it is the column's way-out key (d.mjs:26) and the top draws
    none (d.mjs:70: the heading "3 selected" with Select all at its right); on a plain phone it is the top's. Red first at 805ce6b38 on the
    closed Duo: Cancel stood in the column AND at the top."""
    fs = r.ctl.rows("iphone-frame.state")[0]
    in_column = fs.get("mode") == "column" and S + ".key.way-out" in (fs.get("keys") or [])
    top = drawn(r, S + ".select.cancel")
    count = int(in_column) + int(top)
    return count == 1 and drawn(r, S + ".select.all"), "Cancel drawn %d time(s): column %r, top %r; Select all drawn %r" % (
        count, in_column, top, drawn(r, S + ".select.all"))


def screen12(r):
    press(r, S + ".select")
    for i in (1, 2, 3):
        r.act("click", ROW(i) + ".tick")
    s = r.wait_for(r.st, lambda v: v["selected_words"] == "3 selected")
    r.case("IP-inbox-1.12-three-selected", lambda: (s["selecting"] and s["selected_words"] == "3 selected", "selecting=%r words=%r" % (s["selecting"], s["selected_words"])))
    r.case("IP-inbox-1.12-select-keys", lambda: select_keys(r))
    r.case("IP-inbox-1.12-cancel-once", lambda: cancel_once(r))
    r.case("IP-inbox-1.12-duo-head", lambda: duo_select_head(r))
    r.act("click", S + ".select.all")
    s = r.wait_for(r.st, lambda v: v["selected_count"] == v["rows"])
    r.case("IP-inbox-1.12-select-all", lambda: (s["selected_count"] == s["rows"] > 3, "%d of %d ticked" % (s["selected_count"], s["rows"])))
    press(r, S + ".select.cancel")
    s = r.wait_for(r.st, lambda v: not v["selecting"])
    r.case("IP-inbox-1.12-cancel", lambda: (not s["selecting"] and s["selected_count"] == 0, "selecting=%r" % s["selecting"]))
    # the bar's other acts, each once on row 0
    def one(act):
        press(r, S + ".select")
        r.act("click", ROW(0) + ".tick")
        r.wait_for(r.st, lambda v: v["selected_count"] == 1)
        press(r, S + ".selection." + act)
    target = r.rows()[0]
    one("read")
    got = r.wait_for(lambda: next(x["unread"] for x in r.rows() if x["id"] == target["id"]), lambda v: v != target["unread"])
    r.case("IP-inbox-1.12-read", lambda: (got != target["unread"], "unread %r (was %r)" % (got, target["unread"])))
    one("read")                 # back as it was
    r.wait_for(lambda: next(x["unread"] for x in r.rows() if x["id"] == target["id"]), lambda v: v == target["unread"])
    unpinned = next(x for x in r.rows() if not x["pinned"] and x["account"] != REFUSED)
    press(r, S + ".select")
    r.act("click", ROW(r.ids().index(unpinned["id"])) + ".tick")
    press(r, S + ".selection.more")
    s = r.wait_for(r.st, lambda v: v["selection_more"] != [])
    r.case("IP-inbox-1.12-more", lambda: (s["selection_more"] == ["Pin"], "More lists %s" % s["selection_more"]))
    r.act("click", S + ".selection.more.pin")
    got = r.wait_for(lambda: next(x["pinned"] for x in r.rows() if x["id"] == unpinned["id"]), lambda v: v)
    r.case("IP-inbox-1.12-more-pin", lambda: (got is True, "pinned %r" % got))
    via = r.ids().index(unpinned["id"])
    r.act("click", ROW(via) + ".press")
    r.wait_for(r.peek, lambda v: v is not None)
    r.act("click", "%s.menu.pin" % ROW(via))     # unpin through the menu: the row is back as it was
    r.wait_for(lambda: next(x["pinned"] for x in r.rows() if x["id"] == unpinned["id"]), lambda v: not v)
    snz = [x["id"] for x in r.rows() if x["account"] != REFUSED][0]
    press(r, S + ".select")
    r.act("click", ROW(r.ids().index(snz)) + ".tick")
    press(r, S + ".selection.snooze")
    gone = r.wait_for(lambda: snz in r.ids(), lambda v: not v)
    r.case("IP-inbox-1.12-snooze", lambda: (gone is False, "row %s still listed" % snz if gone else "left"))
    r.act("click", UNDO_BUTTON)
    r.wait_for(lambda: snz in r.ids(), lambda v: v)


def ticked_done(r):
    before = r.ids()
    ok_rows = [i for i, x in enumerate(r.rows()) if x["account"] != REFUSED]
    pick = ok_rows[1:4]
    ticked = [before[i] for i in pick]
    press(r, S + ".select")
    for i in pick:
        r.act("click", ROW(i) + ".tick")
    r.wait_for(r.st, lambda v: v["selected_count"] == 3)
    press(r, S + ".selection.archive")
    after = r.wait_for(r.ids, lambda v: not any(t in v for t in ticked))
    r.case("IP-inbox-2.ticked-gone", lambda: (after == [x for x in before if x not in ticked], "ticked %s; after %s" % (ticked, after[:6])))
    undo = r.wait_for(lambda: r.ctl.rows(S + ".undo"), lambda v: v != [])
    r.case("IP-inbox-2.15-capsule", lambda: (undo != [] and undo[0]["verb"] == "Marked done", "capsule %s" % undo))

    def facts():
        """The capsule's own facts as the frame serves them now (rows iphone-frame.undo, PhoneCapsuleTrace): drawn, the ms since it came, since
        its state went up, and the ms left of its window."""
        try:
            row = (r.ctl.rows("iphone-frame.undo") or [{}])[0]
        except Exception as e:      # noqa: BLE001 - a build or a stand-in that serves no such row
            return {"not served": str(e)[:80]}
        return {k: row.get(k, "not served") for k in ("capsule_drawn", "capsule_arrived", "capsule_came_ms", "capsule_state_up_ms", "capsule_left_ms")}

    # the lead, grant 71 (fa130d483, load 260 to 312): the drawn case measured one call after the state went up, before the capsule's first
    # frame. Wait for it inside its OWN window: the bound is the window left as served, never a number of seconds typed here. The capsule
    # comes at opacity 0 and is let in when the page has settled (PhoneCapsule `arrived`): the walk finds it only then, so both are waited for
    start = facts()
    left = start.get("capsule_left_ms")
    if isinstance(left, (int, float)) and left > 0:
        end = r.clock.now() + left / 1000.0
        seen = start
        while not (seen.get("capsule_drawn") is True and seen.get("capsule_arrived") is True) and r.clock.now() < end:
            r.clock.sleep(STEP_S)
            seen = facts()

    def drawn():
        try:
            f = r.ctl.measure("iphone-frame.undo")["frame"]     # the capsule's own drawn frame (PhoneCapsule `.whooshAx("iphone-frame.undo")`), read inside its window
        except Exception as e:      # noqa: BLE001 - the socket answers "nothing to measure" when no such control is drawn: the capsule is absent
            return False, "no drawn capsule while its state is up: %s; the capsule's facts now %s (at the state's read %s)" % (e, facts(), start)
        ok = float(f["w"]) > 0 and float(f["h"]) > 0 and float(f["y"]) > 0
        return ok, "capsule frame %s%s" % (f, "" if ok else "; the capsule's facts now %s (at the state's read %s)" % (facts(), start))
    r.case("IP-inbox-2.15-capsule-drawn", drawn)

    def above_foot():
        f = r.ctl.measure("iphone-frame.undo")["frame"]
        fs = r.ctl.rows("iphone-frame.state")[0]
        if not fs.get("foot_h"):
            return None, "the frame serves no foot box (foot_y, foot_h)"
        # the foot BAR's own box (`foot_y`), never the 150 tall fade under it (`ground_y`): drawing 15 sets the capsule INSIDE the fade, 12
        # above the bar (round 21); merge 23 read 'capsule bottom 768, foot top 690' against the fade's top, a stale read of this case
        bottom, foot = float(f["y"]) + float(f["h"]), float(fs.get("foot_top_y") or fs["foot_y"])
        return bottom <= foot, "capsule bottom %.0f, foot bar top %.0f" % (bottom, foot)
    # red at 651f35a1d: the capsule was drawn at y 796 to 840, under the foot bar (the picture read no "Marked done")
    r.case("IP-inbox-2.15-capsule-above-foot", above_foot)

    def gap_to_bar():
        # Drawing 15: the capsule floats 12 above the foot BAR (its own box, `foot_y` of rows iphone-frame.state, root/frame), not above the
        # 150 tall fade under it (merge 21: one mail line too high).
        f = r.ctl.measure("iphone-frame.undo")["frame"]
        fs = r.ctl.rows("iphone-frame.state")[0]
        if not fs.get("foot_h"):
            return None, "the frame serves no foot box (foot_y, foot_h)"
        # the foot's DRAWN top (`foot_top_y`, PhoneFrameState.footTop): the frame sets the capsule 12 above the drawn row, never the closed
        # Duo's holder box (`foot_y`, 4 higher on the device; PhoneUndoHost.room). Red on the local8 Duo against foot_y: gap 8.
        top = float(fs.get("foot_top_y") or fs["foot_y"])
        gap = top - (float(f["y"]) + float(f["h"]))
        return abs(gap - CAPSULE_GAP) <= 1, "capsule bottom %.0f, foot top %.0f: gap %.0f (drawn %d)" % (float(f["y"]) + float(f["h"]), top, gap, CAPSULE_GAP)
    r.case("IP-inbox-2.15-capsule-gap", gap_to_bar)

    def clear_under():
        # Merge 21: the capsule is the frame's, solid with its own shadow (PhoneCapsule, look S1, 46 tall): nothing may stand under it. The case
        # wants the capsule drawn at the frame's height and NO paper of this part's under it (round 14's `capsuleGround`, id iphone-inbox.capsule-ground).
        f = r.ctl.measure("iphone-frame.undo")["frame"]
        try:
            g = r.ctl.measure("iphone-inbox.capsule-ground")["frame"]
            return False, "a paper band still stands under the capsule: %s" % g
        except Exception:      # noqa: BLE001 - "nothing to measure": no band, as wanted
            pass
        return float(f["h"]) >= CAPSULE_H, "capsule %.0f tall (the frame's is %d), no band under it" % (float(f["h"]), CAPSULE_H)
    r.case("IP-inbox-2.15-capsule-clear", clear_under)
    r.act("click", UNDO_BUTTON)
    back = r.wait_for(r.ids, lambda v: all(t in v for t in ticked))
    r.case("IP-inbox-2.15-undo", lambda: (back == before, "after Undo %s" % back[:6]))


def reset_ends_select(r):
    """`fixture reset` puts the inbox at rest: select mode off, nothing ticked, the keys answer (round 18: the picture run's states after
    `select-three` read "3 selected" and `iphone-inbox.select did nothing`)."""
    press(r, S + ".select")
    for i in (0, 1, 2):
        r.act("click", ROW(i) + ".tick")
    r.wait_for(r.st, lambda v: v["selected_count"] == 3)
    r.act("fixture", "reset")
    s = r.wait_for(r.st, lambda v: not v["selecting"] and v["selected_count"] == 0)
    answered = press(r, S + ".select")      # the key answers again only when select mode is off (InboxPhoneFeature: `!state.selecting`)
    after = r.wait_for(r.st, lambda v: v["selecting"])
    r.case("IP-inbox-1.12-reset-ends-select", lambda: (not s["selecting"] and s["selected_count"] == 0 and answered and after["selecting"],
                                                       "after reset: selecting %r, %d ticked; Select answered %r" % (s["selecting"], s["selected_count"], answered)))
    press(r, S + ".select.cancel")
    r.wait_for(r.st, lambda v: not v["selecting"])


def screen13(r):
    total = len(r.ids())
    press(r, S + ".filter")
    s = r.wait_for(r.st, lambda v: v["filter_menu"] != [])
    r.case("IP-inbox-1.13-menu", lambda: (s["filter_menu"] == FILTER_WORDS, "menu %s" % s["filter_menu"]))
    r.act("click", S + ".filter.unread")
    rows = r.wait_for(r.rows, lambda v: len(v) < total)
    s = r.st()
    r.case("IP-inbox-1.13-only-unread", lambda: (rows != [] and all(x["unread"] for x in rows) and len(rows) < total and s["line"] == "Show only unread",
                                                 "%d of %d rows, all unread %r, line %r" % (len(rows), total, all(x["unread"] for x in rows), s["line"])))

    def chip_place():
        # kit.css `.fchip{margin:0 18px 6px}` (drawing 13): the chip right under the tabs, the list's top line 6 under it. Red first on local8
        # (pair 008: the chip 9 lower, the first line 12 lower; a 44 tall layout box around the pill).
        c, t, ln = _frame(r, S + ".filter.chip"), _frame(r, S + ".tabs.0"), _frame(r, S + ".list.line")
        if c is None or t is None or ln is None:
            return False, "chip %s, tabs %s, list line %s" % (c, t, ln)
        top_gap = float(c["y"]) - (float(t["y"]) + float(t["h"]))
        below = float(ln["y"]) - (float(c["y"]) + float(c["h"]))
        return abs(top_gap) <= 1.5 and abs(below - CHIP_BELOW) <= 1.5, "chip %.1f under the tabs (drawn 0), list line %.1f under the chip (drawn %d)" % (
            top_gap, below, CHIP_BELOW)
    r.case("IP-inbox-1.13-chip-place", chip_place)
    r.act("click", S + ".filter.chip")
    n = r.wait_for(lambda: len(r.ids()), lambda v: v == total)
    r.case("IP-inbox-1.13-chip-clears", lambda: (n == total and r.st()["filter"] == "", "%d of %d rows after the chip" % (n, total)))
    press(r, S + ".filter")
    r.wait_for(r.st, lambda v: v["filter_menu"] != [])
    r.act("click", S + ".filter.with-files")
    n2 = r.wait_for(lambda: len(r.ids()), lambda v: v < total)
    r.case("IP-inbox-1.13-with-files", lambda: (0 < n2 < total and r.st()["filter"] == "with-files", "%d of %d rows" % (n2, total)))
    r.act("click", S + ".filter.chip")
    r.wait_for(lambda: len(r.ids()), lambda v: v == total)

    full = r.rows()

    def pick(f):
        press(r, S + ".filter")
        r.wait_for(r.st, lambda v: v["filter_menu"] != [])
        r.act("click", S + ".filter." + f)
        return r.wait_for(r.st, lambda v: v["filter"] == f and v["rows"] < total)
    s = pick("needs-reply")
    r.case("IP-inbox-1.13-needs-reply", lambda: (s["rows"] < total and s["line"] == "Show only mail that needs a reply", "%d of %d rows, line %r" % (s["rows"], total, s["line"])))
    r.act("click", S + ".filter.chip")
    s = pick("vips")
    r.case("IP-inbox-1.13-vips", lambda: (s["rows"] < total and s["line"] == "Show only mail from VIPs", "%d of %d rows, line %r" % (s["rows"], total, s["line"])))
    r.act("click", S + ".filter.chip")
    first = full[0]["account"]                                   # the first row shown: its account is the one This account only names
    own = sum(1 for x in full if x["account"] == first)
    s = pick("this-account")
    accs = {x["account"] for x in r.rows()}
    name = ACCOUNT[first]["name"]
    r.case("IP-inbox-1.13-this-account", lambda: (accs == {first} and s["rows"] == own < total and s["filter_account"] == first
                                                  and s["chip"] == "Only " + name and s["line"] == "Show only " + name,
                                                  "accounts %s, %d rows (wanted %d of %s), chip %r, line %r" % (sorted(accs), s["rows"], own, first, s["chip"], s["line"])))
    r.act("click", S + ".filter.chip")
    r.wait_for(lambda: len(r.ids()), lambda v: v == total)


def frame14(r):
    """Frame 14 ("Nothing here, and no network"): the Needs Reply tab emptied (`fixture tab-empty needs-reply`, root/frame 8e1c32462),
    picked by its id from `rows iphone-inbox.tabs`, then no network: "All done" and the notice are both drawn."""
    r.act("fixture", "tab-empty", "needs-reply")
    tabs = r.ctl.rows(S + ".tabs")
    k = next(i for i, t in enumerate(tabs) if t.get("id") == "needs-reply")
    r.act("click", "%s.tabs.%d" % (S, k))
    r.act("fixture", "offline", "on")
    s = r.wait_for(r.st, lambda v: v["empty"] == "all-done" and v["offline"])

    def drawn():
        try:
            e = r.ctl.measure(S + ".empty")["frame"]
            b = r.ctl.measure(S + ".banner")["frame"]
        except Exception as x:      # noqa: BLE001 - one of the two is not drawn
            return False, "empty %r, offline %r, not both drawn: %s" % (s["empty"], s["offline"], x)
        return s["empty"] == "all-done" and s["offline"] and float(b["y"]) < float(e["y"]), "notice at y %s above \"All done\" at y %s" % (b["y"], e["y"])
    r.case("IP-inbox-4.14-empty-tab-offline", drawn)

    def centred():
        # kit.css `.empty{flex:1;display:grid;place-content:center;padding:0 40px 120px}`: the block fills the room under the notice to the
        # screen's foot less 120, its words in the middle of it. Red first at 29efe1cd8 ("All done" 75 under the notice, high; the 14:59 picture, 008).
        # The room runs to the PHONE's edge (`.scr` reaches the 874 phone's bottom): the screen serves the edge it lays the block against
        # (`phone_foot`, global). The frame's `space_h` is the space inside both safe areas (778 on the phone), so the hidden run of f5d01f4c8
        # wanted 448 while the block stood at the drawn 496 (from under the notice at 238 to 874 - 120): the case was wrong, not the block.
        # The edge must lie under the foot bar, within 60 of its bottom, so a wrong edge cannot carry a wrong block with it.
        e = r.ctl.measure(S + ".empty")["frame"]
        b = r.ctl.measure(S + ".banner")["frame"]
        fs = r.ctl.rows("iphone-frame.state")[0]
        h = float(r.st().get("phone_foot") or 0)
        bar = float(fs.get("foot_y") or 0) + float(fs.get("foot_h") or 0)
        if not h:
            return None, "the screen serves no phone edge"
        if bar and not (bar <= h <= bar + 60):
            return False, "the phone's edge %.0f is not under the foot bar's bottom %.0f" % (h, bar)
        want = (float(b["y"]) + float(b["h"]) + h - EMPTY_FOOT) / 2
        got = float(e["y"]) + float(e["h"]) / 2
        return abs(got - want) <= 6, "\"All done\" block centred at y %.0f (the room's middle %.0f)" % (got, want)
    r.case("IP-inbox-4.14-empty-centred", centred)
    # Drawing 14 (g1.mjs:13 `ttl("All inboxes")`): over a tab with nothing unread the title has no line. Red first at 986525ae6 ("0 unread"; 008).
    r.case("IP-inbox-4.14-no-zero-line", lambda: (s.get("line") == "", "the title's line %r (wanted none)" % s.get("line")))
    r.act("fixture", "offline", "off")
    r.act("click", "%s.tabs.0" % S)
    r.act("fixture", "reset")
    r.wait_for(r.st, lambda v: v.get("rows", 0) > 0 and not v["offline"])


def screen14(r):
    before = r.ids()
    r.act("fixture", "offline", "on")
    s = r.wait_for(r.st, lambda v: v["offline"])
    r.case("IP-inbox-4.14-banner", lambda: (s["offline"] and s["banner"].startswith(BANNER), "offline=%r banner=%r" % (s["offline"], s["banner"])))
    import re
    # red at 651f35a1d: 'Last sync 14:2.' (a one-digit minute)
    r.case("IP-inbox-4.14-banner-time", lambda: ("Last sync" not in s["banner"] or re.search(r"Last sync \d\d:\d\d\.$", s["banner"]) is not None, "banner %r" % s["banner"]))
    r.case("IP-inbox-4.14-rows-stay", lambda: (r.ids() == before, "%d rows offline, %d before" % (len(r.ids()), len(before))))
    k = next(i for i, x in enumerate(r.rows()) if x["account"] != REFUSED)
    mid = before[k]
    r.act("click", ROW(k) + ".press")
    r.wait_for(r.peek, lambda v: v is not None)
    r.act("click", ROW(k) + ".menu.archive")
    gone = r.wait_for(lambda: mid in r.ids(), lambda v: not v)
    r.case("IP-inbox-4.14-done-commits", lambda: (gone is False, "row %s still listed offline" % mid if gone else "Mark done committed offline"))
    r.act("click", UNDO_BUTTON)
    r.wait_for(lambda: mid in r.ids(), lambda v: v)
    r.act("fixture", "offline", "off")
    r.wait_for(r.st, lambda v: not v["offline"])


def refusal(r):
    k = next(i for i, x in enumerate(r.rows()) if x["account"] == REFUSED)
    mid = r.ids()[k]
    r.act("click", ROW(k) + ".press")
    r.wait_for(r.peek, lambda v: v is not None)
    r.act("click", ROW(k) + ".menu.archive")
    fail = r.wait_for(lambda: r.ctl.rows(S + ".failure"), lambda v: v != [])
    r.case("IP-inbox-1.refused-row-stays", lambda: (mid in r.ids(), "refused row %s %s" % (mid, "stays" if mid in r.ids() else "gone")))
    name = ACCOUNT[REFUSED]["name"]
    r.case("IP-inbox-1.refusal-names-account", lambda: (fail != [] and name in fail[0]["text"], "failure %s (wanted %r)" % (fail, name)))


THREE = list(ACCOUNT)[3:6]                 # three accounts ticked on Mailboxes (screen 17), not the first three, so "the first three of all" is told apart
SEVERAL_TITLE = "Inboxes"                  # the lead's default of 19 Nov, option (a): a noun (InboxPhoneState.severalTitle)


def several_accounts(r):
    """Several accounts ticked (the lead's default (a) of 19 Nov): the title is the noun "Inboxes", the line under it "3 of 30 shown", the
    emblems capsule shows the ticked accounts. Reached through Mailboxes: the emblems key, "+N", three ticks, Show selected."""
    press(r, S + ".back")
    r.wait_for(r.surface, lambda v: v == "iphone-mailboxes")
    r.act("click", "iphone-mailboxes.chip.more")
    for a in THREE:
        r.act("click", "iphone-mailboxes.account.%s.tick" % a)
    r.act("click", "iphone-mailboxes.show-selected")
    s = r.wait_for(r.st, lambda v: sorted(v.get("picked", [])) == sorted(THREE) and v["title"] == SEVERAL_TITLE)
    # red at 651f35a1d: the title read "3 of 30 shown" (picture iphone-inbox-shown-three, the lead's I1)
    r.case("IP-inbox-1.17-title-noun", lambda: (s["title"] == SEVERAL_TITLE and not any(ch.isdigit() for ch in s["title"]),
                                                "title %r (wanted the noun %r), picked %s" % (s["title"], SEVERAL_TITLE, s.get("picked"))))
    want = "3 of %d shown" % s["accounts"]
    def line_count():
        # The words the state says AND the line drawn: at integration 14b the state said "3 of 30 shown" while the sign-in warning took its place
        # on screen (picture shown-three). Since round 28 the inbox draws no sign-in line (lead, 20 Nov): the count line stands alone.
        if s["line"] != want:
            return False, "line %r (wanted %r)" % (s["line"], want)
        try:
            lf = r.ctl.measure("iphone-inbox.line")["frame"]
        except Exception as e:      # noqa: BLE001 - "nothing to measure": that line is not drawn
            return False, "line %r in the state, but not drawn: %s" % (s["line"], e)
        return float(lf["h"]) > 0, "line %r drawn at y %s" % (s["line"], lf["y"])
    r.case("IP-inbox-1.17-line-count", line_count)
    r.case("IP-inbox-1.17-ticked-emblems", lambda: (sorted(s["top_marks"]) == sorted(THREE), "emblems %s (wanted the ticked %s)" % (s["top_marks"], THREE)))
    r.act("fixture", "reset")                # the ticks leave with the reset (MailboxesPhoneState.fixtureReset)
    r.wait_for(r.st, lambda v: v.get("picked") == [] and v.get("rows", 0) > 0)


PIN_OUT = next(x for x in PRIMARY if x["pinned"])                       # a pinned mail of the seed (msg-01 leads the J7.3 order)
TICK_PIN = [a for a in ACCOUNT if a != PIN_OUT["account"]][:3]          # three ticks that leave its account out


def several_keeps_pinned(r):
    """Several accounts ticked, the pinned mail's account NOT among them: the mail stays, on top (the Mac's rule, J1.4/on-every-account-filter:
    a pinned mail shows on every account filter); every other row is of a ticked account. Round line of merge 23: 'pinned mails missing ['msg-02']'."""
    press(r, S + ".back")
    r.wait_for(r.surface, lambda v: v == "iphone-mailboxes")
    r.act("click", "iphone-mailboxes.chip.more")
    for a in TICK_PIN:
        r.act("click", "iphone-mailboxes.account.%s.tick" % a)
    r.act("click", "iphone-mailboxes.show-selected")
    r.wait_for(r.st, lambda v: sorted(v.get("picked", [])) == sorted(TICK_PIN))
    r.case("IP-inbox-1.17-surface-word-back-from-mailboxes", lambda: surface_word(r, "back from Mailboxes"))
    rows = r.wait_for(r.rows, lambda v: any(x["id"] == PIN_OUT["id"] for x in v))
    ids = [x["id"] for x in rows]
    lead = next((i for i, x in enumerate(rows) if not x["pinned"]), len(rows))   # the pinned block at the top: its length
    stray = [x["id"] for x in rows if not x["pinned"] and x["account"] not in TICK_PIN]
    on_top = PIN_OUT["id"] in ids and ids.index(PIN_OUT["id"]) < lead
    r.case("IP-inbox-1.17-pinned-of-unticked", lambda: (on_top and not stray,
           "%s (%s, pinned, unticked) %s; ticked %s; rows of an unticked account not pinned: %s" % (
               PIN_OUT["id"], PIN_OUT["account"], "on top at %d" % ids.index(PIN_OUT["id"]) if PIN_OUT["id"] in ids else "missing", TICK_PIN, stray)))
    r.act("fixture", "reset")
    r.wait_for(r.st, lambda v: v.get("picked") == [] and v.get("rows", 0) > 0)


SENT = "Sent"                               # the Mac's name of the mailbox (MailboxWords.key(.sent)), drawn as the list's title
SENT_DOOR = "iphone-mailboxes.mailbox.sent"  # the Sent row on Mailboxes (MailboxesRow.ax, MailboxesPhoneModel.swift:19)
SENT_EMPTY_LINE = "Nothing in Sent."        # the Mac's line for an empty list, "Nothing in %@." (InboxList/StateWords.swift:15), named by the list


def mailbox_head(r):
    """Unit M2 (the owner's own phone, 25 Nov 2026 16:39: his Sent list carried the inbox's unread count beside its title and the inbox's
    category tabs; rulings M2.1 and M2.2): a mailbox's list, Sent reached through Mailboxes, draws no category tab and no inbox count beside
    its title (the state's `line` and `header_line`, the words the title line draws); All inboxes opened again from Mailboxes still draws its
    tabs and the same count as before Sent. The tabs are read from `rows iphone-inbox.tabs`, the strip's own list (InboxPhoneLines.tabStrip).
    Ruling M2.3: Sent holds no mail after a reset (the test engine's Sent is its sent outbox entries, FixtureLabels.swift:478, and the reset
    empties them, FixtureReset.swift:40), so its empty block is drawn: its line is the Mac's "Nothing in Sent.", never the inbox's
    "Nothing waits for your reply." (its title "All done" is the Mac's too, and left to the lead: notes of unit M2)."""
    r.act("fixture", "reset")
    inbox = r.wait_for(r.st, lambda v: v.get("title") == TITLE and v.get("rows", 0) > 0)
    inbox_tabs = r.ctl.rows(S + ".tabs")
    press(r, S + ".back")
    r.wait_for(r.surface, lambda v: v == "iphone-mailboxes")
    opened = r.act("click", SENT_DOOR)
    sent = r.wait_for(r.st, lambda v: v.get("title") == SENT)
    sent_tabs = r.ctl.rows(S + ".tabs")
    press(r, S + ".back")
    r.wait_for(r.surface, lambda v: v == "iphone-mailboxes")
    r.act("click", "iphone-mailboxes.all")
    back = r.wait_for(r.st, lambda v: v.get("title") == TITLE)
    back_tabs = r.ctl.rows(S + ".tabs")

    def judge():
        bad = []
        if not opened or sent.get("title") != SENT:
            bad.append("Sent not opened (door %r answered %r, title %r)" % (SENT_DOOR, opened, sent.get("title")))
        if sent_tabs:
            bad.append("Sent draws the inbox's tabs %s" % [x.get("title") for x in sent_tabs])
        if sent.get("rows") != 0 or sent.get("empty") != "own-list-empty" or (sent.get("empty_words") or ["", ""])[1] != SENT_EMPTY_LINE:
            bad.append("Sent's empty block: %r rows, kind %r, words %r (wanted %r)" % (sent.get("rows"), sent.get("empty"), sent.get("empty_words"), SENT_EMPTY_LINE))
        if sent.get("line") or sent.get("header_line"):
            bad.append("Sent's title carries %r (line) and %r (drawn line), the inbox's count" % (sent.get("line"), sent.get("header_line")))
        if not inbox.get("line") or back.get("line") != inbox.get("line") or back.get("header_line") != inbox.get("header_line"):
            bad.append("All inboxes' count: %r before Sent, %r after (drawn %r, %r)" % (inbox.get("line"), back.get("line"), inbox.get("header_line"), back.get("header_line")))
        if back.get("title") != TITLE or not back_tabs or len(back_tabs) != len(inbox_tabs):
            bad.append("All inboxes again: title %r, %d tabs (before Sent %d)" % (back.get("title"), len(back_tabs), len(inbox_tabs)))
        return not bad, "; ".join(bad) or "Sent: title %r alone, no tab; All inboxes: %d tabs and %r again" % (sent.get("title"), len(back_tabs), back.get("line"))
    r.case("IP-inbox-1.m2-mailbox-head", judge)
    r.act("fixture", "reset")
    r.wait_for(r.st, lambda v: v.get("title") == TITLE and v.get("rows", 0) > 0)


def junk_block(r):
    """Junk (the row leaves, the capsule says so, its Undo moves it back) and Block sender (a confirm first; Cancel, the dimmer and Block)."""
    k = next(i for i, x in enumerate(r.rows()) if x["account"] != REFUSED)
    mid = r.ids()[k]
    r.act("click", ROW(k) + ".press")
    r.wait_for(r.peek, lambda v: v is not None)
    r.act("click", ROW(k) + ".menu.junk")
    gone = r.wait_for(lambda: mid in r.ids(), lambda v: not v)
    r.case("IP-inbox-1.11-junk", lambda: (gone is False and r.ctl.core("message/%s/spam" % mid) is True, "row listed %r, spam %r" % (gone, r.ctl.core("message/%s/spam" % mid))))
    undo = r.wait_for(lambda: r.ctl.rows(S + ".undo"), lambda v: v != [])
    r.case("IP-inbox-1.11-junk-capsule", lambda: (undo != [] and undo[0]["verb"] == JUNK_VERB, "capsule %s" % undo))
    r.act("click", UNDO_BUTTON)
    back = r.wait_for(lambda: mid in r.ids(), lambda v: v)
    r.case("IP-inbox-1.11-junk-undo", lambda: (back is True and r.ctl.core("message/%s/spam" % mid) is False, "back %r" % back))
    k = r.ids().index(mid)
    address = r.rows()[k]["address"]
    blocked = lambda: r.ctl.core("block/%s/blocked" % address)

    def ask():
        r.act("click", ROW(r.ids().index(mid)) + ".press")
        r.wait_for(r.peek, lambda v: v is not None)
        r.act("click", ROW(r.ids().index(mid)) + ".menu.block")
        return r.wait_for(r.st, lambda v: v["block_address"] != "")
    s = ask()
    r.case("IP-inbox-1.11-block-asks", lambda: (s["block_address"] == address and blocked() is False, "confirm names %r (wanted %r), blocked %r" % (s["block_address"], address, blocked())))
    r.act("click", S + ".block.cancel")
    s = r.wait_for(r.st, lambda v: v["block_address"] == "")
    r.case("IP-inbox-1.11-block-cancel", lambda: (s["block_address"] == "" and blocked() is False, "confirm %r, blocked %r" % (s["block_address"], blocked())))
    ask()
    r.act("click", S + ".block.cancel-dim")
    s = r.wait_for(r.st, lambda v: v["block_address"] == "")
    r.case("IP-inbox-1.11-block-dim", lambda: (s["block_address"] == "", "confirm closed" if s["block_address"] == "" else "confirm still up for %r" % s["block_address"]))
    ask()
    r.act("click", S + ".block.confirm")
    got = r.wait_for(blocked, lambda v: v is True)
    r.case("IP-inbox-1.11-block-confirm", lambda: (got is True and r.st()["block_address"] == "", "blocked %r" % got))


def peek_place(r):
    """Screen 11's third field (g1.mjs:10 "Linea Supply · 09:12 · Suppliers"): the mail's label; a mail with no label: its tab's name.
    Row 0 is first given the nested label "Work > Suppliers" through the selection's Label sheet (this part's own drawn controls)."""
    mid = r.ids()[0]
    press(r, S + ".select")
    r.act("click", ROW(0) + ".tick")
    r.wait_for(r.st, lambda v: v["selected_count"] == 1)
    press(r, S + ".selection.label")
    sheet = r.wait_for(r.st, lambda v: v["label_sheet"] != [])["label_sheet"]
    k = next(i for i, w in enumerate(sheet) if w.split(" > ")[-1] == "Suppliers")
    r.act("click", S + ".label.row.%d" % k)
    r.wait_for(lambda: r.ctl.core("label_assignment/%s" % mid) or [], lambda v: "Suppliers" in v)
    r.act("click", ROW(r.ids().index(mid)) + ".press")
    p = r.wait_for(r.peek, lambda v: v is not None)
    # red first: on the stand-in's broken copy peek-shows-tab; the build before this commit drew the tab here (InboxPhoneMenu.swift `· \(tab)`)
    r.case("IP-inbox-3.11-peek-label", lambda: (p is not None and p.get("place") == "Suppliers", "peek place %r (wanted 'Suppliers'), labels %s" % (p and p.get("place"), p and p.get("labels"))))
    r.act("click", S + ".peek.close")
    r.wait_for(r.peek, lambda v: v is None)
    bare = next((i for i, x in enumerate(r.rows()) if not x["labels"]), None)
    if bare is None:
        r.case("IP-inbox-3.11-peek-tab-when-unlabelled", lambda: (None, "every listed mail carries a label: no case to read"))
        return
    r.act("click", ROW(bare) + ".press")
    q = r.wait_for(r.peek, lambda v: v is not None)
    r.case("IP-inbox-3.11-peek-tab-when-unlabelled", lambda: (q is not None and q.get("place") == q.get("tab") != "", "peek place %r, tab %r" % (q and q.get("place"), q and q.get("tab"))))
    r.act("click", S + ".peek.close")
    r.wait_for(r.peek, lambda v: v is None)


def label_selection(r):
    """Label on the selection bar: the sheet lists the labels; a tap puts the label on every ticked mail; the dimmer closes the sheet."""
    pick = [i for i, x in enumerate(r.rows()) if x["account"] != REFUSED][:2]
    ids = [r.ids()[i] for i in pick]
    press(r, S + ".select")
    for i in pick:
        r.act("click", ROW(i) + ".tick")
    r.wait_for(r.st, lambda v: v["selected_count"] == 2)
    press(r, S + ".selection.label")
    s = r.wait_for(r.st, lambda v: v["label_sheet"] != [])
    r.case("IP-inbox-1.12-label-sheet", lambda: (s["label_sheet"] != [], "sheet lists %s" % s["label_sheet"]))
    # duo-panes: the sheet's drawn copies; the phone alone draws exactly one
    r.case("IP-inbox-1.12-label-sheet-once", lambda: (s.get("label_sheet_drawn") == 1, "label sheet drawn %r times" % s.get("label_sheet_drawn")))
    r.act("click", S + ".label.close")
    s = r.wait_for(r.st, lambda v: v["label_sheet"] == [])
    r.case("IP-inbox-1.12-label-close", lambda: (s["label_sheet"] == [] and s["selecting"], "sheet %s, selecting %r" % (s["label_sheet"], s["selecting"])))
    press(r, S + ".selection.label")
    sheet = r.wait_for(r.st, lambda v: v["label_sheet"] != [])["label_sheet"]
    # A built-in label (Needs Reply, Updates, Social...) re-files the mail into its own tab, so the mail leaves this list (driven 3c33a3474 and
    # b029e9680: "Needs Reply", then "Social", which names no tab of the six): the case picks the first NESTED label ("Work > Clients"), a label
    # the owner made, and reads it from the engine's own record of the mail's labels (`label_assignment/<message>`), never from the list.
    k = next(i for i, w in enumerate(sheet) if " > " in w)
    word = sheet[k].split(" > ")[-1]
    r.act("click", S + ".label.row.%d" % k)
    has = lambda: [word in (r.ctl.core("label_assignment/%s" % i) or []) for i in ids]
    got = r.wait_for(has, lambda v: v == [True, True])
    r.case("IP-inbox-1.12-label-all", lambda: (got == [True, True] and not r.st()["selecting"], "label %r on the two ticked: %s" % (word, got)))


def pull_server(r):
    """IP-inbox-5 (unit P2, the lead's rulings P2.3 and P2.4): a pull on the list asks the engine to check the server now. The socket has no
    finger, so the case uses the pull's own control (`iphone-inbox.list.pull`, the same path the gesture awaits): the mark is up while the
    check runs, the engine's server check is counted once, and after it the list is read again with ONE new line (the test engine's made-up
    mail). The list's other door (`iphone-inbox.list.refresh`, the store's read alone) is par-inboxphone.py's and stays as it was."""
    r.act("fixture", "reset")
    ref = lambda: r.ctl.rows(S + ".refresh")[0]
    before, ids0 = ref(), r.ids()
    r.act("click", S + ".list.pull")
    mark = ref()
    r.case("IP-inbox-5.pull-mark", lambda: (mark.get("pulling") is True, "pulling %r right after the pull" % mark.get("pulling")))
    end = r.wait_for(ref, lambda v: v.get("pulling") is False)
    ids1 = r.wait_for(r.ids, lambda v: len(v) > len(ids0))
    after = ref()
    c0, c1 = before.get("server_checks"), after.get("server_checks")
    r.case("IP-inbox-5.pull-one-check", lambda: (isinstance(c0, int) and c1 == c0 + 1, "the engine's server checks %r before, %r after one pull" % (c0, c1)))
    new = [i for i in ids1 if i not in ids0]
    read_again = after.get("refreshed_at", 0) > before.get("refreshed_at", 0)
    r.case("IP-inbox-5.pull-new-line", lambda: (len(new) == 1 and end.get("pulling") is False and read_again,
                                                "new lines %s, mark after %r, list read again %r" % (new, end.get("pulling"), read_again)))
    r.act("fixture", "reset")


def leaving(r):
    """Reply, then Label: each leaves the inbox, so they come last; the composer's own Cancel brings the inbox back between them."""
    r.act("click", ROW(0) + ".press")
    r.wait_for(r.peek, lambda v: v is not None)
    r.act("click", ROW(0) + ".menu.reply")
    got = r.wait_for(r.surface, lambda v: v != S)
    r.case("IP-inbox-1.11-reply", lambda: (got not in (S, None), "screen %r after Reply" % got))
    leave_composer(r)
    r.wait_for(r.surface, lambda v: v == S)
    r.act("click", ROW(0) + ".press")
    r.wait_for(r.peek, lambda v: v is not None)
    r.act("click", ROW(0) + ".menu.why")
    why = r.wait_for(lambda: r.ctl.rows("iphone-thread.why"), lambda v: v != [] and v[0].get("open"))
    # frame 11's "Why here?": the open mail part's own sheet (screen 31) over the mail the row opens
    r.case("IP-inbox-1.11-why", lambda: (why != [] and why[0].get("open") is True, "Why here? sheet after the menu: %s" % (why[:1],)))
    r.act("click", "iphone-thread.back")
    r.wait_for(r.surface, lambda v: v == S)
    r.act("click", ROW(0) + ".press")
    r.wait_for(r.peek, lambda v: v is not None)
    r.act("click", ROW(0) + ".menu.label")
    got = r.wait_for(r.surface, lambda v: v == "iphone-label-picker")
    r.case("IP-inbox-1.11-label", lambda: (got == "iphone-label-picker", "screen %r after Label" % got))


def screen8c(r):
    r.act("fixture", "reset")
    r.act("fixture", "accounts", "none")      # the core lists no account (FixtureVerbs `accounts none`); install-state kept the 30 (driven 3c33a3474)
    s = r.wait_for(r.st, lambda v: v["empty"] == "no-account")
    # merge 20 picture no-account: "All inboxes 31 unread" and "acc-18 needs a new sign-in" (a raw id) over "No account yet": neither may show
    r.case("IP-inbox-1.8c-no-account", lambda: (s["empty"] == "no-account" and s["accounts"] == 0 and s.get("header_line") == "",
                                                "empty=%r accounts=%r line=%r" % (s["empty"], s["accounts"], s.get("header_line"))))
    press(r, S + ".filter")
    s = r.wait_for(r.st, lambda v: v["filter_menu_ids"] != [])
    absent = S + ".filter.this-account" not in s["filter_menu_ids"]
    r.case("IP-inbox-1.8c-no-account-row", lambda: (s["rows"] == 0 and s["filter_menu_ids"] != [] and absent,
                                                    "%d rows, menu %s" % (s["rows"], s["filter_menu_ids"])))
    press(r, S + ".filter")     # the menu closes before the empty state's key
    r.act("click", S + ".add-account")
    got = r.wait_for(r.surface, lambda v: v == "iphone-add-account")
    r.case("IP-inbox-1.8c-add-account", lambda: (got == "iphone-add-account", "screen %r after Add account" % got))


def server_call_problems(root):
    """Ruling P2.8: every declaration of the server check in SERVER_CALL_FILES (under `root`) is found once and is plain: no `async` on
    `check_server_now` / `checkServerNow`, no `async_trait` on the interface's trait or the engine's impl. Returns (problems, what was read)."""
    import re
    problems, seen = [], []
    for rel, lang, holder in SERVER_CALL_FILES:
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                code = re.sub(r"//.*", "", f.read())
        except OSError as e:
            problems.append("%s: not read (%s)" % (rel, e.strerror))
            continue
        if lang == "rust":
            decls = [bool(a) for a in re.findall(r"(\basync\s+)?\bfn\s+check_server_now\s*\(", code)]
        else:
            decls = [re.search(r"\basync\b", effects) is not None for effects in re.findall(r"\bfunc\s+checkServerNow\s*\([^)]*\)([^{]*)\{", code)]
        if len(decls) != 1:
            problems.append("%s: %d declarations of the server check (one expected)" % (rel, len(decls)))
        problems += ["%s: the server check is declared async" % rel for a in decls if a]
        if holder:
            m = re.search(holder, code)
            if m is None:
                problems.append("%s: %s not found" % (rel, holder))
            else:
                above = []
                for line in reversed(code[:m.start()].split("\n")[:-1]):   # the attributes and stripped doc lines right above the item
                    if line.strip() and not line.strip().startswith("#["):
                        break
                    above.append(line)
                if any("async_trait" in a for a in above):
                    problems.append("%s: async_trait on %s" % (rel, m.group(0)))
        seen.append("%s %d plain" % (rel, decls.count(False)))
    return problems, seen


def source_cases(r, folder, core_root=ROOT):
    files = {f: open(os.path.join(folder, f), encoding="utf-8").read() for f in sorted(os.listdir(folder)) if f.endswith(".swift")}
    import re
    stack = [f for f, t in files.items() if re.search(r"\bNavigationStack\s*[({]", t)]     # `NavigationStack(` and the trailing-closure form
    r.case("IP-inbox-src.one-stack", lambda: (not stack, "a NavigationStack in %s" % stack if stack else "none in %d files" % len(files)))
    said = [(f, w) for f, t in files.items() for w in re.findall(r'Words\.text\("([^"]*)"', t) if re.search(r"\bMac\b", w)]
    r.case("IP-inbox-src.no-mac-sentence", lambda: (not said, "phone sentences naming the Mac: %s" % said if said else "none"))
    # Off the test engine (the owner's real account) a name read from the test engine falls back to a raw id: a tab drew "primary",
    # "needs-reply", an account its id. No InboxPhone file reads the test engine for a drawn word: no `host.fixture` (except InboxPhoneNetwork.swift,
    # the network door of a test copy), no `tabName(`, no PhoneAccounts (it answers the sample file's accounts only on the test engine), no sample file.
    # Red first at 8b7c7eddf (integration 12): InboxPhoneScreen.swift and InboxPhoneProbe.swift read `m.host.fixture?.tabName(id) ?? id`.
    banned = [r"host\.fixture", r"\btabName\(", r"\bPhoneAccounts\.", r"\bFixtureFile\b", r"mac-main-sample"]
    reads = [(f, b) for f, t in files.items() for b in banned
             if re.search(b, re.sub(r"//.*", "", t)) and not (f == "InboxPhoneNetwork.swift" and b == banned[0])]
    r.case("IP-inbox-src.no-test-engine-reads", lambda: (not reads, "test-engine reads for drawn words: %s" % reads if reads else "none"))
    # The inbox's top as drawn (screen 9, index.html `.top`, `.accs`, `.lk`, `.ic`): bare emblems, the accent's words, the bare filter sign; no glass
    # capsule. Red first at 2d4412f10 (each key in its own glass capsule, InboxPhoneTop.swift `whooshGlass`).
    top = files.get("InboxPhoneTop.swift", "")
    r.case("IP-inbox-src.top-as-drawn", lambda: ("whooshGlass" not in re.sub(r"//.*", "", top) and "WhooshPalette.accent" in top,
                                               "InboxPhoneTop.swift: glass %r, accent words %r" % ("whooshGlass" in re.sub(r"//.*", "", top), "WhooshPalette.accent" in top)))
    # One ground under the foot: the frame's (PhoneFootGround). This screen's own `selectGround` is drawn only under its own selection bar (the frame then
    # draws no foot); drawn in the normal mode it doubles the frame's. Red on the broken copy src-double-fade (`selectGround` unguarded).
    scr = re.sub(r"//.*", "", files.get("InboxPhoneScreen.swift", ""))
    bare = re.findall(r"^\s*InboxPhoneSelectGround\(", scr, re.M)
    guarded = "if ownSelectBar { InboxPhoneSelectGround(barTop: selectBarTop, phoneFoot: bottom + inset) }" in scr
    r.case("IP-inbox-src.one-foot-fade", lambda: (guarded and not bare, "own ground guarded by select mode %r, unguarded uses %d" % (guarded, len(bare))))
    # Unit P2 (the owner on his iPhone, 24 Nov; the lead's ruling P2.3): the list's `.refreshable` AWAITS the pull, so the system's refresh mark stays while it runs;
    # the pull calls the engine's `checkServerNow`, awaits it, and only then reads the store. Red at 84e257dd7 (`.refreshable { state.refresh(m) }`).
    # Ruling P2.8: the call blocks its thread, so the pull makes it on a detached task (off the main thread) and awaits that task's value;
    # the call itself is not awaited (red on 0bb0ba7f6: `Task { _ = await core.checkServerNow(accountIds: ids) }`).
    st_code = re.sub(r"//.*", "", files.get("InboxPhoneState.swift", ""))
    pull = st_code[st_code.find("func pull("):] if "func pull(" in st_code else ""
    pull = pull[:pull.find("\n    }\n")] if "\n    }\n" in pull else pull
    awaits = re.search(r"\.refreshable\s*\{\s*await state\.pull\(m\)\s*\}", scr) is not None
    at = {w: pull.find(w) for w in ("Task.detached {", "checkServerNow(", "await task.value", "refresh(m)")}
    in_order = -1 < at["Task.detached {"] < at["checkServerNow("] < at["await task.value"] < at["refresh(m)"]
    call_awaited = re.search(r"await\s+core\.checkServerNow\(", pull) is not None
    r.case("IP-inbox-src.pull-asks-server", lambda: (awaits and in_order and not call_awaited,
                                                     "refreshable awaits the pull %r; in the pull: a detached task at %d, the server check at %d, awaited at %d, "
                                                     "the store read at %d; the blocking call itself awaited %r"
                                                     % (awaits, at["Task.detached {"], at["checkServerNow("], at["await task.value"], at["refresh(m)"], call_awaited)))
    plain_problems, plain_seen = server_call_problems(core_root)
    r.case("IP-inbox-src.server-call-plain", lambda: (not plain_problems, "; ".join(plain_problems) if plain_problems else "plain in %s" % ", ".join(plain_seen)))
    # The owner, 20 Nov 13:19 (his rule of 8 Nov: no faded text) and the lead's decision (root/frame ea5e270f6): the ground under the selection
    # bar is the page's own ground, OPAQUE, on the bar's box; no gradient and no see-through colour in this screen. Drawing 12 draws `.fade`
    # there (g1.mjs:11); the rule wins. Red first at 2e274ae84 (InboxPhoneScreen `fade`: a 150 tall LinearGradient from clear).
    code = re.sub(r"//.*", "", scr) + re.sub(r"//.*", "", files.get("InboxPhoneOverlays.swift", ""))
    faded = [w for w in ("LinearGradient", "Gradient(", ".opacity(0)") if w in code]
    # since round 32 the ground is InboxPhoneSelectGround (InboxPhoneOverlays.swift), sized to the PHONE's edge (the 16:02 picture, 007: sized
    # to the screen alone, the safe area pushed it down and the bar's upper part showed the list through)
    ground = ("PhoneGround.list(scheme)" in code and ".frame(height: phoneFoot - barTop)" in code
              and "InboxPhoneSelectGround(barTop: selectBarTop, phoneFoot: bottom + inset)" in code)
    keys = re.sub(r"//.*", "", files.get("InboxPhoneKeys.swift", ""))
    r.case("IP-inbox-src.select-in-column", lambda: ("if state.selecting { return inColumn(PhoneFrameState.shared.context) ? selection(state) : nil }" in keys
                                                       and "ownSelectBar: Bool { state.selecting && onTop && !InboxPhoneKeys.inColumn(frame) }" in scr,
                                                       "the set gives the selection's keys in the column, and the own bar only off the column"))
    # One key per act: the selection's Done in the column is the open mail's Done (ThreadPhoneKeys: "checkmark", "Done", tone .accent, not filled),
    # as d.mjs:26 draws it (`key("check", "Done", "a")`). Red first at 54d62c1bb (`prominent: true`, a filled key).
    done = "symbol: SwipeAction.archive.symbol, word: SwipeAction.archive.title, tone: .accent)" in keys and "prominent: true" not in keys
    r.case("IP-inbox-src.select-done-as-mail", lambda: (done, "the column's Done: the check sign, the word Done, the accent tone, no filled circle: %r" % done))
    r.case("IP-inbox-src.select-ground-opaque", lambda: (ground and not faded, "opaque ground on the bar's box %r, fades left: %s" % (ground, faded or "none")))
    # Merge 20 pictures beside drawings 12, 13, 14, 8c (kit.css `.sel5`, `.cm`, `.fchip`, `.banner`, brand.css `.fsb .p`): the drawn form in source.
    parts = re.sub(r"//.*", "", files.get("InboxPhoneParts.swift", ""))
    menu = re.sub(r"//.*", "", files.get("InboxPhoneMenu.swift", ""))
    def block(text, name):
        i = text.find(name)
        return text[i:text.find("\n}\n", i)] if i >= 0 else ""
    bar, chip, banner, empty = (block(parts, n) for n in ("struct InboxPhoneSelectBar", "struct InboxPhoneFilterChip", "struct InboxPhoneBanner", "struct PhoneEmpty"))
    card = block(menu, "struct InboxMenuCard")
    acc = 'let first = id == "iphone-inbox.selection.archive"' in bar and "first ? AnyShapeStyle(WhooshPalette.accent)" in bar
    r.case("IP-inbox-src.12-bar-first-accent", lambda: (acc, "the bar's first key (Mark done) in the accent: %r" % acc))
    scr13 = re.sub(r"//.*", "", files.get("InboxPhoneOverlays.swift", ""))   # the filter menu's view (InboxPhoneFilterMenu, round 32)
    sized = ".modifier(InboxMenuSize(" in card and "InboxMenuCard(items: InboxPhoneActs.filterMenu(in: m), width: InboxMenuWidth.filter" in scr13
    r.case("IP-inbox-src.13-menu-card", lambda: (".shadow(" in card and "cornerRadius: WhooshSpacing.s16" in card and sized,
                                                 "menu card: shadow %r, radius 16 %r, the drawn width %r" % (".shadow(" in card, "cornerRadius: WhooshSpacing.s16" in card, sized)))
    r.case("IP-inbox-src.13-chip-tint", lambda: ("Capsule().fill(WhooshPalette.mine)" in chip and ".foregroundStyle(WhooshPalette.accent)" in chip, "chip: tint %r, accent words %r" % ("WhooshPalette.mine" in chip, "WhooshPalette.accent" in chip)))
    r.case("IP-inbox-src.14-banner-one-line", lambda: (".lineLimit(1)" in banner and "fill(WhooshPalette.fill)" in banner, "banner: one line %r, quiet fill %r" % (".lineLimit(1)" in banner, "WhooshPalette.fill" in banner)))
    scr8 = re.sub(r"//.*", "", files.get("InboxPhoneScreen.swift", ""))
    ok8 = ('PhoneEmpty(symbol: nil, title: Words.text("No account yet")' in scr8 and "accounts.isEmpty ? 0" in scr8 and "RoundedRectangle(cornerRadius" in empty
           and "Capsule().fill(WhooshPalette.selection)" not in empty)
    r.case("IP-inbox-src.8c-as-drawn", lambda: (ok8, "8c: no sign, no tab counts, the kit's rounded button: %r" % ok8))
    # Frame 11 (brand.css `.s1 .cm .red`): Junk and Block sender in the danger red, word and sign, after a band (`.cm .gap`).
    acts = re.sub(r"//.*", "", files.get("InboxPhoneActs.swift", ""))
    red_items = re.findall(r'id: base \+ "(junk|block)"[^\n]*red: true', acts)
    red_drawn = card.count("WhooshSystemHue.danger") >= 2
    # Frame 11 (kit.css `.cm svg{width:20px;height:20px;color:var(--ink2)}`; g1.mjs screen 11 signs: eye, spark, alert): the menu's sign 20 points
    # in its box, drawn at the board's size (a 15 point symbol), and the board's signs for the read word, Why here? and Junk. Red first at
    # 869549278 (a 20 point symbol over the box, the Mac's "sparkles", "xmark.bin", "envelope.open"; the 14:59 picture, 005).
    drawn_signs = re.sub(r"//.*", "", files.get("InboxPhoneDrawn.swift", ""))
    signs_ok = (".font(.system(size: InboxDrawn.menuSignFont, weight: PhoneMetrics.groupSignWeight))" in card and "frame(width: InboxDrawn.menuSign, height: InboxDrawn.menuSign)" in card
                and all(w in acts for w in ("symbol: InboxDrawnSigns.read", "symbol: InboxDrawnSigns.why,", "symbol: InboxDrawnSigns.junk,"))
                and 'read = "eye"' in drawn_signs and 'why = "sparkle"' in drawn_signs and 'junk = "exclamationmark.circle"' in drawn_signs)
    # Frame 13 (g1.mjs:12 `inboxTop` with a filter on): the filter key keeps its plain sign; the chip says which filter is on. Red first at
    # 7d1556f53 (a filled blue circle with a filter on; the 14:59 picture, 007).
    top_src = re.sub(r"//.*", "", files.get("InboxPhoneTop.swift", ""))
    r.case("IP-inbox-src.13-filter-key-plain", lambda: ("decrease.circle.fill" not in top_src and 'Image(systemName: "line.3.horizontal.decrease")' in top_src,
                                                         "the filter key's sign is the plain one whatever the filter"))
    # Frame 9 (k.mjs `row`: `em(m.acc)`, never `em(..., "warn")`, which only the accounts pages draw): a mail line's emblem carries no
    # sign-in mark. Red first at b5780574a (an orange dot on Ton Verheyden's emblem, acc-18; the 14:59 picture, 001).
    scr_code = re.sub(r"//.*", "", scr)
    row_mark = ("(accounts.map { ($0.id, InboxPhoneProbe.rowMark($0)) }" in scr_code and "needsAttention: false)" in drawn_signs)
    r.case("IP-inbox-src.9-row-emblem-plain", lambda: (row_mark, "the mail lines' emblems are built with no sign-in mark: %r" % row_mark))
    # Frame 14 (kit.css `.empty .big`): the inbox's empty block draws its sign in the accent on the 72 tint disc and the heavier title, and
    # stands in its room (`room:`); the 8c block keeps no sign. Red first at 29efe1cd8 (a grey bare sign; the 14:59 picture, 008).
    parts = re.sub(r"//.*", "", files.get("InboxPhoneParts.swift", ""))
    badge_ok = (scr_code.count("badge: true, room: emptyRoom)") >= 2 and "room emptyRoom: CGFloat?" in scr_code and "Circle().fill(WhooshPalette.mine)" in parts
                and "frame(width: InboxDrawn.emptyBadge, height: InboxDrawn.emptyBadge)" in parts)
    r.case("IP-inbox-src.14-empty-badge", lambda: (badge_ok, "the empty block's sign on the tint disc, in its room: %r" % badge_ok))
    # Frame 12 (kit.css `.sel5{left:10px;right:10px;height:60px}`): the selection bar 60 tall, 10 from each side. Red first at c278a20f4
    # (52 tall, 16 from each side; the 14:59 picture, 006).
    r.case("IP-inbox-src.12-select-bar-shape", lambda: (".frame(height: InboxDrawn.selectBarHeight)" in parts and ".padding(.horizontal, InboxDrawn.selectBarSide)" in parts,
                                                         "the selection bar's height and sides from the board"))
    # Frames 11 and 14 (kit.css `.peek h6{font:700 18px/1.25}`, `.empty b{font:700 22px/1.2}`): the card's subject and the empty title in the
    # drawn sizes, named in InboxPhoneDrawn.swift. Red first at a04b5b56b (17 and 20 semibold, the phone's scale; lead, 20 Nov: the mock-up wins).
    # Since root/frame 1bdc7df10 the kit holds the 22 bold role (PhoneType.emptyTitle): the badge form names it, and this part defines no
    # 22 title token of its own (one token, one home; lead, 22 Nov).
    sizes = ("TextStyleToken(size: 18, lineHeight: 22.5, weight: .bold" in drawn_signs
             and ".phoneText(InboxDrawn.peekTitle)" in re.sub(r"//.*", "", files.get("InboxPhoneMenu.swift", "")))
    own22 = [f for f, src in files.items() if re.search(r"TextStyleToken\(size: 22\b", re.sub(r"//.*", "", src))]
    kit_empty = "phoneText(badge ? PhoneType.emptyTitle : PhoneType.headline)" in parts and "InboxDrawn.emptyTitle" not in "".join(files.values())
    r.case("IP-inbox-src.11-14-drawn-title-sizes", lambda: (sizes, "the card's subject 18 bold and the empty title 22 bold, from the board: %r" % sizes))
    r.case("IP-inbox-src.14-empty-title-kit-role", lambda: (kit_empty and not own22, "the badge form's title is the kit's PhoneType.emptyTitle %r; own 22 tokens in %s" % (kit_empty, own22)))
    # d.mjs:70 / duo.css `.dhead .dr`: on the closed Duo Select all ends the heading's own line: on the title's baseline, not over it.
    # Red first at 5cb8d8eb3 (about 10 points above the title's baseline: a top-aligned box).
    r.case("IP-inbox-src.12-duo-select-all-on-line", lambda: (".overlay(alignment: Alignment(horizontal: .trailing, vertical: .firstTextBaseline))" in scr_code
                                                               and "syncWords: duoSelect ? \"\" : InboxPhoneLines.headerLine(m)" in scr_code,
                                                               "Select all on the title's baseline, no second count while selecting on the closed Duo"))
    # Round 32, measured on the 16:02 pairs at the mock-up's scale (lead-tools/pair-probe.py):
    # 007: the bar 779.5 to 840 where `.sel5{bottom:42px}` puts it 771.5 to 832 (8 too low: it sat on the safe area); the first key's middle at 48
    #      where `justify-content:space-around;padding:0 8px` puts it at 63 (equal cells);
    # 009: "All done" 17 higher than `.empty`'s middle (the room ended at the safe area, not the phone's edge);
    # 008: the filter menu's top 111.5 and right edge 386 where `.pop{right:12px;top:104px}` reads 107.5 and 389 at this scale; the chip at x 16,
    #      `.fchip{margin:0 18px}` 18.
    over = re.sub(r"//.*", "", files.get("InboxPhoneOverlays.swift", ""))
    r.case("IP-inbox-src.12-select-bar-place", lambda: ("ownSelectBar ? max(InboxDrawn.selectBarBottom - inset, 0) : 0" in scr_code and "static let selectBarBottom: CGFloat = 42" in drawn_signs,
                                                         "the selection bar's bottom 42 above the phone's edge"))
    r.case("IP-inbox-src.12-select-keys-around", lambda: ("InboxSpaceAround(inset: InboxDrawn.selectBarInset) {" in parts and "struct InboxSpaceAround: Layout" in over,
                                                           "the bar's keys at their own width, the room shared around each"))
    r.case("IP-inbox-src.14-empty-room-to-edge", lambda: ("bottom + inset - emptyTop" in scr_code, "the empty block's room runs to the phone's edge"))
    r.case("IP-inbox-src.13-filter-menu-place", lambda: (".padding(.trailing, InboxDrawn.popRight).padding(.top, PhoneMetrics.titleTop)" in over
                                                          and ".padding(.horizontal, InboxDrawn.chipSide)" in parts, "the filter menu 12 from the right on the title's top; the chip 18 in"))
    # The opened Duo keeps this inbox under the open mail beside the list pane's own inbox: an overlay drawn without `onTop` is drawn twice
    # (root/frame 583a9bd62; duopanes-sheet/label-sheet-drawn-once read "expected 1, got 2"). Every overlay or sheet of the screen asks `onTop`.
    gated = ["if onTop { InboxPhoneFilterMenu(", "if onTop { peek(rows) }", "if onTop, let address = state.blockAddress(m)",
             "if state.selecting && state.labelSheet && onTop {", "if searchModel.active && (onTop || searchStaysUnder) {", "state.selecting && onTop && !InboxPhoneKeys.inColumn(frame)"]
    missing = [g for g in gated if g not in scr_code]
    r.case("IP-inbox-src.on-top-overlays", lambda: (not missing and "@Environment(\\.phoneOnTop) private var onTop" in scr_code,
                                                     "overlays not asking onTop: %s" % (missing or "none")))
    # Unit B2 (26 Nov; the lead's film s189: the plain inbox under a mail found by search for the whole back swipe, the results only at the lift): on
    # ONE pane the search's results stay drawn under a page pushed over them, the SAME screen marked covered; the two panes and the upright split keep
    # the onTop rule (this inbox stands there beside the pane's own list). Red first at 2fc64aa87 (the gate was `&& onTop` alone).
    under = ("if searchModel.active && (onTop || searchStaysUnder) {" in scr_code and "SearchPhoneScreen(covered: !onTop)" in scr_code
             and "private var searchStaysUnder: Bool { frame.arrangement != PhoneArrangementRule.twoPanes && frame.arrangement != PhoneArrangementRule.uprightSplit }" in scr_code)
    r.case("IP-inbox-src.search-under-a-page", lambda: (under, "the search's results stay drawn, covered, under a page pushed over them on one pane: %s" % under))
    # A menu card is not a capsule: the selection bar's More card takes the menu's drawn width (InboxMenuWidth.selectionMore = the screen 11
    # card's 262), never PhoneMetrics.undoWidth (the undo capsule's old width, leaving with root/frame 705afaf2d). Red first at c90182af8.
    r.case("IP-inbox-src.12-more-card-width", lambda: ("undoWidth" not in parts and "width: InboxMenuWidth.selectionMore" in parts,
                                                        "the More card's width is a menu width: %r" % ("undoWidth" not in parts)))
    # Frame 9 (k.mjs `filter` in `.ic svg{width:23px}`): the filter sign about 14 points wide, thin; was set at 20 (about 20 wide, heavy).
    r.case("IP-inbox-src.9-filter-sign-size", lambda: (".font(.system(size: InboxDrawn.topFilterSign, weight: .regular))" in top_src
                                                        and "static let topFilterSign: CGFloat = 14" in drawn_signs, "the filter sign at the drawn 14"))
    # The one undo capsule is the frame's (root/frame 991cd36b5, PhoneUndoHost): the screen draws no capsule of its own, the inbox's state is
    # registered as the frame's undo source, and the swipe row and the selection bar note their pane before the act (PhonePanes), so on the
    # opened Duo the capsule shows in the half where the act was taken. Red first at 0d6f0c8e4 (the screen drew its own PhoneCapsule).
    reg = re.sub(r"//.*", "", files.get("InboxPhoneRegistration.swift", ""))
    host_ok = ("PhoneCapsule(" not in scr_code and "PhoneRegistry.setUndoSource(InboxPhoneState.shared)" in reg
               and "extension InboxPhoneState: PhoneUndoSource" in reg
               and "onCommit: { _, action in PhonePanes.shared.noteAct(pane);" in re.sub(r"//.*", "", files.get("InboxPhoneLine.swift", "")) and "Button { PhonePanes.shared.noteAct(pane); act() }" in parts)
    r.case("IP-inbox-src.15-capsule-room-frame-rule", lambda: (host_ok, "the capsule is the frame's, the state its source, the acts note their pane: %r" % host_ok))
    # One writer of the surface word: the router (PhoneRouter.settle, root/frame 791855041). The inbox's screen writes none (its appear
    # wrote iphone-inbox back over the open mail on the opened Duo: surface=iphone-inbox, overlay=iphone-thread). Red first at 12ca17e5e.
    r.case("IP-inbox-src.9-no-surface-write", lambda: (not re.search(r"\bm\.surface\s*=[^=]", scr_code), "the inbox's screen writes no surface word"))
    # The opened Duo's list pane draws its own top (duo.css `.dpl>.top{height:56px;padding-top:12px}`, `.dpl .ttl{height:46px}`) from the
    # frame's three names (root/frame 257b2c08b), no number of this part's own. Red first at b96a1181a (the phone's top in the pane: 6 to 11 high).
    # since root/frame ae9f420b5 the pane's 46 title block is PhoneTitleLine's own: the title's top is paneTopLine alone (no half taken here)
    # unit E1.2 (edge-air, pin moved): the Duo's added top air taken back under the pane's own keys (PhoneHead.airAdded, 0 off the Duo)
    pane_ok = ('pane == "list" ? PhoneMetrics.paneTopLine - PhoneHead.airAdded(frame) : PhoneMetrics.titleTop' in scr_code and "paneTitleBlock" not in scr_code
               and top_src.count('.padding(.top, pane == "list" ? PhoneMetrics.paneTopPad : 0)') == 2)
    r.case("IP-inbox-src.o1-pane-top", lambda: (pane_ok, "the list pane's top from paneTopPad, paneTopLine and paneTitleBlock: %r" % pane_ok))
    # The closed Duo's title line gives way by measure, never by a size per language: three emblems, two, one, "+N" alone, none (the first
    # that fits beside the hidden title and count, InboxPhoneHeadLine). Red first at cdfb66c6a (the emblems laid at the line's end over the count).
    # Since local18 (the Duo in French: two emblems over "31 non lus" from a ViewThatFits fit): the choice is arithmetic on widths measured on
    # hidden copies (InboxHeadFit.shown), mirrored here by head_fit() and run on the measured cases; the Swift rule's lines are read verbatim.
    hl = over[over.find("struct InboxPhoneHeadLine"):]
    rule_lines = ("let besideCount = box - title - (line > 0 ? WhooshSpacing.s10 + line : 0) - gap",
                  "if let k = order.first(where: { (forms[$0] ?? .infinity) <= besideCount }) { return k }",
                  "let besideTitle = box - title - gap", "return order.first { (forms[$0] ?? .infinity) <= besideTitle }",
                  "let order = Array((1...InboxPhoneTop.shownMarks).reversed())", "let gap = WhooshSpacing.s8")
    wired = ("let k = InboxHeadFit.shown(box: box, title: titleW, line: line.isEmpty ? 0 : lineW, forms: forms)" in hl and "ax: false" in hl
             and "ViewThatFits" not in hl and "InboxPhoneHeadLine(title: state.title(m)" in scr_code)
    fit_cases = [((346, 223, 67.7, HEAD_FORMS), 3),            # local18 Duo, French: no emblem after "31 non lus": the count under the title, three
                 ((346, 180, 70, HEAD_FORMS), 2),              # a shorter title and count: two emblems
                 ((346, 260, 90, HEAD_FORMS), 2),              # the count dropped under the title: two beside the title alone
                 ((346, 340, 60, HEAD_FORMS), None),           # nothing fits: none, never over the words
                 ((346, 100, 0, HEAD_FORMS), 3)]               # no count: three
    fit_ok = all(head_fit(*a) == want for a, want in fit_cases)
    give = all(x in hl for x in rule_lines) and wired and fit_ok
    # The lead's order on the closed Duo: "+N" keeps its place while the count can still move. The title line keeps the measured "+N" group's
    # width free (PhoneTitleLine `reserve`, root/frame ca52f23bd, forwarded by PhoneHeader), so the frame drops the count under the title
    # before the emblems would have to go. Red first at 164b5b943 (no reserve: the emblems dropped out while the count stayed).
    # Since local25 (German, Italian, Portuguese: three emblems over the count): the reserve is the DRAWN group's width, handed up by the head
    # line (InboxHeadReserve), so on the frame's own width the count clears the emblems or drops under the title, whatever the copy measured;
    # and the copy's box leaves out the column's safe area.
    reserve_ok = ("reserve: headMarks ? plusWidth + WhooshSpacing.s8 + InboxDrawn.headFitSlack : 0)" in scr_code
                  and scr_code.find(".onPreferenceChange(InboxHeadReserve.self) { plusWidth = $0 }") > scr_code.find("InboxPhoneHeadLine(title: state.title(m)") > 0
                  and ".preference(key: InboxHeadReserve.self, value: k.flatMap { forms[$0] } ?? forms[1] ?? 0)" in hl
                  and "laid(box: frame.space.width - head.insets.leading - head.insets.trailing)" in hl and "GeometryReader" not in hl)
    # The capsule's button and its click are the frame's (iphone-frame.undo.button, root/frame c14670e80): the inbox registers no door of the
    # old id (a click there ran the inbox's global undo, not the shown source's). Red first at f3c979ed3.
    feat = re.sub(r"//.*", "", files.get("InboxPhoneFeature.swift", ""))
    r.case("IP-inbox-src.15-no-own-undo-door", lambda: ('"iphone-inbox.undo.button"' not in feat and '"iphone-frame.undo.button"' not in feat,
                                                         "the inbox registers no undo button door"))
    duo_top_ok = ("InboxPhoneTop.columnHoldsKeys(frame, selecting: state.selecting) || duoSelect ? 0 : titleTop)" in scr_code
                  and "InboxPhoneTop.emblems(accounts, shown: k, tall: false)" in hl
                  and "private var head: PhoneHead { PhoneHead.of(frame, pane: pane) }" in hl and "Text(title).phoneText(head.title).lineLimit(1).fixedSize().hidden()" in hl
                  and ".padding(.top, head.insets.top).padding(.leading, head.insets.leading).padding(.trailing, head.insets.trailing)" in hl)
    r.case("IP-inbox-src.duo-head-frame-numbers", lambda: (duo_top_ok, "closed Duo: no top room of the part's own; the marks' copy laid with the frame's head numbers: %r" % duo_top_ok))
    openrow = re.sub(r"//.*", "", files.get("InboxPhoneOpenRow.swift", ""))
    lit_ok = ("current: InboxPhoneOpenRow.isCurrent(r, beside: beside, in: m))" in re.sub(r"//.*", "", files.get("InboxPhoneCurrentRow.swift", ""))   # unit S6.2: the row's own view reads it (S13.1: its one frame fact)
              and "frame.arrangement == PhoneArrangementRule.twoPanes || frame.arrangement == PhoneArrangementRule.uprightSplit" in openrow
              and "InboxPhoneOpenRow.isCurrent(r, frame: PhoneFrameState.shared.context, in: m)" in files.get("InboxPhoneProbe.swift", ""))
    r.case("IP-inbox-src.o4-open-row-rule", lambda: (lit_ok, "the open mail's row lit on two panes AND upright, one rule for the row and the socket: %r" % lit_ok))
    # The Duo rules, rule 9 (safe-area-task.md:163-167, "never store an inset"; lane/duosystem 54d538fae): every safe inset is read at layout
    # time from a reader; no stored property holds one, and no geometry callback copies one out. Red first on 2c29e611e (safeBottom).
    every = "\n".join(re.sub(r"//.*", "", src) for src in files.values())
    kept = re.findall(r"@State[^\n]*\b(?:safe\w*|\w*[Ii]nset\w*)\b", every) + re.findall(r"onGeometryChange[^\n]*safeAreaInsets", every)
    r.case("IP-inbox-src.duo-no-stored-inset", lambda: (not kept, "stored or copied safe insets: %s" % (kept or "none")))
    # kit.css `.dimmer{background:<scrim>;backdrop-filter:blur(6px)}`: one veil for the menu and the sheets, the palette's scrim over ONE system
    # material (no blur per row); no other bare scrim left in the part. Red first on 9a7fc0349 (a plain scrim: the rows read behind the menu).
    sheets = re.sub(r"//.*", "", files.get("InboxPhoneSheets.swift", ""))
    veil_ok = ("PhoneFrameDim(id: id, close: close)" in sheets
               and 'InboxPhoneVeil(id: "iphone-inbox.peek.close", close: close)' in files.get("InboxPhoneMenu.swift", "")
               and "InboxPhoneVeil(id: closeId, close: close)" in sheets
               and not any("sheetScrim" in re.sub(r"//.*", "", src) for src in files.values()))
    r.case("IP-inbox-src.11-veil-blur", lambda: (veil_ok, "one veil, the frame's one dim (PhoneFrameDim), used by the menu and the sheets; no scrim of the part's own: %r" % veil_ok))
    r.case("IP-inbox-src.9-head-box-on-top", lambda: ("if onTop && !InboxPhoneTop.listHalf(frame) { InboxPhoneHeadBox() }" in scr_code,
                                                       "`iphone-inbox.head` served by the screen on top only (local25: a second copy's box at x -233)"))
    r.case("IP-inbox-src.c1-plus-reserved", lambda: (reserve_ok, "the title line keeps the \"+N\" group's width free: %r" % reserve_ok))
    r.case("IP-inbox-src.c1-head-line-gives-way", lambda: (give, "the title line's emblems give way by measure: %r" % give))
    r.case("IP-inbox-src.11-menu-signs", lambda: (signs_ok, "menu signs: the board's size and the board's eye, spark and alert: %r" % signs_ok))
    # Drawing 11: "Create a rule from this message" drawn whole on two lines, never cut with dots (local8 pair 006: "Create a rule from this...").
    wrap_ok = "phoneText(PhoneType.callout, emphasized: item.on).lineLimit(2).fixedSize(horizontal: false, vertical: true)" in card
    r.case("IP-inbox-src.11-menu-wrap", lambda: (wrap_ok, "menu words on up to two lines, never cut: %r" % wrap_ok))
    # Frame 11 (006, 21 Nov): the menu dims the whole screen; the inbox hands the frame no keys while it is open, so no foot is drawn over the veil.
    keys_src = re.sub(r"//.*", "", files.get("InboxPhoneKeys.swift", ""))
    veil_ok = re.search(r"if state\.peek != nil \{ return nil \}", keys_src) is not None
    r.case("IP-inbox-src.11-veil", lambda: (veil_ok, "keys withheld while the long-press menu is open: %r" % veil_ok))
    # Frame 11: "Create a rule from this message" (the Mac's word, the board's filter sign) between Why here? and Junk, and drawn ONLY when the
    # AI settings part has registered its call (InboxPhoneRuleDoor.open): no dead control.
    door = re.sub(r"//.*", "", files.get("InboxPhoneRuleDoor.swift", ""))
    order = [acts.find(k) for k in ('id: base + "why"', "InboxPhoneRuleDoor.item(r, base: base)", 'id: base + "junk"')]
    rule_ok = ("guard let open, !r.senderAddress.isEmpty else { return nil }" in door and 'Words.text("Create a rule from this message")' in door
               and 'symbol: "line.3.horizontal.decrease"' in door and "static var open: ((_ senderAddress: String) -> Bool)?" in door
               and min(order) >= 0 and order == sorted(order))
    r.case("IP-inbox-src.11-rule-door", lambda: (rule_ok, "rule line gated on the call, placed why < rule < junk %s: %r" % (order, rule_ok)))
    over_src = re.sub(r"//.*", "", files.get("InboxPhoneOverlays.swift", ""))
    gap_ok = re.search(r"let gap = WhooshSpacing\.s8\s*$", over_src, re.M) is not None and "WhooshSpacing.s10 + line" in over_src      # InboxHeadFit: 8 after the count, 10 between title and count
    top_gap = "HStack(spacing: WhooshSpacing.s6) {" in re.sub(r"//.*", "", files.get("InboxPhoneTop.swift", ""))
    r.case("IP-inbox-src.9-head-gap", lambda: (gap_ok and top_gap, "head line: count to emblems at least 8 (%r), '+N' 6 after the last emblem (%r)" % (gap_ok, top_gap)))
    r.case("IP-inbox-src.11-red-acts", lambda: (sorted(red_items) == ["block", "junk"] and red_drawn and "gapBefore: true" in acts,
                                               "red items %s, danger on word and sign %r" % (sorted(red_items), red_drawn)))
    # The header's tabs and the doors `iphone-inbox.tabs.<i>` read ONE list (InboxPhoneLines.tabStrip): index i names one tab for both.
    feat = re.sub(r"//.*", "", files.get("InboxPhoneFeature.swift", ""))
    one = ("for (i, t) in InboxPhoneLines.tabStrip(m).enumerated()" in feat and "let strip = InboxPhoneLines.tabStrip(m)" in scr8
           and "InboxPhoneLines.tabStrip(m).enumerated().map" in re.sub(r"//.*", "", files.get("InboxPhoneProbe.swift", "")))
    r.case("IP-inbox-src.tabs-one-list", lambda: (one, "the header, the doors and the probe read InboxPhoneLines.tabStrip: %r" % one))
    call = 'PhoneRouter.shared.openPart("iphone-add-account")'
    key = '"iphone-inbox.add-account"'
    r.case("IP-inbox-src.add-account-call", lambda: (any(call in t for t in files.values()) and any(key in t for t in files.values()),
                                                     "the key %s calls %s" % (key, call)))
    # Several accounts ticked: a pinned mail stays, as on every account filter of the Mac (J1.4/on-every-account-filter; the test engine's
    # account filter, FixtureCore.swift `!(self.pinned[id] ?? false)`). Red first at e85d3207b (InboxPhoneState.swift:51 dropped it).
    keep = "m.rows.filter { $0.pinned || picked.contains($0.accountId) }"
    r.case("IP-inbox-src.several-keeps-pinned", lambda: (keep in re.sub(r"//.*", "", files.get("InboxPhoneState.swift", "")),
                                                         "InboxPhoneState.rows keeps a pinned row under several ticks: %r" % keep))
    # Unit M2.1: the strip belongs to the inbox views. With a mailbox or a smart folder open (InboxPhoneLines.ownList) the strip is empty, and
    # the head draws the frame's title line alone (InboxPhoneHead): the frame's PhoneHeader keeps its 40 tall strip frame with no tab in it.
    # Red first on 67dbda2d1 (InboxPhoneLines.swift:9 `PinnedTabs.all(m)` for every list; InboxPhoneScreen.swift:50 `PhoneHeader(`).
    lines_src = re.sub(r"//.*", "", files.get("InboxPhoneLines.swift", ""))
    own = "static func ownList(_ m: AppModel) -> Bool { m.mailbox != nil || m.smartFolderId != nil }" in lines_src
    # unit I2.3: the inbox's tabs still come from PinnedTabs.all, now through the value the phone keeps (InboxTabStrip.tabs); a list of its own still has none
    # I2.3 (a): before the job's first names land, PinnedTabs.all itself (`return PinnedTabs.all(m)`); after, its rule on the job's names (InboxTabFacts.tabs)
    strip = ("static func tabStrip(_ m: AppModel) -> [PinnedTab] { ownList(m) ? [] : InboxTabStrip.tabs(m) }" in lines_src and "return PinnedTabs.all(m)" in lines_src)
    head_block = lines_src[lines_src.find("struct InboxPhoneHead: View"):] if "struct InboxPhoneHead: View" in lines_src else ""
    # unit I2.2: the title line alone is drawn `.equatable()` (it runs when its words change); the same title line, alone, with no tab
    alone = re.search(r"if tabs\.isEmpty \{\s*if !tabsOnly \{ PhoneTitleLine\(title: title, line: \(syncWords, \"iphone-inbox\.line\"\), reserve: reserve\)\.equatable\(\) \}", head_block) is not None
    drawn = "InboxPhoneHead(title:" in scr8 and "PhoneHeader(title:" not in scr8
    r.case("IP-inbox-src.m2-mailbox-no-tabs", lambda: (own and strip and alone and drawn,
                                                        "ownList %r; tabStrip empty for it %r; the head draws the title line alone with no tab %r; the screen draws that head %r" % (own, strip, alone, drawn)))
    # Unit M2.2: the line beside a mailbox's title is never the inbox's unread count: line(_:) answers "" for a list of its own before it reads
    # the tab's count (the catalogue holds no words for a mailbox's own count). Red first on 5af583f00 (line(_:) read the tab's unread for every list).
    body = lines_src[lines_src.find("public func line(_ m: AppModel) -> String {"):]
    body = body[:body.find("\n    }\n")]
    at_own, at_count = body.find('if InboxPhoneLines.ownList(m) { return "" }'), body.find("m.counts.tabs.first")
    r.case("IP-inbox-src.m2-mailbox-no-count", lambda: (-1 < at_own < at_count, "the own list's empty line at %d, the tab's count read at %d" % (at_own, at_count)))
    # Unit M2.3: an empty list of its own says the Mac's line "Nothing in %@." named by its title, never the inbox's "Nothing waits for your
    # reply."; the screen and the probe read the one function. Red first on f689d25c9 (InboxPhoneScreen.swift:143, the inbox's words for every list).
    words_fn = 'ownList(m) ? (Words.text("All done"), Words.text("Nothing in %@.", title)) : (Words.text("All done"), Words.text("Nothing waits for your reply."))'
    probe_src = re.sub(r"//.*", "", files.get("InboxPhoneProbe.swift", ""))
    empty_one = (words_fn in lines_src and "let words = InboxPhoneLines.emptyWords(m, title: title)" in scr8
                 and 'PhoneEmpty(symbol: "checkmark", title: words.title, line: words.line, badge: true, room: emptyRoom)' in scr8
                 and "Nothing waits for your reply." not in scr8 and "InboxPhoneLines.emptyWords(m, title: s.title(m))" in probe_src)
    # Ruling M2.10: the shared answer, read on each kind of frame row (none, the phone's, the column's, the closed Duo's foot row) and on a
    # driver that serves no frame row (the page's door, as on the plain phone).
    class _NoFrame:
        def rows(self, ax):
            raise RuntimeError("no rows at %s" % ax)

    class _Column:
        def rows(self, ax):
            return [{"mode": "column", "keys": [composer_doors.KEY["cancel"], composer_doors.KEY["send"]]}]
    got_doors = (composer_doors.door("cancel", {}), composer_doors.door("send", {"mode": "foot", "keys": ["iphone-inbox.key.way-out"]}),
                 composer_doors.door("send", {"mode": "column", "keys": [composer_doors.KEY["cancel"]]}),
                 composer_doors.door("attach", {"foot_key_ids": [composer_doors.KEY["cancel"]]}),
                 composer_doors.door_of(_NoFrame(), "cancel"), composer_doors.door_of(_Column(), "cancel"))
    want_doors = ("iphone-composer.cancel", "iphone-composer.send", "iphone-composer.key.act", "iphone-composer.key.tools.1",
                  "iphone-composer.cancel", "iphone-composer.key.way-out")
    scroll_record_case(r, files)
    press_switch_case(r, files)
    r.case("IP-inbox-src.m2-composer-doors", lambda: (got_doors == want_doors, "composer_doors answers %s (wanted %s)" % (got_doors, want_doors)))
    r.case("IP-inbox-src.m2-empty-words", lambda: (empty_one, "the empty words from InboxPhoneLines.emptyWords in the screen and the probe, the own list's line the Mac's: %r" % empty_one))


def press_switch_case(r, files):
    """UNIT L1.4 (the lead, 26 Nov, round 1 of unit L1): the line's long press goes through the test copy's second switch `--rig-line-press
    off` (PhoneRigLinePress, read beside `--rig-line-swipe`, the test socket only); nothing given: the long press as today; the tap and the
    named action stay; served as `press`. Red first on b3ade78c8 (the long press attached directly)."""
    import re
    scr = re.sub(r"//.*", "", files.get("InboxPhoneScreen.swift", "") + files.get("InboxPhoneLine.swift", ""))   # unit S11.1: the line's own view
    def src(rel):
        try:
            return re.sub(r"//.*", "", open(os.path.join(ROOT, rel), encoding="utf-8").read())
        except OSError:
            return ""
    reg = src("Sources/App/PhoneRegistry.swift")
    ps = reg[reg.find("struct PhoneRigLinePress"):] if "struct PhoneRigLinePress" in reg else ""
    needs = {"the line's press through the switch": ".modifier(PhoneRigLinePress { _ = InboxPhoneActs.openPeek(row: i, in: m) })" in scr
                 and ".onLongPressGesture" not in scr,
             "the switch in the test copy only": 'args.firstIndex(of: "--rig-line-press")' in ps and 'info.environment["WHOOSH_SOCKET_DIR"]' in ps,
             "nothing given: today's long press": 'if PhoneRigLinePress.mode == "off" { content } else { content.onLongPressGesture(perform: action) }' in ps,
             "the tap and the named action stay": ".onTapGesture { if state.selecting" in scr and 'accessibilityAction(named: Text(Words.text("Show actions")))' in scr,
             "served": '"press": PhoneRigLinePress.mode' in src("Sources/Features/SwipesPhone/SwipeTouchCounts.swift")}
    r.case("IP-inbox-src.line-press-switch", lambda: (all(needs.values()), "L1.4: the line's long press behind the test copy's switch (InboxPhoneScreen.swift:176, PhoneRegistry.swift); missing %s"
                                                   % (sorted(k for k, v in needs.items() if not v) or "none")))


def scroll_record_case(r, files):
    """UNIT G1.2 (the lead's gesture measure, 26 Nov): the list's scroll place on `rows iphone-inbox.scroll`, read by ONE onScrollGeometryChange on
    the list's ScrollView (the screen on top only) into a PLAIN store no view reads (no observed value written on a scroll, no timer). Red first
    on 2b6a08761 (no record)."""
    import re
    scr = re.sub(r"//.*", "", files.get("InboxPhoneScreen.swift", ""))
    store = re.sub(r"//.*", "", files.get("InboxPhoneScroll.swift", ""))
    feat = re.sub(r"//.*", "", files.get("InboxPhoneFeature.swift", ""))
    fields = ['scroll_y', 'content_h', 'box_h', 'moves']
    lacks = [f for f in fields if '"%s":' % f not in store]
    readers = scr.count(".onScrollGeometryChange(")
    reads = readers == 1 and "if onTop { InboxPhoneScroll.note(" in scr
    plain = "enum InboxPhoneScroll" in store and not re.search(r"@Observable|@Published|ObservableObject|@State\b|Timer\b|DispatchQueue|Task\s*\{", store)
    served = '"iphone-inbox.scroll": { _ in [InboxPhoneScroll.row] }' in feat
    r.case("IP-inbox-src.scroll-record", lambda: (plain and served and reads and not lacks,
                                               "the scroll record: a plain store %r, served %r, readers on the list %d (the screen on top writes %r), fields missing %s" % (
                                                   plain, served, readers, reads, lacks or "none")))


def judge(ctl, clock, folder=INBOX_DIR, welcome_left=None, core_root=ROOT):
    r = Run(ctl, clock)
    source_cases(r, folder, core_root)
    driven = [screen9, screen11, screen12, ticked_done, reset_ends_select, screen13, screen14, frame14, refusal, several_accounts, several_keeps_pinned, junk_block, peek_place, label_selection, pull_server, mailbox_head, leaving, screen8c]
    if ctl is None:
        for fn in driven:
            r.cases.append((fn.__name__, "NOT JUDGED", "no phone app socket: run it in the rig (docstring)"))
        return r.cases
    surface = welcome_left(ctl) if welcome_left else None
    if surface is not None and surface != S:
        for fn in driven:
            r.cases.append((fn.__name__, "NOT JUDGED", "%s (screen %r)" % (REMEDY_WELCOME, surface)))
        return r.cases
    for fn in driven:
        try:
            fn(r)
        except Exception as e:     # noqa: BLE001 - a step that could not run: its cases are not judged
            r.cases.append((fn.__name__, "NOT JUDGED", "%s: %s" % (type(e).__name__, e)))
    return r.cases


def report(cases):
    for cid, verdict, detail in cases:
        print("%-36s %-10s %s" % (cid, verdict, detail))
    f = sum(1 for c in cases if c[1] == "FAIL")
    u = sum(1 for c in cases if c[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(cases), f, u))
    return 0 if f == 0 and u == 0 and cases else 1


# ---------------------------------------------------------------- the selftest: a stand-in phone that serves the inbox as the drawing says
# Written from the drawing (g1.mjs 9 to 15, g0.mjs 8c), docs/TEST-PLAN.md IP-inbox-1 to 4 and the fixture, never from the app's reply.
LABELS = ["Needs Reply", "Social", "Work", "Work > Clients", "Work > Suppliers"]       # built-in labels first, as the engine lists them
TAB_TITLES = ["Primary", "All", "Needs Reply", "Updates"]
TAB_IDS = ["primary", "all", "needs-reply", "updates"]


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, d):
        self.t += d


class Refused(Exception):
    """The control is not drawn now: the real socket answers ok:false."""


class StandIn:
    def __init__(self, mut):
        self.mut = set(mut)
        self.server_checks, self.refreshed = 0, 1000.0      # unit P2: counted since launch, as the test engine's (a reset keeps them)
        self.reset()

    def has(self, m):
        return m in self.mut

    def reset(self):
        self.mail = [{"id": m["id"], "unread": m["unread"], "pinned": m["pinned"], "account": m["account"], "files": bool(m.get("attachments")),
                      "address": "%s@sender.example" % m["id"], "labels": [], "vip": i < 3, "needs": m["unread"] and i % 2 == 0} for i, m in enumerate(ROWS)]
        self.spam, self.blocked, self.block_ask, self.label_sheet, self.filter_account = set(), set(), None, False, None
        self.tab, self.emptied = "primary", set()
        self.gone, self.undo_stack, self.failure, self.offline, self.no_account = [], [], None, False, False
        self.selecting, self.selected, self.filter, self.filter_menu, self.sel_more, self.peek_id = False, [], None, False, False, None
        self.lang = "system"
        self.surface, self.overlay, self.snoozing = ("mac-main" if self.has("surface-word-stale") else S), None, None
        self.picked, self.mb_mode = [], "mailboxes"
        self.mailbox, self.box_seen = None, False           # unit M2: the mailbox opened from Mailboxes (Sent), None = the inbox views
        self.pull_left = 0                                  # unit P2: reads of the refresh row until the running pull's made-up wait ends

    def visible(self):
        if (self.offline and self.has("list-waits")) or self.no_account:
            return []
        if self.mailbox is not None:
            return []                                       # the stand-in's Sent holds no mail
        if self.tab in self.emptied and not self.has("tab-empty-ignored"):
            return []
        v = [m for m in self.mail if m["id"] not in self.gone and m["id"] not in self.spam]
        if len(self.picked) > 1:
            v = [m for m in v if m["account"] in self.picked or (m["pinned"] and not self.has("several-drops-pinned"))]
        if self.filter == "needs-reply" and not self.has("needs-reply-ignored"):
            v = [m for m in v if m["needs"]]
        if self.filter == "vips" and not self.has("vips-ignored"):
            v = [m for m in v if m["vip"]]
        if self.filter == "this-account" and not self.has("account-ignored"):
            v = [m for m in v if m["account"] == self.filter_account or (m["pinned"] and self.has("account-keeps-pinned"))]
        if self.filter == "unread" and not self.has("chip-shows-all"):
            v = [m for m in v if m["unread"]]
        if self.filter == "with-files" and not self.has("files-keeps-all"):
            v = [m for m in v if m["files"]]
        return v

    def menu(self):
        """The filter menu now: (filter, word, account); This account only names the first shown row's account, absent on an empty list."""
        shown = self.visible()
        acc = "acc-01" if self.has("account-hidden-default") else (shown[0]["account"] if shown else None)
        if self.has("account-row-on-empty") and acc is None:
            acc = "acc-01"
        out = [("unread", "Unread", None), ("needs-reply", "Needs Reply", None), ("with-files", "With files", None), ("vips", "From VIPs", None)]
        if acc is not None:
            out.append(("this-account", "This account only" if self.has("account-row-unnamed") else "Only " + ACCOUNT[acc]["name"], acc))
        return out

    def by_id(self, mid):
        return next(m for m in self.mail if m["id"] == mid)

    def uistate(self):
        return {"surface": self.surface, "overlay": self.overlay}

    def rows(self, ax):
        v = self.visible()
        if ax == S + ".list":
            # a mail open beside the list (two panes, upright split): its row lit; the stand-in holds the first row open there
            beside = (self.has("duo-open") or self.has("duo-upright")) and not self.has("upright-row-unlit")
            return [{"ax": ROW(i) + (".tick" if self.selecting else ""), "id": m["id"], "unread": m["unread"], "pinned": m["pinned"], "account": m["account"],
                     "mark_label": m["address"] if self.has("row-mark-unnamed") else ACCOUNT[m["account"]]["name"], "address": m["address"], "labels": list(m["labels"]), "current": beside and i == 0} for i, m in enumerate(v)]
        if ax == S + ".state":
            sel = len(self.selected)
            named = ACCOUNT[self.filter_account]["name"] if self.filter_account else ""
            lines = {"unread": "Show only unread", "needs-reply": "Show only mail that needs a reply", "vips": "Show only mail from VIPs",
                     "this-account": "Show only " + named, "with-files": "Show only mail with files"}
            menu = self.menu() if self.filter_menu and not self.has("filter-menu-empty") else []
            chips = {"unread": "Unread", "needs-reply": "Needs Reply", "with-files": "With files", "vips": "From VIPs",
                     "this-account": "This account only" if self.has("chip-unnamed") else "Only " + named}
            several = len(self.picked) > 1
            title = ("%d of %d shown" % (len(self.picked), len(ACCOUNT)) if self.has("several-title-count") else SEVERAL_TITLE) if several else (
                "All Inboxes" if self.has("title-capital-i") else TITLE)
            title = SENT if self.mailbox == "sent" and not several else title
            count_gone = self.mailbox is not None and not self.has("mailbox-count-kept")      # unit M2.2: a mailbox's title stands alone
            line = "%d of %d shown" % (len(self.picked), len(ACCOUNT)) if several and not self.has("several-line-unread") else None
            return [{"title": title, "picked": sorted(self.picked),
                     "top_marks": (list(ACCOUNT)[:3] if self.has("emblems-first-three") else list(self.picked)) if self.picked else list(ACCOUNT),
                     "line": line or lines.get(self.filter, ("0 unread" if self.has("zero-line-kept") else "") if self.tab in self.emptied or count_gone else "23 unread"),
                     "selecting": self.selecting, "phone_foot": 874,
                     "block_address": self.by_id(self.block_ask)["address"] if self.block_ask else "",
                     "label_sheet": [] if not (self.selecting and self.label_sheet) or self.has("label-sheet-empty") else list(LABELS),
                     "label_sheet_drawn": ((2 if self.has("label-sheet-twice") else 1) if (self.selecting and self.label_sheet) else 0),
                     "selected_count": sel, "selected_words": ("%d selected" % sel) if self.selecting else "", "filter": self.filter or "",
                     "filter_menu": [w for _f, w, _a in menu], "filter_menu_ids": [S + ".filter." + f for f, _w, _a in menu],
                     "filter_account": self.filter_account or "", "chip": chips.get(self.filter, ""),
                     "selection_more": ["Pin"] if self.sel_more and not self.has("sel-more-empty") else [],
                     "offline": self.offline, "banner": BANNER + (" Last sync 14:2." if self.has("banner-minute-one-digit") else " Last sync 14:02.") if self.offline and not self.has("no-banner") else "",
                     "empty": "no-account" if self.no_account and not self.has("no-account-hidden") else ("" if v else ("" if (self.offline and self.has("empty-hidden-offline")) else
                              "own-list-empty" if self.mailbox and not self.has("mailbox-empty-inbox-words") else "all-done")),
                     "accounts": 0 if self.no_account else len(ACCOUNT), "peek": self.peek_id or "", "rows": len(v),
                     "empty_words": ([] if v or self.no_account else ["All done", SENT_EMPTY_LINE] if self.mailbox and not self.has("mailbox-empty-inbox-words")
                                     else ["All done", "Nothing waits for your reply."]),
                     "header_line": ("31 unread" if self.has("no-account-count-kept") else "") if self.no_account else ("" if count_gone else "23 unread")}]
        if ax == "iphone-thread.why":
            return [{"open": True}] if getattr(self, "why_open", False) else []
        if ax == "iphone-mailboxes.state":
            return [{"mode": self.mb_mode, "picked": sorted(self.picked)}]
        if ax == S + ".tabs":      # unit M2.1: a mailbox's list draws no strip (the broken copies: today's app keeps it, or it stays gone after Sent)
            strip_gone = (self.mailbox is not None and not self.has("mailbox-tabs-kept")) or (self.box_seen and self.has("tabs-lost-after-mailbox"))
            return [] if self.has("tabs-missing") or strip_gone else [{"on": TAB_IDS[i] == self.tab, "id": TAB_IDS[i], "title": t.lower() if (self.has("tab-name-raw") and t == "All") else t}
                                                        for i, t in enumerate(TAB_TITLES)]
        if ax == "iphone-frame.state":
            row = {"top_keys": [S + ".back", S + ".select", S + ".more"] if self.has("top-keys-old") else list(TOP_KEYS), "ground_y": 694, "ground_h": 150,
                   "screen_x": 0, "screen_y": 0, "screen_w": 402, "screen_h": 874, "dim_on": False, "dim_box": [0, 0, 0, 0], "head_y": 0, "head_h": 52, "head_title_y": 2, "head_title_h": 41, "content_y": 0, "content_w": 402, "foot_y": 790, "foot_top_y": 794 if self.has("capsule-on-holder") else 790, "foot_h": 60, "space_h": 778, "space_w": 402, "arrangement": "stack", "mode": "foot", "edge": "", "keys": [], "slots": [], "field_word": "Search or type a command", "field": S + ".key.field"}
            if self.has("duo-upright") or self.has("upright-top-kept") or self.has("upright-title-kept") or self.has("upright-row-unlit"):      # the upright split: the list half below the mail
                row.update(arrangement="upright-split", edge="", mode="foot")
                if not self.has("upright-top-kept") and not self.selecting:
                    row["top_keys"] = []
            if self.has("duo-open") or self.has("two-panes-top-hidden"):      # the opened Duo: two panes, the column holds the MAIL's keys
                row.update(arrangement="two-panes", edge="trailing", mode="column")
                if self.has("two-panes-top-hidden") and not self.selecting:
                    row["top_keys"] = []
            duo = self.closed_duo()
            if duo:      # the column holds the inbox's keys: the top draws none; in select mode Select all alone (InboxPhoneTop)
                room = 12 if self.has("duo-head-room") else 0      # the broken copy: 12 of the part's own above the frame's head (local38)
                row.update(content_y=136, content_w=382, head_y=136 + room, head_h=62, head_title_y=164 + room, head_title_h=22, screen_w=466, screen_h=678)
                row["top_keys"] = [S + ".select.all"] if self.selecting else []
                row["edge"] = "trailing"
                row.update(mode="column", keys=[S + ".key.way-out", S + ".key.tools.0", S + ".key.tools.1", S + ".key.field-key"], slots=["way-out", "tools", "tools", "field-key"])
            if self.selecting:
                if duo and not self.has("duo-select-nil"):
                    row.update(mode="column", keys=list(SELECT_COLUMN), slots=list(SELECT_SLOTS))
                else:
                    row.update(mode="none", keys=[], slots=[], field_word="")
            if self.surface == "iphone-composer" and self.composer_in_column():      # the new message's keys in the column (unit D4)
                row.update(mode="column", keys=[COMPOSER_WAY_OUT, "iphone-composer.key.act"], slots=["way-out", "act"], field="", field_word="")
                return [row]
            if self.peek_id is not None:      # the frame's one dim under the menu: laid over the whole screen
                row.update(dim_on=True, dim_box=[0, 0, 382 if self.has("veil-stops-at-page") else row["screen_w"], row["screen_h"]])
            if self.peek_id is not None and not self.has("peek-foot-kept"):      # the long-press menu's veil: the inbox hands the frame no keys
                row.update(mode="none", keys=[], slots=[], field="", field_word="")
            return [row]
        if ax == "mac-main.splits":
            return [{"title": t} for t in TAB_TITLES]
        if ax == S + ".peek":
            if self.peek_id is None:
                return []
            i = [m["id"] for m in v].index(self.peek_id)
            acts = [a for a in MENU_IDS if not (a == "label" and self.has("label-missing")) and not (a == "rule" and self.has("rule-missing"))]
            row = self.by_id(self.peek_id)
            words = {"reply": "Reply", "archive": "Done" if self.has("menu-says-done") else "Mark done", "snooze": "Snooze", "label": "Label",
                     "pin": PIN_WORD(row["pinned"]), "read": READ_WORD(row["unread"]), "why": "Why here?", "rule": "Create a rule from this message", "junk": "Junk", "block": "Block sender"}
            labels = self.by_id(self.peek_id)["labels"]
            place = "Primary" if self.has("peek-shows-tab") else (labels[0] if labels else ("" if self.has("peek-blank-unlabelled") else "Primary"))
            return [{"id": self.peek_id, "items": ["%s.menu.%s" % (ROW(i), a) for a in acts], "words": [words[a] for a in acts],
                     "place": place, "labels": list(labels), "tab": "Primary"}]
        if ax == S + ".undo":
            return [{"verb": self.undo_stack[-1][0]}] if self.undo_stack and not self.selecting else []
        if ax == S + ".failure":
            return [{"text": self.failure}] if self.failure else []
        if ax == S + ".refresh":
            if self.pull_left > 0:
                self.pull_left -= 1
                if self.pull_left == 0:
                    self.pulled()
            return [{"ax": ax, "refreshed_at": self.refreshed, "pulling": self.pull_left > 0 and not self.has("pull-no-mark"), "server_checks": self.server_checks}]
        raise Refused("rows %s" % ax)

    def pulled(self):
        """The pull's check ended: the test engine's made-up mail is stored, then the list is read again."""
        n = self.server_checks
        self.mail.insert(0, {"id": "pulled-%d" % n, "unread": True, "pinned": False, "account": FIRST_ACCOUNT, "files": False,
                             "address": "news@made-up.example", "labels": [], "vip": False, "needs": False})
        self.refreshed += 1

    def measure(self, ax):
        if self.surface == "iphone-composer" and ax.startswith(S + "."):
            raise Refused("measure %s: the new message covers the inbox" % ax)
        if ax.startswith(S + ".top.mark."):
            i = int(ax.rsplit(".", 1)[1])
            if self.closed_duo() and not self.selecting:      # the closed Duo: the emblems end the title line (two shown, then "+N")
                if self.has("head-plus-alone") and self.lang == "fr":
                    raise Refused("measure %s: nothing drawn" % ax)      # the broken copy: "+N" alone beside the count
                if i >= 2:
                    raise Refused("measure %s: nothing drawn" % ax)
                return {"frame": {"x": 304 + i * 24, "y": 118, "w": 20, "h": 20}}
            step = 18 if self.has("marks-pressed") else 25
            return {"frame": {"x": 16 + i * step, "y": 60, "w": 20, "h": 20}}
        if ax == S + ".peek.close" and self.peek_id is not None:      # the veil: the whole screen (the closed Duo's column included)
            w, h = (466, 678) if self.closed_duo() else (402, 874)
            return {"frame": {"x": 0, "y": 0, "w": 382 if self.has("veil-stops-at-page") else w, "h": h}}
        if ax == S + ".peek.card" and self.peek_id is not None:
            return {"frame": {"x": 14, "y": 96, "w": 374, "h": 145 if self.has("peek-card-short") else PEEK_CARD_H}}
        if ax == S + ".peek.menu" and self.peek_id is not None and not self.has("menu-narrow"):
            y = 96 + 170 + 12 if self.has("peek-menu-under-card") else 96 + PEEK_MENU_BELOW
            return {"frame": {"x": 14, "y": y, "w": MENU_PEEK_W, "h": 400}}
        if ax == S + ".peek.menu" and self.peek_id is not None:
            return {"frame": {"x": 14, "y": 312, "w": 190 if self.has("menu-narrow") else MENU_PEEK_W, "h": 400}}
        if ax == S + ".empty" and not self.visible() and not (self.offline and self.has("empty-hidden-offline")):
            if self.has("empty-at-top"):
                return {"frame": {"x": 16, "y": 300, "w": 370, "h": 120}}
            edge = 840 if self.has("empty-room-screen") else 874      # the broken copy lays the block against the screen's bottom (above the safe area)
            return {"frame": {"x": 0, "y": 230, "w": 402, "h": edge - EMPTY_FOOT - 230}}
        if ax == S + ".banner" and self.offline:
            return {"frame": {"x": 16, "y": 200, "w": 370, "h": 30}}
        if ax == "iphone-inbox.capsule-ground" and self.undo_stack and not self.selecting and self.has("capsule-paper-kept"):
            return {"frame": {"x": 0, "y": 718, "w": 402, "h": 156}}
        upright = self.has("duo-upright") or self.has("upright-top-kept") or self.has("upright-title-kept")
        duo_sel = self.selecting and self.has("duo-closed")      # the closed Duo in select mode: no count beside the heading
        if ax == "iphone-inbox.line" and not self.has("count-line-hidden-by-signin") and (not upright or self.has("upright-title-kept")) and not duo_sel:
            w = 70 if self.lang in ("fr", LONG_TITLE_LANGUAGE) else 60
            closed = self.has("duo-closed") or self.has("head-marks-over-count")
            return {"frame": {"x": 216 if closed else 16, "y": 118 if closed else 120, "w": w, "h": 20}}
        chip_y = 247 if self.has("chip-boxed") else 238      # the chip right under the tabs (238); the broken copy's 44 tall box
        if ax == S + ".filter.chip" and self.filter:
            return {"frame": {"x": 18, "y": chip_y, "w": 80, "h": 24}}
        if ax == S + ".list.line" and self.visible() and not self.has("list-top-line-missing"):
            y = (chip_y + 24 + (20 if self.has("chip-boxed") else CHIP_BELOW)) if self.filter else 238
            return {"frame": {"x": 0, "y": y, "w": 402, "h": 0.5}}
        closed = (self.closed_duo() or self.has("head-marks-over-count")) and not self.has("head-marks-missing")
        if ax == S + ".head.marks" and closed:
            if self.lang in ("fr", LONG_TITLE_LANGUAGE) and self.has("head-marks-over-count"):
                return {"frame": {"x": 230, "y": 108, "w": 110, "h": 41}}      # the 22:3x photograph: the emblems over the count
            if self.has("head-marks-cut"):
                return {"frame": {"x": 300, "y": 108, "w": 120, "h": 41}}
            if self.has("head-meets-in-de") and self.lang == "de":
                return {"frame": {"x": 250, "y": 108, "w": 80, "h": 41}}      # over the count (216 to 276)      # running past the title block's right edge
            if self.has("head-plus-dropped") and self.lang == "fr":
                raise Refused("measure %s: nothing drawn" % ax)      # the broken copy: no group at all where "+N" alone fits
            if self.has("head-marks-tall"):
                return {"frame": {"x": 300, "y": 166, "w": 80, "h": 44}}      # the 44 tap box: 12 into the tabs (198)
            y = 153 if self.has("duo-marks-above-title") else 165      # centred on the frame's title line (head_title 164 to 186)
            return {"frame": {"x": 300, "y": y, "w": 80, "h": 20}}
        if ax == S + ".tabs.0":
            return {"frame": {"x": 18, "y": 198, "w": 70, "h": 40}}
        if ax == S + ".head" and (not upright or self.has("upright-title-kept")) and not self.has("head-box-missing"):
            return {"frame": {"x": 0, "y": 104 if closed else 106, "w": 402, "h": 52}}
        if ax == "iphone-inbox.signin" and self.has("signin-line-kept"):
            return {"frame": {"x": 16, "y": 144, "w": 370, "h": 20}}
        if ax == "iphone-frame.undo" and self.undo_stack and not self.selecting and not self.has("capsule-not-drawn"):
            y = 796 if self.has("capsule-under-foot") else (640 if self.has("capsule-gap-from-fade") else 732)
            return {"frame": {"x": 66, "y": y, "w": 270, "h": 44 if self.has("capsule-old-glass") else 46}}
        if ax in (S + ".select.cancel", S + ".select.all") and self.selecting:
            duo = self.has("duo-closed") or self.has("duo-cancel-twice") or self.has("duo-select-count-kept")
            if ax.endswith(".all") or not duo or self.has("duo-cancel-twice"):
                return {"frame": {"x": 16, "y": 60, "w": 60, "h": 44}}
        if ax == S + ".selection.archive" and self.selecting:
            duo = self.has("duo-closed") or self.has("duo-select-bar") or self.has("duo-select-nil")
            if not duo or self.has("duo-select-bar") or self.has("duo-select-nil"):
                return {"frame": {"x": 16, "y": 790, "w": 74, "h": 52}}
        raise Refused("measure %s: nothing drawn" % ax)

    def core(self, path):
        p = path.split("/")
        if p[0] == "label_assignment":
            return list(self.by_id(p[1])["labels"])
        if p[0] == "message" and p[2] == "spam":
            return p[1] in self.spam
        if p[0] == "block" and p[2] == "blocked":
            return p[1] in self.blocked
        raise Refused("core %s" % path)

    def send(self, verb, *args):
        if verb != "fixture":
            raise Refused(verb)
        if args[0] == "offline":
            self.offline = args[1] == "on"
        elif args[0] == "reset" and self.has("reset-keeps-select"):
            keep = (self.selecting, list(self.selected))
            self.reset()
            self.selecting, self.selected = keep
        elif args[0] == "reset":
            self.reset()
        elif args[0] == "tab-empty":
            self.emptied.add(args[1])
        elif args[0] == "accounts" and args[1] == "none":
            self.no_account = True
        else:
            raise Refused(" ".join(args))

    def leave(self, ids, verb):
        """Mark done or Snooze on mail ids: the row leaves and the capsule comes, or the refused account's mail stays with its name."""
        if any(self.by_id(i)["account"] == REFUSED for i in ids):
            self.failure = "Archive was refused" if self.has("refusal-no-name") else "%s: the mail server refused it" % ACCOUNT[REFUSED]["name"]
            if self.has("refusal-drops-row"):
                self.gone += ids
            return
        if self.offline and self.has("done-waits"):
            return
        self.gone += ids
        if not self.has("no-capsule"):
            self.undo_stack.append((verb, ids))

    def composer_in_column(self):
        """Unit D4: on a Duo the new message hands Cancel and Send to the frame's column."""
        return self.closed_duo() or self.has("duo-open")

    def closed_duo(self):
        return (self.has("duo-closed") or self.has("composer-key-dead") or self.has("veil-stops-at-page") or self.has("head-plus-alone") or self.has("head-marks-cut") or self.has("head-marks-tall") or self.has("head-plus-dropped") or self.has("duo-head-room") or self.has("duo-marks-above-title") or self.has("head-meets-in-de") or self.has("head-marks-over-count") or self.has("duo-select-bar") or self.has("duo-select-nil")
                or self.has("duo-cancel-twice") or self.has("head-marks-missing") or self.has("duo-select-count-kept") or self.has("duo-column-dead"))

    # The closed Duo: the column's keys carry the acts of the phone's own controls, and those controls are NOT drawn (a click on one is refused).
    DUO_KEYS = {".key.way-out": ".back", ".key.tools.0": ".filter", ".key.tools.1": ".select", ".key.field-key": "compose"}
    DUO_SELECT_KEYS = {".key.way-out": ".select.cancel", ".key.act": ".selection.archive", ".key.tools.0": ".selection.snooze",
                       ".key.tools.1": ".selection.label", ".key.bar": ".selection.more", ".key.bar.read": ".selection.read"}

    def click(self, ax):
        if not self.closed_duo():
            return self._click(ax)
        fs = self.rows("iphone-frame.state")[0]
        rest = ax[len(S):] if ax.startswith(S + ".") else None
        if rest is not None and rest.startswith(".key."):
            table = self.DUO_SELECT_KEYS if self.selecting else self.DUO_KEYS
            drawn = rest in table and (ax in fs.get("keys", []) or (rest == ".key.bar.read" and S + ".key.bar" in fs.get("keys", [])))
            if not drawn or self.has("duo-column-dead"):
                raise Refused(ax)
            if table[rest] == "compose":
                self.surface = "iphone-composer"
                return
            return self._click(S + table[rest])
        if rest in self.DUO_KEYS.values() and not self.selecting or rest in self.DUO_SELECT_KEYS.values() and self.selecting:
            raise Refused(ax)      # the phone's own control, not drawn on the closed Duo
        return self._click(ax)

    def _click(self, ax):
        if ax == S + ".list.pull":
            if self.has("pull-store-only"):
                self.refreshed += 1
                return
            if self.pull_left == 0:                         # a pull while one runs joins it
                self.server_checks += 2 if self.has("pull-checks-twice") else 1
                self.pull_left = 3
            return
        if ax.startswith("iphone-settings.language."):
            self.lang = ax.rsplit(".", 1)[1]
            return
        v = self.visible()
        r = ax[len(S) + 1:] if ax.startswith(S + ".") else ax
        if r.startswith("list.row."):
            i, act = r[len("list.row."):].split(".", 1)
            i = int(i)
            if i >= len(v):
                raise Refused(ax)
            m = v[i]
            if act == "press":
                if self.selecting:
                    raise Refused(ax)
                if not self.has("peek-not-opened"):
                    self.peek_id = m["id"]
                return
            if act == "tick":
                if not self.selecting:
                    raise Refused(ax)
                if not self.has("no-tick"):
                    self.selected = [x for x in self.selected if x != m["id"]] if m["id"] in self.selected else self.selected + [m["id"]]
                return
            if act.startswith("menu."):
                if self.peek_id != m["id"]:
                    raise Refused(ax)
                a = act[len("menu."):]
                if a == "label" and self.has("label-missing"):
                    raise Refused(ax)
                self.peek_id = None
                if a == "pin" and not self.has("menu-pin-noop"):
                    m["pinned"] = not m["pinned"]
                elif a == "read" and not self.has("menu-read-noop"):
                    m["unread"] = not m["unread"]
                elif a == "snooze" and not self.has("menu-snooze-noop"):
                    self.snoozing = m["id"]
                elif a == "archive":
                    self.leave([m["id"]], "Marked done")
                elif a == "reply" and not self.has("reply-noop"):
                    self.surface = "iphone-composer"
                elif a == "label" and not self.has("label-noop"):
                    self.overlay = "iphone-label-picker"
                elif a == "why" and not self.has("why-noop"):
                    self.surface, self.why_open = "iphone-thread", True
                elif a == "junk" and not self.has("junk-noop"):
                    self.spam.add(m["id"])
                    if not self.has("junk-no-capsule"):
                        self.undo_stack.append((JUNK_VERB, [m["id"]]))
                elif a == "block":
                    if self.has("block-at-once"):
                        self.blocked.add(m["address"])
                    if not self.has("block-no-confirm"):
                        self.block_ask = m["id"]
                return
            raise Refused(ax)
        if ax == "iphone-swipe-row.snooze.tomorrow":
            if self.snoozing is None:
                raise Refused(ax)
            self.leave([self.snoozing], "Snoozed")
            self.snoozing = None
            return
        if ax == "iphone-thread.back":
            if self.surface != "iphone-thread":
                raise Refused(ax)
            self.surface, self.why_open = S, False
            return
        if ax == "iphone-composer.cancel":      # the page's Cancel: refused on a Duo (ComposerPhoneFeature.swift:90 drops the page's doors there)
            if self.surface != "iphone-composer" or self.composer_in_column():
                raise Refused(ax)
            self.surface = S
            return
        if ax == COMPOSER_WAY_OUT:              # the column's Cancel of the new message on a Duo (ComposerPhoneKeys.swift:65)
            if self.surface != "iphone-composer" or not self.composer_in_column():
                raise Refused(ax)
            if not self.has("composer-key-dead"):
                self.surface = S
            return
        if r in ("block.confirm", "block.cancel", "block.cancel-dim"):
            if self.block_ask is None:
                raise Refused(ax)
            addr = self.by_id(self.block_ask)["address"]
            if (r == "block.confirm" and not self.has("block-confirm-noop")) or (r == "block.cancel" and self.has("block-cancel-blocks")):
                self.blocked.add(addr)
            if not (r == "block.cancel-dim" and self.has("block-dim-stays")):
                self.block_ask = None
            return
        if r == "label.close":
            if not self.label_sheet:
                raise Refused(ax)
            if not self.has("label-close-stays"):
                self.label_sheet = False
            return
        if r.startswith("label.row."):
            if not (self.selecting and self.label_sheet):
                raise Refused(ax)
            name = LABELS[int(r.rsplit(".", 1)[1])].split(" > ")[-1]
            ids = [m["id"] for m in v if m["id"] in self.selected]
            for i in ids[:1] if self.has("label-one-mail") else ids:
                self.by_id(i)["labels"].append(name)
                if name in TAB_TITLES or name == "Social":
                    self.gone.append(i)          # a split tab's label re-files the mail into that tab
            self.selecting, self.selected, self.label_sheet = False, [], False
            return
        if r == "peek.close":
            if self.peek_id is None:
                raise Refused(ax)
            if not self.has("peek-stays"):
                self.peek_id = None
            return
        if r == "select":
            if self.selecting:
                raise Refused(ax)
            self.selecting, self.selected = True, []
            return
        if r == "select.cancel":
            if not self.has("cancel-stays"):
                self.selecting, self.selected = False, []
            return
        if r == "select.all":
            self.selected = [m["id"] for m in v[:1]] if self.has("select-all-partial") else [m["id"] for m in v]
            return
        if r.startswith("selection."):
            if not self.selecting or not self.selected:
                raise Refused(ax)
            ids = [m["id"] for m in v if m["id"] in self.selected]
            what = r[len("selection."):]
            if what == "label":
                self.label_sheet = True
                return
            if what == "more":
                self.sel_more = not self.sel_more
                return
            if what == "more.pin":
                if not self.sel_more:
                    raise Refused(ax)
                if not self.has("sel-pin-noop"):
                    for i in ids:
                        self.by_id(i)["pinned"] = True
            elif what == "read":
                if not self.has("sel-read-noop"):
                    to = not all(self.by_id(i)["unread"] for i in ids)
                    for i in ids:
                        self.by_id(i)["unread"] = to
            elif what == "archive":
                self.leave([m["id"] for m in v[:3]] if self.has("acts-on-first-rows") else ids, "Marked done")
            elif what == "snooze":
                if not self.has("sel-snooze-noop"):
                    self.leave(ids, "Snoozed")
            self.selecting, self.selected, self.sel_more = False, [], False
            return
        if ax == UNDO_BUTTON:
            if not self.undo_stack:
                raise Refused(ax)
            verb, ids = self.undo_stack.pop()
            if not self.has("undo-wrong"):
                self.gone = [g for g in self.gone if g not in ids]
            if verb == JUNK_VERB and not self.has("junk-undo-noop"):
                self.spam -= set(ids)
            return
        if r == "filter":
            self.filter_menu = not self.filter_menu
            return
        if r.startswith("filter.") and r != "filter.chip":
            hit = [c for c in self.menu() if c[0] == r[len("filter."):]]
            if not self.filter_menu or self.has("filter-menu-empty") or not hit:
                raise Refused(ax)
            self.filter, self.filter_account, self.filter_menu = hit[0][0], hit[0][2], False
            return
        if r == "filter.chip":
            if self.filter is None:
                raise Refused(ax)
            if not self.has("chip-stays"):
                self.filter, self.filter_account = None, None
            return
        if r.startswith("tabs."):
            self.tab = TAB_IDS[int(r.split(".")[1])]
            return
        if ax == S + ".back":
            if self.selecting:
                raise Refused(ax)
            self.surface = "iphone-mailboxes"
            return
        if ax == "iphone-mailboxes.chip.more":
            if self.surface != "iphone-mailboxes":
                raise Refused(ax)
            self.mb_mode = "accounts"
            return
        if ax.startswith("iphone-mailboxes.account.") and ax.endswith(".tick"):
            if self.mb_mode != "accounts":
                raise Refused(ax)
            a = ax[len("iphone-mailboxes.account."):-len(".tick")]
            self.picked = [x for x in self.picked if x != a] if a in self.picked else self.picked + [a]
            return
        if ax == "iphone-mailboxes.all":      # the All inboxes row (the door the inbox registers, InboxPhoneRegistration)
            if self.surface != "iphone-mailboxes":
                raise Refused(ax)
            self.surface, self.mb_mode, self.mailbox = S, "mailboxes", None
            return
        if ax == SENT_DOOR:                    # the Sent row: the list shows the mailbox (SidebarState.showInList), titled by its name
            if self.surface != "iphone-mailboxes" or self.mb_mode != "mailboxes":
                raise Refused(ax)
            self.surface, self.mailbox, self.box_seen = S, "sent", True
            return
        if ax == "iphone-mailboxes.show-selected":
            if self.mb_mode != "accounts" or not self.picked:
                raise Refused(ax)
            self.surface, self.mb_mode = S, "mailboxes"
            return
        if r == "add-account":
            if not self.no_account:
                raise Refused(ax)
            if not self.has("add-account-noop"):
                self.surface = "iphone-add-account"
            return
        raise Refused(ax)


SRC_MUTANTS = {
    "src-inner-stack": ("InboxPhoneScreen.swift", None, "\nstruct InboxPhoneExtra: View { var body: some View { NavigationStack { EmptyView() } } }\n"),
    "src-mac-sentence": ("InboxPhoneParts.swift", None, '\nlet inboxPhoneMacLine = Words.text("Open Whoosh on your Mac")\n'),
    "src-tab-name-from-fixture": ("InboxPhoneScreen.swift", None, '\nfunc inboxPhoneTabWord(_ m: AppModel, _ id: String) -> String { m.host.fixture?.tabName(id) ?? id }\n'),
    "src-top-glass": ("InboxPhoneTop.swift", None, "\nlet inboxPhoneTopGlass = Text(\"Select\").whooshGlass(in: Capsule())\n"),
    "src-double-fade": ("InboxPhoneScreen.swift", "if ownSelectBar { InboxPhoneSelectGround(", "InboxPhoneSelectGround("),
    "src-press-past-the-switch": ("InboxPhoneLine.swift", ".modifier(PhoneRigLinePress { _ = InboxPhoneActs.openPeek(row: i, in: m) })",
                                  ".onLongPressGesture { _ = InboxPhoneActs.openPeek(row: i, in: m) }"),
    "src-scroll-every-screen": ("InboxPhoneScreen.swift", "if onTop { InboxPhoneScroll.note(", "do { InboxPhoneScroll.note("),
    "src-select-nil": ("InboxPhoneKeys.swift", "if state.selecting { return inColumn(PhoneFrameState.shared.context) ? selection(state) : nil }",
                       "if state.selecting { return nil }"),
    "src-select-done-filled": ("InboxPhoneKeys.swift", "word: SwipeAction.archive.title, tone: .accent)", "word: SwipeAction.archive.title, prominent: true)"),
    "src-select-ground-short": ("InboxPhoneScreen.swift", "phoneFoot: bottom + inset)", "phoneFoot: bottom)"),
    "src-select-bar-low": ("InboxPhoneScreen.swift", "ownSelectBar ? max(InboxDrawn.selectBarBottom - inset, 0) : 0", "0"),
    "src-select-keys-cells": ("InboxPhoneParts.swift", "InboxSpaceAround(inset: InboxDrawn.selectBarInset) {", "HStack(spacing: 0) {"),
    "src-empty-room-short": ("InboxPhoneScreen.swift", "bottom + inset - emptyTop", "bottom - emptyTop"),
    "src-filter-menu-place": ("InboxPhoneOverlays.swift", ".padding(.trailing, InboxDrawn.popRight).padding(.top, PhoneMetrics.titleTop)",
                              ".padding(.trailing, PhoneMetrics.gutter).padding(.top, PhoneMetrics.titleTop + WhooshSpacing.s4)"),
    "src-chip-gutter": ("InboxPhoneParts.swift", ".padding(.horizontal, InboxDrawn.chipSide)", ".padding(.horizontal, PhoneMetrics.gutter)"),
    "src-select-fade": ("InboxPhoneOverlays.swift", "PhoneGround.list(scheme)\n                .frame(height: phoneFoot - barTop)",
                        "LinearGradient(colors: [PhoneGround.list(scheme).opacity(0), PhoneGround.list(scheme)], startPoint: .top, endPoint: .bottom)\n                .frame(height: PhoneMetrics.edgeFade)"),
    "src-bar-black": ("InboxPhoneParts.swift", 'let first = id == "iphone-inbox.selection.archive"', "let first = false"),
    "src-menu-flat": ("InboxPhoneMenu.swift", ".shadow(color: WhooshGlass.Lift.shadow", ".overlay(Color.clear).brightness(0).id(WhooshGlass.Lift.shadow"),
    "src-chip-grey": ("InboxPhoneParts.swift", "Capsule().fill(WhooshPalette.mine)", "Capsule().fill(PhoneGround.trackFill)"),
    "src-banner-two-lines": ("InboxPhoneParts.swift", ".lineLimit(1).truncationMode(.tail)\n            Spacer(minLength: 0)", ".fixedSize(horizontal: false, vertical: true)\n            Spacer(minLength: 0)"),
    "src-8c-tray": ("InboxPhoneScreen.swift", "PhoneEmpty(symbol: nil, title:", "PhoneEmpty(symbol: \"tray\", title:"),
    "src-junk-black": ("InboxPhoneActs.swift", "symbol: InboxDrawnSigns.junk, red: true, gapBefore: true", "symbol: InboxDrawnSigns.junk, gapBefore: true"),
    "src-filter-key-filled": ("InboxPhoneTop.swift", 'Image(systemName: "line.3.horizontal.decrease")',
                              'Image(systemName: state.filter == nil ? "line.3.horizontal.decrease" : "line.3.horizontal.decrease.circle.fill")'),
    "src-row-sign-in-mark": ("InboxPhoneScreen.swift", "accounts.map { ($0.id, InboxPhoneProbe.rowMark($0)) }", "accounts.map { ($0.id, $0) }"),
    "src-empty-bare-sign": ("InboxPhoneParts.swift", ".background(Circle().fill(WhooshPalette.mine))", ""),
    "src-select-bar-old": ("InboxPhoneParts.swift", ".frame(height: InboxDrawn.selectBarHeight)", ".frame(height: PhoneMetrics.barButton)"),
    "src-title-sizes-scale": ("InboxPhoneMenu.swift", ".phoneText(InboxDrawn.peekTitle)", ".phoneText(PhoneType.headline)"),
    "src-duo-select-all-high": ("InboxPhoneScreen.swift", ".overlay(alignment: Alignment(horizontal: .trailing, vertical: .firstTextBaseline))", ".overlay(alignment: .topTrailing)"),
    "src-label-sheet-twice": ("InboxPhoneScreen.swift", "if state.selecting && state.labelSheet && onTop {", "if state.selecting && state.labelSheet {"),
    "src-search-gone-under-a-page": ("InboxPhoneScreen.swift", "if searchModel.active && (onTop || searchStaysUnder) {", "if searchModel.active && onTop {"),
    "src-more-card-capsule": ("InboxPhoneParts.swift", "InboxMenuCard(items: InboxPhoneActs.selectionMore(in: m), width: InboxMenuWidth.selectionMore, ax: \"iphone-inbox.selection.more.menu\")",
                              "InboxMenuCard(items: InboxPhoneActs.selectionMore(in: m)).frame(maxWidth: PhoneMetrics.undoWidth)"),
    "src-filter-sign-big": ("InboxPhoneTop.swift", ".font(.system(size: InboxDrawn.topFilterSign, weight: .regular))", ".font(.system(size: PhoneType.title3.size))"),
    "src-capsule-own-block": ("InboxPhoneScreen.swift", None, "\nlet inboxPhoneOwnCapsule = PhoneCapsule(state: InboxPhoneState.shared) {}\n"),
    "src-undo-unregistered": ("InboxPhoneRegistration.swift", "        PhoneRegistry.setUndoSource(InboxPhoneState.shared)\n", ""),
    "src-swipe-pane-unnoted": ("InboxPhoneLine.swift", "PhonePanes.shared.noteAct(pane); SwipeCommit.run(", "SwipeCommit.run("),
    "src-surface-write": ("InboxPhoneScreen.swift", None, "\nfunc inboxPhoneTakeWord(_ m: AppModel) { m.surface = \"iphone-inbox\" }\n"),
    "src-pane-top-phone": ("InboxPhoneScreen.swift", 'pane == "list" ? PhoneMetrics.paneTopLine - PhoneHead.airAdded(frame) : PhoneMetrics.titleTop', "PhoneMetrics.titleTop"),
    "src-pane-block-twice": ("InboxPhoneScreen.swift", 'pane == "list" ? PhoneMetrics.paneTopLine - PhoneHead.airAdded(frame) : PhoneMetrics.titleTop',
                             'pane == "list" ? PhoneMetrics.paneTopLine - (PhoneMetrics.titleBlock - PhoneMetrics.paneTitleBlock) / 2 : PhoneMetrics.titleTop'),
    "src-head-line-fixed": ("InboxPhoneOverlays.swift", "let k = InboxHeadFit.shown(box: box, title: titleW, line: line.isEmpty ? 0 : lineW, forms: forms)", "let k = Optional(InboxPhoneTop.shownMarks)"),
    "src-head-fit-ignores-count": ("InboxPhoneOverlays.swift", "let besideCount = box - title - (line > 0 ? WhooshSpacing.s10 + line : 0) - gap", "let besideCount = box - title - gap"),
    "src-no-reserve": ("InboxPhoneScreen.swift", "reserve: headMarks ? plusWidth + WhooshSpacing.s8 + InboxDrawn.headFitSlack : 0)", "reserve: 0)"),
    "src-reserve-plus-only": ("InboxPhoneOverlays.swift", "value: k.flatMap { forms[$0] } ?? forms[1] ?? 0)", "value: forms[0] ?? 0)"),
    "src-box-reader": ("InboxPhoneOverlays.swift", "if !accounts.isEmpty { laid(box: frame.space.width - head.insets.leading - head.insets.trailing) }", "if !accounts.isEmpty { GeometryReader { g in laid(box: g.size.width - g.safeAreaInsets.leading - g.safeAreaInsets.trailing - head.insets.leading - head.insets.trailing) } }"),
    "src-stored-inset": ("InboxPhoneScreen.swift", "    @State private var emptyTop: CGFloat = 0", "    @State private var safeBottom: CGFloat = 0\n    @State private var emptyTop: CGFloat = 0"),
    "src-inset-kept-by-reader": ("InboxPhoneScreen.swift", "        .onChange(of: bottom + inset, initial: true)", "        .onGeometryChange(for: CGFloat.self) { $0.safeAreaInsets.bottom } action: { state.phoneFoot = $0 }\n        .onChange(of: bottom + inset, initial: true)"),
    "src-head-box-any-copy": ("InboxPhoneScreen.swift", "if onTop && !InboxPhoneTop.listHalf(frame) { InboxPhoneHeadBox() }", "if !InboxPhoneTop.listHalf(frame) { InboxPhoneHeadBox() }"),
    "src-empty-title-own": ("InboxPhoneParts.swift", "phoneText(badge ? PhoneType.emptyTitle : PhoneType.headline)", "phoneText(badge ? InboxDrawn.emptyTitle : PhoneType.headline)"),
    "src-empty-title-22-token": ("InboxPhoneDrawn.swift", "    static let chipSide: CGFloat = 18", "    static let chipSide: CGFloat = 18\n    static let bigEmpty = TextStyleToken(size: 22, lineHeight: 26.4, weight: .bold, emphasis: .bold, tracking: 0, monospaced: false)"),
    "src-duo-top-room": ("InboxPhoneScreen.swift", "InboxPhoneTop.columnHoldsKeys(frame, selecting: state.selecting) || duoSelect ? 0 : titleTop)", "InboxPhoneTop.columnHoldsKeys(frame, selecting: state.selecting) || duoSelect ? WhooshSpacing.s12 : titleTop)"),
    "src-head-phone-font": ("InboxPhoneOverlays.swift", "Text(title).phoneText(head.title).lineLimit(1).fixedSize().hidden()", "Text(title).phoneText(PhoneType.largeTitle).lineLimit(1).fixedSize().hidden()"),
    "src-reserve-read-before": ("InboxPhoneScreen.swift", "                        // Select all ends the title line", "                        .onPreferenceChange(InboxHeadReserve.self) { plusWidth = $0 }\n                        // Select all ends the title line"),
    "src-head-marks-tall": ("InboxPhoneOverlays.swift", "InboxPhoneTop.emblems(accounts, shown: k, tall: false)", "InboxPhoneTop.emblems(accounts, shown: k)"),
    "src-head-plus-alone": ("InboxPhoneOverlays.swift", "let order = Array((1...InboxPhoneTop.shownMarks).reversed())", "let order = Array((0...InboxPhoneTop.shownMarks).reversed())"),
    "src-open-row-two-panes-only": ("InboxPhoneOpenRow.swift", "frame.arrangement == PhoneArrangementRule.twoPanes || frame.arrangement == PhoneArrangementRule.uprightSplit", "frame.arrangement == PhoneArrangementRule.twoPanes"),
    "src-veil-own-scrim": ("InboxPhoneSheets.swift", "PhoneFrameDim(id: id, close: close)", "Rectangle().fill(WhooshPalette.sheetScrim).ignoresSafeArea().onTapGesture(perform: close)"),
    "src-head-drops-plus": ("InboxPhoneOverlays.swift", "return order.first { (forms[$0] ?? .infinity) <= besideTitle }", "return nil"),
    "src-head-no-slack": ("InboxPhoneScreen.swift", "plusWidth + WhooshSpacing.s8 + InboxDrawn.headFitSlack : 0)", "plusWidth + WhooshSpacing.s8 : 0)"),
    "src-menu-one-line": ("InboxPhoneMenu.swift", "phoneText(PhoneType.callout, emphasized: item.on).lineLimit(2).fixedSize(horizontal: false, vertical: true)", "phoneText(PhoneType.callout, emphasized: item.on).lineLimit(1)"),
    "src-frame-button-in-part": ("InboxPhoneFeature.swift", '"iphone-inbox.list.refresh": { m in state.refresh(m); return true },',
                                 '"iphone-frame.undo.button": { m in state.undoLast(m) },\n            "iphone-inbox.list.refresh": { m in state.refresh(m); return true },'),
    "src-own-undo-door": ("InboxPhoneFeature.swift", '"iphone-inbox.list.refresh": { m in state.refresh(m); return true },',
                          '"iphone-inbox.undo.button": { m in state.undoLast(m) },\n            "iphone-inbox.list.refresh": { m in state.refresh(m); return true },'),
    "src-menu-sign-thin": ("InboxPhoneMenu.swift", "weight: PhoneMetrics.groupSignWeight))", "weight: .regular))"),
    "src-peek-foot-kept": ("InboxPhoneKeys.swift", "if state.peek != nil { return nil }", ""),
    "src-rule-always": ("InboxPhoneRuleDoor.swift", "guard let open, !r.senderAddress.isEmpty else { return nil }", "let open = InboxPhoneRuleDoor.open ?? { _ in false }"),
    "src-rule-dropped": ("InboxPhoneActs.swift", "] + [InboxPhoneRuleDoor.item(r, base: base)].compactMap { $0 } + [", ""),
    "head-gap-spaced": ("InboxPhoneOverlays.swift", "let gap = WhooshSpacing.s8", "let gap = WhooshSpacing.s8 + WhooshSpacing.s20"),
    "src-menu-sign-big": ("InboxPhoneMenu.swift", ".font(.system(size: InboxDrawn.menuSignFont, weight: PhoneMetrics.groupSignWeight))", ".font(.system(size: PhoneType.title3.size, weight: .regular))"),
    "src-menu-signs-mac": ("InboxPhoneActs.swift", "symbol: InboxDrawnSigns.why,", "symbol: \"sparkles\","),
    "src-tabs-reordered": ("InboxPhoneFeature.swift", "for (i, t) in InboxPhoneLines.tabStrip(m).enumerated()", "for (i, t) in InboxPhoneLines.tabStrip(m).reversed().enumerated()"),
    "src-add-account-call": ("InboxPhoneProbe.swift", 'PhoneRouter.shared.openPart("iphone-add-account")', "false"),
    "src-mailbox-tabs-kept": ("InboxPhoneLines.swift", "ownList(m) ? [] : InboxTabStrip.tabs(m)", "InboxTabStrip.tabs(m)"),   # unit I2.3: the same broken copy on the kept value
    "src-mailbox-strip-room": ("InboxPhoneScreen.swift", "InboxPhoneHead(title:", "PhoneHeader(title:"),
    "src-mailbox-count-kept": ("InboxPhoneLines.swift", '        if InboxPhoneLines.ownList(m) { return "" }\n', ""),
    "src-mailbox-empty-inbox-words": ("InboxPhoneLines.swift", 'ownList(m) ? (Words.text("All done"), Words.text("Nothing in %@.", title)) :', 'ownList(m) ? (Words.text("All done"), Words.text("Nothing waits for your reply.")) :'),
    "src-several-drops-pinned": ("InboxPhoneState.swift", "m.rows.filter { $0.pinned || picked.contains($0.accountId) }", "m.rows.filter { picked.contains($0.accountId) }"),
    "src-pull-store-only": ("InboxPhoneScreen.swift", ".refreshable { await state.pull(m) }", ".refreshable { state.refresh(m) }"),
    "src-pull-no-server": ("InboxPhoneState.swift", "let task = Task.detached { _ = core.checkServerNow(accountIds: ids) }", "let task = Task.detached { _ = (core, ids) }"),
    "src-pull-on-main": ("InboxPhoneState.swift", "let task = Task.detached { _ = core.checkServerNow(accountIds: ids) }",
                         "_ = core.checkServerNow(accountIds: ids)\n        let task = Task.detached { _ = ids }"),
    "src-pull-not-awaited": ("InboxPhoneState.swift", "        await task.value\n        pullTask = nil\n        pulling = false\n        refresh(m)\n",
                             "        refresh(m)\n        await task.value\n        pullTask = nil\n        pulling = false\n"),
}


# Ruling P2.8's broken copies: each changes one file of SERVER_CALL_FILES (path from ROOT) in a copy of the four.
CORE_MUTANTS = {
    "core-interface-async": ("core/crates/contracts/src/command.rs", "    fn check_server_now(&self, account_ids: Vec<String>)",
                             "    async fn check_server_now(&self, account_ids: Vec<String>)"),
    "core-trait-async-trait": ("core/crates/contracts/src/command.rs", "#[uniffi::export(with_foreign)]\npub trait WhooshCore",
                               "#[uniffi::export(with_foreign)]\n#[async_trait::async_trait]\npub trait WhooshCore"),
    "core-engine-async": ("core/crates/engine/src/rust_core.rs", "    fn check_server_now(&self, account_ids: Vec<String>)",
                          "    async fn check_server_now(&self, account_ids: Vec<String>)"),
    "core-twin-async": ("Sources/CoreBridge/FixtureServerCheck.swift", "public func checkServerNow(accountIds: [String]) -> [ServerCheckAnswer]",
                        "public func checkServerNow(accountIds: [String]) async -> [ServerCheckAnswer]"),
    "core-default-async": ("Sources/CoreBridge/WhooshCoreDefaults.swift", "func checkServerNow(accountIds: [String]) -> [ServerCheckAnswer]",
                           "func checkServerNow(accountIds: [String]) async -> [ServerCheckAnswer]"),
}


def mutated_core_root(name):
    rel_m, old, new = CORE_MUTANTS[name]
    d = tempfile.mkdtemp(prefix="inboxphone-core-mutant-")
    for rel, _lang, _holder in SERVER_CALL_FILES:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            text = f.read()
        if rel == rel_m:
            if old not in text:
                raise RuntimeError("mutant %s: %r not found in %s" % (name, old, rel))
            text = text.replace(old, new)
        os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
        with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
            f.write(text)
    return d


def mutated_folder(name):
    fname, old, new = SRC_MUTANTS[name]
    d = tempfile.mkdtemp(prefix="inboxphone-mutant-")
    for f in os.listdir(INBOX_DIR):
        if f.endswith(".swift"):
            shutil.copy(os.path.join(INBOX_DIR, f), d)
    p = os.path.join(d, fname)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    if old is not None and old not in text:
        raise RuntimeError("mutant %s: %r not found in %s" % (name, old, fname))
    text = text + new if old is None else text.replace(old, new)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return d


def standin_run(mut=(), folder=INBOX_DIR, core_root=ROOT):
    phone = StandIn(mut)
    welcome = (lambda c: "iphone-welcome-accounts") if "welcome-stays" in mut else (lambda c: S)
    return {cid: verdict for cid, verdict, _d in judge(phone, FakeClock(), folder=folder, welcome_left=welcome, core_root=core_root)}


def selftest():
    table = [[p.strip() for p in line[len("# MUT "):].split("|")] for line in open(os.path.abspath(__file__), encoding="utf-8") if line.startswith("# MUT ")]
    clean = standin_run()
    duo = standin_run(("duo-closed",)).get("IP-inbox-1.12-select-keys")      # the same case, clean, in the closed Duo's arrangement
    clean["IP-inbox-1.12-select-keys (closed Duo)"] = duo
    clean["IP-inbox-1.12-cancel-once (closed Duo)"] = standin_run(("duo-closed",)).get("IP-inbox-1.12-cancel-once")
    clean["IP-inbox-1.9-top-in-two-panes (opened Duo)"] = standin_run(("duo-open",)).get("IP-inbox-1.9-top-in-two-panes")
    clean["IP-inbox-1.12-duo-head (closed Duo)"] = standin_run(("duo-closed",)).get("IP-inbox-1.12-duo-head")
    clean["IP-inbox-1.9-head-line-clear (closed Duo)"] = standin_run(("duo-closed",)).get("IP-inbox-1.9-head-line-clear")
    clean["IP-inbox-1.9-head-marks (closed Duo)"] = standin_run(("duo-closed",)).get("IP-inbox-1.9-head-marks")
    clean["IP-inbox-1.9-upright-list-half (upright split)"] = standin_run(("duo-upright",)).get("IP-inbox-1.9-upright-list-half")
    clean["IP-inbox-1.o4-open-row-lit (upright split)"] = standin_run(("duo-upright",)).get("IP-inbox-1.o4-open-row-lit")
    clean["IP-inbox-1.o4-open-row-lit (opened Duo)"] = standin_run(("duo-open",)).get("IP-inbox-1.o4-open-row-lit")
    # the whole check on the closed Duo (the lead's proof run uses the real Duo device too, 21 Nov): every driven case passes there
    for cid, v in standin_run(("duo-closed",)).items():
        if not cid.startswith("IP-inbox-src"):
            clean["%s (closed Duo)" % cid] = v
    bad = sorted(c for c, v in clean.items() if v != "PASS")
    for cid, v in sorted(clean.items()):
        print("clean  %-36s %s" % (cid, v))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        folder = mutated_folder(name) if name in SRC_MUTANTS else INBOX_DIR
        core_root = mutated_core_root(name) if name in CORE_MUTANTS else ROOT
        try:
            res = standin_run((name,), folder, core_root)
        finally:
            if folder != INBOX_DIR:
                shutil.rmtree(folder, ignore_errors=True)
            if core_root != ROOT:
                shutil.rmtree(core_root, ignore_errors=True)
        if name == "welcome-stays":
            red = all(v == "NOT JUDGED" for c, v in res.items() if not c.startswith("IP-inbox-src")) and not any(c.startswith("IP-inbox-1.") for c in res)
        else:
            red = res.get(case) == "FAIL"
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED"))
        if not red:
            missed.append(name)
    print("clean: %d cases, %d not green %s; %d mutants, %d not seen red %s" % (len(clean), len(bad), bad, len(table), len(missed), missed))
    f = len(bad) + len(missed)
    print("%d checks, %d failed, 0 not judged" % (len(clean) + len(table), f))
    return 0 if f == 0 and table else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    from lib.ctl import Ctl, CouldNotDrive
    from lib.phonestart import leave_welcome
    try:
        ctl = Ctl().connect()
    except CouldNotDrive as e:
        sys.stderr.write("not driven: %s\n" % e)
        ctl = None
    return report(judge(ctl, Clock, welcome_left=leave_welcome))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
