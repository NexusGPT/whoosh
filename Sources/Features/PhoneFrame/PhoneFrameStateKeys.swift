import Foundation
import SwiftUI

/// The frame keys' boxes (PhoneFrameState's `keyBoxes`, `keptBoxes`, `pressedBoxes`, `keyboardMovesUntil`): each drawing's box, the box kept for
/// the send wave, and the box at the press. Split from PhoneFrameState.swift (no behaviour changed).
extension PhoneFrameState {
    func setKeyFrame(_ id: String, _ box: CGRect?, instance: Int = 0, sign: CGRect? = nil) {
        guard PhoneFrameLoop.pass("setKeyFrame", Double(box?.minX ?? -1), Double(box?.minY ?? -1), Double(box?.width ?? -1), Double(instance)), !(PhonePanes.holds(nil, nil) && PhonePanes.holds("key|\(id)|\(instance)", { self.setKeyFrame(id, box, instance: instance, sign: sign) })) else { return }   // N5: the frame's one door (PhoneFrameLoop); D1a: held while the drag moves a pane, replayed once at its rest
        // a box of another arrangement is never a drawing of this one (the lead, wave-w10 on 1fce27de8): only this arrangement's are kept
        PhoneKeyTrace.wrote(id, box == nil, arrangement: context.arrangement)
        let held = keyBoxes[id]
        var boxes = (keyBoxes[id] ?? []).filter { $0.instance != instance && $0.arrangement == context.arrangement }   // FL117's pin, kept
        if let box { boxes.append((instance, box, context.arrangement)); keep(id, box) }
        // W2.1: the drawings as they would stand equal the drawings held (same count; each the same instance, box to the point and arrangement, in
        // the same order): nothing is written (an entry not yet made is written, as before)
        let same = held.map { h in h.count == boxes.count && zip(h, boxes).allSatisfy { $0.instance == $1.instance && $0.box == $1.box && $0.arrangement == $1.arrangement } } ?? false
        var moved = false
        if !same { keyBoxes[id] = boxes; moved = true }
        let now = boxes.last?.box
        if keyFrames[id] != now { keyFrames[id] = now; moved = true }
        if (box == nil || sign != nil), keepSign(id, sign, instance: instance) { moved = true }   // unit K1: a key's sign rides on its key's one report
        if moved { PhoneFrameLoop.changed("setKeyFrame") }
    }
    /// One drawing's sign box (unit K1: a key's sign through its key's report, a field's sign through setSignFrame): true when the served box changed.
    func keepSign(_ id: String, _ box: CGRect?, instance: Int) -> Bool {
        var boxes = (signBoxes[id] ?? []).filter { $0.instance != instance }
        if let box { boxes.append((instance, box)) }
        signBoxes[id] = boxes
        let now = boxes.last?.box
        if signFrames[id] != now { signFrames[id] = now; return true }
        return false
    }
    /// A key's box among its drawings: in the closed Duo's column, the one drawn in the column (`column_x` and past it), else the last written
    /// (the lead, hinge-x9: the closed column's Back read a foot bar's [10, 576, 56, 60] beside the column's own).
    func keyFrame(_ id: String, columnFrom minX: CGFloat?) -> CGRect? {
        let boxes = (keyBoxes[id] ?? []).filter { $0.arrangement == context.arrangement }
        if let minX, let inColumn = boxes.last(where: { $0.box.minX >= minX - 0.5 }) { return inColumn.box }
        return boxes.last?.box
    }
    func keyboardMoves(for seconds: Double) { guard PhoneFrameLoop.pass("keyboardMoves", seconds, 0, 0, 0) else { return }; keyboardMovesUntil = Date().addingTimeInterval(seconds) }   // W2.2: a store no view reads (`@ObservationIgnored`): no change told
    private func keep(_ id: String, _ box: CGRect) {
        guard Date() >= keyboardMovesUntil else { return }
        keptBoxes[id, default: [:]][context.arrangement] = (box, Date())
    }
    func keptKeyFrame(_ id: String) -> CGRect? { keptKey(id)?.box }
    /// The kept box and where it came from ("pressed", "last reported"). NO BOX IS BETTER THAN A WRONG ONE (the lead, wave-w8 on c9fd49eb4: the
    /// closed Duo served the opened Duo's press, past the closed window's edge): a box is served only when it belongs to the present arrangement
    /// and its centre stands inside the present screen and column.
    func keptKey(_ id: String) -> (box: CGRect, from: String)? {
        let room = column.width > 0 ? screen.union(column) : screen   // the Duo's column keys stand past the app's screen box
        let inside = { (b: CGRect) in room.width > 0 && room.contains(CGPoint(x: b.midX, y: b.midY)) }
        if let p = pressedBoxes[id], Date().timeIntervalSince(p.at) < Self.pressHeld, p.arrangement == context.arrangement, inside(p.box) { return (p.box, "pressed") }
        if let k = keptBoxes[id]?[context.arrangement], inside(k.box) { return (k.box, "last reported") }
        return nil
    }
    static let pressHeld: TimeInterval = 10
    /// The drawing taken is one SEEN at the press: inside the screen and the column, above the keyboard's top (the lead, wave-w7 on 035125877:
    /// the closed Duo's send kept a box the wave refused as outside its stage, the screen above the keyboard; the column layer stands over the
    /// whole app there, so "in the column" chose the last written drawing, one under the keyboard). Among those, the column's own key first
    /// (past the app's box), else the last written; none seen: as before.
    func pressed(_ id: String) {
        PhoneActClock.noted(id)
        let room = column.width > 0 ? screen.union(column) : screen
        let seen = (keyBoxes[id] ?? []).filter { $0.arrangement == context.arrangement }.map(\.box).filter { b in
            (room.width == 0 || room.contains(CGPoint(x: b.midX, y: b.midY))) && (keyboardHeight == 0 || b.maxY <= keyboardTop + 0.5)
        }
        let inColumn = content.width > 0 && column.width > 0 ? seen.last { $0.minX >= content.maxX - 0.5 || $0.maxX <= content.minX + 0.5 } : nil
        // what the press saw, for the state row (`pressed_drawings`, `pressed_seen`, `pressed_keyboard_top`): the next film names it
        Self.pressSeen = (id, (keyBoxes[id] ?? []).map { [Double($0.box.minX), Double($0.box.minY), Double($0.box.width), Double($0.box.height)] }, seen.count, Double(keyboardTop))
        // none seen and none drawn: the press keeps NOTHING (an older press of another arrangement is never served for this one)
        pressedBoxes[id] = (inColumn ?? seen.last ?? keyFrame(id, columnFrom: column.width > 0 ? column.minX : nil)).map { (box: $0, at: Date(), arrangement: context.arrangement) }
        PhoneSendCut.pressed(id)   // after the box is kept: the wave's prime reads it
    }
    /// The last press's reading: its id, every drawing of the id then, how many counted as seen, the keyboard's top.
    static var pressSeen: (id: String, drawings: [[Double]], seen: Int, keyboardTop: Double) = ("", [], 0, 0)
    /// When the kept box of `id` was accepted in the present arrangement (ms since 1970), for the state row.
    func keptKeyAt(_ id: String) -> Double? { keptBoxes[id]?[context.arrangement].map { $0.at.timeIntervalSince1970 * 1000 } }
    private static var instances = 0
    /// A new key instance's number (each drawn key keeps one in its State).
    static func keyInstance() -> Int { instances += 1; return instances }
    /// What can move a key on the screen without moving it in its own container (PhoneKeyBox's reporter identity): the arrangement, the space,
    /// the scale. Not the keyboard nor the column's place (local45 on 90b1c093d: a reporter made anew while a push or the keyboard still moved
    /// the key read its passing place and kept it: ids-once and same-place read boxes off the drawn keys); those moves its own reports follow.
    var placeKey: String {
        "\(context.arrangement)|\(Int(context.space.width))x\(Int(context.space.height))|\(scale)"
    }
}

