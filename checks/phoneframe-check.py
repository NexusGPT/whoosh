#!/usr/bin/env python3
"""The phone's frame (IP-phoneframe-1 to 3, docs/TEST-PLAN.md; todo mobile-frame-space, docs/lanes/iphone-plan.json).

Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR) and reads the app's own words and frames:
  rows iphone-frame.state   the space, the arrangement, the column's edge, the keys as drawn (Sources/Features/PhoneFrame/PhoneFrameFeature.swift)
  rows iphone-frame.undo    the undo capsule's outline share while it is up
  measure <key ax id>       each key's drawn frame (global points; divided by the frame's scale)
Which launch is judged comes from the app's own state row (an edge resolved: the closed Duo) and RIG_APP_ARGS, or --space WxH / --edge E /
--place own|foot / --system-column N on the command line:
  no size, no edge                   IP-phoneframe-1 (foot bar, sizes, taps, the whole phrase, the microphone, the foot's ground) and -3 (undo)
  an edge (the system's, or --vertical-bar-edge in a test copy), placement `own`: the app keeps the whole space; the keys stand beyond it,
                                     in the system's column (or the --system-column stand-in), from the frame's first-key place down (one rule: under the system's block plus 10, the ledger's DUO_COLUMN_KEYS_TOP_PT closed and DUO_COLUMN_KEYS_TOP_OPEN_PT opened); the field ends
                                     at the app's end; Compose level with it
  an edge, placement `foot`          the phone's foot bar: three keys in one row, none beyond the app's box
  --layout-space, no edge            the keys stay in the foot bar (the edge is never inferred from a size)
  any --layout-space                 the arrangement the space holds (466x678 stack, 951x669 two-panes; others by PANE_* of docs/CONSTANTS.md)
Source cases run on every launch and with no app: no Duo size typed in the frame, no NavigationStack, bars placed as bar content, the edge
resolved from the system and the input only, the column's ground the one each screen draws (SCREEN_GROUNDS).
A launch with --system-column is a STAND-IN: the frame masks the app at the stand-in column, the real system insets it, so its pictures cut
text the Duo wraps whole. Its report says so (case IP-phoneframe-2.standin-not-duo and a PICTURES line); read the real Duo's pictures. The picture of each screen is the lead's to read (docs/lanes/phoneframe.md lists its words).
Self-test: python3 checks/phoneframe-check.py --selftest   (a stand-in phone: clean is green; every mutant below turns its case red)
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import os
import re
import shlex
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
sys.path.append(os.path.join(ROOT, "checks", "iphone", "lib"))
import composer_doors  # noqa: E402  unit M2.10: the new message's doors as a person has them
FRAME_DIR = os.path.join(ROOT, "Sources", "Features", "PhoneFrame")
SURFACE = "iphone-inbox"
KEY = lambda slot: "%s.key.%s" % (SURFACE, slot)
PHRASE = "Search or type a command"                                    # the field's word (catalogue key; the app speaks English in the rig)
NAMED_SPACES = {"466x678": "stack", "951x669": "two-panes"}          # docs/TEST-PLAN.md IP-phoneframe-2
COLUMN_RANK = {"way-out": 0, "act": 1, "tools": 2, "space": 3, "bar": 4, "field-key": 5}
MIN_W, MIN_H = 56, 60                                                 # the acceptance's target floor (docs/lanes/iphone-plan.json)
def stack_settle_s():
    """The stack's own settle time (PhoneStackPace.settleMs, read from the source): a system write of the shorter path within it after a push is the
    system's stale copy and is dropped by design (K14 to K19), so a test's system Back waits it out first, plus one step."""
    p = os.path.join(ROOT, "Sources", "App", "PhoneStackPace.swift")
    m = re.search(r"static let settleMs = (\d+)", open(p, encoding="utf-8").read()) if os.path.exists(p) else None
    return (int(m.group(1)) if m else 450) / 1000.0


WAIT_S, STEP_S = 5.0, 0.1                                             # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md)
# The screens whose ground stands beside the system's column, with the file that draws it edge to edge (`PhoneGround.<x>.ignoresSafeArea()`).
SCREEN_GROUNDS = [("iphone-inbox", "InboxPhone/InboxPhoneScreen.swift"), ("iphone-thread", "ThreadPhone/ThreadPhoneScreen.swift"),
                  ("iphone-mailboxes", "MailboxesPhone/MailboxesPhone.swift"), ("iphone-settings", "SettingsPhone/SettingsPhoneHome.swift"),
                  ("iphone-labels-contacts", "LabelsPhone/LabelsListPhone.swift")]
STANDIN_WORDS = ("PICTURES OF THIS LAUNCH ARE NOT THE DUO: the stand-in column (--system-column) masks the app, the real system insets it, "
                 "so text cut at the stand-in edge is the stand-in's; read the real closed Duo's pictures")
TOP_KEYS = ["iphone-inbox.back", "iphone-inbox.select", "iphone-inbox.filter"]   # the inbox's top keys (InboxPhoneTop.ids, InboxPhone/InboxPhoneTop.swift)
SELECT = KEY("tools") + ".1"                                                     # Select, under Filter in the column (the inbox's set)
MB_SETTINGS = "iphone-mailboxes.key.field-key"                                   # the Mailboxes foot's Settings key (MailboxesPhoneKeys)
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md) or fix journeys/lib/phonestart.py"

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT scale-ok-when-shrunk   | IP-phoneframe-0.scale-label | the row says scale_ok true for a box shrunk inside an iPhone window (the stand-in's pictures read as the Duo's)
# MUT signs-at-title3       | IP-phoneframe-1.sign-boxes      | the foot keys' and the field's signs at the title size, 20 (the pictures of build 8359395b7)
# MUT held-page-popped      | IP-phoneframe-5.held-page        | during a send's count the system's back pops the new message (the hold rule not read)
# MUT rest-scale-after-cancel | IP-phoneframe-5.cancel-keeps-scale | after a reply's Cancel the frame keeps the rest size's scale (0.68): the app shrunk at the top left
# MUT two-cards             | IP-phoneframe-5.reply-motion       | two cards drawn on a frame of the opening (films q4, frame 9)
# MUT card-waits             | IP-phoneframe-5.reply-motion       | the card's first frame 180 ms after the press (waiting for the keyboard's start)
# MUT foot-late              | IP-phoneframe-5.reply-motion       | after Cancel the foot comes back only after the card has gone (4 to 5 frames of a footless mail)
# MUT kept-while-going-down  | IP-phoneframe-5.send-key-kept      | the kept box follows the tools line down with the keyboard after the send (60 below the press, wave-w4)
# MUT send-key-forgotten     | IP-phoneframe-5.send-key-kept      | after the send the reply's Send key's box is gone with the page (the wave starts at the corner, films q2)
# MUT no-stack-wave          | IP-phoneframe-5.reply-send-waves   | a reply's send on the stack form starts no wave (no phone screen fired the stage, wave-w1)
# MUT one-screen-asks-the-side | IP-phoneframe-5.one-screen-mailboxes | on one screen Show Mailboxes asks the side pane's hook and keeps the path
# MUT send-card-fades            | IP-phoneframe-5.send-cut | at a send the card still closes with its movement behind the wave (wave-w8 w3)
# MUT cancel-cut                 | IP-phoneframe-5.send-cut | Cancel closes in one commit too: its movement lost
# MUT boxes-of-the-last-arrangement | IP-phoneframe-6.boxes-after-panes | after the opened Duo and back the keys serve the opened arrangement's boxes (wave-w10, hinge-x18)
# MUT foot-gone-at-the-press     | IP-phoneframe-5.foot-until-covered | the foot hidden at the press while the card is not yet drawn over it (motion-q12)
# MUT page-follows-the-shrunk-box | IP-phoneframe-5.held-page-under-cover | the page under the reply follows the stack's shrunk box: held 0, the paper's box shorter (q13)
# MUT hand-at-first-frame      | IP-phoneframe-5.foot-waits-for-content | the foot's keys pass to the card and the foot hides at the card's first frame, its content not drawn (q14)
# MUT pane-writes-the-foot-box  | IP-phoneframe-6.one-foot-box    | on two panes the list pane's bar writes the frame's foot box (the last writer wins)
# MUT held-page-shifted       | IP-phoneframe-5.held-page-under-cover | the held page placed by the shrunk box, not by its top: 100 higher with the reply open (q15)
# MUT behind-scale-kept        | IP-phoneframe-0.behind-scale-at-rest | the page under a reply stays at 0.96 after the reply left (local57: 18 read 17.3)
# MUT ambient-not-drawn        | IP-phoneframe-0.ambient-everywhere | an arrangement draws no ambient view: the hinge reader missing outside the side panes (upright-u5)
# MUT keys-follow-the-word      | IP-phoneframe-5.foot-owner         | the bar's keys follow the surface word at the press (footSurface returns topSurface): the reply's keys before the card (q13)
# MUT card-jumps                 | IP-phoneframe-5.reply-rise-seen | the card drawn at one top: no rise seen (motion-q8 of c9fd49eb4)
# MUT card-narrower-while-rising | IP-phoneframe-5.reply-rise | the card narrower than the page while it rises: "Reply" and "Cancel" cut at its edge (motion-q6)
# MUT hint-travels               | IP-phoneframe-5.reply-rise | a second hint drawn while the card rises (the field's words carried over the To line, motion-q6)
# MUT page-up-while-listening | IP-phoneframe-5.reply-page-top | the reply's page stands 7 higher while listening (reply-device.log, the real closed Duo)
# MUT card-a-scale-too-small | IP-phoneframe-5.reply-card-whole | in a scaled space the card is a scale's share of its half (the half-folded pose of 1fce27de8)
# MUT card-ends-on-the-field | IP-phoneframe-5.reply-card-whole | the reply's card at rest ends on the raised field, 8 above the keyboard's top, mail under it (build 2da45e552: 62 to 538, the keyboard 546)
# MUT card-cut-at-the-head  | IP-phoneframe-5.reply-card-whole  | the reply's card at rest ends at the body's first line, the mail under it (films m14 of 50225c280)
# MUT capsule-over-the-holder | IP-phoneframe-4.capsule-after-done | the closed Duo: the capsule stands 12 above the foot row's holder, 8 above the drawn row
# MUT scroll-lost          | IP-phoneframe-6.one-stack-scroll | the open mail's scroll place is lost across the opening and back (a page built again)
# MUT focus-lost           | IP-phoneframe-6.one-stack-focus  | the reply's text field loses its focus across the opening and back
# MUT stack-rebuilt        | IP-phoneframe-6.one-stack        | the arrangement's change throws the stack away and builds a new one (the owner's black frame at the Duo's opening)
# MUT thread-link-at-10      | IP-phoneframe-1.thread-link-place | the open mail's top line padded gutter less 6 (pair 049: the chevron at 11)
# MUT late-dismissal-taken   | IP-phoneframe-5.same-sheet-again | the first composer's late dismissal closes the second (PhoneRouter.sheetDismissed by equality)
# MUT capsule-in-the-other-half | IP-phoneframe-4.capsule-after-done | the opened Duo: Done taken in the mail's half, the capsule drawn in the list's half
# MUT edge-without-column    | IP-phoneframe-2.space-is-input | a bar edge with no system column keeps nothing beside the app: the keys stand over the list and the field
# MUT older-note-shown       | IP-phoneframe-4.two-sources       | with two sources the capsule shows the older note (the inbox's) over the newer send
# MUT screen-bottom-at-the-safe-line | IP-phoneframe-2.field-inset | `screen_bottom` read on the home area's line, not the screen's edge (the device's -4 of the 20:38 build)
# MUT capsule-under-the-field | IP-phoneframe-4.capsule-after-done | the closed Duo keeps no room above its field: the capsule at the screen's bottom (20 Nov)
# MUT no-capsule-after-done  | IP-phoneframe-4.capsule-after-done | Done on the open mail files it and no capsule shows
# MUT new-mail-key-removed   | IP-phoneframe-1.foot-keys      | InboxKeys.set drops the field-key key (PhoneFrameRegistration.swift)
# MUT act-removed            | IP-phoneframe-1.tap-way-out    | the way-out key's action is `{}` (PhoneFrameRegistration.swift)
# MUT word-not-the-stack     | IP-phoneframe-1.word-is-the-stack | the screen word stays the inbox's while the stack opened the mail (RootView's literal word, the Duo picture)
# MUT no-stack-word          | IP-phoneframe-1.word-is-the-stack | the state row serves no stack_word (PhoneFrameFeature.swift)
# MUT target-under-size      | IP-phoneframe-1.target-sizes   | PhoneFrameKeyButton's minHeight is PhoneMetrics.barButton (PhoneFrameBars.swift)
# MUT foot-on-the-safe-line  | IP-phoneframe-1.foot-drawn-place | the phone's foot ends on the home area's line (34 from the bottom), not looks.css `.bar{bottom:42px}`
# MUT top-link-at-8          | IP-phoneframe-1.top-link-place | the top line's leading padding 8, not looks.css `.top{padding-left:16px}` (the pairs 053, 093: the chevron at 9)
# MUT bar-in-the-screen      | IP-phoneframe-1.at-foot        | the bar drawn as a layer at the top of the screen (an overlay, not bar content)
# MUT field-opens-nothing    | IP-phoneframe-1.tap-field      | the field's action is `{}`
# MUT compose-opens-nothing  | IP-phoneframe-1.tap-field-key  | the field-key's action is `{}`
# MUT space-from-device      | IP-phoneframe-2.space-is-input | PhoneFrame ignores --layout-space and lays out in the device's size
# MUT edge-from-width        | IP-phoneframe-2.no-edge-foot   | PhoneBarEdge.resolve answers .trailing when space.width < space.height (and source case src-edge)
# MUT column-out-of-order    | IP-phoneframe-2.column-order   | PhoneKeySlot.columnOrder puts .fieldKey before .tools
# MUT field-upright          | IP-phoneframe-2.field-at-foot  | the field drawn as a key of the column
# MUT keys-in-app            | IP-phoneframe-2.own-keys-beyond | red 2: `own` draws the keys inside the app's space (the round-2 `beside` column, or safeAreaBar(edge: .trailing))
# MUT two-panes-missing      | IP-phoneframe-2.arrangement    | PhoneArrangementRule answers stack for every space (the arrangement keyed on the device width 402)
# MUT outline-static         | IP-phoneframe-3.outline-half   | PhoneUndoOutline.fraction returns 1
# MUT no-capsule             | IP-phoneframe-3.outline-full   | a swipe shows no capsule
# MUT capsule-stays          | IP-phoneframe-3.gone           | the capsule stays after its window
# MUT welcome-stays          | (every driven case NOT JUDGED) | the app cannot leave the welcome
# MUT field-phrase-cut       | IP-phoneframe-1.field-whole    | red 1 F1: the phrase drawn narrower than its own width (on the app: PhoneType.callout at 22 pt, or the round-1 foot)
# MUT mic-missing            | IP-phoneframe-1.tap-mic        | red 1 F4: InboxKeys.set registers no fieldAccessory
# MUT app-beside-column      | IP-phoneframe-2.own-app-full   | red 2: the app laid beside a column of ours (the round-2 HStack): it keeps less than the space it got
# MUT field-under-column     | IP-phoneframe-2.field-ends-before-column | red 1 F3: the foot field reaches into the system's column
# MUT column-words-touch    | IP-phoneframe-2.column-room    | a key's word reaches the next key: the real Duo (15:48), Snooze's word 9 from More where duo.css draws `.k{margin-top:10px}`
# MUT field-in-a-taller-row  | IP-phoneframe-2.field-inset    | the closed Duo's field 52 tall centred in a 60 row (the real Duo, 15:48), not duo.css `.dfld{height:54px}`
# MUT field-on-the-safe-edge | IP-phoneframe-2.field-inset   | the closed Duo's field ends on the safe edge (34 from the screen's bottom), not duo.css `.dfld{bottom:30px}`
# MUT field-phone-inset      | IP-phoneframe-2.field-inset    | the closed Duo's field at the phone foot's 10 on both sides, not duo.css `.dfld` 16 (E2.1) and 4 (the real Duo, 15:48)
# MUT keys-centred          | IP-phoneframe-2.own-keys-axis  | red 2: the keys centred in the column, not on the system's axis (no DUO_COLUMN_KEY_TRAIL_PT room)
# MUT keys-under-signs       | IP-phoneframe-2.own-keys-top   | red 2: the first key starts at the column's top, over the system's clock (no first-key place under the system's block)
# MUT place-input-ignored    | IP-phoneframe-2.place          | red 2: --duo-column foot read as own (PhoneDuoColumn.place returns the default)
# MUT foot-key-in-column     | IP-phoneframe-2.foot-in-app    | red 2: under `foot`, Compose drawn in the system's column
# MUT no-foot-ground         | IP-phoneframe-1.foot-ground    | red 2 F5: no paper under the foot (the round-2 bar: list text shows under the field)
# MUT src-bare-ignore        | IP-phoneframe-src.no-inset-read | red 2: a bare ignoresSafeArea() or a read of safeAreaInsets in a PhoneFrame file (selftest copies the folder)
# MUT compose-above-field    | IP-phoneframe-2.field-key-level | red 1 F3: the field's key drawn last in the column, above the foot
# MUT layer-widens-app       | IP-phoneframe-2.own-keys-axis  | red 3.3: the keys' layer asks for more than the app's width (the round-2 HStack: spacer + keys); the app is shifted, the keys pass the screen's edge
# MUT src-phrase-shrunk      | IP-phoneframe-src.field-cut-clear | the field's phrase shrinks below its type to fit (lead, 20 Nov: never smaller than the field's type)
# MUT src-phrase-cut-mid     | IP-phoneframe-src.field-cut-clear | the phrase cut in its middle, not ended with dots
# MUT src-foot-narrowed      | IP-phoneframe-src.field-cut-clear | the foot's outer inset back at 6 (the round-1 narrowing), not the drawn 10
# MUT src-no-mask            | IP-phoneframe-src.app-masked   | red 3.5: the `.mask` line removed from PhoneFrame.swift (selftest copies the folder)
# MUT ground-after-compose   | IP-phoneframe-1.foot-ground    | red 4 F2: the field measured after the Compose tap, with the composer over the inbox (0 elements walked)
# MUT column-white           | IP-phoneframe-2.column-ground  | red 4 F1: the frame fills the system's column with the list ground on every screen (white beside grey Mailboxes)
# MUT standin-column-unread  | IP-phoneframe-2.standin-not-duo | red 4 F3: the app runs a stand-in launch without the stand-in column, so its pictures are not even the stand-in's
# MUT src-column-white       | IP-phoneframe-src.column-ground | red 4 F1: PhoneFrame.swift's ground is PhoneGround.list again, not the screen's (selftest copies the folder)
# MUT src-ground-undeclared  | IP-phoneframe-src.column-ground | red 4 F1: Mailboxes' grouped ground not declared in PhoneFrameRegistration.swift (selftest copies the folder)
# MUT top-twice              | IP-phoneframe-2.top-once       | red 5: on the closed Duo in `own` the inbox still draws back, Select and the three dots at the top beside the column's keys
# MUT top-hidden-everywhere  | IP-phoneframe-1.top-kept       | red 5: the top keys hidden on the phone too (only the closed Duo in `own` loses them)
# MUT settings-unreachable   | IP-phoneframe-2.settings-from-column | red 5: with the top keys gone, the column's Mailboxes key leads to a Mailboxes screen with no Settings key
# MUT src-literal            | IP-phoneframe-src.literals     | the literal 466 typed in a PhoneFrame file (selftest copies the folder)
# MUT src-edge-from-size     | IP-phoneframe-src.edge         | PhoneBarEdge.resolve reads space.width (selftest copies the folder)
# MUT src-inner-stack        | IP-phoneframe-src.one-stack    | a NavigationStack( opened in a PhoneFrame file (selftest copies the folder)
# MUT src-bar-as-layer       | IP-phoneframe-src.bar-content  | safeAreaBar(edge: removed from PhoneFootBar.swift (selftest copies the folder)
# MUT lookup-full            | IP-phoneframe-7.lookup-cheap   | the click lookup builds every feature's table at every click (the full scan; app: WHOOSH_LOOKUP_FULL=1 in a test copy)
# MUT lookup-wrong           | IP-phoneframe-7.lookup-agrees  | the lookup's memory answers its first place for a first component, held or not (app: WHOOSH_LOOKUP_WRONG=1 in a test copy)
# MUT door-slow              | IP-phoneframe-7.lookup-agrees  | FL1 part 1: the lookup door answers in 30 s, past the socket's 5 s; seen when the case is JUDGED (its own limit) and its text gives each click's seconds
# MUT door-hangs             | IP-phoneframe-8.focus-of       | FL1 part 2: the door answers 20 s past its own limit (DOOR_LIMIT_S, 480 since FR2c; was 200 s past 180); seen when lookup-agrees is not judged with its wait said, and the next case is JUDGED (no request went into the busy app)
# MUT outside-fails          | IP-phoneframe-outside.duo_cases | FL1 part 2: a `measure` outside any case times out (the 23 Nov traceback); seen when one NOT JUDGED line names it and the report ends with its totals line
# MUT focus-of-empty         | IP-phoneframe-8.focus-of       | `find_focus_of` stays "" while the search's field holds the keyboard (the field's own surface not served)
# MUT focus-of-kept          | IP-phoneframe-8.focus-of       | `find_focus_of` keeps the search's word after the field let the keyboard go (the focus flag not read)
# MUT system-block-missing   | IP-phoneframe-0.system-block-served | ruling K1.1: no row `iphone-frame.system-block` (the build of d8b92f1d0: Whoosh reads nothing of the system's block)
# MUT system-block-unread    | IP-phoneframe-0.system-block-served | ruling K1.1: the row is served but the system was never read (`read` false, no region, no status bar frame)
# MUT system-block-top-apart | IP-phoneframe-0.system-block-served | ruling K1.1: the row's `keys_top` is not the top the frame draws (the state row's), or its source word is neither system nor constant
# MUT system-block-lists-apart | IP-phoneframe-0.system-block-served | ruling K1.1: one region list shorter than the others (a region served without its margins)
# MUT system-block-safe-unsaid | IP-phoneframe-0.system-block-served | the lead's answer of 13:2x: the derived safe box served without `safe_source` boxes
# MUT top-typed              | IP-phoneframe-2.first-key-under-the-system-block | ruling K1.2: the first key stays at the typed 161 whatever the block (the build of cfb400274; the hidden Duo's block ends at 174)
# MUT top-plus-gap           | IP-phoneframe-2.first-key-under-the-system-block | ruling K1.2 b: the closed screen's top is the block's end plus 10 (the gap the ruling took out of the sum)
# MUT opened-own-end         | IP-phoneframe-2.opened-column-keeps-the-closed-height | ruling K1.2 c: the opened column takes its own block's end (124), not the closed top last read
# MUT grows-with-movement    | IP-phoneframe-2.first-key-follows-a-change | ruling K1.2 e: a growing block moves the keys with a movement: a served frame stands the key inside the block
# MUT top-stays-after-change | IP-phoneframe-2.first-key-follows-a-change | ruling K1.2 e: the block grows while the screen stands and the key keeps its place
# MUT column-drawn-unsaid    | IP-phoneframe-2.column-drawn-said | FR2 C: the state row's column_drawn false while the column stands (the field read from `keys`, not from what is drawn)
# MUT constant-forgotten     | IP-phoneframe-2.no-system-block-keeps-the-constant | ruling K1.2 d: no region reported and the keys keep the last block's end, not DUO_COLUMN_KEYS_TOP_PT
# MUT src-top-typed          | IP-phoneframe-src.column-top-follows | ruling K1.2: PhoneFrame.swift hands the column the typed constant (selftest copies the folder)
# MUT src-strip-no-reread    | IP-phoneframe-src.column-top-follows | ruling K1.2 f: the strip view's layout does not read the block again (selftest copies the folder)
# MUT src-top-on-a-timer     | IP-phoneframe-src.column-top-follows | ruling K1.2 f: the top read again by a display link, not in layout (selftest copies the folder)
# MUT src-inactive-used      | IP-phoneframe-src.column-top-follows | ruling K1.2 a: the block taken from inactive regions too (selftest copies the folder)
# MUT src-pass-nests         | IP-phoneframe-src.block-read-once | ruling K1.4 a: a pass asked during a pass runs inside it (the opened Duo's crash on d9a126166) (selftest copies the folder)
# MUT src-strip-added-again  | IP-phoneframe-src.block-read-once | ruling K1.4 b: keepStrip adds or moves the strip when it already stands in place (selftest copies the folder)
# MUT src-no-system-block    | IP-phoneframe-src.system-block-served | ruling K1.1: the row `iphone-frame.system-block` not registered in PhoneFrameFeature.swift (selftest copies the folder)
# MUT src-block-active-only  | IP-phoneframe-src.system-block-served | ruling K1.1: the regions read without `.includeInactive` (selftest copies the folder)
# MUT src-block-on-a-timer   | IP-phoneframe-src.system-block-served | bar 5: the block read on a timer, not in layout (selftest copies the folder)
# MUT rest-unread            | IP-phoneframe-2.first-key-at-the-block-at-rest | ruling K1.5 (the lead's probes on 8932210e0 with 584169bfc): no event of the app asks a pass at rest, the key stays at DUO_COLUMN_KEYS_TOP_PT until a row is served or a door clicked
# MUT src-no-constraint-reread | IP-phoneframe-src.block-read-on-events | ruling K1.5 b final: the strip's updateConstraints reads the regions but runs no pass (selftest copies the folder)


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


# FL1 (the lead's order, 30 Nov; 14 device logs from 23 Nov end on `measure ('iphone-inbox.key.way-out',): timed out` and no totals line):
# no request goes into a busy app. After any request that times out, the check waits until the app answers a cheap read again (`uistate`),
# at most RECOVER_LIMIT_S. FL2: the timed-out request's late reply is read and dropped by journeys/lib/ctl.py itself (Ctl.send, OWED_WAIT_S)
# before any next request, for every check; the cheap read here is such a next request, asked again until the app answers.
RECOVER_LIMIT_S, RECOVER_STEP_S = 300.0, 0.5
GUARDED = ("send", "click", "rows", "measure", "uistate", "type", "key", "winframes", "core", "shot")


class Waits:
    """What the guard did: each wait after a timeout (the request, the seconds, answered or not), and why no request is sent any more."""
    def __init__(self):
        self.log, self.dead, self.raw = [], "", {}


def timed_out(e):
    return "timed out" in str(e)


def guard(ctl, clock):
    """FL1: every request method of `ctl` (the app's Ctl or the stand-in) is wrapped on the object itself: a timeout is followed by the wait for
    the app (`recover`), then raised as before. The object stays itself (an isinstance check still sees a Ctl)."""
    if ctl is None or getattr(ctl, "_guard", None) is not None:
        return ctl
    w = Waits()
    ctl._guard = w
    for name in GUARDED:
        f = getattr(ctl, name, None)
        if callable(f):
            w.raw[name] = f
            setattr(ctl, name, _guarded(ctl, clock, w, name, f))
    return ctl


def _guarded(ctl, clock, w, name, f):
    def call(*args, **kw):
        if w.dead:
            raise RuntimeError("not asked (%s %s): %s" % (name, args, w.dead))
        try:
            return f(*args, **kw)
        except Exception as e:
            if timed_out(e) and not getattr(e, "fl1_waited", False):
                try:
                    e.fl1_waited = True   # a click's inner send already waited: one wait per timeout
                except AttributeError:
                    pass
                recover(ctl, clock, w, "%s %s" % (name, args))
            raise
    return call


def recover(ctl, clock, w, what):
    t0 = clock.now()
    end = t0 + RECOVER_LIMIT_S
    answered = False
    while True:
        try:
            w.raw["uistate"]()   # on the app: ctl.py drains the owed reply first (OWED_WAIT_S), or refuses while it is still owed
            answered = True
            break
        except Exception:
            if clock.now() >= end:
                break
            clock.sleep(RECOVER_STEP_S)
    waited = clock.now() - t0
    w.log.append((what, waited, answered))
    if not answered:
        w.dead = "the app did not answer a cheap read within %.0f s after %s timed out" % (RECOVER_LIMIT_S, what)


def waits_words(log):
    return "; ".join("after %s timed out the check waited %.1f s for the app (%s)" % (what, waited, "it answered" if ok else "no answer: no request sent after it")
                     for what, waited, ok in log)


class Run:
    def __init__(self, ctl, clock):
        self.ctl, self.clock, self.cases = ctl, clock, []

    def case(self, cid, fn):
        """fn returns (ok, detail); None as ok = not judged. FL1: a wait for the app after a timeout inside the case is said in its text."""
        w = getattr(self.ctl, "_guard", None)
        n = len(w.log) if w else 0
        try:
            ok, detail = fn()
        except Exception as e:      # a read that failed: the case is not judged, never green
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        if w and len(w.log) > n:
            detail = "%s; %s" % (detail, waits_words(w.log[n:]))
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def outside(self, name, fn, *args):
        """FL1: a group of cases; a request that fails OUTSIDE its cases (no case catches it) becomes one NOT JUDGED line that names it, and the
        next group still runs (the guard waited for the app first)."""
        w = getattr(self.ctl, "_guard", None)
        n = len(w.log) if w else 0
        try:
            fn(self, *args)
            return True
        except Exception as e:
            detail = "%s: %s (a request outside a case: the rest of %s not judged)" % (type(e).__name__, e, name)
            if w and len(w.log) > n:
                detail = "%s; %s" % (detail, waits_words(w.log[n:]))
            self.cases.append(("IP-phoneframe-outside." + name, "NOT JUDGED", detail))
            return False

    def state(self):
        return self.ctl.rows("iphone-frame.state")[0]

    def wait_for(self, read, want):
        """Reads until the value is the one the step wants, up to WAIT_S; returns the last value read (the word follows a tap by 0.1 s or more)."""
        end, got = self.clock.now() + WAIT_S, read()
        while got != want and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def frame(self, ax, scale):
        f = self.ctl.measure(ax)["frame"]
        return {k: float(f[k]) / (scale or 1) for k in ("x", "y", "w", "h")}


def launch_inputs(argv, env):
    args = shlex.split(env.get("RIG_APP_ARGS", ""))
    def flag(name, src):
        return src[src.index(name) + 1] if name in src and src.index(name) + 1 < len(src) else ""
    return {"space": flag("--space", argv) or flag("--layout-space", args),
            "edge": flag("--edge", argv) or flag("--vertical-bar-edge", args),
            "place": flag("--place", argv) or flag("--duo-column", args),
            "system_column": float(flag("--system-column", argv) or flag("--system-column", args) or 0)}


def expected_arrangement(space):
    if space in NAMED_SPACES:
        return NAMED_SPACES[space]
    from lib.fixture import const
    w, h = [float(v) for v in space.split("x")]
    lst, mail = const("PANE_LIST_MIN_PT"), const("PANE_MAIL_MIN_PT")
    return "two-panes" if w >= lst + mail else ("upright-split" if h >= lst + mail and w >= mail else "stack")


# THE SIGN RULE (PhoneSign, lead 21 Nov): a sign's ink is 16 of its box's 24; the box a sign draws in stays within SIGN_ROOM of the drawn box
# (a symbol's own box runs a little wider than its ink). Boxes: a foot key's `.bb svg` 25, the field's `.fi svg` 22.
SIGN_ROOM, FOOT_SIGN_BOX, FIELD_SIGN_BOX = 0.85, 25.0, 22.0


def sign_boxes(s):
    sc = s.get("scale") or 1
    keys = [b for b in (s.get("sign_frames") or []) if len(b) == 4]
    field = [b for b in (s.get("field_sign_frames") or []) if len(b) == 4]
    if not keys:
        return None, "no key serves its sign's box (sign_frames %r)" % s.get("sign_frames")
    big = lambda bs, box: ["%.1fx%.1f" % (b[2] / sc, b[3] / sc) for b in bs if max(b[2], b[3]) / sc > box * SIGN_ROOM]
    over = big(keys, FOOT_SIGN_BOX) + big(field, FIELD_SIGN_BOX)
    return not over, ("the keys' signs %s (room %.1f), the field's %s (room %.1f): larger than the drawn ink allows %s"
                      % (["%.1fx%.1f" % (b[2] / sc, b[3] / sc) for b in keys], FOOT_SIGN_BOX * SIGN_ROOM, ["%.1fx%.1f" % (b[2] / sc, b[3] / sc) for b in field],
                         FIELD_SIGN_BOX * SIGN_ROOM, over or "none"))


def phone_cases(r):
    s = r.state()
    sc = s["scale"]
    r.case("IP-phoneframe-1.input", lambda: (s["input_space"] == "" and s["input_edge"] == "", "input_space=%r input_edge=%r" % (s["input_space"], s["input_edge"])))
    r.case("IP-phoneframe-1.mode-foot", lambda: (s["mode"] == "foot" and s["edge"] == "", "mode=%s edge=%r" % (s["mode"], s["edge"])))
    want = [KEY("way-out"), KEY("field-key")]
    r.case("IP-phoneframe-1.foot-keys", lambda: (s["keys"] == want and s["field"] == KEY("field"), "keys=%s field=%s" % (s["keys"], s["field"])))
    ids = [KEY("way-out"), KEY("field"), KEY("field-key")]
    fr = {}
    def sizes():
        for i in ids:
            fr[i] = r.frame(i, sc)
        small = ["%s %.0fx%.0f" % (i, f["w"], f["h"]) for i, f in fr.items() if f["w"] < MIN_W or f["h"] < MIN_H]
        return not small, "under %dx%d: %s" % (MIN_W, MIN_H, small) if small else "all three at least %dx%d" % (MIN_W, MIN_H)
    r.case("IP-phoneframe-1.target-sizes", sizes)
    r.case("IP-phoneframe-1.sign-boxes", lambda: sign_boxes(s))
    def row():
        cy = [fr[i]["y"] + fr[i]["h"] / 2 for i in ids]
        cx = [fr[i]["x"] + fr[i]["w"] / 2 for i in ids]
        return max(cy) - min(cy) <= 2 and cx == sorted(cx), "centres y=%s x=%s" % ([round(v) for v in cy], [round(v) for v in cx])
    r.case("IP-phoneframe-1.one-row", lambda: row() if len(fr) == 3 else (None, "no frames"))
    foot = (s["origin_y"] / (sc or 1)) + s["space_h"] * 0.75
    # looks.css `.bar{bottom:42px;height:60px}` on the 874 screen: the keys and the field 60 tall, their bottom 42 above the screen's bottom (the ground's
    # bottom), 8 above the home area's line (the 15:4x pairs 001 and 020: built 35, 7 low)
    def place():
        # the SCREEN's bottom edge (the frame's whole-screen layer, `screen_bottom`), as the drawing places the bar: the hidden run of f5d01f4c8
        # read the ground's bottom, which stops at the home area's line, and found 8 where the app was right
        bottom = s["screen_bottom"] / sc if s.get("screen_bottom") else None
        drops = [round(bottom - (fr[i]["y"] + fr[i]["h"]), 1) for i in ids] if bottom is not None else []
        tall = [round(fr[i]["h"], 1) for i in ids]
        return (bool(drops) and all(abs(d - 42) <= 1 for d in drops) and all(abs(h - 60) <= 1 for h in tall),
                "bottoms %s above the screen's bottom (drawn 42), heights %s (drawn 60)" % (drops, tall))
    r.case("IP-phoneframe-1.foot-drawn-place", lambda: place() if len(fr) == 3 else (None, "no frames"))
    r.case("IP-phoneframe-1.at-foot", lambda: (min(fr[i]["y"] for i in ids) >= foot, "top of the bar %.0f, the space's last quarter starts %.0f" % (min(fr[i]["y"] for i in ids), foot)) if len(fr) == 3 else (None, "no frames"))
    # red 4 F2: judged here, on the field's frame read above, before any tap: after the Compose tap the composer covers the inbox and the
    # socket serves no frame of the inbox's field (red 4: "0 accessibility elements walked"). The stand-in's mutant keeps the old order.
    late = "ground-after-compose" in getattr(r.ctl, "mut", ())
    if not late:
        ground_case(r, s, "IP-phoneframe-1.foot-ground", fr.get(KEY("field")))
    surface = lambda: r.ctl.uistate().get("surface")
    up = lambda: (r.ctl.uistate().get("overlay"), r.ctl.uistate().get("surface"))
    for cid, key, want_s in (("tap-way-out", "way-out", "iphone-mailboxes"), ("tap-field", "field", "iphone-search")):
        def tap(key=key, want_s=want_s):
            r.ctl.send("fixture", "reset")
            if r.wait_for(surface, SURFACE) != SURFACE:
                return None, "reset did not land on the inbox"
            r.ctl.click(KEY(key))
            got = r.wait_for(surface, want_s)
            return got == want_s, "after %s: surface %s (wanted %s)" % (KEY(key), got, want_s)
        r.case("IP-phoneframe-1." + cid, tap)
    def compose():
        r.ctl.send("fixture", "reset")
        if r.wait_for(surface, SURFACE) != SURFACE:
            return None, "reset did not land on the inbox"
        r.ctl.click(KEY("field-key"))
        end = r.clock.now() + WAIT_S
        got = up()
        while "iphone-composer" not in got and r.clock.now() < end:
            r.clock.sleep(STEP_S)
            got = up()
        return "iphone-composer" in got, "after %s: overlay, surface %s" % (KEY("field-key"), got)
    r.case("IP-phoneframe-1.tap-field-key", compose)
    def whole():
        t, i = s.get("field_text_w", 0), s.get("field_text_ideal", 0)
        if not i:
            return None, "the state row carries no phrase width (field_text_ideal %r)" % i
        return s.get("field_word") == PHRASE and t >= i - 0.5, "word %r; drawn %.1f pt wide, needs %.1f" % (s.get("field_word"), t, i)
    # lead, 20 Nov (grant for this case's rule): the foot's outer geometry is the drawn one (`.bar{left:10px;right:10px;gap:8px}`, keys 60); the
    # phrase is drawn whole where it fits (402 pt, English: 246 for the field, 196 + 12 + 8 + 22 + 8); where it does not, it ends with dots, clear of
    # the microphone, never smaller than the field's type (IP-phoneframe-src.field-cut-clear judges that form in the source)
    r.case("IP-phoneframe-1.field-whole", whole)
    if late:
        ground_case(r, s, "IP-phoneframe-1.foot-ground")
    def mic():
        if s.get("mic") != KEY("field") + ".mic":
            return False, "no microphone in the field (mic=%r)" % s.get("mic")
        r.ctl.send("fixture", "reset")
        if r.wait_for(surface, SURFACE) != SURFACE:
            return None, "reset did not land on the inbox"
        r.ctl.click(s["mic"])
        got = r.wait_for(surface, "iphone-search")
        return got == "iphone-search", "after %s: surface %s (wanted iphone-search)" % (s["mic"], got)
    r.case("IP-phoneframe-1.tap-mic", mic)
    r.case("IP-phoneframe-1.top-kept", lambda: (s.get("top_keys") == TOP_KEYS, "top keys %s (wanted %s: the phone keeps its top bar)" % (s.get("top_keys"), TOP_KEYS)))
    word_case(r)
    top_link_case(r)


PERSON_DOORS = ("iphone-inbox.back", "iphone-mailboxes.people", "iphone-people.list.person.0")


def top_link_case(r):
    """looks.css `.top{padding:0 14px 0 16px}`, `.ic{width:28px}`, `.tl{gap:2px}`: on a screen under a non-root parent (People's person page, the
    pairs 053 and 093) the top link's box starts 16 from the app's leading edge (the chevron 25, the word 46); built at 8 (the pairs: 9)."""
    def link():
        r.ctl.send("fixture", "reset")
        for d in PERSON_DOORS:
            r.ctl.click(d)
            r.clock.sleep(STEP_S * 4)
        drawn = r.wait_for(lambda: r.state().get("top_back") is True, True)   # `top_back`: whether the top line draws the back (a Bool)
        s = r.state()
        if not drawn:
            r.ctl.send("fixture", "reset")
            return None, "no top link drawn after %s (top_back %r)" % (PERSON_DOORS, s.get("top_back"))
        back = s["surface"]
        f = r.frame(back + ".top.back", s["scale"])
        x0 = s["content_x"] / (s["scale"] or 1)
        r.ctl.send("fixture", "reset")
        lead = round(f["x"] - x0, 1)
        return abs(lead - 16) <= 1 and f["w"] >= 30, "top link of %s: box from %.1f (drawn 16: the 28 sign box, then the word at 46), %.0f wide" % (back, lead, f["w"])
    r.case("IP-phoneframe-1.top-link-place", link)

    def thread_link():
        # the open mail's "‹ All inboxes" (pair 049, 20 Nov: the chevron at 11 and the words at 27, drawn 25 and 46.5): the same link, 16 in
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        if r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread") != "iphone-thread":
            r.ctl.send("fixture", "reset")
            return None, "the first row did not open the mail"
        s = r.state()
        f = r.frame("iphone-thread.back", s["scale"])
        x0 = s["content_x"] / (s["scale"] or 1)
        r.ctl.send("fixture", "reset")
        lead = round(f["x"] - x0, 1)
        return abs(lead - 16) <= 1, "the open mail's top link: box from %.1f (drawn 16: the chevron at 25, the words at 46.5)" % lead
    r.case("IP-phoneframe-1.thread-link-place", thread_link)


def word_case(r):
    """The screen word is the stack's (the owner's Duo picture of 20 Nov: the inbox's keys drawn over an open mail): with no sheet up, the
    frame's `surface` equals the stack's own word (`stack_word`) after a reset, an open (the inbox's first row) and the system's Back
    (`stack system-back`, the root's test verb). A root that appears again (the Duo's screens) has no door in a test copy: RootView's line is
    judged by framelook's source case FL36."""
    surface = lambda: r.ctl.uistate().get("surface")
    def run():
        r.ctl.send("fixture", "reset")
        if r.wait_for(surface, SURFACE) != SURFACE:
            return None, "reset did not land on the inbox"
        ok, said = True, []
        # 15:3x run of 3732db41d: the Back went out at once after the open; within the stack's settle time it is the system's stale write and the
        # stack drops it by design, so both words still named the mail. The Back now waits the settle time out, as a person's Back always does.
        settle = lambda: r.clock.sleep(stack_settle_s() + STEP_S)
        for step, act, want in (("reset", None, SURFACE), ("open", lambda: r.ctl.click(SURFACE + ".list.row.0"), "iphone-thread"),
                                ("back", lambda: (settle(), r.ctl.send("stack", "system-back")), SURFACE)):
            if act:
                act()
                r.wait_for(lambda: r.state().get("stack_word"), want)
                r.wait_for(surface, want)
            st = r.state()
            good = bool(st.get("stack_word")) and st.get("surface") == st.get("stack_word") == want
            ok = ok and good
            said.append("%s: surface %r, the stack's word %r" % (step, st.get("surface"), st.get("stack_word")))
        return ok, "; ".join(said)
    r.case("IP-phoneframe-1.word-is-the-stack", run)


def undo_cases(r):
    from lib.fixture import ROWS, const
    import json
    with open(os.path.join(ROOT, "fixtures", "tests-j7.json"), encoding="utf-8") as f:
        refused = json.load(f)["refused_account"]
    window = float(const("UNDO_SEND_DEFAULT_S"))
    r.ctl.send("fixture", "reset")
    i = [k for k, m in enumerate(ROWS) if m["account"] != refused][0]
    r.ctl.click("%s.list.row.%d.swipe.right-short" % (SURFACE, i))   # the short right swipe, Done by default (the swipes part's drawn act, SwipesPhoneFeature)
    t0 = r.clock.now()
    outline = lambda: (r.ctl.rows("iphone-frame.undo") or [{}])[0].get("outline")
    first = outline()
    r.case("IP-phoneframe-3.outline-full", lambda: (first is not None and first >= 0.85, "outline at start %s" % first))
    r.clock.sleep(max(0, t0 + window / 2 - r.clock.now()))
    half = outline()
    r.case("IP-phoneframe-3.outline-half", lambda: (half is not None and 0.3 <= half <= 0.7, "outline at half the %gs window %s" % (window, half)))
    r.clock.sleep(max(0, t0 + window + 1.5 - r.clock.now()))
    left = (r.ctl.rows("iphone-frame.undo"), r.ctl.rows(SURFACE + ".undo"))
    r.case("IP-phoneframe-3.gone", lambda: (left == ([], []), "after the window: frame rows %s, inbox rows %s" % left))


SHEET_LEAVE_S = 1.5   # longer than a sheet's leaving (about half a second, the system's): the late dismissal has come by then
def _duo_column():
    from lib.fixture import const
    return float(const("DUO_COLUMN_PT"))


DUO_COLUMN = _duo_column()   # DUO_COLUMN_PT (docs/CONSTANTS.md): the drawn column a bar edge keeps when no system column is given
THREAD_DONE = "iphone-thread.key.way-out"   # the open mail's way-out key: Done (ThreadPhoneKeys.swift, PhoneKeySet.id)


def capsule_case(r):
    """After any act that can be undone the capsule shows on every arrangement (lead, 20 Nov: the closed Duo showed none after Done): Done on
    the open mail, then the capsule (`iphone-frame.undo`) stands whole above the frame's foot box (`foot_y`: the phone's foot bar, the closed
    Duo's field) by drawing 15's 12, and 44 from each side of its half (kit `.undo{left:44px;right:44px}`). On an arrangement of panes (the
    opened Duo, `pane_boxes`) the capsule stands in the half where the act was taken (the pane holding the Done key), the owner's halves rule;
    its half is `pane_x`/`pane_w` (the app's own box when there are no panes)."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        if r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread") != "iphone-thread":
            r.ctl.send("fixture", "reset")
            return None, "the first row did not open the mail"
        s0 = r.state()
        sc = s0["scale"] or 1
        key = r.frame(THREAD_DONE, sc)
        kx, ky = key["x"] + key["w"] / 2, key["y"] + key["h"] / 2
        act = next(([b / sc for b in box] for box in s0.get("pane_boxes") or []
                    if box[0] / sc <= kx <= (box[0] + box[2]) / sc and box[1] / sc <= ky <= (box[1] + box[3]) / sc), None)
        r.ctl.click(THREAD_DONE)
        up = r.wait_for(lambda: bool(r.ctl.rows("iphone-frame.undo")), True)
        if not up:
            s = r.state()
            r.ctl.send("fixture", "reset")
            return False, "no capsule after Done (surface %s, arrangement %s)" % (s.get("surface"), s.get("arrangement"))
        # THE CAPSULE'S OWN MOMENT (the lead, local57 on the real closed Duo: "4 above the foot for 12" before and after every fix): the undo row
        # is served from the note's first moment, while the capsule still waits for the page and then rises UNDO_RISE_PX (8): 12 - 8 = 4. The
        # place is read once the capsule says it has arrived (`capsule_arrived`, 9f09d459e); a build without it: after the push's settle time.
        undo = lambda: (r.ctl.rows("iphone-frame.undo") or [{}])[0]
        if "capsule_arrived" in undo():
            r.wait_for(lambda: bool(undo().get("capsule_arrived")), True)
            r.clock.sleep(STEP_S * 3)   # the rise's own fade and move (MOTION_MAX_MS) after the arrival
        else:
            r.clock.sleep(stack_settle_s() + STEP_S * 3)
        u = undo()
        s = r.state()
        c = r.frame("iphone-frame.undo", sc)
        x0, x1 = s["pane_x"] / sc, (s["pane_x"] + s["pane_w"]) / sc
        # the foot's top where it is drawn (`foot_top_y`, PhoneFrameState.footTop: the closed Duo's drawn row, not its holder `foot_y`)
        foot = s.get("foot_top_y", s["foot_y"]) / sc if s.get("foot_h") else None
        r.ctl.send("fixture", "reset")
        gap = None if foot is None else round(foot - (c["y"] + c["h"]), 1)
        left, right = round(c["x"] - x0, 1), round(x1 - (c["x"] + c["w"]), 1)
        cx = c["x"] + c["w"] / 2
        half = act is None or (abs(x0 - act[0]) <= 1 and abs(x1 - (act[0] + act[2])) <= 1 and act[0] <= cx <= act[0] + act[2])
        ok = half and (gap is None or abs(gap - 12) <= 1.5) and abs(left - 44) <= 1 and abs(right - 44) <= 1
        where = "no panes" if act is None else "the act's half %.0f to %.0f, the capsule's half %.0f to %.0f" % (act[0], act[0] + act[2], x0, x1)
        served = {k: u.get(k) for k in ("capsule_y", "capsule_h", "capsule_rise", "capsule_arrived", "capsule_arrived_by") if k in u}
        return ok, "%s (%s): the capsule %s above the foot (drawn 12), %.1f and %.1f from its half's sides (drawn 44); its own row %s" % (
            s.get("arrangement"), where, "no foot under it" if gap is None else "%.1f" % gap, left, right, served or "not served")
    r.case("IP-phoneframe-4.capsule-after-done", run)


COMPOSER, COMPOSER_CANCEL = "iphone-composer", "iphone-composer.cancel"
COMPOSER_WRITER, COMPOSER_SEND = "iphone-composer.test-fixture-writer", "iphone-composer.send"
COMPOSER_UNDO = "iphone-composer.undo.button"   # newmessage c3a29802b: the capsule's own act; "iphone-composer.undo" stays a row only


# IP-phoneframe-5.refocus-after-page, retired 21 Nov: the search draws its new mail key only with the keyboard down (searchphone 07a7c8d75,
# SearchPhoneKeys.swift), so no page opens over a search whose field holds the keyboard; the frame's rule stays held by its source case.


THREAD_SCROLL = "iphone-thread.test.scroll.200"   # lane/openmail 6e1982c2f, ThreadPhoneFeature.swift:94 (test data only)
THREAD_DRAWN, REPLY_STATE = "iphone-thread.drawn", "iphone-reply.state"   # lane/openmail 13b64b3f6 (scroll_y), lane/reply a081618e1 (body_focused)


def one_stack_case(r):
    """THE ONE STACK (the lead's decision, 21 Nov; the board's M1): the open mail on the phone, the space changed live to the opened Duo's
    (`layout space 951x669`, two panes) and back (`layout space launch`): the stack is never built again (`stack_builds` unchanged), its box
    moves to its half and back, and the open mail is still on top. Not green while an arrangement still holds its own stack (the old form)."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        if r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread") != "iphone-thread":
            r.ctl.send("fixture", "reset")
            return None, "no open mail to keep"
        s0 = r.state()
        r.ctl.send("layout", "space", "951x669")
        r.clock.sleep(STEP_S * 4)
        s1 = r.state()
        r.ctl.send("layout", "space", "launch")
        r.clock.sleep(STEP_S * 4)
        s2 = r.state()
        top = r.ctl.uistate().get("surface")
        r.ctl.send("fixture", "reset")
        builds = (s0.get("stack_builds"), s1.get("stack_builds"), s2.get("stack_builds"))
        moved = s1.get("stack_w") != s0.get("stack_w") and s2.get("stack_w") == s0.get("stack_w")
        return (builds[0] is not None and len(set(builds)) == 1 and moved and top == "iphone-thread",
                "stacks built (phone, two panes, phone again) %s; the stack's width %s, %s, %s; on top after: %r (wanted one build, the box moved and back, "
                "the open mail kept)" % (builds, s0.get("stack_w"), s1.get("stack_w"), s2.get("stack_w"), top))
    r.case("IP-phoneframe-6.one-stack", run)

    def there_and_back():
        r.ctl.send("layout", "space", "951x669")
        r.clock.sleep(STEP_S * 4)
        r.ctl.send("layout", "space", "launch")
        r.clock.sleep(STEP_S * 4)

    def scroll():
        # the open mail's test door puts the page at a known place (lane/openmail 6e1982c2f: iphone-thread.test.scroll.<n>); the verdict is the
        # board's M1 words, "at the line you were reading" (first_visible); scroll_y, its top inset and the content's height are read at each
        # step, so a run says whose move a change of points is (the lead, local36: 177.67 then 186)
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        try:
            r.ctl.click(THREAD_SCROLL)
        except Exception as e:      # noqa: BLE001 - a build before the open mail's scroll door
            r.ctl.send("fixture", "reset")
            return None, "the open mail's scroll door: %s" % str(e)[:100]
        r.clock.sleep(STEP_S * 3)
        drawn = lambda: (r.ctl.rows(THREAD_DRAWN) or [{}])[0]
        look = lambda d: (d.get("first_visible"), d.get("scroll_y"), d.get("scroll_inset_top"), d.get("content_h"))
        before = look(drawn())
        if not before[1]:
            r.ctl.send("fixture", "reset")
            return None, "no scroll place to keep (scroll_y %r after the door)" % before[1]
        r.ctl.send("layout", "space", "951x669")
        r.clock.sleep(STEP_S * 4)
        opened = look(drawn())
        r.ctl.send("layout", "space", "launch")
        r.clock.sleep(STEP_S * 4)
        after = look(drawn())
        r.ctl.send("fixture", "reset")
        return before[0] is not None and after[0] == before[0], (
            "the open mail (first line seen, scroll_y, its top inset, content height) before %s, opened %s, after %s (wanted the same first line "
            "seen after the opening and back)" % (before, opened, after))
    r.case("IP-phoneframe-6.one-stack-scroll", scroll)

    def focus():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.ctl.click(REPLY_FIELD)
        r.clock.sleep(STEP_S * 3)
        before = (r.ctl.rows(REPLY_STATE) or [{}])[0].get("body_focused")
        if before is not True:
            r.ctl.send("fixture", "reset")
            return None, "no reply field with the focus to keep (body_focused %r: a build that serves none, or the reply took no focus)" % before
        there_and_back()
        after = (r.ctl.rows(REPLY_STATE) or [{}])[0].get("body_focused")
        r.ctl.send("fixture", "reset")
        return after is True, "the reply's body_focused %r before the opening, %r after it and back (wanted True)" % (before, after)
    r.case("IP-phoneframe-6.one-stack-focus", focus)


def held_page_case(r):
    """THE HOLD RULE (lead, 21 Nov: the new message is a page; while a send counts down it must not be popped, or Undo goes out of sight):
    the new message opened from the inbox's foot, a draft written by its test writer, Send; during the count the system's back
    (`stack system-back`, the write a swipe back makes) leaves the page where it is; Undo then ends the count."""
    def run():
        r.ctl.send("fixture", "reset")
        overlay = lambda: r.ctl.uistate().get("overlay")
        r.ctl.click(KEY("field-key"))
        if r.wait_for(overlay, COMPOSER) != COMPOSER:
            r.ctl.send("fixture", "reset")
            return None, "the foot's new mail key opened no new message"
        r.clock.sleep(stack_settle_s() + STEP_S)       # past the stack's settle time: a back now is a person's, not a stale write
        r.ctl.click(COMPOSER_WRITER)
        r.ctl.click(composer_doors.door_when_ready(r.ctl, "send", WAIT_S, r.clock.now, r.clock.sleep))     # M2.10, CD1: the one shared function (the column's wait inside)
        r.clock.sleep(STEP_S)
        if overlay() != COMPOSER:
            r.ctl.send("fixture", "reset")
            return None, "Send left the new message at once (overlay %r): no count to hold through" % overlay()
        r.ctl.send("stack", "system-back")
        r.clock.sleep(STEP_S * 3)
        held = overlay()
        # the stack's own record of the write (PhoneStackPace notes: system-held, system-took, system-behind, system-stale, system-echo)
        notes = [str(x) for x in ((r.ctl.rows("iphone-root.stack") or [{}])[0].get("log") or [])[-14:] if "system" in str(x) or "router" in str(x)]
        try:
            r.ctl.click(COMPOSER_UNDO)
        except Exception:      # noqa: BLE001 - the capsule's button is drawn only while the count runs; the verdict is already read
            pass
        r.ctl.send("fixture", "reset")
        return held == COMPOSER, "during the send's count the system's back leaves the overlay %r (wanted the new message, held); the stack's last notes %s" % (held, notes)
    r.case("IP-phoneframe-5.held-page", run)


def sheet_again_case(r):
    """A sheet closed, the SAME sheet asked again at once: the late dismissal of the first must not close the second (searchphone on the
    build of 20:38: the pencil after Cancel opened nothing; PhoneRouter.sheetDismissed took the first composer's late dismissal for the
    second, which is the same value `.composer`). The composer is opened from the inbox's foot, cancelled, opened again at once; after the
    first one's leaving time has passed, the second must still be up."""
    def run():
        r.ctl.send("fixture", "reset")
        overlay = lambda: r.ctl.uistate().get("overlay")
        r.ctl.click(KEY("field-key"))
        if r.wait_for(overlay, COMPOSER) != COMPOSER:
            r.ctl.send("fixture", "reset")
            return None, "the foot's new mail key opened no composer"
        r.clock.sleep(STEP_S * 6)                      # the sheet has arrived
        r.ctl.click(composer_doors.door_when_ready(r.ctl, "cancel", WAIT_S, r.clock.now, r.clock.sleep))   # M2.10, CD1: the one shared function (the column's wait inside)
        r.ctl.click(KEY("field-key"))                  # at once, while the first still slides away
        r.clock.sleep(SHEET_LEAVE_S)
        after = overlay()
        r.ctl.send("fixture", "reset")
        return after == COMPOSER, "after Cancel and the new mail key at once, %.1f s later the overlay is %r (wanted the composer, still up)" % (
            SHEET_LEAVE_S, after)
    r.case("IP-phoneframe-5.same-sheet-again", run)


REPLY_FIELD, REPLY_SEND = "iphone-thread.key.field", "iphone-reply.key.act"


def reply_card_case(r):
    """THE REPLY'S CARD AT REST (the lead, films m14 of 50225c280: the card ended at the body's first line and the dimmed mail showed under it,
    on the phone and the closed Duo): with the reply open and still, the card's drawn box (`cover_card_y`, `cover_card_h`) runs from the
    stack's top to the keyboard's top when the keyboard is up, to the stack's foot when it is not. NOT JUDGED while the row serves no card box
    (a build before the field) or the card still moves."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        end_at, s = r.clock.now() + WAIT_S, r.state()
        while (s.get("cover_moving") or not float(s.get("cover_card_h") or 0)) and r.clock.now() < end_at:
            r.clock.sleep(STEP_S)
            s = r.state()
        r.ctl.send("fixture", "reset")
        if "cover_card_h" not in s:
            return None, "the row serves no cover_card_y/h (a build before 21 Nov 15:xx)"
        if s.get("cover_moving"):
            return None, "the card still moves after the wait"
        top, h = float(s.get("cover_card_y") or 0), float(s.get("cover_card_h") or 0)
        stack_top, stack_end = float(s.get("stack_y") or 0), float(s.get("stack_y") or 0) + float(s.get("stack_h") or 0)
        kb = float(s.get("keyboard_top") or 0) if float(s.get("keyboard_h") or 0) > 0 else 0.0
        end = min(kb, stack_end) if kb > 0 else stack_end
        # the half-folded pose of 1fce27de8 (a scaled space): the card was a scale's share of its half: its width is the stack's, in any space
        cw, sw = float(s.get("cover_card_w") or 0), float(s.get("stack_w") or 0)
        wide = sw <= 0 or abs(cw - sw) <= 1
        ok = h > 0 and top <= stack_top + 1 and top + h >= end - 1 and wide
        return ok, "the card at rest %.0f to %.0f, %.0f wide; the stack %.0f to %.0f, %.0f wide, the keyboard's top %s (wanted from the stack's top to %.0f or past it, under the keyboard, its width)" % (
            top, top + h, cw, stack_top, stack_end, sw, ("%.0f" % kb) if kb else "down", end)
    r.case("IP-phoneframe-5.reply-card-whole", run)


REPLY_CANCEL, WAVE_ROWS = "iphone-reply.key.way-out", "mac-main.sendwave"
# lane/reply's doors (ReplyPhoneIds.swift, 035125877): the microphone key starts and stops the dictation (ReplyPhoneSpeech.micTap: speech.tap);
# `iphone-reply.dictate` is a row only, and `iphone-reply.dictate.stop` SENDS the reply (ReplyPhoneFeature.swift:65)
REPLY_DICTATE, REPLY_DICTATE_STOP, REPLY_HEADER = "iphone-reply.key.tools.2", "iphone-reply.key.tools.2", "iphone-reply.header.toggle"


SIDE_STANDIN, SIDE_STANDIN_OFF = "iphone-root.test.side-standin", "iphone-root.test.side-standin-off"   # the frame's test-copy doors (o1)
SHOW_MAILBOXES, SHOW_INBOX = "iphone-root.test.show-mailboxes", "iphone-root.test.show-inbox"


def one_screen_mailboxes_case(r):
    """The lead's ruling of 21 Nov (o1) changes the two panes only: on one screen (the phone, the closed Duo) Show Mailboxes empties the
    path and the inbox again lays [inbox], the side pane's hooks never asked, even with a stand-in that would take Mailboxes."""
    def run():
        stack = lambda: (r.ctl.rows("iphone-root.stack") or [{}])[0]
        r.ctl.send("fixture", "reset")
        try:
            r.ctl.click(SIDE_STANDIN)
        except Exception as e:      # noqa: BLE001 - a build before the frame's half of o1
            return None, "no stand-in door for the side pane's hooks: %s" % str(e)[:100]
        try:
            r.ctl.click(SHOW_MAILBOXES); r.clock.sleep(STEP_S * 3)
            a = stack()
            r.ctl.click(SHOW_INBOX); r.clock.sleep(STEP_S * 3)
            b = stack()
        finally:
            r.ctl.click(SIDE_STANDIN_OFF)
            r.ctl.send("fixture", "reset")
        ok = a.get("router") == [] and b.get("router") == ["iphone-inbox"] and not a.get("side_asks") and not b.get("side_asks")
        return ok, "Show Mailboxes: the path %s; the inbox again: %s; the side pane asked %s (wanted [], [iphone-inbox], never)" % (
            a.get("router"), b.get("router"), b.get("side_asks"))
    r.case("IP-phoneframe-5.one-screen-mailboxes", run)


COVER_HOLDS = (("iphone-root.test.cover-hold.25", 0.25), ("iphone-root.test.cover-hold.50", 0.5), ("iphone-root.test.cover-hold.75", 0.75))
COVER_RELEASE = "iphone-root.test.cover-release"


def reply_rise_case(r):
    """The lead's ruling of 21 Nov (film motion-q6 of fcf3b6da7: "Reply" and "Cancel" cut at the card's left edge while it rose; a darker copy
    of the field's hint travelling over the To line; two hints at once): at a quarter, a half and three quarters of the opening, held by the
    frame's test door, the page's box stands whole inside the card's width, and one hint at most is drawn."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        r.clock.sleep(stack_settle_s() + STEP_S * 3)
        seen = []
        try:
            for door, share in COVER_HOLDS:
                r.ctl.click(door)
                r.clock.sleep(STEP_S * 2)
                st = r.state()
                cx, cw = float(st.get("cover_card_x") or 0), float(st.get("cover_card_w") or 0)
                px, pw = float(st.get("cover_page_x") or 0), float(st.get("cover_page_w") or 0)
                seen.append((share, cw > 0 and pw > 0 and px >= cx - 0.5 and px + pw <= cx + cw + 0.5, int(st.get("cover_hints") or 0), round(cx), round(cw), round(px), round(pw)))
        except Exception as e:      # noqa: BLE001 - a build before the hold doors
            r.ctl.send("fixture", "reset")
            return None, "the cover's hold doors: %s" % str(e)[:120]
        finally:
            try:
                r.ctl.click(COVER_RELEASE)
            except Exception:      # noqa: BLE001 - a build without the door: nothing held
                pass
        r.ctl.send("fixture", "reset")
        ok = len(seen) == 3 and all(w and h <= 1 for _, w, h, *_ in seen)
        return ok, "at each held share (share, page whole inside the card, hints, card x w, page x w): %s" % seen
    r.case("IP-phoneframe-5.reply-rise", run)


RISE_TOPS, RISE_START_MS = 8, 50   # the lead's finish line (22 Nov): the card seen at eight tops at least, its first picture within 50 ms of the press


def boxes_after_panes_case(r):
    """The lead, wave-w10 and hinge-x18 on 1fce27de8: after the Duo closed, the column still served the opened arrangement's boxes (Send at 867
    on a screen 466 wide, Back at 243 for 161): a key's box is reported again when its place on the screen can move, and no box of another
    arrangement is served. The open mail, the space changed live to the opened Duo's and back: every key's served box stands in the screen."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.send("layout", "space", "951x669")
        r.clock.sleep(STEP_S * 4)
        r.ctl.send("layout", "space", "launch")
        r.clock.sleep(STEP_S * 4)
        st = r.state()
        r.ctl.send("fixture", "reset")
        if "screen_w" not in st:
            return None, "the row serves no screen box (a build before 22 Nov 02:xx)"
        sx, sw = float(st.get("screen_x") or 0), float(st.get("screen_w") or 0)
        boxes = list(zip(st.get("keys") or [], st.get("key_frames") or []))
        out = [(k, b) for k, b in boxes if len(b) != 4 or not (sx <= b[0] + b[2] / 2 <= sx + sw)]
        return bool(boxes) and not out, "after the opened Duo's space and back: keys whose served box stands outside the screen (x %.0f, w %.0f): %s" % (sx, sw, out or "none")
    r.case("IP-phoneframe-6.boxes-after-panes", run)


