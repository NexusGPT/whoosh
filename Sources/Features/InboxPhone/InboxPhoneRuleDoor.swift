import Foundation

/// "Create a rule from this message" in the long-press menu (drawing 11, after Why here?, before Junk; the Mac's RuleFromMessage: Settings,
/// Decisions, the "Which tab" page with a new rule first, its condition the row's sender). The phone's "Which tab" page is the AI settings
/// part's: that part sets `open` once, at its registration. Until it does, the line is not drawn and its door does nothing (no dead control).
@MainActor
enum InboxPhoneRuleDoor {
    /// Set by the AI settings part: open its decision page "which-tab" with a new rule first, its condition `from <senderAddress>`, the
    /// draft open for editing; true when the page is shown.
    static var open: ((_ senderAddress: String) -> Bool)?

    /// The menu's line for row `r`, or nil (no call registered yet, or a mail with no sender address).
    static func item(_ r: InboxRow, base: String) -> InboxMenuItem? {
        guard let open, !r.senderAddress.isEmpty else { return nil }
        // the Mac's own words (RuleFromMessage.title) and the drawn sign (g1.mjs screen 11: ["Create a rule from this message", "filter"])
        return InboxMenuItem(id: base + "rule", word: Words.text("Create a rule from this message"), symbol: "line.3.horizontal.decrease") {
            InboxPhoneState.shared.peek = nil
            _ = open(r.senderAddress)
        }
    }
}
