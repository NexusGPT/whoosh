import Foundation
import CoreFoundation

/// WHAT BLOCKED A FINGER, WRITTEN (unit U1, the lead's order of 26 Nov; the owner on his iPhone Duo): one line in `ui.log` (beside `frame.log`, the same folder: CorePlace's data folder) when the main turn stalls, when an act through
/// PhoneRouter.send takes over the owner's budget, and when a back swipe is refused. It repairs nothing.
///
/// - THE TURN: ONE run loop observer on the main loop, after its wake and before its sleep, at order `CFIndex.max`: after Core Animation's own
///   observer (order 2,000,000) at the sleep, so the turn's end holds the layout and the commit. One clock read at the wake, one at the sleep;
///   no timer, no display link, nothing per frame. A turn longer than `stallMs` writes `ui: stall`.
/// - THE ACTS: `actBegan` (PhoneRouter.send) notes the act's case NAME and the surface before, no clock. An act's time is the length of the
///   main turn that held it (round 3, R3.1: from the turn's wake, so the tap's own work before the send counts, to its end after the commit);
///   a turn over `operationMs` writes `ui: act` for each act it held, with the surface after.
/// - THE REFUSED BACK: `backRefused` (PhoneBackSwipe.gestureRecognizerShouldBegin, on its way out with a reason) writes `touch: back=refused`.
/// - NOTHING OF A MAIL (U1.5): a line holds numbers, an enum case's NAME (`name(_:)`, a switch that binds no value), a surface word, an
///   arrangement word and a reason word. Never an id, a subject, an address, a search word or any text.
/// - At most `linesPerMinute` lines in a minute; the next minute's first line is `ui: suppressed=<n>` when some were not written.
@MainActor
public enum PhoneActLog {
    // U1.7 and round 2 (R2.1): the ledger's rows (docs/CONSTANTS.md: UI_STALL_MS, UI_LINES_PER_MINUTE, UI_LOG_KEEP), read from the generated
    // constants (tools/gen-constants.py) as OPERATION_MS is, never copied.
    static var stallMs: Int { WhooshConstants.UI_STALL_MS }
    static var linesPerMinute: Int { WhooshConstants.UI_LINES_PER_MINUTE }
    static var keep: Int { WhooshConstants.UI_LOG_KEEP }
    static var operationMs: Int { WhooshConstants.OPERATION_MS }

    // served (rows iphone-frame.loop, through PhoneFrameLoop.row)
    private(set) static var stalls = 0
    private(set) static var stallMaxMs = 0
    private(set) static var actsOver = 0
    private(set) static var actMaxMs = 0
    private(set) static var actLast = ""
    private(set) static var backRefusedLines = 0
    private(set) static var suppressedTotal = 0

    // the turn (written by the observer and the door on the main thread only)
    static var writesSinceWake = 0
    private static var wakeAt: CFAbsoluteTime = 0
    private static var actsSinceWake = 0
    private static var pending: [(name: StaticString, from: String)] = []
    private static var observer: CFRunLoopObserver?

    // the rate
    private static var minute = -1
    private static var linesThisMinute = 0
    private static var suppressedThisMinute = 0
    private static let queue = DispatchQueue(label: "whoosh.ui-log", qos: .utility)

    /// The one observer, installed once beside the frame's own (PhoneFrameLoop.install).
    static func install() {
        guard observer == nil else { return }
        let o = CFRunLoopObserverCreateWithHandler(kCFAllocatorDefault, CFRunLoopActivity.afterWaiting.rawValue | CFRunLoopActivity.beforeWaiting.rawValue,
                                                   true, CFIndex.max) { _, activity in
            MainActor.assumeIsolated {
                if activity == .afterWaiting { PhoneActLog.woke() } else { PhoneActLog.turnEnded() }
            }
        }
        observer = o
        if let o { CFRunLoopAddObserver(CFRunLoopGetMain(), o, CFRunLoopMode.commonModes) }
        wakeAt = CFAbsoluteTimeGetCurrent()
    }

    private static func woke() {
        wakeAt = CFAbsoluteTimeGetCurrent(); PhoneActMarks.reset(wakeAt)   // T6.1: the turn's marks start here
        actsSinceWake = 0; PhoneStartMarks.turnBegan()   // S1: the turn's list reads start at 0 (one Int store)
        writesSinceWake = 0
        #if os(iOS)
        madeSinceWake = 0   // unit P1.2
        #endif
    }

