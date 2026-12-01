import SwiftUI

/// The keys of the people and notes screens, handed to the frame, which draws the one foot (way out, the typing field, the end key) and, on a closed
/// iPhone Duo, the side column. The field TAKES TYPING (`find:`): its words are the screen's `query`, its keyboard the screen's `finding`. While the
/// find holds the keyboard the way-out reads Cancel (it ends the find and clears its words), as the search screen's does; otherwise it is the Back.
/// On a person's page the field is the button "Search this sender's mail" (nothing is typed there).
@MainActor
enum PeoplePhoneKeys {
    /// The frame puts the keys in the system's column: an edge is reported and the placement is `own` (the same reading the search screen makes).
    static var columnUp: Bool {
        let c = PhoneFrameState.shared.context
        return c.columnEdge != nil && c.columnPlace == .own
    }

    static func people() -> PhoneKeySet? {
        let s = PeoplePhoneState.shared
        let surface = PeoplePhoneState.surface
        let id = { (slot: PhoneKeySlot) in PhoneKeySet.id(surface, slot) }
        let compose = PhoneKey(id: id(.fieldKey), slot: .fieldKey, symbol: "square.and.pencil", word: "Compose") { PhoneRouter.shared.compose() }
        if let address = s.currentAddress {
            return PhoneKeySet(surface: surface, keys: [
                PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "chevron.left", word: "Back") { _ = s.back(AppModel.shared) },
                PhoneKey(id: id(.field), slot: .field, symbol: "magnifyingglass", word: "Search this sender's mail") { _ = s.searchMail(of: address, AppModel.shared) },
                compose,
            ])
        }
        let way = s.finding
            ? PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "xmark", word: "Cancel") { s.endFind() }
            : PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "chevron.left", word: "Back") { _ = s.back(AppModel.shared) }
        let field = PhoneKey(id: id(.field), slot: .field, symbol: "magnifyingglass", word: "Find a person") { s.beginFind() }
        let find = PhoneFootFind(text: Binding(get: { s.query }, set: { s.query = $0 }),
                                 focused: Binding(get: { s.finding }, set: { if AppModel.shared.surface == surface { s.finding = $0 } }))
        return PhoneKeySet(surface: surface, keys: s.finding && !columnUp ? [way, field] : [way, field, compose], find: find)
    }

    static func notes() -> PhoneKeySet? {
        let s = NotesPhoneState.shared
        let surface = NotesPhoneState.surface
        let id = { (slot: PhoneKeySlot) in PhoneKeySet.id(surface, slot) }
        let plus = PhoneKey(id: id(.fieldKey), slot: .fieldKey, symbol: "plus", word: "New note") { _ = s.newNote(AppModel.shared) }
        let way = s.finding
            ? PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "xmark", word: "Cancel") { s.endFind() }
            : PhoneKey(id: id(.wayOut), slot: .wayOut, symbol: "chevron.left", word: "Back") { _ = s.back(AppModel.shared) }
        let field = PhoneKey(id: id(.field), slot: .field, symbol: "magnifyingglass", word: "Find a note") { s.beginFind() }
        let find = PhoneFootFind(text: Binding(get: { s.query }, set: { s.query = $0 }),
                                 focused: Binding(get: { s.finding }, set: { if AppModel.shared.surface == surface { s.finding = $0 } }))
        return PhoneKeySet(surface: surface, keys: s.finding && !columnUp ? [way, field] : [way, field, plus], find: find)
    }
}
