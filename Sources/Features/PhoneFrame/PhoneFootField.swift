import SwiftUI

/// The field (search in a list, reply in a mail): one glass capsule, its phrase whole, the dictation microphone at its right end (red 1, F4).
/// A tap on the phrase does the screen's main thing; the microphone has its own key. The field never stands upright (Duo rule 2).
/// Look S1 (frame recipe point 2): a field with no microphone FINDS in its own screen ("Find a setting", "Find a person"...) and carries a
/// magnifier at its right end instead (drawn `.fi`, 22, the bar's sign colour `--baric`, the Mac's `label`); the command field keeps the
/// microphone and no magnifier (record F1 stands for it alone). The magnifier is a sign, not a key: a tap on it is a tap on the field.
/// The phrase's drawn width and its own width go to the state row: the check compares the two (a cut phrase is narrower).
struct PhoneFootField: View {
    let field: PhoneKey
    var mic: PhoneKey?
    var sign: PhoneKey?
    /// The phone's foot (look S1 `.fld`: 60 tall, the foot's glass); false on the closed Duo's foot row (its own rule, unchanged).
    var foot = true
    /// A drawing's own field height (the opened Duo's list pane, 54); nil: the frame's rule.
    var side: CGFloat? = nil

    private var height: CGFloat { side ?? (foot ? PhoneMetrics.footKey : PhoneMetrics.duoFieldHeight) }


    var body: some View {
        let _ = PhoneBodies.ran(.field)   // unit S9.5: this body's runs in the turn
        HStack(spacing: WhooshSpacing.s4) {   // E2.4 (28 Nov): 4, was 6, with the lead's 10 below: the phrase stays whole at 402 inside SIDE_AIR_PT
            Button(action: field.action) {
                HStack(spacing: 0) {
                    // The drawn phrase and an unseen copy at its own width each report their width (red 2.1: the socket's `measure` serves no id
                    // inside a button's label on the phone, so the frame keeps the two widths and the state row serves them).
                    // whole where it fits (402 in English); with no room it ends with dots, never under the microphone (its own sibling) and never
                    // smaller than the field's type (lead, 20 Nov)
                    Text(Words.text(field.word)).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1).truncationMode(.tail)
                        .phoneReplyWords(field.id, Words.text(field.word))   // the words the reply's card carries up (PhoneStackCover)
                        .background(alignment: .leading) {
                            Text(Words.text(field.word)).phoneText(PhoneType.callout).fixedSize().hidden()
                                .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { PhoneFrameState.shared.setFieldText(ideal: $0) }
                        }
                        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { PhoneFrameState.shared.setFieldText(drawn: $0) }
                    Spacer(minLength: 0)
                }
                .frame(maxHeight: .infinity)
                .contentShape(Rectangle())
            }
            .buttonStyle(PressStyle())
            .accessibilityLabel(Words.text(field.word))
            if let sign { PhoneFieldSign(key: sign) }   // the field's second sign, before the microphone (the reply's draft sign, frames 23, 24)
            if let mic {
                Button(action: mic.press) {
                    Image(systemName: mic.symbol).phoneSign(PhoneSign.fieldBox, fit: mic.symbol).phoneSignBox(mic.id)
                        .foregroundStyle(WhooshPalette.label)
                        .frame(width: PhoneMetrics.fieldMic, height: height)
                        // unit K3.3: 44 wide on the 22 drawn (was 38): 10 toward the field, 12 toward the bar's end; the layout does not move
                        .padding(.leading, PhoneMetrics.micHitLead).padding(.trailing, PhoneMetrics.micHitTrail).contentShape(Rectangle())
                        .padding(.leading, -PhoneMetrics.micHitLead).padding(.trailing, -PhoneMetrics.micHitTrail)
                }
                .buttonStyle(PressStyle())
                .accessibilityLabel(Words.text(mic.word))
                .whooshAx(mic.id)
            } else {
                Button(action: field.action) {
                    Image(systemName: "magnifyingglass").phoneSign(PhoneSign.fieldBox, fit: "magnifyingglass").phoneSignBox(field.id + ".find-sign")   // the mic's own rule
                        .foregroundStyle(WhooshPalette.label)
                        .frame(width: PhoneMetrics.fieldMic, height: height)
                        .contentShape(Rectangle())
                }
                .buttonStyle(PressStyle())
                .accessibilityHidden(true)   // the field's own label already says what a tap does
                .whooshAx(field.id + ".find-sign")
            }
        }
        .padding(.leading, WhooshSpacing.s10).padding(.trailing, WhooshSpacing.s8)   // red 3.4; E2.4: 10, was 12 (room 198 for the English 195 at 402)
        .frame(maxWidth: .infinity).frame(height: height)
        .phoneKeyGlass(foot: foot, in: Capsule())
        .phoneReplySource(field.id)   // the reply's card grows from the open mail's field (PhoneStackCover)
        .frame(minHeight: foot ? PhoneMetrics.keyTarget : nil)   // the closed Duo's field is its drawn 54 box, never centred in a taller row
        .whooshAx(field.id)
    }
}
