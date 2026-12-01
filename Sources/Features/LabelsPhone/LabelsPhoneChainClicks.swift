import Foundation

/// The chains' controls on the socket, one id per drawn control (LabelChainPhone, LabelRuleLinePhone): kept apart from the screen's other clicks.
extension LabelsContactsPhoneFeature {
    private static var cState: LabelsContactsPhoneState { .shared }
    private static var cModel: LabelInspectorModel { LabelsContactsPhoneState.shared.editor }
    private static func cTyped(_ a: AppModel) -> String { let t = a.typed; a.typed = ""; return t }

    /// Every control of the chains on the page on top: the mode, Add a rule, the facts, and rule line `i`'s field, condition, value, account and remove.
    static func chainClicks(_ key: String, into c: inout [String: (AppModel) -> Bool]) {
        let p = "\(LabelsContactsPhoneState.surface).chain.\(key)"
        func go(_ f: @escaping (ChainRef) -> Void) -> (AppModel) -> Bool { { _ in guard let r = LabelFlowSocket.ref(key) else { return false }; f(r); return true } }
        c["\(p).match.all"] = go { cModel.setMode($0, .all) }
        c["\(p).match.any"] = go { cModel.setMode($0, .any) }
        c["\(p).rule.add"] = go { cState.addRuleAndOpen(key, $0) }
        c["\(p).facts"] = { _ in
            if cState.factsOpen.contains(key) { cState.factsOpen.remove(key) } else { cState.factsOpen.insert(key) }
            return true
        }
        if key.hasPrefix("other"), let n = Int(key.dropFirst(5)) {
            c["\(p).remove"] = { _ in
                guard cModel.draft.flow.others.indices.contains(n - 1) else { return false }
                cModel.removeChain(cModel.draft.flow.others[n - 1].id); return true
            }
        }
        do {
            for (i, fact) in ChainDraft.order.enumerated() where cState.factsOpen.contains(key) || LabelChainPhone.drawn(fact) {
                for (word, s) in [("any", FactState.any), ("yes", .yes), ("no", .no)] {
                    c["\(p).fact.\(messageFactKey(fact: fact)).\(word)"] = go { cModel.setFact($0, i, s) }
                }
            }
        }
        let rows = LabelFlowSocket.ref(key).flatMap { cModel.chain($0)?.rows } ?? []
        for (i, rule) in rows.enumerated() {
            let r = "\(p).rule.\(i)"
            c["\(r).open"] = { _ in guard let ref = LabelFlowSocket.ref(key) else { return false }; _ = ref; cState.openRule(key, rule.id); return true }
            c["\(r).remove"] = { _ in guard let ref = LabelFlowSocket.ref(key) else { return false }; cModel.removeRule(ref, rule.id); return true }
            // the sheet's own controls exist only while the sheet is open on this rule
            guard cState.ruleSheet?.ruleId == rule.id else { continue }
            c["\(r).sheet.done"] = { _ in cState.closeRuleSheet("Done door"); return true }
            c["\(r).value"] = { a in
                guard let ref = LabelFlowSocket.ref(key) else { return false }
                let v = cTyped(a); if !v.isEmpty { cModel.editRule(ref, rule.id) { $0.values = LabelRuleLinePhone.values(v); $0.pending = "" } }
                return true
            }
            for k in RuleKind.allCases {
                c["\(r).kind.\(k.rawValue)"] = { _ in guard let ref = LabelFlowSocket.ref(key) else { return false }; cModel.editRule(ref, rule.id) { $0.setField(k) }; return true }
            }
            for o in rule.kind.operators {
                c["\(r).op.\(o.rawValue)"] = { _ in guard let ref = LabelFlowSocket.ref(key) else { return false }; cModel.editRule(ref, rule.id) { $0.op = o }; return true }
            }
            if rule.kind == .account {
                for a in cModel.core.accounts() {
                    c["\(r).account.\(a.id)"] = { _ in guard let ref = LabelFlowSocket.ref(key) else { return false }; cModel.editRule(ref, rule.id) { $0.values = [a.id] }; return true }
                }
            }
        }
    }
}
