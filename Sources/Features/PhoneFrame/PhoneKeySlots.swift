import SwiftUI

/// The frame's one model of keys (docs/IPHONE-CONTRACT.md section 3; docs/DESIGN.md "iPhone Duo" rules 1 to 3). A screen registers ONE ordered
/// set of keys; the frame draws it as the foot bar on the phone (way out · the field · the field's key) and as the side column at the edge the
/// system reports (way out, act, tools, a space, the bar's keys, the field's key, top to bottom), the field then alone across the foot.
enum PhoneKeySlot: String, CaseIterable, Sendable {
    case wayOut = "way-out"
    case act
    case tools
    case space
    case bar
    case fieldKey = "field-key"
    case field
    /// A part's tool drawn in the closed Duo's foot row IN PLACE OF the field (PhoneFootTools: the reply's Write a draft, attach and dictate,
    /// drawings D3 and D4 of iphone-duo-device-r1); never in the column, never on the phone's foot or an opened Duo pane.
    case footTool = "foot-tool"
    /// A part's tools drawn by the PART in its own pane, never by the frame (the lead's ruling D2-R2, 24 Nov: on the opened Duo with the keyboard
    /// up the reply's three tools leave the column, which keeps the closed screen's first-key place and has room for Cancel and Send only, and
    /// stand as one capsule at the foot of the reply's pane). Ids and acts unchanged; the socket's doors are the set's `pressable`, as ever.
    case paneTool = "pane-tool"

    /// Rule 1's order, top to bottom in the column; `field` never stands upright (rule 2).
    static let columnOrder: [PhoneKeySlot] = [.wayOut, .act, .tools, .space, .bar, .fieldKey]
    /// The phone's foot bar, left to right: a key, the field, a key (layout D: "one bar at the foot (a button, the field, a button)").
    static let footOrder: [PhoneKeySlot] = [.wayOut, .field, .fieldKey]
}

/// One key: its slot, its sign (an SF Symbol, as every phone glyph), its word (a catalogue key, read through Words.text when drawn) and
/// what a tap does. `id` is the key's ax id, `iphone-<surface>.key.<slot>` (tools: `.key.tools.<i>`, in order).
struct PhoneKey: Identifiable {
    let id: String
    let slot: PhoneKeySlot
    let symbol: String
    let word: String
    /// The column draws the key's word under it; false: the word is read out only (drawing C2: the up and down keys draw no word of their own).
    var wordDrawn = true
    /// A line drawn under the key in place of its word, and read out after it ("1 of 23": drawing C2 draws it ONCE under the up and down pair,
    /// so the lower key of the pair carries it and both keys set `wordDrawn` false).
    var note: String?
    /// Keys of the closed Duo's column that stand together with one `cap` share ONE glass cap, their signs one under another (drawing C3 `kcap`:
    /// the reply's sparkle, paper clip and microphone; C2's up and down). Each keeps its own id, act and a 44 pt target (PhoneFrameKeyCap).
    var cap: String?
    var prominent = false
    /// The sign's ink (drawn `.mailbar .bb:first-child{color:var(--accent)}`: the open mail's check, frames 23 to 25 and 37 to 39); `.plain` is the
    /// bar's sign colour (`--baric`, label). A prominent key keeps its filled circle whatever the tone.
    var tone: PhoneKeyTone = .plain
    /// A key that opens a menu (the inbox's three-dot key in the column, red 5): its items, each pressable on the socket by its own id.
    var menu: [PhoneKey] = []
    /// A key whose meaning runs out (the closed Duo's Undo, board M2): the share of its ring still drawn at a moment, 1 to 0; nil draws none.
    var ring: (@MainActor (Date) -> Double?)?
    /// A key that is also a wheel (the closed Duo's arrows, board M8): a vertical slide on it hands the slide's height in points as it moves,
    /// then nil when the thumb lifts. A tap still runs `action`.
    var wheel: (@MainActor (CGFloat?) -> Void)?
    /// A key with a second act on a long press (the new message's Send: Send later, drawing iphone-duo-newmessage-r1): its word, read out as a named act, and the act.
    var longPress: (word: String, action: @MainActor () -> Void)?
    let action: @MainActor () -> Void
    /// A press of the frame's drawn key or of its door: its box at the press is kept (PhoneFrameState.pressed), then the act.
    @MainActor func press() { guard !PhoneSwipeOwner.shared.keeps(self) else { return }; PhoneFrameState.shared.pressed(id); PhoneActClock.run(id, action) }   // KS1-B2: kept in a finger's pop window, run at the arrival
}

/// A key's sign ink: the bar's label ink, or the accent (the only drawn case: the open mail's first foot key).
enum PhoneKeyTone: Sendable {
    case plain, accent
}

/// One screen's keys, in slot order. `keys(in:)` gives the keys of a slot as the screen listed them. `fieldAccessory` is the key drawn at the
/// field's right end (the dictation microphone), id `<field id>.mic`.
struct PhoneKeySet {
    let surface: String
    let keys: [PhoneKey]
    var fieldAccessory: PhoneKey?
    /// A second sign of the field, with its own id and act, drawn before the microphone (the reply's draft sign, `I.spark`, frames 23, 24).
    var fieldSign: PhoneKey?
    /// The foot field takes typing (PhoneFootFindField) when the screen gives its words and focus here; nil: the button form.
    var find: PhoneFootFind?

    func keys(in slot: PhoneKeySlot) -> [PhoneKey] { keys.filter { $0.slot == slot } }
    var field: PhoneKey? { keys(in: .field).first }
    var fieldKey: PhoneKey? { keys(in: .fieldKey).first }