def page_under_cover_case(r):
    """The lead, film q13 of c3283f4c7 (the closed Duo): with the reply open the system shrank the stack's box above the keyboard (590 to 320) and
    the open mail's page laid out again, its web view blank on picture 7. The page under a cover keeps the height its box had when the cover
    opened (`cover_page_held_h` = the stack's height before), and the open mail's paper keeps its box (`iphone-thread.paper` box_h)."""
    def paper():
        rows = r.ctl.rows("iphone-thread.paper")
        return float(rows[0].get("box_h") or 0) if rows else None
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S * 3)
        before = r.state()
        box0 = paper()
        r.ctl.click(REPLY_FIELD)
        r.clock.sleep(stack_settle_s() + STEP_S * 3)
        after = r.state()
        box1 = paper()
        r.ctl.send("fixture", "reset")
        if "cover_page_held_h" not in after:
            return None, "the row serves no cover_page_held_h (a build before 22 Nov 10:xx)"
        if box0 is None or box1 is None or box0 <= 0:
            return None, "the open mail serves no paper box (iphone-thread.paper box_h %r then %r)" % (box0, box1)
        sc = float(after.get("scale") or 1) or 1
        # the page's own box before the opening (`page_h`: the pushed page reaches under the foot, 644 on the closed Duo where the stack is 590)
        h0 = float(before.get("page_h") or before.get("stack_h") or 0) / sc
        held = float(after.get("cover_page_held_h") or 0)
        y0, y1 = before.get("cover_behind_y"), after.get("cover_behind_y")
        if y0 is None or y1 is None:
            return None, "the row serves no cover_behind_y (a build before 22 Nov 11:4x)"
        top = abs(float(y1) - float(y0)) <= 1
        ok = abs(held - h0) <= 1 and top and abs(box1 - box0) <= 1
        return ok, ("the page's height before %.0f, held at %.0f with the reply open (the stack's box now %.0f); its laid top %.0f then %.0f (wanted the "
                    "same); the paper's box %.0f then %.0f" % (h0, held, float(after.get("stack_h") or 0) / sc, float(y0), float(y1), box0, box1))
    r.case("IP-phoneframe-5.held-page-under-cover", run)


