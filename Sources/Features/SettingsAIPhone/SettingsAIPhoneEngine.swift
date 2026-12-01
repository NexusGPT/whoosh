import SwiftUI

/// The four ways the phone's decisions are made (docs/IPHONE-DESIGN.md 3.1), in the order the engine's page lists them.
enum SAIEngine: String, CaseIterable, Identifiable {
    case myMac = "my-mac", thisPhone = "this-iphone", jev, off
    var id: String { rawValue }

    /// The Mac's own choice each one is saved as: "My Mac decides" is the local model's place; "This iPhone decides" is not offered yet.
    var saved: AISettingsStore.Engine? {
        switch self {
        case .myMac: return .local
        case .thisPhone: return nil
        case .jev: return .jev
        case .off: return .off
        }
    }

    @MainActor var title: String {
        switch self {
        case .myMac: return SettingsAIPhoneWords.myMacDecides
        case .thisPhone: return SettingsAIPhoneWords.thisPhoneDecides
        case .jev: return AIWords.engineJev
        case .off: return AIWords.engineOff
        }
    }

    /// The engine's tile sign: the Mac, the phone, Jev's cloud, the rules alone (the signs the Labels part's who-decides line uses, LabelAiPhone.swift).
    var sign: String {
        switch self {
        case .myMac: return "laptopcomputer"
        case .thisPhone: return "iphone"
        case .jev: return "cloud"
        case .off: return "list.bullet"
        }
    }

    /// The choice in force, as the store holds it.
    @MainActor static var inForce: SAIEngine { allCases.first { $0.saved == AISettingsStore.shared.shownEngine } ?? .myMac }
}

/// Screen 56's ENGINE as ONE line (drawing 56): the engine's tile, its name, its state on the second line (the green dot while the Mac is in sync),
/// "Change" in the second ink and the chevron. The four choices are on the page the line opens.
struct SAIEngineLine: View {
    let m: AppModel
    @State private var store = AISettingsStore.shared
    @State private var state = SettingsAIPhoneState.shared

    var body: some View {
        let e = SAIEngine.inForce
        let sync = SettingsPhoneSync.read(m)
        SAISection(title: SettingsAIPhoneWords.engine)
        SettingsPhoneCard {
            Button { guard PhoneLinePress.allowed() else { return }; state.open(.engine) } label: {
                SAILineBody(title: e.title, sub: e.sub(m), subUp: e == .myMac && sync.phase == .inSync, subWarn: e == .myMac && sync.phase == .failing,
                            trail: .value(SettingsAIPhoneWords.change), chevron: true) { SAITile(symbol: e.sign) }
                    .contentShape(Rectangle())
            }
            .buttonStyle(SettingsRowPress())
            .whooshAx("iphone-settings-ai.decisions.engine.open")
        }
        if let line = SettingsAIPhoneMissing.line(.decision, m) { SAIMarkLine(line: line, ax: "iphone-settings-ai.decisions.mark") }
    }
}

/// The engine's page, opened from the line: the four choices with a check on the one in force, why "This iPhone decides" is not offered, the phone's
/// route in one sentence, and Jev's key and consent while Jev decides.
struct SettingsAIPhoneEnginePage: View {
    private let m = AppModel.shared
    @State private var store = AISettingsStore.shared
    @State private var state = SettingsAIPhoneState.shared

    var body: some View {
        let on = store.shownEngine
        SAIPage(title: SettingsAIPhoneWords.engine, titleAx: "iphone-settings-ai.engine.title") {
            SettingsPhoneCard {
                ForEach(Array(SAIEngine.allCases.enumerated()), id: \.element) { i, e in
                    row(e, picked: e.saved == on, hair: i > 0)
                }
            }
            if let why = state.notice ?? store.engineRefusal {
                SAINote(text: why).accessibilityIdentifier("iphone-settings-ai.decisions.notice")
            }
            SAINote(text: SettingsAIPhoneWords.route(on, m)).accessibilityIdentifier("iphone-settings-ai.decisions.route")
            if on == .jev { SAIJevCard() }
        }
        .accessibilityIdentifier("iphone-settings-ai.engine")
    }

