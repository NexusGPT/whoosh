#!/usr/bin/env python3
"""The closed iPhone Duo's side column (part duo-column; todo interaction-duo-column, docs/lanes/iphone-plan.json; board iphone-duo-s1 C1 to C5,
A1 to A3, M2, M8; surface docs/surfaces/duo-closed.md).

Run (the lead, on a phone build of the merged tree, where this part's two patches are applied to the frame's and the registry's files):
  WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_SPACE=466x678 RIG_BAR_EDGE=trailing sh scripts/iphone-rig.sh <phone .app> -- python3 checks/duocolumn-check.py
  python3 checks/duocolumn-check.py --selftest    the stand-in and every broken copy below; no app, no device
Reads (the app's socket):
  rows iphone-frame.state   the screen on top, the column mode, the keys drawn (ids and slots), the app's box
  rows iphone-duo.state     this part's row: the act key's word, sign and ring, the send's window, the guard, the wheel's keys and moves
  measure <key id>          each key's frame (FrameProbe), for the one-column and same-place rules
Clicks: the inbox's first row, the reply key, the reply's Send, the column's Undo (twice), the wheel's two keys, the two slide doors, the inbox's
field and Mailboxes keys; Back by `stack system-back` (the system's own back, as the thumb's).
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
FOLDER = os.path.join(ROOT, "Sources", "Features", "DuoColumn")
# The frame's and the registry's source after the merge applied this part's patches: the cases read these, never a file under _captures/.
FRAME_FILES = {"keys": "Sources/Features/PhoneFrame/PhoneKeySlots.swift", "bars": "Sources/Features/PhoneFrame/PhoneFrameBars.swift",
               "column": "Sources/Features/PhoneFrame/PhoneDuoColumn.swift", "registry": "Sources/App/FeatureRegistry.swift",
               "find": "Sources/Features/PhoneFrame/PhoneFootFind.swift", "feature": "Sources/Features/PhoneFrame/PhoneFrameFeature.swift",
               "band": "Sources/Features/PhoneFrame/PhoneFootBand.swift", "frame": "Sources/Features/PhoneFrame/PhoneFrame.swift",
               "pane": "Sources/Features/PhoneFrame/PhonePaneFoot.swift"}
# The lines the merged source must hold (the patches' added lines, without their `+`), file by file.
MERGED_LINES = {"keys": ["return adjusters.reduce(set) { $1($0) }", "var ring: (@MainActor (Date) -> Double?)?", "var wheel: (@MainActor (CGFloat?) -> Void)?",
                         "static var columnCard: (@MainActor () -> AnyView)?"],
                "bars": ["if let ring = key.ring { PhoneKeyRing(share: ring) }", "if key.menu.isEmpty, let wheel = key.wheel {"],
                "column": ["PhoneFrameKeys.columnCard?()"],
                "registry": ["DuoColumnFeature.self,"]}
# Selftest only: this part's own branch holds the frame unpatched, so the self-test applies the patches to a copy (never a case's read).
PATCHES = [os.path.join(ROOT, "_captures", "duocolumn", "outside-owns-frame.patch"), os.path.join(ROOT, "_captures", "duocolumn", "outside-owns-feature-registry.patch")]
CATALOGUE = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
DUO = "iphone-duo.state"
C = {"C1": "iphone-inbox", "C2": "iphone-thread", "C3": "iphone-reply", "C4": "iphone-search", "C5": "iphone-mailboxes"}
ROW0, REPLY, SEND = "iphone-inbox.list.row.0", "iphone-thread.reply", "iphone-reply.key.act"
SEND_THEN_PRESS = "iphone-frame.test.send-then-press"   # the frame's test door: Send, then the act key half the undo guard later (test copy only)
UP, DOWN = "iphone-thread.key.wheel.up", "iphone-thread.key.wheel.down"
SLIDE_DOWN, SLIDE_UP = "iphone-duo.slide.down2", "iphone-duo.slide.up2"
HOLD, LIFT = "iphone-duo.slide.hold-down2", "iphone-duo.slide.lift"
FIND, BOXES = "iphone-inbox.key.field", "iphone-inbox.key.way-out"
MAIL_BACK, MAIL_DONE, MAIL_SNOOZE, MAIL_MORE = "iphone-thread.key.back", "iphone-thread.key.way-out", "iphone-thread.key.snooze", "iphone-thread.key.field-key"
C2_KEYS = [MAIL_BACK, MAIL_DONE, UP, DOWN, MAIL_SNOOZE, MAIL_MORE]           # drawing C2: Back, Done, the pair, a gap, Snooze, More
C2_SLOTS = ["way-out", "act", "tools", "tools", "bar", "field-key"]
MAIL_HIDE, MAIL_LABEL = "iphone-thread.key.hide-list", "iphone-thread.key.label"
# the opened Duo: THE CLOSED SCREEN'S LIST with Hide list in Back's slot (the owner, 21 Nov 10:5x; the lead's pair hinge-x4: the board's O1 Label
# key squeezed the keys between); Label stays in More, as closed (drawing O1, d.mjs:28, had Hide list, Done, the pair, a gap, Label, Snooze, More)
O1_KEYS = [MAIL_HIDE, MAIL_DONE, UP, DOWN, MAIL_SNOOZE, MAIL_MORE]
O1_SLOTS = ["way-out", "act", "tools", "tools", "bar", "field-key"]
WAIT_S, STEP_S = 5.0, 0.1
WORDED_H = 68.67   # a column key with its word (the circle 52, 4, the word's line): the drawing's box, 68 by 68.7
def _push_s():
    from lib.fixture import const
    return float(const("PHONE_PUSH_MS")) / 1000 + 0.1   # the push's time and a margin: a column read twice this far apart has settled
PUSH_S = _push_s()                                       # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md)
REMEDY = "the launch is not the closed Duo's column: run with RIG_SPACE=466x678 RIG_BAR_EDGE=trailing (and RIG_LEAVE_WELCOME=1)"

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT layout-never-settles | IP-duocolumn-1.reset-answers      | the column's layout never settles (hang-reply-duo-202011, 21 Nov 20:20): a reset answers after 30 s
# MUT id-drawn-twice       | IP-duocolumn-1.ids-once           | the reply's own tool row carries the frame's key ids: one-column names them, judges the column's own boxes
# MUT box-at-the-arrival   | IP-duocolumn-1.ids-once           | the second key's held box is its arrival's first frame (0.9 about its centre), never its box at rest (local57, local58)
# MUT scaled-after-the-rest  | IP-duocolumn-1.ids-once           | a scaled arrival report lands after the key's rest report and wins (dev-ed28b5cac): the held box 0.9 about its centre
# MUT leave-reversed-at-0.9 | IP-duocolumn-1.fast-return-at-rest | after a fast C1 C2 C1 the second key comes back as its leaving copy, drawn 0.9 about its centre (the lead, 22 Nov)
# MUT screen-safe-box      | IP-duocolumn-1.screen-whole       | the served screen is the safe box: y 82 and its height shrinking with the keyboard (dev-0fcaafead)
# MUT two-live-copies      | IP-duocolumn-1.fast-return-at-rest | after a fast C1 C2 C1 the second key has a second live copy, drawn 0.9 about its centre (dev-9a7fc0349)
# MUT words-dropped-fitting | IP-duocolumn-1.words-kept         | the inbox's keys draw no word while the set fits (form '', 0 wide; dev-f031eb45d)
# MUT form-without-words    | IP-duocolumn-1.words-form-chosen  | the frame chooses the form without words while the set fits (column_words False; dev-f031eb45d)
# MUT keys-without-word-box | IP-duocolumn-1.key-box-worded     | the inbox's keys stand 60 high, the circle's tap height, their words lost (dev-f031eb45d)
# MUT snooze-rests-late     | IP-duocolumn-1.lower-group-at-rest | the thread's Snooze stands one pitch high after the column says it rests (fa130d483's first picture)
# MUT list-key-on-the-reply | IP-duocolumn-1.reply-draws-its-keys | the reply's column draws the list's Filter where Send stands, Send undrawn, no tools (56facdf42's films)
# MUT no-column            | IP-duocolumn-1.reach              | the launch draws the phone's foot (no edge resolved): C1 to C5 are not the column
# MUT key-off-axis         | IP-duocolumn-1.one-column         | one key of a screen stands off the column's axis (a second column)
# MUT key-moves            | IP-duocolumn-1.same-place         | the way-out key stands lower on the open mail than on the inbox (rule 3 broken)
# MUT back-moves           | IP-duocolumn-1.same-place         | after Back the inbox's keys do not come back to their places
# MUT send-stays           | IP-duocolumn-1.undo-in-place      | after Send the act key still reads Send (M2 not built)
# MUT window-short         | IP-duocolumn-1.undo-in-place      | the Undo key's window is 5 s, not UNDO_SEND_DEFAULT_S
# MUT ring-static          | IP-duocolumn-1.undo-in-place      | the Undo key carries no ring
# MUT no-guard             | IP-duocolumn-1.undo-guard         | a press 0.1 s after Send undoes it
# MUT undo-dead            | IP-duocolumn-1.undo-after-guard   | a press after the guard does nothing
# MUT guard-served-early   | IP-duocolumn-1.undo-after-guard   | under a late Send the row serves the guard over while the app still guards: the press the case sends is ignored
# MUT wheel-dead           | IP-duocolumn-1.wheel-tap          | the wheel's Next key moves nothing
# MUT wheel-half           | IP-duocolumn-1.wheel-slide        | a slide of two key heights moves one mail
# MUT card-opens-early     | IP-duocolumn-1.wheel-card         | the slide opens each mail as it passes, before the thumb lifts
# MUT no-card              | IP-duocolumn-1.wheel-card         | no card names the mail under the thumb
# MUT mail-inbox-keys      | IP-duocolumn-1.mail-set           | the open mail's column draws the inbox's keys (the owner's picture, 20 Nov)
# MUT snooze-dead          | IP-duocolumn-1.mail-snooze        | the column's Snooze opens nothing
# MUT back-dead            | IP-duocolumn-1.mail-back          | the column's Back leaves nothing
# MUT pair-words-drawn     | IP-duocolumn-1.mail-set           | the pair draws "Previous message" and "Next message" under the arrows (C2 draws none)
# MUT pair-two-caps        | IP-duocolumn-1.mail-set           | up and down drawn as two keys, not one cap (C2's rocker)
# MUT no-place-note        | IP-duocolumn-1.mail-set           | no "n of N" under the pair
# MUT o1-closed-set        | IP-duocolumn-1.opened-set         | the opened Duo draws the closed set (Back in place of Hide list)
# MUT o1-hide-dead         | IP-duocolumn-1.opened-hide        | Hide list hides nothing
# MUT o1-hidden-list-keeps-the-half | IP-duocolumn-1.opened-hide | with the list hidden the mail keeps the closed screen's 382 of 867 (duopanes-hide on 2da45e552)
# MUT o1-side-path-emptied | IP-duocolumn-1.side-mailboxes | Show Mailboxes on the two panes empties the path: Mailboxes in the right half, the mail gone (o1)
# MUT o1-side-list-kept    | IP-duocolumn-1.side-mailboxes | the inbox again never gives the list back to the side pane
# MUT kept-outside-the-window | IP-duocolumn-1.send-key-kept | the closed Duo serves the opened Duo's press, 867 wide in a window of 466 (wave-w8 w2)
# MUT kept-under-the-keyboard | IP-duocolumn-1.send-key-kept | the kept Send box is another drawing's, under the keyboard (wave-w7 w2: "key kept outside the bounds")
# MUT o1-word-stays        | IP-duocolumn-1.opened-hide        | the key still says Hide list while the list is hidden
# MUT o1-upright-order     | IP-duocolumn-1.upright-row        | the upright top row in the column's order (Label before Snooze)
# MUT o1-label-drawn       | IP-duocolumn-1.opened-label       | the opened Duo's column draws a Label key (the board's O1: it squeezed the keys between)
# MUT room-bare-with-keyboard | IP-duocolumn-1.search-save-whole | with the keyboard up the column's room comes from the bare branch (s16 on 9987b0554)
# MUT bar-left-at-the-foot  | IP-duocolumn-1.field-inside-its-bar | after a result and Back the bar stays at the screen's foot while its field is drawn lifted (s16)
# MUT foot-two-states       | IP-duocolumn-1.field-inside-its-bar | after a result and Back the field stands 8 lower than when opened from the list (two states, s16)
# MUT keyboard-back-after-result | IP-duocolumn-1.field-inside-its-bar | after a result and Back the keyboard comes back by itself (the build before rule N4.1, films s200)
# MUT rest-two-states       | IP-duocolumn-1.field-inside-its-bar | after a result and Back the field rests 8 higher than after a Return (two rest states)
# MUT touch-box-to-the-field | IP-duocolumn-1.field-inside-its-bar | at rest the box that takes the foot's touches ends at the field's drawn bottom (648), not the screen's (678): taps under the field reach the page (s248)
# MUT touch-box-as-today    | IP-duocolumn-1.field-inside-its-bar | the box that takes the foot's touches ends at the safe edge (644) while the field is drawn to 648 (s247: a tap at 646 raised no keyboard, 0 of 3)
# MUT rest-eight-high       | IP-duocolumn-1.field-inside-its-bar | at rest the field drawn 8 above its place, its bar grown up by 8 (round 4's fault, foot_y 582 h 62, the field 582), after the result and after a Return
# MUT hand-over-never      | IP-duocolumn-1.reply-tools-bar    | the reply's card never hands the foot's keys over: the tools case FAILS with the row (not judged before)
# MUT no-hand-over-while-counting | IP-duocolumn-1.reply-while-send-counts | a reply opened while a send counts never takes the foot (75f72d98e's line)
# MUT ground-under-the-column | IP-duocolumn-1.search-save-whole | the foot's ground drawn across the column's strip, over Save (s18 on 1183d9859)
# MUT ticks-at-rest         | IP-duocolumn-1.nothing-ticks-at-rest | a frame timeline ticks at rest, 30 a second (the stack read of 23 Nov)
# MUT o1-ticks-at-rest      | IP-duocolumn-1.opened-nothing-ticks-at-rest | the opened Duo's frame timeline ticks at rest
# MUT card-at-the-top      | IP-duocolumn-1.wheel-card-beside  | the wheel's card at the column's top, one and a half keys above the wheel (M8, 23 Nov)
# MUT card-place-ignored    | IP-duocolumn-1.wheel-card-beside  | the place computed right and not applied: the card drawn at the region's top (device bcdec6d3b: guide -324, centre 42)
# MUT card-inner-box-wrong  | IP-duocolumn-1.wheel-card-beside  | the card's place reads a wrong keys' region (its height the card's own): the card at the region's top
# MUT emblem-list-size      | IP-duocolumn-1.wheel-card-emblem  | the card draws the account's list mark (about 24 on the device picture of 998700414), not M8's 44
# MUT emblem-at-the-top     | IP-duocolumn-1.wheel-card-emblem  | the emblem stands at the card's top, not centred on its height
# MUT search-save-overflows  | IP-duocolumn-1.search-save-whole  | the closed Duo's search with the keyboard up keeps two worded keys, Save overflows (s12 on fbce9ad21)
# MUT focus-never           | IP-duocolumn-1.search-save-whole  | the search's field never takes the keyboard: the case fails with what the frame served and types nothing
# MUT o1-search-drops-the-mail | IP-duocolumn-1.search-keeps-the-mail | the first preview leaves the router on the inbox alone, the mail still drawn grey (s07, s09)
# MUT search-cancel-dead   | IP-duocolumn-1.reach              | the search's Cancel leaves nothing: the run cannot reach Mailboxes (a judged miss naming the column drawn, never a stop)
# MUT no-wheel             | IP-duocolumn-1.wheel-keys         | the open mail's column has no wheel pair
# MUT pitch-unequal        | IP-duocolumn-1.one-pitch          | in French the inbox's first key on two lines stands its keys at its own height: pitches 91 then 79 (the French Duo, 20 Nov)
# MUT key-under-keyboard   | IP-duocolumn-1.keys-above-keyboard | with the keyboard up the reply's tool is drawn below the keyboard's top (the real Duo, 20 Nov: cut at 342, a microphone at 415)
# MUT overflow-drawn       | IP-duocolumn-1.keys-above-keyboard | a key the row names as overflow is still drawn
# MUT tools-on-the-keyboard | IP-duocolumn-1.reply-tools-bar   | with the keyboard up the reply's tools bar stays at its rest place, under the keyboard
# MUT tool-dead            | IP-duocolumn-1.reply-tools-bar   | the tools bar's dictate key does nothing
# MUT draft-tool-dead      | IP-duocolumn-1.reply-tools-bar   | Write a draft does nothing (the reply's AI phase unchanged; the frame's row never changed for it)
# MUT head-phone-size      | IP-duocolumn-1.duo-head           | the closed Duo's head drawn at the phone's 34 with its 2 above (the reply's check: 20 off on the device)
# MUT de-snooze-two-lines  | IP-duocolumn-1.snooze-de-one-line | in German Snooze's word is drawn on two lines
# MUT de-snooze-scaled     | IP-duocolumn-1.snooze-de-one-line | in German Snooze's word is drawn under the catalogue's size
# MUT language-stays       | IP-duocolumn-1.one-pitch          | the app ignores the language buttons: the case judged English, not French
# MUT snooze-high          | IP-duocolumn-1.word-over-more     | the open mail's last key stands 6 higher than 10 above More's circle (the real closed Duo, 20 Nov)
# MUT src-guard-off        | IP-duocolumn-src.guard            | DuoColumnMetrics.undoGuardMs = 0 (selftest copies the folder)
# MUT src-phone-too        | IP-duocolumn-src.column-only      | DuoColumnKeys.apply changes the phone's foot too (its column guard removed)
# MUT src-undo-elsewhere   | IP-duocolumn-src.undo-place       | the Undo key stands in the tools slot, not where Send was
# MUT src-duo-size         | IP-duocolumn-src.no-duo-size      | the literal 466 typed in a DuoColumn file
# MUT src-hand-colour      | IP-duocolumn-src.no-hand-colour   | a Color(red: typed in a DuoColumn file
# MUT src-word-missing     | IP-duocolumn-src.words            | a key word the catalogue does not hold ("Previous mail")
# MUT src-one-stack        | IP-duocolumn-src.one-stack        | a NavigationStack( opened in a DuoColumn file
# MUT src-swap-slow        | IP-duocolumn-src.sign-swap        | the frame's sign swap runs twice MOTION_MAX_MS (A1; on the self-test's merged copy)
# MUT src-open-sliding     | IP-duocolumn-src.lift-opens       | DuoWheel.slide opens the mail at each step (ThreadPhoneState.step in the slide)
# MUT src-registry-missing | IP-duocolumn-src.frame-hook       | the merged FeatureRegistry.swift does not list DuoColumnFeature
# MUT src-card-unhooked    | IP-duocolumn-src.frame-hook       | the merged PhoneDuoColumn.swift draws no columnCard
# MUT src-back-copied      | IP-duocolumn-src.mail-doors       | the column's Back calls the open mail's state directly, not its door
# MUT src-pair-uncapped    | IP-duocolumn-src.pair-note        | the up key leaves the pair's cap
# MUT src-pair-words       | IP-duocolumn-src.pair-note        | "n of N" carried as the lower key's word again, drawn and read in place of "Next message"
# MUT src-hide-dead        | IP-duocolumn-src.opened-set       | Hide list drawn while the panes part has no act for it (a dead key)
# MUT src-upright-copy     | IP-duocolumn-src.upright-same-keys | the upright row writes its own More key (a second act, a new id)
# MUT src-patch-no-hook    | IP-duocolumn-src.frame-hook       | the merged PhoneKeySlots.swift no longer applies the parts' key adjusters
# MUT src-band-stands-in-frame | IP-duocolumn-src.foot-band | the frame's overlay line asks PhoneFootBand.stands itself: the frame's whole body follows the keyboard (E1.6)
# MUT src-band-lets-through | IP-duocolumn-src.foot-band | the band takes no hit (allowsHitTesting false): a tap under the bar passes to the page under the foot (s248)
# MUT src-one-band-for-both | IP-duocolumn-src.pane-band | today's single band: a tap under the list half gives the stack's keys, so nothing (s292, the left half's y 637)
# MUT src-touch-bottom-unserved | IP-duocolumn-src.touch-bottom-served | the frame's row serves no foot_touch_bottom (E1.2)
# MUT src-focus-outlives   | IP-duocolumn-src.field-leaves-its-focus | the search's field leaves (a result opened, rule N4.1) and its focus record stays: the foot raised after Back

# RULING N4.4 (the lead, 26 Nov, the closed Duo on 53c0c17bf and s238: after a result and Back find_focus True, foot_y 582, find_field_y 582;
# after a Return find_focus False, 590, 594): a foot field that leaves with the screen's flag down clears its own focus record, so the foot that
# follows draws the rest form (PhoneOwnFoot.fieldHoldsFocus reads that record)
# UNIT E1.2 (the lead, 26 Nov, s247 on c143dec80): the frame's row serves the bottom of the box that takes the foot's touches
TOUCH_SERVED = '        row["foot_touch_bottom"] = Double(PhoneFootBand.laidBottom > 0 ? PhoneFootBand.laidBottom : s.footHost)   // E1.2, E1.5: the bottom of the box that takes the foot\'s touches: the band\'s laid bottom while it stands, else the bar host\'s own bottom (setFootHost)\n'
# UNIT E1.5 (the lead, round 1, s248: taps at 646 to 670 opened a result line under the foot): the band under the bar's box, placed by ONE overlay
# line of the frame outside phoneFootBarPlacement, standing only at rest of the own foot
BAND_LINE = "            .overlay(alignment: .bottom) { if own != nil, let keys, footShown { PhoneFootBand(keys: keys) } }   // E1.5, E1.6: the band under the bar's box takes the foot's touches at rest; it asks whether it stands in its own body (PhoneFootBand.swift)\n"
FIELD_LEAVES = ("        .onDisappear { if !find.focused.wrappedValue, let f = PhoneFrameState.shared.findFocus, f.surface == surface, f.focus || f.flag { PhoneFrameState.shared.setFindFocus(surface, focus: false, flag: false) } }   // N4.4: a field that leaves with the screen's flag down holds no keyboard; SC2d: only while the record still says focus or flag (no repeat at a close)\n")   # SC2d (the lead, 29 Nov 21:0x): moved with the line, the same meaning
SRC_MUTANTS = {
    "src-guard-off": ("DuoColumnMetrics.swift", "static let undoGuardMs = 300", "static let undoGuardMs = 0"),
    "src-phone-too": ("DuoColumnKeys.swift", "        guard DuoColumnMode.column else { return set }\n", ""),
    "src-undo-elsewhere": ("DuoUndoKey.swift", "PhoneKey(id: PhoneKeySet.id(surface, .act), slot: .act,", "PhoneKey(id: PhoneKeySet.id(surface, .tools, index: 9), slot: .tools,"),
    "src-duo-size": ("DuoColumnMetrics.swift", "    static let undoGuardMs = 300", "    static let width = 466\n    static let undoGuardMs = 300"),
    "src-hand-colour": ("DuoColumnMetrics.swift", "    static let undoGuardMs = 300", "    static let ink = \"Color(red: 0.2, green: 0.4, blue: 1)\"\n    static let undoGuardMs = 300"),
    "src-word-missing": ("DuoWheel.swift", 'word: "Previous message"', 'word: "Previous mail"'),
    "src-one-stack": ("DuoColumnKeys.swift", "@MainActor\nenum DuoColumnKeys", "private let s = \"NavigationStack(\"\n@MainActor\nenum DuoColumnKeys"),
    "src-swap-slow": ("@bars", "Double(WhooshConstants.MOTION_MAX_MS) / 1000) }", "Double(WhooshConstants.MOTION_MAX_MS) / 500) }"),
    "src-open-sliding": ("DuoWheel.swift", "        if let s = start { passing = Self.target(start: s, steps: Self.steps(dy), count: rows.count) }",
                         "        if let s = start { passing = Self.target(start: s, steps: Self.steps(dy), count: rows.count); _ = ThreadPhoneState.shared.step(1, m) }"),
    "src-registry-missing": ("@registry", "        DuoColumnFeature.self,\n", ""),
    "src-card-unhooked": ("@column", "                PhoneFrameKeys.columnCard?()", "                EmptyView()"),
    "src-back-copied": ("DuoMailKeys.swift", "_ = DuoDoors.open(DuoDoors.back, AppModel.shared)", "_ = ThreadPhoneState.shared.close(AppModel.shared)"),
    "src-pair-words": ("DuoWheel.swift", 'word: "Next message", wordDrawn: false, note: place, cap: Self.cap', 'word: place ?? "Next message", cap: Self.cap'),
    "src-pair-uncapped": ("DuoWheel.swift", 'word: "Previous message", wordDrawn: false, cap: Self.cap,', 'word: "Previous message", wordDrawn: false,'),
    "src-hide-dead": ("DuoMailKeys.swift", "} else if DuoPanesHook.hideList != nil {", "} else {"),
    "src-upright-copy": ("DuoMailKeys.swift", "        let more = keys.filter { $0.slot == .fieldKey }\n", "        let more = [PhoneKey(id: \"iphone-thread.key.more2\", slot: .fieldKey, symbol: \"ellipsis\", word: \"More\") {}]\n"),
    "src-patch-no-hook": ("@keys", "        return adjusters.reduce(set) { $1($0) }", "        return set"),
    "src-focus-outlives": ("@find", FIELD_LEAVES, ""),
    "src-touch-bottom-unserved": ("@feature", TOUCH_SERVED, ""),
    "src-band-lets-through": ("@band", ".contentShape(Rectangle())", ".allowsHitTesting(false)"),
    "src-one-band-for-both": ("@band", "if !pane, inListHalf(p) {", "if false {"),
    "src-band-stands-in-frame": ("@frame", "if own != nil, let keys, footShown { PhoneFootBand(keys: keys) }",
                                 "if own != nil, let keys, footShown, PhoneFootBand.stands(keys) { PhoneFootBand(keys: keys) }"),
}


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Tolerant:
    """The app's acts kept going when one is refused (a key the app does not draw: `nothing to click at <id>`): the refusal is kept with the
    screen and the keys drawn, and the case that reads the act's EFFECT judges it. Reads still raise: a case that cannot read is not judged."""
    def __init__(self, ctl, misses):
        self.ctl, self.misses = ctl, misses

    def click(self, ax):
        try:
            return self.ctl.click(ax)
        except Exception as e:      # noqa: BLE001
            try:
                st = self.ctl.rows("iphone-frame.state")[0]; where = "on %s the column draws %s" % (st.get("surface"), st.get("keys"))
            except Exception:       # noqa: BLE001
                where = "the state unreadable"
            self.misses.append("click %s: %s; %s" % (ax, str(e)[:120], where))
            return None

    def __getattr__(self, name):
        return getattr(self.ctl, name)


