import SwiftUI

/// The phone reply on the control socket (docs/IPHONE-CONTRACT.md "Ids"): the rows `iphone-reply.*` and the clicks. Listed in FeatureRegistry.all by
/// the lead (this part's outside-owns patch). The four keys answer here on the phone; in the closed Duo's column the frame answers them (one
/// provider per id). The cards' clicks answer while the thread shows them.
public enum ReplyPhoneFeature: FeatureModule {
    public static let id = "replyphone"
    public static let surfaces: [String] = ["iphone-reply"]

    static var state: ReplyPhoneState { .shared }
    static var q: QuickReplyModel { .shared }

    public static func hasFocus(_ m: AppModel) -> Bool { m.surface == ReplyPhoneIds.surface }

    /// The socket's `type`, a paste and the dictation's words: the field that has the cursor takes them; with none, the reply's own text.
    public static func typeText(_ text: String, _ m: AppModel) -> Bool {
        guard hasFocus(m), q.isOpen, !text.isEmpty else { return false }
        if state.dictating { state.insertDictated(text); return true }
        if q.header.type(text) { return true }
        switch q.ai.focus {
        case .instruction: q.ai.instruction += text; return true
        case .change: q.ai.change += text; return true
        case .reply: break
        }
        guard q.phase == .editing || q.isFailed else { return false }
        q.draft += text
        q.aiTextChanged(m)
        return true
    }

