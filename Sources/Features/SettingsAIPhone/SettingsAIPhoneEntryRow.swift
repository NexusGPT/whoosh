import SwiftUI

/// What an entry's line says, in the Mac's words (DecisionEntryRow.swift:56 to 82): a rule is "If <condition>" then "→ <outcome>", the model entry
/// is "Ask the model" then its trust, the default is "Otherwise" then its outcome.
@MainActor
enum SAIEntryWords {
    static func title(_ e: DecisionEntry) -> String {
        switch e.kind {
        case .rule: return "\(AIWords.ifWord) \(Words.text(e.text))"
        case .model: return AIWords.askTheModel
        case .default: return AIWords.otherwise
        }
    }

    static func sub(_ e: DecisionEntry) -> String {
        switch e.kind {
        case .rule: return "→ \(Words.text(e.outcome))"
        case .model: return e.trust.map(trust) ?? "“\(Words.text(e.text))”"
        case .default: return Words.text(e.outcome)
        }
    }

    static func trust(_ t: Int) -> String { "\(AIWords.trust) \(t) %" }

    /// The capsule at the line's right: the kind (the Mac's Rule, Model, Default), or the catalogue's Off for an entry that is off.
    static func kind(_ e: DecisionEntry) -> String { e.enabled ? kindWord(e.kind) : SettingsAIPhoneWords.off }

    static func kindWord(_ k: DecisionEntry.Kind) -> String {
        switch k {
        case .rule: return SettingsAIPhoneWords.kindRule
        case .model: return SettingsAIPhoneWords.kindModel
        case .default: return SettingsAIPhoneWords.kindDefault
        }
    }
}

/// An entry's kind as drawing 57 draws it (`.kd`): 22 high, round 7, 12 semibold; the model's in the accent on the accent tint (`.kd.ai`), every
/// other one (and Off) in the second ink on the chip ground.
struct SAIKind: View {
    let text: String
    var accent = false
    var body: some View {
        Text(text).phoneText(SAIType.kind).foregroundStyle(accent ? WhooshPalette.accent : WhooshPalette.secondaryLabel).lineLimit(1).fixedSize()
            .padding(.horizontal, SAIMetrics.kindPad).frame(height: SAIMetrics.kindHeight)
            .background(accent ? WhooshPalette.mine : WhooshPalette.fill, in: RoundedRectangle(cornerRadius: SAIMetrics.kindRadius, style: .continuous))
    }
}

/// One entry of a decision list as ONE group line (drawing 57): the number in a dark disc, the line's two lines, the kind, the grip. A tap opens the
/// entry's own page (its switch, a model entry's question and trust); the default, which has neither, opens nothing. In Edit the two order keys
/// stand where the grip was.
struct SAIEntryRow: View {
    let pageId: String
    let entry: DecisionEntry
    let n: Int
    let last: Bool
    let reordering: Bool
    @State private var state = SettingsAIPhoneState.shared

    private var ax: String { "iphone-settings-ai.decision.entry.\(n)" }

    var body: some View {
        Group {
            if reordering || entry.kind == .default {
                line.whooshAx(ax)
            } else {
                Button { guard PhoneLinePress.allowed() else { return }; state.open(.entry(pageId, entry.id)) } label: { line.contentShape(Rectangle()) }
                    .buttonStyle(SettingsRowPress()).whooshAx(ax)
            }
        }
        .saiHair(n > 1)
    }

    private var line: some View {
        SAILineBody(title: SAIEntryWords.title(entry), sub: SAIEntryWords.sub(entry), leading: { disc }) {
            if entry.kind != .default || !entry.enabled {
                SAIKind(text: SAIEntryWords.kind(entry), accent: entry.enabled && entry.kind == .model).whooshAx(ax + ".kind")
            }
            if reordering { keys } else { grip }
        }
    }

    /// `.nb2`: the number in the page's ground on a disc of the ink.
    private var disc: some View {
        Text("\(n)").phoneText(SAIType.disc).foregroundStyle(WhooshPalette.background)
            .frame(width: SAIMetrics.disc, height: SAIMetrics.disc).background(WhooshPalette.label, in: Circle())
    }

    /// `.hd`: the drag grip in the sign ink (brand.css `.s1 .hd{color:var(--glyph3);opacity:1}`).
    private var grip: some View {
        PhoneGroupSign(symbol: "line.3.horizontal", ink: WhooshPalette.tertiaryLabel).frame(width: SAIMetrics.grip, height: SAIMetrics.grip)
            .whooshAx(ax + ".grip")
    }

    @ViewBuilder private var keys: some View {
        HStack(spacing: WhooshSpacing.s4) {
            if n > 1 { key("chevron.up", ".up") { SettingsAIPhoneActs.move(pageId, from: n - 1, to: n - 2) } }
            if entry.kind != .default, n < lastRule { key("chevron.down", ".down") { SettingsAIPhoneActs.move(pageId, from: n - 1, to: n) } }
        }
    }

    /// The last place an entry may take: the default stays last, so the entry before it is the lowest.
    private var lastRule: Int { max(1, (AISettingsStore.shared.pageIndex(pageId).map { AISettingsStore.shared.pages[$0].entries.count } ?? 1) - 1) }

