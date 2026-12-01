import Foundation

/// Screen 31, "Why here?": the steps that put the open mail where it is, read from the core (state `message/<id>/why/<label id | primary>`,
/// the same read as the Mac's label inspector, LabelWhy.swift), and the device that decided. The core keeps no sentence: the words are made here.
struct ThreadWhy: Equatable {
    struct Step: Equatable {
        let title: String
        let detail: String
    }
    /// Where the mail is: the label's name, or the Primary list.
    let place: String
    let steps: [Step]
    /// The device that decided, ONLY as the engine's read names it (a `device` field); nil while the read carries none. No word is
    /// inferred from who decided (lead's ruling of 19 Nov: never name a device the data does not carry).
    let device: String?

    /// The read for the open mail; nil while no mail is open or the core says nothing about it.
    @MainActor static func read(_ m: AppModel) -> ThreadWhy? {
        guard let row = ThreadPhoneState.shared.row(m) else { return nil }
        let label = Self.label(row, m)
        guard let o = StoredRules.object(m.core.state(path: "message/\(row.messageId)/why/\(key(row, m))")) as? [String: Any] else { return nil }
        return make(o, place: label?.name ?? WhyTags.scope(m).map { PinnedTabs.name($0, m) } ?? Words.text("Primary"))
    }

    /// The label the mail is in: its row's first label, else the view the list shows when that view is a label (Needs Reply: the built-in
    /// category the flow threads are filed under), as the Mac's label in focus.
    @MainActor static func label(_ row: InboxRow, _ m: AppModel) -> MailLabel? {
        let labels = m.core.labels()
        if let name = row.labelNames.first, let l = labels.first(where: { $0.name == name || $0.path == name }) { return l }
        return WhyTags.scope(m).flatMap { view in labels.first { $0.id == view } }
    }

    /// The why read's last part, as the Mac asks it: the mail's label when it has one (the label in focus, LabelsContactsMac/LabelWhy.swift:3-8),
    /// else the view the list shows, the tab the mail was opened from (InboxList/WhyTags.swift:13-16 `scope`, read at :27), else "primary".
    /// Round of 20 Nov: the flow-kept threads are filed under the built-in view needs-reply; asked under "primary" they had no record.
    @MainActor static func key(_ row: InboxRow, _ m: AppModel) -> String { label(row, m)?.id ?? WhyTags.scope(m) ?? "primary" }

    /// Every word the sheet draws for this read (the probe's `drawn`): the place line, each step's title and detail.
    static func drawnWords(_ w: ThreadWhy?) -> [String] {
        guard let w else { return [] }
        return [ThreadPhoneWords.inLabel(w.place)] + w.steps.flatMap { [$0.title, $0.detail] }.filter { !$0.isEmpty }
    }

    /// The steps in reading order: step 1's held conditions, the AI's answer and who gave it, the exit filter's part.
    static func make(_ o: [String: Any], place: String) -> ThreadWhy {
        let card = o["card"] as? String ?? ""
        let device = (o["device"] as? String).flatMap { $0.isEmpty ? nil : $0 }
        var steps: [Step] = []
        if let e = o["entry"] as? [String: Any] {
            steps.append(Step(title: Words.text("The entry filter picked it"), detail: conditions(e["matched"])))
        } else if card == "entry" {
            steps.append(Step(title: Words.text("The entry filter picked it"), detail: conditions(o["matched"])))
        }
        if card == "ai" || card == "exit" || (o["ai"] as? String) == "yes" {
            steps.append(Step(title: Words.text("AI: yes"), detail: device.map { Words.text("decided on %@", $0) } ?? ""))
        }
        if card == "exit" { steps.append(Step(title: Words.text("The exit filter kept it"), detail: conditions(o["matched"]))) }
        if card == "fallback" { steps.append(Step(title: Words.text("The exit filter of another label sent it here"), detail: "")) }
        if card == "hand" || steps.isEmpty { steps.append(Step(title: Words.text("Placed by hand"), detail: "")) }
        return ThreadWhy(place: place, steps: steps, device: device)
    }

    /// Held conditions in words ("From: linea-supply-example.com · Attachment: yes"), the Mac's own wording (LabelWhy.words).
    static func conditions(_ list: Any?) -> String {
        StoredRules.conditions(list).map(LabelWhy.words).filter { !$0.isEmpty }.joined(separator: " · ")
    }
}