    /// The turn's end, after Core Animation's commit: the acts it held and its own length.
    private static func turnEnded() {
        let now = CFAbsoluteTimeGetCurrent()
        let ms = Int(((now - wakeAt) * 1000).rounded())   // the turn's length: its acts' time (R3.1) and the stall's
        // UNIT U3.1, U3.2: a turn that spans the app's pause (the scene in the background, the process held by the system) is no stall and no
        // act's time: no line, no served count moved; counted apart. The pause is known from the scene handler (sceneMoved), never a timer
        let paused = pauseSeen
        if paused { turnsPaused &+= 1; if backAgain { pauseSeen = false; backAgain = false } }
        if !pending.isEmpty {
            let to = PhoneRouter.shared.nav.surfaceName; lastActAt = Date(timeIntervalSinceReferenceDate: now)   // unit F1.4: the acts' turn's end
            if !paused { actMaxMs = max(actMaxMs, ms) }
            #if os(iOS)
            var k = 0   // unit P1.2: each act's own time, at the place its send took (PhoneRouter.send)
            #endif
            for a in pending where ms > operationMs {
                if paused { break }
                actsOver &+= 1
                #if os(iOS)
                let own = k < owns.count ? owns[k] : -1; k += 1
                let line = "ui: act=\(a.name) from=\(a.from) to=\(to) ms=\(ms) own=\(own) writes=\(writesSinceWake) made=\(madeSinceWake)" + PhoneFrameRounds.word + PhoneBodies.word + PhoneActMarks.word   // T6.1: marks=
                #else
                let line = "ui: act=\(a.name) from=\(a.from) to=\(to) ms=\(ms)"
                #endif
                actLast = line
                emit(line)
            }
            pending.removeAll(keepingCapacity: true)
            #if os(iOS)
            owns.removeAll(keepingCapacity: true)
            #endif
        }
        if ms > stallMs, !paused {
            stalls &+= 1
            stallMaxMs = max(stallMaxMs, ms)
            #if os(iOS)
            let by = writesSinceWake >= 50 ? " by=" + PhoneFrameLoop.busiest(3) : ""   // unit P1.3: the turn's three busiest writers
            emit("ui: stall ms=\(ms) surface=\(PhoneRouter.shared.nav.surfaceName) arr=\(PhoneFrameState.shared.context.arrangement) acts=\(actsSinceWake) writes=\(writesSinceWake)\(by)\(PhoneStartMarks.stallWord(since: wakeAt))\(PhoneFrameRounds.word)\(PhoneBodies.word)\(sinceWord(now))")
            #else
            emit("ui: stall ms=\(ms) surface=\(PhoneRouter.shared.nav.surfaceName) arr=\(PhoneFrameState.shared.context.arrangement) acts=\(actsSinceWake) writes=\(writesSinceWake)\(sinceWord(now))")
            #endif
        }
        // U2.1 and round 1 (R1.1, R1.2): the end of the first turn after the root appeared (this turn's own read), its length, its writes and the
        // moment of its last frame write; the line is written here when the list's mark already stands
        if startScene > 0, startFrame == 0 {
            startFrame = sinceStart(now); startTurn = ms; startTurnWrites = writesSinceWake
            if paused { startTurn = 0 }   // U3.4: a first turn that spans a pause says turn=0, never minutes
            startLastW = lastWriteAt > 0 ? sinceStart(lastWriteAt) : 0
            #if os(iOS)
            startFirstW = firstWriteAt > 0 ? sinceStart(firstWriteAt) : 0   // unit P1.1: the turn's first frame write
            #endif
            firstTurnOpen = false
            if startList > 0 { writeStart() }; if let late = PhoneStartMarks.lateTurn(frame: startFrame, turn: startTurn, writes: startTurnWrites, lastw: startLastW) { emit(late) }   // S1: who wrote it; a line the background wrote gets its first observed turn
        }
        wakeAt = now; PhoneActMarks.reset(now)   // T6.1
        actsSinceWake = 0
        writesSinceWake = 0
        #if os(iOS)
        madeSinceWake = 0   // unit P1.2
        #endif
    }

