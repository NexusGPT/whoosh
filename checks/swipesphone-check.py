#!/usr/bin/env python3
"""The four swipes of an iPhone row (IP-swipes-1 to 5, docs/TEST-PLAN.md; todo ix-swipes, docs/lanes/iphone-plan.json).

Drives the RUNNING iPhone app over the control socket ($WHOOSH_SOCKET_DIR) and reads the app's own rows and frames:
  rows iphone-swipe-row.state     the pose a door holds a row in, the word and the two colours drawn there, the coach line, the numbers in use
  rows iphone-swipe-row.acts      the four slots with their act and the name of the accessibility action each is on the row
  rows iphone-swipe-row.snooze    the Snooze sheet while it is open, with its lines
  rows iphone-inbox.list          the inbox's rows (id, unread, pinned); rows iphone-inbox.undo the capsule's words
  measure iphone-inbox.list.row.0[.card]  and  iphone-swipe-row.word    the row, the shifted card and the word under it
  click iphone-settings.swipes.<slot>[.<action>]   screen 64: the only way the check changes a swipe's act (the owner's way); the choice is read back from iphone-swipe-row.acts
  click iphone-inbox.list.row.<i>.swipe.<slot>[.peek]   a swipe's act (the finger's own path), or the row held in that swipe's pose
The socket has no drag on iOS, so a pose is read through the `.peek` door and an act through the swipe's door; both are the code the finger runs
(SwipeRow.swift: one `commit(slot)` for the finger, the door and the named accessibility action). Source cases run on every launch and with no app.
Expected words come from the signed journeys (docs/IPHONE-JOURNEYS.md rows 2 to 5) and the plan (docs/lanes/iphone-plan.json ix-swipes), never from a screen:
right short Done (capsule "Marked done"), right long Mark unread (screen 64; on an unread row the toggle reads "Mark read"), left short Snooze (the sheet, screen 30), left long Label.
Modes: default = IP-swipes-1, -2, -4, -5, -6 and the source cases; --timing = IP-swipes-3 (each swipe's commit under INTERACTION_COMMIT_MS), run alone.
A test copy starts on the welcome: the check leaves it first (journeys/lib/phonestart.py) or says NOT JUDGED with the remedy.
Self-test: python3 checks/swipesphone-check.py --selftest   (a stand-in phone: clean is green; every mutant below turns its case red)
Last line: 'N checks, F failed, U not judged'; exit 1 when F or U is above 0.
"""
import os
import re
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
FOLDER = os.path.join(ROOT, "Sources", "Features", "SwipesPhone")
LIST, UNDO, STATE, ACTS, SNOOZE = "iphone-inbox.list", "iphone-inbox.undo", "iphone-swipe-row.state", "iphone-swipe-row.acts", "iphone-swipe-row.snooze"
WORD = "iphone-swipe-row.word"
ROW = lambda i: "iphone-inbox.list.row.%d" % i
SW = lambda i, slot: "%s.swipe.%s" % (ROW(i), slot)
SLOTS = ["right-short", "right-long", "left-short", "left-long"]
WORDS = {"right-short": "Done", "right-long": "Mark unread", "left-short": "Snooze", "left-long": "Label"}   # the accepted drawing's defaults (screen 64)
def long_word(unread):
    """The long right act toggles read: an unread row offers "Mark read", a read row "Mark unread"."""
    return "Mark read" if unread else "Mark unread"
COACH = "Pull further for %s"                                                                           # the coach line (the part's catalogue key)
CHOICE_DONE = "Mark done"                                                                             # the act's name as a choice (the Mac's word)
CAPSULE_DONE, CAPSULE_SNOOZED = "Marked done", "Snoozed"                                                # screens 15; the Mac's words
SNOOZE_LINES = ["tomorrow", "next-week"]                                                                # lines the sheet always offers (screen 30)
WAIT_S, STEP_S = 5.0, 0.1                                                                               # IPHONE_WALK_WAIT_S, IPHONE_WALK_STEP_S (docs/CONSTANTS.md)
REMEDY_WELCOME = "the app stayed on the first-launch welcome: run with RIG_LEAVE_WELCOME=1 (docs/IPHONE-DIGEST.md) or fix journeys/lib/phonestart.py"
PICTURES = ("PICTURES the lead reads (docs/lanes/swipes.md): the row held in each slot's pose by its `.peek` door; the word white on the solid selection blue under "
            "the shifted card, the Snooze sheet, the capsule")

# MUTANTS: broken copy | the case it turns red | how it is made (stand-in: --selftest; app: a copy of the tree, built by the lead)
# MUT swipe-acts-on-next-row  | IP-swipes-1.done-leaves      | SwipeCommit.run takes rows[index + 1] (SwipeCommit.swift)
# MUT swipe-does-nothing      | IP-swipes-1.done-leaves      | the door's closure and SwipeRow.commit call nothing (no act)
# MUT no-capsule              | IP-swipes-1.capsule          | SwipeAction.removesRow false for archive: no undo note
# MUT capsule-says-archived   | IP-swipes-1.capsule          | SwipeAction.done answers "Archived" for archive
# MUT word-is-archive         | IP-swipes-1.peek-word        | SwipeAction.word answers "Archive" for archive
# MUT ink-not-white           | IP-swipes-1.peek-colours     | SwipeStrip foregroundStyle is WhooshPalette.label
# MUT fill-not-selection      | IP-swipes-1.peek-colours     | SwipeStrip background is PhoneGround.snooze (the first inbox's orange for Snooze)
# MUT word-over-the-row       | IP-swipes-1.word-under-row   | the strip drawn above the card in the ZStack (the word shows on the row, not under it)
# MUT card-does-not-shift     | IP-swipes-1.word-under-row   | `.offset(x: shown)` removed from the card
# MUT undo-puts-row-last      | IP-swipes-2.undo-restores    | the undo restores the swiped row at the end of the list (InboxPhoneState.undoLast)
# MUT undo-restores-state     | IP-swipes-2.undo-restores    | the restored row comes back read (its unread state changed)
# MUT slow-commit             | IP-swipes-3.commit-right-short | a 60 ms wait before the commit (RIG_APP_ARGS --rig-act-delay-ms 60, rig only)
# MUT action-removed          | IP-swipes-4.named-actions    | the right-long slot left out of the row's `.accessibilityActions`
# MUT long-shows-first-word   | IP-swipes-4.long-word        | SwipeSlot.of ignores `long`: the long pose draws the short act's word
# MUT left-short-no-sheet     | IP-swipes-4.snooze-sheet     | SwipeCommit.run for Snooze acts at once (tomorrow morning) and opens no sheet
# MUT sheet-lines-missing     | IP-swipes-4.snooze-sheet     | SnoozeChoice.all drops "Next week" (screen 30 lists it)
# MUT long-act-does-nothing   | IP-swipes-4.long-act         | the long-right Mark unread changes nothing
# MUT pin-not-toggled         | IP-swipes-7.pick-right-short | Pin, when the owner picks it on screen 64, changes nothing
# MUT row-swipe-starts-at-x0  | IP-swipes-5.edge-guard       | SwipeMetrics.edgeGuard is 0: the row takes a swipe that starts at the screen's edge
# MUT sideways-changes-tab    | IP-swipes-5.tab-unchanged    | a sideways pose on a row moves to the next tab (the list's old tab swipe)
# MUT coach-never             | IP-swipes-6.coach-first      | SwipePeek.coaching is false from the start
# MUT coach-forever           | IP-swipes-6.coach-stops      | SwipePeek.committed never counts (the line stays after three swipes)
# MUT label-opens-nothing     | IP-swipes-6.label-picker     | SwipeCommit.run for Label returns true and opens no picker
# MUT settings-pick-ignored   | IP-swipes-7.pick-right-short.act-and-word | a tap on a slot's action on screen 64 changes nothing in the inbox's store (the page keeps its own copy)
# MUT settings-pick-wrong-slot | IP-swipes-7.pick-right-long.act-and-word | every pick on screen 64 lands on the Right, short slot
# MUT pick-word-stale         | IP-swipes-7.pick-left-short.act-and-word | the row's named action and held pose keep the slot's old word after a pick
# MUT pick-act-stale          | IP-swipes-7.pick-left-long   | the swipe still runs the slot's old act after a pick (Label opens, the Snooze sheet does not)
# MUT pick-capsule-stale      | IP-swipes-7.pick-right-long  | a swipe on the picked Done act answers the capsule "Archived"
# MUT no-screen-64            | (IP-swipes-7 NOT JUDGED, names screen 64) | the build has no rows iphone-settings.swipes
# MUT capsule-under-bar        | IP-swipes-1.capsule-clear-of-bar | the capsule drawn at the screen's foot with no room for the bar: the foot bar covers it (InboxPhoneScreen.swift:39 has no bottom inset)
# MUT time-minute-bare         | IP-swipes-4.snooze-times     | a Snooze time reads 08:0 (the minute loses its second digit)
# MUT coach-cut               | IP-swipes-6.coach-fits-right | the coach line is wider than the strip the shifted card uncovers (it runs under the row)
# MUT src-minute-bare         | IP-swipes-src.snooze-time    | SnoozeRequest.swift formats the minute with a bare `.minute()`
# MUT coach-three-lines        | IP-swipes-6.coach-lines-right | the coach text on three lines in the 128 pt zone (the 13 pt footnote, as on build 8359395b7)
# MUT src-coach-footnote      | IP-swipes-src.coach-two-lines | the coach line back to PhoneType.footnote (13 pt)
# MUT src-coach-cut           | IP-swipes-src.coach-fits     | the coach line's `ViewThatFits` replaced by a plain group (the line can be cut)
# MUT src-sheet-not-shared    | IP-swipes-src.one-sheet      | SnoozeSheetPhone loses `onPick` (the open mail cannot use it)
# MUT catalogue-missing        | IP-swipes-src.catalogue      | a sentence the part passes to Words.text ("This weekend") is not a catalogue key with 14 languages (today's tree: six of them; green after the lead merges _captures/swipes/catalogue-additions.json)
# MUT title-is-done            | IP-swipes-8.act-name         | SwipeAction.title answers "Done" for archive (the menu and the bar read Done)
# MUT src-title-is-done       | IP-swipes-src.act-names      | `title` goes back to `word(unread: nil)`
# MUT reset-keeps-state         | IP-swipes-9.reset            | `fixture reset` leaves the Snooze sheet open and the row held (no reset hook in SwipesPhoneRegistration.swift)
# MUT src-no-reset-hook       | IP-swipes-src.reset-hook     | the `FixtureEvents.name("reset")` observer removed from SwipesPhoneRegistration.swift
# MUT src-sheet-medium         | IP-swipes-src.sheet-height   | the Snooze sheet back to `.presentationDetents([.medium, .large])`
# MUT capsule-see-through      | IP-swipes-src.capsule-opaque | the frame's undo capsule drawn as glass (`.whooshGlass(in: Capsule())`), so the mail lines show through it (frame 15 draws it opaque, `.s1 .undo{background:var(--ink)}`)
# MUT sheet-content-up         | IP-swipes-4.calendar-open    | with the calendar open the sheet keeps its height and its content moves up under the handle (the title is cut)
# MUT src-live-ink-accent      | IP-swipes-src.strip-live     | the live strip's ink becomes the accent (the sample's) instead of white
# MUT src-word-light          | IP-swipes-src.strip-live     | the strip's word loses its semibold (emphasized false)
# MUT src-sample-filled       | IP-swipes-src.strip-sample   | the sample style is the filled form (selection) like the live strip
# MUT additions-short          | IP-swipes-src.catalogue      | a sentence is missing from the catalogue and short in one language in our additions file: it does not wait, it fails
# MUT values-old-form           | IP-swipes-4.snooze-times     | the values hold "Today", "Tomorrow" or a month before the day (the sheet's own formatter, as on build 8359395b7)
# MUT src-title-small         | IP-swipes-src.sheet-title    | the Snooze sheet's title back to PhoneType.headline (17 pt)
# MUT src-no-rules            | IP-swipes-src.sheet-rules    | the hairline under each Snooze line removed
# MUT src-picker-12h          | IP-swipes-src.picker-24h     | the date picker without the 24-hour locale
# MUT src-strip-side-16         | IP-swipes-src.strip-side     | the strip's side padding back to 16
# MUT src-sheet-white          | IP-swipes-src.sheet-inside   | the sheet's inside back to the white list ground
# MUT confirm-cut              | IP-swipes-4.snooze-button-whole | with the calendar open the sheet's main button is cut by the screen's foot (the film of the closed Duo: its top 10 pt showed)
# MUT src-button-in-scroll    | IP-swipes-src.snooze-button-pinned | the main button back inside the scrolling content (it scrolls out of the visible box when the room is short)
# MUT src-lines-never-fold    | IP-swipes-src.snooze-button-pinned | the quick lines never fold away: with the calendar open on a short screen nothing keeps the calendar whole
# MUT src-coach-own-ink        | IP-swipes-src.coach-same-in-both-themes | the coach line given its own colour (a hint that can vanish on the blue in one theme)
# MUT src-plain-sheet          | IP-swipes-src.sheet-guard    | the snooze sheet back to a plain `.sheet(isPresented:)`
# MUT card-stuck               | IP-swipes-6.coach-fits-left | the card never reaches the pose's shift (read on the wrong side): the case fails with its numbers, never reads a half-moved frame as the answer
# MUT src-thin-sign            | IP-swipes-src.sheet-sign-weight | a sign of the Snooze sheet back to the default (thin) weight
# MUT tree-never              | IP-swipes-1.word-under-row (NOT JUDGED, names the empty tree) | the accessibility tree never serves the row (the measure raises for 5 s)
# GREEN slow-socket           | IP-swipes-3.commit-*         | every click takes 60 ms more (a loaded socket): the act is judged apart from the round trip, so the case stays green
# GREEN tree-warms-up         | IP-swipes-1.word-under-row   | the first measures fail for 0.3 s (empty tree on a fresh launch): the retry reads it, the case stays green
# MUT welcome-stays           | (every driven case NOT JUDGED) | the app cannot leave the welcome
# MUT src-haptic-short        | IP-swipes-src.haptics        | the short threshold's `.sensoryFeedback` removed from SwipeRow.swift (selftest copies the folder)
# MUT src-haptic-long         | IP-swipes-src.haptics        | the long threshold's `.sensoryFeedback` removed
# MUT src-named-actions       | IP-swipes-src.named-actions  | the `ForEach(SwipeSlot.allCases` of `.accessibilityActions` replaced by two buttons
# MUT src-second-commit-path  | IP-swipes-src.one-commit     | the gesture's release calls `onCommit(` itself, not `commit(` (a swipe and its named action no longer share a path)
# MUT src-no-edge-guard       | IP-swipes-src.edge-guard     | the `fromEdge` rule removed from the drag in SwipeRow.swift
# MUT src-hand-colour         | IP-swipes-src.no-hand-colour | a typed `Color(red: ...)` in SwipeStrip.swift
# MUT src-literal-word        | IP-swipes-src.words          | `Text("Done")` typed in SwipeStrip.swift
# MUT src-inner-stack         | IP-swipes-src.one-stack      | a `NavigationStack {` opened in SnoozeSheetPhone.swift
# MUT src-timer               | IP-swipes-src.no-delay       | a `DispatchQueue.main.asyncAfter` in SwipeCommit.swift
# MUT src-device-read         | IP-swipes-src.no-device-read | `UIScreen.main.bounds` read in SwipeRow.swift
# MUT src-duo-size            | IP-swipes-src.no-duo-size    | the literal 466 typed in SwipeMetrics.swift
# MUT src-ink-label           | IP-swipes-src.strip-colours  | SwipeStrip.swift draws WhooshPalette.label instead of WhooshPalette.onAccent
# MUT src-door-missing        | IP-swipes-src.doors          | the `.peek` door removed from SwipesPhoneFeature.swift (a drawn pose with no act)
# MUT src-line-simultaneous  | IP-swipes-src.line-pan-sideways-only | the default (the host form) back to today's simultaneous drag (the vertical drag taken by the line, s256)
# MUT src-pan-wait-no-wait   | IP-swipes-src.line-pan-sideways-only | pan-wait: the list's own pan no longer waits for the line's pan to fail (the form loses its order)
# MUT src-host-any-direction | IP-swipes-src.line-pan-sideways-only | pan-host: the list's one pan begins for any direction (a vertical start taken from the scroll)
# MUT src-pan-any-direction  | IP-swipes-src.line-pan-sideways-only | the line's pan begins for any direction (a vertical start no longer refused)
# MUT src-snooze-door-missing | IP-swipes-src.doors          | the "next-week" line's door removed from the feature's list (a drawn line with no act)
# MUT src-touch-observed      | IP-swipes-src.touch-record   | the touch record's store is an observed class: every move of a finger would draw again (G1 rule 1)


