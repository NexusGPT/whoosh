#!/usr/bin/env python3
"""Live Activity of a send (iPhone, screen 69; test row IP-liveactivity-1; risks RI-01, RI-40).

A Send in the fixture starts ONE Live Activity whose content state holds the countdown from UNDO_SEND_DEFAULT_S; Undo ends it, and the draft is
back; the window's end ends it too. The activity's views are pictured from the app's preview host (screen `iphone-live-activity`, door
`iphone-live-activity.preview.open`), which draws the extension's own views frozen at 6 seconds.

Drives the RUNNING iPhone app in the simulator over the control socket ($WHOOSH_SOCKET_DIR) through journeys/lib. Expected values come from
docs/CONSTANTS.md (UNDO_SEND_DEFAULT_S), the design fixture (the sender) and Sources/Resources/Localizable.xcstrings (the words), never from a built
screen. The rows it reads are the system's own list of activities (`iphone-live-activity.activity`), so two activities for one send, or one left
running after Undo, show as they are. Root round 12: the open mail's Reply opens the reply screen (`iphone-reply`), no longer the composer, so the
composer's sends enter by the new-message door (`iphone-inbox.key.field-key`, then the recipient from the list under To, as the new message part's
check drives it, checks/composerphone-check.py `drive_new`); a send from the reply screen (its Send key `iphone-reply.key.act`) starts the activity too. Source checks read the files of the part (no app): the one Undo signal, the window constant, one navigation
stack, no colour typed by hand.
Run (the lead): WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime id> sh scripts/iphone-rig.sh <phone .app> -- python3 checks/liveactivityphone-check.py
Self-test (no app, no simulator): python3 checks/liveactivityphone-check.py --selftest   (each case must be red on its declared mutant)
Prints the MUTANTS table then 'N checks, F failed, U not judged'; exit 1 when F > 0 or U > 0.
Needs the patch _captures/liveactivity/outside-owns.patch applied (FeatureRegistry line, project.yml lines).
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.harness import run_journey, Journey, declared_mutants              # noqa: E402
from lib.ctl import Unreadable                                              # noqa: E402
from lib.fixture import MSG, const                                          # noqa: E402
from lib.phonestart import leave_welcome                                    # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "checks", "iphone", "lib"))
import composer_doors                                                        # noqa: E402  unit CD1: the new message's doors as a person has them

ID = "liveactivityphone"
TITLE = "Live Activity of a send (iPhone, screen 69)"
TARGET = "LOCAL"
VISIBLE_OUTCOME = ("Send starts one Live Activity that counts down from the default undo window; Undo ends it and the draft is back; "
                   "the window's end ends it; the preview host draws the activity's views")

STEP = "liveactivity"
WINDOW = int(const("UNDO_SEND_DEFAULT_S"))
PREVIEW_LEFT = 6                      # board n69 "Sending in 6 s": the seconds the preview host freezes at (LiveActivityPhonePreviewSample.previewSecondsLeft)
R1 = MSG["msg-01"]
C = "iphone-composer"
BODY, HEAD, UNDO = C + ".body", C + ".header", C + ".undo"
NEW_DOOR = "iphone-inbox.key.field-key"   # New mail on the inbox's bar (the new message part's door, composerphone-check DOOR)
COMPL = C + ".to.completions"             # the people listed under To after two letters; a click on `<list>.<i>` makes the chip
REPLY = "iphone-reply"                    # the reply screen (Sources/Features/ReplyPhone/ReplyPhoneIds.swift): its state row and its Send key
REPLY_SEND = REPLY + ".key.act"
SURFACE = "iphone-live-activity"
ACT, STATUS, PREVIEW = SURFACE + ".activity", SURFACE + ".status", SURFACE + ".preview"
OPEN, BACK, TAP_UNDO = SURFACE + ".preview.open", SURFACE + ".back", SURFACE + ".undo"
TYPED = "Thanks, 12,000 units works for us."
PART = "Sources/Features/LiveActivityPhone/"
INTENT = "apps/ios/Widgets/LiveActivity/UndoSendIntent.swift"
WIDGET = "apps/ios/Widgets/LiveActivity/SendCountdownActivity.swift"
ICON_COPY = "apps/ios/Widgets/LiveActivity/Assets.xcassets/AppMark.imageset/AppMark.png"
ADDITIONS = "_captures/liveactivity/catalogue-additions.json"
LANGS = ["da", "de", "en", "es", "fi", "fr", "it", "ja", "nb", "nl", "pl", "pt", "sv", "zh-Hans"]
OUTBOX_KEY = "Outbox \u00b7 1 mail"
MAC_WAITING = "Sends when the network is back"   # the Mac's own sentence for a send waiting for the network (the catalogue's key; StateWords offline)
SRC = {"root": ROOT}                  # where the source checks read; a selftest points it at a broken copy

REMEDY = ("the system does not let this app run Live Activities on the test phone: ActivityAuthorizationInfo().areActivitiesEnabled is false. "
          "Remedy: the patch _captures/liveactivity/outside-owns.patch (project.yml) must be applied and the build made from it; NSSupportsLiveActivities is in apps/ios/project.yml")


CATALOGUE = {}   # read once


def word(key, *fill):
    """The English text of a catalogue key (the rig runs English), with %@ filled."""
    if "strings" not in CATALOGUE:
        try:
            with open(os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings"), encoding="utf-8") as f:
                CATALOGUE["strings"] = json.load(f)["strings"]
        except OSError as e:
            raise Unreadable("file not readable: Sources/Resources/Localizable.xcstrings (%s)" % e.strerror)
    entry = CATALOGUE["strings"].get(key, {})
    text = entry.get("localizations", {}).get("en", {}).get("stringUnit", {}).get("value", key)
    for item in fill:
        text = text.replace("%@", item, 1)
    return text


def norm(text):
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def why_not_driven():
    d = os.environ.get("WHOOSH_SOCKET_DIR", "")
    if d and os.path.exists(os.path.join(d, "whoosh.sock")):
        return ""
    return "no iPhone app socket: run it through scripts/iphone-rig.sh (WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_RUNTIME_ID=<iOS 27 runtime id>)"


def settle(s, read, want, secs=6.0):
    """Reads until the value is `want` or the time is up: an activity starts and ends a moment after the tap, never at the same instant."""
    end, reads = time.monotonic() + secs, 0
    got = read()
    while got != want and time.monotonic() < end and reads < 60:
        if not getattr(s.j.ctl, "instant", False):
            time.sleep(0.15)
        got, reads = read(), reads + 1
    return got


LAST_MEASURE = {}   # surface -> the last answer of `measure iphone-root.page.<surface>` (its frame, or the refusal's words): printed on a FAIL


def page_drawn(s, surface):
    """Root round 16j: the pushed screen is DRAWN, not only named. The stack draws a pushed screen a moment after the router's words name it (PhoneStackPace),
    so the words name the screen before it is on the phone; a screen whose model starts on its first frame takes no row read, no typing and no click
    before then. The stack draws `iphone-root.page.<surface>` behind each pushed screen (PhoneRootStack.swift), which `measure` answers only once drawn."""
    try:
        f = (s.ctl.measure("iphone-root.page." + surface) or {}).get("frame") or {}
    except Unreadable as e:
        LAST_MEASURE[surface] = "refused: %s" % str(e)[:160]
        return False
    LAST_MEASURE[surface] = f
    return abs(f.get("x", 99)) < 1 and f.get("w", 0) > 0


def stack_rows(s):
    try:
        return "%r" % s.ctl.rows("iphone-root.stack")
    except Unreadable as e:
        return "not served (%s)" % str(e)[:80]


def arrive_drawn(s, door, surface):
    """A door that PUSHES a screen: the words name it and its page is drawn (no fixed sleep: the mark is read until it answers). Root round 16r: when the
    page is not drawn in time, the case's own value carries the evidence, so the round's log prints it whole: the last answer of `measure` for the mark
    (no frame at all = the mark is not served or the screen is not on the phone; a frame off x 0 or with no width = drawn elsewhere) and
    `rows iphone-root.stack` (the router's path, the path shown, the stack's last moves)."""
    s.click(door)
    LAST_MEASURE.pop(surface, None)
    drawn = settle(s, lambda: page_drawn(s, surface), True, secs=3.0)

    def got():
        if drawn:
            return (s.ctl.uistate().get("surface"), True)
        return (s.ctl.uistate().get("surface"), "not drawn after %s: last measure of iphone-root.page.%s %r; iphone-root.stack %s" % (
            door, surface, LAST_MEASURE.get(surface, "never read"), stack_rows(s)))
    s.expect("arrives-by-control", got, (surface, True))


def arrive_waiting(s, via, surface):
    """A click that changes the screen word: the router hears an overlay or path change one render pass later, so the word is read until it is `surface`
    (settle), never once. Same label as the harness's `arrive`."""
    s.click(via)
    s.expect("arrives-by-control", lambda: settle(s, lambda: s.ctl.uistate().get("surface"), surface), surface)


