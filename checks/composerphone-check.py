#!/usr/bin/env python3
"""Composer (iPhone): new message 40 to 43, the reply's from-address, dictation by microphone and undo send (docs/JOURNEYS.md J7.4; docs/IPHONE-JOURNEYS.md P3).

Two parts, one run. J7.4 is the composer's own (From, Cc, attach, microphone, undo, the count ending), entered by the new-message door; the reply is the reply part's screen. The `newmessage-N` steps are the newmessage part's test rows IP-newmessage-1 to 4
(docs/TEST-PLAN.md "iPhone build of 18 Nov 2026"): step newmessage-1 is row 1 (40 with the cursor in To and no foot bar, 41 the people, 42 the Add sheet),
step newmessage-2 row 2 (Send, the outbox entry, Undo), step newmessage-3 row 3 (long press Send, the times), step newmessage-4 row 4 (each
permission asked only at its own door, explained first). Each case is also printed as `IP-newmessage-<N>.<case>` (the id prefix of docs/IPHONE-CONTRACT.md section 8).
Row 5 is checks/dictationphone-check.py --live. The run leaves the welcome first (journeys/lib/phonestart.py) or says NOT JUDGED with the remedy.

Drives the RUNNING iPhone app in the simulator over the control socket ($WHOOSH_SOCKET_DIR, docs/CONTROL-SOCKET.md)
through journeys/lib. Expected values come from docs/design/fixtures/mac-main-sample.json, fixtures/tests-j7.json
and docs/CONSTANTS.md, never from a built screen. iPhone ax ids follow `<surface>.<region>[.<element>...][.<index>]`
(Sources/Features/ComposerPhone/ComposerPhoneIds.swift). Every control of the screen is clicked once and its visible outcome read.
Run: sh scripts/launch-one.sh <iphone-bundle> -- --fixture-core sh -c 'WHOOSH_SOCKET_DIR="$D" python3 checks/composerphone-check.py'
Self-test (no app, no simulator): python3 checks/composerphone-check.py --selftest   (each case must be red on its declared mutant)
Prints the MUTANTS table then 'N checks, F failed, U not judged'; exit 1 when F > 0 or U > 0 (a check that could not run is not green).
Needs one line in the shell's FixtureEvents.served (frozen, docs/lanes/composerphone.md "Wiring"): "speech-model": 1...1,
"""
import json
import os
import re
import datetime
import subprocess
import sys
import time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.harness import run_journey, Journey, declared_mutants, case_line   # noqa: E402
from lib.ctl import Unreadable                                              # noqa: E402
from lib.fixture import FX, ROWS, ACCOUNT, MSG, ACCOUNT_COUNT, const        # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "checks", "iphone", "lib"))
import composer_doors                                                        # noqa: E402  unit CD1: the new message's doors as a person has them


def cd_door(s, act):
    """Unit CD1: the new message's door for `act` as a person has it on this arrangement (the one shared function, its column wait inside)."""
    return composer_doors.door_when_ready(s.ctl, act)
from lib.phonestart import leave_welcome                                    # noqa: E402
from lib import phonedictate                                                # noqa: E402  the dictation sequence J7.4 drives too

ID = "composerphone"
TITLE = "Composer (iPhone): new message 40 to 43, from-address, dictation, undo send"
TARGET = "LOCAL"
VISIBLE_OUTCOME = ("New mail opens 40 with the cursor in To and no foot bar, two letters list people, the file mark opens the Add sheet, a long press on Send "
                   "shows the times, Send writes an outbox entry; Reply opens from the thread's account and can change it; the microphone with no speech model shows the download, then "
                   "listens and the words arrive; Send shows the undo bar, Undo returns to the draft, the next send says Sent")

with open(os.path.join(ROOT, "fixtures", "tests-j7.json"), encoding="utf-8") as _f:
    T = json.load(_f)
SPOKEN = T["dictation"]["spoken"]
R1 = MSG["msg-01"]
THREAD = FX["open_thread"]
THREAD_ACCOUNT = ACCOUNT[THREAD["account"]]
ACCOUNTS = list(ACCOUNT.values())
PICK = 1                                    # the From list index the check changes to: the second account
WINDOW = const("UNDO_SEND_DEFAULT_S")
C = "iphone-composer"
FROM, BODY, HEAD, DICT, MODEL, UNDO = C + ".from", C + ".body", C + ".header", C + ".dictate", C + ".speech-model", C + ".undo"


def norm(text):
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def flow(text):
    """Words only, any run of white space (a line break too) as one space: the forwarded body breaks its lines where the preview has a space."""
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", text.lower())).strip()