def foot_waits_for_content_case(r):
    """The lead, film q14 of 4a234dd77 (the phone): three pictures of an empty rounded shape at the foot after the press on Reply: the card's
    shell at the field's place before its content was drawn, the foot already hidden. The foot's keys pass to the card, and the foot hides, only
    once the card's content has had its first drawn frame (`cover_events`: [what, at_ms from the press])."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        r.clock.sleep(1.5)
        st = r.state()
        r.ctl.send("fixture", "reset")
        if "cover_events" not in st:
            return None, "the row serves no cover_events (a build before 22 Nov 11:xx)"
        ev = [e for e in (st.get("cover_events") or []) if len(e) == 2]
        first = lambda w: next((float(e[1]) for e in ev if e[0] == w), None)
        drawn, handed, hidden = first("content-drawn"), first("keys-handed"), first("foot-hidden")
        if drawn is None or handed is None:
            return False, "the opening's moments %s: no content drawn or no hand (content %r, handed %r)" % (ev, drawn, handed)
        ok = handed >= drawn and (hidden is None or hidden >= drawn)
        return ok, "the opening's moments %s; the keys handed at %.0f ms, the foot hidden at %s, the content drawn at %.0f ms" % (
            ev, handed, "%.0f ms" % hidden if hidden is not None else "never", drawn)
    r.case("IP-phoneframe-5.foot-waits-for-content", run)


def one_foot_box_case(r):
    """The lead, 22 Nov: on two panes the frame's foot box had two writers (the list pane's bar and the mail's foot), the last one won. The
    frame's `foot_x` is the stack's own foot, never the list pane's bar (`pane_foot_box`), after the list pane drew last."""
    def run():
        st = r.state()
        if st.get("arrangement") != "two-panes":
            return None, "not two panes here (%s)" % st.get("arrangement")
        pane = st.get("pane_foot_box") or []
        if "foot_x" not in st or len(pane) != 4:
            return None, "the row serves no foot_x or pane_foot_box (a build before 22 Nov 11:xx)"
        fx = float(st.get("foot_x") or 0)
        ok = abs(fx - float(pane[0])) > 1
        return ok, "the frame's foot box at x %.0f, the list pane's bar at x %.0f (wanted apart: the stack's own foot)" % (fx, float(pane[0]))
    r.case("IP-phoneframe-6.one-foot-box", run)


def behind_scale_case(r):
    """The lead, local57 (two panes): the mail's subject at 17.3 for a drawn 18, 18 x 0.96. With no cover on top the page under covers is at
    scale 1 (`cover_behind_scale`), in every arrangement."""
    def run():
        st = r.state()
        if "cover_behind_scale" not in st:
            return None, "the row serves no cover_behind_scale (a build before 22 Nov 12:xx)"
        top = (r.ctl.uistate() or {}).get("overlay")
        if top == "iphone-reply":
            return None, "a reply is on top here: the scale is the cover's own"
        sc = float(st.get("cover_behind_scale") or 0)
        return abs(sc - 1) < 0.001, "with no cover on top (overlay %r) the page under covers at scale %.3f (wanted 1)" % (top, sc)
    r.case("IP-phoneframe-0.behind-scale-at-rest", run)



def ambient_case(r):
    """The lead, upright-u5 on the real Duo: the fold's hinge reader existed only in two arrangements, so the half fold was never chosen. In
    every arrangement of every launch the parts' ambient views are drawn (`ambient_drawn` equals `ambient_views`)."""
    def run():
        st = r.state()
        if "ambient_views" not in st:
            return None, "the row serves no ambient_views (a build before 22 Nov 16:xx)"
        n, drawn = int(st.get("ambient_views") or 0), int(st.get("ambient_drawn") or 0)
        if n == 0:
            return None, "no part registered an ambient view in this build"
        return drawn == n, "%d ambient view(s) registered, %d drawn in the arrangement %r" % (n, drawn, st.get("arrangement"))
    r.case("IP-phoneframe-0.ambient-everywhere", run)


LOOKUP_CASES = ("IP-phoneframe-7.lookup-cheap", "IP-phoneframe-7.lookup-agrees")   # FR2c: the cases `--no-lookup` holds back
LOOKUP_AGREES = "iphone-root.test.lookup-agrees"   # PhoneSideStandIn.swift (grant 86): every listed id's fast owner against the listed owner
LOOKUP_MOST = 3   # the brief of grant 86: a click on a phone id builds at most 3 feature tables
BASE_LIMIT_S = 5.0   # the socket's limit for one request (journeys/lib/ctl.py TIMEOUT_S); every request but the lookup door's keeps it
# FL1 (the lead's order, 30 Nov): the lookup door's click gets its own limit. The door asks every listed id's owner, and each lookup builds at
# least one feature's click table (Sources/Features/PhoneFrame/PhoneSideStandIn.swift doors, Sources/App/FeatureModule.swift clickOwner); its
# seconds on the Duo simulator are not measured yet: 180 to start, each click's seconds in the case's text.
# FR4: set by the lead on 1 Dec 2026 from the device: 217.9, 215.5 and 214.5 s per screen at a machine load near 200; 480 is 2.2 times the
# largest (duo-lookup.log of cca1bed9e)
DOOR_LIMIT_S = 480.0


def door_click(r, ax, limit=DOOR_LIMIT_S):
    """FL1: one click with its own limit; returns the seconds it took (the check's clock). On the app (journeys/lib/ctl.Ctl) the socket's limit
    is the module's TIMEOUT_S, read at each request: it is `limit` for this click only. A stand-in reads `limit_s`."""
    c = r.ctl
    mod = sys.modules.get(type(c).__module__)
    patch = type(c).__name__ == "Ctl" and mod is not None and hasattr(mod, "TIMEOUT_S")
    old = mod.TIMEOUT_S if patch else None
    t0 = r.clock.now()
    try:
        if patch:
            mod.TIMEOUT_S = limit
        c.limit_s = limit
        c.click(ax)
    finally:
        if patch:
            mod.TIMEOUT_S = old
        c.limit_s = None
    return r.clock.now() - t0


def lookup_cases(r):
    """Grant 86 (the lead's stack read, 23 Nov 17:17: 110 ms a click in every feature's click table, before the act's measure starts). The click
    lookup (Registrations.clickOwner, Sources/App/FeatureModule.swift) asks first the features that have held an id with the same first
    component. (1) the second click on a phone id builds at most LOOKUP_MOST tables (`click_tables_built`; the first may learn); (2) on the
    inbox, an open mail and the search, the fast owner of every id `targets` lists NOW equals the listed owner (`lookup_disagree` 0).
    FL1: the door's click has its own limit (DOOR_LIMIT_S); the case's text gives each click's seconds."""
    def cheap():
        r.ctl.click(COVER_RELEASE)
        r.ctl.click(COVER_RELEASE)
        n = r.state().get("click_tables_built")
        if n is None:
            return None, "the row serves no click_tables_built (a build before grant 86, or not a test copy)"
        return int(n) <= LOOKUP_MOST, "%s's second click built %s feature table(s) (wanted at most %d)" % (COVER_RELEASE, n, LOOKUP_MOST)
    r.case("IP-phoneframe-7.lookup-cheap", cheap)

    def agrees():
        seen, bad, skipped = [], [], []
        for name, act, want in (("the inbox", None, SURFACE), ("an open mail", lambda: r.ctl.click(SURFACE + ".list.row.0"), "iphone-thread"),
                                ("the search", lambda: r.ctl.click(r.state().get("field") or KEY("field")), "iphone-search")):
            r.ctl.send("fixture", "reset")
            if act:
                act()
            if r.wait_for(lambda: r.ctl.uistate().get("surface"), want) != want:
                skipped.append(name)
                continue
            try:
                took = door_click(r, LOOKUP_AGREES)
            except Exception as e:
                return None, "%s: the door did not answer within its %.0f s (%s: %s); %s" % (name, DOOR_LIMIT_S, type(e).__name__, e, seen)
            st = r.state()
            checked, off = st.get("lookup_checked"), st.get("lookup_disagree")
            # FR2c: the door's seconds are said for every screen it answered on, served or not (the lead sets DOOR_LIMIT_S from them)
            said = "" if getattr(r.ctl, "fr2c_broken", "") == "seconds-unsaid" else "the door's click %.1f s" % took
            if checked is None or off is None or int(checked) <= 0:
                skipped.append("%s (checked %r)" % (name, checked))
                seen.append("%s: %s, nothing served" % (name, said))
                continue
            seen.append("%s: %s, %s ids, %s disagree %s" % (name, said, checked, off, st.get("lookup_off") or ""))
            if int(off) != 0:
                bad.append(name)
        r.ctl.send("fixture", "reset")
        if skipped:
            return None, "not reached or not served: %s; %s" % (skipped, seen)
        return not bad, "; ".join(seen) + " (wanted 0 in each)"
    r.case("IP-phoneframe-7.lookup-agrees", agrees)


FIND_SURFACE = "iphone-search"   # the search's field reports itself with this word (PhoneFootFind.swift, setFindFocus(surface, ...))


def focus_of_case(r):
    """24 Nov (the opened Duo's o3, build f9acff308): `find_focus` is judged against the top surface, so with a mail on the right it stays false
    while the list pane's search field holds the keyboard. The frame row serves `find_focus_of` (PhoneFindFocus.fields, PhoneFootFindParts.swift):
    the focus record's surface when its focus is true, else "". On the inbox it is ""; with the search open and its field holding the keyboard
    (`keyboard_h` above 0) it names the search's word."""
    def focus_of():
        r.ctl.send("fixture", "reset")
        rest = r.state()
        if "find_focus_of" not in rest:
            return None, "the row serves no find_focus_of (a build before 24 Nov)"
        r.ctl.click(r.state().get("field") or KEY("field"))
        if r.wait_for(lambda: r.ctl.uistate().get("surface"), FIND_SURFACE) != FIND_SURFACE:
            r.ctl.send("fixture", "reset")
            return None, "the search did not open (surface %r)" % r.ctl.uistate().get("surface")
        held = lambda: (lambda f: (f.get("find_focus_of"), float(f.get("keyboard_h") or 0) > 0))(r.state())
        open_ = r.wait_for(held, (FIND_SURFACE, True))
        r.ctl.send("fixture", "reset")
        after = r.wait_for(lambda: r.state().get("find_focus_of"), "")
        ok = rest.get("find_focus_of") == "" and open_ == (FIND_SURFACE, True) and after == ""
        return ok, "inbox %r; search open (find_focus_of, keyboard up) %r; after the reset %r (wanted '', (%r, True), '')" % (
            rest.get("find_focus_of"), open_, after, FIND_SURFACE)
    r.case("IP-phoneframe-8.focus-of", focus_of)


