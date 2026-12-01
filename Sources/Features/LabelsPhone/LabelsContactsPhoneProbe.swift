import Foundation

/// The `rows` answers of the screen: the same facts the pages draw, in the order they draw them. Regions (all under `iphone-labels-contacts.`):
/// `page` (where the stack stands), `list` and `labels` (screen 44), `label` and `steps` (45), `chains`, `rules` and `entry` (46, 47), `ai` and
/// `ai.rulings` (48), `preview` and `preview.rows`, `offer`, `exit`, `mail`, `contact`, `contact.messages`.
@MainActor
enum LabelsContactsPhoneProbe {
    static let ax = LabelsContactsPhoneState.surface
    private static var state: LabelsContactsPhoneState { .shared }
    private static var model: LabelInspectorModel { state.editor }

    static func page(_ m: AppModel) -> [ControlRow] {
        let kind: String = state.path.last?.word ?? (m.overlay == ax ? "list" : "closed")
        var row: ControlRow = ["ax": "\(ax).page", "kind": kind, "depth": state.path.count, "overlay": m.overlay ?? NSNull()]
        row["parent_title"] = state.parentTitle(m); row["label_id"] = state.currentLabelId ?? NSNull(); row["contact"] = state.currentContactAddress ?? NSNull()
        row["editor_open"] = model.isOpen; row["editor_label"] = model.labelId ?? NSNull()
        // the rest facts (LabelsPhoneRest.swift): the page on top by its key, how many copies of it stand, its one copy's box, and every page's copies
        let top = LabelsContactsPhoneState.pageKey(state.path.last), copies = state.pageCopies
        row["top_key"] = top; row["top_copies"] = copies[top]?.count ?? 0
        row["copies"] = copies.mapValues { $0.count }
        if let only = copies[top], only.count == 1, let c = only.first, let b = state.pageBoxes[c], !b.isNull {
            row["top_box"] = [Double(b.minX), Double(b.minY), Double(b.width), Double(b.height)]
        } else { row["top_box"] = NSNull() }
        return [row]
    }

    // MARK: the list (screen 44)

    static func list(_ m: AppModel) -> [ControlRow] {
        let rows = m.core.labels()
        var row: ControlRow = ["ax": "\(ax).list", "editing": state.editing, "finding": state.finding, "find": state.find]
        row["tabs"] = rows.filter { $0.kind == .builtIn }.count; row["yours"] = rows.filter { $0.kind == .owner }.count
        row["failure"] = state.pinFailure ?? NSNull(); row["lifted"] = state.lifted ?? NSNull()
        row["over"] = state.over.map { "\($0.rowId).\($0.zone.rawValue)" } ?? NSNull()
        row["engine"] = LabelsPhoneWords.sortedBy(LabelsPhoneWords.engine(m))
        row["who_state"] = "\(WelcomeSorting.now)"      // mac, jev or rulesOnly: the quick start's own word for who sorts now
        return [row]
    }

