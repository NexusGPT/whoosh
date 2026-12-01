import Foundation

/// The iPhone labels screen's registrations: rows, clicks and the door's entry points register here, never in a hub.
/// ax ids follow `iphone-labels-contacts.<region>[.<element>...][.<index>]` (checks/labelsphone-check.py). The doors: Mailboxes' Labels row calls
/// `LabelsContactsPhoneState.shared.openList(in:)`, a sender's name in a thread calls `openContact(address:in:)`, a label chip calls `openLabel(_:in:)`;
/// each sets `AppModel.overlay` to this surface and the host draws `LabelsContactsPhoneRoot()` while it is set.
/// Every click id below is the id of a drawn control on the page that is on top (a control not drawn is not registered), except the drag doors:
/// a drag is a gesture, so its `lift` is the handle's id and the `drop-<zone>` are the rows' own edges (LabelListRowPhone).
/// The keys of the frame (`key.way-out`, `key.act`, `key.tools.0`, `key.field`, `key.field-key`) are served by PhoneFrameFeature from LabelsPhoneKeys.
public enum LabelsContactsPhoneFeature: FeatureModule {
    public static let id = "labelscontactsphone"
    public static let surfaces: [String] = [LabelsContactsPhoneState.surface]

    private typealias Probe = LabelsContactsPhoneProbe
    private static var state: LabelsContactsPhoneState { .shared }
    private static var model: LabelInspectorModel { LabelsContactsPhoneState.shared.editor }

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        let ax = Probe.ax
        return [
            "\(ax).page": { m in Probe.page(m) },
            "\(ax).list": { m in Probe.list(m) },
            "\(ax).labels": { m in Probe.labels(m) },
            "\(ax).label": { m in Probe.label(m) },
            "\(ax).steps": { m in Probe.steps(m) },
            "\(ax).chains": { m in Probe.chains(m) },
            "\(ax).rules": { m in Probe.rules(m) },
            "\(ax).rulesheet": { m in Probe.ruleSheet(m) },
            "\(ax).rulesheet.focus": { m in try Probe.ruleSheetFocus(m) },
            "\(ax).entry": { m in Probe.entry(m) },
            "\(ax).ai": { m in Probe.ai(m) },
            "\(ax).ai.rulings": { m in Probe.rulings(m) },
            "\(ax).preview": { m in Probe.preview(m) },
            "\(ax).preview.rows": { m in Probe.previewRows(m) },
            "\(ax).offer": { m in Probe.offer(m) },
            "\(ax).exit": { m in Probe.exit(m) },
            "\(ax).mail": { m in Probe.mail(m) },
            "\(ax).contact": { m in Probe.contact(m) },
            "\(ax).contact.messages": { m in Probe.contactMessages(m) },
        ]
    }

    /// The text the socket's `type` verb sent, taken once (it goes into the field the click names).
    private static func typed(_ a: AppModel) -> String { let t = a.typed; a.typed = ""; return t }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        let ax = Probe.ax
        var c: [String: (AppModel) -> Bool] = [
            // the alias of the way out for the root's routes check (checks/iphone/lib/onestack.py): the drawn control is the frame's `key.way-out`
            "\(ax).back": { m in state.back(m) },
            // TEST DOOR (labels r3): an act that does nothing, so the socket's own timing of an event (`measure mac-main.interaction.phases`) can tell
            // that the app is idle; a box case reads it with the page's rest facts (the `page` row) before it judges a place. No control draws it.
            "\(ax).test.settle": { _ in true },
        ]
        switch state.path.last {
        case nil: listClicks(&c)
        case .label?: labelClicks(&c)
        case .entry?: entryClicks(&c)
        case .exit?: exitClicks(&c)
        case .ai?: aiClicks(&c)
        case .preview?: break
        case .mail?: mailClicks(&c)
        case .contact?: contactClicks(&c)
        }
        return c
    }

    // MARK: the list

    private static func listClicks(_ c: inout [String: (AppModel) -> Bool]) {
        let ax = Probe.ax, m = AppModel.shared
        c["\(ax).find"] = { a in let v = typed(a); state.finding = true; if !v.isEmpty { state.find = v }; return true }
        if !state.find.isEmpty {   // unit L1.2: the offer stands while words are typed, the keyboard up or down
            let n = state.find.trimmingCharacters(in: .whitespacesAndNewlines)
            if !n.isEmpty && !m.core.labels().contains(where: { $0.name.lowercased() == n.lowercased() }) {
                c["\(ax).list.new"] = { a in state.newLabel(a, name: state.find) }
            }
        }
        for l in m.core.labels() {
            c["\(ax).list.label.\(l.id)"] = { _ in state.push(.label(l.id)); return true }
            c["\(ax).list.pin.\(l.id)"] = { a in state.setPinned(l.id, !l.pinned, a) }
            do {
                // the drive cannot hold a pointer down: `handle` lifts the label, `drop-<zone>` lands it through the function the gesture's release calls
                c["\(ax).list.handle.\(l.id)"] = { _ in state.lifted = l.id; return true }
                for zone in [LabelDropZone.before, .into, .after] {
                    c["\(ax).list.label.\(l.id).drop-\(zone.rawValue)"] = { a in
                        guard let from = state.lifted, from != l.id else { return false }
                        return state.land(LabelDropTarget(rowId: l.id, zone: zone), moving: from, a)
                    }
                }
            }
        }
    }

    // MARK: a label

    private static func labelClicks(_ c: inout [String: (AppModel) -> Bool]) {
        let ax = Probe.ax
        c["\(ax).label.edit"] = { _ in state.headerEditing.toggle(); return true }
        c["\(ax).label.name"] = { a in let v = typed(a); guard state.headerEditing, !v.isEmpty else { return state.headerEditing }; model.edit { $0.name = v }; return true }
        c["\(ax).label.meaning"] = { a in let v = typed(a); guard state.headerEditing else { return false }; model.edit { $0.meaning = v }; return true }
        c["\(ax).label.mail"] = { _ in
            guard let id = state.currentLabelId else { return false }
            state.push(.mail(id)); return true
        }
        c["\(ax).preview.open"] = { _ in
            guard let id = state.currentLabelId else { return false }
            state.push(.preview(id)); return true
        }
        if state.headerEditing {
            for (i, hex) in LabelPalette.swatches.enumerated() { c["\(ax).label.colour.\(i)"] = { _ in model.edit { $0.colour = hex }; return true } }
            c["\(ax).label.colour.none"] = { _ in model.edit { $0.colour = nil }; return true }
        }
        let steps: [(String, FlowCard, (String) -> PhonePage)] = [("entry", .entry, { PhonePage.entry($0) }), ("ai", .ai, { PhonePage.ai($0) }), ("exit", .exit, { PhonePage.exit($0) })]
        for (key, card, page) in steps {
            c["\(ax).step.\(key)"] = { _ in
                guard let id = state.currentLabelId else { return false }
                state.push(page(id)); return true
            }
            c["\(ax).step.\(key).switch"] = { _ in
                let f = model.draft.flow
                model.setCard(card, !(card == .entry ? f.entryOn : (card == .ai ? f.aiOn : f.exitOn))); return true
            }
        }
        if model.offer != nil {
            c["\(ax).offer.notnow"] = { _ in state.notNow() }
            c["\(ax).offer.rerun"] = { _ in state.rerun() }
        }
    }

    private static func entryClicks(_ c: inout [String: (AppModel) -> Bool]) {
        c["\(Probe.ax).chain.add"] = { _ in model.addOtherChain() }
        chainClicks("entry", into: &c)
        for n in 0..<model.draft.flow.others.count { chainClicks("other\(n + 1)", into: &c) }
    }

    private static func exitClicks(_ c: inout [String: (AppModel) -> Bool]) {
        let ax = Probe.ax
        chainClicks("exit", into: &c)
        let places = ["primary", "junk"] + AppModel.shared.core.labels().filter { $0.kind == .owner && $0.id != model.labelId }.map(\.id)
        for pid in places { c["\(ax).exit.fallback.\(pid)"] = { _ in model.setFallback(pid); return true } }
    }

    private static func aiClicks(_ c: inout [String: (AppModel) -> Bool]) {
        let ax = Probe.ax
        let reads: [(String, AiInput)] = [("subject", .subject), ("body", .body), ("rest_of_thread", .restOfThread), ("attachments", .attachments)]
        for (key, input) in reads { c["\(ax).ai.reads.\(key)"] = { _ in model.toggleRead(input); return true } }
        c["\(ax).ai.who.open"] = { _ in PhoneRouter.shared.openPart("iphone-settings-ai") }
    }

    // MARK: a label's mail and a person

    private static func mailClicks(_ c: inout [String: (AppModel) -> Bool]) {
        let ax = Probe.ax, m = AppModel.shared
        guard case .mail(let id)? = state.path.last else { return }
        for (i, r) in PhoneLabelReader.mail(id, m).enumerated() {
            c["\(ax).mail.row.\(i)"] = { m in state.openThread(r.messageId, in: m) }
        }
    }

    private static func contactClicks(_ c: inout [String: (AppModel) -> Bool]) {
        let ax = Probe.ax, m = AppModel.shared
        c["\(ax).contact.merge"] = { m in
            guard let a = state.currentContactAddress, let r = PhoneContactReader.read(address: a, m), PhoneContactReader.merge(r, m) else { return false }
            state.touch(); return true
        }
        if let a = state.currentContactAddress, let card = PhoneContactReader.read(address: a, m) {
            for (i, r) in card.messages.enumerated() {
                c["\(ax).contact.messages.\(i)"] = { m in state.openThread(r.messageId, in: m) }
            }
        }
    }
}
