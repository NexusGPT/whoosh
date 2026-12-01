import SwiftUI

/// The labels screen's keys, registered ONCE with the frame (PhoneFrameKeys; docs/IPHONE-CONTRACT.md section 3). The frame draws the way out, the
/// field and the field's key as the foot bar on the phone, and every key in its column on the closed Duo. The act and the tools are drawn by the
/// screen on the phone (LabelsTopBar), under the key's own id, and by the frame in the Duo's column; a key is never drawn twice.
/// One set per page on top: the list, a label, a step, the preview, a label's mail. A contact's page (the people part's view) has the way out only.
@MainActor
enum LabelsPhoneKeys {
    static let surface = LabelsContactsPhoneState.surface

    /// The ax id of a slot's key: `iphone-labels-contacts.key.<slot>`, tools `.key.tools.<i>`.
    static func id(_ slot: PhoneKeySlot, _ index: Int? = nil) -> String { PhoneKeySet.id(surface, slot, index: index) }

    static func set() -> PhoneKeySet? {
        let s = LabelsContactsPhoneState.shared, m = AppModel.shared
        let back = PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "chevron.left", word: "Back") { _ = s.back(m) }
        let search = PhoneKey(id: id(.field), slot: .field, symbol: "magnifyingglass", word: "Search or type a command") { PhoneRouter.shared.openSearch() }
        // The command field's dictation microphone (frame 45 draws one): the search opens, where the keyboard's own dictation key is, as the inbox does.
        let mic = PhoneKey(id: id(.field) + ".mic", slot: .field, symbol: "mic", word: "Dictate a search") { PhoneRouter.shared.openSearch() }
        switch s.path.last {
        case nil:
            // unit L1.2: the foot field takes the typing, as the people part's (a tap: the caret and the keyboard; the words filter the list)
            let find = PhoneFootFind(text: Binding(get: { s.find }, set: { s.find = $0 }),
                                     focused: Binding(get: { s.finding }, set: { if AppModel.shared.surface == surface { s.finding = $0 } }))
            return PhoneKeySet(surface: surface, keys: [
                s.finding ? PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "xmark", word: "Cancel") { s.endFind() }
                          : PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "chevron.left", word: "Back") { _ = s.back(m) },
                PhoneKey(id: id(.tools, 0), slot: .tools, symbol: s.editing ? "checkmark" : "pencil", word: s.editing ? "Done" : "Edit") { s.toggleEditing() },
                PhoneKey(id: id(.field), slot: .field, symbol: "magnifyingglass", word: "Find a label, or New label…") { s.beginFind() },
                PhoneKey(id: id(.fieldKey), slot: .fieldKey, symbol: "plus", word: "New label") { _ = s.newLabel(m, name: s.find) },
            ], find: find)
        case .label(let lid)?:
            let can = s.editor.canWrite
            return PhoneKeySet(surface: surface, keys: [
                back,
                PhoneKey(id: id(.act), slot: .act, symbol: "checkmark", word: "Save", prominent: can) { _ = s.save() },
                search,
                PhoneKey(id: id(.fieldKey), slot: .fieldKey, symbol: "eye", word: "Preview") { s.push(.preview(lid)) },
            ], fieldAccessory: mic)
        case .entry?, .ai?, .exit?:
            return PhoneKeySet(surface: surface, keys: [
                back,
                PhoneKey(id: id(.act), slot: .act, symbol: "checkmark", word: "Done", prominent: true) { _ = s.back(m) },
                search,
            ], fieldAccessory: mic)
        case .preview?, .mail?:
            return PhoneKeySet(surface: surface, keys: [back, search], fieldAccessory: mic)
        case .contact?:
            return PhoneKeySet(surface: surface, keys: [back])      // the way out only: the page's find ("Search this sender's mail") is the people part's, not reachable from here
        }
    }
}
