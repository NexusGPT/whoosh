import SwiftUI

/// Screen 59, Settings > Replies: the shared material (sources, the search prompt, the excerpts, the filter after the search, the voice, the prompt),
/// then the two uses. Every value is what the core holds (`RepliesStore`, read again when the page opens).
struct SettingsAIPhoneReplies: View {
    @State private var store = RepliesStore.shared
    @State private var state = SettingsAIPhoneState.shared
    private let P = "iphone-settings-ai.replies"

    var body: some View {
        SAIPage(title: SettingsAIPhoneWords.replies, titleAx: P + ".title") {
            SAISection(title: SettingsAIPhoneWords.sharedMaterial)
            SettingsPhoneCard {
                SAIRow(ax: P + ".sources", title: RepliesPage.sources.title, value: RepliesWords.sourcesOn(store.sources.enabledTotal)) { state.open(.sources) }
                SAIRow(ax: P + ".search-prompt", title: SettingsAIPhoneWords.searchPrompt, hair: true) { state.open(.prompt(RepliesEditorKey.retrievalPrompt.raw)) }
                SAIRow(ax: P + ".excerpts", title: RepliesWords.excerpts, value: store.retrieval.map { RepliesWords.best($0.keepN) } ?? "", hair: true) { state.open(.excerpts) }
                SAIRow(ax: P + ".filter", title: SettingsAIPhoneWords.filterAfter, value: filterValue, hair: true) { state.open(.filter) }
                SAIRow(ax: P + ".voice", title: RepliesPage.voice.title, value: voiceValue, hair: true) { state.open(.prompt(RepliesEditorKey.voiceText.raw)) }
                SAIRow(ax: P + ".prompt", title: RepliesPage.prompt.title, value: store.prompt.map { RepliesWords.versionLine($0) } ?? "", hair: true) { state.open(.prompt(RepliesEditorKey.prompt.raw)) }
            }
            SAISection(title: SettingsAIPhoneWords.uses)
            SettingsPhoneCard {
                SAIToggleRow(ax: P + ".use.auto", title: RepliesPage.auto.title, on: store.use(.auto)?.enabled ?? false) { SettingsAIPhoneActs.setUse(.auto, !(store.use(.auto)?.enabled ?? false)) }
                SAIToggleRow(ax: P + ".use.on-demand", title: RepliesPage.onDemand.title, on: store.use(.onDemand)?.enabled ?? false, hair: true) { SettingsAIPhoneActs.setUse(.onDemand, !(store.use(.onDemand)?.enabled ?? false)) }
            }
            if let why = store.error { SAINote(text: why).accessibilityIdentifier(P + ".error") }
        }
        .task { store.load() }
        .accessibilityIdentifier(P)
    }

    private var filterValue: String { store.retrieval?.aiFilterQuestion == nil ? AIWords.engineOff : SettingsAIPhoneWords.on }
    private var voiceValue: String { (store.voice?.toneText ?? "").isEmpty ? SettingsAIPhoneWords.notSet : SettingsAIPhoneWords.yours }
}

/// The excerpts: how many a question brings, how big each is, how many are kept, and what comes with each.
struct SettingsAIPhoneExcerpts: View {
    @State private var store = RepliesStore.shared
    private let P = "iphone-settings-ai.excerpts"