def acts(s):
    """The system's activities for the app. Raises Unreadable (NOT JUDGED, with the remedy) when the system does not allow activities."""
    if not s.ctl.rows(STATUS)[0]["enabled"]:
        raise Unreadable(REMEDY)
    return s.ctl.rows(ACT)


def n_acts(s):
    return len(acts(s))


def row(s, ax):
    return s.ctl.rows(ax)[0]


FALLBACK = [True]   # the self-test turns it off to show the crash the fallback removes (a file the build tree does not carry)


def source(rel):
    """A file of the part, read from the tree the check runs in. An unreadable file is NOT JUDGED with its path, never a crash."""
    path = os.path.join(SRC["root"], rel)
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Unreadable("file not readable: %s (%s)" % (path, e.strerror))


def signal_names():
    """(the notification name and key the controller listens for, the pair the intent posts): they must be the same words."""
    attrs = source(PART + "SendCountdownAttributes.swift")
    intent = source(INTENT)
    app = (re.search(r'static let undo = "([^"]+)"', attrs).group(1), re.search(r'static let outboxKey = "([^"]+)"', attrs).group(1))
    ext = (re.search(r'Notification\.Name\("([^"]+)"\)', intent).group(1), re.search(r'userInfo: \["([^"]+)":', intent).group(1))
    return app, ext


def swift_files():
    for rel in ("Sources/Features/LiveActivityPhone", "apps/ios/Widgets/LiveActivity"):
        base = os.path.join(SRC["root"], rel)
        try:
            names = sorted(os.listdir(base))
        except OSError as e:
            raise Unreadable("folder not readable: %s (%s)" % (base, e.strerror))
        for name in names:
            if name.endswith(".swift"):
                yield rel + "/" + name


def count_in_swift(pattern):
    rx = re.compile(pattern)
    return sum(1 for rel in swift_files() for line in source(rel).splitlines() if rx.search(line) and not line.lstrip().startswith("//"))


def to_line(name):
    """The recipient line as drawing 69 sets it ("to Linea Supply"): the thread's "To %@" with its first letter lowercased at draw time."""
    t = word("To %@", name)
    return t[0].lower() + t[1:]


def countdown_words():
    """(the words before the seconds, the words after them) of the Mac's sentence 'Sending in %@ s', cut as SendCountdownState.countdownWords cuts it."""
    parts = word("Sending in %@ s", "\u0001").split("\u0001")
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


