import SwiftUI   // R1r1.3: the app's own state (UIApplication) at a leave

/// What the socket's `rows iphone-reply.*` answer: the same facts the screen draws, read from the same objects, so the probe and the drawing cannot disagree.
@MainActor
enum ReplyPhoneProbe {
    static func phaseWord(_ p: QuickReplyModel.Phase) -> String {
        switch p {
        case .closed: "closed"
        case .editing: "editing"
        case .counting: "sending"
        case .failed: "failed"
        }
    }

    static func aiWord(_ p: QuickReplyAIState.Phase) -> String {
        switch p {
        case .idle: "idle"
        case .asking: "asking"
        case .writing: "writing"
        case .ready: "ready"
        case .failed: "failed"
        }
    }

    /// The screen as presented: `presentation` is `full` for a screen pushed on the root's stack with no sheet over it, `sheet` for a sheet. The drawn
    /// height and the space the frame gave are the screen's own geometry (a full screen fills the space it is given).
    static func state(_ m: AppModel) -> ControlRow {
        let q = QuickReplyModel.shared, s = ReplyPhoneState.shared, nav = PhoneRouter.shared.nav
        var onTop = false
        if case .part(let key)? = nav.top, key.surface == ReplyPhoneIds.surface { onTop = true }
        var row: ControlRow = ["ax": ReplyPhoneIds.state, "surface": m.surface, "is_open": q.isOpen, "on_top": onTop, "sheet": nav.sheet != nil]
        row["presentation"] = nav.sheet != nil ? "sheet" : (onTop ? "full" : "none")
        row["drawn_h"] = Double(s.drawnHeight); row["space_h"] = Double(s.spaceHeight); row["last_send"] = s.lastSend; row["head"] = ReplyPhoneKeys.inColumn ? "pane" : "top-line"; row["title_y"] = Double(s.titleY); row["title_shown"] = !q.header.open || ReplyPhoneKeys.inColumn
        row["thread_id"] = q.threadId ?? ""; row["message_id"] = s.messageId ?? ""
        row["phase"] = phaseWord(q.phase); row["text"] = q.draft
        row["can_send"] = s.canSend; row["kept_note"] = s.canSend
        row["outbox_id"] = q.outboxId ?? ""; row["sent_to"] = s.sentTo
        if case .counting(_, let c) = q.phase { row["seconds"] = c.secondsLeft(at: Date()) }
        row["ai_phase"] = aiWord(q.ai.phase); row["ai_mark"] = q.ai.shown ? ReplyPhoneWords.aiDraft : ""
        row["ai_text"] = q.ai.draft?.text ?? ""; row["ai_passages"] = q.ai.draft?.excerptIds.count ?? 0
        row["ai_passages_line"] = (q.ai.draft?.excerptIds.count ?? 0) > 0 ? ReplyPhoneWords.passages(q.ai.draft?.excerptIds.count ?? 0) : ""
        row["ai_options_instruction"] = q.ai.options.instructionBefore; row["ai_writes"] = q.ai.writes
        row["header_open"] = q.header.open; row["to"] = q.header.to.map { $0.name.isEmpty ? $0.address : $0.name }
        row["cc"] = q.header.cc; row["subject"] = q.header.subject; row["from"] = q.context.from; row["from_open"] = q.fromOpen
        row["quoted_open"] = s.quotedOpen
        row["failure"] = q.failureWords ?? q.ai.failureWords ?? q.header.refusal ?? ""; row["failure_details"] = q.failureDetails ?? ""
        row["details_open"] = s.detailsOpen.contains("line")
        row["focused"] = s.focusedField; row["body_focused"] = s.focusedField == "body"; row["text_len"] = q.draft.count; row["dictating"] = s.dictating; row["header_focus"] = "\(q.header.focus)"; row["ai_focus"] = "\(q.ai.focus)"; row["draft_len"] = q.draft.count
        row["mic_failure"] = s.speech.failure; row["mic"] = s.micTaps > 0 ? s.speech.mic.rawValue : "idle"; row["mic_taps"] = s.micTaps; row["in_column"] = ReplyPhoneKeys.inColumn; row["own_tools"] = s.toolRowsMounted; row["discard_x"] = Double(s.discardMinX); row["stop_bottom"] = Double(s.stopBottom); row["caption_bottom"] = Double(s.captionBottom); row["stop_top"] = Double(s.stopBottom) - 64; row["dictation_title_y"] = Double(s.dictationTitleY); row["dictation_head"] = s.dictating ? s.dictationHead : ""; row["title_in_head"] = Double(s.titleInHead); row["quote_top"] = Double(ReplyPhoneFoot.quoteTop); row["quote_bottom"] = Double(ReplyPhoneFoot.quoteBottom); row["view_foot"] = Double(ReplyPhoneFoot.viewFoot); row["scrolled"] = ReplyPhoneFoot.scrolled; row["marks_ms"] = ReplyPhoneMarks.line; row["tool_pairs"] = (ReplyPhoneKeys.set()?.keys.filter { $0.slot == .footTool || $0.slot == .tools }.map { "\($0.id)=\(Words.text($0.word))" }) ?? []; row["tool_words"] = (ReplyPhoneKeys.set()?.keys.filter { $0.slot == .footTool || $0.slot == .tools }.map { Words.text($0.word) }) ?? []
        let a = ReplyPhoneFocusAsks.self   // R1.1: the leave's facts of the current open
        row["focus_held_ms"] = a.heldMs; row["focus_left_ms"] = a.leftMs; row["focus_left_turns"] = a.leftTurns; row["focus_left_to"] = a.leftTo
        row["focus_left_touched"] = a.leftTouched; row["focus_left_keyed"] = a.leftKeyed; row["focus_leave_reasks"] = a.leaveReasks; row["focus_left_kb"] = a.leftKb; row["focus_left_active"] = a.leftActive
        row["focus_asks"] = ReplyPhoneFocusAsks.asks; row["focus_reasks"] = ReplyPhoneFocusAsks.reasks; row["focus_taken_by"] = ReplyPhoneFocusAsks.takenBy   // F3.3: this open's asks and what took the focus
        row["stack"] = nav.path.map(\.surfaceName).joined(separator: ">")   // the root's one stack as it is now, read when a pop lands elsewhere than the thread
        return row
    }

