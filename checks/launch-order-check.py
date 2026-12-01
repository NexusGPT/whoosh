#!/usr/bin/env python3
"""Launch order check (launch-r1): the first frame is set before the core is read, the change subscription starts, the push
client starts and the notch feed attaches. Two judges, one verdict shape.

  python3 checks/launch-order-check.py                  reads the SOURCES (Sources/App/{AppModel,RootView}.swift and every
                                                        call of PushClientMac.start / NotchFeature.attach / CoreChanges.shared.start,
                                                        and (launch-r2) that the message-body web view is built behind BodyWebGate,
                                                        after the first frame)
  python3 checks/launch-order-check.py --trace FILE     reads a launch trace: the `launch-trace <phase> <ms>` lines a rig copy
                                                        writes to stderr (app.out in the run folder) when launched with
                                                        WHOOSH_LAUNCH_TRACE=1 in LAUNCH_ENV; judges the order and prints the phase table
  python3 checks/launch-order-check.py --selftest       the real sources must pass; each mutant (a copy with the order broken) and each
                                                        bad trace must fail on the case it breaks

Prints 'N checks, F failed, U not judged'; exit 1 when F > 0 or U > 0 (a check that could not run is not green).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPMODEL = "Sources/App/AppModel.swift"
ROOTVIEW = "Sources/App/RootView.swift"
MSGBODY = "Sources/Features/MessageBody/MessageBodyView.swift"
LATE = ("settled-refresh-end", "settled-changes-end", "settled-push-end", "settled-notch-end")


def body_of(text, anchor):
    """The brace-balanced body that opens after the first `anchor` in text, or None."""
    i = text.find(anchor)
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        if depth == 0:
            return text[j:k + 1]
    return None


def calls(sources, token):
    """(path, offset) of every call of `token` in the sources, comment lines skipped."""
    hits = []
    for path, text in sources.items():
        for m in re.finditer(re.escape(token), text):
            line_start = text.rfind("\n", 0, m.start()) + 1
            if text[line_start:m.start()].lstrip().startswith("//"):
                continue
            hits.append((path, m.start()))
    return hits


def judge_sources(sources):
    """list of (name, True=pass / False=fail / None=not judged, detail)."""
    out = []
    am, rv = sources.get(APPMODEL), sources.get(ROOTVIEW)
    if am is None or rv is None:
        return [("sources readable", None, "%s or %s not found" % (APPMODEL, ROOTVIEW))]
    init = body_of(am, "private init()")
    settle = body_of(am, "func settle()")
    after = body_of(rv, "static func afterFirstFrame()")
    appear = body_of(rv, ".onAppear")
    if None in (init, settle, after, appear):
        return [("bodies found", None, "init/settle/afterFirstFrame/onAppear not all found")]
    # 1. AppModel.init reads nothing and subscribes to nothing: its only settle() sits on the unit-test line.
    code = [l for l in init.splitlines() if not l.lstrip().startswith("//")]
    bad = [l for l in code if re.search(r"\brefresh\(\)|CoreChanges|PushClientMac|NotchFeature", l)]
    bad += [l for l in code if "settle()" in l and "XCTestConfigurationFilePath" not in l]
    out.append(("AppModel.init draws from an empty model", not bad, "; ".join(l.strip() for l in bad) or "init holds no read, no subscription"))
    # 2. the change subscription starts only inside settle(), after the first read
    subs = calls(sources, "CoreChanges.shared.start(")
    inside = [h for h in subs if h[0] == APPMODEL and settle in am and am.find(settle) <= h[1] <= am.find(settle) + len(settle)]
    out.append(("CoreChanges.start only inside settle()", len(subs) == len(inside) == 1 and am.find("refresh()", am.find(settle)) < am.find("CoreChanges.shared.start(")
                if settle else False, "%d call(s), %d inside settle()" % (len(subs), len(inside))))
    # 3. push and notch start only inside afterFirstFrame()
    for token in ("PushClientMac.start(", "NotchFeature.attach("):
        hits = calls(sources, token)
        inside = [h for h in hits if h[0] == ROOTVIEW and rv.find(after) <= h[1] <= rv.find(after) + len(after)]
        out.append(("%s only inside afterFirstFrame()" % token.rstrip("("), len(hits) == len(inside) >= 1, "%d call(s), %d inside afterFirstFrame()" % (len(hits), len(inside))))
    # 4. onAppear order: firstFrameMs set, then settle(), then afterFirstFrame() one turn later; no push/notch call before
    ff = appear.find("firstFrameMs = LaunchClock")
    st = appear.find("model.settle()")
    af = appear.find("AppLaunch.afterFirstFrame()")
    ordered = 0 <= ff < st < af
    out.append(("onAppear: firstFrameMs, then settle(), then afterFirstFrame()", ordered, "offsets firstFrameMs=%d settle=%d afterFirstFrame=%d" % (ff, st, af)))
    nested = af >= 0 and appear[:af].count("DispatchQueue.main.async") >= 2
    out.append(("afterFirstFrame() runs a main-queue turn after the first-frame turn", nested, "%d DispatchQueue.main.async before it (needs 2)" % appear[:af].count("DispatchQueue.main.async") if af >= 0 else "call not found"))
    out.append(judge_webview(sources))
    out += judge_phone_first(sources)
    out += judge_a2(sources)
    out += judge_a3(sources)
    return out


PHONEROWS = "Sources/App/PhoneFirstRows.swift"
PHONELOG = "Sources/Features/PhoneFrame/PhoneActLog.swift"
# Unit A1: sha256 of AppModel.refresh()'s body on build a5536493e (the Mac's refresh; _captures/first-rows/a1-base-refresh-sha.txt). The body
# with its `#if os(iOS)` blocks taken out must stay this, byte for byte (A1.7).
MAC_REFRESH_SHA = "a8d90dbad3ddc366e9cfd9d66a5bec40d21ad77b82e61a0fd3853ebebb801d42"
IOS_BLOCK = re.compile(r"[ \t]*#if os\(iOS\)\n.*?#endif\n", re.S)


def ios_part(body):
    """The text of a body's `#if os(iOS)` branches (up to their #else or #endif)."""
    return "\n".join(re.findall(r"#if os\(iOS\)\n(.*?)(?:#else|#endif)", body or "", re.S))


