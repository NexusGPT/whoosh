import Foundation
import CoreFoundation
import CoreGraphics

/// THE ONE DOOR OF THE FRAME'S MEASURED WRITES (unit N5, the lead's order of 26 Nov: the Duo froze in ONE screen update that never ends when the
/// real hinge opened it on the search results with the keyboard up; three repairs of the foot by reading did not move the rate). Every setter of
/// PhoneFrameState that a layout callback, a focus report or a keyboard notice calls passes here first, and writes nothing when the door says no.
///
/// - A ring of the last `ringSize` writes (the writer, four numbers, the main turn), PREALLOCATED: a pass writes into it, nothing is allocated and
///   no string is made.
/// - A count per writer per MAIN TURN. The turn's number is moved by a run loop observer on the main loop (before it waits and after it wakes),
///   nothing else: a layout that never ends stays in one turn, so its writes add up there.
/// - Past `maxWrites` passes of ONE writer in one turn the door refuses (the setter writes nothing). At the first refusal of a turn the trip is
///   taken ONCE: the ring as it stands, the writer, the turn, the app's own stack frames (`trips` +1). No log line, no print.
/// - A writer refused in a turn passes again from the next turn on. Refused in 3 turns in a row it stays refused until the keyboard's next notice
///   or the next change of arrangement (`release()`, called by setKeyboard and by update), counted in `held`.
/// - Served read only: `rows iphone-frame.loop` (PhoneFrameFeature), and `frame_loop_trips` on the frame's state row.
/// Every build kind (the owner's phone runs Release): it is the net.
@MainActor
enum PhoneFrameLoop {
    /// FRAME_LOOP_MAX_WRITES: a healthy opening changes the lift's inputs 17 to 18 times over its WHOLE movement, across many turns (s208a to
    /// s208c). A private constant here: the code base's constants are generated from docs/CONSTANTS.md, a file outside this unit's grant.
    static let maxWrites = 48
    static let ringSize = 256
    /// Distinct writers the counts can hold (the state files have 35 setters).
    static let slotCount = 128

    struct Write {
        var writer: StaticString = ""
        var a = 0.0
        var b = 0.0
        var c = 0.0
        var d = 0.0
        var turn = 0
    }

    // the ring, preallocated once
    private static var ring = [Write](repeating: Write(), count: ringSize)
    private static var next = 0
    private static var filled = 0; static var ringInOrder: [Write] { let start = filled < ringSize ? 0 : next; return (0..<filled).map { ring[(start + $0) % ringSize] } }   // SC1 P1: the ring oldest first, at a read only

    // per writer: its key (the literal's address), its count in its last turn, that turn, the turn of its last refusal, refusals in a row, held
    private static var slotKey = [Int](repeating: 0, count: slotCount)
    private static var slotPasses = [Int](repeating: 0, count: slotCount)
    private static var slotTurn = [Int](repeating: -1, count: slotCount)
    private static var slotTripTurn = [Int](repeating: -1, count: slotCount)
    private static var slotTripRun = [Int](repeating: 0, count: slotCount)
    private static var slotHeld = [Bool](repeating: false, count: slotCount)

    /// The main turn's number, moved by the run loop observer only (read and written on the main thread).
    nonisolated(unsafe) static var turn = 0
    private static var observer: CFRunLoopObserver?

    private(set) static var trips = 0
    private(set) static var held = 0
    private(set) static var maxInATurn = 0
    private(set) static var maxWriter: StaticString = ""
    private static var tripTurn = -1
    private(set) static var lastTrip: (writer: String, turn: Int, ring: [[Any]], frames: [String])?

    // UNIT W1 (the lead's order of 27 Nov; unit U2 round 1's figures: the start's first turn 56 calls of this door, the opened Duo's pose change
    // 136 in one turn): of a turn's calls, how many CHANGED observed state (`changed`, told by the setter inside its own branch of change), and
    // which writers. Per writer slot, PREALLOCATED as the ring: the turn now, the launch's first turn (unit U2's) and the heaviest turn (most
    // calls). A turn is closed at the observer's wake, so it holds the whole turn, the layout after Core Animation's commit included.
    private static var slotName = [StaticString](repeating: "", count: slotCount)
    private static var nowCalls = [Int](repeating: 0, count: slotCount)
    private static var nowChanges = [Int](repeating: 0, count: slotCount)
    private static var nowTouched = [Int](repeating: 0, count: slotCount)
    private static var nowTouchedCount = 0
    private static var nowTotalCalls = 0
    private static var nowTotalChanges = 0
    private static var firstCalls = [Int](repeating: 0, count: slotCount)
    private static var firstChanges = [Int](repeating: 0, count: slotCount)
    private(set) static var firstTurnCalls = 0
    private(set) static var firstTurnChanges = 0
    private(set) static var firstTurnNumber = -1
    private static var heavyCalls = [Int](repeating: 0, count: slotCount)
    private static var heavyChanges = [Int](repeating: 0, count: slotCount)
    private(set) static var heavyTurnCalls = 0
    private(set) static var heavyTurnChanges = 0
    private(set) static var heavyTurnNumber = -1