def foot_owner_case(r):
    """The lead, film q13 of c3283f4c7: the bar kept its opacity but drew the REPLY's keys from the press (an empty bar, then its tools line on the
    unmoved mail). After a press on Reply, the row's `foot_trace` (each change of the bar's owner: [surface, at_ms, cover_covers_foot then])
    passes from the open mail to the reply ONLY at a frame where the card stands over the foot, and the open mail held the bar before it."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        r.clock.sleep(1.5)
        st = r.state()
        r.ctl.send("fixture", "reset")
        if "foot_trace" not in st:
            return None, "the row serves no foot_trace (a build before 22 Nov 10:xx)"
        trace = [t for t in (st.get("foot_trace") or []) if len(t) == 3]
        # the LAST pass of the bar from the open mail to the reply (the trace keeps the owner's every change, the press's own clock in at_ms)
        hand = [i for i in range(1, len(trace)) if trace[i][0] == "iphone-reply" and trace[i - 1][0] == "iphone-thread"]
        if not hand:
            return False, "the bar never passed from the open mail to the reply: %s (foot_keys_of %r)" % (trace[-6:], st.get("foot_keys_of"))
        i = hand[-1]
        covered = bool(trace[i][2])
        return covered, ("the bar's owner: %s; the reply took it from the open mail at %.0f ms, the card over the foot then %s"
                         % (trace[max(0, i - 2):i + 2], float(trace[i][1]), covered))
    r.case("IP-phoneframe-5.foot-owner", run)


def foot_until_covered_case(r):
    """The lead, motion-q12 of dbcb152ad (the closed Duo): the foot's field and More went at the press and the strip stood empty for thirteen
    pictures before the card showed. Sampled through the opening: the foot is never hidden while the card's drawn top stands below the foot's
    top (`foot_hidden`, `cover_card_y`, `foot_top_y`)."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        bad, n, end_at = [], 0, r.clock.now() + 1.0
        while r.clock.now() < end_at:
            st = r.state()
            if "foot_hidden" not in st:
                r.ctl.send("fixture", "reset")
                return None, "the row serves no foot_hidden (a build before 22 Nov 08:xx)"
            n += 1
            card_h, top, foot = float(st.get("cover_card_h") or 0), float(st.get("cover_card_y") or 0), float(st.get("foot_top_y") or 0)
            if st.get("foot_hidden") and (card_h <= 0 or top > foot + 1):
                bad.append((round(top), round(foot), round(card_h)))
            r.clock.sleep(STEP_S / 2)
        r.ctl.send("fixture", "reset")
        return not bad, "%d samples of the opening; the foot hidden with no card over it (card top, foot top, card height): %s" % (n, bad[:4] or "none")
    r.case("IP-phoneframe-5.foot-until-covered", run)


def reply_rise_seen_case(r):
    """The owner, no added latency; the lead (film motion-q8
    of c9fd49eb4): no picture showed the card on its way. On the frame's own clock (PhoneActClock): the card drawn at RISE_TOPS distinct tops
    at least on its way from the foot, its first picture within RISE_START_MS of the press; the half and rest times reported. A loaded Mac
    lengthens the times; the tops are the movement's own count."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        r.clock.sleep(stack_settle_s() + STEP_S * 4)
        st = r.state()
        r.ctl.send("fixture", "reset")
        if "cover_tops" not in st:
            return None, "the row serves no cover_tops (a build before 22 Nov 01:xx)"
        tops, first = int(st.get("cover_tops") or 0), float(st.get("cover_press_first_ms") or 0)
        ok = tops >= RISE_TOPS and 0 < first <= RISE_START_MS
        return ok, "the card drawn at %d tops on its way (wanted %d at least); from the press: first picture %.0f ms (wanted %d at most), half %.0f, rest %.0f" % (
            tops, RISE_TOPS, first, RISE_START_MS, float(st.get("cover_press_half_ms") or 0), float(st.get("cover_press_rest_ms") or 0))
    r.case("IP-phoneframe-5.reply-rise-seen", run)


def send_cut_case(r):
    """The lead, 22 Nov (wave-w8 of c9fd49eb4): at a SEND the cover closes, the dim leaves and the keys switch in one commit (the wave is the
    send's transition): half a step after Send, no closing, no movement, no progress drawn, the keys the open mail's. After CANCEL the
    movement stays: half a step after it the card is still closing."""
    def open_reply():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        r.ctl.type("Thanks, confirmed.")
        r.clock.sleep(stack_settle_s() + STEP_S)
    def run():
        open_reply()
        r.ctl.click(REPLY_SEND)
        # local42: a read 50 ms after the press came before the send's own work had ended (the cover still drawn at rest): sample until the
        # cover is gone; any sample on the way that shows it closing or moving is the fault
        seen, end_at = [], r.clock.now() + 1.0
        while r.clock.now() < end_at:
            a = r.state()
            seen.append((bool(a.get("cover_closing")) or bool(a.get("cover_moving")), float(a.get("cover_p") or 0)))
            if seen[-1] == (False, 0.0):
                break
            r.clock.sleep(STEP_S / 2)
        moved_at_send = [x for x in seen if x[0]]
        open_reply()
        r.ctl.click(REPLY_CANCEL)
        r.clock.sleep(STEP_S / 2)
        b = r.state()
        r.ctl.send("fixture", "reset")
        if "send_cut" not in a:
            return None, "the row serves no send_cut (a build before 22 Nov 02:xx)"
        keys = a.get("keys") or []
        clean = (not moved_at_send and not a.get("cover_closing") and not a.get("cover_moving") and float(a.get("cover_p") or 0) == 0
                 and bool(keys) and not any(k.startswith("iphone-reply.") for k in keys))
        moves = bool(b.get("cover_closing")) or float(b.get("cover_p") or 0) > 0
        return clean and moves, ("after Send (%d samples, %d of them closing or moving): closing %r, moving %r, progress %r, keys %s (wanted none, none, 0, none of the reply's); after Cancel: closing %r, "
                                 "progress %r (wanted the movement)" % (len(seen), len(moved_at_send), a.get("cover_closing"), a.get("cover_moving"), a.get("cover_p"), keys[:3],
                                                                        b.get("cover_closing"), b.get("cover_p")))
    r.case("IP-phoneframe-5.send-cut", run)


def reply_page_top_case(r):
    """The lead, 21 Nov (reply-device.log on 2da45e552, the real closed Duo): the reply's title stood 7 higher while listening (the keyboard
    down) and 11 lower for a moment when the header closed. The frame places the reply's page (`cover_page_y`) on the layer's top at rest and
    keeps it there in every state: open and still, listening, after the header opens and closes (sampled through the change). NOT JUDGED
    where the row serves no page box or the reply serves no dictation door."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        r.clock.sleep(stack_settle_s() + STEP_S * 3)
        top = lambda: float(r.state().get("cover_page_y") or 0)
        if "cover_page_y" not in r.state():
            r.ctl.send("fixture", "reset")
            return None, "the row serves no cover_page_y (a build before 21 Nov 22:xx)"
        rest = top()
        tops = []
        try:
            r.ctl.click(REPLY_DICTATE)
            r.clock.sleep(stack_settle_s() + STEP_S * 3)
            tops.append(("listening", top()))
            r.ctl.click(REPLY_DICTATE_STOP)
            r.clock.sleep(stack_settle_s() + STEP_S * 3)
            for _ in range(2):
                r.ctl.click(REPLY_HEADER)
                end_at = r.clock.now() + stack_settle_s() + STEP_S * 3
                while r.clock.now() < end_at:
                    tops.append(("header", top()))
                    r.clock.sleep(STEP_S)
        except Exception as e:      # noqa: BLE001 - the reply serves no dictation or header door on this build
            r.ctl.send("fixture", "reset")
            return None, "the reply's doors: %s" % str(e)[:120]
        r.ctl.send("fixture", "reset")
        off = [(w, round(y, 1)) for w, y in tops if abs(y - rest) > 1]
        return not off and rest != 0, "the page's top at rest %.1f; off it while listening or through the header's change: %s" % (rest, off[:4] or "none")
    r.case("IP-phoneframe-5.reply-page-top", run)


def cancel_scale_case(r):
    """The lead, 21 Nov (films q1 and the send on the real Duo, wave-w1): after a reply's Cancel the whole app was drawn shrunk at the top left
    (scale 0.585 and 0.638 read at rest on the real Duo): a device's frame keeps scale 1 and the stack its width on every sample, while the
    card closes and at rest (the rest-size rule is the test space's only)."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_CANCEL)
        samples, end_at = [], r.clock.now() + 1.5
        while r.clock.now() < end_at:
            st = r.state()
            samples.append((float(st.get("scale") or 0), float(st.get("stack_w") or 0), float(st.get("content_w") or 0), bool(st.get("cover_closing"))))
            r.clock.sleep(STEP_S)
        r.ctl.send("fixture", "reset")
        off = [x for x in samples if abs(x[0] - 1) > 0.001 or abs(x[1] - x[2]) > 0.5]
        return not off and bool(samples), "%d samples after Cancel (%d while closing); scale or stack off the content: %s" % (
            len(samples), sum(1 for x in samples if x[3]), off[:3] or "none")
    r.case("IP-phoneframe-5.cancel-keeps-scale", run)


def stack_wave_case(r):
    """The lead's decision of 21 Nov: on the stack form a reply's real send starts the wave: after it `rows mac-main.sendwave` holds a NEW run
    with pane "iphone-reply". NOT JUDGED where the app serves no wave rows."""
    def run():
        r.ctl.send("fixture", "reset")
        try:
            before = {x.get("run") for x in (r.ctl.rows(WAVE_ROWS) or []) if x.get("pane") == "iphone-reply"}
        except Exception as e:      # noqa: BLE001 - a build without the wave's rows
            return None, "no %s rows: %s" % (WAVE_ROWS, str(e)[:100])
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        r.ctl.type("Thanks, confirmed.")
        r.clock.sleep(stack_settle_s() + STEP_S)
        # the Send key's box as DRAWN at the press (the frame row's key_frames, the column's own on the Duo): wave-w5 on 678b98069 read no kept
        # box on either Duo, whose column stands past the app's screen box; the kept box before the press is no witness of that
        pre = r.state()
        at_rest = dict(zip(pre.get("keys") or [], pre.get("key_frames") or [])).get(REPLY_SEND) or pre.get("kept_send_key") or []
        r.ctl.click(REPLY_SEND)
        r.clock.sleep(STEP_S * 3)
        after = [x for x in (r.ctl.rows(WAVE_ROWS) or []) if x.get("pane") == "iphone-reply" and x.get("run") not in before]
        st = r.state()
        kept = st.get("kept_send_key") or []
        r.ctl.send("fixture", "reset")
        # wave-w4 (lead): the box kept is the key's AT REST before the press (the phone kept it 60 lower, carried down with the keyboard), in the
        # present arrangement (the closed Duo kept the opened Duo's)
        same = len(kept) == 4 and len(at_rest) == 4 and all(abs(a - b) <= 4 for a, b in zip(kept, at_rest))
        r.case("IP-phoneframe-5.send-key-kept", lambda: (None, "the row serves no kept_send_key") if "kept_send_key" not in st
               else (same and kept[2] > 0 and st.get("kept_send_key_arrangement") == st.get("arrangement"),
                     "after the send the kept box %s, the key at rest before the press %s (within 4), arrangement %r for %r" % (
                         kept, at_rest, st.get("kept_send_key_arrangement"), st.get("arrangement"))))
        return bool(after), "after a reply's send: new wave runs on pane iphone-reply %s" % ([x.get("run") for x in after] or "none")
    r.case("IP-phoneframe-5.reply-send-waves", run)


def reply_motion_case(r):
    """The lead, films q4 of 2da45e552. R-O1: ONE card on every frame of the opening (`cover_cards` 1, never 2). R-O2: the card's first frame
    comes the frame after the press (`cover_first_ms` under 50, the owner's operation bar). R-C1: after Cancel the foot is back (the card no
    longer closing) while the card is still drawn, in its last frames. NOT JUDGED on a build that serves no cover_cards."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.clock.sleep(stack_settle_s() + STEP_S)
        r.ctl.click(REPLY_FIELD)
        opening = []
        for _ in range(6):
            st = r.state()
            opening.append((st.get("cover_cards"), float(st.get("cover_first_ms") or 0)))
            r.clock.sleep(STEP_S / 2)
        r.clock.sleep(stack_settle_s())
        r.ctl.click(REPLY_CANCEL)
        back, end_at = [], r.clock.now() + 1.0
        while r.clock.now() < end_at:
            st = r.state()
            back.append((float(st.get("cover_card_h") or 0) > 0, bool(st.get("cover_closing"))))
            r.clock.sleep(STEP_S / 2)
        r.ctl.send("fixture", "reset")
        if opening and opening[0][0] is None:
            return None, "the row serves no cover_cards (a build before 21 Nov 19:xx)"
        one = all(c == 1 for c, _ in opening)
        first = max(ms for _, ms in opening)
        foot_in_time = any(drawn and not closing for drawn, closing in back)
        return one and 0 < first < 50 and foot_in_time, ("cards drawn while opening %s (wanted 1 on every sample); the press to the card's first frame %.0f ms (under "
                                                          "50); the foot back while the card is still drawn %s" % ([c for c, _ in opening], first, foot_in_time))
    r.case("IP-phoneframe-5.reply-motion", run)


def two_sources_case(r):
    """Several undo states in the ONE capsule (PhoneRegistry.undoSources, a0d0c99a3): a mail swiped Done (the inbox's note), then a reply sent
    (the reply's note): the capsule shows the NEWEST, the reply's, in its own words (the catalogue's "Sending to %@", PhoneUndoNote.sentence).
    NOT JUDGED while fewer than two sources are registered (a build before the reply's move)."""
    def run():
        r.ctl.send("fixture", "reset")
        r.ctl.click(SURFACE + ".list.row.1.swipe.right-short")
        first = r.wait_for(lambda: bool(r.ctl.rows("iphone-frame.undo")), True)
        r.ctl.click(SURFACE + ".list.row.0")
        r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread")
        r.ctl.click(REPLY_FIELD)
        r.ctl.type("Thanks, confirmed.")
        r.ctl.click(REPLY_SEND)
        r.clock.sleep(STEP_S * 3)
        row = (r.ctl.rows("iphone-frame.undo") or [{}])[0]
        r.ctl.send("fixture", "reset")
        if (row.get("sources") or 0) < 2:
            return None, "%r undo sources registered (the reply's registers in its move; until then this case waits)" % row.get("sources")
        words = row.get("words", "")
        return first and words.startswith("Sending to"), "after Done then a send: the capsule says %r (wanted the newest, the reply's \"Sending to …\")" % words
    r.case("IP-phoneframe-4.two-sources", run)


def ground_case(r, s, cid, field=None):
    """F5: paper under the foot, from the field's top through the space's bottom: no list line shows between the field and the bottom.
    `field`: the field's frame when the caller read it already (as Run.frame gives it)."""
    sc = s["scale"] or 1
    def ground():
        # red 3.1: the ground's box comes from the state row (the socket's `measure` serves no frame for that layer on the phone)
        if not s.get("ground_h"):
            return False, "no ground under the foot (ground_h %r)" % s.get("ground_h")
        g, fd = {"y": s["ground_y"] / sc, "h": s["ground_h"] / sc}, field or r.frame(s["field"], sc)
        bottom = s["origin_y"] / sc + s["space_h"]
        return g["y"] <= fd["y"] + 0.5 and g["y"] + g["h"] >= bottom - 0.5, "ground %.0f to %.0f; field top %.0f; the space ends %.0f" % (g["y"], g["y"] + g["h"], fd["y"], bottom)
    r.case(cid, ground)


def screen_ground(surface):
    # The ground the screen draws edge to edge, read from its own file; None when the file or the line is not found.
    rel = dict(SCREEN_GROUNDS).get(surface)
    path = os.path.join(ROOT, "Sources", "Features", rel) if rel else ""
    if not rel or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        # any edge set: the inbox draws `PhoneGround.list.ignoresSafeArea(.container)` (not the keyboard, search part r3); the bare-call-only pattern
        # found no ground there, and every column-ground case was NOT JUDGED (self-test red on lane/root 46f4153ad)
        m = re.search(r"PhoneGround\.(list|grouped)\.ignoresSafeArea\([^)]*\)", f.read())
    return m.group(1) if m else None


def column_ground_cases(r, s):
    # Red 4 F1: the column's ground is the screen's own, on the inbox and on Mailboxes (the way-out key's screen). Last of a launch: it
    # leaves the inbox.
    def ground():
        seen = [(s["surface"], s.get("column_ground"), screen_ground(s["surface"]))]
        r.ctl.click(KEY("way-out"))
        if r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-mailboxes") != "iphone-mailboxes":
            return None, "the way-out key did not open Mailboxes"
        t = r.state()
        seen.append((t["surface"], t.get("column_ground"), screen_ground(t["surface"])))
        if any(w is None for _, _, w in seen):
            return None, "a screen's own ground not found in its file: %s" % seen
        return all(g == w for _, g, w in seen), "; ".join("%s: column %s, screen %s" % x for x in seen)
    r.case("IP-phoneframe-2.column-ground", ground)


def space_cases(r, s, inp):
    space = inp["space"]
    w, h = [float(v) for v in space.split("x")]
    # a bar edge keeps the system column, or the drawn column's 84 when no system column is given (PhoneFrame.reserved, 20 Nov)
    want = "%dx%d" % (round(w - ((inp["system_column"] or DUO_COLUMN) if inp["edge"] else 0)), round(h))
    got = "%dx%d" % (round(s["space_w"]), round(s["space_h"]))
    r.case("IP-phoneframe-2.space-is-input", lambda: (s["input_space"] == space and got == want, "input %s (system column %g), laid out in %s (wanted %s)" % (s["input_space"], inp["system_column"], got, want)))
    r.case("IP-phoneframe-2.arrangement", lambda: (s["arrangement"] == expected_arrangement(space), "arrangement %s at %s (wanted %s)" % (s["arrangement"], space, expected_arrangement(space))))
    if not inp["edge"] and NAMED_SPACES.get(space) != "two-panes":
        r.case("IP-phoneframe-2.no-edge-foot", lambda: (s["mode"] == "foot" and s["edge"] == "", "no edge input, system edge %r: mode %s edge %r (the keys stay in the foot bar)" % (s["system_edge"], s["mode"], s["edge"])))


def duo_cases(r, s, inp):
    """The closed Duo: an edge resolved (the system's, or the test input). Placement `own` or `foot`, judged from the app's word, which must
    equal the input when one was given."""
    sc = s["scale"] or 1
    edge = s["edge"]
    place = s.get("column_place", "")
    r.case("IP-phoneframe-2.place", lambda: (place in ("own", "foot") and (not inp["place"] or place == inp["place"]) and (not inp["edge"] or edge == inp["edge"]),
                                             "placement %r (input %r), edge %r (input %r)" % (place, inp["place"], edge, inp["edge"])))
    app0, app1 = s["content_x"] / sc, (s["content_x"] + s["content_w"]) / sc
    beyond = (lambda x: x > app1) if edge == "trailing" else (lambda x: x < app0)
    fr = {k: r.frame(k, sc) for k in s["keys"] + [s["field"]]}
    fd = fr[s["field"]]
    cx = lambda f: f["x"] + f["w"] / 2
    if place == "foot":
        r.case("IP-phoneframe-2.foot-mode", lambda: (s["mode"] == "foot" and s["keys"] == [KEY("way-out"), KEY("field-key")], "mode %s keys %s" % (s["mode"], s["keys"])))
        three = [fr[KEY("way-out")], fd, fr.get(KEY("field-key"), fd)]
        cy = [f["y"] + f["h"] / 2 for f in three]
        r.case("IP-phoneframe-2.foot-row", lambda: (max(cy) - min(cy) <= 2 and [cx(f) for f in three] == sorted(cx(f) for f in three), "centres y %s" % [round(v) for v in cy]))
        r.case("IP-phoneframe-2.foot-in-app", lambda: (not any(beyond(cx(f)) for f in three), "centres x %s; the app's box %.0f to %.0f" % ([round(cx(f)) for f in three], app0, app1)))
        ground_case(r, s, "IP-phoneframe-2.foot-ground")
        r.case("IP-phoneframe-2.top-kept", lambda: (s.get("top_keys") == TOP_KEYS, "top keys %s (wanted %s: `foot` keeps the top bar)" % (s.get("top_keys"), TOP_KEYS)))
        column_ground_cases(r, s)
        return
    r.case("IP-phoneframe-2.column-mode", lambda: (s["mode"] == "column", "mode %s" % s["mode"]))
    r.case("IP-phoneframe-2.own-app-full", lambda: (abs(s["content_w"] / sc - s["space_w"]) <= 1 and abs(app0 - s["origin_x"] / sc) <= 1,
                                                    "the app's box %.0f wide from %.0f; the frame's space %.0f from %.0f" % (s["content_w"] / sc, app0, s["space_w"], s["origin_x"] / sc)))
    ranks = [COLUMN_RANK.get(x, 99) for x in s["slots"]]
    r.case("IP-phoneframe-2.column-order", lambda: (ranks == sorted(ranks) and s["slots"][:1] == ["way-out"] and s["slots"][-1:] == ["field-key"] and "field" not in s["slots"], "slots top to bottom %s" % s["slots"]))
    col = [fr[k] for k in s["keys"]]
    above = [fr[k] for k, sl in zip(s["keys"], s["slots"]) if sl != "field-key"] or col
    xs = [cx(f) for f in col]
    inset = s.get("system_column", 0)
    inside = (lambda x: beyond(x) and (not inset or (x < app1 + inset if edge == "trailing" else x > app0 - inset)))
    r.case("IP-phoneframe-2.own-keys-beyond", lambda: (all(inside(x) for x in xs) and max(xs) - min(xs) <= 2, "key centres x %s; the app's box %.0f to %.0f; stand-in column %g" % ([round(v) for v in xs], app0, app1, inset)))
    def axis():
        # red 3.3: the keys' layer is the app's box reaching the screen's edge. Its near side must be the app's own (a layer that moved with the keys,
        # as the round-2 HStack did, measured its room from its own moved side and read green while the keys were cut by the screen's edge).
        cw, pad = s.get("column_w", 0), s.get("key_edge_pad", 0)
        if not cw:
            return None, "the state row carries no column box"
        c0, c1 = s["column_x"] / sc, (s["column_x"] + cw) / sc
        near = abs((c0 - app0) if edge == "trailing" else (c1 - app1)) <= 1
        reach = (c1 > app1 + 1) if edge == "trailing" else (c0 < app0 - 1)
        gaps = [(c1 - (f["x"] + f["w"])) if edge == "trailing" else (f["x"] - c0) for f in col]
        return near and reach and all(abs(g - pad) <= 1 for g in gaps), "layer %.0f to %.0f, the app's box %.0f to %.0f; room from each key to the layer's far side %s (wanted %.1f)" % (c0, c1, app0, app1, [round(g, 1) for g in gaps], pad)
    r.case("IP-phoneframe-2.own-keys-axis", axis)
    top = s.get("keys_top", 0)
    r.case("IP-phoneframe-2.own-keys-top", lambda: (top > 0 and above[0]["y"] >= top - 1 and [f["y"] for f in col] == sorted(f["y"] for f in col), "first key top %.0f (wanted at or below %.0f); tops %s" % (above[0]["y"], top, [round(f["y"]) for f in col])))
    r.case("IP-phoneframe-2.field-at-foot", lambda: (fd["y"] > max(f["y"] + f["h"] for f in above) - 1 and fd["w"] >= s["space_w"] / 2, "field %.0fx%.0f at y %.0f; the column's keys end %.0f" % (fd["w"], fd["h"], fd["y"], max(f["y"] + f["h"] for f in above))))
    r.case("IP-phoneframe-2.field-ends-before-column", lambda: ((fd["x"] + fd["w"] <= app1 + 0.5) if edge == "trailing" else (fd["x"] >= app0 - 0.5), "field %.0f to %.0f; the app's box %.0f to %.0f" % (fd["x"], fd["x"] + fd["w"], app0, app1)))
    # duo.css `.fld.dfld{left:16px;right:4px}` (`.half.l` mirrored): 16 from the app's outer side (E2.1, SIDE_AIR_PT; was 12), 4 from the column's side
    outer = (fd["x"] - app0) if edge == "trailing" else (app1 - fd["x"] - fd["w"])
    inner = (app1 - fd["x"] - fd["w"]) if edge == "trailing" else (fd["x"] - app0)
    # from the SCREEN's bottom edge (`screen_bottom`, the frame's whole-screen layer), as duo.css places the field
    drop = s["screen_bottom"] / sc - (fd["y"] + fd["h"]) if s.get("screen_bottom") else None
    r.case("IP-phoneframe-2.field-inset", lambda: (abs(outer - 16) <= 1 and abs(inner - 4) <= 1 and abs(fd["h"] - 54) <= 1 and drop is not None and abs(drop - 30) <= 1,
                                                   "field %.1f from the app's outer side (16, E2.1), %.1f from the column's side (drawn 4), %.1f tall (drawn 54), %s from the screen's bottom (drawn 30)"
                                                   % (outer, inner, fd["h"], None if drop is None else round(drop, 1))))
    # duo.css `.k{margin-top:10px}`: every column key (its circle AND its word, the measured frame) ends at least 10 above the next, the field's
    # key included, on the device's real column height. A cap's note is drawn under the cap, outside its keys' frames: not judged here.
    def room():
        caps = s.get("caps") or [""] * len(s["keys"])
        col = sorted(((fr[k], c) for k, c in zip(s["keys"], caps) if fr.get(k)), key=lambda fc: fc[0]["y"])
        # two keys of one glass cap (the rocker) stand together by design: no room between them is drawn
        gaps = [round(b["y"] - (a["y"] + a["h"]), 1) for (a, ca), (b, cb) in zip(col, col[1:]) if not (ca and ca == cb)]
        return (bool(gaps) and min(gaps) >= 9, "room between the column's keys, top to bottom: %s (drawn at least 10)" % gaps)
    r.case("IP-phoneframe-2.column-room", room)
    fk = fr.get(KEY("field-key"))
    r.case("IP-phoneframe-2.field-key-level", lambda: (None, "no field key drawn") if fk is None else (fd["y"] - 4 <= fk["y"] <= fd["y"] + fd["h"] / 2, "field top %.0f, height %.0f; the field's key top %.0f" % (fd["y"], fd["h"], fk["y"])))
    ground_case(r, s, "IP-phoneframe-2.foot-ground")
    top = s.get("top_keys")
    r.case("IP-phoneframe-2.top-once", lambda: (None, "the state row carries no top_keys") if top is None else
           (not top, "top keys drawn %s beside the column's %s (wanted none at the top)" % (top, s["keys"])))
    column_top_cases(r, s)
    more_cases(r, s)
    column_ground_cases(r, s)


