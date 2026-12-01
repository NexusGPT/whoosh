"""Every sample thread shows its earlier mails with their senders and first words (the lead's reading of the film a5, 20 Nov: the sample's
second mail, Ton Verheyden's "Re: Clarification points, section 4.2", showed "Message 1 Not downloaded yet" to "Message 4 Not downloaded yet").

DATA (no app): docs/design/fixtures/mac-main-sample.json
  T1 every-thread-written   every row with thread_count above 1, except the open thread's row, has `sample_threads[<row id>]` with exactly
                            thread_count - 1 earlier mails, each with an id, a sender, a day and its first words
SOURCE (no app): Sources/CoreBridge
  T2 engine-serves-them     FixtureCore.threadLocked serves a sample thread (its earlier mails, its row, then the replies), message(messageId:)
                            serves an earlier mail (sampleThreadMessageLocked), its preview path and its known id go through the same entry
DRIVEN (the phone's test copy): for every written thread, its row opened on the phone:
  T3 folded-lines-named     `rows iphone-thread.messages`: every folded line has its sender (never "Message N") and its first words
                            (body_state `preview`, never `not-downloaded`)

THE PHONE'S SAMPLE SEED (lead, 20 Nov: a list where no line carries a tag or a draft hides two drawn elements from the owner):
  T4 phone-seed-source      FixtureCore.seedPlacementsLocked calls seedPhoneSampleLocked under `#if os(iOS)` only (the Mac's sample as before):
                            msg-01 filed under "Suppliers" (fileMessage), one saved draft on msg-12 (draftRows), no new verb
  T5 phone-seed-driven      after `fixture reset` on the phone: msg-01's row lists "Suppliers"; the draft `draft-sample-msg-12` answers its subject

  python3 checks/iphone/lib/samplethreads.py              all five; without a socket T3 is NOT JUDGED
  python3 checks/iphone/lib/samplethreads.py --selftest   T1 and T2 on broken copies, T3 on a stand-in; each red on its mutant
Prints one line per case, then 'N checks, F failed, U not judged'.
"""
# MUT thread-short       | T1 every-thread-written | a written thread one earlier mail short of its thread_count
# MUT engine-skips       | T2 engine-serves-them   | threadLocked no longer serves sample_threads
# MUT lines-unnamed      | T3 folded-lines-named   | the phone shows "Message N" and "Not downloaded yet" (the film a5)
# MUT seed-on-the-mac    | T4 phone-seed-source    | the seed runs on the Mac too (its `#if os(iOS)` removed)
# MUT seed-forgotten     | T5 phone-seed-driven    | the reset leaves msg-01 unlabelled and no draft on msg-12
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "journeys"))
from lib.ctl import Ctl, CouldNotDrive, Unreadable  # noqa: E402

FILE = os.path.join("docs", "design", "fixtures", "mac-main-sample.json")
CORE = os.path.join("Sources", "CoreBridge")
LIST = "iphone-inbox.list"


def load(root):
    with open(os.path.join(root, FILE), encoding="utf-8") as f:
        return json.load(f)


def data_case(fx):
    open_row = fx["messages"][0]["id"] if fx.get("open_thread") else None
    st = fx.get("sample_threads") or {}
    bad = []
    for m in fx["messages"]:
        n = m.get("thread_count") or 1
        if n <= 1 or m["id"] == open_row:
            continue
        mails = (st.get(m["id"]) or {}).get("messages") or []
        whole = [x for x in mails if x.get("id") and x.get("from") and x.get("time") and x.get("first_line")]
        if len(mails) != n - 1 or len(whole) != len(mails):
            bad.append("%s (%s): %d of %d earlier mails written whole" % (m["id"], m["sender"], len(whole), n - 1))
    ids = [x["id"] for t in st.values() for x in t.get("messages", [])]
    if len(ids) != len(set(ids)):
        bad.append("an earlier mail's id is used twice")
    return ("T1 every-thread-written", "PASS" if not bad else "FAIL",
            "every thread row has its earlier mails, each named, dated and with its first words (%d threads)" % len(st) if not bad else "; ".join(bad))


def code(root, name):
    with open(os.path.join(root, CORE, name), encoding="utf-8") as f:
        return "\n".join(l.split("//")[0] for l in f.read().splitlines())


