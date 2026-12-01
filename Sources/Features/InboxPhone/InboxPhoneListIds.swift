import Foundation

/// (Moved from InboxPhoneScreen.swift by unit S4, unchanged: that file stood over 200 lines.)
/// D5.12 (unit D5 round 3): the list's ids as they change, read only (served on `rows iphone-inbox.state`: `list_id_changes`, `list_ids_left`,
/// `list_ids_came`). Each drawn list counts its own change (the opened Duo draws two: the left pane's and the stack's), so one change of the
/// rows reads as 2 there and 1 on the phone. Written only in an onChange (after the pass), never in a body.
@MainActor
enum InboxPhoneListIds {
    static var changes = 0
    static var left: [String] = []
    static var came: [String] = []

    static func note(_ was: [String], _ now: [String]) {
        changes &+= 1
        let before = Set(was), after = Set(now)
        left = was.filter { !after.contains($0) }
        came = now.filter { !before.contains($0) }
    }
}
