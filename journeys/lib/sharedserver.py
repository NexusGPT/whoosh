"""The Mac copy and the iPhone copy on the REAL core against ONE loopback mail server (item f3cafb91).

`WHOOSH_RIG_HIDDEN=1 sh scripts/iphone-rig.sh --with-mac --shared-server <Mac .app> <iPhone .app> -- <check>` starts checks/realcore_mailfake.py
(`--serve --act`: IMAP with MOVE, APPEND and IDLE, SMTP that keeps every message; 127.0.0.1 only), launches BOTH copies without `--fixture-core`
(`--rig-hidden`, `WHOOSH_CORE_PLAIN_LOOPBACK=1`, `WHOOSH_CORE_CHECK_SERVERS=<imap>:<smtp>`) and exports `WHOOSH_SHARED_SERVER=<imap>:<smtp>` to the check.
Without that variable nothing here runs and the callers say "not judged: no shared server".

drive(mac, phone, reply) does what a person would, in the order of J7.5 and the device-parity seam, and returns what both copies showed:
  1. the one seeded account is added on each copy through the Add account model (the same ids the real-core slices drive: mac-add-account.*), the Mac's
     first-start flow is read through with Enter, the phone leaves its welcome (journeys/lib/phonestart.py) now that it holds an account;
  2. both lists show the server's mail; the phone archives its first row; the Mac's list loses that mail by itself (the core's change subscription);
  3. the phone opens its (new) first row, replies on the reply screen (`iphone-reply`, root round 12) with the words, sends; the send's card on the thread
     says waiting, then sent; the undo window runs in real time (the clock verb is the fixture core's);
  4. the Mac opens the same mail (Enter on its first row) and reads its thread until the words are there.
Every step the app refuses, and every wait that runs out, is a FAIL that names the step: with the server up there is no "not judged".
"""
import imaplib
import importlib.util
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))          # journeys/: `lib` is a package, one Unreadable class for every caller
from lib.ctl import Unreadable  # noqa: E402
from lib import phonestart  # noqa: E402
from lib import pagedrawn  # noqa: E402

ENV = "WHOOSH_SHARED_SERVER"
WHY = ("no shared server: both copies on the real core against one loopback mail server needs `scripts/iphone-rig.sh --with-mac --shared-server` "
       "(it sets %s); without that flag the two copies each own a private fixture mailbox" % ENV)
A = "mac-add-account"
ADD_WAIT_S = 90          # realcore-check.DETECT_WAIT_S: every step of the add has its own timeout
LIST_WAIT_S = 90         # the first sync of the seeded mail
PROPAGATE_WAIT_S = 90    # an archive or a reply reaching the other copy: the server's IDLE tells it, the core re-reads
SEND_WAIT_S = 60         # the undo window (UNDO_SEND_DEFAULT_S, 10 s) plus the send
POLL_S = 1.0
THREAD_EVERY_S = 5.0     # the Mac's thread is opened again this often while the reply has not shown


def enabled():
    return bool(os.environ.get(ENV, "").strip())


def _norm(text):
    return re.sub(r"[^a-z0-9 ]", "", (text or "").lower()).strip()