class Run:
    def __init__(self, ctl, clock):
        self.twice, self.twice_all = [], set()
        self.twice_detail = {}   # id: the frame's box, measure's box, and the frame's reports for it (key_box_writes, key_box_last)
        self.misses = []
        self.return_after_miss = True   # False only in the self-test's broken copy (the return after a missed fast Back left out)
        self.ctl, self.clock, self.cases = (Tolerant(ctl, self.misses) if ctl is not None else None), clock, []

    def case(self, cid, fn):
        """fn returns (ok, detail); None as ok = not judged."""
        try:
            ok, detail = fn()
        except Exception as e:      # a read that failed: the case is not judged, never green
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def frame_state(self):
        return self.ctl.rows("iphone-frame.state")[0]

    def duo(self):
        return self.ctl.rows(DUO)[0]

    def wait(self, read, want):
        end, got = self.clock.now() + WAIT_S, read()
        while got != want and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def handed_to(self, surface, secs=None):
        """Waits until the frame draws `surface`'s keys (served `foot_keys_of`; the reply's builder, 23 Nov: the frame keeps the mail's keys and
        their doors until the reply's card has handed over, so a read at the surface's word alone saw no tools and the tools case read not
        judged on every device run). The last row and whether the hand-over came."""
        end, s = self.clock.now() + (HAND_S if secs is None else secs), self.frame_state()
        while s.get("foot_keys_of") != surface and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            s = self.frame_state()
        return s.get("foot_keys_of") == surface, s

    def go(self, act, surface, step=""):
        """Runs the step's act and waits for its screen. A key the app does not draw is a judged miss, never an error that stops the run:
        the miss is kept with the screen and the keys drawn at that moment, and the step reads False."""
        try:
            act()
        except Exception as e:      # noqa: BLE001  (lib.ctl.Unreadable: nothing to click at that id)
            s = self.frame_state()
            self.misses.append("%s: %s; on %s the column draws %s" % (step or surface, str(e)[:160], s.get("surface"), s.get("keys")))
            return False
        there = self.wait(lambda: self.frame_state()["surface"], surface) == surface
        if there and surface == C["C3"] and "foot_handed" in self.frame_state():
            # the reply's keys have their doors once the card has taken the foot (the frame holds the mail's keys until its card covers the
            # foot with its content drawn, 06b14bac9 / 42960c04b; local56: "nothing to click at iphone-reply.key.tools.1" on the mail's keys)
            self.wait(lambda: self.frame_state().get("foot_handed"), True)
        return there

    def to_inbox(self):
        """Back to the inbox by the screen's OWN way out (the search's Cancel, the selection's Cancel, Mailboxes' Back), else the system's back
        (the run's first fault, 20 Nov: the system's back from the search left no inbox key to press); True on the inbox with its own set drawn."""
        for _ in range(3):
            s = self.frame_state()
            if s.get("surface") == C["C1"] and BOXES in s.get("keys", []):
                return True
            way = [k for k, sl in zip(s.get("keys", []), s.get("slots", [])) if sl == "way-out"]
            try:
                if way and way[0] != BOXES:
                    self.ctl.click(way[0])          # the screen's own way out: the search's or the selection's Cancel, Mailboxes' Back
                else:
                    self.ctl.send("stack", "system-back")
            except Exception as e:  # noqa: BLE001
                self.misses.append("back to the inbox from %s: %s" % (s.get("surface"), str(e)[:160]))
            self.wait(lambda: (self.frame_state().get("surface"), BOXES in self.frame_state().get("keys", [])), (C["C1"], True))
        s = self.frame_state()
        return s.get("surface") == C["C1"] and BOXES in s.get("keys", [])

    def frames(self, s, note=False):
        """The COLUMN's keys, each by the frame's own box (`key_frames`, PhoneFrameKeyButton's measure of itself, in the order of `keys`):
        never `measure` of an id another view may also carry (the 20:38 run: the reply's own tool row under the frame's key ids, read at
        x 344 inside the app). A key the frame has not laid out yet falls back to `measure`. `twice`: ids `measure` finds somewhere else."""
        sc = s.get("scale") or 1
        own = s.get("key_frames") or []
        out = {}
        if note:
            self.twice = []
        for i, (k, slot) in enumerate(zip(s["keys"], s["slots"])):
            box = own[i] if i < len(own) and len(own[i]) == 4 else None
            try:
                f = self.ctl.measure(k)["frame"]
                m = [float(f["x"]), float(f["y"]), float(f["w"]), float(f["h"])]
            except Exception:
                m = None
            if box is None:
                box = m
            elif m is not None and (abs(m[0] - box[0]) > 2 or abs(m[1] - box[1]) > 2):
                if note:
                    self.twice.append("%s (the column's at x %.0f, another view's at x %.0f)" % (k, box[0] / sc, m[0] / sc))
                    self.twice_all.add(k)
                    w = (s.get("key_box_writes") or [])
                    self.twice_detail[k] = {"frame": [round(v / sc, 1) for v in box], "measure": [round(v / sc, 1) for v in m],
                                            "writes": w[i] if i < len(w) else None, "last": (s.get("key_box_last") or [None] * (i + 1))[i] if i < len(s.get("key_box_last") or []) else None,
                                            "on": s.get("surface"),
                                            # local60: the last three reports [ms since the id came, x, y, w, h, instance, rest count] and the rest bumps
                                            "history": (s.get("key_box_history") or [None] * (i + 1))[i] if i < len(s.get("key_box_history") or []) else None,
                                            "rests": (s.get("key_box_rests") or [None] * (i + 1))[i] if i < len(s.get("key_box_rests") or []) else None,
                                            "arrivals": (s.get("key_arrivals") or [None] * (i + 1))[i] if i < len(s.get("key_arrivals") or []) else None,
                                            # CD1b: each reader's first reads [ms since the id came, x, y, w, h, instance, rest count, told 1/0] and
                                            # the plain store's drawings [instance, x, y, w, h, store order, s since its last box, this arrangement 1/0, the rest's waits in course or -1 (CD1c)]
                                            "reads": (s.get("key_box_reads") or [None] * (i + 1))[i] if i < len(s.get("key_box_reads") or []) else "not served",
                                            "live": (s.get("key_live_drawn") or [None] * (i + 1))[i] if i < len(s.get("key_live_drawn") or []) else "not served"}
            out[k] = {"slot": slot, "x": box[0] / sc, "y": box[1] / sc, "w": box[2] / sc, "h": box[3] / sc}
        return out

    def settled_frames(self, s):
        """The column's boxes once the column has settled: read again a push's time later until two reads agree (the 20:38 run, at a load of
        150 to 290: the inbox's key read back mid-push after Back). Two reads that never agree within WAIT_S: the last read."""
        end = self.clock.now() + WAIT_S
        a = self.frames(s)
        while self.clock.now() < end:
            self.clock.sleep(PUSH_S)
            b = self.frames(self.frame_state())
            if set(a) == set(b) and all(abs(a[k]["y"] - b[k]["y"]) <= 0.5 and abs(a[k]["x"] - b[k]["x"]) <= 0.5 for k in a):
                return self.frames(self.frame_state(), note=True)   # settled: now an id found elsewhere by `measure` is a second drawing
            a = b
        return self.frames(self.frame_state(), note=True)


def undo_seconds():
    try:
        from lib.fixture import const
        return int(const("UNDO_SEND_DEFAULT_S"))
    except Exception:
        text = open(os.path.join(ROOT, "docs", "CONSTANTS.md"), encoding="utf-8").read()
        m = re.search(r"UNDO_SEND_DEFAULT_S\D+(\d+)", text)
        return int(m.group(1)) if m else 10


def one_column(fr, s, twice=()):
    """Rule 1: every key in one column at the trailing edge, beyond the app's box, centres on one axis, tops in order. Judged on the column's
    own key boxes; an id another view also draws is named (`twice`), not judged here."""
    sc = s.get("scale") or 1
    app1 = (s["content_x"] + s["content_w"]) / sc
    cx = [f["x"] + f["w"] / 2 for f in fr.values()]
    ys = [f["y"] for f in fr.values()]
    ok = bool(cx) and max(cx) - min(cx) <= 2 and all(x > app1 for x in cx) and ys == sorted(ys)
    return ok, "key centres x %s beyond the app's box end %.0f; tops %s%s" % ([round(x) for x in cx], app1, [round(y) for y in ys],
                                                                         "; ids drawn twice: %s" % list(twice) if twice else "")


TOP_SLOTS = ("way-out", "act", "tools")


def one_pitch(sets):
    """The lead's rule (20 Nov, K1): inside one group (the keys above the gap; the keys under it) every key keeps ONE pitch, the group's tallest
    word giving it. Judged on the tops of the column's own key boxes, between two keys of a group whose upper one is a key (a cap's cells are
    the wheel's ids, outside the rule): the pitches of one group agree within 1. Drive it in French on the closed Duo (Boîtes aux lettres)."""
    out, ok = [], True
    for name, fr in sets.items():
        for group in (TOP_SLOTS, ("bar",)):
            ks = sorted([(f["y"], k) for k, f in fr.items() if f["slot"] in group], key=lambda a: a[0])
            steps = [round(b[0] - a[0], 1) for a, b in zip(ks, ks[1:]) if a[1] not in (UP, DOWN) and b[1] not in (UP, DOWN)]
            ok = ok and (not steps or max(steps) - min(steps) <= 1)
            out.append("%s %s %s" % (name, "top" if group == TOP_SLOTS else "bottom", steps or "one key"))
    return ok, "the pitches inside each group (one within 1): " + "; ".join(out)


def word_over_more(fr):
    """K2: on the closed Duo the open mail's last column key (Snooze) ends 10 above the circle of the field's key (More, the foot row's), as
    drawing C2 draws them: 78 between the two centres for a key of 68."""
    more = [f for f in fr.values() if f["slot"] == "field-key"]
    low = sorted([f for f in fr.values() if f["slot"] == "bar"], key=lambda f: f["y"])
    if not more or not low:
        return False, "More %s, the bar's keys %s: the open mail's column lacks one" % (bool(more), len(low))
    gap = more[0]["y"] - (low[-1]["y"] + low[-1]["h"])
    return abs(gap - 10) <= 1, "the last key's bottom %.0f, More's top %.0f: %.1f between them (drawn 10)" % (low[-1]["y"] + low[-1]["h"], more[0]["y"], gap)


_CAT = {}


def keys_above_keyboard(s):
    """The column's fit rule (lead, 20 Nov, the reply on the real closed Duo with the keyboard up): no key box crosses the keyboard's top, and
    a key the row names as overflow (`column_overflow`) is not drawn (no box); `column_fits` says whether all of the set is drawn."""
    sc = s.get("scale") or 1
    kb_top, kb_h = float(s.get("keyboard_top") or 0) / sc, float(s.get("keyboard_h") or 0)
    if kb_h <= 0:
        return None, "the keyboard is not up on the reply after typing (keyboard_h %r): rerun where the typing raises it" % s.get("keyboard_h")
    over = s.get("column_overflow") or []
    boxes = dict(zip(s.get("keys", []), s.get("key_frames", [])))
    under = ["%s bottom %.0f" % (k, (b[1] + b[3]) / sc) for k, b in boxes.items() if len(b) == 4 and (b[1] + b[3]) / sc > kb_top + 0.5]
    # an overflow key is neither drawn nor listed as drawn (dev-77ab7d081: the opened reply listed tools.0 to .2 with no box)
    drawn_over = [k for k in over if len(boxes.get(k) or []) == 4 or k in (s.get("keys") or [])]
    fits = s.get("column_fits")
    return (not under and not drawn_over and fits == (not over),
            "keyboard top %.0f; keys crossing it %s; overflow %s (drawn anyway: %s); column_fits %r" % (kb_top, under or "none", over or "none", drawn_over or "none", fits))


SAVE = "iphone-search.key.tools.1"


def nothing_ticks_at_rest(r):
    """The lead's stack read at rest (23 Nov, the opened Duo, nothing touched): two of the frame's timelines ticked 30 times a second, about 8 %
    of the main thread. The inbox at rest for two seconds: the frame's timelines took no tick in the last second (`timeline_ticks_1s`)."""
    r.clock.sleep(2.0)
    n = r.frame_state().get("timeline_ticks_1s")
    if n is None:
        return None, "the row serves no timeline_ticks_1s (a build before the count)"
    return n == 0, "timeline ticks in the last second at rest: %r (wanted 0)" % n


def card_beside_the_wheel(sliding, rested):
    """Drawing M8 (`.jog` beside the rocker; the lead, 23 Nov: the app's card stood at the column's top, one and a half keys above the wheel):
    while the thumb slides, the card's served box (`column_card`) has its centre inside the wheel pair's boxes (`key_frames` of the two wheel
    keys); at rest no card is drawn. The drawing's round grey mark and trail (`.thumbd`, `.trail2`) are the FINGER drawn on the board (M5 draws
    the same mark under a dragged file), not the app's: nothing of them is asked of the app."""
    boxes = dict(zip(sliding.get("keys") or [], sliding.get("key_frames") or []))
    pair = [boxes.get(k) for k in (UP, DOWN) if len(boxes.get(k) or []) == 4]
    card = sliding.get("column_card") or []
    if len(pair) < 2 or len(card) != 4:
        return None, "no wheel pair (%d) or no card box served (%r)" % (len(pair), card)
    top, bottom = min(b[1] for b in pair), max(b[1] + b[3] for b in pair)
    centre = card[1] + card[3] / 2
    gone = (rested.get("column_card") or [0, 0, 0, 0])[3] == 0
    ok = top <= centre <= bottom and card[3] > 0 and gone
    # the place's own terms as the app served them while the card was drawn (PhoneColumnCard.fields): a red line names the wrong term itself
    terms = "" if ok else "; the place's terms: card_centre_wanted %r, card_room %r, card_keys %r, card_height %r, card_top_placed %r, column_inner_y %r, column_inner_h %r, scale %r" % tuple(
        sliding.get(k) for k in ("card_centre_wanted", "card_room", "card_keys", "card_height", "card_top_placed", "column_inner_y", "column_inner_h", "scale"))
    return ok, "the card's centre %.0f, the wheel pair %.0f to %.0f; at rest the card %s%s" % (
        centre, top, bottom, "gone" if gone else "still drawn %r" % rested.get("column_card"), terms)


CARD_EMBLEM = 44   # drawing M8 (board iphone-duo-s1/check-live-mechanics.html `.jog .emw.big`, `svg.emb` width and height 44)


