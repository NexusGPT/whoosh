import SwiftUI

/// One rule line (screens 46 and 47): the FIELD menu, the CONDITION menu and the value, side by side, and the remove control, always drawn, on
/// every line, the first included (SPEC A159, A161). The Mac's own `RuleDraft` does the work: a field offers the two conditions the core
/// stores and matches, and a change of field keeps the value where it still fits. The line is one row, as the drawing's `.rl`.
/// The text is the line's own while you type; each change writes the values at once, so the count under the card follows each key.
struct LabelRuleLinePhone: View {
    let ref: ChainRef
    let key: String
    let index: Int
    let rule: RuleDraft
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    private var ax: String { "iphone-labels-contacts.chain.\(key).rule.\(index)" }

    /// ONE line (frame 46, `.rl`): the field and the verb as quiet chips, the value in the accent on its tinted field, the minus at the right. A tap on the
    /// line opens the Rule sheet (frame 47), where the field, the condition and the value are picked and typed; the minus removes the line at rest.
    var body: some View {
        HStack(spacing: WhooshSpacing.s6) {
            Button { state.openRule(key, rule.id) } label: {
                HStack(spacing: WhooshSpacing.s6) {
                    PhoneChip(text: rule.kind.fieldTitle)
                    PhoneChip(text: rule.op.title, quiet: true)
                    Text(valueWords).phoneText(LabelsPhoneType.ruleValue).foregroundStyle(WhooshPalette.accent).lineLimit(1)
                        .padding(.horizontal, LabelsPhoneMetrics.ruleChipPad).frame(maxWidth: .infinity, minHeight: PhoneMetrics.segmentHeight, alignment: .leading)
                        .background(WhooshPalette.mine, in: RoundedRectangle(cornerRadius: LabelsPhoneMetrics.chipRadius, style: .continuous))
                        .background(Color.clear.whooshAx("\(ax).value.box"))
                }
                .phoneHitLeast(.vertical, drawn: PhoneMetrics.segmentHeight)
            }
            .buttonStyle(PressStyle()).accessibilityIdentifier("\(ax).open")
            remove
        }
        .padding(.vertical, LabelsPhoneMetrics.ruleRowPad)      // `.rl{padding:5px 0}`: 32 and 5 and 5, the rows stand 42 apart
    }

    /// The value as the line shows it: the typed words, the account's name, or the field's own placeholder while empty.
    private var valueWords: String {
        if rule.kind == .account {
            guard let first = rule.values.first else { return Words.text("Pick an account") }
            return AccountBook.shared.account(first)?.name ?? first
        }
        let v = rule.allValues.joined(separator: ", ")
        return v.isEmpty ? rule.kind.placeholder : v
    }

    /// "a, b" is two values; blanks are none.
    static func values(_ text: String) -> [String] {
        text.split(separator: ",").map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }.filter { !$0.isEmpty }
    }

    /// The remove control: an outlined red minus, 44 pt to tap, drawn at rest on every line.
    private var remove: some View {
        Button { model.removeRule(ref, rule.id) } label: {
            Image(systemName: "minus.circle").font(.system(size: LabelsPhoneMetrics.minusInk, weight: .light)).foregroundStyle(WhooshPalette.factNo)
                .frame(width: LabelsPhoneMetrics.minusBox, height: PhoneMetrics.segmentHeight).contentShape(Rectangle().inset(by: -WhooshSpacing.s10))      // 32 laid out like its chips (`.rl i svg` 22 in a 32 line), 44 to press
        }
        .buttonStyle(PressStyle()).padding(.leading, WhooshSpacing.s2).accessibilityLabel(Words.text("Remove this rule")).accessibilityIdentifier("\(ax).remove")
        .background(Color.clear.whooshAx("\(ax).remove.box"))
    }
}
