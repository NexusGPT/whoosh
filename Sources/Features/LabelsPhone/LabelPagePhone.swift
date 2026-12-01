import SwiftUI

/// A label's page (screen 45): its name, colour and meaning, the three steps each with its live count and its switch, the preview of what Save
/// would change, then the Re-run question after a Save that moved the filing. The page draws the Mac's own draft (`LabelInspectorModel`, opened by
/// the state when the page is pushed); every edit and every figure is the Mac's. Save is the act key (drawn at the top on the phone), Preview the
/// field's key; the pin and the mail's door stay on the list and in the foot.
struct LabelPagePhone: View {
    let id: String
    private let m = AppModel.shared
    private let state = LabelsContactsPhoneState.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private var model: LabelInspectorModel { state.editor }

    var body: some View {
        let _ = state.revision
        ZStack(alignment: .top) {
            PhoneGround.grouped.ignoresSafeArea()
            if model.labelId == id { page } else { PhoneEmpty(symbol: "tag", title: LabelsWords.gone, line: LabelsWords.pickLabel) }
        }
        .onAppear { state.syncEditor() }
        .phoneBarHidden()
        .labelsPageMark(LabelsContactsPhoneState.pageKey(.label(id)))      // the page's rest facts (LabelsPhoneRest.swift)
    }

    private var page: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                LabelsTopBar(acts: [PhoneTopAct(id: LabelsPhoneKeys.id(.act), word: "Save", emphasized: true) { _ = state.save() }])      // the committing act: semibold
                VStack(alignment: .leading, spacing: LabelsPhoneMetrics.stepsGap) {
                LabelHeaderPhone()
                LabelStepsPhone(id: id)
                LabelMailDoorPhone(id: id)
                LabelPreviewCardPhone(id: id)
                LabelStatusPhone()
                if LabelsPhoneChoices.editOnMacLine {
                    PhoneNote(words: Words.text("Rules are edited on the Mac.")).accessibilityIdentifier("iphone-labels-contacts.label.edit-on-mac")
                }
                }
                .padding(.top, WhooshSpacing.s4)          // `.lhead{margin:4px 16px 12px}`: 4 under the top line
            }
            .padding(.bottom, PhoneMetrics.listBottomRoom)
        }
        .scrollIndicators(.hidden)
        .phoneDuoTopBand(LabelsContactsPhoneState.surface + ".label", ground: PhoneGround.grouped)   // E2.18: the Duo's top band while scrolled (PhoneDuoTopBand)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: model.offer == nil)
    }
}

/// The head of a label's page: colour, name and where it applies, the Edit that opens the name, the colour and the meaning.
struct LabelHeaderPhone: View {
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    private let ax = "iphone-labels-contacts.label"

    var body: some View {
        VStack(alignment: .leading, spacing: LabelsPhoneMetrics.pageGap) {
            PhoneStepCard { head }.whooshAx("\(ax).head")      // the card's box, for the driven case that reads it
            PhoneStepCard { meaning }.whooshAx("\(ax).meaning.card")
        }
    }

    private var head: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            HStack(spacing: WhooshSpacing.s12) {
                // (the card is 72: 14 and 14 around the 44 of the two lines, whatever the Edit word's own box)
                Circle().fill(LabelColourPhone.style(model.draft.colour)).frame(width: LabelsPhoneMetrics.headDot, height: LabelsPhoneMetrics.headDot).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 0) {
                    if state.headerEditing {
                        TextField(LabelsWords.labelName, text: Binding(get: { model.draft.name }, set: { v in model.edit { $0.name = v } }))
                            .phoneText(PhoneType.title3).textFieldStyle(.plain).accessibilityIdentifier("\(ax).name")
                    } else {
                        Text(model.draft.name).phoneText(PhoneType.title3).foregroundStyle(WhooshPalette.label).lineLimit(2)
                            .accessibilityIdentifier("\(ax).title")
                    }
                    Text(PhoneLabelReader.scope(model.draft.scope)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
                }
                Spacer(minLength: WhooshSpacing.s8)
                Button { state.headerEditing.toggle() } label: {
                    Text(state.headerEditing ? LabelsPhoneWords.done : LabelsPhoneWords.edit).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.accent)
                        .contentShape(Rectangle().inset(by: -WhooshSpacing.s12))      // `.lhead .lk{margin-left:auto}`: the word ends at the card's 14, 44 to press
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier("\(ax).edit")
            }
            .frame(minHeight: LabelsPhoneMetrics.headLines)
            if state.headerEditing { swatches }
        }
        .padding(WhooshSpacing.s14)       // `.lhead{padding:14px}`
    }

    /// The six colours of the Mac's board and no colour; the chosen one wears a ring, never an edge on the card.
    private var swatches: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: WhooshSpacing.s4) {
                ForEach(Array(LabelPalette.swatches.enumerated()), id: \.offset) { i, hex in
                    Button { model.edit { $0.colour = hex } } label: {
                        Circle().fill(LabelColourPhone.style(hex)).frame(width: WhooshSpacing.s24, height: WhooshSpacing.s24)
                            .overlay { if model.draft.colour == hex { Circle().strokeBorder(WhooshPalette.label, lineWidth: 2).padding(-WhooshSpacing.s4) } }
                            .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
                    }
                    .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Colour %@", hex)).accessibilityIdentifier("\(ax).colour.\(i)")
                }
                Button { model.edit { $0.colour = nil } } label: {
                    Text(Words.text("No colour")).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.accent)
                        .padding(.horizontal, WhooshSpacing.s8).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier("\(ax).colour.none")
            }
        }
    }

    private var meaning: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
            Text(LabelsPhoneWords.meaning).textCase(.uppercase).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
            if state.headerEditing {
                TextField(Words.text("In your words: what belongs here. The AI reads it."),
                          text: Binding(get: { model.draft.meaning }, set: { v in model.edit { $0.meaning = v } }), axis: .vertical)
                    .phoneText(LabelsPhoneType.mean).textFieldStyle(.plain).accessibilityIdentifier("\(ax).meaning")
            } else {
                Text(model.draft.meaning.isEmpty ? Words.text("No description yet.") : model.draft.meaning)
                    .phoneText(LabelsPhoneType.mean).foregroundStyle(model.draft.meaning.isEmpty ? WhooshPalette.secondaryLabel : WhooshPalette.label)
                    .fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("\(ax).meaning")
            }
        }
        .padding(.vertical, LabelsPhoneMetrics.meanPadV).padding(.horizontal, LabelsPhoneMetrics.meanPadH)      // `.meanc{padding:12px 14px}`
    }
}
