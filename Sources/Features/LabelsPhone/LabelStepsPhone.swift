import SwiftUI

/// The three steps, in the Mac's names and the Mac's words for their counts, each with its switch and a door to its page.
struct LabelStepsPhone: View {
    let id: String
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    private let ax = "iphone-labels-contacts.step"

    private struct Step {
        let key: String
        let n: Int
        let card: FlowCard
        let title: String
        let count: String
        let on: Bool
        let tint: AnyShapeStyle
        let page: PhonePage
    }

    var body: some View {
        let f = model.draft.flow
        let steps: [Step] = [
            Step(key: "entry", n: 1, card: .entry, title: Words.text("Entry rules"), count: joined(model.entryCountText, model.entryAfterText), on: f.entryOn,
                 tint: AnyShapeStyle(WhooshPalette.label), page: .entry(id)),
            Step(key: "ai", n: 2, card: .ai, title: Words.text("AI sorting"), count: joined(model.aiCountText, model.aiAfterText), on: f.aiOn,
                 tint: AnyShapeStyle(WhooshPalette.flowIndigo), page: .ai(id)),
            Step(key: "exit", n: 3, card: .exit, title: Words.text("Exit filter"), count: joined(model.exitCountText, nil), on: f.exitOn,
                 tint: AnyShapeStyle(WhooshPalette.flowTeal), page: .exit(id)),
        ]
        VStack(alignment: .leading, spacing: WhooshSpacing.s10) {
            ForEach(steps, id: \.key) { s in PhoneStepCard { row(s) }.whooshAx("\(ax).\(s.key).card") }      // the card's box, for the driven case that reads it
        }
    }

    private func joined(_ count: String, _ after: String?) -> String { [count, after ?? ""].filter { !$0.isEmpty }.joined(separator: " · ") }

    private func row(_ s: Step) -> some View {
        HStack(spacing: WhooshSpacing.s8) {
            Button { guard PhoneLinePress.allowed() else { return }; state.push(s.page) } label: {
                HStack(spacing: WhooshSpacing.s12) {
                    Text("\(s.n)").phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(PhoneGround.list)
                        .frame(width: LabelsPhoneMetrics.badge, height: LabelsPhoneMetrics.badge).background(Circle().fill(s.tint)).accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: LabelsPhoneMetrics.stepLineGap) {
                        Text(s.title).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                            .frame(height: PhoneType.headline.lineHeight)      // the line's own height: a text is never taller than its token (the system's natural 20.3 plus the spacing made the card 65.7)
                        Text(s.count).phoneText(LabelsPhoneType.stepSmall).foregroundStyle(WhooshPalette.sidebarSecondaryLabel).contentTransition(.numericText())
                            .frame(height: LabelsPhoneType.stepSmall.lineHeight)
                            .accessibilityIdentifier("\(ax).\(s.key).count")
                    }
                    Spacer(minLength: WhooshSpacing.s4)
                }
                .padding(.vertical, LabelsPhoneMetrics.stepPadV).contentShape(Rectangle())   // `.stp{padding:13px 12px 13px 14px}`: a step card, not a `.gr` row
            }
            .buttonStyle(PhoneRowPress()).accessibilityIdentifier("\(ax).\(s.key)")
            Toggle(Words.text("Turn this card on or off"), isOn: Binding(get: { s.on }, set: { v in model.setCard(s.card, v) }))
                .labelsHidden().accessibilityIdentifier("\(ax).\(s.key).switch").onChange(of: s.on) { PhoneTouchRecord.acted() }
            PhoneGroupChevron()
                .accessibilityHidden(true)
        }
        .padding(.leading, LabelsPhoneMetrics.stepPadLead).padding(.trailing, LabelsPhoneMetrics.stepPadTrail)      // `.stp{padding:13px 12px 13px 14px}`: the circle at 30, the chevron's edge 12 in
    }
}

/// The door to the mail the label holds now (the list of its messages, newest first): the page's one row that is not a step.
struct LabelMailDoorPhone: View {
    let id: String
    private let m = AppModel.shared
    private let state = LabelsContactsPhoneState.shared

