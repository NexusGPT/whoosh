import SwiftUI

/// Screen 62, Settings > Search: the search model (its true state, a download whoever started it), and the index ("N of M mails ready").
/// The line follows the store (`MeaningLineModel`): it re-reads when the page opens and on every change the store announces, so a download started
/// elsewhere, or by a launch that resumed it, shows here (SPEC A135) and the line never says "not downloaded" while one runs (A134).
struct SettingsAIPhoneSearch: View {
    private let m = AppModel.shared
    private let line = MeaningLineModel.shared
    @State private var status = AISetupStatus.shared
    private let P = "iphone-settings-ai.search"

    var body: some View {
        let s = line.state
        SAIPage(title: SettingsAIPhoneWords.search, titleAx: P + ".title") {
            SAISection(title: AIWords.searchByMeaning)
            SettingsPhoneCard { modelLine(s) }
            if let missing = SettingsAIPhoneMissing.line(.meaning, m) { SAIMarkLine(line: missing, ax: P + ".mark") }
            SAIIndexCard(state: s)
        }
        .task { line.open(); status.refresh(); SAIIndexCount.shared.open() }
        .onDisappear { SAIIndexCount.shared.close() }   // X1.2: nothing runs while the page is closed
        .accessibilityIdentifier(P)
    }

    /// The search model as ONE line (drawing 62): the magnifier tile, "Search model", the state on the second line, and the act the state offers as
    /// words at the right (Download or Retry, Cancel while it runs), never a capsule button; the line is the act's control. Ready offers none: the
    /// Mac's row has no Remove (MeaningSetupRow.swift, ModelSetupRow's buttons are Download, Retry and Cancel).
    @ViewBuilder private func modelLine(_ s: MeaningModelState) -> some View {
        let size = AttachmentSize.words(line.store.spec.totalBytes)
        switch s {
        case .ready:
            lineBody(SettingsAIPhoneWords.readyOnPhone, trail: .none)
                .accessibilityElement(children: .combine).whooshAx(P + ".model")
        case .notDownloaded:
            act(P + ".download", lineBody(SettingsAIPhoneWords.notOnPhone(size), trail: .act(s.button ?? AIWords.layaDownload))) { SettingsAIPhoneActs.downloadSearchModel() }
        case .failed(let why):
            act(P + ".download", lineBody(why, warn: true, trail: .act(s.button ?? AIWords.retry))) { SettingsAIPhoneActs.downloadSearchModel() }
        case .downloading(let got, let total):
            let all = total > 0 ? total : line.store.spec.totalBytes
            VStack(spacing: 0) {
                act(P + ".cancel", lineBody(AIWords.downloadingOf(AttachmentSize.words(got), AttachmentSize.words(all)), trail: .act(AIWords.cancel))) { SettingsAIPhoneActs.cancelSearchModel() }
                SAIBar(fraction: all > 0 ? Double(got) / Double(all) : 0)
                    .padding(.horizontal, PhoneMetrics.groupRowLead).padding(.top, -SAIMetrics.barTop)
            }
        }
    }

    private func lineBody(_ sub: String, warn: Bool = false, trail: SAITrail) -> some View {
        SAILineBody(title: SettingsAIPhoneWords.searchModel, sub: sub, subWarn: warn, subLines: 2, trail: trail) { SAITile(symbol: "magnifyingglass") }
    }

    private func act(_ ax: String, _ label: some View, _ action: @escaping () -> Void) -> some View {
        Button(action: { if PhoneLinePress.allowed() { action() } }) { label.contentShape(Rectangle()) }
            .buttonStyle(SettingsRowPress())
            .whooshAx(ax)
    }

}

/// INDEX as the drawn card (`.meanc`): its small title inside, then the engine's figures (unit X1, SAIIndexCount): "N of M mails ready", the thin bar
/// and the grey line while N < M; N = M: the figures alone; ready with no mail: "No mail to index yet."; no model: the sentence that it waits for
/// one. A leaf: it alone reads the figures, so a new read draws this card again, never the page.
struct SAIIndexCard: View {
    let state: MeaningModelState
    private let P = "iphone-settings-ai.search"
    var body: some View {
        let read = SAIIndexCount.shared.figures   // X1.8: nil until the first read of this launch
        let line = SettingsAIPhoneWords.indexLine(state, read)
        SAIMeanCard(title: SettingsAIPhoneWords.index) {
            Text(line.isEmpty ? " " : line)   // X1.8: before the first read an empty line of the sentence's height, no jump when it comes
                .phoneText(SAIType.mean).foregroundStyle(WhooshPalette.label).contentTransition(.numericText()).fixedSize(horizontal: false, vertical: true)
                .whooshAx(P + ".index")
            if state.isReady, let f = read, f.indexed < f.messages {
                SAIBar(fraction: Double(f.indexed) / Double(f.messages))
                #if os(iOS)
                Text(SettingsAIPhoneWords.indexNote(PhoneIndexState.shared.word)).phoneText(SAIType.note)   // IX1a: the state's own sentence
                    .foregroundStyle(WhooshPalette.secondaryLabel).accessibilityIdentifier(P + ".index.note")
                if #available(iOS 26, *) { PhoneIndexGoOn(figures: f) }   // IX1b: "Go on in the background", while N < M
                #else
                Text(SettingsAIPhoneWords.indexWorking).phoneText(SAIType.note)
                    .foregroundStyle(WhooshPalette.secondaryLabel).accessibilityIdentifier(P + ".index.note")
                #endif
                if f.bodies < f.messages {   // X1.9: the download goes on (B < M); at B = M not drawn
                    Text(SettingsAIPhoneWords.bodiesSoFar(IndexProgress.number(Int(f.bodies)), IndexProgress.number(Int(f.messages)))).phoneText(SAIType.note)
                        .foregroundStyle(WhooshPalette.secondaryLabel).accessibilityIdentifier(P + ".index.bodies")
                }
            }
        }
    }
}