def judge_phone_first(sources):
    """Unit A1 (the lead's order of 27 Nov; the owner's phone: list=2940, one main turn of 2,720 ms reading the store): the phone draws its
    list from the rows it kept at its last run, at the root's first appearance, and reads the store in a background job, one read at a time,
    a change that lands during a read asking exactly one more. The Mac's refresh() is unchanged. Returns a list of (name, verdict, detail)."""
    import hashlib
    am, rv = sources.get(APPMODEL, ""), sources.get(ROOTVIEW, "")
    pr, lg = sources.get(PHONEROWS, ""), sources.get(PHONELOG, "")
    out = []
    settle_ios = ios_part(body_of(am, "func settle()"))
    first = [l for l in settle_ios.splitlines() if ("refresh()" in l or "refreshNow()" in l) and "XCTestConfigurationFilePath" not in l]
    out.append(("A1 phone: the first read is the background job's", "PhoneFirstRows.start(self)" in settle_ios and not first,
                "settle()'s phone branch: %s" % ("PhoneFirstRows.start(self), refresh() only for a unit test" if "PhoneFirstRows.start(self)" in settle_ios and not first
                                                 else "no job, or a store read on the main thread: %r" % [l.strip() for l in first])))
    appear_ios = ios_part(body_of(rv, ".onAppear"))
    out.append(("A1 phone: kept rows drawn at the root's first appearance", "PhoneFirstRows.drawKept(model)" in appear_ios,
                "RootView onAppear's phone lines %s PhoneFirstRows.drawKept(model)" % ("call" if "PhoneFirstRows.drawKept(model)" in appear_ios else "do not call")))
    ask, landed = body_of(pr, "static func ask(_ m: AppModel") or "", body_of(pr, "private static func landCounts(") or ""
    job = body_of(ask, "reads.async") or ""
    reads_in_job = all(r in job for r in ("core.inboxRows(", "core.counts()", "core.accounts()"))
    prc = "\n".join(l for l in pr.splitlines() if not l.lstrip().startswith("//"))   # the doc comments name the reads
    reads_elsewhere = sum(prc.count(r) for r in ("core.inboxRows(", "core.counts()", "core.accounts()")) - sum(job.count(r) for r in ("core.inboxRows(", "core.counts()", "core.accounts()"))
    out.append(("A1 phone: the store's three reads only inside the job's queue", pr.startswith("#if os(iOS)") and reads_in_job and reads_elsewhere == 0,
                "phone-only file %r; the three reads in reads.async %r; reads outside it %d" % (pr.startswith("#if os(iOS)"), reads_in_job, reads_elsewhere)))
    one = (ask.find("if running { again = true; return }") >= 0 and ask.find("if running { again = true; return }") < ask.find("reads.async")
           and "running = false" in landed and "if again { ask(" in landed
           and "CoreChanges.shared.refresh = { PhoneFirstRows.ask(AppModel.shared) }" in (body_of(pr, "static func start(_ m: AppModel)") or ""))
    out.append(("A1 phone: one read at a time, a change during it asks one more", one,
                "the core's changes go through ask(); a read running takes `again` and nothing else; the landing asks once more" if one else "a read per change, or the core's changes not routed"))
    kept = (body_of(pr, "static func drawKept(_ m: AppModel)") or "")
    keep_ok = ("dataDir.appendingPathComponent(" in pr and "kept.version == version, kept.scope == m.phoneScope" in kept
               and "writes.async {" in (body_of(pr, "static func write(_ m: AppModel)") or "")
               and not re.search(r"\bemit\(|\bprint\(|NSLog\(|os_log\(|Logger\(", pr))
    out.append(("A1 phone: the kept file beside the store, its scope and version, written off the main thread, never logged", keep_ok,
                "in the store's folder, scope and version checked, written on the writes queue, no log call" if keep_ok else "a rule of A1.1 or A1.5 missing"))
    mac = IOS_BLOCK.sub("", body_of(am, "public func refresh()") or "")
    sha = hashlib.sha256(mac.encode()).hexdigest()
    out.append(("A1 phone: the Mac's refresh() byte for byte", sha == MAC_REFRESH_SHA, "sha256 of refresh() without its iOS lines %s" % sha[:12]))
    ws = body_of(lg, "private static func writeStart(") or ""
    facts = ("rows=\\(startRows) kept=\\(startKept) kc=\\(startKeptCounts) fresh=\\(startFresh) " in ws and '"start_kept": ' in lg
             and '"start_fresh_ms": ' in lg and '"start_kept_counts": ' in lg)
    out.append(("A1 phone: the start line says kept=, kc= and fresh=", facts, "the line and the served fields %s" % ("hold both" if facts else "miss one")))
    # Round 1 (A1r1.1): the kept file holds the counts (version 2) and drawKept assigns them with the rows
    take = body_of(am, "func takeKept(") or ""
    kc = ("static let version = 3" in pr and "var counts: KeptCounts?" in pr and "counts: kept.counts?.value" in kept
          and "if let keptCounts { counts = keptCounts }" in take)
    out.append(("A1r1 phone: the kept counts drawn with the rows", kc,
                "version 2, the file's counts handed to takeKept and assigned there" if kc else "the counts not kept, not handed over or not assigned"))
    # A1r1.2: the rows land before the counts are read; one read at a time over both landings
    lr = body_of(pr, "private static func landRows(") or ""
    first = (0 <= job.find("landRows(") < job.find("core.counts()") and "running = false" not in lr and "m.takeRows(" in lr
             and "PhoneActLog.markFresh()" in lr)
    out.append(("A1r1 phone: the rows land before the counts are read", first,
                "landRows (fresh=) before core.counts() in the job; the job ends at the counts' landing" if first else "the rows wait for the counts"))
    # A1r1.3: more rows go through the job
    more = ios_part(body_of(am, "public func wantMoreRows()"))
    mr = "PhoneFirstRows.ask(self)" in more and "refresh()" not in more
    out.append(("A1r1 phone: more rows through the job", mr, "wantMoreRows' phone branch asks the job" if mr else "wantMoreRows reads the store on the main thread"))
    return out