    /// The door: true, the setter writes; false, it writes nothing. One slot found, two counters moved, one ring entry written.
    static func pass(_ writer: StaticString, _ a: Double, _ b: Double, _ c: Double, _ d: Double) -> Bool {
        if observer == nil { install() }
        PhoneActLog.wrote()   // unit U1: the writes of the turn a stall line names; U2 round 1: the first turn's last write
        let i = slot(writer)
        if nowCalls[i] == 0 { nowTouched[nowTouchedCount] = i; nowTouchedCount += 1 }   // W1.2: this turn's calls, per writer
        nowCalls[i] &+= 1; nowTotalCalls &+= 1
        if slotTurn[i] != turn { slotTurn[i] = turn; slotPasses[i] = 0 }
        if slotHeld[i] { return false }
        slotPasses[i] += 1
        ring[next] = Write(writer: writer, a: a, b: b, c: c, d: d, turn: turn)
        next = (next + 1) % ringSize
        if filled < ringSize { filled += 1 }
        if slotPasses[i] > maxInATurn { maxInATurn = slotPasses[i]; maxWriter = writer }
        guard slotPasses[i] > maxWrites else { return true }
        if slotTripTurn[i] != turn {          // this writer's first refusal in this turn
            slotTripRun[i] = slotTripTurn[i] == turn - 1 ? slotTripRun[i] + 1 : 1
            slotTripTurn[i] = turn
            if slotTripRun[i] >= 3, !slotHeld[i] { slotHeld[i] = true; held += 1 }
            if tripTurn != turn { tripTurn = turn; trip(writer) }
        }
        return false
    }

    static func pass(_ writer: StaticString, _ r: CGRect) -> Bool { pass(writer, Double(r.minX), Double(r.minY), Double(r.width), Double(r.height)) }
    static func pass(_ writer: StaticString, _ v: CGFloat) -> Bool { pass(writer, Double(v), 0, 0, 0) }
    static func pass(_ writer: StaticString, _ on: Bool) -> Bool { pass(writer, on ? 1 : 0, 0, 0, 0) }

    /// W1.1: the setter changed observed state (told inside its own branch of change, once per call). One slot found, two counters moved; no
    /// string made, no clock read.
    static func changed(_ writer: StaticString) {
        let i = slot(writer)
        nowChanges[i] &+= 1; nowTotalChanges &+= 1
        #if os(iOS)
        PhoneFrameRounds.changed(i)   // unit R1.2: this round's change
        #endif
    }

    /// W1.2: the turn closed at the observer's wake (no timer, nothing when the turn passed nothing): it becomes the launch's first turn when unit
    /// U2's frame mark stands (set at that turn's end) and no first turn was taken; the heaviest when it had more calls than the heaviest so far.
    /// Then the turn's counters go back to zero, touched writers only.
    static func closeTurn() {
        #if os(iOS)
        defer { PhoneFrameRounds.endTurn() }   // unit R1.1: the turn's rounds back to zero, a turn with no call too
        #endif
        guard nowTotalCalls > 0 else { return }
        if firstTurnNumber < 0, PhoneActLog.startScene > 0, PhoneActLog.startFrame > 0 {
            for k in 0..<nowTouchedCount { let i = nowTouched[k]; firstCalls[i] = nowCalls[i]; firstChanges[i] = nowChanges[i] }
            firstTurnCalls = nowTotalCalls; firstTurnChanges = nowTotalChanges; firstTurnNumber = turn
            #if os(iOS)
            PhoneFrameRounds.keepFirst()   // unit R1.2
            #endif
        }
        if nowTotalCalls > heavyTurnCalls {
            for i in 0..<slotCount { heavyCalls[i] = 0; heavyChanges[i] = 0 }
            for k in 0..<nowTouchedCount { let i = nowTouched[k]; heavyCalls[i] = nowCalls[i]; heavyChanges[i] = nowChanges[i] }
            heavyTurnCalls = nowTotalCalls; heavyTurnChanges = nowTotalChanges; heavyTurnNumber = turn
            #if os(iOS)
            PhoneFrameRounds.keepHeavy()   // unit R1.2
            #endif
        }
        for k in 0..<nowTouchedCount { let i = nowTouched[k]; nowCalls[i] = 0; nowChanges[i] = 0 }
        nowTouchedCount = 0; nowTotalCalls = 0; nowTotalChanges = 0
    }

    #if os(iOS)
    /// Unit P1.3 (the lead's written grant, 27 Nov): the turn now's n busiest writers, `writer:calls` joined by commas, read from the counts the
    /// loop keeps for the turn (W1.2, closed at the next wake), never a second count. Called by the stall line only, at 50 writes or more.
    static func busiest(_ n: Int) -> String {
        (0..<nowTouchedCount).map { nowTouched[$0] }.sorted { nowCalls[$0] > nowCalls[$1] }.prefix(n).map { "\(slotName[$0]):\(nowCalls[$0])" }.joined(separator: ",")
    }

