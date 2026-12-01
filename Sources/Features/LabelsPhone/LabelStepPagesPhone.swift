import SwiftUI

/// The shell the three step pages and the preview share: the grouped ground, the Done key at the top, the title, a quiet empty state when the
/// label is gone. The page opens the Mac's draft of its label when it appears (the state does it when it is pushed).
struct LabelPageShell<C: View>: View {
    let id: String
    let title: String
    var doneKey = true
    /// The page this shell draws (`PhonePage.entry`, `.ai`, `.exit`, `.preview`), for its rest facts.
    let page: PhonePage
    @ViewBuilder var content: C
    private let state = LabelsContactsPhoneState.shared

    var body: some View {
        let _ = state.revision
        ZStack(alignment: .top) {
            PhoneGround.grouped.ignoresSafeArea()
            if state.editor.labelId == id {
                ScrollView {
                    VStack(alignment: .leading, spacing: 0) {
                        LabelsTopBar(acts: doneKey ? [PhoneTopAct(id: LabelsPhoneKeys.id(.act), word: "Done", emphasized: true) { _ = state.back(AppModel.shared) }] : [])    // the committing act: semibold
                        PhoneTitleLine(title: title)
                        VStack(alignment: .leading, spacing: WhooshSpacing.s10) { content }       // the board's first card follows the title line directly (180 on Settings and Mailboxes too)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)     // a page with little in it is not centred by the scroll view: the title starts at the gutter
                    .padding(.bottom, PhoneMetrics.listBottomRoom)
                }
                .scrollIndicators(.hidden)
                .phoneDuoTopBand(LabelsContactsPhoneState.surface + ".step", ground: PhoneGround.grouped)   // E2.18: the Duo's top band while scrolled (PhoneDuoTopBand)
            } else {
                PhoneEmpty(symbol: "tag", title: LabelsWords.gone, line: LabelsWords.pickLabel)
            }
        }
        .onAppear { state.syncEditor(); WelcomeSorting.refresh() }
        .phoneSheet(item: Binding(get: { state.ruleSheet }, set: { if $0 == nil { state.sheetSaysClosed() } else { state.ruleSheet = $0 } })) { LabelRuleSheetPhone(target: $0) }
        .phoneBarHidden()
        .labelsPageMark(LabelsContactsPhoneState.pageKey(page))      // the page's rest facts (LabelsPhoneRest.swift)
    }
}

/// Step 1 (screen 46): the entry rules. Chains are alternatives, a rule line inside one is a condition of it, and the count under them is the
/// Mac's own match count of the draft, read again after each key.
struct LabelEntryPhone: View {
    let id: String
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }

    var body: some View {
        LabelPageShell(id: id, title: Words.text("Entry rules"), page: .entry(id)) {
            LabelChainPhone(key: "entry", ref: .entry, lead: LabelsPhoneWords.chain(1))
            ForEach(Array(model.draft.flow.others.enumerated()), id: \.element.id) { i, c in
                orDivider
                LabelChainPhone(key: "other\(i + 1)", ref: .other(c.id), lead: LabelsPhoneWords.chain(i + 2), removable: true)
            }
            Button { _ = model.addOtherChain() } label: {
                HStack(spacing: WhooshSpacing.s6) { Image(systemName: "plus"); Text(LabelsPhoneWords.addChain) }
                    .phoneText(LabelsPhoneType.add).foregroundStyle(WhooshPalette.accent)
                    .padding(.horizontal, PhoneMetrics.gutter * 2).padding(.top, LabelsPhoneMetrics.addPadTop).padding(.bottom, LabelsPhoneMetrics.addPadBottom)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-labels-contacts.chain.add")
            PhoneDashedLine(words: LabelsPhoneWords.mailsPicked(model.proof.count), bold: PhoneWords.count(model.proof.count)).contentTransition(.numericText())
                .accessibilityIdentifier("iphone-labels-contacts.entry.count")
            if let trouble = model.refusal?.words {
                PhoneNote(words: trouble, tint: AnyShapeStyle(WhooshPalette.warning)).accessibilityIdentifier("iphone-labels-contacts.entry.trouble")
            }
        }
    }

    private var orDivider: some View {
        HStack(spacing: WhooshSpacing.s10) {
            Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator)
            Text(Words.text("or")).textCase(.uppercase).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
            Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator)
        }
        .padding(.horizontal, PhoneMetrics.gutter * 2)
    }
}

