"""J7: The same arrival on the iPhone (JOURNEYS J7.1-J7.5), re-pointed to docs/IPHONE-JOURNEYS.md P6 (22 Nov, iphone-seams): after J7.4 the steps P6.1
to P6.7 (step ids p6-1 to p6-7: journeys/lib/harness.py reads a mutant row's step as J<n>.<n> or a lower-case word) drive the notices part's doors (`iphone-notices.*`): a mail of each kind arrives by its weight, Done and Snooze from the notice, a reply from the
notice, the notice's tap opens the mail, Copy on the code notice, a Focus that leaves an account out. P6.8 (the Mac follows) is J7.5, kept under its
id so the round's ledger keeps its history. P6.6 ("X opened your mail") is not driven: no phone source posts a notice from a tracking event (the
contract holds `tracking-event`, core/crates/contracts/src/records.rs:559; Sources/Features/NoticesPhone and PushClient name none): a journey note
says so on every run. Runs on the iPhone simulator socket ($WHOOSH_SOCKET_DIR); step J7.5 reads the Mac rig copy through $WHOOSH_MAC_SOCKET_DIR.

Written from docs/JOURNEYS.md J7, docs/CAPABILITY-CONTRACT.md C-J7.1-C-J7.4, the design fixture and
fixtures/tests-j7.json, never from a built screen. The iPhone ax ids follow the grammar of
docs/CONTROL-SOCKET.md (`<surface>.<region>[.<element>...][.<index>]`); the iPhone feature lanes register
them, and a delta between these ids and theirs is a finding for the lane, not a reason to bend the journey.
`fixture` events are reserved verbs of the control socket (answer ok:false until the rig serves them).
"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import time

from lib.ctl import Ctl, CouldNotDrive, Unreadable
from lib.fixture import FX, MSG, ACCOUNT, const, ROOT, write_arrival
from lib.phonestart import leave_welcome
from lib.pagedrawn import wait_drawn, stack_rows  # noqa: E402
from lib import sharedserver

ID = "J7"
TITLE = "The same arrival on the iPhone"
TARGET = "LOCAL"
PLATFORM = "iphone"   # lib/harness.py: on a socket whose app is the Mac app, every check is not judged (COULD-NOT-DRIVE, never RED)
VISIBLE_OUTCOME = "Notification, code copy, swipe triage and a dictated reply on the iPhone; the Mac shows the same result"

with open(os.path.join(ROOT, "fixtures", "tests-j7.json"), encoding="utf-8") as _f:
    T = json.load(_f)
ARR = T["arrival"]
SPOKEN = T["dictation"]["spoken"]


def drawn_or_why(s, surface, words):
    """Root round 16s: the words when they name `surface` AND its page is drawn (journeys/lib/pagedrawn.py); else the words with the evidence, so the
    round's log prints it: not drawn, and `rows iphone-root.stack` (the router's path, the path shown, the stack's last moves)."""
    if words != surface or wait_drawn(s.ctl, surface):
        return words
    return "%s named, not drawn; iphone-root.stack %s" % (words, stack_rows(s.ctl))


def wait_for(s, read, want, secs=6.0):
    """Reads until the value is `want` or the time is up (the model download and the dictation's end run on their own clock); returns the last
    value. No socket (a dry run) or an instant stand-in: one read."""
    end = time.monotonic() + secs
    got = read()
    if s.j.ctl is None or getattr(s.j.ctl, "instant", False):
        return got
    while got != want and time.monotonic() < end:
        time.sleep(0.15)
        got = read()
    return got
ARR_ACCOUNT = ACCOUNT[ARR["account"]]
REFUSED = [m for m in FX["messages"] if m["account"] == T["refused_account"]][0]
NO_PUSH = [a for a in FX["accounts"] if a["provider"] in T["no_push_providers"]]
LIST = "iphone-inbox.list"


