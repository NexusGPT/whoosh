import Foundation
import CoreGraphics

/// Unit G1.1 (the lead's gesture measure; the owner, 26 Nov): what a line swipe decided and how far it moved, for the
/// socket only (`rows iphone-swipe-row.touch`). A PLAIN store: no view reads it, nothing here is observed, so a move of the finger draws
/// nothing more than before. Written by SwipeRow's drag (its two callbacks that exist) and its one commit path; names only a row's id.
@MainActor
enum SwipeTouchCounts {
    /// Since the launch: first changes seen (one per touch), the three decisions, commits (finger, door or named action), releases at rest, changes.
    static var touches = 0, decidedSideways = 0, decidedVertical = 0, decidedEdge = 0, commits = 0, settles = 0, changes = 0
    /// The last touch: its row's id, its decision, how it ended ("rest", "short", "long"; "" while the finger is down), the slot it committed.
    static var lastRow = "", lastDecided = "", lastEnd = "", lastSlot = ""
    /// Where it started, its translation at the decision, the largest distance the row drew (absolute), its length in milliseconds.
    static var lastStartX: Double = 0, lastStartY: Double = 0, lastFirstDx: Double = 0, lastFirstDy: Double = 0, lastMaxDx: Double = 0, lastMs: Double = 0
    static var lastChanges = 0
    /// A finger is down on a row (from its first change to its end).
    static var moving = false
    private static var startedAt: Date?

    /// The drag's first change, or the pan's question whether it may begin (SwipeRowPan, unit L1): the decision taken there, once per touch.
    /// With the pan, `decided_vertical` and `decided_edge` count touches the line REFUSED to begin (the list's scroll or the back took them).
    static func began(_ row: String, decided: String, start: CGPoint, first: CGSize, at time: Date) {
        touches += 1
        #if os(iOS)
        BackgroundWork.noteOwnerActivity()   // ST4 S2: a finger on the mail list (its scroll, a line's swipe) is the owner acting; once per gesture
        #endif
        switch decided {
        case "sideways": decidedSideways += 1
        case "edge": decidedEdge += 1
        default: decidedVertical += 1
        }
        lastRow = row; lastDecided = decided; lastEnd = ""; lastSlot = ""
        lastStartX = Double(start.x); lastStartY = Double(start.y); lastFirstDx = Double(first.width); lastFirstDy = Double(first.height)
        lastChanges = 0; lastMaxDx = 0; lastMs = 0; moving = true; startedAt = time
    }

    /// Every change of the drag, with the distance the row drew at it (0 when the row does not follow).
    static func changed(drawn: CGFloat) {
        changes += 1; lastChanges += 1
        lastMaxDx = max(lastMaxDx, Double(abs(drawn)))
    }

    /// The drag's end: "rest" (released at rest, or a touch the row did not follow), "short" or "long" (a commit's zone).
    static func ended(_ end: String, sideways: Bool, at time: Date) {
        if end == "rest" && sideways { settles += 1 }
        lastEnd = end; moving = false
        lastMs = startedAt.map { time.timeIntervalSince($0) * 1000 } ?? 0
        startedAt = nil
    }

    /// The one commit path (SwipeRow.commit): the slot committed.
    static func committed(_ slot: String) { commits += 1; lastSlot = slot }

    static var row: ControlRow {
        ["ax": "iphone-swipe-row.touch", "touches": touches, "decided_sideways": decidedSideways, "decided_vertical": decidedVertical,
         "decided_edge": decidedEdge, "commits": commits, "settles": settles, "changes": changes, "last_row": lastRow, "last_decided": lastDecided,
         "last_start_x": lastStartX, "last_start_y": lastStartY, "last_first_dx": lastFirstDx, "last_first_dy": lastFirstDy, "last_changes": lastChanges,
         "last_max_dx": lastMaxDx, "last_end": lastEnd, "last_slot": lastSlot, "last_ms": lastMs, "moving": moving,
         "gesture": PhoneRigLineSwipe.mode, "press": PhoneRigLinePress.mode]   // gesture: "pan-host" (default), "pan", "pan-wait", "old", "off"   // unit L1.2: the line's gesture form ("pan", "old", "off"; the Mac draws the drag)
    }
}