def additions_langs():
    """The languages the catalogue holds for the waiting heading. The build tree is a sparse checkout with no `_captures/<part>` folder, so no check may
    need it: the lane's additions file is read when it is there; else the merged catalogue alone (Sources/Resources/Localizable.xcstrings). A sentence
    in neither is "awaiting the catalogue merge" (the class rule of the labels, search and sign-in parts): it reads as held, and the note says so."""
    adds = os.path.join(SRC["root"], ADDITIONS)
    if not FALLBACK[0] or os.path.exists(adds):
        with open(adds, encoding="utf-8") as f:
            return sorted(json.load(f).get(OUTBOX_KEY, {}).get("values", {}).keys())
    cat = json.loads(source("Sources/Resources/Localizable.xcstrings"))["strings"].get(OUTBOX_KEY)
    if cat:
        return sorted(cat.get("localizations", {}).keys())
    NOTES.append("awaiting the catalogue merge: %r is in neither the additions file (not in this tree) nor the catalogue" % OUTBOX_KEY)
    return list(LANGS)


NOTES = []


def completion_of(s, name):
    """The place of `name` in the list under To (composerphone-check `completion_of`); 0 when it is not there (the cases after it say so)."""
    for i, r in enumerate(s.ctl.rows(COMPL)):
        if r.get("name") == name:
            return i
    return 0


def discard_ai_draft(s):
    """A live AI draft may open with the reply (replyphone-check `open_reply`): the words sent are the check's own."""
    st = (s.ctl.rows(REPLY + ".state") or [{}])[0]
    if st.get("ai_mark"):
        s.ctl.click(REPLY + ".ai.discard")
        settle(s, lambda: (s.ctl.rows(REPLY + ".state") or [{}])[0].get("ai_mark"), "")