    public static func keyBindings() -> [String: (AppModel) -> Bool] {
        ["⌘Enter": { m in hasFocus(m) ? state.send(m) : false }]
    }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        var rows: [String: (AppModel) throws -> [ControlRow]] = [
            ReplyPhoneIds.state: { m in [ReplyPhoneProbe.state(m)] },
            ReplyPhoneIds.dictate: { _ in ReplyPhoneProbe.dictate() },
            ReplyPhoneIds.quoted: { _ in ReplyPhoneProbe.quoted() },
            ReplyPhoneIds.speechLine: { _ in ReplyPhoneProbe.speechLine() },
            ReplyPhoneIds.settled: { _ in ReplyPhoneProbe.settled(state.appeared, ReplyPhoneIds.settled) },
            ReplyPhoneIds.dictateKeys: { _ in ReplyPhoneProbe.dictateKeys() },
            ReplyPhoneIds.dictationSettled: { _ in ReplyPhoneProbe.settled(state.dictationAppeared, ReplyPhoneIds.dictationSettled) },
            ReplyPhoneIds.cards: { m in ReplyPhoneProbe.cards(m) },
            ReplyPhoneIds.draftCards: { m in ReplyPhoneProbe.draftCards(m) },
        ]
        for i in 0..<WhooshConstants.UNDO_DEPTH { rows[ReplyPhoneIds.outgoingDetails(i)] = { m in ReplyPhoneProbe.details(i, m) } }
        return rows
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var t: [String: (AppModel) -> Bool] = [
            ReplyPhoneIds.headerToggle: { _ in guard q.isOpen else { return false }; q.header.toggle(); return true },
            ReplyPhoneIds.cc: { _ in guard q.isOpen else { return false }; q.header.focus = .cc; return true },
            ReplyPhoneIds.subject: { _ in guard q.isOpen else { return false }; q.header.focus = .subject; return true },
            ReplyPhoneIds.lineDetails: { _ in guard q.failureDetails != nil else { return false }; state.toggleDetails("line"); return true },
            ReplyPhoneIds.from: { _ in q.toggleFrom() },
            // KS1-D's test door: the back's begin rule as the finger's recognizer runs it (a socket click is no finger); true when it closed the reply
            ReplyPhoneIds.surface + ".test.back-asked": { _ in PhoneBackCounts.ask(depth: PhoneCover.stacked(PhoneRouter.shared.nav.path).count + 1, contentPop: true, startX: 1) == "cover" },
            ReplyPhoneIds.body: { m in state.openIfTop(m); guard q.isOpen else { return false }; q.header.focus = .none; q.ai.focus = .reply; q.focusSerial += 1; return true },   // F3.2: as a finger's tap, the focus asked
            ReplyPhoneIds.quotedToggle: { _ in guard q.isOpen else { return false }; state.quotedOpen.toggle(); return true },
            ReplyPhoneIds.aiDiscard: { m in state.discardAI(m) },
            ReplyPhoneIds.aiWrite: { m in state.writeFromInstruction(m) },
            ReplyPhoneIds.aiInstruction: { _ in guard q.ai.phase == .asking else { return false }; q.ai.focus = .instruction; return true },
            ReplyPhoneIds.aiChange: { _ in guard q.ai.changeFieldShown else { return false }; q.ai.focus = .change; return true },
            ReplyPhoneIds.aiChangeSend: { m in state.requestChange(m) },
            ReplyPhoneIds.byVoice: { m in state.openByVoice(m) },
            ReplyPhoneIds.routerBack: { _ in PhoneRouter.shared.send(.back); return true },
            ReplyPhoneIds.dictateStop: { m in guard state.dictating else { return false }; return state.send(m) },
            ReplyPhoneIds.draftSend: { m in withDraft(m) { state.sendDraft($0, messageId: $1, m) } },
            ReplyPhoneIds.draftContinue: { m in withDraft(m) { _, id in state.continueDraft(messageId: id, m) } },
            ReplyPhoneIds.draftDiscard: { m in withDraft(m) { d, _ in state.discardDraft(d, m) } },
            ReplyPhoneIds.draftUndo: { m in q.undoDraftDelete(m) },
        ]
        if ReplyPhoneState.testCopy {
            t[ReplyPhoneIds.testHoldUndo] = { _ in state.holdUndo() }
            t[ReplyPhoneIds.testScroll] = { _ in NotificationCenter.default.post(name: ReplyPhoneFoot.scrollToQuote, object: nil); return true }
        }
        if !ReplyPhoneKeys.inColumn {
            t[ReplyPhoneIds.cancel] = { m in state.cancel(m) }
            t[ReplyPhoneIds.send] = { m in state.send(m) }
            t[ReplyPhoneIds.attach] = { m in state.attach(m) }
            t[ReplyPhoneIds.camera] = { m in state.takePhoto(m) }
            t[ReplyPhoneIds.write] = { m in state.writeDraft(m) }
            t[ReplyPhoneIds.mic] = { _ in guard q.isOpen else { return false }; state.micTap(); return true }
        }
        for i in 0..<8 {
            t[ReplyPhoneIds.toRemove(i)] = { _ in q.isOpen && q.header.remove(at: i) }
            t[ReplyPhoneIds.fromChoice(i)] = { _ in q.accounts.indices.contains(i) && q.pickAccount(q.accounts[i].id) }
        }
        for i in 0..<WhooshConstants.UNDO_DEPTH {
            t[ReplyPhoneIds.outgoingUndo(i)] = { m in withCard(i, m) { c in if case .waiting = c.state { return state.undoSend(m) }; return false } }
            t[ReplyPhoneIds.outgoingSendNow(i)] = { m in withCard(i, m) { c in if case .failed = c.state { return state.sendNow(c.id, m) }; return false } }
            t[ReplyPhoneIds.outgoingContinue(i)] = { m in
                withCard(i, m) { c in if case .failed = c.state, let id = messageId(m) { return state.continueFailed(c.id, messageId: id, m) }; return false }
            }
            t[ReplyPhoneIds.outgoingDetails(i)] = { m in withCard(i, m) { c in if case .failed = c.state { state.toggleDetails(c.id); return true }; return false } }
            t[ReplyPhoneIds.outgoingDiscard(i)] = { m in withCard(i, m) { c in if case .failed = c.state { return state.discardFailed(c.id, m) }; return false } }
        }
        // A driven step does not wait for the screen's first frame: every act of the screen first opens the reply when the screen is up and it is not open yet.
        return t.mapValues { act in { m in state.openIfTop(m); return act(m) } }
    }

    // MARK: the thread's cards, resolved when a click lands

    /// The message the thread on screen is open on.
    static func messageId(_ m: AppModel) -> String? { ThreadPhoneState.shared.target(m) }

    static func cards(_ m: AppModel) -> [ThreadCards.Outgoing] {
        guard let thread = ReaderThread.make(m, messageId: messageId(m), withBody: false)?.threadId else { return [] }
        return ThreadCards.outgoing(threadId: thread, core: m.core)
    }

    private static func withCard(_ i: Int, _ m: AppModel, _ act: (ThreadCards.Outgoing) -> Bool) -> Bool {
        let all = cards(m)
        return all.indices.contains(i) ? act(all[i]) : false
    }

    /// The draft the card shows now (the newest saved one, none while the reply is open), with the message the thread is open on.
    private static func withDraft(_ m: AppModel, _ act: (String, String) -> Bool) -> Bool {
        guard let id = messageId(m), let thread = ReaderThread.make(m, messageId: id, withBody: false)?.threadId,
              let d = ThreadCardsRegistry.cardDraft(q.drafts.drafts(threadId: thread, core: m.core), q) else { return false }
        return act(d.id, id)
    }
}
