import SwiftUI

/// One send of the thread as a card (screens 37 and 39): the caption says where it stands (a ring and "Sending in N s", "Sent 09:41", or a dot and
/// "Not sent"), the text, and the acts: Undo send while it waits; Send now, Continue draft and Discard draft when it was refused.
/// A refused card says in a sentence of the app's language what happened, and keeps the engine's own words under Details (SPEC A144).
struct ReplyPhoneOutgoingCard: View {
    let card: ThreadCards.Outgoing
    let index: Int
    let messageId: String
    let now: Date
    private let m = AppModel.shared
    private let state = ReplyPhoneState.shared

    var body: some View {
        ReplyPhoneCardFrame(text: card.text, lifted: lifted, measureAx: ReplyPhoneIds.outgoing(index)) {
            caption
        } acts: {
            acts
        }
        .accessibilityElement(children: .contain)
        .whooshAx(ReplyPhoneIds.outgoing(index))
    }

    private var lifted: Bool { if case .sent = ReplyPhoneState.shown(card) { return false }; return true }

    // MARK: the caption

    @ViewBuilder private var caption: some View {
        switch ReplyPhoneState.shown(card) {
        case .waiting(let until):
            let c = countdown(until)
            let held = state.heldNote != nil      // TEST COPIES ONLY (the hold door): the count stands still for a picture, 6 s of 10 (drawing 37), never counting down
            // `.lift small` (12.5 semibold, uppercase, gap 7) with the board's ring (`.ring`: 22 pt, a 4 pt band, the accent for what is left over the line colour).
            HStack(spacing: WhooshSpacing.s6) {
                ZStack {
                    Circle().stroke(WhooshPalette.separator, lineWidth: WhooshSpacing.s4)
                    Circle().trim(from: 0, to: held ? 0.6 : c.fraction(at: now))
                        .stroke(WhooshPalette.selection, style: StrokeStyle(lineWidth: WhooshSpacing.s4, lineCap: .butt)).rotationEffect(.degrees(-90))
                }
                .padding(WhooshSpacing.s2).frame(width: WhooshSpacing.s20 + WhooshSpacing.s2, height: WhooshSpacing.s20 + WhooshSpacing.s2)
                Text(held ? ThreadCardCopy.sendingIn(6) : (c.isExpired(at: now) ? ThreadCardCopy.sendingNow : ThreadCardCopy.sendingIn(c.secondsLeft(at: now))))
                    .phoneText(PhoneType.footnote, emphasized: true).textCase(.uppercase).foregroundStyle(WhooshPalette.secondaryLabel).contentTransition(.numericText(countsDown: true))
            }
        case .sending:
            Text(ThreadCardCopy.sendingNow).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
        case .offline:
            Text(ThreadCardCopy.offline).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
        case .sent(let at):
            Text(ThreadCardCopy.sent(at)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
        case .failed(let words, let code, let account):
            failedCaption(words, code, account)
        }
    }

    @ViewBuilder private func failedCaption(_ words: String, _ code: String?, _ account: String) -> some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
            // One head for both refused cards (drawings 39: the orange dot and small capitals); while the engine tries again the head says so, in the Mac's words.
            HStack(spacing: WhooshSpacing.s6) {
                Circle().fill(WhooshPalette.warning).frame(width: PhoneMetrics.unreadDot, height: PhoneMetrics.unreadDot)
                Text(card.retryAtMs.flatMap { ReplyPhoneWords.retryCaption(nextMs: $0, now: now) } ?? ReplyPhoneWords.notSent)
                    .phoneText(PhoneType.footnote, emphasized: true).textCase(.uppercase).foregroundStyle(WhooshPalette.secondaryLabel)
            }
            Text(sentence(code, account.isEmpty ? senderName : account)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label)
            // The time is said once: the head carries it ("Trying again in N min") up to two hours; beyond, the head reads "Not sent" and this line says when.
            if let next = card.retryAtMs, ReplyPhoneWords.retryCaption(nextMs: next, now: now) == nil {
                Text(ReplyPhoneWords.retryAt(next)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label)
            }
            Button { PhoneTouchRecord.acted(); state.toggleDetails(card.id) } label: {
                Text(ReplyPhoneWords.details).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.selection)
                    .frame(minHeight: PhoneMetrics.roundButton, alignment: .leading).contentShape(Rectangle())
            }
            .buttonStyle(.plain).accessibilityValue(state.detailsOpen.contains(card.id) ? "open" : "").whooshAx(ReplyPhoneIds.outgoingDetails(index))
            if state.detailsOpen.contains(card.id) {
                Text(code.map { "\(words) \($0)" } ?? words).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
            }
        }
    }

    private func sentence(_ code: String?, _ account: String) -> String {
        ReplyPhoneWords.refusal(code: code, account: account, retrying: card.retryAtMs != nil)
    }

    private var senderName: String { m.core.accounts().first { $0.id == card.accountId }?.name ?? "" }

    /// The window the engine granted: the open reply's own countdown while it is this send's, else what is left until the engine's deadline.
    private func countdown(_ untilMs: Int64) -> UndoCountdown {
        if QuickReplyModel.shared.outboxId == card.id, case .counting(_, let c) = QuickReplyModel.shared.phase { return c }
        let left = max(0, Double(untilMs) / 1000 - now.timeIntervalSince1970)
        let total = WhooshConstants.UNDO_SEND_DEFAULT_S
        return UndoCountdown(startedAt: now.addingTimeInterval(left - Double(total)), seconds: total)
    }

    // MARK: the acts

    @ViewBuilder private var acts: some View {
        switch ReplyPhoneState.shown(card) {
        case .waiting(let until):
            if state.heldNote != nil || !countdown(until).isExpired(at: now) {
                HStack(spacing: WhooshSpacing.s10) {
                    ReplyPhonePill(word: ReplyPhoneWords.undoSend, ax: ReplyPhoneIds.outgoingUndo(index)) { _ = state.undoSend(m) }
                    Spacer(minLength: 0)
                    // `.lift .acts .r`: "to <name>" at the right, in the quiet ink, for the send this reply made (the name the capsule says)
                    if QuickReplyModel.shared.outboxId == card.id, !state.sentTo.isEmpty {
                        Text(Words.text("to %@", state.sentTo)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                    }
                }
            }
        case .failed:
            ReplyPhoneActRow {
                ReplyPhonePill(word: ReplyPhoneWords.sendNow, ax: ReplyPhoneIds.outgoingSendNow(index), accent: true) { _ = state.sendNow(card.id, m) }
                ReplyPhonePill(word: ReplyPhoneWords.continueDraft, ax: ReplyPhoneIds.outgoingContinue(index)) { _ = state.continueFailed(card.id, messageId: messageId, m) }
            } last: {
                ReplyPhonePill(word: ReplyPhoneWords.discardDraft, ax: ReplyPhoneIds.outgoingDiscard(index), destructive: true) { _ = state.discardFailed(card.id, m) }
            }
        default:
            EmptyView()
        }
    }
}

