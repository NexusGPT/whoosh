import Foundation

/// The Duo's open mail in the column (board iphone-duo-s1, d.mjs:23 and :28):
/// - closed, C2 `K.mail = [Back, Done (accent), the rocker "1 of 23", a gap, Snooze, More]`;
/// - opened, the list beside the mail: THE CLOSED SCREEN'S LIST with Hide list in Back's slot (the owner, 21 Nov 10:5x: the opened half placed
///   as the closed screen, so the system's blurred picture fades without a double image; the lead's pair hinge-x4: the board's O1 Label key
///   squeezed the keys between). Label stays in More, as closed; only the upright split's top row (O4) carries it.
/// The reply field stays at the foot with the draft sign and the microphone. Composed from the open mail part's own set and doors: its Done,
/// More, reply field, sign and microphone are its keys as they are; Back, the pair, Label and Snooze run its doors (DuoDoors); Hide list runs
/// the panes part's act when it has registered one (DuoPanesHook), and is not drawn while it has none (no dead key). The column only.
@MainActor
enum DuoMailKeys {
    /// Drawing O4 (the opened Duo turned upright, d.mjs:90 `upTop`): the mail half's top row, read by the frame WITHOUT the column. The same
    /// keys as O1, with the same ids and acts (this set, never a second copy), in the top row's order: up, down (the down key's `note` is
    /// "n of N", drawn after the pair), then the sideways cap: Done, Snooze, Label, More. Nil while no mail is open (the open mail's set is nil).
    static func upright(_ m: AppModel) -> [PhoneKey]? {
        guard let own = ThreadPhoneKeys.set() else { return nil }
        let keys = set(from: own, m, opened: true, label: true).keys
        let up = keys.filter { $0.slot == .tools }   // the pair, up then down
        let done = keys.filter { $0.slot == .act }
        let bar = keys.filter { $0.slot == .bar }    // Label, Snooze
        let more = keys.filter { $0.slot == .fieldKey }
        return up + done + bar.filter { $0.id.hasSuffix(".key.snooze") } + bar.filter { $0.id.hasSuffix(".key.label") } + more
    }

    /// Which set is drawn: "C2", "O1", or "" (the state line says it).
    static func name(opened: Bool) -> String { opened ? "O1" : "C2" }

    static func set(from own: PhoneKeySet, _ m: AppModel, opened: Bool = false, label: Bool = false) -> PhoneKeySet {
        let s = own.surface
        var keys: [PhoneKey] = []
        if !opened {
            keys.append(PhoneKey(id: s + ".key.back", slot: .wayOut, symbol: "chevron.left", word: "Back") { _ = DuoDoors.open(DuoDoors.back, AppModel.shared) })
        } else if DuoPanesHook.hideList != nil {
            keys.append(PhoneKey(id: s + ".key.hide-list", slot: .wayOut, symbol: "sidebar.left", word: DuoPanesHook.word) { _ = DuoPanesHook.hideList?() })
        }
        if let done = own.keys(in: .wayOut).first {   // the part's Done, in the act's place and its accent (drawn `key("check", "Done", "a")`)
            keys.append(PhoneKey(id: done.id, slot: .act, symbol: done.symbol, word: done.word, prominent: done.prominent, tone: done.tone, action: done.action))
        }
        keys += DuoWheel.shared.keys(surface: s, place: ThreadPhoneState.shared.position(m).map { ThreadPhoneWords.position($0.index, $0.count) })
        if label {
            keys.append(PhoneKey(id: s + ".key.label", slot: .bar, symbol: "tag", word: "Label") { _ = DuoDoors.more(DuoDoors.label, AppModel.shared) })
        }
        keys.append(PhoneKey(id: s + ".key.snooze", slot: .bar, symbol: "clock", word: "Snooze") { _ = DuoDoors.more(DuoDoors.snooze, AppModel.shared) })
        keys += own.keys.filter { $0.slot == .fieldKey || $0.slot == .field }   // More, and the reply field
        return PhoneKeySet(surface: s, keys: keys, fieldAccessory: own.fieldAccessory, fieldSign: own.fieldSign, find: own.find)
    }
}
