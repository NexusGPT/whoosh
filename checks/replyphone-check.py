#!/usr/bin/env python3
"""The phone reply (IP-reply-1 to IP-reply-6, docs/TEST-PLAN.md "iPhone build of 18 Nov 2026"; todo ux-reply, docs/lanes/iphone-plan.json; screens 33 to 39).

Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR) and reads the app's own words:
  rows iphone-reply.state         what is open, the text, the AI mark, the header, the dictation, and how the screen is presented (full, no sheet)
  rows iphone-reply.dictate       the microphone's state and how many taps it has had (the permission is asked by the first tap, never by the opening)
  rows iphone-reply.cards         one row per send of the thread: waiting, sent, or not sent (its sentence, the engine's words, the ids of its acts)
  rows iphone-reply.card.drafts   the thread's saved drafts and how many cards are drawn (none beside the open reply, one when several are saved)
  rows iphone-frame.undo          the frame's ONE undo capsule while a send waits in its window (the reply registers its state as a source; no capsule of its own)
  rows iphone-frame.state         the frame's box, to read that the reply fills it
Expected values come from the design fixture (journeys/lib/fixture.py), docs/CONSTANTS.md and the catalogue (Sources/Resources/Localizable.xcstrings),
never from a built screen. The reply is the Mac's quick reply under a full screen: its words, header, AI draft, send and undo are the core's.
Source cases run on every launch and with no app: ONE NavigationStack (the root's), no sheet, no literal text, every drawn control has its act and every
act its control, the four keys carry the frame's slot ids, no device size typed, the microphone untouched at the opening, every word in the catalogue,
the effects of the outside-owns patch (registry line, catalogue keys) are in the tree.
A test copy starts on the first-launch welcome: this check leaves it through the flow's own controls (journeys/lib/phonestart.py), or says NOT JUDGED with the remedy.
A word follows a tap by 0.1 s or more under load: a step waits for the word it wants, up to a ceiling, never for two equal reads.
Run: WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<the iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/replyphone-check.py
Self-test (no app, no simulator): python3 checks/replyphone-check.py --selftest   (a stand-in phone: clean is green; every mutant below turns its case red)
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import atexit
import datetime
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
FOLDER = os.path.join(ROOT, "Sources", "Features", "ReplyPhone")
PATCH = None   # the check reads no file under _captures/ at run time (the build tree holds none): the patch's effects are judged in the tree
CATALOGUE = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
S = "iphone-reply"
UNDO_BTN = "iphone-frame.undo.button"      # the frame capsule's Undo (PhoneCapsule)
STATE, DICT, CARDS, DRAFTS, CAPSULE = S + ".state", S + ".dictate", S + ".cards", S + ".card.drafts", "iphone-frame.undo"
K_CANCEL, K_SEND, K_WRITE, K_MIC = S + ".key.way-out", S + ".key.act", S + ".key.tools.0", S + ".key.tools.2"
K_ATTACH = S + ".key.tools.1"
K_CAMERA = S + ".tools.camera"
WORDS = "Merci Lefèvre, d’accord pour jeudi"             # accents and a curly apostrophe (IP-reply-2)
SPOKEN = "Thursday at ten works for me"
REASON = "The mail server asked us to try later."
CODE = "451 4.7.1"
FAIL_OP = "quick-send"                                         # the op the fixture core fails for a plain reply (QuickReplyModel.send takes plainCommand's op; par-quickreply.py arms the same)
RETRY_VERB = "fixture send-retry-at <ms>"                           # the test engine's verb that makes the next refused send a retrying one (lane/root c1a82a8c4: armed, the next refused send reads retrying at that time; fail-next quick-send after the arm lands on it)
SPEECH_VERB = "fixture speech-model failed"                       # the test engine's refused download (a patch, _captures/reply/speech-failed.patch; the rig's loopback stub serves the SEARCH model only)
MISSING_VERB = "fixture send-refuse-field <field> <engine words>"
WAIT_S, STEP_S = 5.0, 0.1                                   # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md)
WELCOME = "iphone-welcome-accounts"
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md) or fix journeys/lib/phonestart.py"
# Ids drawn as rows or states, not as controls: no act is asked of them.
ROWS_ONLY = {"dictateState", "speechLine", "settled", "dictationSettled", "state", "screen", "note", "header", "to", "ai", "line", "quoted", "dictate", "cards", "draftCards", "draft", "draftDeleted", "routerBack", "testHoldUndo", "byVoice", "dictateKeys", "testScroll"}
SPEECH_KEY = "The speech model could not be downloaded. Tap the microphone to try again."
PATCH_KEYS = ("Draft kept", "Write again", "%@ passages used", "Draft · kept %@", "Sending to %@", "One passage used", "Trying again in %@ min", "Whoosh tries again at %@.", "This iPhone's speech · %@", SPEECH_KEY)   # the catalogue keys the outside-owns patch adds
FEATURE_FUNCS = {"toChip", "outgoing"}                      # ids built with an index that are rows, not controls

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT reply-as-sheet           | IP-reply-1.full-screen          | the reply opened as `.sheet { ReplyPhoneScreen }` with a detent (and the surface word of a sheet), not a push of the root's stack
# MUT quote-open-at-start      | IP-reply-1.quoted-folded        | ReplyPhoneState.begin sets quotedOpen = true: the mail answered shows whole at the opening
# MUT quote-toggle-dead        | IP-reply-1.quoted-folded        | the quote's button action is `{}` (ReplyPhoneQuoted)
# MUT header-stays-closed      | IP-reply-1.header-opened        | the "Cc, From" button's action is `{}` (ReplyPhoneHeader.toRow)
# MUT header-jumps              | IP-reply-1.header-opened        | the title comes back 8 pt off its place when the header closes (ReplyPhoneScreen frame alignment)
# MUT title-stays-when-open      | IP-reply-1.header-opened        | the title stays drawn over the opened header rows (drawing 34 draws none)
# MUT passages-plural-one       | IP-reply-1.ai-draft             | one passage reads "1 passages used" (ReplyPhoneWords.passages has no singular)
# MUT acts-overflow            | IP-reply-4.acts                 | the Not sent card's key line runs past its card (ReplyPhoneActRow draws one HStack that does not wrap)
# MUT draft-acts-overflow      | IP-reply-3.kept-card-time-and-fit | the kept draft's key line runs past its card
# MUT kept-12h                 | IP-reply-3.kept-card-time-and-fit | the draft card says "Draft · kept 9:40 AM" (ReplyPhoneWords.time uses the system's 12-hour style)
# MUT retry-line-missing       | IP-reply-4.retry-line-far       | a refusal with a retry time draws no "Whoosh tries again at" line (ReplyPhoneOutgoingCard)
# MUT retry-line-twice         | IP-reply-4.retry-line-time      | the "Whoosh tries again at" line is drawn under a head that already says "Trying again in 10 min"
# MUT retry-line-always        | IP-reply-4.retry-line-absent    | the line is drawn for a refusal the engine will not try again
# MUT retry-verb-missing       | IP-reply-4.retry-line-time      | the test engine has no `fixture send-retry-at`: the case says NOT JUDGED naming it, never green (the real state today)
# MUT settled-row-missing       | IP-reply-1.settled-rows         | the screen serves no `iphone-reply.settled` row (ReplyPhoneFeature.rowSources); it is served when the push has ended, from the screen's own geometry: a picture cannot wait for the drawn screen
# MUT speech-failure-silent    | IP-reply-1.speech-download-refused | a refused download leaves the editing screen with no sentence (ReplyPhoneScreen, the line above the tools row)
# MUT speech-verb-missing      | IP-reply-1.speech-download-refused | the test engine has no `fixture speech-model failed`: the case says NOT JUDGED naming it, never green (the real state until the patch is taken)
# MUT cancel-keeps-download-wish | IP-reply-1.cancel-during-download-stays-silent | Cancel while the model downloads withdraws nothing (PhoneSpeech.reset leaves the idle controller alone, finished() begins listening): the microphone listens after the person cancelled (today's app, device session s111)
# MUT countdown-dies-with-screen | IP-reply-2.sent-after-window | the send is counted down by the reply screen: once it is left, the card stays on waiting
# MUT reset-keeps-state         | IP-reply-6.reset-clears         | `fixture reset` leaves the reply open with its words, header and microphone (ReplyPhoneState.registerReset not registered)
# MUT retry-in-seconds         | IP-reply-4.retry-line-time      | a retry ten minutes ahead reads "Trying again in 600 s" (ReplyPhoneWords.tryingAgain has no minutes)
# MUT dictation-empty          | IP-reply-1.dictation            | the dictation screen draws only the keys, the title, the wave and the stop (no To line, no folded mail): nearly one colour
# MUT src-own-top-row          | IP-reply-src.drawn-look         | the top row is drawn by the screen itself, not by the frame's PhoneTopLine (selftest copies the folder)
# MUT src-tools-glass          | IP-reply-src.drawn-look         | the send circle drawn on glass (selftest copies the folder)
# MUT src-discard-top          | IP-reply-src.drawn-look         | Discard draft is not on the tool line over an AI draft (selftest copies the folder)
# MUT src-quote-capsule        | IP-reply-src.drawn-look         | the quoted card with the 24 pt card radius (a capsule), not the drawn 12 (selftest copies the folder)
# MUT src-quote-plain          | IP-reply-src.drawn-look         | the quoted mail without its card (selftest copies the folder)
# MUT src-chip-large           | IP-reply-src.drawn-look         | the To chip given the large fixed height (selftest copies the folder)
# MUT src-note-not-live        | IP-reply-src.drawn-look         | the dictation note is not live: Listening is not drawn in red (selftest copies the folder)
# MUT src-stop-dark            | IP-reply-src.drawn-look         | the stop key drawn in the darker fact red, not the danger hue (selftest copies the folder)
# MUT src-wave-low             | IP-reply-src.drawn-look         | the wave pushed to the foot by a spacer above it (selftest copies the folder)
# MUT src-dictation-plain-to   | IP-reply-src.drawn-look         | the dictation To line as plain words, not the chip (selftest copies the folder)
# MUT src-cap-split            | IP-reply-src.tools-one-cap      | the paper clip outside the cap: the three tools are not one group (selftest copies the folder)
# MUT src-tools-in-column-on-closed-duo | IP-reply-src.tools-in-foot-row | the tools stay in the column on the closed Duo (the real column cannot hold them under the keyboard: the microphone ghosted) (selftest copies the folder)
# MUT src-cap-order            | IP-reply-src.tools-one-cap      | the signs not in the drawing's order (selftest copies the folder)
# MUT src-many-stars          | IP-reply-src.drawn-look         | the tool line draws a system star, not the board's outlined star from the frame (selftest copies the folder)
# MUT src-star-copy            | IP-reply-src.drawn-look         | a copy of the star's path in the reply's folder (the frame's check FL54 fails on one) (selftest copies the folder)
# MUT tools-drawn-twice         | IP-reply-1.one-drawing-per-key  | in the closed Duo's column the tools are drawn by the frame AND by the screen's own row: a key id with two controls (owner 16:48 picture)
# MUT src-own-column-test       | IP-reply-src.drawn-look         | the screen decides "in the column" by its own test, not by ReplyPhoneKeys.inColumn (the two can disagree: keys drawn twice or not at all) (selftest copies the folder)
# MUT undo-from-the-list-stays | IP-reply-2.undo-from-the-list | Undo pressed on the list cancels the send but opens no reply (the words are lost to the person)
# MUT src-settled-at-zero       | IP-reply-src.drawn-look         | the settled rows compare the screen's left edge with 0 (never served on the closed Duo, where the box starts elsewhere) (selftest copies the folder)
# MUT discard-margin-6          | IP-reply-1.discard-margin       | "Discard draft" on the tool line starts 6 pt from the screen's edge (the row's own padding), not the page's 14
# MUT src-appeared-flag          | IP-reply-src.drawn-look         | the screen's "on screen" is a flag again, cleared when the route is dropped (a kept screen never sets it again: the settled rows are never served) (selftest copies the folder)
# MUT camera-dead               | IP-reply-2.camera-door          | the camera does nothing
# MUT src-camera-opens-tiles     | IP-reply-src.drawn-look         | the camera ends on the four tiles, not the camera door (selftest copies the folder)
# MUT send-note-lost-after-done | IP-reply-2.undo-twice-after-done | after the Done is taken back the frame does not show the send's note again (its Undo is out of sight)
# MUT camera-opens-tiles        | IP-reply-2.camera-door          | the camera tap opens the Add card on its four tiles, not on the camera door
# MUT stop-under-bar            | IP-reply-1.dictation-closed-duo | the stop key's lower half is under the frame's foot bar on the closed Duo
# MUT tools-while-listening     | IP-reply-1.dictation-closed-duo | the foot bar still holds the three tools while listening
# MUT dictation-back-key        | IP-reply-1.dictation-closed-duo | the top line with its back key shows beside the column's Cancel and the title stands 28 pt low
# MUT src-dictation-top-always   | IP-reply-src.drawn-look         | the dictation draws the frame's top line (a back key) on the closed Duo too (selftest copies the folder)
# MUT src-own-pane-head          | IP-reply-src.drawn-look         | the column head sets its own numbers instead of the frame's PhoneHead rule (selftest copies the folder)
# MUT cancel-keeps-focus        | IP-reply-2.focus-follows-the-field | the focus stays on the field after Cancel (the keyboard stays up over the thread)
# MUT src-chip-15               | IP-reply-src.drawn-look         | the recipient chip back at 15 pt (selftest copies the folder)
# MUT src-tools-grey-24         | IP-reply-src.drawn-look         | the tool signs back at 20 pt in the grey (selftest copies the folder)
# MUT src-dictation-title-low   | IP-reply-src.drawn-look         | the dictation title 4 pt lower than the reply at rest's (selftest copies the folder)
# MUT src-retry-head-plain      | IP-reply-src.drawn-look         | a retrying card keeps a plain grey line, no dot (selftest copies the folder)
# MUT speech-note-missing       | IP-reply-1.dictation-speech-line | the line under the waves is not drawn while listening
# MUT src-speech-note-english   | IP-reply-src.drawn-look         | the line is a literal English sentence, not the catalogue's (selftest copies the folder)
# MUT src-focus-late            | IP-reply-src.drawn-look         | the focus is asked inside onAppear's own turn again: the keyboard's load holds the first frame (selftest copies the folder)
# MUT src-after-frame-one-tick  | IP-reply-src.drawn-look         | the after-frame helper runs the work on the first tick (no drawn frame guaranteed) (selftest copies the folder)
# MUT drop-loses-draft          | IP-reply-1.drop-keeps-draft     | a drop that is not Cancel loses the words typed
# MUT drop-keeps-listening      | IP-reply-1.drop-ends-dictation  | a drop while listening leaves the microphone going
# MUT src-dismissed-no-reset    | IP-reply-src.drawn-look         | dismissed() does not stop the dictation (selftest copies the folder)
# MUT src-no-body-words-hook    | IP-reply-src.drawn-look         | the placeholder lacks the frame's phoneReplyBodyWords hook (selftest copies the folder)
# MUT src-caption-low           | IP-reply-src.drawn-look         | the dictation caption on the screen gutter and 46 under the wave (selftest copies the folder)
# MUT src-write-again-sign      | IP-reply-src.drawn-look         | a spark stands before "Write again" (selftest copies the folder)
# MUT src-retry-line-twice      | IP-reply-src.drawn-look         | the card draws the retry time line whatever the head says (selftest copies the folder)
# MUT src-words-hook-late       | IP-reply-src.drawn-look         | the words' hook after the placeholder's paddings (selftest copies the folder)
# MUT src-quote-cleared-on-drop | IP-reply-src.drawn-look         | dismissed() clears the quoted mail at once (selftest copies the folder)
# MUT src-stop-in-flow          | IP-reply-src.drawn-look         | the stop key back in the column of rows (off the screen when the rows are taller than the space) (selftest copies the folder)
# MUT src-sethead-no-instance   | IP-reply-src.drawn-look         | a setHead( call without the drawing's instance (selftest copies the folder)
# MUT src-send-no-frame         | IP-reply-src.drawn-look         | the phone's Send reports no box to the frame (selftest copies the folder)
# MUT src-r8-words-area         | IP-reply-src.drawn-look         | the words' area at 112 (selftest copies the folder)
# MUT src-r9-row-47            | IP-reply-src.drawn-look         | the header rows 47 apart (selftest copies the folder)
# MUT src-r10-gap              | IP-reply-src.drawn-look         | "Write again" 8 after "Discard draft" (selftest copies the folder)
# MUT src-r11-stop             | IP-reply-src.drawn-look         | the stop key 10 low (selftest copies the folder)
# MUT src-r12-tools-30          | IP-reply-src.drawn-look         | the tools line 30 above the keyboard (selftest copies the folder)
# MUT src-r4-no-ground          | IP-reply-src.drawn-look         | the inset block has no ground of its own (a strip of what is behind shows under the tools line) (selftest copies the folder)
# MUT src-acts-no-room          | IP-reply-src.drawn-look         | the one-line acts form with no spare point (selftest copies the folder)
# MUT page-moves                | IP-reply-1.header-opened        | the page stands 11 lower after the header closes (and 7 higher while listening) with the head's own pad right: the line says "the page moved, the head's pad is right: the frame's"
# MUT src-send-not-pressed      | IP-reply-src.drawn-look         | a send does not call the frame's pressed(Send) before it starts (selftest copies the folder)
# MUT src-r13-body-22           | IP-reply-src.drawn-look         | the words in the scale's body 22 (selftest copies the folder)
# MUT src-r14-head-short        | IP-reply-src.drawn-look         | the short head back to 0 over and 8 under the title (selftest copies the folder)
# MUT src-r15-wave-26           | IP-reply-src.drawn-look         | the dictation wave at 26 (selftest copies the folder)
# MUT src-focus-left-never-asked | IP-reply-src.focus-asked-again | a focus that leaves the open reply with no word of the owner is never asked again (today's form, s318)
# MUT src-focus-reask-unbounded | IP-reply-src.focus-asked-again | the leave's re-ask bounded at more than one per open (round 1: one is the bound, the hide key cannot be told)
# MUT src-focus-asked-once      | IP-reply-src.focus-held         | the open asks the body's focus once and never again (today's single ask): a lost ask leaves the reply with no keyboard (s252 round 1) (selftest copies the folder)
# MUT src-door-no-focus        | IP-reply-src.focus-held         | the body's door sets header and AI focus only (today's door): when both already read so, it asks nothing (s252 round 1) (selftest copies the folder)
# MUT src-focus-stale            | IP-reply-src.drawn-look         | the focus mirror is not cleared when the reply goes (the row says the field holds the focus with no screen) (selftest copies the folder)
# MUT hold-door-dead            | IP-reply-2.hold-capsule-door    | the test door does not hold the capsule: it is gone when the real window ends
# MUT src-test-name-bare         | IP-reply-src.drawn-look         | the line that reads WHOOSH_SOCKET_DIR stands bare, so the Release iPhone build compiles a test name (selftest copies the folder)
# MUT src-hold-door-unguarded   | IP-reply-src.drawn-look         | the hold door exists on a real copy too, or the undo source does not read the hold (selftest copies the folder)
# MUT src-title-in-head-mixed   | IP-reply-src.drawn-look         | title_in_head from two heads' tops (selftest copies the folder)
# MUT src-act-end-on-key        | IP-reply-src.drawn-look         | an act's end measured on the key's box (selftest copies the folder)
# MUT column-head-hides-open    | IP-reply-1.header-opened        | on the closed Duo the head (title and "Draft kept") goes with the header open
# MUT src-column-head-conditional | IP-reply-src.drawn-look       | the column head is drawn only while the header is closed (selftest copies the folder)
# MUT src-wave-stiff             | IP-reply-src.drawn-look         | the tallest wave bars held within 6 % (a stiffer wave: the motion is the 55 to 100 % scale of every bar) (selftest copies the folder)
# MUT src-card-counts-held       | IP-reply-src.drawn-look         | the sent card keeps counting under the test hold (a picture never stands still) (selftest copies the folder)
# MUT write-key-silent          | IP-reply-1.write-key-shows-its-press | the first tool keeps its word after the draft is written: nothing the frame draws changes (device run 1fce27de8)
# MUT src-write-key-fixed-word   | IP-reply-src.drawn-look         | the first tool's word is fixed in the key set (selftest copies the folder)
# MUT half-fold-set-nil         | IP-reply-1.half-fold-keys       | in the half fold the reply's key set does not answer (the desk row would be empty)
# MUT voice-opens-only          | IP-reply-2.opened-by-voice      | the reply opened by voice opens but does not start the dictation
# MUT src-half-fold-not-keyed   | IP-reply-src.drawn-look         | the key set answers only in a column, not in the half fold (selftest copies the folder)
# MUT src-voice-no-start        | IP-reply-src.drawn-look         | the voice open never starts the dictation once the reply is up (selftest copies the folder)
# MUT foot-never-handed         | IP-reply-1.keys-handed-over     | the frame never hands the foot to the reply (foot_handed stays false): the reply's keys have no doors
# MUT marks-missing             | IP-reply-1.first-build-marks    | the state row serves no first-build marks (a test copy that records nothing)
# MUT src-marks-on-real-copy    | IP-reply-src.drawn-look         | the first-build marks are recorded on a real copy too (selftest copies the folder)
# MUT src-speech-at-first-frame  | IP-reply-src.drawn-look         | `dictating` asks the speech part with no tap (builds the session at the first frame) (selftest copies the folder)
# MUT src-no-first-to           | IP-reply-src.drawn-look         | the first frame draws no To chip before begin (selftest copies the folder)
# MUT src-first-to-any-argument | IP-reply-src.drawn-look         | the first frame's chip is drawn whatever mail the reply opens on (a wrong name for one frame) (selftest copies the folder)
# MUT src-first-to-cross        | IP-reply-src.drawn-look         | the first frame's chip carries a cross it cannot honour (selftest copies the folder)
# MUT src-no-words-target       | IP-reply-src.drawn-look         | the placeholder reports no .words target (the field's words have no place to land) (selftest copies the folder)
# MUT src-placeholder-always    | IP-reply-src.drawn-look         | the placeholder is shown whatever wordsArrived says (two phrases at once) (selftest copies the folder)
# MUT src-dictation-plain-stack | IP-reply-src.drawn-look         | the dictation rows back in a plain stack that a short space centres (selftest copies the folder)
# MUT column-set-stale          | IP-reply-1.dictation-keys-follow | the column keeps Send (and the tools) while the reply listens: the frame is never asked for the set again
# MUT src-dictating-unobserved  | IP-reply-src.drawn-look         | `dictating` does not read the speech revision: the frame's key set is not asked again when the session starts or ends (selftest copies the folder)
# MUT attach-id-starts-mic      | IP-reply-2.each-tool-by-its-id  | the paper clip's id starts the listening (a user pressing Attach a file dictates)
# MUT tool-ids-shifted          | IP-reply-2.each-tool-by-its-id  | the tools' ids are in another order than their words (a list pressing tools.1 for the microphone presses the paper clip)
# MUT half-fold-tools-listening | IP-reply-1.dictation-keys-follow | in the half fold the desk row keeps the three tools while the reply listens (one rule for every layout: none)
# MUT src-tools-while-listening | IP-reply-src.drawn-look         | the key set registers the tools while listening again (selftest copies the folder)
# MUT half-fold-caption-over-stop | IP-reply-1.dictation-keys-follow | in the half fold the caption stands over the stop key (the page's rows are too tall for the 455 pt above the fold)
# MUT src-half-fold-transcript-tall | IP-reply-src.drawn-look      | the transcript keeps its 168 pt box in the half fold (selftest copies the folder)
# MUT src-card-not-held         | IP-reply-src.drawn-look         | the card keeps following the engine while the capsule is held (a card that says Sent under an Undo capsule) (selftest copies the folder)
# MUT quote-sliver              | IP-reply-1.foot-whole-or-absent | the quoted card straddles the visible part's foot at rest (a sliver above the fold)
# MUT quote-unreachable         | IP-reply-1.foot-whole-or-absent | the quoted card is absent at rest and a scroll never brings it in (it cannot be reached)
# MUT fits-card-leaves          | IP-reply-1.foot-whole-or-absent | on the closed Duo (the page fits, the card whole at rest) the scroll act carries the card under the foot
# MUT src-quote-in-flow         | IP-reply-src.drawn-look         | the page rows are a plain stack again: the last row straddles the foot (selftest copies the folder)
# MUT src-no-tool-handed        | IP-reply-src.drawn-look         | the key set hands the frame no tool at all (the closed Duo's foot row stays empty: foot_tools empty) (selftest copies the folder)
# MUT src-span-read-by-view     | IP-reply-src.drawn-look         | a view reads the card's measured span (a layout loop waiting to happen) (selftest copies the folder)
# MUT src-note-no-sentence      | IP-reply-src.drawn-look         | the reply's undo note carries only a verb and a sender: the capsule reads "Sending · name", not the Mac's "Sending to name" (selftest copies the folder)
# MUT src-undo-public           | IP-reply-src.drawn-look         | a member of the undo source is public over the frame's internal types (the compile error of 20 Nov) (selftest copies the folder)
# MUT src-source-not-registered | IP-reply-src.drawn-look         | the reply registers no PhoneUndoSource (the send in its window shows no capsule) (selftest copies the folder)
# MUT src-send-names-no-half   | IP-reply-src.drawn-look         | the reply's own Send button does not name its half (the capsule shows in the wrong half on the opened Duo) (selftest copies the folder)
# MUT src-no-route-watch        | IP-reply-src.drawn-look         | nothing opens the reply but its drawn screen: a stack held back leaves the reply closed under the first words (selftest copies the folder)
# MUT src-capsule-loop        | IP-reply-src.drawn-look         | the undo of a send reads geometry (onGeometryChange) again: the layout loop of 20 Nov (selftest copies the folder)
# MUT src-card-flat             | IP-reply-src.drawn-look         | the sent card without the Lift shadow (selftest copies the folder)
# MUT src-pane-top-line          | IP-reply-src.drawn-look         | the Duo pane draws the top line with its back link (selftest copies the folder)
# MUT src-camera               | IP-reply-src.drawn-look         | a camera in the frame's key set (the closed Duo's C3 and D3 hold three tools) (selftest copies the folder)
# MUT src-attach-by-hand       | IP-reply-src.drawn-look         | the paperclip skips the Mac's pop-out route (selftest copies the folder)
# MUT src-no-clip              | IP-reply-src.drawn-look         | the paperclip missing from the key set (selftest copies the folder)
# MUT typing-lost               | IP-reply-2.send-card-and-capsule | the words typed after the screen opened never reach the draft: a FAIL of the screen, not a missing verdict
# MUT focus-kept-on-send        | IP-reply-2.keys-given-up-on-send | the reply keeps the focus on its text after a send: the keyboard stays up over the thread (ReplyPhoneState.letGoOfKeys not called)
# MUT open-only-on-appear       | IP-reply-2.reopen-at-once       | the reply opens only in onAppear: way out and the same door again at once leaves the screen up with no open reply
# MUT column-keeps-back-link   | IP-reply-1.pane-head            | in a pane of the Duo the reply keeps the frame's top line with its back link: the title stands 29 pt low (O2)
# MUT capsule-spins            | IP-reply-2.app-answers-under-the-capsule | the capsule in its window sends the main thread into a layout loop: the app answers in seconds, never (the hang of 20 Nov)
# MUT ai-draft-unmarked        | IP-reply-1.ai-draft             | the AI draft lands in the text with no mark (`ai.shown` false in ReplyPhoneEditor)
# MUT ai-draft-empty           | IP-reply-1.ai-draft             | Write a draft sends no command (ReplyPhoneActs.writeDraft returns false)
# MUT ai-change-dead           | IP-reply-1.ai-change            | the arrow beside the change field does nothing (ReplyPhoneActs.requestChange returns false)
# MUT ai-discard-keeps         | IP-reply-1.ai-discard           | Discard draft leaves the AI's words in the text (ReplyPhoneActs.discardAI returns false)
# MUT dictation-state-missing  | IP-reply-1.dictation            | the microphone tap does nothing (ReplyPhoneState.micTap returns before speech.tap())
# MUT dictation-words-lost     | IP-reply-1.dictation-words      | the sink is not bound: the words go to the Mac composer's field, not the reply (ReplyPhoneState.bindDictation)
# MUT cancel-loses-words       | IP-reply-1.cancel-keeps         | Cancel does not keep the words as the thread's draft (ReplyPhoneState.cancel skips q.close)
# MUT reply-swipe-takes-the-mail | IP-reply-2.reply-swipe-lands-on-the-mail | a finger's back on the reply pops the mail's page with it: the list on top (the lead's s844, build 88bc028ba)
# MUT reply-swipe-loses-the-words | IP-reply-2.reply-swipe-keeps-the-words | a finger's back on the reply leaves without the words kept as the mail's draft
# MUT undo-clears-draft        | IP-reply-2.undo-keeps-words     | Undo opens the reply with an empty field (ReplyPhoneState.undoSend opens the screen before q.undo restores the text)
# MUT undo-strips-accents      | IP-reply-2.undo-keeps-words     | the restored words are folded to ASCII (a copy that normalises the draft)
# MUT no-capsule               | IP-reply-2.send-card-and-capsule | the thread mounts no ReplyPhoneCapsule, and its row is not served
# MUT no-sent-card             | IP-reply-2.send-card-and-capsule | the thread mounts no ReplyPhoneCards, and its rows are not served
# MUT capsule-never-empties    | IP-reply-2.capsule-ring-empties | the capsule's outline is drawn full all the window (PhoneUndoOutline-style fraction returns 1)
# MUT undo-leaves-the-send     | IP-reply-2.undo-cancels         | the capsule's Undo opens the reply but cancels nothing (ReplyPhoneState.undoSend skips q.undo)
# MUT mail-leaves-on-undo      | IP-reply-2.undo-cancels         | no Undo exists: the capsule has no button (the entry leaves the outbox)
# MUT two-draft-cards          | IP-reply-3.one-card-newest      | the draft card is drawn for every saved draft (ThreadCardsRegistry.cardDraft returns the list)
# MUT card-beside-open-reply   | IP-reply-3.none-beside-open     | the draft card is drawn while the reply is open (cardDraft ignores q.showsBox)
# MUT draft-kept-after-send    | IP-reply-3.after-resend-once    | the send does not delete the draft the field had open (QuickReplyModel.send skips drafts.delete)
# MUT mail-twice               | IP-reply-3.after-resend-once    | Continue draft leaves the refused entry in the outbox beside the new send (editFailed skips cancelSend)
# MUT continue-empty           | IP-reply-4.continue-keeps-words | Continue draft opens an empty reply (ReplyPhoneState.continueFailed opens the screen before editFailed)
# MUT sentence-english         | IP-reply-4.sentence-language    | the card's sentence is the English key on every screen (Words.text bypassed in ReplyPhoneWords.refusal)
# MUT sentence-is-engine       | IP-reply-4.sentence-catalogue   | the card says the engine's own words as its sentence, with no catalogue sentence and no Details
# MUT acts-missing             | IP-reply-4.acts                 | the refused card draws only Send now and Discard draft
# MUT details-dead             | IP-reply-4.details              | the card's Details button action is `{}` (ReplyPhoneOutgoingCard)
# MUT details-row-missing      | IP-reply-4.details              | the refused card serves no row at its Details id (ReplyPhoneFeature.rowSources, ReplyPhoneProbe.details)
# MUT details-row-always       | IP-reply-2.send-card-and-capsule | the Details row is served for a card that waits (the picture runner would not wait for a refusal)
# MUT fail-op-send             | IP-reply-4.acts                 | the check arms the fixture's failure on the op `send`, which a plain reply never takes: no refused card
# MUT send-refuse-verb-missing | IP-reply-4.screen-details     | the test engine has no `fixture send-refuse-field`: the case says NOT JUDGED naming it, never green (the real state today)
# MUT details-line-dead        | IP-reply-4.screen-details     | the screen's Details line does nothing (ReplyPhoneIds.lineDetails click returns false)
# MUT discard-keeps-card       | IP-reply-4.discard              | Discard draft does not cancel the refused entry (ReplyPhoneState.discardFailed returns false)
# MUT send-now-dead            | IP-reply-4.send-now             | Send now queues nothing again (ReplyPhoneState.sendNow returns false)
# MUT permission-at-open       | IP-reply-5.no-ask-before-tap    | the screen's onAppear calls ReplyPhoneState.micTap (the microphone is touched at the opening)
# MUT permission-never-asked   | IP-reply-5.asked-by-the-tap     | the microphone tap starts no session (the first tap asks nothing)
# MUT cc-typed-nowhere         | IP-reply-6.header-fields        | the socket's text reaches the body, not the Cc row (typeText skips q.header.type)
# MUT from-pick-dead           | IP-reply-6.from                 | a pick in the From list changes nothing (QuickReplyModel.pickAccount refuses)
# MUT chip-remove-dead         | IP-reply-6.to-chip              | the chip's × does nothing (QuickReplyHeaderState.remove returns false)
# MUT welcome-stays            | (every driven case NOT JUDGED)  | the app cannot leave the welcome
# MUT src-sheet                | IP-reply-src.no-sheet           | a `.sheet(` in a ReplyPhone file (selftest copies the folder)
# MUT src-inner-stack          | IP-reply-src.one-stack          | a NavigationStack( opened in a ReplyPhone file (selftest copies the folder)
# MUT src-literal-text         | IP-reply-src.no-literal-text    | Text("Reply") typed in a ReplyPhone file (selftest copies the folder)
# MUT src-mic-at-open          | IP-reply-src.mic-not-at-open    | state.micTap() inside the screen's onAppear (selftest copies the folder)
# MUT src-act-without-control  | IP-reply-src.act-has-control    | the microphone's `.whooshAx(ReplyPhoneIds.mic)` removed from ReplyPhoneTools.swift (selftest copies the folder)
# MUT src-control-without-act  | IP-reply-src.control-has-act    | a control drawn with an id no click target answers (selftest copies the folder)
# MUT src-key-id-drift         | IP-reply-src.key-ids            | ReplyPhoneIds.send is not the frame's act slot id (selftest copies the folder)
# MUT src-device-size          | IP-reply-src.no-device-size     | UIScreen.main read in a ReplyPhone file (selftest copies the folder)
# MUT src-word-missing         | IP-reply-src.words              | a Words.text key the catalogue and the patch do not carry (selftest copies the folder)
# MUT src-register-two-lines   | IP-reply-src.registration       | the screen's registration split over two lines, which the routes check cannot read (selftest copies the folder)
# MUT src-file-long            | IP-reply-src.file-size          | a ReplyPhone view file over 200 lines (selftest copies the folder)
# MUT src-patch-gone-key-missing | IP-reply-src.patch      | the tree's catalogue lacks one of its five keys (selftest edits a stand-in tree)
# MUT src-patch-gone-no-registry | IP-reply-src.patch      | FeatureRegistry does not list ReplyPhoneFeature (selftest edits a stand-in tree)
# MUT src-no-registry          | IP-reply-src.registry           | FeatureRegistry.all does not list ReplyPhoneFeature (selftest edits a stand-in tree)
# MUT src-no-door              | IP-reply-src.door               | nothing in Sources/Features/ThreadPhone opens iphone-reply (the field still opens the composer)
# MUT src-no-card-mount        | IP-reply-src.mounts             | the thread mounts no ReplyPhoneCards
# MUT src-capsule-still-mounted | IP-reply-src.mounts           | the thread still mounts an own capsule of the reply (selftest copies the folder)
# MUT src-own-capsule          | IP-reply-src.drawn-look         | the reply draws a ReplyPhoneCapsule of its own again (selftest copies the folder)


class Clock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Run:
    def __init__(self, ctl, clock):
        self.ctl, self.clock, self.cases = ctl, clock, []

    def case(self, cid, fn):
        """fn returns (ok, detail); None as ok = not judged. A read that failed is not judged, never green."""
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = None, "%s: %s" % (type(e).__name__, e)
        self.cases.append((cid, "PASS" if ok else ("NOT JUDGED" if ok is None else "FAIL"), detail))
        return ok

    def wait_for(self, read, want, secs=WAIT_S):
        """Reads until the value is the one the step wants, up to a ceiling; returns the last value read."""
        end, got = self.clock.now() + secs, read()
        while got != want and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def wait_ok(self, read, secs=WAIT_S):
        """Reads until the value is truthy, up to a ceiling; returns the last value read."""
        end, got = self.clock.now() + secs, read()
        while not got and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def rows(self, ax):
        return self.ctl.rows(ax)

    def st(self):
        rows = self.ctl.rows(STATE)
        return rows[0] if rows else {}

    def surface(self):
        return self.ctl.uistate().get("surface")


def norm(text):
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


# ---------------------------------------------------------------- the catalogue (the words an expected sentence comes from)
def catalogue():
    with open(CATALOGUE, encoding="utf-8") as f:
        return json.load(f)["strings"]


def word(key, lang, strings=None):
    """The catalogue's text of a key in a language; English when the language lacks it (the app's own rule)."""
    loc = (strings or catalogue()).get(key, {}).get("localizations", {})
    return (loc.get(lang) or loc.get("en") or {}).get("stringUnit", {}).get("value", key)


def lang_of(env):
    m = re.search(r"-AppleLanguages\s*\(\s*([A-Za-z-]+)\s*\)", env.get("RIG_APP_ARGS", ""))
    return m.group(1) if m else "en"


def template_regex(text):
    """A catalogue sentence with %@ for the account's name, as a regex."""
    return re.compile("^" + re.escape(text).replace(re.escape("%@"), "(.+)") + "$")


