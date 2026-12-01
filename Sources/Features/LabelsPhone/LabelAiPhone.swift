import SwiftUI

/// Step 2 (screen 48): the AI sorting. The question is the label's meaning, the AI reads what you tick, the trust level in force, who decides, then each mail step 1 picked with the AI's ruling. When the AI answered
/// and was sure of none, the card says why in the engine's own words: how many it judged, its best score and the bar (SPEC A158). A mail the
/// AI could not answer about is "could not sort", never a "no".
struct LabelAiPhone: View {
    let id: String
    private let m = AppModel.shared
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    private let ax = "iphone-labels-contacts.ai"

    var body: some View {
        LabelPageShell(id: id, title: Words.text("AI sorting"), page: .ai(id)) {
            question
            reads
            if let why = model.aiRefusalShown {
                PhoneStepCard {
                    Text(why).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label).fixedSize(horizontal: false, vertical: true)
                        .padding(PhoneMetrics.gutter)
                }
                .accessibilityIdentifier("\(ax).refusal")
            }
            if !model.draft.flow.aiOn {
                PhoneNote(words: Words.text("These rules file the mail. AI sorting is off for this label.")).accessibilityIdentifier("\(ax).off")
            }
            trust
            who
            rulings
        }
    }

    // MARK: the question and what the AI reads

    private var question: some View {
        PhoneStepCard {
            VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
                Text(LabelsPhoneWords.theQuestion).textCase(.uppercase).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
                Text(model.draft.meaning.isEmpty ? Words.text("No description yet.") : model.draft.meaning).phoneText(LabelsPhoneType.mean)
                    .foregroundStyle(model.draft.meaning.isEmpty ? WhooshPalette.secondaryLabel : WhooshPalette.label)
                    .fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("\(ax).question")
            }
            .padding(.vertical, LabelsPhoneMetrics.meanPadV).padding(.horizontal, LabelsPhoneMetrics.meanPadH)      // `.meanc{padding:12px 14px}`
        }
    }

    private var reads: some View {
        let r = model.draft.flow.reads
        return VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
            PhoneSectionTitle(Words.text("The AI reads"), caps: true)
            RuleChipFlow {      // the drawing's one row of capsules (`.chipw`); the engine reads four things of a mail, the sender is not one of them
                readChip("subject", Words.text("Subject"), r.subject, .subject)
                readChip("body", Words.text("Body"), r.body, .body)
                readChip("rest_of_thread", Words.text("Rest of the thread"), r.restOfThread, .restOfThread)
                readChip("attachments", Words.text("Attachments"), r.attachments, .attachments)
            }
            .padding(.horizontal, PhoneMetrics.gutter)
            if let trouble = model.refusal(for: [FlowRefusal.aiReadsNothing]) {
                PhoneNote(words: trouble, tint: AnyShapeStyle(WhooshPalette.warning)).accessibilityIdentifier("\(ax).reads.trouble")
            }
        }
    }

    private func readChip(_ key: String, _ word: String, _ on: Bool, _ input: AiInput) -> some View {
        Button { model.toggleRead(input) } label: { PhoneCapsuleChip(word: word, on: on) }
            .buttonStyle(PressStyle()).accessibilityIdentifier("\(ax).reads.\(key)")
    }

    // MARK: trust

    /// The trust level in force (frame 48's card): the eyebrow, a bar filled to the level, the accepted count the Mac states for the card at the left and the
    /// level at the right. The engine has one level (the ledger's MODEL_TRUST_LABEL) and no command to move it per label, and serves no per-mail score, so the
    /// bar is a reading, not a slider.
    private var trust: some View {
        PhoneStepCard {
            VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
                Text(Words.text("Trust level")).textCase(.uppercase).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
                Capsule().fill(PhoneGround.trackFill).frame(height: WhooshSpacing.s6)
                    .overlay(alignment: .leading) {
                        GeometryReader { g in Capsule().fill(WhooshPalette.accent).frame(width: g.size.width * CGFloat(LabelsPhoneWords.trustLevel) / 100) }
                    }
                HStack {
                    Text(model.aiCountText).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                    Spacer(minLength: WhooshSpacing.s8)
                    Text(LabelsPhoneWords.percent(LabelsPhoneWords.trustLevel)).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                }
            }
            .padding(.vertical, LabelsPhoneMetrics.meanPadV).padding(.horizontal, LabelsPhoneMetrics.meanPadH)      // `.meanc{padding:12px 14px}`
        }
        .accessibilityElement(children: .combine).accessibilityLabel(LabelsPhoneWords.trustLine)
        .accessibilityIdentifier("\(ax).trust")
    }

    /// Who decides, with the sign of the engine in force and a chevron: the row opens the AI settings, where the engine is chosen (frame 48).
    private var who: some View {
        PhoneStepCard {
            Button { guard PhoneLinePress.allowed() else { return }; _ = PhoneRouter.shared.openPart("iphone-settings-ai") } label: {
                HStack(spacing: WhooshSpacing.s12) {
                    PhoneGroupSign(symbol: whoSign).frame(width: PhoneMetrics.groupTile, height: PhoneMetrics.groupTile)
                        .background(WhooshPalette.fill, in: RoundedRectangle(cornerRadius: PhoneMetrics.groupTileRadius, style: .continuous))      // `.gi`: the tile with its dark sign
                    Text(LabelsPhoneWords.whoDecides).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                    Spacer(minLength: WhooshSpacing.s8)
                    Text(LabelsPhoneWords.engine(m)).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.secondaryLabel)
                        .accessibilityIdentifier("\(ax).who")
                    PhoneGroupChevron()
                }
                .phoneGroupRow().contentShape(Rectangle())
            }
            .buttonStyle(PhoneRowPress()).accessibilityIdentifier("\(ax).who.open")
        }
    }

    /// The sign of who sorts now, from the quick start's own state (WelcomeSorting.now).
    private var whoSign: String {
        switch WelcomeSorting.now {
        case .mac: return "laptopcomputer"
        case .jev: return "cloud"
        case .rulesOnly: return "list.bullet"
        }
    }

    // MARK: the rulings

    @ViewBuilder private var rulings: some View {
        let rows = PhoneLabelReader.rulings(id, m)
        if !rows.isEmpty {
            PhoneSectionTitle(LabelsPhoneWords.rulings(rows.count), caps: true)
            PhoneGroupCard {
                ForEach(Array(rows.enumerated()), id: \.element.id) { i, r in
                    rulingRow(r, i)
                }
            }
        }
    }

    /// Yes or No as the AI ruled; a mail it could not answer about has a question mark, never a No.
    @ViewBuilder private func pill(_ v: PhoneVerdict) -> some View {
        Group {
            if v == .couldNot {
                Image(systemName: "questionmark").font(.system(size: PhoneType.footnote.size, weight: .bold))
            } else {
                Text(v == .yes ? LabelsPhoneWords.yes : LabelsPhoneWords.no).phoneText(PhoneType.footnote, emphasized: true)
            }
        }
        .foregroundStyle(v == .yes ? AnyShapeStyle(WhooshPalette.factYes) : AnyShapeStyle(WhooshPalette.secondaryLabel))
        .frame(width: LabelsPhoneMetrics.verdictWidth, height: WhooshSpacing.s24)       // `.yn{width:38px;height:24px;border-radius:8px}`
        .background(v == .yes ? AnyShapeStyle(WhooshPalette.factYes.opacity(LabelsPhoneMetrics.yesTint)) : AnyShapeStyle(PhoneGround.trackFill),
                    in: RoundedRectangle(cornerRadius: WhooshSpacing.s8, style: .continuous))
    }

    private func rulingRow(_ r: PhoneRuling, _ i: Int) -> some View {
        HStack(spacing: PhoneMetrics.groupRowGap) {
            pill(r.verdict)
            VStack(alignment: .leading, spacing: 0) {
                Text(r.sender).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Text(r.verdict == .couldNot ? LabelsPhoneWords.couldNotSort : r.subject).phoneText(PhoneType.footnote)
                    .foregroundStyle(WhooshPalette.sidebarSecondaryLabel).lineLimit(1)
                    // the board renders a two-line group row at PHONE_TWO_LINE_ROW_PT (57, the ledger): the pads 10 and 10, the name's line, and this line takes the rest
                    .frame(height: CGFloat(WhooshConstants.PHONE_TWO_LINE_ROW_PT) - 2 * PhoneMetrics.groupRowPadV - PhoneType.groupRow.lineHeight, alignment: .top)
            }
            Spacer(minLength: WhooshSpacing.s4)
        }
        .phoneGroupRow()
        .overlay(alignment: .top) { if i > 0 { PhoneHair() } }      // the line is drawn over the row's top edge and takes no height (`.gr+.gr{box-shadow:inset 0 1px 0}`)
        .accessibilityElement(children: .combine).whooshAx("\(ax).ruling.\(i)")      // the row's box is read by the driven case
    }
}
