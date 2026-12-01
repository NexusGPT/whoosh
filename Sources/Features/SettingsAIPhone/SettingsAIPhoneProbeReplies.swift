import Foundation

/// The rows of the Replies pages (59 to 61), the prompts, the excerpts, the filter and the search (62).
@MainActor
enum SettingsAIPhoneProbeReplies {
    private static var store: RepliesStore { .shared }

    static func replies(_ m: AppModel) -> [ControlRow] {
        let P = "iphone-settings-ai.replies."
        let r = store.retrieval
        return [
            ["ax": P + "sources", "id": "sources", "title": RepliesPage.sources.title, "value": RepliesWords.sourcesOn(store.sources.enabledTotal)],
            ["ax": P + "search-prompt", "id": "search-prompt", "title": SettingsAIPhoneWords.searchPrompt, "value": ""],
            ["ax": P + "excerpts", "id": "excerpts", "title": RepliesWords.excerpts, "value": r.map { RepliesWords.best($0.keepN) } ?? ""],
            ["ax": P + "filter", "id": "filter", "title": SettingsAIPhoneWords.filterAfter, "value": r?.aiFilterQuestion == nil ? AIWords.engineOff : SettingsAIPhoneWords.on],
            ["ax": P + "voice", "id": "voice", "title": RepliesPage.voice.title, "value": (store.voice?.toneText ?? "").isEmpty ? SettingsAIPhoneWords.notSet : SettingsAIPhoneWords.yours],
            ["ax": P + "prompt", "id": "prompt", "title": RepliesPage.prompt.title, "value": store.prompt.map { RepliesWords.versionLine($0) } ?? ""],
            ["ax": P + "use.auto", "id": "use.auto", "title": RepliesPage.auto.title, "on": store.use(.auto)?.enabled ?? false],
            ["ax": P + "use.on-demand", "id": "use.on-demand", "title": RepliesPage.onDemand.title, "on": store.use(.onDemand)?.enabled ?? false],
        ]
    }

    /// The text on screen 60: its stored form, whether it was changed, the pills it shows, and how many versions the core keeps.
    static func prompt(_ m: AppModel) -> [ControlRow] {
        guard case .prompt(let raw)? = SettingsAIPhoneState.shared.current else { return [] }
        let key = SettingsAIPhoneActs.editorKey(raw)
        let e = store.editor(key)
        let pills = RepliesVariables.pieces(e.text, store.variables).compactMap { piece -> String? in if case .variable(let n) = piece { return n } else { return nil } }
        return [["ax": "iphone-settings-ai.prompt", "key": raw, "text": e.text, "saved": e.saved, "dirty": e.dirty, "pills": pills,
                 "variables": store.variables.map(\.id), "versions": store.versions.count, "version": SettingsAIPhoneProbe.orNull(store.prompt.map { Int($0.version) }),
                 "editing": SettingsAIPhoneState.shared.editing, "versionable": key == .prompt, "error": store.error ?? ""]]
    }

    static func versions(_ m: AppModel) -> [ControlRow] {
        store.versions.map { v -> ControlRow in ["ax": "iphone-settings-ai.versions.\(v.version)", "version": Int(v.version), "current": v.current, "text": v.text] }
    }

    static func sources(_ m: AppModel) -> [ControlRow] {
        var out: [ControlRow] = []
        for a in store.sources.accounts {
            for (i, f) in a.folders.enumerated() {
                out.append(["ax": "iphone-settings-ai.sources.account.\(a.accountId).folder.\(i)", "kind": "folder", "account": a.accountId, "name": RepliesWords.folderName(f.source),
                            "enabled": f.enabled, "where": SAISourceWhere.of(f).rawValue, "words": SAISourceWhere.of(f).words, "switch": SAISourceWhere.switchable(f)])
            }
        }
        for c in store.sources.calendars {
            out.append(["ax": "iphone-settings-ai.sources.calendar." + c.calendarId, "kind": "calendar", "name": c.name, "enabled": c.enabled])
        }
        return out
    }

    static func excerpts(_ m: AppModel) -> [ControlRow] {
        guard let r = store.retrieval else { return [] }
        return [["ax": "iphone-settings-ai.excerpts", "per_question": Int(r.excerptsPerQuestion), "size": excerptSizeKey(v: r.excerptSize), "keep": Int(r.keepN),
                 "fields": ["date": r.attachedFields.date, "sender": r.attachedFields.sender, "folder": r.attachedFields.folder, "subject": r.attachedFields.subject]]]
    }

    static func filter(_ m: AppModel) -> [ControlRow] {
        [["ax": "iphone-settings-ai.filter", "question": SettingsAIPhoneProbe.orNull(store.retrieval?.aiFilterQuestion), "on": store.retrieval?.aiFilterQuestion != nil]]
    }

    /// Screen 62: the search model's line as the store holds it (state, bytes, the sentence) and the index figures. A read answers what is held; it never re-reads the disk.
    static func search(_ m: AppModel) -> [ControlRow] {
        let s = MeaningLineModel.shared.state
        let read = SAIIndexCount.shared.figures, f = read ?? SAIIndexFigures()   // X1.5, X1.8: the engine's figures; nil until the first read
        var row: ControlRow = ["ax": "iphone-settings-ai.search", "state": s.key, "ready": s.isReady, "button": s.button ?? "", "words": s.words,
                               "indexed": Int(f.indexed), "total": Int(f.messages), "bodies": Int(f.bodies), "read": read != nil, "index_line": SettingsAIPhoneWords.indexLine(s, read)]
        if case .downloading(let got, let total) = s { row["received"] = got; row["total_bytes"] = total; row["cancel"] = true }
        #if os(iOS)
        row.merge(PhoneIndexRun.shared.fields) { a, _ in a }   // IX1b: the Index card's key, `goon` and `goon_asked` (code words only)
        #endif
        return [row]
    }
}