INBOXSCREEN = "Sources/Features/InboxPhone/InboxPhoneScreen.swift"
DUOACTS = "Sources/Features/DuoPanes/DuoPanesActs.swift"
THREADSTATE = "Sources/Features/ThreadPhone/ThreadPhoneState.swift"
THREADACTS = "Sources/Features/ThreadPhone/ThreadPhoneActions.swift"
VERBS = "Sources/ControlSocket/Verbs.swift"
QRCARDS = "Sources/Features/QuickReply/QuickReplyThreadCards.swift"
# Unit A2.1: the only callers of the synchronous read on the phone, and how many calls each holds (perform's two lines and settle's
# unit-test line in AppModel; the four that need the landing)
REFRESH_NOW = {APPMODEL: 1, "Sources/App/PhoneRouter.swift": 2, "Sources/Features/PeoplePhone/PhoneMailDoor.swift": 1,
               "Sources/Features/SearchPhone/SearchPhoneDomain.swift": 1, "Sources/ControlSocket/FixtureVerbs.swift": 1}


def without_else(body):
    """A body with each `#else ... #endif` branch taken out (what the phone compiles of an `#if os(iOS)` pair)."""
    return re.sub(r"#else\n.*?#endif", "#endif", body or "", flags=re.S)


def judge_a2(sources):
    """Unit A2 (the lead's order of 27 Nov 10:2x; the owner): on the phone refresh() asks the job, a scope's
    last page draws at once, a landing of another scope is dropped, the inbox body reads no store, a test copy's verb waits for the job."""
    am, pr = sources.get(APPMODEL, ""), sources.get(PHONEROWS, "")
    out = []
    ref = ios_part(body_of(am, "public func refresh()"))
    calls_now = {}
    for path, text in sources.items():
        for line in text.splitlines():
            s = line.strip()
            if "refreshNow()" in s and not s.startswith("//") and "func refreshNow()" not in s:
                calls_now[path] = calls_now.get(path, 0) + 1
    asks = "if !PhoneFirstRows.now { PhoneFirstRows.ask(self); return }" in ref
    out.append(("A2 phone: refresh() asks the job; the synchronous read only where the landing is needed", asks and calls_now == REFRESH_NOW,
                "refresh()'s phone path asks the job %r; refreshNow() callers %r" % (asks, calls_now)))
    scope = body_of(am, "func phoneEnterScope()") or ""
    ask = body_of(pr, "static func ask(_ m: AppModel") or ""
    content = body_of(sources.get(INBOXSCREEN, ""), "private func content(") or ""
    own = ("let page = PhoneFirstRows.page(for: scope)" in scope and "let next = page ?? []" in scope and "rows = next" in scope
           and 0 <= ask.find("m.phoneEnterScope()") < ask.find("if running")
           and 0 <= content.find("} else if !rowsKnown {") < content.find("} else if noAccount {"))
    out.append(("A2 phone: a scope change draws its own kept page, never the old rows, and no empty words before its first landing", own,
                "the scope's page or nothing, entered before the job's guard; the ground before noAccount's words" if own else "a rule of A2.2 missing"))
    land = body_of(pr, "private static func landRows(") or ""
    drop = "if asked == gen, scope == m.phoneScope { m.takeRows(" in land and "keep(scope, rows, accounts)" in land
    out.append(("A2 phone: a landing of another scope is dropped", drop,
                "assigned only under its own scope, kept for it" if drop else "a landing assigned whatever the scope"))
    body = without_else(body_of(sources.get(INBOXSCREEN, ""), "public var body: some View") or "")
    job = body_of(ask, "reads.async") or ""
    states = ios_part(body_of(sources.get(INBOXSCREEN, ""), "private var phoneStates: [SyncState]"))
    quiet = (".core." not in body and "let states = phoneStates" in body and "return PhoneListFacts.shared.syncStates" in states
             and "core.syncStates()" in job)
    out.append(("A2 phone: the inbox screen's body reads no store", quiet,
                "syncStates read by the job, kept for the body" if quiet else "the body reads the store"))
    boot = ios_part(body_of(sources.get(VERBS, ""), "public static func startOnce()"))
    waits = (0 <= boot.find("PhoneJobIdle.shared.wait(seconds: 5)") < boot.find("DispatchQueue.main.sync")
             and "final class PhoneJobIdle" in pr and "NSCondition()" in pr)
    out.append(("A2 phone: a verb waits for the job's idle", waits, "the server's thread waits (5 s) before the main turn" if waits else "a verb runs while the job reads"))
    lg = sources.get(PHONELOG, "")
    facts = all('"%s": ' % k in lg for k in ("job_reads", "main_reads", "scope_kept", "job_idle"))
    out.append(("A2 phone: the facts job_reads, main_reads, scope_kept, job_idle", facts, "served" if facts else "a fact missing"))
    cards = "PhoneFirstRows.ask(app, landed: {" in ios_part(sources.get(QRCARDS, "")) and "for f in waiting { f() }" in land
    out.append(("A2 phone: the outbox stream asks the job and reveals at the landing", cards, "a landing callback" if cards else "a refresh on the main thread"))
    # Round 1 (A2r1.1): the job's read takes the test-only delay as perform does (PhoneRigDelay, --rig-act-delay-ms in a test copy)
    held = 0 <= job.find("PhoneRigDelay.wait()") < job.find("core.accounts()")
    out.append(("A2r1 phone: the job's read takes the test-only delay", held, "PhoneRigDelay.wait() before the reads" if held else "the job never waits"))
    # A2r1.2: the start says where the first drawn lines came from and when an empty block was first drawn
    ws = body_of(lg, "private static func writeStart(") or ""
    ml = body_of(lg, "static func markList(rows: Int)") or ""
    dk = body_of(pr, "static func drawKept(_ m: AppModel)") or ""
    scr = sources.get(INBOXSCREEN, "")
    said = ("fresh=\\(startFresh) rows_from=\\(startRowsFrom) empty_ms=\\(startEmpty) arr=" in ws and '"start_rows_from": ' in lg
            and '"start_empty_ms": ' in lg and "startRowsFrom = rowsSource" in ml and 'PhoneActLog.rowsSource = "kept"' in dk
            and 'PhoneActLog.rowsSource = "fresh"' in land and "private(set) static var startEmpty = -1" in lg
            and scr.count("PhoneEmpty(") == scr.count(".onAppear { PhoneActLog.markEmpty() }") > 0)
    out.append(("A2r1 phone: the start says rows_from and empty_ms", said,
                "the line and the served fields; kept or fresh at the list's mark; every inbox empty block marks its first drawing" if said else "a rule of A2r1.2 missing"))
    # A2r1.3: a change inside the write gap schedules ONE write for the gap's end
    sh = body_of(pr, "static func shown(_ m: AppModel)") or ""
    later = ("} else if !writeScheduled {" in sh and "writeScheduled = true" in sh and "DispatchQueue.main.asyncAfter(deadline:" in sh
             and "writeScheduled = false" in sh)
    # Round 2 (A2r2.1): on two panes and the upright split a mail is not judged gone while its list has not answered
    duo = sources.get(DUOACTS, "")
    gone = ios_part(body_of(duo, "static func mailGone(_ m: AppModel)"))
    noacc = ios_part(body_of(duo, "static func mailWithNoAccount(_ m: AppModel)"))
    known = "guard PhoneListFacts.shared.rowsKnown else { return false }"
    out.append(("A2r2 phone: a mail is not judged gone while its list is not known", known in gone,
                "mailGone waits for the scope's first landing" if known in gone else "a mail dropped beside a list that has not answered"))
    # A2r2.3: the other act taken on a list that has not answered: a mail dropped while the accounts are not read yet
    out.append(("A2r2 phone: a mail is not dropped for no account while the list is not known", known in noacc,
                "mailWithNoAccount waits for the first landing" if known in noacc else "the mail dropped before the accounts were read"))
    # A2r2.2: the open mail stays drawn meanwhile
    th = body_of(sources.get(THREADSTATE, ""), "func thread(_ m: AppModel) -> ReaderThread?") or ""
    kept_th = "if !PhoneListFacts.shared.rowsKnown, let h = held, h.messageId == id { return h }" in ios_part(th)
    out.append(("A2r2 phone: the open mail stays drawn while its list is not known", kept_th,
                "the thread last drawn answers until the rows are known" if kept_th else "This message is not here beside a list that has not answered"))
    out.append(("A2r1 phone: a change inside the write gap is written at its end", later,
                "one write scheduled for the gap's end" if later else "a change inside the gap waits for the next change"))
    return out