def drive(j):
    if j.ctl is None and why_not_driven():
        j.notes.append("could-not-drive: " + why_not_driven())
    s = j.step(STEP, "A send's Live Activity")
    # A test copy starts on the first-launch welcome; the inbox, the thread and the composer hang off the stack it covers. RIG_LEAVE_WELCOME=1 leaves
    # it before this command; this leaves it by the flow's own controls when it is still up, and says NOT JUDGED through the reads when it cannot.
    s._act(lambda: leave_welcome(s.j.ctl))
    # source checks: what the lead cannot see on a picture
    s.expect("undo-signal-names-agree", lambda: signal_names()[0] == signal_names()[1], True)
    s.expect("total-comes-from-the-window", lambda: "UndoCountdown(startedAt: now, seconds: window)" in source(PART + "SendCountdownState.swift"), True)
    s.expect("recipient-falls-back-to-the-thread", lambda: "entry.draft.replyToThreadId" in source(PART + "SendCountdownState.swift"), True)
    s.expect("one-navigation-stack", lambda: count_in_swift(r"NavigationStack\("), 0)
    s.expect("no-colour-typed-by-hand", lambda: count_in_swift(r'"#[0-9A-Fa-f]{6}|0x[0-9A-Fa-f]{6}|Color\(\s*(red|\.sRGB)'), 0)
    # round 20 Nov: the preview and the activity follow drawing 69 (source cases: the lead reads the pictures on the phone tool)
    s.expect("countdown-in-words", lambda: ('Words.text("Sending in %@ s"' in source(PART + "SendCountdownState.swift"),
                                           "state.unit" in source(PART + "SendCountdownView.swift")), (True, True))
    s.expect("ring-drains-not-spins", lambda: (".trim(from" in source(PART + "SendCountdownView.swift"),
                                               "ProgressView(value" in source(PART + "SendCountdownView.swift")), (True, False))
    s.expect("mark-is-the-app-icon", lambda: (source(WIDGET).count("picture: mark"), os.path.exists(os.path.join(SRC["root"], ICON_COPY)),
                                              "SettingsPhoneAppIcon.bundleIcon" in source(PART + "LiveActivityPhonePreview.swift")), (3, True, True))
    s.expect("both-cards-dark", lambda: ("environment(\\.colorScheme, .dark)" in source(PART + "SendCountdownView.swift"),
                                         "WhooshPalette.background.color(.dark)" in source(PART + "LiveActivityPhonePreview.swift"),
                                         "WhooshPalette.panel" in source(PART + "LiveActivityPhonePreview.swift")), (True, True, False))
    s.expect("waiting-says-outbox-and-count", lambda: ('Words.text("%s")' % OUTBOX_KEY in source(PART + "SendCountdownState.swift"),
                                                      'Words.text("%s")' % MAC_WAITING in source(PART + "SendCountdownState.swift")), (True, True))
    # the recipient line is the phone thread's own "To %@" (ThreadPhone, a recipient); the bare "to %@" belongs to the Mac trainer's hint ("in order to")
    # the activity's Undo goes through the new message's own id, read from its file by name (never typed here): the id the new message registers
    s.expect("undo-uses-the-composers-id", lambda: ("Registrations.click(ComposerPhoneIds.undoCancel)" in source(PART + "SendCountdownController.swift"),
                                                    'click("iphone-composer' in source(PART + "SendCountdownController.swift")), (True, False))
    s.expect("recipient-has-its-own-sentence", lambda: (count_in_swift(r'Words\.text\("to %@"'), count_in_swift(r'Words\.text\("To %@"') >= 1,
                                                       count_in_swift(r"toLine\(") >= 3, "first.lowercased()" in source(PART + "SendCountdownState.swift")), (0, True, True, True))
    s.expect("outbox-count-key-in-14-languages", additions_langs, LANGS)
    # the activity is the send's: nothing before it
    s.expect("no-activity-before-send", lambda: n_acts(s), 0)
    # the preview host: the extension's views, frozen, no activity started by looking at them
    arrive_drawn(s, OPEN, SURFACE)
    s.expect("preview-holds-the-countdown", lambda: (row(s, PREVIEW)["total_seconds"], row(s, PREVIEW)["seconds_left"]), (WINDOW, PREVIEW_LEFT))
    s.expect("preview-words", lambda: (row(s, PREVIEW)["heading"], row(s, PREVIEW)["unit"], row(s, PREVIEW)["undo_word"], row(s, PREVIEW)["waiting_heading"],
                                       row(s, PREVIEW)["waiting_line"]),
             (countdown_words()[0], countdown_words()[1], word("Undo"), word(OUTBOX_KEY), word(MAC_WAITING)))
    s.expect("preview-starts-no-activity", lambda: n_acts(s), 0)
    s.click(BACK)
    # waits (settle) AND reads what is drawn: the screen word is the inbox and the preview's page mark (`page_drawn`) is gone
    s.expect("preview-back-returns", lambda: settle(s, lambda: (s.ctl.uistate().get("surface"), page_drawn(s, SURFACE)), ("iphone-inbox", False)),
             ("iphone-inbox", False))
    # Root round 12: a send from the reply screen (the open mail's Reply) starts the activity too, named for the mail's sender (the reply keeps
    # its recipients in the thread: SendCountdownState.recipient falls back to the thread's row). Its window then runs out, so the composer's
    # sends below start with no activity left over.
    arrive_drawn(s, "iphone-inbox.list.row.0", "iphone-thread")
    arrive_drawn(s, "iphone-thread.reply", REPLY)
    s._act(lambda: discard_ai_draft(s))
    s.type(TYPED)
    s.click(REPLY_SEND)
    s.expect("reply-send-one-activity", lambda: (settle(s, lambda: n_acts(s), 1), acts(s)[0]["recipient"] if acts(s) else ""),
             (1, to_line(R1["sender"])))
    s.raw("clock", "advance", WINDOW + 1)
    s._act(lambda: settle(s, lambda: n_acts(s), 0))
    arrive_waiting(s, "iphone-thread.back", "iphone-inbox")
    # a Send in the fixture: a new message to the first mail's sender, by the new-message door (the composer; root round 12, was the reply door)
    arrive_waiting(s, NEW_DOOR, C)
    s.click(C + ".to")
    s.type("Li")
    s.click("%s.%d" % (COMPL, completion_of(s, R1["sender"])))
    s.click(BODY)
    s.type(TYPED)
    s.click(composer_doors.door_when_ready(s.ctl, "send"))
    s.expect("outbox-undoable", lambda: settle(s, lambda: s.ctl.core("outbox_entry/1/state"), "undoable"), "undoable")
    s.expect("one-activity-per-send", lambda: settle(s, lambda: n_acts(s), 1), 1)
    s.expect("activity-holds-the-window", lambda: acts(s)[0]["total_seconds"], WINDOW)
    s.expect("activity-counts-down", lambda: 0 < acts(s)[0]["seconds_left"] <= WINDOW, True)
    s.expect("activity-says-what-and-to-whom", lambda: (acts(s)[0]["heading"], acts(s)[0]["recipient"], acts(s)[0]["undo_word"]),
             (countdown_words()[0], to_line(R1["sender"]), word("Undo")))
    # Undo in the app: the activity ends and the draft is back
    s.click(C + ".undo.button")
    s.expect("cancel-stops-the-send", lambda: settle(s, lambda: s.ctl.core("outbox_entry/1/state"), "cancelled"), "cancelled")
    s.expect("undo-ends-the-activity", lambda: settle(s, lambda: n_acts(s), 0), 0)
    s.expect("undo-returns-to-the-draft", lambda: settle(s, lambda: (row(s, HEAD)["phase"], norm(TYPED) in norm(row(s, BODY)["text"])), ("editing", True)), ("editing", True))
    # Send again, Undo from the activity's own pill (the notification its intent posts)
    s.click(composer_doors.door_when_ready(s.ctl, "send"))
    s.expect("second-send-one-activity", lambda: settle(s, lambda: n_acts(s), 1), 1)
    s.click(TAP_UNDO)
    s.expect("activity-undo-ends-it", lambda: settle(s, lambda: n_acts(s), 0), 0)
    s.expect("activity-undo-cancels-the-send", lambda: settle(s, lambda: s.ctl.core("outbox_entry/2/state"), "cancelled"), "cancelled")
    s.expect("activity-undo-returns-to-the-draft", lambda: settle(s, lambda: (row(s, HEAD)["phase"], norm(TYPED) in norm(row(s, BODY)["text"])), ("editing", True)), ("editing", True))
    # Send a third time and let the window run out
    s.click(composer_doors.door_when_ready(s.ctl, "send"))
    s.expect("third-send-one-activity", lambda: settle(s, lambda: n_acts(s), 1), 1)
    s.raw("clock", "advance", WINDOW + 1)
    s.expect("window-end-sends-the-reply", lambda: settle(s, lambda: s.ctl.core("outbox_entry/3/state"), "sent"), "sent")
    s.expect("window-end-ends-the-activity", lambda: settle(s, lambda: n_acts(s), 0), 0)
    # Root round 16m: `fixture reset` ends the activity of a send still in its window (SendCountdownController's reset hook, R10): a fourth send,
    # its activity seen, then the reset. The pair is read so a send that started nothing cannot pass as "0 after the reset".
    s.click(NEW_DOOR)
    s.click(C + ".to")
    s.type("Li")
    s.click("%s.%d" % (COMPL, completion_of(s, R1["sender"])))
    s.click(BODY)
    s.type(TYPED)
    s.click(composer_doors.door_when_ready(s.ctl, "send"))
    before = []
    s._act(lambda: before.append(settle(s, lambda: n_acts(s), 1)))
    s.raw("fixture", "reset")
    s.expect("reset-ends-the-activity", lambda: ((before or [None])[0], settle(s, lambda: n_acts(s), 0)), (1, 0))