class Clock:
    now = staticmethod(time.time)
    perf = staticmethod(time.perf_counter)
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

    def wait_for(self, read, want):
        """Reads until the value is the one the step wants, up to WAIT_S; returns the last value read (the word follows a tap by 0.1 s or more)."""
        end, got = self.clock.now() + WAIT_S, read()
        while got != want and self.clock.now() < end:
            self.clock.sleep(STEP_S)
            got = read()
        return got

    def settle(self, read, want):
        """Waits for the word a step wants, then returns what is there now (a case judges the value, never the wait)."""
        self.wait_for(read, want)
        return read()

    def scale(self):
        try:
            return float(self.ctl.rows("iphone-frame.state")[0]["scale"]) or 1.0
        except Exception:
            return 1.0

    def ids(self):
        return [x["id"] for x in self.ctl.rows(LIST)]

    def row(self, mid):
        return next((x for x in self.ctl.rows(LIST) if x["id"] == mid), None)

    def state(self):
        return self.ctl.rows(STATE)[0]

    def frame(self, ax):
        """The frame of an element. The accessibility tree of a fresh launch can be empty for a moment (0 elements walked): the read repeats up to WAIT_S, then says so."""
        end, err = self.clock.now() + WAIT_S, None
        while True:
            try:
                f = self.ctl.measure(ax)["frame"]
                break
            except Exception as e:
                err = e
                if self.clock.now() >= end:
                    raise err
                self.clock.sleep(STEP_S)
        return {k: float(f[k]) for k in ("x", "y", "w", "h")}

    def reset(self):
        """A fresh fixture, the inbox on top, the coach line counting from zero."""
        self.ctl.send("fixture", "reset")
        self.wait_for(lambda: bool(self.ctl.rows(LIST)), True)
        self.ctl.click("iphone-swipe-row.release")
        self.ctl.click("iphone-swipe-row.coach.reset")
        return self.ctl.rows(LIST)