/// Step 3: the exit filter. What the AI sorted here must pass the chain; the others go where the fallback says.
struct LabelExitPhone: View {
    let id: String
    private let m = AppModel.shared
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    private let ax = "iphone-labels-contacts.exit"

    var body: some View {
        LabelPageShell(id: id, title: Words.text("Exit filter"), page: .exit(id)) {
            LabelChainPhone(key: "exit", ref: .exit, lead: Words.text("Keep when"))
            PhoneSectionTitle(Words.text("The others go to"), caps: true)
            PhoneGroupCard {
                ForEach(Array(places.enumerated()), id: \.element.id) { i, p in
                    if i > 0 { PhoneHair() }
                    place(p)
                }
            }
            if let trouble = model.refusal(for: [FlowRefusal.exitNeedsFallback, FlowRefusal.badFallback]) {
                PhoneNote(words: trouble, tint: AnyShapeStyle(WhooshPalette.warning)).accessibilityIdentifier("\(ax).trouble")
            }
        }
    }

    private struct Place: Identifiable { let id: String; let name: String }

    /// Primary, Spam, then your labels (the Mac's own list for the fallback).
    private var places: [Place] {
        [Place(id: "primary", name: Words.text("Primary")), Place(id: "junk", name: Words.text("Spam"))]
            + m.core.labels().filter { $0.kind == .owner && $0.id != id }.map { Place(id: $0.id, name: $0.name) }
    }

    private func place(_ p: Place) -> some View {
        let on = model.draft.flow.fallback == p.id
        return Button { guard PhoneLinePress.allowed() else { return }; model.setFallback(p.id) } label: {
            HStack(spacing: WhooshSpacing.s12) {
                Text(p.name).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Spacer(minLength: WhooshSpacing.s8)
                if on { Image(systemName: "checkmark").foregroundStyle(WhooshPalette.accent) }
            }
            .phoneGroupRow().contentShape(Rectangle())
        }
        .buttonStyle(PhoneRowPress()).accessibilityIdentifier("\(ax).fallback.\(p.id)")
    }
}

/// What Save would change, by person: who joins the label, who leaves it, who stays (the Mac's own preview, `LabelProof`).
struct LabelPreviewPhone: View {
    let id: String
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    private let pax = "iphone-labels-contacts.preview"

    var body: some View {
        LabelPageShell(id: id, title: LabelsPhoneWords.preview, doneKey: false, page: .preview(id)) {
            let p = model.proof
            Text(model.previewLine ?? LabelsPhoneWords.nothingChanged).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                .padding(.horizontal, PhoneMetrics.gutter).accessibilityIdentifier("\(pax).head")
            if p.hasPreview && p.join.isEmpty && p.leave.isEmpty { PhoneNote(words: LabelsPhoneWords.nobodyMoves) }
            group(LabelsPhoneWords.joins, "join", p.join)
            group(LabelsPhoneWords.leaves, "leave", p.leave)
            group(LabelsPhoneWords.stays, "stay", p.stay)
        }
    }

    @ViewBuilder private func group(_ title: String, _ edge: String, _ rows: [ProofRow]) -> some View {
        if !rows.isEmpty {
            PhoneSectionTitle(title, trailing: "\(rows.count)", caps: true)
            PhoneGroupCard {
                ForEach(Array(rows.prefix(LabelsPhoneLimits.listRows).enumerated()), id: \.element.id) { i, r in
                    if i > 0 { PhoneHair() }
                    VStack(alignment: .leading, spacing: 0) {
                        Text(r.senderName).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1)
                        Text(r.subject).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel).lineLimit(1)
                    }
                    .padding(.horizontal, PhoneMetrics.gutter).frame(maxWidth: .infinity, minHeight: PhoneMetrics.accountRow, alignment: .leading)
                    .accessibilityElement(children: .combine).accessibilityIdentifier("\(pax).row.\(edge).\(i)")
                }
            }
        }
    }
}

/// The size caps of this part's lists over mail (no loop over mail content is unbounded). The lead lists the number once in docs/CONSTANTS.md.
enum LabelsPhoneLimits {
    static let listRows = 50
}