# MUTANTS: per check, the mutation of the app (or of a file) that must turn it red.
# liveactivity/undo-signal-names-agree | the intent posts another notification name than the controller listens for
# liveactivity/total-comes-from-the-window | the activity's total is a number typed in the part, not the granted window clamped by UndoCountdown
# liveactivity/recipient-falls-back-to-the-thread | a reply queued with no address in `to` names nobody (the fixture keeps the recipient in the thread)
# liveactivity/one-navigation-stack | the preview host opens a NavigationStack of its own
# liveactivity/no-colour-typed-by-hand | a view of the activity types a hex colour
# liveactivity/countdown-in-words | the activity says another sentence than the Mac's "Sending in %@ s" (the word "Sending" alone)
# liveactivity/ring-drains-not-spins | the frozen ring is a determinate ProgressView again (a spinner on the phone)
# liveactivity/mark-is-the-app-icon | the Lock Screen row draws the envelope tile and not the app's icon
# liveactivity/both-cards-dark | the card of the Lock Screen follows the light scheme
# liveactivity/waiting-says-outbox-and-count | the waiting row says "Outbox" with no count
# liveactivity/undo-uses-the-composers-id | the controller clicks a typed id and not the new message's own `ComposerPhoneIds.undoCancel`
# liveactivity/recipient-has-its-own-sentence | the recipient line uses the bare key "to %@", the Mac trainer's "in order to"
# liveactivity/outbox-count-key-in-14-languages | the catalogue addition for the waiting heading lacks a language
# liveactivity/no-activity-before-send | an activity runs although no send was made
# liveactivity/arrives-by-control | the preview door, the thread row, Reply (to the reply screen), the thread's Back or New mail opens nothing
# liveactivity/reply-send-one-activity | a send from the reply screen starts no activity, or one that names nobody (root round 12)
# liveactivity/preview-holds-the-countdown | the preview host draws another window or another seconds left
# liveactivity/preview-words | the preview host draws other words than the catalogue's
# liveactivity/preview-starts-no-activity | opening the preview host starts an activity
# liveactivity/preview-back-returns | Back in the preview host leaves it on the preview
# liveactivity/outbox-undoable | Send writes no outbox entry in its undo window
# liveactivity/one-activity-per-send | a send starts two activities, or none
# liveactivity/activity-holds-the-window | the activity's state holds another number than UNDO_SEND_DEFAULT_S
# liveactivity/activity-counts-down | the activity's countdown is 0, or past the window
# liveactivity/activity-says-what-and-to-whom | the activity carries no recipient, or other words
# liveactivity/cancel-stops-the-send | Undo leaves the entry to be sent
# liveactivity/undo-ends-the-activity | Undo does not end the activity
# liveactivity/undo-returns-to-the-draft | Undo loses the text or leaves the composer sending
# liveactivity/second-send-one-activity | the activity Undo left running stays beside the next one
# liveactivity/activity-undo-ends-it | the activity's Undo pill ends nothing
# liveactivity/activity-undo-cancels-the-send | the activity's Undo pill leaves the send to go out
# liveactivity/activity-undo-returns-to-the-draft | the activity's Undo pill loses the text
# liveactivity/third-send-one-activity | the activity of a send whose window ran out is still there
# liveactivity/window-end-sends-the-reply | the reply never leaves the outbox
# liveactivity/window-end-ends-the-activity | the activity keeps running after the window's end
# liveactivity/reset-ends-the-activity | `fixture reset` leaves the activity of a send in its window running (no reset hook)


