import Foundation

/// TEST COPIES ONLY (WHOOSH_SOCKET_DIR set): a stand-in for the panes part's side-pane hooks (PhonePanes.sideMailboxes, sideSurface) and
/// doors for the router's two acts, so a driven check reads the frame's half of o1 alone: `iphone-root.test.side-standin` installs a side
/// pane that always takes Mailboxes and records each ask; `iphone-root.test.show-mailboxes` and `.show-inbox` run the router's acts; `side-standin-off` puts the panes part's hooks back. The
/// asks are served on `iphone-root.stack` as `side_asks`. `cover-hold.<25|50|75>` holds the reply's card at that share of its opening
/// (PhoneFrameState.coverHeld) and `cover-release` lets it go. `lookup-agrees` asks the click lookup (Registrations.clickOwner, grant 86) for
/// every id `Registrations.clickIds` lists NOW and counts the ids whose owner differs from the listed one; served with the last lookup's
/// table count (`click_tables_built`, `lookup_checked`, `lookup_disagree`, `lookup_off`) on `rows iphone-frame.state`, in test copies only.
@MainActor
enum PhoneSideStandIn {
    #if os(macOS) || DEBUG   // no test name in a Release iPhone build (the device build's check, 23 Nov): its doors are then empty
    static let testCopy = !(ProcessInfo.processInfo.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty
    #else
    static let testCopy = false
    #endif
    private(set) static var asks: [Bool] = []
    private static var lookupChecked = -1, lookupOff: [String] = []
    static var lookupFields: ControlRow {
        #if os(macOS) || DEBUG
        guard testCopy else { return [:] }
        return ["click_tables_built": Registrations.clickTablesBuilt, "lookup_checked": lookupChecked, "lookup_disagree": lookupOff.count, "lookup_off": Array(lookupOff.prefix(8))]
        #else
        return [:]
        #endif
    }
    private static var showing = false
    /// The panes part's own hooks while the stand-in stands in for them (`side-standin-off` puts them back).
    private static var saved: (@MainActor (Bool) -> Bool, @MainActor () -> String?)?

    static func doors() -> [String: (AppModel) -> Bool] {
        guard testCopy else { return [:] }
        var doors: [String: (AppModel) -> Bool] = [
            "iphone-root.test.side-standin": { _ in
                if saved == nil { saved = (PhonePanes.sideMailboxes, PhonePanes.sideSurface) }
                asks = []; showing = false
                PhonePanes.sideMailboxes = { show in asks.append(show); showing = show; return true }
                PhonePanes.sideSurface = { showing ? "iphone-mailboxes" : nil }
                return true
            },
            "iphone-root.test.side-standin-off": { _ in
                guard let s = saved else { return false }
                PhonePanes.sideMailboxes = s.0; PhonePanes.sideSurface = s.1; saved = nil; asks = []; showing = false
                return true
            },
            // the reply's card held at a moment of its opening (a quarter, a half, three quarters), then let go
            "iphone-root.test.cover-hold.25": { _ in PhoneFrameState.shared.coverHeld = 0.25; return true },
            "iphone-root.test.cover-hold.50": { _ in PhoneFrameState.shared.coverHeld = 0.5; return true },
            "iphone-root.test.cover-hold.75": { _ in PhoneFrameState.shared.coverHeld = 0.75; return true },
            "iphone-root.test.cover-release": { _ in PhoneFrameState.shared.coverHeld = nil; return true },
            "iphone-root.test.show-mailboxes": { _ in PhoneRouter.shared.showMailboxes(); return true },
            "iphone-root.test.show-inbox": { _ in PhoneRouter.shared.showInbox(); return true },
            // the search's in-place edge swipe's act (PhoneBackSwipe, PhoneInPlaceBack), for a driver that cannot draw a finger's edge swipe
            "iphone-root.test.search-edge-back": { _ in guard PhoneRouter.shared.nav.searching else { return false }; PhoneRouter.shared.send(.back); return true },
        ]
        #if os(macOS) || DEBUG   // the click lookup's agreement (grant 86): every id listed now, its fast owner against the listed owner
        doors["iphone-root.test.lookup-agrees"] = { _ in
            let listed = Registrations.clickIds
            lookupOff = listed.filter { Registrations.clickOwner($0.ax)?.feature != $0.feature }.map { $0.ax }; lookupChecked = listed.count
            return true
        }
        #endif
        return doors
    }
}
