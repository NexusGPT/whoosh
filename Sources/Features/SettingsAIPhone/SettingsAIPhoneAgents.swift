import SwiftUI

/// Screen 58, Settings > AI and agents (drawing 58): the providers, each ONE line with its mark in a white tile (the Mac's own mark files); the
/// agents, each ONE line (its model as the value) that opens the agent's own page; New agent; dictation. A control with no model behind it shows
/// the amber dot and one line saying what is missing.
struct SettingsAIPhoneAgents: View {
    private let m = AppModel.shared
    @State private var store = AISettingsStore.shared
    @State private var state = SettingsAIPhoneState.shared
    @State private var status = AISetupStatus.shared

    var body: some View {
        SAIPage(title: SettingsAIPhoneWords.aiAndAgents, titleAx: "iphone-settings-ai.agents.title") {
            SAISection(title: AIWords.navProviders)
            SettingsPhoneCard { SAIPhoneModelLine()   // UNIT LM1: the phone's own model is the card's first line
                ForEach(Array(store.providers.enumerated()), id: \.element.id) { i, p in
                    SAIProviderRow(provider: p, hair: i > 0 || SAIPhoneModelLine.shown)
                }
            }
            if let line = SettingsAIPhoneMissing.line(.writing, m) { SAIMarkLine(line: line, ax: "iphone-settings-ai.agents.mark") }
            SAISection(title: AIWords.navAgents)
            SettingsPhoneCard {
                ForEach(Array(store.cards.enumerated()), id: \.element.id) { i, a in
                    SAIRow(ax: "iphone-settings-ai.agents.agent.\(i)", title: SAIAgentWords.name(a), sign: SAIAgentWords.sign, trail: .value(a.model), hair: i > 0) {
                        state.open(.agent(a.id))
                    }
                }
                SAIRow(ax: "iphone-settings-ai.agents.new", title: AIWords.newAgent, sign: "plus", trail: SAITrail.none, hair: !store.cards.isEmpty) {
                    SettingsAIPhoneActs.newAgent()
                }
            }
            if let missing = store.formMissing {
                SAINote(text: missing).accessibilityIdentifier("iphone-settings-ai.agents.form")
            }
            SAISection(title: AIWords.speechTitle)
            SettingsPhoneCard { SAISpeechRow() }
        }
        .task { store.syncFromCore(); status.refresh() }
        .accessibilityIdentifier("iphone-settings-ai.agents")
    }
}

/// An agent's name and sign as its line says them.
@MainActor
enum SAIAgentWords {
    /// The board's sign for an agent's tile (drawing 58 draws a spark); the Mac's own sign for AI work (AutoDraftPane.swift: "sparkle").
    static let sign = "sparkle"
    static func name(_ a: AgentConfig) -> String { a.name.isEmpty ? AIWords.untitledAgent : a.name }
}

