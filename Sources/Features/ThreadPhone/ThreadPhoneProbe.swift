import Foundation

/// The `rows` answers: the same facts the screen draws, in the order it draws them.
@MainActor
enum ThreadPhoneProbe {
    private static func up(_ m: AppModel) -> Bool { m.overlay == ThreadPhoneState.overlayId || m.surface == ThreadPhoneState.overlayId }
    private static func thread(_ m: AppModel) -> ReaderThread? { ThreadPhoneState.shared.thread(m) }

    /// The open thread's id and what the core says about its message: read flag, archived flag, still listed in the inbox.
    static func open(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m) else { return [] }
        let served = m.core.message(messageId: t.messageId)
        let row = m.rows.first { $0.messageId == t.messageId }
        var r: ControlRow = ["ax": "iphone-thread.open", "thread": t.threadId, "message": t.messageId, "surface": m.surface, "up": up(m), "count": t.messageCount]
        r["thread_stage"] = ThreadOpenStage.shown; r["thread_stage_ms"] = ThreadOpenStage.shownMs   // unit S2.3
        r["read"] = served.map { $0.read as Any } ?? NSNull(); r["archived"] = served.map { $0.archived as Any } ?? NSNull(); r["in_inbox"] = row != nil
        r["pinned"] = row?.pinned ?? false; r["unread"] = row?.unread ?? false; r["labels"] = row?.labelNames ?? []
        r["thread_makes"] = ThreadPhoneState.shared.makes; r["thread_kept_reads"] = ThreadPhoneState.shared.keptReads   // unit T1
        // unit O2.7: the open's mark read, asked and landed (ms since the open, -1: not yet), the reads still running, the keys' hands since the open
        r["mark_read_asked_ms"] = ThreadOpenMark.askedMs; r["mark_read_landed_ms"] = ThreadOpenMark.landedMs; r["mark_read_running"] = ThreadOpenMark.running
        r["keys_hands"] = ThreadPhoneKeys.hands; r["keys_builds"] = ThreadPhoneKeys.builds
        r["sheet"] = ThreadPhoneState.shared.sheet?.rawValue ?? ""; r["pages"] = ThreadPhoneState.shared.pages.count; r["failure"] = ThreadPhoneState.shared.failure ?? ""; r["scheme"] = ThreadDrawn.scheme
        return [r]
    }

    static func subject(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m) else { return [] }
        return [["ax": "iphone-thread.subject", "subject": t.subject, "thread": t.threadId, "size_pt": Double(ThreadDrawn.subjectSize),
                 "title_y": Double(ThreadDrawn.titleY), "form": ThreadDrawn.form, "head_y": Double(ThreadDrawn.headY),
                 "viewport_top": ThreadDrawn.viewport.isNull ? -1 : Double(ThreadDrawn.viewport.minY),
                 "viewport_height": ThreadDrawn.viewport.isNull ? -1 : Double(ThreadDrawn.viewport.height)]]
    }

    /// The page's places as drawn, in global points (-1 where not drawn): the title, the chips' line, the Summary card's top (OM5 of local27),
    /// the header card's line tops in order, its copy line's middle and its end (OM6).
    static func layout() -> [ControlRow] {
        func v(_ x: CGFloat, _ ok: Bool) -> Double { ok ? Double(x) : -1 }
        let d = ThreadDrawn.self
        let tops = d.headerRows.values.map { Double($0.minY) }.sorted()
        return [["ax": "iphone-thread.layout", "title_y": Double(d.titleY), "title_h": Double(d.titleH),
                 "chips_top": v(d.chips.minY, !d.chips.isNull), "chips_h": v(d.chips.height, !d.chips.isNull),
                 "summary_top": v(d.summary.minY, !d.summary.isNull), "header_tops": tops,
                 "header_copy_mid": v(d.headerCopy.midY, !d.headerCopy.isNull), "header_end": v(d.headerCard.maxY, !d.headerCard.isNull)]]
    }

    static func participants(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m) else { return [] }
        return [["ax": "iphone-thread.participants", "names": t.participants, "count_words": ReaderWords.count(t.messageCount)]]
    }

    static func account(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m) else { return [] }
        let a = PhoneAccounts.of(t.accountId, in: m)
        return [["ax": "iphone-thread.account", "id": a.id, "name": a.name, "address": a.address, "mark_colour": a.colour, "mark_icon": a.markIcon]]
    }

    /// The top line: the Back key's word (R11, where Back lands), the mail's place ("1 of 23") and whether each arrow can move.
    static func top(_ m: AppModel) -> [ControlRow] {
        guard thread(m) != nil, let p = ThreadPhoneState.shared.position(m) else { return [] }
        return [["ax": "iphone-thread.top", "back": ThreadPhoneWords.backWord(m), "position": ThreadPhoneWords.position(p.index, p.count),
                 "index": p.index, "count": p.count, "prev": p.index > 1, "next": p.index < p.count]]
    }

    /// Screen 24: whether the header is open, and the words of each of its rows.
    static func header(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m) else { return [] }
        let s = ThreadPhoneState.shared
        let a = PhoneAccounts.of(t.accountId, in: m)
        return [["ax": "iphone-thread.header", "open": s.headerOpen, "from": t.sender, "address": t.open.address, "to": threadNames(t.open.to),
                 "on": a.name, "copied": s.copiedFor == "address:" + t.messageId, "clipboard": ThreadClipboard.text ?? NSNull()]]
    }

    /// Every message in reading order: who, when, folded or open, its first words, what its body is.
    /// The id of the first message whose drawn box (an earlier row, or the open message's sender line) reaches into the page's visible box.
    static func firstVisible(_ m: AppModel) -> String? {
        guard let t = thread(m), !ThreadDrawn.viewport.isNull else { return nil }
        let v = ThreadDrawn.viewport
        return t.entries(earlierOpen: false).first { e in
            let box = e.index == t.earlierCount ? ThreadDrawn.head : (ThreadDrawn.rows[e.index] ?? .null)
            return !box.isNull && box.maxY > v.minY && box.minY < v.maxY
        }?.fact?.id
    }

    static func messages(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m) else { return [] }
        let s = ThreadPhoneState.shared
        return t.entries(earlierOpen: false).map { e -> ControlRow in
            let isOpen = e.index == t.earlierCount
            // the row's box as drawn (the open message: its sender line); -1 where nothing was drawn
            let box = isOpen ? ThreadDrawn.head : (ThreadDrawn.rows[e.index] ?? .null)
            let answered = QuickReplyModel.shared.isOpen && e.fact?.id != nil && QuickReplyModel.shared.replyMessageId == e.fact?.id
            let bar = answered ? ThreadDrawn.bar : .null
            let state: String
            if isOpen { state = ThreadBodyWay.content(t, m) == nil ? "not-downloaded" : "shown" }
            else { state = (e.fact?.preview.isEmpty ?? true) ? "not-downloaded" : "preview" }
            return ["ax": "iphone-thread.messages.\(e.index)", "id": e.fact?.id ?? NSNull(), "from": e.from ?? "", "time": e.time ?? "",
                    "folded": !isOpen && !s.expanded.contains(e.index), "first_line": e.fact?.preview ?? "", "body_state": state, "strip_words": isOpen ? "" : ThreadFoldStrips.firstWords(e.fact), "strip_time": isOpen ? "" : ThreadFoldStrips.day(e.time),
                    "answered": answered, "top": box.isNull ? -1 : Double(box.minY), "height": box.isNull ? -1 : Double(box.height),
                    "bar_top": bar.isNull ? -1 : Double(bar.minY), "bar_height": bar.isNull ? -1 : Double(bar.height)]
        }
    }

    /// The pill: the code, its word ("Copy" / "Copied"), the clipboard this screen wrote, and the message's own flags.
    static func codePill(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m), let code = t.open.code else { return [] }
        let copied = ThreadPhoneState.shared.copiedFor == t.messageId
        let served = m.core.message(messageId: t.messageId)
        return [["ax": "iphone-thread.code-pill", "code": code, "copied": copied, "text": copied ? ThreadPhoneWords.copied : ThreadPhoneWords.copy,
                 "clipboard": ThreadClipboard.text ?? NSNull(), "read": served?.read ?? NSNull(), "archived": served?.archived ?? NSNull(),
                 "in_inbox": m.rows.contains { $0.messageId == t.messageId }]]
    }

    /// The open message's body: shown or not downloaded; the way it is drawn (written in the app's colours, or the sender's paper), the
    /// reading size of its text, the three-dot pill and what it folds.
    static func body(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m) else { return [] }
        let c = ThreadBodyWay.content(t, m)
        var r = bodyRow(message: t.messageId, content: c)
        r["found_marks"] = ThreadFound.drawn; r["found_passage"] = ThreadFound.passage(t)?.text ?? ""
        r["found_key"] = ThreadFound.passage(t).map { ThreadFound.key($0, t) } ?? ""; r["found_marks_for"] = ThreadFound.drawnFor
        let v = ThreadFound.visible
        r["found_mark_top"] = Double(ThreadFound.markTop)
        r["found_words"] = ThreadFound.passage(t).map { ThreadFound.words($0) } ?? []; r["found_move"] = ThreadFound.lastMove; r["found_wait"] = ThreadFoundWait.name; r["found_forgot"] = ThreadFoundWait.forgotNow   // F1.3, F1.6
        r["found_returned_to"] = Double(ThreadFound.returnedTo)
        r["found_visible_top"] = v.isNull ? -1 : Double(v.minY); r["found_visible_bottom"] = v.isNull ? -1 : Double(v.maxY)
        guard let c else { return [r] }
        let s = ThreadPhoneState.shared
        let way = ThreadBodyWay.colours(c)
        let parts = ThreadBodyWay.written(c)
        r["layout"] = c.layout.rawValue; r["colours"] = way.rawValue; r["drawn"] = way == .app ? "written" : "paper"
        r["font_pt"] = way == .app ? Double(ThreadMetrics.reading.size) as Any : NSNull() as Any; r["reading_pt"] = Double(ThreadMetrics.reading.size)
        r["can_switch"] = ThreadBodyWay.canFlip(c); r["dots"] = c.hasQuote; r["fold_open"] = s.foldOpen
        r["main_paragraphs"] = parts.main.count; r["folded_shown"] = s.foldOpen && way == .app ? parts.folded.count : 0
        r["sample"] = s.sample?.name ?? ""
        // frame 25's pictures line on the paper: its sentence and whether Load once is offered (the Mac's words)
        let line = way == .app ? nil : ThreadPhoneBody.picturesLine(c, asked: s.picturesOnce)
        r["pictures_line"] = line ?? ""; r["load_once"] = line != nil && c.blockedPictures > 0 && !s.picturesOnce; r["pictures_asked"] = s.picturesOnce
        return [r]
    }

    /// The body row for what the core holds: no content is "not-downloaded" with the sentence the screen says.
    static func bodyRow(message: String, content: MessageBodyContent?) -> ControlRow {
        guard let content else {
            return ["ax": "iphone-thread.body", "message": message, "state": "not-downloaded", "text": ThreadPhoneWords.notDownloaded]
        }
        return ["ax": "iphone-thread.body", "message": message, "state": "shown", "text": String(content.plainText.prefix(ThreadPhoneProbe.textPrefix))]
    }

    /// How many characters of a shown body the row carries.
    private static let textPrefix = 160

    /// A146: the paper's fit as the live web view shows it now.
    static func paper(_ m: AppModel) -> [ControlRow] {
        guard thread(m) != nil else { return [] }
        let f = ThreadPhoneState.shared.paper
        f.readLive()
        return [["ax": "iphone-thread.paper", "loaded": f.loaded, "natural": Double(f.natural), "pane": Double(f.pane), "fit": Double(f.fit),
                 "zoom": Double(f.zoom), "cut_at_right": f.cutAtRight, "scrolls_both_ways": f.scrollsBothWays,
                 "content_w": Double(f.contentWidth), "content_h": Double(f.contentHeight), "box_w": Double(f.boundsWidth), "box_h": Double(f.boundsHeight), "shown": Double(f.shown), "web_view": f.hasView]]
    }

    static func attachments(_ m: AppModel) -> [ControlRow] {
        guard let t = thread(m) else { return [] }
        return t.attachmentNames.enumerated().map { (i, name) -> ControlRow in ["ax": "iphone-thread.attachments.\(i)", "name": name] }
    }
}