    /// Unit R1.3: a writer slot's code name (PhoneFrameRounds' served rounds, at a read only).
    static func name(_ i: Int) -> StaticString { slotName[i] }

    #endif
    /// W1.3: the heaviest turn's table back to zero (test copies, at each read of the row): the next heaviest is one act's alone.
    static func resetHeavy() {
        for i in 0..<slotCount { heavyCalls[i] = 0; heavyChanges[i] = 0 }
        heavyTurnCalls = 0; heavyTurnChanges = 0; heavyTurnNumber = -1
        #if os(iOS)
        PhoneFrameRounds.resetHeavy()   // unit R1.2
        #endif
    }

    /// W1.3: a table served, its writers with calls, most calls first: [[writer, calls, changes]]. Strings are made here only, at a read.
    private static func writers(_ calls: [Int], _ changes: [Int]) -> [[Any]] {
        (0..<slotCount).filter { calls[$0] > 0 }.sorted { calls[$0] > calls[$1] }.map { ["\(slotName[$0])", calls[$0], changes[$0]] }
    }

    /// The keyboard's notice or a change of arrangement: the writers held since 3 turns in a row pass again.
    static func release() {
        for i in 0..<slotCount where slotHeld[i] { slotHeld[i] = false; slotTripRun[i] = 0 }
    }

    /// The writer's slot, by the literal's own address (no string read): found, or taken when free.
    private static func slot(_ writer: StaticString) -> Int {
        let key = writer.hasPointerRepresentation ? Int(bitPattern: writer.utf8Start) : Int(writer.unicodeScalar.value) | 1
        var i = (key >> 3) & (slotCount - 1)
        for _ in 0..<slotCount {
            if slotKey[i] == key { return i }
            if slotKey[i] == 0 { slotKey[i] = key; slotName[i] = writer; return i }
            i = (i + 1) & (slotCount - 1)
        }
        return 0   // every slot taken (more writers than the files have): they share the first
    }

    private static func install() {
        let o = CFRunLoopObserverCreateWithHandler(kCFAllocatorDefault, CFRunLoopActivity.beforeWaiting.rawValue | CFRunLoopActivity.afterWaiting.rawValue,
                                                   true, 0) { _, activity in
            if activity == .afterWaiting { MainActor.assumeIsolated { PhoneFrameLoop.closeTurn() } }   // W1.2: the turn before this wake, whole
            PhoneFrameLoop.turn &+= 1
        }
        observer = o
        if let o { CFRunLoopAddObserver(CFRunLoopGetMain(), o, CFRunLoopMode.commonModes) }
        PhoneActLog.install()   // unit U1: the one late observer, beside this one
    }

    /// The trip, once per turn: the ring oldest first, the writer, the turn, the app's own stack frames. Strings are made here only.
    private static func trip(_ writer: StaticString) {
        trips += 1
        var rows: [[Any]] = []
        rows.reserveCapacity(filled)
        let start = filled < ringSize ? 0 : next
        for k in 0..<filled {
            let w = ring[(start + k) % ringSize]
            rows.append(["\(w.writer)", w.a, w.b, w.c, w.d, w.turn])
        }
        let frames = Thread.callStackSymbols.filter { $0.contains("Whoosh") }.prefix(40).map { String($0) }
        lastTrip = ("\(writer)", turn, rows, frames)
    }

    /// `rows iphone-frame.loop`: the counts since launch and the last trip.
    static func row() -> [String: Any] {
        var r: [String: Any] = ["ax": "iphone-frame.loop", "trips": trips, "held": held, "max_writes_in_a_turn": maxInATurn,
                                "max_writer": "\(maxWriter)", "bound": maxWrites, "turn": turn]
        if let t = lastTrip {
            r["last_trip"] = ["writer": t.writer, "turn": t.turn, "ring": t.ring, "frames": t.frames] as [String: Any]
        } else {
            r["last_trip"] = NSNull()
        }
        // W1.3: the launch's first turn and the heaviest turn, per writer [writer, calls, changes], and their totals and numbers
        r["first_turn_writers"] = writers(firstCalls, firstChanges); r["first_turn_calls"] = firstTurnCalls; r["first_turn_changes"] = firstTurnChanges
        r["first_turn"] = firstTurnNumber
        r["heavy_turn_writers"] = writers(heavyCalls, heavyChanges); r["heavy_turn_calls"] = heavyTurnCalls; r["heavy_turn_changes"] = heavyTurnChanges
        r["heavy_turn"] = heavyTurnNumber; r.merge(PhoneActMarks.fields) { a, _ in a }   // T6.1: act_marks, focus_way
        #if os(iOS)
        r.merge(PhoneFrameRounds.fields) { a, _ in a }   // unit R2.5: read before the reset below (R1 read it after: rounds_heavy 0)
        #endif
        if PhoneSideStandIn.testCopy { resetHeavy() }   // a probe reads one act alone: the heaviest since the last read
        r.merge(PhoneActLog.fields) { a, _ in a }   // unit U1: the seven facts of ui.log
        return r
    }
}
