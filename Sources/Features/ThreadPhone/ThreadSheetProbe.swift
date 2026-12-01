import Foundation

/// The `rows` answers of the sheets and pages over the open mail (screens 26 to 32): the words each one draws, in its order.
@MainActor
enum ThreadSheetProbe {
    private static var state: ThreadPhoneState { .shared }

    /// Screen 28: the More sheet, up or not, and its rows' words in the drawn order.
    static func more(_ m: AppModel) -> [ControlRow] {
        guard let t = state.thread(m) else { return [] }
        let row = state.row(m)
        let c = ThreadBodyWay.content(t, m).flatMap { ThreadBodyWay.canFlip($0) ? $0 : nil }
        let word: [String: String] = [
            "snooze": ThreadPhoneWords.snooze, "label": ThreadPhoneWords.label, "pin": row?.pinned == true ? ThreadPhoneWords.unpin : ThreadPhoneWords.pin,
            "unread": ThreadPhoneWords.markUnread, "forward": ThreadPhoneWords.forward, "replyall": ThreadPhoneWords.replyAll, "note": ThreadPhoneWords.note,
            "why": ThreadPhoneWords.whyHere, "full": c.map(ThreadMoreSheet.colourWord) ?? "", "new": ThreadPhoneWords.newMessage,
            "junk": ThreadPhoneWords.junk, "block": ThreadPhoneWords.blockSender]
        let items = ThreadMoreActs.order.filter { $0 != "full" || c != nil }
        return [["ax": "iphone-thread.more", "open": state.sheet == .more, "items": items, "words": items.compactMap { word[$0] },
                 "label_value": row?.labelNames.first ?? NSNull()]]
    }

    /// Screen 29: the labels listed (with a tick on the mail's own), the field's text, and the Create row's name when there is one.
    static func label(_ m: AppModel) -> [ControlRow] {
        guard state.thread(m) != nil else { return [] }
        let own = Set(state.row(m)?.labelNames ?? [])
        let list = state.labelChoices(m)
        let typed = state.labelQuery.trimmingCharacters(in: .whitespaces)
        let create = !typed.isEmpty && !list.contains { $0.name.caseInsensitiveCompare(typed) == .orderedSame }
        return [["ax": "iphone-thread.label", "open": state.sheet == .label, "names": list.map(\.name), "ticked": list.map { own.contains($0.name) },
                 "query": state.labelQuery, "create": create ? typed as Any : NSNull() as Any, "mail_labels": Array(own).sorted(),
                 "title_x": Double(ThreadSheetTitles.x[ThreadPhoneWords.labels] ?? -1)]]
    }

    /// Screen 30: the choices' words and the time each one shows.
    static func snooze(_ m: AppModel) -> [ControlRow] {
        guard state.thread(m) != nil else { return [] }
        let all = SnoozeChoice.all(now: Date())   // the one sheet's lines (SwipesPhone/SnoozeRequest.swift), then its Pick a date…
        return [["ax": "iphone-thread.snooze", "open": state.sheet == .snooze, "title": ThreadPhoneWords.snoozeUntil,
                 "ids": all.map(ThreadSnooze.door) + ["pick"], "words": all.map(\.title) + [ThreadPhoneWords.pickDate],
                 "values": all.map(\.time) + [""], "picking": SnoozeRequest.shared.picking, "later_offered": all.contains { $0.id == "later-today" }]]
    }

    /// Screen 31: where the mail is, each step's words and the device that decided.
    static func why(_ m: AppModel) -> [ControlRow] {
        guard state.thread(m) != nil else { return [] }
        let w = ThreadWhy.read(m)
        let raw = state.row(m).flatMap { r in StoredRules.object(m.core.state(path: "message/\(r.messageId)/why/\(ThreadWhy.key(r, m))")) as? [String: Any] }
        return [["ax": "iphone-thread.why", "open": state.sheet == .why, "known": w != nil, "place": w?.place ?? "",
                 "steps": w?.steps.map(\.title) ?? [], "details": w?.steps.map(\.detail) ?? [], "device": w?.device ?? "",
                 "read_has_device": raw?["device"] != nil, "drawn": ThreadWhy.drawnWords(w),
                 "open_label": state.row(m).map { ThreadWhy.label($0, m) != nil } ?? false,
                 "title_x": Double(ThreadSheetTitles.x[ThreadPhoneWords.whyHere] ?? -1), "labels_title_x": Double(ThreadSheetTitles.x[ThreadPhoneWords.labels] ?? -1)]]
    }

    /// Block sender's confirm: up or not, the address it names, the line that says what happens.
    static func block(_ m: AppModel) -> [ControlRow] {
        guard let t = state.thread(m) else { return [] }
        return [["ax": "iphone-thread.block", "open": state.sheet == .block, "address": t.open.address,
                 "title": ThreadPhoneWords.blockTitle(t.open.address), "line": ThreadPhoneWords.blockLine]]
    }

    /// Screen 32: the thread's note as the core keeps it, the sheet, its draft.
    static func note(_ m: AppModel) -> [ControlRow] {
        guard state.thread(m) != nil else { return [] }
        return [["ax": "iphone-thread.note", "text": state.note(m)?.text ?? "", "open": state.noteOpen, "draft": state.noteDraft]]
    }

    /// Screens 26 and 27: the page on top, the files listed (name, on this iPhone or not), the file previewed.
    static func files(_ m: AppModel) -> [ControlRow] {
        guard state.thread(m) != nil else { return [] }
        let list = ThreadFiles.of(state, m)
        var previewed: Any = NSNull()
        if case .preview(let i)? = state.pages.last { previewed = list.first { $0.index == i }?.name ?? NSNull() }
        let page: String
        switch state.pages.last { case .files?: page = "files"; case .preview?: page = "preview"; case nil: page = "" }
        return [["ax": "iphone-thread.files", "page": page, "names": list.map(\.name), "local": list.map(\.local), "previewed": previewed,
                 "drawn": list.map(\.name).filter { ThreadFilesDrawn.names.contains($0) }]]
    }

    /// Screen 27, unit A1 (ruling A1.1): what the page draws under its head (`viewer`, `downloading` or `failed`), the file's kind, whether the
    /// viewer's file is on the disk, whether the system's viewer says it can show it, the failure's sentence and (for the check only) the engine's reason. No row without a preview up.
    static func preview(_ m: AppModel) -> [ControlRow] {
        guard case .preview(let i)? = state.pages.last, state.thread(m) != nil else { return [] }
        let f = ThreadFiles.of(state, m).first { $0.index == i }
        let shown = ThreadFileShelf.shared.shown(f)
        var path: String?
        var line = "", reason = ""
        switch shown { case .viewer(let p): path = p; case .failed(let why): line = ThreadPhoneWords.downloadFailed; reason = why; case .downloading: line = ThreadPhoneWords.downloading }
        let exists = path.map { FileManager.default.fileExists(atPath: $0) } ?? false
        return [["ax": "iphone-thread.preview", "state": shown.word, "index": i, "name": f?.name ?? "", "kind": f?.kind ?? "", "id": f?.id ?? "",
                 "file_exists": exists, "can_show": exists && ThreadFileShelf.canShow(path), "line": line, "reason": reason,
                 "retry": shown.word == "failed" ? ThreadPhoneWords.tryAgain : "",
                 "name_drawn": ThreadPreviewDrawn.names[f?.name ?? "", default: 0]]]   // correction 1: the texts drawing the file's name now
    }
}