/// One provider as ONE line (drawing 58): its mark in the white tile with a hairline (brand.css `.gi.mono`), its name, what its key opens (or that it
/// has none), and at the right the Mac's state word with the green dot, or "Add a key" as accent words with the chevron. The line with no key is the
/// control: a tap opens the key field under it.
struct SAIProviderRow: View {
    let provider: AiProvider
    var hair = false
    @State private var store = AISettingsStore.shared
    @State private var state = SettingsAIPhoneState.shared

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if provider.connected || store.isChecking(provider.id) {
                line(trail: .state(store.state(of: provider.id), up: provider.connected), chevron: false)
                    .accessibilityElement(children: .combine)
                    .accessibilityIdentifier("iphone-settings-ai.agents.provider.\(provider.id).state")
            } else {
                Button { guard PhoneLinePress.allowed() else { return }; SettingsAIPhoneActs.openKey(provider.id) } label: { line(trail: .act(SettingsAIPhoneWords.addKey), chevron: true).contentShape(Rectangle()) }
                    .buttonStyle(SettingsRowPress())
                    .whooshAx("iphone-settings-ai.agents.provider.\(provider.id).add-key")
            }
            if state.keyOpen == provider.id { keyField }
        }
        .saiHair(hair)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-settings-ai.agents.provider.\(provider.id)")
    }

    private func line(trail: SAITrail, chevron: Bool) -> some View {
        SAILineBody(title: provider.name, sub: sub, subWarn: store.refusals[provider.id] != nil, trail: trail, chevron: chevron) { SAIMarkTile(id: provider.id) }
    }

    private var sub: String {
        if let why = store.refusals[provider.id] { return why }
        return provider.connected ? provider.models.joined(separator: " · ") : SettingsAIPhoneWords.noKeyYet
    }

    private var keyField: some View {
        let draft = Binding(get: { store.keyDrafts[provider.id] ?? "" }, set: { store.keyDrafts[provider.id] = $0 })
        return HStack(spacing: WhooshSpacing.s8) {
            SecureField(AIWords.keyPlaceholder, text: draft).phoneText(PhoneType.groupRow)
                .simultaneousGesture(TapGesture().onEnded { store.keyFocus = provider.id })
                .whooshAx("iphone-settings-ai.agents.provider.\(provider.id).key")
            Button { SettingsAIPhoneActs.connect(provider.id) } label: {
                Text(AIWords.connect).phoneText(SAIType.act).foregroundStyle(WhooshPalette.accent).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle())
            .whooshAx("iphone-settings-ai.agents.provider.\(provider.id).connect")
        }
        .padding(.leading, PhoneMetrics.groupRowLead).padding(.trailing, PhoneMetrics.groupRowTrail)
        .saiHair(true)
    }
}

/// A provider's mark in the white tile with its hairline (brand.css `.gi.mono{background:var(--card);box-shadow:inset 0 0 0 .5px var(--line)}`), the
/// mark at the tile's sign box (`.gi svg{width:19px;height:19px}`).
struct SAIMarkTile: View {
    let id: String
    var body: some View {
        let shape = RoundedRectangle(cornerRadius: PhoneMetrics.groupTileRadius, style: .continuous)
        ZStack {
            shape.fill(PhoneGround.card)
            shape.strokeBorder(WhooshPalette.separator, lineWidth: SAIMetrics.tileLine)
            if let mark = ProviderMark.of(id) {
                ProviderMarkView(mark: mark, side: PhoneMetrics.groupSignBox, probe: false).accessibilityIdentifier("iphone-settings-ai.agents.provider.\(id).mark")
            }
        }
        .frame(width: PhoneMetrics.groupTile, height: PhoneMetrics.groupTile)
    }
}

/// One agent's own page, opened from its line: its name (a field while it is the draft), its model in the Mac's menu, what it may do in one sentence,
/// the core's words when it refused a change, and Save for the draft.
struct SettingsAIPhoneAgentPage: View {
    let agentId: String
    @State private var store = AISettingsStore.shared

    var body: some View {
        if let index = store.cards.firstIndex(where: { $0.id == agentId }) {
            let agent = store.cards[index]
            let draft = store.draftAgent?.id == agent.id
            let ax = "iphone-settings-ai.agents.agent.\(index)"
            SAIPage(title: SAIAgentWords.name(agent), titleAx: "iphone-settings-ai.agent.title") {
                if draft {
                    SAISection(title: AIWords.agentName)
                    SettingsPhoneCard {
                        TextField(AIWords.agentName, text: Binding(get: { agent.name }, set: { v in store.mutateAgent(agent.id) { $0.name = v } }))
                            .phoneText(PhoneType.groupRow).phoneGroupRow().whooshAx("iphone-settings-ai.agents.name")
                    }
                }
                SAISection(title: AIWords.modelPicker)
                SettingsPhoneCard { model(agent, index, ax) }
                SAINote(text: sentence(agent))
                if let why = store.agentRefusals[agent.id] {
                    SAIWarnLine(text: why, ax: ax + ".refusal").padding(.horizontal, SAIMetrics.capSide).padding(.bottom, SAIMetrics.noteBottom)
                }
                if draft {
                    SettingsPhoneCard {
                        SAIRow(ax: "iphone-settings-ai.agents.save", title: AIWords.save, chevron: false, trail: SAITrail.none) { store.saveDraft() }
                    }
                }
            }
            .accessibilityIdentifier("iphone-settings-ai.agent")
        }
    }