def card_emblem(d, sliding):
    """Drawing M8: the card holds the MAIL's emblem (the one the inbox row draws for that mail) at 44 by 44, centred on the card's height. Read
    on the emblem's served box (`card_emblem`, iphone-duo.state) against the card's (`column_card`), both global, in the column's points."""
    e, card, sc = d.get("card_emblem") or [], sliding.get("column_card") or [], sliding.get("scale") or 1
    if len(e) != 4 or len(card) != 4 or not card[3]:
        return None, "no emblem box (%r) or no card box (%r) served while the card is up" % (e, card)
    w, h = e[2] / sc, e[3] / sc
    off = abs((e[1] + e[3] / 2) - (card[1] + card[3] / 2)) / sc
    inside = card[0] <= e[0] and e[0] + e[2] <= card[0] + card[2]
    return (abs(w - CARD_EMBLEM) <= 0.5 and abs(h - CARD_EMBLEM) <= 0.5 and off <= 1 and inside,
            "the emblem %.1f by %.1f (drawn %d), its centre %.1f from the card's centre, inside the card %s; emblem %r, card %r" % (w, h, CARD_EMBLEM, off, inside, e, card))


def search_save_whole(r):
    """The lead, s12 on fbce9ad21 (the closed Duo, dark): "quote" typed, one result, the keyboard up: the column drew two keys with their words and
    no Save; Save showed only after the page came back. Type until the first result (one `type` verb per letter), then the column holds its three
    keys (Cancel, Filter, Save) whole above the keyboard's top, none of them overflow.
    THE FIELD FIRST (the lead's ruling, 23 Nov, device 4bb27f9d3: the line equalled the search's EMPTY state): a letter typed before the
    search's field holds the keyboard falls into the shared buffer the search's opening empties. The first letter waits on the frame's row
    (`find_focus` True and `keyboard_h` above 0; that row never settles the search); a wait that ends without them fails, nothing typed."""
    focus = r.wait(lambda: (lambda f: bool(f.get("find_focus")) and float(f.get("keyboard_h") or 0) > 0)(r.frame_state()), True)
    if focus is not True:
        f = r.frame_state()
        return False, "the search's field never held the keyboard within %.0f s (find_focus %r, keyboard_h %r, surface %r, keys %s): nothing typed" % (
            WAIT_S, f.get("find_focus"), f.get("keyboard_h"), f.get("surface"), f.get("keys"))
    for letter in "quote":
        r.ctl.type(letter); r.clock.sleep(0.3)
    waited_from = r.clock.now()   # UNIT K1.4: the wait for Save, timed by the run's clock (no read added)
    r.wait(lambda: SAVE in (r.frame_state().get("keys") or []), True)
    waited = r.clock.now() - waited_from
    r.clock.sleep(SETTLE_S)
    s = r.frame_state()
    keys = s.get("keys") or []
    three = keys[:3] == ["iphone-search.key.way-out", "iphone-search.key.tools.0", SAVE]
    whole, why = keys_above_keyboard(s)
    if whole is None:
        return None, why
    # the lead's served read (s16): at the first result the room came from the bare branch with the keyboard up (Save overflowed)
    branch = s.get("column_room_from") == "keyboard"
    # s18: the foot's bar and its ground drawn over the column's strip cut Save in half: no key box meets the bar's box or its ground
    def meets(b, x, y, w, h):
        return w > 0 and h > 0 and b[0] < x + w - 0.5 and x < b[0] + b[2] - 0.5 and b[1] < y + h - 0.5 and y < b[1] + b[3] - 0.5
    bar = [float(s.get(k) or 0) for k in ("foot_x", "foot_y", "foot_w", "foot_h")]
    gnd = [float(s.get(k) or 0) for k in ("ground_x", "ground_y", "ground_w", "ground_h")]
    met = [k for k, b in zip(keys, s.get("key_frames") or []) if len(b) == 4 and (meets(b, *bar) or meets(b, *gnd))]
    branch = branch and not met
    ok = three and whole and branch
    words = "the column's keys %s (wanted Cancel, Filter, Save); %s; the fit %r, the room from %r (wanted keyboard; %s), words %r; keys meeting the bar %s or its ground %s: %s" % (
        keys, why, s.get("column_fit"), s.get("column_room_from"), s.get("column_room_why"), s.get("column_words"), bar, gnd, met or "none")
    # AFTER the verdict only (reading the search's row settles the search): its focus, text and count
    try:
        q = (r.ctl.rows("iphone-search.state") or [{}])[0]
    except Exception as e:      # noqa: BLE001 - a build without the row
        q = {"unread": str(e)[:60]}
    # UNIT K1.2 (the lead, 27 Nov: the case failed in the step's own runs, 2 of 3 on 922678be7, never in 27 of the lead's): the same row's
    # facts that tell the three stories apart (the search had not run, its set was not handed again, nothing to save); a field the row does
    # not serve is written as absent
    def got(k):
        return q[k] if k in q else "absent"
    set_keys = got("set_keys")
    set_keys = [str(x).split(".key.")[-1] for x in set_keys] if isinstance(set_keys, list) else set_keys   # "way-out", "tools.0", "tools.1"
    # UNIT K2.1: three facts the row computes BEFORE its own settle (text_unseen) and two counts since launch
    facts = "can_save %r, state %r, meaning %r, set_keys %s, keys_last_hand %r, keys_builds %r, keys_owed %r, text_unseen %r, typed_changes %r, searches_run %r" % (
        got("can_save"), got("state"), got("meaning"), set_keys, got("keys_last_hand"), got("keys_builds"), got("keys_owed"),
        got("text_unseen"), got("typed_changes"), got("searches_run"))
    # K1.3: ONE more read of the frame's row, after the search's row was read (that read settles the search): does Save stand then?
    after = r.frame_state()
    after_keys = [str(x).split(".key.")[-1] for x in (after.get("keys") or [])]
    return ok, words + "; the wait for Save %.1f s; after the verdict: find_focus %r, the search's text %r, count %r; the search's row: %s; after the row's read: the frame's keys %s, find_focus %r, keyboard_h %r" % (
        waited, s.get("find_focus"), q.get("text", q.get("unread")), q.get("count"), facts, after_keys, after.get("find_focus"), after.get("keyboard_h"))


def _drop():
    """The drawing's drop of the Duo's foot row from the screen's bottom (duo.css `.fld.dfld{bottom:30px}`), the frame's own constant read from
    its source (PhoneDuoColumn.swift `static let duoFootDrop`); None when the line is not there (the case then fails on its place)."""
    try:
        m = re.search(r"static let duoFootDrop: CGFloat = (\d+(?:\.\d+)?)", open(os.path.join(ROOT, "Sources", "Features", "PhoneFrame", "PhoneDuoColumn.swift"),
                                                                               encoding="utf-8").read())
    except OSError:
        return None
    return float(m.group(1)) if m else None


DROP = _drop()


def scaled_space_limit(st):
    """UNIT TR2b: the figures that prove a scaled stand-in's limit, or "" at scale 1 (the device type): the scale, the space's bottom in the
    window's points (origin_y + space_h x scale) and the screen's bottom the frame serves (the window's, not the space's)."""
    sc = float(st.get("scale") or 1)
    if abs(sc - 1.0) <= 0.01:
        return ""
    oy, sh = float(st.get("origin_y") or 0), float(st.get("space_h") or 0)
    return "scale %.4f; the space's bottom %.1f (origin_y %.1f + space_h %.1f x scale); the screen's bottom served %s; no bottom inset in the stand-in" % (
        sc, oy + sh * sc, oy, sh, st.get("screen_bottom"))


def field_inside_its_bar(r):
    """The lead's served read (s16 on 9987b0554): after a result was opened and Back pressed, the foot's bar stood at the screen's foot (foot_y
    590) while its field was drawn lifted to 312; the bar's host takes no touch outside its box, so two taps on the token's cross never arrived.
    The search's first result opened, then Back: the raised field (served find_field_y, find_field_h) lies inside the bar's own box (foot_y,
    foot_h), so every control drawn in it, the token's cross included, takes its taps."""
    # the first read in the SAME state as after Back (the lead's ruling, 23 Nov): the search holds the five letters (Save among the keys)
    held = r.wait(lambda: SAVE in (r.frame_state().get("keys") or []), True)
    if held is not True:
        return None, "the search does not hold the typed words (no Save among the keys %s): nothing to compare" % r.frame_state().get("keys")
    a = r.frame_state()   # the search opened from the list, the first result, the keyboard up
    try:
        r.ctl.click("iphone-search.results.0")
    except Exception as e:      # noqa: BLE001 - no result to open
        return None, "no first result to open: %s" % str(e)[:100]
    r.wait(lambda: r.frame_state().get("surface"), C["C2"])
    r.ctl.click(MAIL_BACK)
    r.wait(lambda: r.frame_state().get("surface"), C["C4"])
    r.clock.sleep(SETTLE_S)
    # RULING N4.3 (the lead, 26 Nov, build ca2e68204: rule N4.1 puts the keyboard down when a result is opened): after the result and Back the
    # keyboard is DOWN by rule (keyboard_h 0, the search's `keyboard_down_by` reads `result`) and the field rests inside its bar, in the SAME rest
    # state as after a Return on the same words; the field's door then raises it, inside its bar, in the SAME raised state as opened from the list
    s = r.frame_state()
    try:
        by_why = (r.ctl.rows("iphone-search.state") or [{}])[0].get("keyboard_down_by")
    except Exception as e:      # noqa: BLE001 - a build without the row
        by_why = "unread: %s" % str(e)[:60]

    def inside(x):
        fy, fh, by, bh = (float(x.get(k) or 0) for k in ("find_field_y", "find_field_h", "foot_y", "foot_h"))
        touch, twords = takes(x)
        return (fh > 0 and by - 0.5 <= fy and fy + fh <= by + bh + 0.5 and touch,
                "the field drawn %.0f to %.0f, its bar's box %.0f to %.0f, %s" % (fy, fy + fh, by, by + bh, twords))

    def takes(x):
        # UNIT E1.3 (the lead, 26 Nov, s247: a real tap at 646 on the field drawn 594 to 648 raised no keyboard, 0 of 3): every point the field is
        # drawn on takes its tap: the drawn field's bottom lies within the box that takes the foot's touches (served `foot_touch_bottom`)
        fy, fh = (float(x.get(k) or 0) for k in ("find_field_y", "find_field_h"))
        tb = x.get("foot_touch_bottom")
        if tb is None:
            return False, "foot_touch_bottom not served"
        tb = float(tb)
        if fy + fh <= tb + 0.5:
            return True, "the touches taken to %.0f (the field's every point)" % tb
        return False, "the field's last %.0f points lie under the box that takes the foot's touches (foot_touch_bottom %.0f)" % (fy + fh - tb, tb)

    def at_rest(x):
        # RULING N4.6 (the lead, 26 Nov, s243 on 2b6a08761): the REST state as it is drawn. The field's top inside its bar's box, its height the
        # bar's rest height, its bottom at the screen's bottom (served `screen_bottom`) less the drawing's drop (the frame's own constant,
        # PhoneMetrics.duoFootDrop, read from its source: the frame serves no drop and the ledger holds none), each within half a point. A bottom
        # under the bar's box is the dead strip, its own tracked item: named with its size, not judged here.
        fy, fh, by, bh = (float(x.get(k) or 0) for k in ("find_field_y", "find_field_h", "foot_y", "foot_h"))
        sb = float(x.get("screen_bottom") or 0)
        top_in = fh > 0 and by - 0.5 <= fy <= by + bh + 0.5
        height = fh > 0 and abs(fh - bh) <= 0.5
        place = sb > 0 and DROP is not None and abs((fy + fh) - (sb - DROP)) <= 0.5
        touch, twords = takes(x)
        # RULING E1.4 (the lead, 26 Nov, s248 on c143dec80: taps at 646, 652, 660 and 670 opened a result line under the foot, 8 of 8): at rest
        # the box that takes the foot's touches reaches the screen's bottom, so nothing under the foot takes a tap
        tb = float(x.get("foot_touch_bottom") or 0)
        reach = sb > 0 and tb >= sb - 0.5
        rwords = ("the touches taken to the screen's bottom" if reach else
                  "the box that takes the foot's touches ends %.0f above the screen's bottom (a tap there passes to the page under the foot)" % (sb - tb))
        words = "the field drawn %.0f to %.0f, its bar's box %.0f to %.0f, the screen's bottom %.0f less the drop %s: %s (top inside %r, height the bar's %r, place %r); %s; %s" % (
            fy, fy + fh, by, by + bh, sb, DROP, sb - (DROP or 0), top_in, height, place, twords, rwords)
        return top_in and height and place and touch and reach, words

    def differing(x, y):
        return [(k, x.get(k), y.get(k)) for k in ("foot_state", "foot_y", "find_field_y")
                if (x.get(k) != y.get(k) if k == "foot_state" else abs(float(x.get(k) or 0) - float(y.get(k) or 0)) > 0.5)]
    down = float(s.get("keyboard_h") or 0) == 0 and by_why == "result"
    rest_in, rest_words = at_rest(s)
    r.ctl.click("iphone-search.key.field")      # the field's own door: a tap on the field
    r.wait(lambda: float(r.frame_state().get("keyboard_h") or 0) > 0, True)
    r.clock.sleep(SETTLE_S)
    u = r.frame_state()
    up_in, up_words = inside(u)
    raised_same = differing(a, u)                # ONE STATE (s16): raised as when the search was opened from the list
    r.ctl.click("iphone-search.field.submit")   # a Return on the same words: the rest state the result's must equal
    r.wait(lambda: float(r.frame_state().get("keyboard_h") or 0) == 0, True)
    r.clock.sleep(SETTLE_S)
    q = r.frame_state()
    rest_same = differing(q, s)
    ret_in, ret_words = at_rest(q)
    ok = down and rest_in and ret_in and up_in and not raised_same and not rest_same
    lim = scaled_space_limit(s)
    if lim:
        # UNIT TR2b (the lead, 1 Dec; TR2 group A): the frame lays the bar's box on the SAFE edge and draws the field from the SCREEN's bottom
        # (PhoneDuoColumn.swift `phoneDrawnBottom`, b6074ee50); a scaled stand-in has no bottom inset, so the two cannot meet there as they do
        # on the device (bar 590 to 644, field 594 to 648). Never a verdict in a scaled space, never PASS: judged on the Duo device type
        return None, "the scaled space cannot show it: judged on the Duo device type (%s); what it read: field %s to %s, bar %s to %s" % (
            lim, s.get("find_field_y"), round(float(s.get("find_field_y") or 0) + float(s.get("find_field_h") or 0), 1), s.get("foot_y"),
            round(float(s.get("foot_y") or 0) + float(s.get("foot_h") or 0), 1))
    return ok, ("after the result and Back: keyboard_h %r, keyboard_down_by %r, at rest %s (as drawn %r); after the field's door: %s (inside %r), "
                "against opened from the list differing: %s; after a Return: keyboard_h %r, at rest %s (as drawn %r); at rest after a Return against after "
                "the result differing: %s (carrier %r, %r, %r)" % (
                    s.get("keyboard_h"), by_why, rest_words, rest_in, up_words, up_in, raised_same or "none", q.get("keyboard_h"), ret_words, ret_in,
                    rest_same or "none", a.get("foot_carrier"), u.get("foot_carrier"), q.get("foot_carrier")))


def kept_send_case(before, after):
    """The lead, wave-w7 on 035125877 (the closed Duo's send w2: "key kept outside the bounds", the wave from the corner): right after a press
    of the column's Send key with the keyboard up, the kept box (`kept_send_key`) is the key's box as drawn at the press, within 4 points,
    and stands above the keyboard's top (the stage the wave plays on)."""
    sc = before.get("scale") or 1
    drawn = dict(zip(before.get("keys") or [], before.get("key_frames") or [])).get(SEND) or []
    kept = after.get("kept_send_key") or []
    if "kept_send_key" not in after:
        return None, "the row serves no kept_send_key"
    if not drawn:   # the device run of c9fd49eb4 read [] here: say what the row held, so the next run names it
        return False, ("the Send key %s has no drawn box before the press: keys %s, key_frames %s, top_surface %r; after the press: kept %s (%r), the press "
                       "saw %s of %s" % (SEND, before.get("keys"), before.get("key_frames"), before.get("top_surface"), kept, after.get("kept_send_key_from"),
                                         after.get("pressed_seen"), after.get("pressed_drawings")))
    kb = float(before.get("keyboard_top") or 0) / sc if float(before.get("keyboard_h") or 0) > 0 else 0
    near = len(drawn) == 4 and len(kept) == 4 and all(abs(a - b) <= 4 for a, b in zip(drawn, kept))
    above = kb == 0 or (len(kept) == 4 and (kept[1] + kept[3]) / sc <= kb + 0.5)
    # wave-w8 on c9fd49eb4: the closed Duo served the opened Duo's press (867 in a window of 466): the kept box's centre inside the window
    sx, sy, sw, sh = (float(after.get(k) or 0) for k in ("screen_x", "screen_y", "screen_w", "screen_h"))
    # local45 on the real closed Duo: the app's screen box is 382 wide and the column's key stands past it (382 to 450): the window is the
    # app's box joined with the column layer's (column_x, column_w), as the frame's own room
    cx, cw = float(after.get("column_x") or 0), float(after.get("column_w") or 0)
    if cw > 0:
        right = max(sx + sw, cx + cw)
        sx, sw = min(sx, cx), right - min(sx, cx)
    inside = len(kept) == 4 and sw > 0 and sx <= kept[0] + kept[2] / 2 <= sx + sw and sy <= kept[1] + kept[3] / 2 <= sy + sh
    return near and above and inside, ("the Send key drawn at %s, the kept box %s (%s, %s), the keyboard's top %s, the window %s (wanted the drawn box "
                                       "within 4, above the keyboard, inside the window; the press saw %s of %s)" % (
        drawn, kept, after.get("kept_send_key_from"), after.get("kept_send_key_arrangement"), ("%.0f" % kb) if kb else "down", [sx, sy, sw, sh],
        after.get("pressed_seen"), after.get("pressed_drawings")))


class HandOverMissing(Exception):
    """The reply's card never handed the foot's keys over (the row read last rides with it)."""


def no_send_in_flight(r):
    """Waits, on the served state only, until no send counts (`undo_live` False), up to the undo window and one second."""
    end = r.clock.now() + undo_seconds() + 1.0
    while r.duo().get("undo_live") and r.clock.now() < end:
        r.clock.sleep(STEP_S)
    return not r.duo().get("undo_live")


def reply_while_counting(r):
    """A PERSON'S SEQUENCE (the lead's ruling, 23 Nov 20:4x): Send on a reply, then, while its undo window still counts (served `undo_live`),
    Reply again on the same mail: the new reply takes the foot (`foot_keys_of` the reply's, `foot_handed` True, its tools in the foot row)
    within HAND_S, the frame's own hand-over time. It never waits for the window to end: red here is the app's."""
    def run():
        if not no_send_in_flight(r):
            return None, "a send still counts from an earlier case (undo_live %r)" % r.duo().get("undo_live")
        r.to_inbox()
        if not r.go(lambda: r.ctl.click(ROW0), C["C2"], "C2 for the counting reply"):
            return None, "the open mail was not reached"
        if not r.go(lambda: r.ctl.click(REPLY), C["C3"], "C3 before the send"):
            return None, "the reply was not reached"
        r.handed_to(C["C3"])
        r.ctl.type("Thanks, confirmed.")
        r.ctl.click(SEND)
        live = r.wait(lambda: r.duo().get("undo_live"), True)
        if live is not True:
            return None, "no send counts after Send (undo_live %r)" % live
        back = r.wait(lambda: r.frame_state().get("surface"), C["C2"])
        if back != C["C2"]:
            return None, "the open mail is not back after Send (surface %r)" % back
        r.ctl.click(REPLY)
        at_open = r.duo().get("undo_live")
        handed, row = r.handed_to(C["C3"])
        after = r.duo().get("undo_live")
        words = ("Reply opened while the send counts (undo_live %r at the open, %r after the wait of at most %.0f s): foot_keys_of %r, foot_handed %r, "
                 "surface %r, foot_tools %s" % (at_open, after, HAND_S, row.get("foot_keys_of"), row.get("foot_handed"), row.get("surface"), row.get("foot_tools")))
        r.to_inbox()
        if at_open is not True:
            return None, "the window ended before Reply was opened: " + words
        return handed and row.get("foot_handed") is True and bool(row.get("foot_tools")), words
    r.case("IP-duocolumn-1.reply-while-send-counts", run)


