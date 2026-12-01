#if os(iOS)
import Foundation

/// UNIT R1 (the lead's order of 27 Nov 22:4x, a MEASURE ONLY; the owner; his phone: passes of 158 to 927 ms carrying
/// 38 to 91 calls of the frame's state door): HOW MANY TIMES ONE ACT LAYS THE SCREEN OUT AGAIN INSIDE ONE MAIN TURN, and which observed values
/// start each time.
/// - A ROUND: the frame's root body (PhoneFrame's body, its first line `PhoneActLog.markBody()`) evaluated once more in the turn. `rounds` is the
///   count of root bodies in the turn; the door's calls before the turn's first body are round 0, those after body n round n.
/// - Per round, the writers that CHANGED observed state (PhoneFrameLoop.changed, its writer slot) and their counts, in tables PREALLOCATED as
///   the door's ring: no string made, no clock read in the pass; at most `keep` rounds, the rest summed in the last.
/// - The turn now, the launch's first turn and the heaviest turn, as unit W1 keeps them (PhoneFrameLoop.closeTurn): their copies are taken
///   there, then the turn's tables go back to zero.
/// - Served on rows iphone-frame.loop (`fields`) and on the log (`word`: ` rounds=N` when N is 2 or more; the start line's `rounds=` always).
@MainActor
enum PhoneFrameRounds {
    /// Rounds kept per turn; a turn's rounds past it are summed in the last one kept.
    static let keep = 12
    private static let slots = PhoneFrameLoop.slotCount

    /// Root bodies in the turn now (the turn's rounds).
    private(set) static var now = 0
    private(set) static var first = -1
    private(set) static var heavy = 0
    private static var nowTable = [Int](repeating: 0, count: keep * slots)
    private static var firstTable = [Int](repeating: 0, count: keep * slots)
    private static var heavyTable = [Int](repeating: 0, count: keep * slots)

    /// The frame's root body, once more in this turn (PhoneActLog.markBody): one Int moved.
    static func body() { now &+= 1; PhoneBodies.ran(.root) }   // unit R2.2: the root's runs, R1's own count

    /// A writer (its door slot) changed observed state in this turn's round now: one Int moved.
    static func changed(_ slot: Int) {
        let r = now < keep ? now : keep - 1
        nowTable[r * slots + slot] &+= 1
    }

    /// The turn closing is the launch's first turn (PhoneFrameLoop.closeTurn's own test): its rounds and tables kept.
    static func keepFirst() {
        first = now
        PhoneBodies.keepFirst()   // unit R2.1
        copy(into: &firstTable)
    }

    /// The turn closing is the heaviest so far (PhoneFrameLoop.closeTurn's own test): its rounds and tables kept.
    static func keepHeavy() {
        heavy = now
        copy(into: &heavyTable)
    }

    /// The turn closed: its rounds and its tables back to zero (only the rounds it used).
    static func endTurn() {
        PhoneBodies.endTurn()   // unit R2.1: the heaviest by body runs kept, then zero
        let used = (now < keep ? now : keep - 1) + 1
        for i in 0..<(used * slots) where nowTable[i] != 0 { nowTable[i] = 0 }
        now = 0
    }

    /// The heaviest turn's rounds back to zero (test copies, with W1's table: PhoneFrameLoop.resetHeavy).
    static func resetHeavy() {
        heavy = 0
        PhoneBodies.resetHeavy()   // unit R2.4
        for i in 0..<heavyTable.count where heavyTable[i] != 0 { heavyTable[i] = 0 }
    }

    private static func copy(into table: inout [Int]) {
        for i in 0..<table.count { table[i] = nowTable[i] }
    }

    /// The log's word for the stall line and the slow act line (the turn now, before it closes): ` rounds=N` when N is 2 or more, else nothing.
    static var word: String { now >= 2 ? " rounds=\(now)" : "" }

    /// The start line's figure: the launch's first turn's rounds once kept, else the turn now (the line is written at that turn's end).
    static var startRounds: Int { first >= 0 ? first : now }

    /// `rows iphone-frame.loop`: the rounds of the turn now, the first turn and the heaviest, and per kept round of the last two its writers
    /// that changed observed state with their counts, most first: [[[writer, changes]]]. Strings are made here only, at a read.
    static var fields: [String: Any] {
        var f: [String: Any] = ["rounds_now": now, "rounds_first": first, "rounds_heavy": heavy,
         "round_writers_first": writers(firstTable, max(first, 0)), "round_writers_heavy": writers(heavyTable, heavy), "heavy_turn_values": heavyValues]
        f.merge(PhoneBodies.fields) { a, _ in a }   // unit R2.4: bodies_first, bodies_heavy
        return f
    }

    /// UNIT SC1 P1 (the lead's ruling of 29 Nov 09:11): the heaviest turn's writes of the four boxes and of the keyboard, in the order they came,
    /// [writer, place, a, b, c, d], the place "before" the frame loop's own order-0 observer (the turn's work) or "after" it (the layout inside Core
    /// Animation's commit, at its later order). The observer moves the turn's number at both edges (PhoneFrameLoop.install), and the heaviest turn
    /// is taken at the wake with the number it had after the observer, so a write numbered one less fell before it. Read from the door's ring at
    /// the row's read only; a write the ring no longer holds (256 kept) is not listed. The keyboard's WILL and DID notices are not told apart here.
    static var heavyValues: [[Any]] {
        let h = PhoneFrameLoop.heavyTurnNumber
        guard h > 0 else { return [] }
        let names: Set<String> = ["setContent", "setGround", "setFootBox", "setStackBox", "setKeyboard"]
        return PhoneFrameLoop.ringInOrder.compactMap { w -> [Any]? in
            guard w.turn == h - 1 || w.turn == h else { return nil }
            let n = "\(w.writer)"
            guard names.contains(n) else { return nil }
            return [n, w.turn == h ? "after" : "before", w.a, w.b, w.c, w.d]
        }
    }

    private static func writers(_ table: [Int], _ rounds: Int) -> [[[Any]]] {
        let used = (rounds < keep ? rounds : keep - 1) + 1
        return (0..<used).map { r in
            (0..<slots).filter { table[r * slots + $0] > 0 }.sorted { table[r * slots + $0] > table[r * slots + $1] }
                .map { ["\(PhoneFrameLoop.name($0))", table[r * slots + $0]] }
        }
    }
}
#endif