    var body: some View {
        let _ = m.mailRevision
        PhoneStepCard {
            Button { guard PhoneLinePress.allowed() else { return }; state.push(.mail(id)) } label: {
                HStack(spacing: WhooshSpacing.s12) {
                    PhoneGroupSign(symbol: "tray.full").frame(width: PhoneMetrics.groupTile, height: PhoneMetrics.groupTile)
                        .background(WhooshPalette.fill, in: RoundedRectangle(cornerRadius: PhoneMetrics.groupTileRadius, style: .continuous))      // `.gi`: the tile
                    Text(Words.text("Mail")).foregroundStyle(WhooshPalette.label)
                    Spacer()
                    PhoneGroupCount(words: PhoneWords.count(PhoneLabelReader.mail(id, m).count)).contentTransition(.numericText())
                    PhoneGroupChevron()
                }
                .phoneText(PhoneType.body).phoneGroupRow().contentShape(Rectangle())
            }
            .buttonStyle(PhoneRowPress()).accessibilityIdentifier("iphone-labels-contacts.label.mail")
        }
    }
}

/// What Save would change: the Mac's own line (who joins, who leaves, who stays) and the door to the people it names.
struct LabelPreviewCardPhone: View {
    let id: String
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }

    /// The drawn card (frame 45): the eyebrow, then ONE sentence whose last words are the link ("Save would add 3 mails and remove 1. See them"), `.meanc`.
    var body: some View {
        PhoneStepCard {
            VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
                Text(LabelsPhoneWords.preview).textCase(.uppercase).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
                Button { state.push(.preview(id)) } label: {
                    (Text(model.previewLine ?? LabelsPhoneWords.nothingChanged).foregroundStyle(WhooshPalette.label) + Text(" ")
                        + Text(LabelsPhoneWords.seeThem).foregroundStyle(WhooshPalette.accent))
                        .phoneText(LabelsPhoneType.mean).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                        .frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-labels-contacts.preview.open")
                .accessibilityLabel(LabelsPhoneWords.seeThem)
            }
            .padding(.vertical, LabelsPhoneMetrics.meanPadV).padding(.horizontal, LabelsPhoneMetrics.meanPadH)      // `.meanc{padding:12px 14px}`
        }
    }
}

/// The line under the cards: the Re-run question after a Save that moved the filing, its progress, then what went wrong in the Mac's words.
struct LabelStatusPhone: View {
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    private let root = "iphone-labels-contacts"

    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s10) {
            if let o = model.offer { offer(o) }
            if let line = model.statusLine { PhoneDashedLine(words: line).accessibilityIdentifier("\(root).status") }
            if let trouble = model.failure ?? model.refusal?.words {
                PhoneNote(words: trouble, tint: AnyShapeStyle(WhooshPalette.warning)).accessibilityIdentifier("\(root).trouble")
            }
        }
    }

    private func offer(_ o: LabelInspectorModel.Offer) -> some View {
        PhoneStepCard {
            VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
                Text(Words.text("Re-run on %lld messages?", o.filed)).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                Text(o.beyond > 0 ? Words.text("%lld older messages are not sorted yet. Re-run sorts the next ones.", o.beyond)
                                  : Words.text("%lld join %@, %lld leaves, %lld stay. Not now keeps today's filing.", o.join, model.draft.name, o.leave, o.stay))
                    .phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel).fixedSize(horizontal: false, vertical: true)
                HStack(spacing: WhooshSpacing.s8) {
                    Button { _ = state.notNow() } label: { PhoneChip(text: LabelsPhoneWords.notNow) }
                        .buttonStyle(PressStyle()).accessibilityIdentifier("\(root).offer.notnow")
                    Button { _ = state.rerun() } label: { PhoneChip(text: LabelsPhoneWords.rerun, on: true) }
                        .buttonStyle(PressStyle()).accessibilityIdentifier("\(root).offer.rerun")
                }
            }
            .padding(PhoneMetrics.gutter)
        }
        .accessibilityIdentifier("\(root).offer")
    }
}
