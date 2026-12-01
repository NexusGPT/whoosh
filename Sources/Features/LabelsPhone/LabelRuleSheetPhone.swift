import SwiftUI

/// Frame 47: the Rule sheet over the entry rules page. Title "Rule"; FIELD with a chip for each field the rule model takes (all eight today: Domain, From,
/// To, Cc, Subject, Body, Account, List header), the picked one filled in the accent; CONDITION with the chips of the picked field (two of the four:
/// a domain or an account is "is" or "is not", a text field "contains" or "does not contain", RuleKind.operators); the value field; Done closes the
/// sheet. Every pick writes at once through the same model act the line used (`setField`, `op`, `values`), so the count under the page follows.
/// Chips follow the kit's `.chipw`: capsules, `.on` filled in the accent with white words, the others on the card.
struct LabelRuleSheetPhone: View {
    let target: RuleSheetTarget
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    @State private var text = ""
    @FocusState private var focus: Bool

    private var ref: ChainRef? { LabelFlowSocket.ref(target.chainKey) }
    private var rule: RuleDraft? { ref.flatMap { model.chain($0) }?.rows.first { $0.id == target.ruleId } }
    private var index: Int { ref.flatMap { model.chain($0) }?.rows.firstIndex { $0.id == target.ruleId } ?? 0 }
    private var ax: String { "iphone-labels-contacts.chain.\(target.chainKey).rule.\(index)" }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(Words.text("Rule")).phoneText(PhoneType.title3, emphasized: true).foregroundStyle(WhooshPalette.label).accessibilityAddTraits(.isHeader)
                .padding(.top, WhooshSpacing.s2).padding(.bottom, WhooshSpacing.s8)      // `.sheet h5{margin:2px 22px 8px}`; the sheet's own Done is the keyboard's (below)
            if let rule, let ref {
                caption(Words.text("Field"))
                RuleChipFlow {
                    ForEach(RuleKind.allCases) { k in
                        chip(k.fieldTitle, on: rule.kind == k, box: "\(ax).kind.\(k.rawValue).box") { model.editRule(ref, rule.id) { $0.setField(k) } }
                            .accessibilityIdentifier("\(ax).kind.\(k.rawValue)")
                    }
                }
                caption(Words.text("Condition"))
                RuleChipFlow {
                    ForEach(rule.kind.operators) { o in
                        chip(o.title, on: rule.op == o, box: "\(ax).op.\(o.rawValue).box") { model.editRule(ref, rule.id) { $0.op = o } }
                            .accessibilityIdentifier("\(ax).op.\(o.rawValue)")
                    }
                }
                valueField(rule, ref).padding(.top, WhooshSpacing.s12)
            }
        }
        .padding(.horizontal, LabelsPhoneMetrics.sheetInset).padding(.top, WhooshSpacing.s16)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(WhooshPalette.panel)      // `--sheetbg` is the panel
        .accessibilityIdentifier("\(ax).sheet")
        .onAppear { text = rule?.allValues.joined(separator: ", ") ?? ""; state.ruleSheetDidAppear() }
        .defaultFocus($focus, rule?.kind != .account)
        .task {      // the sheet's field exists after the first pass and the system takes a focus only once the sheet has settled: ask again until the field says it has it
            guard rule?.kind != .account else { return }
            for _ in 0..<LabelsPhoneMetrics.focusTries where !state.ruleSheetFocused {
                await Task.yield(); focus = true
                try? await Task.sleep(for: .milliseconds(LabelsPhoneMetrics.focusEveryMs))
            }
        }
        .onChange(of: focus) { _, now in state.ruleSheetFocused = now }
        .onChange(of: rule?.allValues ?? []) { _, now in      // a value set through the model (the socket's `value` door types it) shows in the field
            if now != LabelRuleLinePhone.values(text) { text = now.joined(separator: ", ") }
        }
        .onChange(of: text) { _, now in
            if let ref, let rule { model.editRule(ref, rule.id) { $0.values = LabelRuleLinePhone.values(now); $0.pending = "" } }
        }
        .presentationDetents([.large])      // the field stands above the keyboard, never under it (the picture of 22 Nov typed its word under the medium sheet's fold)
        .presentationDragIndicator(.visible)
        .labelsPageMark(LabelsPhoneRestKey.sheet)      // the sheet's rest facts (LabelsPhoneRest.swift): its copies on the `page` row
    }

    private func caption(_ words: String) -> some View {
        Text(words).textCase(.uppercase).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
            .padding(.top, LabelsPhoneMetrics.capTop).padding(.bottom, LabelsPhoneMetrics.capBottom)      // `.sh{padding:6px 30px 7px}`
    }

    /// `.chipw span`: a capsule chip that picks (PhoneCapsuleChip).
    private func chip(_ word: String, on: Bool, box: String, act: @escaping () -> Void) -> some View {
        Button(action: act) { PhoneCapsuleChip(word: word, on: on, onSheet: true) }.buttonStyle(PressStyle())
            .background(Color.clear.whooshAx(box))      // the chip's box, for the driven case that reads the rows' pitch
            .onGeometryChange(for: Double.self, of: { Double($0.frame(in: .global).minY) }) { state.ruleChipTops[box] = $0 }      // the same, served on the sheet's row: it needs no accessibility walk
    }

    /// `.inp`: the value on a quiet field. An account is picked from the accounts instead of typed.
    @ViewBuilder private func valueField(_ rule: RuleDraft, _ ref: ChainRef) -> some View {
        if rule.kind == .account {
            Menu {
                ForEach(model.core.accounts(), id: \.id) { a in
                    Button(a.name) { guard PhoneLinePress.allowed() else { return }; PhoneTouchRecord.acted(); model.editRule(ref, rule.id) { $0.values = [a.id] } }.accessibilityIdentifier("\(ax).account.\(a.id)")
                }
            } label: {
                field { Text(rule.values.first.flatMap { AccountBook.shared.account($0)?.name } ?? Words.text("Pick an account")).foregroundStyle(WhooshPalette.accent) }
            }
            .accessibilityIdentifier("\(ax).value")
        } else {
            // the typed value is the text colour (frame 47); the accent is for the line's chip
            field {
                TextField(rule.kind.placeholder, text: $text).textFieldStyle(.plain).foregroundStyle(WhooshPalette.label).focused($focus)
                    .submitLabel(.done).onSubmit { state.closeRuleSheet("keyboard done") }      // the drawn sheet's Done is the keyboard's `done` key (g3.mjs frame 47)
                    .typedValue().accessibilityIdentifier("\(ax).value")
            }
        }
    }

    private func field<C: View>(@ViewBuilder _ content: () -> C) -> some View {
        content().phoneText(PhoneType.body).padding(.horizontal, WhooshSpacing.s14)
            .frame(maxWidth: .infinity, minHeight: LabelsPhoneMetrics.inputHeight, alignment: .leading)
            .background(WhooshPalette.fill, in: RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous))      // `.inp{background:var(--chip)}`
    }
}

