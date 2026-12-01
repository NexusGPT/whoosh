import Foundation

/// What an intent does once it runs: it opens a screen through the router's own doors and fills what the screen holds. It never opens a stack of its own
/// (docs/IPHONE-CONTRACT.md section 0): the search is the inbox's in-place search, the composer is the phone's composer sheet.
@MainActor
enum IntentsPhoneDoors {
    /// "Search my mail": the search opens, the words go in its field, the results follow (the search model runs them on its next turn).
    static func searchMail(words: String) {
        PhoneRouter.shared.openSearch()
        AppModel.shared.typed = words.trimmingCharacters(in: .whitespacesAndNewlines)
        SearchPhoneModel.shared.typedChanged()
    }

    /// "New message to": the composer opens as a new message with the person in To. An address becomes the chip; a name is left in the To field as typed,
    /// so the composer's own suggestions offer the matching people. A draft left open comes back as it was (the composer's rule), and the address joins it once.
    static func newMessage(to recipient: String) {
        PhoneRouter.shared.compose()
        let who = recipient.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !who.isEmpty else { return }
        let model = ComposerModel.shared
        if who.contains("@") {
            if !model.to.contains(who) { model.to.append(who) }
        } else {
            model.toInput = who
        }
    }
}