    // UNIT U3: the scene's pause, as the frame's scene phase handler tells it (PhoneFrame.swift, one call): a move to the background marks
    // the pause; the scene active again after it lets the next turn's end clear it (that turn is still left out)
    private(set) static var turnsPaused = 0
    private static var pauseSeen = false
    private static var backAgain = false

    static func sceneMoved(active: Bool, background: Bool) {
        PhoneBodies.sceneMoved(); if background { pauseSeen = true; backAgain = false } else if active, pauseSeen { backAgain = true }   // L2.2: scene_changes
    }

    /// PhoneRouter.send: an act begins (its case's NAME, the surface before); its time is its turn's (turnEnded).
    static func actBegan(_ action: PhoneNavAction, from: String) {
        if observer == nil { install() }
        actsSinceWake &+= 1
        pending.append((name(action), from))
    }

    #if os(iOS)
    /// Unit P1.2 (PhoneRouter.send's one line, a defer): the act's own code, from just after its begin to the send's return (its settle included),
    /// at the place its begin took in `pending` (a send inside a settle keeps its own place).
    static func actSettled(_ began: CFAbsoluteTime, _ k: Int) {
        guard k >= 0 else { return }
        while owns.count <= k { owns.append(-1) }
        owns[k] = Int(((CFAbsoluteTimeGetCurrent() - began) * 1000).rounded())
    }
    static var actsPending: Int { pending.count }
    /// Unit P1.2: a page or a web view made in this turn (the init of ThreadPhoneScreen, SearchPhoneScreen and ComposerPhoneScreen, the
    /// paper's makeUIView). A SwiftUI page's init runs at each evaluation of its parent that makes its value: the count is of values made.
    static func made() { madeSinceWake &+= 1 }
    private static var owns: [Int] = []
    private static var madeSinceWake = 0

    #endif
    /// PhoneBackSwipe: a pop asked and not granted. A reason of two words ("not found", "in a transition") is written with a dash, one word.
    static func backRefused(why: String, rec: String, surface: String, x: Double) {
        backRefusedLines &+= 1
        emit("touch: back=refused why=\(why.replacingOccurrences(of: " ", with: "-")) rec=\(rec) surface=\(surface) x=\(Int(x.rounded()))")
    }

    /// UNIT Q1.1: the search's one line per query at rest (SearchPhoneJob.logAtRest): counts, ms and state words only.
    static func searchRest(_ line: String) { emit(line) }
    static func backLate(outcome: String, surface: String) { emit("touch: back=late outcome=\(outcome) surface=\(surface)") }   // unit T1.6

    /// Unit K3.4 (PhoneTouchRecord): a tap ended inside a drawn frame key's box and no key was pressed within 300 ms. The key's id (a frame
    /// key's own word, nothing of a mail), the point in window points, the arrangement word.
    static func keyMissed(id: String, x: CGFloat, y: CGFloat, arrangement: String) {
        emit("touch: missed key=\(id) x=\(Int(x.rounded())) y=\(Int(y.rounded())) arr=\(arrangement)")
    }

    /// Unit F1.4 (PhoneTouchRecord): a tap nothing answered; the surface word, the arrangement and the block names on, no more.
    private(set) static var lastActAt: Date?
    static func touchIdle(x: CGFloat, y: CGFloat, surface: String, arrangement: String, by: String) {
        emit("touch: idle x=\(Int(x.rounded())) y=\(Int(y.rounded())) surface=\(surface) arr=\(arrangement) by=\(by)")
    }

    /// The case's NAME only: no value of the case is bound, so none can reach a line (U1.5).
    static func name(_ a: PhoneNavAction) -> StaticString {
        switch a {
        case .showInbox: return "showInbox"
        case .showMailboxes: return "showMailboxes"
        case .openThread: return "openThread"
        case .openSettings: return "openSettings"
        case .openLabelsContacts: return "openLabelsContacts"
        case .openPart: return "openPart"
        case .openPalette: return "openPalette"
        case .openSearch: return "openSearch"
        case .openSearchKeepingThread: return "openSearchKeepingThread"
        case .closeSearch: return "closeSearch"
        case .dismissSheet: return "dismissSheet"
        case .back: return "back"
        case .deepLinkThread: return "deepLinkThread"
        case .overlayChanged: return "overlayChanged"
        case .pathChanged: return "pathChanged"
        case .reset: return "reset"
        }
    }