def tools_case(r):
    """Drawing D3 (iphone-duo-device-r1, lead 21 Nov): on the closed Duo the reply's tools stand in the foot row in place of the field; with
    the keyboard up the bar stands 8 above it (its 44 squares end 5 + 8 above the keyboard's top), no tool box under the keyboard, and each
    tool, clicked once on a fresh reply, changes what is drawn (the frame's state row: keys, words, top, keyboard)."""
    def fresh():
        r.to_inbox()
        r.go(lambda: r.ctl.click(ROW0), C["C2"], "C2 for the tools")
        r.go(lambda: r.ctl.click(REPLY), C["C3"], "C3 for the tools")
        handed, row = r.handed_to(C["C3"])
        if not handed:
            raise HandOverMissing(row)
        r.ctl.type("Thanks, confirmed.")
        return r.frame_state()
    def settled(s):
        # the lead, 22 Nov (the real closed Duo's rows): after typing the keyboard grows (its suggestions bar) and the tools follow it; ONE row read
        # once both stand still (two reads in a row agree on the keyboard's top and the tools' boxes), so the top and the boxes are of one moment
        for _ in range(8):
            r.clock.sleep(STEP_S)
            now = r.frame_state()
            if (now.get("keyboard_top"), now.get("keyboard_h"), now.get("foot_tool_frames")) == (s.get("keyboard_top"), s.get("keyboard_h"), s.get("foot_tool_frames")):
                return now
            s = now
        return s
    def run():
        # a FRESH reply: no send in flight (the lead's ruling, 23 Nov: a reply opened while a send counts is its own case below)
        if not no_send_in_flight(r):
            return None, "a send still counts after its window (undo_live %r): the fresh reply is not judged" % r.duo().get("undo_live")
        try:
            s = settled(fresh())
        except HandOverMissing as e:
            row = e.args[0]
            return False, "the reply never took the foot within %.0f s: foot_keys_of %r, foot_handed %r, surface %r, keys %s, foot_tools %s" % (
                HAND_S, row.get("foot_keys_of"), row.get("foot_handed"), row.get("surface"), row.get("keys"), row.get("foot_tools"))
        placed_row = s   # the row the place is judged on: printed as it was, never a later one
        tools = s.get("foot_tools") or []
        if not tools:
            return None, "the reply hands the foot row no tools yet (foot_tools empty): the reply's part moves them (PhoneKeySlot.footTool)"
        sc = s.get("scale") or 1
        kb, kh = float(s.get("keyboard_top") or 0) / sc, float(s.get("keyboard_h") or 0)
        if kh <= 0:
            return None, "the keyboard is not up on the reply after typing (keyboard_h %r)" % s.get("keyboard_h")
        boxes = [b for b in (s.get("foot_tool_frames") or []) if len(b) == 4]
        bottoms = [(b[1] + b[3]) / sc for b in boxes]
        squares = [(b[1] + b[3]) / sc for b in boxes[1:]]
        placed = len(boxes) == len(tools) and all(y <= kb + 0.5 for y in bottoms) and all(abs(y - (kb - 8 - 5)) <= 1.5 for y in squares)
        acts = []
        for i, tool in enumerate(tools):
            if i:
                s = fresh()
            # what a tool changes: the frame's row, AND the reply's own state (the lead, local56 on 71749cbfd: Write a draft read False on the
            # frame's row alone; its act is the reply's AI phase and text, never the frame's keys)
            def look(x):
                rs = (r.ctl.rows("iphone-reply.state") or [{}])[0]
                return (x.get("top_surface"), x.get("keys"), x.get("words"), x.get("keyboard_h"), x.get("surface"),
                        rs.get("ai_phase"), rs.get("ai_text"), rs.get("text"), rs.get("dictating"), rs.get("focused"))
            before = look(s)
            r.ctl.click(tool)
            r.clock.sleep(STEP_S * 3)
            acts.append((tool, look(r.frame_state()) != before))
        r.to_inbox()
        # A3 (local43 on 1fce27de8, the raised shift of 765e8c9e9 in it): a failing place prints the foot's holder and drawn row the row held
        p = placed_row
        where = "" if placed else "; the row judged: foot_y %r h %r, foot_top_y %r, keyboard_top %r h %r, tool frames %r, scale %r" % (
            p.get("foot_y"), p.get("foot_h"), p.get("foot_top_y"), p.get("keyboard_top"), p.get("keyboard_h"), p.get("foot_tool_frames"), p.get("scale"))
        return placed and all(a for _, a in acts), ("keyboard top %.0f; the tools' bottoms %s (the squares wanted at %.0f, 8 above the keyboard and 5 "
                                                    "inside the 54 bar); each tool clicked on a fresh reply changed what is drawn: %s%s"
                                                    % (kb, [round(y) for y in bottoms], kb - 13, acts, where))
    r.case("IP-duocolumn-1.reply-tools-bar", run)


def duo_head(states):
    """duo.css `.dhead` on the closed Duo (lead, 21 Nov): the title at 30, its top 22 below the head's top, the head at least 62 tall. Read on the
    inbox and Mailboxes from the frame's own row (the head PhoneTitleLine drew last); the open mail and the reply serve their own heads."""
    out, ok = [], True
    for name, s in states.items():
        sc = s.get("scale") or 1
        pt, top, h = s.get("head_pt"), (float(s.get("head_title_y") or 0) - float(s.get("head_y") or 0)) / sc, float(s.get("head_h") or 0) / sc
        good = pt == 30 and abs(top - 44) <= 1.5 and h >= 84 - 0.5   # unit E1.1 (the lead, 27 Nov): the Duo's top air 44 (DUO_TOP_AIR_PT), the head 44 + 40; was 22 and 62
        ok = ok and good
        out.append("%s: title %r pt, %.1f under the head's top, head %.0f tall" % (name, pt, top, h))
    return ok, "; ".join(out) + " (E1.1: 30, 44, at least 84; the drawing's 22 and 62)"


def catalogue_word(key, lang):
    if not _CAT:
        _CAT.update(json.load(open(CATALOGUE, encoding="utf-8"))["strings"])
    d = _CAT
    return ((d.get(key) or {}).get("localizations", {}).get(lang) or {}).get("stringUnit", {}).get("value", key)


def column_word_pt():
    """The catalogue's size of the column word (PhoneType.columnWord, PhoneMetrics.swift)."""
    t = open(os.path.join(ROOT, "Sources", "Features", "PhoneFrame", "PhoneMetrics.swift"), encoding="utf-8").read()
    m = re.search(r"static let columnWord = TextStyleToken\(size: ([\d.]+),", t)
    return float(m.group(1)) if m else None


def language_cases(r):
    """The lead's French drive (20 Nov): the run switches the app's language itself (Settings' language buttons, as the inbox's
    IP-inbox-1.9-head-line-clear), French for the pitch and Snooze over More, German for Snooze's word, then back to "system"."""
    def lang(code, words_now):
        r.ctl.click("iphone-settings.language.%s" % code)
        r.wait(lambda: r.frame_state().get("words") != words_now, True)
    try:
        r.to_inbox()
        lang("fr", r.frame_state().get("words"))
        r.to_inbox()
        s1 = r.frame_state(); f1 = r.settled_frames(s1)
        r.go(lambda: r.ctl.click(ROW0), C["C2"], "C2 in French")
        s2 = r.frame_state(); f2 = r.settled_frames(s2)
        want = catalogue_word("Mailboxes", "fr")
        french = want in s1.get("words", [])
        r.case("IP-duocolumn-1.one-pitch", lambda: (lambda ok, d: (ok and french, "French %s (inbox words %s); %s" % (french, s1.get("words"), d)))(*one_pitch({"C1": f1, "C2": f2})))
        # A2 (the lead, 22 Nov): a failing gap prints the region, the foot's top and the keys' own boxes the row held, for the next run to name it
        # dev-606c181d6: the room's own inputs and More's last reports, so a failing run names where its 14 came from
        more_i = (s2.get("keys") or []).index(MAIL_MORE) if MAIL_MORE in (s2.get("keys") or []) else None
        hist = (s2.get("key_box_history") or [])[more_i] if more_i is not None and more_i < len(s2.get("key_box_history") or []) else None
        # dev-77ab7d081: the stack as laid (`column_stack`, global) and where the layout put its last key (`column_placed`: its bottom line, the
        # height the last key was asked for), so the 4 too many is named: the padding (stack bottom 580) or the last key's height (stack bottom 584)
        a2 = lambda ok: "" if ok else ("; the row: column_inner_y %r h %r, foot_top_y %r, foot_y %r, scale %r, keys %s, key_frames %s; the room %r from %r; "
                                       "More's last reports %r; column_stack %r, column_placed %r; the branch's inputs: %s") % (
            s2.get("column_inner_y"), s2.get("column_inner_h"), s2.get("foot_top_y"), s2.get("foot_y"), s2.get("scale"), s2.get("keys"), s2.get("key_frames"),
            s2.get("column_room"), s2.get("column_room_from"), hist, s2.get("column_stack"), s2.get("column_placed"), s2.get("column_room_why", "not served"))
        r.case("IP-duocolumn-1.word-over-more", lambda: (lambda ok, d: (ok and french, "French %s; %s%s" % (french, d, a2(ok and french))))(*word_over_more(f2)))
        lang("de", s2.get("words"))
        s3 = r.frame_state()
        r.settled_frames(s3); s3 = r.frame_state()
        def snooze_de():
            if MAIL_SNOOZE not in s3.get("keys", []):
                return False, "German: no Snooze key on %r (keys %s)" % (s3.get("surface"), s3.get("keys"))
            i = s3["keys"].index(MAIL_SNOOZE)
            at = lambda xs, d: xs[i] if i < len(xs or []) else d   # a row whose lists are shorter than its keys reads as missing, never a crash
            word, form = at(s3.get("words"), ""), at(s3.get("word_forms"), "")
            w, pt, want_pt = at(s3.get("word_w"), 0), s3.get("word_pt"), column_word_pt()
            de = catalogue_word("Snooze", "de")
            return (word == de and form in ("one", "tight-one") and 0 < w <= 68.5 and pt == want_pt,
                    "German Snooze %r (catalogue %r): drawn %r, %.1f wide in the 68 key, at %r pt (catalogue %r)" % (word, de, form, w, pt, want_pt))
        r.case("IP-duocolumn-1.snooze-de-one-line", snooze_de)
    finally:
        r.ctl.click("iphone-settings.language.system")
        r.to_inbox()


def opened_cases(r, s):
    """The opened Duo (arrangement two-panes, RIG_SPACE=951x669): the panes keep a mail open on the right; the column's set is drawing O1.
    Hide list is drawn only while the panes part has registered its act (the state line's hide_list); without it, the set starts at Done."""
    if s.get("surface") != C["C2"]:
        r.ctl.click(ROW0); r.wait(lambda: r.frame_state()["surface"], C["C2"]); s = r.frame_state()
    d = r.duo()
    want = (O1_KEYS if d.get("hide_list") else O1_KEYS[1:])
    slots = (O1_SLOTS if d.get("hide_list") else O1_SLOTS[1:])
    r.case("IP-duocolumn-1.opened-set", lambda: (d.get("mail_set") == "O1" and s.get("keys") == want and s.get("slots") == slots
                                                 and d.get("pair_cap") == ["mail-move", "mail-move"],
                                                 "set %r; keys %s, slots %s (wanted %s); Hide list's act registered %r" % (d.get("mail_set"), s.get("keys"), s.get("slots"), want, d.get("hide_list"))))
    up = d.get("upright_keys", [])
    r.case("IP-duocolumn-1.upright-row", lambda: (up == [UP, DOWN, MAIL_DONE, MAIL_SNOOZE, MAIL_LABEL, MAIL_MORE],
                                                  "drawing O4's top row read without the column: %s (wanted up, down, Done, Snooze, Label, More)" % up))
    r.case("IP-duocolumn-1.opened-label", lambda: (MAIL_LABEL not in (s.get("keys") or []),
                                                   "the opened column draws no Label key (it stays in More, as on the closed screen): keys %s" % s.get("keys")))
    r.case("IP-duocolumn-1.side-mailboxes", lambda: side_mailboxes_case(r))
    r.case("IP-duocolumn-1.opened-nothing-ticks-at-rest", lambda: nothing_ticks_at_rest(r))   # the stack read of 23 Nov was the opened Duo's
    r.case("IP-duocolumn-1.search-keeps-the-mail", lambda: search_keeps_the_mail(r))
    r.case("IP-duocolumn-1.opened-hide", lambda: (None, "the panes part has no Hide list act yet (DuoPanesHook.hideList is nil): the key is not drawn") if not d.get("hide_list") else
           hide_cycle(r))


def side_mailboxes_case(r):
    """The lead's ruling of 21 Nov (o1): on the two panes Mailboxes takes the side pane (the list's place) and the open mail stays at the
    right; the inbox again gives the list back, the path kept. Driven through the frame's test-copy stand-in for the panes part's hooks."""
    stack = lambda: (r.ctl.rows("iphone-root.stack") or [{}])[0]
    try:
        r.ctl.click(SIDE_STANDIN)
    except Exception as e:      # noqa: BLE001 - a build before the frame's half of o1
        return None, "no stand-in door for the side pane's hooks: %s" % str(e)[:100]
    try:
        before = stack()
        r.ctl.click(SHOW_MAILBOXES); r.clock.sleep(SETTLE_S)
        a = stack()
        r.ctl.click(SHOW_INBOX); r.clock.sleep(SETTLE_S)
        b = stack()
    finally:
        r.ctl.click(SIDE_STANDIN_OFF)
    ok_a = a.get("router") == before.get("router") and a.get("right_surface") == C["C2"] and a.get("left_surface") == "iphone-mailboxes" and a.get("side_asks") == [True]
    ok_b = b.get("router") == before.get("router") and b.get("side_asks") == [True, False] and b.get("left_surface") != "iphone-mailboxes"
    return ok_a and ok_b, ("Show Mailboxes: the path %s then %s, right %r, left %r, asks %s; the inbox again: the path %s, left %r, asks %s (wanted the path "
                           "kept, the mail at the right, Mailboxes at the left, then the list back)" % (before.get("router"), a.get("router"), a.get("right_surface"),
                           a.get("left_surface"), a.get("side_asks"), b.get("router"), b.get("left_surface"), b.get("side_asks")))


EDGE_BACK = "iphone-root.test.search-edge-back"   # the search's in-place edge swipe's act (test copy only)