# ---------------------------------------------------------------- the source cases: run on every launch and with no app
def swift_files(folder):
    return sorted(os.path.join(folder, n) for n in os.listdir(folder) if n.endswith(".swift"))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def brace_block(text, start):
    """The text of the `{ ... }` block that opens at or after index `start`."""
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        depth += text[j] == "{"
        depth -= text[j] == "}"
        if depth == 0:
            return text[i:j + 1]
    return text[i:]


def tree_catalogue(tree):
    path = os.path.join(tree, "Sources", "Resources", "Localizable.xcstrings")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("strings", {})


def patch_text(patch):
    if not patch:
        return ""
    try:
        return read(patch)
    except OSError:
        return ""


def source_cases(r, folder=FOLDER, patch=PATCH, tree=ROOT):
    files = swift_files(folder)
    text = {os.path.basename(p): read(p) for p in files}
    allsrc = "\n".join(text.values())
    # one NavigationStack in the app, the root's: the folder under test is read where it stands, the rest of Sources as it is
    sources = os.path.join(ROOT, "Sources")
    stacks = []
    for dirpath, _, names in os.walk(sources):
        for n in names:
            p = os.path.join(dirpath, n)
            if n.endswith(".swift") and not p.startswith(FOLDER + os.sep) and "NavigationStack(" in read(p):
                stacks.append(os.path.relpath(p, ROOT))
    stacks += ["%s (reply folder)" % n for n, t in text.items() if "NavigationStack(" in t]
    r.case("IP-reply-src.one-stack", lambda: (stacks == ["Sources/App/PhoneRootStack.swift"], "NavigationStack( in: %s" % stacks))
    bad = [n for n, t in text.items() if re.search(r"\.sheet\(|\.fullScreenCover\(|presentationDetents|\.popover\(|PhoneSheet", t)]
    r.case("IP-reply-src.no-sheet", lambda: (not bad, "a sheet, a cover or a detent in: %s" % bad if bad else "none: the reply is a push of the root's stack"))
    lit = []
    for n, t in text.items():
        for m in re.finditer(r'(?:Text|Label|Button)\("(?!\\\()([^"]+)"|\.accessibilityLabel\("([^"]+)"|TextField\("([^"]+)"', t):
            lit.append("%s: %s" % (n, next(g for g in m.groups() if g)))
    r.case("IP-reply-src.no-literal-text", lambda: (not lit, "literal user-facing text: %s" % lit if lit else "every word goes through Words.text"))
    # the microphone is touched by its first tap only (docs/PRD.md:30): nothing in the opening reaches it
    appear = brace_block(text.get("ReplyPhoneScreen.swift", ""), text.get("ReplyPhoneScreen.swift", "").find(".onAppear")) if ".onAppear" in text.get("ReplyPhoneScreen.swift", "") else ""
    begin = brace_block(text.get("ReplyPhoneState.swift", ""), text.get("ReplyPhoneState.swift", "").find("func begin")) if "func begin" in text.get("ReplyPhoneState.swift", "") else ""
    ask = re.findall(r"requestRecordPermission|requestAccess|authorize\(|AVAudio|AVCapture", allsrc)
    touched = [w for w in ("micTap", "speech.tap", "bindDictation", "PhoneSpeech") if w in appear + begin]
    r.case("IP-reply-src.mic-not-at-open", lambda: (not ask and not touched and bool(appear and begin),
                                                    "the opening touches %s, the folder asks %s" % (touched, ask) if (touched or ask) else
                                                    "onAppear and begin never reach the microphone"))
    # unit F3 (the lead's rulings F3.1 to F3.3; s252 round 1 on c143dec80: the reply open with `focused ''`, the door's press changed nothing,
    # one finger's tap brought the keyboard at once): each open asks the body's focus until it holds it, at most ReplyPhoneFocusAsks.limit
    # times, each on a later main turn after a drawn frame; a release (a send, a Cancel) takes the focus only for the open it belongs to; the
    # door of the body asks the focus by the screen's own path (q.focusSerial), as a finger does; three counts served on the reply's record
    scr3, st3 = text.get("ReplyPhoneScreen.swift", ""), text.get("ReplyPhoneState.swift", "")
    ft3, pr3 = text.get("ReplyPhoneFeature.swift", ""), text.get("ReplyPhoneProbe.swift", "")
    ask3 = brace_block(scr3, scr3.find("private func askBody(")) if "private func askBody(" in scr3 else ""
    held3 = (all(x in ask3 for x in ("guard mark == state.openMark, ReplyPhoneFocusAsks.asking, q.isOpen, left > 0 else { return }", "ReplyPhoneFocusAsks.asks += 1",
                                     "if ReplyPhoneFocusAsks.asks > 1 { ReplyPhoneFocusAsks.reasks += 1 }", "focus = .body", "DispatchQueue.main.async { askBody(mark, left - 1) }"))
             and "static let limit = 4" in pr3 and "openMark += 1" in begin
             and ".onChange(of: state.openMark) { _, mark in ReplyPhoneFocusAsks.began(); ReplyPhoneAfterFrame.run { askBody(mark, ReplyPhoneFocusAsks.limit) } }" in scr3
             and not re.search(r"asyncAfter|\bTimer\b|CADisplayLink|Task\.sleep", ask3))
    own3 = ('func letGoOfKeys() { releaseMark = openMark; focusRelease += 1; focusedField = "" }' in st3
            and ".onChange(of: state.focusRelease) { _, _ in guard state.releaseMark == state.openMark else { return }" in scr3
            and ".onChange(of: state.focusRelease) { _, _ in focus = nil }" not in scr3)
    door3 = "q.header.focus = .none; q.ai.focus = .reply; q.focusSerial += 1; return true" in ft3
    served3 = all('row["%s"]' % k in pr3 for k in ("focus_asks", "focus_reasks", "focus_taken_by"))
    r.case("IP-reply-src.focus-held", lambda: (held3 and own3 and door3 and served3,
                                              "the open asks the body's focus until held, bounded, a turn apart %r; a release takes only its own open's focus %r; "
                                              "the body's door asks the focus as a finger %r; focus_asks, focus_reasks, focus_taken_by served %r" % (held3, own3, door3, served3)))
    # UNIT R1 (the lead, 27 Nov; s318 on 4fba73cb4: the session's first two opens of the reply held the body's focus, then lost it to a
    # "leave" with nothing pressed, and no keyboard 5 s later): a focus that leaves an open reply with no release of this open, no finger and
    # no key of the owner since the open is asked again on later turns, bounded by ReplyPhoneFocusAsks.limit per open, counted in focus_reasks;
    # the leave's facts (when held, when left, to what, the turns between, a finger or a key since the open) are served
    left4 = brace_block(scr3, scr3.find("private func left(to: String)")) if "private func left(to: String)" in scr3 else ""
    asked4 = ('guard to.isEmpty, !a.leftTouched, !a.leftKeyed, state.releaseMark != state.openMark, q.isOpen, a.leaveReasks < 1 else { return }' in left4 and "DispatchQueue.main.async { askBody(mark, ReplyPhoneFocusAsks.limit) }" in left4
              and "a.leaveReasks += 1; a.reasks += 1; a.asking = true" in left4 and 'case nil: if old == .body, ReplyPhoneFocusAsks.takenBy != "release" { ReplyPhoneFocusAsks.takenBy = "leave"; ReplyPhoneFocusAsks.asking = false; left(to: "") }' in scr3
              and not re.search(r"asyncAfter|\bTimer\b|CADisplayLink|Task\.sleep", left4))
    facts4 = all('"%s"' % k in pr3 for k in ("focus_held_ms", "focus_left_ms", "focus_left_turns", "focus_left_to", "focus_left_touched",
                                              "focus_left_keyed", "focus_leave_reasks", "focus_left_kb", "focus_left_active"))
    # ROUND 1 (R1r1.1, R1r1.2; s324 on a5536493e: the open's time unwritten, the figures from distantPast; one re-ask was all the device
    # needed): the open's facts written where the open BEGINS (after state.begin and openIfTop, once per open mark), -1 with no open time; ONE
    # re-ask per open (the bound in the guard above)
    opened4 = brace_block(pr3, pr3.find("static func opened(_ mark: Int)")) if "static func opened(_ mark: Int)" in pr3 else ""
    begins4 = ("state.begin(argument, m); ReplyPhoneFocusAsks.opened(state.openMark)" in scr3 and "state.openIfTop(m); ReplyPhoneFocusAsks.opened(state.openMark)" in scr3
               and "guard mark != markedOpen else { return }" in opened4 and "openedAt = Date()" in opened4 and "openedAt = Date()" not in pr3.replace(opened4, "")
               and "markedOpen < 0 ? -1 :" in pr3)
    facts4 = facts4 and begins4
    r.case("IP-reply-src.focus-asked-again", lambda: (asked4 and facts4,
                                                     "a leave with no word of the owner asks the body's focus again, bounded %r; the leave's facts served %r" % (asked4, facts4)))
    # every control has its act and every act its control (owner, 8 Nov: a control with no outcome is a finding; `click` runs the act, never the drawn control)
    feature_all = text.get("ReplyPhoneFeature.swift", "")
    feature = feature_all[feature_all.find("func clickTargets"):] if "func clickTargets" in feature_all else ""
    acts = set(re.findall(r"ReplyPhoneIds\.(\w+)\s*:\s*\{", feature)) | set(re.findall(r"t\[ReplyPhoneIds\.(\w+)", feature))
    drawn = set()
    for n, t in text.items():
        if n not in ("ReplyPhoneFeature.swift", "ReplyPhoneProbe.swift", "ReplyPhoneKeys.swift", "ReplyPhoneIds.swift"):
            drawn |= set(re.findall(r"(?:whooshAx\(|\bax: |\bid: )ReplyPhoneIds\.(\w+)", t))
    controls = {d for d in drawn if d not in ROWS_ONLY and d not in FEATURE_FUNCS}
    no_control = sorted(a for a in acts if a not in drawn and a not in ("routerBack", "testHoldUndo", "byVoice", "testScroll"))
    no_act = sorted(controls - acts - {"cancel", "send", "write", "mic"})
    r.case("IP-reply-src.act-has-control", lambda: (not no_control, "acts with no drawn control: %s" % no_control if no_control else "%d acts, each drawn" % len(acts)))
    r.case("IP-reply-src.control-has-act", lambda: (not no_act, "controls with no act: %s" % no_act if no_act else "%d controls, each answered" % len(controls)))
    # the four keys carry the frame's slot ids (docs/IPHONE-CONTRACT.md section 3): the screen and the frame draw one control per id
    ids = text.get("ReplyPhoneIds.swift", "")
    want = {"cancel": S + ".key.way-out", "send": S + ".key.act", "write": S + ".key.tools.0", "attach": S + ".key.tools.1", "mic": S + ".key.tools.2"}
    got = {k: (re.search(r'static let %s = "([^"]+)"' % k, ids) or [None, None])[1] for k in want}
    keys = text.get("ReplyPhoneKeys.swift", "")
    tools = [l for l in keys.splitlines() if "id(.tools," in l]
    one_cap = len(tools) == 3 and all("cap: cap" in l for l in tools) and "closedDuo || halfFold ? nil : Self.toolsCap" in keys and "tone: .accent" in tools[0] and \
        [re.search(r'symbol: ("?[\w.]+"?)', l).group(1) for l in tools] == ["PhoneSigns.spark", '"paperclip"', '"mic"']
    slots = all(s in keys for s in ("id(.wayOut, nil)", "id(.act, nil)", "id(.tools, 0)", "id(.tools, 1)", "id(.tools, 2)"))
    r.case("IP-reply-src.key-ids", lambda: (got == want and slots, "ids %s; slots in the key set: %s" % (got, slots)))
    foot_ok = "closedDuo ? .footTool : .tools" in keys and "PhoneArrangementRule.stack" in keys and all("slot: tool," in l for l in tools)
    r.case("IP-reply-src.tools-in-foot-row", lambda: (foot_ok, "on the closed Duo (one stack, the column on the edge) the three tools take the frame's foot-row slot, ids unchanged; the opened Duo keeps the column's cap" if foot_ok else
                                                      "the tools do not take PhoneKeySlot.footTool on the closed Duo (drawings D3 and D4: the column holds only Cancel and Send)"))
    r.case("IP-reply-src.tools-one-cap", lambda: (one_cap, "the sparkle (accent), paper clip and microphone share one cap in the column, in the drawing's order" if one_cap else
                                                   "the three tools do not share one cap in the drawing's order (drawing C3, d.mjs:21-29)"))
    dev = [n for n, t in text.items() if re.search(r"UIScreen|UIDevice|userInterfaceIdiom|\b(?:402|874|466|678|951|669)\b", t)]
    r.case("IP-reply-src.no-device-size", lambda: (not dev, "a device read or a Duo size typed in: %s" % dev if dev else "none: the layout comes from the space the app is given"))
    # every word is a catalogue key (or one the outside-owns patch adds)
    own = tree_catalogue(tree) or catalogue()       # the tree's own catalogue (a tree where the patch is applied carries its keys itself)
    cat = dict(catalogue())
    cat.update(own)
    added = set(re.findall(r'^\+    "(.+)": \{$', patch_text(patch), re.M))
    used = sorted(set(re.findall(r'Words\.text\("([^"]+)"', allsrc)))
    missing = [k for k in used if k not in cat and k not in added]
    r.case("IP-reply-src.words", lambda: (not missing, "keys in neither the catalogue nor the patch: %s" % missing if missing else "%d keys, %d of them added by the patch" % (len(used), len([k for k in used if k in added]))))
    reg = text.get("ReplyPhoneRegistration.swift", "")
    line = next((l for l in reg.splitlines() if "addScreen(surface:" in l), "")
    r.case("IP-reply-src.registration", lambda: ('surface: "iphone-reply"' in line and re.search(r"door: \[[^\]]*iphone-thread\.reply[^\]]*\]", line) is not None
                                                 and reg.count("PhoneFrameKeys.add(") == 1, "addScreen line: %s" % line.strip()[:140]))
    long = {n: t.count("\n") + 1 for n, t in text.items() if t.count("\n") + 1 > 200}
    r.case("IP-reply-src.file-size", lambda: (not long, "over 200 lines: %s" % long if long else "%d files, the longest %d lines" % (len(text), max(t.count("\n") + 1 for t in text.values()))))
    # The effects the part needs in the tree (read where they are, not whether a patch applies): the registry line, the door from the open mail, the two mounts.
    reg_file = os.path.join(tree, "Sources", "App", "FeatureRegistry.swift")
    tdir = os.path.join(tree, "Sources", "Features", "ThreadPhone")
    thread = "\n".join(read(os.path.join(tdir, n)) for n in sorted(os.listdir(tdir)) if n.endswith(".swift")) if os.path.isdir(tdir) else ""
    registry = read(reg_file) if os.path.exists(reg_file) else ""
    r.case("IP-reply-src.registry", lambda: ("ReplyPhoneFeature.self" in registry, "FeatureRegistry.all %s ReplyPhoneFeature" % ("lists" if "ReplyPhoneFeature.self" in registry else "does not list")))
    r.case("IP-reply-src.door", lambda: ('openPart("iphone-reply"' in thread, "Sources/Features/ThreadPhone %s a call that opens iphone-reply" % ("holds" if 'openPart("iphone-reply"' in thread else "holds no")))
    r.case("IP-reply-src.mounts", lambda: ("ReplyPhoneCards(" in thread and "ReplyPhoneCapsule" not in thread,
                                           "ThreadPhone mounts: cards %s, an own capsule of the reply %s (the frame draws the one capsule)" % ("ReplyPhoneCards(" in thread, "ReplyPhoneCapsule" in thread)))
    def patch_case():
        # What the outside-owns patch adds is judged where it lands: the registry line and the five catalogue keys.
        keys_missing = [k for k in PATCH_KEYS if k not in own]
        listed = "ReplyPhoneFeature.self" in registry
        return listed and not keys_missing, "effects of the outside-owns patch in the tree: registry lists ReplyPhoneFeature %s, catalogue keys missing %s" % (listed, keys_missing)
    r.case("IP-reply-src.patch", patch_case)

    # The look of frame 33 (docs/design/boards/iphone-screens-s1/g2.mjs:39, kit.css `.crow`, `.qfold`, `.cto`): no glass at the top, a plain tool line, a card for the
    # quoted mail, a small chip, and no paperclip or camera (a reply adds no file).
    def segment(name, start, stop="\nstruct "):
        t = text.get(name, "")
        i = t.find(start)
        if i < 0:
            return ""
        j = t.find(stop, i + len(start))
        return t[i:j if j > 0 else len(t)]
    faults = []
    if "whooshGlass" in segment("ReplyPhoneTools.swift", "struct ReplyPhoneTop"):
        faults.append("Cancel is on glass")
    screen_src = text.get("ReplyPhoneScreen.swift", "")
    col = screen_src[screen_src.find("if inColumn {"):screen_src.find("} else {", screen_src.find("if inColumn {"))]
    if "if inColumn {" not in screen_src or "ReplyPhoneTop(" in col or "PhoneTopLine(" in col:
        faults.append("a pane of the Duo draws a top line with a back link (O2 draws none: the title takes the pane's top)")
    if "PhoneTopLine(" not in segment("ReplyPhoneTools.swift", "struct ReplyPhoneTop") or "PhoneTopLine(" not in text.get("ReplyPhoneDictation.swift", ""):
        faults.append("the top row is the screen's own, not the frame's PhoneTopLine (left Cancel, note)")
    if "whooshGlass" in segment("ReplyPhoneTools.swift", "struct ReplyPhoneToolsRow"):
        faults.append("the tool line is glass")
    quote = segment("ReplyPhoneEditor.swift", "struct ReplyPhoneQuoted")
    if "ReplyPhoneIds.aiDiscard" not in segment("ReplyPhoneTools.swift", "struct ReplyPhoneToolsRow"):
        faults.append("Discard draft is not on the tool line (frame 35)")
    cards_src = text.get("ReplyPhoneCards.swift", "") + text.get("ReplyPhoneOutgoingCard.swift", "")
    if "WhooshGlass.Lift.shadow.color" not in cards_src or "cornerRadius: WhooshSpacing.s20" not in cards_src:
        faults.append("the sent card is not the board's lift card (radius 20 with the Lift shadow tokens)")
    if cards_src.count(".textCase(.uppercase)") < 3:
        faults.append("the draft card and the Not sent card captions are not the board's uppercase caption")
    us = text.get("ReplyPhoneUndoSource.swift", "")
    # a Release iPhone build must compile no line that holds a test name (the build script refuses it): every line holding WHOOSH_SOCKET_DIR stands inside #if os(macOS) || DEBUG
    bare = []
    for n, s in text.items():
        depth = 0
        for ln in s.split("\n"):
            t = ln.strip()
            if t.startswith("#if os(macOS) || DEBUG"):
                depth += 1
            elif t.startswith("#endif") and depth:
                depth -= 1
            elif t.startswith("#else") and depth:
                depth -= 1000
            if "WHOOSH_SOCKET_DIR" in ln and not t.startswith("//") and depth < 1:
                bare.append(n)
            if depth < 0 and t.startswith("#endif"):
                depth = 0
    if bare:
        faults.append("a line of the part holds WHOOSH_SOCKET_DIR outside #if os(macOS) || DEBUG (%s): the Release iPhone build is refused" % ", ".join(sorted(set(bare))))
    if "ReplyPhoneCapsule" in "".join(text.values()) or "ReplyPhoneCapsule.swift" in text:
        faults.append("the reply draws a capsule of its own: the undo of a send is the frame's one capsule (register a PhoneUndoSource, draw nothing)")
    if "PhoneUndoSource" not in us or "onGeometryChange" in us or ".offset" in us or "lift" in us:
        faults.append("the reply's undo is not a bare PhoneUndoSource (no geometry, no offset, no lift: the layout loop of 20 Nov hung the app)")
    span_reads = [n for n, s in text.items() if re.search(r"cardSpan(?!\[[^\]]*\]\s*=[^=])", s) and n not in ("ReplyPhoneProbe.swift", "ReplyPhoneState.swift")]
    if span_reads or not re.search(r"cardSpan\[", text.get("ReplyPhoneProbe.swift", "")):
        faults.append("the card's measured top and bottom (cardSpan) are read by a view (%s) or not served by the probe: the measure is write-only toward the probe, nothing is placed from it" % span_reads)
    if "sentence:" not in us or "ReplyPhoneWords.sendingTo(" not in us:
        faults.append("the reply's undo note does not carry the catalogue's whole sentence 'Sending to %@' (PhoneUndoNote.sentence)")
    if re.search(r"\bpublic\b", re.sub(r"///.*", "", us)):
        faults.append("a public member in the PhoneUndoSource extension: the frame's PhoneUndoNote and PhoneUndoSource are internal (compile error)")
    if "PhoneRegistry.setUndoSource(ReplyPhoneState.shared)" not in text.get("ReplyPhoneRegistration.swift", ""):
        faults.append("the reply's state is not registered as an undo source (the send in its window would show no capsule)")
    dic = text.get("ReplyPhoneDictation.swift", "")
    if "if showsKeys {\n                top" not in dic or "PhoneMetrics.duoFieldHeight + PhoneMetrics.duoFootDrop" not in dic or ".overlay(alignment: .bottom) {\n            stop.padding" not in dic or "dictating ? [] : [" not in text.get("ReplyPhoneKeys.swift", ""):
        faults.append("the dictation on the closed Duo: no top line (no back key), the stop key above the frame's foot bar, no tools in the bar while listening (device run of 21 Nov)")
    hdr, tls, crd = text.get("ReplyPhoneHeader.swift", ""), text.get("ReplyPhoneTools.swift", ""), text.get("ReplyPhoneOutgoingCard.swift", "")
    if hdr.count("PhoneType.replyChip") != 2 or "PhoneType.replyFold" not in text.get("ReplyPhoneEditor.swift", ""):
        faults.append("the recipient chip and the folded mail are not the board's 14 pt (`.cto`, `.qfold`): 15 was built")
    if tls.count("PhoneType.callout.size") < 3 or "WhooshPalette.secondaryLabel)\n" in tls.split("struct ReplyPhoneToolsRow")[-1].split("Spacer(minLength: 0)")[0] and "systemName: \"mic\"" in tls and re.search(r'systemName: "(paperclip|camera|mic)"[^\n]*secondaryLabel', tls):
        faults.append("the tool signs are not the drawn 19 pt in ink (title3 in the grey was built: 24 pt)")
    if "padding(.top, WhooshSpacing.s4)" in text.get("ReplyPhoneDictation.swift", "").split("var top:")[0] or "moreFields).phoneText(PhoneType.subhead)" in text.get("ReplyPhoneDictation.swift", ""):
        faults.append("the dictation's header is not the reply at rest's: the title 3 pt low, the To row's small words 15 against 13 (the header jumps when listening starts)")
    if crd.count("Circle().fill(WhooshPalette.warning)") != 1 or "retryCaption(nextMs: $0, now: now) } ?? ReplyPhoneWords.notSent" not in crd:
        faults.append("a card that waits to try again has not the not-sent card's head (one head: the orange dot, small capitals)")
    if "Words.text(\"This iPhone's speech · %@\", speechLanguage)" not in text.get("ReplyPhoneWords.swift", "") or "ReplyPhoneWords.speechLine" not in text.get("ReplyPhoneDictation.swift", ""):
        faults.append("the line under the waves (drawing 36) is not the catalogue's sentence with the language named, drawn by the dictation")
    scr_a = text.get("ReplyPhoneScreen.swift", "")
    ap = scr_a.split(".onAppear {")[1].split(".onDisappear")[0] if ".onAppear {" in scr_a else ""
    ap_turn = ap.replace("ReplyPhoneAfterFrame.run { focus = .body; ReplyPhoneMarks.mark(\"focus\") }", "")
    if "ReplyPhoneAfterFrame.run { focus = .body" not in ap or "focus = .body" in ap_turn:
        faults.append("the reply's focus is asked inside onAppear's own turn: the first keyboard of a session loads on the main thread for 0.35 to 0.5 s and holds the first frame; it is asked after the first drawn frame (ReplyPhoneAfterFrame)")
    af = text.get("ReplyPhoneAfterFrame.swift", "")
    if "if ticks == 1 { ReplyPhoneMarks.mark(\"first_frame\") }" not in af or "if ticks >= 2 { finish() }" not in af or "fallbackSeconds" not in af:
        faults.append("the after-frame helper does not guarantee one drawn frame before the work (first display tick marks first_frame, the second runs the work, a fallback timer never loses it)")
    dis = text.get("ReplyPhoneState.swift", "").split("func dismissed()")[-1].split("func toggleDetails")[0]
    if "speech.reset()" not in dis or "unbindDictation()" not in dis:
        faults.append("dismissed() does not stop the dictation: a reply dropped while listening (the back swipe, the router) would leave the recorder going")
    ed = text.get("ReplyPhoneEditor.swift", "")
    if ".phoneReplyBodyWords()" not in ed.split("q.context.placeholder")[-1].split("allowsHitTesting")[0]:
        faults.append("the body's placeholder does not carry the frame's `.phoneReplyBodyWords()`: the field's words would ride with the card's edge and fade instead of landing on the first line")
    dic2 = text.get("ReplyPhoneDictation.swift", "")
    if "caption.padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s6)" not in dic2 or "frame(height: WhooshSpacing.s32 + WhooshSpacing.s2)" not in dic2:
        faults.append("the dictation's caption is not on the wave's left edge (22) and 34 under its top (drawing 36)")
    if "if !again { PhoneDrawnSign" not in text.get("ReplyPhoneTools.swift", ""):
        faults.append("a sign stands before \"Write again\" over an AI draft (frame 35 draws the word alone)")
    if "retryCaption(nextMs: next, now: now) == nil" not in text.get("ReplyPhoneOutgoingCard.swift", ""):
        faults.append("the retry time is said twice on a card: the head's countdown and the line \"Whoosh tries again at\" (one sentence, the head carries the time)")
    ph_ed = text.get("ReplyPhoneEditor.swift", "").split("q.context.placeholder")[-1].split("allowsHitTesting")[0]
    if not (0 <= ph_ed.find(".phoneReplyBodyWords()") < ph_ed.find(".padding(.horizontal")):
        faults.append("the words' hook stands after the placeholder's paddings: the frame would read a first line 14 above the text and at x 0 (the hook goes on the text itself)")
    dis2 = text.get("ReplyPhoneState.swift", "").split("func dismissed()")[-1].split("func toggleDetails")[0]
    if re.search(r"^\s*(thread = nil|quotedOpen = false)", dis2, re.M):
        faults.append("dismissed() clears the quoted mail's card (`thread`, `quotedOpen`) the moment the stack takes the page: the card vanishes before the page's own fade")
    set_calls = [c for s_ in text.values() for c in re.findall(r"setHead\([^)]*\)", s_)]
    if not set_calls or any("instance:" not in c for c in set_calls):
        faults.append("a setHead( call of the reply's head does not pass `instance:` (the frame serves the head per drawing)")
    if "setKeyFrame(ReplyPhoneIds.send" not in text.get("ReplyPhoneTools.swift", ""):
        faults.append("the phone's own Send does not report its box to the frame (setKeyFrame): the send wave would have no origin")
    if "accountRow + WhooshSpacing.s32 + WhooshSpacing.s12, maxHeight" not in text.get("ReplyPhoneEditor.swift", ""):
        faults.append("the words' empty area is not the drawn 100 (the quoted mail's line stood 12 low, 106 under the first line against 94)")
    if "roundButton + WhooshSpacing.s2 - WhooshMetrics.separator" not in text.get("ReplyPhoneHeader.swift", ""):
        faults.append("the header's rows are 47 apart (the drawn 46 includes the line): Subject and the words stand 3 low")
    if ".padding(.trailing, WhooshSpacing.s6)   // 8 + 6" not in text.get("ReplyPhoneTools.swift", ""):
        faults.append("\"Write again\" stands 8 after \"Discard draft\" (drawn 14)")
    if ".padding(.top, WhooshSpacing.s8)" not in text.get("ReplyPhoneDictation.swift", "").split("caption.padding")[-1].split("\n")[0] or "showsKeys || ReplyPhoneKeys.halfFold ? WhooshSpacing.s10 :" not in text.get("ReplyPhoneDictation.swift", ""):
        faults.append("the dictation's caption stands 26 under the wave's centre (drawn 34) or the stop key's centre is 10 low (drawn 820 on 874)")
    if ".padding(.bottom, WhooshSpacing.s4 - WhooshMetrics.separator)" not in text.get("ReplyPhoneScreen.swift", ""):
        faults.append("the tools line stands 30 above the keyboard (the new message's and the drawings' are 25)")
    if ".background(PhoneGround.list.ignoresSafeArea(edges: .bottom))" not in text.get("ReplyPhoneScreen.swift", "").split("safeAreaInset(edge: .bottom")[-1]:
        faults.append("the tools line's inset block does not stand on the page's own ground down to the screen's edge (a grey strip shows under it)")
    cards_t = text.get("ReplyPhoneCards.swift", "")
    if ".padding(.horizontal, -WhooshSpacing.s4)" not in cards_t or "WhooshSpacing.s2)   // a point or two of room" in cards_t:
        faults.append("the acts' words are not on the card's text edges: the keys' side room (4 each) must hang outside the words (negative padding), with no forced room on the line (drawings 37 to 39: the first word starts and the last ends 13 from the card's sides)")
    send_fn = text.get("ReplyPhoneState.swift", "").split("func send(_ m: AppModel)")[-1].split("/// `fixture reset`")[0]
    if not (0 <= send_fn.find("PhoneFrameState.shared.pressed(ReplyPhoneIds.send)") < send_fn.find("q.send(m)")):
        faults.append("a send does not tell the frame the moment Send is pressed (`pressed(ReplyPhoneIds.send)` before the send's first state change): the send wave would start where the key moved to")
    if "static let replyBody = TextStyleToken(size: 17, lineHeight: 23," not in text.get("ReplyPhoneType.swift", "") or "PhoneType.body)" in text.get("ReplyPhoneEditor.swift", "").split("TextEditor")[1].split("accessibilityLabel")[0] or text.get("ReplyPhoneEditor.swift", "").count("phoneText(PhoneType.replyBody)") < 2:
        faults.append("the words' lines are 22 apart (the scale's body): the drawing's are 23 (R13)")
    if ".padding(.top, WhooshSpacing.s2).padding(.bottom, WhooshSpacing.s10)" not in text.get("ReplyPhoneScreen.swift", "") + text.get("ReplyPhoneDictation.swift", "") + "\n".join(text.values()) or "\n".join(text.values()).count(".padding(.top, WhooshSpacing.s2).padding(.bottom, WhooshSpacing.s10)") < 2:
        faults.append("the short head's title and To line stand 2 and 2 high of the drawing (R14): title padding top 2, bottom 10, on the page and on the dictation")
    if "[10, 18, 28, 16, 30, 22, 12, 26, 32, 18, 10, 24, 30, 14, 20, 28, 12, 8]" not in text.get("ReplyPhoneDictation.swift", "").split("private static let drawn")[-1].split("\\n")[0] or "let base = drawn[i]" not in text.get("ReplyPhoneDictation.swift", ""):
        faults.append("the dictation's wave does not take the drawn bars' heights from the board (g2.mjs frame 36: 18 bars, the tallest 32): it was 26 then 28 tall against the drawn 30 (R15)")
    st_t = text.get("ReplyPhoneState.swift", "")
    if 'focusRelease += 1; focusedField = ""' not in st_t or 'focusedField = ""      // the screen is gone with every way out' not in st_t:
        faults.append("the row says the field holds the focus after the reply is gone: `focusedField` must be cleared by every way out (letGoOfKeys, dismissed)")
    if "if ReplyPhoneState.testCopy {\n            t[ReplyPhoneIds.testHoldUndo]" not in text.get("ReplyPhoneFeature.swift", "") or "if let held = heldNote { return held }" not in text.get("ReplyPhoneUndoSource.swift", ""):
        faults.append("the hold door (`iphone-reply.test-hold-undo`) is not under the test-copy guard, or the undo source does not read the hold")
    phh = text.get("ReplyPhonePaneHead.swift", "")
    if "ReplyPhoneState.shared.titleInHead = tops.title - tops.block" not in phh or "ReplyPhoneState.shared.titleY - ReplyPhoneState.shared.headY" in phh:
        faults.append("title_in_head is the difference of two tops written by different heads (the page and the dictation stand together while one replaces the other): it must come from ONE head's own tops")
    if "pillMaxX[ax] = $0 }   // the WORD's end" not in text.get("ReplyPhoneCards.swift", ""):
        faults.append("an act's end is measured on the key's box, not on its word: the word's end is what stands on the card's text edge")
    scr2 = text.get("ReplyPhoneScreen.swift", "")
    col_blk = scr2.split("if inColumn {")[1].split("} else {")[0] if "if inColumn {" in scr2 else ""
    if "q.header.open" in col_blk:
        faults.append("the closed Duo's head is drawn only while the header is closed: with it open \"Draft kept\" and the title are gone (device picture)")
    dwave = text.get("ReplyPhoneDictation.swift", "")
    if "return ScrollView { VStack(spacing: 0) {" not in dwave or ".scrollBounceBehavior(.basedOnSize)" not in dwave:
        faults.append("the dictation's rows are a plain stack: taller than the space (the closed Duo) its frame CENTRES them, and the whole page, the title with it, stands half the overflow higher while it listens (10.3 pt on the device)")
    if "frame(height: WhooshSpacing.s32 + WhooshSpacing.s2)" not in dwave or "0.55 + 0.45 * abs(sin(" not in dwave or "floor" in dwave.split("private static func height")[-1]:
        faults.append("the dictation wave's row is not the board's 34 (`.wave`), or its bars do not move by 55 to 100 % of their drawn heights (the motion stays; a still picture catches one instant)")
    ocard = text.get("ReplyPhoneOutgoingCard.swift", "")
    if ocard.count("switch ReplyPhoneState.shown(card) {") != 2 or "if case .sent = ReplyPhoneState.shown(card) { return false }" not in ocard or "static func shown(" not in text.get("ReplyPhoneUndoSource.swift", "") or "@ObservationIgnored var captionBottom" not in text.get("ReplyPhoneState.swift", ""):
        faults.append("the held picture is not a whole state: the card must follow the held send (ReplyPhoneState.shown) so it never reads Sent under a capsule that reads Undo; captionBottom must be unobserved")
    if "let held = state.heldNote != nil" not in ocard or "held ? 0.6 :" not in ocard or "held ? ThreadCardCopy.sendingIn(6)" not in ocard or "state.heldNote != nil || !countdown(until)" not in ocard:
        faults.append("the sent card's count does not stand still under the test hold (the picture list's `reply-sent` never stands still: the count goes down): the held card shows 6 of 10 and keeps its Undo")
    if 's.q.ai.draft != nil ? "Write again" : "Write a draft"' not in text.get("ReplyPhoneKeys.swift", ""):
        faults.append("the first tool's word is fixed on the closed Duo: after the draft is written it must read \"Write again\" (the press shows its sign in what the frame draws)")
    kk = text.get("ReplyPhoneKeys.swift", "")
    if 'static let halfFoldId = "half-fold"' not in kk or "static var inColumn: Bool { columnDrawn || halfFold }" not in kk:
        faults.append("the key set does not answer in the half fold (arrangement `half-fold`): the desk row of drawing M6 would be empty, and the screen would draw its own copy of the keys")
    sp = text.get("ReplyPhoneSpeech.swift", "")
    if "func openByVoice(" not in sp or "micTap()" not in sp.split("func startVoiceIfAsked")[-1] or "defer { startVoiceIfAsked() }" not in text.get("ReplyPhoneState.swift", ""):
        faults.append("a reply opened by voice does not start its dictation once the reply is up (openByVoice, then startVoiceIfAsked from begin)")
    st_s = text.get("ReplyPhoneState.swift", "")
    if "guard micTaps > 0 else { return false }" not in st_s or "if micTaps > 0 { speech.reset() }" not in st_s:
        faults.append("the first frame asks the speech part (`dictating`, `dismissed`) before any microphone tap: that builds the dictation session and the audio engine at the first frame (540 ms cold)")
    hd_s = text.get("ReplyPhoneHeader.swift", "")
    if "if header.to.isEmpty, let first = firstTo { ReplyPhoneChip(name: first, cross: false) }" not in hd_s or "argument.isEmpty || argument == id" not in hd_s or "knownRow(id)?.senderName" not in hd_s:
        faults.append("the first frame's To chip is not drawn from the rows the app already holds (knownRow, memory only), or it is drawn for another mail than the reply opens on, or with a cross that cannot be pressed: never a wrong name, no dead control")
    ed_t, tl_t = text.get("ReplyPhoneEditor.swift", ""), text.get("ReplyPhoneTools.swift", "")
    if "PhoneCover.setTarget(.words, $0, style: PhoneType.replyBody, ink: WhooshPalette.tertiaryLabel)" not in ed_t or "PhoneCover.setTarget(.spark, $0)" not in tl_t or "PhoneCover.setTarget(.mic, $0)" not in tl_t \
            or ".opacity(PhoneCover.wordsArrived ? 1 : 0)" not in ed_t or "PhoneCover.setTarget(.words, nil)" not in ed_t:
        faults.append("the three targets (.words from the placeholder, .spark and .mic from the tools row's glyphs) are not each reported from their own view with a nil when it goes, or the placeholder does not read PhoneCover.wordsArrived (the field's words move to the placeholder, one phrase, never two)")
    pf = text.get("ReplyPhonePerf.swift", "")
    scr_m = text.get("ReplyPhoneScreen.swift", "")
    if "guard ReplyPhoneState.testCopy, ms[name] == nil" not in pf or not all('ReplyPhoneMarks.mark("%s")' % n in scr_m for n in ("init", "body", "appear", "focus", "begun")):
        faults.append("the first-build marks are not test-copy only, or the screen does not mark init, body, appear, focus and begun")
    if "_ = speech.revision\n        guard micTaps > 0" not in text.get("ReplyPhoneState.swift", ""):
        faults.append("`dictating` does not read speech.revision: the dictation controller is not observable, so the frame's key set (Done and no tools while listening) is never asked again when the session starts or ends")
    if "let tools: [PhoneKey] = dictating ? [] : [" not in text.get("ReplyPhoneKeys.swift", ""):
        faults.append("the key set registers the tools while the reply listens: drawing 36 shows Cancel, Listening and Done and no tool, in every layout the frame draws the keys in")
    if "ReplyPhoneKeys.halfFold ? WhooshSpacing.s32 + WhooshSpacing.s20 : PhoneMetrics.accountRow * 3" not in text.get("ReplyPhoneDictation.swift", "") or "showsKeys || ReplyPhoneKeys.halfFold ? WhooshSpacing.s10" not in text.get("ReplyPhoneDictation.swift", ""):
        faults.append("the dictation page in the half fold keeps the phone's tall transcript box and the Duo's bar room: rows taller than the 455 pt above the fold cut the caption through its letters")
    ft, sc2 = text.get("ReplyPhoneFoot.swift", ""), text.get("ReplyPhoneScreen.swift", "")
    if "y < viewH, y + size.height > viewH { y = viewH }" not in ft or "ReplyPhoneContentLayout(viewH: geo.size.height)" not in sc2:
        faults.append("the page rows are not laid out by ReplyPhoneContentLayout with the scroll's visible height: the last row straddles the foot as a sliver, or is decided after a measured frame (a flash on the first frame)")
    ph = text.get("ReplyPhonePaneHead.swift", "")
    if "PhoneHead.of(frame, pane: pane)" not in ph or "setHead(" not in ph or "ReplyPhonePaneHead" not in text.get("ReplyPhoneScreen.swift", "") or "ReplyPhonePaneHead" not in dic:
        faults.append("the reply's head in the closed Duo's column does not follow the frame's one head rule (PhoneHead.of) and report its block to the frame (setHead): the board's .dhead, 22 / 30")
    scr = text.get("ReplyPhoneScreen.swift", "")
    if "ReplyPhoneKeys.inColumn" not in scr or "columnEdge" in scr or "columnPlace" in scr:
        faults.append("the screen decides 'in the column' by its own test: it must read ReplyPhoneKeys.inColumn (one condition, so each key id is drawn once)")
    if "mountedScreens.insert(token)" not in text.get("ReplyPhoneScreen.swift", "") or "mountedScreens.remove(token)" not in text.get("ReplyPhoneScreen.swift", "") \
            or re.search(r"\bappeared = (true|false)", "".join(text.values())) or "toolRows.insert(token)" not in text.get("ReplyPhoneTools.swift", ""):
        faults.append("whether the screen and its tool row are on screen is a flag set by onAppear and cleared by onDisappear or by a route drop: a screen the stack keeps never runs onAppear again, so the settled rows and the tool-row count read 'not drawn' while it is (use the set of identities)")
    if "PhoneFrameState.shared.origin.x" not in text.get("ReplyPhoneProbe.swift", ""):
        faults.append("the settled rows read the screen's left edge against 0: on the closed Duo the app box does not start at 0, so they are never served (read it against the frame's origin)")
    if text.get("ReplyPhoneScreen.swift", "").count("PhonePanes.shared.noteAct(pane)") < 2:
        faults.append("a send made from the reply's own buttons does not name its half (PhonePanes.noteAct): on the opened Duo the capsule would show in the wrong half")
    if "watchRoute()" not in text.get("ReplyPhoneRegistration.swift", "") or "func watchRoute" not in text.get("ReplyPhoneState.swift", ""):
        faults.append("the reply opens only when its screen is drawn: it must open when its route becomes the top of the stack (a held-back stack lost the first words)")
    if ".textCase(.uppercase)" not in cards_src:
        faults.append("the sent card's caption is not the board's uppercase caption")
    if "trackFill" not in quote:
        faults.append("the quoted mail is not a card on the quiet fill")
    elif "WhooshRadius.hint" not in quote:
        faults.append("the quoted card is not the 12 pt rounded rectangle (brand.css `.qfold`, WhooshRadius.hint)")
    if "segmentHeight" in segment("ReplyPhoneHeader.swift", "private func chip"):
        faults.append("the To chip has the large fixed height")
    if "live: speech.mic != .downloading" not in text.get("ReplyPhoneDictation.swift", ""):
        faults.append("the Listening note is not live (red) while it listens")
    if re.search(r"(systemName: |symbol: )\"sparkles?\"", allsrc):
        faults.append("a system star is drawn: the drawing's sign is the board's outlined four-point star, `PhoneSigns.spark` drawn by the frame (k.mjs:11)")
    if "PhoneDrawnSign(name: PhoneSigns.spark" not in text.get("ReplyPhoneTools.swift", "") or "PhoneDrawnSign(name: PhoneSigns.spark" not in text.get("ReplyPhoneEditor.swift", ""):
        faults.append("the tool line or the AI draft line does not draw the frame's star (PhoneDrawnSign)")
    if re.search(r"Path\(|addCurve", allsrc):
        faults.append("a path is drawn in the reply's folder: the star's path lives once in the frame (check FL54)")
    dict_src = text.get("ReplyPhoneDictation.swift", "")
    if "ReplyPhoneChip(" not in dict_src or "moreFields" not in dict_src:
        faults.append("the dictation To line is not the chip with Cc, From (drawing 36)")
    if re.search(r"Spacer\(minLength: 0\)\s*wave", dict_src):
        faults.append("the wave sits at the foot, not under the mail (drawing 36)")
    if "Circle().fill(WhooshSystemHue.danger)" not in dict_src:
        faults.append("the stop key is not the danger hue (drawing --red)")
    if "paperclip" not in segment("ReplyPhoneTools.swift", "struct ReplyPhoneToolsRow") or "paperclip" not in text.get("ReplyPhoneKeys.swift", ""):
        faults.append("the paperclip is not on the tool line and in the key set (frame 33 and drawing C3)")
    attach_src = text.get("ReplyPhoneActs.swift", "").split("func attach(")[-1].split("func takePhoto")[0]
    if "q.popOut(m)" not in attach_src or "ComposerPhoneAdd.shared.toggle()" not in attach_src:
        faults.append("the paperclip is not the Mac's pop-out route followed by the composer's own attach door")
    cam_files = [n for n, s_ in text.items() if re.search(r"systemName:\s*\"(camera|photo)", s_)]
    if cam_files != ["ReplyPhoneTools.swift"] or "ReplyPhoneIds.camera" not in text.get("ReplyPhoneTools.swift", "") or "camera" in text.get("ReplyPhoneKeys.swift", ""):
        faults.append("the camera is not on the phone's tool line alone (drawing 33 has it between the paper clip and the microphone; the closed Duo's C3 and D3 hold three tools, so no frame key): found in %s" % cam_files)
    photo_src = text.get("ReplyPhoneActs.swift", "").split("func takePhoto(")[-1].split("// MARK")[0]
    if "ComposerPhoneAdd.shared.show(.camera)" not in photo_src or "q.popOut(m)" not in photo_src:
        faults.append("the camera is not the paper clip's pop-out route ending on the composer's camera door (ComposerPhoneAdd.show(.camera))")
    r.case("IP-reply-src.drawn-look", lambda: (not faults, "differs from frame 33: %s" % faults if faults else "no glass at the top or on the tool line, the quoted mail is a card, a small chip, the paperclip pops out to the composer, no camera"))


