import SwiftUI

/// Screen 56, Settings > Decisions (drawing 56): the ENGINE as one line that opens its page, what Whoosh decides (one line per decision page),
/// then the corrections.
struct SettingsAIPhoneDecisions: View {
    private let m = AppModel.shared
    @State private var store = AISettingsStore.shared
    @State private var state = SettingsAIPhoneState.shared
    @State private var status = AISetupStatus.shared

    var body: some View {
        SAIPage(title: AIWords.navDecisions, titleAx: "iphone-settings-ai.decisions.title") {
            SAIEngineLine(m: m)
            SAISection(title: AIWords.filesTitle)
            SettingsPhoneCard {
                ForEach(Array(store.pages.enumerated()), id: \.element.id) { i, p in
                    SAIRow(ax: "iphone-settings-ai.decisions.page." + p.id, title: Words.text(p.title), value: AIWords.entries(p.entries.count), hair: i > 0) {
                        state.open(.decision(p.id))
                    }
                }
            }
            SAICorrectionsBlock()   // at the page's end, as drawn (56); the page is short enough that it stands in view without a scroll on the phone
            SAINote(text: AIWords.decisionsLead)
        }
        .task { store.syncFromCore(); store.seedLabels(); status.refresh() }
        .accessibilityIdentifier("iphone-settings-ai.decisions")
    }

}

/// Screen 57, one decision page: one ordered list (rules, the model entry, the default last), each entry ONE line; the first match wins. The page
/// says the Mac's one sentence (AIHeader's lead, DecisionPageView.swift:19); the switch, the question and where it goes are on the entry's own page.
/// Edit shows the order keys.
struct SettingsAIPhoneDecisionPage: View {
    let pageId: String
    @State private var store = AISettingsStore.shared
    @State private var state = SettingsAIPhoneState.shared

    var body: some View {
        if let p = store.pageIndex(pageId) {
            let page = store.pages[p]
            SAIPage(title: Words.text(page.title), titleAx: "iphone-settings-ai.decision.title",
                    links: [SAILink(ax: "iphone-settings-ai.decision.edit", title: state.reordering ? SettingsAIPhoneWords.done : SettingsAIPhoneWords.edit) { state.reordering.toggle() }]) {
                SAINote(text: AIWords.settles(Words.text(page.settles))).accessibilityIdentifier("iphone-settings-ai.decision.lead")
                if let proposal = store.proposals[pageId] { SAIProposal(pageId: pageId, path: proposal) }
                SAITeaching(pageId: pageId)
                SettingsPhoneCard {
                    ForEach(Array(page.entries.enumerated()), id: \.element.id) { i, e in
                        SAIEntryRow(pageId: pageId, entry: e, n: i + 1, last: i == page.entries.count - 1, reordering: state.reordering)
                    }
                }
                SAIAddLine(ax: "iphone-settings-ai.decision.add-rule", title: AIWords.addRule) { store.addRule(page: pageId) }
                if !page.entries.contains(where: { $0.kind == .model }) {
                    SAIAddLine(ax: "iphone-settings-ai.decision.add-model", title: AIWords.addModel) { store.addModel(page: pageId) }
                }
                SAIPreview(pageId: pageId)
            }
            .accessibilityIdentifier("iphone-settings-ai.decision")
            .onAppear { store.section = .page(pageId); store.seedLabels() }   // a preview lands only on the page that is open (AISettingsStore.landPreview)
            .onDisappear { if state.decisionPage != pageId { store.dropPreview(page: pageId); store.section = .decisions } }
        }
    }
}

/// The preview card (drawing 57's `.meanc` titled Preview): the Mac's sentence for it and "Run it" as accent words; it runs the list as it stands
/// and writes nothing. Its rows follow in the card, then Apply, which writes what the preview showed.
struct SAIPreview: View {
    let pageId: String
    @State private var store = AISettingsStore.shared

    var body: some View {
        let st = store.previewState(pageId)
        let rows = store.previews[pageId] ?? []
        SAIMeanCard(title: SettingsAIPhoneWords.preview) {
            Text(st == .running ? AIWords.checking : AIWords.previewLead).phoneText(SAIType.mean).foregroundStyle(WhooshPalette.label)
                .fixedSize(horizontal: false, vertical: true)
            SAIInlineAct(ax: "iphone-settings-ai.decision.preview", title: SettingsAIPhoneWords.runIt) { store.runPreview(page: pageId) }
            ForEach(Array(rows.prefix(SAIMetrics.previewRows).enumerated()), id: \.element.id) { i, r in
                HStack(spacing: PhoneMetrics.groupRowGap) {
                    VStack(alignment: .leading, spacing: 0) {
                        Text(r.sender).phoneText(PhoneType.groupRow).lineLimit(1).foregroundStyle(WhooshPalette.label)
                        Text(r.subject).phoneText(SAIType.small).lineLimit(1).foregroundStyle(WhooshPalette.secondaryLabel)
                    }
                    Spacer(minLength: WhooshSpacing.s8)
                    PhoneGroupCount(words: Words.text(r.outcome)).fixedSize()
                }
                .padding(.vertical, PhoneMetrics.groupRowPadV)
                .saiHair(true)
                .accessibilityElement(children: .combine).accessibilityIdentifier("iphone-settings-ai.decision.preview.row.\(i)")
            }
            if st == .done, !rows.isEmpty {
                SAIInlineAct(ax: "iphone-settings-ai.decision.apply", title: store.applied.contains(pageId) ? AIWords.applied : AIWords.apply) { store.apply(page: pageId) }
            }
        }
        if let note = store.previewNotes[pageId] {
            SAINote(text: note).accessibilityIdentifier("iphone-settings-ai.decision.preview.note")
        }
    }
}