def right_ground(r, name):
    """The grey level at a point of the right half (0.9 of the screen's width, 0.45 of its height, above the keyboard: the lead's (860, 300) on
    951 x 669), the lightest pixel of a 9-point box there (a mail's text line may cross it). The device's own picture (`simctl io screenshot`,
    RIG_UDID); the stand-in answers its own. None: no picture (not judged)."""
    if hasattr(r.ctl, "ground_level"):
        return r.ctl.ground_level()
    udid = os.environ.get("RIG_UDID")
    if not udid:
        return None
    sys.path.insert(0, os.path.join(ROOT, "checks", "iphone", "lib"))
    import keycircles
    path = keycircles.device_shooter(udid, tempfile.mkdtemp(prefix="duo-ground-"))(name)
    w, h, rows = keycircles.gray_rows(path)
    x, y, k = int(w * 0.9), int(h * 0.45), max(1, w // 951) * 9
    return max(rows[yy][xx] for yy in range(y - k, y + k) for xx in range(x - k, x + k))


def search_keeps_the_mail(r):
    """The lead's walk on the opened Duo (s07, s09): the thread left the router's path at the first preview of a first search and at the very open
    of a second one, the mail still drawn at the right, grey. The walk: open the search; type until the first result (the mail already on the
    right), one `type` verb per letter, half a second apart; two more letters; leave by the search's key; open again; three letters; leave by the
    edge swipe's act (EDGE_BACK). After EACH step: the path ends with the open mail, the stack shows it on top, the panes' right is the path's
    top, and the right half's ground is the one read at rest (light theme; a dark ground cannot show the dim: not judged)."""
    stack = lambda: (r.ctl.rows("iphone-root.stack") or [{}])[0]
    panes = lambda: (r.ctl.rows("iphone-duo.panes") or [{}])[0]
    rest = right_ground(r, "ground-rest")
    bad = []

    def look(step):
        r.clock.sleep(SETTLE_S * 2)
        a, p = stack(), panes()
        path = a.get("router") or []
        top = path[-1] if path else ""
        g = right_ground(r, "ground-" + step) if rest is not None else None
        ok = (top == C["C2"] and str(a.get("shown_top", "")).startswith("iphone-root.page." + C["C2"]) and p.get("right") == top
              and (g is None or abs(g - rest) <= 6))
        if not ok:
            bad.append("%s: path %s, top %r, right %r, ground %r of %r" % (step, path, a.get("shown_top"), p.get("right"), g, rest))

    def letters(word):
        for letter in word:
            r.ctl.type(letter); r.clock.sleep(0.5)

    r.ctl.click(FIND); look("open")
    letters("quo"); look("first-result")
    letters("te"); look("two-more")
    r.ctl.click("iphone-search.key.way-out"); look("left-by-key")
    r.ctl.click(FIND); look("open-again")
    letters("quo"); look("three-letters")
    r.ctl.click(EDGE_BACK); look("left-by-edge")
    note = "" if rest is not None and rest >= 128 else "; the ground not read (%s)" % ("no picture" if rest is None else "a dark ground cannot show the dim")
    return not bad, ("every step kept the mail on the path, on top, at the right, on its own ground" if not bad else "; ".join(bad)) + note


def hide_cycle(r):
    """Hide list hides the list and the key then says Show list; Show list brings it back and the key says Hide list again."""
    state = lambda: (r.ctl.rows("iphone-duo.panes") or [{}])[0].get("list_state")
    word = lambda: dict(zip(r.frame_state().get("keys", []), r.frame_state().get("words", []))).get(MAIL_HIDE)
    # the lead's ruling (21 Nov, duopanes-hide): with the list hidden the mail takes the whole app; shown again, the closed screen's width
    width = lambda: (lambda f: (float(f.get("stack_w") or 0) / float(f.get("scale") or 1), float(f.get("content_w") or 0) / float(f.get("scale") or 1)))(r.frame_state())
    b_state, b_word = state(), word()
    r.ctl.click(MAIL_HIDE)
    h_state = r.wait(state, "hidden"); h_word = r.wait(word, "Show list")
    r.clock.sleep(SETTLE_S)
    h_w, app_w = width()
    r.ctl.click(MAIL_HIDE)
    s_state = r.wait(state, "shown"); s_word = r.wait(word, "Hide list")
    r.clock.sleep(SETTLE_S)
    s_w, _ = width()
    widths = app_w > 0 and h_w >= app_w - 1 and abs(s_w - CLOSED_APP_W) <= 1
    ok = (b_state, b_word, h_state, h_word, s_state, s_word) == ("shown", "Hide list", "hidden", "Show list", "shown", "Hide list") and widths
    return ok, ("list %r with key %r; after a press %r with %r, the mail %.1f of the app's %.1f (wanted all of it); after a second press %r with %r, "
                "the mail %.1f (wanted the closed screen's %.0f)" % (b_state, b_word, h_state, h_word, h_w, app_w, s_state, s_word, s_w, CLOSED_APP_W))


def screen_whole(down, up):
    """The served screen is ONE box, the device's (dev-0fcaafead: y 82 h 835 on a 951 screen, shrinking with the keyboard): at origin 0, the
    same box with the keyboard down and up, the keyboard's own box inside it."""
    box = lambda s: tuple(round(float(s.get(k) or 0), 1) for k in ("screen_x", "screen_y", "screen_w", "screen_h"))
    a, b = box(down), box(up)
    kh = float(up.get("keyboard_h") or 0)
    if kh <= 0:
        return None, "the keyboard is not up on the reply after typing (keyboard_h %r): rerun where the typing raises it" % up.get("keyboard_h")
    kb_end = float(up.get("keyboard_top") or 0) + kh
    ok = a[:2] == (0.0, 0.0) and a == b and a[3] > 0 and kb_end <= a[1] + a[3] + 1
    return ok, "screen [x, y, w, h] keyboard down %s, up %s; the keyboard ends at %.0f; the safe box apart: down %s, up %s" % (
        list(a), list(b), kb_end, [down.get(k) for k in ("safe_y", "safe_h")], [up.get(k) for k in ("safe_y", "safe_h")])


def reply_draws_its_keys(r, s):
    """The lead, 23 Nov (56facdf42, the swipe films: list, mail, back, mail, a cancelled short swipe, the reply): the column drew Cancel and the
    list's Filter, bare, where Send stood, and no tools line, while the frame SERVED the reply's keys. On the reply reached through the list and
    the mail twice, the walk finds every served column key (its id, at its box), no key of the list, and the foot draws its three tools."""
    sc = s.get("scale") or 1
    missing, foreign = [], []
    for k, b in zip(s.get("keys") or [], s.get("key_frames") or []):
        try:
            f = r.ctl.measure(k)["frame"]
            if len(b) == 4 and (abs(float(f["x"]) - b[0]) > 2 or abs(float(f["y"]) - b[1]) > 2):
                missing.append("%s at %s, not at its box %s" % (k, [round(float(f[c]), 1) for c in ("x", "y")], [round(v / sc, 1) for v in b[:2]]))
        except Exception as e:      # noqa: BLE001 - no element carries the id: the key is not drawn
            missing.append("%s: %s" % (k, str(e)[:60]))
    for k in ("iphone-inbox.key.way-out", "iphone-inbox.key.tools.0", "iphone-inbox.key.tools.1"):
        try:
            f = r.ctl.measure(k)["frame"]
            foreign.append("%s at %s" % (k, [round(float(f[c]), 1) for c in ("x", "y", "w", "h")]))
        except Exception:      # noqa: BLE001 - "nothing to measure": the list's key is not drawn, as wanted
            pass
    tools = [b for b in (s.get("foot_tool_frames") or []) if len(b) == 4]
    ok = s.get("surface") == C["C3"] and not missing and not foreign and len(tools) == 3
    return ok, "on %s: served keys not drawn where served %s; the list's keys drawn %s; the foot's tools drawn %d of 3 (%s)" % (
        s.get("surface"), missing or "none", foreign or "none", len(tools), s.get("foot_tools"))


def lower_group_at_rest(r):
    """The lead, 23 Nov (fa130d483, the thread's first split-app picture: Snooze one pitch high, an empty slot above More): once the frame
    says the column rests (`column_settled`), every key of the lower group (after the gap) stands where it stands one second later, within 1."""
    s = r.wait(lambda: r.frame_state().get("column_settled"), True)
    if s is not True:
        st = r.frame_state()
        return False, "the column never said it rests within %.0f s: column_settled %r; the room %r from %r (%s), column_stack %r" % (
            WAIT_S, st.get("column_settled", "not served"), st.get("column_room"), st.get("column_room_from"), st.get("column_room_why"), st.get("column_stack"))
    def lower(st):
        sc = st.get("scale") or 1
        return {k: round(b[1] / sc, 1) for k, sl, b in zip(st.get("keys") or [], st.get("slots") or [], st.get("key_frames") or []) if sl == "bar" and len(b) == 4}
    first = r.frame_state()
    at = lower(first)
    r.clock.sleep(1.0)
    later = r.frame_state()
    after = lower(later)
    moved = {k: (at[k], after.get(k)) for k in at if after.get(k) is None or abs(at[k] - after[k]) > 1}
    return bool(at) and not moved, "the lower group's tops when the column says it rests %s, one second later %s; moved %s; the room %r from %r (%s)" % (
        at, after, moved or "none", first.get("column_room"), first.get("column_room_from"), first.get("column_room_why"))


def worded(s):
    """The column keys that carry a word under them: every drawn key but the field's key (the foot row draws More's) and a cap's cells
    (a cap carries its note, not its keys' words)."""
    caps = s.get("caps") or [""] * len(s.get("keys") or [])
    return [(i, k) for i, (k, sl) in enumerate(zip(s.get("keys") or [], s.get("slots") or [])) if sl != "field-key" and not (i < len(caps) and caps[i])]


def words_kept(states):
    """The lead, dev-f031eb45d (the fixed slots): the closed Duo's inbox drew Mailboxes, Filter and Select with NO word while the set fits (the
    owner's look build). With the keyboard down and the set fitting (`column_fits`), every worded key draws its word: a form and a width."""
    bad = []
    for name, s in states.items():
        if s.get("column_fits") is False or float(s.get("keyboard_h") or 0) > 0:
            continue
        forms, widths = s.get("word_forms") or [], s.get("word_w") or []
        bad += ["%s %s (form %r, %.0f wide)" % (name, k, forms[i] if i < len(forms) else None, widths[i] if i < len(widths) else 0)
                for i, k in worded(s) if not (i < len(forms) and forms[i]) or not (i < len(widths) and widths[i] > 0)]
    return not bad, "keys drawn without their word while the set fits: %s" % (bad or "none")


def key_box_worded(states):
    """The lead's third condition for the fixed slots (dev-f031eb45d: every inbox key 60 high, its word lost): with the keyboard down and the
    set fitting, every worded column key's box is the worded height (the circle, 4 and its word), never the circle's tap height alone."""
    bad = []
    for name, s in states.items():
        if s.get("column_fits") is False or float(s.get("keyboard_h") or 0) > 0:
            continue
        sc = s.get("scale") or 1
        boxes = s.get("key_frames") or []
        bad += ["%s %s h %.1f" % (name, k, boxes[i][3] / sc) for i, k in worded(s) if i < len(boxes) and len(boxes[i]) == 4 and abs(boxes[i][3] / sc - WORDED_H) > 1]
    return not bad, "worded keys whose box is not %.1f high: %s" % (WORDED_H, bad or "none")


def words_form(states):
    """The same fault seen by the frame's own choice: the set fits (`column_fits`) and the keyboard is down, so the frame draws the form WITH
    words (`column_words` True); the form without words is only for a set that does not fit at no gap."""
    got = {n: (s.get("column_words"), s.get("column_fits"), s.get("keyboard_h")) for n, s in states.items()}
    bad = [n for n, (w, f, kb) in got.items() if f is not False and float(kb or 0) == 0 and w is not True]
    return not bad, "the frame's form per screen (column_words, column_fits, keyboard_h): %s; without words while the set fits: %s" % (got, bad or "none")


def walk_at_rest(r):
    """Every drawn key's box by the walk (`measure`, what is on screen) against the frame's layout box (`key_frames`, the key at rest), within 1
    point each, once the column has settled after the fast return. A key left scaled reads 0.9 of its box about its centre."""
    s = r.frame_state()
    r.settled_frames(s)
    s = r.frame_state()
    sc = s.get("scale") or 1
    own = s.get("key_frames") or []
    off, n = [], 0
    for i, k in enumerate(s.get("keys", [])):
        box = own[i] if i < len(own) and len(own[i]) == 4 else None
        try:
            f = r.ctl.measure(k)["frame"]
            m = [float(f["x"]), float(f["y"]), float(f["w"]), float(f["h"])]
        except Exception as e:      # noqa: BLE001  (an id with no drawn frame)
            off.append((k, "no walk box: %s" % str(e)[:80]))
            continue
        if box is None:
            off.append((k, "no layout box"))
            continue
        n += 1
        arr = (s.get("key_arrivals") or [None] * (i + 1))[i] if i < len(s.get("key_arrivals") or []) else "not served"
        # dev-9a7fc0349: three copies of one id, two live: at rest each id has exactly ONE live copy, and no gone copy draws the box the walk finds
        live = [c for c in arr if c[3] == -1] if isinstance(arr, list) else []
        ghost = [c for c in arr if c[3] != -1 and all(abs(a - b) <= 1 for a, b in zip(c[5:9], m)) and any(abs(a - b) > 1 for a, b in zip(c[5:9], box))] if isinstance(arr, list) else []
        if isinstance(arr, list) and arr and (len(live) != 1 or ghost):
            off.append((k, "%d live copies, %d gone copies at the walk's box %s: %s" % (len(live), len(ghost), [round(v / sc, 1) for v in m], arr)))
            continue
        if any(abs(a - b) > 1 for a, b in zip(box, m)):
            # every copy of this key in the tree (dev-37177bd29): [appeared, arrivals run, ms since first evaluated, ms since gone (-1 not gone), words, x, y, w, h]
            off.append((k, "layout %s, walk %s (%s), arrival copies %s" % ([round(v / sc, 1) for v in box], [round(v / sc, 1) for v in m], f.get("source", "no source"), arr)))
    return (not off and n > 0, "after C1 C2 C1 done at once, %d keys on %s; walk boxes off their layout boxes or ids with other than one live copy: %s; the layers' comings and goings: %s" % (
        n, s.get("surface"), off or "none", s.get("layer_events", "not served")))


def driven(r):
    s = r.frame_state()
    if s.get("mode") == "column" and s.get("arrangement") == "two-panes":
        opened_cases(r, s)
        return
    if s.get("mode") != "column" or s.get("edge") != "trailing":
        if s.get("input_edge") == "trailing":   # the input asked for the column and the app drew something else: a defect, not a wrong launch
            r.case("IP-duocolumn-1.reach", lambda: (False, "RIG_BAR_EDGE=trailing given, the app draws mode %r edge %r" % (s.get("mode"), s.get("edge"))))
        for cid in ("reach", "one-column", "same-place", "mail-set", "mail-snooze", "mail-back", "sign-swap", "one-pitch", "word-over-more", "snooze-de-one-line", "words-kept", "words-form-chosen", "key-box-worded", "lower-group-at-rest", "reply-draws-its-keys", "keys-above-keyboard", "reply-tools-bar", "duo-head", "wheel-keys", "wheel-tap", "wheel-slide", "undo-in-place", "undo-guard", "undo-after-guard", "reset-answers"):
            r.case("IP-duocolumn-1." + cid, lambda: (None, "%s (mode %r, edge %r)" % (REMEDY, s.get("mode"), s.get("edge"))))
        return
    def reset_answers():
        t0 = r.clock.now()
        try:
            r.ctl.send("fixture", "reset")
            row = r.frame_state()
        except Exception as e:      # noqa: BLE001 - a frozen app answers nothing
            return False, "fixture reset, then the frame's row: %s" % str(e)[:120]
        dt = r.clock.now() - t0
        return dt <= RESET_ANSWER_S and bool(row), ("fixture reset, then the frame's row, answered in %.2f s (wanted at most %.1f; on 21 Nov 20:20 the "
                                                     "column's layout never settled and the reset never answered)" % (dt, RESET_ANSWER_S))
    r.case("IP-duocolumn-1.reset-answers", reset_answers)
    s = r.frame_state()
    seen, cols = {}, {}
    # C1, then C2 by the first row, then Back
    seen["C1"] = s["surface"] == C["C1"]
    f1 = r.settled_frames(s); cols["C1"] = one_column(f1, s, r.twice); words1 = list(s.get("words", []))
    r.case("IP-duocolumn-1.nothing-ticks-at-rest", lambda: nothing_ticks_at_rest(r))
    seen["C2"] = r.go(lambda: r.ctl.click(ROW0), C["C2"])
    r.case("IP-duocolumn-1.lower-group-at-rest", lambda: lower_group_at_rest(r))
    s2 = r.frame_state(); f2 = r.settled_frames(s2); cols["C2"] = one_column(f2, s2, r.twice)
    r.case("IP-duocolumn-1.words-kept", lambda: words_kept({"C1": s, "C2": s2}))
    r.case("IP-duocolumn-1.words-form-chosen", lambda: words_form({"C1": s, "C2": s2}))
    r.case("IP-duocolumn-1.key-box-worded", lambda: key_box_worded({"C1": s, "C2": s2}))
    t_swap = r.clock.now()
    words2 = list(s2.get("words", []))
    d = r.duo()
    wheel = d.get("wheel_keys", [])
    r.case("IP-duocolumn-1.wheel-keys", lambda: (wheel == [UP, DOWN] and all(k in s2["keys"] for k in wheel), "the open mail's wheel %s; keys drawn %s" % (wheel, s2["keys"])))
    def mail_set():
        words = s2.get("words", [])
        ok = (s2.get("keys") == C2_KEYS and s2.get("slots") == C2_SLOTS and s2.get("field") == "iphone-thread.key.field"
              and words == ["Back", "Mark done", "Previous message", "Next message", "Snooze", "More"]   # the lead, 20 Nov: "Mark done" everywhere
              and d.get("pair_drawn") == [False, False] and d.get("pair_cap") == ["mail-move", "mail-move"] and d.get("pair_note", ["", ""])[0] == "" and re.match(r"^\d+ of \d+$", d.get("pair_note", ["", ""])[-1] or "") is not None)
        return ok, "the open mail's column %s, slots %s, words %s, field %r; the pair draws its words %s, notes %s, caps %s (drawing C2: Back, Done, the pair with \"n of N\" under it once, Snooze, More, the reply field)" % (
            s2.get("keys"), s2.get("slots"), words, s2.get("field"), d.get("pair_drawn"), d.get("pair_note"), d.get("pair_cap"))
    r.case("IP-duocolumn-1.mail-set", mail_set)
    p0 = d.get("position", 0)
    r.ctl.click(DOWN); p1 = r.wait(lambda: r.duo().get("position"), p0 + 1)
    r.ctl.click(UP); p2 = r.wait(lambda: r.duo().get("position"), p0)
    r.case("IP-duocolumn-1.wheel-tap", lambda: (p0 >= 1 and p1 == p0 + 1 and p2 == p0, "position %r, after Next %r, after Previous %r" % (p0, p1, p2)))
    r.ctl.click(SLIDE_DOWN); q1 = r.wait(lambda: r.duo().get("position"), p0 + 2)
    r.ctl.click(SLIDE_UP); q2 = r.wait(lambda: r.duo().get("position"), p0)
    r.case("IP-duocolumn-1.wheel-slide", lambda: (q1 == p0 + 2 and q2 == p0, "a slide of two key heights down: %r to %r; up again: %r (one mail per step)" % (p0, q1, q2)))
    r.ctl.click(HOLD)
    h = r.wait(lambda: r.duo().get("passing"), p0 + 2); dh = r.duo()
    r.clock.sleep(SETTLE_S)
    sliding = r.frame_state()
    emblem_row = r.duo()   # the card's emblem as drawn, read with the card up (served `card_emblem`)
    r.ctl.click(LIFT)
    l1 = r.wait(lambda: r.duo().get("position"), p0 + 2); dl = r.duo()
    r.clock.sleep(SETTLE_S)
    rested = r.frame_state()
    r.case("IP-duocolumn-1.wheel-card-beside", lambda: card_beside_the_wheel(sliding, rested))
    r.case("IP-duocolumn-1.wheel-card-emblem", lambda: card_emblem(emblem_row, sliding))
    r.case("IP-duocolumn-1.wheel-card", lambda: (h == p0 + 2 and dh.get("position") == p0 and bool(dh.get("card_sender")) and l1 == p0 + 2 and dl.get("passing") == 0,
                                                 "sliding: the card names row %r (%r) while the open mail stays %r; lifted: open %r, card %r" % (h, dh.get("card_sender"), dh.get("position"), l1, dl.get("passing"))))
    r.ctl.click(SLIDE_UP); r.wait(lambda: r.duo().get("position"), p0)
    r.ctl.click(MAIL_SNOOZE)
    sz = r.wait(lambda: (r.ctl.rows("iphone-thread.open") or [{}])[0].get("sheet"), "snooze")
    r.case("IP-duocolumn-1.mail-snooze", lambda: (sz == "snooze", "the column's Snooze opens the open mail's snooze sheet: sheet %r" % sz))
    back = r.go(lambda: r.ctl.click(MAIL_BACK), C["C1"])
    r.case("IP-duocolumn-1.mail-back", lambda: (back, "the column's Back leaves the open mail for the inbox: %r" % back))
    s1b = r.frame_state(); f1b = r.settled_frames(s1b)
    def same_place():
        by_slot = lambda fr: {f["slot"]: f["y"] for f in fr.values()}
        a, b, c = by_slot(f1), by_slot(f2), by_slot(f1b)
        shared = sorted(set(a) & set(b) - {"tools"})
        moved = [(sl, round(a[sl]), round(b[sl])) for sl in shared if abs(a[sl] - b[sl]) > 1]
        back_moved = [k for k in f1 if k not in f1b or abs(f1[k]["y"] - f1b[k]["y"]) > 1]
        ids = s1b.get("keys") or []
        w = s1b.get("key_box_writes") or []
        why = {k: {"before": [round(f1[k]["x"], 1), round(f1[k]["y"], 1)], "after": ([round(f1b[k]["x"], 1), round(f1b[k]["y"], 1)] if k in f1b else None),
                   "writes": w[ids.index(k)] if k in ids and ids.index(k) < len(w) else None,
                   "history": (s1b.get("key_box_history") or [])[ids.index(k)] if k in ids and ids.index(k) < len(s1b.get("key_box_history") or []) else None,
                   "rests": (s1b.get("key_box_rests") or [])[ids.index(k)] if k in ids and ids.index(k) < len(s1b.get("key_box_rests") or []) else None}
               for k in back_moved}
        return back and shared and not moved and not back_moved, "slots on both %s; moved between C1 and C2 %s; C1 keys not back in place %s%s" % (
            shared, moved, back_moved, ("; per key (x, y before and after, the frame's reports): %s" % why) if why else "")
    r.case("IP-duocolumn-1.same-place", same_place)
    r.case("IP-duocolumn-1.sign-swap", lambda: (words1 != words2 and len(words2) > 0,
                                                "the column's words change in place, C1 %s to C2 %s (the swap's length is IP-duocolumn-src.sign-swap)" % (words1, words2)))
    # a fast C1, C2, C1 (the lead, 22 Nov: a leave reversed mid-way could bring a key back at its leaving scale, 0.9): Back pressed at once, never
    # waiting for the push; once settled, the walk's box (`measure`) of every drawn key equals the frame's layout box at rest, all four numbers
    r.ctl.click(ROW0)
    fast = r.go(lambda: r.ctl.click(MAIL_BACK), C["C1"], "fast back")
    r.case("IP-duocolumn-1.fast-return-at-rest", lambda: walk_at_rest(r) if fast else (None, "the fast Back did not reach the inbox: %s" % r.misses[-1:]))
    if not fast and r.return_after_miss:
        # a missed fast Back (device f9acff308 run 1: "nothing to click at iphone-thread.key.back") leaves the app on the open mail: back to the
        # inbox by the settled way (the screen's own way out, waiting for the inbox's set) before the search, so reach and one-column judge C4
        # and C5 from the inbox, as written; the miss stays in r.misses and in the case above
        r.to_inbox()
    # C4 and C5 from the inbox
    seen["C4"] = r.go(lambda: r.ctl.click(FIND), C["C4"], "C4")
    if seen["C4"]:
        s4 = r.frame_state(); cols["C4"] = one_column(r.settled_frames(s4), s4, r.twice)
        r.case("IP-duocolumn-1.search-save-whole", lambda: search_save_whole(r))
        r.case("IP-duocolumn-1.field-inside-its-bar", lambda: field_inside_its_bar(r))
    r.to_inbox()   # the search leaves by its own Cancel (the system's back does not close it)
    seen["C5"] = r.go(lambda: r.ctl.click(BOXES), C["C5"], "C5")
    if seen["C5"]:
        s5 = r.frame_state(); cols["C5"] = one_column(r.settled_frames(s5), s5, r.twice)
        r.case("IP-duocolumn-1.duo-head", lambda: duo_head({"C1": s, "C5": r.frame_state()}))
    r.to_inbox()
    # C3: the reply, Send, the key that takes it back
    r.go(lambda: r.ctl.click(ROW0), C["C2"], "C2 again")
    seen["C3"] = r.go(lambda: r.ctl.click(REPLY), C["C3"], "C3")
    r.handed_to(C["C3"])   # the reply's own keys drawn before they are read (the mail's stay until the card hands over)
    s3 = r.frame_state(); cols["C3"] = one_column(r.settled_frames(s3), s3, r.twice)
    r.case("IP-duocolumn-1.reply-draws-its-keys", lambda: reply_draws_its_keys(r, r.frame_state()))
    r.ctl.type("Thanks, confirmed.")
    sk = r.frame_state()
    r.case("IP-duocolumn-1.screen-whole", lambda: screen_whole(s3, sk))
    r.case("IP-duocolumn-1.keys-above-keyboard", lambda: keys_above_keyboard(sk))
    # the lead, 23 Nov: the driver's reads between Send and the press took 0.5 s for a guard of 0.3, so the case could never be judged. The
    # app's own test door presses Send, then the act key half the guard later in ITS clock (test copy only); the reads come after it
    try:
        door = r.ctl.click(SEND_THEN_PRESS)
    except Exception as e:      # noqa: BLE001 - a build without the door
        door = {"ok": False, "error": str(e)[:80]}
    g = r.wait(lambda: (lambda d: d.get("ignored", 0) >= 1 or d.get("undone", 0) >= 1)(r.duo()), True)
    g = r.duo()
    after = r.frame_state().get("test_press_after_ms", "not served")
    guard_ms = g.get("guard_ms", 300)
    late = isinstance(after, (int, float)) and after >= guard_ms
    if not (isinstance(door, dict) and door.get("ok") is not False):
        r.case("IP-duocolumn-1.undo-guard", lambda: (None, "the test door %s did not answer: %r" % (SEND_THEN_PRESS, door)))
    elif late:
        # the press came after the guard's window (the machine's load on the app's main turn): the guard was not exercised, and the press
        # undid the send, so the two cases after it would read an undone send; all three say why instead of a FAIL that judges nothing
        why = "the door's press came %.0f ms after Send by the app's clock, past the %s ms guard (load): the guard was not exercised and the press undid the send" % (after, guard_ms)
        for cid in ("undo-guard", "undo-in-place", "undo-after-guard"):
            r.case("IP-duocolumn-1." + cid, lambda: (None, why))
    else:
        r.case("IP-duocolumn-1.undo-guard", lambda: (isinstance(after, (int, float)) and 0 <= after < guard_ms and g.get("undo_live") is True
                                                       and g.get("ignored", 0) >= 1 and g.get("undone", 0) == 0,
            "a press %s ms after Send by the app's clock (guard %s ms): still in flight %r, ignored %r, undone %r" % (after, guard_ms, g.get("undo_live"), g.get("ignored"), g.get("undone"))))
    sent = r.frame_state()
    r.case("IP-duocolumn-1.send-key-kept", lambda: kept_send_case(sk, sent))
    if not late:   # a late press undid the send: these two read nothing (named not judged above)
        u = r.wait(lambda: r.duo().get("act_word"), "Undo")
        du = r.duo()
        win = undo_seconds()
        r.case("IP-duocolumn-1.undo-in-place", lambda: (u == "Undo" and du.get("undo_live") is True and abs(du.get("undo_window_s", 0) - win) < 0.01
                                                         and 0.5 < du.get("act_ring", -1) <= 1 and du.get("act_id", "").endswith(".key.act"),
                                                         "after Send the act key reads %r (%s), ring %r, window %r s (wanted %d)" % (u, du.get("act_id"), du.get("act_ring"), du.get("undo_window_s"), win)))
        act = du.get("act_id", "")
        # THE GUARD BY THE APP'S CLOCK (the device run on 75f72d98e, load 207: "in flight True, undone 0"): the guard counts from the app's Send
        # (DuoUndoKey.guarded), which a loaded main thread runs late after the driver's `sent_at`; the press waits until the app serves the
        # guard over (`undo_guarded` False), never a time of the driver's own
        open_ = r.wait(lambda: r.duo().get("undo_guarded"), False)
        d0 = r.duo()
        r.ctl.click(act)
        gone = r.wait(lambda: r.duo().get("undo_live"), False)
        d1 = r.duo()
        r.case("IP-duocolumn-1.undo-after-guard", lambda: (open_ is False and gone is False and d1.get("undone", 0) == 1,
                                                            "a press after the guard (served undo_guarded %r before it): in flight %r, undone %r, ignored %r then %r" % (
                                                                open_, gone, d1.get("undone"), d0.get("ignored"), d1.get("ignored"))))
    language_cases(r)
    tools_case(r)
    reply_while_counting(r)
    r.case("IP-duocolumn-1.reach", lambda: (all(seen.get(k) for k in C), "C1 to C5 reached in the column: %s%s" % (seen, ("; missed: " + " | ".join(r.misses)) if r.misses else "")))
    r.case("IP-duocolumn-1.ids-once", lambda: (not r.twice_all, "a column key's id drawn by another view too: %s; per id (the frame's box, measure's box, the frame's reports [reports, removals, held any, held here], the last report's arrangement): %s" % (sorted(r.twice_all), r.twice_detail) if r.twice_all
                                               else "every column key's id is drawn once (the frame's own box and `measure` agree)"))
    # a bar edge given with no system column is a test input only (PhoneFrame.reserved: "a test copy's input no device has"): the system
    # reports its bar edge only with its own column, so the column's axis is not judged there (the lead's local18 duocolumn-syscol form)
    st = r.frame_state()
    if st.get("input_edge") and not float(st.get("system_column") or 0):
        r.case("IP-duocolumn-1.one-column", lambda: (None, "a bar edge with no system column (input_edge %r, system_column 0) is no device's state" % st.get("input_edge")))
        return
    r.case("IP-duocolumn-1.one-column", lambda: (all(v[0] for v in cols.values()) and len(cols) == 5,
                                                 "; ".join("%s %s" % (k, v[1]) for k, v in sorted(cols.items())) + ("; screens not reached: %s" % sorted(set(C) - set(cols)) if len(cols) < 5 else "")))


def source_cases(r, folder, frame_root=ROOT, catalogue=None):
    text = {f: open(os.path.join(folder, f), encoding="utf-8").read() for f in sorted(os.listdir(folder)) if f.endswith(".swift")}
    allt = "\n".join(text.values())
    code = "\n".join(l for l in allt.splitlines() if not l.strip().startswith("///") and not l.strip().startswith("//"))
    r.case("IP-duocolumn-src.guard", lambda: ("static let undoGuardMs = 300" in text.get("DuoColumnMetrics.swift", "") and "DuoUndoKey.guarded(" not in "" and
                                              "if Self.guarded(c, at: now) { ignored += 1; return false }" in text.get("DuoUndoKey.swift", ""), "M2: presses in the first 300 ms are ignored"))
    r.case("IP-duocolumn-src.column-only", lambda: ("guard DuoColumnMode.column else { return set }" in text.get("DuoColumnKeys.swift", ""), "the phone's foot keeps its keys; only the column changes"))
    r.case("IP-duocolumn-src.undo-place", lambda: ("PhoneKey(id: PhoneKeySet.id(surface, .act), slot: .act," in text.get("DuoUndoKey.swift", ""), "the Undo key has the act's id and slot: Send's place"))
    lits = re.findall(r"\b(466|678|951|669)\b", code)
    r.case("IP-duocolumn-src.no-duo-size", lambda: (not lits, "Duo sizes typed in the folder: %s" % (lits or "none")))
    hand = re.findall(r"Color\((red|\.sRGB|white|hue)|#[0-9A-Fa-f]{6}\b|UIColor\(", code)
    r.case("IP-duocolumn-src.no-hand-colour", lambda: (not hand, "colours typed by hand: %s" % (hand or "none")))
    r.case("IP-duocolumn-src.one-stack", lambda: ("NavigationStack(" not in allt, "no NavigationStack( in the folder"))
    import json
    cat = json.load(open(catalogue or CATALOGUE, encoding="utf-8"))["strings"]
    words = sorted(set(re.findall(r'word: "([^"]+)"', code)))
    missing = [w for w in words if len((cat.get(w) or {}).get("localizations", {})) < 14]
    r.case("IP-duocolumn-src.words", lambda: (bool(words) and not missing, "key words %s; not in the catalogue in 14 languages: %s" % (words, missing or "none")))
    src = {}
    for k, rel in FRAME_FILES.items():
        try:
            src[k] = open(os.path.join(frame_root, rel), encoding="utf-8").read()
        except OSError:
            src[k] = None
    b = src["bars"] or ""
    r.case("IP-duocolumn-src.sign-swap", lambda: ("static var swap: Animation { .smooth(duration: Double(WhooshConstants.MOTION_MAX_MS) / 1000) }" in b
                                                  and ".contentTransition(.symbolEffect(.replace))" in b and "PhoneFrameMotion.swap, value: key.symbol" in b,
                                                  "A1: the key keeps its place and swaps its sign within MOTION_MAX_MS (PhoneFrameBars.swift)"))
    def merged():
        lacks = []
        for k, lines in MERGED_LINES.items():
            if src[k] is None:
                lacks.append("%s: no such file" % FRAME_FILES[k]); continue
            lacks += ["%s lacks `%s`" % (FRAME_FILES[k], l) for l in lines if l not in src[k]]
        return not lacks, "; ".join(lacks) or "the merged frame applies the parts' adjusters, carries the ring, the wheel and the card; the registry lists this part's feature"
    r.case("IP-duocolumn-src.frame-hook", merged)
    fd = src.get("find") or ""
    r.case("IP-duocolumn-src.touch-bottom-served", lambda: (TOUCH_SERVED in (src.get("feature") or ""),
                                                            "E1.2: the frame's row serves foot_touch_bottom from the bar host's own bottom (PhoneFrameFeature.swift): %s"
                                                            % ("served" if TOUCH_SERVED in (src.get("feature") or "") else "missing")))
    bd, fr = code_of(src.get("band") or ""), src.get("frame") or ""
    band_needs = {"a clear band laid to the screen's bottom": "Color.clear.frame(height: 0).frame(maxWidth: .infinity)" in bd and ".ignoresSafeArea(.container, edges: .bottom)" in bd,
                  "it takes every tap in it": ".contentShape(Rectangle())" in bd and ".onTapGesture(coordinateSpace: .global)" in bd and "allowsHitTesting(false)" not in bd,
                  "the field's own tap": "PhoneFindTaps.field &+= 1; find.focused.wrappedValue = true" in bd,
                  "the keys' own acts": "key.press()" in bd and "field.action()" in bd,
                  "at rest only": "s.keyboardHeight == 0 && !keys.findRaised && !focused" in bd,
                  "no timer": not re.search(r"Timer|DispatchQueue|asyncAfter|TimelineView", bd),
                  # RULING E1.6 (the lead, round 2): the frame's body gains no read: the band asks whether it stands in its OWN body
                  "the stand read in the band's body only": "PhoneFootBand.stands(" not in code_of(fr)
                      and "if Self.stands(keys) {" in bd[bd.find("var body: some View {"):bd.find("static func stands(")],
                  "one overlay line outside the bar": fr.count(BAND_LINE) == 1 and fr.find(BAND_LINE) > fr.find(".transaction(value: footShown) { $0.animation = nil }") > 0}
    r.case("IP-duocolumn-src.foot-band", lambda: (all(band_needs.values()), "E1.5, the band under the bar's box (PhoneFootBand.swift, PhoneFrame.swift): missing %s"
                                                 % (sorted(k for k, v in band_needs.items() if not v) or "none")))
    # UNIT E2 (the lead's order, 26 Nov; s292 on 322a472c2, the opened Duo: the list half's y 637, 2 under the foot's box, did nothing, the
    # stack half's opened the search): the frame's one band lies across both halves; a tap over the list pane's bar gives THAT foot's controls
    # from its own key set and its own boxes, at its own rest; the stack's half keeps E1's path; the upright split's list part takes its own
    # band by the band's one call; the taps, what the last gave and its half served beside foot_touch_bottom
    pn, ft = src.get("pane") or "", src.get("feature") or ""
    lh = bd[bd.find("static func inListHalf("):bd.find("static func paneGive(")] if "static func inListHalf(" in bd else ""
    pg = bd[bd.find("static func paneGive("):] if "static func paneGive(" in bd else ""
    half_needs = {"the list half's tap gives the list pane's own foot, at its rest":
                      'if !pane, inListHalf(p) { half = "list"; given = PhoneFrameKeys.keys(for: listSurface).map { stands($0) ? paneGive($0, at: p) : "" } ?? ""; return }' in bd,
                  "the list half read from the list pane's served bar, two panes only": "PhonePaneFootBox.box" in lh and "PhoneArrangementRule.twoPanes" in lh
                      and "p.x >= box.minX && p.x < box.maxX" in lh,
                  "the pane's controls by their drawn boxes, keys first": "key.press(); return key.id" in pg and "find.focused.wrappedValue = true" in pg
                      and "PhonePaneFootBox.box.contains(p) { field.action(); return field.id }" in pg and pg.find("key.press()") < pg.find("field.action()"),
                  "the stack's half as E1": 'half = pane ? "list" : "stack"' in bd and "given = key.id; key.press()" in bd,
                  "the pane foot names its surface": "PhoneFootBand.listSurface = now" in pn,
                  "the upright list part's own band": "if PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.uprightSplit { PhoneFootBand(keys: keys, pane: true) }" in pn,
                  "only the frame foot's band serves foot_touch_bottom": "action: { if !pane { Self.laidBottom = $0 } }" in bd,
                  "served": all('row["%s"]' % k in ft for k in ("foot_band_taps", "foot_band_given", "foot_band_half")),
                  "the frame's placing line as E1": fr.count(BAND_LINE) == 1}
    r.case("IP-duocolumn-src.pane-band", lambda: (all(half_needs.values()), "E2, each half's band gives its own foot (PhoneFootBand.swift, PhonePaneFoot.swift): missing %s"
                                                 % (sorted(k for k, v in half_needs.items() if not v) or "none")))
    r.case("IP-duocolumn-src.field-leaves-its-focus", lambda: (FIELD_LEAVES in fd and '        .onDisappear { PhoneFrameState.shared.clearFindField(if: served); PhoneFindDrawn.count -= 1 }   // no field drawn, no field served\n' in fd,
                                                               "N4.4: the search's field that leaves with its flag down clears its focus record (PhoneFootFind.swift): %s"
                                                               % ("held" if FIELD_LEAVES in fd else "missing")))
    mk, dd = text.get("DuoMailKeys.swift", ""), text.get("DuoDoors.swift", "")
    copied = re.findall(r"ThreadPhoneState\.shared\.(?:close|step|snooze)\(", mk + text.get("DuoWheel.swift", ""))
    r.case("IP-duocolumn-src.mail-doors", lambda: ("ThreadPhoneFeature.clickTargets()[id]?(m)" in dd and "DuoDoors.open(DuoDoors.back" in mk and "DuoDoors.more(DuoDoors.snooze" in mk
                                                   and "DuoDoors.open(by < 0 ? DuoDoors.previous : DuoDoors.next" in text.get("DuoWheel.swift", "") and not copied,
                                                   "the C2 set runs the open mail's own doors (back, previous, next, the More list's snooze); acts copied: %s" % (copied or "none")))
    r.case("IP-duocolumn-src.opened-set", lambda: ("opened: DuoColumnMode.twoPanes" in text.get("DuoColumnKeys.swift", "")
                                                   and "PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes" in text.get("DuoColumnMetrics.swift", "")
                                                   and "} else if DuoPanesHook.hideList != nil {" in mk and "DuoDoors.more(DuoDoors.label" in mk and "if label {" in mk,
                                                   "the opened Duo's set (O1) is chosen by the frame's arrangement word, never a size; Hide list only with the panes' act; Label is the open mail's"))
    upr = mk[mk.find("static func upright("):mk.find("/// Which set is drawn")]
    r.case("IP-duocolumn-src.upright-same-keys", lambda: ("set(from: own, m, opened: true, label: true).keys" in upr and "PhoneKey(" not in upr,
                                                          "the upright top row is O1's own keys (same ids and acts), reordered; no key is written a second time"))
    wh = text.get("DuoWheel.swift", "")
    r.case("IP-duocolumn-src.pair-note", lambda: (wh.count("wordDrawn: false") == 2 and 'word: "Next message", wordDrawn: false, note: place, cap: Self.cap' in wh
                                                  and wh.count("cap: Self.cap") == 2,
                                                  "the pair is one cap; its words are read out only; \"n of N\" is the last key's note (PhoneKey.cap 6e7040258, .note f8ac488f8)"))
    w = text.get("DuoWheel.swift", "")
    slide = w[w.find("    func slide("):w.find("    private func lift(")]
    r.case("IP-duocolumn-src.lift-opens", lambda: (bool(slide) and ".step(" not in slide and ".open(" not in slide and "ThreadPhoneState.shared.open(row: p, in: m)" in w,
                                                   "the slide moves the card only; the lift opens the mail"))


class StandIn:
    """The app as this check reads it: five screens in the column, keys with places, the reply's send window, the wheel. A mutant breaks one
    behaviour."""
    def __init__(self, mut=None, clock=None):
        self.mut, self.clock = mut, clock
        self.opened = bool(mut) and mut.startswith("o1")
        self.surface, self.pos, self.text = C["C1"], 1, ""
        self.sent_at, self.ignored, self.undone = None, 0, 0
        self.back_shift = 0
        self.passing = 0
        self.sheet = ""
        self.list_state = "shown"
        self.lang = "system"
        self.dictating = False

    def has(self, m):
        return self.mut == m

    KEYS = {"iphone-inbox": [("way-out", "Mailboxes"), ("tools", "Filter"), ("tools", "Select"), ("field-key", "Compose")],
            "iphone-thread": [("way-out", "Back"), ("act", "Mark done"), ("tools", "Previous message"), ("tools", "Next message"), ("bar", "Snooze"), ("field-key", "More")],
            "iphone-reply": [("way-out", "Cancel"), ("act", "Send"), ("tools", "Write a draft")],
            "iphone-search": [("way-out", "Cancel"), ("tools", "Filter")],
            "iphone-mailboxes": [("way-out", "Back"), ("tools", "Edit"), ("field-key", "Settings")]}
    Y = {"way-out": 60, "act": 130, "tools": 200, "bar": 400, "field-key": 600}

    def live(self):
        return self.sent_at is not None and self.clock.now() - self.sent_at < (5 if self.has("window-short") else 10)

    def keys(self):
        if self.surface == C["C2"] and self.has("mail-inbox-keys"):
            ks = list(self.KEYS[C["C1"]])
            return ["iphone-inbox.key.way-out", "iphone-inbox.key.tools.0", "iphone-inbox.key.tools.1", "iphone-inbox.key.field-key"], ks
        ks = list(self.KEYS[self.surface])
        if self.surface == C["C4"] and self.text and not self.has("search-save-overflows"):
            ks.append(("tools", "Save"))   # a result stands: Save joins the column (lane/search c34ab2592)
        if self.surface == C["C2"] and self.has("no-wheel"):
            ks = [k for k in ks if k[0] != "tools"]
        if self.surface == C["C2"] and self.opened and not self.has("o1-closed-set"):
            ks = [("way-out", "Show list" if self.list_state == "hidden" and not self.has("o1-word-stays") else "Hide list"), ("act", "Mark done"), ("tools", "Previous message"), ("tools", "Next message")] + ([("bar", "Label")] if self.has("o1-label-drawn") else []) + [("bar", "Snooze"), ("field-key", "More")]
        if self.surface == C["C2"]:
            ids = {"Back": MAIL_BACK, "Mark done": MAIL_DONE, "Previous message": UP, "Snooze": MAIL_SNOOZE, "More": MAIL_MORE, "Label": MAIL_LABEL, "Hide list": MAIL_HIDE, "Show list": MAIL_HIDE}
            return [ids.get(w, DOWN) for _, w in ks], [(sl, self.word(w)) for sl, w in ks]
        ids, n = [], {}
        for slot, w in ks:
            if slot == "tools":
                ids.append("%s.key.tools.%d" % (self.surface, n.setdefault("t", 0))); n["t"] += 1
            else:
                ids.append("%s.key.%s" % (self.surface, slot))
        if self.live() and not self.has("send-stays"):
            ks = [(sl, "Undo" if sl == "act" else w) for sl, w in ks]
        return ids, [(sl, self.word(w)) for sl, w in ks]

    TOOLS = ["iphone-reply.key.foot-tool.0", "iphone-reply.key.foot-tool.1", "iphone-reply.key.foot-tool.2"]

    def word(self, w):
        """The key's word in the stand-in's language: the catalogue's, as the app's Words does."""
        return w if self.lang == "system" else catalogue_word(w, self.lang)

    def rows(self, ax):
        ids, ks = self.keys()
        if ax == "iphone-search.state":      # N4.1's reason, as the search serves it (empty while the keyboard is up)
            up = self.surface == C["C4"] and self.search_focused()
            ids = self.keys()[0] if self.surface == C["C4"] else []
            return [{"text": self.text, "keyboard": up, "keyboard_down_by": "" if up else getattr(self, "down_by", ""),
                     # UNIT K1.5: the facts the search's row serves (SearchPhoneRows.swift), as this stand-in's search holds them
                     "can_save": bool(self.text), "state": "results" if self.text else "idle", "meaning": "missing", "set_keys": ids,
                     "keys_last_hand": "watch", "keys_builds": 11, "keys_owed": False, "count": 1 if self.text else 0,
                     "text_unseen": False, "typed_changes": len(self.text), "searches_run": len(self.text)}]   # K2.1
        if ax == "iphone-reply.state":
            return [{"ai_phase": getattr(self, "ai", "idle"), "ai_text": "", "text": "", "dictating": bool(getattr(self, "dictating", False)), "focused": ""}]
        if ax == "iphone-frame.state":
            if getattr(self, "seen_surface", None) != self.surface:   # a move: the column slides for the push's time after it
                self.seen_surface, self.moved_at = self.surface, self.clock.now()
            boxes = [self.own_box(i, ids, ks) for i in range(len(ids))]
            send_box = boxes[ids.index(SEND)] if SEND in ids and len(boxes) > ids.index(SEND) else []
            kept = ([send_box[0], 420.0, send_box[2], send_box[3]] if self.has("kept-under-the-keyboard") else
                    [867.0, 239.66, 68.0, 68.66] if self.has("kept-outside-the-window") else send_box) if getattr(self, "sent_at", None) and send_box else []
            kb_up = (self.surface == C["C3"] and bool(self.text)) or (self.surface == C["C4"] and (bool(self.text) or self.search_focused()) and not getattr(self, "down_by", ""))
            rest_on_search = self.surface == C["C4"] and not kb_up      # N4.1: the field at rest across the foot, inside its bar
            safe = self.has("screen-safe-box")
            return [{"key_frames": boxes, "kept_send_key": kept, "kept_send_key_from": "pressed" if kept else "", "screen_x": 0.0, "screen_y": 82.0 if safe else 0.0,
                     "screen_w": 951.0 if self.opened else 466.0,
                     "screen_h": (669.0 if self.opened else 678.0) - (82.0 + (300.0 if kb_up else 34.0) if safe else 0.0), "pressed_seen": 1, "pressed_drawings": [send_box],
                     "surface": self.surface, "mode": "foot" if self.has("no-column") else "column", "edge": "" if self.has("no-column") else "trailing",
                     "keys": ids, "slots": [k[0] for k in ks], "words": [k[1] for k in ks],
                     "word_forms": ["" if self.has("words-dropped-fitting") and self.surface == C["C1"] else ("tight-two" if self.has("de-snooze-two-lines") else "tight-one") if self.lang == "de" and i == MAIL_SNOOZE else "one" for i in ids],
                     "word_w": [0.0 if self.has("words-dropped-fitting") and self.surface == C["C1"] else 68.0 if self.lang == "de" and i == MAIL_SNOOZE else 50.0 for i in ids],
                     "column_words": not (self.has("form-without-words") and self.surface == C["C1"]),
                     "word_pt": 9.45 if self.has("de-snooze-scaled") and self.lang == "de" else 10.5,
                     # one live copy per key at its box (the app's trace); the broken copy: a second live copy at 0.9 after the fast return
                     "key_arrivals": [[[1, 0, 1000.0, -1, 1] + list(b)] + ([[1, 1, 500.0, -1, 1, b[0] + b[2] * 0.05, b[1] + b[3] * 0.05, b[2] * 0.9, b[3] * 0.9]]
                                      if self.has("two-live-copies") and getattr(self, "fast_back", False) and self.surface == C["C1"] and j == 1 else [])
                                      for j, b in enumerate(boxes)],
                     "column_room_from": ("bare" if self.has("room-bare-with-keyboard") else "keyboard") if kb_up else "bare",
                     "find_field_y": (320.0 if self.has("foot-two-states") and getattr(self, "came_back", False) else 312.0) if kb_up else
                                     ((582.0 if self.has("rest-eight-high") else 586.0 if self.has("rest-two-states") and getattr(self, "down_by", "") == "result" else 594.0)
                                      if rest_on_search else 0.0),
                     "screen_bottom": 669.0 if self.opened else 678.0,
                     "foot_touch_bottom": 374.0 if kb_up else 644.0 if self.has("touch-box-as-today") else 648.0 if self.has("touch-box-to-the-field") else
                                          (669.0 if self.opened else 678.0),   # E1.4: at rest the screen's bottom   # the screen's own bottom edge (PhoneFrameFeature.swift `screen_bottom`)
                     "foot_x": 14.0, "foot_w": 362.0, "ground_x": 0.0, "ground_w": 466.0 if self.has("ground-under-the-column") else 384.0,
                     "ground_y": (260.0 if self.has("ground-under-the-column") else 304.0) if kb_up else 590.0, "ground_h": 96.0 if kb_up else 88.0,
                     "timeline_ticks_1s": 30 if self.has("ticks-at-rest") or self.has("o1-ticks-at-rest") else 0,
                     **self.card(ids, boxes),
                     "foot_state": "raised" if kb_up else "rest", "foot_carrier": "keyboard" if kb_up else "none", "find_field_h": 54.0 if kb_up or rest_on_search else 0.0,
                     "foot_y": (590.0 if self.has("bar-left-at-the-foot") and getattr(self, "came_back", False) else 304.0) if kb_up else
                               582.0 if self.has("rest-eight-high") and rest_on_search else 590.0,
                     "foot_h": 70.0 if kb_up else 62.0 if self.has("rest-eight-high") and rest_on_search else 54.0,
                     "find_focus": self.search_focused(),
                     "keyboard_top": 400.0 if kb_up else 0.0, "keyboard_h": (669.0 if self.opened else 678.0) - 400.0 if kb_up else 0.0,   # to the screen's bottom
                     "column_overflow": [ids[-1]] if self.has("overflow-drawn") and self.surface == C["C3"] else [],
                     "head_y": 100.0, "head_title_y": 102.0 if self.has("head-phone-size") else 144.0, "head_h": 84.0,
                     "head_pt": 34.0 if self.has("head-phone-size") else 30.0,
                     "foot_tools": self.TOOLS if self.surface == C["C3"] and self.foot_keys_of() == C["C3"] else [],
                     "foot_tool_frames": ([[20.0, (650.0 if self.has("tools-on-the-keyboard") or not self.text else 387.0) - (49 if i == 0 else 44), 100.0 if i == 0 else 44.0,
                                            49.0 if i == 0 else 44.0] for i in range(3)] if self.surface == C["C3"] else []),
                     "top_surface": self.surface + (".dictating" if self.dictating else ""),
                     "foot_keys_of": self.foot_keys_of(), "foot_handed": self.foot_keys_of() == self.surface,
                     "test_press_after_ms": getattr(self, "press_after", -1.0),
                     "column_settled": self.clock is None or self.clock.now() - getattr(self, "moved_at", -1e9) >= PUSH_S - 0.1,
                     "column_fits": not (self.has("overflow-drawn") and self.surface == C["C3"]), "content_x": 0, "content_w": 867 if self.opened else 400,
                     "scale": 0.8627 if getattr(self, "scaled", False) else 1, "origin_y": 62.0 if getattr(self, "scaled", False) else 0.0,
                     "space_h": 669.0 if self.opened else 678.0,
                     "stack_w": (867.0 if getattr(self, "list_state", "shown") == "hidden" and not self.has("o1-hidden-list-keeps-the-half") else 382.0) if self.opened else 400.0,
                     "input_edge": "trailing", "system_column": 84.0, "arrangement": "two-panes" if self.opened else "stack", "field": "iphone-thread.key.field" if self.surface == C["C2"] else "%s.key.field" % self.surface}]
        if ax == "iphone-root.stack":
            path = list(getattr(self, "path", ["iphone-inbox", C["C2"]]))
            side = "iphone-mailboxes" if getattr(self, "side_shows", False) else "iphone-inbox"
            if self.has("o1-search-drops-the-mail") and getattr(self, "dropped", False):
                path = ["iphone-inbox"]       # the router left on the inbox, the mail still drawn at the right
            return [{"router": path, "right_surface": path[-1] if path else "iphone-mailboxes", "left_surface": side if self.opened else "",
                     "shown_top": "iphone-root.page.%s#2" % path[-1] if path else "",
                     "side_asks": list(getattr(self, "side_asks", []))}]
        if ax == "iphone-duo.panes":
            return [{"list_state": self.list_state, "right": C["C2"] if self.opened and self.surface == C["C2"] else ""}]
        if ax == "iphone-thread.open":
            return [{"sheet": self.sheet}] if self.surface == C["C2"] else []
        if ax == DUO:
            act = [i for i, k in zip(ids, ks) if k[0] == "act"]
            live = self.live()
            word = [k[1] for k in ks if k[0] == "act"]
            ring = -1 if not live or self.has("ring-static") else max(0, 1 - (self.clock.now() - self.sent_at) / 10)
            return [{"surface": self.surface, "column": True, "act_id": act[0] if act else "", "act_word": word[0] if word else "",
                     "act_ring": ring, "undo_live": live, "undo_window_s": (5 if self.has("window-short") else 10) if live else 0,
                     "guard_ms": 300, "ignored": self.ignored, "undone": self.undone, "position": self.pos if self.surface == C["C2"] else 0,
                     "card_emblem": self.emblem(ids, ks),
                     "undo_guarded": bool(live) and not self.has("guard-served-early") and self.clock.now() - self.sent_at < 0.3,
                     "wheel_keys": [i for i in ids if ".wheel." in i],
                     "pair_drawn": [self.has("pair-words-drawn")] * 2 if self.surface == C["C2"] else [],
                     "pair_note": ["", "" if self.has("no-place-note") else "%d of 23" % self.pos] if self.surface == C["C2"] else [],
                     "upright_keys": ([UP, DOWN, MAIL_DONE, MAIL_LABEL, MAIL_SNOOZE, MAIL_MORE] if self.has("o1-upright-order") else [UP, DOWN, MAIL_DONE, MAIL_SNOOZE, MAIL_LABEL, MAIL_MORE]) if self.surface == C["C2"] and self.opened else [],
                     "mail_set": ("O1" if self.opened and not self.has("o1-closed-set") else "C2") if self.surface == C["C2"] else "", "hide_list": self.opened and not self.has("o1-closed-set"),
                     "pair_cap": ["mail-move", "" if self.has("pair-two-caps") else "mail-move"] if self.surface == C["C2"] else [], "passing": 0 if self.has("no-card") else self.passing,
                     "card_sender": "Sender %d" % self.passing if self.passing and not self.has("no-card") else ""}]
        raise KeyError(ax)

    def emblem(self, ids, ks):
        """M8's emblem in the card (the card's left padding 14, centred on its height), global, scale 1; empty with no card."""
        card = self.card(ids, [self.own_box(i, ids, ks) for i in range(len(ids))])["column_card"]
        if not card[3]:
            return []
        side = 24.0 if self.has("emblem-list-size") else 44.0
        y = card[1] + 12 if self.has("emblem-at-the-top") else card[1] + (card[3] - side) / 2
        return [card[0] + 14, y, side, side]

    def card(self, ids, boxes):
        """The wheel card as the frame's layout places it (PhoneColumnCardLayout, scale 1): its top at the wheel pair's centre less half its height,
        from the keys' region's top, clamped inside the region; drawn only while the thumb slides on the open mail; with the place's terms.
        A MODEL of the app's layout: it proves the case reads a wrong place red, never that the app draws the card there."""
        inner_y, inner_h, h = 0.0, 590.0, 84.0   # the card's drawn height on the device (card_height 84.3, bcdec6d3b)
        if not (getattr(self, "passing", 0) and self.surface == C["C2"]):
            return {"column_card": [0.0, 0.0, 0.0, 0.0], "column_inner_y": inner_y, "column_inner_h": inner_h}
        pair = [b for k, b in zip(ids, boxes) if k in (UP, DOWN)]
        lo, hi = (min(b[1] for b in pair), max(b[1] + b[3] for b in pair)) if len(pair) == 2 else (0.0, 0.0)
        room = h if self.has("card-inner-box-wrong") else inner_h
        c = (lo + hi) / 2 - inner_y
        top = min(max(c - h / 2, 0), max(room - h, 0))
        y = 60.0 if self.has("card-at-the-top") else inner_y + (0.0 if self.has("card-place-ignored") else top)
        return {"column_card": [280.0, y, 262.0, h], "column_inner_y": inner_y, "column_inner_h": inner_h, "card_centre_wanted": c, "card_room": room,
                "card_keys": [lo, hi], "card_height": h, "card_top_placed": top}

    def own_box(self, i, ids, ks):
        """The frame's own box of key i (`key_frames`); mid-push (the first read after a move) 10 lower: the column still slides."""
        f = self.place(i, ids, ks)
        sliding = self.clock is not None and self.clock.now() - getattr(self, "moved_at", -1e9) < PUSH_S - 0.1
        if (self.has("box-at-the-arrival") or self.has("scaled-after-the-rest")) and i == 1:   # the arrival's first frame, 0.9 about its centre, held at rest (local58)
            return [f["x"] + f["w"] * 0.05, f["y"] + f["h"] * 0.05 + (10 if sliding else 0), f["w"] * 0.9, f["h"] * 0.9]
        # the broken copy of the thread's first picture (fa130d483): the bar's key one pitch high for a while after the column says it rests
        late = (self.has("snooze-rests-late") and self.surface == C["C2"] and ks[i][0] == "bar" and self.clock is not None
                and self.clock.now() - getattr(self, "moved_at", -1e9) < PUSH_S + 0.5)
        return [f["x"], f["y"] + (10 if sliding else 0) - (78.67 if late else 0), f["w"], f["h"]]

    def measure(self, ax):
        if self.has("list-key-on-the-reply") and self.surface == C["C3"] and ax == "iphone-inbox.key.tools.0":
            return {"frame": {"x": 420, "y": 130, "w": 56, "h": 60}}     # the list's Filter drawn where Send stands
        ids, ks = self.keys()
        i = ids.index(ax)
        f = self.place(i, ids, ks)
        if self.has("id-drawn-twice") and self.surface == C["C3"] and ks[i][0] == "tools":
            f = dict(f, x=344)               # the reply's own tool row under the frame's key ids (the 20:38 run)
        if self.has("leave-reversed-at-0.9") and getattr(self, "fast_back", False) and self.surface == C["C1"] and i == 1:
            f = dict(f, x=f["x"] + f["w"] * 0.05, y=f["y"] + f["h"] * 0.05, w=f["w"] * 0.9, h=f["h"] * 0.9)   # the leaving copy, at rest
        return {"frame": f}

    def place(self, i, ids, ks):
        slot = ks[i][0]
        if slot in TOP_SLOTS:   # the top group from the top at one pitch (70), the bottom group from its last key, 10 above More's circle (600)
            y = self.Y["way-out"] + 70 * sum(1 for k in ks[:i] if k[0] in TOP_SLOTS)
            if self.has("pitch-unequal") and self.lang == "fr" and self.surface == C["C1"] and i > 0:
                y += 12 if i == 1 else 0
        elif slot == "bar":
            y = self.Y["field-key"] - 10 - WORDED_H - 70 * sum(1 for k in ks[i + 1:] if k[0] == "bar") - (6 if self.has("snooze-high") else 0)
        else:
            y = self.Y[slot] + 70 * sum(1 for k in ks[:i] if k[0] == slot)
        if self.has("key-moves") and self.surface == C["C2"] and slot == "way-out":
            y += 20
        if self.has("back-moves") and self.surface == C["C1"]:
            y += self.back_shift
        if self.has("key-under-keyboard") and self.surface == C["C3"] and self.text and slot == "tools":
            y += 300
        x = 420 + (30 if self.has("key-off-axis") and i == 1 else 0)
        # a worded column key is its circle, 4 and its word (68.7 on the drawing); the field's key (the foot row's) and a key drawn
        # without its word (the broken copy) are the circle's tap height
        h = 60 if slot == "field-key" or (self.has("keys-without-word-box") and self.surface == C["C1"]) else WORDED_H
        return {"x": x, "y": y, "w": 56, "h": h}

    def foot_keys_of(self):
        """The screen whose keys the frame draws: the reply's only once its card handed over (a push's time after Reply; the broken copies:
        two seconds late, or never)."""
        if self.surface != C["C3"] or self.clock is None:
            return self.surface
        late = 2.0 if self.has("hand-over-late") else 1e9 if self.has("hand-over-never") or (self.has("no-hand-over-while-counting") and self.live()) else 0.3
        return C["C3"] if self.clock.now() - getattr(self, "reply_at", 0) >= late else C["C2"]

    def ground_level(self):
        """The right half's grey level: the page's white, or the depth's dim (230) over a mail drawn off the path (the broken copy)."""
        return 230 if self.has("o1-search-drops-the-mail") and getattr(self, "dropped", False) else 255

    def search_focused(self):
        """The closed Duo's search field holds the keyboard (served `find_focus`): a push's time after the search opened; `focus-late` (a
        loaded main thread) 3 s; the broken copy focus-never: never. Coming back from a result it holds it at once."""
        if self.surface != C["C4"] or self.clock is None:
            return False
        if getattr(self, "down_by", ""):
            return False      # N4.1: down by a result or a Return until the field's door
        if getattr(self, "came_back", False):
            return True
        wait = 1e9 if self.has("focus-never") else 3.0 if self.has("focus-late") else 0.2
        return self.clock.now() - getattr(self, "search_at", -1e9) >= wait

    def type(self, t):
        if self.surface == C["C4"] and not self.opened and not self.search_focused():
            return   # as the app: a letter typed before the search's field holds the keyboard falls into the shared buffer the opening empties
        self.text += t
        if getattr(self, "searching", False):
            self.letters = getattr(self, "letters", []) + [t]
            self.dropped = getattr(self, "dropped", False) or len(self.letters) >= 3   # the first result, the mail on the right, previewed

    def send(self, verb, *a):
        if verb == "fixture" and a == ("reset",):
            if self.has("layout-never-settles"):
                self.clock.sleep(30.0)
            return {}
        if verb == "stack" and a == ("system-back",):
            if self.surface == C["C4"]:
                return {}            # as the app: the system's back does not close the search in place (it is the inbox, searching)
            self.surface = C["C1"]
            self.back_shift = 15
            return {}
        raise KeyError(verb)

    def click(self, ax):
        s = self.surface
        if ax == SIDE_STANDIN:
            self.side_asks, self.side_shows, self.side_in = [], False, True
            return {"ok": True}
        if ax == SIDE_STANDIN_OFF:
            self.side_in = False
            return {"ok": True}
        if ax in (SHOW_MAILBOXES, SHOW_INBOX):
            path = list(getattr(self, "path", ["iphone-inbox", C["C2"]]))
            if ax == SHOW_MAILBOXES:
                took = self.opened and getattr(self, "side_in", False)
                if took:
                    self.side_asks.append(True); self.side_shows = True
                if not took or self.has("o1-side-path-emptied"):
                    path = []
            else:
                if self.opened and getattr(self, "side_shows", False):
                    if not self.has("o1-side-list-kept"):
                        self.side_asks.append(False); self.side_shows = False
                    if "iphone-inbox" not in path:
                        path = ["iphone-inbox"]
                else:
                    path = ["iphone-inbox"]
            self.path = path
            return {"ok": True}
        if self.opened and s == C["C2"] and ax == FIND:          # two panes: the search opens in the list's half, the mail kept at the right
            self.searching, self.letters = True, []; return {"ok": True}
        if self.opened and ax in ("iphone-search.key.way-out", EDGE_BACK) and getattr(self, "searching", False):
            self.searching = False; return {"ok": True}
        if ax in self.TOOLS and s == C["C3"]:   # each tool changes what is drawn: the stand-in's own sign of it
            if ax == self.TOOLS[0]:   # Write a draft: the reply's AI phase only, the frame's row unchanged
                if not self.has("draft-tool-dead"):
                    self.ai = "asking"
            elif not (self.has("tool-dead") and ax == self.TOOLS[2]):
                self.dictating = True
            return {"ok": True}
        if ax == REPLY and s == C["C2"]:
            self.dictating = False
            self.ai = "idle"
        if ax.startswith("iphone-settings.language."):
            if not self.has("language-stays"):
                self.lang = ax.rsplit(".", 1)[-1]
            return {"ok": True}
        ids, _ = self.keys()
        if ax.startswith("iphone-") and ".key." in ax and ax not in ids and not ax.startswith("iphone-duo.") and ax != SEND and not ax.endswith(".key.field"):
            raise LookupError("nothing to click at %s" % ax)
        if ax == "iphone-search.key.way-out" and s == C["C4"] and not self.has("search-cancel-dead"):
            self.text = ""   # the search's close empties its field
            self.surface = C["C1"]; return {"ok": True}
        if ax == "iphone-reply.key.way-out" and s == C["C3"]:   # the reply's Cancel: back to the open mail
            self.surface = C["C2"]; return {"ok": True}
        if ax == "iphone-mailboxes.key.way-out" and s == C["C5"]:
            self.surface = C["C1"]; return {"ok": True}
        if ax == ROW0 and s == C["C1"]:
            self.surface, self.pos = C["C2"], 1
            self.row_at = self.clock.now() if self.clock is not None else 0
        elif ax == FIND and s == C["C1"]:
            self.surface, self.down_by = C["C4"], ""
            self.search_at, self.text, self.came_back = (self.clock.now() if self.clock is not None else 0), "", False
        elif ax == BOXES and s == C["C1"]:
            self.surface = C["C5"]
        elif ax == REPLY and s == C["C2"]:
            self.surface = C["C3"]
            self.reply_at = self.clock.now() if self.clock is not None else 0
        elif ax == SEND and s == C["C3"] and not self.live():
            self.sent_at = self.clock.now()
            self.surface = C["C2"]   # the send closes the reply: the open mail is on top again
        elif ax == SEND_THEN_PRESS and s == C["C3"] and not self.live():
            # Send, then the press 150 ms later in the app's clock: inside the guard. `send-late` (a loaded main thread, the device run on
            # 75f72d98e, load 207): the app runs the door 0.35 s after the driver sent it, so the app's Send is later than the driver's clock
            self.sent_at = self.clock.now() + (0.35 if self.has("send-late") or self.has("guard-served-early") else 0.0)
            self.press_after = 150.0
            if self.has("no-guard"):
                self.undone += 1; self.sent_at = None
            else:
                self.ignored += 1
        elif ax.endswith(".key.act") and self.live():
            if self.clock.now() - self.sent_at < 0.3 and not self.has("no-guard"):
                self.ignored += 1
            elif not self.has("undo-dead"):
                self.undone += 1; self.sent_at = None
        elif ax == MAIL_HIDE and s == C["C2"] and self.opened and not self.has("o1-hide-dead"):
            self.list_state = "shown" if self.list_state == "hidden" else "hidden"
        elif ax == MAIL_LABEL and s == C["C2"]:
            self.sheet = "label"
        elif ax == MAIL_SNOOZE and s == C["C2"] and not self.has("snooze-dead"):
            self.sheet = "snooze"
        elif ax == MAIL_BACK and s == C["C2"] and getattr(self, "from_search", False):
            self.surface, self.from_search, self.came_back = C["C4"], False, True
        elif ax == "iphone-search.results.0" and s == C["C4"]:
            self.surface, self.from_search = C["C2"], True
            if not self.has("keyboard-back-after-result"):
                self.down_by = "result"      # rule N4.1: a result opened puts the keyboard down until the field's door
        elif ax == "iphone-search.key.field" and s == C["C4"]:
            self.down_by = ""                # the field's door: the keyboard up
        elif ax == "iphone-search.field.submit" and s == C["C4"]:
            self.down_by = "return"          # a Return: the keyboard down
        elif (ax == MAIL_BACK and s == C["C2"] and self.has("fast-back-refused") and not getattr(self, "refused", False)
              and self.clock is not None and self.clock.now() - getattr(self, "row_at", -1e9) < PUSH_S):
            self.refused = True   # the device's run 1: a Back pressed at once after the row finds no door yet, once
            raise LookupError("nothing to click at %s" % ax)
        elif ax == MAIL_BACK and s == C["C2"] and not self.has("back-dead"):
            self.surface, self.sheet, self.back_shift = C["C1"], "", 15
            self.fast_back = self.clock is not None and self.clock.now() - getattr(self, "row_at", -1e9) < PUSH_S
        elif ax == DOWN and s == C["C2"] and not self.has("wheel-dead"):
            self.pos += 1
        elif ax == UP and s == C["C2"]:
            self.pos -= 1
        elif ax == HOLD and s == C["C2"]:
            self.passing = self.pos + 2
            if self.has("card-opens-early"):
                self.pos += 2
        elif ax == LIFT and self.passing:
            self.pos, self.passing = self.passing, 0
        elif ax in (SLIDE_DOWN, SLIDE_UP) and s == C["C2"]:
            self.pos += (1 if self.has("wheel-half") else 2) * (1 if ax == SLIDE_DOWN else -1)
        return {"ok": True}


HAND_S = 5.0          # the reply's card handing the foot's keys over (the reply's builder: about a push's time; 5 s with the machine's load)
SETTLE_S = 0.6         # past the frame's spring (MOTION_MAX_MS) before a width is read
CLOSED_APP_W = 382.0   # the closed screen's app width (PhoneMetrics.duoClosedApp), the mail's half on the opened Duo with the list shown
RESET_ANSWER_S = 2.0
SIDE_STANDIN, SIDE_STANDIN_OFF = "iphone-root.test.side-standin", "iphone-root.test.side-standin-off"   # the frame's test-copy doors (o1)
SHOW_MAILBOXES, SHOW_INBOX = "iphone-root.test.show-mailboxes", "iphone-root.test.show-inbox"   # the lead's finish line (21 Nov): a reset on the closed Duo's space answers, the frame's row read, within 2 s


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def now(self):
        self.t += 0.01
        return self.t

    def sleep(self, s):
        self.t += s


def stand_in_mutants():
    names = []
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        m = re.match(r"# MUT (\S+)\s+\| (\S+)", line)
        if m and not m.group(1).startswith("src-"):
            names.append((m.group(1), m.group(2)))
    return names


def code_of(text):
    """The text without its comment lines' trailing words (a `//` and what follows on a line)."""
    return "\n".join(l.split("//")[0] for l in text.splitlines())


def merged_copy(dest):
    """Selftest only: the four files as the merge leaves them. Copied from this tree; when they lack this part's lines (this part's own branch
    holds the frame unpatched), the two patches are applied to the copy with `patch`. Returns the error words, or ''."""
    for rel in FRAME_FILES.values():
        os.makedirs(os.path.dirname(os.path.join(dest, rel)), exist_ok=True)
        if os.path.exists(os.path.join(ROOT, rel)):   # E1.5: a file this tree does not hold yet (the band, red first) is not copied
            shutil.copy(os.path.join(ROOT, rel), os.path.join(dest, rel))
    if "adjusters.reduce" in open(os.path.join(dest, FRAME_FILES["keys"]), encoding="utf-8").read():
        return ""
    import subprocess
    for pf in PATCHES:
        res = subprocess.run(["patch", "-p1", "-s", "-d", dest, "-i", pf], capture_output=True, text=True)
        if res.returncode != 0:
            return "patch %s: exit %d %s" % (os.path.basename(pf), res.returncode, (res.stdout + res.stderr).strip()[:200])
    return ""


def merged_catalogue(dest):
    """Selftest only: the app's catalogue with this part's additions merged in, as the lead merges them (the round reads the app's own)."""
    with open(CATALOGUE, encoding="utf-8") as f:
        d = json.load(f)
    add = json.load(open(os.path.join(ROOT, "_captures", "duocolumn", "catalogue-additions.json"), encoding="utf-8"))
    for key, e in (add.items() if isinstance(add, dict) else []):
        d["strings"][key] = {"localizations": {code: {"stringUnit": {"state": "translated", "value": v}} for code, v in e["values"].items()}}
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


def selftest():
    rows, bad = [], []
    ck = FakeClock()
    r = Run(StandIn(None, ck), ck); driven(r)
    ro = Run(StandIn("o1", FakeClock()), FakeClock()); driven(ro); r.cases += ro.cases   # the opened Duo, clean
    tmp = tempfile.mkdtemp(prefix="duocolumn-")
    try:
        base = os.path.join(tmp, "merged"); err = merged_copy(base)
        if err:
            rows.append("the merged copy could not be made: " + err); bad.append("merged-copy")
        cat = os.path.join(tmp, "catalogue.json"); merged_catalogue(cat)
        r2 = Run(None, ck); source_cases(r2, FOLDER, base, cat)
        for cid, v, d in r.cases + r2.cases:
            rows.append("clean  %-38s %s" % (cid, v))
            if v != "PASS":
                bad.append(cid); rows.append("       " + d)
        # a LATE send (the door run 0.35 s after the driver sent it: a loaded main thread, 75f72d98e): the undo cases are judged green, the press
        # waiting on the served guard (the case as written before read "in flight True, undone 0" here)
        ck = FakeClock(); rs = Run(StandIn("send-late", ck), ck); driven(rs)
        slow = [v for c, v, _ in rs.cases if c in ("IP-duocolumn-1.undo-guard", "IP-duocolumn-1.undo-after-guard", "IP-duocolumn-1.reply-tools-bar")]
        rows.append("late   %-38s %s" % ("undo-guard, undo-after-guard, reply-tools-bar (send-late)", slow))
        if slow != ["PASS", "PASS", "PASS"]:
            bad.append("send-late")
        # a LATE focus (the search's field takes the keyboard 3 s after it opens: device 4bb27f9d3): the two search cases are judged green, the
        # first letter waiting on the served focus (the case as written before read the search's empty state here, two keys)
        ck = FakeClock(); rf = Run(StandIn("focus-late", ck), ck); driven(rf)
        slowf = [v for c, v, _ in rf.cases if c in ("IP-duocolumn-1.search-save-whole", "IP-duocolumn-1.field-inside-its-bar")]
        rows.append("late   %-38s %s" % ("search-save-whole, field-inside-its-bar (focus-late)", slowf))
        if slowf != ["PASS", "PASS"]:
            bad.append("focus-late")
        # UNIT TR2b (TR2 group A): the scaled stand-in (466x678 at 0.8627): field-inside-its-bar is NOT JUDGED with the space's figures, never PASS;
        # at scale 1 a wrong place stays FAIL (rest-eight-high, the field 8 above its place)
        ck = FakeClock(); sti = StandIn(None, ck); sti.scaled = True; rsc = Run(sti, ck); driven(rsc)
        sv = [(v, d) for c, v, d in rsc.cases if c == "IP-duocolumn-1.field-inside-its-bar"]
        nj = len(sv) == 1 and sv[0][0] == "NOT JUDGED" and "the scaled space cannot show it" in sv[0][1] and "scale 0.8627" in sv[0][1]
        rows.append("| scaled-space (0.8627) | IP-duocolumn-1.field-inside-its-bar | %s |" % ("NOT JUDGED with the space's figures" if nj else "NOT AS WANTED %s" % sv))
        if not nj:
            bad.append("scaled-space-field")
        ck = FakeClock(); sw = StandIn("rest-eight-high", ck); rw = Run(sw, ck); driven(rw)
        wv = [v for c, v, _ in rw.cases if c == "IP-duocolumn-1.field-inside-its-bar"]
        rows.append("| scale 1, rest-eight-high | IP-duocolumn-1.field-inside-its-bar | %s |" % ("FAIL at scale 1" if wv == ["FAIL"] else "NOT RED %s" % wv))
        if wv != ["FAIL"]:
            bad.append("scale-one-wrong-place-field")
        # a REFUSED fast Back (device f9acff308 run 1, the door not yet built at the click): fast-return-at-rest is not judged with the miss and
        # every other case stays green (the run goes back to the inbox before the search); the broken copy with that return left out turns
        # reach and one-column red (the device's run 1: C4 missed from the open mail)
        ck = FakeClock(); rb = Run(StandIn("fast-back-refused", ck), ck); driven(rb)
        fast_v = [v for c, v, _ in rb.cases if c == "IP-duocolumn-1.fast-return-at-rest"]
        others = [(c, v) for c, v, _ in rb.cases if c != "IP-duocolumn-1.fast-return-at-rest" and v != "PASS"]
        rows.append("miss   %-38s %s; other cases not green %s" % ("fast-return-at-rest (fast-back-refused)", fast_v, others))
        if fast_v != ["NOT JUDGED"] or others:
            bad.append("fast-back-refused")
        ck = FakeClock(); rk = Run(StandIn("fast-back-refused", ck), ck); rk.return_after_miss = False; driven(rk)
        red_k = [c for c, v, _ in rk.cases if c in ("IP-duocolumn-1.reach", "IP-duocolumn-1.one-column") and v == "FAIL"]
        rows.append("| fast-back-refused, return left out | reach, one-column | %s |" % (("RED on " + ", ".join(red_k)) if red_k else "NOT RED"))
        if sorted(red_k) != ["IP-duocolumn-1.one-column", "IP-duocolumn-1.reach"]:
            bad.append("fast-back-refused-no-return")
        # a LATE hand-over (two seconds, inside HAND_S): the tools case waits and is judged green, never not judged (the reply's builder, 23 Nov)
        ck = FakeClock(); rl = Run(StandIn("hand-over-late", ck), ck); driven(rl)
        late = [v for c, v, _ in rl.cases if c == "IP-duocolumn-1.reply-tools-bar"]
        rows.append("late   %-38s %s" % ("IP-duocolumn-1.reply-tools-bar", late))
        if late != ["PASS"]:
            bad.append("hand-over-late")
        seen_red = []
        for name, cid in stand_in_mutants():
            ck = FakeClock(); rm = Run(StandIn(name, ck), ck); driven(rm)
            red = [c for c, v, _ in rm.cases if c == cid and v == "FAIL"]
            rows.append("| %s | %s | %s |" % (name, cid, "RED on this case" if red else "NOT RED"))
            (seen_red if red else bad).append(name)
        for name, (f, old, new) in SRC_MUTANTS.items():
            cid = [c for n, c in [(m.group(1), m.group(2)) for m in re.finditer(r"# MUT (\S+)\s+\| (\S+)", open(os.path.abspath(__file__)).read())] if n == name][0]
            d = os.path.join(tmp, name); shutil.copytree(FOLDER, d)
            mroot = os.path.join(tmp, name + "-merged"); shutil.copytree(base, mroot)
            target = os.path.join(mroot, FRAME_FILES[f[1:]]) if f.startswith("@") else os.path.join(d, f)
            t = open(target, encoding="utf-8").read()
            if old not in t:
                rows.append("| %s | %s | ANCHOR MISSING |" % (name, cid)); bad.append(name); continue
            open(target, "w", encoding="utf-8").write(t.replace(old, new, 1))
            rm = Run(None, ck); source_cases(rm, d, mroot, cat)
            red = [c for c, v, _ in rm.cases if c == cid and v == "FAIL"]
            rows.append("| %s | %s | %s |" % (name, cid, "RED on this case" if red else "NOT RED"))
            (seen_red if red else bad).append(name)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    n_clean = len(r.cases) + len(r2.cases)
    print("\n".join(rows))
    print("clean: %d cases, %d not green; %d mutants, %d not seen red %s" % (n_clean, len([b for b in bad if b.startswith("IP-")]),
                                                                            len(stand_in_mutants()) + len(SRC_MUTANTS), len([b for b in bad if not b.startswith("IP-")]), bad))
    total = n_clean + len(stand_in_mutants()) + len(SRC_MUTANTS)
    print("%d checks, %d failed, 0 not judged" % (total, len(bad)))
    return 0 if not bad else 1


def pair_differences(closed, opened):
    """THE CLOSED SCREEN IN THE OPENED HALF (the owner, 21 Nov 10:5x; the lead's pairs hinge-x4 to x6): the same open mail's
    `iphone-frame.state` row read on the closed Duo and on the opened Duo. Measured from the stack's top trailing corner (the column stands
    past it on both), in app points: the column's drawn keys (Back on the closed screen is Hide list's slot on the opened one) and the centres
    of those drawn IN THE COLUMN on both rows (a box of the same id elsewhere is another drawing's: hinge-x6's closed Back read a phone foot
    bar's [10, 576]; More is drawn by the foot row), the stack's width and the foot field's top. Every difference over 0.5 is returned; none:
    the placement holds. `pair_notes` names what was not compared."""
    return _pair(closed, opened)[0]


def pair_notes(closed, opened):
    return _pair(closed, opened)[1]


def _pair(closed, opened):
    def norm(row):
        sc = float(row.get("scale") or 1)
        ax, ay = float(row.get("stack_x", 0)) + float(row.get("stack_w", 0)), float(row.get("stack_y", 0))
        keys = [k.replace(".key.hide-list", ".key.back") for k in row.get("keys") or []]
        centres = {k: ((b[0] + b[2] / 2 - ax) / sc, (b[1] + b[3] / 2 - ay) / sc) for k, b in zip(keys, row.get("key_frames") or [])
                   if len(b) == 4 and b[0] >= ax - 0.5}
        return keys, centres, (float(row.get("foot_top_y", 0)) - ay) / sc, (float(row.get("ground_y", 0)) - ay) / sc
    ck, cc, cf, cg = norm(closed)
    ok_, oc, of, og = norm(opened)
    out, notes = [], []
    if ck != ok_:
        out.append("the column's keys differ: closed %s, opened %s" % (ck, ok_))
    for k in ck:
        if k in cc and k in oc:
            if abs(cc[k][0] - oc[k][0]) > 0.5 or abs(cc[k][1] - oc[k][1]) > 0.5:
                out.append("%s at (%.1f, %.1f) closed, (%.1f, %.1f) opened" % (k, cc[k][0], cc[k][1], oc[k][0], oc[k][1]))
        else:
            notes.append("%s not measured in the column on %s" % (k, " and ".join(n for n, c in (("the closed row", cc), ("the opened row", oc)) if k not in c)))
    if len([k for k in ck if k in cc and k in oc]) < 3:
        out.append("fewer than three keys measured in the column on both rows: nothing to compare")
    cw, ow = float(closed.get("stack_w", 0)) / float(closed.get("scale") or 1), float(opened.get("stack_w", 0)) / float(opened.get("scale") or 1)
    if abs(cw - ow) > 0.5:
        out.append("the stack's width %.1f closed, %.1f opened (a line wraps at another word)" % (cw, ow))
    if abs(cf - of) > 0.5:
        out.append("the foot field's top %.1f closed, %.1f opened" % (cf, of))
    if abs(cg - og) > 0.5:   # the ground is the page's own colour: a note, the pictures judge it (framelook FL117 its source)
        notes.append("the foot ground's top %.1f closed, %.1f opened" % (cg, og))
    return out, notes


def pair_selftest():
    """The pair seen red on the lead's hinge-x4 and x5 readings, green on hinge-x6's two rows (their column keys and foot as served)."""
    keys = ["iphone-thread.key.back", "iphone-thread.key.way-out", "iphone-thread.key.wheel.up", "iphone-thread.key.wheel.down",
            "iphone-thread.key.snooze", "iphone-thread.key.field-key"]
    boxes = [[382, 161, 68, 68.67], [382, 239.67, 68, 68.67], [390, 322.33, 52, 44], [390, 366.33, 52, 44], [382, 511.33, 68, 68.67], [382, 594, 68, 60]]
    # hinge-x6, h2 (closed) and h1 (opened) as served: the closed Back read another drawing's box, the opened More none
    closed = {"scale": 1, "stack_x": 0, "stack_y": 0, "stack_w": 382, "keys": keys, "foot_top_y": 594, "ground_y": 588,
              "key_frames": [[10, 576, 56, 60]] + boxes[1:]}
    opened = {"scale": 1, "stack_x": 485, "stack_y": 0, "stack_w": 382, "keys": [keys[0].replace(".key.back", ".key.hide-list")] + keys[1:],
              "foot_top_y": 594, "ground_y": 579, "key_frames": [[b[0] + 485, b[1], b[2], b[3]] for b in boxes[:5]] + [[]]}
    rows = [("hinge-x6's two rows pass (the placement the pictures show)", pair_differences(closed, opened) == [])]
    label = dict(opened, keys=opened["keys"][:4] + ["iphone-thread.key.label"] + opened["keys"][4:],
                 key_frames=[[867, y, 68, 68.67] for y in (161, 235.67, 309.33)] + [[875, 347.33, 52, 44], [867, 419.33, 68, 68.67], [867, 494, 68, 68.67], []])
    rows.append(("hinge-x4: a Label key drawn opened, the keys between squeezed: red", pair_differences(closed, label) != []))
    snooze = dict(opened, key_frames=[[b[0] + 485, b[1] - (10 if i == 4 else 0), b[2], b[3]] for i, b in enumerate(boxes[:5])] + [[]])
    rows.append(("hinge-x5: Snooze 10 higher opened: red", pair_differences(closed, snooze) != []))
    rows.append(("the stack's half 9.5 wider opened (391.5, the build before 79b14befc): red",
                 pair_differences(closed, dict(opened, stack_x=475.5, stack_w=391.5)) != []))
    return rows


def main():
    if "--selftest" in sys.argv:
        bad = [w for w, ok in pair_selftest() if not ok]
        for w in bad:
            print("FAIL pair: " + w)
        return selftest() or (1 if bad else 0)
    if "--pair" in sys.argv:   # --pair <closed row .json> <opened row .json>: the same open mail's iphone-frame.state row on each screen
        i = sys.argv.index("--pair")
        rows = [json.load(open(p_)) for p_ in sys.argv[i + 1:i + 3]]
        rows = [r_[0] if isinstance(r_, list) else r_ for r_ in rows]
        diffs = pair_differences(rows[0], rows[1])
        print("PASS IP-duocolumn-pair.closed-in-the-half" if not diffs else "FAIL IP-duocolumn-pair.closed-in-the-half: " + "; ".join(diffs))
        for n in pair_notes(rows[0], rows[1]):
            print("   note: " + n)
        return 0 if not diffs else 1
    from lib.ctl import Ctl
    ctl = Ctl(); ctl.connect()
    r = Run(ctl, Clock())
    try:
        driven(r)
    except Exception as e:      # noqa: BLE001  a run that stops is a judged FAIL that names where, and the other cases still run
        try:
            st = r.frame_state(); where = "on %s, column %s" % (st.get("surface"), st.get("keys"))
        except Exception:           # noqa: BLE001
            where = "the app's state unreadable"
        # local64: an IndexError with no place: the check's own line that raised it rides with the verdict
        at = "; ".join("%s:%d %s" % (os.path.basename(f.filename), f.lineno, f.name) for f in traceback.extract_tb(e.__traceback__)[-3:])
        r.case("IP-duocolumn-1.run-whole", lambda: (False, "the driven run stopped: %s: %s; %s; raised at %s" % (type(e).__name__, str(e)[:200], where, at)))
    source_cases(r, FOLDER)
    for cid, v, d in r.cases:
        print("%-10s %-38s %s" % (v, cid, d))
    failed = sum(1 for _, v, _ in r.cases if v == "FAIL"); nj = sum(1 for _, v, _ in r.cases if v == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(r.cases), failed, nj))
    return 0 if not failed and not nj else 1


if __name__ == "__main__":
    sys.exit(main())
