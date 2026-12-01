import Foundation

/// Every act of the AI pages, once: the drawn control and the socket's click call the same line, so a click that works proves the control works.
@MainActor
enum SettingsAIPhoneActs {
    private static var store: AISettingsStore { .shared }
    private static var state: SettingsAIPhoneState { .shared }
    private static var replies: RepliesStore { .shared }

    // MARK: decisions

    /// A choice of the engine: saved in the core (the Mac's own door), then every line re-reads. "This iPhone decides" is not offered: it says why.
    static func choose(_ e: SAIEngine) {
        guard let saved = e.saved else { state.notice = SettingsAIPhoneWords.comingSoonWhy; return }
        state.notice = nil
        store.chooseEngine(saved)
        AISetupStatus.shared.refresh()
    }

    /// Connect on Jev's key field: the typed key goes to the core, the field empties.
    static func connectJev() {
        let key = store.keyDrafts["jev"] ?? ""
        store.keyDrafts["jev"] = nil; store.keyFocus = nil
        store.connectJev(key)
        AISetupStatus.shared.refresh()
    }

    /// The inbox's "Create a rule from this message" (InboxPhoneRuleDoor, drawing 11), as the Mac's RuleFromMessage.run does it: the Which tab page
    /// with a NEW rule first, its condition the sender's address, and the rule's own page open on it (the phone's rule editor). False when the mail
    /// names no sender address.
    @discardableResult
    static func ruleFromSender(_ address: String) -> Bool {
        let a = address.trimmingCharacters(in: .whitespaces)
        let page = RuleFromMessage.page
        guard !a.isEmpty, store.pageIndex(page) != nil, SettingsAIPhoneDoors.open(.decisions) else { return false }
        store.section = .page(page)
        store.addRule(page: page)
        guard let d = store.ruleDraft else { return false }
        store.update(page: d.page, entry: d.entry) { $0.text = "from " + a; $0.match = "from:" + a }
        state.path = [.decision(d.page), .entry(d.page, d.entry)]
        return true
    }

    static func move(_ page: String, from: Int, to: Int) { store.move(page: page, from: from, to: to) }
    static func toggle(_ page: String, entry: UUID) { store.update(page: page, entry: entry) { $0.enabled.toggle() } }

    // MARK: AI and agents

    /// Add a key on a provider: the field opens (a second tap closes it).
    static func openKey(_ provider: String) {
        state.keyOpen = state.keyOpen == provider ? nil : provider
        store.keyFocus = state.keyOpen
    }

    /// New agent: the draft is made (the Mac's own act) and its page opens, where it is named and saved.
    static func newAgent() {
        store.newAgent()
        if let d = store.draftAgent { state.open(.agent(d.id)) }
    }

    static func connect(_ provider: String) {
        store.connect(provider)
        state.keyOpen = nil
        AISetupStatus.shared.refresh()
    }

    /// A choice in an agent's model menu: the agent is saved with it, and the page reads the core again (`setModel` ends in `syncFromCore`).
    static func setModel(agent: String, _ choice: AISettingsStore.ModelChoice) {
        store.setModel(agent, to: choice)
        AISetupStatus.shared.refresh()
    }

    /// The model menu's choices in the order the menu draws them: the models of each connected provider (the greyed lines are no choice).
    static func modelChoices() -> [AISettingsStore.ModelChoice] { store.modelChoices().filter { $0.model != nil } + SAIPhoneModelLine.writerChoices }

    // MARK: replies

    static func toggleSource(_ s: ReplySource) { replies.toggleSource(s) }
    static func toggleCalendar(_ c: ReplyCalendar) { replies.toggleCalendar(c) }
    static func setUse(_ kind: ReplyUseKind, _ on: Bool) { replies.setEnabled(kind, on) }

    // MARK: prompts

    static func editorKey(_ raw: String) -> RepliesEditorKey {
        switch raw {
        case RepliesEditorKey.retrievalPrompt.raw: return .retrievalPrompt
        case RepliesEditorKey.voiceText.raw: return .voiceText
        default: return .prompt
        }
    }

    /// Save: one command. The reply prompt's save is a NEW VERSION (the Versions page gains it); the other texts replace their setting.
    @discardableResult
    static func savePrompt(_ raw: String) -> Bool { replies.save(editorKey(raw)) }

    /// A variable's pill at the end of the text being typed (the phone has no caret to read; the stored form is `{{id}}`).
    static func place(_ v: ReplyPromptVariable, in raw: String) {
        let e = replies.editor(editorKey(raw))
        e.draft = e.text + (e.text.isEmpty || e.text.hasSuffix(" ") || e.text.hasSuffix("\n") ? "" : " ") + promptPlaceholder(id: v.id) + " "
        e.revision += 1
    }

    static func revert(_ raw: String) { replies.editor(editorKey(raw)).revert() }

    // MARK: search

    static func downloadSearchModel() { MeaningLineModel.shared.download(); AISetupStatus.shared.refresh() }
    static func cancelSearchModel() { MeaningLineModel.shared.cancel(); AISetupStatus.shared.refresh() }
}
