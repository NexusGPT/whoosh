#!/usr/bin/env python3
"""Thread (iPhone): open, code pill, copy, read flag, offline, back, the note, every control once (docs/JOURNEYS.md J7.2, J7.3, J8.4; C-J7.2).

Drives the RUNNING iPhone app in the simulator over the control socket ($WHOOSH_SOCKET_DIR, docs/CONTROL-SOCKET.md)
through journeys/lib, the same harness as checks/parity/par-inboxphone.py. Expected values come from
docs/design/fixtures/mac-main-sample.json, fixtures/tests-j7.json and the journey words, never from a built screen.
iPhone ax ids follow `<surface>.<region>[.<element>...][.<index>]`; the screen registers them (Sources/Features/ThreadPhone/).
Run: sh scripts/launch-one.sh <iphone-bundle> -- --fixture-core sh -c 'WHOOSH_SOCKET_DIR="$D" python3 checks/threadphone-check.py'
     python3 checks/threadphone-check.py --selftest     the cases against a stand-in socket, then one mutant per case: each must go red
Prints the MUTANTS table then 'N checks, F failed, U not judged'; exit 1 when F > 0 or U > 0 (a check that could not run is not green).
`fixture offline on|off` is served (Sources/ControlSocket/FixtureVerbs.swift:184); the step threadphone-offline uses it.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.harness import run_journey, Journey, declared_mutants              # noqa: E402
from lib.ctl import Unreadable                                              # noqa: E402
from lib.fixture import FX, ROWS, ACCOUNT, MSG, FLOW_EXAMPLE, write_arrival  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "checks", "iphone", "lib"))
from openmail_waits import (SETTLE_CEILING_S, SETTLE_DOOR, clock_of, bound_of, frame_row, press_wait,  # noqa: E402
                            page_at_rest, rested, app_facts, decorate, install_waits, NeverFinished, composer_way_out)
import openmail_waits  # noqa: E402   unit C9: the take (arm_watch, take) and where it writes (RECORD_DIR)

ID = "threadphone"
TITLE = "Thread (iPhone): open, code pill, copy, read flag, offline, back, note, every control"
TARGET = "LOCAL"
# No `PLATFORM` line: the harness (journeys/lib/harness.py platform_mismatch) turned every case NOT JUDGED on a Mac build ("iPhone journey on a Mac build",
# main88: 46 of 46). The iPhone screens' doors and rows are registered by the app on the Mac test copy too (settingsphone-check drives its doors there:
# `iphone-mailboxes.settings` answered, it did not say "nothing to click"), so this check drives them there as well; a door or row the Mac copy does
# not serve is still NOT JUDGED with the app's own words, and a wrong answer is a FAIL.
VISIBLE_OUTCOME = ("the thread opens from a row; the code pill copies the code and marks read, never archives; offline the body says it is "
                   "not downloaded; back keeps the mail listed; the note saves; every control does something visible")

with open(os.path.join(ROOT, "fixtures", "tests-j7.json"), encoding="utf-8") as _f:
    T = json.load(_f)
R1 = MSG["msg-01"]
R2 = ROWS[1]
THREAD = FX["open_thread"]
ARRIVAL = T["arrival"]
CODE_MAIL = dict(ARRIVAL, sender=ARRIVAL["sender"], **{"from": "no-reply@signin-example.com",
                 "first_lines": "Your sign-in code is %s. It expires in 10 minutes." % ARRIVAL["code"]})
NOTE = "Ask Karen about the cover paper"
LIST = "iphone-inbox.list"
NOT_DOWNLOADED = "not downloaded yet"
COPIED = "Copied"
CAPSULE_DONE = "Marked done"                                                # the phone's one word for Done's capsule
ATTACHMENT_NAMES = [re.sub(r" \(.*\)$", "", a) for a in THREAD["messages"][-1]["attachments"]]


def norm(text):
    return re.sub(r"[^a-z0-9 ]", "", str(text).lower()).strip()


def why_not_driven():
    d = os.environ.get("WHOOSH_SOCKET_DIR", "")
    if d and os.path.exists(os.path.join(d, "whoosh.sock")):
        return ""
    # No simulator command here, ever (lead, round 2): the dry mode only names what is missing; the rig says why a phone did not start.
    return "no iPhone app socket: launch the iPhone app in the simulator, then set WHOOSH_SOCKET_DIR"


WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def when_by_rule(label, now=None):
    """The Mac's time of a fixture thread mail at the run's clock: the fixture's date (FixtureCore.threadTimeMs, FixtureCore.swift:1666: the
    latest past such weekday, a week back on the same weekday), then ReaderWords.when (Reader/ReaderFacts.swift:47-60): "Today 09:12" the same
    day, the weekday under seven whole days, else the short date ("Nov 16 14:02", the app's English, month first as the device drew it)."""
    import datetime
    now = now or datetime.datetime.now()
    day, clock = label.split(" ")
    h, mi = (int(x) for x in clock.split(":"))
    d = now
    if day != "Today":
        back = (now.weekday() - WEEKDAYS.index(day)) % 7 or 7
        d = now - datetime.timedelta(days=back)
    d = d.replace(hour=h, minute=mi, second=0, microsecond=0)
    if d.date() == now.date():
        return "Today " + clock
    if 0 <= (now - d).days < 7:
        return WEEKDAYS[d.weekday()] + " " + clock
    return "%s %d %s" % (MONTHS[d.month - 1], d.day, clock)


def day_by_rule(label, now=None):
    """What a folded line draws (ThreadFoldStrips.day): the rule's time without its clock."""
    return " ".join(w for w in when_by_rule(label, now).split(" ") if not re.match(r"^\d+:\d+$", w))


def one(step, ax, key):
    """A thunk: the first row of a region, one field."""
    return lambda: step.ctl.rows(ax)[0][key]


def snap(step, mid):
    """What the app says about one mail and the open thread, as text for a failure line (the next log decides: nothing here is judged)."""
    out = []
    for label, fn in (("open", lambda: step.ctl.rows("iphone-thread.open")), ("code-pill", lambda: step.ctl.rows("iphone-thread.code-pill")),
                      ("subject", lambda: step.ctl.rows("iphone-thread.subject")), ("body", lambda: step.ctl.rows("iphone-thread.body")),
                      ("messages", lambda: [(m.get("from"), m.get("folded")) for m in step.ctl.rows("iphone-thread.messages")]),
                      ("list row", lambda: [r for r in step.ctl.rows(LIST) if r.get("id") == mid]),
                      ("list ids", lambda: [r.get("id") for r in step.ctl.rows(LIST)][:6]),
                      ("core read", lambda: step.ctl.core("message/%s/read" % mid)), ("core snoozed", lambda: step.ctl.core("message/%s/snoozed" % mid)),
                      ("core archived", lambda: step.ctl.core("message/%s/archived" % mid)), ("surface", lambda: step.ctl.uistate().get("surface"))):
        try:
            out.append("%s=%r" % (label, fn()))
        except Exception as e:               # a read that fails is part of the picture, never hidden
            out.append("%s unreadable (%s: %s)" % (label, type(e).__name__, e))
    return "; ".join(out)


def showing(step, read, want, mid):
    """`read()` unchanged when it equals `want`; else an IndexError whose text carries the snapshot, so the failure line names the rows behind it."""
    def f():
        try:
            v = read()
        except (IndexError, KeyError) as e:
            raise IndexError("%s: %s | %s" % (type(e).__name__, e, snap(step, mid)))
        if v != want:
            raise IndexError("got %r, expected %r | %s" % (v, want, snap(step, mid)))
        return v
    return f


def listed(step):
    return lambda: [r["id"] for r in step.ctl.rows(LIST)]


def tab_ax(step, tab_id):
    """The inbox tab control of a view, by its id, read from the inbox's own tab rows at the moment of the act."""
    try:
        return next(r["ax"] for r in step.ctl.rows("iphone-inbox.tabs") if r.get("id") == tab_id)
    except (Unreadable, StopIteration):
        return "iphone-inbox.tabs.none"


# Unit A1 (the lead's design, 24 Nov): a tap on a file NOT on this iPhone. One file of each kind the sample mail holds (the test engine
# lists none of these names in its attachments folder, FixtureCore.swift:286-297, so none is on the phone): a PDF, a picture, a Word file.
# No sample mail holds an Excel file (docs/design/fixtures/mac-main-sample.json) and docs/design/fixtures/attachments holds no .xlsx: an
# engine helper adds both before an Excel case can run.
FILE_CASES = [("msg-10", "pdf"), ("msg-08", "jpg"), ("msg-12", "docx")]
FILE_FAIL_MAIL, FILE_FAIL_ROW = "msg-08", 1                  # IMG_2044.jpg, the second picture of the mail the jpg case opened
FILE_FAIL_WORDS = "the server refused the download"           # the reason the armed fault gives; the page's one sentence carries it
TRY_AGAIN = "Try again"
# The lead's rulings A1.5 and A1.6: the test engine writes a landed PDF, JPEG, PNG, Word file or .txt as a real file (FixtureCore.swift
# landedFile), so every kind of FILE_CASES is judged. A kind with no sample in the test engine (none in FILE_CASES today; Excel has no sample
# mail at all) would be not judged while the page shows no viewer (a viewer without its file is a FAIL).
NO_SAMPLE_KINDS = set()
NO_SAMPLE_REASON = "no sample in the test engine for this kind (FixtureCore.swift landedFile)"
ENGINE_NO_SAMPLE = {"IP-openmail-files/%s-lands-in-the-viewer" % k: NO_SAMPLE_REASON for k in NO_SAMPLE_KINDS}
# Ruling A1.6 (the owner's words): the page's one sentence, with no engine reason (the row's `reason` keeps it for the check)
FAILED_LINE = "The download failed. Tap Try again."


def preview_row(step):
    return (step.ctl.rows("iphone-thread.preview") or [{}])[0]


def preview_seen(step, keys):
    return lambda: tuple(preview_row(step).get(k) for k in keys)


def landed_seen(step):
    """The test engine lands a fetch 300 ms after the ask, on a read of `core state attachment/<id>/transfer`, and that read sends the
    landing's event itself (FixtureDraftFiles.swift attachmentTransferStateLocked; round 2: the device run of d37094624 refused the empty
    `core run search` the check sent to carry it, "type something to search for", and an empty search may leave state behind). No command
    is run here. Then the page's state, whether its file is on the disk and whether the system's viewer says it can show it."""
    def f():
        fid = preview_row(step).get("id") or ""
        if fid:
            step.ctl.core("attachment/%s/transfer" % fid)
        r = preview_row(step)
        return (r.get("state"), r.get("file_exists"), r.get("can_show"))
    return f


class Landed(tuple):
    """Rule R7 (round 2): a landing's read, equal to its tuple, printed with the seconds its wait took."""

    def __new__(cls, value, seconds, landed):
        o = tuple.__new__(cls, value)
        o.seconds, o.landed = seconds, landed
        return o

    def __repr__(self):
        return "%s (%s after %.1f s)" % (tuple.__repr__(self), "landed" if self.landed else "not landed", self.seconds)


def landing(step, read, want):
    """Rule R7: `read` until it answers `want` (the file landed in the viewer), up to SETTLE_CEILING_S (the device's run 1 of 9f94f84b2 read
    (None, None, None) at the old 5 s), on the stand-in's own clock when it has one; the answer carries the seconds."""
    def f():
        ctl = step.ctl
        clk = clock_of(ctl)
        t0 = clk.now()
        end = t0 + bound_of(ctl)
        while True:
            v = tuple(read())
            if v == tuple(want) or clk.now() >= end:
                return Landed(v, clk.now() - t0, v == tuple(want))
            clk.sleep(0.1)
    return f


def landed_judged(step, kind):
    """The landing of a kind with no sample in the test engine: judged only when the page shows a viewer (with or without its file)."""
    read = landing(step, landed_seen(step), ("viewer", True, True))
    def f():
        r = read()
        if kind in NO_SAMPLE_KINDS and r[0] != "viewer":
            raise Unreadable("%s; the page shows %r" % (NO_SAMPLE_REASON, r[0]))
        return r
    return f


def swift_func_body(text, head):
    """The body of the Swift function whose declaration starts with `head` (up to the first line that closes it at its own indent)."""
    i = text.find(head)
    if i < 0:
        return ""
    line_start = text.rfind("\n", 0, i) + 1
    indent = text[line_start:i]
    end = text.find("\n" + indent + "}", i)
    return text[i:end if end >= 0 else len(text)]


def landing_read_sends(text=None):
    """Round 2 (device run of d37094624, line 1): the test engine's read `core state attachment/<id>/transfer` lands a fetch and must send
    the landing's event itself (a read runs no command, so no emit() carries it), to the thread stream, off the lock (main queue).
    `text`: FixtureDraftFiles.swift (a broken copy). The stand-in's page swaps in the viewer on that read only when this holds."""
    t = text if text is not None else open(os.path.join(ROOT, "Sources", "CoreBridge", "FixtureDraftFiles.swift"), encoding="utf-8").read()
    body = swift_func_body(t, "func attachmentTransferStateLocked(")
    return "settleAttachmentTransfersLocked()" in body and "DispatchQueue.main.async" in body and "Self.deliver(" in body and ".thread" in body


def failed_not_asked_again(text=None):
    """Round 2 (device run of d37094624, line 2): the shelf's ask returns while the file has ANY load (downloading or refused), so the page's
    own ask when it appears (ThreadPhoneFiles.swift `.task(id:)`) does not ask again after the tap's refused ask; only Try again (retry,
    which clears the load first) asks again. `text`: ThreadPhoneFileShelf.swift (a broken copy). The stand-in's page models both asks."""
    t = text if text is not None else open(os.path.join(ROOT, "Sources", "Features", "ThreadPhone", "ThreadPhoneFileShelf.swift"), encoding="utf-8").read()
    body = swift_func_body(t, "func ask(")
    return "guard loads[fid] == nil else { return }" in body and "if case .downloading? = loads[fid] { return }" not in body


def preview_name_texts(text=None):
    """Correction 1 (the lead's pictures of c2848e364: the name drawn twice): how many texts draw the file's name on the wait page and on the
    failure page, read from ThreadPhoneFiles.swift: the page's head (`Text(file?.name`), plus a `Text(name` in the wait's or the failure's
    own view, plus a PhoneEmpty given the name as its title. `text`: the file (a broken copy). Returns (wait, failure)."""
    t = text if text is not None else open(os.path.join(ROOT, "Sources", "Features", "ThreadPhone", "ThreadPhoneFiles.swift"), encoding="utf-8").read()
    def section(head):
        i = t.find(head)
        if i < 0:
            return ""
        j = t.find("\nstruct ", i + 1)
        return t[i:j if j >= 0 else len(t)]
    page, wait, failed = section("struct ThreadPreviewPage"), section("struct ThreadFileWait"), section("struct ThreadFileFailed")
    head = len(re.findall(r"Text\(file\?\.name", page))
    as_title = len(re.findall(r"PhoneEmpty\(.{0,200}?title: file\?\.name", page, re.S))
    return head + len(re.findall(r"Text\(name\b", wait)), head + as_title + len(re.findall(r"Text\(name\b", failed))


def made_bytes_signed(text=None):
    """Ruling A1.5: the bytes the test engine makes start with their kind's own signature (%PDF- for the PDF, the PNG's eight bytes), the
    PDF's cross-reference offsets point at its objects, and the PNG's chunk checksums hold. `text`: FixtureCore.swift (the broken copy)."""
    import zlib
    t = text if text is not None else open(os.path.join(ROOT, "Sources", "CoreBridge", "FixtureCore.swift"), encoding="utf-8").read()
    pdf_m = re.search(r'static let landedPDF = "((?:[^"\\]|\\.)*)"', t)
    png_m = re.search(r"static let landedPNG: \[UInt8\] = \[([^\]]*)\]", t)
    if not pdf_m or not png_m:
        return False
    pdf = pdf_m.group(1).replace("\\n", "\n").encode()
    png = bytes(int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", png_m.group(1)))
    import io, zipfile
    arr = lambda name: (lambda m: bytes(int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", m.group(1))) if m else b"")(
        re.search(r"static let %s: \[UInt8\] = \[([^\]]*)\]" % name, t))
    jpg, docx = arr("landedJPEG"), arr("landedDOCX")
    jpg_ok = jpg.startswith(b"\xff\xd8\xff") and jpg.endswith(b"\xff\xd9")
    try:
        z = zipfile.ZipFile(io.BytesIO(docx))
        docx_ok = docx.startswith(b"PK\x03\x04") and z.testzip() is None and {"[Content_Types].xml", "_rels/.rels", "word/document.xml"} <= set(z.namelist())
    except zipfile.BadZipFile:
        docx_ok = False
    offs = [int(x) for x in re.findall(rb"(\d{10}) 00000 n", pdf)]
    pdf_ok = pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF") and offs and all(pdf[o:].startswith(b"%d 0 obj" % (i + 1)) for i, o in enumerate(offs)) \
        and pdf[int(re.search(rb"startxref\n(\d+)", pdf).group(1)):].startswith(b"xref")
    png_ok, i = png.startswith(b"\x89PNG\r\n\x1a\n"), 8
    while png_ok and i < len(png):
        n = int.from_bytes(png[i:i + 4], "big"); body = png[i + 4:i + 8 + n]; crc = int.from_bytes(png[i + 8 + n:i + 12 + n], "big")
        png_ok = zlib.crc32(body) & 0xffffffff == crc; i += 12 + n
    # correction 1 (the lead's pictures of c2848e364: a blank PDF page, a one-pixel picture): each made file SHOWS something. The PDF's page
    # draws a line of words, the pictures are 64 by 64 in two tones (the PNG's pixels decoded: exactly two colours), the Word file holds a sentence.
    shows_pdf = bool(re.search(rb"/Contents \d+ 0 R", pdf)) and bool(re.search(rb"BT .*\((\w[^)]*)\) Tj ET", pdf))
    shows_png = False
    if png_ok and png[12:16] == b"IHDR":
        w, h, depth, ctype = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big"), png[24], png[25]
        data, j = b"", 8
        while j < len(png):
            n = int.from_bytes(png[j:j + 4], "big")
            if png[j + 4:j + 8] == b"IDAT":
                data += png[j + 8:j + 8 + n]
            j += 12 + n
        try:
            raw = zlib.decompress(data)
            rows = [raw[y * (1 + w * 3) + 1:(y + 1) * (1 + w * 3)] for y in range(h)] if (depth, ctype) == (8, 2) and all(raw[y * (1 + w * 3)] == 0 for y in range(h)) else []
            colours = {r[x * 3:x * 3 + 3] for r in rows for x in range(w)}
            shows_png = (w, h) == (64, 64) and len(colours) == 2
        except zlib.error:
            shows_png = False
    sof = re.search(rb"\xff\xc0..\x08(..)(..)", jpg, re.S)
    shows_jpg = bool(sof) and (int.from_bytes(sof.group(2), "big"), int.from_bytes(sof.group(1), "big")) == (64, 64)
    try:
        shows_docx = docx_ok and bool(re.search(r"<w:t>[^<]*\w[^<]*</w:t>", zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml").decode("utf-8")))
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError):
        shows_docx = False
    return bool(pdf_ok and png_ok and jpg_ok and docx_ok and shows_pdf and shows_png and shows_jpg and shows_docx)


def drive_files(j):
    """Unit A1, ruling A1.4: the tap, the wait, the viewer; a refused fetch, its sentence and Try again."""
    f = j.step("IP-openmail-files", "A tap on a file not on this iPhone asks the engine, waits, then shows the system's viewer; a refused fetch says so; Try again asks again")
    starts_from_the_inbox(f)            # rule R2: the step starts from rest
    for mail, kind in FILE_CASES:
        open_row(f, mail)
        f.click("iphone-thread.files")
        f.click("iphone-thread.files.row.0")
        f.expect("%s-asked-at-the-tap" % kind, waited(f, preview_seen(f, ("state", "kind")), ("downloading", kind)), ("downloading", kind))
        if kind == FILE_CASES[0][1]:
            # correction 1: the wait page draws the file's name once (its title), read while the page waits
            f.expect("name-once-on-the-wait", lambda: (lambda r: (r.get("state"), r.get("name_drawn")))(preview_row(f)), ("downloading", 1))
        f.expect("%s-lands-in-the-viewer" % kind, landed_judged(f, kind), ("viewer", True, True))
        f.click("iphone-thread.preview.done")
        if mail == FILE_FAIL_MAIL:
            f.click("iphone-thread.files")
            f.raw("fixture", "fail-next", "download-attachment", FILE_FAIL_WORDS)
            f.click("iphone-thread.files.row.%d" % FILE_FAIL_ROW)
            f.expect("refused-fetch-says-so", waited(f, preview_seen(f, ("state", "retry")), ("failed", TRY_AGAIN)), ("failed", TRY_AGAIN))
            f.expect("name-once-on-the-failure", lambda: (lambda r: (r.get("state"), r.get("name_drawn")))(preview_row(f)), ("failed", 1))
            f.expect("refused-sentence-in-one-language", lambda: (lambda r: (FILE_FAIL_WORDS in str(r.get("reason") or ""), r.get("line")))(preview_row(f)),
                     (True, FAILED_LINE))
            f.click("iphone-thread.preview.retry")
            f.expect("try-again-asks-again", waited(f, preview_seen(f, ("state",)), ("downloading",)), ("downloading",))
            f.expect("try-again-lands-in-the-viewer", landing(f, landed_seen(f), ("viewer", True, True)), ("viewer", True, True))   # rule R7
            f.click("iphone-thread.preview.done")
        f.click("iphone-thread.back")
    # round 2 (the device run of d37094624: the steps after this one started on the search): the step leaves the app as it found it, the
    # inbox on the screen, the search closed and no mail on the root's stack (`uistate` surface, `rows iphone-search.state` active, the
    # stack of `rows iphone-reply.state`), read once the last Back has finished
    f.expect("files-step-leaves-the-inbox", waited(f, lambda: files_end_state(f), ("iphone-inbox", False, "iphone-inbox")),
             ("iphone-inbox", False, "iphone-inbox"))


def files_end_state(step):
    return (step.ctl.uistate().get("surface"), (step.ctl.rows("iphone-search.state") or [{}])[0].get("active"),
            (step.ctl.rows("iphone-reply.state") or [{}])[0].get("stack"))


def row_of(step, message_id):
    """The list index of a message at the moment of the act (the drive body, not a check); 0 when it cannot be read."""
    try:
        return [r["id"] for r in step.ctl.rows(LIST)].index(message_id)
    except (Unreadable, ValueError):
        return 0


def open_row(step, message_id):
    step.click("iphone-inbox.list.row.%d" % row_of(step, message_id))


def drive(j):
    if j.ctl is None and why_not_driven():
        j.notes.append("could-not-drive: " + why_not_driven())
    install_waits(j)              # unit C6: every press waits for its target (R1); every FAIL and NOT JUDGED line carries the app's facts (R4)
    arrival_file = write_arrival(ARRIVAL["id"], CODE_MAIL)

    # ---- J7.2 the thread of a row
    s = j.step("J7.2", "Open the thread, read it")
    starts_from_the_inbox(s)            # rule R2: the step starts from rest
    s.expect("mail-unread-before-open", lambda: s.ctl.core("message/%s/read" % R1["id"]), False)
    s.arrive(("click", "iphone-inbox.list.row.0"), "iphone-thread")
    s.expect("open-thread-is-the-tapped-one", showing(s, one(s, "iphone-thread.open", "thread"), THREAD["id"], R1["id"]), THREAD["id"])
    s.expect("opened-message", one(s, "iphone-thread.open", "message"), R1["id"])
    s.expect("subject", one(s, "iphone-thread.subject", "subject"), THREAD["subject"])
    s.expect("participants", one(s, "iphone-thread.participants", "names"), THREAD["participants"])
    s.expect("account-name-shown", one(s, "iphone-thread.account", "name"), ACCOUNT[THREAD["account"]]["name"])
    s.expect("older-messages-folded", lambda: [m["folded"] for m in s.ctl.rows("iphone-thread.messages")], [m["folded"] for m in THREAD["messages"]])
    # Frame 23 `.fold`: the name, then the mail's first words, on one line; the Mac's folded row says "Not downloaded yet" when the core serves no
    # preview (Reader/ReaderEarlier.swift:39-41), never an empty gap (merge 21's picture: the name and the day only).
    s.expect("folded-mails-show-words", lambda: (lambda f: bool(f) and all(m.get("strip_words") for m in f))(
             [m for m in s.ctl.rows("iphone-thread.messages") if m["folded"]]), True)
    # The lead's ruling (23 Nov, device run 18:49: ['Nov', 'Wed']): a folded line draws the Mac's time without its clock: the weekday while the
    # rule gives one, else the WHOLE short date in the rule's order; never the clock, never a lone month. Expected by the same rule at the
    # run's clock from the fixture's own date (day_by_rule), so the case holds at any hour and on any day.
    s.expect("folded-mails-show-the-day", lambda: [m.get("strip_time") for m in s.ctl.rows("iphone-thread.messages") if m["folded"]],
             [day_by_rule(x["time"]) for x in THREAD["messages"] if x["folded"]])
    # The Summary card (drawings 23, C2, O1 `.sumc`): the engine's summary of the design thread (its last mail's agent_summary, served at
    # thread/thr-01/summary), or the writing-model line when no writing model is usable (the Mac card's rule).
    s.expect("summary-card-shows-the-engines-summary", waited(s, lambda: (lambda r: r["shown"] and (r["missing"] or r["text"] == SUMMARY))(
             (s.ctl.rows("iphone-thread.summary") or [{"shown": False, "missing": False, "text": ""}])[0]), True), True)
    # a81bc0070, the closed Duo (dark designed mail): the summary's words laid about 1.3 times wider than the card, cut and soft. The words are
    # never laid wider than the card's inner box, now nor at any moment since the card showed (text_w_widest)
    s.expect("summary-laid-at-its-card", lambda: summary_laid(s), True)
    s.expect("senders-in-order", lambda: [m["from"] for m in s.ctl.rows("iphone-thread.messages")], [m["from"] for m in THREAD["messages"]])
    s.expect("attachment-listed", lambda: [a["name"] for a in s.ctl.rows("iphone-thread.attachments")], ATTACHMENT_NAMES)
    # unit O2.1: the mark read lands after the tap's turn (off the main thread), so the read waits for it as every later word does (O2.5)
    s.expect("opening-marks-read", lambda: (waited(s, one(s, "iphone-thread.open", "read"), True)(),
                                            showing(s, one(s, "iphone-thread.open", "read"), True, R1["id"])())[1], True)
    s.expect("opening-keeps-it-in-the-inbox", lambda: (s.ctl.rows("iphone-thread.open")[0]["in_inbox"], s.ctl.rows("iphone-thread.open")[0]["archived"]), (True, False))
    s.expect("no-pill-without-a-code", lambda: s.ctl.rows("iphone-thread.code-pill"), [])
    s.expect("body-shown-online", one(s, "iphone-thread.body", "state"), "shown")
    # C2 and 23: `.sumc{margin:0 16px 4px}` then `.fold{border-top:1px}`: 4 from the Summary card's bottom to the first folded line; then
    # `.msg{padding:14px 18px 0}` and `.mh{align-items:center}` (34 emblem, the name block): the head's centre 31.5 under the folded list's end.
    # The real closed Duo of 20 Nov (56b67c643): 8.5 and 36 (+2.5 more at the name).
    s.expect("summary-to-folds-gap", waited(s, lambda: gaps(s)["summary_to_folds"], True), True)
    s.expect("folds-to-head-gap", waited(s, lambda: gaps(s)["folds_to_head"], True), True)
    # OM5 of local27 (drawing 23 `.lchip{padding:2px 8px}` 12.5/1.2, `.subj h4{margin:0 0 8px}`, `.subj{padding-bottom:12px}`): the chips'
    # line is 19 tall, and the Summary card starts 8 + 19 + 12 = 39 under the title's last line (built 22 and 42: the page 5 low)
    s.expect("chips-line-as-drawn", lambda: (lambda l: near(l["chips_h"], 19.0, "chips_h"))(layout(s)), True)
    s.expect("summary-under-the-title-as-drawn", lambda: (lambda l: near(l["summary_top"] - l["title_y"] - l["title_h"], 39.0, "summary_under_title"))(layout(s)), True)

    # ---- IP-openmail-arrival: a mail that opens shows its top, every time (the opened Duo's picture of 20 Nov: it arrived scrolled to its end)
    a = j.step("IP-openmail-arrival", "A mail opened twice shows its title each time; no scroll on arrival")
    for k in (1, 2):
        if k == 2:
            a.click("iphone-thread.back")
            open_row(a, R1["id"])
        a.expect("title-in-view-on-open-%d" % k, waited(a, lambda: title_in_view(a), True), True)

    # ---- J7.3 back to the inbox
    b = j.step("J7.3", "Back to the inbox")
    b.arrive(("click", "iphone-thread.back"), "iphone-inbox")
    b.expect("mail-still-listed-after-back", lambda: R1["id"] in [r["id"] for r in b.ctl.rows(LIST)], True)

    # ---- J7.2 the code mail: the pill
    p = j.step("threadphone-pill", "The code pill copies, marks read, never archives")
    starts_from_the_inbox(p)            # rule R2: the step starts from rest
    p.raw("fixture", "deliver", ARRIVAL["id"], arrival_file, "eventsource")
    open_row(p, ARRIVAL["id"])
    p.expect("opens-from-the-list", one(p, "iphone-thread.open", "message"), ARRIVAL["id"])
    p.expect("code-pill-shows-the-code", showing(p, one(p, "iphone-thread.code-pill", "code"), ARRIVAL["code"], ARRIVAL["id"]), ARRIVAL["code"])
    p.click("iphone-thread.key.field-key")
    p.click("iphone-thread.more.unread")
    p.expect("more-panel-closes-on-pick", one(p, "iphone-thread.more", "open"), False)
    p.expect("unread-before-the-tap", showing(p, one(p, "iphone-thread.code-pill", "read"), False, ARRIVAL["id"]), False)
    p.expect("not-copied-before-the-tap", showing(p, lambda: (p.ctl.rows("iphone-thread.code-pill")[0]["copied"], p.ctl.rows("iphone-thread.code-pill")[0]["text"]), (False, "Copy"), ARRIVAL["id"]), (False, "Copy"))
    p.click("iphone-thread.code-pill")
    p.expect("copied-label", showing(p, one(p, "iphone-thread.code-pill", "text"), COPIED, ARRIVAL["id"]), COPIED)
    p.expect("clipboard-is-the-code", showing(p, one(p, "iphone-thread.code-pill", "clipboard"), ARRIVAL["code"], ARRIVAL["id"]), ARRIVAL["code"])
    p.expect("code-mail-marked-read", showing(p, lambda: p.ctl.core("message/%s/read" % ARRIVAL["id"]), True, ARRIVAL["id"]), True)
    p.expect("copying-never-archives", lambda: p.ctl.core("message/%s/archived" % ARRIVAL["id"]), False)
    p.expect("copied-mail-stays-in-the-inbox", showing(p, lambda: p.ctl.rows("iphone-thread.code-pill")[0]["in_inbox"], True, ARRIVAL["id"]), True)

    # ---- J7.2 offline: the notification text shows, the body says it is not downloaded
    o = j.step("threadphone-offline", "Offline: a body not on the phone says so")
    o.raw("fixture", "offline", "on")
    o.click("iphone-thread.reload")
    o.expect("offline-body-says-so", one(o, "iphone-thread.body", "state"), "not-downloaded")
    o.expect("offline-sentence-in-words", lambda: norm(o.ctl.rows("iphone-thread.body")[0]["text"]), NOT_DOWNLOADED)
    o.raw("fixture", "offline", "off")
    o.click("iphone-thread.reload")
    o.expect("online-body-has-text", one(o, "iphone-thread.body", "state"), "shown")

    # ---- J8.4 the thread's private note under "..."
    n = j.step("J8.4", "The thread's note, under More")
    n.click("iphone-thread.key.field-key")
    n.expect("more-opens-the-panel", one(n, "iphone-thread.more", "open"), True)
    n.click("iphone-thread.more.note")
    n.expect("note-opens-from-more", one(n, "iphone-thread.note", "open"), True)
    n.type(NOTE)
    n.expect("typed-text-is-in-the-note", one(n, "iphone-thread.note", "draft"), NOTE)
    n.click("iphone-thread.note.save")
    n.expect("note-sheet-closes-on-save", one(n, "iphone-thread.note", "open"), False)
    n.expect("note-saved-text", one(n, "iphone-thread.note", "text"), NOTE)
    n.click("iphone-thread.key.field-key")
    n.click("iphone-thread.more.note")
    n.expect("note-read-back", one(n, "iphone-thread.note", "draft"), NOTE)
    n.click("iphone-thread.note.close")
    n.expect("note-close-closes-the-sheet", one(n, "iphone-thread.note", "open"), False)
    n.click("iphone-thread.back")

    # ---- every control once, with its visible outcome
    c = j.step("threadphone-controls", "Every control of the thread, tapped once")
    starts_from_the_inbox(c)            # rule R2: the step starts from rest
    open_row(c, R1["id"])
    c.click("iphone-thread.messages.0")
    c.expect("unfold-earlier-message", lambda: c.ctl.rows("iphone-thread.messages")[0]["folded"], False)
    # One page stack across the Duo's opening and closing (root/frame 2967083e0): root's case reads the open mail's scroll place. The tap that
    # opened the row scrolled it to the page's top: the place is over 0 and holds within a point across a second read.
    c.expect("scroll-place-served-and-steady", lambda: scroll_place(c), True)
    pinned0 = {}                    # Pin in More TOGGLES: the design file's msg-01 is pinned already (docs/design/fixtures/mac-main-sample.json), so the case reads the state before the tap
    c._act(lambda: pinned0.update(v=c.ctl.rows("iphone-thread.open")[0]["pinned"]))
    c.click("iphone-thread.key.field-key")
    c.click("iphone-thread.more.pin")
    c.expect("pin-from-more", showing(c, lambda: one(c, "iphone-thread.open", "pinned")() != pinned0.get("v", False), True, R1["id"]), True)
    c.click("iphone-thread.key.field-key")
    c.click("iphone-thread.more.unread")
    c.expect("mark-unread-from-more", one(c, "iphone-thread.open", "unread"), True)
    c.click("iphone-thread.reload")
    c.expect("reload-keeps-the-body", showing(c, lambda: (c.ctl.rows("iphone-thread.body")[0]["state"], len(c.ctl.rows("iphone-thread.messages"))), ("shown", len(THREAD["messages"])), R1["id"]), ("shown", len(THREAD["messages"])))
    c.click("iphone-thread.key.field-key")
    c.click("iphone-thread.more.snooze")
    c.click("iphone-thread.snooze.tomorrow")
    c.expect("snooze-leaves-the-thread", lambda: c.ctl.uistate().get("surface"), "iphone-inbox")
    c.expect("snooze-snoozes-the-mail", showing(c, lambda: c.ctl.core("message/%s/snoozed" % R1["id"]), True, R1["id"]), True)
    open_row(c, ARRIVAL["id"])
    c.click("iphone-thread.key.way-out")
    c.expect("archive-leaves-the-thread", lambda: c.ctl.uistate().get("surface"), "iphone-inbox")
    c.expect("archive-archives-the-mail", lambda: c.ctl.core("message/%s/archived" % ARRIVAL["id"]), True)
    c.expect("archived-mail-leaves-the-list", lambda: ARRIVAL["id"] in [r["id"] for r in c.ctl.rows(LIST)], False)
    open_row(c, R2["id"])
    c.click("iphone-thread.key.field")
    c.expect("reply-opens-the-reply-screen", waited(c, lambda: c.ctl.uistate().get("overlay"), "iphone-reply"), "iphone-reply")
    # Round 18: this step left the reply screen pushed over the mail; every later step clicked inbox rows under it, and each Back, Done or Junk
    # landed on the reply screen (surface=iphone-reply 5 s later). Leave it as a person does: the reply's way out, then the mail's Back.
    c.click("iphone-reply.key.way-out")
    c.click("iphone-thread.back")
    c.expect("reply-left-for-the-inbox", waited(c, lambda: c.ctl.uistate().get("surface"), "iphone-inbox"), "iphone-inbox")

    drive_openmail(j)
    drive_found(j)
    drive_preview(j)
    drive_phrase(j)
    drive_return(j)
    drive_notdone(j)
    drive_notdone_back(j)


# ---------------------------------------------------------------- screens 23 to 32 (part openmail, test rows IP-openmail-1, IP-openmail-2)
# Words from the accepted drawing (docs/design/boards/iphone-screens-s1/g2.mjs screens 23 to 32) and the plan's finish lines, never from the Swift screen.
READING_PT = 16          # `.msg p{font-size:16px}`: the drawing's reading size; the body must not read smaller (the lead measured about 5 pt of ink)
MORE_ITEMS = ["snooze", "label", "pin", "unread", "forward", "replyall", "note", "why", "full", "new", "junk", "block"]   # frame 28's order (g2.mjs:31)
SNOOZE_IDS = ["later", "tomorrow", "weekend", "next-week", "pick"]
# The phone's ONE snooze sheet (lead's ruling O4, 19 Nov: the swipes part's SnoozeSheetPhone): the Mac's words (TimeInWords.swift:43-45) and the
# drawing's "This weekend". "Later today" is left out once its time is no longer today (SnoozeRequest.swift `all`): the row says so (`later_offered`).
SNOOZE_WORDS = {"later": "Later today", "tomorrow": "Tomorrow morning", "weekend": "This weekend", "next-week": "Next week", "pick": "Pick a date…"}


def snooze_lines(step):
    r = step.ctl.rows("iphone-thread.snooze")[0]
    want = [i for i in SNOOZE_IDS if i != "later" or r.get("later_offered")]
    return Seen(r["open"] and r["ids"] == want and r["words"] == [SNOOZE_WORDS[i] for i in want],
                {k: r.get(k) for k in ("open", "ids", "words", "later_offered")})
LABEL = "Suppliers"
BACKS = 20
DEVICE_WORDS = ("Mac", "iPhone", "iPad", "device")
OM6 = MSG["msg-07"]          # round 3: the reply cards. int12: msg-03 is on acc-18 ("sign in again" in the fixture), whose reply keeps no draft
                             # and sends nothing (kinds [] in all four cases); msg-07 is on acc-07, an account in order, no other step touches it
OM4, OM5 = MSG["msg-10"], MSG["msg-12"]      # Junk and Block sender: two listed mails no other step touches
# Doors with an act and no drawn control of that id, each named with why (lead, round 2). The source case accepts these only.
# Not on this list, on purpose: iphone-thread.back, .prev and .next. On the closed Duo (drawing C2) the Duo column's set draws them as column keys,
# and this part hides its top line there (ThreadPhoneScreen `frameDrawsTop`); on the phone ThreadTopLine draws them. The cases that read this
# list are source scans, not drawn by mode: the three ids stay drawn in the source, so naming them here would make
# undrawn-doors-are-the-named-list read "a name on it that is drawn".
SUMMARY = THREAD["messages"][-1].get("agent_summary") or ""

UNDRAWN_DOORS = {
    "iphone-thread.reply": "the reply door: drawn by the frame as the field iphone-thread.key.field; the reply part's registration and check read this id",
    "iphone-thread.reload": "a gesture's door: pull to refresh on the mail (ThreadPhoneScreen.swift `.refreshable`)",
    "iphone-thread.body.sample.*": "a drive seam, fixture core only, as the Mac's mac-main.reader.body.sample.*",
    "iphone-inbox.list.row.*": "the inbox part's drawn rows: a tap opens the mail",
    "iphone-thread.note.close": "a gesture's door: frame 32 draws no cross, the Note sheet's grabber (a drag down) closes it",
    "iphone-thread.test.scroll.*": "a drive seam, fixture core only: the page to 0, 100, 200 or 300 points (the frame's one-stack case)",
    "iphone-thread.test.scroll.end": "a drive seam, fixture core only: the page to its end",
}
TP = os.path.join(ROOT, "Sources", "Features", "ThreadPhone")


def _pattern(lit):
    """A Swift string literal as an id pattern: an interpolation or a trailing dot (a prefix joined to an id) becomes `*`."""
    lit = re.sub(r"\\\(.*?\)", "*", lit)
    return lit + "*" if lit.endswith(".") else lit


def source_acts(feature_text):
    """Every click id ThreadPhoneFeature registers in clickTargets, as patterns (`"id": {` keys and `c["id…` writes)."""
    feature_text = feature_text.split("func clickTargets", 1)[-1].split("func keyBindings", 1)[0]
    keys = re.findall(r'"(iphone-[a-z]+(?:\.[A-Za-z0-9\-]+)+)":\s*\{', feature_text)
    writes = re.findall(r'c\["(iphone-[^"]*)', feature_text)
    return sorted({_pattern(k) for k in keys} | {_pattern(w if not w.endswith(".") else w) for w in writes})


def source_drawn(view_texts):
    """Every id a view of the part draws (any `"iphone-thread…"` literal outside the socket files), as patterns."""
    out = set()
    for t in view_texts:
        out |= {_pattern(x) for x in re.findall(r'"(iphone-thread\.[^"]*)"', t)}
    return out


def own_gradients(extra=None):
    """The part's files that draw a gradient. The frame draws the one ground over the foot (PhoneFootGround); a second one over the same strip
    faded the mail's text more than drawn (merge 22, the lead's ruling). `extra`: a file text added (the self-test's broken copy)."""
    texts = {n: open(os.path.join(TP, n), encoding="utf-8").read() for n in sorted(os.listdir(TP)) if n.endswith(".swift")}
    if extra:
        texts["ghost.swift"] = extra
    return sorted(n for n, t in texts.items() if re.search(r"\b(?:Linear|Radial|Angular)Gradient\(", t))


SCREEN_FILES = ("ThreadPhoneScreen.swift", "ThreadPhonePaneForms.swift", "ThreadPhoneOverlays.swift", "ThreadPhoneDrawn.swift",
                "ThreadPhoneScreenScroll.swift")


def screen_text():
    """The open mail's screen as one text: ThreadPhoneScreen.swift and the two files split out of it at its 200 line cap (the pane forms; the
    overlays it presents). A case reading "the screen" reads all three, so a move between them never turns one red."""
    return "\n".join(open(os.path.join(TP, f), encoding="utf-8").read() for f in SCREEN_FILES)


def screen_split(texts=None):
    """The split at the cap (lead, 20 Nov): the pane forms (frameDrawsTop, subjectTop, subjectStyle, compact) in ThreadPhonePaneForms.swift,
    the refused act's capsule in ThreadPhoneOverlays.swift, the screen's body in ThreadPhoneScreen.swift, each within 200 lines.
    `texts`: {file: text} (the broken copy)."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in SCREEN_FILES}
    pf, ov, sc = t.get("ThreadPhonePaneForms.swift", ""), t.get("ThreadPhoneOverlays.swift", ""), t.get("ThreadPhoneScreen.swift", "")
    return (all(n in pf for n in ("var frameDrawsTop", "var subjectTop", "var subjectStyle", "var besideReply"))
            and "struct ThreadFailureLine" in ov and "struct ThreadFailureLine" not in sc and "var frameDrawsTop" not in sc
            and "public var body" in sc and all(len(x.splitlines()) <= 200 for x in t.values()))


# The header's Date by the phone's one rule (root/frame 7052f267e, `PhoneTime.full`: "Wed 18 Nov 2026, 09:12"); red on the Mac's long form
# ("Saturday, November 21, 2026 at 09:12 CET").
HEADER_DATE_CALL = "PhoneTime.full("


def header_date_by_phone_rule(text=None, call=None):
    """The header's Date through the phone's one time rule, never the Mac's long form (ReaderWords.fullDate: "Saturday, November …").
    `text`: ThreadPhoneHeader.swift (the broken copy); `call`: the PhoneTime function's call text, HEADER_DATE_CALL by default."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneHeader.swift"), encoding="utf-8").read()
    call = call if call is not None else HEADER_DATE_CALL
    card = t[t.find("struct ThreadHeaderCard"):]
    date = next((l for l in card.splitlines() if "ThreadPhoneWords.date" in l), "")
    return bool(call) and call in date and "fullDate" not in date


def closed_duo_subject_is_the_boards(texts=None):
    """The closed Duo's open mail (C2, `main(mailC()…, "mailm")`): its subject is the board's `.subj` under `.mailm` (duo.css:15 over the
    phone's index.html:70): padding 22 18 12, h4 700 22px/1.2, letter-spacing -.012em, 8 under it. Not `.dhead` (30 on 1.15, the LIST's
    head, root's PhoneHead): the mail has no `.dhead` on the board. `texts`: (metrics, paneforms, header) (the broken copy)."""
    mt, pf, hd = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read()
                                                  for f in ("ThreadPhoneMetrics.swift", "ThreadPhonePaneForms.swift", "ThreadPhoneHeader.swift")]
    # unit E1.1 (the lead, 27 Nov): the top is the frame's one Duo top air (DUO_TOP_AIR_PT 44) in place of the drawing's 22 (pin moved by edge-air)
    return ("static let subjectTopInColumn: CGFloat = PhoneMetrics.duoTopAir" in mt and "static let side: CGFloat = 18" in mt
            and "static let subjectBottom: CGFloat = 12" in mt
            and "subjectDuo = TextStyleToken(size: 22, lineHeight: 26.4, weight: .bold, emphasis: .bold, tracking: -0.264" in mt
            and "frameDrawsTop ? ThreadMetrics.subjectTopInColumn" in pf and "frameDrawsTop ? ThreadMetrics.subjectDuo" in pf
            and ".padding(.horizontal, ThreadMetrics.side).padding(.top, top).padding(.bottom, ThreadMetrics.subjectBottom)" in hd
            and "VStack(alignment: .leading, spacing: WhooshSpacing.s8)" in hd and "PhoneHead" not in hd)


def capsule_line_from_the_foot(text=None):
    """local8 IP-openmail-6/sending-card-clear-of-the-capsule (cards 715.7, capsule top 714): the room under the cards reads the undo capsule's
    top from the frame's foot top (PhoneFrameState.footTop, where PhoneUndoHost stands it 12 above), never the paper ground plus a fixed
    height. `text`: ThreadPhoneCardFocus.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneCardFocus.swift"), encoding="utf-8").read()
    room = t[t.find("static func room("):]
    room = room[:room.find("\n    }")]
    return ("PhoneFrameState.shared.footTop" in t and "kept.foot.map { $0 - capsuleRoom }" in t and "clearLine" in room and "+ capsuleRoom\n" not in room)


def no_own_back_drag(texts=None):
    """The owner, 21 Nov: the back swipe [words not kept]. Root's system pop works on the open mail (the lead's real finger, AXe, build
    6e672be7a: back_started 1, back_finished 1; a short swipe back_cancelled 1) and covers the edge too (root's next commit). A drag of this
    part's own for Back would answer the same swipe a second time (the pop, then a close that pops again). No DragGesture calling close and no
    edge-back metric in the part (the 02faef819 interim, kept while root's swipe did not start, is undone); leaving work stays in the
    registered leave (dismissed). `texts`: {file: text} (the broken copy)."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    allt = "\n".join(t.values())
    return "edgeBack" not in allt and not any("DragGesture" in x and "close(" in x for x in t.values())

def page_scroll_settles(text=None, focus_text=None):
    """local15: (a) a row tap's scrollTo(id:) left scroll_y at 0: the page's rows are the scroll's targets (`.scrollTargetLayout()` on the
    page's stack); (b) draft-kept-card-in-view (cards 777 to 911 under the bar 772): the draft card came while the reply's cover closed and
    the frame drew no foot, so the one scroll waits for the cover to settle (revealCards refuses while ThreadCardFocus.coverMoves, and an
    onChange of coverMoves calls it again). `text`: ThreadPhoneScreen.swift, `focus_text`: ThreadPhoneCardFocus.swift (the broken copies)."""
    sc = text if text is not None else screen_text()
    fc = focus_text if focus_text is not None else open(os.path.join(TP, "ThreadPhoneCardFocus.swift"), encoding="utf-8").read()
    rv = sc[sc.find("private func revealCards()"):]
    rv = rv[:rv.find("DispatchQueue")]
    # local20: scrollTo(id:) still moved nothing with the targets marked; the sending and sent cards ended under the bar and the capsule
    return ("let y = max(0, row.minY - content.minY)" in sc and "position.scrollTo(y: y)" in sc and "position.scrollTo(id:" not in sc and "!ThreadCardFocus.coverMoves" in rv
            and ".onChange(of: ThreadCardFocus.coverMoves) { _, moves in if !moves { revealCards() } }" in sc
            and "f.coverClosing || f.coverMoving || f.keyboardHeight > 0" in fc
            # local27: the socket's row tap bypassed the view's closure (no scroll); the growth after a card's scroll was missed (atBottom
            # read after the growth): the row scroll follows `expanded`, the follow reads the gap with the growth, and only after a reveal
            and "if let i = new.subtracting(old).first" in sc and ".onChange(of: state.expanded)" in sc
            and "guard grew > 0.5, ThreadCardFrames.shared.revealed, ThreadCardFrames.shared.cards.height > 0 else" in sc and "f.revealed = true" in sc
            and "if phase == .interacting { ThreadCardFrames.shared.revealed = false; ThreadFound.heldByPerson = true }" in sc
            # local29: the row boxes are never cleared at an open; the room keeps the last bar and foot while the frame draws none
            and "ThreadDrawn.rows = [:]" not in sc and "if let b = barTop { kept.bar = b }" in fc and "kept.foot.map { $0 - capsuleRoom }" in fc
            # wave-w9: inside the send's cut the card's scroll is immediate and unanimated
            and "if PhoneSendCut.now, f.pending, f.cards.height > 0 {" in sc and "t.disablesAnimations = true" in sc
            # local42: the room reads THIS page's own view box; the shared record keeps only a box on the screen
            and "ThreadCardFocus.room(view: viewBox)" in sc and "if box.minY >= 0 { ThreadCardFrames.shared.view = box }" in sc
            # local46: two cards (sent, not sent) 716 to 1152: while the card's scroll holds the page the NEWEST card's end is kept above the
            # bar and the capsule, by the measured overshoot, after the animated reveal ends
            and "if !f.pending, f.revealed, !f.revealing { keepNewestCard(); return }" in sc and "position.scrollTo(y: ThreadDrawn.scrollY + over)" in sc
            and "setCards($0) || ThreadCardFrames.shared.revealed { changed() }" in fc)


def leaving_page_sheet_nil_dropped(text=None):
    """local18 Duo dark, note-typed: "iphone-thread.more.note did nothing" (the More acts refuse unless `sheet == .more`, ThreadPhoneFeature).
    Every open pushes a new page and all bind the ONE shared `state.sheet`: the leaving page's sheet, ending its dismissal, wrote nil after
    the new page asked More. The screen's binding drops a nil while the asked sheet is not the one this page presented (`shownHere`), and
    counts it (`sheet_nil_dropped`). `text`: ThreadPhoneScreen.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneScreen.swift"), encoding="utf-8").read()
    return (".phoneSheet(item: sheetBinding)" in t and ".onAppear { shownHere = s }" in t
            and "if new == nil, let asked = state.sheet, asked != shownHere { ThreadDrawn.sheetNilDropped += 1; return }" in t)


def page_lines_as_drawn(texts=None):
    """OM5 and OM6 of local27: the drawing's line boxes. Title 23/1.2 (27.6), the chip 15 tall with 2 above and below (`.lchip`), the header
    card's line 18 with 8 above and below (`.kv div`), and its "Copy the address" one more such line (no 44 pt floor in the layout: the reach
    is taken back). `texts`: (metrics, header) (the broken copy)."""
    mt, hd = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneMetrics.swift", "ThreadPhoneHeader.swift")]
    return ("static let subject = TextStyleToken(size: 23, lineHeight: 27.6," in mt and "static let chip = TextStyleToken(size: 12, lineHeight: 15," in mt
            and "static let chipPadV: CGFloat = 2" in mt and "static let header = TextStyleToken(size: 14, lineHeight: 18," in mt
            and ".padding(.vertical, ThreadMetrics.chipPadV)" in hd and "minHeight: PhoneMetrics.roundButton, alignment: .leading).contentShape" not in hd
            and "ThreadDrawn.headerRows[key] = $0" in hd)


def test_scroll_door(text=None):
    """The frame's builder (IP-phoneframe-6.one-stack-scroll) scrolls the open mail through a door of the TEST copy only: clicks
    `iphone-thread.test.scroll.0/100/200/300/end`, registered only while the fixture core runs (`m.host.fixture != nil`), read back as
    `scroll_y` on `rows iphone-thread.drawn`. `text`: ThreadPhoneFeature.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneFeature.swift"), encoding="utf-8").read()
    i = t.find("if m.host.fixture != nil {")
    return i != -1 and t.find('c["iphone-thread.test.scroll.', i) != -1 and 'c["iphone-thread.test.scroll.end"]' in t[i:i + 600]


def paper_view_registry(text=None):
    """local42 wide-after-a-pinch-scrolls-both-ways ('web_view': False right after the fit): every page of the stack makes its own paper,
    and one weak reference was left nil when the page that set it last went away. The fit keeps every paper's web view weakly and uses the
    newest still in a window. `text`: ThreadPhoneBodyModel.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneBodyModel.swift"), encoding="utf-8").read()
    return ("weak var view: WKWebView?\n    /// A web view" not in t and "private var views: [WeakWebView] = []" in t
            and "views.last { $0.view?.window != nil }?.view ?? views.last?.view" in t)


def mic_key_dictates(texts=None):
    """The field's microphone key "Dictate a reply" (iphone-thread.key.field.mic; drawing M7 "Reply by voice") opens the reply AND starts
    the dictation: its act is replyByVoice, which passes the open message's id to the reply part's ReplyPhoneState.openByVoice (lane/reply
    88358fd55); before, it only opened the reply. `texts`: (keys, actions) (the broken copy)."""
    k, a = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneKeys.swift", "ThreadPhoneActions.swift")]
    mic = next((l for l in k.splitlines() if 'id: field + ".mic"' in l), "")
    fn = a[a.find("public func replyByVoice("):]
    fn = fn[:fn.find("\n    }")]
    return ('word: "Dictate a reply") { _ = state.replyByVoice(m) }' in mic and "guard let id = target(m) else { return false }" in fn
            and "return ReplyPhoneState.shared.openByVoice(m, messageId: id)" in fn)


def composer_through_router(text=None):
    """local50 IP-openmail-4/new-message-opens-the-composer (the open mail stayed on top): New message and Forward open the composer through
    the root's own doors (PhoneRouter.compose; PhoneRouter.openPart of ComposerPhoneIds.surface after the forward's call), never a bare
    overlay word that relies on the router observing it. `text`: ThreadPhoneMoreActs.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneMoreActs.swift"), encoding="utf-8").read()
    return ('m.overlay = "iphone-composer"' not in t and "PhoneRouter.shared.compose()" in t
            and "PhoneRouter.shared.openPart(ComposerPhoneIds.surface)" in t)


def preview_ground_whole_screen(texts=None):
    """9a7fc0349, the file preview on the closed Duo: the page drew the grouped ground and the frame the list's, so the column stood white
    beside a grey page. The page's ground is the frame's: the registration gives `.grouped` while a preview is the last page, as the
    preview draws (`PhoneGround.grouped`). `texts`: (registration, files) (the broken copy)."""
    r, f = texts if texts is not None else [open(os.path.join(TP, x), encoding="utf-8").read() for x in ("ThreadPhoneRegistration.swift", "ThreadPhoneFiles.swift")]
    return ("if case .preview? = ThreadPhoneState.shared.pages.last { return .grouped }" in r and ".background(PhoneGround.grouped.ignoresSafeArea())" in f)


def summary_laid_once(text=None):
    """a81bc0070: the summary's words laid wider than their card and blended (soft) by an animated change. They carry no text interpolation and
    no animation, and serve their laid box. `text`: ThreadPhoneSummary.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneSummary.swift"), encoding="utf-8").read()
    return (".contentTransition(.identity)" in t and ".transaction { $0.animation = nil }" in t and "summaryTextWidest" in t)


def found_words_marked(texts=None):
    """D7: the open takes the search's passage (the Mac's ReaderPassage) and the mail marks the found words by the Mac's rule (PassageMark: the
    ranges in a written text, the page script in a designed one), after the first frame (a task), only while the search stands; every other
    open clears it (reset). `texts`: {file: text} (the broken copy)."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    st, body, paper = t.get("ThreadPhoneState.swift", ""), t.get("ThreadPhoneBody.swift", ""), t.get("ThreadPhonePaper.swift", "")
    found = t.get("ThreadPhoneFound.swift", "")
    return ("passage: ReaderPassage?, in m: AppModel" in st and "found = passage" in st and "found = nil;" in st
            and "SearchPhoneModel.shared.active" in found
            # b1b4cdc3e: "quote" found in the subject and the file's name stood unmarked in the text: every occurrence of the typed words by the row's
            # rule, whatever place the passage came from (no `marksText` / `holdsOpenMail` gate), in the text and in the page
            and "SearchPhoneWords.spans(free, in: text)" in found and "p.marksText, p.holdsOpenMail(t)" not in found
            and "ThreadFound.pageScript(p.letters)" in body
            # the first found word brought into view once per mail and passage, after the marks, in the text and in the page
            and "ThreadFound.bringIntoView(top:" in body and "ThreadFound.bringIntoView(top:" in paper and "guard key != movedFor" in found
            and ".task(id:" in body and "await Task.yield()" in body and "webView.evaluateJavaScript(found ?? PassageMark.script(nil))" in paper
            # the lead's ruling (23 Nov): the search row's own token, in the text and on the page
            and "WhooshPalette.searchMark.color(scheme)" in found and "WhooshPalette.searchMark.value(.light)" in found
            and "ThreadFound.pageStyle" in paper and "WhooshPalette.accent" not in found)


def found_key_holds_the_words(texts=None):
    """The lead, 23 Nov (2689e46da): typing "quote" hands a passage over for "q", "qu", ... with the same mail. The marks' task and the one move are
    keyed by the mail, the TYPED WORDS and the passage's line (ThreadFound.key), so a longer word marks again and moves again; a key of the mail
    and the line alone could keep the first letter's marks and its move. `texts`: (found, body) (the broken copy)."""
    f, b = texts if texts is not None else [open(os.path.join(TP, x), encoding="utf-8").read() for x in ("ThreadPhoneFound.swift", "ThreadPhoneBody.swift")]
    return ('p.letters.joined(separator: "\\u{2}")' in f and ".task(id: (ThreadFound.passage(thread).map { ThreadFound.key($0, thread) }" in b
            and "key: ThreadFound.key(p, thread)" in b and "moveKey: ThreadFound.passage(thread).map { ThreadFound.key($0, thread) }" in b
            and "thread.messageId + p.text" not in b)


def paragraph_boxes_always(text=None):
    """b10b01bfc (the hidden opened Duo, the word in the mail's last sentence, the keyboard up): found_mark_top -1 with a mark drawn. Each paragraph
    reports its box ALWAYS (a mark changes no size, so a box kept only while marks stood was never reported again), into a store that redraws
    nothing. `text`: ThreadPhoneBody.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneBody.swift"), encoding="utf-8").read()
    return ("action: { box in boxes.byIndex[i] = box }" in t and "if !marks.isEmpty { paragraphBoxes[i] = box }" not in t
            and "@State private var boxes = ThreadParagraphBoxes()" in t)


def mail_changes_in_place(texts=None):
    """The lead's ruling (23 Nov): an open of the mail already on the page changes only the passage (no reset, no begin); another mail while the
    page is up shows its top; the person's scroll holds the found word's move. `texts`: (state, found) (the broken copy)."""
    st, f = texts[:2] if texts is not None else [open(os.path.join(TP, x), encoding="utf-8").read() for x in ("ThreadPhoneState.swift", "ThreadPhoneFound.swift")]
    op = st[st.find("func open(messageId id: String, unfolding hit: String?, passage: ReaderPassage?, in m: AppModel) -> Bool {"):]
    op = op[:op.find("\n    }\n")]
    body = open(os.path.join(TP, "ThreadPhoneBody.swift"), encoding="utf-8").read() if texts is None else texts[2] if len(texts) > 2 else ""
    return ("if up, messageId == id {" in op and op.find("if up, messageId == id {") < op.find("reset()") and "scrollAsk = 0" in op
            and "!heldByPerson" in f and '(content.map { $0.id + (ThreadBodyWay.colours($0) == .app ? "a" : "o") } ?? "none")' in body)


def phrase_words_and_move(text=None):
    """9987b0554 (18.png): a quoted phrase is looked for word by word, quotes off (ThreadFound.words); the move re-arms the scroll door and a new
    search lets go of the person's hold; its outcome is served (found_move). `text`: ThreadPhoneFound.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneFound.swift"), encoding="utf-8").read()
    return ("SearchPhoneWords.spans(free, in: text)" in t and "split(whereSeparator: { $0.isWhitespace })" in t
            and "ThreadPhoneState.shared.scrollAsk = nil" in t and "heldByPerson = false" in t and 'lastMove = "moved"' in t)


def move_belongs_to_passage(texts=None):
    """The lead's rule (24 Nov): the place before the search's first move is kept, and a withdrawn passage returns to it unless the person
    scrolled since. `texts`: (found, body) (the broken copy)."""
    f, b = texts if texts is not None else [open(os.path.join(TP, x), encoding="utf-8").read() for x in ("ThreadPhoneFound.swift", "ThreadPhoneBody.swift")]
    return ("if placeBefore == nil { placeBefore = ThreadDrawn.scrollY }" in f and "guard let before = placeBefore, !heldByPerson else { return }" in f
            and "ThreadFound.withdrawn(); return" in b and 'lastMove = pendingReturn ? "returned" : ""' in f)


OWN_PAGE_FILES = ("ThreadPhoneFound.swift", "ThreadPhoneBody.swift", "ThreadPhonePaper.swift", "ThreadPhoneScreen.swift", "ThreadPhoneScreenScroll.swift",
                  "ThreadPhoneHeader.swift", "ThreadPhoneMessage.swift", "ThreadPhoneSummary.swift", "ThreadPhoneCardFocus.swift")
OWN_PAGE_BASE = "b3b6c84d9"   # the last commit before the found word's move read its own page (the broken copy is that commit's text)


def move_reads_its_own_page(texts=None):
    """Device line 3 (bcdec6d3b, IP-openmail-found/first-mark-in-view: visible [-393, 437], a box a lifted page wrote last into the record every
    page of the one stack shares). The move reads the visible box and the scroll place of ITS OWN page (ThreadPageBox, kept by reference: no
    redraw), and a page off the screen neither moves the mail, nor takes the page's scroll ask, nor writes a shared box. `texts`: {file: text}."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in OWN_PAGE_FILES}
    fd, bd, pp, sc, ss = (t.get(f, "") for f in OWN_PAGE_FILES[:5])
    rest = "\n".join(t.get(f, "") for f in OWN_PAGE_FILES[5:])
    return ("var v = page?.view ?? ThreadDrawn.viewport" in fd and "let here = page?.scrollY ?? ThreadDrawn.scrollY" in fd
            and "words: [String], page: ThreadPageBox?) {\n        guard page.shown else { lastMove = \"page not shown\"; return }" in fd   # unit M2.1: the stop says its word
            and "page: shownPage)" in bd and "words: moveWords, page: page)" in pp
            and "page.view = box; page.onScreen { ThreadDrawn.viewport = box }" in sc and "page.scrollY = y" in sc
            and "guard let ask, page.shown else { return }" in sc and "let content = page.content" in ss and "guard let row = page.rows[i] else" in ss
            and "action: { ThreadDrawn." not in rest and "action: { ThreadDrawn." not in sc
            and "guard page.shown else { return }; if ThreadCardFrames.shared.setCards($0)" in rest)


MOVE_WAIT_FILES = ("ThreadPhoneBody.swift", "ThreadPhoneFound.swift")
MOVE_WAIT_BASE = "b5af529b2"     # the body before the repair: the move given up when the marked paragraph had no box after two yields


def move_waits_for_the_box(texts=None):
    """Round 3 (bed0025be: first-mark-in-view mark_top -1, found_move '', while shown-page-takes-the-scroll passed): the body's task gave up
    the move when the marked paragraph had no box yet (ThreadPhoneBody.swift:77-78 at b5af529b2) and never ran again. The move now waits
    for that paragraph's own geometry report (ThreadParagraphBoxes.byIndex didSet), no timer, and serves found_move "waiting for the paragraph's box"
    meanwhile. `texts`: {file: text}."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in MOVE_WAIT_FILES}
    bd, fd = t.get(MOVE_WAIT_FILES[0], ""), t.get(MOVE_WAIT_FILES[1], "")
    return ("action: { box in boxes.byIndex[i] = box }" in bd and "boxes.waiting = (first, move)" in bd
            and "guard !box.isNull, !main[first].isEmpty else { return }" not in bd
            and "var byIndex: [Int: CGRect] = [:] { didSet { tookBox() } }" in fd and "w.run(box)" in fd
            and "asyncAfter" not in bd and "Timer" not in bd)


NOT_DONE_FILES = ("ThreadPhoneKeys.swift", "ThreadPhoneActions.swift")
NOT_DONE_BASE = "688a71ef7"     # before R9: "Mark done" on a done mail, and leave()'s silent `return false`


def not_done_key(texts=None):
    """Ruling R9 (probe s57, b7f68be4f: a mail opened from the search after Mark done kept "Mark done"; pressed, nothing moved, failure ''):
    on a mail the core says is archived the way-out key reads "Mark not done" and runs the core's unarchive (the Mac's TriageKeys.markNotDone);
    leave() writes `failure` at each refusal. `texts`: {file: text}."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in NOT_DONE_FILES}
    k, a = t.get(NOT_DONE_FILES[0], ""), t.get(NOT_DONE_FILES[1], "")
    lv = a[a.find("public func leave("):]
    lv = lv[:lv.find("return close(m, showing: id)")]
    return ('word: "Mark not done"' in k and "state.markNotDone(m)" in k and "let done = state.isDone(t.messageId, m)" in k
            and "m.perform(.unarchive(messageIds: [id]))" in a and 'm.core.state(path: "message/\\(messageId)/archived") == "true"' in a
            and "else { return false }" not in lv and lv.count("failure = ") >= 3)


CARDS_ON_TOP_FILES = ("ThreadPhonePage.swift", "ThreadPhoneCardFocus.swift", "ThreadPhoneScreen.swift")
CARDS_ON_TOP_BASE = "c6d7571cd"   # before r5 round 2: a page on screen whose box did not count as shown dropped its cards' reports


def page_on_top_takes_its_cards(texts=None):
    """r5 round 2 (probe s61 on 23c4ecfa3, the check's full order: after the reply's way out the draft card stood 776.5 to 776.5, 0 high,
    pending True, while page 249, the page on screen, dropped 28 card reports and the cover had stopped; the card came only with page 266
    two to four seconds later): the page counts as shown when it is the stack's top with no cover moving (the root's `phoneOnTop`, written
    by the screen), the slot keeps its box on its page whatever the test said, and revealCards, called in the pass where the cover ends,
    takes that box back first. A source case: the stand-in has no layout, so it cannot hold a page whose box does not count as shown; the
    device decides the effect. `texts`: {file: text} (the broken copy: the files at c6d7571cd)."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in CARDS_ON_TOP_FILES}
    pg, fo, sc = (t.get(f, "") for f in CARDS_ON_TOP_FILES)
    rv = sc[sc.find("private func revealCards()"):]
    rv = rv[:rv.find("!ThreadCardFocus.coverMoves")]
    return ("|| (onTop && !ThreadCardFocus.coverMoves) }" in pg and "var cards: CGRect = .null" in pg
            # round 4: the slot's call returns whether the top page's report asks the scroll (the top-page rule kept to the cards)
            and "page?.cards = box" in fo and "func takeBack(_ page: ThreadPageBox)" in fo and "note(page, thread.threadId, $0) { changed() }; guard page.shown" in fo
            and "@Environment(\\.phoneOnTop) private var onTop" in sc and ".onChange(of: onTop, initial: true) { _, top in page.onTop = top }" in sc
            and "f.takeBack(page)" in rv and "Timer" not in fo + sc and "asyncAfter" not in fo)


MARK_DONE_BASE = "c6d7571cd"    # before ruling R10: leave() refused a mail no inbox row held


def mark_done_by_its_own_id(text=None):
    """Ruling R10: Mark done marks the mail done whatever list holds it, by its own id: leave() takes the search's or the window's row for that
    id (AppModel.knownRow) when the inbox lists it not, runs the inbox's same act, and a refusal of that act is still said. `text`:
    ThreadPhoneActions.swift (the broken copy: the file at c6d7571cd)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneActions.swift"), encoding="utf-8").read()
    lv = t[t.find("public func leave("):]
    lv = lv[:lv.find("return close(m, showing: id)")]
    return ("?? (action == .archive ? m.knownRow(id) : nil)" in lv and "inbox.act(action, row: row, in: m)" in lv
            # unit A3.5 (the lead's order of 27 Nov 12:3x): the refusal is the inbox act's own word (its `failure`), never the rows, which hold
            # the act's drawn effect until the store's truth lands; the pin read `|| inbox.failure != nil` after a rows test before
            and "if inbox.failure != nil {" in lv and "m.rows.contains(" not in lv and "firstIndex(where: { $0.messageId == id }) else" not in lv)


PAGE_BOX_BASE = "3ad8f86e4"     # before r5 round 4: the stack's top counted as shown for every shared record


def page_records_keep_their_box(texts=None):
    """r5 round 4 (899a43173, threadphone-controls/scroll-place-served-and-steady: scroll_y read 206.3 then 124.7 after the row's ask of
    206.6): 926778a11 let the stack's top count as shown for EVERY record a page writes (ThreadDrawn's scroll place, the rows' boxes, the
    title, the found move, the row's scroll), so a second copy of the top page (s09: a page's body drawn twice) wrote them too. The box test
    is again the test of every record; the stack's word is taken for the cards only (takesCards: the note and the take-back).
    `texts`: {file: text} (the broken copy: the files at 3ad8f86e4)."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in CARDS_ON_TOP_FILES}
    pg, fo = t.get(CARDS_ON_TOP_FILES[0], ""), t.get(CARDS_ON_TOP_FILES[1], "")
    return ("var shown: Bool { view.isNull || (view.minY >= 0 && view.minX >= -0.5) }" in pg
            and "var takesCards: Bool { shown || (onTop && !ThreadCardFocus.coverMoves) }" in pg
            and "guard let p = page, p.takesCards else" in fo and "guard page.takesCards, !page.cards.isNull" in fo)


def base_texts(rev, files):
    """The named files at a commit (the broken copy of a source case: the code before its repair)."""
    out = {}
    for f in files:
        r = subprocess.run(["git", "-C", ROOT, "show", "%s:Sources/Features/ThreadPhone/%s" % (rev, f)], capture_output=True, text=True)
        out[f] = r.stdout if r.returncode == 0 else ""
    return out


def phrase_kept_whole(text=None):
    """16e07a6db (13.png): a handed phrase is marked only where its words stand next to each other in order (the Mac's exactRanges,
    SearchEngine.swift:168-181), in the text and in the page; a free word keeps the row's stem rule. `text`: ThreadPhoneFound.swift (broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneFound.swift"), encoding="utf-8").read()
    return ("static func phraseRanges(" in t and "phrases.flatMap { phraseRanges($0, in: text) }" in t and 'joined(separator: " ") })' in t
            and "var S=A[0],P=A[1];" in t and "p.letters.flatMap { $0.split(whereSeparator: { $0.isWhitespace })" not in t)


def rows_serve_their_frames(text=None):
    """The message rows serve their box (top, height) and the answered mark's (bar_top, bar_height); the subject row the page's visible box
    (viewport_top, viewport_height): the opened Duo's driven cases opened-row-in-view and answered-bar-drawn read them. `text`: the probe."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneProbe.swift"), encoding="utf-8").read()
    return all('"%s":' % k in t for k in ("top", "height", "bar_top", "bar_height", "viewport_top", "viewport_height"))


def no_fixed_tall_sheet(texts=None):
    """Every sheet of the open mail is as tall as its content (the lead, 21 Nov: Note 230 empty under Save, Block 200 under Cancel): no
    `.presentationDetents([.medium…` / `.large…]` fixed in the folder, each sheet measured (threadSheetFit, More's rows, the label list).
    `texts`: {file: text} (the broken copy). Returns the files with a fixed tall detent."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    import re as _re
    return sorted(f for f, x in t.items() if _re.search(r"presentationDetents\(\[\.(medium|large)", x))


def files_line_kind_first(text=None):
    """Drawing 26 "PDF · on this iPhone": the file's kind first, as the Mac's attachment card reads it from the name (ReaderAttachment.swift:7),
    then where it is. `text`: ThreadPhoneFiles.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneFiles.swift"), encoding="utf-8").read()
    return ("sub: ThreadFiles.line(f)" in t and "pathExtension.uppercased()" in t and 'kind + " · " + place' in t)


def header_one_line(text=None):
    """Drawing 24 `.kv span{white-space:nowrap;text-overflow:ellipsis}`: each header field on one line, cut with "…" (pair 036 of 8359395b7:
    every value wrapped). `text`: ThreadPhoneHeader.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneHeader.swift"), encoding="utf-8").read()
    row = t[t.find("struct ThreadHeaderCard"):]
    row = row[row.find("private func row("):]
    return ".lineLimit(1).truncationMode(.tail)" in row and "fixedSize(horizontal: false, vertical: true)" not in row


def sheets_look_8359(texts=None):
    """The lead's reading of 8359395b7 (match-local7): (1) every sign of the open mail's sheets in the frame's one weight
    (PhoneMetrics.groupSignWeight); (3) the Why sheet as tall as its content; (5)/(c) the label rows in the Mac's menu form (the name indented
    by depth, the breadcrumb " › " only while searching, ticked in place). `texts`: {file: text} (the broken copy). Returns the failing parts."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in
                                          ("ThreadPhoneSpark.swift", "ThreadPhoneSheets.swift", "ThreadPhoneNote.swift")}
    sp, sh, no = t.get("ThreadPhoneSpark.swift", ""), t.get("ThreadPhoneSheets.swift", ""), t.get("ThreadPhoneNote.swift", "")
    why = no[no.find("struct ThreadWhySheet"):no.find("struct ThreadFilledButton")]
    bad = []
    if "weight: PhoneMetrics.groupSignWeight" not in sp or "weight: PhoneMetrics.groupSignWeight" not in sh:
        bad.append("sign-weight")
    if ".threadSheetFit()" not in why or "presentationDetents([.medium, .large])" in why:
        bad.append("why-height")
    if "word: l.name," not in sh or "l.path.isEmpty ? l.name : l.path" in sh or 'separator: " › "' not in sh:
        bad.append("label-rows")
    return bad


def one_scroll_per_card_change(texts=None):
    """The local7 run (sending-card-in-view: the card's top under the bar, scrolls 5 to 9): an anchor computed at call time, re-asked up to
    three times after each motion, never landed. Now ONE scroll per card change, once the card has its size, to the content's bottom edge
    (ScrollPosition, as the Mac's quick reply), with the room under the cards the bar's height plus the gap. `texts`: (focus, screen)."""
    fo, sc = texts if texts is not None else [open(os.path.join(TP, "ThreadPhoneCardFocus.swift"), encoding="utf-8").read(), screen_text()]
    room = fo[fo.find("static func room("):]
    room = room[:room.find("\n    }")]
    return ("position.scrollTo(edge: .bottom)" in sc and "guard f.pending else { return }" in sc and "f.pending = false" in sc
            and "proxy.scrollTo" not in sc and "stillUnder" not in sc + fo and "retryCap" not in fo
            and "return pending && frame.height > 0" in fo and "edgeFade" not in room)


OPEN_FAST_BASE = "a5536493e"   # unit O2's base: the compiled build before the mail's open left the tap's turn (the broken copies are its files)
OPEN_MARK_FILES = ("ThreadPhoneState.swift", "ThreadPhoneOpenMark.swift", "ThreadPhoneActions.swift")
READER = os.path.join(ROOT, "Sources", "Features", "Reader")


def reader_base_text(rev, name):
    """Sources/Features/Reader/<name> at a commit (a broken copy of O2.4's case)."""
    r = subprocess.run(["git", "-C", ROOT, "show", "%s:Sources/Features/Reader/%s" % (rev, name)], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def section(text, head, end="\n    }\n"):
    """`text` from `head` to the first `end` after it ("" when `head` is not there)."""
    i = text.find(head)
    if i < 0:
        return ""
    j = text.find(end, i)
    return text[i:j if j > 0 else len(text)]


def mark_read_off_the_tap(texts=None):
    """Unit O2.1 (the lead's order of 27 Nov; O1's reading: the tap's turn waited on the writer for the mark read, then refreshed): `begin` asks
    `.openThread` OFF the main thread (ThreadOpenMark: a serial queue, the file shelf's pattern) and runs no refresh in the tap's turn; the
    landing, on the main thread, keeps what `perform` did besides (the test engine's fault and a refusal into `lastFailure`, the search's
    `acted`); Mark unread waits for an open's mark read still running, so the two never land out of order.
    `texts`: {file: text} (the broken copy: the files at a5536493e)."""
    t = texts if texts is not None else {f: (open(os.path.join(TP, f), encoding="utf-8").read() if os.path.exists(os.path.join(TP, f)) else "")
                                          for f in OPEN_MARK_FILES}
    st, om, ac = (t.get(f, "") for f in OPEN_MARK_FILES)
    begin = section(st, "    public func begin(_ m: AppModel) {")
    ask = section(om, "    static func ask(")
    landed = section(om, "    private static func landed(")
    unread = section(ac, "    public func markUnread(_ m: AppModel) -> Bool {")
    found = {"begin asks the open mark, never perform": "ThreadOpenMark.ask(r.threadId, m)" in begin and "m.perform(.openThread" not in st,
             "the run is off the main thread": "queue.async {" in ask and ask.find("queue.async {") < ask.find("core.run(command: command)"),
             "no refresh in the open mark": "refresh()" not in om,
             "the fault and the refusal kept": "FixtureFaults.take(FixtureFaults.op(of: command))" in ask and "m.lastFailure = " in landed,
             "the search's acted kept": "SearchMacModel.shared.acted(command)" in landed,
             "the landing on the main thread": "DispatchQueue.main.async { MainActor.assumeIsolated { landed(" in ask,
             "mark unread after the open's mark read": "ThreadOpenMark.flush()" in unread and unread.find("ThreadOpenMark.flush()") < unread.find("m.perform(")}
    return all(found.values())


def thread_keys_handed(texts=None):
    """Unit O2.2: the open mail's keys are HANDED (the search's pattern, SearchPhoneKeys.hand): `set()` returns the set last handed and builds
    nothing; `hand()` builds it under observation (the thread, `isDone` and the draft card's read run once per hand) and hands again on the next
    main turn after a change; the open (`begin`) hands at once. `texts`: (ThreadPhoneKeys.swift, ThreadPhoneState.swift) (the broken copy)."""
    k, st = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneKeys.swift", "ThreadPhoneState.swift")]
    st_set, hand, build = section(k, "    static func set() -> PhoneKeySet? {"), section(k, "    static func hand("), section(k, "    static func build() -> PhoneKeySet? {")
    return (st_set != "" and "return handedKeys" in st_set and "state.thread(m)" not in st_set and "isDone(" not in st_set and "build()" not in st_set
            and "withObservationTracking { build() }" in hand and "DispatchQueue.main.async" in hand and "hands &+= 1" in hand
            and "state.isDone(t.messageId, m)" in build and "ThreadPhoneKeys.hand(" in section(st, "    public func begin(_ m: AppModel) {"))


def written_parts_kept(texts=None):
    """Unit O2.3: the written body's parts (the fold's split and the paragraphs of its plain text) are kept with the content they come from,
    once per message and content, never computed again in `ThreadPhoneBody.body`; the three-dot pill reads the kept split.
    `texts`: (ThreadPhoneBodyModel.swift, ThreadPhoneBody.swift) (the broken copy)."""
    bm, bd = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneBodyModel.swift", "ThreadPhoneBody.swift")]
    w = section(bm, "    static func written(_ c: MessageBodyContent)")
    return (w != "" and "kept(c)" in w and "BodyText.plain(fromHTML:" not in w
            and "if let k = keptParts[c.id], k.content == c { return k }" in bm
            and "c.hasQuote" not in bd and "ThreadBodyWay.hasQuote(c)" in bd)


def date_words_kept(text=None):
    """Unit O2.4: on the phone the date words of the open mail's messages are made by formatters kept per (locale, time zone, calendar) for the
    main actor's calls (a call from another thread makes its own as before); the Mac's lines of ReaderFacts.swift stay byte for byte.
    `text`: ReaderFacts.swift (the broken copy: the file at a5536493e)."""
    t = text if text is not None else open(os.path.join(READER, "ReaderFacts.swift"), encoding="utf-8").read()
    base = reader_base_text(OPEN_FAST_BASE, "ReaderFacts.swift")
    mac = [l for l in section(base, "    static func when(").splitlines() if l.strip()]
    when = section(t, "    static func when(")
    kept = t[t.find("enum ReaderWhenKept"):] if "enum ReaderWhenKept" in t else ""
    return (bool(mac) and all(l in when for l in mac)
            and "#if os(iOS)\n        if Thread.isMainThread { return MainActor.assumeIsolated { ReaderWhenKept.when(ms, now: now, calendar: calendar) } }\n        #endif" in when
            and "private static var formatters: [String: DateFormatter]" in kept and "Words.current" in kept and "calendar.timeZone.identifier" in kept)


KEPT_READ = "if let k = kept, k.id == id, !Self.keptStale {"


def thread_made_once(texts=None):
    """Unit T1 (the lead's s235: ONE tap on a mail line made the thread 8 times, 569 makes for 78 acts; `ReaderThread.make` reads the store for
    the thread and each of its messages): ThreadPhoneState.thread(_:) answers from the thread it last made for the same mail while nothing it was
    made from changed, and makes it again only then. The make runs inside `withObservationTracking`, whose change marks the kept thread stale;
    the tracked reads hold `m.lastFailure` (every act through AppModel.perform writes it) and `m.mailRevision`; reset() (every open, close and
    leave) drops it; the counts are served on `rows iphone-thread.open`. `texts`: (ThreadPhoneState.swift, ThreadPhoneProbe.swift) (the broken copy)."""
    st, pr = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneState.swift", "ThreadPhoneProbe.swift")]
    fn = st[st.find("    func thread(_ m: AppModel) -> ReaderThread? {"):]
    fn = fn[:fn.find("\n    }\n")]
    reset = st[st.find("    func reset() {"):]
    reset = reset[:reset.find("\n    }")]
    kept, make = fn.find(KEPT_READ), fn.find("ReaderThread.make(")
    found = {"the kept thread answers before any make": 0 <= kept < make,
             "the make is tracked and its change marks the kept thread stale": "withObservationTracking" in fn and "keptStale = true" in fn,
             "every act through perform clears it (lastFailure read in the tracking)": "_ = m.lastFailure" in fn,
             "a reply sent and a draft kept clear it (they move the reply's draftsRevision without perform)": "_ = QuickReplyModel.shared.draftsRevision" in fn,
             "reset drops it": "kept = nil" in reset,
             "served": 'r["thread_makes"]' in pr and 'r["thread_kept_reads"]' in pr}
    missing = sorted(k for k, ok in found.items() if not ok)
    return Seen(not missing, {"missing": missing})


def arrival_never_scrolls(text=None, state_text=None):
    """A mail that OPENS shows its top: every open forgets the cards' record (reset calls ThreadCardFrames.forget), so the first sight of an
    open records without a scroll. A later sight within the same open (the mail showing again after the reply) scrolls a card that came into
    being or changed meanwhile (the 98df41cfb pictures: the refused card stayed out of sight when every appear only recorded).
    `text`: ThreadPhoneCardFocus.swift; `state_text`: ThreadPhoneState.swift (the broken copies)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneCardFocus.swift"), encoding="utf-8").read()
    st = state_text if state_text is not None else open(os.path.join(TP, "ThreadPhoneState.swift"), encoding="utf-8").read()
    appear = t[t.find(".onAppear {", t.find("struct ThreadCardsSlot")):]
    appear = appear[:appear.find(".onChange(of: kinds)")]
    reset = st[st.find("func reset()"):]
    return ("guard seenThread == thread else { return false }" in t and "ThreadCardFrames.shared.forget()" in reset
            and "takes(kinds, thread: thread.threadId) { changed() }" in appear and "arrival: true" not in appear)

def no_reply_capsule_mounted(texts=None):
    """The reply's undo is the frame's one capsule now (lane/reply 02de92913 deleted ReplyPhoneCapsule.swift, the view that hung the app; the
    reply's state is a PhoneUndoSource the frame's host draws): the open mail's folder names no ReplyPhoneCapsule. `texts`: {file: text}."""
    if texts is None:
        texts = {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    return not any("ReplyPhoneCapsule" in t for t in texts.values())


def top_right_as_drawn(texts=None):
    """Drawing 23's top line, right end: `.tr{gap:10px}`, `.ic{28 box}` (index.html), the line's trailing 14 (the frame's topTrail): the counter
    and the two arrows 10 apart, each arrow 28 (the 20:38 reading: 46.5 apart, drawn 38; the down arrow 29 from the edge, drawn 21).
    `texts`: (screen, metrics) texts (the broken copy)."""
    sc, mt = texts if texts is not None else [screen_text(), open(os.path.join(TP, "ThreadPhoneMetrics.swift"), encoding="utf-8").read()]
    line = sc[sc.find("struct ThreadTopLine"):]
    return ("HStack(spacing: ThreadMetrics.topRightGap)" in line and ".frame(width: ThreadMetrics.topSignBox, height: ThreadMetrics.topSignBox)" in line
            and "width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton" not in line
            and "topRightGap: CGFloat = 10" in mt and "topSignBox: CGFloat = 28" in mt and ".padding(.trailing, PhoneMetrics.topTrail)" in line)


def late_sheet_nil_dropped(texts=None):
    """The picture run of 20 Nov (iphone-thread/snooze-sheet/dark): `fixture reset` dropped the Labels sheet and the next mail's More came while
    it still slid out; the leaving sheet's late nil cleared the NEW More sheet, so More's Snooze line did nothing. The screen presents through
    the frame's guard, which takes a nil only for the sheet the system shows. `texts`: {file: text} (the broken copy)."""
    # since root/frame 5d9556592 the guard is the frame's one piece (`.phoneSheet(item:)`, PhoneSheetGuard.swift): the screen presents through
    # it, and no `.sheet(item:` nor an own recorder (two guards on one sheet) is left in the folder
    if texts is None:
        texts = {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    allt = "\n".join(texts.values())
    return (".phoneSheet(item:" in texts.get("ThreadPhoneScreen.swift", "") and ".sheet(item:" not in allt
            and "ThreadSheetShown" not in allt and ".fullScreenCover(item:" not in allt)


def back_links_are_the_frames(texts=None):
    """Every back link the open mail draws is the frame's PhoneTopBack (root/frame 55b999407: the board's thin chevron, 23 in its 28 box),
    never a typed `chevron.left`; the top lines take the frame's sides (topLead, topTrail). `texts`: {file: text} (the broken copy)."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    allt = "\n".join(t.values())
    # ruling R11 (the lead, 24 Nov): the Back key names where Back lands ("Results" over the search, else the list's title): the expected
    # call is ThreadPhoneWords.backWord(m), no longer the fixed allInboxes (changed because of the ruling, not to pass)
    return ('"chevron.left"' not in allt and 'PhoneTopBack(words: ThreadPhoneWords.backWord(m), id: "iphone-thread.back")' in allt
            and 'PhoneTopBack(words: ThreadPhoneWords.theMail, id: "iphone-thread.files.back")' in allt and allt.count("PhoneMetrics.topLead") >= 2)


def title_keeps_the_system_break(text=None):
    """The lead's ruling (20 Nov): the title keeps iOS's line break (the system pushes "12,000" down so "units" is not alone; measured, the
    box is the full column), so it stays a SwiftUI `Text` with `.textSelection(.enabled)`; no UIKit label swapped in to force the drawing's
    break. `text`: ThreadPhoneHeader.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneHeader.swift"), encoding="utf-8").read()
    sub = t[t.find("struct ThreadSubject"):t.find("struct ThreadSenderLine")]
    return ("Text(thread.subject)" in sub and ".textSelection(.enabled)" in sub
            and "UIViewRepresentable" not in t and "UILabel" not in t and "lineBreakStrategy" not in t)


def gap_under_the_label_line(texts=None):
    """Drawing 23 `.subj{padding:6px 18px 12px}`: 12 under the title block's label line before the Summary card (the lead's reading on
    f5d01f4c8: built 1.5, drawn 11.5). `texts`: (header, metrics) texts (the broken copy)."""
    hd, mt = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneHeader.swift", "ThreadPhoneMetrics.swift")]
    sub = hd[hd.find("struct ThreadSubject"):hd.find("struct ThreadSenderLine")]
    return ".padding(.bottom, ThreadMetrics.subjectBottom)" in sub and "subjectBottom: CGFloat = 12" in mt


def leaving_page_holds_its_mail(text=None, acts_text=None):
    """The lead's film of "Mark done" (20 Nov, cuts a5): the leaving page flashed the NEXT mail while it slid away, because close() let the
    target fall back to the inbox's focused row, which the act had moved on. The page holds the mail it showed at the act: close() takes it
    BEFORE reset and keeps it as `leaving`, and target reads it while the open mail is not up. `text`: ThreadPhoneState.swift (broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneState.swift"), encoding="utf-8").read()
    close = t[t.find("public func close("):]
    close = close[:close.find("\n    }")]
    acts = acts_text if acts_text is not None else "\n".join(open(os.path.join(TP, f), encoding="utf-8").read()
                                                             for f in ("ThreadPhoneActions.swift", "ThreadPhoneMenuActs.swift", "ThreadPhoneMoreActs.swift"))
    # the 20:38 run: the mail is taken BEFORE the act (Archive moves the focus to the next row at once), every leaving act hands it to close
    begin = t[t.find("public func begin("):]
    begin = begin[:begin.find("\n    }")]
    # the held mail is read whatever the overlay word (local7); begin clears it before it reads the target
    # local8: the root stack's leave (the registration's dismissed()) ran after close() and cleared the held mail: dismissed keeps it too
    dismissed = t[t.find("public func dismissed("):]
    dismissed = dismissed[:dismissed.find("\n")]
    # local15: the filed mail left the inbox rows before its page slid away (seen ['']): thread() keeps the thread it last drew
    held = "@ObservationIgnored private var held: ReaderThread?" in t and "if messageId == nil, let h = held, h.messageId == id { return h }" in t
    return (held and "messageId ?? leaving ?? m.focusedMessageId" in t and begin.find("leaving = nil") != -1
            and "let shown = leaving ?? messageId; reset(); leaving = shown" in dismissed
            and begin.find("leaving = nil") < begin.find("target(m)")
            and close.find("let shown = showing ?? target(m)") != -1 and close.find("let shown = showing ?? target(m)") < close.find("reset()") < close.find("leaving = shown")
            and "return close(m)" not in acts and acts.count("return close(m, showing: id)") == 3)


def failure_capsule_sides(text=None):
    """The refused act's capsule (ThreadFailureLine) takes its sides from its place, 44 each side (kit.css's later `.undo{left:44px;right:44px}`,
    root/frame `phoneUndoSides()`), never the typed PhoneMetrics.undoWidth. `text`: ThreadPhoneScreen.swift (the broken copy)."""
    t = text if text is not None else screen_text()
    line = t[t.find("struct ThreadFailureLine"):]
    return "undoWidth" not in line and ".frame(maxWidth: .infinity)" in line and ".phoneUndoSides()" in line


def title_has_the_frames_id(texts=None):
    """The frame's cases (duopanes-top/first-lines-clear-of-the-top, duoupright) measure the mail's title by `iphone-thread.title`: the one
    title form (ThreadSubject; the compact head is gone) carries it through whooshAx. `texts`: (header,) text (the broken copy)."""
    (hd,) = texts if texts is not None else [open(os.path.join(TP, "ThreadPhoneHeader.swift"), encoding="utf-8").read()]
    return '.whooshAx("iphone-thread.title")' in hd

def whole_thread_beside_reply(texts=None):
    """The owner, 21 Nov 02:27, on the opened Duo with a reply open: [words not kept]. O2 and
    M3: the mail stays WHOLE beside the reply: no compact head, the title, the Summary card and every earlier message's row drawn in every
    form, a tap opening a row in place and scrolling it into view, the answered message marked. `texts`: {file: text} (the broken copy)."""
    t = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    allt = "\n".join(t.values())
    sc = t.get("ThreadPhoneScreen.swift", "")
    return ("ThreadCompactHead" not in allt and "if !compact" not in sc and "if thread.earlierCount > 0 {" in sc
            and "if let i = new.subtracting(old).first" in sc and "scrollToRow(i)" in sc and "struct ThreadAnsweredMark" in allt
            # R2.3 (edge-air, pin moved): the answered message is read by the leaf ThreadAnswerReader (ThreadPhoneLeaves.swift), no longer by the
            # page's pane forms: the same source (the quick reply's replyMessageId while it is open) handed to the fold strips
            and "content(QuickReplyModel.shared.isOpen ? QuickReplyModel.shared.replyMessageId : nil)" in t.get("ThreadPhoneLeaves.swift", "")
            and "ThreadAnswerReader { answered in ThreadFoldStrips(thread: thread, expanded: state.expanded, answered: answered)" in sc)

def title_top_served(texts=None):
    """The title's measured top reaches the socket (`title_y`, global points), so the opened-Duo check (checks/threadphone-duo-check.py) reads
    where it is drawn, not the rule that should place it. `texts`: (header, probe) texts (the broken copy)."""
    hd, pr = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneHeader.swift", "ThreadPhoneProbe.swift")]
    return "ThreadDrawn.titleY = $0" in hd and '"title_y": Double(ThreadDrawn.titleY)' in pr


def duo_title_size_as_drawn(texts=None):
    """duo.css:15 `.mailm .subj h4{font-size:22px}`: the Duo's mail draws its title at 22 (a named size), the phone at 23; the socket serves
    the size drawn. `texts`: (screen, header, metrics, probe) texts (the broken copy)."""
    sc, hd, mt, pr = texts if texts is not None else [(screen_text() if f == "ThreadPhoneScreen.swift" else open(os.path.join(TP, f), encoding="utf-8").read()) for f in
                                                       ("ThreadPhoneScreen.swift", "ThreadPhoneHeader.swift", "ThreadPhoneMetrics.swift", "ThreadPhoneProbe.swift")]
    return ("frameDrawsTop ? ThreadMetrics.subjectDuo : ThreadMetrics.subject" in sc and "style: subjectStyle" in sc
            and "Text(thread.subject).font(style.font(" in hd and "subjectDuo = TextStyleToken(size: 22," in mt
            and "ThreadDrawn.subjectSize" in pr)


def title_inset_as_drawn(texts=None):
    """Duo C2: with the column drawing the top, the title stands 22 under the screen's top (duo.css:15 `.mailm .subj{padding-top:22px}`), 4 in
    the upright split's top half (duo.css:65), 6 on the phone (`.subj`). `texts`: (screen, header, metrics) texts (the broken copy)."""
    sc, hd, mt = texts if texts is not None else [(screen_text() if f == "ThreadPhoneScreen.swift" else open(os.path.join(TP, f), encoding="utf-8").read())
                                                   for f in ("ThreadPhoneScreen.swift", "ThreadPhoneHeader.swift", "ThreadPhoneMetrics.swift")]
    return ("top: subjectTop" in sc and "frameDrawsTop ? ThreadMetrics.subjectTopInColumn : WhooshSpacing.s6" in sc
            and "PhoneArrangementRule.uprightSplit { return ThreadMetrics.subjectTopUpright }" in sc
            and ".padding(.top, top)" in hd and "subjectTopInColumn: CGFloat = PhoneMetrics.duoTopAir" in mt and "subjectTopUpright: CGFloat = 4" in mt)   # E1.1: 44, was 22


def files_page_as_drawn(text=None):
    """Frame 26: the count at the top line's right end (`top(…, "<small>5 files</small>")`), the title alone (`ttl("Files")`), the page on the
    list's ground (a plain `.scr`), the files as tile rows in one outlined card (`gl([gr(…, { icon, sub })])`, `.scr:not(.grp) .gl`).
    `text`: ThreadPhoneFiles.swift (broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneFiles.swift"), encoding="utf-8").read()
    page = t[t.find("struct ThreadFilesPage"):t.find("enum ThreadFilesDrawn")]
    return ("PhoneTitleLine(title: ThreadPhoneWords.files)" in page and '"iphone-thread.files.count"' in page
            and ".background(PhoneGround.list.ignoresSafeArea())" in page and "ThreadGroupRow(" in page
            and "ThreadSheetRow(" not in page and "strokeBorder(WhooshPalette.separator" in page)


def store_reads_in_views(texts=None):
    """Unit A1, ruling A1.2: no view body reads the mail's files from the store (`core.attachments` waited 217 ms on the owner's phone, 24 Nov,
    _captures/attach-preview/lead-r1/slow-lines-a75389db7-1607.md). The part's one read is the shelf's, inside its detached task, landed on the
    main actor. Returns the files that break it. `texts`: {file name: text} (the broken copy)."""
    files = texts if texts is not None else {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    bad = sorted(n for n, t in files.items() if "core.attachments(" in t and n != "ThreadPhoneFileShelf.swift")
    shelf = files.get("ThreadPhoneFileShelf.swift", "")
    a, d = shelf.find("Task.detached"), shelf.find("core.attachments(")
    if shelf.count("core.attachments(") != 1 or a < 0 or not (a < d < shelf.find("await MainActor.run", a)):
        bad.append("ThreadPhoneFileShelf.swift: the read is not the one inside Task.detached")
    return bad


def why_steps_as_drawn(texts=None):
    """Frame 31 `.whyc`: a hairline between steps (`div+div`), the card 18 from the sheet's sides and 12 above the buttons (`margin:4px 18px
    12px`; pair 046 built 21.5 and 7.5). `texts`: (Note, Metrics) texts (broken copy)."""
    no, mt = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneNote.swift", "ThreadPhoneMetrics.swift")]
    st = no[no.find("private func step"):]
    return ("if i > 0 { Rectangle().fill(WhooshPalette.separator)" in st
            and ".padding(.horizontal, ThreadMetrics.whyCardSide - ThreadMetrics.sheetSide).padding(.bottom, ThreadMetrics.whyCardBelow)" in no
            and "whyCardSide: CGFloat = 18" in mt and "whyCardBelow: CGFloat = 4" in mt)


def sheet_rows_47_apart(texts=None):
    """Frame 28: `.sr` rows 47 apart (the pair 043 measures 47.0 in the drawing, 44.5 built). `texts`: (More, Metrics) texts (broken copy)."""
    mo, mt = texts if texts is not None else [open(os.path.join(TP, f), encoding="utf-8").read() for f in ("ThreadPhoneMore.swift", "ThreadPhoneMetrics.swift")]
    row = mo[mo.find("struct ThreadSheetRow"):]
    return "minHeight: ThreadMetrics.sheetRowPitch" in row and "sheetRowPitch: CGFloat = 47" in mt


def key_says_mark_done(text=None):
    """One word for one act: the open mail's way-out key says the Mac's "Mark done" (MacFootHints.swift:22, catalogue key "Mark done"), the
    inbox selection key's word, never "Done". `text`: ThreadPhoneKeys.swift (the broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneKeys.swift"), encoding="utf-8").read()
    line = next((l for l in t.splitlines() if "id(.wayOut)" in l and "PhoneKey(" in l), "")
    return 'word: "Mark done"' in line


def star_from_the_frame(texts=None):
    """The outlined star exists ONCE, in the frame (root/frame PhoneDrawnSign.swift, its check FL54): no star path in this part, the field's
    draft key and the row glyph name the frame's sign. `texts`: {file name: text} of this part's sources (the broken copy)."""
    if texts is None:
        texts = {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    allt = "\n".join(texts.values())
    return ("p(18, 10.5)" not in allt and "ThreadSparkOutline" not in allt
            and "symbol: PhoneSigns.spark, word: \"Write a draft\"" in texts.get("ThreadPhoneKeys.swift", "")
            and "PhoneSigns.isDrawn(symbol)" in texts.get("ThreadPhoneSpark.swift", ""))


def more_glyphs_as_drawn(text=None):
    """Frame 28's glyphs (g2.mjs `n: 28`): eye for Mark unread, one reply arrow for Reply all, the note page, the OUTLINED spark (no system
    symbol draws it: the frame's PhoneSigns.spark), the doc. `text`: ThreadPhoneMore.swift (broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneMore.swift"), encoding="utf-8").read()
    want = ['symbol: "eye", word: ThreadPhoneWords.markUnread', 'symbol: "arrowshape.turn.up.left", word: ThreadPhoneWords.replyAll',
            'symbol: "note", word: ThreadPhoneWords.note', 'symbol: PhoneSigns.spark, word: ThreadPhoneWords.whyHere',
            'symbol: "doc", word: Self.colourWord', 'ThreadRowGlyph(symbol: symbol']
    return all(w in t for w in want)


def pictures_line_as_drawn(text=None):
    """Frame 25 `.pline`: the Mac's sentence (pictures, then trackers: `blockedLabel`) and "Load once" at its right end in the accent's
    semibold, which asks the paper for its pictures (`loadPictures: state.picturesOnce`). `text`: ThreadPhoneBody.swift (broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneBody.swift"), encoding="utf-8").read()
    return ("c.blockedLabel" in t and "MessageBodyWords.loadOnce" in t and "iphone-thread.body.load-once" in t
            and "loadPictures: state.picturesOnce" in t and "picturesNotLoaded" not in t)


def label_sheet_as_drawn(text=None):
    """Frame 29: the labels in one card (`.gl`, the card ground, radius 14, 16 from the edges), each a group row with its glyph in a tile
    (`.gi` 29 pt, radius 8) and the tick at the right; the field 50 tall (`.inp`). `text`: ThreadPhoneSheets.swift (broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneSheets.swift"), encoding="utf-8").read()
    sheet = t[t.find("struct ThreadLabelSheet"):t.find("struct ThreadSnoozeSheet")]
    row = t[t.find("struct ThreadGroupRow"):]
    return ("ThreadGroupRow(" in sheet and "ThreadSheetRow(" not in sheet and ".background(PhoneGround.card" in sheet
            and "ThreadMetrics.fieldHeight" in sheet and "ThreadMetrics.tile," in row and "ThreadMetrics.tileRadius" in row)


def why_sheet_as_drawn(text=None):
    """Frame 31: the place in the ink's semibold inside the grey line (`This mail is in <b style="color:var(--ink)">Suppliers</b>.`), and
    "Wrong? Move it" a text button, no ground (`btn(…, "t")`, `.btn.t{background:transparent;height:40px}`). `text`: ThreadPhoneNote.swift."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneNote.swift"), encoding="utf-8").read()
    move = next((l for l in t.splitlines() if "iphone-thread.why.move" in l and "ThreadFilledButton" in l), "")
    return "Self.placeLine(why.place" in t and ".fontWeight(.semibold)" in t and "plain: true" in move and "quiet: true" not in move


def sheet_ground_and_lines(text=None):
    """The sheets as the board draws them: the ground is the Mac's sheet panel (`--sheetbg` #F6F6F8, WhooshPalette.panel), and a row's
    hairline runs the whole width (`.sr+.sr{box-shadow:inset 0 1px 0 var(--line)}`). `text`: ThreadPhoneMore.swift's text (broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneMore.swift"), encoding="utf-8").read()
    row = t[t.find("struct ThreadSheetRow"):]
    line = next((l for l in row.splitlines() if "WhooshPalette.separator" in l), "")
    return ".presentationBackground(WhooshPalette.panel)" in t and bool(line) and ".padding(.leading" not in line


def many_star_signs(extra=None):
    """The drawings' AI sign is ONE four-point star (board k.mjs:11 `spark`, the SF Symbol "sparkle"; the Mac's own set has it, AutoDraftPane.swift:41):
    the reply field's draft sign (frame 23) and More's "Why here?" row (frame 28 `sr("spark", …)`). The part's files that name the many-star
    "sparkles". `extra`: a file text added (the self-test's broken copy)."""
    texts = {n: open(os.path.join(TP, n), encoding="utf-8").read() for n in sorted(os.listdir(TP)) if n.endswith(".swift")}
    if extra:
        texts["ghost.swift"] = extra
    return sorted(n for n, t in texts.items() if '"sparkles"' in t)


def head_as_drawn(text=None):
    """Drawing 23 `.mh` (and 24, the header open): the emblem at its own size with the name 10 after it, and no chevron at the line's end.
    True when ThreadSenderLine sets no frame of its own on the emblem and draws no chevron. `text`: ThreadPhoneHeader.swift's text."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneHeader.swift"), encoding="utf-8").read()
    i = t.find("struct ThreadSenderLine")
    block = t[i:t.find("\nstruct ", i + 1)] if i >= 0 else ""
    return bool(block) and "chevron" not in block and not re.search(r"AccountMark\([^)]*\)\s*\.frame\(width:", block)


def why_on_the_chip_line(text=None):
    """Drawing 23 `.subj`: "Why here?" stands on the chip's line, 8 under the title (`.subj h4{margin:0 0 8px}`, `.why{font-size:13px}`). True
    when the Why button's words keep no 44 pt line of their own: no `minHeight: PhoneMetrics.roundButton` on them, and the reach that is
    added for the touch is taken back from the layout. `text`: ThreadPhoneHeader.swift's text (the self-test's broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneHeader.swift"), encoding="utf-8").read()
    i = t.find("Button(action: why)")
    block = t[i:t.find("accessibilityIdentifier(\"iphone-thread.why\")", i)] if i >= 0 else ""
    return bool(block) and "minHeight: PhoneMetrics.roundButton" not in block and ".padding(.vertical, -Self.whyReach)" in block


def summary_from_the_store(card=None, screen=None):
    """The Summary card draws the Mac reader's own summary (ReaderSummaryStore, `thread/<id>/summary`), never typed text: the card reads the
    store's texts, the screen draws the card and asks the store to load the thread. `card`, `screen`: file texts (the self-test's broken copy)."""
    c = card if card is not None else open(os.path.join(TP, "ThreadPhoneSummary.swift"), encoding="utf-8").read()
    s = screen if screen is not None else screen_text()
    return ("ReaderSummaryStore.shared" in c and "store.texts[threadId]" in c and "ThreadSummaryCard(threadId:" in s
            and "ReaderSummaryStore.shared.load(m, threadId:" in s)


def top_line_guarded(text=None):
    """Drawing C2 (the closed Duo): the open mail draws no top line while the frame draws its keys in the side column (Back, the arrows and
    "n of N" are column keys there). True when ThreadPhoneScreen draws ThreadTopLine only under a guard that reads the frame's column
    (columnEdge and columnPlace == .own), never a size. `text`: the file's text (the self-test's broken copy)."""
    t = text if text is not None else screen_text()
    m = re.search(r"if\s+!(\w+)\s*\{\s*ThreadTopLine\(", t)
    if not m or len(re.findall(r"ThreadTopLine\(", t)) != 1:
        return False
    d = re.search(r"var\s+%s\s*:\s*Bool\s*\{([^}]*)\}" % m.group(1), t)
    return bool(d and "columnEdge != nil" in d.group(1) and "columnPlace == .own" in d.group(1)
                and "arrangement == PhoneArrangementRule.uprightSplit" in d.group(1) and not re.search(r"\d{3}", d.group(1)))


def more_sheet_height(text=None):
    """Fourth phone run: the More sheet asked for the medium height, so "New message" was cut and Junk and Block sender were out of sight;
    frame 28 draws its twelve lines in view. The sheet asks for its rows' measured height. Returns the detents line of ThreadMoreSheet,
    or None when it asks for anything else. `text`: the file's text (the self-test's broken copy)."""
    t = text if text is not None else open(os.path.join(TP, "ThreadPhoneMore.swift"), encoding="utf-8").read()
    body = t.split("struct ThreadMoreSheet", 1)[-1].split("\nstruct ", 1)[0]
    lines = [ln.strip() for ln in body.splitlines() if ".presentationDetents(" in ln]
    ok = len(lines) == 1 and ".height(rowsHeight" in lines[0] and ".medium" not in lines[0]
    return lines[0] if ok else None


CATALOGUE = os.path.join(ROOT, "Sources", "Resources", "Localizable.xcstrings")
LANGUAGES = ("en", "fr", "es", "pt", "de", "it", "nl", "pl", "sv", "da", "nb", "fi", "ja", "zh-Hans")
WORDS_TEXT = re.compile(r'Words\.text\(\s*"((?:[^"\\]|\\.)*)"')


def sentences_not_in_catalogue(extra=None, catalogue_extra=None):
    """Owner, 8 Nov: [words not kept]. Every literal sentence this part passes to Words.text is a key of the catalogue in the 14
    languages; none passes because a lane report lists it. `extra`: a sentence added (the self-test's broken copy). `catalogue_extra`: keys the
    self-test adds as if merged (the part's catalogue-additions.json); the driven run reads the catalogue alone, so it is red until the lead's merge."""
    with open(CATALOGUE, encoding="utf-8") as f:
        cat = json.load(f)["strings"]
    keys = set([extra] if extra else [])
    for name in sorted(os.listdir(TP)):
        if name.endswith(".swift"):
            with open(os.path.join(TP, name), encoding="utf-8") as f:
                keys |= {k.replace('\\"', '"') for k in WORDS_TEXT.findall(f.read()) if "\\(" not in k}
    have = lambda k: set(LANGUAGES) <= set(cat.get(k, {}).get("localizations", {})) or (catalogue_extra is not None and k in catalogue_extra)
    return sorted(k for k in keys if not have(k))


def source_orphans(extra_act=None, doors=None):
    """Acts with no drawn control of the same id, minus the named undrawn doors."""
    files = {f: open(os.path.join(TP, f), encoding="utf-8").read() for f in os.listdir(TP) if f.endswith(".swift")}
    feature = files.pop("ThreadPhoneFeature.swift")
    if extra_act:      # the selftest's broken copy: one act with no drawn control, put inside clickTargets
        feature = feature.replace("func keyBindings", "\"%s\": { _ in true },\n    func keyBindings" % extra_act, 1)
    for socket_only in ("ThreadPhoneProbe.swift", "ThreadSheetProbe.swift"):
        files.pop(socket_only, None)
    drawn = source_drawn(files.values())
    named = UNDRAWN_DOORS if doors is None else doors
    import fnmatch
    return [a for a in source_acts(feature) if a not in named and not any(a == d or fnmatch.fnmatchcase(a, d) for d in drawn)]
OM1, OM2, OM3 = MSG["msg-02"], MSG["msg-04"], MSG["msg-05"]     # three listed mails the steps above leave alone (msg-02 has the drawing's two files)
OM1_FILES = [re.sub(r" \(.*\)$", "", a) for a in OM1["attachments"]]
KEY_WORD_DONE = "Mark done"   # the column/foot key's word for the act: the Mac's (MacFootHints.swift:22), as the inbox's selection key


def waited(step, read, want, ceiling=5.0):
    """A read that waits for the word it wants up to a ceiling (a screen's word follows a tap by 0.1 s or more under load), never for two equal reads."""
    import time

    def f():
        end = time.monotonic() + (0 if getattr(step.ctl, "instant", False) else ceiling)
        while True:
            v = read()
            if v == want or time.monotonic() >= end:
                return v
            time.sleep(0.1)
    return f


def click_when(step, read, want, ax, ceiling=5.0):
    """Presses `ax` once the app serves `want` (up to the ceiling): a sheet's row is pressed only while its sheet is served as up. The press
    is made at the ceiling whatever was read, so an app that never shows the sheet still answers for it (a refused press, a failed case)."""
    def act():
        try:
            waited(step, read, want, ceiling)()
        except (Unreadable, IndexError, KeyError):
            pass
        step.j.ctl.click(ax)
    step._act(act)


class Seen:
    """A case's verdict with the facts it was read from: equal to True or False by its verdict alone, printed with its facts, so a FAIL line
    carries the numbers that decide the cause (int10b: the wide-mail and card lines printed only `got False`)."""

    def __init__(self, ok, facts):
        self.ok, self.facts = bool(ok), facts

    def __eq__(self, other):
        return self.ok == (other.ok if isinstance(other, Seen) else other)

    def __hash__(self):
        return hash(self.ok)

    def __repr__(self):
        return "%r %r" % (self.ok, self.facts)


PAPER_KEYS = ("loaded", "web_view", "natural", "pane", "fit", "shown", "content_w", "box_w", "cut_at_right")
# A bound, not a pause: each wide read returns at its state. The paper is a web view: a page process, a load and the app's measure (round 19:
# the reads ended at 5 s with no measure, load average above 250 on 12 processors).
PAPER_WAIT_S = 30.0


def paper_seen(step, test):
    p = step.ctl.rows("iphone-thread.paper")[0]
    return Seen(test(p), {k: p.get(k) for k in PAPER_KEYS})


def not_cut(p):
    """The live web view (int8): its content at the shown scale is no wider than its box, the box has a width, and the paper measured.
    A paper that never measured reads cut: `cut_at_right` alone is false on natural 0 (ThreadPhoneBodyModel.swift cutAtRight), which let a fit-1 paper pass.
    One point of tolerance: the scroll view's content width is rounded to device pixels."""
    return bool(p["loaded"]) and p["box_w"] > 0 and 0 < p["content_w"] <= p["box_w"] + 1.0 and not p["cut_at_right"]


def set_theme(step, theme):
    """The phone's theme is the simulator's appearance (`xcrun simctl ui <udid> appearance`, as checks/phone-shots.py sets it). The socket's
    `fixture theme` is the Mac's only: Sources/App/WindowControl.swift:168-169 throws on iOS and :177-178 answers "light" whatever is drawn
    (int8: dark asked, light read). On a Mac copy (no RIG_UDID) the socket's verb is the theme."""
    def act():
        own = getattr(step.ctl, "set_appearance", None)
        if own is not None:
            return own(theme)
        udid = os.environ.get("RIG_UDID", "")
        if not udid:
            return step.ctl.send("fixture", "theme", theme)
        try:
            r = subprocess.run(["xcrun", "simctl", "ui", udid, "appearance", theme], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Unreadable("appearance %s: %s" % (theme, e))
        if r.returncode != 0:
            raise Unreadable("appearance %s: %s" % (theme, (r.stdout + r.stderr).strip()[:160]))
    step._act(act)


REPLY_WORDS = "Thank you, that works for us."
RESET_WORDS = "Words left unsaved before the reset"
NEW_LABEL = "Quarterly reviews"
# Frame 31's full record: a flow thread the test engine files through the entry rule, the AI and the exit filter under the built-in view
# needs-reply at every start and reset (FixtureFlow.swift seedFlowMessagesLocked); found by id in that tab, never by a fixed row.
FLOW_KEPT = next((r["id"] for r in FLOW_EXAMPLE if r.get("step") == "kept"), "flow-kept-1")
NEEDS_REPLY = "needs-reply"
DONE_KEY, DRAFT_SIGN = "iphone-thread.key.way-out", "iphone-thread.key.field.draft"     # ThreadPhoneKeys.swift: Done, the field's draft sign          # a name no label of the test engine has
REFUSAL, REFUSAL_CODE = "The mail server asked us to try later.", "451 4.7.1"
# The word the reply screen's Send takes (Sources/Features/QuickReply/QuickReplyModel.swift:154): a plain reply (To, Cc, Bcc and subject
# unchanged) takes `quick-send`; `send` only an expanded reply. Merge 20: this check armed `send`, no send took it, both cards read sent.
FAIL_OP = "quick-send"
SENT_WAIT_S = 60.0      # a bound, not a pause: the read returns at the state. The undo window (docs/CONSTANTS.md UNDO_SEND_DEFAULT_S, 10 s), then
                        # the engine's send; a refusal (`fixture fail-next quick-send`) only exists once the engine tries, after the window (int14b: read at 5 s, too early)


def faults_armed(step):
    """How many test-engine faults are still armed: `fixture digest`'s view line carries `faults=N` (Sources/ControlSocket/FixtureEvents.swift)."""
    view = step.ctl.send("fixture", "digest").get("view", "")
    found = re.search(r"(?:^|;)faults=(\d+)", view)
    if not found:
        raise Unreadable("fixture digest: no faults= in its view line: %r" % view[:120])
    return int(found.group(1))


def reply_cards(step):
    """The reply part's own rows of the thread's sends (state, seconds left in the undo window), as facts beside a card verdict."""
    try:
        return [(c.get("state"), c.get("seconds")) for c in step.ctl.rows("iphone-reply.cards")]
    except Unreadable as e:
        return "unread: %s" % e


def card_shown(step, kind, mark):
    """Round 3: the newest card under the open mail is of `kind`, a scroll ran since `mark`, and the card is in view above the foot bar:
    its bottom at or above the bar's top (the frame's ground under the foot, else the scroll view's bottom), and as much of it as the visible
    area can hold visible below the scroll view's top. Half a point of tolerance (layout rounding)."""
    r = step.ctl.rows("iphone-thread.cards")[0]
    bottom = min(r["view_bottom"], r["bar_top"]) if r["bar_top"] > 0 else r["view_bottom"]
    h = r["cards_bottom"] - r["cards_top"]
    held = min(h, bottom - r["view_top"])
    kinds = kind if isinstance(kind, tuple) else (kind,)
    ok = (bool(r["kinds"]) and r["kinds"][-1] in kinds and r["scrolls"] > mark.get("s", float("inf")) and h > 0
          and r["cards_bottom"] <= bottom + 0.5 and r["cards_bottom"] - held >= r["view_top"] - 0.5)
    facts = {k: r.get(k) for k in ("kinds", "cards_top", "cards_bottom", "view_top", "view_bottom", "bar_top", "scrolls", "pending", "revealing", "cover_moves")}
    # r5 (6560c668f: the draft read 636.79 to 636.79, msg-05's empty slot to the digit, while msg-07 was open): the page and thread that
    # wrote the cards' record, the reports dropped by a page not counted as shown, and the seen record (ThreadPhoneCardFocus.swift row)
    facts.update({k: r.get(k, "unread") for k in ("cards_page", "cards_thread", "cards_dropped", "seen_thread", "seen_kinds", "dropped_page", "dropped_view")})
    facts.update(scrolls_before=mark.get("s"), overlay=step.ctl.uistate().get("overlay"), reply_cards=reply_cards(step))
    # local36: view -393 to 437 with the bar at 772: a scroll view box above the screen's top is not this page at rest (another page of the
    # stack, or a lifted one, wrote the shared record), so cards and bar cannot be compared in it
    facts.update(view_on_screen=r["view_top"] >= 0)
    # round 2 (09eb2d10f: cards 636.79 to 636.79, scrolls 0): the cards' frame is taken only while the page counts as shown
    # (ThreadPhoneCardFocus.swift:161); the stack and the shown page's own record say whether this page counted as shown
    ff = found_facts(step, cards_row=False)
    facts.update(stack=ff.get("stack"), viewport=ff.get("viewport"))
    # r5 round 4 (899a43173: the cards' place 499 under the earlier build's): the page's own scroll place beside the cards' place
    try:
        facts.update(scroll_y=(step.ctl.rows("iphone-thread.drawn") or [{}])[0].get("scroll_y", "unread"))
    except (Unreadable, IndexError, KeyError, TypeError) as e:
        facts.update(scroll_y="unread: %s" % e)
    # round 4 (ae66b5866: the draft card 776.5 to 910.8 under the bar 772, scrolls 1 against 1; the cut's scroll ran, the card stayed):
    # revealCards refuses while ThreadCardFocus.coverMoves (coverClosing || coverMoving || keyboardHeight > 0, ThreadPhoneCardFocus.swift:36-39;
    # ThreadPhoneScreen.swift:144), and the send's cut runs before that test (:132). The frame's own record says whether that held at the read.
    fr = {}
    try:
        fr = (step.ctl.rows("iphone-frame.state") or [{}])[0]
    except (Unreadable, IndexError, KeyError, TypeError):
        pass
    facts.update(cover_closing=fr.get("cover_closing", "unread"), cover_moving=fr.get("cover_moving", "unread"), keyboard_h=fr.get("keyboard_h", "unread"))
    return Seen(ok and r["view_top"] >= 0, facts)


def send_cut_read(step, mark):
    """After a send, within the send's cut: the card's one scroll ran in the cut and without animation, and the card stands in view."""
    r = step.ctl.rows("iphone-thread.cards")[0]
    if "reveal_in_cut" not in r:
        raise Unreadable("not judged: the build serves no reveal_in_cut on iphone-thread.cards (it predates the send's cut)")
    s = card_shown(step, ("waiting", "sending"), mark)
    return Seen(s.ok and r["reveal_in_cut"] and not r["reveal_animated"],
                dict(s.facts, reveal_in_cut=r["reveal_in_cut"], reveal_animated=r["reveal_animated"]))


def card_in_view(step, kind, mark, ceiling=5.0):
    """card_shown waited for; NOT JUDGED (with the boxes) when the scroll view's box stayed off the screen: no true reading of the page."""
    def read():
        # round 5: the card is judged once the app's motion is over: no cover moving, no reveal running (served on iphone-thread.cards);
        # a reveal still `pending` then is wrong, not late (it is printed in the line)
        # the stand-in's send clock counts the cards row's reads, so its instant run skips this one read (the device run makes it)
        if not getattr(step.ctl, "instant", False):
            settled(step, lambda: (lambda r: (("cover_moves" not in r) or (not r.get("cover_moves") and not r.get("revealing")),
                    {k: r.get(k) for k in ("pending", "revealing", "cover_moves", "scrolls")}))((step.ctl.rows("iphone-thread.cards") or [{}])[0]), "the card's motion")
        seen = waited(step, lambda: card_shown(step, kind, mark), True, ceiling=ceiling)()
        if not seen.ok and seen.facts.get("view_on_screen") is False:
            raise Unreadable("not judged: the scroll view's box is off the screen (view_top %s, view_bottom %s), not the page at rest: %s"
                             % (seen.facts.get("view_top"), seen.facts.get("view_bottom"), seen.facts))
        return seen
    return read


def done_seen(step):
    """Done went back to the inbox; when it did not, the open mail's facts (which message it acts on, its failure line, its pages and sheet)."""
    surface = step.ctl.uistate().get("surface")
    rows = step.ctl.rows("iphone-thread.open")
    facts = {"surface": surface}
    if rows:
        facts.update({k: rows[0].get(k) for k in ("message", "failure", "pages", "sheet", "in_inbox", "archived")})
    return Seen(surface == "iphone-inbox", facts)


def card_above_capsule(step):
    try:
        f = step.ctl.measure("iphone-frame.undo")["frame"]
    except Unreadable as e:
        raise Unreadable("not judged: no drawn capsule (%s)" % e)
    r = step.ctl.rows("iphone-thread.cards")[0]
    return Seen(r["cards_bottom"] <= float(f["y"]) + 0.5, {"cards_bottom": r["cards_bottom"], "capsule_top": f["y"], "capsule_h": f.get("h")})


def drawn_through_the_pop(step, seconds=0.6, every=0.05):
    """The distinct mails the screen draws from the act to past the pop's end, read from `rows iphone-thread.drawn` (served while leaving)."""
    import time
    model = isinstance(step.ctl, ModelCtl)
    seen, end, n, facts = [], time.time() + (0 if model else seconds), 0, {}
    while True:
        r = step.ctl.rows("iphone-thread.drawn")
        x = r[0].get("shown_message") if r else None
        if r and not facts:
            facts.update(leaving=r[0].get("leaving"), overlay=step.ctl.uistate().get("overlay"))
        n += 1
        if x not in seen:
            seen.append(x)
        if time.time() >= end and n >= 6:     # at least six readings, the stand-in's too
            facts["seen"] = seen
            return seen, facts
        if not model:
            time.sleep(every)


def gaps(step):
    """The two C2 gaps in the app's points, from the boxes the screen measured (`rows iphone-thread.drawn`), each with what it compared."""
    rested(step.ctl)                      # rule R3
    d = step.ctl.rows("iphone-thread.drawn")[0]
    scale = float((step.ctl.rows("iphone-frame.state") or [{}])[0].get("scale") or 1.0) or 1.0
    g1 = (d.get("folds_top", -1) - d.get("summary_bottom", -1)) / scale
    g2 = (d.get("head_mid", -1) - d.get("folds_bottom", -1)) / scale
    facts = {k: d.get(k) for k in ("summary_bottom", "folds_top", "folds_bottom", "head_mid")}
    return {"summary_to_folds": Seen(abs(g1 - GAP_SUMMARY_FOLDS) <= GAP_SLACK, dict(facts, gap=round(g1, 1), drawn=GAP_SUMMARY_FOLDS)),
            "folds_to_head": Seen(abs(g2 - GAP_FOLDS_HEAD) <= GAP_SLACK_HEAD, dict(facts, gap=round(g2, 1), drawn=GAP_FOLDS_HEAD))}


GAP_SUMMARY_FOLDS, GAP_SLACK = 4.0, 1.5          # `.sumc` margin-bottom 4 (the hairline is inside the list's top)
GAP_FOLDS_HEAD, GAP_SLACK_HEAD = 31.5, 2.5       # `.msg` padding-top 14 + half the drawn head row (35); the Mac's name lines make ours 39


MSG_FIRST_ID = "msg-first"     # the stand-in's first earlier message id (printed only)


def scroll_place(step):
    """`scroll_y` on `rows iphone-thread.drawn` after a scroll: over 0, and within 1 point on a second read 0.4 s later; `first_visible`
    printed. NOT JUDGED when the build serves no `scroll_y` (a build before it)."""
    import time
    a = step.ctl.rows("iphone-thread.drawn")[0]
    if "scroll_y" not in a:
        raise Unreadable("not judged: the drawn row serves no scroll_y (this build predates it)")
    vh = (step.ctl.rows("iphone-thread.subject") or [{}])[0].get("viewport_height", -1)
    if a.get("content_h", -1) > 0 and vh > 0 and a["content_h"] <= vh + 1:
        raise Unreadable("not judged: the page fits its view (content %.0f, view %.0f): nothing can scroll" % (a["content_h"], vh))
    # local36 read 0.0 then 199.3: the first read came before the row's scroll had moved (it is animated, WhooshMotion.unfold). "Steady"
    # asks the place at REST: wait until it moved, then two reads 0.4 s apart within a point
    still = isinstance(step.ctl, OpenMailModel)
    end = time.monotonic() + (0 if still else 3.0)
    while float(a.get("scroll_y", 0)) <= 0 and time.monotonic() < end:
        time.sleep(0.1)
        a = step.ctl.rows("iphone-thread.drawn")[0]
    prev = a
    for _ in range(0 if still else 20):          # at rest: two reads 0.2 s apart within a point, at most 4 s
        time.sleep(0.2)
        a = step.ctl.rows("iphone-thread.drawn")[0]
        if abs(float(a["scroll_y"]) - float(prev["scroll_y"])) <= 1.0:
            break
        prev = a
    time.sleep(0.0 if still else 0.4)
    b = step.ctl.rows("iphone-thread.drawn")[0]
    y1, y2 = float(a["scroll_y"]), float(b.get("scroll_y", -1))
    return Seen(y1 > 0 and abs(y1 - y2) <= 1.0, {"scroll_y": [round(y1, 1), round(y2, 1)], "first_visible": b.get("first_visible"),
                                                 "row_scroll": b.get("row_scroll")})


def summary_laid(step):
    r = (step.ctl.rows("iphone-thread.summary") or [{}])[0]
    if "text_w_widest" not in r or r.get("inner_w", -1) < 0 or r.get("text_w", -1) < 0:
        raise Unreadable("not judged: no laid summary served (a build before it, or no summary shown): %s" % r)
    ok = r["text_w"] <= r["inner_w"] + 0.5 and r["text_w_widest"] <= r["inner_w"] + 0.5
    return Seen(ok, {k: r.get(k) for k in ("inner_w", "text_w", "text_w_widest", "text_lines")})


def layout(step):
    """`rows iphone-thread.layout` (the title, the chips' line, the Summary card, the header card's lines); NOT JUDGED on a build without it."""
    rest = rested(step.ctl)               # rule R3: read at rest; an empty read at rest is judged with this
    r = step.ctl.rows("iphone-thread.layout")
    if not r:
        raise Unreadable("not judged: the build serves no iphone-thread.layout row (it predates OM5 and OM6)")
    return dict(r[0], rest=rest)


def near(value, drawn, name, within=1.0):
    return Seen(value >= 0 and abs(value - drawn) <= within, {name: round(value, 1), "drawn": drawn, "within": within})


def title_in_view(step):
    """The title's top inside the open mail's visible area, near its top (`rows iphone-thread.subject` title_y against `iphone-thread.cards`
    view_top), with what was compared."""
    rested(step.ctl)                      # rule R3
    sub, cards = step.ctl.rows("iphone-thread.subject"), step.ctl.rows("iphone-thread.cards")
    if not sub or not cards:
        return Seen(False, {"subject": bool(sub), "cards": bool(cards)})
    y, top = sub[0].get("title_y", -1), cards[0].get("view_top", 0)
    return Seen(top - 0.5 <= y <= top + TITLE_IN_VIEW_PT, {"title_y": y, "view_top": top, "scrolls": cards[0].get("scrolls")})


TITLE_IN_VIEW_PT = 160.0   # the title's top stands within this of the view's top when the mail shows its top (the top line and the inset above it)


def frame_state(step, key):
    return lambda: step.ctl.rows("iphone-frame.state")[0][key]


def field_text(step):
    """What the search field holds now (`rows iphone-search.field` text, SearchPhoneRows.swift:58)."""
    return (step.ctl.rows("iphone-search.field") or [{}])[0].get("text")


def served_keys(step):
    """The frame's keys the search serves now (`rows iphone-search.state` set_keys; the probe of 23 Nov 22:13 read iphone-search.key.field,
    .key.way-out, .key.tools.0 and .1 there). Empty when the row serves none."""
    try:
        return list((step.ctl.rows("iphone-search.state") or [{}])[0].get("set_keys") or [])
    except Unreadable:
        return []


def focus_search_field(step):
    """The field a person taps: the frame's field key when the search serves it (the probe of 23 Nov: `iphone-search.field` refused, "nothing to
    click", on the plain phone and on the closed Duo), else the screen's own field. Round 3 (bed0025be line 69: iphone-search.key.field listed
    in set_keys right after the search opened, and refused "nothing to click"): set_keys is the search's model, the press goes to the keys the
    frame has drawn; the frame key is pressed once `rows iphone-frame.state` keys holds it (waited; at the ceiling it is pressed anyway, and
    a refusal is named by every-press-answered)."""
    def act():
        if "iphone-search.key.field" in served_keys(step):
            # unit C5: waited for the key drawn OR the search's field already holding the keyboard (search_up's field_held: find_focus_of
            # iphone-search and keyboard_h > 0, the raised field that draws no key); held and not drawn, nothing is pressed
            def seen():
                f = search_up(step)[1]
                return "iphone-search.key.field" in (f.get("frame_keys") or []) or bool(f.get("field_held"))
            waited(step, seen, True)()
            f = search_up(step)[1]
            if f.get("field_held") and "iphone-search.key.field" not in (f.get("frame_keys") or []):
                return
            step.click("iphone-search.key.field")
        else:
            step.click("iphone-search.field")
    step._act(act)


def search_focused(step):
    """A search field holds the keyboard: `rows iphone-frame.state` find_focus (the typing field's FocusState for the screen on top) and
    keyboard_h (the keyboard's own box, 0 when down), PhoneFrameFeature.swift:135 and :171 of the local build's frame."""
    r = (step.ctl.rows("iphone-frame.state") or [{}])[0]
    try:
        kh = float(r.get("keyboard_h") or 0)
    except (TypeError, ValueError):
        kh = 0.0
    return Seen(r.get("find_focus") is True and kh > 0, {k: r.get(k) for k in ("surface", "arrangement", "find_focus", "find_flag", "keyboard_h")})


def search_focus_wait(step):
    """Waits until the search field holds the keyboard; the last read (a Seen) is kept, so a step can type only when it came."""
    seen = {}
    def read():
        v = waited(step, lambda: search_focused(step), True)()
        seen["ok"], seen["read"] = v == True, v
        return v
    return seen, read


def type_into_search(step, words, name):
    """The lead's repair (24 Nov): a `type` sent before a field holds the focus falls into the shared buffer (FeatureModule.swift:107-114).
    The case `name` waits on the frame's find_focus True and keyboard_h above 0; without them it fails with what the frame served and
    nothing is typed."""
    seen, read = search_focus_wait(step)
    step.expect(name, read, True)
    if seen.get("ok"):
        step.type(words)


def fresh_field(step, name):
    """The lead's ruling (23 Nov, line 7: found_words ['quotequotelogo', '0.84 eur']): a step that types in the search clears the field first
    when the clear control is shown (the search serves it only while the field holds words, SearchPhoneFeature.swift:63), then states that the
    field holds nothing before it types."""
    def clear():
        if not field_text(step):
            return
        if "iphone-search.key.way-out" in served_keys(step):
            # the probe of 23 Nov: the screen's own clear is not served; the way out the frame serves ends the search, and the search opened
            # again from the inbox starts empty (SearchPhoneModel.swift:109-117). The lead's repair (24 Nov): the frame's way-out slot is
            # the search's only while the app stands on the search (`uistate` surface, read first); elsewhere nothing is pressed.
            here = waited(step, lambda: step.ctl.uistate().get("surface"), "iphone-search")()
            seen["surface"] = here
            if here != "iphone-search":
                seen["way_out"] = "not pressed: the app stands on %s" % here
                return
            seen["way_out"] = "iphone-search.key.way-out"
            step.click("iphone-search.key.way-out")
            # r5 (6560c668f: way-out, open and the field pressed with no read between; the phrase step then met a search still active):
            # each press waits for the app to serve the last one's end, within the bound; never served is late, never judged wrong
            ok, facts = served_within(step, lambda: search_ended(step))
            if not ok:
                seen["late"], seen["after_way_out"] = "the search's way out did not end the search within %.0f s" % SETTLE_CEILING_S, facts
                return
            step.click("iphone-search.open")
            ok, facts = served_within(step, lambda: search_up(step))
            seen["after_open"] = facts
            if not ok:
                seen["late"] = "the search opened again did not stand up within %.0f s" % SETTLE_CEILING_S
                return
            # unit C5: the search stood up with its field already holding the keyboard and no field key drawn (the raised field): nothing
            # to press, the field goes on as focused (the typing cases still wait on find_focus and keyboard_h themselves)
            if facts.get("field_held") and "iphone-search.key.field" not in (facts.get("frame_keys") or []):
                seen["field"] = "not pressed: the field holds the keyboard (find_focus_of %r, keyboard_h %r)" % (
                    facts.get("find_focus_of"), facts.get("keyboard_h"))
                return
            step.click("iphone-search.key.field" if "iphone-search.key.field" in served_keys(step) else "iphone-search.field")
        else:
            step.click("iphone-search.field.clear")
    seen = {}
    step._act(clear)

    def read():
        if seen.get("late"):
            raise Unreadable("not judged: late: %s: %s" % (seen["late"], dict(seen)))
        return (lambda t: Seen(t == "", dict(seen, text=t)))(field_text(step))
    step.expect(name, read, True)


def served_within(step, done):
    """Reads `done` (returns (ok, facts)) until ok, within SETTLE_CEILING_S (one read on the instant stand-in): (ok, facts), never raises.
    A bound on the app's own served state, never a verdict's time (r5)."""
    import time
    end = time.monotonic() + (0 if getattr(step.ctl, "instant", False) else SETTLE_CEILING_S)
    while True:
        try:
            ok, facts = done()
        except (Unreadable, IndexError, KeyError, TypeError) as e:
            ok, facts = False, {"unread": str(e)[:160]}
        if ok or time.monotonic() >= end:
            return ok, facts
        time.sleep(0.1)


def search_ended(step):
    """The search's way out finished: rows iphone-search.state active False and the screen word no longer the search's."""
    a = (step.ctl.rows("iphone-search.state") or [{}])[0].get("active")
    here = step.ctl.uistate().get("surface")
    return a is False and here != "iphone-search", {"search_active": a, "surface": here}


def search_up(step):
    """The search opened: active True, the screen word the search's, and, when the search sets the field key, that key drawn by the frame OR
    the search's field holding the keyboard. Unit C5 (the lead's probe s102 on 159b5e7ac, 11 of 11 passes: active True, set_keys with the
    field key, frame keys [], find_focus_of iphone-search, keyboard_h 328; the pictures show the raised field, its caret and Cancel inside it):
    with the keyboard up the frame draws the field raised and no key slot (PhoneFootFind.swift), so the field key never comes; the field then
    counts as standing only when `rows iphone-frame.state` names the search's field as the focus (find_focus_of) AND keyboard_h > 0. No key
    drawn and no field holding the keyboard, or the focus named while the keyboard never rises: not up (late at the bound, as before).
    The facts carry `field_held` (the second way) for the callers that press the field."""
    st = (step.ctl.rows("iphone-search.state") or [{}])[0]
    here = step.ctl.uistate().get("surface")
    fr = (step.ctl.rows("iphone-frame.state") or [{}])[0]
    drawn = list(fr.get("keys") or [])
    try:
        kh = float(fr.get("keyboard_h") or 0)
    except (TypeError, ValueError):
        kh = 0.0
    held = fr.get("find_focus_of") == "iphone-search" and kh > 0
    want = "iphone-search.key.field" in (st.get("set_keys") or [])
    ok = st.get("active") is True and here == "iphone-search" and (not want or "iphone-search.key.field" in drawn or held)
    return ok, {"search_active": st.get("active"), "surface": here, "set_keys": st.get("set_keys"), "frame_keys": drawn,
                "find_focus_of": fr.get("find_focus_of"), "keyboard_h": fr.get("keyboard_h"), "field_held": held}


def back_done(step):
    """A Back from a mail finished, as the app serves it: no mail page on the root's stack (`rows iphone-reply.state` stack, nav.path)
    and no cover moving (`rows iphone-frame.state` cover_moving, cover_closing; a build that serves neither counts as still)."""
    stack = (step.ctl.rows("iphone-reply.state") or [{}])[0].get("stack")
    fr = (step.ctl.rows("iphone-frame.state") or [{}])[0]
    ok = isinstance(stack, str) and "iphone-thread" not in stack.split(">") and not fr.get("cover_moving") and not fr.get("cover_closing")
    return ok, {"stack": stack, "cover_moving": fr.get("cover_moving", "unread"), "cover_closing": fr.get("cover_closing", "unread")}


def starts_from_the_inbox(step):
    """r5 (6560c668f: the phrase step started on a search still active holding 'logo' that the preview step left, and judged the cascade:
    field-empty, field-focused, phrase-marked-once, every-press-answered). A search step starts from the inbox with the search closed and no
    mail up: it waits for the app to serve that (`uistate` surface, `rows iphone-search.state` active, the root's stack) within the bound.
    Never served: every case of the step says where it started and is not judged; its presses still run, in the check's order.
    Unit C6, rule R2 (every step starts from rest, whatever the step before it left; run 2 of 08a0f17ac: 43 NOT JUDGED after one step's
    FAIL): the step BRINGS the app there first, by the drawn ways out of the screen on top (the composer's Cancel, the reply's way out, a
    sheet's Escape, the mail's Back, the search's Cancel or way out, the Mailboxes screen's Back, the inbox's search when the search is
    still active under it), each pressed through the R1 wait and followed by the app's answer; then it waits for the start, as before."""
    if step.j.ctl is None:
        return
    ctl = step.j.ctl
    clk, bound = clock_of(ctl), bound_of(ctl)
    t0 = clk.now()
    end = t0 + bound

    def read():
        try:
            u = ctl.uistate()
            here, ov = u.get("surface"), u.get("overlay")
            a = (ctl.rows("iphone-search.state") or [{}])[0].get("active")
            stack = (ctl.rows("iphone-reply.state") or [{}])[0].get("stack")
            moving = bool((lambda f: f.get("cover_moving") or f.get("cover_closing"))(frame_row(ctl)))
        except (Unreadable, IndexError, KeyError, TypeError, AttributeError) as e:
            return False, {"unread": str(e)[:160]}
        ok = here == "iphone-inbox" and not ov and a is False and isinstance(stack, str) and "iphone-thread" not in stack.split(">") and not moving
        return ok, {"surface": here, "overlay": ov, "search_active": a, "stack": stack, "moving": moving}

    def poll(until, stop):
        while True:
            ok, facts = read()
            if until(ok, facts) or clk.now() >= stop:
                return ok, facts
            clk.sleep(0.1)
    ok, facts = poll(lambda o, f: o, min(end, t0 + START_GRACE_S))
    pressed = []
    while not ok and len(pressed) < MAX_WAYS_OUT and (bound == 0 or clk.now() < end):
        w = way_out(ctl, facts)
        if w is None:
            ok, facts = poll(lambda o, f: o, end)
            break
        kind, what = w
        try:
            (ctl.key if kind == "key" else ctl.click)(what)
            pressed.append(what)
        except Unreadable as e:
            pressed.append("%s REFUSED (%s)" % (what, str(e)[:100]))
        before = {k: v for k, v in facts.items() if k != "moving"}
        ok, facts = poll(lambda o, f: o or ({k: v for k, v in f.items() if k != "moving"} != before and not f.get("moving")), end)
    step.start = dict(facts, ways_out=pressed)
    if ok:
        return
    reason = ("not judged: the step starts from %s, not the inbox with the search closed and no mail up (the state the step before it left); "
              "ways out pressed %s; waited %.1f s" % (facts, pressed, clk.now() - t0))
    record = step._record

    def unjudged():
        raise Unreadable(reason)
    step._record = lambda name, fn: record(name, unjudged)


def way_out(ctl, s):
    """Rule R2: the drawn way out of the screen on top, from the state `s` read (surface, overlay, search_active, stack), as (kind, what) or
    None when no way out is drawn for it. Each is the control a person uses there (the check's own steps press the same ones)."""
    here, ov, a, stack = s.get("surface"), s.get("overlay"), s.get("search_active"), s.get("stack")
    parts = stack.split(">") if isinstance(stack, str) else []
    if ov == "iphone-composer":
        return "click", composer_way_out(ctl)      # ruling M2.10: the column's Cancel on a Duo (unit D4), the page's on the phone
    if ov == "iphone-reply" or here == "iphone-reply":
        return "click", "iphone-reply.key.way-out"
    if here == "iphone-thread" or ov == "iphone-thread" or "iphone-thread" in parts:
        try:
            sheet = (ctl.rows("iphone-thread.open") or [{}])[0].get("sheet")
        except (Unreadable, IndexError, KeyError, TypeError):
            sheet = ""
        return ("key", "Escape") if sheet else ("click", "iphone-thread.back")
    if here == "iphone-search" and a:
        try:
            cancel = (ctl.rows("iphone-search.field") or [{}])[0].get("cancel")
        except (Unreadable, IndexError, KeyError, TypeError):
            cancel = ""
        return "click", cancel or "iphone-search.key.way-out"
    if here == "iphone-mailboxes":
        return "click", "iphone-mailboxes.key.way-out"
    if here == "iphone-inbox" and a is True:
        return "click", "iphone-search.open"                 # the search still active under the inbox: shown again, then left by its way out
    return None


def checked(step):
    """The lead's ruling (23 Nov, device run 4bb27f9d3: a refused Cancel passed in silence and the field kept every word): every press of the
    step prints its answer on the error stream (a device run only), and a refused press is kept by the control's name for every-press-answered."""
    step.refused = []
    def click(ax):
        if step.j.ctl is None:
            return
        try:
            step.j.ctl.click(ax)
            said = "answered"
        except Unreadable as e:
            step.refused.append(ax)
            said = "REFUSED %s" % e
        if not getattr(step.j.ctl, "instant", False):
            sys.stderr.write("PRESS %s %s: %s\n" % (step.id, ax, said))
    step.click = click
    return step


def reply_ready(step, words):
    """The reply screen serves the typed words and its Send: rows iphone-reply.state is_open, on_top, can_send, text (ReplyPhoneProbe.swift:31-36)."""
    r = (step.ctl.rows("iphone-reply.state") or [{}])[0]
    return Seen(r.get("is_open") is True and r.get("on_top") is True and r.get("can_send") is True and words in (r.get("text") or ""),
                {k: r.get(k) for k in ("is_open", "on_top", "can_send", "text")})


REPLY_TYPE_CASES = ("reply-editing-before-the-draft-words", "reply-editing-before-the-sent-words", "reply-editing-before-the-refused-words")


def reply_editing(step):
    """The reply takes a `type` only when ReplyPhoneFeature.typeText accepts it (ReplyPhoneFeature.swift:16-28): the surface is the reply's
    (hasFocus), the reply is open and its phase is editing; else the letters fall into the shared buffer (FeatureModule.swift:113). Read from
    `rows iphone-reply.state` surface, is_open, on_top, phase (ReplyPhoneProbe.swift:31-35); ai_phase and header_open are printed with it,
    as the header and the AI fields take letters first when they hold the focus (ReplyPhoneFeature.swift:19-23)."""
    r = (step.ctl.rows("iphone-reply.state") or [{}])[0]
    ok = r.get("surface") == "iphone-reply" and r.get("is_open") is True and r.get("on_top") is True and r.get("phase") == "editing"
    return Seen(ok, {k: r.get(k) for k in ("surface", "is_open", "on_top", "phase", "ai_phase", "header_open", "text")})


def type_into_reply(step, words, name):
    """The lead's repair (24 Nov, device run of 0c5503a74: send-served read text '' after the third reply's `type`): before typing, the case
    `name` waits until the reply serves the editing phase on its own surface; when it never comes within the wait, the case fails with what
    the row served and nothing is typed (the app's fault told from the steps')."""
    seen = {}
    def read():
        v = waited(step, lambda: reply_editing(step), True)()
        seen["ok"] = v == True
        return v
    step.expect(name, read, True)
    if seen.get("ok"):
        step.type(words)


def every_press_answered(step):
    step.expect("every-press-answered", lambda: Seen(not step.refused, {"refused": list(step.refused)}), True)


def leave_search(step, name):
    """Leaves the search as a person does in the state the screen is in: the way out the screen serves NOW (rows iphone-search.field `cancel`,
    Cancel beside the field with the keyboard up; on the closed Duo the frame's column key), read before the press. No way out served is a
    failed case naming what the screen serves instead (a finding for the lead, never a step around it). The search is then not active."""
    seen = {}
    def leave():
        # the lead's repair (24 Nov, the preview step ended on iphone-mailboxes): the way out is pressed only while the app stands on the
        # search (`uistate` surface, read first, waited for after the Back's pop); elsewhere nothing is pressed and the case names the surface
        # r5 (6560c668f: surface_before iphone-inbox after a 5 s wait on the word itself, late and wrong not told apart): the word is read
        # once the Back finished as the app serves it (no mail page on the stack, no cover moving), within the bound
        ok, facts = served_within(step, lambda: back_done(step))
        seen["back"] = facts
        if not ok:
            seen["late"], seen["pressed"] = "the Back did not finish within %.0f s" % SETTLE_CEILING_S, ""
            return
        seen["surface_before"] = step.ctl.uistate().get("surface")
        if seen["surface_before"] != "iphone-search":
            seen["pressed"] = ""
            return
        fr = (step.ctl.rows("iphone-search.field") or [{}])[0]
        st = (step.ctl.rows("iphone-search.state") or [{}])[0]
        seen.update(cancel=fr.get("cancel", ""), way_out=fr.get("way_out", ""), foot=fr.get("foot", []), keyboard=st.get("keyboard"), column=st.get("column"))
        seen["set_keys"] = list(st.get("set_keys") or [])
        # Round 2 (device run of 09eb2d10f: way-out pressed with the keyboard down, surface_after iphone-mailboxes): on a phone the search's
        # way-out slot is Cancel only while the keyboard is up; with it down the slot is Mailboxes (SearchPhoneKeys.swift:32-36, served as
        # `way_out` and `cancel` by SearchPhoneRows.swift:64-66). Cancel (or the closed Duo's column key) when served; else the person's way
        # back with the keys the screens serve: Mailboxes, then the Mailboxes screen's Back (MailboxesPhoneKeys.swift:29, showInbox), each
        # pressed only once its screen serves it (`uistate` surface, `rows iphone-frame.state` keys).
        way_keys = set(seen["set_keys"]) | set(seen["foot"])
        if fr.get("cancel"):
            seen["pressed"] = fr["cancel"]
            step.click(fr["cancel"])
        elif st.get("column"):
            seen["pressed"] = "iphone-search.key.way-out"
            step.click("iphone-search.key.way-out")
        elif fr.get("way_out") == "Mailboxes" and "iphone-search.key.way-out" in way_keys:
            seen["pressed"] = "iphone-search.key.way-out"
            step.click("iphone-search.key.way-out")
            seen["then_on"] = waited(step, lambda: step.ctl.uistate().get("surface"), "iphone-mailboxes")()
            keys = waited(step, lambda: "iphone-mailboxes.key.way-out" in ((step.ctl.rows("iphone-frame.state") or [{}])[0].get("keys") or []), True)()
            seen["mailboxes_back_served"] = keys
            if seen["then_on"] == "iphone-mailboxes" and keys:
                seen["pressed"] += " then iphone-mailboxes.key.way-out"
                step.click("iphone-mailboxes.key.way-out")
        else:
            seen["pressed"] = ""
    step._act(leave)
    if name is None:
        return
    def late():
        if seen.get("late"):
            raise Unreadable("not judged: late: %s: %s" % (seen["late"], dict(seen)))
    step.expect(name + "-on-its-screen", lambda: late() or Seen(seen.get("surface_before") == "iphone-search", dict(seen)), True)

    def left():
        late()
        if seen.get("surface_before") != "iphone-search":
            # r5: no way out was pressed (the app stood elsewhere after the Back): the case before this one judges that; this one has no press
            raise Unreadable("not judged: no way out pressed: after the Back the app stood on %s (%s-on-its-screen judges it): %s"
                             % (seen.get("surface_before"), name, dict(seen)))
        return (lambda st, here: Seen(st.get("active") is False and bool(seen.get("pressed")) and here != "iphone-mailboxes",
                dict(seen, active=st.get("active"), surface_after=here)))((step.ctl.rows("iphone-search.state") or [{}])[0],
                step.ctl.uistate().get("surface"))
    step.expect(name, left, True)


def drive_found(j):
    """D7 (drawing O3): the mail opened from a search marks the found words in its text (the Mac's PassageMark); opened from the list, none."""
    f = checked(j.step("IP-openmail-found", "A mail opened from a search marks its found words; from the list it marks none"))
    starts_from_the_inbox(f)
    f.click("iphone-search.open")
    focus_search_field(f)
    fresh_field(f, "field-empty-before-typing")
    type_into_search(f, FOUND_WORD, "field-focused-before-typing")
    f.click("iphone-search.field.submit")
    f.click("iphone-search.results.0")
    mail_on_screen(f, R1["id"])                         # ruling C6.9
    f.expect("search-open-marks-the-words", waited(f, lambda: found_marks(f) > 0, True), True)
    # b1b4cdc3e (the opened Duo, French): the design thread is found by "Quote" in its subject and "quote" in its file's name; its text says
    # "Please find the signed quote attached": that word is marked too, whatever place the engine found it in first
    f.expect("marks-the-text-whatever-the-place", waited(f, lambda: found_marks(f) > 0, True), True)
    # the Mac reader's own move (ReaderPane.swift:103, :160): the first found word stands in the visible part of the mail, above the keyboard
    f.expect("first-mark-in-view", after_move(f, lambda: first_mark_in_view(f)), True)
    # Round 2 (09eb2d10f: mark_top -1, found_move '', the move never passed its first line): the test copy's scroll door is taken only by a
    # page that counts as shown (ThreadPhoneScreen.swift:97, `page.shown`), the guard the move has at ThreadPhoneFound.swift:124. Taken (the
    # page scrolled to 200): the page counts as shown at rest, and the move was never called (ThreadPhoneBody.swift:77-78, no paragraph box).
    # Not taken: the page on the screen does not count as shown (ThreadPageBox.shown, ThreadPhonePage.swift:16).
    f.click("iphone-thread.test.scroll.200")
    f.expect("shown-page-takes-the-scroll", waited(f, lambda: (lambda y: Seen(y >= 150.0, dict({"scroll_y": y}, **found_facts(f))))(page_scroll(f)), True), True)
    # Ruling R11: the Back key names where Back lands: over the search, the Mac's "Results"; Back then lands on the results
    said = {}
    f.expect("back-names-the-results", lambda: back_word_seen(f, said, RESULTS_WORD), True)
    f.click("iphone-thread.back")
    f.expect("back-lands-on-the-results", lambda: back_landed(f, said, "iphone-search"), True)
    leave_search(f, "search-left")
    f.click("iphone-inbox.list.row.%d" % row_of(f, R1["id"]))
    # ruling C6.9 with no mail named: the row is found by its place at the press (row_of, 0 when the mail is not listed; on the stand-in,
    # whose `fixture reset` gives no snoozed mail back, that is msg-03), so the open is judged by the screen word, stack and foot only
    mail_on_screen(f)
    f.expect("list-open-marks-nothing", waited(f, lambda: found_marks(f), 0), 0)
    f.expect("list-open-at-the-top", lambda: (lambda d: Seen(float(d.get("scroll_y", 0)) < 1.0, {"scroll_y": d.get("scroll_y")}))(
             f.ctl.rows("iphone-thread.drawn")[0]), True)
    # R11: opened from the list, the key names the list's title (the inbox, every account: "All inboxes"); Back lands on that list
    said_list = {}
    f.expect("back-names-the-list", lambda: back_word_seen(f, said_list, LIST_WORD), True)
    f.click("iphone-thread.back")
    f.expect("back-lands-on-the-list", lambda: back_landed(f, said_list, "iphone-inbox"), True)
    opens_agreed(f)
    every_press_answered(f)


RESULTS_WORD = "Results"         # the Mac's word for the search's result list (SearchMacRows.swift:130), ruling R11
LIST_WORD = "All inboxes"        # the inbox's title with no account picked (InboxPhoneState title, the Mac's SidebarState name)


def back_word_seen(step, said, want):
    """The Back key's word as drawn (`rows iphone-thread.top` back: ThreadTopLine and the row read ThreadPhoneWords.backWord), read on the
    open mail on top, waited for within the bound; kept in `said` for the landing case."""
    ok, facts = served_within(step, lambda: (lambda r, here: (here == "iphone-thread" and bool(r.get("back")), {"back": r.get("back"), "surface": here}))(
                              (step.ctl.rows("iphone-thread.top") or [{}])[0], step.ctl.uistate().get("surface")))
    if not ok:
        raise Unreadable("not judged: late: the open mail's top line served no Back word within %.0f s: %s" % (SETTLE_CEILING_S, facts))
    said.update(facts)
    return Seen(facts["back"] == want, facts)


def back_landed(step, said, want):
    """Back landed where its word said: judged once the Back finished as the app serves it (back_done), the screen word then."""
    if "back" not in said:
        raise Unreadable("not judged: the Back key's word was not read before the press: %s" % said)
    ok, facts = served_within(step, lambda: back_done(step))
    if not ok:
        raise Unreadable("not judged: late: the Back did not finish within %.0f s: %s" % (SETTLE_CEILING_S, facts))
    here = step.ctl.uistate().get("surface")
    return Seen(here == want, dict(facts, surface=here, word=said.get("back")))


def drive_preview(j):
    """The lead's ruling (23 Nov): on two panes the right half is ONE thread page whose mail changes in place. A longer word for the mail already
    shown changes only the passage (the person's scroll stays); another mail shows its own top."""
    v = checked(j.step("IP-openmail-preview", "A preview of the same mail keeps the page; another mail shows its top"))
    starts_from_the_inbox(v)
    v.click("iphone-search.open")
    focus_search_field(v)
    fresh_field(v, "field-empty-before-typing")
    type_into_search(v, FOUND_WORD[:-1], "field-focused-before-typing")
    v.click("iphone-search.field.submit")
    v.click("iphone-search.results.0")
    mail_on_screen(v, R1["id"])                         # ruling C6.9
    v.click("iphone-thread.test.scroll.200")            # the person's own scroll (the test copy's door counts as the person)
    # The lead's ruling (23 Nov, device lines 4 to 6: surface iphone-search, no overlay): on two panes the mail page stays beside the search and
    # its mail changes in place; on one pane the search sits UNDER the pushed mail, so the step does what a person does there: back from the
    # mail to the search, the other word, result 0, then the new mail's page. The frame's served arrangement chooses (PhoneArrangementRule).
    panes = {}
    v._act(lambda: panes.update(arrangement=(v.ctl.rows("iphone-frame.state") or [{}])[0].get("arrangement")))
    if panes.get("arrangement") != "two-panes":
        # one pane (the device run of 0c5503a74: iphone-search.key.field REFUSED, "nothing to click", with the mail up): a person goes Back
        # to the search and types more there; the same result then opens a NEW page, so the person's scroll of the page left cannot be kept
        v.click("iphone-thread.back")
    focus_search_field(v)
    type_into_search(v, FOUND_WORD[-1], "field-focused-before-the-longer-word")
    v.click("iphone-search.field.submit")
    v.click("iphone-search.results.0")                  # the same mail, a longer word
    mail_on_screen(v, R1["id"])
    if panes.get("arrangement") == "two-panes":
        v.expect("same-mail-keeps-the-scroll", waited(v, lambda: page_scroll(v) >= 150.0, True), True)
    else:
        not_here(v, "same-mail-keeps-the-scroll", PREVIEW_ONE_PANE_REASON, panes.get("arrangement"))      # rule R5
    if panes.get("arrangement") != "two-panes":
        v.click("iphone-thread.back")                   # one pane: back to the search under the mail
    fresh_field(v, "field-empty-before-the-other-word")
    focus_search_field(v)                               # the person taps the field to type the other word
    type_into_search(v, OTHER_WORD, "field-focused-before-the-other-word")
    v.click("iphone-search.field.submit")
    v.click("iphone-search.results.0")                  # another mail: on two panes the page that stays, on one pane a new page
    mail_on_screen(v, MSG["msg-02"]["id"])
    v.expect("another-mail-shows-its-top", waited(v, lambda: (lambda y: Seen(y < 1.0, dict({"scroll_y": y}, **found_facts(v))))(page_scroll(v)), True), True)
    # b74d96fab (10.png): the other mail's found word stood unmarked: it is marked and brought into view
    v.expect("another-mail-marks-its-word", after_marks(v, lambda: marks_seen(v)), True)
    v.expect("another-mail-word-in-view", after_move(v, lambda: first_mark_in_view(v)), True)
    v.click("iphone-thread.back")
    leave_search(v, "search-left")
    opens_agreed(v)
    every_press_answered(v)


def drive_phrase(j):
    """9987b0554 (18.png): the recent '"0.84 EUR"' left the Quote mail at its top, the figure just under the keyboard: a quoted phrase is looked
    for word by word, its quotes off, marked, and its first mark brought into view."""
    q = checked(j.step("IP-openmail-phrase", "A quoted phrase is marked in the mail and its first mark brought into view"))
    starts_from_the_inbox(q)
    q.click("iphone-search.open")
    focus_search_field(q)
    fresh_field(q, "field-empty-before-typing")
    type_into_search(q, PHRASE, "field-focused-before-typing")
    q.click("iphone-search.field.submit")
    q.click("iphone-search.results.0")
    mail_on_screen(q, R1["id"])                         # ruling C6.9
    # the lead's repair e (24 Nov): found_marks read three times over two seconds after the open, kept for the phrase cases' lines
    series = []
    q._act(lambda: series.extend(marks_over(q)))
    q.expect("phrase-marks-kept", lambda: marks_kept(series), True)
    q.expect("phrase-marked", after_marks(q, lambda: (lambda sn: Seen(sn.ok, dict(sn.facts, series=series)))(marks_seen(q))), True)
    q.expect("phrase-word-in-view", after_move(q, lambda: first_mark_in_view(q)), True)
    # 16e07a6db (13.png): the phrase marked every "EUR" of the mail; it is marked only where it stands whole: once on msg-01, served as one term
    q.expect("phrase-marked-once", lambda: settled(q, lambda: marks_finished(q), "the marks' task") or (lambda r: Seen(r.get("found_marks") == 1 and [w.lower() for w in r.get("found_words", [])] == ["0.84 eur"],
             dict(found_facts(q), series=series)))((q.ctl.rows("iphone-thread.body") or [{}])[0]), True)
    q.click("iphone-thread.back")
    leave_search(q, "search-left")
    opens_agreed(q)
    every_press_answered(q)


def way_word(step):
    """The word the frame draws for the open mail's way-out key (`rows iphone-frame.state` keys and words, PhoneFrameFeature.swift:93-94)."""
    r = (step.ctl.rows("iphone-frame.state") or [{}])[0]
    keys, words = list(r.get("keys") or []), list(r.get("words") or [])
    return words[keys.index("iphone-thread.key.way-out")] if "iphone-thread.key.way-out" in keys and keys.index("iphone-thread.key.way-out") < len(words) else ""


def drive_notdone(j):
    """Ruling R9 (probe s57): a mail marked done from the search, opened again from the results, draws "Mark not done"; pressed, the mail
    comes back to the inbox (served archived False, in_inbox True), the person stays on it and the key reads "Mark done" again. Every press
    waits on what the screen serves; the search's own cases are the earlier steps' (no label of their own here)."""
    n = checked(j.step("IP-openmail-notdone", "A done mail opened again from the search offers Mark not done and brings it back"))
    starts_from_the_inbox(n)
    mid = R1["id"]
    def on_mail():
        return n.ctl.uistate().get("surface") == "iphone-thread" and (n.ctl.rows("iphone-thread.open") or [{}])[0].get("message") == mid
    def open_result():
        n._act(lambda: waited(n, lambda: n.ctl.uistate().get("surface"), "iphone-search")())
        n.click("iphone-search.results.0")
        mail_on_screen(n, mid)                          # ruling C6.9 (was: waited for on_mail, 5 s)
    n.click("iphone-search.open")
    focus_search_field(n)
    focus, read = search_focus_wait(n)
    n._act(read)
    if focus.get("ok"):
        n.type(FOUND_WORD)
    n.click("iphone-search.field.submit")
    open_result()
    n.expect("key-reads-mark-done", waited(n, lambda: way_word(n), KEY_WORD_DONE), KEY_WORD_DONE)
    n.click("iphone-thread.key.way-out")
    n.expect("done-files-the-mail", waited(n, lambda: n.ctl.core("message/%s/archived" % mid) in (True, "true"), True), True)
    open_result()
    n.expect("done-mail-key-reads-mark-not-done", waited(n, lambda: way_word(n), "Mark not done"), "Mark not done")
    n.click("iphone-thread.key.way-out")
    # archived False is the core's unarchive; in_inbox is printed, not judged: a mail an earlier step snoozed stays out of the list
    n.expect("mark-not-done-brings-it-back", waited(n, lambda: (lambda r, s: Seen(r.get("archived") is False and not r.get("failure") and s == "iphone-thread",
             {"archived": r.get("archived"), "in_inbox": r.get("in_inbox"), "failure": r.get("failure"), "surface": s}))(
             (n.ctl.rows("iphone-thread.open") or [{}])[0], n.ctl.uistate().get("surface")), True), True)
    n.expect("key-reads-mark-done-again", waited(n, lambda: way_word(n), KEY_WORD_DONE), KEY_WORD_DONE)
    # Ruling R10 (the lead, 24 Nov): "Mark done" marks the mail done whatever list holds it, by its own id. A snoozed mail opened from the
    # search is in no inbox row (c6d7571cd: leave() refused it, "Mark done was refused"). By the drawn keys: More, Snooze, Tomorrow morning
    # (skipped when the core already says snoozed: a snoozed mail's Snooze is not this case), the result again, Mark done.
    snz = {}
    n._act(lambda: snz.update(was=n.ctl.core("message/%s/snoozed" % mid) in (True, "true")))
    if not snz.get("was"):
        n.click("iphone-thread.key.field-key")
        click_when(n, lambda: one(n, "iphone-thread.more", "open")(), True, "iphone-thread.more.snooze")
        click_when(n, lambda: (n.ctl.rows("iphone-thread.snooze") or [{}])[0].get("open"), True, "iphone-thread.snooze.tomorrow")
        n._act(lambda: served_within(n, lambda: (n.ctl.core("message/%s/snoozed" % mid) in (True, "true"), {})))
        open_result()
        n._act(lambda: snz.update(on=on_mail()))
    def snoozed_done():
        if snz.get("on") is False:
            raise Unreadable("not judged: after the snooze the search's result 0 did not open %s (the case starts from another mail)" % mid)
        # judged once the app served the act's end: the mail page gone (back_done) or a refusal written on the mail
        def end():
            r = (n.ctl.rows("iphone-thread.open") or [{}])[0]
            return back_done(n)[0] or bool(r.get("failure")), {"failure": r.get("failure"), "back": back_done(n)[1]}
        ok, facts = served_within(n, end)
        if not ok:
            raise Unreadable("not judged: late: Mark done on the snoozed mail served no end within %.0f s: %s" % (SETTLE_CEILING_S, facts))
        r = (n.ctl.rows("iphone-thread.open") or [{}])[0]
        here, arch, sn = n.ctl.uistate().get("surface"), n.ctl.core("message/%s/archived" % mid), n.ctl.core("message/%s/snoozed" % mid)
        return Seen(arch in (True, "true") and here == "iphone-search" and not r.get("failure"),
                    {"archived": arch, "snoozed": sn, "surface": here, "failure": r.get("failure"), "snoozed_before": snz.get("was")})
    # the key reads "Mark done" here (key-reads-mark-done-again, or the result opened again after the snooze): pressed once it serves it
    click_when(n, lambda: way_word(n), KEY_WORD_DONE, "iphone-thread.key.way-out")
    n.expect("mark-done-files-a-snoozed-mail", snoozed_done, True)
    n._act(lambda: n.ctl.uistate().get("surface") == "iphone-thread" and n.click("iphone-thread.back"))
    leave_search(n, None)
    opens_agreed(n)
    every_press_answered(n)


# The lead's ruling on DK1 (29 Nov 14:00): "Mark not done brings the mail back to the inbox" is JUDGED, on a mail no other step touches (the
# controls step snoozes msg-01, so IP-openmail-notdone only prints `in_inbox`): msg-11, found by its subject's one word, which no other mail holds.
BACK_MAIL = MSG["msg-11"]          # "Payout of 8,420.00 EUR sent" (docs/design/fixtures/mac-main-sample.json)
BACK_WORD = "payout"


def drive_notdone_back(j):
    """DK1's gap: a mail no step snoozed, marked done from the search and opened again, Mark not done: the core's unarchive puts it back in the
    inbox (served archived False AND in_inbox True), no failure, the person stays on it."""
    n = checked(j.step("IP-openmail-notdone-back", "Mark not done brings a done mail back to the inbox"))
    starts_from_the_inbox(n)
    mid = BACK_MAIL["id"]
    def open_result():
        n._act(lambda: waited(n, lambda: n.ctl.uistate().get("surface"), "iphone-search")())
        n.click("iphone-search.results.0")
        mail_on_screen(n, mid)
    n.click("iphone-search.open")
    focus_search_field(n)
    focus, read = search_focus_wait(n)
    n._act(read)
    if focus.get("ok"):
        n.type(BACK_WORD)
    n.click("iphone-search.field.submit")
    open_result()
    click_when(n, lambda: way_word(n), KEY_WORD_DONE, "iphone-thread.key.way-out")
    n.expect("done-from-the-search", waited(n, lambda: n.ctl.core("message/%s/archived" % mid) in (True, "true"), True), True)
    open_result()
    click_when(n, lambda: way_word(n), "Mark not done", "iphone-thread.key.way-out")
    n.expect("back-in-the-inbox", waited(n, lambda: (lambda r, s: Seen(r.get("archived") is False and r.get("in_inbox") is True and not r.get("failure") and s == "iphone-thread",
             {"archived": r.get("archived"), "in_inbox": r.get("in_inbox"), "failure": r.get("failure"), "surface": s}))(
             (n.ctl.rows("iphone-thread.open") or [{}])[0], n.ctl.uistate().get("surface")), True), True)
    n._act(lambda: n.ctl.uistate().get("surface") == "iphone-thread" and n.click("iphone-thread.back"))
    leave_search(n, None)


def drive_return(j):
    """The lead's rule (24 Nov, s19 pictures 10 to 19): the search's own move is undone when its passage is withdrawn (a search that finds
    nothing), unless the person scrolled the mail since: then it stays where the finger left it."""
    r = checked(j.step("IP-openmail-return", "The search's move is undone when its passage goes; a finger's scroll stays"))
    starts_from_the_inbox(r)
    # The lead's ruling (23 Nov): the case never presses a control the screen does not serve. On two panes the search's clear stands beside the
    # mail and the step runs as written. On one pane the search sits under the pushed mail: a person goes Back, empties the field by the served
    # way, and a search that finds nothing WHILE the mail stays up cannot exist there: the two cases say "not judged on one pane".
    panes = {}
    r._act(lambda: panes.update(arrangement=(r.ctl.rows("iphone-frame.state") or [{}])[0].get("arrangement")))
    two = panes.get("arrangement") == "two-panes"
    for held in (False, True):
        tag = "held" if held else "moved"
        r.click("iphone-search.open")
        focus_search_field(r)
        fresh_field(r, "field-empty-before-typing-%s" % tag)
        type_into_search(r, FOUND_WORD, "field-focused-before-typing-%s" % tag)
        r.click("iphone-search.field.submit")
        r.click("iphone-search.results.0")
        mail_on_screen(r, R1["id"])                     # ruling C6.9
        # Round 3 (bed0025be, line 64: Back pressed right after the result's open, with no read between, landed on iphone-inbox with the
        # search still active holding "quote"; found, preview and phrase read the opened mail before their Back and their Back landed on the
        # search): the Back waits until the opened mail is served up and drawn with its found marks, as in those steps
        r._act(lambda: waited(r, lambda: r.ctl.uistate().get("surface") == "iphone-thread" and found_marks(r) > 0, True)())
        if held:
            r.click("iphone-thread.test.scroll.200")       # the person's own scroll (the test copy's door counts as the person)
        case = "finger-scroll-stays" if held else "move-undone-when-withdrawn"
        if two:
            r.click("iphone-search.field.clear")
            focus_search_field(r)
            # two panes only: the wait has no case of its own (a label the plain phone never runs); what it read is in the case's line
            focus, read = search_focus_wait(r)
            r._act(read)
            if focus.get("ok"):
                r.type(NO_RESULT)
            r.click("iphone-search.field.submit")         # the search finds nothing: the passage for the mail is withdrawn
            want = (lambda y: y >= 150.0) if held else (lambda y: y < 1.0)
            r.expect(case, waited(r, lambda: (lambda y: Seen(focus.get("ok") and want(y), {"scroll_y": y, "focus": repr(focus.get("read"))}))(
                     page_scroll(r)), True), True)
            r.click("iphone-thread.back")
        else:
            r.click("iphone-thread.back")                 # one pane: back to the search under the mail
            fresh_field(r, "field-empty-on-one-pane-%s" % tag)
            not_here(r, case, ONE_PANE_REASON, panes.get("arrangement"))      # rule R5
        leave_search(r, "search-left-%s" % tag)
    opens_agreed(r)
    every_press_answered(r)


ONE_PANE_REASON = ("not counted on one pane (the lead's ruling, 25 Nov): the search sits under the pushed mail, so a search that finds "
                   "nothing while the mail stays up cannot exist here (the lead's ruling, 23 Nov)")
PREVIEW_ONE_PANE_REASON = ("not counted on one pane (the lead's ruling, 25 Nov): the search sits under the pushed mail, so a longer word is "
                           "typed after Back and the same result opens a new page; a page that stays with the person's scroll cannot exist "
                           "here (the lead's repair d, 24 Nov)")
# The cases a one-pane screen cannot hold, each with the one reason its line must say there (the self-test accepts exactly these).
TWO_PANE_ONLY = {"IP-openmail-return/move-undone-when-withdrawn": ONE_PANE_REASON, "IP-openmail-return/finger-scroll-stays": ONE_PANE_REASON,
                 "IP-openmail-preview/same-mail-keeps-the-scroll": PREVIEW_ONE_PANE_REASON}


def one_pane_not_judged(arrangement, reason=ONE_PANE_REASON):
    raise Unreadable("%s; arrangement %r" % (reason, arrangement))


NO_RESULT = "zqxjv"


# The stand-in's broken copies of the search field's focus, by (the search's opening in the run, the field's tap in that opening): the tap
# answers but the field never takes the keyboard (find_focus False, keyboard_h 0).
FOCUS_CASES = {(1, 1): "IP-openmail-found/field-focused-before-typing", (2, 1): "IP-openmail-preview/field-focused-before-typing",
               (2, 2): "IP-openmail-preview/field-focused-before-the-longer-word", (2, 3): "IP-openmail-preview/field-focused-before-the-other-word",
               (3, 1): "IP-openmail-phrase/field-focused-before-typing", (4, 1): "IP-openmail-return/field-focused-before-typing-moved",
               (5, 1): "IP-openmail-return/field-focused-before-typing-held"}


# The search's openings in the run, by step (the broken copies name their step by it), and the Back that leads to each leave_search.
SEARCH_STEP = {1: "IP-openmail-found", 2: "IP-openmail-preview", 3: "IP-openmail-phrase", 4: "IP-openmail-return", 5: "IP-openmail-return"}
OPEN_STEP = {**SEARCH_STEP, 6: "IP-openmail-notdone"}     # round 3: the step of each search opening, the done step's included
OPEN_CASE = "the-mail-is-on-screen"                             # ruling C6.9: each opening step's own case
SEARCH_LEFT = {(1, 0): "IP-openmail-found/search-left", (2, 2): "IP-openmail-preview/search-left", (3, 0): "IP-openmail-phrase/search-left",
               (4, 0): "IP-openmail-return/search-left-moved", (5, 0): "IP-openmail-return/search-left-held"}


# The broken copies of the clear control, by the search's opening in the run: drive_found opens it first, drive_preview second, drive_phrase
# third, drive_return fourth (the search's move) and fifth (the finger's scroll).
FIELD_CLEAR_MUTANTS = {1: "IP-openmail-found/field-empty-before-typing", 2: "IP-openmail-preview/field-empty-before-typing",
                       3: "IP-openmail-phrase/field-empty-before-typing", 4: "IP-openmail-return/field-empty-before-typing-moved",
                       5: "IP-openmail-return/field-empty-before-typing-held"}


# Unit C5: the broken copies of the search opened again on the raised-field build (the stand-in's raised_field, probe s102). Each must end the
# cases that open it again (REOPEN_CASES) "not judged: late" as before the repair: no field key drawn AND no field holding the keyboard; the
# field named as the focus while the keyboard never rises. Played by search_reopen_seen in --selftest (a wanted "not judged", not a red).
REOPEN_MUTANTS = {"no-key-no-focus": "search-reopen/no-key-no-focus", "focus-without-keyboard": "search-reopen/focus-without-keyboard"}
REOPEN_CASES = ("IP-openmail-preview/field-empty-before-the-other-word", "IP-openmail-return/field-empty-on-one-pane-moved",
                "IP-openmail-return/field-empty-on-one-pane-held")
REOPEN_LATE = "not judged: late: the search opened again did not stand up within"
REOPEN_HELD = "not pressed: the field holds the keyboard"


PHRASE = '"0.84 EUR"'    # the design thread's text: "the unit price at 12,000 is 0.84 EUR", its second paragraph, under the keyboard at the top


OTHER_WORD = "logo"      # msg-02 "Final logo files + brand book v3": another mail than the design thread


def page_scroll(step):
    d = step.ctl.rows("iphone-thread.drawn")[0]
    if "scroll_y" not in d:
        raise Unreadable("not judged: the drawn row serves no scroll_y")
    return float(d["scroll_y"])


FOUND_WORD = "quote"     # in the design thread's subject and its last mail's text ("Please find the signed quote attached")


def found_facts(step, cards_row=True):
    """What decides a found word's mark and move, for a failure line (the lead's repair e, 24 Nov: the cause of the marks and moves of
    0c5503a74 is not known): `rows iphone-thread.body` found_move ("" when the move returned before any outcome, ThreadPhoneFound.swift:124),
    found_marks, found_words (ThreadPhoneProbe.swift:114-117), `uistate` surface, `rows iphone-thread.open` message and pages (the pages on
    the stack, ThreadPhoneProbe.swift:17). A field the app does not serve reads "unread: ..."."""
    out = {}
    def get(name, fn):
        try:
            out[name] = fn()
        except (Unreadable, IndexError, KeyError, TypeError, AttributeError) as e:
            out[name] = "unread: %s" % e
    b = {}
    get("body", lambda: b.update((step.ctl.rows("iphone-thread.body") or [{}])[0]))
    out.pop("body", None)
    for k in ("found_move", "found_marks", "found_words", "found_wait"):
        out[k] = b.get(k, "unread: not served")
    get("surface", lambda: step.ctl.uistate().get("surface"))
    o = {}
    get("open", lambda: o.update((step.ctl.rows("iphone-thread.open") or [{}])[0]))
    out.pop("open", None)
    # round 2: `pages` of iphone-thread.open counts the Files and preview pages over the mail (ThreadPhoneState.swift:36-37), 0 with none:
    # it is kept as files_pages; the mail pages on the root's one stack are read from `rows iphone-reply.state` stack (ReplyPhoneProbe:
    # nav.path's surfaces joined by ">")
    out["message"], out["files_pages"] = o.get("message", "unread: not served"), o.get("pages", "unread: not served")
    rs = {}
    get("stack", lambda: rs.update((step.ctl.rows("iphone-reply.state") or [{}])[0]))
    out.pop("stack", None)
    path = rs.get("stack")
    out["stack"] = path if isinstance(path, str) else "unread: not served"
    out["pages"] = path.split(">").count("iphone-thread") if isinstance(path, str) else "unread: not served"
    # the page's own record against the shared one: ThreadDrawn.viewport is written only by a page on the screen (ThreadPhoneScreen.swift:83,
    # page.onScreen), ThreadCardFrames.view by any page whose box starts under the screen's top (:109)
    lay, cards = {}, {}
    get("layout", lambda: lay.update((step.ctl.rows("iphone-thread.subject") or [{}])[0]))     # viewport_top/_height: ThreadPhoneProbe.swift:25-26
    if cards_row:      # the cards' own line reads its row once (the stand-in's send clock counts the reads)
        get("cards", lambda: cards.update((step.ctl.rows("iphone-thread.cards") or [{}])[0]))
        out["cards_view"] = [cards.get("view_top", "unread"), cards.get("view_bottom", "unread")]
    out.pop("layout", None); out.pop("cards", None)
    out["viewport"] = [lay.get("viewport_top", "unread"), lay.get("viewport_height", "unread")]
    return out


def settled(step, done, what):
    """Waits for the app's own served state that says it finished (`done`, a read returning True), bounded by SETTLE_CEILING_S. Never
    finished: Unreadable "not judged: late", with what was served, so a late app is never judged wrong (round 5).
    Round 3, ruling C6.10: never finished with the app AT REST at the ceiling (page_at_rest: no motion, the settle door idle) is a failure:
    NeverFinished, which the step's record turns into a FAIL with the facts; "late" stays only for an app not at rest at the ceiling."""
    ctl = step.ctl
    clk = clock_of(ctl)
    end = clk.now() + bound_of(ctl)
    while True:
        ok, facts = done()
        if ok:
            return
        if clk.now() >= end:
            rest = page_at_rest(ctl)
            if rest["at_rest"]:
                raise NeverFinished("the app is at rest and never finished: %s did not finish within %.0f s: %s; rest %s" % (what, SETTLE_CEILING_S, facts, rest))
            raise Unreadable("not judged: late: %s did not finish within %.0f s: %s; rest %s" % (what, SETTLE_CEILING_S, facts, rest))
        clk.sleep(0.1)


def open_facts(step, mid):
    """Ruling C6.9: the four facts of a mail on screen: `uistate` surface, the stack's top (`rows iphone-reply.state` stack), the foot's keys'
    owner (`rows iphone-frame.state` foot_keys_of) and, when named, the open mail (`rows iphone-thread.open` message). (agree, facts)."""
    ctl = step.ctl
    here = ctl.uistate().get("surface")
    stack = (ctl.rows("iphone-reply.state") or [{}])[0].get("stack")
    foot = frame_row(ctl).get("foot_keys_of", "unserved")
    op = (ctl.rows("iphone-thread.open") or [{}])[0]
    msg = op.get("message")
    # unit S2.5: the open draws in three stages (ThreadPhoneStages.swift): a mail is on screen once its page reached stage 2 (a build before
    # the stages serves no `thread_stage`: its page is whole at once)
    stage = op.get("thread_stage", 2)
    top = stack.split(">")[-1] if isinstance(stack, str) else None
    ok = here == "iphone-thread" and top == "iphone-thread" and foot == "iphone-thread" and (mid is None or msg == mid) and stage == 2
    return ok, {"surface": here, "stack": stack, "foot_keys_of": foot, "message": msg, "wanted": mid, "thread_stage": stage}


def mail_on_screen(step, mid=None):
    """Ruling C6.9: after a press that opens a mail, wait (within SETTLE_CEILING_S) until the four facts agree. When they do not agree at the
    ceiling with the app at rest, the step's own case `<step>/the-mail-is-on-screen` FAILS with the facts and the presses (R4, R6), once;
    not at rest, it is NOT JUDGED late. Either way every later case of the step is NOT JUDGED naming it: no step goes on over a mail that
    did not open. Agreeing opens are judged once, at the step's end (opens_agreed)."""
    st = step.__dict__.setdefault("opens", {"n": 0})
    if step.j.ctl is None or st.get("recorded"):
        return
    st["n"] += 1
    seen = {}

    def wait():
        ctl = step.j.ctl
        clk = clock_of(ctl)
        end = clk.now() + bound_of(ctl)
        while True:
            try:
                ok, facts = open_facts(step, mid)
            except (Unreadable, IndexError, KeyError, TypeError) as e:
                ok, facts = False, {"unread": str(e)[:160]}
            if ok or clk.now() >= end:
                break
            clk.sleep(0.1)
        seen.update(facts, open=st["n"])
        if not ok:
            seen["rest"] = page_at_rest(ctl)
        seen["ok"] = ok
    step._act(wait)
    st["last"] = dict(seen)
    if seen.get("ok", False):
        if step.id in SEARCH_STEP.values():
            openmail_waits.arm_watch(step.j, step.id, mid)   # unit C9: from here, the mail leaving with no press takes the record once
        return
    st["recorded"] = True
    late = not (seen.get("rest") or {}).get("at_rest", False)
    facts = {k: v for k, v in seen.items() if k != "ok"}

    def verdict():
        if late:
            raise Unreadable("not judged: late: the mail's open %d never agreed and the app never came to rest within %.0f s: %s" % (st["n"], SETTLE_CEILING_S, facts))
        return Seen(False, facts)
    step.expect(OPEN_CASE, verdict, True)
    record = step._record
    why = "not judged: %s/%s did not see the mail open (open %d): %s" % (step.id, OPEN_CASE, st["n"], facts)

    def not_open():
        raise Unreadable(why)
    step._record = lambda name, fn: record(name, not_open)


def opens_agreed(step):
    """Ruling C6.9: the step's own case when every open agreed (or the run is dry): pass with the last open's facts."""
    st = step.__dict__.setdefault("opens", {"n": 0})
    if st.get("recorded"):
        return
    step.expect(OPEN_CASE, lambda: (step.ctl, Seen(True, st.get("last") or {}))[1], True)


# Rules R1, R3, R4 and R6: checks/iphone/lib/openmail_waits.py (one copy for this check and checks/duopanes-check.py).
MAX_WAYS_OUT = 8          # rule R2: the drawn ways out one step start may press (the deepest stack here: a sheet, the mail, the search, Mailboxes)
START_GRACE_S = 3.0       # rule R2: the step before may still be finishing its last act (a Back's pop): the start is read again before any press


def not_here(step, name, reason, arrangement):
    """Rule R5 (the lead's ruling, 25 Nov): a case of kind D on one pane is not counted: one line `NOT IN THIS ARRANGEMENT <case>: <words>`
    kept in the journey's notes, outside the totals. Two panes: the caller judges it. The arrangement not served: NOT JUDGED (counted)."""
    if isinstance(arrangement, str) and arrangement and arrangement != "two-panes":
        step.j.notes.append("%s %s/%s: %s; arrangement %r" % (NOT_HERE, step.id, name, reason, arrangement))
        return
    step.expect(name, lambda: one_pane_not_judged(arrangement, "not judged: the arrangement is not served, so whether this case exists "
                                                  "here is unknown (%s)" % reason), True)


def marks_finished(step):
    """The marks' task finished for the passage served now: `found_marks_for` equals `found_key` (ThreadPhoneProbe, round 5). A build that
    serves neither counts as finished (the older reading)."""
    r = (step.ctl.rows("iphone-thread.body") or [{}])[0]
    if "found_marks_for" not in r:
        return True, {}
    return bool(r.get("found_key")) and r.get("found_marks_for") == r.get("found_key"), {k: r.get(k) for k in ("found_key", "found_marks_for", "found_marks")}


def after_marks(step, read):
    """The found-mark cases: judged once the marks' task finished for this passage, then `read` waited for as before."""
    def f():
        settled(step, lambda: marks_finished(step), "the marks' task")
        return waited(step, read, True)()
    return f


def after_move(step, read):
    """r5 (6560c668f, another-mail-word-in-view: found_move '' and mark_top -1, read while the screen word was iphone-search): an in-view
    case is judged once the marks finished, the mail is the screen on top (`uistate` surface iphone-thread) and the move served its outcome
    (`found_move` not '': ThreadPhoneFound.swift bringIntoView writes it); else "not judged: late" with what was served."""
    def f():
        settled(step, lambda: marks_finished(step), "the marks' task")
        try:
            # unit M2.2: a move that waits ("waiting for ...") has not served its outcome yet
            settled(step, lambda: (lambda b, here: (here == "iphone-thread" and b.get("found_move", "x") != "" and not str(b.get("found_move", "x")).startswith("waiting"),
                    {"surface": here, "found_move": b.get("found_move"), "found_mark_top": b.get("found_mark_top"), "found_wait": b.get("found_wait")}))(
                    (step.ctl.rows("iphone-thread.body") or [{}])[0], step.ctl.uistate().get("surface")), "the found word's move")
        except NeverFinished:
            if step.id in SEARCH_STEP.values() and step.j.ctl is not None:    # unit C9: the move never finished: the record, with the mail's rows
                openmail_waits.take(step.j, step.id, "the found word's move did not finish within %.0f s" % SETTLE_CEILING_S, found=True)
            raise
        return waited(step, read, True)()
    return f


def marks_seen(step):
    """found_marks above 0, with the found facts in the line."""
    n = found_marks(step)
    return Seen(n > 0, found_facts(step))


def marks_over(step, reads=3, seconds=2.0):
    """found_marks read `reads` times over `seconds` after an open, each with the surface and the page count: a left page that writes 0 after
    the shown page wrote its count (the candidate at ThreadPhoneBody.swift:68 and :73) shows as a read lower than one before it."""
    import time
    out = []
    for i in range(reads):
        if i:
            time.sleep(0 if getattr(step.ctl, "instant", False) else seconds / (reads - 1))
        f = found_facts(step)
        out.append({"t": round(i * seconds / (reads - 1), 1), "found_marks": f["found_marks"], "found_move": f["found_move"],
                    "surface": f["surface"], "pages": f["pages"]})
    return out


def marks_kept(series):
    """No read of the series is lower than a read before it (a count once drawn is not taken back while the mail stays)."""
    nums = [r["found_marks"] for r in series if isinstance(r.get("found_marks"), (int, float))]
    return Seen(len(nums) == len(series) and len(nums) > 0 and all(b >= a for a, b in zip(nums, nums[1:])), {"series": series})


def first_mark_in_view(step):
    r = (step.ctl.rows("iphone-thread.body") or [{}])[0]
    if "found_mark_top" not in r:
        raise Unreadable("not judged: the body row serves no found_mark_top (a build before the move)")
    top, lo, hi = r["found_mark_top"], r.get("found_visible_top", -1), r.get("found_visible_bottom", -1)
    return Seen(top >= 0 and lo >= 0 and lo <= top <= hi, dict({"mark_top": top, "visible": [lo, hi]}, **found_facts(step)))


def found_marks(step):
    r = (step.ctl.rows("iphone-thread.body") or [{}])[0]
    if "found_marks" not in r:
        raise Unreadable("not judged: the body row serves no found_marks (a build before D7)")
    return r["found_marks"]


def drive_openmail(j):
    # ---- IP-openmail-1: screens 23 to 32, every control once
    o = j.step("IP-openmail-1", "The open mail: Done, the field, More; the header; More's rows; label, snooze, Why here?, note; files; Done")
    starts_from_the_inbox(o)            # rule R2: the step starts from rest
    o.click("iphone-inbox.list.row.%d" % row_of(o, OM1["id"]))
    o.expect("on-the-open-mail", waited(o, lambda: o.ctl.uistate().get("surface"), "iphone-thread"), "iphone-thread")
    # the Mac's word for the act, "Mark done" (MacFootHints.swift:22), as the inbox's selection key: one word for one act
    o.expect("bar-reads-done-and-more", waited(o, frame_state(o, "words"), ["Mark done", "More"]), ["Mark done", "More"])
    o.expect("bar-field-is-the-reply", lambda: frame_state(o, "field_word")().startswith("Reply to"), True)
    # Frames 23 to 25: Done's sign in the accent (index.html:56) and the field's draft sign before the microphone (g2.mjs:11 `I.spark`).
    o.expect("done-key-in-the-accent", lambda: DONE_KEY in frame_state(o, "accent_keys")(), True)
    o.expect("field-has-the-draft-sign", frame_state(o, "field_sign"), DRAFT_SIGN)
    o.expect("header-folded-at-open", one(o, "iphone-thread.header", "open"), False)
    o.click("iphone-thread.sender")
    o.expect("sender-line-opens-the-header", one(o, "iphone-thread.header", "open"), True)
    # OM6 of local27 (drawing 24 `.kv div{padding:8px 0}`, 14/18): the card's lines stand 34 apart, "Copy the address" is one more line
    # (its middle 34 + 17 under the last line's top) and the card ends 9 + 8 + 4 = 21 under that middle: the drawing's own rule (`.kv div`
    # line 18, as its 34 pitch says, padding 8, `.kv` padding 4); local29 read 21.1 against a 20 read off the drawing's pixels (built 35.5, 40, 24)
    # rule R3 (08a0f17ac runs 1 and 3: {'tops': []} on the same app code that passed in run 2): read once the page is at rest; the line
    # carries the rest it read
    o.expect("header-lines-34-apart", lambda: (lambda l: (lambda t: Seen(len(t) >= 2 and all(abs((b - a) - 34.0) <= 1.0 for a, b in zip(t, t[1:])),
             {"tops": t, "at_rest": l["rest"]}))(l["header_tops"]))(layout(o)), True)
    o.expect("header-copy-line-and-end", lambda: (lambda l: Seen(bool(l["header_tops"]) and abs(l["header_copy_mid"] - l["header_tops"][-1] - 51.0) <= 1.0
             and abs(l["header_end"] - l["header_copy_mid"] - 21.0) <= 1.0, {"copy_under_last_top": round(l["header_copy_mid"] - l["header_tops"][-1], 1) if l["header_tops"] else None,
             "end_under_copy": round(l["header_end"] - l["header_copy_mid"], 1), "drawn": [51.0, 21.0], "at_rest": l["rest"]}))(layout(o)), True)
    o.click("iphone-thread.header.copy")
    o.expect("copy-the-address", one(o, "iphone-thread.header", "clipboard"), OM1["from"])
    o.click("iphone-thread.key.field-key")
    o.expect("more-lists-its-rows", lambda: (one(o, "iphone-thread.more", "open")(), one(o, "iphone-thread.more", "items")()), (True, MORE_ITEMS))
    o.click("iphone-thread.more.label")
    o.expect("label-sheet-opens", one(o, "iphone-thread.label", "open"), True)
    # Merge 21: why-title read the Labels title at -1 (never drawn) while label-sheet-opens (the state) passed. This reads the drawn title here.
    o.expect("label-sheet-drawn", waited(o, lambda: one(o, "iphone-thread.label", "title_x")() >= 0, True), True)
    o.type(LABEL)
    o.expect("label-field-narrows", lambda: one(o, "iphone-thread.label", "names")()[:1], [LABEL])
    o.click("iphone-thread.label.row.0")
    o.expect("label-is-on-the-mail", waited(o, lambda: LABEL in one(o, "iphone-thread.open", "labels")(), True), True)
    # Frame 29: a name no label has gives the Create line (ThreadPhoneSheets.swift, the "create" row) and lists no label.
    o.click("iphone-thread.key.field-key")
    o.click("iphone-thread.more.label")
    o.type(NEW_LABEL)
    o.expect("label-create-offers-the-typed-name", waited(o, lambda: (one(o, "iphone-thread.label", "create")(), one(o, "iphone-thread.label", "names")()),
             (NEW_LABEL, [])), (NEW_LABEL, []))
    o.key("Escape")
    o.click("iphone-thread.key.field-key")
    o.click("iphone-thread.more.why")
    o.expect("why-here-opens", one(o, "iphone-thread.why", "open"), True)
    o.expect("why-here-names-a-step", lambda: len(one(o, "iphone-thread.why", "steps")()) >= 1, True)
    # int12 O6: "Why here?" started 49 pt from the sheet's edge, "Labels" and "Note" at 20 pt. One place for every sheet title (1 pt of rounding).
    o.expect("why-title-where-labels-title-is", waited(o, lambda: (lambda w: Seen(w["title_x"] >= 0 and w["labels_title_x"] >= 0 and abs(w["title_x"] - w["labels_title_x"]) <= 1,
             {k: w[k] for k in ("title_x", "labels_title_x")}))(o.ctl.rows("iphone-thread.why")[0]), True), True)
    o.expect("why-here-draws-no-device-the-read-lacks",
             lambda: (lambda w: w["read_has_device"] or not any(d in t for t in w["drawn"] + [w["device"]] for d in DEVICE_WORDS))(o.ctl.rows("iphone-thread.why")[0]), True)
    # Frame 31 "Wrong? Move it": the label sheet for this mail (where a tap moves it), in the Why here? sheet's place.
    o.click("iphone-thread.why.move")
    o.expect("why-wrong-opens-the-label-sheet", waited(o, lambda: (one(o, "iphone-thread.why", "open")(), one(o, "iphone-thread.label", "open")()), (False, True)),
             (False, True))
    o.click("iphone-thread.key.field-key")
    o.click("iphone-thread.more.snooze")
    o.expect("snooze-sheet-lists-its-times", lambda: snooze_lines(o), True)
    # int12 O3: the times in the Mac's 24-hour form ("08:00", "Saturday 09:00"), never "8:00 AM".
    o.expect("snooze-times-24-hour", lambda: (lambda v: Seen(bool(v) and all(re.search(r"(^|\s)\d{2}:\d{2}$", x) and not re.search(r"[AP]M", x) for x in v), v))(
             [x for x in one(o, "iphone-thread.snooze", "values")() if x]), True)
    o.click("iphone-thread.snooze.pick")
    o.expect("pick-a-date-shows-the-picker", one(o, "iphone-thread.snooze", "picking"), True)
    o.key("Escape")
    o.click("iphone-thread.files")
    o.expect("files-page-lists-the-file", lambda: (one(o, "iphone-thread.files", "page")(), one(o, "iphone-thread.files", "names")()), ("files", OM1_FILES))
    # Merge 20: the picture tool called the page blank. The state lists the file; this reads that its row is on screen.
    o.expect("files-page-draws-the-file", waited(o, one(o, "iphone-thread.files", "drawn"), OM1_FILES), OM1_FILES)
    o.click("iphone-thread.files.row.0")
    o.expect("a-file-previewed", lambda: (one(o, "iphone-thread.files", "page")(), one(o, "iphone-thread.files", "previewed")()), ("preview", OM1_FILES[0]))
    o.click("iphone-thread.preview.done")
    o.expect("preview-done-back-to-the-mail", one(o, "iphone-thread.files", "page"), "")
    # int9: the frame serves the keys of the screen word (PhoneFrameFeature.swift:18); a late appear of the inbox under the mail wrote
    # iphone-inbox (InboxPhoneScreen.swift:60), so Done, More and the field were not there to click. Read the word before the keys.
    o.expect("word-is-the-mail-before-done", waited(o, lambda: o.ctl.uistate().get("surface"), "iphone-thread"), "iphone-thread")
    filed = {}
    o._act(lambda: filed.update(id=one(o, "iphone-thread.open", "message")()))
    o.click("iphone-thread.key.way-out")
    # The lead's film of "Mark done" (cuts a5): during the pop the leaving page showed the NEXT mail. Read what the screen draws, again and
    # again through the pop (PhoneFrameMotion's push is about 0.4 s): every reading is the filed mail.
    # prints what it saw with the held mail and the overlay word at the first reading (local7: the next mail, cause not yet in the line)
    o.expect("leaving-page-keeps-the-filed-mail", lambda: (lambda r: Seen(r[0] == [filed.get("id")], dict(r[1], filed=filed.get("id"))))(
             drawn_through_the_pop(o)), True)
    o.expect("done-returns-to-the-inbox", waited(o, lambda: done_seen(o), True), True)
    # The phone's word for Done's capsule is "Marked done" (SwipesPhone/SwipeAction.swift:26, checks/swipesphone-check.py:40, TEST-PLAN IP-swipes-1, drawing 15).
    o.expect("done-shows-the-capsule", lambda: [u.get("verb") for u in o.ctl.rows("iphone-frame.undo")], [CAPSULE_DONE])

    drive_files(j)

    # ---- IP-openmail-2: a written mail in the app's colours at the reading size, a designed one on its paper, a wide one fitted
    b = j.step("IP-openmail-2", "Written, designed and wide mails; the three-dot pill; More switches the way")
    starts_from_the_inbox(b)            # rule R2: the step starts from rest
    b.click("iphone-inbox.list.row.%d" % row_of(b, OM2["id"]))
    b.click("iphone-thread.body.sample.written")
    b.expect("written-in-the-app-colours", one(b, "iphone-thread.body", "drawn"), "written")
    b.expect("body-at-the-reading-size", lambda: one(b, "iphone-thread.body", "font_pt")() >= READING_PT, True)
    b.expect("quote-folded-behind-one-pill", lambda: (one(b, "iphone-thread.body", "dots")(), one(b, "iphone-thread.body", "folded_shown")()), (True, 0))
    b.click("iphone-thread.body.dots")
    b.expect("pill-opens-the-rest", lambda: one(b, "iphone-thread.body", "folded_shown")() > 0, True)
    b.click("iphone-thread.key.field-key")
    b.click("iphone-thread.more.full")
    b.expect("full-mail-shows-the-paper", one(b, "iphone-thread.body", "drawn"), "paper")
    b.click("iphone-thread.body.sample.designed")
    b.expect("designed-keeps-its-paper", one(b, "iphone-thread.body", "drawn"), "paper")
    b.click("iphone-thread.key.field-key")
    b.click("iphone-thread.more.full")
    b.expect("its-words-in-the-app-colours", one(b, "iphone-thread.body", "drawn"), "written")
    b.click("iphone-thread.body.sample.wide")
    b.expect("wide-paper-measured", waited(b, lambda: paper_seen(b, lambda p: p["loaded"]), True, ceiling=PAPER_WAIT_S), True)
    b.expect("wide-nothing-cut-at-the-right", waited(b, lambda: paper_seen(b, not_cut), True, ceiling=PAPER_WAIT_S), True)
    b.expect("wide-shrunk-to-fit", waited(b, lambda: paper_seen(b, lambda p: p["fit"] < 1 and p["shown"] < 1), True, ceiling=PAPER_WAIT_S), True)
    b.click("iphone-thread.body.paper")
    b.expect("wide-after-a-pinch-scrolls-both-ways", waited(b, lambda: paper_seen(b, lambda p: p["scrolls_both_ways"]), True, ceiling=PAPER_WAIT_S), True)
    b.click("iphone-thread.back")

    # ---- IP-openmail-3: More's rows of round 2: Junk, Block sender (after a confirm, with Cancel), New message
    r3 = j.step("IP-openmail-3", "More: Junk, Block sender with its confirm, New message")
    starts_from_the_inbox(r3)            # rule R2: the step starts from rest
    r3.click("iphone-inbox.list.row.%d" % row_of(r3, OM4["id"]))
    r3.click("iphone-thread.key.field-key")
    r3.expect("more-lists-the-new-rows", lambda: one(r3, "iphone-thread.more", "items")()[-3:], ["new", "junk", "block"])
    r3.click("iphone-thread.more.junk")
    r3.expect("junk-moves-the-mail", waited(r3, lambda: r3.ctl.core("message/%s/spam" % OM4["id"]), True), True)
    r3.expect("junk-leaves-the-mail", waited(r3, lambda: r3.ctl.uistate().get("surface"), "iphone-inbox"), "iphone-inbox")
    r3.click("iphone-inbox.list.row.%d" % row_of(r3, OM5["id"]))
    r3.expect("word-is-the-mail-before-more", waited(r3, lambda: r3.ctl.uistate().get("surface"), "iphone-thread"), "iphone-thread")
    r3.click("iphone-thread.key.field-key")
    r3.click("iphone-thread.more.block")
    r3.expect("block-asks-first-naming-the-address", lambda: (one(r3, "iphone-thread.block", "open")(), OM5["from"] in one(r3, "iphone-thread.block", "title")()), (True, True))
    r3.expect("nothing-blocked-before-the-confirm", lambda: r3.ctl.core("block/%s/blocked" % OM5["from"]), False)
    r3.click("iphone-thread.block.cancel")
    r3.expect("cancel-closes-and-blocks-nothing", lambda: (one(r3, "iphone-thread.block", "open")(), r3.ctl.core("block/%s/blocked" % OM5["from"])), (False, False))
    r3.click("iphone-thread.key.field-key")
    r3.click("iphone-thread.more.block")
    r3.click("iphone-thread.block.confirm")
    r3.expect("block-blocks-the-sender", waited(r3, lambda: r3.ctl.core("block/%s/blocked" % OM5["from"]), True), True)
    # Lead ruling, 20 Nov: a block leaves the mail already in the inbox where it is (test engine FixtureLabels.swift:392-400, only a row;
    # real engine block_cmds.rs:8), so Block stays on the open mail (ThreadPhoneMoreActs.swift block(), no close) and the mail is still listed.
    r3.expect("block-keeps-the-mail", waited(r3, lambda: (lambda r: Seen(r.get("message") == OM5["id"] and OM5["id"] in listed(r3)(),
              {"open": r.get("message"), "listed": OM5["id"] in listed(r3)()}))((r3.ctl.rows("iphone-thread.open") or [{}])[0]), True), True)
    r3.click("iphone-thread.key.field-key")
    r3.click("iphone-thread.more.replyall")
    r3.expect("reply-all-opens-the-reply-screen", waited(r3, lambda: r3.ctl.uistate().get("overlay"), "iphone-reply"), "iphone-reply")
    # int8: the reply screen stayed pushed over the mail, and the back step clicked an inbox row under it (the first of 20 Backs read iphone-thread).
    r3.click("iphone-reply.key.way-out")
    r3.expect("reply-way-out-back-to-the-mail", waited(r3, lambda: r3.ctl.uistate().get("overlay"), "iphone-thread"), "iphone-thread")
    r3.click("iphone-thread.back")

    # ---- IP-openmail-src: every act of the part has a drawn control of the same id, except the named undrawn doors
    src = j.step("IP-openmail-src", "Every act has a drawn control; the undrawn doors are exactly the named list")
    src.expect("every-act-has-a-drawn-control", lambda: source_orphans(extra_act=getattr(src.ctl, "ghost_act", None)), [])
    src.expect("no-gradient-of-its-own", lambda: own_gradients(getattr(src.ctl, "ghost_gradient", None)), [])
    src.expect("every-sentence-is-in-the-catalogue",
               lambda: sentences_not_in_catalogue(getattr(src.ctl, "ghost_words", None), getattr(src.ctl, "catalogue_extra", None)), [])
    src.expect("screen-split-at-the-cap", lambda: screen_split(getattr(src.ctl, "split_texts", None)), True)
    src.expect("header-date-by-phone-rule", lambda: header_date_by_phone_rule(getattr(src.ctl, "header_date_text", None)), True)
    src.expect("closed-duo-subject-is-the-boards", lambda: closed_duo_subject_is_the_boards(getattr(src.ctl, "subject_texts", None)), True)
    src.expect("capsule-line-from-the-foot", lambda: capsule_line_from_the_foot(getattr(src.ctl, "capsule_text", None)), True)
    src.expect("no-own-back-drag", lambda: no_own_back_drag(getattr(src.ctl, "back_drag_texts", None)), True)
    src.expect("page-scroll-settles", lambda: page_scroll_settles(*(getattr(src.ctl, "settle_texts", None) or (None, None))), True)
    src.expect("leaving-page-sheet-nil-dropped", lambda: leaving_page_sheet_nil_dropped(getattr(src.ctl, "sheet_bind_text", None)), True)
    src.expect("page-lines-as-drawn", lambda: page_lines_as_drawn(getattr(src.ctl, "lines_texts", None)), True)
    src.expect("test-scroll-door", lambda: test_scroll_door(getattr(src.ctl, "door_text", None)), True)
    src.expect("paper-view-registry", lambda: paper_view_registry(getattr(src.ctl, "paper_text", None)), True)
    src.expect("mic-key-dictates", lambda: mic_key_dictates(getattr(src.ctl, "mic_texts", None)), True)
    src.expect("composer-through-router", lambda: composer_through_router(getattr(src.ctl, "composer_text", None)), True)
    src.expect("preview-ground-whole-screen", lambda: preview_ground_whole_screen(getattr(src.ctl, "ground_texts", None)), True)
    src.expect("summary-laid-once", lambda: summary_laid_once(getattr(src.ctl, "summary_text", None)), True)
    src.expect("found-words-marked", lambda: found_words_marked(getattr(src.ctl, "found_texts", None)), True)
    src.expect("found-key-holds-the-words", lambda: found_key_holds_the_words(getattr(src.ctl, "found_key_texts", None)), True)
    src.expect("paragraph-boxes-always", lambda: paragraph_boxes_always(getattr(src.ctl, "boxes_text", None)), True)
    src.expect("mail-changes-in-place", lambda: mail_changes_in_place(getattr(src.ctl, "in_place_texts", None)), True)
    src.expect("phrase-words-and-move", lambda: phrase_words_and_move(getattr(src.ctl, "phrase_text", None)), True)
    src.expect("move-belongs-to-passage", lambda: move_belongs_to_passage(getattr(src.ctl, "return_texts", None)), True)
    src.expect("move-reads-its-own-page", lambda: move_reads_its_own_page(getattr(src.ctl, "own_page_texts", None)), True)
    src.expect("move-waits-for-the-paragraph-box", lambda: move_waits_for_the_box(getattr(src.ctl, "move_wait_texts", None)), True)
    src.expect("done-mail-offers-mark-not-done", lambda: not_done_key(getattr(src.ctl, "not_done_texts", None)), True)
    src.expect("mark-done-by-its-own-id", lambda: mark_done_by_its_own_id(getattr(src.ctl, "mark_done_text", None)), True)
    src.expect("page-records-keep-their-box", lambda: page_records_keep_their_box(getattr(src.ctl, "page_box_texts", None)), True)
    src.expect("page-on-top-takes-its-cards", lambda: page_on_top_takes_its_cards(getattr(src.ctl, "cards_on_top_texts", None)), True)
    src.expect("phrase-kept-whole", lambda: phrase_kept_whole(getattr(src.ctl, "whole_text", None)), True)
    src.expect("rows-serve-their-frames", lambda: rows_serve_their_frames(getattr(src.ctl, "probe_text", None)), True)
    src.expect("no-fixed-tall-sheet", lambda: no_fixed_tall_sheet(getattr(src.ctl, "sheet_detent_texts", None)), [])
    src.expect("files-line-kind-first", lambda: files_line_kind_first(getattr(src.ctl, "files_line_text", None)), True)
    src.expect("header-one-line", lambda: header_one_line(getattr(src.ctl, "header_text", None)), True)
    src.expect("sheets-look-8359", lambda: sheets_look_8359(getattr(src.ctl, "look8359_texts", None)), [])
    src.expect("one-scroll-per-card-change", lambda: one_scroll_per_card_change(getattr(src.ctl, "one_scroll_texts", None)), True)
    src.expect("arrival-never-scrolls", lambda: arrival_never_scrolls(getattr(src.ctl, "arrival_text", None)), True)
    src.expect("no-reply-capsule-mounted", lambda: no_reply_capsule_mounted(getattr(src.ctl, "capsule_texts", None)), True)
    src.expect("top-right-as-drawn", lambda: top_right_as_drawn(getattr(src.ctl, "top_right_texts", None)), True)
    src.expect("late-sheet-nil-dropped", lambda: late_sheet_nil_dropped(getattr(src.ctl, "sheet_bind_texts", None)), True)
    src.expect("back-links-are-the-frames", lambda: back_links_are_the_frames(getattr(src.ctl, "back_texts", None)), True)
    src.expect("title-keeps-the-system-break", lambda: title_keeps_the_system_break(getattr(src.ctl, "title_view_text", None)), True)
    src.expect("gap-under-the-label-line", lambda: gap_under_the_label_line(getattr(src.ctl, "gap_texts", None)), True)
    src.expect("leaving-page-holds-its-mail", lambda: leaving_page_holds_its_mail(getattr(src.ctl, "leaving_text", None)), True)
    src.expect("thread-made-once-per-change", lambda: thread_made_once(getattr(src.ctl, "thread_once_texts", None)), True)
    src.expect("failure-capsule-sides", lambda: failure_capsule_sides(getattr(src.ctl, "failure_text", None)), True)
    src.expect("title-has-the-frames-id", lambda: title_has_the_frames_id(getattr(src.ctl, "title_id_texts", None)), True)
    src.expect("whole-thread-beside-reply", lambda: whole_thread_beside_reply(getattr(src.ctl, "compact_texts", None)), True)
    src.expect("title-top-served", lambda: title_top_served(getattr(src.ctl, "title_y_texts", None)), True)
    src.expect("duo-title-size-as-drawn", lambda: duo_title_size_as_drawn(getattr(src.ctl, "duo_size_texts", None)), True)
    src.expect("title-inset-as-drawn", lambda: title_inset_as_drawn(getattr(src.ctl, "title_texts", None)), True)
    src.expect("files-page-as-drawn", lambda: files_page_as_drawn(getattr(src.ctl, "files_text", None)), True)
    src.expect("no-store-read-in-a-view-body", lambda: store_reads_in_views(getattr(src.ctl, "store_read_texts", None)), [])
    src.expect("why-steps-as-drawn", lambda: why_steps_as_drawn(getattr(src.ctl, "why_steps_texts", None)), True)
    src.expect("sheet-rows-47-apart", lambda: sheet_rows_47_apart(getattr(src.ctl, "pitch_texts", None)), True)
    src.expect("key-says-mark-done", lambda: key_says_mark_done(getattr(src.ctl, "keys_text", None)), True)
    src.expect("star-from-the-frame", lambda: star_from_the_frame(getattr(src.ctl, "star_texts", None)), True)
    src.expect("more-glyphs-as-drawn", lambda: more_glyphs_as_drawn(getattr(src.ctl, "more_text", None)), True)
    src.expect("pictures-line-as-drawn", lambda: pictures_line_as_drawn(getattr(src.ctl, "pictures_text", None)), True)
    src.expect("label-sheet-as-drawn", lambda: label_sheet_as_drawn(getattr(src.ctl, "label_sheet_text", None)), True)
    src.expect("why-sheet-as-drawn", lambda: why_sheet_as_drawn(getattr(src.ctl, "why_sheet_text", None)), True)
    src.expect("sheets-on-the-panel-ground", lambda: sheet_ground_and_lines(getattr(src.ctl, "sheet_text", None)), True)
    src.expect("one-star-sign", lambda: many_star_signs(getattr(src.ctl, "ghost_sparkles", None)), [])
    src.expect("head-as-drawn", lambda: head_as_drawn(getattr(src.ctl, "head_text", None)), True)
    src.expect("why-on-the-chip-line", lambda: why_on_the_chip_line(getattr(src.ctl, "why_text", None)), True)
    src.expect("summary-from-the-macs-store", lambda: summary_from_the_store(getattr(src.ctl, "summary_card_text", None)), True)
    src.expect("no-top-line-beside-the-column", lambda: top_line_guarded(getattr(src.ctl, "top_line_text", None)), True)
    src.expect("more-sheet-shows-its-lines", lambda: more_sheet_height(getattr(src.ctl, "more_sheet_text", None)) is not None, True)
    src.expect("mark-read-off-the-tap", lambda: mark_read_off_the_tap(getattr(src.ctl, "open_mark_texts", None)), True)          # unit O2.1
    src.expect("thread-keys-handed", lambda: thread_keys_handed(getattr(src.ctl, "keys_hand_texts", None)), True)                  # unit O2.2
    src.expect("written-parts-kept", lambda: written_parts_kept(getattr(src.ctl, "written_texts", None)), True)                    # unit O2.3
    src.expect("date-words-kept", lambda: date_words_kept(getattr(src.ctl, "date_words_text", None)), True)                         # unit O2.4
    src.expect("undrawn-doors-are-the-named-list",
               lambda: sorted(source_orphans(doors={})) == sorted(getattr(src.ctl, "doors", None) or UNDRAWN_DOORS), True)

    # ---- IP-openmail-back: Back 20 times in each theme, the word stays iphone-inbox (ThreadPhoneState.begin writes it only while the mail is up)
    for theme in ("light", "dark"):
        # unit C6: no R2 start here. These two steps are the self-test's witness of what IP-openmail-3 leaves (the act deleted "the reply
        # screen's way out at the end of IP-openmail-3", int8's red, and the mutant of a late word): with the start brought to rest both
        # turned from FAIL to NOT JUDGED (runs/selftest-c2-try1.txt), so the rule is narrowed to the other steps.
        k = j.step("IP-openmail-back-%s" % theme, "Back from an open mail, %d times, %s theme" % (BACKS, theme))
        set_theme(k, theme)
        seen = []
        for i in range(BACKS):
            k.click("iphone-inbox.list.row.%d" % row_of(k, OM3["id"]))
            if i == 0:
                k.expect("theme-applied", waited(k, one(k, "iphone-thread.open", "scheme"), theme), theme)
            k.click("iphone-thread.back")
            k._act(lambda: seen.append(waited(k, lambda: k.ctl.uistate().get("surface"), "iphone-inbox")()))
        k.expect("back-keeps-the-inbox-word", lambda: seen, ["iphone-inbox"] * BACKS)
    set_theme(j.steps[-1], "light")
    nm = j.step("IP-openmail-4", "More: New message (last: the composer stays up)")
    starts_from_the_inbox(nm)            # rule R2: the step starts from rest
    nm.click("iphone-inbox.list.row.%d" % row_of(nm, OM3["id"]))
    nm.click("iphone-thread.key.field-key")
    nm.click("iphone-thread.more.new")
    nm.expect("new-message-opens-the-composer", waited(nm, lambda: nm.ctl.uistate().get("overlay"), "iphone-composer"), "iphone-composer")

    # ---- IP-openmail-5 (round 3): Forward, through the phone composer's forward door (ComposerPhoneFeature.forward, the new-message part's)
    fw = j.step("IP-openmail-5", "More: Forward opens the composer as a forward; a refused forward opens nothing and says so")
    fw.click(composer_way_out(fw.ctl))                      # the new message of IP-openmail-4 goes (it holds no words); M2.10: the door a person has
    fw.click("iphone-inbox.list.row.%d" % row_of(fw, OM3["id"]))
    fw.click("iphone-thread.key.field-key")
    fw.expect("more-lists-forward", lambda: "forward" in one(fw, "iphone-thread.more", "items")(), True)
    fw.click("iphone-thread.more.forward")
    fw.expect("forward-opens-the-composer-as-a-forward",
              waited(fw, lambda: (fw.ctl.uistate().get("overlay"), fw.ctl.rows("iphone-composer.header")[0].get("kind")), ("iphone-composer", "forward")),
              ("iphone-composer", "forward"))
    # A forward with words in it is work: the composer refuses to replace it with another mail's forward (canReplaceDraft), so the next row is refused.
    fw.click("iphone-composer.body")
    fw.type("Keep these words")
    fw.click(composer_way_out(fw.ctl))
    fw.click("iphone-inbox.list.row.%d" % row_of(fw, OM2["id"]))
    fw.click("iphone-thread.key.field-key")
    fw.click("iphone-thread.more.forward")
    fw.expect("refused-forward-says-so", waited(fw, lambda: one(fw, "iphone-thread.open", "failure")() != "", True), True)
    # The composer part shows the draft that blocks the forward (ComposerPhoneState.swift:49-51: `settle` puts its screen up with the core's
    # "finish first" line); the refusal must never replace it with a forward of the new mail (int10b: the old case wanted no composer at all).
    fw.expect("refused-forward-shows-the-kept-draft", waited(fw, lambda: (lambda h: (fw.ctl.uistate().get("overlay"), h.get("kind"),
              OM3["subject"] in h.get("subject", ""), OM2["subject"] in h.get("subject", "")))(fw.ctl.rows("iphone-composer.header")[0]),
              ("iphone-composer", "forward", True, False)), ("iphone-composer", "forward", True, False))

    # ---- IP-openmail-6 (round 3, int8 picture reply-cancelled): a new or changed reply card scrolls the open mail so the card shows above the bar
    rc = checked(j.step("IP-openmail-6", "Reply cards: draft kept, sending, sent, not sent; each scrolled into view above the foot bar"))
    mark = {}

    def before():
        mark.pop("s", None)
        rc._act(lambda: mark.__setitem__("s", rc.ctl.rows("iphone-thread.cards")[0]["scrolls"]))
    rc.click(composer_way_out(rc.ctl))                     # the kept forward draft IP-openmail-5 left up; M2.10: the door a person has
    rc.click("iphone-thread.back")
    rc.click("iphone-inbox.list.row.%d" % row_of(rc, OM6["id"]))
    # Round 19: the composer of IP-openmail-5's kept draft was still on top at every card read (overlay iphone-composer). The mail must be on top
    # before the reply is asked; the FAIL line names what the composer holds.
    rc.expect("the-mail-is-on-top", waited(rc, lambda: (lambda o, h: Seen(o == "iphone-thread", {"overlay": o, "composer": {k: h.get(k) for k in ("is_open", "kind", "subject")}}))(
              rc.ctl.uistate().get("overlay"), rc.ctl.rows("iphone-composer.header")[0]), True), True)
    rc.click("iphone-thread.body.sample.written")       # a longer mail (its quote opened) puts the cards under the foot bar at rest
    rest = {}
    rc._act(lambda: rest.__setitem__("bar", rc.ctl.rows("iphone-thread.cards")[0]["bar_top"]))   # the bar's top with no keyboard up
    rc.click("iphone-thread.body.dots")
    before()
    rc.click("iphone-thread.key.field")
    rc.click("iphone-reply.body")
    type_into_reply(rc, REPLY_WORDS, REPLY_TYPE_CASES[0])
    rc.click("iphone-reply.key.way-out")
    rc.expect("draft-kept-card-in-view", card_in_view(rc, "draft", mark), True)
    # drawing 38 (pair 083 of local8): with this mail's draft kept, the foot's field reads "Continue draft…", never "Reply to …"
    rc.expect("field-reads-continue-draft", waited(rc, frame_state(rc, "field_word"), "Continue draft…"), "Continue draft…")
    before()
    rc.click("iphone-thread.key.field")
    rc.click("iphone-reply.body")
    type_into_reply(rc, REPLY_WORDS, REPLY_TYPE_CASES[1])   # words of its own: the send never hangs on how the kept draft was continued
    rc.click("iphone-reply.key.act")
    # wave-w9 (the lead, 22 Nov): behind the send wave the live mail stands clean: inside the send's cut (root's PhoneSendCut, 1.5 s from
    # the Send key) the page is at the sending card's place, by one scroll with no movement (reveal_in_cut, not reveal_animated)
    rc.expect("send-scroll-cut", waited(rc, lambda: send_cut_read(rc, mark), True, ceiling=1.0), True)
    rc.expect("sending-card-in-view", card_in_view(rc, ("waiting", "sending"), mark), True)
    # pair 081 of 8359395b7: the frame's capsule ("Sending to … · Undo") lay over the sending card's last line. With both shown, the card ends
    # above the capsule's top (`measure iphone-frame.undo`, the capsule's drawn box); NOT JUDGED when no capsule is drawn.
    rc.expect("sending-card-clear-of-the-capsule", lambda: card_above_capsule(rc), True)
    # local7: the send scrolled four more times (5 to 9) and the card still ended under the bar: ONE scroll for one card change
    rc.expect("one-scroll-for-the-send", lambda: (lambda r: Seen(r["scrolls"] - mark.get("s", 0) == 1, {"scrolls": r["scrolls"], "before": mark.get("s")}))(
              rc.ctl.rows("iphone-thread.cards")[0]), True)
    # Fifth run: the mark was read after the keyboard case, and the card had already turned sent and scrolled (scrolls 4, before 4): the
    # 10 s window can end inside the sending and keyboard waits. The mark for the sent card is read right after the sending card.
    before()
    # Fourth phone run: the keyboard stayed up over the mail after the send (bar_top 396, the bar at rest is lower); a send gives the
    # keyboard back, as the Mac's quick reply (QuickReplyModel.swift:216-226). The bar's top after the send is the bar's top at rest.
    rc.expect("keys-let-go-after-send", waited(rc, lambda: (lambda r: Seen(r["bar_top"] >= rest.get("bar", float("inf")) - 0.5,
              {"bar_top": r["bar_top"], "at_rest": rest.get("bar")}))(rc.ctl.rows("iphone-thread.cards")[0]), True), True)
    rc.expect("sent-card-in-view", card_in_view(rc, "sent", mark, ceiling=SENT_WAIT_S), True)
    before()
    rc.click("iphone-thread.key.field")
    rc.click("iphone-reply.body")
    type_into_reply(rc, REPLY_WORDS, REPLY_TYPE_CASES[2])
    # The device run of 4bb27f9d3 (reply still up, kinds ['sent'], faults=1): Send was pressed before the reply screen served it. The step waits
    # until rows iphone-reply.state serves is_open, on_top, can_send and the typed words in text, then arms the fault, then presses Send
    # through the press that prints its answer (every-press-answered names it when refused).
    rc.expect("send-served", waited(rc, lambda: reply_ready(rc, REPLY_WORDS), True), True)
    rc.raw("fixture", "fail-next", FAIL_OP, REFUSAL, REFUSAL_CODE)
    rc.click("iphone-reply.key.act")
    rc.expect("not-sent-card-in-view", waited(rc, lambda: card_shown(rc, "failed", mark), True, ceiling=SENT_WAIT_S), True)
    # An armed word no send takes stays armed until `fixture reset` and refuses a later case: none is left (`fixture digest` view, faults=N).
    rc.expect("nothing-left-armed", lambda: faults_armed(rc), 0)
    # int12: the refused card's keys are wider than the card and the whole open mail took their width (no margins, the top line cut).
    # round 5 (b7f68be4f: content 418.08 against view 415.89, neither the phone's width): judged once the page's view is as wide as the
    # frame's stack (`rows iphone-frame.state` stack_w: the page at rest, no cover scaling it), else not judged late
    def at_rest():
        r, fr = rc.ctl.rows("iphone-thread.cards")[0], (rc.ctl.rows("iphone-frame.state") or [{}])[0]
        if "stack_w" not in fr:
            return True, {}
        return abs(float(r["view_w"]) - float(fr["stack_w"])) <= 0.5, {"view_w": r["view_w"], "stack_w": fr["stack_w"]}
    rc.expect("page-keeps-its-width", lambda: settled(rc, at_rest, "the page's width") or (lambda r: Seen(0 < r["content_w"] <= r["view_w"] + 0.5,
              {k: r[k] for k in ("content_w", "view_w")}))(rc.ctl.rows("iphone-thread.cards")[0]), True)
    every_press_answered(rc)

    # ---- IP-openmail-draft: the field's draft sign opens the reply and its AI draft starts (the reply's own "Write a draft", iphone-reply.key.tools.0)
    dr = j.step("IP-openmail-draft", "The draft sign on the open mail's field: the reply opens, its AI draft begins")
    dr.click("iphone-thread.back")
    dr.click("iphone-inbox.list.row.%d" % row_of(dr, OM2["id"]))
    dr.click(DRAFT_SIGN)
    dr.expect("draft-sign-opens-the-reply-drafting", waited(dr, lambda: (dr.ctl.uistate().get("overlay"),
              dr.ctl.rows("iphone-reply.state")[0].get("ai_phase") not in (None, "idle")), ("iphone-reply", True)), ("iphone-reply", True))
    dr.click("iphone-reply.key.way-out")

    # ---- IP-openmail-why3: frame 31 on a mail with a full record, read under the view it sits in (the Mac's key, WhyTags.swift:13-16, :27)
    w3 = j.step("IP-openmail-why3", "Why here? on a Needs Reply flow thread: three steps (entry, AI, exit) and Open the label")
    w3.click("iphone-thread.back")
    w3.click(tab_ax(w3, NEEDS_REPLY))
    w3.click("iphone-inbox.list.row.%d" % row_of(w3, FLOW_KEPT))
    w3.click("iphone-thread.key.field-key")
    w3.click("iphone-thread.more.why")
    w3.expect("three-steps-and-open-the-label", waited(w3, lambda: (lambda w: Seen((w["open"], len(w["steps"]), w["open_label"]) == (True, 3, True),
              {k: w.get(k) for k in ("open", "place", "steps", "open_label")}))(w3.ctl.rows("iphone-thread.why")[0]), True), True)
    w3.click("iphone-thread.back")
    w3.click(tab_ax(w3, "primary"))

    # ---- IP-openmail-keeps (lead, 20 Nov, the label-chip picture): the open mail is the row tapped, by its id. The picture's path (no words
    # typed, the sheet's first row) showed "This message is not here" after the label: the mail was found by its place in the list.
    # Each More act that stays on the mail and can move its row: Label (row 0, as the picture), Pin (the row goes up), Mark unread.
    k = j.step("IP-openmail-keeps", "Label, Pin and Mark unread from More keep the open mail on screen")
    starts_from_the_inbox(k)            # rule R2: the step starts from rest
    k.click("iphone-inbox.list.row.%d" % row_of(k, OM3["id"]))   # why3 ends on Primary; msg-02 left it (IP-openmail-1's Done), msg-05 is listed
    # The unavailable page serves no `iphone-thread.open` row: the message read is then None.
    still = lambda: (lambda r: Seen(r.get("message") == OM3["id"], {"open": {x: r.get(x) for x in ("message", "up", "surface")}}))(
        (k.ctl.rows("iphone-thread.open") or [{}])[0])
    # Device line 2 (bcdec6d3b; the picture run's "click iphone-thread.more.label did nothing" beside it): each press waits for the sheet the
    # app serves as up before it presses its row, and the label beside Why here? is read with the same wait (the mail's row follows the act).
    k.click("iphone-thread.key.field-key")
    click_when(k, one(k, "iphone-thread.more", "open"), True, "iphone-thread.more.label")
    click_when(k, one(k, "iphone-thread.label", "open"), True, "iphone-thread.label.row.0")
    k.expect("label-keeps-the-mail", waited(k, still, True), True)
    k.expect("label-shows-beside-why", waited(k, lambda: bool(one(k, "iphone-thread.more", "label_value")()), True), True)
    k.click("iphone-thread.key.field-key")
    k.click("iphone-thread.more.pin")
    k.expect("pin-keeps-the-mail", waited(k, still, True), True)
    k.click("iphone-thread.key.field-key")
    k.click("iphone-thread.more.pin")                     # Pin toggles: the second tap puts the row back
    k.click("iphone-thread.key.field-key")
    k.click("iphone-thread.more.unread")
    k.expect("mark-unread-keeps-the-mail", waited(k, still, True), True)

    # ---- IP-openmail-reset: `fixture reset` clears the open mail's screen state (ThreadPhoneReset.swift). Last: the reset puts the engine's data back too.
    z = j.step("IP-openmail-reset", "fixture reset clears the open mail's header, its note sheet and the note's unsaved words; a key answers after")
    z.click("iphone-thread.back")
    z.click("iphone-inbox.list.row.%d" % row_of(z, OM2["id"]))
    z.click("iphone-thread.sender")
    z.click("iphone-thread.key.field-key")
    z.click("iphone-thread.more.note")
    z.type(RESET_WORDS)
    # the draft starts from the mail's saved note, if any (ThreadPhoneActions.swift openNote); the typed words end it
    z.expect("left-in-a-spoiling-state", lambda: (one(z, "iphone-thread.header", "open")(), one(z, "iphone-thread.note", "open")(),
             one(z, "iphone-thread.note", "draft")().endswith(RESET_WORDS)), (True, True, True))
    z.raw("fixture", "reset")
    z.click("iphone-inbox.list.row.%d" % row_of(z, OM2["id"]))
    z.expect("reset-leaves-nothing", lambda: (one(z, "iphone-thread.header", "open")(), one(z, "iphone-thread.note", "open")(),
             one(z, "iphone-thread.note", "draft")(), one(z, "iphone-thread.open", "sheet")()), (False, False, "", ""))
    z.click("iphone-thread.key.field-key")
    z.expect("a-key-answers-after-the-reset", waited(z, one(z, "iphone-thread.more", "open"), True), True)
    # r5 round 2 (the lead): the step ends on the inbox, as the search steps after it start: More closed, then Back, each press made once
    # the app serves the last one's end (the found step then checks its start, starts_from_the_inbox)
    z.key("Escape")
    z._act(lambda: served_within(z, lambda: ((z.ctl.rows("iphone-thread.more") or [{}])[0].get("open") is not True, {})))
    z.click("iphone-thread.back")
    z._act(lambda: served_within(z, lambda: back_done(z)))


# IP-openmail-1/on-the-open-mail | a tap on the row opens another surface
# IP-openmail-1/bar-reads-done-and-more | the foot bar's keys are not Done and More
# IP-openmail-1/bar-field-is-the-reply | the field is not the reply
# IP-openmail-1/done-key-in-the-accent | Done's sign in the bar's plain ink
# IP-openmail-1/field-has-the-draft-sign | the field without its draft sign
# IP-openmail-1/header-folded-at-open | the header is open before the tap (control for the next case)
# IP-openmail-1/sender-line-opens-the-header | a tap on the sender line opens nothing
# IP-openmail-1/copy-the-address | Copy the address puts another string on the clipboard
# IP-openmail-1/more-lists-its-rows | More without "Why here?"
# IP-openmail-1/label-sheet-opens | Label opens nothing
# IP-openmail-1/label-sheet-drawn | the state names the label sheet while no label sheet is drawn (its title never appears)
# IP-openmail-1/label-field-narrows | typing in the label field does not narrow the list
# IP-openmail-1/label-create-offers-the-typed-name | a typed name no label has gives no Create line
# IP-openmail-1/label-is-on-the-mail | a tap on a label does not put the mail in it
# IP-openmail-1/why-here-opens | Why here? opens nothing
# IP-openmail-1/why-here-names-a-step | Why here? lists no step
# IP-openmail-1/why-wrong-opens-the-label-sheet | Wrong? Move it opens nothing, or leaves Why here? up
# IP-openmail-1/why-here-draws-no-device-the-read-lacks | "on your Mac" drawn while the engine's read has no device field
# IP-openmail-1/why-title-where-labels-title-is | the Why here? sheet's narrower content centred, its title further in than the Labels title
# IP-openmail-1/snooze-times-24-hour | the snooze times in the phone's 12-hour form ("8:00 AM")
# IP-openmail-1/snooze-sheet-lists-its-times | the snooze sheet lacks a choice, or its words are not the one sheet's (the Mac's)
# IP-openmail-1/pick-a-date-shows-the-picker | Pick a date shows no picker
# J7.2/summary-laid-at-its-card | the summary's words laid at the screen's width (408 for a card of 324): cut and soft (a81bc0070)
# J7.2/summary-to-folds-gap | 8.5 from the Summary card to the first folded line where C2 draws 4 (the list's own 4 added)
# J7.2/folds-to-head-gap | the head's centre 36 under the folded list where C2 draws 31.5 (a 44 floor on the head row)
# IP-openmail-arrival/title-in-view-on-open-1 | the mail arrives scrolled to its end, its title above the view (first open)
# IP-openmail-arrival/title-in-view-on-open-2 | the mail opened a second time arrives scrolled to its end (the seen cards kept across opens)
# IP-openmail-1/leaving-page-keeps-the-filed-mail | during Done's pop the leaving page draws the next mail (the film's flash, cuts a5)
# IP-openmail-1/files-page-draws-the-file | the Files page opens with no file row on screen
# IP-openmail-1/files-page-lists-the-file | the files page lists another file or does not open
# IP-openmail-1/a-file-previewed | a tap on a file previews nothing
# IP-openmail-files/pdf-asked-at-the-tap | a PDF not on this iPhone opens on "No preview" and asks the engine nothing (a75389db7)
# IP-openmail-files/pdf-lands-in-the-viewer | the PDF lands and the page keeps waiting (no swap without a tap)
# IP-openmail-files/jpg-asked-at-the-tap | a picture not on this iPhone opens on "No preview" and asks the engine nothing
# IP-openmail-files/jpg-lands-in-the-viewer | the picture lands and the page keeps waiting
# IP-openmail-files/docx-asked-at-the-tap | a Word file not on this iPhone opens on "No preview" and asks the engine nothing
# IP-openmail-files/docx-lands-in-the-viewer | the Word file lands and the viewer's file is not on the disk
# IP-openmail-files/refused-fetch-says-so | a refused fetch keeps "Downloading…" on the page with no Try again (5f402432c on the device: the page's own ask asked again)
# IP-openmail-files/refused-sentence-in-one-language | the refused page's sentence carries the engine's English reason (ruling A1.6), or the row drops it
# IP-openmail-files/try-again-asks-again | Try again leaves the page on the failure
# IP-openmail-files/try-again-lands-in-the-viewer | after Try again the file lands and the viewer says it cannot show it
# IP-openmail-files/name-once-on-the-wait | the wait draws the file's name under its sign as well as in the title (c5332c572)
# IP-openmail-files/name-once-on-the-failure | the failure draws the file's name as its own title as well as the page's (c5332c572)
# IP-openmail-files/files-step-leaves-the-inbox | the files step ends with its last mail still up (its last Back dropped)
# IP-openmail-src/no-store-read-in-a-view-body | a view body reads the files from the store at every render (a75389db7 ThreadFiles.of)
# IP-openmail-1/preview-done-back-to-the-mail | Done on the preview stays on the preview
# IP-openmail-1/word-is-the-mail-before-done | a late appear of the inbox writes iphone-inbox under the open mail after the preview returns
# IP-openmail-1/done-returns-to-the-inbox | Done leaves the mail up
# IP-openmail-1/done-shows-the-capsule | Done returns without the undo capsule
# IP-openmail-2/written-in-the-app-colours | a written mail drawn on a paper
# IP-openmail-2/body-at-the-reading-size | the body smaller than the drawing's 16 pt
# IP-openmail-2/quote-folded-behind-one-pill | the quote shown open, or no pill
# IP-openmail-2/pill-opens-the-rest | the pill opens nothing
# IP-openmail-2/full-mail-shows-the-paper | Full mail does not switch the written mail
# IP-openmail-2/designed-keeps-its-paper | a designed mail drawn in the app's colours
# IP-openmail-2/its-words-in-the-app-colours | Its words does not switch the designed mail
# IP-openmail-2/wide-paper-measured | the wide mail's page never measures
# IP-openmail-2/wide-nothing-cut-at-the-right | the wide mail laid at 700 pt without scale
# IP-openmail-2/wide-shrunk-to-fit | the wide mail shown at its own size
# IP-openmail-2/wide-after-a-pinch-scrolls-both-ways | after a pinch the wide mail does not scroll both ways
# IP-openmail-3/more-lists-the-new-rows | More without Junk, Block sender or New message
# IP-openmail-3/junk-moves-the-mail | Junk writes nothing to the mail
# IP-openmail-3/junk-leaves-the-mail | Junk leaves the mail up
# IP-openmail-3/word-is-the-mail-before-more | a late appear of the inbox writes iphone-inbox under the open mail after Junk's return
# IP-openmail-3/block-asks-first-naming-the-address | Block sender asks nothing, or its confirm does not name the address
# IP-openmail-3/nothing-blocked-before-the-confirm | Block sender blocks on the first tap, before the confirm
# IP-openmail-3/cancel-closes-and-blocks-nothing | Cancel blocks the sender or leaves the confirm up
# IP-openmail-3/block-blocks-the-sender | Block on the confirm writes nothing
# IP-openmail-3/reply-all-opens-the-reply-screen | Reply all opens nothing, or the composer instead of the reply screen
# IP-openmail-3/reply-way-out-back-to-the-mail | the reply screen's way out leaves the reply screen up
# IP-openmail-4/new-message-opens-the-composer | New message opens nothing
# IP-openmail-5/more-lists-forward | More without Forward
# IP-openmail-5/forward-opens-the-composer-as-a-forward | Forward opens a new message, or nothing
# IP-openmail-5/refused-forward-says-so | a refused Forward says nothing in the failure line
# IP-openmail-5/refused-forward-shows-the-kept-draft | a refused Forward replaces the kept draft with a forward of the new mail
# IP-openmail-3/block-keeps-the-mail | the open mail is found by its place in the list: Block slides it away
# IP-openmail-keeps/label-keeps-the-mail | the open mail is found by its place in the list: the label slides it away
# IP-openmail-preview/field-empty-before-the-other-word | the search's clear control leaves the earlier word in the field
# IP-openmail-found/field-focused-before-typing | the field's tap answers but the field never takes the keyboard (find_focus False, keyboard_h 0)
# IP-openmail-preview/field-focused-before-typing | the field's tap answers but the field never takes the keyboard
# IP-openmail-preview/field-focused-before-the-longer-word | the field's tap for the longer word answers but the field never takes the keyboard
# IP-openmail-preview/field-focused-before-the-other-word | the field's tap for the other word answers but the field never takes the keyboard
# IP-openmail-phrase/field-focused-before-typing | the field's tap answers but the field never takes the keyboard
# IP-openmail-return/field-focused-before-typing-moved | the field's tap answers but the field never takes the keyboard
# IP-openmail-return/field-focused-before-typing-held | the field's tap answers but the field never takes the keyboard
# IP-openmail-found/search-left-on-its-screen | Back from the mail lands on the inbox: the way-out slot there is Mailboxes
# IP-openmail-preview/search-left-on-its-screen | Back from the other mail lands on the inbox: the way-out slot there is Mailboxes (0c5503a74)
# IP-openmail-phrase/search-left-on-its-screen | Back from the mail lands on the inbox: the way-out slot there is Mailboxes
# IP-openmail-return/search-left-moved-on-its-screen | Back from the mail lands on the inbox: the way-out slot there is Mailboxes
# IP-openmail-return/search-left-held-on-its-screen | Back from the mail lands on the inbox: the way-out slot there is Mailboxes
# IP-openmail-found/search-left | after Back the way out is Mailboxes and the Mailboxes screen serves no Back: the step ends on Mailboxes
# IP-openmail-preview/search-left | after Back the way out is Mailboxes and the Mailboxes screen serves no Back: the step ends on Mailboxes
# IP-openmail-phrase/search-left | after Back the way out is Mailboxes and the Mailboxes screen serves no Back: the step ends on Mailboxes
# IP-openmail-return/search-left-moved | after Back the search serves no way out (no Cancel): the search stays with its words
# IP-openmail-return/search-left-held | after Back the search serves no way out (no Cancel): the search stays with its words
# IP-openmail-found/every-press-answered | a press of the step is refused (the search's Return does nothing)
# IP-openmail-preview/every-press-answered | a press of the step is refused (the search's Return does nothing)
# IP-openmail-phrase/every-press-answered | a press of the step is refused (the search's Return does nothing)
# IP-openmail-return/every-press-answered | a press of the step is refused (the search's Return does nothing)
# IP-openmail-return/field-empty-on-one-pane-moved | on one pane, after Back the clear leaves the earlier word in the field
# IP-openmail-return/field-empty-on-one-pane-held | on one pane, after Back the clear leaves the earlier word in the field
# IP-openmail-found/field-empty-before-typing | the search opens holding an earlier search's word and its clear control leaves it
# IP-openmail-preview/field-empty-before-typing | the search's clear control leaves the earlier steps' words in the field
# IP-openmail-phrase/field-empty-before-typing | the search's clear control leaves the earlier steps' words in the field
# IP-openmail-return/field-empty-before-typing-moved | the search's clear control leaves the earlier steps' words in the field
# IP-openmail-return/field-empty-before-typing-held | the search opens holding an earlier search's word and its clear control leaves it
# IP-openmail-keeps/label-shows-beside-why | the mail's label is not served beside Why here?
# IP-openmail-keeps/pin-keeps-the-mail | the open mail is found by its place in the list: the pin slides it away
# IP-openmail-keeps/mark-unread-keeps-the-mail | the open mail is found by its place in the list: mark unread slides it away
# IP-openmail-6/send-scroll-cut | after a send the page moves to the sending card by an animated scroll behind the wave (wave-w9 pictures 10 to 11)
# IP-openmail-6/field-reads-continue-draft | with the mail's draft kept, the field still reads "Reply to …" (pair 083, drawing 38)
# IP-openmail-6/keys-let-go-after-send | the keyboard stays up over the mail after the send (the bar raised above its place at rest)
# IP-openmail-6/the-mail-is-on-top | the kept draft's composer stays on top after its Cancel
# IP-openmail-6/draft-kept-card-in-view | a kept draft's new card does not scroll the mail (the card stays under the foot bar)
# IP-openmail-6/sending-card-in-view | the sending card does not scroll the mail
# IP-openmail-6/sending-card-clear-of-the-capsule | the capsule lies over the sending card's last line (pair 081)
# IP-openmail-6/one-scroll-for-the-send | a send scrolls the mail more than once (local7: 5 to 9)
# IP-openmail-6/sent-card-in-view | the card turning sent does not scroll the mail
# IP-openmail-6/not-sent-card-in-view | the Not sent card does not scroll the mail
# IP-openmail-6/reply-editing-before-the-draft-words | the reply opens in a phase other than editing: the words would fall into the shared buffer
# IP-openmail-6/reply-editing-before-the-sent-words | the reply opened again on the kept draft is not editing when the words come
# IP-openmail-6/reply-editing-before-the-refused-words | the reply opened right after a send still serves the send's phase (the device's text '' of 0c5503a74)
# IP-openmail-6/send-served | the reply screen serves its Send late (after the wait): the press comes before it and does nothing
# IP-openmail-6/every-press-answered | the reply screen's Send is refused although served (the armed send is never tried)
# IP-openmail-6/nothing-left-armed | the refusal armed for the reply's send is never taken and stays armed for a later case
# IP-openmail-6/page-keeps-its-width | the open mail takes the width of a card wider than the screen (the slot not held to the width it is given)
# IP-openmail-draft/draft-sign-opens-the-reply-drafting | the draft sign opens the reply with no AI draft begun, or opens nothing
# IP-openmail-why3/three-steps-and-open-the-label | the record asked under "primary" (not the view the mail sits in): no steps, no Open the label
# IP-openmail-reset/left-in-a-spoiling-state | the header does not open before the reset (control for the next case)
# IP-openmail-reset/reset-leaves-nothing | a reset that keeps the open mail's state (the unsaved note words come back)
# IP-openmail-reset/a-key-answers-after-the-reset | after the reset the open mail's More key opens nothing
# IP-openmail-preview/same-mail-keeps-the-scroll | a longer word for the mail already shown starts the page again at its top (the person's scroll lost)
# IP-openmail-preview/another-mail-shows-its-top | another mail on the page that stays keeps the old mail's scroll
# IP-openmail-preview/another-mail-marks-its-word | another mail on the page that stays shows its found word unmarked (the marks ran before its body was there)
# IP-openmail-preview/another-mail-word-in-view | another mail's found word is marked but stays under the keyboard
# IP-openmail-phrase/phrase-marks-kept | after the open a left page writes found_marks 0 after the shown page wrote its count
# IP-openmail-phrase/phrase-marked | a quoted phrase marks nothing in the mail (looked for as one word with its quotes)
# IP-openmail-phrase/phrase-word-in-view | a quoted phrase is marked but its first mark stays under the keyboard (the move did not run)
# IP-openmail-return/move-undone-when-withdrawn | the mail stays at the found word after the search finds nothing (s19 picture 10)
# IP-openmail-return/finger-scroll-stays | the person's own scroll is undone with the search's move
# IP-openmail-phrase/phrase-marked-once | the quoted phrase is cut into its words: every "EUR" of the mail is marked (16e07a6db, 13.png)
# IP-openmail-found/search-open-marks-the-words | the mail opened from a search marks none of its found words (D7)
# IP-openmail-found/marks-the-text-whatever-the-place | a result found by its subject and its file marks only at the passage's place: the word in the text stays unmarked (b1b4cdc3e)
# IP-openmail-found/shown-page-takes-the-scroll | the page on the screen does not count as shown: the scroll door's ask is never taken
# IP-openmail-found/first-mark-in-view | opened from a search the mail stays at its top: the found word stands under the keyboard
# IP-openmail-found/list-open-at-the-top | opened from the list the mail is scrolled (to an old found word)
# IP-openmail-found/list-open-marks-nothing | the mail opened from the list keeps the search's marks
# IP-openmail-src/every-act-has-a-drawn-control | an act with no drawn control of its id (a ghost click added to the copy)
# IP-openmail-src/no-gradient-of-its-own | the open mail draws a fade of its own over the frame's foot ground (a ghost gradient added to the copy)
# IP-openmail-src/every-sentence-is-in-the-catalogue | a sentence of the part with no catalogue entry in the 14 languages (a ghost sentence added to the copy)
# IP-openmail-src/screen-split-at-the-cap | the screen file holds the pane forms and the overlay again, or a piece passes 200 lines
# IP-openmail-src/header-date-by-phone-rule | the header card's Date keeps the Mac's long form ("Saturday, November 21, 2026 at 09:12")
# IP-openmail-src/closed-duo-subject-is-the-boards | the closed Duo's mail subject takes the list's head (30 in a 62 block, .dhead) in place of .mailm .subj
# IP-openmail-src/capsule-line-from-the-foot | the cards' room adds the capsule's height over the paper ground, which stands under the foot's top (local8: 1.7 into the capsule)
# IP-openmail-src/no-own-back-drag | the open mail keeps its own edge drag for Back beside the system's pop (one swipe pops twice)
# IP-openmail-src/page-scroll-settles | the row's scroll rides the view's tap only (the socket's tap moves nothing), the card's scroll runs unsettled, or the page at its end does not follow the content's growth
# IP-openmail-src/leaving-page-sheet-nil-dropped | the screen binds the shared sheet raw: a leaving page's late dismissal clears the More the new page asked
# IP-openmail-src/page-lines-as-drawn | the title 28, the chip 16 with 3 around, the header line 19, the copy line on a 44 floor (local27: the page 5 low, the card 10 tall)
# J7.2/chips-line-as-drawn | the chips' line is 22 tall where the drawing's is 19
# J7.2/summary-under-the-title-as-drawn | the Summary card starts 42 under the title where the drawing has 39
# IP-openmail-1/header-lines-34-apart | the header card's lines stand 35.5 apart where the drawing has 34
# IP-openmail-1/header-copy-line-and-end | "Copy the address" 40 under the last line and 24 over the card's end (drawn 34 and 20)
# IP-openmail-src/test-scroll-door | the scroll door is missing, or open in the owner's copy (not gated on the fixture core)
# IP-openmail-src/paper-view-registry | the fit keeps ONE weak web view, left nil when the page that set it last goes (the pinch finds no page)
# IP-openmail-src/mic-key-dictates | "Dictate a reply" only opens the reply (state.reply), the dictation never starts
# IP-openmail-src/composer-through-router | New message writes the bare overlay word and the open mail stays on top (local50)
# IP-openmail-src/preview-ground-whole-screen | the preview draws the grouped ground and the frame the list's: a white column beside a grey page
# IP-openmail-src/summary-laid-once | the summary's words animate and interpolate across a change of width (the soft, cut lines of a81bc0070)
# IP-openmail-src/found-words-marked | the open takes no search passage, or marks it on the first frame (a cost on the open)
# IP-openmail-src/found-key-holds-the-words | the marks and the move are keyed by the mail and the passage's line: "quote" keeps the marks and move of "q"
# IP-openmail-src/paragraph-boxes-always | a paragraph's box is kept only while marks stand: the move never finds it (found_mark_top -1)
# IP-openmail-src/mail-changes-in-place | every preview resets and begins the page again, the same mail included
# IP-openmail-src/phrase-words-and-move | the typed phrase is looked for whole, with its quotes, and the move is never re-armed
# IP-openmail-src/done-mail-offers-mark-not-done | the open mail's files at 688a71ef7: a done mail keeps "Mark done" and leave() refuses with no word
# IP-openmail-found/back-names-the-results | the Back key over the search keeps a fixed "All inboxes" (b7e486e55's ThreadTopLine)
# IP-openmail-found/back-lands-on-the-results | Back from the mail opened from the search lands on the inbox while its key says "Results"
# IP-openmail-found/back-names-the-list | the Back key on a mail opened from the list reads "Results" (a word that does not follow where Back lands)
# IP-openmail-found/back-lands-on-the-list | Back from the mail opened from the list lands on Mailboxes while its key names the list
# IP-openmail-src/mark-done-by-its-own-id | ThreadPhoneActions.swift at c6d7571cd: Mark done on a mail no inbox row holds is refused
# IP-openmail-notdone/mark-done-files-a-snoozed-mail | Mark done on the snoozed mail opened from the search is refused ("Mark done was refused"), the mail stays
# IP-openmail-src/page-records-keep-their-box | the open mail's files at 3ad8f86e4: the stack's top counts as shown for every shared record
# IP-openmail-src/page-on-top-takes-its-cards | the open mail's files at c6d7571cd: the page on top whose box does not count as shown drops its cards' reports
# IP-openmail-notdone/key-reads-mark-done | the mail opened from the search draws another word than "Mark done" in the way-out slot
# IP-openmail-notdone/done-files-the-mail | Mark done on the mail opened from the search leaves it in the inbox
# IP-openmail-notdone/done-mail-key-reads-mark-not-done | the done mail opened again keeps "Mark done" (probe s57, 688a71ef7)
# IP-openmail-notdone/mark-not-done-brings-it-back | Mark not done does nothing a person can see (the dead key of probe s57)
# IP-openmail-notdone/key-reads-mark-done-again | after Mark not done the key keeps "Mark not done"
# IP-openmail-notdone/every-press-answered | the way-out key of the done mail is refused
# IP-openmail-notdone-back/done-from-the-search | Mark done on the mail found by "payout" leaves it in the inbox
# IP-openmail-notdone-back/back-in-the-inbox | Mark not done unarchives the mail but the inbox does not list it again
# IP-openmail-src/move-waits-for-the-paragraph-box | the open mail's files at b5af529b2: the move is given up when the marked paragraph has no box after two yields
# IP-openmail-src/move-reads-its-own-page | the open mail's files at b3b6c84d9: the move reads ThreadDrawn.viewport, the record a lifted page wrote last
# IP-openmail-src/move-belongs-to-passage | a withdrawn passage leaves the mail at the search's move
# IP-openmail-src/phrase-kept-whole | the marker cuts a handed phrase into its words and marks each word wherever it stands
# IP-openmail-src/rows-serve-their-frames | the message rows serve no box, so a driven case cannot see an opened row in view or the bar drawn
# IP-openmail-src/no-fixed-tall-sheet | a sheet of the part keeps a fixed medium or large height and stands half empty under its content
# IP-openmail-src/files-line-kind-first | a file's second line says where it is without its kind (drawing 26 and the Mac's card start with the kind)
# IP-openmail-src/header-one-line | the header's values wrap on two lines where drawing 24 cuts each field on one line
# IP-openmail-src/sheets-look-8359 | thin signs in the sheets, a Why sheet taller than its content, label rows as whole paths "Work > Clients"
# IP-openmail-src/one-scroll-per-card-change | a card change scrolls to an anchor computed at call time and asks again after each motion (local7)
# IP-openmail-src/arrival-never-scrolls | an open keeps the cards' record (no forget), or a re-appear within the open never scrolls a changed card
# IP-openmail-src/no-reply-capsule-mounted | the open mail still mounts the reply's own capsule (deleted in lane/reply 02de92913)
# IP-openmail-src/top-right-as-drawn | the top line's arrows keep 44 boxes 2 apart, so the counter and arrows stand 8 to 18 too far left
# IP-openmail-src/late-sheet-nil-dropped | a sheet that leaves writes its late nil over the sheet asked after it (More's Snooze did nothing)
# IP-openmail-src/back-links-are-the-frames | a back link of the part types its own heavy `chevron.left` where the frame draws the board's
# IP-openmail-src/title-keeps-the-system-break | the title is swapped for a UIKit label (lineBreakStrategy) to force the drawing's break, losing its selection
# IP-openmail-src/gap-under-the-label-line | the Summary card stands right under the label line, without the drawn 12
# IP-openmail-src/thread-made-once-per-change | thread(_:) makes the thread at every read again (the kept thread never answers: s235's 8 makes per tap)
# IP-openmail-src/mark-read-off-the-tap | the files at a5536493e: begin runs m.perform(.openThread) in the tap's turn, waiting on the writer, then refresh()
# IP-openmail-src/thread-keys-handed | ThreadPhoneKeys.swift at a5536493e: set() builds the keys in every body that asks, with two core reads each time
# IP-openmail-src/written-parts-kept | the files at a5536493e: ThreadBodyWay.written runs the HTML-to-text passes at every evaluation of the body
# IP-openmail-src/date-words-kept | ReaderFacts.swift at a5536493e: two new DateFormatters per message on the main actor
# IP-openmail-src/leaving-page-holds-its-mail | close() drops the shown mail and the target falls back to the focused row (the next mail) during the pop
# IP-openmail-src/failure-capsule-sides | the refused act's capsule keeps the typed 270 width where the board gives it its place less 44 each side
# IP-openmail-src/title-has-the-frames-id | a form of the title carries no measurable `iphone-thread.title` (the frame's cases read NOT JUDGED)
# IP-openmail-src/whole-thread-beside-reply | beside a reply the mail pane keeps a compact head with one message, the earlier ones out of reach
# IP-openmail-src/title-top-served | the socket serves no measured top of the title, only the rule
# IP-openmail-src/duo-title-size-as-drawn | the Duo's mail draws its title at the phone's 23 where the board says 22
# IP-openmail-src/title-inset-as-drawn | beside the Duo column the title keeps the phone's 6 pt top, about 20 points high
# IP-openmail-src/files-page-as-drawn | the Files page stands on the grouped grey, the count beside the title, plain rows
# IP-openmail-src/why-steps-as-drawn | the Why steps run without lines, their card at the words' inset and 8 above the buttons
# IP-openmail-src/sheet-rows-47-apart | a sheet's rows stand at the 44 floor where frame 28 draws them 47 apart
# IP-openmail-src/key-says-mark-done | the open mail's way-out key says "Done" where the Mac and the inbox say "Mark done"
# IP-openmail-src/star-from-the-frame | the part keeps its own copy of the star's path, or the draft key keeps the filled system star
# IP-openmail-src/more-glyphs-as-drawn | More draws the badge envelope, the double arrow, the filled sparkle or the rich doc
# IP-openmail-src/pictures-line-as-drawn | the paper's line counts pictures only, with no trackers and no Load once
# IP-openmail-src/label-sheet-as-drawn | the Labels sheet lists plain rows on the sheet ground, not tile rows in one card
# IP-openmail-src/why-sheet-as-drawn | the Why sheet draws its place in the grey line, or "Wrong? Move it" as a filled key
# IP-openmail-src/sheets-on-the-panel-ground | the sheets keep the list's white ground, or a row's hairline starts at the words
# IP-openmail-src/one-star-sign | a sign of the part names the many-star "sparkles" where the drawings draw one star (a ghost file with it added)
# IP-openmail-src/head-as-drawn | the opened mail's head puts its emblem in a wider box (the name pushed right) or draws a chevron drawing 23 lacks
# IP-openmail-src/why-on-the-chip-line | "Why here?" keeps a 44 pt line of its own under the title (about 35 under it, drawn about 20)
# IP-openmail-src/summary-from-the-macs-store | the Summary card draws words of its own instead of the Mac reader's summary store
# IP-openmail-src/no-top-line-beside-the-column | the open mail draws its top line while the keys stand in the closed Duo's side column (drawing C2) or in the upright split (drawing O4)
# IP-openmail-src/more-sheet-shows-its-lines | the More sheet asks for the medium height (its last lines cut, frame 28 draws all twelve)
# IP-openmail-src/undrawn-doors-are-the-named-list | an undrawn door missing from the named list, or a name on it that is drawn
# IP-openmail-found/the-mail-is-on-screen | the result's open leaves the foot's keys on the search (s112's form a: the picture shows the results)
# IP-openmail-preview/the-mail-is-on-screen | the result's open leaves the foot's keys on the search (s112's form a)
# IP-openmail-phrase/the-mail-is-on-screen | the result's open leaves the foot's keys on the search (s112's form a)
# IP-openmail-return/the-mail-is-on-screen | the result's open leaves the foot's keys on the search (s112's form a)
# IP-openmail-notdone/the-mail-is-on-screen | the done mail opened again: the screen word the search's, the stack and the foot's keys the mail's (s113's form b)
# IP-openmail-back-light/theme-applied | the light theme is not applied
# IP-openmail-back-light/back-keeps-the-inbox-word | a late appear writes iphone-thread after Back (begin without its condition)
# IP-openmail-back-dark/theme-applied | the dark theme is not applied
# IP-openmail-back-dark/back-keeps-the-inbox-word | a late appear writes iphone-thread after Back (begin without its condition)


# MUTANTS: per check, the mutation of the app that must turn it red.
# J7.2/mail-unread-before-open | the mail is already read before the thread opens (control for opening-marks-read)
# J7.2/arrives-by-control | a tap on the row opens another surface
# J7.2/open-thread-is-the-tapped-one | the thread shows another mail's conversation
# J7.2/opened-message | the thread is open on another message
# J7.2/subject | the thread shows another subject
# J7.2/participants | the participants are missing or reordered
# J7.2/account-name-shown | the thread does not name its account
# J7.2/older-messages-folded | every message is expanded or every one folded
# J7.2/folded-mails-show-the-day | a folded earlier mail shows the rule's time with its clock ("Nov 16 14:02") where the line draws the day without it
# J7.2/folded-mails-show-words | a folded earlier mail shows its name and day with no words
# J7.2/summary-card-shows-the-engines-summary | the open mail draws no Summary card, or words that are not the engine's summary
# J7.2/senders-in-order | messages are listed newest first
# J7.2/attachment-listed | the attachment is not listed
# J7.2/opening-marks-read | opening leaves the mail unread
# J7.2/opening-keeps-it-in-the-inbox | opening archives the mail
# J7.2/no-pill-without-a-code | the pill shows on a mail that has no code
# J7.2/body-shown-online | the body stays "not downloaded" while online
# J7.3/arrives-by-control | Back leaves the thread up
# J7.3/mail-still-listed-after-back | Back takes the mail out of the inbox
# threadphone-pill/opens-from-the-list | the row of the new mail opens another mail
# threadphone-pill/code-pill-shows-the-code | the pill shows no code or a wrong one
# threadphone-pill/more-panel-closes-on-pick | the panel stays up after a pick
# threadphone-pill/unread-before-the-tap | Mark unread does not mark the mail unread (control for the copy case)
# threadphone-pill/not-copied-before-the-tap | the pill says Copied before the tap (control for copied-label)
# threadphone-pill/copied-label | no Copied confirmation
# threadphone-pill/clipboard-is-the-code | the clipboard gets another string
# threadphone-pill/code-mail-marked-read | the copy leaves the mail unread
# threadphone-pill/copying-never-archives | copying archives the message
# threadphone-pill/copied-mail-stays-in-the-inbox | copying takes the message out of the inbox
# threadphone-offline/offline-body-says-so | offline shows the old body or nothing
# threadphone-offline/offline-sentence-in-words | the offline sentence is blank or another text
# threadphone-offline/online-body-has-text | the body stays "not downloaded" once online (control for the two cases above)
# J8.4/more-opens-the-panel | the More control opens nothing
# J8.4/note-opens-from-more | the Note item opens nothing
# J8.4/typed-text-is-in-the-note | typing does not reach the note
# J8.4/note-sheet-closes-on-save | Save leaves the sheet up
# J8.4/note-saved-text | Save does not keep the text
# J8.4/note-read-back | the saved note does not come back in the sheet
# J8.4/note-close-closes-the-sheet | the close control does nothing
# threadphone-controls/unfold-earlier-message | a tap on an earlier message does nothing
# threadphone-controls/scroll-place-served-and-steady | the drawn row's scroll_y stays 0 after the tap scrolled the page (or drifts between reads)
# threadphone-controls/pin-from-more | the Pin item does nothing
# threadphone-controls/mark-unread-from-more | the Mark unread item does nothing
# threadphone-controls/reload-keeps-the-body | reload blanks the body or the messages
# threadphone-controls/snooze-leaves-the-thread | Snooze leaves the thread up
# threadphone-controls/snooze-snoozes-the-mail | Snooze leaves the mail where it was
# threadphone-controls/archive-leaves-the-thread | Archive leaves the thread up
# threadphone-controls/archive-archives-the-mail | Archive does nothing to the mail
# threadphone-controls/archived-mail-leaves-the-list | the archived mail stays in the list
# threadphone-controls/reply-left-for-the-inbox | the reply screen stays under the mail after its way out and the mail's Back
# threadphone-controls/reply-opens-the-reply-screen | the field opens the composer's sheet, or nothing, instead of the reply screen


# ---------------------------------------------------------------- the selftest: a stand-in socket written from the journey and the fixture
# The model follows the journey's words (docs/JOURNEYS.md J7.2, J7.3, J8.4), never the Swift screen. Each declared mutant is one flaw in it; the
# check that names it must go red. A second table deletes one ACT (the `skip` hook drops it) and demands the check that reads its effect goes red,
# because a check already true before its act is decoration.

OPENMAIL_ROWS = ("iphone-thread.cards", "iphone-thread.block", "iphone-thread.header", "iphone-thread.label", "iphone-thread.why", "iphone-thread.snooze", "iphone-thread.files", "iphone-thread.paper")
SAMPLES = {"written": ("written", "app"), "designed": ("designed", "original"), "wide": ("designed", "original")}


class OpenMailModel:
    """Screens 23 to 32 on the stand-in, from the drawing's words and the plan's finish lines. Each `m("IP-openmail-…")` is one declared flaw."""

    def openmail_init(self):
        self.theme, self.header, self.clip_addr, self.label_open, self.query, self.labels = "light", False, None, False, "", {}
        self.why_open, self.snooze_open, self.picking, self.page, self.previewed = False, False, False, "", None
        self.sample, self.flipped, self.fold, self.zoomed, self.capsule, self.backs = None, False, False, False, [], 0
        self.spam, self.blocked, self.block_open = set(), set(), False
        self.reply_up = False
        self.armed = {}
        self.file_state, self.file_kind, self.file_id, self.file_line, self.retried = None, "", "", "", False
        # round 2: the stand-in reads the delivered sources for the two rules the device run of d37094624 broke (the engine's read sends the
        # landing's event; the page's own ask after a refused tap asks nothing), so it fails as the device did on the sources before them
        self.read_sends, self.asks_again = landing_read_sends(), not failed_not_asked_again()
        self.name_texts = preview_name_texts()      # correction 1: the texts that draw the file's name on the wait and the failure, from the source
        self.store_read_texts = ({"ThreadPhoneFiles.swift": "    var body: some View {\n        let core = m.core.attachments(messageId: t.messageId)\n"}
                                 if self.m("IP-openmail-src/no-store-read-in-a-view-body") else None)
        self.reply_words, self.fail_armed, self.kinds, self.scrolls, self.sending_reads, self.hidden = "", False, [], 0, 0, False       # the reply screen pushed over the mail (int8: a row tapped under it, then Back, read iphone-thread)
        self.draft_work, self.draft_key, self.kind, self.failure, self.composer_focus = False, None, None, "", False
        self.ghost_act = "iphone-thread.ghost" if self.m("IP-openmail-src/every-act-has-a-drawn-control") else None
        self.doors = {"iphone-thread.reload": "x"} if self.m("IP-openmail-src/undrawn-doors-are-the-named-list") else None
        self.ghost_words = "A sentence with no catalogue entry" if self.m("IP-openmail-src/every-sentence-is-in-the-catalogue") else None
        self.ghost_gradient = "LinearGradient(stops: [], startPoint: .top, endPoint: .bottom)" if self.m("IP-openmail-src/no-gradient-of-its-own") else None
        self.split_texts = ({"ThreadPhoneScreen.swift": "public var body\nvar frameDrawsTop\nstruct ThreadFailureLine\n"}
                            if self.m("IP-openmail-src/screen-split-at-the-cap") else None)
        self.header_date_text = ("struct ThreadHeaderCard\nrow(ThreadPhoneWords.date, ReaderWords.fullDate(ms))\n"
                                 if self.m("IP-openmail-src/header-date-by-phone-rule") else None)
        self.subject_texts = (("static let subjectTopInColumn: CGFloat = 22\nsubjectDuo = TextStyleToken(size: 30, lineHeight: 34.5,", "", "PhoneHead.of(frame")
                              if self.m("IP-openmail-src/closed-duo-subject-is-the-boards") else None)
        self.capsule_text = ("static func room(view: CGRect) -> CGFloat {\n return max(gap, view.maxY - top + gap) + capsuleRoom\n    }"
                             if self.m("IP-openmail-src/capsule-line-from-the-foot") else None)
        self.back_drag_texts = ({"ThreadPhoneScreen.swift": ".simultaneousGesture(edgeBack)\nDragGesture(minimumDistance: 16).onEnded { _ = state.close(m) }\n"}
                                if self.m("IP-openmail-src/no-own-back-drag") else None)
        self.settle_texts = (("private func revealCards() {\n guard f.pending, f.cards.height > 0 else { return }\n DispatchQueue", "")
                              if self.m("IP-openmail-src/page-scroll-settles") else None)
        self.sheet_bind_text = ('.phoneSheet(item: Binding(get: { state.sheet }, set: { state.sheet = $0 })) { s in ThreadSheetHost(sheet: s) }\n'
                                if self.m("IP-openmail-src/leaving-page-sheet-nil-dropped") else None)
        self.lines_texts = (("static let subject = TextStyleToken(size: 23, lineHeight: 28,", ".padding(.vertical, WhooshSpacing.s2 + 1)")
                            if self.m("IP-openmail-src/page-lines-as-drawn") else None)
        self.door_text = ('c["iphone-thread.test.scroll.end"] = { _ in state.scrollAsk = -1; return true }\n'
                          if self.m("IP-openmail-src/test-scroll-door") else None)
        self.paper_text = ("    weak var view: WKWebView?\n    /// A web view is drawn\n" if self.m("IP-openmail-src/paper-view-registry") else None)
        self.mic_texts = (('let mic = PhoneKey(id: field + ".mic", slot: .field, symbol: "mic", word: "Dictate a reply") { _ = state.reply(m) }\n', "")
                          if self.m("IP-openmail-src/mic-key-dictates") else None)
        self.composer_text = ('ComposerPhoneFeature.compose(m)\nm.overlay = "iphone-composer"\n' if self.m("IP-openmail-src/composer-through-router") else None)
        self.ground_texts = (("PhoneFrameGrounds.add(surface: ThreadPhoneKeys.surface, ground: .list) { nil }\n", ".background(PhoneGround.grouped.ignoresSafeArea())\n")
                             if self.m("IP-openmail-src/preview-ground-whole-screen") else None)
        self.summary_text = ("Text(text).whooshText(ThreadMetrics.summaryText).fixedSize(horizontal: false, vertical: true)\n"
                             if self.m("IP-openmail-src/summary-laid-once") else None)
        self.found_texts = ({"ThreadPhoneState.swift": "public func open(messageId id: String, unfolding hit: String?, in m: AppModel) -> Bool {\n"}
                            if self.m("IP-openmail-src/found-words-marked") else None)
        self.found_key_texts = (("", ".task(id: (ThreadFound.passage(thread)?.text ?? \"\") + thread.messageId)\nkey: thread.messageId + p.text)\n")
                                if self.m("IP-openmail-src/found-key-holds-the-words") else None)
        self.boxes_text = (".onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in if !marks.isEmpty { paragraphBoxes[i] = box } }\n"
                           if self.m("IP-openmail-src/paragraph-boxes-always") else None)
        self.in_place_texts = (("func open(messageId id: String, unfolding hit: String?, passage: ReaderPassage?, in m: AppModel) -> Bool {\n        reset()\n    }\n", "")
                               if self.m("IP-openmail-src/mail-changes-in-place") else None)
        self.phrase_text = ("SearchPhoneWords.spans(p.letters, in: text)\n" if self.m("IP-openmail-src/phrase-words-and-move") else None)
        self.return_texts = (("", "ThreadFound.forget(); return\n") if self.m("IP-openmail-src/move-belongs-to-passage") else None)
        self.own_page_texts = (base_texts(OWN_PAGE_BASE, OWN_PAGE_FILES) if self.m("IP-openmail-src/move-reads-its-own-page") else None)
        self.move_wait_texts = (base_texts(MOVE_WAIT_BASE, MOVE_WAIT_FILES) if self.m("IP-openmail-src/move-waits-for-the-paragraph-box") else None)
        self.not_done_texts = (base_texts(NOT_DONE_BASE, NOT_DONE_FILES) if self.m("IP-openmail-src/done-mail-offers-mark-not-done") else None)
        self.mark_done_text = (base_texts(MARK_DONE_BASE, ("ThreadPhoneActions.swift",))["ThreadPhoneActions.swift"]
                               if self.m("IP-openmail-src/mark-done-by-its-own-id") else None)
        self.page_box_texts = (base_texts(PAGE_BOX_BASE, CARDS_ON_TOP_FILES) if self.m("IP-openmail-src/page-records-keep-their-box") else None)
        self.cards_on_top_texts = (base_texts(CARDS_ON_TOP_BASE, CARDS_ON_TOP_FILES) if self.m("IP-openmail-src/page-on-top-takes-its-cards") else None)
        self.whole_text = ("SearchLetters.words(p.letters.flatMap { $0.split(whereSeparator: { $0.isWhitespace }).map { $0 } })\n"
                           if self.m("IP-openmail-src/phrase-kept-whole") else None)
        self.probe_text = ('"answered": answered]' if self.m("IP-openmail-src/rows-serve-their-frames") else None)
        self.sheet_detent_texts = ({"ThreadPhoneNote.swift": ".presentationDetents([.medium, .large])\n"} if self.m("IP-openmail-src/no-fixed-tall-sheet") else None)
        self.files_line_text = ('sub: f.local ? ThreadPhoneWords.onThisPhone : ThreadPhoneWords.notOnThisPhone\n' if self.m("IP-openmail-src/files-line-kind-first") else None)
        self.header_text = ('struct ThreadHeaderCard {\n private func row() { Text(v).fixedSize(horizontal: false, vertical: true) }\n}\n'
                            if self.m("IP-openmail-src/header-one-line") else None)
        self.look8359_texts = ({"ThreadPhoneSpark.swift": "Image(systemName: symbol).font(.system(size: size * 0.8))\n"}
                               if self.m("IP-openmail-src/sheets-look-8359") else None)
        self.one_scroll_texts = (('func stillUnder() {}\nstatic let retryCap = 3\n', 'proxy.scrollTo(ThreadCardFocus.cardsEnd, anchor: at)\n')
                                 if self.m("IP-openmail-src/one-scroll-per-card-change") else None)
        self.arrival_text = ('struct ThreadCardsSlot {\n .onAppear {\n _ = ThreadCardFrames.shared.takes(kinds, thread: thread.threadId, arrival: true)\n }\n .onChange(of: kinds)\n}\n'
                             if self.m("IP-openmail-src/arrival-never-scrolls") else None)
        self.capsule_texts = ({"ThreadPhoneScreen.swift": "ReplyPhoneCapsule()\n"} if self.m("IP-openmail-src/no-reply-capsule-mounted") else None)
        self.top_right_texts = (('struct ThreadTopLine {\n .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton)\n}\n', '')
                                if self.m("IP-openmail-src/top-right-as-drawn") else None)
        self.sheet_bind_texts = ({"ThreadPhoneScreen.swift": '.sheet(item: Binding(get: { state.sheet }, set: { state.sheet = $0 }))\n'}
                                 if self.m("IP-openmail-src/late-sheet-nil-dropped") else None)
        self.back_texts = ({"ThreadPhoneScreen.swift": 'Image(systemName: "chevron.left")\n'} if self.m("IP-openmail-src/back-links-are-the-frames") else None)
        self.title_view_text = ('struct ThreadSubject {\n TitleLabel(thread.subject)\n}\nstruct TitleLabel: UIViewRepresentable { let l = UILabel(); l.lineBreakStrategy = [] }\nstruct ThreadSenderLine {}\n'
                                if self.m("IP-openmail-src/title-keeps-the-system-break") else None)
        self.gap_texts = (('struct ThreadSubject {\n .padding(.top, top)\n}\nstruct ThreadSenderLine {}\n', '') if self.m("IP-openmail-src/gap-under-the-label-line") else None)
        self.open_mark_texts = (base_texts(OPEN_FAST_BASE, OPEN_MARK_FILES) if self.m("IP-openmail-src/mark-read-off-the-tap") else None)      # unit O2.1
        self.keys_hand_texts = (tuple(base_texts(OPEN_FAST_BASE, ("ThreadPhoneKeys.swift", "ThreadPhoneState.swift")).values())
                                if self.m("IP-openmail-src/thread-keys-handed") else None)                                                 # unit O2.2
        self.written_texts = (tuple(base_texts(OPEN_FAST_BASE, ("ThreadPhoneBodyModel.swift", "ThreadPhoneBody.swift")).values())
                              if self.m("IP-openmail-src/written-parts-kept") else None)                                                   # unit O2.3
        self.date_words_text = (reader_base_text(OPEN_FAST_BASE, "ReaderFacts.swift") if self.m("IP-openmail-src/date-words-kept") else None)   # unit O2.4
        self.thread_once_texts = (tuple(open(os.path.join(TP, f), encoding="utf-8").read().replace(KEPT_READ, "if false, let k = kept, k.id == id, !Self.keptStale {")
                                        for f in ("ThreadPhoneState.swift", "ThreadPhoneProbe.swift"))
                                  if self.m("IP-openmail-src/thread-made-once-per-change") else None)
        self.leaving_text = ('public func target(_ m: AppModel) -> String? { messageId ?? m.focusedMessageId }\npublic func close(_ m: AppModel) -> Bool {\n reset()\n    }\n'
                             if self.m("IP-openmail-src/leaving-page-holds-its-mail") else None)
        self.failure_text = ('struct ThreadFailureLine {\n .frame(width: PhoneMetrics.undoWidth)\n}\n' if self.m("IP-openmail-src/failure-capsule-sides") else None)
        self.title_id_texts = (('accessibilityIdentifier("iphone-thread.subject")',)
                               if self.m("IP-openmail-src/title-has-the-frames-id") else None)
        self.compact_texts = ({"ThreadPhoneScreen.swift": "if compact, let thread { ThreadCompactHead(thread: thread) }\nif !compact && thread.earlierCount > 0 {\n"}
                              if self.m("IP-openmail-src/whole-thread-beside-reply") else None)
        self.title_y_texts = (('', '') if self.m("IP-openmail-src/title-top-served") else None)
        self.duo_size_texts = (('ThreadSubject(thread: thread)\n', 'Text(thread.subject).font(ThreadMetrics.subject.font(\n', '', '')
                               if self.m("IP-openmail-src/duo-title-size-as-drawn") else None)
        self.title_texts = (('ThreadSubject(thread: thread)\n', '.padding(.top, WhooshSpacing.s6)\n', '')
                            if self.m("IP-openmail-src/title-inset-as-drawn") else None)
        self.files_text = ('struct ThreadFilesPage {\n .background(PhoneGround.grouped.ignoresSafeArea())\n ThreadSheetRow(symbol: "doc")\n}\nenum ThreadFilesDrawn {}\n'
                           if self.m("IP-openmail-src/files-page-as-drawn") else None)
        self.why_steps_texts = (('private func step(_ i: Int) { }\n', '') if self.m("IP-openmail-src/why-steps-as-drawn") else None)
        self.pitch_texts = (('struct ThreadSheetRow {\n .frame(minHeight: PhoneMetrics.roundButton)\n}\n', '') if self.m("IP-openmail-src/sheet-rows-47-apart") else None)
        self.keys_text = ('PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "checkmark", word: "Done")\n'
                          if self.m("IP-openmail-src/key-says-mark-done") else None)
        self.star_texts = ({"ThreadPhoneSpark.swift": "struct ThreadSparkOutline { path.addCurve(to: p(18, 10.5)) }\n",
                            "ThreadPhoneKeys.swift": 'symbol: "sparkle", word: "Write a draft"\n'}
                           if self.m("IP-openmail-src/star-from-the-frame") else None)
        self.more_text = ('ThreadSheetRow(symbol: "sparkle", word: ThreadPhoneWords.whyHere)\n' if self.m("IP-openmail-src/more-glyphs-as-drawn") else None)
        self.pictures_text = ('Text(ThreadPhoneWords.picturesNotLoaded(c.blockedPictures))\nThreadPaper(content: c, loadPictures: false)\n'
                              if self.m("IP-openmail-src/pictures-line-as-drawn") else None)
        self.label_sheet_text = ('struct ThreadLabelSheet {\n ThreadSheetRow(symbol: "tag")\n}\nstruct ThreadSnoozeSheet {}\n'
                                 if self.m("IP-openmail-src/label-sheet-as-drawn") else None)
        self.why_sheet_text = ('Text(ThreadPhoneWords.inLabel(why.place))\nThreadFilledButton(words: w, id: "iphone-thread.why.move", quiet: true) { }\n'
                               if self.m("IP-openmail-src/why-sheet-as-drawn") else None)
        self.sheet_text = ('.presentationBackground(PhoneGround.list)\nstruct ThreadSheetRow: View {\n Rectangle().fill(WhooshPalette.separator).padding(.leading, 22)\n}\n'
                           if self.m("IP-openmail-src/sheets-on-the-panel-ground") else None)
        self.ghost_sparkles = 'Image(systemName: "sparkles")\n' if self.m("IP-openmail-src/one-star-sign") else None
        self.head_text = ('struct ThreadSenderLine: View {\n AccountMark(name: n)\n .frame(width: ThreadMetrics.emblem, height: 34)\n Image(systemName: "chevron.down")\n}\n'
                          if self.m("IP-openmail-src/head-as-drawn") else None)
        self.why_text = ('Button(action: why) {\n Text(w).frame(minHeight: PhoneMetrics.roundButton)\n }\n .accessibilityIdentifier("iphone-thread.why")'
                         if self.m("IP-openmail-src/why-on-the-chip-line") else None)
        self.summary_card_text = 'Text("A quote for 12,000 brochures")\n' if self.m("IP-openmail-src/summary-from-the-macs-store") else None
        self.top_line_text = ("    private var frameDrawsTop: Bool { frame.columnEdge != nil && frame.columnPlace == .own }\n                if !frameDrawsTop { ThreadTopLine(state: state) }\n"
                              if self.m("IP-openmail-src/no-top-line-beside-the-column") else None)
        self.more_sheet_text = "struct ThreadMoreSheet: View {\n        .presentationDetents([.medium, .large])\n}\n" if self.m("IP-openmail-src/more-sheet-shows-its-lines") else None
        # The self-test only: the part's additions, as the lead's merge will add them (the driven run never reads _captures).
        with open(os.path.join(ROOT, "_captures", "threadphone", "catalogue-additions.json"), encoding="utf-8") as f:
            self.catalogue_extra = set(json.load(f))

    def frame_rows(self, ax):
        if ax == "iphone-frame.state":
            on = self.surface == "iphone-thread" and self.page == "" and self.cur is not None    # a broken copy can leave the surface with no mail
            done_word = KEY_WORD_DONE
            if on and self.cur in self.archived and not self.m("IP-openmail-notdone/done-mail-key-reads-mark-not-done"):
                done_word = "Mark not done"
            if on and self.cur not in self.archived and self.m("IP-openmail-notdone/key-reads-mark-done") and getattr(self, "searching", False):
                done_word = "Done"
            if on and self.cur not in self.archived and getattr(self, "unarchived", False) and self.m("IP-openmail-notdone/key-reads-mark-done-again"):
                done_word = "Mark not done"
            words = (["Mailboxes", "More"] if self.m("IP-openmail-1/bar-reads-done-and-more") else [done_word, "More"]) if on else ["Mailboxes", "Compose"]
            field = ("Search or type a command" if self.m("IP-openmail-1/bar-field-is-the-reply") else "Reply to %s…" % self.thread()["messages"][-1]["from"]) if on else "Search or type a command"
            if on and "draft" in self.kinds and not self.m("IP-openmail-6/field-reads-continue-draft"):
                field = "Continue draft…"
            accent = [DONE_KEY] if (on and not self.m("IP-openmail-1/done-key-in-the-accent")) else []
            sign = DRAFT_SIGN if (on and not self.m("IP-openmail-1/field-has-the-draft-sign")) else ""
            focus = getattr(self, "searching", False) and getattr(self, "keys_up", False) and not self.covered() and not self.m(
                FOCUS_CASES.get((getattr(self, "search_opens", 0), getattr(self, "focus_in_open", 0)), ""))
            search_keys = ["iphone-search.key.field", "iphone-search.key.way-out"]
            kb = 336.0 if focus else 0.0
            if getattr(self, "raised_field", False):
                # unit C5, the build of probe s102: with the keyboard up the field is drawn raised with Cancel inside it and the frame draws
                # no key slot (PhoneFootFind.swift); the broken copies of a search opened again stand with no key drawn and no field
                # holding the keyboard, or with the field named as the focus while the keyboard never rises
                reopened = getattr(self, "reopened", False)
                if focus or (reopened and self.m(REOPEN_MUTANTS["no-key-no-focus"])):
                    search_keys = []
                if focus and reopened and self.m(REOPEN_MUTANTS["focus-without-keyboard"]):
                    kb = 0.0
            # unit C6: the frame's field and microphone ids (PhoneFrameFeature.swift:103-104 `field`, `mic`) and its motion flags (:154
            # `cover_moving`, `cover_closing`), as the app serves them; the plain stand-in never moves
            return [{"ax": ax, "surface": self.surface, "words": words, "field_word": field, "accent_keys": accent, "field_sign": sign,
                     "field": "iphone-thread.key.field" if on else "", "mic": "iphone-thread.key.field.mic" if on else "",
                     "foot_key_ids": ["iphone-thread.key.way-out", "iphone-thread.key.field", "iphone-thread.key.field-key"] if on else [],
                     "cover_moving": False, "cover_closing": False,
                     "foot_keys_of": getattr(self, "foot_of", None) or ("iphone-thread" if on else self.surface),
                     "keys": (["iphone-mailboxes.key.way-out"] if self.surface == "iphone-mailboxes" and not getattr(self, "no_mailboxes_back", False) else
                              ["iphone-thread.key.way-out", "iphone-thread.key.field-key"] if on else
                              search_keys if self.surface == "iphone-search" and getattr(self, "searching", False) else [])
                             + (["iphone-reply.key.way-out", "iphone-reply.key.act"] if self.overlay == "iphone-reply" else []),
                     "arrangement": getattr(self, "arrangement", "stack"), "find_focus": focus, "find_flag": focus, "keyboard_h": kb,
                     "find_focus_of": "iphone-search" if focus else ""}]
        if ax == "iphone-frame.undo":
            return [{"ax": ax, "verb": v} for v in self.capsule]
        raise Unreadable("rows %s: not modelled" % ax)

    def covered(self):
        """One pane with a mail pushed over the search: the search's field is under it."""
        return (getattr(self, "arrangement", "stack") != "two-panes" and self.cur is not None and self.overlay == "iphone-thread"
                and getattr(self, "searching", False) and getattr(self, "mail_over_search", False))

    def way(self):
        layout, start = SAMPLES.get(self.sample, ("written", "app"))
        flip = {"app": "original", "original": "app"}
        return layout, (flip[start] if self.flipped else start)

    def openmail_click(self, ax):
        cur = self.cur
        if ax == "iphone-thread.sender":
            self.header = not self.header and not self.m("IP-openmail-1/sender-line-opens-the-header") and not (
                self.m("IP-openmail-reset/left-in-a-spoiling-state") and cur == OM2["id"])
            return {"ok": True}
        if ax == "iphone-thread.header.copy":
            self.clip_addr = "x@y" if self.m("IP-openmail-1/copy-the-address") else MSG[cur]["from"]
            return {"ok": True}
        if ax == "iphone-thread.more.forward":
            if not self.more:
                raise Unreadable("click %s: the panel is closed" % ax)
            self.more = False
            key = "fwd:" + cur
            if self.draft_work and self.draft_key != key:
                self.failure = "" if self.m("IP-openmail-5/refused-forward-says-so") else "Finish the open draft first"
                self.overlay = "iphone-composer"           # the composer shows the kept draft that blocks the forward
                if self.m("IP-openmail-5/refused-forward-shows-the-kept-draft"):
                    self.draft_key = key
                return {"ok": True}
            if not self.m("IP-openmail-5/forward-opens-the-composer-as-a-forward"):
                self.overlay, self.kind, self.draft_key = "iphone-composer", "forward", key
            return {"ok": True}
        if ax == "iphone-reply.key.way-out":
            if self.overlay != "iphone-reply":
                raise Unreadable("click %s: no reply screen" % ax)
            stays = self.m("IP-openmail-3/reply-way-out-back-to-the-mail") or (self.m("threadphone-controls/reply-left-for-the-inbox") and self.cur == R2["id"])
            self.overlay = "iphone-reply" if stays else "iphone-thread"
            self.reply_up = self.overlay == "iphone-reply"
            if self.reply_words.strip() and "draft" not in self.kinds:
                self.card_event(self.kinds + ["draft"], "draft-kept-card-in-view")
            return {"ok": True}
        if ax == "iphone-reply.body":
            if self.overlay != "iphone-reply":
                raise Unreadable("click %s: no reply screen" % ax)
            return {"ok": True}
        if ax == "iphone-reply.key.act":
            if self.overlay != "iphone-reply" or not self.reply_words.strip():
                raise Unreadable("click %s: nothing to send" % ax)
            if "quick-send" in self.armed and (self.m("IP-openmail-6/every-press-answered") or self.m("IP-openmail-6/send-served")):
                raise Unreadable("click %s: did nothing" % ax)     # the broken copies: Send refused, or not served yet at the press
            self.overlay, self.reply_up, self.reply_words = "iphone-thread", False, ""
            rest = [k for k in self.kinds if k != "draft"]
            if self.armed.pop("quick-send", None) is not None:      # a plain reply takes `quick-send` (QuickReplyModel.swift:154)
                self.fail_armed = bool(self.armed)
                self.card_event(rest + ["failed"], "not-sent-card-in-view")
            else:
                self.sending_reads = 0
                self.card_event(rest + ["waiting"], "sending-card-in-view")
            return {"ok": True}
        if ax == "iphone-thread.more.replyall":
            if not self.more:
                raise Unreadable("click %s: the panel is closed" % ax)
            self.more = False
            self.overlay = "iphone-composer" if self.m("IP-openmail-3/reply-all-opens-the-reply-screen") else "iphone-reply"
            self.reply_up = self.overlay == "iphone-reply"
            return {"ok": True}
        if ax in ("iphone-thread.more.junk", "iphone-thread.more.block", "iphone-thread.more.new"):
            if not self.more:
                raise Unreadable("click %s: the panel is closed" % ax)
            self.more = False
            item = ax.rsplit(".", 1)[1]
            if item == "junk":
                if not self.m("IP-openmail-3/junk-moves-the-mail"):
                    self.spam.add(cur)
                if not self.m("IP-openmail-3/junk-leaves-the-mail"):
                    self.archived.add(cur)
                    self.cur, self.surface, self.overlay = None, "iphone-inbox", None
            elif item == "block":
                self.block_open = not self.m("IP-openmail-3/block-asks-first-naming-the-address")
                if self.m("IP-openmail-3/nothing-blocked-before-the-confirm"):
                    self.blocked.add(MSG[cur]["from"])
            elif not self.m("IP-openmail-4/new-message-opens-the-composer"):
                self.overlay, self.kind, self.draft_key = "iphone-composer", "new", "new"
            return {"ok": True}
        if ax == "iphone-thread.block.cancel":
            if not self.block_open:
                raise Unreadable("click %s: no confirm" % ax)
            self.block_open = self.m("IP-openmail-3/cancel-closes-and-blocks-nothing")
            return {"ok": True}
        if ax == "iphone-thread.block.confirm":
            if not self.block_open:
                raise Unreadable("click %s: no confirm" % ax)
            self.block_open = False
            if not self.m("IP-openmail-3/block-blocks-the-sender"):
                self.blocked.add(MSG[cur]["from"])
            self.slid("IP-openmail-3/block-keeps-the-mail", OM5["id"])
            return {"ok": True}
        if ax in ("iphone-thread.more.label", "iphone-thread.more.why", "iphone-thread.more.full"):
            if not self.more:
                raise Unreadable("click %s: the panel is closed" % ax)
            self.more = False
            item = ax.rsplit(".", 1)[1]
            if item == "label":
                self.label_open = not self.m("IP-openmail-1/label-sheet-opens")
            elif item == "why":
                self.why_open = not self.m("IP-openmail-1/why-here-opens")
            elif not (self.m("IP-openmail-2/full-mail-shows-the-paper") and self.sample == "written") and not (
                    self.m("IP-openmail-2/its-words-in-the-app-colours") and self.sample == "designed"):
                self.flipped = not self.flipped
            return {"ok": True}
        if ax == DRAFT_SIGN:
            self.overlay, self.reply_up = "iphone-reply", True
            self.ai_phase = "idle" if self.m("IP-openmail-draft/draft-sign-opens-the-reply-drafting") else "asking"
            return {"ok": True}
        if ax == "iphone-thread.why.move":
            if not self.why_open:
                raise Unreadable("click %s: no Why here? sheet" % ax)
            if not self.m("IP-openmail-1/why-wrong-opens-the-label-sheet"):
                self.why_open, self.label_open = False, True
            return {"ok": True}
        if ax == "iphone-thread.label.row.0":
            if not self.label_open:
                raise Unreadable("click %s: no label sheet" % ax)
            if not self.m("IP-openmail-1/label-is-on-the-mail"):
                self.labels.setdefault(cur, set()).add(self.label_names()[0])
            if not self.query:
                self.slid("IP-openmail-keeps/label-keeps-the-mail")
            self.label_open, self.query = False, ""
            return {"ok": True}
        if ax == "iphone-thread.snooze.pick":
            if not self.snooze_open:
                raise Unreadable("click %s: no snooze sheet" % ax)
            self.picking = not self.m("IP-openmail-1/pick-a-date-shows-the-picker")
            return None if self.picking is None else {"ok": True}
        if ax == "iphone-thread.files":
            self.page = "" if self.m("IP-openmail-1/files-page-lists-the-file") else "files"
            return {"ok": True}
        if ax == "iphone-thread.files.row.0" and self.cur not in {mail for mail, _ in FILE_CASES}:
            if self.page != "files":
                raise Unreadable("click %s: no files page" % ax)
            if not self.m("IP-openmail-1/a-file-previewed"):
                self.page, self.previewed = "preview", OM1_FILES[0]
            return {"ok": True}
        if ax.startswith("iphone-thread.files.row.") and self.cur in {mail for mail, _ in FILE_CASES}:
            # unit A1: the page opens at once and asks the engine for a file not on this iPhone (the armed fault refuses the ask)
            if self.page != "files":
                raise Unreadable("click %s: no files page" % ax)
            i = int(ax.rsplit(".", 1)[1])
            name = [re.sub(r" \(.*\)$", "", a) for a in MSG[self.cur].get("attachments", [])][i]
            kind = name.rsplit(".", 1)[-1].lower()
            self.page, self.previewed, self.file_kind, self.file_id = "preview", name, kind, "%s-att-%d" % (self.cur, i)
            self.file_state = None if self.m("IP-openmail-files/%s-asked-at-the-tap" % kind) else "downloading"
            reason = self.armed.pop("download-attachment", None)
            if reason is not None and self.file_state:
                self.file_state = "downloading" if self.m("IP-openmail-files/refused-fetch-says-so") else "failed"
                self.file_reason = reason
                self.file_line = ("The download failed: %s. Tap Try again." % reason) if self.m("IP-openmail-files/refused-sentence-in-one-language") else FAILED_LINE
            if self.file_state == "failed" and self.asks_again:
                # the page appears and asks again (ThreadPhoneFiles.swift `.task(id:)`): a shelf whose ask returns only while downloading
                # asks the engine with the fault already used: the page waits again and Try again finds no failure (the device's line 415)
                self.file_state = "downloading"
            return {"ok": True}
        if ax == "iphone-thread.preview.retry":
            if self.page != "preview" or self.file_state != "failed":
                raise Unreadable("click %s: no failed preview" % ax)
            if not self.m("IP-openmail-files/try-again-asks-again"):
                self.file_state, self.file_line, self.retried = "downloading", "", True
            return {"ok": True}
        if ax == "iphone-thread.preview.done":
            if self.page != "preview":
                raise Unreadable("click %s: no preview" % ax)
            self.page = "preview" if self.m("IP-openmail-1/preview-done-back-to-the-mail") else ""
            self.file_state = None if self.page == "" else self.file_state
            if self.m("IP-openmail-1/word-is-the-mail-before-done"):
                self.surface = "iphone-inbox"
            return {"ok": True}
        if ax.startswith("iphone-thread.body.sample."):
            self.sample, self.flipped, self.fold, self.zoomed = ax.rsplit(".", 1)[1], False, False, False
            return {"ok": True}
        if ax == "iphone-thread.body.dots":
            self.fold = not self.m("IP-openmail-2/pill-opens-the-rest")
            return {"ok": True}
        if ax == "iphone-thread.body.paper":
            self.zoomed = not self.m("IP-openmail-2/wide-after-a-pinch-scrolls-both-ways")
            return {"ok": True}
        return None

    def armed_soon(self):
        """The third reply of IP-openmail-6 (the one whose send is refused): its Send is served late in the broken copy send-served."""
        return {"quick-send"} if getattr(self, "kinds", None) and "sent" in self.kinds and self.overlay == "iphone-reply" else set()

    def slid(self, label, on=None):
        """The mutant reads the open mail by its place in the list: after an act on msg-05 (or `on`) the place holds the next row."""
        if self.m(label) and self.cur == (on or OM3["id"]):
            rows = self.listed()
            self.cur = rows[(rows.index(self.cur) + 1) % len(rows)] if self.cur in rows else None

    def card_event(self, kinds, case):
        """A card appears or changes: the real screen scrolls it into view; the mutant leaves it under the foot bar."""
        self.kinds = kinds
        self.hidden = self.m("IP-openmail-6/%s" % case)
        if not self.hidden:
            self.scrolls += 1
            if case == "sending-card-in-view" and self.m("IP-openmail-6/one-scroll-for-the-send"):
                self.scrolls += 3      # the broken copy: the reveal asked again after each motion

    def cards_row(self):
        if self.kinds and self.kinds[-1] == "waiting":
            self.sending_reads += 1
            if self.sending_reads >= 8:      # the undo window ends after the send-cut case (two reads), the sending case, the capsule case, its scroll count, the keyboard case, the mark
                self.card_event(self.kinds[:-1] + ["sent"], "sent-card-in-view")
        top = 800.0 if self.hidden else 500.0
        wide = "failed" in self.kinds and self.m("IP-openmail-6/page-keeps-its-width")
        keys_up = self.m("IP-openmail-6/keys-let-go-after-send") and "waiting" in self.kinds
        return {"kinds": list(self.kinds), "cards_top": top, "cards_bottom": top + 100.0, "view_top": 100.0, "view_bottom": 874.0,
                "bar_top": 396.0 if keys_up else 760.0, "scrolls": self.scrolls, "content_w": 452.0 if wide else 402.0, "view_w": 402.0,
                "reveal_in_cut": bool(self.kinds) and self.kinds[-1] == "waiting",
                "reveal_animated": self.m("IP-openmail-6/send-scroll-cut") or not (self.kinds and self.kinds[-1] == "waiting")}

    def label_names(self):
        names = ["Invoices", LABEL, "Tenders"]
        q = self.query.lower()
        out = [n for n in names if q in n.lower()] if q else names
        return names if self.m("IP-openmail-1/label-field-narrows") else out

    def openmail_row(self, ax):
        cur = self.cur
        if ax == "iphone-thread.cards":
            return self.cards_row()
        if ax == "iphone-thread.header":
            return {"open": self.header or self.m("IP-openmail-1/header-folded-at-open"), "clipboard": self.clip_addr}
        if ax == "iphone-thread.label":
            names = self.label_names()
            create = self.query if (self.query and not any(n.lower() == self.query.lower() for n in names)
                                    and not self.m("IP-openmail-1/label-create-offers-the-typed-name")) else None
            drawn = self.label_open and not self.m("IP-openmail-1/label-sheet-drawn")
            return {"open": self.label_open, "names": names, "query": self.query, "create": create, "title_x": 22.0 if drawn else -1.0}
        if ax == "iphone-thread.why":
            steps = [] if self.m("IP-openmail-1/why-here-names-a-step") else ["The entry filter picked it", "AI: yes"]
            drawn = ["This mail is in Primary."] + steps
            if self.m("IP-openmail-1/why-here-draws-no-device-the-read-lacks"):
                drawn.append("decided on your Mac")
            if (cur or "").startswith("flow-"):
                by_view = getattr(self, "tab", "primary") == NEEDS_REPLY and not self.m("IP-openmail-why3/three-steps-and-open-the-label")
                steps = ["The entry filter picked it", "AI: yes", "The exit filter kept it"] if by_view else []
                drawn = (["This mail is in Needs Reply."] + steps) if by_view else []
                return {"open": self.why_open, "steps": steps, "device": "", "read_has_device": False, "drawn": drawn, "open_label": by_view,
                        "place": "Needs Reply" if by_view else "", "title_x": 22.0, "labels_title_x": 22.0}
            return {"open": self.why_open, "steps": steps, "device": "", "read_has_device": False, "drawn": drawn, "open_label": bool(self.labels.get(cur)),
                    "title_x": 49.0 if self.m("IP-openmail-1/why-title-where-labels-title-is") else 22.0, "labels_title_x": 22.0}
        if ax == "iphone-thread.block":
            title = "Block ?" if self.m("IP-openmail-3/block-asks-first-naming-the-address") else "Block %s?" % MSG[cur]["from"]
            return {"open": self.block_open, "title": title}
        if ax == "iphone-thread.snooze":
            ids = SNOOZE_IDS[:-1] if self.m("IP-openmail-1/snooze-sheet-lists-its-times") else SNOOZE_IDS
            values = ["17:30", "8:00 AM" if self.m("IP-openmail-1/snooze-times-24-hour") else "08:00", "Sat 09:00", "Mon 08:00", ""]
            return {"open": self.snooze_open, "ids": ids, "words": [SNOOZE_WORDS[i] for i in ids], "picking": self.picking,
                    "values": values, "later_offered": True}
        if ax == "iphone-thread.files":
            names = OM1_FILES if cur == OM1["id"] else []
            drawn = [] if (self.page != "files" or self.m("IP-openmail-1/files-page-draws-the-file")) else names
            return {"page": self.page, "names": names, "previewed": self.previewed, "drawn": drawn}
        if ax == "iphone-thread.paper":
            wide = self.sample == "wide"
            cut = wide and self.m("IP-openmail-2/wide-nothing-cut-at-the-right")
            fit = 1.0 if (not wide or cut or self.m("IP-openmail-2/wide-shrunk-to-fit")) else 0.52
            loaded = wide and not self.m("IP-openmail-2/wide-paper-measured")
            natural, box = 716.0, 402.0
            content = (natural * fit if fit < 1 else (natural if cut else box)) if loaded else 0.0
            return {"loaded": loaded, "cut_at_right": cut, "fit": fit, "shown": fit, "content_w": content, "box_w": box if loaded else 0.0,
                    "scrolls_both_ways": self.zoomed}
        raise Unreadable("rows %s: not modelled" % ax)

    def body_way(self):
        layout, colours = self.way()
        if self.m("IP-openmail-2/written-in-the-app-colours") and self.sample == "written" and not self.flipped:
            colours = "original"
        if self.m("IP-openmail-2/designed-keeps-its-paper") and self.sample == "designed" and not self.flipped:
            colours = "app"
        drawn = "written" if colours == "app" else "paper"
        size = 5.0 if self.m("IP-openmail-2/body-at-the-reading-size") else 16.0
        quote = self.sample == "written"
        shown = 2 if (quote and (self.fold or self.m("IP-openmail-2/quote-folded-behind-one-pill"))) else 0
        return {"layout": layout, "colours": colours, "drawn": drawn, "font_pt": size if drawn == "written" else None, "dots": quote, "folded_shown": shown}

class ModelCtl(OpenMailModel):
    instant = True

    def __init__(self, mut=(), skip=None):
        self.mut, self.skip = set(mut), skip
        self.surface, self.overlay, self.cur = "iphone-inbox", None, None
        self.order = [r["id"] for r in ROWS]
        self.read = {r["id"] for r in ROWS if not r["unread"]}
        self.archived, self.snoozed, self.pinned, self.expanded = set(), set(), set(), set()
        self.copied, self.clip, self.more, self.note_open = False, None, False, False
        self.note, self.draft, self.offline, self.was_offline, self.blank = "", "", False, False, False
        self.openmail_init()
        if self.m("J7.2/mail-unread-before-open"):
            self.read.add(R1["id"])

    def m(self, label):
        return label in self.mut

    def acted(self, kind, arg):
        return self.skip is not None and self.skip(kind, arg, self)

    # what the inbox lists: neither archived nor snoozed mail
    def listed(self):
        if getattr(self, "tab", "primary") == NEEDS_REPLY:
            return [r["id"] for r in FLOW_EXAMPLE if r.get("step") == "kept"]
        keep = self.m("threadphone-controls/archived-mail-leaves-the-list")
        return [i for i in self.order if (i not in self.archived or (keep and i == ARRIVAL["id"])) and i not in self.snoozed]

    # the open conversation, from the fixture: msg-01 has the fixture thread, the code mail one message, the others one message
    def thread(self):
        if self.cur == R1["id"]:
            msgs = [{"id": x["id"], "from": x["from"], "folded": x["folded"], "attachments": x.get("attachments", [])} for x in THREAD["messages"]]
            return {"id": THREAD["id"], "subject": THREAD["subject"], "participants": list(THREAD["participants"]), "account": THREAD["account"], "messages": msgs, "code": None}
        if self.cur == ARRIVAL["id"]:
            return {"id": ARRIVAL["thread"], "subject": ARRIVAL["subject"], "participants": ["%s <%s>" % (ARRIVAL["sender"], CODE_MAIL["from"])],
                    "account": ARRIVAL["account"], "messages": [{"id": self.cur, "from": ARRIVAL["sender"], "folded": False, "attachments": []}], "code": ARRIVAL["code"]}
        if self.cur.startswith("flow-"):
            f = next(r for r in FLOW_EXAMPLE if r["id"] == self.cur)
            return {"id": "thr-" + self.cur, "subject": f["subject"], "participants": [f["sender"]], "account": f["account"],
                    "messages": [{"id": self.cur, "from": f["sender"], "folded": False, "attachments": []}], "code": None}
        r = MSG[self.cur]
        return {"id": "thr-" + self.cur, "subject": r["subject"], "participants": [r["sender"]], "account": r["account"],
                "messages": [{"id": self.cur, "from": r["sender"], "folded": False, "attachments": []}], "code": None}

    def open_it(self, message_id):
        self.cur, self.overlay = message_id, ("iphone-composer" if getattr(self, "composer_stuck", False) else "iphone-thread")
        self.surface = "iphone-search" if self.m("J7.2/arrives-by-control") or (self.m("IP-openmail-1/on-the-open-mail") and message_id == OM1["id"]) else "iphone-thread"
        self.capsule = []
        if self.m("threadphone-pill/opens-from-the-list") and message_id == ARRIVAL["id"]:
            self.cur = R1["id"]
        if not self.m("J7.2/opening-marks-read"):
            self.read.add(self.cur)
        if self.m("J7.2/opening-keeps-it-in-the-inbox") and self.cur == R1["id"]:
            self.archived.add(self.cur)

    def leave(self, verb):
        i = self.cur
        if verb == "snooze" and not self.m("threadphone-controls/snooze-snoozes-the-mail"):
            self.snoozed.add(i)
        if verb == "archive" and not self.m("threadphone-controls/archive-archives-the-mail"):
            self.archived.add(i)
        if verb == "archive" and not self.m("IP-openmail-1/done-shows-the-capsule"):
            self.capsule = [CAPSULE_DONE]
        # the leaving page keeps the mail it showed (the broken copy: it follows the focus to the next row during the pop)
        self.shown = [i] if not self.m("IP-openmail-1/leaving-page-keeps-the-filed-mail") else [i, "msg-next"]
        stay = self.m("threadphone-controls/%s-leaves-the-thread" % verb) or (verb == "archive" and self.m("IP-openmail-1/done-returns-to-the-inbox"))
        if not stay:
            self.cur = None
        self.surface = "iphone-thread" if stay else "iphone-inbox"
        self.overlay = "iphone-thread" if stay else None
        self.more = False

    def send(self, verb, *args):
        if verb == "type":
            if self.note_open and not self.m("J8.4/typed-text-is-in-the-note"):
                self.draft += args[0]
            elif self.label_open:
                self.query += args[0]
            elif self.overlay == "iphone-composer" and self.composer_focus:
                self.draft_work = True
            elif self.overlay == "iphone-reply":
                self.reply_words += args[0]
            elif getattr(self, "searching", False):
                self.search_text = getattr(self, "search_text", "") + args[0]
            return {"ok": True}
        if verb == "fixture" and args[0] == "reset":
            self.armed = {}                         # the reset forgets every armed fault (FixtureEvents.swift)
            if not self.m("IP-openmail-reset/reset-leaves-nothing"):
                self.header = self.note_open = self.more = False
                self.draft = ""
            self.cur, self.overlay, self.surface = None, None, "iphone-inbox"
            self.after_reset = True
            return {"ok": True}
        if verb == "fixture" and args[0] == "fail-next":
            self.armed[args[1]] = " ".join(args[2:])
            if self.m("IP-openmail-6/nothing-left-armed"):
                self.armed["send"] = "a stray word no send takes"
            self.fail_armed = True
            return {"ok": True}
        if verb == "core" and args[:2] == ("run", "search"):
            if not " ".join(args[2:]).strip():
                # the test engine refuses a search with no words (FixtureSearch.swift:193) and the socket sends its words back (the device
                # run of d37094624: "core ('run', 'search'): type something to search for")
                raise Unreadable("%s %r: type something to search for" % (verb, tuple(args)))
            return {"sent": " ".join(args[2:])}
        if verb == "fixture" and args[0] == "digest":
            return {"view": "surface=%s;faults=%d" % (self.surface, len(self.armed))}
        if verb == "fixture" and args[0] == "deliver":
            self.order.insert(0, ARRIVAL["id"])
            return {"ok": True}
        if verb == "fixture" and args[0] == "offline":
            self.offline = args[1] == "on"
            self.was_offline = self.was_offline or self.offline
            return {"ok": True}
        raise Unreadable("send %s: not modelled" % verb)

    def set_appearance(self, theme):
        self.theme = {"light": "dark", "dark": "light"}[theme] if self.m("IP-openmail-back-%s/theme-applied" % theme) else theme
        return {"ok": True}

    def key(self, chord):
        if chord == "Escape" and self.cur is not None:
            self.more = self.label_open = self.why_open = self.snooze_open = self.picking = False
            self.query = ""
            return {"ok": True}
        raise Unreadable("key %s: not modelled" % chord)

    def type(self, text):
        return self.send("type", text)

    def click(self, ax):
        if self.acted("click", ax):
            return {"ok": True}
        if ax == SETTLE_DOOR:
            return {"ok": True}                          # the no-op door (DuoPanesFeature.swift:17-18): it acts on nothing
        if ax == "iphone-composer.cancel":
            if self.overlay != "iphone-composer":
                raise Unreadable("click %s: no composer" % ax)
            if self.m("IP-openmail-6/the-mail-is-on-top") and self.draft_work:
                self.composer_stuck = True
                return {"ok": True}
            self.overlay, self.composer_focus = ("iphone-thread" if self.cur else None), False
            return {"ok": True}
        if ax == "iphone-composer.body":
            if self.overlay != "iphone-composer":
                raise Unreadable("click %s: no composer" % ax)
            self.composer_focus = True
            return {"ok": True}
        if ax.startswith("iphone-inbox.tabs."):
            self.tab = ("primary", "all", NEEDS_REPLY, "updates")[int(ax.rsplit(".", 1)[1])]
            return {"ok": True}
        if ax == "iphone-search.open":
            # the field keeps the words typed before (the device run of 23 Nov: "quote", "quote", "logo" glued in one term)
            self.searching, self.mail_over_search, self.backs_in_search, self.after_back = True, False, 0, False
            if self.cur is None:
                self.surface = "iphone-search"             # the search is the screen on top (the device's lines: surface=iphone-search)
            self.search_text = getattr(self, "search_text", "")
            self.search_opens = getattr(self, "search_opens", 0) + 1
            self.focus_in_open = 0
            if self.m(FIELD_CLEAR_MUTANTS.get(self.search_opens, "")) and not self.search_text:
                self.search_text = "logo"                 # the broken copy: the open finds a word an earlier search left, and the clear keeps it
            # unit C5 (probe s102): on the raised-field build the search opened again after its way out stands with its field holding the
            # keyboard (the broken copy no-key-no-focus: the keyboard stays down)
            self.reopened = getattr(self, "raised_field", False) and getattr(self, "closed_by_way_out", False)
            self.closed_by_way_out = False
            if self.reopened and not self.m(REOPEN_MUTANTS["no-key-no-focus"]):
                self.keys_up = True
            return {"ok": True}
        if ax == "iphone-search.key.field" and getattr(self, "raised_field", False):
            self.reopened = False                         # the field's tap: the search stands as on its first open
        if ax == "iphone-search.key.way-out" and getattr(self, "raised_field", False) and getattr(self, "searching", False):
            self.closed_by_way_out = True
        if getattr(self, "frame_keys", False) and ax in ("iphone-search.close", "iphone-search.field", "iphone-search.field.clear"):
            raise Unreadable("click %s: nothing to click at %s" % (ax, ax))     # the build the probe read: the screen's own doors are not served
        if ax == "iphone-search.key.way-out" and getattr(self, "frame_keys", False) and getattr(self, "searching", False):
            self.searching = False
            self.search_text = ""                                      # close() empties the field (SearchPhoneModel.swift:132)
            if self.cur is None:
                self.surface = "iphone-inbox"
            return {"ok": True}
        if ax == "iphone-search.key.field" and getattr(self, "frame_keys", False):
            ax = "iphone-search.field"
        if ax == "iphone-search.field" and self.covered():
            raise Unreadable("click %s: nothing to click at %s" % (ax, ax))     # 0c5503a74 log line 37: the field under the pushed mail
        if ax == "iphone-search.key.way-out" and not getattr(self, "frame_keys", False) and getattr(self, "searching", False) and self.cur is None:
            if getattr(self, "keys_up", False):          # Cancel (SearchPhoneKeys.swift:33)
                self.searching, self.surface = False, "iphone-inbox"
            else:                                        # Mailboxes (SearchPhoneKeys.swift:35): the search ends under it (09eb2d10f: active False)
                self.searching, self.surface = False, "iphone-mailboxes"
            return {"ok": True}
        if ax == "iphone-mailboxes.key.way-out":
            if self.surface != "iphone-mailboxes" or getattr(self, "no_mailboxes_back", False):
                raise Unreadable("click %s: nothing to click" % ax)
            self.surface = "iphone-inbox"                # Back: showInbox (MailboxesPhoneKeys.swift:29)
            return {"ok": True}
        if ax == "iphone-search.close" and self.surface == "iphone-inbox" and self.cur is None:
            self.surface = "iphone-mailboxes"           # the broken copy's place: the way-out slot pressed on the inbox opens Mailboxes
            return {"ok": True}
        if ax == "iphone-search.close":
            if not getattr(self, "keys_up", False):
                raise Unreadable("click %s: nothing to click" % ax)      # Cancel is served only with the keyboard up (SearchPhoneFeature.swift:57)
            self.searching = False
            if self.cur is None:
                self.surface = "iphone-inbox"
            return {"ok": True}
        if ax == "iphone-search.field.clear":
            if not getattr(self, "search_text", ""):
                raise Unreadable("click %s: nothing to click" % ax)      # the search serves the clear control only while the field holds words
            other = getattr(self, "search_opens", 0) == 2 and OTHER_WORD not in getattr(self, "search_text", "") and getattr(self, "preview_clears", 0) >= 1
            self.preview_clears = getattr(self, "preview_clears", 0) + (1 if getattr(self, "search_opens", 0) == 2 else 0)
            if other and self.m("IP-openmail-preview/field-empty-before-the-other-word"):
                return {"ok": True}
            if getattr(self, "after_back", False) and self.cur is None and self.m(
                    "IP-openmail-return/field-empty-on-one-pane-%s" % ("held" if getattr(self, "search_opens", 0) == 5 else "moved")):
                return {"ok": True}                       # the broken copy: the one-pane path leaves the earlier word in the field
            if not self.m(FIELD_CLEAR_MUTANTS.get(getattr(self, "search_opens", 0), "")):
                self.search_text = ""
            return {"ok": True}
        if ax == "iphone-search.field.submit" and NO_RESULT in getattr(self, "search_text", "") and self.cur is not None:
            # the passage withdrawn: back to the place before the move unless the person scrolled (the broken copies: the other way)
            if getattr(self, "held", False):
                if self.m("IP-openmail-return/finger-scroll-stays"):
                    self.page_scroll = 0.0
            elif not self.m("IP-openmail-return/move-undone-when-withdrawn"):
                self.page_scroll = 0.0
            return {"ok": True}
        if ax == "iphone-search.field.submit" and self.m(SEARCH_STEP.get(getattr(self, "search_opens", 0), "") + "/every-press-answered"):
            raise Unreadable("click %s: did nothing" % ax)
        if ax == "iphone-search.field":
            self.keys_up = True
            self.focus_in_open = getattr(self, "focus_in_open", 0) + 1
            return {"ok": True}
        if ax == "iphone-search.field.submit":
            self.keys_up = False
            return {"ok": True}
        if ax == "iphone-thread.test.scroll.200":
            if self.m("IP-openmail-found/shown-page-takes-the-scroll"):
                return {"ok": True}                      # the broken copy: the page on the screen does not count as shown, the ask waits
            self.page_scroll, self.held = 200.0, True
            return {"ok": True}
        if ax == "iphone-search.results.0":
            target = MSG["msg-02"]["id"] if OTHER_WORD in getattr(self, "search_text", "") else (BACK_MAIL["id"] if BACK_WORD in getattr(self, "search_text", "") else R1["id"])
            up = self.cur is not None and self.overlay == "iphone-thread"
            if up and self.cur == target:                # the same mail: the page stays (the broken copy starts it again at its top)
                if self.m("IP-openmail-preview/same-mail-keeps-the-scroll"):
                    self.page_scroll = 0.0
            elif up and getattr(self, "arrangement", "stack") != "two-panes" and getattr(self, "mail_over_search", False):
                # one pane, the device run of 23 Nov: a result for another mail tapped while the mail covers the search leaves the search
                # shown (surface iphone-search, no overlay) and no mail page up
                self.surface, self.overlay, self.cur, self.found, self.mail_over_search = "iphone-search", None, None, False, False
                return {"ok": True}
            elif up:                                     # another mail: its top (the broken copy keeps the old place)
                if not self.m("IP-openmail-preview/another-mail-shows-its-top"):
                    self.page_scroll = 0.0
            else:
                self.page_scroll = 260.0 if target == R1["id"] else 0.0     # a fresh open from a search moves to the found word
                if self.m("IP-openmail-found/shown-page-takes-the-scroll"):
                    self.page_scroll = 0.0       # the broken copy: a page not counted as shown takes neither the found word's move nor the door's ask
                if target != R1["id"] and self.m("IP-openmail-preview/another-mail-shows-its-top"):
                    self.page_scroll = 200.0                                # the broken copy: the new page takes the last page's place
                self.held = False
            self.open_it(target)
            self.mail_over_search = True                 # the mail page is pushed over the search
            # round 3, ruling C6.9: the broken copies of an open whose facts disagree. Form (a), s112: the screen word and the open mail
            # are the mail's while the foot's keys (and the picture) stay the search's; form (b), s113 and run 1 of 3ef216066: the done
            # mail opened again, the screen word the search's while the stack and the foot's keys are the mail's
            step = OPEN_STEP.get(getattr(self, "search_opens", 0), "")
            if step and self.m(step + "/the-mail-is-on-screen"):
                if step == "IP-openmail-notdone":
                    if target in self.archived:
                        self.surface, self.overlay, self.foot_of = "iphone-search", None, "iphone-thread"
                elif not getattr(self, "disagreed", False):
                    self.foot_of, self.disagreed = "iphone-search", True
            # the design thread's result is found by its subject and its file's name; the typed word also stands in its text
            self.found = not (self.m("IP-openmail-found/search-open-marks-the-words") or self.m("IP-openmail-found/marks-the-text-whatever-the-place")
                              or (target != R1["id"] and self.m("IP-openmail-preview/another-mail-marks-its-word"))
                              or ('"' in getattr(self, "search_text", "") and self.m("IP-openmail-phrase/phrase-marked")))
            return {"ok": True}
        if ax.startswith("iphone-inbox.list.row."):
            self.listed_after_found = getattr(self, "found", False) or getattr(self, "listed_after_found", False)
            self.found = getattr(self, "found", False) and self.m("IP-openmail-found/list-open-marks-nothing")
            self.failure = ""
            self._row_under_reply = self.reply_up
            ids = self.listed()
            self.open_it(ids[int(ax.rsplit(".", 1)[1])])
            self.opens = getattr(self, "opens", 0) + 1 if self.cur == R1["id"] else getattr(self, "opens", 0)
            if self.m("IP-openmail-3/word-is-the-mail-before-more") and self.cur == OM5["id"]:
                self.surface = "iphone-inbox"
            return {"ok": True}
        if self.cur is None:
            raise Unreadable("click %s: no thread is open" % ax)
        t = self.thread()
        if ax == "iphone-thread.back" and self.overlay == "iphone-reply":
            self.surface = "iphone-reply"            # the reply screen is on top: the mail's Back is not the screen's
            return {"ok": True}
        if (ax == "iphone-thread.back" and self.m("IP-openmail-files/files-step-leaves-the-inbox") and (self.cur, self.file_kind) == FILE_CASES[-1]
                and not getattr(self, "files_back_dropped", False)):
            self.files_back_dropped = True             # the broken copy: the files step's last Back does nothing, its mail stays up
            return {"ok": True}
        if ax == "iphone-thread.back":
            self.foot_of = None
            self.surface, self.overlay, self.cur = ("iphone-thread" if self.m("J7.3/arrives-by-control") else
                                                    "iphone-search" if getattr(self, "searching", False) else "iphone-inbox"), None, None
            if getattr(self, "searching", False) and self.m("IP-openmail-found/back-lands-on-the-results") and getattr(self, "search_opens", 0) == 1:
                self.surface = "iphone-inbox"              # the broken copy: Back passes the results
            if not getattr(self, "searching", False) and self.m("IP-openmail-found/back-lands-on-the-list") and getattr(self, "search_opens", 0) == 1:
                self.surface = "iphone-mailboxes"          # the broken copy: Back passes the list
            if getattr(self, "searching", False):
                # ASSUMED, not measured: the search shown again after Back serves its way out (Cancel). The device probe reads what it serves.
                left = SEARCH_LEFT.get((getattr(self, "search_opens", 0), getattr(self, "backs_in_search", 0)), "")
                # 09eb2d10f: the search shown again after Back has the keyboard down (keyboard False, cancel ''): its slot is Mailboxes. The
                # broken copy: the Mailboxes screen serves no Back, so the person cannot get back to the inbox
                self.keys_up = False
                self.no_mailboxes_back = self.m(left)
                if left and self.m(left + "-on-its-screen"):
                    self.surface = "iphone-inbox"           # the broken copy: Back pops past the search to the inbox, the search still active
                self.backs_in_search = getattr(self, "backs_in_search", 0) + 1
                self.after_back = True
            if self.reply_up and getattr(self, "_row_under_reply", False):
                self.surface, self.reply_up = "iphone-thread", False     # Back pops to the stack the reply screen left, not to the inbox
            self._row_under_reply = False
            self.backs += 1
            late = "IP-openmail-back-%s/back-keeps-the-inbox-word" % self.theme
            if self.m(late) and self.backs % 3 == 0:      # the measured race: a late appear rewrote the word once in 3 runs
                self.surface = "iphone-thread"
            self.header, self.page, self.sample, self.flipped, self.fold, self.zoomed = False, "", None, False, False, False
            if self.m("J7.3/mail-still-listed-after-back"):
                self.archived.add(R1["id"])
            return {"ok": True}
        if ax == "iphone-thread.code-pill":
            if not t["code"]:
                raise Unreadable("click %s: did nothing" % ax)
            self.copied = not self.m("threadphone-pill/copied-label")
            self.clip = "000000" if self.m("threadphone-pill/clipboard-is-the-code") else t["code"]
            if not self.m("threadphone-pill/code-mail-marked-read"):
                self.read.add(self.cur)
            if self.m("threadphone-pill/copying-never-archives"):
                self.archived.add(self.cur)
            if self.m("threadphone-pill/copied-mail-stays-in-the-inbox"):
                self.order.remove(self.cur)
            return {"ok": True}
        if ax == "iphone-thread.key.field-key":
            self.more = not self.m("J8.4/more-opens-the-panel") and not (self.m("IP-openmail-reset/a-key-answers-after-the-reset") and getattr(self, "after_reset", False))
            return {"ok": True}
        if ax.startswith("iphone-thread.snooze.") and ax != "iphone-thread.snooze.pick":
            if not self.snooze_open:
                raise Unreadable("click %s: the snooze sheet is closed" % ax)
            self.snooze_open = False
            self.leave("snooze")
            return {"ok": True}
        r = self.openmail_click(ax)
        if r is not None:
            return r
        if ax.startswith("iphone-thread.more."):
            if not self.more:
                raise Unreadable("click %s: the panel is closed" % ax)
            self.more = self.m("threadphone-pill/more-panel-closes-on-pick")
            item = ax.rsplit(".", 1)[1]
            if item == "note":
                self.note_open = not self.m("J8.4/note-opens-from-more")
                self.draft = self.note if not self.m("J8.4/note-read-back") else ""
            elif item == "unread":
                if not (self.m("threadphone-controls/mark-unread-from-more") or self.m("threadphone-pill/unread-before-the-tap")):
                    self.read.discard(self.cur)
                self.slid("IP-openmail-keeps/mark-unread-keeps-the-mail")
            elif item == "pin":
                if not self.m("threadphone-controls/pin-from-more"):
                    self.pinned.add(self.cur)
                self.slid("IP-openmail-keeps/pin-keeps-the-mail")
            elif item == "snooze":
                self.snooze_open = True
            return {"ok": True}
        if ax == "iphone-thread.note.save":
            if not self.note_open:
                raise Unreadable("click %s: no sheet" % ax)
            if not self.m("J8.4/note-saved-text"):
                self.note = self.draft
            self.note_open = self.m("J8.4/note-sheet-closes-on-save")
            return {"ok": True}
        if ax == "iphone-thread.note.close":
            if not self.note_open:
                raise Unreadable("click %s: no sheet" % ax)
            self.note_open = self.m("J8.4/note-close-closes-the-sheet")
            return {"ok": True}
        if ax == "iphone-thread.reload":
            self.blank = self.m("threadphone-controls/reload-keeps-the-body")
            return {"ok": True}
        if ax == "iphone-thread.key.way-out" and self.cur in self.archived and getattr(self, "searching", False):
            # R9: the done mail's key is Mark not done: the core's unarchive, the person stays (the broken copies: refused, or a dead key)
            if self.m("IP-openmail-notdone/every-press-answered"):
                raise Unreadable("click %s: did nothing" % ax)
            if not self.m("IP-openmail-notdone/mark-not-done-brings-it-back"):
                self.archived.discard(self.cur)
                self.unarchived = True
                if self.cur == BACK_MAIL["id"] and self.m("IP-openmail-notdone-back/back-in-the-inbox") and self.cur in self.order:
                    self.order.remove(self.cur)          # the broken copy: unarchived, yet in no list (the inbox does not take it back)
            return {"ok": True}
        if ax == "iphone-thread.key.way-out":
            if getattr(self, "searching", False) and (self.m("IP-openmail-notdone/done-files-the-mail")
                                                       or (self.cur == BACK_MAIL["id"] and self.m("IP-openmail-notdone-back/done-from-the-search"))):
                return {"ok": True}
            if (getattr(self, "searching", False) and self.cur in self.snoozed and getattr(self, "unarchived", False)
                    and self.m("IP-openmail-notdone/mark-done-files-a-snoozed-mail")):
                self.failure = "Mark done was refused"     # the broken copy: c6d7571cd's leave(), a mail no inbox row holds
                return {"ok": True}
            searching = getattr(self, "searching", False)
            self.leave("archive")
            if searching and self.cur is None:
                self.surface = "iphone-search"            # Done on a mail opened from the search: back to the results
            return {"ok": True}
        if ax == "iphone-thread.key.field":
            self.overlay = "iphone-composer" if self.m("threadphone-controls/reply-opens-the-reply-screen") else "iphone-reply"
            if self.cur == OM6["id"]:
                self.om6_replies = getattr(self, "om6_replies", 0) + 1     # IP-openmail-6 opens the reply three times: 1, 2, 3
            if "draft" in self.kinds:
                self.reply_words = REPLY_WORDS      # the reply continues the kept draft (its card goes while the reply holds it)
            return {"ok": True}
        if ax.startswith("iphone-thread.messages."):
            i = int(ax.rsplit(".", 1)[1])
            if i >= len(t["messages"]) - 1:
                raise Unreadable("click %s: not an earlier message" % ax)
            if not self.m("threadphone-controls/unfold-earlier-message"):
                self.expanded.add(i)
            return {"ok": True}
        raise Unreadable("click %s: nothing to click" % ax)

    def _body(self):
        if self.offline:
            if self.m("threadphone-offline/offline-body-says-so"):
                return {"state": "shown", "text": "the old body"}
            return {"state": "not-downloaded", "text": "" if self.m("threadphone-offline/offline-sentence-in-words") else "Not downloaded yet"}
        if self.blank or self.m("J7.2/body-shown-online") or (self.m("threadphone-offline/online-body-has-text") and self.was_offline):
            return {"state": "not-downloaded", "text": "Not downloaded yet"}
        return {"state": "shown", "text": "Hi Assem"}

    def rows(self, ax):
        if ax == "iphone-thread.preview":
            # unit A1, ruling A1.1: the page's row while a preview is up whose file the engine was asked for
            if self.page != "preview" or self.file_state is None or self.cur is None:
                return []
            on_disk = self.file_state == "viewer" and not self.m("IP-openmail-files/docx-lands-in-the-viewer")
            shows = on_disk and not (self.retried and self.m("IP-openmail-files/try-again-lands-in-the-viewer"))
            drawn = {"downloading": self.name_texts[0] + (1 if self.m("IP-openmail-files/name-once-on-the-wait") else 0),
                     "failed": self.name_texts[1] + (1 if self.m("IP-openmail-files/name-once-on-the-failure") else 0)}.get(self.file_state, 1)
            return [{"ax": ax, "state": self.file_state, "kind": self.file_kind, "id": self.file_id, "name": self.previewed, "name_drawn": drawn,
                     "file_exists": on_disk, "can_show": shows,
                     "line": self.file_line if self.file_state == "failed" else "Downloading\u2026" if self.file_state == "downloading" else "",
                     "retry": TRY_AGAIN if self.file_state == "failed" else "", "reason": getattr(self, "file_reason", "") if self.file_state == "failed" else ""}]
        if ax == "iphone-thread.layout":
            chips = 22.0 if self.m("J7.2/chips-line-as-drawn") else 19.0
            under = 42.0 if self.m("J7.2/summary-under-the-title-as-drawn") else 39.0
            pitch = 35.5 if self.m("IP-openmail-1/header-lines-34-apart") else 34.0
            tops = [300.0 + pitch * i for i in range(5)] if self.header else []
            copy = (tops[-1] + (57.0 if self.m("IP-openmail-1/header-copy-line-and-end") else 51.0)) if tops else -1
            return [{"ax": ax, "title_y": 100.0, "title_h": 55.2, "chips_top": 163.2, "chips_h": chips, "summary_top": 155.2 + under,
                     "header_tops": tops, "header_copy_mid": copy, "header_end": copy + 21.1 if tops else -1}]
        if ax == "iphone-thread.drawn":
            shown = getattr(self, "shown", None) or [self.cur]
            last = shown[-1] if len(shown) == 1 else shown[getattr(self, "drawn_reads", 0) % len(shown)]
            self.drawn_reads = getattr(self, "drawn_reads", 0) + 1
            g1 = 8.5 if self.m("J7.2/summary-to-folds-gap") else 4.5
            g2 = 36.0 if self.m("J7.2/folds-to-head-gap") else 33.5
            y = 212.0 if (self.expanded and not self.m("threadphone-controls/scroll-place-served-and-steady")) else 0.0
            if getattr(self, "listed_after_found", False):    # a fresh open from the list stands at its top; the broken copy keeps the search's move
                y = 150.0 if self.m("IP-openmail-found/list-open-at-the-top") else 0.0
            if getattr(self, "searching", False) and hasattr(self, "page_scroll"):
                y = self.page_scroll
            return [{"ax": ax, "shown_message": last, "summary_bottom": 257.0, "folds_top": 257.0 + g1, "folds_bottom": 330.0,
                     "head_mid": 330.0 + g2, "scroll_y": y, "first_visible": MSG_FIRST_ID if y else None}]
        if ax.startswith("iphone-frame."):
            return self.frame_rows(ax)
        if ax == "iphone-reply.state":
            up = self.overlay == "iphone-reply"
            late = self.m("IP-openmail-6/send-served") and "quick-send" in self.armed_soon()
            n = getattr(self, "om6_replies", 0) if self.cur == OM6["id"] else 0
            # the broken copies: the reply opened again stays in the phase of the last send (the device's reading of 0c5503a74, unproven)
            stale = 1 <= n <= 3 and self.m("IP-openmail-6/" + REPLY_TYPE_CASES[n - 1])
            phase = ("sending" if stale else "editing") if up else "closed"
            path = ["iphone-inbox"] + (["iphone-search"] if getattr(self, "mail_over_search", False) else []) + (["iphone-thread"] if self.cur else [])
            return [{"ax": ax, "surface": "iphone-reply" if up else self.surface, "phase": phase, "header_open": False, "stack": ">".join(path),
                     "ai_phase": getattr(self, "ai_phase", "idle") if up else "idle", "is_open": up, "on_top": up,
                     "text": self.reply_words if up else "", "can_send": up and bool(self.reply_words.strip()) and not late}]
        if ax == "iphone-composer.header":
            up = self.overlay == "iphone-composer"
            of = self.draft_key[4:] if (self.draft_key or "").startswith("fwd:") else None
            subject = ("Fwd: " + MSG[of]["subject"]) if (up and of in MSG) else ""
            return [{"ax": ax, "is_open": up, "kind": self.kind if up else None, "subject": subject}]
        if ax == "iphone-inbox.tabs":
            return [{"ax": "iphone-inbox.tabs.%d" % i, "id": t} for i, t in enumerate(("primary", "all", NEEDS_REPLY, "updates"))]
        if ax == "iphone-search.field":
            up = getattr(self, "keys_up", False)
            return [{"ax": ax, "text": getattr(self, "search_text", ""), "cancel": ("iphone-search.key.way-out" if getattr(self, "frame_keys", False) else "iphone-search.close") if up else "",
                     "way_out": "Cancel" if up else "Mailboxes",
                     "foot": [] if up else ["iphone-search.key.way-out", "iphone-search.key.field-key"]}]
        if ax == "iphone-search.state":
            keys = ["iphone-search.key.field", "iphone-search.key.way-out"] if getattr(self, "frame_keys", False) and getattr(self, "searching", False) else []
            return [{"ax": ax, "active": getattr(self, "searching", False), "keyboard": getattr(self, "keys_up", False), "column": False, "set_keys": keys}]
        if ax == LIST:
            return [{"ax": "iphone-inbox.list.row.%d" % i, "id": x, "unread": x not in self.read} for i, x in enumerate(self.listed())]
        if self.cur is None:
            return []
        t = self.thread()
        r = {"ax": ax}
        if ax == "iphone-thread.top":
            over = getattr(self, "searching", False) and getattr(self, "mail_over_search", False)
            word = RESULTS_WORD if over else LIST_WORD
            if over and self.m("IP-openmail-found/back-names-the-results"):
                word = LIST_WORD                         # the broken copy: b7e486e55's fixed word
            if not over and self.m("IP-openmail-found/back-names-the-list"):
                word = RESULTS_WORD
            return [{"ax": ax, "back": word}]
        if ax == "iphone-thread.open":
            r.update(thread=t["id"], message=self.cur, read=self.cur in self.read, archived=self.cur in self.archived, in_inbox=self.cur in self.listed(),
                     pinned=self.cur in self.pinned, unread=self.cur not in self.read, labels=sorted(self.labels.get(self.cur, set())), failure=self.failure,
                     sheet="note" if self.note_open else ("more" if self.more else ""),
                     scheme=self.theme, pages=0)    # the Files and preview pages over the mail: none in these steps
            if self.m("J7.2/open-thread-is-the-tapped-one"):
                r["thread"] = "thr-other"
            if self.m("J7.2/opened-message") and self.cur == R1["id"]:
                r["message"] = R2["id"]
        elif ax == "iphone-thread.subject":
            r.update(subject="Another subject" if self.m("J7.2/subject") else t["subject"], viewport_top=100.0, viewport_height=774.0)
            # the title's global top: 140 at the mail's top; the broken copy arrives scrolled to its end
            r.update(title_y=-300.0 if self.m("IP-openmail-arrival/title-in-view-on-open-%d" % getattr(self, "opens", 0)) else 140.0)
        elif ax == "iphone-thread.participants":
            names = list(t["participants"])
            if self.m("J7.2/participants"):
                names = names[::-1]
            r.update(names=names)
        elif ax == "iphone-thread.account":
            r.update(name="" if self.m("J7.2/account-name-shown") else ACCOUNT[t["account"]]["name"])
        elif ax == "iphone-thread.messages":
            msgs = t["messages"][::-1] if self.m("J7.2/senders-in-order") else t["messages"]
            out = []
            for i, x in enumerate(msgs):
                folded = x["folded"]
                if self.m("J7.2/older-messages-folded"):
                    folded = not folded
                if i in self.expanded:
                    folded = False
                words = "" if self.m("J7.2/folded-mails-show-words") else (x.get("first_line") or "Not downloaded yet")
                t0 = next((y["time"] for y in THREAD["messages"] if y["from"] == x["from"]), "") if self.cur == R1["id"] else ""
                day = (when_by_rule(t0) if self.m("J7.2/folded-mails-show-the-day") else day_by_rule(t0)) if t0 else ""
                out.append({"ax": "iphone-thread.messages.%d" % i, "from": x["from"], "folded": folded, "strip_words": words if folded else "",
                            "strip_time": day if folded else ""})
            return out
        elif ax == "iphone-thread.summary":
            text = "" if self.cur != R1["id"] else ("Another summary" if self.m("J7.2/summary-card-shows-the-engines-summary") else SUMMARY)
            wide = 408.0 if self.m("J7.2/summary-laid-at-its-card") else 324.0
            return [{"ax": ax, "shown": bool(text), "missing": False, "text": text, "inner_w": 324.0, "text_w": 324.0, "text_w_widest": wide,
                     "text_lines": 4}] if self.cur == R1["id"] else []
        elif ax == "iphone-thread.attachments":
            names = [] if self.m("J7.2/attachment-listed") else ATTACHMENT_NAMES if self.cur == R1["id"] else []
            return [{"ax": "iphone-thread.attachments.%d" % i, "name": n} for i, n in enumerate(names)]
        elif ax == "iphone-thread.code-pill":
            show = bool(t["code"]) or self.m("J7.2/no-pill-without-a-code")
            if not show:
                return []
            copied = self.copied or self.m("threadphone-pill/not-copied-before-the-tap")
            r.update(code=("" if self.m("threadphone-pill/code-pill-shows-the-code") else t["code"] or "000000"), copied=copied,
                     text=COPIED if copied else "Copy", clipboard=self.clip, read=self.cur in self.read, archived=self.cur in self.archived,
                     in_inbox=self.cur in self.order)
        elif ax == "iphone-thread.body":
            r.update(self._body())
            on = getattr(self, "found", False)
            other = self.cur != R1["id"]
            phrase = '"' in getattr(self, "search_text", "")
            low = 900.0 if (self.m("IP-openmail-found/first-mark-in-view") or (other and self.m("IP-openmail-preview/another-mail-word-in-view"))
                            or (phrase and self.m("IP-openmail-phrase/phrase-word-in-view"))) else 420.0
            marks = 2 if on else 0
            words = ["quote"] if on else []
            if on and phrase:
                marks = 4 if self.m("IP-openmail-phrase/phrase-marked-once") else 1      # the broken copy: every "EUR" marked
                # the hand-over's terms from what the field holds (lane/search handOverTerms: a quoted phrase one term, free words lowercased)
                held = getattr(self, "search_text", "")
                words = re.findall(r'"([^"]*)"', held) + re.sub(r'"[^"]*"', " ", held).split()
                words = [w.lower() for w in words]
                if self.m("IP-openmail-phrase/phrase-marked-once"):
                    words = ["0.84", "eur"]
            if on and phrase and self.m("IP-openmail-phrase/phrase-marks-kept"):
                self.phrase_reads = getattr(self, "phrase_reads", 0) + 1
                if self.phrase_reads > 1:
                    marks = 0                              # the broken copy: a left page's task writes 0 after the shown page's count
            # the passage's key is served while the search hands this mail a passage, whether or not its marks found a word
            key = "k:%s:%s" % (self.cur, getattr(self, "search_text", "")) if (on or (getattr(self, "searching", False) and self.cur)) else ""
            r.update(found_key=key, found_marks_for="" if (getattr(self, "marks_never", False) and phrase) else key, found_marks=marks, found_words=words, found_mark_top=low if on else -1, found_visible_top=106.0, found_visible_bottom=540.0,
                     found_move=("in view" if low < 540.0 else "no visible box") if on else "")
            r.update(self.body_way())
        elif ax == "iphone-thread.more":
            items = [i for i in MORE_ITEMS if not (i == "why" and self.m("IP-openmail-1/more-lists-its-rows"))
                     and not (i == "junk" and self.m("IP-openmail-3/more-lists-the-new-rows"))
                     and not (i == "forward" and self.m("IP-openmail-5/more-lists-forward"))]
            own = sorted(self.labels.get(self.cur, set()))
            r.update(open=self.more, items=items, label_value=None if self.m("IP-openmail-keeps/label-shows-beside-why") or not own else own[0])
        elif ax == "iphone-thread.note":
            r.update(open=self.note_open, text=self.note, draft=self.draft)
        elif ax in OPENMAIL_ROWS:
            r.update(self.openmail_row(ax))
        else:
            raise Unreadable("rows %s: not modelled" % ax)
        return [r]

    def core(self, path):
        _, mid, what = path.split("/")
        if what == "transfer":
            # the test engine lands the fetch on this read (FixtureDraftFiles.swift:84-90); the page swaps in the viewer on the stream's word
            if mid == self.file_id and self.file_state == "downloading" and not self.read_sends:
                pass   # the engine lands the file on this read but sends no event: the page hears nothing and keeps waiting
            elif mid == self.file_id and self.file_state == "downloading":
                if self.file_kind in NO_SAMPLE_KINDS:
                    # the test engine writes no Word file: the shelf finds no file for a landing and says so (the broken copy: a viewer anyway)
                    self.file_state = "viewer" if self.m("IP-openmail-files/docx-lands-in-the-viewer") else "failed"
                    self.file_line = "Not downloaded yet"
                elif not self.m("IP-openmail-files/%s-lands-in-the-viewer" % self.file_kind):
                    self.file_state = "viewer"
            return {"state": "on_this_mac" if self.file_state == "viewer" else "downloading"}
        if what == "spam":
            return mid in self.spam
        if what == "blocked":
            return mid in self.blocked
        if what == "read":
            return mid in self.read
        if what == "archived":
            return mid in self.archived
        if what == "snoozed":
            return mid in self.snoozed
        raise Unreadable("core %s: not modelled" % path)

    def measure(self, ax):
        if ax == "mac-main.interaction.phases":
            # the socket's timing of its last event (Sources/App/InteractionProbe.swift:37): the plain stand-in is always idle (the
            # broken copy `busy`, round 3: never idle)
            q = 40.0 if getattr(self, "busy", False) else 0.0
            return {"phases": {"arrival.queue": q, "update.queue": q}}
        if ax == "iphone-frame.undo" and "waiting" in (self.kinds or []):
            return {"frame": {"x": 44.0, "y": 560.0 if self.m("IP-openmail-6/sending-card-clear-of-the-capsule") else 700.0, "w": 314.0, "h": 46.0}}
        raise Unreadable("measure %s: nothing to measure" % ax)

    def uistate(self):
        return {"surface": self.surface, "overlay": self.overlay, "theme": "light"}     # the socket's theme on iOS: always "light" (WindowControl.swift:178)

    def close(self):
        pass


class StandInClock:
    """The timed stand-in's own clock (unit C6): the check's waits read it and sleep on it, so seconds pass with no real time."""

    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.t += max(float(seconds), 0.001)


class TimedCtl(ModelCtl):
    """The plain phone's stand-in with a clock: the self-test's broken copies of unit C6 (the device's kinds A and C).
    `late`: "2s", the draft step's mail serves its keys (the frame's `keys`, `field`, `field_sign`, `mic`) 2 s after the row's press, and a
    press of one of them before that is refused "nothing to click" as the socket does (Verbs.swift:49); "never", it never serves them.
    `header`: "moving", after the sender line's tap on IP-openmail-1's mail the page moves for 2 s (the frame's `cover_moving`, the settle
    door's phases busy) and serves no header lines until it stops; "rest-empty", the page at rest serves no header lines."""

    def __init__(self, mut=(), skip=None, late=None, header=None, land_after=None):
        super().__init__(mut, skip)
        self.clock, self.late, self.header_mode = StandInClock(), late, header
        self.hold_for, self.hold_until, self.moving_until, self.late_used = None, 0.0, -1.0, False
        # round 2, rule R7's broken copy: the test engine lands an asked file only `land_after` seconds after the ask (the tap on a file's
        # row, or Try again), on a read of its transfer state (FixtureDraftFiles.swift), the device's 5.0 s miss of run 1 played at 8 s
        self.land_after, self.asked_at = land_after, 0.0

    def core(self, path):
        if self.land_after is not None and path.endswith("/transfer") and self.clock.now() < self.asked_at + self.land_after:
            return {"state": "downloading"}
        return super().core(path)

    def keys_held(self):
        return self.cur is not None and self.cur == self.hold_for and self.clock.now() < self.hold_until

    def moving(self):
        return self.clock.now() < self.moving_until

    def frame_rows(self, ax):
        rows = super().frame_rows(ax)
        if ax == "iphone-frame.state":
            r = rows[0]
            if self.keys_held():
                r.update(keys=[k for k in r["keys"] if not k.startswith("iphone-thread.key.")], field_sign="", field="", mic="",
                         foot_key_ids=[k for k in r.get("foot_key_ids", []) if not k.startswith("iphone-thread.key.")])
            r["cover_moving"] = self.moving()
        return rows

    def click(self, ax):
        if self.keys_held() and ax.startswith("iphone-thread.key."):
            raise Unreadable("click %s: nothing to click at %s" % (ax, ax))
        out = super().click(ax)
        if ax.startswith("iphone-thread.files.row.") or ax == "iphone-thread.preview.retry":
            self.asked_at = self.clock.now()
        if (ax.startswith("iphone-inbox.list.row.") and self.late and not self.late_used and self.cur == OM2["id"]
                and getattr(self, "om6_replies", 0) >= 3):          # the draft step's row (IP-openmail-6 opened OM6's reply three times)
            self.late_used, self.hold_for = True, self.cur
            self.hold_until = self.clock.now() + (2.0 if self.late == "2s" else float("inf"))
        if ax == "iphone-thread.sender" and self.header_mode == "moving" and self.header and self.cur == OM1["id"]:
            self.moving_until = self.clock.now() + 2.0
        return out

    def rows(self, ax):
        out = super().rows(ax)
        if ax == "iphone-thread.layout" and self.cur == OM1["id"] and (self.header_mode == "rest-empty" or (self.header_mode == "moving" and self.moving())):
            out[0].update(header_tops=[], header_copy_mid=-1, header_end=-1)
        return out

    def measure(self, ax):
        if ax == "mac-main.interaction.phases":
            busy = 40.0 if self.moving() else 0.0
            return {"phases": {"arrival.queue": busy, "update.queue": busy}}
        return super().measure(ax)


class LeavesCtl(TimedCtl):
    """Unit C9's broken copy: after the FIRST `iphone-search.results.0` press, the third `uistate` read finds the app on Mailboxes with the
    search down and no mail (the device's a04207ae0 run 1: nobody pressed); the found mail left by itself."""

    def __init__(self):
        super().__init__()
        self.after_result, self.left = None, False

    def click(self, ax):
        out = super().click(ax)
        if ax == "iphone-search.results.0" and self.after_result is None:
            self.after_result = 0
        return out

    def uistate(self):
        if self.after_result is not None and not self.left:
            self.after_result += 1
            if self.after_result >= 3:
                self.left = True
                self.cur, self.overlay, self.surface = None, None, "iphone-mailboxes"
        return super().uistate()


def model_run(mutants=(), skip=None, arrangement="stack", details=None, notes=None):
    """The journey on the stand-in (the plain phone, "stack", or two panes): (labels failed, labels not judged, labels run). `notes` gets the
    run's notes (rule R5's NOT IN THIS ARRANGEMENT lines among them)."""
    ctl = ModelCtl(mutants, skip)
    ctl.arrangement = arrangement
    j = Journey(ID, ctl)
    drive(j)
    cs = j.checks()
    if details is not None:
        details.update({c.label: c.detail for c in cs})
    if notes is not None:
        notes.extend(j.notes)
    return {c.label for c in cs if c.state == "fail"}, {c.label for c in cs if c.state == "unjudged"}, {c.label for c in cs}


# Deleting one act must turn the check that reads its effect red: label -> (what is deleted, the drop rule)
ACT_DELETED = {
    "threadphone-pill/copied-label": ("the tap on the pill", lambda k, a, m: k == "click" and a == "iphone-thread.code-pill"),
    "threadphone-pill/clipboard-is-the-code": ("the tap on the pill", lambda k, a, m: k == "click" and a == "iphone-thread.code-pill"),
    "threadphone-pill/code-mail-marked-read": ("the tap on the pill", lambda k, a, m: k == "click" and a == "iphone-thread.code-pill"),
    "threadphone-controls/archive-archives-the-mail": ("the tap on Done", lambda k, a, m: k == "click" and a == "iphone-thread.key.way-out" and m.cur == ARRIVAL["id"]),
    "threadphone-controls/pin-from-more": ("the tap on Pin", lambda k, a, m: k == "click" and a == "iphone-thread.more.pin"),
    "threadphone-controls/unfold-earlier-message": ("the tap on the earlier message", lambda k, a, m: k == "click" and a == "iphone-thread.messages.0"),
    "J8.4/note-saved-text": ("the tap on Save", lambda k, a, m: k == "click" and a == "iphone-thread.note.save"),
    "IP-openmail-1/done-returns-to-the-inbox": ("the tap on Done", lambda k, a, m: k == "click" and a == "iphone-thread.key.way-out" and m.cur == OM1["id"]),
    "IP-openmail-1/sender-line-opens-the-header": ("the tap on the sender line", lambda k, a, m: k == "click" and a == "iphone-thread.sender"),
    "IP-openmail-1/label-is-on-the-mail": ("the tap on the label", lambda k, a, m: k == "click" and a == "iphone-thread.label.row.0"),
    "IP-openmail-3/block-blocks-the-sender": ("the tap on Block in the confirm", lambda k, a, m: k == "click" and a == "iphone-thread.block.confirm"),
    "IP-openmail-3/junk-moves-the-mail": ("the tap on Junk", lambda k, a, m: k == "click" and a == "iphone-thread.more.junk"),
    "IP-openmail-5/forward-opens-the-composer-as-a-forward": ("the tap on Forward", lambda k, a, m: k == "click" and a == "iphone-thread.more.forward" and not m.draft_work),
    "IP-openmail-5/refused-forward-says-so": ("the tap on the refused Forward", lambda k, a, m: k == "click" and a == "iphone-thread.more.forward" and m.draft_work),
    "IP-openmail-4/new-message-opens-the-composer": ("the tap on New message", lambda k, a, m: k == "click" and a == "iphone-thread.more.new"),
    "IP-openmail-2/pill-opens-the-rest": ("the tap on the three dots", lambda k, a, m: k == "click" and a == "iphone-thread.body.dots"),
    "IP-openmail-2/wide-after-a-pinch-scrolls-both-ways": ("the pinch on the paper", lambda k, a, m: k == "click" and a == "iphone-thread.body.paper"),
    "IP-openmail-6/draft-kept-card-in-view": ("the reply's way out after the words", lambda k, a, m: k == "click" and a == "iphone-reply.key.way-out" and m.cur == OM6["id"]),
    "IP-openmail-6/not-sent-card-in-view": ("the refused send's tap", lambda k, a, m: k == "click" and a == "iphone-reply.key.act" and m.fail_armed),
    "IP-openmail-files/try-again-asks-again": ("the tap on Try again", lambda k, a, m: k == "click" and a == "iphone-thread.preview.retry"),
    "IP-openmail-back-light/back-keeps-the-inbox-word": ("the reply screen's way out at the end of IP-openmail-3 (int8's red)",
                                                         lambda k, a, m: k == "click" and a == "iphone-reply.key.way-out"),
}


OWN_MUTANT = re.compile(r"#\s+(IP-openmail-[\w-]+/[\w-]+)\s*\|\s*\S")


def own_mutants(path):
    """The part's own labels (IP-openmail-…): the shared reader (journeys/lib/harness.py declared_mutants) takes a lowercase step id only."""
    return [m.group(1) for m in (OWN_MUTANT.match(l) for l in open(path, encoding="utf-8")) if m]


def selftest(path):
    import shutil, tempfile
    openmail_waits.RECORD_DIR = tempfile.mkdtemp(prefix="openmail-records-")   # unit C9: a take of the self-test never lands in the run's folder
    try:
        return _selftest(path)
    finally:
        shutil.rmtree(openmail_waits.RECORD_DIR, ignore_errors=True)
        openmail_waits.RECORD_DIR = None


def _selftest(path):
    labels = declared_mutants(path) + own_mutants(path)
    said, base_notes = {}, []
    base_f, base_u, base_run = model_run(details=said, notes=base_notes)
    # The lead's rulings (23 Nov; rule R5 of 25 Nov): the cases a one-pane screen cannot hold are not counted on the plain phone's stand-in
    # (one NOT IN THIS ARRANGEMENT line each, with the ruling's words), and are judged on the two-pane stand-in: clean there, red there on
    # their own broken copies.
    one_pane = {l for l in TWO_PANE_ONLY if l not in base_run and any(x.startswith("%s %s: %s" % (NOT_HERE, l, TWO_PANE_ONLY[l])) for x in base_notes)}
    no_sample = {l for l in base_u if l in ENGINE_NO_SAMPLE and str(said.get(l, "")).startswith(ENGINE_NO_SAMPLE[l])}
    base_u = base_u - no_sample
    print("not judged as ruled (no sample in the test engine): %s" % sorted(no_sample))
    two_f, two_u, two_run = model_run(arrangement="two-panes")
    two_bad = sorted((two_f | two_u) & set(TWO_PANE_ONLY)) + sorted(set(TWO_PANE_ONLY) - two_run)
    print("one pane, not counted as ruled (NOT IN THIS ARRANGEMENT): %s; two panes, the same cases failed or not judged: %s" % (sorted(one_pane), two_bad))
    rows, missed = [], []
    for label in labels:
        f, _, _ = model_run((label,), arrangement="two-panes" if label in TWO_PANE_ONLY else "stack")
        rows.append((label, label in f))
        if label not in f:
            missed.append(label)
    missed += two_bad
    if set(one_pane) != set(TWO_PANE_ONLY):
        missed += sorted(set(TWO_PANE_ONLY) - one_pane)
    acts, act_missed = [], []
    for label, (what, rule) in ACT_DELETED.items():
        f, _, _ = model_run((), rule)
        acts.append((label, what, label in f))
        if label not in f:
            act_missed.append(label)
    stray = sorted(base_run - set(labels))
    unrun = sorted(set(labels) - base_run - (one_pane & two_run))
    print("clean model: failed=%s unjudged=%s; labels without a mutant=%s; declared mutants whose check does not run=%s" % (sorted(base_f), sorted(base_u), stray, unrun))
    print("| check | mutant (declared) | seen red |")
    print("|---|---|---|")
    for label, red in rows:
        print("| %s | the model carries this mutant | %s |" % (label, "RED on this case" if red else "NOT RED"))
    print("| check | act deleted | seen red |")
    print("|---|---|---|")
    for label, what, red in acts:
        print("| %s | %s | %s |" % (label, what, "RED on this case" if red else "NOT RED"))
    guard = start_guard_seen()
    print("| a search step started where it did not expect is not judged; a Back that pressed no way out is not judged (r5) | two broken copies | %s |"
          % ("RED as said" if not guard else "NO: %s" % guard))
    if guard:
        missed.append("start_guard_seen")
    # unit C6: the rules R1 to R5, each case on its own broken copy of the stand-in
    waits = waits_seen()
    print("| rule | unit C6 case (its own broken copy of the stand-in) | seen as the rule says |")
    print("|---|---|---|")
    for rule, name, ok, why in waits:
        print("| %s | %s | %s |" % (rule, name, "YES" if ok else "NO: %s" % why))
        if not ok:
            missed.append("%s: %s" % (rule, name))
    reopen, reopen_lines = search_reopen_seen()
    for line in reopen_lines:
        print("REOPEN %s" % line)
    print("| the search opened again with its field holding the keyboard stands up and nothing is pressed; with no key drawn and no field held, "
          "or the focus without the keyboard, it is late (unit C5) | raised stand-in, two broken copies | %s |" % ("SEEN as wanted" if not reopen else "NO: %s" % reopen))
    if reopen:
        missed.append("search_reopen_seen")
    signed, broken = made_bytes_signed(), made_bytes_signed(open(os.path.join(ROOT, "Sources", "CoreBridge", "FixtureCore.swift"), encoding="utf-8").read().replace("0x89, 0x50, 0x4E, 0x47", "0x89, 0x50, 0x4E, 0x48", 1))
    print("| the test engine's made bytes (PDF, PNG, JPEG, Word) start with their kind's signature and hold, and a broken copy is seen red (rulings A1.5, A1.6) | made_bytes_signed | %s |" % ("YES" if signed and not broken else "NO: clean %s, broken %s" % (signed, broken)))
    if not signed or broken:
        missed.append("made_bytes_signed")
    # round 2: the two source rules the stand-in reads hold on the delivered files, and each is seen red on the 5f402432c form it replaced
    draft_files = open(os.path.join(ROOT, "Sources", "CoreBridge", "FixtureDraftFiles.swift"), encoding="utf-8").read()
    shelf = open(os.path.join(ROOT, "Sources", "Features", "ThreadPhone", "ThreadPhoneFileShelf.swift"), encoding="utf-8").read()
    old_read = ("    func attachmentTransferStateLocked(_ attachmentId: String) -> String? {\n        settleAttachmentTransfersLocked()\n"
                "        guard let r = attachmentId.range(of: \"-att-\", options: .backwards),\n    }\n")
    sends, sends_old = landing_read_sends(), landing_read_sends(old_read)
    print("| the test engine's transfer read sends the landing's event itself, and the 5f402432c read (no event) is seen red (round 2, line 1) | landing_read_sends | %s |"
          % ("YES" if sends and not sends_old else "NO: delivered %s, 5f402432c form %s" % (sends, sends_old)))
    if not sends or sends_old:
        missed.append("landing_read_sends")
    asks, asks_old = failed_not_asked_again(), failed_not_asked_again(shelf.replace("guard loads[fid] == nil else { return }", "if case .downloading? = loads[fid] { return }", 1))
    print("| the shelf asks nothing again after a refused ask, and the 5f402432c guard (downloading only) is seen red (round 2, line 2) | failed_not_asked_again | %s |"
          % ("YES" if asks and not asks_old else "NO: delivered %s, 5f402432c form %s" % (asks, asks_old)))
    if not asks or asks_old:
        missed.append("failed_not_asked_again")
    files_text = open(os.path.join(ROOT, "Sources", "Features", "ThreadPhone", "ThreadPhoneFiles.swift"), encoding="utf-8").read()
    names, names_old = preview_name_texts(), preview_name_texts(files_text.replace("struct ThreadFileWait: View {\n", "struct ThreadFileWait: View {\n    Text(name)\n", 1))
    print("| the file's name is drawn once on the wait and on the failure, and a copy with the wait's own name text is seen red (correction 1) | preview_name_texts | %s |"
          % ("YES" if names == (1, 1) and names_old != (1, 1) else "NO: delivered %s, broken %s" % (names, names_old)))
    if names != (1, 1) or names_old == (1, 1):
        missed.append("preview_name_texts")
    if draft_files.count("func attachmentTransferStateLocked(") != 1:
        missed.append("landing_read_sends: the read is not found once in FixtureDraftFiles.swift")
    named = failures_named()
    print("| every failed case named on its own line | report_failures | %s |" % ("YES" if named else "NO"))
    if not named:
        missed.append("report_failures")
    bad = len(base_f) + len(base_u) + len(missed) + len(act_missed) + len(stray) + len(unrun)
    print("%d mutants, %d not seen red; %d acts deleted, %d not seen red; %d clean failures, %d clean not judged" % (
        len(rows) + len(waits), len(missed), len(acts), len(act_missed), len(base_f), len(base_u)))
    print("%d checks, %d failed, %d not judged" % (len(rows) + len(acts) + 7 + len(waits), len(missed) + len(act_missed) + len(base_f) + len(stray) + len(unrun), len(base_u)))
    return 0 if bad == 0 else 1


def report_failures(r):
    """One line per failed case, 'FAIL <case>: <what it wanted and what it got>', one per line, as many as the tally counts."""
    lines = ["FAIL " + x.replace("\n", " ") for x in r.get("fail_list", [])]
    if len(lines) != r.get("failed", len(lines)):
        lines.append("FAIL the tally counts %d failed and names %d (a check of this file is wrong)" % (r.get("failed", 0), len(lines)))
    return lines


def start_guard_seen():
    """r5, the self-test's own cases of the waits added on 6560c668f's search reds, each on its broken copy of the stand-in:
    (a) the preview step's Mailboxes Back dropped (the step ends on Mailboxes): preview's search-left FAILs, and (unit C6, rule R2: every
        step starts from rest; this replaced r5's "every case of the phrase step is NOT JUDGED saying where it started") the phrase step
        brings the app back to the inbox by its drawn ways out and every case of it is judged;
    (b) the preview step's Back lands on the inbox with the search still active (the device's line, the -on-its-screen broken copy):
        search-left-on-its-screen FAILs, search-left is NOT JUDGED (no way out pressed), and (R2, replacing r5's "the phrase step is not
        judged") every case of the phrase step is judged.
    A start that cannot be reached stays NOT JUDGED (waits_seen, rule R2's own broken copy). Returns the parts that did not hold."""
    out = []
    n = {"c": 0}

    def drop(kind, ax, m):
        if kind == "click" and ax == "iphone-mailboxes.key.way-out":
            n["c"] += 1
            return n["c"] == 2          # found's leave presses it first, preview's second
        return False
    said = {}
    f, u, run = model_run((), drop, details=said)
    phrase = sorted(l for l in run if l.startswith("IP-openmail-phrase/"))
    if "IP-openmail-preview/search-left" not in f:
        out.append("a: preview/search-left not red (%s)" % said.get("IP-openmail-preview/search-left"))
    if not phrase or any(l in u for l in phrase):
        out.append("a: phrase cases not judged after the preview step failed halfway (R2): %s" % [(l, str(said.get(l))[:80]) for l in phrase if l in u][:3])
    said = {}
    f, u, run = model_run(("IP-openmail-preview/search-left-on-its-screen",), details=said)
    if "IP-openmail-preview/search-left-on-its-screen" not in f:
        out.append("b: -on-its-screen not red")
    if "IP-openmail-preview/search-left" not in u or not str(said.get("IP-openmail-preview/search-left", "")).startswith("not judged: no way out pressed"):
        out.append("b: search-left not 'not judged: no way out pressed' (%s)" % str(said.get("IP-openmail-preview/search-left"))[:120])
    phrase = sorted(l for l in run if l.startswith("IP-openmail-phrase/"))
    if not phrase or any(l in u for l in phrase):
        out.append("b: phrase cases not judged after the preview step's Back left the search active (R2): %s"
                   % [(l, str(said.get(l))[:80]) for l in phrase if l in u][:3])
    return out


NOT_HERE = "NOT IN THIS ARRANGEMENT"
PRESS_ENTRY = r"t=\d+\.\ds \S+ waited \d+\.\ds -> \S+ \S+$"   # rule R6: one press of a line's tail


def presses_in(detail):
    """Rule R6: the presses a line carries after `last N presses: ` (entries split by "; "), [] when it carries none."""
    m = re.search(r"last (\d+) presses: (.*)$", str(detail))
    return [x.strip() for x in m.group(2).split("; ")] if m else []
R4_MARKS = ("surface=", "keys=", "cover_moving=", "waited")     # rule R4: what tells the app from the check, on every FAIL and late NOT JUDGED


def not_here_lines(notes):
    """Rule R5: the lines `NOT IN THIS ARRANGEMENT <case>: <the ruling's words>` a run kept (outside the totals)."""
    return [str(n) for n in notes if str(n).startswith(NOT_HERE + " ")]


def r4_facts(detail):
    return all(m in str(detail) for m in R4_MARKS)


def journey_on(ctl, arrangement="stack"):
    ctl.arrangement = arrangement
    j = Journey(ID, ctl)
    drive(j)
    return {c.label: (c.state, str(c.detail)) for c in j.checks()}, j


def mailboxes_back_dropped(first, every=False):
    """A skip rule: the `first`-th press of the Mailboxes screen's Back does nothing (found's leave presses it first, preview's second);
    with `every`, every press from that one on does nothing (the Mailboxes screen never takes its Back again)."""
    n = {"c": 0}

    def drop(kind, ax, m):
        if kind == "click" and ax == "iphone-mailboxes.key.way-out":
            n["c"] += 1
            return n["c"] == first or (every and n["c"] >= first)
        return False
    return drop


def waits_seen():
    """Unit C6: the self-test's cases of the rules R1 to R5, each on its own broken copy of the stand-in (TimedCtl, a skip rule, or the
    arrangement served). Returns [(rule, case, held, what was read)]."""
    out = []

    def row(rule, name, ok, why):
        out.append((rule, name, bool(ok), " ".join(str(why).split())[:600]))
    draft = "IP-openmail-draft/draft-sign-opens-the-reply-drafting"
    # R1: a key served 2 s after the row's press
    got, j = journey_on(TimedCtl(late="2s"))
    st, d = got.get(draft, ("not run", ""))
    refused = [n for n in j.notes if str(n).startswith("IP-openmail-draft action failed")]
    row("R1", "a key served 2 s after the row's press: the press waits for it and the case passes", st == "pass" and not refused,
        "%s %s; refused %s" % (st, d, refused))
    # R1 and R4: a key never served
    got, j = journey_on(TimedCtl(late="never"))
    st, d = got.get(draft, ("not run", ""))
    row("R1+R4", "a key never served: pressed at the ceiling, refused, the case FAILs with the app's facts and the wait",
        st == "fail" and r4_facts(d) and DRAFT_SIGN in d and "not served" in d, "%s %s" % (st, d))
    # R2: a step that fails halfway (preview's Mailboxes Back dropped): the steps after it are judged
    said = {}
    f, u, run = model_run((), mailboxes_back_dropped(2), details=said)
    later = sorted(l for l in run if l.split("/")[0] in ("IP-openmail-phrase", "IP-openmail-return", "IP-openmail-notdone"))
    row("R2", "a step fails halfway (preview ends on Mailboxes): it FAILs, and no case of the steps after it is NOT JUDGED",
        "IP-openmail-preview/search-left" in f and later and not any(l in u for l in later),
        "preview/search-left %s; later not judged %s" % ("fail" if "IP-openmail-preview/search-left" in f else "not fail",
                                                         [(l, str(said.get(l))[:100]) for l in later if l in u][:3]))
    # R2 and R4: a start that cannot be reached (the Mailboxes screen never takes its Back after preview's)
    said = {}
    f, u, run = model_run((), mailboxes_back_dropped(2, every=True), details=said)
    phrase = sorted(l for l in run if l.startswith("IP-openmail-phrase/"))
    bad = [l for l in phrase if l not in u or not str(said.get(l, "")).startswith("not judged: the step starts from") or not r4_facts(said.get(l, ""))]
    row("R2+R4", "a start never reached (Mailboxes never takes its Back): every phrase case NOT JUDGED with the state, the app's facts and the wait",
        phrase and not bad, "%d phrase cases, not as wanted %s" % (len(phrase), [(l, str(said.get(l))[:300]) for l in bad][:2]))
    # R3: an empty header read on a page still moving
    got, _ = journey_on(TimedCtl(header="moving"))
    hd = ["IP-openmail-1/header-lines-34-apart", "IP-openmail-1/header-copy-line-and-end"]
    row("R3", "header lines read while the page moves (2 s): waited for the page at rest, then judged (both pass)",
        all(got.get(l, ("",))[0] == "pass" for l in hd), [(l,) + tuple(got.get(l, ("not run", ""))) for l in hd])
    # R3 and R4: an empty header read on a page at rest
    got, _ = journey_on(TimedCtl(header="rest-empty"))
    st, d = got.get(hd[0], ("not run", ""))
    row("R3+R4", "no header lines on a page at rest: the case FAILs with the rest it read and the app's facts",
        st == "fail" and "at_rest" in d and r4_facts(d), "%s %s" % (st, d))
    # R6 (round 2): the FAIL line of the never-served key ends with the run's last 12 presses, each with its second, its wait, and the
    # app's surface and foot_keys_of after it
    got, j = journey_on(TimedCtl(late="never"))
    st, d = got.get(draft, ("not run", ""))
    pr = presses_in(d)
    row("R6", "a FAIL line carries the run's last 12 presses: second, key, wait, surface and foot_keys_of after it",
        st == "fail" and len(pr) == 12 and all(re.match(PRESS_ENTRY, x) for x in pr) and DRAFT_SIGN in pr[-1], "%s %d presses %s" % (st, len(pr), pr[-3:]))
    # R7 (round 2): the files land 8 s after their ask: each landing case waits for it (within SETTLE_CEILING_S) and prints the seconds
    got, _ = journey_on(TimedCtl(land_after=8.0))
    lands = ["IP-openmail-files/%s-lands-in-the-viewer" % k for _, k in FILE_CASES] + ["IP-openmail-files/try-again-lands-in-the-viewer"]
    secs = {l: re.findall(r"landed after (\d+\.\d) s", got.get(l, ("", ""))[1]) for l in lands}
    row("R7", "files landing 8 s after the ask: every landing case passes and prints the seconds it waited (about 8)",
        all(got.get(l, ("",))[0] == "pass" and secs[l] and float(secs[l][-1]) >= 7.9 for l in lands),
        [(l, got.get(l, ("not run", ""))[0], secs[l]) for l in lands])
    # C6.9 (round 3): an open whose facts disagree FAILs its step's own case with the four facts; the step's later cases are NOT JUDGED
    # naming that case. Form (b) on the done step (s113), form (a) on the preview's third open (s112)
    for step, later in (("IP-openmail-notdone", ("done-mail-key-reads-mark-not-done", "mark-not-done-brings-it-back", "key-reads-mark-done-again",
                                                 "mark-done-files-a-snoozed-mail", "every-press-answered")),
                        ("IP-openmail-preview", ("another-mail-shows-its-top", "another-mail-marks-its-word", "another-mail-word-in-view"))):
        said = {}
        f, u, run = model_run(("%s/%s" % (step, OPEN_CASE),), details=said)
        own = "%s/%s" % (step, OPEN_CASE)
        d = str(said.get(own, ""))
        lat = ["%s/%s" % (step, x) for x in later if "%s/%s" % (step, x) in run]
        bad = [l for l in lat if l not in u or own not in str(said.get(l, ""))]
        row("C6.9", "%s: an open whose facts disagree FAILs %s with surface, stack, foot_keys_of and message; its later cases NOT JUDGED naming it" % (step, OPEN_CASE),
            own in f and all(k in d for k in ("'surface'", "'stack'", "'foot_keys_of'", "'message'")) and lat and not bad,
            "%s %s; later %s" % ("fail" if own in f else "not fail", d[:300], [(l, str(said.get(l))[:120]) for l in bad][:2]))
    # C6.10 (round 3): the marks' task never finishes with the app at rest: FAIL with the facts; the app never at rest: late (not judged)
    m = ModelCtl()
    m.marks_never = True
    got, _ = journey_on(m)
    st, d = got.get("IP-openmail-phrase/phrase-marked", ("not run", ""))
    row("C6.10", "the marks' task never finished on an idle app: phrase-marked FAILs, 'the app is at rest and never finished'",
        st == "fail" and "the app is at rest and never finished" in d, "%s %s" % (st, d[:300]))
    m = ModelCtl()
    m.marks_never, m.busy = True, True
    got, _ = journey_on(m)
    st, d = got.get("IP-openmail-phrase/phrase-marked", ("not run", ""))
    row("C6.10", "the marks' task never finished on an app never at rest: phrase-marked stays NOT JUDGED late",
        st == "unjudged" and d.startswith("not judged: late"), "%s %s" % (st, d[:300]))
    # R5: on one pane the three cases are outside the totals, each on one NOT IN THIS ARRANGEMENT line with the ruling's words
    got, j = journey_on(ModelCtl())
    lines = not_here_lines(j.notes)
    want = sorted(TWO_PANE_ONLY)
    ok = (not (set(got) & set(TWO_PANE_ONLY)) and len(lines) == len(want)
          and all(any(x.startswith("%s %s: " % (NOT_HERE, l)) and TWO_PANE_ONLY[l] in x for x in lines) for l in want))
    row("R5", "one pane: the three cases of kind D are not counted, one NOT IN THIS ARRANGEMENT line each with the ruling's words",
        ok, "counted %s; lines %s" % (sorted(set(got) & set(TWO_PANE_ONLY)), lines))
    # R5's broken copy: the arrangement not served (read as ""): the three cases stay NOT JUDGED, never left out
    got, j = journey_on(ModelCtl(), arrangement="")
    row("R5", "the arrangement unread: the three cases stay NOT JUDGED (counted), no NOT IN THIS ARRANGEMENT line",
        all(got.get(l, ("",))[0] == "unjudged" for l in want) and not not_here_lines(j.notes),
        "%s; lines %s" % ([(l, got.get(l, ("not run", ""))[0]) for l in want], not_here_lines(j.notes)))
    # C9 (unit C9): a found mail that leaves by itself (the stand-in's screen word turns to Mailboxes with no press, on the third read after a
    # result's press) takes the app's record once and the step's failing lines name it; a stand-in that stays takes none
    got, j = journey_on(LeavesCtl())
    recs = getattr(j, "records", {})
    named = [l for l, (st, d) in got.items() if l.startswith("IP-openmail-found/") and st in ("fail", "unjudged") and "| record: " in d]
    _, j2 = journey_on(TimedCtl())
    row("C9", "a found mail left with no press takes the record once and its step's failing lines name it; a mail that stays takes none",
        "IP-openmail-found" in recs and recs["IP-openmail-found"]["path"].endswith(".json") and named and not getattr(j2, "records", {}),
        "records %s; named %s; staying %s" % ({k: v.get("why") for k, v in recs.items()}, named[:3], getattr(j2, "records", {})))
    return out


def raised_run(mutants=()):
    """The journey on the plain phone's stand-in playing the raised-field build (unit C5): the frame serves its search keys, and with the
    keyboard up draws none (the field raised); the search opened again after its way out stands with its field holding the keyboard.
    Returns {label: (state, detail)}."""
    ctl = ModelCtl(mutants)
    ctl.arrangement = "stack"
    ctl.frame_keys = ctl.raised_field = True
    j = Journey(ID, ctl)
    drive(j)
    return {c.label: (c.state, str(c.detail)) for c in j.checks()}


def search_reopen_seen():
    """Unit C5, the self-test's own cases of search_up and fresh_field on the raised-field stand-in:
    (clean) every case that opens the search again (REOPEN_CASES) is judged and passes, its line saying no field key was pressed; every other
            case ends as on the plain stand-in (the same state);
    (each REOPEN_MUTANTS copy) every REOPEN_CASES case ends "not judged: late: the search opened again did not stand up" (never pass).
    Returns (the parts that did not hold, the lines read)."""
    out, lines = [], []
    plain = {}
    pf, pu, prun = model_run(details=plain)
    clean = raised_run()
    for l in REOPEN_CASES:
        st, d = clean.get(l, ("not run", ""))
        lines.append("clean raised %s: %s %s" % (l, st, d[:400]))
        if st != "pass" or REOPEN_HELD not in d:
            out.append("clean: %s %s" % (l, st))
    for l in sorted(set(clean) | prun):
        was = "fail" if l in pf else "unjudged" if l in pu else "pass" if l in prun else "not run"
        now = clean.get(l, ("not run", ""))[0]
        if now != was:
            out.append("clean: %s %s on the raised stand-in, %s on the plain one: %s" % (l, now, was, clean.get(l, ("", ""))[1][:200]))
    for key, label in sorted(REOPEN_MUTANTS.items()):
        got = raised_run((label,))
        for l in REOPEN_CASES:
            st, d = got.get(l, ("not run", ""))
            lines.append("mutant %s %s: %s %s" % (label, l, st, d[:400]))
            if st != "unjudged" or not d.startswith(REOPEN_LATE):
                out.append("%s: %s %s" % (label, l, st))
    return out, lines


def failures_named():
    """The self-test's case: a failed model run gives one 'FAIL' line per failed case, on its own line, with what it wanted and got."""
    r = {"failed": 1, "fail_list": ["X/y: expected ['a'], got ['b'] | state: s"]}
    lines = report_failures(r)
    return lines == ["FAIL X/y: expected ['a'], got ['b'] | state: s"] and report_failures({"failed": 2, "fail_list": ["X/y: e"]})[-1].startswith("FAIL the tally")


def main():
    path = os.path.abspath(__file__)
    if "--selftest" in sys.argv:
        return selftest(path)
    r = run_journey(sys.modules[__name__], path, force_dry="--dry" in sys.argv)
    rows = [l[1:].strip().split(" | ", 1) for l in open(path, encoding="utf-8") if re.match(r"# (J\d+\.\d+|threadphone-[a-z]+|IP-openmail-[a-z0-9-]+)/", l) and " | " in l]
    # Every failed case is named on its OWN line, on stdout, before the table (the 20:38 run: "1 failed" and its FAIL line written to stderr
    # landed glued to a table row, so no result line said FAIL). The lines come from report_failures, which the self-test checks.
    for line in report_failures(r):
        print(line)
    sys.stdout.flush()
    print("MUTANTS (a check is green only after it has been seen red on its mutant)")
    print("| check | mutant |")
    print("|---|---|")
    for k, v in rows:
        print("| %s | %s |" % (k, v))
    sys.stdout.flush()
    own = set(own_mutants(path))
    r["no_mutant"] = [l for l in r["no_mutant"] if not any(l.startswith(o) or o in l for o in own)]
    for line in r["no_mutant"]:
        sys.stderr.write("NO MUTANT %s\n" % line)
    for line in r["stray_mutant"]:
        sys.stderr.write("STRAY MUTANT %s\n" % line)
    # rule R5: the cases not counted in this arrangement, one line each, outside the totals
    for line in not_here_lines(r["notes"]):
        print(line)
    other = [n for n in r["notes"] if n not in not_here_lines(r["notes"])]
    if r["unjudged"] and other:
        sys.stderr.write("%s\n" % other[0])
    sys.stderr.write("%s: %s\n" % (r["verdict"], r["evidence"]))
    print("%d checks, %d failed, %d not judged" % (r["checks"], r["failed"], r["unjudged"]))
    ok = r["failed"] == 0 and r["unjudged"] == 0 and r["checks"] > 0 and not r["no_mutant"] and not r["stray_mutant"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