def more_cases(r, s):
    # Red 5, as the inbox's set stands since 19 Nov (InboxPhoneKeys: no three-dot key, "Settings is reached from the Mailboxes screen's foot"):
    # with the top keys gone, the column's Mailboxes key opens Mailboxes and ITS Settings key opens Settings (visible outcomes); then back.
    # The old case clicked `tools.1.settings`, a three-dot menu item, on the key that is Select: nothing there (the Duo device run, 15:47).
    def reach():
        way = KEY("way-out")
        if way not in s["keys"]:
            return False, "no Mailboxes key in the column: keys %s" % s["keys"]
        r.ctl.click(way)
        on = r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-mailboxes")
        if on != "iphone-mailboxes":
            return False, "the column's Mailboxes key opened %r" % on
        mb = r.state()
        drawn = MB_SETTINGS in (mb.get("keys") or [])
        if drawn:
            r.ctl.click(MB_SETTINGS)
        got = r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-settings") if drawn else on
        r.ctl.send("fixture", "reset")
        back = r.wait_for(lambda: r.ctl.uistate().get("surface"), SURFACE)
        if back != SURFACE:
            return None, "reset did not land on the inbox"
        return drawn and got == "iphone-settings", "Mailboxes from the column; its Settings key drawn %s (keys %s); it opened %s" % (drawn, mb.get("keys"), got)
    r.case("IP-phoneframe-2.settings-from-column", reach)


NOT_DUO = ("NOT A DUO PICTURE: this launch draws the app in a box shrunk to %.2f inside an iPhone window; what the frame draws inside the box "
           "can be read, but a pushed or presented page is laid by the window (the iPhone's insets and width), so its picture proves nothing about the Duo")


BLOCK_KINDS = {"occlusion", "division"}
BLOCK_DOOR = "iphone-frame.test.block-end."   # PhoneColumnTop.doors (ruling K1.4): .<n>, .none, .release; test copies only


REST_S = 3.0   # the lead's probe (rest-probe.md, probe 2): the picture taken 3 s after the mail opened, nothing read since the tap


def rest_case(r, s):
    """Ruling K1.5 d (the lead's probes of 24 Nov on 8932210e0 with 584169bfc: a mail open on the closed Duo, nothing read, the first key drawn
    at 161 while the system's block ends at 174; it moved only when a test served the row): with a mail open on the closed Duo and NO read of
    `rows iphone-frame.system-block` before it, the column's first key's box (`measure`, which starts no pass) has its top at the block's end,
    read from the row only AFTER the measure. judge runs it before any other case serves that row or clicks a block door. Only the lead's
    device run proves it; the self-test's stand-in models the app's passes."""
    def run():
        r.ctl.click(SURFACE + ".list.row.0")
        try:
            if r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-thread") != "iphone-thread":
                return None, "the first row did not open the mail"
            r.clock.sleep(stack_settle_s() + REST_S)   # at rest: the push settled, then nothing done for REST_S
            st = r.state()                             # the state row starts no pass (its keys_top is the drawn top, PhoneFrameFeature.swift)
            first = (st.get("keys") or [None])[0]
            if not first:
                return None, "the open mail's column serves no key (keys %r)" % st.get("keys")
            y = float(r.ctl.measure(first)["frame"]["y"])   # the box first, global points
            b = r.ctl.rows("iphone-frame.system-block")[0]   # the row only after it (its serve runs a pass)
        finally:
            r.ctl.send("fixture", "reset")
            r.wait_for(lambda: r.ctl.uistate().get("surface"), SURFACE)
        end = b.get("block_end")
        said = "the first key %s drawn at %.2f with nothing read; then the row: block_end %r, source %r, injected %r, events %r" % (
            first, y, end, b.get("source"), b.get("injected"), b.get("events"))
        if not isinstance(end, (int, float)) or isinstance(end, bool) or end < 0:
            return None, "the system reports no block in the column: nothing to judge | " + said
        return abs(y - float(end)) <= 0.5 and b.get("injected") is False, said + " (wanted the key's top at the end within 0.5)"
    r.case("IP-phoneframe-2.first-key-at-the-block-at-rest", run)


def column_top_cases(r, s, opened_only=False):
    """Ruling K1.2 final on the closed Duo (placement `own`), through the test door (K1.4, marked injected): the first key's top (its
    measured box, global points) is the block's end on the closed screen; the opened column keeps the closed height; a change moves the key
    and no served frame stands it in the block; with no block, DUO_COLUMN_KEYS_TOP_PT. FR4: `opened_only` (the step `--opened-only`, launched
    in the real opened pose) runs the opened-column case alone, at scale 1."""
    from lib.fixture import const
    first = KEY("way-out") if opened_only else s["keys"][0]
    block = lambda: r.ctl.rows("iphone-frame.system-block")[0]
    key_y = lambda: float(r.ctl.measure(first)["frame"]["y"])
    def door(word):
        try:
            got = r.ctl.click(BLOCK_DOOR + word)
        except Exception as e:   # an app with no such door (the build of cfb400274) refuses the click
            raise AssertionError("door %s: %s: %s" % (BLOCK_DOOR + word, type(e).__name__, e))
        if isinstance(got, dict) and got.get("ok") is False:
            raise AssertionError("door %s refused" % (BLOCK_DOOR + word))
    def release():
        try:
            door("release")
        except Exception:
            pass
    def guarded(fn):
        def run():
            try:
                return fn()
            except AssertionError as e:   # no door (the build of cfb400274): red, never not judged
                return False, str(e)
            finally:
                release()
        return run
    def under():
        seen = []
        for n in (174, 200, 230):
            door(str(n))
            b = r.wait_for(lambda: block().get("block_end"), float(n)) and block()
            seen.append((n, round(key_y(), 2), b.get("block_end"), b.get("injected"), b.get("source")))
        ok = all(abs(y - n) <= 0.5 and inj is True and src == "system" for n, y, _e, inj, src in seen)
        return ok, "injected end, the first key's top, served end, injected, source: %s (wanted the top at the end within 0.5)" % seen
    if not opened_only:   # FR4: the opened step runs the opened-column case alone
        r.case("IP-phoneframe-2.first-key-under-the-system-block", guarded(under))
    over = lambda: first in (r.state().get("column_overflow") or [])
    def read_opened(n, shrunk):
        """The opened column's first key after the closed end n was read: ("judged", (n, arrangement, its own end, the closed top kept, the
        key's top, wanted, scale)), ("not shown", words) when the fit rule leaves the key out of the test's SHRUNK opened space (FR4), or
        ("not judged" | "fail", words)."""
        r.wait_for(lambda: r.state().get("arrangement"), "two-panes")
        # FR1, the lead's ruling R2 (a3a580b4c, 24 Nov 01:43: no column beside an empty reader, PhoneFrame.swift `PhonePanes.readerEmpty()`):
        # on the two panes the column stands only once the panes' M1 has opened a mail (DuoPanesActs.keepAMailOpen, on the side pane's
        # appear), after the arrangement's own change. Read on the app's word for what it draws (`iphone-duo.drawn`, the column's items,
        # PhoneFrameDrawnSet), never a sleep (the device's line 47: measured at once, "nothing on screen carries that id"). FR4: a key the
        # fit rule leaves out (`column_overflow`) stands in no listing: either word ends the wait
        if not getattr(r.ctl, "no_column_wait", False):   # the self-test's broken copy: measured at once, as before
            drawn = lambda: (r.ctl.rows("iphone-duo.drawn") or [{}])[0]
            listed = lambda: first in [i.get("id") for i in drawn().get("items") or [] if i.get("half") == "column"]
            if r.wait_for(lambda: listed() or over(), True) is not True:
                d, st = drawn(), r.state()
                return "not judged", "closed end %d: the opened column did not stand within %.0f s (reader %r, column %s; the state row: column_drawn %r, keys %s; R2: none beside an empty reader)" % (
                    n, WAIT_S, d.get("reader"), [i.get("id") for i in d.get("items") or [] if i.get("half") == "column"], st.get("column_drawn"), st.get("keys"))
        # FR3 (the lead's device run on 42fa75a89, duo-frame.log line 47: the drawn listing named the key, the walk found no element):
        # the listing is the model's word (PhoneFrameDrawnSet); `measure` walks the accessibility tree the screen publishes after it.
        # Wait by fact for the key ON SCREEN (the walk finds it), or for the fit rule's word that it is left out
        def on_screen():
            try:
                key_y()
                return True
            except Exception:
                return False
        if not getattr(r.ctl, "no_measure_wait", False):   # the self-test's broken copy: measured at once after the listing, as before
            if r.wait_for(lambda: on_screen() or over(), True) is not True:
                st = r.state()
                return "not judged", "closed end %d: the opened column lists %s but no element carries it within %.0f s (the state row: keys %s, column_overflow %s, column_fit %r, scale %r)" % (
                    n, first, WAIT_S, st.get("keys"), st.get("column_overflow"), st.get("column_fit"), st.get("scale"))
            if not on_screen() and over():
                # FR4 (the device's line 47 of cca1bed9e: at the end 220 the fit rule left every key out of the space shrunk to 0.40): the
                # shrunk space cannot show this end; the opened step (`--opened-only`, the real opened pose at scale 1) judges it
                st = r.state()
                words = "closed end %d: %s is left out by the fit rule (column_overflow %s, column_fit %r, scale %r)" % (
                    n, first, st.get("column_overflow"), st.get("column_fit"), st.get("scale"))
                return ("not shown", words + ": not shown in the shrunk space: judged in the opened step") if shrunk else ("fail", words + " at the real opened pose")
        b = block()
        own = b.get("block_end", -1)
        want = max(float(own), float(n)) if own is not None and own >= 0 else float(const("DUO_COLUMN_KEYS_TOP_PT"))
        if not getattr(r.ctl, "no_settle_wait", False):   # FR3: a movement still running is read once it has ended (line 48 below)
            r.wait_for(lambda: abs(key_y() - want) <= 0.5, True)
        y = key_y()
        return "judged", (n, b.get("arrangement"), own, b.get("keys_top_closed_last"), round(y, 2), want, r.state().get("scale"))
    right = lambda seen: all(arr == "two-panes" and last == n and abs(y - want) <= 0.5 for n, arr, _own, last, y, want, _sc in seen)
    def opened():
        seen, held = [], []
        for n in (174, 220):
            door(str(n))
            r.wait_for(lambda: block().get("block_end"), float(n))
            r.ctl.send("layout", "space", "951x669")
            # FR1 (the lead's device run on 492ec9d7e, duo-frame.log lines 47 to 49): a read below that failed left the opened space for the rest
            # of the run (`fixture reset` keeps the layout verb's space, PhoneLayoutVerb.swift), and the next cases read the closed screen's
            # figures in the opened space shrunk to 382/951 (line 49: keys_top 400.81 = 161 x 951 / 382). The closed space comes back whatever
            # happened; `no_space_restore` is the self-test's broken copy (back only after a read that worked, as before)
            done = False
            try:
                kind, got = read_opened(n, shrunk=True)
                if kind == "not judged":
                    return None, "%s; %s" % (got, seen)
                (seen if kind == "judged" else held).append(got)
                done = True
            finally:
                if done or not getattr(r.ctl, "no_space_restore", False):
                    r.ctl.send("layout", "space", "launch")
                    r.wait_for(lambda: r.state().get("arrangement"), s["arrangement"])
        said = "closed end, opened arrangement, its own end, closed top kept, the first key's top, wanted, scale: %s" % seen
        if not right(seen):
            return False, said + ("; " + "; ".join(held) if held else "")
        if held and getattr(r.ctl, "fr4_broken", "") != "overflow-counted":   # FR4: an end the shrunk space cannot show is never PASS
            return None, said + "; " + "; ".join(held)
        return True, said
    if opened_only:
        def opened_real():
            # FR4 (the lead's order, 1 Dec 05:10): the end 220 cannot show in the closed launch's shrunk opened space, so the case is judged
            # where the opened screen is real: launched opened (scale 1), each closed end read in the closed space (`layout space 466x678`,
            # the stack with the system's column: the door's injected end counts there, PhoneColumnTop.decide), then the launch's own space
            if s.get("arrangement") != "two-panes" or not s.get("edge") or s.get("column_place") != "own":
                return None, "not the opened Duo with the system's column in `own` (arrangement %r, edge %r, placement %r): the opened step reads nothing" % (
                    s.get("arrangement"), s.get("edge"), s.get("column_place"))
            seen, bad = [], []
            for n in (174, 220):
                if getattr(r.ctl, "fr4_broken", "") != "closed-top-unset":   # the broken copy: no closed screen read, the door alone
                    r.ctl.send("layout", "space", "466x678")
                    try:
                        if r.wait_for(lambda: r.state().get("arrangement"), "stack") != "stack":
                            return None, "closed end %d: the closed space did not stand (arrangement %r); %s" % (n, r.state().get("arrangement"), seen)
                        door(str(n))
                        r.wait_for(lambda: block().get("block_end"), float(n))
                    finally:
                        r.ctl.send("layout", "space", "launch")
                else:
                    door(str(n))
                kind, got = read_opened(n, shrunk=False)
                if kind == "not judged":
                    return None, "%s; %s" % (got, seen)
                (seen if kind == "judged" else bad).append(got)
            ones = all(sc is not None and abs(float(sc) - 1) <= 0.001 for *_x, sc in seen)
            said = "the real opened pose: closed end, opened arrangement, its own end, closed top kept, the first key's top, wanted, scale: %s%s" % (
                seen, "; " + "; ".join(bad) if bad else "")
            return not bad and ones and right(seen), said
        r.case("IP-phoneframe-2.opened-column-keeps-the-closed-height", guarded(opened_real))
        return
    r.case("IP-phoneframe-2.opened-column-keeps-the-closed-height", guarded(opened))
    def follows():
        door("174")
        r.wait_for(lambda: block().get("block_end"), 174.0)
        # FR3 (the lead's device run on 42fa75a89, line 48: "the first key at 220.00 under the end 174", then 266, 231.57, 221.16, 220): the
        # opened space's return moves the key UP with the frame's swap movement (PhoneColumnTop.move; .smooth over MOTION_MAX_MS, a big move
        # only because the test's opened space is shrunk to 382/951 on the closed screen), and SwiftUI adds what is left of it to the next
        # place (266 = 220 + 46, as 220 = 174 + 46). The case's place before the change is read once that movement has ended (by fact: the
        # key at the end); never: the read below stays as it is and the case fails on it
        if not getattr(r.ctl, "no_settle_wait", False):   # the self-test's broken copy: read at once, as before
            r.wait_for(lambda: abs(key_y() - 174) <= 0.5, True)
        before = key_y()
        door("220")
        frames = []
        for _ in range(6):   # every served frame from the change on, one step apart
            frames.append(round(key_y(), 2))
            r.clock.sleep(STEP_S)
        ok = abs(before - 174) <= 0.5 and all(y >= 220 - 0.5 for y in frames) and abs(frames[-1] - 220) <= 0.5
        return ok, "the first key at %.2f under the end 174; after the end moved to 220 its served tops %s (wanted each at or under 220)" % (before, frames)
    r.case("IP-phoneframe-2.first-key-follows-a-change", guarded(follows))
    def constant():
        door("none")
        c = float(const("DUO_COLUMN_KEYS_TOP_PT"))
        r.wait_for(lambda: block().get("source"), "constant")
        b, st = block(), r.state()
        y = r.frame(first, st["scale"])["y"]
        ok = b.get("source") == "constant" and b.get("block_end") == -1 and abs(float(st.get("keys_top", 0)) - c) <= 0.5 and y >= c - 1
        return ok, "no block: source %r, end %r, keys_top %r (the ledger's %g), the first key at %.1f" % (b.get("source"), b.get("block_end"), st.get("keys_top"), c, y)
    r.case("IP-phoneframe-2.no-system-block-keeps-the-constant", guarded(constant))
    def said():
        # FR2 C (the lead's ruling, 1 Dec 03:0x: a test row says what is drawn): `keys` stays the SERVED set, `column_drawn` says whether the
        # column is DRAWN (false beside an empty reader, ruling R2). On the closed screen the column stands: the row says so, and the frame's
        # own drawn listing (`iphone-duo.drawn`) agrees
        st = r.state()
        if "column_drawn" not in st:
            return None, "the row serves no column_drawn (a build before FR2)"
        col = [i.get("id") for i in (r.ctl.rows("iphone-duo.drawn") or [{}])[0].get("items") or [] if i.get("half") == "column"]
        ok = st.get("column_drawn") is True and bool(st.get("keys")) and first in col
        return ok, "the closed screen: column_drawn %r, keys %s, the drawn listing's column %s (wanted true, the first key in both)" % (st.get("column_drawn"), st.get("keys"), col)
    r.case("IP-phoneframe-2.column-drawn-said", said)


def system_block_case(r, s):
    """Ruling K1.1: `rows iphone-frame.system-block` serves what the system reports (read true; every region with its kind, frame, margins and
    active flag, lists of one length; the safe box's four sides; the status bar frame) and the first key's top IN FORCE: the state row's
    `keys_top`, with its source word (system or constant). The log's writes never failed."""
    def judge_row():
        try:
            rows = r.ctl.rows("iphone-frame.system-block")
        except Exception as e:   # an app that serves no such row (the build of d8b92f1d0): red, never not judged
            return False, "no row iphone-frame.system-block (%s: %s)" % (type(e).__name__, e)
        if not rows:
            return False, "no row iphone-frame.system-block"
        b = rows[0]
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        quad = lambda v: isinstance(v, list) and len(v) == 4 and all(num(x) for x in v)
        n = b.get("regions")
        lists = [b.get(k) for k in ("region_kinds", "region_frames", "region_margins", "region_active")]
        off = []
        if b.get("read") is not True:
            off.append("read %r (the system not read)" % b.get("read"))
        if not (num(n) and all(isinstance(l, list) and len(l) == n for l in lists)):
            off.append("regions %r, list lengths %s" % (n, [len(l) if isinstance(l, list) else None for l in lists]))
        else:
            if not all(k in BLOCK_KINDS for k in lists[0]):
                off.append("kinds %s" % lists[0])
            if not all(quad(f) for f in lists[1]) or not all(quad(m) for m in lists[2]) or not all(isinstance(a, bool) for a in lists[3]):
                off.append("a frame, margins or active flag of the wrong kind")
        if b.get("safe_source") != "boxes":   # the lead, 24 Nov 13:2x: the safe box is derived from the frame's boxes and says so
            off.append("safe_source %r (wanted boxes)" % b.get("safe_source"))
        if not quad(b.get("safe")) or not quad(b.get("status")):
            off.append("safe %r status %r" % (b.get("safe"), b.get("status")))
        if b.get("source") not in ("system", "constant") or not num(b.get("keys_top")) or abs(b.get("keys_top", 0) - float(s.get("keys_top") or 0)) > 0.5:
            off.append("keys_top %r source %r; the state row's keys_top %r" % (b.get("keys_top"), b.get("source"), s.get("keys_top")))
        if b.get("log_failed", 1) != 0 or b.get("log_keep") != 200:
            off.append("log failed %r (%r), keep %r" % (b.get("log_failed"), b.get("log_failure"), b.get("log_keep")))
        said = "read %r; %r regions %s at %s (margins %s, active %s); safe %s; status %s; keys_top %r from %r; %r passes, %r lines logged, %r written" % (
            b.get("read"), n, lists[0], lists[1], lists[2], lists[3], b.get("safe"), b.get("status"), b.get("keys_top"), b.get("source"),
            b.get("passes"), b.get("log_lines"), b.get("log_written"))
        return not off, ("; ".join(off) + " | " + said) if off else said
    r.case("IP-phoneframe-0.system-block-served", judge_row)


def scale_case(r, s):
    """Every driven launch says whether its pictures are the device's own (lead, 20 Nov): `scale_ok` is true at scale 1 only."""
    sc, ok = float(s.get("scale") or 0), s.get("scale_ok")
    r.case("IP-phoneframe-0.scale-label", lambda: (isinstance(ok, bool) and ok == (sc >= 1),
                                                   "%s (scale %.3f, scale_ok %r)" % (NOT_DUO % sc if sc < 1 else "scale 1: the pictures are the device's own", sc, ok)))


def standin_case(r, s, inp):
    # Red 4 F3: a stand-in launch says in words that its pictures are not the Duo; judged on the app running the stand-in it was given.
    want = inp["system_column"]
    got = float(s.get("system_column") or 0)
    r.case("IP-phoneframe-2.standin-not-duo", lambda: (got == want, "%s (stand-in column %g, the app's %g)" % (STANDIN_WORDS, want, got)))