# ---------------------------------------------------------------- the driven cases
def fresh(r):
    """`fixture reset`, then the open mail: the reply's door (the inbox's first row, SAMPLE msg-01)."""
    r.ctl.send("fixture", "reset")
    if r.wait_for(r.surface, "iphone-inbox") != "iphone-inbox":
        return False
    r.ctl.click("iphone-inbox.list.row.0")
    return r.wait_for(r.surface, "iphone-thread") == "iphone-thread"


def frame_row(r):
    return (r.rows("iphone-frame.state") or [{}])[0]


def wait_handed(r):
    """After the press on Reply the frame keeps the foot's and the column's keys, and their socket doors, the open mail's until the reply's card stands over the foot and its content has
    drawn its first frame; only then the reply's keys exist (root/frame 06b14bac9, 42960c04b). Every step that clicks an `iphone-reply.key.*` waits for the frame's own row `foot_handed`
    to read true (up to WAIT_S). A frame row without the field (an older frame) is not waited on. Returns the frame row last read."""
    if "foot_handed" in frame_row(r):
        r.wait_for(lambda: frame_row(r).get("foot_handed"), True)
    return frame_row(r)


def first_build_marks(r):
    """TEST COPIES: the ms from the reply screen's init to each step of its first build (`marks_ms` on the state row, ReplyPhonePerf.swift): init, body, editor, appear, focus, begun (and
    quoted, tools) in the order they happened, never going back. The film's cost reading (540 ms cold) names which step is slow from these."""
    if not (fresh(r) and open_reply(r, clear=False)):
        return None, "could not open the reply"
    line = r.st().get("marks_ms") or ""
    if not line:
        return False, "the state row serves no marks_ms: the check always drives a test copy, which records them"
    pairs = [kv.split("=") for kv in line.split()]
    names = [k for k, _ in pairs]
    vals = [float(v) for _, v in pairs]
    need = ("init", "body", "editor", "appear", "first_frame", "focus", "begun")
    ok = all(n in names for n in need) and vals == sorted(vals) and vals[names.index("first_frame")] <= vals[names.index("focus")] and vals[names.index("appear")] <= vals[names.index("first_frame")]
    return ok, "first build marks: %s (wanted %s, in order, never going back)" % (line, ", ".join(need))


