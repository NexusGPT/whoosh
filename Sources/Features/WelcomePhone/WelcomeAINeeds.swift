import SwiftUI

/// Step 7's three needs (g0.mjs frame 7), each with its value read from real state, never a word the data cannot keep (A205):
/// - Sorting: "Ready" while a paired Mac's model answers (WelcomeSorting.now == .mac); "Connected" while Jev answers with a stored key; "off"
///   while only the rules sort.
/// - Search by meaning: the search model's own state (MeaningLineModel, as screen 56's search page): "Ready", else the "Download model" key, the
///   download's "Downloading … of …", or "Retry" after a stop. The key starts the store's own background download (no work at the tap).
/// - Writing and asking: "Connected" while a writing provider is connected, else "off" in the warning colour.
/// Every value is read off the main thread (WelcomeReads). Until the read lands no value claims anything: Sorting says the rules sort ("off" for
/// the model step), Writing and asking shows no value; never "Ready" or "Connected" before the data says so (round 14, A205).
@MainActor
enum WelcomeAINeeds {
    struct Value: Equatable {
        let need: String; let word: String; let key: String?; let missing: Bool
        /// the need is met (the stage's filled dot): its word is Ready or Connected
        @MainActor var met: Bool { word == AISetupWords.ready || word == AISetupWords.connected }
    }

    static func values(_ m: AppModel) -> [Value] {
        let sorting: String
        switch WelcomeSorting.now {
        case .mac: sorting = AISetupWords.ready
        case .jev: sorting = (WelcomeReads.shared.snapshot?.jevStored ?? false) ? AISetupWords.connected : FirstStartWords.off
        case .rulesOnly: sorting = FirstStartWords.off
        }
        let s = MeaningLineModel.shared.state
        let search: Value
        switch s {
        case .ready: search = Value(need: "search", word: AISetupWords.ready, key: nil, missing: false)
        case .downloading(let got, let total):
            let all = total > 0 ? total : MeaningLineModel.shared.store.spec.totalBytes
            search = Value(need: "search", word: AIWords.downloadingOf(AttachmentSize.words(got), AttachmentSize.words(all)), key: nil, missing: false)
        case .failed(let why): search = Value(need: "search", word: why, key: AIWords.retry, missing: true)
        case .notDownloaded: search = Value(need: "search", word: "", key: AIWords.layaDownload, missing: false)
        }
        let known = WelcomeReads.shared.snapshot
        let writing: Value
        if let k = known {
            writing = Value(need: "writing", word: k.writing ? AISetupWords.connected : FirstStartWords.off,
                            key: k.writing ? nil : WelcomeControls.writingKey.label, missing: !k.writing)   // ruling A1: its way on
        } else {
            writing = Value(need: "writing", word: "", key: nil, missing: false)   // not known yet: no word, no claim
        }
        // ruling A1: Sorting "off" carries its way on (the key to who decides)
        let sortingKey = sorting == FirstStartWords.off ? WelcomeControls.sortingOn.label : nil
        return [Value(need: "sorting", word: sorting, key: sortingKey, missing: false), search, writing]
    }

    /// Ruling A1: the keys of the lines that read "off", top first (each drawn on its line's title line). Main actor.
    static var waysOn: [WelcomeControl] {
        let v = values(AppModel.shared)
        return (v[0].key != nil ? [WelcomeControls.sortingOn] : []) + (v[2].key != nil ? [WelcomeControls.writingKey] : [])
    }

    /// Ruling A1: a line's way on opens the AI settings' page where it is set: Sorting the Decisions page (the engine card, who decides),
    /// Writing and asking the AI and agents page (the keys). Main actor.
    static func wayOn(_ need: String) { WelcomePhoneFlow.shared.stepAside(to: need == "writing" ? .agents : .decisions) }

    /// The key on the search row: the store's own download, started in the background (SettingsAIPhoneActs, the AI settings' act).
    static var keyShown: Bool { values(AppModel.shared)[1].key != nil }
    static func download() { SettingsAIPhoneActs.downloadSearchModel() }
}

/// Step 7's rows, each with its value on the title line (the drawing's `okw` word or its `act` key).
struct WelcomeAIRows: View {
    let m: AppModel

    var body: some View {
        let v = WelcomeAINeeds.values(m)
        // R3.2: while the model downloads, its one line is the row's line (meaningLine), not a second one on the title line
        let loading = MeaningLineModel.shared.state.isDownloading
        VStack(alignment: .leading, spacing: 0) {
            // "off": its way on on the title line (ruling A1), the sentence under it says what decides now and what can; "Ready": green (`.okw`)
            WelcomeNeedRow(symbol: "line.3.horizontal.decrease", what: AISetupWords.sorting, line: WelcomePhoneWords.sortingWayLine,
                           value: v[0].key == nil ? v[0].word.nilIfEmpty : nil, ok: v[0].met, quiet: !v[0].met)
                .keyed(v[0].key.map { WelcomeControl(ax: WelcomeControls.sortingOn.ax, label: $0) }, ax: "iphone-welcome.ai.row.sorting") { WelcomeAINeeds.wayOn("sorting") }
            // the key on the row's title line, whole ("Download model", the drawing's `act p`); under the name when the line is short
            WelcomeNeedRow(symbol: "magnifyingglass", what: AISetupWords.searchByMeaning, line: WelcomePhoneWords.meaningLine,
                           value: v[1].key == nil && !loading ? v[1].word.nilIfEmpty : nil, warn: v[1].missing ? v[1].word : nil, ok: v[1].met, quiet: !v[1].met,
                           key: v[1].key.map { WelcomeControl(ax: WelcomeControls.download.ax, label: $0) }, act: { WelcomeAINeeds.download() },
                           ax: "iphone-welcome.ai.row.search")
            WelcomeNeedRow(symbol: "square.and.pencil", what: AISetupWords.writingAsking, line: AISetupWords.writingLine,
                           value: v[2].missing ? nil : v[2].word.nilIfEmpty, warn: v[2].missing && v[2].key == nil ? v[2].word.nilIfEmpty : nil, ok: !v[2].missing,
                           key: v[2].key.map { WelcomeControl(ax: WelcomeControls.writingKey.ax, label: $0) }, act: { WelcomeAINeeds.wayOn("writing") },
                           ax: "iphone-welcome.ai.row.writing")
        }
        .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-welcome.ai")
    }
}

extension String {
    /// nil for an empty string: a row shows no value rather than an empty one.
    var nilIfEmpty: String? { isEmpty ? nil : self }
}
