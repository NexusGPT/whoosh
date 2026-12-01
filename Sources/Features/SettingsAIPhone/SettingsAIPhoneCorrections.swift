import SwiftUI

/// Screen 56's Corrections block, as the drawing shows it ("7 corrections since Monday. Make a rule, Refit"): the count over every page and the two links the
/// Mac's decision pages carry (AIWords.makeRuleFromThese, AIWords.refitTheModel), each calling the Mac's own store act. A link answers for the first page whose
/// teaching offers it (the same offers the Mac's banner reads: `AISettingsStore.teaching`); "Make a rule" then opens that page on its new rule.
@MainActor
enum SAICorrections {
    private static var ai: AISettingsStore { .shared }

    static var total: Int { ai.pages.reduce(0) { $0 + ai.teaching($1.id).corrections } }

    static func page(offering offer: String) -> String? { ai.pages.first { ai.teaching($0.id).offers.contains(offer) }?.id }

    static var canMakeRule: Bool { page(offering: "make-rule") != nil }
    static var canRefit: Bool { page(offering: "refit") != nil }

    /// What the engine said to "Refit the model" (the Mac's caption sentence), from the page it was asked on.
    static var refitNote: String? { ai.pages.compactMap { ai.refitNotes[$0.id] }.first.map(phoneNote) }

    /// The Mac's sentence says "on this Mac"; on the phone the same refusal says it without a device (a Mac word never stands on the phone).
    static func phoneNote(_ note: String) -> String { note == AIWords.refitNotOnThisMac ? SettingsAIPhoneWords.refitNotYet : note }

    @discardableResult
    static func makeRule() -> Bool {
        guard let id = page(offering: "make-rule"), ai.ruleFromCorrections(page: id) else { return false }
        SettingsAIPhoneState.shared.open(.decision(id))
        return true
    }

    @discardableResult
    static func refit() -> Bool {
        guard let id = page(offering: "refit") else { return false }
        return ai.refit(page: id)
    }
}

/// The Corrections card (drawing 56's `.meanc`): its small title inside, then ONE sentence: the count, then the offered links as accent words
/// joined by a dot ("7 corrections since Monday. Make a rule · Refit"), wrapping only where the Mac's longer words need it. Absent when there is
/// nothing to teach.
struct SAICorrectionsBlock: View {
    @State private var store = AISettingsStore.shared

    var body: some View {
        let n = SAICorrections.total
        let rule = SAICorrections.canMakeRule, refit = SAICorrections.canRefit
        if n > 0 || rule || refit {
            SAIMeanCard(title: SettingsAIPhoneWords.corrections) {
                FlowLayout(spacing: SAIMetrics.wordGap, lineSpacing: 0) {
                    if n > 0 {
                        Text(AIWords.corrections(n) + ((rule || refit) ? "." : "")).phoneText(SAIType.mean).foregroundStyle(WhooshPalette.label)
                            .whooshAx("iphone-settings-ai.decisions.corrections")
                    }
                    if rule {
                        SAIInlineAct(ax: "iphone-settings-ai.decisions.make-rule", title: AIWords.makeRuleFromThese) { _ = SAICorrections.makeRule() }
                    }
                    if rule && refit { Text("·").phoneText(SAIType.mean).foregroundStyle(WhooshPalette.label).accessibilityHidden(true) }
                    if refit {
                        SAIInlineAct(ax: "iphone-settings-ai.decisions.refit", title: AIWords.refitTheModel) { _ = SAICorrections.refit() }
                    }
                }
            }
            if let note = SAICorrections.refitNote { SAINote(text: note).accessibilityIdentifier("iphone-settings-ai.decisions.refit.note") }
        }
    }
}
