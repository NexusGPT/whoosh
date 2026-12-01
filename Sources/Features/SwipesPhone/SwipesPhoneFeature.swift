import Foundation

/// The swipe row on the socket (docs/IPHONE-CONTRACT.md "Ids"). Listed in FeatureRegistry.all by the lead (this part's outside-owns patch).
/// - `rows iphone-swipe-row.state`: the pose a door holds, the word and the colours drawn there, the coach line, the numbers in use.
/// - `rows iphone-swipe-row.acts`: the four slots, each with its act and the name of its accessibility action on the row.
/// - `rows iphone-swipe-row.snooze`: the Snooze sheet while it is open, with its lines and the time each draws (`times`).
/// - `rows iphone-swipe-row.touch` (unit G1.1): what a line swipe decided and how far it moved, its counts since the launch (SwipeTouchCounts).
/// - `click iphone-inbox.list.row.<i>.swipe.<slot>`: the swipe's act (the same path as the finger and as the named accessibility action).
/// - `click iphone-inbox.list.row.<i>.swipe.<slot>.peek`: holds the row in that swipe's pose so its word shows under it (no commit).
/// - `click iphone-swipe-row.release`, `iphone-swipe-row.coach.reset`, `iphone-swipe-row.snooze.<line>`, `.snooze.pick`, `.snooze.pick.confirm`.
public enum SwipesPhoneFeature: FeatureModule {
    public static let id = "swipes"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            "iphone-swipe-row.state": { m in [SwipesPhoneProbe.state(m)] },
            "iphone-swipe-row.acts": { m in SwipesPhoneProbe.acts(m) },
            "iphone-swipe-row.snooze": { _ in SwipesPhoneProbe.snooze() },
            "iphone-swipe-row.touch": { _ in [SwipeTouchCounts.row] },
        ]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var c: [String: (AppModel) -> Bool] = [
            "iphone-swipe-row.release": { _ in SwipePeek.shared.release(); return true },
            "iphone-swipe-row.coach.reset": { _ in SwipePeek.shared.resetCoach(); return true },
            "iphone-swipe-row.snooze.pick": { _ in
                guard SnoozeRequest.shared.mail != nil else { return false }
                SnoozeRequest.shared.picking.toggle(); return true
            },
            "iphone-swipe-row.snooze.pick.confirm": { m in
                guard SnoozeRequest.shared.mail != nil, SnoozeRequest.shared.picking else { return false }
                return SnoozeRequest.shared.pickDate(in: m)
            },
        ]
        for line in ["later-today", "tomorrow", "weekend", "next-week"] {
            c["iphone-swipe-row.snooze." + line] = { m in SnoozeRequest.shared.pick(choice: line, in: m) }
        }
        let m = AppModel.shared
        for i in 0..<max(InboxPhoneState.shared.rows(m).count, 1) {
            let row = "iphone-inbox.list.row.\(i)"
            for slot in SwipeSlot.allCases {
                c["\(row).swipe.\(slot.rawValue)"] = { m in SwipeCommit.run(slot, row: i, in: m) }
                c["\(row).swipe.\(slot.rawValue).peek"] = { _ in SwipePeek.shared.hold(row, slot); return true }
            }
        }
        return c
    }
}

@MainActor
enum SwipesPhoneProbe {
    /// The pose held by a door, and what the strip under it draws. `word_ink` and `fill` name the tokens the strip uses (WhooshPalette).
    static func state(_ m: AppModel) -> ControlRow {
        let peek = SwipePeek.shared
        let acts = InboxPhoneState.shared.swipes
        var row: ControlRow = ["ax": "iphone-swipe-row.state", "held_row": peek.rowId ?? "", "held_slot": peek.slot?.rawValue ?? ""]
        let rows = InboxPhoneState.shared.rows(m)
        let heldIndex: Int? = peek.rowId.flatMap { id in id.split(separator: ".").last.flatMap { part in Int(part) } }
        let unread: Bool? = heldIndex.flatMap { i in rows.indices.contains(i) ? rows[i].unread : nil }
        if let slot = peek.slot {
            let offset = SwipeMetrics.offset(slot)
            row["offset"] = Double(offset); row["zone"] = slot.isLong ? "long" : "short"
            row["action"] = acts.action(slot).rawValue; row["word"] = acts.action(slot).word(unread: unread)
            let further = acts.action(SwipeSlot.of(rightward: slot.rightward, long: true)).word(unread: unread)
            row["coach_line"] = peek.coaching && !slot.isLong ? Words.text("Pull further for %@", further) : ""
        }
        row["fill"] = "selection"; row["word_ink"] = "onAccent"
        row["coaching"] = peek.coaching; row["coach_seen"] = peek.coachSeen; row["coach_swipes"] = SwipeMetrics.coachSwipes
        row["short_pt"] = Double(SwipeMetrics.short); row["long_pt"] = Double(SwipeMetrics.long); row["edge_guard_pt"] = Double(SwipeMetrics.edgeGuard)
        return row
    }

    /// The four slots as the row offers them to the accessibility actions: the same list the row builds its actions from.
    static func acts(_ m: AppModel) -> [ControlRow] {
        let acts = InboxPhoneState.shared.swipes
        let first = InboxPhoneState.shared.rows(m).first?.unread
        return SwipeSlot.allCases.map { slot in
            ["ax": "iphone-swipe-row.acts.\(slot.rawValue)", "slot": slot.rawValue, "action": acts.action(slot).rawValue,
             "name": acts.action(slot).word(unread: first), "title": acts.action(slot).title, "slot_title": slot.title]
        }
    }

    static func snooze() -> [ControlRow] {
        let r = SnoozeRequest.shared
        guard let mail = r.mail else { return [] }
        return [["ax": "iphone-swipe-row.snooze", "mail": mail, "picking": r.picking, "lines": SnoozeChoice.all(now: Date()).map(\.id),
                 "times": SnoozeChoice.all(now: Date()).map(\.time)]]
    }
}