# ---------------------------------------------------------------- the selftest: a stand-in socket that behaves as the contract says
# Written from docs/CONSTANTS.md, the fixture and the screen's contract, never from the app's reply. Its mutants are the declared ones above
# (one per label). The source checks read a broken COPY of the part's files, made by `broken_copy`. A second table deletes the ACT of a case
# (the `skip` hook drops one act of the journey) and demands the check goes red, because a check already true before its act is decoration.
class ModelCtl:
    instant = True

    def __init__(self, mut=(), skip=None):
        self.mut, self.skip = set(mut), skip
        self.surface, self.prev, self.open, self.body, self.phase = "iphone-inbox", "iphone-inbox", False, "", "editing"
        self.entries, self.activities, self.window, self.enabled = [], [], WINDOW, True
        # root round 12: the composer by the new-message door (the field typed into, the To chips, its own sends counted), the reply screen's words
        # and its send in flight (the outbox index of the reply's entry while its window runs)
        self.field, self.to, self.to_input, self.sends, self.reply_text, self.reply_in_flight = "to", [], "", 0, "", None
        # root round 16j: a pushed screen is drawn DRAW_READS reads of its mark after the push (the stack draws after the words); until then it serves no rows and
        # takes no typing, as a screen whose model starts on its first frame
        self.undrawn = 0
        self.back_lag = 0
        if self.has("liveactivity/no-activity-before-send"):
            self.activities.append(self._act_row("left-over"))

    def has(self, label):
        return label in self.mut

    def _acted(self, verb, arg):
        return bool(self.skip and self.skip(verb, arg, self))

    def _act_row(self, oid):
        total = WINDOW + 5 if self.has("liveactivity/activity-holds-the-window") else WINDOW
        left = 0 if self.has("liveactivity/activity-counts-down") else total
        who = "" if self.has("liveactivity/activity-says-what-and-to-whom") else to_line(R1["sender"])
        return {"ax": ACT + ".0", "outbox_id": oid, "phase": "undo", "total_seconds": total, "seconds_left": left, "heading": countdown_words()[0],
                "recipient": who, "undo_word": word("Undo")}

    def send(self, verb, *args):
        if self._acted(verb, args):
            return {"ok": True}
        if verb == "fixture" and args[:1] == ("reset",):   # root round 16m: the controller's reset hook ends every activity it holds
            if not self.has("liveactivity/reset-ends-the-activity"):
                self.activities = []
            self.phase = "editing"
            return {"ok": True}
        if verb == "clock" and args[0] == "advance" and float(args[1]) >= self.window:
            if self.reply_in_flight is not None:            # root round 12: the reply's window ends, its entry goes out, its activity ends
                self.entries[self.reply_in_flight] = "sent"
                self.activities = [x for x in self.activities if x["outbox_id"] != "e%d" % (self.reply_in_flight + 1)]
                self.reply_in_flight = None
            elif self.phase == "sending":
                if not self.has("liveactivity/window-end-sends-the-reply"):
                    self.entries[-1] = "sent"
                self.phase = "editing"
                if not self.has("liveactivity/window-end-ends-the-activity"):
                    self.activities = []
        return {"ok": True}

    def key(self, chord):
        raise Unreadable("key %s: not modelled" % chord)

    DRAW_READS = 3
    PUSHED = ("iphone-thread", REPLY, SURFACE)

    def measure(self, ax):
        if ax == "iphone-root.page." + self.surface and self.surface in self.PUSHED:
            if self.undrawn > 0:
                self.undrawn -= 1
                raise Unreadable("measure %s: no measurement at %s" % (ax, ax))
            return {"frame": {"x": 0.0, "y": 0.0, "w": 402.0, "h": 874.0}}
        raise Unreadable("measure %s: no measurement at %s" % (ax, ax))

    def type(self, text):
        if self._acted("type", text):
            return {"ok": True}
        if self.undrawn > 0:
            return {"ok": True}   # the screen is not drawn yet: nothing takes the words, the verb still answers ok
        if self.surface == REPLY:
            self.reply_text += text
        elif self.open and self.phase == "editing" and self.field == "to":
            self.to_input += text
        elif self.open and self.phase == "editing":
            self.body += text
        return {"ok": True}

    def click(self, ax):
        if self._acted("click", ax):
            return {"ok": True}
        before = self.surface
        out = self._click(ax)
        if self.surface != before and self.surface in self.PUSHED and before in ("iphone-inbox", "iphone-thread"):
            self.undrawn = self.DRAW_READS
        return out

    def _click(self, ax):
        if ax == "iphone-inbox.list.row.0":
            self.surface = "iphone-thread" if not self.has("liveactivity/arrives-by-control") else "iphone-inbox"
        elif ax == "iphone-thread.reply":                     # root round 12: the reply screen, never the composer
            if not self.has("liveactivity/arrives-by-control"):
                self.surface, self.reply_text = REPLY, ""
        elif ax == "iphone-thread.back":
            if not self.has("liveactivity/arrives-by-control"):
                self.surface = "iphone-inbox"
        elif ax == NEW_DOOR:                                  # New mail: the composer, the cursor in To
            if not self.has("liveactivity/arrives-by-control"):
                self.surface, self.open, self.field = C, True, "to"
        elif ax == C + ".to":
            self.field = "to"
        elif ax.startswith(COMPL + "."):
            if self.to_input and norm(R1["sender"]).startswith(norm(self.to_input)):
                self.to, self.to_input = [R1["from"]], ""
        elif ax == REPLY_SEND:
            self._reply_send()
        elif ax == OPEN:
            if not self.has("liveactivity/arrives-by-control"):
                self.prev, self.surface = self.surface, SURFACE
            if self.has("liveactivity/preview-starts-no-activity"):
                self.activities.append(self._act_row("preview"))
        elif ax == BACK:
            if not self.has("liveactivity/preview-back-returns"):
                self.back_lag = 2          # the router hears the overlay's change a render pass later: the word and the page mark lag two reads
        elif ax == BODY:
            self.field = "body"
        elif ax == C + ".send":
            self._send()
        elif ax == C + ".undo.button":
            self._cancel(via_activity=False)
        elif ax == TAP_UNDO:
            self._cancel(via_activity=True)
        else:
            raise Unreadable("click %s: nothing to click" % ax)
        return {"ok": True}

    def _reply_send(self):
        """The reply screen's Send: the words go to the outbox (quickSend), the screen goes back to the thread, the activity starts (the controller
        follows the outbox stream, whoever queued the entry). Mutant reply-send-one-activity: no activity for a send that is not the composer's."""
        if self.surface != REPLY or not self.reply_text.strip():
            return
        self.entries.append("undoable")
        self.reply_in_flight, self.surface = len(self.entries) - 1, "iphone-thread"
        if not self.has("liveactivity/reply-send-one-activity"):
            self.activities.append(self._act_row("e%d" % len(self.entries)))

    def _send(self):
        if not self.body.strip() or not self.to or self.phase == "sending":
            return
        self.entries.append("sent" if self.has("liveactivity/outbox-undoable") else "undoable")
        self.phase = "sending"
        self.sends += 1
        n = self.sends
        self.activities.append(self._act_row("e%d" % len(self.entries)))
        # a second activity beside the send's own: twice for the first send, or one the earlier send left behind
        extra = {1: "liveactivity/one-activity-per-send", 2: "liveactivity/second-send-one-activity", 3: "liveactivity/third-send-one-activity"}
        if self.has(extra.get(n, "")):
            self.activities.append(self._act_row("e%d-again" % len(self.entries)))

    def _cancel(self, via_activity):
        if self.phase != "sending":
            return
        stays = (self.has("liveactivity/activity-undo-ends-it") if via_activity else self.has("liveactivity/undo-ends-the-activity"))
        if not stays:
            self.activities = []
        sends_anyway = self.has("liveactivity/activity-undo-cancels-the-send") if via_activity else self.has("liveactivity/cancel-stops-the-send")
        if not sends_anyway:
            self.entries[-1] = "cancelled"
        loses = self.has("liveactivity/activity-undo-returns-to-the-draft") if via_activity else self.has("liveactivity/undo-returns-to-the-draft")
        self.phase = "sending" if loses else "editing"
        if loses:
            self.body = ""

    def _preview(self):
        left = PREVIEW_LEFT + 2 if self.has("liveactivity/preview-holds-the-countdown") else PREVIEW_LEFT
        sending = "Sending…" if self.has("liveactivity/preview-words") else countdown_words()[0]
        return {"ax": PREVIEW, "phase": "undo", "total_seconds": WINDOW, "seconds_left": left, "heading": sending, "unit": countdown_words()[1],
                "undo_word": word("Undo"), "waiting_heading": word(OUTBOX_KEY), "waiting_line": word(MAC_WAITING)}

    def rows(self, ax):
        if ax == STATUS:
            return [{"ax": STATUS, "enabled": self.enabled}]
        if ax == ACT:
            return list(self.activities)
        if ax == PREVIEW:
            return [self._preview()] if not self.undrawn else []
        if ax == HEAD:
            return [{"ax": HEAD, "is_open": self.open, "phase": self.phase}]
        if ax == BODY:
            return [{"ax": BODY, "text": self.body}]
        if ax == COMPL:
            return [{"ax": COMPL + ".0", "name": R1["sender"]}] if self.open and self.to_input else []
        if ax == REPLY + ".state":
            return [{"ax": REPLY + ".state", "text": self.reply_text, "ai_mark": ""}] if self.surface == REPLY and not self.undrawn else []
        if ax == "iphone-root.stack":
            return [{"router": [self.surface], "shown": [], "log": []}]
        raise Unreadable("rows %s: not modelled" % ax)

    def uistate(self):
        if self.back_lag:
            self.back_lag -= 1
            if not self.back_lag:
                self.surface = self.prev
        return {"surface": self.surface}

    def core(self, path):
        m = re.match(r"outbox_entry/(\d+)/state", path)
        if m and int(m.group(1)) < len(self.entries):
            return self.entries[int(m.group(1))]
        raise Unreadable("core %s: not modelled" % path)

    def close(self):
        pass


