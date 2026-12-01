import SwiftUI

/// Screen 60, a prompt edited (drawing 60): the title at the drawing's 24, the text the model reads in a tinted card that hugs it, with its variables
/// as small accent chips; "@ variable" under the card at rest and in the bar over the keyboard while typing; "Try on a message" as one outlined line.
/// Versions and Save stand at the top. A save of the reply prompt is a new version (the core keeps every one); the search prompt and the voice
/// replace their setting. The text is typed in place and kept while the page is left.
struct SettingsAIPhonePrompt: View {
    let keyRaw: String
    @State private var store = RepliesStore.shared
    @State private var state = SettingsAIPhoneState.shared
    private let P = "iphone-settings-ai.prompt"

    var body: some View {
        let key = SettingsAIPhoneActs.editorKey(keyRaw)
        let e = store.editor(key)
        SAIPage(title: title(key), titleAx: P + ".title", links: links(key, e), small: true, plain: true) {
            card(e)
            if !state.editing, key.offersVariables || e.dirty { rest(key, e) }
            if !e.unknown.isEmpty { SAINote(text: SettingsAIPhoneWords.noVariable(e.unknown.joined(separator: ", "))).accessibilityIdentifier(P + ".unknown") }
            if key.offersVariables { tryLine }
            if let why = store.error { SAINote(text: why).accessibilityIdentifier(P + ".error") }
        }
        .toolbar {
            // the bar over the keyboard (drawing 60's `.crow`): the variables, Revert while the text differs, Done
            ToolbarItemGroup(placement: .keyboard) {
                if key.offersVariables { variables }
                Spacer(minLength: 0)
                if e.dirty { SAITextAct(title: SettingsAIPhoneWords.revert, ax: P + ".revert") { SettingsAIPhoneActs.revert(keyRaw) } }
                SAITextAct(title: SettingsAIPhoneWords.done, ax: P + ".done") { state.editing = false }
            }
        }
        .task { store.load() }
        .onDisappear { state.editing = false }
        .accessibilityIdentifier(P)
    }

    private func title(_ key: RepliesEditorKey) -> String {
        switch key {
        case .retrievalPrompt: return SettingsAIPhoneWords.searchPrompt
        case .voiceText: return RepliesPage.voice.title
        default: return RepliesPage.prompt.title
        }
    }

    /// Versions (the reply prompt only: the core keeps no versions of the others, PromptPane.swift:24) and Save while the text differs from the saved one.
    private func links(_ key: RepliesEditorKey, _ e: RepliesEditorState) -> [SAILink] {
        var out: [SAILink] = []
        if key == .prompt { out.append(SAILink(ax: P + ".versions", title: RepliesWords.versions) { state.open(.versions) }) }
        if e.dirty { out.append(SAILink(ax: P + ".save", title: AIWords.save, bold: true) { SettingsAIPhoneActs.savePrompt(keyRaw) }) }
        return out
    }

    /// The text (`.ped`): the chip ground, round 16, 14 inside, 14 from the page's sides; it hugs its text. The chips while it is read, the editor
    /// while it is typed in (the same type, so the card keeps its size). Tapping the text starts typing.
    private func card(_ e: RepliesEditorState) -> some View {
        Group {
            if state.editing {
                ZStack(alignment: .topLeading) {
                    // the editor takes the height of its own text: a copy of the text, not drawn, gives the room
                    Text(e.text + "\n").phoneText(SAIType.editor).hidden().accessibilityHidden(true)
                    TextEditor(text: Binding(get: { e.text }, set: { e.draft = $0 }))
                        .phoneText(SAIType.editor).foregroundStyle(WhooshPalette.label)
                        .scrollContentBackground(.hidden).scrollDisabled(true)
                        .padding(.horizontal, -SAIMetrics.editorInsetH).padding(.vertical, -SAIMetrics.editorInsetV)
                        .whooshAx(P + ".field")
                }
                .modifier(SAIPedCard())
            } else {
                // the whole card is the control and carries its id: its frame is the text plus the card's own 14 all round (`.ped{padding:14px}`)
                Button { PhoneTouchRecord.acted(); state.editing = true } label: {
                    SAIPills(text: e.text, vars: store.variables).frame(maxWidth: .infinity, alignment: .topLeading)
                        .modifier(SAIPedCard()).contentShape(Rectangle())
                }
                .buttonStyle(.plain).whooshAx(P + ".edit")
            }
        }
        .padding(.horizontal, SAIMetrics.pedSide)
    }

