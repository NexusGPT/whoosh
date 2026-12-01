import Foundation

/// The open mail's registrations on the socket: rows, clicks and keys register here, never in a hub. Every click id is the id of a DRAWN
/// control (`accessibilityIdentifier`), and every drawn control has its click; the foot bar's keys are the frame's (`iphone-thread.key.*`,
/// PhoneFrameFeature). One drive seam has no control, as the Mac's reader has (`mac-main.reader.body.sample.*`): `iphone-thread.body.sample.*`.
public enum ThreadPhoneFeature: FeatureModule {
    public static let id = "threadphone"
    public static let surfaces: [String] = ["iphone-thread"]

    static var state: ThreadPhoneState { .shared }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            "iphone-thread.open": { m in ThreadPhoneProbe.open(m) },
            "iphone-thread.summary": { m in state.thread(m).map { [ThreadSummaryCard.row(threadId: $0.threadId)] } ?? [] },
            "iphone-thread.subject": { m in ThreadPhoneProbe.subject(m) },
            // what the screen draws, served at all times (also while the page leaves): the film's reading of the leaving page
            "iphone-thread.drawn": { m in [["ax": "iphone-thread.drawn", "shown_message": ThreadDrawn.shownMessage, "shown_subject": ThreadDrawn.shownSubject,
                                            "scroll_y": Double(ThreadDrawn.scrollY), "content_h": Double(ThreadCardFrames.shared.content.height), "sheet_nil_dropped": ThreadDrawn.sheetNilDropped, "at_bottom": ThreadDrawn.atBottom, "room_follows": ThreadDrawn.roomFollows,
                                            "row_scroll": ThreadDrawn.rowScroll, "scroll_inset_top": Double(ThreadDrawn.insetTop), "first_visible": ThreadPhoneProbe.firstVisible(m) ?? NSNull(),
                                            "leaving": ThreadPhoneState.shared.leaving ?? "",
                                            "summary_bottom": ThreadDrawn.summary.isNull ? -1 : Double(ThreadDrawn.summary.maxY),
                                            "folds_top": ThreadDrawn.folds.isNull ? -1 : Double(ThreadDrawn.folds.minY),
                                            "folds_bottom": ThreadDrawn.folds.isNull ? -1 : Double(ThreadDrawn.folds.maxY),
                                            "head_mid": ThreadDrawn.head.isNull ? -1 : Double(ThreadDrawn.head.midY)]] },
            "iphone-thread.participants": { m in ThreadPhoneProbe.participants(m) },
            "iphone-thread.layout": { _ in ThreadPhoneProbe.layout() },
            "iphone-thread.account": { m in ThreadPhoneProbe.account(m) },
            "iphone-thread.messages": { m in ThreadPhoneProbe.messages(m) },
            "iphone-thread.code-pill": { m in ThreadPhoneProbe.codePill(m) },
            "iphone-thread.body": { m in ThreadPhoneProbe.body(m) },
            "iphone-thread.paper": { m in ThreadPhoneProbe.paper(m) },
            "iphone-thread.attachments": { m in ThreadPhoneProbe.attachments(m) },
            "iphone-thread.top": { m in ThreadPhoneProbe.top(m) },
            "iphone-thread.header": { m in ThreadPhoneProbe.header(m) },
            "iphone-thread.more": { m in ThreadSheetProbe.more(m) },
            "iphone-thread.label": { m in ThreadSheetProbe.label(m) },
            "iphone-thread.snooze": { m in ThreadSheetProbe.snooze(m) },
            "iphone-thread.why": { m in ThreadSheetProbe.why(m) },
            "iphone-thread.note": { m in ThreadSheetProbe.note(m) },
            "iphone-thread.files": { m in ThreadSheetProbe.files(m) },
            "iphone-thread.preview": { m in ThreadSheetProbe.preview(m) },
            "iphone-thread.block": { m in ThreadSheetProbe.block(m) },
            "iphone-thread.cards": { m in ThreadCardFocus.row(m) },
        ]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        var c: [String: (AppModel) -> Bool] = [
            "iphone-thread.back": { m in state.close(m) },
            // The reply door, kept by its id (the reply part's registration and check read it); drawn by the frame as the field `iphone-thread.key.field`.
            "iphone-thread.reply": { m in state.reply(m) },
            "iphone-thread.prev": { m in state.step(-1, m) },
            "iphone-thread.next": { m in state.step(1, m) },
            "iphone-thread.why": { m in guard state.thread(m) != nil else { return false }; state.sheet = .why; return true },
            "iphone-thread.sender": { m in state.toggleHeader(m) },
            "iphone-thread.header.copy": { m in state.headerOpen && state.copyAddress(m) },
            "iphone-thread.code-pill": { m in state.copyCode(m) },
            "iphone-thread.reload": { m in state.reload(m) },
            "iphone-thread.body.dots": { m in state.toggleFold(m) },
            "iphone-thread.body.paper": { _ in state.paper.zoomToOwnSize() },
            "iphone-thread.files": { m in guard !(state.thread(m)?.attachmentNames.isEmpty ?? true) else { return false }; state.openFiles(); return true },
            "iphone-thread.files.back": { _ in guard !state.pages.isEmpty else { return false }; state.pages = []; return true },
            "iphone-thread.preview.done": { _ in guard state.pages.count > 1 else { return false }; state.pages = []; return true },
            "iphone-thread.preview.retry": { m in guard case .preview(let i)? = state.pages.last else { return false }; return ThreadFileShelf.shared.retry(i, m) },
            "iphone-thread.failure.ok": { _ in guard state.failure != nil else { return false }; state.clearFailure(); return true },
            "iphone-thread.note.save": { m in state.noteOpen && state.saveNote(m) },
            "iphone-thread.note.close": { _ in guard state.noteOpen else { return false }; state.noteOpen = false; return true },
            "iphone-thread.why.open-label": { m in state.sheet == .why && state.openLabelPage(m) },
            "iphone-thread.why.move": { _ in guard state.sheet == .why else { return false }; state.sheet = .label; return true },
            "iphone-thread.block.confirm": { m in state.block(m) },
            "iphone-thread.block.cancel": { _ in guard state.sheet == .block else { return false }; state.sheet = nil; return true },
            "iphone-thread.label.create": { m in
                guard state.sheet == .label else { return false }
                return state.applyLabel(state.labelQuery.trimmingCharacters(in: .whitespaces), create: true, m)
            },
            "iphone-thread.snooze.confirm": { m in
                guard state.sheet == .snooze, SnoozeRequest.shared.picking else { return false }
                return state.snooze(.at(atMs: SnoozeChoice.ms(SnoozeRequest.shared.date)), m)
            },
            "iphone-thread.snooze.pick": { _ in guard state.sheet == .snooze else { return false }; SnoozeRequest.shared.picking.toggle(); return true },
        ]
        let m = AppModel.shared
        for (id, act) in ThreadMoreActs.all { c["iphone-thread.more." + id] = { m in state.sheet == .more && act(m) } }
        for line in ThreadSnooze.lines {
            c["iphone-thread.snooze." + line] = { m in
                guard state.sheet == .snooze, let choice = ThreadSnooze.choice(line) else { return false }
                return state.snooze(choice.when, m)
            }
        }
        for name in ["designed", "written", "wide"] { c["iphone-thread.body.sample." + name] = { m in state.showSample(name, m) } }
        // A tap on an inbox row opens its mail (the inbox registers the swipes and the menu, not the tap itself).
        for i in 0..<max(InboxPhoneState.shared.rows(m).count, 1) { c["iphone-inbox.list.row.\(i)"] = { m in InboxPhoneOpenAsk.tap(row: i, in: m) } }
        // the test copy's scroll door (the fixture core only): the open mail's page to 0, 100, 200, 300 points, or its end
        if m.host.fixture != nil {
            for y in [0, 100, 200, 300] { c["iphone-thread.test.scroll.\(y)"] = { _ in ThreadFound.heldByPerson = true; state.scrollAsk = CGFloat(y); return true } }
            c["iphone-thread.test.scroll.end"] = { _ in state.scrollAsk = -1; return true }
        }
        let t = state.thread(m)
        for i in 0..<max(t?.earlierCount ?? 0, 1) {
            c["iphone-thread.messages.\(i)"] = { m in
                guard let t = state.thread(m), i < t.earlierCount else { return false }
                state.toggleExpanded(i)
                return true
            }
        }
        for i in 0..<max(t?.attachmentNames.count ?? 0, 1) {
            c["iphone-thread.attachments.\(i)"] = { m in guard i < (state.thread(m)?.attachmentNames.count ?? 0) else { return false }; state.preview(i); return true }
            c["iphone-thread.files.row.\(i)"] = { m in guard state.pages.last == .files, i < ThreadFiles.of(state, m).count else { return false }; state.preview(i); return true }
        }
        for i in 0..<max(state.labelChoices(m).count, 1) {
            c["iphone-thread.label.row.\(i)"] = { m in
                let list = state.labelChoices(m)
                guard state.sheet == .label, i < list.count else { return false }
                return state.applyLabel(list[i].name, create: false, m)
            }
        }
        return c
    }

    public static func keyBindings() -> [String: (AppModel) -> Bool] {
        ["Escape": { m in
            guard m.overlay == ThreadPhoneState.overlayId else { return false }
            if state.sheet != nil { state.sheet = nil; return true }
            if !state.pages.isEmpty { state.pages.removeLast(); return true }
            return state.close(m)
        }]
    }

    /// The note sheet and the label sheet own their text while they are up: `type` writes into the one that is up.
    public static func typeText(_ text: String, _ m: AppModel) -> Bool {
        switch state.sheet {
        case .note?: state.noteDraft += text; return true
        case .label?: state.labelQuery += text; return true
        default: return false
        }
    }
}