/// The kept draft (screen 38): "Draft · kept 09:40", its first lines, and Send, Continue draft and Discard draft.
struct ReplyPhoneDraftCard: View {
    let draft: DraftSummary
    let messageId: String
    private let m = AppModel.shared
    private let state = ReplyPhoneState.shared

    var body: some View {
        ReplyPhoneCardFrame(text: draft.firstLines, lifted: true, measureAx: nil) {
            Text(ReplyPhoneWords.draftKeptAt(ReplyPhoneWords.time(draft.savedAt))).phoneText(PhoneType.footnote, emphasized: true).textCase(.uppercase).foregroundStyle(WhooshPalette.secondaryLabel)
        } acts: {
            ReplyPhoneActRow {
                ReplyPhonePill(word: ReplyPhoneWords.send, ax: ReplyPhoneIds.draftSend, accent: true) { _ = state.sendDraft(draft.id, messageId: messageId, m) }
                ReplyPhonePill(word: ReplyPhoneWords.continueDraft, ax: ReplyPhoneIds.draftContinue) { _ = state.continueDraft(messageId: messageId, m) }
            } last: {
                ReplyPhonePill(word: ReplyPhoneWords.discardDraft, ax: ReplyPhoneIds.draftDiscard, destructive: true) { _ = state.discardDraft(draft.id, m) }
            }
        }
        .accessibilityElement(children: .contain)
        .whooshAx(ReplyPhoneIds.draft)
    }
}