def mailfake():
    spec = importlib.util.spec_from_file_location("realcore_mailfake", os.path.join(ROOT, "checks", "realcore_mailfake.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Failed(Exception):
    """A step that did not happen, in words naming it. The caller records it as a FAIL."""


def until(fn, secs, what, every=POLL_S):
    """The first truthy value of fn() within secs; Failed(what) otherwise. An Unreadable from fn counts as 'not yet' until the time is up."""
    end = time.time() + secs
    last = None
    while True:
        try:
            got = fn()
            if got:
                return got
            last = "answered %r" % (got,)
        except Unreadable as e:
            last = str(e)
        if time.time() >= end:
            raise Failed("%s (waited %ds; last: %s)" % (what, secs, last))
        time.sleep(every)


def step(label, fn):
    """Run one app action; an app that refuses it fails the drive, naming the step."""
    try:
        return fn()
    except Unreadable as e:
        raise Failed("%s: the app refused it: %s" % (label, e))


def rows(ctl, ax):
    try:
        return ctl.rows(ax)
    except Unreadable:
        return []


def add_account(ctl, who, address, password):
    """The Add account flow of the real-core slices (checks/realcore-check.py drive5), by the same ids. Idempotent: a copy that already lists an account keeps it."""
    have = rows(ctl, "mac-main.sidebar.accounts") if who == "mac" else rows(ctl, "iphone-mailboxes.accounts")
    if have:
        return "already added"
    # Root round 16c (integration 12, J7-shared dark: "phone: done: ... mac-add-account.done did nothing" three rounds running): on the real engine the phone
    # serves NO account rows (Sources/Features/MailboxesPhone/PhoneAccounts.swift `all`: `guard m.host.kind == .fixture else { return [] }`, the mailboxes
    # part's file), so the second theme's drive saw none and added the same account again, which the engine refuses. The phone's welcome reaches its
    # step 'done' only once it holds an account (round 7): that is this copy's own word that the account is there.
    if who == "phone" and phonestart.welcome_step(ctl) == phonestart.DONE:
        return "already added (the welcome is done)"
    step("%s: open Add account" % who, lambda: ctl.click(A + ".open"))
    step("%s: address field" % who, lambda: ctl.click(A + ".address"))
    step("%s: type the address" % who, lambda: ctl.type(address))
    step("%s: password field" % who, lambda: ctl.click(A + ".password"))
    step("%s: type the password" % who, lambda: ctl.type(password))
    step("%s: continue" % who, lambda: ctl.click(A + ".continue"))
    until(lambda: (rows(ctl, A + ".state") or [{}])[0].get("stage") not in (None, "detecting", "entry"), ADD_WAIT_S, "%s: the server was never detected" % who)
    step("%s: add" % who, lambda: ctl.click(A + ".add"))
    stage = until(lambda: (rows(ctl, A + ".state") or [{}])[0].get("stage") in ("added", "summary") and "ok", ADD_WAIT_S,
                  "%s: the account was never added (stage %r, error %r)" % (who, (rows(ctl, A + ".state") or [{}])[0].get("stage"), (rows(ctl, A + ".error") or [{}])[0].get("text")))
    step("%s: done" % who, lambda: ctl.click(A + ".done"))
    return stage


def server_reply_folders(text, address, password, env=None):
    """Root round 16c: where the shared server holds a message with these words, folder -> count, read by IMAP as a third party (the account's own
    login, read-only EXAMINE, BODY.PEEK so nothing is marked read). 'unreadable: <why>' when the server cannot be read. It tells a reply that never
    reached the server from one the Mac did not show."""
    raw = (env or os.environ).get(ENV, "")
    try:
        imap_port = int(raw.split(":")[0])
        box = imaplib.IMAP4("127.0.0.1", imap_port, timeout=10)
    except Exception as e:   # noqa: BLE001  the evidence says why it could not be read, never raises
        return "unreadable: %s %s" % (type(e).__name__, e)
    found = {}
    try:
        box.login(address, password)
        typ, names = box.list()
        for n in names or []:
            folder = n.decode("utf-8", "replace").rsplit(' "/" ', 1)[-1].strip().strip('"')
            if box.select('"%s"' % folder, readonly=True)[0] != "OK":
                continue
            typ, data = box.uid("SEARCH", None, "ALL")
            uids = (data[0] or b"").split() if data else []
            hits = 0
            for u in uids:
                typ, msg = box.uid("FETCH", u, "(BODY.PEEK[])")
                body = b"".join(x[1] for x in msg or [] if isinstance(x, tuple)).decode("utf-8", "replace")
                hits += _norm(text) in _norm(body)
            found[folder] = hits
        return found
    except Exception as e:   # noqa: BLE001
        return "unreadable: %s %s (read so far %s)" % (type(e).__name__, e, found)
    finally:
        try:
            box.logout()
        except Exception:   # noqa: BLE001
            pass


def read_first_start(mac):
    """The Mac's first launch shows the first-start flow over the inbox and swallows the mail keys: read through it with Enter (as realcore-check does)."""
    for _ in range(10):
        st = rows(mac, "mac-first-start.state")
        if not (st and st[0].get("active")):
            return
        step("mac: first-start Enter", lambda: mac.key("Enter"))
        time.sleep(0.5)
    time.sleep(1.5)


# Root round 14: the archive is the swipes part's act (Sources/Features/SwipesPhone/SwipesPhoneFeature.swift:41, `iphone-inbox.list.row.<i>.swipe.<slot>`);
# the short right swipe is Done by default. The inbox's test door `iphone-inbox.list.row.0.swipe-archive` is gone ("nothing to click").
ARCHIVE_DOOR = "iphone-inbox.list.row.0.swipe.right-short"


def subjects(ctl, ax):
    return [r.get("subject") for r in rows(ctl, ax)]


def send_ended(phone):
    """Root round 12: the reply is its own screen and its send is the quick reply's (QuickReplyModel under ReplyPhone), not the composer's. After Send
    the phone is back on the thread, where the send's card (`iphone-reply.cards`, ReplyPhoneProbe.cards: the engine's state for the entry, read by its
    outbox id, ThreadCardsModel.outgoing) says waiting, then sent. "sent" once the newest card says so; a card that says failed is a FAIL at once,
    with the card's own words. None = still waiting."""
    cards = rows(phone, "iphone-reply.cards")
    last = cards[-1] if cards else {}
    if last.get("state") == "failed":
        raise Failed("phone: the reply's send failed on its card: %r (%r)" % (last.get("sentence"), last.get("engine_words")))
    return "sent" if last.get("state") == "sent" else None


def sent_state(ctl):
    """Root round 16h: what the copy's engine holds of its account's Sent folder (`core state sync/<account>/folder/sent`, engine sync_state.rs):
    folder, stored, highest_mod_seq, idle. A copy that serves no such path (the test engine, an older build) answers in words, never a failure."""
    try:
        ids = ctl.core("account/order")
        ids = json.loads(ids) if isinstance(ids, str) else ids
        if not ids:
            return "no account"
        v = ctl.core("sync/%s/folder/sent" % ids[0])
        return json.loads(v) if isinstance(v, str) else v
    except Exception as e:   # noqa: BLE001 - evidence only
        return "not served (%s)" % str(e)[:80]


def drive(mac, phone, reply, waits=None, server=None):
    """Returns {"gone_on_mac": bool, "archived": subject, "reply_in_thread": bool, "reply_note": why it is False when the Mac could not open the thread, "thread_texts": [..], "accounts": {"mac": [[name, colour]], "iphone": [[name, colour]]}}.
    Raises Failed naming the step that did not happen."""
    w = dict(add=ADD_WAIT_S, lists=LIST_WAIT_S, propagate=PROPAGATE_WAIT_S, send=SEND_WAIT_S)
    w.update(waits or {})
    fake = mailfake()
    out = {}
    add_account(mac, "mac", fake.ADDRESS, fake.PASSWORD)
    read_first_start(mac)
    add_account(phone, "phone", fake.ADDRESS, fake.PASSWORD)
    # root round 10: the Add account doors on the phone write the screen word (AddAccountFeature.swift:44, AddAccountActions.swift:98 `mac-main`) and the welcome
    # takes the typed code only under its own word (WelcomePhoneFeature.swift:22, 25): the word here and the refused steps go in the stop line below
    try:
        added_word = phone.uistate().get("surface")
    except Unreadable as e:
        added_word = "unreadable: %s" % e
    left = step("phone: leave the welcome", lambda: phonestart.leave_welcome(phone))
    # Left = the welcome's OWN step row says 'done' (root round 7): never a screen word, which the Mac's first-start flow once wrote over the welcome.
    # A phone still on its welcome is a stop, named with its step, its scans, the screen word and the remedy.
    until(lambda: phonestart.welcome_step(phone) == phonestart.DONE, 15,
          "phone: the welcome never reached its step 'done' after the account was added (step %r, scans %r, screen word %r, screen word right after the phone's "
          "Add account %r, refused: %s, Mac first-start on the phone %r); remedy: %s"
          % (phonestart.welcome_step(phone), phonestart.welcome_scans(phone), left, added_word, "; ".join(phonestart.REFUSED) or "none",
             (rows(phone, "mac-first-start.state") or [{}])[0].get("active"), phonestart.REMEDY))
    until(lambda: len(subjects(mac, "mac-main.list")) >= 2, w["lists"], "mac: the server's mail never reached the Mac's list")
    until(lambda: len(subjects(phone, "iphone-inbox.list")) >= 2, w["lists"], "phone: the server's mail never reached the phone's list")
    tab = lambda ctl, ax, f: [[r.get("name"), r.get(f)] for r in rows(ctl, ax)]
    out["accounts"] = {"mac": tab(mac, "mac-main.sidebar.accounts", "colour"), "iphone": tab(phone, "iphone-mailboxes.accounts", "mark_colour")}
    mac_before = subjects(mac, "mac-main.list")
    archived = (subjects(phone, "iphone-inbox.list") or [None])[0]
    out["archived"] = archived
    if archived not in mac_before:
        raise Failed("the control failed: the phone's first mail %r is not in the Mac's list %r before the archive" % (archived, mac_before))
    step("phone: archive row 0", lambda: phone.click(ARCHIVE_DOOR))
    until(lambda: archived not in subjects(phone, "iphone-inbox.list"), 15, "phone: the archived mail %r is still in the phone's list" % archived)
    try:
        until(lambda: archived not in subjects(mac, "mac-main.list"), w["propagate"], "mac: the archived mail %r is still in the Mac's list" % archived)
        out["gone_on_mac"] = True
    except Failed:
        out["gone_on_mac"] = False
    # the reply: the phone's first row now is the mail the Mac's first row is
    replied = until(lambda: (subjects(phone, "iphone-inbox.list") or [None])[0], 15, "phone: no mail left to reply to")
    step("phone: open row 0", lambda: phone.click("iphone-inbox.list.row.0"))
    until(lambda: phone.uistate().get("surface") == "iphone-thread", 15, "phone: the thread did not open")
    until(lambda: pagedrawn.drawn(phone, "iphone-thread"), 5, "phone: the thread is named but not drawn (iphone-root.stack %s)" % pagedrawn.stack_rows(phone))   # root round 16j
    # root round 12: the open mail's Reply arrives on the reply screen (`iphone-reply`), the door and the waits of checks/replyphone-check.py
    step("phone: reply", lambda: phone.click("iphone-thread.reply"))
    until(lambda: phone.uistate().get("surface") == "iphone-reply", 20, "phone: the reply screen did not open")
    until(lambda: pagedrawn.drawn(phone, "iphone-reply"), 5, "phone: the reply screen is named but not drawn (iphone-root.stack %s)" % pagedrawn.stack_rows(phone))
    if (rows(phone, "iphone-reply.state") or [{}])[0].get("ai_mark"):   # a live AI draft opens with the reply: the words sent are the drive's
        step("phone: discard the AI draft", lambda: phone.click("iphone-reply.ai.discard"))
        until(lambda: not (rows(phone, "iphone-reply.state") or [{}])[0].get("ai_mark"), 10, "phone: the AI draft was not discarded")
    step("phone: type the reply", lambda: phone.type(reply))
    until(lambda: _norm(reply) in _norm((rows(phone, "iphone-reply.state") or [{}])[0].get("text")), 10, "phone: the typed words are not in the reply")
    step("phone: send", lambda: phone.click("iphone-reply.key.act"))
    until(lambda: phone.uistate().get("surface") == "iphone-thread", 15, "phone: Send left the reply screen up")
    out["send_end"] = until(lambda: send_ended(phone), w["send"], "phone: the send's card never said sent")
    # Root round 16c: the server's own record of the reply, read once the phone says sent (a third-party read, never through either app)
    out["mac_sent_before"] = sent_state(mac)   # the Mac's Sent folder before its wait for the reply (taken once the phone says sent)
    out["server"] = (server or (lambda words: server_reply_folders(words, fake.ADDRESS, fake.PASSWORD)))(reply)
    top = until(lambda: (subjects(mac, "mac-main.list") or [None])[0], 15, "mac: no first row")
    out["replied"] = replied
    if top != replied:
        out["reply_in_thread"], out["thread_texts"] = False, []
        out["reply_note"] = "the Mac's first row is %r, not %r, the mail the phone replied to (its archive did not reach the Mac: the Mac cannot open the same thread)" % (top, replied)
        return out
    texts, thread_rows = [], []

    def read_thread():
        try:
            mac.key("Escape")
        except Unreadable:
            pass
        step("mac: open the first row", lambda: mac.key("Enter"))
        time.sleep(0.8)
        got = rows(mac, "mac-main.reader.thread")
        texts[:] = [r.get("text", "") for r in got]
        # 20 Nov (lead): the evidence for J7.5's last red: each row's place, fold, body state and first words (ReaderProbe `mac-main.reader.thread`),
        # so the round's log shows where the phone's reply landed in the Mac's thread (an earlier folded entry, or the open one)
        thread_rows[:] = [(r.get("index"), r.get("folded"), r.get("body_state"), (r.get("text") or "")[:40]) for r in got]
        return any(_norm(reply) in _norm(t) for t in texts)

    try:
        until(read_thread, w["propagate"], "mac: the reply %r is not in the Mac's thread" % reply, every=THREAD_EVERY_S)
        out["reply_in_thread"] = True
    except Failed:
        out["reply_in_thread"] = False
        on_server = out["server"] if isinstance(out["server"], dict) else {}
        where = sorted(f for f, n in on_server.items() if n)
        out["reply_note"] = ("the server holds the reply in %s, but the Mac's thread does not show it (thread texts: %r)" % (where, [t[:60] for t in texts])
                             if where else "the reply is on NO folder of the server (%s): the phone's send never reached it, or was not saved to Sent"
                             % (out["server"],))
    out["thread_texts"] = texts
    out["thread_rows"] = list(thread_rows)
    out["mac_sent_after"] = sent_state(mac)    # and after it: a stored count that did not move means the Mac never fetched its Sent folder
    print("shared drive: the Mac's Sent folder before the wait %s, after it %s" % (out["mac_sent_before"], out["mac_sent_after"]))
    # one evidence line in the round's log, whatever the verdict (the journeys print only True or False)
    print("shared drive: reply %r: on the server %s; in the Mac's thread %s%s; thread rows (index, folded, body_state, first 40) %r"
          % (reply, out["server"], out["reply_in_thread"], ("; " + out["reply_note"]) if out.get("reply_note") else "", out["thread_rows"]))
    return out


# ---------------------------------------------------------------------------------------------- --selftest: two stand-in copies and one stand-in server
class _World:
    """One mailbox both stand-ins read: what the server holds. `mutant` breaks one thing."""
    def __init__(self, mutant=None):
        self.mutant = mutant
        self.subjects = ["Check message %d" % n for n in range(6, 0, -1)]
        self.archived, self.reply = set(), None      # (subject, text) once the phone has sent
        self.t_archive = self.t_send = None
        # root round 11: the engine's outbox, as core/crates/engine/src/outbox_tick.rs keeps it. An entry leaves the open list at its first tick
        # at or after `until` (outbox run_due: now >= until_ms), its sent copy is named `sent-<outbox id>` (join_sent), and `send_state` answers
        # sent or cancelled by the entry's id (none for an unknown id). Mutant "kind-test-engine": the copy named by the DRAFT id, as the test
        # engine did before round 11 (FixtureLabels.swift Sent rows), which is what let the old composer pass.
        self.entry, self.sent_rows = None, []
        self.window_s, self.tick_s = 0.2, 0.05

    def queue(self, draft_id):
        now = time.time()
        self.entry = {"id": "mac-%s-%d-1" % (draft_id, int(now * 1000)), "draft": draft_id, "until": now + self.window_s, "state": "queued"}
        return self.entry["id"]

    def tick(self):
        e = self.entry
        if e and e["state"] == "queued" and time.time() >= e["until"] + self.tick_s:
            e["state"] = "sent"
            self.sent_rows.append(e["draft"] if "kind-test-engine" in (self.mutant or "") else "sent-" + e["id"])

    def open_ids(self):
        self.tick()
        return [self.entry["id"]] if self.entry and self.entry["state"] == "queued" else []

    def send_state(self, oid):
        """The engine's `outbox/<id>/send_state` word; none for an unknown id."""
        self.tick()
        if not self.entry or self.entry["id"] != oid:
            return None
        return self.entry["state"]


# the welcome's leave path before the quick start's round 9 (it scanned the Mac's code); kept to prove an own scan now stops on screen 6
OLD_SCAN_FLOW = [("click", "iphone-welcome.skip"), ("click", "iphone-welcome.scan"), ("type", "fixture:valid"), ("click", "iphone-welcome.continue"),
                 ("click", "iphone-welcome.continue"), ("click", "iphone-welcome.continue"), ("click", "iphone-welcome.not-now")]
OLD_SCAN_RESUME = {"first": 0, "search": 0, "swipes": 0, "labels": 0, "privacy": 0, "account": 1, "refused": 1, "empty": 1, "scanning": 2, "arriving": 3,
                   "ai": 4, "replies": 5, "notify": 6}


class _Copy:
    def __init__(self, world, who):
        self.w, self.who = world, who
        self.stage, self.added, self.t_added, self.open_thread, self.surface = None, False, None, False, "iphone-welcome-accounts" if who == "phone" else "mac-main"
        self.typed, self.reply_open, self.sent_at, self.row0_thread = [], False, None, None
        self.outbox_id = None
        self.step, self.scans, self.before_sheet, self.transfer_open = "first", 0, None, False
        if who == "phone" and world.mutant == "first-start-on-phone":   # today's bug (root round 7): the Mac's flow opens on the phone and takes the word
            self.surface = "mac-main"

    # the journeys.lib.ctl.Ctl surface
    def click(self, ax):
        w = self.w
        if w.mutant == "phone-refuses-archive" and self.who == "phone" and ax == ARCHIVE_DOOR:
            raise Unreadable("%s did nothing" % ax)
        if ax == A + ".done" and self.added:   # as the real engine (round 16c): the same address added a second time is refused, so its done does nothing
            raise Unreadable("click ('%s',): %s did nothing" % (ax, ax))
        if w.mutant == "phone-add-refused" and self.who == "phone" and ax == A + ".open":
            raise Unreadable("%s did nothing" % ax)
        if ax.startswith(A + "."):   # as the app: every sheet door writes the sheet's word, keeping the one it found (AddAccountFeature.swift go, round 10c)
            if self.surface != A: self.before_sheet = self.surface
            self.surface = A
        if ax == A + ".open": self.stage = "entry"
        elif ax == A + ".continue": self.stage = "ready"
        elif ax == A + ".add": self.stage = "added"
        elif ax == A + ".done":
            self.added, self.t_added = True, time.time()
            # the close (AddAccountActions.swift close()): round 10c puts back the word the sheet found; before it, the phone got the Mac's word
            self.surface = "mac-main" if (self.who == "phone" and w.mutant == "add-writes-mac-main") else self.before_sheet
        elif self.who == "phone" and ax in ("iphone-welcome.test-transfer-on", "iphone-welcome.test-transfer-off"):
            self.transfer_open = ax.endswith("-on")   # a test copy opens screen 6a by its door (WelcomeTransfer.testOpen, quick start round 9)
        elif self.who == "phone" and ax.startswith("iphone-welcome."):
            self._welcome_click(ax)
        elif ax == "iphone-inbox.list.row.0.swipe.right-short":   # Done, the short right swipe's default (SwipeSettings.standard): the archive
            w.archived.add(self.listed()[0]); w.t_archive = time.time()
        elif ax.startswith("iphone-inbox.list.row.") and ax.split(".")[-1] in ("swipe-archive", "swipe-snooze"):
            raise Unreadable("click ('%s',): nothing to click" % ax)   # as the app since the inbox removed its test doors (root round 14)
        elif ax == "iphone-inbox.list.row.0": self.surface = "iphone-thread"; self.row0_thread = self.listed()[0]
        elif ax == "iphone-thread.reply": self.reply_open, self.surface, self.typed = True, "iphone-reply", []
        elif ax == "iphone-reply.key.act":   # the reply's Send: the quick reply queues the entry, the screen goes back to the thread
            w.t_send = time.time()
            subj = self.row0_thread if w.mutant != "reply-in-wrong-thread" else "Check message 99"
            w.reply = (subj, " ".join(self.typed))
            self.outbox_id = w.queue("draft-quick-%d" % int(w.t_send * 1000))
            self.reply_open, self.surface = False, "iphone-thread"
        return {"ok": True}

    # the welcome's controls per step (WelcomePhoneSteps.swift WelcomeControls.of): a control the step does not draw refuses the click
    WELCOME_CONTROLS = {
        "first": ("skip", "continue"),
        "search": ("back", "skip", "continue"), "swipes": ("back", "skip", "continue"), "labels": ("back", "skip", "continue"),
        "privacy": ("back", "skip", "continue"), "ai": ("back", "skip", "continue"), "replies": ("back", "skip", "continue"),
        "account": ("add.address", "add.password", "add.continue", "add.manual", "scan", "back", "skip"),
        "scanning": ("cancel", "no-mac"), "refused": ("scan-again", "no-mac"), "arriving": ("continue",),
        "notify": ("back", "not-now", "allow"), "empty": ("add-account",), "done": (),
    }
    NEXT = {"first": "search", "search": "swipes", "swipes": "labels", "labels": "privacy", "privacy": "account", "arriving": "ai", "ai": "replies",
            "replies": "notify"}

    def _welcome_click(self, ax):
        """As the app since the quick start's round 9 (WelcomePhoneFeature.swift `on`, WelcomePhoneFlow.swift, WelcomeAddFlow.submit): a drawn control
        answers ok even when its act changes nothing; the scan row opens screen 6a only on a test copy that opened the route by its door."""
        w, name = self.w, ax[len("iphone-welcome."):]
        if name not in self.WELCOME_CONTROLS.get(self.step, ()):
            raise Unreadable("click ('%s',): %s did nothing" % (ax, ax))
        if name == "skip":
            self.step = {"account": "empty", "ai": "replies", "replies": "notify"}.get(self.step, "account" if self.step in self.NEXT else self.step)
        elif name == "continue":
            self.step = self.NEXT.get(self.step, self.step)
        elif name == "add.continue":   # nothing typed and an account already in the engine: step 7 (WelcomeAddFlow.submit)
            if self.added and w.mutant != "add-continue-ignores-account": self.step = "ai"
        elif name == "scan":           # "Coming soon": no 6a, no camera, unless the test door opened the route
            if self.transfer_open or w.mutant == "scan-opens-6a": self.step = "scanning"
        elif name == "cancel":
            self.step = "account"
        elif name == "not-now":
            if w.mutant != "phone-stuck-on-welcome": self.step, self.surface = "done", "iphone-inbox"

    def type(self, text):
        # the code reaches the welcome only while the welcome holds the word (WelcomePhoneFeature.typeText: hasFocus), as on the app
        if self.who == "phone" and self.step == "scanning" and text == "fixture:valid":
            if self.surface != "iphone-welcome-accounts":   # as the app: no feature takes it, the verb still answers ok, the scans stay 0
                self.typed.append(text)
                return
            self.step, self.scans = "arriving", self.scans + 1
            return
        self.typed.append(text)

    def key(self, chord):
        if chord == "Enter" and self.who == "mac": self.open_thread = True
        if chord == "Escape" and self.who == "mac": self.open_thread = False

    def uistate(self):
        return {"surface": self.surface}

    def measure(self, ax):
        """Root round 16q: the page mark of the screen on top (PhoneRootStack's PhoneStackMark): a stand-in draws each pushed screen at once."""
        if ax == "iphone-root.page." + self.surface:
            return {"frame": {"x": 0.0, "y": 0.0, "w": 402.0, "h": 874.0}}
        raise Unreadable("measure ('%s',): no measurement at %s" % (ax, ax))

    def core(self, path):
        """Root round 16h: the real engine's account order and its Sent folder state (sync_state.rs), on the Mac stand-in only."""
        if self.who != "mac":
            raise Unreadable("core ('state', %r): no core value at %s" % (path, path))
        if path == "account/order":
            return '["acc-1"]'
        if path == "sync/acc-1/folder/sent":
            fetched = self.w.reply is not None and self.w.mutant not in ("mac-never-fetches-sent", "reply-never-sent")
            return '{"folder":"Sent","stored":%d,"highest_mod_seq":null,"idle":false}' % (1 if fetched else 0)
        raise Unreadable("core ('state', %r): no core value at %s" % (path, path))

    def card_state(self):
        """The send's card (ThreadCardsModel.outgoing): the engine's state for the entry by its outbox id. Mutant "reply-card-stuck": the card keeps
        its first state (waiting) after the engine has sent the entry."""
        w = self.w
        if self.outbox_id in w.open_ids():
            return "waiting"
        if w.mutant == "reply-card-stuck":
            return "waiting"
        if w.mutant == "reply-send-refused":
            return "failed"
        return {"sent": "sent"}.get(w.send_state(self.outbox_id))

    def close(self):
        pass

    def listed(self):
        w = self.w
        out = [s for s in w.subjects if s not in w.archived]
        if self.who == "mac" and w.mutant == "archive-not-propagated":
            out = list(w.subjects)
        if self.who == "mac" and w.t_archive and time.time() - w.t_archive < 0.3:
            out = list(w.subjects)
        return out

    def rows(self, ax):
        w = self.w
        if ax == "iphone-mailboxes.accounts" and w.mutant == "phone-rows-empty":   # as the phone on the real engine today (PhoneAccounts.all: test engine only)
            return []
        if ax in ("mac-main.sidebar.accounts", "iphone-mailboxes.accounts"):
            return [{"name": "owner", "colour": "#2F6FED", "mark_colour": "#2F6FED"}] if self.added else []
        if ax == A + ".state": return [{"stage": self.stage}] if self.stage else []
        if ax == A + ".error": return [{"text": ""}]
        if ax == "mac-first-start.state": return [{"active": self.who == "phone" and w.mutant == "first-start-on-phone"}]
        if ax == "iphone-welcome.step" and self.who == "phone": return [{"step": self.step, "scans": self.scans}]
        if not self.added or time.time() - self.t_added < 0.2:
            return []
        if ax in ("mac-main.list", "iphone-inbox.list"):
            return [{"subject": s, "id": s} for s in self.listed()]
        if ax == "iphone-reply.state":
            return [{"surface": self.surface, "phase": "editing", "text": " ".join(self.typed), "ai_mark": ""}] if self.reply_open else []
        if ax == "iphone-reply.cards" and self.outbox_id and self.surface == "iphone-thread":
            st = self.card_state()
            row = {"id": self.outbox_id, "state": st, "text": w.reply[1] if w.reply else ""}
            if st == "failed":
                row.update(sentence="Not sent", engine_words="the server refused it")
            return [row] if st else []
        if ax == "mac-main.reader.thread" and self.open_thread:
            top = self.listed()[0]
            rows = [{"index": 0, "folded": False, "body_state": "downloaded", "text": "Body of " + top}]
            if w.reply and w.mutant not in ("reply-not-propagated", "reply-never-sent", "mac-never-fetches-sent") and w.reply[0] == top and time.time() - w.t_send > 0.4:
                rows.insert(0, {"index": 0, "folded": True, "body_state": "preview", "text": w.reply[1]})   # the reader puts the opened row last
                rows[1]["index"] = 1
            return rows
        return []


def _selftest():
    global POLL_S, THREAD_EVERY_S
    POLL_S, THREAD_EVERY_S = 0.05, 0.1
    waits = dict(add=3, lists=3, propagate=2, send=3)
    n = bad = 0
    def ok(name, cond):
        nonlocal n, bad
        n += 1; bad += not cond
        print(("PASS " if cond else "FAIL ") + name)
    def stand_in_server(w):
        return lambda words: {"INBOX": 0, "Sent": 1 if (w.reply and _norm(words) in _norm(w.reply[1]) and w.mutant != "reply-never-sent") else 0}

    def run(mutant=None):
        w = _World(mutant)
        try:
            return drive(_Copy(w, "mac"), _Copy(w, "phone"), "seam parity reply", waits, server=stand_in_server(w)), None
        except Failed as e:
            return None, str(e)
    import contextlib
    import io
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        r, why = run()
    line = [l for l in printed.getvalue().splitlines() if l.startswith("shared drive: reply ")]
    ok("the evidence line carries each thread row's index, fold, body state and first words (%s)" % (line[-1][-160:] if line else "no line"),
       bool(line) and "thread rows (index, folded, body_state, first 40) [(0, True, 'preview'," in line[-1] and bool(r) and r.get("thread_rows"))
    ok("clean: the archive is gone on the Mac and the reply is in the Mac's thread (%s)" % (why or "no failure"), bool(r) and r["gone_on_mac"] is True and r["reply_in_thread"] is True and r["archived"] == "Check message 6")
    ok("clean: both copies list the account with the same name and colour", bool(r) and r["accounts"]["mac"] == r["accounts"]["iphone"] and len(r["accounts"]["mac"]) == 1)
    r, why = run("archive-not-propagated")
    ok("broken copy: the archive never reaches the server's other reader -> gone_on_mac False", bool(r) and r["gone_on_mac"] is False)
    r, why = run("reply-not-propagated")
    ok("broken copy: the reply never reaches the Mac -> reply_in_thread False", bool(r) and r["reply_in_thread"] is False)
    r, why = run("reply-in-wrong-thread")
    ok("broken copy: the reply lands in another thread -> reply_in_thread False", bool(r) and r["reply_in_thread"] is False)
    r, why = run("reply-not-propagated")
    ok("round 16c: the reply on the server but not on the Mac is said so (the note names the server's folder)",
       bool(r) and "the server holds the reply in ['Sent']" in (r.get("reply_note") or ""))
    r, why = run("reply-never-sent")
    ok("round 16c, broken copy: a reply the server never got is said so, not blamed on the Mac",
       bool(r) and r["reply_in_thread"] is False and "the reply is on NO folder of the server" in (r.get("reply_note") or ""))
    # round 16c: the second theme reuses the same two copies; on the real engine the phone serves no account rows (mutant phone-rows-empty)
    w2 = _World("phone-rows-empty")
    mac2, phone2 = _Copy(w2, "mac"), _Copy(w2, "phone")
    try:
        drive(mac2, phone2, "first theme reply", waits, server=stand_in_server(w2))
        r2, why2 = drive(mac2, phone2, "second theme reply", waits, server=stand_in_server(w2)), None
    except Failed as e:
        r2, why2 = None, str(e)
    ok("round 16c: the second drive on the same copies adds no account again when the phone serves no account rows (%s)" % (why2 or "no failure"),
       r2 is not None and "did nothing" not in (why2 or ""))
    saved_step = phonestart.welcome_step
    phonestart.welcome_step = lambda ctl: "first"   # broken copy: the phone's welcome step not read (the drive before round 16c)
    try:
        w3 = _World("phone-rows-empty")
        mac3, phone3 = _Copy(w3, "mac"), _Copy(w3, "phone")
        try:
            drive(mac3, phone3, "first theme reply", waits, server=stand_in_server(w3))
        except Failed:
            pass
        try:
            drive(mac3, phone3, "second theme reply", waits, server=stand_in_server(w3)); why3 = None
        except Failed as e:
            why3 = str(e)
    finally:
        phonestart.welcome_step = saved_step
    ok("round 16c, broken copy: without the welcome's word the second drive adds the account again and the phone refuses its done (%s)" % why3,
       "did nothing" in (why3 or ""))
    r, why = run()
    ok("round 16h: the drive reads the Mac's Sent folder before and after its wait (%s, %s)" % (r and r.get("mac_sent_before"), r and r.get("mac_sent_after")),
       bool(r) and isinstance(r.get("mac_sent_after"), dict) and r["mac_sent_after"].get("stored") == 1)
    r, why = run("mac-never-fetches-sent")
    ok("round 16h, broken copy: a Mac that never fetches its Sent folder reads stored 0 after the wait, in the evidence line (%s)" % (r and r.get("mac_sent_after")),
       bool(r) and isinstance(r.get("mac_sent_after"), dict) and r["mac_sent_after"].get("stored") == 0)
    r, why = run("phone-refuses-archive")
    ok("a refused archive is a FAIL naming the step, never not judged", r is None and "phone: archive row 0: the app refused it" in (why or ""))
    global ARCHIVE_DOOR
    keep_door, ARCHIVE_DOOR = ARCHIVE_DOOR, "iphone-inbox.list.row.0.swipe-archive"   # broken copy: the drive before round 14 (the removed door)
    try:
        r, why = run()
    finally:
        ARCHIVE_DOOR = keep_door
    ok("round 14, broken copy: the drive on the inbox's removed door -> a FAIL naming the archive step and 'nothing to click', never green or not judged",
       r is None and "phone: archive row 0" in (why or "") and "nothing to click" in (why or ""))
    r, why = run("phone-add-refused")
    ok("a refused Add account on the phone is a FAIL naming the step", r is None and "phone: open Add account: the app refused it" in (why or ""))
    r, why = run("phone-stuck-on-welcome")
    ok("a phone that cannot leave its welcome is a FAIL naming its step and the remedy", r is None and "step 'notify'" in (why or "") and "remedy:" in (why or ""))
    # quick start round 9 (lane/quickstart f683b5793): the scan row is "Coming soon", the leave types no code, so a screen word left by another door
    # no longer stops it (round 7 and round 10c's faults stopped a leave that typed the code); the word is still served and named in a stop line
    r, why = run("first-start-on-phone")
    ok("round 9: with the Mac's first-start word on the phone the leave, which types nothing, still reaches done (%s)" % (why or "no failure"), bool(r))
    r, why = run()
    ok("round 10c, the sheet's close puts back the phone's word: the welcome reaches done and the drive goes on (%s)" % (why or "no failure"), bool(r))
    r, why = run("add-writes-mac-main")
    ok("round 9: with mac-main written after the phone's add the leave still reaches done (%s)" % (why or "no failure"), bool(r))
    w9 = _World()
    phone9 = _Copy(w9, "phone")
    try:
        drive(_Copy(w9, "mac"), phone9, "round 9 reply", waits, server=stand_in_server(w9)); why9 = None
    except Failed as e:
        why9 = str(e)
    ok("round 9, clean: the leave by the quick start's path (Skip, screen 6's Continue, Continue, Continue, Not now) ends on done with no scan (%s)"
       % (why9 or "no failure"), why9 is None and phone9.step == "done" and phone9.scans == 0)
    r, why = run("add-continue-ignores-account")
    ok("round 9, broken copy: screen 6's Continue does not go on with the account in the engine -> a FAIL naming step 'account' and the remedy",
       r is None and "step 'account'" in (why or "") and "remedy:" in (why or ""))
    def own_scan(mutant=None):
        saved_flow, saved_resume = phonestart.FLOW, phonestart.RESUME
        phonestart.FLOW, phonestart.RESUME = OLD_SCAN_FLOW, OLD_SCAN_RESUME
        try:
            return run(mutant)
        finally:
            phonestart.FLOW, phonestart.RESUME = saved_flow, saved_resume
    r, why = own_scan()
    ok("round 9: a leave that scans on its own (the path before round 9) stops on screen 6 -> a FAIL naming step 'account' and the scan's refused code",
       r is None and "step 'account'" in (why or "") and "type fixture:valid: no taker" in (why or ""))
    r, why = own_scan("scan-opens-6a")
    ok("round 9, broken copy of the app: a scan row that still opens 6a lets that path through (the case above judges the route)", bool(r))
    r, why = run()
    ok("round 12, clean: the reply screen's send ends on its card saying sent, the engine's state for the entry (%s)" % (why or "no failure"),
       bool(r) and r["send_end"] == "sent")
    r, why = run("reply-card-stuck")
    ok("round 12, broken copy: the card never leaves waiting after the engine sent the entry -> a FAIL naming the card", r is None and "card never said sent" in (why or ""))
    r, why = run("reply-send-refused")
    ok("round 12, broken copy: the send fails -> a FAIL at once with the card's words", r is None and "failed on its card" in (why or ""))
    r, why = run("kind-test-engine")
    ok("round 12: the card ends on sent whatever name the engine gives its sent copy (a kind test engine names it by the draft id)", bool(r) and r["send_end"] == "sent")
    keep = phonestart.leave_welcome
    phonestart.leave_welcome = lambda ctl, secs=3.0: ctl.uistate().get("surface")   # broken copy: the leave step skipped
    try:
        r, why = run()
    finally:
        phonestart.leave_welcome = keep
    ok("broken copy: the leave step skipped -> a FAIL naming the welcome's first step and the remedy", r is None and "step 'first'" in (why or "") and "remedy:" in (why or ""))
    saved = os.environ.pop(ENV, None)
    ok("without the variable the shared server is not enabled", enabled() is False)
    os.environ[ENV] = "1:2"
    ok("with the variable it is", enabled() is True)
    if saved is None: os.environ.pop(ENV, None)
    else: os.environ[ENV] = saved
    print("selftest: %d cases, %d failed" % (n, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(_selftest() if "--selftest" in sys.argv else 2)