def frame_facts(r):
    f = frame_row(r)
    return {k: f.get(k) for k in ("foot_handed", "foot_keys_of", "foot_key_ids", "cover_moving")}


def click_key(r, ax, of):
    """Presses a key the FRAME draws and carries: the frame's foot keeps the previous screen's keys (and their socket doors) until its card has handed over, both ways (a reply opened
    from the mail, the mail back after a send, a reply reopened by Continue). So the click waits for the frame's row `foot_keys_of` to name the screen `of`, then retries a door that is
    not there yet until the ceiling. Returns None when pressed, else the sentence with the served facts (never a silent skip)."""
    if "foot_keys_of" in frame_row(r):
        r.wait_for(lambda: frame_row(r).get("foot_keys_of"), of)
    end, last = r.clock.now() + WAIT_S, None
    while True:
        try:
            r.ctl.click(ax)
            return None
        except Exception as e:
            last = e
        if r.clock.now() >= end:
            return "click %s: %s: %s; the frame's row %s (wanted foot_keys_of %r)" % (ax, type(last).__name__, last, frame_facts(r), of)
        r.clock.sleep(STEP_S)


def handed_over(r):
    """The reply's keys come into the frame within WAIT_S of the press on Reply: `foot_handed` true and the foot's keys named as the reply's (`foot_keys_of`). Red with the row when they do not."""
    if not fresh(r):
        return None, "could not open the mail"
    r.ctl.click("iphone-thread.reply")
    if r.wait_for(r.surface, S) != S:
        return None, "the reply did not open (surface %r)" % r.surface()
    f = wait_handed(r)
    if "foot_handed" not in f:
        return None, "the frame's state row serves no foot_handed (an older frame): nothing to wait on"
    got = {k: f.get(k) for k in ("foot_handed", "foot_keys_of", "foot_key_ids")}
    return f.get("foot_handed") is True and f.get("foot_keys_of") == S, "after the press on Reply the frame row reads %s (wanted foot_handed true and foot_keys_of %r within %s s)" % (got, S, WAIT_S)


def open_reply(r, clear=True):
    """The field's tap, then the screen. The thread may hold a live AI draft the reply shows with its mark at the opening; the cases that type their own
    words discard it first (the owner's words come back: none)."""
    r.ctl.click("iphone-thread.reply")
    if r.wait_for(r.surface, S) != S:
        return False
    r.wait_ok(lambda: r.rows(S + ".settled"))      # the push has ended and the reply is open: `type` and `send` need an open reply
    r.wait_ok(lambda: r.st().get("is_open"), 3 * WAIT_S)                # the reply itself is open (an event, with a ceiling for a loaded machine)
    wait_handed(r)
    r.wait_ok(lambda: r.st().get("body_focused"), WAIT_S)      # the focus is asked after the first drawn frame (the keyboard rises one frame after the card)
    if clear and r.st().get("ai_mark"):
        r.ctl.click(S + ".ai.discard")
        r.wait_for(lambda: r.st().get("ai_mark"), "")
    return True


def text_of(r):
    return r.st().get("text", "")


def card_rows(r):
    return r.rows(CARDS)


def drafts_row(r):
    rows = r.rows(DRAFTS)
    return rows[0] if rows else {}


def typing_state(r):
    """What the screen says when typed words did not land: the numbers that decide it (open, dictating, focus, draft length, surface, stack)."""
    s = r.st()
    return "text %r (draft length %s), open %s, dictating %s, mic %r, header focus %s, ai focus %s, surface %r, stack %r" % (
        s.get("text"), s.get("draft_len"), s.get("is_open"), s.get("dictating"), s.get("mic"), s.get("header_focus"), s.get("ai_focus"), r.surface(), s.get("stack"))


def type_words(r):
    """Types WORDS into the reply and waits for them to land. If they did not (the focus was not in the field, a door ran first), the field is asked for the focus (a click on the body,
    the screen's own door) and the words are typed ONCE more; a miss after that says what the screen holds. Returns None when the words landed, else the sentence."""
    r.ctl.type(WORDS)
    if r.wait_for(lambda: text_of(r), WORDS) == WORDS:
        return None
    try:
        r.ctl.click(S + ".body")
    except Exception:
        pass
    r.ctl.type(WORDS)
    if r.wait_for(lambda: text_of(r), WORDS) == WORDS:
        return None
    return "the words did not reach the field: " + typing_state(r)


def nocard(r):
    """No refused card: a FAIL when the typed words never landed (the screen lost them), else NOT JUDGED with the step that stopped it."""
    if getattr(r, "typing_lost", ""):
        return False, "the typed words did not land: " + r.typing_lost
    return nocard(r)


def failed_card(r, lang):
    """A fresh mail, a reply with WORDS, the fixture's send failure, Send: the refused card (screen 39) or None; `r.diag` says which step stopped it."""
    r.diag, r.typing_lost = "", ""
    if not (fresh(r) and open_reply(r)):
        r.diag = "the reply did not open (surface %r, stack %r)" % (r.surface(), r.st().get("stack"))
        return None
    r.ctl.type(WORDS)
    if r.wait_for(lambda: text_of(r), WORDS) != WORDS:
        r.diag = r.typing_lost = typing_state(r)
        return None
    r.ctl.send("fixture", "fail-next", FAIL_OP, REASON, CODE)
    r.ctl.click(K_SEND)
    if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
        r.diag = "Send left the surface %r (stack %r, phase %r, failure %r)" % (r.surface(), r.st().get("stack"), r.st().get("phase"), r.st().get("failure"))
        return None
    rows = r.wait_ok(lambda: [c for c in card_rows(r) if c.get("state") == "failed"])
    if not rows:
        r.diag = "the thread shows cards %s (outbox entry 0: %r)" % ([(c.get("state"), c.get("retry_at_ms")) for c in card_rows(r)], r.ctl.core("outbox_entry/0/state"))
    return rows[0] if rows else None


def thread_after_send(r):
    """The wait every send step shares: the thread is on screen again; (ok, the stack the app reports when it is not)."""
    got = r.wait_for(r.surface, "iphone-thread")
    return got == "iphone-thread", "surface %r, the root's stack %r" % (got, r.st().get("stack"))


def scenario_open(r, lang):
    r.case("IP-reply-1.keys-handed-over", lambda: handed_over(r))
    r.case("IP-reply-1.first-build-marks", lambda: first_build_marks(r))
    r.case("IP-reply-1.full-screen", lambda: full_screen(r))
    r.case("IP-reply-1.quoted-folded", lambda: quoted(r))
    r.case("IP-reply-1.header-opened", lambda: header(r))
    r.case("IP-reply-1.pane-head", lambda: pane_head(r))
    r.case("IP-reply-1.one-drawing-per-key", lambda: one_drawing(r))
    r.case("IP-reply-1.write-key-shows-its-press", lambda: write_key_sign(r, lang))
    r.case("IP-reply-1.half-fold-keys", lambda: half_fold_keys(r))
    r.case("IP-reply-1.ai-draft", lambda: ai_draft(r, lang))
    r.case("IP-reply-1.foot-whole-or-absent", lambda: foot_whole_or_absent(r))
    r.case("IP-reply-1.discard-margin", lambda: discard_margin(r))
    r.case("IP-reply-1.ai-change", lambda: ai_change(r))
    r.case("IP-reply-1.ai-discard", lambda: ai_discard(r))
    r.case("IP-reply-1.settled-rows", lambda: settled_rows(r))
    r.case("IP-reply-1.dictation", lambda: dictation(r))
    r.case("IP-reply-1.dictation-words", lambda: dictation_words(r))
    r.case("IP-reply-1.cancel-keeps", lambda: cancel_keeps(r))
    r.case("IP-reply-1.drop-keeps-draft", lambda: drop_keeps(r))
    r.case("IP-reply-1.drop-ends-dictation", lambda: drop_ends_dictation(r))
    r.case("IP-reply-1.dictation-closed-duo", lambda: dictation_duo(r))
    r.case("IP-reply-1.dictation-keys-follow", lambda: dictation_keys(r, lang))
    r.case("IP-reply-1.dictation-speech-line", lambda: dictation_speech(r, lang))
    r.case("IP-reply-1.speech-download-refused", lambda: speech_refused(r, lang))
    r.case("IP-reply-1.cancel-during-download-stays-silent", lambda: cancel_during_download(r))


def full_screen(r):
    if not fresh(r):
        return None, "could not open the mail from the inbox's first row"
    if not open_reply(r, clear=False):
        return False, "after the field's tap the surface is %r, not %s" % (r.surface(), S)
    s = r.st()
    frame = r.rows("iphone-frame.state")
    content_h = float(frame[0].get("content_h", 0)) if frame else 0.0
    drawn = float(s.get("drawn_h", 0))
    full = s.get("presentation") == "full" and s.get("sheet") is False and s.get("on_top") is True and s.get("is_open") is True
    fills = content_h <= 0 or drawn >= 0.8 * content_h
    return full and fills, "presentation=%s sheet=%s on_top=%s is_open=%s; drawn %.0f of the frame's %.0f" % (
        s.get("presentation"), s.get("sheet"), s.get("on_top"), s.get("is_open"), drawn, content_h)


def quoted(r):
    toggle = S + ".quoted.toggle"
    if not r.rows(S + ".quoted"):
        return False, "no folded line of the mail answered"
    first = r.st().get("quoted_open")
    r.ctl.click(toggle)
    opened = r.wait_for(lambda: r.st().get("quoted_open"), True)
    r.ctl.click(toggle)
    closed = r.wait_for(lambda: r.st().get("quoted_open"), False)
    return (first, opened, closed) == (False, True, False), "folded at the opening=%s, after a tap open=%s, after a second tap open=%s" % (not first, opened, not closed)


KEY_IDS = [S + ".key.way-out", S + ".key.act", S + ".key.tools.0", S + ".key.tools.1", S + ".key.tools.2"]
TOOL_IDS = KEY_IDS[1:]


def one_drawing(r):
    """Each key id has ONE drawing. Control rows are not readable by id, so two reads stand for it: the frame's state row lists the keys IT draws (`keys`, the
    column's), and the reply's state row counts its OWN tool rows mounted (`own_tools`). Column (RIG_SPACE=466x678 RIG_BAR_EDGE=trailing RIG_SYSTEM_COLUMN=84): the
    frame draws all five once and the screen's row is not mounted. Phone: the screen's row is mounted once and the frame draws none of the four tools' ids."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    r.wait_ok(lambda: r.rows(S + ".settled"))
    s = r.st()
    frame = (r.rows("iphone-frame.state") or [{}])[0]
    keys = list(frame.get("keys") or []) + list(frame.get("foot_tools") or [])      # the column's keys, and the closed Duo's foot-row tools (`foot_tools`): one place or the other
    own = s.get("own_tools")
    if own is None or "keys" not in frame:
        return None, "the state row has no own_tools (%r) or the frame row no keys: nothing to read" % own
    if s.get("in_column"):
        counts = {k: keys.count(k) for k in KEY_IDS}
        return all(n == 1 for n in counts.values()) and own == 0, "column: the frame draws each key id %s time(s) %s, the screen's own tool rows mounted: %s" % ("x".join(str(n) for n in counts.values()), counts, own)
    return own == 1 and not any(k in keys for k in TOOL_IDS), "phone: the screen's own tool rows mounted %s, the frame draws %s of the tools' ids" % (own, [k for k in keys if k in TOOL_IDS])


def half_fold_keys(r):
    """The half-folded Duo ("The writing desk", drawing M6): the frame draws the reply's five keys in one row under the fold from the reply's key set, so the set answers there (the three
    tools served with their words) and the screen draws none of its own copy (no tools row of its own: the desk row is their one place). Read where the frame names the arrangement `half-fold`."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    arr = (r.rows("iphone-frame.state") or [{}])[0].get("arrangement")
    if arr != "half-fold":
        return True, "not applicable: the arrangement is %r, not the half fold" % arr
    s = r.st()
    words = s.get("tool_words") or []
    return bool(s.get("in_column")) and len(words) == 3 and s.get("own_tools") == 0, "half fold: the reply's key set answers (in_column %s), its three tool words %s, the screen's own tool rows mounted %s" % (s.get("in_column"), words, s.get("own_tools"))


def write_key_sign(r, lang):
    """The press of "Write a draft" on a fresh reply must show its first sign in what the FRAME draws (device run of 1fce27de8: nothing changed for the first tool): once the draft is
    written the registered tool key's word reads "Write again", as on the phone's tool line. The test engine's writer needs no door and no wait (it answers in the same turn)."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    if not r.st().get("in_column"):
        return True, "not applicable on a phone (the tool line is the page's own and reads Write again there)"
    before = r.st().get("tool_words") or []      # the tools stand in the foot bar on the closed Duo (not among the column's key words): my row serves the words of the tool keys as registered
    r.ctl.click(K_WRITE)
    if r.wait_for(lambda: r.st().get("ai_phase"), "ready", 1.0) == "asking":      # Settings > Replies asks for an instruction first: the field's own Write sends it
        r.ctl.click(S + ".ai.instruction")
        r.ctl.type("Say yes")
        r.ctl.click(S + ".ai.write")
    r.wait_for(lambda: r.st().get("ai_phase"), "ready")
    again = word("Write again", lang)
    got = r.wait_for(lambda: again in (r.st().get("tool_words") or []), True)
    return got is True, "the tool keys' words before the press %s; after it %s (wanted %r among them; whether the frame draws it is read by its own case)" % (before, r.st().get("tool_words"), again)


def pane_head(r):
    """In a pane of the Duo (the column draws the keys) the reply has no top line and no back link: the title is the pane's first box (owner, 20 Nov 16:48; O2 draws the title at 28 pt from the pane's top). On a phone the frame's top line stays."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    s = r.st()
    frame = (r.rows("iphone-frame.state") or [{}])[0]
    if not s.get("in_column"):
        return s.get("head") == "top-line", "on a phone the head is %r (the frame's top line with Cancel)" % s.get("head")
    # The frame serves the head last drawn (`head_y` its block's top, `head_title_y` the title's top, `head_pt` the title's size): the board's `.dhead` is a 22 pt top pad and a
    # 30 pt title (duo.css), read from the frame's row, not from the page's own zero.
    hy, ty, pt = frame.get("head_y"), frame.get("head_title_y"), frame.get("head_pt")
    if hy is None or ty is None:
        return None, "the frame's state row serves no head_y / head_title_y: nothing to read"
    under = float(ty) - float(hy)
    return on_scale(r, s.get("head") == "pane" and abs(under - 44.0) <= 1.0 and float(pt or 0) == 30.0, "in the column the head is %r, its title stands %.1f pt under the head's top at %s pt (E1.1: 44, the Duo's top air, and 30)" % (s.get("head"), under, pt), only=s.get("head") == "pane")


def on_scale(r, ok, detail, only=True):
    """A measure in points read through a SCALED stand-in (the space drawn smaller than the device: the frame row's `scale` below 1) is the scale's arithmetic, not the page's
    (22 pt at scale 0.863 reads 19.0): such a failure is NOT JUDGED with the scale named, judged on the real Duo (the open mail's cases do the same). `only` False: the failure is
    not a measure in points (it stays a FAIL)."""
    if ok is False and only:
        sc = (r.rows("iphone-frame.state") or [{}])[0].get("scale")
        if sc is not None and float(sc) < 0.999:
            return None, "%s; NOT JUDGED: the space is drawn at scale %.3f, this measure is judged on the real Duo, never through a scaled stand-in" % (detail, float(sc))
    return ok, detail


def still(r):
    """Waits until the stack stands still: the frame's state row `cover_moving` (PhoneFrameFeature) reads false. A frame row without the field (an older frame) is waited on
    the way the settled cases wait: the screen's own settled row."""
    r.wait_ok(lambda: r.rows(S + ".settled"))
    f = (r.rows("iphone-frame.state") or [{}])[0]
    if "cover_moving" in f:
        r.wait_for(lambda: (r.rows("iphone-frame.state") or [{}])[0].get("cover_moving"), False)
    # the title's box asked while the page still travels reads under the screen (884 on an 874 screen, device run of 678b98069): wait, by the served rows, until it stands inside the space
    space = float(f.get("space_h") or 0)
    if space:
        r.wait_ok(lambda: 0 < float(r.st().get("title_y", 1e9)) < space)


def steady(r):
    """The state row once the title's box has stopped moving: read until two reads in a row agree to 0.2 pt (a served-row wait, up to the ceiling), never a sleep. A box
    still easing into its place reads 1 or 2 points off (device run of 035125877: 107.9 then 106)."""
    prev, got = None, r.st()
    end = r.clock.now() + WAIT_S
    while r.clock.now() < end:
        cur = got.get("title_y")
        if prev is not None and cur is not None and abs(float(cur) - float(prev)) <= 0.2:
            break
        prev = cur
        r.clock.sleep(STEP_S)
        got = r.st()
    return got


MOVED = "the page moved, the head's pad is right: the frame's"


def header(r):
    toggle = S + ".header.toggle"
    still(r)      # the push has ended and the stack stands still: a title read while the screen still arrives sits off screen
    col = r.st().get("in_column")
    g0 = steady(r)
    a0, i0, shown0 = g0.get("title_y"), g0.get("title_in_head"), g0.get("title_shown")      # the title's ABSOLUTE top (what the eye sees) and its place inside its head
    r.ctl.click(toggle)
    if r.wait_for(lambda: r.st().get("header_open"), True) is not True:
        return False, "the header did not open"
    s = r.st()
    want_open = True if col else False      # the phone goes without its title with the header open (drawing 34); the Duo's column keeps its head ("Draft kept" with it, device picture of 22 Nov)
    if shown0 is not True or s.get("title_shown") is not want_open:
        return False, "the title must show with the header closed and %s with it open (%s): shown %s then %s" % ("stay" if col else "go", "the Duo's head" if col else "drawing 34", shown0, s.get("title_shown"))
    subject = s.get("subject", "")
    ok = bool(s.get("from")) and bool(s.get("to")) and subject.startswith("Re:")
    r.ctl.click(toggle)
    closed = r.wait_for(lambda: r.st().get("header_open"), False)
    still(r)
    g2 = steady(r)
    a2, i2 = g2.get("title_y"), g2.get("title_in_head")
    if a0 is None or a2 is None or abs(a2 - a0) > 0.5:
        inner_ok = bool(col) and i0 is not None and i2 is not None and abs(i2 - i0) <= 0.5
        return False, "the title did not come back to its place when the header closed: top %s then %s%s" % (a0, a2, "; " + MOVED if inner_ok else "")
    if col and (i0 is None or i2 is None or abs(i2 - i0) > 0.5):
        return False, "the title's place inside its head changed when the header closed: %s then %s" % (i0, i2)
    return ok and closed is False, "from=%r to=%s subject=%r; closed again: %s" % (s.get("from"), s.get("to"), subject, closed is False)


def foot_whole_or_absent(r):
    """The owner's bar, nothing cut and nothing popping in: with the AI draft up, no element's box crosses the visible part's foot at REST: the last element (the quoted card) stands whole
    above it or starts at the foot (absent), already on the first row served after the draft. Then one scroll act (the test door):
    - card ABSENT at rest (the page is taller than its visible part: a phone with the keyboard up): the page reports `scrolled` and the card is drawn whole in the visible part.
    - card WHOLE at rest (the page fits: the closed Duo with no keyboard, device run of 831090e10, 376.7 to 415.2 against 636.0): the card is the last row, so nothing lies below it and
      the scroll has nowhere to go (`scrolled` may stay false); the card must still be drawn whole in the visible part after the act.
    Not asserted: the card's top against the visible part's top (no row serves it)."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    r.ctl.click(K_WRITE)
    if r.wait_for(lambda: r.st().get("ai_phase"), "ready", 1.0) == "asking":
        r.ctl.click(S + ".ai.instruction")
        r.ctl.type("Say yes")
        r.ctl.click(S + ".ai.write")
    r.wait_for(lambda: r.st().get("ai_phase"), "ready")
    s = steady(r)
    top, bottom, foot = float(s.get("quote_top") or 0), float(s.get("quote_bottom") or 0), float(s.get("view_foot") or 0)
    if not foot:
        return None, "the state row serves no view_foot: nothing to read"
    if not bottom > top:
        return None, "the state row serves no box for the quoted card (top %.1f, bottom %.1f): nothing to read" % (top, bottom)
    whole = top < foot and bottom <= foot + 0.5
    absent = top >= foot
    rest_ok = (whole or absent) and not s.get("scrolled")
    try:
        r.ctl.click(S + ".test-scroll")
    except Unreadable as e:
        return None, "at rest the card spans %.1f to %.1f against the foot %.1f; the scroll door is not there (%s)" % (top, bottom, foot, e)
    if absent:
        r.wait_for(lambda: r.st().get("scrolled"), True)
    s2 = steady(r)
    t2, b2, f2 = float(s2.get("quote_top") or 0), float(s2.get("quote_bottom") or 0), float(s2.get("view_foot") or 0)
    drawn_after = t2 < f2 and b2 <= f2 + 0.5 and (bool(s2.get("scrolled")) or not absent)
    return rest_ok and drawn_after, "at rest the quoted card spans %.1f to %.1f, the visible part ends at %.1f (%s); after one scroll act (scrolled %s) it spans %.1f to %.1f against the foot %.1f (%s)" % (
        top, bottom, foot, ("whole above the foot, the page fits" if whole else "from the foot") if rest_ok else "CROSSES the foot" if top < foot < bottom else "scrolled already at rest",
        s2.get("scrolled"), t2, b2, f2, "drawn whole" if drawn_after else "not drawn whole")


def ai_draft(r, lang):
    r.ctl.click(K_WRITE)
    phase = r.wait_for(lambda: r.st().get("ai_phase"), "ready", 1.0)
    if phase == "asking":                      # Settings > Replies asks for an instruction first: the field's own Write sends it
        r.ctl.click(S + ".ai.instruction")
        r.ctl.type("Say yes")
        r.ctl.click(S + ".ai.write")
    phase = r.wait_for(lambda: r.st().get("ai_phase"), "ready")
    s = r.st()
    want = word("AI draft", lang)
    n = s.get("ai_passages", 0)
    line = s.get("ai_passages_line", "")
    want_line = "" if n == 0 else (word("One passage used", lang) if n == 1 else word("%@ passages used", lang).replace("%@", str(n)))   # one passage has its own sentence
    ok = phase == "ready" and s.get("ai_mark") == want and bool(s.get("ai_text")) and s.get("text") == s.get("ai_text") and line == want_line
    return ok, "phase=%s mark=%r (wanted %r) text==ai_text: %s; passages %s say %r (wanted %r)" % (phase, s.get("ai_mark"), want, s.get("text") == s.get("ai_text"), n, line, want_line)


def discard_margin(r):
    """One leading edge for the page (the owner; drawing 35): over an AI draft the tool line's "Discard draft" starts at the page's 14 pt,
    the same edge as Cancel and the text, not at the row's own 6. (The closed Duo's column carries the discard on the draft's own line: nothing to read there.)"""
    s = r.st()
    if s.get("in_column"):
        return True, "not applicable on the closed Duo: the discard stands at the right end of the draft's own line, there is no tool line"
    if not s.get("ai_text"):
        return None, "no AI draft is up"
    frame = (r.rows("iphone-frame.state") or [{}])[0]
    x = s.get("discard_x")
    if x is None or not x:
        return None, "the state row has no discard_x"
    left = float(x) - float(frame.get("origin_x", 0))
    return abs(left - 14.0) <= 0.5, "Discard draft starts %.1f pt from the app's left edge (drawing 35: 14, the page's one edge)" % left


def ai_change(r):
    before = r.st().get("ai_writes", 0)
    r.ctl.click(S + ".ai.change")
    r.ctl.type("shorter")
    r.ctl.click(S + ".ai.change.send")
    got = r.wait_ok(lambda: r.st().get("ai_writes", 0) > before)
    return bool(got), "writes %s -> %s" % (before, r.st().get("ai_writes"))


def ai_discard(r):
    r.ctl.click(S + ".ai.discard")
    s = r.wait_for(lambda: r.st().get("ai_mark"), "")
    return s == "" and r.st().get("text") == "", "mark=%r text=%r" % (s, r.st().get("text"))


def settled_rows(r):
    """The rows a picture waits on: the screen's, served once it has been on screen for the push's time; none before the reply is open."""
    row = r.wait_ok(lambda: r.rows(S + ".settled"))
    return bool(row), "rows %s.settled served %s after the screen opened" % (S, bool(row))


def dictation(r):
    r.ctl.send("fixture", "speech-model", "ready")
    r.ctl.click(K_MIC)
    state = r.wait_for(lambda: (r.rows(DICT) or [{}])[0].get("state"), "listening")
    drawn = r.wait_ok(lambda: r.rows(S + ".dictation.settled"))
    d = (r.rows(DICT) or [{}])[0]
    kept = d.get("to") == R1["sender"] and d.get("quoted") is True      # the drawing (36) keeps the To line and the folded mail while dictating
    return state == "listening" and r.st().get("mic") == "listening" and bool(drawn) and kept, "dictate state %r, state row mic %r, dictation view settled row served %s; To line %r, the folded mail kept: %s" % (
        state, r.st().get("mic"), bool(drawn), d.get("to"), d.get("quoted"))


