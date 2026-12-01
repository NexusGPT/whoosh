import CoreGraphics
import Foundation

/// What the frame's ONE undo capsule did, for `rows iphone-frame.undo` (the lead, 22 Nov, the real closed Duo's rows: the capsule read 4 above the
/// foot for 12 before and after 44cca289a, and no row said why). Plain statics, never a layout input and never observed:
/// - `box`: the capsule's laid box (global points, BEFORE its rise: an offset moves the drawing, not the layout; drawn = box + rise);
/// - `rise`: the offset the capsule stands at now (0 once arrived or under Reduce Motion, else UNDO_RISE_PX);
/// - `arrived` and `by`: whether the capsule was let in, and what let it in or why not yet: "never" (not drawn), "waiting" (the push's floor not
///   past), "settling" (asked the stack's coordinator, no answer yet), "transition-ended", "animate-false", "no-coordinator".
@MainActor
enum PhoneCapsuleTrace {
    private(set) static var box: CGRect = .zero
    private(set) static var rise: CGFloat = 0
    private(set) static var arrived = false
    private(set) static var by = "never"
    /// Whether the frame's capsule view is on screen now (its appear and disappear), and when it last came (dev-d1a9276aa: "state up, nothing
    /// drawn" against "the window ended under load", told apart by the case).
    private(set) static var onScreen = false
    private(set) static var cameAt: Date?
    static func shown(_ on: Bool) { onScreen = on; if on { cameAt = Date() } }

    static func drawn(_ b: CGRect) { box = b }
    static func risen(_ r: CGFloat) { rise = r }
    static func step(_ word: String) { by = word }
    static func arrive(_ word: String) { arrived = true; by = word }
    /// A new capsule (its view appears): nothing let in yet.
    static func reset() { arrived = false; by = "waiting"; box = .zero }

    static var fields: ControlRow {
        let now = Date()
        let note = PhoneRegistry.undoSource?.undoNote   // the state the capsule draws, read at this request
        var row: ControlRow = ["capsule_x": Double(box.minX), "capsule_y": Double(box.minY), "capsule_w": Double(box.width), "capsule_h": Double(box.height),
         "capsule_rise": Double(rise), "capsule_arrived": arrived, "capsule_arrived_by": by]
        row["capsule_drawn"] = onScreen   // the capsule view on screen now
        row["capsule_came_ms"] = cameAt.map { now.timeIntervalSince($0) * 1000 } ?? -1   // since the view last came
        row["capsule_state_up_ms"] = note.map { now.timeIntervalSince($0.at) * 1000 } ?? -1   // since the undo state went up (-1: none up)
        row["capsule_left_ms"] = note.map { UndoCountdown(startedAt: $0.at, seconds: $0.seconds).remaining(at: now) * 1000 } ?? -1   // of its window
        return row
    }
}