    /// At rest, under the card and at its text's edge: "@ variable", and Revert while the text differs.
    private func rest(_ key: RepliesEditorKey, _ e: RepliesEditorState) -> some View {
        HStack(spacing: WhooshSpacing.s16) {
            if key.offersVariables { variables }
            if e.dirty { SAITextAct(title: SettingsAIPhoneWords.revert, ax: P + ".revert") { SettingsAIPhoneActs.revert(keyRaw) } }
        }
        .padding(.leading, SAIMetrics.pedSide + SAIMetrics.pedPad).padding(.top, SAIMetrics.tryTop)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    /// "@ variable": the menu of the variables, each placed at the end of the text being typed (the phone has no caret to read).
    private var variables: some View {
        Menu {
            ForEach(store.variables, id: \.id) { v in
                Button("@" + RepliesVariables.name(v)) { PhoneTouchRecord.acted(); SettingsAIPhoneActs.place(v, in: keyRaw) }.accessibilityIdentifier(P + ".variable." + v.id)
            }
        } label: {
            Text(SettingsAIPhoneWords.variable).phoneText(SAIType.act, emphasized: true).foregroundStyle(WhooshPalette.accent)
                .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
        }
        .accessibilityIdentifier(P + ".variables")
    }

    /// "Try on a message" as one outlined line (`.scr:not(.grp) .gl{box-shadow:inset 0 0 0 1px var(--line)}`, `margin-top:12px`): the spark tile,
    /// the words, the last trial's draft or the core's sentence under them, the chevron.
    private var tryLine: some View {
        let shape = RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous)
        return SAIRow(ax: P + ".try", title: RepliesWords.tryOnMessage, sub: tried, sign: SAIAgentWords.sign) { store.tryOnMessage(.onDemand) }
            .background(PhoneGround.list, in: shape)
            .overlay(shape.strokeBorder(WhooshPalette.separator, lineWidth: SAIMetrics.outline))
            .clipShape(shape)
            .padding(.horizontal, PhoneMetrics.gutter).padding(.top, SAIMetrics.tryTop)
    }

    /// The last trial's draft, or the core's words, under "Try on a message".
    private var tried: String {
        if let t = store.trial?.draftText, !t.isEmpty { return t }
        return SettingsAIPhoneWords.tryLine
    }
}

/// The prompt's card (`.ped`): 14 inside all round, the chip ground, round 16.
struct SAIPedCard: ViewModifier {
    func body(content: Content) -> some View {
        content.padding(SAIMetrics.pedPad)
            .frame(maxWidth: .infinity, alignment: .topLeading)
            .background(WhooshPalette.fill, in: RoundedRectangle(cornerRadius: SAIMetrics.pedRadius, style: .continuous))
    }
}

/// A prompt as it reads: its words, and each variable as a small chip (`.var`: the accent tint ground, the accent, 13.5 semibold, round 7) on the line
/// it stands on.
struct SAIPills: View {
    let text: String
    let vars: [ReplyPromptVariable]

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            ForEach(Array(text.components(separatedBy: "\n").enumerated()), id: \.offset) { _, line in
                FlowLayout(spacing: SAIMetrics.wordGap, lineSpacing: 0) {
                    ForEach(Array(RepliesVariables.pieces(line, vars).enumerated()), id: \.offset) { _, piece in
                        switch piece {
                        case .words(let w):
                            ForEach(Array(w.split(separator: " ", omittingEmptySubsequences: true).enumerated()), id: \.offset) { _, word in
                                Text(String(word)).phoneText(SAIType.editor).foregroundStyle(WhooshPalette.label)
                            }
                        case .variable(let name):
                            Text("@" + name).phoneText(SAIType.variable).foregroundStyle(WhooshPalette.accent)
                                .padding(.horizontal, SAIMetrics.varPadH).padding(.vertical, SAIMetrics.varPadV)
                                .background(WhooshPalette.mine, in: RoundedRectangle(cornerRadius: SAIMetrics.varRadius, style: .continuous))
                                .frame(minHeight: SAIType.editor.lineHeight)
                                .accessibilityIdentifier("iphone-settings-ai.prompt.pill")
                        }
                    }
                }
            }
        }
        .accessibilityElement(children: .contain)
        .whooshAx("iphone-settings-ai.prompt.text")
    }
}

/// The reply prompt's versions, newest first: the current one ticked, an older one comes back as a new version.
struct SettingsAIPhoneVersions: View {
    @State private var store = RepliesStore.shared
    private let P = "iphone-settings-ai.versions"

    var body: some View {
        SAIPage(title: RepliesWords.versions, titleAx: P + ".title") {
            SettingsPhoneCard {
                ForEach(Array(store.versions.enumerated()), id: \.element.version) { i, v in
                    SAIRow(ax: P + ".\(v.version)", title: RepliesWords.versionLine(v), chevron: false, strong: v.current,
                           trail: v.current ? SAITrail.none : .act(RepliesWords.restore), hair: i > 0) {
                        if !v.current { store.restore(v.version) }
                    }
                }
            }
            if let why = store.error { SAINote(text: why).accessibilityIdentifier(P + ".error") }
        }
        .task { store.load() }
        .accessibilityIdentifier(P)
    }
}