    /// The rate, then the line on the utility queue (PhoneFrameLog.write, beside frame.log).
    static func emit(_ body: String, always: Bool = false) {   // IX1a: `always`, the door the minute's limit cannot drop (ui: start, ui: index state= at a change)
        let nowMs = Date().timeIntervalSince1970 * 1000
        let m = Int(nowMs / 60_000)
        if m != minute {
            if suppressedThisMinute > 0 { write("\(Int(nowMs)) ui: suppressed=\(suppressedThisMinute)") }
            minute = m
            linesThisMinute = suppressedThisMinute > 0 ? 1 : 0
            suppressedThisMinute = 0
        }
        guard always || linesThisMinute < linesPerMinute else { suppressedThisMinute &+= 1; suppressedTotal &+= 1; return }
        linesThisMinute &+= 1
        write("\(Int(nowMs)) \(body)")
    }

    private static func write(_ line: String) {
        let target = CorePlace.current(env: ProcessInfo.processInfo.environment).dataDir.appendingPathComponent("ui.log", isDirectory: false)
        let lines = keep   // R2.2: ui.log keeps UI_LOG_KEEP lines; frame.log keeps its own 200 (the writer's default)
        queue.async { _ = PhoneFrameLog.write(line, to: target, keeping: lines) }
    }

    // UNIT U2 (the lead's order of 27 Nov; the owner's phone: a stall of 2,520 ms at his opening, and a stall line does not say what the start
    // spent): the start-up's phases, ms since the process's own start, each ONE clock read at a point that exists today, kept in plain statics
    // no view reads (rows iphone-frame.loop only). One `ui: start` line per launch, written when the list's first lines are drawn.
    private(set) static var startInit = 0
    private(set) static var startScene = 0
    private(set) static var startFrame = 0
    private(set) static var startList = 0
    private(set) static var startRows = 0
    private(set) static var startWritten = false
    /// Unit A1.6: rows drawn from the kept file at this start (0 for none), and the moment the background job's first read landed (ms since the start).
    private(set) static var startKept = 0
    /// A1r1.4: 1 when the kept file's counts were drawn with its rows.
    private(set) static var startKeptCounts = 0
    /// A2r1.2: where the list's rows come from now ("kept" from the file, "fresh" from the store; set by PhoneFirstRows), and where the first
    /// drawn lines came from (taken at the list's mark; "none" when no line was drawn); when an inbox empty block was first drawn (-1 never).
    static var rowsSource = "none"
    private(set) static var startRowsFrom = "none"
    private(set) static var startEmpty = -1
    private(set) static var startFresh = 0
    /// Round 1 (R1.2): the first turn's length, its frame writes, and the moment of its last frame write (ms since the start, 0 for none).
    private(set) static var startTurn = 0
    private(set) static var startTurnWrites = 0
    private(set) static var startLastW = 0
    /// R1.3: open from the scene mark to the end of that turn; only then does a frame write read the clock (`wrote`).
    private static var firstTurnOpen = false
    private static var lastWriteAt: CFAbsoluteTime = 0

    /// PhoneFrameLoop.pass, each frame state write: counted for the stall line; while the first turn is open, its moment too (one clock read).
    /// After that turn: one Bool test, no read.
    static func wrote() {
        writesSinceWake &+= 1
        if firstTurnOpen { lastWriteAt = CFAbsoluteTimeGetCurrent() }
        #if os(iOS)
        if firstTurnOpen, firstWriteAt == 0 { firstWriteAt = lastWriteAt }   // unit P1.1: firstw, from the same read
        #endif
    }
    #if os(iOS)
    /// Unit P1.1: the first turn's first frame write; the phone frame's first body; CoreHost's opening of the core.
    private static var firstWriteAt: CFAbsoluteTime = 0
    private(set) static var startFirstW = 0
    private(set) static var startBody = 0
    private(set) static var startCore = -1

    /// Unit P1.1: the phone frame's first body (PhoneFrame.swift, its first line): one clock read, once; one Int test after it.
    static func markBody() {
        PhoneFrameRounds.body()   // unit R1.1: every root body is a round of the turn (before the once-guard)
        guard startBody == 0 else { return }
        let at = CFAbsoluteTimeGetCurrent()
        takeT0(entry: at)
        startBody = max(1, sinceStart(at))
    }

