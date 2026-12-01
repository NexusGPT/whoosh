import SwiftUI

/// The halves of an arrangement that draws two screens side by side (the opened Duo's list and mail panes, DuoPanesView), so the frame can say
/// in which half a thing stands. The owner's halves rule applied to the undo capsule (lead, 20 Nov): after an act that can be undone, the capsule stands in the half where the act was taken,
/// 44 from that half's sides, 12 above that half's foot. A pane says what it is with `.phonePane(_:)`; the capsule reads the pane it is drawn in
/// (`phonePane` in the environment) and names it here. Geometry only, in global points, for the state row (`pane_x`, `pane_w`, `pane_boxes`);
/// never a layout input.
@MainActor @Observable
final class PhonePanes {
    static let shared = PhonePanes()
    /// MAILBOXES IN THE SIDE PANE (the lead's contract, 21 Nov, o1; the owner: a screen that takes the closed screen takes a half of the opened
    /// Duo): the panes part sets both. `sideMailboxes(true)` asks the side pane to show Mailboxes in the list's place, `false` the list again;
    /// it answers true when the side pane took it. `sideSurface()` answers "iphone-mailboxes" while the side pane shows Mailboxes. Main actor.
    static var sideMailboxes: @MainActor (_ show: Bool) -> Bool = { _ in false }
    static var sideSurface: @MainActor () -> String? = { nil }
    /// THE LIST PANE SHOWN (the lead's ruling of 23 Nov, way 5: with the list hidden there is ONE pane, and the search opens in the stack as on
    /// the closed screen): the panes part sets it, false while the list is hidden. Read at the search's open and by the router's nil guard.
    static var listShown: @MainActor () -> Bool = { true }
    static var holds: @MainActor (_ key: String?, _ replay: (@MainActor () -> Void)?) -> Bool = { _, _ in false }   // UNIT D1a: the panes' drag holds the frame's box writes while a pane moves (DuoPaneDrag.hold): (nil, nil) asks; (key, replay) keeps the latest write per key, replayed once at the rest
    /// THE READER'S HALF EMPTY (the lead's rulings R1 to R3, 24 Nov): a Duo part sets it, true while its reader's half shows the empty reader
    /// (no conversation there and no row to open). The frame then draws no foot and no column (PhoneFrameDrawnSet). False off the Duo.
    static var readerEmpty: @MainActor () -> Bool = { false }
    /// THE HALF THAT HOLDS THE SEARCH (ruling D2-S, 24 Nov): a Duo part sets it: "mail" while the results keep the right half, "list" while
    /// the search stands left (O3), nil off the two panes. The search is drawn in place only in that half, so its field is drawn ONCE.
    static var searchHalf: @MainActor () -> String? = { nil }
    /// Whether a screen drawn in `pane` draws the search in place (InboxPhoneScreen): any pane when no half is named, else that half only.
    static func drawsSearch(in pane: String?) -> Bool {
        guard let half = searchHalf(), let pane else { return true }
        return pane == half
    }
    /// Two panes DRAWN: the arrangement's two panes with the list pane shown.
    static var twoDrawn: Bool { PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes && listShown() }
    private(set) var boxes: [String: CGRect] = [:]
    /// The pane the undo capsule is drawn in now; nil with no capsule, or on an arrangement without panes.
    private(set) var capsulePane: String?
    /// The pane the last act was taken in (a key of the frame, the inbox's swipe or selection bar), and the pane the frame hosts the undo
    /// capsule in: the act's pane frozen when its note appears (PhoneFrame), so a later tap elsewhere never moves a capsule already up.
    private(set) var lastAct: String?
    private(set) var undoPane: String?
    func noteAct(_ pane: String?) { if lastAct != pane { lastAct = pane } }
    func holdUndo(_ up: Bool) { let p = up ? lastAct : nil; if undoPane != p { undoPane = p } }
    private init() {}

    func set(_ id: String, _ box: CGRect) { if boxes[id] != box { boxes[id] = box } }
    /// Each pane's own foot ground (global points; PhoneFootGround in a pane's foot): the panes' check reads the list pane's (the lead, 21 Nov:
    /// since c747dba53 `ground_y` is the frame's own foot). Served as `pane_grounds` in the space's own points.
    private(set) var grounds: [String: CGRect] = [:]
    func setGround(_ id: String, _ box: CGRect?) { if grounds[id] != box { grounds[id] = box } }
    /// `pane_grounds`: by pane, [top, bottom] in the space's points (from its origin, at its scale).
    func groundRows(origin: CGPoint, scale: CGFloat) -> [String: [Double]] {
        grounds.mapValues { [Double(($0.minY - origin.y) / max(scale, 0.01)), Double(($0.maxY - origin.y) / max(scale, 0.01))] }
    }
    func clear(_ id: String) { boxes[id] = nil; grounds[id] = nil; if capsulePane == id { capsulePane = nil } }
    func setCapsule(_ id: String?) { if capsulePane != id { capsulePane = id } }
    /// THE OPENED DUO SHOWS TWO LEVELS (the lead's ruling D2, 24 Nov; the owner on his Duo):
    /// the right half is the screen the closed Duo shows, the hinge never changes it; the left half is the level ABOVE that screen. One level
    /// deeper, the right half's screen moves to the left half and the new one arrives in the right half; Back does the reverse. THE ONE RULE
    /// the halves read: given the right half's screen word, the left half's; nil where a row keeps today's left half (the search's results and a
    /// found mail: O3 as built; Mailboxes on the right: as built, the owner's word pending).
    static func levelAbove(_ right: String) -> String? {
        switch right {
        case "iphone-inbox": return "iphone-mailboxes"   // a message list: Mailboxes
        case "iphone-thread": return "iphone-inbox"      // an open mail: its message list (O1)
        case "iphone-reply": return "iphone-thread"      // the reply: the mail it answers (O2)
        case "iphone-search": return "iphone-inbox"      // the results opened from the list: that list (ruling D2-S)
        case "iphone-composer": return startedFrom()     // a new message: the screen it was started from (DESIGN.md, unit D3 F2)
        // RULING G6a (unit D3 round 5; the lead's s160 with the real hinge: closed on Settings, opened (list, iphone-settings)): the screens
        // Mailboxes pushes directly (its Settings key, MailboxesPhoneKeys.swift:32; its Labels caption, MailboxesPhone.swift:42; the reducer
        // appends them, PhoneRoutes.swift:129-134) have Mailboxes above them (DESIGN.md: "Settings | Mailboxes")
        case "iphone-settings": return "iphone-mailboxes"
        case "iphone-labels-contacts": return "iphone-mailboxes"
        // RULING D6.1 (the lead's walk s212, the real hinge: People and Notes opened with the message list on the left): the two other screens
        // Mailboxes pushes by its own lines (`iphone-mailboxes.people`, `iphone-mailboxes.notes`) have Mailboxes above them too
        case "iphone-people": return "iphone-mailboxes"
        case "iphone-notes": return "iphone-mailboxes"
        default: return nil
        }
    }