/// Every write of a key's box (the lead, 22 Nov: the real closed Duo's reply served no box for its drawn Send key): how many reports came for an
/// id, how many of them were a removal, and the arrangement of the last. Plain statics, never observed; served as `key_box_writes` (in the
/// order of `keys`: [reports, removals, boxes held now in any arrangement, boxes held in the present one]) and `key_box_last`.
@MainActor
enum PhoneKeyTrace {
    private(set) static var writes: [String: (n: Int, nils: Int, last: String)] = [:]
    /// THE REST REPORT, SERVED (the lead, local60 on ee601cd54: the held boxes still 61.2 wide after 3f7e5ebca): per id, the last three
    /// reports [ms since the id came to its reader, x, y, w, h, instance, the reader's rest count], and the rest bumps [count, ms of the last].
    private(set) static var history: [String: [[Double]]] = [:]
    private(set) static var came: [String: Date] = [:]
    private(set) static var rests: [String: (n: Int, ms: Double)] = [:]; static var movingWrites = 0; private(set) static var reads: [String: [[Double]]] = [:]   // RD1a; CD1b `reads`: the key and sign readers' `moving` writes, since the row's last read

    static func arrived(_ id: String) { came[id] = Date() }
    static func rested(_ id: String) {
        let ms = came[id].map { Date().timeIntervalSince($0) * 1000 } ?? -1
        rests[id] = ((rests[id]?.n ?? 0) + 1, ms)
    }
    static func reported(_ id: String, _ box: CGRect, instance: Int, rest: Int) {
        let ms = came[id].map { Date().timeIntervalSince($0) * 1000 } ?? -1
        let row = [ms, Double(box.minX), Double(box.minY), Double(box.width), Double(box.height), Double(instance), Double(rest)]
        history[id] = Array(((history[id] ?? []) + [row]).suffix(3))
    }; static func read(_ id: String, _ box: CGRect, instance: Int, rest: Int, told: Bool) { guard PhoneSideStandIn.testCopy else { return }; let ms = came[id].map { Date().timeIntervalSince($0) * 1000 } ?? -1; let row = [ms, Double(box.minX), Double(box.minY), Double(box.width), Double(box.height), Double(instance), Double(rest), told ? 1 : 0]; reads[id] = Array(((reads[id] ?? []) + [row]).suffix(4)) }   // CD1b: a reader's first box and the door's answer