    /// Unit P1.1: CoreHost's opening of the core, from LaunchClock's own marks `corehost-begin` and `corehost-end` (CoreHost.swift, a file the
    /// Mac shares: nothing is added there), ms; -1 when either is missing. Read once, when the line is written.
    private static func coreOpenMs() -> Int {
        let p = LaunchClock.phases()
        guard let b = p.first(where: { ($0["phase"] as? String) == "corehost-begin" })?["ms"] as? Double,
              let e = p.first(where: { ($0["phase"] as? String) == "corehost-end" })?["ms"] as? Double else { return -1 }
        return Int((e - b).rounded())
    }
    #endif
    /// The process's start (the kernel's record of it, read once with sysctl as LaunchClock does), else the first mark's own read (the entry).
    private static var t0: CFAbsoluteTime = 0
    private static var t0Word = ""

    /// The end of the phone app's init (apps/ios/App/WhooshPhoneApp.swift).
    public static func markInit() {
        let at = CFAbsoluteTimeGetCurrent()
        takeT0(entry: at)
        startInit = sinceStart(at)
    }

    /// The root view's first appearance (RootView.swift's onAppear); the turn observer is the one of unit U1 (installed if not yet).
    static func markScene() {
        guard startScene == 0 else { return }
        let at = CFAbsoluteTimeGetCurrent()
        takeT0(entry: at)
        startScene = sinceStart(at); PhoneStartMarks.armFirstPixel { sinceStart() }   // S1: first_px, the first commit's end after the scene
        firstTurnOpen = true
        if observer == nil { install() }
    }

    /// The inbox list's first drawn lines (InboxPhoneScreen's list, rows above 0): the line is written then, once.
    static func markList(rows: Int) {
        guard startList == 0, rows > 0 else { return }
        let at = CFAbsoluteTimeGetCurrent()
        takeT0(entry: at)
        startList = sinceStart(at); startRows = rows; PhoneBodies.startMark(.list, ms: startList)   // L2.2: the marks' list, this mark's own read
        startRowsFrom = rowsSource
        if startFrame > 0 { writeStart() }   // R1.1: else at the end of the turn that sets the frame mark (turnEnded)
    }

    /// U2.1: a launch that never draws a list writes the line with list=0 rows=0 when the app first leaves the foreground. Its caller is the
    /// frame's scene phase handler (PhoneFrame.swift, the lead's line).
    static func startLeftForeground() { writeStart(always: true) }

    /// A1.6: the kept rows taken at the root's first appearance (PhoneFirstRows.drawKept).
    /// A2r1.2: an inbox empty block ("No account yet" included) appeared: the first since the start is kept, one clock read.
    static func markEmpty() {
        guard startEmpty == -1 else { return }
        let at = CFAbsoluteTimeGetCurrent()
        takeT0(entry: at)
        startEmpty = sinceStart(at)
    }

    static func markKept(_ rows: Int, counts: Bool) { startKept = rows; startKeptCounts = counts ? 1 : 0 }

    /// A1.6: the job's first read landed on the main thread (PhoneFirstRows); the line waits for it, so `list` and `fresh` stand side by side.
    static func markFresh() {
        guard startFresh == 0 else { return }
        let at = CFAbsoluteTimeGetCurrent()
        takeT0(entry: at)
        startFresh = max(1, sinceStart(at))
        if startFrame > 0, startList > 0 { writeStart() }
    }

