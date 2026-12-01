#!/usr/bin/env python3
"""The iPhone's quick start (IP-quickstart-1 to 3, docs/TEST-PLAN.md; todo visual-quickstart, docs/lanes/iphone-plan.json; owner, 19 Nov 2026).

Drives the RUNNING iPhone app over the control socket (journeys/lib/ctl.py) and reads the quick start's own rows (WelcomePhoneRows.swift):
  rows iphone-welcome.step      step, drawing screen (1..8, 6a, 6b, 8a, 8b, 8c), n, "Step n of 10"
  rows iphone-welcome.controls  the controls the step draws (a click is only ever a drawn control's act)
  rows iphone-welcome.words     the words on screen, in reading order
  rows iphone-welcome.add       screen 6's card: stage, refusal, Details, the password's LENGTH only (never the password)
  rows iphone-welcome.camera    the camera asks and the step they came from
  rows iphone-welcome.lift      the veil lift's timeline in ms
Expected words are the accepted drawing's (docs/design/boards/iphone-screens-s1/g0.mjs, frames 1 to 8c and WORDS) and the Mac's catalogue keys;
expected times are docs/CONSTANTS.md's (MOTION_MAX_MS, LAND_AURORA_MS, SENDWAVE_MS), never a built screen.

Modes:
  (default)  the fixture launch, the welcome UP (RIG_LEAVE_WELCOME empty): IP-quickstart-1 (the walk, the words, 8c, the lift), IP-quickstart-2 (6a, the camera)
  --add      the REAL engine against the rig's loopback mail server (kind `s`: --with-mac --shared-server; the phone's socket is WHOOSH_IPHONE_SOCKET_DIR):
             IP-quickstart-3, screen 6 adds an account by address and password. The password is never printed: only its length.
Source cases (IP-quickstart-src) run in every mode and with no app.
Self-test: python3 checks/welcomephone-check.py --selftest   (a stand-in phone written from the brief: clean is green; every mutant turns its case red)
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import os
import re
import shutil
import sys
import tempfile
import time
import zlib
import struct
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
FOLDER = os.path.join(ROOT, "Sources", "Features", "WelcomePhone")
SURFACE, INBOX = "iphone-welcome-accounts", "iphone-inbox"
W = "iphone-welcome."
NEXT, BACK, SKIP, SCAN, NO_MAC, CANCEL = W + "continue", W + "back", W + "skip", W + "scan", W + "no-mac", W + "cancel"
TRANSFER_ON, TRANSFER_OFF = W + "test-transfer-on", W + "test-transfer-off"   # test-copy doors: screen 6a's route while the transfer is not built
DOWNLOAD = W + "ai.download"
# r7 ruling A1: step 7's way on for a line that reads "off" (WelcomeControls.sortingOn, .writingKey), and the AI settings' screen it opens
SORTING_ON, WRITING_KEY = W + "ai.sorting.on", W + "ai.writing.key"
AI_PAGE = "iphone-settings-ai"
AI_PAGE_BACK = AI_PAGE + ".key.way-out"
# r7 ruling B1 (the owner, 10:3x): the words a person would type for
# each sample line a rule can find, written in _captures/welcomephone/dossier-r7.md before the rules were (eight or more each, whole words)
RELATED = {
    "m13": ["boat", "sail", "sailing", "yacht", "harbour", "marina", "sea", "ocean", "mooring", "regatta"],
    "m4": ["invoice", "bill", "pay", "server", "hosting", "receipt", "vat", "due"],
    "m2": ["logo", "brand", "branding", "design", "designer", "artwork", "font", "colours"],
    "m1": ["print", "printing", "quote", "price", "brochure", "flyer", "units", "supply"],
    "m5": ["meet", "meeting", "agenda", "workshop", "session", "schedule", "slides", "november"],
    "m11": ["money", "payout", "stripe", "euro", "eur", "payment", "transfer", "earnings"],
    "m15": ["run", "running", "race", "marathon", "20k", "brussels", "bib", "jogging"],
    "m10": ["contract", "legal", "agreement", "signed", "countersigned", "signature", "procurement", "terms"],
    "m6": ["app", "testflight", "ios", "apple", "developer", "approved", "beta", "build"],
    "m8": ["photo", "photos", "picture", "pictures", "family", "sunday", "album", "camera"],
}
# words that hold a rule word INSIDE them and mean none of the lines: whole words only, they find nothing
NOT_RELATED = ["search", "season", "hostel", "billion", "happen", "brandy", "prune", "assail", "photon", "payload"]
HOLD_READS, RELEASE_READS = W + "test-hold-reads", W + "test-release-reads"   # test-copy doors: the background read held back, then let land
TRY_FIELD, TRY_CLEAR, TRY_DONE = W + "try.field", W + "try.clear", W + "try.done"
SHOW_AGAIN, SHOW_AGAIN_DOOR = "iphone-settings.general.quick-start", W + "test-show-again"
AGAIN, ALLOW, NOT_NOW, RESTART = W + "scan-again", W + "allow", W + "not-now", W + "test-restart"
ADD_ACCOUNT, ADD_SCREEN = "iphone-inbox.add-account", "iphone-add-account"   # screen 8c is the inbox's own empty state; its Add account opens the add screen
ADDRESS, PASSWORD, ADD_GO, MANUAL, DETAILS = W + "add.address", W + "add.password", W + "add.continue", W + "add.manual", W + "add.details"
WAIT_S, STEP_S = 5.0, 0.1            # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md): a word follows a tap by 0.1 s or more
ADD_WAIT_S = 120                     # the engine's detect, check and add on the loopback server (journeys/lib/sharedserver.py ADD_WAIT_S is 90)
LIST_WAIT_S = 90                     # the first sync of the server's mail (sharedserver.LIST_WAIT_S)
WALK = ["1", "2", "3", "4", "5", "6", "7", "8", "8a"]
# the words each screen must show (g0.mjs; the Mac's own keys where the fact is the Mac's)
WORDS = {
    "1": ["Welcome to", "Whoosh", "All your inboxes in one fast, quiet app, sorted by a model that never leaves your devices."],
    "2": ["Search", "Find it by what it means", "Try it: type a word.", "The field at the foot opens search from anywhere"],
    "3": ["Swipes", "Two swipes do most of it"],
    "4": ["Labels", "Your rules first, then the model"],
    "5": ["Privacy", "Your mail stays on your devices", "Nothing is sent to Microsoft or Google."],
    "6": ["Add your mail", "One address at a time. Whoosh finds the servers.", "Email", "Password",
          "The password stays in this iPhone’s Keychain.", "Scan the code from your Mac"],
    "7": ["AI", "What the AI may use"],
    "8": ["Replies", "Replies written like you"],
    "8a": ["Notifications", "Only what matters", "4 updates", "list only, no banner"],
}
ABSENT = ["Install Whoosh on a Mac", "add your accounts there", "Keys", "Five keys do most of it", "this Mac’s Keychain", "model on this iPhone",
          "sorts it live on this iPhone", "On this iPhone."]
# Who sorts, as the decision engine in force says it (lead's ruling, round 2): the rules always run on this iPhone; a sentence names a model only where
# one answers. Keyed by the app's own `rows iphone-welcome.sorting` (`who`, and `engine` when only the rules sort); the words are the brief's and the
# AI settings part's (SettingsAIPhoneWords.route). The test engine (fixture) holds a paired Mac and the local engine: "mac".
RULES_NOW = "Your rules sort your mail on this iPhone now. The model step is off until you set it in Settings."
# Step 7 changed BECAUSE OF RULING A1 (the owner, 24 Nov 11:00; the lead's corrected sentence,
# r7): beside its "Turn on" key, step 7 names the one way a phone alone has. The ban on "your Mac" (A205) is not loosened. Step 4 keeps RULES_NOW.
RULES_WAY = "Your rules sort your mail on this iPhone. With Jev and your key, a model decides the rest."
SORT = {
    "mac": {"4": ["When none does, the model on your Mac picks.", "The model on your Mac"], "5": ["The model that sorts it lives on your Mac."],
            "7": ["Laya, on your Mac."]},
    "jev": {"4": ["When none does, Jev picks, with your key."], "5": ["Your mail and the search index live on this iPhone. Two parts"],
            "7": ["Rules run on this iPhone at once. Each question to the model goes to Jev, with your key."]},
    "rulesOnly-local": {"4": [RULES_NOW, "The model, off until you set it in Settings"], "5": ["Your mail and the search index live on this iPhone. Two parts"],
                        "7": [RULES_WAY]},
    "rulesOnly-off": {"4": ["Every question to the model is skipped.", "The model, off until you set it in Settings"],
                      "5": ["Your mail and the search index live on this iPhone. Two parts"], "7": ["Rules run on this iPhone at once. Every question to the model is skipped."]},
}


def sort_key(row):
    return row.get("who") if row.get("who") != "rulesOnly" else "rulesOnly-%s" % row.get("engine")
SIGNS = ["Done · swipe right", "Remind · swipe left"]
EXPLAINED = ["Scan the code from your Mac", "On your Mac, open Whoosh and choose Move accounts to iPhone.", "Hold the code from your Mac inside the frame."]
NO_TRANSFER = "NOTE: no account arrives from a Mac in this check: the engine has no redeem and no account pull yet (SPEC A185)"

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT skip-wraps           | IP-quickstart-1.keys-whole           | the opened Duo's step 1: Skip's word broken on two lines ("Passe" / "r"), the key narrower than tall
# MUT mark-medallion       | IP-quickstart-1.mark-app-icon        | step 1 draws the flapless medallion (the icon file not in the bundle)
# MUT title-gap-wide       | IP-quickstart-1.title-gap            | "Whoosh" 100 under the card's top again (s8 gap, the font's own line: built 38 to "Whoosh", drawn 29)
# MUT card-centred         | IP-quickstart-1.card-placed          | step 1's card centred on the screen again (6 higher than drawn, 20:38 build)
# MUT foot-wide            | IP-quickstart-1.card-placed          | 20 under Skip and Continue again (drawn 16)
# MUT glow-on-card         | IP-quickstart-1.glow-under-card      | the aurora's dots drawn OVER the card (round 29's step 1: the glow the mark's background, lifted above the card): card ground and title tinted
# MUT keyboard-door-dead   | IP-quickstart-1.keyboard-door        | the test door leaves the keyboard up (drawing 6b's picture cannot be taken)
# MUT ground-gone          | IP-quickstart-1.ground-stays         | the ground leaves with the step: right after Continue no ground covers the screen (the filmed two frames of bare inbox)
# MUT sample-centred       | IP-quickstart-1.sample-fills         | steps 4, 5, 7, 8 centre the sample (round 24): the drawing's sample stands at the stage's top
# MUT no-glow              | IP-quickstart-1.sample-fills         | the room between the sample and the card is plain (no dotted ground behind the card)
# MUT nodes-inline         | IP-quickstart-1.labels-nodes         | step 4's two nodes are small lines with a plain sign (round 22), no ring over a caption card
# MUT no-diagram           | IP-quickstart-1.privacy-diagram      | step 5 draws two plain cards: no "This iPhone" frame, no off parts
# MUT step-4-skipped        | IP-quickstart-1.walk                 | WelcomePhoneFlow.next: `case .swipes: go(.privacy)`
# MUT no-continue           | IP-quickstart-1.walk                 | the Continue act removed (WelcomePhoneFeature clickTargets drops WelcomeControls.next): step 2 never shows
# MUT mac-word              | IP-quickstart-1.words                | step 2's title reads "Search by keyword" (a word unlike the Mac's)
# MUT try-card-stays       | IP-quickstart-1.try-card-aside       | step 2 keeps the card's Back, Skip and Continue while the field holds the keyboard (drawn through it)
# MUT install-said          | IP-quickstart-1.words                | screen 6 says "Install Whoosh on a Mac and add your accounts there."
# MUT swipe-sign-bare       | IP-quickstart-1.swipe-signs          | step 3's Done sign has no "swipe right" under it
# MUT step-of-wrong         | IP-quickstart-1.step-of              | "Step n of 10" counts from 0
# MUT skip-past-empty       | IP-quickstart-1.skip-at-6            | Skip at screen 6 goes to step 7 (no inbox, no 8c)
# MUT add-account-dead      | IP-quickstart-1.add-account-opens-6  | 8c's Add account (the inbox's) opens nothing
# MUT wave-retyped          | IP-quickstart-1.lift                 | the wave reads 600 ms (a number typed, not SENDWAVE_MS)
# MUT bar-first             | IP-quickstart-1.lift                 | the bar rises at the tap (bar_from_ms 0)
# MUT inbox-left-empty      | IP-quickstart-1.inbox-after          | Allow lands on an empty inbox
# MUT control-untapped      | IP-quickstart-1.every-control-tapped | a step lists a control the check never taps
# MUT manual-dead           | IP-quickstart-1.manual-opens         | Manual setup's act is `{}`
# MUT camera-on-open        | IP-quickstart-2.no-camera-before-tap | the camera is asked when screen 6 opens
# MUT camera-unexplained    | IP-quickstart-2.camera-after-tap     | 6a shows no words before the system's question
# MUT wrong-code-accepted   | IP-quickstart-2.wrong-code-refused   | a code the Mac never issued arrives
# MUT no-mac-dead           | IP-quickstart-2.no-mac-opens-6       | "No Mac yet" on 6a does nothing
# MUT no-secure-field       | IP-quickstart-3.fields               | the password is a plain text field
# MUT keychain-missing      | IP-quickstart-3.fields               | screen 6 lacks "The password stays in this iPhone's Keychain."
# MUT wrong-password-adds   | IP-quickstart-3.wrong-password-refused | a wrong password adds the account
# MUT refusal-no-details    | IP-quickstart-3.wrong-password-refused | the refusal has no Details
# MUT password-in-row       | IP-quickstart-3.password-never-shown | the card's row carries the password
# MUT right-password-refused| IP-quickstart-3.right-password-adds  | the right password is refused too
# MUT inbox-no-server-mail  | IP-quickstart-3.inbox-lists-server-mail | the inbox stays empty after the add
# MUT replay-not-shown      | IP-quickstart-1.replay-shows-step-1  | WelcomePhoneFlow.showAgain leaves the step on done (the root then draws the inbox)
# MUT replay-skip-empty     | IP-quickstart-1.replay-skip-at-6     | Skip at 6 in a replay shows 8c, the empty inbox, on a phone with accounts
# MUT replay-writes-flag    | IP-quickstart-1.replay-keeps-flag    | finish writes the seen flag while replaying
# MUT replay-lands-inbox    | IP-quickstart-1.replay-returns       | the end of a replay sets the inbox's word, not the opener's
# MUT first-run-no-flag     | IP-quickstart-1.first-run-writes-flag | finish never writes the seen flag
# MUT type-needs-word      | IP-quickstart-2.wrong-code-refused   | WelcomePhoneFeature.hasFocus back to `m.surface == surface && …`: with another screen's word standing (InboxPhoneScreen's appear write), the code has no taker
# MUT not-now-dead          | IP-quickstart-1.not-now-lands-on-inbox | 8a's Skip (not now) act is `{}` while the screen word already reads iphone-inbox
# MUT silent-no-password   | IP-quickstart-3.never-silent         | WelcomeAddRunner.step keeps `!a.stored(.password).isEmpty`: Continue with no password leaves screen 6 with no words
# MUT no-mac-mac-words     | IP-quickstart-1.no-mac-words         | with no Mac paired (`fixture sync none`), steps 4, 5 and 7 still say the Mac's sentences
# MUT src-untranslated      | IP-quickstart-src.catalogue          | WelcomePhoneWords.swift types a sentence the catalogue does not hold in 14 languages
# MUT meaning-line-fixed   | IP-quickstart-1.search-model-line    | step 7 keeps the fixed "On this iPhone, downloaded once." whatever the search model's state
# MUT coming-soon-opens-6a | IP-quickstart-2.scan-coming-soon     | WelcomeScanFlow.start without its `guard WelcomeTransfer.offered`: the row opens 6a and asks the camera
# MUT coming-soon-unmarked | IP-quickstart-2.scan-coming-soon     | the row draws its chevron and no "Coming soon" mark while the transfer is not built
# MUT src-transfer-on      | IP-quickstart-src.transfer-off       | WelcomePhoneSteps.swift: `macToPhoneTransferExists = true` while the engine has no redeem
# MUT src-paper-step-1     | IP-quickstart-src.veil               | screen 1's ground is not the veil over the inbox (WelcomePhoneRoot.veiled leaves step 1 out)
# MUT try-dead             | IP-quickstart-1.try-it               | step 2's field takes no typed word (WelcomeScanFlow.typed without its search branch): nothing is found
# MUT try-clear-dead       | IP-quickstart-1.try-it-clear-and-miss | the try-it's clear key does nothing
# MUT ai-download-dead     | IP-quickstart-1.ai-values            | step 7's Download model key does nothing: the search model's state stays notDownloaded
# MUT ai-ready-unpaired    | IP-quickstart-1.no-mac-words         | step 7's Sorting reads "Ready" with no Mac paired
# MUT replies-pick-dead    | IP-quickstart-1.replies-pickers      | an option of step 8 does nothing (the Mac's model keeps its value)
# MUT replies-not-applied  | IP-quickstart-1.replies-applied      | Continue at step 8 does not apply the three choices
# MUT notify-wall-bare     | IP-quickstart-1.words                | 8a's wall has no "4 updates · list only, no banner" group
# MUT src-camera-paper     | IP-quickstart-src.camera-dark        | WelcomeScanViews.swift draws 6a on paper (no `camera: true`)
# MUT src-sync-at-step     | IP-quickstart-src.no-sync-at-step    | WelcomePhoneFlow.go calls AISettingsStore.shared.syncDecision() at the step change
# MUT src-disk-at-step     | IP-quickstart-src.no-disk-read-at-step | WelcomePhoneFlow.go calls MeaningLineModel.shared.open() at the step change
# MUT src-folders-at-step  | IP-quickstart-src.no-folder-list-at-step | WelcomePhoneFlow.next calls RepliesStepModel.shared.apply() at step 8's Continue
# MUT held-claims-mac      | IP-quickstart-1.reads-held-claim-nothing | before the read lands, the steps show a paired Mac's words ("Laya, on your Mac.", "Ready")
# MUT release-dead         | IP-quickstart-1.reads-land-mac-words | the read never lands: the rows keep the rules-only words with a paired Mac
# MUT plus-dead            | IP-quickstart-3.plus-opens-add-screen | screen 17's "+" opens nothing (the add screen is never pushed)
# MUT add-screen-dropped   | IP-quickstart-3.plus-opens-add-screen | the add screen is pushed, then dropped at once (leaves 1)
# MUT second-add-refused   | IP-quickstart-3.plus-adds-an-account | the add screen's Continue adds nothing (the screen stays, the count is unchanged)
# MUT src-refresh-gone     | IP-quickstart-src.outside-callers    | WelcomePhoneWords.swift loses `static func refresh()` while the labels screens call WelcomeSorting.refresh()
# MUT veil-word-stolen     | IP-quickstart-1.starts-step-1        | the inbox under the veil writes "iphone-inbox" at launch and the welcome never takes its word back
# MUT src-word-unguarded   | IP-quickstart-src.welcome-owns-word  | WelcomeWordGuard.swift loses the onChange that takes the welcome's word back
# MUT src-ring-plain       | IP-quickstart-src.node-rings         | step 4's ring loses its dotted line (a plain sign again)
# MUT src-mac-always       | IP-quickstart-src.privacy-diagram    | step 5 names the Mac with no paired Mac (A205)
# MUT src-sample-top       | IP-quickstart-src.sample-centred     | the sample centred again (round 24), not at the stage's top
# MUT src-kicker-blue      | IP-quickstart-src.kicker-grey        | the card's small heading in blue again
# MUT src-skip-faded       | IP-quickstart-src.foot-keys          | Skip drawn in the faded second ink again, as if it were off
# MUT src-step-of-left     | IP-quickstart-src.step-of-right      | "Step n of 10" right after the dots again
# MUT src-tag-left         | IP-quickstart-src.sample-tag         | "SAMPLE MAIL" at the left again
# MUT src-flat-samples     | IP-quickstart-src.sample-cards       | the sample lines are flat grey fills again
# MUT src-caption-cut      | IP-quickstart-src.captions-whole     | step 3's "how" caption on one line, cut with dots ("balayer vers…")
# MUT src-inbox-literal    | IP-quickstart-src.stack-word         | the root's appear writes "iphone-inbox" again, whatever the stack shows (the Duo's open mail drew the inbox's keys)
# MUT src-tiles-small      | IP-quickstart-src.swipe-tiles        | step 3's tiles 44 square again (the round-button size)
# MUT src-hint-large       | IP-quickstart-src.swipe-captions     | the grey hint at 13 again, larger than drawn
# MUT src-title-small      | IP-quickstart-src.coach-card         | the card's title at 20 again (drawn 23)
# MUT src-card-inset       | IP-quickstart-src.coach-card         | the card 16 from the edges again (drawn 10)
# MUT src-pill-everywhere  | IP-quickstart-src.round-dot          | every step's current dot is the pill again
# MUT src-two-dot-gaps     | IP-quickstart-src.one-name-one-metric | the step dots' gap named dotGap again, beside the dotted line's dotGap (build 2a869a1f1, exit 65)
# MUT src-key-wraps        | IP-quickstart-src.keys-one-line      | a key's word may wrap again (the opened Duo's "Passe" / "r")
# MUT src-wall-inset       | IP-quickstart-src.wall-as-drawn      | 8a's wall inside the stage's margins again (a rounded card), not edge to edge
# MUT src-draft-light      | IP-quickstart-src.replies-as-drawn   | step 8's draft card is light grey again (drawn dark)
# MUT src-dots-all-met     | IP-quickstart-src.ai-as-drawn        | step 7's three dots filled whatever is met (a claim the data does not make)
# MUT src-add-paper        | IP-quickstart-src.add-as-drawn       | screen 6 on plain paper again (the drawing: the inbox under the veil)
# MUT src-mark-medallion   | IP-quickstart-src.mark-app-icon      | WelcomeMark draws FirstStartMedallion whatever the bundle holds
# MUT src-title-s8         | IP-quickstart-src.title-block        | the kicker to the title s8 again (`.wcard h4` margin-top is 2)
# MUT src-title-untrimmed  | IP-quickstart-src.title-block        | the title keeps the font's own taller line (34/1.1 = 37.4 drawn)
# MUT src-fixture-test-copy | IP-quickstart-src.test-copy-signals | the sample mail engine counted as a test copy again (the look build forgets "seen" at every launch)
# MUT src-card-centred     | IP-quickstart-src.welcome-placed     | the room above the mark an even Spacer again (the card centred)
# MUT src-foot-pad         | IP-quickstart-src.welcome-placed     | the card's foot padded cardPad (20) again
# MUT src-medal-above      | IP-quickstart-src.first-and-found    | step 1's medal above the card, no longer half on it
# MUT src-chip-plain       | IP-quickstart-src.labels-as-drawn    | step 4's label drawn as a bare sign and word again, not the grey chip
# MUT src-glow-on-mark     | IP-quickstart-src.glow-under         | the glow made the mark's background again (lifted above the card with it)
# MUT src-privacy-cut      | IP-quickstart-src.privacy-rows       | step 5's Push relay line on one line again, cut ("…the relay you cho…")
# MUT src-ground-in-step   | IP-quickstart-src.one-ground         | a coach step draws its own ground again: it leaves and fades with the step (the filmed flash of the bare inbox)
# MUT src-no-ground        | IP-quickstart-src.one-ground         | the host draws no ground: every step change shows the inbox unveiled
# MUT src-cross-fade        | IP-quickstart-src.fade-through       | the new words and stage come in at once again, over the old (the filmed smear of four frames)
# MUT src-height-cut        | IP-quickstart-src.card-height-eases  | the words' box takes the new height at once again (the card's top cut 28 pt in the first frame)
# MUT src-card-rebuilt     | IP-quickstart-src.coach-motion       | every coach step rebuilt whole again (the card leaves and comes back at each step)
# MUT src-plain-ground     | IP-quickstart-src.dotted-ground      | the coach card draws no dotted ground behind it
# MUT src-two-dots         | IP-quickstart-src.one-name-one-type  | the dotted line's values named WelcomeDots again, beside the step dots' view (merge 23's compile error)
# MUT src-refusal-panel    | IP-quickstart-src.refusal-warn-box   | 6b's refusal box fills with WhooshPalette.panel again
# MUT src-root-reads-word  | IP-quickstart-src.root-reads-no-word | round 17's onChange(of: m.surface) put back in WelcomePhoneRoot's body
# MUT reset-keeps-card     | IP-quickstart-1.reset-clears-card    | the quick start registers no reset hook: the typed address, Manual setup and the 6a route survive `fixture reset`
# MUT held-sorting-ready   | IP-quickstart-1.reads-held-claim-nothing | while the read is held, step 7's Sorting reads "Ready"
# MUT src-card-under-keyboard | IP-quickstart-src.keyboard-card-aside | WelcomeCoach.swift draws the card while step 2's field holds the keyboard
# MUT src-foot-over-continue  | IP-quickstart-src.keyboard-foot-aside | WelcomeAccountViews.swift keeps the foot line up while a field holds the keyboard
# MUT src-green-block      | IP-quickstart-src.swipe-reveal-line  | WelcomeStages.swift fills the swipe stage's reveal with guideOK (the four-line green block)
# MUT src-install           | IP-quickstart-src.no-install-sentence | WelcomePhoneWords.swift gets back "Install Whoosh on a Mac and add your accounts there."
# MUT src-inner-stack       | IP-quickstart-src.one-stack          | WelcomeSteps.swift opens a NavigationStack(
# MUT src-plain-password    | IP-quickstart-src.secure-password    | WelcomeAddCard.swift's SecureField( becomes TextField( (both platforms)
# MUT model-on-iphone-said | IP-quickstart-1.words                | step 4 says "the model on this iPhone picks" and step 7 "On this iPhone."
# MUT unpaired-mac-words    | IP-quickstart-3.sorting-words        | with no Mac paired, step 7 still says "Laya, on your Mac."
# MUT src-model-on-iphone   | IP-quickstart-src.no-model-on-iphone | WelcomePhoneWords.swift types Words.text("the model on this iPhone")
# MUT src-mac-word          | IP-quickstart-src.no-mac-word        | WelcomeAddFlow.swift writes `m.surface = AddAccountWords.surface`
# MUT card-low             | IP-quickstart-1.card-foot            | round 4 (lead r4, point 1): the coach card's foot 4.5 above the screen's foot again (drawn 26, `.qs{inset:62px 0 26px 0}`)
# MUT pickers-loose        | IP-quickstart-1.picker-pitch         | lead r4, point 2: step 8's three pills 62 and 84 apart again (drawn 50 and 66.9: `.orow` 9 + 32 + 9, `.orow small` 16.9)
# MUT src-card-low         | IP-quickstart-src.card-foot          | WelcomePhoneMetrics.coachFoot back to 4
# MUT src-card-gaps        | IP-quickstart-src.card-lines         | the card's dots 4 under the words again (drawn 14: `.fsd{margin:14px 0 12px}`)
# MUT src-rows-loose       | IP-quickstart-src.card-lines         | step 8's pill lays out its 44 touch height again (the row 62 tall, drawn 50)
# MUT src-never-bold       | IP-quickstart-src.privacy-never      | step 5's "Nothing is sent to Microsoft or Google." a bold Label with the shield in the first ink again
# MUT src-try-own-line     | IP-quickstart-src.try-inline         | step 2's "Try it: type a word." on its own line again, under the paragraph (drawn as its bold end)
# MUT time-first-ink       | IP-quickstart-1.sample-time-ink      | a sample line's time in the first ink again (drawn in the second: `.smp .s1l time{color:var(--ink2)}`)
# MUT src-time-ink         | IP-quickstart-src.sample-time        | WelcomeSample's time in WhooshPalette.label again
# MUT src-sample-grey      | IP-quickstart-src.sample-time        | the sample card's layers each cast the shadow again (the tint's shadow greys the white card: 250 where drawn 255)
# MUT src-tile-signs-large | IP-quickstart-src.signs-as-drawn     | step 3's tile signs at the box's 24 again (an SF sign fills its size: built 21.5 wide, drawn 15)
# MUT src-kick-sign-large  | IP-quickstart-src.signs-as-drawn     | the card's small title's sign at the line's own size again (`imageScale(.small)`, built 12.5 wide, drawn 9)
# MUT src-ring-wide        | IP-quickstart-src.signs-as-drawn     | step 4's dotted rings 64 again (brand.css:75 draws 56)
# MUT src-spark-other      | IP-quickstart-src.one-spark          | step 8's Draft mark with the single spark, another sign than the Mac's sparkles
# MUT src-ai-title-high    | IP-quickstart-src.stage-tops         | step 7's title at the stage's top again (drawn 40 under it: 24 higher than drawn)
# MUT src-draft-high       | IP-quickstart-src.stage-tops         | step 8's draft under "EXAMPLE" in the flow again (13.5 higher than drawn)
# MUT src-lock-alone       | IP-quickstart-src.privacy-as-accepted | step 5's lock with no dotted line joining the boxes (index.html s5 `.plink::before`)
# MUT src-no-notch         | IP-quickstart-src.privacy-as-accepted | step 5's phone box without its notch (`.pdev .isl2`)
# MUT src-privacy-high     | IP-quickstart-src.privacy-as-accepted | step 5's picture at the stage's top again (44 higher than the accepted frame)
# MUT src-draft-ink-swapped | IP-quickstart-src.draft-card-token   | step 8's draft words in the page's ground again (the swapped inks: dark on the dark slate in the dark scheme)
# MUT src-stage-low        | IP-quickstart-src.stage-cols         | lead r5 QS1: step 4's column under "SAMPLE MAIL" in the flow again (the circles 14 lower than drawn)
# MUT src-node-cards-pale  | IP-quickstart-src.node-cards         | lead r5 QS2: step 4's captions on the pale tint again, no hairline (unseen on the light stage)
# MUT src-names-in-layout  | IP-quickstart-src.privacy-as-accepted | lead r5 QS3: step 5's names take room under the boxes again (the pills 24 lower than drawn)
# MUT src-add-loose        | IP-quickstart-src.add-card-spaces    | lead r5 QS4: screen 6's fields without the drawn 10 under them (the 8 stack spaces again)
# MUT src-keyboard-cut     | IP-quickstart-src.keyboard-whole     | lead r5 QS7: screen 6's scroll keeps its top when the keyboard comes (Manual setup cut by the keyboard's edge)
# MUT src-stage-lines-loose | IP-quickstart-src.stage-lines       | lead r5 QS8: step 7's stage lines on the card's 22 line again (32 apart, drawn 30)
# MUT src-scan-no-note     | IP-quickstart-src.scan-as-drawn      | lead r5 QS10: 6a without its note ("It moves your accounts…")
# MUT src-scan-old-order   | IP-quickstart-src.scan-as-drawn      | lead r5 QS10: 6a in the plain frame's order again (the frame on top, the title under it)
# MUT src-off-blue         | IP-quickstart-src.state-off-quiet    | lead r5 QS11: step 7's Sorting "off" in the link colour again
# MUT src-notice-app-mark  | IP-quickstart-src.notice-emblem      | lead r5 QS9: 8a's sample notices show the app's mark alone again, whatever "Icon on a notice" says
# MUT src-notice-no-badge  | IP-quickstart-src.notice-emblem      | lead r5 QS9: the sample sender's emblem without the app's small icon at its corner
# MUT card-over-keyboard   | IP-quickstart-1.card-foot            | round r6 (run local15): step 2's card stands on a keyboard the quick start did not raise, its foot 198 above the screen's
# MUT src-card-on-keyboard | IP-quickstart-src.keyboard-not-ours   | WelcomeCoach.swift keeps every keyboard's room under the card again, not only step 2's own field's
# MUT src-margins-summed   | IP-quickstart-src.add-card-spaces    | lead r7 QS4: the hint's 12 and Continue's 6 added again (CSS collapses them: 12)
# MUT src-kick-loose       | IP-quickstart-src.r7-lines           | lead r7 QN2: the card's small title on the footnote's 18 line again (drawn 16.9)
# MUT src-step-of-grey2    | IP-quickstart-src.r7-lines           | lead r7 QN4: "Step n of 10" in the second grey again (drawn the third)
# MUT src-sample-tall      | IP-quickstart-src.r7-lines           | lead r7 QN1: the sample line's sender on the 20 line again (the card 61, drawn 58.5)
# MUT src-field-bare       | IP-quickstart-src.r7-lines           | lead r7 QN3: step 2's field without its drawn halo at rest
# MUT src-strip-narrow     | IP-quickstart-src.r7-lines           | lead r7 QN4: step 3's Done strip 110 wide again (drawn 128)
# MUT clear-at-rest        | IP-quickstart-1.try-clear-only-typing | lead r7 QN3: step 2's clear key drawn while the field rests
# MUT one-card-id          | IP-quickstart-1.card-foot            | round r8 (run local20): step 1's card and the coach card under one probe id: step 2's first read answers step 1's card (foot 114 above)
# MUT tiles-high           | IP-quickstart-1.swipe-tiles-placed   | lead r9 QN6: step 3's tiles 12 high again (4 under the third line, drawn 12)
# MUT tiles-one-line       | IP-quickstart-1.swipe-tiles-placed   | ruling RA3: the four tiles on one line of four on the 402 phone (the drawing before rulings A and Q5)
# MUT tiles-line-off       | IP-quickstart-1.swipe-tiles-placed   | ruling RA3: the second line's top 3 below the ruled 446.6
# MUT hint-out             | IP-quickstart-1.swipe-tiles-placed   | ruling RA3: the Search tile narrower than its name and hint (neither whole inside it)
# MUT cards-short          | IP-quickstart-1.sample-cards-placed  | lead r9 QN1/QN7: step 3's cards 2 short each (the third ends 5 high) and step 4's 4 low
# MUT coach-tall           | IP-quickstart-1.coach-card-height    | lead r9 QN2: the coach card 5 to 7 taller than drawn on steps 4, 7, 8, its foot right
# MUT found-tall           | IP-quickstart-1.found-chip-height    | lead r10 QN1 rest: step 2's found chip on the footnote's 18 line again (28 tall, drawn 26): the results 2 low
# MUT oauth-on-continue    | IP-quickstart-1.oauth-gap            | lead r11 QN8: a Microsoft address's sign-in block (its small Sign in key) directly on Continue
# MUT src-oauth-no-foot    | IP-quickstart-src.oauth-gap          | WelcomeAddCard.swift: the sign-in block with no gap under it again (its Sign in key on Continue)
# MUT src-lines-unframed   | IP-quickstart-src.lines-framed       | lead r12: a sample card's subject not framed at its token's line again (the card the system's natural lines tall)
# MUT src-colour-typed     | IP-quickstart-src.no-typed-colour    | the app icon's shadow typed by hand again (Color(red: 8 / 255, …)), not the palette's iconShadow
# MUT src-lift-paused-once | IP-quickstart-src.timelines-stop     | lead 23 Nov: WelcomeLift.swift:31 as it was: `paused:` computed from Date() once in body, the timeline ticking for the whole run
# MUT lift-ticks-forever   | IP-quickstart-1.lift-ends            | lead 23 Nov: two seconds after the lift's window its timeline still ticks (60 a second) and the lift is still mounted
# MUT word-broken          | IP-quickstart-1.labels-whole         | lead 23 Nov (closed Duo, French): step 3's Rechercher on two lines, broken inside the word
# MUT chip-cut             | IP-quickstart-1.labels-whole         | lead 23 Nov: step 5's Relais push chip past the stage's edge, its word cut
# MUT scene-cut            | IP-quickstart-1.scenes-whole         | lead 23 Nov (closed Duo, French): the scene taller than its room and drawn whole height, its top cut by the screen's edge
# MUT lesson-absent        | IP-quickstart-1.lessons-whole        | the r17b state on a short room: step 3's whole scene absent, its swiped row and names gone
# MUT spare-empty          | IP-quickstart-1.lessons-whole        | a part dropped that the room could hold: an empty area above the scene
# MUT absent-listed        | IP-quickstart-1.absent-unlisted      | step 5's absent scene still in the element list (opacity 0, its elements measured)
# MUT lesson-tiny          | IP-quickstart-1.lessons-whole        | rule 3: step 3's lesson drawn at 0.7 (under the least scale)
# MUT src-scene-unfit      | IP-quickstart-src.scene-fit          | WelcomeCoach.swift draws the stage without WelcomeSceneFit again (the scene's height pushes the card and the column overflows)
# MUT src-keys-one-row     | IP-quickstart-src.labels-never-cut   | the coach keys on one row whatever the width (the long go word pushed past the card)
# MUT src-item-ellipsis    | IP-quickstart-src.labels-never-cut   | step 5's item pill cut with an ellipsis again (no scale within the smallest step)
# MUT tiles-bare           | IP-quickstart-1.scene-words-grounded | lead 23 Nov ruling A (s32 04.png): step 3's tile words on the dotted ground, no opaque panel under them
# MUT scene-on-card        | IP-quickstart-1.scene-words-grounded | lead 23 Nov ruling A: step 3's scene foot 6 above the card's top (the least is 12)
# MUT day-english          | IP-quickstart-1.sample-days-as-inbox | lead 23 Nov ruling B (s32 03.png, 05.png): the sample lines' day as written ("Thu", "Yesterday") on a French run
# MUT chip-english         | IP-quickstart-1.sample-days-as-inbox | lead 23 Nov ruling B (s32 05.png): step 4's built-in chip "Updates" where the inbox's tab reads "Mises à jour"
# MUT counter-short        | IP-quickstart-1.step-6-counter       | lead 23 Nov ruling C (s32 07.png): step 6's counter "6 of 10" where every other step says "Step n of 10"
# MUT counter-cut          | IP-quickstart-1.step-6-counter       | lead 23 Nov ruling C: step 6's counter on two lines (not drawn whole)
# MUT scene-no-words       | IP-quickstart-1.scene-words-grounded | lead 24 Nov (gap of r20): step 7's scene draws its three lines yet serves no word (the r20 build: words [] on steps 5, 7, 8)
# MUT words-on-pattern     | IP-quickstart-1.scene-words-grounded | lead 24 Nov Q2 (s39 07.png): step 7's three lines on the dotted ground, no opaque ground under them
# MUT part-cut-top         | IP-quickstart-1.scene-parts-whole    | lead 24 Nov Q1 (s39 05.png): step 5's "Votre Mac" above the scene's room, cut by the screen's top
# MUT part-cut-foot        | IP-quickstart-1.scene-parts-whole    | lead 24 Nov Q4 (s39 09.png): step 9's "4 updates" group half under the scene's foot
# MUT label-broken         | IP-quickstart-1.replies-labels-whole | lead 24 Nov Q3 (s39 08.png): step 8's "Chercher dans" on two lines beside its pill ("Cherch" / "er dans")
# MUT rows-mixed           | IP-quickstart-1.replies-labels-whole | lead 24 Nov Q3: one row's pill under its name, the others beside theirs (the three rows not in one form)
# MUT hints-close          | IP-quickstart-1.tile-hints-apart     | lead 24 Nov Q5 (s39 03.png): step 3's two hints side by side 13 apart (the least 16)
# MUT go-narrow            | IP-quickstart-1.go-key-wide          | lead 24 Nov Q6 (s39 09.png): "Allow notifications" alone on the lower line at its own width, right aligned
# MUT nodes-dropped-drawn  | IP-quickstart-1.labels-nodes         | round 3: step 4's scene says its circles left for room, yet the two nodes are still drawn (a dropped part in the tree)
# MUT chips-dropped-drawn  | IP-quickstart-1.privacy-diagram      | round 3: step 5's scene says its chips left for room, yet the off parts are still drawn
# MUT tag-past-clip        | IP-quickstart-1.scene-parts-whole    | round 3: step 2's sample tag above the stage's own top margin (cut by the stage's clip)
# MUT step8-tiny           | IP-quickstart-1.scene-never-under-min| lead 24 Nov ruling Q7 (s50 08.png): step 8's draft drawn at 0.56 of its size (words near 8 points)
# MUT src-need-closure     | IP-quickstart-src.need-with-its-drop | round 4 RED 1 (s50 05.png): the scene's height paired with the drop a closure captured, not the drop it was laid out at (911f01d00's code)
# MUT src-replies-scaled   | IP-quickstart-src.replies-leaves-whole | round 4 ruling Q7: step 8's scene scales under 0.8 again instead of leaving whole (911f01d00's code)
# MUT foreign-parts        | IP-quickstart-1.scene-parts-own-step | round 5 (s55-05): step 5 on a first pass drops 'row 3', 'row 2', 'tiles line 2' (parts of steps 3 and 4) and stands 216.3 high in 101.7 at 1.0
# MUT src-parts-any-step   | IP-quickstart-src.parts-own-step     | round 5: the fit counts the parts of every step it served (c58ca790d's code: parts keyed by rank only)
# MUT drawn-over-room      | IP-quickstart-1.scenes-whole         | round 3: step 3's height at its drop (400) over its room (378) at 1.0: cut
# MUT src-card-ease-unserved | IP-quickstart-src.card-ease-served | round 3: the card's ease not counted (23ff53bce's code): a reader cannot tell a card in flight from one at rest
# MUT try-lines-on-miss    | IP-quickstart-1.try-no-match-shows-no-line | round 4 S1 (owner 08:22): two sample lines under 'No sample line matches'
# MUT sea-missing          | IP-quickstart-1.try-sea-finds-sailing | round 4 S2: "sea" and "ocean" find nothing (f40c1408b's rule)
# MUT sea-substring        | IP-quickstart-1.try-search-finds-nothing | round 4 S2: "sea" matched inside a word: "search" and "season" find the Sailing club
# MUT manual-cut           | IP-quickstart-1.add-card-nothing-cut-at-rest | round 4 M2 (owner 08:23): a part across the scroll's visible end at rest ("Manual setup" under the foot bar)
# MUT src-fold-moves       | IP-quickstart-src.fold-no-measure-under-move | round 5 (8d95521bb, the closed Duo hung): a part's measure feeds its own padding again (6a9ce6a1b's fold)
# MUT qs-entry-asks-password | IP-quickstart-1.provider-typed | unit PP1: the card keeps the password field for a Microsoft address typed (no one-key form at entry)
# MUT qs-change-dead        | IP-quickstart-1.provider-change | the found line's Change opens no sheet
# MUT qs-row-no-pick        | IP-quickstart-1.provider-google | a row of the sheet closes it but sets no pick
# MUT qs-row-keeps-sheet    | IP-quickstart-1.provider-three | a row of the sheet sets its pick but leaves the sheet open
# MUT qs-other-drops-line   | IP-quickstart-1.provider-other | Another provider picked leaves no line (and no Change to come back)
# MUT qs-by-address-dead    | IP-quickstart-1.provider-by-address | Type my address instead does nothing
# MUT qs-close-drops-pick   | IP-quickstart-1.provider-close | the sheet's own close throws the pick away
# MUT qs-google-link-dead   | IP-quickstart-1.provider-google-page | Google's page under the field opens nothing
# MUT qs-company-typed-word | IP-quickstart-1.provider-company | a Microsoft 365 found for a company domain reads "Microsoft account"
# MUT qs-entry-sign-in-dead | IP-quickstart-1.provider-sign-in-at-entry | Sign in with Microsoft at entry does nothing (it waits for a Continue)
# MUT ms-old-form          | IP-quickstart-1.add-microsoft-one-key | round 4 M1 (owner 08:23): the password field, the app-ID block, its small Sign in and Continue with Whoosh's own registration in use
# MUT foot-past-room       | IP-quickstart-1.scene-row-in-force   | round 2 (23c4ecfa3): step 4's foot 324.9, its room ending 308.0, the card at 324.0 (clear -1.0)
# MUT boxes-other-drop     | IP-quickstart-1.scene-row-in-force   | round 2 (23c4ecfa3): step 3 serves no box, its log holds {'3/0': 23}, the fit in force at drop 2
# MUT fill-unserved-above  | IP-quickstart-1.scene-parts-own-step | round 2: a scene that does not fill its room shown at 1.0 above it (only a served fill is exempt)
# MUT src-boxes-callback   | IP-quickstart-src.scene-boxes-in-update | round 2: the box log written by `onPreferenceChange` again (db1326585's code: step 3's boxes stuck at drop 0)
# MUT src-scene-slides     | IP-quickstart-src.scene-no-slide     | round 2: a new fit's place animated from the last step's (db1326585's code: step 4's foot 324.9, step 8's tag at -5.6)
# MUT row-stale-fit        | IP-quickstart-1.scene-row-in-force   | round 6 RED 1 (a3418fc43, English, first pass): step 5's row "scale 1, shown True", 216.3 high in 167.4, while the screen drew no scene
# MUT row-other-step       | IP-quickstart-1.scene-row-in-force   | round 6: step 5's row serves the fit taken for step 4
# MUT absent-with-boxes    | IP-quickstart-1.scene-row-in-force   | round 6 (a3418fc43, step 5): an absent scene served with its last boxes and foot (words at 292.3 under a room ending 183.4)
# MUT absent-sample-drawn  | IP-quickstart-1.sample-fills         | round 6: step 5 served absent, yet its sample still measured (the case now skips an absent scene only when nothing of it is drawn)
# MUT focus-stuck          | IP-quickstart-1.fields-take-focus    | round 6 (a3418fc43 "focus 'address'"): the tap on the password field leaves the focus on the address for the whole wait
# MUT src-row-from-onchange| IP-quickstart-src.scene-row-drawn    | round 6 RED 1: the row's fit written by `onChange(of: fit)` again, not by the pass that draws it (31bca7852's code)
# MUT src-caps-collapsed   | IP-quickstart-src.caps-gap           | lead r10 QN6: the tiles' 12 taken as collapsing with the stack's 10 again (12 under the third line, drawn 24)
# MUT ai-off-no-key        | IP-quickstart-1.ai-off-line-has-its-key | r7 ruling A1 (owner 11:00): step 7's Sorting reads "off" with no key on its line (310c134a0's rows)
# MUT ai-key-dead          | IP-quickstart-1.ai-off-line-has-its-key | r7 ruling A1: the Sorting key is drawn but its tap opens no page
# MUT ai-key-wrong-page    | IP-quickstart-1.ai-off-line-has-its-key | r7 ruling A1: the Sorting key opens the AI settings on another page than Decisions (who decides)
# MUT ai-no-return         | IP-quickstart-1.ai-off-line-has-its-key | r7 ruling A1: Back on the AI settings' page leaves the person on the inbox, not on step 7
# MUT search-two-lines     | IP-quickstart-1.ai-search-line-one-state | r7 ruling A2 (owner 11:00): while the model downloads, "Not on this iPhone yet" stands under the download's line (310c134a0's words)
# MUT src-second-off       | IP-quickstart-src.ai-key-no-second-off | r7 R3.3: Writing's amber "off" under its line beside its key again (3730f5a83: the card 16.2 taller on the plain phone)
# MUT src-echo-written-back | IP-quickstart-src.focus-request-wins  | r7 C1.2: the late field focus of the address written back into the model again (WelcomeAddCard.swift:21 as on de221b562)
# MUT echo-written-back    | IP-quickstart-1.fields-take-focus    | r7 C1.2: the stand-in's card writes the address's late field focus back after the password request
# MUT found-with-others    | IP-quickstart-1.try-match-shows-the-found-line-alone | r7 R5.3: two sample lines stand under the found line again (ac5172cf7's WelcomeTry.lines)
# MUT ground-shows-through | IP-quickstart-1.step-6-ground-plain  | r7 R5.2: the blurred inbox rows show through the veil on step 6 (ac5172cf7's ground)
# MUT writing-key-dead     | IP-quickstart-1.ai-off-line-has-its-key | r7 R3.5: Add a key drawn on Writing "off" but its tap opens no page
# MUT writing-no-key       | IP-quickstart-1.ai-off-line-has-its-key | r7 R3.5: Writing reads off with no key on its line
# MUT ai-divider-short     | IP-quickstart-1.ai-dividers-one-length | r7 ruling A3 (owner 11:00): the search row, so its divider, as wide as its words (885 of 1062 in his picture)
# MUT related-missing      | IP-quickstart-1.try-related-words-find-their-line | r7 ruling B1: a related word of a line ("yacht") finds nothing
# MUT related-substring    | IP-quickstart-1.try-related-words-are-whole-words | r7 ruling B1: the rules match inside a word again ("hostel" finds the host's invoice)
# MUT line-in-shadow       | IP-quickstart-1.step-6-ground-plain  | r8 R8.4 (c): a blurred line of text stands inside the card's shadow (darker than the shadow beside it, across part of the row)
# MUT scan-unserved        | IP-quickstart-1.step-6-ground-plain  | r8 R8.1: the Scan card drawn with a plain accessibilityIdentifier again (ae4c4d457's WelcomeAccountViews.swift:100): the app serves no box for it

SRC_MUTANTS = {
    "scan-unserved": ("WelcomeAccountViews.swift", ".whooshAx(WelcomeControls.scan.ax)", ".accessibilityIdentifier(WelcomeControls.scan.ax)"),
    "src-install": ("WelcomePhoneWords.swift", "    // 7 and 8\n", "    static var gone: String { Words.text(\"Install Whoosh on a Mac and add your accounts there.\") }\n    // 7 and 8\n"),
    "src-inner-stack": ("WelcomeSteps.swift", "struct WelcomeExtraLine: View {", "struct WelcomeStackMutant: View { var body: some View { NavigationStack(root: { EmptyView() }) } }\nstruct WelcomeExtraLine: View {"),
    "src-model-on-iphone": ("WelcomePhoneWords.swift", "    // 7 and 8\n", "    static var bad: String { Words.text(\"the model on this iPhone\") }\n    // 7 and 8\n"),
    "src-untranslated": ("WelcomePhoneWords.swift", "    // 7 and 8\n", "    static var bad2: String { Words.text(\"A sentence no catalogue holds\") }\n    // 7 and 8\n"),
    "src-transfer-on": ("WelcomePhoneSteps.swift", "static let macToPhoneTransferExists = false", "static let macToPhoneTransferExists = true"),
    "src-paper-step-1": ("WelcomePhoneFeature.swift", "{ s == .first || s == .account }", "{ s == .account }"),
    "src-camera-paper": ("WelcomeScanViews.swift", "line: WelcomePhoneWords.scanLine, camera: true,", "line: WelcomePhoneWords.scanLine,"),
    "src-sync-at-step": ("WelcomePhoneFlow.swift", "        WelcomeReads.shared.load()   // the reads", "        AISettingsStore.shared.syncDecision()\n        WelcomeReads.shared.load()   // the reads"),
    "src-disk-at-step": ("WelcomePhoneFlow.swift", "        WelcomeReads.shared.load()   // the reads", "        MeaningLineModel.shared.open()\n        WelcomeReads.shared.load()   // the reads"),
    "src-folders-at-step": ("WelcomePhoneFlow.swift", "WelcomeReads.shared.applyReplies(RepliesStepModel.shared);", "RepliesStepModel.shared.apply();"),
    "src-refresh-gone": ("WelcomePhoneWords.swift", "    @MainActor static func refresh() { WelcomeReads.shared.load() }", ""),
    "src-word-unguarded": ("WelcomeWordGuard.swift", "if WelcomePhoneRoot.stackWords.contains(word), WelcomePhoneRoot.shows(m) { m.surface = WelcomePhoneFeature.surface }", "_ = word"),
    "src-root-reads-word": ("WelcomePhoneFeature.swift", "        // each step on screen writes the welcome's word again",
                            "        .onChange(of: m.surface) { _, word in\n            if Self.stackWords.contains(word), Self.shows(m) { m.surface = WelcomePhoneFeature.surface }\n        }\n        // each step on screen writes the welcome's word again"),
    "src-refusal-panel": ("WelcomeAddCard.swift", ".fill(WhooshPalette.background)\n            .overlay(RoundedRectangle(cornerRadius: WhooshRadius.field, style: .continuous).fill(WhooshPalette.warning.opacity(WelcomeMetrics.warnMix))))",
                          ".fill(WhooshPalette.panel))"),
    "src-ring-plain": ("WelcomeDiagrams.swift", "                .overlay(Circle().strokeBorder(WelcomeRingStyle.ink, style: WelcomeRingStyle.line))\n", ""),
    "src-mac-always": ("WelcomeStages.swift", "WelcomePrivacyDiagram(mac: WelcomeSorting.now == .mac)", "WelcomePrivacyDiagram(mac: true)"),
    "src-sample-top": ("WelcomePhoneMetrics.swift", "static let sampleAt: Alignment = .top", "static let sampleAt: Alignment = .center"),
    "src-kicker-blue": ("WelcomeCoach.swift", ".foregroundStyle(WhooshPalette.secondaryLabel)   // brand.css `.kick", ".foregroundStyle(WhooshPalette.selection)   // brand.css `.kick"),
    "src-skip-faded": ("WelcomeCoach.swift", ": AnyShapeStyle(WhooshPalette.label))\n                .padding(.horizontal, WhooshSpacing.s16)", ": AnyShapeStyle(kind == .quiet ? WhooshPalette.secondaryLabel : WhooshPalette.label))\n                .padding(.horizontal, WhooshSpacing.s16)"),
    "src-step-of-left": ("WelcomeCoach.swift", "            WelcomeDots(n: n)\n            Spacer(minLength: WhooshSpacing.s8)\n", "            WelcomeDots(n: n)\n"),
    "src-tag-left": ("WelcomeStages.swift", "            .frame(maxWidth: .infinity, alignment: .trailing)\n            .accessibilityIdentifier(\"iphone-welcome.sample-tag\")", "            .accessibilityIdentifier(\"iphone-welcome.sample-tag\")"),
    "src-flat-samples": ("WelcomeStages.swift", "shape.fill(FirstStartLook.sampleTint).background(shape.fill(WhooshPalette.background))", "shape.fill(WhooshPalette.panel)"),
    "src-caption-cut": ("WelcomeStages.swift", "                Text(sign.how).phoneText(WelcomeMetrics.capHint).foregroundStyle(WhooshPalette.secondaryLabel)\n                    .lineLimit(WelcomeMetrics.captionLines).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)",
                        "                Text(sign.how).phoneText(WelcomeMetrics.capHint).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)"),
    "src-inbox-literal": ("WelcomePhoneFeature.swift", "m.surface = showing ? WelcomePhoneFeature.surface : PhoneRouter.shared.nav.surfaceName", "m.surface = showing ? WelcomePhoneFeature.surface : \"iphone-inbox\""),
    "src-tiles-small": ("WelcomePhoneMetrics.swift", "static let capTile: CGFloat = 52", "static let capTile: CGFloat = 44"),
    "src-hint-large": ("WelcomeStages.swift", "Text(sign.how).phoneText(WelcomeMetrics.capHint)", "Text(sign.how).phoneText(PhoneType.footnote)"),
    "src-title-small": ("WelcomeCoach.swift", "Text(w.title).phoneText(WelcomeMetrics.coachTitle)", "Text(w.title).phoneText(PhoneType.title3)"),
    "src-card-inset": ("WelcomeCoach.swift", ".padding(.horizontal, WelcomeMetrics.coachMargin)", ".padding(.horizontal, PhoneMetrics.gutter)"),
    "src-pill-everywhere": ("WelcomeCoach.swift", "width: i == n && pill ? WelcomeMetrics.dotOn", "width: i == n ? WelcomeMetrics.dotOn"),
    "src-two-dot-gaps": ("WelcomePhoneMetrics.swift", "    static let stepDotGap: CGFloat = 6", "    static let dotGap: CGFloat = 6"),
    "src-key-wraps": ("WelcomeCoach.swift", ".phoneText(PhoneType.callout).lineLimit(1).fixedSize(horizontal: true, vertical: false)", ".phoneText(PhoneType.callout)"),
    "src-wall-inset": ("WelcomeNotifyWall.swift", "        .padding(.horizontal, -PhoneMetrics.gutter).padding(.top, -WhooshSpacing.s16)   // edge to edge: the stage's own margins taken back\n", ""),
    "src-draft-light": ("WelcomeLaterSteps.swift", ".fill(WhooshPalette.draftCard))", ".fill(WhooshPalette.panel))"),
    "src-dots-all-met": ("WelcomeLaterSteps.swift", "Circle().fill(met ? AnyShapeStyle(WhooshPalette.label) : AnyShapeStyle(Color.clear))", "Circle().fill(WhooshPalette.label)"),
    "src-add-paper": ("WelcomePhoneFeature.swift", "{ s == .first || s == .account }", "{ s == .first }"),
    "src-mark-medallion": ("WelcomeAppIcon.swift", "if let icon = WelcomeAppIcon.image {", "if let icon = Optional<Image>.none {"),
    "src-title-s8": ("WelcomeSteps.swift", "VStack(spacing: WelcomeMetrics.kickerToTitle) {", "VStack(spacing: WhooshSpacing.s8) {"),
    "src-title-untrimmed": ("WelcomeSteps.swift", "                            .padding(.vertical, -WelcomeMetrics.welcomeTitleTrim)\n", ""),
    "src-fixture-test-copy": ("WelcomePhoneFlow.swift", 'return env["WHOOSH_SOCKET_DIR"] != nil || env["WHOOSH_RIG_HIDDEN"] == "1"\n        #else',
                              'return CoreHost.shared.kind == .fixture || env["WHOOSH_SOCKET_DIR"] != nil || env["WHOOSH_RIG_HIDDEN"] == "1"\n        #else'),
    "src-card-centred": ("WelcomeSteps.swift", "Spacer(minLength: WhooshSpacing.s32).frame(maxHeight: WelcomeMetrics.welcomeMarkTop).layoutPriority(1)", "Spacer(minLength: WhooshSpacing.s32)"),
    "src-foot-pad": ("WelcomeSteps.swift", ".padding([.top, .horizontal], WelcomeMetrics.cardPad).padding(.bottom, WelcomeMetrics.welcomeCardFoot)", ".padding(WelcomeMetrics.cardPad)"),
    "src-medal-above": ("WelcomeSteps.swift", ".accessibilityHidden(true).zIndex(1).padding(.bottom, -WelcomeMetrics.markSize / 2)", ".accessibilityHidden(true).zIndex(1)"),
    "src-chip-plain": ("WelcomeStages.swift", "Label(third, systemImage: \"tag\").labelStyle(WelcomeChipLabel())", "Label(third, systemImage: \"tag\")"),
    "src-glow-on-mark": ("WelcomeSteps.swift", "                WelcomeMark()\n                    .accessibilityHidden(true).zIndex(1)", "                WelcomeMark().background { WelcomeAuroraGlow() }\n                    .accessibilityHidden(true).zIndex(1)"),
    "src-privacy-cut": ("WelcomeSteps.swift", "            WelcomeNeedRow(symbol: \"iphone\", what: FirstStartWords.pushRelay, line: FirstStartWords.pushHow, value: FirstStartWords.off, quiet: true)",
                        "            Text(FirstStartWords.pushHow).lineLimit(1)"),
    "src-ground-in-step": ("WelcomeCoach.swift", "        ZStack {\n            VStack(spacing: WhooshSpacing.s16) {", "        ZStack {\n            Rectangle().fill(FirstStartLook.stage).ignoresSafeArea()\n            VStack(spacing: WhooshSpacing.s16) {"),
    "src-no-ground": ("WelcomeSteps.swift", "            WelcomeStepGround(step: flow.step)\n", ""),
    "src-cross-fade": ("WelcomeCoachContent.swift", ".delay(outPart)", ""),
    "src-height-cut": ("WelcomeCoach.swift", "            .frame(height: wordsHeight > 0 ? wordsHeight : nil, alignment: .top)\n", ""),
    "src-card-rebuilt": ("WelcomeSteps.swift", '.id(WelcomeCoachContent.isCoach(flow.step) ? "coach" : flow.step.rawValue)', ".id(flow.step)"),
    "src-plain-ground": ("WelcomeCoach.swift", "                        .background(alignment: .topLeading) { WelcomeCoachGlow() }   // the dotted ground rises from behind the card\n", ""),
    "src-two-dots": ("WelcomeDiagrams.swift", "enum WelcomeRingStyle {", "enum WelcomeDots {"),
    "src-card-under-keyboard": ("WelcomeCoach.swift", "if !Self.typing(flow) {", "if true {"),
    "src-foot-over-continue": ("WelcomeAccountViews.swift", "if !flow.runner.editing {", "if true {"),
    "src-green-block": ("WelcomeStages.swift", ".background(WhooshPalette.selection)", ".background(WhooshPalette.guideOK)"),
    "src-plain-password": ("WelcomeAddCard.swift", "SecureField(", "TextField("),
    "src-mac-word": ("WelcomeAddFlow.swift", "    func enterAccount() {", "    func mutant(_ m: AppModel) { m.surface = AddAccountWords.surface }\n    func enterAccount() {"),
    "src-card-low": ("WelcomePhoneMetrics.swift", "static let coachFoot: CGFloat = 26", "static let coachFoot: CGFloat = 4"),
    "src-card-gaps": ("WelcomeCoach.swift", ".padding(.top, WelcomeMetrics.coachDotsTop)", ".padding(.top, WhooshSpacing.s4)"),
    "src-never-bold": ("WelcomeSteps.swift", "Image(systemName: \"checkmark.shield\").font(.system(size: WelcomeMetrics.neverSign)).foregroundStyle(WhooshPalette.accent)\n                Text(FirstStartWords.nothingSent).phoneText(WelcomeMetrics.actText)",
                       "Image(systemName: \"checkmark.shield\").font(.system(size: WelcomeMetrics.neverSign)).foregroundStyle(WhooshPalette.label)\n                Text(FirstStartWords.nothingSent).phoneText(WelcomeMetrics.actText, emphasized: true)"),
    "src-try-own-line": ("WelcomeTryIt.swift", "    var body: some View { WelcomeExtraLine(text: WelcomePhoneWords.searchFoot) }",
                         "    var body: some View { VStack(alignment: .leading) { Text(FirstStartWords.tryIt).bold(); WelcomeExtraLine(text: WelcomePhoneWords.searchFoot) } }"),
    "src-time-ink": ("WelcomeStages.swift", ".foregroundStyle(selected ? WhooshPalette.onAccent : WhooshPalette.secondaryLabel)", ".foregroundStyle(selected ? WhooshPalette.onAccent : WhooshPalette.label)"),
    "src-sample-grey": ("WelcomeStages.swift", "                    .compositingGroup()\n", ""),
    "src-tile-signs-large": ("WelcomePhoneMetrics.swift", "static var capSign: CGFloat { 24 * signShare }", "static var capSign: CGFloat { 24 }"),
    "src-kick-sign-large": ("WelcomeCoach.swift", "Image(systemName: symbol).font(.system(size: WelcomeMetrics.kickSign, weight: .semibold))", "Image(systemName: symbol).imageScale(.small)"),
    "src-ring-wide": ("WelcomePhoneMetrics.swift", "static let nodeRing: CGFloat = 56", "static let nodeRing: CGFloat = 64"),
    "src-spark-other": ("WelcomeLaterSteps.swift", "Label(RepliesStepWords.draftMark, systemImage: \"sparkles\")", "Label(RepliesStepWords.draftMark, systemImage: \"sparkle\")"),
    "src-ai-title-high": ("WelcomeLaterSteps.swift", "        .padding(.top, WelcomeMetrics.aiStageTop)", "        .padding(.top, 0)"),
    "src-draft-high": ("WelcomeLaterSteps.swift", "            .padding(.top, WelcomeMetrics.repliesDraftTop)\n", ""),
    "src-lock-alone": ("WelcomeDiagrams.swift", "WelcomeDotLine().stroke(WelcomeRingStyle.link, style: WelcomeRingStyle.line)", "EmptyView().opacity(1).frame(width: 0)"),
    "src-no-notch": ("WelcomeDiagrams.swift", "if phone { Capsule().fill(WhooshPalette.fill)", "if false { Capsule().fill(WhooshPalette.fill)"),
    "src-privacy-high": ("WelcomeStages.swift", "            .padding(.top, WelcomeMetrics.privacyTop)\n", ""),
    "src-draft-ink-swapped": ("WelcomeLaterSteps.swift", "Text(RepliesStepWords.exampleGreeting).phoneText(WelcomeMetrics.coachBody).foregroundStyle(WhooshPalette.onAccent)", "Text(RepliesStepWords.exampleGreeting).phoneText(WelcomeMetrics.coachBody).foregroundStyle(WhooshPalette.background)"),
    "src-stage-low": ("WelcomeStages.swift", "        .padding(.top, WelcomeMetrics.labelsColTop)", "        .padding(.top, 0)"),
    "src-node-cards-pale": ("WelcomeDiagrams.swift", ".background(RoundedRectangle(cornerRadius: WelcomeMetrics.nodeCaptionRadius, style: .continuous).fill(WhooshPalette.background))", ".background(RoundedRectangle(cornerRadius: WelcomeMetrics.nodeCaptionRadius, style: .continuous).fill(FirstStartLook.sampleTint))"),
    "src-names-in-layout": ("WelcomeDiagrams.swift", "                .alignmentGuide(.bottom) { d in d[.bottom] - (phone ? WelcomeMetrics.phoneNameBottom : WelcomeMetrics.macNameBottom) }\n", ""),
    "src-add-loose": ("WelcomeAddCard.swift", "field(.address, AddAccountWords.addressPlaceholder, secure: false).padding(.bottom, WelcomeMetrics.addFieldGap)", "field(.address, AddAccountWords.addressPlaceholder, secure: false)"),
    "src-keyboard-cut": ("WelcomeAccountViews.swift", "                .defaultScrollAnchor(.bottom, for: .sizeChanges)\n", ""),
    "src-stage-lines-loose": ("WelcomeLaterSteps.swift", "Text(text).phoneText(WelcomeMetrics.stageLine)", "Text(text).phoneText(WelcomeMetrics.coachBody)"),
    "src-scan-no-note": ("WelcomeScanViews.swift", "Text(WelcomePhoneWords.scanNote)", "Text(WelcomePhoneWords.scanHold)"),
    "src-scan-old-order": ("WelcomeStepParts.swift", "            if camera { cameraOrder } else {", "            if false { cameraOrder } else {"),
    "src-second-off": ("WelcomeAINeeds.swift", "warn: v[2].missing && v[2].key == nil ? v[2].word.nilIfEmpty : nil", "warn: v[2].missing ? v[2].word.nilIfEmpty : nil"),
    "src-echo-written-back": ("WelcomeAddCard.swift", "            if let f, let i = superseded.firstIndex(of: f) {", "            if false, let f, let i = superseded.firstIndex(of: f) {"),
    "src-off-blue": ("WelcomeAINeeds.swift", "ok: v[0].met, quiet: !v[0].met)", "ok: v[0].met)"),
    "src-notice-app-mark": ("WelcomeNotifyWall.swift", "            WelcomeNoticePicture(sender: line.sender, banner: banner)\n", "            FirstStartMedallion(t: 0, size: WelcomeMetrics.noticeMark, still: true)\n"),
    "src-notice-no-badge": ("WelcomeNotifyWall.swift", "                .overlay(alignment: .bottomTrailing) { badge.offset(x: WelcomeMetrics.noticeBadgeRight, y: WelcomeMetrics.noticeBadgeBottom) }\n", ""),
    "src-card-on-keyboard": ("WelcomeCoach.swift", "            .ignoresSafeArea(.keyboard, edges: Self.typing(flow) ? Edge.Set() : .bottom)\n", ""),
    "src-margins-summed": ("WelcomeAddCard.swift", ".padding(.top, max(0, WelcomeMetrics.addButtonTop - WelcomeMetrics.addHintGap))", ".padding(.top, WelcomeMetrics.addButtonTop)"),
    "src-kick-loose": ("WelcomeCoach.swift", "Text(w.kicker).phoneText(WelcomeMetrics.kickText, emphasized: true)", "Text(w.kicker).phoneText(PhoneType.footnote, emphasized: true)"),
    "src-step-of-grey2": ("WelcomeCoach.swift", "phoneText(WelcomeMetrics.kickText).foregroundStyle(WhooshPalette.tertiaryLabel)", "phoneText(WelcomeMetrics.kickText).foregroundStyle(WhooshPalette.secondaryLabel)"),
    "src-sample-tall": ("WelcomeStages.swift", "Text(verbatim: line.sender).phoneText(WelcomeMetrics.cardSender, emphasized: true)", "Text(verbatim: line.sender).phoneText(PhoneType.subhead, emphasized: true)"),
    "src-field-bare": ("WelcomeTryIt.swift", ".overlay(Capsule().strokeBorder(WhooshPalette.focusHalo, lineWidth: WelcomeMetrics.tryFieldRing))", ".overlay(Capsule().strokeBorder(WhooshPalette.separator, lineWidth: 1))"),
    "src-strip-narrow": ("WelcomeStages.swift", "WelcomeSample(line: l).offset(x: WelcomeMetrics.swipeStrip)", "WelcomeSample(line: l).offset(x: PhoneMetrics.swipeWidth)"),
    "src-need-closure": ("WelcomeSceneFit.swift", "                        .modifier(WelcomeSceneNeedProbe())\n", ""),
    "src-replies-scaled": ("WelcomeCoach.swift", ".environment(\\.welcomeSceneLeavesAfterBody, flow.step == .replies)", ".environment(\\.welcomeSceneLeavesAfterBody, false)"),
    "src-row-from-onchange": ("WelcomeSceneFit.swift", "let _ = WelcomeSceneLog.drawn(fit, step: step, room: room, need: need, needDrop: drawnDrop, parts: own, fill: fill)", "let _ = 0"),
    "src-boxes-callback": ("WelcomeSceneFit.swift", """                        .backgroundPreferenceValue(WelcomeSceneBoxKey.self) { b in
                            let _ = MainActor.assumeIsolated { WelcomeSceneLog.boxes = b }
                            Color.clear
                        }
""", "                        .onPreferenceChange(WelcomeSceneBoxKey.self) { b in WelcomeSceneLog.boxes = b }\n"),
    "src-scene-slides": ("WelcomeSceneFit.swift", "            .transaction(value: fit) { $0.animation = nil }\n", ""),
    "src-card-ease-unserved": ("WelcomeCoach.swift", "        WelcomeSceneLog.cardMoves += 1\n", ""),
    "src-fold-moves": ("WelcomeAddFold.swift", "            .onDisappear { WelcomeAddFold.shared.leave(name, token: token) }\n",
                       "            .onDisappear { WelcomeAddFold.shared.leave(name, token: token) }\n            .padding(.top, WelcomeAddFold.shared.places[name]?.window.minY ?? 0)\n"),
    "src-parts-any-step": ("WelcomeSceneFit.swift", "parts.values.filter { $0.owner == step }", "parts.values.filter { _ in true }"),
    "src-caps-collapsed": ("WelcomeStages.swift", "            .padding(.top, WelcomeMetrics.capsTop)\n", "            .padding(.top, WelcomeMetrics.capsTop - WhooshSpacing.s10)\n"),
    "src-oauth-no-foot": ("WelcomeAddCard.swift", "                    .padding(.bottom, WelcomeMetrics.addHintGap)\n            }", "            }"),
    "src-lines-unframed": ("WelcomeStages.swift", "                .frame(height: WelcomeMetrics.cardSubject.lineHeight)\n", ""),
    "src-colour-typed": ("WelcomeAppIcon.swift", ".shadow(color: WhooshPalette.iconShadow.color(scheme), radius:", ".shadow(color: Color(red: 8 / 255, green: 34 / 255, blue: 110 / 255).opacity(0.28), radius:"),
    "src-lift-paused-once": ("WelcomeLift.swift", "TimelineView(.animation(paused: over))", "TimelineView(.animation(paused: Date().timeIntervalSince(start) > WelcomeLiftTimeline.totalS))"),
    "src-scene-unfit": ("WelcomeCoach.swift", "WelcomeSceneFit(fill: flow.step == .notify, absentAllowed: flow.step == .privacy, onTight: { if $0 { smallBody = true } }) {", "Group {"),
    "src-keys-one-row": ("WelcomeCoach.swift", "            VStack(alignment: .trailing, spacing: WhooshSpacing.s8) {\n                HStack(spacing: WhooshSpacing.s8) { leading; Spacer(minLength: 0); quiet }\n                go\n            }\n", ""),
    "src-item-ellipsis": ("WelcomeDiagrams.swift", ".lineLimit(1).minimumScaleFactor(WelcomeMetrics.labelMinScale)", ".lineLimit(1)"),
    "src-rows-loose": ("WelcomeReplies.swift", "        .padding(.vertical, -WelcomeMetrics.touchSlack)   // 44 to the touch, the drawn 32 in the row's layout\n", ""),
}


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Tolerant:
    """The app's acts, kept going when one is refused (a control not drawn answers ok:false): the refusal is kept in words and the cases that
    read the act's EFFECT judge it. Reads still raise, so a case that cannot read is not judged."""
    def __init__(self, ctl):
        self.ctl, self.refused = ctl, []

    def click(self, ax):
        try:
            return self.ctl.click(ax)
        except Exception as e:      # noqa: BLE001
            self.refused.append("click %s: %s" % (ax, str(e)[:120]))
            return None

    def type(self, text):
        try:
            return self.ctl.type(text)
        except Exception as e:      # noqa: BLE001
            self.refused.append("type: %s" % str(e)[:120])     # the text itself is never repeated: it may be a password
            return None

    def __getattr__(self, name):
        return getattr(self.ctl, name)


class Run:
    def __init__(self, ctl, clock):
        self.ctl, self.clock, self.cases = Tolerant(ctl) if ctl is not None else None, clock, []
        self.listed, self.tapped = set(), set()
        self.layout = {}
        self.glow = {}

    def case(self, cid, fn):
        """fn returns (ok, detail); None as ok = not judged. A read that failed is not judged, never green."""
        try:
            ok, detail = fn()
        except Exception as e:      # noqa: BLE001
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def row(self, ax):
        rows = self.ctl.rows(ax)
        return rows[0] if rows else {}

    def step(self):
        return self.row(W + "step")

    def wait(self, read, want, secs=WAIT_S):
        """Reads until the value is the one wanted, up to a ceiling; returns the last value read."""
        end, got = self.clock.now() + secs, read()
        while got != want and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def box(self, ax):
        """A drawn element's frame (FrameProbe), or None when the app measures none for that id."""
        try:
            f = self.ctl.measure(ax).get("frame")
        except Exception:      # noqa: BLE001
            return None
        if not f or not float(f.get("w", 0)) or not float(f.get("h", 0)):
            return None
        return {k: float(f[k]) for k in ("x", "y", "w", "h")}

    def pixels(self):
        """(width, height, pixel(x, y), pixels per point) of the app's own picture: the stand-in's, else the test phone's screenshot (RIG_UDID)."""
        own = getattr(self.ctl.ctl if isinstance(self.ctl, Tolerant) else self.ctl, "pixels", None)
        if own:
            self.screen_from = "the stand-in's own picture"
            return own()
        udid = os.environ.get("RIG_UDID", "")
        if not udid:
            raise Unread("RIG_UDID is not set: run inside scripts/iphone-rig.sh")
        path = os.path.join(tempfile.mkdtemp(prefix="qs-glow-"), "shot.png")
        # on the Duo the picture names its display (scripts/iphone-duo-rig.sh exports DUO_DISPLAY; checks/iphone/lib/keycircles.py:211 shot_argv):
        # without it simctl answers "Invalid argument" (exit 22, device run ae66b5866)
        shot = ["xcrun", "simctl", "io", udid, "screenshot"] + (["--display=%s" % os.environ["DUO_DISPLAY"]] if os.environ.get("DUO_DISPLAY") else []) + [path]
        res = subprocess.run(["perl", "-e", "alarm 30; exec @ARGV or exit 127"] + shot, capture_output=True, text=True)
        if res.returncode != 0:
            raise Unread("simctl screenshot: exit %d %s" % (res.returncode, (res.stderr or "").strip()[:160]))
        w, h, px = png_read(path)
        try:
            state = self.ctl.rows("iphone-frame.state")[0]
        except Exception:      # noqa: BLE001
            state = {}
        dev_h, self.screen_from = screen_height(self.box(W + "ground"), state)
        if dev_h <= 0:
            raise Unread("no screen height: %s" % self.screen_from)
        return w, h, px, h / dev_h

    def look(self):
        self.listed.update(r["ax"] for r in self.ctl.rows(W + "controls"))

    def tap(self, ax):
        self.tapped.add(ax)
        self.ctl.click(ax)

    def words(self):
        return [r.get("text", "") for r in self.ctl.rows(W + "words")]


def const(name):
    for line in open(os.path.join(ROOT, "docs", "CONSTANTS.md"), encoding="utf-8"):
        m = re.match(r"\|\s*`?%s`?\s*\|\s*([0-9.]+)" % re.escape(name), line)
        if m:
            return int(float(m.group(1)))
    raise KeyError(name)


# ---------------------------------------------------------------- IP-quickstart-1 and -2: the fixture launch, the welcome up
def walk_cases(r):
    c = r.ctl
    seen, words_bad, step_of_bad = [], [], []

    def at(screen):
        s = r.step()
        seen.append(s.get("screen"))
        r.look()
        if s.get("step_of") != "Step %s of 10" % s.get("n"):
            step_of_bad.append("%s: %r" % (s.get("screen"), s.get("step_of")))
        on = r.words()
        want = WORDS.get(screen, []) + SORT.get(sort_key(r.row(W + "sorting")), {}).get(screen, [])
        miss = [w for w in want if not any(w in x for x in on)]
        extra = [w for w in ABSENT if any(w in x for x in on)]
        if miss or extra:
            words_bad.append("%s missing %s, absent-but-shown %s" % (screen, miss, extra))
        if screen in GLOW_SCREENS:
            try:
                r.glow[screen] = glow_read(r, screen)
            except Exception as e:      # noqa: BLE001  a picture that cannot be taken or read: not judged, named
                r.glow[screen] = (None, "screen %s: %s: %s" % (screen, type(e).__name__, str(e)[:160]))
        if screen == "3":
            try:
                r.time = time_ink(r)
            except Exception as e:      # noqa: BLE001  a picture that cannot be taken or read: not judged, named
                r.time = (None, "%s: %s" % (type(e).__name__, str(e)[:160]))
        if screen in COACH_SCREENS:   # round r5 (run local8: step 2's card read 172 high right after the step change): the card read until it stands still
            end, prev = r.clock.now() + WAIT_S, None
            cur = r.box(CARD)
            while cur != prev and r.clock.now() < end:
                r.clock.sleep(STEP_S)
                prev, cur = cur, r.box(CARD)
            # round 3 (831090e10): two equal reads of the card under load are no proof it stands: step 4's card read at 341.9 on its way to 324.0.
            # The app serves its card's ease in flight (`card_moving`); the walk waits for its end inside the bound; still easing: late
            moving = r.row(W + "scene").get("card_moving")
            if moving is not None:
                moving = r.wait(lambda: r.row(W + "scene").get("card_moving"), False)
        if screen in LAYOUT:
            r.layout[screen] = {ax: r.box(ax) for ax in LAYOUT[screen]}
            try:
                r.layout[screen]["state"] = r.ctl.rows("iphone-frame.state")[0]
            except Exception:      # noqa: BLE001  a build or stand-in with no frame row: the ground's box stands in (screen_height)
                r.layout[screen]["state"] = {}
            # round r8 (run local20: step 2's card 172 high with no keyboard): what else the screen says at that read
            r.layout[screen]["stage_box"] = r.box(STAGE)
            r.layout[screen]["controls"] = [x.get("ax") for x in r.ctl.rows(W + "controls")]
            if screen == "2":
                r.layout[screen]["try"] = r.row(W + "try")
            for ax in LESSON.get(screen, []) + ABSENT_IDS.get(screen, []):
                r.layout[screen][ax] = r.box(ax)
            try:
                r.layout[screen]["scene"] = r.row(W + "scene")
            except Exception:      # noqa: BLE001  a build before the row: the case says it was not read
                r.layout[screen]["scene"] = {}
            r.layout[screen]["who"] = r.row(W + "sorting").get("who")
            r.layout[screen]["n"] = s.get("n")   # round 6: the scene row names the step its fit was drawn for
            r.layout[screen]["card_moving"] = moving if screen in COACH_SCREENS else None
            if screen in ("2", "3", "4"):   # ruling B: the sample lines' day and built-in chip, and the inbox's own tab names, at the same read
                try:
                    r.layout[screen]["samples"] = c.rows(W + "samples")
                    r.layout[screen]["tabs"] = c.rows("iphone-inbox.tabs")
                except Exception as e:      # noqa: BLE001  a build before the row: the case says it was not read
                    r.layout[screen]["samples_error"] = "%s: %s" % (type(e).__name__, str(e)[:120])
        return s

    r.case("IP-quickstart-1.starts-step-1", lambda: (lambda s: (c.uistate().get("surface") == SURFACE and s.get("screen") == "1" and s.get("step_of") == "Step 1 of 10",
                                                                "surface %r, screen %r, %r" % (c.uistate().get("surface"), s.get("screen"), s.get("step_of"))))(r.step()))
    at("1")
    r.tap(NEXT)
    r.wait(lambda: r.step().get("screen"), "2")
    at("2")
    try_cases(r)
    r.tap(BACK)                                                   # Back once, then on again
    r.wait(lambda: r.step().get("screen"), "1")
    r.tap(NEXT)
    for want in ["2", "3", "4", "5", "6"]:
        got = r.wait(lambda: r.step().get("screen"), want)
        if want != "2":
            at(want)
        if got != want:
            break
        if want == "3":
            signs = [x.get("line") for x in c.rows(W + "swipes")]
            r.case("IP-quickstart-1.swipe-signs", lambda: (all(sg in signs for sg in SIGNS), "signs %s, want %s" % (signs, SIGNS)))
        if want == "6":
            r.case("IP-quickstart-1.step-6-counter", lambda: step6_counter(r))
            r.case("IP-quickstart-1.step-6-ground-plain", lambda: ground_plain(r))
            r.case("IP-quickstart-2.no-camera-before-tap", lambda: (lambda k: (k.get("asks") == 0, "asks %r before the tap" % k.get("asks")))(r.row(W + "camera")))
            screen6_cases(r)
            r.tap(ADD_GO)                                         # nothing typed, the test engine already lists accounts: on to step 7
        else:
            r.tap(NEXT)
            if want == "3":   # 3 to 4: the ground read at once after the tap, three times, while the step changes (the filmed flash)
                r.ground = [r.box(W + "ground") for _ in range(3)]
    full = lambda f: bool(f) and f["w"] >= 300 and f["h"] >= 600
    r.case("IP-quickstart-1.ground-stays", lambda: (None, "the step 3 to 4 change was not reached") if not getattr(r, "ground", None) else
           (all(full(f) for f in r.ground), "the quick start's ground right after Continue, three reads: %s (the screen covered at every read; a step change never shows the inbox unveiled)" % r.ground))
    meaning = {}
    for want in ["7", "8", "8a"]:
        if r.wait(lambda: r.step().get("screen"), want) != want:
            break
        at(want)
        if want == "7":
            meaning.update(r.row(W + "sorting"), words=r.words())
            ai_cases(r)
        if want == "8":
            replies_cases(r)
        if want != "8a":
            r.tap(NEXT)
    r.case("IP-quickstart-1.search-model-line", lambda: meaning_judge(meaning))
    applied = r.row(W + "replies-applied").get("applied")
    r.case("IP-quickstart-1.replies-applied", lambda: (applied is True, "Continue at step 8 wrote the three choices (RepliesStepModel.apply): %r" % applied))
    r.case("IP-quickstart-1.walk", lambda: ([x for x in seen if x != "1" or seen.index(x) == 0][:len(WALK)] == WALK, "screens %s, want %s" % (seen, WALK)))
    r.case("IP-quickstart-1.words", lambda: (not words_bad and len(seen) >= len(WALK), "; ".join(words_bad) or "every screen shows its words"))
    r.case("IP-quickstart-1.step-of", lambda: (not step_of_bad and bool(seen), "; ".join(step_of_bad) or "Step n of 10 on every step"))
    layout_cases(r)
    # 8a: Back, then Allow: the veil lifts over the inbox
    r.tap(BACK)
    r.wait(lambda: r.step().get("screen"), "8")
    r.tap(NEXT)
    r.wait(lambda: r.step().get("screen"), "8a")
    r.tap(ALLOW)
    r.wait(lambda: c.uistate().get("surface"), INBOX)
    lift_cases(r)
    r.case("IP-quickstart-1.first-run-writes-flag", lambda: (lambda x: (x.get("last_end_writes_flag") == "yes", "a first run's end writes the seen flag: %r (a test copy only says so)" % x.get("last_end_writes_flag")))(r.row(W + "replay")))
    r.case("IP-quickstart-1.inbox-after", lambda: (len(c.rows("iphone-inbox.list")) > 0 and c.uistate().get("surface") == INBOX,
                                                    "surface %r, %d rows" % (c.uistate().get("surface"), len(c.rows("iphone-inbox.list")))))
    second_account_cases(r)
    skip_cases(r)
    scan_cases(r)
    not_now_case(r)
    replay_cases(r)
    no_mac_cases(r)
    held_cases(r)
    r.case("IP-quickstart-1.every-control-tapped", lambda: (r.listed <= r.tapped, "listed but never tapped: %s" % sorted(r.listed - r.tapped)))


ENGLISH_DAYS = {"Yesterday", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}


def step6_counter(r):
    """Ruling C (lead, 23 Nov): step 6's counter is the same sentence as every other step's ("Step n of 10" in the run's language), one line, whole."""
    s = r.step()
    if "counter" not in s:
        raise Unread("the step row serves no counter (a build before r20)")
    want = s.get("step_of")
    box = r.box(W + "step-of")
    bad = []
    if s.get("counter") != want:
        bad.append("counter %r is not the steps' sentence %r" % (s.get("counter"), want))
    if not re.search(r"\b6\b", want or "") or not re.search(r"\b10\b", want or ""):
        bad.append("the steps' sentence %r does not name 6 and 10" % want)
    if not box:
        bad.append("the counter is not drawn (no box for %s)" % (W + "step-of"))
    elif box["h"] > LABEL_LINE + 1:
        bad.append("the counter on %.0f lines (%.1f tall): not whole" % (box["h"] / LABEL_LINE, box["h"]))
    return not bad, "step 6: counter %r, the steps' sentence %r, box %s; off %s" % (s.get("counter"), want, box, bad or "none")


PLAIN_PHONE = (402, 874)   # the drawing's phone (g0.mjs, brand.css): the cases bound to its drawn numbers judge only there


def screen_size(L):
    """The SCREEN the walk ran on: its width from the quick start's ground, its height from the frame's own `screen_h` (screen_height: the
    ground's measured box is the safe area's, 402 by 778 on the 402 by 874 phone; device run ae66b5866 judged nowhere by it). (w, h), or None."""
    for sc in ("4", "3", "5", "7", "8", "2", "8a"):
        g = L.get(sc, {}).get(GROUND)
        if g:
            h, _ = screen_height(g, L.get(sc, {}).get("state") or {})
            return (round(g["w"]), round(h)) if h > 0 else None
    return None


def on_plain_phone(L):
    """(True, "") on the drawing's 402 by 874 phone; else (False, why) for a case bound to the drawing's numbers: NOT JUDGED there."""
    got = screen_size(L)
    if got is None:
        return False, "the screen's size was not read (no ground box)"
    if abs(got[0] - PLAIN_PHONE[0]) > 1 or abs(got[1] - PLAIN_PHONE[1]) > 1:
        return False, "bound to the drawing's %dx%d phone; this screen is %dx%d" % (PLAIN_PHONE + got)
    return True, ""


def dropped(L, sc):
    return list((L.get(sc, {}).get("scene") or {}).get("dropped") or [])


def drawn_h(s):
    """Round 3 (831090e10): the scene's height at the fit's drop as served (`drawn_h`); a build before r26 round 3: the laid-out height."""
    return float(s["drawn_h"]) if s.get("drawn_h") is not None else float(s.get("need") or 0)


def easing(L, sc):
    """Round 3: the coach card's height still easing when the walk read this step (the app's `card_moving` at the end of the bound): the row
    and the boxes are of a moment the screen passes through, not judged (late)."""
    return "%s: the card's height still easing after %.1f s (late)" % (sc, WAIT_S) if L.get(sc, {}).get("card_moving") is True else ""


def verdict(bad, late):
    return False if bad else (None if late else True)


def held(s):
    """Round 6: what the app's box log holds by "step/drop", beside the fit in force, when a step serves no box (a build before r26: nothing)."""
    if "boxes_held" not in s:
        return ""
    return " (the fit in force: step %r drop %r; the log holds %s)" % (s.get("step"), s.get("drop"), s.get("boxes_held"))


def inside(a, b, tol=0.5):
    return a["x"] >= b["x"] - tol and a["y"] >= b["y"] - tol and a["x"] + a["w"] <= b["x"] + b["w"] + tol and a["y"] + a["h"] <= b["y"] + b["h"] + tol


def meaning_judge(m):
    """Step 7's search-by-meaning line says the search model's REAL state (round 8), in the AI settings part's sentences: "On this iPhone. <size>, once."
    when it is on the phone, "Not on this iPhone yet. <size>, downloaded once." otherwise; never the fixed "On this iPhone, downloaded once."."""
    state, line, on = m.get("meaning_state"), m.get("meaning_line") or "", m.get("words") or []
    if state is None:
        return None, "step 7 was not reached, or the app serves no meaning_state"
    # r7 R3.5 (ruling A2): while it downloads the line says so, and "Not on this iPhone yet" stands only while nothing downloads
    if state == "ready":
        ok_line = line.startswith("On this iPhone. ") and line.endswith(", once.")
    elif state == "downloading":
        ok_line = line.startswith("Downloading") and not any(x.startswith("Not on this iPhone yet") for x in on)
    else:
        ok_line = line.startswith("Not on this iPhone yet. ")
    return (ok_line and line in on and "On this iPhone, downloaded once." not in on,
            "search model %r, line %r, shown on step 7: %r" % (state, line, line in on))


# Round 24 (the lead's picture reading of merge 22): the drawn elements of steps 4, 5, 7, 8 and where the sample stands (frames by FrameProbe).
STAGE, SAMPLE, CARD, GLOW = W + "stage", W + "sample", W + "card", W + "glow"
WCARD = W + "welcome-card"                                       # step 1's card (round r8: its own id; the coach card keeps `card`)
# Round r9 (lead, match-local27, drawings 3, 4, 7, 8 read within 1; his sheet's numbers less its 22 point head): the drawn boxes
TILES = [W + "swipes.tile." + k for k in ("Done", "Remind", "Compose", "Search")]
SCARDS = {"3": ["m1", "m2", "m3"], "4": ["m9", "m4"]}
RA3_TILE_TOPS = (342.0, 446.6)   # lead's ruling RA3 (24 Nov): the 402 by 874 phone's two lines of two tiles (the drawn 330 + the panel's 12; the second line)
DRAWN_TILE_TOP = 330   # step 3's tiles: 62 + 46 (`col`) + 3 x 60 + 2 x 10 (the cards, the gap) + 10 + 12 (`.caps` margin-top) = 330 (the lead's picture: 330)
# Round r18 (the lead's design for short spaces, 23 Nov): the part of each scene that carries the step's lesson, by its served box
LESSON = {"2": [W + "try.box"], "3": [W + "swipes.reveal", W + "swipes"], "4": [W + "sample-card.m9"]}
ABSENT_IDS = {"5": [W + "privacy.iphone", W + "privacy.off"]}      # the scene that may be absent (step 5): its parts when it is absent
SCENE_MIN_SCALE = 0.8   # WelcomeMetrics.sceneMinScale: a lesson drawn under it is red (the lead, rule 3)
OWNED_PARTS = {"2": ("result 2", "result 3"), "3": ("row 3", "row 1", "tiles line 2", "tiles"), "4": ("circles", "row 2"), "5": ("chips",),
               "7": ("title",), "8": (), "8a": ()}   # each step's droppable parts by name (WelcomeTryIt, WelcomeStages, WelcomeDiagrams, WelcomeLaterSteps)
HINT_APART = 16         # WelcomeMetrics.hintApart (WhooshSpacing.s16): two hints side by side at least this far apart (lead, 24 Nov Q5)
SUBHEAD_LINE = 20       # PhoneType.subhead: 15 on 20, a row's name on one line
TEXT_SCENES = ("2", "3", "4", "5", "7", "8", "8a")   # every coach scene draws words
SCENE_CLEAR = 12        # WelcomeMetrics.sceneClear: a scene's foot at least 12 above the lesson card (lead, 23 Nov ruling A)
LABEL_LINE = 18         # WelcomeMetrics.capName: 14 on 18, one line
DRAWN_FOUND_H = 26     # step 2's "Found by meaning" chip: `.found{padding:5px 10px;font-size:13px}`, the 13 line drawn at 16
DRAWN_SCARDS = {"3": [(108, 168), (178, 238), (248, 308)], "4": [(214, 302), (312, 400)]}   # round r12: the drawn BOXES (their outside hairlines, match-local36 065 and 066 at x 372)
DRAWN_CARD_TOP = {"4": 520.5, "7": 402.5, "8": 412.5}   # round r12: the coach card's drawn top, its outside hairline's row (match-local36 066, 071, 072 at x 200); its foot 848
GROUND, PILLS = W + "ground", [W + "replies." + k for k in ("draft", "search", "voice")]
LAYOUT = {"4": [STAGE, SAMPLE, CARD, GLOW, GROUND, W + "labels.rules", W + "labels.model"] + [W + "sample-card." + i for i in ("m9", "m4")],
          "3": [CARD, GROUND] + TILES + [W + "sample-card." + i for i in ("m1", "m2", "m3")] + [W + "swipes.word." + k for k in ("Done", "Remind", "Compose", "Search")],
          "5": [STAGE, SAMPLE, CARD, GLOW, GROUND, W + "privacy.iphone", W + "privacy.mac", W + "privacy.off", W + "privacy.chip.key", W + "privacy.chip.relay"],
          "7": [STAGE, SAMPLE, CARD, GLOW, GROUND], "8": [STAGE, SAMPLE, CARD, GLOW, GROUND] + PILLS + [p + ".label" for p in PILLS], "2": [CARD, GROUND], "8a": [CARD, GROUND, BACK, SKIP, NOT_NOW, ALLOW],
          "1": [W + "skip", W + "continue", W + "mark.app-icon", W + "mark.medallion", W + "title", WCARD]}
# Round r4 (lead, 21 Nov: "the margin are not respected"): the coach card's foot and the picker lines, from brand.css
COACH_SCREENS = ("2", "3", "4", "5", "7", "8", "8a")
COACH_FOOT = 26                                                   # brand.css:70 `.qs{position:absolute;inset:62px 0 26px 0}`: the card ends 26 above the screen's foot
PICKER_PITCH = (50, 50 + 16.9)
MARK = 108                                                        # WelcomeMetrics.markSize (g0.mjs `aicon(108)`)
CARD_TOP, CARD_FOOT = 320, 16                                     # g0.mjs frame 1 `.wcard` top:320px (screen points); `.wcard` padding-bottom 16
TITLE_TOP = 76 + 18 + 2                                           # brand.css `.wcard{padding-top:76px}` + "Welcome to" (footnote line 18) + `.wcard h4{margin-top:2px}`
NODE_RING = 64                                                    # WelcomeMetrics.nodeRing (brand.css `.node i`)


def png_read(path):
    """(width, height, pixel(x, y) -> (r, g, b)) of an 8-bit RGB or RGBA PNG (the simulator's screenshot), with the five row filters."""
    data = open(path, "rb").read()
    pos, chunks = 8, []
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8]); chunks.append((kind, data[pos + 8:pos + 8 + n])); pos += 12 + n
    w, h, depth, ctype = struct.unpack(">IIBB", dict(chunks)[b"IHDR"][:10])
    if depth != 8 or ctype not in (2, 6):
        raise ValueError("png depth %d colour type %d is not read here" % (depth, ctype))
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(b"".join(c for k, c in chunks if k == b"IDAT"))
    stride, rows, prev, i = w * bpp, [], bytearray(w * bpp), 0
    for _ in range(h):
        f, line = raw[i], bytearray(raw[i + 1:i + 1 + stride]); i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b, c = prev[x], (prev[x - bpp] if x >= bpp else 0)
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line); prev = line
    return w, h, lambda x, y: tuple(rows[min(max(int(y), 0), h - 1)][min(max(int(x), 0), w - 1) * bpp:min(max(int(x), 0), w - 1) * bpp + 3])


def screen_height(ground, state):
    """The screen's height in points, and which source gave it. 1: the frame's own state row (`rows iphone-frame.state`: `screen_h`, the
    app's window, the home area included; PhoneFrameFeature.swift:86); 2: the quick start's ground's box. Round r5 (run local8): the ground's
    MEASURED box is the safe area's (0, 62, 402, 778: it ends at 840 on an 874 screen), its drawing only reaches the screen's foot, so it comes
    second. Never the frame's device_h (the device, not the screen)."""
    sh = float(state.get("screen_h") or 0)
    if sh > 0:
        return sh, "the frame's screen_h (%.0f)" % sh
    if ground and ground["y"] + ground["h"] > 0:
        return ground["y"] + ground["h"], "the ground's box (%.0f; the frame's state row has no screen_h)" % (ground["y"] + ground["h"])
    return 0.0, "the ground is not measured and the frame's state row has no screen_h (a build before f068e507f?)"


GLOW_SCREENS = ("1", "3")
TIME = W + "sample.time.m1"                                       # step 3's first sample line's time (WelcomeSample, whooshAx)
INKS = {"light": ((0x1D, 0x1D, 0x1F), (0x6E, 0x6E, 0x73)), "dark": ((0xF2, 0xF2, 0xF5), (0xA1, 0xA1, 0xA8))}   # WhooshPalette.swift:17,19 label, secondaryLabel
SAT_MAX = 14        # a plain card ground or a grey/black word: the channels stay within this of each other
DOT_SAT = 40        # an aurora dot (blue, purple, pink, peach): its channels spread wider than this


# r8 R8.5 (the lead's ruling, 24 Nov): the most a row of step 6's band may spread across, a RECORDED READING, not a drawn size. Measured:
# the card's own soft shadow spreads 5 at most across a row (6 device runs of 43b05546b, build a75389db7, 24 Nov 2026: 4 and 5 on the Duo's
# rows 563.3 to 575.3, 5 on the phone's row 607.3); a blurred line of text inside the shadow spreads 9 (the mutant line-in-shadow); the first
# fault, the inbox's rows through the veil, spread 19 (device run of 21e8a6680, build 3696e8c5a, 24 Nov 2026). The limit, 6, stands between.
ROW_SPREAD_MAX = 6


def card_radius():
    """The quick start card's drawn corner radius (WelcomeMetrics.coachRadius, `.coach{border-radius:22px}` and `.addc`), read from the source."""
    m = re.search(r"static let coachRadius: CGFloat = ([0-9.]+)", open(os.path.join(FOLDER, "WelcomePhoneMetrics.swift"), encoding="utf-8").read())
    if not m:
        raise Unread("WelcomePhoneMetrics.swift: no coachRadius")
    return float(m.group(1))


def ground_plain(r):
    """r7 R5.2 (the lead's pictures of the plain phone, step 6: blurred lines of text on the ground under the Scan card) and r8 R8.4 (the lead,
    24 Nov, device run 3696e8c5a: the card's own soft shadow read as a thing showing through, spread 19 down the band): the ground between the
    card's foot and the foot's top on the app's own picture. Every ROW of the band (every 3 points down) is one colour ACROSS the card's foot,
    read every 3 points between its rounded corners: within ROW_SPREAD_MAX (6, r8 R8.5) in each channel. Going DOWN from the card's foot a row only gets lighter or stays:
    no channel more than 2 under the lightest row above it. A blurred line of text breaks one of the two; the shadow fading into the plain
    ground breaks neither. No size of the shadow is typed."""
    # r8 R8.2 (lead, 24 Nov: NOT JUDGED on all four device runs, "the Scan card None"): the case waits for the app's own served sign that the
    # Scan card has a box (FrameProbe's frame of `iphone-welcome.scan`, served since r8 R8.1), up to 2 s, as glow_read waits for the title;
    # the reads stop at the first frame served (never a blind sleep), and only after that wait does it say "not measured".
    scan_seen = r.wait(lambda: r.box(SCAN) is not None, True, secs=TITLE_SIGN_S)
    # r8 R8.4 (b) (Duo, run 3696e8c5a: Back read at x 131.3, y 552.0 while step 6's foot draws it at about x 16, y 593): step 5 to 6 cross-fades
    # the whole step (WelcomeSteps.swift:32-33), so for a moment the leaving coach card's Back (WelcomeCoach.swift:202, WelcomeKey's
    # `.whooshAx(control.ax)` at :247) and step 6's (WelcomeAccountViews.swift:60) both serve `iphone-welcome.back`, and FrameProbe keeps the
    # last reader that wrote (FrameProbe.swift:42). The case waits, up to 2 s, for the app's sign that the coach screen has left: the coach
    # card (`iphone-welcome.card`, drawn only by the coach screen) no longer measured; only then is the Back box step 6's own.
    left = r.wait(lambda: r.box(CARD) is None, True, secs=TITLE_SIGN_S)
    if not left:
        return None, "the coach card %r still measured %.0f s after step 6's arrival: the Back box %r may be the leaving step's" % (
            r.box(CARD), TITLE_SIGN_S, r.box(BACK))
    scan, back, place = r.box(SCAN), r.box(BACK), r.box(W + "step-of")
    if not (scan and back):
        return None, "the Scan card %r or the Back key %r not measured%s" % (scan, back, "" if scan_seen else
                                                                            " (the app served no box for the Scan card within %.0f s of step 6's arrival)" % TITLE_SIGN_S)
    # r8 R8.1: on a short screen ruling M2's fold starts the Scan card under the scroll's visible end (WelcomeFoldStack: off the screen); the
    # card whose foot stands over the ground is then the add card's last part above that end, as the app serves the parts (`fold_parts`)
    add = r.row(W + "add")
    end, foot, over = float(add.get("fold_end") or 0), scan["y"] + scan["h"], "the Scan card's foot"
    if end and scan["y"] >= end - 0.5:
        above = [(float(p["y"]) + float(p["h"]), p.get("name")) for p in add.get("fold_parts") or [] if float(p["y"]) + float(p["h"]) <= end + 0.5]
        if not above:
            return None, "the Scan card starts under the visible end (%.1f) and no part of the add card is served above it" % end
        foot, name = max(above)
        over = "the foot of the add card's %s (the Scan card starts under the visible end %.1f)" % (name, end)
    # the foot's top: its keys, or "Step 6 of 10" when it stands on its own line above them (WelcomeAccountFoot's narrow form)
    keys = min(back["y"], place["y"]) if place and place["y"] < back["y"] else back["y"]
    top, bottom = foot + 3, keys - 3
    if bottom - top < 6:
        return None, "no band of ground between %s (%.1f) and the foot (%.1f)" % (over, foot, keys)
    rad = card_radius()
    left_x, right_x = scan["x"] + rad, scan["x"] + scan["w"] - rad
    if right_x - left_x < 6:
        return None, "the card's foot between its corners is %.1f wide" % (right_x - left_x)
    w, h, px, per = r.pixels()
    rows, wide, darker, lightest, n, spreads = [], [], [], None, 0, []
    yy = top
    while yy <= bottom:
        cols = [px(int(x * per), int(yy * per)) for x in [left_x + 3 * i for i in range(int((right_x - left_x) / 3) + 1)]]
        n += len(cols)
        spread = [max(c[i] for c in cols) - min(c[i] for c in cols) for i in range(3)]
        mean = tuple(sum(c[i] for c in cols) / len(cols) for i in range(3))
        spreads.append((round(yy, 1), spread))
        if max(spread) > ROW_SPREAD_MAX:
            wide.append((round(yy, 1), spread))
        if lightest and any(mean[i] < lightest[i] - 2 for i in range(3)):
            darker.append((round(yy, 1), tuple(round(v) for v in mean), tuple(round(v) for v in lightest)))
        lightest = tuple(max(a, b) for a, b in zip(lightest, mean)) if lightest else mean
        rows.append((round(yy, 1), tuple(round(v) for v in mean)))
        yy += 3
    ok = not wide and not darker
    return (ok, "step 6's ground from y %.1f to %.1f (under %s, to the foot's top %.1f), %d rows, %d points, x %.1f to %.1f "
            "(the card's corners %.0f): rows wider than %d across %s; rows darker than the lightest above by more than 2 %s; rows (y, mean) %s%s" % (
                top, bottom, over, keys, len(rows), n, left_x, right_x, rad, ROW_SPREAD_MAX, wide or "none", darker or "none", rows[:3] + rows[-2:],
                "" if ok else "; every row's spread across (y, [r, g, b]) %s" % spreads))


TITLE_SIGN_S = 2.0   # r7 R5.1: the lead's bound for the app's sign that the card's title is measured


def glow_read(r, screen):
    """The app's own picture on `screen`: the card's ground at points where nothing is drawn (its inner corners, left of the title, its foot), and
    the title's box: no aurora colour may stand there (the owner's rule: no dot on a card or a word). The pixels come from the test phone's
    screenshot (the stand-in in --selftest); frames from FrameProbe, in window points; pixels per point from the device's height."""
    # r7 R5.1 (lead, round 5: NOT JUDGED in 3 of 6 runs, "title None: not measured", read at once on step 3's arrival): the case waits for
    # the app's own served sign that the card's title has a box (FrameProbe's frame of `iphone-welcome.title`), up to 2 s, then reads; it
    # judges the picture only once that box exists. Never a blind wait: the reads stop at the first frame served.
    title_seen = r.wait(lambda: r.box(W + "title") is not None, True, secs=TITLE_SIGN_S)
    card, title = r.box(WCARD if screen == "1" else CARD), r.box(W + "title")
    if not (card and title):
        return None, "card %r, title %r: not measured%s" % (card, title, "" if title_seen else
                                                             " (the app served no box for the card's title within %.0f s of the step's arrival)" % TITLE_SIGN_S)
    w, h, px, per = r.pixels()
    pts = [(card["x"] + 10, card["y"] + 10), (card["x"] + card["w"] - 10, card["y"] + 10), (card["x"] + 10, title["y"] + title["h"] / 2),
           (card["x"] + 10, card["y"] + card["h"] - 10)]
    ground = [px(x * per, y * per) for x, y in pts]
    tinted = [(round(x), round(y), c) for (x, y), c in zip(pts, ground) if max(c) - min(c) > SAT_MAX]
    dots = 0
    for yy in range(int(title["y"]), int(title["y"] + title["h"]), 2):
        for xx in range(int(title["x"]), int(title["x"] + title["w"]), 2):
            c = px(xx * per, yy * per)
            dots += max(c) - min(c) > DOT_SAT
    return (not tinted and dots == 0), "screen %s: card ground at %s; tinted %s; aurora pixels in the title's box: %d; screen height from %s" % (
        screen, [c for c in ground], tinted, dots, getattr(r, "screen_from", "?"))


def time_ink(r):
    """Step 3's first sample time on the app's own picture (round r4, point 6): the ink farthest from the card's ground (2 pt left of the time box,
    the Spacer's room) is the second ink (`.smp .s1l time{color:var(--ink2)}`), nearer to WhooshPalette.secondaryLabel than to .label."""
    b, which = r.box(TIME), TIME
    if not b:   # round 3: step 3's first line leaves for room on a short screen: the swiped line's time stands
        which = W + "sample.time.m2"
        b = r.box(which)
    if not b:
        return False, "%s and %s: not measured (no time box on step 3)" % (TIME, which)
    w, h, px, per = r.pixels()
    ground = px((b["x"] - 2) * per, (b["y"] + b["h"] / 2) * per)
    far, ink = -1, ground
    for yy in range(int(b["y"] * per), int((b["y"] + b["h"]) * per)):
        for xx in range(int(b["x"] * per), int((b["x"] + b["w"]) * per)):
            c = px(xx, yy)
            d = sum(abs(c[i] - ground[i]) for i in range(3))
            if d > far:
                far, ink = d, c
    scheme = "light" if sum(ground) > 3 * 128 else "dark"
    first, second = INKS[scheme]
    d1, d2 = (sum(abs(ink[i] - k[i]) for i in range(3)) for k in (first, second))
    return d2 < d1, "step 3's time %s: ink %s on the card's ground %s (%s): %.0f from the first ink %s, %.0f from the second %s" % (
        which, ink, ground, scheme, d1, first, d2, second)


def layout_cases(r):
    L = r.layout
    def fills():
        bad = []
        for sc in ("4", "5", "7", "8"):
            b = L.get(sc, {})
            st, sm, cd, gl = b.get(STAGE), b.get(SAMPLE), b.get(CARD), b.get(GLOW)
            if (b.get("scene") or {}).get("shown") is False:   # round 6 (a3418fc43, step 5): a scene absent by rule (steps 5, 8) has no sample to place
                if sm:
                    bad.append("%s: the scene served absent, yet its sample measured %r" % (sc, sm))
                continue
            if not (st and sm and cd and gl):
                bad.append("%s: stage %r sample %r card %r ground %r" % (sc, st, sm, cd, gl)); continue
            above = sm["y"] - st["y"]
            moved = bool((b.get("scene") or {}).get("moved"))   # round 3: a scene that gave room up sits right above the card (r18), the room above it free
            if not (sm["y"] + sm["h"] <= cd["y"] + 0.5 and (moved or above <= 24) and abs(gl["x"] - cd["x"]) <= 1 and abs(gl["y"] - cd["y"]) <= 1):
                bad.append("%s: room above the sample %.0f, sample ends %.0f, card at %.0f,%.0f, the dotted ground anchored at %.0f,%.0f" % (
                    sc, above, sm["y"] + sm["h"], cd["x"], cd["y"], gl["x"], gl["y"]))
        return not bad, "; ".join(bad) or "steps 4, 5, 7, 8: the sample at the stage's top, the dotted ground rising from behind the card"
    r.case("IP-quickstart-1.sample-fills", fills)
    def glow():
        got = [r.glow.get(sc) for sc in GLOW_SCREENS]
        if any(g is None for g in got):
            return None, "steps %s not pictured: %s" % (GLOW_SCREENS, r.glow)
        oks = [g[0] for g in got]
        return (None if None in oks else all(oks)), "; ".join(g[1] for g in got)
    r.case("IP-quickstart-1.glow-under-card", glow)
    def keys_whole():
        b = L.get("1", {})
        ks = {k: b.get(W + k) for k in ("skip", "continue")}
        if not all(ks.values()):
            return False, "step 1's keys measured: %s" % ks
        bad = ["%s %.0fx%.0f" % (k, f["w"], f["h"]) for k, f in ks.items() if f["w"] < f["h"]]
        return not bad, "step 1's keys hold their word on one line (each at least as wide as tall): %s" % (bad or ["%s %.0fx%.0f" % (k, f["w"], f["h"]) for k, f in ks.items()])
    r.case("IP-quickstart-1.keys-whole", keys_whole)
    def mark():
        b = L.get("1", {})
        icon, med = b.get(W + "mark.app-icon"), b.get(W + "mark.medallion")
        ok = icon is not None and med is None and abs(icon["w"] - MARK) <= 1 and abs(icon["h"] - MARK) <= 1
        return ok, "step 1's mark: the app's icon %s, the flapless medallion %s (the icon file missing from the bundle draws the medallion)" % (
            icon and "%.0fx%.0f" % (icon["w"], icon["h"]), med and "%.0fx%.0f" % (med["w"], med["h"]))
    r.case("IP-quickstart-1.mark-app-icon", mark)
    def title_gap():
        b = L.get("1", {})
        cd, ti = b.get(WCARD), b.get(W + "title")
        if not (cd and ti):
            return False, "card %r, title %r" % (cd, ti)
        top = ti["y"] - cd["y"]
        return abs(top - TITLE_TOP) <= 1.5, "\"Whoosh\"'s line starts %.1f under the card's top (drawn %d: 76 padding, 18 \"Welcome to\", 2 margin)" % (top, TITLE_TOP)
    r.case("IP-quickstart-1.title-gap", title_gap)
    def placed():
        plain, why = on_plain_phone(L)
        if not plain:
            return None, "step 1's card placement: " + why
        b = L.get("1", {})
        cd, ct = b.get(WCARD), b.get(W + "continue")
        if not (cd and ct):
            return False, "card %r, Continue %r" % (cd, ct)
        foot = cd["y"] + cd["h"] - (ct["y"] + ct["h"])
        return abs(cd["y"] - CARD_TOP) <= 1.5 and abs(foot - CARD_FOOT) <= 1.5, (
            "step 1's card: top %.1f from the screen's top (drawn %d), room under the keys %.1f (drawn %d)" % (cd["y"], CARD_TOP, foot, CARD_FOOT))
    r.case("IP-quickstart-1.card-placed", placed)
    def nodes():
        b = L.get("4", {})
        ns, cd = [b.get(W + "labels.rules"), b.get(W + "labels.model")], b.get(CARD)
        if "circles" in dropped(L, "4"):   # round 3: the circles left for room (r18 design): they must then be out of the tree
            return not any(ns), "step 4's circles left for room (scene dropped %s): nodes measured %s (none wanted)" % (dropped(L, "4"), ns)
        if not all(ns) or not cd:
            return False, "nodes %r, card %r" % (ns, cd)
        ok = all(n["h"] >= NODE_RING + 24 and n["w"] >= NODE_RING and n["y"] + n["h"] <= cd["y"] for n in ns) and abs(ns[0]["y"] - ns[1]["y"]) <= 1
        return ok, "step 4's two nodes (ring over its caption card): %s; the card starts %.0f" % (["%.0fx%.0f at %.0f" % (n["w"], n["h"], n["y"]) for n in ns], cd["y"])
    r.case("IP-quickstart-1.labels-nodes", nodes)
    def diagram():
        b = L.get("5", {})
        ph, mac, off, cd = b.get(W + "privacy.iphone"), b.get(W + "privacy.mac"), b.get(W + "privacy.off"), b.get(CARD)
        if (b.get("scene") or {}).get("shown") is False:
            return True, "step 5's scene absent for room (its card carries it); absent-unlisted judges its tree"
        if "chips" in dropped(L, "5"):   # round 3: the chips left for room: they must then be out of the tree, the devices above the card
            ok = off is None and bool(ph) and bool(cd) and ph["y"] + ph["h"] <= cd["y"] and (bool(mac) == (b.get("who") == "mac"))
            return ok, "step 5's chips left for room: This iPhone %r, the off parts %r (none wanted), card %r" % (ph, off, cd)
        if not (ph and off and cd):
            return False, "This iPhone %r, the off parts %r, card %r" % (ph, off, cd)
        paired = b.get("who") == "mac"
        ok = off["y"] >= ph["y"] + ph["h"] - 0.5 and off["y"] + off["h"] <= cd["y"] and ph["w"] >= 100 and (bool(mac) == paired)
        return ok, "This iPhone %.0fx%.0f at %.0f; the Mac's frame %s (sorting %r); the off parts at %.0f; the card %.0f" % (
            ph["w"], ph["h"], ph["y"], "drawn" if mac else "absent", b.get("who"), off["y"], cd["y"])
    r.case("IP-quickstart-1.privacy-diagram", diagram)
    def card_foot():
        bad, seen = [], []
        for sc in COACH_SCREENS:
            b = L.get(sc, {})
            cd, gr = b.get(CARD), b.get(GROUND)
            sh, src = screen_height(gr, b.get("state") or {})
            if not cd or sh <= 0:
                bad.append("%s: card %r, screen %s" % (sc, cd, src)); continue
            inset = sh - (cd["y"] + cd["h"])
            st = b.get("state") or {}
            seen.append("%s %.1f (%s)" % (sc, inset, src))
            if abs(inset - COACH_FOOT) > 2:   # what stood under the card: the frame's keyboard and its find field (PhoneFrameFeature.swift rows)
                seen.append("%s card %r; stage %r; controls %s; try %r; under the card: keyboard_y %r keyboard_h %r find_focus %r foot_lift %r" % (
                    sc, cd, b.get("stage_box"), b.get("controls"), {k: (b.get("try") or {}).get(k) for k in ("focused", "text")},
                    st.get("keyboard_y"), st.get("keyboard_h"), st.get("find_focus"), st.get("foot_lift")))
            if abs(inset - COACH_FOOT) > 2:
                bad.append("%s: %.1f" % (sc, inset))
        return not bad, "the coach card's foot above the screen's foot (drawn %d, tolerance 2) on steps %s: %s; off: %s" % (
            COACH_FOOT, ", ".join(COACH_SCREENS), seen, bad or "none")
    r.case("IP-quickstart-1.card-foot", card_foot)
    def picker_pitch():
        ps = [L.get("8", {}).get(p) for p in PILLS]
        if not all(ps):
            return False, "step 8's pills measured: %s" % dict(zip(PILLS, ps))
        cs = [p["y"] + p["h"] / 2 for p in ps]
        got = [cs[1] - cs[0], cs[2] - cs[1]]
        return all(abs(g - w) <= 2 for g, w in zip(got, PICKER_PITCH)), "step 8's three pills, centre to centre: %s (drawn %s, tolerance 2)" % (
            ["%.1f" % g for g in got], ["%.1f" % w for w in PICKER_PITCH])
    r.case("IP-quickstart-1.picker-pitch", picker_pitch)
    def tiles():
        # lead's ruling RA3 (24 Nov, picture s64-03, build 6560c668f): on the 402 by 874 phone the four tiles stand in two lines of two (Done and
        # Remind, then Compose and Search) on the opaque panel (ruling A) with the hints 16 apart (ruling Q5): the first line's top the drawn 330
        # plus the panel's 12, the second 446.6; each tile holds its name on one line and its hint, whole (the scene row's served words)
        plain, why = on_plain_phone(L)
        if not plain:
            return None, "step 3's tiles' top: " + why
        b = L.get("3", {})
        gone = dropped(L, "3")
        want = [] if "tiles" in gone else TILES[:2] if "tiles line 2" in gone else TILES
        if not want:
            return True, "step 3's tiles left for room (scene dropped %s)" % gone
        ts = [b.get(x) for x in want]
        if not all(ts):
            return False, "step 3's tiles measured: %s" % dict(zip(want, ts))
        bad = []
        lines = [ts[i:i + 2] for i in range(0, len(ts), 2)]
        for n, (line, top) in enumerate(zip(lines, RA3_TILE_TOPS)):
            if abs(line[0]["y"] - line[1]["y"]) > 0.5:
                bad.append("line %d: its two tiles' tops %.1f and %.1f differ" % (n + 1, line[0]["y"], line[1]["y"]))
            for f in line:
                if abs(f["y"] - top) > 1:
                    bad.append("line %d: a tile's top %.1f (ruled %.1f, within 1)" % (n + 1, f["y"], top))
        words = (b.get("scene") or {}).get("words")
        whole = []
        if not words:
            late = "the scene row serves no tile words: the names and hints not judged"
        else:
            late = ""
            for k, f in zip(want, ts):
                inn = [w for w in words if inside(w, f)]
                names = [w for w in inn if not str(w.get("name", "")).startswith("hint/")]
                hints = [w for w in inn if str(w.get("name", "")).startswith("hint/")]
                whole.append("%s: %d name, %d hint" % (k[len(W + "swipes.tile."):], len(names), len(hints)))
                if len(names) != 1 or len(hints) != 1:
                    bad.append("%s holds %d name(s) and %d hint(s) whole inside it (one each wanted)" % (k[len(W):], len(names), len(hints)))
                for w in names:
                    if w["h"] > LABEL_LINE + 1:
                        bad.append("%s's name %r on %.0f lines" % (k[len(W):], w.get("name"), w["h"] / LABEL_LINE))
        detail = "step 3's tiles (ruling RA3: two lines of two, tops %s, within 1): tops %s; %s; off %s%s" % (
            ["%.1f" % y for y in RA3_TILE_TOPS], ["%.1f" % f["y"] for f in ts], whole or "-", bad or "none", "; " + late if late else "")
        return (False if bad else (None if late else True)), detail
    r.case("IP-quickstart-1.swipe-tiles-placed", tiles)
    def labels_whole():
        bad, seen = [], []
        gone3, gone5 = dropped(L, "3"), dropped(L, "5")
        for k in [] if "tiles" in gone3 else ("Done", "Remind") if "tiles line 2" in gone3 else ("Done", "Remind", "Compose", "Search"):
            f = L.get("3", {}).get(W + "swipes.word." + k)
            if not f:
                bad.append("step 3 %s not measured" % k); continue
            seen.append("%s %.1f tall" % (k, f["h"]))
            if f["h"] > LABEL_LINE + 1:
                bad.append("step 3 %s on %.0f lines" % (k, f["h"] / LABEL_LINE))
        b5 = L.get("5", {})
        st = b5.get(STAGE)
        chips_here = "chips" not in gone5 and (b5.get("scene") or {}).get("shown") is not False
        for k in ("key", "relay") if chips_here else ():
            f = b5.get(W + "privacy.chip." + k)
            if not (f and st):
                bad.append("step 5 chip %s or the stage not measured" % k); continue
            seen.append("chip %s %.1f to %.1f in %.1f to %.1f" % (k, f["x"], f["x"] + f["w"], st["x"], st["x"] + st["w"]))
            if f["x"] < st["x"] - 0.5 or f["x"] + f["w"] > st["x"] + st["w"] + 0.5:
                bad.append("step 5 chip %s past the stage's edge (cut)" % k)
        return not bad, "labels whole: step 3's names one line each (%d), step 5's chips inside the stage: %s; off %s" % (LABEL_LINE, seen, bad or "none")
    r.case("IP-quickstart-1.labels-whole", labels_whole)
    def scenes_whole():
        bad, seen, late = [], [], []
        for sc in ("2", "3", "4", "5", "7", "8"):
            s = L.get(sc, {}).get("scene") or {}
            if not s:
                bad.append("%s: no scene row" % sc); continue
            if easing(L, sc):
                late.append(easing(L, sc)); continue
            drawn = drawn_h(s) * float(s.get("scale") or 0)
            seen.append("%s room %.1f drawn %.1f scale %.2f shown %r" % (sc, s.get("room") or 0, drawn_h(s), s.get("scale") or 0, s.get("shown")))
            if s.get("shown") and drawn > float(s.get("room") or 0) + 0.5:
                bad.append("%s cut (drawn %.1f in %.1f)" % (sc, drawn, s.get("room") or 0))
        return verdict(bad, late), "each coach step's scene whole in its room or absent: %s; off %s; not judged %s" % (seen, bad or "none", late or "none")
    r.case("IP-quickstart-1.scenes-whole", scenes_whole)
    def lessons_whole():
        bad, seen = [], []
        for sc, ids in sorted(LESSON.items()):
            b = L.get(sc, {})
            s, cd = b.get("scene") or {}, b.get(CARD)
            if s.get("shown") is False:
                bad.append("%s: the scene absent (its lesson gone)" % sc)
            for ax in ids:
                f = b.get(ax)
                if not (f and cd):
                    bad.append("%s %s not drawn" % (sc, ax.rsplit(".", 1)[1])); continue
                seen.append("%s %s %.1f to %.1f (card %.1f)" % (sc, ax.rsplit(".", 1)[1], f["y"], f["y"] + f["h"], cd["y"]))
                if f["y"] < -0.5 or f["y"] + f["h"] > cd["y"] + 0.5:
                    bad.append("%s %s cut or under the card" % (sc, ax.rsplit(".", 1)[1]))
            room, drawn, spare = float(s.get("room") or 0), float(s.get("need") or 0) * float(s.get("scale") or 0), float(s.get("spare") or 0)
            seen.append("%s scale %.2f, dropped %s, the card's body on the smallest step %r" % (sc, float(s.get("scale") or 0), s.get("dropped") or [], s.get("body_small")))
            if s.get("shown") is not False and float(s.get("scale") or 1) < SCENE_MIN_SCALE:
                bad.append("%s: the lesson drawn under %.1f (scale %.2f): the lead's fact to see" % (sc, SCENE_MIN_SCALE, float(s.get("scale") or 0)))
            if s.get("drop") and room - drawn >= spare:
                bad.append("%s: %.1f of empty room above the scene, where its last dropped part (%.1f) would stand" % (sc, room - drawn, spare))
        return not bad, "steps 2 to 4: the lesson part drawn whole above the card, nothing dropped that the room could hold: %s; off %s" % (seen, bad or "none")
    r.case("IP-quickstart-1.lessons-whole", lessons_whole)
    def absent_unlisted():
        bad = []
        for sc, ids in ABSENT_IDS.items():
            b = L.get(sc, {})
            if (b.get("scene") or {}).get("shown") is False:
                listed = [ax for ax in ids if b.get(ax)]
                if listed:
                    bad.append("%s: the scene absent yet %s measured (in the element list)" % (sc, listed))
        return not bad, "an absent scene has no element in the list (step 5 when its room cannot hold it): %s" % (bad or "none listed")
    r.case("IP-quickstart-1.absent-unlisted", absent_unlisted)
    def words_grounded():
        bad, seen, late = [], [], []
        for sc in TEXT_SCENES:
            s = L.get(sc, {}).get("scene") or {}
            if "grounds" not in s:
                raise Unread("step %s: the scene row serves no grounds (a build before r20)" % sc)
            if s.get("shown") is False:
                continue
            if easing(L, sc):
                late.append(easing(L, sc)); continue
            grounds, words = s.get("grounds") or [], s.get("words") or []
            if not words:
                bad.append("%s: the scene draws words and serves none%s" % (sc, held(s)))
            for w in words:
                if not any(inside(w, g) for g in grounds):
                    bad.append("%s: %r on no opaque ground" % (sc, w.get("name")))
            if s.get("foot_in_force") is False or ("foot_in_force" in s and s.get("bottom") is None):
                # round 6: the foot the app holds was laid out for another step or drop than the fit in force: not this screen's foot
                late.append("%s: the foot served is of step %r drop %r, the fit in force step %r drop %r" % (sc, s.get("foot_step"), s.get("foot_drop"), s.get("step"), s.get("drop")))
                continue
            clear = float(s.get("card_top") or 0) - float(s.get("bottom") or 0)
            seen.append("%s: %d words on %d grounds, foot %.1f, card %.1f, clear %.1f" % (sc, len(words), len(grounds), float(s.get("bottom") or 0), float(s.get("card_top") or 0), clear))
            if clear < SCENE_CLEAR - 0.5:
                bad.append("%s: the scene's foot %.1f above the card (the least %d)" % (sc, clear, SCENE_CLEAR))
        if not any("3:" in x and " 0 words" not in x for x in seen) and not (L.get("3", {}).get("scene") or {}).get("dropped"):
            bad.append("step 3 serves no tile words (the panel neither drawn nor dropped)")
        ok = False if bad else (None if late else True)
        return ok, "every scene word on an opaque ground, every scene %d or more above the card: %s; off %s; not judged %s" % (SCENE_CLEAR, seen, bad or "none", late or "none")
    r.case("IP-quickstart-1.scene-words-grounded", words_grounded)
    def parts_whole():
        bad, seen, late = [], [], []
        for sc in TEXT_SCENES:
            s = L.get(sc, {}).get("scene") or {}
            if "room_top" not in s:
                raise Unread("step %s: the scene row serves no room box (a build before r21)" % sc)
            if s.get("shown") is False:
                continue
            if easing(L, sc):
                late.append(easing(L, sc)); continue
            top, foot = max(float(s.get("clip_top", s["room_top"])), 0.0), float(s["room_bottom"])   # the stage's clip: its top margin holds the tag
            boxes = [("word", w) for w in s.get("words") or []] + [("ground", g) for g in s.get("grounds") or [] if g.get("name") != "wall"]
            if not boxes:
                bad.append("%s: no box served%s" % (sc, held(s)))
            for kind, b in boxes:
                if b["y"] < top - 0.5 or b["y"] + b["h"] > foot + 0.5:
                    bad.append("%s: %s %r at %.1f to %.1f, the room %.1f to %.1f" % (sc, kind, b.get("name"), b["y"], b["y"] + b["h"], top, foot))
            seen.append("%s: %d boxes in %.1f to %.1f" % (sc, len(boxes), top, foot))
        return verdict(bad, late), "every scene word and ground whole inside its room (never past the screen's top or the scene's foot): %s; off %s; not judged %s" % (seen, bad or "none", late or "none")
    r.case("IP-quickstart-1.scene-parts-whole", parts_whole)
    def never_under_min():
        bad, seen = [], []
        for sc in TEXT_SCENES:
            s = L.get(sc, {}).get("scene") or {}
            if "scale" not in s:
                raise Unread("step %s: no scene row" % sc)
            seen.append("%s scale %.2f shown %r" % (sc, float(s.get("scale") or 0), s.get("shown")))
            if s.get("shown") is not False and not s.get("fill") and float(s.get("scale") or 0) < SCENE_MIN_SCALE - 0.005:
                bad.append("%s drawn at %.2f (the least %.1f)" % (sc, float(s.get("scale") or 0), SCENE_MIN_SCALE))
        return not bad, "no scene drawn under %.1f (ruling Q7; steps 5 and 8 leave whole, steps 2, 3, 4, 7 are the lead's to see): %s; off %s" % (SCENE_MIN_SCALE, seen, bad or "none")
    r.case("IP-quickstart-1.scene-never-under-min", never_under_min)
    def own_parts():
        # the walk reaches steps 2 to 9 on a FIRST PASS (Continue from step 1; walk_cases' at()): each step's row read then
        bad, seen, late = [], [], []
        for sc in TEXT_SCENES:
            s = L.get(sc, {}).get("scene") or {}
            if "dropped" not in s:
                raise Unread("step %s: no scene row" % sc)
            if easing(L, sc):
                late.append(easing(L, sc)); continue
            foreign = [d for d in s.get("dropped") or [] if d not in OWNED_PARTS.get(sc, ())]
            seen.append("%s dropped %s" % (sc, s.get("dropped") or []))
            if foreign:
                bad.append("%s drops %s, parts it does not own" % (sc, foreign))
            room, need, scale = float(s.get("room") or 0), drawn_h(s), float(s.get("scale") or 0)
            if s.get("shown") is not False and not s.get("fill") and scale >= 0.999 and need > room + 0.5:
                bad.append("%s shown at 1.0 with its height %.1f above its room %.1f" % (sc, need, room))
        return verdict(bad, late), "first pass: each step drops only its own parts, none shown whole above its room: %s; off %s; not judged %s" % (seen, bad or "none", late or "none")
    r.case("IP-quickstart-1.scene-parts-own-step", own_parts)
    def row_in_force():
        # Round 6 (RED 1, builds a3418fc43 and 6560c668f): step 5's row said "scale 1, shown True" at room 167.4 while the screen drew no scene.
        # The row must be the fit the screen draws: taken for the step on screen, its height drawn inside its room, a foot of that same layout.
        bad, seen, late = [], [], []
        for sc in TEXT_SCENES:
            b = L.get(sc, {})
            s = b.get("scene") or {}
            if "step" not in s:
                raise Unread("step %s: the scene row names no step (a build before r26)" % sc)
            room, need, scale = float(s.get("room") or 0), float(s.get("need") or 0), float(s.get("scale") or 0)
            seen.append("%s: row step %r, shown %r, %.1f (laid out at drop %r) x %.2f in %.1f at drop %r, foot in force %r" % (
                sc, s.get("step"), s.get("shown"), need, s.get("need_drop"), scale, room, s.get("drop"), s.get("foot_in_force")))
            if s.get("step") != b.get("n"):
                bad.append("%s: the row's fit is step %r's, the screen is step %r" % (sc, s.get("step"), b.get("n")))
            if easing(L, sc):
                late.append(easing(L, sc)); continue
            if "drawn_h" in s:   # round 3: the fit's own height at its drop (the row's `need` is the height of the drop it was laid out at)
                need = drawn_h(s)
            if s.get("shown") and sc != "8a":
                if "drawn_h" not in s and s.get("need_drop") != s.get("drop"):   # the height of another drop: the layout of this drop not read yet
                    late.append("%s: height laid out at drop %r, the fit at drop %r" % (sc, s.get("need_drop"), s.get("drop")))
                elif need * scale > room + 0.5:
                    bad.append("%s: served shown at %.2f, %.1f high in %.1f (a fit no pass of this room draws)" % (sc, scale, need * scale, room))
            if s.get("shown") is False and (s.get("words") or s.get("grounds") or s.get("bottom") is not None):
                bad.append("%s: served absent, yet with boxes or a foot" % sc)
            # round 2 (23c4ecfa3): a shown scene's foot past its room or under the least clear above the card (step 4: 324.9 under a room ending
            # 308.0, the card at 324.0); a step whose box log holds its boxes only at another drop than the fit in force (step 3: {'3/0': 23} at drop 2)
            if s.get("shown") and not s.get("fill") and s.get("foot_in_force") and s.get("bottom") is not None:
                foot = float(s["bottom"])
                if foot > float(s.get("room_bottom") or 0) + 0.5:
                    bad.append("%s: the foot %.1f past the room's foot %.1f" % (sc, foot, float(s.get("room_bottom") or 0)))
                if float(s.get("card_top") or 0) - foot < SCENE_CLEAR - 0.5:
                    bad.append("%s: the foot %.1f, %.1f above the card (the least %d)" % (sc, foot, float(s.get("card_top") or 0) - foot, SCENE_CLEAR))
            held_here = {k: v for k, v in (s.get("boxes_held") or {}).items() if str(k).split("/")[0] == str(s.get("step"))}
            if s.get("shown") and not (s.get("words") or s.get("grounds")) and held_here and "%s/%s" % (s.get("step"), s.get("drop")) not in held_here:
                bad.append("%s: no box served, the log holds this step's boxes only at %s, the fit in force at drop %r" % (sc, sorted(held_here), s.get("drop")))
        ok = False if bad else (None if late else True)
        return ok, "each coach step's served fit is the one drawn on that screen: %s; off %s; not judged %s" % (seen, bad or "none", late or "none")
    r.case("IP-quickstart-1.scene-row-in-force", row_in_force)
    def hints_apart():
        s = L.get("3", {}).get("scene") or {}
        if "words" not in s:
            raise Unread("step 3: the scene row serves no words")
        words = s.get("words") or []
        hints = [w for w in words if str(w.get("name", "")).startswith("hint/")] or [w for w in words if w["h"] < LABEL_LINE - 1]
        pairs = []
        for a in hints:
            for b in hints:
                if a is not b and abs(a["y"] - b["y"]) < 1 and a["x"] < b["x"]:
                    pairs.append((a, b, b["x"] - (a["x"] + a["w"])))
        if not pairs:
            return None, "step 3: no two hints side by side (served %d hints)" % len(hints)
        bad = ["%r and %r %.1f apart" % (a.get("name"), b.get("name"), g) for a, b, g in pairs if g < HINT_APART - 0.5]
        return not bad, "step 3: hints side by side at least %d apart: %s; off %s" % (HINT_APART, ["%.1f" % g for _, _, g in pairs], bad or "none")
    r.case("IP-quickstart-1.tile-hints-apart", hints_apart)
    def labels_whole8():
        b, bad, forms = L.get("8", {}), [], []
        for p in PILLS:
            lab, pill = b.get(p + ".label"), b.get(p)
            if not (lab and pill):
                bad.append("%s: name or pill not measured" % p[len(W):]); continue
            if lab["h"] > SUBHEAD_LINE + 1:
                bad.append("%s: the name on %.0f lines (%.1f tall)" % (p[len(W):], lab["h"] / SUBHEAD_LINE, lab["h"]))
            forms.append(pill["y"] >= lab["y"] + lab["h"] - 1)
        if len(set(forms)) > 1:
            bad.append("the rows not in one form (pill under its name: %s)" % forms)
        return not bad, "step 8: each row's name one line, the three rows in one form (under: %s); off %s" % (forms, bad or "none")
    r.case("IP-quickstart-1.replies-labels-whole", labels_whole8)
    def go_wide():
        b = L.get("8a", {})
        back, go = b.get(BACK), b.get(ALLOW)
        quiet = b.get(NOT_NOW) or b.get(SKIP)
        if not (back and go and quiet):
            return False, "step 9's keys not measured: back %s, quiet %s, go %s" % (back, quiet, go)
        if go["y"] < back["y"] + back["h"] - 1:
            return True, "step 9: the three keys on one line"
        span = quiet["x"] + quiet["w"] - back["x"]
        return go["w"] >= span - 1, "step 9: the main key alone on the lower line, %.1f wide, the line above spans %.1f" % (go["w"], span)
    r.case("IP-quickstart-1.go-key-wide", go_wide)
    def days_as_inbox():
        bad, seen = [], []
        for sc in ("2", "3", "4"):
            b = L.get(sc, {})
            if "samples" not in b:
                raise Unread("step %s: %s" % (sc, b.get("samples_error", "not reached")))
            tabs = {t.get("id"): t.get("title") for t in b.get("tabs") or []}
            for x in b["samples"]:
                seen.append("%s %s %r -> %r (inbox %r)" % (sc, x.get("id"), x.get("written"), x.get("day"), x.get("inbox_day")))
                if x.get("day") != x.get("inbox_day"):
                    bad.append("%s %s day %r, the inbox's %r" % (sc, x.get("id"), x.get("day"), x.get("inbox_day")))
                if not str(x.get("language", "")).startswith("en") and x.get("day") in ENGLISH_DAYS:
                    bad.append("%s %s: %r on a %s run" % (sc, x.get("id"), x.get("day"), x.get("language")))
                if x.get("chip_tab"):
                    inbox = tabs.get(x["chip_tab"], x.get("inbox_tab"))
                    seen.append("%s chip %r (inbox tab %r)" % (sc, x.get("chip"), inbox))
                    if x.get("chip") != inbox:
                        bad.append("%s chip %r, the inbox's tab %r" % (sc, x.get("chip"), inbox))
        if not any("chip" in x for x in seen):
            bad.append("step 4 served no built-in chip")
        return not bad, "the sample lines' day and built-in chip as the inbox serves them: %s; off %s" % (seen, bad or "none")
    r.case("IP-quickstart-1.sample-days-as-inbox", days_as_inbox)
    def scards():
        plain, why = on_plain_phone(L)
        if not plain:
            return None, "the sample cards' drawn places: " + why
        bad, seen = [], []
        for sc, ids in sorted(SCARDS.items()):
            b = L.get(sc, {})
            for i, (top, bottom) in zip(ids, DRAWN_SCARDS[sc]):
                if {("3", "m1"): "row 1", ("3", "m3"): "row 3", ("4", "m4"): "row 2"}.get((sc, i)) in dropped(L, sc):
                    continue   # a line that left for room
                f = b.get(W + "sample-card." + i)
                if not f:
                    bad.append("%s %s not measured" % (sc, i)); continue
                seen.append("%s %s %.1f-%.1f (drawn %d-%d)" % (sc, i, f["y"], f["y"] + f["h"], top, bottom))
                if abs(f["y"] - top) > 1 or abs(f["y"] + f["h"] - bottom) > 1:
                    bad.append("%s %s" % (sc, i))
        return not bad, "the sample cards of steps 3 and 4, top and foot within 1: %s; off %s" % (seen, bad or "none")
    r.case("IP-quickstart-1.sample-cards-placed", scards)
    def coach_tops():
        plain, why = on_plain_phone(L)
        if not plain:
            return None, "the coach card's drawn tops: " + why
        bad, seen = [], []
        for sc, top in sorted(DRAWN_CARD_TOP.items()):
            f = L.get(sc, {}).get(CARD)
            if not f:
                bad.append("%s not measured" % sc); continue
            seen.append("%s %.1f (drawn %.1f)" % (sc, f["y"], top))
            if abs(f["y"] - top) > 1:
                bad.append(sc)
        return not bad, "the coach card's top on steps 4, 7, 8, its foot at the drawn 848: %s; off %s" % (seen, bad or "none")
    r.case("IP-quickstart-1.coach-card-height", coach_tops)
    r.case("IP-quickstart-1.sample-time-ink", lambda: getattr(r, "time", None) or (None, "step 3 was not reached"))


def try_cases(r):
    """Step 2's try-it (round 12): the field takes a word and finds the sample line it MEANS, in the Mac's words; a word with no match says so;
    the clear key empties it. Read on the app's own row and on the words on screen."""
    c = r.ctl
    rest = [x["ax"] for x in c.rows(W + "controls")]
    r.tap(TRY_FIELD)
    focused = r.wait(lambda: r.row(W + "try").get("focused"), True)
    c.type("boat")
    hit = r.wait(lambda: r.row(W + "try").get("found_sender"), "Sailing club")
    t = r.row(W + "try")
    shown = r.words()
    chip = r.box(W + "try.line")
    r.case("IP-quickstart-1.found-chip-height", lambda: (chip is not None and abs(chip["h"] - DRAWN_FOUND_H) <= 1,
                                                         "step 2's \"Found by meaning\" chip %s tall (drawn %d, within 1): the results under it stand where drawn" % (
                                                             "%.1f" % chip["h"] if chip else "not measured", DRAWN_FOUND_H)))
    r.case("IP-quickstart-1.try-it", lambda: (focused is True and hit == "Sailing club" and t.get("line") == "Found by meaning: boat \u2248 Sailing club"
                                               and t.get("line") in shown and "Try it: type a word." in shown,
                                               "focused %r, found %r, line %r, on screen %r" % (focused, hit, t.get("line"), t.get("line") in shown)))
    r.tap(TRY_CLEAR)
    empty = r.wait(lambda: r.row(W + "try").get("text"), "")
    c.type("zq")
    miss = r.wait(lambda: (r.row(W + "try").get("line") or "").startswith("No sample line matches"), True)
    r.case("IP-quickstart-1.try-it-clear-and-miss", lambda: (empty == "" and miss is True and r.row(W + "try").get("found_id") == "",
                                                              "after Clear %r; a word that means nothing: %r" % (empty, r.row(W + "try").get("line"))))
    # Round 4, ruling S1 (the owner's picture of 08:22: 'No sample line matches “sea”' above two lines that read as results): while the
    # no-match sentence stands, no sample line is drawn under it (the row's served lines, and no sample card measured)
    miss_row = r.row(W + "try")
    # round 5 (8d95521bb, plain phone: lines served [] yet m13, m4, m2 measured at once): the lines leave on the stage's own ease; the case
    # reads the cards until none is measured, inside the bound (still drawn then: FAIL)
    measured = lambda: [i for i in ("m13", "m4", "m2") if r.box(W + "sample-card." + i)]
    drawn = r.wait(measured, [])
    r.case("IP-quickstart-1.try-no-match-shows-no-line", lambda: (
        str(miss_row.get("line") or "").startswith("No sample line matches") and not drawn and miss_row.get("lines", []) == [],
        "the sentence %r; lines served %r; sample cards measured %s (none wanted)" % (miss_row.get("line"), miss_row.get("lines"), drawn or "none")))
    # ruling S2: "sea" and "ocean" find the Sailing club; "sea" as a whole word: "search" and "season" find nothing
    def typed(word, want_id):
        c.click(TRY_CLEAR)
        r.wait(lambda: r.row(W + "try").get("text"), "")
        c.type(word)
        r.wait(lambda: r.row(W + "try").get("text"), word)
        r.wait(lambda: r.row(W + "try").get("found_id"), want_id)
        return r.row(W + "try")
    sea, ocean = typed("sea", "m13"), typed("ocean", "m13")
    r.case("IP-quickstart-1.try-sea-finds-sailing", lambda: (sea.get("found_id") == "m13" and ocean.get("found_id") == "m13" and sea.get("found_sender") == "Sailing club",
                                                              "\"sea\" finds %r (%r), \"ocean\" finds %r: the Sailing club wanted" % (sea.get("found_id"), sea.get("line"), ocean.get("found_id"))))
    search, season = typed("search", ""), typed("season", "")
    # r7 ruling B1: every related word of a line finds that line; a word that holds a rule word inside it finds nothing
    missed = []
    for want_id, words in RELATED.items():
        for word in words:
            got = typed(word, want_id).get("found_id")
            if got != want_id:
                missed.append("%s found %r (want %s)" % (word, got, want_id))
    inside = []
    for word in NOT_RELATED:
        got = typed(word, "").get("found_id")
        if got:
            inside.append("%s found %s" % (word, got))
    # r7 R5.3 (the lead's picture of "yacht": the Sailing club selected, the host's invoice and the logo files under it): when a word finds a
    # line, that line alone stands under the sentence (served lines, and no other sample card measured once they have left); the other lines
    # come back when the field is empty
    yacht = typed("yacht", "m13")
    others = r.wait(lambda: [i for i in ("m4", "m2") if r.box(W + "sample-card." + i)], [])
    c.click(TRY_CLEAR)
    back = r.wait(lambda: len(r.row(W + "try").get("lines") or []) > 1, True)
    back_lines = r.row(W + "try").get("lines")
    r.case("IP-quickstart-1.try-match-shows-the-found-line-alone", lambda: (
        yacht.get("found_id") == "m13" and yacht.get("lines") == ["m13"] and not others and back is True,
        "\"yacht\" finds %r; lines served %r, other sample cards measured %s (none wanted); the field emptied: lines %r" % (
            yacht.get("found_id"), yacht.get("lines"), others or "none", back_lines)))
    n_related = sum(len(w) for w in RELATED.values())
    r.case("IP-quickstart-1.try-related-words-find-their-line", lambda: (not missed, "%d related words over %d lines; missed: %s" % (
        n_related, len(RELATED), "; ".join(missed) or "none")))
    r.case("IP-quickstart-1.try-related-words-are-whole-words", lambda: (not inside, "%d words holding a rule word inside them; found a line: %s" % (
        len(NOT_RELATED), "; ".join(inside) or "none")))
    r.case("IP-quickstart-1.try-search-finds-nothing", lambda: (
        all(x.get("found_id") == "" and str(x.get("line") or "").startswith("No sample line matches") for x in (search, season)),
        "\"search\" finds %r (%r), \"season\" finds %r: nothing wanted (sea is a whole word)" % (search.get("found_id"), search.get("line"), season.get("found_id"))))
    c.click(TRY_CLEAR)
    typing = [x["ax"] for x in c.rows(W + "controls")]
    r.tap(TRY_DONE)
    after = r.wait(lambda: NEXT in [x["ax"] for x in c.rows(W + "controls")], True)
    c.type("boat")                                                # the field takes the word (and the focus), then Done: a word in the field at rest
    r.wait(lambda: r.row(W + "try").get("focused"), True)
    c.click(TRY_DONE)
    r.wait(lambda: r.row(W + "try").get("focused"), False)
    done_rest = [x["ax"] for x in c.rows(W + "controls")]
    word_kept = r.row(W + "try").get("text")
    # back to the walk's state, each tap after the last one landed (round r8, run local20: a Done sent before the field's focus had
    # landed "did nothing", and a field left holding the focus spoils the walk's later typing): the field empty, at rest, Continue drawn
    c.click(TRY_FIELD)
    r.wait(lambda: r.row(W + "try").get("focused"), True)
    c.click(TRY_CLEAR)
    r.wait(lambda: r.row(W + "try").get("text"), "")
    c.click(TRY_DONE)
    r.wait(lambda: r.row(W + "try").get("focused"), False)
    rested = r.wait(lambda: NEXT in [x["ax"] for x in c.rows(W + "controls")], True)
    r.case("IP-quickstart-1.try-clear-only-typing", lambda: (TRY_CLEAR not in rest and word_kept == "boat" and TRY_CLEAR not in done_rest and rested is True,
                                                             "the clear key while the field rests: before the tap %r; after Done with %r in the field %r; "
                                                             "the field back at rest with Continue drawn %r" % (TRY_CLEAR in rest, word_kept, TRY_CLEAR in done_rest, rested)))
    r.case("IP-quickstart-1.try-card-aside", lambda: (TRY_DONE in typing and not any(k in typing for k in (BACK, SKIP, NEXT)) and after is True,
                                                       "while typing the controls are %s (no Back, Skip, Continue; a Done); after Done, Continue is back: %r" % (typing, after)))


def ai_cases(r):
    """Step 7's values from real state (round 12): Sorting "Ready" with a paired Mac's model (the test engine's setting), the search model's own
    state (Ready, or the Download model key, whose tap starts the store's download: the state moves off notDownloaded), and writing's word."""
    c = r.ctl
    v = {x.get("need"): x for x in c.rows(W + "ai")}
    sorting, search, writing = v.get("sorting", {}), v.get("search", {}), v.get("writing", {})
    before = search.get("meaning_state")
    moved = None
    if search.get("key"):
        r.tap(DOWNLOAD)
        moved = r.wait(lambda: ({x.get("need"): x for x in c.rows(W + "ai")}.get("search") or {}).get("meaning_state") != "notDownloaded", True)
    ok_search = (search.get("word") == "Ready" and not search.get("key")) if before == "ready" else (bool(search.get("key")) and moved is True)
    r.case("IP-quickstart-1.ai-values", lambda: (sorting.get("word") == "Ready" and ok_search and bool(writing.get("word")),
                                                  "sorting %r; search model %r, word %r, key %r, moved after the tap %r; writing %r" % (
                                                      sorting.get("word"), before, search.get("word"), search.get("key"), moved, writing.get("word"))))
    # r7 ruling A2: the search row shows ONE state: while the model downloads, the download's line only; "Not on this iPhone yet" only while
    # nothing downloads. Judged on the state the phone is in after the tap, from the app's own row and the words on screen.
    state = (r.row(W + "sorting") or {}).get("meaning_state")
    on = r.words()
    loading = [x for x in on if x.startswith("Downloading")]   # "Downloading…" before any byte, then "Downloading <got> of <all>"
    not_yet = [x for x in on if x.startswith("Not on this iPhone yet")]
    if state == "downloading":
        one = bool(loading) and not not_yet
    elif state in ("notDownloaded", "failed"):
        one = bool(not_yet) and not loading
    else:
        one = not not_yet and not loading
    r.case("IP-quickstart-1.ai-search-line-one-state", lambda: (state is not None and one,
                                                                 "search model %r: download lines %s, not-yet lines %s (one state wanted)" % (state, loading, not_yet)))
    # r7 ruling A3: the three rows of the list, so their dividers (each row's top hairline, as wide as its row), have one length
    rows = {n: r.box(W + "ai.row." + n) for n in ("sorting", "search", "writing")}
    widths = {n: (round(b["w"], 1) if b else None) for n, b in rows.items()}
    r.case("IP-quickstart-1.ai-dividers-one-length", lambda: (all(widths.values()) and max(widths.values()) - min(widths.values()) <= 0.5,
                                                              "the rows' widths %s (one length within 0.5 wanted; None: the row is not measured)" % widths))


def replies_cases(r):
    """Step 8's three pills (round 12): each opens its options in place; an option sets the Mac's own choice (RepliesStepModel) and closes them."""
    picks = [("draft", "auto", "Automatically"), ("search", "inbox", "Inbox only"), ("voice", "300", "My last 300 messages")]
    seen = []
    for choice, opt, words in picks:
        r.tap(W + "replies." + choice)
        opened = r.wait(lambda: r.row(W + "replies").get("open"), choice)
        r.tap(W + "replies.%s.%s" % (choice, opt))
        got = r.wait(lambda: str(r.row(W + "replies").get(choice)), opt)
        row = r.row(W + "replies")
        seen.append((choice, opened == choice, got == opt and row.get("open") == "" and words in (row.get("values") or [])))
    r.case("IP-quickstart-1.replies-pickers", lambda: (all(o and p for _, o, p in seen), "pill opened, option set and shown: %s" % seen))


def screen6_cases(r):
    """Screen 6 on the fixture launch: focus moves with the taps, Manual setup opens and closes (the add itself is IP-quickstart-3, real engine)."""
    c = r.ctl
    # r7 C1.3 (lead, round 4): the case names its own sequence: the focus served before the taps, each tap's answer (a refused tap lands in
    # r.refused, which the line now prints), and the served focus every 0.1 s over the first second after the tap on the password field
    before = r.row(W + "add").get("focus")
    refused0 = len(r.refused) if hasattr(r, "refused") else len(c.refused)
    r.tap(ADDRESS)
    r.tap(PASSWORD)
    t0 = r.clock.now()
    first = []
    for _ in range(10):
        first.append((round(r.clock.now() - t0, 1), r.row(W + "add").get("focus")))
        r.clock.sleep(STEP_S)
    answers = c.refused[refused0:] or ["both taps answered ok"]
    # round 6 (a3418fc43: "focus 'address'", read at once after the tap): the verdict waits on the app's own served focus, up to WAIT_S. There:
    # "password" passes; still on the field tapped before ("address") is wrong (FAIL); no field yet ("") is late (not judged)
    # the same 5 s bound from the tap as before: the first second of reads counts inside it (never a longer wait)
    focus = r.wait(lambda: r.row(W + "add").get("focus"), "password", secs=max(0.0, WAIT_S - (r.clock.now() - t0)))
    # the time to the first served 'password' (inside the first second when it came there), not the second the timeline itself took
    took = next((s for s, f in first if f == "password"), r.clock.now() - t0) if focus == "password" else r.clock.now() - t0
    seq = "; focus before the taps %r; taps: %s; served focus over the first second %s" % (before, answers, first)
    r.case("IP-quickstart-1.fields-take-focus", lambda: (True if focus == "password" else (None if not focus else False),
                                                         "focus %r %.1f s after the tap on the password field (bound %.1f s)%s%s" % (
                                                             focus, took, WAIT_S, "" if focus == "password" else " : late, no field holds the focus" if not focus else " : wrong field", seq)))
    up = r.wait(lambda: r.row(W + "add").get("editing"), True)   # the tap moves the model's focus, the card's field follows (WelcomeAddCard)
    c.click(W + "test-keyboard-down")
    down = r.wait(lambda: r.row(W + "add").get("editing"), False)
    r.case("IP-quickstart-1.keyboard-door", lambda: (None, "the field's tap raised no keyboard on this launch (editing %r): the door has nothing to close" % up) if up is not True else
           (down is False, "a field holds the keyboard (editing %r); after the test door: %r (drawing 6b's picture, the keyboard down)" % (up, down)))
    r.tap(MANUAL)
    opened = r.wait(lambda: r.row(W + "add").get("manual_open"), True)
    r.tap(MANUAL)
    closed = r.wait(lambda: r.row(W + "add").get("manual_open"), False)
    r.case("IP-quickstart-1.manual-opens", lambda: (opened is True and closed is False, "manual_open after one tap %r, after two %r" % (opened, closed)))
    reset_case(r)
    microsoft_case(r)
    oauth_case(r)
    provider_cases(r)   # unit PP1


OWN_DOMAIN = "person@fernhill-works.example.test"   # the test engine's own-domain record that answers Microsoft 365 (checks/phonesignin-check.py:85)
OAUTH_BOX = W + "add.oauth-box"
ADD_GAP = 12                                         # brand.css:64 `.addc .hint{margin:0 0 12px}`: the card's gap over Continue (`.btn`'s 6 collapses into it)


def fold_read(r, state):
    """Ruling M2: at rest, no part of the add card crosses the scroll's visible end (the foot bar's top). The app's served parts and end; a
    build before round 4: the measured keys and links against the foot's keys."""
    row = r.row(W + "add")
    if "fold_parts" in row and row.get("fold_end"):
        end, parts, src = float(row["fold_end"]), [(p["name"], float(p["y"]), float(p["h"])) for p in row["fold_parts"]], "served"
    else:
        keys = [b for b in (r.box(BACK), r.box(SKIP)) if b]
        end = min(b["y"] for b in keys) - 8 if keys else 0.0      # the foot's own 8 over its keys (WelcomeAccountViews `.padding(.vertical, s8)`)
        parts = [(ax[len(W):], b["y"], b["h"]) for ax, b in ((ax, r.box(ax)) for ax in (ADD_GO, MANUAL, SCAN, W + "add.oauth.sign-in", W + "add.oauth.own-id")) if b]
        src = "measured"
    cut = ["%s %.1f to %.1f" % (n, y, y + h) for n, y, h in parts if h > 0 and y < end - 0.5 and y + h > end + 0.5]
    return cut, "%s (%s, the visible end %.1f): %s" % (state, src, end, ["%s %.0f+%.0f" % (n, y, h) for n, y, h in parts])


def microsoft_case(r):
    """Round 4, ruling M1 (the owner's picture of 08:23): a Microsoft address found with Whoosh's own registration in use: one main key
    "Sign in with Microsoft" in Continue's place, the plain sentence over it, the own-ID link under it, Manual setup last; no password field,
    no Keychain line, no app-ID block, no small Sign in. Ruling M2 read at rest on the plain form and in this state."""
    c = r.ctl
    c.click(W + "test-keyboard-down")
    r.wait(lambda: r.row(W + "add").get("editing"), False)
    plain = fold_read(r, "the plain form")
    try:
        c.send("fixture", "default-client", "set")
    except Exception as e:      # noqa: BLE001
        r.cases.append(("IP-quickstart-1.add-microsoft-one-key", "NOT JUDGED", "fixture default-client set refused: %s" % e))
        return
    r.tap(ADDRESS)
    c.type(OWN_DOMAIN)
    c.click(W + "test-keyboard-down")
    r.wait(lambda: r.row(W + "add").get("editing"), False)
    c.click(ADD_GO)
    stage = r.wait(lambda: r.row(W + "add").get("stage"), "summary", ADD_WAIT_S)
    r.wait(lambda: r.row(W + "add").get("microsoft_one_key"), True)
    row = r.row(W + "add")
    parts = {p["name"]: p for p in row.get("fold_parts") or []}
    key, block = r.box(W + "add.oauth.sign-in"), r.box(OAUTH_BOX)
    one = fold_read(r, "the one-key form")
    try:
        c.send("fixture", "reset")
    except Exception:           # noqa: BLE001
        pass
    r.wait(lambda: r.row(W + "add").get("address"), "")
    def judge():
        bad = []
        if row.get("microsoft_one_key") is not True:
            bad.append("the one-key form not served (stage %r, microsoft_one_key %r)" % (stage, row.get("microsoft_one_key")))
        for gone in ("password", "password-caption", "keychain", "oauth", "continue"):
            if gone in parts:
                bad.append("%s drawn" % gone)
        if block:
            bad.append("the app-ID block drawn %r" % block)
        order = ["email", "ms-line", "sign-in", "own-id", "manual"]
        ys = [parts[n]["y"] if n in parts else None for n in order]
        if None in ys or ys != sorted(ys):
            bad.append("order by y %s (wanted %s)" % (list(zip(order, ys)), order))
        if not key or key["w"] < 200:
            bad.append("the main key %r (Continue's width wanted, not the small Sign in)" % key)
        if row.get("main_key") != "Sign in with Microsoft":
            bad.append("the main key reads %r" % row.get("main_key"))
        if row.get("ms_line") != "Microsoft no longer accepts passwords for mail. Sign in on Microsoft\u2019s page.":
            bad.append("the sentence %r" % row.get("ms_line"))
        return not bad, "the one-key form: parts %s; the main key %r reads %r; off %s" % (sorted(parts, key=lambda n: parts[n]["y"]), key, row.get("main_key"), bad or "none")
    r.case("IP-quickstart-1.add-microsoft-one-key", judge)
    r.case("IP-quickstart-1.add-card-nothing-cut-at-rest", lambda: (not plain[0] and not one[0],
                                                                    "no part of the card crosses the visible end at rest: %s; %s; cut %s" % (plain[1], one[1], plain[0] + one[0] or "none")))


PV = W + "add.provider."                             # unit PP1: the provider's controls (WelcomeProviderPick.swift)
PV_MICROSOFT = "person@outlook.com"                  # a recorded domain of the test engine (FixtureAddAccount.swift), as phonesignin-check's
PV_ROWS = ["Microsoft 365 or Outlook", "Google", "iCloud", "Yahoo", "Fastmail", "Another provider"]   # the drawing's order (build.mjs:35)
PV_GOOGLE_PAGE = "https://myaccount.google.com/apppasswords"   # AddAccountProviders.swift:20


def provider_cases(r):
    """Unit PP1 (the lead's PP1b, point 1): the provider's controls on the quick start's own step 6, each pressed once, each judged by what
    the card's row serves: the found line typed, Change, each row, Type my address instead, the close, Google's page, a company domain after
    Continue, and Sign in with Microsoft at entry (the fixture's held sheet answers; it is cancelled after)."""
    c = r.ctl
    def card():
        return r.row(W + "add")
    def until(test, secs=WAIT_S):
        end, got = r.clock.now() + secs, card()
        while not test(got) and r.clock.now() < end:
            r.clock.sleep(STEP_S)
            got = card()
        return got
    def facts(x):
        return {k: x.get(k) for k in ("provider", "provider_by", "provider_line", "password_shown", "google_field", "sheet_open", "sheet_tick", "picked", "main_key")}
    def fresh(address):
        try:
            c.send("fixture", "reset")
        except Exception:       # noqa: BLE001
            pass
        until(lambda x: x.get("address") == "")
        r.tap(ADDRESS)
        c.type(address)
        c.click(W + "test-keyboard-down")
    def sheet():
        r.tap(PV + "change")
        return until(lambda x: x.get("sheet_open") is True)
    fresh(PV_MICROSOFT)
    a = until(lambda x: x.get("provider") == "microsoft")
    r.case("IP-quickstart-1.provider-typed", lambda: (a.get("provider") == "microsoft" and a.get("provider_by") == "address" and a.get("provider_line") == "Microsoft account"
                                                      and a.get("password_shown") is False and a.get("main_key") == "Sign in with Microsoft", "typed, not continued: %s" % facts(a)))
    b = sheet()
    r.case("IP-quickstart-1.provider-change", lambda: (b.get("sheet_open") is True and b.get("sheet_rows") == PV_ROWS and b.get("sheet_tick") == "Microsoft 365 or Outlook"
                                                       and b.get("sheet_by_address") is False, "Change: %s rows %s" % (facts(b), b.get("sheet_rows"))))
    r.tap(PV + "row.google")
    g = until(lambda x: x.get("picked") == "google")
    r.case("IP-quickstart-1.provider-google", lambda: (g.get("sheet_open") is False and g.get("picked") == "google" and g.get("provider_line") == "Google"
                                                       and g.get("google_field") is True and g.get("password_shown") is True, "Google: %s" % facts(g)))
    seen = {}
    for kind in ("icloud", "yahoo", "fastmail"):
        sheet()
        r.tap(PV + "row." + kind)
        seen[kind] = facts(until(lambda x, k=kind: x.get("picked") == k))
    want = {"icloud": "iCloud", "yahoo": "Yahoo", "fastmail": "Fastmail"}
    r.case("IP-quickstart-1.provider-three", lambda: (all(seen[k].get("sheet_open") is False and seen[k].get("provider_line") == w and seen[k].get("password_shown") is True
                                                          for k, w in want.items()), "the three rows: %s" % seen))
    sheet()
    r.tap(PV + "row.unknown")
    o = until(lambda x: x.get("picked") == "unknown")
    r.case("IP-quickstart-1.provider-other", lambda: (o.get("sheet_open") is False and o.get("picked") == "unknown" and o.get("provider_line") == "Another provider"
                                                      and o.get("password_shown") is True, "Another provider: %s" % facts(o)))
    offered = sheet().get("sheet_by_address")
    r.tap(PV + "by-address")
    t = until(lambda x: x.get("picked") == "")
    r.case("IP-quickstart-1.provider-by-address", lambda: (offered is True and t.get("picked") == "" and t.get("provider_by") == "address"
                                                           and t.get("provider_line") == "Microsoft account" and t.get("sheet_open") is False,
                                                           "offered with a pick %s; after it: %s" % (offered, facts(t))))
    sheet()
    r.tap(PV + "row.google")
    until(lambda x: x.get("picked") == "google")
    sheet()
    r.tap(PV + "close")
    k = until(lambda x: x.get("sheet_open") is False)
    r.case("IP-quickstart-1.provider-close", lambda: (k.get("sheet_open") is False and k.get("picked") == "google", "closed: %s" % facts(k)))
    r.tap(PV + "google-link")
    l = until(lambda x: PV_GOOGLE_PAGE in (x.get("links_opened") or []))
    r.case("IP-quickstart-1.provider-google-page", lambda: (PV_GOOGLE_PAGE in (l.get("links_opened") or []), "links recorded %s" % l.get("links_opened")))
    fresh(OWN_DOMAIN)
    c.click(ADD_GO)
    d = until(lambda x: x.get("provider_by") == "detection", ADD_WAIT_S)
    r.case("IP-quickstart-1.provider-company", lambda: (d.get("provider") == "microsoft" and d.get("provider_by") == "detection"
                                                        and d.get("provider_line") == "Microsoft 365, found for this domain", "own domain, found: %s" % facts(d)))
    fresh(PV_MICROSOFT)
    until(lambda x: x.get("provider") == "microsoft")
    r.tap(W + "add.oauth.sign-in")
    end, w = r.clock.now() + ADD_WAIT_S, {}
    while r.clock.now() < end:
        w = (c.rows(W + "add.oauth") or [{}])[0]
        if w.get("sheet") == "waiting":
            break
        r.clock.sleep(STEP_S)
    r.case("IP-quickstart-1.provider-sign-in-at-entry", lambda: (w.get("sheet") == "waiting", "one press at entry: the held sheet %r (stage %r)" % (w.get("sheet"), card().get("stage"))))
    try:
        c.click(W + "test-sheet-cancel")
        c.send("fixture", "reset")
    except Exception:           # noqa: BLE001
        pass
    until(lambda x: x.get("address") == "")


def oauth_case(r):
    """Round r11 (lead, QN8, pair 069): with a Microsoft address the sign-in block ends the card's gap above Continue, never on it.
    Round 4: the block is the form with no shipped registration (ruling M1: with it, the one-key form), so the default is cleared first."""
    c = r.ctl
    try:
        c.send("fixture", "default-client", "clear")
    except Exception:           # noqa: BLE001  a build before A88: the block is the only form
        pass
    r.tap(ADDRESS)
    c.type(OWN_DOMAIN)
    c.click(W + "test-keyboard-down")
    c.click(ADD_GO)
    shown = r.wait(lambda: r.box(OAUTH_BOX) is not None, True, ADD_WAIT_S)
    ob, cb, screen = r.box(OAUTH_BOX), r.box(ADD_GO), r.step().get("screen")
    try:
        c.send("fixture", "reset")                                # the card clean again for the walk
        c.send("fixture", "default-client", "set")                # Whoosh's own registration again (a stand-in ID)
    except Exception:           # noqa: BLE001
        pass
    r.wait(lambda: r.row(W + "add").get("address"), "")
    if not (ob and cb):
        r.case("IP-quickstart-1.oauth-gap", lambda: (False if shown is True else None,
                                                     "the sign-in block %r, Continue %r on screen %r (the block shown %r)" % (ob, cb, screen, shown)))
        return
    gap = cb["y"] - (ob["y"] + ob["h"])
    r.case("IP-quickstart-1.oauth-gap", lambda: (gap >= ADD_GAP - 0.5,
                                                 "a Microsoft address: the sign-in block ends %.1f above Continue (the card's gap %d)" % (gap, ADD_GAP)))


def reset_case(r):
    """Round 18: `fixture reset` clears what a person or a check leaves on the quick start's screens (an address typed in the card, an open
    Manual setup, the 6a route opened by its test door) and keeps the step; then a key still answers."""
    c = r.ctl
    r.tap(ADDRESS)
    c.type("left@behind.test")
    r.tap(MANUAL)
    c.click(TRANSFER_ON)
    dirty = r.row(W + "add")
    try:
        c.send("fixture", "reset")
    except Exception as e:      # noqa: BLE001
        r.cases.append(("IP-quickstart-1.reset-clears-card", "NOT JUDGED", "fixture reset refused: %s" % e))
        return
    clean = r.wait(lambda: (r.row(W + "add").get("address"), r.row(W + "add").get("manual_open"), r.row(W + "scan-row").get("offered")), ("", False, False))
    step = r.step().get("screen")
    r.tap(MANUAL)
    answers = r.wait(lambda: r.row(W + "add").get("manual_open"), True)
    r.tap(MANUAL)
    r.case("IP-quickstart-1.reset-clears-card", lambda: (dirty.get("address") == "left@behind.test" and dirty.get("manual_open") is True
                                                          and clean == ("", False, False) and step == "6" and answers is True,
                                                          "before the reset: address %r, Manual setup %r; after: (address, Manual setup, 6a route) %r, screen %r, "
                                                          "Manual setup answers %r" % (dirty.get("address"), dirty.get("manual_open"), clean, step, answers)))


def lift_cases(r):
    want = {"card_ms": const("MOTION_MAX_MS"), "circle_ms": const("LAND_AURORA_MS"), "wave_ms": const("SENDWAVE_MS")}

    def judge():
        l = r.row(W + "lift")
        got = {k: l.get(k) for k in want}
        order = l.get("order")
        bar_last = (l.get("bar_from_ms") or 0) >= (l.get("wave_ms") or 1) and order == ["card", "circle", "wave", "bar"]
        return (l.get("played", 0) >= 1 and got == want and bar_last,
                "played %r, %s (want %s), order %r, bar from %r ms" % (l.get("played"), got, want, order, l.get("bar_from_ms")))
    r.case("IP-quickstart-1.lift", judge)
    l = r.row(W + "lift")
    window = ((l.get("bar_from_ms") or 0) + (l.get("bar_ms") or 0)) / 1000
    r.clock.sleep(window + 2)                                     # the lift's window, then two seconds at rest
    end = r.row(W + "lift")
    r.case("IP-quickstart-1.lift-ends", lambda: (end.get("ticks_1s") == 0 and end.get("mounted") is False,
                                                 "%.1f s after the lift's start (its window %.2f s): its timeline's ticks in the last second %r, the lift in the tree %r" % (
                                                     window + 2, window, end.get("ticks_1s"), end.get("mounted"))))


FIXTURE_ADDRESS, FIXTURE_PASSWORD = "assem.fixture@fastmail.com", "fixture-password"   # the test engine's own record (FixtureAddAccount.swift): never printed


def second_account_cases(r):
    """Round 15: how the owner adds a second account on his iPhone. From the inbox: Back (Mailboxes, screen 16), the accounts chip (screen 17),
    its "+" key; the add screen opens, an address and a password add the account, and the screen returns. The add screen's own row names each
    step of a failing door: registered, pushed (the stack's routes), drawn (appears), dropped (leaves)."""
    c = r.ctl
    # Round 19: the ENGINE's count (the add screen's row), never Mailboxes' list: under the test engine Mailboxes lists the fixture file's 30
    # accounts (PhoneAccounts.all, MailboxesPhone/PhoneAccounts.swift:37-49), so an added account never shows there.
    before = r.row(ADD_SCREEN + ".state").get("engine_accounts")
    for ax in ("iphone-inbox.back", "iphone-mailboxes.chip.more", "iphone-mailboxes.add-account"):
        c.click(ax)
    opened = r.wait(lambda: c.uistate().get("surface"), ADD_SCREEN)
    st = r.row(ADD_SCREEN + ".state")
    r.case("IP-quickstart-3.plus-opens-add-screen", lambda: (opened == ADD_SCREEN and st.get("appears", 0) >= 1 and st.get("leaves") == 0,
                                                              "after Back, the accounts chip and +: surface %r; the add screen registered %r, routes %r, appears %r, leaves %r; refused %s" % (
                                                                  opened, st.get("registered"), st.get("routes"), st.get("appears"), st.get("leaves"), c.refused[-3:])))
    if opened != ADD_SCREEN:
        return
    c.click(ADD_SCREEN + ".add.address")
    c.type(FIXTURE_ADDRESS)
    c.click(ADD_SCREEN + ".add.password")
    c.type(FIXTURE_PASSWORD)
    c.click(ADD_SCREEN + ".add.continue")
    back = r.wait(lambda: r.row(ADD_SCREEN + ".state").get("returns", 0) >= 1, True, ADD_WAIT_S)
    after = r.wait(lambda: r.row(ADD_SCREEN + ".state").get("engine_accounts"), (before or 0) + 1)
    card = {k: v for k, v in r.row(ADD_SCREEN + ".add").items() if FIXTURE_PASSWORD not in str(v)}
    r.case("IP-quickstart-3.plus-adds-an-account", lambda: (back is True and c.uistate().get("surface") != ADD_SCREEN and after == before + 1,
                                                             "returned %r to %r; engine accounts %r before, %r after; the card %r" % (
                                                                 back, c.uistate().get("surface"), before, after, {k: card.get(k) for k in ("stage", "error_text", "notice")})))


def skip_cases(r):
    """Screen 8c is the inbox's own empty state (round 12: one screen, one picture, the inbox part's `no-account`). A phone with no account
    (`fixture accounts none`): Skip to 6, Skip again ends the quick start on the inbox with "No account yet"; its Add account opens the
    add-account screen (the same card as screen 6). Then back, the accounts again, and a new first launch on screen 6."""
    c = r.ctl
    try:
        c.send("fixture", "accounts", "none")
    except Exception as e:      # noqa: BLE001
        r.cases.append(("IP-quickstart-1.skip-at-6", "NOT JUDGED", "fixture accounts none refused: %s" % e))
        return
    c.click(RESTART)
    r.wait(lambda: r.step().get("screen"), "1")
    r.tap(SKIP)
    r.wait(lambda: r.step().get("screen"), "6")
    r.look()
    r.tap(SKIP)
    land = r.wait(lambda: c.uistate().get("surface"), INBOX)
    inbox = (c.rows("iphone-inbox.state") or [{}])[0]
    r.case("IP-quickstart-1.skip-at-6", lambda: (land == INBOX and r.step().get("step") == "done" and inbox.get("empty") == "no-account",
                                                  "after Skip at 6: surface %r, step %r, the inbox's empty state %r" % (land, r.step().get("step"), inbox.get("empty"))))
    c.click(ADD_ACCOUNT)
    opened = r.wait(lambda: c.uistate().get("surface"), ADD_SCREEN)
    card = (c.rows(ADD_SCREEN + ".add") or [{}])[0]
    r.case("IP-quickstart-1.add-account-opens-6", lambda: (opened == ADD_SCREEN and card.get("stage") == "entry",
                                                            "after 8c's Add account: surface %r, the card's stage %r" % (opened, card.get("stage"))))
    c.click(ADD_SCREEN + ".key.way-out")
    r.wait(lambda: c.uistate().get("surface"), INBOX)
    try:
        c.send("fixture", "accounts", "all")
    except Exception:           # noqa: BLE001
        pass
    c.click(RESTART)
    r.wait(lambda: r.step().get("screen"), "1")
    c.click(SKIP)
    r.wait(lambda: r.step().get("screen"), "6")


def scan_cases(r):
    """Round 9: the Mac to iPhone transfer is not built (WelcomeTransfer.macToPhoneTransferExists false, SPEC A185), so the scan row on screen 6 is
    "Coming soon" and does nothing. Then 6a's own cases run with the route opened by the test-copy door `iphone-welcome.test-transfer-on`:
    the camera asked only after the tap, with the words first; Cancel and No Mac yet return to 6; a wrong code refused in words."""
    c = r.ctl
    row = r.row(W + "scan-row")
    word, asks = c.uistate().get("surface"), r.row(W + "camera").get("asks")
    r.tap(SCAN)
    stay = r.wait(lambda: r.step().get("screen"), "6a", 1.0)       # a short look: the row must NOT open 6a
    after = (c.uistate().get("surface"), r.row(W + "camera").get("asks"))
    r.case("IP-quickstart-2.scan-coming-soon", lambda: (row.get("offered") is False and row.get("mark") == "Coming soon" and stay == "6"
                                                         and after == (word, asks),
                                                         "row offered %r, mark %r; after the tap: screen %r, word %r (was %r), camera asks %r (was %r)" % (
                                                             row.get("offered"), row.get("mark"), stay, after[0], word, after[1], asks)))
    c.click(TRANSFER_ON)
    r.tap(SCAN)
    got = r.wait(lambda: r.step().get("screen"), "6a")
    r.look()
    cam = r.row(W + "camera")
    r.case("IP-quickstart-2.camera-after-tap", lambda: (got == "6a" and cam.get("asks") == 1 and cam.get("asked_on") == "account" and cam.get("explained") == EXPLAINED,
                                                         "screen %r, asks %r from %r, explained %r" % (got, cam.get("asks"), cam.get("asked_on"), cam.get("explained"))))
    r.tap(CANCEL)
    r.wait(lambda: r.step().get("screen"), "6")
    r.tap(SCAN)
    r.wait(lambda: r.step().get("screen"), "6a")
    word = c.uistate().get("surface")                            # the screen word as the code is typed (round 4: another screen's word stood here)
    c.type("fixture:wrong")
    ref = r.wait(lambda: r.step().get("step"), "refused")
    r.look()
    why = (c.rows(W + "refusal") or [{}])[0]
    r.case("IP-quickstart-2.wrong-code-refused", lambda: (ref == "refused" and why.get("reason") == "unknown" and bool(why.get("text")),
                                                           "step %r, reason %r, words %r; screen word as the code was typed %r" % (ref, why.get("reason"), why.get("text"), word)))
    r.tap(AGAIN)
    r.wait(lambda: r.step().get("screen"), "6a")
    r.tap(NO_MAC)
    six = r.wait(lambda: r.step().get("screen"), "6")
    r.case("IP-quickstart-2.no-mac-opens-6", lambda: (six == "6" and not any(a in w for a in ABSENT[:2] for w in r.words()),
                                                       "screen after No Mac yet %r, words %s" % (six, r.words())))
    r.tap(SCAN)
    r.wait(lambda: r.step().get("step"), "scanning")
    c.type("fixture:wrong")
    r.wait(lambda: r.step().get("step"), "refused")
    r.tap(NO_MAC)
    r.wait(lambda: r.step().get("screen"), "6")
    c.click(TRANSFER_OFF)
    print(NO_TRANSFER)


def not_now_case(r):
    """8a's Skip (not now) also ends on the inbox."""
    c = r.ctl
    r.tap(ADD_GO)                                                 # nothing typed, accounts listed: step 7
    for want in ["7", "8", "8a"]:
        r.wait(lambda: r.step().get("screen"), want)
        if want != "8a":
            r.tap(NEXT)
    before = (r.step().get("screen"), c.uistate().get("surface"))
    r.tap(NOT_NOW)
    # Round 4: wait on the welcome's OWN rows (its step 'done', the answer), never on the screen word: a word that already read "iphone-inbox"
    # before the tap made the old wait return at once and read the answer early.
    done = r.wait(lambda: r.step().get("step"), "done")
    answer = r.wait(lambda: (c.rows(W + "notify") or [{}])[0].get("answer"), "declined")
    land = c.uistate().get("surface")
    r.case("IP-quickstart-1.not-now-lands-on-inbox", lambda: (before[0] == "8a" and done == "done" and answer == "declined" and land == INBOX,
                                                               "before the tap screen %r word %r; after: step %r, answer %r, word %r" % (before[0], before[1], done, answer, land)))


def no_mac_cases(r):
    """Owner rule A205: the test engine as a phone that never paired (`fixture sync none`);
    steps 4, 5 and 7 then say what the rules do and name no Mac. Paired again after."""
    c = r.ctl
    try:
        c.send("fixture", "sync", "none")
    except Exception as e:      # noqa: BLE001 - a build without the verb: the case below is not judged, in words
        r.cases.append(("IP-quickstart-1.no-mac-words", "NOT JUDGED", "fixture sync none refused: %s" % e))
        return
    c.click(RESTART)
    r.wait(lambda: r.step().get("screen"), "1")
    seen, bad = {}, []
    for want, act in (("2", NEXT), ("3", NEXT), ("4", NEXT), ("5", NEXT), ("6", NEXT), ("7", ADD_GO)):
        c.click(act)
        if r.wait(lambda: r.step().get("screen"), want) != want:
            bad.append("never reached %s" % want)
            break
        if want in ("4", "5", "7"):
            seen[want] = r.words()
        if want == "7":
            sv = {x.get("need"): x for x in c.rows(W + "ai")}.get("sorting") or {}
            if sv.get("word") != "off":
                bad.append("step 7's Sorting reads %r with no Mac (want off)" % sv.get("word"))
            ai_off_case(r)
    srt = r.row(W + "sorting")
    for sc, on in seen.items():
        miss = [w for w in SORT["rulesOnly-local"].get(sc, []) if not any(w in x for x in on)]
        mac = [x for x in on if "your Mac" in x or x == "Your Mac" or "on your Mac" in x]
        if miss or mac:
            bad.append("%s missing %s, names a Mac %s" % (sc, miss, mac))
    try:
        c.send("fixture", "sync", "paired")
    except Exception:           # noqa: BLE001
        pass
    r.case("IP-quickstart-1.no-mac-words", lambda: (srt.get("mac_paired") is False and sort_key(srt) == "rulesOnly-local" and not bad and len(seen) == 3,
                                                     "sorting %r; %s" % (srt, "; ".join(bad) or "steps 4, 5, 7 say the rules sort and name no Mac")))


def ai_off_case(r):
    """r7 ruling A1 (the owner on his iPhone, 11:00): on step 7 with no Mac paired, a line
    whose value reads "off" carries its way on, a key on its title line; the tap opens the AI settings' page where it is set (Sorting: the
    Decisions page, who decides); Back on that page brings the person back to step 7. Writing and asking is judged the same way when it reads off."""
    c = r.ctl
    v = {x.get("need"): x for x in c.rows(W + "ai")}
    sv, wv = v.get("sorting") or {}, v.get("writing") or {}
    drawn = [x["ax"] for x in c.rows(W + "controls")]
    bad = []
    if sv.get("word") == "off" and (sv.get("key") != "Turn on" or SORTING_ON not in drawn):
        bad.append("Sorting reads off with key %r, its key drawn %r" % (sv.get("key"), SORTING_ON in drawn))
    if wv.get("word") == "off" and (wv.get("key") != "Add a key" or WRITING_KEY not in drawn):
        bad.append("Writing and asking reads off with key %r, its key drawn %r" % (wv.get("key"), WRITING_KEY in drawn))
    page = root = back = None
    pressed = []                                   # r7 R3.5: each key pressed once, its page and the way back named in the case's line
    for key, want_root in ((SORTING_ON, "decisions"), (WRITING_KEY, "agents")):
        if key not in drawn:
            continue
        r.tap(key)
        page = r.wait(lambda: c.uistate().get("surface"), AI_PAGE)
        root = (c.rows(AI_PAGE + ".nav") or [{}])[0].get("root") if page == AI_PAGE else None
        c.click(AI_PAGE_BACK)
        back = r.wait(lambda: (c.uistate().get("surface"), r.step().get("screen")), (SURFACE, "7"))
        if page != AI_PAGE or root != want_root:
            bad.append("%s opened %r on the page %r (want %s, %s)" % (key, page, root, AI_PAGE, want_root))
        if back != (SURFACE, "7"):
            bad.append("Back on the page %s opened left the person on %r (want the quick start's step 7)" % (key, back))
        pressed.append("%s opened %s on %r, Back came to %r" % (key, page, root, back))
    if wv.get("word") == "off" and not any(p.startswith(WRITING_KEY) for p in pressed):
        bad.append("Writing and asking reads off and its key was not pressed")
    r.case("IP-quickstart-1.ai-off-line-has-its-key", lambda: (sv.get("word") == "off" and SORTING_ON in drawn and not bad,
                                                                "Sorting %r key %r; writing %r key %r; %s" % (sv.get("word"), sv.get("key"), wv.get("word"), wv.get("key"),
                                                                                                    "; ".join(bad + pressed) or "no key pressed")))


def held_cases(r):
    """Round 14 (A205: a phone sentence says only what the data gives): with the background read held back (test-copy door), steps 4, 5 and 7
    name no Mac and say neither "Ready" nor "Connected"; once it lands with the test engine's paired Mac, step 7 changes to the Mac's words."""
    c = r.ctl
    c.click(HOLD_READS)
    c.click(RESTART)
    r.wait(lambda: r.step().get("screen"), "1")
    seen, bad = {}, []
    for want, act in (("2", NEXT), ("3", NEXT), ("4", NEXT), ("5", NEXT), ("6", NEXT), ("7", ADD_GO)):
        c.click(act)
        if r.wait(lambda: r.step().get("screen"), want) != want:
            bad.append("never reached %s" % want)
            break
        if want in ("4", "5", "7"):
            # the search row's "Ready" is the search model's own state (MeaningLineModel, memory), not the held read: it is a fact, kept out
            seen[want] = r.words() + [x.get("word", "") for x in (c.rows(W + "ai") if want == "7" else [])
                                      if not (x.get("need") == "search" and x.get("meaning_state") == "ready")]
    claims = ["your Mac", "Your Mac", "Ready", "Connected"]
    for sc, on in seen.items():
        hit = [x for x in on if any(w in x for w in claims)]
        if hit:
            bad.append("%s claims %s" % (sc, hit))
    known_before = r.row(W + "sorting").get("known")
    c.click(RELEASE_READS)
    known = r.wait(lambda: r.row(W + "sorting").get("known"), True)
    after = r.words()
    sv = ({x.get("need"): x for x in c.rows(W + "ai")}.get("sorting") or {}).get("word")
    r.case("IP-quickstart-1.reads-held-claim-nothing", lambda: (known_before is False and not bad and len(seen) == 3,
                                                                 "read held (known %r): %s" % (known_before, "; ".join(bad) or "steps 4, 5, 7 name no Mac, no Ready, no Connected")))
    r.case("IP-quickstart-1.reads-land-mac-words", lambda: (known is True and "Laya, on your Mac." in after and sv == "Ready",
                                                             "after the read landed: known %r, step 7 words %s, Sorting %r" % (known, after, sv)))


def replay_cases(r):
    """Settings, General, "Show again" on a phone with accounts: step 1 again, Skip at 6 goes on to 7, the seen flag unchanged, back to Settings."""
    c = r.ctl
    c.click("iphone-inbox.back")
    c.click("iphone-mailboxes.settings")
    opener = r.wait(lambda: c.uistate().get("surface"), "iphone-settings")
    seen = r.row(W + "replay").get("seen")
    c.click(SHOW_AGAIN)                                           # the settings part's control, once it is merged
    if not r.row(W + "replay").get("replaying"):
        c.click(SHOW_AGAIN_DOOR)                                  # the test door until then (a test copy only)
    one = r.wait(lambda: r.step().get("screen"), "1")
    rp = r.row(W + "replay")
    r.case("IP-quickstart-1.replay-shows-step-1", lambda: (one == "1" and rp.get("replaying") is True and c.uistate().get("surface") == SURFACE,
                                                            "screen %r, replaying %r, surface %r" % (one, rp.get("replaying"), c.uistate().get("surface"))))
    c.click(SKIP)
    r.wait(lambda: r.step().get("screen"), "6")
    c.click(SKIP)
    seven = r.wait(lambda: r.step().get("screen"), "7")
    r.case("IP-quickstart-1.replay-skip-at-6", lambda: (seven == "7", "Skip at 6 in a replay shows %r (want 7: the phone has accounts, no empty inbox)" % seven))
    for want in ["8", "8a"]:
        c.click(NEXT)
        r.wait(lambda: r.step().get("screen"), want)
    c.click(NOT_NOW)
    back = r.wait(lambda: c.uistate().get("surface"), opener)
    end = r.row(W + "replay")
    r.case("IP-quickstart-1.replay-keeps-flag", lambda: (end.get("seen") == seen and end.get("last_end_writes_flag") == "no",
                                                          "seen before %r, after %r; the end writes the flag: %r" % (seen, end.get("seen"), end.get("last_end_writes_flag"))))
    r.case("IP-quickstart-1.replay-returns", lambda: (back == opener and opener == "iphone-settings" and end.get("replaying") is False,
                                                       "opened from %r, ended on %r, replaying %r" % (opener, back, end.get("replaying"))))


# ---------------------------------------------------------------- IP-quickstart-3: the add on the real engine (--add)
def add_cases(r, address, password, wrong):
    c = r.ctl
    if r.step().get("step") != "first":
        c.click(RESTART)
        r.wait(lambda: r.step().get("step"), "first")
    c.click(SKIP)
    r.wait(lambda: r.step().get("screen"), "6")
    kinds = [x.get("kind") for x in c.rows(W + "fields")]
    r.case("IP-quickstart-3.fields", lambda: (kinds == ["email", "secure"] and WORDS["6"][4] in r.words() and r.row(W + "add").get("secure_field") is True,
                                              "fields %s, keychain line shown %r" % (kinds, WORDS["6"][4] in r.words())))

    def fill(pw):
        c.click(ADDRESS)
        c.type(address)
        c.click(PASSWORD)
        c.type(pw)
        c.click(ADD_GO)
    # never silent: an address and no password; Continue must put words on screen 6 (the model's "type the password", a wait line or a notice)
    c.click(ADDRESS)
    c.type(address)
    c.click(ADD_GO)
    said = r.wait(lambda: any(r.row(W + "add").get(k) for k in ("error_text", "notice", "wait_line")), True, ADD_WAIT_S)
    q = r.row(W + "add")
    r.case("IP-quickstart-3.never-silent", lambda: (said is True and r.step().get("step") == "account",
                                                     "after Continue with no password: refusal %r, notice %r, wait line %r, step %r" % (
                                                         q.get("error_text"), q.get("notice"), q.get("wait_line"), r.step().get("step"))))
    c.click(RESTART)                                              # a clean card for the next fill
    r.wait(lambda: r.step().get("step"), "first")
    c.click(SKIP)
    r.wait(lambda: r.step().get("screen"), "6")
    fill(wrong)
    refused = r.wait(lambda: bool(r.row(W + "add").get("error_text")) or r.step().get("step") != "account", True, ADD_WAIT_S)
    a = r.row(W + "add")
    r.case("IP-quickstart-3.wrong-password-refused", lambda: (refused is True and r.step().get("screen") == "6b" and a.get("has_details") is True
                                                               and a.get("added") == 0 and a.get("engine_accounts") == 0,
                                                               "screen %r, refusal %r, details %r, added %r, engine accounts %r" % (
                                                                   r.step().get("screen"), a.get("error_text"), a.get("has_details"), a.get("added"), a.get("engine_accounts"))))
    if a.get("has_details"):
        c.click(DETAILS)
    rows = [r.row(W + "add")] + c.rows(W + "words")
    shown = any(password in str(v) or wrong in str(v) for x in rows for v in x.values())
    r.case("IP-quickstart-3.password-never-shown", lambda: (not shown and a.get("password_length") == len(wrong),
                                                             "a password in a row: %r; password length read %r (typed %d)" % (shown, a.get("password_length"), len(wrong))))
    c.click(RESTART)                                              # a clean card (the typed text is the shared buffer's), then the right password
    r.wait(lambda: r.step().get("step"), "first")
    c.click(SKIP)
    r.wait(lambda: r.step().get("screen"), "6")
    before_accounts = r.row(W + "add").get("engine_accounts")
    fill(password)
    # stop early on a refusal in words: the failure text then carries the engine's own answer
    r.wait(lambda: r.step().get("screen") == "7" or bool(r.row(W + "add").get("error_text")), True, ADD_WAIT_S)
    seven = r.step().get("screen")
    b = r.row(W + "step")
    d = {} if seven == "7" else r.row(W + "add")
    shown = {k: v for k, v in d.items() if not any(p in str(v) for p in (password, wrong))}   # the password never reaches the output
    r.case("IP-quickstart-3.right-password-adds", lambda: (seven == "7", "screen %r after the add (step %r); engine accounts before %r; the card: stage %r, "
                                                           "detection %r, lines %r, refusal %r, header %r, engine words %r, notice %r, wait line %r, watching %r, "
                                                           "manual open %r, engine accounts after %r" % (
                                                               seven, b.get("step"), before_accounts, shown.get("stage"), shown.get("detection"), shown.get("lines"),
                                                               shown.get("error_text"), shown.get("error_header"), shown.get("engine_words"), shown.get("notice"),
                                                               shown.get("wait_line"), shown.get("watching"), shown.get("manual_open"), shown.get("engine_accounts"))))
    srt = r.row(W + "sorting")
    on7 = r.words()
    want7 = SORT.get(sort_key(srt), {}).get("7", ["(no words for %r)" % srt])
    r.case("IP-quickstart-3.sorting-words", lambda: (srt.get("mac_paired") is False and sort_key(srt) == "rulesOnly-local"
                                                      and all(any(w in x for x in on7) for w in want7) and not any(a in x for a in ABSENT[-3:] for x in on7),
                                                      "sorting %r, step 7 words %s" % (srt, on7)))
    for want in ["8", "8a"]:
        c.click(NEXT)
        r.wait(lambda: r.step().get("screen"), want)
    c.click(NOT_NOW)
    r.wait(lambda: c.uistate().get("surface"), INBOX)
    n = r.wait(lambda: len(c.rows("iphone-inbox.list")) > 0, True, LIST_WAIT_S)
    r.case("IP-quickstart-3.inbox-lists-server-mail", lambda: (n is True and c.uistate().get("surface") == INBOX,
                                                                "surface %r, %d rows of the server's mail" % (c.uistate().get("surface"), len(c.rows("iphone-inbox.list")))))


# ---------------------------------------------------------------- source cases: no app needed
def phone_model_offered():
    """'This iPhone decides' is offered once its engine choice saves something (SettingsAIPhoneEngine.swift: `case .thisPhone: return nil` while not)."""
    src = open(os.path.join(ROOT, "Sources", "Features", "SettingsAIPhone", "SettingsAIPhoneEngine.swift"), encoding="utf-8").read()
    return re.search(r"case \.thisPhone: return nil", src) is None


CATALOGUE = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
LANGS = ["en", "fr", "es", "pt", "de", "it", "nl", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"]


def literal_keys(text):
    """Every sentence the folder hands the catalogue as a literal: `Words.text("…")` and a control's `label: "…"` (drawn through Words.text)."""
    keys = set()
    for t in text.values():
        keys |= set(re.findall(r'Words\.text\("((?:[^"\\]|\\.)*)"', t))
        keys |= set(re.findall(r'label: "((?:[^"\\]|\\.)*)"', t))
        keys |= set(re.findall(r'label: [^"\n]*\? "((?:[^"\\]|\\.)*)" : "(?:[^"\\]|\\.)*"', t))
        keys |= set(re.findall(r'label: [^"\n]*\? "(?:[^"\\]|\\.)*" : "((?:[^"\\]|\\.)*)"', t))
    return keys


def catalogue_languages(path):
    import json
    strings = json.load(open(path, encoding="utf-8"))["strings"]
    return {k: sorted(v.get("localizations", {}).keys()) for k, v in strings.items()}


def source_cases(r, folder, catalogue=None):
    text = {f: open(os.path.join(folder, f), encoding="utf-8").read() for f in sorted(os.listdir(folder)) if f.endswith(".swift")}
    allt = "\n".join(text.values())
    r.case("IP-quickstart-src.no-install-sentence", lambda: ("Install Whoosh on a Mac" not in allt and "add your accounts there" not in allt,
                                                             "the phone's words never send the person to a Mac"))
    hits = sorted(set(re.findall(r"model on this iPhone|sorts it live on this iPhone|\"On this iPhone\.\"", allt)))
    r.case("IP-quickstart-src.no-model-on-iphone", lambda: (phone_model_offered() or not hits,
                                                            "This iPhone decides offered: %r; typed model-on-this-iPhone words: %s" % (phone_model_offered(), hits)))
    r.case("IP-quickstart-src.transfer-off", lambda: ("static let macToPhoneTransferExists = false" in text.get("WelcomePhoneSteps.swift", "")
                                                       and re.search(r"func start\(\) \{\s*guard WelcomeTransfer\.offered", text.get("WelcomeScanFlow.swift", "")) is not None,
                                                       "the Mac to iPhone transfer switch reads false (SPEC A185) and the scan's start is guarded by it"))
    feat, steps = text.get("WelcomePhoneFeature.swift", ""), text.get("WelcomeSteps.swift", "")
    first = steps[steps.find("struct WelcomeFirstStep"):steps.find("struct WelcomeExtraLine")]
    r.case("IP-quickstart-src.veil", lambda: (re.search(r"InboxPhoneRoot\(\)\s*\.blur", feat) is not None and feat.find("InboxPhoneRoot()") < feat.find("WelcomeStepHost(flow")
                                               and "static func veiled(_ s: WelcomeStep) -> Bool { s == .first || s == .account }" in feat
                                               and "if WelcomePhoneRoot.veiled(step) { return \"veil\" }" in text.get("WelcomeAurora.swift", "")
                                               and "WelcomeAuroraGlow()" in first and "PhoneGround.list" not in first,
                                               "screen 1: the real inbox drawn under the quick start, the veil over it and the aurora glow behind the medallion"))
    scan = text.get("WelcomeScanViews.swift", "")
    r.case("IP-quickstart-src.camera-dark", lambda: ("camera: true" in scan and ".environment(\\.colorScheme, .dark)" in scan,
                                                      "screen 6a draws the camera's dark ground in the app's dark tokens (g0.mjs frame 6a)"))
    # Round 13 (owner): no engine call, no disk read and no folder listing on the main thread at a
    # step change. Each read lives in WelcomeReads.swift, inside a Task.detached; the code of every other file (comments left out) names none.
    code = {f: "\n".join(l.split("//")[0] for l in t.splitlines()) for f, t in text.items()}
    others = "\n".join(t for f, t in code.items() if f != "WelcomeReads.swift")
    reads = code.get("WelcomeReads.swift", "")
    detached = reads.count("Task.detached") >= 2
    r.case("IP-quickstart-src.no-sync-at-step", lambda: (not re.search(r"syncDecision\(|SettingsPhoneSync\.read\(|AISetupStatus\.shared", others)
                                                         and "core.decisionModel()" in reads and detached,
                                                         "who sorts is read off the main thread (WelcomeReads.read), never at a step change"))
    r.case("IP-quickstart-src.no-disk-read-at-step", lambda: (not re.search(r"MeaningLineModel\.shared\.open\(|store\.refresh\(", others)
                                                              and "store.refresh()" in reads and detached,
                                                              "the search model's disk read runs off the main thread (WelcomeReads.load)"))
    r.case("IP-quickstart-src.no-folder-list-at-step", lambda: (not re.search(r"RepliesStepModel\.shared\.apply\(|mailFolders\(", others)
                                                                and "mailFolders(" in reads and detached,
                                                                "step 8's folder list and writes run off the main thread (WelcomeReads.applyReplies)"))
    # Round 16: every member of this part that a file OUTSIDE the folder calls is still declared here (a removed `WelcomeSorting.refresh()`
    # stopped the phone's compile at the merge of 19 Nov). Outside files are the repository's own; comments are left out.
    def outside_members():
        found = {}
        for dirpath, _, files in os.walk(os.path.join(ROOT, "Sources")):
            if os.path.abspath(dirpath).startswith(os.path.abspath(FOLDER)):
                continue
            for f in files:
                if not f.endswith(".swift"):
                    continue
                path = os.path.join(dirpath, f)
                for n, line in enumerate(open(path, encoding="utf-8"), 1):
                    for t, mem in re.findall(r"\b(WelcomeSorting|WelcomePhoneFlow|WelcomePhoneFeature|WelcomeTransfer|WelcomeReads|WelcomeAddRunner|WelcomeAddScreenDoor|WelcomePhoneWords)\.(?:shared\.)?([A-Za-z_]\w*)", line.split("//")[0]):
                        found.setdefault((t, mem), "%s:%d" % (os.path.relpath(path, ROOT), n))
        return found
    def callers_kept():
        found = outside_members()
        missing = sorted("%s.%s (%s)" % (t, mem, at) for (t, mem), at in found.items()
                         if mem != "self" and not re.search(r"\b(func|var|let|case)\s+%s\b" % re.escape(mem), allt))
        return (bool(found) and not missing, "%d members called from outside the folder; missing here: %s" % (len(found), missing or "none"))
    r.case("IP-quickstart-src.outside-callers", callers_kept)
    r.case("IP-quickstart-src.welcome-owns-word", lambda: (re.search(r"\.onChange\(of: m\.surface\)[^\n]*\n[^\n]*stackWords\.contains\(word\), WelcomePhoneRoot\.shows\(m\)",
                                                                     text.get("WelcomeWordGuard.swift", "")) is not None
                                                           and ".modifier(WelcomeWordGuard(m: m))" in text.get("WelcomeSteps.swift", ""),
                                                           "while the quick start is up the step host takes its screen word back from the stack drawn under the veil"))
    # Round 21 (trial C): the root, the stack's parent, never reads the screen word in its body (a read there redrew the stack on every push)
    feat = text.get("WelcomePhoneFeature.swift", "")
    root = feat[feat.find("public struct WelcomePhoneRoot"):]
    reads = [l.strip() for l in root.splitlines() if not l.strip().startswith("//") and re.search(r"m\.surface(?!\s*=[^=])", l)]
    r.case("IP-quickstart-src.root-reads-no-word", lambda: (bool(root) and not reads,
                                                            "WelcomePhoneRoot reads the screen word on these lines: %s" % (reads or "none")))
    # Round 23: 6b's refusal box is the drawn warning box (.s1 .warn): the ground with the warning token over it, no panel fill, no sign
    card = text.get("WelcomeAddCard.swift", "")
    refusal = card[card.find("struct WelcomeAddRefusal"):card.find("struct WelcomeAddManual")]
    r.case("IP-quickstart-src.refusal-warn-box", lambda: (bool(refusal) and "WhooshPalette.warning.opacity(WelcomeMetrics.warnMix)" in refusal
                                                          and "fill(WhooshPalette.background)" in refusal and "WhooshPalette.panel" not in refusal
                                                          and "systemImage:" not in refusal,
                                                          "6b's refusal box: warning over the ground, no panel, no sign"))
    # Round 24: the drawn diagrams of steps 4 and 5 and the sample's place (the driven cases read the frames; these read what draws them)
    stg, diag, later, met = text.get("WelcomeStages.swift", ""), text.get("WelcomeDiagrams.swift", ""), text.get("WelcomeLaterSteps.swift", ""), text.get("WelcomePhoneMetrics.swift", "")
    r.case("IP-quickstart-src.node-rings", lambda: (stg.count("WelcomeNode(id:") == 2 and ".overlay(Circle().strokeBorder(WelcomeRingStyle.ink, style: WelcomeRingStyle.line))" in diag
                                                    and "static var ink: ThemeColor { FirstStartLook.aurora[1] }" in diag,
                                                    "step 4: two nodes, each a dotted ring in the aurora's colour over its caption card"))
    r.case("IP-quickstart-src.privacy-diagram", lambda: ("WelcomePrivacyDiagram(mac: WelcomeSorting.now == .mac)" in stg and "if mac {" in diag
                                                         and "FirstStartWords.jevKey" in diag and "FirstStartWords.off" in diag,
                                                         "step 5: This iPhone's dotted frame, the Mac only when a paired Mac sorts, the off parts under it"))
    coach, aur = text.get("WelcomeCoach.swift", ""), text.get("WelcomeAurora.swift", "")
    r.case("IP-quickstart-src.sample-centred", lambda: ("static let sampleAt: Alignment = .top" in met and (stg + later).count("alignment: WelcomeMetrics.sampleAt") == 4,
                                                        "steps 4, 5, 7, 8 put the sample at the stage's top"))
    steps = text.get("WelcomeSteps.swift", "")
    r.case("IP-quickstart-src.kicker-grey", lambda: (".foregroundStyle(WhooshPalette.secondaryLabel)   // brand.css `.kick" in coach and "kicker: WelcomePhoneWords.swipesKicker, symbol: nil," in text.get("WelcomeCoachContent.swift", ""),
                                                     "the card's small heading is grey (`.kick` var(--ink2)); step 3 draws no sign before it (g0.mjs coach(3, \"Swipes\", \"\"))"))
    key = coach[coach.find("struct WelcomeKey"):]
    r.case("IP-quickstart-src.foot-keys", lambda: ("RoundedRectangle(cornerRadius: WelcomeMetrics.keyRadius" in key and "Capsule()" not in key and "secondaryLabel" not in key
                                                   and "static let keyRadius: CGFloat = 12" in met,
                                                   "the foot's keys are rounded rectangles; Back and Skip one live key in the first ink, Continue in the accent"))
    line = coach[coach.find("struct WelcomeStepLine"):coach.find("struct WelcomeDots")]
    r.case("IP-quickstart-src.step-of-right", lambda: ("WelcomeDots(n: n)\n            Spacer(minLength: WhooshSpacing.s8)\n            Text(WelcomePhoneWords.stepOf(n))" in line,
                                                       "\"Step n of 10\" stands at the right end of the dots' line (`.fsd` space-between)"))
    tagv = stg[stg.find("struct WelcomeSampleTag"):]
    r.case("IP-quickstart-src.sample-tag", lambda: (".frame(maxWidth: .infinity, alignment: .trailing)" in tagv and "strokeBorder(WhooshPalette.separator" in tagv
                                                    and "WhooshTypography.caption" in tagv and "Capsule()" not in tagv,
                                                    "\"SAMPLE MAIL\" stands at the right, small (caption), outlined (`.smptag`)"))
    smp = stg[stg.find("struct WelcomeSample:"):stg.find("struct WelcomeSampleTag")]
    r.case("IP-quickstart-src.sample-cards", lambda: ("shape.fill(FirstStartLook.sampleTint).background(shape.fill(WhooshPalette.background))" in smp and ".shadow(color: WhooshGlass.shadow" in smp
                                                      and "WhooshPalette.panel" not in smp, "the sample lines are white cards with the soft shadow, not flat grey fills (`.smp`)"))
    sign = stg[stg.find("struct WelcomeSign:"):stg.find("/// Step 4")]
    r.case("IP-quickstart-src.captions-whole", lambda: (sign.count(".lineLimit(WelcomeMetrics.captionLines).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)") == 1
                                                        and ".lineLimit(1).fixedSize(horizontal: true, vertical: false)" in sign,
                                                        "step 3's name on one line at its own width, its hint wrapping to two lines at its height: never broken inside a word, never cut"))
    feat = text.get("WelcomePhoneFeature.swift", "")
    appear = [l.strip() for t in text.values() for l in t.splitlines() if re.search(r"\.(onAppear|task)\b", l) and "m.surface =" in l]
    lit = [l for l in appear if '"iphone-inbox"' in l]
    r.case("IP-quickstart-src.stack-word", lambda: (not lit and "m.surface = showing ? WelcomePhoneFeature.surface : PhoneRouter.shared.nav.surfaceName" in feat,
                                                    "a view's appear writes the welcome's word or the stack's own, never the inbox's literal: %s" % (lit or "none")))
    r.case("IP-quickstart-src.swipe-tiles", lambda: ("frame(width: WelcomeMetrics.capTile, height: WelcomeMetrics.capTile)" in sign and "WhooshPalette.keyCap" in sign
                                                     and ".frame(minWidth: WelcomeMetrics.capWidth)" in sign and "static let capTile: CGFloat = 52" in met
                                                     and "HStack(alignment: .top, spacing: WelcomeMetrics.capGap)" in stg,
                                                     "step 3's tiles: 52 square, radius 12, the key-cap fill with its edge, 76 wide spans 10 apart, centred (`.caps`)"))
    r.case("IP-quickstart-src.swipe-captions", lambda: ("Text(sign.word).phoneText(WelcomeMetrics.capName)" in sign and "Text(sign.how).phoneText(WelcomeMetrics.capHint)" in sign
                                                        and "TextStyleToken(size: 14," in met and "TextStyleToken(size: 11.5," in met,
                                                        "step 3's captions: the name bold at 14, the hint grey at 11.5 just under it (`.caps span b`, `.caps span small`)"))
    r.case("IP-quickstart-src.coach-card", lambda: ("phoneText(WelcomeMetrics.coachTitle)" in coach and "phoneText(smallBody ? WhooshTypography.caption : WelcomeMetrics.coachBody)" in coach
                                                    and "cornerRadius: WelcomeMetrics.coachRadius" in coach and ".padding(.horizontal, WelcomeMetrics.coachMargin)" in coach
                                                    and "lineWidth: 1)" not in coach and ".ignoresSafeArea(.container, edges: .bottom)" in coach
                                                    and "TextStyleToken(size: 23," in met and "static let coachMargin: CGFloat = 10" in met,
                                                    "the coach card: 10 from the edges to the screen's foot, radius 22, padding 18 18 16, title 23, body 15.5 on 22, a 0.5 hairline (`.coach`)"))
    dots = coach[coach.find("struct WelcomeDots"):]
    r.case("IP-quickstart-src.round-dot", lambda: ("width: i == n && pill ? WelcomeMetrics.dotOn : WelcomeMetrics.dot" in dots and "WelcomeDots(n: 1, pill: true)" in steps
                                                   and "WelcomeDots(n: n)" in coach, "the coach steps draw the current step as a round dot; step 1 alone as the pill (`fsdots(n)` / `fsdots(1, true)`)"))
    # 20 Nov build 2a869a1f1 stopped on `dotGap` declared twice in WelcomeMetrics (swiftc -parse does not see it)
    statics = re.findall(r"^\s*static (?:let|var) ([A-Za-z0-9_]+)", met + "\n" + text.get("WelcomeStepMetrics.swift", ""), re.M)   # every file of WelcomeMetrics
    twice_m = sorted(set(n for n in statics if statics.count(n) > 1))
    r.case("IP-quickstart-src.one-name-one-metric", lambda: (bool(statics) and not twice_m, "WelcomeMetrics names declared twice: %s" % (twice_m or "none")))
    first = steps[steps.find("struct WelcomeFirstStep"):steps.find("struct WelcomeExtraLine")]
    r.case("IP-quickstart-src.keys-one-line", lambda: ("Text(Words.text(control.label)).phoneText(PhoneType.callout).lineLimit(1).fixedSize(horizontal: true, vertical: false)" in key
                                                       and "ViewThatFits(in: .horizontal)" in first and ".frame(maxWidth: WelcomeMetrics.welcomeCardWidth" in first,
                                                       "a key's word is one line at its own width; step 1's words move above the keys when the line is short; the card keeps the drawn width"))
    wall = text.get("WelcomeNotifyWall.swift", "")
    r.case("IP-quickstart-src.wall-as-drawn", lambda: (".padding(.horizontal, -PhoneMetrics.gutter).padding(.top, -WhooshSpacing.s16)" in wall and "WelcomeMetrics.wallStops" in wall
                                                       and ".padding(.top, WelcomeMetrics.wallTop)" in wall and "if let preview {" in wall
                                                       and "fill(WhooshPalette.background))\n        .overlay(RoundedRectangle(cornerRadius: WhooshRadius.window" not in wall,
                                                       "8a: the wall edge to edge in its four stops, the cards from 120 down, the banner's preview, the group as a white dashed outline (`.s1 .wall`, `.ntf`, `.ngrp`)"))
    rep_, later_ = text.get("WelcomeReplies.swift", ""), text.get("WelcomeLaterSteps.swift", "")
    r.case("IP-quickstart-src.replies-as-drawn", lambda: (".fill(WhooshPalette.draftCard))" in later_ and ".accessibilityIdentifier(\"iphone-welcome.replies.draft-card\")" in later_
                                                          and ".frame(maxWidth: .infinity, alignment: .trailing)" in later_
                                                          and ".frame(height: WelcomeMetrics.valueHeight)" in rep_ and ".overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator)" in rep_,
                                                          "step 8: the dark draft card, EXAMPLE at the right, rows with a hairline and the hint under them, 32 tall value pills (`.draftx`, `.orow`, `.pop2`)"))
    needs = text.get("WelcomeAINeeds.swift", "")
    r.case("IP-quickstart-src.ai-as-drawn", lambda: ("Circle().fill(met ? AnyShapeStyle(WhooshPalette.label) : AnyShapeStyle(Color.clear))" in later_ and "line(v[1].met, AISetupWords.stageSearch)" in later_
                                                     and "key: v[1].key.map" in needs and "HStack(alignment: .center, spacing: WelcomeMetrics.rowGap) { title; Spacer(minLength: WelcomeMetrics.rowGap); trailing }" in later_,
                                                     "step 7: each line's dot filled when its need is met, a ring when not (`.stg-l i.met`); the rows' tiles, values and the Download key on the title line (`orow2`, `.act.p`)"))
    acc, addc, parts = text.get("WelcomeAccountViews.swift", ""), text.get("WelcomeAddCard.swift", ""), text.get("WelcomeStepParts.swift", "")
    r.case("IP-quickstart-src.add-as-drawn", lambda: ("{ s == .first || s == .account }" in text.get("WelcomePhoneFeature.swift", "") and "PhoneGround.list" not in acc[:acc.find("struct WelcomeScanRow")] and ".fill(WhooshPalette.field))" in addc
                                                      and "strokeBorder(WhooshPalette.separator" in addc and "cornerRadius: WelcomeMetrics.mainRadius" in parts and "Capsule()" not in parts
                                                      and "phoneText(WelcomeMetrics.coachTitle)" in addc,
                                                      "screen 6: the inbox under the veil, white fields with a hairline, the 16-radius main button, the 23 title (`.qcol`, `.addc`, `.inp`, `.btn`)"))
    tryit = text.get("WelcomeTryIt.swift", "")
    r.case("IP-quickstart-src.first-and-found", lambda: ("WelcomeMark()\n                    .accessibilityHidden(true).zIndex(1).padding(.bottom, -WelcomeMetrics.markSize / 2)" in steps and "fill(FirstStartLook.sampleTint)" in tryit
                                                         and "WhooshPalette.selection" not in tryit[tryit.find("let line = WelcomeTry.line"):tryit.find("if let hit {")],
                                                         "step 1: the medal's lower half on the card, the mark alone above it; step 2: \"Found by meaning\" a grey chip (`.found`)"))
    icon = text.get("WelcomeAppIcon.swift", "")
    patch = os.path.join(ROOT, "_captures", "quickstart", "outside-ios-project-app-icon.patch")
    yml = open(os.path.join(ROOT, "apps", "ios", "project.yml"), encoding="utf-8").read()
    copied = "App/Assets.xcassets/AppIcon.appiconset/icon_1024.png" in yml or (os.path.exists(patch) and "+      - path: App/Assets.xcassets/AppIcon.appiconset/icon_1024.png" in open(patch, encoding="utf-8").read())
    r.case("IP-quickstart-src.mark-app-icon", lambda: ('Bundle.main.url(forResource: file, withExtension: "png")' in icon and 'static let file = "icon_1024"' in icon
                                                       and "if let icon = WelcomeAppIcon.image {" in icon and "struct WelcomeMark" not in parts and copied
                                                       and os.path.exists(os.path.join(ROOT, "apps/ios/App/Assets.xcassets/AppIcon.appiconset/icon_1024.png")),
                                                       "the mark is the app's icon file (the drawing's `.aicon`, envelope with flap), copied into the bundle by project.yml or its patch (%s)" % (
                                                           "in project.yml" if "icon_1024.png" in yml else "patch only")))
    flowt = text.get("WelcomePhoneFlow.swift", "")
    tc = flowt[flowt.find("enum WelcomeTestCopy"):]
    tc = tc[:tc.find("\n}\n") + 3]
    r.case("IP-quickstart-src.test-copy-signals", lambda: ('return env["WHOOSH_SOCKET_DIR"] != nil || env["WHOOSH_RIG_HIDDEN"] == "1"' in tc and ".fixture" not in tc
                                                           and "UserDefaults.standard.bool(forKey: Self.doneKey)" in flowt and "testCopy: WelcomeTestCopy.on" in flowt
                                                           and "if !WelcomeTestCopy.on && !replaying { UserDefaults.standard.set(true, forKey: Self.doneKey) }" in flowt,
                                                           "a test copy is only a test-tool launch (WHOOSH_SOCKET_DIR or WHOOSH_RIG_HIDDEN=1): with the sample engine and neither, "
                                                           "the stored \"seen\" key hides the quick start at launch (PhoneRoot.launchIsDone); with either, step 1 whatever the key"))
    mets = text.get("WelcomeStepMetrics.swift", "")
    r.case("IP-quickstart-src.welcome-placed", lambda: ("Spacer(minLength: WhooshSpacing.s32).frame(maxHeight: WelcomeMetrics.welcomeMarkTop).layoutPriority(1)" in first
                                                        and ".ignoresSafeArea(.container, edges: .top)" in first and ".padding(.bottom, WelcomeMetrics.welcomeCardFoot)" in first
                                                        and "static let welcomeMarkTop: CGFloat = 266" in mets and "static let welcomeCardFoot: CGFloat = 16" in mets,
                                                        "step 1 placed from the screen's top as drawn (the mark at 266, the card at 320), 16 under the keys"))
    r.case("IP-quickstart-src.title-block", lambda: ("VStack(spacing: WelcomeMetrics.kickerToTitle) {" in first and ".padding(.top, WelcomeMetrics.welcomeCardTop - WelcomeMetrics.cardPad)" in first
                                                     and ".padding(.vertical, -WelcomeMetrics.welcomeTitleTrim)" in first and "static let welcomeCardTop: CGFloat = 76" in mets
                                                     and "static let kickerToTitle: CGFloat = 2" in mets,
                                                     "step 1's title block: \"Welcome to\" 76 under the card's top, \"Whoosh\" 2 under it on the drawn 37.4 line"))
    r.case("IP-quickstart-src.labels-as-drawn", lambda: (".labelStyle(WelcomeChipLabel())" in stg and "background(Circle().fill(WhooshPalette.fill))" in steps
                                                         and "foregroundStyle(WhooshPalette.selection)" not in steps[steps.find("struct WelcomeLabelsLegend"):],
                                                         "step 4: each label in a grey chip (`.lchip`), the legend's numbers in grey discs (`.leg b`), not blue figures"))
    aur = text.get("WelcomeAurora.swift", "")
    over = re.findall(r"\.(?:background|overlay)\s*(?:\([^)]*\))?\s*\{\s*Welcome(?:Aurora|Coach)Glow\(\)[^\n]*\n?[^\n]*", allt)
    above = [o for o in over if "zIndex" in o]
    r.case("IP-quickstart-src.glow-under", lambda: ("WelcomeMark().background" not in steps and ".background(WelcomeCardGround())\n                .background(alignment: .top) { WelcomeAuroraGlow()" in steps
                                                    and ".background(alignment: .topLeading) { WelcomeCoachGlow() }" in coach and not above,
                                                    "the glow is the card's own background (under its ground), never the mark's nor a layer lifted above the card"))
    off = steps[steps.find("struct WelcomePrivacyOff"):]
    r.case("IP-quickstart-src.privacy-rows", lambda: (off.count("WelcomeNeedRow(") == 2 and "quiet: true" in off and "phoneText(WelcomeMetrics.welcomeTitle)" in steps
                                                      and ".background(Capsule().fill(WhooshPalette.mine))" in steps,
                                                      "step 5's two rows as drawn rows (tile, name, the whole line under it, a hairline); step 1's title 34 bold and its dots on the pale capsule"))
    host = steps[steps.find("struct WelcomeStepHost"):steps.find("/// 6a's refusal")]
    owned = [f for f, t in text.items() if f != "WelcomeAurora.swift" and re.search(r"Rectangle\(\)\.fill\(FirstStartLook\.(stage|veil)\)|WelcomeVeil\(\)|^\s*PhoneGround\.list\.ignoresSafeArea\(\)", t[:t.find("struct WelcomeAddScreen")] if "struct WelcomeAddScreen" in t else t, re.M)]
    r.case("IP-quickstart-src.one-ground", lambda: ("ZStack {\n            WelcomeStepGround(step: flow.step)\n            steps\n        }" in host and host.find("WelcomeStepGround(") < host.find(".id(WelcomeCoachContent.isCoach(flow.step)") and not owned,
                                                    "one ground under every step, outside the part that changes with the step; steps drawing their own ground: %s" % (owned or "none")))
    cc = text.get("WelcomeCoachContent.swift", "")
    r.case("IP-quickstart-src.coach-motion", lambda: ('.id(WelcomeCoachContent.isCoach(flow.step) ? "coach" : flow.step.rawValue)' in host
                                                      and ".transition(WelcomeCoachContent.stageMove(back: flow.movedBack, reduce: reduceMotion))" in coach
                                                      and ".transition(WelcomeCoachContent.wordsMove(reduce: reduceMotion))" in coach
                                                      and "Double(WhooshConstants.MOTION_MAX_MS) / 1000" in cc and "reduce ? .opacity" in cc,
                                                      "one card and one stage for the coach steps: the stage slides 12 in the direction of travel, the card's words rise 8, MOTION_MAX_MS ease-out, plain fades under Reduce Motion"))
    r.case("IP-quickstart-src.fade-through", lambda: ("static let fadeOutShare = 1.0 / 3" in text.get("WelcomeStepMetrics.swift", "")
                                                      and ".delay(outPart)" in cc and "Double(WhooshConstants.MOTION_MAX_MS) / 1000 - outPart" in cc
                                                      and cc.count(".animation(fadeIn)") == 2 and cc.count(".animation(fadeOut)") == 2,
                                                      "a fade THROUGH: the old words and stage go out over the first third, the new come in over the last two thirds after them "
                                                      "(no frame holds both above a third); out + in = MOTION_MAX_MS"))
    r.case("IP-quickstart-src.card-height-eases", lambda: (".frame(height: wordsHeight > 0 ? wordsHeight : nil, alignment: .top)" in coach
                                                           and "withAnimation(WelcomeCoachContent.motion(reduceMotion)) { wordsHeight = h }" in coach
                                                           and ".onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { h in settle(h) }" in coach
                                                           and ".mask(alignment: .top)" in coach,
                                                           "the card's words box is one animated height (MOTION_MAX_MS, ease-out), its foot fixed: the card grows or shrinks with the words, no cut"))
    r.case("IP-quickstart-src.dotted-ground", lambda: (".background(alignment: .topLeading) { WelcomeCoachGlow() }" in coach and "default: FirstStartLook.stage.color(scheme)" in aur
                                                       and "PhoneGround.list" not in coach and "ForEach(Array(WelcomeMetrics.coachGlowSpots" in aur and ".zIndex(1)" in coach,
                                                       "the coach steps' ground is the stage colour with the dotted clouds behind the card, under the sample lines"))
    # Round 24b: one name, one type (merge 23's compile stopped on two WelcomeDots; swiftc -parse does not see it)
    decl = re.compile(r"^(?:public |private |fileprivate )?(?:final )?(?:struct|enum|class|actor|protocol) ([A-Za-z0-9_]+)", re.M)
    names = [n for t in text.values() for n in decl.findall(t)]
    twice = sorted(set(n for n in names if names.count(n) > 1))
    r.case("IP-quickstart-src.one-name-one-type", lambda: (not twice, "type names declared twice in the folder: %s" % (twice or "none")))
    # Round 20, three layout defects the pictures showed (no layout door exists: source cases)
    coach, account, stages = text.get("WelcomeCoach.swift", ""), text.get("WelcomeAccountViews.swift", ""), text.get("WelcomeStages.swift", "")
    swipes = stages[stages.find("struct WelcomeSwipesStage"):stages.find("/// The four signs of step 3")]
    r.case("IP-quickstart-src.keyboard-card-aside", lambda: ("if !Self.typing(flow) {" in coach and ".clipped()" in coach,
                                                             "step 2: the stage is clipped below the status bar and the card steps aside while the field holds the keyboard"))
    r.case("IP-quickstart-src.keyboard-foot-aside", lambda: ("if !flow.runner.editing {" in account,
                                                             "screen 6: the foot line steps aside while a field holds the keyboard, so Continue is never cut"))
    r.case("IP-quickstart-src.swipe-reveal-line", lambda: ("guideOK" not in swipes and ".background(alignment: .leading)" in swipes and "WhooshPalette.selection" in swipes,
                                                           "step 3: the reveal is the line's own height in the inbox's swipe colour"))
    r.case("IP-quickstart-src.one-stack", lambda: ("NavigationStack(" not in allt, "no NavigationStack( in Sources/Features/WelcomePhone"))
    r.case("IP-quickstart-src.secure-password", lambda: ("SecureField(" in text.get("WelcomeAddCard.swift", ""), "the password field is a SecureField"))
    r.case("IP-quickstart-src.no-mac-word", lambda: (re.search(r"surface\s*=\s*(AddAccountWords\.surface|\"mac-add-account\")", allt) is None,
                                                     "no phone file writes the Mac's screen word mac-add-account"))
    # Round r4 (lead, 21 Nov, pictures 063 to 075 beside their drawings): the card's foot and its lines, from brand.css
    stepm, repl = text.get("WelcomeStepMetrics.swift", ""), text.get("WelcomeReplies.swift", "")
    r.case("IP-quickstart-src.keyboard-not-ours", lambda: (".ignoresSafeArea(.keyboard, edges: Self.typing(flow) ? Edge.Set() : .bottom)" in coach
                                                           and ".ignoresSafeArea(.container, edges: .bottom)" in coach,
                                                           "the coach card ignores a keyboard it did not raise; only step 2's own field's keyboard keeps its room (run local15)"))
    r.case("IP-quickstart-src.card-foot", lambda: ("static let coachFoot: CGFloat = 26" in met and ".padding(.bottom, WelcomeMetrics.coachFoot)" in coach,
                                                   "the coach card ends 26 above the screen's foot (brand.css:70 `.qs{inset:62px 0 26px 0}`)"))
    later_r4 = text.get("WelcomeLaterSteps.swift", "")
    r.case("IP-quickstart-src.card-lines", lambda: (coach.count(".padding(.top, WelcomeMetrics.coachHeadGap)") == 2 and ".padding(.top, WelcomeMetrics.coachExtraTop)" in coach
                                                    and ".padding(.top, WelcomeMetrics.coachDotsTop)" in coach and ".padding(.top, WelcomeMetrics.coachKeysTop)" in coach
                                                    and "static let coachHeadGap: CGFloat = 6" in stepm and "static let coachExtraTop: CGFloat = 12" in stepm
                                                    and "static let coachDotsTop: CGFloat = 14" in stepm and "static let coachKeysTop: CGFloat = 12" in stepm
                                                    and "TextStyleToken(size: 13, lineHeight: 16," in stepm
                                                    and repl.count("-WelcomeMetrics.touchSlack") == 1 and later_r4.count("-WelcomeMetrics.touchSlack") == 1
                                                    and "phoneText(WelcomeMetrics.rowSmall)" in repl and later_r4.count("phoneText(WelcomeMetrics.rowSmall)") == 2,
                                                    "the card's spaces as drawn (kicker 6 title 6 line 12 extra 14 dots 12 keys); a row 9 + 32 + 9 with the 13/16.9 line "
                                                    "under it; the 44 touch of a pill or key kept out of the row's layout (`.orow`, `.pop2`, `.act`)"))
    never = off[off.find("HStack(spacing: WelcomeMetrics.neverGap)"):]
    r.case("IP-quickstart-src.privacy-never", lambda: ('Image(systemName: "checkmark.shield").font(.system(size: WelcomeMetrics.neverSign)).foregroundStyle(WhooshPalette.accent)' in never
                                                       and "Text(FirstStartWords.nothingSent).phoneText(WelcomeMetrics.actText).foregroundStyle(WhooshPalette.label)" in never
                                                       and "emphasized" not in never[:never.find(".overlay(alignment: .top)")] and "Label(FirstStartWords.nothingSent" not in off
                                                       and ".padding(.top, WelcomeMetrics.neverTop)" in never,
                                                       "step 5's promise as drawn (brand.css:54 `.never`): 14 regular in the first ink, the shield in the accent, 10 under a hairline"))
    cc_r4, try_r4 = text.get("WelcomeCoachContent.swift", ""), text.get("WelcomeTryIt.swift", "")
    r.case("IP-quickstart-src.try-inline", lambda: ("static func line(_ w: WelcomeCoachContent.Words) -> Text {" in coach
                                                    and 'Text(w.line + " ").foregroundStyle(WhooshPalette.secondaryLabel) + Text(bold).fontWeight(.semibold).foregroundStyle(WhooshPalette.label)' in coach
                                                    and "bold: FirstStartWords.tryIt" in cc_r4 and "FirstStartWords.tryIt" not in try_r4,
                                                    "step 2's line is ONE Text of two runs: the paragraph, then \"Try it: type a word.\" semibold in the first ink (`.coach p b`)"))
    smp_r4 = stg[stg.find("struct WelcomeSample:"):stg.find("struct WelcomeSampleTag")]
    r.case("IP-quickstart-src.sample-time", lambda: (".foregroundStyle(selected ? WhooshPalette.onAccent : WhooshPalette.secondaryLabel)" in smp_r4
                                                     and ".compositingGroup()\n                    .shadow(color: WhooshGlass.shadow" in smp_r4
                                                     and "static let samplePadLead: CGFloat = 16" in stepm,
                                                     "a sample line's time in the second ink (white when selected); the card ONE layer under its one shadow (white, not grey); padding 11 14 12 16 (`.smp`)"))
    # Round r4 points 7 to 9: the signs at the drawn size, one spark (the Mac's), steps 7 and 8's stage at the drawn height
    sorting = re.findall(r'"(line\.3\.horizontal[^"]*)"', allt)
    r.case("IP-quickstart-src.signs-as-drawn", lambda: ("static let signShare: CGFloat = 0.7" in stepm and "static var capSign: CGFloat { 24 * signShare }" in met
                                                       and "static let nodeRing: CGFloat = 56" in met and "static var nodeSign: CGFloat { 26 * signShare }" in met
                                                       and "static var rowSign: CGFloat { 17 * signShare }" in stepm and "static var kickSign: CGFloat { 14 * signShare }" in stepm
                                                       and "Image(systemName: symbol).font(.system(size: WelcomeMetrics.kickSign, weight: .semibold))" in coach
                                                       and len(sorting) >= 2 and set(sorting) == {"line.3.horizontal.decrease"},
                                                       "signs at the drawn size (a box of b drawn as an SF sign of b x 0.7): tiles 24, rings 56 with 26, rows 17, the card's "
                                                       "small title 14 semibold; sorting is one sign wherever it is drawn: %s" % sorted(set(sorting))))
    sparks = re.findall(r'"(sparkles?|sparkle\.[^"]*|wand[^"]*|star[^"]*)"', allt)
    r.case("IP-quickstart-src.one-spark", lambda: (len(sparks) >= 5 and set(sparks) == {"sparkles"},
                                                  "the model, AI, Replies and the Draft mark: one sign, the Mac's (Sources/Features/FirstStart and the Mac's settings use sparkles): %s" % sparks))
    r.case("IP-quickstart-src.stage-tops", lambda: (".padding(.top, WelcomeMetrics.aiStageTop)" in later_r4 and ".padding(.top, WelcomeMetrics.repliesDraftTop)" in later_r4
                                                   and "static let aiStageTop: CGFloat = 40 - 16" in stepm and "static let repliesDraftTop: CGFloat = 52 - 16" in stepm,
                                                   "step 7's title 40 and step 8's draft 52 under the stage's top (g0.mjs frames 7, 8 `col(…, t)`)"))
    # Round r4, step 5 against the ACCEPTED frame (lead: index.html figure s5; check-real.html's s5 is older)
    r.case("IP-quickstart-src.privacy-as-accepted", lambda: ("WelcomeDotLine().stroke(WelcomeRingStyle.link, style: WelcomeRingStyle.line)" in diag
                                                             and "WelcomeDotLine().stroke(WelcomeRingStyle.ink, style: WelcomeRingStyle.line)" in diag
                                                             and "if phone { Capsule().fill(WhooshPalette.fill)" in diag and "d[.bottom] - (phone ? WelcomeMetrics.phoneNameBottom : WelcomeMetrics.macNameBottom)" in diag
                                                             and ".padding(.top, WelcomeMetrics.privacyTop)" in stg and "static let privacyTop: CGFloat = 44" in stepm
                                                             and "WelcomeMetrics.offSign" in diag and "WelcomeMetrics.pitSign" in diag and "WelcomeMetrics.linkSign" in diag,
                                                             "step 5 as index.html's s5: the phone's notch, the lock on the dotted link, the Mac on its dotted base with its name lower, "
                                                             "the signs at the drawn size, the picture 44 lower (`.pv` centred)"))
    # Grant 43 (lead, 21 Nov): the draft card's token, added to Sources/Design by a patch file the lead applies; its words white on it
    def draft_token():
        pp = os.path.join(ROOT, "_captures", "welcomephone", "outside-design-draftcard.patch")
        pt = open(pp, encoding="utf-8").read() if os.path.exists(pp) else ""
        plus = [l for l in pt.splitlines() if l.startswith("+") and not l.startswith("+++")]
        minus = [l for l in pt.splitlines() if l.startswith("-") and not l.startswith("---")]
        token = "public static let draftCard = ThemeColor(light: RGBA(hex: 0x3D3F46), dark: RGBA(hex: 0x12131B))   // .draftx over the stage, opaque"
        pal = open(os.path.join(ROOT, "Sources", "Design", "WhooshPalette.swift"), encoding="utf-8").read()
        applied = pal.count(token) == 1   # round r5 (run local8): the join applied the patch; the palette holds the line, the patch file is not in that tree
        ok = (".fill(WhooshPalette.draftCard))" in later_r4 and later_r4.count(".foregroundStyle(WhooshPalette.onAccent)") >= 3 and "WhooshPalette.background" not in later_r4[later_r4.find("struct WelcomeRepliesStage"):later_r4.find("struct WelcomeNeedRow")]
              and (applied or (plus == ["+    " + token] and not minus)))
        return ok, "step 8's draft card on WhooshPalette.draftCard, its words and mark white; the token in the palette %r, or the patch adds exactly that line: %d added, %d removed" % (applied, len(plus), len(minus))
    r.case("IP-quickstart-src.draft-card-token", draft_token)
    # Round r5 (lead, 21 Nov 09:50, run local8): the eleven picture points
    stg5, diag5, add5, acc5, later5, needs5, scan5, parts5 = (text.get(f, "") for f in ("WelcomeStages.swift", "WelcomeDiagrams.swift", "WelcomeAddCard.swift", "WelcomeAccountViews.swift",
                                                                                      "WelcomeLaterSteps.swift", "WelcomeAINeeds.swift", "WelcomeScanViews.swift", "WelcomeStepParts.swift"))
    try5 = text.get("WelcomeTryIt.swift", "")
    r.case("IP-quickstart-src.stage-cols", lambda: ((stg5 + try5).count("WelcomeSampleTag().offset(y: WelcomeMetrics.sampleTagTop)") == 3 and (stg5 + try5).count("            WelcomeSampleTag()\n") == 0
                                                    and (stg5 + try5).count(".padding(.top, WelcomeMetrics.sampleColTop)") == 2 and ".padding(.top, WelcomeMetrics.labelsColTop)" in stg5
                                                    and "static let sampleColTop: CGFloat = 46 - 16" in stepm and "static let labelsColTop: CGFloat = 34 - 16" in stepm and "static let sampleTagTop: CGFloat = 10 - 16" in stepm,
                                                    "steps 2, 3, 4: \"SAMPLE MAIL\" 10 under the stage's top, the column 46 (34 on step 4) under it (g0.mjs `col`, `.smptag{top:10px}`)"))
    node5 = diag5[diag5.find("struct WelcomeNode"):diag5.find("enum WelcomeRingStyle")]
    r.case("IP-quickstart-src.node-cards", lambda: ("background(Circle().fill(WhooshPalette.background))" in node5 and "sampleTint" not in node5
                                                    and ".overlay(RoundedRectangle(cornerRadius: WelcomeMetrics.nodeCaptionRadius, style: .continuous).strokeBorder(WhooshPalette.separator" in node5,
                                                    "step 4: the rings and their caption cards on the page's ground, each caption with its hairline (brand.css:95 `.node i,.node span`)"))
    r.case("IP-quickstart-src.add-card-spaces", lambda: (all(s in add5 for s in (".padding(.bottom, WelcomeMetrics.addTitleGap)", ".padding(.bottom, WelcomeMetrics.addLeadGap)",
                                                                              "field(.address, AddAccountWords.addressPlaceholder, secure: false).padding(.bottom, WelcomeMetrics.addFieldGap)",
                                                                              "field(.password, AddAccountWords.passwordPlaceholder, secure: true).padding(.bottom, WelcomeMetrics.addFieldGap)",
                                                                              ".padding(.bottom, WelcomeMetrics.addHintGap)", ".padding(.top, max(0, WelcomeMetrics.addButtonTop - WelcomeMetrics.addHintGap))",
                                                                              "            .padding(.bottom, WelcomeMetrics.addCapGap)"))
                                                         and "addCapTop" not in add5 and ".padding(.top, WelcomeMetrics.addColTop)" in acc5
                                                         # round 5: the card's column is the fold's layout (ruling M2), spacing 0, leading, as the VStack it replaced
                                                         and "WelcomeFoldStack(end: cardEnd) {\n            Text(AddAccountWords.welcomeTitle)" in add5,
                                                         "screen 6's card: the drawn spaces 4, 14, 6, 10, 12, collapsed as CSS collapses two margins that meet (brand.css:63-64 `.addc`), 14 under the safe area's top"))
    r.case("IP-quickstart-src.keyboard-whole", lambda: (".defaultScrollAnchor(.bottom, for: .sizeChanges)" in acc5,
                                                        "screen 6: when the keyboard takes the room the content's foot stays at the room's foot (no control cut by the keyboard's edge)"))
    r.case("IP-quickstart-src.stage-lines", lambda: ("Text(text).phoneText(WelcomeMetrics.stageLine)" in later5 and "TextStyleToken(size: 15.5, lineHeight: 18.6," in stepm,
                                                     "step 7's three stage lines on the drawn 15.5 line, the 20 dot setting each row: 30 apart (brand.css:57 `.stg-l`)"))
    r.case("IP-quickstart-src.scan-as-drawn", lambda: ("if camera { cameraOrder } else {" in parts5 and "Text(WelcomePhoneWords.scanNote)" in scan5
                                                       and "WelcomeKey(control: WelcomeControls.cancel, kind: .plain)" in scan5 and "WelcomeKey(control: WelcomeControls.noMac, kind: .quiet)" in scan5
                                                       and "static let frameSide: CGFloat = 204" in met,
                                                       "6a: the title and its line at the top, the 204 frame in the middle, the hold line and the note, Cancel and No Mac yet as two keys left and right"))
    # r7 R3.3 (lead, 9ef8fa84d plain phone: step 7's card top 401.6 -> 385.4, drawn 402.5): Writing read off with its key AND the amber "off"
    # under its line, a 16 line more (rowSmall's 16); a line whose key is drawn carries no second "off" (as Sorting): the card keeps its top
    r.case("IP-quickstart-src.ai-key-no-second-off", lambda: ("warn: v[2].missing && v[2].key == nil ? v[2].word.nilIfEmpty : nil" in needs5,
                                                              "step 7: Writing's amber \"off\" under its line only while no key is drawn on its title line"))
    add_c1 = text.get("WelcomeAddCard.swift", "")
    r.case("IP-quickstart-src.focus-request-wins", lambda: ("if let f, let i = superseded.firstIndex(of: f) {" in add_c1 and "if let p = pending, p != f { superseded.append(p) }" in add_c1,
                                                           "screen 6 (ruling C1.2): a field focus arriving for a request the form replaced before it landed is not written back into the model"))
    r.case("IP-quickstart-src.state-off-quiet", lambda: ("ok: v[0].met, quiet: !v[0].met)" in needs5 and "ok: v[1].met, quiet: !v[1].met," in needs5,
                                                         "step 7: a state not met (\"off\") in the second ink, a met one green; never the link colour"))
    wall5 = text.get("WelcomeNotifyWall.swift", "")
    notice5 = wall5[wall5.find("struct WelcomeNotice:"):wall5.find("struct WelcomeNoticePicture")]
    pic5 = wall5[wall5.find("struct WelcomeNoticePicture"):wall5.find("enum WelcomeSampleEmblems")]
    r.case("IP-quickstart-src.notice-emblem", lambda: ("WelcomeNoticePicture(sender: line.sender, banner: banner)" in notice5 and "FirstStartMedallion" not in notice5
                                                       and "if NoticeSettings.icon == .accountEmblem, let mark = WelcomeSampleEmblems.bySender[sender]" in pic5
                                                       and "EmblemMark(glyph: EmblemLibrary.resolve(mark.iconId), colourHex: mark.colourHex" in pic5
                                                       and ".overlay(alignment: .bottomTrailing) { badge.offset(" in pic5
                                                       and 'Bundle.main.url(forResource: "mac-main-sample", withExtension: "json")' in wall5 and "core." not in wall5,
                                                       "8a: each sample notice carries the sample sender's account emblem with the app's icon at its corner (the default of "
                                                       "\"Icon on a notice\"), from the bundled sample, no engine read; the app's mark alone only when the setting says so"))
    tryt7 = text.get("WelcomeTryIt.swift", "")
    r.case("IP-quickstart-src.r7-lines", lambda: ("Text(w.kicker).phoneText(WelcomeMetrics.kickText, emphasized: true)" in coach
                                                  and "phoneText(WelcomeMetrics.kickText).foregroundStyle(WhooshPalette.tertiaryLabel)" in coach
                                                  and "Text(verbatim: line.sender).phoneText(WelcomeMetrics.cardSender, emphasized: true)" in stg
                                                  and "Text(verbatim: line.subject).phoneText(WelcomeMetrics.cardSubject)" in stg
                                                  and ".overlay(Capsule().strokeBorder(WhooshPalette.focusHalo, lineWidth: WelcomeMetrics.tryFieldRing))" in tryt7
                                                  and "if !flow.tryText.isEmpty, flow.tryFocused {" in tryt7
                                                  and "WelcomeSample(line: l).offset(x: WelcomeMetrics.swipeStrip)" in stg and "static let swipeStrip: CGFloat = 128" in stepm
                                                  and "TextStyleToken(size: 13, lineHeight: 16," in stepm,
                                                  "lead r7: the card's small lines 16.9 (\"Step n of 10\" in the third grey), the sample lines 18 and 17.5, step 2's field with its "
                                                  "resting halo and its clear key only while it types, step 3's strip 128"))
    r.case("IP-quickstart-src.caps-gap", lambda: ("            .padding(.top, WelcomeMetrics.capsTop)\n            .accessibilityElement(children: .contain).whooshAx(\"iphone-welcome.swipes\")" in stg
                                                  and "static let capsTop: CGFloat = 12" in stepm,
                                                  "step 3's tiles 12 + the stack's 10 under the third line (`.caps{margin-top:12px}` in the column's `gap:10px`: no collapse)"))
    r.case("IP-quickstart-src.oauth-gap", lambda: ("AddAccountOAuthView(model: model, prefix: prefix)\n                    .background { Color.clear.whooshAx(" in add5
                                                   and "                    .padding(.bottom, WelcomeMetrics.addHintGap)\n            }" in add5,
                                                   "screen 6: the sign-in block keeps the card's 12 under it before Continue (brand.css:64), measurable"))
    r.case("IP-quickstart-src.lines-framed", lambda: (".frame(height: WelcomeMetrics.cardSender.lineHeight)" in stg and ".frame(height: WelcomeMetrics.cardSubject.lineHeight)" in stg
                                                      and coach.count(".frame(height: WelcomeMetrics.kickText.lineHeight)") == 2
                                                      and "TextStyleToken(size: 14.5, lineHeight: 18," in stepm and "static let nodeTitle = TextStyleToken(size: 14, lineHeight: 17," in stepm,
                                                      "the sample card's two lines, the card's small title and its step line framed at their tokens' line heights "
                                                      "(the card 60, the caption 40, as drawn)"))
    # The owner: every colour a token of Sources/Design (grants 43 and 45 by patch files)
    def no_typed_colour():
        code5 = {f: "\n".join(l.split("//")[0] for l in t.splitlines()) for f, t in text.items()}
        typed = sorted("%s: %s" % (f, m) for f, t in code5.items() for m in re.findall(r"Color\((?:red:|\.sRGB|white:|hue:)[^)]*\)?", t))
        token = "public static let iconShadow = ThemeColor(light: RGBA(8, 34, 110, 0.28), dark: RGBA(8, 34, 110, 0.28))"
        pal = open(os.path.join(ROOT, "Sources", "Design", "WhooshPalette.swift"), encoding="utf-8").read()
        pp = os.path.join(ROOT, "_captures", "welcomephone", "outside-design-iconshadow.patch")
        pt = open(pp, encoding="utf-8").read() if os.path.exists(pp) else ""
        plus = [l for l in pt.splitlines() if l.startswith("+") and not l.startswith("+++")]
        minus = [l for l in pt.splitlines() if l.startswith("-") and not l.startswith("---")]
        granted = pal.count(token) == 1 or (plus == ["+    " + token] and not minus)
        used = "WhooshPalette.iconShadow.color(scheme)" in text.get("WelcomeAppIcon.swift", "")
        return (not typed and granted and used,
                "colours typed by hand in the part: %s; the icon's shadow from WhooshPalette.iconShadow %r, its token in the palette or its patch %r" % (typed or "none", used, granted))
    r.case("IP-quickstart-src.no-typed-colour", no_typed_colour)
    # Lead, 23 Nov (the owner): no timeline of the part ticks after its thing is over:
    # every TimelineView is paused by a named state (never a value computed from Date() once in a body), and the lift leaves the tree at its end
    lift5, feat5 = text.get("WelcomeLift.swift", ""), text.get("WelcomePhoneFeature.swift", "")
    def timelines_stop():
        tls = re.findall(r"TimelineView\(([^\n]*)", "\n".join(code5_all.values()))
        bad = [x for x in tls if "Date()" in x or not re.match(r"\.animation\((?:minimumInterval: [^,]+, )?paused: [A-Za-z_][A-Za-z0-9_.]*\)\)", x)]
        ends = ("@State private var over = false" in lift5 and "over = true\n            onEnd()" in lift5
                and "WelcomeLift(start: start, onEnd: { flow.endLift(id) })" in feat5 and "func endLift(_ id: Int) { if id == liftId { liftStart = nil } }" in text.get("WelcomePhoneFlow.swift", ""))
        return (bool(tls) and not bad and ends,
                "TimelineViews in the part: %d, paused by a value read once or not by a state: %s; the lift ends by its state and leaves the tree %r" % (len(tls), bad or "none", ends))
    code5_all = {f: "\n".join(l.split("//")[0] for l in s.splitlines()) for f, s in text.items()}
    r.case("IP-quickstart-src.timelines-stop", timelines_stop)
    fit5 = text.get("WelcomeSceneFit.swift", "")
    r.case("IP-quickstart-src.parts-own-step", lambda: ("parts.values.filter { $0.owner == step }" in fit5 and '"\\(owner)/\\(rank)"' in fit5
                                                        and ".onChange(of: step) { _, _ in need = 0; drawnDrop = 0 }" in fit5
                                                        and ".environment(\\.welcomeSceneOwner, flow.step.number)" in coach and ".environment(\\.welcomeSceneStep, flow.step.number)" in coach,
                                                        "the one fit counts only the parts the step on screen drew, and a step change starts its height again (round 5)"))
    def row_drawn():
        # round 6 RED 1: the served fit is the one the pass draws (written in the body, beside the overlay that reads the same value), and an
        # absent scene, a box of another step or drop, or a foot of another layout is never served for it
        code = "\n".join(l.split("//")[0] for l in fit5.splitlines())
        want = ["let _ = WelcomeSceneLog.drawn(fit, step: step, room: room, need: need, needDrop: drawnDrop, parts: own, fill: fill)", "if fit.shown {",
                "guard fit.shown else { return [] }", "$0.value.drop == fit.drop && $0.value.owner == step",
                "static var footInForce: Bool { fit.shown && foot.step == step && foot.drop == fit.drop }",
                "WelcomeSceneBox(rect: g.frame(in: .global), drop: drop, owner: owner)"]
        missing = [w for w in want if w not in code]
        stale = re.findall(r"onChange\(of: fit[^\n]*WelcomeSceneLog\.(?:live|fit|drawn)", code)
        return (not missing and not stale, "the row's fit from the drawing pass; missing %s; written by a change callback %s" % (missing or "none", stale or "none"))
    r.case("IP-quickstart-src.scene-row-drawn", row_drawn)
    def boxes_in_update():
        # round 2 (23c4ecfa3): step 3's box log stayed as first laid out ({'3/0': 23}) while its height and foot were read at drop 2: the box log is
        # written where a view is built from the boxes (backgroundPreferenceValue), never by a preference change callback
        code = "\n".join(l.split("//")[0] for l in fit5.splitlines())
        ok = ".backgroundPreferenceValue(WelcomeSceneBoxKey.self) { b in" in code and "WelcomeSceneLog.boxes = b" in code and "onPreferenceChange(WelcomeSceneBoxKey" not in code
        return ok, "the scene's box log written in the update that lays the boxes out, not by a change callback: %r" % ok
    r.case("IP-quickstart-src.scene-boxes-in-update", boxes_in_update)
    def no_slide():
        # round 2 (23c4ecfa3): step 4's foot read at 324.9 and 312.0 on its way to 308, step 8's tag at -5.6: a new fit's place is taken at once
        code = "\n".join(l.split("//")[0] for l in fit5.splitlines())
        # round 3: on the room, after the overlay that places the scene (inside the scene it did not reach the scene's own place)
        ok = "\n            .transaction(value: fit) { $0.animation = nil }" in code and code.index(".transaction(value: fit)") > code.index(".scaleEffect(fit.scale")
        return ok, "the scene's place, scale and parts for a new fit are not animated (the stage's own transition keeps its fade): %r" % ok
    r.case("IP-quickstart-src.scene-no-slide", no_slide)
    def card_ease():
        # round 3 (831090e10): step 4's card read at 341.9 on its way from 410.0 to 324.0 after two equal reads; the app counts each ease of the
        # card's height to its end (the animation's own completion, no timer) and serves it; the row serves the scene's height at its drop
        code = "\n".join(l.split("//")[0] for l in coach.splitlines())
        fcode = "\n".join(l.split("//")[0] for l in fit5.splitlines())
        ok = ("WelcomeSceneLog.cardMoves += 1" in code and "{ wordsHeight = h } completion: {" in code and "WelcomeSceneLog.cardMoves - 1" in code
              and '"card_moving": cardMoves > 0' in fcode and '"drawn_h": Double(fit.height)' in fcode and "height: left)" in fcode)
        return ok, "the card's ease counted to its end and served; the scene's height at its drop served: %r" % ok
    r.case("IP-quickstart-src.card-ease-served", card_ease)
    def fold_one_way():
        # round 5 (build 8d95521bb: the closed Duo hung in the graph update inside WelcomeAddFoldPart.body): no geometry report of the part
        # whose action reaches an object (`x.report(`, `x.set(`, `x = `) is followed in the same body by a padding, offset, frame or position
        # that reads that object; the visible end comes from the scroll view's own size into a Layout (WelcomeFoldStack). FL84's reader
        # (checks/iphone/lib/geomloop.py) looks for a NAME the action assigns and a mover that reads it: 6a9ce6a1b's action called a method
        # (`fold.report(name, p)`) and its mover read a method (`fold.top(name)`), so it found nothing (r26/geomloop-on-6a9ce6a1b-fold.txt)
        bad = []
        for f, src in sorted(text.items()):
            code = "\n".join(l.split("//")[0] for l in src.splitlines())
            for m in re.finditer(r"\.onGeometryChange\(", code):
                rest = code[m.end():]
                body_end = rest.find("\n    }")   # the end of the enclosing body or func
                chain = rest[:body_end if body_end >= 0 else len(rest)]
                action = chain[:chain.find("\n", chain.find(")"))]
                for rcv in set(re.findall(r"\b([A-Za-z_][\w.]*?)\.(?:report|set\w*|room|leave)\(", chain[:400])):
                    for mv in re.finditer(r"\.(?:padding|offset|frame|position)\((?!in:)([^\n]*)", chain):   # a modifier, not the proxy's frame(in:)
                        if rcv + "." in mv.group(1):
                            bad.append("%s: a part's measure reaches %s, a later .%s reads it" % (f, rcv, mv.group(0)[1:40]))
        fold = text.get("WelcomeAddFold.swift", "")
        built = "struct WelcomeFoldStack: Layout" in fold and "WelcomeFoldStack(end: cardEnd)" in text.get("WelcomeAddCard.swift", "") and "WelcomeFoldStack(end: fold > 0" in text.get("WelcomeAccountViews.swift", "")
        return (not bad and built, "no part's measure feeds its own move (%s); the fold a Layout fed by the scroll's own size %r" % (bad or "none", built))
    r.case("IP-quickstart-src.fold-no-measure-under-move", fold_one_way)
    r.case("IP-quickstart-src.need-with-its-drop", lambda: (".modifier(WelcomeSceneNeedProbe())" in fit5 and "WelcomeSceneNeed(height: g.size.height, drop: drop)" in fit5
                                                            and "drawnDrop = fit.drop" not in fit5,
                                                            "the scene's height and the drop it was laid out at come from the layout together (round 4: step 5 cut in French on the closed Duo)"))
    r.case("IP-quickstart-src.replies-leaves-whole", lambda: (".environment(\\.welcomeSceneLeavesAfterBody, flow.step == .replies)" in coach
                                                              and ".environment(\\.welcomeSceneBodySmall, smallBody)" in coach
                                                              and "absentAllowed: absentAllowed || (leavesAfterBody && bodySmall)" in fit5,
                                                              "ruling Q7: step 8's scene leaves whole under 0.8 once the card's body is on its smallest step"))
    r.case("IP-quickstart-src.scene-fit", lambda: ("WelcomeSceneFit(fill: flow.step == .notify, absentAllowed: flow.step == .privacy, onTight: { if $0 { smallBody = true } }) {" in coach
                                                   and ".scaleEffect(fit.scale, anchor: fit.moved ? .bottom : .top)" in fit5 and "if fit.shown {" in fit5
                                                   and (stg5 + try5 + later5).count(".scenePart(") >= 6
                                                   and ".fixedSize(horizontal: false, vertical: !fill)" in fit5 and "static let sceneMinScale: CGFloat = 0.8" in stepm,
                                                   "a coach step's scene drops whole parts by need, then scales, its lesson never leaves (only step 5's scene may be absent, then out of the tree); never cut"))
    rep5 = text.get("WelcomeReplies.swift", "")
    r.case("IP-quickstart-src.labels-never-cut", lambda: ("VStack(alignment: .trailing, spacing: WhooshSpacing.s8) {\n                HStack(spacing: WhooshSpacing.s8) { leading; Spacer(minLength: 0); quiet }\n                go" in coach
                                                          and ".lineLimit(1).minimumScaleFactor(WelcomeMetrics.labelMinScale)" in diag5
                                                          and ".lineLimit(1).minimumScaleFactor(WelcomeMetrics.labelMinScale)" in stg
                                                          and "VStack(alignment: .leading, spacing: WhooshSpacing.s6) { options(c) }" in rep5
                                                          and "static var labelMinScale: CGFloat { WhooshTypography.caption.size / PhoneType.footnote.size }" in stepm,
                                                          "keys wrap the go key to its own line, step 8's options stack, one-line labels scale to the design's smallest step: none cut"))
    # Owner, 8 Nov: [words not kept]. A sentence passes only as a catalogue key with all 14 languages; a list in docs/lanes counts for nothing.
    def catalogued():
        langs = catalogue if catalogue is not None else catalogue_languages(CATALOGUE)
        keys = literal_keys(text)
        short = sorted(k for k in keys if set(LANGS) - set(langs.get(k, [])))
        return (bool(keys) and not short, "%d literal sentences; %d lack a language: %s" % (len(keys), len(short), short[:6]))
    r.case("IP-quickstart-src.catalogue", catalogued)


def judge(ctl, clock, mode, folder=FOLDER, secrets=None, catalogue=None):
    r = Run(ctl, clock)
    source_cases(r, folder, catalogue)
    if ctl is None:
        r.cases.append(("IP-quickstart-driven", "NOT JUDGED", "no phone app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)"))
        return r.cases
    if mode == "add":
        if not secrets:
            r.cases.append(("IP-quickstart-3", "NOT JUDGED", "no shared server: run as kind `s` (--with-mac --shared-server, WHOOSH_SHARED_SERVER)"))
            return r.cases
        add_cases(r, *secrets)
        return r.cases
    # Round 17: only the welcome's OWN step says it was left. A wrong screen word with the step on 'first' is the app's defect, judged by
    # starts-step-1 (it fails and names the word), never hidden as not judged.
    step0, word0 = r.step().get("step"), ctl.uistate().get("surface")
    if step0 == "done":
        r.cases.append(("IP-quickstart-driven", "NOT JUDGED", "the welcome was left before the check (step %r, screen word %r): run with RIG_LEAVE_WELCOME "
                                                              "empty (docs/IPHONE-DIGEST.md)" % (step0, word0)))
        return r.cases
    walk_cases(r)
    return r.cases


def report(cases):
    for cid, verdict, detail in cases:
        print("%-44s %-10s %s" % (cid, verdict, detail))
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| mutant | case it turns red | how it is made |")
    print("|---|---|---|")
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        if line.startswith("# MUT "):
            print("| " + " | ".join(p.strip() for p in line[len("# MUT "):].split("|")) + " |")
    f = sum(1 for c in cases if c[1] == "FAIL")
    u = sum(1 for c in cases if c[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(cases), f, u))
    return 0 if f == 0 and u == 0 and cases else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    return run_app(argv)


def run_app(argv):
    from lib.ctl import Ctl, CouldNotDrive
    mode = "add" if "--add" in argv else "walk"
    sock = os.environ.get("WHOOSH_IPHONE_SOCKET_DIR") if mode == "add" else None
    try:
        ctl = Ctl(sock or os.environ.get("WHOOSH_SOCKET_DIR", "")).connect()
    except CouldNotDrive:
        ctl = None
    secrets = None
    if mode == "add" and os.environ.get("WHOOSH_SHARED_SERVER", "").strip():
        from lib import sharedserver
        fake = sharedserver.mailfake()
        secrets = (fake.ADDRESS, fake.PASSWORD, fake.PASSWORD + "-wrong")
    try:
        return report(judge(ctl, Clock, mode, secrets=secrets))
    finally:
        if ctl is not None:
            ctl.close()


# ---------------------------------------------------------------- the selftest: a stand-in phone written from the brief and the drawing, never from the app
class Unread(Exception):
    pass


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, d):
        self.t += d


STEPS = {"1": "first", "2": "search", "3": "swipes", "4": "labels", "5": "privacy", "6": "account", "7": "ai", "8": "replies", "8a": "notify"}
ORDER = ["1", "2", "3", "4", "5", "6", "7", "8", "8a"]


# Round 4 (the owner's pictures of 24 Nov 08:22 and 08:23): the stand-in follows the sources it is run against for the try-it's lines and
# rules, the add card's one-key form and the fold, so a case is seen red on an older tree's files (the self-test: this tree's).
STANDIN_SRC = {"folder": None, "sample": None}


def standin_text(name):
    path = os.path.join(STANDIN_SRC["folder"] or FOLDER, name)
    return open(path, encoding="utf-8").read() if os.path.exists(path) else ""


def standin_sample():
    path = STANDIN_SRC["sample"] or os.environ.get("QS_SAMPLE_SWIFT") or os.path.join(ROOT, "Sources", "Features", "FirstStart", "FirstStartSample.swift")
    text = open(path, encoding="utf-8").read()
    rules = [(pat.replace("\\\\", "\\"), i) for pat, i in re.findall(r'\("([^"]+)", "(m\d+)"\)', text[text.find("static let meaning"):])]
    senders = {m.group(1): m.group(2) for m in re.finditer(r"^\s*(m\d+)\|([^|]*)\|", text, re.M)}
    return rules, senders


SHADOW = (218, 222, 227, 231, 235, 239, 241, 243, 244, 245)   # r8 R8.4: the lead's grey column under the Scan card's foot (phone picture, every 4 pt)


class StandIn:
    """The quick start as the brief says it behaves. `server` is the loopback mail server of --add: (address, password); None on the fixture launch."""
    def __init__(self, mut=(), server=None):
        self.mut, self.server = set(mut), server
        self.screen, self.surface, self.refusal = "1", SURFACE, ""
        self.camera, self.asked_on, self.lift, self.answer = 0, "", 0, ""
        self.focus, self.buf, self.fields = "", "", {"address": "", "password": ""}
        self.kb = False
        self.manual, self.error, self.engine, self.inbox = False, "", 0 if server else 30, server is None
        self.added = 0
        self.replaying, self.opener, self.seen, self.last_end = False, "", False, ""
        self.paired = True
        self.accounts, self.m17, self.add_returns, self.add_appears, self.add_leaves, self.add_fields = 30, False, 0, 0, 0, {"address": "", "password": ""}
        self.add_focus = ""
        self.known = True
        self.rep = {"draft": "on-demand", "search": "sent-inbox", "voice": "100", "open": ""}
        self.applied = False
        self.meaning = "notDownloaded"
        # r7: the AI settings' first page the step 7 key opened ("" while none); a phone whose download runs (the owner's) holds "downloading"
        # after the Download tap (QS_STANDIN_DOWNLOAD_RUNS=1, or the mutant search-two-lines); a test copy's download is refused at once
        self.ai_root = ""
        # r7 R3.2: the lead's devices (9ef8fa84d) show 'downloading' after the tap: the test copy's download RUNS (the earlier "refused at once"
        # was the stand-in's belief, not the app's). A refused download is modelled only on the mutant download-refused.
        self.download_runs = "download-refused" not in self.mut
        self.no_accounts = False
        self.try_text, self.try_focused = "", False
        self.transfer = False
        self.stale = None   # a word another screen wrote over the welcome's (the inbox's appear write, round 4)
        if "camera-on-open" in self.mut:
            self.camera = 0

    def has(self, m):
        return m in self.mut

    def controls(self):
        sc = self.screen
        if self.surface != SURFACE:
            return []
        typing = self.try_focused and not self.has("try-card-stays")
        two = [TRY_FIELD] + ([TRY_CLEAR] if self.try_text and (self.try_focused or self.has("clear-at-rest")) else []) + ([TRY_DONE] if typing else [BACK, SKIP, NEXT])
        c = {"1": [SKIP, NEXT], "2": two, "6": [ADDRESS, PASSWORD, ADD_GO, MANUAL, SCAN, BACK, SKIP], "6a": [CANCEL, NO_MAC], "6a-r": [AGAIN, NO_MAC],
             "8a": [BACK, NOT_NOW, ALLOW], "7": ([SORTING_ON] if self.sorting_key() else []) + ([WRITING_KEY] if self.writing_key() else []) + ([DOWNLOAD] if self.meaning in ("notDownloaded", "failed") else []) + [BACK, SKIP, NEXT]}.get(sc, [BACK, SKIP, NEXT])
        if sc == "6b":
            c = [ADDRESS, PASSWORD, ADD_GO, DETAILS, MANUAL, SCAN, BACK, SKIP]
        if sc == "8a" and self.has("control-untapped"):
            c = c + [W + "extra"]
        return c

    def go(self, sc):
        self.screen = sc
        if sc == "6" and self.has("camera-on-open"):
            self.camera += 1
            self.asked_on = "account"

    def click(self, ax):
        if ax.startswith(PV) and self.screen == "6" and self.surface != ADD_SCREEN:
            return self.pv_click(ax[len(PV):])
        if (ax == W + "add.oauth.sign-in" and self.screen == "6" and self.surface != ADD_SCREEN and not getattr(self, "oauth", False)
                and self.pv_kind() == "microsoft" and not self.has("qs-entry-sign-in-dead")):
            self.pv_signed = True              # unit PP1: at entry, one press: the servers found, then the sign-in's held sheet
            return {"ok": True}
        if ax == W + "test-sheet-cancel":
            self.pv_signed = False
            return {"ok": True}
        if ax == "iphone-inbox.back" and self.surface == INBOX:
            self.surface, self.m17 = "iphone-mailboxes", False
            return {"ok": True}
        if ax == "iphone-mailboxes.chip.more" and self.surface == "iphone-mailboxes":
            self.m17 = True
            return {"ok": True}
        if ax == "iphone-mailboxes.add-account" and self.surface == "iphone-mailboxes" and self.m17:
            if self.has("plus-dead"):
                return {"ok": True}
            self.add_appears += 1
            if self.has("add-screen-dropped"):
                self.add_leaves += 1
                return {"ok": True}
            self.surface, self.stale = ADD_SCREEN, None
            return {"ok": True}
        if self.surface == ADD_SCREEN and ax in (ADD_SCREEN + ".add.address", ADD_SCREEN + ".add.password"):
            self.add_focus = ax.rsplit(".", 1)[1]
            return {"ok": True}
        if self.surface == ADD_SCREEN and ax == ADD_SCREEN + ".add.continue":
            ok = self.add_fields["address"] == FIXTURE_ADDRESS and self.add_fields["password"] == FIXTURE_PASSWORD and not self.has("second-add-refused")
            if ok:
                self.accounts += 1; self.add_returns += 1; self.surface = "iphone-mailboxes"
            return {"ok": True}
        if ax == "iphone-mailboxes.settings" and self.surface == "iphone-mailboxes":
            self.surface = "iphone-settings"
            return {"ok": True}
        if ax in (TRANSFER_ON, TRANSFER_OFF):
            self.transfer = ax == TRANSFER_ON
            return {"ok": True}
        if ax == SHOW_AGAIN_DOOR:
            self.stale = None
            if not self.has("replay-not-shown"):
                self.opener, self.surface, self.screen, self.replaying = self.surface, SURFACE, "1", True
            return {"ok": True}
        if ax == ADD_ACCOUNT and self.surface == INBOX and self.no_accounts:
            if not self.has("add-account-dead"):
                self.surface, self.stale = ADD_SCREEN, None
            return {"ok": True}
        if ax == ADD_SCREEN + ".key.way-out" and self.surface == ADD_SCREEN:
            self.surface = INBOX
            return {"ok": True}
        if ax.startswith(W + "replies.") and self.screen == "8":
            parts = ax[len(W + "replies."):].split(".")
            if len(parts) == 1:
                self.rep["open"] = "" if self.rep["open"] == parts[0] else parts[0]
            elif self.rep["open"] == parts[0]:
                if not self.has("replies-pick-dead"):
                    self.rep[parts[0]] = parts[1]
                self.rep["open"] = ""
            return {"ok": True}
        if ax == DOWNLOAD and self.screen == "7" and self.meaning == "notDownloaded":
            if not self.has("ai-download-dead"):
                self.meaning = "downloading" if self.download_runs else "failed"   # a test copy's download is refused at once (MeaningModelStore: no loopback address)
            return {"ok": True}
        if ax == SORTING_ON and self.screen == "7" and self.surface == SURFACE and self.sorting_key():
            if not self.has("ai-key-dead"):
                self.surface, self.ai_root = AI_PAGE, "agents" if self.has("ai-key-wrong-page") else "decisions"
            return {"ok": True}
        if ax == WRITING_KEY and self.screen == "7" and self.surface == SURFACE and self.writing_key():
            if not self.has("writing-key-dead"):
                self.surface, self.ai_root = AI_PAGE, "agents"
            return {"ok": True}
        if ax == AI_PAGE_BACK and self.surface == AI_PAGE:
            self.surface, self.ai_root = (INBOX if self.has("ai-no-return") else SURFACE), ""
            return {"ok": True}
        if ax == HOLD_READS:
            self.known = False
            self.meaning = "ready"   # round 19's phone: the search model was on it (the store's state, in memory)
            return {"ok": True}
        if ax == RELEASE_READS:
            if not self.has("release-dead"):
                self.known = True
            return {"ok": True}
        if ax == TRY_FIELD and self.screen == "2":
            self.try_focused = True
            return {"ok": True}
        if ax == TRY_DONE and self.screen == "2" and self.try_focused:
            self.try_focused = False
            return {"ok": True}
        if ax == TRY_CLEAR and self.screen == "2":
            if not self.has("try-clear-dead"):
                self.try_text = ""
            return {"ok": True}
        if ax == RESTART:
            had_inbox, paired, none, known = self.surface in (INBOX, ADD_SCREEN, "iphone-mailboxes"), self.paired, self.no_accounts, self.known
            self.__init__(self.mut, self.server)
            self.paired, self.no_accounts, self.known = paired, none, known
            self.stale = INBOX if had_inbox else None
            self.inbox = self.server is None
            return {"ok": True}
        if ax == W + "test-keyboard-down":   # a test door: drawn nowhere, as the app's
            if self.kb and not self.has("keyboard-door-dead"):
                self.kb = False
            return {"ok": True}
        if ax not in self.controls():
            raise Unread("click %s: not drawn on %s" % (ax, self.screen))
        sc = self.screen
        if ax == NEXT:
            if self.has("no-continue") and sc == "1":
                return {"ok": True}
            if sc == "8" and not self.has("replies-not-applied"):
                self.applied = True
            nxt = ORDER[ORDER.index(sc) + 1]
            if sc == "3" and self.has("step-4-skipped"):
                nxt = "5"
            self.go(nxt)
        elif ax == BACK:
            self.go(ORDER[ORDER.index(sc) - 1] if sc in ORDER else "6")
        elif ax == SKIP:
            if sc in ("6", "6b") and not self.has("skip-past-empty") and (not self.replaying or self.has("replay-skip-empty")):
                self.surface, self.lift, self.last_end, self.stale = INBOX, self.lift + 1, "yes", None   # the Mac's skip: the quick start ends on the inbox
                return {"ok": True}
            self.go("6" if sc in ("1", "2", "3", "4", "5") else "7" if sc in ("6", "6b") else ORDER[ORDER.index(sc) + 1])
        elif ax in (ADDRESS, PASSWORD):
            f = ax.rsplit(".", 1)[1]
            # r7 C1.2: two field taps with no read between: the first one's field focus arrives AFTER the second request (the worst order)
            if getattr(self, "req", "") and self.req != f and not getattr(self, "landed", True):
                self.echo = self.req
            self.req, self.landed = f, False
            if not (self.has("focus-stuck") and ax == PASSWORD):
                self.focus, self.buf = f, ""
            self.kb = True

        elif ax == MANUAL:
            if not self.has("manual-dead"):
                self.manual = not self.manual
        elif ax == DETAILS:
            pass
        elif ax == ADD_GO:
            self.add()
        elif ax == SCAN:
            if not self.transfer and not self.has("coming-soon-opens-6a"):
                return {"ok": True}
            self.camera += 1
            self.asked_on = "account"
            self.go("6a")
        elif ax == CANCEL:
            self.go("6")
        elif ax == AGAIN:
            self.go("6a")
        elif ax == NO_MAC:
            if not self.has("no-mac-dead"):
                self.go("6")
        elif ax == NOT_NOW and self.has("not-now-dead"):
            pass
        elif ax in (ALLOW, NOT_NOW):
            self.stale = None
            self.answer = "skipped-in-test" if ax == ALLOW else "declined"
            if self.replaying:
                self.last_end = "yes" if self.has("replay-writes-flag") else "no"
                self.seen = self.seen or self.has("replay-writes-flag")
                self.surface, self.replaying = INBOX if self.has("replay-lands-inbox") else self.opener, False
                return {"ok": True}
            self.last_end = "no" if self.has("first-run-no-flag") else "yes"
            self.surface, self.lift = INBOX, self.lift + 1
            if self.has("inbox-left-empty") and self.server is None:
                self.inbox = False
        return {"ok": True}

    def add(self):
        a, p = self.fields["address"], self.fields["password"]
        if a == OWN_DOMAIN and not self.server:
            self.oauth = True
            return None
        if not a and self.engine > 0:
            return self.go("7")
        if not self.server:
            return None
        if not p:
            if not self.has("silent-no-password"):
                self.error = "Type the password."
                self.go("6b")
            return None
        ok = a == self.server[0] and p == self.server[1] and not self.has("right-password-refused")
        if self.has("wrong-password-adds") and a == self.server[0]:
            ok = True
        if ok:
            self.engine, self.added, self.inbox = 1, 1, not self.has("inbox-no-server-mail")
            self.fields = {"address": "", "password": ""}
            return self.go("7")
        self.error = "The server refused the password."
        self.go("6b")

    def type(self, text):
        if self.surface == ADD_SCREEN:
            if self.add_focus:
                self.add_fields[self.add_focus] += text
            return {"ok": True}
        if self.screen == "2":
            if not self.has("try-dead"):
                self.try_text += text
            self.try_focused = True   # the app's WelcomePhoneFlow.tryType: a typed word takes the field's focus
            return {"ok": True}
        if self.has("type-needs-word") and self.stale:
            return {"ok": True}                       # `type` answers ok with no taker
        if self.screen == "6a" and text.startswith("fixture:"):
            if self.has("wrong-code-accepted"):
                self.screen = "7"
            else:
                self.screen, self.refusal = "6a-r", "unknown"
            return {"ok": True}
        if self.focus:
            self.fields[self.focus] += text
        return {"ok": True}

    def step_row(self):
        sc = self.screen
        if self.surface != SURFACE:
            return {"step": "done", "screen": "8b", "n": 10, "step_of": "Step 10 of 10"}
        name = {"6a": "scanning", "6a-r": "refused", "6b": "account"}.get(sc) or STEPS[sc]
        n = {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "7": 7, "8": 8, "8a": 9}.get(sc, 6)
        shown = "6a" if sc == "6a-r" else sc
        so = "Step %d of 10" % ((n - 1) if self.has("step-of-wrong") else n)
        return {"step": name, "screen": shown, "n": n, "step_of": so, "counter": "6 of 10" if sc == "6" and self.has("counter-short") else so}

    def words(self):
        sc = self.screen
        w = list(WORDS.get("6" if sc == "6b" else sc, []))
        if sc == "2" and self.has("mac-word"):
            w[1] = "Search by keyword"
        if sc == "6" and self.has("install-said"):
            w.append("Install Whoosh on a Mac and add your accounts there.")
        if sc in ("6", "6b") and self.has("keychain-missing"):
            w = [x for x in w if "Keychain" not in x]
        who = "rulesOnly-local" if self.server or (not self.paired and not self.has("no-mac-mac-words")) else "mac"
        if not self.known and not self.has("held-claims-mac"):
            who = "rulesOnly-local"
        if self.server and self.has("unpaired-mac-words"):
            who = "mac"
        # the corrected A1 sentence, as the sources run against draw step 7 (a tree before it, 310c134a0 to fd9882d66: RULES_NOW)
        # r7 R3.1: step 7's served words are the ones WelcomePhoneRows.words lists for `.ai` (the app's own condition): the corrected A1
        # sentence only where that list names sortingWayLine (3730f5a83 listed sortingLine: the old sentence, as the devices showed)
        way = "WelcomePhoneWords.sortingWayLine" in self.ai_words_src()
        w += [RULES_NOW if (x == RULES_WAY and not way) else x for x in SORT[who].get(sc, [])]
        if sc == "7":
            w += self.search_lines()
        if sc == "8a" and self.has("notify-wall-bare"):
            w = [x for x in w if x not in ("4 updates", "list only, no banner")]
        if sc == "2":
            w.append(self.rows(W + "try")[0]["line"])
        if self.has("model-on-iphone-said") and sc in ("4", "7"):
            w.append("When none does, the model on this iPhone picks." if sc == "4" else "On this iPhone.")
        return w

    def rows(self, ax):
        sc = self.screen
        if ax == W + "step":
            return [self.step_row()]
        if ax == W + "controls":
            return [{"ax": a, "label": a} for a in self.controls()]
        if ax == W + "words":
            return [{"ax": W + "words.%d" % i, "text": t} for i, t in enumerate(self.words())]
        if ax == W + "swipes":
            if sc != "3":
                return []
            return [{"line": "Done" if self.has("swipe-sign-bare") else SIGNS[0]}, {"line": SIGNS[1]}]
        if ax == W + "fields":
            return [{"kind": "email"}, {"kind": "text" if self.has("no-secure-field") else "secure"}] if sc in ("6", "6b") else []
        if ax == W + "add":
            if sc not in ("6", "6b"):
                return []
            if getattr(self, "echo", None):
                # the late echo lands: the card of the sources run against writes it back (de221b562: line 21), or keeps the pending field
                kept = "superseded.firstIndex(of: f)" in standin_text("WelcomeAddCard.swift") and not self.has("echo-written-back")
                if not kept:
                    self.focus = self.echo
                self.echo = None
            self.landed = True
            row = {"address": self.fields["address"], "focus": self.focus, "editing": self.kb, "manual_open": self.manual, "error_text": self.error if sc == "6b" else "", "has_details": sc == "6b" and not self.has("refusal-no-details"),
                   "added": self.added, "engine_accounts": self.engine, "password_length": len(self.fields["password"]), "secure_field": not self.has("no-secure-field")}
            if self.has("password-in-row"):
                row["password"] = self.fields["password"]
            row["stage"] = "summary" if getattr(self, "oauth", False) else "entry"
            if "static func microsoftOneKey(" in standin_text("WelcomeAddCard.swift"):
                one = self.one_key()
                row.update(microsoft_one_key=one, main_key="Sign in with Microsoft" if one else "Continue",
                           ms_line="Microsoft no longer accepts passwords for mail. Sign in on Microsoft\u2019s page.")
            if "WelcomeAddFold.shared.room(" in standin_text("WelcomeAccountViews.swift"):
                row["fold_end"], row["fold_parts"] = self.fold_parts()
            if "final class WelcomeProviderPick" in standin_text("WelcomeProviderPick.swift"):
                row.update(self.pv_row())          # unit PP1: the provider's facts (WelcomeProviderPick.facts)
            return [row]
        if ax == W + "add.oauth" and sc == "6":
            return [{"ax": ax, "sheet": "waiting" if getattr(self, "pv_signed", False) else "none"}]
        if ax == W + "camera":
            return [{"asks": self.camera, "asked_on": self.asked_on, "explained": [] if self.has("camera-unexplained") else (EXPLAINED if sc == "6a" else [])}]
        if ax == W + "refusal":
            return [{"reason": self.refusal, "text": "This code is not from your Mac."}] if sc == "6a-r" else []
        if ax == W + "lift":
            return [{"played": self.lift, "card_ms": const("MOTION_MAX_MS"), "circle_ms": const("LAND_AURORA_MS"),
                     "wave_ms": 600 if self.has("wave-retyped") else const("SENDWAVE_MS"), "order": ["card", "circle", "wave", "bar"],
                     "bar_from_ms": 0 if self.has("bar-first") else const("SENDWAVE_MS"), "bar_ms": const("MOTION_MAX_MS"),
                     "ticks_1s": 60 if self.has("lift-ticks-forever") else 0, "mounted": self.has("lift-ticks-forever")}]
        if ax == W + "notify":
            return [{"answer": self.answer}]
        if ax == W + "replies":
            if sc != "8":
                return []
            names = {"on-demand": "When I ask", "auto": "Automatically", "sent-inbox": "Sent and Inbox", "inbox": "Inbox only", "sent": "Sent only"}
            vals = [names[self.rep["draft"]], names[self.rep["search"]], "My last %s messages" % self.rep["voice"]]
            return [dict(self.rep, values=vals)]
        if ax == W + "scene":
            need = 600 if self.has("scene-cut") else 400
            row = {"room": 480.0, "need": float(need), "scale": 1.0, "shown": True, "fill": sc == "8a", "drop": 0, "moved": False, "spare": 0.0,
                   "dropped": [], "under_min": False, "body_small": False}
            if sc == "3" and self.has("lesson-tiny"):
                row.update(drop=2, moved=True, scale=0.7, need=680.0, dropped=["row 3", "row 1"], under_min=True, body_small=True)
            if sc == "3" and self.has("lesson-absent"):
                row.update(shown=False)
            if sc == "3" and self.has("spare-empty"):
                row.update(drop=1, moved=True, need=300.0, spare=70.0)
            if sc == "5" and self.has("absent-listed"):
                row.update(shown=False)
            card = 520.0
            row.update(card_top=card, bottom=card - (6 if sc == "3" and self.has("scene-on-card") else 16), room_top=76.0, room_bottom=card - 16,
                       grounds=[{"name": "card " + sc, "x": 16, "y": 120, "w": 370, "h": 200}], words=[{"name": "line " + sc, "x": 30, "y": 140, "w": 200, "h": 18}])
            row["clip_top"] = 60.0
            # round 6: the fit names its step, the drop its height was laid out at, and its foot's layout
            n = {"2": 2, "3": 3, "4": 4, "5": 5, "7": 7, "8": 8, "8a": 9}.get(sc, 6)
            row.update(step=4 if sc == "5" and self.has("row-other-step") else n, foot_in_force=True, foot_step=n, boxes_held={})
            if sc == "2":
                row["words"].append({"name": "tag", "x": 300, "y": 30 if self.has("tag-past-clip") else 74.4, "w": 80, "h": 13})
                row["grounds"].append({"name": "tag", "x": 296, "y": 26 if self.has("tag-past-clip") else 70, "w": 88, "h": 22})
            if sc == "4" and self.has("nodes-dropped-drawn"):
                row.update(dropped=["circles"], drop=1, moved=True)
            if sc == "5" and self.has("chips-dropped-drawn"):
                row.update(dropped=["chips"], drop=1, moved=True)
            if sc == "5" and self.has("foreign-parts"):
                row.update(room=101.7, need=216.3, drop=3, dropped=["row 3", "row 2", "tiles line 2"], scale=1.0, shown=True, moved=True)
            if sc == "4" and self.has("foot-past-room"):   # round 2 (23c4ecfa3): step 4's foot 324.9 under a room ending 308, the card at 324
                row.update(bottom=324.9, room_bottom=308.0, card_top=324.0, drop=1, moved=True, dropped=["circles"])
            if sc == "3" and self.has("boxes-other-drop"):   # round 2: step 3's boxes held only as first laid out (drop 0), the fit at drop 2
                row.update(drop=2, moved=True, dropped=["row 3", "row 1"], words=[], grounds=[], boxes_held={"3/0": 23})
            if sc == "8a" and self.has("fill-unserved-above"):   # a scene that does not fill, shown whole above its room (the case's fill exemption is narrow)
                row.update(fill=False, need=396.0, room=378.0)
            if sc == "5" and self.has("row-stale-fit"):   # round 6 RED 1 (a3418fc43, English): a fit of step 4's room served at step 5's
                row.update(room=167.4, need=216.3, drop=0, dropped=[], scale=1.0, shown=True, moved=False)
            if sc == "5" and (self.has("absent-with-boxes") or self.has("absent-sample-drawn")):   # round 6: an absent scene served with its last boxes
                row.update(shown=False)
            if sc == "8" and self.has("step8-tiny"):
                row.update(scale=0.56, moved=True, under_min=True, body_small=True)
            if sc == "7" and self.has("scene-no-words"):
                row["words"] = []
            if sc == "7" and self.has("words-on-pattern"):
                row["grounds"] = []
            if sc == "5" and self.has("part-cut-top"):
                row["words"].append({"name": "Votre Mac", "x": 250, "y": 40, "w": 72, "h": 18})   # above the stage's clip (60)
            if sc == "8a":
                row["grounds"].append({"name": "wall", "x": 0, "y": 60, "w": 402, "h": 444})
                if self.has("part-cut-foot"):
                    row["words"].append({"name": "updates", "x": 30, "y": 490, "w": 93, "h": 17})
            if sc == "3":
                # two tiles a line, each at the centre of the panel's half (16 to 386: centres 108.5 and 293.5); names 18 tall, hints 15
                right = 168.5 + 13 if self.has("hints-close") else 233.5
                row["words"] = [{"name": "OK", "x": 88.5, "y": 360, "w": 40, "h": 18}, {"name": "hint/balayer vers la droite", "x": 48.5, "y": 380, "w": 120, "h": 15},
                                {"name": "Rappeler", "x": 263.5, "y": 360, "w": 60, "h": 18}, {"name": "hint/balayer vers la gauche", "x": right, "y": 380, "w": 120, "h": 15},
                                {"name": "Écrire", "x": 88.5, "y": 452, "w": 40, "h": 18}, {"name": "hint/le crayon", "x": 83.5, "y": 472, "w": 50, "h": 15},
                                {"name": "Rechercher", "x": 254, "y": 452, "w": 79, "h": 18}, {"name": "hint/le champ", "x": 268.5, "y": 472, "w": 50, "h": 15}]
                row["grounds"] = [{"name": "sample m2", "x": 16, "y": 178, "w": 370, "h": 60}]
                if not self.has("tiles-bare"):
                    row["grounds"].append({"name": "tiles", "x": 16, "y": 290, "w": 370, "h": 210})
            row.update(need_drop=row["drop"], foot_drop=row["drop"], drawn_h=row["need"], card_moving=False)
            if sc == "3" and not self.mut:   # round 3 (831090e10): the height laid out at drop 0 beside the fit at drop 2, the screen right at drop 2
                row.update(room=378.0, need=475.1, need_drop=0, drawn_h=335.1, drop=2, moved=True, dropped=["row 3", "row 1"], foot_drop=2)
            if sc == "3" and self.has("drawn-over-room"):
                row.update(room=378.0, need=475.1, need_drop=0, drawn_h=400.0, drop=2, moved=True, dropped=["row 3", "row 1"], foot_drop=2)
            if sc == "3" and self.has("boxes-other-drop"):   # after step 3's own words above: the drop-2 layout's boxes never logged
                row.update(words=[], grounds=[])
            if row["shown"] is False and not self.has("absent-with-boxes"):
                row.update(grounds=[], words=[], bottom=None, clear=None, foot_in_force=False)
            return [row]
        if ax == "iphone-frame.state":
            return [{"screen_h": 874.0}]
        if ax == W + "samples":
            ids = {"2": [("m13", "Thu", "jeu."), ("m4", "08:05", "08:05")], "3": [("m1", "09:12", "09:12")], "4": [("m9", "Yesterday", "Hier"), ("m4", "08:05", "08:05")]}.get(sc, [])
            out = []
            for i, w, fr in ids:
                x = {"id": i, "written": w, "day": w if self.has("day-english") else fr, "inbox_day": fr, "language": "fr"}
                if i == "m9":
                    x.update(chip_tab="updates", chip="Updates" if self.has("chip-english") else "Mises à jour", inbox_tab="Mises à jour")
                out.append(x)
            return out
        if ax == "iphone-inbox.tabs":
            return [{"id": "primary", "title": "Principal"}, {"id": "updates", "title": "Mises à jour"}]
        if ax == W + "replies-applied":
            return [{"applied": self.applied}]
        if ax == W + "ai":
            if sc != "7":
                return []
            off = self.server or not self.paired or (not self.known and not self.has("held-claims-mac"))
            sort = "Ready" if (not off or self.has("ai-ready-unpaired") or (self.has("held-sorting-ready") and not self.known)) else "off"
            key = "Download model" if self.meaning == "notDownloaded" else ("Retry" if self.meaning == "failed" else "")
            return [{"need": "sorting", "word": sort, "key": "Turn on" if sort == "off" and self.sorting_key() else ""},
                    {"need": "search", "word": "Ready" if self.meaning == "ready" else "", "key": key, "meaning_state": self.meaning},
                    {"need": "writing", "word": self.writing_word(), "key": "Add a key" if self.writing_key() else ""}]
        if ax == AI_PAGE + ".nav":
            return [{"root": self.ai_root, "open": self.surface == AI_PAGE}]
        if ax == W + "try":
            if sc != "2":
                return []
            t = self.try_text
            hit_id, hit, drawn = self.try_lines()
            line = ("Found by meaning: %s \u2248 %s" % (t, hit)) if hit else ("No sample line matches \u201c%s\u201d. Try boat, invoice, logo or race." % t if len(t.strip()) >= 2 else "")
            row = {"text": t, "focused": self.try_focused, "found_sender": hit, "found_id": hit_id, "line": line}
            if "static func lines(_ typed: String)" in standin_text("WelcomeTryIt.swift"):
                row["lines"] = drawn
            return [row]
        if ax == W + "scan-row":
            if sc not in ("6", "6b"):
                return []
            off = not self.transfer and not self.has("coming-soon-unmarked")
            return [{"offered": not off, "mark": "Coming soon" if off else ""}]
        if ax == W + "replay":
            return [{"replaying": self.replaying, "returns_to": self.opener, "seen": self.seen, "last_end_writes_flag": self.last_end}]
        if ax == W + "sorting":
            off = self.server or not self.paired or (not self.known and not self.has("held-claims-mac"))
            row = {"who": "rulesOnly", "engine": "local", "mac_paired": False} if off else {"who": "mac", "engine": "local", "mac_paired": True}
            return [dict(row, meaning_state=self.meaning, meaning_line=self.meaning_line(), known=self.known)]
        if ax == "iphone-inbox.state":
            return [{"empty": "no-account" if self.no_accounts and self.surface == INBOX else ""}]
        if ax == ADD_SCREEN + ".add":
            return [{"stage": "entry", "error_text": "", "notice": ""}] if self.surface == ADD_SCREEN else []
        if ax == ADD_SCREEN + ".state":
            return [{"returns": self.add_returns, "appears": self.add_appears, "leaves": self.add_leaves, "registered": True, "routes": [],
                     "engine_accounts": self.accounts}]
        if ax == "iphone-mailboxes.accounts":
            return [{"id": "acc-%02d" % i} for i in range(self.accounts)]
        if ax == "iphone-inbox.list":
            return [{"id": "m%d" % i} for i in range(3)] if self.surface == INBOX and self.inbox else []
        raise Unread("rows %s: not modelled" % ax)

    def pixels(self):
        """A picture of the screen on top: the card's ground white, the title's words black; with the broken copy glow-on-card, the dots of the
        aurora lie on the card's upper half (corners and title tinted)."""
        bad = self.has("glow-on-card")
        ink = (0x1D, 0x1D, 0x1F) if self.has("time-first-ink") else (0x6E, 0x6E, 0x73)
        def px(x, y):
            if bad and 330 <= y <= 470:
                return (190, 170, 250)
            if self.screen == "3" and 334 <= x <= 366 and 124 <= y <= 132:   # the time's glyphs inside its box (330, 120, 40, 16)
                return ink
            # r7 R5.2: under step 6's cards, the blurred inbox rows through the 82 % veil, as the sources run against draw the ground
            if self.screen in ("6", "6b") and 560 <= y <= 600 and (y // 6) % 2 == 0 and (
                    self.has("ground-shows-through") or "// R5.2: an opaque ground under the veil" not in standin_text("WelcomeAurora.swift")):
                return (226, 226, 230)
            if self.screen == "6":
                # r8 R8.4 (c): the Scan card (20, 460, 362, 76) white, then its own soft shadow fading into the plain ground, as the lead
                # measured it on the plain phone's picture (one value every 4 points under the foot: 218 ... 245, then 245); lighter by 8
                # within 14 points of the card's sides (the rounded corners' falloff the pictures show)
                if 460 <= y < 536 and 20 <= x < 382:
                    return (255, 255, 255)
                if 536 <= y < 576 and 20 <= x < 382:
                    g = SHADOW[int((y - 536) // 4)] + (8 if x < 34 or x >= 368 else 0)
                    # r8 R8.5: as the devices drew it (build a75389db7): the rows nearest the foot 5 lighter toward the card's right corner
                    g += 5 if y < 548 and 340 <= x < 368 else 0
                    if self.has("line-in-shadow") and 548 <= y <= 555 and 60 <= x <= 220:
                        g -= 9   # a blurred line of text inside the shadow, darker than the shadow beside it
                    return (g, g, g + 2)
                return (245, 245, 248)
            return (252, 252, 252)
        return 1206, 2622, px, 1.0

    def try_lines(self):
        """The try-it's match and the lines drawn under the field, as the sources run against draw them (round 4, rulings S1 and S2)."""
        rules, senders = standin_sample()
        q = self.try_text.lower().strip()
        if self.has("sea-substring"):
            rules = [(p.replace("\\bsea\\b", "sea"), i) for p, i in rules]
        if self.has("related-missing"):
            rules = [(p.replace("|yacht", ""), i) for p, i in rules]
        if self.has("related-substring"):
            rules = [(p.replace("\\b", ""), i) for p, i in rules]
        if self.has("sea-missing"):
            rules = [(p.replace("|\\bsea\\b", "").replace("|ocean", ""), i) for p, i in rules]
        hit_id = next((i for p, i in rules if re.search(p, q)), "") if len(q) >= 2 else ""
        rest = [i for i in ("m13", "m4", "m2") if i != hit_id][:2]
        if hit_id and "if let hit { return (hit, []) }" in standin_text("WelcomeTryIt.swift") and not self.has("found-with-others"):
            rest = []   # r7 R5.3: the found line alone, as the sources run against draw it
        if not hit_id and len(q) >= 2 and "static func lines(_ typed: String)" in standin_text("WelcomeTryIt.swift") and not self.has("try-lines-on-miss"):
            rest = []
        return hit_id, senders.get(hit_id, "") if hit_id else "", ([hit_id] if hit_id else []) + rest

    # ---- unit PP1: the provider on screen 6, as WelcomeProviderPick serves it
    PV_TABLE = {"outlook.com": "microsoft", "gmail.com": "google", "icloud.com": "icloud", "yahoo.com": "yahoo", "fastmail.com": "fastmail"}

    def pv_kind(self):
        picked = getattr(self, "pv_picked", None)
        if picked is not None:
            return picked
        a = self.fields["address"]
        if not getattr(self, "oauth", False):
            return self.PV_TABLE.get(a.split("@")[-1], "unknown") if "@" in a else None
        return "microsoft" if a == OWN_DOMAIN else self.PV_TABLE.get(a.split("@")[-1], "unknown")

    def pv_origin(self):
        return "hand" if getattr(self, "pv_picked", None) is not None else ("detection" if getattr(self, "oauth", False) else "address")

    def pv_line(self):
        k = self.pv_kind()
        if k is None:
            return ""
        if k == "unknown":
            return "Another provider" if getattr(self, "pv_picked", None) == "unknown" and not self.has("qs-other-drops-line") else ""
        if k == "microsoft":
            found = self.pv_origin() == "detection" and self.PV_TABLE.get(self.fields["address"].split("@")[-1]) != "microsoft"
            return "Microsoft 365, found for this domain" if found and not self.has("qs-company-typed-word") else "Microsoft account"
        return {"google": "Google", "icloud": "iCloud", "yahoo": "Yahoo", "fastmail": "Fastmail"}[k]

    def pv_click(self, what):
        sheet, picked = getattr(self, "pv_sheet", False), getattr(self, "pv_picked", None)
        if what == "change":
            self.pv_sheet = not self.has("qs-change-dead")
        elif what.startswith("row.") and sheet:
            if not self.has("qs-row-no-pick"):
                self.pv_picked = what[4:]
            self.pv_sheet = self.has("qs-row-keeps-sheet")
        elif what == "by-address" and sheet and picked is not None and not self.has("qs-by-address-dead"):
            self.pv_picked, self.pv_sheet = None, False
        elif what == "close" and sheet:
            self.pv_sheet = False
            if self.has("qs-close-drops-pick"):
                self.pv_picked = None
        elif what == "google-link" and self.pv_kind() == "google" and not self.has("qs-google-link-dead"):
            self.pv_links = getattr(self, "pv_links", []) + [PV_GOOGLE_PAGE]
        return {"ok": True}

    def pv_row(self):
        k = self.pv_kind()
        ms = k == "microsoft" and not getattr(self, "oauth", False) and not self.has("qs-entry-asks-password")
        tick = {"microsoft": "Microsoft 365 or Outlook", "google": "Google", "icloud": "iCloud", "yahoo": "Yahoo", "fastmail": "Fastmail"}.get(k, "Another provider")
        sheet, picked = getattr(self, "pv_sheet", False), getattr(self, "pv_picked", None)
        out = {"provider": "" if k in (None, "unknown") else k, "provider_by": "" if k is None else self.pv_origin(), "provider_line": self.pv_line(),
               "google_field": k == "google", "sheet_open": sheet, "sheet_rows": list(PV_ROWS), "sheet_tick": tick, "sheet_by_address": sheet and picked is not None,
               "picked": picked or "", "links_opened": list(getattr(self, "pv_links", []))}
        if ms:
            out.update(password_shown=False, main_key="Sign in with Microsoft")
        elif not getattr(self, "oauth", False):
            out["password_shown"] = True
        return out

    def one_key(self):
        """Ruling M1's state: a Microsoft address found with Whoosh's own registration, the card's one-key form in the sources."""
        return (getattr(self, "oauth", False) and getattr(self, "default_client", "set") != "clear" and not self.has("ms-old-form")
                and "static func microsoftOneKey(" in standin_text("WelcomeAddCard.swift"))

    def fold_parts(self):
        """The add card's parts as served (ruling M2), top to bottom, on a screen as short as the closed Duo's: the scroll's visible end at
        608 (the foot's keys at 616). The found Microsoft form with its refusal box is the owner's picture of 08:23 (Manual setup across the end)."""
        if self.one_key() and not self.has("manual-cut"):
            names = [("title", 84, 28), ("lead", 116, 40), ("email-caption", 166, 18), ("email", 188, 50), ("ms-line", 248, 36), ("sign-in", 296, 52),
                     ("own-id", 360, 44), ("manual", 404, 44), ("scan", 472, 70)]
        elif getattr(self, "oauth", False):
            names = [("title", 84, 28), ("lead", 116, 40), ("email-caption", 166, 18), ("email", 188, 50), ("password-caption", 248, 18), ("password", 270, 50),
                     ("keychain", 330, 20), ("oauth", 362, 92), ("refusal", 466, 60), ("continue", 538, 52), ("manual", 598, 44), ("scan", 660, 70)]
        else:
            names = [("title", 84, 28), ("lead", 116, 40), ("email-caption", 166, 18), ("email", 188, 50), ("password-caption", 248, 18), ("password", 270, 50),
                     ("keychain", 330, 20), ("continue", 368, 52), ("manual", 430, 44), ("scan", 498, 70)]
        out, end, push = [], 608.0, 0.0
        for n, y, h in names:
            y += push
            if y < end < y + h and not self.has("manual-cut") and "WelcomeAddFold.shared.room(" in standin_text("WelcomeAccountViews.swift"):
                push, y = end - y, end
            out.append({"name": n, "y": float(y), "h": float(h), "pushed": False})
        return end, out

    def measure(self, ax):
        sc, f = self.screen, None
        if sc == "2" and ax.startswith(W + "sample-card."):   # round 4: the lines under the try field, as drawn
            if ax[len(W + "sample-card."):] in self.try_lines()[2]:
                return {"frame": {"x": 16, "y": 200 + 70 * self.try_lines()[2].index(ax[len(W + "sample-card."):]), "w": 370, "h": 60}}
            raise Unread("measure %s: no frame" % ax)
        if sc == "6" and ax == CARD:
            # r8 R8.4 (b): step 5 to 6 cross-fades the whole step; the leaving coach card is measured for the first reads after step 6 arrives
            self.coach_reads = getattr(self, "coach_reads", 0) + 1
            if self.coach_reads <= 3 or self.has("coach-stays"):
                return {"frame": {"x": 10, "y": 300, "w": 382, "h": 548}}
            raise Unread("measure %s: no frame (the coach screen has left)" % ax)
        if sc == "6" and ax == BACK and (getattr(self, "coach_reads", 0) <= 3 or self.has("coach-stays")):
            return {"frame": {"x": 131.3, "y": 500, "w": 68, "h": 44}}   # the leaving coach card's Back wrote last (Duo, run 3696e8c5a: 131.3, 552.0)
        if sc == "6" and ax in (BACK, SKIP):
            return {"frame": {"x": 24 if ax == BACK else 290, "y": 616, "w": 82, "h": 44}}
        if sc == "6" and ax in (MANUAL, SCAN, W + "add.oauth.sign-in", W + "add.oauth.own-id") and "WelcomeAddFold.shared.room(" not in standin_text("WelcomeAccountViews.swift"):
            ys = {p["name"]: p for p in self.fold_parts()[1]}
            name = {MANUAL: "manual", SCAN: "scan", W + "add.oauth.sign-in": "sign-in", W + "add.oauth.own-id": "own-id"}[ax]
            if ax == SCAN and ".whooshAx(WelcomeControls.scan.ax)" not in standin_text("WelcomeAccountViews.swift"):   # r8 R8.3: no box the sources do not serve
                raise Unread("measure %s: no frame (the sources serve none)" % ax)
            if name in ys:
                return {"frame": {"x": 34, "y": ys[name]["y"], "w": 334, "h": ys[name]["h"]}}
            raise Unread("measure %s: no frame" % ax)
        if sc == "6" and ax == W + "add.oauth.sign-in":
            if self.one_key():
                return {"frame": {"x": 34, "y": 296, "w": 334, "h": 52}}
            if getattr(self, "oauth", False):
                return {"frame": {"x": 290, "y": 400, "w": 78, "h": 32}}
            raise Unread("measure %s: no frame" % ax)
        if sc == "6" and ax == OAUTH_BOX and self.one_key():
            raise Unread("measure %s: no frame (the one-key form)" % ax)
        if sc == "7" and ax.startswith(W + "ai.row."):
            # r7 ruling A3, as the sources run against draw the rows: each row measured and the list's width when built (WelcomeRowAx); a tree
            # before it (310c134a0) measures no row
            later = standin_text("WelcomeLaterSteps.swift")
            if ".modifier(WelcomeRowAx(ax: ax))" not in later:
                raise Unread("measure %s: no frame" % ax)
            full = ".frame(maxWidth: .infinity, alignment: .leading)\n        .padding(.vertical, WelcomeMetrics.rowPadY)" in later
            w = 278.0 if (ax.endswith(".search") and (self.has("ai-divider-short") or not full)) else 334.0
            return {"frame": {"x": 34, "y": {"sorting": 300, "search": 380, "writing": 450}[ax.rsplit(".", 1)[1]], "w": w, "h": 70}}
        if ax == W + "ground":
            if self.has("ground-gone") and sc == "4":
                raise Unread("measure %s: no frame" % ax)
            if self.has("ground-full-screen"):
                return {"frame": {"x": 0, "y": 0, "w": 402, "h": 874}}
            return {"frame": {"x": 0, "y": 62, "w": 402, "h": 778}}   # the safe area's box, as the 402 by 874 phone measures it (run ae66b5866)
        foot = 4.5 if self.has("card-low") else COACH_FOOT                     # a coach card ends 26 above the 874 screen's foot (brand.css:70)
        if ax == CARD and sc == "2" and self.has("one-card-id"):
            return {"frame": {"x": 28, "y": CARD_TOP, "w": 346, "h": 744 + CARD_FOOT - CARD_TOP}}   # step 1's card still answering under the shared id
        if sc == "1" and ax == CARD:
            raise Unread("measure %s: no frame (step 1's card is %s)" % (ax, WCARD))
        if sc == "1" and ax == WCARD:
            ax = CARD
        if sc == "3" and ax == W + "title":
            # r7 R5.1: as on the devices (3 of 6 runs), the title's box is served a moment after step 3 arrives: the first reads find none
            self.title_reads = getattr(self, "title_reads", 0) + 1
            if self.title_reads <= 3 or self.has("title-never"):
                raise Unread("measure %s: no frame yet" % ax)
        if sc in GLOW_SCREENS and ax in (CARD, W + "title"):
            cy = (CARD_TOP - 6 if self.has("card-centred") else CARD_TOP) if sc == "1" else 874 - foot - 360
            ch = (744 + (20 if self.has("foot-wide") else CARD_FOOT) - cy) if sc == "1" else 360   # step 1: the card's foot under Continue (its box ends 744)
            ty = cy + (100 if self.has("title-gap-wide") else TITLE_TOP) if sc == "1" else cy + 70
            return {"frame": dict(zip(("x", "y", "w", "h"), ((28, cy, 346, ch) if sc == "1" else (10, cy, 382, ch)) if ax == CARD else (100, ty, 200, 37)))}
        if sc == "6" and ax == SCAN:   # r7 R5.2: the Scan card at rest, under the add card (the plain phone's 874 screen)
            # r8 R8.1: only when the sources serve its box (ae4c4d457 drew it with a plain accessibilityIdentifier: no box on any device run);
            # r8 R8.2: served a moment after step 6 arrives, as the title's on step 3: the first reads find none
            if ".whooshAx(WelcomeControls.scan.ax)" not in standin_text("WelcomeAccountViews.swift"):
                raise Unread("measure %s: no frame (the sources serve none)" % ax)
            self.scan_reads = getattr(self, "scan_reads", 0) + 1
            if self.scan_reads <= 3:
                raise Unread("measure %s: no frame yet" % ax)
            return {"frame": {"x": 20, "y": 460, "w": 362, "h": 76}}
        if sc == "6" and ax == W + "step-of":
            return {"frame": {"x": 170, "y": 800, "w": 90 if not self.has("counter-cut") else 50, "h": 34 if self.has("counter-cut") else 16}}
        if sc == "3" and ax == TIME:
            return {"frame": {"x": 330, "y": 120, "w": 40, "h": 16}}
        if sc == "6" and getattr(self, "oauth", False) and ax in (OAUTH_BOX, ADD_GO):
            gap = 0 if self.has("oauth-on-continue") else ADD_GAP
            return {"frame": {"x": 34, "y": 400 if ax == OAUTH_BOX else 460 + gap, "w": 334, "h": 60 if ax == OAUTH_BOX else 52}}
        if sc == "2" and ax == W + "try.line" and self.try_text:
            return {"frame": {"x": 16, "y": 170, "w": 300, "h": 28 if self.has("found-tall") else DRAWN_FOUND_H}}
        if ax in (W + "try.box", W + "swipes.reveal", W + "swipes", W + "sample-card.m9") and sc in ("2", "3", "4"):
            if sc == "3" and self.has("lesson-absent"):
                raise Unread("measure %s: not drawn" % ax)
            if ax == W + "sample-card.m9":
                return {"frame": {"x": 16, "y": DRAWN_SCARDS["4"][0][0], "w": 370, "h": 88}}
            return {"frame": {"x": 16, "y": {"try.box": 108, "swipes.reveal": 178, "swipes": 330}[ax[len(W):]], "w": 370, "h": 52 if ax.endswith("box") else 60}}
        if sc == "3" and ax.startswith(W + "swipes.word."):
            return {"frame": {"x": 40, "y": DRAWN_TILE_TOP + 59, "w": 70, "h": 36 if self.has("word-broken") and ax.endswith("Search") else LABEL_LINE}}
        if sc == "5" and ax in (W + "privacy.chip.key", W + "privacy.chip.relay"):
            right = ax.endswith("relay")
            return {"frame": {"x": 200 if right else 30, "y": 340, "w": 190 if right and self.has("chip-cut") else 160, "h": 34}}
        if sc == "3" and ax in TILES:
            i = TILES.index(ax)   # ruling RA3: two lines of two, each tile at the centre of the panel's half (108.5, 293.5), name and hint inside
            if self.has("tiles-one-line"):
                return {"frame": {"x": 16 + 92 * i, "y": RA3_TILE_TOPS[0], "w": 90, "h": 92}}
            top = RA3_TILE_TOPS[i // 2] - (12 if self.has("tiles-high") else 0) + (3 if self.has("tiles-line-off") and i >= 2 else 0)
            return {"frame": {"x": (108.5 if i % 2 == 0 else 293.5) - 65, "y": top, "w": 50 if self.has("hint-out") and i == 3 else 130, "h": 92}}
        if sc in SCARDS and ax.startswith(W + "sample-card."):
            i = SCARDS[sc].index(ax.rsplit(".", 1)[1])
            top, bottom = DRAWN_SCARDS[sc][i]
            if self.has("cards-short"):
                top, bottom = (top - 2 * i, bottom - 2 * (i + 1)) if sc == "3" else (top + 4, bottom + 4)
            return {"frame": {"x": 16, "y": top, "w": 370, "h": bottom - top}}
        if sc in DRAWN_CARD_TOP and ax == CARD:
            top = DRAWN_CARD_TOP[sc] - (6 if self.has("coach-tall") else 0)
            return {"frame": {"x": 10, "y": top, "w": 382, "h": 874 - foot - top}}
        if sc in ("2", "8a") and ax == CARD:
            lift = 172 if sc == "2" and self.has("card-over-keyboard") else 0
            return {"frame": {"x": 10, "y": 874 - foot - lift - 330, "w": 382, "h": 330}}
        if sc == "8" and ax.endswith(".label") and ax[:-len(".label")] in PILLS:
            i = PILLS.index(ax[:-len(".label")])
            y = 640 + sum(PICKER_PITCH[:i])
            if self.has("rows-mixed") and i == 1:
                return {"frame": {"x": 34, "y": y - 66, "w": 100, "h": 20}}   # the name above its pill
            return {"frame": {"x": 34, "y": y - 10, "w": 53 if self.has("label-broken") and i == 1 else 120, "h": 38 if self.has("label-broken") and i == 1 else 20}}
        if sc == "8a" and ax in (BACK, NOT_NOW, ALLOW):
            f = {BACK: (24, 780, 107, 44), NOT_NOW: (290, 780, 82, 44), ALLOW: (156, 832, 216, 44) if self.has("go-narrow") else (24, 832, 348, 44)}[ax]
            return {"frame": dict(zip(("x", "y", "w", "h"), f))}
        if sc == "8" and ax in PILLS:
            gaps = (62, 84) if self.has("pickers-loose") else PICKER_PITCH
            y0 = 640
            ys = [y0, y0 + gaps[0], y0 + gaps[0] + gaps[1]]
            return {"frame": {"x": 270, "y": ys[PILLS.index(ax)] - 22, "w": 110, "h": 44}}
        if sc == "1":
            f = {W + "skip": (200, 700, 40, 64) if self.has("skip-wraps") else (200, 700, 82, 44), W + "continue": (290, 700, 110, 44),
                 W + ("mark.medallion" if self.has("mark-medallion") else "mark.app-icon"): (147, 276, MARK, MARK)}.get(ax)
        if sc in ("4", "5", "7", "8"):
            top = 190 if self.has("sample-centred") else 76
            cy = DRAWN_CARD_TOP.get(sc, 874 - foot - 300) - (6 if self.has("coach-tall") and sc in DRAWN_CARD_TOP else 0)
            boxes = {STAGE: (16, 60, 360, 480), SAMPLE: (16, top, 360, 250), CARD: (10, cy, 382, 300)}
            if not self.has("no-glow"):
                boxes[GLOW] = (10, cy, 310, 310)
            if sc == "4":
                h = 44 if self.has("nodes-inline") else 112
                boxes[W + "labels.rules"], boxes[W + "labels.model"] = (40, top + 30, 150, h), (210, top + 30, 150, h)
            if sc == "5" and not self.has("no-diagram"):
                boxes[W + "privacy.iphone"], boxes[W + "privacy.off"] = (30, top, 152, 180), (40, top + 230, 300, 34)
                if self.paired:
                    boxes[W + "privacy.mac"] = (220, top, 160, 120)
            f = boxes.get(ax)
        if not f:
            raise Unread("measure %s: no frame" % ax)
        return {"frame": dict(zip(("x", "y", "w", "h"), f))}

    def uistate(self):
        if self.has("veil-word-stolen") and self.surface == SURFACE and self.screen == "1":
            return {"surface": INBOX}
        return {"surface": self.stale or self.surface}

    def ai_words_src(self):
        """The `.ai` entry of WelcomePhoneRows.words in the sources run against (what the app serves as step 7's words)."""
        rows = standin_text("WelcomePhoneRows.swift")
        i = rows.find("case .ai: [")
        return rows[i:rows.find("\n        case ", i + 1)] if i >= 0 else ""

    def search_lines(self):
        """r7 R3.2: the search row's lines among step 7's served words, as the sources run against give them: meaningLine when the `.ai`
        list names it; while downloading the plain word on a tree that has it, nothing on 3730f5a83 (it returned ""), the not-yet line before A2."""
        if "WelcomePhoneWords.meaningLine" not in self.ai_words_src():
            return []
        words = standin_text("WelcomePhoneWords.swift")
        not_yet = self.meaning_line()
        if self.meaning != "downloading":
            return [not_yet]
        if self.has("search-two-lines"):
            return ["Downloading…", not_yet]
        if 'Words.text("Downloading…")' in words:
            return ["Downloading…"]
        if 'case .downloading: return ""' in words:
            return []
        return [not_yet]

    def writing_word(self):
        """r7 R3.5: the fixture holds only the engine's own `local` row connected; a tree whose read skips it (WelcomeReads.onDeviceProvider)
        reads Writing off; before it, Connected. Nothing while the read is held."""
        if not (self.known or self.has("held-claims-mac")):
            return ""
        return "off" if "$0.id != onDeviceProvider" in standin_text("WelcomeReads.swift") else "Connected"

    def writing_key(self):
        return (self.writing_word() == "off" and self.screen == "7" and "WelcomeControls.writingKey.ax: on(" in standin_text("WelcomePhoneFeature.swift")
                and not self.has("writing-no-key"))

    def sorting_key(self):
        """r7 ruling A1: Sorting reads "off" and the sources run against give it its way on (WelcomeAINeeds.wayOn, the aside watch)."""
        off = self.server or not self.paired or (not self.known and not self.has("held-claims-mac"))
        return (off and not self.has("ai-off-no-key") and "static func wayOn(" in standin_text("WelcomeAINeeds.swift")
                and "WelcomeAsideWatch(" in standin_text("WelcomePhoneFeature.swift"))

    def meaning_line(self):
        return "On this iPhone, downloaded once." if self.has("meaning-line-fixed") else "Not on this iPhone yet. 90 MB, downloaded once."

    def send(self, verb, *args):
        if verb == "fixture" and args[:1] == ("reset",):
            if not self.has("reset-keeps-card"):
                self.fields = {"address": "", "password": ""}
                self.oauth = False
                self.pv_picked, self.pv_sheet, self.pv_links, self.pv_signed = None, False, [], False   # unit PP1
                self.manual, self.transfer, self.focus = False, False, ""
            return {"ok": True}
        if verb == "fixture" and args[:1] == ("accounts",):
            self.no_accounts = args[1] == "none"
            return {"ok": True}
        if verb == "fixture" and args[:1] == ("default-client",):
            self.default_client = args[1]
            return {"ok": True}
        if verb == "fixture" and args[:1] == ("sync",):
            self.paired = args[1] == "paired"
            return {"ok": True}
        raise Unread("%s %s: not modelled" % (verb, args))

    def close(self):
        pass


def mutated_folder(name):
    """A copy of the part's Swift folder with one source mutant in it (never the tree itself)."""
    f, old, new = SRC_MUTANTS[name]
    d = tempfile.mkdtemp(prefix="qs-mut-")
    for x in os.listdir(FOLDER):
        if x.endswith(".swift"):
            shutil.copy(os.path.join(FOLDER, x), d)
    p = os.path.join(d, f)
    text = open(p, encoding="utf-8").read()
    if old not in text:
        raise RuntimeError("source mutant %s: anchor not found in %s" % (name, f))
    open(p, "w", encoding="utf-8").write(text.replace(old, new))   # every occurrence: a secure field kept on one platform still passes
    return d


SERVER = ("owner@whoosh-check.invalid", "stand-in-pass")


def standin_catalogue():
    """The catalogue as the lead's merge leaves it: every literal of the clean folder in the 14 languages (the selftest never reads _captures)."""
    text = {f: open(os.path.join(FOLDER, f), encoding="utf-8").read() for f in os.listdir(FOLDER) if f.endswith(".swift")}
    return {k: list(LANGS) for k in literal_keys(text)}


def standin_run(mut=(), folder=FOLDER):
    out = {}
    STANDIN_SRC["folder"] = folder
    cat = standin_catalogue()
    import builtins
    quiet = builtins.print
    builtins.print = lambda *a, **k: None          # the walk's NOTE line is the app run's, not the self-test's
    try:
        for mode, server in (("walk", None), ("add", SERVER)):
            secrets = (SERVER[0], SERVER[1], SERVER[1] + "-wrong") if server else None
            for cid, verdict, _ in judge(StandIn(mut, server), FakeClock(), mode, folder, secrets, cat):
                out.setdefault(cid, []).append(verdict)
    finally:
        builtins.print = quiet
    return out


# r8 R8.3 (lead, 24 Nov: step-6-ground-plain NOT JUDGED on every device run, "the Scan card None", while its self-test passed on a stand-in
# that served the Scan card's box): the stand-in may serve a box only for an id the app serves one for. The app serves a box through FrameProbe
# only where the id reaches `.whooshAx(` (FrameProbe.swift:390); a plain `.accessibilityIdentifier(` serves none (ae4c4d457's Scan card).
def _swift_lit(expr, funcs):
    """A Swift id expression as a regex, or None when it holds no literal the folder resolves: string literals as written, each `\\(…)` and each
    `+ name` a wildcard, `Type.f(…)` the literal `f` returns (`static func pillId(_ c: Choice) -> String { "iphone-welcome.replies.\\(c.rawValue)" }`)."""
    out, rest, lit = "", expr.strip(), False
    while rest:
        m = re.match(r'"((?:[^"\\]|\\.)*)"', rest)
        if m:
            out += "".join(".+" if p.startswith("\\(") else re.escape(p) for p in re.split(r"(\\\([^)]*\))", m.group(1)) if p)
            rest, lit = rest[m.end():].lstrip(), True
        else:
            m = re.match(r"(?:\w+\.)*(\w+)\([^()]*\)", rest)
            if m and m.group(1) in funcs:
                out += funcs[m.group(1)]
                rest, lit = rest[m.end():].lstrip(), True
            else:
                m = re.match(r"[\w.]+", rest)
                if not m:
                    return None
                out += ".+"
                rest = rest[m.end():].lstrip()
        if rest.startswith("+"):
            rest = rest[1:].lstrip()
        elif rest:
            return None
    return out if lit else None


def _callee(text, at):
    """The name of the call whose open bracket holds position `at` (`WelcomeNode(id: …` gives WelcomeNode)."""
    depth, i = 0, at - 1
    while i >= 0:
        if text[i] == ")":
            depth += 1
        elif text[i] == "(":
            if depth == 0:
                m = re.search(r"(\w+)\s*$", text[max(0, i - 80):i])
                return m.group(1) if m else ""
            depth -= 1
        i -= 1
    return ""


def _serves(text, callee, label, seen=()):
    """Whether the struct or func `callee` draws `.whooshAx(label)`, itself or by handing `label: label` on to one that does."""
    if not callee or callee in seen:
        return False
    m = re.search(r"\n([ ]*)(?:[\w@]+[ ]+)*(?:struct %s\b|func %s\b)" % (re.escape(callee), re.escape(callee)), text)
    if not m:
        return False
    end = text.find("\n%s}" % m.group(1), m.end())   # the declaration's closing brace, at its own indent
    body = text[m.end():end if end >= 0 else len(text)]
    if ".whooshAx(%s)" % label in body:
        return True
    # a builder that sets the property and returns the view that draws it (`func keyed(_ key:, ax: String, …) -> WelcomeNeedRow { row.ax = ax }`)
    ret = re.match(r"[^{]*->\s*(\w+)\s*\{", body)
    if ret and re.search(r"\.%s = %s\b" % (label, label), body) and _serves(text, ret.group(1), label, seen + (callee,)):
        return True
    return any(_serves(text, n, label, seen + (callee,)) for n in re.findall(r"(\w+)\((?:[^()]*?,\s*)?%s: %s\b" % (label, label), body))


def app_box_ids(folder):
    """The quick start ids the app serves a box for, read from the folder's Swift source (regexes), and how each was found. Four ways an id
    reaches `.whooshAx(`: (1) written in the call; (2) a `WelcomeControls.X` handed as `control:` to a view whose body is `.whooshAx(control.ax)`
    (WelcomeKey, WelcomeMainButton); (3) `WelcomeControl(ax: WelcomeControls.X.ax, …)` built for a key drawn `.whooshAx(key.ax)` (step 7's
    keys); (4) a literal handed as `id:` or `ax:` to a view or modifier whose body is `.whooshAx(id)` or `.whooshAx(ax)` (the definitions
    `WelcomeControl(ax: "…")` are names, never boxes, and do not count)."""
    text = "\n".join(open(os.path.join(folder, f), encoding="utf-8").read() for f in sorted(os.listdir(folder)) if f.endswith(".swift"))
    funcs = {}
    for m in re.finditer(r'func (\w+)\([^)]*\)\s*->\s*String\s*\{\s*("(?:[^"\\]|\\.)*")\s*\}', text):
        funcs[m.group(1)] = _swift_lit(m.group(2), {})
    controls = dict(re.findall(r'static let (\w+) = WelcomeControl\(ax: "([^"]+)"', text))
    pats = {}
    for m in re.finditer(r"\.whooshAx\(((?:[^()]|\([^()]*\))*?)(?:,\s*radius:[^)]*)?\)", text):
        p = _swift_lit(m.group(1), funcs)
        if p:
            pats.setdefault(p, "whooshAx(%s)" % m.group(1).strip())
    for name in re.findall(r"\.whooshAx\(WelcomeControls\.(\w+)\.ax\)", text):   # a control's own id written in the call (r8: the Scan card)
        if name in controls:
            pats.setdefault(re.escape(controls[name]), "whooshAx(WelcomeControls.%s.ax)" % name)
    by_control = set()
    for v in re.findall(r"struct (\w+)\s*:\s*View\s*\{(?:(?!\nstruct ).)*?\.whooshAx\(control\.ax\)", text, re.S):
        by_control.add(v)
    for v, name in re.findall(r"\b(\w+)\(control: WelcomeControls\.(\w+)", text):
        if v in by_control and name in controls:
            pats.setdefault(re.escape(controls[name]), "%s(control: WelcomeControls.%s)" % (v, name))
    for v, lit in re.findall(r'\b(\w+)\(control: WelcomeControl\(ax: ("(?:[^"\\]|\\.)*")', text):
        if v in by_control and _swift_lit(lit, {}):
            pats.setdefault(_swift_lit(lit, {}), "%s(control: WelcomeControl(ax: %s))" % (v, lit))
    if ".whooshAx(key.ax)" in text:
        for name in re.findall(r"WelcomeControl\(ax: WelcomeControls\.(\w+)\.ax", text):
            if name in controls:
                pats.setdefault(re.escape(controls[name]), "WelcomeControl(ax: WelcomeControls.%s.ax) drawn .whooshAx(key.ax)" % name)
    for label in ("id", "ax"):
        if ".whooshAx(%s)" % label not in text:
            continue
        for m in re.finditer(r"(?<!WelcomeControl\()(?<![\w\"])%s: ((?:\"(?:[^\"\\]|\\.)*\"|[\w.]+\([^()]*\))(?:\s*\+\s*(?:\"[^\"]*\"|[\w.]+))*)" % label, text):
            p, callee = _swift_lit(m.group(1), funcs), _callee(text, m.start())
            if p and p.startswith(re.escape(W)[:8]) and _serves(text, callee, label):
                pats.setdefault(p, "%s(%s: %s), drawn .whooshAx(%s)" % (callee, label, m.group(1), label))
    return pats


def standin_boxes_case(served, folder):
    """R8.3: every quick start id the stand-in served a box for in the clean run is one the app serves a box for (app_box_ids)."""
    pats = app_box_ids(folder)
    ids = sorted(ax for ax in served if ax.startswith(W))
    unserved = [ax for ax in ids if not any(re.fullmatch(p, ax) for p in pats)]
    return not unserved and bool(ids), "%d quick start ids the stand-in served a box for, compared with %d ways the app's source serves one; served by the stand-in only: %s" % (
        len(ids), len(pats), unserved or "none")


# Round 5 (lead, build 8d95521bb): ruling M2's fold hung the closed Duo and is out; its case says NOT JUDGED until a build of M2 lands
EXPECT_NOT_JUDGED = {}   # round 5 step 2: ruling M2 built again (WelcomeFoldStack), its case judged


NOT_JUDGED_IS_RED = {"scan-unserved"}


def selftest():
    table = []
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        if line.startswith("# MUT "):
            table.append([p.strip() for p in line[len("# MUT "):].split("|")])
    # r8 R8.3: every id the clean stand-in serves a box for is recorded, then held against the ids the app's source serves a box for
    served, measure = set(), StandIn.measure
    def recorded(self, ax):
        f = measure(self, ax)
        if f and f.get("frame"):
            served.add(ax)
        return f
    StandIn.measure = recorded
    try:
        clean = standin_run()
    finally:
        StandIn.measure = measure
    ok, detail = standin_boxes_case(served, FOLDER)
    clean["IP-quickstart-self.standin-boxes-served"] = ["PASS" if ok else "FAIL"]
    print("self   IP-quickstart-self.standin-boxes-served %s %s" % ("PASS" if ok else "FAIL", detail))
    # a case whose ruling has no build in this tree says NOT JUDGED, and the self-test holds it to that (never green, never silent)
    bad_clean = {c: v for c, v in clean.items() if (any(x != "NOT JUDGED" for x in v) if c in EXPECT_NOT_JUDGED else any(x != "PASS" for x in v))}
    for cid, v in sorted(clean.items()):
        print("clean  %-44s %s" % (cid, ",".join(v)))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        folder = mutated_folder(name) if name in SRC_MUTANTS else FOLDER
        try:
            res = standin_run((name,), folder)
        finally:
            if folder != FOLDER:
                shutil.rmtree(folder, ignore_errors=True)
        # r8 (the lead's bar): a box the app does not serve leaves the case NOT JUDGED ("not measured"); for that mutant it counts as seen
        red = "FAIL" in res.get(case, []) or (name in NOT_JUDGED_IS_RED and "NOT JUDGED" in res.get(case, []))
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED"))
        if not red:
            missed.append(name)
    print("clean: %d cases, %d not green %s; %d mutants, %d not seen red %s" % (len(clean), len(bad_clean), sorted(bad_clean), len(table), len(missed), missed))
    n, f = len(clean) + len(table), len(bad_clean) + len(missed)
    print("%d checks, %d failed, 0 not judged" % (n, f))
    print("selftest: %d cases, %d failed" % (n, f))   # r8: the lead's bar reads this line
    return 0 if f == 0 and table else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