    /// The Details of a refused card, one row at its id while that card is refused (the picture runner waits on it) and none otherwise.
    static func details(_ i: Int, _ m: AppModel) -> [ControlRow] {
        let all = ReplyPhoneFeature.cards(m)
        guard all.indices.contains(i), case .failed = all[i].state else { return [] }
        return [["ax": ReplyPhoneIds.outgoingDetails(i), "open": ReplyPhoneState.shared.detailsOpen.contains(all[i].id)]]
    }

    /// The sentence under a refused speech download, one row while it shows (an element of the view is not a row: the socket reads row sources only).
    static func speechLine() -> [ControlRow] {
        let s = ReplyPhoneState.shared
        guard QuickReplyModel.shared.isOpen, !s.dictating, !s.speech.failure.isEmpty else { return [] }
        return [["ax": ReplyPhoneIds.speechLine, "words": s.speech.failure]]
    }

    /// While listening on the closed Duo, the key set the frame is handed: the act is Done with the check mark and no tool is registered. One row, only then (a picture waits on it).
    static func dictateKeys() -> [ControlRow] {
        guard ReplyPhoneState.shared.dictating, let set = ReplyPhoneKeys.set() else { return [] }
        let act = set.keys.first { $0.slot == .act }
        let tools = set.keys.filter { $0.slot == .tools || $0.slot == .footTool }
        return [["ax": ReplyPhoneIds.dictateKeys, "act_word": act?.word ?? "", "act_symbol": act?.symbol ?? "", "tools": tools.map(\.id), "closed_duo": ReplyPhoneKeys.closedDuo]]
    }

    /// Served once the screen (or its dictation view) has appeared and the push has ended (its left edge at 0): what a picture waits on. No timer.
    static func settled(_ appeared: Bool, _ ax: String) -> [ControlRow] {
        guard appeared, abs(ReplyPhoneState.shared.screenX - PhoneFrameState.shared.origin.x) < 0.5 else { return [] }   // at the app box's own left edge (0 on a phone, the box's place on the closed Duo)
        return [["ax": ax]]
    }

    /// The mail answered as the screen draws it, folded to one line: one row while the reply is open on a thread, none otherwise.
    static func quoted() -> [ControlRow] {
        let q = QuickReplyModel.shared, s = ReplyPhoneState.shared
        guard q.isOpen, let t = s.thread else { return [] }
        return [["ax": ReplyPhoneIds.quoted, "from": t.open.from, "line": "\(t.open.time) · \(t.open.preview)", "open": s.quotedOpen]]
    }