def judge_webview(sources):
    """launch-r2, the one rule: the message-body web view is not built in the first layout. The only `BodyWebView(` call sits behind
    `if gate.isOpen`, the gate starts closed, the first body view arms it in onAppear, and it opens two main-queue turns later (so after
    the one turn that stamps firstFrameMs). Returns one (name, verdict, detail)."""
    name = "message-body web view is built after the first frame"
    t = sources.get(MSGBODY)
    if t is None:
        return (name, None, "%s not found" % MSGBODY)
    body, arm = body_of(t, "public var body: some View"), body_of(t, "func arm()")
    if body is None or arm is None or "final class BodyWebGate" not in t:
        return (name, None, "MessageBodyView.body, BodyWebGate or arm() not found")
    problems = []
    call, guard = body.find("BodyWebView("), re.search(r"if\s+gate\.isOpen\s*\{", body)
    if call < 0 or guard is None or guard.start() > call:
        problems.append("BodyWebView( is not behind `if gate.isOpen`")
    if len(calls(sources, "BodyWebView(")) != 1:
        problems.append("%d BodyWebView( calls (needs exactly 1)" % len(calls(sources, "BodyWebView(")))
    if not re.search(r"private\(set\) var isOpen = false", t):
        problems.append("the gate does not start closed")
    if not re.search(r"\.onAppear\s*\{[^}]*gate\.arm\(\)", body):
        problems.append("onAppear does not arm the gate")
    if arm.count("DispatchQueue.main.async") < 2 or "isOpen = true" not in arm:
        problems.append("the gate opens after %d main-queue turn(s) (needs 2)" % arm.count("DispatchQueue.main.async"))
    return (name, not problems, "; ".join(problems) or "web view behind the gate; gate closed at start, armed in onAppear, opens two turns later")