def dictation_duo(r):
    """The closed Duo while listening (device run of 21 Nov): the column holds Cancel and Done, so (1) the stop key stands WHOLE above the frame's foot bar, (2) the bar holds none of
    the three tools (the phone's line holds none while listening), (3) no top line and no back key: the title keeps the place it has at rest. The frame serves the foot
    tools' ids and the bar's box (`foot_y`); the real device run judges the pixels. Not asserted here: the bar's own look and that the stop key is not covered by the keyboard."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    if not r.st().get("in_column"):
        return True, "not applicable on a phone (the stop key has its own place)"
    still(r)      # the page arrives from the foot of the screen: its place at rest is read once the push has ended and the stack stands still, never mid-way
    g_rest = steady(r)      # the box has stopped moving (two equal reads)
    rest = float(g_rest.get("title_in_head", 0))      # the title's place INSIDE its head (the board's 22)
    rest_abs = float(g_rest.get("title_y", 0))      # and its ABSOLUTE top, what the eye sees
    r.ctl.send("fixture", "speech-model", "ready")
    r.ctl.click(K_MIC)
    if r.wait_for(lambda: r.st().get("mic"), "listening") != "listening":
        return None, "dictation did not start"
    r.wait_ok(lambda: r.rows(S + ".dictation.settled"))
    s = r.st()
    frame = (r.rows("iphone-frame.state") or [{}])[0]
    foot_y = float(frame.get("foot_y", 0))
    stop = float(s.get("stop_bottom", 0))
    tools = [k for k in (frame.get("keys") or []) if ".key.tools." in k]
    faults = []
    if foot_y and not stop <= foot_y + 0.5:
        faults.append("the stop key's bottom %.1f is under the foot bar (its top %.1f)" % (stop, foot_y))
    if tools:
        faults.append("the frame still draws the tools while listening: %s" % tools)
    if s.get("dictation_head") != "pane":
        faults.append("the head is %r, not the pane's (a top line shows a back key beside the column's Cancel)" % s.get("dictation_head"))
    still(r)
    s = steady(r)
    now_in, now_abs = float(s.get("title_in_head", 0)), float(s.get("title_y", 0))
    if abs(now_in - rest) > 0.5 or abs(now_in - 44.0) > 1.0:   # unit E1.1: the Duo's top air 44 (DUO_TOP_AIR_PT), was the board's 22
        faults.append("the title stands %.1f inside its head, at rest %.1f (E1.1: 44)" % (now_in, rest))
    if abs(now_abs - rest_abs) > 0.5:
        faults.append("the title's top is %.1f listening, %.1f at rest%s" % (now_abs, rest_abs, "; " + MOVED if abs(now_in - rest) <= 0.5 and abs(now_in - 44.0) <= 1.0 else ""))
    fr = (r.rows("iphone-frame.state") or [{}])[0]
    boxes = "; boxes: title top %s (in its head %s), head top %s, title size %s pt, page drawn %s of the space %s, foot bar top %s, keyboard_h %s, frame mode %s, arrangement %s, keys %s, listening %s" % (
        s.get("title_y"), s.get("title_in_head"), fr.get("head_y"), fr.get("head_pt"), s.get("drawn_h"), s.get("space_h"), fr.get("foot_y"), fr.get("keyboard_h"), fr.get("mode"), fr.get("arrangement"), fr.get("keys"), s.get("mic"))
    return on_scale(r, not faults, "closed Duo listening: stop bottom %.1f, foot bar top %.1f, tools drawn %s, head %r, title %.1f inside its head (rest %.1f), top %.1f (rest %.1f)%s" % (
        stop, foot_y, tools, s.get("dictation_head"), float(s.get("title_in_head", 0)), rest, now_abs, rest_abs, ("; " + "; ".join(faults) if faults else "") + boxes), only=all("inside its head" in f or "title's top" in f for f in faults))


def dictation_speech(r, lang):
    """Drawing 36's line under the waves while listening: "This iPhone's speech · <language>", the catalogue's sentence with the language named in the app's language."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    r.ctl.send("fixture", "speech-model", "ready")
    r.ctl.click(K_MIC)
    if r.wait_for(lambda: (r.rows(DICT) or [{}])[0].get("state"), "listening") != "listening":
        return None, "dictation did not start"
    d = (r.rows(DICT) or [{}])[0]
    name, note = d.get("speech_language", ""), d.get("speech_note", "")
    want = word("This iPhone's speech · %@", lang).replace("%@", name)
    ok = bool(name) and note == want and (lang != "en" or name == "English")
    r.ctl.click(K_CANCEL)      # the dictation ends here: no session under the next case
    return ok, "while listening the line reads %r (wanted %r: the catalogue's sentence with the language %r)" % (note, want, name)


def dictation_keys(r, lang):
    """On the closed Duo the side column follows the dictation (a picture of build 854566ec6 saw Send and the tools bar while listening): after the microphone, within the frame's own
    settle, the column's act key reads Done (the frame's `words`, my row's check mark) and no tool is drawn; after the stop key, Send and the three tools again. Read from the frame's row."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    if not r.st().get("in_column"):
        return True, "not applicable on a phone (the page's own tools row follows the dictation there)"
    if (r.rows("iphone-frame.state") or [{}])[0].get("arrangement") == "half-fold":
        # the half fold's desk row: ONE rule for every layout (drawing 36: Cancel, Listening, Done, no tool): the registered set holds Done and no tool while listening, all three after the stop
        r.ctl.send("fixture", "speech-model", "ready")
        r.ctl.click(K_MIC)
        r.wait_for(lambda: bool(r.rows(S + ".dictate.keys")), True)
        row = (r.rows(S + ".dictate.keys") or [{}])[0]
        f = frame_row(r)
        drawn_tools = [k for k in (list(f.get("keys") or []) + list(f.get("foot_tools") or [])) if ".key.tools." in k]
        r.wait_ok(lambda: r.rows(S + ".dictation.settled"))
        st = steady(r)
        cap_b, stop_t = float(st.get("caption_bottom") or 0), float(st.get("stop_top") or 0)
        r.ctl.click(S + ".dictate.stop")
        r.wait_for(lambda: len(r.st().get("tool_pairs") or []), 3)
        whole = 0 < cap_b <= stop_t      # F1: every element stands whole above the fold: the caption ends above the stop key, which ends above the page's end (a caption was cut through its letters at the fold)
        return row.get("act_word") == "Done" and not row.get("tools") and not drawn_tools and len(r.st().get("tool_pairs") or []) == 3 and whole, "half fold listening: the registered act %r %r, tools %s, the frame draws tools %s; the caption ends at %.1f, the stop key starts at %.1f; after the stop %d tools" % (
            row.get("act_word"), row.get("act_symbol"), row.get("tools"), drawn_tools, cap_b, stop_t, len(r.st().get("tool_pairs") or []))
    def drawn():
        f = (r.rows("iphone-frame.state") or [{}])[0]
        tools = [k for k in (list(f.get("keys") or []) + list(f.get("foot_tools") or [])) if ".key.tools." in k]
        return list(f.get("words") or []), tools
    r.ctl.send("fixture", "speech-model", "ready")
    r.ctl.click(K_MIC)
    done, send = word("Done", lang), word("Send", lang)
    r.wait_for(lambda: done in drawn()[0], True)
    words_l, tools_l = drawn()
    row = (r.rows(S + ".dictate.keys") or [{}])[0]
    r.ctl.click(S + ".dictate.stop")
    r.wait_for(lambda: send in drawn()[0] and len(drawn()[1]) == 3, True)
    words_s, tools_s = drawn()
    ok = done in words_l and send not in words_l and not tools_l and row.get("act_symbol") == "checkmark" and send in words_s and len(tools_s) == 3
    return ok, "listening: the frame draws the words %s and the tools %s (my row: act %r %r, tools %s); after stop: the words %s and %d tools" % (
        words_l, tools_l, row.get("act_word"), row.get("act_symbol"), row.get("tools"), words_s, len(tools_s))


def speech_refused(r, lang):
    """The speech model's download is refused: the screen says so in a sentence from the catalogue, in the app's language, and the next tap tries again."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    try:
        resp = r.ctl.send("fixture", "speech-model", "failed")
    except Exception as e:
        return None, "the test engine has no `%s` (%s: %s)" % (SPEECH_VERB, type(e).__name__, e)
    if isinstance(resp, dict) and (resp.get("ok") is False or resp.get("error")):
        return None, "the test engine has no `%s` (answer %r)" % (SPEECH_VERB, resp)
    want = word(SPEECH_KEY, lang)
    # The sentence shows at once (no tap): a tap is the retry, and it takes the sentence away while the download runs again.
    line = r.wait_ok(lambda: r.rows(S + ".speech.line"))
    said = r.st().get("mic_failure")
    r.ctl.click(K_MIC)
    retried = r.wait_for(lambda: bool(r.rows(S + ".speech.line")), False)
    r.ctl.send("fixture", "speech-model", "missing")      # the retry started a download: end it here, so no session starts under the next case
    ok = bool(line) and bool(want) and said == want and retried is False
    return ok, "after the refused download the screen says %r (wanted %r), line row served %s; after a tap (the retry) the line is gone: %s" % (said, want, bool(line), retried is False)


HEARD_S = 3.0      # unit M1 (lead, 25 Nov): the row is read for 3 s after the download ends


def cancel_during_download(r):
    """Unit M1 (device session s111): Cancel pressed while the speech model downloads withdraws the wish to dictate. The microphone reads idle AT ONCE (before the download
    ends), the download may end (the model is then there for the next tap) but no listening starts: for HEARD_S after it ends the reply's row reads `mic` idle and `dictating`
    false, the dictate row idle, the three tools back in the key set; the second Cancel leaves the reply (two presses in all, never three). The engine's `fixture speech-model
    ready` cancels the running download (PhoneSpeech.rigSet), so the case lets the rig's own stand-in download end by itself and waits for the dictate row's model to read ready."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    r.ctl.send("fixture", "speech-model", "missing")
    r.ctl.click(K_MIC)
    if r.wait_for(lambda: (r.rows(DICT) or [{}])[0].get("state"), "downloading") != "downloading":
        return None, "the tap started no download (dictate row %r)" % (r.rows(DICT) or [{}])[0]
    r.ctl.click(K_CANCEL)
    idle = r.wait_for(lambda: r.st().get("mic"), "idle")
    model_at_idle = (r.rows(DICT) or [{}])[0].get("model")
    at_once = idle == "idle" and model_at_idle == "downloading"
    model = r.wait_for(lambda: (r.rows(DICT) or [{}])[0].get("model"), "ready")
    if model != "ready" and idle == "idle":
        return None, "the download did not end within %s s (model %r): the case cannot read what follows it" % (WAIT_S, model)
    heard, end = [], r.clock.now() + HEARD_S
    while True:
        s, d = r.st(), (r.rows(DICT) or [{}])[0]
        if s.get("mic") != "idle" or s.get("dictating") is not False or d.get("state") != "idle":
            heard.append("mic %r dictating %r dictate row %r" % (s.get("mic"), s.get("dictating"), d.get("state")))
        if r.clock.now() >= end:
            break
        r.clock.sleep(STEP_S)
    tools = len(r.st().get("tool_pairs") or [])
    r.ctl.click(K_CANCEL)
    left = r.wait_for(r.surface, "iphone-thread")
    ok = at_once and model == "ready" and not heard and tools == 3 and left == "iphone-thread"
    return ok, "after Cancel during the download the microphone read %r (the model then %r: wanted idle while still downloading); the model then read %r; in the %s s after it, reads not idle: %d%s; tools in the key set %d (wanted 3); the second Cancel left for %r (wanted iphone-thread)" % (
        idle, model_at_idle, model, HEARD_S, len(heard), (" (first: %s)" % heard[0]) if heard else "", tools, left)


def drop_keeps(r):
    """A drop of the reply that is not Cancel (the back swipe, the router): the words typed stay as the thread's draft and show on the mail, as with Cancel."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    why = type_words(r)
    if why:
        return None, why
    r.ctl.click(S + ".router-back")
    if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
        return False, "the drop left the surface %r (the root's stack: %r)" % (r.surface(), r.st().get("stack"))
    d = r.wait_ok(lambda: drafts_row(r).get("cards") == 1 and drafts_row(r))
    ok = bool(d) and norm(WORDS) in norm(d.get("lines", ""))
    return ok, "after a drop by the router the thread shows %s draft card(s), its lines %r" % (drafts_row(r).get("cards"), drafts_row(r).get("lines", "")[:50])