def source_cases(r, folder):
    texts = {}
    for name in sorted(os.listdir(folder)):
        if name.endswith(".swift"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                texts[name] = f.read()
    code = lambda t: "\n".join(l.split("//")[0] for l in t.splitlines())
    lit = ["%s:%d" % (n, i + 1) for n, t in texts.items() for i, l in enumerate(t.splitlines()) if re.search(r"\b(466|678|951|669|469)\b", l)]
    r.case("IP-phoneframe-src.literals", lambda: (not lit, "Duo sizes typed: %s" % lit if lit else "no Duo size in %d files" % len(texts)))
    m = re.search(r"static func resolve\([^)]*\)[^{]*\{(.*?)\n    \}", code(texts.get("PhoneArrangementRule.swift", "")), re.S)
    r.case("IP-phoneframe-src.edge", lambda: (None, "PhoneBarEdge.resolve not found") if not m else (not re.search(r"width|height|size|space|UIScreen|UIDevice|orientation", m.group(1)), "resolve body: %s" % " ".join(m.group(1).split())))
    stacks = [n for n, t in texts.items() if re.search(r"NavigationStack\s*[({]", code(t))]
    r.case("IP-phoneframe-src.one-stack", lambda: (not stacks, "NavigationStack( in %s" % stacks if stacks else "none in the frame"))
    # the key button, the bar and the field: three files since the split of 20 Nov (framelook FL81), read as one text
    bars = code("\n".join(texts.get(f, "") for f in ("PhoneFrameBars.swift", "PhoneFootBar.swift", "PhoneFootField.swift")))
    frame = code(texts.get("PhoneFrame.swift", ""))
    ok = "safeAreaBar(edge:" in bars and "safeAreaInset(edge:" in bars and "ZStack" not in frame and ".phoneFootBarPlacement" in frame
    r.case("IP-phoneframe-src.bar-content", lambda: (ok, "the foot placed with safeAreaBar / safeAreaInset; no ZStack in PhoneFrame.swift" if ok else "the foot is not bar content, or the frame draws a ZStack"))
    bad = ["%s:%d" % (n, i + 1) for n, t in texts.items() for i, l in enumerate(code(t).splitlines())
           if re.search(r"ignoresSafeArea\(\s*\)|safeAreaInsets|\.safeArea\b|edgeInsets", l)
           and not (n == "PhoneFrame.swift" and "footUnder = PhoneFootKeyboard.under(laid: outer.safeAreaInsets.bottom)" in l)]   # SC2g (pin moved, its meaning kept for every other line): departure F6's one listed read (docs/lanes/duo-skill-apply.md section 10)
    r.case("IP-phoneframe-src.app-masked", lambda: ((".mask {" in frame and "ignoresSafeArea(.container, edges: kept)" in frame), "the app masked to its own box at the reported edge" if ".mask {" in frame else "no mask: the app may draw under the system's column"))
    decl = dict(re.findall(r'PhoneFrameGrounds\.add\(surface: "([^"]+)", ground: \.(list|grouped)', code(texts.get("PhoneFrameRegistration.swift", ""))))
    drawn = "PhoneFrameGrounds.ground(for:" in frame and ".background { ground.color.ignoresSafeArea(" in frame
    def grounds():
        want = [(sf, screen_ground(sf)) for sf, _ in SCREEN_GROUNDS]
        if any(w is None for _, w in want):
            return None, "a screen's own ground not found in its file: %s" % want
        off = ["%s: column %s, screen %s" % (sf, decl.get(sf, "list"), w) for sf, w in want if decl.get(sf, "list") != w]
        said = "the frame draws the screen's ground" if drawn else "PhoneFrame.swift does not draw PhoneFrameGrounds' ground"
        return drawn and not off, said + ("; differ: %s" % off if off else "; %d screens agree" % len(want))
    r.case("IP-phoneframe-src.column-ground", grounds)
    r.case("IP-phoneframe-src.no-inset-read", lambda: (not bad, "a bare ignoresSafeArea() or an inset read: %s" % bad if bad else "none"))
    # the phrase's cut form (lead, 20 Nov): one line ending with dots, never shrunk below the field's type, the microphone its own sibling after
    # it (never laid over it); and the foot's outer numbers the drawn ones
    m_field = re.search(r"struct PhoneFootField: View \{(.*?)\n\}", code(texts.get("PhoneFootField.swift", "")), re.S)
    fbody = m_field.group(1) if m_field else ""
    metrics = code(texts.get("PhoneMetrics.swift", ""))
    def cut_clear():
        line = ".phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1).truncationMode(.tail)" in fbody
        never_smaller = "minimumScaleFactor" not in fbody
        mic_after = "if let mic {" in fbody and fbody.find("if let mic {") > fbody.find("Text(Words.text(field.word))") and ".overlay" not in fbody
        # unit E2.1 (edge-air, pin moved): the outer inset is the ledger's SIDE_AIR_PT (16, read by PhoneMetrics.sideAir), was the drawn 10
        outer = (re.search(r"static let footInset: CGFloat = sideAir\b", metrics) is not None and re.search(r"static let sideAir = CGFloat\(WhooshConstants\.SIDE_AIR_PT\)", metrics) is not None
                 and re.search(r"static let footGap: CGFloat = 8\b", metrics) is not None)
        return (line and never_smaller and mic_after and outer, "one line ending with dots %s; never smaller %s; the microphone its own sibling after the phrase %s; "
                "the outer numbers SIDE_AIR_PT and 8 %s" % (line, never_smaller, mic_after, outer))
    r.case("IP-phoneframe-src.field-cut-clear", cut_clear)
    r.case("IP-phoneframe-src.system-block-served", lambda: system_block_source(texts, code))
    r.case("IP-phoneframe-src.column-top-follows", lambda: column_top_source(texts, code))
    r.case("IP-phoneframe-src.block-read-once", lambda: block_read_once_source(texts, code))
    app_window = os.path.join(ROOT, "Sources", "App", "WindowControl.swift")
    window_text = code(open(app_window, encoding="utf-8").read()) if os.path.exists(app_window) else ""
    r.case("IP-phoneframe-src.block-read-on-events", lambda: block_events_source(texts, code, window_text))


def block_events_source(texts, code, app_window):
    """Ruling K1.5 a, b (the lead's probes on 8932210e0 with 584169bfc: at rest nothing asked a pass after the launch's first ones; the keys
    stood at the typed 161 until a test served the row). It READS THE SOURCE ONLY; the device run is the proof. Each of the app's own events
    asks a pass. (b) final: the strip reads the regions in its updateConstraints (UIKit re-runs it when they change, Apple's
    UIViewReservedRegion page), runs the pass, then super; (a) reduced: the first read after the strip is placed and the scene becoming
    active, each ONE pass on the main actor's next turn (no timer); no hook for the pages or the keyboard. Red on 584169bfc."""
    sb = code(texts.get("PhoneSystemBlock.swift", ""))
    top = code(texts.get("PhoneColumnTop.swift", ""))
    frame = code(texts.get("PhoneFrame.swift", ""))
    st = code(texts.get("PhoneFrameState.swift", ""))
    cover = code(texts.get("PhoneFrameStateCover.swift", ""))
    ask = re.search(r"static func ask\(_ e: Event\) \{(.*?)\n    \}", sb, re.S)
    abody = ask.group(1) if ask else ""
    sm = re.search(r"final class PhoneBlockStrip: UIView \{(.*?)\n\}", top, re.S)
    sbody = sm.group(1) if sm else ""
    uc = re.search(r"override func updateConstraints\(\) \{(.*?)\n    \}", sbody, re.S)
    ucb = uc.group(1) if uc else ""
    got = {
        "an ask is one pass on the next turn": "guard !askPending else { return }" in abody and "Task { @MainActor in defer { askPending = false }; pass() }" in abody,
        # (b) final: the regions read inside updateConstraints, then the pass, then super; UIKit calls it for this view
        "the strip reads in updateConstraints": "reservedRegions(kind: .occlusion" in ucb and "reservedRegions(kind: .division" in ucb
            and 0 <= ucb.find("reservedRegions(kind:") < ucb.find("PhoneSystemBlock.pass()") < ucb.find("super.updateConstraints()"),
        "UIKit calls it": "override class var requiresConstraintBasedLayout: Bool { true }" in sbody and "setNeedsUpdateConstraints()" in sbody,
        "the strip placed": "PhoneSystemBlock.ask(.stripPlaced)" in top,
        # unit ST2 (edge-air, pin moved): the scene's phase is watched by its own leaf, PhoneScenePhaseWatch.swift, not by the frame's body
        "the scene active": re.search(r"\.onChange\(of: scenePhase, initial: true\) \{[^\n]*PhoneSystemBlock\.ask\(\.active\)", code(texts.get("PhoneScenePhaseWatch.swift", ""))) is not None,
        # (a) reduced (the lead's ruling): no hook for the root stack's pages or the keyboard
        "no page or keyboard hook": "PhoneSystemBlock.ask(.page)" not in frame and "ask(.keyboard)" not in cover and "ask(.arrangement)" not in st
            and "PhoneSystemBlock.ask(" not in app_window,
        "no timer": not re.search(r"\bTimer\b|CADisplayLink|TimelineView|DispatchSourceTimer|asyncAfter|Task\.sleep", sb + top),
    }
    off = [k for k, v in got.items() if not v]
    return not off, ("source only (the device run is the proof): every event present %s" % sorted(got)) if not off else "source only: missing %s" % off


def block_read_once_source(texts, code):
    """Ruling K1.4 (the lead's device run on d9a126166: the hidden Duo's app crashed as the hinge opened, the strip's layoutMarginsDidChange ->
    pass -> decide -> keepStrip -> addSubview -> layoutMarginsDidChange with no end). It READS THE SOURCE ONLY; the device run is the proof.
    (a) a pass asked while one runs does not start: it is folded into one pass after; (b) keepStrip returns at once when the strip stands in
    that window at that place, and keeps the view before adding it; (c) a read never places the strip: decide asks for one placement on the
    main actor's next turn, the only call of keepStrip. Red on f8e71e377's files."""
    sb = code(texts.get("PhoneSystemBlock.swift", ""))
    top = code(texts.get("PhoneColumnTop.swift", ""))
    pas = re.search(r"static func pass\(\) \{(.*?)\n    \}", sb, re.S)
    pbody = pas.group(1) if pas else ""
    keep = re.search(r"static func keepStrip\(in window: UIWindow, trailing: Bool\) \{(.*?)\n    \}", top, re.S)
    kbody = keep.group(1) if keep else ""
    dec = re.search(r"static func decide\(_ r: inout PhoneSystemBlock\.Reading\) \{(.*?)\n    \}", top, re.S)
    dbody = dec.group(1) if dec else ""
    calls = [m.start() for m in re.finditer(r"keepStrip\(in: window", top)]
    task = re.search(r"Task \{ @MainActor in\n(?:(?!\n        \}).)*keepStrip\(in: window", top, re.S)   # the one call stands in the next-turn task
    got = {
        "(a) a pass inside a pass is folded": "if running { askedAgain = true; asksFolded += 1; return }" in pbody and "running = true" in pbody
            and "defer { running = false }" in pbody and "while askedAgain {" in pbody,
        "(b) nothing done when in place": "if let s = strip, s.window === window, s.frame == frame, s.autoresizingMask == mask { return }" in kbody,
        "(b) kept before it is added": 0 <= kbody.find("strip = v") < kbody.find("window.insertSubview(v, at: 0)"),
        "(c) no placement inside a read": bool(dbody) and "keepStrip(" not in dbody and "askStrip()" in dbody and len(calls) == 1 and task is not None,
    }
    off = [k for k, v in got.items() if not v]
    return not off, ("source only (the device run is the proof): every part present %s" % sorted(got)) if not off else "source only: missing %s" % off


def column_top_source(texts, code):
    """Ruling K1.2 final a, d, f: the column is handed the top PhoneColumnTop decides (never the typed constant); the block is the ACTIVE
    occlusion regions only; a plain UIView in the column's strip reads the block again in its own layout and when its margins follow the safe
    area; no timer, display link or notification in the reader or the rule. Red on the files of cfb400274 (no PhoneColumnTop.swift)."""
    top = code(texts.get("PhoneColumnTop.swift", ""))
    frame = code(texts.get("PhoneFrame.swift", ""))
    both = top + "\n" + code(texts.get("PhoneSystemBlock.swift", ""))
    strip = re.search(r"final class PhoneBlockStrip: UIView \{(.*?)\n\}", top, re.S)
    sbody = strip.group(1) if strip else ""
    got = {
        "column handed the decided top": "top: PhoneColumnTop.shared.top" in frame and "top: PhoneMetrics.columnKeysTopClosed" not in frame,
        "active occlusion only": 'r.kind == "occlusion" && r.active' in top,
        "strip re-reads in its layout": re.search(r"override func layoutSubviews\(\) \{[^}]*PhoneSystemBlock\.pass\(\)", sbody) is not None,
        "strip re-reads on its margins": re.search(r"override func layoutMarginsDidChange\(\) \{[^}]*PhoneSystemBlock\.pass\(\)", sbody) is not None,
        "no timer": not re.search(r"\bTimer\b|CADisplayLink|TimelineView|DispatchSourceTimer|asyncAfter|Task\.sleep|NotificationCenter|addObserver", both),
    }
    off = [k for k, v in got.items() if not v]
    return not off, "every part present: %s" % sorted(got) if not off else "missing: %s" % off


def system_block_source(texts, code):
    """Ruling K1.1 (the lead, 24 Nov): the frame reads the system's own block (every occlusion and division region of its root view, inactive ones
    included; the status bar frame), serves it as `rows iphone-frame.system-block`, logs a change to `frame.log` (at most 200 lines), and reads it
    in layout only (bar 5: from the frame's geometry readers, never on a timer). Red on the files of d8b92f1d0 (no line reads a reserved region)."""
    allc = "\n".join(code(t) for t in texts.values())
    frame = code(texts.get("PhoneFrame.swift", ""))
    feat = code(texts.get("PhoneFrameFeature.swift", ""))
    readers = [n for n, t in texts.items() if "reservedRegions(kind:" in code(t)]
    rtext = "\n".join(code(texts[n]) for n in readers)
    got = {
        "row registered": re.search(r'"iphone-frame\.system-block": \{[^}]*PhoneSystemBlock\.row\(\)', feat) is not None,
        "regions read": bool(readers),
        "both kinds": ".occlusion" in rtext and ".division" in rtext,
        "inactive included": "options: .includeInactive" in rtext,
        "status bar frame": "statusBarFrame" in rtext,
        "safe said derived": "safe_source=boxes" in allc and 'row["safe_source"] = "boxes"' in allc,
        "frame.log": '"frame.log"' in allc and re.search(r"static let keep = 200\b", allc) is not None,
        "read in layout": len(re.findall(r"onGeometryChange\([^\n]*PhoneSystemBlock\.pass\(\)", frame)) >= 1,
        "no timer": not re.search(r"\bTimer\b|TimelineView|DispatchSourceTimer|asyncAfter|Task\.sleep", rtext),
    }
    off = [k for k, v in got.items() if not v]
    return not off, ("the system's block read in %s and served: every part present" % readers) if not off else "missing: %s (readers %s)" % (off, readers)


def judge(ctl, clock, argv, env, folder=FRAME_DIR, welcome_left=None):
    r = Run(guard(ctl, clock), clock)   # FL1: every request through the guard (a timeout: the wait for the app, then raised)
    if ("--lookup-only" not in argv and "--opened-only" not in argv) or getattr(ctl, "fr2c_broken", "") == "lookup-only-ignored":   # FR2c, FR4: those steps read no source
        source_cases(r, folder)
    inp = launch_inputs(argv, env)
    if ctl is None:
        r.cases.append(("IP-phoneframe-driven", "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)"))
        return r.cases
    # FR2c (the lead's ruling, 1 Dec): the lookup cases alone (`--lookup-only`: the launch, then them), or every case but them (`--no-lookup`:
    # listed as not run in this step, never PASS, never counted by the totals); neither: everything, as before
    broken = getattr(ctl, "fr2c_broken", "")
    only = "--lookup-only" in argv and broken != "lookup-only-ignored"
    if "--no-lookup" in argv:
        for cid in LOOKUP_CASES:
            r.cases.append((cid, "PASS" if broken == "lookup-counted" else "NOT RUN", "not run in this step (--no-lookup): the lookup cases run in their own step (--lookup-only)"))
    if "--opened-only" in argv and ctl is not None and getattr(ctl, "fr4_broken", "") != "opened-only-ignored":
        # FR4: the step of its own under the real opened pose: the launch, then the opened-column case alone
        here = {}
        def start_opened(r):
            here["landed"] = welcome_left(ctl) if welcome_left else ctl.uistate().get("surface")
            here["s"] = r.state()
        if r.outside("start", start_opened):
            if here.get("landed") == "iphone-welcome-accounts":
                r.cases.append(("IP-phoneframe-driven", "NOT JUDGED", REMEDY_WELCOME))
            else:
                r.outside("column_top_cases", column_top_cases, here["s"], True)
        return r.cases
    if only:
        landed = {}
        def start_only(r):
            landed["s"] = welcome_left(ctl) if welcome_left else ctl.uistate().get("surface")
        if r.outside("start", start_only):
            if landed.get("s") == "iphone-welcome-accounts":
                r.cases.append(("IP-phoneframe-driven", "NOT JUDGED", REMEDY_WELCOME))
            else:
                r.outside("lookup_cases", lookup_cases)
        return r.cases
    first = {}
    def start(r):
        landed = welcome_left(ctl) if welcome_left else ctl.uistate().get("surface")
        if landed == "iphone-welcome-accounts":
            r.cases.append(("IP-phoneframe-driven", "NOT JUDGED", REMEDY_WELCOME))
            return
        first["s"] = r.state()
    if not r.outside("start", start) or "s" not in first:
        return r.cases
    s = first["s"]
    # FL1: each group runs inside `outside`: a request that fails outside its cases is one NOT JUDGED line, the next group still runs
    r.outside("scale_case", scale_case, s)
    if s.get("edge") and s.get("column_place") == "own":
        r.outside("rest_case", rest_case, s)   # K1.5 d: FIRST, before any case serves the block's row (a serve runs a pass)
    r.outside("system_block_case", system_block_case, s)
    for fn in (behind_scale_case, ambient_case, lookup_cases, focus_of_case):
        if fn is lookup_cases and "--no-lookup" in argv:
            continue
        r.outside(fn.__name__, fn)
    if inp["space"]:
        r.outside("space_cases", space_cases, s, inp)
        if NAMED_SPACES.get(inp["space"]) == "two-panes" and not s.get("edge"):
            r.outside("capsule_case", capsule_case)   # the opened Duo: the capsule in the half where the act was taken
            r.outside("one_foot_box_case", one_foot_box_case)   # the opened Duo: one writer of the frame's foot box
    if inp["system_column"]:
        r.outside("standin_case", standin_case, s, inp)
    if s.get("edge"):
        r.outside("duo_cases", duo_cases, s, inp)
        r.outside("capsule_case", capsule_case)
    elif not inp["space"]:
        for fn in (phone_cases, undo_cases, capsule_case, sheet_again_case, held_page_case, one_stack_case, two_sources_case, reply_card_case,
                   reply_page_top_case, reply_rise_case, reply_rise_seen_case, foot_until_covered_case, foot_owner_case, foot_waits_for_content_case,
                   page_under_cover_case, boxes_after_panes_case, send_cut_case, one_screen_mailboxes_case, cancel_scale_case, reply_motion_case,
                   stack_wave_case):
            r.outside(fn.__name__, fn)
    return r.cases


def report(cases):
    for cid, verdict, detail in cases:
        print("%-36s %-10s %s" % (cid, verdict, detail))
    if any(c[0] == "IP-phoneframe-2.standin-not-duo" for c in cases):
        print("PICTURES: " + STANDIN_WORDS)
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| mutant | case it turns red | how it is made |")
    print("|---|---|---|")
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        if line.startswith("# MUT "):
            print("| " + " | ".join(p.strip() for p in line[len("# MUT "):].split("|")) + " |")
    f = sum(1 for c in cases if c[1] == "FAIL")
    u = sum(1 for c in cases if c[1] == "NOT JUDGED")
    # FR2c: a case not run in this step is said once and never counted: the totals line stays the last line, of the cases this step ran
    held = [c[0] for c in cases if c[1] == "NOT RUN"]
    if held:
        print("not run in this step: %d (%s)" % (len(held), ", ".join(held)))
    ran = [c for c in cases if c[1] != "NOT RUN"]
    print("%d checks, %d failed, %d not judged" % (len(ran), f, u))
    return 0 if f == 0 and u == 0 and ran else 1


# ---------------------------------------------------------------- the selftest: a stand-in phone written from the acceptance, never from the app
class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def now(self):
        return self.t

    def sleep(self, d):
        self.t += max(0.0, d)


class StandIn:
    """The phone as the acceptance and the red-2 ruling say it behaves; each mutant is one way a wrong build behaves. Device 402x778 pt under a
    62 pt top inset. A launch: a box (--layout-space), an edge, a placement, a stand-in system column; the frame's space is the box less it."""
    GIVEN, ORIGIN = (402.0, 778.0), (0.0, 62.0)

    def __init__(self, mut, inp, clock):
        self.mut, self.clock, self.inp = set(mut), clock, inp
        space, edge = inp["space"], inp["edge"]
        bw, bh = [float(v) for v in space.split("x")] if space and "space-from-device" not in self.mut else self.GIVEN
        self.scale = min(1.0, self.GIVEN[0] / bw, self.GIVEN[1] / bh)
        self.edge = edge or ("trailing" if "edge-from-width" in self.mut and bw < bh else "")
        # a bar edge with no system column keeps the drawn column (PhoneFrame.reserved); the broken copy keeps nothing, the keys over the app
        self.syscol = (inp["system_column"] or (0.0 if "edge-without-column" in self.mut else DUO_COLUMN)) if edge else 0.0
        self.space = (bw - self.syscol, bh)
        place = inp["place"] or "own"
        self.place = "own" if "place-input-ignored" in self.mut else place
        self.surface, self.overlay, self.undo_at = "iphone-inbox", None, None
        self.stack = "iphone-inbox"   # the router's word (`stack_word`)

    def has(self, m):
        return m in self.mut

    def block_arrangement(self):
        live = getattr(self, "live", None)
        # FR4: the opened launch's closed space (`layout space 466x678`) is the stack
        return "two-panes" if live == "951x669" else ("stack" if live == "466x678" else self.arrangement())

    def overflow(self):
        """FR4 (the device's line 47 of cca1bed9e): in the closed launch's opened space shrunk to 0.40 the fit rule leaves every key but the
        field's out once the closed end is 220 (`shrunk_fit` on: the stand-in's own scale keeps them otherwise)."""
        if not (getattr(self, "shrunk_fit", False) and getattr(self, "live", None) == "951x669" and self.arrangement() == "stack"
                and (getattr(self, "closed_last", None) or 0) >= 220):
            return []
        return [k for k in self.drawn()[0] if k != KEY("field-key")]

    def system_block(self):
        """Ruling K1.1 as the acceptance says it: what the system reports (here an island region over the column, active, and the fold's
        division, inactive), the derived safe box, the status bar frame, and the top the frame draws with its source word."""
        if self.has("system-block-missing"):
            raise RuntimeError("unknown row iphone-frame.system-block")
        self.passed = True   # the row's serve runs a pass (PhoneSystemBlock.row)
        unread = self.has("system-block-unread")
        kinds = [] if unread else ["occlusion", "division"]
        frames = [] if unread else [[392.0, 11.0, 74.0, 140.0], [0.0, 0.0, 0.0, 0.0]]
        margins = [] if unread else [[6.0, 6.0, 6.0, 6.0], [0.0, 0.0, 0.0, 0.0]]
        if self.has("system-block-lists-apart"):
            margins = margins[:1]
        top = self.keys_top() + (12.0 if self.has("system-block-top-apart") else 0.0)
        top_global, source, end = self.block_rule()
        return [{"ax": "iphone-frame.system-block", "read": not unread, "regions": len(kinds), "region_kinds": kinds, "region_frames": frames,
                 "region_margins": margins, "region_active": [] if unread else [True, False],
                 "safe": [62.0, 0.0, 34.0, 0.0], "safe_source": "" if self.has("system-block-safe-unsaid") else "boxes", "status": [0.0, 0.0, 0.0, 0.0] if unread else [392.0, 80.0, 74.0, 70.0],
                 "keys_top": top, "source": source, "block_end": -1 if end is None else float(end), "injected": getattr(self, "inj", None) is not None,
                 "keys_top_closed_last": float(getattr(self, "closed_last", None) or -1), "arrangement": self.block_arrangement(), "passes": 3, "log_lines": 0 if unread else 1, "log_written": 0 if unread else 1,
                 "log_failed": 0, "log_failure": "", "log_keep": 200}]

    def keys_top(self):
        """The first key's place in the column's own points (ruling K1.2 final): the block's end on the closed screen, the larger of the own end
        and the closed top last read elsewhere, DUO_COLUMN_KEYS_TOP_PT with no block. Global = ORIGIN y + top * scale."""
        top_global, _src, _end = self.block_rule()
        return (top_global - self.ORIGIN[1]) / self.scale

    def drawn_top(self):
        """The first key's top as DRAWN (the column's own points): the rule's top once a pass ran; the build of 584169bfc (mutant rest-unread,
        the lead's probes): no event of the app asks a pass at rest, so until a row is served or a door clicked the key stands at the typed
        DUO_COLUMN_KEYS_TOP_PT."""
        if self.has("rest-unread") and not getattr(self, "passed", False):
            from lib.fixture import const
            return float(const("DUO_COLUMN_KEYS_TOP_PT"))
        return self.keys_top()

    def block_rule(self):
        from lib.fixture import const
        c = float(const("DUO_COLUMN_KEYS_TOP_PT"))
        const_global = self.ORIGIN[1] + c * self.scale
        live = getattr(self, "live", None)
        # FR4: launched in the real opened pose (an edge, the two panes) the launch's own space is the opened one
        opened = live == "951x669" or (live is None and self.own() and self.arrangement() == "two-panes")
        closed = self.own() and not opened
        # the opened screen's own block (the hidden Duo: [867, 0, 84, 124]); the closed screen's at rest (ruling K1.5: the hidden Duo's 174,
        # lead-r2/device-read-1.md), in the stand-in's global points
        end = 124.0 if opened else (self.ORIGIN[1] + 174.0 * self.scale if closed else None)
        inj = getattr(self, "inj", None)
        if inj == "none":
            end = None
        elif inj is not None and closed:
            end = inj
        if self.has("constant-forgotten") and end is None and getattr(self, "closed_last", None) is not None:
            end = self.closed_last
        if closed and end is not None:
            self.closed_last = end
        if self.has("top-typed") or end is None:
            return const_global, "constant", end
        if closed:
            return end + (10.0 if self.has("top-plus-gap") else 0.0), "system", end
        last = getattr(self, "closed_last", None)
        if self.has("opened-own-end"):
            return end, "system", end
        floor = last if last is not None else const_global
        return max(end, floor), ("constant" if last is None and floor >= end else "system"), end

    def own(self):
        return bool(self.edge) and self.place == "own"

    def arrangement(self):
        w, h = self.space[0] + self.syscol, self.space[1]
        if self.has("two-panes-missing"):
            return "stack"
        return "two-panes" if w >= 780 else ("upright-split" if h >= 780 and w >= 480 else "stack")

    def drawn(self):
        """(key ids, slots) as drawn, and the field's id."""
        slots = ["way-out", "tools", "more", "field", "field-key"]
        if self.has("new-mail-key-removed"):
            slots.remove("field-key")
        if self.own():
            order = ["way-out", "field-key", "tools", "more"] if self.has("column-out-of-order") else ["way-out", "tools", "more", "field-key"]
            col = [x for x in order if x in slots] + (["field"] if self.has("field-upright") else [])
        else:
            col = [x for x in ("way-out", "field-key") if x in slots]
        name = {"tools": KEY("tools") + ".0", "more": SELECT}
        if self.surface == "iphone-thread" and self.own():   # the open mail on the closed Duo: its keys in the column, way-out first
            return [THREAD_DONE, "iphone-thread.key.field-key"], ["way-out", "field-key"], "iphone-thread.key.field"
        if self.surface == "iphone-mailboxes":
            return (["iphone-mailboxes.key.way-out", "iphone-mailboxes.key.tools.0"] + ([] if self.has("settings-unreachable") else [MB_SETTINGS]),
                    ["way-out", "tools"] + ([] if self.has("settings-unreachable") else ["field-key"]), "iphone-mailboxes.key.field")
        ids = [name.get(x, KEY(x)) for x in col]
        return ids, ["tools" if x == "more" else x for x in col], KEY("field")

    def app_box(self):
        """(x, w) of the app's box, in space points. The device's red-3 fault: the app shifted by half the keys' width (78 / 2)."""
        sw = self.space[0]
        if self.has("layer-widens-app") and self.own():
            return (39.0, sw)
        return (0.0, sw - 84) if self.has("app-beside-column") and self.own() else (0.0, sw)

    def layer(self):
        """(x, w) of the keys' layer: the app's box reaching the screen's edge; under the red-3 fault, the keys' own box past the app."""
        ax0, aw = self.app_box()
        if self.has("layer-widens-app"):
            return (ax0 + aw, 78.0)
        return (0.0, self.space[0] + self.syscol)

    def foot_y(self):
        return 8.0 if self.has("bar-in-the-screen") else self.space[1] - 68

    def panes(self):
        """The opened Duo's two halves (x, w) in space points; none on the other arrangements."""
        if NAMED_SPACES.get(self.inp["space"]) != "two-panes" or self.edge:
            return []
        w = self.space[0] / 2
        return [(0.0, w), (w, w)]

    def half(self):
        """The half holding the capsule: the mail's (where Done is taken), or the list's in the broken copy; the app's box without panes."""
        p = self.panes()
        if p and self.undo_up():
            return p[0] if self.has("capsule-in-the-other-half") else p[1]
        return self.app_box()

    def foot_top(self):
        """The frame's foot box's top (space points): the phone's foot bar, or the closed Duo's field under its column (duo.css `.dfld`)."""
        return self.space[1] - 50 if self.own() else self.foot_y()

    def gate(self, what):
        """FL1: while a slow door still runs the app answers nothing: a request waits its limit and times out (the socket's words)."""
        left = getattr(self, "busy_until", 0.0) - self.clock.now()
        if left > 0:
            # FR2c: as journeys/lib/ctl.py (FL2) does: the reply owed to the timed-out door is read first, OWED_WAIT_S (60) at most; the app
            # free within it, this request is answered; else refused. (Before: each request waited the door's own limit, which at 480 s is
            # longer than the guard's whole wait, RECOVER_LIMIT_S.)
            self.clock.sleep(min(left, 60.0))
            if left > 60.0:
                raise RuntimeError("%s: not sent: the reply to the door is still owed after 60 s" % what)

    def door(self, ax):
        """FL1: the lookup door's time: 30 s (door-slow), DOOR_LIMIT_S + 20 s (door-hangs), else at once. Past the request's limit: it times out and the app
        stays busy until the door is done."""
        took = DOOR_LIMIT_S + 20.0 if self.has("door-hangs") else (30.0 if self.has("door-slow") else 0.05)   # FR2c: past the limit, whatever it is
        limit = getattr(self, "limit_s", None) or BASE_LIMIT_S
        if took > limit:
            self.busy_until = self.clock.now() + took
            self.clock.sleep(limit)
            raise RuntimeError("click ('%s',): timed out" % ax)
        self.clock.sleep(took)

    def type(self, text):
        self.gate("type %r" % text)
        if self.surface == "iphone-search":
            self.finding = True
        return {"ok": True}

    def uistate(self):
        self.gate("uistate")
        # the first composer's dismissal lands about half a second after Cancel; by equality it closes the composer asked again (the broken copy)
        if getattr(self, "leaving_at", None) is not None and self.clock.now() - self.leaving_at > 0.5:
            if self.has("late-dismissal-taken") and getattr(self, "asked_again", False):
                self.overlay = None
            self.leaving_at = None
        return {"surface": self.surface, "overlay": self.overlay}

    def send(self, verb, *args):
        self.gate("%s %s" % (verb, args))
        if (verb, args) == ("fixture", ("reset",)):
            self.surface, self.overlay, self.undo_at, self.person = "iphone-inbox", None, None, False
            self.leaving_at, self.asked_again = None, False
            self.sent, self.replying, self.counting = False, False, False
            self.listening = False
            self.held = None
            self.finding = False
            self.field_held = False
            self.stack = "iphone-inbox"
            return {"ok": True}
        if verb == "layout" and args[:1] == ("space",):
            self.live = None if args[1] == "launch" else args[1]
            if args[1] == "launch" and getattr(self, "m1_at", None) is not None and self.own():
                self.slide_at = self.clock.now()   # FR3: the key moves up from the opened space's place with the swap movement
            self.m1_at = self.clock.now() + M1_S   # FR1: the panes' M1 opens a mail after the opening (R2: the column stands from then)
            self.switched = True
            if self.has("scroll-lost"):
                self.scroll_y = 0.0
            if self.has("focus-lost"):
                self.replying = False
            if self.has("stack-rebuilt"):
                self.builds = getattr(self, "builds", 1) + 1
            return {"ok": True}
        if (verb, args) == ("stack", ("system-back",)) and self.overlay == COMPOSER:
            if getattr(self, "counting", False) and not self.has("held-page-popped"):
                return {"ok": True, "path": ["iphone-inbox", "iphone-composer"]}   # the hold rule: the held page stays
            self.overlay = None
            return {"ok": True, "path": ["iphone-inbox"]}
        if (verb, args) == ("stack", ("system-back",)):
            # the app's stale rule, as it is: a write of the shorter path within the settle time after a push is dropped (the stack does not move)
            if self.clock.now() - getattr(self, "opened_at", -1e9) < stack_settle_s():
                return {"ok": True, "path": ["iphone-inbox"]}
            self.stack = "iphone-inbox"
            if not self.has("word-not-the-stack"):
                self.surface = "iphone-inbox"
            return {"ok": True, "path": ["iphone-inbox"]}
        raise RuntimeError("not modelled: %s %s" % (verb, args))

    def undo_up(self):
        if self.undo_at is None:
            return False
        return self.has("capsule-stays") or self.clock.now() - self.undo_at < 10.0

    def lookup(self, ax):
        """The app's click lookup as grant 86 says it behaves: a first component already met is asked of its own feature (one table); a new one
        (or every click, in the full-scan broken copy) builds the whole registry's 60 tables."""
        heads = self.__dict__.setdefault("heads", set())
        head = ax.split(".")[0]
        self.tables_built = 1 if head in heads and not self.has("lookup-full") else 60
        heads.add(head)
        if ax == LOOKUP_AGREES:
            self.lookup_checked, self.lookup_off = 140, (["iphone-inbox.key.way-out", "iphone-inbox.list.row.0"] if self.has("lookup-wrong") else [])

    def rows(self, ax):
        self.gate("rows %s" % ax)
        if ax == "iphone-frame.system-block":
            return self.system_block()
        if ax == "iphone-frame.state" and not getattr(self, "in_row", False):
            self.in_row = True
            try:
                row = self.rows(ax)[0]
            finally:
                self.in_row = False
            row.update({"click_tables_built": getattr(self, "tables_built", 0), "lookup_checked": getattr(self, "lookup_checked", -1),
                        "lookup_disagree": len(getattr(self, "lookup_off", [])), "lookup_off": getattr(self, "lookup_off", [])})
            return [row]
        if ax == "iphone-frame.state":
            ids, slots, field = self.drawn()
            left = self.overflow()   # FR4: the keys the fit rule leaves out are not served as drawn (PhoneFrameFeature.swift)
            slots = [sl for k, sl in zip(ids, slots) if k not in left]
            ids = [k for k in ids if k not in left]
            ax0, aw = self.app_box()
            s = self.scale
            if self.has("rest-scale-after-cancel") and getattr(self, "cancelled_at", None) is not None:
                s = 0.68   # the real Duo's fault of a5ed2dc24: the rest size against the keyboard's
            return [{"surface": self.surface, "top_back": bool(getattr(self, "person", False)),
                     "stack_word": "" if self.has("no-stack-word") else self.stack,
                     "arrangement": self.block_arrangement(), "mode": "column" if self.own() else "foot",
                     "space_w": self.space[0], "space_h": self.space[1], "origin_x": self.ORIGIN[0], "origin_y": self.ORIGIN[1], "scale": s,
                     "sign_frames": [[0.0, 0.0, (20.5 if self.has("signs-at-title3") else 17.0) * s, 17.0 * s] for _ in ids],
                     "field_sign_frames": [[0.0, 0.0, (20.5 if self.has("signs-at-title3") else 15.5) * s, 15.0 * s]],
                     "scale_ok": True if self.has("scale-ok-when-shrunk") else s >= 1,
                     "stack_builds": getattr(self, "builds", 1), "stack_w": 475.5 if getattr(self, "live", None) else self.space[0] * s,
                     "find_focus": bool(getattr(self, "finding", False)) and self.surface == "iphone-search" and self.overlay is None,
                     "find_flag": bool(getattr(self, "finding", False)) and self.surface == "iphone-search",
                     # the focus record's surface while its field holds the keyboard (PhoneFindFocus.fields), else ""
                     "find_focus_of": "" if self.has("focus-of-empty") else ("iphone-search" if self.has("focus-of-kept") or (getattr(self, "field_held", False) and self.surface == "iphone-search" and self.overlay is None) else ""),
                     "keyboard_h": 300.0 if ((getattr(self, "finding", False) or getattr(self, "field_held", False)) and self.surface == "iphone-search" and self.overlay is None) or getattr(self, "replying", False) else 0.0,
                     "keyboard_top": self.ORIGIN[1] + (self.space[1] - 300.0) * s if getattr(self, "replying", False) else 0.0,
                     "stack_y": self.ORIGIN[1], "stack_h": self.space[1] * s, "cover_moving": False,
                     "cover_closing": self.closing_now(),
                     "send_cut": False, "cover_p": 1.0 if getattr(self, "replying", False) else (0.5 if self.closing_now() else 0.0),
                     # the reply's card at rest: to the keyboard's top; the broken copy ends it at the body's first line (films m14 of 50225c280)
                     "kept_send_key": ([] if self.has("send-key-forgotten") and getattr(self, "sent", False) else
                                       [340.0, 660.0 if self.has("kept-while-going-down") and getattr(self, "sent", False) else 600.0, 44.0, 44.0])
                                      if getattr(self, "replying", False) or getattr(self, "sent", False) else [],
                     "kept_send_key_arrangement": self.arrangement(),
                     "cover_cards": (2 if self.has("two-cards") else 1) if getattr(self, "replying", False) else 0,
                     "cover_first_ms": (180.0 if self.has("card-waits") else 17.0) if getattr(self, "replying", False) else 0.0,
                     "cover_card_y": self.ORIGIN[1] if getattr(self, "replying", False) else 0.0,
                     "cover_card_x": (40.0 if self.has("card-narrower-while-rising") and getattr(self, "held", None) else 0.0) if getattr(self, "replying", False) else 0.0,
                     "cover_card_w": ((self.space[0] - 80.0 if self.has("card-narrower-while-rising") and getattr(self, "held", None) else self.space[0]) * s
                                      * (0.42 if self.has("card-a-scale-too-small") else 1.0)) if getattr(self, "replying", False) else 0.0,
                     "cover_page_x": 0.0, "cover_page_w": self.space[0] * s if getattr(self, "replying", False) else 0.0,
                     "foot_hidden": bool(getattr(self, "replying", False)),
                     "foot_trace": [list(t) for t in getattr(self, "foot_trace", [])], "foot_keys_of": self.surface,
                     "ambient_views": 1, "ambient_drawn": 0 if self.has("ambient-not-drawn") else 1,
                     "cover_behind_scale": 0.96 if self.has("behind-scale-kept") or getattr(self, "replying", False) else 1.0,
                     "pane_foot_box": [self.ORIGIN[0] + 12.0 * s, self.ORIGIN[1] + self.foot_top() * s, (self.panes()[0][1] - 24.0) * s, 54.0 * s] if self.panes() else [],
                     "foot_x": self.ORIGIN[0] + ((12.0 if self.has("pane-writes-the-foot-box") else self.panes()[1][0] + 10.0) if self.panes() else 10.0) * s,
                     "cover_events": [list(e) for e in getattr(self, "cover_events", [])], "cover_content_drawn": bool(getattr(self, "replying", False)),
                     "cover_targets": [[0.0, 140.0, 300.0, 23.0], [], []] if getattr(self, "replying", False) else [[], [], []], "cover_words_arrived": True,
                     "cover_page_held_h": (0.0 if self.has("page-follows-the-shrunk-box") else self.space[1]) if getattr(self, "replying", False) else 0.0,
                     "page_h": self.space[1] * s, "cover_behind_h": self.space[1] * s,
                     "cover_behind_y": self.ORIGIN[1] - (100.0 if self.has("held-page-shifted") and getattr(self, "replying", False) else 0.0),
                     "cover_tops": (1 if self.has("card-jumps") else 14) if getattr(self, "replying", False) else 0,
                     "cover_press_first_ms": 17.0 if getattr(self, "replying", False) else 0.0, "cover_press_half_ms": 120.0, "cover_press_rest_ms": 340.0,
                     "cover_hints": (2 if self.has("hint-travels") and getattr(self, "held", None) else 1) if getattr(self, "replying", False) else 0,
                     "cover_page_y": (self.ORIGIN[1] + (-7.0 if self.has("page-up-while-listening") and getattr(self, "listening", False) else 0.0))
                                     if getattr(self, "replying", False) else 0.0,
                     "cover_card_h": 0.0 if self.first_read() else ((164.0 * s if self.has("card-cut-at-the-head") else (self.space[1] - 300.0 - (8.0 if self.has("card-ends-on-the-field") else 0.0)) * s) if getattr(self, "replying", False)
                                      else (200.0 if self.card_leaving() else 0.0)),
                     "edge": self.edge, "system_edge": "", "input_space": self.inp["space"], "input_edge": self.inp["edge"],
                     "column_x": self.layer()[0] * s + self.ORIGIN[0], "column_w": self.layer()[1] * s, "key_edge_pad": 22.0,
                     "ground_y": 0.0 if self.has("no-foot-ground") else self.ORIGIN[1] + self.foot_y() * s,
                     "ground_h": 0.0 if self.has("no-foot-ground") else (self.space[1] - self.foot_y() + 34) * s,
                     # the screen's bottom with its home area (34): the broken copy reads it on the home area's line, as the frame's clear layer
                     # did before a6144b843 (the device's field-inset read -4 where the field stood 30 from the bottom)
                     "screen_bottom": self.ORIGIN[1] + (self.space[1] + (0 if self.has("screen-bottom-at-the-safe-line") else 34)) * s,
                     "foot_y": self.ORIGIN[1] + self.foot_top() * s, "foot_h": 54.0 * s,
                     # the closed Duo's row is drawn 4 below its holder (the device, 21 Nov); elsewhere the foot is drawn where its box stands
                     "foot_top_y": self.ORIGIN[1] + (self.foot_top() + (4 if self.own() else 0)) * s,
                     "pane_x": self.ORIGIN[0] + self.half()[0] * s, "pane_w": self.half()[1] * s,
                     "pane_boxes": [[self.ORIGIN[0] + x * s, self.ORIGIN[1], w * s, self.space[1] * s] for x, w in self.panes()],
                     # FR2 C: the column DRAWN (PhoneFrameDrawnSet: none beside an empty reader, R2); the broken copy says the opposite of what stands
                     "column_drawn": (self.own() and self.reader_filled()) != self.has("column-drawn-unsaid"),
                     "column_overflow": self.overflow(), "column_fit": {"shown": 0, "set": self.overflow()} if self.overflow() else {},
                     "column_place": self.place, "input_place": self.inp["place"], "keys_top": self.keys_top(),
                     "system_column": 0.0 if self.has("standin-column-unread") else self.syscol,
                     "keys": ids, "slots": slots, "field": field, "field_word": PHRASE,
                     "key_frames": [([867.0, 239.67, 68.0, 68.67] if self.has("boxes-of-the-last-arrangement") and getattr(self, "switched", False)
                                     else [20.0 + 80.0 * i, 780.0, 56.0, 60.0]) for i in range(len(ids))],
                     "screen_x": 0.0, "screen_y": 0.0, "screen_w": self.space[0] * s, "screen_h": self.space[1] * s,
                     "field_text_w": 170.0 if self.has("field-phrase-cut") else 196.0, "field_text_ideal": 196.0,
                     "mic": "" if self.has("mic-missing") else KEY("field") + ".mic",
                     "top_keys": [] if self.has("top-hidden-everywhere") or (self.own() and not self.has("top-twice")) else list(TOP_KEYS),
                     "column_ground": "grouped" if self.surface == "iphone-mailboxes" and not self.has("column-white") else "list",
                     "content_x": self.ORIGIN[0] + ax0 * s, "content_y": self.ORIGIN[1], "content_w": aw * s, "content_h": self.space[1] * s}]
        if ax in ("iphone-frame.undo", SURFACE + ".undo"):
            if not self.undo_up():
                return []
            share = 1.0 if self.has("outline-static") else max(0.0, 1 - (self.clock.now() - self.undo_at) / 10.0)
            sent = getattr(self, "sent", False)
            words = "Marked done · Sender" if not sent or self.has("older-note-shown") else "Sending to Linea Supply"
            return [{"outline": share, "sources": 2, "words": words, "capsule_arrived": True, "capsule_rise": 0.0, "capsule_arrived_by": "transition-ended"}]
        if ax == "iphone-duo.drawn":   # FR1: what the frame draws (PhoneFrameDrawnSet): the column only beside a filled reader (R2)
            ids = self.drawn()[0] if self.own() and self.reader_filled() else []
            if getattr(self, "fr4_broken", "") != "drawn-lists-overflow":   # FR4: the fit rule's overflow is not drawn, so not listed
                ids = [k for k in ids if k not in self.overflow()]
            return [{"arrangement": self.block_arrangement(), "reader": "iphone-inbox" if self.reader_filled() else "empty",
                     "items": [{"half": "column", "id": k, "word": ""} for k in ids]}]
        if ax == "iphone-thread.drawn" and self.surface == "iphone-thread":
            y = getattr(self, "scroll_y", 0.0)
            return [{"scroll_y": y, "scroll_inset_top": 0.0, "content_h": 1400.0, "first_visible": ("m%d" % int(y // 100)) if y else "m0"}]
        if ax == "iphone-root.stack":
            path = list(getattr(self, "path", ["iphone-inbox"]))
            return [{"router": path, "right_surface": path[-1] if path else "iphone-mailboxes", "left_surface": "",
                     "side_asks": list(getattr(self, "side_asks", []))}]
        if ax == WAVE_ROWS:
            return [{"pane": "iphone-reply", "run": n} for n in range(getattr(self, "waves", 0))]
        if ax == "iphone-thread.paper":
            if self.surface != "iphone-thread" and not getattr(self, "replying", False):
                return []
            short = self.has("page-follows-the-shrunk-box") and getattr(self, "replying", False)
            return [{"box_h": 300.0 if short else 560.0, "loaded": True}]
        if ax == "iphone-reply.state":
            return [{"body_focused": bool(getattr(self, "replying", False))}]
        raise RuntimeError("rows %s: not modelled" % ax)

    def first_read(self):
        """The stand-in's card not drawn yet on the first read after a press (the mutant foot-gone-at-the-press only)."""
        if getattr(self, "fresh_reply", False):
            self.fresh_reply = False
            return True
        return False

    def card_leaving(self):
        at = getattr(self, "cancelled_at", None)
        return at is not None and self.clock.now() - at < 0.35

    def closing_now(self):
        at = getattr(self, "cancelled_at", None)
        return at is not None and self.clock.now() - at < (0.45 if self.has("foot-late") else 0.30)

    def click(self, ax):
        self.gate("click %s" % ax)
        if ax == LOOKUP_AGREES:
            self.door(ax)
        if ax.startswith(BLOCK_DOOR):
            if self.has("top-typed"):
                raise RuntimeError("no click target %s" % ax)   # the build of cfb400274: no such door
            word = ax[len(BLOCK_DOOR):]
            before = self.keys_top()
            self.inj = None if word == "release" else ("none" if word == "none" else float(word))
            if word == "release":
                self.inj_hold = None
            after = self.keys_top()
            if self.has("top-stays-after-change") and word not in ("release", "none") and getattr(self, "stood", False):
                self.inj_hold = before
            self.stood = True
            self.passed = True   # each door runs a pass (PhoneColumnTop.doors)
            self.moving = (before, after) if self.has("grows-with-movement") and after > before else None
            return {"ok": True}
        self.lookup(ax)
        if ax in dict(COVER_HOLDS) or ax == COVER_RELEASE:
            self.held = dict(COVER_HOLDS).get(ax)
            return {"ok": True}
        if ax == SIDE_STANDIN:
            self.side_asks = []
            return {"ok": True}
        if ax == SIDE_STANDIN_OFF:
            return {"ok": True}
        if ax in (SHOW_MAILBOXES, SHOW_INBOX):
            if self.has("one-screen-asks-the-side"):
                self.side_asks = getattr(self, "side_asks", []) + [ax == SHOW_MAILBOXES]
            else:
                self.path = [] if ax == SHOW_MAILBOXES else ["iphone-inbox"]
            return {"ok": True}
        if ax == "iphone-mailboxes.people" and self.surface == "iphone-mailboxes":
            self.surface, self.person = "iphone-people", False
            return {"ok": True}
        if ax == "iphone-people.list.person.0" and self.surface == "iphone-people":
            self.person = True
            return {"ok": True}
        if ax == "iphone-inbox.back" and self.surface == "iphone-inbox":
            self.surface = "iphone-mailboxes"
            return {"ok": True}
        if ax == MB_SETTINGS and self.surface == "iphone-mailboxes" and not self.has("settings-unreachable"):
            self.surface = "iphone-settings"
        elif ax == KEY("way-out") and not self.has("act-removed"):
            self.surface = "iphone-mailboxes"
        elif ax == KEY("field") + ".mic" and not self.has("mic-missing"):
            self.surface = "iphone-search"
        elif ax == KEY("field") and not self.has("field-opens-nothing"):
            self.surface = "iphone-search"
            self.field_held = True   # the search's open hands its field the keyboard (served `find_focus_of`, `keyboard_h`)
        elif ax == KEY("field-key") and not self.has("compose-opens-nothing") and not self.has("new-mail-key-removed"):
            self.overlay = "iphone-composer"
            if getattr(self, "leaving_at", None) is not None:
                self.asked_again = True
        elif ax == COMPOSER_SEND and self.overlay == COMPOSER:
            self.counting = True
        elif ax == COMPOSER_UNDO and self.overlay == COMPOSER:
            self.counting = False
        elif ax == COMPOSER_CANCEL and self.overlay == COMPOSER:
            self.overlay, self.leaving_at, self.asked_again = None, self.clock.now(), False
        elif ax == SURFACE + ".list.row.0":
            self.opened_at = self.clock.now()   # the stack's settle time runs from the push (PhoneStackPace.handedAt)
            self.stack = "iphone-thread"
            # the owner's Duo fault: a root that appears again writes the inbox's word over the open mail
            self.surface = "iphone-inbox" if self.has("word-not-the-stack") else "iphone-thread"
        elif ax == THREAD_SCROLL and self.surface == "iphone-thread":
            self.scroll_y = 200.0
        elif ax == REPLY_FIELD and self.surface == "iphone-thread":
            self.replying = True
            self.fresh_reply = self.has("foot-gone-at-the-press")   # the first read after the press: the foot hidden, no card drawn yet
            # the bar's owner (PhoneFootTrace): the mail held it, the reply takes it with the card over the foot; the broken copy at the press
            early = self.has("hand-at-first-frame")
            slow = self.has("shell-waits-for-the-page")
            self.cover_events = [["card-laid", 124.0 if slow else 17.0], ["shell-shown", 124.0 if slow else 17.0], ["first-visible", 140.0 if slow else 34.0],
                                 ["page-inserted", 50.0], ["content-drawn", 150.0 if slow else 90.0],
                                 *([] if self.has("shell-on-the-main-thread") else [["shell-rise-committed", 25.0], ["shell-layer-gone", 95.0]]),
                                 ["keys-fade-committed", 178.0 if self.has("fade-at-the-hand-over") else 25.0],
                                 *([["words-leave", 25.0]] + ([] if self.has("placeholder-during-the-move") else [["placeholder-hidden", 25.0]])
                                   + [["words-arrive", 300.0], ["placeholder-shown", 300.0]]), ["keys-handed", 17.0 if early else 90.0], ["foot-hidden", 17.0 if early else 90.0]]
            self.foot_trace = list(getattr(self, "foot_trace", [])) + [["iphone-thread", -1.0, False],
                              (["iphone-reply", 0.0, False] if self.has("keys-follow-the-word") else ["iphone-reply", 40.0, True])]
        elif ax == REPLY_SEND and getattr(self, "replying", False):
            self.sent, self.replying, self.undo_at = True, False, self.clock.now()
            if self.has("send-card-fades"):
                self.cancelled_at = self.clock.now()
            if not self.has("no-stack-wave"):
                self.waves = getattr(self, "waves", 0) + 1
        elif ax == REPLY_CANCEL and getattr(self, "replying", False):
            self.replying, self.cancelled_at = False, (None if self.has("cancel-cut") else self.clock.now())
        elif ax in (REPLY_DICTATE, REPLY_DICTATE_STOP) and getattr(self, "replying", False):
            self.listening = ax == REPLY_DICTATE
        elif ax == REPLY_HEADER and getattr(self, "replying", False):
            pass
        elif ax == THREAD_DONE and self.surface == "iphone-thread":
            self.surface = self.stack = "iphone-inbox"
            if not self.has("no-capsule-after-done"):
                self.undo_at = self.clock.now()
        elif ".swipe.right-short" in ax and not self.has("no-capsule"):
            self.undo_at = self.clock.now()
        return {"ok": True}

    def reader_filled(self):
        """FR1, the lead's ruling R2 (a3a580b4c, 24 Nov): on the two panes the frame draws no column beside an empty reader
        (PhonePanes.readerEmpty, PhoneFrame.swift); the panes' M1 (DuoPanesActs.keepAMailOpen, on the side pane's appear) opens a mail.
        `m1_at`: when it has; `column_never`: the self-test's copy whose reader stays empty."""
        if getattr(self, "live", None) != "951x669":
            return True
        return not getattr(self, "column_never", False) and self.clock.now() >= getattr(self, "m1_at", 0.0)

    def slide_left(self):
        """FR3: what is left of the key's up-movement after the opened space's return (the device's 46 of 42fa75a89), in the column's points."""
        at = getattr(self, "slide_at", None)
        if at is None or getattr(self, "live", None):
            return 0.0
        return SLIDE_PT * max(0.0, 1.0 - (self.clock.now() - at) / SLIDE_S)

    def measure(self, ax):
        self.gate("measure %s" % ax)
        listed_only = getattr(self, "live", None) == "951x669" and self.reader_filled() and self.clock.now() < getattr(self, "m1_at", 0.0) + AX_LAG_S
        if self.own() and (not self.reader_filled() or listed_only or ax in self.overflow()) and self.surface == "iphone-inbox" and ax in self.drawn()[0]:
            # R2: no column beside an empty reader; FR3: the listing names the key a moment before the screen's walk finds its element
            raise RuntimeError("no measurement at %s: nothing on screen carries that id (105 accessibility elements walked)" % ax)
        if self.has("outside-fails") and ax == KEY("way-out"):
            raise RuntimeError("measure ('%s',): timed out" % ax)   # the 23 Nov traceback: in duo_cases this read stands outside any case
        if ax == THREAD_DONE and self.surface == "iphone-thread" and self.own():   # the open mail's first column key, at the drawn top
            s = self.scale
            return {"frame": {"x": self.ORIGIN[0] + (self.space[0] + self.syscol - 78) * s, "y": self.ORIGIN[1] + self.drawn_top() * s, "w": 56 * s, "h": 70 * s}}
        if ax == THREAD_DONE and self.surface == "iphone-thread":
            p = self.panes()
            kx = (p[1][0] + p[1][1] - 64) if p else self.space[0] - 64
            s = self.scale
            return {"frame": {"x": self.ORIGIN[0] + kx * s, "y": self.ORIGIN[1] + (self.foot_y()) * s, "w": 56 * s, "h": 56 * s}}
        if ax == "iphone-frame.undo" and self.undo_up():
            ax0, aw = self.half()
            # the inbox's room: the frame's one rule (above the foot box by 12); the broken copy keeps none when the column holds the keys
            drawn = self.foot_top() + (0 if self.has("capsule-over-the-holder") or not self.own() else 4)
            bottom = self.space[1] + 34 if self.has("capsule-under-the-field") and self.own() else drawn - 12
            s = self.scale
            return {"frame": {"x": self.ORIGIN[0] + (ax0 + 44) * s, "y": self.ORIGIN[1] + (bottom - 46) * s, "w": (aw - 88) * s, "h": 46 * s}}
        if ax == "iphone-thread.back" and self.surface == "iphone-thread":
            x = 10.0 if self.has("thread-link-at-10") else 16.0
            return {"ok": True, "frame": {"x": self.ORIGIN[0] + x * self.scale, "y": self.ORIGIN[1] + 50 * self.scale, "w": 120 * self.scale, "h": 44 * self.scale}}
        if ax == "iphone-people.top.back" and getattr(self, "person", False):
            x = 8.0 if self.has("top-link-at-8") else 16.0
            return {"ok": True, "frame": {"x": self.ORIGIN[0] + x * self.scale, "y": self.ORIGIN[1] + 50 * self.scale, "w": 90 * self.scale, "h": 44 * self.scale}}
        if self.surface != "iphone-inbox" or self.overlay:
            # the device (red 4 F2): with another screen or the composer on top, the socket serves no frame of the inbox's keys
            raise RuntimeError("no measurement at %s: nothing on screen carries that id (0 accessibility elements walked)" % ax)
        sw, sh = self.space
        ids, slots, field = self.drawn()
        side = 60.0 if not self.has("target-under-size") else 52.0
        foot_y = 8.0 if self.has("bar-in-the-screen") else (sh - 60 if self.has("foot-on-the-safe-line") else sh - 68)
        places = {}
        if not self.own():
            kx = sw + 12 if self.has("foot-key-in-column") and self.edge else sw - 64
            places.update({KEY("way-out"): (8, foot_y, 56, side), field: (70, foot_y, sw - 140, 60), KEY("field-key"): (kx, foot_y, 56, side)})
            if self.has("new-mail-key-removed"):
                places.pop(KEY("field-key"))
        else:
            ax0, aw = self.app_box()
            col_end = sw + self.syscol
            colx = (aw - 72) if self.has("keys-in-app") else ((aw + col_end) / 2 - 28 if self.has("keys-centred") else col_end - 22 - 56)
            if self.has("layer-widens-app"):
                colx = ax0 + aw
            top = (20.0 if self.has("keys-under-signs") else self.drawn_top()) + self.slide_left()
            if getattr(self, "inj_hold", None) is not None:
                top = self.inj_hold
            if getattr(self, "moving", None) and ax == ids[0]:
                top, self.moving = (self.moving[0] + self.moving[1]) / 2, None   # a frame of the movement, between the two places
            places.update({k: (colx, top + 80 * i, 56, 78 if self.has("column-words-touch") else 70) for i, k in enumerate(ids)})
            if KEY("field-key") in places and not self.has("compose-above-field") and not self.has("column-out-of-order"):
                places[KEY("field-key")] = (colx, sh - 50, 56, 80)
            # unit E2.1 (edge-air, stand-in moved with the pin): the field 16 from the app's outer side (SIDE_AIR_PT), 4 from the column's: 20 less
            fw = sw + self.syscol - 20 if self.has("field-under-column") else aw - 20
            fx = ax0 + (10 if self.has("field-phone-inset") else (16 if self.edge == "trailing" else 4))
            if self.has("field-phone-inset"):
                fw = aw - 20
            if not self.has("field-upright"):
                # duo.css `.dfld{bottom:30px}` from the screen's bottom (the ground's bottom: the space plus the stand-in's 34 of safe area)
                places[field] = (fx, sh - 64, fw, 52) if self.has("field-in-a-taller-row") else ((fx, sh - 54, fw, 54) if self.has("field-on-the-safe-edge") else (fx, sh - 50, fw, 54))
        if ax not in places:
            raise RuntimeError("no measurement at %s" % ax)
        x, y, w, h = places[ax]
        s = self.scale
        return {"frame": {"x": self.ORIGIN[0] + x * s, "y": self.ORIGIN[1] + y * s, "w": w * s, "h": h * s}}


AX_LAG_S, SLIDE_PT, SLIDE_S = 0.2, 46.0, 0.5   # FR3: the walk's lag after the listing; what is left of the restore's movement and its time
M1_S = 0.3   # FR1: the stand-in's M1 after an opening (the app: on the side pane's appear, after the arrangement's pass)


def fr1_rows():
    """FR1's self-test rows: (name, ok, detail). The closed Duo in `own` with the system column; the opened space's reader never filled."""
    def run(**attrs):
        launch, clock = LAUNCHES[1], FakeClock()
        phone = StandIn((), launch, clock)
        for k, v in attrs.items():
            setattr(phone, k, v)
        argv = ["--space", launch["space"], "--edge", launch["edge"], "--place", launch["place"], "--system-column", str(launch["system_column"])]
        return {cid: (v, d) for cid, v, d in judge(phone, clock, argv, {}, welcome_left=lambda c: "iphone-inbox")}
    rows = []
    op, fo = "IP-phoneframe-2.opened-column-keeps-the-closed-height", "IP-phoneframe-2.first-key-follows-a-change"
    got = run(column_never=True)
    rows.append(("FR1 restore", got.get(op, ("",))[0] == "NOT JUDGED" and got.get(fo, ("",))[0] == "PASS" and
                 "IP-phoneframe-2.no-system-block-keeps-the-constant" in got and got["IP-phoneframe-2.no-system-block-keeps-the-constant"][0] == "PASS",
                 "no column ever stands in the opened space: the opened case not judged, the space given back, the next cases judged on the closed screen: %s"
                 % [(c, got.get(c, ("not run",))[0]) for c in (op, fo, "IP-phoneframe-2.no-system-block-keeps-the-constant")]))
    got = run(column_never=True, no_space_restore=True)
    rows.append(("FR1 restore, broken copy", got.get(fo, ("",))[0] == "NOT JUDGED" and "nothing on screen carries that id" in got.get(fo, ("", ""))[1],
                 "the same, the space given back only after a read that worked (as before): the next case not judged on the opened space, as the device's line 48: %s"
                 % [got.get(fo, ("not run", ""))]))
    got = run()
    rows.append(("FR1 R2 wait", got.get(op, ("",))[0] == "PASS",
                 "M1 opens a mail %.1f s after the opening: the case waits for the drawn column, then judges: %s" % (M1_S, [got.get(op, ("not run", ""))])))
    got = run(column_never=True)
    d = got.get(op, ("", ""))[1]
    rows.append(("FR2 column_drawn", "column_drawn False" in d and "keys ['" in d,
                 "a reader that stays empty: the state row says the column is not drawn while `keys` still lists the served set: %r" % d[:400]))
    got = run(no_measure_wait=True)
    rows.append(("FR3 on screen, broken copy", got.get(op, ("",))[0] == "NOT JUDGED" and "nothing on screen carries that id" in got.get(op, ("", ""))[1],
                 "the listing names the key %.1f s before the walk finds it; measured at once after the listing (as before): not judged, as the device's line 47 of 42fa75a89: %s" % (AX_LAG_S, [got.get(op, ("not run", ""))])))
    got = run(no_settle_wait=True)
    rows.append(("FR3 settled, broken copy", got.get(fo, ("",))[0] == "FAIL" and "the first key at " in got.get(fo, ("", ""))[1]
                 and "the first key at 174.00 under" not in got.get(fo, ("", ""))[1],
                 "what is left of the restore's movement (%.0f) read at once (as before): FAIL, as the device's line 48 of 42fa75a89: %s" % (SLIDE_PT, [got.get(fo, ("not run", ""))])))
    got = run()
    rows.append(("FR3 waits", got.get(op, ("",))[0] == "PASS" and got.get(fo, ("",))[0] == "PASS",
                 "the same app, the case waiting for the element and for the movement's end: %s" % [(c, got.get(c, ("not run",))[0]) for c in (op, fo)]))
    got = run(no_column_wait=True, no_measure_wait=True)   # FR3: the element's wait would find the column too: both taken out, as before FR1
    rows.append(("FR1 R2 wait, broken copy", got.get(op, ("",))[0] == "NOT JUDGED" and "nothing on screen carries that id" in got.get(op, ("", ""))[1],
                 "the same, measured at once after the arrangement's change (as before): not judged, as the device's line 47: %s" % [got.get(op, ("not run", ""))]))
    return rows


def fr2c_rows():
    """FR2c (the lead's ruling, 1 Dec): `--no-lookup` lists the lookup cases as not run in this step (never PASS, never in the totals);
    `--lookup-only` runs the launch and the lookup cases alone; the door's seconds are printed for each screen it answered on. Each with its
    broken copy (`fr2c_broken` on the stand-in)."""
    import contextlib
    import io
    def run(extra, broken=""):
        launch, clock = LAUNCHES[1], FakeClock()
        phone = StandIn((), launch, clock)
        phone.fr2c_broken = broken
        argv = ["--space", launch["space"], "--edge", launch["edge"], "--place", launch["place"], "--system-column", str(launch["system_column"])] + extra
        cases = judge(phone, clock, argv, {}, welcome_left=lambda c: "iphone-inbox")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            report(cases)
        return cases, out.getvalue().strip().splitlines()[-1]
    look = ("IP-phoneframe-7.lookup-cheap", "IP-phoneframe-7.lookup-agrees")
    def no_lookup_ok(cases, last):
        v = {c: (vd, d) for c, vd, d in cases}
        counted = [c for c in cases if c[1] != "NOT RUN"]
        return (all(v.get(c, ("",))[0] == "NOT RUN" and "not run in this step" in v[c][1] for c in look) and "IP-phoneframe-2.place" in v
                and last.startswith("%d checks, " % len(counted)))
    def only_ok(cases, _last):
        ids = [c for c, _v, _d in cases]
        return all(c in ids for c in look) and all(c.startswith("IP-phoneframe-7.") for c in ids)
    def seconds_ok(cases, _last):
        d = dict((c, dd) for c, _v, dd in cases).get("IP-phoneframe-7.lookup-agrees", "")
        return d.count("the door's click ") == 3
    rows = []
    for name, extra, judge_fn, broken in (("--no-lookup", ["--no-lookup"], no_lookup_ok, "lookup-counted"),
                                          ("--lookup-only", ["--lookup-only"], only_ok, "lookup-only-ignored"),
                                          ("the door's seconds", [], seconds_ok, "seconds-unsaid")):
        cases, last = run(extra)
        rows.append(("FR2c " + name, judge_fn(cases, last), "%d cases; the totals line %r; ids %s" % (len(cases), last, sorted({c for c, _v, _d in cases})[:6])))
        cases, last = run(extra, broken)
        rows.append(("FR2c %s, broken copy %s" % (name, broken), not judge_fn(cases, last), "seen red: %d cases; the totals line %r" % (len(cases), last)))
    return rows


class OpenedStandIn(StandIn):
    """FR4: the real opened pose: the device is the opened Duo (951x669 at scale 1), its system column at the trailing edge."""
    GIVEN = (951.0, 669.0)


def fr4_rows():
    """FR4 (the lead's order, 1 Dec 05:10): the closed launch judges each closed end its shrunk opened space can show and lists an end the fit
    rule leaves out as not shown (NOT JUDGED with the fit figures, never PASS); `--opened-only`, launched in the real opened pose, runs the
    opened-column case alone and judges both ends at scale 1. Each form with its broken copy (`fr4_broken` on the stand-in)."""
    op = "IP-phoneframe-2.opened-column-keeps-the-closed-height"
    def closed(broken=""):
        launch, clock = LAUNCHES[1], FakeClock()
        phone = StandIn((), launch, clock)
        phone.shrunk_fit, phone.fr4_broken = True, broken
        argv = ["--space", launch["space"], "--edge", launch["edge"], "--place", launch["place"], "--system-column", str(launch["system_column"])]
        return {c: (v, d) for c, v, d in judge(phone, clock, argv, {}, welcome_left=lambda c: "iphone-inbox")}
    def opened(broken=""):
        launch, clock = LAUNCH("951x669", "trailing", "own", 84.0), FakeClock()
        phone = OpenedStandIn((), launch, clock)
        phone.fr4_broken = broken
        argv = ["--space", "951x669", "--edge", "trailing", "--place", "own", "--system-column", "84.0", "--opened-only"]
        return [(c, v, d) for c, v, d in judge(phone, clock, argv, {}, welcome_left=lambda c: "iphone-inbox")]
    closed_ok = lambda got: (got.get(op, ("",))[0] == "NOT JUDGED" and "not shown in the shrunk space: judged in the opened step" in got[op][1]
                             and "(174, 'two-panes'" in got[op][1])
    opened_ok = lambda cases: [c for c, _v, _d in cases] == [op] and cases[0][1] == "PASS" and "the real opened pose" in cases[0][2]
    rows = []
    got = closed()
    rows.append(("FR4 shrunk space", closed_ok(got), "the closed launch, the fit rule leaving the keys out at the end 220: %r" % (got.get(op, ("not run", ""))[1][:300],)))
    got = closed("overflow-counted")
    rows.append(("FR4 shrunk space, broken copy overflow-counted", not closed_ok(got), "seen red: %s" % (got.get(op, ("not run",))[0],)))
    cases = opened()
    rows.append(("FR4 opened step", opened_ok(cases), "--opened-only in the real opened pose: %r" % ([(c, v, d[:300]) for c, v, d in cases],)))
    # FR4 part 3: a test row says what is drawn: the listing leaves out the column's keys the fit rule left out (the state row's overflow)
    def listing_ok(phone):
        drawn = [i["id"] for i in phone.rows("iphone-duo.drawn")[0]["items"] if i.get("half") == "column"]
        over = phone.rows("iphone-frame.state")[0].get("column_overflow") or []
        return bool(over) and not any(k in drawn for k in over) and KEY("field-key") in drawn, (drawn, over)
    for broken in ("", "drawn-lists-overflow"):
        launch, clock = LAUNCHES[1], FakeClock()
        phone = StandIn((), launch, clock)
        phone.shrunk_fit, phone.fr4_broken, phone.closed_last = True, broken, 220.0
        phone.send("layout", "space", "951x669")
        clock.sleep(1.0)
        ok, seen = listing_ok(phone)
        rows.append(("FR4 listing" + (", broken copy " + broken if broken else ""), ok if not broken else not ok,
                     "the shrunk space at the closed end 220: the listing's column %s, the state row's overflow %s" % seen))
    for broken in ("closed-top-unset", "opened-only-ignored"):
        cases = opened(broken)
        rows.append(("FR4 opened step, broken copy " + broken, not opened_ok(cases), "seen red: %d cases, %s" % (len(cases), [(c, v) for c, v, _d in cases if c == op])))
    return rows


LAUNCH = lambda space="", edge="", place="", syscol=0.0: {"space": space, "edge": edge, "place": place, "system_column": syscol}
LAUNCHES = [LAUNCH(), LAUNCH("466x678", "trailing", "own", 84.0), LAUNCH("466x678", "trailing", "foot", 84.0), LAUNCH("466x678", "trailing", "own", 0.0),
            LAUNCH("466x678"), LAUNCH("951x669")]


EXCEPTIONS = ("TypeError", "KeyError", "AttributeError", "NameError", "ValueError", "IndexError", "ZeroDivisionError")


def standin_run(mut=(), folder=FRAME_DIR, details=None):
    out = {}
    for inp in LAUNCHES:
        clock = FakeClock()
        phone = StandIn(mut, inp, clock)
        welcome = (lambda c: "iphone-welcome-accounts") if "welcome-stays" in mut else (lambda c: "iphone-inbox")
        argv = [x for k, f in (("space", "--space"), ("edge", "--edge"), ("place", "--place")) if inp[k] for x in (f, inp[k])]
        argv += ["--system-column", str(inp["system_column"])] if inp["system_column"] else []
        for cid, verdict, detail in judge(phone, clock, argv, {}, folder=folder, welcome_left=welcome):
            out.setdefault(cid, []).append(verdict)
            if details is not None:
                details.append((cid, detail))
    return out


def row_types_from_swift():
    """The state row's value kinds as PhoneFrameFeature.swift writes them: `Double(` a number, a `let x = a == b` a Bool, a `.word(` a string.
    The hidden run of f5d01f4c8: the stand-in served `top_back` as a word while the app writes a Bool, and the case died on its own words."""
    text = open(os.path.join(FRAME_DIR, "PhoneFrameFeature.swift"), encoding="utf-8").read()
    bools = set(re.findall(r"let (\w+) = [^\n]*?==", text))
    kinds = {}
    for key, value in re.findall(r'row\["(\w+)"\] = ([^;\n]+)', text):
        v = value.strip()
        if v.startswith("Double("):
            kinds[key] = "number"
        elif v in bools:
            kinds[key] = "bool"
        elif v.startswith("PhoneFrameInputs.word("):
            kinds[key] = "string"
    return kinds


SRC_MUTANTS = {
    "src-literal": ("PhoneMetrics.swift", None, "\nlet duoClosedWidth = 466\n"),
    "src-phrase-shrunk": ("PhoneFootField.swift", ".lineLimit(1).truncationMode(.tail)", ".lineLimit(1).truncationMode(.tail).minimumScaleFactor(0.7)"),
    "src-phrase-cut-mid": ("PhoneFootField.swift", ".lineLimit(1).truncationMode(.tail)", ".lineLimit(1).truncationMode(.middle)"),
    "src-foot-narrowed": ("PhoneMetrics.swift", "static let footInset: CGFloat = sideAir", "static let footInset: CGFloat = 6"),
    "src-column-white": ("PhoneFrame.swift", ".background { ground.color.ignoresSafeArea(", ".background { PhoneGround.list.ignoresSafeArea("),
    "src-ground-undeclared": ("PhoneFrameRegistration.swift", 'PhoneFrameGrounds.add(surface: "iphone-mailboxes", ground: .grouped)', ""),
    "src-edge-from-size": ("PhoneArrangementRule.swift", "system ?? input", "system ?? input ?? (space.width < space.height ? .trailing : nil)"),
    "src-inner-stack": ("PhoneFrame.swift", None, "\nstruct PhoneFrameExtra: View { var body: some View { NavigationStack { EmptyView() } } }\n"),
    "src-bar-as-layer": ("PhoneFootBar.swift", "safeAreaBar(edge:", "overlay(alignment:"),
    "src-no-mask": ("PhoneFrame.swift", ".mask { Rectangle().ignoresSafeArea(.container, edges: kept) }", ""),
    "src-bare-ignore": ("PhoneDuoColumn.swift", ".ignoresSafeArea(.container, edges: edge.phoneEdgeSet.union(.top))", ".ignoresSafeArea()"),
    "src-top-typed": ("PhoneFrame.swift", "top: PhoneColumnTop.shared.top)", "top: PhoneMetrics.columnKeysTopClosed)"),
    "src-strip-no-reread": ("PhoneColumnTop.swift", "override func layoutSubviews() { super.layoutSubviews(); PhoneSystemBlock.pass() }", "override func layoutSubviews() { super.layoutSubviews() }"),
    "src-top-on-a-timer": ("PhoneColumnTop.swift", None, "\nlet phoneTopLink = CADisplayLink(target: PhoneColumnTop.shared, selector: #selector(NSObject.description))\n"),
    "src-inactive-used": ("PhoneColumnTop.swift", 'r.kind == "occlusion" && r.active', 'r.kind == "occlusion"'),
    "src-pass-nests": ("PhoneSystemBlock.swift", "if running { askedAgain = true; asksFolded += 1; return }", ""),
    "src-strip-added-again": ("PhoneColumnTop.swift", "if let s = strip, s.window === window, s.frame == frame, s.autoresizingMask == mask { return }", ""),
    "src-no-system-block": ("PhoneFrameFeature.swift", '"iphone-frame.system-block": { _ in [PhoneSystemBlock.row()] },', ""),
    "src-block-active-only": ("PhoneSystemBlock.swift", "options: .includeInactive", "options: []"),
    "src-block-on-a-timer": ("PhoneSystemBlock.swift", None, "\nlet phoneBlockTimer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in }\n"),
    "src-no-constraint-reread": ("PhoneColumnTop.swift", "        PhoneSystemBlock.heard(.constraints)\n        PhoneSystemBlock.pass()\n", "        PhoneSystemBlock.heard(.constraints)\n"),
}


def mutated_folder(name):
    fname, old, new = SRC_MUTANTS[name]
    d = tempfile.mkdtemp(prefix="phoneframe-mutant-")
    for f in os.listdir(FRAME_DIR):
        if f.endswith(".swift"):
            shutil.copy(os.path.join(FRAME_DIR, f), d)
    p = os.path.join(d, fname)
    with open(p, encoding="utf-8") as f:
        text = f.read()
    if old is None:
        text += new
    else:
        if old not in text:
            raise RuntimeError("mutant %s: %r not found in %s" % (name, old, fname))
        text = text.replace(old, new)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return d


FL1_MUTANTS = ("door-slow", "door-hangs", "outside-fails")


def fl1_seen(name, case, res):
    """FL1's broken copies are seen by what the repair keeps: a case judged, a wait said, a NOT JUDGED line and the totals line."""
    det = []
    standin_run((name,), FRAME_DIR, det)
    said = lambda cid, words: [d for c, d in det if c == cid and words in d]
    if name == "door-slow":   # judged on every launch, each click's seconds above the socket's 5 s given
        v = res.get(case, [])
        return bool(v) and all(x == "PASS" for x in v) and len(said(case, "the door's click 30.0 s")) == len(v)
    if name == "door-hangs":   # the door's case not judged with its wait said; the next case judged; no line outside a case
        door = res.get("IP-phoneframe-7.lookup-agrees", [])
        waited = said("IP-phoneframe-7.lookup-agrees", "the check waited")
        return (bool(door) and all(x == "NOT JUDGED" for x in door) and len(waited) == len(door)
                and bool(res.get(case)) and all(x == "PASS" for x in res[case]) and not any(c.startswith("IP-phoneframe-outside") for c in res))
    if name == "outside-fails":   # a NOT JUDGED line names the request; the report of that launch ends with its totals line
        named = said(case, "iphone-inbox.key.way-out")
        launch = LAUNCHES[1]
        clock = FakeClock()
        argv = ["--space", launch["space"], "--edge", launch["edge"], "--place", launch["place"], "--system-column", str(launch["system_column"])]
        cases = judge(StandIn((name,), launch, clock), clock, argv, {}, welcome_left=lambda c: "iphone-inbox")
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            report(cases)
        last = out.getvalue().strip().splitlines()[-1]
        return ("NOT JUDGED" in res.get(case, []) and bool(named) and re.match(r"^\d+ checks, \d+ failed, [1-9]\d* not judged$", last) is not None)
    return False


def selftest():
    table = []
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        if line.startswith("# MUT "):
            table.append([p.strip() for p in line[len("# MUT "):].split("|")])
    fr2c = fr2c_rows()   # FR2c: the two arguments and the door's seconds (rows first, red before the code)
    clean = standin_run()
    bad_clean = {c: v for c, v in clean.items() if any(x != "PASS" for x in v)}
    for cid, v in sorted(clean.items()):
        print("clean  %-36s %s" % (cid, ",".join(v)))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        folder = None
        try:
            folder = mutated_folder(name) if name in SRC_MUTANTS else FRAME_DIR
            res = standin_run((name,), folder)
        finally:
            if folder and folder != FRAME_DIR:
                shutil.rmtree(folder, ignore_errors=True)
        if name == "welcome-stays":
            red = any("NOT JUDGED" in v for v in res.values()) and not any(c.startswith("IP-phoneframe-1") for c in res)
        elif name in FL1_MUTANTS:
            red = fl1_seen(name, case, res)
        elif name == "ground-after-compose":
            red = "NOT JUDGED" in res.get(case, [])   # the device's verdict (red 4 F2): the field is not served under the composer
        else:
            red = "FAIL" in res.get(case, [])
        table_word = "RED on this case" if red else "NOT RED"
        print("| %s | %s | %s |" % (name, case, table_word))
        if not red:
            missed.append(name)
    print("clean launches: %d cases, %d not green %s; %d mutants, %d not seen red %s" % (
        len(clean), len(bad_clean), sorted(bad_clean), len(table), len(missed), missed))
    # a case never dies on its own words: every detail of every clean launch and every broken copy is built without a Python error
    words = []
    standin_run(details=words)
    for name, _case, _how in table:
        standin_run({name}, details=words)
    died = sorted({cid for cid, d in words if any(e in str(d) for e in EXCEPTIONS)})
    print("own words: %d details built, %d cases died on their own code %s" % (len(words), len(died), died))
    # the stand-in's state row has the app's kinds of value (a Bool where the app writes a Bool)
    kinds = row_types_from_swift()
    probe = StandIn((), LAUNCHES[0], FakeClock()).rows("iphone-frame.state")[0]
    want = {"number": (int, float), "bool": (bool,), "string": (str,)}
    wrong = sorted(k for k, kind in kinds.items() if k in probe and not (isinstance(probe[k], want[kind]) and not (kind == "number" and isinstance(probe[k], bool))))
    print("row kinds: %d keys typed in the Swift row, the stand-in's wrong on %s" % (len(kinds), wrong))
    fr1 = fr1_rows() + fr2c + fr4_rows()
    for name, ok, detail in fr1:
        print("| %s | %s | %s |" % (name, "YES" if ok else "NO", detail))
    n = len(clean) + len(table) + 2 + len(fr1)
    f = len(bad_clean) + len(missed) + (1 if died else 0) + (1 if wrong else 0) + sum(1 for _n, ok, _d in fr1 if not ok)
    print("%d checks, %d failed, 0 not judged" % (n, f))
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
    try:
        cases = judge(ctl, Clock, argv, os.environ, welcome_left=leave_welcome)
    except Exception as e:   # FL1: whatever fails, the report ends with its totals line
        cases = [("IP-phoneframe-driven", "NOT JUDGED", "the check stopped: %s: %s" % (type(e).__name__, e))]
    return report(cases)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