    private func sentence(_ a: AgentConfig) -> String {
        a.allowed.isEmpty ? AIWords.mayDoNothing : AIWords.allowed + ": " + a.allowed.map(AIWords.words).joined(separator: ", ") + "."
    }

    /// The model menu: each connected provider's models, the one in use ticked; with none, the Mac's line to add a key. A choice saves the agent at once.
    /// The line: the provider's mark, its name, the model's whole name as the value on one line.
    private func model(_ agent: AgentConfig, _ index: Int, _ ax: String) -> some View {
        let providerName = store.providers.first { $0.id == agent.providerId }?.name ?? SAIPhoneModelWords.providerName(agent.providerId)
        let choices = SettingsAIPhoneActs.modelChoices()
        return Menu {
            ForEach(Array(choices.enumerated()), id: \.offset) { j, c in
                Button { PhoneTouchRecord.acted(); SettingsAIPhoneActs.setModel(agent: agent.id, c) } label: {
                    if c.provider.id == agent.providerId && c.model == agent.model { Label("\(c.provider.name) · \(c.model ?? "")", systemImage: "checkmark") }
                    else { Text("\(c.provider.name) · \(c.model ?? "")") }
                }
                .accessibilityIdentifier(ax + ".model.\(j)")
            }
            if choices.isEmpty { Text(AIWords.addKeyAbove) }
        } label: {
            SAILineBody(title: providerName, trail: .value(agent.model), chevron: true) { SAIMarkTile(id: agent.providerId) }.contentShape(Rectangle())
        }
        .accessibilityIdentifier(ax + ".model")
    }
}

/// Dictation as ONE line (drawing 58): the microphone tile, the name, the engine in use as the value, the chevron; a tap opens the Mac's menu of
/// engines (SpeechGroup.swift:29): the phone's own on-device speech first, then each connected provider.
struct SAISpeechRow: View {
    @State private var store = AISettingsStore.shared

    var body: some View {
        let name = store.speechKind == "local" ? SettingsAIPhoneWords.phoneOwn : (store.providers.first { $0.id == store.speechKind }?.name ?? store.speechKind)
        Menu {
            Button { PhoneTouchRecord.acted(); store.chooseSpeech(provider: nil) } label: { choice(SettingsAIPhoneWords.phoneOwn, on: store.speechKind == "local") }
                .accessibilityIdentifier("iphone-settings-ai.agents.speech.engine.local")
            ForEach(store.providers.filter(\.connected), id: \.id) { p in
                Button { PhoneTouchRecord.acted(); store.chooseSpeech(provider: p.id) } label: { choice(p.name, on: store.speechKind == p.id) }
                    .accessibilityIdentifier("iphone-settings-ai.agents.speech.engine." + p.id)
            }
        } label: {
            SAILineBody(title: AIWords.dictationTitle, sub: line ?? "", trail: .value(name), chevron: true) { SAITile(symbol: "mic") }.contentShape(Rectangle())
        }
        .accessibilityIdentifier("iphone-settings-ai.agents.speech.engine")
    }

    @ViewBuilder private func choice(_ title: String, on: Bool) -> some View {
        if on { Label(title, systemImage: "checkmark") } else { Text(title) }
    }

    private var line: String? {
        switch store.speech {
        case .ready: return AIWords.speechStateReady
        case .downloading: return AIWords.speechStateDownloading
        case .failed: return store.speechWords ?? AIWords.speechFailed
        case .none: return nil
        }
    }
}