    static func labels(_ m: AppModel) -> [ControlRow] {
        let rows = m.core.labels()
        let tree = LabelTree(rows: rows)
        let byId = Dictionary(rows.map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        return tree.ordered().compactMap { item in
            byId[item.id].map { l in
                var row: ControlRow = ["ax": "\(ax).list.label.\(l.id)", "id": l.id, "name": l.name, "depth": tree.depth(l.id), "pinned": l.pinned]
                row["unread"] = Int(l.unread); row["colour"] = l.colour ?? NSNull(); row["mark"] = (l.kind == .owner && LabelColourPhone.has(l.colour)) ? "dot" : "tag"
                row["section"] = l.kind == .owner ? "yours" : "tabs"
                row["handle"] = true; row["top"] = state.labelRowTops[l.id] ?? NSNull()
                return row
            }
        }
    }

    // MARK: a label (screen 45)

    static func label(_ m: AppModel) -> [ControlRow] {
        guard let id = state.currentLabelId, model.labelId == id else { return [] }
        let d = model.draft
        var row: ControlRow = ["ax": "\(ax).label", "id": id, "name": d.name, "colour": d.colour ?? NSNull(), "meaning": d.meaning]
        row["scope"] = PhoneLabelReader.scope(d.scope); row["pinned"] = d.pinned
        row["mail"] = PhoneLabelReader.mail(id, m).count
        row["header_editing"] = state.headerEditing
        if LabelsPhoneChoices.editOnMacLine { row["edit_note"] = Words.text("Rules are edited on the Mac.") }
        row["dirty"] = model.dirty; row["changes"] = model.changes; row["can_save"] = model.canWrite
        row["status"] = model.statusLine ?? NSNull(); row["failure"] = model.failure ?? NSNull(); row["refusal"] = model.refusal?.words ?? NSNull()
        row["preview_line"] = model.previewLine ?? NSNull(); row["offer"] = model.offer != nil; row["rerunning"] = model.rerunning
        return [row]
    }

    /// The three steps as the page says them: the Mac's name, the Mac's count, the switch, the figure after Save.
    static func steps(_ m: AppModel) -> [ControlRow] {
        guard let id = state.currentLabelId, model.labelId == id else { return [] }
        let f = model.draft.flow
        func row(_ key: String, _ title: String, _ count: String, _ after: String?, _ on: Bool) -> ControlRow {
            ["ax": "\(ax).step.\(key)", "step": key, "title": title, "count": count, "after": after ?? NSNull(), "on": on]
        }
        return [row("entry", Words.text("Entry rules"), model.entryCountText, model.entryAfterText, f.entryOn),
                row("ai", Words.text("AI sorting"), model.aiCountText, model.aiAfterText, f.aiOn),
                row("exit", Words.text("Exit filter"), model.exitCountText, nil, f.exitOn)]
    }

    // MARK: the entry rules (screens 46, 47)

    static func chains(_ m: AppModel) -> [ControlRow] {
        guard model.isOpen else { return [] }
        let d = model.draft
        var named: [(String, ChainDraft)] = [("entry", d.entry)]
        for (i, c) in d.flow.others.enumerated() { named.append(("other\(i + 1)", c)) }
        named.append(("exit", d.flow.exits.first ?? ChainDraft(rows: [])))
        return named.map { key, c in
            var row: ControlRow = ["ax": "\(ax).chain.\(key)", "key": key, "match": c.matchMode == .all ? "all" : "any", "rules": c.rows.count]
            row["facts_set"] = c.setFacts; row["facts_open"] = state.factsOpen.contains(key)
            return row
        }
    }

    /// One row per rule line of every chain: its field, its condition, its values. Both menus are the line's own (A161); `remove` says the control is drawn.
    static func rules(_ m: AppModel) -> [ControlRow] {
        guard model.isOpen else { return [] }
        let d = model.draft
        var named: [(String, ChainDraft)] = [("entry", d.entry)]
        for (i, c) in d.flow.others.enumerated() { named.append(("other\(i + 1)", c)) }
        named.append(("exit", d.flow.exits.first ?? ChainDraft(rows: [])))
        var out: [ControlRow] = []
        for (key, c) in named {
            for (i, r) in c.rows.enumerated() {
                var row: ControlRow = ["ax": "\(ax).chain.\(key).rule.\(i)", "chain": key, "index": i, "kind": r.kind.rawValue, "field": r.kind.fieldTitle]
                row["op"] = r.op.rawValue; row["condition"] = r.op.title; row["values"] = r.allValues
                row["menus"] = 2; row["remove"] = true
                out.append(row)
            }
        }
        return out
    }

    /// The Rule sheet (frame 47): open or not, the rule it edits, the field chips (each with whether it is the picked one), the condition chips of the
    /// picked field, the value. Read from the same draft the sheet draws.
    /// Answers only while the Rule sheet's value field holds the keyboard focus: a picture state `wait`s on it before typing (the row reads as absent until then).
    static func ruleSheetFocus(_ m: AppModel) throws -> [ControlRow] {
        guard state.ruleSheetFocused else { throw ControlFailure("the Rule sheet's value field does not hold the focus yet") }
        return [["ax": "\(ax).rulesheet.focus", "focused": true]]
    }

    static func ruleSheet(_ m: AppModel) -> [ControlRow] {
        guard let t = state.ruleSheet, let ref = LabelFlowSocket.ref(t.chainKey), let c = model.chain(ref), let i = c.rows.firstIndex(where: { $0.id == t.ruleId }) else {
            return [["ax": "\(ax).rulesheet", "open": false, "target_set": state.ruleSheet != nil, "focused": state.ruleSheetFocused, "left": state.ruleSheetLeft, "target_chain": state.ruleSheet?.chainKey ?? NSNull(), "log": state.ruleSheetLog,
                     "page": state.path.last?.word ?? NSNull(), "overlay": m.overlay ?? NSNull()]]
        }
        let r = c.rows[i]
        return [["ax": "\(ax).rulesheet", "open": true, "rule": "\(ax).chain.\(t.chainKey).rule.\(i)", "title": Words.text("Rule"),
                 // plain lists only (strings and one picked id each): a nested record per chip is not read the same way by every socket reader
                 "chip_ids": RuleKind.allCases.map { "\(ax).chain.\(t.chainKey).rule.\(i).kind.\($0.rawValue).box" }, "chip_tops": RuleKind.allCases.compactMap { state.ruleChipTops["\(ax).chain.\(t.chainKey).rule.\(i).kind.\($0.rawValue).box"] },
                 "field_ids": RuleKind.allCases.map(\.rawValue), "field_on": r.kind.rawValue,
                 "condition_ids": r.kind.operators.map(\.rawValue), "condition_on": r.op.rawValue,
                 "value": r.allValues.joined(separator: ", "), "focused": state.ruleSheetFocused]]
    }

    static func entry(_ m: AppModel) -> [ControlRow] {
        guard model.isOpen else { return [] }
        var row: ControlRow = ["ax": "\(ax).entry", "count": model.proof.count, "line": LabelsPhoneWords.mailsPicked(model.proof.count), "bold": PhoneWords.count(model.proof.count)]
        row["counting"] = model.counting; row["chains"] = 1 + model.draft.flow.others.count; row["trouble"] = model.refusal?.words ?? NSNull()
        return [row]
    }

    // MARK: a label's mail and a person

    static func mail(_ m: AppModel) -> [ControlRow] {
        guard case .mail(let id)? = state.path.last else { return [] }
        return PhoneLabelReader.mail(id, m).enumerated().map { i, r in
            ["ax": "\(ax).mail.row.\(i)", "id": r.messageId, "sender": r.senderName, "subject": r.subject, "account": r.accountId] as ControlRow
        }
    }

    static func contact(_ m: AppModel) -> [ControlRow] {
        guard let a = state.currentContactAddress, let c = PhoneContactReader.read(address: a, m) else { return [] }
        return [["ax": "\(ax).contact", "id": c.id, "name": c.name, "addresses": c.addresses, "mark": c.logoId ?? "none",
                 "mail": c.messages.count, "look_alike": c.lookAlike?.address ?? NSNull()]]
    }

    static func contactMessages(_ m: AppModel) -> [ControlRow] {
        guard let a = state.currentContactAddress, let c = PhoneContactReader.read(address: a, m) else { return [] }
        return c.messages.enumerated().map { i, r in
            ["ax": "\(ax).contact.messages.\(i)", "id": r.messageId, "sender": r.senderName, "subject": r.subject, "account": r.accountId,
             "received_ms": Int(r.receivedAtMs)] as ControlRow
        }
    }
}