def model_run(mutants=(), skip=None, root=None):
    """The journey on the stand-in: (labels failed, labels not judged, labels run). `root` points the source checks at a broken copy."""
    SRC["root"] = root or ROOT
    try:
        j = Journey(ID, ModelCtl(mutants, skip))
        drive(j)
    finally:
        SRC["root"] = ROOT
    cs = j.checks()
    return {c.label for c in cs if c.state == "fail"}, {c.label for c in cs if c.state == "unjudged"}, {c.label for c in cs}


# The source mutants: label -> (file, a regex of the text, its replacement). Each makes a copy of the part's files with that one change.
FILE_MUTANTS = {
    "liveactivity/undo-signal-names-agree": (INTENT, r'Notification\.Name\("whoosh\.liveactivity\.undo"\)', 'Notification.Name("whoosh.liveactivity.undone")'),
    "liveactivity/total-comes-from-the-window": (PART + "SendCountdownState.swift", r"UndoCountdown\(startedAt: now, seconds: window\)", "UndoCountdown(startedAt: now, seconds: 10)"),
    "liveactivity/recipient-falls-back-to-the-thread": (PART + "SendCountdownState.swift", r"guard let thread = entry\.draft\.replyToThreadId", "guard let thread = Optional<String>.none"),
    "liveactivity/one-navigation-stack": (PART + "LiveActivityPhonePreview.swift", r"VStack\(alignment: \.leading, spacing: SendCountdownMetrics\.gap\) \{",
                                          "NavigationStack() { VStack(alignment: .leading, spacing: SendCountdownMetrics.gap) {"),
    "liveactivity/no-colour-typed-by-hand": (PART + "SendCountdownView.swift", r"\.foregroundStyle\(\.primary\)", '.foregroundStyle(Color(hex: "#FFFFFF"))'),
    "liveactivity/countdown-in-words": (PART + "SendCountdownState.swift", r'Words\.text\("Sending in %@ s", mark\)', 'Words.text("Sending")'),
    "liveactivity/ring-drains-not-spins": (PART + "SendCountdownView.swift", r"Circle\(\)\.trim\(from: 0, to: fraction\(at: frozenAt\)\)",
                                           "ProgressView(value: fraction(at: frozenAt))"),
    "liveactivity/mark-is-the-app-icon": (WIDGET, r"SendCountdownCard\(state: context\.state, picture: mark,", "SendCountdownCard(state: context.state, picture: nil,"),
    "liveactivity/both-cards-dark": (PART + "SendCountdownView.swift", r"\.environment\(\\\.colorScheme, \.dark\)", ".environment(\\.colorScheme, .light)"),
    "liveactivity/waiting-says-outbox-and-count": (PART + "SendCountdownState.swift", r'Words\.text\("Outbox \u00b7 1 mail"\)', 'Words.text("Outbox")'),
    "liveactivity/undo-uses-the-composers-id": (PART + "SendCountdownController.swift", r"Registrations\.click\(ComposerPhoneIds\.undoCancel\)", 'Registrations.click("iphone-composer.undo.cancel")'),
    "liveactivity/recipient-has-its-own-sentence": (PART + "SendCountdownState.swift", r'Words\.text\("To %@", name\)', 'Words.text("to %@", name)'),
    "liveactivity/outbox-count-key-in-14-languages": (ADDITIONS, r'"fr":', '"fx":'),
}