    /// The column's keys top to bottom above the foot (a nil marks the space). The field's key is not among them: it stands at the
    /// column's foot, level with the field (red 1, F3; the Duo board `check-a1`), so it is drawn by the foot row, last in rule-1 order.
    var column: [PhoneKey?] {
        PhoneKeySlot.columnOrder.filter { $0 != .fieldKey }
            .flatMap { slot -> [PhoneKey?] in slot == .space ? [nil] : keys(in: slot).map { Optional($0) } }
    }

    /// Every key the user can press on this screen, the field's accessory included (the socket's clicks).
    var pressable: [PhoneKey] { keys + keys.flatMap(\.menu) + (fieldAccessory.map { [$0] } ?? []) + (fieldSign.map { [$0] } ?? []) }

    /// The phone's foot is drawn only around a field (layout D: way-out, FIELD, field key; frames 49 to 51 draw back, field, one key). A set with no
    /// field (a screen that draws its own foot: contacts and notes until they hand `find`, a person's page, the reply) gives the frame no foot: its
    /// way-out alone was drawn as a round key centred over the screen's own field (lead, 20 Nov, every contacts and notes picture). The way-out
    /// still serves the top line's back. The closed Duo's column is not this rule.
    var drawsFoot: Bool { field != nil }

    /// The typing field holds the keyboard (the screen says "finding"): the foot draws the raised field alone (PhoneFootFindField).
    var findRaised: Bool { find?.focused.wrappedValue ?? false }

    /// The foot bar's three places, left to right; a slot the screen did not fill stays empty.
    var foot: [PhoneKey] { PhoneKeySlot.footOrder.compactMap { keys(in: $0).first } }

    /// A key's ax id from the screen's surface word (`iphone-inbox` gives `iphone-inbox.key.way-out`).
    static func id(_ surface: String, _ slot: PhoneKeySlot, index: Int? = nil) -> String {
        surface + ".key." + slot.rawValue + (index.map { "." + String($0) } ?? "")
    }
}

/// Where each screen's keys are registered, once, from its part (today the inbox's set is registered by this part: PhoneFrameRegistration).
/// The keys are read for the screen on top (`AppModel.surface`); a screen with no set, or whose provider answers nil (the inbox while it
/// selects, a first start), draws no bar.
@MainActor
enum PhoneFrameKeys {
    /// THE word the frame's keys, doors and grounds follow: the stack's TOP (the router's `nav.surfaceName`: the sheet up, else the search, else
    /// the last route), never `AppModel.surface`, which several parts write and the last pane to appear wins (lead, 20 Nov: on the opened Duo
    /// the inbox's pane wrote `iphone-inbox` over the open mail's word, so the column held the inbox's keys and the mail's field was no door).
    static var topSurface: String { PhoneRouter.shared.nav.surfaceName }

    /// THE BAR'S OWNER (the lead, film q13 of c3283f4c7: at the press on Reply the mail's foot keys went and an empty bar, then the reply's tools
    /// line, stood on the unmoved mail before the card): while a cover (the reply) is on top and its card has not yet stood over the foot
    /// (PhoneFrameState.footHanded, latched at the first frame the card's top reaches the foot's top), the foot and the column keep the keys of
    /// the screen UNDER the cover; from that frame on, the top's. The way back needs no rule: the route leaves at the press, the top is the mail.
    static var footSurface: String {
        let nav = PhoneRouter.shared.nav
        // THE SEARCH OWNS THE KEYS WHILE IT IS UP ON THE OPENED DUO (the owner, 23 Nov, O3 "Search with a live preview": the column showed the
        // right half's mail keys): two panes, the search open, a mail on the right: Cancel, Filter, Save. The closed Duo is unchanged (a result
        // opened there covers the search, and its keys are the mail's)
        if let held = PhoneSwipeOwner.shared.word { return held }; if searchOwnsKeys { return "iphone-search" }   // KS1-B: a finger's finished pop holds the destination's keys
        guard nav.sheet == nil, PhoneCover.isCover(nav.top), !PhoneFrameState.shared.footHanded, PhoneFrameState.shared.context.arrangement != PhoneArrangementRule.twoPanes,
              let under = PhoneCover.stacked(nav.path).last else { return topSurface }
        return under.surfaceName
    }

    /// Two panes and the search up (the inbox searching under a pushed mail): the search's key set is the column's and the list pane's.
    static var searchOwnsKeys: Bool {
        let nav = PhoneRouter.shared.nav
        return PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes && nav.searching && nav.top != .inbox && nav.sheet == nil
    }

    private static var providers: [String: @MainActor () -> PhoneKeySet?] = [:]
    /// What another part adds to every screen's keys (the duo-column part: the wheel and the Undo key while the closed Duo's column is up).
    private static var adjusters: [@MainActor (PhoneKeySet) -> PhoneKeySet] = []

    /// A card another part draws beside the column's keys while it has something to say (the duo-column part: the mail under the wheel, M8).
    static var columnCard: (@MainActor () -> AnyView)?

    /// Registered once, from a part's registration.
    static func adjust(_ f: @escaping @MainActor (PhoneKeySet) -> PhoneKeySet) { adjusters.append(f) }

    /// `surface` is the screen's `AppModel.surface` word. A second set for one surface is kept out and named in PhoneRegistry.conflicts.
    static func add(surface: String, keys: @escaping @MainActor () -> PhoneKeySet?) {
        guard providers[surface] == nil else { PhoneRegistry.conflicts.append("keys " + surface); return }
        providers[surface] = keys
    }

    static func keys(for surface: String) -> PhoneKeySet? {
        PhoneRegistry.registerAll()
        guard let set = providers[surface]?() else { return nil }
        return adjusters.reduce(set) { $1($0) }
    }

    static var surfaces: [String] { PhoneRegistry.registerAll(); return providers.keys.sorted() }
}