def parse_trace(text):
    ph = {}
    for line in text.splitlines():
        m = re.match(r"launch-trace (\S+) ([0-9.]+)\s*$", line.strip())
        if m and m.group(1) not in ph:
            ph[m.group(1)] = float(m.group(2))
    return ph


def judge_trace(text):
    ph = parse_trace(text)
    if "first-frame" not in ph:
        return [("trace holds first-frame", None, "no `launch-trace first-frame` line: launched without WHOOSH_LAUNCH_TRACE=1, or an old build")], ph
    out = []
    for p in LATE:
        if p not in ph:
            out.append(("%s after first-frame" % p, None, "phase missing from the trace"))
        else:
            out.append(("%s after first-frame" % p, ph[p] >= ph["first-frame"], "%s=%.1f ms, first-frame=%.1f ms" % (p, ph[p], ph["first-frame"])))
    if "settled-push-end" in ph and "settled-notch-end" in ph and "settled-refresh-end" in ph:
        out.append(("push and notch after the first read", ph["settled-push-end"] >= ph["settled-refresh-end"] and ph["settled-notch-end"] >= ph["settled-push-end"], "refresh<push<notch"))
    if "first-appear" in ph:
        out.append(("first-appear before first-frame", ph["first-appear"] <= ph["first-frame"], "%.1f <= %.1f" % (ph["first-appear"], ph["first-frame"])))
    return out, ph


def phase_table(ph):
    order = ["corehost-begin", "corehost-end", "appmodel-init-end", "first-appear", "control-socket-end", "first-frame"] + list(LATE)
    rows, prev = [], 0.0
    for p in sorted((p for p in ph), key=lambda p: ph[p]):
        rows.append("%-24s %9.1f ms   +%.1f" % (p, ph[p], ph[p] - prev)); prev = ph[p]
    return rows