    /// UNIT D3, F2 (the lead's s105 and s106 runs: after the reply's "Attach a file" the composer stood right and the LIST left): a new
    /// message's level above is the screen it was started from. The composer is a pushed page (the reply a cover, not on the stack), so the
    /// page under it is the mail or the list; a reply or a forward (the composer's kind, ComposerModel.kind: the reply's paper clip and camera
    /// pop the reply and push the composer over the mail) was started from that mail; a new message (the list's Compose key, pressed in the
    /// list's half even while a mail stands right) from the list. Any other start keeps today's left half (nil).
    private static func startedFrom() -> String? {
        let stacked = PhoneCover.stacked(PhoneRouter.shared.nav.path)
        guard stacked.count >= 2, stacked[stacked.count - 1].surfaceName == "iphone-composer" else { return nil }
        let under = stacked[stacked.count - 2].surfaceName
        guard under == "iphone-thread" || under == "iphone-inbox" else { return nil }
        return under == "iphone-thread" && ComposerModel.shared.kind != .new ? "iphone-thread" : "iphone-inbox"
    }

    /// The pane a screen stands in on the opened Duo (DuoPanesView), by the levels rule: the screen on the stack's top is the closed screen, in
    /// the right half (the mail's pane, the root's stack), the inbox included; the search (and the inbox drawn as the search) stands in the list's
    /// pane (O3). The column's keys are the top screen's, so their acts name this pane; a pop that would show a screen of the left half never begins.
    static func pane(of surface: String) -> String {
        surface == "iphone-search" || (surface == "iphone-inbox" && PhoneRouter.shared.nav.searching) ? (searchHalf() ?? "list") : "mail"
    }
    /// The box of the pane holding the capsule; nil when it stands in no pane (the phone, the closed Duo: the app's own box then).
    var capsuleBox: CGRect? { capsulePane.flatMap { boxes[$0] } }
    /// Every pane's box, left to right, as [x, y, w, h].
    var ordered: [[Double]] {
        boxes.values.sorted { $0.minX < $1.minX }.map { [Double($0.minX), Double($0.minY), Double($0.width), Double($0.height)] }
    }
}

extension EnvironmentValues {
    /// The pane a view is drawn in (`.phonePane(_:)`); nil outside any pane.
    var phonePane: String? {
        get { self[PhonePaneKey.self] }
        set { self[PhonePaneKey.self] = newValue }
    }
}

private struct PhonePaneKey: EnvironmentKey {
    static let defaultValue: String? = nil
}

extension View {
    /// Names this view as one pane of a side-by-side arrangement: its box goes to PhonePanes, and every view inside reads its name.
    func phonePane(_ id: String) -> some View {
        environment(\.phonePane, id)
            .overlay { PhoneUndoHost(pane: id) }   // the one undo capsule, when the act was taken in this pane
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in if !(PhonePanes.holds(nil, nil) && PhonePanes.holds("pane|" + id, { PhonePanes.shared.set(id, box) })) { PhonePanes.shared.set(id, box) } }
            .onDisappear { PhonePanes.shared.clear(id) }
    }
}

/// The list pane's top on the opened Duo (duo.css, drawing O1): the pane stands from the screen's top (`.dpl{top:0}`), its top row is 56 with
/// 12 above its line (`.dpl>.top{height:56px;padding-top:12px}`) and its title block 46 (`.dpl .ttl{height:46px}`), where the phone's are
/// 44 and 52. The O1 picture of 20:38 (letter E) read the list's top 6 to 11 high: the emblems 11 (the 12 missing), the title 8, the tabs 6
/// (the 12 less the title's 6). A screen drawn in the list pane (`phonePane == "list"`) takes these in place of the phone's.
extension PhoneMetrics {
    static let paneTopPad: CGFloat = 12       // `.dpl>.top{padding-top:12px}`
    static let paneTopLine: CGFloat = 56      // `.dpl>.top{height:56px}`: the 12 and the line's 44
    static let paneTitleBlock: CGFloat = 46   // `.dpl .ttl{height:46px}`
}
