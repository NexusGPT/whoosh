import Foundation

/// The rows of the AI sorting, the preview, the offer and the exit filter (screens 48, Preview, Save and Re-run): the same facts the pages draw.
extension LabelsContactsPhoneProbe {
    private static var sState: LabelsContactsPhoneState { .shared }
    private static var sModel: LabelInspectorModel { LabelsContactsPhoneState.shared.editor }

    static func ai(_ m: AppModel) -> [ControlRow] {
        guard let id = sState.currentLabelId, sModel.labelId == id else { return [] }
        let r = sModel.draft.flow.reads
        var row: ControlRow = ["ax": "\(ax).ai", "on": sModel.draft.flow.aiOn, "trust": LabelsPhoneWords.trustLevel, "trust_line": LabelsPhoneWords.trustLine]
        row["reads"] = ["subject": r.subject, "body": r.body, "rest_of_thread": r.restOfThread, "attachments": r.attachments]
        row["refusal"] = sModel.aiRefusalShown ?? NSNull(); row["refusal_code"] = sModel.aiRefusalCode ?? NSNull()
        row["who"] = LabelsPhoneWords.engine(m)
        row["question"] = sModel.draft.meaning
        return [row]
    }

    static func rulings(_ m: AppModel) -> [ControlRow] {
        guard let id = sState.currentLabelId, sModel.labelId == id else { return [] }
        return PhoneLabelReader.rulings(id, m).enumerated().map { i, r in
            ["ax": "\(ax).ai.ruling.\(i)", "id": r.id, "sender": r.sender, "subject": r.subject, "verdict": r.verdict.rawValue] as ControlRow
        }
    }

    // MARK: the preview and the offer

    static func preview(_ m: AppModel) -> [ControlRow] {
        guard sModel.isOpen else { return [] }
        let p = sModel.proof
        var row: ControlRow = ["ax": "\(ax).preview", "has": p.hasPreview, "line": sModel.previewLine ?? NSNull()]
        row["join"] = p.joinCount; row["leave"] = p.leaveCount; row["stay"] = p.stayCount
        return [row]
    }

    static func previewRows(_ m: AppModel) -> [ControlRow] {
        guard sModel.isOpen else { return [] }
        let p = sModel.proof
        var out: [ControlRow] = []
        for (edge, rows) in [("join", p.join), ("leave", p.leave), ("stay", p.stay)] {
            for (i, r) in rows.prefix(LabelsPhoneLimits.listRows).enumerated() {
                out.append(["ax": "\(ax).preview.row.\(edge).\(i)", "edge": edge, "id": r.id, "sender": r.senderName, "subject": r.subject])
            }
        }
        return out
    }

    static func offer(_ m: AppModel) -> [ControlRow] {
        guard sModel.isOpen else { return [] }
        var row: ControlRow = ["ax": "\(ax).offer", "open": sModel.offer != nil, "rerunning": sModel.rerunning, "status": sModel.statusLine ?? NSNull()]
        if let o = sModel.offer { row["filed"] = o.filed; row["join"] = o.join; row["leave"] = o.leave; row["stay"] = o.stay; row["beyond"] = o.beyond }
        row["result"] = sModel.result.map { ["filed": $0.filed, "refiled": $0.refiled, "unfiled": $0.unfiled] as [String: Any] } ?? NSNull()
        return [row]
    }

    static func exit(_ m: AppModel) -> [ControlRow] {
        guard sModel.isOpen else { return [] }
        let f = sModel.draft.flow
        return [["ax": "\(ax).exit", "on": f.exitOn, "fallback": f.fallback ?? NSNull(), "fallback_name": sModel.fallbackName(f.fallback) ?? NSNull(),
                 "error": sModel.refusal(for: [FlowRefusal.exitNeedsFallback, FlowRefusal.badFallback]) ?? NSNull()]]
    }
}