    private func key(_ symbol: String, _ suffix: String, _ act: @escaping () -> Void) -> some View {
        Button(action: act) {
            PhoneGroupSign(symbol: symbol, ink: WhooshPalette.accent).frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton)
                .padding(.vertical, -(PhoneMetrics.roundButton - SAIMetrics.kindHeight) / 2)
                .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle()).whooshAx(ax + suffix)
    }
}

/// One entry's own page, opened from its line: the entry with its switch (every entry but the default, as on the Mac), and for the model entry the
/// question word for word, its trust and where the question goes (the route sentence).
struct SettingsAIPhoneEntryPage: View {
    let pageId: String
    let entryId: UUID
    @State private var store = AISettingsStore.shared

    var body: some View {
        if let p = store.pageIndex(pageId), let i = store.pages[p].entries.firstIndex(where: { $0.id == entryId }) {
            let entries = store.pages[p].entries
            let e = entries[i]
            let n = i + 1
            let ax = "iphone-settings-ai.decision.entry.\(n)"
            SAIPage(title: Words.text(store.pages[p].title), titleAx: "iphone-settings-ai.entry.title") {
                SAISection(title: SAIEntryWords.kindWord(e.kind))
                SettingsPhoneCard {
                    if i < entries.count - 1 {
                        Button { guard PhoneLinePress.allowed() else { return }; SettingsAIPhoneActs.toggle(pageId, entry: e.id) } label: {
                            SAILineBody(title: SAIEntryWords.title(e), sub: SAIEntryWords.sub(e), leading: { EmptyView() }) { SAISwitch(on: e.enabled) }
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(SettingsRowPress())
                        .accessibilityAddTraits(e.enabled ? .isSelected : []).whooshAx(ax + ".enabled")
                    } else {
                        SAILineBody(title: SAIEntryWords.title(e), sub: SAIEntryWords.sub(e))
                    }
                }
                if e.kind == .model { model(e, ax) }
            }
            .accessibilityIdentifier("iphone-settings-ai.entry")
        }
    }

    /// The question sent, word for word (what is sent is what you read), its trust in the Mac's menu, and the phone's route for a question.
    @ViewBuilder private func model(_ e: DecisionEntry, _ ax: String) -> some View {
        SAISection(title: AIWords.askTheModel)
        SettingsPhoneCard {
            TextField(AIWords.askTheModel, text: Binding(get: { e.text }, set: { v in store.update(page: pageId, entry: e.id) { $0.text = v } }), axis: .vertical)
                .phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label)
                .simultaneousGesture(TapGesture().onEnded { store.questionFocus = (pageId, e.id) })
                .phoneGroupRow()
                .whooshAx(ax + ".question")
            if let t = e.trust {
                Menu {
                    ForEach(InterimTrust.levels(shipped: e.shippedTrust ?? t), id: \.1) { name, v in
                        Button("\(Words.text(name)) · \(v) %") { PhoneTouchRecord.acted(); store.update(page: pageId, entry: e.id) { $0.trust = v } }
                    }
                } label: {
                    SAILineBody(title: SAIEntryWords.trust(t), chevron: true).contentShape(Rectangle())
                }
                .saiHair(true)
                .accessibilityIdentifier(ax + ".trust")
            }
        }
        SAINote(text: SettingsAIPhoneWords.route(store.shownEngine, AppModel.shared)).whooshAx("iphone-settings-ai.decision.route")
    }
}

/// The teaching card (DECISION-MODEL.md v2 section 3), drawn as the drawings' Corrections card (`.meanc`): the count, then "Make a rule from these"
/// and "Refit the model" as accent words when they are offered.
struct SAITeaching: View {
    let pageId: String
    @State private var store = AISettingsStore.shared

    var body: some View {
        let t = store.teaching(pageId)
        if t.corrections > 0 || !t.offers.isEmpty {
            SAIMeanCard(title: SettingsAIPhoneWords.corrections) {
                if t.corrections > 0 {
                    Text(AIWords.corrections(t.corrections)).phoneText(SAIType.mean).foregroundStyle(WhooshPalette.label)
                        .accessibilityIdentifier("iphone-settings-ai.decision.corrections")
                }
                if t.offers.contains("make-rule") {
                    SAIInlineAct(ax: "iphone-settings-ai.decision.make-rule", title: AIWords.makeRuleFromThese) { _ = store.ruleFromCorrections(page: pageId) }
                }
                if t.offers.contains("refit") {
                    SAIInlineAct(ax: "iphone-settings-ai.decision.refit", title: AIWords.refitTheModel) { _ = store.refit(page: pageId) }
                }
            }
            if let note = store.refitNotes[pageId] { SAINote(text: SAICorrections.phoneNote(note)).accessibilityIdentifier("iphone-settings-ai.decision.refit.note") }
        }
    }
}

/// The model's proposed label (the Labels page): Accept adds it as a rule, Dismiss drops it.
struct SAIProposal: View {
    let pageId: String
    let path: String
    @State private var store = AISettingsStore.shared

    var body: some View {
        SAISection(title: AIWords.proposedChild)
        SettingsPhoneCard {
            SAILineBody(title: path).accessibilityIdentifier("iphone-settings-ai.decision.proposal")
            SAIRow(ax: "iphone-settings-ai.decision.proposal.accept", title: AIWords.accept, chevron: false, hair: true) { store.acceptProposal(page: pageId) }
            SAIRow(ax: "iphone-settings-ai.decision.proposal.dismiss", title: AIWords.dismiss, chevron: false, hair: true) { store.proposals[pageId] = nil }
        }
    }
}