    var body: some View {
        SAIPage(title: RepliesWords.excerpts, titleAx: P + ".title") {
            if let r = store.retrieval {
                SettingsPhoneCard {
                    menu(P + ".per-question", RepliesWords.perQuestion, "\(r.excerptsPerQuestion)",
                         RepliesChoices.with(RepliesChoices.perQuestion, r.excerptsPerQuestion).map { ("\($0)", $0) }) { store.setRetrieval(.excerptsPerQuestion(n: $0)) }
                    menu(P + ".size", hair: true, RepliesWords.excerptSize, RepliesWords.size(r.excerptSize),
                         [ExcerptSize.sentence, .paragraph, .section].map { (RepliesWords.size($0), $0) }) { store.setRetrieval(.excerptSize(size: $0)) }
                    menu(P + ".keep", hair: true, RepliesWords.keep, RepliesWords.best(r.keepN),
                         RepliesChoices.with(RepliesChoices.keep, r.keepN).map { (RepliesWords.best($0), $0) }) { store.setRetrieval(.keepN(n: $0)) }
                }
                SAISection(title: RepliesWords.attached)
                SettingsPhoneCard {
                    ForEach(Array(RepliesField.allCases.enumerated()), id: \.element) { i, f in
                        SAIToggleRow(ax: P + ".field." + f.rawValue, title: RepliesWords.field(f), on: RepliesWords.isOn(f, r.attachedFields), hair: i > 0) { store.toggleField(f) }
                    }
                }
            } else {
                SAINote(text: RepliesWords.notReady).accessibilityIdentifier(P + ".empty")
            }
            if let why = store.error { SAINote(text: why).accessibilityIdentifier(P + ".error") }
        }
        .task { store.load() }
        .accessibilityIdentifier(P)
    }

    /// A group line whose value is picked from a menu of (word, value) lines; a pick calls `pick` with the value. The menu's word keeps the line at
    /// its drawn height (the 44 point target is taken back by its pad).
    private func menu<T>(_ ax: String, hair: Bool = false, _ title: String, _ value: String, _ lines: [(String, T)], pick: @escaping (T) -> Void) -> some View {
        HStack(spacing: PhoneMetrics.groupRowGap) {
            Text(title).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1)
            Spacer(minLength: WhooshSpacing.s8)
            Menu {
                ForEach(Array(lines.enumerated()), id: \.offset) { j, l in
                    Button(l.0) { guard PhoneLinePress.allowed() else { return }; PhoneTouchRecord.acted(); pick(l.1) }.accessibilityIdentifier(ax + ".\(j)")
                }
            } label: {
                HStack(spacing: WhooshSpacing.s4) {
                    Text(value).phoneText(SAIType.act).foregroundStyle(WhooshPalette.accent).lineLimit(1)
                    PhoneGroupSign(symbol: "chevron.up.chevron.down", ink: WhooshPalette.accent)
                }
                .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                .padding(.vertical, -(PhoneMetrics.roundButton - SAIType.act.lineHeight) / 2)
            }
            .accessibilityIdentifier(ax)
        }
        .phoneGroupRow()
        .saiHair(hair)
    }
}

/// The filter after the search: the question each passage must answer yes to, or none.
struct SettingsAIPhoneFilter: View {
    @State private var store = RepliesStore.shared
    @State private var text = ""   // local-ui: the words being typed
    private let P = "iphone-settings-ai.filter"

    var body: some View {
        SAIPage(title: SettingsAIPhoneWords.filterAfter, titleAx: P + ".title") {
            SAINote(text: RepliesWords.aiFilterLine).accessibilityIdentifier(P + ".lead")
            SettingsPhoneCard {
                TextField(RepliesWords.aiFilterHint, text: $text, axis: .vertical).phoneText(PhoneType.groupRow)
                    .phoneGroupRow().whooshAx(P + ".field")
                SAIRow(ax: P + ".save", title: AIWords.save, chevron: false, hair: true) { save() }
                SAIRow(ax: P + ".off", title: RepliesWords.noFilter, chevron: false, hair: true) { store.setRetrieval(.aiFilterQuestion(question: nil)); text = "" }
            }
            SAINote(text: store.retrieval?.aiFilterQuestion.map { RepliesWords.quoted($0) } ?? AIWords.engineOff).accessibilityIdentifier(P + ".state")
            if let why = store.error { SAINote(text: why).accessibilityIdentifier(P + ".error") }
        }
        .task { store.load(); text = store.retrieval?.aiFilterQuestion ?? "" }
        .accessibilityIdentifier(P)
    }

    private func save() {
        let q = text.trimmingCharacters(in: .whitespacesAndNewlines)
        store.setRetrieval(.aiFilterQuestion(question: q.isEmpty ? nil : q))
    }
}