def source_case(root):
    core, prev, file = code(root, "FixtureCore.swift"), code(root, "FixtureCoreThreadPreview.swift"), code(root, "FixtureFile.swift")
    thread = ("let earlier = fx.sample_threads?[threadId]?.messages" in core and "messageIds: earlier.compactMap(\\.id) + [base.id] + sent.map(\\.id))" in core)
    message = "if let sample = sampleThreadMessageLocked(messageId) { return sample }" in core
    known = "sampleThreadEntryLocked(id) != nil" in core
    preview = "if let entry = sampleThreadEntryLocked(id) { return openThreadPreviewLocked(entry.1) }" in prev and "func sampleThreadMessageLocked(" in prev
    decoded = "let sample_threads: [String: SampleThread]?" in file
    ok = thread and message and known and preview and decoded
    return ("T2 engine-serves-them", "PASS" if ok else "FAIL",
            "the thread %s; the earlier mail %s; its id known %s; its preview %s; the file's field decoded %s" % (thread, message, known, preview, decoded))


SEED_DRAFT = "draft-sample-msg-12"


def seed_source_case(root):
    core = code(root, "FixtureCore.swift")
    m = core.find("func seedPlacementsLocked() {")
    body = core[m:core.find("\n    }\n", m)] if m >= 0 else ""
    called = "#if os(iOS)\n        seedPhoneSampleLocked()\n        #endif" in body
    seed = core[core.find("func seedPhoneSampleLocked() {"):]
    seed = seed[:seed.find("\n    }\n")]
    pre = core[:core.find("func seedPhoneSampleLocked() {")]
    guarded = pre.rfind("#if os(iOS)") >= 0 and "#endif" not in pre[pre.rfind("#if os(iOS)"):]   # the function inside its own phone-only block
    label = 'labelRows.first(where: { $0.name == "Suppliers" })' in seed and 'fileMessage("msg-01", under: sup.id, by: .owner)' in seed
    draft = ('let id = "%s"' % SEED_DRAFT) in seed and "draftRows[id] = (m.account, [m.from], [], \"Re: \" + m.subject," in seed and '"msg-12")' in seed
    ok = called and guarded and label and draft
    return ("T4 phone-seed-source", "PASS" if ok else "FAIL",
            "called from the seed and the reset, phone only %s; the function phone only %s; msg-01 under Suppliers %s; the draft on msg-12 %s" % (
                called, guarded, label, draft))


def seed_driven_case(ctl):
    ctl.send("fixture", "reset")
    end, row, subj = time.time() + 5, None, None
    while time.time() < end:
        row = next((r for r in ctl.rows(LIST) if r.get("id") == "msg-01"), None)
        subj = ctl.core("draft/%s/subject" % SEED_DRAFT)
        if row and "Suppliers" in (row.get("labels") or []) and subj:
            break
        time.sleep(0.1)
    ok = bool(row) and "Suppliers" in (row.get("labels") or []) and subj == "Re: Term sheet v2, redlines"
    return ("T5 phone-seed-driven", "PASS" if ok else "FAIL",
            "after a reset: msg-01's labels %s; the seeded draft's subject %r" % (row and row.get("labels"), subj))


def driven_case(ctl, fx):
    st = fx.get("sample_threads") or {}
    bad, seen = [], 0
    for row_id in st:
        ctl.send("fixture", "reset")
        ids = [r.get("id") for r in ctl.rows(LIST)]
        if row_id not in ids:
            bad.append("%s: not in the list" % row_id)
            continue
        ctl.click("%s.row.%d" % (LIST, ids.index(row_id)))
        end = time.time() + 5
        rows = []
        while time.time() < end:
            rows = ctl.rows("iphone-thread.messages")
            if len(rows) > 1:
                break
            time.sleep(0.1)
        folded = [r for r in rows if r.get("folded")]
        seen += len(folded)
        unnamed = [r for r in folded if not r.get("from") or r.get("body_state") != "preview"]
        if len(folded) != len(st[row_id]["messages"]) or unnamed:
            bad.append("%s: %d folded of %d, unnamed or not downloaded %s" % (row_id, len(folded), len(st[row_id]["messages"]),
                                                                             [(r.get("from"), r.get("body_state")) for r in unnamed][:2]))
    try:
        ctl.send("fixture", "reset")
    except Unreadable:
        pass
    return ("T3 folded-lines-named", "PASS" if not bad else "FAIL",
            "%d folded lines in %d threads, each with its sender and first words" % (seen, len(st)) if not bad else "; ".join(bad[:4]))


