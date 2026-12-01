import SwiftUI

/// UNIT LM1 S1, the page "Language model" (a tap on the provider card's first line, the design of 29 Nov): one sentence under the title; the
/// card of four facts as the Mac's (SetupFacts: Model, Download, Licence, Stays); the state area, ONE state at a time (not installed: "Download"
/// with the size; downloading: the bar, the bytes, Pause and Cancel; paused: the bytes, Resume and Cancel; checking: the sentence and a full bar;
/// ready: the sentence and "Remove from this iPhone"; failed: the reason and "Try again"); then "More models": "Inkling 2 Mini", Coming soon,
/// no control. Every state is said in words in the first ink: nothing faded. Step S2a's Apple Intelligence card stands above the facts (`apple`).
struct SettingsAIPhoneModelPage: View {
    private static let P = "iphone-settings-ai.lm"

    var body: some View {
        #if os(iOS)
        let lm = PhoneLanguageModel.shared
        SAIPage(title: SAIPhoneModelWords.pageTitle, titleAx: Self.P + ".title") {
            words(SAIPhoneModelWords.lead, ax: Self.P + ".lead", side: SAIMetrics.capSide).padding(.bottom, SAIMetrics.noteBottom)
            apple
            SettingsPhoneCard { facts(lm.shownSpec) }
            SettingsPhoneCard { stateArea(lm.state, lm.shownSpec) }
            SAISection(title: SAIPhoneModelWords.moreModels)
            SettingsPhoneCard {
                SAILineBody(title: SAIPhoneModelWords.inkling, trail: .value(SettingsAIPhoneWords.comingSoon)) { SAITile(symbol: "sparkle") }
                    .accessibilityElement(children: .combine).whooshAx(Self.P + ".more.0")
            }
        }
        .accessibilityIdentifier(Self.P)
        #else
        EmptyView()
        #endif
    }

    /// Step S2a's Apple Intelligence card, above the model's card.
    @ViewBuilder private var apple: some View { SAIPhoneAppleCard() }

    /// The controls each state draws, by id (the probe serves them; a driven check clicks each once).
    static func controls(_ s: ModelInstallState) -> [String] {
        switch s {
        case .notInstalled: return [P + ".download"]
        case .downloading: return [P + ".pause", P + ".cancel"]
        case .paused: return [P + ".resume", P + ".cancel"]
        case .verifying: return []
        case .ready: return [P + ".remove"]
        case .failed, .corrupt: return [P + ".retry"]
        }
    }

    private func facts(_ spec: MlxModelSpec) -> some View {
        VStack(spacing: 0) {
            SAILineBody(title: SAIPhoneModelWords.model, trail: .value(spec.name)).accessibilityElement(children: .combine).whooshAx(Self.P + ".facts.model")
            SAILineBody(title: SAIPhoneModelWords.download, trail: .value(ModelInstallState.size(spec.totalBytes))).saiHair(true)
            SAILineBody(title: SAIPhoneModelWords.licence, trail: .value(spec.licence)).saiHair(true)
            SAILineBody(title: SAIPhoneModelWords.stays, trail: .value(SAIPhoneModelWords.onThisPhone)).saiHair(true)
        }
    }

    // Inside `#if os(iOS)`: PhoneLanguageModel exists on the iPhone only, and the Mac target compiles this file too (the body's iPhone
    // branch is the one caller).
    #if os(iOS)
    @ViewBuilder private func stateArea(_ s: ModelInstallState, _ spec: MlxModelSpec) -> some View {
        let lm = PhoneLanguageModel.shared
        switch s {
        case .notInstalled:
            act(".download", SAIPhoneModelWords.download, value: ModelInstallState.size(spec.totalBytes), hair: false) { lm.download() }
        case .downloading(let r, let t):
            sentence(s, bar: t > 0 ? Double(r) / Double(t) : 0)
            act(".pause", SAIPhoneModelWords.pause, hair: true) { lm.pause() }
            act(".cancel", SAIPhoneModelWords.cancel, hair: true) { lm.cancel() }
        case .paused(let r, let t):
            sentence(s, bar: t > 0 ? Double(r) / Double(t) : 0)
            act(".resume", SAIPhoneModelWords.resume, hair: true) { lm.resume() }
            act(".cancel", SAIPhoneModelWords.cancel, hair: true) { lm.cancel() }
        case .verifying:
            sentence(s, bar: 1)
        case .ready:
            sentence(s, bar: nil)
            act(".remove", SAIPhoneModelWords.remove, hair: true) { lm.remove() }
        case .failed, .corrupt:
            sentence(s, bar: nil)
            act(".retry", SAIPhoneModelWords.retry, hair: true) { lm.retry() }
        }
    }
    #endif

    /// The state's sentence in the first ink (`.lm.words`), with the bar under it while bytes count.
    private func sentence(_ s: ModelInstallState, bar: Double?) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            words(SAIPhoneModelWords.sentence(s), ax: Self.P + ".words", side: PhoneMetrics.groupRowLead).padding(.top, PhoneMetrics.groupRowPadV)
            if let bar { SAIBar(fraction: bar).padding(.horizontal, PhoneMetrics.groupRowLead) } else { Color.clear.frame(height: PhoneMetrics.groupRowPadV) }
        }
    }

    private func words(_ text: String, ax: String, side: CGFloat) -> some View {
        Text(text).phoneText(SAIType.note).foregroundStyle(WhooshPalette.label).fixedSize(horizontal: false, vertical: true)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, side)
            .whooshAx(ax)
    }

    /// One control as one line (SAIRow's form): its words at the line's start, the size as its value where it has one, the whole line the target.
    private func act(_ id: String, _ title: String, value: String = "", hair: Bool, _ action: @escaping () -> Bool) -> some View {
        Button { guard PhoneLinePress.allowed() else { return }; _ = action() } label: {
            SAILineBody(title: title, trail: value.isEmpty ? .none : .value(value)).contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .saiHair(hair)
        .whooshAx(Self.P + id)
    }
}