/// The kit's `.chipw span`: a capsule, the picked one in the accent with white words, the others on the card; 32 tall to look at, 44 to tap.
struct PhoneCapsuleChip: View {
    let word: String
    var on = false
    /// On the Rule sheet the quiet chip is `--chip` (the fill: kit.css `.chipw span`); on a grouped page it is `--card` (`.grp .chipw span:not(.on)`).
    var onSheet = false
    var body: some View {
        Text(word).phoneText(PhoneType.subhead, emphasized: on).lineLimit(1)
            .foregroundStyle(on ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(WhooshPalette.label))
            .padding(.horizontal, WhooshSpacing.s14).frame(minHeight: LabelsPhoneMetrics.chip)
            .background(on ? AnyShapeStyle(WhooshPalette.accent) : (onSheet ? AnyShapeStyle(WhooshPalette.fill) : AnyShapeStyle(PhoneGround.card)), in: Capsule())
            .contentShape(Rectangle().inset(by: -WhooshSpacing.s4))      // 34 drawn and laid out (the rows stand 42 apart), 42 to press
    }
}

/// Chips that wrap onto the next line (the kit's `.chipw`: flex, wrap, a gap of 8).
struct RuleChipFlow<C: View>: View {
    private let content: C
    init(@ViewBuilder _ content: () -> C) { self.content = content() }
    var body: some View { RuleChipFlowLayout(gap: WhooshSpacing.s8) { content }.padding(.bottom, WhooshSpacing.s12) }      // `.chipw{gap:8px;padding:0 22px 12px}`
}

private struct RuleChipFlowLayout: Layout {
    let gap: CGFloat
    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        place(proposal.width ?? .infinity, subviews).size
    }
    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let r = place(bounds.width, subviews)
        for (i, p) in r.points.enumerated() { subviews[i].place(at: CGPoint(x: bounds.minX + p.x, y: bounds.minY + p.y), proposal: .unspecified) }
    }
    private func place(_ width: CGFloat, _ subviews: Subviews) -> (size: CGSize, points: [CGPoint]) {
        var x: CGFloat = 0, y: CGFloat = 0, row: CGFloat = 0, maxX: CGFloat = 0
        var pts: [CGPoint] = []
        for s in subviews {
            let sz = s.sizeThatFits(.unspecified)
            if x > 0 && x + sz.width > width { x = 0; y += row + gap; row = 0 }
            pts.append(CGPoint(x: x, y: y)); x += sz.width + gap; row = max(row, sz.height); maxX = max(maxX, x - gap)
        }
        return (CGSize(width: maxX, height: y + row), pts)
    }
}

extension View {
    /// A rule's value is typed as it is: no capital, no correction (the keyboard's capital key is iOS only).
    @ViewBuilder func typedValue() -> some View {
        #if os(iOS)
        self.textInputAutocapitalization(.never).autocorrectionDisabled()
        #else
        self.autocorrectionDisabled()
        #endif
    }
}