    static func wrote(_ id: String, _ removal: Bool, arrangement: String) {
        let w = writes[id] ?? (0, 0, "")
        writes[id] = (w.n + 1, w.nils + (removal ? 1 : 0), arrangement)
    }

    static func fields(_ ids: [String], _ s: PhoneFrameState) -> ControlRow {
        let rows = ids.map { id -> [Int] in
            let all = s.keyBoxes[id] ?? []
            return [writes[id]?.n ?? 0, writes[id]?.nils ?? 0, all.count, all.filter { $0.arrangement == s.context.arrangement }.count]
        }
        let out: ControlRow = ["key_box_writes": rows, "key_live_boxes": PhoneKeyLive.taken(ids), "key_box_last": ids.map { writes[$0]?.last ?? "" },
                "key_box_history": ids.map { history[$0] ?? [] }, "key_box_rests": ids.map { [Double(rests[$0]?.n ?? 0), rests[$0]?.ms ?? -1] }, "key_moving_writes": { defer { movingWrites = 0 }; return movingWrites }(),
                "key_arrivals": ids.map { PhoneKeyArrivalTrace.rows($0) }, "key_box_reads": ids.map { reads[$0] ?? [] }, "key_live_drawn": ids.map { PhoneKeyLive.rows($0) }]
        #if os(iOS)
        // FR2 C (the lead's ruling, 1 Dec: a test row says what is drawn): `keys` stays the served set; `column_drawn` says whether the column
        // stands, by the frame's own rule (PhoneFrameDrawnSet: none beside an empty reader, R2)
        return out.merging(["column_drawn": !PhoneFrameDrawnSet.now().column.isEmpty]) { a, _ in a }
        #else
        return out
        #endif
    }
}