def judge_a3(sources):
    """Unit A3 (the lead's order of 27 Nov 12:3x; the owner): on the
    phone an act reads nothing after its command on the main thread; its effect is drawn in its own turn from the row alone; the store's truth
    lands after (a read begun before the act is dropped); a refusal draws nothing; the open mail's leave reads the act, never the rows."""
    am, pr, lg = sources.get(APPMODEL, ""), sources.get(PHONEROWS, ""), sources.get(PHONELOG, "")
    out = []
    perf = body_of(am, "public func perform(_ command: Command) -> Bool") or ""
    ios = re.findall(r"#if os\(iOS\)\n(.*?)#else", perf, re.S)
    went = "PhoneFirstRows.acted(self, effect: PhoneActEffect.rows(after: command, in: rows, list: phoneActList))"   # A3r1.1: the list's own parts
    refused = "PhoneFirstRows.acted(self, effect: nil)"
    # A3.1: no synchronous read in perform's phone lines; the Mac's two refresh() lines stay
    none = len(ios) == 2 and not any("refreshNow()" in b for b in ios) and perf.count("#else\n            refresh()\n            #endif") == 1 \
        and perf.count("#else\n        refresh()\n        #endif") == 1
    out.append(("A3 phone: an act reads nothing after its command on the main thread", none,
                "perform's two phone lines ask the job" if none else "perform still reads the store (refreshNow) on the main thread"))
    # A3.2: the effect drawn from the row alone when the command went through, by one pure function
    fn = body_of(am, "static func rows(after command: Command, in rows: [InboxRow], list: PhoneActList) -> [InboxRow]?") or ""
    # A3r1.1: the label leaves the drawn commands (the two engines file a built-in label differently: nil, the landing draws it)
    drawn = (len(ios) == 2 and went in ios[0] and "enum PhoneActEffect" in am
             and all(k in fn for k in ("case .archive(let ids), .markSpam(let ids)", "case .snooze(let ids, _)", "case .deleteMessage(let id)",
                                        "case .markRead(let ids, let read)", "case .openThread(let thread)", "case .pin(let id, let pinned)",
                                        "case .moveToAccount(let ids, let account)", "default:\n            return nil"))
             and "self." not in fn and ".core" not in fn and "AppModel" not in fn)
    out.append(("A3 phone: the act's effect drawn in its turn from the row, by one pure function", drawn,
                "archive, snooze, spam leave; read, pin, label, account turn their mark; the rest waits" if drawn else "a rule of A3.2 missing"))
    acted = body_of(pr, "static func acted(_ m: AppModel, effect: [InboxRow]?)") or ""
    # A3r1.1, A3r1.4: the effect knows its list: a saved search and every mailbox of Mailboxes keep or gain mail by their own rule, so a
    # leaving command draws nothing there (the Rust store's Archive, All Mail and Pinned keep an archived mail: reads.rs:57-72,
    # realcore.rs:454, read.rs:375-379); a label draws nothing (the engines differ); open marks one row only when one row holds the thread
    known = ("if list.smartFolderId != nil { return nil }" in fn and "let tabList = list.mailbox == nil" in fn
             and fn.count("guard tabList else { return nil }") >= 4 and "case .label" not in fn
             and "guard hit.count == 1 else { return nil }" in fn and "if list.mailbox == .pinned { return nil }" in fn
             and "struct PhoneActList" in am and "var phoneActList: PhoneActList" in am)
    out.append(("A3r1 phone: the effect knows its list; a list that keeps the mail draws nothing", known,
                "a leaving command draws only in a tab's list; a saved search and the mailboxes wait for the landing" if known
                else "an act drawn as leaving in a list that keeps the mail"))
    # A3.3: a job's read begun before the act is dropped, and the job is asked after it
    landed = 0 <= acted.find("gen &+= 1") < acted.find("ask(m)") and "if let effect { m.drawActEffect(effect)" in acted
    draw = body_of(am, "func drawActEffect(_ next: [InboxRow])") or ""
    landed = landed and "guard next != rows else { return }" in draw
    out.append(("A3 phone: the store's truth lands after; a read begun before the act is dropped", landed,
                "the counter moves at each act, the job asked after it, an equal drawing writes nothing" if landed else "a landing begun before the act may be assigned"))
    # A3.4: a refusal draws nothing
    nothing = len(ios) == 2 and refused in ios[1] and "PhoneActEffect" not in ios[1]
    out.append(("A3 phone: a refusal draws nothing and asks the job", nothing,
                "the refusal's line draws no effect" if nothing else "an effect drawn on a refusal"))
    # A3.5: the open mail's Done and Snooze read the act's outcome, never the rows
    leave = body_of(sources.get(THREADACTS, ""), "public func leave(_ action: SwipeAction, _ m: AppModel) -> Bool") or ""
    reads_act = "if inbox.failure != nil {" in leave and "m.rows.contains(" not in leave
    out.append(("A3 phone: the open mail's leave reads the act, never the rows", reads_act,
                "the inbox act's refusal decides" if reads_act else "the refusal read from the rows"))
    # A3.7: the facts
    facts = all('"%s": ' % k in lg for k in ("act_effects", "act_waits"))
    out.append(("A3 phone: the facts act_effects and act_waits", facts, "served" if facts else "a fact missing"))
    return out


def report(name, results):
    bad = [r for r in results if r[1] is False]
    nj = [r for r in results if r[1] is None]
    for n, v, d in results:
        print("%s: %-62s %s  (%s)" % (name, n, {True: "ok", False: "FAIL", None: "NOT JUDGED"}[v], d))
    print("%d checks, %d failed, %d not judged" % (len(results), len(bad), len(nj)))
    return 1 if bad or nj or not results else 0


def read_sources(root):
    out = {}
    for d, _, fs in os.walk(os.path.join(root, "Sources")):
        for f in fs:
            if f.endswith(".swift"):
                p = os.path.join(d, f)
                try:
                    out[os.path.relpath(p, root)] = open(p, encoding="utf-8").read()
                except OSError:
                    pass
    return out


GOOD_TRACE = """launch-trace corehost-begin 1200.0
launch-trace corehost-end 1300.0
launch-trace appmodel-init-end 1301.0
launch-trace first-appear 1500.0
launch-trace control-socket-end 1502.0
launch-trace first-frame 1510.0
launch-trace settled-refresh-end 1515.0
launch-trace settled-changes-end 1516.0
launch-trace settled-push-end 1530.0
launch-trace settled-notch-end 1540.0
"""