def why_not_driven():
    d = os.environ.get("WHOOSH_SOCKET_DIR", "")
    if d and os.path.exists(os.path.join(d, "whoosh.sock")):
        return ""
    try:
        out = subprocess.run(["xcrun", "simctl", "list", "runtimes"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    if "iOS" not in out:
        return "the iPhone simulator cannot run: Xcode reports iOS 26.5 is not installed (owner step: Xcode > Settings > Components > iOS 26.5)"
    return "no iPhone app socket: launch the iPhone app in the simulator, then set WHOOSH_SOCKET_DIR"


def settle(s, read, want, secs=6.0):
    """Reads until the value is `want` or the time is up: the model download and the send window run on their own clock."""
    end, reads = time.monotonic() + secs, 0
    got = read()
    while got != want and time.monotonic() < end and reads < 60:
        if not getattr(s.j.ctl, "instant", False):
            time.sleep(0.15)
        got, reads = read(), reads + 1
    return got


def percents_seen(s, secs=8.0):
    """The percentages the download shows between the tap and its end: it must show at least one between 0 and 100."""
    seen, end = [], time.monotonic() + secs
    while True:
        r = s.ctl.rows(MODEL)[0]
        seen.append((r["state"], r["percent"]))
        if r["state"] != "downloading" or time.monotonic() > end or len(seen) > 60:
            return any(st == "downloading" and 0 < p < 100 for st, p in seen)
        if not getattr(s.j.ctl, "instant", False):
            time.sleep(0.1)


ROW_WAIT_S = 6.0      # the check's own ceiling (settle's): a row the app serves a moment after the act (the Mac's load at 400, run check3-nm2-run1) is waited for


class RowMissing(KeyError):
    """A row still not served after the wait: a failed case with the facts (the harness reports a KeyError's kind as a failure, never a crash)."""


def row(s, ax):
    """The first row of `ax`, waited for within ROW_WAIT_S (re-read every 0.15 s, at most 60 reads); none then: RowMissing with what was read, never an IndexError
    (the lead, 25 Nov: newmessage-4/files-asks-nothing failed once on `IndexError list index out of range`, the permission row not yet served)."""
    rows, reads, end = s.ctl.rows(ax), 1, time.monotonic() + ROW_WAIT_S
    while not rows and time.monotonic() < end and reads < 60:
        if not getattr(s.j.ctl, "instant", False):
            time.sleep(0.15)
        rows, reads = s.ctl.rows(ax), reads + 1
    if not rows:
        try:
            ui = s.ctl.uistate()
        except Unreadable as e:
            ui = "unreadable (%s)" % e
        raise RowMissing("no row %s served within %.0f s (%d reads); uistate %r" % (ax, ROW_WAIT_S, reads, ui))
    return rows[0]


def drive_composer(j):
    if j.ctl is None and why_not_driven():
        j.notes.append("could-not-drive: " + why_not_driven())
    s = j.step("J7.4", "Composer: From, Cc, attach, dictate, send, Undo, the count ends")
    # A test copy starts its first launch (the welcome), and the composer sheet hangs off the inbox stack the welcome covers (phone round 4:
    # 25 cases red, every row of iphone-composer empty): leave it by the flow's own controls first, as inboxphone-check does.
    s._act(lambda: leave_welcome(s.j.ctl))
    # The composer is entered by the new-message door (the bar's New mail key). The reply is the reply part's own screen (surface iphone-reply, its check
    # checks/replyphone-check.py): the J7.4 steps that entered by `iphone-thread.reply` or read a reply's header, quote or own send are retired.
    s.arrive(("click", DOOR), C)
    s.expect("dictate-control-present", lambda: (len(s.ctl.rows(DICT)), row(s, DICT)["state"]), (1, "idle"))
    # a recipient, so that the message can go: two letters, the person
    s.click(C + ".to")
    s.type("Li")
    s.click("%s.%d" % (C + ".to.completions", body_read(lambda: completion_of(s, "Linea Supply"), 0)))
    # the From address: the list, a pick, the signature that follows it
    s.click(FROM)
    s.expect("from-list-has-every-account", lambda: len(s.ctl.rows(FROM + ".choices")), ACCOUNT_COUNT)
    s.click("%s.%d" % (FROM, PICK))
    s.expect("from-change", lambda: row(s, FROM)["text"], ACCOUNTS[PICK]["address"])
    s.expect("from-list-closes-on-pick", lambda: row(s, HEAD)["from_open"], False)
    s.expect("signature-follows-from", lambda: row(s, BODY)["signature"], ACCOUNTS[PICK]["signature"])
    s.expect("signature-drawn-follows-from", lambda: [r["text"] for r in s.ctl.rows(SIG)], [ACCOUNTS[PICK]["signature"]])      # drawn under the text, and it changed with the account
    # the other controls, once each
    s.click(C + ".cc.show")
    s.expect("cc-bcc-toggle", lambda: (row(s, HEAD)["cc_visible"], row(s, HEAD)["bcc_visible"]), (True, True))
    s.click(cd_door(s, "attach"))
    s.expect("attach-opens-picker", lambda: row(s, HEAD)["attach_open"], True)
    s.click(cd_door(s, "attach"))
    s.click(C + ".subject")
    s.type(" now")
    s.expect("field-takes-typing", lambda: (row(s, HEAD)["focused"], row(s, HEAD)["subject"].endswith(" now")), ("subject", True))
    # the microphone with no speech model: progress, then listening, then the words
    # The dictation, by the ONE sequence journeys/J7.py J7.4 drives too (journeys/lib/phonedictate.py): start, the progress read here,
    # then finish (the model lands on its own, listening, the words, the second tap, the words arrive).
    s._act(lambda: phonedictate.start(s.j.ctl))
    s.expect("no-model-starts-download", lambda: (row(s, MODEL)["state"], row(s, DICT)["state"]), ("downloading", "downloading"))
    s.expect("download-shows-progress", lambda: percents_seen(s), True)
    dictation = {}
    s._act(lambda: dictation.update(phonedictate.finish(s.j.ctl, SPOKEN)))
    s.expect("model-ready-after-download", lambda: (s.ctl, dictation.get("model"))[1], "ready")       # s.ctl: not judged in a dry run
    s.expect("listening-after-download", lambda: (s.ctl, dictation.get("listening"))[1], "listening")
    s.expect("dictate-state-text", lambda: (s.ctl, dictation.get("after"))[1], "text")
    s.expect("dictated-words", lambda: (norm(row(s, BODY)["dictated"]), norm(SPOKEN) in norm(row(s, BODY)["text"])), (norm(SPOKEN), True))
    # send, the undo bar, Undo back to the draft
    s.click(cd_door(s, "send"))
    s.expect("undo-send-bar", lambda: len(s.ctl.rows(UNDO)), 1)
    s.expect("undo-bar-says-sending", lambda: (row(s, UNDO)["text"], row(s, UNDO)["undo_offered"]), ("Sending", True))
    s.expect("undo-window-seconds", lambda: row(s, UNDO)["seconds"], WINDOW)
    s.expect("outbox-undoable", lambda: s.ctl.core("outbox_entry/0/state"), "undoable")
    s.click(C + ".undo.button")
    s.expect("cancel-stops-the-send", lambda: s.ctl.core("outbox_entry/0/state"), "cancelled")
    s.expect("undo-returns-to-the-draft", lambda: (len(s.ctl.rows(UNDO)), row(s, HEAD)["phase"], norm(SPOKEN) in norm(row(s, BODY)["text"])), (0, "editing", True))
    # send again and let the window run out: the bar says Sent, then the composer goes
    s.click(cd_door(s, "send"))
    s.raw("clock", "advance", WINDOW + 1)
    s.expect("second-send-leaves-after-window", lambda: s.ctl.core("outbox_entry/1/state"), "sent")
    s.expect("undo-count-end-expires", lambda: settle(s, lambda: "sent" if (not row(s, HEAD)["is_open"] or row(s, HEAD)["phase"] == "sent") else row(s, HEAD)["phase"], "sent"), "sent")
    s.expect("sent-label", lambda: settle(s, lambda: s.ctl.rows(UNDO)[0]["text"] if s.ctl.rows(UNDO) else "", "Sent"), "Sent")
    s.expect("composer-closes-after-sent", lambda: settle(s, lambda: row(s, HEAD)["is_open"], False), False)
    # a new message again, and Cancel
    s.click(DOOR)
    s.click(cd_door(s, "cancel"))
    s.expect("cancel-closes-the-composer", lambda: row(s, HEAD)["is_open"], False)


# ---------------------------------------------------------------- the newmessage part's steps (IP-newmessage-1 to 4)
DOOR = "iphone-inbox.key.field-key"              # New mail on the bar: the frame's field-key (docs/DESIGN.md rule 1), the inbox's Compose
FRAME, KEPT, ADD, PERM, OPTS, SENT, COMPL = ("iphone-frame.state", C + ".kept", C + ".add", C + ".permission", C + ".send.options", C + ".sent",
                                              C + ".to.completions")
ATT, CAM, SEND = C + ".attach", C + ".camera", C + ".send"
AI, AIW = C + ".ai", C + ".ai.write"                # "Write a draft" and frame 35's state
SIG = C + ".signature"                           # the From account's signature, drawn under the text (frame 40)
LINEA = next(m for m in FX["messages"] if m["sender"] == "Linea Supply")
LINEA_NAME, LINEA_ADDR = LINEA["sender"], LINEA["from"]
FWD = ROWS[0]                                    # the mail the open mail's Forward row forwards: the first row of the list
FWD_ACT = C + ".forward." + FWD["id"]            # the socket act that stands for the open mail part's drawn Forward row
FWD2_ACT = C + ".forward." + ROWS[1]["id"]       # a second mail's Forward, tried while the first forward's draft still holds words
FINISH_FIRST = "Finish or discard this draft before starting another."    # the Mac's own refusal line (ComposerWords.finishFirst)
BODY_TEXT = "Hi Karen, one question before we confirm."
SUBJECT = "Delivery in week 4"
TIMES = ["Tomorrow morning", "Next week"]    # the Mac's words for the same two times (TimeInWords): the lead's ruling of round 2, one name per thing
DOORS = ["camera", "library", "scan", "files"]    # the tiles of screen 42, in the drawing's order


def count(s):
    return int(s.ctl.core("outbox_entry/count"))


def state_of(s, i):
    """The state word of outbox entry `i`; "none" when the core has no such entry (an entry that was not written is the case's red, not a read error)."""
    return body_read(lambda: s.ctl.core("outbox_entry/%d/state" % i), "none")


def body_read(fn, default=None):
    """A read the drive makes BETWEEN cases (a number a later case compares with): a missing row is the case's red, never a crash of the drive."""
    try:
        return fn()
    except (IndexError, KeyError, TypeError, ValueError, Unreadable):
        return default


def completion_of(s, name):
    """The place of `name` in the list under To (the click id is `<list>.<i>`); 0 when it is not there (the case that reads the list says so)."""
    for r in s.ctl.rows(COMPL):
        if r["name"] == name:
            return int(r["ax"].rsplit(".", 1)[1])
    return 0


def undo_text(s):
    rows = s.ctl.rows(UNDO)
    return rows[0]["text"] if rows else ""


def last_sent(s):
    rows = s.ctl.rows(SENT)
    return rows[-1] if rows else {}


def is_tomorrow_0800(ms):
    d = datetime.datetime.fromtimestamp(ms / 1000.0)
    return d.date() == datetime.date.today() + datetime.timedelta(days=1) and (d.hour, d.minute) == (8, 0)


def is_monday_0800(ms):
    d = datetime.datetime.fromtimestamp(ms / 1000.0)
    today = datetime.date.today()
    return d.weekday() == 0 and (d.hour, d.minute) == (8, 0) and today < d.date() <= today + datetime.timedelta(days=8)      # 8: on a Sunday the stand-in's next Monday is a week after tomorrow's


def tracking_control_in_source(s):
    """A control for "tell me when it is opened" while the engine's draft has no such field: it would promise what the app does not do (the lead's ruling of
    round 2). Returns the tokens found in the composer's Swift; [] when none, or when the engine's `Draft` (core/crates/contracts/src/records.rs) gained a field."""
    import glob
    try:
        rec = open(os.path.join(ROOT, "core", "crates", "contracts", "src", "records.rs"), encoding="utf-8").read()
        draft = rec[rec.index("pub struct Draft"):]
        draft = draft[:draft.index("}")]
        if re.search(r"track|receipt|opened", draft, re.I):
            return []
    except (OSError, ValueError) as e:
        raise Unreadable("not judged: the engine's Draft record cannot be read at %s (%s)" % (os.path.join(ROOT, "core", "crates", "contracts", "src", "records.rs"), type(e).__name__))
    text = getattr(s.j.ctl, "source_extra", "")
    for f in sorted(glob.glob(os.path.join(ROOT, "Sources", "Features", "ComposerPhone", "*.swift"))):
        text += open(f, encoding="utf-8").read()
    return [t for t in ('Toggle(', 'systemName: "eye"', "Tell me when it is opened", "sendTracking") if t in text]


def source_text(s):
    """The composer's Swift, comments cut, as one text (a stand-in adds its broken line through `source_extra`)."""
    import glob
    text = getattr(s.j.ctl, "source_extra", "")
    for f in sorted(glob.glob(os.path.join(ROOT, "Sources", "Features", "ComposerPhone", "*.swift"))):
        for line in open(f, encoding="utf-8").read().splitlines():
            text += re.sub(r"//.*$", "", line) + "\n"
    for strip in getattr(s.j.ctl, "source_strip", ()):
        text = text.replace(strip, "")
    return text


def cards_are_in_view(s):
    """The composer's three cards (From, Add with the camera door, Send later) stand IN the screen's own view (`ComposerPhoneCard`), shown by the model's flags: no system
    sheet, no detents, no presenter. Returns what is wrong: a `.sheet(` or `presentationDetents` in the folder, or the card missing from the screen."""
    t = source_text(s)
    bad = ["a .sheet( is back"] if re.search(r"\.sheet\(", t) else []
    bad += ["presentationDetents is back"] if "presentationDetents" in t else []
    bad += ["ComposerPhoneSheets is back"] if "ComposerPhoneSheets" in t else []
    bad += ["the screen holds no card"] if ".overlay { ComposerPhoneCard(state: state) }" not in t else []
    return bad


def composer_is_a_page(s):
    """New message is a full page pushed like the reply (the drawing: white to the top), registered with `PhoneRegistry.addScreen`, not a system sheet of the root. True when so."""
    t = source_text(s)
    return "PhoneRegistry.addScreen(surface: ComposerPhoneIds.surface" in t and "canLeave: { !ComposerModel.shared.isCounting }" in t


def one_time_rule(s):
    """The Send later card's times go through the frame's `PhoneTime.ahead`, the snooze sheet's rule; no second formatter of its own for them. [] when so (the file-name stamp
    of a capture is a name, not a time shown)."""
    t = source_text(s)
    bad = [] if "PhoneTime.ahead(date, now: now, locale: Locale(identifier: Words.current))" in t else ["no PhoneTime.ahead"]
    bad += ["clockWords is back"] if "clockWords" in t else []
    bad += ["a formatter of HH:mm"] if re.search(r'dateFormat\s*=\s*"HH:mm"', t) else []
    return bad


def card_stands_clear(s):
    """NM1 and NM7: a card of the page takes the keyboard down (and gives the focus back), and its ground is the raised one (`PhoneGround.card`) running under the home
    indicator, so its edge shows in dark and it stands at the screen's foot. Returns what is missing."""
    t = source_text(s)
    need = {"keyboard-down": "if new != nil, old == nil { focused = nil; Self.hideKeyboard() }", "focus-back": "else if new == nil, old != nil { state.focusNonce += 1 }",
            "raised-ground": ".fill(scheme == .dark ? PhoneGround.card : PhoneGround.grouped)", "ground-to-the-foot": ".ignoresSafeArea(edges: .bottom)"}
    return [k for k, tok in need.items() if tok not in t]


def test_file_is_a_picture(s):
    """NM6: the test copy's shared file holds real picture data (a JPEG made with ImageIO), not zeros, so the file card can make its thumbnail. [] when so."""
    t = source_text(s)
    return [] if "Self.testPicture(bytes: 2_400_000)" in t and "public.jpeg" in t else ["the test file is not a picture"]


def focus_waits_for_the_window(s):
    """The first focus of the page is asked when its view is in a window (`ComposerPhoneInWindow`), the event after which a field can take it; and the hold of the test copy
    puts the undo window a day ahead so the picture of "Sending" stands still. [] when both are in the Swift."""
    t = source_text(s)
    need = {"in-window": ".background(ComposerPhoneInWindow { inWindow() })", "did-move": "didMoveToWindow", "hold-freezes-the-ring": "state.holdDone ? state.holdStart : c.startedAt"}
    return [k for k, tok in need.items() if tok not in t]


def draft_has_no_second_sign_off(s):
    """NM5: a draft landing on a message with a signature carries no sign-off of its own: the phone wraps the writer for one write (`ComposerPhoneSignOff`) and trims a last paragraph
    that closes ("Best,") or is words of the signature ("Assem"). [] when the wrapper is in place and trims on those two rules."""
    t = source_text(s)
    need = {"wrap": "cm.writer = ComposerPhoneSignOff(base: base, signature: cm.signature)", "restore": "defer { cm.writer = base }", "closing": "lines[0].hasSuffix(\",\")",
            "in-signature": "sig.localizedCaseInsensitiveContains($0)"}
    return [k for k, tok in need.items() if tok not in t]


def shown_follows_the_flags(s):
    """`sheet_shown` is read from the model's flags, not from the appear counts that follow a turn later: a read right after a tap or a scrim click is the card now. True when so."""
    return 'public var sheetShown: String { wanted?.rawValue ?? "" }' in source_text(s)


def send_key_reports_its_box(s):
    """The Send key reports its box to the frame (`PhoneFrameState.setKeyFrame`), so the send wave's ring starts at the key even though the key is gone when the wave fires. True when so."""
    return "PhoneFrameState.shared.setKeyFrame(ComposerPhoneIds.send, $0)" in source_text(s)


def card_metrics_as_drawn(s):
    """NM9 and NM10 (pairs 025, 027, 028 of 21 Nov): the card's title stands 2 under the grabber's margin (`cardTitleTop`, kit.css `.sheet h5`), not 20 (built 53 under the card's top,
    drawn 35); the tile signs are font 15 (about 18 drawn) and the Send lines' signs 16 (about 17). Read in the metrics file: no row serves a sign's size. Returns what departs."""
    t = source_text(s)
    need = {"title-top": "static let cardTitleTop: CGFloat = 2", "tile-sign": "static let composerTileGlyph: CGFloat = 15", "line-sign": "static let composerSheetGlyph: CGFloat = 16",
            "add-title": ".padding(.top, PhoneMetrics.cardTitleTop)"}
    return [k for k, tok in need.items() if tok not in t]


def draft_keys_gap(s):
    """"Write again" stands 14 after "Discard draft" (drawing 35; the reply's page since 20dd64ece): the two keys sit in their own row with `composerDraftKeysGap` (12, the bar's 14 less the
    2 of side room the pair read: 16 built). True when so."""
    t = source_text(s)
    return "static let composerDraftKeysGap: CGFloat = 12" in t and "HStack(spacing: PhoneMetrics.composerDraftKeysGap)" in t


def send_tells_the_frame_first(s):
    """Every Send entry (the key's tap and accessibility act, the socket's click, the Send card's "send now") ends in `ComposerPhoneState.send`, whose first act after its guard is
    `PhoneFrameState.shared.pressed(ComposerPhoneIds.send)`, before any state change of the send (so the wave starts under the key). Returns what departs."""
    t = source_text(s)
    bad = []
    i = t.find("func send(_ m: AppModel) -> Bool {")
    if i < 0:
        return ["no send"]
    body = t[i:i + 1400]
    p = body.find("PhoneFrameState.shared.pressed(ComposerPhoneIds.send)")
    c = body.find("commitRecipient()")
    if p < 0 or (c >= 0 and p > c):
        bad.append("pressed is missing or after the first state change")
    for entry in ("{ _ = state.send(m) }", "ComposerPhoneIds.send: { m in state.send(m) }", "let acted = ComposerPhoneState.shared.send(m)"):
        if entry not in t:
            bad.append("an entry no longer ends in send: " + entry)
    return bad


def tiles_and_ground_as_drawn(s):
    """NM13 and NM14 (pair 025, 21 Nov): the Add tiles' signs stand in the kit's 26 box (`composerTileSignBox`, the tile 83 tall as drawn, built 76); the cards stand on the kit's grouped
    ground in light and the raised ground in dark (the contents carry none of their own), the tiles on the quiet fill. Returns what departs."""
    t = source_text(s)
    need = {"sign-box": "static let composerTileSignBox: CGFloat = 26", "sign-framed": ".frame(height: PhoneMetrics.composerTileSignBox, alignment: .leading)",
            "tile-fill": "fill(PhoneGround.trackFill)", "card-ground": "scheme == .dark ? PhoneGround.card : PhoneGround.grouped"}
    bad = [k for k, tok in need.items() if tok not in t]
    bad += ["a content draws its own ground"] if ".background(PhoneGround.card)" in t or ".background(PhoneGround.list)" in t.split("struct ComposerPhoneFromList")[1].split("struct ComposerPhoneCompletions")[0] else []
    return bad


def instruction_takes_focus_and_body_has_its_id(s):
    """Two points of the AI draft step: the instruction field is focused one turn after it is built (`onChange(of: ai.asking)`), a focus given in the turn that builds it is dropped; and the
    words field stands in a container carrying OUR id (`iphone-composer.body`), since the editor's own id on its text view took it. [] when both are in the Swift."""
    t = source_text(s)
    need = {"focus-after-build": "if asking { Task { @MainActor in focused = .instruction", "body-container": ".accessibilityElement(children: .contain)\n                .whooshAx(ComposerPhoneIds.body)"}
    flat = re.sub(r"\s+", " ", t)
    return [k for k, tok in need.items() if re.sub(r"\s+", " ", tok) not in flat]


def measured_views_are_marked(s):
    """The socket's `measure` reads frames only from views marked `.whooshAx(id)` (FrameProbe.swift: SwiftUI builds no accessibility tree without an assistive client, so a plain
    `.accessibilityIdentifier` is never found: "0 accessibility elements walked"). The three views the flow case measures (the words field, the signature, the change field) are marked so.
    Returns the ones that are not."""
    t = re.sub(r"\s+", " ", source_text(s))
    return [i for i in ("body", "signature", "aiChange") if ".whooshAx(ComposerPhoneIds.%s)" % i not in t]


def times_never_twice(s):
    """The Send card never offers one moment twice: when the Mac's "Next week" is tomorrow's own moment (a Sunday), the card's line takes the Monday after. True when the rule is in the Swift."""
    return "date <= first.date" in re.sub(r"\s+", " ", source_text(s))


def sheets_go_through_the_guard(s):
    """Every item presentation of the composer goes through the frame's guard (`.phoneSheet(item:` / `.phoneFullScreenCover(item:`, PhoneSheetGuard.swift): a raw
    `.sheet(item:` or `.fullScreenCover(item:` takes the late nil of a leaving sheet and closes the next one before it opens. [] when none is left."""
    t = source_text(s)
    return [m for m in re.findall(r"(?<![A-Za-z])(?:sheet|fullScreenCover)\(item:", t)]


def one_capsule_look(s):
    """The undo window is the frame's capsule (`PhoneCapsule(source:sheet:)`) over the Mac composer's state, never a second drawing here, and never registered with the frame
    (the sheet or the frame, never both; FL98). True when the screen draws the frame's capsule, `ComposerPhoneUndo` is gone, and no `setUndoSource(` is called."""
    t = source_text(s)
    return ("PhoneCapsule(source: undoSource, sheet: ComposerPhoneIds.undo)" in t and "struct ComposerPhoneUndo " not in t and "ComposerPhoneUndo(" not in t and "ComposerPhoneDoneBeat" not in t and "var undoDone: String?" in t and "PhoneCapsule.undoAct(src)()" in t and "PhoneCapsule.okAct(src)()" in t and "iphone-frame.undo" not in t
            and "setUndoSource(" not in t and "ComposerPhoneUndoSource" in t)


def picture_points_in_source(s):
    """Points of the lead's picture reading (int 19, sheets 010 to 013), each read in the Swift: the chip says the contact's name as the Mac's chip does; the line
    under the header is not drawn once the capsule says "Scheduled for"; the Add and Send sheets are as tall as their content. Returns the points that are missing."""
    t = source_text(s)
    need = {"card-follows-the-sheet": ".onAppear { add.cardDoor = add.door }", "chip-shows-the-name": "model.contactName(address) ?? address", "scheduled-says-it-once": "!state.isScheduled,",
            "sheets-as-tall-as-their-content": "reportsSheetHeight()"}
    return [k for k, tok in need.items() if tok not in t]


def drawn_frames_in_source(s):
    """Frames 40 and 41 of the accepted drawing, read in the Swift (sizes live in ComposerPhoneMetrics.swift, each cited to its style rule): the frame's top line and large
    title; the row's label column and height; the chip's tint, accent words and radius; the flat tool line with the selection-colour send; the suggestions alone while
    people are listed. Returns what is missing."""
    t = source_text(s)
    need = {"top-line": "PhoneTopLine(surface:", "title-line": "PhoneTitleLine(title:",
            "row-label-column": "PhoneMetrics.composerLabelColumn", "row-min-height": "PhoneMetrics.composerRowMin",
            "chip-tint": "WhooshPalette.mine, in: RoundedRectangle(cornerRadius: PhoneMetrics.composerChipRadius", "chip-accent": "PhoneType.chip).foregroundStyle(WhooshPalette.accent)",
            "tool-line-flat": ".frame(height: PhoneMetrics.composerBarHeight)", "send-selection": "WhooshPalette.selection) : AnyShapeStyle(WhooshPalette.fill)",
            "suggestions-alone": "if !suggesting {", "frame-35-keys": "ReplyPhoneWords.discardDraft"}
    bad = [k for k, tok in need.items() if tok not in t]
    if "whooshGlass" in open(os.path.join(ROOT, "Sources", "Features", "ComposerPhone", "ComposerPhoneBar.swift"), encoding="utf-8").read():
        bad.append("tool line draws glass")
    return bad


def card_asked_once(s):
    """The camera card is in the view: it appears once and stays until the owner answers (no `disappear:add` after its last `appear:add`: a card taken back and drawn
    again was the system sheet's trouble, trials 22e to 23b). True when so, else the events read."""
    ev = (settle(s, lambda: row(s, HEAD).get("sheet_events") or "", row(s, HEAD).get("sheet_events") or "") or "").split()
    last = max((i for i, e in enumerate(ev) if e == "appear:add"), default=-1)
    return True if last >= 0 and "disappear:add" not in ev[last:] else " ".join(ev[-12:])


def camera_card_drawn(s):
    """The camera's card is drawn: the Add card's content is on screen AND the door it shows is the camera's (`add_door`), so a case that names the camera fails when the four
    tiles stand there. "add" when both; else what was read."""
    got = drawn(s, "add")
    door = settle(s, lambda: row(s, HEAD).get("add_door"), "camera")
    return "add" if got == "add" and door == "camera" else "%s add_door=%r" % (got, door)


def appears_of(s, kind):
    """How many times a sheet kind's content has appeared since the reset (`appear_totals` of the header row, counted in ComposerPhoneState.contentAppeared; the
    events list keeps only the last 24, so it cannot count)."""
    raw = row(s, HEAD).get("appear_totals") or ""
    for part in raw.split(","):
        k, _, v = part.partition("=")
        if k == kind and v.isdigit():
            return int(v)
    return 0


def card_shows_once(s, before):
    """What a person sees: after the camera key the card appears exactly once (appear:add counted from before the key), and no second appearance follows a dismissal."""
    return settle(s, lambda: appears_of(s, "add") - before, 1)


def frame_of(s, ax):
    """The box of one id, in points. The screen is read only once it stands: the walk answers 'nothing carries that id (0 elements walked)' while a sheet covers
    the screen or before it is drawn (trial local3), so the read waits for the screen's own row (the composer open, the AI draft shown) and asks again, up to 6 s."""
    def box():
        if not row(s, HEAD).get("is_open"):
            return None
        try:
            return s.ctl.measure(ax).get("frame") or {}
        except Unreadable:
            return None
    f = None
    for _ in range(40):
        f = box()
        if f:
            break
        if not getattr(s.j.ctl, "instant", False):
            time.sleep(0.15)
    if not f:
        f = s.ctl.measure(ax).get("frame") or {}
    return f.get("y", 0), f.get("y", 0) + f.get("h", 0)


def cancel_edge(s):
    """The left edge of "Cancel" on the page: the frame's top line holds it at 16 (`topLead`, the reply's edge). "ok" within a point; else the edge read (24 when a gap of the
    old sheet's `gutter - 8` is added on the frame's 16)."""
    box = None
    for _ in range(40):
        try:
            box = s.ctl.measure(C + ".cancel").get("frame") or None
        except Unreadable:
            box = None
        if box:
            break
        if not getattr(s.j.ctl, "instant", False):
            time.sleep(0.15)
    x = (box or {}).get("x")
    return "ok" if x is not None and abs(x - 16) <= 1 else x


def flow_boxes(s):
    """Frames 35 and 40: the change field's box starts right under the draft's last line (the body's own height: the editor fits its text), and the signature stands
    in the same flow, after the draft; the change field comes after the signature (the whole message first). Points from `measure`; a gap above 24 points is a field left at the foot. True, or the three boxes."""
    b, c, g = frame_of(s, C + ".body"), frame_of(s, C + ".ai.change"), frame_of(s, C + ".signature")
    ok = 0 <= g[0] - b[1] <= 24 and 0 <= c[0] - g[1] <= 24
    return True if ok else "body %s, change field %s, signature %s" % (b, c, g)


def appearing_never_opens_a_draft(s):
    """`appeared` (the screen's onAppear) opens a draft only while the overlay still names the composer (`m.overlay == ComposerPhoneIds.surface`): after Cancel the
    overlay is nil, and an appearance during the dismissal asked for a NEW draft, which the Mac's rule refuses over the draft with words ("Finish or discard this
    draft...") and reopens the composer (trial 22b, newmessage-5/cancel-closes: open, line = that sentence). True when the guard is there."""
    return "guard m.overlay == ComposerPhoneIds.surface, !model.isOpen else { return }" in source_text(s)


LOOK = {   # the lead's reading of the pairs (match-reshoot1, 20 Nov): each point, the tokens the Swift must hold, the drawing's rule beside it
    "tool-line": ["Image(systemName: symbol).font(.system(size: PhoneMetrics.composerGlyphFont, weight: .medium))",       # check-compose.html `.crow .ic`: about 20 points, the drawn stroke (2 on 24, 1.9 pt at 23) is heavier than a light symbol
                  'Image(systemName: "mic").font(.system(size: PhoneMetrics.composerGlyphFont, weight: .medium))',
                  "PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneMetrics.composerAiSign)"],                 # the drawn star (k.mjs:11), one copy in the frame; none of its path here
    "rows-and-chip": ['Image(systemName: "xmark").font(.system(size: PhoneMetrics.composerChipCrossFont, weight: .medium))',   # kit.css:55 `.cto svg`: small and light
                      "frame(minHeight: PhoneMetrics.composerSheetRow)",                                                    # kit.css `.sr`: 47, built 50
                      "if line { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }"],
    "sheets": ["phoneText(PhoneType.sheetTitle)", "phoneText(PhoneType.tileWord)", "PhoneMetrics.composerTileGlyph, weight: PhoneMetrics.groupSignWeight", "PhoneMetrics.composerSheetGlyph, weight: PhoneMetrics.groupSignWeight",   # kit.css `.sheet h5` 20/700, `.tiles div` 15/500, `.tiles svg` 26
               "phoneText(PhoneType.personName)",                                                                                  # kit.css `.pp b` 16/500
               "PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneMetrics.composerNoteSign)"],                                     # frame 35 `.ainote svg`
    "share-tile": ["ComposerPhoneTileLead(attachment: a)", 'Words.text("Picture") + " · " + size', "Task.detached(priority: .utility)", "phoneText(PhoneType.tileName)", "background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: PhoneMetrics.tileRadius + WhooshSpacing.s2"],   # drawing 71: name 15 semibold on a chip-fill card, radius 16
    "attached-caption": ["cm.attachments.contains(where: { cm.line == ComposerWords.attached($0.name) })"],      # the line repeats the tile that stands under it
    "flow": ["RichTextEditor(session: cm.session, fitsContent: true)", "ScrollView {", "editor\n                        signature\n                        if ai.changeShown { ComposerPhoneAIChange(ai: ai, focus: $focused) }"],   # frames 35 and 40: note, text, change field, signature, quote in one flow
    "body-edge": [".padding(.horizontal, -PhoneMetrics.composerTextPad)", "alignment: .topLeading)", ".padding(.top, PhoneMetrics.composerBodyTop - WhooshSpacing.s12)",   # kit.css:61 `.cbody` padding 14 16: first line 14 down, the words on the fields' edge
                  ".padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, WhooshSpacing.s8)"],                  # the signature on the same edge
    "from-sign": ['Image(systemName: "chevron.up.chevron.down")'],       # the Mac's own From menu (ComposerHeader.swift) draws this pair: the phone keeps it
    "field-ink": ["Text(label).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.secondaryLabel)",      # kit.css:60 `.cf b`, the frame's second ink
                  "PhoneMetrics.composerRowMin - WhooshMetrics.separator"],                                    # kit.css:60 `.cf` min-height 46 with its border
}


def look_missing(s, group):
    """The tokens of one group of look points that the composer's Swift lacks (comments cut). [] when it holds them all."""
    t = source_text(s)
    return [tok for tok in LOOK[group] if tok not in t]


def drawn(s, want):
    """`want` when the sheet's content has appeared on screen within the wait; else the rows it read (which sheet is shown, what the model asks for), so a FAIL prints them.
    The wait is the case's own (the sheet comes after the tap), not a wait added for another part's delay."""
    got = settle(s, lambda: row(s, HEAD)["sheet_shown"], want)
    if got == want:
        return want
    h, p = row(s, HEAD), (s.ctl.rows(PERM) or [{}])[0]
    return "shown=%r add_open=%r options_open=%r from_open=%r door=%r card=%r getter=%r appear_calls=%r disappear_calls=%r counts=%r events=%r" % (
        got, h.get("add_open"), h.get("options_open"), h.get("from_open"), p.get("door"), p.get("card"), h.get("sheet_getter"),
        h.get("appear_calls"), h.get("disappear_calls"), h.get("shown_counts"), h.get("sheet_events"))


MAC_KEYS = re.compile(r"\b(Fn|Command|Cmd|Option|Alt|Escape|Esc|Return|Enter|Shift|Ctrl|Control)\b|[\u2318\u2325\u21e7\u2303\u238b]")


def mac_keys_in_source(s):
    """Every string of the phone composer that names a Mac key (Fn, Command, Option, Escape, Return as a key, Shift, Control), and the Mac's body sentence
    ("Write your message. Hold Fn to speak.") used through `ComposerWords.bodyPlaceholder`. [] when none. A shortcut binding name ("\u2318Enter") is not shown, so it is not a string of the screen."""
    text = source_text(s)
    found = ["ComposerWords.bodyPlaceholder"] if "ComposerWords.bodyPlaceholder" in text else []
    for lit in re.findall(r'"((?:[^"\\\n]|\\.)*)"', text):
        if re.fullmatch(r"[\u2318\u2325\u21e7\u2303]\w+", lit):
            continue
        if MAC_KEYS.search(lit):
            found.append(lit)
    return found


LANGS14 = ["en", "fr", "nl", "de", "es", "it", "pt", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans"]


def words_not_in_catalogue(s):
    """Every `Words.text("...")` sentence of the phone composer is a key of Sources/Resources/Localizable.xcstrings with all 14 languages (the rule of
    checks/words-catalogue-check.py). No excuse: a sentence whose key is missing, or lacks a language, is returned. Red on a tree whose catalogue lacks one."""
    text = source_text(s)
    keys = [m for m in re.findall(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"', text) if "\\(" not in m]
    cat = getattr(s.j.ctl, "catalogue", None)          # the stand-in's own catalogue; the app run reads the tree's
    if cat is None:
        try:
            cat = json.load(open(os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings"), encoding="utf-8"))["strings"]
        except (OSError, ValueError, KeyError):
            raise Unreadable("the catalogue cannot be read")
    bad = []
    for k in sorted(set(keys)):
        k = k.replace('\\"', '"')
        have = cat.get(k, {}).get("localizations", {})
        if any(not have.get(l, {}).get("stringUnit", {}).get("value") for l in LANGS14):
            bad.append(k)
    return bad


def opaque_foot_in_source(s):
    """The owner's rule: no faded text. The foot row stands on an opaque ground (the list ground, as the frame's foot does) and no fade is drawn over the text."""
    t = source_text(s)
    bar = open(os.path.join(ROOT, "Sources", "Features", "ComposerPhone", "ComposerPhoneBar.swift"), encoding="utf-8").read()
    return ".background(PhoneGround.list)" in bar and "bottomFade" not in t and "LinearGradient" not in t


def test_copy_is_the_socket_variable(s):
    """`ComposerPhoneState.testCopy`, the guard of the test acts, is true only when the test tool's socket variable is set. A release build has no socket
    (checks/iphone/lib/releaseguard.py: the listener and its bootstrap are compiled out), so no act is reachable there; this reads that the guard itself means
    that variable and not `true`. True when the definition reads it."""
    return bool(re.search(r'static let testCopy\s*=\s*!\(ProcessInfo\.processInfo\.environment\["WHOOSH_SOCKET_DIR"\]', source_text(s)))


def test_act_in_source(s):
    """The hold act is a TEST act: its id carries the test name and is registered only when the test tool's socket variable is set (`ComposerPhoneState.testCopy`),
    so a real copy registers no `iphone-composer.dev.*` or `.test-*` id. Returns what is wrong; [] when right."""
    text = source_text(s)
    bad = []
    if '"iphone-composer.test-hold-done"' not in text:
        bad.append("the id is not iphone-composer.test-hold-done")
    if '"iphone-composer.dev.' in text:
        bad.append("an iphone-composer.dev.* id is left")
    if not re.search(r"if\s+ComposerPhoneState\.testCopy\s*\{[^}\n]*ComposerPhoneIds\.holdDone\]", text):
        bad.append("the hold act is registered on a real copy")
    if not re.search(r"if\s+ComposerPhoneState\.testCopy\s*\{[^\n]*ComposerPhoneIds\.testFixtureWriter\]", text):
        bad.append("the fixture writer act is registered on a real copy")
    return bad


def sheet_presenters_in_source(s):
    """The three sheets (From, Add, Send later) go through one presenter: no `.sheet(isPresented:` is left in the composer's Swift."""
    return len(re.findall(r"\.sheet\(isPresented:", source_text(s)))


def tile_sizes_ok(s):
    """Each file tile of the forward draws a size in digits ("2 kB"), never "Zero KB", and none at all for a file of 0 bytes."""
    rows = s.ctl.rows(C + ".attachments")
    return bool(rows) and all("Zero" not in r["size"] and ((r["size"] == "") if r["bytes"] == 0 else (r["size"] != "")) for r in rows)


def held_capsule(s):
    """Past the beat of the capsule (a second and more on the app; three reads on the stand-in), is the composer still open on "Scheduled for ..."?"""
    if not getattr(s.j.ctl, "instant", False):
        time.sleep(1.5)
    for _ in range(3):
        row(s, HEAD)
    return (row(s, HEAD)["is_open"], undo_text(s).startswith("Scheduled"))


def open_new(s):
    """New mail on the bar, with no verdict: the cases of the step that is judging read the screen themselves."""
    s.click(DOOR)


def fill(s):
    """A message to Linea Supply with words: two letters, the person, the body. Reads nothing; the case that needs the result reads it."""
    s.click(C + ".to")
    s.type("Li")
    s.click("%s.%d" % (COMPL, completion_of(s, LINEA_NAME)))
    s.click(C + ".body")
    s.type(BODY_TEXT)


def left(s):
    """False when the composer is closed within the wait; else the rows that say why it stays (the phase, the counting flag, the line, the undo bar, the sheets)."""
    got = settle(s, lambda: row(s, HEAD)["is_open"], False)
    if got is False:
        return False
    h = row(s, HEAD)
    return "open phase=%r counting=%r line=%r undo_rows=%d options_open=%r add_open=%r open_calls=%r close_acts=%r arrive_calls=%r surface=%r overlay=%r" % (
        h.get("phase"), h.get("is_counting"), h.get("line"), len(s.ctl.rows(UNDO)), h.get("options_open"), h.get("add_open"),
        h.get("open_calls"), h.get("close_acts"), h.get("arrive_calls"), h.get("surface"), h.get("overlay"))


def leave(s):
    s.click(cd_door(s, "cancel"))
    s.expect("cancel-closes", lambda: left(s), False)


def drive_new(j):
    # ---- IP-newmessage-1: 40, 41, 42
    s = j.step("newmessage-1", "New message: 40, the people 41, the Add sheet 42")
    s._act(lambda: leave_welcome(s.j.ctl))                    # a test copy starts on the welcome, which covers the inbox's bar
    s.arrive(("click", DOOR), C)
    s.expect("kind-new", lambda: (row(s, HEAD)["is_open"], row(s, HEAD)["kind"]), (True, "new"))
    s.expect("no-mac-key-on-the-phone", lambda: mac_keys_in_source(s), [])
    s.expect("one-sheet-presenter", lambda: sheet_presenters_in_source(s), 0)
    s.expect("composer-is-a-page", lambda: composer_is_a_page(s), True)
    s.expect("add-door-in-source", lambda: [] if 'row["add_door"] = !s.add.open ? "" : (s.add.door?.rawValue ?? "tiles")' in source_text(s) else ["the state row serves no add_door"], [])
    s.expect("cards-are-in-view", lambda: cards_are_in_view(s), [])
    s.expect("one-time-rule", lambda: one_time_rule(s), [])
    s.expect("card-stands-clear", lambda: card_stands_clear(s), [])
    s.expect("test-file-is-a-picture", lambda: test_file_is_a_picture(s), [])
    s.expect("focus-waits-for-the-window", lambda: focus_waits_for_the_window(s), [])
    s.expect("draft-has-no-second-sign-off", lambda: draft_has_no_second_sign_off(s), [])
    s.expect("shown-follows-the-flags", lambda: shown_follows_the_flags(s), True)
    s.expect("send-key-reports-its-box", lambda: send_key_reports_its_box(s), True)
    s.expect("card-metrics-as-drawn", lambda: card_metrics_as_drawn(s), [])
    s.expect("draft-keys-gap", lambda: draft_keys_gap(s), True)
    s.expect("send-tells-the-frame-first", lambda: send_tells_the_frame_first(s), [])
    s.expect("tiles-and-ground-as-drawn", lambda: tiles_and_ground_as_drawn(s), [])
    s.expect("instruction-focus-and-body-id", lambda: instruction_takes_focus_and_body_has_its_id(s), [])
    s.expect("measured-views-are-marked", lambda: measured_views_are_marked(s), [])
    s.expect("times-never-twice", lambda: times_never_twice(s), True)
    s.expect("sheets-go-through-the-guard", lambda: sheets_go_through_the_guard(s), [])
    s.expect("one-capsule-look", lambda: one_capsule_look(s), True)
    s.expect("look-field-ink", lambda: look_missing(s, "field-ink"), [])
    s.expect("look-body-edge", lambda: look_missing(s, "body-edge"), [])
    s.expect("look-from-sign-is-the-macs", lambda: look_missing(s, "from-sign"), [])
    s.expect("look-title-to-from-gap", lambda: (["a bottom gap under the title line"] if re.search(r"PhoneTitleLine\(title: ComposerWords\.title\(cm\.kind\)\)\s*\}\s*\.padding\(\.bottom", source_text(s)) else []), [])
    s.expect("look-attached-caption", lambda: look_missing(s, "attached-caption"), [])
    s.expect("look-flow", lambda: look_missing(s, "flow") + (["the old groupRow is still called"] if "PhoneMetrics.groupRow)" in source_text(s) else []), [])
    s.expect("look-share-tile", lambda: look_missing(s, "share-tile"), [])
    s.expect("look-rows-and-chip", lambda: look_missing(s, "rows-and-chip"), [])
    s.expect("look-sheets", lambda: look_missing(s, "sheets"), [])
    s.expect("look-tool-line", lambda: look_missing(s, "tool-line") + (["a copy of the star's path"] if "addCurve" in source_text(s) else []), [])
    s.expect("appearing-never-opens-a-draft", lambda: appearing_never_opens_a_draft(s), True)
    s.expect("picture-points-are-built", lambda: picture_points_in_source(s), [])
    s.expect("frames-40-41-as-drawn", lambda: drawn_frames_in_source(s), [])
    s.expect("test-act-only-on-test-copies", lambda: test_act_in_source(s), [])
    s.expect("test-copy-is-the-socket-variable", lambda: test_copy_is_the_socket_variable(s), True)
    s.expect("opaque-foot-no-fade", lambda: opaque_foot_in_source(s), True)
    s.expect("every-sentence-is-a-catalogue-key", lambda: words_not_in_catalogue(s), [])
    s.expect("cursor-in-to", lambda: settle(s, lambda: row(s, HEAD)["cursor"], "to"), "to")
    s.expect("no-foot-bar", lambda: (row(s, FRAME)["mode"], row(s, FRAME)["keys"]), ("none", []))
    n_empty = body_read(lambda: count(s), 0)
    s.click(cd_door(s, "send"))                                              # nothing written yet: refused in words, no entry
    s.expect("empty-send-refused", lambda: (count(s) - n_empty, row(s, HEAD)["line"] != ""), (0, True))
    s.click(C + ".to")
    s.type("Li")
    s.expect("two-letters-list-people", lambda: len(s.ctl.rows(COMPL)) > 0, True)
    s.expect("list-names-linea-supply", lambda: LINEA_NAME in [r["name"] for r in s.ctl.rows(COMPL)], True)
    s.expect("suggestion-has-its-account", lambda: [r["account"] for r in s.ctl.rows(COMPL)][:1], [LINEA["account"]])   # frame 41: the account's emblem at the row's end
    s.click("%s.%d" % (COMPL, completion_of(s, LINEA_NAME)))
    s.expect("tap-person-makes-chip", lambda: row(s, HEAD)["to"], [LINEA_ADDR])
    s.click(C + ".to.chip.0.remove")
    s.expect("chip-remove", lambda: row(s, HEAD)["to"], [])
    s.type("Li")
    s.click("%s.%d" % (COMPL, completion_of(s, LINEA_NAME)))
    s.click(C + ".cc.show")
    s.expect("cc-bcc-toggle", lambda: (row(s, HEAD)["cc_visible"], row(s, HEAD)["bcc_visible"]), (True, True))
    s.click(FROM)
    s.expect("from-opens", lambda: row(s, HEAD)["from_open"], True)
    s.click(FROM)
    seen = []                                                  # the three cards in a row, no wait between: each is on the first read after its tap
    for opener in (FROM, ATT, OPTS):
        s.click(opener)
        seen.append((s.ctl.rows(HEAD) or [{}])[0].get("sheet_shown", "?"))
        s.click(C + ".card.scrim")
        seen.append((s.ctl.rows(HEAD) or [{}])[0].get("sheet_shown", "?"))
    s.expect("cards-in-a-row", lambda: seen, ["from", "", "add", "", "send", ""])
    s.expect("cancel-edge", lambda: cancel_edge(s), "ok")
    s.click(C + ".subject")
    s.type(SUBJECT)
    s.expect("subject-takes-typing", lambda: (settle(s, lambda: row(s, HEAD)["cursor"], "subject"), row(s, HEAD)["subject"]), ("subject", SUBJECT))   # the cursor follows once the Add sheet has left
    s.click(BODY)
    s.type(BODY_TEXT)
    s.expect("body-takes-typing", lambda: BODY_TEXT in row(s, BODY)["text"], True)
    s.expect("signature-drawn", lambda: [r["text"] for r in s.ctl.rows(SIG)], [ACCOUNTS[0]["signature"]])       # frame 40: the From account's signature, grey, under the text
    s.expect("sent-text-carries-the-signature-once", lambda: (lambda t: (t.count(ACCOUNTS[0]["signature"]), t.endswith(ACCOUNTS[0]["signature"])))(row(s, BODY)["outgoing"]), (1, True))
    s.expect("draft-kept", lambda: (settle(s, lambda: len(s.ctl.rows(KEPT)), 1), row(s, KEPT)["text"]), (1, "Draft kept"))
    s.click(cd_door(s, "attach"))
    s.expect("file-mark-opens-add-sheet", lambda: (len(s.ctl.rows(ADD)), row(s, HEAD)["add_open"]), (1, True))
    s.expect("add-sheet-drawn", lambda: drawn(s, "add"), "add")      # asked for is not drawn: the content has appeared on screen
    s.expect("add-sheet-four-doors", lambda: row(s, ADD)["tiles"], DOORS)
    s.click(cd_door(s, "attach"))
    s.expect("file-mark-closes-add-sheet", lambda: (len(s.ctl.rows(ADD)), row(s, HEAD)["add_open"]), (0, False))
    leave(s)

    # ---- IP-newmessage-2: Send, the outbox entry, Undo
    s = j.step("newmessage-2", "Send: the outbox entry, Undo brings the draft back")
    open_new(s)                                                # Cancel kept the draft of step 1: it comes back as it was (the Mac's rule)
    s.expect("draft-comes-back", lambda: (row(s, HEAD)["to"], BODY_TEXT in row(s, BODY)["text"]), ([LINEA_ADDR], True))
    n0 = body_read(lambda: count(s), 0)
    s.click(cd_door(s, "send"))
    s.expect("send-writes-outbox-entry", lambda: count(s) - n0, 1)
    s.expect("entry-undoable", lambda: s.ctl.core("outbox_entry/%d/state" % n0), "undoable")
    s.expect("undo-bar-says-sending", lambda: (row(s, UNDO)["text"], row(s, UNDO)["undo_offered"]), ("Sending", True))
    s.click(C + ".undo.button")
    s.expect("undo-cancels-entry", lambda: s.ctl.core("outbox_entry/%d/state" % n0), "cancelled")
    s.expect("undo-brings-draft-back", lambda: (row(s, HEAD)["phase"], BODY_TEXT in row(s, BODY)["text"], row(s, HEAD)["to"]), ("editing", True, [LINEA_ADDR]))
    s.click(OPTS)
    s.click(C + ".send.now")
    s.expect("send-now-row-sends", lambda: (count(s) - n0, state_of(s, n0 + 1)), (2, "undoable"))
    s.expect("send-now-recorded", lambda: last_sent(s)["at_ms"], 0)
    s.click(C + ".undo.button")
    leave(s)

    # ---- IP-newmessage-3: long press Send, the times
    s = j.step("newmessage-3", "Send later: the times")
    open_new(s)                                                # the draft of step 2 is still there
    s.click(OPTS)
    s.expect("long-press-opens-times", lambda: (len(s.ctl.rows(OPTS)), row(s, OPTS)["open"]), (1, True))
    s.expect("send-sheet-drawn", lambda: drawn(s, "send"), "send")
    s.expect("two-times-listed", lambda: [t["text"] for t in row(s, OPTS)["times"]], TIMES)
    s.expect("later-today-listed", lambda: row(s, OPTS)["later"]["text"], "Later today")      # the Mac lists it first (ComposerSchedule.swift:14)
    s.expect("clock-is-24-hour", lambda: [bool(re.fullmatch(r"(?:[A-Z][a-z]{2} |\d{1,2} [A-Z][a-z]{2} )?\d\d:\d\d", t["clock"])) for t in row(s, OPTS)["times"]], [True, True])   # "08:00", as the inbox, never "8:00 AM"
    s.expect("times-are-distinct", lambda: len({t["at_ms"] for t in row(s, OPTS)["times"]}) == len(row(s, OPTS)["times"]), True)
    s.expect("tomorrow-is-0800", lambda: is_tomorrow_0800(row(s, OPTS)["times"][0]["at_ms"]), True)
    s.expect("monday-is-0800", lambda: is_monday_0800(row(s, OPTS)["times"][1]["at_ms"]), True)
    s.expect("source-no-tracking-control", lambda: tracking_control_in_source(s), [])
    picked = body_read(lambda: row(s, OPTS)["times"][1]["at_ms"])               # the second time, read from the sheet before the pick (a dry run reads a stand-in here)
    n1 = body_read(lambda: count(s), 0)
    s.click(C + ".send.time.1")
    s.expect("scheduled-entry", lambda: (count(s) - n1, state_of(s, n1)), (1, "scheduled"))
    s.expect("second-time-kept", lambda: last_sent(s)["at_ms"], picked)
    s.expect("scheduled-capsule", lambda: settle(s, lambda: undo_text(s).startswith("Scheduled"), True), True)
    s.expect("composer-closes-after-schedule", lambda: settle(s, lambda: row(s, HEAD)["is_open"], False), False)
    open_new(s)                                                # the first time, on a message of its own
    fill(s)
    s.click(OPTS)
    first = body_read(lambda: row(s, OPTS)["times"][0]["at_ms"])
    n2 = body_read(lambda: count(s), 0)
    s.click(C + ".send.time.0")
    s.expect("first-time-picked", lambda: (state_of(s, n2), last_sent(s)["at_ms"]), ("scheduled", first))
    s.expect("first-closes", lambda: settle(s, lambda: row(s, HEAD)["is_open"], False), False)
    open_new(s)                                                # a time of the owner's choice
    fill(s)
    s.click(OPTS)
    s.click(C + ".send.pick")
    s.expect("sheet-not-closed-by-system", lambda: row(s, HEAD)["options_system_closes"], 0)     # the sheet stays: the app counts a close it did not ask for
    s.expect("pick-opens-date-line", lambda: [r["pick_open"] for r in s.ctl.rows(OPTS)], [True])   # [] reads as "the sheet is gone", not as an IndexError
    n3 = body_read(lambda: count(s), 0)
    s.click(C + ".send.pick.confirm")
    s.expect("pick-schedules", lambda: (count(s) - n3, state_of(s, n3)), (1, "scheduled"))
    s.expect("pick-closes", lambda: settle(s, lambda: row(s, HEAD)["is_open"], False), False)

    # ---- IP-newmessage-4: each permission asked only at its own door, explained first
    s = j.step("newmessage-4", "Permissions: asked only at the door, explained in the app first")
    open_new(s)
    s.click(cd_door(s, "attach"))
    s.expect("open-asks-nothing", lambda: (row(s, PERM)["camera_asked"], row(s, PERM)["library_opened"]), (False, False))
    s.click(C + ".add.library")
    s.expect("library-opens-at-once", lambda: (len(s.ctl.rows(ADD)), row(s, PERM)["card"], row(s, PERM)["library_opened"], row(s, PERM)["camera_asked"], row(s, PERM)["granted"]),
             (0, False, True, False, "library"))
    s.click(cd_door(s, "attach"))
    s.click(C + ".add.scan")
    s.click(C + ".permission.later")
    s.expect("later-asks-nothing", lambda: (len(s.ctl.rows(ADD)), row(s, PERM)["camera_asked"]), (0, False))
    s.click(cd_door(s, "attach"))
    s.click(C + ".add.scan")
    s.expect("scan-card", lambda: (row(s, PERM)["door"], row(s, PERM)["card"], row(s, PERM)["camera_asked"]), ("scan", True, False))
    s.click(C + ".permission.later")
    add0 = body_read(lambda: appears_of(s, "add"), 0)
    s.click(CAM)
    s.expect("camera-key-card", lambda: (row(s, PERM)["door"], row(s, PERM)["card"], row(s, PERM)["camera_asked"]), ("camera", True, False))
    s.expect("camera-card-drawn", lambda: camera_card_drawn(s), "add")
    s.expect("camera-door-served", lambda: row(s, HEAD).get("add_door"), "camera")
    s.expect("camera-card-asked-once", lambda: card_asked_once(s), True)
    s.expect("camera-card-shows-once", lambda: card_shows_once(s, add0), 1)
    s.click(C + ".permission.allow")
    s.expect("camera-asked-on-allow", lambda: (row(s, PERM)["camera_asked"], row(s, PERM)["granted"]), (True, "camera"))
    s.click(cd_door(s, "cancel"))
    open_new(s)                                                # a fresh message: nothing asked yet
    s.click(cd_door(s, "attach"))
    s.click(C + ".add.files")
    s.expect("files-asks-nothing", lambda: (row(s, PERM)["camera_asked"], row(s, PERM)["library_opened"], row(s, PERM)["granted"]), (False, False, "files"))
    leave(s)

    # ---- IP-newmessage-7: a file handed in by the share part ends as a tile on New message (drawing 71)
    s = j.step("newmessage-7", "Share: the hand-off's end, New message with the file as a tile")
    s.raw("fixture", "reset")
    s.click(C + ".test-share-file")
    s.expect("shared-file-is-a-tile", lambda: settle(s, lambda: [(r["name"], r["bytes"]) for r in s.ctl.rows(C + ".attachments")], [("IMG_2041.jpg", 2400000)]), [("IMG_2041.jpg", 2400000)])
    s.expect("shared-file-opens-new-message", lambda: (row(s, HEAD)["is_open"], row(s, HEAD)["kind"]), (True, "new"))
    leave(s)
    s.raw("fixture", "reset")                                  # Cancel keeps the draft and its file: a forward asked over it is refused (the Mac's rule), so the next steps start clean

    # ---- IP-newmessage-6: "Write a draft" opens frame 35's state on the Mac composer's writer
    s = j.step("newmessage-6", "Write a draft: the instruction, the AI draft, Write again, Discard draft")
    open_new(s)
    s.click(C + ".test-fixture-writer")
    s.click(AIW)
    s.expect("ai-write-asks-instruction", lambda: (row(s, AI)["asking"], row(s, AI)["shown"]), (True, False))
    s.type("Say yes to the quote")
    s.click(C + ".ai.instruction.write")
    s.expect("ai-draft-lands", lambda: settle(s, lambda: (row(s, AI)["shown"], row(s, AI)["change_shown"], row(s, AI)["body"].startswith("Hi Karen")), (True, True, True)), (True, True, True))
    n6 = body_read(lambda: row(s, AI)["writes"], 0)
    s.expect("change-field-under-the-draft-and-signature-in-the-flow", lambda: flow_boxes(s), True)
    s.click(AIW)
    s.expect("write-again-writes-again", lambda: settle(s, lambda: row(s, AI)["writes"] - n6, 1), 1)
    s.click(C + ".ai.discard")
    s.expect("discard-returns-to-the-plain-line", lambda: (row(s, AI)["shown"], row(s, AI)["body"]), (False, ""))
    leave(s)
    s.raw("fixture", "reset")

    # ---- round 3: the open mail's Forward door (ComposerPhoneFeature.forward)
    s = j.step("newmessage-5", "Forward: the open mail's More menu opens the composer on a forward draft")
    n5 = body_read(lambda: count(s), 0)
    s.arrive(("click", FWD_ACT), C)
    s.expect("opens-as-forward", lambda: (row(s, HEAD)["is_open"], row(s, HEAD)["kind"]), (True, "forward"))
    s.expect("subject-prefix", lambda: row(s, HEAD)["subject"], FWD["subject"] if FWD["subject"].lower().startswith("fwd:") else "Fwd: " + FWD["subject"])
    s.expect("text-there", lambda: flow(FWD["preview"])[:25] in flow(row(s, BODY)["text"]), True)
    s.expect("tile-size-is-words", lambda: tile_sizes_ok(s), True)
    s.expect("to-empty-cursor-in-to", lambda: (row(s, HEAD)["to"], settle(s, lambda: row(s, HEAD)["cursor"], "to")), ([], "to"))
    s.type("Li")
    s.click("%s.%d" % (COMPL, completion_of(s, LINEA_NAME)))
    s.click(cd_door(s, "send"))
    s.expect("send-writes-one-entry", lambda: (count(s) - n5, state_of(s, n5)), (1, "undoable"))
    s.click(C + ".undo.button")
    leave(s)
    # a second forward over this draft is refused by the Mac's rule (a draft with work is never replaced); the phone shows the draft and the core's line, on ITS surface
    s.click(FWD2_ACT)
    s.expect("refused-forward-stays-phone", lambda: s.ctl.uistate().get("surface"), C)
    s.expect("refused-forward-says-finish-first", lambda: row(s, HEAD)["line"], FINISH_FIRST)
    leave(s)
    # the test-only hold keeps "Scheduled for ..." on screen past its beat (the picture tool cannot catch a beat of 0.8 s)
    open_new(s)
    fill(s)
    s.click(C + ".test-hold-done")
    s.click(OPTS)
    s.click(C + ".send.time.0")
    s.expect("hold-keeps-the-capsule", lambda: held_capsule(s), (True, True))
    # the test hold also keeps the send window open: "Sending" with Undo stays past the window (the picture tool is slower than ten seconds)
    s.raw("fixture", "reset")
    open_new(s)
    fill(s)
    s.click(C + ".test-hold-done")
    s.click(cd_door(s, "send"))
    s.raw("clock", "advance", WINDOW + 1)
    if not getattr(s.j.ctl, "instant", False):
        time.sleep(1.5)
    s.expect("hold-keeps-the-undo-bar", lambda: (row(s, HEAD)["is_open"], undo_text(s)), (True, "Sending"))
    # the clock is past the window, so the entry has gone: Undo is refused and the held composer stays counting (that is the hold, not a fault). The reset ends it.
    s.raw("fixture", "reset")
    s.expect("reset-ends-the-hold", lambda: settle(s, lambda: row(s, HEAD)["is_open"], False), False)
    # a tap on the file mark INSIDE the wait before the sheets may show (700 ms after the screen appears) is kept: the sheet is there when the wait ends
    open_new(s)
    s.click(cd_door(s, "attach"))
    if not getattr(s.j.ctl, "instant", False):
        time.sleep(1.2)
    s.expect("tap-inside-the-wait-is-kept", lambda: (row(s, HEAD)["add_open"], len(s.ctl.rows(ADD))), (True, 1))
    leave(s)
    # `fixture reset` after a typed To: the next New message holds no input, no suggestion and no open sheet (the picture tool resets before every state)
    open_new(s)
    s.click(C + ".to")
    s.type("Li")
    s.click(cd_door(s, "attach"))                                               # a sheet open as well
    s.raw("fixture", "reset")
    open_new(s)                                                # the very next command, no wait: the hook must already have run
    s.expect("reset-clears-to-input", lambda: (row(s, HEAD).get("is_open"), row(s, HEAD).get("to"), row(s, HEAD).get("to_input"), len(s.ctl.rows(COMPL)), row(s, HEAD).get("from_open"),
                                               row(s, HEAD).get("add_open"), row(s, HEAD).get("options_open")), (True, [], "", 0, False, False, False))
    s.expect("reset-lands-on-time", lambda: row(s, HEAD).get("is_open"), True)       # the New mail sent at once after the reset opened a composer the reset did not then close
    leave(s)
    drive_duo(j)


# ---------------------------------------------------------------- newmessage-8: the new message's keys on the iPhone Duo (unit D4)
# The owner's accepted Duo rule 1 (docs/DESIGN.md:182, 18 Nov): "Closed screen: every button stands in the side column, under the camera. Order from the
# top: the way out (Mailboxes, Back, Cancel), the act of the screen (Done, Send, Undo), the screen's tools". The drawing iphone-duo-newmessage-r1 (N1 to N4):
# the new message takes the reply's keys in the reply's places. Judged where the frame draws the column (the closed and the opened Duo); elsewhere the page
# draws its own Cancel and tool line, as on the phone, and each such case is one `NOT IN THIS ARRANGEMENT <case>: <words>` line, outside the totals
# (the open-mail check's rule R5, checks/threadphone-check.py `not_here`).
WAYOUT, ACT = C + ".key.way-out", C + ".key.act"
TOOLS = [C + ".key.tools.%d" % i for i in range(3)]        # Write a draft, Attach a file, Dictate: the reply's order
TOOLS_CAP = "composer-tools"                              # the opened Duo's column holds the three tools under ONE cap
PAGE_DOORS = [AIW, ATT, CAM, DICT, SEND, C + ".cancel"]   # the page's own doors (rule K3); Cancel last: a copy that still serves it closes the page
NOT_HERE = "NOT IN THIS ARRANGEMENT"
PAGE_REASON = "the frame draws no column here, so the page draws its own Cancel and tool line (the owner's Duo rule 1 binds the Duo's column; the plain phone does not change)"
DUO_CASES = {"newmessage-8/" + c for c in ("keys-way-out-then-act", "tools-stand-in-their-slot", "way-out-key-closes", "act-key-sends", "write-key-answers",
                                           "attach-key-answers", "dictate-key-answers", "page-doors-not-registered")}
DUO_CASES |= {"newmessage-9/" + c for c in ("act-key-reads-undo-with-a-ring", "no-page-capsule", "undo-key-brings-the-draft-back", "wave-starts-under-the-column-key",
                                            "done-key-after-the-window", "done-key-closes-the-page", "undo-ignored-inside-the-guard")}      # round 2, rulings K8 to K11
DUO_CASES |= {"newmessage-9/sending-line-above-the-foot"}      # unit D4b, ruling F1: the window's words are seen
GUARD_WAIT_S = 0.5      # past the reply's Duo Undo guard (DuoColumnMetrics.undoGuardMs, 300 ms at Sources/Features/DuoColumn/DuoColumnMetrics.swift:7), on the app only
DUO_SOURCE_CASES = {"newmessage-8/duo-rule-in-source", "newmessage-8/send-later-on-the-act-key", "newmessage-9/after-send-rule-in-source"}
DUO_STANDINS = ("closed", "opened-keyboard-up", "opened-keyboard-down")
# The Swift each source case pins (comments cut, white space as one space). Rule K1: the reply's own conditions, read as they are; K3: the page's doors only where drawn;
# K4: the reply's pane capsule with the reply's bottom rule; K5: no camera key; K6: Send later is the act key's long press, a frame key takes it only when it has one.
DUO_TOKENS = {
    "k1-registered-once": "PhoneFrameKeys.add(surface: ComposerPhoneIds.surface) { ComposerPhoneKeys.set() }",
    "k1-the-reply-condition": "static var inColumn: Bool { ReplyPhoneKeys.columnDrawn }",
    "k1-nil-off-the-column": "guard inColumn else { return nil }",
    "k2-slots-as-the-reply": "let column: PhoneKeySlot = ReplyPhoneKeys.closedDuo ? .footTool : .tools",
    "k2-pane-slot": "let tool: PhoneKeySlot = ReplyPhoneKeys.paneTools ? .paneTool : column",
    "k2-no-tool-while-listening": "let tools: [PhoneKey] = dictating ? [] : [",
    "k3-doors-listed": "static let pageDoors = [ComposerPhoneIds.cancel, ComposerPhoneIds.send, ComposerPhoneIds.attach, ComposerPhoneIds.camera, ComposerPhoneIds.dictate, ComposerPhoneIds.aiWrite]",
    "k3-doors-only-where-drawn": "if ComposerPhoneKeys.inColumn { for id in ComposerPhoneKeys.pageDoors { t[id] = nil } }",
    "k3-no-cancel-in-the-head": "if inColumn { ComposerPhonePaneHead(",
    "k3-no-bar-on-a-duo": "} else if !state.isSent && !state.isScheduled && !suggesting { ComposerPhoneBar(",
    "k4-the-reply-capsule": "ReplyPhonePaneTools(tools: tools) .padding(.trailing, PhoneMetrics.gutter).padding(.bottom, WhooshSpacing.s8)",
}
# Round 2 (lead-r2/red.md): K8 after Send the act key is Undo with the ring, then Done; K9 no capsule of the page's own on a Duo; K10 the wave's id is the column key's.
AFTER_SEND_TOKENS = {
    "k8-undo-key": 'undoKey = PhoneKey(id: id(.act, nil), slot: .act, symbol: "arrow.uturn.backward", word: "Undo", prominent: true, ring: ring, action: undo)',
    "k8-undo-is-the-capsules": "let undo: @MainActor () -> Void = { PhoneCapsule.undoAct(ComposerPhoneUndoSource.shared)() }",
    "k8-done-key": 'symbol: "checkmark", word: "Done", prominent: true, action: done)',
    "k9-no-page-capsule": "if !inColumn, cm.isCounting || state.isSent || state.isScheduled {",
    "k10-the-key-is-a-send-id": "static let sendIds: Set<String> = [ReplyPhoneIds.send, ComposerPhoneIds.send, ComposerPhoneKeys.sendKey]",
    "k10-its-test": "case ComposerPhoneKeys.sendKey: return ComposerModel.shared.canSend && !ComposerModel.shared.isCounting && !PhoneSpeech.shared.isDictating && !ComposerPhoneState.shared.isSent && !ComposerPhoneState.shared.isScheduled",
    "k10-the-send-presses-the-drawn-key": "if ComposerPhoneKeys.inColumn { PhoneFrameState.shared.pressed(ComposerPhoneKeys.sendKey) } else {",
}
LONG_TOKENS = {
    "act-key-sets-it": 'if dictating { hold = nil } else { hold = (word: "Send later", action: { _ = s.options.show() }) }',
    "one-optional-field": "var longPress: (word: String, action: @MainActor () -> Void)?",
    "only-a-key-that-has-it": "} else if key.menu.isEmpty, let hold = key.longPress {",
    "the-gesture": ".simultaneousGesture(LongPressGesture()",
    "read-out-by-its-word": ".accessibilityAction(named: Text(Words.text(hold.word)))",
}


def flat(text):
    return re.sub(r"\s+", " ", text)


def frame_source(s, names=("PhoneKeySlots.swift", "PhoneFrameBars.swift")):
    """The two frame files rule K6 may touch, comments cut (the stand-in's broken copy strips its tokens through `source_strip`)."""
    text = ""
    for n in names:
        for line in open(os.path.join(ROOT, "Sources", "Features", "PhoneFrame", n), encoding="utf-8").read().splitlines():
            text += re.sub(r"//.*$", "", line) + "\n"
    for strip in getattr(s.j.ctl, "source_strip", ()):
        text = text.replace(strip, "")
    return text


def duo_rule_in_source(s):
    """Rules K1 to K5 read in the composer's Swift: the key set registered once, nil unless the reply's own column condition holds; the slots by the reply's
    conditions; no tool while listening; the page's doors dropped where the frame draws the keys; no Cancel in the Duo's head and no bar; the reply's pane
    capsule; no camera key (K5). Returns the points that are missing."""
    t = flat(source_text(s))
    bad = [k for k, tok in DUO_TOKENS.items() if flat(tok) not in t]
    keys = os.path.join(ROOT, "Sources", "Features", "ComposerPhone", "ComposerPhoneKeys.swift")
    if os.path.exists(keys) and 'symbol: "camera"' in open(keys, encoding="utf-8").read():
        bad.append("k5-a-camera-key")
    return bad


def send_later_on_the_act_key(s):
    """Rule K6: Send later stays a long press on Send. The new message's act key carries the act that opens the Send later card today
    (`ComposerPhoneSend.show`); `PhoneKey` holds ONE optional long-press field, and the frame's key button attaches the gesture only to a key that has it,
    read out by its word. Returns the points that are missing."""
    t = flat(source_text(s)) + flat(frame_source(s))
    return [k for k, tok in LONG_TOKENS.items() if flat(tok) not in t]


def after_send_rule_in_source(s):
    """Rulings K8 to K10 read in the Swift: the act key is Undo with the ring while the window counts, its act the capsule's own undo; Done after it; the page
    draws its capsule only off the Duo's column; the column's Send is a send id of the frame's clock with its test, and the send presses the drawn key. Returns
    the points missing."""
    t = flat(source_text(s)) + flat(frame_source(s, ("PhoneActClock.swift",)))
    return [k for k, tok in AFTER_SEND_TOKENS.items() if flat(tok) not in t]


GUARD_TOKENS = {      # K11: the reply's own rule and value (DuoUndoKey.guarded, DuoColumnMetrics.undoGuardMs), on the Duo only
    "the-reply-guard": "if case .counting(_, let c) = ComposerModel.shared.phase { return DuoUndoKey.guarded(c, at: now) }",
    "duo-only": "guard inColumn else { return false }",
    "the-undo-asks-it": "func undoLastAct() { if ComposerPhoneKeys.undoGuarded() { return }; _ = state.undoSend(m) }",
}


# Unit D4b (lead-r1/unit.md, sessions s138 and s139: the line measured at y 610 to 644 on the closed Duo, 601 to 635 on the opened, under the frame's foot,
# and no word seen in the pictures). Ruling F1: the line stands whole inside the page, above anything the frame draws at the foot. The stand-in reads these
# points in ComposerPhoneDuoFoot.swift to know whether the line is lifted (today's Swift: laid on the safe edge, under the foot's ground).
FOOT_LINE_TOKENS = {
    "reads-the-frames-foot": "let tops = [f.footTop, f.ground].filter { $0.height > 0 && $0.minY < bottom }.map(\\.minY)",
    "stands-above-it": ".padding(.bottom, lift)",
}
FOOT_TOL = 0.5      # points: a box edge read as a float may differ by a rounding from the edge it meets


def foot_line(s):
    """Ruling F1 (unit D4b): the page's line ("Sending", then "Sent" or "Scheduled for ...") stands whole inside the page's box and above what the frame
    draws at the foot. The line's box: `measure iphone-composer.undo`. From the frame's row: `stack_x`, `stack_y`, `stack_w`, `stack_h` (the page's box: the
    one stack's), `foot_top_y` (the drawn foot's top, PhoneFrameState.footTop; 0: none) and `ground_y` with `ground_h` (the foot's opaque ground; height 0:
    none). True, or what was read."""
    try:
        b = s.ctl.measure(UNDO).get("frame") or {}
    except Unreadable as e:
        return "no box for the line: %s" % e
    f = (s.ctl.rows(FRAME) or [{}])[0]
    x, y, w, h = (float(b.get(k) or 0) for k in ("x", "y", "w", "h"))
    sx, sy, sw, sh = (float(f.get(k) or 0) for k in ("stack_x", "stack_y", "stack_w", "stack_h"))
    tops = [float(f["foot_top_y"])] if (f.get("foot_top_y") or 0) > 0 else []
    tops += [float(f["ground_y"])] if (f.get("ground_h") or 0) > 0 else []
    if w <= 0 or h <= 0 or sw <= 0 or sh <= 0:
        return "no size: line %r, page (stack) %r" % (b, [sx, sy, sw, sh])
    inside = x >= sx - FOOT_TOL and x + w <= sx + sw + FOOT_TOL and y >= sy - FOOT_TOL and y + h <= sy + sh + FOOT_TOL
    above = not tops or y + h <= min(tops) + FOOT_TOL
    if inside and above:
        return True
    return "line x %.2f y %.2f w %.2f h %.2f (bottom %.2f); page (stack) x %.2f y %.2f w %.2f h %.2f; foot_top_y %r, ground_y %r, ground_h %r: %s" % (
        x, y, w, h, y + h, sx, sy, sw, sh, f.get("foot_top_y"), f.get("ground_y"), f.get("ground_h"),
        "outside the page" if not inside else "under the frame's foot (its top %.2f)" % min(tops))


def guard_in_source(s):
    """Rule K11 read in the Swift: the Undo's press asks the reply's Duo guard first, on the Duo only. Returns the points missing."""
    t = flat(source_text(s))
    return [k for k, tok in GUARD_TOKENS.items() if flat(tok) not in t]


def act_word(s):
    """The word the column's act key reads now (the frame's row: `keys` and `words` in one order), "" when no act key is drawn."""
    f = row(s, FRAME)
    keys, words = f.get("keys") or [], f.get("words") or []
    return words[keys.index(ACT)] if ACT in keys and len(words) == len(keys) else ""


def undo_key(s):
    """K8 and K9 in one read: (the act key's word, its ring has some share left, who draws the window: "key" or "page")."""
    u = (s.ctl.rows(UNDO) or [{}])[0]
    return act_word(s), (u.get("key_ring") or 0) > 0, u.get("capsule")


def duo_place(frame_row):
    """Where the keys are drawn: "closed" (the closed Duo's column), "opened" (the opened Duo's column), the arrangement word where the frame draws no column
    (the page's own controls), or None when the frame's row is not served."""
    if not isinstance(frame_row, dict) or "arrangement" not in frame_row:
        return None
    if frame_row.get("edge") and frame_row.get("column_place") == "own":
        return {"stack": "closed", "two-panes": "opened"}.get(frame_row["arrangement"], frame_row["arrangement"])
    return frame_row["arrangement"] or "phone"


def duo_unserved(place):
    raise Unreadable("not judged: the frame's row serves no arrangement, so whether the Duo's column is drawn here is unknown (%r)" % (place,))


def duo_case(s, name, place, thunk, expected):
    """Judged on the closed and the opened Duo; elsewhere one NOT IN THIS ARRANGEMENT line (outside the totals); the arrangement unread: NOT JUDGED (counted)."""
    if place in ("closed", "opened"):
        s.expect(name, thunk, expected)
    elif isinstance(place, str) and place:
        s.j.notes.append("%s %s/%s: %s; arrangement %r" % (NOT_HERE, s.id, name, PAGE_REASON, place))
    else:
        s.expect(name, lambda: duo_unserved(place), expected)


def measured(s, ax):
    try:
        f = s.ctl.measure(ax).get("frame") or {}
    except Unreadable:
        return False
    return f.get("w", 0) > 0 and f.get("h", 0) > 0


def tools_stand(s, place):
    """Rule K2's slot: the closed Duo's foot row (`foot_tools`); the opened Duo's column under one cap with the keyboard down; with it up, out of the column and
    drawn by the page (each tool measured). True when the three stand where the arrangement puts them, else what was read."""
    f = row(s, FRAME)
    keys, slots, caps = f.get("keys") or [], f.get("slots") or [], f.get("caps") or []
    in_column = [(slots[keys.index(t)], caps[keys.index(t)]) if t in keys else None for t in TOOLS]
    if place == "closed":
        want = "foot row"
    else:
        want = "pane capsule" if (f.get("keyboard_h") or 0) > 0 else "column cap"
    if f.get("foot_tools") == TOOLS and in_column == [None] * 3:
        got = "foot row"
    elif in_column == [("tools", TOOLS_CAP)] * 3 and not f.get("foot_tools"):
        got = "column cap"
    elif in_column == [None] * 3 and not f.get("foot_tools") and all(measured(s, t) for t in TOOLS):
        got = "pane capsule"
    else:
        got = "nowhere: keys=%r slots=%r caps=%r foot_tools=%r" % (keys, slots, caps, f.get("foot_tools"))
    return True if got == want else "want %s, got %s (keyboard_h=%r)" % (want, got, f.get("keyboard_h"))


def doors_answered(s):
    """Rule K3: each id has one drawn control. Where the frame draws the keys, the page's own doors (Write a draft, the file mark, the camera, the microphone,
    Send, Cancel) are not registered: each click is refused with "nothing to click". Returns the doors that answered ([] when none)."""
    out = []
    for ax in PAGE_DOORS:
        try:
            s.ctl.click(ax)
            out.append(ax)
        except Unreadable as e:
            if "nothing to click" not in str(e):
                raise
    return out


def drive_duo(j):
    s = j.step("newmessage-8", "The Duo's keys: Cancel and Send in the column, the three tools in the reply's places")
    s.raw("fixture", "reset")
    open_new(s)
    seen = {}
    s._act(lambda: seen.update(frame=(s.ctl.rows(FRAME) or [{}])[0]))
    place = duo_place(seen.get("frame"))
    s.expect("duo-rule-in-source", lambda: duo_rule_in_source(s), [])
    s.expect("send-later-on-the-act-key", lambda: send_later_on_the_act_key(s), [])
    if place not in ("closed", "opened"):
        # the page draws its own controls here (or the arrangement is unread): each Duo case is one NOT IN THIS ARRANGEMENT line (or NOT JUDGED), no press
        for name in sorted(c.split("/", 1)[1] for c in DUO_CASES if c.startswith(s.id + "/")):
            duo_case(s, name, place, lambda: None, None)
        s.raw("fixture", "reset")
        drive_after_send(j, place)
        return
    duo_case(s, "keys-way-out-then-act", place, lambda: (row(s, FRAME)["mode"], row(s, FRAME)["keys"][:2]), ("column", [WAYOUT, ACT]))
    duo_case(s, "tools-stand-in-their-slot", place, lambda: tools_stand(s, place), True)
    s.click(WAYOUT)
    duo_case(s, "way-out-key-closes", place, lambda: left(s), False)
    open_new(s)
    fill(s)
    n = body_read(lambda: count(s), 0)
    s.click(ACT)
    duo_case(s, "act-key-sends", place, lambda: (count(s) - n, state_of(s, n)), (1, "undoable"))
    s.click(C + ".undo.button")
    s.click(TOOLS[1])
    duo_case(s, "attach-key-answers", place, lambda: row(s, HEAD)["add_open"], True)
    s.click(C + ".card.scrim")
    s.click(TOOLS[0])
    duo_case(s, "write-key-answers", place, lambda: row(s, AI)["asking"], True)
    s.click(TOOLS[2])
    duo_case(s, "dictate-key-answers", place, lambda: row(s, DICT)["state"] in ("downloading", "listening"), True)
    s.raw("fixture", "reset")
    open_new(s)
    duo_case(s, "page-doors-not-registered", place, lambda: doors_answered(s), [])
    s.raw("fixture", "reset")
    drive_after_send(j, place)


def drive_after_send(j, place):
    """Round 2 (lead-r2/red.md, sessions s125 and s126: after Send on a Duo the page's capsule stood behind the tools' row or under the page's edge, its Undo
    out of reach). The owner's accepted Duo rule 4: "After Send, the Send key is Undo for UNDO_SEND_DEFAULT_S, with a ring that empties. Then it is Done." """
    s = j.step("newmessage-9", "After Send on a Duo: the column's Send is Undo with its ring, then Done; the page draws no capsule")
    s.expect("after-send-rule-in-source", lambda: after_send_rule_in_source(s), [])
    if place not in ("closed", "opened"):
        for name in sorted(c.split("/", 1)[1] for c in DUO_CASES if c.startswith(s.id + "/")):
            duo_case(s, name, place, lambda: None, None)
        return
    open_new(s)
    fill(s)
    n = body_read(lambda: count(s), 0)
    s.click(ACT)
    duo_case(s, "wave-starts-under-the-column-key", place, lambda: (row(s, FRAME).get("pressed_id"), bool(row(s, FRAME).get("kept_send_key"))), (ACT, True))
    duo_case(s, "act-key-reads-undo-with-a-ring", place, lambda: undo_key(s)[:2], ("Undo", True))
    duo_case(s, "no-page-capsule", place, lambda: undo_key(s)[2], "key")
    line = {}                                                # F1: the line read while the window counts, and again once "Scheduled for ..." stands
    s._act(lambda: line.update(sending=foot_line(s)))
    s.click(ACT)
    duo_case(s, "undo-key-brings-the-draft-back", place, lambda: (row(s, HEAD)["phase"], state_of(s, n)), ("editing", "cancelled"))
    # K11 (round 2b): a press on Undo right after Send (inside the guard) changes nothing; after the guard, Undo brings the draft back
    inside = {}
    s.click(ACT)
    s.click(ACT)                                             # the double tap: the second press lands inside the guard
    s._act(lambda: inside.update(phase=row(s, HEAD).get("phase")))
    if not getattr(s.j.ctl, "instant", False):
        time.sleep(GUARD_WAIT_S)
    s.click(ACT)
    duo_case(s, "undo-ignored-inside-the-guard", place, lambda: (inside.get("phase"), row(s, HEAD)["phase"], guard_in_source(s)), ("sending", "editing", []))
    s.click(C + ".test-hold-done")                           # the test hold keeps "Scheduled for ..." past its beat, so the Done key can be read and pressed
    s.click(OPTS)
    s.click(C + ".send.time.0")
    duo_case(s, "done-key-after-the-window", place, lambda: act_word(s), "Done")
    s._act(lambda: line.update(done=foot_line(s)))
    duo_case(s, "sending-line-above-the-foot", place, lambda: (line.get("sending"), line.get("done")), (True, True))
    s.click(ACT)
    duo_case(s, "done-key-closes-the-page", place, lambda: left(s), False)
    s.raw("fixture", "reset")


def drive(j):
    drive_composer(j)
    drive_new(j)


# MUTANTS: per check, the mutation of the app that must turn it red.
# J7.4/arrives-by-control | New mail on the bar opens nothing
# J7.4/dictate-control-present | the microphone control is missing
# J7.4/from-list-has-every-account | the From list leaves an account out
# J7.4/from-change | picking an account in the list does not change From
# J7.4/from-list-closes-on-pick | the list stays open after a pick
# J7.4/signature-follows-from | the signature stays the old account's after From changes
# J7.4/signature-drawn-follows-from | the signature drawn under the text stays the old account's after From changes
# J7.4/cc-bcc-toggle | the Cc and Bcc control shows nothing
# J7.4/attach-opens-picker | the paperclip does nothing
# J7.4/field-takes-typing | typed text does not reach the field that has the cursor
# J7.4/no-model-starts-download | with no speech model the tap does nothing
# J7.4/download-shows-progress | the download shows no percentage between 0 and 100
# J7.4/model-ready-after-download | the download never ends
# J7.4/listening-after-download | after the download the microphone does not listen
# J7.4/dictate-state-text | the microphone never says the words arrived
# J7.4/dictated-words | dictation inserts nothing or other words
# J7.4/undo-send-bar | no undo bar after Send
# J7.4/undo-bar-says-sending | the bar has no Sending word or offers no Undo
# J7.4/undo-window-seconds | the undo window is not the default
# J7.4/outbox-undoable | Send writes no outbox entry in its undo window
# J7.4/cancel-stops-the-send | Undo leaves the entry to be sent
# J7.4/undo-returns-to-the-draft | Undo loses the text or leaves the composer sending
# J7.4/second-send-leaves-after-window | the reply never leaves the outbox
# J7.4/undo-count-end-expires | the bar's count ends and the composer never takes the send as gone (no expire call): it stays "sending" or returns to "editing"
# J7.4/sent-label | the bar never says Sent
# J7.4/composer-closes-after-sent | the composer stays open after Sent
# J7.4/cancel-closes-the-composer | Cancel does nothing


# MUTANTS of the newmessage steps (IP-newmessage-1 to 4): each line is the app's broken copy that must turn that case red.
# newmessage-1/arrives-by-control | New mail on the bar opens nothing
# newmessage-1/kind-new | New mail opens a reply
# newmessage-1/cursor-in-to | the cursor lands in the body, not in To
# newmessage-1/no-foot-bar | the frame's foot bar is left on screen 40 (a key set registered for it, or the sheet's own bar)
# newmessage-1/empty-send-refused | Send with nothing written writes an outbox entry or says nothing
# newmessage-1/two-letters-list-people | two letters list nobody
# newmessage-1/list-names-linea-supply | "Li" lists another person than Linea Supply
# newmessage-1/tap-person-makes-chip | tapping a person adds no recipient
# newmessage-1/chip-remove | the x on a chip removes nothing
# newmessage-1/cc-bcc-toggle | the Cc Bcc word shows no Cc or Bcc row
# newmessage-1/from-opens | the From row opens no list
# newmessage-1/subject-takes-typing | typed text does not reach Subject
# newmessage-1/body-takes-typing | typed text does not reach the body
# newmessage-1/draft-kept | "Draft kept" never shows once the draft is saved
# newmessage-1/file-mark-opens-add-sheet | the file mark opens no Add sheet
# newmessage-1/add-sheet-four-doors | the Add sheet lacks a door (photo library, camera, scan or Files)
# newmessage-1/file-mark-closes-add-sheet | the file mark does not close the Add sheet again
# newmessage-1/cancel-closes | Cancel leaves the composer open
# newmessage-2/draft-comes-back | New mail after a Cancel starts a blank message, the kept draft is lost
# newmessage-2/send-writes-outbox-entry | Send writes no outbox entry, or two
# newmessage-2/entry-undoable | the entry is not undoable in its window
# newmessage-2/undo-bar-says-sending | no undo bar, or no Undo on it, after Send
# newmessage-2/undo-cancels-entry | Undo leaves the entry to go out
# newmessage-2/undo-brings-draft-back | Undo loses the words or the recipient
# newmessage-2/send-now-row-sends | the Send now row of the sheet sends nothing
# newmessage-2/send-now-recorded | Send now is recorded as a later time
# newmessage-2/cancel-closes | Cancel leaves the composer open
# newmessage-3/long-press-opens-times | the long press on Send opens no sheet
# newmessage-3/two-times-listed | the sheet lists one time, not two
# newmessage-3/tomorrow-is-0800 | the first time is not tomorrow at 08:00
# newmessage-3/monday-is-0800 | the second time ("Next week") is not the coming Monday at 08:00
# newmessage-3/source-no-tracking-control | a switch or an eye for tracking comes back in the composer while the engine's Draft has no such field
# newmessage-3/scheduled-entry | picking a time writes no scheduled entry
# newmessage-3/second-time-kept | the first time is kept whatever is picked
# newmessage-3/scheduled-capsule | no "Scheduled" word after a pick
# newmessage-3/composer-closes-after-schedule | the composer stays open after a scheduled send
# newmessage-3/first-time-picked | picking the first time schedules another time
# newmessage-3/first-closes | the composer stays open after the first time is picked
# newmessage-3/pick-opens-date-line | "Pick a time…" opens no date line
# newmessage-3/pick-schedules | the button under the date line schedules nothing
# newmessage-3/pick-closes | the composer stays open after a picked time
# newmessage-3/sheet-not-closed-by-system | the system takes the send-later sheet away under the tap on Pick a date
# newmessage-4/open-asks-nothing | the camera or the library is asked when the Add sheet opens
# newmessage-4/library-opens-at-once | the library tile shows a card first, or never opens its picker
# newmessage-4/later-asks-nothing | Not now still asks the camera
# newmessage-4/scan-card | the scan door has no card, or asks at its tap
# newmessage-4/camera-key-card | the foot row's camera key opens no card
# newmessage-4/camera-asked-on-allow | Allow the camera does not ask
# newmessage-4/files-asks-nothing | the Files door asks the camera
# newmessage-4/cancel-closes | Cancel leaves the composer open

# newmessage-5/arrives-by-control | the Forward door opens nothing
# newmessage-5/opens-as-forward | the Forward door opens a new message
# newmessage-5/subject-prefix | the forward's subject has no "Fwd: " before it
# newmessage-5/text-there | the forwarded mail's text is not in the body
# newmessage-5/to-empty-cursor-in-to | To is filled, or the cursor is not in To
# newmessage-5/send-writes-one-entry | Send of the forward writes no outbox entry, or two
# newmessage-5/cancel-closes | Cancel leaves the composer open
# newmessage-6/cancel-closes | Cancel leaves the composer open after a draft
# newmessage-1/no-mac-key-on-the-phone | a phone string names a Mac key (Fn, Command, Option, Escape, Return, Shift, Control) or the Mac's body sentence is used
# newmessage-1/one-sheet-presenter | the From, Add or Send later sheet has a presenter of its own again
# newmessage-1/composer-is-a-page | the new message is registered no more as a page of the stack (the root presents it as a system sheet with a grey band above)
# newmessage-1/cancel-edge | "Cancel" stands at 24 from the page's edge (the frame's 16 and the old sheet's extra 8), not at the reply's 16
# newmessage-4/camera-door-served | the state row says "tiles" while the camera's card is open (a reader cannot tell the card from the four tiles)
# newmessage-1/add-door-in-source | the state row does not serve which door of the Add card is open
# newmessage-1/cards-are-in-view | the From, Add or Send card is a system sheet again (a .sheet(, presentationDetents or ComposerPhoneSheets in the folder)
# newmessage-1/cards-in-a-row | a card asked for right after another closed is not drawn on the read
# newmessage-1/one-time-rule | the Send later card has its own clock formatter again in place of PhoneTime.ahead
# newmessage-1/card-stands-clear | a card of the page leaves the keyboard up (it cuts the Subject line) or draws on the page's own black
# newmessage-1/test-file-is-a-picture | the test copy's shared file is zeros: no thumbnail can be made for its card
# newmessage-1/focus-waits-for-the-window | the first focus is asked only at the page's appearing (dropped while the push runs), or the hold leaves the ring moving
# newmessage-1/draft-has-no-second-sign-off | a draft with its own sign-off lands above the page's signature (signed twice)
# newmessage-1/shown-follows-the-flags | sheet_shown reads the appear counts: a read right after a scrim click still shows the closed card
# newmessage-1/send-key-reports-its-box | the Send key does not report its box to the frame (the send wave has no origin)
# newmessage-1/card-metrics-as-drawn | the card's title stands 53 under its top (drawn 35), or the tile signs are 24 and the line signs 20 (drawn 18 and 17)
# newmessage-1/draft-keys-gap | "Write again" stands 16 after "Discard draft" (drawn 14, the reply's page 14)
# newmessage-1/send-tells-the-frame-first | a send starts without telling the frame the key was pressed (the wave starts 60 points under the key)
# newmessage-1/tiles-and-ground-as-drawn | the Add tiles are 76 tall (drawn 83) or the cards stand on white in light
# newmessage-1/instruction-focus-and-body-id | the instruction field is not focused after it is built (typing goes nowhere: no draft), or the words field carries no id of ours in the walk
# newmessage-1/measured-views-are-marked | the words field, the signature or the change field is only an accessibility id: `measure` finds no frame (0 elements walked)
# newmessage-3/times-are-distinct | the Send card lists tomorrow morning and next week as the same moment (a Sunday)
# newmessage-1/times-never-twice | the card offers tomorrow morning and next week as one moment on a Sunday
# newmessage-1/sheets-go-through-the-guard | a raw `.sheet(item:` is back in the composer's folder
# newmessage-1/one-capsule-look | the sheet draws its own undo capsule again (ComposerPhoneUndo) in place of the frame's PhoneCapsule
# newmessage-1/picture-points-are-built | the chip shows the address, "Scheduled for" stands twice, a sheet is taller than its content, or the camera card is drawn before its sheet is on screen
# newmessage-7/shared-file-is-a-tile | a file handed in leaves no tile on New message
# newmessage-7/shared-file-opens-new-message | the hand-off opens no New message
# newmessage-7/cancel-closes | Cancel leaves the composer open after a hand-off
# newmessage-6/ai-write-asks-instruction | "Write a draft" opens no instruction field
# newmessage-6/ai-draft-lands | the instruction's Write lands no AI draft (no note, no change field, no text)
# newmessage-6/write-again-writes-again | "Write again" over a draft asks nothing of the writer
# newmessage-6/discard-returns-to-the-plain-line | "Discard draft" leaves the draft and its mark
# newmessage-1/frames-40-41-as-drawn | the top line, title, row, chip, tool line, send or the suggestions-alone screen departs from the drawing's style rules
# newmessage-1/test-copy-is-the-socket-variable | the guard of the test acts does not mean "the test socket variable is set"
# newmessage-1/appearing-never-opens-a-draft | the screen's appearing after Cancel opens a new draft, refused over the old one, and the composer is open again
# newmessage-4/camera-card-shows-once | the camera card appears twice (a second `appear:add` after a dismissal) or never
# newmessage-4/camera-card-asked-once | the camera card is asked for, taken back (`ask:nil`) before it appears, and asked for again inside the transition
# newmessage-1/look-attached-caption | the line "Attached <name>" is drawn above the card of the file it names
# newmessage-1/look-flow | the change field, the signature or the quote stands outside the text's flow, or the old groupRow is called
# newmessage-6/change-field-under-the-draft-and-signature-in-the-flow | the change field stands at the foot, far under the draft, or the signature is not after it
# newmessage-1/look-body-edge | the body or the signature starts 5 points in from the fields' edge, or a blank band stands above the first line (the box centres the text)
# newmessage-1/look-from-sign-is-the-macs | the From line's menu sign is not the Mac's up-and-down pair
# newmessage-1/look-title-to-from-gap | a gap of 8 stands between the title and the From line (drawn: none beyond the sheet's)
# newmessage-1/look-field-ink | the field words From, To, Subject are drawn in a faded ink, or the row is 47 high (the drawing: second ink, 46)
# newmessage-1/look-tool-line | the tool line's glyphs are heavy and 28 points, or Write a draft draws a filled system star, or the star's path is copied here
# newmessage-1/look-rows-and-chip | the chip's cross is bold and large, the sheet rows are 50 apart, or the hairlines between the sheet rows do not span the sheet
# newmessage-1/look-sheets | a sheet title, a tile word, a tile glyph, a person's name or the AI note's star departs from the drawing's type
# newmessage-1/look-share-tile | the file tile's name is 17 semibold on a plain row (drawing 71: 15 semibold on a chip-fill card)
# newmessage-1/test-act-only-on-test-copies | the hold act has no test name, or a real copy registers it
# newmessage-5/tap-inside-the-wait-is-kept | a tap on the file mark made while the composer is still arriving is lost
# newmessage-1/opaque-foot-no-fade | a fade is drawn over the text above the foot row (the owner: no faded text), or the foot row has no opaque ground
# newmessage-1/suggestion-has-its-account | a suggested person's row draws no account emblem at its end
# newmessage-3/later-today-listed | the send sheet lacks the Mac's "Later today" line
# newmessage-3/clock-is-24-hour | a time of the send-later sheet reads "8:00 AM", not "08:00"
# newmessage-5/tile-size-is-words | a file tile says "Zero KB" or a size without digits
# newmessage-1/every-sentence-is-a-catalogue-key | a Words.text sentence of the composer is not a catalogue key with 14 languages
# newmessage-1/signature-drawn | the From account's signature is not drawn under the text
# newmessage-1/sent-text-carries-the-signature-once | the text that goes out lacks the signature, or has it twice
# newmessage-1/add-sheet-drawn | the Add sheet is asked for but its content never appears on screen
# newmessage-3/send-sheet-drawn | the send-later sheet is asked for but its content never appears on screen
# newmessage-4/camera-card-drawn | the camera card is asked for but never appears on screen
# newmessage-5/hold-keeps-the-undo-bar | the test hold does not keep "Sending" with Undo on screen past the window
# newmessage-5/reset-ends-the-hold | after `fixture reset` the composer held on "Sending" is still open (the next steps then meet a counting composer)
# newmessage-5/hold-keeps-the-capsule | the test-only hold does not keep "Scheduled for ..." on screen past its beat
# newmessage-5/reset-lands-on-time | the reset hook runs a turn late: the next command after `fixture reset` meets the old state
# newmessage-5/reset-clears-to-input | after `fixture reset` the typed To, a suggestion or an open sheet comes back
# newmessage-5/refused-forward-stays-phone | a forward refused over a draft with words leaves the Mac's surface word on the phone
# newmessage-5/refused-forward-says-finish-first | a refused forward shows no "finish first" line
# newmessage-8/duo-rule-in-source | the key set is not registered or answers off the reply's column condition, the page keeps its doors, its Cancel or its bar on a Duo, the capsule is not the reply's, or a camera key comes in
# newmessage-8/send-later-on-the-act-key | the column's Send carries no long press (Send later is lost on a Duo), or the frame's key button takes no long press
# newmessage-8/keys-way-out-then-act | the column holds Send above Cancel, or no key at all
# newmessage-8/tools-stand-in-their-slot | the three tools stand in another arrangement's place (the column's cap on the closed Duo, the foot row on the opened)
# newmessage-8/way-out-key-closes | the column's Cancel leaves the page open
# newmessage-8/act-key-sends | the column's Send writes no outbox entry
# newmessage-8/attach-key-answers | the paper clip key opens no Add card
# newmessage-8/write-key-answers | the Write a draft key asks for no instruction
# newmessage-8/dictate-key-answers | the microphone key starts nothing
# newmessage-8/page-doors-not-registered | the page's own Cancel, Send or tool doors stay registered on a Duo (one id, two controls)
# newmessage-9/after-send-rule-in-source | the act key is not Undo while the window counts, the page keeps its own capsule on a Duo, or the column's Send is no send id of the frame's clock
# newmessage-9/act-key-reads-undo-with-a-ring | after Send the column's key still reads Send, or carries no ring
# newmessage-9/no-page-capsule | the page draws its own undo capsule on a Duo (behind the tools' row, under the page's edge)
# newmessage-9/undo-key-brings-the-draft-back | the Undo key's press leaves the message sending
# newmessage-9/wave-starts-under-the-column-key | the send primes the wave with the page's id, whose box no view draws on a Duo
# newmessage-9/done-key-after-the-window | after the window the column's key does not read Done
# newmessage-9/done-key-closes-the-page | the Done key leaves the page open
# newmessage-9/undo-ignored-inside-the-guard | a double tap on Send takes the send back at once (the Undo key has no guard), or Undo after the guard does nothing
# newmessage-9/sending-line-above-the-foot | the page's line ("Sending", then "Sent" or "Scheduled for ...") is laid on the page's bottom edge under the frame's foot (its opaque ground), so no word is seen


# ---------------------------------------------------------------- the newmessage stand-in: a socket that behaves as the screens' contract says
# Written from docs/IPHONE-JOURNEYS.md P3, the drawing (screens 40 to 43) and this part's contract, never from the app's reply. Its mutants are the declared ones above.
class NMModel:
    instant = True

    def __init__(self, mut=(), skip=None, arrangement="phone", today=False):
        self.mut, self.skip = set(mut), skip
        # the Duo stand-ins (rule D4): "closed", "opened-keyboard-up", "opened-keyboard-down"; `today`: the app as built before the unit (the column
        # empty, the page's own Cancel and bar, measured on the hidden opened Duo, session s106)
        self.arr, self.today, self.mic = arrangement, today, "idle"
        self.pressed = ""                                         # the id the last send primed the wave with (the frame's `pressed_id`)
        self.fresh_send = False                                   # K11: a send with no read since (the stand-in's "inside the guard": no time has passed)
        self.surface, self.open, self.kind, self.focus = "iphone-inbox", False, "new", ""
        self.to, self.to_input, self.subject, self.body, self.cc, self.from_open, self.line = [], "", "", "", False, False, ""
        self.kept = False
        self.add_open, self.door, self.cam_asked, self.lib_opened, self.granted = False, "", False, False, ""
        self.opts_open, self.pick_open = False, False
        self.source_extra = (("Toggle(" if "newmessage-3/source-no-tracking-control" in self.mut else "")
                             + ('Text(Words.text("Hold Fn to speak."))\n' if "newmessage-1/no-mac-key-on-the-phone" in self.mut else "")
                             + ("Color.clear.sheet(isPresented: b) { }\n" if "newmessage-1/one-sheet-presenter" in self.mut else ""))
        self.phase, self.entries, self.sent, self.cur, self.beat = "editing", [], [], 0, 0
        self.draft = False                                        # a draft left by Cancel: it comes back at the next open
        self.sys_closes = 0                                       # sheets the system took away under a tap
        self.add_appears = 0                                      # appearances of the Add sheet's content before the camera key (the stand-in shows none)
        self.late_reset = False
        self.scrimmed = False
        self.hold = False                                         # the test-only hold on "Scheduled for ..."
        self.shared = []
        self.writer, self.ai_asking, self.ai_shown, self.ai_writes, self.ai_before, self.instr = False, False, False, 0, "", ""
        self.fresh = False
        self.source_strip = tuple(t for lab, t in (





                                                    ("newmessage-1/picture-points-are-built", "model.contactName(address) ?? address"),
                                                    ("newmessage-1/frames-40-41-as-drawn", ".frame(height: PhoneMetrics.composerBarHeight)"),
                                                    ("newmessage-1/look-tool-line", "PhoneDrawnSign(name: PhoneSigns.spark, size: PhoneMetrics.composerAiSign)"),
                                                    ("newmessage-1/look-rows-and-chip", "frame(minHeight: PhoneMetrics.composerSheetRow)"),
                                                    ("newmessage-1/look-sheets", "phoneText(PhoneType.tileWord)"),
                                                    ("newmessage-1/look-share-tile", "phoneText(PhoneType.tileName)"),
                                                    ("newmessage-1/look-attached-caption", "cm.attachments.contains(where: { cm.line == ComposerWords.attached($0.name) })"),
                                                    ("newmessage-1/look-flow", "RichTextEditor(session: cm.session, fitsContent: true)"),
                                                    ("newmessage-1/card-stands-clear", ".fill(scheme == .dark ? PhoneGround.card : PhoneGround.grouped)"),
                                                    ("newmessage-1/test-file-is-a-picture", "Self.testPicture(bytes: 2_400_000)"),
                                                    ("newmessage-1/focus-waits-for-the-window", ".background(ComposerPhoneInWindow { inWindow() })"),
                                                    ("newmessage-1/draft-has-no-second-sign-off", "cm.writer = ComposerPhoneSignOff(base: base, signature: cm.signature)"),
                                                    ("newmessage-1/shown-follows-the-flags", 'public var sheetShown: String { wanted?.rawValue ?? "" }'),
                                                    ("newmessage-1/send-key-reports-its-box", "PhoneFrameState.shared.setKeyFrame(ComposerPhoneIds.send, $0)"),
                                                    ("newmessage-1/card-metrics-as-drawn", "static let cardTitleTop: CGFloat = 2"),
                                                    ("newmessage-1/draft-keys-gap", "HStack(spacing: PhoneMetrics.composerDraftKeysGap)"),
                                                    ("newmessage-1/send-tells-the-frame-first", "PhoneFrameState.shared.pressed(ComposerPhoneIds.send)"),
                                                    ("newmessage-1/tiles-and-ground-as-drawn", "static let composerTileSignBox: CGFloat = 26"),
                                                    ("newmessage-1/instruction-focus-and-body-id", "if asking { Task { @MainActor in focused = .instruction"),
                                                    ("newmessage-1/measured-views-are-marked", ".whooshAx(ComposerPhoneIds.signature)"),
                                                    ("newmessage-1/times-never-twice", "date <= first.date"),
                                                    ("newmessage-1/add-door-in-source", 'row["add_door"] = !s.add.open ? "" : (s.add.door?.rawValue ?? "tiles")'),
                                                    ("newmessage-1/composer-is-a-page", "PhoneRegistry.addScreen(surface: ComposerPhoneIds.surface"),
                                                    ("newmessage-1/look-body-edge", ".padding(.horizontal, -PhoneMetrics.composerTextPad)"),

                                                    ("newmessage-1/one-capsule-look", "PhoneCapsule(source: undoSource, sheet: ComposerPhoneIds.undo)"),

                                                    ("newmessage-1/look-from-sign-is-the-macs", 'Image(systemName: "chevron.up.chevron.down")'),
                                                    ("newmessage-1/look-field-ink", "Text(label).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.secondaryLabel)"),
                                                    ("newmessage-1/appearing-never-opens-a-draft", "guard m.overlay == ComposerPhoneIds.surface, !model.isOpen else { return }"),

                                                    ("newmessage-1/test-copy-is-the-socket-variable", 'environment["WHOOSH_SOCKET_DIR"]'),
                                                    ("newmessage-1/test-act-only-on-test-copies", "if ComposerPhoneState.testCopy"),
                                                    ("newmessage-1/opaque-foot-no-fade", "never-in-source")) if lab in self.mut)
        self.catalogue = {k: {"localizations": {l: {"stringUnit": {"value": "x"}} for l in LANGS14}}      # a complete catalogue of what the Swift holds now
                          for k in re.findall(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"', source_text(types.SimpleNamespace(j=types.SimpleNamespace(ctl=types.SimpleNamespace(source_extra=""))))) if "\\(" not in k}
        self.source_extra += 'Text(Words.text("A sentence no catalogue holds."))\n' if "newmessage-1/every-sentence-is-a-catalogue-key" in self.mut else ""
        self.source_extra += 'f.dateFormat = "HH:mm"\n' if "newmessage-1/one-time-rule" in self.mut else ""
        self.source_extra += "content.sheet(item: b) { _ in }\n" if "newmessage-1/cards-are-in-view" in self.mut else ""
        self.source_extra += "content.sheet(item: b) { _ in }\n" if "newmessage-1/sheets-go-through-the-guard" in self.mut else ""
        self.source_extra += "PhoneTitleLine(title: ComposerWords.title(cm.kind))\n        }\n        .padding(.bottom, WhooshSpacing.s8)\n" if "newmessage-1/look-title-to-from-gap" in self.mut else ""
        self.source_extra += "LinearGradient(colors: [], startPoint: .top, endPoint: .bottom)\n" if "newmessage-1/opaque-foot-no-fade" in self.mut else ""
        # newmessage-8's source cases: the mutant strips one point; today's app has none of them (each token cut wherever it stands)
        duo_strip = (DUO_TOKENS["k3-doors-only-where-drawn"],) if "newmessage-8/duo-rule-in-source" in self.mut else ()
        duo_strip += (LONG_TOKENS["act-key-sets-it"],) if "newmessage-8/send-later-on-the-act-key" in self.mut else ()
        duo_strip += (AFTER_SEND_TOKENS["k9-no-page-capsule"],) if "newmessage-9/after-send-rule-in-source" in self.mut else ()
        duo_strip += tuple(DUO_TOKENS.values()) + tuple(LONG_TOKENS.values()) + tuple(AFTER_SEND_TOKENS.values()) + tuple(GUARD_TOKENS.values()) if today else ()
        self.source_strip += duo_strip
        foot = os.path.join(ROOT, "Sources", "Features", "ComposerPhone", "ComposerPhoneDuoFoot.swift")
        foot_text = flat("".join(re.sub(r"//.*$", "", l) + "\n" for l in open(foot, encoding="utf-8").read().splitlines())) if os.path.exists(foot) else ""
        self.line_lifted = all(flat(tok) in foot_text for tok in FOOT_LINE_TOKENS.values())      # the Swift as it stands now (D4b)

    def duo(self):
        """The frame draws the column here (a Duo stand-in), in the app as the unit builds it (not today's)."""
        return self.arr != "phone" and not self.today

    def tool_place(self):
        """Rule K2's slot of the three tools: the closed Duo's foot row, the opened Duo's pane with the keyboard up, else the column's cap. The mutant
        puts them in another arrangement's place."""
        place = "foot" if self.arr == "closed" else ("pane" if self.arr == "opened-keyboard-up" else "cap")
        if self.has("8/tools-stand-in-their-slot"):
            place = {"foot": "cap", "pane": "cap", "cap": "foot"}[place]
        return place

    def duo_frame(self):
        """The frame's row on a Duo stand-in: the column's keys as drawn (today: none, the column empty while the page is up)."""
        base = {"ax": FRAME, "surface": self.surface, "arrangement": "stack" if self.arr == "closed" else "two-panes", "edge": "trailing",
                "column_place": "own", "keyboard_h": 336.0 if self.arr == "opened-keyboard-up" else 0.0}
        base.update(self.duo_foot())
        if self.today or not self.open:
            return dict(base, mode="none", keys=[], slots=[], caps=[], foot_tools=[], words=[], pressed_id=self.pressed, kept_send_key=[])
        keys, slots = ([ACT, WAYOUT], ["act", "way-out"]) if self.has("8/keys-way-out-then-act") else ([WAYOUT, ACT], ["way-out", "act"])
        caps, foot = ["", ""], []
        listening = self.mic == "listening" or self.after_send() != ""        # K8: no tool while the window counts or the page says Done
        if not listening and self.tool_place() == "cap":
            keys, slots, caps = keys + TOOLS, slots + ["tools"] * 3, caps + [TOOLS_CAP] * 3
        elif not listening and self.tool_place() == "foot":
            foot = list(TOOLS)
        word = {"way-out": "Cancel", "act": self.act_word(), "tools": ""}
        words = [word[sl] or ["Write a draft", "Attach a file", "Dictate"][TOOLS.index(k)] for k, sl in zip(keys, slots)]
        return dict(base, mode="column", keys=keys, slots=slots, caps=caps, foot_tools=foot, words=words, pressed_id=self.pressed,
                    kept_send_key=[900, 280, 68, 76] if self.pressed == ACT else [])

    def duo_foot(self):
        """The page's box and the frame's foot on a Duo stand-in, as the lead's sessions s138 (closed: the app box 382 x 644, the screen 678 tall) and s139
        (opened: the stack half at 485, 635 tall, the screen 669) put them: the drawn row 30 (21 opened) above the screen's bottom, 54 tall, its top 594; the
        foot's opaque ground from the bar's top, 590, to the screen's bottom."""
        closed = self.arr == "closed"
        return {"stack_x": 0.0 if closed else 485.0, "stack_y": 0.0, "stack_w": 382.0, "stack_h": 644.0 if closed else 635.0,
                "foot_top_y": 594.0, "ground_y": 590.0, "ground_h": 88.0 if closed else 79.0}

    def foot_line_box(self):
        """The line's box (`measure iphone-composer.undo`) while the window counts and after it, where the frame draws the column. The page's inset ends on the
        safe edge (the stack's bottom) or, keyboard up, 8 above the keyboard under the pane's tools capsule. Today's Swift (no FOOT_LINE_TOKENS) lays it on
        that edge: under the foot's ground with the keyboard down; lifted, its bottom stands 8 above the higher of the drawn row and the ground. The mutant
        lays it on the stack's bottom edge whatever the keyboard."""
        f = self.duo_foot()
        bottom = f["stack_y"] + f["stack_h"]
        if self.has("9/sending-line-above-the-foot"):
            pass
        elif self.arr == "opened-keyboard-up":
            bottom = 669.0 - 336.0 - 8.0 - 52.0                    # above the keyboard (its top 333) and the tools capsule
        elif self.line_lifted:
            bottom = min(f["foot_top_y"], f["ground_y"]) - 8.0
        return {"x": f["stack_x"], "y": bottom - 34.15, "w": 382.0, "h": 34.15}

    def after_send(self):
        """Rule K8's state: "undo" while the window counts, "done" once it has closed and the page still stands, else ""."""
        return "undo" if self.phase.startswith("sending") else ("done" if self.phase in ("scheduled", "sent") else "")

    def act_word(self):
        state = self.after_send()
        if state == "undo":
            return "Send" if self.has("9/act-key-reads-undo-with-a-ring") else "Undo"
        if state == "done":
            return "Undo" if self.has("9/done-key-after-the-window") else "Done"
        return "Send"

    def duo_key(self, ax):
        """A press of a key the frame draws on a Duo (refused where no such key is drawn: the phone, today's app)."""
        if not self.duo() or not self.open:
            raise Unreadable("click %s: nothing to click" % ax)
        if ax == WAYOUT:
            if not self.has("8/way-out-key-closes"):
                self.open, self.surface, self.draft = False, "iphone-inbox", bool(self.body or self.to)
        elif ax == ACT and self.after_send() == "undo" and self.fresh_send and not self.has("9/undo-ignored-inside-the-guard"):
            pass                                                     # K11: inside the guard the press is ignored
        elif ax == ACT and self.after_send() == "undo":
            if not self.has("9/undo-key-brings-the-draft-back"):
                if self.cur < len(self.entries):
                    self.entries[self.cur] = "cancelled"
                self.phase = "editing"
        elif ax == ACT and self.after_send() == "done":
            if not self.has("9/done-key-closes-the-page"):
                self.open, self.surface, self.phase = False, "iphone-inbox", "editing"
        elif ax == ACT:
            if not self.has("8/act-key-sends"):
                if self.body.strip() and self.to:
                    self.pressed = C + ".send" if self.has("9/wave-starts-under-the-column-key") else ACT
                self._send()
                self.fresh_send = self.phase.startswith("sending")
        elif ax == TOOLS[0]:
            if not self.has("8/write-key-answers"):
                self.ai_asking, self.focus = True, "instruction"
        elif ax == TOOLS[1]:
            if not self.has("8/attach-key-answers"):
                self.add_open, self.door = (not self.add_open), ""
        elif ax == TOOLS[2]:
            if not self.has("8/dictate-key-answers"):
                self.mic = "downloading"
        return {"ok": True}

    def has(self, label):
        return ("newmessage-" + label) in self.mut

    def _acted(self, verb, arg):
        return bool(self.skip and self.skip(verb, arg, self))

    # -- the times the sheet lists (the Mac's rules: tomorrow 08:00, the coming Monday 08:00)
    def times(self):
        now = datetime.datetime.now()
        tom = (now + datetime.timedelta(days=1)).replace(hour=9 if self.has("3/tomorrow-is-0800") else 8, minute=0, second=0, microsecond=0)
        days = (7 - now.weekday()) % 7 or 7
        days = 8 if days == 1 else days        # on a Sunday the next Monday is tomorrow: the stand-in's two times must differ, or a mutant that swaps them cannot be seen (21 Nov, a Sunday)
        mon = (now + datetime.timedelta(days=days + (1 if self.has("3/monday-is-0800") else 0))).replace(hour=8, minute=0, second=0, microsecond=0)
        if self.has("3/times-are-distinct"):
            mon = tom
        out = [("Tomorrow morning", tom)] if self.has("3/two-times-listed") else [("Tomorrow morning", tom), ("Next week", mon)]
        return [(t, int(d.timestamp() * 1000)) for t, d in out]

    def people(self):
        if len(self.to_input) < 2 or self.has("1/two-letters-list-people"):
            return []
        if self.has("1/list-names-linea-supply"):
            return [{"name": "Lisa Berger", "address": "lisa@berger-example.de", "account": ""}]
        return [{"name": LINEA_NAME, "address": LINEA_ADDR, "account": "" if self.has("1/suggestion-has-its-account") else LINEA["account"]}]

    def shown(self):
        """The sheet whose content is on screen: a mutant leaves one asked for and never drawn."""
        if self.from_open:
            return "from"
        if self.add_open and not (self.has("1/add-sheet-drawn") or (self.door == "camera" and self.has("4/camera-card-drawn"))):
            return "add"
        if self.opts_open and not self.has("3/send-sheet-drawn"):
            return "send"
        return ""

    # -- the socket verbs
    def send(self, verb, *args):
        if verb == "clock" and args[:1] == ("advance",) and self.phase == "sending" and not (self.hold and not self.has("5/hold-keeps-the-undo-bar")):
            self.phase = "sent"
        if verb == "fixture" and args[:1] == ("reset",) and not self._acted("fixture", "reset"):
            if self.has("5/reset-lands-on-time"):
                self.late_reset = True                              # the mutant: the hook runs a turn late, after the next command
            else:
                self._do_reset()
        return {"ok": True}

    def _do_reset(self):
        keep = self.has("5/reset-clears-to-input")
        self.to_input = self.to_input if keep else ""
        self.to, self.open, self.surface, self.draft, self.phase = [], self.has("5/reset-ends-the-hold"), "iphone-inbox", False, "editing"
        self.add_open = self.opts_open = self.pick_open = self.from_open = self.hold = False
        self.shared = []
        self.mic = "idle"

    def click(self, ax):
        out = self._click(ax)
        if self.late_reset:                                         # the late hook lands after the command that followed the reset
            self.late_reset = False
            self._do_reset()
        return out

    def key(self, chord):
        raise Unreadable("key %s: not modelled" % chord)

    def type(self, text):
        if self._acted("type", text):
            return {"ok": True}
        if self.focus == "to":
            self.to_input += text
        elif self.focus == "subject" and not self.has("1/subject-takes-typing"):
            self.subject += text
        elif self.focus == "body" and not self.has("1/body-takes-typing"):
            self.body += text
            self.kept = True
        elif self.focus == "instruction":
            self.instr += text
        return {"ok": True}

    def _open_composer(self):
        self.surface, self.open, self.kind = C, True, "reply" if self.has("1/kind-new") else "new"
        if self.draft and self.has("2/draft-comes-back"):
            self.to, self.body, self.subject, self.kept = [], "", "", False
        self.focus = "body" if self.has("1/cursor-in-to") else "to"
        self.add_open = self.opts_open = self.pick_open = False
        self.fresh = True
        self.shared = []
        self.door, self.cam_asked, self.lib_opened, self.granted = "", False, False, ""

    def _click(self, ax):
        if self._acted("click", ax):
            return {"ok": True}
        fresh, self.fresh = self.fresh, False                      # the first act after the screen arrives falls inside the wait before the sheets may show
        if ax in [WAYOUT, ACT] + TOOLS:
            return self.duo_key(ax)
        if self.duo() and ax in PAGE_DOORS and not self.has("8/page-doors-not-registered"):
            raise Unreadable("click %s: nothing to click" % ax)      # rule K3: the page draws none of its doors where the frame draws the keys
        if ax == DOOR:
            if not self.has("1/arrives-by-control"):
                self._open_composer()
        elif ax == FWD_ACT:
            if not self.has("5/arrives-by-control"):
                self._open_composer()
                self.kind = "new" if self.has("5/opens-as-forward") else "forward"
                self.subject = FWD["subject"] if self.has("5/subject-prefix") else "Fwd: " + FWD["subject"]
                self.body = "" if self.has("5/text-there") else "---------- Forwarded ----------\n" + FWD["preview"].replace(", ", ",\n", 1)     # the real body breaks its lines where the preview has a space
                self.to = ["x@y-example.com"] if self.has("5/to-empty-cursor-in-to") else []
                self.focus = "to"
        elif ax == C + ".test-hold-done":
            self.hold = True
        elif ax == C + ".test-share-file":
            self._open_composer()
            self.shared = [] if self.has("7/shared-file-is-a-tile") else [("IMG_2041.jpg", 2400000)]
            if self.has("7/shared-file-opens-new-message"):
                self.open, self.surface = False, "iphone-inbox"
        elif ax == C + ".test-fixture-writer":
            self.writer = True
        elif ax == AIW:
            if self.ai_shown:                                        # Write again: never asks
                if not self.has("6/write-again-writes-again"):
                    self.ai_writes += 1
            elif not self.has("6/ai-write-asks-instruction"):
                self.ai_asking, self.focus = True, "instruction"
        elif ax == C + ".ai.instruction.write":
            if self.ai_asking and self.instr.strip() and self.writer:
                self.ai_asking, self.ai_writes = False, self.ai_writes + 1
                if not self.has("6/ai-draft-lands"):
                    self.ai_before, self.body, self.ai_shown = self.body, "Hi Karen,\n\nThank you for the quote.", True
        elif ax == C + ".ai.discard":
            if self.ai_shown:
                if not self.has("6/discard-returns-to-the-plain-line"):
                    self.body, self.ai_shown = self.ai_before, False
        elif ax == FWD2_ACT:
            if self.body or self.to:                                 # the Mac's rule: a draft with words is never replaced; the screen shows it with the line
                self.open, self.surface = True, ("mac-composer" if self.has("5/refused-forward-stays-phone") else C)
                self.line = "" if self.has("5/refused-forward-says-finish-first") else FINISH_FIRST
        elif ax == C + ".to":
            self.focus = "to"
        elif ax.startswith(COMPL + "."):
            found = self.people()
            i = int(ax.rsplit(".", 1)[1])
            if i >= len(found):
                raise Unreadable("click %s: nothing to click" % ax)
            if not self.has("1/tap-person-makes-chip"):
                self.to.append(found[i]["address"])
                self.to_input = ""
        elif ax == C + ".to.chip.0.remove":
            if not self.has("1/chip-remove") and self.to:
                self.to.pop(0)
        elif ax == C + ".cc.show":
            self.cc = not self.has("1/cc-bcc-toggle")
        elif ax == FROM:
            self.from_open = (not self.from_open) and not self.has("1/from-opens")
        elif ax == C + ".subject":
            self.focus = "subject"
        elif ax == BODY:
            self.focus = "body"
        elif ax == C + ".cancel":
            if not (self.has("1/cancel-closes") or self.has("2/cancel-closes") or self.has("4/cancel-closes") or self.has("5/cancel-closes") or self.has("6/cancel-closes") or self.has("7/cancel-closes")):
                self.open, self.surface, self.draft = False, "iphone-inbox", bool(self.body or self.to)
        elif ax == C + ".card.scrim":
            self.from_open, self.add_open, self.opts_open = False, False, False
            self.scrimmed = True
        elif ax == ATT and self.scrimmed and self.has("1/cards-in-a-row"):
            pass                                                # the mutant: a card asked for after another closed is not drawn
        elif ax == ATT:
            if self.add_open:
                self.add_open = self.has("1/file-mark-closes-add-sheet")
            elif not self.has("1/file-mark-opens-add-sheet") and not (fresh and self.has("5/tap-inside-the-wait-is-kept")):
                self.add_open, self.door = True, ""
                self.cam_asked = self.has("4/open-asks-nothing")
        elif ax == CAM:
            if not self.has("4/camera-key-card"):
                self.add_open, self.door = True, "camera"
        elif ax.startswith(C + ".add."):
            self._tile(ax.rsplit(".", 1)[1])
        elif ax == C + ".permission.later":
            self.add_open, self.door = False, ""
            if self.has("4/later-asks-nothing"):
                self.cam_asked = True
        elif ax == C + ".permission.allow":
            self._allow()
        elif ax == SEND:
            self._send()
        elif ax == OPTS:
            if not self.has("3/long-press-opens-times"):
                self.opts_open, self.pick_open = True, False
        elif ax == C + ".send.now":
            if self.opts_open and not self.has("2/send-now-row-sends"):
                self.opts_open = False
                self._send(now=True)
        elif ax.startswith(C + ".send.time."):
            self._later(int(ax.rsplit(".", 1)[1]))
        elif ax == C + ".send.pick":
            if self.opts_open and self.has("3/sheet-not-closed-by-system"):
                self.opts_open, self.sys_closes = False, self.sys_closes + 1
            elif self.opts_open and not self.has("3/pick-opens-date-line"):
                self.pick_open = not self.pick_open
        elif ax == C + ".send.pick.confirm":
            if self.opts_open and self.pick_open and not self.has("3/pick-schedules"):
                self._schedule(int((datetime.datetime.now() + datetime.timedelta(days=1)).timestamp() * 1000))
        elif ax == C + ".undo.button":
            if self.phase.startswith("sending"):
                if not self.has("2/undo-cancels-entry") and self.cur < len(self.entries):
                    self.entries[self.cur] = "cancelled"
                self.phase = "editing"
                if self.has("2/undo-brings-draft-back"):
                    self.body = ""
        else:
            raise Unreadable("click %s: nothing to click" % ax)
        return {"ok": True}

    def _tile(self, door):
        if not self.add_open or self.door:
            return
        if door in ("files", "library"):
            self.granted, self.add_open = door, False
            if door == "files" and self.has("4/files-asks-nothing"):
                self.cam_asked = True
            if door == "library":
                self.lib_opened = not self.has("4/library-opens-at-once")
            return
        self.door = "" if (door == "scan" and self.has("4/scan-card")) else door

    def _allow(self):
        if not self.add_open or not self.door:
            return
        self.cam_asked = not self.has("4/camera-asked-on-allow")
        self.granted, self.add_open, self.door = self.door, False, ""

    def _send(self, now=False):
        if not self.body.strip() or not self.to:
            if self.has("1/empty-send-refused"):
                self.entries.append("undoable")
            else:
                self.line = "Add a recipient and some text first."
            return
        if self.phase.startswith("sending"):
            return
        if not self.has("2/send-writes-outbox-entry"):
            self.cur = len(self.entries)
            self.entries.append("sent" if self.has("2/entry-undoable") else "undoable")
            if self.kind == "forward" and self.has("5/send-writes-one-entry"):
                self.entries.append("undoable")
        if now:
            self.sent.append({"at_ms": 1 if self.has("2/send-now-recorded") else 0})
        self.phase = "sending-hidden" if self.has("2/undo-bar-says-sending") else "sending"

    def _later(self, i):
        if not self.opts_open:
            return
        times = self.times()
        if i >= len(times):
            raise Unreadable("click %s.send.time.%d: nothing to click" % (C, i))
        at = times[i][1]
        if i == 1 and self.has("3/second-time-kept"):
            at = times[0][1]
        if i == 0 and self.has("3/first-time-picked"):
            at = times[-1][1]
        self._schedule(at)

    def _schedule(self, at):
        self.opts_open = False
        if not self.has("3/scheduled-entry"):
            self.entries.append("scheduled")
        self.sent.append({"at_ms": at})
        self.phase, self.beat, self.draft = "scheduled", 0, False
        self.to, self.body, self.subject, self.kept = [], "", "", False

    # -- the reads
    def rows(self, ax):
        self.fresh_send = False                                      # a read: time has passed (past the guard, on the stand-in)
        if ax == HEAD:
            stays = self.hold and not self.has("5/hold-keeps-the-capsule") or self.has("3/composer-closes-after-schedule") or self.has("3/first-closes") or self.has("3/pick-closes")
            if self.phase == "scheduled":
                self.beat += 1                                    # the capsule's beat: the composer goes at the second read after the schedule
                if self.beat >= 2 and not stays:
                    self.open, self.surface, self.phase = False, "iphone-inbox", "editing"
            if not self.open:
                return [{"ax": HEAD, "is_open": False}]
            return [{"ax": HEAD, "is_open": True, "kind": self.kind, "to": list(self.to), "cc_visible": self.cc, "bcc_visible": self.cc,
                     "from_open": self.from_open, "attach_open": self.add_open, "add_open": self.add_open, "add_door": ("" if not self.add_open else ("tiles" if (not self.door or self.has("4/camera-door-served")) else self.door)), "options_open": self.opts_open,
                     "options_system_closes": self.sys_closes, "to_input": self.to_input, "sheet_shown": self.shown(),
                     "appear_totals": "add=%d" % (self.add_appears + (2 if self.has("4/camera-card-shows-once") else 1) if self.door == "camera" else self.add_appears),
                     "sheet_events": ("appear:add disappear:add" if self.has("4/camera-card-asked-once") else "appear:add") if self.door == "camera" else "",
                     "subject": self.subject, "line": self.line, "cursor": self.focus, "kept": self.kept,
                     "phase": "sending" if self.phase.startswith("sending") else self.phase}]
        if ax == FRAME and self.arr != "phone":
            return [self.duo_frame()]
        if ax == FRAME:
            foot = self.has("1/no-foot-bar")
            return [{"ax": FRAME, "surface": self.surface, "mode": "foot" if foot else "none", "keys": ["iphone-composer.key.way-out"] if foot else [],
                     "arrangement": "stack", "edge": "", "column_place": "own"}]      # the plain phone: no column edge
        if ax == DICT:
            return [{"ax": DICT, "state": self.mic}] if self.open else []
        if ax == SIG:
            return [] if self.has("1/signature-drawn") else [{"ax": SIG, "text": ACCOUNTS[0]["signature"]}]
        if ax == BODY:
            sig = ACCOUNTS[0]["signature"]
            out = self.body + "\n\n" + sig + ("\n\n" + sig if self.has("1/sent-text-carries-the-signature-once") else "")      # the mutant: the signature twice
            return [{"ax": BODY, "text": self.body, "outgoing": out}]
        if ax == COMPL:
            return [{"ax": "%s.%d" % (COMPL, i), "name": p["name"], "address": p["address"], "account": p["account"]} for i, p in enumerate(self.people())]
        if ax == AI:
            return [{"ax": AI, "shown": self.ai_shown, "asking": self.ai_asking, "busy": False, "writes": self.ai_writes, "instruction": self.instr,
                     "change_shown": self.ai_shown, "body": self.body, "line": self.line}] if self.open else []
        if ax == C + ".attachments" and self.shared:
            return [{"ax": C + ".attachments.%d" % i, "name": n, "bytes": b, "size": "2.4 MB", "state": "ready"} for i, (n, b) in enumerate(self.shared)] if self.open else []
        if ax == C + ".attachments":
            if not (self.open and self.kind == "forward"):
                return []
            return [{"ax": C + ".attachments.0", "name": "quote-Q1-print-run.pdf", "bytes": 0, "state": "ready", "size": "Zero KB" if self.has("5/tile-size-is-words") else ""}]
        if ax == KEPT:
            return [{"ax": KEPT, "text": "Draft kept"}] if (self.kept and not self.has("1/draft-kept")) else []
        if ax == ADD:
            tiles = [] if self.door else (DOORS[:-1] if self.has("1/add-sheet-four-doors") else DOORS)
            return [{"ax": ADD, "door": self.door, "tiles": tiles}] if self.add_open else []
        if ax == PERM:
            return [{"ax": PERM, "door": self.door, "card": self.add_open and bool(self.door), "camera_asked": self.cam_asked,
                     "library_opened": self.lib_opened, "granted": self.granted}]
        if ax == OPTS:
            if not self.opts_open:
                return []
            return [{"ax": OPTS, "open": True, "pick_open": self.pick_open, "refusal": "",
                     "later": {"text": "Later" if self.has("3/later-today-listed") else "Later today", "clock": "", "refused": False, "at_ms": 0},
                     "times": [{"ax": "%s.%d" % (C + ".send.time", i), "text": t, "at_ms": ms,
                                                                                          "clock": "8:00 AM" if self.has("3/clock-is-24-hour") else "08:00"} for i, (t, ms) in enumerate(self.times())]}]
        if ax == SENT:
            return [dict(r, ax="%s.%d" % (SENT, i)) for i, r in enumerate(self.sent)]
        if ax == UNDO and self.duo() and self.phase == "sending":      # K8, K9: the column's key carries the window (its ring); the page draws no capsule
            return [{"ax": UNDO, "text": "Sending", "seconds": WINDOW, "undo_offered": True, "capsule": "page" if self.has("9/no-page-capsule") else "key",
                     "key_ring": 0 if self.has("9/act-key-reads-undo-with-a-ring") else 0.8}]
        if ax == UNDO:
            if self.phase == "sending":
                return [{"ax": UNDO, "text": "Sending", "seconds": WINDOW, "undo_offered": True}]
            if self.phase == "scheduled":
                return [{"ax": UNDO, "text": "" if self.has("3/scheduled-capsule") else "Scheduled for Monday 08:00", "seconds": 0, "undo_offered": False}]
            return []
        raise Unreadable("rows %s: not modelled" % ax)

    def measure(self, ax):
        if ax == UNDO and self.duo() and self.open and self.after_send() != "":
            return {"ok": True, "frame": self.foot_line_box()}
        if ax in TOOLS:                                              # the opened Duo's pane capsule draws the three tools with their own boxes
            if self.duo() and self.open and self.tool_place() == "pane" and self.mic != "listening":
                return {"ok": True, "frame": {"x": 200 + 44 * TOOLS.index(ax), "y": 500, "w": 44, "h": 44}}
            raise Unreadable("measure ('%s',): no measurement at %s" % (ax, ax))
        if ax == C + ".cancel":
            return {"ok": True, "frame": {"x": 24 if self.has("1/cancel-edge") else 16, "y": 50, "w": 60, "h": 44}}
        far = self.has("6/change-field-under-the-draft-and-signature-in-the-flow")
        frames = {C + ".body": (300, 400), C + ".signature": (408, 450), C + ".ai.change": ((300 + 400 + 500) if far else 458, 500 if not far else 1250)}
        if ax not in frames or not self.ai_shown:
            raise Unreadable("measure ('%s',): no measurement at %s" % (ax, ax))
        a, b = frames[ax]
        return {"ok": True, "frame": {"x": 0, "y": a, "w": 300, "h": b - a}}

    def uistate(self):
        return {"surface": self.surface}

    def core(self, path):
        if path == "outbox_entry/count":
            return len(self.entries)
        m = re.match(r"outbox_entry/(\d+)/state", path)
        if m and int(m.group(1)) < len(self.entries):
            return self.entries[int(m.group(1))]
        raise Unreadable("core %s: not modelled" % path)

    def close(self):
        pass


ACT_DELETED_NM = {
    "newmessage-1/two-letters-list-people": ("the typing of the two letters into To", lambda v, a, m: v == "type" and m.focus == "to"),
    "newmessage-1/tap-person-makes-chip": ("the tap on the person", lambda v, a, m: v == "click" and a.startswith(COMPL + ".")),
    "newmessage-1/chip-remove": ("the tap on the chip's x", lambda v, a, m: v == "click" and a == C + ".to.chip.0.remove"),
    "newmessage-1/subject-takes-typing": ("the typing into Subject", lambda v, a, m: v == "type" and m.focus == "subject"),
    "newmessage-1/file-mark-opens-add-sheet": ("the first tap on the file mark", lambda v, a, m: v == "click" and a == ATT and not m.add_open),
    "newmessage-2/send-writes-outbox-entry": ("the tap on Send with a recipient and words", lambda v, a, m: v == "click" and a == SEND and bool(m.body) and bool(m.to)),
    "newmessage-2/undo-cancels-entry": ("the tap on Undo", lambda v, a, m: v == "click" and a == C + ".undo.button"),
    "newmessage-2/send-now-row-sends": ("the tap on Send now in the sheet", lambda v, a, m: v == "click" and a == C + ".send.now"),
    "newmessage-3/long-press-opens-times": ("the long press on Send", lambda v, a, m: v == "click" and a == OPTS),
    "newmessage-3/scheduled-entry": ("the tap on the second time", lambda v, a, m: v == "click" and a == C + ".send.time.1"),
    "newmessage-3/pick-schedules": ("the tap on the button under the date line", lambda v, a, m: v == "click" and a == C + ".send.pick.confirm"),
    "newmessage-5/opens-as-forward": ("the tap on the Forward door", lambda v, a, m: v == "click" and a == FWD_ACT),
    "newmessage-5/hold-keeps-the-capsule": ("the tap on the test-only hold", lambda v, a, m: v == "click" and a == C + ".test-hold-done"),
    "newmessage-5/reset-clears-to-input": ("the fixture reset", lambda v, a, m: v == "fixture"),
    "newmessage-5/refused-forward-says-finish-first": ("the tap on the second mail's Forward", lambda v, a, m: v == "click" and a == FWD2_ACT),
    "newmessage-5/send-writes-one-entry": ("the tap on Send of the forward", lambda v, a, m: v == "click" and a == SEND and m.kind == "forward"),
    "newmessage-4/camera-asked-on-allow": ("the tap on Allow the camera", lambda v, a, m: v == "click" and a == C + ".permission.allow" and m.door == "camera"),
    "newmessage-4/library-opens-at-once": ("the tap on the library tile", lambda v, a, m: v == "click" and a == C + ".add.library"),
}


# ---------------------------------------------------------------- the selftest: a stand-in socket that behaves as the contract says
# Written from the fixture, docs/JOURNEYS.md J7.4 and the screen's contract, never from the app's reply. Its mutants are the declared ones above
# (one per label); a second table deletes the ACT of a case (the `skip` hook drops one act of the journey) and demands the check goes red,
# because a check already true before its act is decoration.
class ModelCtl:
    instant = True

    def __init__(self, mut=(), skip=None):
        self.mut, self.skip = set(mut), skip
        self.surface, self.open, self.kind, self.cc, self.attach = "iphone-inbox", False, "new", False, False
        self.to, self.to_input = [], ""
        self.from_i = 0
        self.from_open, self.focus, self.subject, self.body, self.line = False, "", "", "", ""
        self.model, self.dl, self.mic, self.dictated, self.heard = "missing", 0, "idle", "", ""
        self.phase, self.entries, self.sent_seen, self.window = "editing", [], False, WINDOW

    # -- helpers
    def has(self, label):
        return label in self.mut

    def _acted(self, verb, arg):
        return bool(self.skip and self.skip(verb, arg, self))

    def _tick(self):
        """One poll of a clock-driven part: the download counts up in steps, then the microphone listens."""
        if self.model == "downloading":
            if self.has("J7.4/model-ready-after-download"):
                return
            self.dl += 20
            if self.dl >= 100:
                self.model = "ready"
                if not self.has("J7.4/listening-after-download"):
                    self.mic = "listening"

    def _sign(self):
        return ACCOUNTS[0]["signature"] if self.has("J7.4/signature-follows-from") else ACCOUNTS[self.from_i]["signature"]

    # -- the socket verbs
    def send(self, verb, *args):
        if self._acted(verb, args):
            return {"ok": True}
        if verb == "fixture" and args[0] == "speech-model":
            self.model, self.dl = args[1], 0
        elif verb == "fixture" and args[0] == "speak":
            self.heard = " ".join(args[1:])
        elif verb == "clock" and args[0] == "advance":
            if self.phase == "sending" and float(args[1]) >= self.window and not self.has("J7.4/second-send-leaves-after-window"):
                self.entries[-1] = "sent"
                self.phase = "editing" if self.has("J7.4/undo-count-end-expires") else "sent"
                if self.has("J7.4/sent-label"):
                    self.phase = "closed-quiet"
        return {"ok": True}

    def key(self, chord):
        raise Unreadable("key %s: not modelled" % chord)

    def type(self, text):
        if self._acted("type", text):
            return {"ok": True}
        if self.focus == "to":
            self.to_input += text
        elif self.focus == "subject" and not self.has("J7.4/field-takes-typing"):
            self.subject += text
        return {"ok": True}

    def click(self, ax):
        if self._acted("click", ax):
            return {"ok": True}
        if ax == DOOR:
            if not self.has("J7.4/arrives-by-control"):
                self.surface, self.open, self.kind, self.focus = C, True, "new", "to"
        elif ax == C + ".to":
            self.focus = "to"
        elif ax.startswith(C + ".to.completions."):
            if self.to_input.lower() == "li":
                self.to.append(LINEA_ADDR)
                self.to_input = ""
        elif ax == FROM:
            self.from_open = not self.from_open
        elif ax.startswith(FROM + "."):
            if not self.has("J7.4/from-change"):
                self.from_i = int(ax.rsplit(".", 1)[1])
            if not self.has("J7.4/from-list-closes-on-pick"):
                self.from_open = False
        elif ax == C + ".cc.show":
            self.cc = not self.has("J7.4/cc-bcc-toggle")
        elif ax == C + ".attach":
            self.attach = (not self.attach) and not self.has("J7.4/attach-opens-picker")
        elif ax == C + ".subject":
            self.focus = "subject"
        elif ax == C + ".send":
            self._send()
        elif ax == DICT:
            self._dictate()
        elif ax == C + ".undo.button":
            if self.phase == "sending":
                if not self.has("J7.4/cancel-stops-the-send"):
                    self.entries[-1] = "cancelled"
                self.phase = "sending" if self.has("J7.4/undo-returns-to-the-draft") else "editing"
                if self.has("J7.4/undo-returns-to-the-draft"):
                    self.body = ""
        elif ax == C + ".cancel":
            if not self.has("J7.4/cancel-closes-the-composer"):
                self.open = False
                self.surface = "iphone-inbox"
        else:
            raise Unreadable("click %s: nothing to click" % ax)
        return {"ok": True}

    def _send(self):
        if not self.body.strip() or not self.to:
            self.line = "Add a recipient and some text first."
            return
        if self.phase == "sending":
            return
        self.entries.append("undoable" if not self.has("J7.4/outbox-undoable") else "sent")
        self.phase = "sending"
        self.window = WINDOW + 3 if self.has("J7.4/undo-window-seconds") else WINDOW
        if self.has("J7.4/undo-send-bar"):
            self.phase = "sending-hidden"

    def _dictate(self):
        if self.mic == "listening":
            if self.has("J7.4/dictated-words"):
                self.heard = "other words"
            words = self.heard
            self.body = (self.body + " " + words).strip()
            self.dictated = words
            self.mic = "idle" if self.has("J7.4/dictate-state-text") else "text"
            return
        if self.model == "missing":
            if not self.has("J7.4/no-model-starts-download"):
                self.model, self.dl = "downloading", 0
        elif self.model == "ready":
            self.mic = "listening"

    # -- the reads
    def rows(self, ax):
        self._tick()
        if ax == HEAD:
            kind = self.kind
            if self.sent_seen and not self.has("J7.4/composer-closes-after-sent"):
                self.open, self.surface, self.phase, self.sent_seen = False, "iphone-inbox", "editing", False
            if not self.open:
                return [{"ax": HEAD, "is_open": False}]
            return [{"ax": HEAD, "is_open": True, "kind": kind, "to": list(self.to), "cc_visible": self.cc, "bcc_visible": self.cc,
                     "from_open": self.from_open, "attach_open": self.attach, "focused": self.focus, "subject": self.subject, "line": self.line,
                     "phase": "editing" if self.phase in ("editing", "closed-quiet") else "sending" if self.phase.startswith("sending") else self.phase}]
        if ax == FROM:
            return [{"ax": FROM, "text": ACCOUNTS[self.from_i]["address"]}]
        if ax == FROM + ".choices":
            n = ACCOUNT_COUNT - 1 if self.has("J7.4/from-list-has-every-account") else ACCOUNT_COUNT
            return [{"ax": "%s.%d" % (FROM, i)} for i in range(n)]
        if ax == SIG:
            return [{"ax": SIG, "text": ACCOUNTS[0]["signature"] if self.has("J7.4/signature-drawn-follows-from") else ACCOUNTS[self.from_i]["signature"]}]
        if ax == BODY:
            return [{"ax": BODY, "text": self.body, "signature": self._sign(), "dictated": self.dictated}]
        if ax == C + ".to.completions":
            ok = self.to_input.lower() == "li"
            return [{"ax": C + ".to.completions.0", "name": "Linea Supply", "address": LINEA_ADDR}] if ok else []
        if ax == DICT:
            if self.has("J7.4/dictate-control-present"):
                return []
            state = "downloading" if self.model == "downloading" else self.mic
            return [{"ax": DICT, "state": state, "percent": self.dl if self.model == "downloading" else 0}]
        if ax == MODEL:
            pct = 0 if self.has("J7.4/download-shows-progress") else self.dl
            if self.has("J7.4/download-shows-progress") and self.model == "downloading":
                pct = 0
            return [{"ax": MODEL, "state": self.model, "progress": pct / 100.0, "percent": pct}]
        if ax == UNDO:
            if self.phase == "sending":
                return [{"ax": UNDO, "text": "Sending…" if self.has("J7.4/undo-bar-says-sending") else "Sending", "seconds": int(self.window),
                         "undo_offered": not self.has("J7.4/undo-bar-says-sending")}]
            if self.phase == "sent":
                self.sent_seen = True          # the beat: the bar's last word has been read, the composer goes after it
                return [{"ax": UNDO, "text": "Sent", "seconds": 0, "undo_offered": False}]
            return []
        raise Unreadable("rows %s: not modelled" % ax)

    def uistate(self):
        return {"surface": self.surface}

    def core(self, path):
        m = re.match(r"outbox_entry/(\d+)/state", path)
        if m and int(m.group(1)) < len(self.entries):
            return self.entries[int(m.group(1))]
        raise Unreadable("core %s: not modelled" % path)

    def close(self):
        pass


def model_run(mutants=(), skip=None, which="reply", arrangement="phone", today=False, notes=None):
    """The journey on the stand-in: (labels failed, labels not judged, labels run). `reply` is J7.4's, `new` the newmessage steps, `duo` step
    newmessage-8 alone on a Duo stand-in (`arrangement`, `today`: the app before unit D4). `notes` takes the run's notes (NOT IN THIS ARRANGEMENT lines)."""
    j = Journey(ID, ModelCtl(mutants, skip) if which == "reply" else NMModel(mutants, skip, arrangement, today))
    {"reply": drive_composer, "new": drive_new, "duo": drive_duo}[which](j)
    if notes is not None:
        notes.extend(j.notes)
    cs = j.checks()
    return {c.label for c in cs if c.state == "fail"}, {c.label for c in cs if c.state == "unjudged"}, {c.label for c in cs}


# Deleting one act of step newmessage-8 on the closed Duo stand-in must turn the case that reads its effect red.
ACT_DELETED_DUO = {
    "newmessage-8/way-out-key-closes": ("the press on the column's Cancel", lambda v, a, m: v == "click" and a == WAYOUT),
    "newmessage-8/act-key-sends": ("the press on the column's Send", lambda v, a, m: v == "click" and a == ACT),
    "newmessage-8/attach-key-answers": ("the press on the paper clip key", lambda v, a, m: v == "click" and a == TOOLS[1]),
}


def duo_selftest():
    """Step newmessage-8 on its stand-ins. Returns (rows, failed, not judged): rows are (what, red or clean as wanted). Each Duo case is judged clean on the
    three Duo stand-ins, red on today's app on each, red on its own mutant on each, red with its act deleted; on the phone each says NOT IN THIS ARRANGEMENT."""
    rows, clean_bad, unjudged = [], 0, 0
    labels = sorted(DUO_CASES | DUO_SOURCE_CASES)
    for arr in DUO_STANDINS:
        f, u, run = model_run(which="duo", arrangement=arr)
        print("clean model (duo, %s): failed=%s unjudged=%s; Duo cases not run=%s" % (arr, sorted(f), sorted(u), sorted(set(labels) - run)))
        clean_bad += len(f) + len(set(labels) - run)
        unjudged += len(u)
        tf, tu, _ = model_run(which="duo", arrangement=arr, today=True)
        for label in labels:
            rows.append(("%s | today's app (%s) | the app before unit D4" % (label, arr), label in tf))
        for label in sorted(DUO_CASES):
            mf, _, _ = model_run((label,), which="duo", arrangement=arr)
            rows.append(("%s | its mutant (%s) | the model carries this mutant" % (label, arr), label in mf))
    for label, (what, rule) in ACT_DELETED_DUO.items():
        af, _, _ = model_run((), rule, "duo", "closed")
        rows.append(("%s | act deleted (closed) | %s" % (label, what), label in af))
    notes = []
    pf, pu, prun = model_run(which="new", notes=notes)
    said = [n for n in notes if str(n).startswith(NOT_HERE + " ")]
    for label in sorted(DUO_CASES):
        line = [n for n in said if n.startswith("%s %s: %s" % (NOT_HERE, label, PAGE_REASON))]
        print(line[0] if line else "NO LINE: %s on the phone" % label)
        rows.append(("%s | the plain phone | one NOT IN THIS ARRANGEMENT line, outside the totals" % label, bool(line) and label not in prun))
    return rows, clean_bad, unjudged


# Deleting one act of the journey must turn the check that reads its effect red: label -> (what is deleted, the drop rule)
ACT_DELETED = {
    "J7.4/from-change": ("the click that picks the second account", lambda v, a, m: v == "click" and a == "%s.%d" % (FROM, PICK)),
    "J7.4/cc-bcc-toggle": ("the click on Cc and Bcc", lambda v, a, m: v == "click" and a == C + ".cc.show"),
    "J7.4/attach-opens-picker": ("the first click on the paperclip", lambda v, a, m: v == "click" and a == C + ".attach" and not m.attach),
    "J7.4/field-takes-typing": ("the typing into Subject", lambda v, a, m: v == "type"),
    "J7.4/no-model-starts-download": ("the tap on the microphone with no model", lambda v, a, m: v == "click" and a == DICT and m.model == "missing"),
    "J7.4/dictated-words": ("the second tap that ends the dictation", lambda v, a, m: v == "click" and a == DICT and m.mic == "listening"),
    "J7.4/undo-send-bar": ("the click on Send with words in the draft", lambda v, a, m: v == "click" and a == C + ".send" and bool(m.body)),
    "J7.4/cancel-stops-the-send": ("the tap on Undo", lambda v, a, m: v == "click" and a == C + ".undo.button"),
    "J7.4/second-send-leaves-after-window": ("the clock advance past the window", lambda v, a, m: v == "clock"),
    "J7.4/cancel-closes-the-composer": ("the tap on Cancel", lambda v, a, m: v == "click" and a == C + ".cancel"),
}


def selftest(path):
    labels = declared_mutants(path)
    rows, missed, acts, act_missed, bad_clean, stray = [], [], [], [], 0, []
    clean_failed, clean_unjudged = 0, 0
    for which, prefix in (("reply", "J7.4/"), ("new", "newmessage-")):
        mine = [l for l in labels if l.startswith(prefix)]
        base_f, base_u, base_run = model_run(which=which)
        print("clean model (%s): failed=%s unjudged=%s; labels without a mutant=%s" % (which, sorted(base_f), sorted(base_u), sorted(base_run - set(mine))))
        bad_clean += len(base_f) + len(base_u)
        clean_failed += len(base_f); clean_unjudged += len(base_u)
        stray += sorted(base_run - set(mine))
        for label in mine:
            if label in DUO_CASES:
                continue                    # judged on the Duo stand-ins below (duo_selftest)
            f, _, _ = model_run((label,), which=which)
            rows.append((label, label in f))
            if label not in f:
                missed.append(label)
        for label, (what, rule) in {**ACT_DELETED, **ACT_DELETED_NM}.items():
            if not label.startswith(prefix):
                continue
            f, _, _ = model_run((), rule, which)
            acts.append((label, what, label in f))
            if label not in f:
                act_missed.append(label)
    duo_rows, duo_clean_bad, duo_unjudged = duo_selftest()
    duo_missed = [what for what, ok in duo_rows if not ok]
    bad_clean += duo_clean_bad + duo_unjudged
    clean_failed += duo_clean_bad; clean_unjudged += duo_unjudged
    print("| check | mutant (declared) | seen red |")
    print("|---|---|---|")
    for label, red in rows:
        print("| %s | the model carries this mutant | %s |" % (label, "RED on this case" if red else "NOT RED"))
    print("| check | act deleted | seen red |")
    print("|---|---|---|")
    for label, what, red in acts:
        print("| %s | %s | %s |" % (label, what, "RED on this case" if red else "NOT RED"))
    print("| check (newmessage-8, the Duo's keys) | stand-in | what it carries | as wanted |")
    print("|---|---|---|---|")
    for what, ok in duo_rows:
        print("| %s | %s |" % (what, "yes" if ok else "NO"))
    bad = bad_clean + len(missed) + len(act_missed) + len(stray) + len(duo_missed)
    print("%d mutants, %d not seen red; %d acts deleted, %d not seen red; %d Duo rows, %d not as wanted; %d clean failures or not judged, %d labels without a mutant" % (
        len(rows), len(missed), len(acts), len(act_missed), len(duo_rows), len(duo_missed), bad_clean, len(stray)))
    print("%d checks, %d failed, %d not judged" % (len(rows) + len(acts) + len(duo_rows), len(missed) + len(act_missed) + clean_failed + len(stray) + len(duo_missed), clean_unjudged))
    return 0 if bad == 0 else 1      # a failed or not judged line is a non-zero exit


def main():
    path = os.path.abspath(__file__)
    if "--selftest" in sys.argv:
        return selftest(path)
    r = run_journey(sys.modules[__name__], path, force_dry="--dry" in sys.argv)
    rows = [l[1:].strip().split(" | ", 1) for l in open(path, encoding="utf-8") if l.startswith("# J") and " | " in l]
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| check | mutant |")
    print("|---|---|")
    for k, v in rows:
        print("| %s | %s |" % (k, v))
    for label, state, detail in r.get("cases", []):
        if label.startswith("newmessage-"):
            step, case = label.split("/", 1)
            print(case_line("IP-" + step + "." + case, state, detail))
    here = [str(n) for n in r.get("notes", []) if str(n).startswith(NOT_HERE + " ")]
    for line in here:                        # the Duo's cases where the frame draws no column: outside the totals (rule R5)
        print(line)
    sys.stdout.flush()                       # the two streams share one log: a line of the cases must end before a FAIL line starts
    for line in r["fail_list"]:
        sys.stderr.write("FAIL %s\n" % line)
    for line in r["no_mutant"]:
        sys.stderr.write("NO MUTANT %s\n" % line)
    for line in r["stray_mutant"]:
        sys.stderr.write("STRAY MUTANT %s\n" % line)
    other = [n for n in r.get("notes", []) if str(n) not in here]
    if r["unjudged"] and other:
        sys.stderr.write("%s\n" % other[0])
    sys.stderr.write("%s: %s\n" % (r["verdict"], r["evidence"]))
    sys.stderr.flush()
    print("%d checks, %d failed, %d not judged" % (r["checks"], r["failed"], r["unjudged"]), flush=True)
    ok = r["failed"] == 0 and r["unjudged"] == 0 and r["checks"] > 0 and not r["no_mutant"] and not r["stray_mutant"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