    static func dictate() -> [ControlRow] {
        let p = PhoneSpeech.shared, s = ReplyPhoneState.shared
        guard QuickReplyModel.shared.isOpen else { return [] }
        let model: String
        switch p.model {
        case .ready: model = "ready"
        case .missing: model = "missing"
        case .downloading: model = "downloading"
        case .failed: model = "failed"
        }
        return [["ax": ReplyPhoneIds.dictate, "state": s.micTaps > 0 ? p.mic.rawValue : "idle", "model": model, "percent": p.mic == .downloading ? p.percent : 0,
                 "live": p.liveWords, "line": p.line, "taps": s.micTaps, "dictated": p.dictated,
                 "speech_note": p.mic == .listening && p.line.isEmpty ? ReplyPhoneWords.speechLine : "", "speech_language": ReplyPhoneWords.speechLanguage,
                 "to": QuickReplyModel.shared.header.to.first.map { $0.name.isEmpty ? $0.address : $0.name } ?? "", "quoted": s.thread != nil]]
    }

    /// The acts of a card end inside the card's content (a pill the screen has drawn and measured; true when none has been measured yet is never answered: false).
    static func actsFit(_ ids: [String]) -> Bool {
        let s = ReplyPhoneState.shared
        let ends = ids.compactMap { s.pillMaxX[$0] }
        guard !ends.isEmpty, s.cardContentMaxX > 0 else { return false }
        return ends.max()! <= s.cardContentMaxX + 0.5
    }

    /// The two numbers behind `acts_fit` (global points): where the farthest act ends and where the card's content ends, so a log says by how much.
    static func actsEnd(_ ids: [String]) -> Double { Double(ids.compactMap { ReplyPhoneState.shared.pillMaxX[$0] }.max() ?? 0) }

    /// One row per send of the thread on screen: its state, its sentence and the engine's words (under Details), and the ids of its acts.
    static func cards(_ m: AppModel) -> [ControlRow] {
        ReplyPhoneFeature.cards(m).enumerated().map { i, c in
            var row: ControlRow = ["ax": ReplyPhoneIds.outgoing(i), "id": c.id, "text": c.text, "account": c.accountId]
            switch ReplyPhoneState.shown(c) {
            case .waiting:
                row["state"] = "waiting"; row["undo"] = ReplyPhoneIds.outgoingUndo(i)
                if QuickReplyModel.shared.outboxId == c.id, case .counting(_, let cd) = QuickReplyModel.shared.phase { row["seconds"] = cd.secondsLeft(at: Date()) }
            case .sending: row["state"] = "sending"
            case .offline: row["state"] = "offline"
            case .sent(let at): row["state"] = "sent"; row["time"] = ReplyPhoneWords.time(at)
            case .failed(let words, let code, let account):
                let name = account.isEmpty ? (m.core.accounts().first { $0.id == c.accountId }?.name ?? "") : account
                row["state"] = "failed"; row["title"] = ReplyPhoneWords.notSent
                row["sentence"] = ReplyPhoneWords.refusal(code: code, account: name, retrying: c.retryAtMs != nil)
                row["retry_at_ms"] = c.retryAtMs.map { Int($0) } ?? 0; row["retry_line"] = c.retryAtMs.flatMap { ReplyPhoneWords.retryCaption(nextMs: $0, now: Date()) == nil ? ReplyPhoneWords.retryAt($0) : nil } ?? ""   // the line as drawn: only when the head has no countdown
                row["retry_caption"] = c.retryAtMs.flatMap { ReplyPhoneWords.retryCaption(nextMs: $0, now: Date()) } ?? ""
                row["engine_words"] = words; row["code"] = code ?? ""; row["details_open"] = ReplyPhoneState.shared.detailsOpen.contains(c.id)
                row["send_now"] = ReplyPhoneIds.outgoingSendNow(i); row["continue"] = ReplyPhoneIds.outgoingContinue(i)
                row["discard"] = ReplyPhoneIds.outgoingDiscard(i); row["details"] = ReplyPhoneIds.outgoingDetails(i)
                row["acts_fit"] = actsFit([ReplyPhoneIds.outgoingSendNow(i), ReplyPhoneIds.outgoingContinue(i), ReplyPhoneIds.outgoingDiscard(i)])
                row["acts_end"] = actsEnd([ReplyPhoneIds.outgoingSendNow(i), ReplyPhoneIds.outgoingContinue(i), ReplyPhoneIds.outgoingDiscard(i)]); row["content_end"] = Double(ReplyPhoneState.shared.cardContentMaxX)
                row["send_now_word"] = ReplyPhoneWords.sendNow; row["continue_word"] = ReplyPhoneWords.continueDraft; row["discard_word"] = ReplyPhoneWords.discardDraft
            }
            if let span = ReplyPhoneState.shared.cardSpan[ReplyPhoneIds.outgoing(i)] { row["top_y"] = Double(span.top); row["bottom_y"] = Double(span.bottom) }   // global points, read-only
            return row
        }
    }