    private func row(_ e: SAIEngine, picked: Bool, hair: Bool) -> some View {
        Button { guard PhoneLinePress.allowed() else { return }; SettingsAIPhoneActs.choose(e) } label: {
            SAILineBody(title: e.title, sub: e.sub(m), subLines: 2, leading: { SAITile(symbol: e.sign) }) {
                if e == .thisPhone { SAIKind(text: SettingsAIPhoneWords.comingSoon) }
                // the check on the choice in force; the others keep its room empty, so every name starts and ends at the same place
                ZStack {
                    if picked { Image(systemName: "checkmark").font(.system(size: PhoneType.groupRow.size, weight: .semibold)).foregroundStyle(WhooshPalette.accent) }
                }
                .frame(width: PhoneType.groupRow.size).accessibilityHidden(true)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .saiHair(hair)
        .accessibilityAddTraits(picked ? .isSelected : [])
        .whooshAx("iphone-settings-ai.decisions.engine." + e.rawValue)
    }
}

extension SAIEngine {
    /// The line under a choice. "My Mac decides" says the sync state the data gives: "In sync with <Mac>" only with a paired Mac, else that none is paired (owner rule A205).
    @MainActor func sub(_ m: AppModel) -> String {
        switch self {
        case .myMac: return SettingsPhoneSync.line(SettingsPhoneSync.read(m))
        case .thisPhone: return SettingsAIPhoneWords.phoneLater
        case .jev: return AIWords.engineJevLine
        case .off: return AIWords.engineOffLine
        }
    }
}

/// Jev's key and consent, as the Mac asks for them: the key once, then the owner's yes to send the mail text.
struct SAIJevCard: View {
    @State private var store = AISettingsStore.shared

    var body: some View {
        let key = Binding(get: { store.keyDrafts["jev"] ?? "" }, set: { store.keyDrafts["jev"] = $0 })
        SAISection(title: AIWords.jevKeyTitle)
        SettingsPhoneCard {
            if !store.jevConnected {
                HStack(spacing: WhooshSpacing.s8) {
                    SecureField(AIWords.jevKeyPlaceholder, text: key).phoneText(PhoneType.groupRow)
                        .simultaneousGesture(TapGesture().onEnded { store.keyFocus = "jev" })
                        .whooshAx("iphone-settings-ai.decisions.jev.key.field")
                    SAITextAct(title: AIWords.connect, ax: "iphone-settings-ai.decisions.jev.connect") { SettingsAIPhoneActs.connectJev() }
                }
                .phoneGroupRow()
            }
            HStack(spacing: WhooshSpacing.s8) {
                Text(store.jevChip).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label)
                    .accessibilityIdentifier("iphone-settings-ai.decisions.jev.state")
                Spacer(minLength: 0)
                if store.jevConnected && store.jevState != .connected {
                    SAITextAct(title: AIWords.test, ax: "iphone-settings-ai.decisions.jev.test") { store.testJev() }
                }
            }
            .phoneGroupRow().saiHair(!store.jevConnected)
            if let why = store.refusals["jev"] {
                SAIWarnLine(text: why, ax: "iphone-settings-ai.decisions.jev.refusal").phoneGroupRow().saiHair(true)
            }
            HStack(spacing: WhooshSpacing.s8) {
                Text(store.jevConsent ? AIWords.allowed2 : "").phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label)
                    .accessibilityIdentifier("iphone-settings-ai.decisions.jev.consent")
                Spacer(minLength: 0)
                if store.jevConsent {
                    SAITextAct(title: AIWords.withdraw, ax: "iphone-settings-ai.decisions.jev.consent.withdraw") { store.setConsent(false) }
                } else {
                    SAITextAct(title: AIWords.allow, ax: "iphone-settings-ai.decisions.jev.consent.allow") { store.setConsent(true) }
                }
            }
            .phoneGroupRow().saiHair(true)
        }
        SAINote(text: AIWords.jevConsentLine)
    }
}

/// An act as accent words at a line's end (`.lk`, 15), 44 points to tap: Connect, Test, Allow, Withdraw.
struct SAITextAct: View {
    let title: String
    let ax: String
    var danger = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title).phoneText(SAIType.act).foregroundStyle(danger ? AnyShapeStyle(WhooshSystemHue.danger) : AnyShapeStyle(WhooshPalette.accent)).lineLimit(1).fixedSize()
                .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                .padding(.vertical, -(PhoneMetrics.roundButton - SAIType.act.lineHeight) / 2)
        }
        .buttonStyle(PressStyle())
        .whooshAx(ax)
    }
}