# ---------------------------------------------------------------- the source cases (no app)
def read_folder(folder):
    texts = {}
    for name in sorted(os.listdir(folder)):
        if name.endswith(".swift"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                texts[name] = f.read()
    return texts


def code(text):
    return "\n".join(l.split("//")[0] for l in text.splitlines())


def hits(texts, pattern, only=None):
    return ["%s:%d" % (n, i + 1) for n, t in texts.items() if only is None or n in only
            for i, l in enumerate(code(t).splitlines()) if re.search(pattern, l)]


CATALOGUE = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
LANGS = 14


def catalogue_keys(path=None):
    """{key: number of languages} of the string catalogue (the app's own file, read as the build reads it; never a file under _captures/)."""
    import json
    with open(path or CATALOGUE, encoding="utf-8") as f:
        return {k: len(v.get("localizations", {})) for k, v in json.load(f)["strings"].items()}


def sheet_code(texts):
    return code(texts.get("SnoozeSheetPhone.swift", ""))


CAPSULE_SRC = os.path.join(ROOT, "Sources", "Features", "PhoneFrame", "PhoneCapsule.swift")
CAPSULE_CLEAN = 'Text(u.verb).foregroundStyle(WhooshPalette.background)\n.background(Capsule().fill(WhooshPalette.label))\n.whooshAx("iphone-frame.undo")'


def capsule_text(path=None):
    with open(path or CAPSULE_SRC, encoding="utf-8") as f:
        return f.read()


def additions_keys(path=None):
    """{key: number of languages} of this part's additions files, awaiting the lead's catalogue merge. This is the ONE read of `_captures` at run time:
    it only lets a sentence that is complete in 14 languages in a file of ours wait for the merge, named; it never turns a missing one green."""
    import glob
    import json
    out = {}
    for f in sorted(glob.glob(path or os.path.join(ROOT, "_captures", "swipes", "catalogue-additions*.json"))):
        with open(f, encoding="utf-8") as fh:
            for k, v in json.load(fh).items():
                vals = v.get("values", {})
                out[k] = max(out.get(k, 0), sum(1 for x in vals.values() if x))
    return out


def source_cases(r, folder, catalogue=None, capsule=None, additions=None):
    texts = read_folder(folder)
    def opaque():
        """Frame 15 draws mail lines passing under a dark OPAQUE capsule (kit.css .undo, brand.css `.s1 .undo{background:var(--ink)}`): the finish line is that no text shows THROUGH it, so the capsule's ground is a solid fill, never glass. Read from the frame's file (not mine)."""
        try:
            src = code(capsule if capsule is not None else capsule_text())
        except Exception as e:
            return None, "the frame's capsule file could not be read: %s: %s" % (type(e).__name__, e)
        solid = bool(re.search(r"\.background\(Capsule\(\)\.fill\(WhooshPalette\.(label|ink)\)\)", src)) and "whooshGlass" not in src
        return solid, "the undo capsule's ground is a solid fill (nothing shows through it)" if solid else "the undo capsule is not a solid fill (glass or a see-through ground): mail lines show through it"
    r.case("IP-swipes-src.capsule-opaque", opaque)
    def catalogued():
        try:
            have = catalogue if catalogue is not None else catalogue_keys()
        except Exception as e:
            return None, "the string catalogue could not be read: %s: %s" % (type(e).__name__, e)
        words = sorted({w for t in texts.values() for w in re.findall(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"', code(t))})
        try:
            extra = additions if additions is not None else additions_keys()
        except Exception as e:
            extra = {}
        short = [w for w in words if have.get(w, 0) < LANGS]
        waiting = [w for w in short if extra.get(w, 0) >= LANGS]
        bad = ["%s (%d of %d languages in the catalogue, %d in our additions)" % (w, have.get(w, 0), LANGS, extra.get(w, 0)) for w in short if w not in waiting]
        if bad:
            return False, "not in the catalogue, nor in our additions file, in all %d languages (stays English on another phone): %s" % (LANGS, bad)
        return True, ("every one of the %d sentences is a catalogue key with %d languages" % (len(words), LANGS)) + ("; awaiting the catalogue merge (complete in _captures/swipes/catalogue-additions.json): %s" % waiting if waiting else "")
    r.case("IP-swipes-src.catalogue", catalogued)
    row, strip, metrics = (code(texts.get(n, "")) for n in ("SwipeRow.swift", "SwipeStrip.swift", "SwipeMetrics.swift"))
    feat = code(texts.get("SwipesPhoneFeature.swift", ""))
    stacks = hits(texts, r"NavigationStack\s*[({]")
    r.case("IP-swipes-src.one-stack", lambda: (not stacks, "NavigationStack opened in %s" % stacks if stacks else "none in %d files (the root's is the only one)" % len(texts)))
    lit = hits(texts, r'\b(Text|Button|Label|TextField)\(\s*"|accessibilityLabel\(\s*"|\.navigationTitle\(\s*"')
    r.case("IP-swipes-src.words", lambda: (not lit, "a literal user-facing word outside Words.text: %s" % lit if lit else "every word goes through Words.text"))
    col = hits(texts, r"\bColor\((?!uiColor|nsColor)|RGBA\(|UIColor\(|NSColor\(|Color\.(red|blue|white|black|gray|orange|green|yellow|pink|purple)\b|#colorLiteral|\.foregroundColor\(\.(red|blue|white|black)")
    r.case("IP-swipes-src.no-hand-colour", lambda: (not col, "a colour typed by hand: %s" % col if col else "every colour is a token (WhooshPalette, WhooshGlass)"))
    dev = hits(texts, r"UIScreen|UIDevice|UIApplication\.shared\.statusBar|\.main\.bounds|horizontalSizeClass|userInterfaceIdiom")
    r.case("IP-swipes-src.no-device-read", lambda: (not dev, "a device or screen read: %s" % dev if dev else "none (the layout comes from the space the app gets)"))
    duo = hits(texts, r"\b(466|678|951|669|469|402|874)\b")
    r.case("IP-swipes-src.no-duo-size", lambda: (not duo, "a screen size typed: %s" % duo if duo else "no Duo or phone size typed"))
    wait = hits(texts, r"asyncAfter|Task\.sleep|usleep\(|\bsleep\(|Timer\.scheduled|\.delay\(")
    r.case("IP-swipes-src.no-delay", lambda: (not wait, "a timer or wait on the commit path: %s" % wait if wait else "no timer, no sleep: feedback on the input frame (docs/MOTION.md rule 10)"))
    ink, fill = "WhooshPalette.onAccent" in strip, "WhooshPalette.selection" in strip
    pal = open(os.path.join(os.path.dirname(FOLDER), "..", "Design", "WhooshPalette.swift"), encoding="utf-8").read() if os.path.exists(os.path.join(os.path.dirname(FOLDER), "..", "Design", "WhooshPalette.swift")) else ""
    onacc = re.search(r"static let onAccent = ThemeColor\(light: (\S+), dark: (\S+)\)", pal)
    coach_part = strip.split("if let coach {")[1].split("\n        }\n        .foregroundStyle(ink)")[0] if "if let coach {" in strip else ""
    same = bool(onacc) and onacc.group(1).rstrip(",") == onacc.group(2).rstrip(")") and "foregroundStyle" not in coach_part and "opacity" not in coach_part
    r.case("IP-swipes-src.coach-same-in-both-themes", lambda: (same, "the coach line takes the strip's ink (onAccent, the same white in light and dark) with no colour or opacity of its own: it reads the same on the blue in both themes" if same else "the coach line has its own colour or opacity, or onAccent differs by theme: it can vanish on the blue in one theme"))
    r.case("IP-swipes-src.strip-colours", lambda: (ink and fill and "WhooshPalette.label" not in strip and "PhoneGround.snooze" not in strip,
           "the strip draws its word in WhooshPalette.onAccent (white) on WhooshPalette.selection: ink %s, fill %s" % (ink, fill)))
    haptics = re.findall(r"\.sensoryFeedback\(", row)
    short = re.search(r"sensoryFeedback\([^\n]*trigger: zone\)[^\n]*now == \.short", row)
    long_ = re.search(r"sensoryFeedback\([^\n]*trigger: zone\)[^\n]*now == \.long", row)
    r.case("IP-swipes-src.haptics", lambda: (len(haptics) == 2 and bool(short) and bool(long_), "%d haptics on the zone: short threshold %s, long threshold %s" % (len(haptics), bool(short), bool(long_))))
    named = re.search(r"\.accessibilityActions\s*\{[^}]*ForEach\(SwipeSlot\.allCases[^}]*commit\(slot\)", row, re.S)
    r.case("IP-swipes-src.named-actions", lambda: (bool(named), "the row's accessibility actions are one named Button per slot, each calling commit(slot)" if named else "`.accessibilityActions` is not a ForEach over SwipeSlot.allCases calling commit(slot)"))
    ends = re.search(r"\.onEnded\s*\{(.*?)\n            \}", row, re.S)
    ok1 = bool(ends) and "commit(slot)" in ends.group(1) and "onCommit(" not in ends.group(1)
    r.case("IP-swipes-src.one-commit", lambda: (ok1, "the release calls commit(slot), the one path the named actions call; it never calls onCommit( itself" if ok1 else "the release does not go through commit(slot), or it calls onCommit( itself"))
    guard = re.search(r"edgeGuard", row) and re.search(r"static let edgeGuard: CGFloat = ([0-9.]+)", metrics)
    r.case("IP-swipes-src.edge-guard", lambda: (bool(guard) and float(guard.group(1)) > 0 and "fromEdge" in row and "startLocation.x < SwipeMetrics.edgeGuard" in row,
           "a rightward drag that starts within %s pt of the screen's edge is left to the system" % (guard.group(1) if guard else "?")))
    def doors():
        miss = []
        if not (re.search(r"for slot in SwipeSlot\.allCases", feat) and 'swipe.\\(slot.rawValue)"]' in feat and 'swipe.\\(slot.rawValue).peek"]' in feat):
            miss.append("a swipe door or its .peek door")
        lines = re.findall(r'id: "([a-z-]+)"', code(texts.get("SnoozeRequest.swift", "")))
        doorl = re.search(r"for line in \[([^\]]*)\]", feat)
        have = re.findall(r'"([a-z-]+)"', doorl.group(1)) if doorl else []
        if sorted(lines) != sorted(have):
            miss.append("the Snooze lines %s have doors for %s" % (sorted(lines), sorted(have)))
        for ax in ("iphone-swipe-row.word", "iphone-swipe-row.snooze\"", "iphone-swipe-row.snooze.pick\"", "iphone-swipe-row.snooze.pick.confirm\"", "ids.line(c.id)"):
            if ax not in "".join(code(t) for t in texts.values()):
                miss.append("no drawn control carries " + ax)
        return not miss, "every drawn control has its act's id and every act its control" if not miss else "; ".join(miss)
    r.case("IP-swipes-src.doors", doors)
    plain = hits(texts, r"\.sheet\(item:|\.sheet\(isPresented:|\.fullScreenCover\(item:|\.fullScreenCover\(isPresented:")
    r.case("IP-swipes-src.sheet-guard", lambda: (not plain, "every sheet goes through the frame's guard (.phoneSheet), none plain" if not plain else "a plain sheet or cover (a late dismissal can wipe the next sheet): %s" % plain))
    side = "static let stripSide: CGFloat = 24" in code(texts.get("SwipeMetrics.swift", "")) and strip.count("SwipeMetrics.stripSide") >= 2
    r.case("IP-swipes-src.strip-side", lambda: (side, "the strip's word stands 24 pt from the edge (kit.css .swa)" if side else "the strip's side padding is not 24 pt (kit.css .swa)"))
    sheet2 = code(texts.get("SnoozeSheetPhone.swift", ""))
    pinned = ".safeAreaInset(edge: .bottom, spacing: 0) { if request.picking { foot } }" in sheet2 and "private var foot: some View" in sheet2 and sheet2.split("private var calendar")[1].split("private var foot")[0].count("Button") == 0 and "private var folded: Bool { request.picking && room > 0" in sheet2 and "if !folded {" in sheet2 and not re.search(r"\.frame\(height: *\d{3,}", sheet2)
    r.case("IP-swipes-src.snooze-button-pinned", lambda: (pinned, "the picker's main button is pinned at the sheet's foot (safeAreaInset, above the home line), outside the scrolling part; the quick lines fold away when the measured parts exceed the room the sheet gets; no device size typed" if pinned else "the main button scrolls with the content, or the lines never fold, or a size is typed: on a short screen the button is cut"))
    rules = "ForEach(choices) { c in line(c); rule }" in sheet2 and "WhooshPalette.separator" in sheet2
    ground = "PhoneGround.grouped.ignoresSafeArea()" in sheet2 and "SwipeMetrics.sheetRow" in sheet2 and "PhoneType.subhead" in sheet2 and "chevron" not in sheet2
    r.case("IP-swipes-src.sheet-inside", lambda: (ground, "the sheet's inside is the grouped grey, rows 47 tall, a short 15 pt grey value, no chevron (drawing 30, kit.css .sr)" if ground else "the sheet's inside departs from drawing 30 (ground, row height, value size or a chevron)"))
    signs = len(re.findall(r"Image\(systemName: [^)]*\)\.font\(\.system\(size: [^,]*, weight: PhoneMetrics\.groupSignWeight\)\)", sheet2))
    plain_signs = len(re.findall(r"Image\(systemName:", sheet2))
    r.case("IP-swipes-src.sheet-sign-weight", lambda: (signs == plain_signs and signs >= 2, "every sign of the Snooze sheet (%d) takes the frame's weight, PhoneMetrics.groupSignWeight (medium, drawing 30)" % signs if signs == plain_signs and signs >= 2 else "%d of %d signs of the Snooze sheet carry the frame's sign weight (a thin sign)" % (signs, plain_signs)))
    r.case("IP-swipes-src.sheet-rules", lambda: (rules, "a hairline (WhooshPalette.separator) under each Snooze line (drawing 30)" if rules else "the Snooze lines have no hairline between them"))
    pick24 = ".environment(\\.locale, PhoneTime.locale)" in sheet2
    r.case("IP-swipes-src.picker-24h", lambda: (pick24, "the date picker takes the same 24-hour locale as the lines (en_GB, TimeInWords.clock)" if pick24 else "the date picker draws the system's 12-hour time beside 24-hour lines"))
    live = "style == .live ? WhooshPalette.onAccent" in strip and "style == .live ? WhooshPalette.selection" in strip
    word = re.search(r"Text\(action\.word\(unread: unread\)\)\.font\(PhoneType\.callout\.font\(emphasized: true\)\)", strip)
    r.case("IP-swipes-src.strip-live", lambda: (live and bool(word), "the live strip is white (onAccent) on the selection fill, its word semibold at 16 (PhoneType.callout, emphasized)" if live and word else "the live strip is not onAccent on selection with the word callout emphasized (.s1 .sw .swa)"))
    sample = ": WhooshPalette.accent }" in strip and ": WhooshPalette.mine }" in strip and "enum SwipeStripStyle" in strip and "stripStyle: SwipeStripStyle = .live" in row
    r.case("IP-swipes-src.strip-sample", lambda: (sample, "the sample style is the accent ink on the `mine` tint, chosen by SwipeRow's `stripStyle:` input (.s1 .swrt .swa)" if sample else "no sample style: the strip has no accent-on-mine form or SwipeRow no `stripStyle:` input"))
    fit = ".presentationDetents(height > 0 ? [.height(height)" in sheet_code(texts) and "maxHeight: .infinity" not in sheet_code(texts) and "onGeometryChange" in sheet_code(texts) and "ScrollView" in sheet_code(texts)
    r.case("IP-swipes-src.sheet-height", lambda: (fit, "the Snooze sheet takes the height of its lines (a height detent from the content), no empty space under them" if fit else "the Snooze sheet is not sized to its content (a medium detent or a maxHeight: .infinity)"))
    reg = code(texts.get("SwipesPhoneRegistration.swift", ""))
    hook = 'FixtureEvents.name("reset")' in reg and "SnoozeRequest.shared.fixtureReset()" in reg and "SwipePeek.shared.fixtureReset()" in reg and "queue: nil" in reg
    r.case("IP-swipes-src.reset-hook", lambda: (hook, "the registration resets the Snooze sheet and the held pose on `fixture reset` (queue nil)" if hook else "SwipesPhoneRegistration.swift has no reset hook for SnoozeRequest and SwipePeek"))
    act = code(texts.get("SwipeAction.swift", ""))
    title = re.search(r"var title: String \{(.*?)\n    \}", act, re.S)
    mark = bool(title) and 'case .archive: Words.text("Mark done")' in title.group(1) and "word(unread" not in title.group(1)
    under = 'case .archive: Words.text("Done")' in act
    r.case("IP-swipes-src.act-names", lambda: (mark and under, "the archive act's name is \"Mark done\" (choices), its word under a row \"Done\" (drawings 3, 64)" if mark and under else "SwipeAction.title does not read \"Mark done\" for archive, or word(unread:) lost \"Done\""))
    snz, sheet = code(texts.get("SnoozeRequest.swift", "")), code(texts.get("SnoozeSheetPhone.swift", ""))
    own = "PhoneTime.ahead(date, locale: Locale(identifier: Words.current))" in snz and ".minute()" not in snz and "DateFormatter" not in snz and "TimeInWords.describe" not in snz
    r.case("IP-swipes-src.snooze-time", lambda: (own, "the Snooze values go through the frame's PhoneTime.ahead; the sheet has no formatter of its own" if own else "SnoozeRequest.swift does not use PhoneTime.ahead for the value, or keeps a formatter of its own"))
    title = "phoneText(SwipeMetrics.sheetTitle)" in sheet and re.search(r"static let sheetTitle = TextStyleToken\(size: 20,[^)]*weight: \.bold", code(texts.get("SwipeMetrics.swift", "")))
    r.case("IP-swipes-src.sheet-title", lambda: (bool(title), "the sheet's title is 20 pt bold, the drawn rule `.sheet h5` (kit.css)" if title else "the Snooze sheet's title is not 20 pt bold (`SwipeMetrics.sheetTitle`)"))
    fits = "ViewThatFits(in: .horizontal)" in strip and "Color.clear" in strip and "visible" in strip and "visible:" in row
    r.case("IP-swipes-src.coach-fits", lambda: (fits, "the coach line is shown only where it fits the uncovered width (ViewThatFits: never cut, never scaled)" if fits else "the coach line can be cut: no ViewThatFits with an empty alternative"))
    met = code(texts.get("SwipeMetrics.swift", ""))
    two = "static let coachLines = 2" in met and re.search(r"coachType = TextStyleToken\(size: 11\.5,", met) and "SwipeMetrics.coachType" in strip and "static func twoLines" in strip and "PhoneType.footnote" not in strip
    r.case("IP-swipes-src.coach-two-lines", lambda: (bool(two), "the coach line is 11.5 pt (brand.css .caps small), at most two lines, broken where the halves are most even" if two else "the coach line is not the board's 11.5 pt caption on two lines at most"))
    one = "var onPick: ((SnoozeWhen) -> Void)?" in sheet and "var ids: SnoozeSheetIds" in sheet
    # UNIT L1.1 (the lead, 26 Nov, s256/s260/s262 on 5cdeec4af: eighteen vertical drags that started on a line moved the list 0 points; the
    # line's simultaneous drag took each one): the line's swipe is the system's own pan, whose delegate lets it BEGIN only for a sideways move
    # (the edge's rightward start left to the back), so a vertical start is refused before it begins and the list's scroll takes it. L1.2: the
    # test copy's switch `--rig-line-swipe old|off`, read only with the test socket (PhoneRigDelay's rule), served as `gesture`.
    pan = code(texts.get("SwipeRowPan.swift", ""))
    try:
        reg = code(open(os.path.join(os.path.dirname(os.path.dirname(FOLDER)), "App", "PhoneRegistry.swift"), encoding="utf-8").read())
    except OSError:
        reg = ""
    sw = reg[reg.find("enum PhoneRigLineSwipe"):]
    shouldb = pan[pan.find("func gestureRecognizerShouldBegin"):]
    host = code(texts.get("SwipeListPan.swift", ""))
    host_q = host[host.find("func gestureRecognizerShouldBegin"):]
    line_needs = {"the system's pan": "struct SwipeRowPan: UIGestureRecognizerRepresentable" in pan and "UIPanGestureRecognizer()" in pan,
                  "begins only sideways": "let sideways = abs(t.x) > abs(t.y)" in shouldb and "let begins = sideways && !fromEdge" in shouldb
                      and "return begins" in shouldb and "SwipeMetrics.edgeGuard" in shouldb,
                  # RULING L1.5 (round 2, s263 on 676709bd6: the pan refused right and the list still got a quick flick too late): one build,
                  # several forms behind the switch; each form's line begins only sideways and the list's own pan waits for the line's to fail
                  # RULING L1.6 (round 3: the compiler has no simultaneous form for a UIKit recogniser): pan-wait in place of pan-sim, attached
                  # with gesture; the DEFAULT is the host form (SwiftUI holds no gesture of the line)
                  "the forms behind the switch": 'case "pan": content.gesture(pan)' in row and 'case "pan-wait": content.gesture(pan.waiting())' in row
                      and 'default: content.background(SwipeLineAnchor(pan: pan))' in row and 'case "old": content.simultaneousGesture(drag)' in row
                      and row.count(".simultaneousGesture(drag)") == 2 and ".simultaneousGesture(pan" not in row,
                  "pan-wait: the list's pan waits for the line's": "shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool" in pan
                      and "waitsForMe && Self.isScrollPan(other)" in pan,
                  "pan-host: one pan on the list's scroll view": "scroll.addGestureRecognizer(pan)" in host and "shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool" in host
                      and "let begins = sideways && !fromEdge" in host_q and "return begins" in host_q and "SwipeMetrics.edgeGuard" in host_q,
                  "the switch in the test copy only": 'args.firstIndex(of: "--rig-line-swipe")' in sw and 'info.environment["WHOOSH_SOCKET_DIR"]' in sw
                      and '["old", "off", "pan", "pan-wait", "pan-host"].contains(args[i + 1])' in sw and 'return "pan-host"' in sw and "pan-sim" not in sw,
                  "served": '"gesture": PhoneRigLineSwipe.mode' in code(texts.get("SwipeTouchCounts.swift", "")),
                  "the acts are today's": "commit(slot)" in row[row.find("private func release("):] and "SwipeMetrics.released(dx: dx, predicted:" in row[row.find("private func release("):]}
    r.case("IP-swipes-src.line-pan-sideways-only", lambda: (all(line_needs.values()), "L1: the line's swipe begins only sideways (SwipeRowPan.swift, SwipeRow.swift, PhoneRegistry.swift); missing %s"
                                                           % (sorted(k for k, v in line_needs.items() if not v) or "none")))
    # UNIT G1.1 (the lead's gesture measure, 26 Nov; the owner): what a line swipe decided and how far it moved, served on
    # `rows iphone-swipe-row.touch` from a PLAIN store no view reads (no observed value written on a move, no timer); the drag writes the counts in
    # its two callbacks and the one commit path writes the commit. Red first on 2b6a08761 (no record).
    touch = code(texts.get("SwipeTouchCounts.swift", ""))
    drag = row[row.find("private var drag: some Gesture"):row.find("private func settle()")]
    one_path = row[row.find("private func commit("):row.find("private var drag: some Gesture")]
    fields = ['touches', 'decided_sideways', 'decided_vertical', 'decided_edge', 'commits', 'settles', 'changes', 'last_row', 'last_decided', 'last_start_x', 'last_start_y', 'last_first_dx', 'last_first_dy', 'last_changes', 'last_max_dx', 'last_end', 'last_slot', 'last_ms', 'moving']
    lacks = [f for f in fields if '"%s":' % f not in touch]
    plain = "enum SwipeTouchCounts" in touch and not re.search(r"@Observable|@Published|ObservableObject|@State\b|Timer\b|DispatchQueue|Task\s*\{", touch)
    writes = {"began in drag": "SwipeTouchCounts.began(" in drag, "changed in drag": "SwipeTouchCounts.changed(" in drag,
              "ended in drag": "SwipeTouchCounts.ended(" in drag, "committed in commit": "SwipeTouchCounts.committed(" in one_path}
    served = '"iphone-swipe-row.touch": { _ in [SwipeTouchCounts.row] }' in feat
    r.case("IP-swipes-src.touch-record", lambda: (plain and served and not lacks and all(writes.values()),
                                                  "the touch record: a plain store %r, served %r, fields missing %s, writes %s" % (
                                                      plain, served, lacks or "none", sorted(k for k, v in writes.items() if not v) or "all there")))
    r.case("IP-swipes-src.one-sheet", lambda: (one, "the Snooze sheet takes its ids and what a pick does, so the open mail shows this one (docs/lanes/swipes.md Round 5)" if one else "SnoozeSheetPhone cannot be used by another screen (no `ids` or `onPick`)"))


# ---------------------------------------------------------------- the driven cases
def welcome_gate(r, welcome_left):
    landed = welcome_left(r.ctl) if welcome_left else r.ctl.uistate().get("surface")
    if landed == "iphone-welcome-accounts":
        r.cases.append(("IP-swipes-driven", "NOT JUDGED", REMEDY_WELCOME))
        return False
    return True


def pose_cases(r, before):
    """IP-swipes-1: the word under the row, white on the solid selection blue; the row leaves; the capsule."""
    first = before[0]
    tab = r.ctl.uistate().get("tab")
    # On the phone `measure` reads only the frames views publish with .whooshAx (never the accessibility tree: "0 accessibility elements walked"
    # for a plain accessibility id). The row's id is an accessibility id; the card publishes `<row>.card`. The rest frame is the card's, read BEFORE the pose.
    try:
        rest = r.frame(ROW(0) + ".card")
    except Exception as e:      # the case below says NOT JUDGED with this cause; the other cases go on
        rest = e
    r.ctl.click(SW(0, "right-short") + ".peek")
    r.settle(lambda: r.state().get("word"), "Done")
    st = r.state()
    r.case("IP-swipes-1.peek-word", lambda: (st.get("word") == "Done" and st.get("held_row") == ROW(0) and st.get("zone") == "short",
           "held %r in slot %r, zone %r, word %r (wanted Done, short)" % (st.get("held_row"), st.get("held_slot"), st.get("zone"), st.get("word"))))
    r.case("IP-swipes-1.peek-colours", lambda: (st.get("word_ink") == "onAccent" and st.get("fill") == "selection",
           "word ink %r on fill %r (wanted onAccent, the white, on selection, the solid blue)" % (st.get("word_ink"), st.get("fill"))))
    def under():
        sc = r.scale()
        if isinstance(rest, Exception):
            raise rest
        r.wait_for(lambda: abs((r.frame(ROW(0) + ".card")["x"] - rest["x"]) / sc - float(st["short_pt"])) < 1.5, True)      # the spring has arrived
        card, word = r.frame(ROW(0) + ".card"), r.frame(WORD)
        shifted, want = (card["x"] - rest["x"]) / sc, float(st["short_pt"])
        ok = shifted >= want * 0.9 and (word["x"] + word["w"]) / sc <= card["x"] / sc + 1
        return ok, "card shifted %.0f pt (the short act's width %.0f); the word's right edge %.0f, the card's left edge %.0f" % (shifted, want, (word["x"] + word["w"]) / sc, card["x"] / sc)
    r.case("IP-swipes-1.word-under-row", under)
    r.case("IP-swipes-5.tab-unchanged", lambda: (r.ctl.uistate().get("tab") == tab, "tab %r before and %r after a sideways pose on a row (rows own the sideways swipe)" % (tab, r.ctl.uistate().get("tab"))))
    r.ctl.click("iphone-swipe-row.release")
    r.case("IP-swipes-1.release", lambda: (r.wait_for(lambda: r.state().get("held_row"), "") == "", "the held pose lets go"))
    r.ctl.click(SW(0, "right-short"))
    t_swipe = r.clock.now()
    r.wait_for(lambda: r.ids()[:1] != [first["id"]], True)
    r.case("IP-swipes-1.done-leaves", lambda: (first["id"] not in r.ids() and r.ids() == [x["id"] for x in before[1:]],
           "row 0 was %s; the list is now %s (wanted every row but that one, in order)" % (first["id"], r.ids()[:3])))
    def capsule():
        r.wait_for(lambda: len(r.ctl.rows(UNDO)), 1)
        rows = r.ctl.rows(UNDO)
        text = rows[0]["text"] if rows else ""
        return text.startswith(CAPSULE_DONE), "the capsule reads %r (wanted it to open with %r)" % (text, CAPSULE_DONE)
    r.case("IP-swipes-1.capsule", capsule)
    def capsule_on_screen():
        """The capsule is drawn by InboxPhoneScreen (PhoneCapsule, `iphone-frame.undo`) for UNDO_SEND_DEFAULT_S: it must have a frame, clear of the foot bar (`iphone-frame.foot`)."""
        age = r.clock.now() - t_swipe
        window = (r.ctl.rows("iphone-frame.undo") or [{}])[0].get("window_s")
        cap, foot = r.frame("iphone-frame.undo"), r.frame("iphone-frame.foot")
        clear = cap["y"] + cap["h"] <= foot["y"] + 1
        return clear, "capsule y %.0f to %.0f, the foot bar starts at %.0f (wanted the capsule above it); read %.1f s after the swipe, window %s s" % (cap["y"], cap["y"] + cap["h"], foot["y"], age, window)
    r.case("IP-swipes-1.capsule-clear-of-bar", capsule_on_screen)


def undo_cases(r, before):
    """IP-swipes-2: Undo brings the swiped row back, in its place, in its state."""
    first = before[0]
    r.ctl.click("iphone-frame.undo.button")
    back = r.wait_for(lambda: r.ids(), [x["id"] for x in before])
    def restored():
        row = r.row(first["id"])
        ok = back == [x["id"] for x in before] and row is not None and row.get("unread") == first.get("unread") and row.get("pinned") == first.get("pinned")
        return ok, "list %s; %s unread %s pinned %s (before: unread %s pinned %s)" % (back[:3], first["id"], row and row.get("unread"), row and row.get("pinned"), first.get("unread"), first.get("pinned"))
    r.case("IP-swipes-2.undo-restores", restored)


SETTINGS, SW64 = "iphone-settings", "iphone-settings.swipes"
DEFAULT_ACT = {"right-short": "archive", "right-long": "read", "left-short": "snooze", "left-long": "label"}   # SwipeSettings.standard (screen 64)
PICKS = [("right-short", "pin"), ("right-long", "archive"), ("left-short", "read"), ("left-long", "snooze")]       # one non-default pick per slot
NO_SCREEN_64 = "Settings screen 64 (Swipes) is not in this build: its rows iphone-settings.swipes are absent, so a pick cannot be made; the settings part's patch is not applied"


class NoScreen64(Exception):
    pass


def settings_pick(r, slot, act):
    """The owner's way to change a swipe: inbox, Back to Mailboxes, Settings, Swipes (screen 64), the slot's line, its action; then Settings closes
    and the inbox opens again. Only screen 64's controls change the act. Raises NoScreen64 when the screen is not served; returns the act the inbox's own row reads back."""
    r.ctl.click("iphone-inbox.back")
    r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-mailboxes")
    r.ctl.click("iphone-mailboxes.settings")
    r.wait_for(lambda: r.ctl.uistate().get("surface"), SETTINGS)
    r.ctl.click("iphone-settings.row.swipes")
    if not r.wait_for(lambda: len(r.ctl.rows(SW64)) > 0, True):
        raise NoScreen64(NO_SCREEN_64)
    r.ctl.click("%s.%s" % (SW64, slot))
    r.ctl.click("%s.%s.%s" % (SW64, slot, act))
    r.ctl.click("iphone-settings.done")
    r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-mailboxes")
    r.ctl.click("iphone-mailboxes.all")
    r.wait_for(lambda: r.ctl.uistate().get("surface"), "iphone-inbox")
    return r.settle(lambda: {x["slot"]: x["action"] for x in r.ctl.rows(ACTS)}.get(slot), act)


def effect(r, slot, act, first):
    """What the swipe did to row 0 once the act is picked: (ok, words)."""
    if act == "archive":
        gone = r.wait_for(lambda: first["id"] in r.ids(), False) is False
        r.wait_for(lambda: len(r.ctl.rows(UNDO)), 1)
        rows = r.ctl.rows(UNDO)
        text = rows[0]["text"] if rows else ""
        return gone and text.startswith(CAPSULE_DONE), "%s left the list: %s; the capsule reads %r (wanted %r)" % (first["id"], gone, text, CAPSULE_DONE)
    if act == "pin":
        now = r.settle(lambda: (r.row(first["id"]) or {}).get("pinned"), not first.get("pinned"))
        return now == (not first.get("pinned")), "%s pinned was %s, now %s (Pin toggles pin)" % (first["id"], first.get("pinned"), now)
    if act == "read":
        now = r.settle(lambda: (r.row(first["id"]) or {}).get("unread"), not first.get("unread"))
        return now == (not first.get("unread")), "%s unread was %s, now %s (the read toggle)" % (first["id"], first.get("unread"), now)
    r.wait_for(lambda: len(r.ctl.rows(SNOOZE)), 1)                      # snooze: the sheet, then a line, then the capsule
    sheet = r.ctl.rows(SNOOZE)
    opened = bool(sheet) and sheet[0].get("mail") == first["id"]
    r.ctl.click("iphone-swipe-row.snooze.tomorrow")
    r.wait_for(lambda: first["id"] in r.ids(), False)
    rows = r.ctl.rows(UNDO)
    text = rows[0]["text"] if rows else ""
    return opened and text.startswith(CAPSULE_SNOOZED), "the Snooze sheet opened for %s: %s; after Tomorrow the capsule reads %r (wanted %r)" % (first["id"], opened, text, CAPSULE_SNOOZED)


def pick_cases(r, first):
    """IP-swipes-7: a pick on screen 64 changes what the swipe does in the inbox, for each of the four slots: the act, its word (the row's named
    action and the held pose) and its effect (row, capsule or sheet). The pick is put back by the same screen."""
    for slot, act in PICKS:
        cid = "IP-swipes-7.pick-" + slot
        r.reset()
        try:
            got = settings_pick(r, slot, act)
        except NoScreen64 as e:
            r.cases.append((cid, "NOT JUDGED", str(e)))
            continue
        except Exception as e:
            r.cases.append((cid, "NOT JUDGED", "%s: %s (the way to screen 64 and back did not complete)" % (type(e).__name__, e)))
            continue
        want = {"archive": WORDS["right-short"], "pin": "Pin", "read": long_word(first.get("unread")), "snooze": "Snooze"}[act]
        named = {x["slot"]: x["name"] for x in r.ctl.rows(ACTS)}.get(slot)
        r.ctl.click(SW(0, slot) + ".peek")
        r.settle(lambda: r.state().get("word"), want)
        pose = r.state().get("word")
        r.ctl.click("iphone-swipe-row.release")
        r.case(cid + ".act-and-word", lambda: (got == act and named == want and pose == want, "screen 64 picked %r for %s: the row reads act %r, its named action %r and its held pose %r (wanted %r, %r)" % (act, slot, got, named, pose, act, want)))
        r.ctl.click(SW(0, slot))
        r.case(cid, lambda: effect(r, slot, act, first))
        r.reset()
        try:
            settings_pick(r, slot, DEFAULT_ACT[slot])                      # put the pick back, by the same screen
        except Exception as e:
            r.cases.append((cid + ".restore", "NOT JUDGED", "%s: %s" % (type(e).__name__, e)))


def act_cases(r, before):
    """IP-swipes-4 and -6: the four acts are named actions; the long pose shows the second word; short left opens Snooze; Pin; Label."""
    first = before[0]
    def named():
        rows = r.ctl.rows(ACTS)
        got = {x["slot"]: (x["action"], x["name"]) for x in rows}
        want = {s: WORDS[s] for s in SLOTS}
        want["right-long"] = long_word(first.get("unread"))
        bad = ["%s: %s" % (s, got.get(s)) for s in SLOTS if got.get(s, ("", ""))[1] != want[s]]
        return not bad and len(rows) == 4, "the row's four named actions: %s (wanted %s)" % ({s: got.get(s, ("", ""))[1] for s in SLOTS}, want)
    r.case("IP-swipes-4.named-actions", named)
    def titles():
        rows = {x["slot"]: x.get("title") for x in r.ctl.rows(ACTS)}
        return rows.get("right-short") == CHOICE_DONE, "the choice name of the right-short act (menu, bar, Settings value) reads %r (wanted %r); the word under the row stays %r" % (rows.get("right-short"), CHOICE_DONE, WORDS["right-short"])
    r.case("IP-swipes-8.act-name", titles)
    r.ctl.click(SW(0, "right-long") + ".peek")
    r.settle(lambda: r.state().get("word"), WORDS["right-long"])
    lng = r.state()
    r.case("IP-swipes-4.long-word", lambda: (lng.get("word") == long_word(first.get("unread")) and lng.get("zone") == "long", "the long pose draws %r in zone %r (wanted the read toggle, long: the second act's word)" % (lng.get("word"), lng.get("zone"))))
    r.ctl.click("iphone-swipe-row.release")
    r.ctl.click(SW(0, "right-long"))
    def toggled():
        now = r.settle(lambda: (r.row(first["id"]) or {}).get("unread"), not first.get("unread"))
        return now == (not first.get("unread")), "%s unread was %s, now %s (the long right swipe toggles read)" % (first["id"], first.get("unread"), now)
    r.case("IP-swipes-4.long-act", toggled)
    pick_cases(r, first)
    r.reset()
    r.ctl.click(SW(0, "left-short"))
    r.wait_for(lambda: len(r.ctl.rows(SNOOZE)), 1)
    sheet = r.ctl.rows(SNOOZE)
    def sheet_case():
        lines = sheet[0].get("lines", []) if sheet else []
        return bool(sheet) and sheet[0].get("mail") == first["id"] and all(l in lines for l in SNOOZE_LINES), "the Snooze sheet is open for %s with lines %s (wanted %s among them)" % (sheet[0].get("mail") if sheet else None, lines, SNOOZE_LINES)
    r.case("IP-swipes-4.snooze-sheet", sheet_case)
    def times_case():
        times = sheet[0].get("times", []) if sheet else []
        # The drawing's values (drawing 30) and the frame's one time form (PhoneTime, for a time ahead): today and tomorrow the time alone ("18:00"), within 7 days the short weekday and the
        # time ("Sat 09:00"), beyond: day, short month, time ("23 Nov 08:00"). Never the words Today or Tomorrow, never a month before the day.
        form = r"\d\d:\d\d|[A-Z][a-z]{2} \d\d:\d\d|\d{1,2} [A-Z][a-z]{2} \d\d:\d\d|[A-Z][a-z]{2} \d{1,2} [A-Z][a-z]{2} \d\d:\d\d"
        bad = [t for t in times if not re.fullmatch(form, t)]
        return bool(times) and not bad, "the Snooze sheet's values read %s (wanted the frame's time form for a time ahead: the time alone, or the short weekday and the time, or day, short month and time; not: %s)" % (times, bad)
    r.case("IP-swipes-4.snooze-times", times_case)
    r.ctl.click("iphone-swipe-row.snooze.pick")
    r.wait_for(lambda: bool(r.ctl.rows(SNOOZE)) and r.ctl.rows(SNOOZE)[0].get("picking"), True)
    def calendar_case():
        """With the calendar open the title is on screen and no line crosses the handle (the sheet's top edge): every frame starts at or below the sheet's own top."""
        top = r.frame("iphone-swipe-row.snooze")["y"]
        title = r.frame("iphone-swipe-row.snooze.title")
        lines = {}
        for l in sheet[0].get("lines", []):
            try:
                lines[l] = r.frame("iphone-swipe-row.snooze." + l)         # a line the sheet folded away (a short screen) has no frame: it cannot cross the handle
            except Exception:
                pass
        above = [n for n, f in list(lines.items()) + [("title", title)] if f["y"] < top - 1]
        return not above, "calendar open: the sheet's top edge at %.0f, the title at %.0f; above the edge: %s (wanted none)" % (top, title["y"], above or "none")
    r.case("IP-swipes-4.calendar-open", calendar_case)
    def button_whole():
        """With the calendar open the sheet's main button lies WHOLE inside the sheet's visible box and inside the screen (the closed Duo's film: its top 10 pt showed, no word)."""
        sh, b = r.frame("iphone-swipe-row.snooze"), r.frame("iphone-swipe-row.snooze.pick.confirm")
        screen = float((r.ctl.rows("iphone-frame.state") or [{}])[0].get("space_h", 0)) or None
        inside = b["y"] >= sh["y"] - 0.5 and b["y"] + b["h"] <= sh["y"] + sh["h"] + 0.5 and b["h"] > 0
        on_screen = screen is None or b["y"] + b["h"] <= screen + 0.5
        return inside and on_screen, "calendar open: the sheet's box is %.0f to %.0f, the main button %.0f to %.0f (screen %s): whole inside the sheet %s, inside the screen %s (wanted both)" % (sh["y"], sh["y"] + sh["h"], b["y"], b["y"] + b["h"], "%.0f" % screen if screen else "not served", inside, on_screen)
    r.case("IP-swipes-4.snooze-button-whole", button_whole)
    r.ctl.click("iphone-swipe-row.snooze.pick")
    r.ctl.click("iphone-swipe-row.snooze.tomorrow")
    def snoozed():
        gone = r.wait_for(lambda: first["id"] in r.ids(), False) is False
        rows = r.ctl.rows(UNDO)
        return gone and bool(rows) and rows[0]["text"].startswith(CAPSULE_SNOOZED) and not r.ctl.rows(SNOOZE), "%s left the list: %s; the capsule reads %r; the sheet is %s" % (first["id"], gone, rows[0]["text"] if rows else None, "closed" if not r.ctl.rows(SNOOZE) else "still open")
    r.case("IP-swipes-4.snooze-leaves", snoozed)
    r.reset()
    r.ctl.click(SW(0, "left-long"))
    r.case("IP-swipes-6.label-picker", lambda: (r.wait_for(lambda: r.ctl.uistate().get("overlay"), "iphone-label-picker") == "iphone-label-picker", "the left long swipe opens the label picker over the mail (overlay %r)" % r.ctl.uistate().get("overlay")))


def coach_cases(r, before):
    """IP-swipes-6: one coach line on the first three swipes, then none."""
    r.reset()
    r.ctl.click(SW(0, "right-short") + ".peek")
    r.settle(lambda: r.state().get("held_row"), ROW(0))
    st = r.state()
    r.case("IP-swipes-6.coach-first", lambda: (st.get("coaching") is True and st.get("coach_line") == COACH % long_word(before[0].get("unread")), "coaching %r, the line %r (wanted %r)" % (st.get("coaching"), st.get("coach_line"), COACH % long_word(before[0].get("unread")))))
    def coach_fits(slot, rest):
        """The hint sits inside the strip the shifted card uncovers. Frames are read RELATIVE to the row's rest frame (the card at rest, read before the pose) and in points:
        the published frames are not in screen coordinates (int14b read -105 to -9 against a strip 0 to -73), so an absolute 0 is no edge."""
        sc = r.scale()
        # The pose's spring and the release of the pose before it are still moving for a moment (a slow frame under load): a frame read mid-spring is the OLD pose's
        # (int local6 read the card 73 pt on the wrong side while the right pose was still returning). Wait until the card stands at this pose's shift, then read.
        want = float(r.state().get("short_pt", 128)) * (1 if slot.startswith("right") else -1)
        r.wait_for(lambda: abs((r.frame(ROW(0) + ".card")["x"] - rest["x"]) / sc - want) < 1.5, True)
        card, coach = r.frame(ROW(0) + ".card"), r.frame("iphone-swipe-row.coach")
        c0, c1, card_x = (coach["x"] - rest["x"]) / sc, (coach["x"] + coach["w"] - rest["x"]) / sc, (card["x"] - rest["x"]) / sc
        width = rest["w"] / sc
        if slot.startswith("right"):
            ok, strip = c0 >= -1 and c1 <= card_x + 1, "0 to %.0f" % card_x
        else:
            ok, strip = c0 >= card_x + width - 1 and c1 <= width + 1, "%.0f to %.0f" % (card_x + width, width)
        return ok, "the hint spans %.0f to %.0f pt from the row's rest edge; the uncovered strip is %s (card shifted %.0f pt; hint %.0f pt wide; scale %.2f)" % (c0, c1, strip, card_x, c1 - c0, sc)
    r.ctl.click("iphone-swipe-row.release")
    r.settle(lambda: r.state().get("held_row"), "")
    rest_r = r.frame(ROW(0) + ".card")                  # the card at rest: the origin every hint position is read from
    r.ctl.click(SW(0, "right-short") + ".peek")
    r.settle(lambda: r.state().get("held_row"), ROW(0))
    r.case("IP-swipes-6.coach-fits-right", lambda: coach_fits("right-short", rest_r))
    def coach_lines(slot):
        """The coach text stands on one or two lines in the short zone (never three): its frame's height over the line height of the board's caption (SwipeMetrics.coachLinePt)."""
        sc = r.scale()
        line = float(re.search(r"coachLinePt: CGFloat = ([0-9.]+)", open(os.path.join(ROOT, "Sources", "Features", "SwipesPhone", "SwipeMetrics.swift"), encoding="utf-8").read()).group(1))
        h = r.frame("iphone-swipe-row.coach")["h"] / sc
        lines = round(h / line)
        return 1 <= lines <= 2 and h <= 2 * line + 2, "the coach text in the %s zone is %.0f pt tall: %d line(s) of %.0f pt (wanted 1 or 2, never 3; English is shown, it fits)" % (slot, h, lines, line)
    r.case("IP-swipes-6.coach-lines-right", lambda: coach_lines("right short"))
    r.ctl.click("iphone-swipe-row.release")
    r.ctl.click(SW(0, "left-short") + ".peek")
    r.settle(lambda: r.state().get("held_row"), ROW(0))
    r.case("IP-swipes-6.coach-fits-left", lambda: coach_fits("left-short", rest_r))
    r.case("IP-swipes-6.coach-lines-left", lambda: coach_lines("left short"))
    r.ctl.click("iphone-swipe-row.release")
    for _ in range(int(st.get("coach_swipes", 3))):
        r.ctl.click(SW(0, "right-long"))
    r.ctl.click(SW(0, "right-short") + ".peek")
    r.settle(lambda: r.state().get("held_row"), ROW(0))
    end = r.state()
    r.case("IP-swipes-6.coach-stops", lambda: (end.get("coaching") is False and end.get("coach_line") == "", "after %s swipes: coaching %r, the line %r (wanted none)" % (end.get("coach_seen"), end.get("coaching"), end.get("coach_line"))))
    r.ctl.click("iphone-swipe-row.release")


def reset_case(r):
    """IP-swipes-9: the worst leftover a check or a picture can leave (the Snooze sheet open and a row held in a pose) is gone after `fixture reset`, and a key answers."""
    r.ctl.click(SW(0, "left-short"))
    r.wait_for(lambda: len(r.ctl.rows(SNOOZE)), 1)
    r.ctl.click(SW(0, "right-short") + ".peek")
    r.settle(lambda: r.state().get("held_row"), ROW(0))
    left = (len(r.ctl.rows(SNOOZE)), r.state().get("held_row"))
    r.ctl.send("fixture", "reset")
    r.wait_for(lambda: (len(r.ctl.rows(SNOOZE)), r.state().get("held_row")), (0, ""))
    sheet, held = len(r.ctl.rows(SNOOZE)), r.state().get("held_row")
    r.ctl.click(SW(0, "right-short") + ".peek")
    answers = r.settle(lambda: r.state().get("held_row"), ROW(0))
    r.ctl.click("iphone-swipe-row.release")
    r.case("IP-swipes-9.reset", lambda: (left == (1, ROW(0)) and sheet == 0 and held == "" and answers == ROW(0),
           "with the sheet open and a pose held (%s), `fixture reset` leaves %d sheets and held %r; then a key answers: held %r (wanted 0, '', then the row)" % (left, sheet, held, answers)))


def edge_case(r):
    st = r.state()
    r.case("IP-swipes-5.edge-guard", lambda: (float(st.get("edge_guard_pt", 0)) > 0, "a rightward drag that starts within %s pt of the screen's edge is the system's, not the row's" % st.get("edge_guard_pt")))


def driven_cases(r):
    before = r.reset()
    if not before:
        r.cases.append(("IP-swipes-driven", "NOT JUDGED", "the inbox lists no row"))
        return
    pose_cases(r, before)
    undo_cases(r, before)
    act_cases(r, before)
    coach_cases(r, before)
    edge_case(r)
    reset_case(r)
    r.reset()


def median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2]


TIMING_RUNS = 3


def timing_cases(r):
    """IP-swipes-3: the commit of each swipe under INTERACTION_COMMIT_MS, judged on the ACT: the click's time minus the socket's own round trip,
    measured in the same run on a click that does nothing (iphone-swipe-row.release). Both numbers and the app's phase probe (when it answers) are said."""
    limit = r.limit
    for slot in SLOTS:
        trips, swipes = [], []
        for _ in range(TIMING_RUNS):
            r.reset()
            r.ctl.rows(LIST)
            t0 = r.clock.perf()
            r.ctl.click("iphone-swipe-row.release")
            trips.append((r.clock.perf() - t0) * 1000.0)
            t0 = r.clock.perf()
            r.ctl.click(SW(0, slot))
            swipes.append((r.clock.perf() - t0) * 1000.0)
        trip, whole = median(trips), median(swipes)
        act = max(0.0, whole - trip)
        try:
            phases = " phases: %s" % str(r.ctl.measure("mac-main.interaction.phases"))[:300]
        except Exception:
            phases = " (the app's phase probe did not answer)"
        r.case("IP-swipes-3.commit-" + slot, lambda: (act <= limit, "%s: the swipe's own time %.0f ms (click %.0f ms minus the socket's round trip %.0f ms, medians of %d); INTERACTION_COMMIT_MS %d.%s" % (slot, act, whole, trip, TIMING_RUNS, limit, phases)))
    r.reset()


def judge(ctl, clock, argv, env, folder=FOLDER, welcome_left=None, limit=None, catalogue=None, capsule=None, additions=None):
    r = Run(ctl, clock)
    r.limit = limit if limit is not None else _limit()
    source_cases(r, folder, catalogue, capsule, additions)
    if ctl is None:
        r.cases.append(("IP-swipes-driven", "NOT JUDGED", "no app socket: run inside scripts/iphone-rig.sh (WHOOSH_SOCKET_DIR)"))
        return r.cases
    if not welcome_gate(r, welcome_left):
        return r.cases
    try:
        (timing_cases if "--timing" in argv else driven_cases)(r)
    except Exception as e:      # a door or row the app does not serve (the part's patch not applied): not judged, never green
        r.cases.append(("IP-swipes-driven", "NOT JUDGED", "%s: %s" % (type(e).__name__, e)))
    return r.cases


def _limit():
    from lib.fixture import const
    return const("INTERACTION_COMMIT_MS")


def report(cases):
    for cid, verdict, detail in cases:
        print("%-36s %-10s %s" % (cid, verdict, detail))
    print(PICTURES)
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


# ---------------------------------------------------------------- the selftest: a stand-in phone written from the plan and the journeys, never from the app
class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def now(self):
        return self.t

    def perf(self):
        return self.t

    def sleep(self, d):
        self.t += max(0.0, d)


class StandIn:
    """The phone as the plan says it behaves; each mutant is one way a wrong build behaves. Rows are the fixture's list (pinned first)."""
    WIDTH, ROWH, SHORT, EDGE = 402.0, 90.0, 128.0, 20.0
    DEFAULT = {"right-short": "archive", "right-long": "read", "left-short": "snooze", "left-long": "label"}
    NAME = {"archive": "Done", "pin": "Pin", "read": "Mark unread", "snooze": "Snooze", "label": "Label"}

    def __init__(self, mut, clock):
        from lib.fixture import ROWS
        self.t_warm = clock.t + 0.3
        self.mut, self.clock, self.base = set(mut), clock, [dict(id=m["id"], unread=m["unread"], pinned=m.get("pinned", False), account=m["account"], sender=m.get("sender", m["id"])) for m in ROWS]
        self.reset()

    def has(self, m):
        return m in self.mut

    def reset(self):
        self.mail = [dict(x) for x in self.base]
        keep = (self.held, self.sheet) if self.has("reset-keeps-state") and hasattr(self, "held") else (None, None)
        self.undo, self.held, self.sheet, self.overlay, self.tab = None, keep[0], keep[1], None, "primary"
        self.coach_seen = 0
        self.acts = dict(self.DEFAULT)
        self.surface, self.page, self.open_slot = "iphone-inbox", "", ""
        self.picking = False

    def coaching(self):
        return not self.has("coach-never") and self.coach_seen < 3

    def act_of(self, slot):
        return self.acts[slot]

    def word_of(self, slot):
        a = self.DEFAULT[slot] if self.has("pick-word-stale") else self.act_of(slot)
        if a == "archive" and self.has("word-is-archive"):
            return "Archive"
        if a == "read":
            return long_word(self.mail[0]["unread"])
        return self.NAME[a]

    def uistate(self):
        return {"surface": self.surface, "overlay": self.overlay, "tab": self.tab}

    def send(self, verb, *args):
        if (verb, args) == ("fixture", ("reset",)):
            self.reset()
            return {"ok": True}
        raise RuntimeError("not modelled: %s %s" % (verb, args))

    def rows_of(self, ax):
        if ax == "iphone-frame.state":
            return [{"scale": 1.0}]
        if ax == LIST:
            return [dict(ax=ROW(i), id=x["id"], sender=x["sender"], unread=x["unread"], pinned=x["pinned"], account=x["account"]) for i, x in enumerate(self.mail)]
        if ax == "iphone-frame.undo":
            return [{"ax": ax, "window_s": 10.0}] if self.undo else []
        if ax == UNDO:
            return [{"ax": UNDO, "text": "%s · %s" % (self.undo["verb"], self.undo["sender"]), "button": "Undo"}] if self.undo else []
        if ax == ACTS:
            slots = [s for s in SLOTS if not (s == "right-long" and self.has("action-removed"))]
            return [{"ax": "iphone-swipe-row.acts." + s, "slot": s, "action": self.act_of(s), "name": self.word_of(s), "title": ("Done" if self.has("title-is-done") else "Mark done") if self.act_of(s) == "archive" else self.NAME[self.act_of(s)]} for s in slots]
        if ax == SW64:
            if self.has("no-screen-64") or self.surface != "iphone-settings" or self.page != "swipes":
                return []
            return [{"ax": SW64 + "." + s, "slot": s, "action": self.act_of(s), "open": self.open_slot == s} for s in SLOTS]
        if ax == SNOOZE:
            lines = ["later-today", "tomorrow", "weekend", "next-week"]
            if self.has("sheet-lines-missing"):
                lines.remove("next-week")
            times = [("Today 17:30" if self.has("values-old-form") else "17:30"), "08:0" if self.has("time-minute-bare") else ("Tomorrow 08:00" if self.has("values-old-form") else "08:00"), "Sat 09:00", ("Mon, Nov 23 08:00" if self.has("values-old-form") else "Mon 08:00")]
            return [{"ax": SNOOZE, "mail": self.sheet, "picking": self.picking, "lines": lines, "times": times}] if self.sheet else []
        if ax == STATE:
            return [self.state_row()]
        raise RuntimeError("rows %s: not modelled" % ax)

    def rows(self, ax):
        return self.rows_of(ax)

    def state_row(self):
        row = {"ax": STATE, "held_row": "", "held_slot": "", "fill": "selection", "word_ink": "onAccent", "coaching": self.coaching(), "coach_seen": self.coach_seen,
               "coach_swipes": 3, "short_pt": self.SHORT, "long_pt": 2 * self.SHORT, "edge_guard_pt": 0.0 if self.has("row-swipe-starts-at-x0") else self.EDGE}
        if self.held:
            slot = self.held[1]
            long = slot.endswith("long")
            word = self.word_of("right-short" if self.has("long-shows-first-word") and long else slot)
            row.update(held_row=self.held[0], held_slot=slot, zone="long" if long else "short", word=word,
                       action=self.act_of(slot), offset=(1 if slot.startswith("right") else -1) * self.SHORT * (2 if long else 1))
            row["coach_line"] = (COACH % self.word_of(slot.split("-")[0] + "-long")) if self.coaching() and not long else ""
            if self.has("ink-not-white"):
                row["word_ink"] = "label"
            if self.has("fill-not-selection"):
                row["fill"] = "snooze"
        return row

    def index_of(self, ax):
        m = re.match(r"iphone-inbox\.list\.row\.(\d+)", ax)
        return int(m.group(1)) if m else None

    def click(self, ax):
        self.clock.t += 0.004 + (0.060 if self.has("slow-commit") and ".swipe." in ax and not ax.endswith(".peek") else 0.0) + (0.060 if self.has("slow-socket") else 0.0)
        if ax == "iphone-swipe-row.release":
            self.held = None
        elif ax == "iphone-inbox.back":
            self.surface = "iphone-mailboxes"
        elif ax == "iphone-mailboxes.settings":
            self.surface, self.page = "iphone-settings", ""
        elif ax == "iphone-settings.row.swipes" and self.surface == "iphone-settings":
            self.page = "swipes"
        elif ax == "iphone-settings.done":
            self.surface, self.page, self.open_slot = "iphone-mailboxes", "", ""
        elif ax == "iphone-mailboxes.all":
            self.surface = "iphone-inbox"
        elif ax.startswith(SW64 + ".") and self.surface == "iphone-settings" and self.page == "swipes" and not self.has("no-screen-64"):
            parts = ax[len(SW64) + 1:].split(".")
            if len(parts) == 1:
                self.open_slot = parts[0] if self.open_slot != parts[0] else ""
            elif self.open_slot == parts[0] and not self.has("settings-pick-ignored"):
                self.acts["right-short" if self.has("settings-pick-wrong-slot") else parts[0]] = parts[1]
                self.open_slot = ""
        elif ax == "iphone-swipe-row.coach.reset":
            self.coach_seen = 0
        elif ax == "iphone-frame.undo.button" and self.undo:
            u, self.undo = self.undo, None
            row = dict(u["row"])
            if self.has("undo-restores-state"):
                row["unread"] = not row["unread"]
            self.mail.insert(len(self.mail) if self.has("undo-puts-row-last") else u["at"], row)
        elif ax == "iphone-swipe-row.snooze.pick" and self.sheet:
            self.picking = not self.picking
        elif ax.startswith("iphone-swipe-row.snooze.") and self.sheet:
            if ax.endswith("tomorrow"):
                self.remove(next(i for i, x in enumerate(self.mail) if x["id"] == self.sheet), "Snoozed")
            self.sheet, self.picking = None, False
        elif ".swipe." in ax:
            i, rest = self.index_of(ax), ax.split(".swipe.")[1]
            slot, peek = (rest[:-5], True) if rest.endswith(".peek") else (rest, False)
            if peek:
                self.held = (ROW(i), slot)
                self.peek_at = self.clock.t
                if self.has("sideways-changes-tab"):
                    self.tab = "all"
            else:
                self.held = None
                self.swipe(i, slot)
        return {"ok": True}

    def remove(self, i, verb):
        x = self.mail.pop(i)
        if not self.has("no-capsule") or verb != "Marked done":
            self.undo = {"verb": verb, "sender": x["sender"], "row": x, "at": i}

    def swipe(self, i, slot):
        if self.has("swipe-does-nothing"):
            return
        if self.coaching() and not self.has("coach-forever"):
            self.coach_seen += 1
        j = min(i + 1, len(self.mail) - 1) if self.has("swipe-acts-on-next-row") else i
        act = self.DEFAULT[slot] if self.has("pick-act-stale") else self.act_of(slot)
        if act == "archive":
            self.remove(j, "Archived" if (self.has("capsule-says-archived") or (self.has("pick-capsule-stale") and slot != "right-short")) else "Marked done")
        elif act == "pin" and not self.has("pin-not-toggled"):
            self.mail[j]["pinned"] = not self.mail[j]["pinned"]
        elif act == "read" and not self.has("long-act-does-nothing"):
            self.mail[j]["unread"] = not self.mail[j]["unread"]
        elif act == "snooze" and not self.has("left-short-no-sheet"):
            self.sheet = self.mail[j]["id"]
        elif act == "snooze":
            self.remove(j, "Snoozed")
        elif act == "label" and not self.has("label-opens-nothing"):
            self.overlay = "iphone-label-picker"

    def measure(self, ax):
        if self.has("tree-never") or (self.has("tree-warms-up") and self.clock.t < self.t_warm):
            raise RuntimeError("no measurement at %s: nothing on screen carries that id (0 accessibility elements walked)" % ax)
        i = self.index_of(ax)
        held = self.held
        shifted = 0.0
        lagging = (self.has("card-stuck") and held) or (getattr(self, "peek_at", None) is not None and self.clock.t - self.peek_at < 0.4 and held)
        if lagging:
            shifted = 73.0 if held[1].startswith("left") else -73.0            # the OLD pose still returning: the wrong side, as the device read
        elif held and not self.has("card-does-not-shift"):
            shifted = (1 if held[1].startswith("right") else -1) * self.SHORT * (2 if held[1].endswith("long") else 1)
        if ax == WORD:
            wx = (24.0 if held and held[1].startswith("right") else self.WIDTH - 24.0 - 70.0)
            if self.has("word-over-the-row"):
                wx = self.WIDTH / 2
            return {"frame": {"x": wx, "y": 100.0, "w": 70.0, "h": 24.0}}
        if ax.endswith(".card") and i is not None and i >= 6:
            raise RuntimeError("no measurement at %s: off screen" % ax)
        if ax.endswith(".card") and i is not None:   # published by SwipeRow (.whooshAx)
            return {"frame": {"x": shifted, "y": 100.0 + i * self.ROWH, "w": self.WIDTH, "h": self.ROWH}}
        if ax == "iphone-swipe-row.coach" and held and self.coaching() and not held[1].endswith("long"):
            w = 200.0 if self.has("coach-cut") else 96.0
            return {"frame": {"x": 16.0 if held[1].startswith("right") else 290.0, "y": 130.0, "w": w, "h": 42.0 if self.has("coach-three-lines") else 28.0}}
        if ax == "iphone-swipe-row.snooze.pick.confirm" and self.sheet and self.picking:
            return {"frame": {"x": 16.0, "y": 790.0 if self.has("confirm-cut") else 735.0, "w": 370.0, "h": 50.0}}
        if ax.startswith("iphone-swipe-row.snooze") and self.sheet and not ax.endswith(".pick") and ".confirm" not in ax:
            if ax == "iphone-swipe-row.snooze":
                return {"frame": {"x": 0.0, "y": 300.0, "w": 402.0, "h": 500.0}}
            idx = ["title", "later-today", "tomorrow", "weekend", "next-week"]
            name = ax.rsplit(".", 1)[1]
            y = 310.0 + 44.0 * (idx.index(name) if name in idx else 5)
            return {"frame": {"x": 0.0, "y": y - (120.0 if self.has("sheet-content-up") and self.picking else 0.0), "w": 402.0, "h": 44.0}}
        if ax == "iphone-frame.foot":
            return {"frame": {"x": 0.0, "y": 780.0, "w": self.WIDTH, "h": 94.0}}
        if ax == "iphone-frame.undo" and self.undo:
            return {"frame": {"x": 16.0, "y": 810.0 if self.has("capsule-under-bar") else 700.0, "w": 370.0, "h": 56.0}}
        if i is not None:
            raise RuntimeError("no measurement at %s: nothing on screen carries that id (0 accessibility elements walked)" % ax)
        raise RuntimeError("no measurement at %s" % ax)


def standin_catalogue(folder, missing=None):
    """A catalogue holding every sentence the folder passes to Words.text in 14 languages (minus `missing`): the stand-in's own, never the app's."""
    words = {w for t in read_folder(folder).values() for w in re.findall(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"', code(t))}
    return {w: LANGS for w in words if w != missing}


def standin_run(mut=(), folder=FOLDER, timing=False):
    clock = FakeClock()
    phone = StandIn(mut, clock)
    welcome = (lambda c: "iphone-welcome-accounts") if "welcome-stays" in mut else (lambda c: "iphone-inbox")
    out = {}
    cat = standin_catalogue(folder, "This weekend" if ("catalogue-missing" in mut or "additions-short" in mut) else None)
    for cid, verdict, detail in judge(phone, clock, ["--timing"] if timing else [], {}, folder=folder, welcome_left=welcome, limit=50, catalogue=cat, additions=({"This weekend": LANGS - 1} if "additions-short" in mut else {}), capsule=(".whooshGlass(in: Capsule())\n" + CAPSULE_CLEAN if "capsule-see-through" in mut else CAPSULE_CLEAN)):
        out.setdefault(cid, []).append(verdict)
    return out


SRC_MUTANTS = {
    "src-haptic-short": ("SwipeRow.swift", ".sensoryFeedback(.impact(weight: .light), trigger: zone) { _, now in now == .short }", ""),
    "src-haptic-long": ("SwipeRow.swift", ".sensoryFeedback(.impact(weight: .medium), trigger: zone) { _, now in now == .long }", ""),
    "src-named-actions": ("SwipeRow.swift", "ForEach(SwipeSlot.allCases, id: \\.self) { slot in", "ForEach([SwipeSlot.rightShort, SwipeSlot.leftShort], id: \\.self) { slot in"),
    "src-second-commit-path": ("SwipeRow.swift", "                commit(slot)                                    // state first, on this frame", "                onCommit(slot, acts.action(slot))"),
    "src-no-edge-guard": ("SwipeRow.swift", "v.startLocation.x < SwipeMetrics.edgeGuard && ", ""),
    "src-hand-colour": ("SwipeStrip.swift", "style == .live ? WhooshPalette.onAccent", "style == .live ? Color(red: 1, green: 1, blue: 1)"),
    "src-live-ink-accent": ("SwipeStrip.swift", "style == .live ? WhooshPalette.onAccent", "style == .live ? WhooshPalette.accent"),
    "src-word-light": ("SwipeStrip.swift", "PhoneType.callout.font(emphasized: true)", "PhoneType.callout.font(emphasized: false)"),
    "src-sample-filled": ("SwipeStrip.swift", "style == .live ? WhooshPalette.selection : WhooshPalette.mine", "style == .live ? WhooshPalette.selection : WhooshPalette.selection"),
    "src-literal-word": ("SwipeStrip.swift", "Text(action.word(unread: unread))", "Text(\"Done\")"),
    "src-inner-stack": ("SnoozeSheetPhone.swift", None, "\nstruct SnoozeSheetStack: View { var body: some View { NavigationStack { EmptyView() } } }\n"),
    "src-timer": ("SwipeCommit.swift", None, "\nfunc later() { DispatchQueue.main.asyncAfter(deadline: .now() + 0.06) { } }\n"),
    "src-device-read": ("SwipeRow.swift", None, "\nlet screenWidth = UIScreen.main.bounds.width\n"),
    "src-duo-size": ("SwipeMetrics.swift", None, "\nlet duoClosedWidth = 466\n"),
    "src-ink-label": ("SwipeStrip.swift", "style == .live ? WhooshPalette.onAccent", "style == .live ? WhooshPalette.label"),
    "src-minute-bare": ("SnoozeRequest.swift", "PhoneTime.ahead(date, locale: Locale(identifier: Words.current))", "date.formatted(.dateTime.hour().minute())"),
    "src-title-small": ("SnoozeSheetPhone.swift", "phoneText(SwipeMetrics.sheetTitle)", "phoneText(PhoneType.headline)"),
    "src-coach-cut": ("SwipeStrip.swift", "ViewThatFits(in: .horizontal) {", "Group {"),
    "src-coach-footnote": ("SwipeStrip.swift", "SwipeMetrics.coachType.font(emphasized: false)", "PhoneType.footnote.font(emphasized: false)"),
    "src-sheet-not-shared": ("SnoozeSheetPhone.swift", "var onPick: ((SnoozeWhen) -> Void)?", "var onPickRemoved: Int = 0"),
    "src-title-is-done": ("SwipeAction.swift", 'case .archive: Words.text("Mark done")', 'case .archive: Words.text("Done")'),
    "src-no-reset-hook": ("SwipesPhoneRegistration.swift", 'FixtureEvents.name("reset")', 'FixtureEvents.name("resetx")'),
    "src-sheet-medium": ("SnoozeSheetPhone.swift", ".presentationDetents(height > 0 ? [.height(height), .large] : [.medium, .large])", ".presentationDetents([.medium, .large])"),
    "src-no-rules": ("SnoozeSheetPhone.swift", "ForEach(choices) { c in line(c); rule }", "ForEach(choices) { c in line(c) }"),
    "src-picker-12h": ("SnoozeSheetPhone.swift", ".environment(\\.locale, PhoneTime.locale)", ""),
    "src-strip-side-16": ("SwipeMetrics.swift", "static let stripSide: CGFloat = 24", "static let stripSide: CGFloat = 16"),
    "src-sheet-white": ("SnoozeSheetPhone.swift", "PhoneGround.grouped.ignoresSafeArea()", "PhoneGround.list.ignoresSafeArea()"),
    "src-button-in-scroll": ("SnoozeSheetPhone.swift", ".safeAreaInset(edge: .bottom, spacing: 0) { if request.picking { foot } }", ".padding(.bottom, 0)"),
    "src-lines-never-fold": ("SnoozeSheetPhone.swift", "private var folded: Bool { request.picking && room > 0", "private var folded: Bool { false && request.picking && room > 0"),
    "src-coach-own-ink": ("SwipeStrip.swift", ".multilineTextAlignment(rightward ? .leading : .trailing)", ".multilineTextAlignment(rightward ? .leading : .trailing).foregroundStyle(WhooshPalette.label)"),
    "src-plain-sheet": ("SwipeRow.swift", ".phoneSheet(isPresented: sheetOpen)", ".sheet(isPresented: sheetOpen)"),
    "src-thin-sign": ("SnoozeSheetPhone.swift", ".font(.system(size: PhoneType.body.size, weight: PhoneMetrics.groupSignWeight)).foregroundStyle(WhooshPalette.secondaryLabel).frame(width: PhoneMetrics.tick)   //", ".foregroundStyle(WhooshPalette.secondaryLabel).frame(width: PhoneMetrics.tick)   //"),
    "src-door-missing": ("SwipesPhoneFeature.swift", '.peek"] = ', '.dropped"] = '),
    "src-snooze-door-missing": ("SwipesPhoneFeature.swift", '["later-today", "tomorrow", "weekend", "next-week"]', '["later-today", "tomorrow", "weekend"]'),
    "src-line-simultaneous": ("SwipeRow.swift", "        default: content.background(SwipeLineAnchor(pan: pan))", '        default: content.simultaneousGesture(drag)'),
    "src-pan-wait-no-wait": ("SwipeRowPan.swift", "waitsForMe && Self.isScrollPan(other)", "false"),
    "src-host-any-direction": ("SwipeListPan.swift", "        return begins", "        return true"),
    "src-pan-any-direction": ("SwipeRowPan.swift", '            return begins', "            return true"),
    "src-touch-observed": ("SwipeTouchCounts.swift", "@MainActor\nenum SwipeTouchCounts {", "@MainActor @Observable\nfinal class SwipeTouchCounts {"),
}
TIMING_MUTANTS = {"slow-commit"}
GREEN_VARIANTS = ("slow-socket", "tree-warms-up")   # a slow socket and a late accessibility tree are not the swipe's fault: the case stays green


def mutated_folder(name):
    fname, old, new = SRC_MUTANTS[name]
    d = tempfile.mkdtemp(prefix="swipes-mutant-")
    for f in os.listdir(FOLDER):
        if f.endswith(".swift"):
            shutil.copy(os.path.join(FOLDER, f), d)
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


def selftest():
    table = []
    for line in open(os.path.abspath(__file__), encoding="utf-8"):
        if line.startswith("# MUT "):
            table.append([p.strip() for p in line[len("# MUT "):].split("|")])
    clean = standin_run()
    clean_t = standin_run(timing=True)
    bad_clean = {c: v for c, v in list(clean.items()) + list(clean_t.items()) if any(x != "PASS" for x in v)}
    for cid, v in sorted(list(clean.items()) + list(clean_t.items())):
        print("clean  %-36s %s" % (cid, ",".join(v)))
    print("| mutant | case it turns red | seen red |")
    print("|---|---|---|")
    missed = []
    for name, case, _how in table:
        folder = None
        try:
            folder = mutated_folder(name) if name in SRC_MUTANTS else FOLDER
            res = standin_run((name,), folder, timing=name in TIMING_MUTANTS)
        finally:
            if folder and folder != FOLDER:
                shutil.rmtree(folder, ignore_errors=True)
        if name == "welcome-stays":
            red = "NOT JUDGED" in res.get("IP-swipes-driven", []) and not any(c.startswith("IP-swipes-1") for c in res)
        elif name == "tree-never":
            red = "NOT JUDGED" in res.get("IP-swipes-1.word-under-row", []) and "PASS" not in res.get("IP-swipes-1.word-under-row", [])
        elif name == "no-screen-64":
            red = "NOT JUDGED" in res.get("IP-swipes-7.pick-right-short", []) and "FAIL" not in res.get("IP-swipes-7.pick-right-short", [])
        else:
            red = "FAIL" in res.get(case, [])
        print("| %s | %s | %s |" % (name, case, "RED on this case" if red else "NOT RED"))
        if not red:
            missed.append(name)
    green_bad = []
    for name in GREEN_VARIANTS:
        for timing in (False, True):
            res = standin_run((name,), timing=timing)
            bad = sorted(c for c, v in res.items() if any(x != "PASS" for x in v))
            print("| %s (%s) | all cases green | %s |" % (name, "timing" if timing else "driven", "GREEN" if not bad else "NOT GREEN " + str(bad)))
            green_bad += bad
    print("clean launches: %d cases, %d not green %s; %d mutants, %d not seen red %s" % (
        len(clean) + len(clean_t), len(bad_clean), sorted(bad_clean), len(table), len(missed), missed))
    n = len(clean) + len(clean_t) + len(table) + 2 * len(GREEN_VARIANTS)
    f = len(bad_clean) + len(missed) + len(green_bad)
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
    return report(judge(ctl, Clock, argv, os.environ, welcome_left=leave_welcome))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