def report(rows):
    for cid, v, d in rows:
        print("%-26s %-10s %s" % (cid, v, d))
    f = sum(1 for r in rows if r[1] == "FAIL")
    u = sum(1 for r in rows if r[1] == "NOT JUDGED")
    print("%d checks, %d failed, %d not judged" % (len(rows), f, u))
    return 1 if (f or u) else 0


class StandIn:
    """The phone as the engine now serves a sample thread; `lines-unnamed` is the build of the film a5."""
    def __init__(self, fx, mut=None):
        self.fx, self.mut, self.open = fx, mut, None

    def send(self, *a):
        self.open = None
        return {}

    def click(self, ax):
        ids = [m["id"] for m in self.fx["messages"]]
        self.open = ids[int(ax.rsplit(".", 1)[1])]
        return {}

    def core(self, path):
        return None if self.mut == "seed-forgotten" else ("Re: Term sheet v2, redlines" if path == "draft/%s/subject" % SEED_DRAFT else None)

    def rows(self, ax):
        if ax == LIST:
            return [{"id": m["id"], "labels": ["Suppliers"] if m["id"] == "msg-01" and self.mut != "seed-forgotten" else []} for m in self.fx["messages"]]
        mails = (self.fx["sample_threads"].get(self.open) or {}).get("messages", [])
        out = [{"folded": True, "from": "" if self.mut else x["from"], "body_state": "not-downloaded" if self.mut else "preview"} for x in mails]
        return out + [{"folded": False, "from": "x", "body_state": "shown"}]


def selftest():
    fx = load(ROOT)
    bad = 0
    clean = [data_case(fx), source_case(ROOT), driven_case(StandIn(fx), fx), seed_source_case(ROOT), seed_driven_case(StandIn(fx))]
    for cid, v, d in clean:
        print("clean %-24s %s %s" % (cid, v, d[:120]))
        bad += 0 if v == "PASS" else 1
    short = json.loads(json.dumps(fx))
    first = next(iter(short["sample_threads"]))
    short["sample_threads"][first]["messages"].pop()
    red1 = data_case(short)[1] == "FAIL"
    d = tempfile.mkdtemp(prefix="samplethreads-")
    try:
        os.makedirs(os.path.join(d, CORE))
        for n in ("FixtureCore.swift", "FixtureCoreThreadPreview.swift", "FixtureFile.swift"):
            shutil.copy(os.path.join(ROOT, CORE, n), os.path.join(d, CORE, n))
        p = os.path.join(d, CORE, "FixtureCore.swift")
        text = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write(text.replace("let earlier = fx.sample_threads?[threadId]?.messages", "let earlier = Optional<[FixtureFile.ThreadMessage]>.none"))
        red2 = source_case(d)[1] == "FAIL"
        open(p, "w", encoding="utf-8").write(text.replace("        #if os(iOS)\n        seedPhoneSampleLocked()\n        #endif\n", "        seedPhoneSampleLocked()\n"))
        red4 = seed_source_case(d)[1] == "FAIL"
    finally:
        shutil.rmtree(d)
    red3 = driven_case(StandIn(fx, "lines-unnamed"), fx)[1] == "FAIL"
    red5 = seed_driven_case(StandIn(fx, "seed-forgotten"))[1] == "FAIL"
    for name, red in (("thread-short", red1), ("engine-skips", red2), ("lines-unnamed", red3), ("seed-on-the-mac", red4), ("seed-forgotten", red5)):
        print("| %s | %s |" % (name, "RED on its case" if red else "NOT RED"))
        bad += 0 if red else 1
    print("selftest: %s" % ("clean green, each mutant red" if not bad else "%d problem(s)" % bad))
    print("%d checks, %d failed, 0 not judged" % (10, bad))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    fx = load(ROOT)
    rows = [data_case(fx), source_case(ROOT), seed_source_case(ROOT)]
    try:
        c = Ctl().connect()
    except CouldNotDrive as e:
        return report(rows + [("T3 folded-lines-named", "NOT JUDGED", "no app socket: %s" % e), ("T5 phone-seed-driven", "NOT JUDGED", "no app socket")])
    from lib.phonestart import leave_welcome
    leave_welcome(c)
    try:
        rows.append(driven_case(c, fx))
    except Unreadable as e:
        rows.append(("T3 folded-lines-named", "NOT JUDGED", "a read failed: %s" % e))
    try:
        rows.append(seed_driven_case(c))
    except Unreadable as e:
        rows.append(("T5 phone-seed-driven", "NOT JUDGED", "a read failed: %s" % e))
    return report(rows)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