def selftest():
    src = read_sources(ROOT)
    cases = []   # (name, results, want_fail_substring or None)
    cases.append(("real sources", judge_sources(src), None))
    rv, am = src.get(ROOTVIEW, ""), src.get(APPMODEL, "")
    # mutant 1: the push client and the notch start first, in the first appearance (the order this lane removed)
    m1 = dict(src)
    m1[ROOTVIEW] = rv.replace('            LaunchClock.trace("first-appear")', '            LaunchClock.trace("first-appear")\n            AppLaunch.afterFirstFrame()', 1)
    cases.append(("mutant: afterFirstFrame called in the first appearance", judge_sources(m1), "onAppear: firstFrameMs"))
    # mutant 2: the push client started from AppModel.init
    m2 = dict(src)
    m2[APPMODEL] = am.replace('        LaunchClock.trace("appmodel-init-end")', '        _ = PushClientMac.start(core: host.core)\n        LaunchClock.trace("appmodel-init-end")', 1)
    cases.append(("mutant: PushClientMac.start in AppModel.init", judge_sources(m2), "PushClientMac.start only inside"))
    # mutant 3: the first read and the subscription back in init
    m3 = dict(src)
    m3[APPMODEL] = am.replace('        LaunchClock.trace("appmodel-init-end")', '        refresh()\n        CoreChanges.shared.start(core: host.core)\n        LaunchClock.trace("appmodel-init-end")', 1)
    cases.append(("mutant: refresh and CoreChanges.start in AppModel.init", judge_sources(m3), "AppModel.init draws"))
    # mutant 4: the notch attach in the same turn as the first frame (one turn too early)
    m4 = dict(src)
    m4[ROOTVIEW] = rv.replace("DispatchQueue.main.async { AppLaunch.afterFirstFrame() }", "AppLaunch.afterFirstFrame()", 1)
    cases.append(("mutant: afterFirstFrame in the first-frame turn", judge_sources(m4), "a main-queue turn after"))
    # launch-r2 mutants: the web view back in the first layout, a gate born open, no arm, a gate that opens in one turn
    bv = src.get(MSGBODY, "")
    for label, old, new in [("web view not behind the gate", "if gate.isOpen {", "if true {"),
                            ("gate born open", "private(set) var isOpen = false", "private(set) var isOpen = true"),
                            ("onAppear does not arm", "fadeIn(); gate.arm() }", "fadeIn() }"),
                            ("gate opens in one turn", 'DispatchQueue.main.async { DispatchQueue.main.async { self.isOpen = true; LaunchClock.mark("body-web-gate-open") } }',
                             'DispatchQueue.main.async { self.isOpen = true; LaunchClock.mark("body-web-gate-open") }')]:
        mw = dict(src)
        mw[MSGBODY] = bv.replace(old, new, 1)
        cases.append(("mutant: " + label, judge_sources(mw), "web view is built after the first frame" if old in bv else "MUTANT DID NOT APPLY"))
    # unit A1's broken copies: today's form (a store read on the main thread before the first frame), a job that queues a read per change,
    # the reads on the main thread, the Mac's refresh() moved
    pr = src.get(PHONEROWS, "")
    for label, path, old, new, want in [
            ("the phone's first read on the main thread (today's code)", APPMODEL, "{ refreshNow() } else { PhoneFirstRows.start(self) }", "{ refreshNow() } else { refresh() }",
             "A1 phone: the first read is the background job's"),
            ("a job that queues a read per change", PHONEROWS, "        if running { again = true; return }\n", "",
             "A1 phone: one read at a time"),
            ("the job's reads on the main thread", PHONEROWS, "        reads.async {\n            PhoneRigDelay.wait()", "        PhoneRigDelay.wait()",
             "A1 phone: the store's three reads only inside the job's queue"),
            ("the Mac's refresh() gains a line", APPMODEL, "        var changed = false\n", "        var changed = false\n        _ = rowBudget\n",
             "A1 phone: the Mac's refresh() byte for byte"),
            ("the kept counts not assigned", PHONEROWS, "counts: kept.counts?.value", "counts: nil", "A1r1 phone: the kept counts drawn with the rows"),
            ("the rows land after the counts' read", PHONEROWS,
             "            DispatchQueue.main.async { MainActor.assumeIsolated { landRows(rows, accounts, states, asked, scope) } }\n            let counts = core.counts()\n",
             "            let counts = core.counts()\n            DispatchQueue.main.async { MainActor.assumeIsolated { landRows(rows, accounts, states, asked, scope) } }\n",
             "A1r1 phone: the rows land before the counts are read"),
            ("refresh()'s phone path reads the store", APPMODEL, "if !PhoneFirstRows.now { PhoneFirstRows.ask(self); return }", "",
             "A2 phone: refresh() asks the job"),
            ("a scope change keeps the old rows", APPMODEL, "let next = page ?? []", "let next = page ?? rows", "A2 phone: a scope change draws its own kept page"),
            ("a landing of another scope assigned", PHONEROWS, "if asked == gen, scope == m.phoneScope { m.takeRows(", "if asked == gen { m.takeRows(",
             "A2 phone: a landing of another scope is dropped"),
            ("a store read in the inbox screen's body", INBOXSCREEN, "let states = phoneStates", "let states = m.core.syncStates()",
             "A2 phone: the inbox screen's body reads no store"),
            ("a verb started while the job reads", VERBS, "        if let words = PhoneJobIdle.shared.wait(seconds: 5) { return ControlReply.fail(words) }\n", "",
             "A2 phone: a verb waits for the job's idle"),
            ("the job never takes the test-only delay", PHONEROWS, "            PhoneRigDelay.wait()   // unit A2r1.1", "            _ = 0",
             "A2r1 phone: the job's read takes the test-only delay"),
            ("a kept start says nothing of the kept rows", PHONEROWS, '        PhoneActLog.rowsSource = "kept"\n', "",
             "A2r1 phone: the start says rows_from and empty_ms"),
            ("a change inside the write gap left unwritten", PHONEROWS, "        } else if !writeScheduled {", "        } else if false {",
             "A2r1 phone: a change inside the write gap is written at its end"),
            ("a mail judged gone beside a list not known", DUOACTS,
             "        guard PhoneListFacts.shared.rowsKnown else { return false }   // unit A2r2.1", "        _ = 0   // unit A2r2.1",
             "A2r2 phone: a mail is not judged gone while its list is not known"),
            ("a mail dropped for no account before the list is known", DUOACTS,
             "        guard PhoneListFacts.shared.rowsKnown else { return false }   // unit A2r2.3", "        _ = 0   // unit A2r2.3",
             "A2r2 phone: a mail is not dropped for no account while the list is not known"),
            ("the open mail not drawn while the list is not known", THREADSTATE,
             "if !PhoneListFacts.shared.rowsKnown, let h = held, h.messageId == id { return h }", "_ = 0",
             "A2r2 phone: the open mail stays drawn while its list is not known"),
            ("a refreshNow() in perform", APPMODEL, "PhoneFirstRows.acted(self, effect: nil)   // unit A3.4", "refreshNow()   // unit A3.4",
             "A3 phone: an act reads nothing after its command"),
            ("archive drawn as nothing", APPMODEL, "        case .archive(let ids), .markSpam(let ids):\n", "        case .markSpam(let ids):\n",
             "A3 phone: the act's effect drawn in its turn"),
            ("an effect drawn on a refusal", APPMODEL, "PhoneFirstRows.acted(self, effect: nil)   // unit A3.4",
             "PhoneFirstRows.acted(self, effect: PhoneActEffect.rows(after: command, in: rows, list: phoneActList))   // unit A3.4",
             "A3 phone: a refusal draws nothing"),
            ("an archive drawn as leaving in a list that keeps the mail", APPMODEL, "        case .archive(let ids), .markSpam(let ids):\n            guard tabList else { return nil }\n",
             "        case .archive(let ids), .markSpam(let ids):\n", "A3r1 phone: the effect knows its list"),
            ("a landing begun before the act assigned", PHONEROWS, "        gen &+= 1   // unit A3.3", "        _ = 0   // unit A3.3",
             "A3 phone: the store's truth lands after"),
            ("the refusal read from the rows", THREADACTS, "if inbox.failure != nil {", "if m.rows.contains(where: { $0.messageId == id }) || inbox.failure != nil {",
             "A3 phone: the open mail's leave reads the act"),
            ("no act_waits served", PHONELOG, '"act_waits": ', '"act_waited": ', "A3 phone: the facts act_effects and act_waits"),
            ("wantMoreRows reads on the main thread", APPMODEL, "        #if os(iOS)\n        PhoneFirstRows.ask(self)   // A1r1.3", "        #if os(iOS)\n        refresh()   // A1r1.3",
             "A1r1 phone: more rows through the job")]:
        mp = dict(src)
        base = src.get(path, "")
        mp[path] = base.replace(old, new, 1)
        cases.append(("mutant: " + label, judge_sources(mp), want if old in base else "MUTANT DID NOT APPLY"))
    # traces
    cases.append(("good trace", judge_trace(GOOD_TRACE)[0], None))
    bad = GOOD_TRACE.replace("launch-trace settled-push-end 1530.0", "launch-trace settled-push-end 1400.0")
    cases.append(("mutant trace: push client started before the first frame", judge_trace(bad)[0], "settled-push-end after first-frame"))
    cases.append(("no trace lines", judge_trace("nothing here\n")[0], "NOT JUDGED"))
    bad_n = 0
    for name, results, want in cases:
        failed = [r for r in results if r[1] is False]
        nj = [r for r in results if r[1] is None]
        if want is None:
            ok = not failed and not nj and bool(results)
        elif want == "NOT JUDGED":
            ok = bool(nj) and not failed
        else:
            ok = any(want in r[0] for r in failed)
        print("%-4s %-62s fails=%s" % ("ok" if ok else "BAD", name, [r[0] for r in failed] or ("not judged" if nj else "none")))
        bad_n += not ok
    print("%d checks, %d failed, 0 not judged" % (len(cases), bad_n))
    return 1 if bad_n else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--trace" in argv:
        path = argv[argv.index("--trace") + 1]
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError as e:
            print("launch-order: cannot read %s: %s" % (path, e)); print("0 checks, 0 failed, 1 not judged"); return 1
        results, ph = judge_trace(text)
        for row in phase_table(ph):
            print("launch-order: phase %s" % row)
        return report("launch-order", results)
    return report("launch-order", judge_sources(read_sources(ROOT)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