def drop_ends_dictation(r):
    """A reply dropped while listening leaves no recorder going: the microphone is idle once the screen is gone."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    r.ctl.send("fixture", "speech-model", "ready")
    r.ctl.click(K_MIC)
    if r.wait_for(lambda: (r.rows(DICT) or [{}])[0].get("state"), "listening") != "listening":
        return None, "dictation did not start"
    r.ctl.click(S + ".router-back")
    gone = r.wait_for(r.surface, "iphone-thread")
    r.ctl.click("iphone-thread.reply")      # the rows of a closed reply are not served: open it again and read what the microphone is doing
    r.wait_for(r.surface, S)
    st = r.wait_for(lambda: (r.rows(DICT) or [{}])[0].get("state", "none"), "idle")
    return gone == "iphone-thread" and st == "idle", "after a drop while listening and the reply opened again the microphone reads %r (the surface after the drop: %r)" % (st, gone)


def dictation_words(r):
    r.ctl.send("fixture", "speak", SPOKEN)
    r.ctl.click(S + ".dictate.stop")
    state = r.wait_for(lambda: (r.rows(DICT) or [{}])[0].get("state"), "text")
    text = text_of(r)
    return state == "text" and norm(SPOKEN) in norm(text), "state %r, the text holds the spoken words: %s (%r)" % (state, norm(SPOKEN) in norm(text), text[:60])


def cancel_keeps(r):
    kept = norm(SPOKEN)
    r.ctl.click(K_CANCEL)
    if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
        return False, "Cancel left the surface %r (the root's stack: %r)" % (r.surface(), r.st().get("stack"))
    d = r.wait_ok(lambda: drafts_row(r).get("cards") == 1 and drafts_row(r))
    ok = bool(d) and kept in norm(d.get("lines", ""))
    return ok, "after Cancel the thread shows %s draft card(s), its lines %r" % (drafts_row(r).get("cards"), drafts_row(r).get("lines", "")[:50])


def reply_swipe(r):
    """UNIT KS1-D (the lead's device check s844, build 88bc028ba, a real finger from the left edge: the reply opened from the open mail, a swipe back
    landed on the LIST, both rounds). A finger's back on the reply does what Cancel does and nothing more: the reply leaves, the MAIL takes the
    screen, the words stay as the mail's draft. The back's begin rule is played through its test door `iphone-reply.test.back-asked`, which runs
    the same `PhoneBackCounts.ask` the finger's recognizer runs (a socket click is no finger: the lead's finger run judges the touch itself).
    Returns ((landed, its sentence), (kept, its sentence)); one opening for both cases."""
    if not (fresh(r) and open_reply(r)):
        bad = (None, "could not open the reply")
        return bad, bad
    why = type_words(r)
    if why:
        return (None, why), (None, why)
    try:
        r.ctl.click(S + ".test.back-asked")
    except Unreadable as e:
        bad = (None, "the door is not there (%s): a build without unit KS1-D" % e)
        return bad, bad
    on = r.wait_for(r.surface, "iphone-thread")
    landed = (on == "iphone-thread", "after the back on the reply the screen is %r (the root's stack %r)" % (on, r.st().get("stack")))
    d = r.wait_ok(lambda: drafts_row(r).get("cards") == 1 and drafts_row(r)) if on == "iphone-thread" else None
    kept = (bool(d) and norm(WORDS) in norm(d.get("lines", "")), "the mail's draft cards %s, its lines %r" % (drafts_row(r).get("cards"), drafts_row(r).get("lines", "")[:50]))
    return landed, kept


def opened_by_voice(r):
    """A reply opened by voice (drawing M7 "Reply by voice"; the open mail's microphone key): ONE act opens the reply AND starts its dictation once it is up (`iphone-reply.by-voice`, the
    socket's door of `ReplyPhoneState.openByVoice`): the reply is open and the microphone listens (the model ready), with no second tap."""
    if not fresh(r):
        return None, "could not open the mail"
    r.ctl.send("fixture", "speech-model", "ready")
    try:
        r.ctl.click(S + ".by-voice")
    except Unreadable as e:
        return None, "the door is not there (%s)" % e
    surf = r.wait_for(r.surface, S)
    mic = r.wait_for(lambda: r.st().get("mic"), "listening")
    taps = r.st().get("mic_taps")
    wait_handed(r)
    r.ctl.click(K_CANCEL)      # ends the dictation here: no session under the next case
    return surf == S and mic == "listening", "after the one act the surface is %r and the microphone reads %r (taps %s; wanted the reply open and listening)" % (surf, mic, taps)


def each_tool_by_its_id(r, lang):
    """Each tool is pressed by its own id and does its own act (a picture list pressed `tools.1` for the microphone after the paper clip took that id, 21 Nov): the registered tools
    read, in order, `tools.0` Write a draft, `tools.1` Attach a file, `tools.2` Dictate (the same ids on the phone, the closed Duo's foot bar and the columns); the paper clip's id opens
    the composer's attach door and never starts the listening; the microphone's id listens."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    want = [S + ".key.tools.0=" + word("Write a draft", lang), S + ".key.tools.1=" + word("Attach a file", lang), S + ".key.tools.2=" + word("Dictate", lang)]
    pairs = r.st().get("tool_pairs") or []
    r.ctl.send("fixture", "speech-model", "ready")
    r.ctl.click(K_ATTACH)
    surf = r.wait_for(r.surface, "iphone-composer")
    heard = r.st().get("mic") if surf == S else "left"
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply again"
    r.ctl.send("fixture", "speech-model", "ready")      # the reset between the two presses put the model back
    r.ctl.click(K_MIC)
    listening = r.wait_for(lambda: r.st().get("mic"), "listening")
    r.ctl.click(K_CANCEL)
    return pairs == want and surf == "iphone-composer" and heard != "listening" and listening == "listening", "registered tools %s (wanted %s); the paper clip's id went to %r and the microphone read %r; the microphone's id then read %r" % (pairs, want, surf, heard, listening)


def camera_door(r):
    """The camera between the paper clip and the microphone (drawing 33): one tap takes the paper clip's route and ends on the composer's camera door: the composer is up
    and its Add sheet is open. The closed Duo's tools are the frame's three (no camera there)."""
    if not (fresh(r) and open_reply(r)):
        return None, "could not open the reply"
    if r.st().get("in_column"):
        return True, "not applicable in the Duo's column: its drawings hold three tools"
    r.ctl.click(K_CAMERA)
    got = r.wait_for(r.surface, "iphone-composer")
    h = (r.rows("iphone-composer.header") or [{}])[0]
    return got == "iphone-composer" and h.get("add_door") == "camera", "after the camera tap the surface is %r, the composer's Add card shows the door %r (wanted 'camera', not the four 'tiles')" % (got, h.get("add_door"))


def leave_mail(r, done, lang="en"):
    """Leave the open mail for the list: `done` presses its Done (an act of its own, id `iphone-thread.key.way-out` on the phone and the closed Duo's column), then, when the
    mail has gone on to the next one instead of the list (the Duo's open mail advances), its way back; else only the way back. The phone draws the back as
    `iphone-thread.back`; the closed Duo's column carries it as `iphone-thread.key.back`. None reaching the list is a NOT JUDGED with its reason (a Done is never taken for a back)."""
    r.diag, r.by_design = "", False
    if done:
        # The Done's id is READ from the frame's served keys by its word ("Done" on the phone's foot, "Mark done" in the closed Duo's column), never typed: the column's Done has the
        # frame's own id (device log of 56facdf42: the foot carried back, field and field-key and no way-out).
        if "foot_keys_of" in frame_row(r):
            r.wait_for(lambda: frame_row(r).get("foot_keys_of"), "iphone-thread")
        f = frame_row(r)
        wants = {word("Done", lang), "Done", "Mark done", word("Mark done", lang)}
        served = list(zip(f.get("keys") or [], f.get("words") or []))
        ax = next((k for k, w in served if w in wants), None)
        if ax is None and any(k.endswith(".key.act") and w in (word("Undo", lang), "Undo") for k, w in served):
            # NOT JUDGED BY DESIGN: in this layout (the closed Duo's column) the mail's act key reads Undo while the send's window is open (M2, A3: the key you pressed takes it back);
            # the mail has no Done key then and More holds no Done row, so the act this case wants cannot be made while the window is open. It runs where Done is a key (the phone's foot).
            r.by_design = True
            r.diag = "NOT JUDGED BY DESIGN: in this layout the mail's act key reads Undo while the send's window is open and no Done key stands (served keys %s); the case runs where Done is a key" % served
            return None
        ax = ax or "iphone-thread.key.way-out"
        why = click_key(r, ax, "iphone-thread")
        if why:
            r.diag = why + "; served keys %s words %s" % (f.get("keys"), f.get("words"))
            return None
        if r.wait_for(r.surface, "iphone-inbox", 3.0) == "iphone-inbox":
            return ax
        # The closed Duo's column Done (`iphone-thread.key.way-out` is Mark done there) moves on to the next mail and leaves the person in the mail, not on the list: the act was done,
        # and the case judges it by its capsule (the Done's note), not by where the screen went.
        if r.surface() == "iphone-thread":
            return ax + " (stays in the mail)"
        return None
    for ax in ("iphone-thread.back", "iphone-thread.key.back"):
        why = click_key(r, ax, "iphone-thread")
        if why:
            r.diag = why
            continue
        if r.wait_for(r.surface, "iphone-inbox", 3.0) == "iphone-inbox":
            return ax
    return None


def scenario_send(r, lang):
    window = const("UNDO_SEND_DEFAULT_S")
    sender = R1["sender"]
    ready, why = fresh(r) and open_reply(r), "could not open the reply"
    lost, focus_after = "", None
    if ready:
        r.ctl.type(WORDS)
        ready, why = r.wait_for(lambda: text_of(r), WORDS) == WORDS, "the words did not reach the field"
        lost = "" if ready else typing_state(r)
        if ready:
            r.ctl.click(K_SEND)
            ready, why = thread_after_send(r)
            focus_after = r.wait_for(lambda: r.st().get("focused"), "")      # a send gives the keyboard up: nothing holds the focus once the thread is back

    def card_and_capsule():
        if not ready:
            if lost:
                return False, "the typed words did not land: " + lost       # a typing step that does not land is a fault of the screen
            return None, "could not type the words and send (%s)" % why
        cards = r.wait_ok(lambda: [c for c in card_rows(r) if c.get("state") == "waiting"])
        cap = r.rows(CAPSULE)
        entry = r.ctl.core("outbox_entry/0/state")
        ok = bool(cards) and cards[0].get("text", "").startswith(WORDS) and len(cap) == 1 and cap[0].get("sender") == sender \
            and 0 < cap[0].get("window_s", 0) <= window and 0 < cap[0].get("outline", 0) <= 1 and entry == "undoable" and not r.rows(S + ".card.out.0.details")
        return ok, "waiting cards %d (text starts with the words: %s), capsule rows %d (sender %r, window %s s, outline %s), outbox entry %r" % (
            len(cards), bool(cards) and cards[0].get("text", "").startswith(WORDS), len(cap), cap[0].get("sender") if cap else None,
            cap[0].get("window_s") if cap else None, cap[0].get("outline") if cap else None, entry)
    r.case("IP-reply-2.send-card-and-capsule", card_and_capsule)

    def reopen_at_once():
        # The fault a person can meet: open the reply, way out, open the same reply again at once. It must be open, hold the focus, and take the words.
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        r.ctl.click(K_CANCEL)
        if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
            return None, "Cancel left the surface %r" % r.surface()
        r.ctl.click("iphone-thread.reply")
        if r.wait_for(r.surface, S) != S:
            return False, "the second door did not reach the reply (surface %r)" % r.surface()
        opened = r.wait_for(lambda: r.st().get("is_open"), True)
        r.ctl.type(WORDS)
        got = r.wait_for(lambda: text_of(r), WORDS)
        return opened is True and got == WORDS, "second open: is_open %s, focus %r, after typing the text reads %r" % (opened, r.st().get("focused"), got[:40])

    def keys_given_up():
        if focus_after is None:
            return None, "no send to read"
        return focus_after == "", "after Send the focus held by the reply screen reads %r (the keyboard must go with the send)" % focus_after
    r.case("IP-reply-2.keys-given-up-on-send", keys_given_up)

    def focus_follows():
        # The state row says whether the reply's field holds the keyboard (`body_focused`, beside `text_len`): true with the reply open and its field tapped, false once Cancel has left it.
        # (The root keeps ONE page stack across the Duo's opening and closing: the view keeps its own focus, nothing refocuses it.)
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        up = r.wait_for(lambda: r.st().get("body_focused"), True)
        r.ctl.click(K_CANCEL)
        if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
            return None, "Cancel left the surface %r" % r.surface()
        down = r.wait_for(lambda: bool(r.st().get("body_focused")), False)
        return up is True and down is False, "with the reply open and its field up `body_focused` reads %s, after Cancel %s (text_len served: %s)" % (up, down, "text_len" in r.st() or r.surface() != S)


    def alive():
        # The capsule up must not freeze the app (20 Nov: a layout loop in the capsule's own geometry spun the main thread for minutes): a cheap row answers under a
        # second, five times in a row, and the capsule is gone when its window ends.
        if not ready:
            return None, "could not type the words and send (%s)" % why
        slow = []
        for _ in range(5):
            t0 = r.clock.now()
            r.rows("iphone-frame.state")
            slow.append(round(r.clock.now() - t0, 2))
            r.clock.sleep(0.2)
        return max(slow) < 1.0, "five answers of the frame row, the capsule up, took %s s" % slow
    r.case("IP-reply-2.app-answers-under-the-capsule", alive)

    def ring():
        a = r.rows(CAPSULE)
        r.clock.sleep(0.5)
        b = r.rows(CAPSULE)
        if not a or not b:
            return None, "no capsule to read"
        return b[0]["outline"] < a[0]["outline"], "outline %.3f then %.3f" % (a[0]["outline"], b[0]["outline"])
    r.case("IP-reply-2.capsule-ring-empties", ring)

    def undo():
        r.ctl.click(UNDO_BTN)
        entry = r.wait_for(lambda: r.ctl.core("outbox_entry/0/state"), "cancelled")
        return entry == "cancelled", "outbox entry %r after Undo" % entry
    r.case("IP-reply-2.undo-cancels", undo)

    def words():
        if r.wait_for(r.surface, S) != S:
            return False, "after Undo the surface is %r, not the reply" % r.surface()
        s = r.st()
        return s.get("text") == WORDS and s.get("phase") == "editing", "the draft holds %r (phase %s)" % (s.get("text"), s.get("phase"))
    r.case("IP-reply-2.undo-keeps-words", words)

    def undo_from_inbox():
        # The send's Undo pressed on ANOTHER screen (the person left the mail for the list): it cancels the send and opens the reply with its words, through the router.
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        why = type_words(r)
        if why:
            return None, why
        r.ctl.click(K_SEND)
        if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
            return None, "Send left the surface %r" % r.surface()
        # the mail's back, not its Done: Done is an act of its own ("Marked done") whose capsule is then the newest, and Undo would take THAT back
        if not leave_mail(r, False):
            return None, "no way out of the mail reached the list (surface %r): %s" % (r.surface(), getattr(r, "diag", ""))
        r.ctl.click(UNDO_BTN)
        entry = r.wait_for(lambda: r.ctl.core("outbox_entry/0/state"), "cancelled")
        got = r.wait_for(r.surface, S)
        s = r.st()
        return entry == "cancelled" and got == S and s.get("text") == WORDS, "Undo pressed on the list: outbox entry %r, surface %r, the draft reads %r" % (entry, got, (s.get("text") or "")[:40])
    r.case("IP-reply-2.undo-from-the-list", undo_from_inbox)

    def undo_twice():
        # The Mac's Undo is a stack, newest first (core usecases/undo.rs): after Send and then Done inside the window, the first Undo takes the Done back, the send's note
        # is then shown again, and the second Undo takes the send back and opens the reply with its words.
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        why = type_words(r)
        if why:
            return None, why
        r.ctl.click(K_SEND)
        if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
            return None, "Send left the surface %r" % r.surface()
        if not leave_mail(r, True, lang):      # Done: an act of its own, newer than the send
            if getattr(r, "by_design", False):
                return None, r.diag
            return None, "no Done of the mail reached the list (surface %r): %s" % (r.surface(), getattr(r, "diag", ""))
        send_verb = word("Undo send", lang)
        r.wait_for(lambda: (r.rows(CAPSULE) or [{}])[0].get("verb") != send_verb, True, 3.0)      # the Done's note is the newest one: wait until the frame shows it
        first = (r.rows(CAPSULE) or [{}])[0].get("verb")
        if first == send_verb:
            return None, "the Done made no note of its own (the frame still shows the send's note %r): nothing to take back first" % first
        r.ctl.click(UNDO_BTN)
        back = r.wait_ok(lambda: (r.rows(CAPSULE) or [{}])[0].get("verb") == send_verb, 4.0)
        entry1 = r.ctl.core("outbox_entry/0/state")
        if not back:
            return False, "after the first Undo (note %r, the Done's) the send's note did not come back: the frame shows %r, the outbox entry reads %r; the send can no longer be taken back" % (
                first, (r.rows(CAPSULE) or [{}])[0].get("verb"), entry1)
        r.ctl.click(UNDO_BTN)
        entry = r.wait_for(lambda: r.ctl.core("outbox_entry/0/state"), "cancelled")
        got = r.wait_for(r.surface, S)
        st = r.st()
        return entry1 == "undoable" and entry == "cancelled" and got == S and st.get("text") == WORDS, "first Undo took %r back, the send's note %r came back with the entry %r; the second Undo: entry %r, surface %r, the draft reads %r" % (
            first, send_verb, entry1, entry, got, (st.get("text") or "")[:40])
    r.case("IP-reply-2.undo-twice-after-done", undo_twice)

    def sent_after_window():
        # The send is the engine's, not the screen's: Send leaves the reply screen at once, and the card on the thread says sent once the undo window is over.
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        why = type_words(r)
        if why:
            return None, why
        r.ctl.click(K_SEND)
        if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
            return None, "Send left the surface %r (the root's stack %r)" % (r.surface(), r.st().get("stack"))
        sent = r.wait_ok(lambda: [c for c in card_rows(r) if c.get("state") == "sent"], window + 15.0)
        capsule = r.wait_for(lambda: len(r.rows(CAPSULE)), 0, 5.0)       # the capsule leaves with its window
        return bool(sent) and capsule == 0, "the reply screen is gone (surface %r); after the %s s window the card says %s" % (
            r.surface(), window, [c.get("state") for c in card_rows(r)])
    r.case("IP-reply-2.sent-after-window", sent_after_window)
    r.case("IP-reply-2.reopen-at-once", reopen_at_once)
    def hold_capsule():
        # The test door that holds the reply's Undo capsule for a picture (`iphone-reply.test-hold-undo`): after the click the window starts a day ahead, so the capsule is
        # still up when the real window (10 s) has long ended; a real send without the door is unchanged (the cases above).
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        why = type_words(r)
        if why:
            return None, why
        r.ctl.click(K_SEND)
        if r.wait_for(r.surface, "iphone-thread") != "iphone-thread":
            return None, "Send left the surface %r" % r.surface()
        try:
            r.ctl.click(S + ".test-hold-undo")
        except Unreadable as e:
            return None, "the door is not there (%s): it exists on test copies only" % e
        r.wait_for(lambda: len(r.rows("iphone-frame.undo")), 0, window + 3.0)      # read all through the real window and three seconds past it: a capsule that is not held goes
        rows = r.rows("iphone-frame.undo")
        return len(rows) == 1 and rows[0].get("outline", 0) > 0.9, "after the door and %s s (the engine's window is %s s) the frame's capsule rows %d, outline %s" % (
            window + 3.0, window, len(rows), rows[0].get("outline") if rows else None)
    r.case("IP-reply-2.hold-capsule-door", hold_capsule)
    r.case("IP-reply-2.camera-door", lambda: camera_door(r))
    r.case("IP-reply-2.each-tool-by-its-id", lambda: each_tool_by_its_id(r, lang))
    r.case("IP-reply-2.opened-by-voice", lambda: opened_by_voice(r))
    r.case("IP-reply-2.focus-follows-the-field", focus_follows)
    r.case("IP-reply-2.reply-swipe-lands-on-the-mail", lambda: reply_swipe(r)[0])
    r.case("IP-reply-2.reply-swipe-keeps-the-words", lambda: reply_swipe(r)[1])


def scenario_drafts(r, lang):
    first, second = "First draft words", "Second draft words"
    ready = fresh(r)
    if ready:
        r.ctl.send("fixture", "second-draft", first)
        r.ctl.send("fixture", "second-draft", second)

    def newest():
        if not ready:
            return None, "could not open the mail"
        d = r.wait_ok(lambda: drafts_row(r).get("saved") == 2 and drafts_row(r))
        return bool(d) and d.get("cards") == 1 and d.get("lines", "").startswith(second), "saved %s, cards %s, the card's lines %r" % (
            drafts_row(r).get("saved"), drafts_row(r).get("cards"), drafts_row(r).get("lines", "")[:30])
    r.case("IP-reply-3.one-card-newest", newest)

    def kept_card():
        if not ready:
            return None, "could not open the mail"
        d = r.wait_ok(lambda: drafts_row(r).get("cards") == 1 and drafts_row(r))
        if not d:
            return None, "no draft card"
        kept = d.get("kept", "")
        return on_scale(r, re.fullmatch(r"\d{2}:\d{2}", kept) is not None and d.get("acts_fit") is True, "the card says kept %r (24-hour, as the mail lines); its acts fit the card: %s (the farthest act ends at %s, the card's content at %s)" % (kept, d.get("acts_fit"), d.get("acts_end"), d.get("content_end")), only=re.fullmatch(r"\d{2}:\d{2}", kept) is not None)
    r.case("IP-reply-3.kept-card-time-and-fit", kept_card)

    def beside():
        if not open_reply(r):
            return False, "the reply did not open"
        d = drafts_row(r)
        return d.get("cards") == 0 and text_of(r).startswith(second), "cards beside the open reply: %s; the reply continues the newest: %r" % (d.get("cards"), text_of(r)[:30])
    r.case("IP-reply-3.none-beside-open", beside)

    def resend():
        saved = "Saved reply words"
        if not fresh(r):
            return None, "could not open the mail"
        r.ctl.send("fixture", "second-draft", saved)
        if not open_reply(r) or not text_of(r).startswith(saved):
            return False, "the reply did not continue the saved draft: %r" % text_of(r)[:30]
        r.ctl.send("fixture", "fail-next", FAIL_OP, REASON, CODE)
        r.ctl.click(K_SEND)
        failed = r.wait_ok(lambda: [c for c in card_rows(r) if c.get("state") == "failed"])
        if not failed:
            return None, "the send did not fail"
        r.ctl.click(failed[0]["continue"])
        if r.wait_for(r.surface, S) != S or not text_of(r).startswith(saved):
            return False, "Edit on the failed reply: surface %r, text %r" % (r.surface(), text_of(r)[:30])
        why = click_key(r, K_SEND, S)      # the reply came back from the thread: its keys are the frame's again only once its card has handed over
        if why:
            return None, why
        r.wait_for(r.surface, "iphone-thread")
        cards = r.wait_ok(lambda: [c for c in card_rows(r) if c.get("state") in ("waiting", "sending", "sent")])
        everything = card_rows(r)
        d = drafts_row(r)
        ok = len(everything) == 1 and len(cards) == 1 and cards[0].get("text", "").startswith(saved) and d.get("cards") == 0
        return ok, "the thread shows %d mail card(s) (%d not refused), %s draft card(s)" % (len(everything), len(cards), d.get("cards"))
    r.case("IP-reply-3.after-resend-once", resend)


def scenario_not_sent(r, lang):
    strings = catalogue()
    card = failed_card(r, lang)

    def acts():
        if not card:
            return nocard(r) if getattr(r, "typing_lost", "") else (None, "no refused card: the fixture's send failure did not show one [%s]" % getattr(r, "diag", ""))
        want = {"send_now_word": word("Send now", lang, strings), "continue_word": word("Continue draft", lang, strings), "discard_word": word("Discard draft", lang, strings)}
        got = {k: card.get(k) for k in want}
        ids = [card.get(k) for k in ("send_now", "continue", "discard", "details")]
        fits = card.get("acts_fit") is True       # the key line ends inside its card (wrapped under the first keys when it does not fit one line)
        return on_scale(r, got == want and all(ids) and fits and card.get("title") == word("Not sent", lang, strings), "title %r, act words %s, ids %s, acts fit their card: %s (the farthest act ends at %s, the card's content at %s)" % (card.get("title"), got, ids, fits, card.get("acts_end"), card.get("content_end")), only=(got == want and all(ids) and card.get("title") == word("Not sent", lang, strings)))
    r.case("IP-reply-4.acts", acts)

    def catalogue_sentence():
        if not card:
            return nocard(r)
        text = card.get("sentence", "")
        engine = card.get("engine_words", "")
        refused = word("%@'s server refused the send. The text stays here as a draft.", lang, strings)
        ok = bool(template_regex(refused).match(text)) and REASON not in text and CODE not in text and REASON in engine
        return ok, "sentence %r (the catalogue's %r), the engine's words kept apart: %r" % (text, refused, engine)
    r.case("IP-reply-4.sentence-catalogue", catalogue_sentence)

    def language():
        if not card:
            return nocard(r)
        text = card.get("sentence", "")
        english = word("%@'s server refused the send. The text stays here as a draft.", "en", strings)
        mine = word("%@'s server refused the send. The text stays here as a draft.", lang, strings)
        if lang != "en" and mine == english:
            return None, "the catalogue has no %s text for this sentence" % lang
        wrong = lang != "en" and bool(template_regex(english).match(text))
        return bool(template_regex(mine).match(text)) and not wrong, "language %s: the sentence is %r" % (lang, text)
    r.case("IP-reply-4.sentence-language", language)

    def continue_draft():
        c = card if card else None
        if not c:
            return nocard(r)
        r.ctl.click(c["continue"])
        if r.wait_for(r.surface, S) != S:
            return False, "Continue draft left the surface %r" % r.surface()
        t = text_of(r)
        return t.startswith(WORDS), "the reply holds %r after Continue draft" % t[:40]
    r.case("IP-reply-4.continue-keeps-words", continue_draft)

    def details():
        c = failed_card(r, lang)
        if not c:
            return nocard(r)
        row = r.wait_ok(lambda: r.rows(c["details"]))       # the row the picture runner waits on: served while the card is refused
        r.ctl.click(c["details"])
        opened = r.wait_for(lambda: [x for x in card_rows(r) if x.get("state") == "failed"][0].get("details_open"), True)
        return opened is True and bool(row) and REASON in c.get("engine_words", ""), "Details row served %s; after Details: open=%s, the engine's words %r" % (bool(row), opened, c.get("engine_words"))
    r.case("IP-reply-4.details", details)

    def screen_details():
        # The in-screen refusal (QuickReplyModel.send: CoreError.Invalid with a field the app has a sentence for): the test engine must offer the verb below.
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        r.ctl.type(WORDS)
        r.wait_for(lambda: text_of(r), WORDS)
        try:
            resp = r.ctl.send("fixture", "send-refuse-field", "reply_to_thread_id", REASON)
        except Exception as e:
            return None, "the test engine has no verb `%s` (%s: %s)" % (MISSING_VERB, type(e).__name__, e)
        if isinstance(resp, dict) and (resp.get("ok") is False or resp.get("error")):
            return None, "the test engine has no verb `%s` (answer %r)" % (MISSING_VERB, resp)
        r.ctl.click(K_SEND)
        r.wait_ok(lambda: r.st().get("failure"))
        s0 = r.st()
        want = word("This reply cannot be linked to its conversation yet.", lang, strings)
        r.ctl.click(S + ".line.details")
        opened = r.wait_for(lambda: r.st().get("details_open"), True)
        ok = r.surface() == S and s0.get("failure") == want and REASON in s0.get("failure_details", "") and opened is True
        return ok, "the screen says %r (wanted %r), the engine's words %r kept apart, Details open: %s" % (s0.get("failure"), want, s0.get("failure_details"), opened)
    r.case("IP-reply-4.screen-details", screen_details)

    def retry_absent():
        if not card:
            return nocard(r)
        return card.get("retry_line") == "" and not card.get("retry_at_ms"), "a refusal with no retry time: line %r, retry_at_ms %r" % (card.get("retry_line"), card.get("retry_at_ms"))
    r.case("IP-reply-4.retry-line-absent", retry_absent)

    def retry_time(ahead=600, hours=False):
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        r.ctl.type(WORDS)
        if r.wait_for(lambda: text_of(r), WORDS) != WORDS:
            return False, "the typed words did not land: " + typing_state(r)
        at = int((time.time() + ahead) * 1000)
        try:
            resp = r.ctl.send("fixture", "send-retry-at", str(at))
        except Exception as e:
            return None, "the test engine has no verb `%s` (%s: %s)" % (RETRY_VERB, type(e).__name__, e)
        if isinstance(resp, dict) and (resp.get("ok") is False or resp.get("error")):
            return None, "the test engine has no verb `%s` (answer %r)" % (RETRY_VERB, resp)
        r.ctl.send("fixture", "fail-next", FAIL_OP, REASON, CODE)
        try:
            r.ctl.click(K_SEND)
        except Unreadable as e:
            s = r.st()
            return None, "Send did nothing: %s (phase %r, text %r, can_send %s, failure %r, mic %r, surface %r)" % (e, s.get("phase"), s.get("text"), s.get("can_send"), s.get("failure"), s.get("mic"), r.surface())
        rows = r.wait_ok(lambda: [c for c in card_rows(r) if c.get("state") == "failed"])
        if not rows:
            return nocard(r)
        got = rows[0].get("retry_line", "")
        want = word("Whoosh tries again at %@.", lang, strings).replace("%@", datetime.datetime.fromtimestamp(rows[0].get("retry_at_ms", 0) / 1000).strftime("%H:%M"))
        cap = rows[0].get("retry_caption", "")
        minutes = word("Trying again in %@ min", lang).replace("%@", "10")      # ten minutes ahead: minutes, never "600 s"
        if hours:      # beyond two hours the head has no countdown: the line says when
            return bool(rows[0].get("retry_at_ms")) and got == want and cap == "", "three hours ahead: the head's countdown %r (wanted none), the line reads %r (wanted %r)" % (cap, got, want)
        # inside two hours the head says when ("Trying again in 10 min"): the line is not said a second time
        return bool(rows[0].get("retry_at_ms")) and got == "" and cap == minutes, "caption %r (wanted %r); the time is said once: the line reads %r (wanted none)" % (cap, minutes, got)
    r.case("IP-reply-4.retry-line-time", retry_time)
    r.case("IP-reply-4.retry-line-far", lambda: retry_time(3 * 3600, True))

    def discard():
        c = failed_card(r, lang)
        if not c:
            return nocard(r)
        r.ctl.click(c["discard"])
        gone = r.wait_ok(lambda: not [x for x in card_rows(r) if x.get("state") == "failed"] and r.ctl.core("outbox_entry/0/state") == "cancelled")
        return bool(gone), "after Discard draft: refused cards %d, outbox entry %r" % (len([x for x in card_rows(r) if x.get("state") == "failed"]), r.ctl.core("outbox_entry/0/state"))
    r.case("IP-reply-4.discard", discard)

    def send_now():
        c = failed_card(r, lang)
        if not c:
            return nocard(r)
        r.ctl.click(c["send_now"])
        waiting = r.wait_ok(lambda: [x for x in card_rows(r) if x.get("state") == "waiting"])
        return bool(waiting) and not [x for x in card_rows(r) if x.get("state") == "failed"], "after Send now: waiting cards %d, refused cards %d" % (
            len(waiting), len([x for x in card_rows(r) if x.get("state") == "failed"]))
    r.case("IP-reply-4.send-now", send_now)


def scenario_permission(r, lang):
    ready = fresh(r) and open_reply(r)

    def before():
        if not ready:
            return None, "could not open the reply"
        rows = r.rows(DICT)
        if not rows:       # the row is served for an open reply: a reply not yet open (not drawn) says nothing about the microphone
            return None, "no dictate row: the reply is not open yet"
        d = rows[0]
        return d.get("taps") == 0 and d.get("state") == "idle", "at the opening: taps %s, microphone %r" % (d.get("taps"), d.get("state"))
    r.case("IP-reply-5.no-ask-before-tap", before)

    def after():
        if not ready:
            return None, "could not open the reply"
        r.ctl.click(K_MIC)
        if not r.rows(DICT):
            return None, "no dictate row: the reply is not open"
        d = r.wait_ok(lambda: (r.rows(DICT) or [{}])[0].get("taps") == 1 and (r.rows(DICT) or [{}])[0])
        return bool(d) and d.get("state") in ("downloading", "listening"), "after the tap: taps %s, microphone %r" % ((d or {}).get("taps"), (d or {}).get("state"))
    r.case("IP-reply-5.asked-by-the-tap", after)


def scenario_controls(r, lang):
    ready = fresh(r) and open_reply(r)
    if ready:
        r.ctl.click(S + ".header.toggle")
        r.wait_for(lambda: r.st().get("header_open"), True)

    def fields():
        if not ready:
            return None, "could not open the reply"
        r.ctl.click(S + ".cc")
        r.ctl.type("karen@linea-supply-example.com")
        cc = r.wait_for(lambda: r.st().get("cc"), "karen@linea-supply-example.com")
        r.ctl.click(S + ".subject")
        r.ctl.type(" now")
        subject = r.wait_ok(lambda: r.st().get("subject", "").endswith(" now"))
        return cc == "karen@linea-supply-example.com" and bool(subject), "cc %r, subject %r" % (cc, r.st().get("subject"))
    r.case("IP-reply-6.header-fields", fields)

    def sender():
        if not ready:
            return None, "could not open the reply"
        before = r.st().get("from")
        r.ctl.click(S + ".from")
        opened = r.wait_for(lambda: r.st().get("from_open"), True)
        pick = 0 if before != ACCOUNTS[0]["address"] else 1
        r.ctl.click(S + ".from.%d" % pick)
        after = r.wait_for(lambda: r.st().get("from"), ACCOUNTS[pick]["address"])
        return opened is True and after == ACCOUNTS[pick]["address"] and r.st().get("from_open") is False, "From %r -> %r (wanted %r), list opened %s, closed after the pick: %s" % (
            before, after, ACCOUNTS[pick]["address"], opened, r.st().get("from_open") is False)
    r.case("IP-reply-6.from", sender)

    def chip():
        if not ready:
            return None, "could not open the reply"
        r.ctl.click(S + ".to.chip.0.remove")
        gone = r.wait_for(lambda: r.st().get("to"), [])
        return gone == [], "the To line after the chip's ×: %s" % gone
    r.case("IP-reply-6.to-chip", chip)

    def reset_clean():
        # The worst leftover a check can reach: the reply open, header opened, words typed, the microphone running. `fixture reset` must clear it all and the
        # next door must answer.
        if not (fresh(r) and open_reply(r)):
            return None, "could not open the reply"
        r.ctl.click(S + ".header.toggle")
        r.ctl.type(WORDS)
        r.ctl.send("fixture", "speech-model", "ready")
        r.ctl.click(K_MIC)
        r.wait_for(lambda: r.st().get("mic"), "listening")        # the tap starts its session a moment later: the reset must meet a running one
        r.ctl.send("fixture", "reset")
        if r.wait_for(r.surface, "iphone-inbox") != "iphone-inbox":
            return False, "after the reset the surface is %r (the root's stack %r)" % (r.surface(), r.st().get("stack"))
        s = r.st()
        clean = s.get("is_open") is False and s.get("text") == "" and s.get("header_open") is False and s.get("quoted_open") is False \
            and s.get("mic") == "idle" and not s.get("mic_taps")
        r.ctl.click("iphone-inbox.list.row.0")
        answers = r.wait_for(r.surface, "iphone-thread") == "iphone-thread"
        return clean and answers, "after the reset: open %s, text %r, header open %s, quote open %s, mic %r, taps %s; the first row opens the mail: %s" % (
            s.get("is_open"), s.get("text"), s.get("header_open"), s.get("quoted_open"), s.get("mic"), s.get("mic_taps"), answers)
    r.case("IP-reply-6.reset-clears", reset_clean)


def judge(ctl, clock, env, folder=FOLDER, patch=PATCH, welcome_left=None, tree=ROOT):
    r = Run(ctl, clock)
    source_cases(r, folder, patch, tree)
    if ctl is None:
        r.cases.append(("IP-reply-driven", "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)"))
        return r.cases
    landed = welcome_left(ctl) if welcome_left else ctl.uistate().get("surface")
    if landed == WELCOME:
        r.cases.append(("IP-reply-driven", "NOT JUDGED", REMEDY_WELCOME))
        return r.cases
    lang = lang_of(env)
    for scenario in (scenario_open, scenario_send, scenario_drafts, scenario_not_sent, scenario_permission, scenario_controls):
        try:
            scenario(r, lang)
        except Exception as e:      # an app that stops answering (a frozen socket) ends the scenario with a verdict naming the failing call, never a traceback: the run still ends with its line
            r.cases.append((scenario.__name__ + ".stopped", "NOT JUDGED", "the app did not answer: %s: %s" % (type(e).__name__, e)))
    return r.cases


def report(cases):
    for cid, verdict, detail in cases:
        print("%-40s %-10s %s" % (cid, verdict, detail))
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


# ---------------------------------------------------------------- fixture constants (lazy: the selftest and the run read the same files)
from lib.fixture import FX, MSG, ACCOUNT, const                 # noqa: E402

R1 = MSG["msg-01"]
THREAD = FX["open_thread"]
THREAD_ACCOUNT = ACCOUNT[THREAD["account"]]
ACCOUNTS = list(ACCOUNT.values())


# ---------------------------------------------------------------- the selftest: a stand-in phone written from the acceptance, never from the app
class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class FakeCtl:
    """A phone as the acceptance describes it (docs/lanes/iphone-plan.json ux-reply; SPEC A144, A165, A169; docs/PRD.md:30). `mut` names the broken copies."""
    instant = True

    def __init__(self, mut=(), lang="en", skip=None, strings=None, column=False):
        self.mut, self.lang, self.skip, self.strings, self.column = set(mut), lang, skip, strings or catalogue(), column
        self.reset()

    def has(self, name):
        return name in self.mut

    def _quote(self):
        """(quote_top, quote_bottom, view_foot). A phone with the keyboard up: the page is taller than its visible part, the folded card stands from the foot on (absent) and a
        scroll brings it in. The closed Duo with no keyboard: the page fits, the card stands whole above the foot (the device run of 831090e10 read 376.7 to 415.2 against 636.0)."""
        if self.column:
            if self.has("fits-card-leaves") and self.scrolled:
                return 640.0, 678.5, 636.0      # a broken copy: the scroll act with nothing to scroll carries the whole card under the foot
            return 376.7, 415.2, 636.0
        return (400.0 if (self.has("quote-sliver") or self.scrolled) else 460.0), (470.0 if self.has("quote-sliver") else 444.0 if self.scrolled else 504.0), 455.0

    def reset(self):
        self.surface, self.q_open, self.text, self.sent_words = "iphone-inbox", False, "", ""
        self.add_open, self.done_note, self.done_cleared = False, False, False
        self.scrolled = False
        self.hold_undo = False
        self.ai = {"phase": "idle", "mark": "", "text": "", "writes": 0}
        self.header_open, self.quoted_open, self.to, self.cc, self.from_i = False, self.has("quote-open-at-start"), [R1["sender"]], "", 0
        self.subject, self.from_open, self.focus = "Re: " + THREAD["subject"], False, ""
        self.mic, self.model, self.taps, self.heard = "idle", "missing", 0, ""
        self.dl_end, self.wish = None, False      # the rig's stand-in download (PhoneSpeech.fetch: 5 steps of 250 ms) and the wish to listen when it ends
        self.drafts, self.open_draft, self.entries, self.armed, self.reads = [], None, [], None, 0
        self.presentation = "full"
        self.retry_at = None
        self.focused = ""
        self.speech_failed = False
        self.field_refuse, self.failure, self.failure_details, self.line_details = None, "", "", False

    # -- the verbs
    def send(self, verb, *args):
        if self.skip and self.skip(verb, args, self):
            return {"ok": True}
        if verb == "fixture":
            if args[0] == "reset":
                if not (self.has("reset-keeps-state") and self.mic == "listening" and self.header_open):    # the broken copy keeps what the microphone left
                    self.reset()
            elif args[0] == "speech-model" and args[1] == "failed":
                if self.has("speech-verb-missing"):
                    raise_unreadable("unknown fixture verb speech-model failed")
                self.model, self.speech_failed = "failed", True
                self.dl_end, self.wish = None, False      # the verb cancels a running download (PhoneSpeech.rigSet)
            elif args[0] == "speech-model":
                self.model = args[1]
                self.dl_end, self.wish = None, False
            elif args[0] == "speak":
                self.heard = " ".join(args[1:])
            elif args[0] == "second-draft":
                self.drafts.append({"id": "d%d" % len(self.drafts), "text": " ".join(args[1:])})
            elif args[0] == "send-refuse-field":
                if self.has("send-refuse-verb-missing"):
                    raise_unreadable("unknown fixture verb send-refuse-field")
                self.field_refuse = " ".join(args[2:])
            elif args[0] == "send-retry-at":
                if self.has("retry-verb-missing"):
                    raise_unreadable("unknown fixture verb send-retry-at")
                self.retry_at = int(args[1])
            elif args[0] == "fail-next" and args[1] == "quick-send":    # any other op is a fault the plain reply never takes
                self.armed = (" ".join(args[2:-2]), " ".join(args[-2:]))
        return {"ok": True}

    def type(self, text):
        if self.skip and self.skip("type", text, self):
            return {"ok": True}
        if self.focus == "cc" and not self.has("cc-typed-nowhere"):
            self.cc += text
        elif self.focus == "subject":
            self.subject += text
        elif self.focus == "change":
            self.ai["change"] = text
        elif self.focus == "instruction":
            self.ai["instruction"] = text
        elif self.q_open and not self.has("typing-lost"):
            self.text += text
        return {"ok": True}

    def key(self, chord):
        return {"ok": True}

    def click(self, ax):
        if self.skip and self.skip("click", ax, self):
            return {"ok": True}
        if ax.startswith("iphone-thread.key.") and self.surface == "iphone-thread" and getattr(self, "thr_reads", 0) < 3:
            raise_unreadable("click %s: nothing to click" % ax)      # the card has not closed: the mail's keys have no doors yet
        if ax.startswith(S + ".key.") and self.surface == S and getattr(self, "hand_reads", 0) < 3:
            raise_unreadable("click %s: nothing to click" % ax)      # the card has not arrived: the reply's keys have no doors yet
        if ax == "iphone-inbox.list.row.0":
            self.surface = "iphone-thread"
        elif ax == "iphone-thread.reply":
            self._open()
        elif ax == K_CANCEL:
            self._cancel()
        elif ax == S + ".test.back-asked":   # unit KS1-D: the back on the reply is its Cancel
            if self.surface != S:
                raise_unreadable("click %s: nothing to click" % ax)
            if self.has("reply-swipe-takes-the-mail"):
                self._cancel()
                self.surface = "iphone-inbox"      # the mail's page popped with the reply: the list on top (s844)
            elif self.has("reply-swipe-loses-the-words"):
                self.q_open, self.surface, self.text, self.open_draft = False, "iphone-thread", "", None
            else:
                self._cancel()
        elif ax == "iphone-thread.key.way-out" or ax == "iphone-thread.key.mark-done":
            if ax == "iphone-thread.key.way-out" and self.column:
                raise_unreadable("click %s: nothing to click" % ax)      # the column's Done has the frame's own id
            if self.surface == "iphone-thread":
                if self.column:
                    self.done_note = True      # the Duo's open mail moves on to the next mail: the person stays in a mail
                else:
                    self.surface, self.done_note = "iphone-inbox", True
        elif ax == "iphone-thread.back":
            if self.surface == "iphone-thread":
                self.surface = "iphone-inbox"
        elif ax == S + ".test-hold-undo":
            if not self.has("hold-door-dead") and any(e["state"] == "undoable" for e in self.entries):
                self.hold_undo = True
        elif ax == S + ".test-scroll":
            if self.column and not self.has("fits-card-leaves"):
                pass      # the page fits its visible part (the closed Duo, no keyboard): the scroll has nowhere to go, the offset stays 0 and `scrolled` stays false (device run of 831090e10)
            elif not self.has("quote-unreachable"):
                self.scrolled = True
        elif ax == S + ".by-voice":
            self._open()
            if not self.has("voice-opens-only"):
                self._mic()
        elif ax == S + ".router-back":
            if self.surface == S:
                if not self.has("drop-keeps-listening"):
                    self.mic = "idle"
                if self.text.strip() and not self.has("drop-loses-draft"):
                    self.drafts.append({"id": "d%d" % len(self.drafts), "text": self.text})
                self.q_open, self.surface, self.text, self.open_draft = False, "iphone-thread", "", None
        elif ax == K_SEND:
            self._send()
        elif ax == K_ATTACH:
            if self.q_open:
                if self.has("attach-id-starts-mic"):
                    self._mic()
                else:
                    self.surface, self.add_open = "iphone-composer", True
        elif ax == K_CAMERA:
            if self.q_open and not self.has("camera-dead"):
                self.surface, self.add_open = "iphone-composer", True
        elif ax == K_WRITE:
            self.ai["phase"] = "asking"
        elif ax == S + ".ai.instruction":
            self.focus = "instruction"
        elif ax == S + ".ai.write":
            self._write()
        elif ax == S + ".ai.change":
            self.focus = "change"
        elif ax == S + ".ai.change.send":
            if not self.has("ai-change-dead"):
                self.ai["writes"] += 1
        elif ax == S + ".ai.discard":
            if not self.has("ai-discard-keeps"):
                self.ai.update({"mark": "", "text": "", "phase": "idle"})
                self.text = ""
        elif ax == K_MIC:
            self._mic()
        elif ax == S + ".dictate.stop":
            self._stop()
        elif ax == S + ".header.toggle":
            if not self.has("header-stays-closed"):
                self.header_open = not self.header_open
                self.toggles = getattr(self, "toggles", 0) + 1
        elif ax == S + ".quoted.toggle":
            if not self.has("quote-toggle-dead"):
                self.quoted_open = not self.quoted_open
        elif ax == S + ".cc":
            self.focus = "cc"
        elif ax == S + ".subject":
            self.focus = "subject"
        elif ax == S + ".from":
            self.from_open = not self.from_open
        elif ax.startswith(S + ".from."):
            if not self.has("from-pick-dead"):
                self.from_i = int(ax.rsplit(".", 1)[1])
            self.from_open = False
        elif ax == S + ".to.chip.0.remove":
            if not self.has("chip-remove-dead"):
                self.to = []
        elif ax == S + ".line.details":
            if not self.has("details-line-dead") and self.failure:
                self.line_details = not self.line_details
        elif ax == UNDO_BTN:
            self._undo()
        elif ax.startswith(S + ".card.out."):
            self._card_act(ax)
        else:
            raise_unreadable("click %s: nothing to click" % ax)
        return {"ok": True}

    # -- what the acts do
    def _thread_keys(self, rows):
        """The open mail's keys as the closed Duo's column draws them (device log of 56facdf42): Back, Mark done and the field, the Done under an id of the frame's own: the check reads that id from
        the served keys by the act's word and never types it. The phone's mail keeps `iphone-thread.key.way-out`."""
        if self.surface == "iphone-thread" and self.column:
            if self.has("column-act-undo"):
                rows[0]["keys"] = ["iphone-thread.key.back", "iphone-thread.key.act", "iphone-thread.key.field"]
                rows[0]["words"] = ["Back", "Undo", "Reply to Linea Supply…"]
            else:
                rows[0]["keys"] = ["iphone-thread.key.back", "iphone-thread.key.mark-done", "iphone-thread.key.field"]
                rows[0]["words"] = ["Back", "Mark done", "Reply to Linea Supply…"]
        return rows

    def _foot_of(self):
        """The screen whose keys the frame's foot carries: the previous screen's until its card has handed over, both ways."""
        if self.surface == S:
            return S if self._handed() else "iphone-thread"
        if self.surface == "iphone-thread":
            self.thr_reads = getattr(self, "thr_reads", 0) + 1
            return "iphone-thread" if self.thr_reads >= 3 else S
        self.thr_reads = 0
        return self.surface

    def _handed(self):
        """The frame hands the foot to the reply after a few reads (the card arrives): the reply's key doors exist only from then on, as on the device (root/frame 06b14bac9)."""
        if self.surface != S:
            return True
        self.hand_reads = getattr(self, "hand_reads", 0) + 1
        return self.hand_reads >= 3 and not self.has("foot-never-handed")

    def _open(self):
        self.hand_reads = 0
        if self.has("field-opens-nothing"):
            return
        self.surface = S
        self.focused = "body"
        self.opens = getattr(self, "opens", 0) + 1
        if self.has("open-only-on-appear") and self.opens > 1:
            self.q_open = False          # the same route pushed again: no first frame, so nothing opens the reply
            return
        if not self.q_open:
            self.q_open = True
            newest = self.drafts[-1] if self.drafts else None
            self.text, self.open_draft = (newest["text"], newest["id"]) if newest else ("", None)
        self.presentation = "sheet" if self.has("reply-as-sheet") else "full"
        if self.has("permission-at-open"):
            self.taps = 1
        if self.has("quote-open-at-start"):
            self.quoted_open = True

    def _cancel(self):
        if self.mic == "downloading" and self.has("cancel-keeps-download-wish"):
            return      # today's app: the reset finds an idle controller, the wish stays, the download's end begins listening
        if self.mic in ("listening", "downloading"):
            self.wish = False      # the download goes on; no listening when it ends
            self.mic = "idle"
            return
        if self.text.strip() and not self.has("cancel-loses-words"):
            if self.open_draft:
                next(d for d in self.drafts if d["id"] == self.open_draft)["text"] = self.text
            else:
                self.drafts.append({"id": "d%d" % len(self.drafts), "text": self.text})
        self.q_open, self.surface, self.text, self.open_draft = False, "iphone-thread", "", None
        if not self.has("cancel-keeps-focus"):
            self.focused = ""

    def _signature(self):
        return "\n\nBest,\nAssem"

    def _send(self):
        if self.mic in ("listening", "cleaning"):
            self._stop()
            return
        if not self.text.strip():
            return
        if self.field_refuse is not None:
            self.failure = word("This reply cannot be linked to its conversation yet.", self.lang, self.strings)
            self.failure_details, self.field_refuse = self.field_refuse, None
            return
        failed = self.armed is not None
        entry = {"id": len(self.entries), "read0": self.reads, "text": self.text + self._signature(), "state": "failed" if failed else "undoable", "armed": self.armed, "retry": self.retry_at if failed else None}
        self.armed, self.retry_at = None, None
        self.entries.append(entry)
        if self.open_draft and not self.has("draft-kept-after-send"):
            self.drafts = [d for d in self.drafts if d["id"] != self.open_draft]
        self.q_open, self.open_draft, self.surface, self.sent_words, self.text = False, None, "iphone-thread", entry["text"], ""
        if not self.has("focus-kept-on-send"):
            self.focused = ""

    def _write(self):
        self.ai.update({"phase": "ready", "text": "Thanks Karen. Twelve thousand units work for us.", "mark": "" if self.has("ai-draft-unmarked") else word("AI draft", self.lang, self.strings)})
        if self.has("ai-draft-empty"):
            self.ai.update({"phase": "idle", "text": "", "mark": ""})
        else:
            self.text = self.ai["text"]
        self.ai["writes"] += 1

    def _mic(self):
        if self.has("dictation-state-missing"):
            return
        if not self.has("permission-never-asked"):
            self.taps += 1
        if self.model == "failed":
            self.model, self.speech_failed = "missing", False       # a tap on a failed download is the retry: the sentence goes
            self.mic = "downloading"
            self._download()
            return
        self.mic = "listening" if self.model == "ready" else "downloading"
        if self.mic == "downloading":
            self._download()

    def _download(self):
        self.wish = True
        if self.dl_end is None and getattr(self, "clock", None) is not None:
            self.dl_end, self.model = self.clock.t + 1.25, "downloading"      # the dictate row's model reads downloading until it ends (ReplyPhoneProbe.swift:96)

    def _tick(self):
        if self.dl_end is not None and self.clock.t >= self.dl_end:
            self.dl_end, self.model = None, "ready"
            if self.wish:
                self.wish, self.mic = False, "listening"

    def _stop(self):
        if self.mic != "listening":
            return
        self.mic = "text"
        if not self.has("dictation-words-lost"):
            self.text = (self.text + " " + self.heard).strip()

    def _undo(self):
        if self.done_note:                  # the stack: the newest act (the Done) goes first
            self.done_note, self.done_cleared = False, True
            return
        entry = next((e for e in reversed(self.entries) if e["state"] == "undoable"), None)
        if self.has("mail-leaves-on-undo") or not entry:
            return
        if not self.has("undo-leaves-the-send"):
            entry["state"] = "cancelled"
        sent = entry["text"][: -len(self._signature())]
        if self.has("undo-from-the-list-stays") and self.surface == "iphone-inbox":
            return                      # the send is taken back, the person is not brought to the reply
        self.q_open, self.surface = True, S
        self.text = "" if self.has("undo-clears-draft") else (re.sub(r"[^\x00-\x7f]", "", sent) if self.has("undo-strips-accents") else sent)

    def _card_act(self, ax):
        m = re.match(re.escape(S) + r"\.card\.out\.(\d+)\.(send-now|continue|discard|details|undo)$", ax)
        if not m:
            raise_unreadable("click %s: nothing to click" % ax)
        live = [e for e in self.entries if e["state"] != "cancelled"]
        i, act = int(m.group(1)), m.group(2)
        if i >= len(live):
            raise_unreadable("click %s: no such card" % ax)
        e = live[i]
        if act == "continue":
            if not self.has("mail-twice"):
                e["state"] = "cancelled"
            self.q_open, self.surface, self.hand_reads = True, S, 0
            self.text = "" if self.has("continue-empty") else e["text"][: -len(self._signature())]
        elif act == "details":
            if not self.has("details-dead"):
                e["details"] = not e.get("details", False)
        elif act == "discard":
            if not self.has("discard-keeps-card"):
                e["state"] = "cancelled"
        elif act == "send-now":
            if not self.has("send-now-dead"):
                e["state"] = "cancelled"
                self.entries.append({"id": len(self.entries), "text": e["text"], "state": "undoable", "armed": None})

    # -- the reads
    def uistate(self):
        self._tick()
        return {"surface": self.surface}

    def core(self, path):
        m = re.match(r"outbox_entry/(\d+)/state", path)
        if m and int(m.group(1)) < len(self.entries):
            return self.entries[int(m.group(1))]["state"]
        raise_unreadable("core %s: not modelled" % path)

    def rows(self, ax):
        self._tick()
        self.reads += 1
        if self.has("capsule-spins") and any(e["state"] == "undoable" for e in self.entries) and getattr(self, "clock", None) is not None:
            self.clock.t += 2.0                      # the main thread is in a layout loop: every answer takes seconds
        if ax == "iphone-frame.state":
            return self._thread_keys([{"ax": ax, "content_h": 800.0, "origin_y": 0.0, "foot_y": 700.0, "foot_handed": self.surface != S or getattr(self, "hand_reads", 0) >= 2, "foot_keys_of": self._foot_of(), "foot_key_ids": [], "arrangement": "half-fold" if self.has("half-fold") else "stack", "cover_moving": False, "space_h": 874.0, "words": (["Cancel", word("Done" if (self.mic in ("listening", "downloading") and not self.has("column-set-stale")) else "Send", self.lang, self.strings)] if self.column else []), "scale": 0.863 if self.has("scaled-space") else 1.0, "head_y": 0.0, "head_title_y": (38.0 if self.has("scaled-space") else 44.0 if not self.has("column-keeps-back-link") else 73.0), "head_pt": 30.0, "foot_tools": [], "keys": ([k for k in KEY_IDS if ".key.tools." not in k or not self.mic == "listening" or self.has("tools-while-listening") or self.has("half-fold-tools-listening")]) if self.column else []}])
        if ax == "iphone-composer.header":
            return [{"ax": ax, "is_open": self.surface == "iphone-composer", "add_open": self.add_open, "add_door": ("tiles" if self.has("camera-opens-tiles") else "camera") if self.add_open else ""}]
        if ax == S + ".dictate.keys":
            if self.mic != "listening":
                return []
            return [{"ax": ax, "act_word": "Done", "act_symbol": "checkmark", "tools": ([S + ".key.tools.0", S + ".key.tools.1", S + ".key.tools.2"] if self.has("half-fold-tools-listening") else []), "closed_duo": True}]
        if ax == STATE:
            sheet = self.presentation == "sheet"
            top = self.surface == S
            return [{"ax": STATE, "surface": self.surface, "is_open": self.q_open, "on_top": top, "sheet": sheet, "presentation": "sheet" if sheet else ("full" if top else "none"),
                     "drawn_h": 400.0 if sheet else 800.0, "space_h": 800.0, "text": self.text, "phase": "editing" if self.q_open else "closed",
                     "ai_phase": self.ai["phase"], "ai_mark": self.ai["mark"], "ai_text": self.ai["text"], "ai_writes": self.ai["writes"], "ai_passages": 1 if self.ai["text"] else 0,
                     "ai_passages_line": ("1 passages used" if self.has("passages-plural-one") else word("One passage used", self.lang, self.strings)) if self.ai["text"] else "",
                     "mic_failure": "" if (not self.speech_failed or self.has("speech-failure-silent")) else word(SPEECH_KEY, self.lang, self.strings), "title_y": (40.5 if self.column else 120.0) + (8.0 if self.has("header-jumps") and getattr(self, "toggles", 0) >= 2 else 0.0) + (11.0 if self.has("page-moves") and getattr(self, "toggles", 0) >= 2 else 0.0) - (7.0 if self.has("page-moves") and self.mic == "listening" else 0.0), "title_shown": (not self.header_open) or (self.column and not self.has("column-head-hides-open")) or self.has("title-stays-when-open"), "in_column": self.column and not self.has("half-fold-set-nil"), "marks_ms": ("" if self.has("marks-missing") else "init=0.0 body=2.5 editor=6.1 tools=7.0 appear=11.2 begun=12.0 first_frame=28.4 focus=28.6 quoted=29.5"), "tool_pairs": ([] if self.has("half-fold-set-nil") else [S + ".key.tools.%d=%s" % (i, w) for i, w in enumerate([word("Write again" if self.ai["text"] else "Write a draft", self.lang, self.strings), word("Attach a file", self.lang, self.strings), word("Dictate", self.lang, self.strings)][::(-1 if self.has("tool-ids-shifted") else 1)])]), "tool_words": ([] if self.has("half-fold-set-nil") else [word("Write again" if (self.ai["text"] and not self.has("write-key-silent")) else "Write a draft", self.lang, self.strings), word("Attach a file", self.lang, self.strings), word("Dictate", self.lang, self.strings)] if self.column else []), "title_in_head": 44.0 + (8.0 if self.has("header-jumps") and getattr(self, "toggles", 0) >= 2 else 0.0) + (28.0 if self.has("dictation-back-key") and self.mic == "listening" else 0.0), "stop_bottom": (720.0 if self.has("stop-under-bar") else 640.0), "stop_top": 576.0, "quote_top": self._quote()[0], "quote_bottom": self._quote()[1], "view_foot": self._quote()[2], "scrolled": self.scrolled, "caption_bottom": (600.0 if self.has("half-fold-caption-over-stop") else 440.0), "dictation_title_y": 40.5 if self.column and not self.has("dictation-back-key") else 68.5, "dictation_head": ("top-line" if self.has("dictation-back-key") else "pane") if self.column else "top-line", "discard_x": (6.0 if self.has("discard-margin-6") else 14.0) if self.ai["text"] else 0.0, "own_tools": (0 if self.column else 1) + (1 if self.column and self.has("tools-drawn-twice") else 0), "head": ("pane" if self.column and not self.has("column-keeps-back-link") else "top-line"), "header_open": self.header_open, "to": list(self.to), "cc": self.cc, "subject": self.subject,
                     "from": ACCOUNTS[self.from_i]["address"], "from_open": self.from_open, "quoted_open": self.quoted_open, "mic": self.mic, "mic_taps": self.taps, "dictating": self.mic in ("listening", "cleaning", "downloading"), "focused": self.focused, "body_focused": self.focused == "body", "text_len": len(self.text),
                     "failure": self.failure, "failure_details": self.failure_details, "details_open": self.line_details,
                     "stack": ">".join(["iphone-inbox"] + (["iphone-thread"] if self.surface != "iphone-inbox" else []) + ([S] if self.surface == S else []))}]
        dm = re.match(re.escape(S) + r"\.card\.out\.(\d+)\.details$", ax)
        if dm:
            if self.has("details-row-missing"):
                return []
            live = [e for e in self.entries if e["state"] != "cancelled"]
            i = int(dm.group(1))
            return [{"ax": ax, "open": False}] if (self.has("details-row-always") and self.q_open is not None) or (i < len(live) and live[i]["state"] == "failed") else []
        if ax == S + ".speech.line":
            return [{"ax": ax}] if self.speech_failed and not self.has("speech-failure-silent") else []
        if ax == S + ".settled":
            return [] if self.has("settled-row-missing") or not self.q_open else [{"ax": ax}]
        if ax == S + ".dictation.settled":
            return [{"ax": ax}] if self.mic in ("listening", "downloading") and not self.has("settled-row-missing") else []
        if ax == S + ".quoted":
            return [{"ax": ax}] if self.q_open else []
        if ax == DICT:
            return [{"ax": DICT, "speech_language": "English" if self.lang == "en" else "Langue", "speech_note": "" if (self.mic != "listening" or self.has("speech-note-missing")) else word("This iPhone's speech · %@", self.lang, self.strings).replace("%@", "English" if self.lang == "en" else "Langue"), "state": self.mic, "model": self.model, "taps": self.taps, "to": "" if self.has("dictation-empty") else R1["sender"], "quoted": not self.has("dictation-empty")}] if self.q_open else []
        if ax == CAPSULE:
            if self.has("no-capsule"):
                return []
            if self.done_note:
                return [{"ax": CAPSULE, "verb": "Marked done", "sender": R1["sender"], "window_s": 10.0, "sources": 2, "outline": 0.9}]
            if self.has("send-note-lost-after-done") and self.done_cleared:
                return []
            e = next((x for x in reversed(self.entries) if x["state"] == "undoable"), None)
            if not e:
                return []
            if e.get("read0") is not None and self.reads - e["read0"] > 100 and not self.has("countdown-dies-with-screen") and not getattr(self, "hold_undo", False):
                return []                       # the window is over: the capsule leaves with it
            window = const("UNDO_SEND_DEFAULT_S")
            left = max(0.2, window - 0.5 * self.reads * 0.1)
            return [{"ax": CAPSULE, "verb": word("Undo send", self.lang, self.strings), "sender": R1["sender"], "window_s": float(window), "sources": 2, "outline": 1.0 if (self.has("capsule-never-empties") or getattr(self, "hold_undo", False)) else left / window}]
        if ax == CARDS:
            return [] if self.has("no-sent-card") else [self._card_row(i, e) for i, e in enumerate([x for x in self.entries if x["state"] != "cancelled"])]
        if ax == DRAFTS:
            if self.surface not in ("iphone-thread", S):
                return []
            saved = len(self.drafts)
            cards = 0 if not saved else (saved if self.has("two-draft-cards") else (1 if (not self.q_open or self.has("card-beside-open-reply")) else 0))
            newest = self.drafts[-1] if self.drafts else {"text": ""}
            return [{"ax": DRAFTS, "saved": saved, "cards": cards, "lines": newest["text"], "kept": "9:40 AM" if self.has("kept-12h") else "09:40", "acts_fit": not self.has("draft-acts-overflow")}]
        raise_unreadable("rows %s: not modelled" % ax)

    def _card_row(self, i, e):
        base = {"ax": "%s.card.out.%d" % (S, i), "id": e["id"], "text": e["text"], "state": "waiting" if e["state"] == "undoable" else e["state"]}
        if e["state"] == "undoable" and e.get("read0") is not None and self.reads - e["read0"] > 100 and not self.has("countdown-dies-with-screen"):
            base["state"] = "sent"       # the engine hands the mail over when the window ends, whatever screen is up
        if e["state"] != "failed":
            return base
        engine = e["armed"][0] if e["armed"] else REASON
        name = THREAD_ACCOUNT["name"]
        key = "%@'s server refused the send. The text stays here as a draft."
        sentence = word(key, "en" if self.has("sentence-english") else self.lang, self.strings).replace("%@", name)
        if self.has("sentence-is-engine"):
            sentence = engine
        far = e.get("retry") and e["retry"] / 1000.0 - time.time() >= 7200
        shown = far and not self.has("retry-line-missing")
        if self.has("retry-line-twice") and e.get("retry"):
            shown = 1
        if self.has("retry-line-always") and not e.get("retry"):
            shown = 1
        base["retry_at_ms"] = e.get("retry") or 0
        if e.get("retry"):
            left = max(0, int(round(e["retry"] / 1000.0 - time.time())))
            base["retry_caption"] = "" if left >= 7200 else ("Trying again in %d s" % left) if (self.has("retry-in-seconds") or left < 120) else word("Trying again in %@ min", self.lang, self.strings).replace("%@", str((left + 59) // 60))
        else:
            base["retry_caption"] = ""
        base["retry_line"] = word("Whoosh tries again at %@.", self.lang, self.strings).replace("%@", datetime.datetime.fromtimestamp((e.get("retry") or 0) / 1000).strftime("%H:%M")) if shown else ""
        base["details_open"] = bool(e.get("details")); base["acts_fit"] = not self.has("acts-overflow")
        base.update({"title": word("Not sent", self.lang, self.strings), "sentence": sentence, "engine_words": engine + (" " + e["armed"][1] if e["armed"] else ""),
                     "send_now": "%s.card.out.%d.send-now" % (S, i), "continue": "%s.card.out.%d.continue" % (S, i), "discard": "%s.card.out.%d.discard" % (S, i),
                     "details": "%s.card.out.%d.details" % (S, i), "send_now_word": word("Send now", self.lang, self.strings),
                     "continue_word": word("Continue draft", self.lang, self.strings), "discard_word": word("Discard draft", self.lang, self.strings)})
        if self.has("acts-missing"):
            base["continue_word"] = ""
            base["continue"] = ""
        return base

    def close(self):
        pass


class Unreadable(Exception):
    pass


def raise_unreadable(message):
    raise Unreadable(message)


def standin_run(mut=(), lang="en", skip=None, folder=FOLDER, patch=PATCH, welcome=False, tree=None, column=False, details=None):
    column = column or "half-fold" in mut      # the half fold draws the reply's keys outside the screen, as the column does
    ctl = FakeCtl(mut, lang, skip, column=column)
    clock = FakeClock()
    ctl.clock = clock
    res = {}
    for cid, verdict, _ in judge(ctl, clock, {"RIG_APP_ARGS": "-AppleLanguages (%s)" % lang}, folder, patch,
                                 welcome_left=(lambda c: WELCOME) if welcome else (lambda c: c.uistate().get("surface")), tree=tree or STANDIN_TREE):
        res.setdefault(cid, []).append(verdict)
        if details is not None:
            details.setdefault(cid, []).append(_)
    return res


def make_tree():
    """A stand-in for what the openmail part and the lead put in the tree: the registry line, the door, the two mounts."""
    tmp = tempfile.mkdtemp(prefix="replyphone-tree-")
    os.makedirs(os.path.join(tmp, "Sources", "App"))
    os.makedirs(os.path.join(tmp, "Sources", "Features", "ThreadPhone"))
    with open(os.path.join(tmp, "Sources", "App", "FeatureRegistry.swift"), "w", encoding="utf-8") as f:
        f.write("public static let all = [\n    ThreadPhoneFeature.self,\n    ReplyPhoneFeature.self,\n]\n")
    with open(os.path.join(tmp, "Sources", "Features", "ThreadPhone", "ThreadPhoneStandIn.swift"), "w", encoding="utf-8") as f:
        f.write('func reply() { PhoneRouter.shared.openPart("iphone-reply", argument: id) }\nlet a = ReplyPhoneCards(threadId: t, messageId: m)\n')
    os.makedirs(os.path.join(tmp, "Sources", "Resources"))
    with open(os.path.join(tmp, "Sources", "Resources", "Localizable.xcstrings"), "w", encoding="utf-8") as f:
        json.dump({"strings": {k: {"localizations": {"en": {"stringUnit": {"value": k}}}} for k in PATCH_KEYS}}, f)
    return tmp


STANDIN_TREE = make_tree()
atexit.register(shutil.rmtree, STANDIN_TREE, True)


def _tree_edit(rel, old, new):
    def run(folder, patch, tree):
        p = os.path.join(tree, rel)
        with open(p, "w", encoding="utf-8") as f:
            f.write(read(p).replace(old, new))
    return run


# Source mutants: how a copy of the folder (or of the patch) is broken.
def _inject(name, old, new, count=1):
    def run(folder, patch, tree=None):
        p = os.path.join(folder, name)
        t = read(p)
        assert old in t, "%s: %r not found" % (name, old)
        with open(p, "w", encoding="utf-8") as f:
            f.write(t.replace(old, new, count))
    return run


def _append(name, extra):
    def run(folder, patch, tree=None):
        with open(os.path.join(folder, name), "a", encoding="utf-8") as f:
            f.write(extra)
    return run


def _long(folder, patch, tree=None):
    with open(os.path.join(folder, "ReplyPhoneEditor.swift"), "a", encoding="utf-8") as f:
        f.write("// padding\n" * 200)


def _patch_gone_key_missing(folder, patch, tree):
    p = os.path.join(tree, "Sources", "Resources", "Localizable.xcstrings")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"strings": {k: {} for k in PATCH_KEYS[1:]}}, f)


def _patch_gone_no_registry(folder, patch, tree):
    _tree_edit("Sources/App/FeatureRegistry.swift", "ReplyPhoneFeature.self", "Other.self")(folder, patch, tree)


SRC_MUTANTS = {
    "src-sheet": _append("ReplyPhoneScreen.swift", "\nextension ReplyPhoneScreen { func broken() -> some View { Color.clear.sheet(isPresented: .constant(true)) { Color.clear } } }\n"),
    "src-inner-stack": _append("ReplyPhoneScreen.swift", "\nextension ReplyPhoneScreen { func broken() -> some View { NavigationStack() { Color.clear } } }\n"),
    "src-literal-text": _append("ReplyPhoneScreen.swift", '\nextension ReplyPhoneScreen { func broken() -> some View { Text("Reply") } }\n'),
    "src-mic-at-open": _inject("ReplyPhoneScreen.swift", "state.begin(argument, m)", "state.begin(argument, m); state.micTap()"),
    "src-act-without-control": _inject("ReplyPhoneTools.swift", ".whooshAx(ReplyPhoneIds.mic)", ""),
    "src-control-without-act": _append("ReplyPhoneScreen.swift", "\nextension ReplyPhoneScreen { func broken() -> some View { Button(action: {}) { Color.clear }.whooshAx(ReplyPhoneIds.ghost) } }\n"),
    "src-key-id-drift": _inject("ReplyPhoneIds.swift", 'static let send = "iphone-reply.key.act"', 'static let send = "iphone-reply.send"'),
    "src-device-size": _append("ReplyPhoneScreen.swift", "\nlet brokenWidth = UIScreen.main.bounds.width\n"),
    "src-word-missing": _append("ReplyPhoneWords.swift", '\nextension ReplyPhoneWords { static var broken: String { Words.text("Zzz no such key in the catalogue") } }\n'),
    "src-register-two-lines": _inject("ReplyPhoneRegistration.swift", 'surface: "iphone-reply", overlay:', 'surface: "iphone-reply",\n overlay:'),
    "src-file-long": _long,
    "src-patch-gone-key-missing": _patch_gone_key_missing,
    "src-patch-gone-no-registry": _patch_gone_no_registry,
    "src-own-top-row": _inject("ReplyPhoneTools.swift", "PhoneTopLine(surface: ReplyPhoneIds.surface,", "ReplyPhoneOwnTop(surface: ReplyPhoneIds.surface,"),
    "src-tools-glass": _inject("ReplyPhoneTools.swift", ".buttonStyle(PressStyle()).accessibilityLabel(ReplyPhoneWords.send)", ".whooshGlass(in: Circle())\n            .buttonStyle(PressStyle()).accessibilityLabel(ReplyPhoneWords.send)"),
    "src-quote-plain": _inject("ReplyPhoneEditor.swift", ".background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: WhooshRadius.hint, style: .continuous))   // drawing 33", "   // drawing 33"),
    "src-discard-top": _inject("ReplyPhoneTools.swift", "ReplyPhoneIds.aiDiscard", "ReplyPhoneIds.aiChange"),
    "src-quote-capsule": _inject("ReplyPhoneEditor.swift", "cornerRadius: WhooshRadius.hint, style: .continuous))   // drawing 33", "cornerRadius: PhoneMetrics.cardRadius, style: .continuous))   // drawing 33"),
    "src-chip-large": _inject("ReplyPhoneHeader.swift", ".padding(.vertical, WhooshSpacing.s2)   // drawing `.cto`", ".frame(height: PhoneMetrics.segmentHeight)   // drawing `.cto`"),
    "src-note-not-live": _inject("ReplyPhoneDictation.swift", "live: speech.mic != .downloading", "live: false"),
    "src-stop-dark": _inject("ReplyPhoneDictation.swift", "Circle().fill(WhooshSystemHue.danger)", "Circle().fill(WhooshPalette.factNo)"),
    "src-wave-low": _inject("ReplyPhoneDictation.swift", "            wave.padding(", "            Spacer(minLength: 0)\n            wave.padding("),
    "src-dictation-plain-to": _inject("ReplyPhoneDictation.swift", "ReplyPhoneChip(name: to)", "Text(to)"),
    "src-cap-split": _inject("ReplyPhoneKeys.swift", 'word: "Attach a file", cap: cap)', 'word: "Attach a file")'),
    "src-tools-in-column-on-closed-duo": _inject("ReplyPhoneKeys.swift", "closedDuo ? .footTool : .tools", ".tools"),
    "src-cap-order": _inject("ReplyPhoneKeys.swift", 'symbol: "paperclip"', 'symbol: "mic"'),
    "src-many-stars": _inject("ReplyPhoneTools.swift", 'PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneType.headline.size)', 'Image(systemName: "sparkles")'),
    "src-star-copy": _append("ReplyPhoneEditor.swift", "\nstruct StarCopy: Shape { func path(in rect: CGRect) -> Path { var p = Path(); p.addCurve(to: .zero, control1: .zero, control2: .zero); return p } }\n"),
    "src-no-route-watch": _inject("ReplyPhoneRegistration.swift", "ReplyPhoneState.shared.watchRoute()", "ReplyPhoneState.shared.dismissed()"),
    "src-card-flat": _inject("ReplyPhoneCards.swift", ".shadow(color: lifted ? WhooshGlass.Lift.shadow.color(scheme) : .clear,", ".shadow(color: .clear,"),
    "src-pane-top-line": _inject("ReplyPhoneScreen.swift", "                // A pane of the Duo", "                ReplyPhoneTop(showsKey: false, kept: false, onCancel: {})\n                // A pane of the Duo"),
    "src-camera": _append("ReplyPhoneKeys.swift", '\nlet cam = Image(systemName: "camera")\n'),
    "src-attach-by-hand": _inject("ReplyPhoneActs.swift", "guard let id = messageId, q.popOut(m) else { return false }", "guard let id = messageId else { return false }"),
    "src-no-clip": _inject("ReplyPhoneKeys.swift", 'symbol: "paperclip"', 'symbol: "doc"'),
    "src-no-registry": _tree_edit("Sources/App/FeatureRegistry.swift", "ReplyPhoneFeature.self", "Other.self"),
    "src-no-door": _tree_edit("Sources/Features/ThreadPhone/ThreadPhoneStandIn.swift", 'openPart("iphone-reply"', 'openPart("iphone-composer"'),
    "src-no-card-mount": _tree_edit("Sources/Features/ThreadPhone/ThreadPhoneStandIn.swift", "ReplyPhoneCards(", "Cards("),
    "src-capsule-still-mounted": _tree_edit("Sources/Features/ThreadPhone/ThreadPhoneStandIn.swift", "let a = ReplyPhoneCards(threadId: t, messageId: m)", "let a = ReplyPhoneCards(threadId: t, messageId: m)\nlet b = ReplyPhoneCapsule()"),
    "src-capsule-loop": _append("ReplyPhoneUndoSource.swift", "\nstruct Lift: View { var body: some View { Color.clear.onGeometryChange(for: CGFloat.self) { $0.size.height } action: { _ in } } }\n"),
    "src-own-column-test": _inject("ReplyPhoneScreen.swift", "private var inColumn: Bool { ReplyPhoneKeys.inColumn }", "private var inColumn: Bool { PhoneFrameState.shared.context.columnEdge != nil }"),
    "src-settled-at-zero": _inject("ReplyPhoneProbe.swift", "ReplyPhoneState.shared.screenX - PhoneFrameState.shared.origin.x", "ReplyPhoneState.shared.screenX"),
    "src-appeared-flag": _inject("ReplyPhoneScreen.swift", "state.mountedScreens.insert(token)", "state.appeared = true"),
    "src-camera-opens-tiles": _inject("ReplyPhoneActs.swift", "ComposerPhoneAdd.shared.show(.camera)", "ComposerPhoneAdd.shared.toggle()"),
    "src-dictation-top-always": _inject("ReplyPhoneDictation.swift", "if showsKeys {\n                top", "if true {\n                top"),
    "src-own-pane-head": _inject("ReplyPhonePaneHead.swift", "let head = PhoneHead.of(frame, pane: pane)", "let head = PhoneHead.phone"),
    "src-chip-15": _inject("ReplyPhoneHeader.swift", "Text(name).phoneText(PhoneType.replyChip)", "Text(name).phoneText(PhoneType.subhead)"),
    "src-tools-grey-24": _inject("ReplyPhoneTools.swift", 'Image(systemName: "mic").font(.system(size: PhoneType.callout.size, weight: .regular)).foregroundStyle(WhooshPalette.label)', 'Image(systemName: "mic").font(.system(size: PhoneType.title3.size, weight: .regular)).foregroundStyle(WhooshPalette.secondaryLabel)'),
    "src-dictation-title-low": _inject("ReplyPhoneDictation.swift", ".padding(.top, WhooshSpacing.s2).padding(.bottom, WhooshSpacing.s10)   // the reply at rest's own title place (R14)", ".padding(.top, WhooshSpacing.s4)"),
    "src-retry-head-plain": _inject("ReplyPhoneOutgoingCard.swift", "?? ReplyPhoneWords.notSent", "?? \"\""),
    "src-speech-note-english": _inject("ReplyPhoneWords.swift", "static var speechLine: String { Words.text(\"This iPhone's speech · %@\", speechLanguage) }", "static var speechLine: String { \"This iPhone's speech · \" + speechLanguage }"),
    "src-after-frame-one-tick": _inject("ReplyPhoneAfterFrame.swift", "if ticks >= 2 { finish() }", "if ticks >= 1 { finish() }"),
    "src-focus-late": _inject("ReplyPhoneScreen.swift", "            ReplyPhoneAfterFrame.run { focus = .body; ReplyPhoneMarks.mark(\"focus\") }", "            focus = .body; ReplyPhoneMarks.mark(\"focus\")"),
    "src-dismissed-no-reset": _inject("ReplyPhoneState.swift", "        if micTaps > 0 { speech.reset() }      // a session exists only after a tap (reset on a closed one would build it)\n        unbindDictation()\n        focusedField", "        unbindDictation()\n        focusedField"),
    "src-no-body-words-hook": _inject("ReplyPhoneEditor.swift", "\n                        .phoneReplyBodyWords()", ""),
    "src-caption-low": _inject("ReplyPhoneDictation.swift", "caption.padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s6)", "caption.padding(.horizontal, PhoneMetrics.gutter)"),
    "src-write-again-sign": _inject("ReplyPhoneTools.swift", "if !again { PhoneDrawnSign", "if true { PhoneDrawnSign"),
    "src-retry-line-twice": _inject("ReplyPhoneOutgoingCard.swift", "if let next = card.retryAtMs, ReplyPhoneWords.retryCaption(nextMs: next, now: now) == nil {", "if let next = card.retryAtMs {"),
    "src-words-hook-late": _inject("ReplyPhoneEditor.swift", "\n                        .phoneReplyBodyWords()   // the frame's hook, on the text itself (before the paddings): it keeps where this first line stands and hides it while the card moves", "\n                        // (hook moved)"),
    "src-quote-cleared-on-drop": _inject("ReplyPhoneState.swift", "        detailsOpen = []\n        micTaps = 0", "        thread = nil\n        detailsOpen = []\n        micTaps = 0"),
    "src-stop-in-flow": _inject("ReplyPhoneDictation.swift", ".overlay(alignment: .bottom) {\n            stop.padding", ".overlay(alignment: .top) {\n            stop.padding"),
    "src-sethead-no-instance": _inject("ReplyPhonePaneHead.swift", "setHead(title: $0, instance: instance)", "setHead(title: $0)"),
    "src-send-no-frame": _inject("ReplyPhoneTools.swift", "PhoneFrameState.shared.setKeyFrame(ReplyPhoneIds.send, $0)", "_ = $0"),
    "src-r8-words-area": _inject("ReplyPhoneEditor.swift", "accountRow + WhooshSpacing.s32 + WhooshSpacing.s12, maxHeight", "accountRow * 2, maxHeight"),
    "src-r9-row-47": _inject("ReplyPhoneHeader.swift", " - WhooshMetrics.separator)   // `.cf`", ")   // `.cf`"),
    "src-r10-gap": _inject("ReplyPhoneTools.swift", ".padding(.trailing, WhooshSpacing.s6)   // 8 + 6", "// 8 + 6"),
    "src-r11-stop": _inject("ReplyPhoneDictation.swift", "showsKeys || ReplyPhoneKeys.halfFold ? WhooshSpacing.s10 :", "showsKeys || ReplyPhoneKeys.halfFold ? WhooshSpacing.s20 :"),
    "src-r12-tools-30": _inject("ReplyPhoneScreen.swift", ".padding(.bottom, WhooshSpacing.s4 - WhooshMetrics.separator)", ".padding(.bottom, WhooshSpacing.s8)"),
    "src-r4-no-ground": _inject("ReplyPhoneScreen.swift", "            .background(PhoneGround.list.ignoresSafeArea(edges: .bottom))", "            .background(Color.clear)"),
    "src-acts-no-room": _inject("ReplyPhoneCards.swift", "        .padding(.horizontal, -WhooshSpacing.s4)   // the key's side room", "        .padding(.horizontal, WhooshSpacing.s2)   // a point or two of room // the key's side room"),
    "src-send-not-pressed": _inject("ReplyPhoneState.swift", "        PhoneFrameState.shared.pressed(ReplyPhoneIds.send)\n", ""),
    "src-r13-body-22": _inject("ReplyPhoneEditor.swift", "Text(q.context.placeholder).phoneText(PhoneType.replyBody)", "Text(q.context.placeholder).phoneText(PhoneType.body)"),
    "src-r14-head-short": _inject("ReplyPhoneScreen.swift", ".padding(.top, WhooshSpacing.s2).padding(.bottom, WhooshSpacing.s10)", ".padding(.bottom, WhooshSpacing.s8)"),
    "src-r15-wave-26": _inject("ReplyPhoneDictation.swift", "let base = drawn[i]", "let base = 10 + CGFloat((i * 7) % 5) * 5"),
    "src-focus-stale": _inject("ReplyPhoneState.swift", "focusRelease += 1; focusedField = \"\"", "focusRelease += 1"),
    "src-focus-left-never-asked": _inject("ReplyPhoneScreen.swift", '; ReplyPhoneFocusAsks.asking = false; left(to: "") }', "; ReplyPhoneFocusAsks.asking = false }"),
    "src-focus-reask-unbounded": _inject("ReplyPhoneScreen.swift", ", a.leaveReasks < 1 else { return }", ", a.leaveReasks < 2 else { return }"),
    "src-focus-asked-once": _inject("ReplyPhoneScreen.swift", "DispatchQueue.main.async { askBody(mark, left - 1) }", "_ = left"),
    "src-door-no-focus": _inject("ReplyPhoneFeature.swift", "q.ai.focus = .reply; q.focusSerial += 1; return true", "q.ai.focus = .reply; return true"),
    "src-test-name-bare": _inject("ReplyPhoneUndoSource.swift", "    #if os(macOS) || DEBUG   // root round 15e: no test name in a Release iPhone build\n    static let testCopy = !(", "    static let testCopy = !("),
    "src-hold-door-unguarded": _inject("ReplyPhoneFeature.swift", "if ReplyPhoneState.testCopy {\n            t[ReplyPhoneIds.testHoldUndo]", "if true {\n            t[ReplyPhoneIds.testHoldUndo]"),
    "src-title-in-head-mixed": _inject("ReplyPhonePaneHead.swift", "ReplyPhoneState.shared.titleInHead = tops.title - tops.block", "ReplyPhoneState.shared.titleInHead = ReplyPhoneState.shared.titleY - ReplyPhoneState.shared.headY"),
    "src-act-end-on-key": _inject("ReplyPhoneCards.swift", "pillMaxX[ax] = $0 }   // the WORD's end", "pillMaxX[ax] = $0 }   // the key's end"),
    "src-column-head-conditional": _inject("ReplyPhoneScreen.swift", "                ReplyPhonePaneHead { head in\n                    if state.canSend", "                if !q.header.open { ReplyPhonePaneHead { head in\n                    if state.canSend"),
    "src-wave-stiff": _inject("ReplyPhoneDictation.swift", "return base * CGFloat(0.55 + 0.45 * abs(sin(", "let floor = base >= 30 ? 0.94 : 0.55\n        return base * CGFloat(floor + (1 - floor) * abs(sin("),
    "src-card-counts-held": _inject("ReplyPhoneOutgoingCard.swift", "Circle().trim(from: 0, to: held ? 0.6 : c.fraction(at: now))", "Circle().trim(from: 0, to: c.fraction(at: now))"),
    "src-write-key-fixed-word": _inject("ReplyPhoneKeys.swift", 's.q.ai.draft != nil ? "Write again" : "Write a draft"', '"Write a draft"'),
    "src-half-fold-not-keyed": _inject("ReplyPhoneKeys.swift", "static var inColumn: Bool { columnDrawn || halfFold }", "static var inColumn: Bool { columnDrawn }"),
    "src-voice-no-start": _inject("ReplyPhoneSpeech.swift", "        voiceAsked = false\n        micTap()", "        voiceAsked = false"),
    "src-marks-on-real-copy": _inject("ReplyPhonePerf.swift", "guard ReplyPhoneState.testCopy, ms[name] == nil", "guard ms[name] == nil"),
    "src-speech-at-first-frame": _inject("ReplyPhoneState.swift", "        guard micTaps > 0 else { return false }", "        guard micTaps >= 0 else { return false }"),
    "src-no-first-to": _inject("ReplyPhoneHeader.swift", "if header.to.isEmpty, let first = firstTo {", "if false, let first = firstTo {"),
    "src-first-to-any-argument": _inject("ReplyPhoneHeader.swift", "argument.isEmpty || argument == id, let name", "let name"),
    "src-first-to-cross": _inject("ReplyPhoneHeader.swift", "ReplyPhoneChip(name: first, cross: false)", "ReplyPhoneChip(name: first)"),
    "src-no-words-target": _inject("ReplyPhoneEditor.swift", "PhoneCover.setTarget(.words, $0, style:", "_ = ($0, "),
    "src-placeholder-always": _inject("ReplyPhoneEditor.swift", ".opacity(PhoneCover.wordsArrived ? 1 : 0)", ".opacity(1)"),
    "src-dictation-plain-stack": _inject("ReplyPhoneDictation.swift", "return ScrollView { VStack(spacing: 0) {", "return VStack(spacing: 0) { Group {"),
    "src-dictating-unobserved": _inject("ReplyPhoneState.swift", "        _ = speech.revision\n        guard micTaps > 0", "        guard micTaps > 0"),
    "src-tools-while-listening": _inject("ReplyPhoneKeys.swift", "let tools: [PhoneKey] = dictating ? [] : [", "let tools: [PhoneKey] = false ? [] : ["),
    "src-half-fold-transcript-tall": _inject("ReplyPhoneDictation.swift", "ReplyPhoneKeys.halfFold ? WhooshSpacing.s32 + WhooshSpacing.s20 : PhoneMetrics.accountRow * 3", "PhoneMetrics.accountRow * 3"),
    "src-card-not-held": _inject("ReplyPhoneOutgoingCard.swift", "if case .sent = ReplyPhoneState.shown(card) { return false }", "if case .sent = card.state { return false }"),
    "src-quote-in-flow": _inject("ReplyPhoneFoot.swift", "if i == subviews.count - 1, viewH > 0, size.height > 0, y < viewH, y + size.height > viewH { y = viewH }", ""),
    "src-no-tool-handed": _inject("ReplyPhoneKeys.swift", "let tools: [PhoneKey] = dictating ? [] : [", "let tools: [PhoneKey] = true ? [] : ["),
    "src-span-read-by-view": _append("ReplyPhoneEditor.swift", "\nextension ReplyPhoneState { var leaked: CGFloat { cardSpan.values.first?.top ?? 0 } }\n"),
    "src-note-no-sentence": _inject("ReplyPhoneUndoSource.swift", "ReplyPhoneWords.sendingTo(sentTo)", "sentTo"),
    "src-undo-public": _inject("ReplyPhoneUndoSource.swift", "    var undoFailure", "    public var undoFailure"),
    "src-source-not-registered": _inject("ReplyPhoneRegistration.swift", "PhoneRegistry.setUndoSource(ReplyPhoneState.shared)", "_ = 0"),
    "src-send-names-no-half": _inject("ReplyPhoneScreen.swift", "onSend: { PhonePanes.shared.noteAct(pane); _ = state.send(m) })", "onSend: { _ = state.send(m) })"),
    "src-own-capsule": _append("ReplyPhoneUndoSource.swift", "\nstruct ReplyPhoneCapsule: View { var body: some View { Color.clear } }\n"),
}


def mutated(name):
    """A copy of the folder (and of the patch) with one source mutant applied: (folder, patch, the temp directory)."""
    tmp = tempfile.mkdtemp(prefix="replyphone-mut-")
    folder = os.path.join(tmp, "ReplyPhone")
    shutil.copytree(FOLDER, folder)
    patch = None
    tree = make_tree()
    SRC_MUTANTS[name](folder, patch, tree)
    return folder, patch, tmp, tree


# Deleting one act of the journey must turn the case that reads its effect red: name -> (case, what is deleted, the drop rule)
ACT_DELETED = {
    "act-field-tap": ("IP-reply-1.full-screen", "the tap on the open mail's field", lambda v, a, m: v == "click" and a == "iphone-thread.reply"),
    "act-mic-tap": ("IP-reply-1.dictation", "the tap on the microphone", lambda v, a, m: v == "click" and a == K_MIC and m.q_open and m.model == "ready"),
    "act-camera-tap": ("IP-reply-2.camera-door", "the tap on the camera", lambda v, a, m: v == "click" and a == K_CAMERA),
    "act-write-tap": ("IP-reply-1.ai-draft", "the tap on Write a draft", lambda v, a, m: v == "click" and a == K_WRITE),
    "act-send-tap": ("IP-reply-2.send-card-and-capsule", "the tap on Send with the words typed", lambda v, a, m: v == "click" and a == K_SEND and m.text == WORDS),
    "act-undo-tap": ("IP-reply-2.undo-cancels", "the tap on Undo in the capsule", lambda v, a, m: v == "click" and a == UNDO_BTN),
    "act-continue-tap": ("IP-reply-4.continue-keeps-words", "the tap on Continue draft", lambda v, a, m: v == "click" and a.endswith(".continue")),
    "act-fail-armed": ("IP-reply-4.acts", "the fixture's send failure is never armed", lambda v, a, m: v == "fixture" and len(a) > 0 and a[0] == "fail-next"),
    "act-mic-tap-permission": ("IP-reply-5.asked-by-the-tap", "the tap on the microphone", lambda v, a, m: v == "click" and a == K_MIC),
}


def selftest():
    table = []
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        if line.startswith("# MUT "):
            table.append([p.strip() for p in line[len("# MUT "):].split("|")])
    clean = standin_run()
    clean_fr = standin_run((), "fr")
    col_details = {}
    clean_col = standin_run((), "en", column=True, details=col_details)
    bad_col = {c: v for c, v in sorted(clean_col.items()) if any(x != "PASS" for x in v)}
    clean_gone = standin_run((), "en", None, FOLDER, os.path.join(tempfile.gettempdir(), "replyphone-no-such-dir", "outside-owns.patch"))
    bad_gone = {c: v for c, v in sorted(clean_gone.items()) if any(x != "PASS" for x in v)}
    bad_clean = {c: v for c, v in sorted(clean.items()) if any(x != "PASS" for x in v)}
    bad_fr = {c: v for c, v in sorted(clean_fr.items()) if any(x != "PASS" for x in v)}
    for cid, v in sorted(clean.items()):
        print("clean  %-40s %s" % (cid, ",".join(v)))
    print("clean launch, patch file not in the tree (its effects are): %d cases, %d not green %s" % (len(clean_gone), len(bad_gone), sorted(bad_gone)))
    print("clean launch in French: %d cases, %d not green %s" % (len(clean_fr), len(bad_fr), sorted(bad_fr)))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        tmp = None
        try:
            if name in SRC_MUTANTS:
                folder, patch, tmp, tree = mutated(name)
                res = standin_run((), "en", None, folder, patch, False, tree)
                shutil.rmtree(tree, ignore_errors=True)
            elif name == "fail-op-send":
                global FAIL_OP
                FAIL_OP, saved_op = "send", FAIL_OP
                try:
                    res = standin_run()
                finally:
                    FAIL_OP = saved_op
            elif name == "sentence-english":
                res = standin_run((name,), "fr")
            elif name in ("column-keeps-back-link", "tools-drawn-twice", "stop-under-bar", "tools-while-listening", "dictation-back-key", "page-moves", "column-head-hides-open", "write-key-silent", "half-fold-set-nil", "column-set-stale", "half-fold-tools-listening", "half-fold-caption-over-stop", "fits-card-leaves"):
                res = standin_run((name, "half-fold") if name in ("half-fold-set-nil", "half-fold-tools-listening", "half-fold-caption-over-stop") else (name,), column=True)
            elif name == "welcome-stays":
                res = standin_run((), "en", None, FOLDER, PATCH, True)
            else:
                res = standin_run((name,))
        finally:
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)
        if name == "welcome-stays":
            red = "NOT JUDGED" in res.get("IP-reply-driven", []) and not any(c.startswith("IP-reply-1") for c in res)
        elif name == "fail-op-send":
            red = "NOT JUDGED" in res.get(case, []) and "PASS" not in res.get(case, [])
        elif name in ("send-refuse-verb-missing", "retry-verb-missing", "speech-verb-missing"):
            red = "NOT JUDGED" in res.get(case, []) and "PASS" not in res.get(case, [])
        else:
            red = "FAIL" in res.get(case, [])
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED"))
        if not red:
            missed.append(name)
    print("| act deleted | case it turns red | seen red |")
    print("|---|---|---|")
    act_missed = []
    for name, (case, what, rule) in ACT_DELETED.items():
        res = standin_run((), "en", rule)
        red = "FAIL" in res.get(case, []) or "NOT JUDGED" in res.get(case, [])
        print("| %s: %s | %s | %s |" % (name, what, case, "RED on this case" if red else "NOT RED"))
        if not red:
            act_missed.append(name)
    print("clean launch in a Duo pane: %d cases, %d not green %s" % (len(clean_col), len(bad_col), sorted(bad_col)))
    for cid in ("IP-reply-1.foot-whole-or-absent",):      # the closed Duo's page fits its visible part (device run of 831090e10): the case's line, whole
        print("clean Duo pane  %-40s %s  %s" % (cid, ",".join(clean_col.get(cid, [])), " | ".join(str(d) for d in col_details.get(cid, []))))
    # a shrunk stand-in (the space drawn at scale 0.863): the head measure in points reads 19.0 for the board's 22; it is NOT JUDGED with the scale named, never a FAIL and never a pass
    scaled = standin_run(("scaled-space",), column=True).get("IP-reply-1.pane-head", [])
    scaled_ok = scaled == ["NOT JUDGED"]
    print("scaled stand-in (scale 0.863): pane-head reads %s (wanted NOT JUDGED)" % scaled)
    # the closed Duo's act key reads Undo while the send's window is open: the undo-twice case is NOT JUDGED BY DESIGN there, with its reason, never green and never a FAIL
    by_design = standin_run(("column-act-undo",), column=True).get("IP-reply-2.undo-twice-after-done", [])
    by_design_ok = by_design == ["NOT JUDGED"]
    print("column whose act key reads Undo: undo-twice reads %s (wanted NOT JUDGED BY DESIGN)" % by_design)
    n = len(clean_col) + len(clean) + len(clean_fr) + len(clean_gone) + len(table) + len(ACT_DELETED) + 2
    f = len(bad_col) + len(bad_clean) + len(bad_fr) + len(bad_gone) + len(missed) + len(act_missed) + (0 if scaled_ok else 1) + (0 if by_design_ok else 1)
    print("clean launch: %d cases, %d not green %s; %d mutants, %d not seen red %s; %d acts deleted, %d not seen red %s" % (
        len(clean), len(bad_clean), sorted(bad_clean), len(table), len(missed), missed, len(ACT_DELETED), len(act_missed), act_missed))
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
    return report(judge(ctl, Clock, os.environ, welcome_left=leave_welcome))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