    private static func writeStart(always: Bool = false, from caller: String = #function) {
        guard !startWritten else { return }
        guard always || startFresh > 0 else { return }   // A1.6: the list's mark and the frame's wait for the job's first read (markFresh writes)
        startWritten = true; PhoneKeyboardReady.startIfAsked(); NotificationCenter.default.post(name: Notification.Name("whoosh.phone.start-written"), object: nil)   // T6.7: the keyboard made ready once, with the test switch only; L2.1: the notice (MailboxesBuild hops on it)
        #if os(iOS)
        startCore = coreOpenMs(); PhoneStartMarks.wrote(caller, at: sinceStart())   // unit P1.1; S1: who wrote the line (its caller), when at the background
        emit("ui: start init=\(startInit) scene=\(startScene) frame=\(PhoneStartMarks.seen(startFrame)) turn=\(PhoneStartMarks.seen(startFrame, startTurn)) writes=\(PhoneStartMarks.seen(startFrame, startTurnWrites)) lastw=\(PhoneStartMarks.seen(startFrame, startLastW)) firstw=\(PhoneStartMarks.seen(startFrame, startFirstW)) body=\(startBody) core=\(startCore) list=\(startList) rows=\(startRows) kept=\(startKept) kc=\(startKeptCounts) fresh=\(startFresh) rows_from=\(startRowsFrom) empty_ms=\(startEmpty) arr=\(PhoneFrameState.shared.context.arrangement) t0=\(t0Word) rounds=\(PhoneFrameRounds.startRounds)\(PhoneBodies.startWord)\(PhoneStartMarks.startWord)", always: true)
        #else
        emit("ui: start init=\(startInit) scene=\(startScene) frame=\(startFrame) turn=\(startTurn) writes=\(startTurnWrites) lastw=\(startLastW) list=\(startList) rows=\(startRows) kept=\(startKept) kc=\(startKeptCounts) fresh=\(startFresh) rows_from=\(startRowsFrom) empty_ms=\(startEmpty) arr=\(PhoneFrameState.shared.context.arrangement) t0=\(t0Word)", always: true)
        #endif
    }

    /// U2.3: a stall of the first 60 s after the start says when (one subtraction at the write); later stalls as before.
    private static func sinceWord(_ now: CFAbsoluteTime) -> String {
        guard !t0Word.isEmpty else { return "" }
        let s = sinceStart(now)
        return s < 60_000 ? " since=\(s)" : ""
    }

    static func sinceStart(_ at: CFAbsoluteTime = CFAbsoluteTimeGetCurrent()) -> Int { Int(((at - t0) * 1000).rounded()) }

    private static func takeT0(entry at: CFAbsoluteTime) {
        guard t0Word.isEmpty else { return }
        var info = kinfo_proc()
        var size = MemoryLayout<kinfo_proc>.stride
        var mib: [Int32] = [CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid()]
        if sysctl(&mib, 4, &info, &size, nil, 0) == 0 {
            let s = info.kp_proc.p_un.__p_starttime
            t0 = Double(s.tv_sec) + Double(s.tv_usec) / 1_000_000 - kCFAbsoluteTimeIntervalSince1970; t0Word = "process"
        } else {
            t0 = at; t0Word = "entry"
        }
    }

    /// The seven served fields of unit U1, and the seven of unit U2.
    static var fields: [String: Any] {
        var f: [String: Any] = ["ui_stalls": stalls, "ui_stall_max_ms": stallMaxMs, "ui_acts_over": actsOver, "ui_act_max_ms": actMaxMs, "ui_act_last": actLast,
         "back_refused_lines": backRefusedLines, "ui_lines_suppressed": suppressedTotal,
         "start_init_ms": startInit, "start_scene_ms": startScene, "start_frame_ms": startFrame, "start_list_ms": startList, "start_rows": startRows, "start_kept": startKept, "start_rows_from": startRowsFrom, "start_empty_ms": startEmpty, "start_kept_counts": startKeptCounts, "start_fresh_ms": startFresh,
         "start_t0": t0Word, "start_line_written": startWritten,
         "start_turn_ms": startTurn, "start_turn_writes": startTurnWrites, "start_lastw_ms": startLastW, "ui_turns_paused": turnsPaused]   // U3.2
        #if os(iOS)
        f["start_firstw_ms"] = startFirstW; f["start_body_ms"] = startBody; f["start_core_ms"] = startCore   // unit P1.1
        #endif
        #if os(iOS)
        // unit A2.7: the list's background job (PhoneFirstRows): reads it ran, synchronous reads on the main thread, the last scope change's kept page, its rest
        f.merge(["job_reads": PhoneFirstRows.jobReads, "main_reads": PhoneFirstRows.mainReads, "scope_kept": PhoneFirstRows.scopeKept,
                 "job_idle": PhoneJobIdle.shared.idle,
                 "act_effects": PhoneFirstRows.actEffects, "act_waits": PhoneFirstRows.actWaits]) { _, new in new }   // unit A3.7
        #endif
        return f
    }
}