def why_not_driven():
    """The one sentence that says why nothing could be driven here (printed to stderr by drive)."""
    d = os.environ.get("WHOOSH_SOCKET_DIR", "")
    if d and os.path.exists(os.path.join(d, "whoosh.sock")):
        return ""
    try:
        out = subprocess.run(["xcrun", "simctl", "list", "runtimes"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    if "iOS" not in out:
        return ("the iPhone simulator cannot run: Xcode reports iOS 26.5 is not installed "
                "(owner step: Xcode > Settings > Components > iOS 26.5)")
    return "no iPhone app socket: launch the iPhone app in the simulator, then set WHOOSH_SOCKET_DIR"


def norm(text):
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


# Root round 14: the swipe acts are the swipes part's (Sources/Features/SwipesPhone/SwipesPhoneFeature.swift:41); the selftest's door broken copy puts
# back the inbox's removed doors here and must see J7.3 red.
SWIPE_DOORS = {"right-short": "iphone-inbox.list.row.%d.swipe.right-short", "left-short": "iphone-inbox.list.row.%d.swipe.left-short"}
OLD_SWIPE_DOORS = {"right-short": "iphone-inbox.list.row.%d.swipe-archive", "left-short": "iphone-inbox.list.row.%d.swipe-snooze"}


REPLY = "iphone-reply"   # the reply screen's surface and id prefix (Sources/Features/ReplyPhone/ReplyPhoneIds.swift)


def reply_state(s):
    """The reply's state row (ReplyPhoneProbe.state); Unreadable when the screen serves none."""
    rows = s.ctl.rows(REPLY + ".state")
    if not rows:
        raise Unreadable("the reply screen serves no state row")
    return rows[0]


def dictate_row(s):
    rows = s.ctl.rows(REPLY + ".dictate")
    if not rows:
        raise Unreadable("the reply screen serves no dictation row")
    return rows[0]


def reply_cards(s):
    """The thread's send cards (ReplyPhoneProbe.cards), oldest first; Unreadable when there is none."""
    rows = s.ctl.rows(REPLY + ".cards")
    if not rows:
        raise Unreadable("the thread shows no send card")
    return rows


def discard_ai_draft(s):
    if reply_state(s).get("ai_mark"):
        s.ctl.click(REPLY + ".ai.discard")
        wait_for(s, lambda: reply_state(s).get("ai_mark"), "")


def finish_dictation(s):
    """After the first microphone tap: the download lands on its own, the session listens, the words are spoken, the stop ends the session."""
    wait_for(s, lambda: dictate_row(s).get("model"), "ready")
    wait_for(s, lambda: dictate_row(s).get("state"), "listening")
    s.ctl.send("fixture", "speak", SPOKEN)
    s.ctl.click(REPLY + ".dictate.stop")
    wait_for(s, lambda: dictate_row(s).get("state"), "text")


def drive(j):
    if j.ctl is None:
        reason = why_not_driven()
        if reason:
            j.notes.append("could-not-drive: " + reason)
            sys.stderr.write("J7 could-not-drive: %s\n" % reason)
    ctx = {}
    mac = Ctl(os.environ.get("WHOOSH_MAC_SOCKET_DIR", ""))
    try:
        mac.connect()
    except CouldNotDrive:
        mac = None

    def on_mac():
        if mac is None:
            raise Unreadable("no Mac socket: set WHOOSH_MAC_SOCKET_DIR to the Mac rig copy")
        return mac

    if sharedserver.enabled():
        # scripts/iphone-rig.sh --with-mac --shared-server: both copies are on the REAL core against one loopback mail server, so the fixture steps J7.1 to J7.4
        # (the arrival, the dictation, the clock) have nothing to judge here; J7.5 is the point of this run.
        return drive_shared(j, mac)

    def where(i):
        try:
            return [r["id"] for r in j.ctl.rows(LIST)].index(i)
        except ValueError:
            raise Unreadable("%s is not in the inbox list" % i)
        except (KeyError, TypeError, AttributeError):
            raise Unreadable("the inbox list could not be read")

    # --- J7.1 the notification
    s = j.step("J7.1", "Lock-screen notification")
    # The second pass (dark) runs on the app the first pass (light) left: the composer open, the undo entries, the speech model. `fixture reset` puts the sample mail and the
    # view state back (it clears overlay and surface; the stack follows), the same first step as threadphone-check; the welcome is left through its own flow if it is up.
    s._act(lambda: leave_welcome(s.j.ctl))      # a test copy starts its first launch (the welcome): the inbox rows below need the inbox (first, so a reset cannot hide that it is up)
    s.raw("fixture", "reset")
    # `fixture deliver <arrival> <fixture-file>` reads the arrival from a file (FixtureVerbs.deliver): with the id alone the verb refused (usage), nothing was delivered, and every
    # step after it read another thread (main phone4: the first row msg-01, the reply opened from flow-rejected-8). The mail is the sign-in code of threadphone-check's CODE_MAIL.
    arrival_file = write_arrival(ARR["id"], dict(ARR, **{"from": "no-reply@signin-example.com", "first_lines": "Your sign-in code is %s. It expires in 10 minutes." % ARR["code"]}))
    s.raw("fixture", "deliver", ARR["id"], arrival_file, "eventsource")
    note = lambda: s.ctl.rows("iphone-lock.notifications")
    s.expect("notification-shown", lambda: len(note()), 1)
    s.expect("notification-fields", lambda: (note()[0]["sender"], note()[0]["subject"], note()[0]["account"]),
             (ARR["sender"], ARR["subject"], ARR_ACCOUNT["name"]))
    s.expect_le("arrival-s", lambda: s.ctl.measure("iphone-lock.notifications")["ms"] / 1000.0, const("PUSH_ARRIVAL_P95_S"))
    s.expect("actions-on-long-press", lambda: [a["title"] for a in s.ctl.rows("iphone-lock.notifications.actions")], ["Archive", "Reply"])
    s.expect("fetched-to-phone", lambda: s.ctl.core("message/%s/fetched" % ARR["id"]), True)
    def account_notes():
        """The rows of `iphone-inbox.accounts` (id, name, address, colour, group). The phone draws no push note on its accounts yet (the owner's words are pending),
        so the two note cases are NOT JUDGED with that reason, never red on a field the app does not serve."""
        rows = s.ctl.rows("iphone-inbox.accounts")
        if any("note" not in r for r in rows):
            raise Unreadable("the phone draws no push note on its accounts yet: the owner has not given its words, so `iphone-inbox.accounts` serves no `note` field")
        return rows
    s.expect("no-push-account-says-so", lambda: [("Mac" in r["note"] and "no push" in r["note"].lower())
             for r in account_notes() if r["id"] == NO_PUSH[0]["id"]], [True])
    s.expect("push-account-has-no-note", lambda: [r["note"] for r in account_notes()
             if r["id"] == ARR["account"]], [""])

    # --- J7.2 tap, copy the code
    s = j.step("J7.2", "Tap the notification, copy the code")
    # the notification's tap is the verb the phone has for it (PhoneRouter.notificationTapped): the lock screen itself is the system's, not a surface of the app
    s.raw("fixture", "notification-tap", ARR["id"])
    s.expect("arrives-by-control", lambda: s.ctl.uistate().get("surface"), "iphone-thread")
    s.expect("thread-is-the-arrival", lambda: s.ctl.rows("iphone-thread.subject")[0]["subject"], ARR["subject"])
    s.expect("code-pill-shows-code", lambda: s.ctl.rows("iphone-thread.code-pill")[0]["code"], ARR["code"])
    s.click("iphone-thread.code-pill")
    s.expect("copied-label", lambda: s.ctl.rows("iphone-thread.code-pill")[0]["text"], "Copied")
    s.expect("clipboard-is-the-code", lambda: s.ctl.rows("iphone-thread.code-pill")[0]["clipboard"], ARR["code"])   # the pill row serves what this screen wrote (ThreadClipboard.text); there is no core value `clipboard/text`
    s.expect("marked-read", lambda: s.ctl.core("message/%s/read" % ARR["id"]), True)
    s.expect("copy-never-archives", lambda: s.ctl.core("message/%s/archived" % ARR["id"]), False)
    s.raw("fixture", "offline", "on")
    s.click("iphone-thread.reload")
    s.expect("offline-body-says-so", lambda: s.ctl.rows("iphone-thread.body")[0]["text"], "Not downloaded yet")
    s.raw("fixture", "offline", "off")
    s.click("iphone-thread.reload")
    s.expect("online-body-has-text", lambda: s.ctl.rows("iphone-thread.body")[0]["text"] != "Not downloaded yet", True)

    # --- J7.3 swipe archive and snooze
    s = j.step("J7.3", "Swipe to archive and snooze")
    s.arrive(("click", "iphone-thread.back"), "iphone-inbox")
    ids = lambda: [r["id"] for r in s.ctl.rows(LIST)]
    before = []

    def bef(k):
        if not before:
            raise Unreadable("the rows before the swipes were not read")
        return before[0][k]["id"]

    def pick(n):
        """The n-th row (0 or 1) of an account that is not the refusing one; the list index in the CURRENT list."""
        ks = [k for k, r in enumerate(before[0]) if r.get("account") != T["refused_account"] and r.get("id") != ARR["id"]][:2]
        if len(ks) < 2:
            raise Unreadable("fewer than two swipeable rows in the list")
        return ks[0] if n == 0 else ks[1] - 1       # the second index shifts up by one once the first row has left

    def act(fn):
        def run():
            try:
                if before:
                    fn()
            except (KeyError, IndexError, TypeError):
                raise Unreadable("the list rows are not in the expected shape")
        s._act(run)

    def swipe(i, slot):
        return SWIPE_DOORS[slot] % i

    def snooze(i):
        """The short left swipe opens the Snooze sheet (`rows iphone-swipe-row.snooze`: its `lines`); Tomorrow is picked, the first line if absent."""
        s.ctl.click(swipe(i, "left-short"))
        sheet = s.ctl.rows("iphone-swipe-row.snooze")
        lines = sheet[0].get("lines") if sheet else None
        if not lines:
            raise Unreadable("the short left swipe opened no Snooze sheet with lines")
        s.ctl.click("iphone-swipe-row.snooze." + ("tomorrow" if "tomorrow" in lines else lines[0]))

    s.expect("rows-before", lambda: before.append(s.ctl.rows(LIST)) or len(before[0]) > 3, True)
    # Root round 14: the inbox's test doors `.swipe-archive` and `.swipe-snooze` are gone; the swipes part owns the act (SwipesPhoneFeature.swift:41,
    # `iphone-inbox.list.row.<i>.swipe.<slot>`). The short right swipe is Done (the archive, SwipeSettings.standard); the short left swipe opens the
    # Snooze sheet and the row leaves when a line of it is picked (SwipeCommit.swift, SnoozeRequest).
    act(lambda: s.ctl.click(swipe(pick(0), "right-short")))
    act(lambda: snooze(pick(1)))
    ARCH = lambda: (bef(0), before[0][pick(0)]["id"])[1]
    SNZ = lambda: (bef(0), before[0][pick(1) + 1]["id"])[1]
    s.expect("archived-row-leaves", lambda: ARCH() in ids(), False)
    s.expect("snoozed-row-leaves", lambda: SNZ() in ids(), False)
    s.expect("other-rows-stay", lambda: ids() == [r["id"] for r in before[0] if r["id"] not in (ARCH(), SNZ())], True)
    s.expect("archived-in-core", lambda: s.ctl.core("message/%s/archived" % ARCH()), True)
    s.expect("snoozed-in-core", lambda: s.ctl.core("message/%s/snoozed" % SNZ()), True)
    s.expect("undo-control-shows", lambda: len(s.ctl.rows("iphone-inbox.undo")), 1)
    s.expect("undo-entries-written", lambda: s.ctl.core("undo_entry/count"), 2)
    act(lambda: s.ctl.click(swipe((lambda: ids().index(REFUSED["id"]) if REFUSED["id"] in ids() else (_ for _ in ()).throw(Unreadable("refused row not listed")))(), "right-short")))
    s.expect("refused-row-comes-back", lambda: REFUSED["id"] in ids(), True)
    s.expect("refusal-names-the-account", lambda: ACCOUNT[REFUSED["account"]]["name"] in s.ctl.rows("iphone-inbox.failure")[0]["text"], True)

    # --- J7.4 dictated reply
    # Root round 12: the reply is its own full screen (surface `iphone-reply`, Sources/Features/ReplyPhone): the open mail's Reply arrives there, never on the
    # composer. Ids and rows are the reply part's (ReplyPhoneIds.swift, ReplyPhoneProbe.swift), the door and the waits those of checks/replyphone-check.py:
    # the state row (`from`, `text`, `ai_mark`), the dictation row (`model`, `percent`, `state`), Send on the act key, then the thread again with the send's
    # card (`iphone-reply.cards`: waiting, then sent) and the capsule with Undo (`iphone-reply.capsule`).
    s = j.step("J7.4", "Dictated reply")
    s._act(lambda: s.ctl.click("iphone-inbox.list.row.%d" % where(ARR["id"])))
    s.expect("arrives-by-control", lambda: drawn_or_why(s, "iphone-thread", s.ctl.uistate()["surface"]), "iphone-thread")
    s.click("iphone-thread.reply")
    s.expect("reply-opens", lambda: drawn_or_why(s, REPLY, wait_for(s, lambda: s.ctl.uistate()["surface"], REPLY)), REPLY)
    s._act(lambda: discard_ai_draft(s))      # a live AI draft may open with the reply (replyphone-check open_reply): the words below are the dictation's
    s.expect("from-address", lambda: reply_state(s)["from"], ARR_ACCOUNT["address"])
    # The dictation on the reply's microphone. The model is missing: the first tap starts its download, which is left to land on its own (setting the model
    # ready mid-download cancels it, phone round 6); the session listens, the words are spoken, the stop ends it, the words join the reply's text.
    s.raw("fixture", "speech-model", "missing")
    s.click(REPLY + ".key.tools.1")
    s.expect("model-downloads-with-progress", lambda: (dictate_row(s)["model"], 0 <= dictate_row(s)["percent"] <= 100), ("downloading", True))
    s._act(lambda: finish_dictation(s))
    s.expect("dictated-text", lambda: wait_for(s, lambda: norm(SPOKEN) in norm(reply_state(s).get("text", "")), True), True)
    s.click(REPLY + ".key.act")                      # the reply's Send key: the screen goes back to the thread, the send waits in its undo window
    s.expect("back-on-the-thread", lambda: wait_for(s, lambda: s.ctl.uistate()["surface"], "iphone-thread"), "iphone-thread")
    # The signature goes out at the end of the words (QuickReplyModel.send: the text, a blank line, the account's served signature): the send's card holds it.
    s.expect("signature-present", lambda: FX["open_thread"]["quick_reply"]["signature"] in (reply_cards(s)[0].get("text") or ""), True)
    s.expect("undo-capsule", lambda: [c.get("undo") for c in s.ctl.rows(REPLY + ".capsule")], [REPLY + ".capsule.undo"])
    s.expect("outbox-undoable", lambda: s.ctl.core("outbox_entry/0/state"), "undoable")
    s.raw("clock", "advance", const("UNDO_SEND_DEFAULT_S") + 1)
    s.expect("outbox-sent-after-window", lambda: s.ctl.core("outbox_entry/0/state"), "sent")
    # the end of the send is the card's own state, the engine's word for the entry (ReplyPhoneProbe.cards), read as replyphone-check reads it
    s.expect("sent-card", lambda: wait_for(s, lambda: [c.get("state") for c in reply_cards(s)][:1], ["sent"]), ["sent"])

    drive_p6(j)

    # --- J7.5 the Mac shows the same (P6.8 "The Mac follows")
    s = j.step("J7.5", "The Mac shows the same")
    ctx["archived"] = lambda: ARCH()
    mrows = lambda: on_mac().rows("mac-main.list")
    s.expect("mac-probe-works", lambda: len(mrows()) > 0, True)
    # The two copies are fixture cores here, each with a private mailbox: nothing the phone does can reach the Mac. The three cases are judged only on a run with the
    # shared mail server (drive_shared); without it they say so, they do not fail (phone round 8: expected False got True on both themes).
    def no_server():
        raise Unreadable(sharedserver.WHY)
    s.expect("archived-gone-on-mac", lambda: no_server(), False)
    s.expect("reply-in-thread-on-mac", lambda: no_server(), True)
    s.expect("reply-text-on-mac", lambda: no_server(), True)
    if mac:
        mac.close()


# P6: the notices part's rig (Sources/Features/NoticesPhone/NoticeRig.swift). Kinds in the order they arrive; the weight each carries is the DESIGN's start
# value (screen 55), the same table as checks/noticesphone-check.py KINDS. A promotion posts no notice, so the posted ones are recorded 0 to 4 in this order.
N = "iphone-notices"
P6_KINDS = [("vip", "msg-01", "breaks-through"), ("needs_reply", "msg-07", "breaks-through"), ("primary", "msg-08", "quiet-banner"),
            ("updates", "msg-04", "badge-only"), ("promotions", "msg-13", None), ("sign_in_codes", "msg-09", "breaks-through")]
P6_REPLY = "12,000 units works for us"            # screen 68's reply field (checks/noticesphone-check.py REPLY_WORDS)
P6_MSG = {m["id"]: m for m in FX["messages"]}
TRACKING_NOTE = ("P6.6 not driven: no phone source posts a notice from a tracking event (the contract holds `tracking-event`, "
                 "core/crates/contracts/src/records.rs:559; Sources/Features/NoticesPhone and PushClient name none): the engine and the app lack it")


def recorded(s):
    return s.ctl.rows(N + ".recorded")


def notice_at(s, kind):
    """The place of the recorded notice of this kind; Unreadable when none was posted."""
    for i, r in enumerate(recorded(s)):
        if r.get("kind") == kind:
            return i
    raise Unreadable("no %s notice recorded" % kind)


def drive_p6(j):
    # --- P6.1 it arrives, by its weight
    s = j.step("p6-1", "A mail of each kind arrives by its weight")
    s.raw("fixture", "reset")                     # the recorder, the seen store and the Focus filter start empty (NoticeRig, IntentsPhoneRig)
    for kind, _m, _w in P6_KINDS:
        s.click("%s.stage.arrive.%s" % (N, kind))
    s.expect("five-posted", lambda: len(recorded(s)), 5)
    s.expect("weights-by-kind", lambda: [(r.get("kind"), r.get("weight")) for r in recorded(s)], [(k, w) for k, _m, w in P6_KINDS if w])
    s.expect("promotion-posts-none", lambda: "promotions" in [r.get("kind") for r in recorded(s)], False)

    # --- P6.2 act from the notice: Done, Snooze; the app never opens
    s = j.step("p6-2", "Done and Snooze from the notice")
    s._act(lambda: s.ctl.click("%s.recorded.%d.action.done" % (N, notice_at(s, "vip"))))
    s._act(lambda: s.ctl.click("%s.recorded.%d.action.snooze" % (N, notice_at(s, "needs_reply"))))
    s.expect("done-written", lambda: s.ctl.core("message/msg-01/archived"), True)
    s.expect("snooze-written", lambda: s.ctl.core("message/msg-07/snoozed"), True)
    s.expect("app-never-opened", lambda: s.ctl.uistate().get("surface"), "iphone-inbox")

    # --- P6.3 answer from the notice: the field, the words, Send; one outbox entry from the mail's own account, in its undo window
    s = j.step("p6-3", "Reply from the notice")
    s._act(lambda: s.ctl.click("%s.recorded.%d.action.reply" % (N, notice_at(s, "primary"))))
    s.expect("reply-field-opens", lambda: [r.get("notice") for r in s.ctl.rows(N + ".reply")] == [notice_at(s, "primary")], True)
    s._act(lambda: s.ctl.type(P6_REPLY))
    s.click(N + ".reply.send")
    last = lambda: (s.ctl.rows(N + ".outbox") or [{}])[-1]
    s.expect("reply-from-the-mails-account", lambda: last().get("from_address"), ACCOUNT[P6_MSG["msg-08"]["account"]]["address"])
    s.expect("reply-words-kept", lambda: norm(last().get("body") or "").startswith(norm(P6_REPLY)), True)
    s.expect("reply-in-its-undo-window", lambda: last().get("state"), "undoable")

    # --- P6.4 the notice's tap opens the mail, already stored
    s = j.step("p6-4", "Open it from the notice")
    s.raw("fixture", "notification-tap", "msg-08")
    s.expect("opens-the-mail", lambda: s.ctl.uistate().get("surface"), "iphone-thread")
    s.expect("the-mail-itself", lambda: s.ctl.rows("iphone-thread.subject")[0]["subject"], P6_MSG["msg-08"]["subject"])

    # --- P6.5 Copy on the code notice
    s = j.step("p6-5", "Copy the sign-in code from the notice")
    s._act(lambda: s.ctl.click("%s.recorded.%d.action.copy" % (N, notice_at(s, "sign_in_codes"))))
    s.expect("code-copied", lambda: [r.get("code") for r in s.ctl.rows(N + ".copied")], [str(P6_MSG["msg-09"]["login_code"])])

    # --- P6.6 "X opened your mail": not driven (TRACKING_NOTE)
    j.notes.append(TRACKING_NOTE)

    # --- P6.7 quiet hours: a Focus that allows one account; a mail of another account posts nothing, one of the allowed account posts
    s = j.step("p6-7", "A Focus lets only its accounts notify")
    s.raw("fixture", "reset")
    s.raw("fixture", "intent", "focus", P6_MSG["msg-01"]["account"])
    s.click(N + ".stage.arrive.primary")         # msg-08, another account
    s.expect("other-account-silent", lambda: len(recorded(s)), 0)
    s.click(N + ".stage.arrive.vip")             # msg-01, the allowed account
    s.expect("allowed-account-notifies", lambda: [r.get("id") for r in recorded(s)], ["msg-01"])
    s.raw("fixture", "intent", "focus", "off")


def reply_shows(r):
    """The lead's ruling of 22 Nov, by the journey's own words (docs/JOURNEYS.md:105, J7.5: "the reply shows in its thread", no place named): True when the
    entry that holds the phone's reply shows the reply's own words, wherever it sits. Else what the Mac's thread shows instead.
    FINDING kept out of the case (for the owner, the Mac reader's part): a newer reply is drawn ABOVE the mail it answers when that older mail is the
    one opened (J7-shared.log:24-27; journeys/lib/sharedserver.py:511 "the reader puts the opened row last")."""
    texts = r["thread_texts"]
    if any(norm(t or "").startswith(norm(SPOKEN)) for t in texts):
        return True
    return "no entry of the Mac's %d shows the reply's own words: %r" % (len(texts), [(t or "")[:40] for t in texts])


def drive_shared(j, mac):
    """J7.5 on the shared loopback mail server (journeys/lib/sharedserver.py): pass or fail, never not judged."""
    s = j.step("J7.5", "The Mac shows the same")
    box = {}

    def result():
        if "r" not in box and "why" not in box:
            if mac is None:
                raise Unreadable("no Mac socket: set WHOOSH_MAC_SOCKET_DIR to the Mac rig copy")
            try:
                # the harness leaves j.ctl None when the phone's surface word names no platform (the real engine starts on 'mac-main'): the phone socket is opened here
                phone = j.ctl or Ctl(os.environ.get("WHOOSH_IPHONE_SOCKET_DIR") or os.environ.get("WHOOSH_SOCKET_DIR", "")).connect()
                box["r"] = sharedserver.drive(mac, phone, SPOKEN)
            except sharedserver.Failed as e:
                box["why"] = str(e)
            except CouldNotDrive as e:
                raise Unreadable("the phone socket cannot be opened: %s" % e)
        return box

    def val(f):
        b = result()
        return b["why"] if "why" in b else f(b["r"])

    s.expect("mac-probe-works", lambda: val(lambda r: len(r["accounts"]["mac"]) > 0), True)
    s.expect("archived-gone-on-mac", lambda: val(lambda r: r["gone_on_mac"]), True)
    s.expect("reply-in-thread-on-mac", lambda: val(lambda r: r["reply_in_thread"] or r.get("reply_note", False)), True)
    s.expect("reply-text-on-mac", lambda: val(reply_shows), True)
    if mac:
        mac.close()


# --- --selftest: J7's own steps and checks against the stand-in phone and Mac (journeys/lib/fakephone.py), no app, no simulator ---------------------------------------
# One broken copy per declared mutant: label -> (the copy, what it breaks). The copy is ("fixture", mut) (the fixture-core run J7.1 to J7.5, fakephone.Phone.mut: see
# journeys/lib/fakephone.py) or ("shared", name) (the run on the shared mail server, J7.5 only: journeys/lib/sharedserver.py's stand-in world mutant `name`).
# A declared mutant with no row here, or a copy that leaves its own check green, makes the self-test exit 1.
LOCK, THREAD, INBOX = "iphone-lock.notifications", "iphone-thread", "iphone-inbox"
BROKEN_COPIES = {
    "J7.1/notification-shown": (("fixture", ("read", ("rows", LOCK), "empty")), "the lock-screen rows are empty"),
    "J7.1/notification-fields": (("fixture", ("read", ("rows", LOCK), "change")), "the notification's sender, subject and account are other words"),
    "J7.1/arrival-s": (("fixture", ("read", ("measure", LOCK), "change")), "the notification took 10000 s to show"),
    "J7.1/actions-on-long-press": (("fixture", ("read", ("rows", LOCK + ".actions"), "empty")), "no Archive and Reply actions"),
    "J7.1/fetched-to-phone": (("fixture", ("read", ("core", "message/%s/fetched" % ARR["id"]), "change")), "the core says the mail was not fetched"),
    "J7.1/no-push-account-says-so": (("fixture", ("flag", "no-push-silent")), "the no-push accounts carry no note"),
    "J7.1/push-account-has-no-note": (("fixture", ("flag", "every-account-noted")), "every account carries the no-push note"),
    "J7.2/arrives-by-control": (("fixture", ("act", ("fixture", "notification-tap:%s" % ARR["id"]))), "the notification tap does nothing"),
    "J7.2/thread-is-the-arrival": (("fixture", ("read", ("rows", THREAD + ".subject"), "change")), "the thread's subject is another one"),
    "J7.2/code-pill-shows-code": (("fixture", ("read", ("rows", THREAD + ".code-pill"), "change")), "the pill shows another code"),
    "J7.2/copied-label": (("fixture", ("act", ("click", THREAD + ".code-pill"))), "the pill tap does nothing: no Copied"),
    "J7.2/clipboard-is-the-code": (("fixture", ("flag", "wrong-clipboard")), "the clipboard holds 000000"),
    "J7.2/marked-read": (("fixture", ("read", ("core", "message/%s/read" % ARR["id"]), "change")), "the core says the mail is unread"),
    "J7.2/copy-never-archives": (("fixture", ("read", ("core", "message/%s/archived" % ARR["id"]), "change")), "the core says the mail is archived"),
    "J7.2/offline-body-says-so": (("fixture", ("act", ("fixture", "offline:on"))), "offline mode is never turned on: the body stays"),
    "J7.2/online-body-has-text": (("fixture", ("act", ("fixture", "offline:off"))), "offline mode is never turned off: the body stays missing"),
    "J7.3/arrives-by-control": (("fixture", ("act", ("click", THREAD + ".back"))), "Back does nothing"),
    "J7.3/rows-before": (("fixture", ("read", ("rows", INBOX + ".list"), "empty")), "the inbox list cannot be read"),
    "J7.3/archived-row-leaves": (("fixture", ("flag", "archive-keeps-row")), "the archive swipe leaves the row"),
    "J7.3/snoozed-row-leaves": (("fixture", ("flag", "snooze-keeps-row")), "the snooze swipe leaves the row"),
    "J7.3/other-rows-stay": (("fixture", ("flag", "snooze-takes-row-above")), "the snooze swipe removes the row above it too"),
    "J7.3/archived-in-core": (("fixture", ("flag", "archive-hides-only")), "the row is hidden but the core holds no archive"),
    "J7.3/snoozed-in-core": (("fixture", ("flag", "snooze-hides-only")), "the row is hidden but the core holds no snooze"),
    "J7.3/undo-control-shows": (("fixture", ("read", ("rows", INBOX + ".undo"), "empty")), "no undo control"),
    "J7.3/undo-entries-written": (("fixture", ("read", ("core", "undo_entry/count"), "dec")), "one undo entry fewer than the swipes"),
    "J7.3/refused-row-comes-back": (("fixture", ("flag", "refused-drops-row")), "a refused archive drops the row anyway"),
    "J7.3/refusal-names-the-account": (("fixture", ("read", ("rows", INBOX + ".failure"), "empty")), "the refusal shows no reason"),
    "J7.4/arrives-by-control": (("fixture", ("act", ("click", INBOX + ".list.row.0"))), "the row tap opens nothing"),
    "J7.4/reply-opens": (("fixture", ("act", ("click", THREAD + ".reply"))), "Reply opens nothing"),
    "J7.4/from-address": (("fixture", ("flag", "reply-from-other")), "the reply is from another address"),
    "J7.4/model-downloads-with-progress": (("fixture", ("act", ("fixture", "speech-model:missing"))), "the speech model is never missing: no download, no progress"),
    "J7.4/dictated-text": (("fixture", ("flag", "dictation-lost")), "the dictation's words never join the reply's text"),
    "J7.4/back-on-the-thread": (("fixture", ("act", ("click", REPLY + ".key.act"))), "Send does nothing: the reply screen stays up"),
    "J7.4/signature-present": (("fixture", ("flag", "no-signature")), "the signature is missing"),
    "J7.4/undo-capsule": (("fixture", ("read", ("rows", REPLY + ".capsule"), "empty")), "no capsule with Undo"),
    "J7.4/outbox-undoable": (("fixture", ("read", ("core", "outbox_entry/0/state"), "change")), "the outbox entry is in no undoable state"),
    "J7.4/outbox-sent-after-window": (("fixture", ("act", ("clock", "advance"))), "the clock never moves: the reply never leaves the outbox"),
    "J7.4/sent-card": (("fixture", ("read", ("rows", REPLY + ".cards"), "change")), "the send's card never says sent"),
    "p6-1/five-posted": (("fixture", ("act", ("click", N + ".stage.arrive.vip"))), "a VIP mail's arrival posts nothing"),
    "p6-1/weights-by-kind": (("fixture", ("read", ("rows", N + ".recorded"), "change")), "each notice carries another weight"),
    "p6-1/promotion-posts-none": (("fixture", ("flag", "promotion-posts")), "a promotion posts a notice"),
    "p6-2/done-written": (("fixture", ("act", ("click", N + ".recorded.0.action.done"))), "Done from the notice is not written"),
    "p6-2/snooze-written": (("fixture", ("act", ("click", N + ".recorded.1.action.snooze"))), "Snooze from the notice is not written"),
    "p6-2/app-never-opened": (("fixture", ("flag", "notice-act-opens-app")), "an act on the notice opens the app"),
    "p6-3/reply-field-opens": (("fixture", ("act", ("click", N + ".recorded.2.action.reply"))), "Reply on the notice opens no field"),
    "p6-3/reply-from-the-mails-account": (("fixture", ("flag", "notice-reply-other-account")), "the reply goes out from another account"),
    "p6-3/reply-words-kept": (("fixture", ("flag", "notice-reply-loses-words")), "the reply leaves with no words"),
    "p6-3/reply-in-its-undo-window": (("fixture", ("read", ("rows", N + ".outbox"), "change")), "the reply's entry is in no undo window"),
    "p6-4/opens-the-mail": (("fixture", ("act", ("fixture", "notification-tap:msg-08"))), "the notice's tap opens nothing"),
    "p6-4/the-mail-itself": (("fixture", ("read", ("rows", THREAD + ".subject"), "change")), "the tap opens another mail"),
    "p6-5/code-copied": (("fixture", ("act", ("click", N + ".recorded.4.action.copy"))), "Copy on the code notice copies nothing"),
    "p6-7/other-account-silent": (("fixture", ("flag", "focus-ignored")), "the Focus is ignored: a left-out account notifies"),
    "p6-7/allowed-account-notifies": (("fixture", ("flag", "focus-blocks-all")), "the Focus silences the allowed account too"),
    "J7.5/mac-probe-works": (("fixture", ("read", ("rows", "mac-main.list"), "empty")), "the Mac rows probe answers no rows"),
    "J7.5/archived-gone-on-mac": (("shared", "archive-not-propagated"), "the phone's archive never reaches the Mac"),
    "J7.5/reply-in-thread-on-mac": (("shared", "reply-not-propagated"), "the reply never reaches the Mac's thread"),
    "J7.5/reply-text-on-mac": (("shared", "reply-other-text"), "the Mac's thread shows the reply under another body"),
}


def selftest():
    """No app: J7's own steps run against fakephone's phone and Mac copies. Two runs of the journey per copy: the fixture-core run (J7.1 to J7.5; the three J7.5 cases that
    need the shared server are NOT JUDGED there, as on the rig) and the shared-server run (J7.5 only, on sharedserver.py's stand-in copies). The clean copy must be
    green on every check, each broken copy must turn its own check red, and every declared mutant must have a broken copy. Writes no results file."""
    import shutil
    import tempfile
    from lib import fakephone, harness

    here = os.path.abspath(__file__)
    me = sys.modules[__name__]
    declared = harness.declared_mutants(here)
    out = {"bad": 0}
    keep = {k: os.environ.get(k) for k in ("WHOOSH_SOCKET_DIR", "WHOOSH_MAC_SOCKET_DIR", "WHOOSH_IPHONE_SOCKET_DIR", "WHOOSH_RESULTS_DIR", sharedserver.ENV)}
    results_dir = tempfile.mkdtemp(prefix="j7-selftest-results-")
    old_instant = getattr(Ctl, "instant", None)
    old_sleep_consts = (sharedserver.POLL_S, sharedserver.THREAD_EVERY_S, sharedserver.ADD_WAIT_S, sharedserver.LIST_WAIT_S, sharedserver.PROPAGATE_WAIT_S, sharedserver.SEND_WAIT_S)
    servers = []
    ph = fakephone.Phone()

    def run_through(phone_srv, mac_srv, shared):
        """The journey through journeys/run.py's own path (harness.run_journey over the two sockets); returns its result dict."""
        os.environ["WHOOSH_SOCKET_DIR"], os.environ["WHOOSH_MAC_SOCKET_DIR"], os.environ["WHOOSH_RESULTS_DIR"] = phone_srv.dir, mac_srv.dir, results_dir
        os.environ.pop("WHOOSH_IPHONE_SOCKET_DIR", None)
        if shared:
            os.environ[sharedserver.ENV] = "127.0.0.1:1"
        else:
            os.environ.pop(sharedserver.ENV, None)
        noise = io.StringIO()
        with contextlib.redirect_stderr(noise):
            return harness.run_journey(me, here)

    def fixture_run(mut):
        ph.reset()
        ph.mut, ph.reads, ph.acts = mut, [], []
        return run_through(phone_srv, mac_srv, False)

    def shared_run(mutant):
        world = sharedserver._World(mutant)
        phone_copy, mac_copy = _SharedCopy(world, "phone"), _SharedCopy(world, "mac")
        a, b = fakephone.CopyServer(phone_copy), fakephone.CopyServer(mac_copy)
        servers.extend([a, b])
        try:
            return run_through(a, b, True)
        finally:
            a.close()
            b.close()

    class _SharedCopy(sharedserver._Copy):
        def type(self, text):
            if self.reply_open:
                self.typed = [text]             # the stand-in keeps every typed string (the account's address and password too): the reply is what the reply screen was typed
            else:
                sharedserver._Copy.type(self, text)

        def rows(self, ax):
            got = sharedserver._Copy.rows(self, ax)
            if ax == "mac-main.reader.thread" and self.w.mutant == "reply-other-text" and self.w.reply:   # the reply's own entry shows another body
                got = [dict(g, text="On Monday you wrote: " + g["text"]) if self.w.reply[1] in (g.get("text") or "") else g for g in got]
            return got

    try:
        Ctl.instant = True                      # the stand-in answers at once: wait_for reads once
        sharedserver.POLL_S, sharedserver.THREAD_EVERY_S = 0.05, 0.1
        sharedserver.ADD_WAIT_S, sharedserver.LIST_WAIT_S, sharedserver.PROPAGATE_WAIT_S, sharedserver.SEND_WAIT_S = 3, 3, 2, 3
        phone_srv, mac_srv = fakephone.Server(ph), fakephone.Server(ph, mac=True)
        servers.extend([phone_srv, mac_srv])

        def show(tag, r):
            green = sum(c[1] == "pass" for c in r["cases"])
            print("%s: %s, %d steps, %d checks, %d green, %d red, %d not judged" % (tag, r["verdict"], r["steps"], r["checks"], green, r["failed"], r["unjudged"]))

        r = fixture_run(None)
        show("clean stand-in phone and Mac (fixture core, J7.1 to J7.5)", r)
        labels = [c[0] for c in r["cases"]]
        need_shared = [c[0] for c in r["cases"] if c[1] == "unjudged"]
        for label, state, detail in r["cases"]:
            if state == "fail" or (state == "unjudged" and not detail.startswith(sharedserver.WHY)):
                print("  NOT GREEN on the clean stand-in: %s %s: %s" % (label, state, detail))
                out["bad"] += 1
        for lab in labels:
            if lab not in declared:
                print("NO MUTANT  %s" % lab)
                out["bad"] += 1
        for lab in sorted(set(declared) - set(labels)):
            print("STRAY MUTANT  %s" % lab)
            out["bad"] += 1
        rs = shared_run(None)
        show("clean stand-in phone and Mac (shared mail server, J7.5)", rs)
        shared_labels = [c[0] for c in rs["cases"]]
        still = [c[0] for c in rs["cases"] if c[1] != "pass"]
        for lab in still:
            print("  NOT GREEN on the clean shared-server stand-in: %s" % lab)
        out["bad"] += len(still)
        rest = sorted(set(need_shared) - {c[0] for c in rs["cases"] if c[1] == "pass"})
        print("clean total: %d checks judged green in one run or the other, %d not judged in either" % (len({c[0] for c in r["cases"] if c[1] == "pass"} | {c[0] for c in rs["cases"] if c[1] == "pass"}), len(rest)))
        out["bad"] += len(rest)
        for lab in sorted(set(BROKEN_COPIES) - set(declared)):
            print("STRAY BROKEN COPY  %s names no declared mutant" % lab)
            out["bad"] += 1
        reds = {}
        for lab in declared:
            if lab not in BROKEN_COPIES:
                print("NO BROKEN COPY  %s" % lab)
                out["bad"] += 1
                continue
            (kind, mut), what = BROKEN_COPIES[lab]
            if kind == "shared":
                if lab not in shared_labels:
                    print("NO SHARED-SERVER CHECK  %s" % lab)
                    out["bad"] += 1
                    continue
                got = {c[0]: c for c in shared_run(mut)["cases"]}
            else:
                got = {c[0]: c for c in fixture_run(mut)["cases"]}
            state = got[lab][1] if lab in got else "missing"
            also = sorted(k for k, c in got.items() if c[1] == "fail" and k != lab)
            print("mutant %-38s -> %s  (%s)%s" % (lab, "RED" if state == "fail" else "NOT RED (%s)" % state, what, ("  also red: " + ", ".join(also)) if also else ""))
            out["bad"] += state != "fail"
            reds[lab] = state == "fail"
        # Root round 14, the door broken copies: the inbox's removed doors put back (J7.3 here, the shared drive's archive) must never read green
        global SWIPE_DOORS
        keep_doors, SWIPE_DOORS = SWIPE_DOORS, OLD_SWIPE_DOORS
        try:
            got = {c[0]: c[1] for c in fixture_run(None)["cases"]}
        finally:
            SWIPE_DOORS = keep_doors
        bad = [k for k in ("J7.3/archived-row-leaves", "J7.3/snoozed-row-leaves", "J7.3/archived-in-core", "J7.3/snoozed-in-core") if got.get(k) == "pass"]
        print("door broken copy (the inbox's removed swipe doors): %s" % ("RED, " + ", ".join("%s %s" % (k, got.get(k)) for k in sorted(got) if k.startswith("J7.3/") and got[k] != "pass")
                                                                       if not bad else "NOT RED: green on %s" % bad))
        out["bad"] += bool(bad) or not any(got.get(k) in ("fail", "unjudged") for k in ("J7.3/archived-row-leaves",))
        keep_archive, sharedserver.ARCHIVE_DOOR = sharedserver.ARCHIVE_DOOR, "iphone-inbox.list.row.0.swipe-archive"
        try:
            gs = {c[0]: c[1] for c in shared_run(None)["cases"]}
        finally:
            sharedserver.ARCHIVE_DOOR = keep_archive
        green = [k for k, v in gs.items() if v == "pass"]
        print("door broken copy, shared drive (the removed archive door): %s" % ("RED on %d of %d" % (sum(v == "fail" for v in gs.values()), len(gs)) if not green else "NOT RED: green on %s" % green))
        out["bad"] += bool(green) or not gs
        # a normal run of J7 on the clean stand-in is the same journey: no mutant row missing, none stray
        print("through run_journey on the clean stand-in (fixture core; its not judged are the J7.5 cases that need the shared server): %s, %d steps, %d checks, %d failed, %d not judged, no mutant row for %s, stray rows %s"
              % (r["verdict"], r["steps"], r["checks"], r["failed"], r["unjudged"], r["no_mutant"], r["stray_mutant"]))
        out["bad"] += bool(r["no_mutant"]) or bool(r["stray_mutant"]) or r["failed"] != 0
    finally:
        for sv in servers:
            sv.close()
            shutil.rmtree(sv.dir, ignore_errors=True)
        shutil.rmtree(results_dir, ignore_errors=True)
        sharedserver.POLL_S, sharedserver.THREAD_EVERY_S, sharedserver.ADD_WAIT_S, sharedserver.LIST_WAIT_S, sharedserver.PROPAGATE_WAIT_S, sharedserver.SEND_WAIT_S = old_sleep_consts
        if old_instant is None:
            if "instant" in Ctl.__dict__:
                del Ctl.instant
        else:
            Ctl.instant = old_instant
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("%s selftest: %d checks, %d mutants, %d not red or missing" % (ID, len(labels), len(declared), out["bad"]))
    return 1 if out["bad"] else 0


# MUTANTS
# J7.1/notification-shown | the relay never pushes
# J7.1/notification-fields | the notification shows another sender, subject or account
# J7.1/arrival-s | the push waits for the next poll
# J7.1/actions-on-long-press | Archive and Reply are missing
# J7.1/fetched-to-phone | the notification arrives with no message stored
# J7.1/no-push-account-says-so | an account without push opens with no word about it
# J7.1/push-account-has-no-note | every account carries the no-push note (control for the line above)
# J7.2/arrives-by-control | a tap opens the app but not the thread
# J7.2/thread-is-the-arrival | the tap opens another thread
# J7.2/code-pill-shows-code | the pill shows no code or a wrong one
# J7.2/copied-label | no Copied confirmation
# J7.2/clipboard-is-the-code | the clipboard gets another string
# J7.2/marked-read | the thread is not marked read
# J7.2/copy-never-archives | copying archives the message
# J7.2/offline-body-says-so | offline shows a blank or stale body
# J7.2/online-body-has-text | the body stays "not downloaded yet" once online (control for the line above)
# J7.3/arrives-by-control | back leaves the thread open
# J7.3/rows-before | the list cannot be read (baseline reading)
# J7.3/archived-row-leaves | the archive swipe leaves the row
# J7.3/snoozed-row-leaves | the snooze swipe leaves the row
# J7.3/other-rows-stay | a swipe removes a neighbouring row too
# J7.3/archived-in-core | the row is hidden but not archived
# J7.3/snoozed-in-core | the row is hidden but not snoozed
# J7.3/undo-control-shows | no undo control
# J7.3/undo-entries-written | swipes write no undo entries
# J7.3/refused-row-comes-back | a refused archive drops the row anyway
# J7.3/refusal-names-the-account | the refusal shows no reason
# J7.4/arrives-by-control | the row does not open
# J7.4/reply-opens | Reply opens nothing (root round 12: the reply screen, was composer-opens)
# J7.4/from-address | the reply goes out from another account
# J7.4/model-downloads-with-progress | a missing speech model fails silently, no progress
# J7.4/dictated-text | dictation inserts nothing or other words
# J7.4/back-on-the-thread | Send leaves the reply screen up, nothing sent
# J7.4/signature-present | the signature is missing
# J7.4/undo-capsule | no capsule with Undo (root round 12, was undo-send-bar)
# J7.4/outbox-undoable | send writes no outbox entry in its undo window
# J7.4/outbox-sent-after-window | the reply never leaves the outbox
# J7.4/sent-card | the reply never reports sent (root round 12: the send's card, was sent-label)
# p6-1/five-posted | a mail of a posting kind arrives and no notice is posted
# p6-1/weights-by-kind | a notice carries another weight than its kind's
# p6-1/promotion-posts-none | a promotion posts a notice
# p6-2/done-written | Done from the notice not written
# p6-2/snooze-written | Snooze from the notice not written
# p6-2/app-never-opened | an act on the notice opens the app
# p6-3/reply-field-opens | Reply on the notice opens no field
# p6-3/reply-from-the-mails-account | the notice's reply goes out from another account
# p6-3/reply-words-kept | the notice's reply loses its words
# p6-3/reply-in-its-undo-window | the notice's reply has no undo window
# p6-4/opens-the-mail | the notice's tap opens nothing
# p6-4/the-mail-itself | the notice's tap opens another mail
# p6-5/code-copied | Copy on the code notice copies nothing
# p6-7/other-account-silent | a Focus is ignored: an account it leaves out notifies
# p6-7/allowed-account-notifies | a Focus silences the account it allows
# J7.5/mac-probe-works | the Mac rows probe is broken (control for the absence below)
# J7.5/archived-gone-on-mac | the iPhone archive does not sync to the Mac
# J7.5/reply-in-thread-on-mac | the reply is missing on the Mac
# J7.5/reply-text-on-mac | the Mac shows another body


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else 0)
