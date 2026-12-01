import Foundation

/// The inbox's keys for the frame (screen 9; the closed Duo's column in the accepted drawing: Mailboxes, Filter, Select, Compose at the foot;
/// the field searches). Registered by this part (InboxPhoneRegistration), taken over from the frame's first set (lead's note 1; the frame's
/// line leaves with _captures/inbox/outside-owns.patch). The three-dot "More" of the first set is gone (lead's note 2): Settings is reached
/// from the Mailboxes screen's foot; "Edit split tabs" and "Rules" had no act and are not drawn (note 3; docs/lanes/inbox.md questions).
/// While the inbox selects on a plain phone, its own selection bar takes the foot and the frame draws no keys. On the closed iPhone Duo (the frame
/// draws the side column) the selection's keys go to the column instead (Duo board d.mjs:26 `select`; 70: the foot keeps the search field).
@MainActor
enum InboxPhoneKeys {
    static func set() -> PhoneKeySet? {
        let state = InboxPhoneState.shared
        if state.selecting { return inColumn(PhoneFrameState.shared.context) ? selection(state) : nil }
        // the long-press menu dims the whole screen (drawing 11): no foot is drawn under its veil, and none can be pressed through it
        if state.peek != nil { return nil }
        let surface = InboxPhoneActs.surface
        let id = { (slot: PhoneKeySlot, index: Int?) in PhoneKeySet.id(surface, slot, index: index) }
        let filter = id(.tools, 0)
        // The filter key's items, the inbox menu's own choices (This account only named, and absent with no account), each pressable on the
        // socket by its own id (the frame draws a key's menu, PhoneKey.menu). A word already read through Words.text reads back as itself.
        let filters = InboxPhoneActs.filterChoices(in: AppModel.shared).map { c in
            PhoneKey(id: filter + "." + c.filter.rawValue, slot: .tools, symbol: c.filter.symbol, word: c.word) { state.pick(c.filter, account: c.account) }
        }
        // The dictation microphone at the field's right end: the search opens, where the keyboard's own dictation key is (the frame's rule).
        let mic = PhoneKey(id: id(.field, nil) + ".mic", slot: .field, symbol: "mic", word: "Dictate a search") { PhoneRouter.shared.openSearch() }
        return PhoneKeySet(surface: surface, keys: [
            PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "tray", word: "Mailboxes") { PhoneRouter.shared.showMailboxes() },
            PhoneKey(id: filter, slot: .tools, symbol: "line.3.horizontal.decrease", word: "Filter", menu: filters) { state.filterMenu = true },
            PhoneKey(id: id(.tools, 1), slot: .tools, symbol: "checkmark.circle", word: "Select") { state.startSelecting() },
            PhoneKey(id: id(.field, nil), slot: .field, symbol: "magnifyingglass", word: "Search or type a command") { PhoneRouter.shared.openSearch() },
            PhoneKey(id: id(.fieldKey, nil), slot: .fieldKey, symbol: "square.and.pencil", word: "Compose") { PhoneRouter.shared.compose() },
        ], fieldAccessory: mic)
    }

    /// The frame puts THE INBOX'S keys in the system's column: an edge is reported, the placement is `own` (the reading the open mail makes),
    /// and on the two panes only while the inbox is the stack's top (ruling D2: the list in the right half, the closed screen's place, its keys
    /// in the column once; the lead's device run of 77994a6b0 read Select and Filter twice). With a mail on top the column holds the mail's
    /// keys and the list in the left half keeps its own top and bar (drawing O1).
    static func inColumn(_ c: PhoneFrameContext) -> Bool {
        c.columnEdge != nil && c.columnPlace == .own
            && (c.arrangement != PhoneArrangementRule.twoPanes || PhoneFrameKeys.topSurface == InboxPhoneActs.surface)
    }

    /// Select mode in the column, the drawing's order (d.mjs:26): Cancel, Done in the accent, Snooze, Label, the gap, More. Done is the open
    /// mail's key (ThreadPhoneKeys: the check sign, "Done", `tone: .accent`, no filled circle; d.mjs `key("check", "Done", "a")`). Each key calls the
    /// selection's own act, the one the phone's selection bar calls (InboxPhoneSelectBar); More holds the bar's Unread and its More items.
    /// The foot keeps the search field (d.mjs:70 `fld(sph)`); "N selected" is the page's.
    static func selection(_ state: InboxPhoneState) -> PhoneKeySet {
        let m = AppModel.shared
        let surface = InboxPhoneActs.surface
        let id = { (slot: PhoneKeySlot, index: Int?) in PhoneKeySet.id(surface, slot, index: index) }
        let more = id(.bar, nil)
        let unread = PhoneKey(id: more + ".read", slot: .bar, symbol: InboxDrawnSigns.read, word: state.selectionMarksRead(m) ? "Read" : "Unread") {
            state.actOnSelection(.read, in: m)
        }
        let items = [unread] + InboxPhoneActs.selectionMore(in: m).map { i in PhoneKey(id: i.id, slot: .bar, symbol: i.symbol, word: i.word) { i.act() } }
        return PhoneKeySet(surface: surface, keys: [
            PhoneKey(id: id(.wayOut, nil), slot: .wayOut, symbol: "xmark", word: "Cancel") { state.stopSelecting() },
            PhoneKey(id: id(.act, nil), slot: .act, symbol: SwipeAction.archive.symbol, word: SwipeAction.archive.title, tone: .accent) {
                state.actOnSelection(.archive, in: m)
            },
            PhoneKey(id: id(.tools, 0), slot: .tools, symbol: SwipeAction.snooze.symbol, word: SwipeAction.snooze.title) { state.actOnSelection(.snooze, in: m) },
            PhoneKey(id: id(.tools, 1), slot: .tools, symbol: SwipeAction.label.symbol, word: SwipeAction.label.title) { state.actOnSelection(.label, in: m) },
            PhoneKey(id: more, slot: .bar, symbol: "ellipsis", word: "More", menu: items) { state.selectionMore.toggle() },
            PhoneKey(id: id(.field, nil), slot: .field, symbol: "magnifyingglass", word: "Search or type a command") { PhoneRouter.shared.openSearch() },
        ])
    }
}