    /// The kept draft's card: how many drafts the thread holds, how many cards are drawn (none beside the open reply, one when several are saved), and the newest.
    static func draftCards(_ m: AppModel) -> [ControlRow] {
        guard let id = ReplyPhoneFeature.messageId(m), let thread = ReaderThread.make(m, messageId: id, withBody: false)?.threadId else { return [] }
        let q = QuickReplyModel.shared
        let saved = q.drafts.drafts(threadId: thread, core: m.core)
        let shown = ThreadCardsRegistry.cardDraft(saved, q)
        var row: ControlRow = ["ax": ReplyPhoneIds.draftCards, "saved": saved.count, "cards": shown == nil ? 0 : 1, "newest": ThreadCardsRegistry.newestDraft(saved)?.id ?? "",
                               "deleted_line": q.showsDeletedLine(threadId: thread)]
        if let d = shown {
            row["id"] = d.id; row["lines"] = d.firstLines; row["kept"] = ReplyPhoneWords.time(d.savedAt)
            row["acts_fit"] = actsFit([ReplyPhoneIds.draftSend, ReplyPhoneIds.draftContinue, ReplyPhoneIds.draftDiscard])
            row["acts_end"] = actsEnd([ReplyPhoneIds.draftSend, ReplyPhoneIds.draftContinue, ReplyPhoneIds.draftDiscard]); row["content_end"] = Double(ReplyPhoneState.shared.cardContentMaxX)
            row["send"] = ReplyPhoneIds.draftSend; row["continue"] = ReplyPhoneIds.draftContinue; row["discard"] = ReplyPhoneIds.draftDiscard
        }
        return [row]
    }
}

/// UNIT F3 (the lead's rulings F3.1 and F3.3; s252 round 1 on c143dec80: the reply open with no focus, `focused ''`): the asks of the body's
/// focus for the reply's current open (ReplyPhoneState.openMark; ReplyPhoneScreen.askBody). Plain counts written at the asks only, served on the
/// reply's record: `focus_asks`, `focus_reasks` (the asks after the first), `focus_taken_by` (what took the focus last: "", "release", "field",
/// "leave"); `asking` while this open still asks; `limit` the most asks of one open, each on a later main turn: a bound, never a loop.
@MainActor
enum ReplyPhoneFocusAsks {
    static let limit = 4
    static var asks = 0
    static var reasks = 0
    static var takenBy = ""
    static var asking = false
    /// A new open: its asks counted from 0, nothing has taken its focus yet.
    static func began() { asks = 0; reasks = 0; takenBy = ""; asking = true }
    /// R1r1.1: the open's marks (its time, turn, draft) written where the open BEGINS (ReplyPhoneScreen, after state.begin and openIfTop), once per
    /// open mark: began() runs from onChange(of: openMark), which never sees an open whose mark moved before the screen first drew (s324)
    static func opened(_ mark: Int) {
        guard mark != markedOpen else { return }
        markedOpen = mark; openedAt = Date(); openTurn = PhoneFrameLoop.turn; draftAtOpen = QuickReplyModel.shared.draft; SearchResultTouch.install()
        heldMs = -1; leftMs = -1; leftTurns = -1; leftTo = ""; leftTouched = false; leftKeyed = false; leftKb = -1; leftActive = true; leaveReasks = 0
    }
    /// R1.1, R1r1.3: the leave's facts, the keyboard's height as the frame holds it and the app's state included
    static func noteLeave(to: String, draft: String) {
        leftMs = ms(); leftTurns = markedOpen < 0 ? -1 : PhoneFrameLoop.turn - openTurn; leftTo = to; leftKeyed = draft != draftAtOpen
        leftTouched = markedOpen >= 0 && (SearchResultTouch.at.map { $0 > openedAt } ?? false); leftKb = Double(PhoneFrameState.shared.keyboardHeight)
        #if canImport(UIKit)
        leftActive = UIApplication.shared.applicationState == .active
        #endif
    }
    /// R1.1: the current open's facts, written at the open, at the body's first hold and at a leave (ms since the open; -1 not yet).
    static var openedAt = Date.distantPast, openTurn = 0, draftAtOpen = "", markedOpen = -1
    static var heldMs = -1, leftMs = -1, leftTurns = -1, leftTo = "", leftTouched = false, leftKeyed = false, leaveReasks = 0, leftKb = -1.0, leftActive = true
    static func ms() -> Int { markedOpen < 0 ? -1 : Int(Date().timeIntervalSince(openedAt) * 1000) }   // R1r1.1: no open time, -1
}