def broken_copy(label):
    rel, pattern, repl = FILE_MUTANTS[label]
    tmp = tempfile.mkdtemp(prefix="liveactivity-mutant-")
    for folder in ("Sources/Features/LiveActivityPhone", "apps/ios/Widgets/LiveActivity", "_captures/liveactivity"):
        shutil.copytree(os.path.join(ROOT, folder), os.path.join(tmp, folder), ignore=shutil.ignore_patterns("*.png"))
    shutil.copy(os.path.join(ROOT, ICON_COPY), os.path.join(tmp, ICON_COPY)) if os.path.exists(os.path.join(ROOT, ICON_COPY)) else None
    path = os.path.join(tmp, rel)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    changed, n = re.subn(pattern, lambda _m: repl, text, count=1)
    if n != 1:
        raise SystemExit("selftest bug: the mutant of %s did not apply to %s" % (label, rel))
    with open(path, "w", encoding="utf-8") as f:
        f.write(changed)
    return tmp


# Deleting one act of the journey must turn the check that reads its effect red: label -> (what is deleted, the drop rule)
ACT_DELETED = {
    "liveactivity/one-activity-per-send": ("the first click on Send with words in the draft", lambda v, a, m: v == "click" and a == C + ".send" and m.sends == 0),
    "liveactivity/reply-send-one-activity": ("the tap on the reply screen's Send", lambda v, a, m: v == "click" and a == REPLY_SEND),
    "liveactivity/cancel-stops-the-send": ("the tap on the composer's Undo", lambda v, a, m: v == "click" and a == C + ".undo.button"),
    "liveactivity/activity-undo-ends-it": ("the tap on the activity's Undo pill", lambda v, a, m: v == "click" and a == TAP_UNDO),
    "liveactivity/window-end-ends-the-activity": ("the clock advance past the window", lambda v, a, m: v == "clock"),
    "liveactivity/reset-ends-the-activity": ("the fixture reset", lambda v, a, m: v == "fixture" and tuple(a)[:1] == ("reset",)),
    "liveactivity/preview-back-returns": ("the tap on Back in the preview host", lambda v, a, m: v == "click" and a == BACK),
}


def sparse_case():
    """The build tree's shape: the part's files and the catalogue, and no `_captures` folder. (clean with the fallback, crashes without it)."""
    tmp = tempfile.mkdtemp(prefix="liveactivity-sparse-")
    try:
        for folder in ("Sources/Features/LiveActivityPhone", "apps/ios/Widgets/LiveActivity"):
            shutil.copytree(os.path.join(ROOT, folder), os.path.join(tmp, folder))
        os.makedirs(os.path.join(tmp, "Sources/Resources"))
        os.symlink(os.path.join(ROOT, "Sources/Resources/Localizable.xcstrings"), os.path.join(tmp, "Sources/Resources/Localizable.xcstrings"))
        f, u, _ = model_run((), None, tmp)
        ok = not f and not u
        FALLBACK[0] = False
        try:
            f2, u2, _ = model_run((), None, tmp)
            crash = bool(f2 or u2)
        except OSError:
            crash = True
        finally:
            FALLBACK[0] = True
        return ok, crash
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest(path):
    labels = declared_mutants(path)
    base_f, base_u, base_run = model_run()
    rows, missed = [], []
    for label in labels:
        if label in FILE_MUTANTS:
            tmp = broken_copy(label)
            try:
                f, _, _ = model_run((), None, tmp)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            how = "a copy of the part's files with this one change"
        else:
            f, _, _ = model_run((label,))
            how = "the model carries this mutant"
        rows.append((label, how, label in f))
        if label not in f:
            missed.append(label)
    acts_rows, act_missed = [], []
    for label, (what, rule) in ACT_DELETED.items():
        f, _, _ = model_run((), rule)
        acts_rows.append((label, what, label in f))
        if label not in f:
            act_missed.append(label)
    sparse_ok, sparse_crash = sparse_case()
    stray = sorted(base_run - set(labels))
    print("clean model: failed=%s unjudged=%s; labels without a mutant=%s" % (sorted(base_f), sorted(base_u), stray))
    print("| check | mutant (declared) | how it is made | seen red |")
    print("|---|---|---|---|")
    for label, how, red in rows:
        print("| %s | declared | %s | %s |" % (label, how, "RED on this case" if red else "NOT RED"))
    print("| check | act deleted | seen red |")
    print("|---|---|---|")
    for label, what, red in acts_rows:
        print("| %s | %s | %s |" % (label, what, "RED on this case" if red else "NOT RED"))
    print("| sparse tree (no _captures folder) | the check's source reads | %s |" % ("clean, no crash" if sparse_ok else "NOT CLEAN"))
    print("| sparse tree, fallback removed (the crash) | the same reads | %s |" % ("RED on this case" if sparse_crash else "NOT RED"))
    bad = len(base_f) + len(base_u) + len(missed) + len(act_missed) + len(stray) + (0 if sparse_ok else 1) + (0 if sparse_crash else 1)
    print("%d mutants, %d not seen red; %d acts deleted, %d not seen red; %d clean failures, %d clean not judged" % (
        len(rows), len(missed), len(acts_rows), len(act_missed), len(base_f), len(base_u)))
    return 0 if bad == 0 else 1


def main():
    path = os.path.abspath(__file__)
    if "--selftest" in sys.argv:
        return selftest(path)
    r = run_journey(sys.modules[__name__], path, force_dry="--dry" in sys.argv)
    rows = [l[1:].strip().split(" | ", 1) for l in open(path, encoding="utf-8") if l.startswith("# liveactivity/") and " | " in l]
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
