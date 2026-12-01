import Foundation

/// THE ROW `iphone-nav.trace` (unit N1 round 1, the lead, 25 Nov): who last wrote the phone's screen word (`AppModel.surface`), who showed or hid the
/// search layer (`SearchPhoneModel.active`) and each move of the root's stack, so one walk names the late writer when the search and the mail opened
/// from its results disagree on who is on top. A ring of the last 24 entries, oldest first; no timer, no observation (nothing redraws for it).
/// Each entry: the uptime in ms, the writer (file and line of the base, "search.open:154"), the value written and the value it replaced (`same`: equal,
/// recorded too; at a guarded write, router.reset:37, router.settle:66 and thread.begin:134, `same` means the write was skipped), and, read at that moment,
/// the router's top screen and its search flag (as the router last settled), the drawn stack's top (as last handed or written by the system), the search
/// model's `active`, the overlay word. Screen names and labels only: never a mail's text, subject, address or id.
/// Debug iPhone copies only (where the socket exists, ControlVerbs): on a Release iPhone and on the Mac every call is empty and the row lists nothing.
@MainActor
enum PhoneNavTrace {
    static let rowId = "iphone-nav.trace"
    static let cap = 24

    #if os(iOS) && DEBUG
    private struct Entry {
        let seq: Int
        let ms: Int
        let writer: StaticString
        let value: String
        let old: String
        let top: String
        let searching: Bool
        let drawn: String
        let active: Bool
        let overlay: String
    }

    private static var ring: [Entry] = []
    private static var seq = 0
    /// The router's top and search flag as it last settled: kept here so a call never reads (or first creates) `PhoneRouter.shared`.
    private static var routerTop = "iphone-inbox"
    private static var routerSearching = false
    /// The drawn stack's top and depth ("iphone-thread (2)"): the last path handed to it (root.follow) or written by the system (root.systemSet).
    private static var drawnTop = ""

    private static func add(_ writer: StaticString, _ value: String, _ old: String) {
        seq += 1
        let e = Entry(seq: seq, ms: Int(ProcessInfo.processInfo.systemUptime * 1000), writer: writer, value: value, old: old,
                      top: routerTop, searching: routerSearching, drawn: drawnTop,
                      active: SearchPhoneModel.shared.active, overlay: AppModel.shared.overlay ?? "")
        if ring.count < cap { ring.append(e) } else { ring[(seq - 1) % cap] = e }
    }
    #endif

    /// A write of the screen word (`AppModel.surface`), recorded just before it (an equal value too).
    static func surface(_ writer: StaticString, _ old: String, _ new: String) {
        #if os(iOS) && DEBUG
        add(writer, new, old)
        #endif
    }

    /// The search layer shown or hidden: the search model's `active` written, or the root told of its change.
    static func layer(_ writer: StaticString, _ old: Bool, _ new: Bool) {
        #if os(iOS) && DEBUG
        add(writer, new ? "shown" : "hidden", old ? "shown" : "hidden")
        #endif
    }

    /// The router's stack moved (PhoneRouter.settle): its new top and search flag.
    static func router(_ writer: StaticString, _ nav: PhoneNav) {
        #if os(iOS) && DEBUG
        let old = routerTop + (routerSearching ? "+search" : "")
        routerTop = nav.top?.surfaceName ?? "iphone-mailboxes"
        routerSearching = nav.searching
        add(writer, routerTop + (routerSearching ? "+search" : ""), old)
        #endif
    }

    /// A push or pop of the drawn stack: the path handed to it, or the path the system wrote back (taken or not: `rows iphone-root.stack` says which).
    static func drawn(_ writer: StaticString, _ items: [PhoneStackItem]) {
        #if os(iOS) && DEBUG
        let old = drawnTop
        drawnTop = (items.last.map { PhoneStackPace.names([$0]).joined() } ?? "iphone-mailboxes") + " (\(items.count))"
        add(writer, drawnTop, old)
        #endif
    }

    /// The pace's answer to a hand (PhoneStackPace.follow, unit N1 round 2): `by` who handed it, `act` what it did (took: first, pushed, given;
    /// dropped: same). The value reads "<act> by <by>: <top> (<depth>)"; the drawn top moves only when the hand was taken.
    static func hand(_ writer: StaticString, _ by: StaticString, _ act: String, _ items: [PhoneStackItem]) {
        #if os(iOS) && DEBUG
        let old = drawnTop
        let top = (items.last.map { PhoneStackPace.names([$0]).joined() } ?? "iphone-mailboxes") + " (\(items.count))"
        if act != "same" { drawnTop = top }
        add(writer, act + " by \(by): " + top, old)
        #endif
    }

    /// `rows iphone-nav.trace`: one row per entry, oldest first.
    static func rows() -> [ControlRow] {
        #if os(iOS) && DEBUG
        let ordered = ring.count < cap ? ring : Array(ring[(seq % cap)...] + ring[..<(seq % cap)])
        return ordered.map { e in
            ["ax": rowId, "seq": e.seq, "ms": e.ms, "writer": "\(e.writer)", "value": e.value, "old": e.old, "same": e.value == e.old,
             "top": e.top, "searching": e.searching, "drawn": e.drawn, "active": e.active, "overlay": e.overlay]
        }
        #else
        return []
        #endif
    }
}
